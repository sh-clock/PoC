#!/usr/bin/env python3
"""W158 — the dialogue audioCmd dispatch law (the page-finish fire).

THE BUG (the audit): the engine fires each page-finish audioCmd through
the SD_Call TASK switch — events_util.c:577 `SD_Call(audioCmds[*audioIdx])`,
the switch at sd_call.c:105-149. The walk's sem_fire_next instead called
sh1_audio_dialogue_xa_fire(id) DIRECTLY, treating every cmd as an XA id.
In-array cmds are XA ids by design, but the engine's u8 cursor reads
PAST the array end into adjacent .data (the read-past law), and those
raw words' task bytes can select real non-XA arms. Reachable divergent
fires (census below, step-order model — the walk's own model):

  CHRC     cursor 27 cmd 1     -> BranchCTRL case 1: Sd_AudioSystemSet(false) [mono]
  SIP      cursor 76 cmd 3072  -> Sd_LastSfxStop        (task byte 12)
  SIP      cursor 78 cmd 768   -> Sd_SetupBgmMidiChannels (task byte 3)
  HALLWAY  cursor 22 cmd 791   -> Sd_SetupBgmMidiChannels (task byte 3)
  HALLWAY  cursor 24 cmd 1861  -> Sd_SfxStopStep(1349)    (task byte 7)

All other reachable out-of-XA values land on engine no-op arms
(BranchCTRL's default / unlisted task bytes). The direct fire dropped
every divergent arm silently (after a supersede + failed bind).

THE FIX: sem_fire_next dispatches through sh1_audio_sd_call — the PoC's
verbatim SD_Call switch (sh1_audio.c), whose XA arm (bytes 16-22) reaches
the dialogue fire identically for every in-range cmd.

CHECKS
  A1  sem_fire_next calls sh1_audio_sd_call and never dialogue_xa_fire.
  A2  no other sh1_audio_dialogue_xa_fire( caller remains in sh1_dms.c.
  B1  the decomp SD_Call switch arms (live-read sd_call.c).
  B2  the PoC sh1_audio_sd_call switch arms == the decomp set.
  B3  BranchCTRL case 1 (mono) present in decomp + PoC branch_ctrl.
  C1  the corpus census: the reachable non-XA non-noop fire set is
      exactly the 5 documented fires (engine-arm mapping applied).
  C2  every other reachable out-of-XA in-window value maps to a no-op arm.
  C3  the AMUSE2/2B read-past tail (cursors 34-39) is exactly
      [0, 0, 16384, 0, 26624, 0], all no-op arms.
  INFO  fires past the 16-entry adjacent window (the documented bound —
      the engine reads further .data; the PoC skips the fire).

Env: POC_REPO (default: the repo root), SH1_DECOMP (default: ../decomp).
Exit 0 = all pass.
"""

import json
import os
import re
import sys
from collections import defaultdict

ROOT = os.environ.get("POC_REPO") or os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", ".."))
DECOMP = os.environ.get("SH1_DECOMP") or os.path.normpath(
    os.path.join(ROOT, "..", "decomp"))

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  ({detail})" if detail else ""))
    if not ok:
        fails.append(name)


