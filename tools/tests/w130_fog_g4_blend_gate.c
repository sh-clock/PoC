/* ==================================================================== */
/* W130 — THE FOG G4 BLEND GATE (the owner's law 3 verification).       */
/*                                                                      */
/* "the semi-transparency STP-hole fog law — the decomp's fog quad     */
/*  rendering (G4 polys with STP on) blended over texture holes;        */
/*  swanstation (GPL) has the exact STP/blend semantics" — this        */
/*  harness proves the PoC raster's fog-G4 veil composite against      */
/*  swanstation's OWN blend formulas, transcribed verbatim, on a       */
/*  concrete blend case driven through the REAL raster_tri path         */
/*  (src/sh1_raster.c #included directly — the w128_d3_clipharness.c    */
/*  pattern).                                                           */
/*                                                                      */
/* THE ENGINE LAW (the decomp, read in full):                            */
/*  Gfx_MeshDraw's STP branch (bodyprog_80056D8C.c:1153-1166, the      */
/*  enum-0 twin :851-869) emits per fogged quad the OT ladder          */
/*    addPrim [ prio(0,0) ; veil G4 semi-trans ; prio(1,1) ; GT4 ]      */
/*  which GsDrawOt executes in reverse (addPrim head insertion,        */
/*  libgpu.h:247 addPrim = setaddr(p, getaddr(ot)), setaddr(ot, p)):    */
/*    1. the textured GT4 (ST CLEAR = opaque) writes its texels;        */
/*    2. SetPriority(1,1) = GP0 0xE6 param 3 (check-mask ON +           */
/*       force-set ON — swanstation gpu_commands.cpp:316-325:           */
/*       param&0x03 -> GPUSTAT bits 12/11);                             */
/*    3. the fog G4 — UNTEXTURED semi-trans at the standing draw mode   */
/*       (SetDrawMode(...,dtd=1,tpage 32) = ABR-1 BackgroundPlus-       */
/*       Foreground + DITHER ON, bodyprog_80055028.c:164-165) —        */
/*       blends OVER the GT4's just-written texels;                     */
/*    4. SetPriority(0,0) resets the mask for the next quad.            */
/*  The fog WALL (WorldGfx_2dEffectsDraw bodyprog_80055028.c:134-165)   */
/*  paints the full-screen fog-colored G4 at the farthest bucket with   */
/*  SetPriority(0,1) = force-set ON — MARKING (VRAM bit 15) every      */
/*  background pixel. The veil's CHECK-MASK therefore skips the marked  */
/*  wall under every 0x0000 hole (the W104b tree-white-halo law: the    */
/*  hole takes NOTHING), and a 0x0000 texel is itself never drawn       */
/*  (swanstation gpu_sw_backend.cpp:124 `texture_color.bits == 0 ->     */
/*  return`).                                                           */
/*                                                                      */
/* THE SWANSTATION FORMULAS (transcribed verbatim, cited per line):      */
/*  DITHER LUT   gpu_sw_backend.cpp:60-77 + gpu_types.h:207-210        */
/*  veil color   :144-150 (untextured: lut[color_r]<<0 | <<5 | <<10     */
/*                | 0x8000)                                             */
/*  always-blend :156 (`color.bits & 0x8000 || !texture_enable`)        */
/*  ABR-1 add    :170-178 (blargg's BackgroundPlusForeground)            */
/*  mask check   :212-216 (`bg_color.bits & mask_and != 0 -> return`;    */
/*                SetPixel(... | mask_or))                              */
/*                                                                      */
/* CHECKS:                                                              */
/*  G0  the 5-bit expansion law: expand(v)>>3 == v (the fb readback of  */
/*      a 15-bit channel is lossless — raster.c:1321's own note).       */
/*  G1  the dither LUT parity: swanstation's ComputeDitherLUT == the    */
/*      raster's quantize8()+>>3 for ALL 512 LUT values x 16 positions  */
/*      (the modulated product space included).                         */
/*  G2  blargg's ABR-1 == the per-channel saturating min(31, B5+F5)     */
/*      for ALL 32x32 channel pairs, every channel slot of the packed   */
/*      15-bit word.                                                    */
/*  G3  THE FOG G4 BLEND CASE (the owner's demand): a 16x16 _STP-class  */
/*      quad (RP_MASK_TEX, the THRF9FD THR0004F_pal14_STP material      */
/*      class) over the marked fog wall, veil = the THR preset fogColor  */
/*      (108,100,116) (MAP_EFFECTS_INFOS[1]) — every covered pixel ==   */
/*      the swanstation two-prim sequence:                             */
/*        texels: expand(min(31, lut5[(T5*C8)>>4] + lut5[V8]))         */
/*        holes : the wall pixel UNCHANGED (the mask ladder + the       */
/*                texture_color==0 return)                             */
/*      for BOTH texel STP classes (set 127 / clear 255) and the        */
/*      saturation case (T5=31).                                        */
/*  G4  the plain-material twin: the same case through the RGBA8 blob  */
/*      path (RP_OPAQUE, rt=NULL) — the identical composite (the class-*/
/*      B fall-through shares the law).                                 */
/*  G5  the A/B discriminator: FOGPOC_STPVEILON=1 (the W79/W93-A        */
/*      no-mask composite) turns the hole into                          */
/*      expand(min(31, wall5 + lut5[V8])) — the swanstation blend of   */
/*      the veil over the UNMARKED wall — while the texel pixels stay   */
/*      byte-identical to G3 (only the hole changes); and the two       */
/*      renders differ (the w112 gate's pixel-level proof, numeric).    */
/*                                                                      */
/* Build:  cc -O2 -std=c99 -Wall -Wextra -Wno-unused-function -o /tmp/w130f tools/tests/w130_fog_g4_blend_gate.c -lm */
/* Run:    /tmp/w130f                                                 */
/* Exit:   0 = all laws hold; non-zero + a FAIL line = a divergence.   */
/* ==================================================================== */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>

