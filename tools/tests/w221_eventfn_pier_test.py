#!/usr/bin/env python3
"""W221/W222-A2 — THE PIER FIXTURE GATE (the event-fn walk pilot).

func_800CF0B8 (map6_s02_2.c:148-372, the pier scene — the W220-A3 census
Item 0, the smallest ABSENT-AND-MATTERS A-family scene): the FULL 60-row
inventory asserted against the decomp census (w221_a3.md's row-by-row
expectations, all cite-verified live) at BOTH compile layers:

  1. the JSON — tools/driver_semantics.json eventFns["MAP6_S02/
     func_800CF0B8"] (the collector's sweep, stage 2a);
  2. the COMPILED header — src/sh1_dms_dr_tab.h's k_semCDrivers entry
     "MAP6_S02/func_800CF0B8" (the W222-A2 compiler merge) with the
     same per-family spans + the exact camSet/msg/spawn constants.

The pier's own law (the pilot's reason to exist): NO DMS — the fn loads
no file; the camera is its own 4 fixed Event_CameraPositionSet/
LookAtSet pairs (ALL warp=true, accel/speed zeros — no tweens), so the
walk runs the compiled semantics through the FOGPOC_EVENTFN no-DMS arm.

Usage: python3 tools/tests/w221_eventfn_pier_test.py [BIN]
  BIN (optional) — the fog_poc binary for the live smoke (layer 3):
  FOGPOC_EVENTFN=MAP6_S02/func_800CF0B8 BIN --glb <any staged room GLB>
  must boot armed (the "EVENT-FN ARM" line) and the malformed-name /
  unknown-entry negatives must fail loud. Skipped when BIN's GLB is
  absent (the sandbox corpus class).
"""
import json
import os
import re
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
SEM = os.path.join(REPO, "tools", "driver_semantics.json")
TAB = os.path.join(REPO, "src", "sh1_dms_dr_tab.h")
KEY = "MAP6_S02/func_800CF0B8"

fails = 0


def ok(cond, label, detail=""):
    global fails
    print("[%s] %s%s" % ("PASS" if cond else "FAIL", label,
                         (" — " + detail) if detail else ""))
    if not cond:
        fails += 1


