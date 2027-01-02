/* w233_storm_test.c — W233 (W227's blueprint): THE E62CC GOD-BIRTH STORM
 * unit gate (the lightning_family_test.c pattern: #includes the port's
 * raster/blitter TUs directly so the real paint kernels run; links
 * src/sh1_gte.c for the RTPS seam).
 *
 * PROVES (every law cites the decomp):
 *  [T1] the storm tables: the 8 rows' field layout + the ptr table's map
 *       ([12..33] row 7, [34] row 4, [35..37] row 3, [39] row 1,
 *       [41] row 0, the rest NULL) — D_800CC320[8]/D_800ED7E0[43]
 *       (lightning_table_check.py byte-verifies both vs the BIN).
 *  [T2] the seeder's RNG law (func_800D71B0 :842-910): SIX Rng_Rand16
 *       draws per speck (the stream advances exactly 6 per spawn — the
 *       two dead draws included), the spawn fields (bright 0xFFF, delay 0,
 *       life Q12(1.0)), the 30-speck cap, and the fixed-seed determinism
 *       (the same seed -> the identical pos/vel arrays).
 *  [T3] the D_800ED7E0 row walk (:6984-7005): step 12 -> row 7's per-tick
 *       spray fills the 80-slot pool; step 34 -> the row 4 type-99 reset
 *       (Rng_SetSeed(0) + the pool clear, :2535) CHAINED into the row 5/6
 *       first-frame bursts (flags bit0); step 41 -> row 0's reset empties
 *       the pool and the first-frame gate (flags bit1 vs D_800EDA0C)
 *       keeps it empty on the hold ticks.
 *  [T4] the weather machine (:6937-6964): timer <= Q12(700) holds case 0;
 *       timer > Q12(700) -> case 1; case 1 at step >= 34 -> the thunder
 *       vol 32 (func_800D71A4) + case 2.
 *  [T5] the noise grid (D7D74 -> D71B0 -> D75D0/D74F4 -> D7AD0 -> D77E4):
 *       a seeded storm stamps CA cells and the grid draw paints quads;
 *       the empty grid paints nothing (the LUT[0] skip sentinel — the
 *       LAST5-epilogue law).
 *  [T6] the bolt gate (:6967-6982): steps 30-32 -> D_800F4830 = 1;
 *       33-39 -> 2 with the DIRECT D8858(1) double-paint (the spin
 *       advances +8/tick — two D82AC calls); < 30 -> 0. The gate law
 *       itself: func_800D822C's scale = (H*200)/(otz+1) <= 100.
 *  [T7] reset clears every storm field (the fresh-process image).
 *
 * THE VIEW: the family test's ENGINE-frame camera at (139.7, 1.5, -95.0) m
 * looking -z (the W219 frame law — ln_project feeds engine-frame points
 * raw).
 *
 * Build: cc -O2 -std=c99 -Wall -Wextra -Wno-unused-function \
 *          -Isrc -o /tmp/w233storm tools/tests/w233_storm_test.c \
 *          src/sh1_gte.c -lm
 * Run:   /tmp/w233storm    (exit 0 = PASS)
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>

/* the raster TU's own seams (the w128_d3_clipharness.c pattern) */
static int clampi(int v, int lo, int hi) { return v < lo ? lo : v > hi ? hi : v; }
typedef struct {
    uint8_t  *sheet;
    int       sheetW, sheetH;
    int       bpp;
    uint16_t *clut;
    int       clutN;
    int       stp;
    uint8_t  andX, orX;
    uint8_t  andY, orY;
} RawTexInfo;
void sh1_mapmsg_draw_fb(int w, int h, unsigned char *rgb);
void sh1_vcam_change_projection_value(int v);

#include "../../src/sh1_raster.c"

void sh1_mapmsg_draw_fb(int w, int h, unsigned char *rgb) {
    (void)w; (void)h; (void)rgb;
}
void sh1_vcam_change_projection_value(int v) { (void)v; }

#include "../../src/sh1_lens_flare.c"   /* fx_blit_gouraud_tri (the QUAD path) */
/* the inert inst/bone stubs (the lightning_family_test.c W231 repair) */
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
#include "../../src/sh1_lightning.c"