/* C99: declare the POSIX env mutators (the engine's own seam uses plain
 * getenv; this harness needs to toggle FOGPOC_STPVEILON mid-run for the
 * G5 A/B).                                                          */
extern int setenv(const char *, const char *, int);
extern int unsetenv(const char *);

/* clampi lives in sh1_platform.c (static, first in the unity TU); the
 * harness provides the same definition ahead of the raster include.  */
static int clampi(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }

/* RawTexInfo is defined in sh1_scene.c:17-26 ahead of sh1_raster.c in
 * the unity TU (fog_poc.c include order); the harness carries the same
 * typedef so the raster TU compiles standalone.                       */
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
 * include (not an implicit declaration), stub after.                    */
void sh1_mapmsg_draw_fb(int w, int h, unsigned char *rgb);

/* the raster TU's cutscene-border hook (sh1_raster.c:1798, the W133/
 * W134 seam) calls sh1_vcam_change_projection_value, defined later in
 * the unity include order (sh1_vcam.c sits AFTER sh1_raster.c in
 * fog_poc.c) — same seam pattern: declare before the include, stub
 * after. The stub keeps the gate standalone; it changes nothing the
 * gate asserts (the border tick's projection zoom is never driven).   */
void sh1_vcam_change_projection_value(int32_t v);

#include "../../src/sh1_raster.c"

void sh1_mapmsg_draw_fb(int w, int h, unsigned char *rgb) {
    (void)w; (void)h; (void)rgb;
}

void sh1_vcam_change_projection_value(int32_t v) {
    (void)v;   /* no-op stub — see the declaration above */
}

static int g_fail = 0;
static long g_checks = 0;
#define CHECK(cond, msg) do { \
    g_checks++; \
    if (!(cond)) { printf("FAIL: %s\n", msg); g_fail = 1; } \
    else          { printf("ok  : %s\n", msg); } \
} while (0)

/* ==================================================================== */
/* the swanstation formulas, transcribed VERBATIM (cited per line)      */
/* ==================================================================== */

/* gpu_types.h:207-210 — DITHER_MATRIX */
static const int32_t SW_DITHER_MATRIX[4][4] = {
    {-4, +0, -3, +1},
    {+2, -2, +3, -1},
    {-3, +1, -4, +0},
    {+3, -1, +2, -2},
};

/* gpu_sw_backend.cpp:60-77 — ComputeDitherLUT (DITHER_LUT_SIZE 512) */
static uint8_t sw_lut[4][4][512];
static void sw_lut_init(void) {
    for (uint32_t i = 0; i < 4; i++)
        for (uint32_t j = 0; j < 4; j++)
            for (uint32_t value = 0; value < 512; value++) {
                const int32_t dithered_value =
                    ((int32_t)value + SW_DITHER_MATRIX[i][j]) >> 3;
                sw_lut[i][j][value] =
                    (uint8_t)((dithered_value < 0) ? 0
                          : ((dithered_value > 31) ? 31 : dithered_value));
            }
}

