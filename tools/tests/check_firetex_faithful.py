#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_firetex_faithful.py — W87-e: the SH1X.fireTex byte-faithfulness proof.

For every GLB given, verifies that the emitted SH1X.fireTex block is
BYTE-FAITHFUL to the compiled-in src/fire_tim_data.h:

  * pixels: the b64 4bpp nibble sheet (low nibble = even u, row-major from
    the VRAM (832,120) upload origin) decodes to EXACTLY g_fireTimIdx
    (136x128) — every texel equal;
  * clut:   the 2 rows of 16 raw u16 equal g_fireTimClut row for row;
  * width/height/bpp: 128x136 4bpp (the addressed sheet — every fire.c
    region is u 0..127, v 0..135; the pre-W87 192-wide arrays were the
    FALLBACK sheet's own dead-space padding u 128..191, which no draw
    code reads).

With --tim FIRE.TIM the compiled-in header itself is ALSO verified against
the raw disc TIM (the same parse tools/extract_fire_tim.py uses), proving
the whole chain  disc TIM == fire_tim_data.h == the GLB fireTex block.

The engine contract this proves (sh1_scene.c: the SH1X.fireTex EXTRAs
OVERRIDE the compiled-in sheet at load, the waterTex contract): because the
block equals the header, loading a re-emitted fire room is a no-op — the
render is byte-identical to the same binary on the pre-re-emit GLB.

Usage:
    python3 tools/tests/check_firetex_faithful.py <room.glb> [...] [--tim FIRE.TIM]

