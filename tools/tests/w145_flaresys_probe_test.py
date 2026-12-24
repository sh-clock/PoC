#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""w145_flaresys_probe_test.py — W145: the flare occlusion-probe pixel law.

W145 (audit/w145-fxpass-probe-py): the V42 A-3 contract in src/sh1_fx_pass.c
says the fb->z occlusion probe "must sample the pixel the light-center
sprite actually paints — the FX_TO_PX/FX_TO_PY map (engine px * scale +
center)". The pre-W145 probe truncated AFTER the +center sum; the FX_TO_PY
macro the sprites paint through truncates BEFORE it:

    pre-W145 probe : int py = scrY * scaleYQ + (int)(fb->h / 2);
    FX_TO_PY       : #define FX_TO_PY(v) ((int)((v) * scaleYQ) + (int)(fb->h / 2))

C truncation is toward zero, so for NEGATIVE scrLPos[1] (the light above
screen center) at NON-INTEGRAL scaleYQ = fb->h/224 the two forms differ by
1 row: the probe read the row ABOVE the sprite row — a phantom occlusion
flip of the exact class A-3 closed (identical at --res 320x224 and
640x448, where fb->h/224 is integral — consistent with A-3's own 640x448
regression story). The fix: the probe py line is the EXACT FX_TO_PY form.
The X half (line :84) is pure int math — bit-identical to FX_TO_PX either
way, unchanged.

Sections:
  ENGINE-LAW  — the decomp parsed LIVE ($SH1_DECOMP): the engine's own
                probe IS the painted pixel — shLensFlareSetLightSeed
                paints the 1x1 white TILE at the light's screen center
                (tile->x0/y0 = scr_l_pos->vx/vy, lens_flare.c:131-132)
                and the DR_MOVE readback rect is the SAME +center point
                (rect.x/y = vx/vy + screen/2, lens_flare.c:137-138): one
                coordinate identity, no scaling. shLensFlareDraw reads
                back that pixel ((pixels[0] & 0x7FFF) == 0x7FFF,
                lens_flare.c:227) — the law A-3 ports to the PoC's scaled
                resolutions: probe pixel == FX_TO_PX/FX_TO_PY pixel.
  PORT-SOURCE — src/sh1_fx_pass.c: the probe py line must be the exact
                FX_TO_PY trunc-toward-zero form (trunc BEFORE the
                +center sum); the px line the int-math FX_TO_PX form;
                the A-3 comment must record the trunc order and the
                divergence class.
  NUMERIC     — a compiled C harness (cc): the probe expressions EXTRACTED
                VERBATIM from the live source vs the FX_TO_PY/FX_TO_PX
                macro expressions EXTRACTED VERBATIM, across the full
                screen-space range at 640x360/640x480/640x448/320x224 —
                they must be bit-identical everywhere; plus the OLD
                trunc-after-sum form re-run independently to prove the
                battery has teeth (640x360 scrY=-12: old 160 vs the
                sprite's 161) and is inert at the integral scales.

CONTROL: on pristine main (40022ec1) this gate FAILS (the probe is the
trunc-AFTER-sum form — 23+1 FAILs below); on the branch it PASSES.

Usage: python3 tools/tests/w145_flaresys_probe_test.py   (needs cc)
Exit:  0 all PASS, 1 any FAIL
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get(
    "SH1_POC",
    os.path.abspath(os.path.join(HERE, "..", "..")))
DECOMP = os.environ.get("SH1_DECOMP", "/home/z/my-project/audit/decomp")

GATES = []


def gate(name, ok, detail=""):
    GATES.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" +
          (f" — {detail}" if detail else ""))
    return 0 if ok else 1


def text_of(path):
    return open(path, "r", encoding="utf-8", errors="replace").read()


def lines_of(path):
    return text_of(path).splitlines()


