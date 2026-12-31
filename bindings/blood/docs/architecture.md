# How a PoraUI frame works

An application keeps a model and a message type. Its draw function borrows the model and emits into the current `ui.View<Msg>`. Scoped body closures compose slots without allocating a separate widget tree. Input returns a typed intent to the owner. The owner mutates its model, then requests effects such as focus through `ui.Cmds`.

## Package boundaries

Blood validates the namespace of every declaration when loading a Git dependency. A workspace can pass local checks with a namespace that the same package cannot publish. The package names below match the actual export owners. The [consumer check](../scripts/check_consumer.py) installs a tagged Git fixture from the README and builds an unrelated application.

| Package | Owns | Permissions |
| --- | --- | --- |
| `poraui.core` | Roles, linear color, picker math, selections, validation, search, civil date and time | Empty capability set, no FFI |
| `poraui.theme` | Presets, resolved tokens, sparse documents and Lucide paths | Empty capability set, no FFI |
| `poraui` | Direct controls, layout and native semantics | Empty host capabilities. Grants the official `ui` host and its relayout callback |
| `poraui.scene` | Hostless interaction harness, stable node paths, spring reservation | Empty host capabilities. Uses the official UI library and relayout callback |
| `poraui.capture` | Window entry, replay and pixel transport | Declares Env, Fs, Process and Stdio. An application must also grant FFI for the delegated window host |
| `poraui.terminal` | Optional terminal palette and pane update | Isolated terminal dependency graph and workspace grants |

`gallery`, `checks`, `benchmarks` and the four applications in `examples` provide the host layers at their entry points. The component packages contain no desktop shell, platform FFI declarations or background services.

The scene harness and GPU recorder are separate because Blood rechecks effect requirements on Git dependencies. A capture package with `caps: []` can pass workspace checks and still be refused by a fresh consumer. The harness stays usable in an application with no OS capabilities. Only the recorder needs the ability to read scripts, save files, parse command-line arguments and run FFmpeg. See [the standalone packages](agents/installation.md) and [the installation test](../scripts/check_consumer.py).

## Colors and theme ownership

A `poraui.core.Color` selects a role. A `poraui.core.RgbaColor` holds linear channels with straight alpha. Convert it with `poraui.ink` when emitting UI. OKLab mixes premultiply opacity, preserve endpoints and retain out-of-gamut coordinates until display conversion. The translucent paint helper `poraui.for_blend` solves for a linear source over the intended surface.

The website initializes the actual Blood model with `.BloodRed` before the first frame. The desktop entry keeps `.Default` until an explicit `--accent` is supplied. Both use the same seven presets. The red preset deepens on hover and press to keep its white label readable. A single packed Wasm value carries the focus RGB, appearance and preset back to the browser. Native text overlays follow the active focus color without serializing JSON on each frame. A visitor's edited picker value stays separate from the accent.

Store a `poraui.theme.ThemeDocument` as the editing model. It contains only overrides. Resolve a new theme when an override changes. This keeps derived hover, pressed and soft colors live across round trips. The token generator owns the definitions in both records. The seven-slot native adapter assigns subtle text an actual foreground color. Surface backgrounds come from independent tokens.

## Input and focus

Blood records keyboard focus independently of the shape that receives the ring. An action binds its own stable ID to `Style.focus_for`. A virtual collection receives a typed focus event, chooses one anchor outside the row loop and insets its outline by four points to keep the 3.5-point native stroke inside the clip. Selection and keyboard focus are independent. Named canvas content such as an icon or spinner has a semantic parent because a canvas on its own is a layout spacer in Blood 0.0.28.

The gallery uses `poraui.capture.command_themed` to keep native window chrome, selection colors and keyboard rings synchronized with the model. The same choice reaches the Wasm host when a theme document changes. The theme is local to the window.

