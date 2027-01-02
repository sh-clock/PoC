#!/usr/bin/env python3
"""gen_credits_table.py — W222-A4: the STAFF ROLL data extractor.

The credits roll's text/data lives in VIN/STF_ROLL.BIN — a PS1 overlay
blob loaded by GameFs_StfRollBinLoad (credits_init.c:36-43:
Fs_QueueStartRead(FILE_VIN_STF_ROLL_BIN, FS_BUFFER_1) + FONT24.TIM via
func_800917C0) at RAM base FS_BUFFER_1 = 0x801E2600 (fs_queue.h:41).
The decomp's screens/stf_roll/stringtable.h + widthtable.h are the
COMPILED-IN twin of the same rodata (credits.c:364 `#include
"stringtable.h"` -> g_CreditList[400], :383 `#include "widthtable.h"`
-> g_Credits_Widths[256]); this tool re-derives the tables from the DISC
FILE so the PoC's data carries the file's own provenance (the generated
header cites both).

BIN layout (verified by signature probes, 2027-01-02):
  0x0000  overlay header: {0, 0} + 15 code pointers (0x801E2FFC.. the
          credits.c function family) — not consumed here
  0x0044  the string heap (g_CreditEmptyLine + the credit lines, in
          compiler order — the heap is NOT list order; the pointer
          array below owns the order)
  0x35D0  D_801E5BD0 — the tail "1999 KONAMI ..." KCET-font string
          (byte prefix d0 d0 f0 a0 a1 a2 a2 a2 bf ...)
  0x2FE4  g_CreditList[400] — 400 little-endian u32 pointers, each
          (base 0x801E2600) into the string heap; ends directly at
  0x3620  D_801E5C20 = 400 (s32, the row count the scroller clamps to)
  0x3624  g_Credits_Widths[256] (s16, the per-charCode advance table;
          signature: idx 8 = -6, idx 9 = 16, idx 16..23 = 1,2,4,8,16,
          32,64,128, idx 24..31 = the negated run)

Output: src/sh1_credits_data.h (the 400 rows with the raw control-code
bytes, the tail string, the widths table) — following the TIM extractor
pattern (tools/extract_fire_tim.py: file in, C header out, cites in the
banner).  The per-ending params D_801E5558 (XA id / scrollDelay /
roll length) and the g_Credits_Colors rows are ENGINE CODE constants
(credits.c:17-54/:385-403), ported verbatim in sh1_credits.c itself —
not re-derived from the file.

Usage:
  python3 tools/gen_credits_table.py <VIN/STF_ROLL.BIN> [out header]
"""
import struct
import sys

BASE = 0x801E2600          # FS_BUFFER_1 (fs_queue.h:41)
N_LINES = 400              # D_801E5C20 (credits.c:381) — the clamp
N_LIST = 401               # the array's own slots ([0]/[400] = empty)


def die(msg):
    sys.stderr.write("gen_credits_table: %s\n" % msg)
    sys.exit(1)


def find_widths(data):
    """Locate g_Credits_Widths[256] by its signature (see banner)."""
    sig = struct.pack('<8h', 0, 0, 0, 0, 0, 0, 0, 0) + \
        struct.pack('<hh', -6, 16) + struct.pack('<6h', 0, 0, 0, 0, 0, 0) + \
        struct.pack('<8h', 1, 2, 4, 8, 16, 32, 64, 128) + \
        struct.pack('<8h', -1, -2, -4, -8, -16, -32, -64, -128)
    off = data.find(sig)
    if off < 0:
        die("widths signature not found (is this really VIN/STF_ROLL.BIN?)")
    # sanity: the tail of the table is zeros except idx 184..191 = the
    # KCET second-set widths (widthtable.h:190-197: 5,13,15,13,12,9,11,5);
    # the runtime-mutated centering slots (208+) are zero in the FILE copy
    tail = struct.unpack_from('<80h', data, off + 176 * 2)
    want = (0,) * 8 + (5, 13, 15, 13, 12, 9, 11, 5) + (0,) * 64
    if tail != want:
        die("widths candidate at 0x%x has an unexpected tail" % off)
    return off


