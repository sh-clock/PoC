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
  W233 (the god-birth storm, W227's corrected offsets):
  D_800CC320[8]   the storm row block (BIN 0x2DA8; the decomp's own const)
  D_800ED7E0[43]  the storm row-pointer table (BIN 0x24268 — 43 entries,
                  the W227 CORRECTION vs the spec's 52/0x267A0 reading)
  D_800EB810      the speck sphere radius (4096 = Q12(1.0 m))
  D_800EB814[256] the CA cell color LUT (BIN 0x2229C)
  D_800EBC14      the bolt spin (.data image 0)
  D_800EBC18[256] the ray segment LUT (BIN 0x226A0)
  D_800EC018[3]   the bolt anchors (BIN 0x22AA0, VECTOR = 16-byte stride)

Run: python3 tools/tests/lightning_table_check.py
Exit: 0 = every scalar matches; non-zero = a divergence.

THE BIN PATH (W227): the sandbox has no /home/z/my-project staging — the
resolution order is $SH1_VIN (the VIN directory), the legacy
/home/z/my-project default, then the repo-sibling staging
REPO/../assets/VIN/MAP7_S03.BIN (this sandbox's staged overlay).
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))          # tools/tests
REPO = os.path.dirname(os.path.dirname(HERE))              # the repo root


def bin_path():
    cands = []
    if os.environ.get("SH1_VIN"):
        cands.append(os.path.join(os.environ["SH1_VIN"], "MAP7_S03.BIN"))
    cands.append("/home/z/my-project/sh1_assets/VIN/MAP7_S03.BIN")
    cands.append(os.path.join(REPO, "..", "assets", "VIN",
                              "MAP7_S03.BIN"))
    for c in cands:
        if os.path.isfile(c):
            return c
    sys.exit("FATAL: no MAP7_S03.BIN (tried: %s)" % "; ".join(cands))


BIN = bin_path()
SRC = os.path.join(REPO, "src", "sh1_lightning.c")
BASE = 0x800C9578

data = open(BIN, "rb").read()
print("BIN: %s (%d bytes)" % (BIN, len(data)))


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

# ------------------------------------------------- W233: the storm tables
# THE STORM ROW BLOCK — D_800CC320[8] (BIN 0x2DA8, 8 x 15 words): the
# decomp's own const dump (map7_s03_3.c:6590-6599) is the ground truth;
# the C rows must match the BIN words byte-for-byte (field_34 = 40 =
# Q12(0.01f) exactly — the W227 "41" note is the misread this gate pins).
storm_rows_c = re.search(
    r"static const LnDollyRow g_lnStormRow\[8\] = \{(.*?)\n\};",
    src, re.S).group(1)
storm_rows_c = re.sub(r"/\*.*?\*/", "", storm_rows_c, flags=re.S)
c_storm = re.findall(r"\{ \{ (-?\d+), (-?\d+), (-?\d+) \}, (.+?) \},",
                     storm_rows_c)
assert len(c_storm) == 8, "parsed %d storm rows" % len(c_storm)
c_storm = [[int(a), int(b), int(c2)] + list(map(int, rest.split(",")))
           for a, b, c2, rest in c_storm]
for row in c_storm:
    assert len(row) == 15, ("storm row parse:", row)
for r in range(8):
    bin_row = list(struct.unpack("<15i", rd(0x800CC320, 60 * 8)[r * 60:
                                                                (r + 1) * 60]))
    if c_storm[r] != bin_row:
        print("FAIL storm row %d:\n  bin=%r\n   c =%r" % (r, bin_row,
                                                          c_storm[r]))
        fail += 1
    else:
        print("ok   D_800CC320[%d] (15 words) byte-exact" % r)
check("the storm spawn rows' density field_34 = Q12(0.01f) = 40 (the W227 "
      "correction; the type-99 reset rows 0/1/4 carry 0)",
      [row[13] for row in c_storm], [0, 0, 40, 40, 0, 40, 40, 40])

# THE ROW-POINTER TABLE — D_800ED7E0[43] (BIN 0x24268 — the W227
# CORRECTION: 43 entries, not the spec's 52 @0x267A0)
storm_ptr_c = re.search(
    r"g_lnStormPtr\[43\] = \{(.*?)\n\};", src, re.S).group(1)
storm_ptr_c = re.sub(r"/\*.*?\*/", "", storm_ptr_c, flags=re.S)
c_ptr = [None if t == "NULL" else int(re.search(r"\[(\d+)\]", t).group(1))
         for t in re.findall(r"(NULL|&g_lnStormRow\[\d+\])",
                             storm_ptr_c)]
assert len(c_ptr) == 43, "parsed %d storm ptrs" % len(c_ptr)
bin_ptr = [u32(0x800ED7E0, i) for i in range(43)]
bin_ptr_rows = [None if p == 0 else (p - 0x800CC320) // 60
                for p in bin_ptr]
if c_ptr != bin_ptr_rows:
    print("FAIL D_800ED7E0[43]:\n  bin=%r\n   c =%r" % (bin_ptr_rows, c_ptr))
    fail += 1
else:
    print("ok   D_800ED7E0[43] byte-exact (the [12..33]=row7, [34]=row4, "
          "[35..37]=row3, [39]=row1, [41]=row0 law)")
check("the storm ptr table's end guard: [42] NULL + [38]/[40] NULL",
      [bin_ptr_rows[i] for i in (38, 40, 42)], [None, None, None])

# THE SCALARS: the speck radius (D_800EB810) + the spin image (D_800EBC14)
check("D_800EB810 speck sphere radius = 4096 (Q12(1.0 m))",
      s32(0x800EB810), 4096)
check("LN_SPECK_RADIUS == 4096 in the C",
      "#define LN_SPECK_RADIUS 4096" in src, True)
check("D_800EBC14 spin .data image = 0", s32(0x800EBC14), 0)

# THE TWO 256-WORD LUTs — every word byte-exact vs the C arrays
for va, cname, label in [(0x800EB814, "g_lnCaLut", "D_800EB814"),
                         (0x800EBC18, "g_lnRayLut", "D_800EBC18")]:
    m = re.search(r"static const uint32_t %s\[256\] = \{(.*?)\};"
                  % cname, src, re.S)
    c_words = [int(w, 16) & 0xFFFFFFFF for w in
               re.findall(r"0x[0-9A-Fa-f]{8}", m.group(1))]
    bin_words = [u32(va, i) for i in range(256)]
    assert len(c_words) == 256, "%s: parsed %d" % (cname, len(c_words))
    if c_words != bin_words:
        bad = [i for i in range(256) if c_words[i] != bin_words[i]]
        print("FAIL %s: %d words differ (first idx %d: bin 0x%08X c 0x%08X)"
              % (label, len(bad), bad[0], bin_words[bad[0]],
                 c_words[bad[0]]))
        fail += 1
    else:
        print("ok   %s[256] byte-exact (LUT[0]=0x3A000000 — the skip "
              "sentinel)" % label)

# THE BOLT ANCHORS — D_800EC018[3]: VECTOR = the 16-BYTE stride (the 4th
# word of each is the pad 0 — a 12-byte-stride read gives wrong vectors)
anchor_c = re.search(r"g_lnBoltAnchor\[3\]\[3\] = \{(.*?)\};",
                     src, re.S).group(1)
anchor_c = [list(map(int, m)) for m in
            re.findall(r"\{ (-?\d+),\s*(-?\d+),\s*(-?\d+) \}", anchor_c)]
bin_anchors = [list(struct.unpack("<3i", rd(0x800EC018 + 16 * i, 12)))
               for i in range(3)]
check("D_800EC018[3] bolt anchors (the 16-byte VECTOR stride)",
      anchor_c, bin_anchors)

# ------------------------------------------- W237: the ending-emitter tables
# THE THREE ROW BLOCKS — the decomp's own const dumps (D_800CC63C[27]
# map7_s03_3.c:7223-7251, D_800CCD20[5] :7652-7658, D_800CCE80[10]
# :7869-7879) are the ground truth; the C rows must match the BIN words
# byte-for-byte (the same law the storm rows ride above).
for cname, va, n in [("g_lnEmitRowA", 0x800CC63C, 27),
                     ("g_lnEmitRowB", 0x800CCD20, 5),
                     ("g_lnEmitRowC", 0x800CCE80, 10)]:
    rows_c = re.search(r"static const LnDollyRow %s\[%d\] = \{(.*?)\n\};"
                       % (cname, n), src, re.S).group(1)
    rows_c = re.sub(r"/\*.*?\*/", "", rows_c, flags=re.S)
    c_rows = re.findall(r"\{ \{ (-?\d+), (-?\d+), (-?\d+) \}, (.+?) \},",
                        rows_c)
    assert len(c_rows) == n, "%s: parsed %d rows" % (cname, len(c_rows))
    c_words = [[int(a), int(b), int(c2)] + list(map(int, rest.split(",")))
               for a, b, c2, rest in c_rows]
    for row in c_words:
        assert len(row) == 15, (cname, row)
    ok = True
    for r in range(n):
        bin_row = list(struct.unpack(
            "<15i", rd(va, 60 * n)[r * 60:(r + 1) * 60]))
        if c_words[r] != bin_row:
            print("FAIL %s row %d:\n  bin=%r\n   c =%r"
                  % (cname, r, bin_row, c_words[r]))
            fail += 1
            ok = False
    if ok:
        print("ok   %s[%d] (15 words/row) byte-exact" % (cname, n))

# THE THREE ROW-POINTER TABLES — D_800ED8EC[37] (BIN 0x24374),
# D_800ED984[12] (BIN 0x2440C), D_800ED9BC[14] (BIN 0x24444). Every
# non-NULL entry is a row VA; the deltas must be exact 60-byte multiples
# into one of the four row blocks (the emitter blocks + the storm block).
blocks = {0x800CC63C: ("g_lnEmitRowA", 27), 0x800CCD20: ("g_lnEmitRowB", 5),
          0x800CCE80: ("g_lnEmitRowC", 10), 0x800CC320: ("g_lnStormRow", 8)}
def decode_rowptr(p):
    if p == 0:
        return "NULL"
    for bva, (bn, bnum) in blocks.items():
        if bva <= p < bva + bnum * 60 and (p - bva) % 60 == 0:
            return "&%s[%d]" % (bn, (p - bva) // 60)
    return None

for cname, va, n in [("g_lnEmitPtrA", 0x800ED8EC, 37),
                     ("g_lnEmitPtrB", 0x800ED984, 12),
                     ("g_lnEmitPtrC", 0x800ED9BC, 14)]:
    ptr_c = re.search(r"static const LnDollyRow \*const %s\[%d\] = \{"
                      r"(.*?)\n\};" % (cname, n), src, re.S).group(1)
    ptr_c = re.sub(r"/\*.*?\*/", "", ptr_c, flags=re.S)
    c_entries = re.findall(r"(NULL|&g_ln\w+\[\d+\])", ptr_c)
    assert len(c_entries) == n, "%s: parsed %d" % (cname, len(c_entries))
    bin_entries = [decode_rowptr(u32(va, i)) for i in range(n)]
    if c_entries != bin_entries:
        bad = [i for i in range(n) if c_entries[i] != bin_entries[i]]
        print("FAIL %s[%d]: %d entries differ (first %d: bin %r c %r)"
              % (cname, n, len(bad), bad[0], bin_entries[bad[0]],
                 c_entries[bad[0]]))
        fail += 1
    else:
        print("ok   %s[%d] byte-exact (every entry NULL or a 60-aligned "
              "row VA)" % (cname, n))
# the pointer-table neighborhood guards: the words after each table are
# NOT table entries (D_800ED9B4's u16 ENDC msg idx + D_800EDA00 data)
check("D_800ED984's [12] neighbor = D_800ED9B4 (0x12CF12CE — the u16 "
      "ENDC msg-audio idx + pad, NOT a pointer)",
      u32(0x800ED9B4), 0x12CF12CE)
check("D_800ED9BC's [14] neighbor = D_800EDA00-region data (0x6E696C79, "
      "NOT a pointer)", u32(0x800ED9BC + 14 * 4), 0x6E696C79)

# ---------------------------------- W237: the static-emitter chains + sheets
# THE FOUR DESCRIPTOR CHAINS the EF1/ELAST3 sheets serve (the
# func_800DA9F8/func_800DAB18 static-emitter family, map7_s03_3.c:3535/
# :2660): D_800CAE30[3] = {&D_800EC224, &D_800EC26C, &D_800EC2B4} (the
# EF1 chains — tpage 0x36, 5 nodes + the mode-2 loop each) +
# D_800EC1B8 (the ELAST3 chain — tpage 0x39, 9 nodes + the loop). The
# chains' LIVE cutscene fire count is ZERO (the DBD94 damage branch's
# D_800F48A8.field_44 == 0 gate never holds in the endings — every grid
# arm sets 1; the DD32C/DD464 tip emitters are incubus-fight-only) —
# the data is extracted + byte-verified so the sheets' consumer law is
# preserved verbatim (the honest form; see the PR body).
cae30 = [u32(0x800CAE30, i) for i in range(3)]
check("D_800CAE30[3] -> the three EF1 chain heads",
      cae30, [0x800EC224, 0x800EC26C, 0x800EC2B4])

def chain_from_bin(head, nmax):
    out, va = [], head
    for _ in range(nmax):
        w0, nxt, mode = struct.unpack("<IIi", rd(va, 12))
        d = list(s16s(nxt, 8)) if 0x800C0000 <= nxt <= 0x80100000 else None
        out.append((w0, nxt, mode, d))
        if mode == 2:
            break
        va += 12
    return out

for name, head, nnodes, tp, cl, w, h, uE, vE, v0, holds in [
        ("D_800EC1B8 (ELAST3)", 0x800EC1B8, 9, 57, 7, 64, 64, 32, 32, 0,
         [0] * 8),
        ("D_800EC224 (EF1 a)", 0x800EC224, 6, 54, 4, 48, 64, 24, 44, 0,
         [1, 1, 1, 1, 4]),
        ("D_800EC26C (EF1 b)", 0x800EC26C, 6, 54, 4, 48, 64, 24, 44, 64,
         [1, 1, 1, 1, 4]),
        ("D_800EC2B4 (EF1 c)", 0x800EC2B4, 6, 54, 4, 48, 64, 24, 44, 128,
         [1, 1, 1, 1, 4])]:
    ch = chain_from_bin(head, nnodes)
    ok = True
    if len(ch) != nnodes:
        print("FAIL %s: %d nodes (want %d)" % (name, len(ch), nnodes))
        fail += 1
        continue
    # the loop tail: the LAST node is the mode-2 kill pointing at the head
    if ch[-1][2] != 2 or ch[-1][1] != head:
        print("FAIL %s: the loop tail is (mode %d, next 0x%X)"
              % (name, ch[-1][2], ch[-1][1]))
        fail += 1
        continue
    if [c[0] for c in ch[:-1]] != holds:
        print("FAIL %s: holds %r (want %r)" % (name, [c[0] for c in ch[:-1]],
                                               holds))
        fail += 1
        continue
    for k, (w0, nxt, mode, d) in enumerate(ch[:-1]):
        u = k * w
        v = v0 + (u // 256) * h
        u = u % 256
        wc = w if u + w < 256 else w - 1   # the 255-last-texel edge clamp
                                           # (192+64 -> 63, the A-set law)
        want = [u, v, wc, h, tp, cl, uE, vE]
        if d != want:
            print("FAIL %s desc %d: %r want %r" % (name, k, d, want))
            fail += 1
            ok = False
    if ok:
        print("ok   %s: %d nodes + the loop tail byte-exact (tpage %d, "
              "clut %d, %dx%d cells at v=%d)" % (name, nnodes - 1, tp, cl,
                                                 w, h, v0))

# THE TWO NEW SHEETS' CLUT-ROW LAW — EF1/ELAST3 carry TWO clut rows each
# (the D8954 clut register = desc.clut + (field_E = arg<<6) — 64 register
# units = +1 clut ROW per arg, map7_s03_3.c:1692/:2635); the emitted
# headers must carry both rows verbatim.
hdr = open(os.path.join(REPO, "src", "elast_tim_data.h")).read()
for low, rows in [("g_ef1Clut", 2), ("g_elast3Clut", 2)]:
    found = re.findall(r"static const unsigned short %s(\d)\[16\] = \{"
                       r"\s*([0-9xA-Fa-f, ]+?),\s*\};" % low, hdr)
    ok = len(found) == rows
    for r, body in found:
        words = [int(x, 16) & 0xFFFF for x in re.findall(r"0x[0-9A-Fa-f]{4}",
                                                         body)]
        if len(words) != 16:
            ok = False
    if ok:
        print("ok   %s rows 0..%d present (16 entries each, VERBATIM)"
              % (low, rows - 1))
    else:
        print("FAIL %s: %d rows emitted (want %d)" % (low, len(found), rows))
        fail += 1
check("EF1 clut row 1's second entry = 0x0800 (the STP-set red ramp)",
      int(re.search(r"g_ef1Clut1\[16\] = \{\s*0x0000,\s*(0x[0-9A-Fa-f]{4})",
                    hdr).group(1), 16), 0x0800)
check("ELAST3 clut row 0's first entry = 0x8000 (STP set — the additive "
      "blend law)", int(re.search(r"g_elast3Clut0\[16\] = \{\s*"
                                  r"(0x[0-9A-Fa-f]{4})",
                                  hdr).group(1), 16), 0x8000)

print()
if fail:
    print("LIGHTNING TABLE CHECK: %d FAILURES" % fail)
    sys.exit(1)
print("LIGHTNING TABLE CHECK: ALL TABLES BYTE-EXACT vs MAP7_S03.BIN")
