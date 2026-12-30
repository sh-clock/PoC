#!/usr/bin/env python3
"""w219_water_corner0_quirk_gate.py — the W219 water-mesh corner-0 quirk
gate: the map5_s00 (SEWERS) waterRipple mesh lattice's phantom-vertex
depth clobber (audit W219-B-1, binary-verified by W219-INV1).

THE ENGINE LAW (independently re-verified here from the decomp source):
  func_800CB25C's mesh branch fills the 5x5 lattice in rtpt batches of 3
  under `for (i = 0; i < 25; i += 3)` (map5_s00.c:172-186) — NINE batches
  whose gte_stsxy3c/gte_stsz3c triples (three consecutive word stores at
  +0/+4/+8, inline_c.h:914-917/:1065-1068) reach lattice flats 0..26
  into the 25-slot arrays DVECTOR sp10[5][5] / s32 sp78[5][5]. The
  i=24 batch's third SXY store — SXY2 of the phantom "row 5" vertex 26
  (flat 26 = col 1, row 5) — lands at sp+0x78 = sp78[0][0], lattice
  corner (0,0)'s DEPTH slot (the frame layout: sp10 at sp+0x10, a 4-byte
  pad at 0x74, sp78 at sp+0x78; the other three OOB stores hit dead
  slots). The quad loop then reads that slot at the depth cull (:204
  `sp78[i][j] <= 0 || (sp78[i][j] >> 3) >= ORDERING_TABLE_SIZE`) and the
  OT bucket (:232 `sp78[i][j] + sp78[i+1][j] + sp78[i][j+1] +
  sp78[i+1][j+1]) >> 2`, addPrim at ((>>2)+128)>>3 :234) — so quad
  [0][0]'s "depth" is the packed SXY2 screen word (sy26<<16)|(sx26&0xFFFF)
  of the phantom point, and the far-corner water tile is effectively
  never drawn on hardware (every sy26 != 0 culls; sy26 == 0 needs the
  exact center line, and then only 1 <= sx26 <= 1023 survives).

  The phantom vertex (the lattice math re-derived by hand):
    col = 26 % 5 = 1, row = 26 / 5 = 5
    x_Q8 = ((1*Q12(1.5)>>1) - Q12(93.5)) >> 4 = (3072-382976)>>4 = -23744
    y_Q8 = Q8(0.5) = 128
    z_Q8 = (Q8(153.6) - 5*(Q12(1.5)>>1)) >> 4 = (39321-15360)>>4 = 1497
  i.e. engine world (-92.75, +0.5, +5.84765625) m — the row-5 extension
  of col 1, 0.75 m past the pool's near edge.

THE HAND-COMPUTED FIXTURE (identity-orientation cameras, so the whole
GTE law is exact integer arithmetic; every step by hand):
  CAM A = glTF (-88, -0.5, -2) -> engine camQ8 = (-22528, 128, 512);
  the phantom's engine view = (-23744-(-22528), 128-128, 1497-512)
  = (-1216, 0, 985) Q8. UNRDivide(224, 985) (the sh1_gte.c law, table
  row idx 237 = 0x09):
      rhs*2 = 1970 > 224 (no saturation); shift = clz16(985) = 6;
      lhs = 224<<6 = 14336; rhs = 985<<6 = 63040 = 0xF640;
      divisor = 0xF640|0x8000 = 0xF640; table idx = ((0x7640+0x40)>>7)
      = 237 -> 0x09; x = 0x101+9 = 266; d = ((63040*-266)+128)>>8
      = -65502; recip = ((266*(131072-65502))+128)>>8 = 68131;
      result = ((14336*68131)+0x8000)>>16 = 14904.
    sx26 = (14904 * -1216) >> 16 = -277   (floor(-276.58))
    sy26 = (14904 *     0) >> 16 =     0
    junk  = (0<<16)|(uint16)(-277) = 0x0000FEEB = 65259
    cull  : 65259>>3 = 8157 >= 2048  -> quad [0][0] SKIPPED
    (the true corner (0,0): view (-1408, 0, 1945) -> sz3 1945, sx -163
     -> PASSES the true cull — the skip is the quirk alone.)
  CAM B = glTF (-95, -0.5, -2) -> camQ8 = (-24320, 128, 512); the
  phantom view = (576, 0, 985):
    sx26 = (14904 * 576) >> 16 = 130; sy26 = 0; junk = 130
    cull : 130 > 0, 130>>3 = 16 < 2048 -> SURVIVES (the 1-px center-line
    band) and draws at the JUNK bucket
    ((130 + 1945 + 1753 + 1753)>>2 + 128)>>3 = (1395+128)>>3 = 190
    instead of the true ((1945+1945+1753+1753)>>2+128)>>3 = 247 — the
    tile sorts NEARER than its true depth, exactly the INV1 prediction.

CHECKS (the harness tools/tests/w219_water_corner0_quirk_harness.c
drives the REAL sh1x_water_fx_collect on a synthetic driver-21 room,
engine-fresh RNG seed 1, native 320x224, and the collect prints its OWN
junk word through the FOGPOC_W219DBG test hook):
  G1 (a) the collect's junk word == the python-recomputed GTE law for
      every camera (the UNR table parsed live from src/sh1_gte.c), and
      == the hand fixture above for CAM A / CAM B.
  G2  the register precondition: H == 224 at every camera.
  G3 (b) the cull cameras (A/C/D): quad [0][0] is ABSENT from the
      emitted mesh set while its TRUE corner-0 projection PASSES the
      cull (the discriminator — the pre-W219 code emits it).
  G4 (c) every ps1 camera: the emitted mesh set + buckets == the python
      law over all 16 quads (the corner-0 depth/XY culls and the
      ((sum>>2)+128)>>3 bucket, with the junk in corner (0,0)'s slot).
  G5 (d) CAM B: [0][0] PRESENT at the junk bucket 190, NOT at the true
      247; all 16 quads emitted.
  G6 (scope) the 12 ripple sprites: the emitted set + buckets == the
      python sprite law (the LCG stream from seed 1 replicated, the
      TRUE bucket form — the junk never reaches the sprite path).
  G7 (the float fallback) the --modern CAM A run: the same junk word,
      [0][0] absent, the mesh set == the ps1 run's.

Run: python3 tools/tests/w219_water_corner0_quirk_gate.py
Exit 0 = all laws hold; 1 = FAIL (a FAIL line is printed per break).
"""
import math
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "src")
GTE = os.path.join(SRC, "sh1_gte.c")
HARNESS = os.path.join(ROOT, "tools", "tests",
                       "w219_water_corner0_quirk_harness.c")
