"""Reusable PoraUI WebGPU and Canvas 2D renderer adaptations for Blood's ui.web."""

from wasm_triangles import adapt_triangles


def replace(src, needle, replacement):
    if src.count(needle) != 1:
        raise ValueError(f"Blood host changed. Review adapter for {needle[:60]}")
    return src.replace(needle, replacement)


def gpu_text(src):
    # Keep Blood's shape, clipping, and linear offscreen/present passes intact.
    # Insert the text atlas and backdrop frost inside the offscreen linear target
    # before `presentPipeline` converts to sRGB-premultiplied for presentation.
    src = (
        "import { makeTextAtlas, paintLines, withFonts } from './atlas.js'\n"
        "import { frostOpacity, makeFrost } from './frost.js'\n" + src
    )
    src = replace(
        src,
        "function hasLayerDraws(layers) {",
        """const resolveRuns = frame => (typeof frame.resolveFont === 'function')
  ? withFonts(frame.runs, frame.resolveFont, frame.fontGeneration ?? 0)
  : frame.runs

function hasLayerDraws(layers, text = null) {""",
    )
    src = replace(
        src,
        "  for (const layer of layers) {\n    if (!layer.qTotal && !layer.sTotal) continue",
        "  for (const layer of layers) {\n    if (!layer.qTotal && !layer.sTotal && !(text && text.plan.max[layer.plane] >= 0)) continue",
    )
    src = replace(
        src,
        "      if (bandCount(layer.sCounts, layer.sTotal, b) > 0) return true",
        """      if (bandCount(layer.sCounts, layer.sTotal, b) > 0) return true
      if (text && text.plan.counts[layer.plane * 256 + b]) return true""",
    )
    src = replace(
        src,
        """  const encodeLayers = (command, dst, layers) => {
    if (!dst) return
    if (!hasLayerDraws(layers)) {
      const clear = command.beginRenderPass({ colorAttachments: [{
        view: dst.view, loadOp: 'clear', clearValue: [0, 0, 0, 0], storeOp: 'store',
      }] })
      clear.end()
      return
    }
    const off = ensureOffscreen(dst.width, dst.height)
    const pass = command.beginRenderPass({ colorAttachments: [{
      view: off.view, loadOp: 'clear', clearValue: [0, 0, 0, 0], storeOp: 'store',
    }] })""",
        """  const encodePass = (command, offView, layers, loadOp, text) => {
    const pass = command.beginRenderPass({ colorAttachments: [{
      view: offView, loadOp, clearValue: [0, 0, 0, 0], storeOp: 'store',
    }] })""",
    )
    src = replace(
        src,
        """    flush()
    pass.end()
    const present = command.beginRenderPass({ colorAttachments: [{
      view: dst.view, loadOp: 'clear', clearValue: [0, 0, 0, 0], storeOp: 'store',
    }] })
    present.setPipeline(presentPipeline)
    present.setBindGroup(0, off.group)
    present.draw(3)
    present.end()
  }""",
        """    flush()
    pass.end()
  }

  const encodeLayers = (command, dst, layers, text = null, frostOpts = null) => {
    if (!dst) return
    if (!hasLayerDraws(layers, text)) {
      const clear = command.beginRenderPass({ colorAttachments: [{
        view: dst.view, loadOp: 'clear', clearValue: [0, 0, 0, 0], storeOp: 'store',
      }] })
      clear.end()
      return
    }
    const off = ensureOffscreen(dst.width, dst.height)
    if (frostOpts && frostOpts.strength > 0 && layers.length === 2) {
      encodePass(command, off.view, [layers[0]], 'clear', text)
      frost.encode(command, off.view, frostOpts.w, frostOpts.h, frostOpts.strength, frostOpts.scale)
      encodePass(command, off.view, [layers[1]], 'load', text)
    } else {
      encodePass(command, off.view, layers, 'clear', text)
    }
    const present = command.beginRenderPass({ colorAttachments: [{
      view: dst.view, loadOp: 'clear', clearValue: [0, 0, 0, 0], storeOp: 'store',
    }] })
    present.setPipeline(presentPipeline)
    present.setBindGroup(0, off.group)
    present.draw(3)
    present.end()
  }""",
    )
    src = replace(src, "      bounds, radii, band,", "      bounds, radii, band, alpha,")
    src = replace(
        src,
        """export async function renderer(back, fail, overlay = null) {
  if (typeof navigator !== 'undefined' && navigator.gpu) {
    let device = null
    let destroyed = false
    try {
      const adapter = await navigator.gpu.requestAdapter()
      if (!adapter) throw Error('No WebGPU adapter')
      device = await adapter.requestDevice()
      if (!device) throw Error('No WebGPU device')
      const format = navigator.gpu.getPreferredCanvasFormat()
      const wgsl = await (await load(new URL('ui.wgsl', import.meta.url))).text()
      const passApi = await shapePass(device, wgsl, format)
      const gpu = back.getContext('webgpu')
      if (!gpu) throw Error('No WebGPU context')
      gpu.configure({ device, format, alphaMode: 'premultiplied' })
      let overlayGpu = null
      if (overlay) {
        overlayGpu = overlay.getContext('webgpu')
        if (!overlayGpu) throw Error('No WebGPU overlay context')
        overlayGpu.configure({ device, format, alphaMode: 'premultiplied' })
      }
      const acquireTarget = (ctx, canvas) => {
        const cw = canvas.width, ch = canvas.height
        if (!(Number.isFinite(cw) && cw >= 1 && Number.isFinite(ch) && ch >= 1)) return null
        const tex = ctx.getCurrentTexture()
        const tw = tex.width ?? cw, th = tex.height ?? ch
        if (!(Number.isFinite(tw) && tw >= 1 && Number.isFinite(th) && th >= 1)) return null
        return { view: tex.createView(), width: Math.floor(tw), height: Math.floor(th) }
      }
      device.lost?.then?.(() => {
        if (!destroyed) fail(Error('Graphics device lost. Reload to reconnect.'))
      })""",
        """const MAX_GPU_CONTEXTS = (typeof navigator !== 'undefined' && /AppleWebKit/.test(navigator.userAgent) && !/Chrome|Chromium|Edg/.test(navigator.userAgent)) ? 6 : 10
let sharedGpuPromise = null
let activeGpuContexts = 0
function acquireSharedGpu() {
  if (!sharedGpuPromise) {
    sharedGpuPromise = (async () => {
      const adapter = await navigator.gpu.requestAdapter()
      if (!adapter) throw Error('No WebGPU adapter')
      const device = await adapter.requestDevice()
      if (!device) throw Error('No WebGPU device')
      const format = navigator.gpu.getPreferredCanvasFormat()
      const target = format + '-srgb'
      const wgslUrl = new URL('ui.wgsl', import.meta.url)
      const passApi = await shapePass(device, await (await load(wgslUrl)).text(), format)
      const listeners = new Set()
      const notify = err => { for (const fn of [...listeners]) { try { fn(err) } catch {} } }
      device.addEventListener('uncapturederror', event => notify(Error('WebGPU: ' + event.error.message)))
      device.lost?.then?.(() => {
        sharedGpuPromise = null
        notify(Error('Graphics device lost. Reload to reconnect.'))
      })
      return { device, format, target, passApi, listeners }
    })().catch(err => { sharedGpuPromise = null; throw err })
  }
  return sharedGpuPromise
}

export async function renderer(back, fail, overlay = null) {
  if (typeof navigator !== 'undefined' && navigator.gpu && activeGpuContexts < MAX_GPU_CONTEXTS) {
    let gpu = null, overlayGpu = null, text = null, shared = null, counted = false
    let destroyed = false
    const onError = err => { if (!destroyed) fail(err) }
    try {
      shared = await acquireSharedGpu()
      if (activeGpuContexts >= MAX_GPU_CONTEXTS) throw Error('WebGPU context budget reached')
      const { device, format, target, passApi } = shared
      gpu = back.getContext('webgpu')
      if (!gpu) throw Error('No WebGPU context')
      gpu.configure({ device, format, alphaMode: 'premultiplied' })
      activeGpuContexts++
      counted = true
      text = await makeTextAtlas(device, target, paintRun)
      shared.listeners.add(onError)
      const ensureOverlayGpu = () => {
        if (!overlay) return null
        if (!overlayGpu) {
          overlayGpu = overlay.getContext('webgpu')
          if (!overlayGpu) return null
          overlayGpu.configure({ device, format, alphaMode: 'premultiplied' })
        }
        return overlayGpu
      }
      const acquireTarget = (ctx, canvas) => {
        const cw = canvas.width, ch = canvas.height
        if (!(Number.isFinite(cw) && cw >= 1 && Number.isFinite(ch) && ch >= 1)) return null
        const tex = ctx.getCurrentTexture()
        const tw = tex.width ?? cw, th = tex.height ?? ch
        if (!(Number.isFinite(tw) && tw >= 1 && Number.isFinite(th) && th >= 1)) return null
        return { view: tex.createView(), width: Math.floor(tw), height: Math.floor(th) }
      }""",
    )
    src = replace(
        src,
        "  const allocate = (size, usage) => device.createBuffer",
        "  const frost = await makeFrost(device, linearFormat)\n"
        "  const allocate = (size, usage) => device.createBuffer",
    )
    src = replace(
        src,
        "    try { uniforms.destroy?.() } catch {}",
        "    frost.destroy()\n    try { uniforms.destroy?.() } catch {}",
    )
    src = replace(
        src,
        "  return { prepare, encodeLayers, submitLayers, flushRetired, destroy }",
        "  return { prepare, encodeLayers, submitLayers, flushRetired, frost, destroy }",
    )
    src = replace(
        src,
        """      if (!layer.qTotal && !layer.sTotal) continue
      const max = Math.max(layer.qMax, layer.sMax)""",
        """      const max = Math.max(layer.qMax, layer.sMax, text ? text.plan.max[layer.plane] : -1)""",
    )
    src = replace(
        src,
        "        if (sn > 0) queue('stroke', layer.sFirst ? layer.sFirst[b] : layer.sBase, sn)",
        """        if (sn > 0) queue('stroke', layer.sFirst ? layer.sFirst[b] : layer.sBase, sn)
        const key = layer.plane * 256 + b
        if (text && text.plan.counts[key]) {
          flush()
          text.draw(pass, key)
          activeKind = null
        }""",
    )
    src = replace(
        src,
        "        const makeLayer = wantOverlay => ({",
        """        const makeLayer = wantOverlay => ({
          plane: wantOverlay ? 1 : 0,""",
    )
    a = src.index("        const baseShapes = part.baseCount")
    b = src.index("        const makeLayer = wantOverlay", a)
    src = src[:a] + src[b:]
    a = src.index("        // When a shape in a higher band")
    b = src.index("      const destroy = () =>", a)
    src = (
        src[:a]
        + """        const runs = resolveRuns(frame)
        const mixed = showShapes && showLabels && !!baseInk
        text.prepare(mixed ? runs : [], back.width, back.height, scale)
        const baseDst = acquireTarget(gpu, back)
        // Configure the overlay swapchain lazily when HTML editors, embedded surfaces,
        // display-space scrims, floating shadows, or local frost live on the overlay plane.
        const hasOv = ovLayer.qTotal + ovLayer.sTotal > 0 || text.plan.max[1] >= 0
        const wantSplit = !!overlay && hasOv && (
          frame.displayScrim || (!frame.modal && part.displayShadow) ||
          frame.controls.some(c => c.role === ROLE.textField && !c.overlay) ||
          frame.surfaces.some(s => s.visible && !s.overlay))
        const activeOvGpu = wantSplit ? ensureOverlayGpu() : overlayGpu
        const split = !!(wantSplit && activeOvGpu)
        const ovDst = (split || overlayDirty) && activeOvGpu ? acquireTarget(activeOvGpu, overlay) : null
        const fullFrost = ovLayer.qTotal ? frostOpacity(frame, w, h, decodeHalf) : 0
        const strength = !split ? fullFrost : 0
        if (overlay?.style) {
          const wantBlur = split && fullFrost > 0 ? 'blur(' + (22 * fullFrost) + 'px)' : ''
          if (overlay.style.backdropFilter !== wantBlur) {
            overlay.style.backdropFilter = wantBlur
            overlay.style.webkitBackdropFilter = wantBlur
          }
        }
        syncLocalFrost(overlay, split && !fullFrost && showShapes ? part.localFrost : null)
        if (baseDst || ovDst) {
          try {
            const command = device.createCommandEncoder()
            if (baseDst) {
              if (strength) {
                passApi.encodeLayers(command, baseDst, [baseLayer, ovLayer], text, { w, h, strength, scale })
              } else if (split) {
                passApi.encodeLayers(command, baseDst, [baseLayer], text)
              } else {
                passApi.encodeLayers(command, baseDst, [baseLayer, ovLayer], text)
              }
            }
            if (ovDst) {
              passApi.encodeLayers(command, ovDst, split ? [ovLayer] : [], text)
            }
            device.queue.submit([command.finish()])
          } finally {
            passApi.flushRetired()
          }
        }
        overlayDirty = !!(split && ovDst)
        if (!strength && frame.wakeup.kind !== 'now') passApi.frost.release()
        // The labels-only inspector still uses Blood's original Canvas painter.
        if (!mixed || inkDirty) {
          const fallbackRuns = mixed ? [] : runs
          if (baseInk) labels(baseInk, fallbackRuns, w, h, scale, split ? 'base' : 'all', true)
          if (overlayInk) labels(overlayInk, fallbackRuns, w, h, scale, 'overlay', true)
          inkDirty = !mixed
        }
        return true
      }
"""
        + src[b:]
    )
    src = replace(
        src,
        """      const destroy = () => {
        if (destroyed) return
        destroyed = true
        try { overlayGpu?.unconfigure?.() } catch {}
        try { gpu.unconfigure?.() } catch {}
        try { passApi.destroy?.() } catch {}
        try { device?.destroy?.() } catch {}
        device = null
      }
      return ['WebGPU', draw, destroy]
    } catch (err) {
      destroyed = true
      try { device?.destroy?.() } catch {}
      console.warn('Using Canvas 2D:', err.message)
    }""",
        """      const destroy = () => {
        if (destroyed) return
        if (overlay?.style) { overlay.style.backdropFilter = ''; overlay.style.webkitBackdropFilter = '' }
        syncLocalFrost(overlay, null)
        destroyed = true
        shared?.listeners?.delete?.(onError)
        try { overlayGpu?.unconfigure?.() } catch {}
        try { gpu?.unconfigure?.() } catch {}
        try { text?.destroy?.() } catch {}
        if (counted) { counted = false; activeGpuContexts = Math.max(0, activeGpuContexts - 1) }
      }
      return ['WebGPU', draw, destroy]
    } catch (err) {
      destroyed = true
      if (overlay?.style) { overlay.style.backdropFilter = ''; overlay.style.webkitBackdropFilter = '' }
      syncLocalFrost(overlay, null)
      shared?.listeners?.delete?.(onError)
      try { overlayGpu?.unconfigure?.() } catch {}
      try { gpu?.unconfigure?.() } catch {}
      try { text?.destroy?.() } catch {}
      if (counted) { counted = false; activeGpuContexts = Math.max(0, activeGpuContexts - 1) }
      console.warn('Using Canvas 2D:', err.message)
    }""",
    )
    return src


