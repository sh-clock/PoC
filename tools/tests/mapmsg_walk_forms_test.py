#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mapmsg_walk_forms_test.py — W141: the mapmsg walk-form laws gate.

One section per W141 PR, each pinned to the engine's own law (every
assertion cites the decompilation line it restates):

  F1 (audit/w141-mapmsg-e-endform): a walk ending at "~E" is the END
     form — text_draw.c:870-873 returns NO_VALUE REGARDLESS of the byte
     after the ~E; only the natural while-exit '\0' is the Terminate
     form (text_draw.c:889-892). The old post-done: `if (!*s)` read the
     byte AFTER a string-final "~E" and misclassified the walk (endForm
     1 -> the tick's CHAIN branch instead of the FINISH).

  F3 (audit/w141-mapmsg-d-displayall): ~D floods only the walk-LOCAL
     displayLength (text_draw.c:866-868 — the PARAMETER, not the
     static); the static keeps its +2 (map_msg.c:154/157), so a
     mid-string ~D gates the rollout latch on the glyphs BEFORE the ~D.

  F2 (audit/w141-mapmsg-n-cap): at the 9-~N cap the engine's draw walk
     exits with returnCode still None (text_draw.c:735 + :772-794) —
     map_msg.c:294-300 NEVER latches (the engine's own dead end), and
     the widths pass still counted the 9th ~N (g_MapMsg_WidthIdx =
     lines+1, :530-533) so the anchor switch uses WidthIdx, not the
     drawn-line count.

  F4 (audit/w141-mapmsg-chain-audiotype): every chain advance calls
     Gfx_MapMsg_WidthsCompute (map_msg.c:248), whose head resets
     g_MapMsg_AudioType = MapMsgAudioType_None (text_draw.c:367-368).

  F7 (audit/w141-mapmsg-entry-frame): the frame that starts/chains a
     text draws NOTHING and arms NOTHING — the engine returns at
     map_msg.c:120 (init) / :283 (chain) BEFORE the :295 draw.

Usage: python3 tools/tests/mapmsg_walk_forms_test.py   (needs cc)
Exit:  0 all PASS, 1 any FAIL
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DECOMP = os.environ.get("SH1_DECOMP", "/home/z/my-project/silent-hill-decomp")

# grows one section per PR of the W141 stack
ENABLED = ["F1", "F3", "F2", "F7", "F4"]

GATES = []


def gate(name, ok, detail=""):
    GATES.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" +
          (f" — {detail}" if detail else ""))
    return 0 if ok else 1


def strip_comments(s):
    return re.sub(r"/\*.*?\*/", "", s, flags=re.S)


HARNESS_PRE = r"""
/* mapmsg_walk_forms_harness.c — the W141 walk-form laws (compiled by
 * mapmsg_walk_forms_test.py; the mapmsg_chain_bound_test.py unity form).
 *
 * W187-A F3 note: every ~J text now carries a ' ' separator after the
 * ')' — the engine's arm branch eats the byte after ')' unconditionally
 * (mapMsg+1 at :838, then the marker-case tail mapMsg++ at :885), and a
 * bare glyph there is EATEN in the engine (the quirk no shipped row
 * exercises — the 1484-form census is 1465 '\t' + 13 ' ' + 6 '\n').
 * The separator form keeps the glyph counts — and therefore every
 * timing expectation — identical under the corrected law. */
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <stdint.h>
#include <math.h>

const char *sh1_main_glb_dir(void) { return 0; }  /* the W103-C stub */

/* W181-S2: the standalone Sd_AudioStreamingCheck-twin stub — the real
 * sh1_mapmsg_tick consults sh1_audio_dialogue_xa_check (the XA-load
 * hold, map_msg.c:122-139); this harness compiles the mapmsg TU alone,
 * so the stub stands in for the audio TU. It reports the None ladder
 * (the engine's no-stream form) — the hold never engages and the
 * message law under test is unchanged. */
#include "sh1_audio_sfx.h"
int sh1_audio_dialogue_xa_check(void) { return SH1_XA_CHK_NONE; }

#include "sh1_perf.h"

#include "sh1_mapmsg.c"      /* the unity form: the REAL shipped walk */

static Sh1MapMsg m;
static unsigned char fb[320 * 224 * 3];
static int fails = 0;
static const char *g_fontTim;   /* argv[1]: input/FONT16.TIM (the draw
                                 * checks need the glyph module's font) */

#define CHECK(cond, name) do { \
    if (cond) printf("  PASS  %s\n", name); \
    else { printf("  FAIL  %s\n", name); fails++; } \
} while (0)

static int fb_dirty(void) {
    for (size_t i = 0; i < sizeof(fb); i++) if (fb[i]) return 1;
    return 0;
}
"""

HARNESS_F1 = r"""
static void sec_f1(void) {
    printf("[F1] the ~E-at-NUL form (text_draw.c:870-873 vs :889-892)\n");
    const char *next = "NEXT";
    /* a string ending EXACTLY at ~E: the END form, never Terminate */
    sh1_mapmsg_start(&m, "~J0(0.2) Hi~E");
    sh1_mapmsg_set_chain(&m, &next, 1);
    sh1_mapmsg_tick(&m, 1.0 / 30.0);            /* tick 1 */
    CHECK(m.endForm == 0, "F1 t1 endForm==0 (~E is the END form, not Terminate)");
    CHECK(m.audioType == 1 && m.timerQ12 == 819, "F1 t1 the ~J armed 819");
    CHECK(m.rolloutDone == 0, "F1 t1 no latch yet (2 > 2 fails the strict law)");
    int t8 = 0;
    for (int t = 2; t <= 8; t++)
        if (sh1_mapmsg_tick(&m, 1.0 / 30.0)) { t8 = t; break; }
    CHECK(t8 == 8, "F1 the FINISH fires on tick 8 (timer 3-136 clamps to 0)");
    CHECK(m.text[0] == '~' && m.text[1] == 'J',
          "F1 the text was NOT chained away (no successor display)");
    CHECK(m.active == 0, "F1 the message finished (isMsgStringSet = false)");
    /* the shipped corpus form (trailing space): identical on both builds */
    sh1_mapmsg_start(&m, "~J0(0.2) Hi~E ");
    sh1_mapmsg_tick(&m, 1.0 / 30.0);
    CHECK(m.endForm == 0, "F1 companion '~E ' form stays endForm 0");
    int fin = 0;
    for (int t = 2; t <= 9; t++) if (sh1_mapmsg_tick(&m, 1.0 / 30.0)) { fin = t; break; }
    CHECK(fin == 8, "F1 companion finishes on tick 8 too");
}
"""

HARNESS_F3 = r"""
static void sec_f3(void) {
    printf("[F3] the ~D walk-LOCAL flood (text_draw.c:866-868)\n");
    /* head ~D — the shipped CAFE form: the finish tick is UNCHANGED */
    sh1_mapmsg_start(&m, "~D\t~J0(0.2) Hi ~E ");
    int fin = 0;
    for (int t = 1; t <= 12; t++)
        if (sh1_mapmsg_tick(&m, 1.0 / 30.0)) { fin = t; break; }
    CHECK(fin == 8, "F3 head-~D finish tick unchanged (8) — identical law");
    /* mid-string ~D (latent): the latch gates on the PRE-~D glyphs */
    sh1_mapmsg_start(&m, "~J0(0.3) AAAAAAA~D B ~E ");
    sh1_mapmsg_tick(&m, 1.0 / 30.0);            /* tick 1 */
    CHECK(m.dGlyphs == 7, "F3 dGlyphs == 7 (the glyphs before the ~D)");
    CHECK(m.rolloutDone == 0, "F3 mid-~D: no latch on tick 1 (the old persistent-400 form latched here)");
    sh1_mapmsg_tick(&m, 1.0 / 30.0);            /* tick 2 */
    sh1_mapmsg_tick(&m, 1.0 / 30.0);            /* tick 3 */
    CHECK(m.rolloutDone == 0, "F3 mid-~D: no latch on ticks 2-3 (4/6 < 7)");
    sh1_mapmsg_tick(&m, 1.0 / 30.0);            /* tick 4: 8 > 7 */
    CHECK(m.rolloutDone == 1, "F3 mid-~D: the latch fires tick 4 (8 > 7 — the static covered the pre-~D glyphs)");
    CHECK(m.displayLength == 8, "F3 the STATIC displayLength keeps its +2 progression (8, not 400)");
}
"""

HARNESS_F2 = r"""
static void sec_f2(void) {
    printf("[F2] the 9-~N cap (text_draw.c:735 + :772-794, map_msg.c:294-300)\n");
    const char *next = "NEXT";
    sh1_mapmsg_start(&m, "~J0(0.1) 0~N1~N2~N3~N4~N5~N6~N7~N8~N9");
    sh1_mapmsg_set_chain(&m, &next, 1);
    sh1_mapmsg_tick(&m, 1.0 / 30.0);            /* tick 1 */
    CHECK(m.endForm == 2, "F2 the cap sets endForm 2 (returnCode stays None)");
    int escaped = 0;
    for (int t = 2; t <= 300; t++)
        if (sh1_mapmsg_tick(&m, 1.0 / 30.0) || m.rolloutDone) { escaped = t; break; }
    CHECK(escaped == 0,
          "F2 300 ticks: NEVER latches, NEVER finishes (the engine's own dead end)");
    CHECK(m.text[0] == '~', "F2 the text never chained (None is never latched)");
}
"""

HARNESS_F4 = r"""
static void sec_f4(void) {
    printf("[F4] the chain advance resets audioType (text_draw.c:367-368)\n");
    const char *succ[1] = { "~J0(0.1) B ~E " };
    sh1_mapmsg_start(&m, "~J0(0.1) A");         /* the '\0' Terminate form */
    sh1_mapmsg_set_chain(&m, succ, 1);
    int chained = 0;
    for (int t = 1; t <= 5; t++)
        if (!sh1_mapmsg_tick(&m, 1.0 / 30.0) && m.text == succ[0]) { chained = t; break; }
    CHECK(chained == 5, "F4 the Terminate chain fires on tick 5 (timer 1-136 -> 0)");
    CHECK(m.audioType == 0,
          "F4 the chain resets audioType (WidthsCompute's head, map_msg.c:248)");
    CHECK(m.timerQ12 == MAPMSG_NO_VALUE, "F4 the chain resets the timer to NO_VALUE");
    sh1_mapmsg_tick(&m, 1.0 / 30.0);            /* the successor's tick 1 */
    CHECK(m.audioType == 1 && m.timerQ12 == 409,
          "F4 the successor's own ~J arms (409) — no decrement on the arm tick");
    int fin = 0;
    for (int t = 7; t <= 12; t++)
        if (sh1_mapmsg_tick(&m, 1.0 / 30.0)) { fin = t; break; }
    CHECK(fin == 10, "F4 the successor finishes by its own ~E + timer (tick 10)");
}
"""

HARNESS_F7 = r"""
static void sec_f7(void) {
    printf("[F7] the entry/chain frame draws and arms NOTHING (map_msg.c:120/:283)\n");
    const int haveFont = g_fontTim && sh1_glyph_font16_load(g_fontTim) == 0;
    if (!haveFont)
        printf("  (SKIP the draw checks: FONT16.TIM not loadable at %s)\n",
               g_fontTim ? g_fontTim : "(no path)");
    memset(fb, 0, sizeof(fb));
    sh1_mapmsg_start(&m, "~D\t~J0(1.0) Hi ~E ");  /* the CAFE head-~D form */
    sh1_mapmsg_draw_fb(320, 224, fb);
    if (haveFont)
        CHECK(!fb_dirty(), "F7 the entry frame draws NOTHING (the old draw walk flooded the ~D here)");
    CHECK(m.timerQ12 == MAPMSG_NO_VALUE,
          "F7 the entry frame arms NO ~J (the old draw walk armed 4096 here)");
    sh1_mapmsg_tick(&m, 1.0 / 30.0);            /* the first display tick */
    CHECK(m.timerQ12 == 4096 && m.audioType == 1,
          "F7 the first DISPLAY tick's walk arms the ~J (4096, after the countdown check)");
    sh1_mapmsg_draw_fb(320, 224, fb);
    if (haveFont)
        CHECK(fb_dirty(), "F7 the first display frame draws (the ~D flood, one tick in)");
}
"""

HARNESS_MAIN = r"""
int main(int argc, char **argv) {
    g_fontTim = argc > 1 ? argv[1] : NULL;
%s
    printf("[forms] %%s (%%d fails)\n", fails ? "FAIL" : "ALL PASS", fails);
    return fails ? 1 : 0;
}
"""

HARNESS_SECTIONS = {"F1": HARNESS_F1, "F3": HARNESS_F3, "F2": HARNESS_F2,
                    "F4": HARNESS_F4, "F7": HARNESS_F7}


def build_harness():
    calls = "".join(f"    sec_{s.lower()}();\n" for s in ENABLED)
    body = "".join(HARNESS_SECTIONS[s] for s in ENABLED)
    return HARNESS_PRE + body + (HARNESS_MAIN % calls)


def text_of(path):
    return open(path, "r", encoding="utf-8", errors="replace").read()


def main():
    print("=" * 72)
    print("W141 MAPMSG WALK-FORMS TEST (sections: %s)" % ", ".join(ENABLED))
    print("=" * 72)
    fails = 0
    src = text_of(os.path.join(REPO, "src/sh1_mapmsg.c"))
    code = strip_comments(src)

    if "F1" in ENABLED:
        print("== F1: the ~E-at-NUL form ==")
        i_check = code.find('if (!*s) m->endForm = 1;')
        i_done = code.find('done:')
        fails += gate("the Terminate check sits BEFORE the done: label "
                      "(the ~E/cap gotos skip it)", 0 <= i_check < i_done)
        fails += gate("the ~E form cites its engine law (text_draw.c:870-873)",
                      "text_draw.c:870-873" in src)

    if "F3" in ENABLED:
        print("== F3: the ~D walk-LOCAL flood ==")
        # W200-F1 re-derivation (from the engine, map_msg.c:154-157/:286-292):
        # the static displayLength has TWO 400-writes in the engine — the
        # tick's :157 clamp (`displayLength = CLAMP(displayLength, 0,
        # MAP_MESSAGE_DISPLAY_ALL_LENGTH)`) and the pre-latch skip's :290
        # fast-forward (the else's `if (skip) displayLength =
        # MAP_MESSAGE_DISPLAY_ALL_LENGTH;`). The old census (exactly ONE
        # write) encoded the pre-W200 module — no input path at all. The
        # ~D law itself is unchanged: the walk's ~D case floods NOTHING
        # persistent (the walk-LOCAL parameter only, text_draw.c:866-868).
        walk_body = re.search(r"static int mapmsg_walk.*?\n\{(.*?)\n\}",
                              src, re.S).group(1)
        fails += gate("the ~D writes no persistent displayLength (the "
                      "walk's ~D case floods nothing — text_draw.c:866-868)",
                      "m->displayLength" not in strip_comments(walk_body))
        fails += gate("the two static 400-writes are the engine's own — "
                      "the tick's :157 clamp + the pre-latch skip's :290 "
                      "fast-forward (map_msg.c:286-292)",
                      code.count("m->displayLength = MAPMSG_DISPLAY_ALL_LENGTH;")
                      == 2)
        fails += gate("the dGlyphs field + the latch gate exist",
                      "m->dGlyphs" in code and "latchGate" in code)

    if "F2" in ENABLED:
        print("== F2: the 9-~N cap ==")
        fails += gate("the cap sets endForm 2", "m->endForm = 2" in code)
        fails += gate("the latch suppresses the cap form (endForm != 2)",
                      "m->endForm != 2 && m->displayLength > latchGate" in code)
        fails += gate("the anchor uses the WidthIdx form ((n - 1) / "
                      "(MAPMSG_MAX_LINES - n))",
                      "(n - 1) * MAPMSG_LINE_PITCH" in code and
                      "(MAPMSG_MAX_LINES - n) * 8" in code)

    if "F4" in ENABLED:
        print("== F4: the chain audioType reset ==")
        fails += gate("both chain sites reset the audioType",
                      code.count("m->audioType = 0;") == 2)
        fails += gate("the corrected law cites WidthsCompute's head "
                      "(text_draw.c:368)", "text_draw.c:368" in src)

    if "F7" in ENABLED:
        print("== F7: the entry-frame draw/arm gate ==")
        fails += gate("the freshText field + the draw gate exist",
                      "m->freshText" in code and
                      "if (m->freshText) { sh1_perf_exit(); return; }" in code)

    # ---- the corpus latency census (F1/F2/F3 are latent-only) ----------
    print("== THE CORPUS (the latency census) ==")
    sem_path = os.path.join(REPO, "tools", "driver_semantics.json")
    if os.path.isfile(sem_path):
        sem = json.load(open(sem_path))
        e_nul, maxn, dmid = 0, 0, 0
        for dr in sem["drivers"].values():
            for msg in dr.get("msgs") or []:
                for pg in msg.get("pages") or []:
                    t = pg if isinstance(pg, str) else pg.get("text", "")
                    if t.endswith("~E"):
                        e_nul += 1
                    maxn = max(maxn, t.count("~N"))
                    di = t.find("~D")
                    if di > 0:
                        dmid += 1
        if "F1" in ENABLED:
            fails += gate("no driver page ends exactly at '~E' (F1 latent)",
                          e_nul == 0, f"{e_nul} pages")
        if "F2" in ENABLED:
            fails += gate("no driver page reaches the 9-~N cap (F2 latent)",
                          maxn <= 8, f"max ~N = {maxn}")
        if "F3" in ENABLED:
            fails += gate("no driver page carries a mid-string ~D (F3 latent)",
                          dmid == 0, f"{dmid} pages")
    else:
        print("  (SKIP: no tools/driver_semantics.json)")

    # ---- the live harness (the real sources, compiled) ------------------
    print("== THE LIVE HARNESS ==")
    cc = os.environ.get("CC", "cc")
    with tempfile.TemporaryDirectory(prefix="w141_forms_") as tmp:
        csrc = os.path.join(tmp, "harness.c")
        open(csrc, "w").write(build_harness())
        exe = os.path.join(tmp, "harness")
        comp = subprocess.run(
            [cc, "-O2", "-std=c99", "-Wall", "-Wextra", "-Wno-unused-parameter",
             "-D_POSIX_C_SOURCE=200809L",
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
            run = subprocess.run([exe, font] if os.path.isfile(font) else [exe],
                                 capture_output=True, text=True, timeout=120)
            print("    " + run.stdout.replace("\n", "\n    ").rstrip())
            fails += gate("every walk-form law holds (exit 0)",
                          run.returncode == 0, f"rc={run.returncode}")

    # ---- the engine law (cited live when the decomp is present) ---------
    print("== THE ENGINE LAW ==")
    td = os.path.join(DECOMP, "src", "bodyprog", "text", "text_draw.c")
    mm = os.path.join(DECOMP, "src", "bodyprog", "text", "map_msg.c")
    if os.path.isfile(td):
        t = text_of(td)
        lines = t.splitlines()
        if "F1" in ENABLED:
            e = "\n".join(lines[869:873])
            fails += gate("the engine's ~E returns NO_VALUE (text_draw.c:870-873)",
                          "NO_VALUE" in e and "MAP_MSG_CODE_END" in e)
        if "F4" in ENABLED:
            h = "\n".join(lines[366:369])
            fails += gate("WidthsCompute's head resets g_MapMsg_AudioType "
                          "(text_draw.c:367-368)",
                          "g_MapMsg_AudioType = MapMsgAudioType_None" in h)
    else:
        print("  (SKIP: no decomp at %s — set $SH1_DECOMP)" % DECOMP)
    if os.path.isfile(mm) and "F7" in ENABLED:
        t = text_of(mm)
        lines = t.splitlines()
        fails += gate("the engine's init tick returns before the draw "
                      "(map_msg.c:120)", "return MapMsgState_Finish;" in
                      "\n".join(lines[118:121]))

    print("=" * 72)
    n = len(GATES)
    bad = sum(1 for _, ok, _ in GATES if not ok)
    print(f"{'ALL PASS' if bad == 0 else f'{bad} FAIL'} — {n - bad}/{n} gates")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
