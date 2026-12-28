#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""w197_vfxwire_test.py — W197-VFXWIRE: THE CUTSCENE SMOKE WIRING GATE.

THE LAW (silent-hill-decomp, read LIVE below — never hardcoded):
  func_800E7944(N)  map6_s04_2.c — the AMUSE1 parasite-smoke family's own
                    stage fn (the smoke.c 28-slot family; N: 0 = start +
                    the seeded emitter, 1 = shrink + the parasite follow
                    switch, 2 = the per-tick bone re-anchor, 3 = the kill
                    — every 13/14 slot freed). The AMUSE1 driver
                    func_800E3244 calls it at:
                      case 6  :2515  stage 0 (one-shot at entry)
                      case 7  :2521  stage 2 (PER-TICK: the case re-runs
                                        while the timer row advances)
                      case 8  :2528  stage 1 (one-shot at entry)
                      case 9  :2534  stage 2 (PER-TICK)
                      case 10 :2543  stage 3 (one-shot at entry)
                      default :2657  stage 3 (the END)
                    The follow state (the D_800EBB7C Q8 write inside the
                    fn, map6_s04_2.c:3996-4007) targets the LAST
                    stage-0/1 bone — the MSB offsets [0,-656,-336] for
                    stages 0/2 and [0,-224,320] for 1/2 (source order; the ICU
                    Y is NEGATIVE — 0xFFF2 as s16 = -14 Q8, x16 = -224,
                    map6_s04_2.c:4000; the W205 sign-flip fix).

