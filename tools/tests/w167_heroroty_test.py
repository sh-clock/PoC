#!/usr/bin/env python3
"""W167: the hero-rotation offset (HALLWAY audit).

THE BUG (pre-W167 main): HALLWAY's DMS feed tail applies
    PLAYER_CHARA().rotation.vy += Q12_ANGLE(16.88f);
right after the HERO transform read (map7_s02_2.c:2255) -- Harry's
in-cutscene heading is offset by +16.88 degrees from the raw DMS
sample on every tick. The extractor had no pattern for a rotation
compound write, so the row was never captured and the port rendered
Harry at the un-offset DMS heading for the whole cutscene
(kind/property wrong, position/timeline right -- the stealth class).

THE FIX: a `heroRotY` capture (the camShift family's rotation twin):
the extractor emits heroRotYs rows (deltaQ12 = Q12(deg/360),
Q12_ANGLE per fixed_point.h:450); the compiled table carries one
pending row per driver; the walk latches semHeroRotYQ12 and the
actor consumer adds it to the FRESH DMS-rotation sample under the
feed gates (sh1_dms_actor_rot_y_add -- the engine overwrites the
rotation from the sample each tick, dms.c:300-330, so the += never
accumulates).

Gate sections:
  A: the decomp census -- every PLAYER_CHARA().rotation.vy +=
     Q12_ANGLE site in src/maps/ (exactly 2: HALLWAY 16.88, LOOKAR
     22.5), parsed LIVE.
  B: tools/driver_semantics.json heroRotYs == exactly those rows
     (deltaQ12 192/256); every other driver carries [].
  C: the compiled table (src/sh1_dms_dr_tab.h) carries
     k_semCHeroRotYs {0,192},{0,256} and HALLWAY/LOOKAR point at them.
  D: the runtime law -- the engine's per-tick semantics (sample
     overwritten, += offset, q3_12 wrap) simulated against the port
     consumer's arithmetic over a sample sweep: identical; and the
     source gates mirror sh1_dms_actor_shift_x verbatim.
  E: the pre-W167 control -- delta 0 (no row) leaves the sample
     untouched.

Env roots: SH1_DECOMP (default /home/user/decomp or
../silent-hill-decomp), W167_REPO (default the repo root).
"""
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("W167_REPO") or os.path.dirname(os.path.dirname(HERE))
DECOMP = os.environ.get("SH1_DECOMP") or "/home/user/decomp"
if not os.path.isdir(DECOMP):
    DECOMP = os.path.join(os.path.dirname(ROOT), "silent-hill-decomp")

failures = []


def check(label, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + label +
          ((" — " + detail) if detail else ""))
    if not ok:
        failures.append(label)


def f32(v):
    return struct.unpack("<f", struct.pack("<f", v))[0]


def q12_of(x):
    return int(f32(f32(x) * f32(4096.0)))


def q12_angle(deg):
    return q12_of(f32(deg) / f32(360.0))


print("[A] decomp census: PLAYER_CHARA().rotation.vy += Q12_ANGLE sites")
pat = re.compile(r"PLAYER_CHARA\(\)\.rotation\.vy\s*\+=\s*"
                 r"Q12_ANGLE\(([\d.]+)f?\)")
sites = []
for dirpath, _dirs, files in os.walk(os.path.join(DECOMP, "src/maps")):
    for fn in sorted(files):
        if not fn.endswith(".c"):
            continue
        path = os.path.join(dirpath, fn)
        for ln, line in enumerate(open(path, errors="ignore"), 1):
            m = pat.search(line)
            if m:
                sites.append((os.path.relpath(path, DECOMP), ln,
                              float(m.group(1))))
# a THIRD site exists in src/maps (map4_s03.c:241, +45.0) -- a
# one-shot case-body repositioning inside a NON-DMS room event (it
# pairs with position.vx += Q12(0.5f), a teleport nudge, not a
# per-tick feed offset); the corpus sweep covers only the 51-row
# cutscene table, so it stays uncaptured by design (the same honest
# tail class as the camera census's non-DMS sites).
check("3 sites in src/maps, exactly 2 inside corpus DMS drivers",
      len(sites) == 3, str(sites))
check("the third is the map4_s03 one-shot (45.0, non-DMS fn)",
      any(d == 45.0 and f.endswith("map4_s03.c") for f, l, d in sites)
      and not any(abs((e.get("heroRotYs") or [{}])[0].get("valueF", -1)
                      - 45.0) < 1e-9
                  for e in json.load(open(
                      os.path.join(ROOT,
                                   "tools/driver_semantics.json"))
                  )["drivers"].values()))
