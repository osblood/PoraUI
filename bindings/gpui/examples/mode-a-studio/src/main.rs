//! Mode A GPUI example: embed a whole Blood module (`poraui.studio_demo`) as a
//! fast compiled backend + canonical UI driver with a native GPUI `NativeSlot`.

use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::Arc;

use poraui_gpui::components::bridge::protocol::studio_demo::{
    QueryStatsRequest, RpcClient, SetQueryRequest, SetRegionRequest,
};
use poraui_gpui::{
    app_focus_root, application, blood_font_for_gpui_in_app, div, prelude::*, px, rgb, size,
    slot_element, App, Bounds, Context, Entity, IntoElement, PoraGpuiView, PoraUiGpuiAssets,
    Render, RenderTier, Role, Window, WindowAppearance, WindowBounds, WindowOptions,
};

struct StudioApp {
    studio: Entity<PoraGpuiView>,
}

impl StudioApp {
    fn new(lib_path: String, cx: &mut Context<'_, Self>) -> Self {
        let studio = cx.new(|cx| {
            let mut view =
                PoraGpuiView::open(&lib_path, 960.0, 640.0, 1.0, RenderTier::GpuPixels, cx)
                    .expect("load poraui_studio_demo cdylib");
            let slot_clicks = Arc::new(AtomicU32::new(0));
            view.set_slot_builder(
                Arc::new(move |slot, window, cx| {
                    (slot.slot_id == 1).then(|| {
                        let clicks = slot_clicks.load(Ordering::Relaxed);
                        let active = clicks > 0;
                        let dark = matches!(
                            window.appearance(),
                            WindowAppearance::Dark | WindowAppearance::VibrantDark
                        );
                        let fg = if dark { 0xf8fafc } else { 0x0f172a };
                        let (bg, hover_bg, active_bg) = if active {
                            (0x059669, 0x047857, 0x065f46)
                        } else {
                            (0xdc143c, 0xb91c1c, 0x991b1b)
                        };
                        let base_font = window.text_style().font();
                        let title_font =
                            blood_font_for_gpui_in_app(base_font.clone(), 1, 12.0, None, cx);
                        let button_font = blood_font_for_gpui_in_app(base_font, 2, 12.0, None, cx);
                        let click_counter = Arc::clone(&slot_clicks);
                        slot_element(
                            div()
                                .size_full()
                                .flex()
                                .flex_col()
                                .items_center()
                                .justify_center()
                                .gap(px(10.0))
                                .p(px(10.0))
                                .child(
                                    div()
                                        .font(title_font)
                                        .text_size(px(12.0))
                                        .text_color(rgb(fg))
                                        .child(format!("Native GPUI Slot #1 ({clicks})")),
                                )
                                .child(
                                    div()
                                        .id("native-slot-action")
                                        .role(Role::Button)
                                        .cursor_pointer()
                                        .h(px(32.0))
                                        .px(px(14.0))
                                        .rounded_full()
                                        .bg(rgb(bg))
                                        .hover(move |s| s.bg(rgb(hover_bg)))
                                        .active(move |s| s.bg(rgb(active_bg)))
                                        .on_click(move |_, window, _| {
                                            click_counter.fetch_add(1, Ordering::Relaxed);
                                            window.refresh();
                                        })
                                        .flex()
                                        .items_center()
                                        .justify_center()
                                        .font(button_font)
                                        .text_size(px(12.0))
                                        .text_color(rgb(0xffffff))
                                        .child(format!("Native Action ({clicks})")),
                                ),
                        )
                    })
                }),
                cx,
            );
            view.inner().update(cx, |inner, _| {
                let mut rpc = RpcClient::new(inner.session_mut());
                let _ = rpc.set_region(&SetRegionRequest {
                    zone: "eu-west".into(),
                });
                let _ = rpc.set_query(&SetQueryRequest {
                    query: "api".into(),
                });
                if let Ok(stats) = rpc.query_stats(&QueryStatsRequest {}) {
                    println!(
                        "Blood backend filtered {}/{} rows (avg={}ms, p95={}ms)",
                        stats.stats.filtered,
                        stats.stats.total,
                        stats.stats.avg_latency_ms,
                        stats.stats.p95_latency_ms,
                    );
                }
            });
            view
        });
        Self { studio }
    }
}

impl Render for StudioApp {
    fn render(&mut self, window: &mut Window, cx: &mut Context<'_, Self>) -> impl IntoElement {
        app_focus_root(self.studio.clone(), window, cx)
    }
}

fn main() {
    let Ok(lib_path) = std::env::var("BLOOD_BRIDGE_STUDIO_LIB") else {
        eprintln!(
            "Set BLOOD_BRIDGE_STUDIO_LIB to a built poraui_studio_demo cdylib to launch Mode A in GPUI."
        );
        return;
    };
    application()
        .with_assets(PoraUiGpuiAssets)
        .run(move |cx: &mut App| {
            poraui_gpui::init(cx);
            let bounds = Bounds::centered(None, size(px(1024.), px(700.)), cx);
            let path = lib_path;
            cx.open_window(
                WindowOptions {
                    window_bounds: Some(WindowBounds::Windowed(bounds)),
                    ..Default::default()
                },
                |_, cx| cx.new(|cx| StudioApp::new(path, cx)),
            )
            .detach_and_log_err(cx);
        });
}
