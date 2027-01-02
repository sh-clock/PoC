#!/usr/bin/env python3
"""w233_kitchen1_clock_test.py — THE SYNTHESIZED HERO CLOCK's closure gate.

THE DEFECT (the W226 census): KITCHEN1's walk visited 10/10 steps in 221
ticks but step 7's SD_Call(4731) NEVER fired — the census walk stages no
player instance, so sh1_anm_player_anim_clock_q12 returned 0 and the
animTimer consumer took the documented never-stall hold (1.0 s nominal,
sh1_dms.c's animTimer block): steps 4/6/7/8 each advanced on the nominal
hold and the Q12(96) cap test (map7_s02_2.c:1549-1556, the ENGINE'S own
`if (g_Cutscene_Timer > Q12(96.0f)) { SD_Call(Sfx_XaAudio635);
SysWork_StateStepIncrement(0); }`) never ran.

THE FIX (W233): the walk's own seeded status synthesizes the clock — the
k_playerStateMap fc48 row { "KITCHEN1", 0, 144, 107, "HB_M7S02.ANM" } +
the armed HARRY_BASE_ANIM_INFOS[107] map row (start kf 967, duration
Q12(10) kf/s — the ANIM_STATUS(53,true) PlayOnce row staged at [76+i]):
clock = the kf past the row start, re-seeded at each SetState
(player_control.c:8852-8886), advancing dt * duration per tick (the
Unlocked anm_timestep law). The cap crossing then fires 4731 + the step
advance exactly as the engine's own case 7.

GATES:
  K1  the cap crossing fires: "SD_Call(4731) — the anim-clock cap
      crossing" in the walk output.
  K2  the hold collapses to the engine's own: step 7's stall is the
      ~5.7 s window (clock 39 -> 96 at 10 kf/s), NOT the old 4x1.0 s
      nominal holds (the walk's total ticks drop from 221 toward the
      engine's own ~300+ kf timeline the clock now spans).
  K3  step 8 and 9 are visited after the crossing (the cap-if's own
      SysWork_StateStepIncrement) and the walk reaches its END.
  K4  XA fired 1 (the 4731 dialogue-XA dispatch).

Exit 0 PASS / 1 FAIL. Env: BIN (default ../../fog_poc), cwd = the repo.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")

fails = []


def check(name, cond, why=""):
    print("  %s %s%s" % ("PASS" if cond else "FAIL", name,
                         (" — %s" % why) if why else ""))
    if not cond:
        fails.append(name)


env = dict(os.environ)
env["FOGPOC_STEPTRACE"] = "1"
env["FOGPOC_CUTTRACE"] = "1"
env["FOGPOC_VERBOSE"] = "1"
p = subprocess.run([BIN, "--cutscene", "KITCHEN1", "--input", "input",
                    "--shot", "t=60,file=/dev/null"],
                   cwd=REPO, env=env, capture_output=True, text=True,
                   timeout=300)
out = (p.stdout or "") + (p.stderr or "")

check("K1 step 7's SD_Call(4731) fires (the anim-clock cap crossing)",
      "SD_Call(4731) — the anim-clock cap crossing" in out)
rows = re.findall(r"\[steptrace\] step=(-?\d+) fn=(-?\d+) timer=(-?[0-9.]+) "
                  r"msgIdx=(-?\d+) audioIdx=(-?\d+)", out)
s7 = [r for r in rows if r[0] == "7"]
s7ticks = len(s7)
# K2: step 7 holds the clock window (39 -> 96 at 10 kf/s ~= 5.7 s): at
# the walk's own tick grid the stall is hundreds of ticks, and the
# engine's own cap is the exit — the old never-stall walk spent 1.0 s
# (30 ticks) at step 7.
check("K2 step 7 holds the clock window (>= 100 ticks, was 30)",
      s7ticks >= 100, "got %d" % s7ticks)
visited = {r[0] for r in rows}
check("K3 steps 8/9 visited after the crossing + the END",
      {"8", "9"} <= visited and "the cutscene END" in out,
      "visited %s" % sorted(visited))
xa = re.findall(r"\[audio\] dialogue XA fires: sfxId (\d+)", out)
xa += re.findall(r"\[audio\] dialogue XA sfxId (\d+): no payload staged",
                 out)
check("K4 XA fired 1 (the 4731 dispatch)", xa.count("4731") >= 1,
      "fired %s" % xa)

print("=" * 72)
if fails:
    print("w233_kitchen1_clock_test: %d FAIL" % len(fails))
    sys.exit(1)
print("w233_kitchen1_clock_test: ALL PASS")
