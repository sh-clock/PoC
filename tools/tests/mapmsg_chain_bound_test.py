#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mapmsg_chain_bound_test.py — W134-A9: THE Sh1MapMsg.chain BOUND GATE
(A4 root cause A — the highest-value crash fix).

THE BUG (A4 §6.3A, verbatim): "A live buffer overflow — Sh1MapMsg.chain[8]"
(src/sh1_mapmsg.c:136). sh1_mapmsg_set_chain (:416-421) wrote n successor
pointers with only the caller's mercy for a bound, and the caller passes up
to SH1_DMS_SEM_PAGES - 1 = 63 (sh1_dms.c:2645-2652, SH1_DMS_SEM_PAGES 64 —
the W127 "F4 the 8-page extraction cap" fix raised the EXTRACTOR to 64
pages without raising the 8-slot consumer). The corpus's live data
(tools/driver_semantics.json) proves the overflow is reachable: 11 msg
rows carry 10-15 pages (AQSH1 23/29/36, CAFE 14, HIDDEN1 3 (15!),
HP1F03 18, HSPTL6 5, POOL1 26, SIP 21/23/25) — every one wrote 2-7
pointers past the struct end -> Sh1MapMsg tail corruption (chainN/
chainIdx/half + the adjacent statics) -> the "some cutscenes ... the app
crashes" family. (An intermediate `if (n > 8) n = 8;` clamp traded the
overflow for a silent page DROP — the 16 >8-page rows lost their
successors and stalled mid-cutscene.)

THE FIX: chain[MAPMSG_CHAIN_MAX = 64] (the caller's own 63-successor cap
+1), set_chain bounded at 64 with a loud clamp, n<0 -> the empty chain,
and the compile-time typedef guard (63 successors MUST fit or the build
fails).

THIS GATE proves, against the REAL sources:
  1. THE STRUCT LAW   — chain[MAPMSG_CHAIN_MAX], the guard typedef, the
                        old [8]/n>8 forms gone.
  2. THE CORPUS      — tools/driver_semantics.json LIVE: the >8-page rows
                        exist (16 rows; 11 rows >= 10 pages = the actual
                        overflow family, max 15 pages -> 14 successors).
  3. THE LIVE WRITE  — a C harness compiled from the real sh1_mapmsg.c
    (the unity include — the same form sh1_dms.c sees in fog_poc.c):
    writes 63 pointers, asserts NO corruption (32 guard bytes after the
    struct end, byte-exact), chainN == 63, all 63 slots hold the exact
    pointers, and the V54 chain CONSUMPTION walks all 63 successors
    (sh1_mapmsg_input_advance, the Terminate form) before finishing;
    then the >64 clamp (65 -> 64, the loud print), and the negative
    count -> the empty chain.
  4. THE ENGINE LAW   — the decomp's map_msg.c chains successors with NO
    cap of its own (g_MapMsg_CurrentIdx++, :229-283) — the bound is the
    port's own caller contract, cited live when $SH1_DECOMP is present.

Usage: python3 tools/tests/mapmsg_chain_bound_test.py
       (needs cc; SKIP when the corpus JSON is absent)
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


def strip_comments(s):
    return re.sub(r"/\*.*?\*/", "", s, flags=re.S)

GATES = []


def gate(name, ok, detail=""):
    GATES.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" +
          (f" — {detail}" if detail else ""))
    return 0 if ok else 1


