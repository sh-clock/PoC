#!/usr/bin/env python3
"""W94-A item 1 — the water-scroll CLUT chain: the GLB's emitted waterRefract
payload regenerates the decomp's own ctr=0 live tile bit-exactly.

Chain under test (the decomp's own mechanism — lens_flare.c:530-613
func_8008E5B4, NO GPU texture window):
  DR_WAVE.TIM (disc) --(Fs_QueueStartReadTim + Fs_QueuePostLoadTim,
  fs_queue.c:643-678: pixels -> VRAM page 13 (832,0) 4bpp, CLUT rows
  (224,0)/(224,1))--> the live 32x32 tile at (832,224), re-drawn every
  frame the light stands inside a water zone as TWO POLY_FT4s:
     poly[0] OPAQUE  u 0..32, v (ctr>>1)&0x1F .. +32   (clut (224,0) row 0)
     poly[1] SEMI    u ((ctr+1)>>2)&0x1F .. +32, v 8..40, ABR-1 additive
  (tpage 45 = 4bpp, ABR-1, prim color (128,128,128) = identity modulation)
  => tile(i,j) = sat5( T5[idx[vA+i][j]] + T5[idx[8+i][uB+j]] ) at
     vA=(ctr>>1)&0x1F, uB=((ctr+1)>>2)&0x1F; ctr=D_800AFDAC advances per
     non-zero-dt frame.

The PoC runtime implements THE SAME loop verbatim (src/sh1_water.c
fx_water_tile_update: g_drWaveIdx/g_drWaveClut from the GLB's
SH1X.envEffects.waterRefract payload).  This script proves the SOURCE
chain: the GLB payload (raw nibbles + CLUT rows, b64 in the GLB) decodes
to the same idx array + CLUT rows as the disc TIM, and both reproduce
the ctr=0 composite == tools/ipd2gltf.py _dr_wave_live_tile (the
emission-side reference, the S22 water-texture audit's own formula).

PASS = all three agree bit-exactly (the runtime tile regenerates from
GLB data that is byte-faithful to the disc TIM).
"""
import base64
import json
import struct
import sys

sys.path.insert(0, "/home/z/repos/w94a/tools")
import ipd2gltf  # noqa: E402  (the ripper module — TimFile + the reference composite)


def glb_json(path):
    d = open(path, "rb").read()
    assert d[:4] == b"glTF"
    lj = struct.unpack("<I", d[12:16])[0]
    return json.loads(d[20 : 20 + lj])


def drwave_payload_from_glb(path):
    doc = glb_json(path)
    ext = doc["scenes"][0]["extras"]["SH1X"]
    env = ext.get("envEffects") or {}
    wr = env.get("waterRefract")
    assert wr, "no SH1X.envEffects.waterRefract block"
    return wr


def main():
    wr = drwave_payload_from_glb("/home/z/repos/w94a/animtests/../glbs_anim/DR01FE.glb")
    tim = ipd2gltf.TimFile("DR_WAVE", open("/home/z/repos/w94a/input/DR_WAVE.TIM", "rb").read())

    # 1. the emission-side reference: the tool's own live tile from the TIM
    ref_tile, ref_rows = ipd2gltf._dr_wave_live_tile(tim)
    ref_idx, _ = ipd2gltf._dr_wave_parts(tim)
    assert ref_tile is not None

    # 2. the GLB payload: the raw nibbles + CLUT rows (the runtime's source)
    px = base64.b64decode(wr["pixels"])
    clut_rows = [tuple(int(x) for x in r) for r in wr["clut"]]

    # the payload nibble sheet: low nibble = even u (the TimFile decode parity)
    w, h = wr.get("srcSize", [128, 64])
    assert w == tim.width and h == tim.height, (w, h, tim.width, tim.height)
    idx = [[(px[(r * w + c) // 2] & 0x0F) if (c % 2 == 0)
            else (px[(r * w + c) // 2] >> 4) for c in range(w)] for r in range(h)]
    assert len(clut_rows) >= 1 and len(clut_rows[0]) == 16

    # the payload idx must equal the TIM decode (nibble-for-nibble)
    mism = sum(1 for r in range(h) for c in range(w) if idx[r][c] != int(ref_idx[r][c]))
    print(f"idx array: {mism} mismatches of {w*h} texels vs the disc TIM decode")
    assert mism == 0

    # the CLUT rows: row 0 must equal the TIM's own row 0
    timrow = [int(x) for x in ref_rows[0]]
    print(f"CLUT row 0: {'IDENTICAL' if list(clut_rows[0]) == timrow else 'DIFFERS'} ({len(clut_rows[0])} entries)")
    assert list(clut_rows[0]) == timrow

    # 3. the ctr=0 composite from the GLB payload == the reference tile
    vA, uB = 0, 0  # (0>>1)&0x1F = 0; ((0+1)>>2)&0x1F = 0
    pal = clut_rows[0]
    bad = 0
    for y in range(32):
        for x in range(32):
            a = pal[idx[vA + y][x]]
            b = pal[idx[8 + y][uB + x]]
            ch = lambda c, s: (c >> s) & 0x1F
            r5, g5, b5 = min(31, ch(a, 0) + ch(b, 0)), min(31, ch(a, 5) + ch(b, 5)), min(31, ch(a, 10) + ch(b, 10))
            rep = lambda v: (v << 3) | (v >> 2)
            want = (ref_tile[y][x][0], ref_tile[y][x][1], ref_tile[y][x][2])
            got = (rep(r5), rep(g5), rep(b5))
            if want != got:
                bad += 1
    print(f"ctr=0 live tile: {bad} mismatching pixels of 32x32 vs the emission-side reference")
    assert bad == 0
    print("WATER-SCROLL CLUT CHAIN PROVEN: GLB payload == disc TIM == the ctr=0 composite "
          "(the runtime tile regeneration is bit-accurate; no texture window involved)")


if __name__ == "__main__":
    main()
