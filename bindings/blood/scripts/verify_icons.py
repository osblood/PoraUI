#!/usr/bin/env python3
"""Check all rendered Lucide masks at 1× and 2× and compare the native backends."""

import itertools
import json
import subprocess as sp
from argparse import ArgumentParser
from pathlib import Path

from PIL import Image, ImageChops, ImageStat
from sync_lucide import compile_icons


SCENES = ("icons", "icons-2")


def render(app, folder, kind="release"):
    folder.mkdir(exist_ok=True, parents=True)
    for theme, scale in itertools.product(("light", "dark"), (1, 2)):
        parts = []
        for idx, scene in enumerate(SCENES):
            part = folder / f"{kind}-{theme}-{scale}-p{idx}.png"
            sp.run(
                [
                    app.resolve(),
                    "--scene",
                    scene,
                    "--theme",
                    theme,
                    "--scale",
                    str(scale),
                    "--snap",
                    part,
                ],
                check=True,
            )
            parts.append(part)
        images = [Image.open(p) for p in parts]
        try:
            width = images[0].width
            total_height = sum(im.height for im in images)
            stitched = Image.new(images[0].mode, (width, total_height))
            y = 0
            for im in images:
                if im.width != width:
                    raise ValueError(f"Mismatched icon sheet width {im.width} != {width}")
                stitched.paste(im, (0, y))
                y += im.height
            name = folder / f"{kind}-{theme}-{scale}.png"
            stitched.save(name)
        finally:
            for im in images:
                im.close()
            for part in parts:
                part.unlink(missing_ok=True)
        if (
            kind == "stock"
            and name.read_bytes()
            != (folder / f"release-{theme}-{scale}.png").read_bytes()
        ):
            raise ValueError(
                f"The optimized shader changed the icon sheet in {theme} at {scale}×"
            )


def verify(file, theme, scale, icons):
    with Image.open(file) as im:
        if im.size != (1120 * scale, ((len(icons) + 34) // 35) * 32 * scale):
            raise ValueError(f"Unexpected surface dimensions {im.size} for {file}")
        image = im.convert("RGB")
    paper = image.getpixel((0, 0))
    if (theme == "dark" and max(paper) > 35) or (theme == "light" and min(paper) < 240):
        raise ValueError(f"Unexpected clear color {paper} for {file}")
    masks = []
    for i, (_, name, _, _) in enumerate(icons):
        x, y, side = (i % 35) * 32 * scale, (i // 35) * 32 * scale, 32 * scale
        tile = image.crop((x, y, x + side, y + side))
        delta = ImageChops.difference(tile, Image.new("RGB", tile.size, paper))
        mask = delta.convert("L").point(lambda p: 255 if p > 30 else 0)
        bounds = mask.getbbox()
        if (
            not bounds
            or min(bounds) < scale
            or max(bounds) >= side
            or mask.histogram()[255] < 6 * scale * scale
        ):
            raise ValueError(f"Empty or clipped icon {name} in {file}: {bounds}")
        if not any(b > r + 40 for r, _, b in tile.get_flattened_data()):
            raise ValueError(f"Red/blue channel error in {name} in {file}")
        masks.append(mask)
    return image, masks


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--bin", type=Path)
    parser.add_argument("--stock", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--compare", type=Path, action="append", default=[])
    args = parser.parse_args()
    if args.bin:
        render(args.bin, args.out)
    if args.stock:
        render(args.stock, args.out, "stock")
    icons = compile_icons()
    reports = []
    for theme, scale in itertools.product(("light", "dark"), (1, 2)):
        file = f"release-{theme}-{scale}.png"
        base, reference = verify(args.out / file, theme, scale, icons)
        for folder in args.compare:
            other, candidate = verify(folder / file, theme, scale, icons)
            ratings = []
            for (symbol, _, _, _), a, b in zip(
                icons, reference, candidate, strict=True
            ):
                intersection = ImageChops.darker(a, b).histogram()[255]
                union = ImageChops.lighter(a, b).histogram()[255]
                ratings.append((intersection / union, symbol))
            difference = ImageChops.difference(base, other)
            reports.append(
                {
                    "other": folder.parent.name,
                    "theme": theme,
                    "scale": scale,
                    "count": len(icons),
                    "mean_iou": round(sum(x for x, _ in ratings) / len(icons), 5),
                    "min_iou": min(ratings),
                    "mean_channel_error": round(
                        sum(ImageStat.Stat(difference).mean) / 3, 5
                    ),
                    "max_channel_error": max(
                        max(pair) for pair in difference.getextrema()
                    ),
                }
            )
            print(reports[-1], flush=True)
            if min(ratings)[0] < 0.82:
                raise ValueError(f"Icon geometry mismatch: {min(ratings)}, {folder}")
            if reports[-1]["max_channel_error"] > 4:
                raise ValueError(f"Icon color or pixel channel mismatch in {folder}")
    (args.out / "report.json").write_text(json.dumps(reports, indent=2) + "\n")
    print(f"{len(icons)} glyphs × 2 appearances × 2 scales checked per backend")


if __name__ == "__main__":
    main()
