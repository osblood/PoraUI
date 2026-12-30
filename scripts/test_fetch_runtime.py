#!/usr/bin/env python3
"""Unit tests for scripts/fetch_runtime.py."""

from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_runtime as fr


class FetchRuntimeTests(unittest.TestCase):
    def test_detect_target_and_names(self):
        self.assertEqual(fr.detect_target("Darwin", "arm64"), "aarch64-apple-darwin")
        self.assertEqual(fr.detect_target("Windows", "AMD64"), "x86_64-pc-windows-msvc")
        self.assertEqual(fr.detect_target("Linux", "x86_64"), "x86_64-unknown-linux-gnu")
        self.assertEqual(fr.detect_target("Linux", "aarch64"), "aarch64-unknown-linux-gnu")
        self.assertEqual(
            fr.asset_name_for_target("0.3.0", "x86_64-pc-windows-msvc"),
            "poraui-bridge-0.3.0-x86_64-pc-windows-msvc.dll",
        )
        self.assertEqual(
            fr.lib_filename_for_target("x86_64-pc-windows-msvc"),
            "poraui_bridge.dll",
        )
        self.assertEqual(
            fr.lib_filename_for_target("aarch64-apple-darwin"),
            "libporaui_bridge.dylib",
        )
        self.assertEqual(
            fr.lib_filename_for_target("x86_64-unknown-linux-gnu"),
            "libporaui_bridge.so",
        )
        with self.assertRaises(ValueError):
            fr.detect_target("Linux", "riscv64")

    def test_default_cache_dir_matches_rust_contract(self):
        self.assertEqual(
            fr.default_cache_dir("0.3.0", env={"LOCALAPPDATA": "/app/local"}, system="Windows"),
            Path("/app/local/poraui/v0.3.0"),
        )
        self.assertEqual(
            fr.default_cache_dir("0.3.0", env={"HOME": "/Users/dev"}, system="Darwin"),
            Path("/Users/dev/Library/Caches/poraui/v0.3.0"),
        )
        self.assertEqual(
            fr.default_cache_dir("0.3.0", env={"HOME": "/home/dev"}, system="Linux"),
            Path("/home/dev/.cache/poraui/v0.3.0"),
        )
        self.assertEqual(
            fr.default_cache_dir(
                "0.3.0",
                env={"XDG_CACHE_HOME": "/tmp/xdg", "HOME": "/home/dev"},
                system="Linux",
            ),
            Path("/tmp/xdg/poraui/v0.3.0"),
        )

    def test_fetch_verifies_sha256_caches_and_rejects_corruption(self):
        with tempfile.TemporaryDirectory(prefix="poraui-fetch-test-") as tmp:
            base = Path(tmp)
            rel_dir = base / "releases" / "v0.3.0"
            rel_dir.mkdir(parents=True)
            asset_name = fr.asset_name_for_target("0.3.0", "x86_64-unknown-linux-gnu")
            payload = b"poraui-bridge-binary-fixture"
            digest = hashlib.sha256(payload).hexdigest()
            (rel_dir / asset_name).write_bytes(payload)
            (rel_dir / "SHA256SUMS.txt").write_text(f"{digest}  {asset_name}\n", encoding="utf-8")

            out_dir = base / "cache"
            installed = fr.fetch_runtime(
                version="0.3.0",
                target="x86_64-unknown-linux-gnu",
                out_dir=out_dir,
                base_url=(base / "releases").as_uri(),
            )
            self.assertEqual(installed, (out_dir / "libporaui_bridge.so").resolve())
            self.assertEqual(installed.read_bytes(), payload)

            # Corrupt remote asset -> --force must reject SHA-256 mismatch and keep prior file intact.
            (rel_dir / asset_name).write_bytes(b"tampered")
            with self.assertRaises(RuntimeError):
                fr.fetch_runtime(
                    version="0.3.0",
                    target="x86_64-unknown-linux-gnu",
                    out_dir=out_dir,
                    base_url=(base / "releases").as_uri(),
                    force=True,
                )
            self.assertEqual(installed.read_bytes(), payload)


if __name__ == "__main__":
    unittest.main(verbosity=2)
