#!/usr/bin/env python3
"""Stage pinned compiler and graphics dependencies on disposable CI runners."""

import argparse
import os
import platform
import shutil
import subprocess as sp
import tarfile
import time
import zipfile
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

BLOOD = "0.0.28"
BLOOD_BINDGEN = "0.2.1"
WGPU = "29.0.1.1"
WGPU_FILES = (
    ("webgpu.h", "include/webgpu/webgpu.h", 0o644),
    ("wgpu.h", "include/webgpu/wgpu.h", 0o644),
    ("libwgpu_native.so", "lib/libwgpu_native.so", 0o755),
)
DIGESTS = {
    "blood-0.0.28-linux-arm64.tar.gz": "657610f36a2c0b04148a651f2f1308f58ef304e11f2991a4b7e0ad2207db1bce",
    "blood-0.0.28-linux-x86_64.tar.gz": "6722f48ec0407017595c0539682077132385607710f1657e3766884a6483365b",
    "blood-0.0.28-macos-arm64.tar.gz": "67037f4b13d6e8eacfd9f320dac2a02f9f6fe393263bed06d02ba281db2d9ee1",
    "blood-0.0.28-windows-x86_64.zip": "096ab95093b94792736121437f43f5eed7a240d14030196c126db79dd1f6aa0b",
    "blood-bindgen-linux-x64.tar.gz": "81bc34c57323bca956cdbfe26626206022975512ca07d3ce945e7e0e2ff72df0",
    "blood-bindgen-macos-arm64.tar.gz": "305102a04c2679b9cbfe92180162fd6b1e96d7c6f2d29447520af5e7a240fe0a",
    "blood-bindgen-windows-x64.zip": "b4cce535cfba6a6e0ceff5055882e5e3d81b121234fb6ffa8de5db96796554a9",
    "wgpu-linux-aarch64-release.zip": "015fcdf1dbae82e614a783cc38017e5399ae0927a889fe9b69c9b664bc61b47a",
    "wgpu-linux-x86_64-release.zip": "95a4d90c071005a98d03eab348beaa6b07e16eb00d1dcdb9f8348f75eb97ec5a",
}
ROOT = Path(__file__).resolve().parents[2]


def download(root, repo, version, name, dest):
    url = f"https://github.com/{repo}/releases/download/v{version}/{name}"
    archive = root / name
    for attempt in range(3):
        try:
            with urlopen(url, timeout=90) as response, archive.open("wb") as out:
                shutil.copyfileobj(response, out)
            break
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2**attempt)
    if sha256(archive.read_bytes()).hexdigest() != DIGESTS[name]:
        raise RuntimeError(f"Release digest mismatch for {name}")
    dest.mkdir(parents=True, exist_ok=True)
    if name.endswith(".zip"):
        with zipfile.ZipFile(archive) as files:
            files.extractall(dest)
    else:
        with tarfile.open(archive) as files:
            files.extractall(dest, filter="data")
    print(f"{name} verified")


def linux_wgpu_archive(machine=None):
    raw = (machine if machine is not None else platform.machine()).lower()
    arch_map = {
        "x86_64": "x86_64",
        "amd64": "x86_64",
        "aarch64": "aarch64",
        "arm64": "aarch64",
    }
    if raw not in arch_map:
        raise ValueError(
            f"Unsupported Linux CPU architecture {raw!r}; expected x86_64 or aarch64"
        )
    name = f"wgpu-linux-{arch_map[raw]}-release.zip"
    if name not in DIGESTS:
        raise ValueError(f"Missing pinned SHA-256 digest for {name}")
    return name


