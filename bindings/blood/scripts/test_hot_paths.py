#!/usr/bin/env python3
"""Reject per-row work that scales with the source, selection or query on a redraw."""

import argparse
import copy
import hashlib
import importlib.util
import io
import re
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import docs
import yaml
from frame_bench import host_samples
from measure import windows_hardware
from native_ir import elf_blood_deplibs
from performance_report import windows_backend

ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parent.parent if (ROOT.parent.parent / ".github").is_dir() else ROOT
sys.path.insert(0, str(ROOT / "scripts/ci"))
import verify

COMPONENTS = ROOT / "packages/components"
SOURCES = (
    "collection.blood",
    "forms/list_box.blood",
    "display/table.blood",
    "overlays/picker.blood",
)
LOOP = re.compile(r"\b(?:for\s+[^{}\n]+?\s+in\s+[^{}]+|while\s+[^{}]+|loop\s*)\{")
FUNCTION = re.compile(
    r"(?m)^(?:(?:pub|priv)\s+)?fn\s+([\w.]+)(?:<[^{}]*?>)?\([^{}]*?\)[^{]*\{"
)
STYLE = re.compile(
    r"\.\s*(?:style|style_ix)\s*\(|\b(?:row_styles|status_styles|all_badges)\s*\("
)
FOLD = re.compile(
    r"\b(?:Filter\s*\.\s*query|folded|casefold|fold_char|lowercase|search|to_lower|fold_query)\s*\("
)
SCAN = re.compile(
    r"\b(?:selected|keys|selection)\s*\.\s*(?:items(?:_view)?|iter|find|any|position|collect|to_vec)\s*\("
)
GATE = "github.event_name == 'push' && github.ref == 'refs/heads/main'"


def code(text):
    return re.sub(
        r'//[^\n]*|"(?:\\.|[^"\\])*"|/\*.*?\*/',
        lambda m: "\n" * m[0].count("\n") + " ",
        text,
        flags=re.DOTALL,
    )


def body(text, start):
    depth = 1
    for pos in range(start, len(text)):
        if text[pos] == "{":
            depth += 1
        if text[pos] == "}":
            depth -= 1
        if depth == 0:
            return text[start:pos]
    raise ValueError("Unbalanced block")


def functions(text):
    return {match[1]: body(text, match.end()) for match in FUNCTION.finditer(text)}


def problems(text):
    clean = code(text)
    errors = []
    funcs = functions(clean)
    for loop in LOOP.finditer(clean):
        inner = body(clean, loop.end())
        # Follow local row helpers too. A nested closure can otherwise hide
        # expensive style construction behind a single call expression.
        seen = set()
        todo = [inner]
        while todo:
            piece = todo.pop()
            for rule, name in [
                (STYLE, "row style"),
                (SCAN, "selection scan"),
                (FOLD, "query fold"),
            ]:
                if rule.search(piece):
                    errors.append((clean.count("\n", 0, loop.start()) + 1, name))
            for fn in re.findall(r"(?<![.\w])(\w+)\s*\(", piece):
                if fn in funcs and fn not in seen:
                    todo.append(funcs[fn])
                    seen.add(fn)
    return errors


# Full-tier jobs may skip pull requests and nothing else.
FULL_TIER = "github.event_name != 'pull_request'"
# Steps that run checks may only choose between the two host shells.
CHECK = re.compile(r"verify\.py|check_webgpu\.mjs|check_brand_guard\.py|check_rust_consumers\.py|cargo test")
HOSTS = ("", "runner.os != 'Windows'", "runner.os == 'Windows'")


def split_problems(ci):
    """Work the Linux job hands off with --split must run elsewhere, completely."""
    rows = []
    for job in ci["jobs"].values():
        if any("verify.py ${{ matrix.run }}" in s.get("run", "") for s in job["steps"]):
            rows += [row["run"] for row in job["strategy"]["matrix"]["include"]]
    errors = []
    if rows.count("consumer") != 1:
        errors.append("consumer install is not covered once")
    shards = [
        tuple(map(int, row.rsplit(" ", 1)[1].split("/")))
        for row in rows
        if row.startswith("docs-link --shard ")
    ]
    totals = {total for _, total in shards}
    if len(totals) != 1 or sorted(i for i, _ in shards) != list(
        range(1, max(totals, default=0) + 1)
    ):
        errors.append(f"sample shards are incomplete: {sorted(shards)}")
    return errors


def plan(*argv, ref="branch"):
    """List the commands verify.py would run, without running them."""
    commands, out = set(), ROOT / "unused"
    cpu = "x86_64" if argv[0] in ("windows", "linux") else "arm64"

    def record(*cmd):
        text = " ".join(map(str, cmd)).replace(sys.executable, "python")
        text = text.replace("\\", "/").replace(f"{out.as_posix()}/", "")
        commands.add(text.replace(f"{ROOT.as_posix()}/scripts/", ""))

    with (
        patch.object(verify, "run", record),
        patch.object(verify, "archive", return_value=""),
        patch.object(verify.sp, "check_output", return_value='{"count": 0}'),
        patch.object(verify.platform, "machine", return_value=cpu),
        patch.object(Path, "mkdir"),
        patch.object(Path, "is_file", return_value=True),
        patch.object(Path, "stat", return_value=SimpleNamespace(st_size=128)),
        patch.object(Path, "read_bytes", return_value=b"\0" * 0x3C + (0x40).to_bytes(4, "little") + b"PE\0\0\x64\x86"),
        patch.dict(
            "os.environ", PORAUI_ACCESSKIT_TARGET="target", GITHUB_REF_TYPE=ref
        ),
        patch.object(sys, "argv", ["verify.py", *argv, "--out", str(out)]),
    ):
        verify.main()
    return commands


