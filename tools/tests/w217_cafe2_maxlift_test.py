#!/usr/bin/env python3
"""W217-F2: CAFE2 case-10's STANDALONE MAX lift — the walk applies it.

THE BUG (pre-W217): the extractor's MAX scan lived ONLY inside the
timerHandMin branch (gen_driver_semantics.py:3388-3412), so a case whose
body writes `g_Cutscene_Timer = MAX(g_Cutscene_Timer, Q12(53.0f))` with
NO hand-MIN in the same case was never extracted. The corpus's one site:
CAFE2 case 10 (map0_s01_events.c:651, MapEvent_AirScreamerIntroCutscene) —
case 9's MIN caps the timer at 52.0 (:643-647), case 10 LIFTS it to 53.0
at the entry tick, case 11's SetState (:659) fires at 53, and case 12's
rate-15 advance (:663-667) runs 53 -> 75. Without the lift the port's
timer stayed 52.0 through cases 10-11 and case 12 started from 52.0 —
every timer-keyed sample in (52, 75] fired 1 DMS frame (1/15 s) late.

GATE SECTIONS (all must pass; a missing compiler/DMS SKIPs):
  A. the JSON: driver_semantics.json's CAFE2 entry carries the timerMax
     row (step 10, floorQ12 217088 = Q12(53.0f), cite :651) and NO other
     driver carries one (the LOCKER pairs ride floorQ12 on their handMin
     rows — the no-double-emission law).
  B. the compiled table: sh1_dms_dr_tab.h's k_semCTimerMaxes pool is
     exactly `{ 10, 0, 217088 }` and CAFE2's span row carries
     `k_semCTimerMaxes + 0, 1`.
  C. THE WALK (the live proof): the w156 harness pattern — the REAL
     src/sh1_dms.c walk on the loose CAFE2.DMS with FOGPOC_TIMDBG=1:
     step 9's row caps at 52.0 (rate 61440 = Q12(15), cap 212992 =
     Q12(52)) and STEP 12's FIRST debug line reads timer 53.00 (the
     lifted value — the counterfactual on pre-W217 main reads 52.00).
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
ANIM = os.path.join(REPO, "input", "anim")
DMS = os.path.join(ANIM, "CAFE2.DMS")
CC = os.environ.get("CC", "cc")

failures = []


def check(label, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + label +
          ((" — " + detail) if detail else ""))
    if not ok:
        failures.append(label)


print("[A] the source of truth (tools/driver_semantics.json)")
ds = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json"))
               ) if os.path.isfile(os.path.join(REPO, "tools",
                                                "driver_semantics.json")) \
    else None
if ds is None:
    check("A. driver_semantics.json present", False)
else:
    def entries(obj):
        out = {}
        def walk(o):
            if isinstance(o, dict):
                if "timerMaxes" in o and ("timerSteps" in o or
                                          "driverFns" in o):
                    out[id(o)] = o
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(obj)
        return list(out.values())
    ents = entries(ds)
    nonempty = [e for e in ents if e.get("timerMaxes")]
    check("A1. exactly ONE driver carries a timerMax row (CAFE2)",
          len(nonempty) == 1 and
          all("MAP0_S01" in str(e.get("overlays", "")) for e in nonempty),
          "%d non-empty of %d entries" % (len(nonempty), len(ents)))
    if nonempty:
        row = nonempty[0]["timerMaxes"][0]
        check("A2. the row: step 10, floorQ12 217088 (Q12(53.0f)), "
              "cite map0_s01_events.c:651",
              row.get("step") == 10 and row.get("floorQ12") == 217088 and
              "map0_s01_events.c:651" in row.get("cite", ""),
              json.dumps(row))

print("[B] the compiled table (src/sh1_dms_dr_tab.h)")
hdr = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h")).read()
m = re.search(r"static const Sh1SemCTimerMax k_semCTimerMaxes\[\] = \{"
              r"\s*(.*?)\};", hdr, re.S)
check("B1. the k_semCTimerMaxes pool is exactly { 10, 0, 217088 }",
      m is not None and m.group(1).strip() == "{ 10, 0, 217088 },",
      m.group(1).strip() if m else "MISSING")
cafe = re.search(r'\{ "CAFE2", k_semCDisp[^}]*\}', hdr)
check("B2. CAFE2's span row wires 1 timerMax",
      cafe is not None and
      re.search(r"k_semCTimerMaxes \+ 0, 1", cafe.group(0)) is not None)

print("[C] THE WALK — the REAL sh1_dms.c walk on the loose CAFE2.DMS")
if not (os.path.isfile(DMS) and os.path.isfile(
        os.path.join(HERE, "w156_counter_walk_harness.c"))):
    print("  SKIP — no CAFE2.DMS / harness (the corpus absent)")
elif failures:
    print("  SKIP — sections A/B failed")
else:
    with tempfile.TemporaryDirectory() as td:
        exe = os.path.join(td, "w217_walk")
        r = subprocess.run([CC, "-O1", "-std=c99", "-I",
                            os.path.join(REPO, "src"), "-o", exe,
                            os.path.join(HERE,
                                         "w156_counter_walk_harness.c"),
                            "-lm"], capture_output=True, text=True)
        if r.returncode != 0:
            check("C0. harness compile", False, r.stderr[-400:])
        else:
            env = dict(os.environ, FOGPOC_TIMDBG="1")
            r = subprocess.run([exe, DMS, "4000"], capture_output=True,
                               text=True, env=env, timeout=300)
            lines = [l for l in (r.stdout + r.stderr).splitlines()
                     if "[timdbg]" in l]
            s9 = [l for l in lines if "step 9:" in l]
            s12 = [l for l in lines if "step 12:" in l]
            check("C1. step 9's handMin row is the Q12(52) cap "
                  "(rate 61440 = Q12(15), cap 212992 = Q12(52))",
                  bool(s9) and "cap 212992" in s9[-1] and
                  "rate 61440" in s9[-1],
                  s9[-1] if s9 else "no step-9 lines")
            check("C2. STEP 12 OPENS AT TIMER 53.00 — the case-10 MAX "
                  "lift (the pre-W217 counterfactual reads 52.00)",
                  bool(s12) and "53.00" in s12[0],
                  s12[0] if s12 else "no step-12 lines")

print()
if failures:
    print("w217_cafe2_maxlift_test: %d FAIL" % len(failures))
    sys.exit(1)
print("w217_cafe2_maxlift_test: ALL PASS")