On Linux, Blood 0.0.28 supplies semantics but lacks a desktop screen reader bridge. The release host forwards the visible tree to the [AccessKit Unix adapter](https://docs.rs/accesskit_unix/0.24.2/accesskit_unix/struct.Adapter.html). A window owns its adapter and retires it at shutdown. The bridge validates action ownership against the current tree. A dismissed panel cannot act on a control behind it. Whole-value text replacement is restricted to the focused editable field, without a pending input event or active composition. Oversized edits are rejected. The adapter runs outside the library and is absent from headless rendering.

The staged Linux shell handles X11 destruction before attempting another swapchain configuration. An XCB geometry check on configuration also covers the interval between a resize and delivery of the destruction event. Regular redraws incur no geometry round trip. The build generates the Wayland text-input-v3 protocol in its private directory.

Blood 0.0.28 supplies Windows UI Automation roles but reports every value provider as read-only. The Windows release host adds an editor callback. A provider belongs to one mount of the view. Presenting another dialog with the same Blood key cannot revive an earlier provider. Readback, toggle, activation and focus all check that identity. The operating system can move focus to the requested editor first. The callback then checks the exact focused ID, enabled state, composition, queue and foreground window. Windows and Linux use the window’s own input queue, with a 1,023-byte UTF-8 limit per whole-value edit. Neither host puts input on the clipboard.

- Use stable keys inside their actual owner. A control emitted with an index keeps its original source ID when a collection is filtered or sorted.
- A picker projects indices once on change. It retains the positions of the first and last enabled rows. Opening with an arrow scrolls the target into the virtual window before focusing it.
- Disclosures keep their model state outside the animated region. Overlays remember the initiating control per instance. Cancel a range selection to restore the prior value. Update application drafts on explicit confirmation.
- The validation bit is separate from the editor’s text. The web adapter exposes it as `aria-invalid` without replacing the input value. The multiline projection verifies the focused ID, current hit target and document revision before accepting an edit.
- The browser reads the same semantic nodes as the native host. Static text and headings use non-focusable HTML. Only the active layer is announced while a modal is visible.

## Work per frame

`poraui.core.SelectedKeys` uses a set with borrowed string membership. Removing a key while preserving order can move subsequent entries. The draw path uses constant-time membership. `poraui.core.Filter` compiles a KMP pattern on query changes and streams each candidate through simple case folding, base-letter normalization and common ligature expansions. It does not allocate normalized row strings.

The list emits a bounded visible range plus overscan. The table and four searchable pickers reuse it. Supply a revision only when it covers the caller’s columns, callbacks and configuration. Theme, projection, selection, cursor and scroll state participate in the view stamp. Styles are created once per frame outside row loops. Immutable Lucide geometry uses `canvas_static` so an unchanged retained row can be replayed.

## Motion and GPU work

The first newly mounted node owns the entrance. Blood suppresses nested entrances if the parent also just appeared. Dialogs give the stationary backdrop and moving panel separate identities, preserving each transition while the top layer blocks input. Reserving 256 native motion slots per interactive gallery window removes capacity growth during a drawer reversal. See the [paired allocation measurements](evidence/motion-reservation.json). Larger scenes can grow past this starting capacity.

Blood owns the timebase, hit tree and spring state. Motion uses the native spring tokens, shared markers and mount transitions. Reduced and instant preferences turn off indefinite canvases. Tests drive reversals, settle the scene and assert its next step is idle.

The stock build uses the installed Blood renderer. The optimized Linux and Windows gallery builds consume the official portable IR export. The scripts validate its source and IR digests, work in a disposable directory and keep the original compiler, package cache and lockfile intact. The optimization is optional for applications using the library.

The Vulkan and D3D12 WARP shaders identify the fully covered interior of large quads in the vertex stage. The fragment path retains border, corner, clip, shadow and dither treatment. Physical D3D12 uses Blood’s original quad and vibrancy shaders for exact pixel parity. On D3D12 WARP an additional per-window texture retains the base layer. Exact comparisons of geometry, glyphs, bands and effective clip rectangles bound the region to repaint. Overlays composite over the restored base on each frame. Atlas resets, geometry changes, resource failures and unsupported primitives fall back to a full repaint. The cache is released with the target and is never shared between windows. A separate WARP pipeline handles large uniform-radius panels with analytic shadows. Its fast path keeps the Gaussian edge, corner coverage and transfer-function behavior. The [paired measurements](evidence/windows-overlays-120.json) compare this change to the preceding optimized build.

On a Linux CPU adapter, an opaque, pixel-aligned background can become the render pass clear. Only a contiguous prefix of band zero that covers the entire target qualifies. A dedicated pipeline handles other large, snapped, flat rectangles, including scrims. The original drawing order, blend state and first-instance offsets are preserved. Fractional coverage, partial clips, borders, shadows, curves and hardware adapters follow the general path. This adds one pipeline on a software adapter and no extra render target. The [paired Linux trials](evidence/linux-overlays-120.json) measure the effect on overlays.

## WebGPU text and shape order

Applications use the same `poraui` components and theme tokens on desktop and web. Desktop hosts use native font families. The gallery’s `ui.web` host loads [Inter v21 Latin](../assets/inter/SOURCE.md) (variable weights 100–900) before the first frame and falls back to system fonts if loading fails.

Blood emits ordered drawing bands for the base and overlay. The [text atlas](../gallery/browser/atlas.js) packs visible runs into a reusable texture, preserving fractional text origins. Transparent dismissal labels remain accessible without occupying texture space. Each band draws quads, strokes and glyphs in order so later shapes can cover earlier text. This avoids copying the presentation canvas between bands, which could leave panels blank in WebKit.

For an unclipped, full-viewport dialog backdrop, the [frost filter](../gallery/browser/frost.js) blurs the base in linear light before drawing the overlay. Local or clipped panels leave the surrounding content alone. When an HTML editor or embedded surface sits between layers, the host uses a separate overlay canvas and skips the GPU blur. Both layers share one queue submission. The renderer releases its atlas and filter textures on teardown. If WebGPU setup fails, the host uses Canvas 2D with CSS blur.

See [platform setup](platforms.md), [measurement results](performance.md) and [the verification record](verification.md).
