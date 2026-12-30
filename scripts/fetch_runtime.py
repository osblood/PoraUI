#!/usr/bin/env python3
"""Download and SHA-256-verify the prebuilt `poraui_bridge` cdylib for Mode B Rust apps."""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import sys
import tempfile
from hashlib import sha256
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
RELEASE_BASE_URL = "https://github.com/Porabuild/PoraUI/releases/download"

TARGET_LIB_FILENAMES = {
    "aarch64-apple-darwin": "libporaui_bridge.dylib",
    "x86_64-pc-windows-msvc": "poraui_bridge.dll",
    "x86_64-unknown-linux-gnu": "libporaui_bridge.so",
    "aarch64-unknown-linux-gnu": "libporaui_bridge.so",
}

TARGET_ASSET_EXTS = {
    "aarch64-apple-darwin": ".dylib",
    "x86_64-pc-windows-msvc": ".dll",
    "x86_64-unknown-linux-gnu": ".so",
    "aarch64-unknown-linux-gnu": ".so",
}


def default_version() -> str:
    docs_py = ROOT / "bindings/blood/scripts/docs.py"
    text = docs_py.read_text(encoding="utf-8")
    for line in text.splitlines():
        if line.startswith('VERSION = "') and line.endswith('"'):
            return line.split('"', 2)[1]
    raise RuntimeError(f"Could not determine VERSION from {docs_py}")


def detect_target(system: str | None = None, machine: str | None = None) -> str:
    sys_name = (system if system is not None else platform.system()).lower()
    mach = (machine if machine is not None else platform.machine()).lower()
    is_arm = mach in ("arm64", "aarch64")
    is_x64 = mach in ("x86_64", "amd64")

    if sys_name == "darwin" and is_arm:
        return "aarch64-apple-darwin"
    if sys_name == "windows" and is_x64:
        return "x86_64-pc-windows-msvc"
    if sys_name == "linux" and is_x64:
        return "x86_64-unknown-linux-gnu"
    if sys_name == "linux" and is_arm:
        return "aarch64-unknown-linux-gnu"
    raise ValueError(f"Unsupported host platform/architecture: system={sys_name!r}, machine={mach!r}")


def lib_filename_for_target(target: str) -> str:
    if target not in TARGET_LIB_FILENAMES:
        raise ValueError(
            f"Unsupported target {target!r}; expected one of {sorted(TARGET_LIB_FILENAMES)}"
        )
    return TARGET_LIB_FILENAMES[target]


def asset_name_for_target(version: str, target: str) -> str:
    ver = version.removeprefix("v")
    if target not in TARGET_ASSET_EXTS:
        raise ValueError(
            f"Unsupported target {target!r}; expected one of {sorted(TARGET_ASSET_EXTS)}"
        )
    return f"poraui-bridge-{ver}-{target}{TARGET_ASSET_EXTS[target]}"


def default_cache_dir(version: str, env: dict[str, str] | None = None, system: str | None = None) -> Path:
    """Match `core/poraui-protocol/src/runtime.rs::default_cache_dir` exactly."""
    ver = version.removeprefix("v")
    environ = os.environ if env is None else env
    sys_name = (system if system is not None else platform.system()).lower()

    if sys_name == "windows":
        base = environ.get("LOCALAPPDATA") or environ.get("USERPROFILE")
        if not base:
            raise RuntimeError("Could not determine LOCALAPPDATA or USERPROFILE for cache directory")
        return Path(base) / "poraui" / f"v{ver}"

    xdg = environ.get("XDG_CACHE_HOME")
    if xdg:
        return Path(xdg) / "poraui" / f"v{ver}"

    home = environ.get("HOME")
    if not home:
        raise RuntimeError("Could not determine HOME for cache directory")
    if sys_name == "darwin":
        return Path(home) / "Library" / "Caches" / "poraui" / f"v{ver}"
    return Path(home) / ".cache" / "poraui" / f"v{ver}"


def parse_checksums(text: str) -> dict[str, str]:
    table: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            continue
        digest, name = parts[0].strip().lower(), parts[1].strip().lstrip("*")
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError(f"Invalid SHA-256 entry in SHA256SUMS.txt: {raw_line!r}")
        table[name] = digest
    return table


def _download_bytes(url: str) -> bytes:
    with urlopen(url, timeout=120) as resp:  # noqa: S310 - URL validated by caller
        return resp.read()


def sha256_file(path: Path) -> str:
    h = sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_runtime(
    *,
    version: str,
    target: str | None = None,
    out_dir: Path | None = None,
    base_url: str = RELEASE_BASE_URL,
    force: bool = False,
) -> Path:
    ver = version.removeprefix("v")
    triple = target or detect_target()
    asset_name = asset_name_for_target(ver, triple)
    canonical_name = lib_filename_for_target(triple)
    dest_dir = out_dir.resolve() if out_dir is not None else default_cache_dir(ver)
    dest_path = dest_dir / canonical_name

    sums_url = f"{base_url.rstrip('/')}/v{ver}/SHA256SUMS.txt"
    asset_url = f"{base_url.rstrip('/')}/v{ver}/{asset_name}"

    if dest_path.is_file() and not force:
        try:
            sums = parse_checksums(_download_bytes(sums_url).decode("utf-8"))
            expected = sums.get(asset_name)
            if expected and sha256_file(dest_path) == expected:
                return dest_path
        except (OSError, URLError, ValueError):
            # Keep an existing cached library if offline check cannot reach remote.
            if dest_path.stat().st_size > 0:
                return dest_path

    sums_text = _download_bytes(sums_url).decode("utf-8")
    sums = parse_checksums(sums_text)
    expected = sums.get(asset_name)
    if not expected:
        raise RuntimeError(f"Asset {asset_name!r} not found in {sums_url}")

    payload = _download_bytes(asset_url)
    actual = sha256(payload).hexdigest()
    if actual != expected:
        raise RuntimeError(
            f"SHA-256 mismatch for {asset_name}: expected {expected}, got {actual}"
        )

    dest_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest_dir, prefix=f".{canonical_name}.", delete=False) as tmp:
        tmp_path = Path(tmp.name)
        tmp.write(payload)
    try:
        if os.name != "nt":
            tmp_path.chmod(0o755)
        tmp_path.replace(dest_path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

    return dest_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--version",
        default=None,
        help="PoraUI version to fetch (defaults to bindings/blood/scripts/docs.py VERSION)",
    )
    parser.add_argument(
        "--target",
        choices=sorted(TARGET_LIB_FILENAMES),
        default=None,
        help="Target triple (defaults to auto-detected host)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Destination directory (defaults to the version-pinned local PoraUI cache)",
    )
    parser.add_argument(
        "--base-url",
        default=RELEASE_BASE_URL,
        help="Release download base URL (useful for mirrors or file:// tests)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-download even if a verified cached copy already exists",
    )
    parser.add_argument(
        "--print-path",
        action="store_true",
        help="Print only the installed library path",
    )
    args = parser.parse_args(argv)

    version = (args.version or default_version()).removeprefix("v")
    dest = fetch_runtime(
        version=version,
        target=args.target,
        out_dir=args.out,
        base_url=args.base_url,
        force=args.force,
    )
    if args.print_path:
        print(dest)
    else:
        print(f"Installed PoraUI v{version} bridge runtime: {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