def find_credit_list(data, widths_off, tail_off):
    """g_CreditList — 401 entries sitting immediately BEFORE the
    D_801E5BD0 tail string (the rodata order: string heap, g_CreditList,
    D_801E5BD0, the count s32 400, then g_Credits_Widths — credits.c:364/
    :381/:383 order).  THE 401-LAYOUT LAW (probed): entry [0] and entry
    [400] carry pointer VALUE 0 — not NULL but g_CreditEmptyLine, the
    empty string at overlay offset 0 (the file's first two bytes are
    00 00; the decomp twin renumbers, its [0] = this array's [1]).
    The scroller clamps its index to D_801E5C20 - 1 = 399, so rows
    1..399 are the visible roll."""
    cnt_off = widths_off - 4
    (cnt,) = struct.unpack_from('<i', data, cnt_off)
    if cnt != N_LINES:
        die("row count at 0x%x is %d, expected %d" % (cnt_off, cnt, N_LINES))
    list_off = tail_off - 4 * (N_LIST)
    if list_off < 0x44:
        die("g_CreditList base 0x%X inside the header" % list_off)
    ptrs = []
    for i in range(N_LIST):
        (p,) = struct.unpack_from('<I', data, list_off + 4 * i)
        rel = 0 if p == 0 else p - BASE
        if rel < 0 or rel >= len(data):
            die("g_CreditList[%d] pointer 0x%x out of file" % (i, p))
        if rel == 0 and i not in (0, N_LIST - 1):
            die("g_CreditList[%d] is the offset-0 empty string (layout drift)" % i)
        ptrs.append(rel)
    return list_off, ptrs


def c_string_at(data, off):
    end = data.find(b'\x00', off)
    if end < 0:
        die("unterminated string at 0x%x" % off)
    return data[off:end]


def c_bytes_literal(b):
    # every \xXX escape lives in its own concatenated string piece -- a
    # hex escape followed by a hex-digit char would otherwise swallow it
    # ("\xD0Executive" lexes as \xD0E: the C "hex escape sequence out of
    # range" trap)
    pieces = []
    cur = []

    def flush():
        if cur:
            pieces.append('"' + ''.join(cur) + '"')
            del cur[:]

    for ch in b:
        if 32 <= ch < 127 and ch not in (34, 92, 63):  # ", \, ?
            cur.append(chr(ch))
        elif ch == 34:
            cur.append('\\"')
        elif ch == 92:
            cur.append('\\\\')
        else:
            flush()
            pieces.append('"\\x%02X"' % ch)
    flush()
    if not pieces:
        return '""'
    return " ".join(pieces)