# ---------------------------------------------------------------- ENGINE LAW
def engine_law():
    print("== THE ENGINE LAW (decomp parsed LIVE at %s) ==" % DECOMP)
    fails = 0
    lf = os.path.join(DECOMP, "src", "bodyprog", "gfx", "lens_flare.c")
    if not os.path.isfile(lf):
        print("  (SKIP: no decomp at %s — set $SH1_DECOMP)" % DECOMP)
        return 0
    pc = lines_of(lf)

    # The white TILE paints at the light's screen center (:131-132) ...
    fails += gate("lens_flare.c:131: tile->x0 = scr_l_pos->vx",
                  "tile->x0 = scr_l_pos->vx;" in pc[130])
    fails += gate("lens_flare.c:132: tile->y0 = scr_l_pos->vy",
                  "tile->y0 = scr_l_pos->vy;" in pc[131])
    # ... and the DR_MOVE readback rect is the SAME +center point (:137-138):
    # the engine probes the exact pixel it painted — one coordinate
    # identity, no scaling (fb origin at screen center).
    fails += gate("lens_flare.c:137: rect.x = vx + screenW/2",
                  "rect.x = scr_l_pos->vx + (g_GameWork.gsScreenWidth / 2);"
                  in pc[136])
    fails += gate("lens_flare.c:138: rect.y = vy + screenH/2",
                  "rect.y = scr_l_pos->vy + (g_GameWork.gsScreenHeight / 2);"
                  in pc[137])
    # The visible verdict reads that pixel back (:227).
    fails += gate("lens_flare.c:227: (pixels[0] & 0x7FFF) == 0x7FFF",
                  "return (pixels[0] & 0x7FFF) == 0x7FFF;" in pc[226])
    return fails


# ---------------------------------------------------------------- PORT SOURCE
def port_source():
    print("== THE PORT SOURCE (src/sh1_fx_pass.c) ==")
    fails = 0
    fx = text_of(os.path.join(REPO, "src", "sh1_fx_pass.c"))

    # The probe py line: the EXACT FX_TO_PY trunc-toward-zero form.
    m_py = re.search(r"^ *int py = (.*?);[ \t]*$", fx, flags=re.M)
    fails += gate("the probe py line exists (one line, no wrap)",
                  m_py is not None)
    if m_py is None:
        return fails + 1
    py_expr = m_py.group(1)
    fails += gate("probe py = (int)(scrY * scaleYQ) + (int)(fb->h / 2) "
                  "(the EXACT FX_TO_PY trunc order)",
                  py_expr == "(int)(g_flaresys.scrLPos[1] * scaleYQ) "
                             "+ (int)(fb->h / 2)")
    fails += gate("the OLD trunc-after-sum form is gone "
                  "(no bare `scrY * scaleYQ + (int)(fb->h / 2)')",
                  py_expr != "g_flaresys.scrLPos[1] * scaleYQ "
                             "+ (int)(fb->h / 2)")

    # The probe px line: pure int math, the FX_TO_PX form.
    m_px = re.search(r"^ *int px = (.*?);[ \t]*$", fx, flags=re.M)
    fails += gate("the probe px line exists (one line, no wrap)",
                  m_px is not None)
    if m_px is not None:
        px_expr = m_px.group(1)
        fails += gate("probe px = scrX * scale + (int)(fb->w / 2) "
                      "(int math, bit-identical to FX_TO_PX)",
                      px_expr == "g_flaresys.scrLPos[0] * scale "
                                 "+ (int)(fb->w / 2)")

    # The macros the sprites paint through (:205-206) — the target form.
    m_mpy = re.search(r"^\s*#define FX_TO_PY\(v\) (.*)$", fx, flags=re.M)
    m_mpx = re.search(r"^\s*#define FX_TO_PX\(v\) (.*)$", fx, flags=re.M)
    fails += gate("FX_TO_PY(v) = ((int)((v) * scaleYQ) + (int)(fb->h / 2))",
                  m_mpy is not None and
                  m_mpy.group(1) ==
                  "((int)((v) * scaleYQ) + (int)(fb->h / 2))")
    fails += gate("FX_TO_PX(v) = ((int)((v) * scale) + (int)(fb->w / 2))",
                  m_mpx is not None and
                  m_mpx.group(1) ==
                  "((int)((v) * scale) + (int)(fb->w / 2))")

    # The A-3 contract block must record the trunc order + divergence class.
    fails += gate("the A-3 comment records the trunc order "
                  "(trunc-toward-zero BEFORE the +center sum)",
                  "trunc-toward-zero BEFORE the +center sum" in fx)
    fails += gate("the A-3 comment cites the divergence class "
                  "(scrY < 0 at non-integral scaleYQ, 1 row)",
                  re.search(r"scrY < 0 at non-integral", fx) is not None)
    return fails


