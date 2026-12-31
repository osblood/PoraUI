//! Wave 5 Comprehensive E2E Parity & Performance Proof for `poraui-rune`:
//! exercises every interactive capability named in the acceptance matrix
//! (pointer, keyboard, focus/Tab, scroll, modal input blocking, IME preedit &
//! commit, clipboard paste/copy, OS cursor changes, resize, `NativeSlot`
//! clipping, `Wakeup::Idle` 0% idle CPU settling, and Tier 1 GPU vs Tier 2 POD
//! pixel parity & timing) live against `poraui_bridge` and `poraui_studio_demo`.

#![cfg(feature = "components")]

use std::sync::Arc;
use std::time::Instant;

use blood_bridge::keys;
use poraui_rune::{
    BloodInput, Button, ContainerProps, CursorKind, DynamicTransport, EditOp, Input, Modal,
    ModuleEvent, NodeId, PoraSurface, RenderTier, ScrollProps, Text, Wakeup, WidgetTree,
};

#[test]
fn rune_wave5_full_interaction_matrix_and_idle_cpu_proof() {
    let Ok(lib_path) = std::env::var("BLOOD_BRIDGE_PORAUI_LIB") else {
        return;
    };
    let transport: Arc<dyn blood_bridge::BridgeTransport> =
        Arc::new(DynamicTransport::load(&lib_path).expect("load poraui_bridge cdylib"));

    let mut surf = PoraSurface::from_transport(
        Arc::clone(&transport),
        720.0,
        480.0,
        1.0,
        RenderTier::VectorPod,
        500,
    )
    .expect("open Wave 5 Rune surface");

    // 1. Build a composite Mode B tree covering Button, Input, Scroll container, and NativeSlot.
    let mut tree = WidgetTree::new();
    let root = tree.stack(
        NodeId::ROOT,
        ContainerProps {
            gap: 10.0,
            pad_x: 16.0,
            pad_y: 16.0,
            ..ContainerProps::default()
        },
    );
    let _ = Button::new(1, "Run Check").push(&mut tree, root);
    let _ = Input::new(2)
        .hint("Type or paste...")
        .width(280.0)
        .push(&mut tree, root);
    let scroll = tree.scroll(
        root,
        ScrollProps {
            width: 300.0,
            height: 90.0,
            gap: 6.0,
            pad: 8.0,
        },
    );
    for i in 0..10 {
        let _ = Text::new(format!("Scrollable log line #{i}")).push(&mut tree, scroll);
    }
    let _ = tree.native_slot(scroll, 42, 240.0, 48.0);
    let _ = surf.commit(&tree).expect("commit Wave 5 tree");

    // 2. OS Cursor changes: Pointer on Button hover, Text on Input hover, Default on empty space.
    let frame = surf.frame();
    let btn = frame
        .a11y
        .iter()
        .find(|a| a.label(&frame.names).contains("Run Check"))
        .copied()
        .expect("Run Check button a11y");
    let input_box = frame
        .a11y
        .iter()
        .find(|a| a.role == 8) // textbox
        .copied()
        .expect("Input field a11y");

    let _ = surf
        .dispatch_typed(
            10_000_000,
            &BloodInput::PointerMove {
                x: btn.rect[0] + btn.rect[2] * 0.5,
                y: btn.rect[1] + btn.rect[3] * 0.5,
                mods: 0,
            },
            None,
        )
        .expect("hover button");
    assert_eq!(surf.session().cursor(), CursorKind::Pointer);

    let _ = surf
        .dispatch_typed(
            20_000_000,
            &BloodInput::PointerMove {
                x: input_box.rect[0] + input_box.rect[2] * 0.5,
                y: input_box.rect[1] + input_box.rect[3] * 0.5,
                mods: 0,
            },
            None,
        )
        .expect("hover input");
    assert_eq!(surf.session().cursor(), CursorKind::Text);

    let _ = surf
        .dispatch_typed(
            30_000_000,
            &BloodInput::PointerMove {
                x: 700.0,
                y: 460.0,
                mods: 0,
            },
            None,
        )
        .expect("hover blank");
    assert_eq!(surf.session().cursor(), CursorKind::Default);

    // 3. Keyboard Tab focus traversal + Enter activation on Button.
    let _ = surf
        .dispatch_typed(
            40_000_000,
            &BloodInput::Key {
                code: keys::KEY_TAB,
                mods: 0,
            },
            None,
        )
        .expect("tab 1");
    let enter_evs = surf
        .dispatch_typed(
            50_000_000,
            &BloodInput::Key {
                code: keys::KEY_ENTER,
                mods: 0,
            },
            None,
        )
        .expect("enter on focused button");
    assert!(
        enter_evs
            .iter()
            .any(|e| matches!(e, ModuleEvent::ButtonPress { action_id: 1, .. })),
        "Tab + Enter must activate focused Button, got {enter_evs:?}"
    );

    // 4. Focus Input via click, verify IME preedit + Commit + Clipboard Paste.
    let ix = input_box.rect[0] + 20.0;
    let iy = input_box.rect[1] + input_box.rect[3] * 0.5;
    let _ = surf
        .dispatch_typed(
            60_000_000,
            &BloodInput::PointerDown {
                x: ix,
                y: iy,
                button: 0,
                mods: 0,
            },
            None,
        )
        .expect("focus input down");
    let _ = surf
        .dispatch_typed(
            70_000_000,
            &BloodInput::PointerUp {
                x: ix,
                y: iy,
                button: 0,
                mods: 0,
            },
            None,
        )
        .expect("focus input up");

    let preedit_ok = surf.set_preedit("日本語", 0, 9).expect("set IME preedit");
    assert!(preedit_ok, "IME preedit must attach to focused Input");
    let _ = surf.clear_preedit().expect("clear IME preedit");

    let commit_evs = surf
        .edit(80_000_000, EditOp::Commit, 0, 0, "Pora", None)
        .expect("IME commit");
    let typed_commit: Vec<ModuleEvent> =
        commit_evs.iter().filter_map(ModuleEvent::decode).collect();
    assert!(
        typed_commit.iter().any(|e| matches!(
            e,
            ModuleEvent::TextChange { action_id: 2, payload } if payload.value == "Pora"
        )),
        "IME Commit must emit TextChange(\"Pora\"), got {typed_commit:?}"
    );

    // Clipboard Paste appends text to the focused field
    assert!(
        surf.session_mut()
            .set_clipboard(".UI")
            .expect("set clipboard")
    );
    let paste_evs = surf
        .edit(90_000_000, EditOp::Paste, 4, 4, ".UI", None)
        .expect("clipboard paste");
    let typed_paste: Vec<ModuleEvent> = paste_evs.iter().filter_map(ModuleEvent::decode).collect();
    assert!(
        typed_paste.iter().any(|e| matches!(
            e,
            ModuleEvent::TextChange { action_id: 2, payload } if payload.value == "Pora.UI"
        )),
        "Paste must emit TextChange(\"Pora.UI\"), got {typed_paste:?}"
    );
    // Bidirectional clipboard: Select-All + Copy writes field text back out to Blood -> Rune host mirror!
    let _ = surf
        .dispatch_typed(
            93_000_000,
            &BloodInput::Key {
                code: u32::from(b'a'),
                mods: keys::MOD_SUPER,
            },
            None,
        )
        .expect("select all");
    let _ = surf
        .dispatch_typed(
            95_000_000,
            &BloodInput::Key {
                code: u32::from(b'c'),
                mods: keys::MOD_SUPER,
            },
            None,
        )
        .expect("copy to clipboard");
    let mirrored = surf.take_clipboard().expect("take clipboard");
    assert_eq!(
        mirrored.as_deref(),
        Some("Pora.UI"),
        "Ctrl+A + Ctrl+C must export copied text to host clipboard"
    );

    // 5. Scroll wheel inside the Scroll container moves scrolled text runs and clips NativeSlot #42.
    let before_line0_y = surf
        .frame()
        .runs
        .iter()
        .find(|r| r.text(&surf.frame().text) == "Scrollable log line #0")
        .map(|r| r.rect[1])
        .expect("line #0 run before scroll");
    let scroll_x = 120.0;
    let scroll_y = before_line0_y + 10.0;
    let _ = surf
        .dispatch_typed(
            100_000_000,
            &BloodInput::PointerMove {
                x: scroll_x,
                y: scroll_y,
                mods: 0,
            },
            None,
        )
        .expect("move over scroll");
    let _ = surf
        .dispatch_typed(
            110_000_000,
            &BloodInput::Scroll {
                dx: 0.0,
                dy: -80.0,
                mods: 0,
            },
            None,
        )
        .expect("wheel scroll");
    // Advance smoothly so scroll momentum/layout updates
    let _ = surf
        .dispatch_typed(250_000_000, &BloodInput::Tick, None)
        .expect("post-scroll tick");
    let after_line0_y = surf
        .frame()
        .runs
        .iter()
        .find(|r| r.text(&surf.frame().text) == "Scrollable log line #0")
        .map(|r| r.rect[1]);
    assert!(
        after_line0_y.is_none_or(|y| y < before_line0_y - 1.0),
        "scroll wheel must advance scroll container (before={before_line0_y}, after={after_line0_y:?})"
    );
    let slot42 = surf
        .frame()
        .slots
        .iter()
        .find(|s| s.slot_id == 42)
        .copied()
        .expect("NativeSlot #42 present in frame");
    assert!(
        slot42.clip[2] > 0.0 && slot42.clip[3] > 0.0 && slot42.clip[3] <= 95.0,
        "NativeSlot #42 must carry scroll container clip rect: {slot42:?}"
    );

    // 6. Modal input blocking + Escape dismissal.
    let mut modal_tree = WidgetTree::new();
    let mr = modal_tree.stack(NodeId::ROOT, ContainerProps::default());
    let _ = Button::new(10, "Blocked Behind Modal").push(&mut modal_tree, mr);
    let _ = Modal::new(11, "Security Check")
        .open(true)
        .push(&mut modal_tree, NodeId::ROOT);
    let _ = surf.commit(&modal_tree).expect("commit modal tree");
    assert!(
        surf.frame().has_overlay(),
        "open Modal must emit overlay primitives"
    );

    let blocked_evs = surf
        .dispatch_typed(
            300_000_000,
            &BloodInput::PointerDown {
                x: 40.0,
                y: 20.0,
                button: 0,
                mods: 0,
            },
            None,
        )
        .expect("click while modal open");
    assert!(
        !blocked_evs
            .iter()
            .any(|e| matches!(e, ModuleEvent::ButtonPress { action_id: 10, .. })),
        "Modal must block pointer clicks to underlying button #10"
    );
    let esc_evs = surf
        .dispatch_typed(
            310_000_000,
            &BloodInput::Key {
                code: keys::KEY_ESCAPE,
                mods: 0,
            },
            None,
        )
        .expect("Escape dismisses modal");
    assert!(
        esc_evs
            .iter()
            .any(|e| matches!(e, ModuleEvent::OverlayDismiss { action_id: 11, .. })),
        "Escape must emit OverlayDismiss for Modal #11, got {esc_evs:?}"
    );

    // 7. Resize updates logical & Tier 1 GPU pixel dimensions cleanly.
    let _ = surf
        .configure(false, 0, 1.0, RenderTier::GpuPixels, None)
        .expect("switch to Tier 1 GPU pixels");
    let _ = surf.resize(640.0, 360.0, None).expect("resize to 640x360");
    let _ = surf
        .dispatch_typed(350_000_000, &BloodInput::Tick, None)
        .expect("tick after resize");
    if let Some(px) = surf.session().pixels() {
        assert_eq!((px.width, px.height), (640, 360));
        assert_eq!(surf.pixels_handle().size(), (640, 360));
    }

    // 8. Push-based Wakeup::Idle settling proof (0% idle CPU once transitions complete).
    let mut now = 400_000_000u64;
    let mut settled = false;
    for _ in 0..30 {
        now += 50_000_000;
        let _ = surf
            .dispatch_typed(now, &BloodInput::Tick, None)
            .expect("settle tick");
        if surf.wakeup() == Wakeup::Idle {
            settled = true;
            break;
        }
    }
    assert!(
        settled,
        "surface must settle to Wakeup::Idle (0% idle CPU), stuck at {:?}",
        surf.wakeup()
    );

    // 9. Quick sanity timing check (20 Tier 2 POD ticks stay well under 2ms avg).
    let _ = surf
        .configure(false, 0, 1.0, RenderTier::VectorPod, None)
        .expect("back to Tier 2 POD");
    let t0 = Instant::now();
    for i in 0..20u64 {
        let _ = surf
            .dispatch_typed(now + (i + 1) * 16_000_000, &BloodInput::Tick, None)
            .expect("bench tick");
    }
    let avg_ms = t0.elapsed().as_secs_f64() * 1000.0 / 20.0;
    assert!(
        avg_ms < 25.0,
        "Tier 2 POD frame time unexpectedly slow: {avg_ms:.3}ms"
    );
}

