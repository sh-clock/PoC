#!/usr/bin/env python3
"""w197_amuse1_pagehold_test.py — W197-4: AMUSE1's msg-39 page-hold law,
pinned against the engine's own measured timeline.

THE AUDIT OUTCOME THIS GATE PINS (W197, task W197-4 — every law re-derived
from the decomp AND from the W197 session's cutscene-emulator run of the
ORIGINAL machine code (emu MAP6_S04 func_800E3244, /var/tmp/w197emu — the
harness directory did not survive that session; the emu-side numbers below
are the W197 record's preserved values, re-verified THIS session against
the decomp source + the staged truth tables + a fresh E2E walk of the
current main):

  1. THE MSG-39 LAW (the brief's headline). AMUSE1's driver is func_800E3244
     (src/maps/map6_s04/map6_s04_2.c:2427). Case 6 starts msg 39
     (Event_DisplayMapMsgWithAudio(39, ...), map6_s04_2.c:2516) and then
     runs its OWN SysWork_StateStepIncrement(0) (:2517) with NO break —
     the fall-through lands in case 7's Event_CutsceneTimerAdvance
     (:2519-2521). msg 39 ("~J0(7.3)\\t~E ", MAP_MESSAGES[39],
     map6_s04_2.c:1804 — an EMPTY voice page) therefore gates NOTHING:
     the engine calls Gfx_MapMsg_Draw exactly ONCE for it (the INIT tick,
     which returns MapMsgState_Finish and fires audioCmds[0]), then the
     machine moves to step 7 and never re-enters the message. The 7.3-s ~J
     timer is never armed (arming needs the TRUE-case StringDraw parse,
     text_draw.c:802-841 — the timer writes only when the drawn-string
     walk meets the ~J code, and msg 39 is never drawn) and never counts
     down (map_msg.c:159-163 counts only the re-entered TRUE case).
     THE ENGINE'S OWN TRACE: step 6 spans EXACTLY 1 tick (the W197 emu
     run's T 174, SD_Call(4567) on that tick; step 7 then runs 240 ticks at
     the forced 2-vb rate). The prior W195 session's parting hypothesis
     ("msg-39's 7.3-s page held 1 tick" as a port defect, with an
     "audio-table trail" to make the port hold it) was WRONG in both
     halves: the 1-tick hold IS the engine law, and the audio table is
     correct (see 3 below). A "fix" that holds msg 39 for 7.3 s would
     inflate the walk by ~110-219 ticks and break this gate's step-6 pin.

  2. THE PAGE-HOLD LAW (the chained voice pages). The messages the driver
     DOES re-enter per tick (msgs 17@15, 18@17, 19@18, 20@19, 22@23,
     28@24, 34@25, 36@26) follow map_msg.c's per-tick machine: the ~J(n.n)
     timer counts down g_DeltaTimeRaw per tick (map_msg.c:159-163), the
     page advances on expiry (the '\\0' Terminate form chains to the next
     MAP_MESSAGES row, map_msg.c:229-283; the ~E form finishes,
     map_msg.c:174-188), each Finish return fires the next audioCmd
     (events_util.c:575-579), and a voice page holds its lead while the XA
     task walks (map_msg.c:122-139). The page sums: msg 20+21 = 4.7+3.3 s,
     msg 22..27 = 4.8+2.3+3.0+4.3+3.0+3.3 s, msg 28..33 =
     3.9+3.3+3.3+2.4+3.4+2.7 s, msg 34+35 = 3.1+5.2 s, msg 36..38 =
     3.4+3.5+4.5 s. At the W181 cadence rungs (tools/driver_cadence.json
     AMUSE1.0: steps 15-20 at 3.0 vb, 23-26 at 2.0 vb) those sums are tick
     FLOORS the walk must meet or exceed.

  3. THE AUDIO TABLE (the "suspect trail" — verified). The engine consumes
     D_800EBA34[23] (u16[23], include/maps/map6/map6_s04.h:173) one id per
     page-Finish: 23 fires for AMUSE1 (9 message INITs + 14 chain
     advances). The ORIGINAL CODE's own sequence, read off the W197 emu
     session's trace (the SD_Call(XA) lines, ticks 174..3203):
       4567 4652 4614 4652 4576 4586 4575 4629 4631 4585 4622 4611
       4591 4618 4617 4635 4607 4630 4621 4580 4616 4589 4639
     — byte-identical to tools/driver_semantics.json's staged
     arrays.D_800EBA34 (the "jap-gap" derivation is CORRECT; re-verified
     against the staged msgs' audioCmds this session). Note 4652 fires
     TWICE (audioCmds[1] and [3]): the W188 census's "VOI 23/22 +
     1 EXTRA" row is its own DEDUP artifact (voiceline_coverage.py:196-198
     dedups order-kept), NOT a port defect — the engine fires 23.

  4. THE PACING. The W188 census's AMUSE1 row (918 walk ticks vs the
     engine's 3146 = 0.29x, "the corpus's worst pacing outlier") DOES NOT
     REPRODUCE on the gate's own base 147c4ea1 (v33.359) nor on any tree
     since: the walk runs 3028 deterministic ticks = 0.96x, in the
     [0.75, 1.25] band. The 918 form predates the XA-load hold (f687ed04
     "W181-S2", 2026-12-26) and the W187-A chain-law fixes — in that tree
     the four big chained messages (steps 23/24/25/26) collapsed to
     near-zero. MEASURED THIS SESSION on three trees with byte-identical
     per-step counts (the STEP_HOLDS measured-now column): the base
     147c4ea1, 750054ba (v33.364 — main with the #1020 XA-boot-form +
     #1022 AMUSE2B cursor seed + #1023 fade rows + #1024 smoke wiring),
     and the current main — the four merged waves did NOT move AMUSE1's
     per-step pacing (the #1020 first-line correction lands in msg 39's
     ABANDONED fire, which gates nothing). The preserved WIP's 3033
     (+1 on steps 18/19/24/25/26) did not reproduce on ANY tree and is
     superseded by the 3028 measurement. This gate's floors + band are
     the regression discriminator: the 918-tick form FAILS them — the
     nine floors alone sum to 2063 ticks (1+54+46+20+160+621+570+249+
     342), so a 918-tick walk violates them even with EVERY non-message
     step at 0, and it is below BAND_LO (2359) outright.

  5. THE RESIDUAL (documented, not a defect this gate pins): the port's
     per-page XA lead (~15 ticks) is ~6-9 ticks shorter than the engine's
     real window (~21-23 ticks at 2 vb) because the engine's load walk
     folds in the REAL CD latency (CdPause retry + seek ~195 ms + read —
     the W197 emu run's ticks 1383-1404) while the port's twin is the
     documented no-CD collapse (sh1_audio.c's W122/W166 law: "the
     CdlPause succeeds on the first attempt ... CD latency the port does
     not emulate"). 14 chained pages x ~6 ticks ~= the port's 3028 vs the
     emu-at-2-vb 3407; against the cadence's own E_VB=0 key (3146) the
     ratio is 0.96x — in band.

Usage:
    python3 -I tools/tests/w197_amuse1_pagehold_test.py [--bin BIN]
        [--glb-dir DIR] [--skip-e2e]
    (SH1_DECOMP = the decomp checkout, for the layer-0 source checks;
    skipped gracefully when absent or when --skip-e2e's static half is
    wanted alone.)
"""

