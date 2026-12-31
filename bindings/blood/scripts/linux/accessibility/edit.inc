// Replace through the same local selection and IME routes as keyboard editing.
// An AT-SPI callback never receives the shell pointer or targets another process.
// Decline stale focus, an outstanding composition, a busy input queue and values
// that cannot be represented atomically by this version of Blood.
#ifndef PORAUI_MAX_VALUE_EDIT_CAP
#define PORAUI_MAX_VALUE_EDIT_CAP 1024u
#endif
void poraui_access_replace(uint64_t host, uint64_t owner, const uint8_t *data, size_t length) {
#if !UI_LINUX_HAS_TEXT_INPUT
#error The release host must provide the Wayland text-input-v3 bindings
#endif
    if (!owner || !data || length >= PORAUI_MAX_VALUE_EDIT_CAP ||
        (length && ui_utf8_clamp(data, length, length) != length)) return;
    BORROW_SHELL(s, host);
    if (!s || s->kind == UI_SURFACE_HEADLESS) return;
    pthread_mutex_lock(&s->mu);
    const bool ready = !atomic_load_explicit(&s->dead, memory_order_acquire) &&
        !ui_shell_core_is_closing(&s->core) && ui_shell_core_is_visible(&s->core) &&
        s->hero_access_target == owner && s->hero_access_focused &&
        s->head == s->tail && s->posts.head == s->posts.tail && !s->quit_pending &&
        !s->ime_preedit.len && !s->ime_commits.count;
    if (ready) {
        const uint64_t now = mono_ns();
        // Both events fit in the empty queue. No event can run between them.
        (void)push_locked(s, (HostEvent){.kind=EV_KEY, .mods=MOD_PRIMARY, .a='a', .t_ns=now});
        if (length)
            ui_linux_ime_queue_commit_locked(s, data, (uint32_t)length, false, now);
        else
            (void)push_locked(s, (HostEvent){.kind=EV_KEY, .a=127, .t_ns=now});
    }
    pthread_mutex_unlock(&s->mu);
    if (ready) signal_wake(s);
}
