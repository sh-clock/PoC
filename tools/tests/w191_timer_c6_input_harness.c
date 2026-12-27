/* ==================================================================== */
/* W191 — THE timer_C6 INPUT-SCALING GATE.                               */
/*                                                                      */
/* THE ENGINE LAW (the decomp, verbatim — WorldGfx_CharaDraw,           */
/* src/bodyprog/world/draw.c:1271-1283): while the chara's fade timer   */
/* != 0 the whole chara draw's lighting runs on the SCALED TINT —        */
/*                                                                      */
/*   tintColor = g_WorldEnvRenderWork.worldTintColor;                    */
/*   WorldEnvRender_WorldLightingParamSet(lightMode, wLI, maxB,         */
/*       Q12_MULT_PRECISE(Q12(1.0f) - timer, worldTintColor.r) << 5,    */
/*       ... g/b ...);            <- the scaled tint is the chain INPUT */
/*   func_80045534(...);          <- the chara draw (GTE chains inside) */
/*   WorldEnvRender_WorldLightingParamSet(..., tintColor.r << 5, ...);  */
/*                                 <- the restore (draw.c:1281-1286)    */
/*                                                                      */
/* Q12_MULT_PRECISE = ((s64)a*b)>>12 (fixed_point.h:196-197); the       */
/* <<5/>>5 roundtrip through WorldEnvRender_WorldLightingParamSet       */
/* (bodyprog_80055028.c:178: worldTintColor.r = tintR >> 5) is          */
/* value-neutral, so the chain input is sc = ((f*tint)>>12) with        */
/* f = 4096 - CLAMP(timer, 0, 4096) (draw.c:1257). The enum-0 pre-pass   */
/* re-runs on the scaled tint: field_8 = dpsc(sc, 4096-wLI) =           */
/* sat8(sc*wLI/4096) (bodyprog_80056D8C.c:681-686).                      */
/*                                                                      */
/* THE DEFECT THIS GATE PINS (fixed in W191, sh1_render.c): the port    */
/* applied the (1-t) product to the chain OUTPUT —                        */
/*    vcol = (sat8(chain(tint)) * f) >> 12                              */
/* instead of the engine's                                               */
/*    vcol = sat8(chain((f*tint) >> 12))                                */
/* The two forms differ in the saturation band (the engine HOLDS a       */
/* saturated 255 until the scaled input itself leaves the band) and by  */
/* the truncation order elsewhere (the engine floors the tint BEFORE    */
/* the chain).                                                           */
/*                                                                      */
/* THE CHAINS: gte_dpcs_fc0 / gte_dpcl_fc0 are transcribed VERBATIM     */
/* from src/sh1_env.c:359-379 / :381-396 (the w130 verbatim-            */
/* transcription pattern) — the harness reads the real source at        */
/* runtime and asserts the transcription still matches it (any drift     */
/* of the chain functions in sh1_env.c fails the gate).                  */
/*                                                                      */
/* Build: cc -O2 -std=c99 -Wall -Wextra -Wno-unused-function \
 *          -o /tmp/w191c tools/tests/w191_timer_c6_input_harness.c -lm */
/* ==================================================================== */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static long g_checks = 0, g_fail = 0;
#define CHECK(cond, msg) do { \
    g_checks++; \
    if (!(cond)) { g_fail++; printf("FAIL %ld: %s\n", g_checks, msg); } \
} while (0)

/* ---- clamp16 — sh1_env.c:349-355, verbatim -------------------------- */
static inline int16_t clamp16(int v) {
    if (v < -0x8000) return (int16_t)-0x8000;
    if (v > 0x7FFF)  return (int16_t)0x7FFF;
    return (int16_t)v;
}

/* ---- GTE DPCS(color, IR0=k, FC=(0,0,0)) — sh1_env.c:359-379 --------- */
static int gte_dpcs_fc0(int c, int k) {
    int64_t inMac = (int64_t)c << 16;
    int IR = clamp16((int)(((int64_t)0 - inMac) >> 12));   /* FC = 0 */
    int64_t mac = ((int64_t)IR * k + inMac) >> 12;
    int v = (int)(mac >> 4);
    return v < 0 ? 0 : (v > 0xFF ? 0xFF : v);
}

/* ---- GTE DPCL(RGB, IR=light<<5, IR0=fog<<4, FC=0) — sh1_env.c:381-396 */
static int gte_dpcl_fc0(int tint, int lightIR, int fogIR0) {
    int64_t inMac = (int64_t)((int64_t)tint * lightIR) * 16;
    int IR = clamp16((int)(((int64_t)0 - inMac) >> 12));   /* FC = 0 */
    int64_t mac = ((int64_t)IR * fogIR0 + inMac) >> 12;
    int v = (int)(mac >> 4);
    return v < 0 ? 0 : (v > 0xFF ? 0xFF : v);
}

