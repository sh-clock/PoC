/* ==================================================================== */
/* W179 — THE CHARA SEMI-TRANSPARENCY BLEND-PASS GATE.                    */
/*                                                                      */
/* Proves, on the PoC's own raster TU (src/sh1_raster.c #included        */
/* directly — the w128_d3_clipharness.c / w130_fog_g4_blend_gate.c       */
/* pattern), the FOUR W179 chara pass classes of the pass-select law     */
/* (sh1_water.c render_frame) against the GPU's own blend formulas       */
/* (swanstation gpu_sw_backend.cpp, transcribed verbatim):              */
/*                                                                      */
/* THE ENGINE LAW (the decomp, read in full):                            */
/*   WorldGfx_CharaModelTransparentSet(charaId, true)                    */
/*   (draw.c:1034-1070) = Lm_TransparentPrimSet flips EVERY prim's       */
/*   isTransparent bit (materials.c:18-37 — the ABE word at              */
/*   bodyprog_80056D8C.c:1968/:2027 (((flags >> 15) * 2) | 0x34))        */
/*   + the ALL-256-ENTRY CLUT STP rewrite `data[i] |= 1 << 15`           */
/*   (draw.c:1054-1065): every non-0x0000 texel becomes the blend       */
/*   class — an STP-CLEAR-decoded texel (alpha 255) BLENDS too.          */
/*   => RP_ADD_TEX_STP / RP_AVG_TEX_STP: every ta > 0 texel blends,      */
/*      ta == 0 stays the hole (the 0x0000 never-drawn law).            */
/*   The ABR rides CHARA_FILE_INFOS materialBlendMode % 4 (draw.c:      */
/*   1238): 1 Additive = min(31, B5+F5) (blargg BackgroundPlus-         */
/*   Foreground, gpu_sw_backend.cpp:170-178), 0 Average =               */
/*   (F5+B5-((F5^B5)&1))>>1 (HalfBackgroundPlusHalfForeground,          */
/*   gpu_sw_backend.cpp:163-167), through the dither LUT first          */
/*   (ShadePixel :69-70/:136-139).                                      */
/*   The FILE-SHIPPED class (a material whose ILM prims already carry   */
/*   the STP bit + a STP-set CLUT — GhostChildAlessa's TAR: 467/467      */
/*   prims, 154/160 CLUT entries) keeps the PER-TEXEL gate              */
/*   (swanstation gpu_sw_backend.cpp:154-157: the texel's own STP bit   */
/*   decides blend vs opaque — alpha 127 blends, alpha 255 draws         */
/*   opaque): RP_ADD_TEX / RP_AVG_TEX.                                   */
/*                                                                      */
/* THE CASES (a 16x16 RGBA8 sheet, alpha by column band):                */
/*   band A (x < 4):      alpha 0   — the 0x0000 hole                   */
/*   band B (4 <= x < 8): alpha 127 — an STP-SET entry decode            */
/*   band C (x >= 8):     alpha 255 — an STP-CLEAR entry decode (the     */
/*                        class TransparentSet(true) must FORCE to       */
/*                        blend — DARIA's whole texture is this class,  */
/*                        0/176 STP-set CLUT entries, the V2 census)     */
/* ==================================================================== */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>

/* clampi lives in sh1_platform.c (static, first in the unity TU); the
 * harness provides the same definition ahead of the raster include
 * (the w130_fog_g4_blend_gate.c pattern). */
static int clampi(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }

/* RawTexInfo is defined in sh1_scene.c:17-26 ahead of sh1_raster.c in
 * the unity TU (fog_poc.c include order); the harness carries the same
 * typedef so the raster TU compiles standalone. */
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

/* the raster TU's own externs (stubbed the w130 gate way) */
void sh1_mapmsg_draw_fb(int w, int h, unsigned char *rgb) {
    (void)w; (void)h; (void)rgb;
}
void sh1_vcam_change_projection_value(int32_t v) { (void)v; }

#include "../../src/sh1_raster.c"

