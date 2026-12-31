    // The strictly interior box excludes every rounded corner, every AA
    // ramp and the entire border. Its intersection with the analogous
    // clip interior has full coverage, independent of pixel scale.
    float4 colors = unpack_f16x4(q.fill);
    float4 r = unpack_f16x4(q.radii);
    float corner = max(max(r.x, r.y), max(r.z, r.w));
    float edge = max(0.0, unpack_f16x4(q.border).x) + 1.0;
    float2 solid_lo = q.rect.xy + edge;
    float2 solid_hi = q.rect.xy + q.rect.zw - edge;
    // Blood 0.0.28 keeps box shadows exterior-only (fill_cov < 1.0), so
    // strictly interior pixels have neither shadow nor dither even when translucent.
    bool ok = q.kind == 0u && colors.a > 0.0005;
    float4 clip_box = q.clip;
    float clip_edge = 0.0;
    if ((q.flags & 32u) != 0u) {
        uint slot = q.flags >> 16u;
        if (slot < clip_count) {
            ClipRect cr = clips[slot];
            clip_box = cr.rect;
            clip_edge = max(max(cr.radii.x, cr.radii.y), max(cr.radii.z, cr.radii.w)) + 1.0;
            ok = ok && all(clip_box.zw < 1e9);
        } else {
            ok = false;
        }
    }
    if (any(clip_box != 0.0)) {
        solid_lo = max(solid_lo, clip_box.xy + clip_edge);
        solid_hi = min(solid_hi, clip_box.xy + clip_box.zw - clip_edge);
    }
    outv.solid = ok ? float4(solid_lo, solid_hi) : float4(1,1,0,0);
    outv.ink = colors;
    outv.ramp = float4(0.0, 0.0, 0.0, corner);
