#!/usr/bin/env python3
"""w187_clk_xawindow_test.py — W187-CLK: THE XA STREAM LENGTH WINDOW'S
ORIGIN (the EnableAudio anchor).

THE LAW (silent-hill-decomp, src/bodyprog/sound/sd_call.c — re-derived):
  * Sd_XaAudioPlayTaskAdd (:824-845) zeroes the length tracking AT THE
    FIRE (:834-836) — but the load walk's EnableAudio state ZEROES IT
    AGAIN (:967-978, the tracking reset at :971-972: `vSyncTimeSinceBoot
    = VSync(SyncMode_Count); xaAudioPlayCurrentTime = 0`), and the
    auto-stop expiry at the
    Sd_TaskPoolExecute tail (:1785-1796) requires `currentTask == 0`
    (the pool IDLE) — so the fire-tick anchor is WIPED: the effective
    XaPlaying window is
        fire -> implicit stop walk (S ticks) -> 8-state load walk
        -> EnableAudio -> (audioLength + 32 VBlanks) -> auto-stop walk
        (S' ticks) -> Cleanup clears xaAudioIdx -> None.
  * audioLength = gSDXATable[idx].audioLength (VBlanks; +32 at
    :935, the CalculateLba state), the walk advances ONE state per
    MainLoop iteration (Sd_TaskPoolExecute's dispatch switch,
    sd_call.c:1691-1730).

THE DEFECT THIS GATE PINS: the port used to arm the stream-length
countdown AT THE FIRE (sh1_audio.c's g_dlgStreamLeft, decremented from
the fire tick concurrently with the g_xaStopTicks/g_xaLoadTicks walk),
so every Sd_AudioStreamingCheck hold — NURSE2 case 14
(map7_s01_2.c:500 `if (Sd_AudioStreamingCheck() != None) break;`),
AMUSE2 43, ENDAA 13, LAST3 31/36 — released the task-pool walk's
duration EARLY (NURSE2: the 12-tick task-pool walk after PR #933's
4-tick stop-walk floor — gate open at fire+596 instead of the engine's
fire+608), the "voices skip ahead" family.

THIS GATE proves, against the REAL binary + the REAL sources:
  1. THE SOURCE LAW — the decomp's EnableAudio reset + the
     currentTask==0 expiry gate cited live when $SH1_DECOMP is present;
     the port's clock carries the W187-CLK anchor comment and the
     during-walk freeze.
  2. THE LIVE WALK — NURSE2 on ER04FD (the staged BLISA payload): the
     step-10 4662 fire -> step-15 entry span MUST equal the engine's
     own window, every term re-derived: S (xa_stop_walk_ticks of the
     standing serial volume at the fire) + 8 (the load-walk states) +
     floor((audioLength+32) / vbPerTick) + 1 (the strict `>` expiry on
     the 60 Hz VBlank clock) + S' (xa_stop_walk_ticks of the fired
     line's serial volume), with audioLength read from the decomp's
     gSDXATable (sd_dat.c) when present, else the staged payload's
     registered engineTicks.

Usage: python3 tools/tests/w187_clk_xawindow_test.py [BIN]
Env:   SH1_DECOMP, CORPUS (the dir holding glbs_all/ER04FD.glb +
       glbs_chara/BLISA.glb — or glbs_all/glbs_chara/BLISA.glb)
Exit:  0 all PASS, 1 any FAIL  (SKIP, exit 0, without the corpus)
"""
import json
import math
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else \
    os.path.join(REPO, "fog_poc")
DECOMP = os.environ.get("SH1_DECOMP", "")
if not DECOMP:
    for p in ("/home/z/my-project/repos/decomp",
              "/home/z/my-project/silent-hill-decomp",
              os.path.join(os.path.dirname(REPO), "silent-hill-decomp")):
        if os.path.isdir(os.path.join(p, "src", "maps")):
            DECOMP = p
            break
CORPUS = os.environ.get("CORPUS", REPO)

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


