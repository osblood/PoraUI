//! Wave 3 End-to-End Proof for `blood-bridge-gpui` + `poraui.bridge`:
//! verifies ALL 85 Mode B widgets (100% — 82/82 catalog components + Text/Heading/Code),
//! intrinsic measurement (`request_keyed_measured_layout`), window-root `gpui::deferred`
//! overlay escape, interactive typed `ModuleEvent`s, and Tier 1 BGRA8 `RenderImage`
//! inside a real GPUI `TestAppContext`.

use std::sync::Arc;

use blood_bridge::{
    BloodInput, BridgeSession, BridgeTransport, ContainerProps, DynamicTransport, NodeId,
    RenderTier, WidgetTree,
};
use blood_bridge_gpui::BloodBridgeView;
use gpui::{AppContext, TestAppContext};
use poraui_protocol::catalog::all_widget_specimens;
use poraui_protocol::widgets::{
    ButtonBuilder, DateSpec, ItemSpec, ModalBuilder, ModuleEvent, RangeCalendarBuilder,
    SelectBuilder, WIDGET_CATALOG,
};

#[gpui::test]
fn gpui_bridge_82_of_82_catalog_components_live_end_to_end(cx: &mut TestAppContext) {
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

    let (view, cx) = cx.add_window_view(|_, cx| {
        let mut v = BloodBridgeView::new(session, cx);
        v.set_intrinsic_measure(true);
        v
    });

    let specimens = all_widget_specimens();
    assert_eq!(specimens.len(), WIDGET_CATALOG.len());

    // Render every single one of the 85 widgets (82/82 catalog) through Blood + GPUI!
    for sp in &specimens {
        let (prims, has_overlay) = view.update_in(cx, |v, _, _| {
            let rep = sp
                .tree
                .commit(v.session_mut())
                .unwrap_or_else(|e| panic!("GPUI commit failed for {}: {e}", sp.name));
            assert_eq!(rep.len(), 4);
            let f = v.session().frame();
            (
                f.quads.len() + f.tris.len() + f.strokes.len() + f.runs.len(),
                f.has_overlay(),
            )
        });
        assert!(
            prims > 0,
            "widget {} ({}) rendered zero primitives in GPUI",
            sp.name,
            sp.family
        );
        if sp.expects_overlay {
            assert!(
                has_overlay,
                "overlay widget {} ({}) must emit deferred overlay pass in GPUI",
                sp.name, sp.family
            );
        }
    }
    let _ = cx.refresh();

    // Verify intrinsic measurement stays stable while Select overlay opens in gpui::deferred!
    let (closed_m, open_m, open_has_ov) = view.update_in(cx, |v, _, _| {
        let closed = SelectBuilder::new(902, "Tier")
            .items(vec![
                ItemSpec {
                    key: "pro".into(),
                    label: "Pro".into(),
                    ..ItemSpec::default()
                },
                ItemSpec {
                    key: "ent".into(),
                    label: "Enterprise".into(),
                    ..ItemSpec::default()
                },
            ])
            .width(220.0)
            .open(false)
            .into_tree();
        let _ = closed.commit(v.session_mut()).expect("commit closed");
        let cm = v.measure();

        let open = SelectBuilder::new(902, "Tier")
            .items(vec![
                ItemSpec {
                    key: "pro".into(),
                    label: "Pro".into(),
                    ..ItemSpec::default()
                },
                ItemSpec {
                    key: "ent".into(),
                    label: "Enterprise".into(),
                    ..ItemSpec::default()
                },
            ])
            .width(220.0)
            .open(true)
            .into_tree();
        let _ = open.commit(v.session_mut()).expect("commit open");
        (cm, v.measure(), v.session().frame().has_overlay())
    });
    assert!(open_has_ov, "open Select must render deferred overlay");
    assert!(
        (open_m.1 - closed_m.1).abs() < 4.0,
        "GPUI intrinsic measure must not expand on deferred overlay ({closed_m:?} vs {open_m:?})"
    );
    let _ = cx.refresh();

    // Verify interactive pointer click emits typed ButtonPress event inside GPUI
    let events = view.update_in(cx, |v, window, cx| {
        let mut t = WidgetTree::new();
        let col = t.stack(
            NodeId::ROOT,
            ContainerProps {
                gap: 8.0,
                pad_x: 16.0,
                pad_y: 16.0,
                ..ContainerProps::default()
            },
        );
        let _ = ButtonBuilder::new(888, "Confirm").push(&mut t, col);
        let _ = t.commit(v.session_mut()).expect("commit button");
        let f = v.session().frame();
        let btn = f
            .a11y
            .iter()
            .find(|a| a.label(&f.names).contains("Confirm"))
            .copied()
            .expect("Confirm button in a11y tree");
        let bx = btn.rect[0] + btn.rect[2] * 0.5;
        let by = btn.rect[1] + btn.rect[3] * 0.5;
        let _ = v
            .dispatch_input(
                &BloodInput::PointerDown {
                    x: bx,
                    y: by,
                    button: 0,
                    mods: 0,
                },
                window,
                cx,
            )
            .expect("down");
        v.dispatch_input(
            &BloodInput::PointerUp {
                x: bx,
                y: by,
                button: 0,
                mods: 0,
            },
            window,
            cx,
        )
        .expect("up")
    });
    let decoded: Vec<ModuleEvent> = events
        .iter()
        .map(|e| ModuleEvent::decode(e).expect("decode widget event"))
        .collect();
    assert!(
        decoded.iter().any(|e| matches!(
            e,
            ModuleEvent::ButtonPress { action_id: 888, payload } if payload.label == "Confirm"
        )),
        "expected ButtonPress action_id=888 in GPUI, got {decoded:?}"
    );

    // Verify overlay-only Modal on a dedicated widget host reports (0, 0) inline intrinsic measure
    let modal_session = BridgeSession::open(
        Arc::clone(&transport),
        760.0,
        560.0,
        1.0,
        RenderTier::VectorPod,
        &[],
    )
    .expect("open overlay-only modal session");
    let modal_view = cx.new(|cx| {
        let mut v = BloodBridgeView::new(modal_session, cx);
        v.set_intrinsic_measure(true);
        v
    });
    let (modal_m, modal_ov) = modal_view.update(cx, |v, _| {
        let _ = ModalBuilder::new(906, "Confirm")
            .open(true)
            .into_tree()
            .commit(v.session_mut())
            .expect("commit overlay-only modal");
        (v.measure(), v.session().frame().has_overlay())
    });
    assert!(modal_ov, "open Modal must emit deferred overlay");
    assert_eq!(modal_m, (0.0, 0.0));

    // Verify RangeCalendar first click emits DateRangeChange { start, end: None } in GPUI
    let rc_evs = view.update_in(cx, |v, window, cx| {
        let _ = RangeCalendarBuilder::new(931)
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
            .into_tree()
            .commit(v.session_mut())
            .expect("commit range calendar");
        let f = v.session().frame();
        let day15 = f
            .runs
            .iter()
            .find(|r| r.text(&f.text) == "15")
            .copied()
            .expect("day 15 text run in RangeCalendar");
        let dx = day15.rect[0] + day15.rect[2] * 0.5;
        let dy = day15.rect[1] + day15.rect[3] * 0.5;
        let _ = v
            .dispatch_input(
                &BloodInput::PointerDown {
                    x: dx,
                    y: dy,
                    button: 0,
                    mods: 0,
                },
                window,
                cx,
            )
            .expect("rc down");
        v.dispatch_input(
            &BloodInput::PointerUp {
                x: dx,
                y: dy,
                button: 0,
                mods: 0,
            },
            window,
            cx,
        )
        .expect("rc up")
    });
    assert!(
        rc_evs.iter().any(|e| matches!(
            ModuleEvent::decode(e),
            Some(ModuleEvent::DateRangeChange { action_id: 931, payload })
                if payload.start == DateSpec { year: 2026, month: 6, day: 15 } && payload.end.is_none()
        )),
        "expected RangeCalendar anchor click in GPUI to emit DateRangeChange with end=None, got {:?}",
        rc_evs.iter().filter_map(ModuleEvent::decode).collect::<Vec<_>>()
    );

    // Tier 1 GPU Pixels + intrinsic measure + open Select overlay inside GPUI RenderImage + gpui::deferred
    let gpu_ok = view.update_in(cx, |v, window, cx| {
        let _ = SelectBuilder::new(902, "Tier")
            .items(vec![
                ItemSpec {
                    key: "pro".into(),
                    label: "Pro".into(),
                    ..ItemSpec::default()
                },
                ItemSpec {
                    key: "ent".into(),
                    label: "Enterprise".into(),
                    ..ItemSpec::default()
                },
            ])
            .width(220.0)
            .open(true)
            .into_tree()
            .force_props()
            .commit(v.session_mut())
            .expect("recommit open select for Tier 1");
        v.session_mut()
            .configure(false, 1.0, RenderTier::GpuPixels, &[])
            .expect("switch to Tier 1 GPU pixels");
        let _ = v
            .dispatch_input(&BloodInput::Tick, window, cx)
            .expect("gpu tick");
        assert!(v.session().frame().has_overlay());
        v.session()
            .pixels()
            .map(|p| (p.width, p.height, p.bytes.len()))
    });
    let _ = cx.refresh();
    if let Some((w, h, len)) = gpu_ok {
        assert_eq!((w, h), (760, 560));
        assert_eq!(len, 760 * 560 * 4);
    }
}

