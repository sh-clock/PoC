#!/usr/bin/env python3
"""amuse1_msg17_guard_test.py — W161-F3 gate: AMUSE1's message 17 at
step 15 is guarded by the timer.

Decomp law (src/maps/map6_s04/map6_s04_2.c:2574-2584, func_800E3EF4 case 15):
  Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(10.0f), Q12(216.0f),
                             Q12(243.0f), false, true);
  if (g_Cutscene_Timer >= Q12(219.0f))
      Event_DisplayMapMsgWithAudio(17, &D_800ED5AC, D_800EBA34);
The guard is evaluated AFTER the same tick's timer advance, and
Q12(219.0f) = (s32)(219.0 * 4096) = 897024.

Checks:
 1. driver_semantics.json AMUSE1 msgs: the step-15 msgIdx-17 row carries
    timerGuardQ12 == 897024 and timerGe == true, cite line 2581.
 2. src/sh1_dms_dr_tab.h: the Sh1SemCMsg row for step 15 / msg 17 carries
    the guard (hasTimerGe = 1, timerGeQ12 = 897024).
 3. Runtime: the AMUSE1 cutscene starts message 17 only on the tick whose
    post-advance timer is >= 897024 (the trace line
    "[cutscene] msg 17 start: step 15 timer Q12 <t>" logs the timer; t
    must be >= 897024, and the first start's timer must be < 897024 + one
    tick of advance, i.e. the start is the first tick at or past the guard).
"""
import json, os, re, subprocess, sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
GUARD = 897024          # Q12(219.0f)
TICK_MAX = 897024 + 4096 * 10 // 60 + 2   # one 60fps tick of rate 10/s, +slack


def main():
    fails = []

    d = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json"),
                       encoding="utf-8"))
    rows = [m for m in d["drivers"]["AMUSE1"]["msgs"]
            if m.get("step") == 15 and m.get("msgIdx") == 17]
    if len(rows) != 1:
        fails.append("1 expected one AMUSE1 step-15 msg 17 row, got %d" % len(rows))
    else:
        r = rows[0]
        if r.get("timerGuardQ12") != GUARD or r.get("timerGe") is not True:
            fails.append("1 data guard %r/%r != %d/true" %
                         (r.get("timerGuardQ12"), r.get("timerGe"), GUARD))
        if "map6_s04_2.c:2583" not in r.get("cite", ""):
            fails.append("1 cite %r lacks the call line 2583" % r.get("cite"))

    hdr = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"), encoding="utf-8").read()
    # the struct carries the guard and the step-15 msg-17 row has it
    # (W236: the rows also carry the fn field — the W183-F4 pair law)
    if ("int32_t timerGeQ12; int8_t hasTimerGe;"
            " char fn[40]; } Sh1SemCMsg;") not in hdr:
        fails.append("2 Sh1SemCMsg lacks timerGeQ12/hasTimerGe")
    # W236 correction: the step-15 msg-17 site lives in func_800E3244
    # (map6_s04_2.c:2427 defines it; the guard site :2575-2582 is inside;
    # func_800E3EF4 does not start until :2719 — it serves AMUSE2/AMUSE2B,
    # the W197/W214 halves, NOT AMUSE1). The #1315 amendment asserted the
    # wrong fn and false-failed against the correct regen.
    if not re.search(r'\{ 15, 0, 17, [\d, ]*, %d, 1, "func_800E3244" \}'
                     % GUARD, hdr):
        fails.append("2 header row (step 15, msg 17) lacks guard %d" % GUARD)

    fog = os.path.join(REPO, "fog_poc")
    if not os.path.exists(fog):
        fails.append("3 fog_poc not built")
    else:
        # W236: the GLB path is env-gated (W236_AMUSE1_GLB) — the hard-coded
        # /home/user/glbs/APU0002.glb layout (a foreign box) false-FAILs
        # check 3 everywhere else (the #1306 env-var precedent). Without a
        # GLB the walk runs the no-embed fallback surface, which arms the
        # guarded row identically (primary-verified: msg 17 start: step 15
        # timer Q12 897656, in [GUARD 897024, TICK_MAX 897708]).
        glb = os.environ.get("W236_AMUSE1_GLB")
        cmd = [fog, "--input", os.path.join(REPO, "input")]
        if glb:
            cmd += ["--glb", glb]
        cmd += ["--cutscene", os.path.join(REPO, "input", "anim", "AMUSE1.DMS"),
                "--benchmark", "60000", "--fps", "60", "--verbose"]
        out = subprocess.run(
            cmd, capture_output=True, text=True, errors="replace", timeout=900)
        log = out.stdout + out.stderr
        hits = re.findall(r"msg 17 start: step 15 timer Q12 (-?\d+)", log)
        if not hits:
            fails.append("3 runtime: message 17 never started at step 15")
        else:
            t = int(hits[0])
            if t < GUARD:
                fails.append("3 runtime: message 17 started at timer %d < guard %d" % (t, GUARD))
            if t > TICK_MAX:
                fails.append("3 runtime: message 17 started late, timer %d > %d" % (t, TICK_MAX))

    for f in fails:
        print("FAIL", f)
    print("PASS" if not fails else "FAILED (%d)" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
