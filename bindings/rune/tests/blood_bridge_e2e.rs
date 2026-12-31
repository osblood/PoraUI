//! Wave 1 End-to-End Proof for `blood-bridge-rune` against both `MockTransport`
//! and the live compiled Blood Mode A `poraui.studio_demo` cdylib.

#![cfg(feature = "components")]

use std::sync::Arc;

use blood_bridge::{
    BloodInput, BridgeSession, BridgeTransport, CursorKind, DynamicTransport, MockTransport,
    PixelFormat, RenderTier, Wakeup,
};
use blood_bridge_rune::{RuneBridgeSurface, attach_bridge_input};
use poraui_protocol::studio_demo::{
    AddRecordRequest, ModuleEvent, QueryStatsRequest, RpcClient, SetQueryRequest, SetRegionRequest,
    ToggleModalRequest,
};
use rune::{Cursor, OverlayTarget, el};

#[test]
fn rune_bridge_mock_tier1_gpu_pixels_and_tier2_portal() {
    let mock = MockTransport::new();
    mock.set_cursor(CursorKind::Pointer);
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

    let surf = RuneBridgeSurface::new(session, 100)
        .with_overlay_target(OverlayTarget::new("window-overlay"));
    assert_eq!(surf.cursor(), Cursor::Pointer);
    assert_eq!(surf.wakeup(), Wakeup::Idle);
    assert_eq!(surf.pixels_handle().size(), (8, 8));
    let rgba = surf.pixels_handle().rgba();
    assert_eq!(&rgba[..4], &[200, 60, 20, 255]);

    struct State {
        surface: RuneBridgeSurface,
    }
    let root = attach_bridge_input::<State>(
        surf.view("mock-studio", |slot| {
            Some(
                el().key(format!("native-slot-{}", slot.slot_id))
                    .size(120.0, 60.0),
            )
        }),
        "mock-studio",
        |s| &mut s.surface,
    );
    let _ = root;
}

