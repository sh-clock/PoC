/* ==================================================================== */
/* W184 — THE OCCLUDED LENS-FLARE QUADS 1-2 (the three-way OT law).      */
/*                                                                      */
/* Proves, on the PoC's own flare TU (src/sh1_raster.c +                */
/* src/sh1_lens_flare.c + src/sh1_fx_pass.c #included directly — the    */
/* w179_blend_pass_harness.c / lightning_family_test.c pattern), the    */
/* port of the engine's THREE-WAY OT law for core quads 1-2:            */
/*                                                                      */
/* THE ENGINE LAW (the decomp, quote-verified line-by-line):            */
/*   shLensFlareEffect_Draw (src/bodyprog/gfx/lens_flare.c:272-500):    */
/*     front_ot = &g_OrderingTable0[g_ActiveBufferIdx].org[1];   (:328) */
/*     depth_ot = &g_OrderingTable0[g_ActiveBufferIdx]                    */
/*                    .org[scr_l_pos->vz >> 3];                (:329)   */
/*     quad 1: tpage 44, clut getClut(CLUT_X=192, CLUT_Y+6=6),          */
/*             UV (0,0)-(63,63), grey Q12_MULT(((now+Q12(3.0f))>>2),    */
/*             40), setSemiTrans(1), pos (vx + Q12_MULT(hensin_x,5),     */
/*             vy + Q12_MULT(hensin_y,5)), half Q12_MULT(((now+          */
/*             Q12(3.0f))>>2), 30)      (:331-341);                      */
/*     quad 2: RGB 0x10,0x10,0x10, pos (vx, vy), r = 11 (:358-367);      */
/*     if (center_visible_f)        AddPrim(front_ot, poly);  (:343-345)*/
/*     else if (scr_l_ang_z > Q12_ANGLE(90.0f))                          */
/*                                  AddPrim(depth_ot, poly);  (:347-349)*/
/*     else                        AddPrim(depth_ot + 7, poly);         */
/*                                                       (:351-353)     */
/*     — the identical chain for quad 2 at :369-380; quad 3 + the        */
/*     streaks + the ghosts are NOT gated on center_visible_f (always   */
/*     front_ot: :399/:447/:464/:479/:494). Q12_ANGLE(90.0f) =           */
/*     (s32)((90.0f/360.0f)*4096) = 1024 (fixed_point.h:450-451).        */
/*                                                                      */
/* THE PORT MODEL (the z-units derivation, verified against the code):   */
/*   g_flaresys.scrLPos[2] carries the engine's scr_l_pos->vz in Q8      */
/*   view metres (fx_lens_exec: scrLPos[2] = (int)(d * 256.0f),          */
/*   sh1_tvnoise.c:1548); fb->z stores the mesh quad's flat OTZ slab,   */
/*   slabQ8/256 m (sh1_water.c:5563-5564, the W128-D form of the SAME    */
/*   bucket = Q8>>3 the mesh's OT tag index came from). org[] index =   */
/*   depth bucket (bigger = farther = drawn EARLIER); AddPrim PREPENDS   */
/*   (the newest packet draws FIRST within its bucket = UNDER); the     */
/*   2d-effect quads are collected LAST (WorldGfx_Draw: objects ->      */
/*   chunks -> 2dEffects, draw.c:432-447; shLensFlareDraw at              */
/*   game_main.c:222) — so SAME-BUCKET geometry covers them. Painter     */
/*   equivalent (the W184 law, fx_flare_quad_paint): the quad paints     */
/*   ONLY where fb->z is STRICTLY FARTHER than the bucket's far edge     */
/*   8*(B+1) Q8 -> /256 m (same-bucket loses, nearer-or-equal never      */
/*   paints; the +7 case rides 8*(B+8)/256).                            */
/*                                                                      */
/* THE CASES:                                                           */
/*   G0 the Q12_ANGLE(90) constant + the +7 bucket z arithmetic         */
/*   G1 (i)  VISIBLE center: quads at front, byte-identical whether      */
/*           fb->z is near or far (the front paint never consults z —   */
/*           the pre-W184 behavior, dump/compare)                       */
/*   G2 (ii) OCCLUDED center, ang_z > 1024 (the plain bucket): the      */
/*           exhaustive per-pixel law (paints IFF the visible-branch    */
/*           reference painted AND fb->z > quadZ, colors byte-identical */
/*           to the reference there, NOTHING new anywhere) over ALL     */
/*           three classes: farther / exactly-equal / nearer            */
/*   G3 (iii) the ang_z split: ang_z = 1024 -> the +7-bucket z (an      */
/*           in-between fb->z band that the plain law would paint is    */
/*           dropped; z == 8*(B+8)/256 exactly never paints, +1e-4       */
/*           does) vs ang_z = 1025 -> the plain bucket (the same band   */
/*           paints) — the threshold pinned to the exact engine z       */
/*   G4 (iv) the thin-pillar bleed: pixels ON the pillar never paint,    */
/*           pixels beside its edges do (byte-identical to the visible  */
/*           reference)                                                  */
/*   G5      nowRate 1: the FULL front battery (ghost3 + quad3 + 16      */
/*           streaks + ghosts, all identity-zero adds at rate 1) runs   */
/*           with the occluded quads — the exhaustive law still holds   */
/*   G6      nowRate 4096: the rate-scaled occluded quads (grey 40,     */
/*           half 30): farther pixels paint; nearer pixels come out     */
/*           <= the visible reference (the quads dropped) with a        */
/*           strictly-visible drop (no byte-compare there: ghost3's     */
/*           ABR-2 subtract paints OVER the depth quads in the         */
/*           occluded order — the engine's own layering, W138-C)       */
/*   G7      the camera-anchored model (g_userLightMode 0) keeps the    */
/*           V53 no-op: an occluded center paints NOTHING (the         */
/*           default-path md5-identity contract in miniature)          */
/*                                                                      */
/* Build (the w128/w179 pattern):                                        */
/*   cc -O2 -std=c99 -Wall -Wextra -Wno-unused-function                  */
/*      -Wno-unused-parameter -Wno-unused-variable -o /tmp/w184_fx       */
/*      tools/tests/w184_fx_occluded_harness.c -lm                      */
/*   then   /tmp/w184_fx_occluded   (the two extra -Wno-* are the        */
/*   unity-TU seam class: fx_pass's `cam' is a pre-existing unused       */
/*   parameter the main Makefile silences the same way, and              */
/*   sh1_lens_flare.c's g_fxLightPos is used only by sh1_tvnoise.c,      */
/*   later in the unity include order)                                   */
/* ==================================================================== */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>

