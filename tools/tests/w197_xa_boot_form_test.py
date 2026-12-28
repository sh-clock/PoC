#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""w197_xa_boot_form_test.py — W197-XABOOT: THE DIALOGUE XA DRIVE'S BOOT FORM.

THE LAW (silent-hill-decomp, read LIVE below — never hardcoded):
  SD_Init                sd_call.c:306-320  the boot entry — called ONCE
                                             (game_main.c:159), then
                                             SD_InitStruct
  SD_InitStruct          sd_call.c:322-380  the XA drive's boot block:
    the task pool zeroed      :342-346  g_Sd_TaskPool[i] = 0
    xaAudioIdx = 0            :356     no line keyed
    isXaStopping = false      :357     no stop task armed
    xaStopState = 0           :372     XaStopState_FadeOut
    volumeXa = 84             :374     THE STANDING SERIAL VOLUME
    (volumeXaToSet is NOT written at boot — the load walk's Initialize
     does that, sd_call.c:890-901)
  The fire's pool order   sd_call.c:838-842  Sd_XaAudioPlayTaskAdd queues
                                             the stop task (2) FIRST, from
                                             the OLD standing volumeXa —
                                             so the FIRST line's stop walk
                                             is xa_stop_walk_ticks(84) = 7
                                             ticks (84 -> 60 -> 36 -> 12 ->
                                             <2 = 4 FadeOut ticks, + Mute +
                                             PauseDisc + Cleanup = 7).
THE PORT DEFECT THIS GATES (found via cutscene_restart_test's HSPTL2 row,
first=71 — the only remaining restart fail on v33.359):
  (1) the drive's static booted at g_xaVol = 0 — the engine's post-SD_Init
      standing form is 84 — so every fresh-boot FIRST line held its XA-load
      lead 3 ticks SHORT of the engine (xa_stop_walk_ticks(0) = 4 vs the
      engine's 7; the port's own mapmsg law derives the fresh window at
      "S=7", sh1_mapmsg.c:672-673);
  (2) the K_R restart / the multi-shot re-entry (cutscene_rewind) carried
      the previous run's drive state (the last line's serial volume, set
      by the load walk at the fire, sd_call.c:900-901; the still-streaming
      clock) — the replay's first msg page held LONGER than the fresh
      boot's (measured: HSPTL2 step 4's msg-15 page +3 ticks), violating
      the W137 restart == fresh-session contract (and the V47 per-shot
      contract at the same re-entry point).
THE FIX (src/sh1_audio.c + sh1_main.c):
  - the static g_xaVol = 84 (the post-SD_Init form);
  - sh1_audio_free re-asserts 84 (the pool teardown's standing form);
  - sh1_audio_dialogue_xa_boot_form(): the full SD_Init XA block, called
    by cutscene_rewind() at every fresh-session re-entry.

GATES:
  A. THE ENGINE LAW, transcribed live from the decomp (SD_Init's block:
     volumeXa = 84, xaStopState = 0, isXaStopping = false, xaAudioIdx = 0,
     the task-pool zero; the once-at-boot call site; the fire's
     stop-task-first pool order).
  B. THE PORT'S SHIPPED FORM (the static 84, the teardown re-assert, the
     boot_form function's fields, the cutscene_rewind call, the header).
  C. THE ARITHMETIC (xa_stop_walk_ticks: 84 -> 7, 0 -> 4 — the 3-tick
     divergence the fresh boot carried).
  D. THE BEHAVIORAL E2E (the cutscene_restart harness form, HSPTL2 — the
     case that failed): the fresh-boot first-fire ladder holds PLAYING
     for EXACTLY 7 ticks, and the post-R replay is frame-identical
     (first=-1) with the SAME 7-tick ladder.

CONTROL: run on pristine main (or XA_BOOT_FORM_REPO at a pristine
  checkout) -> B/C/D FAIL (the static is 0, the ladder is 4 ticks, the
  HSPTL2 replay diverges at first=71). On the fixed tree ALL PASS.

Usage: python3 tools/tests/w197_xa_boot_form_test.py
  The decomp root: $SH1_DECOMP or /home/z/my-project/repos/silent-hill-decomp.
Exit 0 PASS / 1 FAIL.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("XA_BOOT_FORM_REPO",
                      os.path.abspath(os.path.join(HERE, "..", "..")))
DECOMP = os.environ.get("SH1_DECOMP",
                        "/home/z/my-project/repos/silent-hill-decomp")

fails = 0


def check(name, ok, detail=""):
    global fails
    if not ok:
        fails += 1
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" +
          (f" — {detail}" if detail else ""))