HARNESS = r"""
/* mapmsg_chain_harness.c — the W134-A9 chain bound proof (compiled by
 * mapmsg_chain_bound_test.py; the w128_d3_clipharness.c unity pattern). */
#define _POSIX_C_SOURCE 200809L   /* the unity build's own feature macro
                                    * (sh1_platform.c:99) — the perf TU's
                                    * clock_gettime needs it */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <stdint.h>   /* the unity build's include order supplies this
                       * before sh1_mapmsg.c (fog_poc.c); the standalone
                       * harness supplies it itself */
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

#include "sh1_perf.h"   /* the W128-F zone hooks' prototypes (the
                          * perf TU links below; the hooks early-out
                          * on one int — they never alter the walk) */

#include "sh1_mapmsg.c"      /* the unity form: the Sh1MapMsg type + the
                              * chain law are the REAL shipped sources */

/* the guard frame: 32 bytes AFTER the struct end catch any write past
 * Sh1MapMsg's tail (the old chain[8] form's overflow lane) */
static union {
    Sh1MapMsg m;
    unsigned char pad[sizeof(Sh1MapMsg) + 32];
} u;
static const char *succ[64];
static char txt[64][8];

static int guard_intact(void) {
    for (size_t i = sizeof(Sh1MapMsg); i < sizeof(u.pad); i++)
        if (u.pad[i] != 0xA5) return 0;
    return 1;
}

int main(void) {
    int fails = 0;
    printf("[chain] sizeof(Sh1MapMsg) = %d (chain[%d] = %d bytes of it)\n",
           (int)sizeof(Sh1MapMsg), MAPMSG_CHAIN_MAX,
           (int)(MAPMSG_CHAIN_MAX * (int)sizeof(const char *)));
    for (int i = 0; i < 64; i++) {
        snprintf(txt[i], sizeof(txt[i]), "p%d", i);
        succ[i] = txt[i];
    }

    /* ---- THE 63-POINTER WRITE (the caller's own bound) ------------- */
    memset(u.pad, 0xA5, sizeof(u.pad));       /* the guard frame arms    */
    sh1_mapmsg_start(&u.m, "page0");
    u.m.endForm = 1;          /* the Terminate form (text_draw.c:887-889) */
    sh1_mapmsg_set_chain(&u.m, succ, 63);
    int ok = u.m.chainN == 63 && u.m.chainIdx == 0;
    if (!ok) fails++;
    printf("[chain] 63 pointers: chainN=%d chainIdx=%d\n",
           u.m.chainN, u.m.chainIdx);
    for (int i = 0; i < 63; i++)              /* every slot byte-exact   */
        if (u.m.chain[i] != succ[i]) {
            printf("[chain] slot %d mismatch\n", i);
            fails++;
            break;
        }
    if (!guard_intact()) { fails++; }
    printf("[chain] guard frame after the struct end: %s\n",
           guard_intact() ? "INTACT" : "CLOBBERED");

    /* ---- THE V54 CONSUMPTION: all 63 successors, then FINISH -------
     * W200-F1 RE-DERIVATION (from the engine, map_msg.c:165-300): the
     * input transition lives INSIDE the rolloutState == NO_VALUE gate
     * (:165-166) — a pre-latch input only fast-forwards (:286-292, the
     * PoC's return 2); each chain advance closes the gate (:269
     * rolloutState = 0) and the successor's own display ticks re-latch
     * it (:294-300 — the budget surviving the last glyph,
     * text_draw.c:951-958). The old loop drove 63 BARE input_advance
     * calls with no ticks between — the pre-W200 law (one input chained
     * regardless of the rollout state, an exit the engine doesn't
     * have). The engine-true consumption interleaves the ticks: each
     * advance waits for the CURRENT page's rollout latch first. */
    int walked = 0, bad = 0;
    for (int i = 0; i < 63; i++) {
        int guard = 0;
        while (!u.m.rolloutDone && guard++ < 512)
            sh1_mapmsg_tick(&u.m, 1.0 / 30.0);   /* the page's display ticks */
        if (!u.m.rolloutDone || sh1_mapmsg_input_advance(&u.m) != 1) {
            bad = 1; break;
        }
        if (u.m.text != succ[i]) { bad = 1; break; }
        walked++;
    }
    if (bad) fails++;
    printf("[chain] chain walk: %d of 63 successors consumed%s\n",
           walked, bad ? " (BROKE)" : "");
    {
        int guard = 0;
        while (!u.m.rolloutDone && guard++ < 512)
            sh1_mapmsg_tick(&u.m, 1.0 / 30.0);   /* the last page's ticks */
        if (sh1_mapmsg_input_advance(&u.m) != 0) fails++;  /* the 64th: FINISH */
    }
    printf("[chain] the 64th advance FINISHES (the chain is exhausted)\n");

    /* ---- THE >64 CLAMP (the hostile count) ------------------------- */
    memset(u.pad, 0xA5, sizeof(u.pad));
    sh1_mapmsg_start(&u.m, "page0");
    sh1_mapmsg_set_chain(&u.m, succ, 65);
    if (u.m.chainN != 64 || !guard_intact()) fails++;
    printf("[chain] 65 -> clamped to chainN=%d, guard %s\n",
           u.m.chainN, guard_intact() ? "INTACT" : "CLOBBERED");

    /* ---- THE NEGATIVE COUNT (the empty chain) ---------------------- */
    sh1_mapmsg_set_chain(&u.m, succ, -3);
    if (u.m.chainN != 0 || u.m.chainIdx != 0) fails++;
    printf("[chain] -3 -> chainN=%d (the empty chain)\n", u.m.chainN);

    printf("[chain] %s (%d fails)\n", fails ? "FAIL" : "ALL PASS", fails);
    return fails ? 1 : 0;
}
"""


def text_of(path):
    return open(path, "r", encoding="utf-8", errors="replace").read()


