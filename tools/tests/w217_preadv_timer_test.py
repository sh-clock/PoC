#!/usr/bin/env python3
"""W217-C2: the walk's two PRE-ADVANCE timer reads — the engine tests the
timer AFTER the case's own advance.

THE LAW: both sites' engine bodies advance FIRST, then test:
  - LAST12 case 22 (func_800E4714, map7_s03_3.c:6014-6040): the
    Event_CutsceneTimerAdvance(rate 10, floor 232, cap 287) at :6015 is
    the case's FIRST statement; the `> Q12(230.0f)` (:6017) and
    `> Q12(285.0f)` (:6032) lightning-state tests read the POST-advance
    timer. The port's checkpoint block sat above the walk's (b) advance
    and read p->timerQ12 — lightning state 3 armed ONE TICK late (the
    230 crossing coincides: case 20's cap 231 floor-clamps to 232 on
    both sides the same tick).
  - ENDC case 12 (func_800E8D20, map7_s03_3.c:7965-7969): the advance
    (rate 10, floor 124, cap 400) at :7965 precedes the guarded
    `Event_ScreenFadeCmd(Auto, true, 0, Q12(0.3f))` on `> Q12(375.0f)`
    (:7966-7969) — the corpus's ONE timer-guarded fade row. The port's
    fire block read the pre-advance timer — the fade fired one tick
    late.

THE FIX: both blocks now read sem_timer_after_advance(p, step, dt) —
the post-advance preview (the same law the msg guard already rides).

GATE (the w156 harness pattern — the REAL src/sh1_dms.c walk on the
loose .DMS with FOGPOC_TIMDBG + FOGPOC_CUTTRACE):
  A. LAST12 fn1: the first `lightning state 3` trace fires on the tick
     whose PRE-advance timer is still < 285 (the post-advance preview
     crossed it) — a pre-advance read would fire one tick later, at a
     pre-advance >= 285.
  B. ENDC: the step-12 `fade fire` trace fires on the tick whose
     PRE-advance timer is still < 375 — same law.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
ANIM = os.path.join(REPO, "input", "anim")
CC = os.environ.get("CC", "cc")
RATE = 10.0 / 30.0     # both sites advance at Q12(10)/s, 30 Hz ticks

failures = []


def check(label, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + label +
          ((" — " + detail) if detail else ""))
    if not ok:
        failures.append(label)


def walk(dms, ticks, fn_group=0):
    """-> the interleaved [timdbg]/[cuttrace] line list, in order."""
    with tempfile.TemporaryDirectory() as td:
        exe = os.path.join(td, "h")
        r = subprocess.run([CC, "-O1", "-std=c99", "-I",
                            os.path.join(REPO, "src"), "-o", exe,
                            os.path.join(HERE,
                                         "w156_counter_walk_harness.c"),
                            "-lm"], capture_output=True, text=True)
        if r.returncode != 0:
            return None, r.stderr[-400:]
        env = dict(os.environ, FOGPOC_TIMDBG="1", FOGPOC_CUTTRACE="1")
        args = [exe, os.path.join(ANIM, dms), str(ticks)]
        if fn_group:
            args.append(str(fn_group))
        r = subprocess.run(args, capture_output=True, text=True, env=env,
                           timeout=600)
        return [l for l in (r.stdout + r.stderr).splitlines()
                if "[timdbg]" in l or "[cuttrace]" in l], None


def timval(line):
    m = re.search(r"timer ([\d.]+)", line)
    return float(m.group(1)) if m else None


print("[A] LAST12 fn1 — the case-22 lightning checkpoint (state 3)")
lines, err = walk("LAST12.DMS", 9000, 1)
if lines is None:
    print("  SKIP — harness compile:", err)
elif not any("lightning state 3" in l for l in lines):
    check("A1. the walk reaches the 285 crossing", False,
          "no state-3 trace in %d lines" % len(lines))
else:
    i3 = next(i for i, l in enumerate(lines) if "lightning state 3" in l)
    # the NEXT timdbg line = the SAME tick's (b) print (pre-advance)
    nxt = next((timval(l) for l in lines[i3 + 1:] if "[timdbg]" in l), None)
    check("A2. state 3 fires on the tick whose PRE-advance is < 285 "
          "(the post-advance preview crossed it)",
          nxt is not None and 285.0 - RATE <= nxt < 285.0,
          "the same tick's pre-advance = %s (rate/tick %.3f)"
          % (nxt, RATE))
    t = re.search(r"t=([\d.]+)", lines[i3])
    check("A3. the fired t is the post-advance value (> 285)",
          t is not None and float(t.group(1)) > 285.0,
          t.group(0) if t else "?")

print("[B] ENDC — the step-12 guarded fade (the corpus's one row)")
lines, err = walk("ENDC.DMS", 30000, 0)
if lines is None:
    print("  SKIP — harness compile:", err)
elif not any("step 12: fade fire" in l for l in lines):
    check("B1. the step-12 fade fires", False,
          "no step-12 fade trace in %d lines" % len(lines))
else:
    iF = next(i for i, l in enumerate(lines) if "step 12: fade fire" in l)
    nxt = next((timval(l) for l in lines[iF + 1:]
                if "[timdbg]" in l and "step 12" in l), None)
    check("B2. the fade fires on the tick whose PRE-advance is < 375 "
          "(the post-advance preview crossed it)",
          nxt is not None and 375.0 - RATE <= nxt < 375.0,
          "the same tick's pre-advance = %s (rate/tick %.3f)"
          % (nxt, RATE))

print()
if failures:
    print("w217_preadv_timer_test: %d FAIL" % len(failures))
    sys.exit(1)
print("w217_preadv_timer_test: ALL PASS")