def release_problems(ci, release):
    """Publishing must wait for every CI job, with none skipped or tolerated."""
    errors = []
    for name, job in ci["jobs"].items():
        if job.get("if", FULL_TIER) != FULL_TIER:
            errors.append(f"{name} can be skipped in a release")
        if any("continue-on-error" in part for part in (job, *job["steps"])):
            errors.append(f"{name} tolerates failures")
        for step in job["steps"]:
            if CHECK.search(step.get("run", "")) and step.get("if", "") not in HOSTS:
                errors.append(f"{name} can skip its checks")
    if release["jobs"]["build"].get("uses") != "./.github/workflows/ci.yml":
        errors.append("the release does not call the CI workflow")
    if "pull_request" in release.get("on", release.get(True, {})):
        errors.append("a release could run the pull-request tier")
    publish = release["jobs"]["publish"]
    if (
        "build" not in publish["needs"]
        or publish["if"] != "!cancelled() && needs.build.result == 'success'"
    ):
        errors.append("publish does not require a successful build")
    return errors


def cache_problems(config):
    issues = []
    for job in config.get("jobs", {}).values():
        for step in job.get("steps", []):
            action = step.get("uses", "").split("@")[0].lower()
            settings = step.get("with", {})
            if action == "actions/cache/restore":
                continue
            if (
                action in {"actions/cache", "actions/cache/save"}
                or settings.get("cache")
                or settings.get("save-if")
                or settings.get("cache-provider")
            ):
                condition = step.get("if", "")
                if not isinstance(condition, str):
                    issues.append(action)
                    continue
                condition = " ".join(
                    condition.removeprefix("${{").removesuffix("}}").split()
                )
                if "||" in condition or not (
                    condition == GATE or condition.startswith(GATE + " && ")
                ):
                    issues.append(action)
    return issues