def main():
    if len(sys.argv) < 2:
        die(__doc__)
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "src/sh1_credits_data.h"
    data = open(src, 'rb').read()
    if len(data) < 0x3824:
        die("file too small (%d bytes) for the STF_ROLL overlay" % len(data))

    widths_off = find_widths(data)

    # D_801E5BD0 — the tail KCET-font string (credits.c:450-461 twin)
    tail_sig = bytes([0xD0, 0xD0, 0xF0, 0xA0, 0xA1, 0xA2, 0xA2, 0xA2, 0xBF])
    tail_off = data.find(tail_sig)
    if tail_off < 0:
        die("D_801E5BD0 tail-string signature not found")
    tail_end = data.find(b'\x00\x00\x00\x00', tail_off)
    if tail_end < 0 or tail_end + 4 - tail_off != 80:
        die("D_801E5BD0 tail string is %d bytes, expected 80 (stringtable.h:450-461)"
            % (tail_end + 4 - tail_off if tail_end >= 0 else -1))
    tail = data[tail_off:tail_end] + b'\x00'

    list_off, ptrs = find_credit_list(data, widths_off, tail_off)
    widths = struct.unpack_from('<256h', data, widths_off)

    # the shared empty line (g_CreditEmptyLine, at overlay offset 0)
    empty_rel = 0
    empties = sum(1 for p in ptrs if p == empty_rel)

    rows = [b"" if p == 0 else c_string_at(data, p) for p in ptrs]

    with open(out, 'w') as f:
        f.write("/* sh1_credits_data.h — the STAFF ROLL data tables.\n")
        f.write(" * Generated by tools/gen_credits_table.py from\n")
        f.write(" * %s (%d bytes) — the VIN/STF_ROLL.BIN overlay\n" % (src, len(data)))
        f.write(" * (GameFs_StfRollBinLoad, credits_init.c:36-43; loaded at\n")
        f.write(" * FS_BUFFER_1 = 0x801E2600, fs_queue.h:41).  The decomp twin is\n")
        f.write(" * screens/stf_roll/stringtable.h + widthtable.h (compiled-in\n")
        f.write(" * rodata, credits.c:364/:383).\n")
        f.write(" *\n")
        f.write(" * File offsets (signature-probed): g_CreditList[401] @ 0x%X,\n" % list_off)
        f.write(" * D_801E5C20 = 400 @ 0x%X, g_Credits_Widths[256] @ 0x%X,\n"
                % (widths_off - 4, widths_off))
        f.write(" * D_801E5BD0 tail @ 0x%X.\n" % tail_off)
        f.write(" *\n")
        f.write(" * Control codes (the Credits_TextDraw law, credits.c:1001-1181):\n")
        f.write(" *  1..7    g_Credits_Colors rows (credits.c:385)\n")
        f.write(" *  8/9     advance -6 / +16 (widths[8]/widths[9])\n")
        f.write(" *  16..23  advance +1,+2,+4,+8,+16,+32,+64,+128\n")
        f.write(" *  24..31  advance -1,-2,-4,-8,-16,-32,-64,-128 (kerning)\n")
        f.write(" *  33..132 the 24x24 FONT24 glyph grid ('!'..chr(132))\n")
        f.write(" *  160..175 / 184..190 the KCET logo 16x16 glyph runs\n")
        f.write(" *  208..215 centering: writes widths[+16]=w/2, [+32]=-w/2,\n")
        f.write(" *           [+24]=w, [+40]=-w (the scan skips 224..255)\n")
        f.write(" *  216..223 the centering scan terminators (0xD8..0xDF)\n")
        f.write(" *  224..255 zero-advance markers (0xF0 = the -w/2 half-step\n")
        f.write(" *           read the 0xD0 run just wrote -> centered line)\n")
        f.write(" */\n")
        f.write("#ifndef SH1_CREDITS_DATA_H\n#define SH1_CREDITS_DATA_H\n\n")
        f.write("#define SH1_CREDITS_N_LINES %d  /* D_801E5C20 (credits.c:381) */\n"
                % N_LINES)
        f.write("#define SH1_CREDITS_N_LIST %d    /* the array's own slots */\n\n"
                % N_LIST)
        f.write("/* g_CreditList[] — %d slots (%d the empty line at overlay\n"
                % (N_LIST, empties))
        f.write(" * offset 0, g_CreditEmptyLine); the scroller clamps its index\n")
        f.write(" * to SH1_CREDITS_N_LINES-1 = 399 (credits.c:470-473). */\n")
        f.write("static const char *\n")
        f.write("    g_CreditList[SH1_CREDITS_N_LIST] = {\n")
        for r in rows:
            f.write("        %s,\n" % c_bytes_literal(r))
        f.write("};\n\n")
        f.write("/* D_801E5BD0 — the roll's tail line, the KCET logo font run\n")
        f.write(" * (drawn when the tail Y enters the screen, credits.c:520-524;\n")
        f.write(" * the KCET glyph codes map to ASCII via D_801E5E5C/D_801E5E6C,\n")
        f.write(" * credits.c:405-415). */\n")
        f.write("static const char g_CreditsTailLine[] = %s;\n\n"
                % c_bytes_literal(tail))
        f.write("/* g_Credits_Widths[256] — the per-charCode advance table\n")
        f.write(" * (widthtable.h; the LIVE copy is mutated by the centering\n")
        f.write(" * codes — sh1_credits.c keeps its own mutable copy). */\n")
        f.write("static const short g_Credits_Widths[256] = {\n")
        for i in range(0, 256, 8):
            f.write("    " + ", ".join("%d" % v for v in widths[i:i + 8]) + ",\n")
        f.write("};\n\n#endif /* SH1_CREDITS_DATA_H */\n")
    print("gen_credits_table: %d rows (%d empty), widths @ 0x%X, tail @ 0x%X -> %s"
          % (N_LINES, empties, widths_off, tail_off, out))
    # a couple of content spot-checks against the decomp stringtable
    checks = {
        1: b"\xD0\xF0Executive Producer\xD8",
        4: b"\xD0\xF0Makoto Y\x18ano\xD8",
        397: b"\xD0\xF0Emi Kori\xD8",
    }
    for idx, want in checks.items():
        if rows[idx] != want:
            die("row %d mismatch: %r != %r" % (idx, rows[idx], want))
    print("gen_credits_table: content spot-checks PASS (rows 1/4/397)")


if __name__ == "__main__":
    main()
