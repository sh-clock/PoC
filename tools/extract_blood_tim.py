#!/usr/bin/env python3
"""extract_blood_tim.py — the BLOOD family's effect sheet regions, emitted as
a C header (blood_bld_data.h) for embedding into fog_poc. Mirrors
extract_drool_tim.py / extract_smoke_tim.py (the same BLD.TIM reader).

Ground truth (silent-hill-decomp, read in full — env_effects.c):
  - The blood family (the SPLASH func_8005F6B0 :782-1089, the SPRAY draw
    func_80060044 :1091-1415, the SPLAT draw func_800611C0 :1417-1780+, the
    POOL spawn func_800625F4 :1861-1882 and its draw func_80062708
    :1884-2119) draws THREE prim forms, all from the SAME shared effects
    atlas (the packed UV/tpage/clut stores decoded):
      spray (func_80060044, :1265-1277 + :1337-1364)  u = (field_0&7 + 2)
          << 5 .. +0x1F (64..223 — the spawn's cell table gives (field_0&7)
          +2 = 2..6, the :924-931 draw), v = MIN(age/327, 7) << 5 .. +0x1F
          (0..255), clut (color << 6) | 0x13 -> VRAM (304, color),
          color = the func_8005F55C remap 0..9; the lit pass draws FOUR
          stacked quads — [0] tpage 0x2B (43: page 11 x 704, ABR-1 = B+F),
          [1]/[2] tpage 0x4B (75: the same page, ABR-2 = B-F), [3] tpage
          0x2B (the lit quad pair [0]/[3] ABR-1 + [1]/[2] ABR-2).
      splat (func_800611C0, :1595-1601 + :1727-1745)  u = (!(field_0 & 8))
          << 5 .. +0x1F (0..63), v = (field_B == 3 ? 224 : MIN(age/408, 7)
          << 5) .. +0x1F (0..255), the SAME clut (304, color) / the tpage
          0x2B(ABR-1)+0x4B(ABR-2) pair (the 3-quad lit emission).
      pool (func_80062708, :2044-2063)  u = 224 + j*8 .. +7 (224..255),
          v = field_B*32 + i*8 .. +7 (field_B = Rng(0,3) at the type-4
          spawn -> v 0..127; the type-3 death spray (func_800622B8:1852)
          writes Rng(4,7) — rows 4..7, v 128..255 — whose bit 2 is the
          2.5 s shrink-timer flag consumed invisibly before the first
          draw (:1912-1922), so the DRAWN rows are 0..3; the extracted
          region carries all 256 rows), i/j = the 4x4 growing-grid walk;
          the lit 3-quad
          emission clamps [0]/[2] to clut 147 = (304, 2) tpage 43 (ABR-1)
          and [1] to (color << 6) | 0x13 tpage 0x4B (ABR-2).
  - WHICH sheet lives there: BLD.TIM — the engine's COMMON effect sheet,
    loaded ONCE at the Konami logo boot into D_800A9084 (b_konami.c:43 ->
    Map_EffectTexturesLoad(NO_VALUE), env_effects.c:125-128; D_800A9084
    (screen/data.c:112, NTSC) = { tPage {0, 11}, u 0, v 0, clutX 304, clutY
    0 } -> Fs_QueuePostLoadTim (fs_queue.c:651-661) relocates the image to
    VRAM (704, 0) tpage 11 4bpp and the 16-row CLUT block to (304..319,
    0..15)). The blood reads u 0..191 + 224..255 of that page (the drool
    family's splat shares u 0..63 but at CLUT row 1; the smoke reads
    u 224..255 v 160..255 row 4; the waterRipple sel tiles read
    u 224..255 v 160..255) with CLUT rows 0..9 (the func_8005F55C remap
    range). There is NO blood-specific TIM: the page is resident in EVERY
    map (BLOOD.TIM is the MAP4_S05 ACID family's own sheet — a DIFFERENT
    upload at VRAM (832,0) tpage 13, acid_tim_data.h; the blood's own
    sheet is the boot atlas).
  - The map headers bind the blood family through the GLOBAL particle
    buffer (g_Particle_Buffer, particle.c:43) + the bloodSplats array
    (g_Particle_BloodSplats, :44) — the cutscene drivers call
    func_8005F6B0 / func_800625F4 directly (map6_s04_2.c:3903, map7_s03_3.c
    :6470, map3_s00_2.c:163-165, map5_s02_2.c:650/:781); there is no
    per-map header registration (the dispatch func_8005E89C's cases 1/2/
    3/4 are the built-in drawers, env_effects.c:565-586).

Modes:
  1. VERBATIM (default): python3 tools/extract_blood_tim.py [BLD.TIM]
     [src/blood_bld_data.h] decodes input/BLD.TIM (the repo's base rip,
     md5 cdf7c0793a92bf90ccbf29e8315b1a2f — 4bpp, 256x256 texels, a 16x16
     CLUT) into
        g_bloodSprayIdx[256][160]  (the spray region u 64..223, v 0..255)
        g_bloodSplatIdx[256][64]   (the splat region u 0..63, v 0..255)
        g_bloodPoolIdx[256][32]    (the pool region u 224..255, v 0..255)
        g_bloodMuzzleIdx[32][32]   (the muzzle region u 224..255, v 128..159
                                     — the type-15..19 flash's 32x32 cell,
                                     the pool rows 128..159)
        g_bloodBldClut[16][16]     (ALL the CLUT rows (304, 0..15) — the
                                     shared boot CLUT block: the
                                     spray/splat prims address the
                                     func_8005F55C REMAP of arg3 (the
                                     remap runs BEFORE the store,
                                     env_effects.c:805 → :934/:1073;
                                     AMUSE1's USA (…,9,15) remaps
                                     15→0, so the corpus reads row 0
                                     — rows 10..15 are the harmless
                                     superset), the pool's ABR-2 pass
                                     the same remap 0..9, the lit
                                     [0]/[2] pair row 2 = clut 147)
     (low nibble = even u, TimFile packing; the region index is the prim's
     own page-local u minus the region's u origin, the drool convention).
  2. FALLBACK (a missing/unparseable TIM): a DOCUMENTED procedural stand-in
     with the same layout (round spray blobs + splat stains that dry
     row-ward + a 4x4-cell pool lattice, the red ramp of rows 0..9), so the
     blood driver's motion and blending can be exercised before a real rip
     is available. It is NOT the game art (W102 A1-F6: there is no
     SH1X.bloodTex EXTRAs override — the compiled-in VERBATIM sheets are
     the engine content, the drool contract).

Output safety (W89-b, the smoke extractor's discipline): with NO explicit out
path, the FALLBACK sheet goes to stdout — it must NEVER overwrite the
checked-in VERBATIM header in place. An explicit out path (arg 2) is the
user's instruction and always wins — except the A2 refuse-guard (W89-b
arbitration): an out path equal to the INPUT TIM is refused, and the
implicit VERBATIM default only writes when the checked-in header exists at
that path. All status lines go to stderr (A1).
"""

