#!/usr/bin/env python3
"""extract_drool_tim.py — the DROOL family's TWO effect sheets, emitted as a C
header (drool_tim_data.h) for embedding into fog_poc. Mirrors
extract_smoke_tim.py / extract_acid_tim.py (the family genuinely needs two
sheets — the smoke/acid twins each addressed one; see the ground truth below).

Ground truth (silent-hill-decomp, read in full):
  - The drool family (src/maps/common/particles/drool.c, MAP1_S05 the Balkan
    classroom + MAP1_S06 the boiler-room basement: the Split Head's drool)
    draws THREE prim forms (the packed UV/tpage/clut stores decoded):
      droplet (sharedFunc_800CBF74_1_s05, drool.c:117-120)  u 0..0x1F, v 0..0x1F,
          clut 0x0053 (= 83 -> VRAM (304, 1))                    [the u0 store]
          tpage 0x006B (= 107: texture page 11 = VRAM x 704, ABR-3 = B + F/4,
          4bpp)                                                   [the u1 store]
      splat   (sharedFunc_800CC618_1_s05, drool.c:348-351)  u = field_16C + {0,0x1F}
          with field_16C = (!(field_3 & 8)) << 5 (0 or 32), v = field_180 + {0,0x1F}
          with field_180 = MIN(age/2456, 7) << 5 (0..224), the SAME clut 0x53 /
          tpage 0x6B — i.e. a 2x8 grid of 32x32 splat frames at u 0..63,
          v 0..255 of the page (the sprite row walks downward as the splat
          dries; the column flips with the spawn's random bit 3).
      strand  (sharedFunc_800CCF30_1_s05, drool.c:493-496)  u 0..0x7F, v 0x40 +
          12*field_B .. 0x4B + 12*field_B, clut 0x010E (= 270 -> VRAM (224, 4))
          [the u0 store], tpage 0x006D (= 109: texture page 13 = VRAM x 832,
          ABR-3, 4bpp) [the u1 store] — a 128x12 strip at sheet row field_B
          (0..3, the strand width class = sharedData_800D5BE0_1_s05[i][2];
          4 strips exactly fill the 48-texel sheet).
  - WHICH sheets live there:
      * BLD.TIM (the droplet + the splat) — the engine's COMMON effect sheet,
        loaded ONCE at the Konami logo boot into D_800A9084 (b_konami.c:43 ->
        Map_EffectTexturesLoad(NO_VALUE), env_effects.c:125-128; D_800A9084
        (screen/data.c:112, NTSC) = { tPage {0, 11}, u 0, v 0, clutX 304, clutY
        0 } -> Fs_QueuePostLoadTim (fs_queue.c:643-678) relocates the image to
        VRAM (704, 0) tpage 11 4bpp and the 16-row CLUT block to (304..319,
        0..15). The drool reads u 0..63, v 0..255 of that page with CLUT row
        (304, 1) — the same sheet the smoke family reads its puffs from
        (u 224..255, v 160..255, row 4). There is NO drool-specific TIM for
        these two prims: the page is resident in EVERY map (incl. MAP1_S06).
      * EF.TIM (the strand) — the family's OWN TIM, FILE_TIM_EF_TIM = 1832
        (include/main/file_enum.USA.inc:1834, "TIM/EF.TIM"). Loaded ONLY on
        MAP1_S05: Map_EffectTexturesLoad's EffectTextureFlag_Ef row
        (env_effects.c:142-144 + :214-218) sets D_800A908C.v = 64,
        D_800A908C.clutY = CLUT_BASE + 4 (= 4) and queues the TIM;
        D_800A908C (screen/data.c:113, NTSC) = { tPage {0, 13}, u 0, v 0,
        clutX 224, clutY 0 } -> Fs_QueuePostLoadTim relocates the image to
        VRAM (832, 64) tpage 13 4bpp and the CLUT to (224, 4). The strand
        prim's v 0x40.. (= 64) is the upload's own v — the sheet-local row =
        prim v - 64 = 12*field_B. MAP1_S06 has NO env_effects row (the switch,
        env_effects.c:123-169, has no MAP1_S06 case): the strand still spawns
        and draws there, sampling whatever stale VRAM page 13 then holds —
        the EF sheet is only resident on MAP1_S05.
    The MAP1_S05 / MAP1_S06 map headers bind the family through func_6C =
    Particle_DroolSpawn, func_70 = sharedFunc_800CCDD4_1_s05 (the droplet /
    splat dispatch), func_74 = sharedFunc_800CCE2C_1_s05 (the strand pair
    spawn), func_78 = sharedFunc_800CCF30_1_s05 (the strand draw) —
    map1_s05/header.c:59-62 / map1_s06/header.c:64-67; their field_16 = 3 /
    1 and field_17 = 0 / 2 are the WorldEnv preset index / the weather recipe
    (effects.c:220-267), NOT effect-texture flags.

Modes:
  1. VERBATIM (default): python3 tools/extract_drool_tim.py [EF.TIM] [BLD.TIM] [src/drool_tim_data.h]
     decodes input/EF.TIM (the repo's base rip from the CDN, md5
     07961ae4742dc47c21ec5e226d880882 — 4bpp, 128x48 texels, a 1x16 CLUT) and
     input/BLD.TIM (md5 cdf7c0793a92bf90ccbf29e8315b1a2f — 4bpp, 256x256
     texels, a 16x16 CLUT) into
        g_droolBldIdx[256][64]  (the droplet/splat region: the 4bpp nibble per
                                 texel of u 0..63, v 0..255 — the prim's own
                                 u/v, the region starts at the page origin)
        g_droolBldClut[16]      (CLUT row (304, 1) = clut 0x0053)
        g_droolEfIdx[48][128]   (the whole EF sheet, sheet-local (u, v))
        g_droolEfClut[16]       (the EF CLUT row (224, 4) = clut 0x010E)
     (low nibble = even u, TimFile packing). The two sheets fall back
     INDEPENDENTLY: a missing/unparseable EF.TIM emits the procedural EF
     stand-in while a good BLD.TIM still emits its VERBATIM region (and vice
     versa); the note records which is which.
  2. FALLBACK (a missing/unparseable TIM): a DOCUMENTED procedural stand-in
     with the same layout (the 2x8 drying splat frames + the dense droplet
     cell; four strand strips fading with the width class), so the drool
     driver's motion and blending can be exercised before a real rip is
     available. It is NOT the game art (W102 A1 F3: there is no SH1X.droolTex
     EXTRAs override — no emitter, no parser; the compiled-in VERBATIM
     sheets are the engine content).

Output safety (W89-b, the smoke extractor's discipline): with NO explicit out
path, the FALLBACK sheet goes to stdout — it must NEVER overwrite the
checked-in VERBATIM header in place (the old default was src/
drool_tim_data.h). An explicit out path (arg 3) is the user's instruction and
always wins — except the A2 refuse-guard (W89-b arbitration): an out path
equal to EITHER input TIM is refused (never clobber the source asset), and the
implicit VERBATIM default only writes when the checked-in header exists at
that path (a run from a foreign CWD must not plant a stray header tree). All
status lines go to stderr (A1) so a redirected `> file.h` receives ONLY the
sheet bytes.
"""

