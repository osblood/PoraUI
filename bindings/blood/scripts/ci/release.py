#!/usr/bin/env python3
"""Validate the exact set of native and browser artifacts, then write SHA256SUMS.txt."""

import os
import shutil
import sys
import tarfile
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from stage_site import FILES

from docs import VERSION
from release_notes import verify_current


def stage(folder):
    if os.environ.get("GITHUB_REF_NAME") != "v" + VERSION:
        raise SystemExit("Tag and documented library version must match")
    verify_current(VERSION)
    bridge_triples = (
        ("aarch64-apple-darwin", ".dylib"),
        ("x86_64-pc-windows-msvc", ".dll"),
        ("x86_64-unknown-linux-gnu", ".so"),
        ("aarch64-unknown-linux-gnu", ".so"),
    )
    expected = (
        {
            f"poraui-blood-gallery-{VERSION}-{triple}"
            for triple in (
                "aarch64-apple-darwin",
                "x86_64-pc-windows-msvc.exe",
                "x86_64-unknown-linux-gnu",
                "aarch64-unknown-linux-gnu",
            )
        }
        | {f"poraui-bridge-{VERSION}-{triple}{ext}" for triple, ext in bridge_triples}
        | {"poraui_bridge.h", "wasm32-web.tar.gz"}
    )
    found = {f.name for f in folder.iterdir()}
    if expected != found:
        raise SystemExit(f"Unexpected or missing artifacts {sorted(expected ^ found)}")
    with tarfile.open(folder / "wasm32-web.tar.gz") as bundle:
        if sorted(bundle.getnames()) != sorted(FILES) or not all(
            item.isfile() for item in bundle
        ):
            raise SystemExit("Unexpected web bundle contents")
    repo_root = ROOT.parent.parent if (ROOT.parent.parent / "LICENSE").is_file() else ROOT
    for name in ["LICENSE", "NOTICE"]:
        shutil.copyfile(repo_root / name, folder / name)
    hashes = []
    for f in sorted(folder.iterdir()):
        if f.is_symlink() or not f.is_file() or f.stat().st_size == 0:
            raise SystemExit(f"Invalid asset {f.name}")
        hashes.append(f"{sha256(f.read_bytes()).hexdigest()}  {f.name}")
    (folder / "SHA256SUMS.txt").write_text("\n".join(hashes) + "\n", encoding="utf-8")


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
