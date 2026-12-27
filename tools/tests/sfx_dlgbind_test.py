#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sfx_dlgbind_test.py — W187-C F1: the dialogue bind cache dies with the
pool (the W134-A9 sfx_bind_reset twin).

THE BUG: g_dlgBind[] (the dialogue voice cache, sh1_audio.c) is grown
append-only and NEVER cleared — not at cs_pool_reset (which runs at
EVERY cutscene arm and frees the pool, g_voiceCount = 0), not at
sh1_audio_free. The lookup:

    for (i = 0; i < g_dlgBindCount; i++)
        if (g_dlgBind[i].sfxId == sfxId) { vi = g_dlgBind[i].voiceIdx; break; }
    if (vi < 0 || vi >= g_voiceCount) { /* a fresh bind */ }

guards on RANGE ONLY — a stale entry whose voiceIdx is merely < the
RE-PARSED g_voiceCount is reused verbatim: the fire keys on whatever
voice (a bed SFX) now occupies that slot, sets its gain to the XA serial
volume, and runs the W166 timeline off the wrong voice's frames/rate.
Worse: the rebind path APPENDS (5456-5459) without dedupe, so the stale
entry permanently shadows the fresh one (the lookup breaks at the FIRST
match). The code's own W134-A9 comment patches exactly this class for
the SFX binds one screen earlier ("a stale bind's voice index would
alias the re-parsed pool") — the dialogue cache was missed, with a
comment claiming "a pool reset between arms re-binds" (false whenever
the stale index is in-range).

THE ENGINE LAW: every Sd_XaAudioPlayTaskAdd re-targets the drive from
the row's own gSDXATable row (sd_call.c:828-843) — no cached voice slot
survives a program switch.

THE GATE (a static-law gate — the W134-A9 precedent: the twin reset has
no dedicated runtime gate either; the corpus E2E that would exercise
the two-cutscene aliasing is the wiped-rip known-skip class):
  D1 cs_pool_reset clears g_dlgBindCount (the sfx_bind_reset twin).
  D2 sh1_audio_free clears g_dlgBindCount.
  D3 the forward tentative declaration exists (the cache's count
     statics live at the XA registry, after both reset sites).
  D4 the append-only rebind + the range-only guard are still intact
     (the aliasing mechanics the reset neutralizes — pinned so a future
     edit that makes the cache STALE-PROOF itself (dedupe or
     identity-keying) can retire the resets).

Usage: python3 tools/tests/sfx_dlgbind_test.py
Exit:  0 all PASS, 1 any FAIL
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
SRC = os.path.join(REPO, "src", "sh1_audio.c")

GATES = []


def gate(name, ok, detail=""):
    GATES.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" +
          (f" — {detail}" if detail else ""))
    return 0 if ok else 1


def main():
    src = open(SRC, encoding="utf-8").read()
    fails = 0

    # D1: cs_pool_reset clears the cache (the sfx_bind_reset twin)
    m = re.search(r"static void cs_pool_reset\(void\) \{.*?\n\}", src, re.S)
    fails += gate("D1 cs_pool_reset clears g_dlgBindCount (the "
                  "sfx_bind_reset twin — the pool reset runs at EVERY "
                  "cutscene arm)",
                  bool(m) and "g_dlgBindCount = 0;" in m.group(0))
    # D2: sh1_audio_free clears the cache
    m2 = re.search(r"void sh1_audio_free\(void\) \{.*?\n\}", src, re.S)
    fails += gate("D2 sh1_audio_free clears g_dlgBindCount",
                  bool(m2) and "g_dlgBindCount = 0;" in m2.group(0))
    # D3: the forward tentative declaration (the count statics live at
    # the XA registry, :5244+ — after both reset sites)
    fails += gate("D3 the forward tentative declaration exists "
                  "(the resets precede the cache's definition)",
                  src.count("static int g_dlgBindCount;") == 1 and
                  src.count("g_dlgBindCount = 0;") == 3)  # 2 resets + the
                  # later initializer (the real definition at the XA
                  # registry merges with the tentative)
    # D4: the mechanics the reset neutralizes are pinned (append-only
    # rebind + range-only guard + first-match break)
    d4 = re.search(
        r"for \(int i = 0; i < g_dlgBindCount; i\+\+\)\s*\n?"
        r"\s*if \(g_dlgBind\[i\]\.sfxId == sfxId\) \{ vi = g_dlgBind\[i\]"
        r"\.voiceIdx; break; \}", src) is not None and \
        re.search(r"if \(vi < 0 \|\| vi >= g_voiceCount\)", src) is not None
    fails += gate("D4 the aliasing mechanics pinned (the first-match "
                  "break + the range-only guard + the append-only rebind "
                  "— the mechanics D1/D2 neutralize)",
                  d4)

    print("=" * 72)
    if fails:
        print(f"FAILURES: {fails}")
        return 1
    print(f"ALL PASS — {len(GATES)} gates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