/* clampi lives in sh1_platform.c (static, first in the unity TU); the
 * harness provides the same definition ahead of the raster include
 * (the w179_blend_pass_harness.c pattern). */
static int clampi(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }

/* RawTexInfo is defined in sh1_scene.c:17-26 ahead of sh1_raster.c in
 * the unity TU (fog_poc.c include order); the harness carries the same
 * typedef so the raster TU compiles standalone (the w179 pattern). */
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

/* the raster TU's cutscene-UI hook calls sh1_mapmsg_draw_fb, defined
 * later in the unity include order — declare the seam before the
 * include, stub after (the w130 gate pattern). */
void sh1_mapmsg_draw_fb(int w, int h, unsigned char *rgb);
void sh1_vcam_change_projection_value(int32_t v);

void sh1_mapmsg_draw_fb(int w, int h, unsigned char *rgb) {
    (void)w; (void)h; (void)rgb;
}
void sh1_vcam_change_projection_value(int32_t v) { (void)v; }

#include "../../src/sh1_raster.c"
/* the engine's VERBATIM sine LUT + Math_Sin/Cos raw lookups (the
 * platform's own include, sh1_platform.c:198 — fx_pass's hensin uses
 * the same statics) */
#include "../../src/sh_sine_table.h"
/* the flare sprite sheets + CLUT rows (the platform's include,
 * sh1_platform.c:135 — kFlareCore/kFlareClutCore at VRAM (192,6)) */
#include "../../src/flare_tim_data.h"

