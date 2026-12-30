#!/usr/bin/env python3
"""Unit and regression tests for delta-only, agent-readable release note generation."""

from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import release_notes as rn

ROOT = Path(__file__).resolve().parents[1]


def make_llms(entries: list[tuple[str, str, str]]) -> str:
    blocks = ["# PoraUI\n\n## API by qualified name\n"]
    for name, doc, decl in entries:
        blocks.append(f"### {name}\n\n{doc}\n\n```text\n{decl}\n```\n")
    return "\n".join(blocks)


def make_manifest_diff(**overrides) -> dict:
    base = {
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
    base.update(overrides)
    return base


def make_api_diff(**overrides) -> dict:
    base = {
        "breaking": [],
        "added": [],
        "changed": [],
        "removed_symbols": [],
    }
    base.update(overrides)
    return base


class ReleaseNotesTests(unittest.TestCase):
    def test_semver_sorting_handles_multi_digit_versions(self):
        tags = [(rn.parse_semver(t), t) for t in ("v0.1.2", "v0.1.10", "v0.1.9")]
        with patch.object(rn, "git_semver_tags", return_value=sorted(tags)):
            self.assertEqual(rn.resolve_prev_tag("0.1.11"), "v0.1.10")
            self.assertEqual(rn.resolve_prev_tag("0.1.10"), "v0.1.9")
            self.assertEqual(rn.resolve_prev_tag("0.1.2"), None)

    def test_fn_signature_formatting_only_change_is_ignored(self):
        old = rn.parse_llms_api(
            make_llms(
                [
                    (
                        "poraui.button",
                        "Old doc",
                        "pub fn button<Msg>(mut v: ui.View<Msg>, key: str)",
                    )
                ]
            )
        )
        new = rn.parse_llms_api(
            make_llms(
                [
                    (
                        "poraui.button",
                        "Updated doc",
                        "pub fn button<Msg>(\n    mut v: ui.View<Msg>,\n    key: str,\n)",
                    )
                ]
            )
        )
        diff = rn.diff_api(old, new)
        self.assertEqual(diff["breaking"], [])
        self.assertEqual(diff["added"], [])
        self.assertEqual(diff["changed"], [])

    def test_struct_and_enum_diff_classification_and_parser_edge_cases(self):
        old = rn.parse_llms_api(
            make_llms(
                [
                    (
                        "poraui.Alert",
                        "Alert options.",
                        """pub struct Alert {
    /// Title text.
    // internal note: ignore colons in // comments
    pub title: str
    pub radius: f32 = 12.0
    pub padding: f32 = 12.0
    pub legacy: bool = false
}""",
                    ),
                    (
                        "poraui.Point",
                        "Inline struct.",
                        "pub struct Point { pub x: f32, pub y: f32 }",
                    ),
                    (
                        "poraui.Harness",
                        "Generic struct.",
                        "pub struct Harness<A, Msg> {\n    pub model: A\n}",
                    ),
                    (
                        "poraui.PickerEvent",
                        "Picker events.",
                        """pub enum PickerEvent {
    // comment inside enum
    Open {
        trigger: ui.Id
        offset: f32 = 0.0
        cb: Result<(i32) -> i32, str>
    }
    Close
    LegacyVariant
}""",
                    ),
                    (
                        "poraui.core.Size",
                        "Sizes.",
                        "pub enum Size { Sm, Md, Lg }",
                    ),
                    (
                        "poraui.old_helper",
                        "Old helper.",
                        "pub fn old_helper() -> u32",
                    ),
                ]
            )
        )
        new = rn.parse_llms_api(
            make_llms(
                [
                    (
                        "poraui.Alert",
                        "Alert options.",
                        """pub struct Alert {
    pub title: str // trailing inline comment
    pub radius: Option<f32> = .None
    pub padding: f32 = 16.0
    pub compact: bool = false
    pub role: str
}""",
                    ),
                    (
                        "poraui.Point",
                        "Inline struct.",
                        "pub struct Point { pub x: f32, pub y: f32 }",
                    ),
                    (
                        "poraui.Harness",
                        "Generic struct.",
                        "pub struct Harness<A, Msg, Ctx> {\n    pub model: A\n}",
                    ),
                    (
                        "poraui.PickerEvent",
                        "Picker events.",
                        """pub enum PickerEvent {
    Open {
        trigger: ui.Id
        offset: f32 = 4.0
        cb: Result<(i32) -> i32, str>
        focus_target: bool = true
    }
    Close
    Dismiss
}""",
                    ),
                    (
                        "poraui.core.Size",
                        "Sizes.",
                        "pub enum Size { Sm, Md, Lg, Xl }",
                    ),
                    (
                        "poraui.new_helper",
                        "New helper.",
                        "pub fn new_helper(x: i32) -> i32",
                    ),
                ]
            )
        )
        diff = rn.diff_api(old, new)
        breaking_pairs = {(b["symbol"], b["reason"]) for b in diff["breaking"]}
        self.assertIn(("poraui.old_helper", "removed public `fn`"), breaking_pairs)
        self.assertIn(("poraui.Alert", "removed field `legacy`"), breaking_pairs)
        self.assertIn(
            ("poraui.Alert", "field `radius` type changed `f32 = 12.0` → `Option<f32> = .None`"),
            breaking_pairs,
        )
        self.assertIn(
            ("poraui.Alert", "added required field `role: str` (no default)"),
            breaking_pairs,
        )
        self.assertIn(
            (
                "poraui.Harness",
                "declaration header changed `pub struct Harness<A, Msg>` → `pub struct Harness<A, Msg, Ctx>`",
            ),
            breaking_pairs,
        )
        self.assertIn(("poraui.PickerEvent", "removed variant `LegacyVariant`"), breaking_pairs)
        self.assertIn(
            ("poraui.PickerEvent", "added variant `Dismiss` (update exhaustive `match` arms)"),
            breaking_pairs,
        )
        self.assertIn(
            ("poraui.core.Size", "added variant `Xl` (update exhaustive `match` arms)"),
            breaking_pairs,
        )
        self.assertNotIn("poraui.Point", {b["symbol"] for b in diff["breaking"]})
        self.assertIn("poraui.Alert.legacy", diff["removed_symbols"])
        self.assertIn("poraui.PickerEvent.LegacyVariant", diff["removed_symbols"])

        self.assertEqual([a["symbol"] for a in diff["added"]], ["poraui.new_helper"])

        changed_pairs = {(c["symbol"], c["reason"]) for c in diff["changed"]}
        self.assertIn(("poraui.Alert", "default `padding` changed `12.0` → `16.0`"), changed_pairs)
        self.assertIn(("poraui.Alert", "added optional field `compact: bool = false`"), changed_pairs)
        self.assertIn(
            ("poraui.PickerEvent", "variant `Open` default `offset` changed `0.0` → `4.0`"),
            changed_pairs,
        )
        self.assertIn(
            (
                "poraui.PickerEvent",
                "variant `Open` added optional field `focus_target: bool = true`",
            ),
            changed_pairs,
        )

    def test_manifest_and_workspace_parsing_handles_single_line_deps_nested_git_and_grants(self):
        old_ws = (
            'Workspace {\n    toolchain: "0.0.23"\n    grants: [\n'
            '        Grant { via: ["ui.terminal", "http"], caps: [.Clock] }\n    ]\n}\n'
        )
        new_ws = (
            'Workspace {\n    toolchain: "0.0.24"\n    grants: [\n'
            '        Grant { via: ["ui.terminal", "http"], caps: [.Clock, .Net] }\n    ]\n}\n'
        )
        old_pkg = (
            'Package {\n    name: "poraui"\n    version: "0.1.5"\n    caps: []\n'
            '    test_deps: [Dep { name: "poraui.scene" }]\n'
            '    deps: [Dep { name: "ext", source: .Git { url: "https://x/y.git", tag: "v1" }, allow_ffi: false }]\n'
            "}\n"
        )
        new_pkg = (
            'Package {\n    name: "poraui"\n    version: "0.1.6"\n    caps: [.Fs]\n'
            '    test_deps: [Dep { name: "poraui.scene" }, Dep { name: "other" }]\n'
            '    deps: [Dep { name: "ext", source: .Git { url: "https://x/y.git", tag: "v1" }, allow_ffi: true }]\n'
            "}\n"
        )
        files = {
            ("v0.1.5", "workspace.blood"): old_ws,
            (None, "workspace.blood"): new_ws,
            ("v0.1.5", "packages/components/package.blood"): old_pkg,
            (None, "packages/components/package.blood"): new_pkg,
            (None, "packages/extra/package.blood"): 'Package { name: "poraui.extra", caps: [], deps: [] }\n',
        }
        with (
            patch.object(
                rn,
                "list_published_manifest_paths",
                side_effect=lambda ref: (
                    ["packages/components/package.blood"]
                    if ref == "v0.1.5"
                    else ["packages/components/package.blood", "packages/extra/package.blood"]
                ),
            ),
            patch.object(rn, "read_repo_file", side_effect=lambda ref, p: files.get((ref, p))),
        ):
            mdiff = rn.diff_manifests("v0.1.5", None)

        self.assertTrue(mdiff["toolchain_changed"])
        self.assertEqual(mdiff["toolchain_before"], "0.0.23")
        self.assertEqual(mdiff["toolchain_after"], "0.0.24")
        self.assertEqual(mdiff["packages_added"], ["poraui.extra"])
        self.assertEqual(len(mdiff["packages_changed"]), 1)
        reasons = "; ".join(mdiff["packages_changed"][0]["reasons"])
        self.assertIn("caps", reasons)
        self.assertIn("allow_ffi: true", reasons)
        self.assertNotIn("poraui.scene", reasons)
        self.assertEqual(len(mdiff["grants_added"]), 1)
        self.assertEqual(len(mdiff["grants_removed"]), 1)
        self.assertTrue(mdiff["has_breaking_changes"])

        # Single-line manifest with caps/deps and multiline Dep with nested caps must parse accurately.
        single = rn.parse_package_manifest(
            'Package { name: "poraui.extra", caps: [.Fs], deps: [Dep { name: "poraui.core" }] }'
        )
        self.assertEqual(single["caps"], [".Fs"])
        self.assertEqual(single["deps"], ['Dep { name: "poraui.core" }'])
        nested_dep = rn.parse_package_manifest(
            'Package {\n    name: "poraui.demo"\n    deps: [\n        Dep {\n            name: "ui.terminal"\n            caps: [.Net]\n        }\n    ]\n}\n'
        )
        self.assertEqual(nested_dep["caps"], [])
        self.assertEqual(len(nested_dep["deps"]), 1)

    def test_validation_enforces_boundaries_grants_todos_removed_members_and_code_links(self):
        cur_api = rn.parse_llms_api(
            make_llms(
                [
                    ("poraui.Alert", "Alert.", "pub struct Alert {\n    pub radius: Option<f32> = .None\n}"),
                    ("poraui.AlertDialog", "Dialog.", "pub struct AlertDialog {\n    pub open: bool = false\n}"),
                    ("poraui.PickerEvent", "Events.", "pub enum PickerEvent {\n    Close\n}"),
                ]
            )
        )
        api_diff = make_api_diff(
            breaking=[
                {"symbol": "poraui.Alert", "reason": "removed field `legacy`"},
                {"symbol": "poraui.PickerEvent", "reason": "removed variant `Old`"},
            ],
            removed_symbols=["poraui.Alert.legacy", "poraui.PickerEvent.Old"],
        )
        manifest_diff = make_manifest_diff(
            toolchain_after="0.0.24",
            toolchain_changed=True,
            grants_added=['Grant { via: ["ui.terminal"], caps: [.Net] }'],
            packages_changed=[
                {"package": "poraui", "path": "packages/components/package.blood", "reasons": ["caps `[]` → `[.Fs]`"]}
            ],
            has_breaking_changes=True,
        )

        # Prefix collision: mentioning poraui.AlertDialog must NOT satisfy breaking changes on poraui.Alert or package `poraui`.
        bad_entry = {
            "version": "0.2.0",
            "previous": "v0.1.5",
            "summary": "TODO: finish summary with relative [link](agents/components.md).",
            "breaking": [
                {
                    "scope": "poraui.AlertDialog",
                    "symbols": ["poraui.AlertDialog"],
                    "text": "Changed `poraui.AlertDialog` only.",
                    "migration": "No change.",
                }
            ],
            "new": [
                {
                    "scope": "poraui.nonexistent_fn",
                    "symbols": ["poraui.nonexistent_fn"],
                    "text": "Verify downloaded assets against SHA256SUMS.txt.",
                }
            ],
            "changed": [],
            "fixed": [],
        }
        rendered = rn.render_release_notes(bad_entry, "v0.1.5", manifest_diff, api_diff)
        with patch.object(rn, "extract_previous_bullet_texts", return_value=set()):
            errors = rn.validate_entry(
                bad_entry, "0.2.0", "v0.1.5", cur_api, manifest_diff, api_diff, rendered
            )
        joined = "\n".join(errors)
        self.assertIn("`summary` still contains TODO", joined)
        self.assertIn("`poraui.Alert`", joined)
        self.assertIn("`poraui.PickerEvent`", joined)
        self.assertIn("Manifest change on package `poraui`", joined)
        self.assertIn("Workspace `grants` changed", joined)
        self.assertIn("toolchain", joined.lower())
        self.assertIn("poraui.nonexistent_fn", joined)
        self.assertIn("boilerplate", joined.lower())
        self.assertIn("Relative Markdown link", joined)

        # Complete breaking entry using removed struct field / enum variant + inline code `[0](x)` must pass.
        good_entry = {
            "version": "0.2.0",
            "previous": "v0.1.5",
            "summary": "Upgrade Blood toolchain to 0.0.24 and clean up legacy Alert/PickerEvent APIs.",
            "breaking": [
                {
                    "scope": "poraui.Alert",
                    "symbols": ["poraui.Alert.legacy"],
                    "text": "Removed `poraui.Alert.legacy` and `poraui.PickerEvent.Old`; `callbacks[0](event)` stays valid.",
                    "migration": "Drop `legacy` from `poraui.Alert` and remove `.Old` match arms on `poraui.PickerEvent`.",
                },
                {
                    "scope": "workspace.blood",
                    "symbols": ["poraui"],
                    "text": "Blood toolchain moved to `0.0.24`, package `poraui` now requires `.Fs`, and delegated `grants` changed.",
                    "migration": "Update `workspace.blood` to `0.0.24` and refresh `poraui` caps and `grants` in `package.blood`.",
                },
            ],
            "new": [],
            "changed": [],
            "fixed": [],
        }
        good_rendered = rn.render_release_notes(good_entry, "v0.1.5", manifest_diff, api_diff)
        with patch.object(rn, "extract_previous_bullet_texts", return_value=set()):
            self.assertEqual(
                rn.validate_entry(
                    good_entry, "0.2.0", "v0.1.5", cur_api, manifest_diff, api_diff, good_rendered
                ),
                [],
            )
        self.assertIn("**Migration:**", good_rendered)
        self.assertNotIn("## New", good_rendered)

        # Code-labeled relative link must still be rejected, and non-string symbols must not crash.
        self.assertTrue(rn.validate_rendered_markdown("See [`guide`](agents/workflow.md)."))
        self.assertTrue(rn._mentions_package("Updated capabilities for poraui.", "poraui"))
        self.assertFalse(rn._mentions_package("Updated poraui.Alert.", "poraui"))
        non_str_entry = dict(good_entry, breaking=[{"scope": "poraui", "symbols": [123], "text": "x", "migration": "y"}])
        errs = rn.validate_entry(non_str_entry, "0.2.0", "v0.1.5", cur_api, make_manifest_diff(), make_api_diff())
        self.assertTrue(any("symbols must be a list of strings" in e for e in errs), errs)

    def test_validation_rejects_bullet_copied_from_previous_release(self):
        cur_api = rn.parse_llms_api(make_llms([("poraui.tabs", "Tabs.", "pub fn tabs()")]))
        entry = {
            "version": "0.1.6",
            "previous": "v0.1.5",
            "summary": "Small tabs fix.",
            "breaking": [],
            "new": [],
            "changed": [],
            "fixed": [
                {
                    "scope": "poraui.tabs",
                    "symbols": ["poraui.tabs"],
                    "text": "Copied verbatim from the previous release.",
                }
            ],
        }
        rendered = rn.render_release_notes(entry, "v0.1.5", make_manifest_diff(), make_api_diff())
        with patch.object(
            rn,
            "extract_previous_bullet_texts",
            return_value={"copied verbatim from the previous release."},
        ):
            errors = rn.validate_entry(
                entry, "0.1.6", "v0.1.5", cur_api, make_manifest_diff(), make_api_diff(), rendered
            )
        self.assertTrue(any("duplicates a bullet verbatim" in e for e in errors), errors)

    def test_initial_release_omits_unchanged_wording_and_renders_notice(self):
        entry = {
            "version": "0.1.0",
            "previous": None,
            "notice": "**Advisory:** Upgrade to `v0.1.1`.",
            "summary": "Initial release.",
            "breaking": [],
            "new": [{"scope": "poraui", "symbols": ["poraui"], "text": "Initial component library."}],
            "changed": [],
            "fixed": [],
        }
        md = rn.render_release_notes(
            entry,
            None,
            make_manifest_diff(),
            make_api_diff(added=[{"symbol": "poraui.button", "kind": "fn", "signature": "pub fn button()"}]),
        )
        self.assertIn("> **Advisory:** Upgrade to `v0.1.1`.", md)
        self.assertNotIn("(unchanged)", md)
        self.assertNotIn("are unchanged", md)
        self.assertIn("## Public API Surface (`v0.1.0`)", md)

    def test_first_release_after_flat_layout_explains_how_to_repin(self):
        entry = {"version": "0.3.0", "summary": "First.", "breaking": [], "new": [], "changed": [], "fixed": []}
        first = rn.render_release_notes(entry, rn.LAST_FLAT_TAG, make_manifest_diff(), make_api_diff())
        self.assertIn('to `tag: "v0.3.0"` with `bindings/blood/…` paths', first)
        self.assertNotIn('Update `tag:', first)
        later = rn.render_release_notes(entry, "v0.2.9", make_manifest_diff(), make_api_diff())
        self.assertIn('Update `tag: "v0.2.9"` → `tag: "v0.3.0"`', later)

    def test_draft_entry_and_commit_classification(self):
        self.assertEqual(rn.classify_commit_subject("feat(tabs)!: new tab API (#12)"), ("breaking", "tabs", "new tab API"))
        self.assertEqual(rn.classify_commit_subject("feat(alert): add action slot (#6)"), ("new", "alert", "add action slot"))
        self.assertEqual(rn.classify_commit_subject("fix(wasm): wrap text (#8)"), ("fixed", "wasm", "wrap text"))
        mdiff = make_manifest_diff(
            packages_added=["poraui.extra"],
            packages_removed=["poraui.old"],
            grants_added=['Grant { via: ["ui.terminal"], caps: [.Clock] }'],
            has_breaking_changes=True,
        )
        with patch.object(rn, "git_output", return_value="feat(nav): add breadcrumb\nchore(release): bump\n"):
            draft = rn.draft_entry("0.2.0", "v0.1.5", "HEAD", mdiff, make_api_diff())
        self.assertTrue(any(i["scope"] == "poraui.old" for i in draft["breaking"]))
        self.assertTrue(any("grants" in i["text"] for i in draft["breaking"]))
        self.assertTrue(any(i["scope"] == "poraui.extra" for i in draft["new"]))
        self.assertTrue(any(i["scope"] == "nav" for i in draft["new"]))
        self.assertFalse(any("bump" in i["text"] for i in draft["changed"]))

    def test_malformed_entry_reports_validation_error_instead_of_keyerror(self):
        cur_api = rn.parse_llms_api(make_llms([("poraui.tabs", "Tabs.", "pub fn tabs()")]))
        bad_json = json.dumps({"version": "0.1.5", "previous": "v0.1.4", "breaking": [{"scope": "x", "text": "y"}]})
        fake_path = patch.object(Path, "is_file", return_value=True)
        fake_read = patch.object(Path, "read_text", return_value=bad_json)
        with fake_path, fake_read:
            with self.assertRaises(SystemExit) as ctx:
                rn.load_and_validate_entry("0.1.5", "v0.1.4", cur_api, make_manifest_diff(), make_api_diff())
        self.assertIn("Release notes validation failed:", str(ctx.exception))
        self.assertIn("breaking[0].migration", str(ctx.exception))

    def test_cli_check_and_ref_guardrails(self):
        # Historical --check --ref validates v0.1.3 cleanly without comparing to docs/release.md.
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = rn.main(["--version", "0.1.3", "--ref", "v0.1.3", "--check"])
        self.assertEqual(rc, 0)
        self.assertIn("Release notes verified for v0.1.3", buf.getvalue())

        # --check --json on a missing version must fail (exit non-zero), not silently return JSON 0.
        with self.assertRaises(SystemExit) as ctx:
            rn.main(["--version", "9.9.9", "--check", "--json"])
        self.assertIn("Missing release notes source", str(ctx.exception))

        # Rendering a non-current version without --stdout/--json refuses to overwrite docs/release.md.
        with self.assertRaises(SystemExit) as ctx:
            rn.main(["--version", "0.1.3", "--ref", "v0.1.3"])
        self.assertIn("Refusing to overwrite docs/release.md", str(ctx.exception))

    def test_all_backfilled_releases_and_historical_diffs_validate(self):
        for ver in ("0.1.0", "0.1.1", "0.1.2", "0.1.3", "0.1.4", "0.1.5"):
            rendered = rn.verify_current(ver, None, f"v{ver}")
            self.assertIn(f"# PoraUI v{ver}", rendered)
            self.assertIn("## Breaking Changes", rendered)
            self.assertNotIn("SHA256SUMS.txt", rendered)

        prev, _, _, diff_013, _, _ = rn.load_diff_context("0.1.3", None, "v0.1.3")
        self.assertEqual(prev, "v0.1.2")
        self.assertEqual(
            {b["symbol"] for b in diff_013["breaking"]},
            {
                "poraui.Alert",
                "poraui.DateEvent",
                "poraui.PickerEvent",
                "poraui.core.TimeSegment",
                "poraui.theme.Theme",
            },
        )
        self.assertEqual(len(diff_013["added"]), 50)
        self.assertEqual(len(diff_013["changed"]), 20)

        prev, _, _, diff_014, _, _ = rn.load_diff_context("0.1.4", None, "v0.1.4")
        self.assertEqual(prev, "v0.1.3")
        self.assertEqual(diff_014["breaking"], [])
        self.assertEqual(
            [a["symbol"] for a in diff_014["added"]],
            [
                "poraui.alert_with_action",
                "poraui.core.inter_advance_bytes",
                "poraui.core.inter_advance_str",
                "poraui.core.inter_glyph_advance",
            ],
        )
        self.assertEqual(len(diff_014["changed"]), 3)

        # Current release verifies byte-for-byte against docs/release.md for any active VERSION.
        cur_ver = rn.current_version()
        cur_prev = rn.resolve_prev_tag(cur_ver)
        rendered = rn.verify_current()
        self.assertIn("## Upgrade Summary", rendered)
        if cur_prev:
            self.assertIn(f"## Public API Diff (`{cur_prev}` → `v{cur_ver}`)", rendered)

    def test_shallow_clone_missing_prev_tag_gives_clear_error(self):
        cur_api = rn.parse_llms_api(make_llms([("poraui.tabs", "Tabs.", "pub fn tabs()")]))
        entry = {
            "version": "0.1.5",
            "previous": "v0.1.4",
            "summary": "Tabs polish.",
            "breaking": [],
            "new": [],
            "changed": [],
            "fixed": [{"scope": "poraui.tabs", "symbols": ["poraui.tabs"], "text": "Fixed tab height."}],
        }
        rendered = rn.render_release_notes(entry, None, make_manifest_diff(), make_api_diff())
        errors = rn.validate_entry(entry, "0.1.5", None, cur_api, make_manifest_diff(), make_api_diff(), rendered)
        self.assertTrue(any("git fetch --tags" in e for e in errors), errors)

    def test_post_release_branch_pins_validation_to_tagged_version(self):
        with (
            patch.dict("os.environ", {}, clear=False),
            patch.object(rn, "git_output", side_effect=["aaa111\n", "bbb222\n"]),
        ):
            self.assertEqual(rn.resolve_target_ref("0.1.5", None), ("v0.1.5", True))
        with (
            patch.dict("os.environ", {"GITHUB_REF_NAME": "v0.1.5"}, clear=False),
            patch.object(rn, "git_output", side_effect=["aaa111\n", "bbb222\n"]),
        ):
            self.assertEqual(rn.resolve_target_ref("0.1.5", None), (None, False))

    def test_ci_release_script_enforces_release_notes_check(self):
        release_py = (ROOT / "scripts/ci/release.py").read_text(encoding="utf-8")
        self.assertIn("verify_current(VERSION)", release_py)
        repo_root = ROOT.parent.parent if (ROOT.parent.parent / ".github").is_dir() else ROOT
        release_yml = (repo_root / ".github/workflows/release.yml").read_text(encoding="utf-8")
        self.assertIn("fetch-depth: 0", release_yml)


if __name__ == "__main__":
    unittest.main(verbosity=2)
