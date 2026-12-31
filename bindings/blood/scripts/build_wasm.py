#!/usr/bin/env python3
"""Build the PoraUI interactive gallery Wasm bundle on top of the reusable wasm_runtime."""

import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from wasm_render import adapt_render
from wasm_runtime import (
    CACHE,
    ROOT,
    adapt_host as adapt_runtime_host,
    adapt_window as adapt_runtime_window,
    package,
    replace,
    stage_runtime,
)


def apply_gallery_window(src):
    """Opt-in gallery plugin adding `studio()` and `configure(options)` to `window.js`."""
    return replace(
        src,
        "    invalidateFrame() { lastFrameSeq = -1; lastFrameObj = null },",
        """    invalidateFrame() { lastFrameSeq = -1; lastFrameObj = null },
    studio() {
      return guard(() => {
        ensurePlane(planes.input, 8192)
        const { ptr } = planes.input
        const n = callExport(() => e.poraui_studio(handle, ptr, 8192)) >>> 0
        if (!n || n > 8192) throw Error('Invalid theme response')
        return JSON.parse(decoder.decode(new Uint8Array(e.memory.buffer, ptr, n)))
      })
    },
    configure(options) {
      const payload = encoder.encode(JSON.stringify(options))
      if (payload.length > 4096) return false
      return guard(() => {
        ensurePlane(planes.input, Math.max(payload.length, 1))
        new Uint8Array(e.memory.buffer, planes.input.ptr, payload.length).set(payload)
        const ok = !!callExport(() => e.poraui_configure(handle, planes.input.ptr, payload.length))
        if (ok) { lastFrameSeq = -1; lastFrameObj = null }
        return ok
      })
    },""",
    )


def apply_gallery_host(src):
    """Opt-in gallery plugin adding `paintTile`, `studio`/`configure`/`captureBatch`, and Cmd-K."""
    src = replace(
        src,
        "import { load, renderer } from './render.js'",
        "import { load, renderer, create2d } from './render.js'",
    )
    src = replace(
        src,
        "export async function start(opts = {}) {",
        """let tileUi = null, tileQueue = Promise.resolve(), tileNow = 0
const TILE_CAP_SIZES = { 'app:hello': [460, 340], 'app:form': [580, 760], 'app:theme-switch': [640, 600], 'app:workspace': [1040, 720] }
const tileSizeFor = scene => TILE_CAP_SIZES[scene] ?? ((scene.startsWith('tile:') || scene.startsWith('state:')) ? [624, 361] : [726, 420])
export function paintTile(canvas, { scene, dark = true, accent = 'default-blue', scale = 2, wasmUrl } = {}) {
  const run = async () => {
    if (!canvas || !canvas.isConnected) return false
    const mod = await compileSurfaceModule(wasmUrl ?? new URL('surface.wasm', import.meta.url).href)
    if (!canvas.isConnected) return false
    if (!tileUi || tileUi.dead) tileUi = await openWindow(mod, 624, 361, true)
    if (!tileUi.configure({ scene, dark, accent, reduced: true })) return false
    const [tw, th] = tileSizeFor(scene)
    const capScale = Number.isFinite(scale) ? Math.min(2, Math.max(1, scale)) : 2
    tileNow += 16.66667
    let frame = tileUi.step(tileNow, ev.resize, 0, tw * 16, th * 16)
    for (let i = 0; i < 24 && frame.wakeup.kind === 'now'; i++) {
      tileNow += 16.66667
      frame = tileUi.step(tileNow, 0, 0, 0, 0)
    }
    if (!canvas.isConnected) return false
    const draw = create2d(canvas)
    try { draw(frame, tw, th, capScale) } finally { draw.destroy?.() }
    return true
  }
  const job = tileQueue.then(run, run)
  tileQueue = job.catch(() => {})
  return job
}

export async function start(opts = {}) {""",
    )
    src = replace(
        src,
        "    opts?.onStart?.({ ui, teardown, surface, send, ev, cleanups, bytes, kind, stopWheelSmooth, inSurface, listen })",
        """    teardown.studio = () => ui.studio()
    teardown.configure = options => {
      stopWheelSmooth()
      if (tornDown || ui.dead || !ui.configure(options)) return false
      return !!send()
    }
    // Keep one dedicated offscreen handle for example/tile/app captures so live WebGPU state is never disturbed.
    let capUi = null, capCanvas = null, capDraw = null, capNow = 0
    const CAP_SIZES = { 'app:hello': [460, 340], 'app:form': [580, 760], 'app:theme-switch': [640, 600], 'app:workspace': [1040, 720] }
    const captureSizeFor = scene => CAP_SIZES[scene] ?? ((scene.startsWith('tile:') || scene.startsWith('state:')) ? [624, 361] : [726, 420])
    const closeCapture = () => {
      try { capUi?.close() } catch {}
      capUi = null
      capDraw?.destroy?.()
      capDraw = null
      if (capCanvas) { capCanvas.width = capCanvas.height = 0; capCanvas.remove?.(); capCanvas = null }
    }
    cleanups.push(closeCapture)
    const ensureCapture = async () => {
      if (tornDown) return null
      if (!capUi || capUi.dead) {
        capUi = await openWindow(bytes, 726, 420, true)
        if (tornDown) { closeCapture(); return null }
        capCanvas = document.createElement('canvas')
        if (typeof document !== 'undefined' && document.body) {
          capCanvas.style.display = 'none'
          capCanvas.setAttribute('aria-hidden', 'true')
          document.body.appendChild(capCanvas)
        }
        capCanvas.width = 726 * 2
        capCanvas.height = 420 * 2
        capDraw = create2d(capCanvas)
      }
      return true
    }
    teardown.captureBatch = async (scenes, { dark, accent, scale = 2, shouldCancel, onScene }) => {
      if (shouldCancel?.() || !(await ensureCapture())) return
      const capScale = Number.isFinite(scale) ? Math.min(2, Math.max(1, scale)) : 2
      for (const scene of scenes) {
        if (tornDown || shouldCancel?.()) return
        if (!capUi.configure({ scene, dark, accent, reduced: true })) continue
        const [capW, capH] = captureSizeFor(scene)
        capNow += 16.66667
        let frame = capUi.step(capNow, ev.resize, 0, capW * 16, capH * 16)
        for (let i = 0; i < 24 && frame.wakeup.kind === 'now'; i++) {
          capNow += 16.66667
          frame = capUi.step(capNow, 0, 0, 0, 0)
        }
        capDraw(frame, capW, capH, capScale)
        onScene?.(scene, capCanvas.toDataURL('image/png'))
        await new Promise(resolve => setTimeout(resolve, 0))
      }
    }
    if (opts.initial && !ui.configure(opts.initial)) throw Error('Unsupported gallery configuration')
    opts?.onStart?.({ ui, teardown, surface, send, ev, cleanups, bytes, kind, stopWheelSmooth, inSurface, listen })""",
    )
    return replace(
        src,
        "    listen(window, 'blur', () => {",
        """    listen(window, 'keydown', e => {
      if ((e.ctrlKey || e.metaKey) && !e.isComposing && e.key.toLowerCase() === 'k') {
        if (opts?.globalHotkeys === false && !inSurface(document.activeElement)) return
        e.preventDefault()
        if (!e.repeat) send(ev.key, e.ctrlKey ? 8 : 1, 107)
      }
    })
    listen(window, 'blur', () => {""",
    )