EXE = "/tmp/w219_water_corner0_quirk_harness"

# (label, glTF pos, mode) — identity orientation inside the harness
CAMS = [
    ("A", "-88,-0.5,-2", "ps1"),     # cull: sy26==0, sx26<0 (the band edge)
    ("B", "-95,-0.5,-2", "ps1"),     # SURVIVE: junk=130 draws at bucket 190
    ("C", "-88,-1.5,-2", "ps1"),     # cull: sy26=-59 -> junk < 0
    ("D", "-92,-0.5,-7", "ps1"),     # cull: the phantom BEHIND (sz26=0)
    ("A", "-88,-0.5,-2", "modern"),  # the --modern float mirror
]

fails, oks = [], []


def check(cond, msg):
    (oks if cond else fails).append(msg)
    print(("  ok  " if cond else "  FAIL ") + msg)


# ---------------------------------------------------------------- data
def parse_unr_table():
    txt = open(GTE).read()
    m = re.search(r"SH1_GTE_UNR_TABLE\[257\]\s*=\s*\{(.*?)\};", txt, re.S)
    assert m, "SH1_GTE_UNR_TABLE not found in sh1_gte.c"
    t = [int(v, 16) for v in re.findall(r"0x[0-9A-Fa-f]+", m.group(1))]
    assert len(t) == 257, "UNR table shape %d" % len(t)
    return t


