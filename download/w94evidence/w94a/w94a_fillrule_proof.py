#!/usr/bin/env python3
"""W94-A item 3 — the TOP-LEFT FILL RULE equivalence proof.

Two structurally different formulations of the PS1 GPU's polygon coverage:

  REFERENCE — a faithful Python port of swanstation's software rasterizer
  (gpu_sw_backend.cpp:256-595, the Mednafen port): the y-sort swap cascade
  with the cvtemp core-vertex bit tracking (:412-447), MakePolyXFP(x) =
  (x<<32) + (2^32 - 2^11) (:260-263), MakePolyXFPStep's rounding-corrected
  division (:265-279), the core-vertex-driven tripart[vo]/tripart[vo^1]
  halves with up/down walks (:513-595), and DrawSpan's half-open
  [x_start, x_bound) spans (:360-402).

  ENGINE — a faithful Python port of the PoC blitters' integer
  edge-function test with the E-10-1 tie-breaks (sh1_render.c
  fire_blit_tri:1737-1762 / rain_blit_splash_tri:1529-1541 / sh1_raster.c
  raster_tri:582-585): canonicalize by swapping V1/V2 on negative area,
  then accept iff w_i >= 0 for all three and every w_i == 0 edge is a
  top (dy == 0, dx > 0) or left (dy < 0) boundary.

Both are evaluated for EVERY integer triangle with vertices in the lattice
[0,6]^2 (7^6 = 117,649 triangles, all input orders/windings) plus 200,000
random triangles in [-16, 48]^2, on every integer sample point of each
triangle's bounding box.  Exit 0 = the two formulations produce IDENTICAL
coverage (the engine's fill rule IS swanstation's fill rule).
"""
import random
import sys


def make_poly_xfp(x):
    # gpu_sw_backend.cpp:260-263
    return (x << 32) + ((1 << 32) - (1 << 11))


def make_poly_xfp_step(dx, dy):
    # gpu_sw_backend.cpp:265-279
    dx_ex = dx << 32
    if dx_ex < 0:
        dx_ex -= dy - 1
    if dx_ex > 0:
        dx_ex += dy - 1
    q = abs(dx_ex) // abs(dy)
    if (dx_ex < 0) != (dy < 0):
        q = -q
    return q


