// The WebGPU canvas is a presentation target. Reading it back into a 2D
// canvas after each band can keep returning the first band in WebKit. Pack
// the system-font runs into one transparent source and draw them in the same
// pass as the shapes. No GPU readback, per-band texture or per-glyph submit.
const BANDS = 256
const LANES = 7

// ui.web emits the whole paragraph in one run, even when Blood has reserved
// multiple lines. Use the actual face for break positions. A single-line
// control remains inside its original layout and clip.
const words = new Intl.Segmenter(undefined, { granularity: 'word' })
const clusters = new Intl.Segmenter(undefined, { granularity: 'grapheme' })

export function paintLines(ink, run, x, center, scale) {
  const { text, w, h, size } = run
  const pitch = Number.isFinite(run.lineHeight) && run.lineHeight > 0
    ? run.lineHeight : size * (16 / 13)
  const limit = run.trimCap ? 1 : Math.max(1, Math.floor((h + 0.001) / pitch))
  const fits = s => ink.measureText(s).width <= w
  if (!text.includes('\n')) {
    const advance = ink.measureText(text).width
    if (advance <= w) {
      ink.fillText(text, x, center)
      return
    }
    // Preserve short single-line labels when browser font shaping (e.g. WebKit CoreText)
    // slightly overhangs Blood's static Inter advance table.
    if (limit === 1 && text.length < 64 && advance - w <= Math.min(w * 0.18, 7)) {
      ink.fillText(text, x, center, w)
      return
    }
  }
  const lines = []
  let current = '', overflow = false
  function flush() {
    lines.push(current.trimEnd())
    current = ''
    return lines.length < limit
  }
  outer: for (const { segment } of words.segment(text)) {
    if (/^[\r\n]+$/.test(segment)) {
      if (!flush()) { overflow = true; break }
      continue
    }
    if (fits(current + segment)) { current += segment; continue }
    if (current && !flush()) { overflow = true; break }
    if (!segment.trim()) continue
    if (fits(segment)) { current = segment; continue }
    for (const part of clusters.segment(segment)) {
      if (current && !fits(current + part.segment) && !flush()) {
        overflow = true
        break outer
      }
      current += part.segment
    }
  }
  if (lines.length < limit) flush()
  const first = center - (lines.length - 1) * pitch / 2
  for (let i = 0; i < lines.length; i++) {
    let line = lines[i]
    if ((overflow && i + 1 === lines.length) || !fits(line)) {
      const parts = clusters.segment(line)
      while (line && !fits(line + '…')) {
        line = line.slice(0, parts.containing(line.length - 1).index)
      }
      line = fits('…') ? line + '…' : ''
    }
    ink.fillText(line, x, Math.round((first + i * pitch) * scale) / scale)
  }
}

function sameFour(a, b) {
  return a === b || (!!a && !!b &&
    a[0] === b[0] && a[1] === b[1] && a[2] === b[2] && a[3] === b[3])
}

// readRuns returns a new record and owned clip arrays for each text run.
// Compare all fields that affect paint or order, including color on theme swaps.
function unchanged(a, b) {
  if (!a || a.length !== b.length) return false
  for (let i = 0; i < a.length; i++) {
    const p = a[i], q = b[i]
    if (p.letterSpacing !== q.letterSpacing || p.tabularDigits !== q.tabularDigits) return false
    if (p.text !== q.text || p.ink !== q.ink || p.alpha !== q.alpha || p.face !== q.face ||
        p.cssFont !== q.cssFont || p.fontGeneration !== q.fontGeneration ||
        p.size !== q.size || p.scaleY !== q.scaleY || p.align !== q.align || p.pol !== q.pol ||
        p.trimCap !== q.trimCap ||
        p.x !== q.x || p.y !== q.y || p.w !== q.w || p.h !== q.h ||
        p.overlay !== q.overlay || p.lineHeight !== q.lineHeight || p.band !== q.band ||
        !sameFour(p.bounds, q.bounds) || !sameFour(p.radii, q.radii)) return false
  }
  return true
}

