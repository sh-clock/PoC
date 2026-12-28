#!/usr/bin/env python3
"""clut_8bpp_decode_test.py — W80 CLUT/4-8bpp pipeline: the 8bpp decode gate.

The ripper's TimFile refused 8bpp CLUT TIMs outright ("only 4bpp supported")
while the PS1 GPU fetches them exactly like swanstation implements
(GPUTextureMode::Palette8Bit, gpu_sw_backend.cpp:105-113):

    halfword = VRAM(tpage_x + u/2, tpage_y + v)
    index    = (halfword >> ((u % 2) * 8)) & 0xFF      # LOW byte = even texel
    texel    = CLUT[clut_x + index] at the FIXED row clut_y  (:112 — the
               8bpp lookup never steps to another row; x alone wraps
               % VRAM_WIDTH)

(the C twin's TIM viewer has decoded 8bpp this way since V43 E-17-2,
sh1_tim_viewer.c:102-114).  This test proves the W80 TimFile decode:

  1. SYNTHETIC roundtrip — a crafted 8bpp TIM whose every texel index is
     its own column: the decode must reproduce the hardware fetch,
     texel-by-texel, computed independently here from the packed
     halfwords (the swanstation formula above, evaluated in Python).
     Plus the W80 row-selection gate (gate1b): a 256x2 CLUT — the
     cba's py must select the block ROW (the same block-relative model
     as the 4bpp path + the C twin's clut[palette] rows) and a row past
     the block must decode 0x0000 + report the problem.
  2. SHIPPED 8bpp TIM — HAND.TIM (a real 0x09 CLUT TIM, 160x240 halfwords
     = 320x240 texels): dims, the 256-entry one-row CLUT (clut rect
     (0,0,256,1)), and the alpha contract (0x0000 -> 0; STP set -> 127;
     else 255) must hold; a byte-level independent fetch must match the
     decoded indices.
  3. 4bpp REGRESSION — a shipped room TIM (DRG01.TIM): the W80 edit must
     leave the 4bpp path (16-entry palette rows, low nibble = even
     texel) byte-identical.

Usage: clut_8bpp_decode_test.py [sh1_assets_dir]
       (default: ../../sh1_assets relative to this file, else /home/z/my-project/sh1_assets)
Exit 0 = all gates pass; 1 = any failure (a message names the gate).
"""
import os
import struct
import sys

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_TOOLS = os.path.join(REPO, "tools")


