#!/usr/bin/env python3
"""Run the same strict gates and stage exactly the binary exercised by the rendering checks.

Without --split a target runs everything it can. CI passes --split to drop work that
another job already does: source checks run once in the wasm job, sample links and
consumer installs have their own jobs, and the browser job compares with PoraUI.
"""

import argparse
import json
import os
import platform
import subprocess as sp
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from stage_site import archive

from docs import VERSION


def run(*cmd):
    print("+", " ".join(map(str, cmd)), flush=True)
    sp.run(cmd, cwd=ROOT, check=True)


def script(name, *args):
    run(sys.executable, ROOT / "scripts" / name, *args)


PR_SCENES = (
    "overview",
    "focused:theme-preview",
    "focused:accordion",
    "focused:dropdown",
    "focused:colorarea",
    "focused:toast",
    "focused:table",
    "focused:areachart",
    "focused:barchart",
    "focused:donutchart",
    "focused:radarchart",
    "focused:radialchart",
    "state:linechart-inspect",
    "state:colorpicker-open",
)


def docs_link(shard=None):
    script("docs.py", "--check", "--link", *(["--shard", shard] if shard else []))


def source_checks():
    """Check files, not binaries, so the answer is the same on every platform."""
    for tool in ("sync_lucide", "theme_tokens", "scenes"):
        script(tool + ".py", "--check")
    script("sync_inter.py")
    script("test_hot_paths.py")
    script("test_release_notes.py")
    script("test_bump_release.py")
    script("verify_measurements.py")
    script("release_notes.py", "--check")


