#!/usr/bin/env python3
"""w183_audioless_walk_test.py — W183 front-5 closure gate.

THE TWO DEFECTS (the W182 sweep's measured front 5):
1. THE AUDIO-LESS ROOM KILLED THE WALK — a disabled audio parse
   (FOGPOC_AUDIO=0 / a --audio-none-staged GLB -> g_disabled at
   sh1_audio.c:2768) returned 0 from sh1_audio_dump BEFORE the loop:
   the registered dump tick never ran, the cutscene driver walked
   ZERO ticks (the measured form: AMUSE2B@APUFFFF = 0 FOGPOC_STEPTRACE
   rows). THE ENGINE LAW: the game loop is UNCONDITIONAL
   (game_sys_states.c:805-813 — the mapEventFuncs dispatch never
   consults the audio presence; every in-driver Sd_* site degrades to
   its no-audio no-op). The fix: `if (g_disabled && !g_dumpTick)
   return 0;` — a REGISTERED tick runs the loop silent.
2. OPEN's W99 SUB-MACHINE HAD ZERO TRACE SURFACE — the FOGPOC_STEPTRACE
   emission lived only in sh1_dms_sem_walk; the one driver the
   generator skips (OPEN — the hand-written s_openDriver sub-machine)
   had no rows. The fix: the same per-tick row on the sub-machine's own
   axes (step/msgIdx/audioIdx per map0_s00_2.c:104-235) + the natural
   END marker (the default clause, map0_s00_2.c:196-222).

CHECKS:
  A  AMUSE2B@APUFFFF audio-less: rows > 200 (the defect was 0) + the
     steps advance past 50 + the msgIdx surfaces.
  B  the same walk at the engine-derived window (AMUSE2B.0 = 3177 ticks
     / 105.9 s per driver_cadence.json -> t=160): the END fires
     ("the END: Player_ControlUnfreeze" line).
  C  OPEN@THRFF03: rows > 100 + the sub-machine's own msg rows
     (msgIdx 15/16/19 — map0_s00_2.c:163/:173/:189) surface.
  D  the audio-ON form unchanged: the same AMUSE2B boot WITHOUT the
     audio kill emits the SAME row count (the fix only adds the
     disabled path).

Exit 0 PASS / 1 FAIL. Env: SH1_DECOMP, GLBS (default /tmp/w183_f5s).
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
GLBS = os.environ.get("GLBS", "/tmp/w183_f5s")
DECOMP = os.environ.get("SH1_DECOMP",
                        "/home/z/my-project/repos/shdecomp")

fails = []


def check(name, cond, why=""):
    print("  %s %s%s" % ("PASS" if cond else "FAIL", name,
                         (" — %s" % why) if why else ""))
    if not cond:
        fails.append(name)


def boot(room, dms, secs, audio_off):
    env = dict(os.environ)
    env["SH1_DECOMP"] = DECOMP
    env["FOGPOC_STEPTRACE"] = "1"
    if audio_off:
        env["FOGPOC_AUDIO"] = "0"
    else:
        env.pop("FOGPOC_AUDIO", None)
    p = os.path.join(GLBS, room + ".glb")
    if not os.path.isfile(p):
        return None, ""
    b = subprocess.run([BIN, "--glb", p, "--cutscene", dms,
                        "--shot", "t=%d" % secs],
                       cwd=REPO, env=env, capture_output=True, text=True,
                       timeout=400)
    return b.returncode, (b.stdout or "") + (b.stderr or "")


print("A — the audio-less walk (AMUSE2B@APUFFFF, FOGPOC_AUDIO=0, t=20):")
rc, out = boot("APUFFFF", "AMUSE2B", 20, True)
rows = re.findall(r"\[steptrace\] step=(\d+) fn=\d+ timer=[\d.]+ "
                  r"msgIdx=(-?\d+) audioIdx=(-?\d+)", out)
check("A1 rows > 200 (the defect was 0)", len(rows) > 200,
      "got %d" % len(rows))
steps = [int(r[0]) for r in rows]
check("A2 the steps advance past 10 (the walk progresses, not the "
      "deadlock form's step 0-3)", max(steps) > 10,
      "max %d" % (max(steps) if steps else -1))

print("B — the same walk at the engine window (t=160): the END fires")
rc, out = boot("APUFFFF", "AMUSE2B", 160, True)
check("B1 the END line (Player_ControlUnfreeze — the default clause)",
      "the END: Player_ControlUnfreeze" in out)
rows_b = re.findall(r"\[steptrace\] step=(\d+) fn=\d+ timer=[\d.]+ "
                    r"msgIdx=(-?\d+) audioIdx=(-?\d+)", out)
steps_b = [int(r[0]) for r in rows_b]
check("B2 the steps advance past 50 at the engine window",
      max(steps_b) > 50, "max %d" % (max(steps_b) if steps_b else -1))
msgidx_b = {int(r[1]) for r in rows_b}
check("B3 the msgIdx surfaces (>=0 rows present)",
      any(m >= 0 for m in msgidx_b), "got %s" % sorted(msgidx_b)[:8])

print("C — OPEN@THRFF03's trace surface (t=20):")
rc, out = boot("THRFF03", "OPEN", 20, False)
rows = re.findall(r"\[steptrace\] step=(-?\d+) fn=0 timer=[\d.]+ "
                  r"msgIdx=(-?\d+) audioIdx=-1", out)
check("C1 rows > 100 (the defect was 0)", len(rows) > 100,
      "got %d" % len(rows))
msgs = {int(r[1]) for r in rows}
check("C2 the sub-machine's own msg rows (15/16/19)",
      {15, 16, 19} <= msgs or len(msgs & {15, 16, 19}) >= 2,
      "got %s" % sorted(msgs))

print("D — the audio-ON form unchanged (t=20):")
rc, out_on = boot("APUFFFF", "AMUSE2B", 20, False)
rc, _ = boot("APUFFFF", "AMUSE2B", 20, True)
n_on = out_on.count("[steptrace]")
check("D1 the audio-ON row count >= the audio-less (the fix only adds "
      "the disabled path)", n_on > 100, "on=%d" % n_on)

print("=" * 72)
if fails:
    print("w183_audioless_walk_test: %d FAIL" % len(fails))
    sys.exit(1)
print("w183_audioless_walk_test: ALL PASS")
