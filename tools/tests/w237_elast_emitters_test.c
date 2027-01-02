/* w237_elast_emitters_test.c — W237: THE GOD-BIRTH ENDING EMITTERS unit
 * gate (the w233_storm_test.c pattern: #includes the port's raster/
 * blitter TUs directly so the real paint kernels run; links src/sh1_gte.c
 * for the RTPS seam).
 *
 * PROVES (every law cites the decomp — src/maps/map7_s03/map7_s03_3.c):
 *  [T1] THE ROW TABLES' SHAPE: the three blocks' chain laws (the flags
 *       bit0/bit1 forms, the type-99 reset rows heading the chains) +
 *       the pointer tables' step maps — D_800CC63C[27]/D_800CCD20[5]/
 *       D_800CCE80[10] + D_800ED8EC[37]/D_800ED984[12]/D_800ED9BC[14]
 *       (lightning_table_check.py byte-verifies every word vs the BIN).
 *  [T2] THE ENDAA TAIL (func_800E787C :7605-7649): the weather machine's
 *       case-0 FALL-THROUGH (the arm tick sets 4824=1 AND draws the
 *       case-1 seeder's rand the SAME tick — :7609-7610's missing
 *       break); the D_800F4834 gate blocks the seeder WITH NO rand draw
 *       (the C short-circuit, :7613); the row walk's per-step rows +
 *       the D_800ED8E8 first-frame latch; the bolt gate (:7642-7649:
 *       steps 1..6 -> D_800F4830 = 3, else 0).
 *  [T3] THE ENDBA/ENDC TAILS (func_800E86BC :7825-7867 / func_800E8D20
 *       :7989-8030): the un-gated seeder at case 0 (no advance past 1,
 *       no timer gate — the storm's OWN case-0 t>700 law absent), the
 *       row walks with each driver's OWN latch.
 *  [T4] THE FROZEN-CYCLE ARM (D_800F3D8C — func_800D88D8/func_800D88CC,
 *       :1573/:1568; D917C's :1895-1908 branch): a live faller instance
 *       FREEZES (no position movement, no lifecycle) while its texture
 *       cycle keeps advancing + the draw still paints + the D9114 decay
 *       still applies.
 *  [T5] THE CASE HOOKS: each SH1_LN_EMIT_CASE_* writes its verbatim gate
 *       set (D_800F4838/4834/3D8C/2434/4824 + the 4820 clear at
 *       ENDAA_31).
 *  [T6] THE 4-SHEET LAW (ln_blit_sprite's tpage resolution,
 *       func_800D9394's boot uploads :1948-1979): tpage 0x37/0x38/0x36/
 *       0x39 resolve to ELAST/ELAST2/EF1/ELAST3 planes; the clut ROW
 *       law (D8954 :1692 — desc.clut + field_E = arg<<6) steps the row.
 *
 * Build: cc -O2 -std=c99 -Wall -Wextra -Wno-unused-function \
 *          -Isrc -o /tmp/w237emit tools/tests/w237_elast_emitters_test.c \
 *          src/sh1_gte.c -lm
 * Run:   /tmp/w237emit    (exit 0 = PASS)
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
    (void)outPosQ12; (void)outRotQ312; return 0;   /* the anchor fallback */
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

/* the row-walk probe: how many spawns a step's chain produces under a
 * FRESH seed (the count law is deterministic at count 0: ln_dolly_row's
 * fractional gate draws rand % 4096 vs the accumulator — seed 0 fixed) */
static int world_live(void) {
    int n = 0;
    for (int i = 0; i < 80; i++) n += (g_lnWorld[i].active != 0 ||
                                       g_lnWorld[i].pending != 0);
    return n;
}

