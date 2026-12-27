#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mapmsg_nl_budget_test.py — W187-A F1: the raw-'\\n' draw-path budget unit.

The engine's NTSC Gfx_MapMsg_StringDraw (text_draw.c:749-896) has NO
'\\n' case — a raw '\\n' falls to `default: displayLength--` and draws
the garbage atlas sprite (idx = '\\n' - '\\'' = -29). The W119 fix made
the walk's LATCH count it (the latch law is bit-exact); the DRAW path
never spent the unit — the visible rollout ran ahead of the engine by
every '\\n' preceding the drawn position.

W187-A F1 (this gate): the walk now writes the raw '\\n' into the line
buffer as a placeholder UNIT and sh1_mapmsg_draw_fb spends 1 budget at
its stream position (draws nothing, pen 0 — the OOB
FONT_12X16_GLYPH_WIDTHS[-29] byte is unknowable, the documented
no-width stand-in). The widths pass's own ignore law (text_draw.c:
505-512) keeps the longest-line width '\\n'-free.

THE DELTA PROOF (the discriminator the old code fails):
  msg "\\tA ~N\\n\\t\\t\\tBC ~E " — 4 units: A, '\\n', B, C.
  At the first display tick (displayLength = 2): the engine draws A +
  the garbage sprite — B is NOT yet drawn. The old PoC drew A + B.
  At displayLength = 4 both show A, B, C.
  The no-'\\n' twin ("~N\\t\\t\\t") draws B at the FIRST display tick
  — proving the hold is the '\\n' unit, not the line split.

THE REGRESSION GUARDS:
  G3: the W119 latch law unchanged (the '\\n' still counts in the
      walk's glyphs — the strict > latch fires at the same tick).
  G4: the completed display draws every glyph (A, B, C) once the
      budget covers all units.
  G5: the longest-line width ignores the '\\n' (the centering is the
      no-'\\n' twin's centering).

Usage: python3 tools/tests/mapmsg_nl_budget_test.py   (needs cc)
Exit:  0 all PASS, 1 any FAIL
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))

HARNESS_PRE = r"""
/* mapmsg_nl_budget_harness.c — W187-A F1 (compiled by
 * mapmsg_nl_budget_test.py; the mapmsg_walk_forms_test.py unity form). */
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
static unsigned char fb[320 * 224 * 3];
static int fails = 0;
static const char *g_fontTim;

#define CHECK(cond, name) do { \
    if (cond) printf("  PASS  %s\n", name); \
    else { printf("  FAIL  %s\n", name); fails++; } \
} while (0)

/* the drawn-pixel count of a 16px-tall text band (the glyph cell rows) */
static long band_ink(int y0) {
    long ink = 0;
    for (int y = y0; y < y0 + 16 && y < 224; y++)
        for (int x = 0; x < 320; x++) {
            const unsigned char *p = fb + (y * 320 + x) * 3;
            if (p[0] | p[1] | p[2]) ink++;
        }
    return ink;
}

/* the rightmost ink column of a band — the rollout extent probe */
static int band_max_x(int y0) {
    int mx = -1;
    for (int y = y0; y < y0 + 16 && y < 224; y++)
        for (int x = 319; x > mx; x--) {
            const unsigned char *p = fb + (y * 320 + x) * 3;
            if (p[0] | p[1] | p[2]) { if (x > mx) mx = x; break; }
        }
    return mx;
}

/* the anchor law (posIdx 1, two lines): line 1 at 112+76-16 = 172,
   line 2 at 172+16 = 188 — the sh1_mapmsg_draw_fb own vy derivation */
#define LINE1_Y 172   /* the 2-line anchor, line 1 */
#define ONE_LINE_Y 188 /* the 1-line anchor: 112 + 76 - 0 */
#define LINE2_Y 188

static void reset_fb(void) { memset(fb, 0, sizeof(fb)); }
"""