import hashlib
import logging
import os
import struct
import sys

log = logging.getLogger("extract_blood_tim")

# the addressed regions, page-relative (the prim's own u/v)
SPRAY_U, SPRAY_W, SPRAY_H = 64, 160, 256    # u 64..223, v 0..255 (cells 2..6:
# the spawn's field_C.s_1.field_0 = Rng(0,2)+Rng(0,7)*8 gives cells 2..4
# AND Rng(3,4)+Rng(0,1)*8 gives cells 5..6 — c[0]=4/12 -> (v&7)+2 = 6
# -> u 192..223, REAL content in the rip (verified: 8024 nonzero
# texels in u 192..223), the drawer's u = ((field_0&7)+2)<<5 ..+0x1F)
SPLAT_U, SPLAT_W, SPLAT_H = 0, 64, 256      # u 0..63,   v 0..255
# W233 (family 3, the death-spray correction): the pool region extends to
# v 0..255. The type-3 spawn (func_800622B8:1852) writes field_B =
# Rng_GenerateUInt(4, 7) — the sheet ROWS 4..7, v 128..255 — where bit 2
# is the pool drawer's 2.5 s shrink-timer flag (func_80062708:1912-1922:
# field_B & (1<<2) -> NO draw while the age ramps to Q12(2.5), then
# field_B -= 4 -> rows 0..3 for the drawn life). The DRAW therefore never
# reads v 128..255 (the decomp's own flow — the old "rows 4..7 are drawn"
# reading was wrong); the region is carried to the full 256 anyway so the
# extractor covers every row the spawn law ADDRESSES (the verbatim superset,
# and the twin region the type-15..19 muzzle flash reads: u 224..255,
# v 128..159 = these very rows, func_80063A50:2457-2463).
POOL_U,  POOL_W,  POOL_H = 224, 32, 256      # u 224..255, v 0..255
# W233 (family 5, PR-B): the MUZZLE-FLASH region — the type-15..19 drawer
# reads u 224..255, v 128..159 (32x32), CLUT row 3, tpage 43 ABR-1
# (func_80063A50 :2457-2463, the decoded packed UV words: field_B != 0 ->
# u0..u3 = 255/254/255/224 v 128/128/159/159; field_B == 0 -> 224/255/224/
# 225 — the W233 correction: v 128..159, NOT 128..255). The texels are the
# pool region's own rows 128..159 (the twin region — the spawn-addressed
# death-pool rows the muzzle drawer shares).
MUZZLE_U, MUZZLE_W, MUZZLE_H = 224, 32, 32
MUZZLE_V_BASE = 128
CLUT_ROWS = 16                               # (304, 0..15) — ALL 16
                                             # rows: the boot CLUT
                                             # block is shared whole.
                                             # W183 (the corrected
                                             # law): the SPRAY/SPLAT
                                             # clut attribute addresses
                                             # the func_8005F55C REMAP
                                             # of arg3 — the remap runs
                                             # BEFORE the store
                                             # (env_effects.c:805 →
                                             # :934/:1073), so AMUSE1's
                                             # USA (…,9,15) reads row 0
                                             # (func_8005F55C(15) = 0,
                                             # :680-683), NOT row 15;
                                             # the POOL's ABR-2 pass
                                             # reads the same remap
                                             # 0..9 and the lit [0]/[2]
                                             # clamp to row 2 (= 147)