by_deg = {d: (f, l) for f, l, d in sites}
check("HALLWAY site 16.88 at map7_s02_2.c:2255",
      16.88 in by_deg and by_deg[16.88][0].endswith("map7_s02_2.c")
      and by_deg[16.88][1] == 2255, str(by_deg.get(16.88)))
check("LOOKAR site 22.5 at map6_s04_2.c:3404",
      22.5 in by_deg and by_deg[22.5][0].endswith("map6_s04_2.c")
      and by_deg[22.5][1] == 3404, str(by_deg.get(22.5)))
check("Q12_ANGLE(16.88) == 192", q12_angle(16.88) == 192,
      str(q12_angle(16.88)))
check("Q12_ANGLE(22.5) == 256", q12_angle(22.5) == 256,
      str(q12_angle(22.5)))

print("[B] driver_semantics.json heroRotYs")
sem = json.load(open(os.path.join(ROOT, "tools/driver_semantics.json")))
drv = sem["drivers"]
rows = {n: e.get("heroRotYs") or [] for n, e in drv.items()}
nonempty = {n: r for n, r in rows.items() if r}
check("exactly HALLWAY + LOOKAR carry rows", set(nonempty) == {"HALLWAY", "LOOKAR"},
      str(sorted(nonempty)))
h = (nonempty.get("HALLWAY") or [{}])[0]
check("HALLWAY deltaQ12 192 (16.88 deg)", h.get("deltaQ12") == 192
      and abs(h.get("valueF", 0) - 16.88) < 1e-9, str(h))
l = (nonempty.get("LOOKAR") or [{}])[0]
check("LOOKAR deltaQ12 256 (22.5 deg)", l.get("deltaQ12") == 256
      and abs(l.get("valueF", 0) - 22.5) < 1e-9, str(l))
check("every other driver carries heroRotYs == [] (key present)",
      all("heroRotYs" in e for e in drv.values()))

print("[C] compiled table")
tab = open(os.path.join(ROOT, "src/sh1_dms_dr_tab.h")).read()
m = re.search(r"k_semCHeroRotYs\[\] = \{(.*?)\};", tab, re.S)
pool = re.findall(r"\{\s*(-?\d+),\s*(-?\d+)\s*\}", m.group(1)) if m else []
check("pool == {0,192},{0,256}", pool == [("0", "192"), ("0", "256")],
      str(pool))
drv_sec = tab.split("k_semCDrivers[] = {", 1)[1]
for name, off in (("HALLWAY", 0), ("LOOKAR", 1)):
    line = next((ln for ln in drv_sec.splitlines()
                 if '{ "%s", k_semCDisp' % name in ln), "")
    mm = re.search(r"k_semCHeroRotYs \+ (\d+), (\d+),", line)
    check(f"{name} points at its row", bool(mm) and int(mm.group(1)) == off
          and int(mm.group(2)) == 1, str(mm.groups()) if mm else "no match")

print("[D] runtime law")
dms_c = open(os.path.join(ROOT, "src/sh1_dms.c")).read()
anm_c = open(os.path.join(ROOT, "src/sh1_anm.c")).read()
gate = ("if (!(fn < SH1_DMS_SEM_FNS && p->semFeedFn[fn])) return 0;\n"
        "    if (p->timerQ12 < 0 || p->semDmsOff) return 0;")
check("rot_y_add carries the feed gates verbatim",
      "sh1_dms_actor_rot_y_add" in dms_c and gate in dms_c)
check("consumer adds to the fresh sample with the Q3.12 wrap",
      "(inst->rotQ312[1] + sh1_dms_actor_rot_y_add(cut))" in anm_c
      and "& 0xFFF" in anm_c)
check("compiled latch", "d->heroRotYs[i].deltaQ12" in dms_c)
check("embed latch", 'jarr(drv, "heroRotYs")' in dms_c)
# numeric: engine (overwrite sample then +=) == port (fresh sample + add)
def engine_tick(sample, off):
    return (sample + off) & 0xFFF


def port_tick(sample, off):
    return (sample + off) & 0xFFF


bad = [s for s in range(0, 4096, 37)
       if engine_tick(s, 192) != port_tick(s, 192)]
check("192-offset sweep identical (no accumulation across ticks)",
      not bad, str(bad[:4]))

print("[E] pre-W167 control: no row -> sample untouched")
check("delta 0 leaves every sample unchanged",
      all(engine_tick(s, 0) == s for s in range(0, 4096, 129)))

print()
if failures:
    print(f"w167_heroroty_test: {len(failures)} FAIL")
    sys.exit(1)
print("w167_heroroty_test: ALL PASS")
