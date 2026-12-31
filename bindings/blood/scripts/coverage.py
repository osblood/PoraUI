#!/usr/bin/env python3
"""Build a scene-by-scene matrix from the reviewed catalog and paired render evidence."""

import json
from argparse import ArgumentParser
from statistics import median

from scenes import CATALOG, FOCUSED, ROOT, SCENES, SHELL, STATES, TILES

DOCS = ROOT / "docs"
RESULT = DOCS / "parity.md"
SITE = "https://porabuild.com/poraui/blood"
GROUPS = {
    "display": "Display and surfaces",
    "buttons": "Buttons and navigation",
    "forms": "Forms and inputs",
    "overlays": "Overlays and menus",
    "colors": "Color controls",
    "dates": "Date and time",
    "charts": "Charts",
}


def link(scene):
    key, value = scene.split(":", 1) if ":" in scene else ("category", scene)
    if key == "focused":
        key = "component"
    return f"{SITE}/gallery/index.html?{key}={value}&embed=1&theme=light"


PAIR_FIELDS = ("mae", "foreground_mae", "mask_iou", "identical")
PAIRED_COUNTS = {"shell": 50, "tile": 138, "state": 36, "focused": 140}
PORAUI_ONLY_SLUGS = {
    "togglebuttongroup",
    "disclosuregroup",
    "switchgroup",
    "emptystate",
    "calendaryearpicker",
}


CHART_SLUGS = {entry["slug"] for entry in CATALOG if entry["group"] == "charts"}
# Charts are native to PoraUI. PoraUI has no open-source chart to compare with.
CHART_SCENES = {"charts", "state:linechart-inspect", "state:barchart-layouts"}


def has_pair(row):
    return all(field in row for field in PAIR_FIELDS)


