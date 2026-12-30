#!/usr/bin/env python3
"""Unit tests for scripts/check_rust_consumers.py."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_rust_consumers as crc


class CheckRustConsumersTests(unittest.TestCase):
    def test_render_consumer_manifest_uses_single_git_tag(self):
        manifest = crc.render_consumer_manifest(
            "consumer-gpui", "poraui-gpui", crc.UPSTREAM, "v0.3.0"
        )
        self.assertIn(
            'poraui-gpui = { git = "https://github.com/Porabuild/PoraUI.git", tag = "v0.3.0" }',
            manifest,
        )
        rune_manifest = crc.render_consumer_manifest(
            "consumer-rune", "poraui-rune", crc.UPSTREAM, "v0.3.0"
        )
        self.assertIn(
            'poraui-rune = { git = "https://github.com/Porabuild/PoraUI.git", tag = "v0.3.0" }',
            rune_manifest,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
