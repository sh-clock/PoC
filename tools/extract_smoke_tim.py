#!/usr/bin/env python3
"""extract_smoke_tim.py — the SMOKE family's effect sheet region, emitted as
a C header (smoke_tim_data.h) for embedding into fog_poc. Mirrors
extract_acid_tim.py / extract_glass_tim.py.

Ground truth (silent-hill-decomp, read in full):
  - The smoke family (src/maps/common/particles/smoke.c, MAP1_S01 / MAP6_S04:
    the chemical fumes on the hand statue / the parasite-cutscene smoke) draws
    ONE textured semi-trans POLY_FT4 per puff (smoke.c:111-114, the packed
    UV/tpage/clut stores decoded):
        u0 = 0xE0 (224), v0 = 160 + 32 * field_B, clut 0x0113 (= 275 ->
             VRAM (304, 4))                      [the u0 store]
        u1 = 0xFF (255), v1 = 160 + 32 * field_B, tpage 0x002B (= 43:
             texture page X base 11 = VRAM x 704, ABR-1 = B + F, 4bpp)
                                                       [the u1 store]
        u2 = 224, v2 = 191 + 32 * field_B;  u3 = 255, v3 = 191 + 32 * field_B
    i.e. THREE 32x32 puff sprites stacked vertically at VRAM x 928..959,
    y 160..255 (sprite = field_B = Rng_Rand16() % 3, smoke.c:71), CLUT row
    (304, 4).
  - WHICH sheet lives there: there is NO smoke-specific TIM in the game's file
    table (include/main/file_enum.*.inc carries no SMOKE.TIM; the CDN TIM dir
    mirrors the table). The region belongs to BLD.TIM — the engine's COMMON
    effect sheet, loaded ONCE at the Konami logo boot into D_800A9084
    (b_konami.c:43 -> Map_EffectTexturesLoad(NO_VALUE) env_effects.c:125-128;
    D_800A9084 (screen/data.c:112, NTSC) = { tPage {0, 11}, u 0, v 0, clutX
    304, clutY 0 } -> Fs_QueuePostLoadTim (fs_queue.c:651-661) relocates the
    image to VRAM (704, 0) and the 16-row CLUT block to (304..319, 0..15)).
    BLD.TIM is 4bpp 256x256 texels with a 16x16 CLUT (16 rows of 16); the
    smoke's clut 0x0113 addresses row 4 of that block. (The gun-smoke
    ParticleType_15..19 effect, env_effects.c:1294-1328, reads the same page
    with clut row 2 = 0x0093 — the sheet is the shared "effects" atlas.)
    MAP1_S01 / MAP6_S04 have NO Map_EffectTexturesLoad row (env_effects.c:
    123-169): nothing reloads at map load, so the boot-time BLD.TIM upload is
    what the smoke reads.
  - The MAP1_S01 / MAP6_S04 map headers bind the family through
    field_7C = &sharedData_800DEE50_1_s01, func_80 = sharedFunc_800CBA38_1_s01
    (type 13, the invisible rise), func_84 = sharedFunc_800CBB30_1_s01 (type
    14, the draw) — header.c:77-80 / :89-92; their field_16 = 2 / field_17 = 0
    are the WorldEnv preset index / the weather recipe (effects.c:220-267),
    NOT effect-texture flags.

Modes (W89: the output DEFAULTS TO /dev/stdout — the committed
src/smoke_tim_data.h is NEVER an implicit overwrite target; pass --out FILE
(or the legacy 2nd positional) explicitly when you really mean to regenerate
the header in place):
  1. VERBATIM (default): python3 tools/extract_smoke_tim.py [BLD.TIM] [--out FILE]
     decodes input/BLD.TIM (the repo's base rip; md5 cdf7c0793a92bf90ccbf29e8315b1a2f)
     into g_smokeTimIdx[96][32] (the 4bpp nibble per texel of the addressed
     region, SHEET-local (u, v) = (VRAM x - 928, VRAM y - 160); low nibble =
     even u, TimFile packing) + g_smokeTimClut[16] (the raw 15-bit + STP
     entries of CLUT row 4).
     The regen check (byte-identical since #326's flat CLUT form):
       python3 tools/extract_smoke_tim.py tools/../input/BLD.TIM | cmp - src/smoke_tim_data.h
     (the Source: line mirrors the invocation path — the canonical form above)
  2. FALLBACK (a missing/unparseable TIM): a DOCUMENTED procedural stand-in
     with the same layout (three soft round puffs + the gray ramp of row 4 with
     index 11 transparent), so the smoke driver's motion and blending can be
     exercised before a real rip is available. It is NOT the game art; a
     SH1X.smokeTex EXTRAs block can OVERRIDE the compiled-in sheet at load
     (the fireTex contract). W89: the fallback note's stray '%' (a TypeError
     raised while BUILDING the note, before any emit — the crash w88a.md
     5.7-note-2 documented at :181-184) is fixed, so the fallback now EMITS
     to the chosen output like the verbatim path instead of crashing — and
     with the stdout default it can no longer clobber the committed VERBATIM
     header (the old in-place default's worst case: a missing TIM would have
     overwritten the real rip with the procedural stand-in).
"""

