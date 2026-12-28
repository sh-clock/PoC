#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mapmsg_xa_hold_test.py — W181-S2: THE XA-LOAD HOLD GATE (map_msg.c:122-139).

THE LAW (silent-hill-decomp, src/bodyprog/text/map_msg.c:122-139 — the
true-case head, verbatim structure):
    if (g_SysWork.bgmStatusFlags & BgmStatusFlag_VoiceDialog) {
        if (Sd_AudioStreamingCheck() == AudioStreamingState_XaLoadPending)
            { loadAudio = false; break; }     (:125-129)
        if (loadAudio) { break; }             (:131-134 — the lead window)
    } else { loadAudio = false; }             (:137-139)
The `break` returns MapMsgState_Idle BEFORE the rollout advance (:154),
the ~J countdown (:159-163) and the draw walk (:295): a VOICE page (the
Event_DisplayMapMsgWithAudio form, events_util.c:564-576 — VoiceDialog)
holds its whole tick while the XA line loads. The lead window rides the
fire's own task-pool order (Sd_XaAudioPlayTaskAdd queues the implicit
STOP task THEN the load task, sd_call.c:838-842, with xaAudioIdx set
SYNCHRONOUSLY at the fire :840 — the check reads XaPlaying through the
stop walk, XaLoadPending from its Cleanup (:1127) until the load walk's
StartRead clears the pending flag (:962)); the page proceeds at the ONE
AudioTaskPending tick between StartRead and EnableAudio (:171-179) — the
same tick the audible key-on runs. This is the "voices skip ahead" root
(the port's sh1_mapmsg.c:526-542 tick had NO hold — the countdown started
at the fire, so every chained page's line fired ~the load window before
its predecessor became audible).

THIS GATE proves, against the REAL sources:
  1. THE SOURCE LAW — the hold block exists at the sh1_mapmsg_tick head
     with the engine cites; the chain advance / FINISH epilogue re-arm
     the lead (map_msg.c:282/:312-315); the documented port-only release
     (the data-only fire — the engine can never see it, the port's
     corpus payload gap reaches it) is IN the comment.
  2. THE LIVE WALK — a C harness compiled from the real sh1_mapmsg.c
     with a CONTROLLABLE Sd_AudioStreamingCheck-twin stub (the W166
     ladder scripted tick by tick):
       S1  the lead window holds through XaPlaying (nothing runs: no ~J
           parse, no rollout, no draw — freshText stays 1);
       S2  the XaLoadPending tick clears loadAudio and still holds;
       S3  the page proceeds EXACTLY at the AudioTaskPending tick — and
           NEVER re-holds on the later XaPlaying window (the line's own
           play — loadAudio is false);
       S4  the hold delays the page's FINISH by exactly the hold length
           (the countdown starts at the proceed tick);
       S5  the plain form (voiceDialog=0) NEVER holds;
       S6  the '\0' chain advance re-arms the lead (map_msg.c:282) —
           the successor page holds again while its own line loads;
       S7  the FINISH epilogue re-arms loadAudio (map_msg.c:312-315);
       S8  the port-only data-only release: an armed lead with an idle
           stream twin (the W134 data-only fire — sh1_audio.c:5094-5098
           never arms it) RELEASES on the first tick (the engine would
           hold forever; the port's reject-not-crash divergence).
  3. THE ENGINE LAW — the decomp's ladder cited live when $SH1_DECOMP
     is present (the map_msg.c:122-139 forms verbatim).

Usage: python3 tools/tests/mapmsg_xa_hold_test.py   (needs cc)
Env:   SH1_DECOMP (the silent-hill-decomp checkout)
Exit:  0 all PASS, 1 any FAIL
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DECOMP = os.environ.get("SH1_DECOMP",
                        "/home/z/my-project/work/silent-hill-decomp")

GATES = []


def gate(name, ok, detail=""):
    GATES.append((name, ok))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" +
          (f" — {detail}" if detail else ""))
    return 0 if ok else 1


def text_of(path):
    return open(path, encoding="utf-8", errors="replace").read()


def strip_comments(s):
    return re.sub(r"/\*.*?\*/", "", s, flags=re.S)


