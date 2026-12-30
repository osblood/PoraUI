//! Mode B GPUI example: compose individual Blood-backed Pora.UI components
//! (`Select`, `Switch`, `BarChart`, `Calendar`, `Button`) with intrinsic Blood
//! measurement and `gpui::deferred` window-root overlay escape.

use std::sync::Arc;

use poraui_gpui::{
    app_focus_root, application, prelude::*, px, resolve_bridge_lib, size, App, BarChart, Bounds,
    Button, ButtonVariant, Calendar, ChartSeriesSpec, ContainerProps, Context, DateSpec, Entity,
    IntoElement, ItemSpec, ModuleEvent, NodeId, PoraGpuiView, PoraUiGpuiAssets, Render, RenderTier,
    Select, Switch, WidgetTree, Window, WindowBounds, WindowOptions, WIDGET_CATALOG,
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
        .push(&mut tree, root);
    let _ = Switch::new(102, "Zero-downtime rollout")
        .checked(true)
        .push(&mut tree, root);
    let _ = BarChart::new(103, "Requests (k)")
        .categories(vec!["Mon".into(), "Tue".into(), "Wed".into()])
        .series(vec![ChartSeriesSpec {
            label: "Edge".into(),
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

struct WidgetsApp {
    widgets: Entity<PoraGpuiView>,
}

impl WidgetsApp {
    fn new(window: &mut Window, cx: &mut Context<'_, Self>) -> Self {
        let tree = build_demo_tree();
        let widgets = cx.new(|cx| {
            let mut view = PoraGpuiView::open_default(800.0, 620.0, 1.0, RenderTier::VectorPod, cx)
                .expect("load and verify poraui_bridge cdylib");
            view.set_intrinsic_measure(true, cx);
            view.set_typed_event_handler(
                Arc::new(|events, _, _| {
                    for ev in events {
                        if let ModuleEvent::ButtonPress { action_id, payload } = ev {
                            println!("Blood ButtonPress #{action_id}: {}", payload.label);
                        }
                    }
                }),
                cx,
            );
            let _ = view.commit(&tree, window, cx).expect("commit Mode B tree");
            view
        });
        Self { widgets }
    }
}

impl Render for WidgetsApp {
    fn render(&mut self, window: &mut Window, cx: &mut Context<'_, Self>) -> impl IntoElement {
        app_focus_root(self.widgets.clone(), window, cx)
    }
}

fn main() {
    let tree = build_demo_tree();
    println!(
        "Built Mode B Pora.UI tree ({} nodes from {} generated catalog widgets)",
        tree.len(),
        WIDGET_CATALOG.len()
    );
    if let Err(err) = resolve_bridge_lib() {
        eprintln!("Bridge runtime unavailable: {err}");
        return;
    }
    application()
        .with_assets(PoraUiGpuiAssets)
        .run(move |cx: &mut App| {
            poraui_gpui::init(cx);
            let bounds = Bounds::centered(None, size(px(860.), px(680.)), cx);
            cx.open_window(
                WindowOptions {
                    window_bounds: Some(WindowBounds::Windowed(bounds)),
                    ..Default::default()
                },
                |window, cx| cx.new(|cx| WidgetsApp::new(window, cx)),
            )
            .detach_and_log_err(cx);
        });
}
