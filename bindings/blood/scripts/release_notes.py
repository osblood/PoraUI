#!/usr/bin/env python3
"""Generate and validate delta-only, agent-readable release notes for PoraUI."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RELEASES_DIR = ROOT / "docs/releases"
OUTPUT_PATH = ROOT / "docs/release.md"
REPO_URL = "https://github.com/Porabuild/PoraUI"
# The last tag without the bindings/ layout. Later docs pinned a commit until the next tag.
LAST_FLAT_TAG = "v0.2.0"

SEMVER_TAG = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
API_SECTION_HEADER = "\n## API by qualified name\n"
API_ENTRY_RE = re.compile(r"(?ms)^### ([^\n]+)\n\n(?:.*?)\n\n```text\n(.*?)\n```")
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
HERO_SYMBOL_RE = re.compile(r"\b(?:poraui|hero)(?:\.[a-zA-Z_]\w*)+\b")
TODO_RE = re.compile(r"\bTODO\b", re.IGNORECASE)
FENCED_CODE_RE = re.compile(r"(?ms)^```.*?^```")
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")

PACKAGE_NAMESPACES = frozenset(
    {
        "poraui",
        "poraui.core",
        "poraui.core_ffi",
        "poraui.theme",
        "poraui.scene",
        "poraui.capture",
        "poraui.terminal",
        "poraui.bridge",
        "poraui.studio_demo",
    }
)


def _normalize_legacy_ns(text: str) -> str:
    """Map pre-rename historical `hero.*` API prefixes in git tags v0.1.0-v0.2.0 to `poraui.*`."""
    return re.sub(r"\bhero_icon\b|\bhero_icon_rotated\b", lambda m: "pora" + m.group(0)[4:], re.sub(r"\bhero\.", "poraui.", text))


def _normalize_legacy_pkg(name: str) -> str:
    if name == "hero":
        return "poraui"
    if name.startswith("hero."):
        return "poraui." + name[5:]
    return name

# Legacy boilerplate repeated verbatim across v0.1.0-v0.1.5 releases.
BANNED_BOILERPLATE = (
    "verify downloaded assets against",
    "the binaries are unsigned developer tools",
    "the website and browser gallery open in blood red",
    "desktop apps retain the poraui blue by default",
    "the published timing study uses offscreen replays",
    "the primary windows results now come from",
    "replay timings measure frame budget headroom",
    "this release includes ",
    "known upstream blood ",
)

SECTION_META = (
    ("breaking", "Breaking Changes"),
    ("new", "New"),
    ("changed", "Changed"),
    ("fixed", "Fixed"),
)


def current_version() -> str:
    sys.path.insert(0, str(ROOT / "scripts"))
    from docs import VERSION

    return VERSION


def parse_semver(version_or_tag: str) -> tuple[int, int, int]:
    raw = version_or_tag.removeprefix("v")
    match = SEMVER_TAG.match("v" + raw)
    if not match:
        raise ValueError(f"Expected semantic version X.Y.Z, got {version_or_tag!r}")
    return int(match[1]), int(match[2]), int(match[3])


def git_output(*args: str, check: bool = True) -> str | None:
    proc = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        capture_output=True,
    )
    if proc.returncode != 0:
        if check:
            raise RuntimeError(
                f"git {' '.join(args)} failed: {proc.stderr.strip() or proc.stdout.strip()}"
            )
        return None
    return proc.stdout.replace("\r\n", "\n")


def git_semver_tags() -> list[tuple[tuple[int, int, int], str]]:
    raw = git_output("tag", "-l") or ""
    tags = []
    for line in raw.splitlines():
        tag = line.strip()
        if SEMVER_TAG.match(tag):
            tags.append((parse_semver(tag), tag))
    tags.sort()
    return tags


def resolve_prev_tag(version: str, explicit_prev: str | None = None) -> str | None:
    if explicit_prev is not None:
        if explicit_prev == "":
            return None
        if not SEMVER_TAG.match(explicit_prev):
            raise ValueError(f"Previous tag must look like vX.Y.Z, got {explicit_prev!r}")
        if git_output("rev-parse", "--verify", f"{explicit_prev}^{{commit}}", check=False) is None:
            raise RuntimeError(
                f"Previous tag {explicit_prev} is not present in this Git clone. "
                "Fetch tags (`git fetch --tags` or `fetch-depth: 0` in CI)."
            )
        return explicit_prev
    target = parse_semver(version)
    older = [tag for ver, tag in git_semver_tags() if ver < target]
    return older[-1] if older else None


def read_repo_file(ref: str | None, rel_path: str) -> str | None:
    if ref is None:
        path = ROOT / rel_path
        if not path.is_file():
            return None
        return path.read_text(encoding="utf-8").replace("\r\n", "\n")
    monorepo = git_output("show", f"{ref}:bindings/blood/{rel_path}", check=False)
    if monorepo is not None:
        return monorepo
    return git_output("show", f"{ref}:{rel_path}", check=False)


def list_published_manifest_paths(ref: str | None) -> list[str]:
    if ref is None:
        paths = []
        for base in ("packages", "adapters"):
            folder = ROOT / base
            if folder.is_dir():
                for path in folder.glob("*/package.blood"):
                    paths.append(path.relative_to(ROOT).as_posix())
        return sorted(paths)
    raw = (
        git_output(
            "ls-tree",
            "-r",
            "--name-only",
            ref,
            "bindings/blood/packages",
            "bindings/blood/adapters",
            check=False,
        )
        or ""
    )
    paths = [
        line.strip().removeprefix("bindings/blood/")
        for line in raw.splitlines()
        if re.match(r"^bindings/blood/(?:packages|adapters)/[^/]+/package\.blood$", line.strip())
    ]
    if paths:
        return sorted(paths)
    raw = git_output("ls-tree", "-r", "--name-only", ref, "packages", "adapters", check=False) or ""
    paths = [
        line.strip()
        for line in raw.splitlines()
        if re.match(r"^(?:packages|adapters)/[^/]+/package\.blood$", line.strip())
    ]
    return sorted(paths)


def normalize_ws(text: str) -> str:
    collapsed = " ".join(text.split())
    collapsed = re.sub(r"\(\s+", "(", collapsed)
    collapsed = re.sub(r",\s*\)", ")", collapsed)
    collapsed = re.sub(r"\s+\)", ")", collapsed)
    collapsed = re.sub(r"\s+,", ",", collapsed)
    collapsed = re.sub(r"\{\s+", "{ ", collapsed)
    collapsed = re.sub(r"\s+\}", " }", collapsed)
    return collapsed.strip()


def strip_line_comments(text: str) -> str:
    """Strip // (and ///) comments outside string literals while preserving line breaks."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_str = False
    escaped = False
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def split_top_level(text: str, seps: str | tuple[str, ...]) -> list[str]:
    sep_set = {seps} if isinstance(seps, str) else set(seps)
    parts: list[str] = []
    buf: list[str] = []
    depth_paren = 0
    depth_angle = 0
    depth_brace = 0
    depth_bracket = 0
    in_str = False
    escaped = False
    prev_ch = ""
    for ch in text:
        if in_str:
            buf.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
            prev_ch = ch
            continue
        if ch == '"':
            in_str = True
            buf.append(ch)
            prev_ch = ch
            continue
        if ch == "(":
            depth_paren += 1
        elif ch == ")":
            depth_paren = max(0, depth_paren - 1)
        elif ch == "<":
            depth_angle += 1
        elif ch == ">" and prev_ch not in ("-", "="):
            depth_angle = max(0, depth_angle - 1)
        elif ch == "{":
            depth_brace += 1
        elif ch == "}":
            depth_brace = max(0, depth_brace - 1)
        elif ch == "[":
            depth_bracket += 1
        elif ch == "]":
            depth_bracket = max(0, depth_bracket - 1)
        elif (
            ch in sep_set
            and depth_paren == 0
            and depth_angle == 0
            and depth_brace == 0
            and depth_bracket == 0
        ):
            parts.append("".join(buf))
            buf = []
            prev_ch = ch
            continue
        buf.append(ch)
        prev_ch = ch
    parts.append("".join(buf))
    return parts


