#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""msg_concurrency_test.py — W136-T2: THE PER-TICK MESSAGE-BODY
CONCURRENCY GATE (CUTSCENE_LOADER_DESIGN.md §6 item 8: "the per-tick
message-body concurrency (msg+timer+wait in one tick)").

THE ENGINE LAW (silent-hill-decomp, verbatim):
  A driver step's case body runs its MESSAGE DISPLAY and its TIMER
  ADVANCE and its WAIT in the SAME tick — the canonical form is NURSE1
  case 4 (src/maps/map7_s01/map7_s01_2.c:273-277):

      case 4:
          Event_DisplayMapMsgWithAudio(17, &D_800E2C64, &D_800E14E8);
          Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(10.0f),
                                    Q12(0.0f), Q12(20.0f), true, false);
          Event_WaitTimer(Q12(0.8f), false);
          break;

  — and the body RE-RUNS every tick while a gate blocks it (the re-run
  law). The message is GLOBAL state (g_SysWork.isMsgStringSet + the
  map_msg.c statics — cleared ONLY at the FINISH, map_msg.c:308) and it
  ticks EXACTLY ONCE per game tick (only a case calling Gfx_MapMsg_Draw
  ticks it). A gate's SysWork_StateStepIncrement — the SelectEntry0
  advance at events_util.c:571-573, Event_WaitTimer's at events_util.c:
  88-95, Event_CutsceneTimerAdvance's at Event_CutsceneTimerAdvance.h:
  38-41 — NEVER ends the case body: the body's later calls still run
  that tick, the case's own `break` ends the tick, and the NEXT case
  body runs NEXT tick. Each page-FINISH fires the next audioCmds[] XA
  line through the caller's ONE static cursor (events_util.c:564-580:
  SD_Call(audioCmds[*audioIdx]); *audioIdx += 1; — the cursor is the
  driver fn's own, reset ONLY at its case 0, map7_s01_2.c:233).

THE PORT (src/sh1_dms.c sh1_dms_sem_walk, W136-T2): the msg gate's INIT
tick and FINISH tick fall through to the timer/wait gates of the same
case body (no early return/continue), and a firing gate at a
message-live tick ends the tick at the case's break (no in-tick
re-dispatch — the re-dispatch double-ticked the message body and
double-advanced the timer).

