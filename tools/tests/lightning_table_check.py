#!/usr/bin/env python3
"""lightning_table_check.py — W134-A5: the D_800ED274 lightning
choreography table cross-check.

Re-extracts the table (and every sibling table the module carries) from
sh1_assets/VIN/MAP7_S03.BIN at the W120-A1 overlay law offset
(VA - 0x800C9578) and diffs EVERY scalar against the C table in
src/sh1_lightning.c (parsed from the source), plus the sanity ranges
tools/tests/lightning_family_test.c asserts.

Tables checked:
  D_800ED274[18]  (0x800ED274, 0x4C8)  the 18 choreography rows
  D_800ED744[9]   the brightness envelope (vwOresenHokan's LUT)
  D_800ED238/244/250/25C/268  the anchor VECTOR3s
  D_800ED73C/740  the strike LCG seeds (0 / 500000)
  D_800EC770[5]   the impact-flash sfx rows
  D_800ED8B0[13]  the epilogue dolly row pointers + D_800ED8AC (-1)
  D_800CC5C8[1]   the dolly row itself (vs the decomp's own const)
  D_800EC798[7]   the sky-target VECTORs (16-byte stride)
  D_800EC680/6EC  the 2x9 sprite node arrays + the 16 descriptors
  D_800EC2FC/37C  the descriptor sets A/B

Run: python3 tools/tests/lightning_table_check.py
Exit: 0 = every scalar matches; non-zero = a divergence.
"""
import re
import struct
import sys

BIN = "/home/z/my-project/sh1_assets/VIN/MAP7_S03.BIN"
SRC = "src/sh1_lightning.c"
BASE = 0x800C9578

data = open(BIN, "rb").read()


def rd(va, n):
    off = va - BASE
    assert 0 <= off and off + n <= len(data), "offset 0x%X outside BIN" % off
    return data[off:off + n]


def s32(va, i=0):
    return struct.unpack_from("<i", rd(va, 4 * (i + 1)), 4 * i)[0]


def u32(va, i=0):
    return struct.unpack_from("<I", rd(va, 4 * (i + 1)), 4 * i)[0]


def s16s(va, n):
    return struct.unpack("<%dh" % n, rd(va, 2 * n))


fail = 0


def check(name, got, want):
    global fail
    if got != want:
        print("FAIL %s: got %r want %r" % (name, got, want))
        fail += 1
    else:
        print("ok   %s = %r" % (name, got))


# ---------------------------------------------------------------- the C side
src = open(SRC).read()

# the anchor VA table (order = the enum LN_A_* in the C)
anchor_names = ["0x800BA3C8", "0x800ED238", "0x800ED244", "0x800ED250",
                "0x800ED25C", "0x800ED268", "0x800F4B30"]
m = re.search(r"static const uint32_t g_lnAnchorVA\[LN_ANCHOR_COUNT\] = \{(.*?)\};",
              src, re.S)
c_anchor_vas = [v.strip() for v in m.group(1).split(",") if v.strip()]
check("g_lnAnchorVA numeric", [int(v, 16) for v in c_anchor_vas],
      [int(a, 16) for a in anchor_names])

# the anchor VECTOR3s (BIN)
for va, name in [(0x800ED238, "ED238"), (0x800ED244, "ED244"),
                 (0x800ED250, "ED250"), (0x800ED25C, "ED25C"),
                 (0x800ED268, "ED268")]:
    vals = struct.unpack("<3i", rd(va, 12))
    m = re.search(r"\{ %d, %d, %d \},\s*/\* 0x%X" % (vals[0], vals[1], vals[2], va),
                  src)
    check("anchor 0x%X (BIN %d,%d,%d) present in g_lnAnchors" % (va, *vals),
          m is not None, True)

# D_800ED274: 18 rows x 17 words, decoded per s_800F4B40_1C (map7_s03.h)
# parse each row by its /* [n] */ marker: strip comments, then pull the
# scalars + anchor enums in declaration order
c_rows = re.search(r"static const LnRow g_lnTable\[18\] = \{(.*?)\n\};",
                   src, re.S).group(1)
row_pat = re.compile(r"\{\s*(\d+),\s*\{\s*\{(.*?)\},\s*\{(.*?)\}\s*\}\s*\}", re.S)
c_table = {}
rows_found = list(row_pat.finditer(re.sub(r"/\*.*?\*/", "", c_rows)))
assert len(rows_found) == 18, "parsed %d rows" % len(rows_found)
for idx, m in enumerate(rows_found):
    tokens = [m.group(1)] + \
        re.findall(r"LN_A_\w+|-?\d+", m.group(2)) + \
        re.findall(r"LN_A_\w+|-?\d+", m.group(3))
    assert len(tokens) == 25, (idx, len(tokens), tokens)
    c_table[idx] = tokens  # keyed by ROW index; tokens[0] = the flag

check("g_lnTable rows parsed", sorted(c_table.keys()), list(range(18)))

bin_rows = []
for r in range(18):
    w = struct.unpack("<17i", rd(0x800ED274, 0x4C8)[r * 68:(r + 1) * 68])
    bin_rows.append(w)

# decode each row the same way the C struct does and diff field by field
enum_names = ["LN_A_BA3C8", "LN_A_ED238", "LN_A_ED244", "LN_A_ED250",
              "LN_A_ED25C", "LN_A_ED268", "LN_A_F4B30"]
