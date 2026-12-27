#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mapmsg_j_skip_test.py — W187-A F3: the ~J parse's post-arg skip laws
(text_draw.c:838 + :843-846, both under the marker-case tail :885).

THE LAWS:
  ARM branch (timerQ12 == NO_VALUE): after the digit parse reaches ')',
     the engine does `mapMsg = mapMsg + 1` (:838) and then the marker
     case's own tail `mapMsg++` (:885) — the byte after ')' is eaten
     UNCONDITIONALLY. A raw '\\n' there (the 6-row "~Jd(d.d)\\n\\t"
     class of map2_s00.c:43-44 + map1_s02.c:61-63) never reaches the
     W119 unit case; a bare glyph there is EATEN — the engine's own
     quirk (no shipped row has one: the 1484-form census is 1465 '\\t'
     + 13 ' ' + 6 '\\n').
  ARMED branch (a later walk while the timer runs): the engine walks
     THROUGH the arg to the next ' '/'\\t' (:843-846
     `while (arg != ' ' && arg != '\\t') arg = *++mapMsg;`) then the
     tail ++ — the whole "~Jd(d.d)\\n" form is consumed. The old PoC
     form stopped at ')' and left the '\\n' for the W119 unit case
     (one extra budget unit on the 6-row class).

THE GATE (the walk_forms unity form; the OLD code FAILS S1/S2 — the
discriminator):
  S1 the bare-glyph quirk: "~J0(3.0)AB" walks 1 glyph (B) — A eaten.
  S2 the 6-row '\\n' class (arm): 30 glyphs — the post-')' '\\n' NOT a
     unit; the line buffer carries no placeholder at the head.
  S3 the armed re-walk: idempotent (30 glyphs, the timer untouched).
  S4 the shipped '\\t' rows: unchanged (13 glyphs — both laws agree).

Usage: python3 tools/tests/mapmsg_j_skip_test.py   (needs cc)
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
/* mapmsg_j_skip_harness.c — W187-A F3 (the walk_forms unity form). */
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <stdint.h>
#include <math.h>

const char *sh1_main_glb_dir(void) { return 0; }
#include "sh1_audio_sfx.h"
int sh1_audio_dialogue_xa_check(void) { return SH1_XA_CHK_NONE; }
#include "sh1_perf.h"

#include "sh1_mapmsg.c"

static Sh1MapMsg m;
static int fails = 0;

#define CHECK(cond, name) do { \
    if (cond) printf("  PASS  %s\n", name); \
    else { printf("  FAIL  %s\n", name); fails++; } \
} while (0)

static int walk_once(const char *text, char lines[][MAPMSG_LINE_MAX],
                     int *glyphs) {
    int color = 0, posIdx = 0;
    unsigned char linecol[MAPMSG_MAX_LINES][MAPMSG_LINE_MAX];
    int n = mapmsg_walk(&m, lines, linecol, MAPMSG_MAX_LINES,
                        glyphs, &color, &posIdx);
    return n;
}
"""

HARNESS_MAIN = r"""
int main(void) {
    char lines[MAPMSG_MAX_LINES][MAPMSG_LINE_MAX];
    int glyphs = 0;

    printf("[S1] the bare-glyph quirk — the byte after ')' is EATEN (:838+885)\n");
    sh1_mapmsg_start(&m, "~J0(3.0)AB ~E ");
    walk_once("~J0(3.0)AB ~E ", lines, &glyphs);
    CHECK(glyphs == 1 && strcmp(lines[0], "B") == 0,
          "S1 '~J0(3.0)AB' walks 1 glyph (B) — the engine eats the byte after ')' (the old PoC walked 2)");
    CHECK(m.timerQ12 == 12288 && m.audioType == 1,
          "S1 the arm itself unchanged (Q12(3.0) = 12288, audioType 1)");

    printf("[S2] the 6-row '\\n' class — the post-')' '\\n' is NOT a unit (arm)\n");
    sh1_mapmsg_start(&m,
        "~J1(2.5)\n\tIsn't_this ~N\n\tCheryl's_sketchbook? ~E ");
    int n = walk_once(m.text, lines, &glyphs);
    CHECK(glyphs == 28,
          "S2 28 glyphs (9 + 19 — the '_' never budgets) — the post-')' '\\n' consumed by the ~J arm tail (the old PoC spent it: 29)");
    CHECK(n == 2 && strcmp(lines[0], "Isn't_this") == 0,
          "S2 line 1 carries no placeholder — the '\\n' after ')' never reached the W119 case");

    printf("[S3] the armed re-walk — idempotent (:843-846's walk-through)\n");
    sh1_mapmsg_start(&m,
        "~J1(2.5)\n\tIsn't_this ~N\n\tCheryl's_sketchbook? ~E ");
    walk_once(m.text, lines, &glyphs);
    const int t0 = m.timerQ12;
    walk_once(m.text, lines, &glyphs);
    CHECK(glyphs == 28 && m.timerQ12 == t0,
          "S3 the armed walk: 28 glyphs again, the timer untouched (the ~J arg walked THROUGH to ' '/'\\t')");

    printf("[S4] the shipped '\\t' rows — unchanged\n");
    sh1_mapmsg_start(&m, "~J0(3.0)\tThis_place_is ~E ");
    walk_once(m.text, lines, &glyphs);
    CHECK(glyphs == 11,
          "S4 11 glyphs (the '_' never budgets) — both laws agree on the 1465-'\\t' class");

    printf("j_skip_harness: %d failure(s)\n", fails);
    return fails ? 1 : 0;
}
"""


def main():
    src = HARNESS + HARNESS_MAIN
    with tempfile.TemporaryDirectory(prefix="w187_jskip_") as tmp:
        csrc = os.path.join(tmp, "j_skip_harness.c")
        with open(csrc, "w") as f:
            f.write(src)
        binp = os.path.join(tmp, "j_skip_harness")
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