def _adapt_frost_punch(src):
    # Punch out detached interior drop-shadow alpha behind translucent rounded frosted
    # panels on split WebGPU and Canvas 2D overlay planes so interior shadow never bleeds
    # through the translucent tint (matching CSS box-shadow).
    src = replace(
        src,
        "import { frostOpacity, makeFrost } from './frost.js'\n",
        "import { frostOpacity, makeFrost, syncLocalFrost } from './frost.js'\n",
    )
    src = "import { QUAD_FROST } from './abi.js'\n" + src
    src = replace(
        src,
        """  const pipeline = await device.createRenderPipelineAsync({
    layout: 'auto',
    vertex: { module, entryPoint: 'quad_vs' },
    fragment: { module, entryPoint: 'quad_fs', targets: linearTargets },
  })""",
        """  const pipeline = await device.createRenderPipelineAsync({
    layout: 'auto',
    vertex: { module, entryPoint: 'quad_vs' },
    fragment: { module, entryPoint: 'quad_fs', targets: linearTargets },
  })
  const punch = { operation: 'add', srcFactor: 'zero', dstFactor: 'one-minus-src-alpha' }
  const frostPunchPipeline = await device.createRenderPipelineAsync({
    layout: 'auto',
    vertex: { module, entryPoint: 'quad_vs' },
    fragment: { module, entryPoint: 'vibrancy_fs', targets: [{ format: linearFormat, blend: { color: punch, alpha: punch } }] },
  })""",
    )
    src = replace(
        src,
        "  let group = bind()",
        """  let group = bind()
  const bindPunch = () => device.createBindGroup({
    layout: frostPunchPipeline.getBindGroupLayout(0),
    entries: [
      { binding: BINDING.uniforms, resource: { buffer: uniforms } },
      { binding: BINDING.quads, resource: { buffer: storage } },
      { binding: BINDING.clips, resource: { buffer: clips } },
      { binding: BINDING.targetPx, resource: { buffer: targetPx } },
    ],
  })
  let punchGroup = bindPunch()""",
    )
    src = replace(
        src,
        "    if (rebind) group = bind()",
        "    if (rebind) { group = bind(); punchGroup = bindPunch() }",
    )
    src = replace(
        src,
        """    if (validQuads > 0) {
      if (part.direct) {
        device.queue.writeBuffer(storage, 0, frame.quads.buffer, frame.quads.byteOffset, validQuads * STRIDE.quad)
      } else {
        const totalBytes = validQuads * STRIDE.quad
        if (staging.byteLength < totalBytes) {
          let cap = Math.max(128 * STRIDE.quad, staging.byteLength)
          while (cap < totalBytes) cap *= 2
          staging = new Uint8Array(cap)
        }
        const data = new DataView(frame.quads.buffer, frame.quads.byteOffset, quadCount * STRIDE.quad)
        const srcBytes = new Uint8Array(frame.quads.buffer, frame.quads.byteOffset, quadCount * STRIDE.quad)
        scatterQuadsByBand(data, quadCount, fbClipCount, field, pointerFocus, part, baseFirst, ovFirst, (slot, srcOff) => {
          staging.set(srcBytes.subarray(srcOff, srcOff + STRIDE.quad), slot * STRIDE.quad)
        })
        device.queue.writeBuffer(storage, 0, staging.buffer, 0, totalBytes)
      }
    }""",
        """    let frostPunchSlots = null
    const wantFrostPunch = !!(part.localFrost?.length)
    const isLocalFrostPunch = (d, off) => {
      const flags = d.getUint32(off + QUAD.flags, true)
      if (!(flags & QUAD_OVERLAY) || !(flags & QUAD_FROST)) return false
      if (d.getUint32(off + QUAD.kind, true) !== QUAD_KIND.rect) return false
      const r = decodeHalf(d.getUint16(off + QUAD.radii, true))
      const frostA = decodeHalf(d.getUint16(off + QUAD.border + 6, true))
      const fillA = decodeHalf(d.getUint16(off + QUAD.fill + 6, true))
      return r > 0 && frostA > 0 && fillA > 0 && fillA < 0.999
    }
    if (validQuads > 0) {
      if (part.direct) {
        device.queue.writeBuffer(storage, 0, frame.quads.buffer, frame.quads.byteOffset, validQuads * STRIDE.quad)
        if (wantFrostPunch) {
          const data = new DataView(frame.quads.buffer, frame.quads.byteOffset, validQuads * STRIDE.quad)
          for (let slot = part.baseCount; slot < validQuads; slot++) {
            if (isLocalFrostPunch(data, slot * STRIDE.quad)) (frostPunchSlots ??= []).push(slot)
          }
        }
      } else {
        const totalBytes = validQuads * STRIDE.quad
        if (staging.byteLength < totalBytes) {
          let cap = Math.max(128 * STRIDE.quad, staging.byteLength)
          while (cap < totalBytes) cap *= 2
          staging = new Uint8Array(cap)
        }
        const data = new DataView(frame.quads.buffer, frame.quads.byteOffset, quadCount * STRIDE.quad)
        const srcBytes = new Uint8Array(frame.quads.buffer, frame.quads.byteOffset, quadCount * STRIDE.quad)
        scatterQuadsByBand(data, quadCount, fbClipCount, field, pointerFocus, part, baseFirst, ovFirst, (slot, srcOff) => {
          staging.set(srcBytes.subarray(srcOff, srcOff + STRIDE.quad), slot * STRIDE.quad)
          if (wantFrostPunch && isLocalFrostPunch(data, srcOff)) (frostPunchSlots ??= []).push(slot)
        })
        if (frostPunchSlots && frostPunchSlots.length > 1) frostPunchSlots.sort((a, b) => a - b)
        device.queue.writeBuffer(storage, 0, staging.buffer, 0, totalBytes)
      }
    }""",
    )
    src = replace(
        src,
        "    return { part, baseFirst, ovFirst, strokePart, strokeBaseFirst, strokeOvFirst, triPart, triBaseFirst, triOvFirst }",
        "    return { part, baseFirst, ovFirst, frostPunchSlots, strokePart, strokeBaseFirst, strokeOvFirst, triPart, triBaseFirst, triOvFirst }",
    )
    src = replace(
        src,
        "        const { part, baseFirst, ovFirst, strokePart, strokeBaseFirst, strokeOvFirst, triPart, triBaseFirst, triOvFirst } = prep",
        "        const { part, baseFirst, ovFirst, frostPunchSlots, strokePart, strokeBaseFirst, strokeOvFirst, triPart, triBaseFirst, triOvFirst } = prep",
    )
    src = replace(
        src,
        """        pass.setPipeline(pending.kind === 'quad' ? pipeline : pending.kind === 'tri' ? triPipeline : strokePipeline)
        pass.setBindGroup(0, pending.kind === 'quad' ? group : pending.kind === 'tri' ? triGroup : strokeGroup)""",
        """        pass.setPipeline(pending.kind === 'quad' ? pipeline : pending.kind === 'punch' ? frostPunchPipeline : pending.kind === 'tri' ? triPipeline : strokePipeline)
        pass.setBindGroup(0, pending.kind === 'quad' ? group : pending.kind === 'punch' ? punchGroup : pending.kind === 'tri' ? triGroup : strokeGroup)""",
    )
    src = replace(
        src,
        """        const qn = bandCount(layer.qCounts, layer.qTotal, b)
        if (qn > 0) queue('quad', layer.qFirst ? layer.qFirst[b] : layer.qBase, qn)""",
        """        const qn = bandCount(layer.qCounts, layer.qTotal, b)
        if (qn > 0) {
          const qStart = layer.qFirst ? layer.qFirst[b] : layer.qBase
          const qPunch = layer.qPunch
          if (qPunch && qPunch.length) {
            let cur = qStart
            const qEnd = qStart + qn
            for (let i = 0; i < qPunch.length; i++) {
              const slot = qPunch[i]
              if (slot < qStart) continue
              if (slot >= qEnd) break
              if (slot > cur) queue('quad', cur, slot - cur)
              queue('punch', slot, 1)
              queue('quad', slot, 1)
              cur = slot + 1
            }
            if (cur < qEnd) queue('quad', cur, qEnd - cur)
          } else {
            queue('quad', qStart, qn)
          }
        }""",
    )
    src = replace(
        src,
        "        syncLocalFrost(overlay, split && !fullFrost && showShapes ? part.localFrost : null)",
        """        ovLayer.qPunch = split && !fullFrost && showShapes ? frostPunchSlots : null
        syncLocalFrost(overlay, split && !fullFrost && showShapes ? part.localFrost : null)""",
    )
    src = replace(
        src,
        "function createQuadPainter(ctx, frame, data, fbClipCount, field, pointerFocus, scale) {",
        "function createQuadPainter(ctx, frame, data, fbClipCount, field, pointerFocus, scale, splitFrost = false) {",
    )
    src = replace(
        src,
        "const drawOne = createQuadPainter(ctx, frame, data, fbClipCount, field, pointerFocus, scale)",
        "const drawOne = createQuadPainter(ctx, frame, data, fbClipCount, field, pointerFocus, scale, !!frame.splitFrost)",
    )
    src = replace(
        src,
        "const drawQuad = qTotal ? createQuadPainter(target, frame, data, fbClipCount, field, pointerFocus, scale) : null",
        "const drawQuad = qTotal ? createQuadPainter(target, frame, data, fbClipCount, field, pointerFocus, scale, !!(ovCtx && wantOverlay && !strength && part.localFrost?.length)) : null",
    )
    return replace(
        src,
        """      } else if (!hasShadow) {
        ctx.fill()
      }""",
        """      } else if (!hasShadow) {
        if (splitFrost && (flags & QUAD_OVERLAY) && (flags & QUAD_FROST) && kind === QUAD_KIND.rect &&
            radii[0] > 0 && finiteNonNeg(half(p + QUAD.border + 6)) > 0) {
          const frostFillA = finiteNonNeg(half(p + QUAD.fill + 6))
          if (frostFillA > 0 && frostFillA < 0.999) {
            ctx.save()
            try {
              ctx.globalCompositeOperation = 'destination-out'
              ctx.fillStyle = '#000'
              ctx.fill()
            } finally {
              ctx.restore()
            }
          }
        }
        ctx.fill()
      }""",
    )


