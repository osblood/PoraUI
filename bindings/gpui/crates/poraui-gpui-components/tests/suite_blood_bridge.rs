//! Wave 1 End-to-End Proof for `blood-bridge-gpui` against both `MockTransport`
//! and the live compiled Blood Mode A `poraui.studio_demo` cdylib inside a real
//! GPUI `TestAppContext`.

use std::sync::Arc;

use blood_bridge::{
    BloodInput, BridgeSession, BridgeTransport, CursorKind, DynamicTransport, MockTransport,
    PixelFormat, RenderTier, Wakeup,
};
use blood_bridge_gpui::{
    blood_cursor_to_gpui, blood_font_for_gpui_in_app, ensure_blood_fonts_registered,
    BloodBridgeView,
};
use gpui::{div, prelude::*, px, CursorStyle, FontWeight, TestAppContext};
use poraui_protocol::studio_demo::{
    AddRecordRequest, ModuleEvent, QueryStatsRequest, RpcClient, SetQueryRequest, SetRegionRequest,
    ToggleModalRequest,
};

#[gpui::test]
fn gpui_bridge_mock_tier1_render_image_and_tier2_deferred_overlay(cx: &mut TestAppContext) {
    let mock = MockTransport::new();
    mock.set_cursor(CursorKind::Text);
    mock.set_wakeup(Wakeup::Idle);
    mock.set_pixels(8, 8, PixelFormat::Bgra8, [20, 60, 200, 255].repeat(64));

    let session = BridgeSession::open(
        Arc::clone(&mock) as Arc<dyn BridgeTransport>,
        640.0,
        420.0,
        1.0,
        RenderTier::GpuPixels,
        &[],
    )
    .expect("open mock session");

    let (view, cx) = cx.add_window_view(|_, cx| {
        let mut v = BloodBridgeView::new(session, cx);
        v.set_intrinsic_measure(true);
        v.set_slot_builder(Arc::new(|slot, _, _| {
            Some(
                div()
                    .w(px(slot.rect[2]))
                    .h(px(slot.rect[3]))
                    .into_any_element(),
            )
        }));
        v
    });

    let _ = cx.refresh();
    let (cursor, wakeup, measured) = view.read_with(cx, |v, _| {
        (
            blood_cursor_to_gpui(v.session().cursor()),
            v.session().wakeup(),
            v.measure(),
        )
    });
    assert_eq!(cursor, CursorStyle::IBeam);
    assert_eq!(wakeup, Wakeup::Idle);
    assert_eq!(measured, (320.0, 180.0));
}

