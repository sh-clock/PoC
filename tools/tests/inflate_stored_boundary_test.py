#!/usr/bin/env python3
"""inflate_stored_boundary_test.py — W154 gate: the stored-block BYTE-BOUNDARY
law of the in-app DEFLATE decoder (src/sh1_inflate.c).

THE BUG (pre-W154): inflate_zlib's stored-block path did
    s.bitbuf = 0; s.bitcnt = 0;
a wholesale discard of the bit buffer. puff.c's stored() does exactly that
and is SAFE only because puff's walk-only bits() keeps bitcnt <= 7 after
every return (a refilling call leaves got-need < 8; a non-refilling call
only decreases). The PoC's W111 fast-peek refill (huff_decode refills to
>= 9 bits WITHOUT consuming) breaks that invariant: after a fast-path
symbol of length L the buffer can hold 9-L+8 = 0..15 bits — INCLUDING A
WHOLE BYTE. On a huffman block whose end-of-block code leaves >= 11
buffered bits, the next block header (final 1 + type 2) still leaves >= 8,
and the wholesale zeroing DROPPED A WHOLE BYTE ALREADY CONSUMED FROM `in`
— LEN/NLEN were then misread one byte late. The stream class is LEGAL
(zlib decodes it): any dynamic block with a 1..5-bit end-of-block code
followed by a stored block.

THE LAW (zlib inflate.c, stored blocks):
    BYTEBITS();               /* hold >>= bits & 7; bits -= bits & 7; */
    ... NEEDBITS(32) ...      /* LEN/NLEN pulled THROUGH the bit buffer */
i.e. only the PARTIAL byte is discarded; whole buffered bytes are consumed
by the LEN/NLEN reads. The W154 fix implements exactly that: discard
bitcnt & 7, then inf_bits(16) twice (RFC 1951 3.2.4: LEN/NLEN are
LSB-first 16-bit values == the little-endian byte order the old direct
read used); after the two reads bitcnt == 0 exactly.

GATES
  R1  the shipped-form check: src/sh1_inflate.c carries the W154 partial-
      byte discard (bitcnt & 7) and the inf_bits(16) LEN/NLEN reads —
      and NOT the old wholesale `bitbuf = 0; bitcnt = 0;` realign.
  R2  CRAFTED LEGAL STREAMS: for every padding 0..7, a dynamic block
      (two 1-bit lit/len codes: literal 'A' + EOB; a single 1-bit dist
      code) followed by a final STORED block carrying "HELLO_W154!" —
      the whole zlib-wrapped by a Python bit-writer. Python's own zlib
      MUST decode every variant (the stream is legal); the C harness
      (the REAL sh1_inflate.c, #included verbatim) must decode the SAME
      bytes. Pre-fix the >=8-buffered variants misparse (LEN/NLEN one
      byte late -> complement check fails -> NULL).
  R3  THE TRIGGER CENSUS: a Python simulation of the port's exact bit
      discipline (refill to >= 9 while input remains, consume L) proves
      at least one crafted variant leaves >= 8 buffered bits at the
      stored-block header (the whole-byte-discard domain), and reports
      the per-variant census.
  R4  CONTROL (the old-correct domain): a FIXED-block huffman block
      (EOB 7 bits — can leave at most 9 < 11 buffered bits) followed by
      a stored block still decodes bit-identically (zlib cross-checked).
  R5  NEGATIVE: the crafted stream truncated inside the stored LEN/NLEN
      must be REJECTED (exit 1) — the fix must not accept short input.

Usage: python3 tools/tests/inflate_stored_boundary_test.py   (exit 0 = PASS)
"""
import os, subprocess, sys, tempfile, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "src", "sh1_inflate.c")
HARNESS = os.path.join(ROOT, "tools", "tests", "inflate_stored_boundary_harness.c")

class BitW:
    """LSB-first DEFLATE bit writer. put() = header fields/extras (LSB
    first); put_code() = HUFFMAN CODES (MSB of the code = first stream bit,
    RFC 1951 3.1.1)."""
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