BLD_MD5 = "cdf7c0793a92bf90ccbf29e8315b1a2f"
DEFAULT_BLD = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "..", "input", "BLD.TIM")
DEFAULT_OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "..", "src", "blood_bld_data.h")


def _log_setup(argv):
    """Log law (W155): default WARNING (quiet success); -v INFO; -vv DEBUG."""
    lvl, kept = logging.WARNING, []
    for a in argv:
        if a in ("-v", "--verbose"):
            lvl = logging.INFO
        elif a in ("-vv", "--debug"):
            lvl = logging.DEBUG
        else:
            kept.append(a)
    logging.basicConfig(level=lvl, format="%(levelname)s %(message)s")
    return kept


def parse_tim(data):
    if len(data) < 8:
        raise ValueError("TIM too small")
    magic, flag = struct.unpack_from("<II", data, 0)
    if magic != 0x10:
        raise ValueError("not a TIM (magic %08x)" % magic)
    bpp = flag & 3
    if bpp != 0:
        raise ValueError("the TIM must be 4bpp (bpp field %d)" % bpp)
    if not (flag & 0x08):
        raise ValueError("TIM has no CLUT")
    off = 8
    (blen, _cx, _cy, cw, ch) = struct.unpack_from("<IHHHH", data, off)
    clut = []
    for r in range(ch):
        clut.append(list(struct.unpack_from("<%dH" % cw, data,
                                            off + 12 + r * cw * 2)))
    off = 8 + blen
    (_blen2, _px, _py, pw, ph) = struct.unpack_from("<IHHHH", data, off)
    pix_off = off + 12
    pixels = []
    for y in range(ph):
        words = struct.unpack_from("<%dH" % pw, data, pix_off + y * pw * 2)
        row = []
        for w in words:
            row += [w & 0xF, (w >> 4) & 0xF, (w >> 8) & 0xF, (w >> 12) & 0xF]
        pixels.append(row)
    return pixels, clut


def region(pixels, u0, w, h):
    return [[pixels[v][u0 + u] for u in range(w)] for v in range(h)]


