#!/usr/bin/env python3
"""Bump PoraUI version across all manifests/docs and generate delta release notes."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import release_notes as rn

PACKAGE_ROOTS = frozenset(
    {"packages", "adapters", "examples", "gallery", "benchmarks", "checks"}
)


def compute_next_version(
    current: str, bump: str | None = None, explicit: str | None = None
) -> str:
    cur_tuple = rn.parse_semver(current)
    if explicit and explicit.strip():
        target = explicit.strip().removeprefix("v")
        target_tuple = rn.parse_semver(target)
        if target_tuple <= cur_tuple:
            raise ValueError(
                f"Target version {target} must be greater than current version {current}"
            )
        return target
    major, minor, patch = cur_tuple
    if bump == "major":
        return f"{major + 1}.0.0"
    if bump == "minor":
        return f"{major}.{minor + 1}.0"
    if bump == "patch":
        return f"{major}.{minor}.{patch + 1}"
    raise ValueError(f"Expected bump in patch/minor/major or explicit version, got {bump!r}")


def _replace_exact(path: Path, pattern: str, replacement: str) -> None:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    updated, count = re.subn(pattern, replacement, text, flags=re.MULTILINE)
    if count != 1:
        display = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
        raise RuntimeError(f"Expected 1 match for {pattern!r} in {display}, found {count}")
    path.write_text(updated, encoding="utf-8", newline="\n")


def package_manifest_paths(root: Path = ROOT) -> list[Path]:
    found = []
    for path in sorted(root.glob("**/package.blood")):
        rel = path.relative_to(root)
        # Generic `blood.bridge` is an extract-ready runtime with its own semver.
        if rel.parts[0] in PACKAGE_ROOTS and rel.parts[:2] != ("packages", "bridge"):
            found.append(path)
    return found


def install_docs(root: Path = ROOT) -> list[Path]:
    """List the READMEs whose install steps pin one PoraUI revision."""
    docs = [root / "README.md"]
    repo = root.parent.parent
    if root == repo / "bindings/blood":
        docs += [repo / "README.md", *(repo / f"bindings/{b}/README.md" for b in ("rune", "gpui"))]
    return [path for path in docs if path.is_file()]


def repin_install_docs(tag: str, root: Path = ROOT) -> list[str]:
    """Move every install snippet from the current commit or tag to a release tag."""
    source = root / "scripts/installations.py"
    found = re.search(r'^REF = "([^"]+)"$', source.read_text(encoding="utf-8"), re.MULTILINE)
    if not found:
        raise RuntimeError("Missing REF in scripts/installations.py")
    ref = re.escape(found[1])
    _replace_exact(source, rf'^REF = "{ref}"$', f'REF = "{tag}"')
    touched = ["scripts/installations.py"]
    for path in install_docs(root):
        text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
        # Blood writes `rev: "…"`, Cargo writes `rev = "…"`.
        text, count = re.subn(rf'\b(?:rev|tag)(: | = )"{ref}"', rf'tag\1"{tag}"', text)
        name = Path(os.path.relpath(path, root)).as_posix()
        if not count:
            raise RuntimeError(f"No install snippet pins the current revision in {name}")
        text = re.sub(rf"^git checkout {ref}$", f"git checkout {tag}", text, flags=re.MULTILINE)
        old_ref = found[1]
        if old_ref.startswith("v"):
            old_ver = re.escape(old_ref.removeprefix("v"))
            new_ver = tag.removeprefix("v")
            text = re.sub(rf"(fetch_runtime\.py --version ){old_ver}", rf"\g<1>{new_ver}", text)
            text = re.sub(rf"(?<![\w.]){ref}(?![\w.])", tag, text)
        path.write_text(text, encoding="utf-8", newline="\n")
        touched.append(name)
    return touched


def bump_version_files(old_version: str, new_version: str, root: Path = ROOT) -> list[str]:
    touched: list[str] = []

    docs_py = root / "scripts/docs.py"
    _replace_exact(
        docs_py,
        rf'^VERSION = "{re.escape(old_version)}"$',
        f'VERSION = "{new_version}"',
    )
    touched.append("scripts/docs.py")

    for manifest in package_manifest_paths(root):
        _replace_exact(
            manifest,
            rf'^(\s*version:\s*)"{re.escape(old_version)}"$',
            rf'\1"{new_version}"',
        )
        touched.append(manifest.relative_to(root).as_posix())

    touched += repin_install_docs(f"v{new_version}", root)

    overview = root / "gallery/overview.blood"
    _replace_exact(
        overview,
        rf'"version", "v{re.escape(old_version)}"',
        f'"version", "v{new_version}"',
    )
    touched.append("gallery/overview.blood")

    shell = root / "gallery/shell.blood"
    _replace_exact(
        shell,
        rf'("version", ")v{re.escape(old_version)}( · Blood [^"]+")',
        rf"\1v{new_version}\2",
    )
    touched.append("gallery/shell.blood")

    bridge_host = root / "packages/poraui_bridge/host.blood"
    if bridge_host.is_file():
        _replace_exact(
            bridge_host,
            rf'^(pub const BRIDGE_PROTOCOL_VERSION: str = )"{re.escape(old_version)}"$',
            rf'\1"{new_version}"',
        )
        touched.append("packages/poraui_bridge/host.blood")

    return touched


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
    parser.add_argument("--version", help="Explicit target version (e.g. 0.2.0)")
    parser.add_argument("--summary", help="Optional one-sentence release summary")
    parser.add_argument(
        "--skip-docs",
        action="store_true",
        help="Skip running blood load / scripts/docs.py (for tests or offline preview)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate target version and preview auto-generated release notes without editing files",
    )
    parser.add_argument(
        "--github-output",
        action="store_true",
        help="Emit tag and branch to $GITHUB_OUTPUT",
    )
    args = parser.parse_args(argv)

    old_version = rn.current_version()
    try:
        new_version = compute_next_version(old_version, args.bump, args.version)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    tag = f"v{new_version}"
    if rn.git_output("rev-parse", "--verify", f"refs/tags/{tag}", check=False) is not None:
        raise SystemExit(f"Git tag {tag} already exists")

    prev_tag = rn.resolve_prev_tag(new_version)
    notes_cmd = [
        sys.executable,
        str(ROOT / "scripts/release_notes.py"),
        "--version",
        new_version,
        "--auto",
    ]
    if args.summary:
        notes_cmd.append(f"--summary={args.summary}")

    if args.dry_run:
        subprocess.run([*notes_cmd, "--stdout"], cwd=ROOT, check=True)
        if args.github_output:
            write_github_outputs({"tag": tag, "branch": f"release/{tag}"})
        return 0

    touched = bump_version_files(old_version, new_version)
    print(f"Bumped {len(touched)} files: v{old_version} → {tag}")

    if not args.skip_docs:
        subprocess.run(["blood", "load", "."], cwd=ROOT, check=True)
        subprocess.run([sys.executable, str(ROOT / "scripts/docs.py")], cwd=ROOT, check=True)

    subprocess.run(notes_cmd, cwd=ROOT, check=True)
    subprocess.run(
        [sys.executable, str(ROOT / "scripts/release_notes.py"), "--check"],
        cwd=ROOT,
        check=True,
    )
    if args.github_output:
        write_github_outputs({"tag": tag, "branch": f"release/{tag}"})
    print(f"Prepared release {tag} (from {prev_tag or 'initial'})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
