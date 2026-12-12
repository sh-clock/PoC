#!/usr/bin/env python3
"""sw_span_reference.py — W94-A item 3: the literal swanstation span-walker
reference vs the PoC blitters' pixel-decision rules, over exhaustive
integer-coordinate triangles.

Ground truth (swanstation, the checkout at /home/z/repos/swanstation):
  - MakePolyXFP(x)      = (x<<32) + (2^32 - 2^11)   (gpu_sw_backend.cpp:260-263)
  - MakePolyXFPStep(dx,dy): 32-bit-fraction edge step, round-away-from-zero
    on the biased numerator (gpu_sw_backend.cpp:265-279)
  - GetPolyXFP_Int(v)   = v >> 32                    (:281-284)
  - DrawTriangle        : the cvtemp x-phase on the INCOMING vertex order
    (:412-447, then the y-swap network carrying cvtemp), then rows walk
    [y_coord, y_bound) per half — both the ascending `while (yi < yb)`
    (:577-594) and the dec_mode `while (yi > yb) {yi--; ...}` (:555-573)
    halves — so the BOTTOM VERTEX ROW is EXCLUDED, the top row INCLUDED
  - DrawSpan(x_start, x_bound): w = x_bound - x_start; `do { shade(x); x++ }
    while (--w > 0)` (:387-402) => the span is [x_start, x_bound):
    LEFT-INCLUSIVE, RIGHT-EXCLUSIVE
  => for integer vertices: the classic TOP-LEFT fill rule on the integer
    lattice.

PoC forms under test (src/sh1_render.c):
  A. rain_blit_splash_tri / fire_blit_tri (the particle blitters, W79):
     barycentric w0/w1/w2 (edge crosses at the integer sample point),
     reject w_i < 0, on-edge tie-breaks:
       w0==0 reject iff (y2 > y1 || (y2 == y1 && x2 < x1))
       w1==0 reject iff (y0 > y2 || (y0 == y2 && x0 < x2))
       w2==0 reject iff (y1 > y0 || (y1 == y0 && x1 < x0))
     (the V1<->V2 canonicalization swap on area<0 first)
  B. the legacy fx blitters' form (fx_blit_water_quad / fx_blit_wsheet_q4 /
     fx_blit_sprite_quad / fx_blit_gouraud_tri — the pre-W94 state): the
     edge functions at the PIXEL CENTER (px+0.5, py+0.5), any-sign
     acceptance (on-edge counts as inside), first-triangle-wins the shared
     diagonal.
"""
import itertools
import sys

FBITS = 32
W = 64   # reference drawing area (>= any test triangle extent)
H = 64


def make_poly_xfp(x):
    return (x << FBITS) + ((1 << FBITS) - (1 << 11))


def make_poly_xfp_step(dx, dy):
    dx_ex = dx << FBITS
    if dx_ex < 0:
        dx_ex -= dy - 1
    if dx_ex > 0:
        dx_ex += dy - 1
    neg = dx_ex < 0
    a, b = abs(dx_ex), abs(dy)
    q = a // b
    return -q if neg else q


def get_poly_xfp_int(v):
    return v >> FBITS