function band(run) {
  return (run.overlay ? BANDS : 0) + (run.band & 255)
}

// Rectangles have integer edges in backing pixels. The atlas translation is
// an integer offset so fractional glyph origins and rounded clips survive.
export class TextLayout {
  counts = new Uint32Array(2 * BANDS)
  first = new Uint32Array(2 * BANDS)
  cursor = new Uint32Array(2 * BANDS)
  max = new Int16Array(2)
  instances = new Float32Array(64 * LANES)
  boxes = new Int32Array(64 * LANES)
  previous = null
  size = 0

  invalidate() {
    this.previous = null
  }

  layout(runs, width, height, scale) {
    if (this.width === width && this.height === height && this.scale === scale &&
        unchanged(this.previous, runs)) return false
    this.width = width
    this.height = height
    this.scale = scale
    this.previous = runs
    this.max.fill(-1)
    this.counts.fill(0)
    if (runs.length * LANES > this.instances.length) {
      const room = 2 ** Math.ceil(Math.log2(runs.length)) * LANES
      this.instances = new Float32Array(room)
      this.boxes = new Int32Array(room)
    }
    const box = this.boxes
    let widest = Math.min(2048, width)
    for (let i = 0; i < runs.length; i++) {
      const r = runs[i], at = i * LANES
      box[at + 2] = 0
      // Transparent full-window dismiss targets still belong to the semantic
      // tree. They have no visible ink and must never reserve an atlas row.
      if (!r.alpha || !r.text || !(r.w > 0 && r.h > 0)) continue
      let left = r.x, top = r.y, right = r.x + r.w, bottom = r.y + r.h
      const b = r.bounds
      if (b[0] || b[1] || b[2] || b[3]) {
        if (!(b[2] > 0 && b[3] > 0)) continue
        left = Math.max(left, b[0])
        top = Math.max(top, b[1])
        right = Math.min(right, b[0] + b[2])
        bottom = Math.min(bottom, b[1] + b[3])
      }
      const x = Math.max(0, Math.floor(left * scale))
      const y = Math.max(0, Math.floor(top * scale))
      const w = Math.min(width, Math.ceil(right * scale)) - x
      const h = Math.min(height, Math.ceil(bottom * scale)) - y
      if (!(w > 0 && h > 0)) continue
      box[at] = x
      box[at + 1] = y
      box[at + 2] = w
      box[at + 3] = h
      const key = band(r)
      this.counts[key]++
      this.max[key >> 8] = Math.max(this.max[key >> 8], key & 255)
      widest = Math.max(widest, w)
    }
    let count = 0
    for (let i = 0; i < this.counts.length; i++) {
      this.first[i] = count
      this.cursor[i] = count
      count += this.counts[i]
    }
    const data = this.instances
    let tx = 0, ty = 0, row = 0, used = 0
    for (let i = 0; i < runs.length; i++) {
      const at = i * LANES, w = box[at + 2]
      if (!w) continue
      const x = box[at], y = box[at + 1], h = box[at + 3]
      if (tx + w > widest) { ty += row; row = tx = 0 }
      box[at + 4] = tx
      box[at + 5] = ty
      // Prefix offsets retain the emitted order inside each band.
      const k = this.cursor[band(runs[i])]++ * LANES
      data[k] = x * 2 / width - 1
      data[k + 1] = 1 - y * 2 / height
      data[k + 2] = w * 2 / width
      data[k + 3] = -h * 2 / height
      data[k + 4] = tx - x
      data[k + 5] = ty - y
      data[k + 6] = runs[i].pol ?? 0
      tx += w
      used = Math.max(used, tx)
      row = Math.max(row, h)
    }
    this.size = count
    this.usedWidth = used
    this.usedHeight = ty + row
    return true
  }
}

