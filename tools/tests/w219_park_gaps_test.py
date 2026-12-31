#!/usr/bin/env python3
"""W219-A1 — THE PARK CUTSCENE GAPS gate.

Asserts the two W219-A1 landings (both re-verified against the decomp
first — the specs' premises corrected where the engine refuted them):

  GAP 1 (W214-V3 F1): PARK's 5th map-event fn func_800E2950 joins the
    corpus as PARK fnGroup 4 — via room_cutscene_table.json's 5th PARK
    row (the fn plays NO DMS: no Fs_QueueStartRead, no Dms_* read in its
    body map6_s04_2.c:2211-2291 — PR #1117's law, re-verified; the
    W214-V3 ":2405-2414 FS_BUFFER_14" cite was MapEvent_CutsceneCybilDeath's
    tail, fnGroup 2). Rows: the charaStates SetState NPC0 state 4
    (:2258), the awaitAnims NPC0 await (:2273), the k_semCNpcAnimLocks
    pair (lock :2263 / unlock :2268), the freeze/unfreeze
    k_playerControlCalls rows (:2219/:2279), the compiled spans
    (nGroups 5, states 10, awaits 1) + the eventArms eventParam-6 row.

  GAP 2 (W218-A3): PARK-2 CybilDeath's keyframe-gated PLAYER AnimLocks
    (cases 4/5, map6_s04_2.c:2349/:2359 -> :2351/:2361) as the NEW gate
    kind 2 — the same-breath step-ENTRY poll of the player keyframe the
    engine itself runs (the driver body BEFORE Player_Update, the W187
    tick order). The W218-A3 divergence reading ("Harry must FREEZE at
    kf 1282 until the case-6 Unlock"; "the engine re-fires per tick") is
    REFUTED by the engine: cases 3,4,5,6 all fall through in ONE breath
    (the port's own falls model: falls=1 at 3/4/5/6; driver_cadence.json
    PARK.2 logs steps {1,2,3,7,8} — 4/5/6 never dwell), so the case-6
    UNCONDITIONAL AnimUnlock (:2367) undoes any lock in the same tick,
    and the case-4/5 kf read is the PRE-cutscene anim's (the SetState's
    model write lands later in the tick). The rows model the engine's
    own breath exactly — lock-then-unlock in one sweep, net unlocked.

Legs:
  T1  room_cutscene_table.json — the 5th PARK row (eventParam 6, E444/445)
  T2  driver_semantics.json — fnGroups/driverFns 5, the fg4 rows
  T3  compiled sh1_dms_dr_tab.h — the spans + the fg4 rows + eventArms
  T4  sh1_dms.c k_semCNpcAnimLocks — the PARK pair
  T5  sh1_player_state_map.h — the 4 new k_playerControlCalls rows +
      the k_playerKfGates thresholds
  T6  the decomp sites themselves (skips with a note when SH1_DECOMP's
      path is absent — the same skip law the animstatus gate part B uses)

Run: SH1_DECOMP=/path/to/silent-hill-decomp python3 tools/tests/w219_park_gaps_test.py
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
TAB = os.path.join(ROOT, "src", "sh1_dms_dr_tab.h")
DMS = os.path.join(ROOT, "src", "sh1_dms.c")
PSM = os.path.join(ROOT, "src", "sh1_player_state_map.h")
SEM = os.path.join(ROOT, "tools", "driver_semantics.json")
CUT = os.path.join(ROOT, "tools", "room_cutscene_table.json")
DEC = os.environ.get("SH1_DECOMP", os.path.join(ROOT, "..", "silent-hill-decomp"))
ENG = os.path.join(DEC, "src", "maps", "map6_s04", "map6_s04_2.c")

fails, oks = [], []


def check(cond, msg):
    (oks if cond else fails).append(msg)
    print(("  ok  " if cond else "  FAIL ") + msg)


# ---- T1: the room cutscene table's 5th PARK row --------------------------
rows = [r for r in json.load(open(CUT))["overlays"]["MAP6_S04"]
        if r["dms"] == "PARK.DMS"]
r5 = [r for r in rows if r["driver"].endswith("func_800E2950")]
check(len(rows) == 5, "T1a MAP6_S04 carries 5 PARK.DMS rows (got %d)" % len(rows))
check(len(r5) == 1, "T1b the 5th row is func_800E2950")
if r5:
    t = r5[0]["trigger"]
    check(t["eventParam"] == 6 and t["requiredFlag"] == "EventFlag_444"
          and t["completeFlag"] == "EventFlag_445"
          and t["sysState"] == "SysState_EventCallback",
          "T1c the trigger is MAP_EVENTS[8] (eventParam 6, E444 -> E445, EventCallback)")
    check("PLAYS NO DMS" in t["condition"],
          "T1d the row documents the plays-no-DMS law honestly")

# ---- T2: driver_semantics.json — the fnGroup-4 rows -----------------------
d = json.load(open(SEM))["drivers"]["PARK"]
check(len(d["fnGroups"]) == 5 and len(d["driverFns"]) == 5,
      "T2a PARK has 5 fnGroups/driverFns (got %d/%d)"
      % (len(d["fnGroups"]), len(d["driverFns"])))
g4 = d["fnGroups"][4] if len(d["fnGroups"]) == 5 else {}
check(g4.get("fn") == "map6_s04_2.c:func_800E2950" and g4.get("dispatch") == "event",
      "T2b fnGroup 4 = func_800E2950, dispatch event")
check(g4.get("events") and g4["events"][0].get("eventParam") == 6,
      "T2c the group's event rides eventParam 6")
st = [r for r in d["charaStates"] if r["fnGroup"] == 4]
check(len(st) == 1 and st[0]["step"] == 0 and st[0]["state"] == 4
      and st[0]["target"] == "NPC0" and ":2258" in st[0]["cite"],
      "T2d charaStates: the {step 0, fg 4, NPC0, state 4, :2258} row")
aw = [r for r in d["awaitAnims"] if r["fnGroup"] == 4]
check(len(aw) == 1 and aw[0]["step"] == 3 and aw[0]["target"] == "NPC0"
      and ":2273" in aw[0]["cite"],
      "T2e awaitAnims: the {step 3, fg 4, NPC0, :2273} row")
wt = [r for r in d.get("waits", []) if r["fnGroup"] == 4]
check(len(wt) == 1 and wt[0]["step"] == 1 and wt[0]["secondsF"] == 1.0,
      "T2f waits: the case-1 1.0 s hold (:2264)")
npcss = [r for r in json.load(open(SEM))["npcSetState"]["drivers"]["PARK"]["rows"]
         if r["fnGroup"] == 4]
check(len(npcss) == 1 and npcss[0]["state"] == 4,
      "T2g npcSetState: the fg-4 NPC0 state-4 row")

# ---- T3: the compiled table ----------------------------------------------
tab = open(TAB).read()
m = re.search(r'\{ "PARK", (k_semCDisp \+ \d+), (\d+),.*?k_semCStates \+ (\d+), (\d+),'
              r'.*?k_semCAwaits \+ (\d+), (\d+),', tab)
check(bool(m) and m.group(2) == "5",
      "T3a the compiled PARK entry carries 5 fn groups")
check(bool(m) and m.group(4) == "10",
      "T3b the states span is 10 (was 9)")
check(bool(m) and m.group(6) == "1",
      "T3c the awaits span is 1 (was 0)")
check('{ 0, 4, 4, 0, "NPC0" }' in tab,
      "T3d the compiled SetState row {0, 4, 4, 0, NPC0}")
check('{ 3, 4, 0, 0, "NPC0" }' in tab,
      "T3e the compiled await row {3, 4, 0, 0, NPC0}")
# the eventArms row: { fnGroup, eventParam, requiredFlag, completeFlag,
# triggerType, activationType, mapPointIdx, transitionFlags } (the struct
# at the table's own head) — PARK needs eventParam 6 -> fnGroup 4 (E444/E445)
arm = re.search(r'\{ "PARK".*?k_semCEventArms \+ (\d+), (\d+),', tab)
pool = tab.split("static const Sh1SemCEventArm k_semCEventArms[] = {")[1]
pool = pool.split("};")[0]
erow = re.findall(r"\{ (\d+), (\d+), (-?\d+), (-?\d+), (\d+), (\d+), (\d+), (\d+) \}", pool)
arms_ok = False
if arm:
    off, n = int(arm.group(1)), int(arm.group(2))
    own = erow[off:off + n]
    arms_ok = any(int(a[0]) == 4 and int(a[1]) == 6 and int(a[2]) == 444
                  and int(a[3]) == 445 for a in own)
    check(len(own) == n,
          "T3f0 the PARK eventArms span parses (%d/%d rows)" % (len(own), n))
check(arms_ok, "T3f the eventArms row eventParam 6 -> fnGroup 4 (the E-SPLIT arm)")
check(sum(1 for a in erow if int(a[0]) == 4 and int(a[1]) == 6) == 1,
      "T3g exactly one fnGroup-4 eventParam-6 arm row in the pool")

# ---- T4: the NPC animlock pair in sh1_dms.c -------------------------------
dms = open(DMS).read()
check('{ "PARK",    1, 4, 1 }' in dms or '{ "PARK", 1, 4, 1 }' in dms,
      "T4a k_semCNpcAnimLocks carries {PARK, 1, 4, 1} (lock, :2263)")
check('{ "PARK",    2, 4, 0 }' in dms or '{ "PARK", 2, 4, 0 }' in dms,
      "T4b k_semCNpcAnimLocks carries {PARK, 2, 4, 0} (unlock, :2268)")
check("a REMAIN" not in dms.split("k_semCNpcAnimLocks")[0].split("W206:")[-1],
      "T4c the stale W206 'REMAIN' note is rewritten")

# ---- T5: the player-table rows -------------------------------------------
h = open(PSM).read()
rowsc = re.findall(
    r'\{ "(\w+)", (\d+), (-?\d+), (\d), (\d) \},\s*/\* (\S+) \*/', h)
new = {(r[0], int(r[1]), int(r[2]), int(r[3]), int(r[4])) for r in rowsc}
for want, cite in ((("PARK", 2, 4, 4, 2), "2351"),
                   (("PARK", 2, 5, 4, 2), "2361"),
                   (("PARK", 4, 0, 0, 0), None),
                   (("PARK", 4, -1, 2, 0), None)):
    row = [r for r in rowsc if (r[0], int(r[1]), int(r[2]), int(r[3]), int(r[4])) == want]
    check(bool(row) and (cite is None or cite in row[0][5]),
          "T5 %s row present%s" % (want, " @" + cite if cite else ""))
kfg = re.findall(r'\{ "(\w+)", (\d+), (\d+), (\d+) \},\s*/\* (\S+) \*/',
                 h.split("k_playerKfGates[]")[1].split("};")[0])
check(sorted((r[0], int(r[1]), int(r[2]), int(r[3])) for r in kfg)
      == [("PARK", 2, 4, 1282), ("PARK", 2, 5, 1282)],
      "T5e k_playerKfGates = the two kf-1282 thresholds")
check("gate == 1 && (r->kind == 4 || r->kind == 5)" in dms
      and "sem_player_kf_gate_pass(r)" in dms,
      "T5f the walk fires gate 2 at the step entry (sem_player_kf_gate_pass)")
check("r->gate != 1 ||" in dms,
      "T5g the W190 leave fire stays the gate-1 class only")

# ---- T6: the engine sites themselves --------------------------------------
if os.path.exists(ENG):
    lines = open(ENG, errors="replace").read().split("\n")
    sites = {2258: "CharaAnimCmd_SetState, &NPC_CHARA(0), 4",
             2263: "CharaAnimCmd_AnimLock, &NPC_CHARA(0)",
             2268: "CharaAnimCmd_AnimUnlock, &NPC_CHARA(0)",
             2273: "CharaAnimCmd_AwaitAnimEnd, &NPC_CHARA(0)",
             2349: "keyframeIdx > 1282",
             2351: "CharaAnimCmd_AnimLock, player",
             2359: "keyframeIdx > 1282",
             2361: "CharaAnimCmd_AnimLock, player",
             2367: "CharaAnimCmd_AnimUnlock, &PLAYER_CHARA()"}
    bad = ["%d: %s" % (n, s) for n, s in sites.items() if s not in lines[n - 1]]
    check(not bad, "T6 the 9 engine sites sit on their cited lines (bad: %s)"
          % (bad or "none"))
else:
    print("  SKIP T6 — no decomp at %s (set SH1_DECOMP)" % DEC)

print()
if fails:
    print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL PASS — the PARK gaps are closed (W219-A1)")
