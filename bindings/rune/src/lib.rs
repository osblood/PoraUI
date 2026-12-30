//! Pora.UI binding for [Rune](https://github.com/anomalyco/rune), powered by a
//! single Blood source of truth (`bindings/blood/packages/components`) through
//! [`blood_bridge`] and [`blood_bridge_rune`].
//!
//! `poraui-rune` supports two first-class execution modes over the same
//! versioned `blood_bridge_*` C-ABI:
//!
//! - **Mode A (Whole-Module Embed)**: Load any Blood `ui.App<Msg>` cdylib as a
//!   fast compiled backend + canonical UI driver via typed binary RPCs,
//!   semantic events, and native Rune `NativeSlot` portals.
//! - **Mode B (82/82 Schema-Generated Widgets)**: Compose any of Pora.UI's
//!   82 catalog components (plus `Text`, `Heading`, `Code`) using typed
//!   `blood-bindgen` builders over the `BWT1` binary widget-tree protocol, with
//!   window-root [`rune::OverlayTarget`] portal escape and intrinsic base-layer
//!   measurement.
//!
//! Both modes render through Blood's dual-tier pipeline:
//! - **Tier 1 (`RenderTier::GpuPixels`)**: Offscreen Blood GPU pixel buffer
//!   piped into Rune's O(1) `El::pixels(&rune::Pixels)` with anchored overlay
//!   escape.
//! - **Tier 2 (`RenderTier::VectorPod`)**: Platform-independent POD vector
//!   display list (`Quad`, `Tri`, `Stroke`, `TextRun`, `ClipRect`, `A11yNode`,
//!   `NativeSlot`) painted directly into `rune::El`.
//!
//! # Feature flags
//!
//! - `components` *(default)* — enables `theme`, `core`, `bridge`, and
//!   re-exports all 85 generated Blood-backed Pora.UI component facades
//!   ([`Button`], [`Select`], [`Switch`], [`BarChart`], [`Modal`], [`Table`],
//!   [`Calendar`], ...) alongside [`PoraSurface`] and `rune-kit` interop.
//! - `theme` — enables `core`, `kit_core`, and `theme` (`Theme`, `ThemeBuilder`,
//!   `PoraTokens`, `kit_theme`, `kit_theme_pair`, `to_kit`, and 245 Lucide
//!   icon names).
//! - `core` — enables `core` (Pora.UI enums, OKLCH/OKLab color math,
//!   formatting, validation, selection, and filtering).
//! - `serde` — enables `theme` plus JSON `ThemeDocument` serialization.
//!
//! # Example (Mode B — Typed Blood-Backed Widget Tree)
//!
//! ```
//! # #[cfg(feature = "components")]
//! # {
//! use poraui_rune::{
//!     BarChart, Button, ButtonVariant, ChartSeriesSpec, ContainerProps, ItemSpec,
//!     NodeId, Select, Switch, WidgetTree,
//! };
//!
//! let mut tree = WidgetTree::new();
//! let root = tree.stack(
//!     NodeId::ROOT,
//!     ContainerProps {
//!         gap: 12.0,
//!         pad_x: 16.0,
//!         pad_y: 16.0,
//!         ..ContainerProps::default()
//!     },
//! );
//! let _ = Select::new(1, "Region")
//!     .items(vec![
//!         ItemSpec { key: "us".into(), label: "US-East".into(), ..ItemSpec::default() },
//!         ItemSpec { key: "eu".into(), label: "EU-West".into(), ..ItemSpec::default() },
//!     ])
//!     .push(&mut tree, root);
//! let _ = Switch::new(2, "Auto deploy").checked(true).push(&mut tree, root);
//! let _ = BarChart::new(3, "Throughput")
//!     .categories(vec!["Q1".into(), "Q2".into()])
//!     .series(vec![ChartSeriesSpec {
//!         label: "Throughput".into(),
//!         values: vec![42.0, 78.0],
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

pub use rune;
pub use rune::Color as RgbaColor;
#[cfg(feature = "components")]
pub use rune_headless as headless;
#[cfg(feature = "components")]
pub use rune_kit as kit;
#[cfg(feature = "theme")]
pub use rune_kit_core as kit_core;

/// Pure Pora.UI vocabularies, OKLCH/OKLab color helpers, formatting,
/// validation, selection, and string filtering.
#[cfg(feature = "core")]
pub mod core;

/// Pora.UI design tokens, `ThemeBuilder`, `rune-kit` theme adapters, and
/// embedded Lucide icons.
#[cfg(feature = "theme")]
pub mod theme;

/// Generic `blood-bridge` runtime, Rune adapter, and generated `poraui-protocol`
/// schemas for Mode A whole-module embeds and Mode B typed widget trees.
#[cfg(feature = "components")]
pub mod bridge {
    pub use blood_bridge as runtime;
    pub use blood_bridge_rune as adapter;
    pub use poraui_protocol as protocol;
}

/// Thin Blood-backed Pora.UI component facades (82/82 catalog components plus
/// `Text`, `Heading`, `Code`) and [`PoraSurface`].
#[cfg(feature = "components")]
pub mod components;

#[cfg(feature = "components")]
pub use components::*;

#[cfg(feature = "components")]
pub use rune_kit::{Kit, KitCx, KitEnv, KitExt, KitTheme, State, root};
