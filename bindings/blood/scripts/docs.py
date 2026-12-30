#!/usr/bin/env python3
"""Build the agent and website references from blood map and typecheck every standalone snippet."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from component_examples import EXAMPLES_DIR, load_examples
from installations import EXAMPLES, REF, installation_guide, installations, pin
from scenes import CATALOG, ROOT, SCENES
from snippets import example

VERSION = "0.3.0"
INTRO = """# PoraUI (Blood)

Use Blood 0.0.25 and qualified names in the poraui namespace.
Blood has no import statement. Desktop main provides ui.WindowHost.

## Start

Save the manifest as package.blood and a program below as main.blood.
Set entry to the example namespace followed by .main. Run blood pkg lock,
blood load ., blood check, blood lint and blood run. On Linux, see
bindings/blood/docs/platforms.md for wgpu-native and host library prerequisites.

Keep a stable key for each element. Read state in draw, emit messages to on,
and update the model there. A local style ID expires at the next frame.

For tests without OS capabilities, use poraui.scene.Harness. Opt in to
poraui.capture for the native recorder and poraui.terminal for terminal panes.
Copy the manifest for that tier from bindings/blood/docs/agents/installation.md or
https://porabuild.com/poraui/agent-files/installation.md

"""
CONVENTIONS = """
## Tokens and input

- Resolve poraui.theme.Theme.light() or poraui.theme.Theme.dark() outside draw for the default Gallery White + Pora Crimson palette, or Theme.skin(appearance, .Poracode) for Poracode Indigo. For runtime overrides edit poraui.theme.ThemeDocument and call resolve again.
- poraui.core.Color means Default, Accent, Success, Warning or Danger. poraui.core.RgbaColor is straight linear sRGB. Use poraui.ink to cross the UI boundary.
- Use poraui.pora_icon with a poraui.theme.IconName variant and a descriptive label. Use an empty label only for a decoration in a named control.
- The collection keeps original row indices when filtering and sorting. Store poraui.Collection in the model, call search on edits and apply its poraui.ListEvent in on.
- Put modal surfaces last in the root stack. Save the initiating ui.Id in poraui.OverlayState and call dismiss to restore focus.
- Build with blood check, blood lint and blood test --guard. Use blood map --sig --docs 'poraui.*' and blood show --docs poraui.Button for offline lookup.
- Charts read a poraui.ChartData and a poraui.ChartState from the model. Apply each poraui.ChartEvent in on, and call update on the data to glide to new values. Series colors follow position, so keep the series order stable. Charts shrink to their container, and stretch: true fills it. Put side-by-side charts in poraui.columns, not v.row. stack: .Sum or .Share stacks bars and areas, height: poraui.FILL fills a panel, and a gauge is a radial_chart with sweep: 270.0. Bars take horizontal and values, a ChartSeries takes line: true to sit over bars or dashed: true for a forecast, and zoom: true lets readers drag a range.
- Native capture uses blood build gallery.main -o gallery-app, then ./gallery-app --scene focused:button --theme dark --snap button.png.

## Component functions

