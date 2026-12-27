#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""w183_xatails_test.py — the W183 fronts 3+4 closure gate (the W182
sweep's defect rows 3 and 4).

FRONT 3 — THE 12 DATA-ONLY XA TAILS (ENDC 4814/4815, LAST12's
AR-family ids, UFO2 9315): the fire path's data-only early return —
silent lines mid-cutscene. THE ENGINE LAW (decomp, read live below):
the engine streams XA from CD, so Sd_XaAudioPlayTaskAdd's xaFileIdx
test (sd_call.c:832) is TRUE for every shipped audioCmd id — a
payload-absent fire NEVER occurs there, and the engine's fire ALWAYS
completes the WHOLE task add (sd_call.c:828-844): g_Sd_XaTaskPending
(:834), TaskPoolAdd(2) — the implicit stop from the standing volume
(:838), the SYNCHRONOUS xaAudioIdx write (:840 — Sd_AudioStreamingCheck
reads XaPlaying THIS tick), TaskPoolAdd(1) — the 8-state load walk
(:843), and the stream clock the executor runs (audioLength + 32
VBlanks, :935/:1732-1797). The dialogue page's XA-load hold
(map_msg.c:122-139) and the drivers' exit gates ride exactly that arm.
THE FIX (sh1_audio.c, W183-F3): the port's data-only row (the rip's
chara-GLB payload gap — never the engine's) completes the SAME fire
minus the audible voice: the task-pool timeline arms verbatim, the
serial volume writes land, the stream clock runs the honest +32-VBlank
tail, the generation latch bumps — the dialogue timing/latch/page
advance continue exactly as the engine's, just silently (no voice, no
duck — the duck is the audible line's own arm, sd_call.c:861-866).

FRONT 4 — GARAGE1's IN-FN MESSAGE LOSSES (msgs 24/26/44): the walk's
steps 6->8 fast-forward fired the guarded stepSet at the step's ENTRY
tick (before the case body's own message), and the msg row pick took
the FIRST row at a step carrying a flag-branch pair. THE ENGINE LAW
(map5_s03_2.c:374-381): case 6 runs Event_DisplayMapMsg(24) FIRST —
the plain form advances the step on the SelectEntry0 return
(events_util.c:185-206: Event_SysStateStepIncrement -> game.h:448-468
sysStateSteps[0]++) — and ONLY THEN the `g_SysWork.sysStateSteps[0] !=
6` guard (the "the message helper already advanced the step" test)
fires SysWork_StateStepSet(0, 8): msg 24 displays and completes BEFORE
the 6->8 skip; case 7 (msg 26) is the engine's OWN flag-204 skip on a
fresh game (`!Savegame_EventFlagGet(EventFlag_204)` — set only at
map3_s01.c:187). Msg 44 is the ELSE row of case 28's flag triple
(`if (flags 396 && 397 && 398) msg 38 else msg 44`,
map5_s03_2.c:510-522) — the all-flags-FALSE default fires 44.
THE FIX (sh1_dms.c, W183-F4): the guarded stepSet at a message step
DEFERS to the message's FINISH tick (sem_msg_completion_jump — the
post-completion guard), and sem_msg_at takes the ELSE-side row of a
same-fn branch pair (the last row — the if-body precedes the else in
source order; NURSE1's dual-overlay twins differ in fn and keep the
first-row law).

GATES (all must pass; the pristine-main control FAILS every layer):
  A. THE SOURCE LAW — both fixes' marks in the shipped sources.
  B. THE C HARNESS (front 3) — the unity include of the real sources; a
     data-only fire (no payload registered) shows the EXACT completion:
     PLAYING on the fire tick, loadTicks 8, the serial vol 83, the
     stream 32 VBlanks, the generation latch, the -1 no-slot return,
     NO voice (silence), NO duck (bgm master full scale), and the full
     ladder walk (stop-walk Cleanup -> LoadPending -> the proceed tick
     -> EnableAudio's XaPlaying -> the 32-VBlank expiry -> the
     line-end auto-stop).
  C. THE DATA LAW (front 4) — driver_semantics.json's GARAGE1 rows:
     the stepSet @6 with the `!= 6` guard, msgs 24@6/26@7/38+44@28.
  D. THE E2E — ENDC@ER03FD (the two tail lines complete + the walk
     ends) and GARAGE1@ER0200 (msg 24 fires and completes before the
     post-completion jump; step 7 never visited — the engine's own
     flag-204 skip; msg 44 fires, msg 38 does not; the walk ends).