import argparse
import os
import struct
import sys

# the addressed region of the BLD sheet, VRAM-relative
VRAM_X0, VRAM_Y0 = 704, 0          # the D_800A9084 upload origin (tpage 11)
REG_U0, REG_V0 = 224, 160          # the prim's u0 / v0 base (smoke.c:111-114)
W, H = 32, 96                      # u 224..255, v 160..255 (3 sprites of 32x32)
CLUT_ROW = 4                       # clut 0x0113 -> (304, 4)
DEFAULT_TIM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "input", "BLD.TIM")


def parse_tim(data):
    if len(data) < 8:
        raise ValueError("TIM too small")
    magic, flag = struct.unpack_from("<II", data, 0)
    if magic != 0x10:
        raise ValueError("not a TIM (magic %08x)" % magic)
    bpp = flag & 3
    if bpp != 0:
        raise ValueError("BLD.TIM must be 4bpp (bpp field %d)" % bpp)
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
    lines.append(" * Generated by tools/extract_smoke_tim.py — do not edit by hand.")
    lines.append(" * Layout: g_smokeTimIdx[v][u] = the 4bpp nibble index at SHEET texel")
    lines.append(" * (u, v) = (VRAM x - 928, VRAM y - 160) — the region of the BLD.TIM")
    lines.append(" * page (upload origin VRAM (704, 0), tpage 11) that the smoke prim")
    lines.append(" * addresses: u 224..255, v 160..255; low nibble = even u (TIM packing).")
    lines.append(" * g_smokeTimClut[k] = the raw 15-bit CLUT entry (bit 15 = STP) of CLUT")
    lines.append(" * row (304, 4) = clut 0x0113 — the one row the prim's clut attribute")
    lines.append(" * addresses. Regions: THREE 32x32 puff sprites stacked vertically —")
    lines.append(" * sprite field_B = Rng_Rand16() % 3 (smoke.c:71) selects v 160 + 32*B.")
    lines.append(" * A SH1X.smokeTex EXTRAs block can OVERRIDE these at load. */")
    lines.append("#define SMOKE_TIM_SPRITE_W  32")
    lines.append("#define SMOKE_TIM_SPRITE_H  32")
    lines.append("#define SMOKE_TIM_SPRITES  3")
    lines.append("static const unsigned char g_smokeTimIdx[%d][%d] = {" % (H, W))
    for v in range(H):
        lines.append("    {" + ",".join(str(x) for x in idx[v]) + "},")
    lines.append("};")
    lines.append("static const unsigned short g_smokeTimClut[16] = {")
    # W87-c: the smoke CLUT is a 1-D [16] row — a FLAT initializer (the
    # acid's nested braces are its 2-D [2][16]; the stray inner pair here
    # made a regenerated header warn 'excess elements in scalar
    # initializer' and differ from the committed, hand-flattened file).
    lines.append("    " + ",".join("0x%04X" % (c & 0xFFFF) for c in clut[:16]))
    lines.append("};")
    with open(out_path, "w") as f:
        f.write("\n".join(lines) + "\n")


def fallback():
    # CLUT row 4 of the original: a gray ramp (64,64,64 -> 16,16,16) with index
    # 11 transparent and 12..15 the yellow-green "glow" tail.
    ramp = [(8, 8, 8), (7, 7, 7), (7, 7, 6), (6, 6, 6), (5, 5, 5), (5, 5, 4),
            (4, 4, 4), (4, 4, 3), (3, 3, 3), (3, 3, 2), (2, 2, 2)]
    clut = [0x8000 | (b << 10) | (g << 5) | r for (r, g, b) in ramp]
    clut += [0, 0x8000 | (31 << 10) | (31 << 5) | 25, 0x8000 | (30 << 10) | (29 << 5) | 23,
             0x8000 | (27 << 10) | (27 << 5) | 21, 0x8000 | (25 << 10) | (25 << 5) | 19]
    idx = [[0] * W for _ in range(H)]

    def hashf(x, y, s):   # deterministic 0..1 noise (fallback art only)
        h = (x * 374761393 + y * 668265263 + s * 2147483647) & 0xFFFFFFFF
        h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
        return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0

    for s in range(3):
        for yy in range(32):
            for xx in range(32):
                d = ((xx - 15.5 - 2.0 * s) ** 2 + (yy - 15.5) ** 2) ** 0.5 / (14.0 + s)
                if d >= 1.0:
                    continue
                n = hashf(xx, yy, 17 + s)
                if n < 0.10 * d:
                    continue
                k = int(round((1.0 - d * d) * 10.0 * (0.7 + 0.6 * n)))
                idx[s * 32 + yy][xx] = max(1, min(10, k))
    return idx, clut


