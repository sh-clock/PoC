/* w228_ln_walkorder_harness.c — the ELAST node-walk advance runs for
 * EVERY active slot, BEFORE the draw's projection gate (W228-A/A-2, the
 * lightning_family_test.c unity-include pattern: #includes the port's
 * raster/blitter/lightning TUs directly so the SHIPPED walk runs; links
 * src/sh1_gte.c for the RTPS seam).
 *
 * THE LAW UNDER TEST (the engine, decomp ae9ba34f3, verified live):
 *   STATIC family: func_800DB154 walks EVERY active slot in its argument
 *   evaluation — func_800DADE0(curPtr, (s_800F3D48_0_0*)
 *   func_800D88E8(curPtr)), map7_s03_3.c:2869 — BEFORE the draw's own
 *   projection gate (DADE0's `RotTransPers(...); if (flags & (1 << 17))
 *   return;`, :2764-2768). An offscreen/behind sprite still advances
 *   its texture cycle every tick.
 *   FLAT family: the walk runs in the UPDATE — D9C20 case 1/case 2's
 *   `ret = func_800D88E8(arg0)` (:2219/:2238) — and the draw's gate
 *   (:1644-1648, func_800D8954) then skips only the PAINT.
 *   (The port's own ln_world_draw_rot already carries this order with
 *   its own note — only ln_static_draw_slot and ln_world_draw_flat had
 *   it inverted: the old code returned from the projection gate BEFORE
 *   ln_node_walk, freezing any gated sprite's texture cycle.)
 *
 * STAGING: the camera at (139.7, 6, -101) looking -z (the w198 law) —
 * the static family's fixed world anchor (64, 0, -64) sits BEHIND it
 * (and off to the side), so EVERY staged sprite fails the projection.
 *
 * NEW-CODE LAWS (this harness exits 0 only if ALL hold):
 *   [G0] the staging sanity: ln_project((64,0,-64)) == 0 (the gate is
 *        ACTIVE for the staged sprites — the test is not vacuous).
 *   [S1] static: after ONE tick, EVERY armed slot's walk advanced
 *        (node pointer moved — countdown boots 0 at the arm, so each
 *        walk takes node+1 and the new countdown).
 *   [F1] flat: a staged landed-flicker slot (drawMode 1) behind the
 *        camera decrements its countdown on tick 1 (the walk ran) and
 *        advances its node on tick 2 (countdown hit 0).
 *
 * OLD-CODE SIGNATURE (the same binary on pristine origin/main):
 *   [S1] and [F1] FAIL — the walks never run behind the camera (the
 *   projection gate returns before ln_node_walk): the frozen cycle.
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

static Sh1LightningCtx g_ctx;
static unsigned char g_rgb[320 * 224 * 3];

/* the camera: (139.7, 6, -101) looking -z — the static anchor
 * (64, 0, -64) is BEHIND it (z -64 > -101, and 75 m off to the side) */
static void ctx_init(void) {
    memset(g_rgb, 0, sizeof(g_rgb));
    memset(&g_ctx, 0, sizeof(g_ctx));
    g_ctx.rgb = g_rgb;
    g_ctx.w = 320;
    g_ctx.h = 224;
    g_ctx.rt[0][0] = 4096;
    g_ctx.rt[1][1] = 4096;
    g_ctx.rt[2][2] = -4096;   /* the -z look */
    g_ctx.camQ8[0] = (int)(139.7f * 256.0f);
    g_ctx.camQ8[1] = (int)(6.0f * 256.0f);
    g_ctx.camQ8[2] = (int)(-101.0f * 256.0f);
    g_ctx.viewH = 224;
    g_ctx.dither = 0;
    g_ctx.ps1 = 0;
    g_ctx.godPos = NULL;
    g_ctx.dahliaPos = NULL;
    g_ctx.godBonePos = NULL;
    g_ctx.heroBones = NULL;   /* the un-posed form: sprites at the anchor */
}

int main(void) {
    int32_t sx, sy, sz;

    /* ---- [G0] the staging sanity: the anchor is behind the camera -- */
    sh1_lightning_reset();
    g_lnRngSeed = 0;
    ctx_init();
    g_lnCtx = &g_ctx;
    {
        int32_t anchor[3] = { LN_Q12(64.0f), 0, LN_Q12(-64.0f) };
        int ok = ln_project(anchor, &sx, &sy, &sz) == 0;
        CHECK(ok, "G0: the static anchor fails the projection (behind)");
    }

    /* ---- [S1] the static family: walk advances behind the gate ------ */
    {
        const LnNode *before[400];
        int nActive = 0;
        sh1_lightning_static_on(1);            /* the DAD54+DB288 arm */
        for (int i = 0; i < 400; i++) {
            before[i] = g_lnStatic[i].active ? g_lnStatic[i].node : NULL;
            if (before[i]) nActive++;
        }
        CHECK(nActive == 17, "S1a: the arm staged 17 bone sprites");
        sh1_lightning_tick(1.0f / 30.0f, &g_ctx);
        int advanced = 0, frozen = 0;
        for (int i = 0; i < 400; i++) {
            if (!before[i]) continue;
            if (g_lnStatic[i].node != before[i]) advanced++;
            else frozen++;
        }
        printf("  (static behind-gate: %d advanced, %d frozen)\n", advanced, frozen);
        CHECK(advanced == nActive,
              "S1: EVERY behind-gate slot's walk advanced (the arg-eval law)");
    }

    /* ---- [F1] the flat family: the landed flicker walks behind the
     * gate (drawMode 1 = field_48 = func_800D8954, updateMode 1 =
     * field_44 = func_800D9C20, substate 1 = the case-1 flicker).
     * The staging arms the engine's own D917C gate (D_800F4820, the
     * E9874 block at map7_s03_3.c:8237-8245) and parks the dolly walk
     * on its out-of-range step guard (>= 13 — the NULL-row skip, the
     * E7380 tail's own law) so ONLY the staged slot runs. ----------- */
    {
        sh1_lightning_reset();
        g_lnRngSeed = 0;
        ctx_init();
        g_lnCtx = &g_ctx;
        g_lnEpilogueStatic = 1;        /* D_800F4820 = 1 (the D917C gate) */
        g_lnEpilogueStep = 13;         /* the dolly walk's NULL-row guard */
        LnWorld *w = &g_lnWorld[0];
        memset(w, 0, sizeof(*w));
        w->active = 1;
        w->updateMode = 1;      /* field_44 = func_800D9C20 */
        w->substate = 1;        /* the case-1 landed flicker */
        w->drawMode = 1;        /* field_48 = func_800D8954 (flat) */
        w->node = &g_lnNodesA[0];
        w->isB = 0;
        w->countdown = 1;       /* one decrement before the node advance */
        w->timer = LN_Q12(5.0f);
        w->pos[0] = w->pos[1] = w->pos[2] = 0;   /* at the anchor: behind */
        const LnNode *nodeBefore = w->node;

        sh1_lightning_tick(1.0f / 30.0f, &g_ctx);
        CHECK(w->countdown == 0,
              "F1a: the behind-gate flat sprite's walk ran (countdown 1 -> 0)");
        CHECK(w->node == nodeBefore,
              "F1b: the countdown>0 tick advances only the countdown (the law)");

        sh1_lightning_tick(1.0f / 30.0f, &g_ctx);
        CHECK(w->node != nodeBefore,
              "F1c: the countdown==0 tick advances the node (the walk ran)");
    }

    if (g_fail) {
        printf("w228_ln_walkorder: FAIL\n");
        return 1;
    }
    printf("w228_ln_walkorder: ALL PASS\n");
    return 0;
}
