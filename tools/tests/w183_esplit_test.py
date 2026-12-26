#!/usr/bin/env python3
"""w183_esplit_test.py — the W183 E-split gate: the flag-chained follow-up
map-event fns walk; the player-triggered / gameplay-gated / transient
classes pinned as the honest law.

THE DEFECT (the W182 all-cutscene sweep's root defect 2): the port's
dump-walk ENDED at fn-group-0's default clause for every driver whose
decomp map has MULTIPLE map-event fns — "no surface for it". The engine
instead arms follow-up event fns via the map's event scanner, and some
of those fns carry real content.

THE LAW (every link re-derived below from the decomp, not trusted):
  * THE SCANNER — Event_Update (src/bodyprog/events/events_main.c:14,
    the per-tick scan run from SysState_Gameplay_Update,
    src/bodyprog/events/game_sys_states.c:197) walks the map's
    MAP_EVENTS[] top-down and fires the FIRST row whose requiredFlag is
    set (:80-83) AND whose completeFlag is NOT set (:85-93 — the
    completed-event suppression). An EventTriggerType_Tick row passing
    both fires IMMEDIATELY (:98-104) — NO player input, NO position
    check. A TouchObbFacing row needs the player INSIDE the OBB
    (:143-148, Event_CollideObbFacingCheck :267) AND the action button
    pressed (:108-113) — PLAYER-TRIGGERED, never provided by a
    wall-clock dump walk.
  * THE FLAGS — a running event fn sets flags via its own body's
    Savegame_EventFlagSet rows (SysState_EventCallback_Update calls
    mapEventFuncs[eventParam]() per tick, game_sys_states.c:805-813);
    its arm row's completeFlag is set by the body itself and/or by the
    state's per-tick SetAlt under transitionFlags (:807-810).
  * THE FMV CROSSING — a Tick row whose sysState is SysState_Fmv plays
    the movie and sets its own completeFlag at the end
    (game_sys_states.c:576-598, the SetAlt at :587-588) — the scan then
    re-runs: the chain crosses it automatically.

THE HONEST CLASSIFICATION (this gate's core — the brief's AQRM/PARK
examples were SWAPPED relative to the decomp truth; the engine truth
ships):
  * PARK (map6_s04) — THE FLAG-CHAINED CLASS, now WALKED:
      fn0 func_800E1D50 ends setting EventFlag_441
        (src/maps/map6_s04/map6_s04_2.c:1997);
      row[5] (Tick, requiredFlag 441 -> completeFlag 442,
        SysState_Fmv — map_events.c:52-60) plays the movie and sets 442;
      row[6] (Tick, requiredFlag 442 -> completeFlag 443,
        SysState_EventCallback eventParam 4 — map_events.c:61-68) fires
        fn1 func_800E219C on the very next scan;
      fn1 ends setting EventFlag_443 (:2109) AND EventFlag_467 (:2115);
      row[7] (fn3 func_800E2724's arm row: Tick, requiredFlag 443,
        completeFlag 467 — map_events.c:69-76) is SKIPPED by the :85-93
        suppression (its own completeFlag is already set) — THE CHAIN
        ENDS AT FN1.  fn3 is the AUTOSAVE-RESTORE fn: the 443-set/
        467-unset state exists only INSIDE fn1's single end clause
        (the func_8003A16C autosave snapshot at :2113 between the two
        sets is the engine's one real arming path, restored on load);
      fn2 MapEvent_CutsceneCybilDeath's row[10] (Tick, requiredFlag 470
        — map_events.c:94-101) is GAMEPLAY-GATED: 470 <- the Fmv row[9]
        (map_events.c:85-93) <- EventFlag_446, set by the CYBIL FIGHT
        (src/maps/common/characters/monster_cybil.c:449) — the dump
        walk never sets it.
  * AQRM (map4_s01) — THE PLAYER-TRIGGERED CLASS, correctly NOT walked:
      fn0 func_800D2F74 ends setting EventFlag_305
        (src/maps/map4_s01/map4_s01_2.c:767); NO row of the map
        requires 305 — no auto-arm exists;
      fn1 func_800D3420 (msgs 95/97/98/99 at :882/:978/:991/:1033) is
        armed ONLY by row[17] (map_events.c:153-162):
        EventTriggerType_TouchObbFacing + EventActivationType_Button,
        mapPointIdx 4 — the player must walk into the OBB and press
        action.  The dump walk CORRECTLY ends at fn0's default: fn1's
        msgs 95/97/98/99 and its XA rows never fire in a wall-clock
        walk, and the walk must not fabricate the player's input.

CHECKS (all must pass; the E2E layer SKIPs loudly without the binary
or the room GLBs — the data layers always gate):
  A. THE DATA LAW — tools/driver_semantics.json's AQRM/PARK
     fnGroups[].followUp rows carry exactly the honest classes
     (entry/tickFlag/playerTouch/tickFlagExternal/tickFlagTransient),
     the PARK via[] Fmv row, and nextFnGroup == 1 only on PARK fn0 —
     re-derived FROM SCRATCH here against the decomp's map_events.c +
     the fns' own Savegame_EventFlagSet sites (never trusting the
     generator).
  B. THE EMISSION SCOPE — followUp rows exist ONLY on AQRM + PARK
     (every other driver byte-carries none), and the ONLY drivers with
     >1 all-"event"-dispatched fn groups are AQRM + PARK — the runtime
     W183 block is provably inert for every other driver (the
     regression surface).
  C. THE COMPILED TABLE — src/sh1_dms_dr_tab.h's k_semCFollows carries
     the 6 expected rows; the index carries follow spans only for
     AQRM (+0,2) and PARK (+2,4); the terminator arity stays in
     lockstep with the struct (the W181 lesson).
  D. THE RUNTIME E2E (the re-embedded room GLBs — the W162 law):
     AQRM@ER0401 — the walk ends at fn group 0 with the honest
     PLAYER-TRIGGERED print; fn0's msg 91 fires (msgIdx=91, audioIdx
     advancing — the pages' XA rows); msgs 95/97/98/99 NEVER start;
     the cutscene END fires.
     PARK@APU0002 — fn group 0 END arms fn group 1 (the flag-chained
     hand-off); fn group 1 walks to its own default (the case-0 timer
     write 21.00, the three timer legs 21->68/69->80/81->95, the final
     timer 95.00 == fn1's last cap, map6_s04_2.c:2072); the chain ends
     at fn group 1 with the fn2 gameplay print + the fn3 transient
     print; msg 41 (fn2's) NEVER fires; the cutscene END fires.
     The pre-W183 loud print ("never auto-follow") is gone from both.
     REGRESSION — untouched drivers: NURSE1@ERFBFC (single-group event
     driver) and LAST12@ER03FD (the sequential chain family) still
     complete their walks with NO flag-chain prints (the W183 block is
     inert outside the multi-group event class).

Usage: python3 -I tools/tests/w183_esplit_test.py [--bin BIN]
       [--glb-dir DIR] [--no-e2e]
       (the room GLBs: --glb-dir, or $W183_E2E_GLBS, or the repo's
        re-embedded glbs_test/ (the W162 law — preferred), or the
        shared corpus /home/z/my-project/repos/PoC/out/glbs_all, or the
        repo's glbs_all/; the decomp at $SH1_DECOMP or the known roots)
Exit 0 PASS / 1 FAIL.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))

DEC = os.environ.get("SH1_DECOMP", "")
if not DEC:
    for _cand in ("/home/z/my-project/silent-hill-decomp",
                  "/home/z/my-project/repos/silent-hill-decomp",
                  "/home/z/my-project/repos/decomp"):
        if os.path.isdir(os.path.join(_cand, "src", "maps")):
            DEC = _cand
            break

SEM = os.path.join(REPO, "tools", "driver_semantics.json")
TAB = os.path.join(REPO, "src", "sh1_dms_dr_tab.h")

# the honest followUp classes (the generator's W183_ARM_* vocabulary)
CLS = {"entry": 0, "tickFlag": 1, "playerTouch": 2,
       "tickFlagExternal": 3, "tickFlagTransient": 4}

fails = []
checks = 0


def check(name, cond, detail=""):
    global checks
    checks += 1
    if cond:
        print("  ok  %s" % name)
    else:
        fails.append(name)
        print("  FAIL %s %s" % (name, detail))


# --------------------------------------------------------------------------
# the from-scratch decomp re-derivation (layer A's oracle)
# --------------------------------------------------------------------------
def decomp_law():
    """(aqrm, park): the honest followUp rows re-derived from the decomp —
    the scanner law (events_main.c:80-83/:85-93/:98-104) over the two
    MAP_EVENTS tables + the fns' own Savegame_EventFlagSet sites."""
    def map_events(mapdir):
        p = os.path.join(DEC, "src", "maps", mapdir, "map_events.c")
        text = open(p).read()
        m = re.search(r"s_EventData\s+MAP_EVENTS\s*\[\s*\d*\s*\]\s*=\s*"
                      r"\{(.*?)\n\};", text, re.S)
        rows = []
        for rm in re.finditer(r"\{([^{}]*)\}", m.group(1)):
            body = rm.group(1)
            row = {}
            for fld in ("requiredFlag", "completeFlag", "triggerType",
                        "sysState"):
                fm = re.search(r"\.%s\s*=\s*([\w.]+)" % fld, body)
                if fm:
                    row[fld] = fm.group(1)
            pm = re.search(r"\.eventParam\s*=\s*(\d+)", body)
            if pm:
                row["eventParam"] = int(pm.group(1))
            rows.append(row)
        return rows

    def fn_flags(mapdir, fname, fn):
        """the fn's own Savegame_EventFlagSet(EventFlag_X) names (any case
        — the walk runs every case; events_util.c's per-tick call law)."""
        p = os.path.join(DEC, "src", "maps", mapdir, fname)
        lines = open(p).read().splitlines()
        i = next(k for k, ln in enumerate(lines)
                 if ln.startswith("void %s(" % fn))
        depth, started, out = 0, False, []
        for j in range(i, len(lines)):
            for ch in lines[j]:
                if ch == "{":
                    depth += 1
                    started = True
                elif ch == "}":
                    depth -= 1
            if started:
                mm = re.search(r"Savegame_EventFlagSet\(\s*(\w+)\s*\)",
                               lines[j])
                if mm:
                    out.append(mm.group(1))
            if started and depth <= 0 and j > i:
                break
        return out

    def derive(rows, groups):
        """the engine's own chain from group 0 + the honest per-group
        classes.  groups = [(armRowIdx, fnFlags)] — the scan fires the
        FIRST Tick row with requiredFlag set and completeFlag NOT set
        (events_main.c:80-104); an Fmv row is crossed (its own
        completeFlag is set at the movie's end, game_sys_states.c:588)
        and the scan re-runs; an EventCallback row arming one of THIS
        driver's fns walks it; anything else ends the chain."""
        flags = set()
        if rows[groups[0][0]].get("requiredFlag"):
            flags.add(rows[groups[0][0]]["requiredFlag"])
        flags |= set(groups[0][1])
        if rows[groups[0][0]].get("completeFlag"):
            flags.add(rows[groups[0][0]]["completeFlag"])
        visited = [0]
        nxt_of = {}
        while True:
            fired = None
            for r in rows:
                if r.get("triggerType") != "EventTriggerType_Tick":
                    continue
                req = r.get("requiredFlag")
                if req and req not in flags:
                    continue
                comp = r.get("completeFlag")
                if comp and comp in flags:
                    continue        # the :85-93 suppression
                fired = r
                break
            if fired is None:
                break
            if fired.get("sysState") == "SysState_Fmv":
                if fired.get("completeFlag"):
                    flags.add(fired["completeFlag"])
                continue               # the scan re-runs after the movie
            if fired.get("sysState") != "SysState_EventCallback":
                break               # LoadRoom/LoadOverlay/...: the chain
                                    # leaves the driver's fn space
            gi = next((k for k, (ri, _f) in enumerate(groups)
                       if rows[ri].get("eventParam") ==
                       fired.get("eventParam")), None)
            if gi is None or gi in visited:
                break
            nxt_of[visited[-1]] = gi
            visited.append(gi)
            flags |= set(groups[gi][1])
            if rows[groups[gi][0]].get("completeFlag"):
                flags.add(rows[groups[gi][0]]["completeFlag"])
        nxt_of[visited[-1]] = -1
        out = []
        for gi, (ri, _fflags) in enumerate(groups):
            arm = rows[ri]
            if gi == 0:
                cls = "entry"
            elif gi in visited:
                cls = "tickFlag"
            elif arm.get("triggerType") != "EventTriggerType_Tick":
                cls = "playerTouch"
            elif arm.get("requiredFlag") not in flags:
                cls = "tickFlagExternal"
            elif arm.get("completeFlag") in flags:
                cls = "tickFlagTransient"
            else:
                cls = "tickFlagUnreached"
            out.append({"armClass": cls,
                        "nextFnGroup": nxt_of.get(gi, -1)
                        if gi in visited else -1})
        return out

    # AQRM (map4_s01): the arm rows are [13] (fn0) and [17] (fn1) —
    # verified: fn0 = g_MapEventFuncs[4] (row[13] eventParam 4), fn1 =
    # g_MapEventFuncs[5] (row[17] eventParam 5)
    aq_rows = map_events("map4_s01")
    aqrm = derive(aq_rows, [
        (13, fn_flags("map4_s01", "map4_s01_2.c", "func_800D2F74")),
        (17, fn_flags("map4_s01", "map4_s01_2.c", "func_800D3420")),
    ])
    # PARK (map6_s04): the arm rows are [4] (fn0), [6] (fn1), [10] (fn2),
    # [7] (fn3) — g_MapEventFuncs idxs 3/4/7/5
    pk_rows = map_events("map6_s04")
    park = derive(pk_rows, [
        (4, fn_flags("map6_s04", "map6_s04_2.c", "func_800E1D50")),
        (6, fn_flags("map6_s04", "map6_s04_2.c", "func_800E219C")),
        (10, fn_flags("map6_s04", "map6_s04_2.c",
                      "MapEvent_CutsceneCybilDeath")),
        (7, fn_flags("map6_s04", "map6_s04_2.c", "func_800E2724")),
    ])
    return aqrm, park


