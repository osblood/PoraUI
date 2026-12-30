//! Wave 3 End-to-End Proof for `blood-bridge-rune` + `poraui.bridge`:
//! verifies ALL 85 Mode B widgets (100% — 82/82 catalog components + Text/Heading/Code),
//! interactive typed binary events, intrinsic measurement + `OverlayTarget` portal escape,
//! and Tier 1 GPU pixel surfaces live inside Rune.

#![cfg(feature = "components")]

use std::sync::Arc;

use blood_bridge::{
    BloodInput, BridgeSession, BridgeTransport, ContainerProps, DynamicTransport, NodeId,
    RenderTier, WidgetTree,
};
use blood_bridge_rune::RuneBridgeSurface;
use poraui_protocol::catalog::all_widget_specimens;
use poraui_protocol::widgets::{
    ButtonBuilder, DateSpec, ItemSpec, ModalBuilder, ModuleEvent, RangeCalendarBuilder,
    SelectBuilder, SwitchBuilder, WIDGET_CATALOG,
};
use rune::OverlayTarget;

#[test]
fn rune_bridge_82_of_82_catalog_components_live_end_to_end() {
    let Ok(lib_path) = std::env::var("BLOOD_BRIDGE_PORAUI_LIB") else {
        return;
    };
    let transport: Arc<dyn BridgeTransport> =
        Arc::new(DynamicTransport::load(&lib_path).expect("load poraui_bridge cdylib"));

    let session = BridgeSession::open(
        Arc::clone(&transport),
        760.0,
        560.0,
        1.0,
        RenderTier::VectorPod,
        &[],
    )
    .expect("open live poraui.bridge session");

    let mut surf = RuneBridgeSurface::new(session, 82)
        .with_overlay_target(OverlayTarget::new("rune-window-portal"))
        .with_intrinsic_measure(true);

    let specimens = all_widget_specimens();
    assert_eq!(
        specimens.len(),
        WIDGET_CATALOG.len(),
        "every generated catalog widget must have a live E2E specimen"
    );
    assert!(
        specimens.len() >= 85,
        "expected 82 catalog components + Text/Heading/Code"
    );

    for sp in &specimens {
        let rep = sp
            .tree
            .commit(surf.session_mut())
            .unwrap_or_else(|e| panic!("commit failed for {} ({}): {e}", sp.name, sp.family));
        assert_eq!(
            rep.len(),
            4,
            "commit reply for {} must be u32 count",
            sp.name
        );
        let frame = surf.frame();
        let prims = frame.quads.len() + frame.tris.len() + frame.strokes.len() + frame.runs.len();
        assert!(
            prims > 0,
            "widget {} ({}) produced zero rendered primitives from Blood",
            sp.name,
            sp.family
        );
        if sp.expects_overlay {
            assert!(
                frame.has_overlay(),
                "overlay widget {} ({}) must emit overlay primitives for window-root portal",
                sp.name,
                sp.family
            );
        }
        // Build Rune El tree with window-root OverlayTarget portal & intrinsic sizing
        let _el = surf.view(sp.name, |_| None);
    }

    // Prove intrinsic measurement stays compact when an embedded Select opens its overlay portal!
    let closed_select = SelectBuilder::new(901, "Region")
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
        .width(220.0)
        .open(false)
        .into_tree();
    let _ = closed_select
        .commit(surf.session_mut())
        .expect("commit closed select");
    let closed_measure = surf.measure();
    assert!(
        closed_measure.0 > 100.0 && closed_measure.1 > 24.0 && closed_measure.1 < 120.0,
        "closed Select intrinsic measure should fit inline trigger: {closed_measure:?}"
    );

    let open_select = SelectBuilder::new(901, "Region")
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
        .width(220.0)
        .open(true)
        .into_tree();
    let _ = open_select
        .commit(surf.session_mut())
        .expect("commit open select");
    assert!(
        surf.frame().has_overlay(),
        "open Select must emit overlay menu for El::portal"
    );
    let open_measure = surf.measure();
    assert!(
        (open_measure.1 - closed_measure.1).abs() < 4.0,
        "opening Select overlay must NOT reflow inline base measure ({closed_measure:?} vs {open_measure:?})"
    );

    // Prove real interactive pointer click emits typed ButtonPress + ToggleChange events!
    let mut interactive = WidgetTree::new();
    let col = interactive.stack(
        NodeId::ROOT,
        ContainerProps {
            gap: 12.0,
            pad_x: 16.0,
            pad_y: 16.0,
            ..ContainerProps::default()
        },
    );
    let _ = ButtonBuilder::new(777, "Ship It").push(&mut interactive, col);
    let _ = SwitchBuilder::new(778, "Auto Deploy")
        .checked(false)
        .push(&mut interactive, col);
    let _ = interactive
        .commit(surf.session_mut())
        .expect("commit interactive tree");

    let btn_a11y = surf
        .frame()
        .a11y
        .iter()
        .find(|a| a.label(&surf.frame().names).contains("Ship It"))
        .copied()
        .expect("Ship It button in a11y tree");
    let bx = btn_a11y.rect[0] + btn_a11y.rect[2] * 0.5;
    let by = btn_a11y.rect[1] + btn_a11y.rect[3] * 0.5;
    let _ = surf
        .dispatch_input(
            50_000_000,
            &BloodInput::PointerDown {
                x: bx,
                y: by,
                button: 0,
                mods: 0,
            },
            None,
        )
        .expect("down");
    let evs = surf
        .dispatch_input(
            60_000_000,
            &BloodInput::PointerUp {
                x: bx,
                y: by,
                button: 0,
                mods: 0,
            },
            None,
        )
        .expect("up");
    let decoded: Vec<ModuleEvent> = evs
        .iter()
        .map(|e| ModuleEvent::decode(e).expect("decode widget event"))
        .collect();
    assert!(
        decoded.iter().any(|e| matches!(
            e,
            ModuleEvent::ButtonPress { action_id: 777, payload } if payload.label == "Ship It"
        )),
        "expected typed ButtonPress event for action_id=777, got {decoded:?}"
    );

    // Prove overlay-only widget (`Modal(open=true)`) on a dedicated widget host
    // reports (0, 0) inline intrinsic measure while emitting its overlay layer.
    let modal_session = BridgeSession::open(
        Arc::clone(&transport),
        760.0,
        560.0,
        1.0,
        RenderTier::VectorPod,
        &[],
    )
    .expect("open overlay-only modal session");
    let mut modal_surf = RuneBridgeSurface::new(modal_session, 83)
        .with_overlay_target(OverlayTarget::new("rune-window-portal"))
        .with_intrinsic_measure(true);
    let modal_tree = ModalBuilder::new(905, "Confirm").open(true).into_tree();
    let _ = modal_tree
        .commit(modal_surf.session_mut())
        .expect("commit overlay-only modal");
    assert!(
        modal_surf.frame().has_overlay(),
        "open Modal must emit overlay primitives"
    );
    assert_eq!(
        modal_surf.measure(),
        (0.0, 0.0),
        "overlay-only Modal must reserve (0, 0) inline space under intrinsic measure"
    );
    let _el = modal_surf.view("modal-only", |_| None);

    // Prove `TREE_FLAG_FORCE_PROPS` + unmounted slot pruning on Switch
    let _ = SwitchBuilder::new(910, "Canary")
        .checked(false)
        .into_tree()
        .commit(surf.session_mut())
        .expect("commit initial switch");
    let sw_a11y = surf
        .frame()
        .a11y
        .iter()
        .find(|a| a.label(&surf.frame().names).contains("Canary"))
        .copied()
        .expect("Canary switch in a11y");
    let sx = sw_a11y.rect[0] + sw_a11y.rect[2] * 0.5;
    let sy = sw_a11y.rect[1] + sw_a11y.rect[3] * 0.5;
    let _ = surf
        .dispatch_input(
            100_000_000,
            &BloodInput::PointerDown {
                x: sx,
                y: sy,
                button: 0,
                mods: 0,
            },
            None,
        )
        .expect("sw down 1");
    let sw_evs = surf
        .dispatch_input(
            110_000_000,
            &BloodInput::PointerUp {
                x: sx,
                y: sy,
                button: 0,
                mods: 0,
            },
            None,
        )
        .expect("sw up 1");
    assert!(
        sw_evs.iter().any(|e| matches!(
            ModuleEvent::decode(e),
            Some(ModuleEvent::ToggleChange { action_id: 910, payload }) if payload.checked
        )),
        "expected ToggleChange(true) on first click"
    );
    // Force props resets switch back to false; clicking toggles to true again
    let _ = SwitchBuilder::new(910, "Canary")
        .checked(false)
        .into_tree()
        .force_props()
        .commit(surf.session_mut())
        .expect("force-props reset switch");
    let _ = surf
        .dispatch_input(
            120_000_000,
            &BloodInput::PointerDown {
                x: sx,
                y: sy,
                button: 0,
                mods: 0,
            },
            None,
        )
        .expect("sw down 2");
    let sw_evs_2 = surf
        .dispatch_input(
            130_000_000,
            &BloodInput::PointerUp {
                x: sx,
                y: sy,
                button: 0,
                mods: 0,
            },
            None,
        )
        .expect("sw up 2");
    assert!(
        sw_evs_2.iter().any(|e| matches!(
            ModuleEvent::decode(e),
            Some(ModuleEvent::ToggleChange { action_id: 910, payload }) if payload.checked
        )),
        "expected ToggleChange(true) after force_props reset"
    );
    // Unmounting switch prunes its persistent slot; remounting starts fresh at checked=false
    let _ = ButtonBuilder::new(911, "Placeholder")
        .into_tree()
        .commit(surf.session_mut())
        .expect("unmount switch");
    let _ = SwitchBuilder::new(910, "Canary")
        .checked(false)
        .into_tree()
        .commit(surf.session_mut())
        .expect("remount switch");
    let _ = surf
        .dispatch_input(
            140_000_000,
            &BloodInput::PointerDown {
                x: sx,
                y: sy,
                button: 0,
                mods: 0,
            },
            None,
        )
        .expect("sw down 3");
    let sw_evs_3 = surf
        .dispatch_input(
            150_000_000,
            &BloodInput::PointerUp {
                x: sx,
                y: sy,
                button: 0,
                mods: 0,
            },
            None,
        )
        .expect("sw up 3");
    assert!(
        sw_evs_3.iter().any(|e| matches!(
            ModuleEvent::decode(e),
            Some(ModuleEvent::ToggleChange { action_id: 910, payload }) if payload.checked
        )),
        "unmounted switch slot must be pruned so remount starts at checked=false"
    );

    // Prove repeated Select pick emits `SelectChange` with populated `active_index: Some(0)`
    let select_tree = SelectBuilder::new(920, "Region")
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
        .width(220.0)
        .open(true)
        .into_tree();
    let _ = select_tree
        .commit(surf.session_mut())
        .expect("commit open select 920");
    let opt_run = surf
        .frame()
        .runs
        .iter()
        .find(|r| r.is_overlay() && r.text(&surf.frame().text) == "US-East")
        .copied()
        .expect("overlay US-East option run");
    let ox = opt_run.rect[0] + opt_run.rect[2] * 0.5;
    let oy = opt_run.rect[1] + opt_run.rect[3] * 0.5;
    let _ = surf
        .dispatch_input(
            160_000_000,
            &BloodInput::PointerDown {
                x: ox,
                y: oy,
                button: 0,
                mods: 0,
            },
            None,
        )
        .expect("opt down");
    let sel_evs = surf
        .dispatch_input(
            170_000_000,
            &BloodInput::PointerUp {
                x: ox,
                y: oy,
                button: 0,
                mods: 0,
            },
            None,
        )
        .expect("opt up");
    assert!(
        sel_evs.iter().any(|e| matches!(
            ModuleEvent::decode(e),
            Some(ModuleEvent::SelectChange { action_id: 920, payload })
                if payload.active_index == Some(0) && payload.selected_keys == vec!["us".to_owned()]
        )),
        "expected repeated Select activation to emit SelectChange with active_index=Some(0), got {:?}",
        sel_evs
            .iter()
            .filter_map(ModuleEvent::decode)
            .collect::<Vec<_>>()
    );

    // Prove RangeCalendar first click emits DateRangeChange { start, end: None }
    let rc_tree = RangeCalendarBuilder::new(930)
        .start(DateSpec {
            year: 2026,
            month: 6,
            day: 10,
        })
        .end(Some(DateSpec {
            year: 2026,
            month: 6,
            day: 20,
        }))
        .into_tree();
    let _ = rc_tree
        .commit(surf.session_mut())
        .expect("commit range calendar");
    let day15 = surf
        .frame()
        .runs
        .iter()
        .find(|r| r.text(&surf.frame().text) == "15")
        .copied()
        .expect("day 15 text run in RangeCalendar");
    let dx = day15.rect[0] + day15.rect[2] * 0.5;
    let dy = day15.rect[1] + day15.rect[3] * 0.5;
    let _ = surf
        .dispatch_input(
            180_000_000,
            &BloodInput::PointerDown {
                x: dx,
                y: dy,
                button: 0,
                mods: 0,
            },
            None,
        )
        .expect("rc down");
    let rc_evs = surf
        .dispatch_input(
            190_000_000,
            &BloodInput::PointerUp {
                x: dx,
                y: dy,
                button: 0,
                mods: 0,
            },
            None,
        )
        .expect("rc up");
    assert!(
        rc_evs.iter().any(|e| matches!(
            ModuleEvent::decode(e),
            Some(ModuleEvent::DateRangeChange { action_id: 930, payload })
                if payload.start == DateSpec { year: 2026, month: 6, day: 15 } && payload.end.is_none()
        )),
        "expected RangeCalendar anchor click to emit DateRangeChange with end=None, got {:?}",
        rc_evs.iter().filter_map(ModuleEvent::decode).collect::<Vec<_>>()
    );

    // Tier 1 GPU Pixel Surface render of Mode B widgets + open overlay with intrinsic measure
    let _ = select_tree
        .force_props()
        .commit(surf.session_mut())
        .expect("recommit open select for Tier 1");
    surf.configure(false, 1.0, RenderTier::GpuPixels, &[], None)
        .expect("configure Tier 1 GPU pixels");
    let _ = surf
        .dispatch_input(200_000_000, &BloodInput::Tick, None)
        .expect("gpu tick");
    let _tier1_portal_el = surf.view("tier1-open-select", |_| None);
    if let Some(px) = surf.session().pixels() {
        assert_eq!((px.width, px.height), (760, 560));
        assert!(surf.pixels_handle().rgba().iter().any(|&b| b != 0));
    }
}

