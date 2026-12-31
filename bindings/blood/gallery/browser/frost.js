// WebGPU implementation of the full-viewport material used by dialog panels.
// The six linear-light filter steps follow Blood 0.0.28's Metal renderer.
// The two half-point targets exist only while this renderer needs them.
import { QUAD, QUAD_OVERLAY, QUAD_FROST, QUAD_KIND, STRIDE } from "./abi.js"

const layers = new WeakMap()

// A rounded overlay can cover a small portion of the page. Match the
// host layer order without blurring the other controls or their labels.
export function syncLocalFrost(overlay, panels) {
  if (!overlay) return
  let nodes = layers.get(overlay)
  if (!nodes && !panels?.length) return
  if (!nodes) {
    nodes = []
    layers.set(overlay, nodes)
  }
  let used = 0
  if (overlay.parentNode) {
    for (const { x, y, w, h, r, a } of panels ?? []) {
      if (![x, y, w, h, r, a].every(Number.isFinite) || w <= 0 || h <= 0 || r <= 0 || a <= 0)
        continue
      const frame = [x, y, w, h, r, a].join("/")
      let item = nodes[used]
      if (!item) {
        const node = overlay.ownerDocument.createElement("div")
        Object.assign(node.style, {
          position: "absolute",
          pointerEvents: "none",
          backdropFilter: "var(--blood-local-frost, blur(22px))",
          webkitBackdropFilter: "var(--blood-local-frost, blur(22px))",
        })
        node.setAttribute("aria-hidden", "true")
        overlay.parentNode.insertBefore(node, overlay)
        item = { node, frame: "" }
        nodes.push(item)
      }
      if (item.frame !== frame) {
        Object.assign(item.node.style, {
          left: x + "px",
          top: y + "px",
          width: w + "px",
          height: h + "px",
          borderRadius: r + "px",
          opacity: String(Math.min(1, a)),
        })
        item.frame = frame
      }
      used += 1
    }
  }
  while (nodes.length > used) nodes.pop().node.remove()
  if (!nodes.length) layers.delete(overlay)
}

export function frostOpacity(frame, w, h, half) {
  if (!frame.count) return 0
  const quads = new DataView(frame.quads.buffer, frame.quads.byteOffset, frame.quads.byteLength)
  for (let i = 0; i < frame.count; i++) {
    const start = i * STRIDE.quad
    const flags = quads.getUint32(start + QUAD.flags, true)
    if (!(flags & QUAD_FROST) || !(flags & QUAD_OVERLAY)) continue
    // A clipped or local material must never blur unrelated content.
    if (flags !== (QUAD_FROST | QUAD_OVERLAY) ||
        quads.getUint32(start + QUAD.kind, true) !== QUAD_KIND.rect ||
        quads.getUint32(start + QUAD.radii, true) ||
        quads.getUint32(start + QUAD.radii + 4, true)) continue
    const read = offset => quads.getFloat32(start + offset, true)
    if (read(QUAD.rect) !== 0 || read(QUAD.rect + 4) !== 0 ||
        read(QUAD.rect + 8) !== w || read(QUAD.rect + 12) !== h) continue
    const clip = QUAD.clip
    if (read(clip) || read(clip+4) || read(clip+8) || read(clip+12)) continue
    const opacity = half(quads.getUint16(start + QUAD.border + 6, true))
    return opacity > 0.004 ? Math.min(1, opacity) : 0
  }
  return 0
}