class Regressions(unittest.TestCase):
    def test_windows_adapter_selection(self):
        adapters = [
            {"Name": "Integrated", "DriverVersion": "1"},
            {"Name": "Discrete", "DriverVersion": "2"},
        ]
        with patch("measure.run", side_effect=lambda cmd: {"adapters": adapters}):
            for name in (None, "Unknown"):
                with self.assertRaises(ValueError):
                    windows_hardware(name)
            self.assertEqual(
                windows_hardware("Discrete"), {"gpu": "Discrete", "driver": "2"}
            )

    def test_windows_hardware_traces(self):
        hardware = {
            "os": "Windows",
            "architecture": "AMD64",
            "cpu": "CPU",
            "gpu": "GPU",
        }
        sample = "hero gpu: backend=d3d12 submit_us=1 fence_us=2\n"
        warp = sample.replace("d3d12", "warp")
        with self.assertRaises(ValueError):
            host_samples(sample * 2 + warp, 1)
        source, _ = host_samples(sample * 3, 1)
        frames = [{"native_source": source}]
        self.assertEqual(windows_backend(hardware, frames), "D3D12 · GPU · CPU")
        for invalid in ({}, {"native_source": host_samples(warp * 3, 1)[0]}):
            with self.assertRaises(ValueError):
                windows_backend(hardware, [*frames, invalid])

    def test_virtual_rows(self):
        combined = "\n".join((COMPONENTS / file).read_text() for file in SOURCES)
        self.assertEqual(problems(combined), [])
        funcs = functions(code(combined))
        self.assertIn("p.at.first..p.at.end", funcs["row_window"])
        self.assertIn("c.selected.contains(row.key)", funcs["row_window"])
        self.assertIn("v.col_rev(", funcs["collection_view"])
        for key in ("row_content", "table_cells", "picker_keys", "open_edge"):
            self.assertIsNone(STYLE.search(funcs[key]), key)
            self.assertIsNone(SCAN.search(funcs[key]), key)
            self.assertIsNone(FOLD.search(funcs[key]), key)
        self.assertIn("collection_view(", funcs["table"])
        for key in ("select", "dropdown", "autocomplete", "combo_box"):
            self.assertIn("picker_control(", funcs[key])
        self.assertIn("list_box(", funcs["picker_control"])
        self.assertIn("list_box(", funcs["command_palette"])
        self.assertNotRegex(funcs["picker_keys"], r"\b(?:for|while|loop)\b")

    def test_projection_only_on_change(self):
        source = code((COMPONENTS / "collection.blood").read_text())
        f = functions(source)
        search = f["Collection.search"]
        self.assertEqual(search.count("Filter.query("), 1)
        self.assertLess(search.index("query == c.query"), search.index("Filter.query("))
        self.assertIn("visible.clear()", f["project_rows"])
        self.assertNotIn("Filter.query(", f["project_rows"])
        self.assertNotRegex(f["project_rows"], r"\b(?:new|clone)\s*\(")
        selected = code((ROOT / "packages/core/selection.blood").read_text())
        self.assertIn("keys: Set<str>", selected)
        self.assertRegex(
            functions(selected)["SelectedKeys.contains"],
            r"^\s*s\.keys\.contains_str\(key\)\s*$",
        )
        accepts = functions(code((ROOT / "packages/core/filter.blood").read_text()))[
            "accepts"
        ]
        self.assertNotRegex(accepts, r"\b(?:Vec|clone|query|to_lower)\b")
        self.assertIn("fallback[", accepts)

    def test_static_icons_and_frame_budgets(self):
        icon_fns = functions(code((COMPONENTS / "display/icon.blood").read_text()))
        self.assertIn("pora_icon_rotated(", icon_fns["pora_icon"])
        self.assertIn("v.canvas_static(", icon_fns["pora_icon_rotated"])
        for file in (
            "gallery/motion_tests.blood",
            "gallery/inspection_tests.blood",
            "benchmarks/tests.blood",
        ):
            text = code((ROOT / file).read_text())
            self.assertRegex(text, r"@budget\(\s*max_heap_allocs:\s*0\s*\)")
            self.assertIn("assert std.perf.heap_allocs() == before", text)

    def test_capability_boundary(self):
        for package in ("core", "theme"):
            text = (ROOT / "packages" / package / "package.blood").read_text()
            self.assertNotRegex(text, r"allow_ffi|allow_callbacks|\bui\.")
            self.assertRegex(text, r"caps:\s*\[\s*\]")
        for manifest in (ROOT / "packages").rglob("package.blood"):
            self.assertNotRegex(manifest.read_text(), r"ui\.(desktop|inbox\.darwin)")
        for package in ("components", "scene"):
            manifest = (ROOT / "packages" / package / "package.blood").read_text()
            self.assertRegex(manifest, r"caps:\s*\[\s*\]")
            self.assertNotIn("poraui.capture", manifest)
        recorder = (ROOT / "packages/headless/package.blood").read_text()
        self.assertIn("caps: [.Env, .Fs, .Process, .Stdio]", recorder)
        self.assertIn('Dep { name: "poraui.scene" }', recorder)

    def test_release_gates(self):
        steps = (ROOT / "scripts/ci/verify.py").read_text()
        for gate in (
            "check_focus.py",
            "check_capture.py",
            "pixel_parity.py",
            "compare_replays.py",
            "check_wasm.mjs",
            "audit_states_motion.mjs",
            "verify_icons.py",
            "verify_measurements.py",
            "docs.py",
            "release_notes.py",
            "test_release_notes.py",
            "test_bump_release.py",
            "check_consumer.py",
            "linux/accessibility_smoke.py",
            "linux/notices.py",
            "linux/window_smoke.py",
        ):
            self.assertIn(gate, steps)
        self.assertIn('"--published"', steps)
        pipeline = (REPO_ROOT / ".github/workflows/ci.yml").read_text()
        self.assertIn("name: release-wasm", pipeline)
        self.assertIn("node check_webgpu.mjs", pipeline)
        ci_cfg = yaml.safe_load(pipeline)
        self.assertEqual(ci_cfg["jobs"]["browser"]["needs"], "wasm")
        self.assertIn("github.event_name == 'pull_request' && '--pr'", pipeline)
        for name in ("verify", "samples", "wasm"):
            runs = [step.get("run") for step in ci_cfg["jobs"][name]["steps"]]
            self.assertIn("scripts/ci/apt.sh", runs)
            self.assertFalse(any("apt-get" in (r or "") for r in runs), name)
        self.assertEqual(split_problems(ci_cfg), [])
        release = yaml.safe_load((REPO_ROOT / ".github/workflows/release.yml").read_text())
        self.assertEqual(release_problems(ci_cfg, release), [])
        workflows = sorted((REPO_ROOT / ".github/workflows").glob("*.y*ml"))
        self.assertIn("ci.yml", [file.name for file in workflows])
        for file in workflows:
            self.assertEqual(
                cache_problems(yaml.safe_load(file.read_text())), [], str(file)
            )

    def test_ci_split_loses_nothing(self):
        jobs = yaml.safe_load((REPO_ROOT / ".github/workflows/ci.yml").read_text())["jobs"]
        self.assertNotIn("if", jobs["wasm"])
        for name, count in (("verify", 2), ("wasm", 1)):
            calls = [
                step["run"]
                for step in jobs[name]["steps"]
                if "verify.py" in step.get("run", "").replace("\\", "/")
            ]
            self.assertEqual(len(calls), count)
            self.assertTrue(all("--split" in call for call in calls))
        native = [row["target"] for row in jobs["verify"]["strategy"]["matrix"]["include"]]
        targets = [*native, "wasm"]
        self.assertEqual(sorted(targets), ["linux", "linux-arm", "macos", "wasm", "windows"])
        # The samples job links the programs, and its consumer install builds
        # and renders the same four example applications.
        apps = ("hello", "form", "theme_switch", "workspace")
        samples = {"python docs.py --check --link", "python check_consumer.py"}
        samples |= {f"blood build {app}.main -o {app}" for app in apps}
        samples |= {f"{app} --theme dark --snap evidence/{app}.png" for app in apps}
        for tier, elsewhere in ((["--pr"], set()), ([], samples)):
            full = {t: plan(t, *tier) for t in targets}
            split = {t: plan(t, *tier, "--split") for t in targets}
            missing = set().union(*full.values()) - set().union(*split.values())
            self.assertEqual({re.sub(r"^node scripts/", "node ", m) for m in missing}, elsewhere)
            # Builds, guarded tests and rendering stay on every platform.
            shared = split["wasm"] | elsewhere
            for target in native:
                dropped = full[target] - split[target]
                if target == "linux-arm":
                    dropped -= split["linux"]
                self.assertEqual(dropped - shared, set(), target)
                self.assertIn("blood test --guard", split[target])
        expected_bridge = {
            "macos": f"poraui-bridge-{docs.VERSION}-aarch64-apple-darwin.dylib",
            "windows": f"poraui-bridge-{docs.VERSION}-x86_64-pc-windows-msvc.dll",
            "linux": f"poraui-bridge-{docs.VERSION}-x86_64-unknown-linux-gnu.so",
            "linux-arm": f"poraui-bridge-{docs.VERSION}-aarch64-unknown-linux-gnu.so",
        }
        for target, artifact in expected_bridge.items():
            header = " --emit-header release/poraui_bridge.h" if target == "linux" else ""
            expected_cmd = (
                f"blood build poraui.bridge --emit cdylib --release "
                f"--rt-prefix blood_bridge -o release/{artifact}{header}"
            )
            self.assertIn(expected_cmd, plan(target, "--pr", "--split"), target)

    def test_windows_bridge_release_strips_msvc_sidecars(self):
        fake_pe = b"\0" * 0x3C + (0x40).to_bytes(4, "little") + b"PE\0\0\x64\x86"
        with tempfile.TemporaryDirectory(prefix="poraui-win-sidecars-") as tmp:
            out = Path(tmp)
            release = out / "release"
            release.mkdir()
            stem = release / f"poraui-bridge-{docs.VERSION}-x86_64-pc-windows-msvc"
            dll = Path(f"{stem}.dll")
            dll.write_bytes(fake_pe)
            sidecars = [Path(f"{stem}{ext}") for ext in (".lib", ".exp", ".pdb")]
            for path in sidecars:
                path.write_bytes(b"msvc-sidecar")
            with (
                patch.object(verify, "run"),
                patch.object(verify, "archive", return_value=""),
                patch.object(verify.sp, "check_output", return_value='{"count": 0}'),
                patch.object(verify.platform, "machine", return_value="x86_64"),
                patch.dict("os.environ", PORAUI_ACCESSKIT_TARGET="target"),
                patch.object(
                    sys, "argv", ["verify.py", "windows", "--pr", "--split", "--out", str(out)]
                ),
            ):
                verify.main()
            self.assertTrue(dll.is_file())
            for path in sidecars:
                self.assertFalse(path.exists(), path)

    def test_tag_installs_the_published_package(self):
        self.assertIn("python check_consumer.py --published", plan("consumer", ref="tag"))
        self.assertIn("python check_consumer.py", plan("consumer"))

    def test_detector_negative_cases(self):
        for operation, kind in [
            ("v.style(base)", "row style"),
            ("query.to_lower()", "query fold"),
            ("Filter.query(q, sensitivity)", "query fold"),
            ("for key in selected.items() { if key == k { break } }", "selection scan"),
        ]:
            loop = "for i in 0..n { if enabled { " + operation + " } }"
            self.assertIn(kind, [error for _, error in problems(loop)])
        self.assertTrue(
            problems(
                "priv fn style_cell() { v.style(t) }\nfor x in xs { style_cell() }"
            )
        )
        self.assertFalse(
            problems(
                'v.style(bg)\nfor i in range { v.text("v.style(bg) }") // selected.items()\n }'
            )
        )
        ci = yaml.safe_load((REPO_ROOT / ".github/workflows/ci.yml").read_text())
        release = yaml.safe_load((REPO_ROOT / ".github/workflows/release.yml").read_text())
        for index in range(5):
            broken = copy.deepcopy(ci)
            del broken["jobs"]["samples"]["strategy"]["matrix"]["include"][index]
            self.assertTrue(split_problems(broken))
        broken = copy.deepcopy(ci)
        del broken["jobs"]["samples"]
        self.assertEqual(len(split_problems(broken)), 2)
        for key, value in (("if", "false"), ("continue-on-error", True)):
            broken = copy.deepcopy(ci)
            broken["jobs"]["samples"][key] = value
            self.assertTrue(release_problems(broken, release))
        for job in ci["jobs"]:
            broken = copy.deepcopy(ci)
            for step in broken["jobs"][job]["steps"]:
                if CHECK.search(step.get("run", "")):
                    step["if"] = "github.event_name == 'pull_request'"
            self.assertTrue(release_problems(broken, release), job)
        broken = copy.deepcopy(release)
        broken["jobs"]["publish"]["if"] = "always()"
        self.assertTrue(release_problems(ci, broken))
        names = [f"sample_{i:02}" for i in range(74)]
        for total in (1, 4, 7):
            parts = [
                docs.shard_programs(dict.fromkeys(names), (i, total))
                for i in range(1, total + 1)
            ]
            self.assertEqual(sorted(n for part in parts for n in part), names)
        for bad in ("0/4", "5/4", "1", "1/0", "a/b"):
            with self.assertRaises(argparse.ArgumentTypeError):
                docs.parse_shard(bad)
        for gate in ("", "github.event_name == 'pull_request'", GATE + " || always()"):
            step = {"uses": "actions/cache/save@v6", "if": gate}
            self.assertTrue(cache_problems({"jobs": {"build": {"steps": [step]}}}))

    def test_elf_blood_deplibs(self):
        def build_elf(sections, *, extended=False):
            # sections: list of (name_bytes, sh_type, payload_bytes)
            shstr = bytearray(b"\x00")
            name_offs = []
            for name, _, _ in sections:
                name_offs.append(len(shstr))
                shstr.extend(name + b"\x00")
            shstr_name_off = len(shstr)
            shstr.extend(b".shstrtab\x00")

            shnum = 1 + len(sections) + 1  # null + user + .shstrtab
            shstrndx = shnum - 1
            body = bytearray(64)  # reserve ELF64 header
            shdrs = []
            # Section 0 (SHT_NULL), holding extended counts if requested
            shdrs.append(
                struct.pack(
                    "<IIQQQQIIQQ",
                    0, 0, 0, 0, 0,
                    shnum if extended else 0,
                    shstrndx if extended else 0,
                    0, 0, 0,
                )
            )
            for (name, sh_type, payload), n_off in zip(sections, name_offs):
                off = len(body)
                if sh_type != 8:
                    body.extend(payload)
                shdrs.append(
                    struct.pack(
                        "<IIQQQQIIQQ",
                        n_off, sh_type, 0, 0, off, len(payload), 0, 0, 1, 0,
                    )
                )
            shstr_off = len(body)
            body.extend(shstr)
            shdrs.append(
                struct.pack(
                    "<IIQQQQIIQQ",
                    shstr_name_off, 3, 0, 0, shstr_off, len(shstr), 0, 0, 1, 0,
                )
            )
            shoff = len(body)
            for sh in shdrs:
                body.extend(sh)
            ehdr = struct.pack(
                "<4sBBBBB7xHHIQQQIHHHHHH",
                b"\x7fELF", 2, 1, 1, 0, 0,
                1, 62, 1, 0, 0, shoff, 0, 64, 0, 0, 64,
                0 if extended else shnum,
                0xFFFF if extended else shstrndx,
            )
            body[:64] = ehdr
            return bytes(body)

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            obj1 = base / "a.o"
            obj2 = base / "b.o"
            non_elf = base / "note.txt"
            nobits = base / "nobits.o"
            ext_obj = base / "ext.o"
            obj1.write_bytes(build_elf([(b".blood.deplibs", 1, b"wayland-client\x00xcb\x00")]))
            obj2.write_bytes(build_elf([(b".blood.deplibs", 1, b"xcb\x00wgpu_native\x00")]))
            non_elf.write_bytes(b"not an elf file")
            nobits.write_bytes(build_elf([(b".blood.deplibs", 8, b"ignored\x00")]))
            ext_obj.write_bytes(
                build_elf([(b".blood.deplibs", 1, b"freetype\x00harfbuzz\x00")], extended=True)
            )
            self.assertEqual(
                elf_blood_deplibs([obj1, non_elf, nobits, obj2, ext_obj]),
                ["-lwayland-client", "-lxcb", "-lwgpu_native", "-lfreetype", "-lharfbuzz"],
            )
            for bad_name in (b":/etc/passwd\x00", b"-L/tmp\x00", b"\xff\xfe\x00"):
                bad = base / "bad.o"
                bad.write_bytes(build_elf([(b".blood.deplibs", 1, bad_name)]))
                with self.assertRaises(ValueError):
                    elf_blood_deplibs([bad])
            trunc = base / "trunc.o"
            trunc.write_bytes(build_elf([(b".blood.deplibs", 1, b"xcb\x00")])[:-16])
            with self.assertRaises(ValueError):
                elf_blood_deplibs([trunc])

    def test_linux_local_setup_script(self):
        spec = importlib.util.spec_from_file_location(
            "poraui_linux_setup", ROOT / "scripts/linux/setup.py"
        )
        linux_setup = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(linux_setup)

        # Single source of truth for pinned Blood/wgpu-native versions, files, and digests.
        self.assertEqual(linux_setup.BLOOD, linux_setup.CI_SETUP.BLOOD)
        self.assertEqual(linux_setup.WGPU, linux_setup.CI_SETUP.WGPU)
        self.assertIs(linux_setup.WGPU_FILES, linux_setup.CI_SETUP.WGPU_FILES)
        self.assertIs(linux_setup.DIGESTS, linux_setup.CI_SETUP.DIGESTS)
        self.assertIs(linux_setup.linux_wgpu_archive, linux_setup.CI_SETUP.linux_wgpu_archive)
        for arch, expected in (
            ("x86_64", "wgpu-linux-x86_64-release.zip"),
            ("amd64", "wgpu-linux-x86_64-release.zip"),
            ("aarch64", "wgpu-linux-aarch64-release.zip"),
            ("arm64", "wgpu-linux-aarch64-release.zip"),
        ):
            self.assertEqual(linux_setup.linux_wgpu_archive(arch), expected)
        with self.assertRaises(ValueError):
            linux_setup.linux_wgpu_archive("riscv64")

        # Version and Vulkan summary parsers.
        self.assertEqual(
            linux_setup.parse_clang_major("Ubuntu clang version 19.1.7 (1ubuntu1)"), 19
        )
        self.assertEqual(linux_setup.parse_clang_major("clang version 18.1.3"), 18)
        self.assertIsNone(linux_setup.parse_clang_major("gcc (Ubuntu) 13.3.0"))
        self.assertEqual(
            linux_setup.parse_rust_version("rustc 1.89.0 (29483883e 2025-08-04)"),
            (1, 89),
        )
        summary = (
            "GPU0:\n"
            "\tdeviceType = PHYSICAL_DEVICE_TYPE_DISCRETE_GPU\n"
            "\tdeviceName = AMD Radeon RX 7800 XT\n"
            "GPU1:\n"
            "\tdeviceName = llvmpipe (LLVM 19.1.7, 256 bits)\n"
            "\tdeviceType = PHYSICAL_DEVICE_TYPE_CPU\n"
        )
        self.assertEqual(
            linux_setup.parse_vulkan_devices(summary),
            [
                ("AMD Radeon RX 7800 XT", "PHYSICAL_DEVICE_TYPE_DISCRETE_GPU"),
                ("llvmpipe (LLVM 19.1.7, 256 bits)", "PHYSICAL_DEVICE_TYPE_CPU"),
            ],
        )

        # Direct unit tests for all host check helpers.
        with patch.object(linux_setup.shutil, "which", return_value=None):
            self.assertEqual(linux_setup.check_blood()[0], "fail")
        with (
            patch.object(linux_setup.shutil, "which", return_value="/usr/bin/blood"),
            patch.object(linux_setup, "_run_text", return_value=(0, f"blood {linux_setup.BLOOD}")),
            patch.dict("os.environ", {"BLOOD_DB": str(ROOT / "bad-db")}),
        ):
            status, detail = linux_setup.check_blood()
            self.assertEqual(status, "warn")
            self.assertIn("inside this checkout", detail)
        with (
            patch.object(linux_setup.shutil, "which", return_value="/usr/bin/blood"),
            patch.object(linux_setup, "_run_text", return_value=(0, "blood 0.0.23")),
        ):
            self.assertEqual(linux_setup.check_blood()[0], "warn")
        with (
            patch.object(linux_setup.shutil, "which", return_value="/usr/bin/blood"),
            patch.object(linux_setup, "_run_text", return_value=(0, f"blood {linux_setup.BLOOD}")),
            patch.dict("os.environ", {}, clear=False),
        ):
            with patch.dict("os.environ", {"BLOOD_DB": "/tmp/external-blood-db"}):
                self.assertEqual(linux_setup.check_blood()[0], "ok")

        # check_clang ok / warn (<19 or unconfigured clang-19) / fail (<16 or missing).
        with (
            patch.object(linux_setup, "_find_clang", return_value=(None, False)),
        ):
            self.assertEqual(linux_setup.check_clang()[0], "fail")
        with (
            patch.object(linux_setup, "_find_clang", return_value=("/usr/bin/clang", False)),
            patch.object(linux_setup, "_run_text", return_value=(0, "clang version 15.0.7")),
        ):
            self.assertEqual(linux_setup.check_clang()[0], "fail")
        with (
            patch.object(linux_setup, "_find_clang", return_value=("/usr/bin/clang", False)),
            patch.object(linux_setup, "_run_text", return_value=(0, "clang version 18.1.3")),
        ):
            self.assertEqual(linux_setup.check_clang()[0], "warn")
        with (
            patch.object(linux_setup, "_find_clang", return_value=("/usr/bin/clang-19", False)),
            patch.object(linux_setup, "_run_text", return_value=(0, "Ubuntu clang version 19.1.7")),
            patch.dict("os.environ", {"BLOOD_CC": ""}),
        ):
            status, detail = linux_setup.check_clang()
            self.assertEqual(status, "warn")
            self.assertIn("BLOOD_CC=clang-19", detail)
        with (
            patch.object(linux_setup, "_find_clang", return_value=("/usr/bin/clang-19", False)),
            patch.object(linux_setup, "_run_text", return_value=(0, "Ubuntu clang version 19.1.7")),
            patch.dict("os.environ", {"BLOOD_CC": "clang-19"}),
        ):
            self.assertEqual(linux_setup.check_clang()[0], "ok")

        # check_lld: only unversioned ld.lld/lld is ok; versioned ld.lld-19 warns to add LLVM19_BIN.
        with patch.object(
            linux_setup.shutil,
            "which",
            side_effect=lambda name, **kw: "/usr/bin/ld.lld" if name == "ld.lld" else None,
        ):
            self.assertEqual(linux_setup.check_lld()[0], "ok")
        with (
            patch.object(
                linux_setup.shutil,
                "which",
                side_effect=lambda name, **kw: "/usr/bin/ld.lld-19" if name == "ld.lld-19" else None,
            ),
            patch.object(linux_setup, "LLVM19_BIN", Path("/nonexistent-llvm-19")),
        ):
            status, detail = linux_setup.check_lld()
            self.assertEqual(status, "warn")
            self.assertIn("PATH", detail)
        with (
            patch.object(linux_setup.shutil, "which", return_value=None),
            patch.object(linux_setup, "LLVM19_BIN", Path("/nonexistent-llvm-19")),
        ):
            self.assertEqual(linux_setup.check_lld()[0], "fail")

        # check_headers: ok via pkg-config, fail when missing.
        with (
            patch.object(linux_setup.shutil, "which", return_value="/usr/bin/pkg-config"),
            patch.object(linux_setup, "_run_text", return_value=(0, "")),
        ):
            self.assertEqual(linux_setup.check_headers()[0], "ok")
        with (
            patch.object(linux_setup.shutil, "which", return_value=None),
            patch.object(linux_setup, "_header_exists", return_value=False),
        ):
            self.assertEqual(linux_setup.check_headers()[0], "fail")

        # check_vulkan: hardware GPU, software CPU, missing adapter.
        with (
            patch.object(linux_setup.shutil, "which", return_value="/usr/bin/vulkaninfo"),
            patch.object(linux_setup, "_run_text", return_value=(0, summary)),
        ):
            status, detail = linux_setup.check_vulkan()
            self.assertEqual(status, "ok")
            self.assertIn("AMD Radeon RX 7800 XT", detail)
        with (
            patch.object(linux_setup.shutil, "which", return_value="/usr/bin/vulkaninfo"),
            patch.object(
                linux_setup,
                "_run_text",
                return_value=(0, "GPU0:\n\tdeviceType = PHYSICAL_DEVICE_TYPE_CPU\n\tdeviceName = llvmpipe\n"),
            ),
        ):
            status, detail = linux_setup.check_vulkan()
            self.assertEqual(status, "ok")
            self.assertIn("software Vulkan", detail)
        with (
            patch.object(linux_setup.shutil, "which", return_value="/usr/bin/vulkaninfo"),
            patch.object(linux_setup, "_run_text", return_value=(1, "ERROR_INITIALIZATION_FAILED")),
        ):
            self.assertEqual(linux_setup.check_vulkan()[0], "fail")

        # check_release_tools: ok and fail paths.
        with tempfile.TemporaryDirectory() as rtd:
            proto_root = Path(rtd)
            xml = proto_root / "unstable/text-input/text-input-unstable-v3.xml"
            xml.parent.mkdir(parents=True)
            xml.write_text("<protocol/>", encoding="utf-8")
            with (
                patch.object(linux_setup.shutil, "which", side_effect=lambda n: f"/usr/bin/{n}"),
                patch.object(linux_setup, "_run_text", return_value=(0, "rustc 1.89.0 (hash)")),
                patch.dict("os.environ", {"WAYLAND_PROTOCOLS_DIR": str(proto_root)}),
            ):
                res = linux_setup.check_release_tools()
                self.assertEqual([st for _, st, _ in res], ["ok", "ok", "ok"])
            with (
                patch.object(linux_setup.shutil, "which", return_value=None),
                patch.dict("os.environ", {"WAYLAND_PROTOCOLS_DIR": str(proto_root / "missing")}),
            ):
                res = linux_setup.check_release_tools()
                self.assertEqual([st for _, st, _ in res], ["fail", "fail", "fail"])

        # End-to-end verified download + extract + install into a writable temp prefix.
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("include/webgpu/webgpu.h", "/* webgpu */\n")
            zf.writestr("include/webgpu/wgpu.h", "/* wgpu */\n")
            zf.writestr("lib/libwgpu_native.so", b"\x7fELFfake-wgpu")
        archive_bytes = buf.getvalue()
        archive_digest = hashlib.sha256(archive_bytes).hexdigest()
        archive_name = "wgpu-linux-x86_64-release.zip"

        class _FakeResponse(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                self.close()

        with tempfile.TemporaryDirectory() as td:
            prefix = Path(td) / "local"
            with patch.dict(linux_setup.DIGESTS, {archive_name: archive_digest}):
                status, _ = linux_setup.install_wgpu(
                    prefix, dry_run=True, machine="x86_64"
                )
                self.assertEqual(status, "plan")
                self.assertFalse((prefix / "lib/libwgpu_native.so").exists())

                with patch.object(
                    linux_setup.CI_SETUP,
                    "urlopen",
                    side_effect=lambda *a, **kw: _FakeResponse(archive_bytes),
                ) as mock_open:
                    status, _ = linux_setup.install_wgpu(prefix, machine="x86_64")
                    self.assertEqual(status, "ok")
                    self.assertEqual(mock_open.call_count, 1)
                    self.assertEqual(
                        (prefix / "include/webgpu/webgpu.h").read_text(),
                        "/* webgpu */\n",
                    )
                    self.assertEqual(
                        (prefix / "include/webgpu/wgpu.h").read_text(),
                        "/* wgpu */\n",
                    )
                    self.assertEqual(
                        (prefix / "lib/libwgpu_native.so").read_bytes(),
                        b"\x7fELFfake-wgpu",
                    )
                    # Second call is a no-op without --force; --force re-downloads.
                    status2, detail2 = linux_setup.install_wgpu(prefix, machine="x86_64")
                    self.assertEqual(status2, "ok")
                    self.assertIn("already installed", detail2)
                    self.assertEqual(mock_open.call_count, 1)
                    status3, _ = linux_setup.install_wgpu(
                        prefix, force=True, machine="x86_64"
                    )
                    self.assertEqual(status3, "ok")
                    self.assertEqual(mock_open.call_count, 2)

                # check_wgpu on non-default prefix warns; on default prefix checks ldconfig -p.
                self.assertEqual(linux_setup.check_wgpu(prefix)[0], "warn")
                with (
                    patch.object(linux_setup, "DEFAULT_PREFIX", prefix),
                    patch.object(linux_setup, "_find_ldconfig", return_value="/sbin/ldconfig"),
                    patch.object(linux_setup, "_ldconfig_has_wgpu", return_value=False),
                ):
                    st, msg = linux_setup.check_wgpu(prefix)
                    self.assertEqual(st, "warn")
                    self.assertIn("/etc/ld.so.conf.d", msg)
                with (
                    patch.object(linux_setup, "DEFAULT_PREFIX", prefix),
                    patch.object(linux_setup, "_find_ldconfig", return_value="/sbin/ldconfig"),
                    patch.object(linux_setup, "_ldconfig_has_wgpu", return_value=True),
                ):
                    self.assertEqual(linux_setup.check_wgpu(prefix)[0], "ok")

                # DEFAULT_PREFIX ldconfig privilege check + Fedora/Arch ld.so.conf.d registration.
                conf_dir = Path(td) / "ld.so.conf.d"
                conf_dir.mkdir()
                conf_file = conf_dir / "poraui-local.conf"
                sp_calls = []
                with (
                    patch.object(linux_setup, "DEFAULT_PREFIX", prefix),
                    patch.object(linux_setup, "LD_SO_CONF_DIR", conf_dir),
                    patch.object(linux_setup, "LD_SO_CONF_FILE", conf_file),
                    patch.object(linux_setup, "_is_root", return_value=False),
                    patch.object(linux_setup, "_find_ldconfig", return_value="/sbin/ldconfig"),
                    patch.object(linux_setup, "_ldconfig_has_wgpu", return_value=False),
                    patch.object(
                        linux_setup.shutil,
                        "which",
                        side_effect=lambda name, **kw: "/usr/bin/sudo" if name == "sudo" else None,
                    ),
                    patch.object(
                        linux_setup.sp,
                        "run",
                        side_effect=lambda cmd, **kw: sp_calls.append(cmd),
                    ),
                ):
                    linux_setup._refresh_ldconfig(prefix, no_sudo=False)
                self.assertEqual(sp_calls[0], ["sudo", "/sbin/ldconfig"])
                self.assertEqual(sp_calls[1][:3], ["sudo", "install", "-Dm644"])
                self.assertEqual(sp_calls[1][4], str(conf_file))
                self.assertEqual(sp_calls[2], ["sudo", "/sbin/ldconfig"])

                # Non-root with --no-sudo skips ldconfig cleanly without raising.
                sp_calls.clear()
                with (
                    patch.object(linux_setup, "DEFAULT_PREFIX", prefix),
                    patch.object(linux_setup, "_is_root", return_value=False),
                    patch.object(linux_setup, "_find_ldconfig", return_value="/sbin/ldconfig"),
                    patch.object(
                        linux_setup.sp,
                        "run",
                        side_effect=lambda cmd, **kw: sp_calls.append(cmd),
                    ),
                ):
                    linux_setup._refresh_ldconfig(prefix, no_sudo=True)
                self.assertEqual(sp_calls, [])

            # Malformed archive missing expected header fails clearly.
            bad_zip = io.BytesIO()
            with zipfile.ZipFile(bad_zip, "w") as zf:
                zf.writestr("lib/libwgpu_native.so", b"\x7fELF")
            bad_zip_bytes = bad_zip.getvalue()
            bad_zip_digest = hashlib.sha256(bad_zip_bytes).hexdigest()
            malformed_prefix = Path(td) / "malformed"
            with (
                patch.dict(linux_setup.DIGESTS, {archive_name: bad_zip_digest}),
                patch.object(
                    linux_setup.CI_SETUP,
                    "urlopen",
                    side_effect=lambda *a, **kw: _FakeResponse(bad_zip_bytes),
                ),
            ):
                with self.assertRaises(RuntimeError):
                    linux_setup.install_wgpu(malformed_prefix, machine="x86_64")

            # Digest mismatch must fail before touching destination.
            bad_prefix = Path(td) / "bad"
            with (
                patch.dict(linux_setup.DIGESTS, {archive_name: "0" * 64}),
                patch.object(
                    linux_setup.CI_SETUP,
                    "urlopen",
                    side_effect=lambda *a, **kw: _FakeResponse(archive_bytes),
                ),
            ):
                with self.assertRaises(RuntimeError):
                    linux_setup.install_wgpu(bad_prefix, machine="x86_64")
                self.assertFalse((bad_prefix / "lib/libwgpu_native.so").exists())

            # --no-sudo and missing sudo refuse unwritable prefixes cleanly.
            with patch.object(linux_setup, "_needs_sudo", return_value=True):
                with self.assertRaises(RuntimeError):
                    linux_setup.install_wgpu(
                        bad_prefix, no_sudo=True, machine="x86_64"
                    )
                with patch.object(linux_setup.shutil, "which", return_value=None):
                    with self.assertRaises(RuntimeError):
                        linux_setup.install_wgpu(bad_prefix, machine="x86_64")

            # Non-Linux exits cleanly with SystemExit.
            with patch.object(linux_setup.platform, "system", return_value="Windows"):
                with self.assertRaises(SystemExit):
                    linux_setup.main(["--check"])

            # CLI --check, --dry-run, --wgpu-only, --release, and install failure paths.
            empty_prefix = Path(td) / "empty"
            with (
                patch.object(linux_setup.platform, "system", return_value="Linux"),
                patch.object(linux_setup.platform, "machine", return_value="x86_64"),
                patch.object(linux_setup, "check_wgpu", return_value=("ok", "ok")),
                patch.object(linux_setup, "check_blood", return_value=("ok", "blood 0.0.28")),
                patch.object(linux_setup, "check_clang", return_value=("ok", "clang 19")),
                patch.object(linux_setup, "check_lld", return_value=("ok", "ld.lld")),
                patch.object(linux_setup, "check_headers", return_value=("ok", "all")),
                patch.object(linux_setup, "check_vulkan", return_value=("ok", "GPU")),
            ):
                self.assertEqual(
                    linux_setup.main(["--check", "--prefix", str(prefix)]), 0
                )
                # --dry-run on an uninstalled prefix exits 0 when other checks pass.
                self.assertEqual(
                    linux_setup.main(["--dry-run", "--prefix", str(empty_prefix)]), 0
                )
            with (
                patch.object(linux_setup.platform, "system", return_value="Linux"),
                patch.object(linux_setup.platform, "machine", return_value="x86_64"),
                patch.object(linux_setup, "check_wgpu", return_value=("ok", "ok")),
                patch.object(linux_setup, "check_vulkan", return_value=("ok", "GPU")),
                patch.object(linux_setup, "check_blood", return_value=("fail", "missing")),
            ):
                self.assertEqual(
                    linux_setup.main(["--check", "--wgpu-only", "--prefix", str(prefix)]),
                    0,
                )
            with (
                patch.object(linux_setup.platform, "system", return_value="Linux"),
                patch.object(linux_setup.platform, "machine", return_value="x86_64"),
                patch.object(linux_setup, "check_wgpu", return_value=("fail", "missing")),
                patch.object(linux_setup, "check_blood", return_value=("ok", "blood 0.0.28")),
                patch.object(linux_setup, "check_clang", return_value=("ok", "clang 19")),
                patch.object(linux_setup, "check_lld", return_value=("ok", "ld.lld")),
                patch.object(linux_setup, "check_headers", return_value=("ok", "all")),
                patch.object(linux_setup, "check_vulkan", return_value=("ok", "GPU")),
            ):
                self.assertEqual(
                    linux_setup.main(["--check", "--prefix", str(prefix)]), 1
                )
            with (
                patch.object(linux_setup.platform, "system", return_value="Linux"),
                patch.object(linux_setup.platform, "machine", return_value="x86_64"),
                patch.object(linux_setup, "install_wgpu", side_effect=RuntimeError("boom")),
                patch.object(linux_setup, "check_wgpu", return_value=("ok", "ok")),
                patch.object(linux_setup, "check_blood", return_value=("ok", "blood 0.0.28")),
                patch.object(linux_setup, "check_clang", return_value=("ok", "clang 19")),
                patch.object(linux_setup, "check_lld", return_value=("ok", "ld.lld")),
                patch.object(linux_setup, "check_headers", return_value=("ok", "all")),
                patch.object(linux_setup, "check_vulkan", return_value=("ok", "GPU")),
                patch.object(
                    linux_setup,
                    "check_release_tools",
                    return_value=[("rust/cargo", "ok", "rustc 1.89.0")],
                ) as mock_rel,
            ):
                self.assertEqual(
                    linux_setup.main(["--release", "--prefix", str(prefix)]), 1
                )
                self.assertEqual(mock_rel.call_count, 1)

        # Verify Quick Start vs. Maintainer split across macOS, Windows, and Linux docs.
        platforms_md = (ROOT / "docs/platforms.md").read_text(encoding="utf-8")
        for heading in (
            "### Quick start (macOS)",
            "### Maintainer release builds (macOS)",
            "### Quick start (Windows)",
            "### Maintainer release builds, benchmarks, and CI (Windows)",
            "### Quick start (Linux)",
            "### Maintainer release builds and CI (Linux)",
            "## Maintainer and CI prerequisites",
        ):
            self.assertIn(heading, platforms_md)
        # Maintainer/CI tooling (Python 3.13, FFmpeg, Node.js 26) belongs after Quick Starts.
        self.assertLess(
            platforms_md.index("## macOS on Apple Silicon"),
            platforms_md.index("## Maintainer and CI prerequisites"),
        )
        for token in (
            "[macOS](#macos-on-apple-silicon)",
            "[Windows](#windows-x86-64)",
            "[Linux](#linux-x86-64-and-arm64)",
            "xcode-select --install",
            "winget install -e --id Microsoft.VisualStudio.2022.BuildTools",
            "--wait",
            r"C:\Program Files\LLVM\bin",
            "start PowerShell",
            "Ubuntu 24.04 / Debian 13+",
            "apt-get install",
            "dnf install",
            "pacman -S",
            "python3 scripts/linux/setup.py",
            "--wgpu-only",
            "<details>",
            linux_setup.DIGESTS["wgpu-linux-x86_64-release.zip"],
            linux_setup.DIGESTS["wgpu-linux-aarch64-release.zip"],
        ):
            self.assertIn(token, platforms_md)
        # Copy-paste checkout blocks must not mix bare `blood run` with `blood build gallery.main`.
        for block in re.findall(r"```(?:sh|powershell)\n(.*?)```", platforms_md, flags=re.DOTALL):
            if "blood build gallery.main" in block:
                self.assertNotRegex(block, r"(?m)^\s*blood run\b")
        readme_md = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("python3 scripts/linux/setup.py", readme_md)
        self.assertIn("### Maintainer release builds & CI", readme_md)


if __name__ == "__main__":
    unittest.main(verbosity=2)