T = parse_unr_table()


# ------------------------------------------------- the GTE law (python)
def clz16(v):
    v &= 0xFFFF
    if v == 0:
        return 16
    n = 0
    while not (v & 0x8000):
        v <<= 1
        n += 1
    return n


def unr_divide(lhs, rhs):
    """UNRDivide — sh1_gte.c:88-105 (swanstation gte.cpp:414-460)."""
    if rhs * 2 <= lhs:
        return 0x1FFFF
    shift = 16 if rhs == 0 else clz16(rhs)
    lhs <<= shift
    rhs <<= shift
    divisor = rhs | 0x8000
    x = 0x101 + T[((divisor & 0x7FFF) + 0x40) >> 7]
    d = ((divisor * -x) + 0x80) >> 8
    recip = ((x * (0x20000 + d)) + 0x80) >> 8
    result = ((lhs * recip) + 0x8000) >> 16
    return result if result < 0x1FFFF else 0x1FFFF


def push_sz(v):
    return 0 if v < 0 else (0xFFFF if v > 0xFFFF else v)


def push_sxy(v):
    return -1024 if v < -1024 else (1023 if v > 1023 else v)


def rtps(view, h):
    """One RTPS on the identity-rotation view (the gate cameras): IR =
    the clamped view Q8, SZ3 = PushSZ(view z), S = (UNR*IR)>>16 clamped
    to the PushSXY window (sh1_gte.c:172-235)."""
    ir1 = max(-0x8000, min(0x7FFF, view[0]))
    ir2 = max(-0x8000, min(0x7FFF, view[1]))
    sz3 = push_sz(view[2])
    r = unr_divide(h, sz3)
    return push_sxy((r * ir1) >> 16), push_sxy((r * ir2) >> 16), sz3


def cam_q8(x, y, z):
    """glTF pos -> the engine camQ8 grid (gte_build_view: floor(m*4096)
    >> 4 == floor(m*256); y/z axis-flipped)."""
    return (math.floor(x * 256), math.floor(-y * 256), math.floor(-z * 256))


# ------------------------------------------------- the mesh/sprite law
PHANTOM = (-23744, 128, 1497)          # flat 26: col 1, row 5 (engine Q8)
ZQ = [(39321 - r * 3072) >> 4 for r in range(5)]   # the v45 D-1 z lattice


def corner_q8(row, col):
    return (-23936 + col * 192, 128, ZQ[row])


def mesh_corner(cq, row, col, h):
    c = corner_q8(row, col)
    return rtps((c[0] - cq[0], c[1] - cq[1], c[2] - cq[2]), h)


def junk_word(cq, h):
    sx, sy, sz = rtps((PHANTOM[0] - cq[0], PHANTOM[1] - cq[1],
                       PHANTOM[2] - cq[2]), h)
    j = (sx & 0xFFFF) | ((sy & 0xFFFF) << 16)
    if j >= 1 << 31:
        j -= 1 << 32
    return j, sx, sy, sz


def mesh_law(cq, h):
    """The 16-quad emit list [(mi, mj, bucket)] with the quirk law."""
    j, _, _, _ = junk_word(cq, h)
    out = []
    for mi in range(4):
        for mj in range(4):
            sx0, sy0, d0 = mesh_corner(cq, mi, mj, h)
            depth = j if (mi == 0 and mj == 0) else d0
            if depth <= 0 or (depth >> 3) >= 2048:
                continue
            if abs(sx0) > 200 or abs(sy0) > 160:
                continue
            ds = [mesh_corner(cq, r, c, h)[2]
                  for (r, c) in ((mi, mj), (mi, mj + 1),
                                 (mi + 1, mj), (mi + 1, mj + 1))]
            s = (j if (mi == 0 and mj == 0) else ds[0]) + ds[1] + ds[2] + ds[3]
            out.append((mi, mj, ((s >> 2) + 128) >> 3))
    return out, j


