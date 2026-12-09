#!/usr/bin/env python3
"""extract_fire_tim.py — the FIRE.TIM effect sheet for the fire particle
family (src/maps/common/particles/fire.c), emitted as a C header
(fire_tim_data.h) for embedding into fog_poc.

Ground truth (silent-hill-decomp):
  - Map_EffectTexturesLoad env_effects.c:209-212 (EffectTextureFlag_Fire):
      D_800A9094.v = 120; Fs_QueueStartReadTim(FILE_TIM_FIRE_TIM, ..., &D_800A9094)
    Fs_QueuePostLoadTim (fs_queue.c:643-678) relocates the TIM image to the
    descriptor's (tPage, u, v) = VRAM (832, 120) (4bpp, page 13) and the CLUT
    to (clutX, clutY) = (224, 8) (the NTSC D_800A9094 row, data.c:114).
  - The draw code addresses these sheet regions (u = VRAM x - 832,
    v = VRAM y - 120; decoded from the packed UV/tpage/clut stores):
      puff8    u 0..7     v 0..7     clut 0x24E (row 1) tpage 0x4D ABR-2 B-F  (state 10 puff, color 120,128,128)
                          clut 0x20E (row 0) tpage 0x0D ABR-0 B/2+F/2 (state 11 smoke, color 255,192-(age>>6),128)
      flameA   u 0..63    v 8..71    clut 0x20E        tpage 0x6D ABR-3 B+F/4 (field_B < 2)
      flameB   u 64..127  v 8..71    clut 0x20E        tpage 0x6D           (field_B == 2)
      flameC   u 64..127  v 72..135  clut 0x20E        tpage 0x6D (page 13)  (field_B >= 3)
      ember    u 0..63    v 72..135  clut 0x24E        tpage 0x4D ABR-2      (state 9, color 64-(age>>6) gray)
    so the sheet must be >= 128 x 136 texels (W76-a5: EVERY flame tier rides
    tpage 0x6D — the u1 packed store's tpage word is 0x006D in both branches
    (0x6DC000/0x6D8000, bytes 2-3 = 6D 00; fire.c:178-181); tier-2 shares
    flameB's u column one band lower). The REAL FIRE.TIM is exactly 128x136
    (sh1_assets/TIM/FIRE.TIM — the sheet the engine uploads at VRAM
    (832,120): every addressed texel is u 0..127, v 0..135; the pre-W87
    192-wide array was the FALLBACK sheet's own dead-space padding u
    128..191, no draw code reads it).

Modes:
  1. VERBATIM:  python3 tools/extract_fire_tim.py <path/FIRE.TIM> [src/fire_tim_data.h]
     decodes the original 4bpp CLUT TIM (low nibble = even u, TimFile layout)
     into g_fireTimIdx[136][128] + g_fireTimClut[2][16] (raw 15-bit + STP).
     (W87: the checked-in src/fire_tim_data.h is the VERBATIM
     sh1_assets/TIM/FIRE.TIM — the same sheet the ripper emits as the
     SH1X.fireTex EXTRAs; the emitted GLB block and this header are
     byte-faithful by construction, tools/tests/check_firetex_faithful.py.)
  2. FALLBACK (no TIM argument — the state of this repo's input/ set, which
     carries no FIRE.TIM): a DOCUMENTED procedural stand-in sheet with the
     same layout — a 16-entry fire ramp (row 0: transparent, dark red ->
     orange -> yellow -> white) and a gray ramp (row 1), three 64x64 flame
     silhouettes (A/B/C), a soft ember blob and an 8x8 puff. It is NOT the
     original art; it exists so the fire driver's geometry, blending and
     motion can be exercised before the real TIM is ripped. The SH1X.fireTex
     EXTRAs block (W77 ripper, _room_fire_tex) OVERRIDE these defaults at load
     exactly like waterTex overrides water_tim_data.h.

Output safety (W89-b, THE REMAINS 5 + the V1 amendments): with NO TIM argument
and NO explicit out path, the FALLBACK sheet goes to stdout and the status line
to stderr (a redirected run `> out.h` is pure compilable C) — it must NEVER
overwrite the checked-in W87 VERBATIM header in place (the old default was
src/fire_tim_data.h; the repo's input/ carries no FIRE.TIM, so the no-arg run
IS the fallback). The FALLBACK takes ZERO TIM arguments, so the positional out
(arg 2, which requires a TIM first) can never reach it — a minimal -o/--out
PATH option (no argparse) gives the fallback an explicit target; it wins over
the positional out. In the FALLBACK branch an EXISTING target is refused
outright (w89-g's belt-and-braces guard: pick a fresh path, or remove the
file first; `-` means stdout and is never a file).
"""