def adapt_window(src, *, gallery=False):
    out = adapt_runtime_window(src)
    return apply_gallery_window(out) if gallery else out


def adapt_host(src, *, default_font="BloodInter,system-ui,sans-serif", gallery=False):
    out = adapt_runtime_host(src, default_font=default_font)
    return apply_gallery_host(out) if gallery else out


def build(out, module=None):
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="poraui-wasm-") as tmp:
        stage = Path(tmp)
        if module:
            shutil.copyfile(module, stage / "surface.wasm")
        else:
            subprocess.run(
                [
                    "blood",
                    "build",
                    "gallery",
                    "--emit",
                    "cdylib",
                    "--target",
                    "wasm32-unknown-unknown",
                    "-o",
                    str(stage / "surface.wasm"),
                ],
                cwd=ROOT,
                check=True,
            )
        stage_runtime(
            stage,
            default_font="BloodInter,system-ui,sans-serif",
            include_notices=False,
            window_plugin=apply_gallery_window,
            host_plugin=apply_gallery_host,
        )
        for path in (ROOT / "gallery/browser").iterdir():
            if path.is_file() and path.suffix in {".html", ".css", ".js"}:
                shutil.copyfile(path, stage / path.name)
        fonts = ROOT / "assets" / "inter"
        shutil.copyfile(fonts / "inter-latin.woff2", stage / "inter-latin.woff2")
        notice_path = ROOT / "NOTICE"
        if not notice_path.is_file():
            notice_path = ROOT.parents[1] / "NOTICE"
        (stage / "NOTICE.txt").write_bytes(
            notice_path.read_bytes() + b"\n\n" + (fonts / "OFL.txt").read_bytes()
        )
        digest = hashlib.sha256()
        for file in sorted(stage.iterdir()):
            digest.update(file.name.encode())
            digest.update(file.read_bytes())
        stamp = digest.hexdigest()[:16]
        (stage / "bundle.json").write_text(
            json.dumps({"id": stamp, "bytes": (stage / "surface.wasm").stat().st_size})
            + "\n"
        )
        for file in sorted(stage.iterdir(), key=lambda x: x.name == "index.html"):
            shutil.copyfile(file, out / file.name)
        print(
            f"Gallery {stamp} · {(out / 'surface.wasm').stat().st_size} bytes · {out}"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "dist/wasm32-web")
    parser.add_argument("--module", type=Path, help="Stage an already-built module")
    args = parser.parse_args()
    build(args.out.resolve(), args.module)