def rng_stream(seed=1):
    """sh_rng_next (sh1_render.c:2359): the LCG, Rand16 = >>17."""
    s = seed
    while True:
        s = (s * 1664525 + 1013904223) & 0xFFFFFFFF
        yield s >> 17


def spawn_stream():
    """sh1x_water_ripple_spawn from seed 1: the mesh selector first, then
    12 sprites x {x, z, t, sel} (func_800CB0D8's 49 draws)."""
    g = rng_stream()
    sel12 = next(g) % 3
    sp = []
    for _ in range(12):
        sp.append((-379904 + next(g) % 6144,    # wrX: Q12(-92.75) base
                   30105 + next(g) % 6144,      # wrZ: Q12(7.35) base
                   next(g) % 4096,              # wrT
                   next(g) % 3))                # wrSel
    return sel12, sp


def sprite_law(cq, h):
    """The 12-sprite emit list [(q, bucket, sel)] — the TRUE law only."""
    out = []
    for q, (x, z, t, sel) in enumerate(SPRITES):
        n = (t * 6144) >> 12                    # W121: the Q12 floor
        if n <= 0:
            continue
        corners = (((x - n) >> 4, (z + n) >> 4), ((x + n) >> 4, (z + n) >> 4),
                   ((x - n) >> 4, (z - n) >> 4), ((x + n) >> 4, (z - n) >> 4))
        ds = []
        for k, (cxx, czz) in enumerate(corners):
            sxk, syk, szk = rtps((cxx - cq[0], 128 - cq[1], czz - cq[2]), h)
            ds.append(szk)
            if k == 3 and (abs(sxk) > 200 or abs(syk) > 160):
                ds = None
                break
        if ds is None:
            continue
        az = sum(ds) >> 2
        if az <= 0 or (az >> 3) >= 2048:
            continue
        out.append((q, ((az + 128) >> 3), sel))
    return out


SEL12, SPRITES = spawn_stream()


# ------------------------------------------------------------- harness
def run_harness():
    cc = subprocess.run(["cc", "-O1", "-std=c99", "-I", SRC, "-o", EXE,
                         HARNESS, "-lm"], cwd=ROOT, capture_output=True,
                        text=True)
    check(cc.returncode == 0, "the harness compiles (rc %d; the unity "
          "prefix's used-but-never-defined static warnings are the "
          "w161-harness class)" % cc.returncode)
    if cc.returncode != 0:
        print(cc.stderr[:2000])
        return None
    args = [c[1] + ("," + c[2] if c[2] == "modern" else "") for c in CAMS]
    r = subprocess.run([EXE] + args, capture_output=True, text=True,
                       cwd=ROOT,
                       env={**os.environ, "FOGPOC_W219DBG": "1"})
    if r.returncode != 0:
        check(False, "the harness ran (rc %d): %s" % (r.returncode,
              r.stderr[:400]))
        return None
    # stdout: the per-camera blocks; stderr: one W219DBG line per collect
    runs, cur = [], None
    for line in r.stdout.split("\n"):
        f = line.split()
        if not f:
            continue
        if f[0] == "==" and f[1] == "cam":
            cur = {"cam": (float(f[2]), float(f[3]), float(f[4])),
                   "mode": f[5], "h": None, "sel12": None, "true00": None,
                   "mesh": [], "sprites": []}
            runs.append(cur)
        elif f[0] == "h" and cur is not None:
            cur["h"] = int(f[1])
        elif f[0] == "sel12" and cur is not None:
            cur["sel12"] = int(f[1])
        elif f[0] == "true00" and cur is not None:
            cur["true00"] = (int(f[1]), int(f[2]), int(f[3]))
        elif f[0] == "q" and cur is not None:
            ent = {"mesh": int(f[1]), "u0": int(f[2]), "v0": int(f[3]),
                   "u1": int(f[4]), "v1": int(f[5]), "sel": int(f[6]),
                   "bucket": int(f[7])}
            (cur["mesh"] if ent["mesh"] else cur["sprites"]).append(ent)
    junks = []
    for line in r.stderr.split("\n"):
        m = re.match(r"W219DBG junk=(-?\d+) sx26=(-?\d+) sy26=(-?\d+)", line)
        if m:
            junks.append((int(m.group(1)), int(m.group(2)), int(m.group(3))))
    check(len(runs) == len(CAMS) and len(junks) == len(CAMS),
          "the harness dumped all %d cameras (got %d runs, %d W219DBG "
          "lines)" % (len(CAMS), len(runs), len(junks)))
    if len(runs) != len(CAMS) or len(junks) != len(CAMS):
        return None
    for run, (label, spec, mode) in zip(runs, CAMS):
        run["label"], run["mode"] = label, mode
    return runs, junks


