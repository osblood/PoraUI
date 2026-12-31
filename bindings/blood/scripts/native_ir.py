#!/usr/bin/env python3
"""Compile verified Blood IR bundles outside the package cache and toolchain."""

import os
import platform
import re
import struct
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEPLIB_NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9._+-]*$")


def elf_blood_deplibs(objects):
    """Extract NUL-terminated library names from Blood 0.0.28 `.blood.deplibs` ELF64 sections."""
    libs = []
    seen = set()
    for path in objects:
        data = path.read_bytes()
        if len(data) < 64 or data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
            continue
        shoff = struct.unpack_from("<Q", data, 40)[0]
        shentsize, shnum, shstrndx = struct.unpack_from("<HHH", data, 58)
        if not shoff:
            continue
        if shentsize < 64 or shoff + shentsize > len(data):
            raise ValueError(f"Truncated ELF64 section header table in {path}")
        if shnum == 0:
            shnum = struct.unpack_from("<Q", data, shoff + 32)[0]
        if shstrndx == 0xFFFF:
            shstrndx = struct.unpack_from("<I", data, shoff + 40)[0]
        if not shnum:
            continue
        if shstrndx >= shnum or shoff + shnum * shentsize > len(data):
            raise ValueError(f"Out-of-bounds ELF64 section table in {path}")
        str_hdr = shoff + shstrndx * shentsize
        str_off, str_size = struct.unpack_from("<QQ", data, str_hdr + 24)
        if str_off + str_size > len(data):
            raise ValueError(f"Out-of-bounds ELF64 shstrtab in {path}")
        shstr = data[str_off : str_off + str_size]
        for i in range(shnum):
            hdr = shoff + i * shentsize
            name_off, sh_type = struct.unpack_from("<II", data, hdr)
            if sh_type == 8 or name_off >= len(shstr):  # skip SHT_NOBITS
                continue
            end = shstr.find(b"\x00", name_off)
            if end < 0 or shstr[name_off:end] != b".blood.deplibs":
                continue
            sec_off, sec_size = struct.unpack_from("<QQ", data, hdr + 24)
            if sec_off + sec_size > len(data):
                raise ValueError(f"Out-of-bounds .blood.deplibs section in {path}")
            for raw in data[sec_off : sec_off + sec_size].split(b"\x00"):
                if not raw:
                    continue
                try:
                    name = raw.decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise ValueError(f"Invalid UTF-8 in .blood.deplibs of {path}") from exc
                if not DEPLIB_NAME.fullmatch(name):
                    raise ValueError(f"Invalid library name {name!r} in .blood.deplibs of {path}")
                if name not in seen:
                    seen.add(name)
                    libs.append("-l" + name)
    return libs