def main():
    print("=" * 72)
    print("W134-A9 MAPMSG CHAIN BOUND TEST (the Sh1MapMsg.chain[8]->[64] fix)")
    print("=" * 72)
    fails = 0
    src = text_of(os.path.join(REPO, "src/sh1_mapmsg.c"))
    src_code = strip_comments(src)   # the citations live in comments
    set_chain_body = strip_comments(
        re.search(r"void sh1_mapmsg_set_chain.*?\n\{(.*?)\n\}",
                  src, re.S).group(1))

    # ---- 1. THE STRUCT LAW (the real source) --------------------------
    print("== 1. THE STRUCT LAW ==")
    fails += gate("the chain is sized at the caller's own cap "
                  "(chain[MAPMSG_CHAIN_MAX], 64 slots)",
                  "const char *chain[MAPMSG_CHAIN_MAX];" in src)
    fails += gate("MAPMSG_CHAIN_MAX is 64 (SH1_DMS_SEM_PAGES 64 — the "
                  "caller passes at most 63 successors)",
                  "#define MAPMSG_CHAIN_MAX            64" in src)
    fails += gate("the compile-time guard pins 63 successors",
                  "mapmsg_chain_fits_63_successors" in src and
                  "(MAPMSG_CHAIN_MAX >= 63) ? 1 : -1" in src)
    fails += gate("the old overflow lane is gone (no chain[8], no "
                  "silent n>8 clamp in the shipped law)",
                  "chain[8]" not in src_code and
                  "if (n > 8) n = 8;" not in set_chain_body)
    fails += gate("set_chain bounds at MAPMSG_CHAIN_MAX with the loud "
                  "clamp", "n > MAPMSG_CHAIN_MAX" in src and
                  "[mapmsg] set_chain" in src)

    # ---- 2. THE CORPUS (the live overflow census) ----------------------
    print("== 2. THE CORPUS CENSUS ==")
    sem_path = os.path.join(REPO, "tools", "driver_semantics.json")
    if not os.path.isfile(sem_path):
        print("  (SKIP: no tools/driver_semantics.json)")
    else:
        sem = json.load(open(sem_path))
        over8 = []
        over9 = []
        maxp = 0
        for name, dr in sem["drivers"].items():
            for i, m in enumerate(dr.get("msgs") or []):
                np = m.get("nPages") or len(m.get("pages") or [])
                maxp = max(maxp, np)
                if np > 8:
                    over8.append((name, i, np))
                if np >= 10:
                    over9.append((name, i, np))
        fails += gate("the corpus carries >8-page msg rows (the old [8] "
                      "family — every one lost successors, 11 of them "
                      "overflowed before the clamp era)",
                      len(over8) >= 11, f"{len(over8)} rows, max {maxp} pages")
        fails += gate("the >=10-page overflow rows (the A4 root-cause-A "
                      "census) live in the corpus", len(over9) == 11,
                      f"{len(over9)} rows: " +
                      ", ".join(f"{n}:{p}" for n, _, p in over9))
        fails += gate("the max successor count the caller can pass "
                      "(maxPages-1) fits the 64-slot chain",
                      maxp - 1 < 64, f"max {maxp} pages -> {maxp - 1} succ")

    # ---- 3. THE LIVE WRITE (the real source, compiled) ----------------
    print("== 3. THE LIVE WRITE (the harness) ==")
    cc = os.environ.get("CC", "cc")
    with tempfile.TemporaryDirectory(prefix="w134_chain_") as tmp:
        csrc = os.path.join(tmp, "harness.c")
        open(csrc, "w").write(HARNESS)
        exe = os.path.join(tmp, "harness")
        comp = subprocess.run(
            [cc, "-O2", "-std=c99", "-Wall", "-Wextra",
             "-Wno-unused-parameter",
             # the unity build's own macro (sh1_platform.c:99) — every TU
             # here, the perf clock law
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
            fails += gate("the harness compiles from the real sources "
                         "(sh1_mapmsg.c + sh1_glyph.c)", True)
            run = subprocess.run([exe], capture_output=True, text=True,
                                timeout=120)
            print("    " + run.stdout.replace("\n", "\n    ").rstrip())
            fails += gate("the 63-pointer write + the walk + the clamps "
                         "all hold (exit 0)", run.returncode == 0,
                         f"rc={run.returncode}")

    # ---- 4. THE ENGINE LAW (cited live when the decomp is present) -----
    print("== 4. THE ENGINE LAW ==")
    mm = os.path.join(DECOMP, "src", "bodyprog", "text", "map_msg.c")
    if os.path.isfile(mm):
        t = text_of(mm)
        fails += gate("the engine chains successors with NO cap of its own "
                      "(g_MapMsg_CurrentIdx++, map_msg.c:229-283 — the "
                      "bound is the port's caller contract)",
                      "g_MapMsg_CurrentIdx" in t)
    else:
        print("  (SKIP: no decomp at %s — set $SH1_DECOMP)" % DECOMP)

    print("=" * 72)
    n = len(GATES)
    bad = sum(1 for _, ok, _ in GATES if not ok)
    print(f"{'ALL PASS' if bad == 0 else f'{bad} FAIL'} — {n - bad}/{n} gates")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