def parse_field_spec(raw: str) -> tuple[str, dict[str, str | None]] | None:
    line = raw.strip().rstrip(",")
    if not line:
        return None
    while line.startswith("@"):
        depth = 0
        end = 0
        for i, ch in enumerate(line):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
            elif ch.isspace() and depth == 0:
                end = i
                break
        if end == 0:
            break
        line = line[end:].lstrip()
    if line.startswith("pub "):
        line = line[4:].lstrip()
    colon_parts = split_top_level(line, ":")
    if len(colon_parts) < 2:
        return None
    name = colon_parts[0].strip()
    rest = ":".join(colon_parts[1:]).strip()
    eq_parts = split_top_level(rest, "=")
    type_str = normalize_ws(eq_parts[0])
    default_str = normalize_ws("=".join(eq_parts[1:])) if len(eq_parts) > 1 else None
    return name, {"type": type_str, "default": default_str}


def extract_brace_body(decl: str) -> str:
    start = decl.find("{")
    end = decl.rfind("}")
    if start < 0 or end <= start:
        return ""
    return decl[start + 1 : end]


def extract_decl_header(decl: str) -> str:
    cleaned = strip_line_comments(decl)
    brace = cleaned.find("{")
    header = cleaned[:brace] if brace >= 0 else cleaned
    return normalize_ws(header)


def parse_field_list(body: str) -> dict[str, dict[str, str | None]]:
    fields: dict[str, dict[str, str | None]] = {}
    for chunk in split_top_level(body, (",", "\n")):
        parsed = parse_field_spec(chunk)
        if parsed:
            name, info = parsed
            fields[name] = info
    return fields


def parse_struct_fields(decl: str) -> dict[str, dict[str, str | None]]:
    return parse_field_list(extract_brace_body(strip_line_comments(decl)))


def parse_enum_variants(decl: str) -> dict[str, dict]:
    body = extract_brace_body(strip_line_comments(decl))
    variants: dict[str, dict] = {}
    tokens: list[str] = []
    buf: list[str] = []
    depth_brace = 0
    depth_paren = 0
    in_str = False
    escaped = False
    for ch in body:
        if in_str:
            buf.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
            buf.append(ch)
            continue
        if ch == "{":
            depth_brace += 1
            buf.append(ch)
        elif ch == "}":
            depth_brace = max(0, depth_brace - 1)
            buf.append(ch)
            if depth_brace == 0 and depth_paren == 0:
                tokens.append("".join(buf).strip())
                buf = []
        elif ch == "(":
            depth_paren += 1
            buf.append(ch)
        elif ch == ")":
            depth_paren = max(0, depth_paren - 1)
            buf.append(ch)
            if depth_brace == 0 and depth_paren == 0:
                tokens.append("".join(buf).strip())
                buf = []
        elif ch in (",\n") and depth_brace == 0 and depth_paren == 0:
            item = "".join(buf).strip()
            if item:
                tokens.append(item)
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        tokens.append(tail)

    for token in tokens:
        if not token:
            continue
        if "{" in token:
            vname, rest = token.split("{", 1)
            vname = vname.strip()
            inner = rest.rsplit("}", 1)[0]
            variants[vname] = {"kind": "struct", "fields": parse_field_list(inner)}
        elif "(" in token:
            vname, rest = token.split("(", 1)
            vname = vname.strip()
            inner = normalize_ws(rest.rsplit(")", 1)[0])
            variants[vname] = {"kind": "tuple", "payload": inner}
        else:
            variants[token.strip()] = {"kind": "unit"}
    return variants


def parse_llms_api(text: str | None) -> dict[str, dict]:
    if not text:
        return {}
    normalized = text.replace("\r\n", "\n")
    idx = normalized.find(API_SECTION_HEADER)
    if idx < 0:
        return {}
    section = normalized[idx:]
    entries: dict[str, dict] = {}
    for match in API_ENTRY_RE.finditer(section):
        name = _normalize_legacy_ns(match.group(1).strip())
        decl = _normalize_legacy_ns(match.group(2).strip())
        first = decl.splitlines()[0].strip()
        kind_match = re.match(r"^pub (fn|struct|enum|const)\b", first)
        kind = kind_match.group(1) if kind_match else "unknown"
        entries[name] = {"kind": kind, "decl": decl}
    return entries


def _diff_fields(
    symbol: str,
    old_fields: dict[str, dict[str, str | None]],
    new_fields: dict[str, dict[str, str | None]],
    breaking: list[dict[str, str]],
    changed: list[dict[str, str]],
    removed_symbols: list[str],
    prefix: str = "",
) -> None:
    for fname in sorted(set(old_fields) - set(new_fields)):
        if not prefix:
            removed_symbols.append(f"{symbol}.{fname}")
        breaking.append({"symbol": symbol, "reason": f"{prefix}removed field `{fname}`"})
    for fname in sorted(set(new_fields) - set(old_fields)):
        finfo = new_fields[fname]
        if finfo["default"] is None:
            breaking.append(
                {
                    "symbol": symbol,
                    "reason": f"{prefix}added required field `{fname}: {finfo['type']}` (no default)",
                }
            )
        else:
            changed.append(
                {
                    "symbol": symbol,
                    "reason": f"{prefix}added optional field `{fname}: {finfo['type']} = {finfo['default']}`",
                }
            )
    for fname in sorted(set(old_fields) & set(new_fields)):
        of, nf = old_fields[fname], new_fields[fname]
        if of["type"] != nf["type"]:
            old_desc = (
                f"{of['type']} = {of['default']}"
                if of["default"] is not None
                else of["type"]
            )
            new_desc = (
                f"{nf['type']} = {nf['default']}"
                if nf["default"] is not None
                else nf["type"]
            )
            breaking.append(
                {
                    "symbol": symbol,
                    "reason": f"{prefix}field `{fname}` type changed `{old_desc}` → `{new_desc}`",
                }
            )
        elif of["default"] != nf["default"]:
            if of["default"] is not None and nf["default"] is None:
                breaking.append(
                    {
                        "symbol": symbol,
                        "reason": f"{prefix}removed default value on field `{fname}: {nf['type']}` (was `{of['default']}`)",
                    }
                )
            elif of["default"] is None and nf["default"] is not None:
                changed.append(
                    {
                        "symbol": symbol,
                        "reason": f"{prefix}added default on field `{fname}`: `{nf['default']}`",
                    }
                )
            else:
                changed.append(
                    {
                        "symbol": symbol,
                        "reason": f"{prefix}default `{fname}` changed `{of['default']}` → `{nf['default']}`",
                    }
                )


def _strip_sig_namespace(symbol: str, sig: str) -> str:
    """Normalize Blood 0.0.28's qualified `pub fn <ns>.<name>` signatures to match pre-0.0.28 baselines."""
    ns = symbol_namespace(symbol)
    if ns not in PACKAGE_NAMESPACES:
        return sig
    for kw in ("pub fn ", "pub const "):
        prefix = f"{kw}{ns}."
        if sig.startswith(prefix):
            return kw + sig[len(prefix) :]
    return sig


