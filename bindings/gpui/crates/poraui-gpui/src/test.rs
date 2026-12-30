//! Headless UI test kit for GPUI applications using Pora.UI (`test-support` feature).
//!
//! Opens a real window on GPUI's headless test platform with [`crate::init`]
//! installed, locates elements by `.debug_selector(|| "name".into())`, and
//! drives simulated mouse, keyboard, IME text, and scroll input.

use std::cell::RefCell;
use std::collections::HashSet;

use gpui::{
    point, px, Bounds, Context, KeyUpEvent, Keystroke, Modifiers, MouseButton, Pixels, Point,
    Render, ScrollDelta, ScrollEvent, TestAppContext, TouchPhase, VisualTestContext, Window,
};

thread_local! {
    static SELECTORS: RefCell<HashSet<&'static str>> = RefCell::new(HashSet::new());
}

fn intern(selector: &str) -> &'static str {
    SELECTORS.with_borrow_mut(|set| {
        if let Some(found) = set.get(selector) {
            return *found;
        }
        let leaked: &'static str = Box::leak(selector.to_owned().into_boxed_str());
        set.insert(leaked);
        leaked
    })
}

/// Initializes Pora.UI ([`crate::init`]), opens a headless test window whose
/// root view `build` returns, draws it, and parks the pointer outside the window.
pub fn open_window<V, F>(
    cx: &mut TestAppContext,
    build: F,
) -> (gpui::Entity<V>, &mut VisualTestContext)
where
    V: Render + 'static,
    F: FnOnce(&mut Window, &mut Context<'_, V>) -> V,
{
    cx.update(crate::init);
    let (view, cx) = cx.add_window_view(build);
    cx.simulate_mouse_move(point(px(-100.), px(-100.)), None, Modifiers::none());
    cx.run_until_parked();
    (view, cx)
}

/// Selector-addressed input and query helpers on a GPUI [`VisualTestContext`].
pub trait TestWindowExt {
    /// Redraws the window and drains every pending task.
    fn settle(&mut self);
    /// Returns the last-rendered bounds of the element with `selector`.
    fn find(&mut self, selector: &str) -> Option<Bounds<Pixels>>;
    /// Like [`find`](Self::find), panicking if `selector` was not rendered.
    fn expect(&mut self, selector: &str) -> Bounds<Pixels>;
    /// Left-clicks the center of the element matching `selector`.
    fn click(&mut self, selector: &str);
    /// Left-clicks at window coordinates.
    fn click_at(&mut self, position: Point<Pixels>);
    /// Moves the pointer to the center of the element matching `selector`.
    fn hover(&mut self, selector: &str);
    /// Sends space-separated keystrokes followed by key-up on the last key.
    fn press(&mut self, keys: &str);
    /// Types `text` into the focused input handler.
    fn type_text(&mut self, text: &str);
    /// Scrolls by `delta` pixels over the element matching `selector`.
    fn scroll(&mut self, selector: &str, delta: Point<Pixels>);
}

impl TestWindowExt for VisualTestContext {
    fn settle(&mut self) {
        self.update(|window, _| window.refresh());
        self.run_until_parked();
    }

    fn find(&mut self, selector: &str) -> Option<Bounds<Pixels>> {
        self.settle();
        self.debug_bounds(intern(selector))
    }

    fn expect(&mut self, selector: &str) -> Bounds<Pixels> {
        self.find(selector)
            .unwrap_or_else(|| panic!("no element with debug selector {selector:?} was rendered"))
    }

    fn click(&mut self, selector: &str) {
        let center = self.expect(selector).center();
        self.click_at(center);
    }

    fn click_at(&mut self, position: Point<Pixels>) {
        self.simulate_mouse_move(position, None, Modifiers::none());
        self.simulate_mouse_down(position, MouseButton::Left, Modifiers::none());
        self.simulate_mouse_up(position, MouseButton::Left, Modifiers::none());
        self.settle();
    }

    fn hover(&mut self, selector: &str) {
        let center = self.expect(selector).center();
        self.simulate_mouse_move(center, None, Modifiers::none());
        self.settle();
    }

    fn press(&mut self, keys: &str) {
        self.simulate_keystrokes(keys);
        if let Some(last) = keys.split_whitespace().next_back() {
            let os = self.cx.read(|app| app.platform_info().os);
            let keystroke = Keystroke::parse_with_os(last, os)
                .unwrap_or_else(|err| panic!("unparseable keystroke {last:?}: {err}"));
            self.simulate_event(KeyUpEvent { keystroke });
        }
        self.settle();
    }

    fn type_text(&mut self, text: &str) {
        self.simulate_input(text);
        self.settle();
    }

    fn scroll(&mut self, selector: &str, delta: Point<Pixels>) {
        let center = self.expect(selector).center();
        self.simulate_mouse_move(center, None, Modifiers::none());
        self.simulate_event(ScrollEvent {
            position: center,
            delta: ScrollDelta::Pixels(delta),
            modifiers: Modifiers::none(),
            touch_phase: TouchPhase::Moved,
            ..Default::default()
        });
        self.settle();
    }
}