import logging
import os
import struct
import sys

log = logging.getLogger("extract_drool_tim")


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

# the addressed regions, page-relative
EF_W, EF_H = 128, 48                # the whole EF.TIM sheet (4 strips of 128x12)
BLD_W, BLD_H = 64, 256              # the droplet/splat region of the BLD page
CLUT_ROW_BLD = 1                     # clut 0x0053 -> (304, 1)
DEFAULT_EF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "input", "EF.TIM")
DEFAULT_BLD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "input", "BLD.TIM")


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


def emit(bld_idx, bld_clut, bld_verbatim, ef_idx, ef_clut, ef_verbatim, note, out_path):
    lines = []
    lines.append("/* %s" % note)
    lines.append(" * Generated by tools/extract_drool_tim.py — do not edit by hand.")
    lines.append(" * Layout: g_droolBldIdx[v][u] = the 4bpp nibble index at the BLD page texel")
    lines.append(" * (u, v) = the prim's own u/v (the drool's droplet/splat region starts at the")
    lines.append(" * page origin VRAM (704,0) tpage 11, u 0..63 v 0..255); low nibble = even u")
    lines.append(" * (TIM packing). g_droolBldClut[k] = the raw 15-bit + STP entry of CLUT row")
    lines.append(" * (304, 1) = clut 0x0053 — the one row both prims' clut attribute addresses.")
    lines.append(" * Regions: the DROPLET = the 32x32 cell (0, 0) (drool.c:117-120); the SPLAT =")
    lines.append(" * the 2x8 grid of 32x32 frames, column (!(orient & 8)) << 5, row MIN(age/2456,")
    lines.append(" * 7) << 5 (drool.c:348-351) — the sprite walks the rows as the splat dries.")
    lines.append(" * g_droolEfIdx[v][u] = the nibble at EF-sheet texel (u, v) = (prim u, prim v -")
    lines.append(" * 64) — the EF.TIM upload origin VRAM (832, 64) tpage 13; g_droolEfClut[k] =")
    lines.append(" * its CLUT row (224, 4) = clut 0x010E. The STRAND = the 128x12 strip at sheet")
    lines.append(" * row field_B 0..3 (drool.c:493-496). W102 A1-F6: there is NO SH1X.droolTex")
    lines.append(" * EXTRAs override — ipd2gltf.py emits none and sh1x_load parses none (the")
    lines.append(" * compiled-in VERBATIM sheets ARE the engine content; the fireTex/glassTex/")
    lines.append(" * acidTex/smokeTex/waterTex override blocks were not extended to this family). */")
    lines.append("#define DROOL_TIM_DROPLET_W  32")
    lines.append("#define DROOL_TIM_DROPLET_H  32")
    lines.append("#define DROOL_TIM_SPLAT_W   %d" % BLD_W)
    lines.append("#define DROOL_TIM_SPLAT_H   %d" % BLD_H)
    lines.append("#define DROOL_TIM_EF_W      %d" % EF_W)
    lines.append("#define DROOL_TIM_EF_H      %d" % EF_H)
    lines.append("#define DROOL_TIM_STRIP_H   12")
    lines.append("#define DROOL_TIM_STRIPS    4")
    lines.append("static const unsigned char g_droolBldIdx[%d][%d] = {" % (BLD_H, BLD_W))
    for v in range(BLD_H):
        lines.append("    {" + ",".join(str(x) for x in bld_idx[v]) + "},")
    lines.append("};")
    # W87-c: a FLAT [16] row initializer (the smoke CLUT's discipline — the
    # acid's 2-D [2][16] needed its nested braces, a 1-D row must NOT have
    # them: the stray inner pair makes a regenerated header warn).
    lines.append("static const unsigned short g_droolBldClut[16] = {")
    lines.append("    " + ",".join("0x%04X" % (c & 0xFFFF) for c in bld_clut[:16]))
    lines.append("};")
    lines.append("static const unsigned char g_droolEfIdx[%d][%d] = {" % (EF_H, EF_W))
    for v in range(EF_H):
        lines.append("    {" + ",".join(str(x) for x in ef_idx[v]) + "},")
    lines.append("};")
    lines.append("static const unsigned short g_droolEfClut[16] = {")
    lines.append("    " + ",".join("0x%04X" % (c & 0xFFFF) for c in ef_clut[:16]))
    lines.append("};")
    # W89-b: "-" = sys.stdout — NEVER open("/dev/stdout", "w") for this
    # (a redirected stdout is a REGULAR file: the "w" mode's O_TRUNC then
    # clobbers the earlier bytes of the same stream's buffered writes).
    if out_path == "-":
        sys.stdout.write("\n".join(lines) + "\n")
    else:
        with open(out_path, "w") as f:
            f.write("\n".join(lines) + "\n")