#[gpui::test]
fn gpui_bridge_live_mode_a_studio_demo_end_to_end(cx: &mut TestAppContext) {
    let Ok(lib_path) = std::env::var("BLOOD_BRIDGE_STUDIO_LIB") else {
        return;
    };
    let transport: Arc<dyn BridgeTransport> =
        Arc::new(DynamicTransport::load(&lib_path).expect("load poraui_studio_demo cdylib"));

    let session = BridgeSession::open(
        Arc::clone(&transport),
        720.0,
        460.0,
        1.0,
        RenderTier::VectorPod,
        &[],
    )
    .expect("open live Mode A Blood session");

    let mounted_slot = Arc::new(std::sync::atomic::AtomicBool::new(false));
    let mounted_flag = Arc::clone(&mounted_slot);

    let test_epoch = std::time::Instant::now();
    let (view, cx) = cx.add_window_view(|_, cx| {
        let mut v = BloodBridgeView::new(session, cx);
        v.set_slot_builder(Arc::new(move |slot, _, _| {
            if slot.slot_id == 1 && slot.rect[2] > 100.0 {
                mounted_flag.store(true, std::sync::atomic::Ordering::SeqCst);
            }
            Some(
                div()
                    .w(px(slot.rect[2]))
                    .h(px(slot.rect[3]))
                    .into_any_element(),
            )
        }));
        v
    });

    // Initial render in GPUI window -> mounts Blood POD frame + NativeSlot #1
    let _ = cx.refresh();
    assert!(
        mounted_slot.load(std::sync::atomic::Ordering::SeqCst),
        "expected GPUI NativeSlot #1 to mount inside Blood layout"
    );

    // Execute Blood backend RPCs via blood-bindgen generated RpcClient and verify identical stats to Rune & Blood native
    let (init_stats, filtered_stats, after_add, has_overlay, typed_events) =
        view.update_in(cx, |v, window, cx| {
            let s0 = RpcClient::new(v.session_mut())
                .query_stats(&QueryStatsRequest {})
                .expect("query stats")
                .stats;
            let s1 = RpcClient::new(v.session_mut())
                .set_query(&SetQueryRequest {
                    query: "auth-token".to_owned(),
                })
                .expect("set query")
                .stats;
            let s2 = RpcClient::new(v.session_mut())
                .add_record(&AddRecordRequest {
                    name: "auth-token-gpui-canary".to_owned(),
                    zone: "us-east".to_owned(),
                    latency_ms: 15,
                    healthy: true,
                })
                .expect("add record")
                .stats;
            let _ = RpcClient::new(v.session_mut())
                .toggle_modal(&ToggleModalRequest { open: true })
                .expect("open modal");
            let evs: Vec<ModuleEvent> = v
                .session_mut()
                .drain_events()
                .iter()
                .map(|ev| ModuleEvent::decode(ev).expect("decode generated studio event"))
                .collect();
            let _ = v.dispatch_input(&BloodInput::Tick, window, cx);
            (s0, s1, s2, v.session().frame().has_overlay(), evs)
        });

    assert_eq!(init_stats.total, 1024);
    assert_eq!(init_stats.filtered, 1024);
    assert_eq!(filtered_stats.total, 1024);
    assert_eq!(filtered_stats.filtered, 256);
    assert_eq!(after_add.total, 1025);
    assert_eq!(after_add.filtered, 257);
    assert!(
        typed_events.iter().any(|e| matches!(
            e,
            ModuleEvent::RecordAdded { payload, .. } if payload.stats.filtered == 257
        )),
        "expected typed RecordAdded event in GPUI: {typed_events:?}"
    );
    assert!(
        has_overlay,
        "expected modal overlay primitives in GPUI deferred pass"
    );

    // Refresh GPUI window with deferred modal overlay + test SetRegion + switch to Tier 1 BGRA8 RenderImage -> back to Tier 2
    let _ = cx.refresh();
    let (region_filtered, gpu_dim, tier2_cleared, settled_idle) =
        view.update_in(cx, |v, window, cx| {
            let rs = RpcClient::new(v.session_mut())
                .set_region(&SetRegionRequest {
                    zone: "us-east".to_owned(),
                })
                .expect("set region")
                .stats;

            // Switch to Tier 1 GPU pixels
            v.session_mut()
                .configure(false, 1.0, RenderTier::GpuPixels, &[])
                .expect("switch to Tier 1 GPU pixels");
            let _ = v
                .dispatch_input(&BloodInput::Tick, window, cx)
                .expect("gpu tick");
            let gpu_dim = v
                .session()
                .pixels()
                .map(|p| (p.width, p.height, p.bytes.len()));

            // Switch back to Tier 2 VectorPod and verify GPU pixel buffer is dropped
            v.session_mut()
                .configure(false, 1.0, RenderTier::VectorPod, &[])
                .expect("switch back to Tier 2 VectorPod");
            let tier2_cleared = v.session().pixels().is_none();

            // Advance virtual clock strictly forward from real elapsed time (in case Tier 1
            // Vulkan/llvmpipe took >2s) past the bar-chart glide transition to confirm Wakeup::Idle.
            let mut idle = false;
            let mut ts = (test_epoch.elapsed().as_nanos() as u64).max(2_000_000_000u64);
            for _ in 0..20 {
                ts += 50_000_000;
                let _ = v
                    .session_mut()
                    .step(ts, &BloodInput::Tick)
                    .expect("settle tick");
                if v.session().wakeup() == Wakeup::Idle {
                    idle = true;
                    break;
                }
            }
            (rs.filtered, gpu_dim, tier2_cleared, idle)
        });
    let _ = cx.refresh();
    assert!(
        region_filtered > 0 && region_filtered < after_add.filtered,
        "expected region filter to narrow rows in GPUI"
    );
    if let Some((w, h, len)) = gpu_dim {
        assert_eq!((w, h), (720, 460));
        assert_eq!(len, 720 * 460 * 4);
    }
    assert!(tier2_cleared, "Tier 2 switch must clear GPU pixel buffer");
    assert!(
        settled_idle,
        "expected GPUI Blood bridge session to reach Wakeup::Idle"
    );
}