/* ---- the transcription-integrity check: the REAL sh1_env.c chain --- */
static int source_chains_intact(void) {
    /* run from the repo root (cc tools/tests/...) or from tools/tests —
     * try both, plus the harness's own directory via argv[0]-free probe */
    static const char *paths[] = {
        "../../src/sh1_env.c",            /* cwd = tools/tests       */
        "src/sh1_env.c",                 /* cwd = the repo root     */
        NULL,
    };
    FILE *fp = NULL;
    for (int i = 0; paths[i] && !fp; i++) fp = fopen(paths[i], "r");
    if (!fp) return 0;
    static const char *need[] = {
        "static int gte_dpcs_fc0(int c, int k) {",
        "static int gte_dpcl_fc0(int tint, int lightIR, int fogIR0) {",
        "int64_t inMac = (int64_t)c << 16;",
        "int64_t inMac = (int64_t)((int64_t)tint * lightIR) * 16;",
        "int IR = clamp16((int)(((int64_t)0 - inMac) >> 12));",
        "int64_t mac = ((int64_t)IR * k + inMac) >> 12;",
        "int64_t mac = ((int64_t)IR * fogIR0 + inMac) >> 12;",
        NULL,
    };
    int found[8] = {0};
    char ln[512];
    while (fgets(ln, sizeof ln, fp))
        for (int i = 0; need[i]; i++)
            if (!found[i] && strstr(ln, need[i])) { found[i] = 1; break; }
    fclose(fp);
    for (int i = 0; need[i]; i++)
        if (!found[i]) { printf("  (source drift: %s)\n", need[i]); return 0; }
    return 1;
}

/* ---- the two application forms -------------------------------------- */
/* the ENGINE (W191) form: the scaled tint is the chain INPUT.
 * sc = Q12_MULT_PRECISE(f, tint) = ((s64)f*tint)>>12 — draw.c:1271-1279 */
static int engine_dpcl(int tint, int lightIR, int fogIR0, int f) {
    int sc = (int)(((int64_t)f * (int64_t)tint) >> 12);
    return gte_dpcl_fc0(sc, lightIR, fogIR0);
}
static int engine_dpcs(int tint, int k, int f) {
    int sc = (int)(((int64_t)f * (int64_t)tint) >> 12);
    return gte_dpcs_fc0(sc, k);
}
/* the pre-W191 port form: the product applied to the chain OUTPUT */
static int old_dpcl(int tint, int lightIR, int fogIR0, int f) {
    int out = gte_dpcl_fc0(tint, lightIR, fogIR0);
    return (out * f) >> 12;
}
static int old_dpcs(int tint, int k, int f) {
    int out = gte_dpcs_fc0(tint, k);
    return (out * f) >> 12;
}
/* the enum-0 pre-pass on the scaled tint (the engine form) vs the
 * pre-W191 scaled pre-pass result (the output form) */
static int engine_tinteff(int tint, int wLI, int f) {
    int sc = (int)(((int64_t)f * (int64_t)tint) >> 12);
    int v = (int)(((int64_t)sc * (int64_t)wLI) / 4096);
    return v < 0 ? 0 : (v > 0xFF ? 0xFF : v);
}
static int old_tinteff(int tint, int wLI, int f) {
    int v = (int)(((int64_t)tint * (int64_t)wLI) / 4096);
    int eff = v < 0 ? 0 : (v > 0xFF ? 0xFF : v);
    return (eff * f) >> 12;
}

