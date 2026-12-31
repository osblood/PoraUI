# PoraUI v0.4.0

Upgrades PoraUI to Blood 0.0.28 and Porabuild/blood-bridge v0.2.1 (C-ABI v2), ports 24 of 25 Poracode production fixes across components, Lucide icons (245 → 368), headless capture, and a reusable gallery-free WebAssembly runtime with local frost and shadow punch-out (deferring only 009 semantic subroles on Blood 0.0.28), and aligns Windows D3D12 WARP and Linux Vulkan fast-path shaders with Blood 0.0.28 exterior-only shadows.

## Upgrade Summary

- **Version:** `v0.3.0` → `v0.4.0` ([compare](https://github.com/Porabuild/PoraUI/compare/v0.3.0...v0.4.0))
- **Blood toolchain:** `0.0.25` → `0.0.28` (update `workspace.blood` toolchain)
- **Package manifests (`package.blood`):** Update `tag: "v0.3.0"` → `tag: "v0.4.0"` for all `poraui*` Git dependencies. Manifest changes: `poraui.bridge` (added deps: `Dep { name: "blood_bridge", source: .Git { url: "https://github.com/Porabuild/blood-bridge.git", tag: "v0.2.1", path: "blood/bridge" }, allow_ffi: true }`; removed deps: `Dep { name: "blood_bridge", source: .Git { url: "https://github.com/Porabuild/blood-bridge.git", tag: "v0.1.2", path: "blood/bridge" }, allow_ffi: true }`); `poraui.studio_demo` (added deps: `Dep { name: "blood_bridge", source: .Git { url: "https://github.com/Porabuild/blood-bridge.git", tag: "v0.2.1", path: "blood/bridge" }, allow_ffi: true }`; removed deps: `Dep { name: "blood_bridge", source: .Git { url: "https://github.com/Porabuild/blood-bridge.git", tag: "v0.1.2", path: "blood/bridge" }, allow_ffi: true }`); `poraui.terminal` (added deps: `Dep { name: "vt", source: .Blood }`); added grants: `Grant { source: .Blood, via: ["ui.terminal", "http", "schedule"], caps: [.Clock] }`, `Grant { source: .Blood, via: ["ui.terminal", "http", "tls"], caps: [.Fs] }`, `Grant { source: .Blood, via: ["ui.terminal", "http", "tls.io"], caps: [.Fs, .Net] }`, `Grant { source: .Blood, via: ["ui.terminal", "http"], caps: [.Clock, .Fs, .Net, .Process, .Random, .Scheduler] }`, `Grant { source: .Blood, via: ["ui.terminal", "pty"], allow_ffi: true }`; removed grants: `Grant { via: ["ui.terminal", "http", "schedule"], caps: [.Clock] }`, `Grant { via: ["ui.terminal", "http", "tls"], caps: [.Fs] }`, `Grant { via: ["ui.terminal", "http", "tls.io"], caps: [.Fs, .Net] }`, `Grant { via: ["ui.terminal", "http"], caps: [.Clock, .Fs, .Net, .Process, .Random, .Scheduler] }`, `Grant { via: ["ui.terminal", "pty"], allow_ffi: true }`.
- **Public API delta:** `140` breaking, `20` added, `21` non-breaking changes.

## Breaking Changes

- **Blood 0.0.28 toolchain & workspace grants:** Upgraded the pinned Blood toolchain from `0.0.25` to `0.0.28`, added `source: .Blood` to every root `Grant` in `workspace.blood` (required by Blood `0.0.27+`), and added direct `vt` and `ui.doc` package dependencies where referenced (`poraui.terminal`, `gallery`). **Migration:** Install Blood `0.0.28`, update `workspace.blood` to `toolchain: "0.0.28"`, add `source: .Blood` to root `Grant` entries, declare direct `vt` / `ui.doc` dependencies where used, and run `blood pkg lock`.
- **`poraui.TextAreaState.range`:** Updated `poraui.TextAreaState.range` from removed `ui.FieldSelection` to `ui.doc.Selection` for Blood `0.0.26+` compatibility. **Migration:** Replace `ui.FieldSelection` references with `ui.doc.Selection`.
- **Blood 0.0.28 std.Storable bounds:** Added `std.Storable` bounds on `Msg` (`checkbox_group`, `switch_group`, `input`, `search_field`, `list_box`, `table`, `number_field`) and `A` (`poraui.capture.command`, `command_sized`, `command_themed`) required by Blood `0.0.28`'s borrow/ownership checker. **Migration:** Ensure generic message and app types passed to these functions satisfy `std.Storable`.
- **poraui.bridge / poraui.studio_demo / Porabuild/blood-bridge v0.2.1 (C-ABI v2):** Upgraded `Porabuild/blood-bridge` from `v0.1.2` to `v0.2.1` across `poraui.bridge` and `poraui.studio_demo` (C-ABI v1 23 exports → C-ABI v2 25 exports adding `blood_bridge_schema_fingerprint` and `blood_bridge_read_reply`, `now_ns` in `blood_bridge_dispatch_rpc`, `RPC_UNKNOWN_OP`/`RPC_BAD_REQUEST`/`RPC_NO_SESSION` sentinels, and 12-word `read_a11y` nodes), replacing Python `tools/blood-bindgen` with the prebuilt Blood-native `blood-bindgen` CLI (`blood/bindgen`) and generating `exports_gen.blood` via `--exports-out`. Downstream `blood-bridge` v0.2.x API breaks also apply (`BridgeError` variants, `BridgeHeader`/`A11yNode` fields, `Frame::popup_at` replacing `Frame::overlay_bounds`, and `read_reply` replacing `BridgeHost.copy_rpc_reply`). Patch `v0.2.1` also fixes dual-pass `TextMeasureCache` spring oscillation, `FLAG_IME_CANCEL` propagation, and split-view `bridge_edit` field-ID routing. **Migration:** Pin `Porabuild/blood-bridge` at `tag: "v0.2.1"`, fetch the matching `poraui_bridge` cdylib with `python3 scripts/fetch_runtime.py --version 0.4.0`, pass `now_ns` to `BridgeTransport::dispatch_rpc` / `blood_bridge_dispatch_rpc`, handle the new `BridgeError` variants, use `Frame::popup_at` instead of `Frame::overlay_bounds`, and use `read_reply` instead of `BridgeHost.copy_rpc_reply`.
- **poraui-rune PoraSurface v0.2.0 API:** Removed `PoraSurface::rpc_with_tx`, `PoraSurface::handle_pointer`, and `PoraSurface::last_clipboard_write` following `blood-bridge-rune` `v0.2.0`, and updated `blood_bridge_rune::attach_bridge_input` to take `key: &str` as its second argument. **Migration:** Use `PoraSurface::with_session` / `commit_with_tx` instead of `rpc_with_tx`, `dispatch_input` instead of `handle_pointer`, `take_clipboard` (for `tx: None` calls; `Some(tx)` calls auto-sync to `tx.copy(...)`) instead of `last_clipboard_write`, and pass a stable `key` to `blood_bridge_rune::attach_bridge_input`.
- **`poraui.theme.IconName`:** Expanded `poraui.theme.IconName` from `245` to `368` embedded Lucide symbols (`poraui.theme.ICON_COUNT = 368`, `poraui.theme.LUCIDE_VERSION = "1.31.0+1.94.0"`) by adding 123 Lucide `1.94.0` control icons (alphabetical enum order shifted numeric indices). **Migration:** Update exhaustive `match` expressions over `poraui.theme.IconName` to cover the new variants (or include a wildcard arm), and key icons by variant name or `poraui.theme.IconName.parse` rather than hardcoded numeric indices.
- **Icon & tooltip trailing defaulted parameters:** Added trailing defaulted parameters to `poraui.paint_icon`, `poraui.paint_icon_rotated`, `poraui.pora_icon`, `poraui.pora_icon_rotated`, and `poraui.raster_icon` (`stroke_width`, `tile`, `ground`, `degrees`) and to `poraui.tooltip` (`metrics: poraui.TooltipMetrics`). **Migration:** Existing direct call sites remain source-compatible without edits; update any function-pointer type annotations or wrapper signatures referencing these functions to include the new trailing parameters.

## New

- **Range Slider:** Select an interval with two independently draggable thumbs, keyboard navigation, RTL support and a configurable minimum distance. Originally contributed by @FarazGolshahii in [#7](https://github.com/Porabuild/PoraUI/pull/7).
- **Generated C-ABI v2 exports & poraui-rune / poraui-gpui v0.2.0 capabilities:** Added `module` blocks to `studio_demo_schema.json` and `poraui_widgets_schema.json`, generating `exports_gen.blood` via `blood-bindgen --exports-out`, verifying `SCHEMA_FINGERPRINT` in `verify_bridge_protocol`, and exposing `with_session`, `reload`, `restart`, `is_lost`, `HotReload`, `BackgroundCall`, `A11yAction`/`A11yNode`/`A11yRole`, `check_schema`, and `SCHEMA_FINGERPRINT` across `poraui-rune` and `poraui-gpui`.
- **Component sizing, panel geometry, content surfaces & overlays:** Added defaulted sizing, layout, and overlay controls: `min_height` on `poraui.Button`/`poraui.Choice`/`poraui.Input` and `track_height` on `poraui.Choice`; `icon_gap`, `icon_size`, `inset`, and `poraui.DisabledButtonPaint` on `poraui.Button`; `display_scrim`, `fixed_height`, `full_viewport`, safe-area insets, `custom_header`, `header_gap`, and `elevation` on `poraui.Panel`; `elevation` and `viewport_inset` on `poraui.Popover` plus `poraui.TooltipMetrics`; `poraui.InlineAlert` / `poraui.inline_alert`, `poraui.EmptyLayout` / `poraui.empty_state_with_frame`, `poraui.text_area_with_hint`, `poraui.text_area_with_events`, `poraui.DisclosureNames` / `poraui.combo_box_named`, and `poraui.action_toast`.
- **Icons & headless capture APIs:** Added smooth quadratic SVG path compilation (`T`/`t`) in `bindings/blood/scripts/sync_lucide.py`, pre-rasterized `poraui.IconTile` texture reuse and single-pass `ground` icon opacity, programmatic capture font registration (`poraui.capture.Face` and `poraui.capture.Options.faces`), and explicit readback conversion (`poraui.capture.ReadbackEncoding`, `poraui.capture.readback_encoding`, `poraui.capture.to_straight_rgba`).
- **Reusable WebAssembly runtime, text atlas & local frost:** Split `bindings/blood/scripts/build_wasm.py` into a reusable, gallery-free runtime (`bindings/blood/scripts/wasm_runtime.py` and `bindings/blood/scripts/wasm_render.py`) with opt-in gallery hooks; added `Intl.Segmenter` grapheme paragraph wrapping and `trimCap` baseline snapping, `withFonts`/`cssFont`/`fontGeneration` and `letterSpacing`/`tabularDigits` retained text atlas invalidation, `displayScrim` alpha preservation, `syncLocalFrost` (`--blood-local-frost`), and translucent frosted-panel interior shadow punch-out (`frostPunchPipeline` on WebGPU and `destination-out` on Canvas 2D).

## Changed

- **Blood 0.0.28 native & WebAssembly host adapters:** Updated `build_wasm.py` and `wasm_triangles.py` for `ui.web` `0.0.28` (`callExport` trap retirement, offscreen `linearFormat` + `presentPipeline` resolve with `encodePass`/`encodeLayers` and `BINDING.targetPx`, `onUserFocus` focus-mode sync, and upstream gradient-stop decoding) and updated Linux/Windows C and shader adapters for `UiImeBuf` (`s->ime_preedit.len`, `PORAUI_MAX_VALUE_EDIT_CAP = 1024u`), `frag_pt(in.pos.xy)`, and `d3d12_win.c` anchors.
- **poraui.button / poraui.close_button:** Borrowed accessible button names as `view str` inside `button_with_target` and `poraui.close_button`, eliminating per-frame heap clones on long button labels.

## Fixed

- **`poraui.terminal`:** Migrated `poraui.terminal.palette` from removed `ui.terminal.Srgb` to `vt.Rgb`.
- **`bindings/blood/scripts/build_wasm.py`:** Scoped `window` keydown forwarding of `ArrowDown`/`ArrowUp`/`Enter` to inputs inside `#surface` so host-page controls outside an embedded container are not hijacked, and preserved `fromTab` text selection when `trapModalTab` cycles focus inside modals.
- **`bindings/blood/scripts/release_notes.py`:** Normalized Blood `0.0.28`'s newly namespace-qualified `pub fn`/`pub const` map signatures during `diff_api` comparisons so unchanged declarations are not reported as breaking.
- **poraui.table / poraui.list_box:** Fixed `#31` where hovering one `poraui.table` row highlighted every row simultaneously: scoped `inherit_hover` to non-table rows (`!is_table`), moved focused table row styling onto the clickable `stack_ix` node beneath `inset_focus_ring`, and omitted hover/press backgrounds on non-selectable (`SelectionMode.None`) rows.
- **`poraui.input`:** Switched clearable `poraui.input` frame transitions to `.Snap` so field bounds and trailing clear-button padding update atomically on the first empty frame.
- **`poraui.capture`:** Unpremultiplied translucent `BGRA8Unorm_sRGB` GPU readbacks in linear space before PNG encoding via `poraui.capture.to_straight_rgba` while keeping opaque pixels bit-for-bit identical.
- **Windows D3D12 & Linux Vulkan fast-path shaders:** Aligned `bindings/blood/scripts/windows/{panel.hlsl,solid_vertex.hlsl,solid_fragment.hlsl}` and `bindings/blood/scripts/linux/{solid_vertex.wgsl,solid_fragment.wgsl}` with Blood `0.0.28`'s exterior-only shadow contract (`fill_cov < 1.0`, `(1.0 - coverage)`), fixing the `overlays` opacity-fade replay regression (`102/180` Windows D3D12 WARP and `78/180` Linux Vulkan frames).

## Public API Diff (`v0.3.0` → `v0.4.0`)

### Breaking (140)

- `poraui.TextAreaState.range`: signature changed `pub fn TextAreaState.range(s: TextAreaState) -> ui.FieldSelection` → `pub fn poraui.TextAreaState.range(s: TextAreaState) -> ui.doc.Selection`
- `poraui.capture.command`: signature changed `pub fn command<A: ui.App<Msg>, Msg: std.Clone + std.Storable>(title: str, initial: Size, scenes: [str], create: (Options) -> A) -> u8 needs { ui.WindowHost, std.sys.Fs, std.sys.Env, std.sys.Process, std.sys.Stdio }` → `pub fn poraui.capture.command<A: ui.App<Msg> + std.Storable, Msg: std.Clone + std.Storable>(title: str, initial: Size, scenes: [str], create: (Options) -> A) -> u8 needs { ui.WindowHost, std.sys.Fs, std.sys.Env, std.sys.Process, std.sys.Stdio }`
- `poraui.capture.command_sized`: signature changed `pub fn command_sized<A: ui.App<Msg>, Msg: std.Clone + std.Storable>(title: str, scenes: [str], dimensions: (str) -> Size, create: (Options) -> A) -> u8 needs { ui.WindowHost, std.sys.Fs, std.sys.Env, std.sys.Process, std.sys.Stdio }` → `pub fn poraui.capture.command_sized<A: ui.App<Msg> + std.Storable, Msg: std.Clone + std.Storable>(title: str, scenes: [str], dimensions: (str) -> Size, create: (Options) -> A) -> u8 needs { ui.WindowHost, std.sys.Fs, std.sys.Env, std.sys.Process, std.sys.Stdio }`
- `poraui.capture.command_themed`: signature changed `pub fn command_themed<A: ui.App<Msg>, Msg: std.Clone + std.Storable>(title: str, scenes: [str], dimensions: (str) -> Size, appearance: (A) -> Option<bool>, create: (Options) -> A) -> u8 needs { ui.WindowHost, std.sys.Fs, std.sys.Env, std.sys.Process, std.sys.Stdio }` → `pub fn poraui.capture.command_themed<A: ui.App<Msg> + std.Storable, Msg: std.Clone + std.Storable>(title: str, scenes: [str], dimensions: (str) -> Size, appearance: (A) -> Option<bool>, create: (Options) -> A) -> u8 needs { ui.WindowHost, std.sys.Fs, std.sys.Env, std.sys.Process, std.sys.Stdio }`
- `poraui.checkbox_group`: signature changed `pub fn checkbox_group<Msg>(mut v: ui.View<Msg>, key: str, items: [Item], selected: poraui.core.SelectedKeys, t: poraui.theme.Theme, spec: Choice, send: (u64) -> Msg)` → `pub fn poraui.checkbox_group<Msg: std.Storable>(mut v: ui.View<Msg>, key: str, items: [Item], selected: poraui.core.SelectedKeys, t: poraui.theme.Theme, spec: Choice, send: (u64) -> Msg)`
- `poraui.input`: signature changed `pub fn input<Msg>(mut v: ui.View<Msg>, key: str, hint: str, value: str, t: poraui.theme.Theme, spec: Input, send: (move str) -> Msg)` → `pub fn poraui.input<Msg: std.Storable>(mut v: ui.View<Msg>, key: str, hint: str, value: str, t: poraui.theme.Theme, spec: Input, send: (move str) -> Msg)`
- `poraui.list_box`: signature changed `pub fn list_box<Msg: std.Clone>(mut v: ui.View<Msg>, key: str, c: Collection, t: poraui.theme.Theme, spec: ListBox, send: (ListEvent) -> Msg)` → `pub fn poraui.list_box<Msg: std.Clone + std.Storable>(mut v: ui.View<Msg>, key: str, c: Collection, t: poraui.theme.Theme, spec: ListBox, send: (ListEvent) -> Msg)`
- `poraui.number_field`: signature changed `pub fn number_field<Msg>(mut v: ui.View<Msg>, key: str, name: str, s: NumberFieldState, t: poraui.theme.Theme, spec: Input, send: (move NumberEvent) -> Msg)` → `pub fn poraui.number_field<Msg: std.Storable>(mut v: ui.View<Msg>, key: str, name: str, s: NumberFieldState, t: poraui.theme.Theme, spec: Input, send: (move NumberEvent) -> Msg)`
- `poraui.paint_icon`: signature changed `pub fn paint_icon(mut ctx: ui.canvas.Ctx, name: poraui.theme.IconName, size: f32, tint: poraui.core.RgbaColor)` → `pub fn poraui.paint_icon(mut ctx: ui.canvas.Ctx, name: poraui.theme.IconName, size: f32, tint: poraui.core.RgbaColor, stroke_width: f32 = 2.0, ground: Option<poraui.core.RgbaColor> = .None)`
- `poraui.paint_icon_rotated`: signature changed `pub fn paint_icon_rotated(mut ctx: ui.canvas.Ctx, name: poraui.theme.IconName, size: f32, tint: poraui.core.RgbaColor, degrees: f32)` → `pub fn poraui.paint_icon_rotated(mut ctx: ui.canvas.Ctx, name: poraui.theme.IconName, size: f32, tint: poraui.core.RgbaColor, degrees: f32, stroke_width: f32 = 2.0, ground: Option<poraui.core.RgbaColor> = .None)`
- `poraui.pora_icon`: signature changed `pub fn pora_icon<Msg>(mut v: ui.View<Msg>, key: str, name: poraui.theme.IconName, size: f32, tint: poraui.core.RgbaColor, label: str)` → `pub fn poraui.pora_icon<Msg>(mut v: ui.View<Msg>, key: str, name: poraui.theme.IconName, size: f32, tint: poraui.core.RgbaColor, label: str, stroke_width: f32 = 2.0, tile: Option<IconTile> = .None, ground: Option<poraui.core.RgbaColor> = .None)`
- `poraui.pora_icon_rotated`: signature changed `pub fn pora_icon_rotated<Msg>(mut v: ui.View<Msg>, key: str, name: poraui.theme.IconName, size: f32, tint: poraui.core.RgbaColor, degrees: f32, label: str)` → `pub fn poraui.pora_icon_rotated<Msg>(mut v: ui.View<Msg>, key: str, name: poraui.theme.IconName, size: f32, tint: poraui.core.RgbaColor, degrees: f32, label: str, stroke_width: f32 = 2.0, tile: Option<IconTile> = .None, ground: Option<poraui.core.RgbaColor> = .None)`
- `poraui.raster_icon`: signature changed `pub fn raster_icon(name: poraui.theme.IconName, side_px: u64, tint: poraui.core.RgbaColor) -> svg.Surface fails { svg.Error }` → `pub fn poraui.raster_icon(name: poraui.theme.IconName, side_px: u64, tint: poraui.core.RgbaColor, stroke_width: f32 = 2.0, degrees: f32 = 0.0) -> svg.Surface fails { svg.Error }`
- `poraui.search_field`: signature changed `pub fn search_field<Msg>(mut v: ui.View<Msg>, key: str, hint: str, value: str, t: poraui.theme.Theme, spec: Input, send: (move str) -> Msg)` → `pub fn poraui.search_field<Msg: std.Storable>(mut v: ui.View<Msg>, key: str, hint: str, value: str, t: poraui.theme.Theme, spec: Input, send: (move str) -> Msg)`
- `poraui.switch_group`: signature changed `pub fn switch_group<Msg>(mut v: ui.View<Msg>, key: str, items: [Item], selected: poraui.core.SelectedKeys, t: poraui.theme.Theme, spec: SwitchGroup, send: (u64) -> Msg)` → `pub fn poraui.switch_group<Msg: std.Storable>(mut v: ui.View<Msg>, key: str, items: [Item], selected: poraui.core.SelectedKeys, t: poraui.theme.Theme, spec: SwitchGroup, send: (u64) -> Msg)`
- `poraui.table`: signature changed `pub fn table<Msg: std.Clone>(mut v: ui.View<Msg>, key: str, c: Collection, columns: [TableColumn], t: poraui.theme.Theme, spec: ListBox, send: (ListEvent) -> Msg)` → `pub fn poraui.table<Msg: std.Clone + std.Storable>(mut v: ui.View<Msg>, key: str, c: Collection, columns: [TableColumn], t: poraui.theme.Theme, spec: ListBox, send: (ListEvent) -> Msg)`
- `poraui.theme.IconName`: added variant `AppWindow` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `ArchiveRestore` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `ArrowDownNarrowWide` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `ArrowDownUp` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `ArrowRightLeft` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `ArrowUpCircle` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `ArrowUpFromLine` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `ArrowUpNarrowWide` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `AudioLines` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Boxes` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Braces` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Brain` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `BrainCircuit` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Brush` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Building2` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Cable` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `CalendarClock` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `CameraOff` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `CaseSensitive` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `ChartNoAxesColumn` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `ChevronsDownUp` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `CircleCheckBig` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `CircleDashed` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `CirclePause` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `CirclePlay` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `CircleSlash` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `CircleStop` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `CircleUserRound` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `ClipboardList` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `ClipboardPaste` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `ClipboardType` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Clock3` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Cog` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Coins` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Combine` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Cookie` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `CopyMinus` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `CornerDownRight` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `CornerLeftUp` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Crown` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Delete` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Eraser` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `FileCode2` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `FileDiff` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `FileEdit` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `FileMinus` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `FilePenLine` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `FileSymlink` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `FileUp` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Flame` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `FlaskConical` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `FolderGit2` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `FolderInput` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `FolderSearch` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `FolderX` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Gamepad2` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Gauge` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `GitBranchMinus` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `GitBranchPlus` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `GitFork` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `GitPullRequestClosed` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `GitPullRequestDraft` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Globe2` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Hammer` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `HeartHandshake` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Hourglass` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `ImageOff` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Images` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Import` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `KeyRound` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `LayoutTemplate` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `LifeBuoy` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `ListTree` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Megaphone` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `MessageCircleQuestion` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `MessageSquareOff` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `MessageSquarePlus` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `MessageSquareText` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `MessagesSquare` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `MonitorCog` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `MonitorSmartphone` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `MonitorUp` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `MousePointer2` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `MousePointerSquareDashed` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `MoveUpRight` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Music2` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Network` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `NotebookPen` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `PanelLeftClose` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `PanelLeftOpen` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `PanelRightClose` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `PanelRightOpen` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `PanelsTopLeft` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `PencilOff` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `PictureInPicture2` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `PinOff` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Plug` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `PlugZap` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `PowerOff` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `QrCode` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Radio` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `SearchCode` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `SearchX` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `ShieldAlert` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `ShieldOff` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `SmilePlus` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Space` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Split` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Sprout` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `SquareArrowOutUpRight` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `SquareTerminal` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Store` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Target` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `TestTubeDiagonal` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `TextSelect` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Ungroup` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Unplug` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `UserRound` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `UsersRound` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Waypoints` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Webhook` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `Workflow` (update exhaustive `match` arms)
- `poraui.theme.IconName`: added variant `WrapText` (update exhaustive `match` arms)
- `poraui.tooltip`: signature changed `pub fn tooltip<Msg: std.Clone + std.Storable>(mut v: ui.View<Msg>, key: str, message: str, t: poraui.theme.Theme, spec: Popover, move dismiss: Msg)` → `pub fn poraui.tooltip<Msg: std.Clone + std.Storable>(mut v: ui.View<Msg>, key: str, message: str, t: poraui.theme.Theme, spec: Popover, move dismiss: Msg, metrics: TooltipMetrics = TooltipMetrics {})`

### Added (20)

- **poraui (16):** `poraui.DisabledButtonPaint`, `poraui.DisclosureNames`, `poraui.EmptyLayout`, `poraui.IconTile`, `poraui.InlineAlert`, `poraui.RangeSlider`, `poraui.RangeValue`, `poraui.RangeValue.clamped`, `poraui.TooltipMetrics`, `poraui.action_toast`, `poraui.combo_box_named`, `poraui.empty_state_with_frame`, `poraui.inline_alert`, `poraui.range_slider`, `poraui.text_area_with_events`, `poraui.text_area_with_hint`
- **poraui.capture (4):** `poraui.capture.Face`, `poraui.capture.ReadbackEncoding`, `poraui.capture.readback_encoding`, `poraui.capture.to_straight_rgba`

### Changed (Non-Breaking) (21)

- `poraui.Button`: added optional field `disabled_paint: DisabledButtonPaint = .Automatic`
- `poraui.Button`: added optional field `icon_gap: f32 = 8.0`
- `poraui.Button`: added optional field `icon_size: Option<f32> = .None`
- `poraui.Button`: added optional field `inset: Option<f32> = .None`
- `poraui.Button`: added optional field `min_height: f32 = 0.0`
- `poraui.Choice`: added optional field `min_height: f32 = 0.0`
- `poraui.Choice`: added optional field `track_height: f32 = 0.0`
- `poraui.Input`: added optional field `min_height: f32 = 0.0`
- `poraui.Panel`: added optional field `custom_header: bool = false`
- `poraui.Panel`: added optional field `display_scrim: bool = false`
- `poraui.Panel`: added optional field `elevation: Option<poraui.theme.Elevation> = .None`
- `poraui.Panel`: added optional field `fixed_height: bool = false`
- `poraui.Panel`: added optional field `full_viewport: bool = false`
- `poraui.Panel`: added optional field `header_gap: f32 = 8.0`
- `poraui.Panel`: added optional field `safe_bottom: f32 = 0.0`
- `poraui.Panel`: added optional field `safe_left: f32 = 0.0`
- `poraui.Panel`: added optional field `safe_right: f32 = 0.0`
- `poraui.Panel`: added optional field `safe_top: f32 = 0.0`
- `poraui.Popover`: added optional field `elevation: Option<poraui.theme.Elevation> = .None`
- `poraui.Popover`: added optional field `viewport_inset: f32 = 8.0`
- `poraui.capture.Options`: added optional field `faces: Vec<Face> = []`
