#!/usr/bin/env python3
"""w190_animlock_test.py — W190 AnimLock-family gate.

THE LAW (the owner's named HERO bug — "HERO animations playing default
walking animations" / the pose-holds the engine runs and the port never
modeled):
  Event_CharaAnimCmdExecute(CharaAnimCmd_AnimLock/AnimUnlock,
  &PLAYER_CHARA(), ...) (events_util.c:135-155) -> Player_AnimLock/
  Unlock (player.c:636-649) -> Player_AnimFlagsClear/Set(
  AnimFlag_Unlocked) on BOTH models (player.h:523-538) ->
  Anim_TimestepGet returns Q12(0) (anim.c:17-29): the anim HOLDS ITS
  POSE (bones still update under Visible — anim.c:267/:332/:387/:451).
  Player_ControlUnfreeze ALSO unlocks (player.c:361, the shared tail);
  CharaAnimCmd_AnimReset runs playerAnimUnlock() BEFORE the reset
  (events_util.c:157-166).

CHECKS:
  T1  the table's 20 PLAYER kind-4/5 rows (the generator's literal-
      &PLAYER_CHARA() scan; the PARK-2 pointer-variable pair stays out
      until its per-tick kf poll lands)
  T2  the three recorded gate=1 rows on kinds 0-3 (OPEN's skip-steered
      default pair + UFO5 fn0's else-branch unfreeze — recorded,
      entry-fire law unchanged) + HIDDEN1 case 6's gate=1 lock
  T3  the generator's --check (the JSON + header regeneration parity)
  P1  the POSE-HOLD A/B law at runtime (needs the harness built): the
      HSPTL2 walk — step 2's lock row fires; the msg-hold window at
      step 4 carries uniq==1 keyframes (the anim FROZEN — the pristine
      tree runs 23 there, the W190 A/B evidence); the step-5 unlock
      resumes the advance (step 6 uniq>1)
  P2  HIDDEN1's GATED fire: step 6 runs FREE through its 60-tick wait
      (uniq>1 — the engine locks only at the decay crossing, NOT at
      the step entry), the crossing fires the lock (the trace line),
      step 7 holds uniq==1; the END's unlock fires BEFORE the unfreeze
      (the :2047/:2048 order)

Run: SH1_DECOMP=... python3 tools/tests/w190_animlock_test.py [BIN]
  BIN: the built w190_animlock_pose_harness (the pose checks skip with
  a notice when absent).
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
TAB = os.path.join(ROOT, "src", "sh1_player_state_map.h")
GEN = os.path.join(ROOT, "tools", "gen_player_state_map.py")
HARNESS_BIN = sys.argv[1] if len(sys.argv) > 1 else ""
ANIM = os.environ.get("SH1_ASSETS_ANIM",
                      os.path.join(ROOT, "input", "anim"))
HERO = os.environ.get("W190_HERO_GLB", os.path.join(ROOT, "glbs_chara", "HERO.glb"))
HOST = os.environ.get("W190_HOST_GLB", "")

fails, oks = [], []


def check(cond, msg):
    (oks if cond else fails).append(msg)
    print(("  ok  " if cond else "  FAIL ") + msg)


# ---- T1: the 20 PLAYER kind-4/5 rows -------------------------------------
rows = re.findall(
    r'\{ "(\w+)", (\d+), (-?\d+), (\d), (\d) \},\s*/\* (\S+) \*/', open(TAB).read())
lock = [r for r in rows if r[3] in ("4", "5")]
# W219-A1: 20 -> 22 -- PARK-2 CybilDeath's keyframe-gated case-4/5 pair
# joins as the gate=2 class (the entry keyframe poll).
check(len(lock) == 22, "T1a the 22 PLAYER kind-4/5 rows (got %d)" % len(lock))
WANT_FIXED = {
    ("AQSH1", 0, 28, 5, 0), ("CAFE", 0, 3, 4, 0), ("CAFE", 0, 5, 5, 0),
    ("ENDC", 0, 0, 5, 0), ("GARAGE1", 0, 12, 4, 0), ("GARAGE1", 0, 13, 5, 0),
    ("HIDDEN1", 0, 6, 4, 1), ("HIDDEN1", 0, -1, 5, 0), ("HSPTL2", 0, 2, 4, 0),
    ("HSPTL2", 0, 5, 5, 0), ("HSPTL2", 0, -1, 5, 0), ("HSPTL4", 0, 1, 4, 0),
    ("HSPTL4", 0, 3, 5, 0), ("HSPTL4", 0, -1, 5, 0), ("PARK", 2, 4, 4, 2),
    ("PARK", 2, 5, 4, 2), ("PARK", 2, 6, 5, 0),
    ("POOL1", 0, 1, 4, 0), ("POOL1", 0, 2, 5, 0), ("SQSU", 0, 0, 4, 0),
    ("SQSU", 0, 2, 5, 0), ("UFO5", 2, 0, 4, 0),
}
GOT_F = {(r[0], int(r[1]), int(r[2]), int(r[3]), int(r[4])) for r in lock}
check(GOT_F == WANT_FIXED,
      "T1b the exact (driver, fnGroup, step, kind, gate) set%s"
      % ("" if GOT_F == WANT_FIXED else " — diff %s" % (GOT_F ^ WANT_FIXED)))

# ---- T2: the recorded gate=1 rows on kinds 0-3 ---------------------------
g13 = {(r[0], int(r[1]), int(r[2]), int(r[3])) for r in rows
        if r[4] == "1" and r[3] != "4" and r[3] != "5"}
check(g13 == {("OPEN", 0, -1, 3), ("OPEN", 0, -1, 2), ("UFO5", 0, -1, 2)},
      "T2 the kinds-0-3 gate records: OPEN's pair + UFO5 fn0's else (got %s)" % (g13,))

# ---- T3: the regeneration parity ----------------------------------------
env = dict(os.environ)
# SH1_DECOMP passes through when set; the generator's own fallback list
# resolves the decomp otherwise (the old hardcoded sandbox path poisoned
# every fresh sandbox)
r = subprocess.run([sys.executable, GEN, "--check"], env=env,
                   cwd=ROOT, capture_output=True, text=True)
check(r.returncode == 0, "T3 the generator --check (the tables are fresh)")

# ---- P1/P2: the runtime pose-hold laws -----------------------------------
def pose_run(dms, jumps, maxticks=1400):
    env = dict(os.environ)
    env["FOGPOC_CUTTRACE"] = "1"   # the fire traces are env-gated
    return subprocess.run(
        [HARNESS_BIN, os.path.join(ANIM, dms), HERO, HOST,
         str(maxticks), jumps],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=300)


def kf_by_step(out):
    rows_ = {}
    for line in out.split("\n"):
        m = re.match(r"t(\d+) step=(-?\d+) st=(-?\d+) kf=(-?\d+)", line)
        if m:
            rows_.setdefault(int(m.group(2)), []).append(int(m.group(4)))
    return rows_


if HARNESS_BIN and os.path.isfile(HARNESS_BIN) and os.path.isfile(HERO) \
        and os.path.isdir(ANIM) and HOST and os.path.isfile(HOST):
    # P1 — HSPTL2: the step-2 lock holds through the step-4 window; the
    # step-5 unlock resumes
    r = pose_run("HSPTL2.DMS", "4", 700)
    ks = kf_by_step(r.stdout)
    if 4 in ks and 6 in ks:
        u4 = len(set(ks[4]))
        u6 = len(set(ks[6]))
        check(u4 == 1, "P1a HSPTL2 step-4 (locked): uniq kf == 1 (got %d)" % u4)
        check(u6 > 1, "P1b HSPTL2 step-6 (post-unlock): the anim resumes "
                     "(uniq kf %d > 1)" % u6)
    else:
        check(False, "P1 the walk never reached steps 4/6 (%s)" % sorted(ks))
    # P2 — HIDDEN1: the gated fire at the crossing, not the entry
    r = pose_run("HIDDEN1.DMS", "3", 1400)
    ks = kf_by_step(r.stdout)
    gated = "PLAYER AnimLock — the gated fire" in r.stdout
    check(gated, "P2a HIDDEN1: the gated-fire trace line at step 6's crossing")
    if 6 in ks and 7 in ks:
        u6 = len(set(ks[6]))
        u7 = len(set(ks[7]))
        check(u6 > 1, "P2b HIDDEN1 step-6 (pre-crossing): the anim runs "
                     "free (uniq %d > 1 — the lock is NOT an entry fire)" % u6)
        check(u7 == 1, "P2c HIDDEN1 step-7 (post-crossing): the anim frozen "
                       "(uniq == 1, got %d)" % u7)
    else:
        check(False, "P2 the walk never reached steps 6/7 (%s)" % sorted(ks))
    order = [l for l in r.stdout.split("\n")
             if "PLAYER AnimUnlock" in l or "the END: Player_ControlUnfreeze" in l]
    check(len(order) >= 2 and "AnimUnlock" in order[0],
          "P2d HIDDEN1's END: the unlock fires BEFORE the unfreeze "
          "(map7_s02_2.c:2047/:2048's order; got %s)" % (order[:2],))
else:
    print("  NOTE the pose checks (P1/P2) skipped — the harness binary, the "
          "HERO GLB, the DMS corpus or the host room GLB is not staged "
          "(build: cc -O1 -std=c99 -I src -o pose tools/tests/"
          "w190_animlock_pose_harness.c -lm)")

print("\n%d ok, %d FAIL" % (len(oks), len(fails)))
sys.exit(1 if fails else 0)