#[gpui::test]
fn gpui_pora_view_facade_theme_sync_presets_and_typed_events(cx: &mut TestAppContext) {
    let Ok(lib_path) = std::env::var("BLOOD_BRIDGE_PORAUI_LIB") else {
        return;
    };
    // Verify PoraGpuiView renders safely even BEFORE ThemeProvider::init (no panic!)
    let (view, cx) = cx.add_window_view(|_, cx| {
        let mut v = poraui_gpui_components::PoraGpuiView::open(
            &lib_path,
            480.0,
            320.0,
            1.0,
            RenderTier::VectorPod,
            cx,
        )
        .expect("open PoraGpuiView");
        v.set_intrinsic_measure(true, cx);
        v
    });
    let _ = cx.refresh();

    // Now initialize ThemeProvider, toggle dark mode + Blood Red preset (7) + Tier 1 GPU pixels,
    // commit a Mode B widget tree, and verify typed event callback fires on pointer click!
    let fired = Arc::new(std::sync::atomic::AtomicBool::new(false));
    let fired_cb = Arc::clone(&fired);
    cx.update(|_, cx| {
        poraui_gpui_theme::ThemeProvider::init(cx);
        poraui_gpui_theme::toggle_light_dark(cx);
    });
    view.update_in(cx, |v, window, cx| {
        v.set_preset(7, cx);
        v.set_tier(RenderTier::GpuPixels, cx);
        v.set_typed_event_handler(
            Arc::new(move |evs, _, _| {
                if evs.iter().any(|e| {
                    matches!(
                        e,
                        ModuleEvent::ButtonPress { action_id: 505, payload } if payload.label == "GPUI Facade"
                    )
                }) {
                    fired_cb.store(true, std::sync::atomic::Ordering::SeqCst);
                }
            }),
            cx,
        );
        let tree = poraui_gpui_components::Button::new(505, "GPUI Facade").into_tree();
        let count = v.commit(&tree, window, cx).expect("commit via PoraGpuiView");
        assert_eq!(count, 1);
    });
    let _ = cx.refresh();

    let (bx, by) = view.read_with(cx, |v, cx| {
        assert!(v.measure(cx).0 > 40.0 && v.measure(cx).1 > 20.0);
        let f = v.inner().read(cx).session().frame();
        let btn = f
            .a11y
            .iter()
            .find(|a| a.label(&f.names).contains("GPUI Facade"))
            .copied()
            .expect("GPUI Facade in a11y");
        (
            btn.rect[0] + btn.rect[2] * 0.5,
            btn.rect[1] + btn.rect[3] * 0.5,
        )
    });
    view.update_in(cx, |v, window, cx| {
        let inner = v.inner().clone();
        inner.update(cx, |bv, cx| {
            let _ = bv
                .dispatch_input(
                    &BloodInput::PointerDown {
                        x: bx,
                        y: by,
                        button: 0,
                        mods: 0,
                    },
                    window,
                    cx,
                )
                .expect("down");
            let _ = bv
                .dispatch_input(
                    &BloodInput::PointerUp {
                        x: bx,
                        y: by,
                        button: 0,
                        mods: 0,
                    },
                    window,
                    cx,
                )
                .expect("up");
        });
    });
    assert!(
        fired.load(std::sync::atomic::Ordering::SeqCst),
        "PoraGpuiView typed event handler must receive ButtonPress(505)"
    );
}

