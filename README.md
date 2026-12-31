# PoraUI

[Website & docs](https://porabuild.com/poraui) · [Blood showcase](https://porabuild.com/poraui/blood) · [Rune API](https://porabuild.com/poraui/rune) · [GPUI API](https://porabuild.com/poraui/gpui)

**PoraUI** is an independent, open-source native UI component system built by Porabuild. Its **single canonical source of truth** lives in **Blood** (`bindings/blood/packages/components` — 82/82 components and the single live gallery), while **Rune** (`bindings/rune`) and **GPUI** (`bindings/gpui`) ship thin generated facades backed by Blood through the standalone [`Porabuild/blood-bridge`](https://github.com/Porabuild/blood-bridge) (`v0.2.1`) runtime and `blood-bindgen` code generator:

| Layer / Binding | Location | Role / Runtime | Packages / Crates |
| --- | --- | --- | --- |
| **Blood (Canonical Core)** | [`bindings/blood`](bindings/blood) | Single 82/82 component source & canonical gallery · Blood 0.0.28 (`ui`, `ui.app`, `ui.web`) | `poraui.core`, `poraui.theme`, `poraui`, `poraui.bridge`, `poraui.studio_demo`, `poraui.scene`, `poraui.capture`, `poraui.terminal` |
| **`blood-bridge` + `blood-bindgen`** | [`Porabuild/blood-bridge`](https://github.com/Porabuild/blood-bridge) (`v0.2.1`) | Standalone generic Blood-to-native FFI runtime, `HostVTable`, dual-tier GPU/POD renderer & schema codegen (zero PoraUI references) | `blood_bridge`, `blood-bridge`, `blood-bridge-rune`, `blood-bridge-gpui`, `blood-bindgen` |
| **Rune** | [`bindings/rune`](bindings/rune) | Thin generated 82/82 Blood-backed facade · Rust 1.101 (`anomalyco/rune`) | `poraui-rune` |
| **GPUI** | [`bindings/gpui`](bindings/gpui) | Thin generated 82/82 Blood-backed facade · Rust 1.101 (`gpui = "=0.3.0"`) | `poraui-gpui-core`, `poraui-gpui-theme`, `poraui-gpui-components`, `poraui-gpui` |

## Install

PoraUI is not on a package registry, so install it from Git. All three framework bindings share a single unified release tag (`v0.4.0`), which keeps builds reproducible. The `v0.2.0` tag and older ones predate this layout and do not work with these paths. The [installation page](https://porabuild.com/poraui/docs/getting-started/installation) has the same steps.

| Framework | Add | You need |
| --- | --- | --- |
| [Blood](#blood) | `poraui` | Blood 0.0.28 |
| [Rune](#rune) | `poraui-rune` | Rust 1.101 and the [bridge library](#bridge-library-for-rune-and-gpui) |
| [GPUI](#gpui) | `poraui-gpui` | Rust 1.101 and the [bridge library](#bridge-library-for-rune-and-gpui) |

### Blood

Install the [Blood 0.0.28 toolchain](https://github.com/anomalyco/blood/releases/tag/v0.0.28), then save this as `package.blood`:

```blood
Package {
    name: "sample_button"
    entry: "sample_button.main"
    deps: [
        Dep { name: "ui", source: .Blood, allow_ffi: true, allow_callbacks: ["blood_ui_live_relayout_cb"] }
        Dep { name: "ui.app", source: .Blood, allow_ffi: true }
        Dep { name: "poraui.core", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.4.0", path: "bindings/blood/packages/core" } }
        Dep { name: "poraui.theme", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.4.0", path: "bindings/blood/packages/theme" } }
        Dep { name: "poraui", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.4.0", path: "bindings/blood/packages/components" } }
    ]
}
```

Add the matching `main.blood` from the [Blood README](bindings/blood/README.md#install), then run:

```sh
blood pkg lock
blood load .
blood check
blood run
```

Commit the generated `package.lock` to pin the resolved sources.

### Rune

```toml
[dependencies]
poraui-rune = { git = "https://github.com/Porabuild/PoraUI.git", tag = "v0.4.0" }
```

The crate re-exports the matching `rune` version, so you do not add Rune separately. Fetch the prebuilt [bridge library](#bridge-library-for-rune-and-gpui) once, call `PoraSurface::open_default(...)`, and follow the [Rune README](bindings/rune/README.md#install) for a first program.

For pure-Rust tokens/core only (no cdylib required), use `default-features = false, features = ["theme"]` or `["core"]`.

### GPUI

```toml
[dependencies]
poraui-gpui = { git = "https://github.com/Porabuild/PoraUI.git", tag = "v0.4.0" }
```

The crate re-exports `gpui` 0.3 and opens the platform window for you. Fetch the prebuilt [bridge library](#bridge-library-for-rune-and-gpui) once, call `PoraGpuiView::open_default(...)`, and follow the [GPUI README](bindings/gpui/README.md#install) for a first program.

For pure-Rust tokens/core only (no cdylib required), use `default-features = false, features = ["theme"]` or `["core"]`.

### Bridge library for Rune and GPUI

For Mode B widgets without installing the Blood compiler, fetch the SHA-256-verified prebuilt `poraui_bridge` cdylib matching `v0.4.0` into your version-pinned local cache (`%LOCALAPPDATA%\poraui\v0.4.0`, `~/Library/Caches/poraui/v0.4.0`, or `~/.cache/poraui/v0.4.0`). Blood apps skip this step:

```sh
python3 scripts/fetch_runtime.py --version 0.4.0
```

`open_default(...)` searches `PORAUI_BRIDGE_LIB`, `BLOOD_BRIDGE_PORAUI_LIB`, `<exe_dir>`, and the version-pinned local cache, then verifies the `OP_PROTOCOL_INFO` schema and version handshake.

To build the bridge library from source instead (requires the Blood 0.0.28 toolchain):

```sh
git clone https://github.com/Porabuild/PoraUI
cd PoraUI
git checkout v0.4.0
cd bindings/blood
blood pkg fetch
blood load .
blood build poraui.bridge --emit cdylib --release --rt-prefix blood_bridge -o poraui_bridge.dll
```

Use `libporaui_bridge.dylib` on macOS and `libporaui_bridge.so` on Linux.

## Two Execution Modes (Mode A + Mode B)

- **Mode A (Whole-Module Embed)**: Mount any Blood `ui.App<Msg>` cdylib inside Rune or GPUI as a fast compiled backend + canonical UI driver over typed binary RPCs, semantic events, and native `NativeSlot` portals (`bindings/blood/packages/studio_demo`).
- **Mode B (Individual 82/82 PoraUI Widgets)**: Compose any of PoraUI's 82 catalog components (plus `Text`, `Heading`, `Code`) via typed `blood-bindgen` builders over the `BWT1` binary widget-tree protocol (`bindings/blood/packages/poraui_bridge` + `core/poraui-protocol`), with `OP_PROTOCOL_INFO` handshake checks, automatic `open_default()` discovery, window-root overlay portals (`rune::OverlayTarget` / `gpui::deferred`), and intrinsic base-layer layout measurement.

## Default theme

PoraUI defaults to **Gallery White with Pora Crimson** (matching the 8-pointed red star-flower brand), with a matching dark obsidian mode and **Poracode** indigo built in as a first-class preset:

- **Light (default):** `#f7f6f5` canvas, `#ffffff` surface, `#18181b` foreground, `#be1835` Pora Crimson accent (`#ffffff` on-accent).
- **Dark:** obsidian canvas & surface, `#fafafa` foreground, `#d91e3e` Pora Crimson accent (`#ffffff` on-accent).
- **Poracode preset:** `#5f6cd9` (light) / `#8892ef` (dark).

## Quick checks

For first-time Blood host prerequisites (Xcode Command Line Tools on macOS, Visual Studio Build Tools + LLVM on Windows, or distro packages + `wgpu-native 29.0.1.1` via `python3 bindings/blood/scripts/linux/setup.py` on Linux), see [`bindings/blood/docs/platforms.md`](bindings/blood/docs/platforms.md).

```sh
# Reference, extraction, unified version, and baseline guards
python3 scripts/check_brand_guard.py
python3 scripts/check_bridge_firewall.py
python3 scripts/check_versions.py
python3 scripts/check_baselines.py
python3 -m unittest discover -s scripts -p "test_*.py" -v

# Blood canonical core & gallery (Blood 0.0.28)
(cd bindings/blood && blood pkg fetch && blood load . && blood check && blood lint && blood test --guard)

# Rune binding (Rust 1.101)
(cd bindings/rune && cargo fmt --all -- --check && cargo clippy --all-targets --all-features -- -D warnings && cargo test --all-targets --all-features -- --test-threads=1)

# GPUI binding (Rust 1.101)
(cd bindings/gpui && cargo fmt --all -- --check && cargo clippy --workspace --all-targets -- -D warnings && cargo test --workspace -- --test-threads=1)

# Clean-room Cargo consumer install checks (Rune + GPUI)
python3 scripts/check_rust_consumers.py --target all
```

## Screenshot baselines

Approved PoraUI visual baselines live under [`baselines/`](baselines) and are verified by `scripts/check_baselines.py`.

## License

[Apache-2.0](LICENSE). See [NOTICE](NOTICE) for full third-party attribution and license notices.