/* gpu_sw_backend.cpp:170-178 — BackgroundPlusForeground (ABR-1),
 * blargg's per-5-bit saturating add, verbatim. bg carries the packed
 * 15-bit word (r<<0 | g<<5 | b<<10, bit15 = the mask).                */
static uint16_t sw_abr1_add(uint16_t bg, uint16_t fg) {
    uint32_t bg_bits = (uint32_t)bg;
    uint32_t fg_bits = (uint32_t)fg;
    bg_bits &= ~0x8000u;

    const uint32_t sum = fg_bits + bg_bits;
    const uint32_t carry = (sum - ((fg_bits ^ bg_bits) & 0x8421u)) & 0x8420u;

    return (uint16_t)((sum - carry) | (carry - (carry >> 5)));
}

/* the DAC's 5->8-bit replication (raster.c's expand form) */
static int expand5(int v) { return (v << 3) | (v >> 2); }

/* ==================================================================== */
/* the blend case's fixed inputs                                         */
/* ==================================================================== */
#define QW 16                    /* the quad's screen span (px) = the sheet */
#define VCOL8 128                /* the GT4's flat vertex color (DPCL out)  */
static const int VEIL8[3] = { 108, 100, 116 };  /* MAP_EFFECTS_INFOS[1] fogColor */
static const int WALL5[3] = { 13, 12, 14 };     /* the marked fog wall (fogColor
                                                   quantized to the 15-bit FB) */
/* the CLUT: idx0 = the 0x0000 hole; 1 STP-set; 2 STP-clear; 3 the
 * saturation case (T5=31); 4 the zero-channel case.                    */
static const uint16_t CLUT[5] = {
    0x0000,   /* the hole                                     */
    0x8210,   /* STP set:  r=16 g=1  b=1                      */
    0x15AD,   /* STP clear: r=13 g=11 b=10                    */
    0xFFFF,   /* STP set:  r=31 g=31 b=31 (the saturation)    */
    0x8420,   /* STP set:  r=0  g=1  b=1 (the zero channel)   */
};
#define CLUT_N 5

static uint8_t  g_sheet[QW * (QW / 2)];    /* 4bpp nibbles, QW/2 bytes/row */
static uint16_t g_clut[CLUT_N];
static uint8_t  g_blob[QW * QW * 4];       /* the RGBA8 twin's texture    */
static RawTexInfo g_rt;

/* texel(x,y) = ((x + 3*y) % 5) — cycles all 5 CLUT classes            */
static int texel_idx(int x, int y) { return (x + 3 * y) % CLUT_N; }

static void case_init(void) {
    memset(g_sheet, 0, sizeof(g_sheet));
    for (int y = 0; y < QW; y++)
        for (int x = 0; x < QW; x++) {
            int idx = texel_idx(x, y);
            /* the TIM packing: LOW nibble = even u, HIGH nibble = odd u
             * (rawtex_entry's own law, raster.c:454-455)               */
            if (x & 1) g_sheet[y * (QW / 2) + (x >> 1)] |= (uint8_t)(idx << 4);
            else       g_sheet[y * (QW / 2) + (x >> 1)] |= (uint8_t)idx;
            /* the RGBA8 twin: the converter's expand(T5)+alpha contract  */
            uint16_t e = CLUT[idx];
            g_blob[(y * QW + x) * 4 + 0] = (uint8_t)expand5(e & 31);
            g_blob[(y * QW + x) * 4 + 1] = (uint8_t)expand5((e >> 5) & 31);
            g_blob[(y * QW + x) * 4 + 2] = (uint8_t)expand5((e >> 10) & 31);
            g_blob[(y * QW + x) * 4 + 3] = (e == 0x0000) ? 0 : 255;
        }
    memcpy(g_clut, CLUT, sizeof(CLUT));
    memset(&g_rt, 0, sizeof(g_rt));
    g_rt.sheet   = g_sheet;
    g_rt.sheetW  = QW;
    g_rt.sheetH  = QW;
    g_rt.bpp     = 4;
    g_rt.clut    = g_clut;
    g_rt.clutN   = CLUT_N;
    g_rt.stp     = 1;            /* the _STP material class                */
    g_rt.andX    = 0xFF; g_rt.orX = 0;   /* the power-on TWIN identity    */
    g_rt.andY    = 0xFF; g_rt.orY = 0;
}

