/* lightning_family_test.c — W134-A5: the map7_s03 lightning/static family
 * unit gate (the w128_d3_clipharness.c pattern: #includes the port's
 * raster/blitter TUs directly so the real paint kernels run; links
 * src/sh1_gte.c for the RTPS seam).
 *
 * PROVES (the mission contract):
 *  [T1] the D_800ED274 table: prints all 18 rows + the sanity ranges
 *       (the flags {0,1}; the anchors among the 7 known VAs; the
 *       seg scalars inside the engine's own Q12 windows — pos_10
 *       [0, 12288], f12 [0, 8192], f14 [0, 255], f16 [0, 12288],
 *       speeds [0, 28672], f1E {0,1}). The Python driver
 *       tools/tests/lightning_table_check.py re-extracts the table from
 *       MAP7_S03.BIN at VA-0x800C9578 and cross-checks every scalar +
 *       anchor VA against this C table.
 *  [T2] state_set(1) -> tick produces beam-mesh draws in a window (the
 *       birth-flash row [1], func_800E4714 case 19, :5995).
 *  [T3] state_set(5) -> tick: the god barrage (3 bolts/frame, case 5,
 *       :4830-4847) — strikes spawn + bolt ribbon quads paint.
 *  [T4] state_set(4) -> the conversation strikes + the 11..17 s gate ramp
 *       (case 4, :4810-4828): the post-ramp window strikes > the
 *       pre-ramp window's.
 *  [T5] static_on(1) -> the 17 bone sprites draw (func_800DB288/DB154).
 *  [T6] epilogue(1, 6) -> the D_800ED8B0[6] dolly row fires (the
 *       DA774/DA550 spawn law) and the world sprites paint.
 *  [T7] reset() clears: every stat 0, state 0, no live bolts.
 *
 * THE VIEW: a fixed ENGINE-frame camera at (139.7, 1.5, -95.0) m looking
 * -z (the god anchor (139.7, 0, -99.2) lands centered, ~4.2 m in front:
 * TR[2] = +4.2) — the W219 frame law (3865e10): ln_project feeds the
 * engine-frame points RAW, so the camera carries the engine frame too and
 * the view's z-row negates (the -z look, diag(1, 1, -1) — the same
 * staging the w198_ln_dolly_order gate re-pinned; the old (x, -y, -z)
 * mirrored camera was tuned to the old mirrored feed the law removed).
 *
 * Build: cc -O2 -std=c99 -Wall -Wextra -Wno-unused-function \
 *          -Isrc -o /tmp/lightning tools/tests/lightning_family_test.c \
 *          src/sh1_gte.c -lm
 * Run:   /tmp/lightning    (exit 0 = PASS)
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>

/* the raster TU's own seams (the w128_d3_clipharness.c pattern):
 * clampi lives in sh1_platform.c; RawTexInfo in sh1_scene.c; the
 * cutscene-UI + vcam hooks resolve later in the unity TU. */
static int clampi(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }
typedef struct {
    uint8_t  *sheet;
    int       sheetW, sheetH;
    int       bpp;
    uint16_t *clut;
    int       clutN;
    int       stp;
    uint8_t   andX, orX;
    uint8_t   andY, orY;
} RawTexInfo;
void sh1_mapmsg_draw_fb(int w, int h, unsigned char *rgb);
void sh1_vcam_change_projection_value(int v);

#include "../../src/sh1_raster.c"

void sh1_mapmsg_draw_fb(int w, int h, unsigned char *rgb) {
    (void)w; (void)h; (void)rgb;
}
void sh1_vcam_change_projection_value(int v) { (void)v; }

#include "../../src/sh1_lens_flare.c"   /* fx_blit_gouraud_tri (the QUAD path) */
/* W231 harness repair: sh1_lightning_tick_sim's inst/bone feeds
 * (sh1_chara_inst_list / sh1_anm_player_bone_world, landed with the
 * LAST5 epilogue render-freeze laws, 3865e10) outgrew this test's
 * stub set — the two inert stubs restore the link (0 = no instances /
 * no bone: the tick runs with godPos/dahliaPos NULL and heroBones
 * zeroed, the pre-feed law the sim's own NULL guards already model). */