Usage: python3 tools/tests/w183_xatails_test.py [BIN]
Env:   SH1_DECOMP, W183_GLBS (default /tmp/w183_f34 — auto-staged from
       the rip if absent: ipd2gltf.py + glb_dms_embed.py, the corpus
       recipe), SH1_RIP (default /home/z/my-project/sh1_assets).
Exit:  0 all PASS, 1 any FAIL.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("W183_XATAILS_REPO",
                     os.path.abspath(os.path.join(HERE, "..", "..")))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
DECOMP = os.environ.get("SH1_DECOMP",
                        "/home/z/my-project/repos/shdecomp")
RIP = os.environ.get("SH1_RIP", "/home/z/my-project/sh1_assets")
GLBS = os.environ.get("W183_GLBS", "/tmp/w183_f34")
ROOMS = ("ER0200", "ER03FD")          # GARAGE1, ENDC/LAST12

fails = []


def check(name, ok, note=""):
    print("  %s %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % (note,)) if note else ""))
    if not ok:
        fails.append(name)
    return 0 if ok else 1


# ---------------------------------------------------------------- A
print("== A. THE SOURCE LAW (the shipped fixes) ==")
aud = open(os.path.join(REPO, "src", "sh1_audio.c"),
           encoding="utf-8", errors="replace").read()
fire = re.search(r"int sh1_audio_dialogue_xa_fire\(int sfxId\)\s*\{(.*?)"
                 r"\n\}\n", aud, re.S)
fbody = fire.group(1) if fire else ""
check("A1 front 3: the data-only completion block (W183-F3)",
      "W183-F3: THE DATA-ONLY FIRE COMPLETES" in fbody and
      "g_xaIdxEngine = sfxId;" in fbody and
      "g_dlgStreamLeft = 32.0;" in fbody and
      "g_dlgStreamGen++;" in fbody,
      "the fire's data-only branch arms the task-pool twin")
i_data = fbody.find("no payload staged")
i_duck = fbody.find("sh1_bgm_xa_duck(1);")
check("A2 front 3: the duck stays on the payload-bound path (the "
      "audible line's own arm, sd_call.c:861-866)",
      i_data >= 0 and i_duck > i_data and
      "nothing to duck for" in fbody)
dms = open(os.path.join(REPO, "src", "sh1_dms.c"),
           encoding="utf-8", errors="replace").read()
check("A3 front 4: the post-completion guard (the entry deferral)",
      "W183-F4: THE POST-COMPLETION GUARD" in dms and
      "sem_msg_completion_jump(p, step);" in dms and
      dms.count("sem_msg_completion_jump(p, step);") == 2 and
      "deferred to the message's completion tick" in dms)
check("A4 front 4: the same-fn branch-pair law at sem_msg_at "
      "(the else-side row under the flags-FALSE default)",
      "W183-F4: THE SAME-FN BRANCH PAIR" in dms and
      "the pair's else side (last in src)" in dms)

# ---------------------------------------------------------------- B
print("== B. THE C HARNESS (front 3 — the exact completion) ==")
HARNESS = r"""
/* the fog_poc.c include order VERBATIM (src/fog_poc.c:17-24): the
 * platform TU's _POSIX_C_SOURCE must precede every glibc header. */
#define main sh1_main_unused
#include "%REPO%/src/sh1_platform.c"
#include "%REPO%/src/sh1_perf.c"
#include "%REPO%/src/sh1_json.c"
#include "%REPO%/src/sh1_inflate.c"
#include "%REPO%/src/sh1_math.c"
#include "%REPO%/src/sh1_scene.c"
#undef main
#include "%REPO%/src/sh1_audio.c"
#include "%REPO%/src/sh1_bgm.c"
const char *sh1_main_glb_dir(void) { return 0; }
int sh1_log_verbose(void) { return 0; }
/* W183-F3: the data-only fire (sfxId 4471 — NO payload registered — the
 * UFO2 tail class) must COMPLETE the engine's Sd_XaAudioPlayTaskAdd
 * (sd_call.c:828-844) minus the audible voice. */
int main(void) {
    int r = sh1_audio_dialogue_xa_fire(4471);
    printf("FIRE r=%d chk=%d load=%d pend=%d queued=%d vol=%d toset=%d"
           " stream=%.1f voices=%d\n",
           r, sh1_audio_dialogue_xa_check(), g_xaLoadTicks,
           g_xaTaskPending, g_xaIdxQueued, g_xaVol, g_xaVolToSet,
           g_dlgStreamLeft, g_voiceCount);
    printf("DUCK master=%d\n", sh1_bgm_vol_target());
    for (int t = 1; t <= 36; t++) {
        sh1_audio_dialogue_xa_clock(1.0 / 30.0);
        printf("T%02d chk=%d stop=%d load=%d idx=%d vol=%d"
               " stream=%.1f\n",
               t, sh1_audio_dialogue_xa_check(), g_xaStopTicks,
               g_xaLoadTicks, g_xaIdxEngine, g_xaVol, g_dlgStreamLeft);
    }
    return 0;
}
""".replace("%REPO%", REPO)

with tempfile.TemporaryDirectory(prefix="w183_f3_") as tmp:
    hp = os.path.join(tmp, "harness.c")
    open(hp, "w").write(HARNESS)
    exe = os.path.join(tmp, "harness")
    comp = subprocess.run(
        ["cc", "-O2", "-std=c99", "-Wall", "-Wextra",
         "-Wno-unused-parameter", "-D_POSIX_C_SOURCE=200809L",
         "-I", os.path.join(REPO, "src"), hp, "-lm", "-o", exe],
        capture_output=True, text=True)
    if comp.returncode != 0:
        check("B0 the harness compiles from the real sources", False,
              comp.stderr[-300:])
    else:
        check("B0 the harness compiles from the real sources", True)
        run = subprocess.run([exe], capture_output=True, text=True)
        log = (run.stdout or "") + (run.stderr or "")
        m = re.search(r"FIRE r=(-?\d+) chk=(\d+) load=(\d+) pend=(\d+)"
                      r" queued=(\d+) vol=(\d+) toset=(\d+)"
                      r" stream=([\d.]+) voices=(\d+)", log)
        check("B1 the fire tick reads XaPlaying (the :840 sync write —"
              " r=-1 the no-slot marker, the twin armed)",
              m and m.group(1) == "-1" and m.group(2) == "1" and
              m.group(3) == "8" and m.group(4) == "1" and
              m.group(5) == "4471" and
              m.group(6) == "83" and m.group(7) == "83" and
              m.group(8) == "32.0" and m.group(9) == "0",
              (m.groups() if m else "no FIRE line"))
        md = re.search(r"DUCK master=(\d+)", log)
        check("B2 NO duck (the audible line's own arm — the data-only "
              "line is silent; the BGM master stays full scale)",
              md and md.group(1) == "40", md.group(1) if md else "?")
        rows = re.findall(r"T(\d+) chk=(\d+) stop=(\d+) load=(\d+)"
                          r" idx=(\d+) vol=(\d+) stream=([-\d.]+)", log)
        # W188 amendment (PRV2/PRV5 verified): the PR #933 law — the
        # FadeOut state runs its tick body BEFORE the <2 advance
        # (sd_call.c:1094-1103) — makes the data-only fire's stop walk
        # 4 ticks from standing volume 0 (old law: 3), so the Cleanup
        # lands T04, the load walk's StartRead/EnableAudio land
        # T11/T12.
        # W187-CLK: the length window is anchored at EnableAudio (the
        # engine resets the tracking there — sd_call.c:971-972 — and
        # the expiry needs the pool idle, :1785-1796), so the 32-VBlank
        # countdown starts the tick AFTER the walk (T13, the successor
        # of the T12 EnableAudio edge): it reaches 0.0 at T28 (16 ticks
        # x 2 VBlanks at the harness's 1/30 dt), arms the auto-stop at
        # T29, and the 7-tick stop walk (from the serial vol 83) runs
        # T30..T36 — the Cleanup closes the twin at T36. The old
        # fire-anchored ticks (T16/T17/T25 on main) ran the countdown
        # CONCURRENTLY with the task-pool walk — the engine's own law
        # can not.
        r3 = [r for r in rows if r[0] == "04"]
        r10 = [r for r in rows if r[0] == "11"]
        r11 = [r for r in rows if r[0] == "12"]
        r28 = [r for r in rows if r[0] == "28"]
        r29 = [r for r in rows if r[0] == "29"]
        r36 = [r for r in rows if r[0] == "36"]
        check("B3 the stop walk's Cleanup clears the idx (T04: chk=2"
              " LoadPending, idx=0)", r3 and r3[0][1] == "2" and
              r3[0][4] == "0")
        check("B4 the proceed tick (T11: chk=3 AudioTaskPending — the "
              "page's XA-load hold releases exactly here)",
              r10 and r10[0][1] == "3")
        check("B5 the EnableAudio re-key (T12: chk=1 XaPlaying — the "
              "line's own window opens)", r11 and r11[0][1] == "1" and
              r11[0][4] == "4471")
        check("B6 the 32-VBlank stream from EnableAudio (T28: stream=0.0"
              " — the clock expires; the W187-CLK anchor, #933's walk)",
              r28 and r28[0][6] == "0.0",
              r28[0][6] if r28 else "no T28")
        check("B7 the line-end auto-stop arms (T29: the stop walk from "
              "the serial vol 83 — the engine's executor tail law)",
              r29 and r29[0][2] == "7" and r29[0][5] == "83",
              (r29[0][2], r29[0][5]) if r29 else "no T29")
        check("B8 the auto-stop's Cleanup closes the twin (T36: chk=0"
              " None — the ladder walks fully out)",
              r36 and r36[0][1] == "0" and r36[0][4] == "0",
              (r36[0][1], r36[0][4]) if r36 else "no T36")

# ---------------------------------------------------------------- C
print("== C. THE DATA LAW (front 4 — driver_semantics.json) ==")
ds = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json"),
                    encoding="utf-8"))