def fallback_bld():
    # CLUT row 1 of the original: a dark blue-gray ramp (STP set), entry 15 the
    # opaque black 0x0000 — the drool's "wet" palette.
    clut = [0x8000 | (b << 10) | (g << 5) | r for (r, g, b) in
            [(12, 10, 8), (11, 9, 8), (10, 9, 7), (10, 8, 7), (9, 8, 6), (8, 7, 6),
             (8, 7, 5), (7, 6, 5), (7, 6, 4), (6, 5, 4), (5, 5, 4)]]
    clut += [0x8000 | (5 << 10) | (4 << 5) | 3, 0x8000 | (4 << 10) | (4 << 5) | 3,
             0x8000 | (4 << 10) | (3 << 5) | 2, 0x8000 | (3 << 10) | (3 << 5) | 2, 0x0000]
    idx = [[0] * BLD_W for _ in range(BLD_H)]

    def hashf(x, y, s):   # deterministic 0..1 noise (fallback art only)
        h = (x * 374761393 + y * 668265263 + s * 2147483647) & 0xFFFFFFFF
        h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
        return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0

    # the 2x8 grid: the splat dries downward (big/dense at row 0, a faint
    # stain at row 7); the droplet cell (0,0) is the row-0 col-0 frame.
    for r in range(8):
        for c in range(2):
            fade = r / 7.0
            rad = 15.5 - 1.5 * fade
            top = 14 - int(9.5 * fade)          # the nibble ceiling drops
            cx = c * 32 + 15.5
            cy = r * 32 + 15.5
            for yy in range(32):
                for xx in range(32):
                    d = ((xx - cx) ** 2 + (yy - cy) ** 2) ** 0.5 / (rad + 1.0)
                    if d >= 1.0:
                        continue
                    n = hashf(xx, yy, 17 + r * 2 + c)
                    if n < 0.15 * d * (0.4 + fade):
                        continue                   # holes grow as it dries
                    k = int(round(top * (1.0 - d * d) * (0.75 + 0.5 * n)))
                    idx[r * 32 + yy][c * 32 + xx] = max(1, min(top, k))
    return idx, clut