int sh1_chara_inst_list(int maxOut, int32_t posQ12[][3], int *charaIds) {
    (void)maxOut; (void)posQ12; (void)charaIds; return 0;
}
int sh1_anm_player_bone_world(int boneIdx, int32_t outR[9], int32_t outT[3]) {
    (void)boneIdx; (void)outR; (void)outT; return 0;
}
int sh1_anm_player_pos(int32_t outPosQ12[3], int32_t outRotQ312[3]) {
    (void)outPosQ12; (void)outRotQ312; return 0;   /* W237: the emitter
                                   arm's player-anchor fallback -> the
                                   module's D_800ED244 anchor */
}
/* W233 tier repair: #1258's W219 frame-law re-pin gave sh1_lightning.c
 * the real per-vertex projection (ln_project -> sh1_gte_rtps,
 * sh1_lightning.c:821 — the committed W80-b TU) but this test's include
 * set never grew sh1_gte.c, so the gate has been UNLINKABLE since that
 * merge. The real TU restores the link (a stub would zero every
 * projection and break the staged expectations the re-pin tuned). */
#include "../../src/sh1_gte.c"
#include "../../src/sh1_lightning.c"

static int g_fail = 0;
#define CHECK(cond, msg) do { \
    if (!(cond)) { printf("FAIL: %s\n", msg); g_fail = 1; } \
    else { printf("ok: %s\n", msg); } \
} while (0)

static Sh1LightningCtx g_ctx;
static unsigned char g_rgb[320 * 224 * 3];
static int g_heroBones[18][3];

static void ctx_init(void) {
    memset(g_rgb, 0, sizeof(g_rgb));
    memset(&g_ctx, 0, sizeof(g_ctx));
    g_ctx.rgb = g_rgb;
    g_ctx.w = 320;
    g_ctx.h = 224;
    for (int i = 0; i < 3; i++) g_ctx.rt[i][i] = 4096;
    /* W219 (the frame law, 3865e10): the ENGINE-frame camera, raw — the
     * old (x, -y, -z) mirrored form was tuned to the mirrored point feed
     * the law removed; the -z look (rt[2][2] = -4096) keeps the anchor
     * 4.2 m IN FRONT (TR[2] = +4.2), the w198_ln_dolly_order staging. */
    g_ctx.rt[0][0] = 4096;
    g_ctx.rt[1][1] = 4096;
    g_ctx.rt[2][2] = -4096;   /* the -z look */
    g_ctx.camQ8[0] = (int)(139.7f * 256.0f);
    g_ctx.camQ8[1] = (int)(1.5f * 256.0f);
    g_ctx.camQ8[2] = (int)(-95.0f * 256.0f);
    g_ctx.viewH = 224;
    g_ctx.dither = 0;
    g_ctx.ps1 = 0;        /* the modern (non-quantized) paint path */
    g_ctx.godPos = NULL;
    g_ctx.dahliaPos = NULL;
    g_ctx.godBonePos = NULL;
    g_ctx.heroBones = NULL;
}

static void tickn(int n) {
    for (int i = 0; i < n; i++) sh1_lightning_tick(1.0f / 30.0f, &g_ctx);
}

/* T1's range gate — the engine's own Q12 windows (the table's scalars). */
static int table_sane(void) {
    static const uint32_t anchorVA[7] = {
        0x800BA3C8, 0x800ED238, 0x800ED244, 0x800ED250,
        0x800ED25C, 0x800ED268, 0x800F4B30,
    };
    for (int r = 0; r < 18; r++) {
        const LnRow *row = &g_lnTable[r];
        if (row->flag != 0 && row->flag != 1) return 0;
        for (int s = 0; s < 2; s++) {
            const LnSeg *g = &row->seg[s];
            if (g->anchor0 < 0 || g->anchor0 > 6 || g->anchor8 < 0 || g->anchor8 > 6)
                return 0;
            if (g->field_4 < -8192 || g->field_4 > 8192) return 0;
            if (g->field_C < -8192 || g->field_C > 8192) return 0;
            if (g->pos_10 < 0 || g->pos_10 > 12288) return 0;
            if (g->field_12 < 0 || g->field_12 > 8192) return 0;
            if (g->field_14 < 0 || g->field_14 > 255) return 0;
            if (g->field_16 < 0 || g->field_16 > 12288) return 0;
            if (g->total_max_spd_18 < 0 || g->total_max_spd_18 > 28672) return 0;
            if (g->field_1A < 0 || g->field_1A > 28672) return 0;
            if (g->field_1C < 0 || g->field_1C > 28672) return 0;
            if (g->field_1E < 0 || g->field_1E > 1) return 0;
        }
        (void)anchorVA;
    }
    return 1;
}