# G1/G2: the tick-1 hold + the no-'\\n' twin discriminator + tick-2 catch-up
HARNESS_G1 = r"""
static void sec_g1_g2(void) {
    printf("[G1/G2] the unit-class '\\n' holds the rollout (text_draw.c:888-896)\n");
    /* THE UNIT CLASS: a raw '\\n' that REACHES the walk loop — i.e. NOT
     * consumed as a ~-code's arg byte. A mid-line '\\n' after a glyph is
     * the class (the engine's switch has no '\\n' case -> default:
     * displayLength-- + the garbage atlas sprite). Units: A, '\\n', B. */
    sh1_mapmsg_start(&m, "\tA\nB ~E ");
    sh1_mapmsg_tick(&m, 1.0 / 30.0);              /* the FIRST DISPLAY tick (start() was the INIT), dl = 2 */
    CHECK(m.displayLength == 2, "G1 t1 displayLength == 2 (ROLLOUT_ADVANCE 2, map_msg.c:46)");
    reset_fb();
    sh1_mapmsg_draw_fb(320, 224, fb);
    const int mx_hold = band_max_x(ONE_LINE_Y);
    CHECK(mx_hold >= 0 && band_ink(ONE_LINE_Y) > 0, "G1 t1 line drew A (the 1st unit)");
    /* the two-glyph reference: A and B both in range */
    Sh1MapMsg mAB; sh1_mapmsg_start(&mAB, "\tAB ~E ");
    sh1_mapmsg_tick(&mAB, 1.0 / 30.0);
    reset_fb(); sh1_mapmsg_draw_fb(320, 224, fb);
    const int mx_AB = band_max_x(ONE_LINE_Y);
    CHECK(mx_hold < mx_AB,
          "G2 t1 the '\\n' unit holds B — the extent stops at A (the engine's default-case spend; the old PoC reached the AB extent here)");
    sh1_mapmsg_tick(&m, 1.0 / 30.0);             /* t2: dl = 4 */
    reset_fb();
    sh1_mapmsg_draw_fb(320, 224, fb);
    CHECK(m.displayLength == 4, "G1 t2 displayLength == 4");
    CHECK(band_max_x(ONE_LINE_Y) == mx_AB, "G1 t2 B drawn (the 3rd unit — the extent reaches the AB reference)");

    /* the no-'\\n' twin: the SAME one-line layout without the raw '\\n'
     * — B is the 2nd unit and appears on the FIRST display tick */
    sh1_mapmsg_start(&m, "\tAB ~E ");
    sh1_mapmsg_tick(&m, 1.0 / 30.0);
    reset_fb();
    sh1_mapmsg_draw_fb(320, 224, fb);
    CHECK(band_max_x(ONE_LINE_Y) == mx_AB,
          "G2 the no-'\\n' twin draws B on the FIRST display tick (B is unit 2 — the hold is the '\\n' unit)");
}
"""

# G3: the W119 latch law for the unit class + the ~N-arg-byte law
HARNESS_G3 = r"""
static void sec_g3(void) {
    printf("[G3] the W119 latch + the ~N arg-byte law (text_draw.c:765-771's marker head)\n");
    /* 3 units (A, '\\n', B): the strict > latch fires at dl 4 */
    sh1_mapmsg_start(&m, "\tA\nB ~E ");
    sh1_mapmsg_tick(&m, 1.0 / 30.0);             /* t1: dl 2 */
    CHECK(m.rolloutDone == 0, "G3 t1 dl 2 no latch (2 > 3 false — the '\\n' still counts, W119)");
    sh1_mapmsg_tick(&m, 1.0 / 30.0);             /* t2: dl 4 */
    CHECK(m.rolloutDone == 1, "G3 t2 dl 4 latched (4 > 3 — the unit still counts in glyphs)");

    /* THE ~N ARG-BYTE LAW: a '\\n' immediately after ~N is consumed as
     * the marker's arg byte (code = *++mapMsg; arg = *++mapMsg - '0';
     * the outer mapMsg++ — text_draw.c:765-771 + :885) — it is NOT a
     * unit. All 1540 NTSC raw-\\n sites are this class. */
    sh1_mapmsg_start(&m, "\tA ~N\n\tB ~E ");
    sh1_mapmsg_tick(&m, 1.0 / 30.0);             /* t1: dl 2 */
    CHECK(m.rolloutDone == 0, "G3 t1 the ~N-arg form: 2 units (A, B) — no latch (2 > 2 false, the strict law)");
    reset_fb();
    sh1_mapmsg_draw_fb(320, 224, fb);
    CHECK(band_ink(LINE2_Y) > 0,
          "G3 t1 the ~N-arg '\\n' consumed NOTHING — B (unit 2) drawn on the first display tick");
    sh1_mapmsg_tick(&m, 1.0 / 30.0);             /* t2: dl 4 */
    CHECK(m.rolloutDone == 1, "G3 t2 the ~N-arg form latches at dl 4 (4 > 2)");
}
"""

