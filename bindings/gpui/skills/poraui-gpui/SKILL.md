---
name: poraui-gpui
description: "PoraUI — native Rust/GPUI port of PoraUI. Use when building GPUI UIs with PoraUI: ThemeProvider, ThemeBuilder::components, named recipes, Buttons, forms, overlays, or reading crate docs. Keywords: PoraUI, poraui-gpui, GPUI, PoraUI, ThemeBuilder, recipe."
metadata:
  author: poraui-gpui
  source: https://github.com/Porabuild/PoraUI/blob/main/bindings/gpui/skills/poraui-gpui/SKILL.md
  version: "0.3.0"
---

# PoraUI Development Guide

PoraUI is a native Rust/GPUI port of **PoraUI**. Depend on the `poraui-gpui` facade. It re-exports GPUI at its root and the theme/component layers behind features.

This skill is for PoraUI only. Do not apply PoraUI v2 APIs, do not invent a CSS/`className` layer, and do not treat latest PoraUI docs as the contract. The pinned source of truth is this repository: implementations, tests, and `llms.txt`.

---

## CRITICAL: Theme-first appearance

**Put shared component appearance on the theme.** Do not copy height, padding, radius, text size, or semantic colours onto every call site.

| Shared look | One-off layout |
| --- | --- |
| `ThemeBuilder::components` defaults and named recipes | Instance `sx` for placement, width, flex |
| `Button::new(id).recipe("compact").recipe("muted")` | `Button::new(id).sx(\|el\| el.w(px(120.)))` |

Precedence, resolved **live** from the active `ThemeProvider` each frame (not captured when the builder is constructed):

1. Stock PoraUI defaults
2. `theme.components.*.defaults`
3. Named recipes in `.recipe("name")` order
4. Explicit component builders (`height`, `variant`, `panel_gap`, …)
5. Instance `sx`

Empty styles preserve stock PoraUI behaviour. A missing recipe name is a no-op, so switching back to `Theme::light()` / `Theme::dark()` restores stock presentation.

Do not invent Poratake-specific or app-specific field names in the library. App recipes are defined by the application on `ThemeBuilder::components`.

---

## Installation

This checkout pins Rust 1.101.0. Check the selected release's `rust-version`
when consuming the published crate. The facade re-exports official `gpui` and
`gpui_platform` at `=0.3.0`.

```toml
poraui-gpui = { git = "https://github.com/Porabuild/PoraUI.git", tag = "v0.3.0" }
```

Fetch the matching prebuilt `poraui_bridge` runtime cdylib for Mode B widgets:

```sh
python3 scripts/fetch_runtime.py --version 0.3.0
```

Use `poraui_gpui::actions!` for unit actions. Direct GPUI proc-macros such as
`#[gpui::test]` and `#[derive(IntoElement)]` require `gpui = "=0.3.0"` in
the invoking crate's dev-dependencies or dependencies, respectively.

```rust,no_run
use poraui_gpui::*;

struct MyRoot;

impl Render for MyRoot {
    fn render(&mut self, window: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        let root = div().size_full()
            .bg(cx.colors().background)
            .text_color(cx.colors().foreground)
            .child(Button::new("save").label("Save"));
        app_focus_root(root, window, cx)
    }
}

fn main() {
    application().with_assets(PoraUiGpuiAssets).run(|cx: &mut App| {
        poraui_gpui::init(cx); // ThemeProvider::init — registers light + dark
        // or ThemeProvider::init_with(custom, cx);
        cx.open_window(WindowOptions::default(), |_, cx| cx.new(|_| MyRoot))
            .detach_and_log_err(cx);
    });
}
```

`poraui_gpui::init` installs `ThemeProvider`. Rendering a themed component before that panics.

---

## ThemeProvider and the theme builder

```rust
use poraui_gpui::*;
use poraui_gpui::core::oklch;
use poraui_gpui::theme::snow;

fn apply_brand(cx: &mut App) {
    let brand = Theme::builder("brand", Theme::dark())
        .accent(oklch(0.55, 0.23, 295.0))
        .role(Color::Success, oklch(0.73, 0.19, 150.0), snow())
        .radius(px(6.)) // field_radius follows at 1.5×
        .build();
    set_theme(brand, cx);
}
```

Use `use_theme("dark", cx)` to activate a registered theme and handle the
returned `Result`. Use `toggle_light_dark(cx)` for a light/dark switch.

Read tokens with `ActiveTheme`: `cx.colors()`, `cx.role(Color::Accent)`, `cx.layout()`, `cx.components()`, `cx.theme()`.

Sparse JSON overrides exist behind the `serde` feature (`ThemeDocument`), including `ThemeDocument::components` for all 19 `ComponentThemes` families and `ThemeDocument::from_theme` export. Combine JSON recipes with Rust overrides via `ThemeBuilder::refine_components`.

---

## ComponentThemes and `.recipe()`