import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = os.path.join(REPO, "fog_poc")
DECOMP = os.environ.get("SH1_DECOMP", "")

DMS = "input/anim/AMUSE1.DMS"
GLB_NAME = "APU0002.glb"

# the engine's own numbers (the W197 emu session's preserved trace + the
# staged truth tables — re-verified against the decomp + a fresh E2E on
# the current main) — the constants this gate pins
ENGINE_TICKS = 3146            # tools/driver_cadence.json AMUSE1.0 (unchanged on main)
EMU2VB_TOTAL = 3407            # the forced-2-vb emu run (the W197 session — preserved)
PORT_TICKS = 3028              # the port's deterministic walk (this base; see docstring 4)
BAND_LO, BAND_HI = 2359, 3932  # [0.75, 1.25] x 3146

# the original machine's own XA fire order (emu trace, the D_800EBA34 walk)
EMU_XA_SEQ = [4567, 4652, 4614, 4652, 4576, 4586, 4575, 4629, 4631, 4585,
              4622, 4611, 4591, 4618, 4617, 4635, 4607, 4630, 4621, 4580,
              4616, 4589, 4639]

# the per-step page-hold floors: ceil(~J seconds * 60 / vb) at the W181
# cadence rungs (AMUSE1.0: steps 15-20 @3.0 vb, 23-26 @2.0 vb), plus the
# measured current values (the E2E divergence table — measured this
# session, IDENTICAL on 147c4ea1 / 750054ba / the current main)
#   step: (floor, measured-now, ceiling)
STEP_HOLDS = {
    6:  (1,    1,    1),      # msg 39 — the 1-tick abandon law (emu T 174)
    15: (54,   55,   70),     # timer 216->243 @10/s (msg 17's INIT inside)
    17: (46,   62,   90),     # msg 18  ~J0(2.3)
    18: (20,   35,   60),     # msg 19  ~J0(1.0)
    19: (160,  190,  240),    # msg 20+21  4.7+3.3 s
    23: (621,  709,  850),    # msg 22..27  20.7 s
    24: (570,  660,  800),    # msg 28..33  19.0 s
    25: (249,  279,  360),    # msg 34+35   8.3 s
    26: (342,  387,  520),    # msg 36..38  11.4 s
}

