# PoraUI v0.3.0

First unified three-framework release aligning Blood, Rune, GPUI, and shared protocol crates on v0.3.0, backed by the extracted Porabuild/blood-bridge runtime (v0.1.2), prebuilt poraui_bridge cdylibs, automatic open_default() loading with OP_PROTOCOL_INFO handshake checks, and clean-room consumer verification.

## Upgrade Summary

- **Version:** `v0.2.0` → `v0.3.0` ([compare](https://github.com/Porabuild/PoraUI/compare/v0.2.0...v0.3.0))
- **Blood toolchain:** `0.0.25` (unchanged)
- **Package manifests (`package.blood`):** Pin all `poraui*` Git dependencies to `tag: "v0.3.0"` with `bindings/blood/…` paths, replacing a commit `rev` or `v0.2.0`. Manifest changes: added packages: `poraui`, `poraui.bridge`, `poraui.capture`, `poraui.core`, `poraui.core_ffi`, `poraui.scene`, `poraui.studio_demo`, `poraui.terminal`, `poraui.theme`.
- **Public API delta:** `1` breaking, `11` added, `0` non-breaking changes.

## Breaking Changes

- **`poraui.theme.Preset`:** Added the `Poracode` preset variant to `poraui.theme.Preset`. **Migration:** Update exhaustive `match` expressions over `poraui.theme.Preset` to handle `.Poracode`.
- **poraui_bridge / Porabuild/blood-bridge:** Consolidated PoraUI packages under the `poraui.*` namespace and extracted the generic runtime (`blood_bridge`, `blood-bridge`, `blood-bridge-rune`, `blood-bridge-gpui`, `blood-bindgen`) into standalone repository `Porabuild/blood-bridge` (`v0.1.2`). **Migration:** Pin `Porabuild/PoraUI` at `tag: "v0.3.0"` (Blood `package.blood` and Rust `Cargo.toml`) and fetch the matching `poraui_bridge` cdylib via `python3 scripts/fetch_runtime.py --version 0.3.0`. Projects referencing the extracted runtime directly should depend on `Porabuild/blood-bridge` at `tag = "v0.1.2"` using Blood package name `blood_bridge` (with `allow_ffi: true`).

## New

- **`poraui.core_ffi`:** Added `poraui.core_ffi` exporting canonical pure-core button metrics, civil-date math, selection stepping, and theme RGBA token vectors for cross-framework parity verification via `core/poraui-blood-compat`.
- **`poraui.bridge`:** Added Mode B `poraui.bridge` (`BWT1` 82/82 catalog lowering + 3 text primitives) and `poraui.studio_demo` (Mode A whole-module embed) packages wired to standalone `Porabuild/blood-bridge` (`v0.1.2`).
- **OP_PROTOCOL_INFO & open_default():** Added `OP_PROTOCOL_INFO` (`PUI1`) handshake verification to `poraui.bridge` and `core/poraui-protocol/src/runtime.rs`, plus `PoraSurface::open_default` / `open_verified` (`poraui-rune`) and `PoraGpuiView::open_default` / `open_verified` (`poraui-gpui`) for deterministic lookup across `PORAUI_BRIDGE_LIB`, `BLOOD_BRIDGE_PORAUI_LIB`, `<exe_dir>`, and the version-pinned local cache.
- **`scripts/fetch_runtime.py`:** Added a zero-dependency runtime installer that downloads and SHA-256-verifies prebuilt `poraui-bridge-{version}-{triple}.{dylib,dll,so}` release assets against `SHA256SUMS.txt`.
- **scripts/bump_release.py & scripts/check_versions.py:** Added a unified monorepo version bumper and CI drift guard covering all Blood packages, `BRIDGE_PROTOCOL_VERSION`, `core/poraui-*`, `bindings/rune`, `bindings/gpui`, install docs, and `Porabuild/blood-bridge` tag pins.
- **`scripts/check_rust_consumers.py`:** Added clean-room external Cargo consumer verification for both `poraui-rune` and `poraui-gpui` Git-tag installs (including live `open_default()` and `OP_PROTOCOL_INFO` checks).

## Changed

- **Unified versioning (Blood, Rune, GPUI):** Aligned `poraui-rune` (previously `0.20.3`), `poraui-gpui*` (previously `0.17.1`), `core/poraui-protocol`, `core/poraui-blood-compat`, and all Blood `poraui*` packages (previously `0.2.0`) on `0.3.0`. Release builds now emit and checksum 4-platform `poraui-bridge` cdylibs and `poraui_bridge.h` alongside the gallery binaries and `wasm32-web.tar.gz`.
- **`scripts/check_bridge_firewall.py`:** Converted the pre-extraction firewall into a post-extraction guard preventing re-vendoring of the 5 extracted `Porabuild/blood-bridge` directories.

## Fixed

- **`bindings/blood/scripts/docs.py`:** Scoped offline doc snippet verification to `packages/core`, `packages/theme`, and `packages/components` so `blood pkg lock --offline` does not attempt to resolve external Git dependencies from `poraui.bridge` or `poraui.studio_demo`.

## Public API Diff (`v0.2.0` → `v0.3.0`)

### Breaking (1)

- `poraui.theme.Preset`: added variant `Poracode` (update exhaustive `match` arms)

### Added (11)

- `poraui.core_ffi.main` — `pub fn main() -> u8`
- `poraui.core_ffi.poraui_core_abi_version` — `pub fn poraui_core_abi_version() -> u32`
- `poraui.core_ffi.poraui_core_button_fg_rgba` — `pub fn poraui_core_button_fg_rgba(dark: u32, preset_id: u32, variant_id: u32) -> u32`
- `poraui.core_ffi.poraui_core_button_fill_rgba` — `pub fn poraui_core_button_fill_rgba(dark: u32, preset_id: u32, variant_id: u32) -> u32`
- `poraui.core_ffi.poraui_core_button_height_px` — `pub fn poraui_core_button_height_px(size_id: u32) -> u32`
- `poraui.core_ffi.poraui_core_button_pad_x_px` — `pub fn poraui_core_button_pad_x_px(size_id: u32) -> u32`
- `poraui.core_ffi.poraui_core_date_add_days` — `pub fn poraui_core_date_add_days(year: i32, month: u32, day: u32, delta_days: i32) -> u32`
- `poraui.core_ffi.poraui_core_date_add_months` — `pub fn poraui_core_date_add_months(year: i32, month: u32, day: u32, delta_months: i32) -> u32`
- `poraui.core_ffi.poraui_core_date_ordinal` — `pub fn poraui_core_date_ordinal(year: i32, month: u32, day: u32) -> i64`
- `poraui.core_ffi.poraui_core_select_step` — `pub fn poraui_core_select_step(count: u32, disabled_mask: u64, current: u32, direction: u32, wrap: u32) -> u32`
- `poraui.core_ffi.poraui_core_theme_token_rgba` — `pub fn poraui_core_theme_token_rgba(dark: u32, preset_id: u32, token_id: u32) -> u32`