static int g_fail = 0;
static long g_checks = 0;
#define CHECK(cond, msg) do { \
    g_checks++; \
    if (!(cond)) { printf("FAIL: %s\n", msg); g_fail = 1; } \
    else          { printf("ok  : %s\n", msg); } \
} while (0)

/* swanstation ComputeDitherLUT (gpu_sw_backend.cpp:60-77) */
static const int32_t SW_DITHER_MATRIX[4][4] = {
    {-4, +0, -3, +1},
    {+2, -2, +3, -1},
    {-3, +1, -4, +0},
    {+3, -1, +2, -2},
};
static uint8_t sw_lut[4][4][512];
static void sw_lut_init(void) {
    for (uint32_t i = 0; i < 4; i++)
        for (uint32_t j = 0; j < 4; j++)
            for (uint32_t value = 0; value < 512; value++) {
                const int32_t d = ((int32_t)value + SW_DITHER_MATRIX[i][j]) >> 3;
                sw_lut[i][j][value] =
                    (uint8_t)((d < 0) ? 0 : ((d > 31) ? 31 : d));
            }
}
static int expand5(int v) { return (v << 3) | (v >> 2); }

/* the sheet: 16x16 RGBA8; texel colour fixed (r,g,b) = (40, 80, 120)
 * 8-bit — dark enough that min(31, B5+F5) never saturates on our
 * background; vcol 128 = the identity modulation ((t8>>3)*128)>>4 == t8 */
#define QW 16
#define TEX8_R 40
#define TEX8_G 80
#define TEX8_B 120
#define VCOL8 128
/* the background: a mid 5-bit grey-blue (12, 10, 8) */
#define BG5_R 12
#define BG5_G 10
#define BG5_B 8

static uint8_t g_blob[QW * QW * 4];

static int alpha_of(int x) {
    if (x < 4) return 0;      /* the hole band    */
    if (x < 8) return 127;    /* the STP-set band */
    return 255;               /* the STP-clear band */
}

static void sheet_init(void) {
    for (int y = 0; y < QW; y++)
        for (int x = 0; x < QW; x++) {
            uint8_t *p = g_blob + ((size_t)y * QW + x) * 4;
            p[0] = (uint8_t)TEX8_R;
            p[1] = (uint8_t)TEX8_G;
            p[2] = (uint8_t)TEX8_B;
            p[3] = (uint8_t)alpha_of(x);
        }
}

static RVert mkvert(float sx, float sy, float u, float v) {
    RVert r;
    memset(&r, 0, sizeof(r));
    r.sx = sx; r.sy = sy; r.z = 8.0f;
    r.u = u;  r.v = v;
    r.vcol[0] = r.vcol[1] = r.vcol[2] = VCOL8;
    r.ocol[0] = r.ocol[1] = r.ocol[2] = 0;   /* NO veil: the bare blend */
    return r;
}

static RenderOpts g_opts = { 1, 1, 0 };   /* ps1 + dither, affine UV */

static void fb_bg(Frame *fb) {
    for (size_t i = 0; i < (size_t)fb->w * fb->h; i++) {
        fb->rgb[i * 3 + 0] = (uint8_t)expand5(BG5_R);
        fb->rgb[i * 3 + 1] = (uint8_t)expand5(BG5_G);
        fb->rgb[i * 3 + 2] = (uint8_t)expand5(BG5_B);
        fb->z[i] = 1e30f;
    }
}