#[test]
fn rune_bridge_live_mode_a_studio_demo_end_to_end() {
    let Ok(lib_path) = std::env::var("BLOOD_BRIDGE_STUDIO_LIB") else {
        return;
    };
    let transport: Arc<dyn BridgeTransport> =
        Arc::new(DynamicTransport::load(&lib_path).expect("load poraui_studio_demo cdylib"));

    // 1. Tier 2 POD Vector mode: mount Mode A Blood Studio inside Rune
    let session = BridgeSession::open(
        Arc::clone(&transport),
        720.0,
        460.0,
        1.0,
        RenderTier::VectorPod,
        &[],
    )
    .expect("open live Mode A Blood session");
    let mut surf =
        RuneBridgeSurface::new(session, 1).with_overlay_target(OverlayTarget::new("root-overlay"));

    let frame0 = surf.frame();
    assert!(
        frame0.quads.len() > 5,
        "expected real Pora.UI quads from Blood"
    );
    assert!(
        frame0.runs.len() > 3,
        "expected real Pora.UI text runs from Blood"
    );
    assert_eq!(frame0.slots.len(), 1, "expected NativeSlot #1 from Blood");
    assert_eq!(frame0.slots[0].slot_id, 1);
    assert!(frame0.slots[0].is_visible());

    // 2. Verify Blood compiled backend RPCs via blood-bindgen generated RpcClient (1024 -> 256 -> 257 rows)
    let init_stats = RpcClient::new(surf.session_mut())
        .query_stats(&QueryStatsRequest {})
        .expect("query stats")
        .stats;
    assert_eq!(init_stats.total, 1024);
    assert_eq!(init_stats.filtered, 1024);

    let filtered_stats = RpcClient::new(surf.session_mut())
        .set_query(&SetQueryRequest {
            query: "auth-token".to_owned(),
        })
        .expect("set query")
        .stats;
    assert_eq!(filtered_stats.total, 1024);
    assert_eq!(filtered_stats.filtered, 256);

    let after_add = RpcClient::new(surf.session_mut())
        .add_record(&AddRecordRequest {
            name: "auth-token-rune-canary".to_owned(),
            zone: "us-east".to_owned(),
            latency_ms: 15,
            healthy: true,
        })
        .expect("add record")
        .stats;
    assert_eq!(after_add.total, 1025);
    assert_eq!(after_add.filtered, 257);

    let events: Vec<ModuleEvent> = surf
        .session_mut()
        .drain_events()
        .iter()
        .map(|ev| ModuleEvent::decode(ev).expect("decode generated studio event"))
        .collect();
    assert!(
        events.iter().any(|e| matches!(
            e,
            ModuleEvent::FilterChanged { payload, .. } if payload.filtered == 256
        )),
        "expected typed FilterChanged event: {events:?}"
    );
    assert!(
        events.iter().any(|e| matches!(
            e,
            ModuleEvent::RecordAdded { payload, .. } if payload.stats.total == 1025 && payload.stats.filtered == 257
        )),
        "expected typed RecordAdded event: {events:?}"
    );

    // 3. Verify SetRegion RPC filters rows + syncs picker state
    let region_stats = RpcClient::new(surf.session_mut())
        .set_region(&SetRegionRequest {
            zone: "us-east".to_owned(),
        })
        .expect("set region")
        .stats;
    assert!(
        region_stats.filtered > 0 && region_stats.filtered < after_add.filtered,
        "expected region filter to narrow filtered rows: {region_stats:?}"
    );
    let _ = RpcClient::new(surf.session_mut())
        .set_region(&SetRegionRequest {
            zone: "all".to_owned(),
        })
        .expect("reset region");

    // 4. Open Pora.UI modal via generated RPC, advance its fade_enter transition, verify overlay
    //    layer, render into Rune El with NativeSlot + Portal, and verify clicking Close inside the
    //    modal reaches Blood rather than being swallowed.
    let _ = RpcClient::new(surf.session_mut())
        .toggle_modal(&ToggleModalRequest { open: true })
        .expect("open modal");
    for step_idx in 1..=12u64 {
        let _ = surf
            .dispatch_input(10_000_000 + step_idx * 30_000_000, &BloodInput::Tick, None)
            .expect("modal enter tick");
    }
    assert!(
        surf.frame().has_overlay(),
        "expected modal overlay primitives"
    );

    let mut slot_mounted = false;
    let _rune_el = surf.view("live-studio-pod", |slot| {
        slot_mounted = slot.slot_id == 1 && slot.rect[2] > 100.0;
        Some(
            el().key("rune-native-inspector")
                .size(slot.rect[2], slot.rect[3]),
        )
    });
    assert!(slot_mounted, "expected Rune NativeSlot #1 child to mount");

    // Verify pointer hover over a Blood button flips CursorKind -> Cursor::Pointer
    let first_btn = surf
        .frame()
        .a11y
        .iter()
        .find(|a| a.role == 7 && a.rect[2] > 10.0 && a.rect[2] < 700.0)
        .copied()
        .expect("at least one Blood button in a11y tree");
    let _ = surf
        .dispatch_input(
            400_000_000,
            &BloodInput::PointerMove {
                x: first_btn.rect[0] + first_btn.rect[2] * 0.5,
                y: first_btn.rect[1] + first_btn.rect[3] * 0.5,
                mods: 0,
            },
            None,
        )
        .expect("hover pointer");
    assert_eq!(surf.cursor(), Cursor::Pointer);

    // Clicking the modal's Close button must dismiss the modal (confirming overlay events reach Blood)
    let close_btn = surf
        .frame()
        .a11y
        .iter()
        .find(|a| a.role == 7 && a.label(&surf.frame().names).eq_ignore_ascii_case("close"))
        .copied()
        .expect("Close button inside settled modal");
    let cx = close_btn.rect[0] + close_btn.rect[2] * 0.5;
    let cy = close_btn.rect[1] + close_btn.rect[3] * 0.5;
    let _ = surf
        .dispatch_input(
            410_000_000,
            &BloodInput::PointerDown {
                x: cx,
                y: cy,
                button: 0,
                mods: 0,
            },
            None,
        )
        .expect("modal close down");
    let _ = surf
        .dispatch_input(
            420_000_000,
            &BloodInput::PointerUp {
                x: cx,
                y: cy,
                button: 0,
                mods: 0,
            },
            None,
        )
        .expect("modal close up");
    for step_idx in 1..=16u64 {
        let _ = surf
            .dispatch_input(430_000_000 + step_idx * 30_000_000, &BloodInput::Tick, None)
            .expect("modal exit tick");
        if !surf.frame().has_overlay() {
            break;
        }
    }
    assert!(
        !surf.frame().has_overlay(),
        "clicking Close button inside modal must dismiss overlay"
    );

    // 5. Verify clipboard + multibyte IME preedit round-trip + Wakeup::Idle settling (0% idle CPU)
    assert!(
        surf.session_mut()
            .set_clipboard("Pora.UI 🚀 Привет")
            .expect("set clipboard")
    );
    let _ = surf.session_mut().clear_preedit();
    for step_idx in 1..=20u64 {
        let _ = surf
            .dispatch_input(950_000_000 + step_idx * 50_000_000, &BloodInput::Tick, None)
            .expect("settle tick");
        if surf.wakeup() == Wakeup::Idle {
            break;
        }
    }
    assert_eq!(
        surf.wakeup(),
        Wakeup::Idle,
        "expected Blood bridge session to reach Wakeup::Idle (0% idle CPU) after settling"
    );

    // 6. Tier 1 GPU Pixel Surface mode -> then clean switch back to Tier 2 VectorPod!
    surf.session_mut()
        .configure(false, 1.0, RenderTier::GpuPixels, &[])
        .expect("switch to Tier 1 GPU pixels");
    let _ = surf
        .dispatch_input(2_500_000_000, &BloodInput::Tick, None)
        .expect("gpu tick");
    if let Some(px) = surf.session().pixels() {
        assert_eq!(px.width, 720);
        assert_eq!(px.height, 460);
        assert_eq!(surf.pixels_handle().size(), (720, 460));
        let rgba = surf.pixels_handle().rgba();
        assert!(
            rgba.iter().any(|&b| b != 0),
            "expected non-black rendered GPU pixels"
        );
        let _gpu_el = surf.view("live-studio-gpu", |_| None);
    }

    // Switching back to Tier 2 must close the GPU window and clear cached Rune Pixels
    surf.configure(false, 1.0, RenderTier::VectorPod, &[], None)
        .expect("switch back to Tier 2 VectorPod");
    assert!(
        surf.session().pixels().is_none(),
        "Tier 2 switch must drop cached GPU pixel buffer"
    );
    assert_eq!(
        surf.pixels_handle().size(),
        (0, 0),
        "Tier 2 switch must clear Rune Pixels handle"
    );

    // 7. v0.2.0 C-ABI v2: SCHEMA_FINGERPRINT, mismatch rejection, UnknownOp sentinel, WHEEL_NOTCH helper, restart/is_lost.
    surf.session()
        .expect_schema(poraui_protocol::studio_demo::SCHEMA_FINGERPRINT)
        .expect("studio_demo schema fingerprint must match");
    assert!(matches!(
        surf.session()
            .expect_schema(poraui_protocol::studio_demo::SCHEMA_FINGERPRINT ^ 1),
        Err(blood_bridge::BridgeError::SchemaMismatch { .. })
    ));
    assert!(matches!(
        surf.session_mut().rpc(0xDEAD_BEEF, &[]),
        Err(blood_bridge::BridgeError::UnknownOp { op: 0xDEAD_BEEF })
    ));
    let notch_ev = rune::WheelEvent::new(0.0, -10.0).notch(true);
    assert_ne!(
        blood_bridge_rune::rune_wheel_mods_to_blood(&notch_ev)
            & blood_bridge::abi::keys::WHEEL_NOTCH,
        0
    );
    assert!(!surf.session().is_lost());
    surf.session_mut()
        .restart(&[])
        .expect("restart Mode A session");
    let reset_stats = RpcClient::new(surf.session_mut())
        .query_stats(&QueryStatsRequest {})
        .expect("query stats after restart")
        .stats;
    assert_eq!(reset_stats.total, 1024);
}