/* the PS1 quad vertex order (POLY_FT4): [TL, TR, BL, BR]; the engine
 * emission (sh1_water.c:2072-2076) = tris (v0,v1,v2) + (v2,v1,v3)
 * sharing the TR-BL diagonal.                                          */
static RVert mkvert(float sx, float sy, float u, float v) {
    RVert r;
    memset(&r, 0, sizeof(r));
    r.sx = sx; r.sy = sy; r.z = 8.0f;
    r.u = u;  r.v = v;
    r.vcol[0] = r.vcol[1] = r.vcol[2] = VCOL8;
    r.ocol[0] = VEIL8[0]; r.ocol[1] = VEIL8[1]; r.ocol[2] = VEIL8[2];
    return r;
}

static RenderOpts g_opts = { 1, 1, 0 };   /* ps1 + dither, affine UV */

/* paint the marked fog wall (the standing ladder's full-screen G4) */
static void fb_wall(Frame *fb) {
    for (size_t i = 0; i < (size_t)fb->w * fb->h; i++) {
        fb->rgb[i * 3 + 0] = (uint8_t)expand5(WALL5[0]);
        fb->rgb[i * 3 + 1] = (uint8_t)expand5(WALL5[1]);
        fb->rgb[i * 3 + 2] = (uint8_t)expand5(WALL5[2]);
        fb->z[i] = 1e30f;
    }
}

static void draw_quad(Frame *fb, PassMode pass, const RawTexInfo *rt,
                      const uint8_t *tex) {
    RVert v0 = mkvert(0,  0,  0,        0);        /* TL */
    RVert v1 = mkvert(QW - 1, 0, (QW - 1) / 16.0f, 0);   /* TR */
    RVert v2 = mkvert(0,  QW - 1, 0, (QW - 1) / 16.0f);  /* BL */
    RVert v3 = mkvert(QW - 1, QW - 1, (QW - 1) / 16.0f, (QW - 1) / 16.0f); /* BR */
    float slab = 8.0f;
    /* W188 (RND1): #883's raster_tri signature grew the diagRule param
     * (the W182 #823 quad-split diagonal law) — this gate's two call
     * sites were never updated, so it stopped COMPILING on main (the
     * same API-drift class as the w130 clut/texwin gate).  The quad is
     * submitted in the v11 EMISSION-CONTRACT order the engine walk
     * feeds raster_tri (sh1_water.c's walk: tri1 = (v0,v2,v1),
     * tri2 = (v2,v3,v1)): tri1 (v0,v2,v1) carries the packet-A vertex
     * v0 opposite the shared v1-v2 diagonal = DIAG_A_INCL (the
     * diagonal always drawn on this half), tri2 (v2,v3,v1) carries the
     * packet-B vertex v3 opposite it = DIAG_B_EXCL (never drawn) —
     * exactly one half covers every on-diagonal pixel, the single-
     * primitive GT4 law (the w182_quad_diag_harness's 0-double proof).
     * The old (v0,v1,v2)+(v2,v1,v3) form under DIAG_B_EXCL rejects
     * the WRONG edge on tri2 (w1 there is the outer v2-v3 edge, not
     * the diagonal) — the on-diagonal pixels double-draw (62 px on a
     * 64x64 quad, measured) — corrected to the engine's own order.  */
    raster_tri(fb, &v0, &v2, &v1, tex, QW, QW, rt, pass,
               &g_opts, 1, 1, 1.0f, 1.0f, slab, DIAG_A_INCL);
    raster_tri(fb, &v2, &v3, &v1, tex, QW, QW, rt, pass,
               &g_opts, 1, 1, 1.0f, 1.0f, slab, DIAG_B_EXCL);
}

/* the swanstation reference for ONE covered pixel:
 * the two-prim sequence (the GT4's opaque texel write, then the veil
 * G4's ABR-1 always-blend over it), each pass through the LUT.         */