def build():
    render = json.loads((DOCS / "evidence/visual-parity.json").read_text())
    rows = {(row["scene"], row["theme"]): row for row in render["rows"]}
    expected = {(name, theme) for name in SCENES for theme in ["light", "dark"]}
    if render["failures"] or set(rows) != expected or len(render["rows"]) != 422:
        raise ValueError("Expected 422 native renders (211 scenes × 2 appearances)")
    if not all(
        row["semantics"] and row["nodes"] > 2 and row["foreground"] > 0
        for row in rows.values()
    ):
        raise ValueError("A stage was empty or had no semantics")
    for row in rows.values():
        present = [field for field in PAIR_FIELDS if field in row]
        if present and len(present) != len(PAIR_FIELDS):
            raise ValueError(f"Incomplete PoraUI Rune pair metrics in {row['scene']} {row['theme']}")
    unpaired_expected = {
        (f"{kind}:{slug}", theme)
        for slug in PORAUI_ONLY_SLUGS | CHART_SLUGS
        for kind in ("tile", "focused")
        for theme in ("light", "dark")
    }
    unpaired_expected |= {(scene, theme) for scene in CHART_SCENES for theme in ("light", "dark")}
    unpaired_actual = {key for key, row in rows.items() if not has_pair(row)}
    if unpaired_actual != unpaired_expected:
        raise ValueError(
            f"Unexpected unpaired scenes: {sorted(unpaired_actual ^ unpaired_expected)}"
        )
    controls = {entry["slug"] for entry in CATALOG}
    if {entry["slug"] for entry in CATALOG if entry["extra"]} != {
        "poraicon",
        "hovercard",
        "commandpalette",
    }:
        raise ValueError("Missing additional components")
    if controls != set(TILES) or controls | {"theme-preview"} != set(FOCUSED):
        raise ValueError("Catalog and gallery disagree")
    lines = [
        "# Component and scene coverage",
        "",
        "Every row below links to a live stage. Each tile, focused view and named state was rendered in light and dark mode. PoraUI Rune contains 69 components (182 scenes, 364 paired images). The 5 additional PoraUI controls (`ToggleButtonGroup`, `DisclosureGroup`, `SwitchGroup`, `EmptyState`, and `CalendarYearPicker`) are verified directly against PoraUI CSS. The 8 charts are native to PoraUI, since PoraUI has no open-source charts. Together they bring PoraUI to 82 components (211 scenes, 422 native renders). These extensions show `—` instead of a synthetic comparison. A plus sign marks PoraIcon, HoverCard and CommandPalette.",
        "",
        "## Native comparison",
        "",
        "Mean absolute error (MAE) is the mean absolute difference per RGB channel on a 0–255 scale. The table shows medians across the 364 PoraUI Rune-paired images. The foreground mask marks pixels differing from the top-left color by more than five in any channel. The foreground MAE uses the union of both masks. IoU is their intersection divided by the union. Font rasterization, position, content and native material effects can all change these measurements. Coverage describes the inventory. It makes no claim of pixel identity.",
        "",
        "| Group | Scenes | Total renders | Paired images | Median MAE | Foreground MAE | Mask IoU | Identical |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for group, names in [
        ("shell", SHELL),
        ("tile", TILES),
        ("state", STATES),
        ("focused", FOCUSED),
    ]:
        group_rows = [
            row
            for (scene, _), row in rows.items()
            if (":" not in scene if group == "shell" else scene.startswith(group + ":"))
        ]
        if len(group_rows) != len(names) * 2:
            raise ValueError(group)
        paired_rows = [row for row in group_rows if has_pair(row)]
        if len(paired_rows) != PAIRED_COUNTS[group]:
            raise ValueError(f"Expected {PAIRED_COUNTS[group]} paired {group} rows, got {len(paired_rows)}")
        metrics = [
            median(row[field] for row in paired_rows)
            for field in ("mae", "foreground_mae", "mask_iou")
        ]
        lines.append(
            f"| {group.title()} | {len(names)} | {len(group_rows)} | {len(paired_rows)} | {metrics[0]:.3f} | {metrics[1]:.3f} | {metrics[2]:.3f} | {sum(r['identical'] for r in paired_rows)} |"
        )
    lines += [
        "",
        "[All 422 render records (364 paired with PoraUI Rune, 58 PoraUI-only)](evidence/visual-parity.json) · [Verification notes](verification.md) · [Frame timings](performance.md)",
        "",
    ]
    for group, heading in GROUPS.items():
        subset = [item for item in CATALOG if item["group"] == group]
        lines.extend(
            [
                f"## {heading} ({len(subset)})",
                "",
                "| Component docs | Implementation | Tile MAE L / D | Focus MAE L / D | State | Live flags |",
                "| --- | --- | ---: | ---: | --- | --- |",
            ]
        )
        for item in subset:
            slug = item["slug"]
            name = item["name"] + (" +" if item["extra"] else "")
            source = f"[`poraui.{item['function']}`](../{item['source']})"
            samples = []
            for kind in ("tile", "focused"):
                scene = kind + ":" + slug
                pair = [rows[scene, m] for m in ["light", "dark"]]
                if all(has_pair(r) for r in pair):
                    errors = " / ".join(f"{r['mae']:.2f}" for r in pair)
                else:
                    errors = "—"
                samples.append(f"[{errors}]({link(scene)})")
            state = item.get("state")
            panel = f"[{state}]({link('state:' + state)})" if state else "—"
            lines.append(
                f"| [{name}]({SITE}/docs/components/{slug}) | {source} | {samples[0]} | {samples[1]} | {panel} | {', '.join(item['states']) or '—'} |"
            )
        lines += [""]
    lines += ["## Shells and additional stage", ""]
    for scene in [*SHELL, "focused:theme-preview"]:
        lines.append(f"- [{scene}]({link(scene)})")
    lines += [
        "",
        "## Examples and browser verification",
        "",
        "The [standalone applications](https://porabuild.com/poraui/blood/docs/examples) are hello, form, theme_switch and workspace. Their 18 named views produce 36 native light and dark captures.",
        "",
        f"The browser gate exercises {sum(len(entry['states']) for entry in CATALOG)} explicit live flags and their reversals, verifies the presence of all 368 Lucide symbols across 21 pages, and checks all seven theme presets in both appearances. It checks Blood Red at startup and on every website scene. See [the Wasm checks](../scripts/check_wasm.mjs) and [cross-platform icon masks](evidence/icon-masks.json).",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    if parser.parse_args().check:
        if RESULT.read_text() != build():
            raise SystemExit(
                "Coverage matrix drift. Check the evidence and regenerate scripts/coverage.py."
            )
    else:
        RESULT.write_text(build(), encoding="utf-8")
    print("82 controls, 211 stages, 422 native renders (364 paired with PoraUI Rune, 58 PoraUI-only), no missing semantic trees")
