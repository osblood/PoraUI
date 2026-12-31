//! Linux-only host binding. Blood owns the model, event routing and semantic tree.
//! AccessKit owns the AT-SPI bus, listener activation and object registration.
use accesskit::ActionData;
use accesskit::{
    Action, ActionHandler, ActionRequest, ActivationHandler, DeactivationHandler, Invalid, Live,
    Node, NodeId, Rect, Role, Toggled, TreeId, TreeInfo, TreeUpdate,
};
use accesskit_unix::Adapter;
use std::collections::{BTreeMap, HashMap};
use std::ffi::{c_char, CStr};
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::sync::{Arc, Mutex};

const WINDOW: NodeId = NodeId(0);
const ANNOUNCEMENT: NodeId = NodeId(1);
const CHECKED: u8 = 1;
const EXPANDED: u8 = 2;
const SELECTED: u8 = 4;
const DISABLED: u8 = 8;
const SELECTABLE: u8 = 16;
const READ_ONLY: u8 = 32;
const INVALID: u8 = 64;

// These numbers are asserted against ui_host_abi.h in the C translation unit.
const EVENT: u64 = 17;
const PRESS: u64 = 1;
const FOCUS: u64 = 2;
const REPLACE: u64 = 3;

extern "C" {
    fn blood_ui_post_event(host: u64, kind: u64, mods: u64, a: i64, b: i64) -> u64;
    fn poraui_access_replace(host: u64, owner: u64, data: *const u8, len: usize);
}

/// Wire layout of Blood 0.0.28's A11yNode. Text spans belong to this update only.
#[repr(C)]
#[derive(Clone, Copy, Debug, Default)]
pub struct Wire {
    id: u64,
    parent: u64,
    x: f32,
    y: f32,
    w: f32,
    h: f32,
    label_at: u32,
    label_len: u32,
    value_at: u32,
    value_len: u32,
    pos_in_set: u32,
    set_size: u32,
    role: u8,
    flags: u8,
    reserved: u16,
    pad: u32,
}
const _: () = assert!(size_of::<Wire>() == 64 && align_of::<Wire>() == 8);

#[derive(Debug)]
struct Entry {
    provider_id: NodeId,
    wire: Wire,
    label: String,
    value: String,
}

impl Entry {
    fn text_run(&self, parent: &mut Node) -> Option<(NodeId, Node)> {
        let value = match self.wire.role {
            6 => self.label.as_str(),
            8 => self.value.as_str(),
            _ => return None,
        };
        let id = NodeId(self.provider_id.0 + 1);
        let mut run = Node::new(Role::TextRun);
        run.set_value(value);
        let mut lengths = Vec::new();
        let mut words = Vec::new();
        let mut between = true;
        let mut chars = value.chars().peekable();
        while let Some(c) = chars.next() {
            if between && !c.is_whitespace() {
                if let Ok(index) = u8::try_from(lengths.len()) {
                    words.push(index);
                }
            }
            between = c.is_whitespace();
            if c == '\r' && chars.peek() == Some(&'\n') {
                chars.next();
                lengths.push(2);
            } else {
                lengths.push(c.len_utf8() as u8);
            }
        }
        run.set_character_lengths(lengths);
        run.set_word_starts(words);
        if let Some(bounds) = parent.bounds() {
            run.set_bounds(bounds);
        }
        parent.push_child(id);
        Some((id, run))
    }

