//! # Pora.UI for GPUI (`poraui-gpui`)
//!
//! Thin GPUI (`=0.3.0`) binding powered by Pora.UI's single canonical Blood
//! component library (`bindings/blood/packages/components`) via `blood-bridge`,
//! `blood-bridge-gpui`, and `tools/blood-bindgen`.
//!
//! Two first-class execution modes run over one versioned `blood_bridge_*` C-ABI:
//! - **Mode A (Whole-Module Embed)**: Mount any Blood `ui.App<Msg>` cdylib as a
//!   fast compiled backend + UI driver via [`PoraGpuiView`], typed binary RPCs,
//!   semantic events, and native GPUI `NativeSlot` portals.
//! - **Mode B (82/82 Individual Widgets)**: Compose all 82/82 catalog Pora.UI
//!   components (plus `Text`, `Heading`, `Code`) via generated builders
//!   (`Button`, `Select`, `Switch`, `BarChart`, `Modal`, `Table`, `Calendar`, ...)
//!   with intrinsic measurement (`Window::request_keyed_measured_layout`) and
//!   window-root `gpui::deferred` overlay portals.
//!
//! ## Example (Mode B — Typed Blood-Backed Widget Tree)
//!
//! ```
//! # #[cfg(feature = "components")]
//! # {
//! use poraui_gpui::{
//!     BarChart, Button, ButtonVariant, ChartSeriesSpec, ContainerProps, ItemSpec,
//!     NodeId, Select, Switch, WidgetTree,
//! };
//!
//! let mut tree = WidgetTree::new();
//! let root = tree.stack(NodeId::ROOT, ContainerProps::default());
//! let _ = Select::new(1, "Region")
//!     .items(vec![
//!         ItemSpec { key: "us".into(), label: "US-East".into(), ..ItemSpec::default() },
//!         ItemSpec { key: "eu".into(), label: "EU-West".into(), ..ItemSpec::default() },
//!     ])
//!     .push(&mut tree, root);
//! let _ = Switch::new(2, "Notifications").checked(true).push(&mut tree, root);
//! let _ = BarChart::new(3, "Latency")
//!     .categories(vec!["P50".into(), "P95".into()])
//!     .series(vec![ChartSeriesSpec {
//!         label: "ms".into(),
//!         values: vec![12.0, 48.0],
//!         ..ChartSeriesSpec::default()
//!     }])
//!     .push(&mut tree, root);
//! let _ = Button::new(4, "Deploy")
//!     .variant(ButtonVariant::Primary)
//!     .push(&mut tree, root);
//!
//! assert_eq!(tree.len(), 5);
//! # }
//! ```

#![warn(missing_docs)]

pub use ::gpui;
pub use ::gpui::prelude::FluentBuilder;
pub use ::gpui::*;
pub use ::gpui_platform as platform;
pub use ::gpui_platform::application;

/// Thin Blood-backed Pora.UI components (82/82 catalog components + Mode A
/// whole-module host [`PoraGpuiView`]).
#[cfg(feature = "components")]
pub use ::poraui_gpui_components as components;
#[cfg(feature = "components")]
pub use ::poraui_gpui_components::*;

// Resolve items present in both `gpui::*` / `poraui_gpui_core` and Pora.UI's
// generated Blood widget facade so Mode B builders and enums resolve cleanly at
// the crate root (`gpui::*` and `poraui_gpui::core::*` remain reachable by path).
#[cfg(feature = "components")]
pub use ::poraui_gpui_components::{
    ChipVariant, ColorSpace, Orientation, Placement, SelectionMode, Surface, Text,
};

/// Pora.UI's shared vocabularies and OKLCH colour math. No GPUI state.
#[cfg(feature = "core")]
pub use ::poraui_gpui_core as core;
#[cfg(feature = "core")]
pub use ::poraui_gpui_core::{
    Backdrop, Color, CurrencySign, FieldVariant, NumberFormat, NumberStyle, Prominence,
    SelectionBehavior, Size, SizeXl, ToggleVariant, UnitDisplay, Variant,
};
#[cfg(all(feature = "core", not(feature = "components")))]
pub use ::poraui_gpui_core::{ChipVariant, Orientation, Placement, SelectionMode};

