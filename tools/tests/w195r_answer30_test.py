#!/usr/bin/env python3
"""w195r_answer30_test.py — W195R: THE 30-TICK ANSWER LAW GATE.

THE DEFECT (the closed W195 draft #1005's law, re-measured at HEAD): the
port's W103-A voiceless-page take accumulated `semHoldAcc += dt;
if (semHoldAcc >= 1.0)` — a 1.0-SECOND law. The reference battery's own
input model is TICK-COUNT-keyed, not dt-integrated:

    cutscene-emulator scene.inc:42 (the pads() lambda):
      static int hold;  /* a text without voice waits for the player:
                           confirm it after a second */
      if (isMsgStringSet && !g_MapMsg_AudioType) hold++; else hold = 0;
      pad = hold && hold % 30 == 0 ? 0x4000 : 0;
      if (pad && E_YES) wr8(g_MapMsg_Select + 1, 0);   /* all.py: E_YES=1 */

ONE walk tick = ONE emulated MainLoop iteration (the W181 cadence
walk), so the law is 30 TICKS. A 1.0-second accumulator equals 30 ticks
ONLY on the 2.0-vb ladder rungs (dt = 136 Q12): on the 1-vb rungs
(dt = 68 Q12) it takes 61 ticks — 2x the reference; on the 3-4-vb rungs
it takes ~20 — too early. Every voiceless input-gated page paced wrong
off the 2.0-vb rungs (a per-cutscene LENGTH defect).

THE MEASURED BEFORE (GARAGE1, the 1-vb proof steps, --input walk):
    step 1 (msg 54, the 2.0-vb rung): 32 rows  (1.0 s / 0.0332 s + INIT)
    step 6 (msg 24, the 1.0-vb rung): 123 rows (2 chained pages x 61)
THE MEASURED AFTER: step 1 = 31 (INIT + 30), step 6 = 61 (INIT + 2x30)
— the SAME 30-tick window on BOTH vb grids.

THE FIX (re-adapted onto W200-F1's two-phase sh1_mapmsg_input_advance):
semMsgHoldTicks — the page window's own tick counter (reset at the
message INIT, the emulator's `else hold = 0` on the isMsgStringSet-
false gap between two messages), incremented per walk tick of the
voiceless input-gated page, taking the input_advance at >= 30. The
old draft's external rolloutDone/endForm split is DROPPED: W200-F1's
input_advance already carries the two-phase law (return 2 = the
fast-forward-only click / the unskippable hold), and the counter reset
gives the same flood/take cadence (msg 26's 65-glyph page: the flood at
tick 30, the take at tick 60).

THE ANSWER CLASS vs THE OTHER WALLS: `p->semHoldAcc >= 1.0` remains at
the five NEVER-STALL FALLBACK sites — (b0) the anim-timer no-chara
hold, (b2) the capped-non-auto timer's missing-await-row hold, (b3)
the await-anim unresolvable-chara hold, (d) the audio-gate data-only
wait-for-start hold, (f) the rowless-step hold — none is a scene.inc:42
consumer (each is the port's own documented nominal approximation, no
player answer involved). The gate pins the census: exactly five walls
remain; the answer-class site keys on the TICK counter.

Env:   SH1_DECOMP (the decomp root), W195R_BIN (fog_poc; default repo's)
Usage: python3 -I tools/tests/w195r_answer30_test.py
Exit 0 PASS / 1 FAIL.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = os.environ.get("W195R_BIN", os.path.join(REPO, "fog_poc"))
DEC = os.environ.get(
    "SH1_DECOMP",
    "/home/z/my-project/repos/silent-hill-decomp"
    if os.path.isdir("/home/z/my-project/repos/silent-hill-decomp") else "")
EMU = os.environ.get(
    "SH1_EMU",
    os.path.join(os.path.dirname(REPO), "harnesses", "cutscene-emulator"))

fails = []
passes = 0


def check(name, ok, note=""):
    global passes
    passes += 1
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)
    return ok


# ---- 1. THE LAW SOURCE (the reference battery's own input model) ----------
scene_inc = os.path.join(EMU, "scene.inc")
if not os.path.isfile(scene_inc):
    print("[SKIP] 1 the scene.inc law probe (no %s)" % scene_inc)
else:
    src = open(scene_inc, encoding="utf-8", errors="replace").read()
    check("the emulator's pads() law: `hold++` per tick while "
          "(isMsgStringSet && AudioType == None), else hold = 0 "
          "(scene.inc:42)",
          re.search(r"if \(rd8\(SW \+ O_s_SysWork_isMsgStringSet\) && "
                    r"!rd8\(S\(\"g_MapMsg_AudioType\"\)\)\) hold\+\+; "
                    r"else hold = 0;", src) is not None)
    check("the emulator's pads() law: the click on every "
          "`hold && hold % 30 == 0` tick (0x4000 = the raw pad's enter)",
          re.search(r"pad = hold && hold % 30 == 0 \? 0x4000 : 0;", src)
          is not None)
    check("the emulator's pads() law: E_YES forces selectedEntryIdx 0 "
          "(the Enter path -> SelectEntry0)",
          re.search(r"if \(pad && E\(\"E_YES\"\)\) "
                    r"wr8\(S\(\"g_MapMsg_Select\"\) \+ 1, 0\);", src)
          is not None)

# ---- 2. THE DECOMP (the enter key + the Enter path) ------------------------
if not (DEC and os.path.isdir(DEC)):
    print("[SKIP] 2 the decomp law probes (no $SH1_DECOMP root)")
else:
    def dec_read(*parts):
        return open(os.path.join(DEC, *parts), encoding="utf-8",
                    errors="replace").read()
    sr = dec_read("src", "bodyprog", "sys", "settings_reset.c")
    check("the decomp: the NTSC default pad config maps enter to "
          "Start | Cross (settings_reset.c:44 — the 0x4000 raw bit)",
          re.search(r"\.enter\s*=\s*.*Start.*\|.*Cross", sr) is not None)
    mm = dec_read("src", "bodyprog", "text", "map_msg.c")
    check("the decomp: the Enter path FINISHes the message "
          "(map_msg.c:206-226 — the clicked enter bit -> "
          "menuSelection = FINISH_MAP_MSG)",
          re.search(r"else if \(g_Controller0->buttonFlags\.clicked & "
                    r"g_GameWorkPtr->config\.controllerConfig\.enter\)"
                    r"[\s\S]{0,1200}?menuSelection = FINISH_MAP_MSG;", mm)
          is not None)

# ---- 3. THE PORT SOURCE LAW ------------------------------------------------
dms = open(os.path.join(REPO, "src", "sh1_dms.c"), encoding="utf-8").read()
check("the port: the answer-class take counts TICKS "
      "(semMsgHoldTicks >= 30 — the scene.inc:42 law)",
      re.search(r"p->semMsgHoldTicks\+\+;[\s\S]{0,200}?\n\s*if "
                r"\(p->semMsgHoldTicks >= 30\)", dms) is not None)
check("the port: the counter resets at the message INIT (the "
      "emulator's `else hold = 0` between messages)",
      re.search(r"p->semMsgIdx = m->msgIdx;\s*\n\s*"
                r"p->semMsgHoldTicks = 0;\s*/\* W195R: the page "
                r"window's own", dms) is not None)
check("the port: the take rides W200-F1's two-phase input_advance "
      "(r==1 chains / r==0 finishes / r==2 holds + the counter reset "
      "re-arms the next 30-tick window)",
      re.search(r"p->semMsgHoldTicks = 0;[\s\S]{0,1200}?"
                r"int r = sh1_mapmsg_input_advance\(&p->msg\);", dms)
      is not None
      and re.search(r"semMsgHoldTicks was already\s*\n\s*\* reset, so "
                    r"the next 30-tick window re-takes", dms) is not None)
walls = len(re.findall(r"p->semHoldAcc >= 1\.0", dms))
check("the port: exactly FIVE `semHoldAcc >= 1.0` walls remain (the "
      "never-stall fallbacks (b0)/(b2)/(b3)/(d)/(f) — none a "
      "scene.inc:42 consumer; the answer-class wall is RETIRED)",
      walls == 5, "found %d" % walls)

# ---- 4. THE E2E (the real binary, BOTH vb grids in ONE walk) ---------------
if not os.path.isfile(BIN):
    print("[SKIP] 4 the binary E2E (no built fog_poc at %s)" % BIN)
    sys.exit(1 if fails else 0)

import json  # noqa: E402  (the cadence table read below)
cad = json.load(open(os.path.join(REPO, "tools", "driver_cadence.json")))
g1 = cad["GARAGE1.0"]
ENG = g1["ticks"]     # 1441 — the emulator's own run

env = dict(os.environ, FOGPOC_STEPTRACE="1")
p = subprocess.run([BIN, "--cutscene", "GARAGE1", "--input", "input",
                    "--shot", "t=200,file=/dev/null"],
                   capture_output=True, cwd=REPO, env=env, timeout=900)
err = (p.stderr or b"").decode("utf-8", "replace")
rows = [int(s) for s in re.findall(r"\[steptrace\] step=(-?\d+) fn=\d+ "
                                   r"timer=", err)]
first = []
seen0 = 0
for s in rows:
    if s == 0:
        seen0 += 1
    if seen0 > 1:
        break
    first.append(s)
runs = []
cur = None
for s in first:
    if cur and cur[0] == s:
        cur[1] += 1
    else:
        if cur:
            runs.append(cur)
        cur = [s, 1]
runs.append(cur)
run_len = {s: n for s, n in runs}

check("GARAGE1 E2E: the walk's first pass parses (the dump window "
      "re-arms after the END; the first pass is the walk)",
      p.returncode == 0 and len(first) > 100,
      "%d ticks" % len(first))
check("GARAGE1 E2E: the first pass is inside [0.75, 1.25]x of the "
      "engine's own %d ticks (GARAGE1.0; the old 1.0-s form walked "
      "1727 = 1.20x)" % ENG,
      ENG * 0.75 <= len(first) <= ENG * 1.25,
      "%d ticks = %.3fx" % (len(first), len(first) / ENG))
check("GARAGE1 E2E (the 2.0-VB GRID): msg 54's voiceless page @step 1 "
      "holds EXACTLY 30 display ticks (31 rows = the INIT tick + the "
          "window; the 1.0-s wall held 32)",
      run_len.get(1) == 31, "step 1 run = %s" % run_len.get(1))
check("GARAGE1 E2E (the 1.0-VB GRID): msg 24's 2-page voiceless chain "
      "@step 6 holds EXACTLY 2 x 30 display ticks (61 rows = the INIT "
      "tick + two windows; the 1.0-s wall held 123 = 2.01x — the "
      "measured 2x-too-long defect)",
      run_len.get(6) == 61, "step 6 run = %s" % run_len.get(6))
check("the cadence table: the two proof steps sit on DIFFERENT vb "
      "rungs (step 1 @%.1f vb, step 6 @%.1f vb — the same 30-tick law "
      "on BOTH grids is the tick-count proof)",
      abs(g1["steps"]["1"] - 2.0) < 0.01 and abs(g1["steps"]["6"] - 1.0)
      < 0.01,
      "step 1 mvb %s, step 6 mvb %s" % (g1["steps"]["1"],
                                        g1["steps"]["6"]))
check("the window arithmetic: both answer-class runs decompose as "
      "INIT + pages x 30 ((run - 1) % 30 == 0)",
      (run_len.get(1, 0) - 1) % 30 == 0
      and (run_len.get(6, 0) - 1) % 30 == 0)

print()
print("w195r_answer30_test: %d checks, %d FAILS" % (passes, len(fails)))
if fails:
    for f in fails:
        print("  FAIL:", f)
    sys.exit(1)
print("w195r_answer30_test: ALL PASS")
sys.exit(0)