g1 = ds["drivers"]["GARAGE1"]
ss = [r for r in g1.get("stepSet", []) if r.get("step") == 6]
check("C1 the stepSet row @6 -> 8 with the engine's own `!= 6` guard",
      len(ss) == 1 and ss[0].get("target") == 8 and
      "sysStateSteps[0] != 6" in (ss[0].get("guard") or "") and
      "!Savegame_EventFlagGet(EventFlag_204)" in (ss[0].get("guard") or ""),
      ss[0].get("guard") if ss else "no row")
msgs = {(m.get("step"), m.get("msgIdx")): m for m in g1.get("msgs", [])}
check("C2 the msgs rows 24@6 / 26@7 (the in-fn sites)",
      (6, 24) in msgs and (7, 26) in msgs)
pair = [m for m in g1.get("msgs", []) if m.get("step") == 28]
check("C3 the step-28 same-fn branch pair (38 = the if-body, 44 = the"
      " else — the flags 396/397/398 triple, map5_s03_2.c:510-522)",
      len(pair) == 2 and {m.get("msgIdx") for m in pair} == {38, 44} and
      len({m.get("fn") for m in pair}) == 1)

# ---------------------------------------------------------------- D
print("== D. THE E2E (the staged room GLBs) ==")


def stage():
    """the corpus recipe (WORKLOG.md:395 / corpus_recipe.md §1): the
    two rooms + the DMS embed; idempotent (reuses staged GLBs)."""
    have = all(os.path.isfile(os.path.join(GLBS, r + ".glb"))
               for r in ROOMS)
    if have or not os.path.isdir(os.path.join(RIP, "BG")):
        return have
    env = dict(os.environ)
    env["SH1_DECOMP"] = DECOMP
    r1 = subprocess.run(
        ["python3", os.path.join(REPO, "tools", "ipd2gltf.py"),
         "--input", os.path.join(RIP, "BG"), "--output", GLBS,
         "--rooms", ",".join(ROOMS), "--search-roots",
         os.path.join(RIP, "TIM")],
        cwd=REPO, env=env, capture_output=True, text=True, timeout=900)
    r2 = subprocess.run(
        ["python3", os.path.join(REPO, "tools", "glb_dms_embed.py"),
         "--glb-dir", GLBS],
        cwd=REPO, env=env, capture_output=True, text=True, timeout=900)
    ok = all(os.path.isfile(os.path.join(GLBS, r + ".glb"))
             for r in ROOMS)
    if not ok:
        print("     (staging log tail: %s / %s)" %
              ((r1.stdout or r1.stderr or "")[-200:].replace("\n", " "),
               (r2.stdout or r2.stderr or "")[-200:].replace("\n", " ")))
    return ok