def diff_api(prev_api: dict[str, dict], cur_api: dict[str, dict]) -> dict:
    breaking: list[dict[str, str]] = []
    added: list[dict[str, str]] = []
    changed: list[dict[str, str]] = []
    removed_symbols: list[str] = []

    for name in sorted(set(prev_api) - set(cur_api)):
        removed_symbols.append(name)
        breaking.append(
            {
                "symbol": name,
                "reason": f"removed public `{prev_api[name]['kind']}`",
            }
        )

    for name in sorted(set(cur_api) - set(prev_api)):
        item = cur_api[name]
        sig = (
            normalize_ws(strip_line_comments(item["decl"]))
            if item["kind"] in ("fn", "const")
            else extract_decl_header(item["decl"])
        )
        added.append({"symbol": name, "kind": item["kind"], "signature": sig})

    for name in sorted(set(prev_api) & set(cur_api)):
        old = prev_api[name]
        new = cur_api[name]
        if old["kind"] != new["kind"]:
            breaking.append(
                {
                    "symbol": name,
                    "reason": f"declaration kind changed `{old['kind']}` → `{new['kind']}`",
                }
            )
            continue
        kind = new["kind"]
        if kind in ("fn", "const"):
            old_sig = normalize_ws(strip_line_comments(old["decl"]))
            new_sig = normalize_ws(strip_line_comments(new["decl"]))
            if _strip_sig_namespace(name, old_sig) != _strip_sig_namespace(name, new_sig):
                breaking.append(
                    {
                        "symbol": name,
                        "reason": f"signature changed `{old_sig}` → `{new_sig}`",
                    }
                )
        elif kind == "struct":
            old_header = extract_decl_header(old["decl"])
            new_header = extract_decl_header(new["decl"])
            if old_header != new_header:
                breaking.append(
                    {
                        "symbol": name,
                        "reason": f"declaration header changed `{old_header}` → `{new_header}`",
                    }
                )
            _diff_fields(
                name,
                parse_struct_fields(old["decl"]),
                parse_struct_fields(new["decl"]),
                breaking,
                changed,
                removed_symbols,
            )
        elif kind == "enum":
            old_header = extract_decl_header(old["decl"])
            new_header = extract_decl_header(new["decl"])
            if old_header != new_header:
                breaking.append(
                    {
                        "symbol": name,
                        "reason": f"declaration header changed `{old_header}` → `{new_header}`",
                    }
                )
            old_vars = parse_enum_variants(old["decl"])
            new_vars = parse_enum_variants(new["decl"])
            for vname in sorted(set(old_vars) - set(new_vars)):
                removed_symbols.append(f"{name}.{vname}")
                breaking.append(
                    {"symbol": name, "reason": f"removed variant `{vname}`"}
                )
            for vname in sorted(set(new_vars) - set(old_vars)):
                breaking.append(
                    {
                        "symbol": name,
                        "reason": f"added variant `{vname}` (update exhaustive `match` arms)",
                    }
                )
            for vname in sorted(set(old_vars) & set(new_vars)):
                ov, nv = old_vars[vname], new_vars[vname]
                if ov["kind"] != nv["kind"]:
                    breaking.append(
                        {
                            "symbol": name,
                            "reason": f"variant `{vname}` payload kind changed `{ov['kind']}` → `{nv['kind']}`",
                        }
                    )
                elif nv["kind"] == "tuple":
                    if ov["payload"] != nv["payload"]:
                        breaking.append(
                            {
                                "symbol": name,
                                "reason": f"variant `{vname}` payload changed `({ov['payload']})` → `({nv['payload']})`",
                            }
                        )
                elif nv["kind"] == "struct":
                    _diff_fields(
                        name,
                        ov["fields"],
                        nv["fields"],
                        breaking,
                        changed,
                        removed_symbols,
                        prefix=f"variant `{vname}` ",
                    )

    return {
        "breaking": breaking,
        "added": added,
        "changed": changed,
        "removed_symbols": removed_symbols,
    }


def extract_balanced_block(text: str, start: int, open_ch: str, close_ch: str) -> tuple[str, int] | None:
    """Return (full_slice, end_index_exclusive) for balanced delimiters starting at text[start]."""
    if start >= len(text) or text[start] != open_ch:
        return None
    depth = 0
    in_str = False
    escaped = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
            continue
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return text[start : i + 1], i + 1
    return None


def extract_named_blocks(text: str, keyword: str) -> list[str]:
    blocks: list[str] = []
    pos = 0
    pattern = re.compile(rf"\b{re.escape(keyword)}\s*\{{")
    while True:
        match = pattern.search(text, pos)
        if not match:
            break
        brace_idx = match.end() - 1
        extracted = extract_balanced_block(text, brace_idx, "{", "}")
        if not extracted:
            break
        block_text, end_idx = extracted
        blocks.append(normalize_ws(f"{keyword} {block_text}"))
        pos = end_idx
    return sorted(blocks)


def parse_workspace(text: str | None) -> dict:
    if not text:
        return {"toolchain": "", "grants": []}
    cleaned = strip_line_comments(text)
    tc_match = re.search(r'toolchain:\s*"([^"]+)"', cleaned)
    toolchain = tc_match.group(1) if tc_match else ""
    grants = extract_named_blocks(cleaned, "Grant")
    return {"toolchain": toolchain, "grants": grants}


def parse_package_manifest(text: str) -> dict:
    cleaned = strip_line_comments(text)
    body = extract_brace_body(cleaned)
    name = ""
    caps: list[str] = []
    deps: list[str] = []
    for entry in split_top_level(body, (",", "\n")):
        item = entry.strip()
        if not item:
            continue
        parts = split_top_level(item, ":")
        if len(parts) < 2:
            continue
        key = parts[0].strip()
        val = ":".join(parts[1:]).strip()
        if key == "name":
            m = re.match(r'^"([^"]*)"', val)
            if m:
                name = _normalize_legacy_pkg(m.group(1))
        elif key == "caps":
            extracted = extract_balanced_block(val, 0, "[", "]")
            if extracted:
                inner = extracted[0][1:-1]
                caps = sorted(c.strip() for c in inner.split(",") if c.strip())
        elif key == "deps":
            extracted = extract_balanced_block(val, 0, "[", "]")
            if extracted:
                deps = [
                    re.sub(
                        r'name:\s*"hero(\.[^"]*)?"',
                        lambda m: f'name: "poraui{m.group(1) or ""}"',
                        d,
                    )
                    for d in extract_named_blocks(extracted[0], "Dep")
                ]
    return {"name": name, "caps": caps, "deps": deps}


def _load_package_manifests(ref: str | None) -> dict[str, dict]:
    pkgs: dict[str, dict] = {}
    for path in list_published_manifest_paths(ref):
        content = read_repo_file(ref, path)
        if content:
            info = parse_package_manifest(content)
            info["path"] = path
            pkgs[info["name"] or path] = info
    return pkgs