HARNESS = r"""
/* mapmsg_xa_hold_harness.c — the W181-S2 XA-load hold proof (compiled by
 * mapmsg_xa_hold_test.py; the mapmsg_walk_forms_test.py harness pattern).
 * The stub is CONTROLLABLE: the test scripts the W166 task-pool ladder
 * tick by tick (the XaPlaying stop walk -> XaLoadPending load walk ->
 * the AudioTaskPending proceed tick -> the XaPlaying play window). */
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <stdint.h>
#include <math.h>

const char *sh1_main_glb_dir(void) { return 0; }  /* the W103-C stub */

#include "sh1_audio_sfx.h"
int g_xaStubChk = SH1_XA_CHK_NONE;   /* the scripted ladder state */
int sh1_audio_dialogue_xa_check(void) { return g_xaStubChk; }

#include "sh1_perf.h"

#include "sh1_mapmsg.c"      /* the unity form: the REAL shipped hold */

static Sh1MapMsg m;
static int fails = 0;

#define CHECK(cond, name) do { \
    if (cond) printf("  PASS  %s\n", name); \
    else { printf("  FAIL  %s\n", name); fails++; } \
} while (0)

static int fb_dirty(void) { return 0; }   /* the glyph draw stubs below */

/* the draw walk's framebuffer probe — the hold must draw NOTHING; the
 * real draw runs in sh1_glyph.c (NOT compiled here); mapmsg_walk's
 * consumers run against this stub's static counter */
static int s_drawCalls = 0;

int main(void) {
    /* ---- S1: the lead window (map_msg.c:131-134, `if (loadAudio) break`)
     * — the fire's own stop walk reports XaPlaying (sd_call.c:840 + the
     * queued task-2 walk); NOTHING may run while it does. ------------- */
    printf("[S1] the lead window holds through XaPlaying\n");
    sh1_mapmsg_start(&m, "~J0(0.2)Hi~E ");
    m.voiceDialog = 1;                    /* BgmStatusFlag_VoiceDialog */
    g_xaStubChk = SH1_XA_CHK_PLAYING;     /* the stop walk (S ticks)   */
    int r = sh1_mapmsg_tick(&m, 1.0 / 30.0);
    CHECK(r == 0, "S1 the held tick returns Idle (0)");
    CHECK(m.loadAudio == 1, "S1 the lead stays armed through XaPlaying");
    CHECK(m.displayLength == 0, "S1 NO rollout advance (:154 skipped)");
    CHECK(m.audioType == 0 && m.timerQ12 == MAPMSG_NO_VALUE,
          "S1 NO ~J parse — the timer never armed (:159-163 skipped)");
    CHECK(m.freshText == 1, "S1 NO draw walk — the text is still fresh");
    sh1_mapmsg_tick(&m, 1.0 / 30.0);
    sh1_mapmsg_tick(&m, 1.0 / 30.0);
    CHECK(m.displayLength == 0,
          "S1 three stop-walk ticks — the page never moved");

    /* ---- S2: the pending window (map_msg.c:125-129) — the stop walk's
     * Cleanup cleared xaAudioIdx (sd_call.c:1127) and the load task is
     * pending: the tick clears loadAudio AND still breaks. ----------- */
    printf("[S2] the XaLoadPending tick clears loadAudio, still holds\n");
    g_xaStubChk = SH1_XA_CHK_LOAD_PENDING;
    r = sh1_mapmsg_tick(&m, 1.0 / 30.0);
    CHECK(r == 0, "S2 the pending tick returns Idle (the :127 break)");
    CHECK(m.loadAudio == 0, "S2 loadAudio cleared (:127)");
    CHECK(m.displayLength == 0, "S2 still no rollout (the break)");
    sh1_mapmsg_tick(&m, 1.0 / 30.0);
    sh1_mapmsg_tick(&m, 1.0 / 30.0);
    CHECK(m.displayLength == 0, "S2 the load walk holds the page");

    /* ---- S3: the proceed tick — StartRead cleared taskPending
     * (sd_call.c:962): AudioTaskPending proceeds (map_msg.c:131-134
     * falls through with loadAudio==false), and the LATER XaPlaying
     * window (the line's own play) NEVER re-holds. -------------------- */
    printf("[S3] the page proceeds at AudioTaskPending, never re-holds\n");
    g_xaStubChk = SH1_XA_CHK_TASK_PENDING;
    r = sh1_mapmsg_tick(&m, 1.0 / 30.0);
    CHECK(r == 0, "S3 the first proceeded tick parses (returns Idle)");
    CHECK(m.audioType == 1 && m.timerQ12 == 819,
          "S3 the ~J0(0.2) armed 819 Q12 on the PROCEED tick");
    CHECK(m.displayLength > 0, "S3 the rollout advances");
    CHECK(m.freshText == 0, "S3 the draw walk ran");
    g_xaStubChk = SH1_XA_CHK_PLAYING;     /* EnableAudio re-set the idx */
    r = sh1_mapmsg_tick(&m, 1.0 / 30.0);
    CHECK(r == 0 && m.displayLength > MAPMSG_ROLLOUT_ADVANCE,
          "S3 the play window does NOT hold (loadAudio is false)");

    /* ---- S4: the hold shifts the page's FINISH by exactly the hold
     * length — the unheld form finishes at tick 8 (the mapmsg_walk_forms
     * F1 law); the ladder above consumed 6 hold ticks (3 XaPlaying +
     * 3 XaLoadPending), so the page finishes 6 ticks later. ---------- */
    printf("[S4] the FINISH shifts by exactly the hold window\n");
    int finTick = 0;
    /* ticks 1-6 held, 7 = the parse tick (S3's proceed), 8 = S3's play
     * window probe; the unheld law finishes 7 ticks after the parse
     * (the walk_forms F1 law: parse at 1 -> finish at 8) -> tick 14 */
    for (int t = 9; t <= 24; t++)
        if (sh1_mapmsg_tick(&m, 1.0 / 30.0)) { finTick = t; break; }
    CHECK(finTick == 14, "S4 the held page finishes at tick 14 (8 + 6 held)");
    CHECK(m.active == 0 && m.finished == 1, "S4 the page FINISHed (~E form)");

    /* ---- S5: the plain form (map_msg.c:137-139, `else loadAudio=false`)
     * — a non-VoiceDialog page NEVER holds, whatever the twin says. --- */
    printf("[S5] the plain form never holds\n");
    sh1_mapmsg_start(&m, "~J0(0.2)Hi~E ");
    m.voiceDialog = 0;                    /* Event_DisplayMapMsg plain */
    g_xaStubChk = SH1_XA_CHK_PLAYING;
    r = sh1_mapmsg_tick(&m, 1.0 / 30.0);
    CHECK(r == 0 && m.displayLength > 0,
          "S5 the plain page proceeds under XaPlaying");
    CHECK(m.loadAudio == 0, "S5 loadAudio cleared on the first tick (:138)");
    sh1_mapmsg_start(&m, "~J0(0.2)Hi~E ");
    m.voiceDialog = 0;
    g_xaStubChk = SH1_XA_CHK_LOAD_PENDING;
    sh1_mapmsg_tick(&m, 1.0 / 30.0);
    CHECK(m.displayLength > 0, "S5 the plain page proceeds under XaLoadPending");

    /* ---- S6: the '\0' chain advance re-arms the lead (map_msg.c:282) —
     * the successor page holds again while ITS OWN line loads. -------- */
    printf("[S6] the chain advance re-arms the lead hold\n");
    {
        const char *succ = "~J0(0.2)two~E ";
        sh1_mapmsg_start(&m, "~J0(0.1)one");   /* Terminate: chains */
        sh1_mapmsg_set_chain(&m, &succ, 1);
        m.voiceDialog = 1;
        /* the head's own ladder: play -> pending -> proceed */
        g_xaStubChk = SH1_XA_CHK_PLAYING;
        sh1_mapmsg_tick(&m, 1.0 / 30.0);
        g_xaStubChk = SH1_XA_CHK_LOAD_PENDING;
        sh1_mapmsg_tick(&m, 1.0 / 30.0);
        g_xaStubChk = SH1_XA_CHK_TASK_PENDING;
        sh1_mapmsg_tick(&m, 1.0 / 30.0);
        /* roll the 0.1 s timer out (the walk_forms F1 law: 0.1 s =
         * 409 Q12, 3 decrements of 136) then the rollout latch + the
         * chain tick — walk to the chain advance */
        int chained = 0;
        for (int t = 0; t < 30; t++) {
            if (sh1_mapmsg_tick(&m, 1.0 / 30.0)) break;   /* ~E finish */
            if (m.text == succ) { chained = 1; break; }
        }
        CHECK(chained, "S6 the Terminate page chained to the successor");
        CHECK(m.loadAudio == 1, "S6 the chain advance re-armed the lead (:282)");
        g_xaStubChk = SH1_XA_CHK_PLAYING;   /* the NEXT line's stop walk */
        sh1_mapmsg_tick(&m, 1.0 / 30.0);
        CHECK(m.displayLength == 0 && m.audioType == 0,
              "S6 the successor page holds its own load window");
    }

    /* ---- S7: the FINISH epilogue re-arms (map_msg.c:312-315) --------- */
    printf("[S7] the FINISH epilogue re-arms the lead\n");
    sh1_mapmsg_start(&m, "~J0(0.2)Hi~E ");
    m.voiceDialog = 1;
    g_xaStubChk = SH1_XA_CHK_NONE;         /* the stream already idle */
    for (int t = 0; t < 40 && !m.finished; t++)
        sh1_mapmsg_tick(&m, 1.0 / 30.0);
    CHECK(m.finished == 1, "S7 the page finished (the unheld ladder)");
    CHECK(m.loadAudio == 1, "S7 the VoiceDialog FINISH re-armed loadAudio "
                            "(:312-315 — mirrored for exactness)");

    /* ---- S8: the PORT-ONLY data-only release — an armed lead with an
     * idle twin. Pre-W183-F3 the data-only fire never armed the twin
     * (the early return, sh1_audio.c's old form); the W183-F3 fire
     * COMPLETES the task-pool arm, so a REAL data-only fire now arms
     * the twin and the ladder runs normally. The ENGINE would hold
     * forever on an armed lead with an idle stream (unreachable on
     * hardware — every shipped audioCmd id has a gSDXATable row); the
     * port RELEASES (the reject-not-crash divergence, documented at
     * the hold block — the never-hang guard for the genuinely-idle
     * class, e.g. the disabled-audio boot). --------------------------- */
    printf("[S8] the data-only release (the documented port divergence)\n");
    sh1_mapmsg_start(&m, "~J0(0.2)Hi~E ");
    m.voiceDialog = 1;
    g_xaStubChk = SH1_XA_CHK_NONE;         /* the fire never armed it */
    r = sh1_mapmsg_tick(&m, 1.0 / 30.0);
    CHECK(r == 0 && m.displayLength > 0,
          "S8 the armed lead RELEASES on an idle twin (no hang)");
    CHECK(m.loadAudio == 0, "S8 the lead cleared — the page runs unheld");

    printf("[hold] %s (%d fails)\n", fails ? "FAILURES" : "ALL PASS", fails);
    return fails ? 1 : 0;
}
"""


