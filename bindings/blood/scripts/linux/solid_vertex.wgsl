    // Full interior coverage can be determined once for all six vertices.
    // Exclude the entire rounded corner, AA ramp, border and clip radius.
    let colors = f16x4(q.fill);
    let r = f16x4(q.radii);
    let corner = max(max(r.x, r.y), max(r.z, r.w));
    let edge = max(0.0, f16x4(q.border).x) + 1.0;
    var solid_lo = q.rect.xy + vec2<f32>(edge);
    var solid_hi = q.rect.xy + q.rect.zw - vec2<f32>(edge);
    // Blood 0.0.28 keeps box shadows exterior-only (fill_cov < 1.0), so
    // strictly interior pixels have neither shadow nor dither even when translucent.
    var ok = q.kind == 0u && colors.a > 0.0005;
    var clip_box = q.clip;
    var clip_edge = 0.0;
    if ((q.flags & 32u) != 0u) {
        let slot = q.flags >> 16u;
        if (slot < arrayLength(&clips)) {
            let cr = clips[slot];
            clip_box = cr.rect;
            clip_edge = max(max(cr.radii.x, cr.radii.y), max(cr.radii.z, cr.radii.w)) + 1.0;
            ok = ok && all(clip_box.zw < vec2<f32>(1e9));
        } else {
            ok = false;
        }
    }
    if (any(clip_box != vec4<f32>(0.0))) {
        solid_lo = max(solid_lo, clip_box.xy + vec2<f32>(clip_edge));
        solid_hi = min(solid_hi, clip_box.xy + clip_box.zw - vec2<f32>(clip_edge));
    }
    out.solid = select(vec4<f32>(1.0,1.0,0.0,0.0), vec4<f32>(solid_lo, solid_hi), ok);
    out.ink = colors;
    out.ramp = vec4<f32>(0.0, 0.0, 0.0, corner);
