#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mapmsg_j2_chain_test.py — W187-A F2: the ~J2 (VoiceStream) successor's
chain-advance law (map_msg.c:271-275).

THE LAW: the chain advance runs Gfx_MapMsg_WidthsCompute over the
SUCCESSOR (map_msg.c:248), whose ~J case sets
g_MapMsg_AudioType = MapMsgAudioType_VoiceStream when posIdx == 2
(text_draw.c:543-547). The branch then:
    loadAudio = false;             (:273 — NO lead-hold re-arm)
    return MapMsgState_Idle;       (:274 — BEFORE the SD_Call(19) stop)
— so the CALLER (Event_DisplayMapMsgWithAudio, events_util.c:565-580)
neither stops the single XA stream nor fires the next audioCmd (the
Finish return fires it; Idle does nothing). The stream keeps playing
through the page (the videotape class, map_msg.h:71).

The old port re-armed loadAudio unconditionally and the sh1_dms caller
stopped + fired on EVERY chain advance — with the false in-file
justification "no shipped row chains a ~J2 successor" (6 rendered-corpus
sites do: AQRM msgs[1], HALLWAY msgs[0..2], LAST3, LAST5; the engine's
own block is map3_s03.c:47-60).

THE GATE (compiled from the real sources, the walk_forms unity form):
  J1 the ~J2-successor chain advance: chainIdle=1, loadAudio=0,
     audioType=3 (VoiceStream), the Idle return (0 — no advance),
     freshText=1, displayLength=0.
  J2 the plain (non-~J2) successor: the W141 law unchanged —
     chainIdle=0, loadAudio=1 (the :282 re-arm), audioType=0.
  J3 the successor's own first display tick arms its own ~J2 timer
     (the chain set the same audioType 3 — the WidthsCompute state).
  J4 the scan helper's widths-pass terminations: ~E ends the walk
     (a trailing ~J2 is unseen); nine ~N's hit the j < 9 loop cap;
     the ~J0/~J1 arg forms are not VoiceStream; the 6-row class text
     ("~J1(2.5)\\n\\t...") is walked THROUGH the arg (0, not a crash);
     the ~J2 head form returns 1.
  J5 the input path (sh1_mapmsg_input_advance): the same ~J2 branch.

Usage: python3 tools/tests/mapmsg_j2_chain_test.py   (needs cc)
Exit:  0 all PASS, 1 any FAIL
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))

HARNESS = r"""
/* mapmsg_j2_chain_harness.c — W187-A F2 (compiled by
 * mapmsg_j2_chain_test.py; the mapmsg_walk_forms_test.py unity form). */
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <stdint.h>
#include <math.h>

const char *sh1_main_glb_dir(void) { return 0; }  /* the W103-C stub */

/* the W181-S2 standalone stub — the None ladder (no stream) */
#include "sh1_audio_sfx.h"
int sh1_audio_dialogue_xa_check(void) { return SH1_XA_CHK_NONE; }

#include "sh1_perf.h"

#include "sh1_mapmsg.c"      /* the unity form: the REAL shipped walk */

static Sh1MapMsg m;
static int fails = 0;

#define CHECK(cond, name) do { \
    if (cond) printf("  PASS  %s\n", name); \
    else { printf("  FAIL  %s\n", name); fails++; } \
} while (0)

/* drive a ~J0 predecessor to its timer-expiry chain advance
 * (chain = the SUCCESSOR list — sh1_mapmsg_set_chain's contract) */
static int drive_to_chain(Sh1MapMsg *mm, const char **chain) {
    sh1_mapmsg_start(mm, chain[0]);
    sh1_mapmsg_set_chain(mm, chain + 1, 1);
    for (int t = 0; t < 40; t++) {
        int prevChain = mm->chainIdx;
        sh1_mapmsg_tick(mm, 1.0 / 30.0);
        if (mm->chainIdx > prevChain) return t + 1;   /* the chain tick */
        if (mm->finished) return -1;
    }
    return -2;
}
"""

