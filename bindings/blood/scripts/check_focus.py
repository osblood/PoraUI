#!/usr/bin/env python3
"""Replay keyboard focus and examine the actual GPU pixels outside each declared ring anchor."""

import argparse
import json
import math
import subprocess as sp
from pathlib import Path

from compare_captures import compare
from PIL import Image, ImageChops

CASES = {
    "button": ["Tab"],
    "tabs": ["Tab"],
    "calendar": ["Tab"],
    "checkbox": ["Tab"],
    "slider-minimum": ["Tab", "Tab"],
    "slider-maximum": ["Tab", "Tab", "Tab"],
    # Editable text fields intentionally omit GPU focus_for rings (S10 / U2).
    "table": ["Tab"],
    "listbox": ["Tab"],
    "listbox-down": ["Tab", "ArrowDown"],
    "listbox-end": ["Tab", "End"],
}


def capture(binary, directory, label, keys, mode, scale, accent):
    name = label.split("-")[0]
    root = directory / (label + "-" + mode + "-" + str(scale) + "x")
    events = [
        {"t": 0.05 * (i + 1), "type": "key", "name": key} for i, key in enumerate(keys)
    ]
    script = root.with_suffix(".script.json")
    script.write_text(json.dumps({"events": events}))
    cmd = [
        binary,
        "--scene",
        "focused:" + name,
        "--motion",
        "instant",
        "--scale",
        str(scale),
        "--theme",
        mode,
        "--accent",
        accent,
        "--script",
        script,
        "--frames",
        "12",
        "--snap",
        root.with_suffix(".png"),
        "--trace",
        root.with_suffix(".json"),
    ]
    sp.run(cmd, check=True)
    records = json.loads(root.with_suffix(".json").read_text())
    if len(records) != 12 or bool(keys) != records[-1]["keyboard_focus"]:
        raise ValueError(f"{label} did not receive the expected input")
    return root.with_suffix(".png"), records[-1]["ring"]


def sides(before, after, box, scale):
    with Image.open(before) as a, Image.open(after) as b:
        delta = ImageChops.difference(a.convert("RGB"), b.convert("RGB"))
    x, y, w, h = (box[k] * scale for k in ("x", "y", "w", "h"))
    if not (
        x >= 0
        and y >= 0
        and w > 0
        and h > 0
        and x + w <= delta.width
        and y + h <= delta.height
    ):
        raise ValueError(f"Unreachable ring at {box}")

    # Keyboard and hover fills can also differ. Only sample 1–4 points outside
    # the native anchor, on the four centerlines away from rounded corners.
    def peak(edge, horizontal):
        along = w if horizontal else h
        offset = (x if horizontal else y) + along * 0.5
        return max(
            max(delta.getpixel((i, j) if horizontal else (j, i)))
            for i in range(
                math.floor(offset) - 2 * scale, math.floor(offset) + 2 * scale
            )
            for j in range(math.floor(edge) - scale, math.ceil(edge) + scale)
            if 0 <= i < (delta.width if horizontal else delta.height)
            and 0 <= j < (delta.height if horizontal else delta.width)
        )

    gap = 2.75 * scale
    return {
        "left": peak(x - gap, False),
        "top": peak(y - gap, True),
        "right": peak(x + w + gap, False),
        "bottom": peak(y + h + gap, True),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--scale", action="append", type=int, choices=[1, 2])
    parser.add_argument("--accent", default="default-blue")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    binary = args.bin.resolve()
    data = []
    missing = []
    for scale in args.scale or [1, 2]:
        for mode in ("light", "dark"):
            idle = {}
            for case, keys in CASES.items():
                subject = case.split("-")[0]
                if subject not in idle:
                    idle[subject], original = capture(
                        binary,
                        args.out,
                        subject + "-idle",
                        [],
                        mode,
                        scale,
                        args.accent,
                    )
                    if original is not None:
                        raise ValueError(f"{subject} exposed a focus ring before input")
                after, ring = capture(
                    binary, args.out, case, keys, mode, scale, args.accent
                )
                if not ring:
                    raise ValueError(
                        f"{case} has keyboard focus without a drawable focus anchor"
                    )
                before = idle[subject]
                peaks = sides(before, after, ring, scale)
                data.append(
                    {
                        "case": case,
                        "keys": keys,
                        "mode": mode,
                        "accent": args.accent,
                        "scale": scale,
                        "ring": ring,
                        "peaks": peaks,
                    }
                )
                if min(peaks.values()) <= 12:
                    missing.append((case, mode, scale, peaks))
                if scale == 1:
                    compare(
                        [
                            ("Before input · " + subject, before),
                            ("After " + " then ".join(keys) + " · " + mode, after),
                        ],
                        args.out / (case + "-" + mode + ".png"),
                    )
    (args.out / "rings.json").write_text(json.dumps(data, indent=2) + "\n")
    if missing:
        raise SystemExit(f"Focus ring missing at a viewport edge in {missing}")
    print(f"{len(data)} active controls with measured contrast on all four focus edges")


if __name__ == "__main__":
    main()
