// A full tile is 32 by 32 pixels. Four groups cover it in guest address
// order, each writing 64 consecutive 16-byte vectors (32 by 8 pixels).
uint linear_store(out uvec2 p) {
    uint group = gl_WorkGroupID.x;
    uint tile = group >> 2;
    if (tile >= (gl_NumWorkGroups.x >> 2)) {
        // The last partial tile still consists of 8 by 32 pixel strips.
        p = gl_GlobalInvocationID.xy * uvec2(4u, 1u);
        return tile_index(p.x, p.y) >> 2;
    }
    uint band = group & 3u;
    uint lane = gl_LocalInvocationIndex;
    uint col = ((lane >> 2) + (band << 1)) & 3u;
    p = uvec2(tile * 32u + col * 8u + ((lane & 2u) << 1),
              gl_WorkGroupID.y * 32u + band * 8u + ((lane >> 4) << 1) + (lane & 1u));
    uint pitch = (gl_NumWorkGroups.x + 3u) >> 2;
    return (gl_WorkGroupID.y * pitch + tile) * 256u + band * 64u + lane;
}