def runbin(room, dms, secs, env_extra=None):
    env = dict(os.environ)
    env["SH1_DECOMP"] = DECOMP
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [BIN, "--glb", os.path.join(GLBS, room + ".glb"),
         "--cutscene", dms, "--shot", "t=%d" % secs],
        cwd=REPO, env=env, capture_output=True, text=True,
        timeout=900)


if not stage():
    print("  SKIP (no staged room GLBs and no rip to stage from — "
          "the A/B/C layers still gate)")
else:
    # D1: ENDC — the two data-only tail lines COMPLETE + the walk ends.
    p = runbin("ER03FD", "ENDC", 200, {"FOGPOC_VERBOSE": "1"})
    log = (p.stdout or "") + (p.stderr or "")
    check("D1 ENDC's tail 4814 fires the data-only COMPLETION (the "
          "print's law: the task-pool arm, the line silent)",
          "sfxId 4814: no payload staged" in log and
          "the fire COMPLETES" in log)
    check("D2 ENDC's tail 4815 fires the completion too",
          "sfxId 4815: no payload staged" in log)
    check("D3 ENDC still walks to the END (the completions never "
          "wedge the walk)", "the END:" in log and p.returncode == 0)

    # D2: GARAGE1 — the three msg sites.
    p = runbin("ER0200", "GARAGE1", 100,
               {"FOGPOC_STEPTRACE": "1", "FOGPOC_CUTTRACE": "1"})
    log = (p.stdout or "") + (p.stderr or "")
    steps = re.findall(r"\[steptrace\] step=(-?\d+) fn=\d+ timer=[-\d.]+"
                       r" msgIdx=(-?\d+)", log)
    n24 = sum(1 for s, m in steps if s == "6" and m == "24")
    n7 = sum(1 for s, m in steps if s == "7")
    n44 = sum(1 for s, m in steps if s == "28" and m == "44")
    n38 = sum(1 for s, m in steps if s == "28" and m == "38")
    check("D4 msg 24 fires at step 6 (the post-completion deferral — "
          "the message displays before the jump)", n24 > 5, "rows: %d" % n24)
    check("D5 the 6->8 skip fires on the message's COMPLETION tick "
          "(the engine's `steps != 6` guard — the post-completion "
          "print, not the entry-tick fast-forward)",
          "the post-completion SysWork_StateStepSet(0, 8)" in log)
    check("D6 step 7 (msg 26) NEVER visited — the engine's own "
          "flag-204 skip (map5_s03_2.c:376-381: `!EventFlag_204` on a "
          "fresh game; the guard fires only AFTER msg 24 completes)",
          n7 == 0, "step-7 rows: %d" % n7)
    check("D7 msg 44 fires at step 28 (the ELSE row of the 396/397/398 "
          "triple — the all-flags-FALSE default)", n44 > 5,
          "rows: %d" % n44)
    check("D8 msg 38 (the if-body row) does NOT fire under the "
          "flags-FALSE default", n38 == 0, "rows: %d" % n38)
    check("D9 GARAGE1 still walks to the END", "the END:" in log and
          p.returncode == 0)

print("=" * 72)
if fails:
    print("w183_xatails_test: %d FAIL" % len(fails))
    sys.exit(1)
print("w183_xatails_test: ALL PASS")
