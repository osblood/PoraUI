# PoraUI for GPUI (`poraui-gpui`)

Thin Rust binding for [GPUI](https://gpui.rs) (`gpui = "=0.3.0"`) backed by PoraUI's single canonical Blood component library (`bindings/blood/packages/components`) via [`Porabuild/blood-bridge`](https://github.com/Porabuild/blood-bridge) (`v0.1.2`).

The single interactive showcase gallery and full component docs live in Blood (`bindings/blood/gallery` and [porabuild.com/poraui](https://porabuild.com/poraui)). `poraui-gpui` exposes all **82/82 catalog components** (plus `Text`, `Heading`, `Code`) and whole-module embedding without duplicating component rendering or state logic in Rust.

## Install

Use Rust 1.101. The crate re-exports `gpui` 0.3 and opens the platform window for you. Add the unified release tag (`v0.3.0`) to `Cargo.toml`:

```toml
[dependencies]
poraui-gpui = { git = "https://github.com/Porabuild/PoraUI.git", tag = "v0.3.0" }
```

### Prebuilt Mode B runtime (no Blood compiler required)

Download the SHA-256-verified `poraui_bridge` cdylib matching `v0.3.0` into your version-pinned local cache (`%LOCALAPPDATA%\poraui\v0.3.0`, `~/Library/Caches/poraui/v0.3.0`, or `~/.cache/poraui/v0.3.0`):

```sh
python3 scripts/fetch_runtime.py --version 0.3.0
```

Save this as `src/main.rs`:

```rust
use poraui_gpui::{
    App, Button, ButtonVariant, ContainerProps, Context, Entity, IntoElement, NodeId,
    PoraGpuiView, PoraUiGpuiAssets, Render, RenderTier, Switch, WidgetTree, Window,
    WindowOptions, app_focus_root, application, prelude::*,
};

struct Settings {
    widgets: Entity<PoraGpuiView>,
}

impl Settings {
    fn new(window: &mut Window, cx: &mut Context<'_, Self>) -> Self {
        let mut tree = WidgetTree::new();
        let root = tree.stack(NodeId::ROOT, ContainerProps::default());
        let _ = Switch::new(1, "Notifications").checked(true).push(&mut tree, root);
        let _ = Button::new(2, "Save changes")
            .variant(ButtonVariant::Primary)
            .push(&mut tree, root);

        let widgets = cx.new(|cx| {
            let mut view = PoraGpuiView::open_default(480.0, 320.0, 1.0, RenderTier::VectorPod, cx)
                .expect("load and verify poraui_bridge");
            view.set_intrinsic_measure(true, cx);
            let _ = view.commit(&tree, window, cx).expect("send the widget tree");
            view
        });
        Self { widgets }
    }
}

impl Render for Settings {
    fn render(&mut self, window: &mut Window, cx: &mut Context<'_, Self>) -> impl IntoElement {
        app_focus_root(self.widgets.clone(), window, cx)
    }
}

fn main() {
    application().with_assets(PoraUiGpuiAssets).run(move |cx: &mut App| {
        poraui_gpui::init(cx);
        cx.open_window(WindowOptions::default(), |window, cx| {
            cx.new(|cx| Settings::new(window, cx))
        })
        .detach_and_log_err(cx);
    });
}
```

`PoraGpuiView::open_default(...)` searches `PORAUI_BRIDGE_LIB`, `BLOOD_BRIDGE_PORAUI_LIB`, `<exe_dir>`, and the version-pinned cache, then verifies the `OP_PROTOCOL_INFO` schema and version handshake. See the [root README](../../README.md#bridge-library-for-rune-and-gpui) to build `poraui_bridge` from source instead.

For pure-Rust design tokens/core without any cdylib:

```toml
poraui-gpui = { git = "https://github.com/Porabuild/PoraUI.git", tag = "v0.3.0", default-features = false, features = ["theme"] }
```

## Two Execution Modes

### Mode B — Individual PoraUI Components (82/82 Catalog Widgets)

Compose individual Blood-driven PoraUI widgets (`Button`, `Select`, `Switch`, `BarChart`, `Calendar`, `Modal`, `Table`, `ColorPicker`, ...) with `Window::request_keyed_measured_layout` intrinsic sizing and window-root `gpui::deferred` overlay portals:

```sh
cargo run -p example-mode-b-widgets
```

### Mode A — Whole-Module Embed (Blood as Fast Backend + UI Driver)

Mount any Blood `ui.App<Msg>` cdylib inside GPUI using `PoraGpuiView` / `BloodBridgeView`, typed binary RPCs, semantic events, and native GPUI `NativeSlot` portals:

```sh
# 1. Build the Blood studio module cdylib
cd bindings/blood
blood build poraui.studio_demo --emit cdylib --release --rt-prefix blood_bridge -o poraui_studio_demo.dll

# 2. Launch the GPUI Mode A example
cd ../gpui
BLOOD_BRIDGE_STUDIO_LIB=../blood/poraui_studio_demo.dll cargo run -p example-mode-a-studio
```

## Dual-Tier Rendering & HostVTable

- **Tier 1 (`RenderTier::GpuPixels`)**: Offscreen Blood native GPU pixel buffer piped into cross-platform `BGRA8` `gpui::RenderImage` via `window.paint_image` + explicit `window.drop_image` / `cx.on_release` cleanup and `gpui::deferred` overlay sub-rect painting.
- **Tier 2 (`RenderTier::VectorPod`)**: Flat POD vector display list (`Quad`, `Tri`, `Stroke`, `TextRun`, `ClipRect`, `A11yNode`, `NativeSlot`) painted directly into GPUI's scene with `gpui::deferred` overlay portals.
- **Full `HostVTable`**: Push-based `Wakeup` (`Idle` = 0% idle CPU, `At(deadline_ns)`, `Now`), OS `CursorStyle`, UTF-16-safe `EntityInputHandler` OS IME, clipboard sync, and `NativeSlot` portals.

## Verification

```sh
cargo fmt --all -- --check
cargo clippy --workspace --all-targets -- -D warnings
cargo test --workspace -- --test-threads=1
cargo doc --workspace --no-deps
```