import os
import struct
import sys

W, H = 128, 136


def parse_tim(data):
    if len(data) < 8:
        raise ValueError("TIM too small")
    magic, flag = struct.unpack_from("<II", data, 0)
    if magic != 0x10:
        raise ValueError("not a TIM (magic %08x)" % magic)
    bpp = flag & 3
    if bpp != 0:
        raise ValueError("FIRE.TIM must be 4bpp (bpp field %d)" % bpp)
    if not (flag & 0x08):
        raise ValueError("TIM has no CLUT")
    off = 8
    (blen,) = struct.unpack_from("<I", data, off)
    # CLUT block: u32 length, RECT {x,y,w,h} (4 x u16), then the rows.
    # W87: the pre-W87 VERBATIM path was never exercised (no FIRE.TIM in
    # input/) and read the rect at off+12 (the first CLUT halfwords) with
    # the rows at off+20 — fixed to the TIM layout (rect @ off+4, rows @
    # off+12) and the returned width is now the IMAGE rect's texel width
    # (pw*4 at 4bpp), not cw*4 (the CLUT entry count * 4).
    cx, cy, cw, ch = struct.unpack_from("<HHHH", data, off + 4)
    clut = []
    for r in range(ch):
        clut.append(list(struct.unpack_from("<%dH" % cw, data, off + 12 + r * cw * 2)))
    off = 8 + blen
    pw, ph = struct.unpack_from("<HH", data, off + 8)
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
    lines.append(" * Generated by tools/extract_fire_tim.py — do not edit by hand.")
    lines.append(" * Layout: g_fireTimIdx[v][u] = the 4bpp nibble index at SHEET texel")
    lines.append(" * (u, v) = (VRAM x - 832, VRAM y - 120) — the D_800A9094 upload origin;")
    lines.append(" * low nibble = even u (TIM packing). g_fireTimClut[row][k] = the raw")
    lines.append(" * 15-bit CLUT entry (bit 15 = STP) of CLUT row (224, 8+row).")
    lines.append(" * Regions: puff8 u0..7 v0..7 | flameA u0..63 v8..71 | flameB u64..127")
    lines.append(" * v8..71 | flameC u64..127 v72..135 | ember u0..63 v72..135.")
    lines.append(" * The SH1X.fireTex EXTRAs (W77 ripper) OVERRIDE these at load. */")
    lines.append("static const unsigned char g_fireTimIdx[%d][%d] = {" % (H, W))
    for v in range(H):
        lines.append("    {" + ",".join(str(x) for x in idx[v]) + "},")
    lines.append("};")
    lines.append("static const unsigned short g_fireTimClut[2][16] = {")
    for r in range(2):
        lines.append("    {" + ",".join("0x%04X" % (c & 0xFFFF) for c in clut[r]) + "},")
    lines.append("};")
    # W89-b: "-" = sys.stdout — NEVER open the /dev/stdout symlink in "w"
    # mode for this (a redirected stdout is a REGULAR file: "w"'s O_TRUNC
    # then clobbers the earlier bytes of the same stream's buffered writes).
    # An explicit "/dev/stdout" is the same target and also goes through
    # sys.stdout (POSIX-correct; /dev/stdout is a non-portable symlink).
    if out_path in ("-", "/dev/stdout"):
        sys.stdout.write("\n".join(lines) + "\n")
    else:
        with open(out_path, "w") as f:
            f.write("\n".join(lines) + "\n")