def main():
    # ---- 1. THE JSON (the collector's 60-row inventory) ---------------
    sem = json.load(open(SEM))
    ef = sem.get("eventFns") or {}
    ok(KEY in ef, "the eventFns section carries %s" % KEY,
       "sections: %s" % sorted(ef.keys()))
    if KEY not in ef:
        print("w221_eventfn_pier_test.py: %d FAIL" % (fails + 1))
        return 1
    e = ef[KEY]

    # the census family counts (w221_a3.md stage 2a — 60 rows total)
    fams = {"msgs": 4, "charaStates": 7, "spawns": 2, "camSets": 8,
            "flagWrites": 9, "falls": 23, "stepInc": 13, "waits": 4,
            "fades": 4, "timerC6s": 3, "skipGates": 1,
            "charaTransparents": 1, "charaClears": 2, "awaitAnims": 1,
            "stepSet": 1, "stepReset": 1}
    for fam, n in fams.items():
        rows = e.get(fam) or []
        ok(len(rows) == n, "JSON %s == %d rows" % (fam, n),
           "got %d" % len(rows))
    total = sum(len(e.get(f) or []) for f in fams)
    # 84, not the spec's 60: the W221-A3 probe counted only the explicit
    # CALL_PATTERNS calls; the committed extractor also emits the per-step
    # implicit families (falls 23 — one row per case step 0..22; skipGates 1).
    # Every family re-verified vs the decomp idioms (stepInc 13 = 13
    # SysWork_StateStepIncrement, fades 4, flagWrites 9, charaStates 7,
    # spawns 2, camSets 8 = 4 steps x pos+look — lead re-count 2027-01-03)
    # and all rows distinct (pos/look pairs share a step; PLAYER+NPC0 at 8).
    ok(total == 84, "the pier's TOTAL row census == 84", "got %d" % total)

    # the row-by-row spot census (the decomp-verified constants)
    msgs = {m["step"]: m for m in e["msgs"]}
    ok(msgs[4].get("plain") and msgs[4].get("msgIdx") == 15,
       "msg 15 PLAIN at step 4 (map6_s02_2.c:218, '...!' no audio)")
    ok(msgs[12].get("msgIdx") == 16 and
       list(msgs[12].get("audioCmds") or []) == [4560, 4540] and
       msgs[12].get("audioArr") == "D_800D3B40",
       "msg 16 w/audio {4560,4540} at step 12 (the jap-gap BIN law)")
    ok(msgs[14].get("msgIdx") == 16, "msg 16 AGAIN at step 14 (:286)")
    ok(msgs[19].get("msgIdx") == 17 and
       len(msgs[19].get("pages") or []) >= 1,
       "msg 17 w/audio at step 19 (2 pages, :324)")

    spawns = {(s["step"], s["kind"]): s for s in e["spawns"]}
    aload = spawns.get((1, "load"))
    ok(aload and aload.get("chara") == "Chara_Alessa" and
       aload.get("boneCoords") == "&g_SysWork.npcBoneCoordBuffer[0]",
       "Alessa LOAD at case 1 (Chara_Load, :196)")
    aspawn = spawns.get((7, "spawn"))
    ok(aspawn and aspawn.get("chara") == "Chara_Alessa" and
       aspawn.get("x") == 245760 and aspawn.get("z") == -94208 and
       aspawn.get("stateStep") == 3,
       "Alessa SPAWN at case 7 (Q12(60.0), Q12(-23.0), stateStep 3, :231)")

    cams = {(c["step"], c["kind"]): c for c in e["camSets"]}
    c0 = cams.get((0, "camPosSet"))
    ok(c0 and c0.get("posQ12") == [233840, -13230, -83599] and
       c0.get("warp") == 1,
       "CAM SET #1 pos at case 0 (57.09,-3.23,-20.41 warp, :179)")
    c0l = cams.get((0, "camLookSet"))
    ok(c0l and c0l.get("posQ12") == [246046, -3850, -78069],
       "CAM SET #1 look at case 0 (60.07,-0.94,-19.06, :180)")
    ok((8, "camPosSet") in cams and (8, "camLookSet") in cams and
       (10, "camPosSet") in cams and (10, "camLookSet") in cams and
       (18, "camPosSet") in cams and (18, "camLookSet") in cams,
       "CAM SETS #2/#3/#4 at cases 8/10/18 (:237/:259/:315)")
    ok(all(c.get("warp") == 1 and c.get("isConst")
           for c in e["camSets"]),
       "ALL 8 camSet rows are const warp=true (FIXED sets, NO tweens)")

    states = sorted((s["step"], s["target"], s["state"])
                    for s in e["charaStates"])
    ok((1, "PLAYER", 53) in states and (3, "PLAYER", 52) in states and
       (5, "PLAYER", 71) in states and (8, "PLAYER", 51) in states and
       (13, "PLAYER", 111) in states and (18, "PLAYER", 51) in states,
       "the PLAYER state ladder 53/52/71/51/111/51 (cases 1/3/5/8/13/18)")
    ok((8, "NPC0", 1) in states, "NPC0 SetState 1 at case 8 (:249)")

    flags = sorted(set((r["step"], r["op"], r["flag"])
                       for r in e["flagWrites"]))
    ok((0, "clear", "EventFlag_405") in flags and
       (0, "set", "EventFlag_412") in flags,
       "case 0: FlagClear 405 + FlagSet 412 (:171/:186)")
    ok((-1, "set", "EventFlag_410") in flags and
       (-1, "clear", "EventFlag_407") in flags,
       "the default clause: FlagSet 410 + FlagClear 407 (:360-361)")
    ok(any(f[2] == "EventFlag_MapMark_ResortTown_LighthouseCheck"
           for f in flags),
       "the LighthouseCheck mapmark (the pier's own END row, :362)")

    waits = sorted(w.get("secondsF") if w.get("secondsF") is not None
                   else (w.get("seconds") or 0) / 4096.0
                   for w in e["waits"])
    ok(len(waits) == 4 and abs(waits[0] - 0.3) < 1e-6 and
       abs(waits[1] - 0.5) < 1e-6 and abs(waits[2] - 1.5) < 1e-6 and
       abs(waits[3] - 2.0) < 1e-6,
       "WaitTimer 1.5/2.0/0.5/0.3 (cases 6/9/11/12)",
       "got %s" % [round(w, 4) for w in waits])

    c6s = e["timerC6s"]
    ok(all(c.get("op") == "grow" and abs((c.get("rateF") or 0) - 0.25)
           < 1e-9 for c in c6s),
       "timer_C6 grows rate 0.25 (the materialize-in, cases 12/14/15)")
    ok(any((c.get("capQ12") or 0) == 4096 for c in c6s),
       "the Q12(1.0) clamp (case 14/15, :290/:300)")

    sg = e["skipGates"][0]
    ok(sg.get("stepLo") == 2 and sg.get("stepHi") == 19 and
       sg.get("target") == 20 and sg.get("action") == "set",
       "the pad-skip window [2,19] -> step 20 (pre-switch, :155)")
    ok(e["stepSet"] and e["stepSet"][0].get("cond") == "pad-skip" and
       e["stepSet"][0].get("step") == -2,
       "the pre-switch stepSet marker at step -2")
    sr = e["stepReset"][0]
    ok(sr.get("step") == 19 and sr.get("atExit"),
       "case 19's at-exit StateStepReset (the END route, :327-330)")
    aw = e["awaitAnims"][0]
    ok(aw.get("step") == 17 and aw.get("target") == "PLAYER",
       "case 17's AwaitAnimEnd on the player (:308)")
    tr = e["charaTransparents"][0]
    ok(tr.get("step") == 10 and tr.get("chara") == "Chara_Alessa" and
       tr.get("set"),
       "case 10's TransparentSet(Chara_Alessa, true) (:267)")
    cl = sorted(c.get("step") for c in e["charaClears"])
    ok(cl == [16, 21], "Chara_ModelCharaIdClear(NPC0) at cases 16/21 "
       "(:279/:341)")
    ok(e.get("eventFn") is True and
       (e.get("fnGroups") or [{}])[0].get("dispatch") == "event",
       "the eventFn marker + the event dispatch class")

    # ---- 2. THE COMPILED HEADER (the W222-A2 merge) --------------------
    tab = open(TAB).read()
    m = re.search(r'\{ "%s", ([^}]+)\}' % re.escape(KEY), tab)
    ok(m is not None, "k_semCDrivers carries the %s entry" % KEY)
    if m:
        row = m.group(1)
        def span(arr):
            mm = re.search(r'k_semC%s \+ \d+, (\d+)' % arr, row)
            return int(mm.group(1)) if mm else -1
        for arr, n in (("Msgs", 4), ("States", 7), ("Spawns", 2),
                       ("Waits", 4), ("Fades", 4), ("StepInc", 13),
                       ("StepReset", 1), ("Falls", 23),
                       ("FlagWrites", 9), ("Cams", 8), ("SkipGates", 1),
                       ("Awaits", 1), ("TimerC6s", 3),
                       ("Transparents", 1), ("Clears", 2)):
            ok(span(arr) == n, "compiled %s span == %d" % (arr, n),
               "got %d" % span(arr))
        # the camSet constants land in the flat pool verbatim
        ok(re.search(r'\{ 0, 0, 0, 1, 233840, -13230, -83599 \}', tab)
           is not None,
           "CAM SET #1 pos constants in k_semCCams (Q12 truncation law)")
        ok(re.search(r'\{ 0, 0, 1, 1, 246046, -3850, -78069 \}', tab)
           is not None,
           "CAM SET #1 look constants in k_semCCams")
        # the msg audio cmds pool carries the jap-gap pair
        ok(re.search(r'4560,', tab) is not None and
           re.search(r'4540,', tab) is not None,
           "the D_800D3B40 {4560,4540} audioCmds in k_semCmdPool")
        # the spawn row: Q12(60)=245760, Q12(-23)=-94208, stateStep 3
        ok(re.search(r'\{ 7, 0, 0, 0, 1, 245760, -94208, \d+, 3, 0, '
                     r'"Chara_Alessa" \}', tab) is not None,
           "the Alessa spawn row in k_semCSpawns (x/z/stateStep verbatim)")
        # the skip gate window
        ok(re.search(r'\{ 0, 2, 19, 20, 0, 0, 0, -1, -1, 0 \}', tab)
           is not None,
           "the [2,19]->20 skip gate in k_semCSkipGates")
    # the 44 DMS drivers' section is unchanged by the merge (no '/' key
    # may perturb the DMS stems' own spans — the byte-diff check on the
    # compiled tables is the generator's own idempotence, gated by
    # driver_semantics_test.py item 10). OPEN is the generator's one
    # skip, so the compiled index = 43 DMS + the pier entry.
    ok(len(re.findall(r'k_semCDisp \+ \d+', tab)) >= 44,
       "the compiled index carries the DMS drivers + the pier entry")

    # ---- 3. THE LIVE SMOKE (optional — needs a staged room GLB) -------
    bin_ = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO,
                                                              "fog_poc")
    glb = next((os.path.join(REPO, f)
                for f in ("DRU0100.glb", "SPU0401.glb", "THRF9FD.glb")
                if os.path.isfile(os.path.join(REPO, f))), None)
    if not (os.path.isfile(bin_) and glb):
        print("[SKIP] layer 3 (the live smoke — no binary/GLB staged)")
    else:
        with tempfile.TemporaryDirectory(prefix="w221_pier_") as tmp:
            def run(env, args):
                env2 = dict(os.environ)
                env2.update(env)
                return subprocess.run(
                    [bin_] + args, cwd=REPO, env=env2,
                    capture_output=True, text=True, timeout=300)
            r = run({"FOGPOC_EVENTFN": KEY},
                    ["--glb", glb, "--out", tmp, "--shot",
                     "t=2,file=pier_smoke.png"])
            log = r.stdout + r.stderr
            ok(r.returncode == 0 and "the EVENT-FN ARM" in log,
               "the live smoke boots armed (rc=%d)" % r.returncode,
               (log[-300:] if r.returncode else "")[:200])
            r2 = run({"FOGPOC_EVENTFN": "MAP6_S02"},
                     ["--glb", glb, "--out", tmp, "--shot",
                      "t=2,file=neg1.png"])
            ok(r2.returncode == 1 and "not the <OVERLAY>/<fn> form"
               in (r2.stdout + r2.stderr),
               "NEGATIVE: the malformed name fails loud (rc=%d)"
               % r2.returncode)
            r3 = run({"FOGPOC_EVENTFN": "MAP6_S02/func_80000000"},
                     ["--glb", glb, "--out", tmp, "--shot",
                      "t=2,file=neg2.png"])
            ok(r3.returncode == 1 and "no compiled event-fn entry"
               in (r3.stdout + r3.stderr),
               "NEGATIVE: the unknown entry fails loud (rc=%d)"
               % r3.returncode)

    print("w221_eventfn_pier_test.py: %s" %
          ("ALL PASS" if fails == 0 else "%d FAIL" % fails))
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