Exit 0 = all rooms byte-faithful; 1 = any failure (missing block, wrong
geometry, or ANY differing texel/clut entry).
"""
import argparse
import base64
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
POC = os.path.dirname(os.path.dirname(HERE))
HEADER = os.path.join(POC, "src", "fire_tim_data.h")

W, H = 128, 136   # the addressed sheet (fire.c: every region u 0..127, v 0..135)


def parse_header(path):
    """g_fireTimIdx[136][128] + g_fireTimClut[2][16] from fire_tim_data.h."""
    src = open(path).read()
    m = re.search(r"g_fireTimIdx\[(\d+)\]\[(\d+)\] = \{(.*?)\n\};", src, re.S)
    if not m:
        raise SystemExit(f"{path}: g_fireTimIdx not found")
    h, w = int(m.group(1)), int(m.group(2))
    idx = [[int(x) for x in r.split(",")]
           for r in re.findall(r"\{([0-9,]+)\}", m.group(3))]
    m = re.search(r"g_fireTimClut\[(\d+)\]\[(\d+)\] = \{(.*?)\n\};", src, re.S)
    if not m:
        raise SystemExit(f"{path}: g_fireTimClut not found")
    clut = [[int(x, 16) & 0xFFFF for x in r.split(",")]
            for r in re.findall(r"\{([^}]*)\}", m.group(3))]
    if h != H or w != W:
        raise SystemExit(f"{path}: g_fireTimIdx is [{h}][{w}] — expected "
                         f"[{H}][{W}] (the addressed sheet; regenerate with "
                         "tools/extract_fire_tim.py)")
    if len(idx) != H or any(len(r) != W for r in idx):
        raise SystemExit(f"{path}: g_fireTimIdx rows malformed "
                         f"({len(idx)} rows)")
    if len(clut) != 2 or any(len(r) != 16 for r in clut):
        raise SystemExit(f"{path}: g_fireTimClut rows malformed")
    return idx, clut


def parse_tim(path):
    """The 4bpp CLUT TIM -> (nibble sheet [136][128], clut rows, w, h)."""
    data = open(path, "rb").read()
    magic, flag = struct.unpack_from("<II", data, 0)
    if magic != 0x10:
        raise SystemExit(f"{path}: not a TIM (magic {magic:#x})")
    if (flag & 3) != 0 or not (flag & 0x08):
        raise SystemExit(f"{path}: not a 4bpp CLUT TIM (flags {flag:#x})")
    off = 8
    (blen,) = struct.unpack_from("<I", data, off)
    cx, cy, cw, ch = struct.unpack_from("<HHHH", data, off + 4)
    clut = [list(struct.unpack_from("<%dH" % cw, data,
                                    off + 12 + r * cw * 2)) for r in range(ch)]
    off = 8 + blen
    pw, ph = struct.unpack_from("<HH", data, off + 8)
    pix = data[off + 12: off + 12 + pw * 2 * ph]
    idx = []
    for v in range(ph):
        row = []
        for ub in range(pw * 2):            # pw halfwords = pw*2 bytes/row
            b = pix[v * pw * 2 + ub]
            row += [b & 0xF, (b >> 4) & 0xF]
        idx.append(row[:W])
    return idx, [[c & 0xFFFF for c in r] for r in clut[:2]], pw * 4, ph


def glb_firetex(path):
    d = open(path, "rb").read()
    if d[:4] != b"glTF":
        raise SystemExit(f"{path}: not a GLB")
    off, js = 12, None
    while off < len(d):
        clen, ctype = struct.unpack_from("<II", d, off)
        if ctype == 0x4E4F534A:            # 'JSON'
            js = json.loads(d[off + 8: off + 8 + clen])
            break
        off += 8 + clen
    if js is None:
        raise SystemExit(f"{path}: no JSON chunk")
    sh = (js.get("scenes", [{}])[0].get("extras", {}) or {}).get("SH1X", {})
    return sh.get("fireTex"), sh.get("room", os.path.basename(path))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("glb", nargs="+")
    ap.add_argument("--tim", help="also verify fire_tim_data.h against this "
                                  "raw FIRE.TIM")
    args = ap.parse_args()

    idx, clut = parse_header(HEADER)
    print(f"fire_tim_data.h: {H}x{W} sheet, clut rows "
          f"{'/'.join('%04X' % c for c in clut[0][:3])}... — "
          f"{sum(1 for r in idx for x in r if x)} / {H * W} texels set")

    if args.tim:
        tidx, tclut, tw, th = parse_tim(args.tim)
        ok = (tw == W and th == H and tidx == idx and tclut == clut)
        print(f"  vs {args.tim} ({tw}x{th}): "
              f"{'BYTE-FAITHFUL (sheet+clut identical)' if ok else 'MISMATCH'}")
        if not ok:
            return 1

    fails = 0
    for p in args.glb:
        ftx, room = glb_firetex(p)
        if ftx is None:
            print(f"{room}: NO SH1X.fireTex block — FAIL")
            fails += 1
            continue
        errs = []
        if ftx.get("bpp") != 4:
            errs.append(f"bpp {ftx.get('bpp')} != 4")
        if ftx.get("width") != W or ftx.get("height") != H:
            errs.append(f"{ftx.get('width')}x{ftx.get('height')} != {W}x{H}")
        raw = base64.b64decode(ftx.get("pixels", ""))
        if len(raw) != (W // 2) * H:
            errs.append(f"pixels {len(raw)}B != {(W // 2) * H}B")
        else:
            bad = 0
            for v in range(H):
                row = raw[v * (W // 2):(v + 1) * (W // 2)]
                for ub in range(W // 2):
                    if (row[ub] & 0xF) != idx[v][ub * 2] or \
                            (row[ub] >> 4) != idx[v][ub * 2 + 1]:
                        bad += 1
            if bad:
                errs.append(f"{bad} differing texels")
        gc = ftx.get("clut")
        if not isinstance(gc, list) or len(gc) < 2 or \
                [int(c) & 0xFFFF for c in gc[0]] != clut[0] or \
                [int(c) & 0xFFFF for c in gc[1]] != clut[1]:
            errs.append("clut rows differ from g_fireTimClut")
        if errs:
            print(f"{room}: fireTex NOT byte-faithful — " + "; ".join(errs))
            fails += 1
        else:
            print(f"{room}: fireTex BYTE-FAITHFUL to fire_tim_data.h "
                  f"(128x136 4bpp + 2 clut rows, {len(raw)}B sheet)")

    if fails:
        print(f"{fails}/{len(args.glb)} rooms FAILED")
        return 1
    print(f"ALL {len(args.glb)} rooms byte-faithful")
    return 0


if __name__ == "__main__":
    sys.exit(main())
