/* lightning_rng_test.c — W211-C: the range-0 divide-by-zero RNG law.
 *
 * THE LAW (map7_s03_3.c:2473): min += Rng_Rand16() / ((0x7FFF/range)+1) —
 * UNCONDITIONAL. range==0 is a divide by zero on the R3000A; LO = -1 for a
 * non-negative numerator (SwanStation divide_constants,
 * cpu_recompiler_code_generator.c:1455-1457), so the result is min-1 AND the
 * global stream advances. The old port returned min WITHOUT the draw, shifting
 * every later RNG consumer (the D_800CC5C8 row's field_14/field_18 pair is the live range-0 case).
 *
 * Build: cc -O2 -std=c99 -Isrc -o /tmp/lightning_rng tools/tests/lightning_rng_test.c src/sh1_gte.c -lm
 * Run:   /tmp/lightning_rng   (exit 0 = PASS)
 */
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>

/* the raster TU's own seams (the lightning_family_test.c pattern) */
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
void sh1_mapmsg_draw_fb(int w, int h, unsigned char *rgb) { (void)w; (void)h; (void)rgb; }
void sh1_vcam_change_projection_value(int v) { (void)v; }

#include "../src/sh1_raster.c"
#include "../src/sh1_lens_flare.c"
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
#include "../src/sh1_lightning.c"

int main(void) {
    uint32_t seedBefore;
    int r;

    seedBefore = g_lnRngSeed;
    r = ln_rand_range(10, 10);
    printf("range-0: r=%d seed %u -> %u\n", r, seedBefore, g_lnRngSeed);
    if (r != 9) {
        printf("FAIL: range-0 returned %d, expected 9 (min + the MIPS LO -1)\n", r);
        return 1;
    }
    if (g_lnRngSeed == seedBefore) {
        printf("FAIL: the range-0 path did not advance the global RNG stream\n");
        return 1;
    }
    printf("PASS: range-0 draws, returns min-1, advances the stream\n");
    return 0;
}
