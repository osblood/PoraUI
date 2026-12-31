    let solid_pt = frag_pt(in.pos.xy);
    let inside = min(solid_pt - in.solid.xy, in.solid.zw - solid_pt);
    if (min(inside.x, inside.y) >= 0.0 && max(inside.x, inside.y) >= in.ramp.w) {
        return in.ink;
    }