def read(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


# ---------------------------------------------------------------- A: the walk
dms = read(os.path.join(ROOT, "src/sh1_dms.c"))
m = re.search(r"static void sem_fire_next\(.*?\n\}", dms, re.S)
body = m.group(0) if m else ""
check("A1 sem_fire_next dispatches via sh1_audio_sd_call",
      "sh1_audio_sd_call(" in body and "dialogue_xa_fire(" not in body,
      "events_util.c:577 SD_Call(audioCmds[*audioIdx])")
check("A2 no direct dialogue_xa_fire caller left in sh1_dms.c",
      "sh1_audio_dialogue_xa_fire(" not in dms)

# ------------------------------------------------------------- B: the switches
sd_def = read(os.path.join(DECOMP, "src/bodyprog/sound/sd_call.c"))
i = sd_def.index("void SD_Call(")
seg = sd_def[i:sd_def.index("void SD_BranchCTRL(")]
want = {0, 3, 4, 5, 6, 7, 8, 11, 12, 16, 17, 18, 19, 20, 21, 22}
check("B1 decomp SD_Call arms (sd_call.c:105-149)",
      set(int(x) for x in re.findall(r"case (\d+):", seg)) == want)

aud = read(os.path.join(ROOT, "src/sh1_audio.c"))
i = aud.index("void sh1_audio_sd_call(") if "void sh1_audio_sd_call(" in aud \
    else aud.index("sh1_audio_sd_call(")
seg2 = aud[i:i + 2600]
check("B2 PoC sh1_audio_sd_call arms == decomp",
      set(int(x) for x in re.findall(r"case (\d+):", seg2)) == want)

j = sd_def.index("void SD_BranchCTRL(")
bseg = sd_def[j:j + 2200]
check("B3a decomp BranchCTRL case 1 = Sd_AudioSystemSet(false) + default arm",
      re.search(r"case 1:[^}]*Sd_AudioSystemSet\(false\)", bseg, re.S) is not None
      and "default:" in bseg)
j2 = aud.index("sh1_audio_sd_branch_ctrl(int task)")
bseg2 = aud[j2:j2 + 2600]
check("B3b PoC branch_ctrl case 1 = system_set(0) (mono) + default arm",
      re.search(r"case 1:[^}]*sh1_audio_system_set\(0\)", bseg2, re.S) is not None
      and "default:" in bseg2)


# ---------------------------------------------------------------- C: census
def engine_arm(v):
    """sd_call.c:105-149 + SD_BranchCTRL (:194ff) — the arm a cmd selects."""
    b = (v >> 8) & 0xFF
    if b == 0:
        # BranchCTRL(task=v): real arms 1,2,3,4,16-23; else the default.
        return "branchctrl" if v in (1, 2, 3, 4, 16, 17, 18, 19, 20, 21, 22, 23) else "noop"
    if b in (3, 4):
        return "midi"
    if b in (5, 6):
        return "sfxplay"
    if b in (7, 8):
        return "sfxstop"
    if b in (11, 12):
        return "laststop"
    if 16 <= b <= 22:
        return "xa"
    return "noop"


sem = json.load(open(os.path.join(ROOT, "tools/driver_semantics.json")))
rows_by_fn = defaultdict(list)
for name, drv in sem["drivers"].items():
    for row in drv.get("msgs") or []:
        rows_by_fn[row.get("fn")].append((name, row))

divergent = []      # (driver, step, cursor, value, arm)
n_none = 0
tail = []
for fn, items in rows_by_fn.items():
    items.sort(key=lambda nm: nm[1].get("step", 0))
    cur = 0
    for name, row in items:
        full = (row.get("audioCmds") or []) + (row.get("audioAdjacent") or [])
        for _ in row.get("pages") or []:
            v = full[cur] if cur < len(full) else None
            if v is None:
                n_none += 1
            else:
                arm = engine_arm(v)
                if arm not in ("xa", "noop"):
                    divergent.append((name, row.get("step"), cur, v, arm))
                if fn == "func_800E3EF4" and cur >= 34:
                    tail.append(v)
            cur += 1

got = sorted((d, s, v, a) for d, s, _c, v, a in divergent)
want_div = sorted([
    ("CHRC", 17, 1, "branchctrl"),
    ("SIP", 29, 3072, "laststop"),
    ("SIP", 33, 768, "midi"),
    ("HALLWAY", 9, 791, "midi"),
    ("HALLWAY", 9, 1861, "sfxstop"),
])
check("C1 divergent reachable fires == the 5 documented (engine arms)",
      got == want_div, f"got {got}")
check("C2 AMUSE2/2B read-past tail cursors 34-39 == [0,0,16384,0,26624,0]",
      tail == [0, 0, 16384, 0, 26624, 0], f"got {tail}")
print(f"INFO fires past the 16-entry adjacent window (engine reads on; "
      f"PoC skips — the documented bound): {n_none}")

print("---")
if fails:
    print(f"{len(fails)} FAIL: {fails}")
    sys.exit(1)
print("ALL PASS — the dialogue audioCmd dispatch law (W158)")
