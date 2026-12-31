#!/usr/bin/env python3
"""w224_falls_boundary_test.py — the W152 tick-boundary's falls<0 leg.

THE BUG (W224, found by the randomized CH-D audit): the W152 fold wrote
the falls-absent leg of the tick-boundary law INVERTED —

    int contOnAdv = (falls < 0) ? msgLive : falls;      // WRONG
    int contOnAdv = (falls < 0) ? !msgLive : falls;     // the law

The pre-W152 form (the law the fold was replacing — eight firing gates
carried it, work/v4/PoC/src/sh1_dms.c:5201 et al.) was
`if (!msgLive) continue;`: NO message live -> the fast-forward
re-dispatch (the next case body runs in the SAME tick); a message LIVE
-> the case's own break ends the tick (the W136-T2 law: the in-tick
re-dispatch would double-tick the message at a chained msg-carrying
step, map7_s01_2.c:273-277). The inverted leg did BOTH backwards on the
falls-absent route (an old-vintage pre-W152 GLB embed, the documented
supported class at sh1_dms.c:5114 — the W199 record's hazard 1):
  * a live message RE-DISPATCHED in-tick (HSPTL2's msg-15 FINISH tick
    walked case 5's body in the same tick: the 4 -> 6 skip);
  * a quiet advance RETURNED (HSPTL2's 0 -> 4 fall-through chain cost 4
    ticks instead of the one-tick fast-forward).

THIS GATE compiles tools/tests/w224_falls_probe_harness.c (the REAL
sh1_dms.c walk — the w156 harness's own include/stub list) and drives
HSPTL2 with the falls rows WIPED after the attach (the falls-absent
embed route), asserting on the transition stream:
  1. no msg-step skip: no transition X -> X+2 (or further) where X is
     one of HSPTL2's msg-carrying steps {4, 6, 9, 12, 18, 20, 22, 24,
     28} — the msg FINISH advance must end the tick (BASE: 4 -> 6 at
     the msg-15 FINISH tick);
  2. the fast-forward lives: the boot chain 0 -> 4 completes by tick 2
     (BASE: tick 4 — every quiet advance returned).

Usage: python3 tools/tests/w224_falls_boundary_test.py [ANIM_DIR]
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

# HSPTL2's msg-carrying steps (tools/driver_semantics.json: msgs rows at
# steps 4/6/9/12/18/20/22/24/28 — func_800D0C14)
MSG_STEPS = {4, 6, 9, 12, 18, 20, 22, 24, 28}

fails = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name +
          ((" — " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name)


with tempfile.TemporaryDirectory() as td:
    exe = os.path.join(td, "w224_probe")
    r = subprocess.run([BIN, "-O1", "-std=c99", "-I",
                        os.path.join(REPO, "src"), "-o", exe,
                        os.path.join(HERE, "w224_falls_probe_harness.c"),
                        "-lm"], capture_output=True, text=True)
    if r.returncode != 0:
        print("  FAIL harness compile:", r.stderr[-600:])
        sys.exit(1)

    dms = os.path.join(ANIM, "HSPTL2.DMS")
    if not os.path.isfile(dms):
        print("  SKIP — no", dms)
        sys.exit(0)

    out = subprocess.run([exe, dms, "6000", "1"],
                         capture_output=True, text=True, timeout=180)
    trans = [(int(m.group(1)), int(m.group(2)), int(m.group(3)))
             for m in re.finditer(r"STEP (\d+) (-?\d+) -> (-?\d+)", out.stdout)]

    # 1. no msg-step skip (the W136-T2 double-tick law on the
    #    falls-absent route)
    bad = [(t, a, b) for (t, a, b) in trans
           if a in MSG_STEPS and b > a + 1]
    check("1. no msg-step in-tick re-dispatch skip (the W136-T2 law holds "
          "on the falls-absent route)", not bad,
          "skips at msg steps: %s" % bad[:4])

    # 2. the fast-forward lives (the boot fall-through chain completes
    #    by tick 2; the inverted leg costs one tick per quiet advance)
    to4 = [t for (t, a, b) in trans if b >= 4]
    check("2. the boot 0 -> 4 fall-through chain completes by tick 2 "
          "(the !msgLive fast-forward)", bool(to4) and to4[0] <= 2,
          "reached 4 at tick %s (transitions %s)" %
          (to4[:1], trans[:6]))

    # 3. sanity: the walk still ENDS (the wipe never stalls the walk)
    check("3. the wiped walk reaches its natural END",
          "END " in out.stdout, "tail=%s" % out.stdout.splitlines()[-3:])

print("w224_falls_boundary_test.py: %d ok, %d FAIL" %
      (3 - len(fails), len(fails)))
sys.exit(1 if fails else 0)