/* ---- the harness stand-ins for the unity types sh1_fx_pass.c sees ---- */
/* (the w179 RawTexInfo pattern: only the members fx_pass dereferences;
 * ShEnv is NULL-checked only, Scene/CamPose never touched) */
typedef struct { int _; } ShEnv;
typedef struct { int _; } Scene;
typedef struct {
    const Scene *sc;
    const ShEnv *env;
    RenderOpts opts;
    int quantize, dither;
} Renderer;
typedef struct { int _; } CamPose;
/* g_userLightMode lives in sh1_env.c:760 in the unity TU (ahead of the
 * fx_pass include) — the harness carries the SAME static as the mode
 * seam (0 = the camera-anchored carrier stand-ins keep the V53 no-op;
 * 1 = the authored WORLD light runs the three-way law) */
static int g_userLightMode = 1;
/* the vcam chase-kill seam (declared in sh1_tvnoise.c:1427, defined in
 * sh1_vcam.c in the unity TU) — stubbed the w179 way */
int vcam_flare_chase_kill(void);
int vcam_flare_chase_kill(void) { return 0; }

#include "../../src/sh1_lens_flare.c"
#include "../../src/sh1_fx_pass.c"

static int g_fail = 0;
static long g_checks = 0;
#define CHECK(cond, msg) do { \
    g_checks++; \
    if (!(cond)) { printf("FAIL: %s\n", msg); g_fail = 1; } \
    else          { printf("ok  : %s\n", msg); } \
} while (0)

/* ---- the scene: 320x224 (engine-native: scale 1, scaleYQ 1.0) -------- */
#define FB_W 320
#define FB_H 224
/* the light: screen center, vz = 2048 Q8 = 8.00 m -> bucket 256 */
#define SCR_X 0
#define SCR_Y 0
#define VZ_Q8 2048
#define BKT (VZ_Q8 >> 3)                       /* 256 — lens_flare.c:329 */
#define QUADZ_PLAIN  ((float)((BKT + 1) * 8) / 256.0f)     /* 8.03125  m */
#define QUADZ_P7     ((float)((BKT + 8) * 8) / 256.0f)    /* 8.25     m */
#define GATE_DEPTH   ((float)((((VZ_Q8 + 2) >> 3) + 1) * 8) / 256.0f)
/* the probe pixel (FX_TO_PX/FX_TO_PY of (0,0) at 320x224) */
#define PROBE_X (SCR_X + 160)
#define PROBE_Y (SCR_Y + 112)

#define BG_R 16
#define BG_G 41
#define BG_B 66   /* the exact 5-bit expand5 form (2,5,8) — identity adds */

static Renderer g_R;
static CamPose g_cam;

static void fb_fill(Frame *fb, float z) {
    for (int i = 0; i < FB_W * FB_H; i++) {
        fb->rgb[(size_t)i * 3 + 0] = (uint8_t)BG_R;
        fb->rgb[(size_t)i * 3 + 1] = (uint8_t)BG_G;
        fb->rgb[(size_t)i * 3 + 2] = (uint8_t)BG_B;
        fb->z[i] = z;
    }
}
static void z_rows(Frame *fb, int y0, int y1, float z) {   /* [y0,y1) */
    for (int y = y0; y < y1 && y < FB_H; y++)
        for (int x = 0; x < FB_W; x++)
            fb->z[(size_t)y * FB_W + x] = z;
}
static void z_rect(Frame *fb, int x0, int y0, int x1, int y1, float z) {
    for (int y = y0; y <= y1 && y < FB_H; y++)
        for (int x = x0; x <= x1 && x < FB_W; x++)
            fb->z[(size_t)y * FB_W + x] = z;
}

static void flare_setup(int angXY, int angZ, int nr) {
    memset(&g_flaresys, 0, sizeof(g_flaresys));
    g_flaresys.syncDrawExecF = 1;      /* the draw-half gate (:175-179)  */
    g_flaresys.flareInhibit = 0;
    g_flaresys.scrLPos[0] = SCR_X;
    g_flaresys.scrLPos[1] = SCR_Y;
    g_flaresys.scrLPos[2] = VZ_Q8;     /* the engine's scr_l_pos->vz Q8 */
    g_flaresys.scrLAngXY = angXY;
    g_flaresys.scrLAngZ = angZ;        /* Q12 angle, [0,4096)           */
    g_flaresys.nowEffRate = nr;
    g_flaresys.tgtEffRate = nr;
    g_fxEasePending = 0;               /* freeze the rate (no easing)   */
}