static int g_fail = 0;
#define CHECK(cond, msg) do { \
    if (!(cond)) { printf("FAIL: %s\n", msg); g_fail = 1; } \
    else { printf("ok: %s\n", msg); } \
} while (0)

static Sh1LightningCtx g_ctx;
static unsigned char g_rgb[320 * 224 * 3];

static void ctx_init(void) {
    memset(g_rgb, 0, sizeof(g_rgb));
    memset(&g_ctx, 0, sizeof(g_ctx));
    g_ctx.rgb = g_rgb;
    g_ctx.w = 320;
    g_ctx.h = 224;
    g_ctx.rt[0][0] = 4096;
    g_ctx.rt[1][1] = 4096;
    g_ctx.rt[2][2] = -4096;   /* the -z look (the W219 frame law) */
    g_ctx.camQ8[0] = (int)(139.7f * 256.0f);
    g_ctx.camQ8[1] = (int)(1.5f * 256.0f);
    g_ctx.camQ8[2] = (int)(-95.0f * 256.0f);
    g_ctx.viewH = 224;
    g_ctx.dither = 0;
    g_ctx.ps1 = 0;
    g_ctx.godPos = NULL;
    g_ctx.dahliaPos = NULL;
    g_ctx.godBonePos = NULL;
    g_ctx.heroBones = NULL;
}

static void tickn(int n) {
    for (int i = 0; i < n; i++) sh1_lightning_tick(1.0f / 30.0f, &g_ctx);
}

static int world_live(void) {
    int n = 0;
    for (int i = 0; i < 80; i++)
        n += (g_lnWorld[i].active != 0) || (g_lnWorld[i].pending != 0);
    return n;
}

static int specks_alive(void) {
    int n = 0;
    for (int i = 0; i < 200; i++) n += (g_lnNoise.speck[i].alive != 0);
    return n;
}

static int ca_cells_set(void) {
    int n = 0;
    for (int i = 0; i < 41 * 25; i++) n += (g_lnNoise.cells[i] != 0);
    return n;
}

/* the engine's RNG (rng.c verbatim) — replicated to predict the stream */
static uint32_t rng_step(uint32_t s) {
    return s * 1664525u + 1013904223u;
}