    fn available(&self) -> bool {
        self.wire.flags & DISABLED == 0
    }
    fn actionable(&self) -> bool {
        matches!(self.wire.role, 7 | 9 | 12)
            || (self.wire.role == 4 && self.wire.flags & SELECTABLE != 0)
    }
    fn role(&self) -> Role {
        match self.wire.role {
            1 => Role::Grid,
            2 => Role::ScrollView,
            3 => Role::List,
            4 => Role::ListItem,
            5 => Role::Heading,
            6 => Role::Label,
            7 if self.value == "Radio option" && self.wire.flags & SELECTABLE != 0 => {
                Role::RadioButton
            }
            7 => Role::Button,
            8 => Role::TextInput,
            9 if self.value == "On" || self.value == "Off" => Role::Switch,
            9 => Role::CheckBox,
            10 => Role::Dialog,
            11 => Role::EmbeddedObject,
            12 => Role::RadioButton,
            13 => Role::Image,
            _ if self.label.is_empty() && self.value.is_empty() => Role::GenericContainer,
            _ => Role::Group,
        }
    }
    fn exposed(&self, bounds: Rect) -> Node {
        let role = self.role();
        let mut node = Node::new(role);
        let flags = self.wire.flags;
        node.set_bounds(bounds);
        let name = if self.label.is_empty() && role != Role::TextInput {
            &self.value
        } else {
            &self.label
        };
        if !name.is_empty() {
            node.set_label(name.as_str());
        }
        if role == Role::TextInput {
            node.set_value(self.value.as_str());
            if flags & READ_ONLY != 0 {
                node.set_read_only();
            } else if self.available() {
                node.add_action(Action::SetValue);
            }
        } else if role == Role::Label {
            node.set_value(name.as_str());
        }
        if matches!(role, Role::Switch | Role::CheckBox | Role::RadioButton) {
            node.set_toggled(if self.value == "mixed" {
                Toggled::Mixed
            } else {
                (flags & CHECKED != 0).into()
            });
        } else if flags & SELECTABLE != 0 {
            node.set_selected(flags & SELECTED != 0);
        }
        // Only button nodes carry status strings. Editor and label values
        // are application text, even when they happen to match a sentinel.
        if flags & EXPANDED != 0 || (role == Role::Button && self.value == "Collapsed") {
            node.set_expanded(flags & EXPANDED != 0);
        }
        if flags & INVALID != 0 {
            node.set_invalid(Invalid::True);
        }
        if role == Role::Button && !self.available() && self.value == "Busy" {
            node.set_busy();
        }
        if role == Role::Dialog {
            node.set_modal();
        }
        if self.wire.pos_in_set > 0 && self.wire.pos_in_set <= self.wire.set_size {
            node.set_position_in_set(self.wire.pos_in_set as usize - 1);
        }
        if !self.available() {
            node.set_disabled();
        } else if self.actionable() || role == Role::TextInput {
            node.add_action(Action::Focus);
            if self.actionable() {
                node.add_action(Action::Click);
            }
        }
        node
    }
}

#[derive(Default)]
struct Model {
    title: String,
    entries: BTreeMap<u64, Entry>,
    next_id: u64,
    focus: u64,
    width: f64,
    height: f64,
    scale: f64,
    announcement: Option<(String, Live)>,
    closed: bool,
}

fn span(bytes: &[u8], start: u32, len: u32) -> Option<&str> {
    if len == 0 {
        return Some("");
    }
    let end = (start as usize).checked_add(len as usize)?;
    std::str::from_utf8(bytes.get(start as usize..end)?).ok()
}

impl Model {
    fn apply(
        &mut self,
        changed: &[Wire],
        removed: &[u64],
        bytes: &[u8],
        focus: u64,
        moved: bool,
    ) -> bool {
        if self.closed
            || changed.iter().any(|w| {
                w.id == 0
                    || w.id == w.parent
                    || ![w.x, w.y, w.w, w.h].iter().all(|n| n.is_finite())
                    || span(bytes, w.label_at, w.label_len).is_none()
                    || span(bytes, w.value_at, w.value_len).is_none()
            })
        {
            return false;
        }
        for id in removed {
            self.entries.remove(id);
        }
        for &wire in changed {
            let label = span(bytes, wire.label_at, wire.label_len).unwrap();
            let value = span(bytes, wire.value_at, wire.value_len).unwrap();
            let row = self.entries.entry(wire.id).or_insert_with(|| {
                self.next_id += 1;
                Entry {
                    // Reserve the adjacent key for a text run. Provider IDs
                    // remain distinct when a Blood key is removed and reused.
                    provider_id: NodeId(self.next_id * 2),
                    wire,
                    label: String::new(),
                    value: String::new(),
                }
            });
            row.wire = wire;
            if row.label != label {
                row.label.clear();
                row.label.push_str(label);
            }
            if row.value != value {
                row.value.clear();
                row.value.push_str(value);
            }
        }
        if moved {
            self.focus = focus;
        }
        true
    }

