#!/usr/bin/env python3
"""w198_water_dte_gate.py — the W198 water DTE gate: the DR_WAVE live-tile
composite's two-pass dither law (audit W198-D finding F1).

THE ENGINE LAW (independently re-verified, decomp ae9ba34f3 +
swanstation c79458aa):
  func_8008E5B4 (lens_flare.c:530-613) composites the 32x32 live water
  tile through the GPU: DR_OFFSET/DR_AREA redirect drawing into the VRAM
  write area D_800AFDA4 {832,224,32,32} (lens_flare.c:541), then TWO
  POLY_FT4s (setPolyFT4 :567-568, prim setRGBC0(128,128,128) :564-565,
  tpage 45 = TPX 13 / ABR-1 ADDITIVE :571-572, clut WATER_CLUT(224,0)
  :583-584): poly[0] OPAQUE (v window (ctr>>1)&0x1F..+31) drawn FIRST,
  poly[1] SEMI (setSemiTrans :569; u window ((ctr+1)>>2)&0x1F..+31,
  v 8..39) ADDITIVE on top (the AddPrim head-insert chain :606-610 ->
  OT order offset -> area -> poly[0] -> poly[1] -> env).  Both are
  textured non-raw polygons under the engine's dtd=1 (GsInitGraph2
  dith=1, draw.c:38; every SetDrawMode site passes dtd=1) =>
  IsDitheringEnabled (swanstation gpu_types.h:88-93) => dithered:

    pass 0 (opaque):  B5 = s_dither_lut[y&3][x&3][(tA5*prim8)>>4]
                          = clamp5(((tA5*8) + D)>>3)             [stored]
    pass 1 (additive): F5 = clamp5(((tB5*8) + D)>>3)   [the dither hits
                       the FOREGROUND INPUT ONLY — gpu_sw_backend.cpp:
                       133-139]; S5 = min(31, B5 + F5)  [ABR-1, blargg
                       BackgroundPlusForeground :170-178]; the blended
                       value is stored VERBATIM (:216) — no 2nd dither.

  s_dither_lut[i][j][v] = clamp5((v + DITHER_MATRIX[i][j]) >> 3)
  (gpu_sw_backend.cpp:60-77); DITHER_MATRIX (gpu_types.h:207-210) is
  byte-identical to the PoC's DITHER4 (sh1_raster.c:290-295), and the
  PoC's quantize8((t5*prim8)>>4, 1, x, y) >> 3 is that exact LUT entry.
  With prim 128 the index is t5*8, so DQ(t) = t-1 on the 8 negative
  matrix cells (clamped at 0), t on the other 8.  The dither indices
  are the DEST texel coords; the write-area origin (832,224) is
  4-aligned so the tile's (x,y) give the same (x&3,y&3).

CHECKS (the harness tools/tests/w198_water_dte_harness.c drives the
REAL fx_water_tile_update on the embedded DR_WAVE defaults):
  G1  the full 32x32 tile == the python-recomputed law tile, both the
      5-bit view (g_waterTile15) and the 8-bit view (g_waterTileRGB),
      for a spread of ctr values (the exact-expected fixture).
  G2  (a) the NEGATIVE-matrix cells carry the -1 class vs the
      undithered (old-law) expectation: S == min(31, (tA-nA)+(tB-nB))
      with nX = 1 iff D<0 and tX >= 1 — the -2/-1/0 delta class, and
      the tile IS strictly darker than the undithered composite on
      those cells (count > 0 for every ctr).
  G3  (b) the POSITIVE/zero cells match the undithered expectation
      exactly (S == min(31, tA+tB)) — the identity half of the law.
  G4  the hand-computed fixture: literal expected texels derived by
      hand from the embedded data (the WATER_CLUT grayscale ramp
      {0,5,8,11,12,14} + the DR_WAVE nibble indices), independent of
      the G1/G2 law code path.
  G5  the discriminator: the dumped tile != the undithered old-law
      tile (the v32..v45 raw tA+tB form) — the OLD code fails G1/G2/G5.

Run: python3 tools/tests/w198_water_dte_gate.py
Exit 0 = all laws hold; 1 = FAIL (a FAIL line is printed per break).
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "src")
DATA = os.path.join(SRC, "dr_wave_data.h")
HARNESS = os.path.join(ROOT, "tools", "tests", "w198_water_dte_harness.c")
EXE = "/tmp/w198_water_dte_harness"
CTRS = [0, 1, 2, 3, 4, 5, 7, 9, 16, 17, 31, 32, 33, 63, 64, 100, 127, 255,
        511, 1000, 4095, 123456]

fails, oks = [], []


def check(cond, msg):
    (oks if cond else fails).append(msg)
    print(("  ok  " if cond else "  FAIL ") + msg)


# ---------------------------------------------------------------- data
def parse_dr_wave():
    txt = open(DATA).read()
    m = re.search(r"g_drWaveIdx\[64\]\[128\]\s*=\s*\{(.*?)\n\};", txt, re.S)
    assert m, "g_drWaveIdx not found in dr_wave_data.h"
    idx = [[int(v) for v in re.findall(r"-?\d+", row)]
           for row in re.findall(r"\{([^{}]*)\}", m.group(1))]
    assert len(idx) == 64 and all(len(r) == 128 for r in idx), \
        "g_drWaveIdx shape %dx%s" % (len(idx), [len(r) for r in idx[:3]])
    m = re.search(r"g_drWaveClut\[2\]\[16\]\s*=\s*\{(.*?)\n\};", txt, re.S)
    assert m, "g_drWaveClut not found in dr_wave_data.h"
    rows = re.findall(r"\{([^{}]*)\}", m.group(1))
    clut = [[int(v, 16) for v in re.findall(r"0x[0-9A-Fa-f]+", row)]
            for row in rows]
    assert len(clut) == 2 and all(len(r) == 16 for r in clut), \
        "g_drWaveClut shape %r" % [len(r) for r in clut]
    return idx, clut


IDX, CLUT = parse_dr_wave()

# swanstation DITHER_MATRIX (gpu_types.h:207-210) == the PoC DITHER4
DITHER = [[-4, 0, -3, 1],
          [2, -2, 3, -1],
          [-3, 1, -4, 0],
          [3, -1, 2, -2]]
NEG = [[1 if DITHER[i][j] < 0 else 0 for j in range(4)] for i in range(4)]


def dq(t, x, y):
    """One DTE store pass: s_dither_lut[y&3][x&3][(t5*128)>>4] (prim 128)."""
    v = (t * 128) >> 4                      # the swanstation LUT index
    d = (v + DITHER[y & 3][x & 3]) >> 3     # clamp5((v + D) >> 3)
    return 0 if d < 0 else (31 if d > 31 else d)


def dq_class(t, x, y):
    """The algebraic identity for prim 128: t-1 on negative cells."""
    return t - 1 if (NEG[y & 3][x & 3] and t >= 1) else t


def tile_law(ctr):
    """The full 32x32 expected tile: 32 rows x 32 (r,g,b) 5-bit triples."""
    vA = (ctr >> 1) & 0x1F
    uB = ((ctr + 1) >> 2) & 0x1F
    out = []
    for y in range(32):
        row = []
        for x in range(32):
            cA = CLUT[0][IDX[vA + y][x]]
            cB = CLUT[0][IDX[8 + y][uB + x]]
            px = []
            for ch in range(3):
                tA = (cA >> (5 * ch)) & 31
                tB = (cB >> (5 * ch)) & 31
                s = dq(tA, x, y) + dq(tB, x, y)
                px.append(31 if s > 31 else s)
            row.append(tuple(px))
        out.append(row)
    return out


def tile_old(ctr):
    """The OLD (pre-W198) law: raw clamp31(tA + tB), no dither."""
    vA = (ctr >> 1) & 0x1F
    uB = ((ctr + 1) >> 2) & 0x1F
    out = []
    for y in range(32):
        row = []
        for x in range(32):
            cA = CLUT[0][IDX[vA + y][x]]
            cB = CLUT[0][IDX[8 + y][uB + x]]
            px = []
            for ch in range(3):
                tA = (cA >> (5 * ch)) & 31
                tB = (cB >> (5 * ch)) & 31
                s = tA + tB
                px.append(31 if s > 31 else s)
            row.append(tuple(px))
        out.append(row)
    return out


def expand5(v):
    return (v << 3) | (v >> 2)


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
    r = subprocess.run([EXE] + [str(c) for c in CTRS], capture_output=True,
                       text=True, cwd=ROOT)
    if r.returncode != 0:
        check(False, "the harness ran (rc %d): %s" % (r.returncode,
              r.stderr[:400]))
        return None
    tiles = {}
    cur = None
    view = None
    for line in r.stdout.split("\n"):
        if line.startswith("== ctr "):
            cur = int(line[7:])
            tiles[cur] = {"15": [], "8": []}
            view = None
        elif line.startswith("15 "):
            view = "15"
            tiles[cur][view].append(
                [tuple(int(v) for v in t.split(","))
                 for t in line[3:].split()])
        elif line.startswith("8 "):
            view = "8"
            tiles[cur][view].append(
                [tuple(int(v) for v in t.split(","))
                 for t in line[2:].split()])
    ok = all(len(tiles[c][v]) == 32 and all(len(r) == 32 for r in tiles[c][v])
             for c in CTRS for v in ("15", "8"))
    check(ok and all(c in tiles for c in CTRS),
          "the harness dumped the full 32x32 tile for all %d ctr values"
          % len(CTRS))
    return tiles if ok else None


def main():
    print("W198 — the DR_WAVE live-tile DTE gate "
          "(fx_water_tile_update vs the GPU two-pass law)")
    tiles = run_harness()
    if tiles is None:
        print("\nw198 water DTE gate: %d ok, %d FAIL" % (len(oks), len(fails)))
        return 1

    # G1 — the exact expected tile (the law, python-recomputed)
    g1_bad = []
    for c in CTRS:
        exp = tile_law(c)
        got = tiles[c]["15"]
        if got != exp:
            for y in range(32):
                for x in range(32):
                    if got[y][x] != exp[y][x]:
                        g1_bad.append("ctr %d (%d,%d): got %s want %s"
                                      % (c, x, y, got[y][x], exp[y][x]))
        exp8 = [[tuple(expand5(v) for v in px) for px in row] for row in exp]
        got8 = tiles[c]["8"]
        if got8 != exp8:
            g1_bad.append("ctr %d: the 8-bit view diverges" % c)
    check(not g1_bad, "G1 the full 32x32 tile == the two-pass DTE law "
          "(5-bit + 8-bit views, %d ctr values)%s"
          % (len(CTRS), "" if not g1_bad else " — e.g. " + g1_bad[0]))

    # G2 — (a) the negative cells carry the -1 class vs the UNDITHERED
    # expectation (independent algebraic form: nX = 1 iff D<0 and tX>=1)
    g2_bad, darker, per_ctr_darker = [], 0, {c: 0 for c in CTRS}
    for c in CTRS:
        vA = (c >> 1) & 0x1F
        uB = ((c + 1) >> 2) & 0x1F
        for y in range(32):
            for x in range(32):
                cA = CLUT[0][IDX[vA + y][x]]
                cB = CLUT[0][IDX[8 + y][uB + x]]
                for ch in range(3):
                    tA = (cA >> (5 * ch)) & 31
                    tB = (cB >> (5 * ch)) & 31
                    if not NEG[y & 3][x & 3]:
                        continue
                    nA = 1 if tA >= 1 else 0
                    nB = 1 if tB >= 1 else 0
                    exp = dq_class(tA, x, y) + dq_class(tB, x, y)
                    exp = 31 if exp > 31 else exp
                    old = 31 if tA + tB > 31 else tA + tB
                    got = tiles[c]["15"][y][x][ch]
                    if got != exp:
                        g2_bad.append("ctr %d (%d,%d) ch%d: got %d want "
                                      "%d (class min(31,(tA-%d)+(tB-%d)))"
                                      % (c, x, y, ch, got, exp, nA, nB))
                    if got < old:
                        darker += 1
                        per_ctr_darker[c] += 1
    check(not g2_bad, "G2 (a) the NEGATIVE-matrix cells carry the -1 "
          "class vs the undithered expectation (min(31,(tA-nA)+(tB-nB))), "
          "%d ctr values%s" % (len(CTRS), "" if not g2_bad
                               else " — e.g. " + g2_bad[0]))
    check(darker > 0, "G2 (a+) the dithered tile is strictly darker than "
          "the undithered composite on the negative cells (%d strict "
          "channel-deltas across the ctr sweep)" % darker)
    # every ctr must show the class (the DITHER4 pattern is 4-periodic;
    # the 32x32 tile always covers all 16 cells)
    check(all(per_ctr_darker[c] > 0 for c in CTRS),
          "G2 (a++) every ctr in the sweep shows at least one strict "
          "negative-cell delta (the dither is always live; min %d, max %d "
          "deltas per ctr)" % (min(per_ctr_darker.values()),
                               max(per_ctr_darker.values())))

    # G3 — (b) the positive/zero cells match the undithered expectation
    g3_bad = []
    for c in CTRS:
        old = tile_old(c)
        for y in range(32):
            for x in range(32):
                if NEG[y & 3][x & 3]:
                    continue
                if tiles[c]["15"][y][x] != old[y][x]:
                    g3_bad.append("ctr %d (%d,%d): got %s want %s (undithered)"
                                  % (c, x, y, tiles[c]["15"][y][x], old[y][x]))
    check(not g3_bad, "G3 (b) the POSITIVE/zero cells match the undithered "
          "expectation exactly (D>=0 => DQ(t)=t), %d ctr values%s"
          % (len(CTRS), "" if not g3_bad else " — e.g. " + g3_bad[0]))

    # G4 — the hand-computed fixture (derived by hand from the embedded
    # data; WATER_CLUT row 0 is the grayscale ramp
    #   idx 0->0 1->5 2->8 3->11 4->12 5->14 (0x8000/0x94A5/0xA108/
    #   0xAD6B/0xB18C/0xB9CE; 6..15 -> 0x8000 black)
    # and the DR_WAVE rows are dr_wave_data.h lines 11..74.  ctr=0 =>
    # vA=0, uB=0; ctr=9 => vA=4, uB=2.  DITHER[0][0]=-4, [0][1]=0,
    # [0][2]=-3, [0][3]=+1, [1][0]=+2, [1][1]=-2, [1][3]=-1, [2][2]=-4,
    # [3][1]=-1.
    HAND = {
        0: {
            (0, 0): 7,    # D=-4: tA=idx[0][0]=0->0 (clamp), tB=idx[8][0]=2->8-1; 0+7
            (1, 0): 13,   # D= 0: tA=idx[0][1]=1->5,       tB=idx[8][1]=2->8;   5+8
            (0, 1): 16,   # D=+2: tA=idx[1][0]=2->8,       tB=idx[9][0]=2->8;   8+8
            (2, 2): 14,   # D=-4: tA=idx[2][2]=1->5-1,     tB=idx[10][2]=3->11-1; 4+10
            (3, 1): 10,   # D=-1: tA=idx[1][3]=0->0,       tB=idx[9][3]=3->11-1; 0+10
            (5, 3): 4,    # D=-1: tA=idx[3][5]=0->0,       tB=idx[11][5]=1->5-1;  0+4
        },
        9: {
            (0, 0): 17,   # D=-4: tA=idx[4][0]=2->8-1,     tB=idx[8][2]=3->11-1; 7+10
            (1, 1): 17,   # D=-2: tA=idx[5][1]=2->8-1,     tB=idx[9][3]=3->11-1; 7+10
            (2, 0): 17,   # D=-3: tA=idx[4][2]=2->8-1,     tB=idx[8][4]=3->11-1; 7+10
            (3, 0): 19,   # D=+1: tA=idx[4][3]=2->8,       tB=idx[8][5]=3->11;   8+11
        },
    }
    g4_bad = []
    for c, fixture in HAND.items():
        for (x, y), want in fixture.items():
            got = tiles[c]["15"][y][x]
            if got != (want, want, want):
                g4_bad.append("ctr %d (%d,%d): got %s want (%d,%d,%d)"
                              % (c, x, y, got, want, want, want))
            if tiles[c]["8"][y][x] != (expand5(want),) * 3:
                g4_bad.append("ctr %d (%d,%d): the 8-bit view got %s want %s"
                              % (c, x, y, tiles[c]["8"][y][x],
                                 (expand5(want),) * 3))
    check(not g4_bad, "G4 the hand-computed fixture (ctr 0 + ctr 9, the "
          "WATER_CLUT ramp + DR_WAVE indices derived by hand)%s"
          % ("" if not g4_bad else " — e.g. " + g4_bad[0]))

    # G5 — the discriminator: the dumped tile is NOT the old-law tile
    diff_ctrs = [c for c in CTRS if tiles[c]["15"] != tile_old(c)]
    check(len(diff_ctrs) == len(CTRS),
          "G5 the discriminator: the composite differs from the OLD raw "
          "clamp31(tA+tB) law on every ctr (%d/%d ctr values differ — the "
          "old code fails this gate here)" % (len(diff_ctrs), len(CTRS)))

    print("\nw198 water DTE gate: %d ok, %d FAIL" % (len(oks), len(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
