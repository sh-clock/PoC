/* ==================================================================== */
/* w182_quad_diag_harness.c — the W182 (#823) quad-split diagonal law.  */
/*                                                                      */
/* Compiles the REAL src/sh1_raster.c (the w128_d3_clipharness.c unity  */
/* pattern) and drives the emission-contract quad pair — tri1 =         */
/* (v0,v2,v1) + tri2 = (v2,v3,v1) — through raster_tri with the W182   */
/* diagonal rules (DIAG_A_INCL on tri1, DIAG_B_EXCL on tri2, the       */
/* consumer's own pass at sh1_water.c's mesh draw loop) and asserts:   */
/*                                                                      */
/*  TEST 0 (the discriminator — the OLD law cracks): the same pair     */
/*    drawn with DIAG_OFF (the pure top-left rule, the pre-W182 law)   */
/*    leaves the quad's shared-VERTEX pixel UNCOVERED — the (26,86)    */
/*    class measured on THRF9FD t=5 (both halves' w0-edges right       */
/*    there: the corner fell through to the behind-quad — value 33     */
/*    instead of the quad's own 107; the W182 trace).                  */
/*                                                                      */
/*  TEST 1 (the crack filled): the SAME pair with the diag rules        */
/*    covers that vertex pixel exactly once.                           */
/*                                                                      */
/*  TEST 2 (no double-draw — the additive-water law): a plain convex    */
/*    quad (the water-sheet class) — every covered pixel carries the   */
/*    SINGLE additive blend B+F, never B+2F: the two halves never      */
/*    both draw one pixel.  (The GPU's single-primitive GT4: one span  */
/*    walk, the interior diagonal subject to no edge rule.)           */
/*                                                                      */
/* Build:  cc -O2 -std=c99 -Wall -Wextra -o /tmp/w182qd tools/tests/w182_quad_diag_harness.c -lm */
/* Run:    /tmp/w182qd                                                  */
/* Exit:   0 = all laws hold; non-zero + a FAIL line = a divergence.   */
/* ==================================================================== */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>

/* clampi lives in sh1_platform.c (static, first in the unity TU); the
 * harness provides the same definition ahead of the raster include.  */
static int clampi(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }

/* RawTexInfo is defined in sh1_scene.c ahead of sh1_raster.c in the
 * unity TU (fog_poc.c include order); the harness carries the same
 * typedef so the raster TU compiles standalone (rt is never used —
 * every call passes NULL = the RGBA8 blob path).                      */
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
void sh1_vcam_change_projection_value(int flag);

#include "../../src/sh1_raster.c"

void sh1_mapmsg_draw_fb(int w, int h, unsigned char *rgb) {
    (void)w; (void)h; (void)rgb;
}
/* the vcam seam (sh1_raster.c:1927, the cutscene-border path — the
 * harness never arms it; the stub satisfies the standalone link)     */
void sh1_vcam_change_projection_value(int flag) { (void)flag; }

static int g_fail = 0;
#define CHECK(cond, msg) do { \
    if (!(cond)) { printf("FAIL: %s\n", msg); g_fail = 1; } \
    else          { printf("ok  : %s\n", msg); } \
} while (0)

/* a 2x2 RGBA8 texture: every texel the constant F (no 0x0000 holes —
 * coverage is pure geometry; the additive blend arithmetic is the
 * exactly-once detector)                                          */
static uint8_t g_tex[2 * 2 * 4];

static RVert mkvert(float sx, float sy) {
    RVert v;
    memset(&v, 0, sizeof(v));
    v.sx = sx; v.sy = sy; v.z = 2.0f;
    v.u = 0.25f; v.v = 0.25f;
    v.vcol[0] = v.vcol[1] = v.vcol[2] = 128;   /* the UNITY modulate:
                                                  * ((T5*128)>>4) == T5 */
    v.ocol[0] = v.ocol[1] = v.ocol[2] = 0;
    return v;
}

static void fb_clear(Frame *fb) {
    for (size_t i = 0; i < (size_t)fb->w * fb->h; i++) {
        fb->rgb[i * 3 + 0] = 9; fb->rgb[i * 3 + 1] = 9; fb->rgb[i * 3 + 2] = 9;
        fb->z[i] = 1e30f;
    }
}

static RenderOpts g_opts = { 1, 0, 0 };   /* ps1 on, no dither (exact arithmetic) */

/* the mesh draw loop's own call form (sh1_water.c): tri1 = (v0,v2,v1)
 * with DIAG_A_INCL, tri2 = (v2,v3,v1) with DIAG_B_EXCL — rt = NULL
 * (the RGBA8 blob), zSlab per-pixel (the 2D fx classes' legacy form:
 * quadSlab < 0).  diagRule lets TEST 0 pass DIAG_OFF (the old law).   */
static void draw_quad(Frame *fb, RVert v0, RVert v2, RVert v1, RVert v3,
                      int diag1, int diag2) {
    raster_tri(fb, &v0, &v2, &v1, g_tex, 2, 2, NULL, RP_ADD_TEX,
               &g_opts, g_opts.ps1, 0, 1.0f, 1.0f, -1.0f, diag1);
    raster_tri(fb, &v2, &v3, &v1, g_tex, 2, 2, NULL, RP_ADD_TEX,
               &g_opts, g_opts.ps1, 0, 1.0f, 1.0f, -1.0f, diag2);
}