def compile_executable(
    bundle, output, *, instrument_heap=False, native_edit=None, platform_archives=()
):
    from blake3 import blake3

    windows = platform.system() == "Windows"
    if not windows and platform.system() != "Linux":
        raise RuntimeError("Use the native Blood release build on macOS")
    if not windows and instrument_heap:
        raise RuntimeError("Use the Blood live-heap profiler on POSIX")
    base = bundle.resolve()
    target = output.resolve()
    manifest = (base / "MANIFEST.txt").read_text(encoding="utf-8")
    triple = (
        "x86_64-pc-windows-msvc"
        if windows
        else platform.machine() + "-unknown-linux-gnu"
    )
    if (
        "schema: b2.seed.ir.v1" not in manifest
        or "target: " + triple + "\n" not in manifest
    ):
        raise ValueError(f"Expected a Blood 0.0.28 {triple} build manifest")
    if instrument_heap and "entry: benchmarks.main" not in manifest:
        raise ValueError("The counter is for the benchmark entry point only")
    compiler = os.environ.get("BLOOD_CC", "clang.exe" if windows else "clang-19")
    work = target.parent / (target.stem + "-obj")
    if base.is_relative_to(ROOT / "packages") or work.is_relative_to(base):
        raise ValueError("The object directory must be separate from package sources")
    work.mkdir(parents=True, exist_ok=True)
    jobs = []
    flags = []
    native = []
    calls = set()
    for line in manifest.splitlines():
        if line.startswith("cflags: "):
            flags = line[8:].split()
        if line.startswith("native-cflags: "):
            native = line[15:].split()
        match = re.fullmatch(
            r"(native-src: )?([^ ]+\.(?:ll|c)) (\d+) ([0-9a-f]{64})", line
        )
        if not match:
            continue
        _, filename, size, digest = match.groups()
        source = (base / filename).resolve()
        if not source.is_relative_to(base):
            raise ValueError(filename)
        data = source.read_bytes()
        domain = "b2.seed.native.v1" if source.suffix == ".c" else "b2.unit.bytes.v2"
        if (
            len(data) != int(size)
            or blake3(data, derive_key_context=domain).hexdigest() != digest
        ):
            raise ValueError(f"IR input drift: {filename}")
        if source.suffix == ".ll" and instrument_heap:
            if re.search(rb"@(?:_aligned_realloc|calloc|realloc)\(", data):
                raise ValueError("Unknown allocation boundary")
            for name in ("_aligned_malloc", "_aligned_free", "malloc", "free", "main"):
                pattern = b"@" + name.encode("ascii") + b"("
                if pattern not in data:
                    continue
                calls.add(name)
                label = "entry" if name == "main" else name.lstrip("_")
                data = data.replace(
                    pattern, b"@hero_meter_" + label.encode("ascii") + b"("
                )
            source = work / source.name
            source.write_bytes(data)
        elif source.suffix == ".c" and native_edit:
            source = native_edit(source, work)
        jobs.append((source, flags if source.suffix == ".ll" else native))
    if not flags or not native or len(jobs) < 6:
        raise ValueError("Missing IR or C translation units")
    if instrument_heap:
        if len(calls) != 5:
            raise ValueError(f"Unexpected runtime calls {calls}")
        jobs.append((ROOT / "scripts/windows/heap_counter.c", native))

    def obj(job):
        source, options = job
        dest = work / (source.name + ".obj")
        if not windows and source.suffix == ".c":
            options = [
                "-I" + str(source.parent),
                *options,
                "-I/usr/local/include/harfbuzz",
            ]
        subprocess.run([compiler, *options, "-c", source, "-o", dest], check=True)
        return dest

    with ThreadPoolExecutor(max_workers=3) as pool:
        objects = list(pool.map(obj, jobs))
    rsp = work / "link.rsp"
    rsp.write_text("".join(f'"{p.as_posix()}"\n' for p in objects), encoding="utf-8")
    if windows:
        # Linker options and system libraries from the generated bootstrap.ps1.
        subprocess.run(
            [
                compiler,
                "--target=x86_64-pc-windows-msvc",
                "-fms-runtime-lib=dll",
                "-fuse-ld=lld",
                "-Wl,/Brepro",
                "-Wl,/NODEFAULTLIB:libcmt",
                "-Wl,/STACK:8388608",
                "-Wl,/OPT:REF",
                "-Wl,/OPT:SAFEICF",
                "-Wl,/DEBUG:NONE",
                "-Wl,/MANIFEST:NO",
                "-o",
                target,
                "@" + str(rsp),
                base / "blood0.res",
                "-lkernel32",
                "-lsynchronization",
                "-lbcrypt",
                "-lws2_32",
                "-llegacy_stdio_definitions",
                "-lmsvcrt",
                "-lucrt",
                "-lvcruntime",
                "-ld3d12",
                "-ldxgi",
                "-ldwrite",
                "-ldcomp",
                "-ldwmapi",
                "-limm32",
                "-lole32",
                "-loleaut32",
                "-ldxguid",
                "-luser32",
                "-lgdi32",
            ],
            check=True,
        )
    else:
        deplibs = elf_blood_deplibs(objects)
        subprocess.run(
            [
                compiler,
                "-fuse-ld=lld",
                "-Wl,--gc-sections",
                "-L/usr/local/lib",
                "-Wl,-rpath,/usr/local/lib",
                "-o",
                target,
                "@" + str(rsp),
                *platform_archives,
                *deplibs,
                "-ldl",
                "-lpthread",
                "-lrt",
                "-lgcc_s",
                "-lm",
            ],
            check=True,
        )
    print(
        f"{target.name}: {len(jobs)} translation units, {target.stat().st_size} bytes"
    )
