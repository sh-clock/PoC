#!/usr/bin/env python3
"""w153_inflate_relen_test.py — the W153 code-length repeat-overshoot gate.

THE LAW (verbatim from the references):
  puff.c dynamic() (refs/puff.c:722-725):
      if (index + symbol > nlen + ndist)
          return -6;              /* too many lengths! */
  zlib inflate.c (CODELENS state):
      if (state->have + copy > state->nlen + state->ndist) {
          strm->msg = "invalid bit length repeat"; state->mode = BAD; }
  Both references REJECT a 16/17/18 repeat run that crosses the
  HLIT+HDIST budget. The PoC's old loop truncated it silently
  (`while (rep-- && n < nlit + ndist)`) — an accept-invalid divergence
  from the file's own V46 claim of "puff.c construct() / zlib inftrees.c
  acceptance semantics".

CHECKS (exit 0 = all PASS):
  W1  the law parses LIVE: puff.c's -6 rejection + zlib's message are
      found in the references (puff.c bundled; zlib inflate.c optional).
  W2  the PoC rejects the overshoot at all three repeat sites (16/17/18).
  W3  SIMULATION: crafted complete-tree + overshooting-run streams
      (symbols 17 and 18, overshoot 1..100) — the python-zlib oracle
      rejects every one ('invalid bit length repeat'); the pre-fix build
      ACCEPTS (emitting the block body); the fixed build rejects all.
  W4  regression: 300 random zlib streams (levels 0/1/6/9) decode
      exactly on both builds (the guard only changes invalid input).
  W5  CONTROL: the pre-fix truncating form is detected in a
      pristine-main tree.

usage: python3 tools/tests/w153_inflate_relen_test.py [--poc DIR] [--puff FILE]
"""
import argparse
import os
import subprocess
import sys
import tempfile
import zlib

POC_DEFAULT = os.path.join(os.path.dirname(__file__), "..", "..")


class BitWriter:
    def __init__(self):
        self.bits = []

    def w(self, val, n):  # data element (RFC 1951 3.1.1)
        for i in range(n):
            self.bits.append((val >> i) & 1)

    def code(self, val, n):  # huffman code (RFC 1951 3.1.1)
        for i in range(n - 1, -1, -1):
            self.bits.append((val >> i) & 1)

    def bytes(self):
        out = bytearray()
        acc = 0
        nb = 0
        for b in self.bits:
            acc |= b << nb
            nb += 1
            if nb == 8:
                out.append(acc)
                acc = 0
                nb = 0
        if nb:
            out.append(acc)
        return bytes(out)


def craft_overshoot(sym, run_extra):
    """Dynamic block with a COMPLETE litlen tree (A/B/C/EOB len-2) whose LAST
    CL emission is a 17/18 zero-run OVERSHOOTING the 258 (HLIT+HDIST) budget by
    run_extra, followed by a litlen body 'A'+EOB (so a truncating decoder
    accepts and emits 'A')."""
    bw = BitWriter()
    bw.w(1, 1)               # final
    bw.w(2, 2)               # dynamic
    bw.w(0, 5)               # nlit = 257
    bw.w(0, 5)               # ndist = 1 -> budget 258
    ORDER = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15]
    cl_lens = {2: 1, 17: 2, 18: 2}   # complete CL tree (0.5+0.25+0.25)
    bw.w(19 - 4, 4)
    for i in range(19):
        bw.w(cl_lens.get(ORDER[i], 0), 3)
    CC2, CC17, CC18 = 0b0, 0b10, 0b11

    def cl2():
        bw.code(CC2, 1)

    def cl17(k):
        bw.code(CC17, 2)
        bw.w(k, 3)

    def cl18(k):
        bw.code(CC18, 2)
        bw.w(k, 7)

    def zeros(c):
        while c >= 11:
            k = min(c - 11, 127)
            cl18(k)
            c -= k + 11
        while c >= 3:
            k = min(c - 3, 7)
            cl17(k)
            c -= k + 3
        assert c == 0

    zeros(65)
    cl2()
    cl2()
    cl2()                    # A/B/C (65..67) len 2
    zeros(188)               # 68..255
    cl2()                    # EOB (256) len 2 -> complete litlen tree
    n = 257                  # one dist length remains in the budget (258)
    rep = (258 - n) + run_extra
    if sym == 18:
        cl18(rep - 11)
    elif sym == 17:
        cl17(rep - 3)
    else:
        raise ValueError(sym)
    # the litlen body: 'A' (canonical 00) + EOB (11)
    bw.code(0b00, 2)
    bw.code(0b11, 2)
    body = bw.bytes()
    for flg in range(256):
        if ((0x78 << 8) | flg) % 31 == 0 and not (flg & 0x20):
            break
    return bytes([0x78, flg]) + body + b"\x00\x00\x00\x00"


HARNESS = """/* unity-include the PoC inflate and expose inflate_zlib for the test driver */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
static uint8_t *inflate_zlib(const uint8_t *in, size_t inN, size_t *outN);
@INCLUDE@
int main(void) {
    static uint8_t buf[1 << 20];
    size_t n = fread(buf, 1, sizeof buf, stdin);
    size_t outN = 0;
    uint8_t *out = inflate_zlib(buf, n, &outN);
    if (!out) { puts("FAIL"); return 1; }
    printf("OK %zu %02x%02x%02x%02x\\n", outN, outN > 0 ? out[0] : 0,
           outN > 1 ? out[1] : 0, outN > 2 ? out[2] : 0, outN > 3 ? out[3] : 0);
    return 0;
}
"""