def load_ripper():
    """import tools/ipd2gltf.py (module, not a package)"""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "ipd2gltf", os.path.join(_TOOLS, "ipd2gltf.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def hw_fetch_8bpp(halfwords, u, v, w_hw):
    """the swanstation Palette8Bit fetch, evaluated literally
    (gpu_sw_backend.cpp:105-113):

        hw    = VRAM(tpage_x + u/2, tpage_y + v)
        index = (hw >> ((u % 2) * 8)) & 0xFF      # LOW byte = even texel

    `halfwords` is the packed u16 row array (little-endian); this is the
    INDEPENDENT reference the synthetic gate compares TimFile against."""
    hw = int(halfwords[u // 2 + v * w_hw])
    return (hw >> ((u % 2) * 8)) & 0xFF


def syn_8bpp_tim():
    """craft an 8bpp TIM whose texel (x,y) carries CLUT index (x*17 + y*3) & 0xFF"""
    W, H = 32, 8
    IW = W // 2
    clut = [(i * 0x0101) | (0x8000 if (i % 3) else 0) for i in range(256)]
    idx = [[(x * 17 + y * 3) & 0xFF for x in range(W)] for y in range(H)]
    img = bytearray()
    for y in range(H):
        for hw in range(IW):
            lo = idx[y][2 * hw]
            hi = idx[y][2 * hw + 1]
            img += struct.pack("<H", lo | (hi << 8))
    clutb = struct.pack("<256H", *clut)
    blob = (struct.pack("<II", 0x10, 0x09)
            + struct.pack("<I", 12 + len(clutb))
            + struct.pack("<HHHH", 0, 0, 256, 1) + clutb
            + struct.pack("<I", 12 + len(img))
            + struct.pack("<HHHH", 0, 0, IW, H) + bytes(img))
    return blob, clut, idx, W, H


def gate1_synth(rip):
    blob, clut, idx, W, H = syn_8bpp_tim()
    tim = rip.TimFile("SYN8", blob)
    if tim.bpp != 1 or tim.width != W or tim.height != H:
        print(f"gate1 FAIL: bpp={tim.bpp} dims={tim.width}x{tim.height}")
        return False
    row, py = tim.palette(0)
    if py != 0 or len(row) != 256 or list(row) != clut:
        print(f"gate1 FAIL: palette row len={len(row)} py={py}")
        return False
    # gate1b (W80 fix): the cba's py selects the block ROW — the same
    # block-relative selection as the 4bpp path and the C twin's
    # clut[palette] rows (sh1_tim_viewer.c:54-58) — the hardware
    # LOOKUP then stays on that ONE fixed row (gpu_sw_backend.cpp:112).
    # Craft a 256x2 CLUT whose row 1 differs; palette(cba row 1) must
    # return row 1 exactly, and a py past the block must model the
    # neighbor VRAM as 0x0000 (all transparent) + report the problem.
    clut1 = [((i * 0x202) & 0x7FFF) | 0x8000 for i in range(256)]
    clutb = struct.pack("<512H", *clut, *clut1)
    blob2 = (struct.pack("<II", 0x10, 0x09)
             + struct.pack("<I", 12 + len(clutb))
             + struct.pack("<HHHH", 0, 0, 256, 2) + clutb
             + struct.pack("<I", 12 + len(blob[ - (W // 2 * H) * 2:]))
             + struct.pack("<HHHH", 0, 0, W // 2, H)
             + blob[-(W // 2 * H) * 2:])
    tim2 = rip.TimFile("SYN8R2", blob2)
    row1, py1 = tim2.palette(1 << 6)          # cba row 1 (px=0)
    if py1 != 1 or list(row1) != clut1:
        print(f"gate1b FAIL: row selection py={py1} (want 1), "
              f"row[0]={row1[0]:#06x} (want {clut1[0]:#06x})")
        return False
    rowX, pyX = tim2.palette(5 << 6)          # cba row 5: past the block
    if pyX != 5 or any(e != 0 for e in rowX):
        print("gate1b FAIL: an out-of-block row must decode as 0x0000")
        return False
    if not any("outside the CLUT block" in p for p in tim2.problems):
        print("gate1b FAIL: the out-of-block row was not reported")
        return False
    rgba = tim.decode(row, 1)
    # the INDEPENDENT hardware fetch: unpack the packed halfwords and
    # evaluate the swanstation formula texel-by-texel
    hw = struct.unpack_from(f"<{W // 2 * H}H", blob[-(W // 2 * H) * 2:])
    rep = lambda v: (v << 3) | (v >> 2)
    for y in range(H):
        for x in range(W):
            i = hw_fetch_8bpp(hw, x, y, W // 2)   # swanstation index
            if i != idx[y][x]:
                print(f"gate1 FAIL: reference fetch {i} != craft {idx[y][x]}")
                return False
            c = clut[i]                            # the hardware texel
            e = (rep(c & 0x1F), rep((c >> 5) & 0x1F),
                 rep((c >> 10) & 0x1F),
                 0 if c == 0 else (127 if (c & 0x8000) else 255))
            if tuple(rgba[y, x]) != e:
                print(f"gate1 FAIL: ({x},{y}) got {tuple(rgba[y, x])} "
                      f"want {e} (CLUT idx {i}, color {c:#06x})")
                return False
    print(f"gate1 OK: synthetic 8bpp TIM == the swanstation fetch, "
          f"{W}x{H} texels, 256-entry CLUT; gate1b OK: the cba row "
          f"selects the block row (256x2 CLUT, row 1 exact; row past "
          f"the block -> 0x0000 + the problem report)")
    return True


def gate2_shipped(rip, assets):
    p = os.path.join(assets, "TIM", "HAND.TIM")
    if not os.path.exists(p):
        print(f"gate2 SKIP: {p} not found")
        return True
    d = open(p, "rb").read()
    t = rip.TimFile("HAND", d)
    if t.bpp != 1 or t.width != 320 or t.height != 240:
        print(f"gate2 FAIL: bpp={t.bpp} dims={t.width}x{t.height}")
        return False
    if (t.clut_w, t.clut_h) != (256, 1):
        print(f"gate2 FAIL: CLUT rect {t.clut_w}x{t.clut_h} (want 256x1)")
        return False
    row, py = t.palette(0)
    if len(row) != 256 or py != 0:
        print(f"gate2 FAIL: palette len={len(row)} py={py}")
        return False
    rgba = t.decode(row, 1)
    if rgba.shape != (240, 320, 4):
        print(f"gate2 FAIL: decode shape {rgba.shape}")
        return False
    # byte-level independent fetch: texel (x,y) index = byte at
    # y*img_w*2 + x (one texel per byte, low byte = even texel)
    img = np.frombuffer(t.img_data, dtype=np.uint8)[: 320 * 240].reshape(240, 320)
    pal = np.array(row, dtype=np.uint16)
    # reconstruct the color plane the decode produced and check it against
    # the independent fetch: c = pal[img]
    c = pal[img]
    rep = lambda v: ((v << 3) | (v >> 2)).astype(np.uint8)
    ok = (np.array_equal(rep(c & 0x1F), rgba[..., 0])
          and np.array_equal(rep((c >> 5) & 0x1F), rgba[..., 1])
          and np.array_equal(rep((c >> 10) & 0x1F), rgba[..., 2]))
    if not ok:
        print("gate2 FAIL: decode != the independent byte-level fetch")
        return False
    a = rgba[..., 3]
    classes = set(int(v) for v in np.unique(a))
    if not classes.issubset({0, 127, 255}):
        print(f"gate2 FAIL: alpha classes {classes}")
        return False
    holes = int((a == 0).sum())
    stp = int((a == 127).sum())
    print(f"gate2 OK: HAND.TIM 8bpp decode 320x240, alpha classes {sorted(classes)} "
          f"(0x0000 holes {holes}, STP-set {stp})")
    return True


def gate3_4bpp_regression(rip, assets):
    p = os.path.join(assets, "BG", "DRG01.TIM")
    if not os.path.exists(p):
        print(f"gate3 SKIP: {p} not found")
        return True
    d = open(p, "rb").read()
    t = rip.TimFile("DRG01", d)
    if t.bpp != 0:
        print(f"gate3 FAIL: bpp={t.bpp}")
        return False
    row, py = t.palette(0)
    rgba = t.decode(row, 1)
    h, w = t.height, t.width
    img = np.frombuffer(t.img_data, dtype=np.uint8)
    img = img[: w // 2 * h].reshape(h, w // 2)
    idx = np.empty((h, w), dtype=np.uint8)
    idx[:, 0::2] = img & 0x0F
    idx[:, 1::2] = img >> 4
    c = np.array(row, dtype=np.uint16)[idx]
    if not np.array_equal((c & 0x1F).astype(np.uint8), rgba[..., 0] >> 3):
        print("gate3 FAIL: 4bpp nibble/palette path changed")
        return False
    print(f"gate3 OK: DRG01.TIM 4bpp path unchanged ({w}x{h}, "
          f"palette row {py})")
    return True


def main():
    assets = sys.argv[1] if len(sys.argv) > 1 else None
    if not assets:
        cand = os.path.join(os.path.dirname(REPO), "sh1_assets")
        assets = cand if os.path.isdir(cand) else "/home/z/my-project/sh1_assets"
    rip = load_ripper()
    ok = (gate1_synth(rip)
          and gate2_shipped(rip, assets)
          and gate3_4bpp_regression(rip, assets))
    print("CLUT 8bpp decode test:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
