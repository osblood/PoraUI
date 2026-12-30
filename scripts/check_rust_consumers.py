#!/usr/bin/env python3
"""Verify fresh external Cargo projects can install and run `poraui-rune` and `poraui-gpui`."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = "https://github.com/Porabuild/PoraUI.git"

RUNE_MAIN = """use poraui_rune::{
    BarChart, Button, ButtonVariant, ChartSeriesSpec, ContainerProps, ItemSpec, NodeId,
    PORAUI_VERSION, PoraSurface, RenderTier, Select, Switch, WIDGET_CATALOG, WidgetTree,
    resolve_bridge_lib,
};

fn build_tree() -> WidgetTree {
    let mut tree = WidgetTree::new();
    let root = tree.stack(NodeId::ROOT, ContainerProps::default());
    let _ = Select::new(1, "Region")
        .items(vec![
            ItemSpec { key: "us".into(), label: "US-East".into(), ..ItemSpec::default() },
            ItemSpec { key: "eu".into(), label: "EU-West".into(), ..ItemSpec::default() },
        ])
        .push(&mut tree, root);
    let _ = Switch::new(2, "Rollout").checked(true).push(&mut tree, root);
    let _ = BarChart::new(3, "Req/s")
        .categories(vec!["Q1".into(), "Q2".into()])
        .series(vec![ChartSeriesSpec {
            label: "Edge".into(),
            values: vec![10.0, 20.0],
            ..ChartSeriesSpec::default()
        }])
        .push(&mut tree, root);
    let _ = Button::new(4, "Deploy").variant(ButtonVariant::Primary).push(&mut tree, root);
    tree
}

fn main() {
    let tree = build_tree();
    assert_eq!(tree.len(), 5);
    assert!(WIDGET_CATALOG.len() >= 85);
    assert_eq!(PORAUI_VERSION, env!("EXPECTED_PORAUI_VERSION"));

    if std::env::var_os("PORAUI_BRIDGE_LIB").is_some()
        || std::env::var_os("BLOOD_BRIDGE_PORAUI_LIB").is_some()
        || resolve_bridge_lib().is_ok()
    {
        let mut surface = PoraSurface::open_default(640.0, 420.0, 1.0, RenderTier::VectorPod, 1)
            .expect("open_default and verify poraui_bridge cdylib");
        let committed = surface.commit(&tree).expect("commit Mode B tree");
        assert_eq!(committed, 5);
        println!("rune consumer live ok: committed={committed}");
    } else {
        println!("rune consumer compile ok: {} catalog widgets", WIDGET_CATALOG.len());
    }
}
"""

GPUI_MAIN = """use std::sync::Arc;

use poraui_gpui::{
    BarChart, BridgeSession, BridgeTransport, Button, ButtonVariant, ChartSeriesSpec,
    ContainerProps, DynamicTransport, ItemSpec, NodeId, PORAUI_VERSION, RenderTier, Select,
    Switch, WIDGET_CATALOG, WidgetTree, bridge::runtime::OP_COMMIT_TREE, resolve_bridge_lib,
    verify_bridge_protocol,
};

fn build_tree() -> WidgetTree {
    let mut tree = WidgetTree::new();
    let root = tree.stack(NodeId::ROOT, ContainerProps::default());
    let _ = Select::new(1, "Region")
        .items(vec![
            ItemSpec { key: "us".into(), label: "US-East".into(), ..ItemSpec::default() },
            ItemSpec { key: "eu".into(), label: "EU-West".into(), ..ItemSpec::default() },
        ])
        .push(&mut tree, root);
    let _ = Switch::new(2, "Rollout").checked(true).push(&mut tree, root);
    let _ = BarChart::new(3, "Req/s")
        .categories(vec!["Q1".into(), "Q2".into()])
        .series(vec![ChartSeriesSpec {
            label: "Edge".into(),
            values: vec![10.0, 20.0],
            ..ChartSeriesSpec::default()
        }])
        .push(&mut tree, root);
    let _ = Button::new(4, "Deploy").variant(ButtonVariant::Primary).push(&mut tree, root);
    tree
}

