
// Constant-radius, borderless panels. Only used on WARP. Preserve the
// upstream SDF and transfer functions, but classify straight edges and
// pass instance data from the vertex stage instead of fetching it per pixel.
struct PanelVOut {
    float4 position : SV_Position;
    float2 pt : TEXCOORD0;
    nointerpolation float4 geometry : TEXCOORD1;
    nointerpolation float4 color : TEXCOORD2;
    nointerpolation float4 shade : TEXCOORD3;
    nointerpolation float4 clip : TEXCOORD4;
};

PanelVOut panel_vs(uint vid : SV_VertexID, uint inst : SV_InstanceID) {
    QuadInst q = quads[base_instance + inst];
    float4 sh = unpack_f16x4(q.shadow);
    float pad = sh.x * 2.4 + abs(sh.y) + 2.0;
    PanelVOut result;
    result.pt = lerp(q.rect.xy - pad, q.rect.xy + q.rect.zw + pad, unit_quad(vid));
    result.position = to_ndc(result.pt);
    result.geometry = float4(q.rect.xy + q.rect.zw * 0.5, q.rect.zw * 0.5);
    result.color = unpack_f16x4(q.fill);
    result.shade = float4(sh.x, sh.y, sh.w, unpack_f16x4(q.radii).x);
    result.clip = q.clip;
    return result;
}

float4 panel_fs(PanelVOut input) : SV_Target0 {
    if (clipped(input.clip, input.pt)) discard;
    float2 p = input.pt - input.geometry.xy;
    float2 halfExtent = input.geometry.zw;
    float radius = input.shade.w;
    float2 sd = abs(p) - (halfExtent - radius);
    float d = length(max(sd, 0.0)) + min(max(sd.x, sd.y), 0.0) - radius;
    float coverage = saturate(0.5 - d * max(scale, 1.0));
    float4 fill = input.color * coverage;
    // Blood 0.0.28 keeps box shadows exterior-only (has_shadow requires fill_cov < 1.0),
    // so full-coverage interior pixels stay unshadowed and undithered even when translucent.
    if (coverage >= 1.0) {
        if (fill.a <= 0.0005) discard;
        return fill;
    }

    float2 sp = p - float2(0, input.shade.y);
    float2 dist = abs(sp) - halfExtent;
    float sigma = max(0.5 * input.shade.x, 0.5);
    // Outside the panel even the straight-edge Gaussian is below the
    // renderer's discard threshold beyond four standard deviations.
    if (coverage == 0.0 && max(dist.x, dist.y) > 4.0 * sigma) discard;
    float2 edge = abs(sp) - (halfExtent - radius);
    float opacity;
    [branch] if (min(edge.x, edge.y) <= -sigma) {
        float delta = max(edge.x, edge.y) - radius;
        if (delta < -6.25 * sigma) opacity = 1.0;
        else opacity = saturate(0.5 - poly_erf(delta * (1.0 / (1.41421356 * sigma))) * 0.5);
    } else {
        opacity = shadow_rounded_box(sp,halfExtent,radius,input.shade.x,false);
    }
    float4 result = fill;
    result.a += opacity * input.shade.z * (1.0 - coverage);
    if (result.a <= 0.0005) discard;
    // The transfer slope saturates at one for light fills. Preserve the
    // original dither for both the straight edge and corner paths.
    if (all(result.rgb >= 0.27 * result.a)) {
        result.rgb = max(result.rgb + ign_dither(input.position.xy) * result.a, 0.0);
    } else {
        result.rgb = ign_dither_srgb(input.position.xy,result);
    }
    return result;
}