def diff_manifests(prev_ref: str | None, cur_ref: str | None) -> dict:
    prev_ws = parse_workspace(read_repo_file(prev_ref, "workspace.blood") if prev_ref else None)
    cur_ws = parse_workspace(read_repo_file(cur_ref, "workspace.blood"))

    prev_pkgs = _load_package_manifests(prev_ref) if prev_ref else {}
    cur_pkgs = _load_package_manifests(cur_ref)

    packages_added = sorted(set(cur_pkgs) - set(prev_pkgs)) if prev_ref else []
    packages_removed = sorted(set(prev_pkgs) - set(cur_pkgs)) if prev_ref else []
    packages_changed: list[dict] = []
    if prev_ref:
        for pkg in sorted(set(prev_pkgs) & set(cur_pkgs)):
            old, new = prev_pkgs[pkg], cur_pkgs[pkg]
            reasons = []
            if old["caps"] != new["caps"]:
                reasons.append(f"caps `{old['caps']}` → `{new['caps']}`")
            if old["deps"] != new["deps"]:
                added_deps = sorted(set(new["deps"]) - set(old["deps"]))
                removed_deps = sorted(set(old["deps"]) - set(new["deps"]))
                if added_deps:
                    reasons.append("added deps: " + ", ".join(f"`{d}`" for d in added_deps))
                if removed_deps:
                    reasons.append("removed deps: " + ", ".join(f"`{d}`" for d in removed_deps))
            if reasons:
                packages_changed.append(
                    {"package": pkg, "path": new["path"], "reasons": reasons}
                )

    grants_added = (
        sorted(set(cur_ws["grants"]) - set(prev_ws["grants"])) if prev_ref else []
    )
    grants_removed = (
        sorted(set(prev_ws["grants"]) - set(cur_ws["grants"])) if prev_ref else []
    )
    toolchain_changed = bool(
        prev_ref and prev_ws["toolchain"] and prev_ws["toolchain"] != cur_ws["toolchain"]
    )

    return {
        "toolchain_before": prev_ws["toolchain"] if prev_ref else cur_ws["toolchain"],
        "toolchain_after": cur_ws["toolchain"],
        "toolchain_changed": toolchain_changed,
        "grants_added": grants_added,
        "grants_removed": grants_removed,
        "packages_added": packages_added,
        "packages_removed": packages_removed,
        "packages_changed": packages_changed,
        "has_breaking_changes": bool(
            toolchain_changed
            or packages_removed
            or packages_changed
            or grants_added
            or grants_removed
        ),
    }


def symbol_namespace(symbol: str) -> str:
    parts = symbol.split(".")
    if len(parts) > 2:
        two = ".".join(parts[:2])
        if two in PACKAGE_NAMESPACES:
            return two
    return parts[0]


def format_scope(scope: str) -> str:
    s = scope.strip()
    if s.startswith("`") and s.endswith("`"):
        return s
    if re.match(r"^(?:(?:poraui|hero)(?:\.\w+)*|[\w./-]+\.(?:blood|js|mjs|py|json|wgsl|hlsl|rs|c|h))$", s):
        return f"`{s}`"
    return s


def render_item(item: dict, *, is_breaking: bool = False) -> str:
    scope = format_scope(item["scope"])
    text = item["text"].strip()
    if is_breaking:
        migration = item["migration"].strip()
        return f"- **{scope}:** {text} **Migration:** {migration}"
    return f"- **{scope}:** {text}"


def render_api_diff(api_diff: dict, prev_tag: str | None, tag: str) -> list[str]:
    header = (
        f"## Public API Diff (`{prev_tag}` → `{tag}`)"
        if prev_tag
        else f"## Public API Surface (`{tag}`)"
    )
    lines = [header, ""]
    breaking = api_diff["breaking"]
    added = api_diff["added"]
    changed = api_diff["changed"]
    if not breaking and not added and not changed:
        lines.append("No public API signature, struct, enum, or constant changes.")
        return lines

    if prev_tag is None and not breaking and not changed:
        counts: dict[str, int] = {}
        for entry in added:
            ns = symbol_namespace(entry["symbol"])
            counts[ns] = counts.get(ns, 0) + 1
        lines.append(
            f"Initial public API export: `{len(added)}` symbols across "
            + ", ".join(f"`{ns}` ({counts[ns]})" for ns in sorted(counts))
            + "."
        )
        return lines

    if breaking:
        lines.append(f"### Breaking ({len(breaking)})")
        lines.append("")
        for entry in breaking:
            lines.append(f"- `{entry['symbol']}`: {entry['reason']}")
        lines.append("")

    if added:
        lines.append(f"### Added ({len(added)})")
        lines.append("")
        if len(added) <= 15:
            for entry in added:
                lines.append(f"- `{entry['symbol']}` — `{entry['signature']}`")
        else:
            groups: dict[str, list[str]] = {}
            for entry in added:
                ns = symbol_namespace(entry["symbol"])
                groups.setdefault(ns, []).append(f"`{entry['symbol']}`")
            for ns in sorted(groups):
                lines.append(f"- **{ns} ({len(groups[ns])}):** " + ", ".join(groups[ns]))
        lines.append("")

    if changed:
        lines.append(f"### Changed (Non-Breaking) ({len(changed)})")
        lines.append("")
        for entry in changed:
            lines.append(f"- `{entry['symbol']}`: {entry['reason']}")
        lines.append("")

    while lines and lines[-1] == "":
        lines.pop()
    return lines


def render_release_notes(
    entry: dict, prev_tag: str | None, manifest_diff: dict, api_diff: dict
) -> str:
    version = entry["version"]
    tag = "v" + version
    lines = [f"# PoraUI {tag}", ""]
    notice = entry.get("notice")
    if isinstance(notice, str) and notice.strip():
        lines.extend([f"> {notice.strip()}", ""])
    lines.extend([entry["summary"].strip(), "", "## Upgrade Summary", ""])

    if prev_tag:
        lines.append(
            f"- **Version:** `{prev_tag}` → `{tag}` ([compare]({REPO_URL}/compare/{prev_tag}...{tag}))"
        )
    else:
        lines.append(f"- **Version:** `{tag}`")

    tc_after = manifest_diff["toolchain_after"]
    if prev_tag is None:
        lines.append(f"- **Blood toolchain:** `{tc_after}`")
    elif manifest_diff["toolchain_changed"]:
        lines.append(
            f"- **Blood toolchain:** `{manifest_diff['toolchain_before']}` → `{tc_after}` "
            "(update `workspace.blood` toolchain)"
        )
    else:
        lines.append(f"- **Blood toolchain:** `{tc_after}` (unchanged)")

    manifest_notes = []
    if prev_tag == LAST_FLAT_TAG:
        manifest_notes.append(
            f'Pin all `poraui*` Git dependencies to `tag: "{tag}"` with `bindings/blood/…` paths, '
            f"replacing a commit `rev` or `{prev_tag}`."
        )
    elif prev_tag:
        manifest_notes.append(
            f'Update `tag: "{prev_tag}"` → `tag: "{tag}"` for all `poraui*` Git dependencies.'
        )
    else:
        manifest_notes.append(f'Pin all `poraui*` Git dependencies to `tag: "{tag}"`.')

    pkg_deltas = []
    if manifest_diff["packages_added"]:
        pkg_deltas.append(
            "added packages: " + ", ".join(f"`{p}`" for p in manifest_diff["packages_added"])
        )
    if manifest_diff["packages_removed"]:
        pkg_deltas.append(
            "removed packages: "
            + ", ".join(f"`{p}`" for p in manifest_diff["packages_removed"])
        )
    for item in manifest_diff["packages_changed"]:
        pkg_deltas.append(f"`{item['package']}` (" + "; ".join(item["reasons"]) + ")")
    if manifest_diff["grants_added"]:
        pkg_deltas.append(
            "added grants: " + ", ".join(f"`{g}`" for g in manifest_diff["grants_added"])
        )
    if manifest_diff["grants_removed"]:
        pkg_deltas.append(
            "removed grants: "
            + ", ".join(f"`{g}`" for g in manifest_diff["grants_removed"])
        )
    if pkg_deltas:
        manifest_notes.append("Manifest changes: " + "; ".join(pkg_deltas) + ".")
    elif prev_tag is not None:
        manifest_notes.append("Package capabilities, FFI flags, and grants are unchanged.")
    lines.append("- **Package manifests (`package.blood`):** " + " ".join(manifest_notes))

    lines.append(
        f"- **Public API delta:** `{len(api_diff['breaking'])}` breaking, "
        f"`{len(api_diff['added'])}` added, `{len(api_diff['changed'])}` non-breaking changes."
    )

    lines.extend(["", "## Breaking Changes", ""])
    if entry["breaking"]:
        for item in entry["breaking"]:
            lines.append(render_item(item, is_breaking=True))
    else:
        lines.append("None.")

    for key, title in SECTION_META[1:]:
        items = entry[key]
        if not items:
            continue
        lines.extend(["", f"## {title}", ""])
        for item in items:
            lines.append(render_item(item))

    lines.append("")
    lines.extend(render_api_diff(api_diff, prev_tag, tag))
    return "\n".join(lines) + "\n"