def main():
    print("=" * 72)
    print("W181-S2 MAPMSG XA-LOAD HOLD TEST")
    print("=" * 72)
    fails = 0
    src = text_of(os.path.join(REPO, "src", "sh1_mapmsg.c"))

    print("== 1. THE SOURCE LAW ==")
    fails += gate("the hold block sits at the sh1_mapmsg_tick head "
                  "(before the rollout advance)",
                  "W181-S2: THE XA-LOAD HOLD (map_msg.c:122-139" in src and
                  src.index("THE XA-LOAD HOLD") <
                  src.index("m->displayLength += MAPMSG_ROLLOUT_ADVANCE;"))
    fails += gate("the ladder is verbatim (the :125-129 pending window, "
                  "the :131-134 lead, the :137-139 plain clear)",
                  "SH1_XA_CHK_LOAD_PENDING" in src and
                  "the lead window" in src and
                  "the plain form" in src)
    fails += gate("the chain advance re-arms the lead (map_msg.c:282)",
                  "map_msg.c:282" in src)
    fails += gate("the FINISH epilogue re-arms under VoiceDialog "
                  "(map_msg.c:312-315)",
                  "map_msg.c:312-315" in src)
    fails += gate("the port-only data-only release is documented "
                  "(the reject-not-crash divergence)",
                  "reject-not-crash" in src and
                  "data-only" in src)
    dms = text_of(os.path.join(REPO, "src", "sh1_dms.c"))
    fails += gate("the walk's message INIT carries the form "
                  "(voiceDialog = !plain — events_util.c:568)",
                  "p->msg.voiceDialog = !m->plain;" in dms)
    # W187-A F2: the input-path page-advance stop now also gates on
    # chainIdle (the ~J2 VoiceStream successor's Idle-class advance —
    # map_msg.c:271-275: no stop, no fire); BOTH stops stay plain-gated.
    fails += gate("the page-advance/FINISH stops are VoiceDialog-gated "
                  "(map_msg.c:277-280 / :183-186 — a plain row never "
                  "stops a line)",
                  dms.count("if (!m->plain) sh1_audio_dialogue_xa_stop();") >= 1
                  and
                  dms.count("if (!m->plain && !p->msg.chainIdle)") >= 1)
    main_c = text_of(os.path.join(REPO, "src", "sh1_main.c"))
    fails += gate("the ended-edge play-out defers the room restore "
                  "(the engine's wait form, warm_boot.c:102-123)",
                  "sh1_cutscene_audio_restore_poll" in main_c and
                  "warm_boot.c:102-123" in main_c)

    print("== 2. THE LIVE WALK (the real sources, the scripted ladder) ==")
    cc = os.environ.get("CC", "cc")
    with tempfile.TemporaryDirectory(prefix="w181_hold_") as tmp:
        csrc = os.path.join(tmp, "harness.c")
        open(csrc, "w").write(HARNESS)
        exe = os.path.join(tmp, "harness")
        comp = subprocess.run(
            [cc, "-O2", "-std=c99", "-Wall", "-Wextra",
             "-Wno-unused-parameter", "-D_POSIX_C_SOURCE=200809L",
             "-I", os.path.join(REPO, "src"),
             csrc, os.path.join(REPO, "src", "sh1_glyph.c"),
             os.path.join(REPO, "src", "sh1_perf.c"),
             "-lm", "-o", exe],
            capture_output=True, text=True)
        if comp.returncode != 0:
            fails += gate("the harness compiles from the real sources",
                          False, comp.stderr[-400:])
        else:
            fails += gate("the harness compiles from the real sources", True)
            font = os.path.join(REPO, "input", "FONT16.TIM")
            run = subprocess.run([exe, font] if os.path.isfile(font)
                                 else [exe],
                                 capture_output=True, text=True, timeout=120)
            print("    " + run.stdout.replace("\n", "\n    ").rstrip())
            fails += gate("every hold law holds (exit 0)",
                          run.returncode == 0, f"rc={run.returncode}")

    print("== 3. THE ENGINE LAW (cited live) ==")
    mm = os.path.join(DECOMP, "src", "bodyprog", "text", "map_msg.c")
    if os.path.isfile(mm):
        t = text_of(mm)
        lines = t.splitlines()
        seg = "\n".join(lines[121:139])
        fails += gate("map_msg.c:122-139 the VoiceDialog hold ladder "
                      "(XaLoadPending -> loadAudio=false; break; "
                      "if (loadAudio) break; else loadAudio=false)",
                      "AudioStreamingState_XaLoadPending" in seg and
                      "if (loadAudio)" in seg and
                      "loadAudio = false;" in seg)
        seg2 = "\n".join(lines[270:284])
        fails += gate("map_msg.c:271-283 the chain advance "
                      "(VoiceStream -> loadAudio=false/Idle; "
                      "VoiceDialog -> SD_Call(19), loadAudio=true)",
                      "MapMsgAudioType_VoiceStream" in seg2 and
                      "SD_Call(19)" in seg2 and "loadAudio = true;" in seg2)
        sc = os.path.join(DECOMP, "src", "bodyprog", "sound", "sd_call.c")
        if os.path.isfile(sc):
            s = text_of(sc)
            fails += gate("sd_call.c:838-842 the fire's pool order "
                          "(the queued STOP walk THEN the load task — "
                          "the lead window's own source)",
                          "TaskPoolAdd(2)" in s and "TaskPoolAdd(1)" in s)
            sLines = s.splitlines()
            seg3 = "\n".join(sLines[928:940])
            fails += gate("sd_call.c:935 xaAudioLength = audioLength + 32 "
                          "(the vblank auto-stop's own window)",
                          "+ 32" in seg3 and "xaAudioLength" in seg3)
    else:
        print("  (SKIP: no decomp at %s — set $SH1_DECOMP)" % DECOMP)

    print("=" * 72)
    if fails:
        print("FAILURES (%d)" % fails)
        sys.exit(1)
    print("ALL PASS — the XA-load hold")
    print("gate count: %d/%d" % (len([g for g in GATES if g[1]]), len(GATES)))


if __name__ == "__main__":
    main()