The signatures below are compiler output inside namespace poraui. Qualify
calls with poraui. and supply a stable key. The full reference contains a
runnable desktop app for each component.
"""


def compiler():
    result = subprocess.check_output(
        [
            "blood",
            "--json",
            "map",
            "--sig",
            "--docs",
            "packages/",
            "adapters/",
            "gallery/",
            "examples/",
            "benchmarks/",
            "checks/",
        ],
        cwd=ROOT,
    )
    signatures = json.loads(result)["sigs"]
    all_api = {}
    for entry in signatures:
        if entry["visibility"] != "pub" or entry["kind"] not in {
            "struct",
            "fn",
            "enum",
            "const",
        }:
            continue
        name = entry["name"]
        file = entry["file"].replace("\\", "/")
        if file.startswith((
            "packages/compat_vectors/",
            "packages/bridge/",
            "packages/studio_demo/",
            "packages/poraui_bridge/",
        )):
            continue
        if not entry.get("doc", "").strip():
            raise ValueError(f"Undocumented public declaration {name}")
        if not file.startswith(("packages/", "adapters/")):
            continue
        all_api[name] = {
            "name": name,
            "kind": entry["kind"],
            "file": file,
            "sig": entry["sig"],
            "doc": entry["doc"],
        }
    for name, e in all_api.items():
        if e["kind"] not in ("struct", "enum"):
            continue
        src = (ROOT / e["file"]).read_text()
        match = re.search(
            r"(?m)^pub (?:struct|enum) "
            + re.escape(name.rsplit(".", 1)[1])
            + r"\b[^\n{]*\{",
            src,
        )
        if not match:
            raise ValueError(f"Missing source definition for {name}")
        start = match.start()
        depth = 0
        lines = []
        for line in src[start:].splitlines():
            if line.lstrip().startswith("///"):
                lines.append(line)
                continue
            if re.match(r"^\s+(?:@std\.Json\([^)]*\) )?pub \w+\s*:", line) and (
                not lines or not lines[-1].strip().startswith("///")
            ):
                raise ValueError(f"Undocumented field in {name}: {line}")
            depth += line.count("{") - line.count("}")
            if not line.strip().startswith("priv "):
                lines.append(line)
            if depth == 0:
                break
        e["declaration"] = "\n".join(lines)
    return dict(sorted(all_api.items()))


def studio_presets():
    """Publish the same resolved OKLCH inputs as Preset.accent."""
    source = (ROOT / "packages/theme/theme.blood").read_text()
    source = source.split("pub fn Preset.accent(", 1)[1].split("\n}", 1)[0]
    presets = []
    for lhs, expression in re.findall(r"(?m)^ +(\.[^=]+?) => (.+)$", source):
        values = []
        for triple in re.findall(r"poraui\.core\.oklch\(([^)]*)\)", expression):
            l, c, h = map(float, triple.split(","))
            values.append({"l": l, "c": c, "h": h})
        if len(values) not in (1, 2):
            raise ValueError(f"Unknown preset expression {lhs}")
        for symbol in re.findall(r"\.(\w+)", lhs):
            presets.append(
                {
                    "id": {"BloodRed": "blood-red", "Default": "default"}.get(
                        symbol, symbol.lower()
                    ),
                    "symbol": symbol,
                    "label": {
                        "BloodRed": "Blood Red",
                        "Default": "Pora Crimson",
                    }.get(symbol, symbol),
                    "dark": values[0],
                    "light": values[-1],
                }
            )
    if len(presets) != 8 or presets[0]["id"] != "default":
        raise ValueError("Update the Theme Studio preset list")
    return presets


def api_context(api, signature, show_icons):
    # Resolve relative names in the declaring package. ui.Size and
    # poraui.capture.Size are deliberately different from poraui.core.Size.
    excluded = {"poraui.theme.Theme"}
    if not show_icons:
        excluded.add("poraui.theme.IconName")
    seen = set()
    result = []
    pending = [("poraui", signature)]
    while pending:
        owner, text = pending.pop(0)
        for token in re.findall(r"(?<![.\w])(?:poraui(?:\.\w+)*\.)?[A-Z]\w*\b", text):
            qualified = token if token.startswith("poraui.") else owner + "." + token
            obj = api.get(qualified)
            if (
                not obj
                or obj["kind"] not in ("enum", "struct")
                or qualified in seen
                or qualified in excluded
            ):
                continue
            seen.add(qualified)
            methods = [
                member
                for key, member in api.items()
                if key.startswith(qualified + ".") and member["kind"] == "fn"
            ]
            result.append(dict(**obj, methods=methods))
            # Only follow referenced types in public field/variant shapes.
            declaration = "\n".join(
                line
                for line in obj["declaration"].splitlines()
                if not line.lstrip().startswith("///")
            )
            for method in methods:
                if method["name"].endswith(
                    (
                        ".new",
                        ".from_keys",
                        ".apply",
                        ".single",
                        ".between",
                        ".update",
                    )
                ):
                    declaration += "\n" + method["sig"]
            # A flat enum contains variants, no linked type names.
            if obj["kind"] == "struct" or ":" in declaration:
                pending.append((qualified.rsplit(".", 1)[0], declaration))
    return result


def website(api):
    has_examples = EXAMPLES_DIR.is_dir() and any(EXAMPLES_DIR.glob("*.json"))
    all_examples = load_examples(allow_partial=True) if has_examples else {}
    entries = []
    for item in CATALOG:
        fn = item["function"]
        symbol = api["poraui." + fn]
        if symbol["file"] != item["source"]:
            raise ValueError(f"Implementation moved for {fn}")
        usage = example(fn)
        if "poraui." + fn + "(" not in usage:
            raise ValueError(f"Example omits {fn}")
        related = api_context(api, symbol["sig"], fn == "pora_icon")
        links = set(item["related"])
        if (
            len(links) != 4
            or item["slug"] in links
            or not links.issubset({row["slug"] for row in CATALOG})
        ):
            raise ValueError(f"Bad sibling links on {item['slug']}")
        entry = dict(
            **item,
            signature=symbol["sig"],
            summary=symbol["doc"],
            usage=usage,
            types=related,
        )
        slug_examples = all_examples.get(item["slug"])
        if slug_examples:
            public_examples = []
            for ex in slug_examples:
                audit_symbols(EXAMPLES_DIR / f"{item['slug']}.json", api, ex["code"])
                public_examples.append({k: v for k, v in ex.items() if k != "fn"})
            entry["examples"] = public_examples
        entries.append(entry)
    return {
        "version": VERSION,
        "components": entries,
        "scenes": SCENES,
        "presets": studio_presets(),
    }


def default_app_manifest(ref: str = REF) -> str:
    return (
        'Package {\n'
        '    name: "sample_button"\n'
        '    entry: "sample_button.main"\n'
        '    deps: [\n'
        '        Dep { name: "ui", source: .Blood, allow_ffi: true, allow_callbacks: ["blood_ui_live_relayout_cb"] }\n'
        '        Dep { name: "ui.app", source: .Blood, allow_ffi: true }\n'
        f'        Dep {{ name: "poraui.core", source: .Git {{ url: "https://github.com/Porabuild/PoraUI.git", {pin(ref)}, path: "bindings/blood/packages/core" }} }}\n'
        f'        Dep {{ name: "poraui.theme", source: .Git {{ url: "https://github.com/Porabuild/PoraUI.git", {pin(ref)}, path: "bindings/blood/packages/theme" }} }}\n'
        f'        Dep {{ name: "poraui", source: .Git {{ url: "https://github.com/Porabuild/PoraUI.git", {pin(ref)}, path: "bindings/blood/packages/components" }} }}\n'
        '    ]\n'
        '}'
    )


def outputs(api, site):
    readme = ROOT / "README.md"
    readme_text = readme.read_text(encoding="utf-8") if readme.is_file() else ""
    if "```blood\n" in readme_text:
        manifest = readme_text.split("```blood\n", 1)[1].split("\n```", 1)[0]
    else:
        manifest = default_app_manifest()
    if manifest.count(pin(REF)) != 3:
        raise ValueError(
            "The app manifest must pin the three direct PoraUI dependencies"
        )
    setup = INTRO + "```blood\n" + manifest + "\n```\n\n"
    short = (
        setup
        + "## Minimal application\n\n```blood\n"
        + example("button")
        + "\n```\n"
        + CONVENTIONS
    )
    full = setup
    for group in ("display", "buttons", "forms", "overlays", "colors", "dates", "charts"):
        short += "\n### " + group + "\n\n```text\n"
        full += "\n## " + group + "\n"
        for item in site["components"]:
            if item["group"] != group:
                continue
            short += item["signature"] + "\n"
            full += "\n### " + item["name"] + "\n\n" + item["summary"] + "\n\n"
            full += (
                "Source in "
                + item["source"]
                + "\n\n```blood\n"
                + item["usage"]
                + "\n```\n"
            )
        short += "```\n"
    full += "\n## API by qualified name\n"
    for name, symbol in api.items():
        full += (
            "\n### "
            + name
            + "\n\n"
            + symbol["doc"]
            + "\n\n```text\n"
            + symbol.get("declaration", symbol["sig"])
            + "\n```\n"
        )
    return {
        ROOT / "llms.txt": short,
        ROOT / "llms-full.txt": full,
        ROOT / "docs/agents/installation.md": installation_guide(installations(REF)),
        ROOT / "docs/api.json": json.dumps(site, ensure_ascii=False, indent=2) + "\n",
    }


def audit_symbols(path, api, text=None):
    if text is None:
        text = path.read_text(encoding="utf-8")
    for token in re.findall(r"\bporaui\.[a-zA-Z_]\w*(?:\.\w+)*", text):
        key = token.rsplit(".", 1)[0]
        if token in api or token in (
            "poraui.capture",
            "poraui.scene",
            "poraui.terminal",
            "poraui.core",
            "poraui.theme",
            "poraui.bridge",
            "poraui.studio_demo",
        ):
            continue
        if (
            key in api
            and api[key]["kind"] == "enum"
            and re.search(
                r"\b" + re.escape(token.split(".")[-1]) + r"\b",
                api[key]["declaration"],
            )
        ):
            continue
        raise ValueError(f"Unknown API {token} in {path.name}")


def audit(sources, api):
    programs = {}
    for path in sources:
        text = path.read_text()
        for block in re.findall(r"(?ms)^```blood[ \t]*\n(.*?)^```", text):
            src = block.strip()
            if src.startswith("Package {"):
                if not all(
                    token in src
                    for token in (
                        "poraui.core",
                        "poraui.theme",
                        "poraui",
                        "ui.app",
                        "allow_callbacks",
                    )
                ):
                    raise ValueError(f"Incomplete consumer manifest in {path}")
                continue
            found = re.search(r"(?m)^namespace ([\w.]+)", src)
            if not found or "pub fn main()" not in src:
                raise ValueError(
                    f"Snippet needs a namespace and runnable main in {path}"
                )
            ns = found[1]
            if programs.setdefault(ns, src) != src:
                raise ValueError(f"Two different snippets share namespace {ns}")
        audit_symbols(path, api, text)
    expected = {"sample_" + item["function"] for item in CATALOG}
    if set(programs) != expected:
        raise ValueError(f"Unexpected runnable examples {expected ^ set(programs)}")
    return programs


def parse_shard(value):
    """Read a one-based I/N shard such as 2/4."""
    match = re.fullmatch(r"([1-9]\d*)/([1-9]\d*)", value)
    if not match or int(match[1]) > int(match[2]):
        raise argparse.ArgumentTypeError(f"Expected I/N with 1 <= I <= N, got {value}")
    return int(match[1]), int(match[2])


def shard_programs(programs, shard):
    """Deal sorted names round-robin so every program lands in exactly one shard."""
    index, total = shard
    names = sorted(programs)[index - 1 :: total]
    if not names:
        raise ValueError(f"Shard {index}/{total} has no programs")
    return {name: programs[name] for name in names}


def compile_programs(programs, link):
    with TemporaryDirectory(prefix="poraui-blood-docs-") as tmp:
        base = Path(tmp) / "source"
        for pkg in ("core", "theme", "components", "scene"):
            shutil.copytree(ROOT / "packages" / pkg, base / "packages" / pkg)
        docs = base / "programs"
        docs.mkdir()
        (base / "workspace.blood").write_text(
            'Workspace { toolchain: "0.0.25", members: ["packages/core", "packages/theme", "packages/components", "packages/scene", "programs"] }\n'
        )
        # Exercise only the packages granted by the minimal install manifest.
        readme = ROOT / "README.md"
        if not readme.is_file():
            readme = ROOT / "docs/agents/installation.md"
        manifest = (
            readme.read_text()
            .split("```blood\n", 1)[1]
            .split("\n```", 1)[0]
        )
        pkg = re.sub(
            r'(Dep \{ name: "poraui(?:\.theme|\.core)?"), source: \.Git \{[^}]+\}',
            r"\1",
            manifest,
        )
        if ".Git" in pkg or "poraui.capture" in pkg:
            raise RuntimeError("Review the documentation install manifest")
        (docs / "package.blood").write_text(pkg)
        # Each program is a real entry point. Calling main through another
        # entry point changes Blood's capability checks for the host layer.
        for name, src in programs.items():
            (docs / (name + ".blood")).write_text(src + "\n")
        env = dict(os.environ, BLOOD_DB=str(Path(tmp) / "store"))

        def blood(*args):
            subprocess.run(["blood", *args], check=True, cwd=base, env=env)

        blood("pkg", "lock", "--offline")
        blood("load", ".")
        blood("check")
        lint = json.loads(
            subprocess.check_output(
                ["blood", "--json", "lint", "programs/"], cwd=base, env=env
            )
        )
        if lint["count"] != 0:
            raise RuntimeError(
                f"Generated examples have lint findings: {lint['findings'][:2]}"
            )
        if link:
            for name in programs:
                binary = Path(tmp) / (name + (".exe" if os.name == "nt" else ""))
                blood("build", "--dev", name + ".main", "-o", str(binary))
                if not binary.is_file() or binary.stat().st_size == 0:
                    raise RuntimeError(f"No executable produced for {name}")
                binary.unlink()
        print(f"{len(programs)} standalone programs verified by Blood")


def main():
    for package in ROOT.glob("**/package.blood"):
        rel_parts = package.relative_to(ROOT).parts
        if rel_parts[0] not in {
            "packages",
            "adapters",
            "examples",
            "gallery",
            "benchmarks",
            "checks",
        }:
            continue
        if rel_parts[:2] == ("packages", "bridge"):
            continue
        if f'version: "{VERSION}"' not in package.read_text(encoding="utf-8"):
            raise SystemExit(f"Release version drift in {package.relative_to(ROOT)}")
    overview = (ROOT / "gallery/overview.blood").read_text(encoding="utf-8")
    if f'"version", "v{VERSION}"' not in overview:
        raise SystemExit("Gallery version does not match the installation manifests")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--link",
        action="store_true",
        help="Link every example as a standalone executable",
    )
    parser.add_argument(
        "--shard",
        type=parse_shard,
        metavar="I/N",
        help="With --link, compile and link one slice of the examples in its own Blood store",
    )
    parser.add_argument(
        "--site",
        type=Path,
        help="Synchronize generated catalog and public agent text into a website checkout",
    )
    args = parser.parse_args()
    if args.shard and not args.link:
        parser.error("--shard needs --link")
    api = compiler()
    site = website(api)
    files = outputs(api, site)
    for path, body in files.items():
        if args.check:
            if not path.exists() or path.read_text() != body:
                raise SystemExit(f"Drift in {path.name}. Run python3 scripts/docs.py")
        else:
            path.write_text(body)
    print(
        f"{len(api)} exported API declarations · {len(site['components'])} documented components"
    )
    if args.check or args.link:
        sources = [
            p
            for p in [
                ROOT / "llms.txt",
                ROOT / "llms-full.txt",
                ROOT / "README.md",
                ROOT / "skills/poraui-blood/SKILL.md",
            ]
            if p.is_file()
        ]
        for guide in [
            ROOT / "AGENTS.md",
            ROOT / "CLAUDE.md",
            ROOT / "docs/architecture.md",
            ROOT / ".claude/skills/performance/SKILL.md",
            *sorted((ROOT / "docs/agents").glob("*.md")),
        ]:
            if guide.is_file():
                audit_symbols(guide, api)
        programs = audit(sources, api)
        if args.shard:
            total = len(programs)
            programs = shard_programs(programs, args.shard)
            print(f"Shard {args.shard[0]}/{args.shard[1]}: {len(programs)} of {total} programs")
        compile_programs(programs, args.link)
    if args.site:
        product = args.site.resolve() / "app/poraui-blood"
        target = product / "agent-files"
        target.mkdir(parents=True, exist_ok=True)
        for path in [
            "llms.txt",
            "llms-full.txt",
            "AGENTS.md",
            "skills/poraui-blood/SKILL.md",
            "docs/agents/workflow.md",
            "docs/agents/components.md",
            "docs/agents/installation.md",
            "docs/agents/headless-gallery.md",
        ]:
            name = Path(path).name
            shutil.copyfile(
                ROOT / path, target / (name + ".txt" if name.endswith(".md") else name)
            )
        shutil.copyfile(ROOT / "docs/api.json", product / "catalog.json")
        packages = installations(REF)
        for name in EXAMPLES:
            # The website also publishes these applications as raw Blood.
            del packages[name]["program"]
        (product / "installations.json").write_text(
            json.dumps(packages, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        (product / "studio-presets.json").write_text(
            json.dumps(site["presets"], indent=2) + "\n"
        )


if __name__ == "__main__":
    main()