def emit(spray, splat, pool, muzzle, clut, verbatim, note, out_path):
    lines = []
    lines.append("/* %s" % note)
    lines.append(" * Generated by tools/extract_blood_tim.py — do not edit by hand.")
    lines.append(" * Layout: g_bloodSprayIdx[v][u] = the 4bpp nibble at BLD page texel")
    lines.append(" * (64 + u, v) — the SPRAY's u = (field_0&7 + 2) << 5 .. +0x1F, v =")
    lines.append(" * MIN(age/327, 7) << 5 .. +0x1F (func_80060044, env_effects.c:")
    lines.append(" * 1265-1277). g_bloodSplatIdx[v][u] = the nibble at (0 + u, v) — the")
    lines.append(" * SPLAT's u = (!(field_0 & 8)) << 5, v = (field_B == 3 ? 224 :")
    lines.append(" * MIN(age/408, 7)) << 5 (func_800611C0 :1595-1601). g_bloodPoolIdx")
    lines.append(" * [v][u] = the nibble at (224 + u, v) — the POOL's 8x8 grid cells")
    lines.append(" * u = 224 + j*8, v = field_B*32 + i*8 (func_80062708 :2044-2063;")
    lines.append(" * field_B = Rng(0,3) at the func_800625F4 spawn, Rng(4,7) at the")
    lines.append(" * func_800622B8 death-spray spawn — the rows 4..7 are addressed")
    lines.append(" * by the spawn but their bit 2 IS the 2.5 s shrink timer")
    lines.append(" * (:1912-1922), consumed invisibly before the first draw, so the")
    lines.append(" * drawn rows are 0..3; the 256-tall region carries the")
    lines.append(" * spawn-addressed rows — and the twin u 224..255 v 128..159")
    lines.append(" * muzzle region the type-15..19 flash reads).")
    lines.append(" * g_bloodMuzzleIdx[v][u] = the nibble at (224 + u, 128 + v) —")
    lines.append(" * the MUZZLE-FLASH cell (func_80063A50 :2457-2463: u 224..255,")
    lines.append(" * v 128..159, clut (304,3), tpage 43 ABR-1 — the pool region's")
    lines.append(" * own rows 128..159, the type's 32x32 window).")
    lines.append(" * Low nibble = even u (TIM packing). g_bloodBldClut[row][k] =")
    lines.append(" * the raw 15-bit + STP entry")
    lines.append(" * of CLUT row (304, row), row 0..15 — the shared boot")
    lines.append(" * block whole. W183 (the corrected law): the clut")
    lines.append(" * attribute addresses the func_8005F55C REMAP of arg3")
    lines.append(" * (the remap runs BEFORE the store, env_effects.c:805;")
    lines.append(" * AMUSE1's USA (...,9,15) reads row 0 — rows 10..15 are")
    lines.append(" * the harmless superset; the pool's lit passes clamp two")
    lines.append(" * of the three quads to row 2 = clut 147). No")
    lines.append(" * SH1X.bloodTex EXTRAs override (the drool contract:")
    lines.append(" * the compiled-in VERBATIM sheets ARE the engine content). */")
    lines.append("#define BLOOD_TIM_SPRAY_W  %d" % SPRAY_W)
    lines.append("#define BLOOD_TIM_SPRAY_H  %d" % SPRAY_H)
    lines.append("#define BLOOD_TIM_SPRAY_U  %d" % SPRAY_U)
    lines.append("#define BLOOD_TIM_SPLAT_W  %d" % SPLAT_W)
    lines.append("#define BLOOD_TIM_SPLAT_H  %d" % SPLAT_H)
    lines.append("#define BLOOD_TIM_SPLAT_U  %d" % SPLAT_U)
    lines.append("#define BLOOD_TIM_POOL_W  %d" % POOL_W)
    lines.append("#define BLOOD_TIM_POOL_H  %d" % POOL_H)
    lines.append("#define BLOOD_TIM_POOL_U  %d" % POOL_U)
    lines.append("#define BLOOD_TIM_MUZZLE_W  %d" % MUZZLE_W)
    lines.append("#define BLOOD_TIM_MUZZLE_H  %d" % MUZZLE_H)
    lines.append("#define BLOOD_TIM_MUZZLE_U  %d" % MUZZLE_U)
    lines.append("#define BLOOD_TIM_MUZZLE_V_BASE %d" % MUZZLE_V_BASE)
    lines.append("#define BLOOD_TIM_CLUT_ROWS %d" % CLUT_ROWS)
    for name, idx in (("g_bloodSprayIdx", spray), ("g_bloodSplatIdx", splat),
                      ("g_bloodPoolIdx", pool),
                      ("g_bloodMuzzleIdx", muzzle)):
        h = len(idx)
        w = len(idx[0]) if h else 0
        lines.append("static const unsigned char %s[%d][%d] = {" % (name, h, w))
        for v in range(h):
            lines.append("    {" + ",".join(str(x) for x in idx[v]) + "},")
        lines.append("};")
    lines.append("static const unsigned short g_bloodBldClut[%d][16] = {" % CLUT_ROWS)
    for r in range(CLUT_ROWS):
        # the acid's 2-D [2][16] nested-brace discipline: each row's own
        # braces + the trailing comma, the final `}` closes the array
        lines.append("    {" + ",".join("0x%04X" % (c & 0xFFFF)
                                        for c in clut[r][:16]) + "},")
    lines.append("};")
    if not verbatim:
        lines.append("/* FALLBACK art — NOT the game sheet (a missing/unparseable")
        lines.append(" * BLD.TIM); regenerate with the real rip for VERBATIM. */")
    if out_path == "-":
        sys.stdout.write("\n".join(lines) + "\n")
    else:
        with open(out_path, "w") as f:
            f.write("\n".join(lines) + "\n")
    log.info("wrote %d lines -> %s (verbatim=%s)",
             len(lines), out_path, verbatim)