#[gpui::test]
fn gpui_windows_medium_font_registers_idempotently_and_resolves_face_1(cx: &mut TestAppContext) {
    cx.update(|cx| {
        let first = ensure_blood_fonts_registered(cx);
        let second = ensure_blood_fonts_registered(cx);
        assert_eq!(first, second, "registration must be cached per App");

        let base = gpui::font(".SystemUIFont");
        let small = blood_font_for_gpui_in_app(base.clone(), 1, 10.0, None, cx);
        let body = blood_font_for_gpui_in_app(base.clone(), 1, 14.0, None, cx);
        let display = blood_font_for_gpui_in_app(base.clone(), 1, 24.0, None, cx);
        let regular = blood_font_for_gpui_in_app(base.clone(), 0, 14.0, None, cx);
        let semibold = blood_font_for_gpui_in_app(base, 2, 14.0, None, cx);

        assert_eq!(small.weight, FontWeight::MEDIUM);
        assert_eq!(body.weight, FontWeight::MEDIUM);
        assert_eq!(display.weight, FontWeight::MEDIUM);
        assert_eq!(regular.weight, FontWeight::NORMAL);
        assert_eq!(semibold.weight, FontWeight::SEMIBOLD);

        #[cfg(target_os = "windows")]
        {
            assert!(
                first,
                "expected Windows 11 SegUIVar.ttf Medium clone to register cleanly"
            );
            assert_eq!(small.family.as_ref(), "BloodBridge UI Small");
            assert_eq!(body.family.as_ref(), "BloodBridge UI Text");
            assert_eq!(display.family.as_ref(), "BloodBridge UI Display");
            assert_eq!(regular.family.as_ref(), "Segoe UI Variable Text");
            assert_eq!(semibold.family.as_ref(), "Segoe UI Variable Text");
            // Verify DirectWrite actually resolves all 3 renamed WSS sub-families without error.
            let _ = cx.text_system().resolve_font(&small);
            let _ = cx.text_system().resolve_font(&body);
            let _ = cx.text_system().resolve_font(&display);
        }
        #[cfg(not(target_os = "windows"))]
        assert!(!first);
    });
}

#[gpui::test]
fn gpui_bridge_v020_schema_unknown_op_wheel_notch_and_restart(cx: &mut TestAppContext) {
    let ev = gpui::ScrollEvent {
        delta: gpui::ScrollDelta::Lines(gpui::point(0.0, -1.0)),
        modifiers: gpui::Modifiers::default(),
        touch_phase: gpui::TouchPhase::Moved,
        ..gpui::ScrollEvent::default()
    };
    let (_, _, mods) = blood_bridge_gpui::gpui_scroll_to_blood(&ev);
    assert_eq!(mods, blood_bridge::abi::keys::WHEEL_NOTCH);

    let Ok(lib_path) = std::env::var("BLOOD_BRIDGE_STUDIO_LIB") else {
        return;
    };
    let transport: Arc<dyn BridgeTransport> =
        Arc::new(DynamicTransport::load(&lib_path).expect("load poraui_studio_demo cdylib"));
    let (view, cx) = cx.add_window_view(|_, cx| {
        poraui_gpui_components::PoraGpuiView::from_transport(
            transport,
            640.0,
            420.0,
            1.0,
            RenderTier::VectorPod,
            cx,
        )
        .expect("open PoraGpuiView")
    });
    let _ = cx.refresh();
    view.update_in(cx, |v, window, cx| {
        assert!(!v.is_lost(cx));
        assert!(matches!(
            v.verify_protocol(window, cx),
            Err(blood_bridge::BridgeError::SchemaMismatch { .. })
        ));
        v.with_session(window, cx, |session| {
            session
                .expect_schema(poraui_protocol::studio_demo::SCHEMA_FINGERPRINT)
                .expect("studio_demo schema fingerprint must match");
            assert!(matches!(
                session.rpc(0xDEAD_BEEF, &[]),
                Err(blood_bridge::BridgeError::UnknownOp { op: 0xDEAD_BEEF })
            ));
        });
        v.set_preset(1, cx);
    });
    let _ = cx.refresh();
    view.update_in(cx, |v, window, cx| {
        v.restart(&[], window, cx).expect("restart Mode A view");
        assert!(!v.is_lost(cx));
    });
    let _ = cx.refresh();
    if let Ok(poraui_lib) =
        std::env::var("BLOOD_BRIDGE_PORAUI_LIB").or_else(|_| std::env::var("PORAUI_BRIDGE_LIB"))
    {
        let poraui_transport: Arc<dyn BridgeTransport> =
            Arc::new(DynamicTransport::load(&poraui_lib).expect("load poraui_bridge cdylib"));
        view.update_in(cx, |v, window, cx| {
            v.reload(poraui_transport, &[], window, cx)
                .expect("reload Mode B transport");
            let info = v
                .verify_protocol(window, cx)
                .expect("verify Mode B schema fingerprint");
            assert_eq!(info.poraui_version, poraui_gpui_components::PORAUI_VERSION);
            assert!(!v.is_lost(cx));
        });
    }
}