def draw_triangle(v0i, v1i, v2i):
    """GPU_SW_Backend::DrawTriangle — the literal port (coverage set)."""
    v = [list(v0i), list(v1i), list(v2i)]

    # --- the cvtemp x-phase on the INCOMING order (:412-426) ---
    cvtemp = 0
    if v[1][0] <= v[0][0]:
        if v[2][0] <= v[1][0]:
            cvtemp = 1 << 2
        else:
            cvtemp = 1 << 1
    elif v[2][0] < v[0][0]:
        cvtemp = 1 << 2
    else:
        cvtemp = 1 << 0

    # --- the y-swap network, carrying cvtemp (:428-444) ---
    def s12(cvt):
        if v[2][1] < v[1][1]:
            v[1], v[2] = v[2], v[1]
            return ((cvt >> 1) & 0x2) | ((cvt << 1) & 0x4) | (cvt & 0x1)
        return cvt

    def s01(cvt):
        if v[1][1] < v[0][1]:
            v[0], v[1] = v[1], v[0]
            return ((cvt >> 1) & 0x1) | ((cvt << 1) & 0x2) | (cvt & 0x4)
        return cvt

    cvtemp = s12(cvtemp)
    cvtemp = s01(cvtemp)
    cvtemp = s12(cvtemp)
    core_vertex = cvtemp >> 1          # 0..2

    if v[0][1] == v[2][1]:             # fully horizontal (:449-450)
        return set()
    if (abs(v[2][0] - v[0][0]) >= 1024 or abs(v[2][0] - v[1][0]) >= 1024 or
            abs(v[1][0] - v[0][0]) >= 1024 or (v[2][1] - v[0][1]) >= 512):
        return set()                   # (:452-458)

    base_coord = make_poly_xfp(v[0][0])
    base_step = make_poly_xfp_step(v[2][0] - v[0][0], v[2][1] - v[0][1])
    if v[1][1] == v[0][1]:
        bound_coord_us = 0
        right_facing = v[1][0] > v[0][0]
    else:
        bound_coord_us = make_poly_xfp_step(v[1][0] - v[0][0], v[1][1] - v[0][1])
        right_facing = bound_coord_us > base_step
    if v[2][1] == v[1][1]:
        bound_coord_ls = 0
    else:
        bound_coord_ls = make_poly_xfp_step(v[2][0] - v[1][0], v[2][1] - v[1][1])

    verts = v
    vo = 1 if core_vertex != 0 else 0
    vp = 3 if core_vertex == 2 else 0

    # tripart[vo] — the upper half (:521-529)
    up = {"y_coord": verts[0 ^ vo][1], "y_bound": verts[1 ^ vo][1],
          "x": [0, 0], "s": [0, 0], "dec": vo}
    up["x"][right_facing] = make_poly_xfp(verts[0 ^ vo][0])
    up["s"][right_facing] = bound_coord_us
    up["x"][1 - right_facing] = base_coord + \
        ((verts[vo][1] - verts[0][1]) * base_step)
    up["s"][1 - right_facing] = base_step

    # tripart[vo^1] — the lower half (:531-542)
    lo = {"y_coord": verts[1 ^ vp][1], "y_bound": verts[2 ^ vp][1],
          "x": [0, 0], "s": [0, 0], "dec": vp}
    lo["x"][right_facing] = make_poly_xfp(verts[1 ^ vp][0])
    lo["s"][right_facing] = bound_coord_ls
    lo["x"][1 - right_facing] = base_coord + \
        ((verts[1 ^ vp][1] - verts[0][1]) * base_step)
    lo["s"][1 - right_facing] = base_step

    out = set()
    for t in (up, lo):
        yi, yb = t["y_coord"], t["y_bound"]
        lc, ls = t["x"][0], t["s"][0]
        rc, rs = t["x"][1], t["s"][1]
        if t["dec"]:
            while yi > yb:                      # (:557-573)
                yi -= 1
                lc -= ls
                rc -= rs
                y = yi
                if y < 0:
                    break
                if y >= H:
                    continue
                xs = get_poly_xfp_int(lc)
                xe = get_poly_xfp_int(rc)
                w = xe - xs
                if w > 0:
                    for xx in range(max(xs, 0), min(xs + w, W)):
                        out.add((xx, y))
        else:
            while yi < yb:                      # (:577-594)
                y = yi
                if y >= H:
                    break
                if y >= 0:
                    xs = get_poly_xfp_int(lc)
                    xe = get_poly_xfp_int(rc)
                    w = xe - xs
                    if w > 0:
                        for xx in range(max(xs, 0), min(xs + w, W)):
                            out.add((xx, y))
                yi += 1
                lc += ls
                rc += rs
    return out


