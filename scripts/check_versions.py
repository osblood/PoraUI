#!/usr/bin/env python3
"""Verify unified PoraUI version parity and consistent `Porabuild/blood-bridge` tag pins."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLOOD_PACKAGE_ROOTS = frozenset(
    {"packages", "adapters", "examples", "gallery", "benchmarks", "checks"}
)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def read_canonical_version(root: Path = ROOT) -> str:
    docs_py = root / "bindings/blood/scripts/docs.py"
    text = _read(docs_py)
    m = re.search(r'^VERSION = "(\d+\.\d+\.\d+)"$', text, re.MULTILINE)
    if not m:
        raise ValueError(f"Could not parse VERSION from {docs_py}")
    return m.group(1)


def blood_package_manifests(root: Path = ROOT) -> list[Path]:
    blood_root = root / "bindings/blood"
    out: list[Path] = []
    for path in sorted(blood_root.glob("**/package.blood")):
        rel = path.relative_to(blood_root)
        if rel.parts[0] in BLOOD_PACKAGE_ROOTS:
            out.append(path)
    return out


def check_versions(root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    version = read_canonical_version(root)
    tag = f"v{version}"

    def expect_regex(rel: str, pattern: str, expected: str, label: str) -> None:
        path = root / rel
        if not path.is_file():
            errors.append(f"missing file: {rel}")
            return
        matches = re.findall(pattern, _read(path), re.MULTILINE)
        if not matches:
            errors.append(f"{rel}: missing {label} (expected {expected!r})")
            return
        for found in matches:
            if found != expected:
                errors.append(f"{rel}: {label} is {found!r}, expected {expected!r}")

    # 1. Blood package manifests
    manifests = blood_package_manifests(root)
    if not manifests:
        errors.append("no Blood package.blood manifests found")
    for manifest in manifests:
        rel = manifest.relative_to(root).as_posix()
        expect_regex(rel, r'^\s*version:\s*"([^"]+)"$', version, "package version")

    # 2. Blood bridge protocol version, gallery chips, and generated/documented Blood tags
    expect_regex(
        "bindings/blood/packages/poraui_bridge/host.blood",
        r'^pub const BRIDGE_PROTOCOL_VERSION: str = "([^"]+)"$',
        version,
        "BRIDGE_PROTOCOL_VERSION",
    )
    expect_regex(
        "bindings/blood/gallery/overview.blood",
        r'"version",\s*"v(\d+\.\d+\.\d+)"',
        version,
        "gallery overview version",
    )
    expect_regex(
        "bindings/blood/gallery/shell.blood",
        r'"version",\s*"v(\d+\.\d+\.\d+) · Blood ',
        version,
        "gallery shell version",
    )
    expect_regex(
        "bindings/blood/scripts/installations.py",
        r'^REF = "(v\d+\.\d+\.\d+)"$',
        tag,
        "installations.py REF",
    )
    for rel in (
        "bindings/blood/README.md",
        "bindings/blood/docs/agents/installation.md",
        "bindings/blood/llms.txt",
        "bindings/blood/llms-full.txt",
    ):
        expect_regex(
            rel,
            r'url:\s*"https://github\.com/Porabuild/PoraUI\.git",\s*tag:\s*"(v\d+\.\d+\.\d+)"',
            tag,
            "Blood Git dep tag",
        )

    # 3. Rust core, Rune, and GPUI manifests
    expect_regex(
        "core/poraui-protocol/Cargo.toml",
        r'^version\s*=\s*"([^"]+)"$',
        version,
        "poraui-protocol version",
    )
    expect_regex(
        "core/poraui-blood-compat/Cargo.toml",
        r'^version\s*=\s*"([^"]+)"$',
        version,
        "poraui-blood-compat version",
    )
    expect_regex(
        "bindings/rune/Cargo.toml",
        r'^version\s*=\s*"([^"]+)"$',
        version,
        "poraui-rune version",
    )
    expect_regex(
        "bindings/gpui/Cargo.toml",
        r'^version\s*=\s*"([^"]+)"$',
        version,
        "poraui-gpui workspace version",
    )
    for crate in (
        "poraui-gpui-core",
        "poraui-gpui-theme",
        "poraui-gpui-components",
        "poraui-gpui",
    ):
        expect_regex(
            "bindings/gpui/Cargo.toml",
            rf'^{re.escape(crate)}\s*=\s*\{{\s*version\s*=\s*"([^"]+)"',
            version,
            f"{crate} workspace dep version",
        )

    # 4. Skills and README install snippets
    expect_regex(
        "bindings/gpui/skills/poraui-gpui/SKILL.md",
        r'^\s*version:\s*"([^"]+)"$',
        version,
        "SKILL.md metadata version",
    )
    expect_regex(
        "bindings/gpui/skills/poraui-gpui/SKILL.md",
        r'git\s*=\s*"https://github\.com/Porabuild/PoraUI\.git",\s*tag\s*=\s*"(v\d+\.\d+\.\d+)"',
        tag,
        "SKILL.md install tag",
    )
    for rel in ("README.md", "bindings/rune/README.md", "bindings/gpui/README.md"):
        expect_regex(
            rel,
            r'Porabuild/PoraUI\.git",\s*tag\s*=\s*"?(v\d+\.\d+\.\d+)"?',
            tag,
            "README install tag",
        )
        expect_regex(
            rel,
            r"fetch_runtime\.py --version (\d+\.\d+\.\d+)",
            version,
            "README fetch_runtime version",
        )
    expect_regex(
        "README.md",
        r'url:\s*"https://github\.com/Porabuild/PoraUI\.git",\s*tag:\s*"(v\d+\.\d+\.\d+)"',
        tag,
        "root README Blood install tag",
    )

    # 5. Consistent Porabuild/blood-bridge pins across Blood, Cargo, and CI
    bb_pins: dict[str, list[str]] = {}
    bb_files_patterns = (
        (
            "bindings/blood/packages/poraui_bridge/package.blood",
            r'Porabuild/blood-bridge\.git",\s*tag:\s*"(v\d+\.\d+\.\d+)"',
        ),
        (
            "bindings/blood/packages/studio_demo/package.blood",
            r'Porabuild/blood-bridge\.git",\s*tag:\s*"(v\d+\.\d+\.\d+)"',
        ),
        (
            "core/poraui-protocol/Cargo.toml",
            r'Porabuild/blood-bridge\.git",\s*tag\s*=\s*"(v\d+\.\d+\.\d+)"',
        ),
        (
            "bindings/rune/Cargo.toml",
            r'Porabuild/blood-bridge\.git",\s*tag\s*=\s*"(v\d+\.\d+\.\d+)"',
        ),
        (
            "bindings/gpui/crates/poraui-gpui-components/Cargo.toml",
            r'Porabuild/blood-bridge\.git",\s*tag\s*=\s*"(v\d+\.\d+\.\d+)"',
        ),
        (
            "bindings/blood/scripts/ci/setup.py",
            r'^BLOOD_BINDGEN = "(\d+\.\d+\.\d+)"$',
        ),
    )
    for rel, pattern in bb_files_patterns:
        path = root / rel
        if not path.is_file():
            errors.append(f"missing file: {rel}")
            continue
        found = re.findall(pattern, _read(path), re.MULTILINE)
        if not found:
            errors.append(f"{rel}: missing Porabuild/blood-bridge tag pin")
        else:
            bb_pins[rel] = [v if v.startswith("v") else f"v{v}" for v in found]
    unique_bb = sorted({t for vals in bb_pins.values() for t in vals})
    if len(unique_bb) > 1:
        errors.append(f"inconsistent Porabuild/blood-bridge tag pins: {bb_pins}")

    return errors


def main() -> int:
    errors = check_versions(ROOT)
    if errors:
        print(f"FAIL: found {len(errors)} version drift error(s):")
        for err in errors:
            print(f"  - {err}")
        return 1
    version = read_canonical_version(ROOT)
    print(f"OK: all PoraUI manifests, crates, protocol, and install docs match v{version}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