THE PORT: the smokeStage rows (tools/gen_driver_semantics.py's
extraction -> tools/driver_semantics.json -> the compiled table) +
sem_smoke_stage_apply (src/sh1_dms.c: the DMS bone resolve + the
offsets -> sh1_smoke_cutscene_stage, sh1_smoke.c:605 — the smoke
module's own family binding 1 = MAP6_S04). BEFORE W197: the module
existed with the right math and NO driver rows — the AMUSE1 smoke
never fired in the walk (user bug #1's remaining body).

GATES:
  A. THE ENGINE CENSUS, live from the decomp (the 6 sites + their case
     contexts + the per-tick repeat law for the timer-advance cases).
  B. THE ROWS == the census (steps/stages/repeats/offsets verbatim).
  C. THE E2E — the AMUSE1 walk (room APU0002) fires the 6 stages in
     engine order at their steps (the step-trace form); the OLD-code
     discriminator: ZERO smoke fires on pristine main (no rows).

Usage: python3 tools/tests/w197_vfxwire_test.py
  Env: SH1_DECOMP (default /home/z/my-project/repos/silent-hill-decomp),
       VFXWIRE_REPO (default: this repo), CC.
Exit 0 PASS / 1 FAIL.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("VFXWIRE_REPO",
                      os.path.abspath(os.path.join(HERE, "..", "..")))
DECOMP = os.environ.get("SH1_DECOMP",
                        "/home/z/my-project/repos/silent-hill-decomp")
GLB = os.path.join(REPO, "glbs_all", "APU0002.glb")

fails = 0


def check(name, ok, detail=""):
    global fails
    if not ok:
        fails += 1
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" +
          (f" — {detail}" if detail else ""))


def text_of(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def main():
    import json
    src_path = os.path.join(DECOMP, "src/maps/map6_s04/map6_s04_2.c")
    if not os.path.isfile(src_path):
        print(f"SKIP: no decomp at {DECOMP} (set $SH1_DECOMP)")
        return 0
    src = text_of(src_path)

    print("=" * 72)
    print("W197-VFXWIRE: THE CUTSCENE SMOKE WIRING (live)")
    print("=" * 72)

    # ---- A. THE ENGINE CENSUS (live) ---------------------------------
    print("== A. THE ENGINE CENSUS (map6_s04_2.c, live)")
    # slice func_800E3244's body (the AMUSE1 driver)
    m = re.search(r"void func_800E3244\(.*?\n\{(.*?)\n\}", src, re.S)
    body = m.group(1) if m else ""
    check("A1 the AMUSE1 driver func_800E3244 exists", bool(body))
    sites = re.findall(r"func_800E7944\s*\(\s*(\d+)\s*\)\s*;", body)
    check("A2 the six func_800E7944 calls in the driver, engine order",
          sites == ["0", "2", "1", "2", "3", "3"], f"found {sites}")
    # the per-tick repeat law: cases 7/9 carry the timer rows (the case
    # re-runs every tick while the timer advances); 6/8/10 increment.
    for case, tick in ((6, False), (7, True), (8, False), (9, True),
                       (10, False)):
        cm = re.search(r"case %d:(.*?)(?=case \d+:|default:)" % case,
                       body, re.S)
        cbody = cm.group(1) if cm else ""
        has_timer = "Event_CutsceneTimerAdvance" in cbody
        has_inc = "StateStepIncrement" in cbody
        check(f"A3 case {case}: the {'per-tick timer case (re-runs)' if tick else 'one-shot case (increments)'} form",
              has_timer == tick and (has_inc != tick))

    # ---- B. THE ROWS == the census ------------------------------------
    print("== B. THE ROWS (tools/driver_semantics.json)")
    sem = json.load(open(os.path.join(REPO, "tools",
                                      "driver_semantics.json")))
    rows = sem["drivers"].get("AMUSE1", {}).get("smokeStages", [])
    got = [(r.get("step"), r.get("stage"), r.get("repeat"))
           for r in rows]
    want = [(6, 0, "entry"), (7, 2, "tick"), (8, 1, "entry"),
            (9, 2, "tick"), (10, 3, "entry"), (-1, 3, "entry")]
    check("B1 AMUSE1's six smokeStage rows == the census "
          "(step/stage/repeat)", got == want, f"got {got}")
    offs = [tuple(r.get("offQ12", [])) for r in rows]
    check("B2 the follow-state offsets (the D_800EBB7C source-order "
          "derivation: MSB [0,-656,-336] for 0/2, [0,-224,320] for 1/2 "
          "(the W205 sign fix: the ICU Y is -224), [0,0,0] for the 3s)",
          offs == [(0, -656, -336), (0, -656, -336), (0, -224, 320),
                   (0, -224, 320), (0, 0, 0), (0, 0, 0)], f"got {offs}")
    cites = [r.get("cite", "") for r in rows]
    check("B3 every row carries its live decomp cite",
          all("map6_s04_2.c" in c for c in cites) and len(cites) == 6)
    other = [n for n, d in sem["drivers"].items()
             if n != "AMUSE1" and d.get("smokeStages")]
    check("B4 the corpus-wide bound: ONLY AMUSE1 carries smoke rows "
          "(the chemical-pour smoke is a map-EVENT fn, never a DMS row)",
          other == [], f"extra: {other}")

    # ---- C. THE E2E ----------------------------------------------------
    print("== C. THE E2E (the AMUSE1 walk fires the stages)")
    binp = os.path.join(REPO, "fog_poc")
    dmsf = os.path.join(REPO, "input", "anim", "AMUSE1.DMS")
    if not (os.path.isfile(binp) and os.path.isfile(dmsf)
            and os.path.isfile(GLB)):
        print("  SKIP (no built fog_poc / AMUSE1.DMS / APU0002.glb — "
              "sections A-B still gate)")
    else:
        env = dict(os.environ)
        env.update({"FOGPOC_STEPTRACE": "1", "FOGPOC_VERBOSE": "1"})
        r = subprocess.run([binp, "--glb", GLB, "--cutscene", dmsf,
                            "--benchmark", "5000", "--fps", "30"],
                           cwd=REPO, capture_output=True, text=True,
                           errors="replace", timeout=420, env=env)
        out = r.stdout + r.stderr
        fired = re.findall(r"func_800E7944\((\d)\) — the smoke", out)
        # the engine order as RUNS: 0 | 2+ (per-tick) | 1 | 2+ (per-tick)
        # | 3 3 (case 10's one-shot + the default's END fire)
        seq = [int(f) for f in fired]
        runs = []
        for s in seq:
            if not runs or runs[-1][0] != s:
                runs.append([s, 1])
            else:
                runs[-1][1] += 1
        check("C1 the walk fires the smoke stages in engine order "
              "(runs 0 | 2+ | 1 | 2+ | 3x2 — the per-tick 2s repeat, "
              "the 3 pair = case 10 + the default)",
              [r[0] for r in runs] == [0, 2, 1, 2, 3] and
              runs[-1][1] == 2 and runs[1][1] > 1 and runs[3][1] > 1,
              f"runs {runs}")
        check("C2 the stage-3 kill pair (case 10 + the default END)",
              seq[-2:] == [3, 3], f"tail {seq[-3:]}")

    print()
    if fails:
        print(f"FAIL: {fails} check(s)")
        return 1
    print("ALL PASS — the cutscene smoke wiring (the AMUSE1 "
          "parasite-smoke family)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
