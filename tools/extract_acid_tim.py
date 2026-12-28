#!/usr/bin/env python3
"""extract_acid_tim.py — the ACID family's effect sheet, emitted as a C header
(acid_tim_data.h) for embedding into fog_poc. Mirrors extract_glass_tim.py.

Ground truth (silent-hill-decomp, read in full):
  - The acid family (src/maps/common/particles/acid.c, MAP4_S03 / MAP4_S05:
    the Twinfeeler / Floatstinger spit) draws TWO stacked POLY_FT4 passes per
    glob from ONE 128x128 4bpp sheet with TWO CLUT rows (acid.c:142-156 and
    :334-364 — the packed UV/tpage/clut stores decoded):
        pass 1 (dark)  u = (i & 1) * 64, v = (i & 2) * 32, 64x64 texels,
                       clut 0x000E (VRAM (224, 0)) in the u0 store, tpage
                       0x002D (texture page 13 = VRAM x 832, ABR-1 = B + F,
                       4bpp) in the u1 store, RGB = (c >> 2, c >> 2, c >> 2)
        pass 2 (bright) the same packet copied (*next = *(*poly)), clut 78
                       (0x004E = VRAM (224, 1)), tpage 77 (0x004D: page 13,
                       ABR-2 = B - F), RGB = (c, c, c)
    i.e. a 2x2 grid of 64x64 glob sprites (the glob index i & 1 selects the
    column, i & 2 the row) drawn with CLUT row 0 then CLUT row 1.
  - WHICH sheet lives there: there is NO acid-specific TIM in the game's file
    table (include/main/file_enum.*.inc carries no ACID.TIM; the CDN TIM dir
    mirrors the table). The sheet is BLOOD.TIM, uploaded to the SAME
    descriptor the acid addresses:
        D_800A908C (screen/data.c:113, NTSC) = { tPage {0, 13}, u 0, v 0,
        clutX 224, clutY 0 } -> Fs_QueuePostLoadTim (fs_queue.c:651-661)
        relocates the image to (0 + 13 * 64, 0) = VRAM (832, 0) and the CLUT
        to (224, 0) (the 2-row CLUT block then occupies (224..239, 0..1)).
      * MAP4_S05: Map_EffectTexturesLoad's EffectTextureFlag_Blood row
        (env_effects.c:160-162 + :220-222) loads FILE_TIM_BLOOD.TIM into
        D_800A908C at map load (no event gate).
      * MAP4_S03: no env_effects row — the map's own npcSpawnEvent
        func_800DA718 (map4_s03.c:1836-1852) loads FILE_TIM_BLOOD.TIM into
        D_800A908C (with FILE_TEST_WARMTEST.TIM into D_800A9094) when
        EventFlag_323 is set and EventFlag_325 is not (the Twinfeeler
        fight), then Fs_QueueWaitForEmpty().
    BLOOD.TIM (8448 bytes): 4bpp, 128x128 texels, a 16x2 CLUT (2 rows of 16
    entries: row 0 the olive/bright ramp, row 1 the darker blue ramp; entry
    11 = 0x0000 transparent in both). The engine's own blood-splat particles
    (ParticleType_1, env_effects.c func_80060044) read the same sheet.

Modes:
  1. VERBATIM (default): python3 tools/extract_acid_tim.py [BLOOD.TIM] [src/acid_tim_data.h]
     decodes input/BLOOD.TIM (the repo's base rip; md5 4626761bec942728db5f0098bc92ebd8)
     into g_acidTimIdx[128][128] (the 4bpp nibble per texel, low nibble =
     even u, TimFile packing) + g_acidTimClut[2][16] (the raw 15-bit + STP
     entries of the two CLUT rows the prim addresses).
  2. FALLBACK (a missing/unparseable TIM): a DOCUMENTED procedural stand-in
     with the same layout (four irregular splat blobs over a 2-row ramp), so
     the acid driver's geometry, blending and physics can be exercised before
     a real rip is available. It is NOT the game art; a SH1X.acidTex EXTRAs
     block can OVERRIDE the compiled-in sheet at load (the fireTex contract).

Output safety (W89-b, THE REMAINS 5 — the smoke extractor's twin): with NO
explicit out path, the FALLBACK sheet goes to stdout — it must NEVER overwrite
the checked-in VERBATIM header in place (the old default was src/acid_tim_data.h;
the W87-G2 format fix made the FALLBACK emit, unmasking the clobber). An
explicit out path (arg 2) is the user's instruction and always wins — except
the A2 refuse-guard (W89-b arbitration): an out path equal to the INPUT TIM
is refused (never clobber the source asset), and the implicit VERBATIM
default only writes when the checked-in header exists at that path. All
status lines go to stderr (A1) so a redirected `> file.h` receives ONLY the
sheet bytes.
"""

import logging
import os
import struct
import sys

log = logging.getLogger("extract_acid_tim")