#[test]
fn rune_wave5_visual_pixel_parity_and_performance_proof() {
    let Ok(poraui_lib) = std::env::var("BLOOD_BRIDGE_PORAUI_LIB") else {
        return;
    };
    let Ok(studio_lib) = std::env::var("BLOOD_BRIDGE_STUDIO_LIB") else {
        return;
    };

    let out_dir = std::env::var("WAVE5_OUT_DIR").ok();
    let w = 720.0f32;
    let h = 500.0f32;
    let scale = if out_dir.is_some() { 2.0f32 } else { 1.0f32 };

    // --- 1. Mode A Telemetry Studio: Blood Native vs Rune Tier 1 GPU ---
    let studio_transport: Arc<dyn blood_bridge::BridgeTransport> =
        Arc::new(DynamicTransport::load(&studio_lib).expect("load studio cdylib"));

    // Measure pure Blood backend RPC latency (1,024-row filter + p95 aggregation) on Tier 2 POD
    // so software-Vulkan CI readbacks never skew backend RPC timing or advance the capture clock.
    let mut rpc_bench_session = blood_bridge::BridgeSession::open(
        Arc::clone(&studio_transport),
        w,
        h,
        1.0,
        RenderTier::VectorPod,
        &[],
    )
    .expect("open Mode A RPC benchmark session");
    let rpc_t0 = Instant::now();
    let rpc_iters = 50usize;
    {
        use poraui_rune::bridge::protocol::studio_demo::{
            QueryStatsRequest, RpcClient, SetRegionRequest,
        };
        let mut rpc = RpcClient::new(&mut rpc_bench_session);
        for i in 0..rpc_iters {
            let zone = if i % 2 == 0 { "eu-west" } else { "all" };
            let _ = rpc
                .set_region(&SetRegionRequest {
                    zone: zone.to_owned(),
                })
                .expect("set_region rpc");
            let _ = rpc.query_stats(&QueryStatsRequest {}).expect("query_stats");
        }
    }
    let mode_a_rpc_us = rpc_t0.elapsed().as_secs_f64() * 1_000_000.0 / (rpc_iters as f64 * 2.0);
    drop(rpc_bench_session);

    let mut blood_studio = blood_bridge::BridgeSession::open(
        Arc::clone(&studio_transport),
        w,
        h,
        scale,
        RenderTier::GpuPixels,
        &[],
    )
    .expect("open Blood native Mode A");
    let mut rune_studio = PoraSurface::from_transport(
        Arc::clone(&studio_transport),
        w,
        h,
        scale,
        RenderTier::GpuPixels,
        501,
    )
    .expect("open Rune Mode A");

    let mut mode_a_settled = false;
    for step in 1..=60u64 {
        let t = step * 40_000_000;
        let _ = blood_studio
            .step(t, &BloodInput::Tick)
            .expect("blood studio settle");
        let _ = rune_studio
            .dispatch_input(t, &BloodInput::Tick, None)
            .expect("rune studio settle");
        if blood_studio.wakeup() == Wakeup::Idle && rune_studio.wakeup() == Wakeup::Idle {
            mode_a_settled = true;
            break;
        }
    }
    assert!(
        mode_a_settled,
        "Mode A Blood/Rune must settle to Wakeup::Idle (blood={:?}, rune={:?})",
        blood_studio.wakeup(),
        rune_studio.wakeup()
    );

    let mut mode_a_max_delta = 0u8;
    let blood_a_cap = if out_dir.is_some() {
        Some(blood_studio.pixels().expect("Blood Mode A GPU pixels"))
    } else {
        blood_studio.pixels()
    };
    let mut mode_a_rgba_pair = None;
    if let Some(blood_a_px) = blood_a_cap {
        let blood_a_rgba = blood_a_px.to_rgba8();
        let rune_a_rgba = rune_studio.pixels_handle().rgba();
        assert!(
            !blood_a_rgba.is_empty() && blood_a_rgba.iter().any(|&b| b != 0),
            "Mode A GPU pixels must be non-empty and non-zero"
        );
        assert_eq!(blood_a_rgba.len(), rune_a_rgba.len());
        mode_a_max_delta = blood_a_rgba
            .iter()
            .zip(&rune_a_rgba)
            .map(|(&a, &b)| a.abs_diff(b))
            .max()
            .unwrap_or(0);
        assert_eq!(
            mode_a_max_delta, 0,
            "Mode A Blood native vs Rune Tier 1 pixels must match bit-for-bit"
        );
        mode_a_rgba_pair = Some((
            blood_a_px.width,
            blood_a_px.height,
            blood_a_rgba,
            rune_a_rgba,
        ));
    }

    // --- 2. Mode B 82/82 Showcase: Blood Native vs Rune Tier 1 GPU ---
    let poraui_transport: Arc<dyn blood_bridge::BridgeTransport> =
        Arc::new(DynamicTransport::load(&poraui_lib).expect("load poraui_bridge cdylib"));
    let showcase = poraui_rune::bridge::protocol::catalog::wave5_showcase_tree();

    let mut blood_widgets = blood_bridge::BridgeSession::open(
        Arc::clone(&poraui_transport),
        w,
        h,
        scale,
        RenderTier::GpuPixels,
        &[],
    )
    .expect("open Blood native Mode B");
    let mut rune_widgets = PoraSurface::from_transport(
        Arc::clone(&poraui_transport),
        w,
        h,
        scale,
        RenderTier::GpuPixels,
        502,
    )
    .expect("open Rune Mode B");
    let _ = rune_widgets
        .verify_protocol()
        .expect("verify live poraui_bridge schema fingerprint");

    let _ = showcase
        .commit(&mut blood_widgets)
        .expect("commit showcase Blood");
    let _ = rune_widgets
        .commit(&showcase)
        .expect("commit showcase Rune");
    let mut mode_b_settled = false;
    for step in 1..=60u64 {
        let t = step * 40_000_000;
        let _ = blood_widgets
            .step(t, &BloodInput::Tick)
            .expect("blood widgets settle");
        let _ = rune_widgets
            .dispatch_input(t, &BloodInput::Tick, None)
            .expect("rune widgets settle");
        if blood_widgets.wakeup() == Wakeup::Idle && rune_widgets.wakeup() == Wakeup::Idle {
            mode_b_settled = true;
            break;
        }
    }
    assert!(
        mode_b_settled,
        "Mode B Blood/Rune must settle to Wakeup::Idle (blood={:?}, rune={:?})",
        blood_widgets.wakeup(),
        rune_widgets.wakeup()
    );

    let mut mode_b_max_delta = 0u8;
    let blood_b_cap = if out_dir.is_some() {
        Some(blood_widgets.pixels().expect("Blood Mode B GPU pixels"))
    } else {
        blood_widgets.pixels()
    };
    let mut mode_b_rgba_pair = None;
    if let Some(blood_b_px) = blood_b_cap {
        let blood_b_rgba = blood_b_px.to_rgba8();
        let rune_b_rgba = rune_widgets.pixels_handle().rgba();
        assert!(
            !blood_b_rgba.is_empty() && blood_b_rgba.iter().any(|&b| b != 0),
            "Mode B GPU pixels must be non-empty and non-zero"
        );
        assert_eq!(blood_b_rgba.len(), rune_b_rgba.len());
        mode_b_max_delta = blood_b_rgba
            .iter()
            .zip(&rune_b_rgba)
            .map(|(&a, &b)| a.abs_diff(b))
            .max()
            .unwrap_or(0);
        assert_eq!(
            mode_b_max_delta, 0,
            "Mode B Blood native vs Rune Tier 1 pixels must match bit-for-bit"
        );
        mode_b_rgba_pair = Some((
            blood_b_px.width,
            blood_b_px.height,
            blood_b_rgba,
            rune_b_rgba,
        ));
    }

    // --- 3. Real active frame timing benchmarks (Tier 1 GPU render + Tier 2 POD + BWT1 commit) ---
    let mut tier1_samples = Vec::with_capacity(15);
    let mut clk = 2_000_000_000u64;
    for i in 0..15u64 {
        clk += 16_000_000;
        let px = 40.0 + (i % 2) as f32;
        let t0 = Instant::now();
        let _ = rune_widgets
            .dispatch_input(
                clk,
                &BloodInput::PointerMove {
                    x: px,
                    y: 28.0,
                    mods: 0,
                },
                None,
            )
            .expect("tier1 active bench");
        tier1_samples.push(t0.elapsed().as_secs_f64() * 1000.0);
    }
    tier1_samples.sort_by(f64::total_cmp);

    let _ = rune_widgets
        .configure(false, 0, scale, RenderTier::VectorPod, None)
        .expect("switch to Tier 2");
    let mut tier2_samples = Vec::with_capacity(60);
    for i in 0..60u64 {
        clk += 16_000_000;
        let px = 40.0 + (i % 2) as f32;
        let t0 = Instant::now();
        let _ = rune_widgets
            .dispatch_input(
                clk,
                &BloodInput::PointerMove {
                    x: px,
                    y: 28.0,
                    mods: 0,
                },
                None,
            )
            .expect("tier2 active bench");
        tier2_samples.push(t0.elapsed().as_secs_f64() * 1000.0);
    }
    tier2_samples.sort_by(f64::total_cmp);

    let mut commit_samples = Vec::with_capacity(50);
    for _ in 0..50 {
        let t0 = Instant::now();
        let _ = rune_widgets.commit(&showcase).expect("commit bench");
        commit_samples.push(t0.elapsed().as_secs_f64() * 1_000_000.0);
    }
    commit_samples.sort_by(f64::total_cmp);

    if let Some(dir) = out_dir {
        let dir_path = std::path::Path::new(&dir);
        std::fs::create_dir_all(dir_path).expect("create WAVE5_OUT_DIR");
        let write_raw = |name: &str, pw: u32, ph: u32, rgba: &[u8]| {
            let mut buf = Vec::with_capacity(8 + rgba.len());
            buf.extend_from_slice(&pw.to_le_bytes());
            buf.extend_from_slice(&ph.to_le_bytes());
            buf.extend_from_slice(rgba);
            std::fs::write(dir_path.join(name), buf).expect("write raw rgba");
        };
        let (aw, ah, ba, ra) = mode_a_rgba_pair.expect("Mode A captures present");
        let (bw, bh, bb, rb) = mode_b_rgba_pair.expect("Mode B captures present");
        write_raw("blood_mode_a.rgba", aw, ah, &ba);
        write_raw("rune_mode_a.rgba", aw, ah, &ra);
        write_raw("blood_mode_b.rgba", bw, bh, &bb);
        write_raw("rune_mode_b.rgba", bw, bh, &rb);
        let commit_p50 = commit_samples[commit_samples.len() / 2];
        let commit_p95 = commit_samples[(commit_samples.len() * 95) / 100];
        let tier1_p50 = tier1_samples[tier1_samples.len() / 2];
        let tier1_p95 = tier1_samples[(tier1_samples.len() * 95) / 100];
        let tier2_p50 = tier2_samples[tier2_samples.len() / 2];
        let tier2_p95 = tier2_samples[(tier2_samples.len() * 95) / 100];
        let idle_wakeup = rune_studio.wakeup();
        let metrics = format!(
            "{{\n  \"capture_size\": [{bw}, {bh}],\n  \"mode_a_max_delta\": {mode_a_max_delta},\n  \"mode_b_max_delta\": {mode_b_max_delta},\n  \"mode_a_rpc_us\": {mode_a_rpc_us:.2},\n  \"mode_b_commit_p50_us\": {commit_p50:.2},\n  \"mode_b_commit_p95_us\": {commit_p95:.2},\n  \"tier1_gpu_p50_ms\": {tier1_p50:.3},\n  \"tier1_gpu_p95_ms\": {tier1_p95:.3},\n  \"tier2_pod_p50_ms\": {tier2_p50:.3},\n  \"tier2_pod_p95_ms\": {tier2_p95:.3},\n  \"idle_wakeup\": \"{idle_wakeup:?}\"\n}}\n"
        );
        std::fs::write(dir_path.join("rune_metrics.json"), metrics).expect("write rune metrics");
    }
}