static void draw_quad(Frame *fb, PassMode pass) {
    RVert v0 = mkvert(0, 0, 0, 0);
    RVert v1 = mkvert(QW - 1, 0, (QW - 1) / 16.0f, 0);
    RVert v2 = mkvert(0, QW - 1, 0, (QW - 1) / 16.0f);
    RVert v3 = mkvert(QW - 1, QW - 1, (QW - 1) / 16.0f, (QW - 1) / 16.0f);
    float slab = 8.0f;
    /* W183: #883's raster_tri signature grew the diagRule param — the
     * quad-split diagonal coverage law (the W182 #823 fix) — but this
     * harness was never updated: it has not COMPILED on main since
     * e57a048 merged (the pre-existing break found by the W183 battery;
     * the same class as #852's dms_dump_harness seam).
     * W188 (RND1) AMENDMENT: the quad's two halves must ride the v11
     * EMISSION-CONTRACT order the engine walk itself submits — tri1 =
     * (v0,v2,v1), tri2 = (v2,v3,v1) (the W182 note at sh1_raster.c:
     * 604-625; sh1_water.c's walk feeds exactly this pair).  The
     * original repair's (v0,v1,v2)+(v2,v1,v3) form mislabeled tri2:
     * for the (v2,v1,v3) ordering the shared v1-v2 diagonal is the
     * edge opposite the call-order vertex v3 (the w2 edge), so
     * DIAG_B_EXCL (which rejects w1 in the unswapped form — the v2-v3
     * OUTER edge there) excluded the WRONG edge and the on-diagonal
     * pixels DOUBLE-DREW (62 px on a 64x64 quad, measured; the blend
     * checks skip the diagonal, so the 5 checks never saw it).  In the
     * engine's own (v2,v3,v1) order the diagonal is the edge opposite
     * v3 = w1 — DIAG_B_EXCL's own contract — and the coverage is
     * exactly-once (the w182_quad_diag_harness's 0-double law).       */
    raster_tri(fb, &v0, &v2, &v1, g_blob, QW, QW, NULL, pass,
               &g_opts, 1, 1, 1.0f, 1.0f, slab, DIAG_A_INCL);
    raster_tri(fb, &v2, &v3, &v1, g_blob, QW, QW, NULL, pass,
               &g_opts, 1, 1, 1.0f, 1.0f, slab, DIAG_B_EXCL);
}

/* the expected 5-bit foreground: the texel through the dither LUT
 * (ShadePixel's textured form, gpu_sw_backend.cpp:136-139) */
static void fg5(int x, int y, int f[3]) {
    f[0] = sw_lut[y & 3][x & 3][TEX8_R];
    f[1] = sw_lut[y & 3][x & 3][TEX8_G];
    f[2] = sw_lut[y & 3][x & 3][TEX8_B];
}

/* one covered pixel's expectation for a blend (mode 1 add / 0 average)
 * or the opaque write; hole = the background unchanged */
static void expect(int x, int y, int blend, int abr, int out[3]) {
    int f[3];
    fg5(x, y, f);
    int b[3] = { BG5_R, BG5_G, BG5_B };
    for (int c = 0; c < 3; c++) {
        if (!blend) {
            out[c] = expand5(f[c]);   /* the opaque punch-through write */
        } else if (abr == 1) {
            int s = b[c] + f[c]; if (s > 31) s = 31;
            out[c] = expand5(s);
        } else {   /* abr 0: HalfBackgroundPlusHalfForeground */
            out[c] = expand5((f[c] + b[c] - ((f[c] ^ b[c]) & 1)) >> 1);
        }
    }
}

/* run one pass; check every interior pixel against the band law:
 * band A hole / band B per the pass / band C per the pass */
static void run_case(const char *name, PassMode pass,
                     int bandB_blend, int bandB_abr,
                     int bandC_blend, int bandC_abr) {
    Frame fb;
    frame_alloc(&fb, QW + 8, QW + 8);
    fb_bg(&fb);
    draw_quad(&fb, pass);
    long bad = 0, nHole = 0, nB = 0, nC = 0;
    for (int y = 1; y <= QW - 2; y++)
        for (int x = 1; x <= QW - 2; x++) {
            if (x + y == QW - 1) continue;   /* the shared diagonal */
            const uint8_t *px = fb.rgb + ((size_t)y * fb.w + x) * 3;
            int a = alpha_of(x);
            int exp[3];
            if (a == 0) {
                nHole++;
                if (px[0] != (uint8_t)expand5(BG5_R) ||
                    px[1] != (uint8_t)expand5(BG5_G) ||
                    px[2] != (uint8_t)expand5(BG5_B)) bad++;
            } else if (a == 127) {
                nB++;
                expect(x, y, bandB_blend, bandB_abr, exp);
                if (px[0] != exp[0] || px[1] != exp[1] || px[2] != exp[2])
                    { bad++;
                      if (bad < 4) printf("     %s B(%d,%d): got "
                          "(%d,%d,%d) want (%d,%d,%d)\n", name, x, y,
                          px[0], px[1], px[2], exp[0], exp[1], exp[2]); }
            } else {
                nC++;
                expect(x, y, bandC_blend, bandC_abr, exp);
                if (px[0] != exp[0] || px[1] != exp[1] || px[2] != exp[2])
                    { bad++;
                      if (bad < 4) printf("     %s C(%d,%d): got "
                          "(%d,%d,%d) want (%d,%d,%d)\n", name, x, y,
                          px[0], px[1], px[2], exp[0], exp[1], exp[2]); }
            }
        }
    char msg[256];
    snprintf(msg, sizeof(msg),
             "%s: hole x %ld untouched; STP-set x %ld %s; STP-clear x "
             "%ld %s (%ld bad)", name, nHole, nB,
             bandB_blend ? (bandB_abr == 1 ? "ADD-blends" : "AVG-blends")
                         : "opaque",
             nC, bandC_blend ? (bandC_abr == 1 ? "ADD-blends" : "AVG-blends")
                              : "opaque",
             bad);
    CHECK(bad == 0, msg);
    free(fb.rgb);
    free(fb.z);
}