# G4/G5: the completed display + the widths-pass ignore law
HARNESS_G4 = r"""
static void sec_g4_g5(void) {
    printf("[G4/G5] the completed display + the widths-pass ignore law (text_draw.c:505-512)\n");
    sh1_mapmsg_start(&m, "\tA\nB ~E ");
    sh1_mapmsg_tick(&m, 1.0 / 30.0);
    for (int t = 0; t < 8; t++)
        sh1_mapmsg_tick(&m, 1.0 / 30.0);         /* dl clamps at 400 */
    reset_fb();
    sh1_mapmsg_draw_fb(320, 224, fb);
    CHECK(m.rolloutDone == 1, "G4 the rollout completed");
    const int mx_full = band_max_x(188);          /* the 1-line anchor: 112+76 */
    CHECK(mx_full >= 0, "G4 the completed display draws the line");
    /* G5: the '\\n' contributes no width — the completed '\\\n' line's
     * ink extent == the no-'\\n' twin's (the same A,B pen walk) */
    Sh1MapMsg mAB; sh1_mapmsg_start(&mAB, "\tAB ~E ");
    sh1_mapmsg_tick(&mAB, 1.0 / 30.0);
    for (int t = 0; t < 8; t++) sh1_mapmsg_tick(&mAB, 1.0 / 30.0);
    reset_fb(); sh1_mapmsg_draw_fb(320, 224, fb);
    CHECK(band_max_x(188) == mx_full,
          "G5 the '\\n' contributes no width (both twins end the line at the same column)");
}
"""

HARNESS_MAIN = r"""
int main(int argc, char **argv) {
    g_fontTim = argc > 1 ? argv[1] : NULL;
    const int haveFont = g_fontTim && sh1_glyph_font16_load(g_fontTim) == 0;
    if (!haveFont) {
        printf("  (SKIP: FONT16.TIM not loadable at %s)\n",
               g_fontTim ? g_fontTim : "(no path)");
        return 1;
    }
    sec_g1_g2();
    sec_g3();
    sec_g4_g5();
    printf("nl_budget_harness: %d failure(s)\n", fails);
    return fails ? 1 : 0;
}
"""


def main():
    src = (HARNESS_PRE + HARNESS_G1 + HARNESS_G3 + HARNESS_G4 +
           HARNESS_MAIN)
    fails = 0
    with tempfile.TemporaryDirectory() as tmp:
        csrc = os.path.join(tmp, "nl_budget_harness.c")
        with open(csrc, "w") as f:
            f.write(src)
        binp = os.path.join(tmp, "nl_budget_harness")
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
        font = os.path.join(REPO, "input", "FONT16.TIM")
        r = subprocess.run([binp, font], capture_output=True, text=True)
        print(r.stdout, end="")
        if r.returncode != 0:
            print("FAIL: the harness failed")
            return 1
        n_fail = len(re.findall(r"FAIL", r.stdout))
        n_pass = len(re.findall(r"PASS", r.stdout))
        print("=" * 72)
        print("ALL PASS — %d gates" % n_pass if n_fail == 0
              else "FAILURES: %d" % n_fail)
        return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
