---
name: poraui-blood
description: Build and verify Blood desktop or WebAssembly views using PoraUI components, semantic themes, controlled input, Lucide icons and the headless harness.
---

# PoraUI

Use this skill when the app depends on `poraui` or the user requests PoraUI. The public namespace is `poraui`. Blood resolves qualified names without imports. Use the consumer's toolchain and lockfile. The reference targets 0.0.28.

## Establish the call shape

- Inspect `package.blood`. A typical app consumes `poraui.core`, `poraui.theme` and `poraui` from the same Git revision. The [manifest example](https://github.com/Porabuild/PoraUI#blood) includes the host callback grant.
- Read `blood map --sig --docs 'poraui.*'` and `blood show --docs poraui.Button` in the consumer workspace. The [short reference](https://porabuild.com/poraui/blood/llms.txt) indexes the components. The [full reference](https://porabuild.com/poraui/blood/llms-full.txt) includes complete apps.
- A minimal app keeps input state in the model and emits into the current view.

```blood
namespace sample_switch

@derive(Copy)
priv enum Msg { Act }
priv struct Model {
    theme: poraui.theme.Theme
    on: bool = false
}

priv fn draw(s: Model, mut v: ui.View<Msg>) {
    let t = s.theme
    poraui.page(mut v, "page", t) { mut v =>
        v.col("sample", ui.Box { w: .Fixed(360.0), gap: 12.0, align: .Center }) { mut v =>
            poraui.switch(mut v, "lights", "Studio lights", s.on, t, poraui.Choice { color: .Success }, Msg.Act)
        }
    }
}

priv fn on(mut s: Model, move msg: Msg, mut _cmds: ui.Cmds<Msg>) {
    match msg { .Act => s.on = !s.on }
}

/// Open this example.
pub fn main() -> u8 {
    provide { ui.WindowHost } {
        let model = Model { theme: poraui.theme.Theme.skin(.Dark, .BloodRed) }
        ui.app.run("PoraUI", 560.0, 480.0, move model, draw, on)
    }
}
```

## Keep the app in control

Resolve `poraui.theme.ThemeDocument` on model changes. `poraui.core.Color` describes intent. `poraui.core.RgbaColor` is a linear pixel. Convert with `poraui.ink` when using a Blood style. For glyphs use `poraui.pora_icon` with any of the 368 named Lucide variants (or `poraui.pora_icon_rotated` / `poraui.paint_icon_rotated` for rotation, since Blood 0.0.28 sets `rotation_supported = false` in its GPU slab); optional trailing `stroke_width`, `tile: Option<poraui.IconTile>`, and `ground: Option<poraui.core.RgbaColor>` preserve single-pass opacity without double-alpha stroke crossings. Supply a real label on the action around a decorative icon.

The library exposes 82 components across seven families, including `poraui.toggle_button_group`, `poraui.disclosure_group`, `poraui.switch_group`, `poraui.empty_state`, and `poraui.calendar_year_picker` (plus `poraui.calendar_with_year_picker` and `poraui.range_calendar_with_year_picker`). `poraui.input_otp` defaults to `000 - 000` grouping for 6 digits (`poraui.input_otp_grouped` customizes group size). Standalone `poraui.disclosure` defaults to a 36pt capsule pill trigger (`plain: true` opts out). `poraui.progress_bar`, `poraui.meter`, and `poraui.progress_circle` support `disabled: true`.

In RTL layouts, Blood 0.0.28 `ui.directed_slot` mirrors leaf `Style.pad` automatically but does NOT mirror `CornerRadii`, container `Box.pad`, or explicit `text_align` (**U5**); keep logical insets on leaves and flip `CornerRadii`, explicit `text_align`, horizontal arrow keys, icon rotation, and container `Box.pad` explicitly.

In v0.1.4–v0.1.6, `poraui.alert_with_action` adds an inline right-aligned action slot inside `poraui.Alert` cards, `poraui.Alert` `radius` is `Option<f32> = .None` (defaults to `t.capped(t.radius * 3.0)`), `poraui.Card` `clip: bool = false` allows rounded child clipping, `poraui.accordion_with_focus` adds ArrowDown/ArrowUp/Home/End roving focus, `poraui.CalendarYearPicker` `height` defaults to `224.0`, light-mode disabled `poraui.button` variants maintain readable contrast (`>= 3.5:1`), solid `button_group`/unselected `toggle_button_group`/`range_calendar` paint unified backing quads (zero 1px seams), `poraui.range_calendar` keeps 0pt dead hover gap between week rows, `poraui.list_box` separates non-table rows by `4pt`, horizontal `poraui.tabs` keeps identical height across pill and underline variants, `poraui.progress_circle` keeps its text readout steady during arc motion, `poraui.command_palette` renders a concentric rounded search bar, and `poraui.core.inter_advance_bytes` / `poraui.core.inter_advance_str` supply zero-alloc proportional Inter glyph advances for Wasm `InterText` and `NoHostText` fallbacks. Editable text fields intentionally omit `focus_for` (**U2**), and pointer dismissals use `poraui.OverlayState.dismiss_quiet`, `poraui.PickerEvent.Dismiss`, or `poraui.DateEvent.Dismiss` (**U1**). Known upstream Blood 0.0.28 limits **U1–U8** (including **U6**, `ui.kit.switch` rendering a dark thumb on crimson in light mode) are documented in `docs/agents/components.md`.

In v0.4.0, `Button` adds `{min_height, icon_gap, icon_size, inset, disabled_paint}` (`DisabledButtonPaint { Automatic, AsProvided }`) and zero-alloc `view str` accessible names; `Choice` adds `{min_height, track_height}`; `Input` adds `min_height` and `.Snap` clearable transitions; `text_area_with_hint` and `text_area_with_events` support composite hints and borrowed input preview; `DisclosureNames` / `combo_box_named`, `InlineAlert` / `inline_alert`, `EmptyLayout` / `empty_state_with_frame`, `action_toast`, `Panel.{display_scrim, fixed_height, full_viewport, safe_*, custom_header, header_gap, elevation}`, `Popover.{elevation, viewport_inset}`, and `TooltipMetrics` extend surfaces and overlays; `poraui.capture` adds `Face` / `Options.faces` and `to_straight_rgba` (`readback_encoding()`); and `scripts/wasm_runtime.py` + `scripts/wasm_render.py` ship a reusable gallery-free Wasm runtime with `displayScrim`, `Intl.Segmenter` paragraph layout, `withFonts`/`fontGeneration`, `letterSpacing`/`tabularDigits` tracking, `syncLocalFrost`, and frosted-overlay shadow punch-out.

Charts are `poraui.line_chart`, `poraui.area_chart`, `poraui.bar_chart`, `poraui.pie_chart`, `poraui.donut_chart`, `poraui.radar_chart`, `poraui.radial_chart` and `poraui.sparkline`. Build a `poraui.ChartData` when the data changes and keep it in the model beside a `poraui.ChartState`. Apply every `poraui.ChartEvent` with `s.chart.apply(event)`. Call `poraui.ChartData.update` to glide to new values. Pass `NaN` for a missing point. Series take theme colors by position, so keep their order stable and set `ChartSeries.color` only to express a status. Add units, axis titles, a fixed range or reference lines with `with_unit`, `with_titles`, `with_range` and `with_targets`. Charts shrink to their container. Pass `stretch: true` to fill it, `height: poraui.FILL` to fill a panel, and place side-by-side charts in `poraui.columns` rather than a row. `stack: .Sum` stacks bars or areas and `stack: .Share` stretches them to 100%. Use `curve: .Step` for prices and limits, and `dashed: true` on a `ChartSeries` for a forecast. For a gauge, pass one category to `poraui.radial_chart` with `sweep: 270.0` and set the full value with `with_range`. For bars, `horizontal: true` suits long names, `values: true` writes the numbers, and `line: true` on a `ChartSeries` draws it over the bars. `zoom: true` adds range selection to line, area and upright bar charts, and `.Zoom { from, to, glide: true }` sets the range from a button. Add a remark to a category with `with_notes`.

Use stable keys. Pass `move Msg` once, or a scoped factory when the control emits user input. For lists, keep `poraui.Collection` in the model. Call search on query edits and apply its events with the same command sink. A memo revision must cover configuration, callbacks and external row data.

Mount overlays after regular content inside a viewport stack. Record the trigger, call `poraui.OverlayState.show`, route keyboard dismissal through `poraui.OverlayState.dismiss`, and route pointer dismissal through `poraui.OverlayState.dismiss_quiet`. Keep URL opening, network effects and persistence in the application.

## Verify the result

Run a focused guard test. Exercise pointer, Tab, arrow navigation, Escape and disabled behavior as appropriate. For a visual change, inspect a native screenshot in both appearances. Use `poraui.scene.Harness` for layout and routing without OS capabilities. Add `poraui.capture` for GPU captures, scripts and video. Copy the [tested manifest](https://porabuild.com/poraui/blood/agent-files/installation.md) for your tier. Run `blood check`, `blood lint` and the app build before shipping.