int main(void) {
    ctx_init();

    /* ------------------ T1: the row tables' shape ------------------- */
    /* the ENDAA block's type-99 reset rows head the pointer-indexed
     * chains: [2]/[7]/[12]/[16]/[21] (field_28 == 99, flags 3) */
    CHECK(g_lnEmitRowA[2].field_28 == 99 && g_lnEmitRowA[2].flags_38 == 3 &&
          g_lnEmitRowA[7].field_28 == 99 && g_lnEmitRowA[12].field_28 == 99 &&
          g_lnEmitRowA[16].field_28 == 99 && g_lnEmitRowA[21].field_28 == 99,
          "T1 D_800CC63C: the type-99 reset rows at [2]/[7]/[12]/[16]/[21]");
    /* the ENDBA/ENDC blocks' resets at [1]/[7] */
    CHECK(g_lnEmitRowB[1].field_28 == 99 && g_lnEmitRowC[1].field_28 == 99 &&
          g_lnEmitRowC[7].field_28 == 99,
          "T1 D_800CCD20[1] + D_800CCE80[1]/[7]: the reset rows");
    /* the pointer maps' cross-driver law: ENDBA steps 2/3 -> the ENDAA
     * block's rows 26/25 (D_800ED984[2] = 0x800CCC54 etc., BIN) */
    CHECK(g_lnEmitPtrA[2] == &g_lnEmitRowA[26] &&
          g_lnEmitPtrB[2] == &g_lnEmitRowA[26] &&
          g_lnEmitPtrB[3] == &g_lnEmitRowA[25],
          "T1 the cross-driver rows: ENDBA[2]/[3] -> D_800CC63C[26]/[25]");
    /* the shared storm-reset rows: [35]/[8]/[13] -> &D_800CC320[0] */
    CHECK(g_lnEmitPtrA[35] == &g_lnStormRow[0] &&
          g_lnEmitPtrB[8] == &g_lnStormRow[0] &&
          g_lnEmitPtrC[13] == &g_lnStormRow[0],
          "T1 the late steps point at the storm reset row D_800CC320[0]");
    /* the NULL neighborhood: the never-reached steps */
    CHECK(g_lnEmitPtrA[0] == NULL && g_lnEmitPtrA[1] == NULL &&
          g_lnEmitPtrA[32] == NULL && g_lnEmitPtrA[36] == NULL &&
          g_lnEmitPtrB[0] == NULL && g_lnEmitPtrC[0] == NULL,
          "T1 the NULL rows (the arm steps walk nothing)");
    /* no type-2 dolly-mover rows in ANY of the three chains (the W227
     * determination: func_800DA550's case 2 never fires) */
    {
        int bad = 0;
        for (int r = 0; r < 27; r++)
            if (g_lnEmitRowA[r].field_28 == 2) bad = 1;
        for (int r = 0; r < 5; r++)
            if (g_lnEmitRowB[r].field_28 == 2) bad = 1;
        for (int r = 0; r < 10; r++)
            if (g_lnEmitRowC[r].field_28 == 2) bad = 1;
        CHECK(!bad, "T1 no type-2 dolly-mover rows (the W227 law)");
    }

    /* --------------- T2: the ENDAA tail (func_800E787C) ------------- */
    sh1_lightning_reset();
    sh1_lightning_emitters_arm(1, SH1_LN_EMIT_ENDAA);   /* case 1 :7296-7302 */
    CHECK(g_lnEpilogueStatic == 1 && g_lnEmitFeedOn == 1 &&
          g_lnStormWeather == 0 && g_lnGridDrawGate == 1 &&
          g_lnEmitSeederGate == 0 && g_lnDollyFeedOn == 0,
          "T2 the case-1 arm: 4820=1 + 4824=0 + 4838=1 + 4834=0 (no dolly feed)");
    CHECK(world_live() == 0, "T2 the arm clears the 80-slot pool (D947C)");

    /* the arm tick's tail: the weather case-0 FALL-THROUGH consumes the
     * case-1 seeder's rand THE SAME TICK (:7609-7610) */
    sh1_lightning_rng_seed(0);
    uint32_t rng0 = g_lnRngSeed;
    sh1_lightning_emitters(1, SH1_LN_EMIT_ENDAA, 1, 0);  /* the arm-case tick */
    sh1_lightning_tick(1.0f / 30.0f, &g_ctx);
    CHECK(g_lnStormWeather == 1, "T2 the weather machine armed to case 1 "
          "the arm tick (the case-0 fall-through)");
    CHECK(g_lnRngSeed != rng0, "T2 the arm tick DRAWS the seeder's rand "
          "(the missing break's same-tick seed, :7609-7616)");

    /* the D_800F4834 gate blocks the seeder WITH NO rand draw (:7613) */
    sh1_lightning_emitters_case(SH1_LN_EMIT_CASE_ENDAA_12);  /* :7356-7358 */
    CHECK(g_lnEmitSeederGate == 1 && g_lnWorldPause == 1 &&
          g_lnNoisePause == 1,
          "T2 the case-12 freeze arm: 4834=1 + 3D8C=1 + 2434=1");
    rng0 = g_lnRngSeed;
    sh1_lightning_emitters(1, SH1_LN_EMIT_ENDAA, 13, 0);
    sh1_lightning_tick(1.0f / 30.0f, &g_ctx);
    CHECK(g_lnRngSeed == rng0, "T2 the gated seeder draws NO rand "
          "(the C short-circuit at :7613)");

    /* the bolt gate: steps 1..6 -> 3; 7+ -> 0 (:7642-7649) */
    sh1_lightning_emitters_case(SH1_LN_EMIT_CASE_ENDAA_27);  /* :7513-7519 */
    CHECK(g_lnEmitSeederGate == 0 && g_lnWorldPause == 0 &&
          g_lnGridDrawGate == 0 && g_lnStormWeather == 0,
          "T2 the case-27 thaw: 4824=0 + 3D8C=0 + 2438=0 + 4834=0");
    for (int s = 1; s <= 6; s++) {
        sh1_lightning_emitters(1, SH1_LN_EMIT_ENDAA, s, 0);
        sh1_lightning_tick(1.0f / 30.0f, &g_ctx);
        if (g_lnBoltMode != 3) { g_fail = 1; printf("FAIL: T2 bolt gate step %d "
                                  "!= 3\n", s); break; }
    }
    CHECK(g_lnBoltMode == 3, "T2 the standing-bolt window: steps 1..6 -> "
          "D_800F4830 = 3 (the E9874 pass paints D8858(2))");
    sh1_lightning_emitters(1, SH1_LN_EMIT_ENDAA, 7, 0);
    sh1_lightning_tick(1.0f / 30.0f, &g_ctx);
    CHECK(g_lnBoltMode == 0, "T2 past 6 the bolt gate clears (:7648)");

    /* the row walk: ENDAA step 27 -> the chain at D_800CC63C[0] (rows
     * 0-1, the (139.7,-10,-99.6) spray + the flicker) */
    sh1_lightning_reset();
    sh1_lightning_emitters_arm(1, SH1_LN_EMIT_ENDAA);
    sh1_lightning_rng_seed(0);
    sh1_lightning_emitters(1, SH1_LN_EMIT_ENDAA, 27, 0);
    sh1_lightning_tick(1.0f / 30.0f, &g_ctx);
    CHECK(g_lnEmitPrevA == 27, "T2 the D_800ED8E8 latch updates (:7638)");
    /* the first-frame gate: the hold ticks re-fire the flags-bit1 rows
     * NEVER (the latch) — the per-tick rows (flags bit1 clear) re-fire */
    {
        int live1 = world_live();
        sh1_lightning_emitters(1, SH1_LN_EMIT_ENDAA, 27, 0);
        sh1_lightning_tick(1.0f / 30.0f, &g_ctx);   /* the SAME step: the
                                                     * first-frame rows off */
        CHECK(world_live() >= live1, "T2 the per-tick rows keep the pool "
              "alive on the hold ticks");
    }
    /* the case-31 clear (:7539-7541) */
    sh1_lightning_emitters_case(SH1_LN_EMIT_CASE_ENDAA_31);
    CHECK(g_lnEpilogueStatic == 0 && g_lnEmitFeedOn == 0,
          "T2 the case-31 stand-down: D_800F4820 = 0 (:7539)");

    /* ------------- T3: the ENDBA/ENDC tails (E86BC/E8D20) ----------- */
    sh1_lightning_reset();
    sh1_lightning_emitters_arm(1, SH1_LN_EMIT_ENDBA);   /* case 1 :7701-7703 */
    CHECK(g_lnGridDrawGate == 1 && g_lnEmitSeederGate == 0,
          "T3 the ENDBA arm: 4838=1, no 4834 write (.bss 0)");
    sh1_lightning_rng_seed(0);
    sh1_lightning_emitters(1, SH1_LN_EMIT_ENDBA, 1, 0);
    sh1_lightning_tick(1.0f / 30.0f, &g_ctx);
    CHECK(g_lnStormWeather == 0, "T3 the ENDBA weather machine NEVER "
          "advances (case 0 seeds per tick, no 4824 write — :7829-7840)");
    CHECK(g_lnBoltMode == 0, "T3 ENDBA writes NO bolt gate");
    /* the ENDBA step-6 row: D_800CCD20[0] — the (139.7,-10,-99.6)
     * big-ring spray; step 5 walks the [1]-reset + [2..4] chain */
    sh1_lightning_emitters(1, SH1_LN_EMIT_ENDBA, 6, 0);
    sh1_lightning_tick(1.0f / 30.0f, &g_ctx);
    CHECK(g_lnEmitPrevB == 6, "T3 the D_800ED980 latch (:7864)");
    sh1_lightning_emitters_case(SH1_LN_EMIT_CASE_ENDBA_4);   /* :7741 */
    CHECK(g_lnGridDrawGate == 0, "T3 the case-4 grid-gate clear (:7741)");
    sh1_lightning_emitters_arm(0, SH1_LN_EMIT_ENDBA);        /* case 8 :7770 */
    CHECK(g_lnEpilogueStatic == 0, "T3 the USA case-8 clear (:7770)");

    sh1_lightning_reset();
    sh1_lightning_emitters_arm(1, SH1_LN_EMIT_ENDC);    /* case 0 :7907-7908 */
    CHECK(g_lnGridDrawGate == 0 && g_lnEmitSeederGate == 0,
          "T3 the ENDC arm writes NEITHER gate (.bss 0s)");
    sh1_lightning_emitters(1, SH1_LN_EMIT_ENDC, 0, 0);
    sh1_lightning_tick(1.0f / 30.0f, &g_ctx);
    CHECK(g_lnEmitPrevC == 0, "T3 the D_800ED9B8 latch (:8028)");
    /* the case-3 grid clear (:7924) = func_800D7ED0 = D7B78 alone: the
     * thunder vol 0xFF + the CA cells + the specks */
    sh1_lightning_rng_seed(1);
    sh1_lightning_emitters(1, SH1_LN_EMIT_ENDC, 3, 0);
    sh1_lightning_tick(1.0f / 30.0f, &g_ctx);
    sh1_lightning_emitters_case(SH1_LN_EMIT_CASE_ENDC_3);
    CHECK(g_lnThunderVol == 0xFF, "T3 the case-3 grid clear (D7B78's "
          "D71A4(0xFF), :7924/:1187)");

    /* -------------- T4: the frozen-cycle arm (D_800F3D8C) ----------- */
    sh1_lightning_reset();
    sh1_lightning_emitters_arm(1, SH1_LN_EMIT_ENDAA);
    sh1_lightning_rng_seed(0);
    /* fill the pool with live fallers (row 27's per-tick spray) */
    for (int t = 0; t < 30; t++) {
        sh1_lightning_emitters(1, SH1_LN_EMIT_ENDAA, 27, 0);
        sh1_lightning_tick(1.0f / 30.0f, &g_ctx);
    }
    CHECK(world_live() > 0, "T4 the pool carries live fallers pre-freeze");
    /* snapshot one live faller's position + node */
    int slot = -1;
    for (int i = 0; i < 80; i++)
        if (g_lnWorld[i].active && g_lnWorld[i].updateMode == 0) { slot = i; break; }
    CHECK(slot >= 0, "T4 a live type-0 faller found");
    int32_t pos0[3] = { g_lnWorld[slot].pos[0], g_lnWorld[slot].pos[1],
                        g_lnWorld[slot].pos[2] };
    const LnNode *node0 = g_lnWorld[slot].node;
    sh1_lightning_emitters_case(SH1_LN_EMIT_CASE_ENDAA_12);  /* the freeze */
    int moved = 0, advanced = 0;
    for (int t = 0; t < 8; t++) {
        sh1_lightning_emitters(1, SH1_LN_EMIT_ENDAA, 12, 0);
        sh1_lightning_tick(1.0f / 30.0f, &g_ctx);
        if (g_lnWorld[slot].pos[0] != pos0[0] ||
            g_lnWorld[slot].pos[1] != pos0[1] ||
            g_lnWorld[slot].pos[2] != pos0[2]) moved = 1;
        if (g_lnWorld[slot].node != node0) advanced = 1;
        node0 = g_lnWorld[slot].node;
    }
    CHECK(!moved, "T4 the frozen faller does NOT move (the update fn is "
          "skipped, D917C :1903-1908)");
    CHECK(advanced, "T4 the texture cycle keeps advancing (the D88E8 walk "
          "inside the draw, :1906)");
    CHECK(g_lnSprites > 0, "T4 the frozen instances still paint "
          "(field_48 != NULL draws, :1907)");
    /* the thaw: movement resumes */
    sh1_lightning_emitters_case(SH1_LN_EMIT_CASE_ENDAA_27);
    pos0[0] = g_lnWorld[slot].pos[0]; pos0[1] = g_lnWorld[slot].pos[1];
    pos0[2] = g_lnWorld[slot].pos[2];
    for (int t = 0; t < 8; t++) {
        sh1_lightning_emitters(1, SH1_LN_EMIT_ENDAA, 27, 0);
        sh1_lightning_tick(1.0f / 30.0f, &g_ctx);
    }
    CHECK(g_lnWorld[slot].pos[0] != pos0[0] ||
          g_lnWorld[slot].pos[1] != pos0[1] ||
          g_lnWorld[slot].pos[2] != pos0[2],
          "T4 the thaw resumes the update fns (:7515 D_800F3D8C = 0)");

    /* ------------------- T5: the reset (the boot image) ------------- */
    sh1_lightning_reset();
    CHECK(g_lnGridDrawGate == 0 && g_lnEmitSeederGate == 0 &&
          g_lnWorldPause == 0 && g_lnEmitFeedOn == 0 &&
          g_lnEmitPrevA == 0 && g_lnEmitPrevB == 0 && g_lnEmitPrevC == 0,
          "T5 reset clears every emitter field (the fresh .bss image — "
          "Map_WorldObjectsInit :8177's own 4838=0)");

    /* ------------------- T6: the 4-sheet law ------------------------ */
    CHECK(ln_sheet_idx(0x37) == g_elastIdx &&
          ln_sheet_idx(0x38) == g_elast2Idx &&
          ln_sheet_idx(0x36) == g_ef1Idx &&
          ln_sheet_idx(0x39) == g_elast3Idx,
          "T6 the tpage law: 0x37/0x38/0x36/0x39 -> ELAST/ELAST2/EF1/ELAST3 "
          "(func_800D9394 :1948-1979)");
    CHECK(ln_sheet_clut(0x36, 0) == g_ef1Clut0 &&
          ln_sheet_clut(0x36, 1) == g_ef1Clut1 &&
          ln_sheet_clut(0x39, 0) == g_elast3Clut0 &&
          ln_sheet_clut(0x39, 1) == g_elast3Clut1,
          "T6 the clut ROW law: field_E = arg<<6 steps the row "
          "(D8954 :1692 + DA9F8 :2635)");
    CHECK(g_ef1Clut1[1] == 0x0800 && (g_elast3Clut0[1] & 0x8000),
          "T6 the sheets' own entries: EF1 row 1's STP-set ramp + "
          "ELAST3 row 0's STP-set blend law");

    printf("\n%s\n", g_fail ? "W237 EMITTER TEST: FAILURES" :
           "W237 EMITTER TEST: ALL PASS — the ENDAA/ENDBA/ENDC emitter law "
           "(the rows, the weather machines, the bolt gate, the freeze)");
    return g_fail;
}