def consumer():
    # A release tag already exists when this reusable workflow runs.
    # Exercise its actual public URL before attaching any binaries.
    install = ["--published"] if os.environ.get("GITHUB_REF_TYPE") == "tag" else []
    script("check_consumer.py", *install)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "target",
        choices=(
            "macos",
            "windows",
            "linux",
            "linux-arm",
            "wasm",
            "docs-link",
            "consumer",
        ),
    )
    parser.add_argument("--out", type=Path)
    parser.add_argument("--shard", help="I/N slice of the samples for docs-link")
    parser.add_argument(
        "--split",
        action="store_true",
        help="Leave out what another CI job already checks",
    )
    parser.add_argument(
        "--pr",
        action="store_true",
        help="Fast pull-request mode (skip slow exhaustive comparisons that run on main/releases/locally)",
    )
    args = parser.parse_args()
    if args.shard and args.target != "docs-link":
        parser.error("--shard only applies to docs-link")
    if args.target in ("docs-link", "consumer"):
        run("blood", "--version")
        if args.target == "consumer":
            consumer()
        else:
            run("blood", "pkg", "fetch")
            run("blood", "load", ".")
            docs_link(args.shard)
        return
    if not args.out:
        parser.error("--out is required for a platform target")
    exhaustive_linux = args.target == "linux" and not args.pr
    base = args.out.resolve()
    release = base / "release"
    proof = base / "evidence"
    for folder in (release, proof):
        folder.mkdir(parents=True, exist_ok=True)
    run("blood", "--version")
    run("blood", "pkg", "fetch")
    run("blood", "load", ".")
    run("blood", "check")
    run("blood", "lint")
    lint = json.loads(sp.check_output(["blood", "--json", "lint"], cwd=ROOT))
    if lint["count"] != 0:
        raise RuntimeError(f"Lint reported {lint['count']} findings")
    # Every tier runs the wasm job, so it owns the source checks in CI.
    if args.target == "wasm" or not args.split:
        source_checks()
        if exhaustive_linux:
            docs_link()
        else:
            script("docs.py", "--check")
    run("blood", "test", "--guard")
    if args.target == "wasm":
        web = base / "web"
        script("build_wasm.py", "--out", web)
        run("node", "scripts/check_wasm.mjs", web)
        run("node", "scripts/audit_states_motion.mjs", web)
        print("Web archive", archive(web, release / "wasm32-web.tar.gz"))
        return
    triples = {
        "macos": "aarch64-apple-darwin",
        "windows": "x86_64-pc-windows-msvc.exe",
        "linux": "x86_64-unknown-linux-gnu",
        "linux-arm": "aarch64-unknown-linux-gnu",
    }
    triple = triples[args.target]
    if platform.machine().lower() not in (
        ("arm64", "aarch64") if triple.startswith("aarch64") else ("x86_64", "amd64")
    ):
        raise RuntimeError("Refusing to publish an artifact for a different CPU")
    binary = release / f"poraui-blood-gallery-{VERSION}-{triple}"
    ext = ".exe" if os.name == "nt" else ""
    bridge_exts = {
        "macos": ".dylib",
        "windows": ".dll",
        "linux": ".so",
        "linux-arm": ".so",
    }
    bridge_triple = triple.removesuffix(".exe")
    bridge_lib = release / f"poraui-bridge-{VERSION}-{bridge_triple}{bridge_exts[args.target]}"
    bridge_cmd = [
        "blood",
        "build",
        "poraui.bridge",
        "--emit",
        "cdylib",
        "--release",
        "--rt-prefix",
        "blood_bridge",
        "-o",
        str(bridge_lib),
    ]
    if args.target == "linux":
        bridge_cmd.extend(["--emit-header", str(release / "poraui_bridge.h")])
    run(*bridge_cmd)
    if not bridge_lib.is_file() or bridge_lib.stat().st_size == 0:
        raise RuntimeError(f"Empty poraui_bridge cdylib artifact: {bridge_lib}")
    if args.target == "windows":
        data = bridge_lib.read_bytes()
        pe = int.from_bytes(data[0x3C:0x40], "little")
        if data[pe : pe + 6] != b"PE\0\0\x64\x86":
            raise RuntimeError(f"Expected Windows x86-64 PE cdylib: {bridge_lib}")
        for sidecar in (".lib", ".exp", ".pdb"):
            bridge_lib.with_suffix(sidecar).unlink(missing_ok=True)
    icons = base / ("icons" + ext)
    if args.target == "macos":
        script(
            "time_build.py",
            "gallery.main",
            "-o",
            binary,
            "--report",
            proof / "build.json",
        )
        if not args.pr:
            run("blood", "build", "checks.main", "-o", icons)
            script("verify_icons.py", "--bin", icons, "--out", proof / "icons")
    elif args.pr:
        script("build_release.py", "gallery.main", "-o", binary)
    else:
        stock = base / ("stock" + ext)
        baseline = base / ("stock-bench" + ext)
        original_icons = base / ("stock-icons" + ext)
        bench = base / ("bench" + ext)
        for app, original, output in [
            ("gallery", stock, binary),
            ("benchmarks", baseline, bench),
            ("checks", original_icons, icons),
        ]:
            script("build_release.py", app + ".main", "-o", output, "--stock", original)
        script(
            "verify_icons.py",
            "--bin",
            icons,
            "--out",
            proof / "icons",
            "--stock",
            original_icons,
        )
        script(
            "compare_replays.py",
            "--reference",
            stock,
            "--candidate",
            binary,
            "--reference-bench",
            baseline,
            "--candidate-bench",
            bench,
            "--fps",
            "60",
            "--out",
            proof / "replays",
        )
    if args.pr:
        scene_args = []
        for scene in PR_SCENES:
            scene_args.extend(["--scene", scene])
        script(
            "pixel_parity.py",
            "--bin",
            binary,
            "--out-dir",
            proof / "gallery",
            "--jobs",
            "1" if os.name == "nt" else "2",
            *scene_args,
        )
    else:
        script(
            "pixel_parity.py",
            "--bin",
            binary,
            "--out-dir",
            proof / "gallery",
            "--jobs",
            "1" if os.name == "nt" else "2",
        )
    script(
        "pixel_parity.py",
        "--bin",
        binary,
        "--out-dir",
        proof / "retina",
        "--scene",
        "tile:poraicon",
        "--scale",
        "2",
    )
    script("check_focus.py", "--bin", binary, "--out", proof / "keyboard")
    script(
        "check_focus.py",
        "--bin",
        binary,
        "--out",
        proof / "red-keyboard",
        "--accent",
        "blood-red",
    )
    script(
        "pixel_parity.py",
        "--bin",
        binary,
        "--out-dir",
        proof / "site",
        "--accent",
        "blood-red",
        "--scene",
        "overview",
        "--scene",
        "focused:theme-preview",
        "--scene",
        "state:colorpicker-open",
    )
    script("check_capture.py", "--bin", binary)
    if args.target.startswith("linux"):
        for close in ["wm-delete", "destroy", "resize-destroy"]:
            run(
                "xvfb-run",
                "-a",
                "-s",
                "-screen 0 1600x1000x24",
                sys.executable,
                "scripts/linux/window_smoke.py",
                binary,
                proof / "window" / close,
                "--close",
                close,
            )
        run("/usr/bin/python3", "scripts/linux/accessibility_smoke.py", binary)
        cargo = (
            "--release",
            "--locked",
            "--jobs",
            "3",
            "--manifest-path",
            ROOT / "scripts/linux/accessibility/Cargo.toml",
            "--target-dir",
            os.environ["PORAUI_ACCESSKIT_TARGET"],
        )
        run("cargo", "test", *cargo, "--", "--test-threads=3")
        # The sources have no CPU-specific code, and notices cover both CPUs.
        if args.target == "linux" or not args.split:
            run("cargo", "clippy", *cargo, "--all-targets", "--", "-D", "warnings")
            script("linux/notices.py", "--check")
    if exhaustive_linux:
        script("fuzz.py", "--cases", "512")
    if exhaustive_linux and not args.split:
        consumer()
        for example in ("hello", "form", "theme_switch", "workspace"):
            exe = base / example
            run("blood", "build", example + ".main", "-o", exe)
            run(exe, "--theme", "dark", "--snap", proof / (example + ".png"))


if __name__ == "__main__":
    main()