# ------------------------------------------------------------------- NUMERIC
HARNESS = r"""
/* w145_flaresys_probe_harness.c — compiled by w145_flaresys_probe_test.py.
 * The PROBE/MACRO expressions below are EXTRACTED VERBATIM from the live
 * src/sh1_fx_pass.c; the OLD form is the independent pre-W145 law that
 * proves the battery has teeth. Frame is `int w, h;` (sh1_raster.c:5) —
 * the harness models fb->w/fb->h as int W/H. */
#include <stdio.h>

static int probe_py(int scrLY, float scaleYQ, int H) {
    return @PROBE_PY@;
}
static int probe_px(int scrLX, int scaleX, int W) {
    return @PROBE_PX@;
}
static int macro_py(int scrLY, float scaleYQ, int H) {
    return @MACRO_PY@;
}
static int macro_px(int scrLX, int scaleX, int W) {
    return @MACRO_PX@;
}
static int probe_old(int scrLY, float scaleYQ, int H) {
    /* the pre-W145 law: truncation AFTER the +center sum */
    return (int)(scrLY * scaleYQ + H / 2);
}

static int fails = 0;
#define CHECK(cond, name) do { \
    if (cond) printf("  PASS  %s\n", name); \
    else { printf("  FAIL  %s\n", name); fails++; } \
} while (0)

int main(void) {
    static const int dims[4][2] = {
        {640, 360}, {640, 480}, {640, 448}, {320, 224}
    };
    int eq_py = 1, eq_px = 1, teeth = 0, inert = 1, div_cases = 0;
    for (unsigned r = 0; r < sizeof(dims) / sizeof(dims[0]); r++) {
        int w = dims[r][0], h = dims[r][1];
        float scaleYQ = (float)h / 224.0f;   /* src/sh1_fx_pass.c:34 */
        int H = h, W = w;
        int scaleX = w / 320 > 0 ? w / 320 : 1;
        for (int scrY = -224; scrY < 224; scrY++) {
            if (probe_py(scrY, scaleYQ, H) != macro_py(scrY, scaleYQ, H))
                eq_py = 0;
            if (probe_old(scrY, scaleYQ, H) != macro_py(scrY, scaleYQ, H))
                div_cases++;
        }
        for (int scrX = -320; scrX < 320; scrX++) {
            if (probe_px(scrX, scaleX, W) != macro_px(scrX, scaleX, W))
                eq_px = 0;
        }
    }
    CHECK(eq_py, "NUMERIC: probe py == FX_TO_PY bit-identical over the full "
          "screen range at 640x360/640x480/640x448/320x224");
    CHECK(eq_px, "NUMERIC: probe px == FX_TO_PX bit-identical (int math)");

    /* The teeth: the OLD trunc-after-sum form diverges — the exact
     * divergence class: scrY < 0 at non-integral fb->h/224, 1 row. */
    float s360 = 360.0f / 224.0f;
    CHECK(probe_old(-12, s360, 360) == 160 && macro_py(-12, s360, 360) == 161,
          "NUMERIC: 640x360 scrY=-12: old probe 160 vs FX_TO_PY 161 "
          "(1 row ABOVE the sprite row — the audit's own proof point)");
    CHECK(probe_py(-12, s360, 360) == 161,
          "NUMERIC: the FIXED probe samples the sprite row (161) at "
          "640x360 scrY=-12");
    CHECK(div_cases > 20,
          "NUMERIC: the OLD form diverges on >20 rows across the battery "
          "(the battery catches it)");
    printf("    (the OLD trunc-after-sum form diverged on %d rows of the "
           "battery)\n", div_cases);
    /* Inert at the integral scales (A-3's regression story: identical
     * at 320x224 and 640x448 — the shipped default --res is 320x224). */
    float s224 = 224.0f / 224.0f, s448 = 448.0f / 224.0f;
    for (int scrY = -224; scrY < 224; scrY++) {
        if (probe_old(scrY, s224, 224) != macro_py(scrY, s224, 224)) inert = 0;
        if (probe_old(scrY, s448, 448) != macro_py(scrY, s448, 448)) inert = 0;
    }
    CHECK(inert, "NUMERIC: old==new at the integral scales 320x224/640x448 "
          "(the fix is inert there, incl. the 320x224 default)");

    printf("[laws] %s (%d fails)\n", fails ? "FAIL" : "ALL PASS", fails);
    return fails ? 1 : 0;
}
"""