    fn tree(&self) -> TreeUpdate {
        let mut root = Node::new(Role::Window);
        root.set_label(self.title.as_str());
        root.set_bounds(Rect::new(0.0, 0.0, self.width, self.height));
        let mut info = TreeInfo::new(WINDOW);
        info.toolkit_name = Some("PoraUI".into());
        info.toolkit_version = Some(env!("CARGO_PKG_VERSION").into());
        let mut nodes = Vec::with_capacity(self.entries.len() + 2);
        let mut by_parent: HashMap<u64, Vec<&Entry>> = HashMap::new();
        if !self.closed {
            for row in self.entries.values() {
                by_parent.entry(row.wire.parent).or_default().push(row);
            }
        }
        let mut parents = vec![(0u64, WINDOW, root, 0.0, 0.0)];
        let mut focus = WINDOW;
        // Only expose entries reachable from the current root. Blood sends
        // parent-local bounds. The platform expects window-local physical pixels.
        while let Some((id, key, mut node, x, y)) = parents.pop() {
            if let Some(mut rows) = by_parent.remove(&id) {
                rows.sort_unstable_by_key(|r| (r.wire.pos_in_set, r.provider_id.0));
                if let Some(count) = rows
                    .iter()
                    .map(|r| r.wire.set_size)
                    .max()
                    .filter(|n| *n > 0)
                {
                    node.set_size_of_set(count as usize);
                }
                for row in &rows {
                    node.push_child(row.provider_id);
                }
                for row in rows.into_iter().rev() {
                    let r = row.wire;
                    let x0 = x + r.x as f64 * self.scale;
                    let y0 = y + r.y as f64 * self.scale;
                    let bounds = Rect::new(
                        x0,
                        y0,
                        x0 + r.w.max(0.0) as f64 * self.scale,
                        y0 + r.h.max(0.0) as f64 * self.scale,
                    );
                    parents.push((r.id, row.provider_id, row.exposed(bounds), x0, y0));
                    if r.id == self.focus && row.available() {
                        focus = row.provider_id;
                    }
                }
            }
            if key == WINDOW && self.announcement.is_some() && !self.closed {
                node.push_child(ANNOUNCEMENT);
            }
            let run = self
                .entries
                .get(&id)
                .and_then(|entry| entry.text_run(&mut node));
            nodes.push((key, node));
            if let Some(child) = run {
                nodes.push(child);
            }
        }
        if let Some((text, live)) = &self.announcement {
            if !self.closed {
                let mut status = Node::new(Role::Status);
                status.set_live(*live);
                status.set_label(text.as_str());
                nodes.push((ANNOUNCEMENT, status));
            }
        }
        TreeUpdate {
            nodes,
            tree: Some(info),
            tree_id: TreeId::ROOT,
            focus,
        }
    }

    fn resolve_action(&self, request: &ActionRequest) -> Option<(u64, u64)> {
        if self.closed || request.target_tree != TreeId::ROOT {
            return None;
        }
        let row = self
            .entries
            .values()
            .find(|row| row.provider_id == request.target_node)?;
        if !row.available() {
            return None;
        }
        let action = match request.action {
            Action::Focus if row.actionable() || row.wire.role == 8 => FOCUS,
            Action::Click if row.actionable() => PRESS,
            Action::SetValue
                if row.wire.role == 8
                    && row.wire.flags & READ_ONLY == 0
                    && self.focus == row.wire.id
                    && matches!(&request.data,Some(ActionData::Value(v)) if v.len()<1024 && !v.contains('\0')) =>
            {
                REPLACE
            }
            _ => return None,
        };
        let mut parent = row.wire.parent;
        for _ in 0..=self.entries.len() {
            if parent == 0 {
                return Some((row.wire.id, action));
            }
            let current = self.entries.get(&parent)?;
            if !current.available() {
                return None;
            }
            parent = current.wire.parent;
        }
        None
    }
}

type Shared = Arc<Mutex<Model>>;
struct Activate(Shared);
impl ActivationHandler for Activate {
    fn request_initial_tree(&mut self) -> Option<TreeUpdate> {
        Some(self.0.lock().ok()?.tree())
    }
}
struct Actions {
    host: u64,
    state: Shared,
}
impl ActionHandler for Actions {
    fn do_action(&mut self, request: ActionRequest) {
        let Some((id, action)) = self
            .state
            .lock()
            .ok()
            .and_then(|s| s.resolve_action(&request))
        else {
            return;
        };
        // No borrowed pointer crosses the thread boundary. The runtime validates
        // the generation-tagged host, wakes the event loop and admits the action.
        unsafe {
            if action == REPLACE {
                if let Some(ActionData::Value(value)) = request.data {
                    poraui_access_replace(self.host, id, value.as_ptr(), value.len());
                }
                return;
            }
            blood_ui_post_event(
                self.host,
                EVENT,
                action,
                id as u32 as i64,
                (id >> 32) as i64,
            );
        }
    }
}
struct Deactivate(Shared);
impl DeactivationHandler for Deactivate {
    fn deactivate_accessibility(&mut self) {
        if let Ok(mut state) = self.0.lock() {
            state.announcement = None;
        }
    }
}

/// One owned adapter per live window. The shell serializes all calls to this object.
pub struct Bridge {
    adapter: Adapter,
    state: Shared,
}

impl Bridge {
    fn sync(&mut self) {
        self.adapter
            .update_if_active(|| self.state.lock().unwrap_or_else(|e| e.into_inner()).tree());
    }
}

fn protected<T: Default>(f: impl FnOnce() -> T) -> T {
    catch_unwind(AssertUnwindSafe(f)).unwrap_or_default()
}