/// Pora.UI semantic and layout token layer (`ThemeProvider`, `ActiveTheme`).
#[cfg(feature = "theme")]
pub use ::poraui_gpui_theme as theme;
#[cfg(feature = "theme")]
pub use ::poraui_gpui_theme::{
    follow_system_appearance, set_reduce_motion, set_theme, set_unknown_recipe_diagnostic_handler,
    stop_following_system_appearance, toggle_light_dark, toggle_reduce_motion, use_theme,
    with_unknown_recipe_diagnostic_handler, ActiveTheme, Appearance, BadgeStyle, ButtonStyle,
    CheckboxStyle, ChipStyle, ComponentColor, ComponentColorToken, ComponentTheme, ComponentThemes,
    MenuStyle, ModalStyle, PopoverStyle, RadioStyle, SelectStyle, SheetStyle, SliderStyle,
    SwitchStyle, TableStyle, TabsStyle, TextAreaStyle, TextFieldStyle, Theme, ThemeProvider,
    ToastStyle, ToggleButtonStyle, TooltipStyle, UnknownRecipeDiagnostic,
    UnknownRecipeDiagnosticHandler,
};
#[cfg(feature = "serde")]
pub use ::poraui_gpui_theme::{
    load_themes_dir, presets, register_theme_json, BadgeStyleDocument, ButtonStyleDocument,
    CheckboxStyleDocument, ChipStyleDocument, ComponentColorValue, ComponentThemeDocument,
    ComponentThemesDocument, MenuStyleDocument, ModalStyleDocument, PopoverStyleDocument,
    RadioStyleDocument, SelectStyleDocument, SheetStyleDocument, SliderStyleDocument,
    SwitchStyleDocument, TableStyleDocument, TabsStyleDocument, TextAreaStyleDocument,
    TextFieldStyleDocument, ThemeDocument, ThemeDocumentError, ThemeLoadError, ThemeSerializeError,
    ToastStyleDocument, ToggleButtonStyleDocument, TooltipStyleDocument, THEME_SCHEMA,
};
#[cfg(feature = "watch")]
pub use ::poraui_gpui_theme::{watch_themes_dir, ThemeReload, ThemeWatcher, THEME_WATCH_INTERVAL};

/// GPUI's web platform entry points, on `wasm32` only.
#[cfg(target_family = "wasm")]
pub mod web {
    pub use ::gpui_platform::{
        application_with_web_backend, single_threaded_web, web_init, WebBackendPreference,
    };
}

