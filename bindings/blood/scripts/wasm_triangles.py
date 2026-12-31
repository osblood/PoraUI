"""Draw Blood's triangle plane in the browser.

Blood 0.0.28 ships `tri_vs`/`tri_fs` in `ui.wgsl` and copies the triangle plane into
`frame.tris`, but the `ui.web` host's `render.js` never binds or draws it. Native hosts do,
so a mesh such as a chart's area fill would show on the desktop and vanish on the web.
These patches add the plane to both painters in the native order: quads, triangles,
strokes, then text within each band.
"""


def swap(src, needle, replacement, count=1):
    if src.count(needle) != count:
        raise ValueError(f"Blood renderer changed. Review triangles near {needle[:70]!r}")
    return src.replace(needle, replacement)


def adapt_triangles(src):
    if "tri_vs" in src:
        raise ValueError("Upstream now draws triangles. Remove scripts/wasm_triangles.py")
    src = swap(
        src,
        "import { frostOpacity, makeFrost } from './frost.js'\n",
        "import { frostOpacity, makeFrost } from './frost.js'\nimport { TRI, paintTriangles } from './triangles.js'\n",
    )
    src = swap(
        src,
        "function hasRunBox(r) {",
        """// Triangle flags share QUAD_OVERLAY and the band bits with quads.
function readTriFlags(data, off, clipCount) {
  if (!strokeClipOk(data.getUint32(off + TRI.clip, true), clipCount)) return -1
  return data.getUint32(off + TRI.flags, true)
}

function scanTris(tris, count, clipCount) {
  return scanBanded(tris, count, STRIDE.tri, (data, off) => readTriFlags(data, off, clipCount))
}

function hasRunBox(r) {""",
    )
    src = swap(
        src,
        "const MAX_GPU_CONTEXTS =",
        """function scatterTrisByBand(data, count, clipCount, part, baseFirst, ovFirst, emit) {
  scatterByBand(data, count, STRIDE.tri, (d, off) => readTriFlags(d, off, clipCount), part, baseFirst, ovFirst, emit)
}

const MAX_GPU_CONTEXTS =""",
    )
    return _canvas(_gpu(src))