def is_valid_hero_symbol(token: str, api: dict[str, dict], extra_allowed: set[str]) -> bool:
    if token in api or token in PACKAGE_NAMESPACES or token in extra_allowed:
        return True
    if "." not in token:
        return False
    parent, member = token.rsplit(".", 1)
    if parent not in api:
        return False
    entry = api[parent]
    if entry["kind"] == "enum":
        return member in parse_enum_variants(entry["decl"])
    if entry["kind"] == "struct":
        return member in parse_struct_fields(entry["decl"])
    return False


def extract_previous_bullet_texts(prev_tag: str | None) -> set[str]:
    if not prev_tag:
        return set()
    seen: set[str] = set()
    prev_json_raw = read_repo_file(prev_tag, f"docs/releases/{prev_tag}.json")
    if prev_json_raw:
        try:
            prev_data = json.loads(prev_json_raw)
            for key, _ in SECTION_META:
                for item in prev_data.get(key, []):
                    if isinstance(item, dict) and item.get("text"):
                        seen.add(normalize_ws(item["text"]).lower())
        except json.JSONDecodeError:
            pass
    prev_md = read_repo_file(prev_tag, "docs/release.md")
    if prev_md:
        for line in prev_md.splitlines():
            stripped = line.strip()
            if stripped.startswith("- "):
                body = stripped[2:].strip()
                seen.add(normalize_ws(body).lower())
                if ":** " in body:
                    seen.add(normalize_ws(body.split(":** ", 1)[1]).lower())
    return seen


def validate_rendered_markdown(rendered: str) -> list[str]:
    errors: list[str] = []
    lower_rendered = rendered.lower()
    for phrase in BANNED_BOILERPLATE:
        if phrase in lower_rendered:
            errors.append(
                f"Release notes contain disallowed boilerplate phrase {phrase!r}"
            )
    stripped = INLINE_CODE_RE.sub("code", FENCED_CODE_RE.sub("", rendered))
    for match in MD_LINK_RE.finditer(stripped):
        href = match.group(1).strip()
        if not href.startswith(("https://", "http://", "#")):
            errors.append(
                f"Relative Markdown link {href!r} breaks on GitHub Releases; use a full https:// URL"
            )
    return errors


def _mentions_symbol(corpus: str, sym: str) -> bool:
    return bool(re.search(rf"(?<![\w.]){re.escape(sym)}(?![\w])", corpus))


def _mentions_package(corpus: str, pkg: str) -> bool:
    return bool(re.search(rf"(?<![\w.]){re.escape(pkg)}(?![\w]|\.\w)", corpus))


def validate_entry(
    entry: dict,
    version: str,
    prev_tag: str | None,
    cur_api: dict[str, dict],
    manifest_diff: dict,
    api_diff: dict,
    rendered: str | None = None,
) -> list[str]:
    errors: list[str] = []
    if not isinstance(entry, dict):
        return ["Release notes file must contain a JSON object"]
    if entry.get("version") != version:
        errors.append(
            f"Release notes version {entry.get('version')!r} does not match docs.py VERSION {version!r}"
        )
    declared_prev = entry.get("previous")
    if declared_prev and prev_tag is None:
        errors.append(
            f"Previous tag {declared_prev!r} is missing from this Git clone. "
            "Run `git fetch --tags` (or set `fetch-depth: 0` in CI)."
        )
    elif prev_tag is not None and declared_prev != prev_tag:
        errors.append(
            f"Release notes `previous` ({declared_prev!r}) must match previous release tag {prev_tag!r}"
        )

    notice = entry.get("notice")
    if notice is not None:
        if not isinstance(notice, str) or not notice.strip():
            errors.append("`notice` must be a non-empty string when provided")
        elif TODO_RE.search(notice):
            errors.append("`notice` still contains TODO placeholder")

    summary = entry.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        errors.append("`summary` must be a non-empty string")
    else:
        if "\n" in summary.strip():
            errors.append("`summary` must be a single concise paragraph")
        if TODO_RE.search(summary):
            errors.append("`summary` still contains TODO placeholder")

    total_items = 0
    seen_texts: set[str] = set()
    prev_texts = extract_previous_bullet_texts(prev_tag)
    removed_set = set(api_diff["removed_symbols"]) | set(manifest_diff["packages_removed"])

    for key, _ in SECTION_META:
        items = entry.get(key)
        if not isinstance(items, list):
            errors.append(f"`{key}` must be a list")
            continue
        for idx, item in enumerate(items):
            total_items += 1
            loc = f"{key}[{idx}]"
            if not isinstance(item, dict):
                errors.append(f"{loc} must be an object")
                continue
            scope = item.get("scope")
            text = item.get("text")
            if not isinstance(scope, str) or not scope.strip():
                errors.append(f"{loc}.scope must be a non-empty string")
            elif TODO_RE.search(scope):
                errors.append(f"{loc}.scope still contains TODO placeholder")
            if not isinstance(text, str) or not text.strip():
                errors.append(f"{loc}.text must be a non-empty string")
            else:
                if TODO_RE.search(text):
                    errors.append(f"{loc}.text still contains TODO placeholder")
                norm = normalize_ws(text).lower()
                if norm in seen_texts:
                    errors.append(f"{loc}.text duplicates another bullet in this release")
                seen_texts.add(norm)
                if norm in prev_texts:
                    errors.append(
                        f"{loc}.text duplicates a bullet verbatim from previous release {prev_tag}"
                    )
            if key == "breaking":
                migration = item.get("migration")
                if not isinstance(migration, str) or not migration.strip():
                    errors.append(
                        f"{loc}.migration must explain how an agent or developer upgrades"
                    )
                elif TODO_RE.search(migration):
                    errors.append(f"{loc}.migration still contains TODO placeholder")
            symbols = item.get("symbols", [])
            if not isinstance(symbols, list) or not all(isinstance(s, str) for s in symbols):
                errors.append(f"{loc}.symbols must be a list of strings")
                symbols = []
            allowed_extra = removed_set if key == "breaking" else set()
            text_blob = " ".join(
                part
                for part in (scope or "", text or "", item.get("migration") or "")
                if isinstance(part, str)
            )
            tokens = set(symbols) | set(HERO_SYMBOL_RE.findall(text_blob))
            for token in sorted(tokens):
                if not is_valid_hero_symbol(token, cur_api, allowed_extra):
                    errors.append(f"{loc} references unknown API symbol `{token}`")

    if total_items == 0:
        errors.append(
            "Release notes must contain at least one item across breaking/new/changed/fixed"
        )

    # Enforce breaking-change completeness against automated API and manifest diffs.
    breaking_items = entry.get("breaking") if isinstance(entry.get("breaking"), list) else []
    breaking_corpus = "\n".join(
        " ".join(
            [
                str(i.get("scope", "")),
                str(i.get("text", "")),
                str(i.get("migration", "")),
                " ".join(
                    s
                    for s in (i.get("symbols", []) if isinstance(i.get("symbols"), list) else [])
                    if isinstance(s, str)
                ),
            ]
        )
        for i in breaking_items
        if isinstance(i, dict)
    )
    for b in api_diff["breaking"]:
        sym = b["symbol"]
        if not _mentions_symbol(breaking_corpus, sym):
            errors.append(
                f"Detected breaking API change on `{sym}` ({b['reason']}) is not documented in `breaking`"
            )
    if manifest_diff["toolchain_changed"]:
        tc = manifest_diff["toolchain_after"]
        if tc not in breaking_corpus and "toolchain" not in breaking_corpus.lower():
            errors.append(
                f"Blood toolchain changed ({manifest_diff['toolchain_before']} → {tc}) "
                "but is not documented in `breaking`"
            )
    for pkg in manifest_diff["packages_removed"]:
        if not _mentions_package(breaking_corpus, pkg):
            errors.append(f"Removed package `{pkg}` is not documented in `breaking`")
    for item in manifest_diff["packages_changed"]:
        if not _mentions_package(breaking_corpus, item["package"]):
            errors.append(
                f"Manifest change on package `{item['package']}` is not documented in `breaking`"
            )
    if manifest_diff["grants_added"] or manifest_diff["grants_removed"]:
        if "grant" not in breaking_corpus.lower():
            errors.append(
                "Workspace `grants` changed in `workspace.blood` but is not documented in `breaking`"
            )

    if rendered is not None:
        errors.extend(validate_rendered_markdown(rendered))

    return errors