def linux(root, arch):
    gpu = root / "wgpu"
    archive_name = linux_wgpu_archive(arch)
    download(root, "gfx-rs/wgpu-native", WGPU, archive_name, gpu)
    for name, rel_dest, mode in WGPU_FILES:
        (source,) = gpu.rglob(name)
        sp.run(
            ["sudo", "install", f"-Dm{mode:o}", source, f"/usr/local/{rel_dest}"],
            check=True,
        )
    sp.run(["sudo", "ldconfig"], check=True)
    (root / "runtime").mkdir(exist_ok=True, mode=0o700)
    driver = next(Path("/usr/share/vulkan/icd.d").glob("*lvp*.json"))
    return {
        "BLOOD_CC": "clang-19",
        "VK_DRIVER_FILES": str(driver),
        "VK_ICD_FILENAMES": str(driver),
        "XDG_RUNTIME_DIR": str(root / "runtime"),
        "LP_NUM_THREADS": "3",
        "PORAUI_ACCESSKIT_TARGET": str(root / "atspi-target"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--compiler-only",
        action="store_true",
        help="Install only the verified Blood compiler (skip wgpu-native and Vulkan setup)",
    )
    parser.add_argument(
        "--bindgen-only",
        action="store_true",
        help="Install only the verified blood-bindgen CLI into RUNNER_TEMP/bin",
    )
    args = parser.parse_args()
    if (
        os.environ.get("GITHUB_ACTIONS") != "true"
        or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
    ):
        raise SystemExit(
            "For GitHub-hosted CI only. Run python3 scripts/linux/setup.py or see docs/platforms.md for local setup."
        )
    root = Path(os.environ["RUNNER_TEMP"]) / "poraui-blood"
    root.mkdir(exist_ok=True)
    system = {"Linux": "linux", "Windows": "windows", "Darwin": "macos"}[
        platform.system()
    ]
    arch = {
        "arm64": "arm64",
        "aarch64": "arm64",
        "amd64": "x86_64",
        "x86_64": "x86_64",
    }[platform.machine().lower()]
    if args.bindgen_only:
        short_arch = {"x86_64": "x64", "arm64": "arm64"}[arch]
        ext = "zip" if system == "windows" else "tar.gz"
        name = f"blood-bindgen-{system}-{short_arch}.{ext}"
        if name not in DIGESTS:
            raise SystemExit(f"No pinned blood-bindgen release asset for {system}-{short_arch}")
        dest = Path(os.environ["RUNNER_TEMP"]) / "bin"
        download(root, "Porabuild/blood-bridge", BLOOD_BINDGEN, name, dest)
        with Path(os.environ["GITHUB_PATH"]).open("a", encoding="utf-8") as out:
            print(dest, file=out)
        return
    tool = root / "compiler"
    ext = "zip" if system == "windows" else "tar.gz"
    download(
        root, "anomalyco/blood", BLOOD, f"blood-{BLOOD}-{system}-{arch}.{ext}", tool
    )
    env = {
        "BLOOD_DB": str(root / "db"),
        "BLOOD_PKG_CACHE": str(root / "pkgs"),
        "BLOOD_JOBS": "3",
        "BLOOD_THREADS": "3",
        "BLOOD_NO_VERDICT_CACHE": "1",
        "PYTHONUTF8": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "GIT_TERMINAL_PROMPT": "0",
    }
    path = [tool]
    if system == "linux" and not args.compiler_only:
        env.update(linux(root, arch))
        path.insert(0, Path("/usr/lib/llvm-19/bin"))
    if system == "windows":
        path = [tool / "bin", Path("C:/Program Files/LLVM/bin")]
        env.update(BLOOD_CC=str(path[1] / "clang.exe"))
    if system == "macos":
        env["BLOOD_CC"] = sp.check_output(
            ["xcrun", "--find", "clang"], text=True
        ).strip()
    with Path(os.environ["GITHUB_ENV"]).open("a", encoding="utf-8") as out:
        for key, value in env.items():
            print(f"{key}={value}", file=out)
    with Path(os.environ["GITHUB_PATH"]).open("a", encoding="utf-8") as out:
        for folder in path:
            print(folder, file=out)


if __name__ == "__main__":
    main()