def numeric():
    print("== THE NUMERIC HARNESS (probe + macro EXTRACTED VERBATIM) ==")
    fails = 0
    fx = text_of(os.path.join(REPO, "src", "sh1_fx_pass.c"))

    m_py = re.search(r"^ *int py = (.*?);[ \t]*$", fx, flags=re.M)
    m_px = re.search(r"^ *int px = (.*?);[ \t]*$", fx, flags=re.M)
    m_mpy = re.search(r"^\s*#define FX_TO_PY\(v\) (.*)$", fx, flags=re.M)
    m_mpx = re.search(r"^\s*#define FX_TO_PX\(v\) (.*)$", fx, flags=re.M)
    ok_src = all(m is not None for m in (m_py, m_px, m_mpy, m_mpx))
    fails += gate("all four expressions extracted from the live source",
                  ok_src)
    if not ok_src:
        return fails

    def cize(expr):
        """Translate an fb/g_flaresys expression to harness locals."""
        e = (expr.replace("g_flaresys.scrLPos[0]", "scrLX")
                 .replace("g_flaresys.scrLPos[1]", "scrLY")
                 .replace("fb->h", "H").replace("fb->w", "W"))
        e = re.sub(r"\bscale\b", "scaleX", e)  # \b keeps scaleYQ intact
        return e

    probe_py = cize(m_py.group(1))
    probe_px = cize(m_px.group(1))
    macro_py = re.sub(r"\bv\b", "scrLY", cize(m_mpy.group(1)))
    macro_px = re.sub(r"\bv\b", "scrLX", cize(m_mpx.group(1)))

    src = (HARNESS
           .replace("@PROBE_PY@", probe_py)
           .replace("@PROBE_PX@", probe_px)
           .replace("@MACRO_PY@", macro_py)
           .replace("@MACRO_PX@", macro_px))
    cc = os.environ.get("CC", "cc")
    with tempfile.TemporaryDirectory(prefix="w145_probe_") as tmp:
        csrc = os.path.join(tmp, "harness.c")
        open(csrc, "w").write(src)
        exe = os.path.join(tmp, "harness")
        comp = subprocess.run(
            [cc, "-O2", "-std=c99", "-Wall", "-Wextra", csrc, "-lm", "-o",
             exe], capture_output=True, text=True)
        if comp.returncode != 0:
            fails += gate("the harness compiles (the live source forms)",
                          False, comp.stderr[-400:])
            return fails
        fails += gate("the harness compiles (the live source forms)", True)
        run = subprocess.run([exe], capture_output=True, text=True,
                             timeout=120)
        print("    " + run.stdout.replace("\n", "\n    ").rstrip())
        fails += gate("every numeric law holds (exit 0)",
                      run.returncode == 0, f"rc={run.returncode}")
    return fails


def main():
    print("=" * 72)
    print("W145 FLARE PROBE-PIXEL LAWS TEST (sections: ENGINE-LAW, "
          "PORT-SOURCE, NUMERIC)")
    print("=" * 72)
    fails = engine_law()
    fails += port_source()
    fails += numeric()
    print("=" * 72)
    n = len(GATES)
    bad = sum(1 for _, ok, _ in GATES if not ok)
    print(f"{'ALL PASS' if bad == 0 else f'{bad} FAIL'} — {n - bad}/{n} gates")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