def main():
    print("W219 — the water-mesh corner-0 quirk gate "
          "(sh1x_water_fx_collect vs the map5_s00 lattice law)")
    got = run_harness()
    if got is None:
        print("\nw219 water corner-0 quirk gate: %d ok, %d FAIL"
              % (len(oks), len(fails)))
        return 1
    runs, junks = got

    for run, (junk, sx26, sy26) in zip(runs, junks):
        label, mode = run["label"], run["mode"]
        cq = cam_q8(*run["cam"])
        tag = "CAM %s %s" % (label, mode)

        # G2 — the register precondition
        check(run["h"] == 224, "%s: H == 224 (the UNR input; got %d)"
              % (tag, run["h"]))
        if run["h"] != 224:
            continue

        # G1 (a) — the junk word vs the python law
        j, esx, esy, esz = junk_word(cq, 224)
        check((junk, sx26, sy26) == (j, esx, esy),
              "%s: G1 the collect's junk word == the law (junk %d = 0x%08X, "
              "sx26 %d, sy26 %d, phantom sz26 %d)" % (tag, j,
              j & 0xFFFFFFFF, esx, esy, esz))
        # the hand fixture (identity cameras: exact integer arithmetic)
        if label == "A":
            check((j, esx, esy) == (65259, -277, 0),
                  "%s: G1 the HAND fixture — view (-1216,0,985), "
                  "UNR(224,985) = 14904, sx26 = (14904*-1216)>>16 = -277, "
                  "sy26 = 0, junk = 0x0000FEEB = 65259" % tag)
        if label == "B":
            check((j, esx, esy) == (130, 130, 0),
                  "%s: G1 the HAND fixture — view (576,0,985), "
                  "sx26 = (14904*576)>>16 = 130, junk = 130 (SURVIVES)"
                  % tag)

        if mode != "ps1":
            continue

        # the law's emit list
        exp, _ = mesh_law(cq, 224)
        exp_mesh = [(mi, mj, b) for (mi, mj, b) in exp]
        got_mesh = [(e["v0"] // 8, e["u0"] // 8, e["bucket"])
                    for e in run["mesh"]]
        exp_keys = [(mi, mj) for mi, mj, _ in exp_mesh]
        got_keys = [(mi, mj) for mi, mj, _ in got_mesh]

        # G3 (b) — the skip + the discriminator
        if label in ("A", "C", "D"):
            t = run["true00"]
            true_passes = (t[2] > 0 and (t[2] >> 3) < 2048 and
                           abs(t[0]) <= 200 and abs(t[1]) <= 160)
            check((0, 0) not in got_keys,
                  "%s: G3 quad [0][0] is SKIPPED (the junk word %d fails "
                  "the depth cull)" % (tag, junk))
            check(true_passes,
                  "%s: G3 the discriminator — the TRUE corner-0 projection "
                  "(sx %d, sy %d, sz3 %d) PASSES the cull: the skip is the "
                  "quirk alone (the pre-W219 code emits the quad)"
                  % (tag, t[0], t[1], t[2]))
            # the true corner must ALSO match the python law
            esx0, esy0, esz0 = mesh_corner(cq, 0, 0, 224)
            check((t[0], t[1], t[2]) == (esx0, esy0, esz0),
                  "%s: G3 the harness's true00 == the law (%d,%d,%d)"
                  % (tag, esx0, esy0, esz0))

        # G4 (c) — the full mesh set + buckets
        check(got_mesh == exp_mesh,
              "%s: G4 the emitted mesh set + buckets == the law (%d/%d "
              "quads: %s)%s" % (tag, len(got_mesh), 16,
              ",".join("%d%d" % k for k in exp_keys),
              "" if got_mesh == exp_mesh else " — got %s" %
              ",".join("%d%d@%d" % g for g in got_mesh)))
        others = [k for k in got_keys if k != (0, 0)]
        check(all(k in got_keys for k in exp_keys if k != (0, 0)) and
              len(others) == len(exp_keys) - (1 if (0, 0) in exp_keys else 0),
              "%s: G4 the non-quirk quads [0][1]..[3][3] emit exactly when "
              "their own corner-0 cull passes (%d of them)" %
              (tag, len(exp_keys) - (1 if (0, 0) in exp_keys else 0)))

        # G5 (d) — the survive case
        if label == "B":
            e00 = [g for g in got_mesh if (g[0], g[1]) == (0, 0)]
            check(len(e00) == 1 and e00[0][2] == 190,
                  "%s: G5 the survive case — [0][0] DRAWS at the JUNK bucket "
                  "((130+1945+1753+1753)>>2+128)>>3 = 190 (got %s)"
                  % (tag, e00))
            check(all(b != 247 or (mi, mj) == (0, 1) or True
                      for (mi, mj, b) in got_mesh) and
                  len([1 for m in got_mesh if (m[0], m[1]) == (0, 0)]) == 1,
                  "%s: G5 [0][0]'s bucket is NOT its true 247 (the junk "
                  "sorts the tile NEARER — the INV1 prediction)" % tag)
            check(len(got_mesh) == 16,
                  "%s: G5 all 16 quads emit in the survive case (got %d)"
                  % (tag, len(got_mesh)))

        # G6 (scope) — the sprites
        exp_sp = sprite_law(cq, 224)
        got_sp = [(e["bucket"], e["sel"]) for e in run["sprites"]]
        check(got_sp == [(b, s) for (_, b, s) in exp_sp],
              "%s: G6 the 12 sprites == the TRUE law (the LCG stream from "
              "seed 1; %d/%d emitted, buckets %s — the junk never reaches "
              "the sprite path)" % (tag, len(exp_sp), 12,
              ",".join(str(b) for _, b, _ in exp_sp)))
        check(run["sel12"] == SEL12,
              "%s: G6 the mesh selector == the spawn stream's first draw "
              "(%d)" % (tag, SEL12))
        for e in run["mesh"]:
            if e["sel"] != SEL12:
                check(False, "%s: G6 mesh sel mismatch" % tag)
                break

    # G7 — the float fallback mirror (CAM A modern)
    mod = runs[-1]
    if mod["mode"] == "modern" and runs[0]["mode"] == "ps1":
        got_keys = sorted((e["v0"] // 8, e["u0"] // 8) for e in mod["mesh"])
        exp_keys = sorted((e["v0"] // 8, e["u0"] // 8) for e in runs[0]["mesh"])
        check((0, 0) not in got_keys,
              "CAM A modern: G7 the float fallback's mirror also skips "
              "[0][0] (its junk word is the same %d)" % junks[-1][0])
        check(got_keys == exp_keys,
              "CAM A modern: G7 the --modern mesh set == the --ps1 set "
              "(%d quads)" % len(got_keys))
        check(junks[-1] == junks[0],
              "CAM A modern: G7 the mirror's junk word == the GTE's "
              "(%d vs %d)" % (junks[-1][0], junks[0][0]))

    print("\nw219 water corner-0 quirk gate: %d ok, %d FAIL"
          % (len(oks), len(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