/// Defines unit-struct actions and registers them with GPUI.
///
/// ```
/// use poraui_gpui::actions;
///
/// actions!(editor, [Save, Quit]);
///
/// # fn main() {
/// use poraui_gpui::Action as _;
/// assert_eq!(Save.name(), "editor::Save");
/// # }
/// ```
#[macro_export]
macro_rules! actions {
    ($namespace:path, [ $( $(#[$($attr:tt)*])* $name:ident),* $(,)? ]) => {
        $($crate::actions!(@item [$namespace] $name [] [] [] $(#[$($attr)*])*);)*
    };
    ([ $( $(#[$($attr:tt)*])* $name:ident),* $(,)? ]) => {
        $($crate::actions!(@item [] $name [] [] [] $(#[$($attr)*])*);)*
    };
    (@item [$($ns:path)?] $name:ident [$($attrs:tt)*] $docs:tt $cfg:tt
        #[action($($args:tt)*)] $($rest:tt)*) => {
        $crate::gpui::actions!($($ns,)? [
            $($attrs)* #[action($($args)*)] $($rest)* $name
        ]);
    };
    (@item $ns:tt $name:ident [$($attrs:tt)*] [$($docs:tt)*] $cfg:tt
        #[doc = $line:expr] $($rest:tt)*) => {
        $crate::actions!(@item $ns $name [$($attrs)* #[doc = $line]]
            [$($docs)* $line, "\n",] $cfg $($rest)*);
    };
    (@item $ns:tt $name:ident [$($attrs:tt)*] $docs:tt [$($cfg:tt)*]
        #[cfg($($cond:tt)*)] $($rest:tt)*) => {
        $crate::actions!(@item $ns $name [$($attrs)* #[cfg($($cond)*)]]
            $docs [$($cfg)* #[cfg($($cond)*)]] $($rest)*);
    };
    (@item $ns:tt $name:ident [$($attrs:tt)*] $docs:tt [$($cfg:tt)*]
        #[cfg_attr($pred:meta, cfg($($cond:tt)*) $(,)?)] $($rest:tt)*) => {
        $crate::actions!(@item $ns $name [$($attrs)* #[cfg_attr($pred, cfg($($cond)*))]]
            $docs [$($cfg)* #[cfg_attr($pred, cfg($($cond)*))]] $($rest)*);
    };
    (@item $ns:tt $name:ident [$($attrs:tt)*] $docs:tt $cfg:tt
        #[$other:meta] $($rest:tt)*) => {
        $crate::actions!(@item $ns $name [$($attrs)* #[$other]] $docs $cfg $($rest)*);
    };
    (@item [$($ns:path)?] $name:ident [$($attrs:tt)*] [$($docs:tt)*] [$($cfg:tt)*]) => {
        #[derive(::std::clone::Clone, ::std::cmp::PartialEq, ::std::default::Default, ::std::fmt::Debug)]
        $($attrs)*
        pub struct $name;

        $($cfg)*
        const _: () = {
            impl $crate::gpui::Action for $name {
                fn name(&self) -> &'static str {
                    <Self as $crate::gpui::Action>::name_for_type()
                }
                fn name_for_type() -> &'static str {
                    concat!($(stringify!($ns), "::",)? stringify!($name))
                }
                fn partial_eq(&self, other: &dyn $crate::gpui::Action) -> bool {
                    other.as_any().is::<Self>()
                }
                fn boxed_clone(&self) -> ::std::boxed::Box<dyn $crate::gpui::Action> {
                    ::std::boxed::Box::new(Self)
                }
                fn build(_: $crate::gpui::private::serde_json::Value)
                    -> $crate::gpui::Result<::std::boxed::Box<dyn $crate::gpui::Action>>
                {
                    ::std::result::Result::Ok(::std::boxed::Box::new(Self))
                }
                fn documentation() -> ::std::option::Option<&'static str> {
                    let text = concat!($($docs)*).trim();
                    (!text.is_empty()).then_some(text)
                }
            }
            $crate::gpui::private::inventory::submit! {
                $crate::gpui::MacroActionBuilder($crate::__unit_action_data::<$name>)
            }
        };
    };
}

/// Registration bridge for the pinned GPUI action inventory.
#[doc(hidden)]
pub fn __unit_action_data<A: Action>() -> MacroActionData {
    MacroActionData {
        name: A::name_for_type(),
        type_id: ::std::any::TypeId::of::<A>(),
        build: A::build,
        json_schema: A::action_json_schema,
        deprecated_aliases: A::deprecated_aliases(),
        deprecation_message: A::deprecation_message(),
        documentation: A::documentation(),
    }
}

/// Initializes Pora.UI's GPUI theme global inside `application().run(..)`.
#[cfg_attr(
    not(feature = "theme"),
    expect(unused_variables, reason = "no-op when theme feature is disabled")
)]
pub fn init(cx: &mut App) {
    #[cfg(feature = "theme")]
    ::poraui_gpui_theme::ThemeProvider::init(cx);
}

/// Headless UI test helpers for downstream GPUI applications (`test-support` feature).
#[cfg(feature = "test-support")]
pub mod test;

/// Convenience prelude re-exporting GPUI's prelude plus Pora.UI's 82/82
/// Blood-backed components and tokens.
pub mod prelude {
    pub use gpui::prelude::*;
    #[cfg(feature = "components")]
    pub use poraui_gpui_components::*;
    #[cfg(feature = "components")]
    pub use poraui_gpui_components::{
        ChipVariant, ColorSpace, Orientation, Placement, SelectionMode, Surface, Text,
    };
    #[cfg(feature = "core")]
    pub use poraui_gpui_core::{
        Backdrop, Color, CurrencySign, FieldVariant, NumberFormat, NumberStyle, Prominence,
        SelectionBehavior, Size, SizeXl, ToggleVariant, UnitDisplay, Variant,
    };
    #[cfg(all(feature = "core", not(feature = "components")))]
    pub use poraui_gpui_core::{ChipVariant, Orientation, Placement, SelectionMode};
    #[cfg(feature = "theme")]
    pub use poraui_gpui_theme::{
        follow_system_appearance, set_reduce_motion, set_theme,
        set_unknown_recipe_diagnostic_handler, stop_following_system_appearance, toggle_light_dark,
        toggle_reduce_motion, use_theme, with_unknown_recipe_diagnostic_handler, ActiveTheme,
        Appearance, BadgeStyle, ButtonStyle, CheckboxStyle, ChipStyle, ComponentColor,
        ComponentColorToken, ComponentTheme, ComponentThemes, MenuStyle, ModalStyle, PopoverStyle,
        RadioStyle, SelectStyle, SheetStyle, SliderStyle, SwitchStyle, TableStyle, TabsStyle,
        TextAreaStyle, TextFieldStyle, Theme, ThemeProvider, ToastStyle, ToggleButtonStyle,
        TooltipStyle, UnknownRecipeDiagnostic, UnknownRecipeDiagnosticHandler,
    };
}

/// Compile gate verifying code examples in `bindings/gpui/llms.txt`.
#[cfg(all(doctest, feature = "components"))]
#[doc = include_str!("../../../llms.txt")]
struct LlmsTxtSnippets;