def fallback_ef():
    # the EF CLUT: a wet gray-blue ramp with STP, entry 15 opaque black.
    clut = [0x8000 | (b << 10) | (g << 5) | r for (r, g, b) in
            [(11, 11, 13), (10, 10, 12), (9, 9, 11), (8, 8, 10), (7, 7, 9),
             (6, 6, 8), (5, 5, 7), (5, 5, 6), (4, 4, 5), (3, 3, 4), (3, 3, 4)]]
    clut += [0x8000 | (2 << 10) | (2 << 5) | 2, 0x8000 | (2 << 10) | (2 << 5) | 1,
             0x8000 | (1 << 10) | (1 << 5) | 1, 0, 0x0000]
    idx = [[0] * EF_W for _ in range(EF_H)]

    def hashf(x, y, s):
        h = (x * 374761393 + y * 668265263 + s * 2147483647) & 0xFFFFFFFF
        h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
        return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0

    # four 128x12 strips: the strand's wet edge (bright) thinning/dimming with
    # the width class — strip 0 the full strand, strip 3 the near-empty run.
    for s in range(4):
        fade = s / 3.0
        top = 13 - int(8 * fade)
        thick = 12 - int(5 * fade)
        for v in range(12):
            for u in range(128):
                # a tapering horizontal strand: thick at the ends' mid, noise
                # along the length, the top edge brighter (the "wet" highlight)
                edge = (v - thick / 2.0) / (thick / 2.0 + 1.0)
                if abs(edge) > 1.0:
                    continue
                n = hashf(u, v, 29 + s)
                if n < 0.10 + 0.25 * fade:
                    continue
                k = int(round(top * (1.0 - abs(edge)) * (0.7 + 0.6 * n) * (1.0 - 0.4 * (u / 128.0))))
                idx[s * 12 + v][u] = max(1, min(top, k))
    return idx, clut


