# PoraUI for Rune (`poraui-rune`)

Thin Rust binding for [Rune](https://github.com/anomalyco/rune) backed by PoraUI's single canonical Blood component library (`bindings/blood/packages/components`) via [`Porabuild/blood-bridge`](https://github.com/Porabuild/blood-bridge) (`v0.1.2`).

The single interactive showcase gallery and component documentation live in Blood (`bindings/blood/gallery` and [porabuild.com/poraui](https://porabuild.com/poraui)). `poraui-rune` exposes all **82/82 catalog components** (plus `Text`, `Heading`, `Code`) and whole-module embedding without duplicating component rendering or state logic in Rust.

## Install

Use Rust 1.101. The crate re-exports the matching `rune` version, so you do not add Rune separately. Add the unified release tag (`v0.3.0`) to `Cargo.toml`:

```toml
[dependencies]
poraui-rune = { git = "https://github.com/Porabuild/PoraUI.git", tag = "v0.3.0" }
```

### Prebuilt Mode B runtime (no Blood compiler required)

Download the SHA-256-verified `poraui_bridge` cdylib matching `v0.3.0` into your version-pinned local cache (`%LOCALAPPDATA%\poraui\v0.3.0`, `~/Library/Caches/poraui/v0.3.0`, or `~/.cache/poraui/v0.3.0`):

```sh
python3 scripts/fetch_runtime.py --version 0.3.0
```

Save this as `src/main.rs`:

```rust
use poraui_rune::{
    Button, ButtonVariant, ContainerProps, NodeId, PoraSurface, RenderTier, Switch, WidgetTree,
};

fn main() {
    let mut tree = WidgetTree::new();
    let root = tree.stack(NodeId::ROOT, ContainerProps::default());
    let _ = Switch::new(1, "Notifications").checked(true).push(&mut tree, root);
    let _ = Button::new(2, "Save changes")
        .variant(ButtonVariant::Primary)
        .push(&mut tree, root);

    let mut surface = PoraSurface::open_default(480.0, 320.0, 1.0, RenderTier::VectorPod, 2)
        .expect("load and verify poraui_bridge")
        .with_intrinsic_measure(true);
    surface.commit(&tree).expect("send the widget tree");

    // Place this element anywhere in your Rune view.
    let _element = surface.view("settings", |_| None);
}
```

`PoraSurface::open_default(...)` searches `PORAUI_BRIDGE_LIB`, `BLOOD_BRIDGE_PORAUI_LIB`, `<exe_dir>`, and the version-pinned cache, then verifies the `OP_PROTOCOL_INFO` schema and version handshake. See the [root README](../../README.md#bridge-library-for-rune-and-gpui) to build `poraui_bridge` from source instead.

For pure-Rust design tokens/core without any cdylib:

```toml
poraui-rune = { git = "https://github.com/Porabuild/PoraUI.git", tag = "v0.3.0", default-features = false, features = ["theme"] }
```

## Two Execution Modes

### Mode B — Individual PoraUI Components (82/82 Catalog Widgets)

Compose individual Blood-driven PoraUI widgets using generated Rust builders (`Button`, `Select`, `Switch`, `BarChart`, `Calendar`, `Modal`, `Table`, `ColorPicker`, ...) with window-root `OverlayTarget` portal escape and base-layer intrinsic measurement:

```sh
cargo run --example mode_b_widgets
```

### Mode A — Whole-Module Embed (Blood as Fast Backend + UI Driver)

Mount any Blood `ui.App<Msg>` cdylib directly inside Rune over typed binary RPCs, semantic events, and native Rune `NativeSlot` portals — with zero per-frame widget marshalling:

```sh
# 1. Build the Blood studio module cdylib
cd bindings/blood
blood build poraui.studio_demo --emit cdylib --release --rt-prefix blood_bridge -o poraui_studio_demo.dll

# 2. Run the Rune Mode A example
cd ../rune
BLOOD_BRIDGE_STUDIO_LIB=../blood/poraui_studio_demo.dll cargo run --example mode_a_studio
```

## Dual-Tier Rendering & HostVTable

- **Tier 1 (`RenderTier::GpuPixels`)**: Offscreen Blood native GPU pixel buffer piped into Rune's O(1) `El::pixels(&rune::Pixels)` with anchored `El::portal` overlay escape.
- **Tier 2 (`RenderTier::VectorPod`)**: Flat POD vector display list (`Quad`, `Tri`, `Stroke`, `TextRun`, `ClipRect`, `A11yNode`, `NativeSlot`) painted directly into `rune::El`.
- **Full `HostVTable`**: Push-based `Wakeup` (`Idle` = 0% idle CPU, `At(deadline_ns)`, `Now`), OS cursor sync, IME preedit/commit, clipboard read/write, and `A11yNode` sync.

## Verification

```sh
cargo fmt --all -- --check
cargo clippy --all-targets --all-features -- -D warnings
cargo test --all-targets --all-features -- --test-threads=1
cargo test --doc --all-features
cargo doc --no-deps --all-features
cargo check --target wasm32-unknown-unknown --lib
```