static uint8_t *fb_rgb_dup(const Frame *fb) {
    uint8_t *d = (uint8_t *)malloc((size_t)FB_W * FB_H * 3);
    memcpy(d, fb->rgb, (size_t)FB_W * FB_H * 3);
    return d;
}

static int px_painted(const uint8_t *rgb, size_t pi) {
    return rgb[pi * 3 + 0] != (uint8_t)BG_R ||
           rgb[pi * 3 + 1] != (uint8_t)BG_G ||
           rgb[pi * 3 + 2] != (uint8_t)BG_B;
}

/* THE EXHAUSTIVE PER-PIXEL LAW (the nr == 0 / nr == 1 forms — every
 * rate-scaled sprite is an identity-zero add there): for EVERY pixel,
 *   occluded-run != bg  <=>  (visible-reference != bg  AND  z > quadZ)
 * and where the right side paints, the occluded pixel must be
 * BYTE-IDENTICAL to the reference (the additive blend arithmetic is
 * the visible branch's own — the same quads, only the OT target moved).
 * Returns the violation count; counts the painted/unpainted classes. */
static long law_check(const Frame *occ, const uint8_t *ref, const Frame *zfb,
                      float quadZ, long *nFarPaint, long *nNearDrop,
                      long *nFarClear) {
    long bad = 0;
    *nFarPaint = *nNearDrop = *nFarClear = 0;
    for (int y = 0; y < FB_H; y++)
        for (int x = 0; x < FB_W; x++) {
            size_t pi = (size_t)y * FB_W + x;
            int refP = px_painted(ref, pi);
            int occP = px_painted(occ->rgb, pi);
            int far = zfb->z[pi] > quadZ;
            if (refP && far) {
                (*nFarPaint)++;
                if (!occP) bad++;
                else if (occ->rgb[pi*3+0] != ref[pi*3+0] ||
                         occ->rgb[pi*3+1] != ref[pi*3+1] ||
                         occ->rgb[pi*3+2] != ref[pi*3+2]) bad++;
            } else {
                if (refP && !far) (*nNearDrop)++;
                else (*nFarClear)++;
                if (occP) bad++;
            }
        }
    return bad;
}

/* the VISIBLE-branch reference run for one (angXY, angZ, nr): all-far z
 * -> the probe sees the light -> front paint. */
static uint8_t *visible_reference(int angXY, int angZ, int nr) {
    Frame fb;
    frame_alloc(&fb, FB_W, FB_H);
    fb_fill(&fb, 1e30f);
    flare_setup(angXY, angZ, nr);
    fx_pass(&fb, &g_R, &g_cam);
    CHECK(g_flaresys.centerVisible == 1,
          "the reference run's probe reports the light VISIBLE "
          "(all-far fb->z at the probe pixel)");
    uint8_t *d = fb_rgb_dup(&fb);
    free(fb.rgb); free(fb.z);
    return d;
}

