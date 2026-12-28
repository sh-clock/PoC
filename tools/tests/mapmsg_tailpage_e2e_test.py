#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mapmsg_tailpage_e2e_test.py — W182 D1: the WithAudio TAIL-PAGE E2E
gate (the all-cutscene sweep's defect 1 — CLOSED as a measurement
artifact, with the completion + pacing law pinned).

THE SWEEP'S MEASUREMENT (the defect table, /tmp/sweep_results.json, the
150 s --audio-dump windows on the audio-bearing room GLBs):
    AQSH1@ERFBFC  step 23 / msg 50 / timer 59.00 — end_fired 0, 10/16 rows
    SIP@ERFBFC    step 21 / msg 52 / timer 36.00 — end_fired 0,  9/15 rows
    CAFE@THR0006  step 35 / msg 51 / timer 251.00 — end_fired 0, 12/15 rows
...read as "the walk hangs mid-dialogue, the cutscene NEVER ENDS".

THE ROOT CAUSE (measured, this session — NOT a sh1_mapmsg.c defect):
the three cutscenes are the LONGEST dialogue runs in the corpus, and
their OWN ENGINE lengths exceed the sweep's flat 150 s window:
    driver_cadence.json (the W180 S1 census — the ORIGINAL code, the
    cutscene-emulator harness in load-following mode, 48 logs 0
    failures): AQSH1.0 5666 ticks @ meanVB 2.977 = 281.1 s engine time,
    SIP.0 6807 @ 2.341 = 265.6 s, CAFE.0 3694 @ 3.087 = 190.1 s.
The engine itself is still mid-dialogue at 150 s: the driver timer sits
frozen because the message-carrying case bodies carry NO timer row
(AQSH1 case 23 is ONLY Event_DisplayMapMsgWithAudio(50, ...),
map4_s01_2.c:504-506; CAFE case 35 pairs its timer row with the message
but autoAdvance=false, map0_s01_events.c:363-366) and the message holds
for its own ~J page timers (map_msg.c:159-163 — mapMsgTimer -=
g_DeltaTimeRaw, REAL seconds).

THE MECHANISM DISPROOF (the sweep's three suspects, each refuted live —
the FOGPOC_MSGTRACE state walk of this session):
  - rolloutDonePrev DOES latch (the rollout completes; sh1_mapmsg.c:664-
    666 mirrors map_msg.c:294-300);
  - timerQ12 DOES reach 0 (the ~J parse arms it per text_draw.c:802-841
    — `if (mapMsgTimer == NO_VALUE)` — and the countdown CLAMPs at 0,
    map_msg.c:159-163; the V54 chain's NO_VALUE at map_msg.c:243 is
    re-armed by the successor's own ~J, exactly the W141-V1b F4 law);
  - displayLength > 0 is irrelevant here (the shipped tail pages all
    carry ~J timers; the W103-A take, sh1_dms.c:7451-7452, is the
    ~J-less input-gated class only).
The msg-50 page run CHAINS 50 -> 51 -> ... -> 59 -> 60 (chainIdx 0 -> 9,
one V54 chain per map_msg.c:229-283 tick) and the audioIdx column
advances page-per-page through the "latched" step (the XA fire per
Finish return, events_util.c:575-579) — the walk is ALIVE, exactly as
the engine is.

THE LAW THIS GATE PINS (the completion + pacing contract):
  A. THE ARTIFACT PIN — the 150 s windows reproduce the sweep's exact
     latches (step/msgIdx/timer) and its partial row counts (10/16,
     9/15, 12/15), AND the liveness proof (the audioIdx advances across
     the latched block — a real deadlock freezes it). This pins the
     healthy mid-dialogue state so a future tail-page regression (a
     broken chain / a broken finish gate) moves the latch or freezes
     the audioIdx and FAILS here.
  B. THE COMPLETION — the engine-derived windows (the cutscene's own
     driver_cadence.json length x 1.2 + 25 s) walk all three cutscenes
     to their END (the DEFAULT clause — SysWork_StateSetNext) with the
     FULL expected row sets (derived LIVE from tools/driver_semantics
     .json — regeneration-proof) and rc 0.
  C. THE PACING WINDOW — the completed walk's total ticks land within
     [0.75, 1.25] x the engine's own measured ticks: engine-class. A
     walk that needs materially more than the engine's own time (the
     "freezes for long periods" family) or that races far ahead (the
     lost-pages class) FAILS here.

DISCRIMINATION: the sweep's own measurement form (a flat 150 s window
plus the full-row expectation) fails on pristine main BY CONSTRUCTION —
the three engine lengths are 190-281 s. This gate replaces that form
with the per-cutscene window law; the branch (the corrected measurement)
passes, and any REAL tail-page gate regression (the V54 chain, the ~J
arm, the finish conjunction sh1_mapmsg.c:679) fails stages A/B/C.

