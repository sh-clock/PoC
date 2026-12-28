#!/usr/bin/env python3
"""W167 gate — the WorldMap_Draw camera position must use the ENGINE's
Q12_TO_Q8 (an ARITHMETIC SHIFT = floor), not round-half-up.

THE LAW (verbatim, live decomp):
  * include/bodyprog/math/fixed_point.h:399-400
        #define Q12_TO_Q8(x) ((x) >> (Q12_SHIFT - Q8_SHIFT))
    Q12_SHIFT = 12, Q8_SHIFT = 8  ->  `x >> 4`, an arithmetic shift: it
    FLOORS toward -infinity.  It never rounds.
  * src/bodyprog/world/map.c:1358-1359 (WorldMap_Draw)
        curPosX = Q12_TO_Q8(posX);
        cutPosZ = Q12_TO_Q8(posZ);
    i.e. the subcell window's camera Q8 is the FLOOR of the engine's
    q19_12 camera position, and that value feeds
      - FLOOR_TO_STEP(curPosX - chunkEdgeX, Q8(SUBCHUNK_SIZE))
        (arithmetic.h:113-114, map.c:1370-1379) and
      - the per-buffer range compares relX > minX && relX < maxX
        (map.c:1450-1454).
    A one-unit error in curPosX therefore flips the subcell INDEX on a
    Q8(8)=2048 step boundary and the strict per-buffer range verdict on
    ANY subchunkRange edge (map.c:1450-1454) — i.e. which model buffers
    the frame draws.

THE ESTABLISHED IN-TREE CONVENTION (the reference form): the GTE view
path already builds the SAME camera Q8 exactly this way —
    src/sh1_render.c:389-391
        G->camQ8[0] = sh_f2i_sat(floorf(camPos->x * 4096.0f)) >> 4;
(take the FLOOR on the engine's own Q12 grid, then apply the shift).

THE DEFECT THIS GATE PINS: the WorldMap_Draw site took the camera Q8 a
second time with round-half-up —
    src/sh1_water.c:3952-3953
        int curPosX = (int)floorf(cam->pos.x  * 256.0f + 0.5f);
        int curPosZ = (int)floorf(-cam->pos.z * 256.0f + 0.5f);
which disagrees with sh1_render.c:389-391 — and with Q12_TO_Q8 — by one
Q8 unit for every camera position whose Q8 fraction is >= 0.5 (half of
all positions), so the window/gate consumed a camera that differs from
the camera the same frame renders with.

CHECKS
  A  the live decomp still defines Q12_TO_Q8 as the shift, and
     map.c WorldMap_Draw still takes curPosX/cutPosZ through it;
  B  the branch source: both sites are the ONE floor-then-shift form
     (no `+ 0.5f` rounding anywhere on the WorldMap_Draw camera Q8);
  C  the numeric law: over a dense double-precision camera sweep the
     floor-then-shift form EQUALS (q12 >> 4) — the macro applied to the
     engine's integer Q12 grid — while the old round form diverges by
     +1 on every fraction >= 0.5, and the divergence count is measured.

CONTROL (pristine main): check B fails (the old site is the round form).
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
DECOMP = os.environ.get("SH1_DECOMP", "")
if not DECOMP:
    for _cand in ("/home/z/my-project/silent-hill-decomp",
                  "/home/z/my-project/repos/silent-hill-decomp",
                  "/home/z/my-project/repos/shdecomp"):
        if os.path.isdir(_cand):
            DECOMP = _cand
            break

fails = 0


def ok(name):
    print(f"  PASS  {name}")


def bad(name, detail=""):
    global fails
    fails += 1
    print(f"  FAIL  {name}" + (f"\n        {detail}" if detail else ""))


def read(p):
    with open(p, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


# ---------------------------------------------------------------- check A
print("A. the live decomp law")
try:
    fp = read(os.path.join(DECOMP, "include/bodyprog/math/fixed_point.h"))
    m = re.search(r"#define Q12_TO_Q8\(x\)\s*\\?\s*\n?\s*\(\(x\)\s*>>\s*\(Q12_SHIFT\s*-\s*Q8_SHIFT\)\)", fp)
    if not m and "Q12_TO_Q8(x)" in fp:
        i = fp.index("#define Q12_TO_Q8(x)")
        seg = fp[i:i + 160]
        if ">>" in seg and "Q12_SHIFT" in seg and "Q8_SHIFT" in seg:
            m = True
    if m:
        ok("fixed_point.h Q12_TO_Q8 = ((x) >> (Q12_SHIFT - Q8_SHIFT))")
    else:
        bad("Q12_TO_Q8 is not the shift form", fp[fp.find("Q12_TO_Q8"):][:200])

    shifts = read(os.path.join(DECOMP, "include/bodyprog/math/constants.h"))
    shifts += read(os.path.join(DECOMP, "include/bodyprog/math/fixed_point.h"))
    q12 = re.search(r"#define Q12_SHIFT\s+(\d+)", shifts)
    q8 = re.search(r"#define Q8_SHIFT\s+(\d+)", shifts)
    if q12 and q8:
        d = int(q12.group(1)) - int(q8.group(1))
        (ok if d == 4 else bad)(
            f"Q12_SHIFT-Q8_SHIFT = {d}" + ("" if d == 4 else " (expected 4)"))
    else:
        bad("Q12_SHIFT/Q8_SHIFT not found")

    mp = read(os.path.join(DECOMP, "src/bodyprog/world/map.c"))
    i = mp.find("void WorldMap_Draw")
    body = mp[i:i + 2000]
    if "curPosX = Q12_TO_Q8(posX)" in body and "cutPosZ = Q12_TO_Q8(posZ)" in body:
        ok("map.c WorldMap_Draw: curPosX/cutPosZ = Q12_TO_Q8(posX/posZ)")
    else:
        bad("map.c WorldMap_Draw no longer takes the Q12_TO_Q8 form")
    # the FLOOR_TO_STEP + strict-compare consumers
    if "FLOOR_TO_STEP(curPosX - chunkEdgeX, Q8(SUBCHUNK_SIZE))" in mp:
        ok("map.c subcell index = FLOOR_TO_STEP(curPosX - chunkEdgeX, Q8(8))")
    else:
        bad("map.c subcell index form changed")
    if re.search(r"subchunkX > curSubchunkRange->minX", mp):
        ok("map.c per-buffer range compare is STRICT (>)")
    else:
        bad("map.c subchunk range compare changed")
except FileNotFoundError as e:
    print(f"  SKIP  the live decomp is not staged ({e}) — set SH1_DECOMP")

# ---------------------------------------------------------------- check B
print("B. the branch source is one law")
try:
    rnd = read(os.path.join(REPO, "src/sh1_render.c"))
    wat = read(os.path.join(REPO, "src/sh1_water.c"))

    ref = re.search(
        r"camQ8\[0\]\s*=\s*sh_f2i_sat\(floorf\(camPos->x \* 4096\.0f\)\)\s*>>\s*4;", rnd)
    if ref:
        ok("sh1_render.c:389-391 keeps the floor-then-shift reference form")
    else:
        bad("sh1_render.c camera Q8 reference form changed",
            rnd[rnd.find("camQ8[0]"):][:200])

    m = re.search(
        r"int curPosX\s*=\s*(.+?);\s*\n\s*int curPosZ\s*=\s*(.+?);", wat)
    if not m:
        bad("sh1_water.c WorldMap_Draw camera Q8 sites not found")
    else:
        sx, sz = m.group(1).strip(), m.group(2).strip()
        print(f"        curPosX = {sx}")
        print(f"        curPosZ = {sz}")
        good_x = re.search(r"sh_f2i_sat\(floorf\(cam->pos\.x \* 4096\.0f\)\)\s*>>\s*4", sx)
        good_z = re.search(r"sh_f2i_sat\(floorf\(-cam->pos\.z \* 4096\.0f\)\)\s*>>\s*4", sz)
        if good_x and good_z:
            ok("sh1_water.c WorldMap_Draw camera = the same floor-then-shift law")
        else:
            bad("sh1_water.c WorldMap_Draw camera Q8 is NOT the engine law",
                "expected sh_f2i_sat(floorf(cam->pos.x * 4096.0f)) >> 4 / "
                "sh_f2i_sat(floorf(-cam->pos.z * 4096.0f)) >> 4")

    # no round-half-up residue on that camera anywhere in the window path
    hits = re.findall(r"floorf\([^;\n]*?\* (?:256|4096)\.0f \+ 0\.5f\)", wat)
    # the gteAnchorM / anchorQ8 sites round a STORED Q8 integer back out of a
    # float (a float round-trip, where rounding IS correct) — exempt them and
    # the sh_f2i_sat numeric-constant sites; only the CAMERA pos sites matter.
    cam_round = re.findall(r"floorf\(cam->pos\.[xz] \* 256\.0f \+ 0\.5f\)", wat)
    if cam_round:
        bad("round-half-up still on the WorldMap_Draw camera position",
            str(cam_round))
    else:
        ok("no round-half-up on the WorldMap_Draw camera position")
except FileNotFoundError as e:
    bad("branch read", str(e))

# ---------------------------------------------------------------- check C
print("C. the numeric law (floor-then-shift == Q12_TO_Q8; round diverges)")
try:
    import math
    import random
    random.seed(167)
    n = 0
    div = 0
    worst = None
    # camera positions across the engine's world range, plus the exact Q8
    # half-way points where the two forms MUST disagree.
    groups = {
        "the engine's Q12 grid": [i / 4096.0 for i in range(-20000, 20001)],
        "exact Q8 half-way points": [i / 256.0 + 0.5 / 256.0
                                     for i in range(-20000, 20001)],
        "uniform [-300,300] m": [random.uniform(-300.0, 300.0)
                                 for _ in range(20000)],
    }
    sample = []
    for label, samples in groups.items():
        gd = 0
        for pos in samples:
            q12 = math.floor(pos * 4096.0)         # floor on the Q12 grid
            law = q12 >> 4                         # Q12_TO_Q8 (arithmetic)
            old = math.floor(pos * 256.0 + 0.5)    # round-half-up
            sample.append((pos, law, old))
            n += 1
            if old != law:
                div += 1
                gd += 1
                if worst is None:
                    worst = (pos, law, old)
        print(f"        {label}: {gd}/{len(samples)} divergent "
              f"({100.0 * gd / len(samples):.1f}%)")
    print(f"        TOTAL samples={n} old-form divergent={div} "
          f"({100.0 * div / n:.1f}%)")
    if worst:
        print(f"        first divergence: pos={worst[0]:.6f} m "
              f"law(Q12_TO_Q8)={worst[1]} old(round)={worst[2]}")
    if div == 0:
        bad("the round form never diverges — the premise is wrong")
    else:
        ok("the old round form diverges from Q12_TO_Q8 (defect confirmed)")

    # the fix's own exactness: on the Q12 grid the shift is exact
    err = 0
    for i in range(-200000, 200001):
        pos = i / 4096.0
        if (math.floor(pos * 4096.0) >> 4) != (i >> 4):
            err += 1
    if err == 0:
        ok("floor(pos*4096) >> 4 == q12 >> 4 on the whole Q12 grid sweep")
    else:
        bad(f"floor-then-shift disagrees with the macro on {err} Q12 points")
except Exception as e:  # noqa: BLE001
    bad("numeric sweep", repr(e))

print()
if fails:
    print(f"RESULT: {fails} FAIL")
    sys.exit(1)
print("RESULT: ALL PASS")