def fallback():
    # --- palette row 0: fire ramp (transparent, dark red -> orange -> yellow -> white)
    # dark red -> red -> orange -> yellow; the top stops at pale yellow (no
    # pure white: the engine's prim color (180,196,196 at birth) already
    # pushes the core to the 5-bit ceiling through F = texel*prim>>7)
    ramp = [(8, 0, 0), (14, 0, 0), (20, 1, 0), (26, 3, 0), (31, 6, 0), (31, 10, 0),
            (31, 14, 0), (31, 17, 0), (31, 20, 0), (31, 22, 1), (31, 24, 2),
            (31, 26, 4), (31, 28, 7), (31, 29, 10), (31, 30, 14)]
    row0 = [0] + [0x8000 | (b << 10) | (g << 5) | r for (r, g, b) in ramp]
    # --- palette row 1: gray ramp (ember / puff, drawn subtractively)
    row1 = [0] + [0x8000 | ((2 * k) << 10) | ((2 * k) << 5) | (2 * k) for k in range(1, 16)]
    idx = [[0] * W for _ in range(H)]

    def hashf(x, y, s):   # deterministic 0..1 noise (fallback art only)
        h = (x * 374761393 + y * 668265263 + s * 2147483647) & 0xFFFFFFFF
        h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
        return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0

    def flame(ox, oy, tall, wide, seed):
        # sheet rows: oy (base, screen bottom) .. oy+63 (tip, screen top)
        for yy in range(64):
            t = yy / 63.0                       # 0 base -> 1 tip
            cx = 32.0 + (hashf(yy, seed, 7) - 0.5) * 10.0 * t
            hw = wide * (1.0 - t) ** 0.75 * (0.75 + 0.5 * hashf(yy >> 2, seed, 3))
            for xx in range(64):
                d = abs(xx - cx) / max(hw, 0.5)
                if d >= 1.0:
                    continue
                if yy > tall * 60 and hashf(xx, yy, seed) < (yy - tall * 60) / 12.0:
                    continue
                core = (1.0 - d * d) ** 1.6 * (1.0 - 0.55 * t) * (0.7 + 0.6 * hashf(xx >> 1, yy >> 1, seed + 1))
                if hashf(xx, yy, seed + 5) < 0.18 * (1.0 - core):
                    continue                                   # wispy holes
                k = int(round(core * 15.0))
                k = max(1, min(15, k))
                idx[oy + yy][ox + xx] = k

    flame(0, 8, 1.0, 26.0, 1)      # flameA
    flame(64, 8, 0.85, 30.0, 2)    # flameB — squatter, wider
    flame(64, 72, 1.0, 22.0, 3)    # flameC — narrower (W76-a5: tpage 0x6D,
                                   # u 64..127 v 192..255 = sheet u 64..127
                                   # v 72..135 — same column as flameB)
    # ember: soft round blob (gray ramp)
    for yy in range(64):
        for xx in range(64):
            d = ((xx - 31.5) ** 2 + (yy - 31.5) ** 2) ** 0.5 / 30.0
            if d < 1.0:
                k = int(round((1.0 - d * d) * 14.0)) + 1
                idx[72 + yy][xx] = max(1, min(15, k))
    # puff8
    for yy in range(8):
        for xx in range(8):
            d = ((xx - 3.5) ** 2 + (yy - 3.5) ** 2) ** 0.5 / 3.9
            if d < 1.0:
                k = int(round((1.0 - d * d) * 14.0)) + 1
                idx[yy][xx] = max(1, min(15, k))
    return idx, [row0, row1]