int main(void) {
    /* ---- T1: the storm tables ---- */
    {
        int ok = 1;
        /* the ptr map — D_800ED7E0[43] verbatim */
        for (int i = 0; i < 43; i++) {
            const LnDollyRow *want = NULL;
            if (i >= 12 && i <= 33) want = &g_lnStormRow[7];
            else if (i == 34) want = &g_lnStormRow[4];
            else if (i >= 35 && i <= 37) want = &g_lnStormRow[3];
            else if (i == 39) want = &g_lnStormRow[1];
            else if (i == 41) want = &g_lnStormRow[0];
            if (g_lnStormPtr[i] != want) { ok = 0; break; }
        }
        CHECK(ok, "T1: D_800ED7E0[43] maps [12..33]r7 [34]r4 [35..37]r3 "
              "[39]r1 [41]r0, NULL elsewhere");
        /* the rows' own laws — D_800CC320[8] */
        CHECK(g_lnStormRow[0].field_28 == 99 && g_lnStormRow[0].flags_38 == 2 &&
              g_lnStormRow[1].field_28 == 99 && g_lnStormRow[1].flags_38 == 3 &&
              g_lnStormRow[4].field_28 == 99 && g_lnStormRow[4].flags_38 == 3,
              "T1: rows 0/1/4 are the type-99 resets (flags 2/3/3)");
        CHECK(g_lnStormRow[2].field_28 == 1 && g_lnStormRow[6].field_28 == 1 &&
              g_lnStormRow[3].field_28 == 0 && g_lnStormRow[5].field_28 == 0 &&
              g_lnStormRow[7].field_28 == 0,
              "T1: rows 2/6 are the type-1 flickers; 3/5/7 the type-0 fallers");
        CHECK(g_lnStormRow[7].pos[0] == 572211 &&
              g_lnStormRow[7].pos[1] == -40960 &&
              g_lnStormRow[7].pos[2] == -407961,
              "T1: row 7 spawns at (139.7, -10, -99.6) m (BIN verbatim)");
    }

    /* ---- T2: the seeder's RNG law (func_800D71B0) ---- */
    {
        sh1_lightning_reset();
        sh1_lightning_rng_seed(12345);
        int32_t pos[3] = { 100, 200, 300 };
        ln_specks_add(pos, 1);
        /* exactly SIX draws for one speck: replicate the LCG 6 times */
        uint32_t want = 12345;
        for (int i = 0; i < 6; i++) want = rng_step(want);
        CHECK(g_lnRngSeed == want,
              "T2: one speck consumes exactly 6 Rng_Rand16 draws "
              "(incl. the two dead draws, :904/:906)");
        CHECK(g_lnNoise.speck[0].alive == 1 &&
              g_lnNoise.speck[0].bright == 0xFFF &&
              g_lnNoise.speck[0].delay == 0 &&
              g_lnNoise.speck[0].life == LN_Q12(1.0f),
              "T2: the spawn fields (bright 0xFFF, delay 0, life Q12(1.0))");
        /* the sphere law: |pos - seed| ~= the radius (4096 = Q12(1 m);
         * the Q12 sin/cos rounding leaves a few LSB of slop) */
        {
            LnSpeck *p = &g_lnNoise.speck[0];
            int32_t dx = p->pos[0] - 100, dy = p->pos[1] - 200,
                    dz = p->pos[2] - 300;
            double d = sqrt((double)dx * dx + (double)dy * dy +
                            (double)dz * dz);
            printf("T2 sphere: |pos-seed| = %.1f (the Q12(1 m) radius)\n", d);
            CHECK(d > 4000.0 && d < 4200.0,
                  "T2: the spawn point sits on the Q12(1 m) sphere "
                  "(D_800EB810 = 4096)");
        }
        /* the 30-speck cap on a clean pool */
        sh1_lightning_storm_grid_clear();
        sh1_lightning_rng_seed(1);
        ln_specks_add(pos, 0x1E);
        CHECK(specks_alive() == 30, "T2: the seeder's 0x1E cap (30 specks)");
        /* the fixed-seed determinism: the same seed -> the identical state */
        {
            LnSpeck a[30], b[30];
            memcpy(a, g_lnNoise.speck, sizeof(a));
            sh1_lightning_storm_grid_clear();
            sh1_lightning_rng_seed(1);
            ln_specks_add(pos, 0x1E);
            memcpy(b, g_lnNoise.speck, sizeof(b));
            CHECK(memcmp(a, b, sizeof(a)) == 0,
                  "T2: the fixed-seed RNG stream is deterministic");
        }
    }

    /* ---- T3: the D_800ED7E0 row walk ---- */
    {
        ctx_init();
        sh1_lightning_reset();
        sh1_lightning_epilogue_arm(1);        /* the case-11 arm (act 4) */
        sh1_lightning_storm_grid_init(NULL);  /* the case-9 pair (act 5) */
        g_lnRngSeed = 0;
        sh1_lightning_storm(1, 12, 0);        /* the arm tick's feed */
        /* row 7's rate law: area(2..10 m ring, 2*pi*96 m^2) * density 40 *
         * dt(1/30) = Q12(0.195)/tick — the ~20% fractional spawn gate
         * (func_800DA774's own law); the fixed seed-0 stream needs the
         * wider window to land its first spawn */
        for (int i = 0; i < 40; i++) tickn(1);
        printf("T3 step12: worldLive=%d\n", world_live());
        CHECK(world_live() > 0,
              "T3: step 12 walks row 7 — the per-tick faller spray spawns");

        /* step 34: row 4 (type-99 reset, CHAIN) -> row 5 -> row 6 */
        sh1_lightning_storm(1, 34, 0);
        tickn(1);
        int after34 = world_live();
        printf("T3 step34: worldLive=%d boltMode=%d\n", after34, g_lnBoltMode);
        CHECK(after34 > 0,
              "T3: step 34 resets then bursts rows 5/6 (the flags bit0 chain)");

        /* step 41: row 0's type-99 reset — the pool empties and STAYS
         * empty (the flags bit1 first-frame gate vs D_800EDA0C) */
        sh1_lightning_storm(1, 41, 0);
        tickn(1);
        int after41a = world_live();
        tickn(2);
        int after41b = world_live();
        printf("T3 step41: worldLive=%d then %d\n", after41a, after41b);
        CHECK(after41a == 0,
              "T3: step 41's row 0 type-99 reset clears the 80-slot pool");
        CHECK(after41b == 0,
              "T3: the first-frame gate holds the reset (no re-fire on the "
              "hold ticks)");
    }

    /* ---- T4: the weather machine ---- */
    {
        ctx_init();
        sh1_lightning_reset();
        sh1_lightning_epilogue_arm(1);
        sh1_lightning_storm(1, 12, LN_Q12(700.0f));
        tickn(2);
        CHECK(g_lnStormWeather == 0,
              "T4: timer == Q12(700) holds weather case 0 (the > gate)");
        sh1_lightning_storm(1, 26, LN_Q12(700.0f) + 1);
        tickn(1);
        CHECK(g_lnStormWeather == 1,
              "T4: timer > Q12(700) -> weather case 1 (:6940-6943)");
        sh1_lightning_storm(1, 34, LN_Q12(701.0f));
        tickn(1);
        CHECK(g_lnStormWeather == 2 && g_lnThunderVol == 32,
              "T4: case 1 at step >= 34 -> the thunder vol 32 + case 2 "
              "(:6952-6956)");
        /* the seeder fires through the weather gate: cells appear over a
         * seeded window (1/8 then 1/32 per tick) */
        sh1_lightning_storm_grid_init(NULL);
        for (int i = 0; i < 60; i++) {
            sh1_lightning_storm(1, 34, LN_Q12(701.0f));
            tickn(1);
        }
        printf("T4 seeded window: specks=%d cells=%d\n",
               specks_alive(), ca_cells_set());
        CHECK(specks_alive() > 0,
              "T4: the weather machine's rand gates seed the speck pool");
    }

    /* ---- T5: the noise grid paints ---- */
    {
        ctx_init();
        sh1_lightning_reset();
        sh1_lightning_epilogue_arm(1);
        sh1_lightning_storm_grid_init(NULL);
        sh1_lightning_storm(1, 34, LN_Q12(701.0f));
        for (int i = 0; i < 60; i++) {
            sh1_lightning_storm(1, 34, LN_Q12(701.0f));
            tickn(1);
        }
        int quads = sh1_lightning_stats(SH1_LN_STAT_QUADS);
        printf("T5 storm window: cells=%d quads=%d\n",
               ca_cells_set(), quads);
        CHECK(ca_cells_set() > 0,
              "T5: the seeded specks stamp CA cells (D75D0 -> D74F4)");
        CHECK(quads > 0,
              "T5: the CA grid draw paints quads (D77E4's LUT-quad walk)");
        /* the empty grid paints nothing (the LUT[0] sentinel skip — the
         * LAST5-epilogue law: D7D08 runs but nothing seeds it) */
        ctx_init();
        sh1_lightning_reset();
        sh1_lightning_epilogue(1, 6);         /* the E7380 case-5 arm */
        sh1_lightning_storm(0, 0, 0);         /* no storm feed */
        tickn(10);
        CHECK(sh1_lightning_stats(SH1_LN_STAT_QUADS) == 0 &&
              ca_cells_set() == 0,
              "T5: the E7380 arm's empty grid paints NOTHING (the skip "
              "sentinel — the engine's own LAST5 law)");
    }

    /* ---- T6: the bolt gate ---- */
    {
        /* the gate law itself: the SCALE form (func_800D822C's return vs
         * 100 — the W227 correction). A close anchor (the god anchor
         * 4.2 m out) gives scale = 224*200/(otz+1) > 100 -> NO paint;
         * a BEHIND-camera anchor clamps SZ3 to 0 (the GTE's own PushSZ
         * law) -> scale = H*200 -> NO paint either. The storm anchors at
         * world (10, ~0, -4.4) sit behind/off-frame for the ritual-room
         * cameras — the engine paints nothing there, verbatim. */
        ctx_init();
        sh1_lightning_reset();
        sh1_lightning_epilogue_arm(1);
        sh1_lightning_storm_grid_init(NULL);
        sh1_lightning_storm(1, 29, 0);
        tickn(1);
        CHECK(g_lnBoltMode == 0, "T6: step 29 -> D_800F4830 = 0");
        sh1_lightning_storm(1, 30, 0);
        tickn(1);
        CHECK(g_lnBoltMode == 1, "T6: step 30 -> D_800F4830 = 1 (anchor 0)");
        CHECK(g_lnBoltSpin == 0,
              "T6: the BEHIND-camera anchor paints NOTHING (the SZ3 clamp "
              "-> the scale gate rejects — the engine's own law at the "
              "(10, 0, -4.4) anchor data)");
        sh1_lightning_storm(1, 33, 0);
        g_lnBoltSpin = 0;
        tickn(1);
        CHECK(g_lnBoltMode == 2,
              "T6: step 33 -> D_800F4830 = 2 (anchor 1)");
        CHECK(g_lnBoltSpin == 0,
              "T6: the behind-camera double paint still paints nothing");
        sh1_lightning_storm(1, 40, 0);
        tickn(1);
        CHECK(g_lnBoltMode == 0, "T6: step 40 -> D_800F4830 = 0");
        {
            int32_t sx, sy, sz;
            ln_project(g_lnAnchors[LN_A_ED244], &sx, &sy, &sz);
            int32_t scale = 224 * 200 / ((sz >> 2) + 1);
            printf("T6 gate: the god anchor otz=%d scale=%d (> 100: no "
                   "paint — the D822C gate law)\n", sz >> 2, scale);
            CHECK(scale > 100,
                  "T6: the gate is the SCALE form — the 4.2 m god anchor "
                  "fails it, exactly D87D4's law");
        }
        /* THE PAINT PATH: a camera facing anchor 0 (the (10, 0, -4.4) m
         * data) from 8.4 m out — inside the scale <= 100 window — paints
         * the fan + the rays; the steps 30-32 single paint advances the
         * spin +4/tick, the steps 33-39 DOUBLE paint +8/tick. */
        ctx_init();
        g_ctx.camQ8[0] = (int)(10.0f * 256.0f);
        g_ctx.camQ8[1] = (int)(1.5f * 256.0f);
        g_ctx.camQ8[2] = (int)(4.0f * 256.0f);
        sh1_lightning_reset();
        sh1_lightning_epilogue_arm(1);
        sh1_lightning_storm_grid_init(NULL);
        g_lnBoltSpin = 0;
        sh1_lightning_storm(1, 30, 0);
        tickn(1);
        printf("T6 paint: spin=%d (the mode-1 single paint)\n",
               g_lnBoltSpin);
        CHECK(g_lnBoltSpin == 4,
              "T6: the facing camera's mode-1 tick paints ONE burst "
              "(spin +4, the E9874 D_800F4830 gate)");
        sh1_lightning_storm(1, 33, 0);
        g_lnBoltSpin = 0;
        tickn(1);
        printf("T6 paint: spin=%d (the mode-2 double paint)\n",
               g_lnBoltSpin);
        CHECK(g_lnBoltSpin == 8,
              "T6: the steps-33-39 DOUBLE paint (the DIRECT :6976 call + "
              "E9874's gate) advances the spin +8/tick");
        CHECK(sh1_lightning_stats(SH1_LN_STAT_QUADS) > 0,
              "T6: the burst + ray star paint quads (D82AC + D8454)");
    }

    /* ---- T7: reset clears ---- */
    {
        sh1_lightning_reset();
        CHECK(g_lnStormOn == 0 && g_lnStormWeather == 0 &&
              g_lnBoltMode == 0 && g_lnBoltSpin == 0 &&
              g_lnStormPrev == 0 && g_lnThunderVol == 0 &&
              specks_alive() == 0 && ca_cells_set() == 0,
              "T7: reset clears every storm field (the fresh-process "
              ".bss/.data image)");
    }

    printf(g_fail ? "W233 STORM TEST: FAIL\n" : "W233 STORM TEST: PASS\n");
    return g_fail ? 1 : 0;
}
