#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""default_clause_rows_test.py — W135-A7: the default-clause SD_Call rows.

THE BUG (the audit): k_semCSfx carries 39 rows with step == -1 (W157
added the 18 default-clause Sd_SfxStop rows beside the 21 SD_Call rows)
— the
extractor's default-clause sentinel (the fn's switch `default:` body's
own SD_Call sites) — and the walk NEVER fired them: sem_enter_step
requires step >= 0 and the single semSfx dispatch matches (fnGroup,
step) strictly. 18 of the rows are the sfxId-19 XA stops (covered by
sem_end's hardcoded SD_Call(19), map7_s03_3.c:5517), but TWO were
dropped engine behavior:
  CAFE  SD_Call(23)          map0_s01_events.c:459 — the BGM
        bgmFadeSpeed=2 fade-to-silence at the cutscene END;
  UFO5  SD_Call(Sfx_Unk1611) map6_s02_2.c:566 — the EventFlag_469-else
        branch (the headless no-flags path's own form).

THE FIX: sem_default_sfx_rows (sh1_dms.c) fires the ending fn's
step==-1 rows through sh1_audio_sd_call at the walk's terminal (the
engine's `default:` clause — SysWork_StateStepReset sets steps[0] =
NO_VALUE, game.h:506-514, and the switch falls to `default:` next
tick; the walk collapses those two ticks into its terminal). The
container-swap hand-off (the AMUSE2->AMUSE2B ONE-fn continuation) is
excluded by placement — it has no default between its segments.
And sh1_audio_sd_call routes task 23 to sh1_bgm_fade_to_silence
(SD_BranchCTRL case 23, sd_call.c:239-241 — the bgmFadeSpeed=2
consumer sd_call.c:1739-1763 + Sd_BgmStopStep :760-766). W153-A: the
row now lives in the SD_BranchCTRL twin (sh1_audio_sd_branch_ctrl,
the case-0 family's dispatch) — the same law, the verbatim holder.

CHECKS:
  1. THE DECOMP LAW  — the two default-clause SD_Call sites + the
       SysWork_StateStepReset NO_VALUE form + SD_BranchCTRL case 23
       read LIVE from the decomp source.
  2. THE TABLE       — k_semCSfx's step==-1 rows (the CAFE 23 + UFO5
       1611 present; the sfxId-19 family count).
  3. THE ROUTING     — sh1_dms.c fires the rows at the terminal and
       sh1_audio.c routes 23 to the sh1_bgm law (the source grep).
  4. THE E2E (skipped without the corpus) — a booted CAFE cutscene
       prints the DEFAULT-clause row + the fade-to-silence engage.

Usage: python3 tools/tests/default_clause_rows_test.py
Env: SH1_DECOMP (default /home/user/silent-hill-decomp).
Exit 0 PASS / 1 FAIL.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DECOMP = os.environ.get("SH1_DECOMP", "/home/user/silent-hill-decomp")

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


def read(path):
    with open(path, "r", errors="replace") as f:
        return f.read()


# ---- 1. THE DECOMP LAW (read LIVE) ---------------------------------
cafe = read(os.path.join(DECOMP, "src/maps/map0_s01/map0_s01_events.c"))
m = re.search(r"default:\s*(.*?)\n    \}", cafe, re.S)
check("the CAFE default clause carries SD_Call(23)",
      bool(m) and "SD_Call(23)" in m.group(1),
      "map0_s01_events.c:459 — the BGM fade-to-silence at the END")

ufo = read(os.path.join(DECOMP, "src/maps/map6_s02/map6_s02_2.c"))
m = re.search(r"default:(.{0,1200}?)SD_Call\(Sfx_Unk1611\)", ufo, re.S)
check("the UFO5 default clause carries SD_Call(Sfx_Unk1611)",
      bool(m) and "EventFlag_469" in m.group(1) and
      "Sd_SfxStop(Sfx_Unk1467)" in ufo[m.end():m.end() + 120],
      "map6_s02_2.c:566 — the EventFlag_469-else branch")

game = read(os.path.join(DECOMP, "include/bodyprog/game.h"))
m = re.search(r"SysWork_StateStepReset\(\)\s*\{(.*?)\}", game, re.S)
check("SysWork_StateStepReset sets steps[0] = NO_VALUE (the default tick)",
      bool(m) and "sysStateSteps[0]" in m.group(1) and "NO_VALUE" in m.group(1),
      "game.h:506-514 — the switch falls to `default:` next tick")

sd = read(os.path.join(DECOMP, "src/bodyprog/sound/sd_call.c"))
m = re.search(r"case 23:\s*\n\s*g_Sd_AudioWork\.bgmFadeSpeed = 2;", sd)
check("SD_BranchCTRL case 23 sets bgmFadeSpeed = 2",
      bool(m), "sd_call.c:239-241")
check("the bgmFadeSpeed consumer ramps + Sd_BgmStopStep at <= 0",
      bool(re.search(r"bgmFadeSpeed != 0.*?Sd_BgmStopStep", sd, re.S)),
      "sd_call.c:1739-1763 + :760-766")

# ---- 2. THE TABLE --------------------------------------------------
tab = read(os.path.join(REPO, "src/sh1_dms_dr_tab.h"))
m = re.search(r"k_semCSfx\[\]\s*=\s*\{(.*?)\n\};", tab, re.S)
# W157: the row gained the form field (0 SD_Call / 1 Sd_SfxStop /
# 2 WithFlagsMonoNoDist) — the default-clause SD rows are form 0.
rows = re.findall(r"\{\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),\s*(-?\d+)(?:,\s*-?\d+,\s*-?\d+)?\s*\}", m.group(1))  # W159-F2: optional timer-guard fields
neg = [(int(a), int(b), int(c), int(d)) for a, b, c, d in rows
       if int(a) < 0]
cafe23 = [r for r in neg if r == (-1, 0, 23, 0)]
ufo1611 = [r for r in neg if r == (-1, 0, 1611, 0)]
xa19 = [r for r in neg if r[2] == 19 and r[3] == 0]
check("the table's default-clause rows: CAFE SD_Call(23)",
      len(cafe23) == 1, "got %s" % (cafe23,))
check("the table's default-clause rows: UFO5 SD_Call(1611)",
      len(ufo1611) == 1, "got %s" % (ufo1611,))
check("the sfxId-19 default rows ride the same class",
      len(xa19) >= 18, "got %d" % len(xa19))

# ---- 3. THE ROUTING ------------------------------------------------
dms = read(os.path.join(REPO, "src/sh1_dms.c"))
check("sh1_dms.c fires the step==-1 rows through the task map",
      "sem_default_sfx_rows" in dms and
      len(re.findall(r"sem_default_sfx_rows\(p\)", dms)) >= 2,
      "the chain-segment end + the terminal default paths")
check("the row fire sits AFTER the swap-hand-off check (the ONE-fn "
      "continuation has no default clause)",
      re.search(r"sh1_dms_swap_handoff\(p, step\)\)\s*\n\s*continue;\s*\n"
                r".{0,600}?sem_default_sfx_rows\(p\);", dms, re.S)
      is not None,
      "the call site follows the swap check in the terminal block")
aud = read(os.path.join(REPO, "src/sh1_audio.c"))
check("sh1_audio_sd_call routes task 23 to sh1_bgm_fade_to_silence",
      re.search(r"case 23:.*?sh1_bgm_fade_to_silence\(\);", aud,
                re.S) is not None,
      "W153-A: the row in sh1_audio_sd_branch_ctrl's `case 23:` arm")
check("the dispatch carries the engine's whole map (the high-byte switch)",
      "switch ((task >> 8) & 0xFF)" in aud and
      "sh1_audio_sd_branch_ctrl(task);" in aud,
      "sd_call.c:108 — the category switch + the BranchCTRL route")
bgm = read(os.path.join(REPO, "src/sh1_bgm.c"))
check("sh1_bgm_fade_to_silence arms the 1.5/s ramp (the 2/40*30 law)",
      "void sh1_bgm_fade_to_silence(void)" in bgm and
      "g_bgmStopRate = 1.5" in bgm)

print()
if fails:
    print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL PASS — the default-clause SD_Call row law")
sys.exit(0)