def _log_setup(argv):
    """Log law (W155): default WARNING (quiet success); -v INFO; -vv
    DEBUG. The -v/-vv tokens are stripped so the positional argv is
    unchanged (the CLI contract holds — only the flags are additive)."""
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

W, H = 128, 128
DEFAULT_TIM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "input", "BLOOD.TIM")


def parse_tim(data):
    if len(data) < 8:
        raise ValueError("TIM too small")
    magic, flag = struct.unpack_from("<II", data, 0)
    if magic != 0x10:
        raise ValueError("not a TIM (magic %08x)" % magic)
    bpp = flag & 3
    if bpp != 0:
        raise ValueError("BLOOD.TIM must be 4bpp (bpp field %d)" % bpp)
    if not (flag & 0x08):
        raise ValueError("TIM has no CLUT")
    off = 8
    # PsyQ TIM block header (the PoC tim viewer's layout): len(4) x(2) y(2)
    # w(2) h(2) = 12 bytes, then the data (NO id field)
    (blen, _cx, _cy, cw, ch) = struct.unpack_from("<IHHHH", data, off)
    clut = []
    for r in range(ch):
        clut.append(list(struct.unpack_from("<%dH" % cw, data, off + 12 + r * cw * 2)))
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
    return pixels, clut, pw * 4, ph


def emit(idx, clut, note, out_path):
    lines = []
    lines.append("/* %s" % note)
    lines.append(" * Generated by tools/extract_acid_tim.py — do not edit by hand.")
    lines.append(" * Layout: g_acidTimIdx[v][u] = the 4bpp nibble index at SHEET texel")
    lines.append(" * (u, v) = (VRAM x - 832, VRAM y) — the D_800A908C upload origin (tpage")
    lines.append(" * 13, (0, 0)); low nibble = even u (TIM packing). g_acidTimClut[row][k]")
    lines.append(" * = the raw 15-bit CLUT entry (bit 15 = STP) of CLUT row (224, row) —")
    lines.append(" * row 0 = clut 0x000E (the dark pass, tpage 0x2D ABR-1), row 1 = clut")
    lines.append(" * 0x004E (the bright pass, tpage 0x4D ABR-2). Regions: a 2x2 grid of")
    lines.append(" * 64x64 glob sprites — cell (col, row) = (i & 1, i & 2) of the glob")
    lines.append(" * index i (acid.c:142-145 / :334-344). A SH1X.acidTex EXTRAs block can")
    lines.append(" * OVERRIDE these at load. */")
    lines.append("static const unsigned char g_acidTimIdx[%d][%d] = {" % (H, W))
    for v in range(H):
        lines.append("    {" + ",".join(str(x) for x in idx[v]) + "},")
    lines.append("};")
    lines.append("static const unsigned short g_acidTimClut[2][16] = {")
    for r in range(2):
        lines.append("    {" + ",".join("0x%04X" % (c & 0xFFFF) for c in clut[r]) + "},")
    lines.append("};")
    # W89-b: "-" = sys.stdout — NEVER open("/dev/stdout", "w") for this
    # (a redirected stdout is a REGULAR file: the "w" mode's O_TRUNC then
    # clobbers the earlier bytes of the same stream's buffered writes).
    if out_path == "-":
        sys.stdout.write("\n".join(lines) + "\n")
    else:
        with open(out_path, "w") as f:
            f.write("\n".join(lines) + "\n")


def fallback():
    # CLUT row 0 (dark pass): the sheet's own olive -> brown -> dark ramp (the
    # original row 0 is an olive/brown ramp with a blue tail); row 1 (the bright
    # pass, drawn SUBTRACTIVELY): the dim blue ramp. Index 11 = transparent
    # (0x0000) in both rows, exactly like the original sheet.
    row0 = [0x8000 | (b << 10) | (g << 5) | r for (r, g, b) in
            [(28, 28, 15), (25, 28, 15), (22, 28, 15), (22, 25, 12), (20, 23, 10),
             (18, 20, 8), (15, 18, 8), (12, 15, 6), (10, 10, 5), (7, 8, 3), (2, 2, 0)]]
    row0 += [0]
    row0 += [0x8000 | (b << 10) | (g << 5) | r for (r, g, b) in
             [(12, 16, 26), (10, 14, 24), (10, 14, 22), (10, 12, 20)]]
    row1 = [0x8000 | (b << 10) | (g << 5) | r for (r, g, b) in
            [(10, 15, 20), (10, 13, 18), (10, 13, 16), (10, 10, 16), (8, 10, 14),
             (8, 8, 12), (6, 8, 10), (5, 5, 10), (5, 5, 8), (5, 3, 6), (5, 3, 6)]]
    row1 += [0]
    row1 += [0x8000 | (24 << 10) | (0 << 5) | 16, 0, 0, 0]
    idx = [[0] * W for _ in range(H)]

    def hashf(x, y, s):   # deterministic 0..1 noise (fallback art only)
        h = (x * 374761393 + y * 668265263 + s * 2147483647) & 0xFFFFFFFF
        h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
        return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0

    def blob(ox, oy, seed):
        # one 64x64 cell: an irregular splat (a lobed disc with droplets), the
        # nibble falling off from the centre (bright core -> dark rim)
        cx, cy = 31.5, 31.5
        for yy in range(64):
            for xx in range(64):
                dx, dy = xx - cx, yy - cy
                ang = __import__("math").atan2(dy, dx)
                r = (dx * dx + dy * dy) ** 0.5
                rim = 20.0 + 6.0 * __import__("math").sin(ang * 3 + seed) + 4.0 * (__import__("math").sin(ang * 7 + seed * 2) ** 2)
                drop = 27.0 + 3.0 * hashf(int(ang * 10), seed, 11)
                edge = rim if hashf(int(ang * 12), seed, 13) < 0.7 else drop
                if r > edge:
                    continue
                if hashf(xx, yy, seed + 3) < 0.05 and r > rim * 0.6:
                    continue                                   # holes
                k = int(round(14.0 - 9.0 * (r / edge) ** 1.5 + 3.0 * hashf(xx >> 1, yy >> 1, seed)))
                idx[oy + yy][ox + xx] = max(1, min(15, k))

    blob(0, 0, 1)
    blob(64, 0, 2)
    blob(0, 64, 3)
    blob(64, 64, 4)
    return idx, [row0, row1]


