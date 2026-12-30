#!/usr/bin/env python3
"""Unified PoraUI version bumper covering Blood, core, Rune, GPUI, docs, and lockfiles."""

from __future__ import annotations

import argparse
import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLOOD_ROOT = ROOT / "bindings/blood"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(BLOOD_ROOT / "scripts"))

import check_versions as cv
import release_notes as rn


def _load_blood_bump():
    path = BLOOD_ROOT / "scripts/bump_release.py"
    spec = importlib.util.spec_from_file_location("poraui_blood_bump_release", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


blood_bump = _load_blood_bump()

CARGO_WORKSPACES = (
    "core/poraui-protocol",
    "core/poraui-blood-compat",
    "bindings/rune",
    "bindings/gpui",
)


def _sub_exact(path: Path, pattern: str, replacement: str, *, expected_min: int = 1) -> int:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    updated, count = re.subn(pattern, replacement, text, flags=re.MULTILINE)
    if count < expected_min:
        raise RuntimeError(
            f"Expected at least {expected_min} match(es) for {pattern!r} in {path}, found {count}"
        )
    if count > 0:
        path.write_text(updated, encoding="utf-8", newline="\n")
    return count


def bump_all_versions(
    old_version: str, new_version: str, root: Path = ROOT
) -> list[str]:
    """Bump Blood, Rust crates, protocol handshake, skills, and README install snippets."""
    blood_root = root / "bindings/blood"
    touched = [
        f"bindings/blood/{rel}"
        for rel in blood_bump.bump_version_files(old_version, new_version, root=blood_root)
    ]

    ver_re = r"\d+\.\d+\.\d+"

    # core/poraui-* and bindings/rune (accept any prior semver to support initial unification)
    for rel in (
        "core/poraui-protocol/Cargo.toml",
        "core/poraui-blood-compat/Cargo.toml",
        "bindings/rune/Cargo.toml",
    ):
        _sub_exact(root / rel, rf'^version(\s*=\s*)"{ver_re}"$', rf'version\1"{new_version}"')
        touched.append(rel)

    # bindings/gpui workspace version + 4 internal workspace dependencies
    gpui_toml = root / "bindings/gpui/Cargo.toml"
    _sub_exact(gpui_toml, rf'^version(\s*=\s*)"{ver_re}"$', rf'version\1"{new_version}"')
    for crate in (
        "poraui-gpui-core",
        "poraui-gpui-theme",
        "poraui-gpui-components",
        "poraui-gpui",
    ):
        _sub_exact(
            gpui_toml,
            rf'^({re.escape(crate)}\s*=\s*\{{\s*version\s*=\s*)"{ver_re}"',
            rf'\1"{new_version}"',
        )
    touched.append("bindings/gpui/Cargo.toml")

    # GPUI skill metadata + install snippet
    skill = root / "bindings/gpui/skills/poraui-gpui/SKILL.md"
    if skill.is_file():
        _sub_exact(skill, rf'^(\s*version:\s*)"{ver_re}"$', rf'\1"{new_version}"')
        _sub_exact(
            skill,
            rf'(Porabuild/PoraUI\.git",\s*tag\s*=\s*)"v{ver_re}"',
            rf'\1"v{new_version}"',
            expected_min=0,
        )
        touched.append("bindings/gpui/skills/poraui-gpui/SKILL.md")

    # Root and per-binding README install snippets
    for rel in ("README.md", "bindings/rune/README.md", "bindings/gpui/README.md"):
        p = root / rel
        if not p.is_file():
            continue
        changed = False
        if _sub_exact(
            p,
            rf'(Porabuild/PoraUI\.git",\s*tag\s*=\s*"?)v{ver_re}("?)',
            rf"\1v{new_version}\2",
            expected_min=0,
        ):
            changed = True
        if _sub_exact(
            p,
            rf'(Porabuild/PoraUI\.git",\s*tag:\s*")v{ver_re}(")',
            rf"\1v{new_version}\2",
            expected_min=0,
        ):
            changed = True
        if _sub_exact(
            p,
            rf"(fetch_runtime\.py --version ){ver_re}",
            rf"\g<1>{new_version}",
            expected_min=0,
        ):
            changed = True
        if changed:
            touched.append(rel)

    return touched


def refresh_cargo_locks(root: Path = ROOT, toolchain: str | None = None) -> None:
    cargo_cmd = ["cargo", *([toolchain] if toolchain else [])]
    for rel in CARGO_WORKSPACES:
        ws = root / rel
        if (ws / "Cargo.toml").is_file():
            subprocess.run([*cargo_cmd, "update", "--workspace"], cwd=ws, check=True)


def write_github_outputs(values: dict[str, str]) -> None:
    out_path = os.environ.get("GITHUB_OUTPUT")
    if not out_path:
        return
    with Path(out_path).open("a", encoding="utf-8", newline="\n") as out:
        for key, value in values.items():
            if "\n" in value:
                raise ValueError(f"Multiline GITHUB_OUTPUT value not supported for {key}")
            out.write(f"{key}={value}\n")


def main(argv: list[str] | None = None) -> int:
    rn._configure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bump",
        choices=("patch", "minor", "major"),
        default="patch",
        help="Semver increment (ignored when --version is provided)",
    )
    parser.add_argument("--version", help="Explicit target version (e.g. 0.3.0)")
    parser.add_argument("--summary", help="Optional one-sentence release summary")
    parser.add_argument(
        "--skip-docs",
        action="store_true",
        help="Skip running blood load / bindings/blood/scripts/docs.py",
    )
    parser.add_argument(
        "--skip-cargo",
        action="store_true",
        help="Skip refreshing Cargo.lock files",
    )
    parser.add_argument(
        "--cargo-toolchain",
        default=None,
        help="Optional rustup toolchain selector (e.g. +1.101.0)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate target version and preview release notes without editing files",
    )
    parser.add_argument(
        "--github-output",
        action="store_true",
        help="Emit tag and branch to $GITHUB_OUTPUT",
    )
    args = parser.parse_args(argv)

    old_version = cv.read_canonical_version(ROOT)
    try:
        new_version = blood_bump.compute_next_version(old_version, args.bump, args.version)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    tag = f"v{new_version}"
    if rn.git_output("rev-parse", "--verify", f"refs/tags/{tag}", check=False) is not None:
        raise SystemExit(f"Git tag {tag} already exists")

    prev_tag = rn.resolve_prev_tag(new_version)
    notes_cmd = [
        sys.executable,
        str(BLOOD_ROOT / "scripts/release_notes.py"),
        "--version",
        new_version,
        "--auto",
    ]
    if args.summary:
        notes_cmd.append(f"--summary={args.summary}")

    if args.dry_run:
        subprocess.run([*notes_cmd, "--stdout"], cwd=BLOOD_ROOT, check=True)
        if args.github_output:
            write_github_outputs({"tag": tag, "branch": f"release/{tag}"})
        return 0

    touched = bump_all_versions(old_version, new_version, root=ROOT)
    print(f"Bumped {len(touched)} files across Blood, core, Rune, GPUI, and docs: v{old_version} -> {tag}")

    if not args.skip_cargo:
        refresh_cargo_locks(ROOT, toolchain=args.cargo_toolchain)

    if not args.skip_docs:
        subprocess.run(["blood", "load", "."], cwd=BLOOD_ROOT, check=True)
        subprocess.run([sys.executable, str(BLOOD_ROOT / "scripts/docs.py")], cwd=BLOOD_ROOT, check=True)
        subprocess.run(notes_cmd, cwd=BLOOD_ROOT, check=True)
        subprocess.run(
            [sys.executable, str(BLOOD_ROOT / "scripts/release_notes.py"), "--check"],
            cwd=BLOOD_ROOT,
            check=True,
        )

    errors = cv.check_versions(ROOT)
    if errors:
        print("FAIL: version check after bump reported drift:")
        for err in errors:
            print(f"  - {err}")
        return 1

    if args.github_output:
        write_github_outputs({"tag": tag, "branch": f"release/{tag}"})
    print(f"Prepared unified release {tag} (from {prev_tag or 'initial'})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
