#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tim_pmode_test.py — W187-D F2: the TIM type word's 3-bit PMODE field.

THE LAW: the TIM container's type word carries PMODE in BITS 0-2
(0 = 4bpp CLUT, 1 = 8bpp CLUT, 2 = 16bpp, 3 = 24bpp, 4 = mixed) and the
CLUT-present bit at bit 3. The viewer supports PMODE 0/1 ONLY and its
own hardening law (E-5) rejects everything else LOUDLY.

The old gate masked with `flag & 3` (bits 0-1 only): a PMODE=4 ("mixed")
TIM silently decoded as 4bpp and PMODE=5 as 8bpp — the malformed class
slipped through the loud-rejection philosophy. The shipped tree's 74
input TIMs are all flag 0x08 (PMODE 0 + CLUT) — the census below
re-verifies it live; the fix changes behavior only for PMODE 4/5/6/7.

THE GATE:
  P1 PMODE 4 (0x0C) and P2 PMODE 5 (0x0D): rejected (rc 1 + the loud
     PMODE line) — the OLD code decoded both (rc 0, the agent's live
     repro class).
  P3 PMODE 2 (16bpp): still rejected (the pre-existing correct arm).
  P4 PMODE 0 (0x08): loads + writes the PNG (the shipped class).
  P5 the census: every input/**.TIM in the repo carries flag 0x08.

Usage: python3 tools/tests/tim_pmode_test.py   (needs the built fog_poc)
Exit:  0 all PASS, 1 any FAIL
"""
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = os.path.join(REPO, "fog_poc")

GATES = []


def gate(name, ok, detail=""):
    GATES.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" +
          (f" — {detail}" if detail else ""))
    return 0 if ok else 1


def make_tim(flag, cw, ch, pw, ph, clut, pix):
    b = struct.pack("<I", 0x10) + struct.pack("<I", flag)
    b += struct.pack("<I", 12 + 2 * cw * ch) + \
        struct.pack("<HHHH", 0, 0, cw, ch) + clut
    b += struct.pack("<I", 12 + 2 * pw * ph) + \
        struct.pack("<HHHH", 0, 0, pw, ph) + pix
    return b


def run_viewer(path, out):
    p = subprocess.run([BIN, "--tim-file", path, "--tim", "0",
                        "--out", out],
                       capture_output=True, text=True, timeout=60)
    return p.returncode, (p.stderr or "") + (p.stdout or "")


def main():
    if not os.path.isfile(BIN):
        print("SKIP: fog_poc not built")
        return 0
    fails = 0
    clut = struct.pack("<H", 0x8000) + b"\x00\x7f" * 15
    pix = b"\x00\x00" * (32 * 16)

    with tempfile.TemporaryDirectory(prefix="w187_tim_") as tmp:
        for name, flag, want in (("pmode4", 0x0C, False),
                                 ("pmode5", 0x0D, False),
                                 ("pmode2", 0x0A, False),
                                 ("valid4", 0x08, True)):
            path = os.path.join(tmp, f"{name}.tim")
            open(path, "wb").write(make_tim(flag, 16, 1, 8, 16, clut, pix))
            rc, log = run_viewer(path, tmp)
            if want:
                fails += gate(f"P4 PMODE 0 (0x08) loads (the shipped class)",
                              rc == 0, f"rc={rc}")
            else:
                ok = rc != 0 and f"unsupported TIM PMODE" in log
                fails += gate(f"P{1 if flag == 0x0C else 2 if flag == 0x0D else 3}"
                              f" PMODE {flag & 7} (0x{flag:02X}) rejected loudly",
                              ok, f"rc={rc} :: {log.strip()[-80:]}")

    # P5: the shipped-tree census — every input TIM carries flag 0x08
    n, bad = 0, []
    for root, _dirs, files in os.walk(os.path.join(REPO, "input")):
        for f in files:
            if f.upper().endswith(".TIM"):
                p = os.path.join(root, f)
                d = open(p, "rb").read(8)
                n += 1
                if len(d) < 8 or struct.unpack_from("<I", d, 4)[0] != 0x08:
                    bad.append(p)
    fails += gate(f"P5 the shipped-tree census: all {n} input TIMs are "
                  "flag 0x08 (PMODE 0 + CLUT)", n > 0 and not bad,
                  f"bad: {bad[:3]}")

    print("=" * 72)
    if fails:
        print(f"FAILURES: {fails}")
        return 1
    print(f"ALL PASS — {len(GATES)} gates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
