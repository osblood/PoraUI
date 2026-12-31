    float2 inside = min(inp.pt - inp.solid.xy, inp.solid.zw - inp.pt);
    [branch] if (min(inside.x, inside.y) >= 0.0 && max(inside.x, inside.y) >= inp.ramp.w) {
        return inp.ink;
    }