def adapt_render(src, *, default_font="BloodInter,system-ui,sans-serif"):
    if src.count("{s}px system-ui,sans-serif") != 5:
        raise ValueError("Check upstream sans-serif face bindings")
    if default_font and default_font != "system-ui,sans-serif":
        src = src.replace("{s}px system-ui,sans-serif", f"{{s}}px {default_font}")
    src = gpu_text(src)
    src = replace(
        src,
        "  return scanBanded(quads, count, STRIDE.quad, (data, off) => readQuadFlags(data, off, clipCount, field, pointerFocus))",
        """  let displayShadow = false, localFrost = null
  const part = scanBanded(quads, count, STRIDE.quad, (data, off) => {
    const flags = readQuadFlags(data, off, clipCount, field, pointerFocus)
    if (flags >= 0 && (flags & QUAD_OVERLAY) && (flags & QUAD_FROST) &&
        data.getUint32(off + QUAD.kind, true) === QUAD_KIND.rect) {
      const r = decodeHalf(data.getUint16(off + QUAD.radii, true))
      const a = decodeHalf(data.getUint16(off + QUAD.border + 6, true))
      if (r > 0 && a > 0) {
        const point = delta => data.getFloat32(off + QUAD.rect + delta, true)
        ;(localFrost ??= []).push({ x: point(0), y: point(4), w: point(8), h: point(12), r, a })
      }
    }
    if (!displayShadow && flags >= 0 && (flags & QUAD_OVERLAY) &&
        data.getUint32(off + QUAD.kind, true) === QUAD_KIND.rect &&
        decodeHalf(data.getUint16(off + QUAD.shadow, true)) > 0 &&
        decodeHalf(data.getUint16(off + QUAD.shadow + 6, true)) > 0) displayShadow = true
    return flags
  })
  part.displayShadow = displayShadow || !!localFrost
  part.localFrost = localFrost
  return part""",
    )
    src = replace(
        src,
        "  const color = p => decodePremulColor(data, p)",
        """  const color = p => decodePremulColor(data, p)
  const grounds = []
  const linToSrgbUnit = c => !(c > 0) ? 0 : c >= 1 ? 1 : c < 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055
  const minAlphaFor = (bg, res) => res < bg && bg > 0 ? (bg - res) / bg : res > bg && bg < 1 ? (res - bg) / (1 - bg) : 0
  const findGround = (cx, cy) => {
    for (let i = grounds.length - 1; i >= 0; i--) {
      const g = grounds[i]
      if (cx >= g[0] && cx <= g[2] && cy >= g[1] && cy <= g[3]) return g
    }
    return null
  }
  const solveLinearOver = (off, bg) => {
    const rawA = half(off + 6)
    if (!(rawA > 0) || !Number.isFinite(rawA)) return 'transparent'
    if (rawA >= 0.999 || !bg) return color(off)
    const a = Math.min(1, rawA), inv = 1 - a
    const dr = linToSrgbUnit(half(off) + bg[4] * inv)
    const dg = linToSrgbUnit(half(off + 2) + bg[5] * inv)
    const db = linToSrgbUnit(half(off + 4) + bg[6] * inv)
    const br = linToSrgbUnit(bg[4]), bgc = linToSrgbUnit(bg[5]), bb = linToSrgbUnit(bg[6])
    const sa = Math.min(1, Math.max(a, minAlphaFor(br, dr), minAlphaFor(bgc, dg), minAlphaFor(bb, db)))
    if (!(sa > 0)) return 'transparent'
    const ch = (base, dest) => Math.min(255, Math.max(0, Math.round(255 * (base + (dest - base) / sa))))
    return `rgba(${ch(br, dr)},${ch(bgc, dg)},${ch(bb, db)},${sa})`
  }""",
    )
    src = replace(
        src,
        "      if (flags & QUAD_CLIP_INDEX) {\n        const c = readClipSlot(frame.clips, fbClipCount, flags >>> 16)\n        clip(ctx, c.rect, c.radii)\n      } else {\n        clip(ctx, [\n          data.getFloat32(p + QUAD.clip, true),\n          data.getFloat32(p + QUAD.clip + 4, true),\n          data.getFloat32(p + QUAD.clip + 8, true),\n          data.getFloat32(p + QUAD.clip + 12, true),\n        ])\n      }",
        """      let clipRect
      if (flags & QUAD_CLIP_INDEX) {
        const c = readClipSlot(frame.clips, fbClipCount, flags >>> 16)
        clipRect = c.rect
        clip(ctx, clipRect, c.radii)
      } else {
        clipRect = [
          data.getFloat32(p + QUAD.clip, true),
          data.getFloat32(p + QUAD.clip + 4, true),
          data.getFloat32(p + QUAD.clip + 8, true),
          data.getFloat32(p + QUAD.clip + 12, true),
        ]
        clip(ctx, clipRect)
      }
      const ground = findGround(x + w * 0.5, y + h * 0.5)""",
    )
    src = replace(
        src,
        "        ctx.fillStyle = color(p + QUAD.fill)",
        """        // Canvas 2D composites translucent fills in display sRGB while Blood emits
        // premultiplied linear RGBA. Solve the equivalent sRGB src-over paint
        // against the opaque linear ground directly behind this quad.
        const fill = p + QUAD.fill
        const fillA = half(fill + 6)
        if ((flags & QUAD_OVERLAY) && kind === QUAD_KIND.rect && x === 0 && y === 0 &&
            Math.abs(w * scale - ctx.canvas.width) <= 2 && Math.abs(h * scale - ctx.canvas.height) <= 2 &&
            half(fill) === 0 && half(fill + 2) === 0 && half(fill + 4) === 0) {
          // Consumers opting into Panel.display_scrim mark the web frame
          // before dispatch. Preserve legacy compensation for other frames.
          ctx.fillStyle = frame.displayScrim ? color(fill)
            : 'rgba(0,0,0,' + (1 - linToSrgbByte(1 - fillA)/255) + ')'
        } else if (kind === QUAD_KIND.rect && fillA > 0 && fillA < 0.999 && ground) {
          ctx.fillStyle = solveLinearOver(fill, ground)
        } else ctx.fillStyle = color(fill)
        if (kind === QUAD_KIND.rect && fillA >= 0.999 && Number.isFinite(fillA)) {
          let gx0 = x, gy0 = y, gx1 = x + w, gy1 = y + h
          if (clipRect[0] || clipRect[1] || clipRect[2] || clipRect[3]) {
            gx0 = Math.max(gx0, clipRect[0]); gy0 = Math.max(gy0, clipRect[1])
            gx1 = Math.min(gx1, clipRect[0] + clipRect[2]); gy1 = Math.min(gy1, clipRect[1] + clipRect[3])
          }
          if (gx1 > gx0 && gy1 > gy0) grounds.push([gx0, gy0, gx1, gy1, half(fill), half(fill + 2), half(fill + 4)])
        }""",
    )
    src = replace(
        src,
        "          strokeStyle = color(p + QUAD.secondInk)",
        "          strokeStyle = (fillA <= 0.001 && ground) ? solveLinearOver(p + QUAD.secondInk, ground) : color(p + QUAD.secondInk)",
    )
    src = replace(
        src,
        "  let overlayDirty = false\n  let baseDirty = false\n  const draw = (frame, w, h, scale, targets = null) => {",
        """  const draw = make2dDraw(ctx, ovCtx)
  return ['Canvas 2D', draw, () => {
    if (ovCtx?.canvas?.style) {
      ovCtx.canvas.style.backdropFilter = ''
      ovCtx.canvas.style.webkitBackdropFilter = ''
    }
    syncLocalFrost(ovCtx?.canvas, null)
  }]
}

function make2dDraw(ctx, ovCtx = null) {
  let overlayDirty = false
  let baseDirty = false, previousFrost = 0
  const draw = (frame, w, h, scale, targets = null) => {
    const runs = resolveRuns(frame)
    const strength = ovCtx ? frostOpacity(frame, w, h, decodeHalf) : 0
    if (strength !== previousFrost) {
      const style = strength ? 'blur(' + (22 * strength) + 'px)' : ''
      ovCtx.canvas.style.backdropFilter = style
      ovCtx.canvas.style.webkitBackdropFilter = style
      previousFrost = strength
    }""",
    )
    src = replace(
        src,
        """    if (ovCtx) {
      const baseRuns = baseInk ? scanRuns(frame.runs, false) : null
      const ovRuns = overlayInk ? scanRuns(frame.runs, true) : null
      const baseInterleave = needsInterleave(baseShapeCount, baseBandMax, baseRuns)
      const ovInterleave = needsInterleave(ovShapeCount, ovBandMax, ovRuns)
      if (showShapes && showLabels && baseInterleave) {
        if (baseDirty) {
          ctx.setTransform(scale, 0, 0, scale, 0, 0)
          ctx.clearRect(0, 0, w, h)
          baseDirty = false
        }
        baseInk.setTransform(scale, 0, 0, scale, 0, 0)
        baseInk.clearRect(0, 0, w, h)
        const baseRunBuckets = bucketRunsByBand(frame.runs, false, baseRuns)
        composite2dLayer(baseInk, false, baseRuns, baseRunBuckets)
      } else {
        drawShapes2dLayer(ctx, 'base', true)
        baseDirty = baseShapeCount > 0
        if (baseInk) labels(baseInk, frame.runs, w, h, scale, 'base', true)
      }
      if (showShapes && showLabels && ovInterleave) {
        if (overlayDirty) {
          ovCtx.setTransform(scale, 0, 0, scale, 0, 0)
          ovCtx.clearRect(0, 0, w, h)
          overlayDirty = false
        }
        overlayInk.setTransform(scale, 0, 0, scale, 0, 0)
        overlayInk.clearRect(0, 0, w, h)
        const ovRunBuckets = bucketRunsByBand(frame.runs, true, ovRuns)
        composite2dLayer(overlayInk, true, ovRuns, ovRunBuckets)
      } else {
        const hasOv = ovShapeCount > 0
        if (hasOv || overlayDirty) {
          drawShapes2dLayer(ovCtx, 'overlay', true)
          overlayDirty = hasOv
        }
        if (overlayInk) labels(overlayInk, frame.runs, w, h, scale, 'overlay', true)
      }
      return baseInterleave || ovInterleave
    }
    const baseRuns = baseInk ? scanRuns(frame.runs, false) : null
    const ovRuns = baseInk ? scanRuns(frame.runs, true) : null
    const baseInterleave = needsInterleave(baseShapeCount, baseBandMax, baseRuns)
    const ovInterleave = needsInterleave(ovShapeCount, ovBandMax, ovRuns)
    const crossLayer = crossesLayer(baseRuns, ovShapeCount)
    if (!baseInk) {
      drawShapes2dLayer(ctx, 'all', true)
      baseDirty = (baseShapeCount + ovShapeCount) > 0
      return false
    }
    if (showShapes && showLabels && (baseInterleave || ovInterleave || crossLayer)) {
      if (baseDirty) {
        ctx.setTransform(scale, 0, 0, scale, 0, 0)
        ctx.clearRect(0, 0, w, h)
        baseDirty = false
      }
      baseInk.setTransform(scale, 0, 0, scale, 0, 0)
      baseInk.clearRect(0, 0, w, h)
      const baseRunBuckets = bucketRunsByBand(frame.runs, false, baseRuns)
      const ovRunBuckets = bucketRunsByBand(frame.runs, true, ovRuns)
      composite2dLayer(baseInk, false, baseRuns, baseRunBuckets)
      composite2dLayer(baseInk, true, ovRuns, ovRunBuckets)
    } else {
      drawShapes2dLayer(ctx, 'all', true)
      baseDirty = (baseShapeCount + ovShapeCount) > 0
      labels(baseInk, frame.runs, w, h, scale, 'all', true)
    }
    return baseInterleave || ovInterleave || crossLayer
  }
  return ['Canvas 2D', draw, () => {}]
}""",
        """    if (ovCtx) {
      syncLocalFrost(ovCtx.canvas, !strength && showShapes ? part.localFrost : null)
      const baseRuns = baseInk ? scanRuns(runs, false) : null
      const ovRuns = overlayInk ? scanRuns(runs, true) : null
      const baseInterleave = needsInterleave(baseShapeCount, baseBandMax, baseRuns)
      const ovInterleave = needsInterleave(ovShapeCount, ovBandMax, ovRuns)
      if (showShapes && showLabels && baseInterleave) {
        if (baseDirty) {
          ctx.setTransform(scale, 0, 0, scale, 0, 0)
          ctx.clearRect(0, 0, w, h)
          baseDirty = false
        }
        baseInk.setTransform(scale, 0, 0, scale, 0, 0)
        baseInk.clearRect(0, 0, w, h)
        const baseRunBuckets = bucketRunsByBand(runs, false, baseRuns)
        composite2dLayer(baseInk, false, baseRuns, baseRunBuckets)
      } else {
        drawShapes2dLayer(ctx, 'base', true)
        baseDirty = baseShapeCount > 0
        if (baseInk) labels(baseInk, runs, w, h, scale, 'base', true)
      }
      if (showShapes && showLabels && ovInterleave) {
        if (overlayDirty) {
          ovCtx.setTransform(scale, 0, 0, scale, 0, 0)
          ovCtx.clearRect(0, 0, w, h)
          overlayDirty = false
        }
        overlayInk.setTransform(scale, 0, 0, scale, 0, 0)
        overlayInk.clearRect(0, 0, w, h)
        const ovRunBuckets = bucketRunsByBand(runs, true, ovRuns)
        composite2dLayer(overlayInk, true, ovRuns, ovRunBuckets)
      } else {
        const hasOv = ovShapeCount > 0
        if (hasOv || overlayDirty) {
          drawShapes2dLayer(ovCtx, 'overlay', true)
          overlayDirty = hasOv
        }
        if (overlayInk) labels(overlayInk, runs, w, h, scale, 'overlay', true)
      }
      return baseInterleave || ovInterleave
    }
    const baseRuns = baseInk ? scanRuns(runs, false) : null
    const ovRuns = baseInk ? scanRuns(runs, true) : null
    const baseInterleave = needsInterleave(baseShapeCount, baseBandMax, baseRuns)
    const ovInterleave = needsInterleave(ovShapeCount, ovBandMax, ovRuns)
    const crossLayer = crossesLayer(baseRuns, ovShapeCount)
    if (!baseInk) {
      drawShapes2dLayer(ctx, 'all', true)
      baseDirty = (baseShapeCount + ovShapeCount) > 0
      return false
    }
    if (showShapes && showLabels && (baseInterleave || ovInterleave || crossLayer)) {
      if (baseDirty) {
        ctx.setTransform(scale, 0, 0, scale, 0, 0)
        ctx.clearRect(0, 0, w, h)
        baseDirty = false
      }
      baseInk.setTransform(scale, 0, 0, scale, 0, 0)
      baseInk.clearRect(0, 0, w, h)
      const baseRunBuckets = bucketRunsByBand(runs, false, baseRuns)
      const ovRunBuckets = bucketRunsByBand(runs, true, ovRuns)
      composite2dLayer(baseInk, false, baseRuns, baseRunBuckets)
      composite2dLayer(baseInk, true, ovRuns, ovRunBuckets)
    } else {
      drawShapes2dLayer(ctx, 'all', true)
      baseDirty = (baseShapeCount + ovShapeCount) > 0
      labels(baseInk, runs, w, h, scale, 'all', true)
    }
    return baseInterleave || ovInterleave || crossLayer
  }
  return draw
}

export function create2d(canvas) {
  const ctx = canvas.getContext('2d')
  const inkCanvas = document.createElement('canvas')
  if (typeof document !== 'undefined' && document.body) {
    inkCanvas.style.display = 'none'
    inkCanvas.setAttribute('aria-hidden', 'true')
    document.body.appendChild(inkCanvas)
  }
  const inkCtx = inkCanvas.getContext('2d')
  const draw = make2dDraw(ctx, null)
  const paint = (frame, w, h, scale) => {
    const bw = Math.max(1, Math.round(w * scale)), bh = Math.max(1, Math.round(h * scale))
    if (canvas.width !== bw || canvas.height !== bh) { canvas.width = bw; canvas.height = bh }
    if (inkCanvas.width !== bw || inkCanvas.height !== bh) { inkCanvas.width = bw; inkCanvas.height = bh }
    draw(frame, w, h, scale, { baseInk: inkCtx, showShapes: true, showLabels: true })
    ctx.setTransform(1, 0, 0, 1, 0, 0)
    ctx.drawImage(inkCanvas, 0, 0)
  }
  paint.destroy = () => { inkCanvas.width = inkCanvas.height = 0; inkCanvas.remove?.() }
  return paint
}""",
    )
    src = replace(
        src,
        "      let overlayDirty = false\n      const draw =",
        "      let overlayDirty = false, inkDirty = false\n      const draw =",
    )
    # The zero-import ui.web host estimates one average advance per scalar. Fit
    # actual system glyphs in the measured run to avoid clipping wide capitals.
    # Retain the host's line break and clip rectangles including rounded corners.
    a = src.index("    // Intersect with the shifted screen-space run box")
    b = src.index("    if (", a)
    src = (
        src[:a]
        + "    // Respect the original clip and fit system glyphs to the declared advance.\n"
        + src[b:]
    )
    if "letterSpacing" not in src:
        src = replace(
            src,
            "  ink.save()\n  try {\n    reset2dPaintState(ink)\n",
            "  ink.save()\n  try {\n    reset2dPaintState(ink)\n    if (Number.isFinite(r.letterSpacing)) ink.letterSpacing = r.letterSpacing + 'px'\n",
        )
        src = replace(
            src,
            "    const band = banded ? (data.getUint32(p + RUN.clip + 4, true) & 0xff) : 0",
            """    const styleBits = banded ? data.getUint32(p + RUN.clip + 4, true) : 0
    const band = styleBits & 0xff
    const tracking = (styleBits >>> 8) & 511
    const em = (tracking <= 256 ? tracking : 256 + 3 * (tracking - 256)) / 4096""",
        )
        src = replace(
            src,
            "      size: (sizeMilli / 64) * runScale,",
            """      size: (sizeMilli / 64) * runScale,
      tabularDigits: !!(styleBits & 0x20000),
      letterSpacing: em * (sizeMilli / 64) * runScale * (styleBits & 0x40000 ? -1 : 1),""",
        )
    src = replace(
        src,
        "      align: rawAlign & 3,",
        "      align: rawAlign & 3,\n      trimCap: (rawAlign & 4) !== 0,\n      pol: (rawAlign & 16) ? 1 : ((rawAlign & 32) ? 2 : 0),",
    )
    src = replace(
        src,
        """    ink.textAlign = ['left', 'center', 'right'][align] ?? 'left'
    ink.fillStyle = fill
    const tx = x + (align & 3) * w / 2
    const cy = Math.round((y + h / 2) * scale) / scale
    if (scaleY !== 1) {
      ink.translate(0, cy)
      ink.scale(1, scaleY)
      ink.fillText(text, tx, 0)
    } else {
      ink.fillText(text, tx, cy)
    }""",
        """    ink.textBaseline = 'alphabetic'
    ink.textAlign = ['left', 'center', 'right'][align] ?? 'left'
    ink.fillStyle = fill
    const tx = x + (align & 3) * w / 2
    const mFont = ink.measureText('Hg')
    const asc = Number.isFinite(mFont.fontBoundingBoxAscent) && mFont.fontBoundingBoxAscent > 0
      ? mFont.fontBoundingBoxAscent : size
    const desc = Number.isFinite(mFont.fontBoundingBoxDescent) && mFont.fontBoundingBoxDescent >= 0
      ? mFont.fontBoundingBoxDescent : size * 0.2
    const rawBy = r.trimCap ? y + h / 2 + Math.floor((asc - desc) / 2) : y + (h + asc - desc) / 2
    const by = Math.round(rawBy * scale) / scale
    if (scaleY !== 1) {
      ink.translate(0, by)
      ink.scale(1, scaleY)
      paintLines(ink, r, tx, 0, scale)
    } else {
      paintLines(ink, r, tx, by, scale)
    }""",
    )
    if src.count("ink.textBaseline = 'middle'") != 2:
        raise ValueError("Expected two ink.textBaseline = 'middle' sites in render.js")
    src = src.replace("ink.textBaseline = 'middle'", "ink.textBaseline = 'alphabetic'")
    src = replace(
        src,
        "ink.font = (FACES[face] ?? FACES[0]).replace('{s}', String(size))",
        "ink.font = r.cssFont || (FACES[face] ?? FACES[0]).replace('{s}', String(size))",
    )
    src = adapt_triangles(src)
    return _adapt_frost_punch(src)
