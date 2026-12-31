# Headless gallery

The same model and draw functions drive the native window, Wasm host and GPU captures. `poraui.scene.Harness` exercises a headless window, real scene routing and deterministic outline text. Warm twice, invalidate and test allocations around the following redraw. Use actual host captures to check text layout and color.

For an external dependency, use the [hostless test](installation.md#hostless-interaction-test) for semantic checks. To run a GPU capture use the [Hello manifest](installation.md#capture-the-hello-example). Only the latter grants the recorder access to files and processes.

## Scene registry

The web gallery starts in Blood Red. Set `--accent blood-red` on a native capture to match it, or `?accent=default-blue` in the browser to match the native blue preset. The other IDs are `emerald`, `rose`, `amber`, `violet` and `cyan`. A color explicitly selected by a visitor survives a theme switch.

`--list-scenes` prints 211 names in reference order. There are 26 shell scenes across eleven categories, 82 tiles, 20 interactive states and 83 focused stages (extending the original 182-scene PoraUI Rune baseline with `togglebuttongroup`, `disclosuregroup`, `switchgroup`, `emptystate`, `calendaryearpicker` and the six charts). `rune-kit-interop` is the compatibility name for the Blood ui.kit page. Focused stages include `theme-preview`.

```sh
blood build gallery.main -o gallery-app
./gallery-app --scene overview --theme dark --size 1200x800 --snap overview.png
./gallery-app --scene tile:button --theme light --scale 2 --snap button.png
./gallery-app --scene state:select-open --snap select.png
./gallery-app --scene focused:tabs --fps 120 --frames 360 --script scripts/workloads/tabs.json --trace tabs.json
./gallery-app --scene overlays --fps 60 --frames 180 --script scripts/video_scripts/07-overlays.json --video layers.mp4 --strip layers.png
```

The default sizes are 1200×800, 624×361 for tiles and states, and 726×420 for focused stages. `--out DIR` saves a PNG sequence. `--motion` accepts `full`, `reduced` or `instant`. FFmpeg is needed for `--video` only. Capture writes are atomic for individual PNGs and traces. `--snap` records the first frame, so pass `--motion instant` to see a chart after its entrance (`scripts/pixel_parity.py` does this for every chart scene). Use a fresh output directory for each run.

Scripts contain an ordered `events` array. `t` is absolute time in seconds. `key` identifies slash-separated view IDs, with `#0` for index zero. Tap, move, down, up and scroll can use coordinates in points. A key event uses `name` such as `ArrowRight` or `Escape`. A type event commits `text` to the focused field.

Use `--trace-pixels` with `--trace` to include a digest of every full RGBA readback. Hashing happens outside the measured interval. Use separate files for input and output. `scripts/compare_replays.py` compares the image digest, accessibility and node counts and scheduler state at every timestamp.

For icons, build `checks.main` and use `python3 scripts/verify_icons.py --bin ./icon-check --out artifacts/icons`. `checks.main` renders all 368 symbols across two bounded pages (`icons` and `icons-2`, 210 icons max per frame to stay under Blood 0.0.28 Windows D3D12's 4,096-stroke cap, `anomalyco/blood#13139`), which `verify_icons.py` stitches into each verified sheet with no font dependencies. The focused PoraIcon demo also exposes the complete list by name.

Use `python3 scripts/check_focus.py --bin ./gallery-app --out artifacts/keyboard` to verify all four sides of a rendered ring after actual Tab, ArrowDown and End inputs at 1× and 2×. Editable text fields (`focused:input`) are intentionally excluded because PoraUI omits `focus_for` on them to avoid upstream Blood 0.0.28 **U2** (see [components](components.md#upstream-blood-0028-engine-limits-u1u8)). The JSON trace includes `keyboard_focus` and `ring` in logical coordinates and excludes the text users enter. Screenshots still contain visible text, so keep private content out of fixtures.

For applications that switch themes at runtime, use `poraui.capture.command_themed` with a callback returning `.Some(model.theme.is_dark())`. Use `faces` on `poraui.capture.Options` (`poraui.capture.Face`, `slot >= ui.FACE_USER`) to register application fonts before scene layout, and `poraui.capture.to_straight_rgba` with `poraui.capture.readback_encoding` to convert native linear-premultiplied BGRA8 readbacks into straight RGBA8 PNG bytes (bit-exact no-op for opaque frames). Use `poraui.scene.reserve_motion(mut scene)` once when building a custom host to reserve the same spring capacity used by the gallery.

The CLI rejects aliases of input and output files, including hard links, and reserves `frame-000000.png` through the requested sequence length under `--out`. Keep other files in separate paths. FFmpeg encodes into a private sibling directory and the CLI replaces the MP4 only after a successful encode. Verify failure and replacement behavior with `python3 scripts/check_capture.py --bin ./gallery-app --video`.

## Browser

The reusable, gallery-free Wasm browser runtime lives in `scripts/wasm_runtime.py` + `scripts/wasm_render.py` (`RUNTIME_VERSION = "0.4.0"`, `stage_runtime`, `adapt_window`, `adapt_host`, `adapt_render`); `scripts/build_wasm.py` layers opt-in gallery hooks (`apply_gallery_window`, `apply_gallery_host`) on top. `start(opts)` accepts `font`, `displayScrim`, `resolveFont`, `fontGeneration`, `onEdit`, `onTeardown`, and `onStart`. Run `python3 scripts/build_wasm.py`, `node scripts/test_wasm_runtime.mjs`, and `node scripts/check_wasm.mjs dist/wasm32-web`. Serve the resulting folder over HTTP. Select `?component=button&embed=1&theme=dark`, `?tile=button`, `?state=select-open`, `?example=button:variants`, `?app=hello` (`hello`, `form`, `theme-switch`, `workspace`), or `?category=forms`. The bridge accepts only the same-origin parent. The messages are `poraui-blood:set-theme`, `poraui-blood:set-theme-doc`, `poraui-blood:set-accent`, `poraui-blood:set-state`, `poraui-blood:set-view`, `poraui-blood:resize`, and `poraui-blood:capture-batch` (offscreen `1×`/`2×` PNG capture for `example:*`, `tile:*`, and `app:*` stills without disturbing the live WebGPU canvas). Wait for `poraui-blood:ready` before sending edits. A view change calls `size()` before `host.configure()`, resets `s.surface` cleanly (zero exiting-ghost bleed), discards stale field and overlay state, keeps the Wasm instance and WebGPU device alive, and retains the theme document. Browser text uses `InterText` (`poraui.core.inter_advance_bytes`), `UI_RUN_ON_LIGHT`/`UI_RUN_ON_DARK` coverage transfer (`atlas.js`), `Intl.Segmenter` word+grapheme wrapping with `withFonts` font-generation invalidation and `letterSpacing`/`tabularDigits` atlas tracking, DOM-attached offscreen canvases for CoreGraphics font smoothing, and `alphabetic` `UI_RUN_TRIM_CAP` baseline placement. Rounded frosted overlays (`QUAD_FROST`) sync pointer-transparent backdrop divs via `frost.js` (`syncLocalFrost`, `--blood-local-frost`) and punch out detached interior overlay shadows before tint blending (`frostPunchPipeline` on WebGPU, `destination-out` on Canvas 2D).

## Theme and state messages

For a same-origin frame use the exact parent origin for every message and verify the child window before acting on a response. Select one view with `poraui-blood:set-view` and an explicit `category`, `tile`, `state` or `component`. The galleries accept `poraui-blood:set-theme` with a `dark` boolean, `poraui-blood:set-accent` with the preset ID and `poraui-blood:set-state` with the optional booleans `disabled`, `pending` and `invalid`.

`poraui-blood:set-theme-doc` accepts a complete sparse `document` string or object. To update individual controls send `l`, `c`, `h`, `radius`, `borderWidth`, `vibrant` or `accent`. An integer `request` asks the browser to reply with `poraui-blood:studio` carrying the matching request ID and the document serialized by Blood. The reply contains the resolved accent, foreground, hover, pressed and soft colors in RGBA byte order and the computed text contrast. Ignore stale replies. An invalid document is rejected before the existing model changes.

The website also uses an opaque sandbox with a dedicated MessagePort. Only a child from the expected iframe with the per-mount fragment can bind the port. No command accepts arbitrary script, filesystem paths or network URLs.

## Website assets

The site starts on Blood Red, including initial Wasm frames, code samples, example screenshots and recordings. When a visitor selects a different preset in the gallery, `poraui-blood:accent-changed` keeps the launch link in sync. The website staging script checks the declared preset and representative pixels, then records content hashes. Keep the unmodified reference comparison separate.

```sh
python3 scripts/pixel_parity.py --bin ./gallery-app --out-dir artifacts/site --accent blood-red --jobs 2
python3 scripts/capture_examples.py --out artifacts/examples --accent blood-red
python3 scripts/record_parity_videos.py --bin ./gallery-app --out artifacts/clips --accent blood-red
python3 scripts/record_parity_videos.py --bin ./gallery-app --out artifacts/clips-2x --accent blood-red --scale 2
python3 scripts/stage_site.py --site ../porabuild-website --gallery artifacts/site --clips artifacts/clips --clips-2x artifacts/clips-2x --examples artifacts/examples --docs
```

For production, download the verified GitHub release assets into an empty directory and run `npm run sync:poraui-blood-release -- /path/to/release` in the website checkout. Run `npm run check:poraui-blood -- --require-release` and `npm run build`. With the matching Playwright Chromium installed, `npm run smoke:poraui-blood` checks the live and fallback views.

On a WebGPU-capable Mac, follow the WebKit pixel check in `docs/platforms.md`. To capture the website, start the production server on port 44188 or set `PORAUI_BLOOD_BASE_URL` to the deployed origin for this invocation. Run `npm run capture:poraui-blood` in the site checkout with Playwright WebKit installed. Each PNG in `outputs/poraui-blood-captures` is 2880×1800. Capture the page in each appearance and link the original files individually.