def classify_commit_subject(subject: str) -> tuple[str, str, str]:
    """Return (section, scope, text) for a conventional commit subject."""
    clean = re.sub(r"\s*\(#\d+\)\s*$", "", subject.strip())
    match = re.match(r"^([a-zA-Z]+)(?:\(([^)]+)\))?(!)?:\s*(.+)$", clean)
    if not match:
        return "changed", "Release", clean
    ctype, scope, bang, desc = (
        match.group(1).lower(),
        (match.group(2) or "General").strip(),
        bool(match.group(3)),
        match.group(4).strip(),
    )
    if bang:
        return "breaking", scope, desc
    if ctype == "feat":
        return "new", scope, desc
    if ctype == "fix":
        return "fixed", scope, desc
    return "changed", scope, desc


def _auto_migration(symbol: str, reason: str) -> str:
    if reason.startswith("removed public "):
        return f"Remove calls or references to `{symbol}` and switch to its replacement if listed under New/Changed."
    if reason.startswith("signature changed "):
        new_sig = reason.rsplit("→ ", 1)[-1]
        return f"Update callers of `{symbol}` to match {new_sig}."
    if reason.startswith("declaration header changed "):
        new_hdr = reason.rsplit("→ ", 1)[-1]
        return f"Update type annotations and generic parameters for `{symbol}` to match {new_hdr}."
    if reason.startswith("declaration kind changed "):
        return f"Update usages of `{symbol}` for the changed declaration kind ({reason})."
    if "added variant `" in reason:
        vname = reason.split("added variant `", 1)[1].split("`", 1)[0]
        return f"Add a `.{vname}` arm to exhaustive `match` expressions on `{symbol}`."
    if "removed variant `" in reason:
        vname = reason.split("removed variant `", 1)[1].split("`", 1)[0]
        return f"Remove `.{vname}` arms and constructors for `{symbol}`."
    if "removed field `" in reason:
        fname = reason.split("removed field `", 1)[1].split("`", 1)[0]
        return f"Remove `{fname}` from `{symbol}` literals and field accesses."
    if "added required field `" in reason:
        fspec = reason.split("added required field `", 1)[1].split("`", 1)[0]
        return f"Provide `{fspec}` in manual `{symbol}` literals or construct via its factory method."
    if "type changed `" in reason:
        new_type = reason.rsplit("→ ", 1)[-1]
        return f"Update `{symbol}` values to match {new_type}."
    if "removed default value on field `" in reason:
        fspec = reason.split("removed default value on field `", 1)[1].split("`", 1)[0]
        return f"Pass `{fspec}` explicitly when constructing `{symbol}`."
    return f"Update usages of `{symbol}` for this change ({reason})."


def _synthesize_summary(
    version: str,
    breaking: list[dict],
    new: list[dict],
    changed: list[dict],
    fixed: list[dict],
    explicit_summary: str | None = None,
) -> str:
    if explicit_summary and explicit_summary.strip():
        return normalize_ws(explicit_summary)
    parts: list[str] = []
    if breaking:
        parts.append(f"{len(breaking)} breaking change{'s' if len(breaking) != 1 else ''}")
    if new:
        parts.append(f"{len(new)} addition{'s' if len(new) != 1 else ''}")
    if changed:
        parts.append(f"{len(changed)} update{'s' if len(changed) != 1 else ''}")
    if fixed:
        parts.append(f"{len(fixed)} fix{'es' if len(fixed) != 1 else ''}")
    if not parts:
        return f"Maintenance release PoraUI v{version}."
    joined = ", ".join(parts[:-1]) + f", and {parts[-1]}" if len(parts) > 1 else parts[0]
    return f"PoraUI v{version} delivers {joined}."


def _sanitize_commit_text(
    text: str, cur_api: dict[str, dict], allowed_extra: set[str]
) -> str:
    cleaned = TODO_RE.sub("follow-up", normalize_ws(text))
    # Replace relative Markdown links in raw commit subjects with plain link labels.
    cleaned = MD_LINK_RE.sub(
        lambda m: m.group(0)
        if m.group(1).strip().startswith(("https://", "http://", "#"))
        else m.group(0).split("](", 1)[0][1:],
        cleaned,
    )
    # Strip unknown/private poraui.* references from raw commit subjects so auto-releases
    # never fail symbol validation on internal refactors or renames.
    cleaned = HERO_SYMBOL_RE.sub(
        lambda m: m.group(0)
        if is_valid_hero_symbol(m.group(0), cur_api, allowed_extra)
        else m.group(0).rsplit(".", 1)[-1],
        cleaned,
    )
    return cleaned