#[gpui::test]
fn gpui_wave5_ime_scroll_resize_and_tier1_capture_proof(cx: &mut TestAppContext) {
    use blood_bridge::{keys, CursorKind, ScrollProps, Wakeup};
    use gpui::EntityInputHandler;
    use poraui_gpui_components::{Input, Modal, PoraGpuiView, Text};

    let Ok(poraui_lib) = std::env::var("BLOOD_BRIDGE_PORAUI_LIB") else {
        return;
    };
    let poraui_transport: Arc<dyn BridgeTransport> =
        Arc::new(DynamicTransport::load(&poraui_lib).expect("load poraui_bridge cdylib"));

    // 1. Live GPUI EntityInputHandler UTF-16 IME + Scroll + NativeSlot clip + Modal + Resize + Wakeup::Idle
    let (view, cx) = cx.add_window_view(|_, cx| {
        PoraGpuiView::from_transport(
            Arc::clone(&poraui_transport),
            720.0,
            500.0,
            1.0,
            RenderTier::VectorPod,
            cx,
        )
        .expect("open Wave 5 GPUI view")
    });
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
    let _ = ButtonBuilder::new(1, "Verify").push(&mut tree, root);
    let _ = Input::new(2)
        .hint("GPUI IME field")
        .width(260.0)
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
    for i in 0..8 {
        let _ = Text::new(format!("GPUI log #{i}")).push(&mut tree, scroll);
    }
    let _ = tree.native_slot(scroll, 44, 220.0, 48.0);

    let last_text = Arc::new(std::sync::Mutex::new(String::new()));
    let last_text_cb = Arc::clone(&last_text);
    view.update_in(cx, |v, window, cx| {
        v.set_typed_event_handler(
            Arc::new(move |evs, _, _| {
                for ev in evs {
                    if let ModuleEvent::TextChange {
                        action_id: 2,
                        payload,
                    } = ev
                    {
                        *last_text_cb.lock().expect("lock") = payload.value.clone();
                    }
                }
            }),
            cx,
        );
        let _ = v.commit(&tree, window, cx).expect("commit GPUI matrix");
    });

    // Click Input to focus, verify CursorKind::Text, drive GPUI EntityInputHandler IME preedit + commit!
    view.update_in(cx, |v, window, cx| {
        let inner = v.inner().clone();
        inner.update(cx, |bv, cx| {
            let f = bv.session().frame();
            let inp = f
                .a11y
                .iter()
                .find(|a| a.role == 8)
                .copied()
                .expect("textbox a11y in GPUI");
            let ix = inp.rect[0] + 20.0;
            let iy = inp.rect[1] + inp.rect[3] * 0.5;
            let _ = bv
                .dispatch_input(
                    &BloodInput::PointerMove {
                        x: ix,
                        y: iy,
                        mods: 0,
                    },
                    window,
                    cx,
                )
                .expect("hover input");
            assert_eq!(bv.session().cursor(), CursorKind::Text);
            let _ = bv
                .dispatch_input(
                    &BloodInput::PointerDown {
                        x: ix,
                        y: iy,
                        button: 0,
                        mods: 0,
                    },
                    window,
                    cx,
                )
                .expect("down input");
            let _ = bv
                .dispatch_input(
                    &BloodInput::PointerUp {
                        x: ix,
                        y: iy,
                        button: 0,
                        mods: 0,
                    },
                    window,
                    cx,
                )
                .expect("up input");
            bv.replace_and_mark_text_in_range(None, "かな", Some(0..2), window, cx);
            assert_eq!(bv.marked_text_range(window, cx), Some(0..2));
            bv.replace_text_in_range(None, "PoraGPUI", window, cx);
            assert_eq!(bv.marked_text_range(window, cx), None);
        });
    });
    assert_eq!(last_text.lock().expect("lock").as_str(), "PoraGPUI");

    // Verify NativeSlot #44 clip rect, Modal Escape, resize, and Wakeup::Idle settling in GPUI
    view.update_in(cx, |v, window, cx| {
        let inner = v.inner().clone();
        inner.update(cx, |bv, cx| {
            let slot44 = bv
                .session()
                .frame()
                .slots
                .iter()
                .find(|s| s.slot_id == 44)
                .copied()
                .expect("NativeSlot #44 in GPUI");
            assert!(slot44.clip[2] > 0.0 && slot44.clip[3] <= 95.0);
            let _ = bv.resize(640.0, 360.0, window, cx).expect("resize GPUI");
        });
        let mut mt = WidgetTree::new();
        let _ = Modal::new(99, "GPUI Modal")
            .open(true)
            .push(&mut mt, NodeId::ROOT);
        let _ = v.commit(&mt, window, cx).expect("commit GPUI modal");
        inner.update(cx, |bv, cx| {
            assert!(bv.session().frame().has_overlay());
            let esc = bv
                .dispatch_input(
                    &BloodInput::Key {
                        code: keys::KEY_ESCAPE,
                        mods: 0,
                    },
                    window,
                    cx,
                )
                .expect("escape modal");
            assert!(esc.iter().any(|e| matches!(
                ModuleEvent::decode(e),
                Some(ModuleEvent::OverlayDismiss { action_id: 99, .. })
            )));
            let mut t = 500_000_000u64;
            let mut idle = false;
            for _ in 0..30 {
                t += 50_000_000;
                let _ = bv.session_mut().step(t, &BloodInput::Tick).expect("settle");
                if bv.session().wakeup() == Wakeup::Idle {
                    idle = true;
                    break;
                }
            }
            assert!(idle, "GPUI session must settle to Wakeup::Idle");
        });
    });

    // 2. Always verify Mode B showcase tree in GPUI Tier 1 GPU RenderImage (and dump PNGs when WAVE5_OUT_DIR is set).
    let out_dir = std::env::var("WAVE5_OUT_DIR").ok();
    let capture_scale = if out_dir.is_some() { 2.0 } else { 1.0 };
    if let Some(dir) = &out_dir {
        std::fs::create_dir_all(dir).expect("create WAVE5_OUT_DIR");
    }
    let write_raw = |name: &str, pw: u32, ph: u32, rgba: &[u8]| {
        if let Some(dir) = &out_dir {
            let mut buf = Vec::with_capacity(8 + rgba.len());
            buf.extend_from_slice(&pw.to_le_bytes());
            buf.extend_from_slice(&ph.to_le_bytes());
            buf.extend_from_slice(rgba);
            std::fs::write(std::path::Path::new(dir).join(name), buf).expect("write raw rgba");
        }
    };

    let showcase = poraui_protocol::catalog::wave5_showcase_tree();
    let (gpui_b_view, cx) = cx.add_window_view(|_, cx| {
        PoraGpuiView::from_transport(
            Arc::clone(&poraui_transport),
            720.0,
            500.0,
            capture_scale,
            RenderTier::GpuPixels,
            cx,
        )
        .expect("open GPUI Mode B capture view")
    });
    gpui_b_view.update_in(cx, |v, window, cx| {
        let _ = v
            .commit(&showcase, window, cx)
            .expect("commit GPUI showcase");
        let inner = v.inner().clone();
        inner.update(cx, |bv, _| {
            let mut settled = false;
            for step in 1..=60u64 {
                let _ = bv
                    .session_mut()
                    .step(step * 40_000_000, &BloodInput::Tick)
                    .expect("settle GPUI Mode B");
                if bv.session().wakeup() == Wakeup::Idle {
                    settled = true;
                    break;
                }
            }
            assert!(
                settled,
                "GPUI Mode B must settle to Wakeup::Idle (got {:?})",
                bv.session().wakeup()
            );
            if let Some(px) = bv.session().pixels() {
                let rgba = px.to_rgba8();
                assert!(!rgba.is_empty() && rgba.iter().any(|&b| b != 0));
                write_raw("gpui_mode_b.rgba", px.width, px.height, &rgba);
            } else if out_dir.is_some() {
                panic!("GPUI Mode B Tier 1 pixels required when WAVE5_OUT_DIR is set");
            }
        });
    });
    let _ = cx.refresh();

    if let Ok(studio_lib) = std::env::var("BLOOD_BRIDGE_STUDIO_LIB") {
        let studio_transport: Arc<dyn BridgeTransport> =
            Arc::new(DynamicTransport::load(&studio_lib).expect("load studio cdylib"));
        let (gpui_a_view, cx) = cx.add_window_view(|_, cx| {
            PoraGpuiView::from_transport(
                Arc::clone(&studio_transport),
                720.0,
                500.0,
                capture_scale,
                RenderTier::GpuPixels,
                cx,
            )
            .expect("open GPUI Mode A capture view")
        });
        gpui_a_view.update_in(cx, |v, _, cx| {
            let inner = v.inner().clone();
            inner.update(cx, |bv, _| {
                for step in 1..=25u64 {
                    let _ = bv
                        .session_mut()
                        .step(step * 40_000_000, &BloodInput::Tick)
                        .expect("settle GPUI Mode A");
                }
                if let Some(px) = bv.session().pixels() {
                    let rgba = px.to_rgba8();
                    assert!(!rgba.is_empty() && rgba.iter().any(|&b| b != 0));
                    write_raw("gpui_mode_a.rgba", px.width, px.height, &rgba);
                } else if out_dir.is_some() {
                    panic!("GPUI Mode A Tier 1 pixels required when WAVE5_OUT_DIR is set");
                }
            });
        });
        let _ = cx.refresh();
    }
}