def main():
    # V1-A3: the FALLBACK takes ZERO TIM arguments, so the positional out
    # (arg 2, which requires a TIM first) could never reach it — the old
    # stderr advice "pass an explicit out path" was unfulfillable (a
    # nonexistent TIM argument crashes in parse_tim instead).  A minimal
    # -o/--out PATH option (no argparse) gives the fallback an explicit
    # target; it wins over the positional out (the suitefix rule).
    args = sys.argv[1:]
    opt_out = None
    pos = []
    i = 0
    while i < len(args):
        if args[i] in ("-o", "--out"):
            if i + 1 >= len(args):
                raise SystemExit("%s needs an output path" % args[i])
            opt_out = args[i + 1]
            i += 2
        else:
            pos.append(args[i])
            i += 1
    args = pos
    out = opt_out if opt_out is not None else (args[1] if len(args) > 1 else None)
    if args:
        pixels, clut, w, h = parse_tim(open(args[0], "rb").read())
        if w < W or h < H or len(clut) < 2 or len(clut[0]) < 16:
            raise SystemExit("FIRE.TIM is %dx%d clut %dx%d — smaller than the addressed %dx%d sheet"
                             % (w, h, len(clut), len(clut[0]), W, H))
        # the VERBATIM default (unchanged)
        if out is None:
            out = "src/fire_tim_data.h"
        idx = [[pixels[v][u] for u in range(W)] for v in range(H)]
        rows = [[clut[r][k] & 0xFFFF for k in range(16)] for r in range(2)]
        note = ("fire_tim_data.h — FIRE.TIM VERBATIM (the fire effect sheet, 4bpp,\n"
                " * uploaded at VRAM (832,120), CLUT rows (224,8)/(224,9)).\n"
                " * Source: %s (the engine disc file TIM/FIRE.TIM,\n"
                " * FILE_TIM_FIRE_TIM = 1845, file_enum.USA.inc:1847)." % args[0])
    else:
        idx, rows = fallback()
        # W89-b (THE REMAINS 5): the FALLBACK never overwrites the checked-in
        # VERBATIM header — with no explicit out path it goes to stdout ("-").
        if out is None:
            out = "-"
            print("note: no FIRE.TIM given — emitting the FALLBACK sheet to stdout "
                  "(for the VERBATIM header pass the real FIRE.TIM path, e.g. "
                  "sh1_assets/TIM/FIRE.TIM — the committed header's Source; for "
                  "the FALLBACK sheet pass an explicit -o/--out path)",
                  file=sys.stderr)
        # V1-A2 (w89-g's refuse-guard, composed per V9): the defaulting above
        # runs FIRST so the guard never sees the deferred None, and a stdout
        # target is never a file — os.path.exists("/dev/stdout") is True on
        # Linux, so BOTH aliases are exempt or the guard would refuse stdout.
        if out not in ("-", "/dev/stdout") and os.path.exists(out):
            raise SystemExit(
                "refusing to overwrite '%s' with the FALLBACK sheet (no FIRE.TIM "
                "given); a procedural stand-in must never replace an existing file "
                "— pick a fresh output path or remove the existing file first" % out)
        note = ("fire_tim_data.h — FIRE.TIM FALLBACK SHEET (the original FIRE.TIM is\n"
                " * not in this repo's input/ set). PROCEDURAL STAND-IN, not the game\n"
                " * art: same 128x136 4bpp layout + 2 CLUT rows the engine addresses\n"
                " * (see tools/extract_fire_tim.py). Override: SH1X.fireTex EXTRAs or\n"
                " * re-run the tool with the original FIRE.TIM.")
    emit(idx, rows, note, out)
    # V1-A1: when the header itself went to stdout, the status line must go
    # to STDERR (the pre-amend run contaminated a redirected header with a
    # stray line after the final '};').
    if out in ("-", "/dev/stdout"):
        print("wrote stdout (%s)" % ("verbatim FIRE.TIM" if args else "FALLBACK sheet"),
              file=sys.stderr)
    else:
        print("wrote %s (%s)" % (out, "verbatim FIRE.TIM" if args else "FALLBACK sheet"))


if __name__ == "__main__":
    main()