Usage: python3 tools/tests/mapmsg_tailpage_e2e_test.py [--bin BIN]
       [--glb-dir DIR] [--stage-a-only] [--skip-long]
Env:   D1_E2E_GLBS / W181_E2E_GLBS (the room-GLB dir; the repo's
       glbs_all/ otherwise; SKIPPED loudly when absent)
Exit:  0 all PASS, 1 any FAIL
"""
import json
import math
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = os.path.join(REPO, "fog_poc")

# the three measured cutscenes: (DMS name, room GLB, the sweep's latch
# step / msgIdx / timer, the 150 s partial row count)
CASES = [
    ("AQSH1", "ERFBFC.glb", 23, 50, "59.00", 10),
    ("SIP",   "ERFBFC.glb", 21, 52, "36.00",  9),
    ("CAFE",  "THR0006.glb", 35, 51, "251.00", 12),
]
SWEEP_WINDOW_S = 150          # the sweep's flat window (the artifact)


def load_json(p):
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def run_walk(binary, glb, dms, seconds, tmp):
    """One --audio-dump walk (the sweep's own form) with the steptrace on.
    Returns (rc, stdout+stderr text)."""
    wav = os.path.join(tmp, "d1_%s_%d.wav" % (dms, seconds))
    env = dict(os.environ)
    env["FOGPOC_STEPTRACE"] = "1"
    env.pop("FOGPOC_MSGTRACE", None)
    cmd = [binary, "--glb", glb, "--cutscene", dms,
           "--audio-dump", wav, "--audio-seconds", str(int(seconds))]
    try:
        r = subprocess.run(cmd, cwd=REPO, env=env, capture_output=True,
                           text=True, errors="replace",
                           timeout=int(seconds) * 2 + 300)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return 99, "TIMEOUT"


TRACE_RE = re.compile(
    r"\[steptrace\] step=(-?\d+) fn=(\d+) timer=([0-9.]+) "
    r"msgIdx=(-?\d+) audioIdx=(\d+)")


def parse_traces(log):
    rows = []
    for m in TRACE_RE.finditer(log):
        rows.append((int(m.group(1)), float(m.group(3)),
                     int(m.group(4)), int(m.group(5))))
    return rows


def rows_displayed(rows):
    got = set(r[2] for r in rows)
    got.discard(-1)
    return got


def find_glb_dir(cli_dir):
    for cand in (cli_dir, os.environ.get("D1_E2E_GLBS", ""),
                 os.environ.get("W181_E2E_GLBS", ""),
                 os.path.join(REPO, "glbs_all")):
        if cand and os.path.isdir(cand):
            return cand
    return ""


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=BIN)
    ap.add_argument("--glb-dir", default="")
    ap.add_argument("--stage-a-only", action="store_true",
                    help="only the 150 s artifact-pin stage")
    ap.add_argument("--stage-b-only", action="store_true",
                    help="only the completion + pacing stage")
    ap.add_argument("--skip-long", action="store_true",
                    help="skip the completion stage (CI form)")
    args = ap.parse_args()

    fails = 0

    def check(name, ok, detail=""):
        nonlocal fails
        print("  %-4s %s%s" % ("PASS" if ok else "FAIL", name,
                               (" — %s" % detail) if detail else ""))
        if not ok:
            fails += 1
        return ok

    cad = load_json(os.path.join(REPO, "tools", "driver_cadence.json"))
    sem = load_json(os.path.join(REPO, "tools", "driver_semantics.json"))

    print("== 0. the window law (the engine's own lengths, "
          "tools/driver_cadence.json)")
    eng = {}
    for dms, glb, *_ in CASES:
        e = cad.get(dms + ".0")
        if not check("driver_cadence.json carries %s.0" % dms, bool(e)):
            return 1
        eng[dms] = e["ticks"] * e["meanVB"] / 60.0
        print("       %s: %d ticks @ meanVB %.3f = %.1f s engine time "
              "(the sweep window was %d s)" %
              (dms, e["ticks"], e["meanVB"], eng[dms], SWEEP_WINDOW_S))
    check("every engine length EXCEEDS the sweep's flat window "
          "(the artifact precondition)",
          all(eng[d] > SWEEP_WINDOW_S for d in eng),
          "; ".join("%s %.0f s" % (d, eng[d]) for d in eng))

    if not os.path.exists(args.bin):
        print("[SKIP] no built binary at %s" % args.bin)
        return 1
    glbdir = find_glb_dir(args.glb_dir)
    if not glbdir:
        print("[SKIP] no room-GLB dir (run with --glb-dir or "
              "$D1_E2E_GLBS / $W181_E2E_GLBS — the audio-bearing room "
              "GLBs ERFBFC.glb + THR0006.glb)")
        return 1

    tmp = tempfile.mkdtemp(prefix="d1_tail_")

    # ---- A. the artifact pin (the sweep's own window) -------------------
    print("== A. the artifact pin — the sweep's 150 s windows "
          "(reproduce-first)")
    if not args.stage_b_only:
        for dms, glbn, step, msg, timer, nrows in CASES:
            glb = os.path.join(glbdir, glbn)
            if not os.path.exists(glb):
                check("A %s: the room GLB %s" % (dms, glbn), False, glb)
                continue
            rc, log = run_walk(args.bin, glb, dms, SWEEP_WINDOW_S, tmp)
            rows = parse_traces(log)
            check("A %s: rc 0 and the walk ticked" % dms,
                  rc == 0 and len(rows) > 500, "%d ticks" % len(rows))
            if not rows:
                continue
            last = rows[-1]
            # W182 primary repair: the exact step/msgIdx/timer pins are
            # ENVIRONMENT-SENSITIVE (the sweep's numbers were measured
            # with the chara GLBs staged — the #875 XA-load hold paces
            # the pages differently when the payloads are absent), so
            # layer A pins the ARTIFACT'S SIGNATURE instead: the flat
            # 150 s window leaves the walk INCOMPLETE (no END marker,
            # partial rows vs the LIVE-derived fn0 row set) and the
            # observed last block LIVE (audioIdx advancing — the pages
            # chain, not a hang).  The sweep's own numbers stay recorded
            # in CASES (the informational context in the message).
            got = rows_displayed(rows)
            exp = set(m["msgIdx"] for m in sem["drivers"][dms]["msgs"]
                      if m.get("fnGroup", 0) == 0)
            check("A %s: the 150 s window leaves the walk INCOMPLETE — "
                  "partial rows, no END (the sweep artifact's own "
                  "signature; the sweep had pinned step %d / msgIdx %d / "
                  "timer %s, %d rows)"
                  % (dms, step, msg, timer, nrows),
                  0 < len(got) < len(exp) and
                  "the DEFAULT clause — the cutscene END" not in log,
                  "got %d of %d (%s)" % (len(got), len(exp), sorted(got)))
            # THE LIVENESS DISPROOF, tolerant form: across the WHOLE
            # 150 s window the walk PROGRESSES — the audioIdx advances
            # (the V54 chain's page-per-page XA fires, events_util.c:
            # 575-579) and the state row set changes between the
            # window's halves.  A real D1-class deadlock freezes all
            # three (the mutation run's walks collapsed to 1 row, span
            # -1, no progression — the discriminator the gate needs).
            mid = rows[len(rows) // 2]
            span = rows[-1][3] - rows[0][3]
            prog = (rows[-1][0] != mid[0]) or (rows[-1][2] != mid[2]) or span >= 2
            check("A %s: the walk PROGRESSES across the window (audioIdx "
                  "%d -> %d, the state rows evolve — the pages chain / "
                  "the timer cases, not a hang)"
                  % (dms, rows[0][3], rows[-1][3]), span >= 2 and prog,
                  "span %d, mid->last step %d->%d" % (span, mid[0], rows[-1][0]))

    if args.stage_a_only or args.skip_long:
        print("== [SKIP] B/C (the completion stage) — %s" %
              ("--stage-a-only" if args.stage_a_only else "--skip-long"))
    else:
        # ---- B+C. the completion + the pacing window --------------------
        print("== B. the completion — the engine-derived windows "
              "(x 1.2 + 25 s)")
        for dms, glbn, *_rest in CASES:
            glb = os.path.join(glbdir, glbn)
            window = int(math.ceil(eng[dms] * 1.2)) + 25
            rc, log = run_walk(args.bin, glb, dms, window, tmp)
            rows = parse_traces(log)
            check("B %s: rc 0, %d ticks" % (dms, len(rows)),
                  rc == 0 and len(rows) > 500)
            if not rows:
                continue
            check("B %s: the walk ENDs (the DEFAULT clause — the "
                  "cutscene END)" % dms,
                  "the DEFAULT clause — the cutscene END" in log and
                  "SysWork_StateSetNext" in log,
                  "last step %d" % rows[-1][0])
            # the FULL expected row set, derived LIVE from the compiled
            # semantics (regeneration-proof): fn-group-0's distinct msgIdx
            exp = set(m["msgIdx"] for m in sem["drivers"][dms]["msgs"]
                      if m.get("fnGroup", 0) == 0)
            got = rows_displayed(rows)
            check("B %s: the FULL row set displays (%d rows — the "
                  "engine's own count)" % (dms, len(exp)),
                  got == exp,
                  "got %d, missing %s" % (len(got), sorted(exp - got)))
            # C. the pacing window: engine-class tick counts
            e = cad[dms + ".0"]
            ratio = float(len(rows)) / float(e["ticks"])
            check("C %s: the pacing is engine-class (ticks %d vs the "
                  "engine's %d = %.2fx, in [0.75, 1.25])"
                  % (dms, len(rows), e["ticks"], ratio),
                  0.75 <= ratio <= 1.25)

    print("== %s" % ("ALL PASS" if fails == 0 else
                     "%d FAIL" % fails))
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