static void sw_expected_texel(int x, int y, int t5[3], int out[3]) {
    for (int c = 0; c < 3; c++) {
        int f5 = sw_lut[y & 3][x & 3][(t5[c] * VCOL8) >> 4];
        int v5 = sw_lut[y & 3][x & 3][VEIL8[c]];
        out[c] = expand5(f5 + v5 > 31 ? 31 : f5 + v5);
    }
}
/* the STPVEILON hole composite: the veil blended over the UNMARKED wall */
static void sw_expected_hole_veilon(int x, int y, int out[3]) {
    for (int c = 0; c < 3; c++) {
        int v5 = sw_lut[y & 3][x & 3][VEIL8[c]];
        int s  = WALL5[c] + v5; if (s > 31) s = 31;
        out[c] = expand5(s);
    }
}

int main(void) {
    sw_lut_init();
    case_init();
    printf("== W130: the fog G4 blend gate (raster_tri, "
           "src/sh1_raster.c vs swanstation gpu_sw_backend.cpp) ==\n");

    /* ---- G0: the 5-bit expansion law -------------------------------- */
    {
        int bad = 0;
        for (int v = 0; v < 32; v++)
            if ((expand5(v) >> 3) != v) bad++;
        CHECK(bad == 0, "G0 expand5(v)>>3 == v for all 32 channels "
              "(the fb readback is lossless)");
    }

    /* ---- G1: the dither LUT parity ----------------------------------- */
    {
        long bad = 0;
        for (int i = 0; i < 4; i++)
            for (int j = 0; j < 4; j++)
                for (int v = 0; v < 512; v++) {
                    /* the raster's chain: quantize8(v,dither=1,x=j,y=i)>>3
                     * == clamp(v+D,0,255)>>3 vs the LUT's clamp((v+D)>>3,0,31)  */
                    int pq = quantize8(v, 1, j, i) >> 3;
                    if (pq != sw_lut[i][j][v]) bad++;
                }
        CHECK(bad == 0, "G1 swanstation ComputeDitherLUT (gpu_sw_backend"
              ".cpp:60-77, gpu_types.h:207-210) == quantize8()+>>3 for all "
              "512 values x 16 positions");
    }

    /* ---- G2: blargg ABR-1 == per-channel min(31, B5+F5) ------------- */
    {
        long bad = 0;
        for (int b = 0; b < 32; b++)
            for (int f = 0; f < 32; f++) {
                uint16_t bg = (uint16_t)(b | (b << 5) | (b << 10));
                uint16_t fg = (uint16_t)(f | (f << 5) | (f << 10));
                uint16_t got = sw_abr1_add(bg, fg);
                int m = b + f; if (m > 31) m = 31;
                uint16_t want = (uint16_t)(m | (m << 5) | (m << 10));
                if (got != want) bad++;
            }
        CHECK(bad == 0, "G2 blargg BackgroundPlusForeground (gpu_sw_backend"
              ".cpp:170-178) == min(31,B5+F5) per channel, all 1024 pairs");
    }

    /* ---- G3: THE FOG G4 BLEND CASE (RP_MASK_TEX, the _STP class) ---- */
    {
        Frame fb;
        frame_alloc(&fb, QW + 8, QW + 8);
        fb_wall(&fb);
        draw_quad(&fb, RP_MASK_TEX, &g_rt, g_blob);
        long nTex = 0, nHole = 0, bad = 0;
        for (int y = 1; y <= QW - 2; y++)
            for (int x = 1; x <= QW - 2; x++) {
                if (x + y == QW - 1) continue;   /* the shared diagonal */
                int idx = texel_idx(x, y);
                const uint8_t *px = fb.rgb + ((size_t)y * fb.w + x) * 3;
                if (CLUT[idx] == 0x0000) {
                    /* the hole: takes NOTHING (the marked wall stands)  */
                    nHole++;
                    if (px[0] != expand5(WALL5[0]) ||
                        px[1] != expand5(WALL5[1]) ||
                        px[2] != expand5(WALL5[2]))
                        bad++;
                } else {
                    nTex++;
                    int t5[3] = { CLUT[idx] & 31, (CLUT[idx] >> 5) & 31,
                                  (CLUT[idx] >> 10) & 31 };
                    int want[3];
                    sw_expected_texel(x, y, t5, want);
                    if (px[0] != want[0] || px[1] != want[1] ||
                        px[2] != want[2]) {
                        bad++;
                        if (bad < 4)
                            printf("     px(%d,%d) idx=%d: got (%d,%d,%d) "
                                   "want (%d,%d,%d)\n", x, y, idx,
                                   px[0], px[1], px[2],
                                   want[0], want[1], want[2]);
                    }
                }
            }
        printf("     covered: %ld texel px (both STP classes + the T5=31 "
               "saturation), %ld hole px\n", nTex, nHole);
        CHECK(bad == 0 && nTex > 140 && nHole > 30,
              "G3 THE fog G4 blend case: every texel pixel == "
              "expand(min(31, lut5[(T5*C8)>>4] + lut5[V8])) and every "
              "0x0000 hole == the marked wall UNCHANGED (the W104b law)");
        free(fb.rgb); free(fb.z);
    }

    /* ---- G4: the plain-material twin (RP_OPAQUE, the RGBA8 blob) ----- */
    {
        Frame fb;
        frame_alloc(&fb, QW + 8, QW + 8);
        fb_wall(&fb);
        draw_quad(&fb, RP_OPAQUE, NULL, g_blob);
        long bad = 0, n = 0;
        for (int y = 1; y <= QW - 2; y++)
            for (int x = 1; x <= QW - 2; x++) {
                if (x + y == QW - 1) continue;
                int idx = texel_idx(x, y);
                if (CLUT[idx] == 0x0000) continue;   /* the blob's hole */
                const uint8_t *px = fb.rgb + ((size_t)y * fb.w + x) * 3;
                int t5[3] = { CLUT[idx] & 31, (CLUT[idx] >> 5) & 31,
                              (CLUT[idx] >> 10) & 31 };
                int want[3];
                sw_expected_texel(x, y, t5, want);
                if (px[0] != want[0] || px[1] != want[1] ||
                    px[2] != want[2]) bad++;
                n++;
            }
        CHECK(bad == 0 && n > 140,
              "G4 the RGBA8 blob twin (RP_OPAQUE, the class-B fall-"
              "through) carries the SAME two-prim composite");
    }

    /* ---- G5: the A/B discriminator (FOGPOC_STPVEILON) --------------- */
    {
        Frame fbA, fbB;
        frame_alloc(&fbA, QW + 8, QW + 8);
        frame_alloc(&fbB, QW + 8, QW + 8);
        fb_wall(&fbA); fb_wall(&fbB);
        draw_quad(&fbA, RP_MASK_TEX, &g_rt, g_blob);      /* the default  */
        setenv("FOGPOC_STPVEILON", "1", 1);
        draw_quad(&fbB, RP_MASK_TEX, &g_rt, g_blob);      /* the W79 form */
        unsetenv("FOGPOC_STPVEILON");
        long nHole = 0, badHole = 0, texDiff = 0, anyDiff = 0;
        for (int y = 1; y <= QW - 2; y++)
            for (int x = 1; x <= QW - 2; x++) {
                if (x + y == QW - 1) continue;
                int idx = texel_idx(x, y);
                const uint8_t *pa = fbA.rgb + ((size_t)y * fbA.w + x) * 3;
                const uint8_t *pb = fbB.rgb + ((size_t)y * fbB.w + x) * 3;
                if (pa[0] != pb[0] || pa[1] != pb[1] || pa[2] != pb[2])
                    anyDiff++;
                if (CLUT[idx] == 0x0000) {
                    nHole++;
                    /* the veil-over-unmarked-wall composite                */
                    int want[3];
                    sw_expected_hole_veilon(x, y, want);
                    if (pb[0] != want[0] || pb[1] != want[1] ||
                        pb[2] != want[2]) badHole++;
                } else if (pa[0] != pb[0] || pa[1] != pb[1] ||
                           pa[2] != pb[2]) {
                    texDiff++;
                }
            }
        CHECK(nHole > 30 && badHole == 0,
              "G5a STPVEILON=1: every hole == expand(min(31, wall5 + "
              "lut5[V8])) — the swanstation veil over the UNMARKED wall "
              "(the W79 composite)");
        CHECK(texDiff == 0,
              "G5b the texel pixels are byte-identical between the two "
              "forms (only the hole class differs)");
        CHECK(anyDiff > 0,
              "G5c the two renders differ (the w112 A/B discriminator, "
              "numeric)");
        free(fbA.rgb); free(fbA.z); free(fbB.rgb); free(fbB.z);
    }

    printf("\nW130 FOG G4 BLEND GATE: %ld checks, %s\n", g_checks,
           g_fail ? "FAIL" : "ALL PASS");
    return g_fail ? 1 : 0;
}