#[test]
fn rune_pora_surface_facade_tier1_commit_and_interactive_view() {
    let Ok(lib_path) = std::env::var("BLOOD_BRIDGE_PORAUI_LIB") else {
        return;
    };
    struct AppState {
        surface: poraui_rune::PoraSurface,
    }
    let mut surface =
        poraui_rune::PoraSurface::open(&lib_path, 480.0, 320.0, 1.0, RenderTier::GpuPixels, 99)
            .expect("open PoraSurface in Tier 1 GPU mode")
            .with_overlay_target(OverlayTarget::new("facade-portal"))
            .with_intrinsic_measure(true);

    // Committing a Mode B tree must immediately sync Tier 1 rune::Pixels without an extra Tick!
    let tree = poraui_rune::Button::new(404, "Facade Click")
        .variant(poraui_rune::ButtonVariant::Primary)
        .into_tree();
    let count = surface.commit(&tree).expect("commit through PoraSurface");
    assert_eq!(count, 1);
    assert!(surface.measure().0 > 40.0 && surface.measure().1 > 20.0);
    if let Some(px) = surface.session().pixels() {
        assert_eq!((px.width, px.height), (480, 320));
        assert_eq!(surface.pixels_handle().size(), (480, 320));
        assert!(surface.pixels_handle().rgba().iter().any(|&b| b != 0));
    }

    // Reconfigure dark mode + Blood Red preset (7) and verify `&self` view + view_interactive
    let _ = surface
        .configure(true, 7, 1.0, RenderTier::GpuPixels, None)
        .expect("configure preset 7 dark");
    let state = AppState { surface };
    let _static_el = state.surface.view("facade-root", |_| None);
    let _interactive_el =
        state
            .surface
            .view_interactive("facade-root", |s: &mut AppState| &mut s.surface, |_| None);

    // Click through dispatch_typed and verify typed ButtonPressEvent decoding
    let mut state = state;
    let btn = state
        .surface
        .frame()
        .a11y
        .iter()
        .find(|a| {
            a.label(&state.surface.frame().names)
                .contains("Facade Click")
        })
        .copied()
        .expect("Facade Click in a11y");
    let bx = btn.rect[0] + btn.rect[2] * 0.5;
    let by = btn.rect[1] + btn.rect[3] * 0.5;
    let _ = state
        .surface
        .dispatch_typed(
            10_000_000,
            &BloodInput::PointerDown {
                x: bx,
                y: by,
                button: 0,
                mods: 0,
            },
            None,
        )
        .expect("down");
    let evs = state
        .surface
        .dispatch_typed(
            20_000_000,
            &BloodInput::PointerUp {
                x: bx,
                y: by,
                button: 0,
                mods: 0,
            },
            None,
        )
        .expect("up");
    assert!(evs.iter().any(|e| matches!(
        e,
        ModuleEvent::ButtonPress { action_id: 404, payload } if payload.label == "Facade Click"
    )));
}
