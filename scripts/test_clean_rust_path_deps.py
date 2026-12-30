#!/usr/bin/env python3
"""Unit tests for `scripts/clean_rust_path_deps.py`."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from clean_rust_path_deps import (
    build_clean_commands,
    discover_clean_targets,
    extract_outside_path_packages,
)


class CleanRustPathDepsTests(unittest.TestCase):
    def test_extract_outside_path_packages_filters_source_and_members(self) -> None:
        meta = {
            "workspace_members": [
                "path+file:///repo/bindings/rune#poraui-rune@0.20.3",
            ],
            "packages": [
                {
                    "id": "path+file:///repo/bindings/rune#poraui-rune@0.20.3",
                    "name": "poraui-rune",
                    "source": None,
                },
                {
                    "id": "path+file:///repo/crates/blood-bridge-rune#0.1.0",
                    "name": "blood-bridge-rune",
                    "source": None,
                },
                {
                    "id": "path+file:///repo/crates/blood-bridge#0.1.0",
                    "name": "blood-bridge",
                    "source": None,
                },
                {
                    "id": "registry+https://github.com/rust-lang/crates.io-index#serde@1.0.0",
                    "name": "serde",
                    "source": "registry+https://github.com/rust-lang/crates.io-index",
                },
                {
                    "id": "git+https://github.com/anomalyco/rune#rune@0.1.0",
                    "name": "rune",
                    "source": "git+https://github.com/anomalyco/rune",
                },
                {
                    "id": "path+file:///repo/crates/blood-bridge#0.1.0",
                    "name": "blood-bridge",
                    "source": None,
                },
            ],
        }
        self.assertEqual(
            extract_outside_path_packages(meta),
            ["blood-bridge", "blood-bridge-rune"],
        )

    def test_discover_clean_targets_finds_host_and_cross_profiles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "target"
            (target / "debug" / "deps").mkdir(parents=True)
            (target / "release" / "build").mkdir(parents=True)
            (target / "wasm32-unknown-unknown" / "debug" / ".fingerprint").mkdir(
                parents=True
            )
            (target / "wasm32-unknown-unknown" / "release" / "deps").mkdir(parents=True)
            # Non-target directories and loose files must be ignored.
            (target / "doc" / "debug" / "deps").mkdir(parents=True)
            (target / "tmp" / "debug" / "deps").mkdir(parents=True)
            (target / "package" / "debug" / "deps").mkdir(parents=True)
            (target / "tests" / "debug" / "deps").mkdir(parents=True)
            (target / "custom-profile" / "deps").mkdir(parents=True)
            (target / "CACHEDIR.TAG").write_text("Signature", encoding="utf-8")

            self.assertEqual(
                discover_clean_targets(target),
                [
                    (None, "debug"),
                    (None, "release"),
                    ("wasm32-unknown-unknown", "debug"),
                    ("wasm32-unknown-unknown", "release"),
                ],
            )

    def test_discover_clean_targets_missing_dir_returns_empty(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(discover_clean_targets(Path(tmp) / "missing"), [])

    def test_build_clean_commands_handles_profiles_targets_and_empty_inputs(
        self,
    ) -> None:
        self.assertEqual(build_clean_commands([], [(None, "debug")]), [])
        self.assertEqual(build_clean_commands(["blood-bridge"], []), [])

        cmds = build_clean_commands(
            ["blood-bridge", "poraui-protocol"],
            [(None, "debug"), ("wasm32-unknown-unknown", "release")],
            dry_run=True,
        )
        self.assertEqual(
            cmds,
            [
                [
                    "cargo",
                    "clean",
                    "--locked",
                    "--dry-run",
                    "-p",
                    "blood-bridge",
                    "-p",
                    "poraui-protocol",
                ],
                [
                    "cargo",
                    "clean",
                    "--locked",
                    "--dry-run",
                    "--release",
                    "--target",
                    "wasm32-unknown-unknown",
                    "-p",
                    "blood-bridge",
                    "-p",
                    "poraui-protocol",
                ],
            ],
        )


if __name__ == "__main__":
    unittest.main()