HARNESS_J = r"""
int main(void) {
    printf("[J1] the ~J2-successor chain advance (map_msg.c:271-275)\n");
    {
        /* the HALLWAY corpus form: a ~J0 Terminate predecessor chaining
         * into the ~J2 successor */
        static const char *chain[2] = {
            "~J0(0.1)\tI_just_want_you_to_lend_me ~N\n\t\t\tThat's_all. ",
            "~J2(1.2)\tNo! ~E "
        };
        int t = drive_to_chain(&m, chain);
        CHECK(t > 0, "J1 the predecessor chained (the timer-expiry tick)");
        CHECK(m.chainIdle == 1, "J1 chainIdle == 1 (the Idle-class advance)");
        CHECK(m.loadAudio == 0, "J1 loadAudio == 0 (:273 — no lead-hold re-arm)");
        CHECK(m.audioType == 3, "J1 audioType == 3 (VoiceStream — the successor's WidthsCompute, text_draw.c:543-547)");
        CHECK(m.timerQ12 == MAPMSG_NO_VALUE, "J1 mapMsgTimer = maxIdx = NO_VALUE (:243)");
        CHECK(m.displayLength == 0 && m.rolloutDone == 0 && m.freshText == 1,
              "J1 displayLength/rolloutState/freshText (:268-269 + :283's no-draw form)");
        /* J3: the successor's first display tick arms its own ~J2 */
        sh1_mapmsg_tick(&m, 1.0 / 30.0);
        CHECK(m.audioType == 3 && m.timerQ12 == 4915,
              "J3 the successor's own ~J2 arms (Q12(1.2) = 4915, audioType 3)");
    }

    printf("[J2] the plain successor — the W141 law unchanged (:282)\n");
    {
        static const char *chain[2] = {
            "~J0(0.1)\tIt's_strange... ",
            "~J0(0.2)\tX ~E "
        };
        int t = drive_to_chain(&m, chain);
        CHECK(t > 0, "J2 the predecessor chained");
        CHECK(m.chainIdle == 0, "J2 chainIdle == 0 (the Finish class)");
        CHECK(m.loadAudio == 1, "J2 loadAudio == 1 (:282 — the re-arm)");
        CHECK(m.audioType == 0, "J2 audioType == 0 (WidthsCompute's head reset, text_draw.c:368)");
    }

    printf("[J4] the scan's widths-pass terminations (text_draw.c:505-560)\n");
    {
        CHECK(mapmsg_j2_scan("~J2(1.2)\tNo! ~E ") == 1,
              "J4 the ~J2 head form is VoiceStream");
        CHECK(mapmsg_j2_scan("~J0(6.3)\tLend_me ~E ") == 0,
              "J4 the ~J0 form is not");
        CHECK(mapmsg_j2_scan("~J1(2.5)\n\tIsn't_this ~N\n\tCheryl's_sketchbook? ~E ") == 0,
              "J4 the ~J1 6-row class form is not (the arg walked THROUGH the '\\n')");
        CHECK(mapmsg_j2_scan("text ~E ~J2(1.0)\tX ") == 0,
              "J4 ~E ends the widths walk (j = LINE_COUNT_MAX, :552-554) — a trailing ~J2 is unseen");
        CHECK(mapmsg_j2_scan("~N~N~N~N~N~N~N~N~N~J2(1.0)\tX ") == 0,
              "J4 nine ~N's hit the j < FONT_12X16_LINE_COUNT_MAX loop cap (:533-534)");
        CHECK(mapmsg_j2_scan("~N~N~N~N~N~N~N~N~J2(1.0)\tX ") == 1,
              "J4 eight ~N's + ~J2 — still inside the loop (the cap is nine)");
        CHECK(mapmsg_j2_scan("~L4 ~J2(1.0)\tX ") == 1,
              "J4 the ~L4 three-byte code is skipped (marker+code+arg+tail)");
        CHECK(mapmsg_j2_scan("") == 0, "J4 the empty string");
    }

    printf("[J5] the input path (sh1_mapmsg_input_advance)\n");
    {
        static const char *chain[2] = {
            "~J0(0.1)\tIt's_strange... ",
            "~J2(1.2)\tNo! ~E "
        };
        sh1_mapmsg_start(&m, chain[0]);
        sh1_mapmsg_set_chain(&m, chain + 1, 1);
        /* drive to the rollout-complete state, then the input take */
        for (int t = 0; t < 40 && m.rolloutDone != 1; t++)
            sh1_mapmsg_tick(&m, 1.0 / 30.0);
        int ret = sh1_mapmsg_input_advance(&m);
        CHECK(ret == 1, "J5 the chained form returns 1");
        CHECK(m.chainIdle == 1 && m.loadAudio == 0 && m.audioType == 3,
              "J5 the same :271-275 branch (chainIdle/loadAudio/audioType)");
    }

    printf("j2_chain_harness: %d failure(s)\n", fails);
    return fails ? 1 : 0;
}
"""


def main():
    src = HARNESS + HARNESS_J
    fails = 0
    with tempfile.TemporaryDirectory(prefix="w187_j2_") as tmp:
        csrc = os.path.join(tmp, "j2_chain_harness.c")
        with open(csrc, "w") as f:
            f.write(src)
        binp = os.path.join(tmp, "j2_chain_harness")
        r = subprocess.run(["cc", "-O1", "-std=c99", "-Wall", "-Wextra",
                            "-Wno-unused-parameter", "-D_POSIX_C_SOURCE=200809L",
                            "-I", os.path.join(REPO, "src"),
                            "-o", binp, csrc,
                            os.path.join(REPO, "src", "sh1_glyph.c"),
                            os.path.join(REPO, "src", "sh1_perf.c"),
                            "-lm"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print("FAIL: the harness did not compile")
            print(r.stderr)
            return 1
        warn = [l for l in r.stderr.splitlines()
                if "warning" in l and "unused" not in l]
        if warn:
            print("FAIL: harness warnings:")
            print("\n".join(warn))
            return 1
        r = subprocess.run([binp], capture_output=True, text=True)
        print(r.stdout, end="")
        if r.returncode != 0:
            print("FAIL: the harness failed")
            return 1
        n_fail = len(re.findall(r"FAIL ", r.stdout))
        n_pass = len(re.findall(r"PASS ", r.stdout))
        print("=" * 72)
        print("ALL PASS — %d gates" % n_pass if n_fail == 0
              else "FAILURES: %d" % n_fail)
        return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
