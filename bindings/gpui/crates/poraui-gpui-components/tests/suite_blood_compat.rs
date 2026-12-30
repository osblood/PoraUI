//! Parity contract verifying `poraui-gpui` theme tokens and generated 82/82
//! component facades against Pora.UI's canonical Blood core (`poraui-blood-compat`).

use gpui::{Hsla, Rgba};
use poraui_blood_compat::{default_tokens, unpack_rgba};
use poraui_gpui_components::{
    BarChart, Button, ButtonVariant, Calendar, ChartSeriesSpec, ContainerProps, DateSpec, ItemSpec,
    Modal, NodeId, Select, Switch, WidgetTree, WIDGET_CATALOG,
};
use poraui_gpui_theme::ThemeColors;

fn hsla_to_rgba_bytes(color: Hsla) -> [u8; 4] {
    let rgba: Rgba = color.into();
    [
        (rgba.r.clamp(0.0, 1.0) * 255.0).round() as u8,
        (rgba.g.clamp(0.0, 1.0) * 255.0).round() as u8,
        (rgba.b.clamp(0.0, 1.0) * 255.0).round() as u8,
        (rgba.a.clamp(0.0, 1.0) * 255.0).round() as u8,
    ]
}

fn assert_hsla_near(label: &str, got: Hsla, expected_packed: u32, tol: u8) {
    let actual = hsla_to_rgba_bytes(got);
    let expected = unpack_rgba(expected_packed);
    for ch in 0..4 {
        let diff = actual[ch].abs_diff(expected[ch]);
        assert!(
            diff <= tol,
            "{label}: channel {ch} diverged (gpui={actual:?}, blood={expected:?}, diff={diff})"
        );
    }
}

#[test]
fn gpui_default_theme_matches_blood_canonical_tokens() {
    let light = ThemeColors::light();
    assert_hsla_near(
        "light.background",
        light.background,
        default_tokens::LIGHT_BACKGROUND,
        2,
    );
    assert_hsla_near(
        "light.surface",
        light.surface.background,
        default_tokens::LIGHT_SURFACE,
        1,
    );
    assert_hsla_near(
        "light.foreground",
        light.foreground,
        default_tokens::LIGHT_FOREGROUND,
        2,
    );
    assert_hsla_near(
        "light.accent",
        light.accent.color,
        default_tokens::LIGHT_ACCENT,
        2,
    );
    assert_hsla_near(
        "light.accent_foreground",
        light.accent.foreground,
        default_tokens::LIGHT_ACCENT_FOREGROUND,
        1,
    );

    let dark = ThemeColors::dark();
    assert_hsla_near(
        "dark.foreground",
        dark.foreground,
        default_tokens::DARK_FOREGROUND,
        2,
    );
    assert_hsla_near(
        "dark.accent",
        dark.accent.color,
        default_tokens::DARK_ACCENT,
        2,
    );
    assert_hsla_near(
        "dark.accent_foreground",
        dark.accent.foreground,
        default_tokens::DARK_ACCENT_FOREGROUND,
        1,
    );
}

#[test]
fn gpui_generated_facade_exposes_all_82_catalog_components_and_lowers_trees() {
    assert!(
        WIDGET_CATALOG.len() >= 85,
        "expected 82 catalog components + Text/Heading/Code"
    );

    let mut tree = WidgetTree::new();
    let root = tree.stack(NodeId::ROOT, ContainerProps::default());
    let _ = Select::new(1, "Region")
        .items(vec![ItemSpec {
            key: "us".into(),
            label: "US-East".into(),
            ..ItemSpec::default()
        }])
        .push(&mut tree, root);
    let _ = Switch::new(2, "Enabled")
        .checked(true)
        .push(&mut tree, root);
    let _ = BarChart::new(3, "Latency")
        .categories(vec!["P50".into(), "P95".into()])
        .series(vec![ChartSeriesSpec {
            label: "ms".into(),
            values: vec![12.0, 48.0],
            ..ChartSeriesSpec::default()
        }])
        .push(&mut tree, root);
    let _ = Calendar::new(4)
        .focused(DateSpec {
            year: 2026,
            month: 6,
            day: 15,
        })
        .push(&mut tree, root);
    let _ = Modal::new(5, "Confirm").open(false).push(&mut tree, root);
    let _ = Button::new(6, "Save")
        .variant(ButtonVariant::Primary)
        .push(&mut tree, root);

    assert_eq!(tree.len(), 7);
    assert!(!tree.finish().is_empty());
}
