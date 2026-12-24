#!/usr/bin/env python3
"""inflate_repeat_overrun_test.py — W154 gate: the dynamic-block LENGTH-
REPEAT OVERRUN law of src/sh1_inflate.c.

THE BUG (pre-W154): inflate_dynamic's repeat codes (16: copy-prev 3..6,
17: zeros 3..10, 18: zeros 11..138) were emitted with
    while (rep-- && n < nlit + ndist) lengths[n++] = ...;
i.e. a repeat that would run PAST nlit+ndist was silently TRUNCATED and
the decode continued — accepting malformed streams the reference decoders
REJECT:
  - puff.c (inflate_dynamic):  "if (index + symbol > nlen + ndist)
                               return -6;   /* too many lengths! */"
  - zlib (inftrees.c/inflate.c): "invalid bit length repeat" /
    "too many length or distance symbols" (state->have + copy >
    state->nlen + state->ndist -> error).
The file's own header claims "puff.c construct() / zlib inftrees.c
acceptance semantics" — the acceptance law must hold on the length READ
too, not just the tree build.

THE LAW: reject when n + rep > nlit + ndist; the EXACT fill (==) stays
legal (puff accepts index + symbol == nlen + ndist).

GATES
  R1  the shipped form: the 'if (n + rep > nlit + ndist) { s->failed = 1;
      return 0; }' guard present at all THREE repeat arms; the truncating
      'while (rep-- && n < nlit + ndist)' forms GONE.
  R2  OVERRUN REJECT (18-arm): a dynamic header (nlit=257, ndist=1) whose
      length stream is 1 x CL-'1', 18-rep(138), 18-rep(138) -> 1+138+138
      = 277 > 258: Python zlib MUST reject the stream (the reference law)
      AND the C harness (the REAL sh1_inflate.c) MUST reject (exit 1).
  R3  OVERRUN REJECT (16-arm): 1, 18(138), 18(117) -> 256, then 16-rep(6)
      -> 262 > 258: zlib rejects, C rejects.
  R4  OVERRUN REJECT (17-arm): 1, 18(138), 18(117) -> 256, then 17-rep(10)
      -> 266 > 258: zlib rejects, C rejects.
  R5  EXACT-FILL CONTROL (== is legal): 1, 18(138), 18(117), 1, 1 ->
      exactly 258 — the PR-A craft (zlib-verified legal; its own gate
      covers the full decode). Here: C must ACCEPT (exit 0).
  R6  PLAIN-LENGTH OVERFILL still bounded: a 259th plain CL length can
      never be written (the while (n < nlit+ndist) loop bound) — the
      stream just ends the loop early; the decode continues to the tree
      build (and fails there on the incomplete tree, as zlib does).

Usage: python3 tools/tests/inflate_repeat_overrun_test.py   (exit 0 = PASS)
"""
import os, subprocess, sys, tempfile, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "src", "sh1_inflate.c")
HARNESS = os.path.join(ROOT, "tools", "tests", "inflate_stored_boundary_harness.c")

class BitW:
    def __init__(self):
        self.bits = []
    def put(self, val, n):
        for i in range(n):
            self.bits.append((val >> i) & 1)
    def put_code(self, code, n):
        for i in range(n - 1, -1, -1):
            self.bits.append((code >> i) & 1)
    def bytes(self):
        out = bytearray()
        for i in range(0, len(self.bits), 8):
            b = 0
            for j, bit in enumerate(self.bits[i:i+8]):
                b |= bit << j
            out.append(b)
        return bytes(out)

# the PR-A dynamic-block skeleton: CL tree = {0:2, 1:2, 17:2, 18:2} bits,
# nlit=257, ndist=1, ncode=18
# CL tree: sym0 = 1 bit (code 0); syms 1,16,17,18 = 3 bits (codes 100,101,110,111)
# — a COMPLETE tree covering all four repeat symbols (canonical assignment)
CLC = {0: (1, 0b0), 1: (3, 0b100), 16: (3, 0b101), 17: (3, 0b110), 18: (3, 0b111)}
CL_LENGTHS = {16:3, 17:3, 18:3, 0:1, 8:0, 7:0, 9:0, 6:0, 10:0, 5:0,
              11:0, 4:0, 12:0, 3:0, 13:0, 2:0, 14:0, 1:3}
ORDER = [16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15]

def craft_seq(length_events, tail_bits=None):
    """length_events: list of ('l', sym) | ('r18', rep) | ('r17', rep) |
    ('r16', rep) emitted via the CL tree. The stream ends right after the
    given events (tail_bits may append raw bits)."""
    w = BitW()
    w.put(0, 1)                      # final=0
    w.put(2, 2)                      # dynamic
    w.put(0, 5)                      # nlit  = 257
    w.put(0, 5)                      # ndist = 1
    w.put(14, 4)                     # ncode = 18
    for sym in ORDER[:18]:
        w.put(CL_LENGTHS[sym], 3)
    for ev in length_events:
        if ev[0] == "l":
            w.put_code(CLC[ev[1]][1], CLC[ev[1]][0])
        elif ev[0] == "r18":
            w.put_code(CLC[18][1], CLC[18][0]); w.put(ev[1] - 11, 7)
        elif ev[0] == "r17":
            w.put_code(CLC[17][1], CLC[17][0]); w.put(ev[1] - 3, 3)
        elif ev[0] == "r16":
            w.put_code(CLC[16][1], CLC[16][0]); w.put(ev[1] - 3, 2)
        if tail_bits is None:
            pass
    body = w.bytes() if tail_bits is None else None
    return b"\x78\x01" + w.bytes()