def find_corpus():
    """Returns (cwd, glb_path, blisa_path) or None."""
    for root in (CORPUS, os.path.join(CORPUS, "glbs_all")):
        glb = os.path.join(root, "glbs_all", "ER04FD.glb") \
            if root == CORPUS else os.path.join(root, "ER04FD.glb")
        for blisa in (os.path.join(CORPUS, "glbs_chara", "BLISA.glb"),
                      os.path.join(CORPUS, "glbs_all", "glbs_chara",
                                   "BLISA.glb")):
            if os.path.isfile(glb) and os.path.isfile(blisa):
                # cwd = the dir that CONTAINS glbs_chara/ (the boot scan's
                # relative probe) — the shared layout keeps it beside
                # glbs_all/, the packed worktree under glbs_all/.
                cwd = os.path.dirname(os.path.dirname(blisa))
                return cwd, glb, blisa
    return None


# ---------------------------------------------------------------- part 1 --
port = open(os.path.join(REPO, "src", "sh1_audio.c"),
            encoding="utf-8", errors="replace").read()
check("P1a the port clock carries the W187-CLK EnableAudio anchor "
      "(the during-walk freeze of the length countdown)",
      "W187-CLK: THE LENGTH WINDOW'S ORIGIN" in port and
      "g_xaStopTicks > 0 || g_xaLoadTicks > 0" in port,
      "src/sh1_audio.c sh1_audio_dialogue_xa_clock")
check("P1b the fire no longer runs the countdown from the fire tick "
      "(the old concurrent form is gone)",
      re.search(r"int wasStreaming = \(g_dlgStreamLeft >= 0\.0\);\s*\n"
                r"\s*/\* W187-CLK", port) is not None)

if DECOMP and os.path.isfile(os.path.join(
        DECOMP, "src", "bodyprog", "sound", "sd_call.c")):
    sd = open(os.path.join(DECOMP, "src", "bodyprog", "sound", "sd_call.c"),
              encoding="utf-8", errors="replace").read()
    check("P1c the engine's EnableAudio tracking reset (sd_call.c:971-972)",
          re.search(r"XaLoadState_EnableAudio:[\s\S]{0,400}?"
                    r"xaAudioPlayCurrentTime\s*=\s*0", sd) is not None,
          "vSyncTimeSinceBoot/currentTime zeroed at EnableAudio")
    check("P1d the engine's expiry needs the pool idle "
          "(currentTask == 0, sd_call.c:1785-1796)",
          re.search(r"xaAudioPlayCurrentTime\s*>\s*"
                    r"g_Sd_XaAudioPlayTracking\.xaAudioLength\)\s*\{"
                    r"[\s\S]{0,200}?g_Sd_CurrentTask == 0", sd) is not None)
else:
    print("[SKIP] P1c/P1d no decomp at SH1_DECOMP — the source-law "
          "cites are not checked")

# ---------------------------------------------------------------- part 2 --
corp = find_corpus()
if corp is None:
    print("\n[SKIP] no ER04FD.glb + BLISA.glb corpus under %s — the live "
          "walk is not run" % CORPUS)
    print("\nw187_clk_xawindow_test: %s" %
          ("ALL PASS" if not fails else str(len(fails)) + " FAIL"))
    sys.exit(1 if fails else 0)
cwd, glb, blisa = corp

# the line's audioLength: the decomp's gSDXATable row 4662 (index 566)
# when present, else the staged payload's registered engineTicks.
length_vb = None
sd_dat = os.path.join(DECOMP, "src", "bodyprog", "sound", "sd_dat.c") \
    if DECOMP else ""
if os.path.isfile(sd_dat):
    t = open(sd_dat, errors="ignore").read()
    try:
        t = t[t.index("gSDXATable[727]"):]
        rows = re.findall(r"\{([^{}]*)\}", t)
        length_vb = int(rows[4662 - 4096].split(",")[6])
    except (ValueError, IndexError):
        length_vb = None
if length_vb is None:
    with open(blisa, "rb") as f:
        n = struct.unpack_from("<I", f.read(20), 12)[0]
        doc = json.loads(f.read(n))
    row = [v for v in doc["scenes"][0]["extras"]["chara"]["voices"]
           if v.get("sfxId") == 4662]
    length_vb = row[0].get("engineTicks") if row else None