fn main() {
    let tree = build_tree();
    assert_eq!(tree.len(), 5);
    assert!(WIDGET_CATALOG.len() >= 85);
    assert_eq!(PORAUI_VERSION, env!("EXPECTED_PORAUI_VERSION"));

    if std::env::var_os("PORAUI_BRIDGE_LIB").is_some()
        || std::env::var_os("BLOOD_BRIDGE_PORAUI_LIB").is_some()
        || resolve_bridge_lib().is_ok()
    {
        let lib_path = resolve_bridge_lib().expect("resolve_bridge_lib");
        let transport: Arc<dyn BridgeTransport> =
            Arc::new(DynamicTransport::load(&lib_path).expect("load poraui_bridge cdylib"));
        let mut session =
            BridgeSession::open(transport, 640.0, 420.0, 1.0, RenderTier::VectorPod, &[])
                .expect("open BridgeSession");
        let info = verify_bridge_protocol(&mut session).expect("verify OP_PROTOCOL_INFO");
        assert_eq!(info.poraui_version, PORAUI_VERSION);
        let rep = session
            .rpc(OP_COMMIT_TREE, &tree.finish())
            .expect("commit Mode B tree");
        let committed = u32::from_le_bytes(rep.try_into().expect("u32 commit reply"));
        assert_eq!(committed, 5);
        println!("gpui consumer live ok: committed={committed}");
    } else {
        println!("gpui consumer compile ok: {} catalog widgets", WIDGET_CATALOG.len());
    }
}
"""


def read_version(root: Path = ROOT) -> str:
    docs_py = root / "bindings/blood/scripts/docs.py"
    for line in docs_py.read_text(encoding="utf-8").splitlines():
        if line.startswith('VERSION = "') and line.endswith('"'):
            return line.split('"', 2)[1]
    raise RuntimeError(f"Could not determine VERSION from {docs_py}")


def render_consumer_manifest(name: str, dep_name: str, git_url: str, tag: str) -> str:
    return (
        f"[package]\n"
        f'name = "{name}"\n'
        f'version = "0.1.0"\n'
        f'edition = "2024"\n\n'
        f"[dependencies]\n"
        f'{dep_name} = {{ git = "{git_url}", tag = "{tag}" }}\n'
    )


def _ignore_copy(_dir: str, entries: list[str]) -> set[str]:
    return {e for e in entries if e in {"target", ".git", "__pycache__"}}


def prepare_local_git_fixture(source_root: Path, fixture_dir: Path, tag: str) -> str:
    fixture_dir.mkdir(parents=True, exist_ok=True)
    for rel in ("core", "bindings/rune", "bindings/gpui"):
        shutil.copytree(source_root / rel, fixture_dir / rel, ignore=_ignore_copy)
    for rel in ("LICENSE", "NOTICE"):
        if (source_root / rel).is_file():
            shutil.copy2(source_root / rel, fixture_dir / rel)

    def git(*args: str) -> None:
        subprocess.run(
            [
                "git",
                "-c",
                "user.name=PoraUI consumer test",
                "-c",
                "user.email=test@invalid.example",
                "-c",
                "commit.gpgsign=false",
                "-c",
                "tag.gpgSign=false",
                *args,
            ],
            cwd=fixture_dir,
            check=True,
        )

    git("init", "--quiet", "--initial-branch=main")
    git("add", "-A")
    git("commit", "--quiet", "-m", "Local Cargo consumer fixture")
    git("tag", tag)
    return fixture_dir.as_uri()


def verify_consumers(
    *,
    target: str = "all",
    published: bool = False,
    cargo_toolchain: str | None = None,
    jobs: int | None = None,
) -> None:
    version = read_version(ROOT)
    tag = f"v{version}"
    targets = ("rune", "gpui") if target == "all" else (target,)
    cargo_cmd = ["cargo", *([cargo_toolchain] if cargo_toolchain else [])]
    jobs_args = ["--jobs", str(jobs)] if jobs is not None else []

    with tempfile.TemporaryDirectory(prefix="poraui-rust-consumer-") as tmp:
        base = Path(tmp).resolve()
        git_url = (
            UPSTREAM
            if published
            else prepare_local_git_fixture(ROOT, base / "upstream", tag)
        )
        env = dict(os.environ, EXPECTED_PORAUI_VERSION=version, GIT_TERMINAL_PROMPT="0")

        for item in targets:
            dep_name = "poraui-rune" if item == "rune" else "poraui-gpui"
            main_src = RUNE_MAIN if item == "rune" else GPUI_MAIN
            app_dir = base / f"consumer-{item}"
            (app_dir / "src").mkdir(parents=True)
            (app_dir / "Cargo.toml").write_text(
                render_consumer_manifest(f"consumer-{item}", dep_name, git_url, tag),
                encoding="utf-8",
                newline="\n",
            )
            (app_dir / "src/main.rs").write_text(main_src, encoding="utf-8", newline="\n")

            subprocess.run([*cargo_cmd, "run", *jobs_args], cwd=app_dir, env=env, check=True)
            print(f"OK: clean-room {dep_name} consumer passed ({tag})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=("rune", "gpui", "all"), default="all")
    parser.add_argument(
        "--published",
        action="store_true",
        help="Resolve dependencies from github.com/Porabuild/PoraUI at tag v<VERSION>",
    )
    parser.add_argument(
        "--cargo-toolchain",
        default=None,
        help="Optional rustup toolchain selector (e.g. +1.101.0)",
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=None,
        help="Optional Cargo --jobs concurrency limit (defaults to Cargo auto)",
    )
    args = parser.parse_args(argv)
    verify_consumers(
        target=args.target,
        published=args.published,
        cargo_toolchain=args.cargo_toolchain,
        jobs=args.jobs,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