def build_harness():
    cc = os.environ.get("CC", "cc")
    exe = "/tmp/w154_infrepeat"
    cmd = [cc, "-O2", "-std=c99", "-Wall", "-Wextra", "-Wno-unused-function",
           "-I", os.path.join(ROOT, "src"), "-o", exe, HARNESS, "-lm"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr); print("FAIL  harness build"); return None
    return exe

def run_c(exe, stream):
    with tempfile.NamedTemporaryFile(delete=False, suffix=".z") as tf:
        tf.write(stream); path = tf.name
    rc = subprocess.run([exe, path]).returncode
    os.unlink(path)
    return rc

def zlib_rejects(stream):
    try:
        zlib.decompress(stream)
        return False
    except zlib.error:
        return True

def main():
    fails = 0
    print("== R1: the shipped form ==")
    src = open(SRC).read()
    guards = src.count("if (n + rep > nlit + ndist) { s->failed = 1; return 0; }")
    trunc = "while (rep-- && n < nlit + ndist)" in src
    print(("PASS" if guards == 3 else "FAIL"), f"the overrun guard present at all 3 repeat arms (found {guards})")
    print(("PASS" if not trunc else "FAIL"), "the truncating while-form is gone")
    fails += (guards != 3) + trunc

    exe = build_harness()
    if not exe: sys.exit(1)

    print("== R2: 18-arm overrun (1+138+138 = 277 > 258) ==")
    s = craft_seq([("l", 1), ("r18", 138), ("r18", 138)])
    zr, cr = zlib_rejects(s), run_c(exe, s)
    print(("PASS" if zr else "FAIL"), f"Python zlib rejects the stream (reference law): {zr}")
    print(("PASS" if cr == 1 else "FAIL"), f"C (the REAL sh1_inflate.c) rejects: rc={cr}")
    fails += (not zr) + (cr != 1)

    print("== R3: 16-arm overrun (256 + 6 = 262 > 258) ==")
    s = craft_seq([("l", 1), ("r18", 138), ("r18", 117), ("r16", 6)])
    zr, cr = zlib_rejects(s), run_c(exe, s)
    print(("PASS" if zr else "FAIL"), f"Python zlib rejects: {zr}")
    print(("PASS" if cr == 1 else "FAIL"), f"C rejects: rc={cr}")
    fails += (not zr) + (cr != 1)

    print("== R4: 17-arm overrun (256 + 10 = 266 > 258) ==")
    s = craft_seq([("l", 1), ("r18", 138), ("r18", 117), ("r17", 10)])
    zr, cr = zlib_rejects(s), run_c(exe, s)
    print(("PASS" if zr else "FAIL"), f"Python zlib rejects: {zr}")
    print(("PASS" if cr == 1 else "FAIL"), f"C rejects: rc={cr}")
    fails += (not zr) + (cr != 1)

    print("== R5: exact-fill control (1+138+117+1+1 = 258 == 258) ==")
    # the PR-A craft: legal, decodes to b'HELLO_W154!' (its own gate
    # cross-checks zlib byte-for-byte); here: C must ACCEPT (rc=0)
    w = BitW()
    w.put(0, 1); w.put(2, 2)
    w.put(0, 5); w.put(0, 5); w.put(14, 4)
    for sym in ORDER[:18]: w.put(CL_LENGTHS[sym], 3)
    w.put_code(CLC[1][1], CLC[1][0])
    for rep in (138, 117): w.put_code(CLC[18][1], CLC[18][0]); w.put(rep - 11, 7)
    w.put_code(CLC[1][1], CLC[1][0])  # lengths[256] = 1 (EOB)
    w.put_code(CLC[1][1], CLC[1][0])  # dist lengths[0] = 1
    w.put_code(1, 1)                  # EOB immediately
    w.put(1, 1); w.put(0, 2)          # final stored block
    while len(w.bits) % 8: w.put(0, 1)
    pl = b"OK"
    w.put(len(pl), 16); w.put((~len(pl)) & 0xFFFF, 16)
    expect = pl
    s = b"\x78\x01" + w.bytes() + pl + (zlib.adler32(expect) & 0xFFFFFFFF).to_bytes(4, "big")
    zok = (zlib.decompress(s) == expect)
    cr = run_c(exe, s)
    print(("PASS" if zok else "FAIL"), f"Python zlib decodes the exact-fill stream: {zok}")
    print(("PASS" if cr == 0 else "FAIL"), f"C accepts (rc={cr})")
    fails += (not zok) + (cr != 0)

    print("== R6: plain-length overfill is loop-bounded ==")
    # 259 plain lengths: the while (n < 258) loop bound stops the writes
    # (no overrun write) — the stream's extra lengths are simply unread;
    # both zlib and C then fail at the tree build (incomplete lit/len set:
    # 257 lit symbols, only 1 nonzero code) exactly as the reference does.
    ev = [("l", 1)] + [("l", 0)] * 300
    s = craft_seq(ev)
    zr, cr = zlib_rejects(s), run_c(exe, s)
    print(("PASS" if zr else "FAIL"), f"Python zlib rejects (incomplete lit/len set): {zr}")
    print(("PASS" if cr == 1 else "FAIL"), f"C rejects: rc={cr}")
    fails += (not zr) + (cr != 1)

    print("=" * 60)
    print("W154 inflate repeat-overrun gate:", "PASS" if fails == 0 else f"FAIL ({fails})")
    return 0 if fails == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
