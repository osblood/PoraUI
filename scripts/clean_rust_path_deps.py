#!/usr/bin/env python3
"""Remove outside-workspace path-dependency build artifacts from Cargo target dirs.

`Swatinem/rust-cache@v2` only scrubs workspace member crates whose
`manifest_path` starts with `workspace.root`. Monorepo path dependencies outside
a binding's workspace root (for example `../../crates/blood-bridge*` and
`../../core/poraui-*`) remain cached across runs, including in cross-target
directories such as `target/wasm32-unknown-unknown/debug/`. When restored
artifacts have newer mtimes than `actions/checkout`, Cargo can skip recompiling
changed local crates.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

SKIP_TARGET_DIRS = frozenset(
    {"debug", "release", "doc", "tmp", "package", "rls", "flycheck", "tests"}
)
PROFILE_MARKERS = ("build", "deps", ".fingerprint")
STANDARD_PROFILES = ("debug", "release")


def extract_outside_path_packages(meta: dict[str, Any]) -> list[str]:
    """Return sorted names of local path dependencies outside the workspace."""
    workspace_members = set(meta.get("workspace_members", ()))
    outside = {
        pkg["name"]
        for pkg in meta.get("packages", ())
        if pkg.get("source") is None and pkg.get("id") not in workspace_members
    }
    return sorted(outside)


def is_profile_dir(path: Path) -> bool:
    """Return True if `path` looks like a Cargo profile directory."""
    return path.is_dir() and any((path / marker).is_dir() for marker in PROFILE_MARKERS)


def discover_clean_targets(target_dir: Path) -> list[tuple[str | None, str]]:
    """Discover `(target_triple, profile)` pairs present under `target_dir`.

    `target_triple` is `None` for host profiles directly under `target_dir`.
    """
    if not target_dir.is_dir():
        return []

    found: list[tuple[str | None, str]] = []
    for profile in STANDARD_PROFILES:
        if is_profile_dir(target_dir / profile):
            found.append((None, profile))

    children = sorted(
        (child for child in target_dir.iterdir() if child.is_dir()),
        key=lambda p: p.name,
    )
    for child in children:
        if child.name in SKIP_TARGET_DIRS or is_profile_dir(child):
            continue
        for profile in STANDARD_PROFILES:
            if is_profile_dir(child / profile):
                found.append((child.name, profile))

    return found


def build_clean_commands(
    outside_pkgs: list[str],
    clean_targets: list[tuple[str | None, str]],
    dry_run: bool = False,
) -> list[list[str]]:
    """Build `cargo clean` commands for every package/target/profile combo."""
    if not outside_pkgs or not clean_targets:
        return []

    pkg_args: list[str] = []
    for pkg in outside_pkgs:
        pkg_args.extend(("-p", pkg))

    commands: list[list[str]] = []
    for triple, profile in clean_targets:
        cmd = ["cargo", "clean", "--locked"]
        if dry_run:
            cmd.append("--dry-run")
        if profile == "release":
            cmd.append("--release")
        if triple is not None:
            cmd.extend(("--target", triple))
        cmd.extend(pkg_args)
        commands.append(cmd)
    return commands


def clean_workspace(workspace_dir: Path, dry_run: bool = False) -> None:
    """Clean outside-workspace path-dependency artifacts for one Cargo workspace."""
    result = subprocess.run(
        ["cargo", "metadata", "--format-version", "1", "--locked"],
        cwd=workspace_dir,
        check=True,
        capture_output=True,
        text=True,
    )
    meta = json.loads(result.stdout)
    target_dir = Path(meta["target_directory"])
    outside_pkgs = extract_outside_path_packages(meta)

    if not outside_pkgs:
        print(f"[clean-path-deps] {workspace_dir}: no outside-workspace path deps")
        return

    clean_targets = discover_clean_targets(target_dir)
    if not clean_targets:
        print(
            f"[clean-path-deps] {workspace_dir}: no cached profiles in {target_dir}; skipping"
        )
        return

    commands = build_clean_commands(outside_pkgs, clean_targets, dry_run=dry_run)
    for cmd in commands:
        subprocess.run(cmd, cwd=workspace_dir, check=True)

    target_labels = [
        f"{triple or 'host'}/{profile}" for triple, profile in clean_targets
    ]
    mode = "dry-run " if dry_run else ""
    print(
        f"[clean-path-deps] {mode}{workspace_dir}: cleaned {outside_pkgs} "
        f"for targets {target_labels}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Clean outside-workspace path-dependency artifacts from Cargo target dirs."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Pass --dry-run to cargo clean without deleting artifacts.",
    )
    parser.add_argument(
        "workspaces",
        nargs="+",
        type=Path,
        help="One or more Cargo workspace directories to clean.",
    )
    args = parser.parse_args(argv)

    for workspace in args.workspaces:
        clean_workspace(workspace, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