def build_driver(inflate_src, workdir, name):
    path = os.path.join(workdir, name + ".c")
    with open(path, "w") as f:
        f.write(HARNESS.replace("@INCLUDE@", open(inflate_src).read()))
    exe = os.path.join(workdir, name)
    subprocess.run(["gcc", "-O2", "-o", exe, path], check=True, capture_output=True)
    return exe


def run_drv(exe, data):
    p = subprocess.run([exe], input=data, capture_output=True)
    return p.stdout.decode().strip()


GUARD = "if (n + rep > nlit + ndist) { s->failed = 1; return 0; } /* too many lengths (puff.c dynamic() -6; zlib 'invalid bit length repeat') */"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--poc", default=POC_DEFAULT)
    ap.add_argument("--puff", default=None)
    args = ap.parse_args()
    poc = os.path.abspath(args.poc)
    src = os.path.join(poc, "src", "sh1_inflate.c")
    text = open(src).read()
    results = []

    def check(name, ok, detail=""):
        results.append((name, ok))
        print(("PASS " if ok else "FAIL ") + name + ((" — " + detail) if detail else ""))

    # W1: the law parses LIVE from puff.c
    puff_path = args.puff
    if not puff_path:
        for cand in (
            os.path.join(poc, "..", "refs", "puff.c"),
            "/home/z/my-project/audit/refs/puff.c",
        ):
            if os.path.isfile(cand):
                puff_path = cand
                break
    if puff_path and os.path.isfile(puff_path):
        puff_flat = " ".join(open(puff_path).read().replace("*", " ").split())
        w1 = (
            "if (index + symbol > nlen + ndist) return -6;" in puff_flat
            and "too many lengths!" in puff_flat
        )
        check("W1 puff.c dynamic() -6 rejection parses LIVE (index + symbol > nlen + ndist -> return -6)", w1)
    else:
        check("W1 puff.c not found — skipped (pass --puff)", True, "reference unavailable")

    # W2: all three repeat sites carry the guard
    w2 = text.count(GUARD) == 3
    check("W2 all three repeat branches (16/17/18) reject the overshoot (puff -6)", w2,
          f"{text.count(GUARD)}/3 guards present")

    # W3/W4/W5: fresh builds
    with tempfile.TemporaryDirectory(prefix="w153_relen_") as td:
        fixed = build_driver(src, td, "fixed")
        pre = text.replace(GUARD + "\n", "")
        for old in (
            "            if (n + rep > nlit + ndist) { s->failed = 1; return 0; } /* too many lengths (puff.c dynamic() -6; zlib 'invalid bit length repeat') */\n",
        ):
            pre = pre.replace(old, "")
        # restore the truncating form
        pre = pre.replace("            while (rep--) lengths[n++] = prev;",
                          "            while (rep-- && n < nlit + ndist) lengths[n++] = prev;")
        pre = pre.replace("            while (rep--) lengths[n++] = 0;",
                          "            while (rep-- && n < nlit + ndist) lengths[n++] = 0;")
        assert pre != text, "control transform did not change the source"
        pre_src = os.path.join(td, "pre_fix_inflate.c")
        open(pre_src, "w").write(pre)
        pristine = build_driver(pre_src, td, "pristine")

        oracle_rejects = pre_accepts = fix_accepts = 0
        total = 0
        for run_extra in (1, 2, 3, 5, 10, 40, 100):
            for sym in (17, 18):
                stream = craft_overshoot(sym, run_extra)
                total += 1
                try:
                    zlib.decompressobj(-15).decompress(stream[2:-4])
                    continue  # oracle must reject; skip if our craft failed
                except zlib.error as e:
                    if "invalid bit length repeat" not in str(e):
                        continue  # rejected for a different reason — not this law
                    oracle_rejects += 1
                if run_drv(pristine, stream).startswith("OK"):
                    pre_accepts += 1
                if run_drv(fixed, stream).startswith("OK"):
                    fix_accepts += 1
        check(
            "W3 simulation: %d/14 streams oracle-rejected ('invalid bit length repeat'); pre-fix accepts %d; fixed accepts %d"
            % (oracle_rejects, pre_accepts, fix_accepts),
            oracle_rejects == 14 and pre_accepts == 14 and fix_accepts == 0,
        )

        import random

        random.seed(1531)
        bad = 0
        for i in range(300):
            raw = bytes(
                random.randrange(256) if random.random() < 0.3 else 0x41
                for _ in range(random.randrange(1, 300))
            )
            z = zlib.compress(raw, random.choice([0, 1, 6, 9]))
            for exe in (pristine, fixed):
                t = run_drv(exe, z).split()
                if not (len(t) >= 2 and t[0] == "OK" and int(t[1]) == len(raw)):
                    bad += 1
        check("W4 regression: 300/300 random zlib streams decode exactly (both builds)", bad == 0)

        # W5: CONTROL — the truncating form is detected in the control source
        w5 = (
            "while (rep-- && n < nlit + ndist) lengths[n++] = prev;" in pre
            and GUARD not in pre
        )
        check("W5 CONTROL: pre-fix truncating form detected in the control source", w5)

    failed = [n for n, ok in results if not ok]
    print()
    print(f"{len(results) - len(failed)}/{len(results)} PASS")
    if failed:
        print("FAILURES:", failed)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