def _clut_row(ramp5):
    """a 15-bit + STP row from (r,g,b) 0..31 triples"""
    return [0x8000 | (b << 10) | (g << 5) | rr for (rr, g, b) in ramp5]


def fallback():
    """the DOCUMENTED procedural stand-in: the spray blobs / the drying
    splat frames / the pool cell lattice, a red ramp per CLUT row."""
    clut = []
    for row in range(CLUT_ROWS):
        # rows deepen dark->bright red across the remap range
        k = 4 + row
        clut.append(_clut_row(
            [(k, 0, 0), (k, 1, 0), (k, 1, 0), (k, 2, 0), (k, 3, 0),
             (k, 4, 0), (k, 5, 1), (k, 6, 1), (k + 1, 7, 1), (k + 1, 8, 2),
             (k + 1, 9, 2), (k + 1, 10, 3), (k + 2, 11, 3), (k + 2, 12, 4),
             (k + 3, 13, 5), 0x0000]))

    def hashf(x, y, s):
        h = (x * 374761393 + y * 668265263 + s * 2147483647) & 0xFFFFFFFF
        h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
        return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0

    def blob(idx, u0, v0, w, h, rad, top, s):
        cx, cy = u0 + (w - 1) / 2.0, v0 + (h - 1) / 2.0
        for yy in range(h):
            for xx in range(w):
                d = ((xx - cx) ** 2 + (yy - cy) ** 2) ** 0.5 / rad
                if d >= 1.0:
                    continue
                n = hashf(xx + u0, yy + v0, s)
                if n < 0.2 * d:
                    continue
                k = int(round(top * (1.0 - d * d) * (0.7 + 0.5 * n)))
                if 0 < k <= top:
                    idx[v0 + yy][u0 + xx] = max(1, min(top, k))

    # the SPRAY: 4 columns x 8 rows of 32x32 blobs (col field_0&7 = 0..4)
    spray = [[0] * SPRAY_W for _ in range(SPRAY_H)]
    for r in range(8):
        for c in range(4):
            fade = r / 7.0
            blob(spray, c * 32, r * 32, 32, 32,
                 14.0 - 2.0 * fade, 13 - int(4 * fade), 11 + r)
    # the SPLAT: 2 columns x 8 rows, the stain spreads + dries downward
    splat = [[0] * SPLAT_W for _ in range(SPLAT_H)]
    for r in range(8):
        for c in range(2):
            fade = r / 7.0
            blob(splat, c * 32, r * 32, 32, 32,
                 13.0 + 3.0 * fade, 12 - int(5 * fade), 29 + r)
    # the POOL: the 4x4 lattice of 8x8 cells, dense toward the center rows
    pool = [[0] * POOL_W for _ in range(POOL_H)]
    for r in range(4):                     # field_B rows
        for c in range(4):                 # j columns
            for i in range(4):             # the i sub-rows of 8 texels
                for jj in range(8):
                    for ii in range(8):
                        n = hashf(c * 8 + jj, r * 32 + i * 8 + ii, 47 + r)
                        if n > 0.55:
                            pool[r * 32 + i * 8 + ii][c * 8 + jj] = \
                                8 + int(n * 5)
    # the MUZZLE: a bright 32x32 starburst (rows 128..159 of the pool
    # region's band — the twin-region law, the fallback's own rows)
    muzzle = [[0] * MUZZLE_W for _ in range(MUZZLE_H)]
    for yy in range(MUZZLE_H):
        for xx in range(MUZZLE_W):
            n = hashf(xx, yy, 131)
            d = ((xx - 15.5) ** 2 + (yy - 15.5) ** 2) ** 0.5 / 16.0
            if n > 0.25 + 0.6 * d:
                muzzle[yy][xx] = 10 + int(n * 5)
    return spray, splat, pool, muzzle, clut