const shader = `
struct TextVarying {
  @builtin(position) position: vec4f,
  @location(0) @interpolate(flat) offset: vec2f,
  @location(1) @interpolate(flat) pol: f32,
}
@group(0) @binding(0) var ink: texture_2d<f32>;

@vertex fn text_vs(@builtin(vertex_index) vertex: u32,
                   @location(0) rect: vec4f, @location(1) shift: vec2f,
                   @location(2) pol: f32) -> TextVarying {
  let corner = array<vec2f, 6>(vec2f(0,0), vec2f(1,0), vec2f(0,1),
                               vec2f(0,1), vec2f(1,0), vec2f(1,1));
  var result: TextVarying;
  result.position = vec4f(rect.xy + corner[vertex] * rect.zw, 0, 1);
  result.offset = shift;
  result.pol = pol;
  return result;
}

fn txb_srgb_encode(l: f32) -> f32 {
  return select(1.055 * pow(max(l, 0.0031308), 1.0 / 2.4) - 0.055, l * 12.92, l <= 0.0031308);
}

fn txb_srgb_decode(c: f32) -> f32 {
  return select(pow(max(c + 0.055, 0.09545) / 1.055, 2.4), c / 12.92, c <= 0.04045);
}

fn txb_srgb_cov(a: f32, ink_lin: f32, ink_srgb: f32, bg_srgb: f32) -> f32 {
  let bg_lin = txb_srgb_decode(bg_srgb);
  let denom = ink_lin - bg_lin;
  if (abs(denom) < 0.02) { return a; }
  let target_lin = txb_srgb_decode(mix(bg_srgb, ink_srgb, a));
  return clamp((target_lin - bg_lin) / denom, 0.0, 1.0);
}

// Match Blood's Metal linear-light *_sRGB coverage transfer so WebGPU text stem
// weight and brightness align with macOS CoreGraphics on dark and light backdrops.
fn txb_text_coverage(cov: f32, luminance: f32, pol: u32) -> f32 {
  let a = clamp(cov, 0.0, 1.0);
  let ink_lin = clamp(luminance, 0.0, 1.0);
  let ink_srgb = txb_srgb_encode(ink_lin);
  if (pol == 1u) { return txb_srgb_cov(a, ink_lin, ink_srgb, 0.94); }
  if (pol == 2u) { return txb_srgb_cov(a, ink_lin, ink_srgb, 0.06); }
  let t = smoothstep(0.35, 0.65, ink_srgb);
  return mix(txb_srgb_cov(a, ink_lin, ink_srgb, 0.94), txb_srgb_cov(a, ink_lin, ink_srgb, 0.06), t);
}

@fragment fn text_fs(in: TextVarying) -> @location(0) vec4f {
  let pixel = textureLoad(ink, vec2i(in.position.xy + in.offset), 0);
  if (pixel.a <= 0.002) { discard; }
  let luminance = clamp(dot(pixel.rgb, vec3f(0.2126, 0.7152, 0.0722)), 0.0, 1.0);
  let cov = txb_text_coverage(pixel.a, luminance, u32(in.pol + 0.5));
  if (cov <= 0.002) { discard; }
  return vec4f(pixel.rgb * cov, cov);
}
`

