#!/usr/bin/env python3
"""Unit and workflow tests for one-click version bumping and automated release notes."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import bump_release as br
import installations
import release_notes as rn
import yaml

ROOT = Path(__file__).resolve().parents[1]


class BumpReleaseTests(unittest.TestCase):
    def test_compute_next_version_bumps_and_rejects_non_increasing_versions(self):
        self.assertEqual(br.compute_next_version("0.1.5", bump="patch"), "0.1.6")
        self.assertEqual(br.compute_next_version("0.1.5", bump="minor"), "0.2.0")
        self.assertEqual(br.compute_next_version("0.1.5", bump="major"), "1.0.0")
        self.assertEqual(br.compute_next_version("0.1.5", explicit="v0.2.3"), "0.2.3")
        for bad in ("0.1.5", "0.1.4", "0.0.9", "not-a-version"):
            with self.assertRaises(ValueError):
                br.compute_next_version("0.1.5", explicit=bad)

    def test_bump_version_files_updates_every_release_file_cleanly(self):
        cur = rn.current_version()
        nxt = br.compute_next_version(cur, bump="patch")
        with tempfile.TemporaryDirectory(prefix="blood-bump-test-") as tmp:
            repo = Path(tmp)
            clone = repo / "bindings/blood"
            for rel in (
                "scripts/docs.py",
                "scripts/installations.py",
                "gallery/overview.blood",
                "gallery/shell.blood",
                "packages/poraui_bridge/host.blood",
            ):
                dest = clone / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / rel, dest)
            sources = br.install_docs(ROOT)
            self.assertEqual(len(sources), 4)
            for src in sources:
                dest = repo / src.relative_to(ROOT.parent.parent)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)
            manifests = br.package_manifest_paths(ROOT)
            self.assertEqual(len(manifests), 16)
            for src in manifests:
                dest = clone / src.relative_to(ROOT)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)

            touched = br.bump_version_files(cur, nxt, root=clone)
            self.assertEqual(len(touched), 25)
            self.assertIn(f'VERSION = "{nxt}"', (clone / "scripts/docs.py").read_text(encoding="utf-8"))
            self.assertIn(f'"version", "v{nxt}"', (clone / "gallery/overview.blood").read_text(encoding="utf-8"))
            self.assertIn(f'"version", "v{nxt} · Blood ', (clone / "gallery/shell.blood").read_text(encoding="utf-8"))
            self.assertIn(
                f'pub const BRIDGE_PROTOCOL_VERSION: str = "{nxt}"',
                (clone / "packages/poraui_bridge/host.blood").read_text(encoding="utf-8"),
            )
            readme_block = (
                (clone / "README.md")
                .read_text(encoding="utf-8")
                .split("```blood\n", 1)[1]
                .split("\n```", 1)[0]
            )
            self.assertEqual(readme_block.count(f'tag: "v{nxt}"'), 3)
            self.assertIn(f'REF = "v{nxt}"', (clone / "scripts/installations.py").read_text(encoding="utf-8"))
            for doc in br.install_docs(clone):
                self.assertNotIn(installations.REF, doc.read_text(encoding="utf-8"), doc)
            for binding in ("rune", "gpui"):
                cargo = (repo / f"bindings/{binding}/README.md").read_text(encoding="utf-8")
                self.assertIn(f'tag = "v{nxt}"', cargo)
            self.assertIn(f"git checkout v{nxt}\n", (repo / "README.md").read_text(encoding="utf-8"))

            # A later release moves the snippets from one tag to the next.
            following = br.compute_next_version(nxt, bump="minor")
            br.bump_version_files(nxt, following, root=clone)
            for doc in br.install_docs(clone):
                text = doc.read_text(encoding="utf-8")
                self.assertNotIn(f'"v{nxt}"', text, doc)
                self.assertIn(f'"v{following}"', text, doc)
            for manifest in br.package_manifest_paths(clone):
                self.assertIn(f'version: "{following}"', manifest.read_text(encoding="utf-8"))

    def test_install_docs_share_one_pin(self):
        blood, root, *_ = texts = [p.read_text(encoding="utf-8") for p in br.install_docs(ROOT)]
        for text in texts:
            pins = re.findall(r'\b(?:rev|tag)(?:: | = )"([^"]+)"|^git checkout (\S+)$', text, re.MULTILINE)
            self.assertEqual({a or b for a, b in pins}, {installations.REF})
        manifest = blood.split("```blood\n", 1)[1].split("\n```", 1)[0]
        self.assertIn(manifest, root)

    def test_auto_entry_produces_valid_todo_free_notes_including_breaking_migrations(self):
        prev, cur_api, mdiff, adiff, effective_ref, _ = rn.load_diff_context(
            "0.1.3", None, "v0.1.3"
        )
        entry = rn.auto_entry("0.1.3", prev, effective_ref, mdiff, adiff)
        rendered = rn.render_release_notes(entry, prev, mdiff, adiff)
        with patch.object(rn, "extract_previous_bullet_texts", return_value=set()):
            errors = rn.validate_entry(entry, "0.1.3", prev, cur_api, mdiff, adiff, rendered)
        self.assertEqual(errors, [])
        self.assertNotIn("TODO", rendered)
        self.assertIn("**Migration:**", rendered)
        self.assertEqual(len(entry["breaking"]), 6)

    def test_auto_entry_rejects_empty_release_with_no_changes(self):
        empty_api = {"breaking": [], "added": [], "changed": [], "removed_symbols": []}
        empty_manifest = {
            "toolchain_before": "0.0.23",
            "toolchain_after": "0.0.23",
            "toolchain_changed": False,
            "grants_added": [],
            "grants_removed": [],
            "packages_added": [],
            "packages_removed": [],
            "packages_changed": [],
            "has_breaking_changes": False,
        }
        with patch.object(rn, "git_output", return_value=""):
            with self.assertRaises(RuntimeError):
                rn.auto_entry("0.1.6", "v0.1.5", None, empty_manifest, empty_api)

    def test_auto_entry_sanitizes_raw_commits_and_preserves_mandatory_breaking_entries(self):
        cur_api = rn.parse_llms_api(
            "# PoraUI\n\n## API by qualified name\n\n### poraui.Alert\n\nAlert.\n\n```text\npub struct Alert {\n    pub radius: Option<f32> = .None\n}\n```\n"
        )
        api_diff = {
            "breaking": [
                {
                    "symbol": "poraui.Alert",
                    "reason": "field `radius` type changed `f32 = 12.0` → `Option<f32> = .None`",
                }
            ],
            "added": [],
            "changed": [],
            "removed_symbols": [],
        }
        mdiff = {
            "toolchain_before": "0.0.23",
            "toolchain_after": "0.0.23",
            "toolchain_changed": False,
            "grants_added": [],
            "grants_removed": [],
            "packages_added": [],
            "packages_removed": [],
            "packages_changed": [],
            "has_breaking_changes": False,
        }
        raw_commits = "\n".join(
            [
                "fix(   ): handle poraui.private_helper rename and [doc](agents/workflow.md)",
                "feat(TODO): add poraui.Alert polish",
                "chore(release): PoraUI v0.1.6",
            ]
        )
        with (
            patch.object(rn, "git_output", return_value=raw_commits),
            patch.object(
                rn,
                "extract_previous_bullet_texts",
                return_value={
                    "`poraui.alert` field `radius` type changed `f32 = 12.0` → `option<f32> = .none`."
                },
            ),
        ):
            entry = rn.auto_entry("0.1.6", "v0.1.5", None, mdiff, api_diff, cur_api=cur_api)
        rendered = rn.render_release_notes(entry, "v0.1.5", mdiff, api_diff)
        with patch.object(rn, "extract_previous_bullet_texts", return_value=set()):
            errors = rn.validate_entry(entry, "0.1.6", "v0.1.5", cur_api, mdiff, api_diff, rendered)
        self.assertEqual(errors, [])
        self.assertEqual(len(entry["breaking"]), 1)

    def test_auto_reuses_pre_curated_json_and_dry_run_is_independent_of_head_commits(self):
        # Verify --auto reuses an existing curated file (v0.1.5.json) when --stdout is passed.
        res = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/release_notes.py"),
                "--version",
                "0.1.5",
                "--ref",
                "v0.1.5",
                "--auto",
                "--stdout",
            ],
            cwd=ROOT,
            capture_output=True,
        )
        self.assertEqual(res.returncode, 0, res.stderr.decode("utf-8", "replace"))
        expected = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/release_notes.py"),
                "--version",
                "0.1.5",
                "--ref",
                "v0.1.5",
                "--stdout",
            ],
            cwd=ROOT,
            capture_output=True,
        )
        self.assertEqual(expected.returncode, 0, expected.stderr.decode("utf-8", "replace"))
        self.assertEqual(
            res.stdout.decode("utf-8").replace("\r\n", "\n"),
            expected.stdout.decode("utf-8").replace("\r\n", "\n"),
        )

        # Deterministic --dry-run test that does not depend on unreleased commits past the latest tag.
        with (
            patch.object(br.rn, "current_version", return_value="0.1.5"),
            patch.object(br.rn, "git_output", return_value=None),
            patch.object(br.rn, "resolve_prev_tag", return_value="v0.1.5"),
            patch.object(br.subprocess, "run") as mock_run,
        ):
            rc = br.main(["--bump", "patch", "--summary", "- Fix crash", "--dry-run"])
        self.assertEqual(rc, 0)
        called_cmd = mock_run.call_args[0][0]
        self.assertIn("--auto", called_cmd)
        self.assertIn("--stdout", called_cmd)
        self.assertIn("--summary=- Fix crash", called_cmd)

    def test_single_release_workflow_and_ci_wiring(self):
        repo_root = ROOT.parent.parent if (ROOT.parent.parent / ".github").is_dir() else ROOT
        release_wf = yaml.safe_load((repo_root / ".github/workflows/release.yml").read_text(encoding="utf-8"))
        ci_wf = yaml.safe_load((repo_root / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
        triggers = release_wf[True] if True in release_wf else release_wf["on"]
        self.assertIn("workflow_dispatch", triggers)
        self.assertIn("push", triggers)
        inputs = triggers["workflow_dispatch"]["inputs"]
        for key in ("bump", "version", "summary", "dry_run"):
            self.assertIn(key, inputs)
        self.assertEqual(set(release_wf["jobs"]), {"stage", "build", "publish", "cleanup"})
        self.assertEqual(release_wf["jobs"]["build"]["uses"], "./.github/workflows/ci.yml")

        ci_triggers = ci_wf[True] if True in ci_wf else ci_wf["on"]
        self.assertIn("ref", ci_triggers["workflow_call"]["inputs"])
        setup_text = (ROOT / "scripts/ci/setup.py").read_text(encoding="utf-8")
        self.assertIn("--compiler-only", setup_text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