def main():
    args = _log_setup(sys.argv[1:])
    explicit_out = len(args) > 1
    out = args[1] if explicit_out else None
    tim_path = args[0] if args else DEFAULT_TIM
    shown = tim_path.replace(os.getcwd() + os.sep, "")
    idx = rows = None
    if os.path.exists(tim_path):
        pixels, clut, w, h = parse_tim(open(tim_path, "rb").read())
        if w < W or h < H or len(clut) < 2 or len(clut[0]) < 16:
            raise SystemExit("BLOOD.TIM is %dx%d clut %dx%d — smaller than the addressed %dx%d sheet"
                             % (w, h, len(clut), len(clut[0]) if clut else 0, W, H))
        # the VERBATIM default (unchanged): the no-arg run from the repo root
        # regenerates the committed header BYTE-IDENTICALLY (Source: the
        # tools/../input/BLOOD.TIM path form).
        if out is None:
            out = "src/acid_tim_data.h"
            # W89-b A2 (refuse-guard): the implicit VERBATIM default only
            # writes when the checked-in header exists at that path.
            if not os.path.exists(out):
                raise SystemExit("refusing: %s does not exist — run from the repo "
                                 "root or pass an explicit out path" % out)
        if out == tim_path:
            raise SystemExit("refusing: out path == the input TIM (%s)" % tim_path)
        idx = [[pixels[v][u] for u in range(W)] for v in range(H)]
        rows = [[clut[r][k] & 0xFFFF for k in range(16)] for r in range(2)]
        note = ("acid_tim_data.h — BLOOD.TIM VERBATIM (the acid family's effect sheet:\n"
                " * the 128x128 4bpp blood image uploaded at VRAM (832,0) tpage 13, its\n"
                " * 2 CLUT rows at (224,0)/(224,1); the whole sheet the acid prim addresses\n"
                " * — acid.c:142-156/:334-364; MAP4_S05 env_effects.c:160-162/:220-222,\n"
                " * MAP4_S03 map4_s03.c:1849). Source: %s." % shown)
    else:
        idx, rows = fallback()
        # W87-G2: the stray '%' in "no BLOOD.TIM % at" broke the format
        # string (TypeError: not enough arguments) — the FALLBACK path
        # (BLOOD.TIM missing) had never run successfully, same as the smoke
        # extractor's twin. Verified: fallback now emits, verbatim unchanged.
        note = ("acid_tim_data.h — BLOOD.TIM FALLBACK SHEET (no BLOOD.TIM at %s).\n"
                " * PROCEDURAL STAND-IN, not the game art: same 128x128 4bpp layout (2x2\n"
                " * grid of 64x64 glob cells) + the two CLUT rows the engine addresses\n"
                " * (see tools/extract_acid_tim.py). Override: a SH1X.acidTex EXTRAs block\n"
                " * or re-run the tool with the original BLOOD.TIM." % tim_path)
        # W89-b (THE REMAINS 5): the FALLBACK never overwrites the checked-in
        # VERBATIM header — with no explicit out path it goes to stdout ("-").
        if out is None:
            out = "-"
            log.warning("BLOOD.TIM missing — emitting the FALLBACK sheet "
                        "to stdout (pass an explicit out path to write a "
                        "file)")
    emit(idx, rows, note, out)
    # W89-b A1: status lines go to stderr — a redirected `> file.h` receives
    # ONLY the sheet bytes (the old stdout print contaminated the header).
    log.info("wrote %s (%s)", "stdout" if out == "-" else out,
             "verbatim BLOOD.TIM" if os.path.exists(tim_path)
             else "FALLBACK sheet")


if __name__ == "__main__":
    main()
