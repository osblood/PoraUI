#!/usr/bin/env python3
"""Unit tests for scripts/check_versions.py."""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_versions as cv


class CheckVersionsTests(unittest.TestCase):
    def _clone_checked_files(self, dest: Path) -> None:
        rels = {
            "bindings/blood/scripts/ci/setup.py",
            "bindings/blood/vendor/blood_bridge/package.blood",
            "bindings/blood/scripts/docs.py",
            "bindings/blood/scripts/installations.py",
            "bindings/blood/packages/poraui_bridge/host.blood",
            "bindings/blood/gallery/overview.blood",
            "bindings/blood/gallery/shell.blood",
            "bindings/blood/README.md",
            "bindings/blood/docs/agents/installation.md",
            "bindings/blood/llms.txt",
            "bindings/blood/llms-full.txt",
            "core/poraui-protocol/Cargo.toml",
            "core/poraui-blood-compat/Cargo.toml",
            "bindings/rune/Cargo.toml",
            "bindings/gpui/Cargo.toml",
            "bindings/gpui/crates/poraui-gpui-components/Cargo.toml",
            "bindings/gpui/skills/poraui-gpui/SKILL.md",
            "README.md",
            "bindings/rune/README.md",
            "bindings/gpui/README.md",
            ".github/workflows/ci.yml",
        }
        for manifest in cv.blood_package_manifests(ROOT):
            rels.add(manifest.relative_to(ROOT).as_posix())
        for rel in rels:
            src = ROOT / rel
            dst = dest / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    def test_detects_version_and_blood_bridge_pin_drift(self):
        with tempfile.TemporaryDirectory(prefix="poraui-ver-check-") as tmp:
            clone = Path(tmp)
            self._clone_checked_files(clone)
            rune_toml = clone / "bindings/rune/Cargo.toml"
            rune_toml.write_text(
                rune_toml.read_text(encoding="utf-8").replace(
                    f'version = "{cv.read_canonical_version(clone)}"', 'version = "9.9.9"', 1
                ),
                encoding="utf-8",
            )
            setup_py = clone / "bindings/blood/scripts/ci/setup.py"
            setup_py.write_text(
                setup_py.read_text(encoding="utf-8").replace(
                    'BLOOD_BINDGEN = "0.2.1"', 'BLOOD_BINDGEN = "0.0.1"', 1
                ),
                encoding="utf-8",
            )
            errors = cv.check_versions(clone)
            self.assertTrue(any("bindings/rune/Cargo.toml" in e for e in errors), errors)
            self.assertTrue(any("blood-bridge tag pins" in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main(verbosity=2)