# ---- the PoC particle-blitter coverage rule (rain_blit_splash_tri form) ----
def poc_particle_tri_pixels(x0, y0, x1, y1, x2, y2):
    area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    if area == 0:
        return set()
    if area < 0:
        x1, y1, x2, y2 = x2, y2, x1, y1
        area = -area
    minx = min(x0, x1, x2)
    maxx = max(x0, x1, x2)
    miny = min(y0, y1, y2)
    maxy = max(y0, y1, y2)
    out = set()
    for y in range(miny, maxy + 1):
        for x in range(minx, maxx + 1):
            w0 = (x1 - x) * (y2 - y) - (x2 - x) * (y1 - y)
            w1 = (x2 - x) * (y0 - y) - (x0 - x) * (y2 - y)
            w2 = area - w0 - w1
            if w0 < 0 or w1 < 0 or w2 < 0:
                continue
            if w0 == 0 and (y2 > y1 or (y2 == y1 and x2 < x1)):
                continue
            if w1 == 0 and (y0 > y2 or (y0 == y2 and x0 < x2)):
                continue
            if w2 == 0 and (y1 > y0 or (y1 == y0 and x1 < x0)):
                continue
            out.add((x, y))
    return out


# ---- the legacy fx-blitter coverage rule (pixel center, any sign) ----
def poc_legacy_tri_pixels(x0, y0, x1, y1, x2, y2):
    minx = min(x0, x1, x2)
    maxx = max(x0, x1, x2)
    miny = min(y0, y1, y2)
    maxy = max(y0, y1, y2)
    out = set()
    for y in range(miny, maxy + 1):
        for x in range(minx, maxx + 1):
            ax = x + 0.5
            ay = y + 0.5
            e0 = (x2 - x1) * (ay - y1) - (y2 - y1) * (ax - x1)
            e1 = (x0 - x2) * (ay - y2) - (y0 - y2) * (ax - x2)
            e2 = (x1 - x0) * (ay - y0) - (y1 - y0) * (ax - x0)
            neg = (e0 < 0) or (e1 < 0) or (e2 < 0)
            pos = (e0 > 0) or (e1 > 0) or (e2 > 0)
            if not (neg and pos):
                out.add((x, y))
    return out


def main():
    R = 5  # vertices in [0..2R]^2 -> exhaustive ordered-tuple battery
    n_tri = 0
    n_nondegenerate = 0
    div_particle = 0
    div_legacy = 0
    div_examples = []
    leg_examples = []
    for x0, y0, x1, y1, x2, y2 in itertools.product(range(0, 2 * R + 1),
                                                    repeat=6):
        # skip tuples that leave the reference drawing area
        if max(x0, x1, x2) >= W or max(y0, y1, y2) >= H:
            continue
        n_tri += 1
        ref = draw_triangle((x0, y0), (x1, y1), (x2, y2))
        got = poc_particle_tri_pixels(x0, y0, x1, y1, x2, y2)
        leg = poc_legacy_tri_pixels(x0, y0, x1, y1, x2, y2)
        if ref or got or leg:
            n_nondegenerate += 1
        if ref != got:
            div_particle += 1
            if len(div_examples) < 6:
                div_examples.append(((x0, y0, x1, y1, x2, y2),
                                     sorted(ref - got)[:4],
                                     sorted(got - ref)[:4]))
        if ref != leg:
            div_legacy += 1
            if len(leg_examples) < 6:
                leg_examples.append(((x0, y0, x1, y1, x2, y2),
                                     sorted(ref - leg)[:4],
                                     sorted(leg - ref)[:4]))
    print(f"triangles tested: {n_tri} (non-empty coverage: {n_nondegenerate})")
    print(f"particle-blitter rule (W79 top-left tie-break) divergent: "
          f"{div_particle}")
    for e in div_examples:
        print("  EX", e)
    print(f"legacy fx rule (pixel-center, any-sign) divergent: {div_legacy}")
    for e in leg_examples:
        print("  EX", e)
    return 0 if div_particle == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