def _build_entry(
    version: str,
    prev_tag: str | None,
    cur_ref: str | None,
    manifest_diff: dict,
    api_diff: dict,
    *,
    auto: bool = False,
    summary: str | None = None,
    cur_api: dict[str, dict] | None = None,
) -> dict:
    breaking: list[dict] = []
    new: list[dict] = []
    changed: list[dict] = []
    fixed: list[dict] = []
    seen_texts: set[str] = set()
    prev_texts = extract_previous_bullet_texts(prev_tag) if auto else set()

    def add_unique(target: list[dict], item: dict, *, mandatory: bool = False) -> None:
        norm = normalize_ws(item["text"]).lower()
        if auto and norm in seen_texts:
            return
        if auto and not mandatory and norm in prev_texts:
            return
        seen_texts.add(norm)
        target.append(item)

    if manifest_diff["toolchain_changed"]:
        add_unique(
            breaking,
            {
                "scope": "workspace.blood",
                "symbols": [],
                "text": (
                    f"Blood toolchain updated from `{manifest_diff['toolchain_before']}` "
                    f"to `{manifest_diff['toolchain_after']}`."
                ),
                "migration": f"Install Blood `{manifest_diff['toolchain_after']}` and update `workspace.blood`.",
            },
            mandatory=True,
        )
    for pkg in manifest_diff["packages_added"]:
        add_unique(
            new,
            {
                "scope": pkg,
                "symbols": [],
                "text": f"Added published package `{pkg}`.",
            },
        )
    for pkg in manifest_diff["packages_removed"]:
        add_unique(
            breaking,
            {
                "scope": pkg,
                "symbols": [],
                "text": f"Removed published package `{pkg}`.",
                "migration": (
                    f"Remove `{pkg}` from `package.blood` dependencies and run `blood pkg lock`."
                    if auto
                    else f"TODO: remove `{pkg}` from `package.blood` dependencies."
                ),
            },
            mandatory=True,
        )
    for item in manifest_diff["packages_changed"]:
        add_unique(
            breaking,
            {
                "scope": item["package"],
                "symbols": [],
                "text": f"`{item['package']}` manifest changed: " + "; ".join(item["reasons"]) + ".",
                "migration": (
                    f"Update `{item['package']}` capabilities, FFI flags, and dependencies in `package.blood`, then run `blood pkg lock`."
                    if auto
                    else "TODO: update consumer `package.blood` capabilities/deps/grants."
                ),
            },
            mandatory=True,
        )
    if manifest_diff["grants_added"] or manifest_diff["grants_removed"]:
        parts = []
        if manifest_diff["grants_added"]:
            parts.append("added: " + ", ".join(f"`{g}`" for g in manifest_diff["grants_added"]))
        if manifest_diff["grants_removed"]:
            parts.append("removed: " + ", ".join(f"`{g}`" for g in manifest_diff["grants_removed"]))
        add_unique(
            breaking,
            {
                "scope": "workspace.blood",
                "symbols": [],
                "text": "Workspace `grants` changed (" + "; ".join(parts) + ").",
                "migration": (
                    "Copy the updated `grants` block from `docs/agents/installation.md` into `package.blood` and run `blood pkg lock`."
                    if auto
                    else "TODO: update delegated `grants` in consumer `package.blood`."
                ),
            },
            mandatory=True,
        )
    for b in api_diff["breaking"]:
        reason = b["reason"]
        add_unique(
            breaking,
            {
                "scope": b["symbol"],
                "symbols": [b["symbol"]],
                "text": f"`{b['symbol']}` {reason}.",
                "migration": (
                    _auto_migration(b["symbol"], reason)
                    if auto
                    else "TODO: describe exact upgrade action for callers."
                ),
            },
            mandatory=True,
        )
    if auto and len(api_diff["added"]) > 10:
        groups: dict[str, list[str]] = {}
        for a in api_diff["added"]:
            groups.setdefault(symbol_namespace(a["symbol"]), []).append(a["symbol"])
        for ns in sorted(groups):
            syms = groups[ns]
            add_unique(
                new,
                {
                    "scope": ns,
                    "symbols": syms,
                    "text": f"Added {len(syms)} public symbols in `{ns}` (see Public API Diff below).",
                },
            )
    else:
        for a in api_diff["added"]:
            add_unique(
                new,
                {
                    "scope": a["symbol"],
                    "symbols": [a["symbol"]],
                    "text": f"Added `{a['symbol']}` (`{a['signature']}`).",
                },
            )
    for c in api_diff["changed"]:
        reason = c["reason"]
        add_unique(
            changed,
            {
                "scope": c["symbol"],
                "symbols": [c["symbol"]],
                "text": f"`{c['symbol']}` {reason}.",
            },
        )

    if prev_tag:
        rev_range = f"{prev_tag}..{cur_ref or 'HEAD'}"
        raw_log = git_output("log", rev_range, "--no-merges", "--format=%s", check=False) or ""
        removed_set = set(api_diff["removed_symbols"]) | set(manifest_diff["packages_removed"])
        for line in raw_log.splitlines():
            subject = line.strip()
            if not subject or subject.lower().startswith("chore(release)"):
                continue
            sec, scope, desc = classify_commit_subject(subject)
            if auto:
                allowed = removed_set if sec == "breaking" else set()
                scope = _sanitize_commit_text(scope, cur_api or {}, allowed) or "General"
                desc = _sanitize_commit_text(desc, cur_api or {}, allowed)
                if not desc or any(p in desc.lower() or p in scope.lower() for p in BANNED_BOILERPLATE):
                    continue
            item = {"scope": scope, "symbols": [], "text": desc}
            if sec == "breaking":
                item["migration"] = (
                    f"Review breaking change in `{scope}` and update affected callers before upgrading."
                    if auto
                    else "TODO: describe migration."
                )
                add_unique(breaking, item)
            elif sec == "new":
                add_unique(new, item)
            elif sec == "fixed":
                add_unique(fixed, item)
            else:
                add_unique(changed, item)

    if auto and not (breaking or new or changed or fixed):
        raise RuntimeError(
            f"No API, manifest, or commit changes found since {prev_tag or 'initial'}; "
            "nothing to release."
        )

    entry_summary = (
        _synthesize_summary(version, breaking, new, changed, fixed, summary)
        if auto
        else (
            normalize_ws(summary)
            if summary and summary.strip()
            else f"TODO: concise one-sentence summary of PoraUI v{version}."
        )
    )
    return {
        "version": version,
        "previous": prev_tag,
        "summary": entry_summary,
        "breaking": breaking,
        "new": new,
        "changed": changed,
        "fixed": fixed,
    }


def draft_entry(
    version: str,
    prev_tag: str | None,
    cur_ref: str | None,
    manifest_diff: dict,
    api_diff: dict,
    *,
    summary: str | None = None,
) -> dict:
    return _build_entry(
        version, prev_tag, cur_ref, manifest_diff, api_diff, auto=False, summary=summary
    )


def auto_entry(
    version: str,
    prev_tag: str | None,
    cur_ref: str | None,
    manifest_diff: dict,
    api_diff: dict,
    *,
    summary: str | None = None,
    cur_api: dict[str, dict] | None = None,
) -> dict:
    return _build_entry(
        version,
        prev_tag,
        cur_ref,
        manifest_diff,
        api_diff,
        auto=True,
        summary=summary,
        cur_api=cur_api,
    )


def resolve_target_ref(version: str, cur_ref: str | None) -> tuple[str | None, bool]:
    """Use the working tree for unreleased versions or tag builds; pin to v<VERSION> on post-release dev branches."""
    if cur_ref is not None:
        return cur_ref, False
    tag = "v" + version
    if os.environ.get("GITHUB_REF_NAME") == tag:
        return None, False
    tag_commit = git_output("rev-parse", "--verify", f"{tag}^{{commit}}", check=False)
    if not tag_commit:
        return None, False
    head_commit = git_output("rev-parse", "HEAD", check=False)
    if head_commit and head_commit.strip() == tag_commit.strip():
        return None, False
    return tag, True


def load_diff_context(version: str, prev_override: str | None, cur_ref: str | None):
    prev_tag = resolve_prev_tag(version, prev_override)
    effective_ref, post_release = resolve_target_ref(version, cur_ref)
    prev_api = parse_llms_api(read_repo_file(prev_tag, "llms-full.txt") if prev_tag else None)
    cur_api = parse_llms_api(read_repo_file(effective_ref, "llms-full.txt"))
    api_diff = diff_api(prev_api, cur_api)
    manifest_diff = diff_manifests(prev_tag, effective_ref)
    return prev_tag, cur_api, manifest_diff, api_diff, effective_ref, post_release


def _validate_and_render(
    entry: dict,
    version: str,
    prev_tag: str | None,
    cur_api: dict[str, dict],
    manifest_diff: dict,
    api_diff: dict,
) -> str:
    errors = validate_entry(entry, version, prev_tag, cur_api, manifest_diff, api_diff)
    if errors:
        bullet_list = "\n".join(f"  - {e}" for e in errors)
        raise SystemExit(f"Release notes validation failed:\n{bullet_list}")

    rendered = render_release_notes(entry, prev_tag, manifest_diff, api_diff)
    md_errors = validate_rendered_markdown(rendered)
    if md_errors:
        bullet_list = "\n".join(f"  - {e}" for e in md_errors)
        raise SystemExit(f"Release notes validation failed:\n{bullet_list}")
    return rendered


