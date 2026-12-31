#!/usr/bin/env python3
"""Compile the pinned Lucide subset to Blood SVGs and device-independent canvas paths.

Coordinates use two safe ASCII digits in base 64 with an offset of four
viewBox units. Resolution is 1/128 Lucide unit, below one device pixel at
both 1x and 2x. Canvas primitives are absolute and independent of font APIs.
"""

import argparse
import math
import re
import xml.etree.ElementTree as ET
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets/lucide"
OUTPUT = ROOT / "packages/theme/icons.blood"
DIGEST = "fff53f2f743670f80f4fbe17ad856c0b2fc2d4cf1e19fed79ec79fd23c770833"
TOKEN = re.compile(r"[A-Za-z]|[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?")
ARITY = {"M": 2, "L": 2, "H": 1, "V": 1, "A": 7, "C": 6, "S": 4, "Q": 4, "T": 2, "Z": 0}


def arc(start, end, rx, ry, angle, large, sweep):
    """SVG endpoint-to-center conversion. Split ellipses into <=90 degree cubics."""
    if start == end:
        return
    if not rx or not ry:
        yield "L", (start, end)
        return
    rx, ry = abs(rx), abs(ry)
    phase = math.radians(angle)
    rotation = complex(math.cos(phase), math.sin(phase))
    d = (start - end) / (2 * rotation)
    fit = max(1.0, math.hypot(d.real / rx, d.imag / ry))
    rx, ry = rx * fit, ry * fit
    u = complex(d.real / rx, d.imag / ry)
    k = math.sqrt(max(0.0, 1 / (abs(u) ** 2) - 1))
    v = (1j if bool(large) == bool(sweep) else -1j) * u * k

    def transform(p):
        return rotation * complex(p.real * rx, p.imag * ry)

    center = (start + end) / 2 + transform(v)
    a, b = u - v, -u - v
    begin = math.atan2(a.imag, a.real)
    turn = math.atan2((b / a).imag, (b / a).real)
    if sweep and turn < 0:
        turn += math.tau
    if not sweep and turn > 0:
        turn -= math.tau
    count = max(1, math.ceil(abs(turn) / (math.pi / 2)))
    delta = turn / count
    factor = 4 / 3 * math.tan(delta / 4)
    for i in range(count):
        theta = begin + (i + 1) * delta
        z = complex(math.cos(theta), math.sin(theta))
        p = end if i + 1 == count else center + transform(z)
        yield (
            "C",
            (
                start,
                start + transform(1j * a * factor),
                p - transform(1j * z * factor),
                p,
            ),
        )
        start, a = p, z


def path_commands(data):
    if TOKEN.sub("", data).strip(" ,\t\r\n"):
        raise ValueError(f"Unsupported path syntax {data}")
    parts = TOKEN.findall(data)
    i = 0
    at = origin = 0j
    previous = previous_quad = None
    cmd = None
    while i < len(parts):
        if parts[i].isalpha():
            cmd = parts[i]
            i += 1
        if not cmd:
            raise ValueError(f"Missing command in {data}")
        verb = cmd.upper()
        n = ARITY[verb]
        if verb == "A":
            # SVG flags are single digits. Lucide packs flag pairs into the following coordinate.
            for j in (i + 3, i + 4):
                if len(parts[j]) > 1:
                    parts[j : j + 1] = [parts[j][0], parts[j][1:]]
        values = list(map(float, parts[i : i + n]))
        i += n
        base = at if cmd.islower() else 0j

        def point(offset, base=base, values=values):
            return base + complex(*values[offset : offset + 2])

        control = quad = None
        if verb == "Z":
            end = origin
            cmd = None
        elif verb == "H":
            end = complex(base.real + values[0], at.imag)
        elif verb == "V":
            end = complex(at.real, base.imag + values[0])
        else:
            end = point(n - 2)
        if verb == "M":
            origin = end
            cmd = "l" if cmd == "m" else "L"
        elif verb in "LHVZ":
            if at != end:
                yield "L", (at, end)
        elif verb == "A":
            if values[3] not in (0, 1) or values[4] not in (0, 1):
                raise ValueError(f"Invalid SVG arc flags {values}")
            yield from arc(at, end, *values[:5])
        elif verb in "CS":
            start_ctrl = (
                point(0)
                if verb == "C"
                else (at if previous is None else 2 * at - previous)
            )
            control = point(n - 4)
            yield "C", (at, start_ctrl, control, end)
        elif verb in ("Q", "T"):
            quad = point(0) if verb == "Q" else (
                at if previous_quad is None else 2 * at - previous_quad
            )
            yield "Q", (at, quad, end)
        at, previous, previous_quad = end, control, quad