# the audioIdx fire multiset: the step each of the 23 fires lands on (the
# INITs at their driver steps, the chain advances inside the msg steps;
# the trace's step field prints the POST-increment state, so msg 39's
# own-tick fire attributes to the step-7 row that follows it)
FIRE_STEPS = sorted([7, 15, 17, 18, 19, 19] +
                    [23] * 6 + [24] * 6 + [25] * 2 + [26] * 3)

TRACE_RE = re.compile(
    r"\[steptrace\] step=(-?\d+) fn=(\d+) timer=([0-9.-]+) "
    r"msgIdx=(-?\d+) audioIdx=(-?\d+)")
# the dialogue-XA fire prints, BOTH forms (sh1_audio.c:5733 the no-payload
# data-only line, :5814 the payload-staged line) — the same 23 fires in
# either corpus state
XA_FIRE_RE = re.compile(r"dialogue XA (?:fires: )?sfxId (\d+)")


def load_json(p):
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def check(name, ok, detail=""):
    print("  %-4s %s%s" % ("PASS" if ok else "FAIL", name,
                           (" — %s" % detail) if detail else ""))
    return 0 if ok else 1


def decomp_src():
    p = os.path.join(DECOMP, "src", "maps", "map6_s04", "map6_s04_2.c")
    if not os.path.isfile(p):
        return ""
    return open(p, "r", encoding="utf-8", errors="replace").read()


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=BIN)
    ap.add_argument("--glb-dir", default="")
    ap.add_argument("--skip-e2e", action="store_true",
                    help="skip the binary walk (the static layer only)")
    args = ap.parse_args()

    fails = 0
    print("== 0. the engine law (the decomp + the staged truth tables)")

    sem = load_json(os.path.join(REPO, "tools", "driver_semantics.json"))
    cad = load_json(os.path.join(REPO, "tools", "driver_cadence.json"))
    drv = sem["drivers"].get("AMUSE1")
    fails += check("driver_semantics.json carries the AMUSE1 driver", bool(drv))
    if not drv:
        print("w197_amuse1_pagehold_test: %s" %
              ("ALL PASS" if fails == 0 else "FAILURES: %d" % fails))
        return 1 if fails else 0

    # 0.1 the cadence key (the engine's own tick count)
    e = cad.get("AMUSE1.0")
    fails += check("driver_cadence.json AMUSE1.0 = %d ticks (the engine key)"
                   % ENGINE_TICKS, bool(e) and e.get("ticks") == ENGINE_TICKS,
                   str(e.get("ticks") if e else "absent"))

    # 0.2 the msgs rows: the page shapes (the decomp's own MAP_MESSAGES)
    want_pages = {
        39: ["~J0(7.3)\t~E "],
        17: ["~J0(10)\tCybil! ~E "],
        18: ["~J0(2.3)\tWake_up!_Snap_out_of_it! ~E "],
        19: ["~J0(1.0)\tCybil! ~E "],
        20: ["~J0(4.7)\t...Harry? ~N\n\t\t\t...What...happened? ",
             "~J0(3.3)\tDon't_talk. ~N\n\t\t\tI'll_take_care_of_you. ~E "],
        22: ["~J1(4.8)\tHarry... ~N\n\t\t\tWhy_did_they_take_your_daughter? ",
             "~J1(2.3)\tWhy_her? ",
             "~J1(3.0)\tI'm_not_sure,_myself. ",
             "~J1(4.3)\tBut_you_know,_Cheryl_isn't ~N\n\t\t\tmy_biological_daughter. ",
             "~J1(3.0)\tI_actually_haven't_told_her_yet. ",
             "~J1(3.3)\tShe_probably_already_knows ~N\n\t\t\tanyway,_though. ~E "],
        28: ["~J1(3.9)\tWe_found_her_abandoned ~N\n\t\t\ton_the_side_of_the_highway. ",
             "~J1(3.3)\tNobody_knew ~N\n\t\t\twhere_she_came_from. ",
             "~J1(3.3)\tWe_didn't_have_any_kids ~N\n\t\t\tof_our_own. ",
             "~J1(2.4)\tMy_wife_was_sick, ",
             "~J1(3.4)\tand_it_didn't_look_like ~N\n\t\t\tshe_was_getting_any_better. ",
             "~J1(2.7)\tSo_we_took_Cheryl_in. ~E "],
        34: ["~J1(3.1)\tSo_in_that_case... ",
             "~J1(5.2)\tThere_might_be_some_connection ~N\n\t\t\tbetween_Cheryl_and_this_town. ~E "],
        36: ["~J1(3.4)\tSo_what_do_you_do_now? ",
             "~J1(3.5)\tCheryl_is_my_daughter. ~N\n\t\t\tI_will_save_her. ",
             "~J1(4.5)\tNo_matter_what. ~E "],
    }
    got_msgs = {m["msgIdx"]: m for m in drv.get("msgs", [])}
    bad = []
    for idx, pages in want_pages.items():
        m = got_msgs.get(idx)
        if not m:
            bad.append("msg %d absent" % idx)
        elif m.get("pages") != pages:
            bad.append("msg %d pages %r" % (idx, m.get("pages")))
    fails += check("the 9 msg rows' pages == the decomp's MAP_MESSAGES "
                   "strings (map6_s04_2.c:1780-1804)", not bad,
                   "; ".join(bad[:3]))

    # 0.3 the audio table: the emu-verified 23-id sequence + terminator
    m39 = got_msgs.get(39, {})
    cmds = m39.get("audioCmds") or []
    want_cmds = EMU_XA_SEQ + [0]
    fails += check("D_800EBA34 == the original code's own 23-fire sequence "
                   "+ the 0 terminator (the W197 emu session's trace, "
                   "re-verified against the staged tables)",
                   cmds == want_cmds,
                   "got %d ids%s" % (len(cmds),
                   "" if cmds == want_cmds else
                   " (first diff at %d)" % next(
                       (i for i, (a, b) in enumerate(zip(cmds, want_cmds))
                        if a != b), -1)))

    # 0.4 the msg-39 step + the trailing increment (the abandon law)
    src = decomp_src() if DECOMP else ""
    if src:
        i = src.index("Event_DisplayMapMsgWithAudio(39")
        blk = src[i:i + 400]
        ok = ("SysWork_StateStepIncrement(0);" in blk and
              "case 7:" in blk and
              "break;" not in blk.split("case 7:")[0])
        fails += check("case 6 starts msg 39 then increments with NO break "
                       "before case 7 (map6_s04_2.c:2516-2520 — the 1-tick "
                       "abandon law: the message gates nothing)", ok)
        i17 = src.index("Event_DisplayMapMsgWithAudio(17")
        blk17 = src[i17 - 300:i17]
        ok17 = ("g_Cutscene_Timer >= Q12(219.0f)" in blk17 and
                "case 15:" in blk17)
        fails += check("msg 17's case-15 guard timer >= Q12(219.0f) "
                       "(map6_s04_2.c:2581)", ok17)
    else:
        print("  [SKIP] no SH1_DECOMP — the case-block source checks "
              "(0.4) skipped")

    if args.skip_e2e or not os.path.isfile(args.bin):
        print("  [SKIP] the E2E walk (%s)" %
              ("--skip-e2e" if args.skip_e2e else "no binary — build first"))
        print("w197_amuse1_pagehold_test: %s" %
              ("ALL PASS" if fails == 0 else "FAILURES: %d" % fails))
        return 1 if fails else 0

    glbdir = args.glb_dir or os.environ.get("D1_E2E_GLBS", "") or \
        os.path.join(REPO, "glbs_all")
    glb = os.path.join(glbdir, GLB_NAME)
    if not os.path.isfile(glb):
        print("  [SKIP] no room GLB at %s (the E2E layers skipped)" % glb)
        print("w197_amuse1_pagehold_test: %s" %
              ("ALL PASS" if fails == 0 else "FAILURES: %d" % fails))
        return 1 if fails else 0

    print("== 1. the E2E walk (the port's own AMUSE1 replay)")
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "amuse1.wav")
        env = dict(os.environ)
        env["FOGPOC_STEPTRACE"] = "1"
        env["FOGPOC_VERBOSE"] = "1"
        cmd = [args.bin, "--glb", glb, "--cutscene", DMS,
               "--audio-dump", wav, "--audio-seconds", "200"]
        try:
            r = subprocess.run(cmd, cwd=REPO, env=env, capture_output=True,
                               text=True, errors="replace", timeout=600)
        except subprocess.TimeoutExpired:
            r = None
        log = ((r.stdout or "") + (r.stderr or "")) if r else ""
        fails += check("the walk runs (rc != crash)", r is not None and
                       r.returncode == 0,
                       "rc=%s" % (r.returncode if r else "TIMEOUT"))

        rows = []
        for mm in TRACE_RE.finditer(log):
            rows.append((int(mm.group(1)), float(mm.group(3)),
                         int(mm.group(4)), int(mm.group(5))))
        xa_ids = [int(x) for x in XA_FIRE_RE.findall(log)]

        # 1.1 the END
        fails += check("the walk reaches the DEFAULT-clause END (step 29)",
                       "the DEFAULT clause — the cutscene END" in log,
                       "last step %s" % (rows[-1][0] if rows else "-"))

        # 1.2 the pacing band + the tight pin
        n = len(rows)
        fails += check("the walk total %d ticks is in the census band "
                       "[%d, %d] x%d engine ticks (the 918-tick W188 form "
                       "FAILS this)" % (n, BAND_LO, BAND_HI, ENGINE_TICKS),
                       BAND_LO <= n <= BAND_HI, "got %d" % n)
        fails += check("the walk total matches the verified law "
                       "(%d ticks on the current main, +-75)" % PORT_TICKS,
                       abs(n - PORT_TICKS) <= 75, "got %d" % n)

        # 1.3 the per-step holds (the floors = the ~J sums, the ceilings =
        # the too-slow discriminators)
        per = {}
        for (st, tm, mi, ai) in rows:
            per[st] = per.get(st, 0) + 1
        bad = []
        for st, (lo, now, hi) in sorted(STEP_HOLDS.items()):
            got = per.get(st, 0)
            if not (lo <= got <= hi):
                bad.append("step %d: %d not in [%d, %d]" % (st, got, lo, hi))
        fails += check("the per-step page holds within [floor, ceiling] "
                       "(msg 39 == 1 tick; the chained msgs >= their ~J "
                       "sums)", not bad, "; ".join(bad[:4]))
        fails += check("msg 39's step 6 holds EXACTLY 1 tick (the engine's "
                       "own T 174 — the abandon law; a 7.3-s hold here is "
                       "the WRONG fix)", per.get(6, 0) == 1,
                       "got %d" % per.get(6, 0))

        # 1.4 the audioIdx fire multiset (23 fires at the engine's own
        # steps; the engine's own count — the census's 22 was a dedup)
        fires = []
        prev = None
        for (st, tm, mi, ai) in rows:
            if prev is not None and ai != prev:
                fires.append(st)
            prev = ai
        fails += check("exactly 23 audioCmd fires, at the engine's own "
                       "steps (9 INITs + 14 chain advances; the census's "
                       "'expected 22' was its dedup artifact — 4652 fires "
                       "twice)", sorted(fires) == FIRE_STEPS,
                       "got %d: %s" % (len(fires), sorted(fires)))

        # 1.5 the fired XA ids in order (the original machine's own
        # sequence, end-to-end through the port's twin) — read off the
        # steptrace's audioIdx progression (the W197-AMUSE2 gate's form:
        # each cursor advance = one SD_Call(audioCmds[cursor]), the
        # staged array being pinned == the emu sequence at 0.3), then
        # cross-checked against the audio path's own fire prints (BOTH
        # forms — payload-staged or data-only, whichever the corpus
        # stages)
        idx_seq = [ai for (st, tm, mi, ai) in rows]
        fired = []
        for k in range(1, len(idx_seq)):
            if idx_seq[k] > idx_seq[k - 1]:
                fired += cmds[idx_seq[k - 1]:idx_seq[k]]
        fails += check("the audioCmd cursor walks the table in order "
                       "(every fire advances it, the ids come off "
                       "D_800EBA34: the engine's own 23-id sequence "
                       "byte-for-byte)", fired == EMU_XA_SEQ,
                       "got %d ids%s" % (len(fired),
                       "" if fired == EMU_XA_SEQ else
                       " (first diff at %d)" % next(
                           (i for i, (a, b) in
                            enumerate(zip(fired, EMU_XA_SEQ)) if a != b),
                           -1)))
        fails += check("the audio path's own fire prints match the same "
                       "23-id sequence (sh1_audio.c:5733/:5814 — payload "
                       "or data-only, the corpus's choice)",
                       xa_ids == EMU_XA_SEQ,
                       "got %d ids%s" % (len(xa_ids),
                       "" if xa_ids == EMU_XA_SEQ else
                       " (first diff at %d)" % next(
                           (i for i, (a, b) in
                            enumerate(zip(xa_ids, EMU_XA_SEQ)) if a != b),
                           -1)))

        # 1.6 the END's default-clause SFX stops (the census's stale
        # "SFX 1 miss" row, pinned green)
        fails += check("the END fires the default clause's "
                       "Sd_SfxStop(1625) + Sd_SfxStop(1624) "
                       "(map6_s04_2.c:2679-2680)",
                       "the DEFAULT clause: Sd_SfxStop(1625)" in log and
                       "the DEFAULT clause: Sd_SfxStop(1624)" in log)

    print("=" * 72)
    print("w197_amuse1_pagehold_test: %s" %
          ("ALL PASS" if fails == 0 else "FAILURES: %d" % fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