def load_and_validate_entry(
    version: str,
    prev_tag: str | None,
    cur_api: dict[str, dict],
    manifest_diff: dict,
    api_diff: dict,
) -> tuple[dict, str]:
    entry_path = RELEASES_DIR / f"v{version}.json"
    if not entry_path.is_file():
        raise SystemExit(
            f"Missing release notes source {entry_path.relative_to(ROOT)}. "
            "Run python3 scripts/release_notes.py --draft"
        )
    try:
        entry = json.loads(entry_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {entry_path.relative_to(ROOT)}: {exc}") from exc

    return entry, _validate_and_render(
        entry, version, prev_tag, cur_api, manifest_diff, api_diff
    )


def _verify_context(
    version: str,
    prev_tag: str | None,
    cur_api: dict[str, dict],
    manifest_diff: dict,
    api_diff: dict,
    post_release: bool,
    *,
    check_output_file: bool,
) -> str:
    _, rendered = load_and_validate_entry(
        version, prev_tag, cur_api, manifest_diff, api_diff
    )
    if check_output_file:
        if (
            not OUTPUT_PATH.is_file()
            or OUTPUT_PATH.read_text(encoding="utf-8").replace("\r\n", "\n") != rendered
        ):
            raise SystemExit(
                "Drift in docs/release.md. Run python3 scripts/release_notes.py"
            )
    if post_release:
        unreleased_api = diff_api(
            cur_api, parse_llms_api(read_repo_file(None, "llms-full.txt"))
        )
        unreleased_manifest = diff_manifests("v" + version, None)
        if (
            unreleased_api["breaking"]
            or unreleased_api["added"]
            or unreleased_api["changed"]
            or unreleased_manifest["has_breaking_changes"]
        ):
            print(
                f"Note: working tree has unreleased API/manifest changes since v{version}; "
                "bump VERSION and run python3 scripts/release_notes.py --draft before tagging."
            )
    return rendered


def verify_current(
    version: str | None = None,
    prev_override: str | None = None,
    cur_ref: str | None = None,
) -> str:
    ver = (version or current_version()).removeprefix("v")
    try:
        prev_tag, cur_api, manifest_diff, api_diff, _, post_release = load_diff_context(
            ver, prev_override, cur_ref
        )
    except (ValueError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from exc
    return _verify_context(
        ver,
        prev_tag,
        cur_api,
        manifest_diff,
        api_diff,
        post_release,
        check_output_file=(ver == current_version() and cur_ref is None),
    )


def _configure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    _configure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", help="Override target version (defaults to docs.py VERSION)")
    parser.add_argument("--prev", help="Override previous release tag (e.g. v0.1.4)")
    parser.add_argument(
        "--ref",
        help="Read target files from a Git ref instead of the working tree (e.g. v0.1.3)",
    )
    parser.add_argument("--check", action="store_true", help="Validate source and docs/release.md")
    parser.add_argument(
        "--draft",
        action="store_true",
        help="Scaffold docs/releases/v<VERSION>.json from API, manifest, and commit diffs",
    )
    parser.add_argument(
        "--auto",
        action="store_true",
        help="Auto-generate TODO-free docs/releases/v<VERSION>.json (reusing existing unless --force) and docs/release.md",
    )
    parser.add_argument(
        "--summary",
        help="Optional one-sentence release summary for --draft or --auto",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow --draft or --auto to overwrite an existing docs/releases/v<VERSION>.json",
    )
    parser.add_argument(
        "--stdout",
        action="store_true",
        help="Print rendered Markdown instead of writing docs/release.md",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable diff and release summary JSON",
    )
    args = parser.parse_args(argv)

    active_version = current_version()
    version = (args.version or active_version).removeprefix("v")
    try:
        prev_tag, cur_api, manifest_diff, api_diff, effective_ref, post_release = (
            load_diff_context(version, args.prev, args.ref)
        )
    except (ValueError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from exc

    if args.draft:
        entry = draft_entry(
            version, prev_tag, effective_ref, manifest_diff, api_diff, summary=args.summary
        )
        if args.stdout or args.json:
            print(json.dumps(entry, indent=2, ensure_ascii=False))
            return 0
        RELEASES_DIR.mkdir(parents=True, exist_ok=True)
        dest = RELEASES_DIR / f"v{version}.json"
        if dest.exists() and not args.force:
            raise SystemExit(
                f"{dest.relative_to(ROOT)} already exists. Pass --force to overwrite."
            )
        dest.write_text(
            json.dumps(entry, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(
            f"Drafted {dest.relative_to(ROOT)} ({prev_tag or 'initial'} → v{version}: "
            f"{len(api_diff['breaking'])} breaking, {len(api_diff['added'])} added, "
            f"{len(api_diff['changed'])} changed API symbols)"
        )
        return 0

    in_memory_entry: dict | None = None
    wrote_auto_json = False
    if args.auto:
        dest = RELEASES_DIR / f"v{version}.json"
        if not dest.exists() or args.force:
            try:
                generated = auto_entry(
                    version,
                    prev_tag,
                    effective_ref,
                    manifest_diff,
                    api_diff,
                    summary=args.summary,
                    cur_api=cur_api,
                )
            except RuntimeError as exc:
                raise SystemExit(str(exc)) from exc
            if args.stdout or args.json:
                in_memory_entry = generated
            else:
                _validate_and_render(
                    generated, version, prev_tag, cur_api, manifest_diff, api_diff
                )
                RELEASES_DIR.mkdir(parents=True, exist_ok=True)
                dest.write_text(
                    json.dumps(generated, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                    newline="\n",
                )
                wrote_auto_json = True
                print(
                    f"Generated {dest.relative_to(ROOT)} for v{version} "
                    f"(from {prev_tag or 'initial'})"
                )

    if args.check:
        _verify_context(
            version,
            prev_tag,
            cur_api,
            manifest_diff,
            api_diff,
            post_release,
            check_output_file=(version == active_version and args.ref is None),
        )
        print(
            f"Release notes verified for v{version} (from {prev_tag or 'initial'}: "
            f"{len(api_diff['breaking'])} breaking, {len(api_diff['added'])} added, "
            f"{len(api_diff['changed'])} changed API symbols)"
        )
        return 0

    entry_path = RELEASES_DIR / f"v{version}.json"
    if args.json and in_memory_entry is None and not entry_path.is_file():
        print(
            json.dumps(
                {
                    "version": version,
                    "previous": prev_tag,
                    "manifest_diff": manifest_diff,
                    "api_diff": api_diff,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0

    if in_memory_entry is not None:
        entry = in_memory_entry
        rendered = _validate_and_render(
            entry, version, prev_tag, cur_api, manifest_diff, api_diff
        )
    else:
        entry, rendered = load_and_validate_entry(
            version, prev_tag, cur_api, manifest_diff, api_diff
        )

    if args.json:
        print(
            json.dumps(
                {
                    "version": version,
                    "previous": prev_tag,
                    "entry": entry,
                    "manifest_diff": manifest_diff,
                    "api_diff": api_diff,
                    "markdown": rendered,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0

    if args.stdout:
        sys.stdout.write(rendered)
        return 0

    if version != active_version or args.ref is not None:
        if wrote_auto_json:
            return 0
        raise SystemExit(
            f"Refusing to overwrite docs/release.md (active VERSION is {active_version}) "
            f"with v{version}. Pass --stdout or --json instead."
        )

    OUTPUT_PATH.write_text(rendered, encoding="utf-8", newline="\n")
    print(f"Wrote {OUTPUT_PATH.relative_to(ROOT)} for v{version} (from {prev_tag or 'initial'})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