def _gpu(src):
    src = swap(
        src,
        "strokePart, strokeBaseFirst, strokeOvFirst } = prep",
        "strokePart, strokeBaseFirst, strokeOvFirst, triPart, triBaseFirst, triOvFirst } = prep",
    )
    src = swap(
        src,
        "          sMax: wantOverlay ? strokePart.ovMaxBand : strokePart.baseMaxBand,\n",
        """          sMax: wantOverlay ? strokePart.ovMaxBand : strokePart.baseMaxBand,
          tBase: wantOverlay ? triPart.baseCount : 0,
          tFirst: wantOverlay ? triOvFirst : triBaseFirst,
          tCounts: wantOverlay ? triPart.ovCounts : triPart.baseCounts,
          tTotal: wantOverlay ? triPart.overlayCount : triPart.baseCount,
          tMax: wantOverlay ? triPart.ovMaxBand : triPart.baseMaxBand,
""",
    )
    src = swap(
        src,
        "      if (bandCount(layer.sCounts, layer.sTotal, b) > 0) return true",
        """      if (bandCount(layer.sCounts, layer.sTotal, b) > 0) return true
      if (bandCount(layer.tCounts, layer.tTotal, b) > 0) return true""",
    )
    src = swap(
        src,
        "    if (!layer.qTotal && !layer.sTotal && !(text && text.plan.max[layer.plane] >= 0)) continue",
        "    if (!layer.qTotal && !layer.sTotal && !layer.tTotal && !(text && text.plan.max[layer.plane] >= 0)) continue",
    )
    src = swap(
        src,
        "ovLayer.qTotal + ovLayer.sTotal > 0",
        "ovLayer.qTotal + ovLayer.sTotal + ovLayer.tTotal > 0",
    )
    src = swap(
        src,
        "  const frost = await makeFrost(device, linearFormat)\n",
        """  const triPipeline = await device.createRenderPipelineAsync({
    layout: 'auto',
    vertex: { module, entryPoint: 'tri_vs' },
    fragment: { module, entryPoint: 'tri_fs', targets: linearTargets },
  })
  const frost = await makeFrost(device, linearFormat)
""",
    )
    src = swap(
        src,
        "\n  const prepare = (frame, width, height, scale, pxW, pxH) => {\n",
        """  let triCap = 0, triStorage = null, triStaging = new Uint8Array(0), triGroup = null
  const bindTris = () => device.createBindGroup({
    layout: triPipeline.getBindGroupLayout(0),
    entries: [
      { binding: BINDING.uniforms, resource: { buffer: uniforms } },
      { binding: BINDING.clips, resource: { buffer: clips } },
      { binding: BINDING.triangles, resource: { buffer: triStorage } },
      { binding: BINDING.targetPx, resource: { buffer: targetPx } },
    ],
  })

  const prepare = (frame, width, height, scale, pxW, pxH) => {
""",
    )
    src = swap(
        src,
        "    const validStrokes = strokePart.baseCount + strokePart.overlayCount\n",
        """    const validStrokes = strokePart.baseCount + strokePart.overlayCount
    const triCount = validCount(frame.tris, frame.triCount, STRIDE.tri)
    const triPart = scanTris(frame.tris, triCount, fbClipCount)
    const validTris = triPart.baseCount + triPart.overlayCount
""",
    )
    src = swap(
        src,
        "    if (strokeStorage && (rebindStrokes || clipsGrew)) strokeGroup = bindStrokes()\n",
        """    if (strokeStorage && (rebindStrokes || clipsGrew)) strokeGroup = bindStrokes()

    let rebindTris = false
    if (validTris > triCap) {
      triCap = Math.max(128, triCap)
      while (triCap < validTris) triCap *= 2
      triStorage?.destroy?.()
      triStorage = allocate(triCap * STRIDE.tri, GPUBufferUsage.STORAGE)
      rebindTris = true
    }
    if (triStorage && (rebindTris || clipsGrew)) triGroup = bindTris()
""",
    )
    src = swap(
        src,
        "    if (fbClipCount > 0) {\n      device.queue.writeBuffer(clips,",
        """    const { baseFirst: triBaseFirst, ovFirst: triOvFirst } = buildLayerOffsets(triPart)
    if (validTris > 0) {
      const bytes = validTris * STRIDE.tri
      if (triPart.direct) {
        device.queue.writeBuffer(triStorage, 0, frame.tris.buffer, frame.tris.byteOffset, bytes)
      } else {
        if (triStaging.byteLength < bytes) triStaging = new Uint8Array(Math.max(bytes, triCap * STRIDE.tri))
        const data = new DataView(frame.tris.buffer, frame.tris.byteOffset, triCount * STRIDE.tri)
        const srcBytes = new Uint8Array(frame.tris.buffer, frame.tris.byteOffset, triCount * STRIDE.tri)
        scatterTrisByBand(data, triCount, fbClipCount, triPart, triBaseFirst, triOvFirst, (slot, srcOff) => {
          triStaging.set(srcBytes.subarray(srcOff, srcOff + STRIDE.tri), slot * STRIDE.tri)
        })
        device.queue.writeBuffer(triStorage, 0, triStaging.buffer, 0, bytes)
      }
    }
    if (fbClipCount > 0) {
      device.queue.writeBuffer(clips,""",
    )
    src = swap(
        src,
        "    return { part, baseFirst, ovFirst, strokePart, strokeBaseFirst, strokeOvFirst }",
        "    return { part, baseFirst, ovFirst, strokePart, strokeBaseFirst, strokeOvFirst, triPart, triBaseFirst, triOvFirst }",
    )
    src = swap(
        src,
        """        pass.setPipeline(pending.kind === 'quad' ? pipeline : strokePipeline)
        pass.setBindGroup(0, pending.kind === 'quad' ? group : strokeGroup)""",
        """        pass.setPipeline(pending.kind === 'quad' ? pipeline : pending.kind === 'tri' ? triPipeline : strokePipeline)
        pass.setBindGroup(0, pending.kind === 'quad' ? group : pending.kind === 'tri' ? triGroup : strokeGroup)""",
    )
    src = swap(
        src,
        "      pass.draw(6, pending.count, 0, pending.first)\n",
        "      pass.draw(pending.kind === 'tri' ? 3 : 6, pending.count, 0, pending.first)\n",
    )
    src = swap(
        src,
        "Math.max(layer.qMax, layer.sMax, text ?",
        "Math.max(layer.qMax, layer.sMax, layer.tMax, text ?",
    )
    src = swap(
        src,
        "        if (qn > 0) queue('quad', layer.qFirst ? layer.qFirst[b] : layer.qBase, qn)\n",
        """        if (qn > 0) queue('quad', layer.qFirst ? layer.qFirst[b] : layer.qBase, qn)
        const tn = bandCount(layer.tCounts, layer.tTotal, b)
        if (tn > 0) queue('tri', layer.tFirst ? layer.tFirst[b] : layer.tBase, tn)
""",
    )
    return swap(
        src,
        "    try { strokeStorage?.destroy?.() } catch {}\n",
        "    try { strokeStorage?.destroy?.() } catch {}\n    try { triStorage?.destroy?.() } catch {}\n",
    )