int main(void) {
    sw_lut_init();
    sheet_init();
    printf("== W179: the chara semi-transparency blend-pass gate "
           "(raster_tri vs gpu_sw_backend.cpp) ==\n");

    /* G1: blargg ABR-0 == (F5+B5-((F5^B5)&1))>>1 for all 1024 pairs —
     * HalfBackgroundPlusHalfForeground, gpu_sw_backend.cpp:163-167 */
    {
        long bad = 0;
        for (int b = 0; b < 32; b++)
            for (int f = 0; f < 32; f++) {
                int avg = (f + b - ((f ^ b) & 1)) >> 1;
                int lo = (f + b) >> 1, hi = ((f + b) + 1) >> 1;
                if (avg < lo || avg > hi) bad++;
                if (avg != lo && avg != hi) bad++;
            }
        CHECK(bad == 0, "G1 blargg HalfBackgroundPlusHalfForeground is "
              "always floor or ceil of the plain average (all 1024 pairs)");
    }

    /* G2: THE FORCED TRANSPARENT SET (TransparentSet(true) + ABR-1 —
     * the HALLWAY law): the STP-CLEAR-decoded texel (alpha 255) BLENDS
     * — the all-256-entry CLUT rewrite force-classes every non-hole
     * texel (draw.c:1054-1065). RP_ADD_TEX_STP. */
    run_case("G2 RP_ADD_TEX_STP (TransparentSet(true), ABR-1 Additive)",
             RP_ADD_TEX_STP, 1, 1, 1, 1);

    /* G3: THE FILE-SHIPPED CLASS (per-texel STP gate — the TAR/BAR/MAR
     * materials): STP-set (127) blends, STP-clear (255) draws OPAQUE —
     * swanstation gpu_sw_backend.cpp:154-157. RP_ADD_TEX. */
    run_case("G3 RP_ADD_TEX (file-shipped stp=1, ABR-1 Additive)",
             RP_ADD_TEX, 1, 1, 0, 0);

    /* G4: THE ONE ABR-0 FORCED AVERAGE (the MaterialSet(0) call — LAST4
     * case 19, map7_s03_3.c:6762, after :6761's TransparentSet(true)):
     * every non-hole texel averages, incl. the alpha-255 band. */
    run_case("G4 RP_AVG_TEX_STP (TransparentSet(true) + MaterialSet(0))",
             RP_AVG_TEX_STP, 1, 0, 1, 0);

    /* G5: the FILE-SHIPPED ABR-0 class (MAR: stp=1 + Average): the
     * per-texel gate stands — 127 averages, 255 opaque. */
    run_case("G5 RP_AVG_TEX (file-shipped stp=1, ABR-0 Average)",
             RP_AVG_TEX, 1, 0, 0, 0);

    printf("w179 blend-pass harness: %ld checks, %s\n", g_checks,
           g_fail ? "FAIL" : "ALL PASS");
    return g_fail;
}
