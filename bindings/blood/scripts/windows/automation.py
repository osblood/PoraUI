"""Bind native UI Automation to the current editor and retire providers with their nodes."""

import shutil
from hashlib import sha256
from pathlib import Path

from build_wasm import replace

HERE = Path(__file__).resolve().parent
DIGESTS = {
    "shell_win.c": "a38370476627ab624f22873c3b862886d7b09205b20aac210ccf8b6b0e62e3b4",
    "uia_win.c": "91a39fbbf71803b5e3e674171ef43463962de3351d77743412269c0357d9b385",
}


def generation_checks(code):
    # Blood IDs are stable view paths. Reopening an overlay can reuse a path
    # after its provider has been removed. Track the mount on the entry, not
    # in the scene ID used by Blood's focus and event routing.
    for field in ("UiA11yNode node;", "uint64_t                    node_id;"):
        code = replace(code, field, field + "\n    uint64_t generation;")
    code = replace(
        code, "struct UiWinA11y {", "struct UiWinA11y {\n    uint64_t next_generation;"
    )
    code = replace(
        code,
        "        wchar_t *new_label =",
        """        if (is_new || e->node.role != n->role || e->node.parent != n->parent)
            e->generation = ++a->next_generation;
        wchar_t *new_label =""",
    )
    code = replace(
        code,
        "    n->node_id = node_id;",
        """    n->node_id = node_id;
    AcquireSRWLockShared(&tree->mu);
    int32_t ix = tree->detached ? -1 : find_entry_locked(tree, node_id);
    n->generation = ix < 0 ? 0 : tree->entries[ix].generation;
    ReleaseSRWLockShared(&tree->mu);""",
    )
    code = replace(
        code,
        "static HRESULT a11y_dispatch_action_if(UiWinA11y *a, uint32_t action, uint64_t node_id,",
        """static int32_t hero_entry_locked(UiWinA11y *a, uint64_t id, uint64_t generation) {
    int32_t ix = find_entry_locked(a, id);
    return ix >= 0 && generation && a->entries[ix].generation == generation ? ix : -1;
}

static HRESULT a11y_dispatch_action_if(UiWinA11y *a, uint32_t action, uint64_t node_id, uint64_t generation,""",
    )
    # Every consumer, including readback, must reject retired providers.
    lookup = "find_entry_locked(a, self->node_id)"
    if code.count(lookup) != 8:
        raise ValueError("Check UI Automation node lookups")
    code = code.replace(lookup, "hero_entry_locked(a, self->node_id, self->generation)")
    for old, new in [
        (
            "find_entry_locked(a, node_id);",
            "hero_entry_locked(a, node_id, generation);",
        ),
        (
            "a11y_dispatch_action(UiWinA11y *a, uint32_t action, uint64_t node_id)",
            "a11y_dispatch_action(UiWinA11y *a, uint32_t action, uint64_t node_id, uint64_t generation)",
        ),
        (
            "a11y_dispatch_action_if(a, action, node_id, NULL)",
            "a11y_dispatch_action_if(a, action, node_id, generation, NULL)",
        ),
        (
            "UI_A11Y_ACT_FOCUS, self->node_id)",
            "UI_A11Y_ACT_FOCUS, self->node_id, self->generation)",
        ),
        (
            "self->node_id, role_is_invokable)",
            "self->node_id, self->generation, role_is_invokable)",
        ),
        (
            "self->node_id, role_supports_toggle)",
            "self->node_id, self->generation, role_supports_toggle)",
        ),
    ]:
        code = replace(code, old, new)
    # Give a remounted fragment a distinct UIA RuntimeId even when Blood
    # intentionally reuses the control's key.
    start = code.index("static HRESULT STDMETHODCALLTYPE node_frag_runtime_id(")
    end = code.index("static HRESULT STDMETHODCALLTYPE node_frag_bounds(", start)
    section = code[start:end]
    for old, new in [
        ("VT_I4, 0, 3u", "VT_I4, 0, 5u"),
        ("int ids[3]", "int ids[5]"),
        (
            "(int)(self->node_id >> 32),",
            "(int)(self->node_id >> 32),\n        (int)(self->generation & 0xFFFFFFFFuLL), (int)(self->generation >> 32),",
        ),
        ("i < 3;", "i < 5;"),
    ]:
        section = replace(section, old, new)
    return code[:start] + section + code[end:]


def provider(code):
    code = generation_checks(code)
    start = code.index("// UiWinA11yActionFn / WindowHost carry only")
    end = code.index("// ToggleState_Off", start)
    code = (
        code[:start]
        + """// Keep data, validity and action state independent.
#define PORAUI_INVALID 64u
#define PORAUI_UIA_ItemStatusPropertyId 30026
#define PORAUI_UIA_IsDataValidForFormPropertyId 30103
HRESULT poraui_set_value(void *ctx, HWND hwnd, LPCWSTR value);
static bool value_is_read_only(uint8_t flags) {
    return (flags & (UI_A11Y_FLAG_READ_ONLY | UI_A11Y_FLAG_DISABLED)) != 0u;
}

"""
        + code[end:]
    )
    code = replace(
        code,
        "                case UI_UIA_HelpTextPropertyId:",
        """                case PORAUI_UIA_IsDataValidForFormPropertyId:
                    pRetVal->vt = VT_BOOL;
                    pRetVal->boolVal = (n->flags & PORAUI_INVALID) ? VARIANT_FALSE : VARIANT_TRUE;
                    break;
                case PORAUI_UIA_ItemStatusPropertyId:
                    if (n->flags & PORAUI_INVALID) {
                        pRetVal->vt = VT_BSTR;
                        pRetVal->bstrVal = SysAllocString(L"Invalid");
                    } else if (n->role == UI_A11Y_ROLE_BUTTON && !enabled &&
                               e->value && wcscmp(e->value,L"Busy") == 0) {
                        pRetVal->vt = VT_BSTR;
                        pRetVal->bstrVal = SysAllocString(L"Busy");
                    }
                    break;
                case UI_UIA_HelpTextPropertyId:""",
    )
    return replace(
        code,
        """                // Read-only (UI_A11Y_FLAG_READ_ONLY or no host set-value callback yet).
                hr = UIA_E_INVALIDOPERATION;""",
        """                // Keep the shared provider lock across the callback so teardown
                // cannot free action_ctx. Only the focused, writable field can accept it.
                hr = !value_is_read_only(n->flags) && a->has_focus && a->focus_id == n->id
                    ? poraui_set_value(a->action_ctx, a->hwnd, val) : UIA_E_INVALIDOPERATION;""",
    )


def stage(source, work):
    data = source.read_bytes()
    if sha256(data).hexdigest() != DIGESTS[source.name]:
        raise ValueError(f"Review pinned UI Automation host {source.name}")
    folder = work / "automation"
    if not folder.exists():
        shutil.copytree(source.parent.parent, folder)
    dest = folder / "win" / source.name
    code = data.decode("utf-8")
    if source.name == "shell_win.c":
        code += "\n" + (HERE / "value_edit.inc").read_text(encoding="utf-8")
    else:
        code = provider(code)
    dest.write_text(code, encoding="utf-8")
    return dest