const shader = `
struct Screen {
  @builtin(position) pos: vec4f,
  @location(0) uv: vec2f,
  @location(1) @interpolate(flat) axis: vec2f,
}
@group(0) @binding(0) var source: texture_2d<f32>;
@group(0) @binding(1) var linearEdge: sampler;
@group(0) @binding(2) var<uniform> params: vec4f;

@vertex fn screen(@builtin(vertex_index) vertex: u32,
                  @builtin(instance_index) index: u32) -> Screen {
  let uv = vec2f(f32((vertex << 1u) & 2u), f32(vertex & 2u));
  let spacing = array<f32,3>(1.5, 3.2, 6.0)[index >> 1u] * params.x;
  let step = select(vec2f(spacing,0), vec2f(0,spacing), (index & 1u) == 1u);
  return Screen(vec4f(uv * vec2f(2,-2) + vec2f(-1,1), 0, 1), uv, step);
}

@fragment fn soften(in: Screen) -> @location(0) vec4f {
  let stride = in.axis * vec2f(dpdx(in.uv.x), dpdy(in.uv.y));
  // Symmetric nine-tap Gaussian, normalized to unity.
  let weights = array<f32,5>(0.22702703, 0.19459459, 0.12162162, 0.05405405, 0.01621622);
  var sum = textureSampleLevel(source, linearEdge, in.uv, 0) * weights[0];
  for (var i = 1u; i < 5u; i++) {
    let displacement = stride * f32(i);
    let hi = textureSampleLevel(source, linearEdge, in.uv + displacement, 0);
    let lo = textureSampleLevel(source, linearEdge, in.uv - displacement, 0);
    sum += weights[i] * (hi + lo);
  }
  return sum;
}

@fragment fn scatter(in: Screen) -> @location(0) vec4f {
  let size = 2.0 * vec2f(textureDimensions(source));
  let distance = min(in.uv, vec2f(1) - in.uv) * size;
  let rim = exp(-min(distance.x, distance.y) / 5.0);
  let direction = in.uv * 2.0 - vec2f(1);
  let bent = in.uv - direction * (rim * 3.0) / size;
  let color = textureSampleLevel(source, linearEdge, bent, 0);
  let gray = dot(color.rgb, vec3f(0.212639, 0.715169, 0.072192));
  let top = 1.0 - in.uv.y;
  let lift = (0.008 + 0.012 * top * top) * color.a;
  let gleam = rim * rim * (0.25 + 0.75 * max(0.0, -direction.y)) * 0.06;
  return vec4f(mix(color.rgb, vec3f(gray), 0.28) + vec3f(lift + gleam), color.a);
}
`

export async function makeFrost(device, format) {
  const module = device.createShaderModule({ code: shader })
  const inputs = device.createBindGroupLayout({ entries: [
    { binding: 0, visibility: GPUShaderStage.FRAGMENT, texture: {} },
    { binding: 1, visibility: GPUShaderStage.FRAGMENT, sampler: {} },
    { binding: 2, visibility: GPUShaderStage.VERTEX, buffer: { type: 'uniform' } },
  ] })
  const layout = device.createPipelineLayout({ bindGroupLayouts: [inputs] })
  const opacity = {srcFactor: 'constant', dstFactor: 'one-minus-constant', operation: 'add'}
  const pipeline = (entryPoint, target) => device.createRenderPipelineAsync({
    label: 'PoraUI ' + entryPoint, layout,
    vertex: { module, entryPoint: 'screen' },
    fragment: { module, entryPoint, targets: [target] },
  })
  const [blur, finish] = await Promise.all([
    pipeline('soften', {format}),
    pipeline('scatter', {format, blend: {color:opacity, alpha:opacity}}),
  ])
  const sampler = device.createSampler({ minFilter:'linear', magFilter:'linear' })
  const params = device.createBuffer({ size: 16, usage: GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST })
  const paramsData = new Float32Array(4)
  let lastFactor = 0
  const bind = view => device.createBindGroup({layout:inputs,entries:[
    { binding:0,resource:view }, { binding:1,resource:sampler }, { binding:2,resource:{ buffer: params } },
  ]})
  const surfaces = []
  function release() {
    for (const plane of surfaces) plane.texture.destroy()
    surfaces.length = 0
  }
  function destroy() {
    release()
    params.destroy()
  }
  function encode(command, base, w, h, strength, scale = 1) {
    const factor = Math.min(Math.max(Number.isFinite(scale) ? scale : 1, 1), 2)
    if (factor !== lastFactor) {
      paramsData[0] = factor
      device.queue.writeBuffer(params, 0, paramsData)
      lastFactor = factor
    }
    const width = Math.max(1, Math.floor((w * factor) / 2))
    const height = Math.max(1, Math.floor((h * factor) / 2))
    if (surfaces[0]?.texture.width !== width || surfaces[0]?.texture.height !== height) {
      release()
      for (let i = 0; i < 2; i++) {
        const texture = device.createTexture({
          format, size:[width,height],
          usage:GPUTextureUsage.RENDER_ATTACHMENT | GPUTextureUsage.TEXTURE_BINDING,
        })
        const view = texture.createView()
        surfaces.push({texture,view,group:bind(view)})
      }
    }
    let input = bind(base)
    for (let step = 0; step < 6; step++) {
      const out = surfaces[step % 2]
      const pass = command.beginRenderPass({colorAttachments:[
        {view:out.view,loadOp:'clear',storeOp:'store',clearValue:[0,0,0,0]},
      ]})
      pass.setPipeline(blur)
      pass.setBindGroup(0,input)
      pass.draw(3,1,0,step)
      pass.end()
      input = out.group
    }
    const pass = command.beginRenderPass({colorAttachments:[
      {view:base,loadOp:'load',storeOp:'store'},
    ]})
    pass.setPipeline(finish)
    pass.setBindGroup(0,input)
    pass.setBlendConstant([strength,strength,strength,strength])
    pass.draw(3)
    pass.end()
  }
  return {encode,release,destroy}
}