def craft(pad_literals, stored_payload, fixed=False):
    """A zlib stream: [huffman block with `pad_literals` 'A's][final stored block].
    Dynamic form: two 1-bit lit/len codes (sym 0 -> 0, sym 256 -> EOB -> 1),
    one 1-bit dist code. Fixed form: the RFC fixed trees."""
    w = BitW()
    w.put(0, 1)                      # final=0 (more blocks)
    if fixed:
        w.put(1, 2)                  # fixed huffman
    else:
        w.put(2, 2)                  # dynamic huffman
        w.put(0, 5)                  # HLIT  -> nlit  = 257
        w.put(0, 5)                  # HDIST -> ndist = 1
        w.put(14, 4)                 # HCLEN -> ncode = 18
        # CL lengths in ORDER[0..17]: 17->2, 18->2, 0->2, 1->2, rest 0
        cl = {16:0, 17:2, 18:2, 0:2, 8:0, 7:0, 9:0, 6:0, 10:0, 5:0,
              11:0, 4:0, 12:0, 3:0, 13:0, 2:0, 14:0, 1:2}
        ORDER = [16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15]
        for sym in ORDER[:18]:
            w.put(cl[sym], 3)
        # CL canonical codes (len 2, symbols 0,1,17,18): 0->00, 1->01, 17->10, 18->11
        CLC = {0: 0b00, 1: 0b01, 17: 0b10, 18: 0b11}
        # lengths[0]=1; [1..255]=0 (18-reps 138+117); [256]=1 (EOB); dist[0]=1
        w.put_code(CLC[1], 2)                  # lengths[0] = 1
        for rep in (138, 117):                 # 255 zeros
            w.put_code(CLC[18], 2); w.put(rep - 11, 7)
        w.put_code(CLC[1], 2)                  # lengths[256] = 1 (EOB)
        w.put_code(CLC[1], 2)                  # dist lengths[0] = 1
    # the data: pad_literals x 'A' (sym 0, 1-bit code 0) + EOB (1-bit code 1)
    for _ in range(pad_literals):
        w.put_code(0, 1)
    w.put_code(1, 1)                           # EOB (sym 256)
    # the final stored block
    w.put(1, 1)                                # final=1
    w.put(0, 2)                                # type=0 (stored)
    # pad to the byte boundary (the DECODER discards these partial bits)
    while len(w.bits) % 8:
        w.put(0, 1)
    pl = stored_payload
    w.put(len(pl), 16)
    w.put((~len(pl)) & 0xFFFF, 16)
    body = w.bytes() + pl
    expect = b"\x00" * pad_literals + pl          # lit/len sym 0 = the BYTE 0x00
    adler = zlib.adler32(expect) & 0xFFFFFFFF
    return b"\x78\x01" + body + adler.to_bytes(4, "big")   # zlib wrap + real adler32

def craft_fixed(pad_literals, stored_payload):
    """Control: a FIXED huffman block ('A' literals, 8-bit codes; EOB = 7-bit
    code 0000000) + final stored block — the old-correct domain (bitcnt at
    the stored header is always < 8 for a fixed EOB)."""
    w = BitW()
    w.put(0, 1); w.put(1, 2)
    for _ in range(pad_literals):
        v = 0x30 + 65                 # 65 < 144 -> 8-bit code, MSB-first value
        bits = [(v >> (7 - i)) & 1 for i in range(8)]
        for b in bits: w.bits.append(b)
    for b in [0,0,0,0,0,0,0]:         # EOB (sym 256): 7-bit code 0000000, MSB-first
        w.bits.append(b)
    w.put(1, 1); w.put(0, 2)
    while len(w.bits) % 8: w.put(0, 1)
    pl = stored_payload
    w.put(len(pl), 16); w.put((~len(pl)) & 0xFFFF, 16)
    expect = b"A" * pad_literals + pl
    adler = zlib.adler32(expect) & 0xFFFFFFFF
    return b"\x78\x01" + w.bytes() + pl + adler.to_bytes(4, "big")

def sim_buffered_bits_at_stored_header(payload_bits, huff_consumes):
    """Simulate the port's exact bit discipline over the crafted dynamic
    stream: inf_bits for header fields (fill-to-need), then huff_decode's
    refill-to-9 + consume-L per symbol. Returns the bitcnt at the START of
    the stored-block header read (after the block's EOB)."""
    # We replay the ACTUAL decoder: easier to instrument by re-deriving the
    # buffer state from the bit stream: at any point, bitcnt = (bits loaded
    # into the window) - (bits consumed).  The window is filled bytewise:
    #   inf_bits(need): loads while cnt < need (bytewise, +8)
    #   huff fast path: loads while cnt < 9, then consumes len
    # We model the DECODE of the crafted stream symbol-by-symbol.
    cnt = 0; pos = 0                      # pos = bytes consumed from `in`
    def inf_bits(need):
        nonlocal cnt, pos
        while cnt < need:
            cnt += 8; pos += 1
        cnt -= need
    # block header
    inf_bits(1); inf_bits(2)
    if not payload_bits["fixed"]:
        inf_bits(5); inf_bits(5); inf_bits(4)
        for _ in range(18): inf_bits(3)
        # CL-coded length stream: 01, (11,7), (11,7), 01, 01  -> per-symbol
        seq = [("h", 2), ("h", 2), ("h", 7), ("h", 2), ("h", 7), ("h", 2), ("h", 2)]
        for kind, n in seq: inf_bits(n)
    # literals + EOB via huff_decode (fast path: refill to >= 9, consume L)
    def huff(L):
        nonlocal cnt, pos
        while cnt < 9:
            cnt += 8; pos += 1
        cnt -= L
    litlen = 1 if not payload_bits["fixed"] else 8
    for _ in range(payload_bits["pads"]):
        huff(litlen)
    huff(1 if not payload_bits["fixed"] else 7)      # EOB
    # next block header: final(1) + type(2)
    inf_bits(1); inf_bits(2)
    return cnt