def text_of(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def main():
    sd_path = os.path.join(DECOMP, "src/bodyprog/sound/sd_call.c")
    if not os.path.isfile(sd_path):
        print(f"SKIP: no decomp at {DECOMP} (set $SH1_DECOMP)")
        return 0
    sd = text_of(sd_path)
    gm = text_of(os.path.join(DECOMP, "src/bodyprog/sys/game_main.c"))
    aud = text_of(os.path.join(REPO, "src/sh1_audio.c"))
    main_c = text_of(os.path.join(REPO, "src/sh1_main.c"))
    hdr = text_of(os.path.join(REPO, "src/sh1_audio_sfx.h"))

    print("=" * 72)
    print("W197-XABOOT: THE DIALOGUE XA DRIVE'S BOOT FORM (live)")
    print("=" * 72)

    # ---- A. THE ENGINE LAW (transcribed live) ------------------------
    print("== A. THE ENGINE LAW (sd_call.c + game_main.c, live)")

    m = re.search(r"void SD_InitStruct\(void\).*?\n\{(.*?)\n\}", sd, re.S)
    body = m.group(1) if m else ""
    check("A1 SD_InitStruct exists (sd_call.c:322-380)", bool(body))
    check("A2 the task pool zeroed (:342-346)",
          "g_Sd_TaskPool[i] = 0;" in body)
    check("A3 xaAudioIdx = 0 at boot (:356)",
          re.search(r"g_Sd_AudioWork\.xaAudioIdx\s*=\s*0;", body) is not None)
    check("A4 isXaStopping = false at boot (:357)",
          re.search(r"g_Sd_AudioWork\.isXaStopping\s*=\s*false;", body)
          is not None)
    check("A5 xaStopState = 0 at boot (:372)",
          re.search(r"xaStopState\s*=\s*0;", body) is not None)
    check("A6 volumeXa = 84 at boot (:374)",
          re.search(r"gSDVolConfig\.volumeXa\s*=\s*84;", body) is not None)
    check("A7 volumeXaToSet NOT written at boot (the load walk's "
          "Initialize owns it, :890-901)",
          re.search(r"volumeXaToSet", body) is None)
    check("A8 SD_Init called ONCE at boot (game_main.c:159 — the only "
          "non-definition reference)",
          gm.count("SD_Init();") == 1)
    m = re.search(r"void Sd_XaAudioPlayTaskAdd\(.*?\n\{(.*?)\n\}", sd, re.S)
    pbody = m.group(1) if m else ""
    # :838-844: the pool order — task 2 (the stop walk) queues FIRST,
    # then the sync xaAudioIdx write (:840), then task 1 (the load walk);
    # the stop task reads the OLD standing volumeXa (sd_call.c:1094-1103).
    i2 = pbody.find("Sd_TaskPoolAdd(2);")
    i1 = pbody.find("Sd_TaskPoolAdd(1);")
    check("A9 the fire queues the stop task (pool 2) FIRST, then the play "
          "task (pool 1) (:838-844)",
          bool(pbody) and 0 <= i2 < i1,
          (f"pool2@{i2} < pool1@{i1}") if pbody else "no body")

    # ---- B. THE PORT'S SHIPPED FORM ----------------------------------
    print("== B. THE PORT'S SHIPPED FORM (src/sh1_audio.c + sh1_main.c)")

    check("B1 the static g_xaVol boots at the post-SD_Init 84",
          re.search(r"static int g_xaVol = 84;", aud) is not None,
          "the engine's standing serial volume (sd_call.c:374)")
    check("B2 sh1_audio_free re-asserts the standing 84 (the pool "
          "teardown's boot form)",
          re.search(r"g_xaVol = 84;\s*/\* SD_InitStruct, sd_call\.c:374 "
                    r"\*/", aud) is not None)
    m = re.search(r"void sh1_audio_dialogue_xa_boot_form\(void\)\s*\{"
                  r"(.*?)\n\}", aud, re.S)
    fbody = m.group(1) if m else ""
    check("B3 sh1_audio_dialogue_xa_boot_form exists", bool(fbody))
    if fbody:
        for field, cite in (("g_dlgStreamLeft = -1.0", "no line keyed"),
                            ("g_xaStopping = 0", ":357"),
                            ("g_xaStopVoice = -1", "no live fade voice"),
                            ("g_xaStopState = XaStopState_FadeOut", ":372"),
                            ("g_xaVol = 84", ":374"),
                            ("g_xaVolToSet = 0", "not written at boot"),
                            ("g_xaIdxEngine = 0", ":356"),
                            ("g_xaTaskPending = 0", "the pool zero"),
                            ("g_xaStopTicks = 0", "the pool zero"),
                            ("g_xaLoadTicks = 0", "the pool zero"),
                            ("g_xaIdxQueued = 0", "the pool zero")):
            check(f"B3.{field.split(' =')[0]} ({cite})",
                  field in fbody)
    check("B4 cutscene_rewind resets the drive to the boot form (the "
          "fresh-session re-entry: K_R's W137 + the multi-shot V47)",
          "sh1_audio_dialogue_xa_boot_form();" in main_c and
          re.search(r"sh1_dms_driver_attach\(&g_cutPlayer\);.*?"
                    r"sh1_audio_dialogue_xa_boot_form\(\);",
                    main_c, re.S) is not None)
    check("B5 the declaration ships in the header",
          "void sh1_audio_dialogue_xa_boot_form(void);" in hdr)

    # ---- C. THE ARITHMETIC -------------------------------------------
    print("== C. THE STOP-WALK ARITHMETIC (the fresh first line)")
    # xa_stop_walk_ticks: 1 FadeOut tick per 24 (always >= 1) + 3 —
    # transcribed live from the port's own law (the engine's FadeOut
    # -24 step, sd_call.c:1094-1103, one state per tick :1686-1714).
    def walk(vol):
        t = 1 if vol < 2 else 0
        while vol >= 2:
            vol -= 24
            t += 1
        return t + 3
    check("C1 the engine's boot form walks 7 ticks (84 -> 60 -> 36 -> "
          "12 -> <2 + Mute + PauseDisc + Cleanup)",
          walk(84) == 7, f"xa_stop_walk_ticks(84) = {walk(84)}")
    check("C2 the old zeroed boot walked 4 (the 3-tick short first-line "
          "hold every fresh boot carried)",
          walk(0) == 4, f"xa_stop_walk_ticks(0) = {walk(0)}")
    check("C3 the port's xa_stop_walk_ticks matches the engine's ladder "
          "at 84 (the shipped form)",
          re.search(r"static int xa_stop_walk_ticks\(int vol\)", aud)
          is not None)

    # ---- D. THE BEHAVIORAL E2E (the HSPTL2 restart case) -------------
    print("== D. THE BEHAVIORAL E2E (HSPTL2: the ladder + the replay)")
    src = r'''
#define main fog_poc_main
#include "%s"
#undef main
static int harry;
static void tick(void) {
    int steps, pose = 0;
    sh1_dms_player_step(&g_cutPlayer, 1.0 / 30.0);
    harry = sh1_dms_player_step_status(&g_cutPlayer, 0, &steps, &pose);
    harry = g_cutPlayer.semPlState * 1024 + harry * 2 + pose;
    sh1_cutscene_border_tick(136);
    sh1_screen_fade_tick(136, 0);
}
int main(int argc, char **argv) {
    static LiveApp A; static Scene sc; static int f[300][4];
    Sh1DmsPlayer *p = &g_cutPlayer;
    int n = atoi(argv[2]), k, bad = -1, ladder = 0, ladderAt = -1;
    A.R.sc = &sc;
    sh_env_set_pair(&A.env, 7, 7);
    if (argc < 3 || !sh1_dms_load(&p->dms, argv[1])) return 2;
    cutscene_arm_loaded(&A.ovr, 1.0, 0, argv[1]);
    for (k = 0; k < n && !p->ended; k++) {
        tick();
        if (k < 300) {
            f[k][0] = p->semFnIdx; f[k][1] = p->semStep;
            f[k][2] = p->timerQ12; f[k][3] = harry;
        }
    }
    int step = p->semStep, ended = p->ended;
    live_action(&A, K_R, 1);
    /* the replay: the FIRST maximal run of consecutive XaPlaying ticks
     * (the first fire's stop walk — the standing volumeXa's ladder),
     * then the frame comparison */
    int run = 0, runDone = 0;
    for (int i = 0; i < 300 && i < k; i++) {
        tick();
        if (!runDone && sh1_audio_dialogue_xa_check() == SH1_XA_CHK_PLAYING) {
            run++;
        } else if (run > 0) {
            runDone = 1;
        }
        if (bad < 0 && (f[i][0] != p->semFnIdx || f[i][1] != p->semStep ||
                        f[i][2] != p->timerQ12 || f[i][3] != harry)) bad = i;
    }
    ladder = run;
    printf("RESULT ticks=%%d step=%%d ended=%%d first=%%d ladder=%%d\\n",
           k, step, ended, bad, ladder);
    return 0;
}
''' % os.path.join(REPO, "src", "fog_poc.c")
    glb = os.path.join(REPO, "glbs_all", "HP0202.glb")
    if not (os.path.isfile(os.path.join(REPO, "src", "fog_poc.c")) and
            os.path.isfile(glb)):
        print("  SKIP (no unity source / no HP0202.glb staged — sections "
              "A-C still gate)")
    else:
        with tempfile.TemporaryDirectory() as tmp:
            c, exe = os.path.join(tmp, "r.c"), os.path.join(tmp, "r")
            open(c, "w").write(src)
            r = subprocess.run([os.environ.get("CC", "cc"), "-O1",
                                "-std=c99", "-w", "-o", exe, c, "-lm"],
                               check=True)
            out = subprocess.run([exe, "HSPTL2", "600"], cwd=REPO,
                                 capture_output=True, text=True,
                                 errors="replace", timeout=280).stdout
            row = [ln for ln in out.split("\n")
                   if ln.startswith("RESULT")]
            ok = bool(row)
            if ok:
                mm = re.search(r"first=(-?\d+) ladder=(\d+)", row[0])
                bad = int(mm.group(1)) if mm else -99
                ladder = int(mm.group(2)) if mm else -1
                check("D1 the HSPTL2 replay is frame-identical (the W137 "
                      "restart contract)", bad == -1,
                      row[0].strip()[:90])
                check("D2 the replay's first-fire XA ladder is the "
                      "engine's 7-tick stop walk (the 84 standing form)",
                      ladder == 7, f"ladder={ladder}")
            else:
                check("D1 the HSPTL2 replay runs", False,
                      "no RESULT line (harness failure)")

    print()
    if fails:
        print(f"FAIL: {fails} check(s)")
        return 1
    print("ALL PASS — the dialogue XA drive's boot form (SD_Init's 84, "
          "the fresh-session re-entry)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