def geometry(el):
    tag = el.tag.split("}")[-1]

    def num(key, default=0):
        return float(el.get(key, default))

    if tag == "path":
        yield from path_commands(el.get("d"))
    elif tag == "circle":
        # The six solid dots have radius 0.5 and stroke 2. Stroking already fills them.
        yield "O", (complex(num("cx"), num("cy")), num("r"))
    elif tag == "line":
        yield "L", (complex(num("x1"), num("y1")), complex(num("x2"), num("y2")))
    elif tag == "polyline":
        yield from path_commands("M" + el.get("points"))
    elif tag == "ellipse":
        x, y, rx, ry = map(num, ("cx", "cy", "rx", "ry"))
        yield from path_commands(
            f"M{x - rx},{y} a{rx},{ry} 0 1 1 {2 * rx},0 a{rx},{ry} 0 1 1 {-2 * rx},0"
        )
    elif tag == "rect":
        x, y, w, h = map(num, ("x", "y", "width", "height"))
        rx = min(w / 2, num("rx", num("ry")))
        ry = min(h / 2, num("ry", rx))
        yield from path_commands(
            f"M{x + rx},{y} h{w - rx * 2} a{rx},{ry} 0 0 1 {rx},{ry} "
            f"v{h - ry * 2} a{rx},{ry} 0 0 1 {-rx},{ry} h{2 * rx - w} a{rx},{ry} 0 0 1 {-rx},{-ry} "
            f"v{2 * ry - h} a{rx},{ry} 0 0 1 {rx},{-ry} Z"
        )
    else:
        raise ValueError(f"Unsupported geometry {tag}")