int main(void) {
    /* ---- T1: print the extracted D_800ED274 (18 rows) + sanity ---- */
    printf("D_800ED274[18] (from MAP7_S03.BIN 0x23CFC; anchors as VAs):\n");
    for (int r = 0; r < 18; r++) {
        const LnRow *row = &g_lnTable[r];
        printf("  [%2d] flag=%d\n", r, row->flag);
        for (int s = 0; s < 2; s++) {
            const LnSeg *g = &row->seg[s];
            printf("       seg%d{va0=0x%08X f4=%d va8=0x%08X fC=%d pos10=%d "
                   "f12=%d f14=%d f16=%d spd18=%d f1A=%d f1C=%d f1E=%d}\n",
                   s, (unsigned)g_lnAnchorVA[g->anchor0], g->field_4,
                   (unsigned)g_lnAnchorVA[g->anchor8], g->field_C,
                   g->pos_10, g->field_12, g->field_14, g->field_16,
                   g->total_max_spd_18, g->field_1A, g->field_1C, g->field_1E);
        }
    }
    CHECK(table_sane(), "T1: 18 rows, every scalar inside the engine's Q12 windows");

    /* ---- T2: the birth flash (state 1 -> row [1] beams) ---- */
    ctx_init();
    sh1_lightning_reset();
    sh1_lightning_state_set(1);
    tickn(8);
    printf("T2 state1: beamQuads=%d strikes=%d quads=%d\n",
           sh1_lightning_stats(SH1_LN_STAT_BEAM_QUADS),
           sh1_lightning_stats(SH1_LN_STAT_STRIKES),
           sh1_lightning_stats(SH1_LN_STAT_QUADS));
    CHECK(sh1_lightning_stats(SH1_LN_STAT_BEAM_QUADS) > 0,
          "T2: state 1 paints the birth-flash beam mesh in the window");

    /* ---- T3: the god barrage (state 5) ---- */
    ctx_init();
    sh1_lightning_reset();
    sh1_lightning_state_set(5);
    tickn(60);
    printf("T3 state5: strikes=%d boltQuads=%d active=%d\n",
           sh1_lightning_stats(SH1_LN_STAT_STRIKES),
           sh1_lightning_stats(SH1_LN_STAT_BOLT_QUADS),
           sh1_lightning_stats(SH1_LN_STAT_BOLTS_ACTIVE));
    CHECK(sh1_lightning_stats(SH1_LN_STAT_STRIKES) >= 20,
          "T3: the god barrage spawns strikes (3 bolts/frame, 2 s)");
    CHECK(sh1_lightning_stats(SH1_LN_STAT_BOLT_QUADS) > 0,
          "T3: the bolt ribbons paint");

    /* ---- T4: the conversation strikes + the ramp (state 4) ---- */
    ctx_init();
    sh1_lightning_reset();
    sh1_lightning_state_set(4);
    tickn(330);                                   /* 11 s: gate 245 (6%) */
    int pre = sh1_lightning_stats(SH1_LN_STAT_STRIKES);
    tickn(360);                                   /* 11->17 s: the ramp */
    int post = sh1_lightning_stats(SH1_LN_STAT_STRIKES);
    printf("T4 state4: pre-ramp strikes=%d post-ramp=%d\n", pre, post);
    CHECK(pre >= 5, "T4: the conversation strikes fire before the ramp");
    CHECK(post > pre, "T4: the 11..17 s ramp raises the strike rate");

    /* ---- T5: the static-on-Harry sprites ---- */
    ctx_init();
    for (int i = 0; i < 18; i++) {                /* the bones near the god */
        g_heroBones[i][0] = 572211 + i * 4096;
        g_heroBones[i][1] = i * 2048;
        g_heroBones[i][2] = -406323 + i * 2048;
    }
    g_ctx.heroBones = g_heroBones;
    sh1_lightning_reset();
    sh1_lightning_static_on(1);
    tickn(2);
    printf("T5 static: sprites=%d\n",
           sh1_lightning_stats(SH1_LN_STAT_STATIC_SPRITES));
    CHECK(sh1_lightning_stats(SH1_LN_STAT_STATIC_SPRITES) > 0,
          "T5: the 17 bone sprites draw (DB288 arm + DB154 walk)");

    /* ---- T6: the epilogue dolly family ---- */
    /* the epilogue camera is CLOSE (the D_800CC5C8 row spawns its fallers
     * 2..10 m around (139.7, -8, -104.6); the rotating sprites are the
     * engine's (w*scale) Q8 corners — 12..25 cm — visible at ~2-4 m, so
     * the test camera sits 3.6 m from the ring centre, inside the field */
    ctx_init();
    /* W219 (the frame law): the ENGINE-frame camera (the old +101 form
     * was tuned to the mirrored feed; -101 sits 3.6 m in front of the
     * real ring, the w198_ln_dolly_order staging). */
    g_ctx.camQ8[0] = (int)(139.7f * 256.0f);
    g_ctx.camQ8[1] = (int)(6.0f * 256.0f);
    g_ctx.camQ8[2] = (int)(-101.0f * 256.0f);
    sh1_lightning_reset();
    /* the RNG stream's seed-0 start (rng.c's boot law — the same staging
     * the w198_ln_dolly_order gate writes; without it T5's 191 sprite
     * draws leave the stream mid-flight and the row's RNG-gated spawns
     * starve inside 30 ticks) */
    g_lnRngSeed = 0;
    sh1_lightning_epilogue(1, 6);                 /* the D_800ED8B0[6] row */
    /* the W219-family fallers paint from ~tick 147 (the ring's 2..10 m
     * fall field + the D917C walk's own timer law — the w198 gate's
     * 600-tick window is the reference); the old 30-tick window was
     * tuned to the old mirrored-feed law and starves the paint */
    tickn(600);
    printf("T6 epilogue: sprites=%d quads=%d\n",
           sh1_lightning_stats(SH1_LN_STAT_STATIC_SPRITES),
           sh1_lightning_stats(SH1_LN_STAT_QUADS));
    CHECK(sh1_lightning_stats(SH1_LN_STAT_STATIC_SPRITES) > 0,
          "T6: the D_800CC5C8 dolly row spawns + the world sprites paint");

    /* ---- T7: reset clears ---- */
    sh1_lightning_reset();
    int clear = sh1_lightning_stats(SH1_LN_STAT_QUADS) |
                sh1_lightning_stats(SH1_LN_STAT_BEAM_QUADS) |
                sh1_lightning_stats(SH1_LN_STAT_BOLT_QUADS) |
                sh1_lightning_stats(SH1_LN_STAT_STATIC_SPRITES) |
                sh1_lightning_stats(SH1_LN_STAT_STRIKES) |
                sh1_lightning_stats(SH1_LN_STAT_FLASHES) |
                sh1_lightning_stats(SH1_LN_STAT_BOLTS_ACTIVE);
    printf("T7 reset: state=%d clear=%d\n",
           sh1_lightning_stats(SH1_LN_STAT_STATE), clear);
    CHECK(clear == 0 && sh1_lightning_stats(SH1_LN_STAT_STATE) == 0,
          "T7: reset clears every stat, state 0 (func_800E16FC)");

    /* ---- T8: the beam-mesh u8 brightness cap ---- */
    /* func_800E2968's arg11 is u8 (map7_s03_3.c:5073): the cap is
     * field_14 & 0xFF, not the raw s16. With arg10=4915 and env=5324
     * the colorComp is 388; the engine caps it to 1638 & 0xFF = 102,
     * the old port stored 388 into a u8 = 132. */
    {
        int16_t grid[6][16][2];
        uint8_t gridCol[6][16][3];
        static const uint8_t colors[3] = { 250, 200, 150 };
        int32_t sp0[2] = { 0, 0 }, sp1[2] = { 100, 0 };
        ln_build_mesh(grid, gridCol, sp0, sp1, 0, 100, 0, LN_Q12(1.0f),
                      colors, 4915, 1638);
        printf("T8 u8cap: gridCol[0][0]=%d,%d,%d\n",
               gridCol[0][0][0], gridCol[0][0][1], gridCol[0][0][2]);
        CHECK(gridCol[0][0][0] == 102 && gridCol[0][0][1] == 102 &&
              gridCol[0][0][2] == 102,
              "T8: the beam-mesh brightness cap is the u8 field_14 & 0xFF");
    }

    printf(g_fail ? "LIGHTNING TEST: FAIL\n" : "LIGHTNING TEST: PASS\n");
    return g_fail ? 1 : 0;
}