int main(void) {
    static const ShEnv env;
    static const Scene sc;
    memset(&g_R, 0, sizeof(g_R));
    g_R.env = &env;
    g_R.sc = &sc;
    g_R.opts.ps1 = 1;      /* the engine 15-bit + dither pipeline */
    g_R.opts.dither = 1;
    g_R.opts.linear = 0;
    g_R.dither = 1;
    g_userLightMode = 1;   /* the authored WORLD light (the W184 mode) */
    printf("== W184: the occluded lens-flare quads 1-2 — the three-way "
           "OT law (lens_flare.c:329/:343-354/:369-380) ==\n");

    /* G0: the Q12_ANGLE(90) constant + the +7 bucket arithmetic        */
    {
        CHECK(fx_q12_angle(90.0f) == 1024,
              "G0 Q12_ANGLE(90.0f) == 1024 ((90/360)*4096, the engine's "
              "truncating fixed_point.h:450-451 form)");
        CHECK(QUADZ_PLAIN == 8.03125f && QUADZ_P7 == 8.25f,
              "G0 the bucket far edges: plain 8*(256+1)/256 = 8.03125 m, "
              "+7 8*(256+8)/256 = 8.25 m (vz 2048 Q8 -> bucket 256)");
        CHECK(QUADZ_P7 - QUADZ_PLAIN == 7.0f * 8.0f / 256.0f,
              "G0 the +7 direction: the +7 bucket is EXACTLY 7 buckets "
              "FARTHER (0.21875 m = 56 Q8)");
    }

    /* G1 (i): VISIBLE center -> quads at FRONT, z-independent          */
    {
        uint8_t *refA = visible_reference(0, 1800, 0);
        long painted = 0;
        for (size_t pi = 0; pi < (size_t)FB_W * FB_H; pi++)
            if (px_painted(refA, pi)) painted++;
        CHECK(painted > 200,
              "G1 the visible reference paints the two core quads "
              "(>200 px of the ~39x39 center)");
        /* run B: everything NEARER than the light except a 5x5 disk at
         * the probe pixel — the front paint must not care              */
        Frame fb;
        frame_alloc(&fb, FB_W, FB_H);
        fb_fill(&fb, 0.5f);
        z_rect(&fb, PROBE_X - 2, PROBE_Y - 2, PROBE_X + 2, PROBE_Y + 2,
               1e30f);
        flare_setup(0, 1800, 0);
        fx_pass(&fb, &g_R, &g_cam);
        CHECK(g_flaresys.centerVisible == 1,
              "G1 the probe still sees the light through its far disk "
              "(visF=1 while the whole quad area is at 0.5 m)");
        CHECK(memcmp(fb.rgb, refA, (size_t)FB_W * FB_H * 3) == 0,
              "G1 (i) the visible-branch quads are byte-identical "
              "whether fb->z is near or far (front_ot never reads z — "
              "the pre-W184 behavior, dump/compare)");
        free(fb.rgb); free(fb.z);
        free(refA);
    }

    /* G2 (ii): OCCLUDED, ang_z = 1800 > 1024 — the plain bucket.        */
    /* z bands: F farther / E exactly-quadZ / N nearer / E2 quadZ+1e-4   */
    {
        uint8_t *ref = visible_reference(0, 1800, 0);
        Frame fb;
        frame_alloc(&fb, FB_W, FB_H);
        fb_fill(&fb, QUADZ_PLAIN - 0.5f);              /* N default      */
        z_rows(&fb, 0, 96, QUADZ_PLAIN + 0.5f);        /* F              */
        z_rows(&fb, 96, 104, QUADZ_PLAIN);             /* E: == quadZ    */
        z_rows(&fb, 113, 121, QUADZ_PLAIN + 1e-4f);    /* E2: just clear */
        z_rows(&fb, 121, FB_H, QUADZ_PLAIN + 0.5f);    /* F              */
        flare_setup(0, 1800, 0);
        fx_pass(&fb, &g_R, &g_cam);
        CHECK(g_flaresys.centerVisible == 0,
              "G2 the probe reports the light OCCLUDED (the N band's "
              "fb->z at the probe pixel is nearer than gateDepth)");
        long nFarPaint, nNearDrop, nFarClear;
        long bad = law_check(&fb, ref, &fb, QUADZ_PLAIN,
                             &nFarPaint, &nNearDrop, &nFarClear);
        char msg[256];
        snprintf(msg, sizeof(msg),
                 "G2 (ii) the exhaustive law: %ld px paint (byte-identical "
                 "to the visible reference), %ld covered px are dropped "
                 "(nearer-or-equal), 0 violations", nFarPaint, nNearDrop);
        CHECK(bad == 0, msg);
        CHECK(nFarPaint > 200 && nNearDrop > 200,
              "G2 (ii) BOTH per-pixel classes occur at scale (the "
                 "strictly-farther paints, the nearer-or-equal does not)");
        /* the equal-band and the just-clear band, explicitly            */
        long ePaint = 0, e2Paint = 0;
        for (int y = 96; y < 104; y++)
            for (int x = 0; x < FB_W; x++)
                if (px_painted(fb.rgb, (size_t)y * FB_W + x)) ePaint++;
        for (int y = 113; y < 121; y++)
            for (int x = 0; x < FB_W; x++)
                if (px_painted(fb.rgb, (size_t)y * FB_W + x)) e2Paint++;
        CHECK(ePaint == 0,
              "G2 (ii) fb->z == quadZ EXACTLY never paints (the equal "
              "class of nearer-or-equal; 0 px in the ==8.03125 band)");
        CHECK(e2Paint > 50,
              "G2 (ii) fb->z == quadZ + 1e-4 paints (the threshold sits "
              "EXACTLY at the bucket far edge 8*(256+1)/256)");
        free(fb.rgb); free(fb.z);
        free(ref);
    }

    /* G3 (iii): the ang_z split — 1024 -> +7 buckets, 1025 -> plain     */
    {
        /* ang_z = 1024 (== Q12_ANGLE(90): the engine's `else` branch)   */
        uint8_t *ref7 = visible_reference(0, 1024, 0);
        Frame fb;
        frame_alloc(&fb, FB_W, FB_H);
        fb_fill(&fb, 7.5f);                       /* nearer than all    */
        z_rows(&fb, 92, 102, 8.30f);              /* B: > QUADZ_P7      */
        z_rows(&fb, 102, 110, 8.06f);              /* A: in between      */
        z_rows(&fb, 115, 122, QUADZ_P7);          /* C: == QUADZ_P7      */
        z_rows(&fb, 122, 129, QUADZ_P7 + 1e-4f);   /* D: QUADZ_P7 + 1e-4  */
        flare_setup(0, 1024, 0);
        fx_pass(&fb, &g_R, &g_cam);
        CHECK(g_flaresys.centerVisible == 0,
              "G3 ang_z=1024: the probe reports OCCLUDED (the probe row "
              "sits in the 7.5 m band, under gateDepth)");
        long nFP, nND, nFC;
        long bad = law_check(&fb, ref7, &fb, QUADZ_P7, &nFP, &nND, &nFC);
        CHECK(bad == 0,
              "G3 (iii) ang_z = 1024 -> the +7-bucket z (8.25 m) is the "
              "paint threshold: the exhaustive law holds at QUADZ_P7");
        long aPaint = 0, cPaint = 0, dPaint = 0;
        for (int y = 102; y < 110; y++)
            for (int x = 0; x < FB_W; x++)
                if (px_painted(fb.rgb, (size_t)y * FB_W + x)) aPaint++;
        for (int y = 115; y < 122; y++)
            for (int x = 0; x < FB_W; x++)
                if (px_painted(fb.rgb, (size_t)y * FB_W + x)) cPaint++;
        for (int y = 122; y < 129; y++)
            for (int x = 0; x < FB_W; x++)
                if (px_painted(fb.rgb, (size_t)y * FB_W + x)) dPaint++;
        CHECK(aPaint == 0,
              "G3 (iii) the in-between band (8.06 m: above the PLAIN far "
              "edge 8.03125, below the +7 far edge 8.25) does NOT paint "
              "— the +7 z value is in force");
        CHECK(cPaint == 0 && dPaint > 50,
              "G3 (iii) the z VALUE pinned: fb->z == 8.25 exactly never "
              "paints, 8.25 + 1e-4 does (the threshold is the +7 bucket "
              "far edge 8*(256+7+1)/256 = 8.25 m)");
        free(fb.rgb); free(fb.z);
        free(ref7);

        /* ang_z = 1025 (> Q12_ANGLE(90): the plain depth_ot branch)      */
        uint8_t *refP = visible_reference(0, 1025, 0);
        frame_alloc(&fb, FB_W, FB_H);
        fb_fill(&fb, 7.5f);
        z_rows(&fb, 92, 102, 8.30f);
        z_rows(&fb, 102, 110, 8.06f);
        z_rows(&fb, 115, 122, QUADZ_P7);
        z_rows(&fb, 122, 129, QUADZ_P7 + 1e-4f);
        flare_setup(0, 1025, 0);
        fx_pass(&fb, &g_R, &g_cam);
        CHECK(g_flaresys.centerVisible == 0,
              "G3 ang_z=1025: the probe reports OCCLUDED (same field)");
        bad = law_check(&fb, refP, &fb, QUADZ_PLAIN, &nFP, &nND, &nFC);
        CHECK(bad == 0,
              "G3 (iii) ang_z = 1025 -> the PLAIN bucket z (8.03125 m) is "
              "the paint threshold: the exhaustive law holds at "
              "QUADZ_PLAIN");
        aPaint = 0;
        for (int y = 102; y < 110; y++)
            for (int x = 0; x < FB_W; x++)
                if (px_painted(fb.rgb, (size_t)y * FB_W + x)) aPaint++;
        CHECK(aPaint > 50,
              "G3 (iii) THE SPLIT: the same in-between band (8.06 m) NOW "
              "PAINTS at ang_z 1025 (the engine's strict `> "
              "Q12_ANGLE(90.0f)` at lens_flare.c:347/:373 — 1024 takes "
              "the +7 else, 1025 the plain depth_ot)");
        free(fb.rgb); free(fb.z);
        free(refP);
    }

    /* G4 (iv): the thin-pillar bleed                                     */
    {
        uint8_t *ref = visible_reference(0, 1800, 0);
        Frame fb;
        frame_alloc(&fb, FB_W, FB_H);
        fb_fill(&fb, QUADZ_PLAIN + 1.0f);            /* farther: paints  */
        z_rect(&fb, 154, 80, 166, 144, QUADZ_PLAIN - 1.0f);   /* pillar  */
        flare_setup(0, 1800, 0);
        fx_pass(&fb, &g_R, &g_cam);
        CHECK(g_flaresys.centerVisible == 0,
              "G4 the probe pixel is ON the pillar -> OCCLUDED");
        long nFP, nND, nFC;
        long bad = law_check(&fb, ref, &fb, QUADZ_PLAIN, &nFP, &nND, &nFC);
        CHECK(bad == 0,
              "G4 (iv) the exhaustive law holds around the pillar");
        long onPillar = 0, beside = 0;
        for (int y = 90; y <= 134; y++) {
            for (int x = 154; x <= 166; x++)
                if (px_painted(fb.rgb, (size_t)y * FB_W + x)) onPillar++;
            if (px_painted(fb.rgb, (size_t)y * FB_W + 153)) beside++;
            if (px_painted(fb.rgb, (size_t)y * FB_W + 167)) beside++;
        }
        char msg[256];
        snprintf(msg, sizeof(msg),
                 "G4 (iv) the bleed: 0 px paint ON the 13px pillar "
                 "(got %ld), the columns beside its edges paint "
                 "(%ld px at x=153/167)", onPillar, beside);
        CHECK(onPillar == 0 && beside > 20, msg);
        free(fb.rgb); free(fb.z);
        free(ref);
    }

    /* G5: nowRate 1 — the full front battery coexists with the law      */
    {
        uint8_t *ref = visible_reference(0, 1800, 1);
        Frame fb;
        frame_alloc(&fb, FB_W, FB_H);
        fb_fill(&fb, QUADZ_PLAIN - 0.5f);
        z_rows(&fb, 0, 96, QUADZ_PLAIN + 0.5f);
        z_rows(&fb, 96, 104, QUADZ_PLAIN);
        z_rows(&fb, 113, 121, QUADZ_PLAIN + 1e-4f);
        z_rows(&fb, 121, FB_H, QUADZ_PLAIN + 0.5f);
        flare_setup(0, 1800, 1);
        fx_pass(&fb, &g_R, &g_cam);
        CHECK(g_flaresys.centerVisible == 0,
              "G5 nowRate=1: the probe reports OCCLUDED");
        long nFP, nND, nFC;
        long bad = law_check(&fb, ref, &fb, QUADZ_PLAIN, &nFP, &nND, &nFC);
        CHECK(bad == 0,
              "G5 the occluded quads' law holds while the FULL front "
              "battery runs (ghost3 + quad3 + the 16 streaks + the 2 "
              "ghosts — all identity-zero adds at rate 1; the depth "
              "quads' geometry is the rate-0 form: grey 30, half 22)");
        free(fb.rgb); free(fb.z);
        free(ref);
    }

    /* G6: nowRate 4096 — the rate-scaled occluded quads                  */
    {
        uint8_t *ref = visible_reference(0, 1800, 4096);
        Frame fb;
        frame_alloc(&fb, FB_W, FB_H);
        fb_fill(&fb, QUADZ_PLAIN - 0.5f);
        z_rows(&fb, 0, 96, QUADZ_PLAIN + 0.5f);       /* farther          */
        z_rows(&fb, 113, 121, QUADZ_PLAIN + 1e-4f);
        z_rows(&fb, 121, FB_H, QUADZ_PLAIN + 0.5f);
        flare_setup(0, 1800, 4096);
        fx_pass(&fb, &g_R, &g_cam);
        CHECK(g_flaresys.centerVisible == 0,
              "G6 nowRate=4096: the probe reports OCCLUDED");
        /* farther-band pixels: painted, and the +7/ghost3 order caveat —
         * no byte-compare vs the visible reference (the engine's own
         * occluded layering puts ghost3's ABR-2 subtract ON TOP of the
         * depth quads — W138-C's order-sensitive class, lens_flare.c:
         * :351-353 vs :494). What MUST hold: the nearer pixels lose the
         * quads (occ <= ref per channel, strictly somewhere) and the
         * farther pixels carry the quads' contribution (occ >= the
         * no-quads nr=1 baseline... asserted via != bg here).           */
        long farPaint = 0, nearLtRef = 0;
        for (int y = 0; y < FB_H; y++)
            for (int x = 0; x < FB_W; x++) {
                size_t pi = (size_t)y * FB_W + x;
                int far = fb.z[pi] > QUADZ_PLAIN;
                int occP = px_painted(fb.rgb, pi);
                int refP = px_painted(ref, pi);
                if (far && occP) farPaint++;
                if (!far && refP && occP &&
                    (fb.rgb[pi*3+0] < ref[pi*3+0] ||
                     fb.rgb[pi*3+1] < ref[pi*3+1] ||
                     fb.rgb[pi*3+2] < ref[pi*3+2])) nearLtRef++;
            }
        CHECK(farPaint > 200,
              "G6 the rate-scaled occluded quads paint on the farther "
              "band (grey ((4096+12288)>>2)*40/4096 = 40, half 30 — the "
              "engine's rate law, lens_flare.c:338/:341)");
        CHECK(nearLtRef > 50,
              "G6 the nearer band drops the quads (strictly darker than "
              "the visible reference somewhere — the additive "
              "contribution removed)");
        free(fb.rgb); free(fb.z);
        free(ref);
    }

    /* G7: the camera-anchored model (mode 0) keeps the V53 no-op        */
    {
        Frame fb;
        frame_alloc(&fb, FB_W, FB_H);
        fb_fill(&fb, QUADZ_PLAIN - 0.5f);   /* everything nearer         */
        g_userLightMode = 0;                /* the carrier-stand-in mode */
        flare_setup(0, 1800, 0);
        fx_pass(&fb, &g_R, &g_cam);
        CHECK(g_flaresys.centerVisible == 0,
              "G7 mode 0: the probe reports OCCLUDED (the branch IS "
              "reached — the mode gate, not distance, keeps the carrier "
              "models out)");
        long painted = 0;
        for (size_t pi = 0; pi < (size_t)FB_W * FB_H; pi++)
            if (px_painted(fb.rgb, pi)) painted++;
        CHECK(painted == 0,
              "G7 the camera-anchored carrier stand-in draws NOTHING in "
              "the occluded branch (the V53 no-op — Harry's own body "
              "always covers the engine's quads in-game; the default-"
              "path E2E md5-identity contract)");
        g_userLightMode = 1;
        free(fb.rgb); free(fb.z);
    }

    printf("w184 occluded-flare harness: %ld checks, %s\n", g_checks,
           g_fail ? "FAIL" : "ALL PASS");
    return g_fail;
}
