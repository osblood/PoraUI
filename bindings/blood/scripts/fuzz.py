#!/usr/bin/env python3
"""Exercise the same guarded properties with VM-supplied, shrinkable tapes.

Blood 0.0.28 rejects VM test parameters under --guard. Preserve the native
test body, changing only the tape source in a disposable, pure workspace.
"""

import argparse
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SEEDED = "(seed: u64) {\n    let t = std.tape.fresh(seed)"
TAPED = "(seed: u64, mut t: std.Tape) {"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=int, default=512)
    parser.add_argument("--replay")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="hero-fuzz-") as tmp:
        workspace = Path(tmp) / "source"
        for package in ("core", "theme"):
            shutil.copytree(
                ROOT / "packages" / package, workspace / "packages" / package
            )
        pin = (
            (ROOT / "workspace.blood")
            .read_text()
            .split('toolchain: "')[1]
            .split('"')[0]
        )
        (workspace / "workspace.blood").write_text(
            f'Workspace {{ toolchain: "{pin}", members: ["packages/*"] }}\n'
        )
        selected = 0
        for path in workspace.rglob("*tests.blood"):
            src = path.read_text()
            selected += src.count(SEEDED)
            path.write_text(src.replace(SEEDED, TAPED))
        if not selected:
            raise SystemExit("missing seeded properties")
        print(f"{selected} properties with the VM tape provider", flush=True)
        env = dict(os.environ, BLOOD_DB=str(Path(tmp) / "store"))

        def blood(*cmd):
            subprocess.run(["blood", *cmd], check=True, cwd=workspace, env=env)

        blood("pkg", "lock", "--offline")
        blood("load", ".")
        if args.replay:
            blood("test", "--replay", args.replay)
        else:
            blood("test", "--fuzz", str(args.cases))


if __name__ == "__main__":
    main()
