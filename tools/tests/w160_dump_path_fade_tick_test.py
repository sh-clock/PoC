#!/usr/bin/env python3
"""w160_dump_path_fade_tick_test.py — the --audio-dump path never ticked the
engine's presentation machines, so EVERY cutscene stalled part-way and never
ended.

THE DEFECT (W160)
-----------------
The headless verification path `--audio-dump` advances the cutscene through
`dump_cs_tick()` (src/sh1_main.c).  It ticked four machines:

    sh1_dms_player_step / sh1_cutscene_anim_script_tick /
    sh1_chara_tick / sh1_audio_cutscene_tick

and NOT the two the engine advances once per game frame:

    sh1_cutscene_border_tick(dtQ12);      /* the cutscene border */
    sh1_screen_fade_tick(dtQ12, 0);       /* Screen_FadeUpdate, fade.c:50-151 */

The live/product loop runs both, in that order (sh1_playback_selfview.c
:572-573).  The original game runs them in its own frame loop (game_main.c:210
Screen_FadeUpdate, + the border update in game_sys_states.c:142).

Consequence: `Event_ScreenFadeCmd`'s Wait arm blocks forever.  Verbatim
decomp, src/bodyprog/events/events_util.c:279-288:

    case ScreenFadeCmd_Wait:
        if (fadeType < ScreenFadeType_ScreenBorders) {
            if ((fadeOut == false && Screen_IsFadeNone()) ||
                (fadeOut == true  && Screen_IsFadeFinished()))
                Event_SysStateStepIncrement(incSubStep);
        }

`Screen_IsFadeFinished()` can only become true if the fade machine advances —
and nothing advanced it on the dump path.  NURSE2's case 13 is exactly that
form (src/maps/map7_s01/map7_s01_2.c:498):

    case 13:
        Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(10.0f), Q12(101.0f), Q12(152.0f), true, false);
        Event_ScreenFadeCmd(ScreenFadeCmd_Auto, true, false, Q12(0.25f), false);
        break;                              /* fadeOut == true, incSubStep == false */

MEASURED against the original game's own machine code (harnesses/cutscene-
emulator: the decomp's PSY-Q objects + swanstation's GTE, on the real US disc
files):

    engine  T 693 19 0 0 -1 file(ANIM/HB_M7S01.ANM)     <- NURSE2 ENDS at tick 693
    port    T 5998 13 13 0 622592 -                     <- still step 13 at 200 s

This is the repo's own gate path: tools/tests/*.py, port_all.sh and the W151
44-cutscene E2E audit all drive `--audio-dump`, so every "clean bill" it
produced covered only the truncated head of each cutscene.

Run:  python3 tools/tests/w160_dump_path_fade_tick_test.py
      W160_PORT=<traced port binary> W160_GLB=<glbs_all dir> [W160_SECS=200]
"""
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MAIN_C = os.path.join(ROOT, "src", "sh1_main.c")
SELFVIEW_C = os.path.join(ROOT, "src", "sh1_playback_selfview.c")

fails = []
checks = 0


def ck(cond, msg):
    global checks
    checks += 1
    if not cond:
        fails.append(msg)


main_src = open(MAIN_C).read()
self_src = open(SELFVIEW_C).read()

# ---- A. the live loop still ticks both machines (the law being mirrored) ----
ck("sh1_cutscene_border_tick(dtQ12);" in self_src and
   "sh1_screen_fade_tick(dtQ12, 0);" in self_src,
   "A1: sh1_playback_selfview.c no longer runs the border+fade pair — the "
   "reference order this fix mirrors has changed")

# ---- B. dump_cs_tick must run them too ------------------------------------
m = re.search(r"static void dump_cs_tick\(double dt, void \*ctx\) \{.*?\n\}\n",
              main_src, re.S)
ck(m is not None, "B1: dump_cs_tick not found in src/sh1_main.c")
body = m.group(0) if m else ""
ck("sh1_cutscene_border_tick(" in body,
   "B2: dump_cs_tick never calls sh1_cutscene_border_tick — the engine's "
   "border machine (game_sys_states.c:142) does not advance on the dump path")
ck("sh1_screen_fade_tick(" in body,
   "B3: dump_cs_tick never calls sh1_screen_fade_tick — Screen_FadeUpdate "
   "(game_main.c:210) does not advance on the dump path, so every "
   "Event_ScreenFadeCmd(…, fadeOut=true) Wait arm blocks forever "
   "(events_util.c:279-288) and the cutscene never ends")

# the four machines it already ticked must still be there (no regression)
for fn in ("sh1_dms_player_step", "sh1_cutscene_anim_script_tick",
           "sh1_chara_tick", "sh1_audio_cutscene_tick"):
    ck(fn in body, "B4: dump_cs_tick lost its %s call" % fn)

# ---- C. the product path: does NURSE2 actually reach its END? -------------
port = os.environ.get("W160_PORT")
glbdir = os.environ.get("W160_GLB")
if port and glbdir:
    secs = os.environ.get("W160_SECS", "200")
    glb = os.path.join(glbdir, "ER04FD.glb")
    st = tempfile.mktemp(suffix=".txt")
    env = dict(os.environ, E_STATE=st)
    r = subprocess.run([port, "--glb", glb, "--cutscene", "NURSE2",
                        "--audio-dump", "/dev/null", "--audio-seconds", secs],
                       cwd=ROOT, env=env, capture_output=True)
    trace = open(st).read() if os.path.exists(st) else ""
    steps, last = [], None
    for ln in trace.splitlines():
        if not ln.startswith("T "):
            continue
        f = ln.split()
        if len(f) < 6:
            continue
        if f[2] != last:
            steps.append(f[2])
            last = f[2]
    tail = [l for l in trace.splitlines() if l.startswith("T ")]
    ended = bool(tail) and tail[-1].split()[5] == "-1"
    ck(ended,
       "C1: NURSE2 never reaches its END — the last trace line is %r. The "
       "original code ends at tick 693 (T 693 19 0 0 -1 file(ANIM/HB_M7S01."
       "ANM)); NURSE2's case 13 blocks on Screen_IsFadeFinished() "
       "(map7_s01_2.c:498, events_util.c:279-288)."
       % (tail[-1] if tail else None))
    ck("19" in steps or "20" in steps,
       "C2: NURSE2 never reaches its case 19 (GameFs_PlayerMapAnimLoad, "
       "map7_s01_2.c:525) — steps seen: %s" % (steps,))
    print("E2E: NURSE2 steps %s, last %r" % (" ".join(steps),
                                              tail[-1] if tail else None))
else:
    print("(E2E skipped — set W160_PORT and W160_GLB to run the product path)")

print("%d checks" % checks)
if fails:
    print("FAIL (%d)" % len(fails))
    for f in fails:
        print("  -", f)
    sys.exit(1)
print("ALL PASS")
