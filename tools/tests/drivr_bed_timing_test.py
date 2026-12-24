#!/usr/bin/env python3
"""Gate: DRIVR Sfx_Unk1656 periodic scrape uses DMS units (at=3.0, repeat.every=12.0), not real seconds.

Decomp truth (silent-hill-decomp):
  map7_s01_2.c:1682,1688,1694-1695 (MAP7_S01)
  map7_s02_2.c:2768,2774,2780-2781 (MAP7_S02)

g_Cutscene_Timer advances at Q12(10.0f) DMS units per real second (0..32), and
sh1_audio_cutscene_tick(t) receives timerQ12/4096.0 directly (sh1_main.c:455).
The old (at=0.3, every=1.2) fired 27 times across [0..32] (10x too fast) instead of
3 times (t=3.0, 15.0, 27.0).
"""
import json
import os
import sys

ROOT = os.environ.get("DRIVR_REPO", os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))
fails = []

def check(name, cond, detail=""):
    if cond:
        print(f"[PASS] {name}" + (f" — {detail}" if detail else ""))
    else:
        print(f"[FAIL] {name}" + (f" — {detail}" if detail else ""))
        fails.append(name)

def sim_fires(at, every, end=32.0, dt=1.0/30.0):
    # Mirror sh1_audio.c:4325-4332, 4783-4797
    nxt = at
    fires = []
    t = 0.0
    while t <= end + 1e-9:
        if t >= at and t >= nxt:
            while nxt <= t:
                nxt += every
            fires.append(round(t, 2))
        t += 10.0 * dt
    return fires

for rel in ("tools/cutscene_audio_table.json", "download/w106evidence/cutscene_audio_rows.json"):
    cs = json.load(open(os.path.join(ROOT, rel), encoding="utf-8"))["cutscenes"]
    for k in ("DRIVR@MAP7_S01", "DRIVR@MAP7_S02"):
        row = next(b for b in cs[k]["bed"] if b["sfxId"] == 1656)
        at = row["at"]
        every = row["repeat"]["every"]
        fires = sim_fires(at, every)
        check(f"{rel}: {k} 1656 at == 3.0", at == 3.0, f"got {at}")
        check(f"{rel}: {k} 1656 repeat.every == 12.0", every == 12.0, f"got {every}")
        check(f"{rel}: {k} 1656 fires 3 times in [0..32]", len(fires) == 3, f"got {len(fires)}: {fires[:6]}")

sys.exit(1 if fails else 0)