THIS GATE boots NURSE1@ERFBFC headless with FOGPOC_TIMTRACE=1 +
FOGPOC_STEPTRACE=1 and proves, on the interleaved per-game-tick stream
(one [TIM] before=... line per game tick, the [steptrace] lines inside
its window):
  1. INIT-TICK CONCURRENCY — on the tick msg 17 starts (the case-4 INIT
     via the 2->3->4 fall-through chain), the step-4 timer row advanced
     the timeline by rate*dt (Q12(10)/30 = ~0.333): the whole case body
     ran, not just the msg init (the A1 §6 D-4 divergence on main).
  2. FULL-WINDOW CONCURRENCY — EVERY game tick of the msg-17 display
     (the INIT tick through the FINISH tick) advances the timer by
     exactly rate*dt: no 0.0 deltas (a stolen tick — main's INIT return
     and FINISH continue) and no ~2*dt deltas (the double advance of
     main's in-tick re-dispatch 4->5->6).
  3. THE RE-RUN CADENCE — every game tick of the window carries AT MOST
     ONE [steptrace] line at a message-carrying step (4/6): the message
     body ticks exactly once per game tick (main's wait-fire tick carries
     the 4 AND 6 lines — the double msg tick: displayLength +4,
     mapMsgTimer -2*dt).
  4. THE STATIC-CURSOR AUDIO LAW — the 12 audioCmds fire in the exact
     engine order [4690, 4677, 4686, 4670, 4669, 4685, 4679, 4689,
     4672, 4673, 4682, 4671] (the driver's ONE D_800E2C64 cursor across
     its steps 4/6/9/10/12 — msg 18's 6 pages fire 6, msg 24's 3 fire 3,
     msg 27's 2 fire 2; NOT reset at step 6 — the re-display continues
     the cursor at 4677, events_util.c:577-578).
  5. STRUCTURE — the messages start at their steps (4/6/9/10/12) and the
     walk reaches the DEFAULT-clause END (the driver's own terminator).

CONTROL MODE: `--control BIN` (or the MSGCONC_CONTROL env) runs the SAME
five checks against a PRISTINE binary and EXPECTS the failures — the
proof this gate detects the divergence (on pristine main: check 1 FAILS
(the 0.0 INIT delta), check 2 FAILS (a 0.0 and a 0.664 delta), check 3
FAILS (the 4,5,6 double-msg-tick window)). The gate's own verdict needs
the CONTROL to fail where the fixed binary passes.

Usage: python3 tools/tests/msg_concurrency_test.py [--bin <fog_poc>]
                                             [--control <pristine fog_poc>]
       BIN defaults to the repo's ./fog_poc; the CONTROL defaults to
       $MSGCONC_CONTROL (unset = no control run).
       The corpus: $NURSE1_E2E or /home/z/my-project/nurse1e2e/ERFBFC.glb
       (the same staged room the cutscene_dialogue_test uses).
Exit 0 PASS / 1 FAIL.
"""
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

BIN = (sys.argv[sys.argv.index("--bin") + 1]
       if "--bin" in sys.argv else os.path.join(ROOT, "fog_poc"))
CTRL = (sys.argv[sys.argv.index("--control") + 1]
        if "--control" in sys.argv else os.environ.get("MSGCONC_CONTROL"))
E2E = os.environ.get("NURSE1_E2E",
                    "/home/z/my-project/nurse1e2e/ERFBFC.glb")

DT = 1.0 / 30.0
RATE = 10.0            # NURSE1 case 4/6's Event_CutsceneTimerAdvance rate
                        # (Q12(10.0f), map7_s01_2.c:275/:285)
EXPECT_D = RATE * DT    # the per-tick timer advance during the msg window
MSG_STEPS = (4, 6)      # the msg-17-carrying steps of func_800D725C
AUDIOCMDS = [4690, 4677, 4686, 4670, 4669, 4685, 4679, 4689,
             4672, 4673, 4682, 4671]      # D_800E14E8, the 12 lines


def boot(binpath):
    """one headless NURSE1 boot; returns (rc, stdout, stderr)."""
    env = dict(os.environ)
    env["FOGPOC_STEPTRACE"] = "1"
    env["FOGPOC_TIMTRACE"] = "1"
    env["FOGPOC_VERBOSE"] = "1"
    cwd = os.path.dirname(E2E)
    with tempfile.TemporaryDirectory(prefix="w136t2_") as tmp:
        p = subprocess.run(
            [binpath, "--glb", E2E, "--input", cwd,
             "--cutscene", "NURSE1", "--no-hud",
             "--audio-dump", os.path.join(tmp, "m.wav"),
             "--audio-seconds", "50"],
            cwd=cwd, env=env, capture_output=True, timeout=600,
            text=True, errors="replace")
        return p.returncode, p.stdout or "", p.stderr or ""


def parse_ticks(stderr):
    """the per-game-tick records: each [TIM] before= line opens a game
    tick; the [steptrace] lines that follow it (before the next [TIM])
    are that tick's walk iterations (the FIRST one is the dispatch step
    — the engine's switch read; later ones are the in-tick fall-through
    chains)."""
    recs = []
    for line in stderr.splitlines():
        if line.startswith("[TIM] before="):
            m = re.search(r"before=(-?[0-9.]+)", line)
            if not m:
                continue
            recs.append({"tim": float(m.group(1)), "steps": []})
        elif line.startswith("[steptrace]") and recs:
            m = re.search(
                r"step=(-?\d+) fn=\d+ timer=-?[0-9.]+ msgIdx=(-?\d+) "
                r"audioIdx=(\d+)", line)
            if m:
                recs[-1]["steps"].append(
                    (int(m.group(1)), int(m.group(2)), int(m.group(3))))
    return recs


def run_checks(name, binpath, expect_pass):
    """the five laws; returns (fail_count, detail lines). expect_pass:
    True = the fixed binary MUST pass; False = the CONTROL (pristine)
    binary — the SAME checks, reported as the detected divergences."""
    fails = 0
    details = []

    def check(tag, ok, note=""):
        nonlocal fails
        if expect_pass:
            print("[%s] %-62s%s" % ("PASS" if ok else "FAIL", tag,
                                    (" — %s" % note) if note else ""))
            if not ok:
                fails += 1
        else:
            # the CONTROL: a FAILING check = a DETECTED divergence
            state = "DETECTED" if not ok else "not-detected"
            print("        [%s] %s%s" % (state, tag,
                                       (" — %s" % note) if note else ""))
            if not ok:
                fails += 1
        if note:
            details.append("%s: %s" % (tag, note))
        return 0 if ok else 1

    print("-- %s: %s" % (name, binpath))
    rc, out, err = boot(binpath)
    recs = parse_ticks(err)
    check("boot rc + the [TIM]/[steptrace] stream",
          rc == 0 and len(recs) > 200,
          "rc=%d ticks=%d" % (rc, len(recs)))
    if not recs:
        return fails, details

    # the msg-17 window: the INIT tick (the first game tick carrying a
    # step=4 iteration — the 2->3->4 fall-through chain lands case 4's
    # body, msg 17's INIT, in that same tick) through the last tick
    # before the first step=7 tick (the post-FINISH dispatch).
    try:
        init = next(i for i, r in enumerate(recs)
                    if any(s[0] == 4 for s in r["steps"]))
        s7 = next(i for i, r in enumerate(recs)
                  if any(s[0] == 7 for s in r["steps"]))
    except StopIteration:
        check("the msg-17 window found (steps 4..6 -> 7)", False,
              "no step-4/step-7 records in the stream")
        return fails, details
    window = recs[init:s7]

    # 1. the INIT-tick concurrency (the whole case body ran on the tick
    #    the message started — the timer advanced rate*dt)
    d_init = recs[init + 1]["tim"] - recs[init]["tim"]
    check("1. the INIT tick runs the whole body (timer +%0.3f)"
          % EXPECT_D, abs(d_init - EXPECT_D) < 0.02,
          "delta=%0.3f" % d_init)

    # 2. the full-window concurrency: EVERY display tick advanced the
    #    timer at exactly rate*dt (no stolen ticks, no double advances)
    deltas = [recs[i + 1]["tim"] - recs[i]["tim"] for i in range(init, s7)]
    bad = [(i - init, round(d, 3)) for i, d in
           zip(range(init, s7), deltas) if abs(d - EXPECT_D) > 0.02]
    census = Counter(round(d, 3) for d in deltas)
    check("2. EVERY msg-window tick advances the timer rate*dt "
          "(%d ticks)" % len(deltas), not bad,
          "violations at window ticks %s (census %s)" %
          (bad[:6], dict(census)))

    # 3. the re-run cadence: at most ONE msg-step iteration per game
    #    tick (the message body ticks exactly once per tick)
    dbl = [(i, [s[0] for s in r["steps"]]) for i, r in enumerate(window)
           if sum(1 for s in r["steps"] if s[0] in MSG_STEPS) > 1]
    check("3. the message body ticks EXACTLY ONCE per game tick "
          "(no 4+6 double-tick window)", not dbl,
          "double-tick windows: %s" % dbl[:4])

    # 4. the static-cursor audio law: the 12 audioCmds in exact order
    fires = [int(m) for m in
             re.findall(r"dialogue XA fires: sfxId (\d+)", out)]
    check("4. the 12 audioCmds fire in the static-cursor order",
          fires[:len(AUDIOCMDS)] == AUDIOCMDS,
          "fired %r" % (fires[:14],))

    # 5. the structure: the starts + the DEFAULT END
    starts = set((int(a), int(b)) for a, b in re.findall(
        r"msg (\d+) starts at step (\d+)", out))
    want = {(17, 4), (18, 9), (24, 10), (27, 12)}
    check("5. the msg starts at their steps + the DEFAULT-clause END",
          want <= starts and "DEFAULT clause" in out,
          "starts=%s default=%s" % (sorted(starts),
                                    "DEFAULT clause" in out))
    return fails, details


def main():
    ok = True
    fails, _ = run_checks("the W136-T2 walk", BIN, True)
    if fails:
        ok = False
    if CTRL:
        print("-- the CONTROL (the pristine pre-W136 binary — the SAME")
        print("   checks; every DETECTED line is a divergence this gate")
        print("   pins):")
        cfails, _ = run_checks("pristine main", CTRL, False)
        if cfails == 0:
            print("[FAIL] the CONTROL passed — the gate lost its detector")
            ok = False
        else:
            print("[PASS] the CONTROL fails on pristine main (%d detected "
                  "divergences — the gate is live)" % cfails)
    else:
        print("NOTE: no --control binary (set MSGCONC_CONTROL or pass "
              "--control for the pristine-main proof)")
    print("msg_concurrency_test: %s" % ("ALL PASS" if ok else "FAILURES"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