check("P2a the 4662 line's audioLength is known (VBlanks)",
      isinstance(length_vb, int) and length_vb > 0,
      "%s VBlanks (%s)" % (length_vb,
                           "gSDXATable[566]" if os.path.isfile(sd_dat)
                           else "the staged payload row"))

camdat = os.path.join(REPO, "input", "camdat.json")
cmd = [BIN, "--glb", glb]
if os.path.isfile(camdat):
    cmd += ["--camdat", camdat]
cmd += ["--cutscene", "NURSE2", "--no-hud", "--audio-dump", "",
        "--audio-seconds", "25"]
with tempfile.TemporaryDirectory(prefix="w187clk_") as tmp:
    cmd[cmd.index("")] = os.path.join(tmp, "w.wav")
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                       timeout=280,
                       env=dict(os.environ, FOGPOC_STEPTRACE="1"))
log = (p.stdout or "") + (p.stderr or "")
steps = [int(m.group(1)) for m in re.finditer(
    r"\[steptrace\] step=(-?\d+)", log)]

if 10 in steps and 15 in steps and isinstance(length_vb, int):
    fire = steps.index(10)          # the SD_Call(4662) tick (case 10)
    entry15 = steps.index(15)       # the gate's first PASSED-tick successor
    # the engine's own window, every term re-derived:
    #   the cadence rung of steps 10..15 (driver_cadence.json NURSE2.0 —
    #   all 1.0 vb: the 60 Hz cutscene domain, g_DeltaTime = 68) ->
    #   vbPerTick = 60 * 68/4096 (the engine's own Q12 truncation)
    cad = os.path.join(REPO, "tools", "driver_cadence.json")
    mvb = 1.0
    if os.path.isfile(cad):
        d = json.load(open(cad))
        e = d.get("NURSE2.0", {})
        mvb = e.get("steps", {}).get("14", e.get("meanVB", 1.0))
    vb = max(1, min(4, int(round(mvb))))          # the ladder rung
    dt = ((vb * 263 * 1063) >> 12) / 4096.0       # sh1_dms_cutscene_tick_dt
    vb_per_tick = dt * 60.0

    def stop_walk_ticks(vol):                     # xa_stop_walk_ticks
        t = 1 if vol < 2 else 0   # PR #933: the FadeOut tick always runs
        while vol >= 2:
            vol -= 24
            t += 1
        return t + 3

    S = stop_walk_ticks(0)                        # the fire's standing vol
    S2 = stop_walk_ticks(83)                      # the fired line's serial
    load_states = 8                               # Init..EnableAudio
    tail = length_vb + 32                         # :935 (+32)
    length_ticks = math.floor(tail / vb_per_tick) + 1   # the strict `>`
    # fire tick T0: the case-10 body fires SD_Call(4662) mid-walk; the
    # gate-open tick (the first tick the case-14 ladder reads None) is
    # T0 + S + 8 + length_ticks + S2, and the walk's first step-15 tick
    # is that tick's SUCCESSOR — entry15 = fire + window + 1.
    want = S + load_states + length_ticks + S2 + 1
    got = entry15 - fire
    check("P2b NURSE2's 4662 gate window == the engine's EnableAudio-"
          "anchored law (fire@%d + S%d + 8 + %d + S'%d + 1 = %d; the walk "
          "entered 15 at %d)" % (fire, S, length_ticks, S2, want, entry15),
          got == want, "measured %d ticks (was fire+%d before W187-CLK — "
          "the fire-anchored countdown)" % (got, got - S - load_states - 1))
    check("P2c the window INCLUDES the task-pool walk (the old "
          "fire-anchored law released early)",
          got >= S + load_states + length_ticks + S2 + 1,
          "%d >= %d" % (got, S + load_states + length_ticks + S2 + 1))
    check("P2d the walk still ends (the DEFAULT clause)",
          "the DEFAULT clause" in log)
else:
    check("P2 the NURSE2 walk produced the 10/15 pair", False,
          "10: %dx, 15: %dx" % (steps.count(10), steps.count(15)))

print()
print("w187_clk_xawindow_test: %s" % ("ALL PASS" if not fails
                                      else str(len(fails)) + " FAIL"))
sys.exit(1 if fails else 0)