export async function makeTextAtlas(device, format, paintRun) {
  if (!device.queue.copyExternalImageToTexture) throw Error('WebGPU text upload unavailable')
  const module = device.createShaderModule({ code: shader })
  const over = { operation: 'add', srcFactor: 'one', dstFactor: 'one-minus-src-alpha' }
  const stride = LANES * Float32Array.BYTES_PER_ELEMENT
  const pipeline = await device.createRenderPipelineAsync({
    label: 'PoraUI system text',
    layout: 'auto',
    vertex: { module, entryPoint: 'text_vs', buffers: [{
      arrayStride: stride, stepMode: 'instance',
      attributes: [
        { shaderLocation: 0, offset: 0, format: 'float32x4' },
        { shaderLocation: 1, offset: 16, format: 'float32x2' },
        { shaderLocation: 2, offset: 24, format: 'float32' },
      ],
    }] },
    fragment: { module, entryPoint: 'text_fs', targets: [{ format, blend: { color: over, alpha: over } }] },
  })
  const canvas = document.createElement('canvas')
  if (typeof document !== 'undefined' && document.body) {
    canvas.style.display = 'none'
    canvas.setAttribute('aria-hidden', 'true')
    document.body.appendChild(canvas)
  }
  const ink = canvas.getContext('2d')
  if (!ink) throw Error('System text canvas unavailable')
  const plan = new TextLayout()
  const onFontsLoaded = () => {
    plan.invalidate()
  }
  const fonts = typeof document !== 'undefined' ? document.fonts : null
  fonts?.addEventListener?.('loadingdone', onFontsLoaded)
  let texture = null, group = null, buffer = null
  const prepare = (runs, width, height, scale) => {
    if (!plan.layout(runs, width, height, scale) || !plan.size) return
    const w = plan.usedWidth, h = plan.usedHeight
    if (!texture || canvas.width < w || canvas.height < h) {
      const limit = device.limits.maxTextureDimension2D
      if (w > limit || h > limit) throw Error('Text atlas exceeds the device limit')
      // Round up to page boundaries to avoid texture churn during reflow.
      canvas.width = Math.min(limit, Math.ceil(w / 128) * 128)
      canvas.height = Math.min(limit, Math.ceil(h / 128) * 128)
      texture?.destroy()
      texture = device.createTexture({
        label: 'PoraUI system text', size: [canvas.width, canvas.height],
        format: 'rgba8unorm-srgb',
        usage: GPUTextureUsage.COPY_DST | GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.RENDER_ATTACHMENT,
      })
      group = device.createBindGroup({ layout: pipeline.getBindGroupLayout(0),
        entries: [{ binding: 0, resource: texture.createView() }] })
    }
    if (!buffer || buffer.size < plan.instances.byteLength) {
      buffer?.destroy()
      buffer = device.createBuffer({ size: plan.instances.byteLength,
        usage: GPUBufferUsage.VERTEX | GPUBufferUsage.COPY_DST })
    }
    ink.setTransform(1, 0, 0, 1, 0, 0)
    ink.clearRect(0, 0, w, h)
    ink.textBaseline = 'alphabetic'
    for (let i = 0; i < runs.length; i++) {
      const at = i * LANES, box = plan.boxes
      if (!box[at + 2]) continue
      ink.setTransform(scale, 0, 0, scale, box[at + 4] - box[at], box[at + 5] - box[at + 1])
      paintRun(ink, runs[i], scale)
    }
    device.queue.copyExternalImageToTexture({ source: canvas },
      { texture, premultipliedAlpha: false }, [w, h])
    device.queue.writeBuffer(buffer, 0, plan.instances, 0, plan.size * LANES)
  }
  const draw = (pass, key) => {
    pass.setPipeline(pipeline)
    pass.setBindGroup(0, group)
    pass.setVertexBuffer(0, buffer)
    pass.draw(6, plan.counts[key], 0, plan.first[key])
  }
  function destroy() {
    fonts?.removeEventListener?.('loadingdone', onFontsLoaded)
    texture?.destroy()
    buffer?.destroy()
    canvas.width = canvas.height = 0
    canvas.remove?.()
    plan.previous = null
  }
  return { plan, prepare, draw, destroy }
}

// Resolve UI, code and terminal slots before dispatching to either painter.
// Bump generation when a registered font loads with the same CSS family.
export function withFonts(runs, resolve, generation) {
  return runs.map(run => ({
    ...run, cssFont: resolve(run.face, run.size, run), fontGeneration: generation,
  }))
}