def main():
    args = _log_setup(sys.argv[1:])
    ef_path = args[0] if args else DEFAULT_EF
    bld_path = args[1] if len(args) > 1 else DEFAULT_BLD
    out = args[2] if len(args) > 2 else None
    shown_ef = ef_path.replace(os.getcwd() + os.sep, "")
    shown_bld = bld_path.replace(os.getcwd() + os.sep, "")

    # the two sheets resolve INDEPENDENTLY (the VERBATIM / FALLBACK mix)
    ef_idx = ef_clut = bld_idx = bld_clut = None
    ef_ok = os.path.exists(ef_path)
    bld_ok = os.path.exists(bld_path)
    srcs = []
    if ef_ok:
        pixels, clut, w, h = parse_tim(open(ef_path, "rb").read())
        if w < EF_W or h < EF_H or len(clut) < 1 or len(clut[0]) < 16:
            raise SystemExit("EF.TIM is %dx%d clut %dx%d — smaller than the addressed "
                             "%dx%d sheet + its CLUT row"
                             % (w, h, len(clut), len(clut[0]) if clut else 0, EF_W, EF_H))
        ef_idx = [[pixels[v][u] for u in range(EF_W)] for v in range(EF_H)]
        ef_clut = [clut[0][k] & 0xFFFF for k in range(16)]
        srcs.append("EF.TIM VERBATIM (the strand sheet, %s)" % shown_ef)
    if bld_ok:
        pixels, clut, w, h = parse_tim(open(bld_path, "rb").read())
        if w < BLD_W or h < BLD_H or len(clut) <= CLUT_ROW_BLD or len(clut[0]) < 16:
            raise SystemExit("BLD.TIM is %dx%d clut %dx%d — smaller than the addressed region "
                             "u 0..%d v 0..%d + clut row %d"
                             % (w, h, len(clut), len(clut[0]) if clut else 0,
                                BLD_W - 1, BLD_H - 1, CLUT_ROW_BLD))
        bld_idx = [[pixels[v][u] for u in range(BLD_W)] for v in range(BLD_H)]
        bld_clut = [clut[CLUT_ROW_BLD][k] & 0xFFFF for k in range(16)]
        srcs.append("BLD.TIM VERBATIM (the droplet/splat region, %s)" % shown_bld)

    fell = []
    if not ef_ok:
        ef_idx, ef_clut = fallback_ef()
        fell.append("the EF FALLBACK sheet (no EF.TIM at %s)" % ef_path)
    if not bld_ok:
        bld_idx, bld_clut = fallback_bld()
        fell.append("the BLD FALLBACK sheet (no BLD.TIM at %s)" % bld_path)

    # W89-b A2 (refuse-guard): never clobber a source asset with the output.
    if out and (out == ef_path or out == bld_path):
        raise SystemExit("refusing: out path == an input TIM (%s / %s)" % (ef_path, bld_path))

    # the VERBATIM default (unchanged): the no-arg run from the repo root
    # regenerates the committed header BYTE-IDENTICALLY — but the implicit
    # default only writes when the checked-in header exists at that path, and
    # the FALLBACK never lands there (W89-b, THE REMAINS 5: stdout instead).
    if out is None:
        if fell:
            out = "-"
            log.warning("missing TIM(s) — emitting the FALLBACK sheet(s) "
                        "to stdout (pass an explicit out path to write a "
                        "file)")
        else:
            out = "src/drool_tim_data.h"
            if not os.path.exists(out):
                raise SystemExit("refusing: %s does not exist — run from the repo "
                                 "root or pass an explicit out path" % out)

    note = ("drool_tim_data.h — the DROOL family's two sheets:\n"
            " * %s;\n"
            " * %s.\n"
            " * The droplet/splat prims (drool.c:117-120/:348-351) read the boot-time\n"
            " * BLD.TIM page (VRAM (704,0) tpage 11, b_konami.c:43 / env_effects.c:125-128)\n"
            " * with CLUT row (304,1) = clut 0x0053; the strand prim (drool.c:493-496) reads\n"
            " * EF.TIM — the family's own TIM (FILE_TIM_EF_TIM, file_enum.USA.inc:1834) —\n"
            " * uploaded at VRAM (832,64) tpage 13 with CLUT (224,4) by MAP1_S05's\n"
            " * EffectTextureFlag_Ef row (env_effects.c:142-144/:214-218; D_800A908C\n"
            " * screen/data.c:113 + Fs_QueuePostLoadTim fs_queue.c:643-678)."
            % (";\n * ".join(srcs) if srcs else "no VERBATIM sheet",
               ";\n * ".join(fell) if fell else "no FALLBACK sheet"))
    emit(bld_idx, bld_clut, bld_ok, ef_idx, ef_clut, ef_ok, note, out)
    # W89-b A1: status lines go to stderr — a redirected `> file.h` receives
    # ONLY the sheet bytes (the old stdout print contaminated the header).
    which = "EF:%s BLD:%s" % ("verbatim" if ef_ok else "FALLBACK",
                              "verbatim" if bld_ok else "FALLBACK")
    log.info("wrote %s (%s)", "stdout" if out == "-" else out, which)


if __name__ == "__main__":
    main()
