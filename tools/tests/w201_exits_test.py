#!/usr/bin/env python3
"""w201_exits_test.py — W201-EXITS: the `steps != N` flagwrite STEP-EXIT TAIL,
pinned against the engine's own tick law.

THE LAW (re-derived live, every cite re-read this session):

  The case body's own tail:
      <hold call>;
      if (g_SysWork.sysStateSteps[0] != N) { Savegame_EventFlagSet(flag); }
  — the hold call (Event_WaitTimer / Event_DisplayMapMsgWithAudio) is what
  ADVANCES the step on its expiry/completion tick, BEFORE the tail's own
  `!= N` test runs:
    - Event_WaitTimer (events_util.c:88-95): the delay < stepData[1] gate
      fires Event_SysStateStepIncrement FIRST, the case body continues into
      the tail with the counter ALREADY moved (steps[0] == N+1).
    - Event_DisplayMapMsg (events_util.c:185-198): the mapMsgState <= Idle
      early-return holds; the completion tick increments FIRST (the !has
      Selection branch :193-194), then the tail runs.
  So the `!= N` test is TRUE exactly on the tick the step is LEFT, and the
  flag write lands on THAT tick — never at the case's entry, never while the
  hold re-runs the body.

THE TWO SITES (the whole decomp's census for the form — verified by grep):
  - UFO5 case 9  (func_800D0500, map6_s02_2.c:500-506): Event_WaitTimer
    (Q12(2.5f), false); if (steps[0] != 9) { Set(EventFlag_412); } — the
    W199b PR's KNOWN RESIDUAL: the port fired 412 at ENTRY (the wrong tick)
    before this fix.
  - PARK fn2 case 7 (func_800E3244, map6_s04_2.c:2370-2378): Event_
    DisplayMapMsg(false, 41, ...) + CutsceneTimerAdvance; if (steps[0]
    != 7) { Set(EventFlag_463); } — behind the msg-41 completion gate.

THE PORT (this PR):
  - the extractor's at_exit law (tools/gen_driver_semantics.py) marks the
    two flagWrite rows atExit=1;
  - the compiler (tools/gen_cutscene_drivers.py) emits them as k_semCExits
    kind-3 rows (target = "set"/"clear", id = the flag);
  - the walk (src/sh1_dms.c sem_leave_step) fires kind 3 on the LEAVING
    tick and sem_flagwrite_fire_group's entry fire skips them
    (sem_exit_call(p, step, 3, flag, op) — the row is the exit family's).
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
DECOMP = os.environ.get("SH1_DECOMP",
                        "/home/z/my-project/repos/silent-hill-decomp")

fails = []


def check(name, ok, detail=""):
    print("%s %-72s %s" % ("ok  " if ok else "FAIL", name,
                          ("— " + detail) if detail else ""))
    if not ok:
        fails.append(name)


def decomp_read(path, lo, hi):
    p = os.path.join(DECOMP, path)
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8", errors="ignore") as f:
        return f.readlines()[lo - 1:hi]


def main():
    print("A. the engine law (the decomp, read live)")
    have = decomp_read("src/maps/map6_s02/map6_s02_2.c", 500, 507)
    if have:
        body = "".join(have)
        check("A1 UFO5 case 9: WaitTimer(2.5) then the `!= 9` 412 tail",
              "Event_WaitTimer(Q12(2.5f), false)" in body and
              "sysStateSteps[0] != 9" in body and
              "Savegame_EventFlagSet(EventFlag_412)" in body,
              "map6_s02_2.c:500-507")
    else:
        check("A1 (decomp present)", False, "no decomp")

    have = decomp_read("src/maps/map6_s04/map6_s04_2.c", 2370, 2379)
    if have:
        body = "".join(have)
        check("A2 PARK fn2 case 7: msg 41 then the `!= 7` 463 tail",
              "Event_DisplayMapMsg(false, 41" in body and
              "sysStateSteps[0] != 7" in body and
              "Savegame_EventFlagSet(EventFlag_463)" in body,
              "map6_s04_2.c:2370-2378")
    else:
        check("A2 (decomp present)", False, "no decomp")

    have = decomp_read("src/bodyprog/events/events_util.c", 88, 96)
    if have:
        body = "".join(have)
        check("A3 Event_WaitTimer increments FIRST (the expiry tick)",
              "Event_SysStateStepIncrement(incSubStep)" in body and
              "delay < g_SysWork.sysStateStepData[1]" in body,
              "events_util.c:88-95")
    else:
        check("A3 (decomp present)", False, "no decomp")

    have = decomp_read("src/bodyprog/events/events_util.c", 185, 199)
    if have:
        body = "".join(have)
        check("A4 Event_DisplayMapMsg: Idle holds, else increments FIRST",
              "mapMsgState <= MapMsgState_Idle" in body and
              "Event_SysStateStepIncrement(incSubStep)" in body,
              "events_util.c:185-198")
    else:
        check("A4 (decomp present)", False, "no decomp")

    # the corpus-wide census: the `steps[0] != N` + flagwrite tail form
    if os.path.isdir(os.path.join(DECOMP, "src", "maps")):
        hits = []
        for root, _dirs, files in os.walk(os.path.join(DECOMP, "src", "maps")):
            for fn in files:
                if not fn.endswith(".c"):
                    continue
                p = os.path.join(root, fn)
                try:
                    with open(p, encoding="utf-8", errors="ignore") as f:
                        lines = f.readlines()
                except OSError:
                    continue
                for i, ln in enumerate(lines):
                    if "sysStateSteps[0] != " not in ln:
                        continue
                    window = "".join(lines[i:i + 5])
                    if "Savegame_EventFlagSet(" in window or \
                       "Savegame_EventFlagClear(" in window:
                        rel = os.path.relpath(p, DECOMP)
                        hits.append("%s:%d" % (rel, i + 1))
        # the corpus-wide census: FOUR raw `steps[0] != N` + flagwrite
        # sites exist; only the TWO tail-form sites (a holding call in
        # the SAME case body precedes the write) carry the exit law —
        # map7_s03_3.c:6259's LAST3 case-21 576 Clear is the ALWAYS-TRUE
        # entry guard (the fall-through chain can never run case 21 with
        # steps==18; the write fires at case 21's first tick — extracted
        # as a normal guarded flagWrite row, engine-correct), and
        # map3_s05.c:898's M3S05_CabinetPushed tail is a MAP EVENT (the
        # cabinet push, outside the 44-driver corpus — the W197 record's
        # unreachable class).
        want_all = sorted(["src/maps/map3_s05/map3_s05.c:898",
                           "src/maps/map6_s02/map6_s02_2.c:503",
                           "src/maps/map6_s04/map6_s04_2.c:2374",
                           "src/maps/map7_s03/map7_s03_3.c:6257"])
        check("A5 the whole-decomp census: the four `!= N` sites (2 tails "
              "+ the entry-guard + the map-event)",
              sorted(hits) == want_all, "got %s" % sorted(hits))

    print("B. the extracted rows (driver_semantics.json)")
    j = json.load(open(os.path.join(REPO, "tools",
                                   "driver_semantics.json")))
    drivers = j["drivers"]
    ex = []
    for name, dv in drivers.items():
        for r in (dv.get("flagWrites") or []):
            if r.get("atExit"):
                ex.append((name, r.get("step"), r.get("flag"),
                           r.get("op")))
    check("B1 exactly the two atExit flagWrite rows",
          sorted(ex) == sorted([("UFO5", 9, "EventFlag_412", "set"),
                                ("PARK", 7, "EventFlag_463", "set")]),
          "got %s" % sorted(ex))

    print("C. the compiled table (src/sh1_dms_dr_tab.h)")
    tab = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"),
               encoding="utf-8", errors="ignore").read()
    rows = re.findall(r'\{ "(\w+)", \d+, (\d+), (3), (\d+), "(\w*)" \},'
                      r'\s*/\* (\S+):(\d+) \*/', tab)
    got = [(r[0], int(r[1]), int(r[3]), r[4], r[5] + ":" + r[6]) for r in rows]
    want = sorted([("UFO5", 9, 412, "set", "map6_s02_2.c:505"),
                   ("PARK", 7, 463, "set", "map6_s04_2.c:2376")],
                  key=lambda t: (t[0], t[1]))
    got_k = sorted([(g[0], g[1], g[2], g[3]) for g in got],
                   key=lambda t: (t[0], t[1]))
    want_k = sorted([(w[0], w[1], w[2], w[3]) for w in want],
                    key=lambda t: (t[0], t[1]))
    check("C1 the two kind-3 k_semCExits rows (name, step, flag, op)",
          got_k == want_k, "got %s" % got_k)

    print("D. the walk law (src/sh1_dms.c)")
    src = open(os.path.join(REPO, "src", "sh1_dms.c"),
               encoding="utf-8", errors="ignore").read()
    i3 = src.find("x->kind == 3")
    j3 = src.find("sh1x_event_flag_set(x->id)", i3 if i3 >= 0 else 0)
    j4 = src.find("sh1x_event_flag_clear(x->id)", i3 if i3 >= 0 else 0)
    # the kind-3 branch lives inside sem_leave_step, both fire forms in
    # its body (the op split), within one screen of the marker
    f_start = src.rfind("sem_leave_step", 0, i3 if i3 >= 0 else 0)
    check("D1 sem_leave_step's kind-3 fire (the leaving tick)",
          i3 >= 0 and f_start >= 0 and
          0 < j3 < i3 + 2000 and 0 < j4 < i3 + 2000,
          "kind-3 at %d, set at %d, clear at %d, fn at %d"
          % (i3, j3, j4, f_start))
    check("D2 the entry fire skips the exit rows (sem_exit_call kind 3)",
          re.search(r"sem_flagwrite_fire_group[^{]*(?s:.{0,2200}?)"
                    r"sem_exit_call\(p, step, 3, r->flagIdx,", src) is not None,
          "the guard in sem_flagwrite_fire_group")
    check("D3 the kind-3 doc (the target carries the op)",
          '3 = Savegame_EventFlag Set/Clear of flag id' in src or
          '3 = Savegame_EventFlag Set/Clear of flag id' in tab,
          "the table's family comment")

    print("=" * 64)
    if fails:
        print("w201_exits_test.py: %d FAIL — %s" % (len(fails), fails))
        sys.exit(1)
    print("w201_exits_test.py: ALL PASS")


if __name__ == "__main__":
    main()