def main():
    argv = _log_setup(sys.argv[1:])
    bld = argv[0] if argv else DEFAULT_BLD
    out = argv[1] if len(argv) > 1 else None
    verbatim = True
    try:
        data = open(bld, "rb").read()
        if hashlib.md5(data).hexdigest() != BLD_MD5:
            log.warning("BLD.TIM md5 %s != the known rip %s (continuing "
                        "VERBATIM on this file)",
                        hashlib.md5(data).hexdigest(), BLD_MD5)
        pixels, clut = parse_tim(data)
        if len(pixels) < 256 or len(pixels[0]) < 256:
            raise ValueError("BLD page smaller than 256x256")
        if len(clut) < CLUT_ROWS:
            raise ValueError("BLD CLUT block smaller than 16 rows")
        spray = region(pixels, SPRAY_U, SPRAY_W, SPRAY_H)
        splat = region(pixels, SPLAT_U, SPLAT_W, SPLAT_H)
        pool = region(pixels, POOL_U, POOL_W, POOL_H)
        # the MUZZLE region = the pool region's own rows 128..159 (the
        # twin-region law — the same texels the type-15..19 drawer reads)
        muzzle = [pool[v] for v in range(MUZZLE_V_BASE,
                                         MUZZLE_V_BASE + MUZZLE_H)]
        note = ("blood_bld_data.h — the BLOOD family's BLD.TIM regions "
                "VERBATIM (the shared effects atlas at VRAM (704,0) tpage 11, "
                "the boot-time upload env_effects.c:125-128; the SPRAY/"
                "SPLAT/POOL prims of func_80060044/func_800611C0/"
                "func_80062708 + the MUZZLE cell of func_80063A50). "
                "Source: %s." % bld)
    except Exception as e:
        log.error("FALLBACK (%s): %s", bld, e)
        spray, splat, pool, muzzle, clut = fallback()
        verbatim = False
        note = ("blood_bld_data.h — the BLOOD family's BLD regions, the "
                "DOCUMENTED FALLBACK (a missing/unparseable BLD.TIM).")
    # W89-b: the no-arg FALLBACK goes to stdout; the VERBATIM default writes
    # only over the checked-in header path (and never over an input TIM).
    if out is None:
        if not verbatim:
            out = "-"
        else:
            if os.path.abspath(bld) == os.path.abspath(DEFAULT_OUT):
                out = "-"          # the A2 refuse-guard
            elif os.path.exists(DEFAULT_OUT):
                out = DEFAULT_OUT
            else:
                out = "-"
    else:
        if os.path.abspath(out) == os.path.abspath(bld):
            log.error("refusing: the out path equals the input TIM")
            return 1
    emit(spray, splat, pool, muzzle, clut, verbatim, note, out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