def encode(value):
    if isinstance(value, complex):
        return encode(value.real) + encode(value.imag)
    n = round((value + 4) * 128)
    if not 0 <= n < 4096:
        raise ValueError(f"Out-of-range coordinate {value}")
    # ASCII 48..111. Use raw Blood strings so backslashes remain literal.
    return chr(48 + n // 64) + chr(48 + n % 64)


def compile_icons():
    files = sorted(ASSETS.glob("*.svg"), key=lambda f: f.stem)
    digest = sha256(
        b"".join(
            p.stem.encode() + b"\0" + p.read_bytes().replace(b"\r\n", b"\n")
            for p in files
        )
    )
    if len(files) != 368 or digest.hexdigest() != DIGEST:
        raise ValueError("Lucide input differs from the pinned 368 SVG files")
    icons = []
    for path in files:
        svg = path.read_text(encoding="utf-8")
        if not any(
            mark in svg
            for mark in (
                "@license lucide-static v1.31.0 - ISC",
                "@license lucide-react v1.94.0 - ISC",
            )
        ):
            raise ValueError(path)
        root = ET.fromstring(svg)
        if root.get("viewBox") != "0 0 24 24" or root.get("stroke-width") != "2":
            raise ValueError(path)
        body = re.sub(r">\s+<", "><", svg[svg.index("<svg") :].strip())
        body = re.sub(r"\s+", " ", body)
        commands = [
            op + "".join(encode(p) for p in args)
            for el in root
            for op, args in geometry(el)
        ]
        if not commands or len(commands) > 256:
            raise ValueError(path)
        sym = "".join(word.capitalize() for word in path.stem.split("-"))
        icons.append((sym, path.stem, body, "".join(commands)))
    return icons


def generate():
    icons = compile_icons()
    lines = [
        "// Generated from assets/lucide by scripts/sync_lucide.py. ISC and MIT notices in NOTICE.",
        "namespace poraui.theme",
        "",
        "/// Version of the vendored Lucide SVG originals.",
        'pub const LUCIDE_VERSION: str = "1.31.0+1.94.0"',
        "",
        "/// Number of entries in the embedded table.",
        f"pub const ICON_COUNT: u64 = {len(icons)}",
        "",
        "/// Portable, case-sensitive Lucide symbols in alphabetical order.",
        "@derive(Copy, Eq, Hash, Show)",
        "pub enum IconName {",
    ]
    for sym, name, _, _ in icons:
        lines.extend([f"    /// Lucide {name}.", "    " + sym])
    lines.extend(
        [
            "}",
            "",
            "/// Resolve an index in the alphabetic catalogue.",
            "pub fn IconName.at(index: u64) -> Option<IconName> {",
            "    match index {",
        ]
    )
    lines.extend(f"        {i} => .Some(.{sym})" for i, (sym, *_) in enumerate(icons))
    lines.extend(
        [
            "        _ => .None",
            "    }",
            "}",
            "",
            "/// Look up an exact Lucide file stem.",
            "pub fn IconName.parse(name: str) -> Option<IconName> {",
            "    match name {",
        ]
    )
    lines.extend(f'        "{name}" => .Some(.{sym})' for sym, name, _, _ in icons)
    lines.extend(
        [
            "        _ => .None",
            "    }",
            "}",
            "",
            "/// Return the original Lucide file stem.",
            "pub fn IconName.name(icon: IconName) -> str {",
            "    match icon {",
        ]
    )
    lines.extend(f'        .{sym} => "{name}"' for sym, name, _, _ in icons)
    lines.extend(
        [
            "    }",
            "}",
            "",
            "/// Return the Blood enum variant spelling for use in source code.",
            "pub fn IconName.symbol(icon: IconName) -> str {",
            "    match icon {",
        ]
    )
    lines.extend(f'        .{sym} => "{sym}"' for sym, *_ in icons)
    lines.extend(
        [
            "    }",
            "}",
            "",
            "/// Index of this symbol in the pinned alphabetical catalog.",
            "pub fn IconName.index(icon: IconName) -> u64 {",
            "    match icon {",
        ]
    )
    lines.extend(f"        .{sym} => {i}" for i, (sym, *_) in enumerate(icons))
    lines.extend(
        [
            "    }",
            "}",
            "",
            "/// Complete SVG, for export or a pkg/svg raster pass.",
            "pub fn IconName.svg(icon: IconName) -> str {",
            "    match icon {",
        ]
    )
    lines.extend(f'        .{sym} => r#"{svg}"#' for sym, _, svg, _ in icons)
    lines.extend(
        [
            "    }",
            "}",
            "",
            "/// Borrow the compiled path stream for the duration of a canvas emission.",
            "pub fn IconName.with_path(icon: IconName, emit: (str) -> ()) {",
            "    match icon {",
        ]
    )
    lines.extend(
        f'        .{sym} => emit(r#"{stream}"#)' for sym, _, _, stream in icons
    )
    return "\n".join(lines + ["    }", "}", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    if parser.parse_args().check:
        if OUTPUT.read_text(encoding="utf-8") != generate():
            raise SystemExit("Icon table drift. Run scripts/sync_lucide.py")
    else:
        OUTPUT.write_text(generate(), encoding="utf-8")
    print("Lucide 1.31.0 + 1.94.0 · 368 original SVGs and vector streams verified")
