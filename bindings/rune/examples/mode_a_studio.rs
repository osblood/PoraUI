//! Mode A example: embed a whole Blood module (`poraui.studio_demo`) inside Rune
//! as a fast compiled backend + canonical UI driver with a native Rune `NativeSlot`.
//!
//! Run with a compiled `poraui_studio_demo` cdylib:
//!
//! ```sh
//! BLOOD_BRIDGE_STUDIO_LIB=/path/to/poraui_studio_demo.dll cargo run --example mode_a_studio
//! ```

use poraui_rune::bridge::adapter::blood_text_style_for_rune;
use poraui_rune::bridge::protocol::studio_demo::{
    QueryStatsRequest, RpcClient, SetQueryRequest, SetRegionRequest,
};
use poraui_rune::rune::{Color, Cursor, LineHeightMode, col, el, text};
use poraui_rune::{BloodInput, PoraSurface, RenderTier};

fn native_slot_palette(dark: bool, active: bool) -> (Color, Color, Color, Color) {
    let fg = if dark {
        Color::srgba(0xf8fa_fcff)
    } else {
        Color::srgba(0x0f17_2aff)
    };
    let (bg, hover, press) = if active {
        (
            Color::srgba(0x0596_69ff),
            Color::srgba(0x0478_57ff),
            Color::srgba(0x065f_46ff),
        )
    } else {
        (
            Color::srgba(0xdc14_3cff),
            Color::srgba(0xb91c_1cff),
            Color::srgba(0x991b_1bff),
        )
    };
    (fg, bg, hover, press)
}

fn main() {
    let Ok(lib_path) = std::env::var("BLOOD_BRIDGE_STUDIO_LIB") else {
        eprintln!(
            "Set BLOOD_BRIDGE_STUDIO_LIB to a built poraui_studio_demo cdylib to run live Mode A."
        );
        return;
    };

    let mut surface = PoraSurface::open(&lib_path, 960.0, 640.0, 1.0, RenderTier::GpuPixels, 1)
        .expect("load poraui_studio_demo cdylib");

    // Drive Blood's compiled fast backend over typed binary RPCs.
    {
        let mut rpc = RpcClient::new(surface.session_mut());
        let _ = rpc
            .set_region(&SetRegionRequest {
                zone: "eu-west".into(),
            })
            .expect("apply region filter RPC");
        let _ = rpc
            .set_query(&SetQueryRequest {
                query: "api".into(),
            })
            .expect("apply query filter RPC");
        let reply = rpc
            .query_stats(&QueryStatsRequest {})
            .expect("query stats RPC");
        println!(
            "Blood backend filtered {}/{} rows (avg={}ms, p95={}ms, unhealthy={})",
            reply.stats.filtered,
            reply.stats.total,
            reply.stats.avg_latency_ms,
            reply.stats.p95_latency_ms,
            reply.stats.unhealthy,
        );
    }

    let _ = surface
        .dispatch_input(16_000_000, &BloodInput::Tick, None)
        .expect("tick studio module");

    // Mount a native Rune element directly inside Blood's NativeSlot #1 portal,
    // matching `bindings/blood/packages/studio_demo/studio.blood` (`12pt`,
    // `FACE_MEDIUM` title, `FACE_SEMIBOLD` `#DC143C`/`#059669` capsule button).
    let dark = false;
    let slot_clicks = 0u32;
    let _view = surface.view("studio-root", |slot| {
        (slot.slot_id == 1).then(|| {
            let title_style = blood_text_style_for_rune(1, 12.0);
            let button_style = blood_text_style_for_rune(2, 12.0);
            let (fg, bg, hover, press) = native_slot_palette(dark, slot_clicks > 0);
            col()
                .w_full()
                .h_full()
                .items_center()
                .justify_center()
                .gap(10.0)
                .padding(10.0)
                .child(
                    text(format!("Native Rune Slot #1 ({slot_clicks})"))
                        .font(title_style)
                        .line_height_mode(LineHeightMode::FontMetrics)
                        .color(fg),
                )
                .child(
                    el().key("native-slot-action")
                        .role("button")
                        .label(format!("Native Action ({slot_clicks})"))
                        .focusable(true)
                        .cursor(Cursor::Pointer)
                        .h(32.0)
                        .px(14.0)
                        .radius(16.0)
                        .fill(bg)
                        .hover_fill(hover)
                        .press_fill(press)
                        .center()
                        .child(
                            text(format!("Native Action ({slot_clicks})"))
                                .font(button_style)
                                .line_height_mode(LineHeightMode::FontMetrics)
                                .color(Color::srgba(0xffff_ffff)),
                        ),
                )
        })
    });

    let frame = surface.frame();
    println!(
        "Rendered Mode A studio: {} quads, {} text runs, {} native slots, GPU pixels={:?}",
        frame.quads.len(),
        frame.runs.len(),
        frame.slots.len(),
        surface
            .session()
            .pixels()
            .map(|p| (p.width, p.height, p.format))
    );
}