/* the additive single blend at a covered pixel: B + F per channel
 * (5-bit ABR-1: min(31, B5+F5), then the 8-bit expansion) — the exact
 * value a ONCE-drawn pixel carries (a twice-drawn pixel shows
 * B + 2F's 5-bit value; distinct while B5+2*F5 <= 31).               */
/* coverage is COLOR-based (the semi-transparent passes write no z —
 * raster_tri's z write at :1319 is RP_OPAQUE/MASK only; the covered
 * pixel is the one whose rgb left the 9,9,9 base).                    */
static int px_covered(const Frame *fb, int x, int y) {
    return fb->rgb[((size_t)y * fb->w + x) * 3 + 0] != 9;
}

/* B = 9 (5-bit 1); texel F5 = 5 (RGB 40, the unity modulate): the
 * single additive blend dst5 = B5+F5 = 6 -> 6<<3|6>>2 = 49; a double
 * draw = 1+5+5 = 11 -> 89 (distinct while B5+2*F5 <= 31).            */
static int px_is_single(const Frame *fb, int x, int y) {
    return fb->rgb[((size_t)y * fb->w + x) * 3 + 0] == 49;
}
static int px_is_double(const Frame *fb, int x, int y) {
    return fb->rgb[((size_t)y * fb->w + x) * 3 + 0] == 89;
}

int main(void) {
    /* every texel RGB = 40 (5-bit 5), alpha = 127 = STP SET (the
     * converter's blend class — the ta>=128 branch above would write
     * STP-CLEAR texels OPAQUE; 127 takes the true additive path,
     * raster_tri's :1385 branch).  The blend arithmetic is the
     * exactly-once detector: single B5+F5, double B5+2F5.            */
    for (int i = 0; i < 4; i++) {
        g_tex[i * 4 + 0] = 40; g_tex[i * 4 + 1] = 40;
        g_tex[i * 4 + 2] = 40; g_tex[i * 4 + 3] = 127;
    }
    Frame fb;
    frame_alloc(&fb, 320, 224);
    printf("== W182 (#823) quad-split diagonal-law harness "
           "(raster_tri, src/sh1_raster.c) ==\n");

    /* TEST 0+1 — THE CORNER CRACK: the measured THRF9FD quad
     * (v0,v2,v1,v3) = (26,111),(51,112),(26,86),(51,91): the pixel
     * (26,86) is the shared v1 vertex — both halves' w0-edges (the
     * diagonal v1->v2 and the outline v1->v3) classify RIGHT there, so
     * the pure top-left law dropped BOTH halves at that pixel.        */
    {
        RVert v0 = mkvert(26, 111), v2 = mkvert(51, 112),
              v1 = mkvert(26, 86),  v3 = mkvert(51, 91);
        fb_clear(&fb);
        draw_quad(&fb, v0, v2, v1, v3, DIAG_OFF, DIAG_OFF);
        CHECK(!px_covered(&fb, 26, 86), "TEST 0: DIAG_OFF (the old law) cracks at the shared vertex (26,86) — the discriminator");
        fb_clear(&fb);
        draw_quad(&fb, v0, v2, v1, v3, DIAG_A_INCL, DIAG_B_EXCL);
        CHECK(px_covered(&fb, 26, 86), "TEST 1a: the diag pair covers the shared vertex (26,86)");
        CHECK(px_is_single(&fb, 26, 86), "TEST 1b: the vertex pixel is drawn EXACTLY once (the single additive blend)");
    }

    /* TEST 2 — NO DOUBLE-DRAW: the plain convex quad (the water-sheet
     * class) — every covered pixel carries the single blend. */
    {
        RVert v0 = mkvert(20, 50), v2 = mkvert(60, 50),
              v1 = mkvert(20, 80), v3 = mkvert(60, 80);
        fb_clear(&fb);
        draw_quad(&fb, v0, v2, v1, v3, DIAG_A_INCL, DIAG_B_EXCL);
        long cov = 0, single = 0, dbl = 0, other = 0;
        for (int y = 50; y <= 80; y++)
            for (int x = 20; x <= 60; x++) {
                if (!px_covered(&fb, x, y)) continue;
                cov++;
                if (px_is_single(&fb, x, y)) single++;
                else if (px_is_double(&fb, x, y)) dbl++;
                else other++;
            }
        printf("     quad coverage: %ld px, single-blend %ld, double %ld, other %ld\n",
               cov, single, dbl, other);
        CHECK(dbl == 0 && other == 0, "TEST 2: every covered pixel is the SINGLE additive blend (no double-draw anywhere, diagonal included)");
        CHECK(cov > 0 && single == cov, "TEST 2b: the quad actually rasterized (coverage>0, all single)");
    }

    free(fb.rgb); free(fb.z);
    printf(g_fail ? "== W182 quad-diag harness: FAIL ==\n"
                   : "== W182 quad-diag harness: ALL PASS ==\n");
    return g_fail;
}