def main():
    # W89: the output NEVER defaults to the in-repo header. The pre-W89
    # default ("src/smoke_tim_data.h", relative to the CWD) silently
    # overwrote a tracked input on every no-arg/one-arg run — byte-identical
    # only while the committed header and the current BLD.TIM/tool stay in
    # lockstep, and the FALLBACK path (post crash-fix) would have replaced
    # the VERBATIM rip with the procedural stand-in. --out / the 2nd
    # positional is now REQUIRED to touch any file; the default stream is
    # /dev/stdout ('-' aliases it), and the status line goes to STDERR when
    # the header itself is on stdout so a redirect stays byte-clean.
    ap = argparse.ArgumentParser(
        description="extract the SMOKE family's BLD.TIM sheet region into a "
                    "C header (smoke_tim_data.h) — VERBATIM, or the "
                    "documented procedural FALLBACK when the TIM is absent")
    ap.add_argument("tim", nargs="?", default=DEFAULT_TIM,
                    help="the BLD.TIM rip to decode (default: %s)"
                         % DEFAULT_TIM)
    ap.add_argument("out", nargs="?", default=None, metavar="FILE",
                    help="output header path (legacy 2nd positional; "
                         "default: /dev/stdout — the committed header is "
                         "never the implicit target)")
    ap.add_argument("--out", dest="out_flag", default=None, metavar="FILE",
                    help="same as the 2nd positional; wins when both given")
    ns = ap.parse_args()
    out = ns.out_flag or ns.out or "/dev/stdout"
    if out == "-":
        out = "/dev/stdout"
    tim_path = ns.tim
    shown = tim_path.replace(os.getcwd() + os.sep, "")
    if os.path.exists(tim_path):
        pixels, clut, w, h = parse_tim(open(tim_path, "rb").read())
        if w < REG_U0 + W or h < REG_V0 + H or len(clut) <= CLUT_ROW or len(clut[0]) < 16:
            raise SystemExit("BLD.TIM is %dx%d clut %dx%d — smaller than the addressed region "
                             "u %d..%d v %d..%d + clut row %d"
                             % (w, h, len(clut), len(clut[0]) if clut else 0,
                                REG_U0, REG_U0 + W - 1, REG_V0, REG_V0 + H - 1, CLUT_ROW))
        idx = [[pixels[REG_V0 + v][REG_U0 + u] for u in range(W)] for v in range(H)]
        row = [clut[CLUT_ROW][k] & 0xFFFF for k in range(16)]
        note = ("smoke_tim_data.h — BLD.TIM VERBATIM (the smoke family's sheet region:\n"
                " * texels (224..255, 160..255) of the 256x256 4bpp common effect sheet\n"
                " * uploaded at VRAM (704,0) tpage 11, + CLUT row (304,4) = clut 0x0113 —\n"
                " * the three 32x32 puff sprites the smoke prim addresses, smoke.c:111-114;\n"
                " * the boot-time BLD.TIM load b_konami.c:43 / env_effects.c:125-128).\n"
                " * Source: %s." % shown)
    else:
        idx, row = fallback()
        note = ("smoke_tim_data.h — BLD.TIM FALLBACK SHEET (no BLD.TIM at %s).\n"
                " * PROCEDURAL STAND-IN, not the game art: same 32x96 region (three 32x32\n"
                " * puff sprites) + CLUT row 4 (see tools/extract_smoke_tim.py). Override:\n"
                " * a SH1X.smokeTex EXTRAs block or re-run the tool with the original BLD.TIM."
                % tim_path)
    emit(idx, row, note, out)
    status = "wrote %s (%s)" % (out,
            "verbatim BLD.TIM region" if os.path.exists(tim_path) else "FALLBACK sheet")
    if out == "/dev/stdout":
        print(status, file=sys.stderr)   # keep the redirected header byte-clean
    else:
        print(status)


if __name__ == "__main__":
    main()