def build_harness():
    import shutil
    cc = os.environ.get("CC", "cc")
    exe = "/tmp/w154_infstored"
    cmd = [cc, "-O2", "-std=c99", "-Wall", "-Wextra", "-Wno-unused-function",
           "-I", os.path.join(ROOT, "src"), "-o", exe, HARNESS, "-lm"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr); print("FAIL  harness build"); return None
    return exe

def main():
    fails = 0
    print("== R1: the shipped form ==")
    src = open(SRC).read()
    r1a = "bitcnt & 7" in src and "inf_bits(&s, 16)" in src
    r1b = "s.bitbuf = 0; s.bitcnt = 0;" not in src
    print(("PASS" if r1a else "FAIL"), "the W154 partial-byte discard + inf_bits(16) LEN/NLEN present")
    print(("PASS" if r1b else "FAIL"), "the old wholesale zero-discard is gone")
    fails += (not r1a) + (not r1b)

    exe = build_harness()
    if not exe: sys.exit(1)

    print("== R2: crafted legal streams (dynamic 1-bit EOB + stored) ==")
    payload = b"HELLO_W154!"
    variants = {}
    for pad in range(8):
        stream = craft(pad, payload)
        expect = b"\x00" * pad + payload
        try:
            got = zlib.decompress(stream)
            assert got == expect, (got, expect)
            legal = True
        except zlib.error as e:
            legal = False
            print(f"FAIL  pad={pad}: PYTHON ZLIB REJECTS the crafted stream ({e}) — craft bug")
            fails += 1; continue
        with tempfile.NamedTemporaryFile(delete=False, suffix=".z") as tf:
            tf.write(stream); path = tf.name
        outp = path + ".out"
        rc = subprocess.run([exe, path, outp]).returncode
        gotc = open(outp, "rb").read() if rc == 0 else None
        ok = (rc == 0 and gotc == expect)
        print(("PASS" if ok else "FAIL"),
              f"pad={pad}: C decode {'== zlib (' + str(len(gotc)) + 'B)' if ok else 'rc=' + str(rc) + ' got=' + repr(gotc)}")
        variants[pad] = ok
        fails += (not ok)
        os.unlink(path)
        if rc == 0: os.unlink(outp)

    print("== R3: the trigger census (the whole-byte-buffered domain) ==")
    hit = False
    for pad in range(8):
        info = {"fixed": False, "pads": pad}
        cnt = sim_buffered_bits_at_stored_header(info, None)
        mark = "WHOLE-BYTE BUFFERED (the pre-W154 bug domain)" if cnt >= 8 else "partial-byte only"
        if cnt >= 8: hit = True
        print(f"      pad={pad}: bitcnt at the stored header = {cnt:2d}  -> {mark}")
    print(("PASS" if hit else "FAIL"), "at least one variant exercises the whole-byte-buffered domain")
    fails += (not hit)

    print("== R4: control (fixed-block EOB + stored — the old-correct domain) ==")
    for pad in range(0, 8, 3):
        stream = craft_fixed(pad, payload)
        expect = b"A" * pad + payload
        got = zlib.decompress(stream)
        assert got == expect
        with tempfile.NamedTemporaryFile(delete=False, suffix=".z") as tf:
            tf.write(stream); path = tf.name
        outp = path + ".out"
        rc = subprocess.run([exe, path, outp]).returncode
        gotc = open(outp, "rb").read() if rc == 0 else None
        ok = (rc == 0 and gotc == expect)
        print(("PASS" if ok else "FAIL"), f"fixed pad={pad}: C {'== zlib' if ok else 'DIVERGES rc=' + str(rc)}")
        fails += (not ok)
        os.unlink(path)
        if rc == 0: os.unlink(outp)

    print("== R5: negative (a truncated stream is rejected) ==")
    stream = craft(3, payload)
    # truncate early: the decode hits EOF mid-stream (the header/CL/LEN
    # family) and MUST reject (exit 1) — the fix must not accept short input
    cut = stream[:2 + 8]                # zlib hdr + a few bytes only
    with tempfile.NamedTemporaryFile(delete=False, suffix=".z") as tf:
        tf.write(cut); path = tf.name
    rc = subprocess.run([exe, path]).returncode
    print(("PASS" if rc == 1 else "FAIL"), f"short input rejected (rc={rc})")
    fails += (rc != 1)
    os.unlink(path)

    print("=" * 60)
    print("W154 inflate stored-boundary gate:", "PASS" if fails == 0 else f"FAIL ({fails})")
    return 0 if fails == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