def _canvas(src):
    # A quad painter records the opaque quads it laid down; the triangle painter reads them
    # to blend in linear light like the GPU does.
    src = swap(
        src,
        "function createStrokePainter(ctx, frame, data, fbClipCount) {",
        """function createTriPainter(ctx, frame, data, fbClipCount, scale, groundAt) {
  const clipTo = slot => {
    if (slot === NO_CLIP) return true
    const c = readClipSlot(frame.clips, fbClipCount, slot)
    return clip(ctx, c.rect, c.radii) !== 'empty'
  }
  return (order, start, n) => paintTriangles(ctx, data, n,
    k => order ? order[start + k] : (start + k) * STRIDE.tri, scale, { half: decodeHalf, clipTo, groundAt })
}

function createStrokePainter(ctx, frame, data, fbClipCount) {""",
    )
    src = swap(
        src,
        "    const strokePart = scanStrokes(frame.strokes, strokeCount, fbClipCount)\n    const data = count > 0",
        """    const strokePart = scanStrokes(frame.strokes, strokeCount, fbClipCount)
    const triCount = validCount(frame.tris, frame.triCount, STRIDE.tri)
    const triPart = scanTris(frame.tris, triCount, fbClipCount)
    const triData = triCount > 0 ? new DataView(frame.tris.buffer, frame.tris.byteOffset, triCount * STRIDE.tri) : null
    const data = count > 0""",
    )
    src = swap(
        src,
        "    const baseShapeCount = part.baseCount + strokePart.baseCount\n    const ovShapeCount = part.overlayCount + strokePart.overlayCount\n    const baseBandMax = Math.max(part.baseMaxBand, strokePart.baseMaxBand)\n    const ovBandMax = Math.max(part.ovMaxBand, strokePart.ovMaxBand)\n",
        """    const baseShapeCount = part.baseCount + strokePart.baseCount + triPart.baseCount
    const ovShapeCount = part.overlayCount + strokePart.overlayCount + triPart.overlayCount
    const baseBandMax = Math.max(part.baseMaxBand, strokePart.baseMaxBand, triPart.baseMaxBand)
    const ovBandMax = Math.max(part.ovMaxBand, strokePart.ovMaxBand, triPart.ovMaxBand)
    let triBuckets = null
    const ensureTriBuckets = () => {
      if (!triBuckets && triData) {
        const offsets = buildLayerOffsets(triPart)
        let order = null
        if (!triPart.direct) {
          order = new Uint32Array(triPart.baseCount + triPart.overlayCount)
          scatterTrisByBand(triData, triCount, fbClipCount, triPart, offsets.baseFirst, offsets.ovFirst, (slot, off) => { order[slot] = off })
        }
        triBuckets = { order, ...offsets }
      }
      return triBuckets
    }
""",
    )
    src = swap(
        src,
        "      if (!qTotal && !sTotal && !hasRuns) return\n",
        "      const tTotal = wantOverlay ? triPart.overlayCount : triPart.baseCount\n      if (!qTotal && !sTotal && !tTotal && !hasRuns) return\n",
    )
    src = swap(
        src,
        "      const drawStroke = sTotal ? createStrokePainter(target, frame, strokeData, fbClipCount) : null\n",
        """      const drawStroke = sTotal ? createStrokePainter(target, frame, strokeData, fbClipCount) : null
      const drawTris = tTotal ? createTriPainter(target, frame, triData, fbClipCount, scale, (x, y) => drawQuad?.ground(x, y) ?? null) : null
""",
    )
    src = swap(src, "      if (!sTotal && !hasRuns) {\n", "      if (!sTotal && !tTotal && !hasRuns) {\n")
    src = swap(src, "      if (!qTotal && !hasRuns) {\n", "      if (!qTotal && !tTotal && !hasRuns) {\n")
    src = swap(
        src,
        "      const top = Math.max(qMax, sMax, hasRuns ? runsInfo.maxBand : 0)\n",
        """      const tb = tTotal ? ensureTriBuckets() : null
      const tCounts = wantOverlay ? triPart.ovCounts : triPart.baseCounts
      const tFirst = tb ? (wantOverlay ? tb.ovFirst : tb.baseFirst) : null
      const tBase = wantOverlay ? triPart.baseCount : 0
      const tMax = tTotal ? (wantOverlay ? triPart.ovMaxBand : triPart.baseMaxBand) : 0
      const top = Math.max(qMax, sMax, tMax, hasRuns ? runsInfo.maxBand : 0)
""",
    )
    src = swap(
        src,
        "        if (qn > 0) emitQuads(qOrder, qFirst ? qFirst[b] : qBase, qn)\n",
        """        if (qn > 0) emitQuads(qOrder, qFirst ? qFirst[b] : qBase, qn)
        const tn = bandCount(tCounts, tTotal, b)
        if (tn > 0) drawTris(tb.order, tFirst ? tFirst[b] : tBase, tn)
""",
    )
    return _expose_ground(src)


def _expose_ground(src):
    start = src.index("function createQuadPainter(")
    end = src.index("\n}\n", start) + 1
    body = src[start:end]
    if not body.endswith("\n  }\n"):
        raise ValueError("Blood renderer changed. Review the quad painter's end")
    body = swap(
        body,
        "  return function drawOne(p, flags) {",
        "  const drawOne = function (p, flags) {",
    )
    return src[:start] + body + "  drawOne.ground = findGround\n  return drawOne\n" + src[end:]
