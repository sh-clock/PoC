#!/usr/bin/env python3
"""w179_endba_endbb_attribution_test.py — the W179 ENDBA/ENDBB
attribution gate (the C5b F1 / wave-w179 fix).

THE LAW (the decomp, map7_s03_3.c — THE LAW is the buffer selection,
Dms_HeaderFixOffsets + D_800F4806 = D_800ED230[i]'s index, the selector
Map_CutsceneObjectsUpdate samples through, map7_s03_3.c:5193-5244):
  * func_800E62CC is the LAST4 driver — its case 0 fixes FS_BUFFER_20
    (:6615), the LAST4.DMS func_800E514C case 56 queues at :6533 (and
    func_800E3390 case 8 at :5398). Its PLAYER SetStates 182/183/174/
    179/180/180/181 (:6621/:6656/:6712/:6760/:6791/:6820/:6831) are the
    SIX ending-B map anims 119/121/105/112/114/117 — LAST4's own rows.
    Its case-38 Fs_QueueStartRead(FILE_ANIM_ENDBA_DMS, FS_BUFFER_18)
    (:6903, the !EventFlag_449 leg) is only the NEXT scene's preload.
  * func_800E86BC is the ONE state machine that plays BOTH ending-B
    DMS files (event[10] -> func_800E3C48 case 0's !flag-449 leg,
    map_events.c:86-92 -> map7_s03_3.c:5577): the ENDBA.DMS windows
    are the D_800F4806=1 (FS_BUFFER_18) stretches — case 1 (the header
    fix :7689, D_800F4806=1 :7692) through case 3, and case 8
    (D_800F4806=1 again :7760) through case 11; the ENDBB.DMS window is
    the D_800F4806=0 (FS_BUFFER_20) stretch — case 4 (the header fix
    :7719, D_800F4806=0 :7721) through case 7. Its PLAYER SetStates:
    case 1's 176 (:7687) and case 8's 176 (:7764) fire in the ENDBA
    windows; case 4's 51 (:7729, USA+) fires in the ENDBB window.
  * So ENDBA's HERO plays ONLY status 106 (twice) and ENDBB's ONLY 93
    — the six ending-B map anims belong to the LAST4 room, where the
    engine plays them at the case bodies' own steps. (The C5b F1 claim
    that the ENDBA room runs func_800E62CC's timeline was the audit's
    open Q1; the buffer law resolves it the OTHER way. The port's WALK
    was already right — this gate keeps the DATA that way too: the
    ripper's one-step chain shift had keyed func_800E62CC's rows under
    ENDBA, the same class W116 fixed for ENDAA->LAST4.)

THIS GATE:
  1. tools/cutscene_anim_status.json — ENDBA = func_800E86BC with rows
     {106@0 (:7687 case 1), 106@161 (:7764 case 8)}; ENDBB = func_800E86BC
     with the one row {93@0 (:7729 case 4)}; the six statuses
     119/121/105/112/114/117 live under LAST4 (at 0/175/314/600/653/752/
     843 — func_800E62CC's own case steps) and NOWHERE under ENDBA/ENDBB.
  2. The compiled src/sh1_dms_dr_tab.h spans equal those rows.
  3. tools/driver_semantics.json — ENDBA's PLAYER states are the two 176s
     (steps 1/8), ENDBB's the 51 (step 4); the dmsIndexWrites hold the
     engine's own selector law (case 1/8 -> 1, case 4 -> 0).
  4. src/sh1_player_state_map.h — ENDBA {176->106, 52->52}, ENDBB
     {51->93, 52->52}: func_800E86BC's own set, split by the windows.
  5. E2E (when the binary + a room GLB are available): a headless
     ENDBA.DMS boot's HERO timeline is 106 (step 1), 93 (step 4), 106
     (step 8) — the interleaved one-machine walk — and a LAST4.DMS
     boot's timeline is the six ending-B map anims 119/121/105/112/
     114/114/117 at steps 0/5/11/19/25/29/31, func_800E62CC's own.

Usage: python3 tools/tests/w179_endba_endbb_attribution_test.py [BIN]
Env: ROOMS / ROOM_GLB (a room GLB for the E2E; ER02FC default candidates),
     SH1_DECOMP (the E2E's DMS search path helper).
Exit 0 PASS / 1 FAIL (the E2E alone may SKIP — the data gates 1-4 never).
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
ANIM = os.path.join(REPO, "tools", "cutscene_anim_status.json")
SEM = os.path.join(REPO, "tools", "driver_semantics.json")
DR_TAB = os.path.join(REPO, "src", "sh1_dms_dr_tab.h")
STATE_MAP = os.path.join(REPO, "src", "sh1_player_state_map.h")
DECOMP = os.environ.get("SH1_DECOMP",
                        "/home/z/my-project/repos/silent-hill-decomp")

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)
    return 0 if ok else 1


# ---------------- 1. the anim-status JSON ----------------
doc = json.load(open(ANIM))
endba, endbb, last4 = doc["ENDBA"], doc["ENDBB"], doc["LAST4"]

check("1a. ENDBA = func_800E86BC (the ENDBA.DMS windows' driver)",
      endba["driver"] == "func_800E86BC", endba["driver"])
check("1b. ENDBB = func_800E86BC", endbb["driver"] == "func_800E86BC",
      endbb["driver"])
check("1c. LAST4 = func_800E62CC (the FS_BUFFER_20 driver, :6615)",
      last4["driver"] == "func_800E62CC", last4["driver"])


def row_tuple(r):
    return (r["at"], r["state"], r["status"])


check("1d. ENDBA rows = the two ENDBA-window SetStates "
      "(176->106 @0 case 1 :7687, 176->106 @161 case 8 :7764)",
      [row_tuple(r) for r in endba["rows"]] ==
      [(0.0, 176, 106), (161.0, 176, 106)],
      "%s" % [row_tuple(r) for r in endba["rows"]])
check("1e. ENDBA rows cite func_800E86BC's own case bodies (:7687/:7764)",
      all(any((":7687" in c and "map7_s03_3.c" in c) or
              (":7764" in c and "map7_s03_3.c" in c)
              for c in r["cites"]) for r in endba["rows"]))
check("1f. ENDBB rows = the one ENDBB-window SetState (51->93 @0 case 4 "
      ":7729)",
      [row_tuple(r) for r in endbb["rows"]] == [(0.0, 51, 93)],
      "%s" % [row_tuple(r) for r in endbb["rows"]])
check("1g. ENDBB row cites :7729 (func_800E86BC, case 4)",
      any(":7729" in c and "map7_s03_3.c" in c
          for c in endbb["rows"][0]["cites"]))

# the six ending-B map anims: LAST4's own timeline, and nowhere else
SIX = [(0.0, 182, 119), (175.0, 183, 121), (314.0, 174, 105),
       (600.0, 179, 112), (653.0, 180, 114), (752.0, 180, 114),
       (843.0, 181, 117)]
check("1h. LAST4 rows = func_800E62CC's own timeline (the six anims at "
      "its case bodies' steps)",
      [row_tuple(r) for r in last4["rows"]] == SIX,
      "%s" % [row_tuple(r) for r in last4["rows"]])
# W179: the honest form of the no-duplicate claim — func_800E62CC's own
# SetState cites (its case bodies, map7_s03_3.c:6621-:6831) must be keyed
# under LAST4 and NOWHERE else (the bare status numbers legitimately
# recur across other maps' ANM files; the ATTRIBUTION is what is unique)
E62CC_SITES = ("map7_s03_3.c:6621", "map7_s03_3.c:6656",
               "map7_s03_3.c:6712", "map7_s03_3.c:6760",
               "map7_s03_3.c:6791", "map7_s03_3.c:6820",
               "map7_s03_3.c:6831")
leak = [n for n, cut in doc.items()
        if isinstance(cut, dict) and "rows" in cut and n != "LAST4"
        and any(site in c for r in cut["rows"] for c in r["cites"]
                for site in E62CC_SITES)]
check("1i. func_800E62CC's SetState cites appear under NO other cutscene "
      "(the ENDBA duplicate is gone)", not leak, "leak: %s" % leak)
check("1j. ENDBA's npcSetStates are empty (no NPC SetState in the "
      "ENDBA.DMS windows; case 8's 800E9490 is a despawn)",
      endba["npcSetStates"] == [])
check("1k. ENDBB's npcSetStates = case 4's NPC5 11 (:7732)",
      len(endbb["npcSetStates"]) == 1 and
      endbb["npcSetStates"][0]["state"] == 11 and
      endbb["npcSetStates"][0]["line"] == 7732)

# ---------------- 2. the compiled table spans ----------------
h = open(DR_TAB).read()
anims = [(int(a), int(b)) for a, b in re.findall(
    r"\{\s*(-?\d+),\s*(-?\d+)\s*\}",
    h[h.index("k_dmsTabAnims[] = {"):
      h.index("};", h.index("k_dmsTabAnims[] = {"))])]
files = {}
for m in re.finditer(r'\{\s*"([A-Z0-9_]+)",\s*(-?\d+),\s*(-?\d+),'
                     r'\s*(-?\d+),\s*(-?\d+),\s*([^,]+),'
                     r'\s*(-?\d+)\s*\}',
                     h[h.index("k_dmsTabFiles[] = {"):
                       h.index("};", h.index("k_dmsTabFiles[] = {"))]):
    files[m.group(1)] = (int(m.group(4)), int(m.group(5)))


def span(name):
    f, c = files[name]
    return anims[f:f + c]


def q12(v):
    return int(round(v * 4096.0))


check("2a. compiled ENDBA span = {106@0, 106@161Q12}",
      span("ENDBA") == [(0, 106), (q12(161.0), 106)],
      "%s" % (span("ENDBA"),))
check("2b. compiled ENDBB span = {93@0}",
      span("ENDBB") == [(0, 93)], "%s" % (span("ENDBB"),))
check("2c. compiled LAST4 span = the six anims at the engine's steps",
      span("LAST4") == [(q12(a), s) for a, _, s in SIX],
      "%s" % (span("LAST4"),))

# ---------------- 3. the driver semantics ----------------
sem = json.load(open(SEM))["drivers"]
for name in ("ENDBA", "ENDBB"):
    st = [(r["state"], r["step"]) for r in sem[name]["charaStates"]
          if r["target"] == "PLAYER"]
    if name == "ENDBA":
        want = [(176, 1), (176, 8)]
    else:
        want = [(51, 4)]
    check("3. %s's PLAYER states = func_800E86BC's %s" %
          (name, "ENDBA-window 176s (steps 1/8)" if name == "ENDBA"
           else "ENDBB-window 51 (step 4)"),
          st == want, "%s" % (st,))
enba_idx = {(r["step"], r["value"]) for r in sem["ENDBA"]["dmsIndexWrites"]}
endbb_idx = {(r["step"], r["value"]) for r in sem["ENDBB"]["dmsIndexWrites"]}
check("3c. the D_800F4806 selector law: ENDBA windows write 1 (cases 1/8), "
      "ENDBB writes 0 (case 4) — map7_s03_3.c:7692/:7760/:7721",
      (1, 1) in enba_idx and (8, 1) in enba_idx and
      {(4, 0)} == {(s, v) for s, v in endbb_idx if s == 4},
      "ENDBA %s ENDBB %s" % (sorted(enba_idx), sorted(endbb_idx)))

# ---------------- 4. the player state map ----------------
sm = open(STATE_MAP).read()


def state_rows(name):
    return sorted((int(m.group(1)), int(m.group(2))) for m in re.finditer(
        r'\{ "%s", 0, (\d+), (-?\d+), ' % name, sm))


check("4a. k_playerStateMap ENDBA = {52->52, 176->106}",
      state_rows("ENDBA") == [(52, 52), (176, 106)],
      "%s" % (state_rows("ENDBA"),))
check("4b. k_playerStateMap ENDBB = {51->93, 52->52}",
      state_rows("ENDBB") == [(51, 93), (52, 52)],
      "%s" % (state_rows("ENDBB"),))

# ---------------- 5. the E2E walk (may SKIP) ----------------
room = None
for cand in (os.environ.get("ROOM_GLB"),
             os.path.join(REPO, "glbs_all", "ER02FC.glb"),
             "/home/z/my-project/w103/scratch-g/glbs_all/ER02FC.glb"):
    if cand and os.path.isfile(cand):
        room = cand
        break
if not room or not os.path.isfile(BIN):
    print("[SKIP] 5. the E2E walk (no room GLB %s / binary %s) — the data "
          "gates 1-4 stand" % (room, BIN))
else:
    def walk(name, secs):
        env = dict(os.environ, FOGPOC_CUTTRACE="1", SH1_DECOMP=DECOMP)
        p = subprocess.run([BIN, "--glb", room, "--cutscene", name + ".DMS",
                            "--audio-dump", os.devnull, "--audio-seconds",
                            str(secs)], cwd=REPO, env=env,
                           capture_output=True, text=True, errors="replace",
                           timeout=280)
        out = (p.stdout or "") + (p.stderr or "")
        tl = [(int(m.group(1)), int(m.group(2))) for m in re.finditer(
            r"\[cuttrace\] step (-?\d+): the player's status (\d+)", out)]
        return p.returncode, tl

    rc, tl = walk("ENDBA", 60)
    # the trailing (-1, 52) is the END's Player_ControlUnfreeze(false) ->
    # the gameplay idle (func_800E86BC's default, map7_s03_3.c:7820)
    check("5a. the ENDBA boot walks the ONE machine interleaved: HERO "
          "106 (case 1) -> 93 (case 4, ENDBB window) -> 106 (case 8) -> "
          "the 52 idle at the END",
          rc == 0 and tl == [(1, 106), (4, 93), (8, 106), (-1, 52)],
          "%s" % (tl,))
    check("5b. no stale walk/idle in the ENDBA room (the six LAST4 anims "
          "never fire there — the engine's ENDBA windows carry only the "
          "176s)", not any(s in (119, 121, 105, 112, 114, 117)
                           for _, s in tl))
    rc, tl4 = walk("LAST4", 120)
    check("5c. the LAST4 boot fires the six ending-B map anims at the "
          "engine's steps (119@0/121@5/105@11/112@19/114@25/114@29/"
          "117@31; LAST4's default unfreezes nothing — the player keeps "
          "his cutscene animation, map7_s03_3.c:6923-6932)",
          rc == 0 and tl4 == [(0, 119), (5, 121), (11, 105), (19, 112),
                              (25, 114), (29, 114), (31, 117)],
          "%s" % (tl4,))

print("w179_endba_endbb_attribution_test: %s"
      % ("FAIL (%d)" % len(fails) if fails else "ALL PASS"))
sys.exit(1 if fails else 0)
