#!/usr/bin/env python3
"""inflate_repeat_overrun_test.py — W170 gate: the dynamic-block length-repeat
OVERRUN law of the in-app DEFLATE decoder (src/sh1_inflate.c), restored.

THE BUG (main @ac2aefd): the 16/17/18 repeat arms in inflate_dynamic filled
with a bounded loop (`while (rep-- && n < nlit + ndist)`), silently
TRUNCATING a repeat that runs past nlit+ndist and then decoding on with the
truncated table. Both reference decoders REJECT such a stream:
  - puff.c (contrib/puff/puff.c:724-725): `if (index + symbol > nlen + ndist)
    return -6; /* too many lengths! */`
  - zlib inflate.c (the TABLE case): `if (state->have + copy >
    state->nlen + state->ndist) { "...invalid bit length repeat"; BAD }`
The exact-fill boundary (n + rep == nlit + ndist) stays legal in both.
This is the W154 finding (2) / former PR #742 law; the guard and this gate
were lost from PoC main in a later stack merge (the wallpaper twin never
lost it — PoC src and the wallpaper cpp tree differ in exactly this hunk).
Accepting means a malformed/hostile GLB header decodes where zlib refuses.

GATES
  R1  the shipped form: all three repeat arms carry the
      `n + rep > nlit + ndist` rejection before filling (and the plain
      length arm needs none — the while(n < nlit+ndist) loop bound).
  R2  crafted OVERRUN streams (one per arm 16/17/18): Python zlib rejects
      (the reference law) AND the C harness (the REAL sh1_inflate.c,
      #included verbatim via inflate_stored_boundary_harness.c) rejects.
  R3  exact-fill CONTROL: the same table filled to exactly nlit+ndist is
      accepted by both and the C output == zlib output == the payload.
  R4  legal-stream control: a plain zlib.compress() round-trip of every
      prefix length 0..40 decodes identically through the harness.

Usage: python3 tools/tests/inflate_repeat_overrun_test.py   (exit 0 = PASS)
"""
import os, subprocess, sys, tempfile, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "src", "sh1_inflate.c")
HARNESS_SRC = os.path.join(ROOT, "tools", "tests", "inflate_stored_boundary_harness.c")

ORDER = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15]
# CL code: eight length-3 codes (complete), canonical by symbol order.
CL_SYMS = [0, 1, 8, 9, 15, 16, 17, 18]
CLC = {s: (i, 3) for i, s in enumerate(CL_SYMS)}
NLIT, NDIST, TOTAL = 257, 6, 263
PAYLOAD = b"\x00\x00\x00\x00"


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
            for j, bit in enumerate(self.bits[i:i + 8]):
                b |= bit << j
            out.append(b)
        return bytes(out)


def cl(sym):
    code, n = CLC[sym]
    return code, n


def craft(arm):
    """One final dynamic block: lengths[0]=1, zeros to 255, lengths[256]=1,
    dist[0]=1 (n=258 of 263), then the arm under test. Data: 4 literals
    (byte 0) + EOB. zlib-wrapped by hand (78 9C + raw deflate + adler32)."""
    w = BitW()
    w.put(1, 1)                 # final block
    w.put(2, 2)                 # dynamic huffman
    w.put(NLIT - 257, 5)        # HLIT
    w.put(NDIST - 1, 5)         # HDIST
    w.put(15, 4)                # HCLEN -> ncode = 19 (all of ORDER)
    for sym in ORDER:
        w.put(3 if sym in CLC else 0, 3)

    def emit(sym, extra_val=0, extra_bits=0):
        c, n = cl(sym)
        w.put_code(c, n)
        if extra_bits:
            w.put(extra_val, extra_bits)

    emit(1)                     # lengths[0] = 1            (n=1)
    emit(18, 138 - 11, 7)       # 138 zeros                 (n=139)
    emit(18, 117 - 11, 7)       # 117 zeros -> 1..255       (n=256)
    emit(1)                     # lengths[256] = 1 (EOB)    (n=257)
    emit(1)                     # dist[0] = 1               (n=258)
    if arm == "exact":
        for _ in range(TOTAL - 258):
            emit(0)             # plain zeros to exactly 263
    elif arm == "over18":
        emit(18, 11 - 11, 7)    # repeat 11 zeros -> 269 > 263 (overrun)
    elif arm == "over17":
        emit(0)                 # dist[1]=0 (prev=0)        (n=259)
        emit(17, 10 - 3, 3)     # repeat 10 zeros -> 269 > 263 (overrun)
    elif arm == "over16":
        emit(0)                 # dist[1]=0 (prev=0)        (n=259)
        emit(16, 6 - 3, 2)      # repeat last (0) 6x -> 265 > 263 (overrun)
    else:
        raise ValueError(arm)
    # data: lit codes are 1-bit (0 -> byte 0x00, 256 -> 1)
    for _ in PAYLOAD:
        w.put_code(0, 1)
    w.put_code(1, 1)            # EOB
    raw = w.bytes()
    return b"\x78\x9c" + raw + zlib.adler32(PAYLOAD).to_bytes(4, "big")


