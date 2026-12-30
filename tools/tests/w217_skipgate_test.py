#!/usr/bin/env python3
"""W217-C1: the kind-2 (RAW-form) skip gate does NOT zero the accumulators
— SQSU's fade sub-machine carries into the skip-target case.

THE LAW (game.h:448-514): SysWork_StateStepSet/StateStepIncrement zero
sysStateStepData[0]/[1] + sysStateSteps[1]/[2]; the RAW write
`g_SysWork.sysStateSteps[0] = EventState_Skip` (SQSU's gate,
map4_s01_2.c:1148-1153 — the corpus's ONLY kind-2 gate) zeroes NOTHING.
The fade sub-machine's leg (sysStateSteps[2]) survives into case 14.

THE ENGINE (func_800D4410): case 12 dispatches a 1.0 s fade-Auto
(:1243, sub-machine leg 0 -> steps[2]=1); a skip mid-fade re-points to
case 14 (EventState_Skip), whose Auto cmd (:1251-1253) takes leg 1 —
it POLLS Screen_IsFadeFinished() (events_util.c:226/:280-291) and the
mid-run fade runs out; only then Event_SysStateStepIncrement advances
to the default clause. The old port reset semFadeAcc at EVERY gate —
case 14 RE-DISPATCHED a Q12(0)-timestep fade from progress 0 (the
fallback-rate restart: fade.c:66-79), a visible snap-back + re-fade.

THE PROOF (this gate): the REAL walk + the REAL fade machine (the
w217_skipgate_harness — the w156 include chain + src/sh1_raster.c and
the per-tick fade pump sh1_main.c:709 runs) on the loose SQSU.DMS,
with the platform skip-click latch set at tick 1113 (mid case-12 fade):
  A. NO 'step 14: fade fire' — the carried acc blocks the re-dispatch.
  B. the 14 -> 15 transition lands ~29 ticks after the skip (the
     in-flight 1.0 s fade's remaining time; the pre-W217 counterfactual
     re-fired at the fallback rate and advanced ~11 ticks after).
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
ANIM = os.path.join(REPO, "input", "anim")
DMS = os.path.join(ANIM, "SQSU.DMS")
CC = os.environ.get("CC", "cc")

failures = []


def check(label, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + label +
          ((" — " + detail) if detail else ""))
    if not ok:
        failures.append(label)


if not os.path.isfile(DMS):
    print("w217_skipgate_test: SKIP (no SQSU.DMS)")
    sys.exit(0)

with tempfile.TemporaryDirectory() as td:
    exe = os.path.join(td, "h")
    r = subprocess.run([CC, "-O1", "-std=c99", "-I",
                        os.path.join(REPO, "src"), "-o", exe,
                        os.path.join(HERE, "w217_skipgate_harness.c"),
                        "-lm"], capture_output=True, text=True)
    if r.returncode != 0:
        print("  FAIL harness compile:", r.stderr[-500:])
        sys.exit(1)
    env = dict(os.environ, FOGPOC_CUTTRACE="1")
    # W218 re-derivation: tick 1140 = mid case-12 fade (the fade fires
    # at the case-12 ENTRY ~1128, 1.0 s = 30 ticks, completes ~1158). The
    # authored tick 1113 predated the W217 wave's timer law fixes
    # (#1153-#1156) which shifted the SQSU step schedule forward ~18
    # ticks — the walk is now MORE engine-accurate, so the scenario's
    # fixed click tick tracks it (verified live: click@1140 -> no
    # step-14 re-fire, 14->15 at 1161 riding the in-flight fade).
    r = subprocess.run([exe, DMS, "1140", "3000"], capture_output=True,
                       text=True, env=env, timeout=600)
    out = r.stdout + r.stderr
    lines = out.splitlines()

    step14_fire = [l for l in lines if "step 14: fade fire" in l]
    check("A. NO step-14 fade re-fire — the kind-2 gate carries the "
          "fade sub-machine leg (the in-flight fade continues)",
          not step14_fire, "; ".join(step14_fire[:1]))

    m = next((l for l in lines if re.search(r"STEP (\d+) 14 -> 15", l)),
             None)
    tick14 = int(re.search(r"STEP (\d+)", m).group(1)) if m else None
    check("B. the 14 -> 15 advance rides the IN-FLIGHT fade's completion "
          "(~21 ticks after the 1140 skip, at the fade's ~1158 end; the "
          "pre-W217 re-fire advanced ~11 ticks after, at the fallback "
          "rate)",
          tick14 is not None and 1158 <= tick14 <= 1163,
          "STEP 14->15 at tick %s" % tick14)

    click = any("CLICK 1140" in l for l in lines)
    gate = any("the SKIP gate -> StateStepSet(0, 14)" in l and
               "raw sysStateSteps[0] = N form" in l for l in lines)
    check("C. the scenario itself (the click at 1140 + the kind-2 gate "
          "fired from case 12's fade window)", click and gate)

print()
if failures:
    print("w217_skipgate_test: %d FAIL" % len(failures))
    sys.exit(1)
print("w217_skipgate_test: ALL PASS")
