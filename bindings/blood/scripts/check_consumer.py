#!/usr/bin/env python3
"""Install the README as an unrelated downstream project and verify the actual dependency graph."""

import json
import os
import re
import shutil
import subprocess
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory

from docs import VERSION
from installations import EXAMPLES, UPSTREAM, installation_guide, installations, pin
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]


def verify_preview(path, size):
    with Image.open(path) as image:
        if image.format != "PNG" or image.size != size:
            raise RuntimeError(f"Unexpected example output {path}")
        frame = image.convert("RGB")
        background = Image.new("RGB", size, frame.getpixel((0, 0)))
        if not ImageChops.difference(frame, background).getbbox():
            raise RuntimeError(f"Empty example output {path}")


def consumer(*, published=False, build=True):
    package, program = re.findall(
        r"(?ms)^```blood\n(.*?)^```", (ROOT / "README.md").read_text(encoding="utf-8")
    )
    refs = set(re.findall(r'(?:tag|rev): "([^"]+)"', package))
    if len(refs) != 1 or UPSTREAM not in package:
        raise ValueError("Example must pin one PoraUI revision")
    ref = next(iter(refs))
    if ref.startswith("v") and ref != f"v{VERSION}":
        raise ValueError(f"Example pins {ref} but the packages are {VERSION}")
    cases = installations(ref)
    if (ROOT / "docs/agents/installation.md").read_text(
        encoding="utf-8"
    ) != installation_guide(cases):
        raise ValueError("Regenerate the installation guide with scripts/docs.py")
    with TemporaryDirectory(prefix="blood-consumer-") as tmp:
        base = Path(tmp).resolve()
        source = base / "upstream"
        # A local fixture has a unique file:// URL. Do not retain it in a
        # contributor's package store or publish it in the main branch cache.
        env = dict(
            os.environ,
            BLOOD_DB=str(base / "database"),
            BLOOD_PKG_CACHE=str(base / "dependencies"),
            GIT_TERMINAL_PROMPT="0",
        )
        if not published:
            # Exercise the Git source type and omit workspace privileges.
            repo_root = ROOT.parent.parent if (ROOT.parent.parent / "workspace.blood").is_file() else ROOT
            blood_root = source / "bindings/blood"
            blood_root.mkdir(parents=True)
            shutil.copytree(ROOT / "packages", blood_root / "packages")
            shutil.copytree(ROOT / "adapters", blood_root / "adapters")
            shutil.copy2(ROOT / "workspace.blood", blood_root)
            shutil.copy2(repo_root / "workspace.blood", source / "workspace.blood")

            def git(*args):
                subprocess.run(
                    [
                        "git",
                        "-c",
                        "user.name=PoraUI test",
                        "-c",
                        "user.email=test@invalid.example",
                        "-c",
                        "commit.gpgsign=false",
                        "-c",
                        "tag.gpgSign=false",
                        *args,
                    ],
                    cwd=source,
                    check=True,
                )

            git("init", "--quiet", "--initial-branch=main")
            git("add", "--", "workspace.blood", "bindings/blood")
            git("commit", "--quiet", "-m", "Local package installation fixture")
            fixture = ref
            if ref.startswith("v"):
                git("tag", ref)
            else:
                # The fixture has its own history, so pin its commit instead.
                fixture = subprocess.check_output(
                    ["git", "rev-parse", "HEAD"], cwd=source, text=True
                ).strip()

            def local(manifest):
                return manifest.replace(UPSTREAM, source.as_uri()).replace(
                    pin(ref), pin(fixture)
                )

            package = local(package)
            env["BLOOD_PKG_ALLOW_LOCAL"] = "1"
        app = base / "app"
        app.mkdir()
        (app / "package.blood").write_text(package, encoding="utf-8")
        (app / "main.blood").write_text(program, encoding="utf-8")

        def blood(*args):
            subprocess.run(["blood", *args], cwd=app, env=env, check=True)

        blood("pkg", "lock")
        # A Git revision and a resolved package version are independent in Blood.
        # Check both so a new tag cannot silently inherit version 0.1.0.
        records = (
            (app / "package.lock").read_text(encoding="utf-8").split("LockedDep {")
        )
        installed_versions = [
            record
            for record in records
            if re.search(r'name: "poraui(?:\.[a-z]+)?"', record)
        ]
        if len(installed_versions) != 3 or any(
            f'version: "{VERSION}"' not in record
            for record in installed_versions
        ):
            raise ValueError(f"Expected core, theme and components {VERSION} from {ref}")
        blood("pkg", "fetch", "--offline")
        blood("load", ".")
        blood("check")
        blood("lint")

        # A Git dependency has its own visibility boundary. Verify the actual
        # consumer's offline symbol lookup in addition to the authoring workspace.
        def inspection(*args):
            return json.loads(
                subprocess.check_output(
                    ["blood", "--json", *args],
                    cwd=app,
                    env=env,
                )
            )

        installed = {
            entry["name"]: entry
            for entry in inspection("map", "--sig", "--docs", "poraui.*")["sigs"]
            if entry["visibility"] == "pub"
        }
        if inspection("lint")["count"]:
            raise ValueError("Lint findings in the base application")
        reference = json.loads((ROOT / "docs/api.json").read_text(encoding="utf-8"))
        for component in reference["components"]:
            name = "poraui." + component["function"]
            entry = installed.get(name)
            if (
                not entry
                or not entry.get("doc")
                or entry["sig"] != component["signature"]
            ):
                raise ValueError(
                    f"{name} is missing, undocumented or changed in the consumer"
                )
        button = inspection("show", "--docs", "poraui.Button")
        members = {m["name"]: m["doc"] for m in button["member_docs"]}
        if (
            not button["doc"]
            or not members.get("icon_only")
            or not all(members.values())
        ):
            raise ValueError("The installed Button is missing field documentation")
        print(
            f"Consumer found {len(reference['components'])} public components and {len(members)} documented Button fields"
        )
        if build:
            exe = base / ("consumer.exe" if os.name == "nt" else "consumer")
            blood("build", "sample_button.main", "-o", str(exe))
            if not exe.is_file() or not exe.stat().st_size:
                raise RuntimeError("No consumer binary")
            print(f"Consumer app built, {exe.stat().st_size} bytes")
        # A workspace member can accept caller-provided effects which Blood
        # checks again on a Git dependency. Install every tier independently.
        for name, spec in cases.items():
            app = base / name
            app.mkdir()
            manifest = spec["manifest"]
            if not published:
                manifest = local(manifest)
            (app / "package.blood").write_text(manifest, encoding="utf-8")
            (app / "main.blood").write_text(spec["program"], encoding="utf-8")
            blood("pkg", "lock")
            blood("pkg", "fetch", "--offline")
            blood("load", ".")
            blood("check")
            blood("lint")
            if inspection("lint")["count"]:
                raise ValueError(f"Lint findings in standalone {name}")
            if build:
                exe = base / (name + "-app" + (".exe" if os.name == "nt" else ""))
                blood("build", name + ".main", "-o", str(exe))
                if name in EXAMPLES:
                    scene, width, height = EXAMPLES[name]
                    png = base / (name + ".png")
                    subprocess.run(
                        [exe, "--scene", scene, "--theme", "light", "--snap", png],
                        cwd=app,
                        env=env,
                        check=True,
                    )
                    verify_preview(png, (width, height))
                    dark = base / (name + "-dark.png")
                    subprocess.run(
                        [exe, "--scene", scene, "--theme", "dark", "--snap", dark],
                        cwd=app,
                        env=env,
                        check=True,
                    )
                    verify_preview(dark, (width, height))
                    if dark.read_bytes() == png.read_bytes():
                        raise RuntimeError(f"Dark theme was ignored by {name}")
                    branded = base / (name + "-poracode.png")
                    subprocess.run(
                        [
                            exe,
                            "--scene",
                            scene,
                            "--theme",
                            "light",
                            "--accent",
                            "poracode",
                            "--snap",
                            branded,
                        ],
                        cwd=app,
                        env=env,
                        check=True,
                    )
                    verify_preview(branded, (width, height))
                    if branded.read_bytes() == png.read_bytes():
                        raise RuntimeError(f"Accent was ignored by {name}")
                else:
                    subprocess.run([exe], cwd=app, env=env, check=True)
                print(
                    f"Ran {name} as a standalone consumer, {exe.stat().st_size} bytes",
                    flush=True,
                )
        print(
            "Published package verified"
            if published
            else "Local Git installation verified"
        )


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "--published",
        action="store_true",
        help="Use the real GitHub URL and version from README",
    )
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    consumer(published=args.published, build=not args.check_only)