def build_harness(d):
    exe = os.path.join(d, "inf_overrun")
    r = subprocess.run(
        ["cc", "-O2", "-std=c99", "-Wall", "-Wextra", "-Wno-unused-function",
         "-I", os.path.join(ROOT, "src"), "-o", exe, HARNESS_SRC, "-lm"],
        capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout, r.stderr)
        raise SystemExit("harness build failed")
    return exe


def c_decode(exe, d, name, stream):
    inp = os.path.join(d, name + ".zlib")
    outp = os.path.join(d, name + ".out")
    open(inp, "wb").write(stream)
    r = subprocess.run([exe, inp, outp], capture_output=True)
    data = open(outp, "rb").read() if r.returncode == 0 else None
    return r.returncode, data


def main():
    fails = []

    def check(cond, msg):
        print(("PASS " if cond else "FAIL ") + msg)
        if not cond:
            fails.append(msg)

    # R1 shipped form
    src = open(SRC).read()
    check(src.count("n + rep > nlit + ndist") == 3,
          "R1 all three repeat arms carry the n+rep>nlit+ndist rejection "
          f"(found {src.count('n + rep > nlit + ndist')}/3)")
    check("while (rep-- && n < nlit + ndist)" not in src,
          "R1 no silent-truncation bounded fill remains")

    with tempfile.TemporaryDirectory() as d:
        exe = build_harness(d)
        # R3 exact-fill control first (must be accepted by both)
        s = craft("exact")
        try:
            z = zlib.decompress(s)
            zok = z == PAYLOAD
        except zlib.error as e:
            zok, z = False, str(e)
        rc, data = c_decode(exe, d, "exact", s)
        check(zok, f"R3 zlib accepts exact-fill control (got {z!r})")
        check(rc == 0 and data == PAYLOAD,
              f"R3 C accepts exact-fill, output == payload (rc={rc}, out={data!r})")
        # R2 overrun arms: zlib rejects; C must reject too
        for arm in ("over16", "over17", "over18"):
            s = craft(arm)
            try:
                z = zlib.decompress(s)
                zrej = False
            except zlib.error:
                zrej = True
            rc, data = c_decode(exe, d, arm, s)
            check(zrej, f"R2 zlib rejects {arm} overrun stream")
            check(rc != 0,
                  f"R2 C rejects {arm} overrun stream (rc={rc}, out={data!r})")
        # R4 legal round-trips
        ok = True
        for n in range(41):
            payload = bytes((i * 37 + n) & 0xFF for i in range(n))
            rc, data = c_decode(exe, d, "legal", zlib.compress(payload))
            if rc != 0 or data != payload:
                ok = False
                print(f"  legal round-trip broke at n={n}: rc={rc}")
                break
        check(ok, "R4 zlib.compress round-trips 0..40B identical through C")

    print("=" * 60)
    if fails:
        print(f"FAIL ({len(fails)} checks)")
        return 1
    print("W170 inflate repeat-overrun gate: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
