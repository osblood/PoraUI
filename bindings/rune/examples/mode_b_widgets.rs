//! Mode B example: compose individual Blood-backed Pora.UI components inside Rune
//! with window-root `OverlayTarget` portal escape and intrinsic base-layer sizing.
//!
//! Run with a compiled `poraui_bridge` cdylib:
//!
//! ```sh
//! BLOOD_BRIDGE_PORAUI_LIB=/path/to/poraui_bridge.dll cargo run --example mode_b_widgets
//! ```

use poraui_rune::rune::OverlayTarget;
use poraui_rune::{
    BarChart, Button, ButtonVariant, Calendar, ChartSeriesSpec, ContainerProps, DateSpec, ItemSpec,
    NodeId, PoraSurface, RenderTier, Select, Switch, WIDGET_CATALOG, WidgetTree,
};

fn build_demo_tree() -> WidgetTree {
    let mut tree = WidgetTree::new();
    let root = tree.stack(
        NodeId::ROOT,
        ContainerProps {
            gap: 14.0,
            pad_x: 20.0,
            pad_y: 20.0,
            ..ContainerProps::default()
        },
    );
    let _ = Select::new(101, "Deployment region")
        .items(vec![
            ItemSpec {
                key: "us".into(),
                label: "US-East".into(),
                ..ItemSpec::default()
            },
            ItemSpec {
                key: "eu".into(),
                label: "EU-West".into(),
                ..ItemSpec::default()
            },
        ])
        .selected_key(Some("us".into()))
        .width(240.0)
        .open(true)
        .push(&mut tree, root);
    let _ = Switch::new(102, "Zero-downtime rollout")
        .checked(true)
        .push(&mut tree, root);
    let _ = BarChart::new(103, "Throughput")
        .categories(vec!["Mon".into(), "Tue".into(), "Wed".into()])
        .series(vec![ChartSeriesSpec {
            label: "Requests (k)".into(),
            values: vec![120.0, 165.0, 198.0],
            ..ChartSeriesSpec::default()
        }])
        .push(&mut tree, root);
    let _ = Calendar::new(104)
        .focused(DateSpec {
            year: 2026,
            month: 6,
            day: 15,
        })
        .selected(Some(DateSpec {
            year: 2026,
            month: 6,
            day: 15,
        }))
        .push(&mut tree, root);
    let _ = Button::new(105, "Deploy release")
        .variant(ButtonVariant::Primary)
        .push(&mut tree, root);
    tree
}

fn main() {
    let tree = build_demo_tree();
    println!(
        "Built Mode B Pora.UI tree ({} nodes from {} generated catalog widgets)",
        tree.len(),
        WIDGET_CATALOG.len()
    );

    let mut surface = match PoraSurface::open_default(800.0, 620.0, 1.0, RenderTier::VectorPod, 2) {
        Ok(s) => s
            .with_overlay_target(OverlayTarget::new("rune-window-portal"))
            .with_intrinsic_measure(true),
        Err(err) => {
            eprintln!("Bridge runtime unavailable: {err}");
            return;
        }
    };

    let committed = surface.commit(&tree).expect("commit BWT1 widget tree");
    let _el = surface.view("poraui-widgets", |_| None);
    let (w, h) = surface.measure();
    println!(
        "Committed {committed} Blood nodes: intrinsic={w:.1}x{h:.1}, quads={}, runs={}, overlay={}",
        surface.frame().quads.len(),
        surface.frame().runs.len(),
        surface.frame().has_overlay()
    );
}
