#!/usr/bin/env python3
"""w156_fade_dedupe_test.py — W156-B: the fades dedupe key carries cmd+fadeType.

The compiled-table fade dedupe key was (fnGroup, step, fadeOut,
fadeTimestepF, timerGuardQ12) — it omitted `cmd` and `fadeType`, so every
driver whose default clause fires the canonical END fade PAIR
(`Event_ScreenFadeCmd(ScreenFadeCmd_Start, false, 0, Q12(0.0f), false)` —
the screen fade-in — followed by
`Event_ScreenFadeCmd(ScreenFadeCmd_Start, false, 2, Q12(0.0f), false)` —
the cinematic-border reshow; e.g. DRIVR map7_s01_2.c:1744-1745,
CAFE map0_s01_events.c:457-458, OPEN map0_s00_2.c:207/217) collapsed to
ONE compiled row and the border-reshow row was lost.  The JSON always
carried both rows (the extractor is faithful); only the generator's
dedupe dropped them.

W156-B also fixes the extractor's fadeType parse: the bool literal form
(`ScreenFadeCmd_Auto, true, false, Q12(0.0f), false` — NURSE2
map7_s01_2.c:496/:516/:548, map7_s02_2.c:631/:683) parsed as None; it is
e_ScreenFadeType 0/1.

Gates:
  1. driver_semantics.json: no fade row carries a null fadeType.
  2. For every victim driver below, its compiled k_semCFades slice
     (the k_semCDrivers entry's fades ptr/count) contains BOTH the
     type-0 and the type-2 Start row at step -1.
  3. The bool-literal rows parse: NURSE2's case-17 fade type == 0.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))

fails = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + ((" — " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name)


# the victims: (driver, fnGroup) pairs whose default Start(0,2,0) row was
# deduped away (the corpus scan of driver_semantics.json fades grouped by
# (fnGroup, step, fadeOut, timestep, guard) with >1 distinct (cmd, type))
VICTIMS = [
    ("AQRM", 0), ("AQRM", 1), ("CAFE", 0), ("CHRC", 0), ("DRIVR", 0),
    ("HP1F03", 0), ("HSPTL2", 0), ("HSPTL5", 0), ("HSPTL6", 0),
    ("LOCKER", 0), ("PARK", 1), ("SIP", 0), ("SQSU", 0),
]

sem = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json")))
nulls = [r["cite"] for d in sem["drivers"].values()
         for r in (d.get("fades") or []) if r.get("fadeType") is None]
check("1. no null fadeTypes in the JSON", not nulls, str(nulls))

n17 = [r for r in sem["drivers"]["NURSE2"]["fades"]
       if r.get("step") == 17 and r.get("overlay") == "MAP7_S01"]
check("3. NURSE2 case-17 (map7_s01) fadeType parses as 0",
      n17 and n17[0].get("fadeType") == 0,
      json.dumps(n17))

tab = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h")).read()
lines = tab.split("\n")


def array_rows(name):
    start = None
    for i, l in enumerate(lines):
        if re.match(r"static const \w+ %s\[\]\s*=" % re.escape(name), l):
            start = i + 1
            break
    out = []
    i = start
    while i < len(lines):
        l = lines[i].strip()
        if l.startswith("};"):
            break
        if l and not l.startswith("//") and not l.startswith("/*"):
            out.append(l)
        i += 1
    return out


def array_base(name):
    for i, l in enumerate(lines):
        if re.match(r"static const \w+ %s\[\]\s*=" % re.escape(name), l):
            j = i + 1
            row = 0
            while j < len(lines):
                t = lines[j].strip()
                if t.startswith("};"):
                    break
                if t and not t.startswith("//") and not t.startswith("/*"):
                    row += 1
                j += 1
    return None


# the driver -> fades (ptr, count) map, from the k_semCDrivers entries
# W231 repair: the Sh1SemCDriver struct gained three families after this
# gate was written (charaArms after states; animTimers + timerMaxes
# after timers — sh1_dms_dr_tab.h:7152), so `fades` is now the 12th
# family (index 11), not the 9th (8): the old index read the k_semCTimers
# (ptr, count) columns, and the driver_fades() slices came back empty or
# pointing at the WRONG pool rows (10/15 checks failing on main).
FADE_IDX = 11           # families: disp msgs states charaArms spawns
                        # spawns2 waits sfx timers animTimers timerMaxes
                        # fades ...
drv_rows = array_rows("k_semCDrivers")
fades_arr = array_rows("k_semCFades")
fade_ptr_of = {}
for l in drv_rows:
    m = re.match(r'\{\s*"([A-Z0-9]+)",(.*)\},', l)
    if not m:
        continue
    f = m.group(2).split(",")
    ptr = f[2 * FADE_IDX].strip()
    cnt = int(f[2 * FADE_IDX + 1].strip())
    fade_ptr_of[m.group(1)] = (int(ptr.rsplit("+", 1)[1]), cnt)


def driver_fades(name):
    base, cnt = fade_ptr_of[name]
    return fades_arr[base:base + cnt]


for drv, fg in VICTIMS:
    jrows = [r for r in sem["drivers"][drv]["fades"]
             if r.get("step") == -1 and r.get("fnGroup") == fg]
    rows = driver_fades(drv)
    missing = []
    for jr in jrows:
        cmd = {"ScreenFadeCmd_Start": 0, "ScreenFadeCmd_Wait": 1,
               "ScreenFadeCmd_Auto": 2}.get(jr.get("cmd"), 0)
        pat = (r'\{\s*-1,\s*%d,\s*%d,\s*%d,\s*%d,\s*%s,\s*%d,\s*-1\s*\},'
               % (fg, 1 if jr.get("fadeOut") else 0, cmd,
                  int(jr.get("fadeType") or 0),
                  re.escape("%g" % (jr.get("fadeTimestepF") or 0.0)),
                  int(jr.get("fadeTimestepQ12") or 0)))
        if not any(re.match(pat, r) for r in rows):
            missing.append((jr.get("cmd"), jr.get("fadeType")))
    check("2. %s fg%d default carries every JSON fade row (%s)"
          % (drv, fg,
             "+".join("%s/t%s" % (r.get("cmd")[-4:], r.get("fadeType"))
                      for r in jrows)),
          not missing, "missing=%s slice=%s" % (missing, rows))

print("w156_fade_dedupe_test.py: %d ok, %d FAIL"
      % (len(VICTIMS) + 2 - len(fails), len(fails)))
sys.exit(1 if fails else 0)
