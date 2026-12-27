#!/usr/bin/env python3
"""w156_alias_clears_test.py — W156-E: the fn-local alias form of
Chara_ModelCharaIdClear rides the slot-free sweep.

The extractor's charaClear pattern required the literal `&NPC_CHARA(n)`
target — the W134-A7 fn-local alias forms (`&cybilChara`, `cybilChara`,
`&dahliaChara`, `&lisaChara`, the storage-form `g_SysWork.npcs`) dropped
whole: SEVEN sites in FIVE drivers carried no charaClears row and the
walk never freed the slot at its step (the NPC chara stays bound past
the engine's own free — the spawn timeline's free event, spawn.c:128-140
`chara->model.charaId = Chara_None`):

  CAFE   step 48   &cybilChara   map0_s01_events.c:425
  CHRC   step 29   &dahliaChara  map2_s01_2.c:443
  CHRC   default   &dahliaChara  map2_s01_2.c:471
  AQSH1  default   cybilChara    map4_s01_2.c:635
  HSPTL3 default   g_SysWork.npcs  map3_s04_2.c:436
  HSPTL6 step 18   &lisaChara    map7_s00_2.c:248
  HSPTL6 default   &lisaChara    map7_s00_2.c:315

All seven resolve NPC0 through the same alias map the widened states run
(the `#define cybilChara NPC_CHARA(0)` macros + the storage form).

Gates:
  1. driver_semantics.json carries all 7 rows (step + npc 0 + cite).
  2. The compiled k_semCClears carries a row per site (the twin dedupe
     keeps CHRC/HSPTL6's default rows single).
  3. The DRIVERS entries' clears counts grew (CAFE 2 -> 3, CHRC 2 -> 4,
     AQSH1 0 -> 1, HSPTL3 0 -> 1, HSPTL6 0 -> 2).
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


EXPECT = [
    ("CAFE", 48, "map0_s01/map0_s01_events.c:425"),
    ("CHRC", 29, "map2_s01/map2_s01_2.c:443"),
    ("CHRC", -1, "map2_s01/map2_s01_2.c:471"),
    ("AQSH1", -1, "map4_s01/map4_s01_2.c:635"),
    ("HSPTL3", -1, "map3_s04/map3_s04_2.c:436"),
    ("HSPTL6", 18, "map7_s00/map7_s00_2.c:248"),
    ("HSPTL6", -1, "map7_s00/map7_s00_2.c:315"),
]

sem = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json")))

for drv, step, cite in EXPECT:
    rows = (sem["drivers"].get(drv) or {}).get("charaClears") or []
    hit = [r for r in rows if r.get("step") == step
           and cite in (r.get("cite") or "") and r.get("npc") == 0]
    check("1. %s step %d carries the alias clear (%s, npc 0)"
          % (drv, step, cite.split("/")[-1]), bool(hit),
          "rows=%s" % json.dumps(rows))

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


drv_rows = array_rows("k_semCDrivers")
clear_arr = array_rows("k_semCClears")
clear_of = {}
CLEAR_IDX = 18          # disp msgs states spawns spawns2 waits sfx timers
                        # ANIMTIMERS fades inc stepreset cross songChange
                        # rumbles jumps agates dmsreads clears (W181's
                        # songChange pair shifted it once; the #938
                        # animTimers family (the HERO anim-clock audit,
                        # W187) inserted after timers shifted it again —
                        # the same shift w156_drivr_dmsload's 46/47
                        # tracks)
for l in drv_rows:
    m = re.match(r'\{\s*"([A-Z0-9]+)",(.*)\},', l)
    if not m:
        continue
    f = m.group(2).split(",")
    ptr = f[2 * CLEAR_IDX].strip()
    cnt = int(f[2 * CLEAR_IDX + 1].strip())
    clear_of[m.group(1)] = (int(ptr.rsplit("+", 1)[1]), cnt)

# the entry's clears count = the NEW rows only (CAFE/CHRC/AQSH1/HSPTL3
# carried ZERO charaClears rows before W156-E — the bare-word pattern
# dropped every alias-form site; HSPTL6 likewise)
EXPECT_COUNT = {"CAFE": 1, "CHRC": 2, "AQSH1": 1, "HSPTL3": 1, "HSPTL6": 2}
for drv, cnt in EXPECT_COUNT.items():
    base, have = clear_of.get(drv, (0, -1))
    check("3. %s clears count %d (the entries field)" % (drv, cnt),
          have == cnt, "have=%d" % have)

for drv, step, cite in EXPECT:
    base, cnt = clear_of.get(drv, (0, -1))
    rows = clear_arr[base:base + cnt]
    # W160-F6 (the #805 rebase): the row gained the 4th field — the op
    # (int8: 0 = the plain clear, 1 = statusInc). The alias sites are all
    # plain clears, so the expected form is { step, 0, 0, 0 }.
    ok = any(re.match(r"\{\s*%d,\s*0,\s*0,\s*0\s*\}," % step, r)
             for r in rows)
    check("2. %s compiled k_semCClears carries { %d, 0, 0, 0 }"
          % (drv, step), ok, "slice=%s" % rows)

print("w156_alias_clears_test.py: %d ok, %d FAIL"
      % (len(EXPECT) * 2 + len(EXPECT_COUNT) - len(fails), len(fails)))
sys.exit(1 if fails else 0)
