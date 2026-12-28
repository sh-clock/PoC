#!/usr/bin/env python3
"""w195_trailing_rows_test.py — W195+W197: THE TRAILING-FADE / END-RESTORE
GATE (the RC-2 + RC-7 census block — the 33 FADE_MISSING / 9 CLEAR_MISSING
rows), finished green on w197-fade (the W195 WIP's 8 known failures fixed;
every law re-derived against the decomp @ae9ba34f3).

THE CENSUS CLAIM (docs/cutscene_audit/W188/sweep_defects.md RC-2/RC-7), and
the line-by-line re-derivation actually found — THREE classes:

  (1) THE REAL DEFECT (FIXED, sem_default_fade_rows in src/sh1_dms.c): the
      walk's END fired ONE generic Event_ScreenFadeCmd (the border retract,
      the ending master's own map7_s03_3.c:5511 form) for EVERY driver,
      while 13 walked driver-fns carry a type-0 (Black) fade-in NEXT TO the
      type-2 retract in their own default clause — CAFE map0_s01_events.c:
      457-458 (2 then 0), SQSU map4_s01_2.c:1261-1262 (2 then 0), AQRM fn0
      :770-771 (0 then 2) + fn1 :1067/:1070 (2 then 0), CHRC map2_s01_2.c:
      462-464 (0 then 2), DRIVR map7_s01_2.c:1744-1745 (0 then 2; the
      MAP7_S02 twin map7_s02_2.c:2830-2831 identical), HP1F03
      map3_s00_2.c:441-442 (0 then 2), HSPTL2 map3_s06_2.c:375-376 (2 then
      0), HSPTL5 map4_s04_2.c:639-640 (2 then 0), HSPTL6 map7_s00_2.c:
      307-308 (2 then 0), LOCKER map1_s01.c:984-985 (2 then 0), NURSE2
      map7_s01_2.c:538+:548 (2 then the Q12(1.0f) black fade-in; the
      MAP7_S02 twin :673/:683 identical), SIP map6_s01_2.c:563-564 (0 then
      2) — the engine's Screen_FadeStart(0, true, false) un-black
      (events_util.c:249-253 -> fade.h:66-69). THE FIX: fire the ARMED
      driver's own step==-1 fade rows of the ACTIVE fn group, in verbatim
      row order, at sem_end + the chain-segment and fn-group boundaries; a
      driver with no such row keeps the single generic retract.

  (2) THE SKIP-TARGET CLASS (NO DEFECT — the census false positives): the
      "trailing fade rows one step past the walk's terminal" are the
      EventState_Skip cases — the pre-switch player-skip gates re-point the
      step there (NURSE1 map7_s01_2.c:223-227 steps 4..20 -> 22; CAFE
      map0_s01_events.c:144+ 5..47 -> 52; GARAGE1 map5_s03_2.c:320-323
      14..29 -> 32; HALLWAY map7_s02_2.c:2098-2101 3..11 -> 11; POOL1
      map5_s02_2.c:502-505 3..41 -> 43; SQSU map4_s01_2.c:1146-1153
      2..13 -> 14; HIDDEN1 2..8 -> 9). The engine NEVER runs them without
      a player skip; the headless walk (no pad) correctly never enters
      them. The walk's terminal is the engine's OWN END — the stepReset
      case (NURSE1 case 21 :357, CAFE case 51 :441, GARAGE1 case 31 :543,
      HALLWAY case 10's timer_C6 cap :2201-2204, POOL1 case 42 :761, SQSU
      case 13 :1247) or the NO_VALUE jump (HIDDEN1 case 8).

  (3) THE CENSUS INSTRUMENT ARTIFACTS (NO DEFECT): (a) the ModelAnim_
      StatusIncrement/Decrement clear rows fire with a DIFFERENT print
      form than the census's Chara_ModelCharaIdClear regex (AMUSE1 case
      12's statusInc, POOL1 case 12's statusDec — map5_s02_2.c:607); (b)
      the post-wait fade fires print "fade fire (post-wait) cmd=" which
      the census's FADE_RE regex misses (UFO5 fn1's Auto fades at steps
      11/15/21); (c) AQSH1's 0/1 clear is the never-ending select-gate
      walk (RC-1's family, not RC-7).

THE W197 RESOLUTION OF THE W195 WIP'S 8 KNOWN FAILURES (this gate, green):
  A1  The WIP check compared the JSON's step==-1 fade rows against ALL the
      compiled table's fade rows (no step filter) — it flagged AMUSE1/
      AMUSE2/AMUSE2B (alphabetically first) whose REAL-STEP rows it then
      printed as the mismatch. The decomp truth (re-read this session):
      those three drivers' default clauses carry NO Event_ScreenFadeCmd at
      all (AMUSE1 func_800E3244 map6_s04_2.c:2655-2686; the AMUSE2/AMUSE2B
      one-fn default func_800E3EF4 map6_s04_2.c:3147-3175 — its
      Screen_FadeTimestepReset :3149 is the held-black fade-OUT epilogue,
      NOT a fade row) — the JSON and the compiled table are BOTH right to
      carry no -1 rows; the GENERATOR needed no fix. The check now filters
      the tab rows to step == -1 (the JSON-vs-tab -1 row sets must agree,
      content-deduped both sides).
  A3  The WIP check tested the falls family's rows against the EMBED
      route's bound — but falls is a COMPILED-ONLY family: the GLB embed
      never carries it (the port's own W187-BGM law, sh1_dms.c's bound
      comment: "the falls markers that bound the compiled loader
      (semMaxStep[2] = 2) are NOT part of the GLB embed"), so an embed
      falls row can never be dead under the embed loader. The check now
      excludes falls from the EMBED-route row set (the compiled route
      still checks it, incl. UFO5's fn2 falls@2).
  B1  CAFE/HP1F03/HSPTL6/LAST5: the WIP SECS table starved those four
      walks before their END (measured minimums on this tree: CAFE 186s/
      HP1F03 118s/HSPTL6 110s/LAST5 219s vs the WIP's 150/110/100/200)
      — "got []" was the unfinished walk, not a data gap. SECS is now the
      measured table (minimum + ~35% margin).
  B2  CAFE ("END print: NONE") — the same starvation. Fixed with SECS.
  B3  The WIP count `re.findall(r"[cuttrace] step \d+: fade fire")` also
      matched the "(post-wait)" forms and fn0's own entry fires (11 vs
      the expected 6). The check now slices the log at the fn-group
      boundary prints and counts each window's own forms.

CHECKS:
  A1 DATA     — every driver's step==-1 fade rows of tools/
                driver_semantics.json are present in the compiled
                src/sh1_dms_dr_tab.h fades table and vice versa (the
                generator dropped nothing, added nothing; the twins
                content-deduped).
  A2 LAW      — the six named cutscenes' trailing fade rows sit PAST
                their walk-terminal stepReset steps AND at their skip-
                gate targets (the pinned table below, decomp-cited).
  A3 BOUND    — the corpus-wide bound sweep: no step-carrying row of a
                COMPILED-carried family exceeds the compiled bound (incl.
                falls); no step-carrying row of an EMBED-carried family
                exceeds the embed bound (without falls — the embed never
                carries it; #961's audio four included).
  B1 E2E      — the binary walks (compiled route): every pair driver
                fires its own default-clause fade rows at the END, in the
                verbatim order; the single-row drivers fire their one
                row; the no-row drivers (NURSE1/AMUSE1/AMUSE2/AMUSE2B/
                PARK/LAST12) fire the ONE generic retract.
  B2 E2E      — the six named cutscenes: the walk's terminal step ==
                the pinned stepReset step; the trailing (skip-target)
                fade/clear steps NEVER appear in the steptrace; the
                real-step clears DO fire (POOL1 12 statusDec + 35,
                HIDDEN1 5 x4, GARAGE1 27, HALLWAY's two -1 END clears,
                AMUSE1's 3 step clears + 2 END clears).
  B3 E2E      — UFO5: fn0's own retract fires at the fn0->fn1 group
                boundary (BEFORE the sequential hand-off print); fn1's
                window holds all nine fades (6 entry forms + the three
                post-wait Auto forms the census regex missed); fn0's own
                window holds its two entry fires; the final END fires the
                generic retract.

Usage: python3 -I tools/tests/w195_trailing_rows_test.py [--bin BIN]
Exit 0 PASS / 1 FAIL.  Needs the built fog_poc + input/anim/<NAME>.DMS.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = os.environ.get("W195_BIN", os.path.join(REPO, "fog_poc"))
SEM = os.path.join(REPO, "tools", "driver_semantics.json")
DR_TAB = os.path.join(REPO, "src", "sh1_dms_dr_tab.h")
ANIM = os.path.join(REPO, "input", "anim")
ROOM_GLB = os.path.join(REPO, "THRF9FD.glb")   # any boot room — the
# compiled-tables fallback arms the walk (THRF9FD owns no other DMS).

fails = []


def check(name, ok, detail=""):
    print("%-4s %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — " + detail) if detail else ""))
    if not ok:
        fails.append(name)


# ------------------------------------------------------------- pinned laws
# the default-clause fade rows, VERBATIM (fadeOut, fadeType, timestepF),
# per driver's WALKED (last, fn group 0 unless noted) fn — every line
# re-read in the decomp this session (the pair order differs per driver!).
END_FADE_ROWS = {
    # (fadeOut, fadeType, timestepF) tuples, in source order
    "CAFE":    [(False, 2, 0.0), (False, 0, 0.0)],   # :457-458 (2 then 0)
    "SQSU":    [(False, 2, 0.0), (False, 0, 0.0)],   # map4_s01_2.c:1261-1262
    "AQRM":    [(False, 0, 0.0), (False, 2, 0.0)],   # map4_s01_2.c:770-771 (fn0)
    "CHRC":    [(False, 0, 0.0), (False, 2, 0.0)],   # map2_s01_2.c:462-464
    "DRIVR":   [(False, 0, 0.0), (False, 2, 0.0)],   # map7_s01_2.c:1744-1745
    "HP1F03":  [(False, 0, 0.0), (False, 2, 0.0)],   # map3_s00_2.c:441-442
    "HSPTL2":  [(False, 2, 0.0), (False, 0, 0.0)],   # map3_s06_2.c:375-376
    "HSPTL5":  [(False, 2, 0.0), (False, 0, 0.0)],   # map4_s04_2.c:639-640
    "HSPTL6":  [(False, 2, 0.0), (False, 0, 0.0)],   # map7_s00_2.c:307-308
    "LOCKER":  [(False, 2, 0.0), (False, 0, 0.0)],   # map1_s01.c:984-985
    "NURSE2":  [(False, 2, 0.0), (False, 0, 1.0)],   # map7_s01_2.c:538+:548
    "SIP":     [(False, 0, 0.0), (False, 2, 0.0)],   # map6_s01_2.c:563-564
    "GARAGE1": [(False, 2, 0.0)],                    # map5_s03_2.c:575
    "HALLWAY": [(False, 2, 0.0)],                    # map7_s02_2.c:2218
    "HIDDEN1": [(False, 2, 0.0)],                    # map7_s02_2.c:2053
    "POOL1":   [(False, 2, 0.0)],                    # map5_s02_2.c:820
    "ENDC":    [(False, 2, 0.0)],                    # map7_s03_3.c:7981
    "KITCHEN1": [(False, 2, 0.0)],                   # map7_s02_2.c:1569
    "RSU":     [(False, 2, 0.0)],                    # map6_s00.c:291
    "LAST5":   [(False, 2, 0.0)],                    # fn1 map7_s03_3.c:7192
}
# drivers whose default clause carries NO Event_ScreenFadeCmd — the port's
# W134 presentation law fires the ONE generic retract for them (W197:
# AMUSE1 func_800E3244 map6_s04_2.c:2655-2686 and the AMUSE2/AMUSE2B
# one-fn default func_800E3EF4 map6_s04_2.c:3147-3175 re-read — no fade
# row in either; the AMUSE2/2B end holds the screen BLACK by the engine's
# own Screen_FadeTimestepReset + FadeOutComplete chain, fade.c:64-79).
END_FADE_GENERIC = ["AMUSE1", "AMUSE2", "AMUSE2B", "LAST12", "NURSE1",
                    "PARK"]

# the six named cutscenes' walk terminals + trailing (skip-target) rows:
#   terminal step (the engine's own END — stepReset/NO_VALUE), the skip
#   gate (lo, hi, target) with its decomp cite, the trailing fade steps,
#   the trailing charaClear steps (the skip-path ones).
NAMED = {
    "NURSE1": {
        "terminal": 21, "gate": (4, 20, 22),
        "cite": "map7_s01_2.c:223-227 (skip 4..20 -> 22); case 21 "
                "SysWork_StateStepReset :357",
        "fade_skip": [22], "clear_skip": [],
    },
    "CAFE": {
        "terminal": 51, "gate": (5, 47, 52),
        "cite": "map0_s01_events.c:144+ (EventState_Skip = 52; skip "
                "5..47 -> 52); case 51 reset :441",
        "fade_skip": [52], "clear_skip": [],
    },
    "GARAGE1": {
        "terminal": 31, "gate": (14, 29, 32),
        "cite": "map5_s03_2.c:320-323 (skip 14..29 -> 32); case 31 "
                "reset :543",
        "fade_skip": [32, 33], "clear_skip": [33],
    },
    "HALLWAY": {
        "terminal": 10, "gate": (3, 11, 11),
        "cite": "map7_s02_2.c:2098-2101 (skip 3..11 -> 11); case 10's "
                "timer_C6 cap resets :2201-2204",
        "fade_skip": [11, 12], "clear_skip": [],
    },
    "POOL1": {
        "terminal": 42, "gate": (3, 41, 43),
        "cite": "map5_s02_2.c:502-505 (skip 3..41 -> 43); case 42 "
                "reset :761",
        "fade_skip": [43, 46], "clear_skip": [44],
    },
    "SQSU": {
        "terminal": 13, "gate": (2, 13, 14),
        "cite": "map4_s01_2.c:1146-1153 (EventState_Skip = 14; skip "
                "2..13 -> 14); case 13 reset :1247",
        "fade_skip": [14], "clear_skip": [],
    },
}
# the real-step clears that MUST fire (the census's regex misses the
# ModelAnim_Status* forms — POOL1 case 12's statusDec map5_s02_2.c:607,
# AMUSE1 case 12's statusInc map6_s04_2.c:2545+):
REAL_CLEARS = {
    "POOL1":   ["step 12: ModelAnim_StatusDecrement(&NPC_CHARA(1)",
                "step 35: Chara_ModelCharaIdClear(&NPC_CHARA(0))"],
    "HIDDEN1": ["step 5: Chara_ModelCharaIdClear(&NPC_CHARA(%d)" % n
                for n in (0, 1, 2, 3)],
    "GARAGE1": ["step 27: Chara_ModelCharaIdClear(&NPC_CHARA(0))"],
    "AMUSE1":  ["step 12: ModelAnim_StatusIncrement(&NPC_CHARA(1)",
                "step 14: Chara_ModelCharaIdClear(&NPC_CHARA(1))",
                "step 21: Chara_ModelCharaIdClear(&NPC_CHARA(0))"],
    "HALLWAY": ["the END: Chara_ModelCharaIdClear(&NPC_CHARA(0))",
                "the END: Chara_ModelCharaIdClear(&NPC_CHARA(1))"],
}

END_FADE_RE = re.compile(
    r"the END: Event_ScreenFadeCmd\((\w+), (true|false), (\d+), "
    r"Q12\(([0-9.]+)\), false\)")

# the walk's minimum --audio-seconds on this tree (bisected, W197) + the
# ~35% margin — the WIP's table starved CAFE/HP1F03/HSPTL6/LAST5 before
# their END (B1/B2's "got []" root cause). --audio-seconds caps at 600.
SECS = {"SIP": 330, "HSPTL5": 170, "CAFE": 260, "CHRC": 120,
        "HP1F03": 160, "HSPTL2": 120, "HSPTL6": 150, "UFO5": 100,
        "HALLWAY": 110, "HIDDEN1": 110, "AMUSE1": 150, "AMUSE2": 200,
        "AMUSE2B": 260, "ENDC": 100, "LAST5": 300, "LAST12": 180,
        "SQSU": 100, "AQRM": 100, "DRIVR": 100, "LOCKER": 100,
        "NURSE2": 100, "GARAGE1": 100, "POOL1": 110, "KITCHEN1": 100,
        "RSU": 100, "NURSE1": 100, "PARK": 100}


def walk(name, seconds):
    """one headless walk via the audio-dump route (compiled tables)."""
    env = dict(os.environ)
    env["FOGPOC_VERBOSE"] = "1"
    env["FOGPOC_STEPTRACE"] = "1"
    env["FOGPOC_CUTTRACE"] = "1"
    with tempfile.TemporaryDirectory(prefix="w195_") as tmp:
        wav = os.path.join(tmp, "%s.wav" % name)
        p = subprocess.run(
            [BIN, "--glb", ROOM_GLB, "--cutscene",
             os.path.join(ANIM, "%s.DMS" % name), "--audio-dump", wav,
             "--audio-seconds", str(seconds)],
            capture_output=True, text=True, errors="replace",
            timeout=900, cwd=REPO, env=env)
        return (p.stdout or "") + (p.stderr or "")


# ---------------------------------------------------------------- layer A
def layer_a():
    sem = json.load(open(SEM))["drivers"]

    # A1 — the -1 fade rows agree between the JSON and the compiled
    # tables (per driver, content-deduped; W197: the TAB side is filtered
    # to step == -1 — the WIP compared the JSON's -1 rows against ALL the
    # tab's fade rows and flagged the AMUSE drivers' real-step rows)
    src = open(DR_TAB).read()
    m = re.search(r"k_semCDrivers\[\] = \{(.*?)\n\};", src, re.S)
    entries = {}
    for row in re.finditer(r'\{ "(\w+)", (.*?) \},', m.group(1), re.S):
        entries[row.group(1)] = [f.strip() for f in row.group(2).split(",")]
    FAMS = ["disp", "msgs", "states", "spawns", "spawns2", "waits", "sfx",
            "timers", "animTimers", "fades", "stepInc", "stepReset",
            "cross", "songChange", "rumble", "jumps", "agates", "dmsReads",
            "clears", "animFlags", "sfxPoses", "awaits", "timerC6s",
            "timerSets", "dmsLoads", "machines", "dmsIndex", "skipGates",
            "cams", "boneCams", "camShifts", "heroRotYs", "lightInts",
            "lensFlares", "envPairs", "charaTransparents",
            "charaMaterialSets", "fireStarts", "fireKills",
            "bloodSplashes", "bloodPools", "bloodClears", "falls",
            "vibPlays", "flagWrites", "eventArms"]

    def fam_rows(name, fam):
        fields = entries[name]
        i = FAMS.index(fam)
        base, cnt = fields[i * 2], int(fields[i * 2 + 1])
        if cnt == 0:
            return []
        arr = {"charaTransparents": "k_semCTransparents",
               "charaMaterialSets": "k_semCMaterialSets"}.get(
                   fam, "k_semC" + fam[0].upper() + fam[1:])
        mm = re.search(r"static const \w+ %s\[\] = \{(.*?)\n\};" % arr,
                       src, re.S)
        rows = re.findall(r"\{([^{}]*)\}", mm.group(1))
        return rows[int(base.split("+")[1].strip()):][:cnt]

    bad = []
    for name, d in sorted(sem.items()):
        if name == "OPEN":
            continue        # the hand-written driver — no compiled entry
        want = set()
        for f in d.get("fades") or []:
            if f.get("step") == -1:
                want.add((f.get("fnGroup", 0), f.get("fadeOut", False),
                          f.get("fadeType", 0),
                          round(float(f.get("fadeTimestepF", 0.0)), 4)))
        got = set()
        for r in fam_rows(name, "fades"):
            v = [x.strip() for x in r.split(",")]
            if int(v[0]) != -1:     # W197: ONLY the -1 rows ride this check
                continue
            got.add((int(v[1]), bool(int(v[2])), int(v[4]),
                     round(float(v[5]), 4)))
        if want != got:
            bad.append("%s: json %s vs tab %s" %
                       (name, sorted(want), sorted(got)))
    check("A1 the -1 fade rows agree JSON<->compiled (the generator "
          "dropped nothing, added nothing; the twins content-deduped)",
          not bad, "; ".join(bad[:3]))

    # A2 — the six named cutscenes' trailing rows sit past the walk
    # terminal AND at the skip-gate target (the pinned decomp law)
    bad = []
    for name, law in NAMED.items():
        d = sem[name]
        lo, hi, tgt = law["gate"]
        gates = [(g.get("stepLo"), g.get("stepHi"), g.get("target"))
                 for g in d.get("skipGates") or []]
        if (lo, hi, tgt) not in gates:
            bad.append("%s: skip gate (%d..%d->%d) not in %s" %
                       (name, lo, hi, tgt, gates))
        resets = sorted(r.get("step") for r in d.get("stepReset") or [])
        if resets and law["terminal"] not in resets:
            bad.append("%s: terminal %d not a stepReset row %s" %
                       (name, law["terminal"], resets))
        for st in law["fade_skip"]:
            row = [f for f in d.get("fades") or []
                   if f.get("step") == st]
            if not row:
                bad.append("%s: fade row @%d missing from the semantics"
                           % (name, st))
    check("A2 the trailing fade rows are the skip-gate targets past "
          "the engine's own stepReset END (the 6 named, pinned)",
          not bad, "; ".join(bad[:3]))

    # A3 — the corpus-wide bound sweep: no row of any family exceeds the
    # loader bound. W197: the falls family is COMPILED-ONLY (the GLB
    # embed never carries it — sh1_dms.c's own W187-BGM bound comment),
    # so its rows are checked against the COMPILED bound only; the embed
    # route checks the embed-carried families (without falls; #961's
    # audio four included). The terminal check is step > mx, so a row AT
    # the bound still fires — only rows PAST it are unreachable.
    BOUND_COMPILED = ["msgs", "charaStates", "spawns", "waits", "sfxCalls",
                      "timerSteps", "fades", "stepInc", "falls",
                      "lightIntensities", "fireStarts", "fireKills",
                      "stepReset"]
    BOUND_EMBED = [f for f in BOUND_COMPILED if f != "falls"]
    EMBED_961 = ["crossfades", "newSongs", "songChanges", "vibPlays"]
    STEP_FAMS = (BOUND_COMPILED + EMBED_961 + [
        "charaClears", "dmsReads", "animFlags", "sfxPoses", "timerC6s",
        "worldEnvPairs", "lensFlares", "bloodSplashes", "bloodPools",
        "bloodClears", "machineSets", "dmsIndexWrites", "dmsLoads",
        "spawns2", "charaTransparents", "charaMaterialSets", "camSets",
        "camShifts", "boneCams", "heroRotYs", "flagWrites", "rumbles",
        "awaitAnims", "audioGates", "timerSets"])
    bad = []
    for name, d in sorted(sem.items()):
        for label, fams in (("compiled", BOUND_COMPILED),
                            ("embed", BOUND_EMBED + EMBED_961)):
            mx = {}
            for fam in fams:
                for r in d.get(fam) or []:
                    fg = r.get("fnGroup", 0)
                    st = (r.get("lo") if fam == "rumbles"
                          else r.get("step"))
                    if st is None:
                        continue
                    mx[fg] = max(mx.get(fg, -1), st)
            for r in d.get("stepSet") or []:
                fg = r.get("fnGroup", 0)
                for v in (r.get("step"), r.get("target")):
                    if v is not None:
                        mx[fg] = max(mx.get(fg, -1), v)
            for r in d.get("skipGates") or []:
                fg = r.get("fnGroup", 0)
                if r.get("target") is not None:
                    mx[fg] = max(mx.get(fg, -1), r["target"])
            if not (d.get("stepReset") or []):
                prev = -1
                for g in range(0, 8):
                    if g in mx:
                        prev = max(prev, mx[g])
                    elif prev >= 0:
                        mx[g] = prev
            for fam in STEP_FAMS:
                if label == "embed" and fam == "falls":
                    continue    # W197: falls never rides the embed route
                for r in d.get(fam) or []:
                    st = (r.get("lo") if fam == "rumbles"
                          else r.get("step"))
                    if st is None or st < 0:
                        continue
                    fg = r.get("fnGroup", 0)
                    if st > mx.get(fg, -1):
                        bad.append("%s/%s %s@fg%d past the %s bound %d"
                                   % (name, fam, st, fg, label,
                                      mx.get(fg, -1)))
    check("A3 the corpus-wide bound sweep: zero rows past the loader "
          "bound (compiled incl. falls; embed without falls — the "
          "embed never carries it; #961's audio four included)",
          not bad, "; ".join(bad[:4]))


# ---------------------------------------------------------------- layer B
def layer_b():
    if not (os.path.isfile(BIN) and os.path.isfile(ROOM_GLB)):
        print("\n[SKIP] layer B (BIN %s / %s missing)" %
              (BIN if os.path.isfile(BIN) else "-",
               ROOM_GLB if os.path.isfile(ROOM_GLB) else "-"))
        return
    logs = {}

    def get_log(name):
        if name not in logs:
            logs[name] = walk(name, SECS.get(name, 150))
        return logs[name]

    # B1 — the END-restore fade law (the fix)
    for name, rows in sorted(END_FADE_ROWS.items()):
        log = get_log(name)
        got = [(m.group(2) == "true", int(m.group(3)), float(m.group(4)))
               for m in END_FADE_RE.finditer(log)]
        ok = got == rows
        check("B1 %s: the END fires the driver's OWN %d default-clause "
              "fade row(s) in the verbatim order" % (name, len(rows)),
              ok, "got %s want %s" % (got, rows))
    for name in END_FADE_GENERIC:
        log = get_log(name)
        n_generic = log.count("the border retract (map7_s03_3.c:5511; "
                              "no default-clause fade row")
        n_own = len(END_FADE_RE.findall(log))
        check("B1 %s: no default-clause fade row -> exactly ONE generic "
              "retract" % name,
              n_generic == 1 and n_own == 0,
              "generic %d, own %d" % (n_generic, n_own))

    # B2 — the six named cutscenes: the terminal + the never-entered
    # skip-target steps + the real-step clears
    for name, law in sorted(NAMED.items()):
        log = get_log(name)
        m = re.search(r"the DEFAULT clause — the cutscene END \(step "
                      r"(-?\d+)\)", log)
        steps = [int(s) for s in re.findall(r"\[steptrace\] step=(-?\d+)",
                                            log)]
        # HALLWAY's terminal is INSIDE case 10 (the timer_C6 cap) — the
        # walk's last entered step IS 10; the W169 cap-crossing law then
        # sets semStep = NO_VALUE (-1) and the END fires the NEXT tick
        # (the engine's own SysWork_StateStepReset form, map7_s02_2.c:
        # 2194-2204 -> game.h:506-514), so HALLWAY's END print reads -1
        # with the last ENTERED step 10; the others end ON the reset case
        last_real = ([s for s in steps if s >= 0] or [-1])[-1]
        ok_end = m is not None and (
            int(m.group(1)) == law["terminal"] or
            (name == "HALLWAY" and int(m.group(1)) == -1 and
             last_real == 10))
        check("B2 %s: the walk ends at the engine's own END (step %d)"
              % (name, law["terminal"]), ok_end,
              "END print: %s" % (m.group(1) if m else "NONE"))
        never = [st for st in law["fade_skip"] + law["clear_skip"]
                 if st in steps]
        check("B2 %s: the skip-target steps %s NEVER entered (the "
              "engine runs them only on a player skip)"
              % (name, law["fade_skip"] + law["clear_skip"]),
              not never, "entered: %s" % never)
        for st in law["fade_skip"]:
            fired = re.search(r"\[cuttrace\] step %d: fade fire" % st,
                              log)
            check("B2 %s: the skip-target fade row @%d never fires"
                  % (name, st), fired is None)
    for name, wants in sorted(REAL_CLEARS.items()):
        log = get_log(name)
        missing = [w for w in wants if w not in log]
        check("B2 %s: the real-step/END chara-clear rows ALL fire "
              "(the census's 4/5, 1/2, 4/8, 1/3, 0/1 decomposed)" % name,
              not missing, "missing: %s" % missing)

    # B3 — UFO5: the boundary fire + the per-fn windows + the generic
    # retract (W197: the counts are sliced at the fn-group boundary
    # prints — the WIP's global count also matched fn0's entry fires and
    # the post-wait forms)
    log = get_log("UFO5")
    i_fire = log.find("the END: Event_ScreenFadeCmd(ScreenFadeCmd_Start, "
                      "false, 2, Q12(0.0000)")
    i_hand = log.find("[cuttrace] fn group 0 END")
    check("B3 UFO5: fn0's own retract fires at the fn0->fn1 group "
          "boundary (before the sequential hand-off)",
          0 <= i_fire < i_hand,
          "fire@%d handoff@%d" % (i_fire, i_hand))
    i_g1 = log.find("[cuttrace] fn group 0 END")
    i_g2 = log.find("[cuttrace] fn group 1 END")
    fn0_win = log[:i_g1] if i_g1 >= 0 else ""
    fn1_win = log[i_g1:i_g2] if (i_g1 >= 0 and i_g2 >= 0) else ""
    fn0_entry = len(re.findall(r"\[cuttrace\] step \d+: fade fire cmd=",
                               fn0_win))
    check("B3 UFO5: fn0's own window holds its two entry fires (steps "
          "3+4, map6_s02_2.c:537/:543 — the step-12 wait row never "
          "fires)", fn0_entry == 2, "entry %d" % fn0_entry)
    postwait = len(re.findall(r"fade fire \(post-wait\) cmd=2", fn1_win))
    fn1_entry = len(re.findall(r"\[cuttrace\] step \d+: fade fire cmd=",
                               fn1_win))
    check("B3 UFO5: all nine fn1 fades fire (incl. the three post-wait "
          "Auto forms the census regex missed)",
          postwait == 3 and fn1_entry == 6,
          "post-wait %d, entry %d" % (postwait, fn1_entry))
    check("B3 UFO5: the final END fires the ONE generic retract "
          "(fn2 has no default-clause fade row)",
          log.count("the border retract (map7_s03_3.c:5511; no "
                    "default-clause fade row") == 1)


def main():
    global BIN
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bin", default=BIN)
    args = ap.parse_args()
    BIN = args.bin
    print("w195_trailing_rows_test — the RC-2/RC-7 block gate "
          "(W195 law + the W197 green finish)\n")
    layer_a()
    print()
    layer_b()
    print()
    if fails:
        print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
        return 1
    print("ALL PASS — the END-restore fade rows (the fix) + the "
          "trailing-row law (the skip-target re-derivation) + the bound "
          "sweep + the chara-clear decomposition")
    return 0


if __name__ == "__main__":
    sys.exit(main())