int main(void) {
    printf("W191 timer_C6 INPUT-scaling gate\n");

    CHECK(source_chains_intact(),
          "T0. the transcribed chains still match src/sh1_env.c:359-396 "
          "verbatim (transcription-integrity)");

    /* ---- T1: the hand-derived discrimination cases (exact values) --- */
    {
        /* saturated band: tint 255, light 200 (lightIR 6400), fog ramp 0:
         * engine sc = 2048*255>>12 = 127 -> chain = sat8(127*6400/4096)
         * = 198; old = sat8(255*6400/4096)=255 -> (255*2048)>>12 = 127 */
        CHECK(engine_dpcl(255, 6400, 0, 2048) == 198,
              "T1a. DPCL saturated-adjacent case: engine = 198");
        CHECK(old_dpcl(255, 6400, 0, 2048) == 127,
              "T1b. the pre-W191 output-scale form = 127 (the defect)");
        /* the saturation HOLD: tint 255, light 255, ramp 0, f = 4095:
         * engine sc = 4095*255>>12 = 254 -> 254*8160/4096 = 506 -> 255;
         * old = 255*(4095)>>12 = 254 — the engine still pegged at 255 */
        CHECK(engine_dpcl(255, 8160, 0, 4095) == 255,
              "T1c. DPCL saturation hold: engine = 255 at f=4095");
        CHECK(old_dpcl(255, 8160, 0, 4095) == 254,
              "T1d. the old form already dimmed to 254");
        /* mid fade: engine 253 vs old 127 */
        CHECK(engine_dpcl(255, 8160, 0, 2048) == 253,
              "T1e. DPCL mid-fade: engine = 253");
        CHECK(old_dpcl(255, 8160, 0, 2048) == 127,
              "T1f. the old form = 127");
        /* DPCS fog-off twin: light 255 -> k = 4096-8160 = -4064;
         * engine sc=127 -> v = 127*(4096-k)/4096 = 127*8160/4096 = 253;
         * old: sat8(255*8160/4096 = 508) = 255 -> 255*2048>>12 = 127 */
        CHECK(engine_dpcs(255, 4096 - 255 * 32, 2048) == 253,
              "T1g. DPCS fog-off: engine = 253 (sc 127, k -4064)");
        CHECK(old_dpcs(255, 4096 - 255 * 32, 2048) == 127,
              "T1h. the old form = 127");
        /* the LSB (truncation-order) case: the UNSATURATED band —
         * tint 3, light 171 (lightIR 5472), ramp 0, f 2048:
         * engine sc = 1 -> 1*5472/4096 = 1.33 -> 1;
         * old: 3*5472/4096 = 4.00 -> 4 -> (4*2048)>>12 = 2 */
        CHECK(engine_dpcl(3, 5472, 0, 2048) == 1,
              "T1i. the LSB truncation-order case: engine = 1");
        CHECK(old_dpcl(3, 5472, 0, 2048) == 2,
              "T1j. the old form = 2 (the floors straddle)");
        /* enum-0 pre-pass: tint 255, wLI 4505 (Q12 1.1), f 2048:
         * engine sc=127 -> 127*4505/4096 = 139; old: 255 (saturated
         * tintEff) * 2048 >> 12 = 127 */
        CHECK(engine_tinteff(255, 4505, 2048) == 139,
              "T1k. the enum-0 pre-pass on the scaled tint = 139");
        CHECK(old_tinteff(255, 4505, 2048) == 127,
              "T1l. the old scaled-tintEff form = 127");
    }

    /* ---- T2: the no-fade invariance (f == 4096: old == engine) ------ */
    {
        static const int tints[] = {0, 1, 64, 121, 128, 138, 200, 254, 255};
        static const int lights[] = {0, 1, 7, 8, 16, 64, 128, 200, 255};
        static const int ramps[] = {0, 32, 64, 128, 192, 254, 255};
        int nDiff = 0, nTotal = 0;
        for (unsigned a = 0; a < sizeof tints / sizeof *tints; a++)
            for (unsigned b = 0; b < sizeof lights / sizeof *lights; b++)
                for (unsigned r = 0; r < sizeof ramps / sizeof *ramps; r++) {
                    int tint = tints[a], light = lights[b], ramp = ramps[r];
                    int lightIR = light << 5, fogIR0 = ramp << 4;
                    /* f = 4096 (no fade): the two forms are identical */
                    CHECK(engine_dpcl(tint, lightIR, fogIR0, 4096) ==
                              gte_dpcl_fc0(tint, lightIR, fogIR0),
                          "T2a. no-fade identity (DPCL)");
                    CHECK(old_dpcl(tint, lightIR, fogIR0, 4096) ==
                              engine_dpcl(tint, lightIR, fogIR0, 4096),
                          "T2b. no-fade old == engine (DPCL)");
                    CHECK(engine_dpcs(tint, 4096 - lightIR, 4096) ==
                              gte_dpcs_fc0(tint, 4096 - lightIR),
                          "T2c. no-fade identity (DPCS)");
                    /* the mid-fade divergence census */
                    nTotal++;
                    if (old_dpcl(tint, lightIR, fogIR0, 2048) !=
                        engine_dpcl(tint, lightIR, fogIR0, 2048)) nDiff++;
                }
        printf("  (battery: %d/%d DPCL cells diverge at f=2048)\n",
               nDiff, nTotal);
        CHECK(nDiff > 20,
              "T2d. the mid-fade divergence census over the battery "
              "(>20 cells differ — the defect class is broad)");
    }

    /* ---- T3: the full-fade endpoint (f == 0 -> black) --------------- */
    CHECK(engine_dpcl(255, 8160, 0, 0) == 0 &&
              engine_dpcs(255, -4096, 0) == 0 &&
              engine_tinteff(255, 4505, 0) == 0,
          "T3. f=0 (timer = 1.0): every engine form lands at 0 (black)");

    /* ---- T4: the fade monotonicity (engine form never brightens) ---- */
    {
        int bad = 0;
        for (int tint = 0; tint <= 255; tint += 5)
            for (int light = 8; light <= 255; light += 5)
                for (int ramp = 0; ramp <= 255; ramp += 32) {
                    int prev = 256;
                    for (int f = 4096; f >= 0; f -= 256) {
                        int v = engine_dpcl(tint, light << 5, ramp << 4, f);
                        if (v > prev) bad++;
                        prev = v;
                    }
                }
        CHECK(bad == 0, "T4. the engine form is monotone non-increasing "
                       "in the fade over the sampled domain");
    }

    printf("\nW191 timer_C6 INPUT gate: %ld checks, %s\n", g_checks,
           g_fail ? "FAIL" : "ALL PASS");
    return g_fail ? 1 : 0;
}