```rust
use poraui_gpui::*;

let components = ComponentThemes::default()
    .slider(ComponentTheme::new(SliderStyle::default().radius(px(9999.))))
    .switch(ComponentTheme::new(SwitchStyle::default().radius(px(9999.))))
    .select(
        ComponentTheme::new(SelectStyle::default().variant(FieldVariant::Secondary))
            .recipe(
                "compact",
                SelectStyle::default()
                    .height(px(28.))
                    .padding_x(px(8.))
                    .trigger_text_size(px(12.))
                    .row_height(px(28.))
                    .row_padding_x(px(8.))
                    .row_padding_y(px(2.))
                    .row_text_size(px(12.))
                    .panel_padding(px(4.)),
            ),
    )
    .menu(
        ComponentTheme::new(MenuStyle::default().panel_gap(px(0.)))
            .recipe(
                "compact",
                MenuStyle::default()
                    .row_height(px(28.))
                    .row_padding_x(px(8.))
                    .row_padding_y(px(2.))
                    .row_text_size(px(12.))
                    .row_gap(px(8.))
                    .panel_padding(px(4.)),
            )
            .recipe(
                "accent",
                MenuStyle::default()
                    .row_hover_bg(ComponentColor::Role(Color::Accent))
                    .row_hover_foreground(ComponentColor::RoleForeground(Color::Accent)),
            ),
    )
    .button(
        ComponentTheme::new(ButtonStyle::default())
            .recipe(
                "compact",
                ButtonStyle::default().style(|el| {
                    el.h(px(28.)).px(px(10.)).text_size(px(12.)).line_height(px(16.))
                }),
            )
            .recipe(
                "compact-icon",
                ButtonStyle::default().style(|el| el.size(px(28.)).p(px(0.))),
            )
            .recipe("muted", ButtonStyle::default().variant(Variant::Secondary))
            .recipe("danger", ButtonStyle::default().variant(Variant::Danger)),
    )
    .text_field(
        ComponentTheme::new(TextFieldStyle::default())
            .recipe("search", TextFieldStyle::default().height(px(32.)).text_size(px(13.)))
            .recipe("compact", TextFieldStyle::default().height(px(28.)).text_size(px(12.))),
    );

let app_theme = Theme::builder("app", Theme::light())
    .components(components)
    .build();
```

Pass `app_theme` to `set_theme(app_theme, cx)` after initialization.
Stack recipes in the order they should apply.

```rust
use poraui_gpui::*;

fn actions(items: Vec<MenuItem>) -> impl IntoElement {
    div()
        .child(Button::new("ok").label("OK").recipe("compact").recipe("muted"))
        .child(Menu::new("tray", items).recipe("compact").recipe("accent"))
}
```

### Current API and migration notes

- Use `anim::hover_fade(el, id, spec, round_corners, window, cx)` with
  `anim::HoverFadeSpec::new((idle, hovered))` before adding children.
- Use `TabItem::trigger_fn` with `TabTriggerState` for stateful tab content.
  Set foreground tokens through `TabsStyle`, `SelectStyle` and `TableStyle`.
  Use `poraui_gpui::core::composite_over` when blending translucent surfaces.
- Set dialog semantics with `DialogRole`, input group semantics with
  `InputGroupRole` and calendar headings with `DateFormatOptions`.
- Enable `test-support` for `poraui_gpui::test::TestWindowExt`. With components
  enabled, `get_by_role` and `click_by_role` use AccessKit roles and names.
- Enable `watch` for native theme hot reload. Load the directory first with
  `load_themes_dir` and retain the `ThemeWatcher` from `watch_themes_dir`.
- See `docs/migration-0.17.md` for the upgrade from 0.16 and `CHANGELOG.md`
  for release history.

### Public types and methods