def main():
    ap = sys.argv[1:]
    bin_ = None
    if "--bin" in ap:
        bin_ = ap[ap.index("--bin") + 1]
    glbs = None
    if "--glb-dir" in ap:
        glbs = ap[ap.index("--glb-dir") + 1]
    no_e2e = "--no-e2e" in ap

    print("w183_esplit_test: the E-split gate (the flag-chained follow-up "
          "map-event fns walk)")
    if not os.path.isfile(SEM):
        print("MISSING %s — run tools/gen_driver_semantics.py first" % SEM)
        return 1
    sem = json.load(open(SEM))
    drivers = sem["drivers"]

    # ---------------- A. THE DATA LAW --------------------------------
    print("A. the followUp rows vs the from-scratch decomp re-derivation")
    if not DEC or not os.path.isdir(os.path.join(DEC, "src", "maps")):
        print("  SKIP A's oracle (no decomp at %s — the JSON checks only)"
              % DEC)
        aqrm_oracle = park_oracle = None
    else:
        aqrm_oracle, park_oracle = decomp_law()
        for name, oracle in (("AQRM", aqrm_oracle), ("PARK", park_oracle)):
            got = [{"armClass": g["followUp"]["armClass"],
                    "nextFnGroup": g["followUp"]["nextFnGroup"]}
                   for g in drivers[name]["fnGroups"]]
            check("A1 %s followUp == the decomp-derived chain (%s)"
                  % (name, json.dumps(oracle)), got == oracle,
                  "got %s" % json.dumps(got))
    aq = [g["followUp"] for g in drivers["AQRM"]["fnGroups"]]
    pk = [g["followUp"] for g in drivers["PARK"]["fnGroups"]]
    check("A2 AQRM fn1 is PLAYER-TRIGGERED (map_events.c:153-162, "
          "TouchObbFacing + Button, mapPointIdx 4 — never walked)",
          aq[1]["armClass"] == "playerTouch" and
          aq[1]["nextFnGroup"] == -1 and "mapPointIdx 4" in aq[1]["cite"])
    check("A3 AQRM fn0's chain ends (no row requires EventFlag_305)",
          aq[0]["armClass"] == "entry" and aq[0]["nextFnGroup"] == -1)
    check("A4 PARK fn0 -> fn1 via the Fmv row (map_events.c:52-60, "
          "441->442, game_sys_states.c:588)",
          pk[0]["armClass"] == "entry" and pk[0]["nextFnGroup"] == 1 and
          len(pk[0]["via"]) == 1 and
          pk[0]["via"][0]["sysState"] == "SysState_Fmv" and
          pk[0]["via"][0]["requiredFlag"] == "EventFlag_441" and
          pk[0]["via"][0]["completeFlag"] == "EventFlag_442")
    check("A5 PARK fn1 is the flag-chained class (row[6], requiredFlag "
          "442 set by the crossed FMV) and the chain ENDS there",
          pk[1]["armClass"] == "tickFlag" and pk[1]["nextFnGroup"] == -1)
    check("A6 PARK fn2 is gameplay-gated (470 <- the Fmv row[9] <- 446, "
          "the Cybil fight, monster_cybil.c:449)",
          pk[2]["armClass"] == "tickFlagExternal" and
          pk[2]["nextFnGroup"] == -1)
    check("A7 PARK fn3 is the TRANSIENT/autosave-restore class (fn1 sets "
          "443 at :2109 AND 467 at :2115 = fn3's arm row's own "
          "completeFlag, map_events.c:72 — the :85-93 suppression)",
          pk[3]["armClass"] == "tickFlagTransient" and
          pk[3]["nextFnGroup"] == -1 and
          "events_main.c:85-93" in pk[3]["cite"])
    # the load-bearing decomp body cites, verbatim in the emitted rows
    if DEC:
        m6 = open(os.path.join(DEC, "src/maps/map6_s04/map6_s04_2.c")
                  ).read().splitlines()
        cyb = open(os.path.join(
            DEC, "src/maps/common/characters/monster_cybil.c")
            ).read().splitlines()
        check("A8 the law's body cites are exact (441@:1997, 443@:2109, "
              "467@:2115, fn3's 467@:2199, the fight's 446@"
              "monster_cybil.c:449)",
              "Savegame_EventFlagSet(EventFlag_441)" in m6[1996] and
              "Savegame_EventFlagSet(EventFlag_443)" in m6[2108] and
              "Savegame_EventFlagSet(EventFlag_467)" in m6[2114] and
              "Savegame_EventFlagSet(EventFlag_467)" in m6[2198] and
              "Savegame_EventFlagSet(EventFlag_446)" in cyb[448])
        m4 = open(os.path.join(DEC, "src/maps/map4_s01/map4_s01_2.c")
                  ).read().splitlines()
        check("A9 AQRM's body cites are exact (fn0's 305@:767, fn1's "
              "306@:1071; fn1's msgs 95@:882/97@:978/98@:991/99@:1033)",
              "Savegame_EventFlagSet(EventFlag_305)" in m4[766] and
              "Savegame_EventFlagSet(EventFlag_306)" in m4[1070] and
              "Event_DisplayMapMsgWithAudio(95" in m4[881] and
              "Event_DisplayMapMsgWithAudio(97" in m4[977] and
              "Event_DisplayMapMsgWithAudio(98" in m4[990] and
              "Event_DisplayMapMsgWithAudio(99" in m4[1032])

    # ---------------- B. THE EMISSION SCOPE --------------------------
    print("B. the emission scope (the regression surface)")
    with_fu = sorted(n for n, d in drivers.items()
                     if any("followUp" in g for g in d.get("fnGroups", [])))
    check("B1 followUp rows exist ONLY on AQRM + PARK",
          with_fu == ["AQRM", "PARK"], "got %s" % with_fu)
    multi_event = sorted(
        n for n, d in drivers.items()
        if len(d.get("fnGroups") or []) > 1 and
        all(g.get("dispatch") == "event" for g in d["fnGroups"]))
    check("B2 the ONLY multi-fn all-event drivers are AQRM + PARK "
          "(the runtime W183 block is inert everywhere else)",
          multi_event == ["AQRM", "PARK"], "got %s" % multi_event)
    # the honest-msg pin: AQRM fn1's msgs + their audioCmds are IN the
    # data (never lost) but never fire in a wall-clock walk (layer D)
    aq_msgs = {(m["fnGroup"], m["msgIdx"]) for m in drivers["AQRM"]["msgs"]}
    check("B3 AQRM's msg census: fn0 carries 91; fn1 carries "
          "95/97/98/99 (the player-triggered content, present in the "
          "data, pinned NOT walked)",
          aq_msgs == {(0, 91), (1, 95), (1, 97), (1, 98), (1, 99)},
          "got %s" % sorted(aq_msgs))

    # ---------------- C. THE COMPILED TABLE --------------------------
    print("C. the compiled table (src/sh1_dms_dr_tab.h)")
    tab = open(TAB).read()
    follow_rows = re.findall(
        r"\{\s*(\d+)\s*,\s*(-?\d+)\s*,\s*(\d+)\s*,\s*0\s*\}\s*,"
        r"\s*/\* (\w+) fn group (\d+): (\w+) \*/", tab)
    got_rows = [(int(a), int(b), int(c), d) for a, b, c, d, _e, _f
                in follow_rows]
    want_rows = [(0, -1, 0, "AQRM"), (1, -1, 2, "AQRM"),
                 (0, 1, 0, "PARK"), (1, -1, 1, "PARK"),
                 (2, -1, 3, "PARK"), (3, -1, 4, "PARK")]
    check("C1 k_semCFollows carries the 6 honest rows "
          "(fnGroup,next,armCls,driver)", got_rows == want_rows,
          "got %s" % got_rows)
    idx = re.findall(r'\{ "(\w+)", k_semCDisp \+ \d+, \d+, '
                     r'k_semCFollows \+ (\d+), (\d+),', tab)
    bad = [(n, o, c) for n, o, c in idx
           if (n == "AQRM" and (o, c) != ("0", "2")) or
           (n == "PARK" and (o, c) != ("2", "4")) or
           (n not in ("AQRM", "PARK") and (o, c) != ("0", "0"))]
    check("C2 the index carries follow spans ONLY for AQRM (+0,2) and "
          "PARK (+2,4); every other driver +0,0 (inert)",
          not bad, "bad rows: %s" % bad[:6])
    # C3: the terminator arity == the Sh1SemCDriver struct's OWN member
    # count, DERIVED from the header (never a hand-pinned constant — the
    # W181 lesson applies to the gate itself: the #888 blood wave added
    # 3 pairs + the W183 follow pair; a pinned 39/41 would rot again).
    # The struct: the LAST "typedef struct {" before "} Sh1SemCDriver;".
    end = tab.find("} Sh1SemCDriver;")
    start = tab.rfind("typedef struct {", 0, end)
    members = [m for m in tab[start + len("typedef struct {"):end]
               .split(";") if m.strip()]
    term = re.search(r"\{ NULL, NULL, 0, NULL, 0,"
                     r"((?: NULL, 0,)+) \}", tab)
    term_els = (5 + 2 * len(re.findall(r"NULL, 0,", term.group(1)))
                if term else -1)
    check("C3 the terminator arity stays in lockstep with the struct "
          "(the %d-member Sh1SemCDriver — derived, never pinned — the "
          "W181 lesson)" % len(members),
          term is not None and term_els == len(members),
          "terminator %s elements vs struct %d members"
          % (term_els, len(members)))

    # ---------------- D. THE RUNTIME E2E -----------------------------
    print("D. the dump-walk E2E (the re-embedded room GLBs — the W162 "
          "law; the rooms that EMBED the drivers per the W93-D mapping — "
          "chara_voices_test.py:788's convention: ER0401 carries "
          "AQRM.DMS, APU0002 carries PARK.DMS; THRFF03 is the OPEN room "
          "and embeds no AQRM)")
    if no_e2e:
        print("  SKIP D (--no-e2e)")
    else:
        if not bin_:
            for c in (os.path.join(REPO, "fog_poc"),):
                if os.path.isfile(c):
                    bin_ = c
                    break
        if not glbs:
            # W162: prefer the tree's OWN re-embedded glbs_test/ (the
            # cp + glb_dms_embed.py --rooms ... product — the runtime
            # PREFERS the GLB-embedded driver table, so the E2E must run
            # on THIS tree's embed, not the shared corpus, which may be
            # an older schema vintage); --glb-dir/$W183_E2E_GLBS still
            # override; the shared corpus + the repo glbs_all are the
            # last-resort fallbacks
            for c in (os.environ.get("W183_E2E_GLBS", ""),
                      os.path.join(REPO, "glbs_test"),
                      "/home/z/my-project/repos/PoC/out/glbs_all",
                      os.path.join(REPO, "glbs_all")):
                if c and os.path.isdir(c):
                    glbs = c
                    break
            if glbs:
                print("  (the GLB dir: %s)" % glbs)
        if not bin_ or not os.path.isfile(bin_):
            print("  SKIP D (no built binary at %s — run make)"
                  % (bin_ or "fog_poc"))
        elif not glbs:
            print("  SKIP D (no GLB dir — run with --glb-dir or "
                  "$W183_E2E_GLBS)")
        else:
            def walk(room, dms, secs, env_extra=None):
                with tempfile.TemporaryDirectory() as td:
                    env = dict(os.environ, FOGPOC_STEPTRACE="1",
                               FOGPOC_CUTTRACE="1")
                    if env_extra:
                        env.update(env_extra)
                    r = subprocess.run(
                        [bin_, "--glb", os.path.join(glbs, room + ".glb"),
                         "--cutscene", "input/anim/%s.DMS" % dms,
                         "--audio-dump", os.path.join(td, "o.wav"),
                         "--audio-seconds", str(secs)],
                        capture_output=True, env=env, cwd=REPO,
                        timeout=secs * 6 + 120)
                    return (r.stderr or b"").decode("utf-8", "replace") + \
                           (r.stdout or b"").decode("utf-8", "replace")

            rooms_ok = all(os.path.isfile(os.path.join(
                glbs, r + ".glb")) for r in ("ER0401", "APU0002"))
            if not rooms_ok:
                print("  SKIP D (the room GLBs ER0401/APU0002 absent "
                      "from %s — the corpus build may still be running)"
                      % glbs)
            else:
                # D1: AQRM — the honest player-triggered end
                log = walk("ER0401", "AQRM", 75)
                check("D1a AQRM: fn0's msg 91 fires (msgIdx=91, the XA "
                      "audioIdx advancing — the pages' rows)",
                      "msg 91 start" in log and
                      re.search(r"msgIdx=91 audioIdx=[1-9]", log)
                      is not None)
                check("D1b AQRM: fn1's msgs 95/97/98/99 NEVER fire "
                      "(the player-triggered class — the engine waits "
                      "for the OBB touch + the action button)",
                      "msg 95 start" not in log and
                      "msg 97 start" not in log and
                      "msg 98 start" not in log and
                      "msg 99 start" not in log)
                check("D1c AQRM: the walk ends at fn group 0 with the "
                      "PLAYER-TRIGGERED print (the honest WHY — the "
                      "engine waits for the player's OBB touch + the "
                      "action button)",
                      "fn group 0 END — the flag chain ends here" in log
                      and "fn group 1 is PLAYER-TRIGGERED" in log and
                      "the dump walk never provides it" in log)
                check("D1d AQRM: the cutscene END fires (fn group 0's "
                      "default — the pre-W183 endpoint, unchanged)",
                      "the DEFAULT clause — the cutscene END" in log)
                check("D1e AQRM: the pre-W183 loud print is gone",
                      "never auto-follow" not in log)

                # D2: PARK — the flag-chained class now walks
                log = walk("APU0002", "PARK", 45)
                check("D2a PARK: fn group 0 END arms fn group 1 (the "
                      "MAP_EVENTS flag chain)",
                      "fn group 0 END: the engine ARMS fn group 1" in log
                      and "fn group 0 END — the flag-chained hand-off "
                      "to group 1 step 0" in log)
                fn1 = re.findall(r"step=(\d+) fn=1 timer=([0-9.]+)", log)
                check("D2b PARK: fn group 1 WALKS (its own steptrace "
                      "rows, the case-0 timer write 21.00)",
                      fn1 and any(t == "21.00" for _s, t in fn1),
                      "fn1 rows: %s" % fn1[:4])
                check("D2c PARK: fn group 1's three timer legs run "
                      "(21->68 / 69->80 / 81->95, map6_s04_2.c:2049/"
                      "2058/2072) and the walk's final timer is fn1's "
                      "last cap 95.00",
                      any(_s == "2" and float(t) > 67 for _s, t in fn1)
                      and any(_s == "4" and float(t) > 79 for _s, t in fn1)
                      and any(_s == "7" and t == "95.00"
                              for _s, t in fn1))
                check("D2d PARK: the chain ENDS at fn group 1 (the :85-93 "
                      "suppression — fn1's own 467 set)",
                      "fn group 1 END — the flag chain ends here" in log)
                check("D2e PARK: fn2's gameplay-gated print (the Cybil "
                      "fight's 446, monster_cybil.c:449)",
                      "fn group 2 is Tick-armed but its requiredFlag is "
                      "set OUTSIDE this walk" in log)
                check("D2f PARK: fn3's transient/autosave-restore print "
                      "(443@:2109 + 467@:2115 = fn3's arm row's own "
                      "completeFlag — NOT walked)",
                      "fn group 3 is Tick-armed and the walked chain "
                      "DOES set its requiredFlag" in log and
                      "events_main.c:85-93" in log)
                check("D2g PARK: fn2's msg 41 NEVER fires; the cutscene "
                      "END fires at fn1's default",
                      "msg 41 start" not in log and
                      "the DEFAULT clause — the cutscene END" in log)
                check("D2h PARK: the pre-W183 loud print is gone",
                      "never auto-follow" not in log)

                # D3: the regression walks (untouched drivers) — LAST12
                # is the sequential ending CHAIN: its full walk is 3559
                # ticks at the 2.0-vb finale cadence (~118 s of dump
                # time; the 150 s window covers it, measured)
                for room, dms, secs in (("ERFBFC", "NURSE1", 45),
                                        ("ER03FD", "LAST12", 150)):
                    if not os.path.isfile(os.path.join(glbs,
                                                       room + ".glb")):
                        print("      SKIP D3 %s (no %s in %s)"
                              % (dms, room, glbs))
                        continue
                    log = walk(room, dms, secs)
                    check("D3 %s@%s still completes with NO flag-chain "
                          "prints (the W183 block is inert outside the "
                          "multi-group event class)"
                          % (dms, room),
                          "the cutscene END" in log and
                          "flag chain" not in log and
                          "the engine ARMS fn group" not in log)

    print("\nw183_esplit_test: %d checks, %d FAILS" % (checks, len(fails)))
    if fails:
        for f in fails:
            print("  FAIL:", f)
        return 1
    print("w183_esplit_test: ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
