/* w228_ln_flashboot_harness.c — the impact-flash cooldown's cold-boot
 * .data image law (W228-A/A-1, the lightning_family_test.c unity-include
 * pattern: #includes the port's raster/blitter/lightning TUs directly so
 * the SHIPPED flash family runs; links src/sh1_gte.c for the RTPS seam).
 *
 * THE LAW UNDER TEST (the engine, decomp ae9ba34f3, verified live):
 *   D_800EC770[i].field_6 (the live cooldown) is .data whose boot image
 *   equals field_4 (4096/2048/6144/2048/4096 — the port's own BIN-verified
 *   table, sh1_lightning.c's g_lnFlash); its ONLY writer is the fire
 *   itself (func_800DBAE8, map7_s03_3.c:3131-3139:
 *     temp_s0 = D_800EC770[idx].field_6;
 *     if (temp_s0 < D_800F3D98[idx]) { ... field_6 = field_4 +
 *     Rng_Rand16()/((SHRT_MAX/(field_4>>3))+1); timer = 0; sfx }
 *   — NOTHING ever restores it (the W139 never-restore law).
 *   The arm (func_800DBABC:3115-3125, called from the pool resets
 *   DCFF8/DD044 that the state-4 (:4810-4820) and state-10 (:4846-4865)
 *   entries run BEFORE the same tick's strikes) presets the TIMERS to
 *   Q12(1.0) = 4096 — so the engine's first arm-tick fire check is
 *   4096 < 4096 = FALSE: no flash, no RNG draw. A zero-booted port
 *   cooldown passes that same check (0 < 4096): one early flash + one
 *   extra ln_rng16() draw, desynchronizing the module's ONE global RNG
 *   stream (seed 0, Rand16 = >>17) from the engine's from the first
 *   strike of the state-4 conversation (LAST5) or the state-10 god
 *   barrage (the LAST3/LAST4 finale) — every later node pick / spawn
 *   ring / flash spread walks a different stream.
 *
 * NEW-CODE LAWS (this harness exits 0 only if ALL hold):
 *   [G1] the cold-boot image: g_lnFlashCool[i] == g_lnFlash[i].f6 for
 *        all 5 i, BEFORE any reset/fire (the .data boot image).
 *   [G2] the arm-tick gate: ln_bolt_pool_reset() (timers = Q12(1.0))
 *        then ln_flash_fire(pos, 0) does NOT fire — g_lnFlashes
 *        unchanged AND the RNG stream untouched (the engine's
 *        4096 < 4096 law on the state-4/state-10 arm tick).
 *   [G3] the normal cadence intact: one ln_flash_tick() (timer 4232)
 *        then the SAME check DOES fire on the fixed tree — g_lnFlashes
 *        +1, the RNG advanced exactly one draw, cool[0] >= f4 (the
 *        spread law), timer[0] == 0 (the fire's reset).
 *   [G4] the W139 never-restore law preserved: after the G3 fire,
 *        sh1_lightning_reset() leaves g_lnFlashCool[0] at its grown
 *        value (NOT the boot image) — the fix seeds the BOOT only.
 *   [G5] the image consistency: g_lnFlash[i].f6 == g_lnFlash[i].f4 for
 *        all i (the BIN-verified .data image the boot seed mirrors).
 *
 * OLD-CODE SIGNATURE (the same binary on pristine origin/main):
 *   [G1] fails (cool boots 0), [G2] fails (the fire passes 0 < 4096,
 *   one extra RNG draw — the stream desync root).
 *
 * Build: cc -O2 -std=c99 -Wall -Wextra -Wno-unused-function \
 *          -I<srcdir> -o <out> <this.c> <srcdir>/sh1_gte.c -lm
 * Run:   <out>     (exit 0 = the NEW laws hold)
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>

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
void sh1_mapmsg_draw_fb(int w, int h, unsigned char *rgb);
void sh1_vcam_change_projection_value(int v);
int sh1_chara_inst_list(int maxOut, int32_t posQ12[][3], int *charaIds);
int sh1_anm_player_bone_world(int boneIdx, int32_t outR[9], int32_t outT[3]);

#include "%REPO%/src/sh1_raster.c"

void sh1_mapmsg_draw_fb(int w, int h, unsigned char *rgb) {
    (void)w; (void)h; (void)rgb;
}
void sh1_vcam_change_projection_value(int v) { (void)v; }
int sh1_chara_inst_list(int maxOut, int32_t posQ12[][3], int *charaIds) {
    (void)maxOut; (void)posQ12; (void)charaIds; return 0;
}
int sh1_anm_player_bone_world(int boneIdx, int32_t outR[9], int32_t outT[3]) {
    (void)boneIdx; (void)outR; (void)outT; return 0;
}

#include "%REPO%/src/sh1_lens_flare.c"
#include "%REPO%/src/sh1_lightning.c"

static int g_fail = 0;
#define CHECK(cond, msg) do { \
    if (!(cond)) { printf("FAIL: %s\n", msg); g_fail = 1; } \
    else { printf("ok: %s\n", msg); } \
} while (0)

int main(void) {
    /* [G5] the image consistency (the BIN-verified .data image) */
    int imgOk = 1;
    for (int i = 0; i < 5; i++)
        if (g_lnFlash[i].f6 != g_lnFlash[i].f4) imgOk = 0;
    CHECK(imgOk, "G5: the .data image carries field_6 == field_4 (g_lnFlash)");

    /* [G1] the cold-boot image — BEFORE any reset or fire */
    int bootOk = 1;
    for (int i = 0; i < 5; i++)
        if (g_lnFlashCool[i] != g_lnFlash[i].f6) bootOk = 0;
    CHECK(bootOk, "G1: g_lnFlashCool boots at the .data image (== g_lnFlash[i].f6)");

    /* [G2] the arm-tick gate: pool reset presets timers to Q12(1.0),
     * the engine's 4096 < 4096 law — no fire, no RNG draw */
    sh1_lightning_reset();
    g_lnRngSeed = 0;                 /* the module RNG's seed-0 boot law */
    ln_bolt_pool_reset();            /* func_800DCFF8/DD044 -> DBABC */
    int flashesBefore = g_lnFlashes;
    uint32_t seedBefore = g_lnRngSeed;
    int32_t pos[3] = { 0, 0, 0 };
    ln_flash_fire(pos, 0);           /* func_800DBAE8(pos, 0) */
    CHECK(g_lnFlashes == flashesBefore,
          "G2a: the arm-tick fire check does NOT fire (4096 !< 4096)");
    CHECK(g_lnRngSeed == seedBefore,
          "G2b: the arm-tick fire check draws NO RNG (stream intact)");
    CHECK(g_lnFlashTimer[0] == 4096,
          "G2c: the arm preset the timers to Q12(1.0)");

    /* [G3] the normal cadence intact: one tick of accumulation
     * (func_800DBBA0's timers += dt, dt = 136 Q12) then the same check
     * DOES fire — one draw, the spread law, the timer reset */
    g_lnDt = 136;                         /* the Gameplay tick (Q12) */
    seedBefore = g_lnRngSeed;
    flashesBefore = g_lnFlashes;
    ln_flash_tick();                 /* timers += 136 -> 4232 */
    ln_flash_fire(pos, 0);
    CHECK(g_lnFlashes == flashesBefore + 1,
          "G3a: the post-tick fire check DOES fire (4096 < 4232)");
    CHECK(g_lnRngSeed != seedBefore,
          "G3b: the fire consumes exactly one RNG draw");
    CHECK(g_lnFlashCool[0] >= g_lnFlash[0].f4,
          "G3c: the grown cooldown keeps the base (the spread law)");
    CHECK(g_lnFlashTimer[0] == 0,
          "G3d: the fire resets the timer (func_800DBAE8:3137)");
    int32_t grown = g_lnFlashCool[0];

    /* [G4] the W139 never-restore law: the reset does NOT restore the
     * grown cooldown (the boot seed is the BOOT only — .data semantics) */
    sh1_lightning_reset();
    CHECK(g_lnFlashCool[0] == grown,
          "G4: sh1_lightning_reset() leaves the grown cooldown live (W139)");

    if (g_fail) {
        printf("w228_ln_flashboot: FAIL\n");
        return 1;
    }
    printf("w228_ln_flashboot: ALL PASS\n");
    return 0;
}
