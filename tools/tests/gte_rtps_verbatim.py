#!/usr/bin/env python3
"""gte_rtps_verbatim.py — the W112 GTE fixed-point transform differential gate.

The owner's three accuracy items — UNR reciprocal saturation, s16 matrix,
>>12 truncation — landed as the W80-b TU (src/sh1_gte.c, the swanstation
gte.cpp RTPS/UNRDivide verbatim port) plus the W80-c wiring (sh1_render.c,
the default --ps1 raster path). The W81-a1 "818-case unit sanity" that
verified the TU was a session-local scratch that never landed (the WORKLOG
W81-a7 record-truth finding), so the repo had NO reproducible gate for the
transform arithmetic itself. This is that gate:

  tools/tests/gte_rtps_ref_harness.c compiles the PoC's TU together with a
  reference transcribed line-by-line from swanstation's gte.cpp (the
  emulator authority — UNRDivide :414-460, RTPS :632-698, MulMatVec
  :462-490, TruncateAndSetMAC/IR :83-126, PushSZ :382-399, PushSXY
  :353-380, CountLeadingZeros common/bitutils.h:11-28) and fuzzes both
  sides against each other:

    [UNR]   the full 65536-entry rhs sweep x 8 representative lhs values,
            the 257-byte table memcmp, the two documented quirk pairs
            (FE3Fh/7F20h, F015h/780Bh -> 20000h saturated to 1FFFFh,
            gte.cpp:457-458) and the behind-camera UNRDivide(H,0)=1FFFFh.
    [RTPS]  2,000,000 randomized register sets (RT s16 Q12, TR s32, V s16,
            H u16, OFX/OFY s32, both sf encodings, lm=0 — the shipped
            0x4A180001/0x4A280030 words, inline_no_dmpsx.h:8-18) plus
            78,732 targeted saturation corners (the 44-bit MAC wrap, the
            IR windows, sz3 = 0/negative/0xFFFF, the PushSXY edges).
    [MVMVA] 500,000 cases of the compose arithmetic — the engine's own
            Vw_MultiplyAndTransformMatrix law (decomp vw_calc.c:264-280:
            gte_ldclmv/gte_rtir/gte_stclmv per column, gte_ldlvl/
            gte_rtirtr/gte_stlvnl for the translation) as swanstation's
            MulMatVec: the >>12 MAC s32 store + the clamp16 s16 IR window,
            for both the tx=None and tx=TR (T=0) forms.

The FLAG register is diagnostic-only on the game's world path (the engine
never reads it there), so the flag writes are cited but not compared.

usage: python3 tools/tests/gte_rtps_verbatim.py [--rtps N] [--mvmva N]
       (defaults 2000000 / 500000; needs gcc)
exit:  0 all PASS, 1 compile failure or any mismatch
"""
import argparse
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))   # tools/tests -> tools -> repo


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rtps", type=int, default=2000000)
    ap.add_argument("--mvmva", type=int, default=500000)
    args = ap.parse_args()

    src = os.path.join(HERE, "gte_rtps_ref_harness.c")
    if not os.path.exists(src):
        print("missing harness source: %s" % src)
        return 1
    binpath = tempfile.NamedTemporaryFile(prefix="gte_harness_", suffix=".bin",
                                           delete=False)
    binpath.close()
    try:
        cc = subprocess.run(
            ["gcc", "-O2", "-Wall", "-Wextra", "-I", os.path.join(ROOT, "src"),
             "-o", binpath.name, src],
            capture_output=True, text=True)
        if cc.returncode != 0:
            print("compile FAILED:\n%s" % cc.stderr)
            return 1
        # the one benign warning class the harness's TU include may emit
        # (none expected): shown, not fatal
        if cc.stderr.strip():
            print("[cc] %s" % cc.stderr.strip())
        run = subprocess.run([binpath.name, str(args.rtps), str(args.mvmva)],
                            capture_output=True, text=True)
        sys.stdout.write(run.stdout)
        if run.stderr:
            sys.stderr.write(run.stderr)
        if run.returncode != 0:
            print("GTE differential gate: FAIL")
            return 1
        print("GTE differential gate: PASS "
              "(src/sh1_gte.c is bit-exact vs swanstation gte.cpp)")
        return 0
    finally:
        try:
            os.unlink(binpath.name)
        except OSError:
            pass


if __name__ == "__main__":
    sys.exit(main())
