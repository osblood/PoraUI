// UIA holds the tree's reader lock, the same lifetime guarantee as on_a11y_action.
// Use the window's private IME queue. Never send input to the system or clipboard.
// Refuse a busy queue, a partial conversion or an active native composition.
#ifndef UIA_E_INVALIDOPERATION
#define UIA_E_INVALIDOPERATION ((HRESULT)0x80131509L)
#endif
#ifndef PORAUI_MAX_VALUE_EDIT_CAP
#define PORAUI_MAX_VALUE_EDIT_CAP 1024u
#endif
HRESULT poraui_set_value(void *ctx, HWND hwnd, LPCWSTR value) {
    WinShell *s = (WinShell *)ctx;
    if (!s || !hwnd || !value) return E_INVALIDARG;
    if (GetForegroundWindow() != hwnd || !IsWindowVisible(hwnd)) return UIA_E_INVALIDOPERATION;

    size_t units = 0;
    while (units < PORAUI_MAX_VALUE_EDIT_CAP && value[units]) ++units;
    if (units >= PORAUI_MAX_VALUE_EDIT_CAP) return E_INVALIDARG;
    uint8_t bytes[PORAUI_MAX_VALUE_EDIT_CAP];
    int length = units ? WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, value,
        (int)units, (char *)bytes, (int)sizeof(bytes) - 1, NULL, NULL) : 0;
    if (units && length <= 0) {
        SecureZeroMemory(bytes, sizeof(bytes));
        return E_INVALIDARG;
    }

    HRESULT hr = UIA_E_INVALIDOPERATION;
    AcquireSRWLockExclusive(&s->mu);
    if (!s->headless && !ui_shell_core_is_closing(&s->core) && s->hwnd == hwnd &&
        s->ime_cursor.active && !s->ime_preedit.len && !s->ime_commits.count &&
        s->head == s->tail && !s->quit_pending) {
        const uint32_t tail = s->tail;
        const uint64_t now = mono_ns();
        const uint32_t queued = length ? ui_ime_commit_queue_push(&s->ime_commits, bytes, (size_t)length) : 0u;
        // The two events must commit as one unit. No independent selection
        // change survives an error and no other edit can interleave here.
        HostEvent select = { .kind = EV_KEY, .mods = UI_MOD_CMD, .a = 'a', .t_ns = now };
        HostEvent commit = length
            ? (HostEvent){ .kind = UI_EV_COMMIT, .a = length,
                .b = (int32_t)ui_utf8_first_scalar(bytes, queued), .t_ns = now }
            : (HostEvent){ .kind = EV_KEY, .a = UI_KEY_BACKSPACE, .t_ns = now };
        if (queued == (uint32_t)length && push_locked(s, select) && push_locked(s, commit)) {
            hr = S_OK;
            if (s->wake_event) (void)SetEvent(s->wake_event);
        } else {
            s->tail = tail;
            if (queued) ui_ime_commit_queue_unpush(&s->ime_commits);
        }
    }
    ReleaseSRWLockExclusive(&s->mu);
    SecureZeroMemory(bytes, sizeof(bytes));
    if (hr == S_OK) signal_wake_post_hwnd(s);
    return hr;
}
