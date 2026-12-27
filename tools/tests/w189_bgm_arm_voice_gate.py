#!/usr/bin/env python3
"""w189_bgm_arm_voice_gate.py — W189-H: the BGM ARM-VOICE law gate.

THE LAW (the decomp): the engine's crossfade sub-machine stages NOTHING at
the cutscene arm that touches the playing seq — the KDT load is the FIRE's
own case-2 Sd_BgmSet, AFTER the mute fade (Bgm_CrossfadeToTrack,
bgm_utils.c:51-58; Bgm_NewSongPlay :14-22 the same Sd_BgmSet with no
fade). The PoC's EAGER arm-side parse (sh1_audio.c:5298, the W134-A9
never-mid-cutscene law) must therefore not kill the armed song's sounding
voices — the W189 report: bgm_stash_save's trailing bgm_all_off +
bgm_stash_restore's second bgm_all_off rode the keep-restore round trip of
sh1_bgm_pending_parse, and the 24-slot live bank g_bgmVoice[] is NOT in
the stash — every sounding voice of the ALREADY-ARMED song died at the
arm of a new pending song (UFO5: map6_s02's
room Track21 sounding, the cutscene's Track41+Track5 armed at its boot,
map6_s02_2.c:620/:1797 — the fires land much later; the held notes
dropped out at the arm and only returned at their next noteOn). The same
class the W178 comment already records at sh1_audio.c:5267-5270 ("sh1_
bgm_parse's leading sh1_bgm_free would kill the still-sounding room
song").

THE FIX under test: the stash pair's keepLive form — the round trip
passes keepLive=1 (no note-off at the arm); the fire (bgm_pending_swap)
keeps keepLive=0 (the engine's own swap-in kill).

CHECKS:
  1. THE HARNESS (tools/tests/w189_bgm_arm_voice_harness.c — the real
     platform/json/inflate/math/scene/audio/bgm TUs, one unity compile):
     arms song B (and C — the UFO5 two-slot class) while song A holds a
     long note, ticks, and asserts A's voice SURVIVES the arm; the fire's
     kill + the no-song arm + the queue/dedupe/reject laws + the round
     trip's restored clock/cursor all pinned. ALL PASS required.
  2. THE CONTROL (the mutation discrimination — needs a pristine-main
     tree at $W189_CONTROL_SRC or the default worktree /tmp/w189_main):
     the SAME harness built against pristine main MUST fail the T2/T3
     arm-law assertions (the voice dies there) — proving the gate detects
     the bug class it was written for. Without the tree: SKIP (the
     in-session record: 2 FAIL on main ee98076f, ALL PASS on the branch).
  3. THE SOURCE SHAPE: the fix's sites in src/sh1_bgm.c (the keepLive
     gates on the stash pair; the round trip passes 1; bgm_pending_swap
     passes 0).

Usage: python3 tools/tests/w189_bgm_arm_voice_gate.py
Env:   W189_CONTROL_SRC (a pristine-main checkout/worktree; optional)
Exit 0 PASS / 1 FAIL.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
HARNESS = os.path.join(HERE, "w189_bgm_arm_voice_harness.c")

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


def build_and_run(src_dir, tag):
    """compile the harness against src_dir's TUs and run it"""
    out = os.path.join(tempfile.gettempdir(), "w189_armvoice_" + tag)
    cc = subprocess.run(["cc", "-O2", "-std=c99", "-I",
                         os.path.join(src_dir, "src"), "-o", out,
                         HARNESS, "-lm"],
                        capture_output=True, text=True)
    if cc.returncode:
        return None, "(build failed: %s)" % cc.stderr[-400:]
    rr = subprocess.run([out], capture_output=True, text=True, timeout=120)
    return rr.returncode, rr.stdout + rr.stderr


def main():
    # ---- 1. the harness on THIS tree (the branch) -----------------------
    rc, out = build_and_run(REPO, "branch")
    if rc is None:
        check("1. the harness builds (the branch)", False, out)
    else:
        check("1. the harness builds (the branch)", True)
        check("1. THE ARM-VOICE LAW: the branch harness ALL PASS "
              "(the armed song's held voice survives the arm; the fire's "
              "kill, the no-song arm and the queue laws pinned)",
              rc == 0 and "ALL PASS" in out,
              out.strip().splitlines()[-1] if out.strip() else "(no output)")

    # ---- 2. the control: pristine main must FAIL the arm law -------------
    ctrl = os.environ.get(
        "W189_CONTROL_SRC",
        "/tmp/w189_main" if os.path.isdir("/tmp/w189_main") else None)
    if not ctrl or not os.path.isfile(os.path.join(ctrl, "src", "sh1_bgm.c")):
        print("[SKIP] 2. the control (no pristine-main tree at "
              "W189_CONTROL_SRC//tmp/w189_main — the in-session record: "
              "main ee98076f FAILS T2/T3, the voice dies at the arm)")
    else:
        rc, out = build_and_run(ctrl, "main")
        if rc is None:
            check("2. the control builds (pristine main)", False, out)
        else:
            dead = ("the arm KILLED the armed song's voice" in out and
                    "the second back-to-back arm killed the voice" in out)
            check("2. THE CONTROL: pristine main FAILS the arm-law "
                  "assertions (the voice dies at the arm — the gate "
                  "detects the bug class)", rc == 1 and dead,
                  (out.strip().splitlines()[-1]
                   if out.strip() else "(no output)"))

    # ---- 3. the source shape (the fix's sites) ---------------------------
    src = open(os.path.join(REPO, "src", "sh1_bgm.c")).read()
    check("3. the fix shape: the stash save/restore take keepLive and "
          "gate their bgm_all_off on it",
          re.search(r"static void bgm_stash_save\(BgmSongStash \*s, "
                    r"int keepLive\)", src) is not None and
          re.search(r"static void bgm_stash_restore\(const BgmSongStash "
                    r"\*s, int keepLive\)", src) is not None and
          src.count("if (!keepLive) bgm_all_off();") == 2)
    rt = re.search(r"sh1_bgm_pending_parse\(const JValue \*aud\) "
                   r"\{.*?\n\}", src, re.S)
    check("3. the fix shape: the pending-parse round trip passes "
          "keepLive = 1 (the arm)",
          rt is not None and "bgm_stash_save(&keep, 1)" in rt.group(0) and
          "bgm_stash_restore(&keep, 1)" in rt.group(0) and
          "bgm_stash_save(&payload, 1)" in rt.group(0))
    check("3. the fix shape: the fire (bgm_pending_swap) keeps the kill "
          "(keepLive = 0)",
          "bgm_stash_restore(&g_bgmPending[0], 0);" in src)

    print()
    if fails:
        print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
        return 1
    print("ALL PASS — the W189-H BGM arm-voice law (the arm keeps the "
          "armed song's voices; the fire keeps the kill)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