def swan_coverage(xi0, yi0, xi1, yi1, xi2, yi2):
    """gpu_sw_backend.cpp DrawTriangle :407-595 + DrawSpan :360-402.

    Vertices arrive as the GP0 packet sends them (any order/winding)."""
    v = [(xi0, yi0), (xi1, yi1), (xi2, yi2)]

    # the swap cascade + cvtemp core-vertex bit tracking (:412-447)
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

    if v[2][1] < v[1][1]:
        v[1], v[2] = v[2], v[1]
        cvtemp = ((cvtemp >> 1) & 0x2) | ((cvtemp << 1) & 0x4) | (cvtemp & 0x1)
    if v[1][1] < v[0][1]:
        v[0], v[1] = v[1], v[0]
        cvtemp = ((cvtemp >> 1) & 0x1) | ((cvtemp << 1) & 0x2) | (cvtemp & 0x4)
    if v[2][1] < v[1][1]:
        v[1], v[2] = v[2], v[1]
        cvtemp = ((cvtemp >> 1) & 0x2) | ((cvtemp << 1) & 0x4) | (cvtemp & 0x1)
    core_vertex = cvtemp >> 1

    v0, v1, v2 = v

    if v0[1] == v2[1]:
        return set()
    if (abs(v2[0] - v0[0]) >= 1024 or abs(v2[0] - v1[0]) >= 1024 or
            abs(v1[0] - v0[0]) >= 1024 or (v2[1] - v0[1]) >= 512):
        return set()

    base_coord = make_poly_xfp(v0[0])
    base_step = make_poly_xfp_step(v2[0] - v0[0], v2[1] - v0[1])

    if v1[1] == v0[1]:
        bound_coord_us = 0
        right_facing = v1[0] > v0[0]
    else:
        bound_coord_us = make_poly_xfp_step(v1[0] - v0[0], v1[1] - v0[1])
        right_facing = bound_coord_us > base_step
    if v2[1] == v1[1]:
        bound_coord_ls = 0
    else:
        bound_coord_ls = make_poly_xfp_step(v2[0] - v1[0], v2[1] - v1[1])

    vo = 0
    vp = 0
    if core_vertex != 0:
        vo = 1
    if core_vertex == 2:
        vp = 3

    tripart = [None, None]

    tp = {}
    tp['y_coord'] = v[0 ^ vo][1]
    tp['y_bound'] = v[1 ^ vo][1]
    tp['x'] = {}
    tp['s'] = {}
    rf = 1 if right_facing else 0
    nrf = 0 if right_facing else 1
    tp['x'][rf] = make_poly_xfp(v[0 ^ vo][0])
    tp['s'][rf] = bound_coord_us
    tp['x'][nrf] = base_coord + ((v[vo][1] - v[0][1]) * base_step)
    tp['s'][nrf] = base_step
    tp['dec'] = bool(vo)
    tripart[vo] = tp

    tp2 = {}
    tp2['y_coord'] = v[1 ^ vp][1]
    tp2['y_bound'] = v[2 ^ vp][1]
    tp2['x'] = {}
    tp2['s'] = {}
    tp2['x'][rf] = make_poly_xfp(v[1 ^ vp][0])
    tp2['s'][rf] = bound_coord_ls
    tp2['x'][nrf] = base_coord + ((v[1 ^ vp][1] - v[0][1]) * base_step)
    tp2['s'][nrf] = base_step
    tp2['dec'] = bool(vp)
    tripart[vo ^ 1] = tp2

    cov = set()
    for part in tripart:
        yi = part['y_coord']
        yb = part['y_bound']
        lc = part['x'][0]
        ls = part['s'][0]
        rc = part['x'][1]
        rs = part['s'][1]
        if part['dec']:
            while yi > yb:
                yi -= 1
                lc -= ls
                rc -= rs
                for x in range(lc >> 32, rc >> 32):
                    cov.add((x, yi))
        else:
            while yi < yb:
                for x in range(lc >> 32, rc >> 32):
                    cov.add((x, yi))
                yi += 1
                lc += ls
                rc += rs
    return cov


def engine_coverage(x0, y0, x1, y1, x2, y2):
    """sh1_render.c fire_blit_tri:1737-1762 VERBATIM (canonicalize by the
    V1/V2 swap, the three w tests, the three E-10-1 tie-breaks)."""
    area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    if area == 0:
        return set()
    if area < 0:
        x1, x2 = x2, x1
        y1, y2 = y2, y1
        area = -area
    mnx = min(x0, x1, x2)
    mxx = max(x0, x1, x2)
    mny = min(y0, y1, y2)
    mxy = max(y0, y1, y2)
    cov = set()
    for y in range(mny, mxy + 1):
        for x in range(mnx, mxx + 1):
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
            cov.add((x, y))
    return cov


def check(tris, label):
    bad = 0
    for tri in tris:
        a = engine_coverage(*tri)
        b = swan_coverage(*tri)
        if a != b:
            bad += 1
            if bad <= 5:
                print("FILL-RULE mismatch", tri)
                print("  engine-only:", sorted(a - b)[:8])
                print("  swan-only :", sorted(b - a)[:8])
    print(f"{label}: {len(tris)} triangles, {bad} mismatches")
    return bad


def main():
    rng = list(range(0, 7))
    tris = [(x0, y0, x1, y1, x2, y2)
            for x0 in rng for y0 in rng
            for x1 in rng for y1 in rng
            for x2 in rng for y2 in rng]
    bad1 = check(tris, "exhaustive [0,6]^2 lattice (all input orders)")

    r = random.Random(0x9A1)
    tris2 = [(r.randint(-16, 48), r.randint(-16, 48),
              r.randint(-16, 48), r.randint(-16, 48),
              r.randint(-16, 48), r.randint(-16, 48))
             for _ in range(200000)]
    bad2 = check(tris2, "random [-16,48]^2")

    if bad1 or bad2:
        print("FILL RULE DIVERGENCE FOUND")
        sys.exit(1)
    print("ALL PROOFS HOLD: the engine's edge-function tie-break coverage "
          "== swanstation's Mednafen span rasterizer coverage (exact).")
    sys.exit(0)


if __name__ == "__main__":
    main()