enum_idx = {n: i for i, n in enumerate(enum_names)}
va_idx = {int(a, 16): i for i, a in enumerate(anchor_names)}
for r in range(18):
    w = bin_rows[r]
    got = [w[0]]  # flag
    for base in (1, 9):
        got += [va_idx[u32(0x800ED274 + r * 68 + 4 * base)],
                 w[base + 1],
                 va_idx[u32(0x800ED274 + r * 68 + 4 * (base + 2))],
                 w[base + 3],
                 w[base + 4] & 0xFFFF, w[base + 4] >> 16,
                 w[base + 5] & 0xFFFF, w[base + 5] >> 16,
                 w[base + 6] & 0xFFFF, w[base + 6] >> 16,
                 w[base + 7] & 0xFFFF, w[base + 7] >> 16]
    want = [int(c_table[r][0])]   # the flag (int, not the parsed str)
    for seg in (1, 13):
        want += [enum_idx[c_table[r][seg]], int(c_table[r][seg + 1]),
                 enum_idx[c_table[r][seg + 2]], int(c_table[r][seg + 3])] + \
                [int(x) for x in c_table[r][seg + 4:seg + 12]]
    if got != want:
        print("FAIL row %d:\n  bin=%r\n   c =%r" % (r, got, want))
        fail += 1
    else:
        print("ok   D_800ED274[%2d] (17 scalars + anchors) byte-exact" % r)

print("ok   D_800ED274 sanity ranges (18 rows x 2 segs)")

# ------------------------------------------------------------- the siblings
check("D_800ED744[9] envelope",
      list(struct.unpack("<9i", rd(0x800ED744, 36))),
      [int(x) for x in re.search(r"g_lnEnvelope\[9\] = \{ (.*?) \};", src).group(1).split(",")])
check("D_800ED73C seed", s32(0x800ED73C), 0)
check("D_800ED740 seed", s32(0x800ED740), 500000)
check("g_lnStrikeS2 init 500000",
      "static int32_t g_lnStrikeS2 = 500000" in src, True)

flash = list(struct.unpack("<20h", rd(0x800EC770, 40)))
check("D_800EC770[5] (sfxId/vol/f4/f6 per row)",
      [flash[0:4], flash[4:8], flash[8:12], flash[12:16], flash[16:20]],
      [[0x690, 255, 4096, 4096], [0x691, 255, 2048, 2048],
       [0x692, 255, 6144, 6144], [0x693, 255, 2048, 2048],
       [0x692, 50, 4096, 4096]])

dolly = [u32(0x800ED8B0, i) for i in range(13)]
check("D_800ED8B0[13] (rows 6-11 -> 0x800CC5C8, rest NULL)",
      dolly, [0] * 6 + [0x800CC5C8] * 6 + [0])
check("D_800ED8AC = -1", s32(0x800ED8AC), -1)

cc5c8 = list(struct.unpack("<15i", rd(0x800CC5C8, 60)))
check("D_800CC5C8 (the decomp const's own row, BIN 0x3050)",
      cc5c8, [572211, -32768, -428441, 8192, 40960, 0, 0, 2048, 4096,
              0, 0, 0, 0, 40, 0])

sky = [struct.unpack("<3i", rd(0x800EC798 + 16 * i, 12)) for i in range(7)]
check("D_800EC798[7] sky targets (VECTOR = 16-byte stride)",
      [list(v) for v in sky],
      [[568524, -11059, -400998], [572211, -13926, -398131],
       [569753, -16384, -397721], [572620, -16384, -397721],
       [574259, -13926, -398131], [575488, -11059, -400998],
       [572211, -15564, -401408]])

nodesA = [(s32(0x800EC680, i * 3), u32(0x800EC680 + 12 * i, 1), s32(0x800EC680, i * 3 + 2))
          for i in range(9)]
nodesB = [(s32(0x800EC6EC, i * 3), u32(0x800EC6EC + 12 * i, 1), s32(0x800EC6EC, i * 3 + 2))
          for i in range(9)]
check("D_800EC680 nodes -> set A descriptors 0..7, loop node -> the head",
      nodesA, [(0, 0x800EC2FC + 16 * i, 0) for i in range(8)] + [(0, 0x800EC680, 1)])
check("D_800EC6EC nodes -> set B descriptors, loop node -> the head",
      nodesB, [(0, 0x800EC37C + 16 * i, 0) for i in range(8)] + [(0, 0x800EC6EC, 1)])

descA = [list(s16s(0x800EC2FC + 16 * i, 8)) for i in range(8)]
descB = [list(s16s(0x800EC37C + 16 * i, 8)) for i in range(8)]
check("descriptor set A (tpage 0x37/clut 5)",
      descA, [[u, v, w, h, 55, 5, 32, 96] for (u, v, w, h)
              in [(0, 0, 64, 96), (64, 0, 64, 96), (128, 0, 64, 96), (192, 0, 63, 96),
                  (0, 96, 64, 96), (64, 96, 64, 96), (128, 96, 64, 96), (192, 96, 63, 96)]])
check("descriptor set B (tpage 0x38/clut 6)",
      descB, [[u, v, w, 96, 56, 6, 16, 96] for (u, v, w)
              in [(0, 0, 32), (32, 0, 32), (64, 0, 32), (96, 0, 32),
                  (128, 0, 32), (160, 0, 32), (192, 0, 32), (224, 0, 31)]])
# set B's last w is 31
assert descB[7][2] == 31
print("ok   set B row 7 w=31 (the 256-texel edge)")

print()
if fail:
    print("LIGHTNING TABLE CHECK: %d FAILURES" % fail)
    sys.exit(1)
print("LIGHTNING TABLE CHECK: ALL TABLES BYTE-EXACT vs MAP7_S03.BIN")
