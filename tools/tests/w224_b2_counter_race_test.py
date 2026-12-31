#!/usr/bin/env python3
"""w224_b2_counter_race_test.py — the (b2) capped-non-auto fallback must
never race a counter row (the (f) rowless block's own parity law).

HSPTL2 case 8 (map3_s06_2.c:221-227) is the corpus's ONE capped-timer +
counter coexistence: the timer row (rate 6 / from 0 / cap 39, NON-auto)
and the bespoke counter (D_800D2734 > Q12(2.0f) -> StepSet(0, 9)). The
engine's ONLY advance is the counter's 2.0 s threshold.

The (b2) fallback's otherGate set (msg/wait/fade/agate/await) omitted
the counter class — so whenever the timer is ALREADY at its cap on
step-8 entry, the nominal 1.0 s hold fires ~1 s early. LATENT on the
shipped corpus (the msg pages' XA clamp never applies: the audioCmds
ids 4319/4279 carry no registered payload, so the pages hold their
authored ~J0(1.5)/~J0(2.6) and the timer enters step 8 at ~30 < 39) —
but the W222 page-gate clamp machinery makes the race live the moment
a payload registration covers the ids.

THIS GATE registers the payloads (the probe harness's silent-PCM
injection at the evidence-log durations 29.6 s / 24.6 s — the msg
pages then clamp to them), runs the REAL walk and asserts the 8 -> 9
transition fires EXACTLY 60 ticks after step-8 entry (Q12(2.0f) at
30 Hz — the counter's law; BASE: 30 ticks, the (b2) race).

Usage: python3 tools/tests/w224_b2_counter_race_test.py [ANIM_DIR]
Exit 0 PASS / 1 FAIL.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
BIN = os.environ.get("CC", "cc")
ANIM = (sys.argv[1] if len(sys.argv) > 1
        else os.path.join(os.environ.get("SH1_ASSETS",
                                         "/home/z/my-project/sh1_assets"),
                          "ANIM"))

fails = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name +
          ((" — " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name)


with tempfile.TemporaryDirectory() as td:
    exe = os.path.join(td, "w224_b2_probe")
    r = subprocess.run([BIN, "-O1", "-std=c99", "-I",
                        os.path.join(REPO, "src"), "-o", exe,
                        os.path.join(HERE,
                                     "w224_b2_counter_probe_harness.c"),
                        "-lm"], capture_output=True, text=True)
    if r.returncode != 0:
        print("  FAIL probe compile:", r.stderr[-600:])
        sys.exit(1)

    dms = os.path.join(ANIM, "HSPTL2.DMS")
    if not os.path.isfile(dms):
        print("  SKIP — no", dms)
        sys.exit(0)

    out = subprocess.run([exe, dms, "9000"],
                         capture_output=True, text=True, timeout=300)
    trans = [(int(m.group(1)), int(m.group(2)), int(m.group(3)))
             for m in re.finditer(r"STEP (\d+) (-?\d+) -> (-?\d+)",
                                  out.stdout)]
    enter = [t for t in trans if t[1] == 7 and t[2] == 8]
    fire = [t for t in trans if t[1] == 8 and t[2] == 9]
    check("1. HSPTL2 reaches step 8 under the payload-armed pages",
          bool(enter), "trans=%s" % trans[:6])
    if enter and fire:
        delta = fire[0][0] - enter[0][0]
        check("2. the 8 -> 9 advance fires EXACTLY 60 ticks after step-8 "
              "entry (the counter's Q12(2.0f) at 30 Hz — not the (b2) "
              "nominal 1.0 s at 30 ticks)", delta == 60,
              "delta=%d (entered %d, fired %d)" %
              (delta, enter[0][0], fire[0][0]))
    check("3. the payload-armed walk still reaches its natural END",
          "END " in out.stdout, "tail=%s" % out.stdout.splitlines()[-2:])

print("w224_b2_counter_race_test.py: %d ok, %d FAIL" %
      (3 - len(fails), len(fails)))
sys.exit(1 if fails else 0)