/// Create a provider for a display-backed, generation-tagged host.
///
/// # Safety
/// The title points to a valid NUL-terminated string for this call.
#[no_mangle]
pub unsafe extern "C" fn poraui_access_open(
    title: *const c_char,
    host: u64,
    focused: bool,
) -> *mut Bridge {
    protected(|| {
        if title.is_null() || host == 0 {
            return std::ptr::null_mut();
        }
        let state = Arc::new(Mutex::new(Model {
            title: CStr::from_ptr(title).to_string_lossy().into_owned(),
            scale: 1.0,
            ..Default::default()
        }));
        let mut adapter = Adapter::new(
            Activate(state.clone()),
            Actions {
                host,
                state: state.clone(),
            },
            Deactivate(state.clone()),
        );
        adapter.update_window_focus_state(focused);
        Box::into_raw(Box::new(Bridge { adapter, state }))
    })
}

unsafe fn borrowed<'a, T>(ptr: *const T, len: u64) -> Option<&'a [T]> {
    if len == 0 {
        return Some(&[]);
    }
    if ptr.is_null() || !ptr.is_aligned() || len > (isize::MAX as u64) / (size_of::<T>() as u64) {
        return None;
    }
    Some(std::slice::from_raw_parts(ptr, len as usize))
}

/// Publish one validated delta. A failed validation leaves the old tree intact.
///
/// # Safety
/// The bridge is live and exclusively owned, and each pointer is readable for its element count.
#[no_mangle]
pub unsafe extern "C" fn poraui_access_update(
    ptr: *mut Bridge,
    rows: *const Wire,
    count: u64,
    removed: *const u64,
    removed_count: u64,
    text: *const u8,
    text_len: u64,
    focus: u64,
    changed: bool,
    width: u32,
    height: u32,
    scale: f32,
) -> bool {
    protected(|| {
        let (Some(bridge), Some(nodes), Some(ids), Some(bytes)) = (
            ptr.as_mut(),
            borrowed(rows, count),
            borrowed(removed, removed_count),
            borrowed(text, text_len),
        ) else {
            return false;
        };
        let Ok(mut state) = bridge.state.lock() else {
            return false;
        };
        if !scale.is_finite() || scale <= 0.0 || !state.apply(nodes, ids, bytes, focus, changed) {
            return false;
        }
        state.scale = f64::from(scale);
        state.width = f64::from(width) * state.scale;
        state.height = f64::from(height) * state.scale;
        drop(state);
        bridge.sync();
        true
    })
}

/// Update the X11 root window's physical bounds on a native move or resize.
///
/// # Safety
/// The pointer must be null or refer to a live, exclusively borrowed bridge.
#[no_mangle]
pub unsafe extern "C" fn poraui_access_bounds(
    ptr: *mut Bridge,
    x: f32,
    y: f32,
    width: u32,
    height: u32,
    scale: f32,
) {
    protected(|| {
        if let Some(b) = ptr.as_mut() {
            let bounds = Rect::new(
                x.into(),
                y.into(),
                (x + width as f32 * scale).into(),
                (y + height as f32 * scale).into(),
            );
            b.adapter.set_root_window_bounds(bounds, bounds);
        }
    })
}

/// Synchronize window focus independently of the currently focused widget.
///
/// # Safety
/// The pointer must be null or refer to a live, exclusively borrowed bridge.
#[no_mangle]
pub unsafe extern "C" fn poraui_access_focus(ptr: *mut Bridge, on: bool) {
    protected(|| {
        if let Some(b) = ptr.as_mut() {
            b.adapter.update_window_focus_state(on);
        }
    })
}

/// Publish a live announcement only when accessibility has an active listener.
///
/// # Safety
/// The bridge must be live and exclusively owned, and the byte slice must remain readable for this call.
#[no_mangle]
pub unsafe extern "C" fn poraui_access_announce(
    ptr: *mut Bridge,
    text: *const u8,
    len: u64,
    polite: bool,
) -> bool {
    protected(|| {
        let (Some(bridge), Some(bytes)) = (ptr.as_mut(), borrowed(text, len)) else {
            return false;
        };
        let Ok(label) = std::str::from_utf8(bytes) else {
            return false;
        };
        let mut sent = false;
        bridge.adapter.update_if_active(|| {
            let mut s = bridge.state.lock().unwrap_or_else(|e| e.into_inner());
            s.announcement = Some((
                label.to_owned(),
                if polite {
                    Live::Polite
                } else {
                    Live::Assertive
                },
            ));
            sent = true;
            s.tree()
        });
        sent
    })
}

/// Retire one adapter, invalidate its actions and clear its owned semantic strings.
///
/// # Safety
/// A non-null pointer must come from poraui_access_open and be closed exactly once.
#[no_mangle]
pub unsafe extern "C" fn poraui_access_close(ptr: *mut Bridge) {
    protected(|| {
        if !ptr.is_null() {
            let bridge = Box::from_raw(ptr);
            if let Ok(mut model) = bridge.state.lock() {
                model.closed = true;
                model.announcement = None;
                model.entries.clear();
            }
            drop(bridge);
        }
    })
}

#[cfg(test)]
mod tests;