- `ThemeBuilder::components(ComponentThemes)` and `ThemeBuilder::refine_components(ComponentThemes)`, plus fluent `ComponentThemes::{slider,switch,select,menu,button,text_field,tooltip,popover,textarea,tabs,toggle_button,badge,chip,checkbox,radio,modal,sheet,toast,table}(ComponentTheme<T>)`
- `ComponentTheme<T>::new(defaults).defaults(T).recipe("name", style).resolve(&[SharedString])` across all 19 `*Style` types
- `ComponentColor`: `Literal(Hsla)`, `Background`, `Foreground`, `Muted`, `Surface`, `SurfaceForeground`, `SurfaceSecondary`, `SurfaceTertiary`, `Border`, `Separator`, `Focus`, `Overlay`, `OverlayForeground`, `FieldBackground`, `FieldForeground`, `FieldPlaceholder`, `FieldBorder`, `Role(Color)`, `RoleForeground(Color)`, `RoleHover(Color)`, `RoleSoft(Color)`, `RoleSoftHover(Color)`, `Alpha(ComponentColorToken, f32)` / `.with_alpha(a)`, `ComponentColorToken`, plus `From<Hsla>`
- `ButtonStyle` promotes pure-data box/text metrics (`height`, `min_width`, `width`, `padding_x`, `text_size`, `line_height`, `gap`, `opacity`) for JSON round-trips alongside `.style(|el| …)` for Rust-only GPUI styles (`ThemeSerializeError::NonSerializableClosureStyle` on export). Instance `sx` refines over both.
- Under `serde`, `ThemeDocument::components` (`ComponentThemesDocument`), `ComponentColorValue` (`"token"`, `"#hex"` / `"oklch(...)"`, or `{ "token": "...", "alpha": 0.15 }`), and `ThemeDocument::from_theme` round-trip pure-data themes and recipes.
- Style fields are all `Option`. Unset keeps stock.
  - `SliderStyle` / `SwitchStyle`: `radius`
  - `SelectStyle`: `panel_gap`, `panel_min_width`, `variant`, `height`, `padding_x`, `trigger_text_size`, `row_height`, `row_padding_x`, `row_padding_y`, `row_text_size`, `panel_padding`, `radius`, `row_hover_bg`, `row_foreground`, `row_hover_foreground`, `is_bare`
  - `MenuStyle`: `panel_min_width`, `panel_max_width`, `panel_max_height`, `panel_padding`, `panel_gap`, `row_height`, `row_padding_x`, `row_padding_y`, `row_text_size`, `row_gap`, `row_hover_bg`, `row_hover_foreground`, `radius`, `animate_entry`
  - `TextFieldStyle`: `variant`, `height`, `padding_x`, `text_size`, `radius`, `is_bare`, `background`, `foreground`, `placeholder`
  - `ButtonStyle`: `variant`, `size`, `radius`, `background`, `foreground`, `hover_bg`, `hover_foreground`, `pressed_bg`, `pressed_foreground`, `disabled_foreground`, `style`
- `.recipe("name")` is on `Slider`, `Switch`, `Select`, `Autocomplete`, `ComboBox`, `Menu`, `Dropdown`, `ContextMenu`, `MenuBar`, `Button`, `ToggleButton`, `ToggleButtonGroup`, `Input`, `TextField`, `SearchField`, `NumberField`, `InputGroup`, `TextArea`, `Tooltip`, `Popover`, `Tabs`, `Badge`, `Chip`, `Checkbox`, `RadioGroup`, `Modal`, `Sheet`, `Toast`, `ToastViewport`, and `Table`. Recipes stack.
- `SliderStyle.radius` reaches the track, thumb layers, and caps using the seam-safe per-corner join: an `sx` corner still wins where it is named.
- `ActiveTheme::components()` / `cx.components()` reads the live table.

---

## Fetching crate docs

Start with the [PoraUI docs](https://porabuild.com/poraui/gpui) or
[the published reference](https://porabuild.com/poraui/gpui/llms.txt).
For code tied to a specific checkout, use its local sources.

1. **`llms.txt`** at the repository root — the public component API reference.
2. **Rustdoc** for the workspace crates:

```bash
cargo doc -p poraui-gpui --no-deps --open
cargo doc -p poraui-gpui-theme --no-deps --open
cargo doc -p poraui-gpui-components --no-deps --open
```

3. Implementation and focused tests under `crates/poraui-gpui-components/` and `crates/poraui-gpui-theme/`.
4. Gallery examples under `gallery/src/pages/components/` and getting-started pages under `gallery/src/pages/docs.rs`.

Do not invent URLs, fetch scripts, or a CSS class catalog. PoraUI's `poraui.com` MDX is the React product; use tagged PoraUI **v3.2.7** source only when checking port parity, never as the Rust API.

---

## Component patterns

Builders implement `RenderOnce`. Interactive elements need unique ids. Callbacks cloned into GPUI closures are `Arc<dyn Fn ...>`. Variants are semantic (`Primary`, `Secondary`, `Tertiary`, `Danger`, …), not raw colours.

Keep a separate state entity per live input and retain it across renders.
For controlled props, store the callback value and pass it back on the next
render. Use `default_*` to seed uncontrolled state.

```rust
use poraui_gpui::*;

struct Settings { agreed: bool }

impl Render for Settings {
    fn render(&mut self, _: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        Checkbox::new("terms")
            .is_selected(self.agreed)
            .on_change(cx.listener(|this, agreed: &bool, _, cx| {
                this.agreed = *agreed;
                cx.notify();
            }))
            .label("Accept terms")
    }
}
```

---

## Performance

Components have no view of their own, so any frame they ask for renders the whole
enclosing view.

- Prefer `Spinner`, `Skeleton` and `ProgressBar` to a hand-written `.repeat()`
  animation: they already limit how often your view renders.
- Write your own endless animations as `.repeat_synced().with_steps(n)`, about 40
  steps a second for a fade and 80 for a moving edge. Spin an svg with
  `Svg::with_timed_transformation` to avoid rerendering the view.
- Do not build formatters, parse or highlight inside `render`. Build once and
  cache the result.

The `poraui-gpui-performance` skill next to this one has the details and the
measuring method.

---

## License

Apache-2.0. See `LICENSE.txt` in this skill directory.
