/* ==================================================================== */
/* W188 — the PARTICLE BLITTERS' GPU SEMANTICS law gate.                 */
/*                                                                      */
/* The owner's missed-list item: "the particle blitters' GPU semantics   */
/* (top-left rule, dither LUT, no per-pixel depth)".  All three laws     */
/* are LIVE in src (fx_tri_covers_px + quantize8/DITHER4 in              */
/* sh1_raster.c, the no-depth fb_put paint in both fx blitters of        */
/* sh1_lens_flare.c) — but the top-left rule's only exhaustive proof     */
/* (the W94-A sweep: all 117,649 lattice triangles + 200,000 random,     */
/* 0 mismatches) rode download/w94evidence/, PURGED with those          */
/* fixtures in the W115 Tier-A cleanup.  This gate re-lands that proof   */
/* REPRODUCIBLY (the W112-E pattern: the law was live, its              */
/* verification was not) and adds the other two semantics beside it.     */
/*                                                                      */
/*  TEST A — THE TOP-LEFT RULE (fx_tri_covers_px) vs the LITERAL         */
/*    swanstation SPAN WALKER, transcribed line-by-line from the pinned  */
/*    revision 631f0fb gpu_sw_backend.cpp (coverage only, no shading):  */
/*    MakePolyXFP :260-263 — (x<<32) + (2^32 - 2^11), the edge bias;    */
/*    MakePolyXFPStep :265-279 — the round-toward-+inf step division;   */
/*    GetPolyXFP_Int :281-284 — >>32; the DrawTriangle vertex sort +    */
/*    halves walk :407-597 (the cvtemp core-vertex dance included —     */
/*    it picks the vo/vp halves' bounds — plus the v0->y==v2->y         */
/*    degenerate :449 and the CalcIDeltas denom-0 return :295-296/     */
/*    :483-484); DrawSpan's x-walk :360-403 (w<=0 -> return; the        */
/*    do/draw/--w half-open [x_start, x_bound) span).  The PoC subject  */
/*    is the TU's OWN fx_tri_covers_px (#included — the w128_d3_        */
/*    clipharness.c pattern), the edge-function form with the           */
/*    top/left-inclusive, right/bottom-exclusive tie-breaks.            */
/*    Battery: A1 the EXHAUSTIVE ordered triples of [0,6]^2 (49^3 =     */
/*    117,649 — the W94-A census) and A2 200,000 seeded random          */
/*    triangles in [-16,48]^2.                                          */
/*                                                                      */
/*  TEST B — THE DITHER LUT (quantize8 + DITHER4): the 4x4 matrix is    */
/*    gpu_types.h:207-210 verbatim, the off-path is the identity, and   */
/*    the LUT domain law clamp5((v+D)>>3) holds over the full            */
/*    DITHER_LUT_SIZE=512 third axis (the local form of the w130        */
/*    clut/texwin gate's TEST D — kept here so the particle law is      */
/*    self-contained).                                                  */
/*                                                                      */
/*  TEST C — NO PER-PIXEL DEPTH: the GPU has NO depth buffer — the      */
/*    software backend's DrawSpan paints in pure GP0 command order     */
/*    with no depth test anywhere (gpu_sw_backend.cpp :360-403); the    */
/*    engine orders whole prims by OT bucket alone (the W89 item-3      */
/*    law, sh1_lens_flare.c's two blitter headers).  The gate: both     */
/*    fx blitters paint RGB and leave the z sentinel UNTOUCHED on      */
/*    every pixel — the fb->z plane is the PoC's internal occlusion    */
/*    reference (raster_tri's v15 write), never a GPU semantic.        */
/*                                                                      */
/* Build:  cc -O2 -std=c99 -Wall -Wextra -Wno-unused-function \
 *          -o /tmp/w188p tools/tests/w188_particle_blitter_gate.c -lm */
/* Run:    /tmp/w188p                                                   */
/* Exit:   0 = all laws hold; non-zero + a FAIL line = a divergence.    */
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
 * typedef so the raster TU compiles standalone (the w128 pattern).     */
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

/* the raster TU's cutscene-UI + border hooks resolve later in the unity
 * TU — declare the seams BEFORE the includes (the w130/w128 pattern). */
void sh1_mapmsg_draw_fb(int w, int h, unsigned char *rgb);
void sh1_vcam_change_projection_value(int32_t v);

#include "../../src/sh1_raster.c"

void sh1_mapmsg_draw_fb(int w, int h, unsigned char *rgb) {
    (void)w; (void)h; (void)rgb;
}
void sh1_vcam_change_projection_value(int32_t v) {
    (void)v;
}

#include "../../src/sh1_lens_flare.c"   /* fx_blit_gouraud_tri / fx_blit_sprite_quad */

static int g_fail = 0;
static long g_checks = 0;
#define CHECK(cond, msg) do { \
    g_checks++; \
    if (!(cond)) { printf("FAIL: %s\n", msg); g_fail = 1; } \
    else          { printf("ok  : %s\n", msg); } \
} while (0)

/* ==================================================================== */
/* THE SWANSTATION REFERENCE WALKER — a literal transcription of the    */
/* pinned 631f0fb gpu_sw_backend.cpp span walker (coverage only).       */
/* ==================================================================== */
static int32_t sw_trunc11(int32_t x) {
    /* TruncateGPUVertexPosition (gpu_types.h:137-140): sign-extend the
     * low 11 bits.  Identity for the battery's in-range coordinates.  */
    return (int32_t)((uint32_t)x << 21) >> 21;
}

static int64_t sw_MakePolyXFP(int32_t x) {                 /* :260-263 */
    return ((int64_t)x << 32) + ((1LL << 32) - (1 << 11));
}
static int64_t sw_MakePolyXFPStep(int32_t dx, int32_t dy) { /* :265-279 */
    int64_t dx_ex = (int64_t)dx << 32;
    if (dx_ex < 0) dx_ex -= (int64_t)dy - 1;
    if (dx_ex > 0) dx_ex += (int64_t)dy - 1;
    return dx_ex / (int64_t)dy;
}
static int32_t sw_GetPolyXFP_Int(int64_t xfp) {             /* :281-284 */
    return (int32_t)(xfp >> 32);
}

/* DrawSpan :360-403 — the x-walk only (interlace off, the bitmap IS the
 * drawing area so no clipping fires; w <= 0 -> return; the do/draw/--w
 * loop paints the half-open [x_start, x_bound) span).                  */
static void sw_span_row(uint8_t *cov, int W, int H, int32_t y,
                        int32_t x_start, int32_t x_bound) {
    (void)H;
    int32_t w = x_bound - x_start;
    if (w <= 0) return;
    int32_t x = sw_trunc11(x_start);
    do {
        if (x >= 0 && x < W && y >= 0 && y < H) cov[(size_t)y * W + x] = 1;
        x++;
    } while (--w > 0);
}

/* DrawTriangle :407-597 — the vertex sort (with the cvtemp core-vertex
 * dance — it picks the vo/vp halves' y bounds), the degenerate and
 * denom-0 returns, the tripart setup, and the two halves' row walks.   */
static void sw_tri(uint8_t *cov, int W, int H,
                   int32_t x0, int32_t y0, int32_t x1, int32_t y1,
                   int32_t x2, int32_t y2) {
    int32_t vx[3] = { x0, x1, x2 }, vy[3] = { y0, y1, y2 };
    /* :412-447 — the core-vertex probe + the y-sort swaps              */
    uint32_t cvtemp;
    if (vx[1] <= vx[0]) {
        if (vx[2] <= vx[1]) cvtemp = (1u << 2);
        else                cvtemp = (1u << 1);
    } else if (vx[2] < vx[0]) {
        cvtemp = (1u << 2);
    } else {
        cvtemp = (1u << 0);
    }
    /* swap v2/v1 (bits 2<->1) */
    #define SW_V2V1() do { \
        int32_t tx = vx[2], ty = vy[2]; vx[2] = vx[1]; vy[2] = vy[1]; \
        vx[1] = tx; vy[1] = ty; \
        cvtemp = ((cvtemp >> 1) & 0x2u) | ((cvtemp << 1) & 0x4u) | (cvtemp & 0x1u); \
    } while (0)
    /* swap v1/v0 (bits 1<->0) */
    #define SW_V1V0() do { \
        int32_t tx = vx[1], ty = vy[1]; vx[1] = vx[0]; vy[1] = vy[0]; \
        vx[0] = tx; vy[0] = ty; \
        cvtemp = ((cvtemp >> 1) & 0x1u) | ((cvtemp << 1) & 0x2u) | (cvtemp & 0x4u); \
    } while (0)
    if (vy[2] < vy[1]) SW_V2V1();
    if (vy[1] < vy[0]) SW_V1V0();
    if (vy[2] < vy[1]) SW_V2V1();
    uint32_t core_vertex = cvtemp >> 1;                     /* :446 */

    if (vy[0] == vy[2]) return;                            /* :449 */

    /* the primitive size limits :452-458 — the battery is in-range
     * (all pairwise spans << 1024, y-span << 512); the literal test     */
    if ((uint32_t)abs(vx[2] - vx[0]) >= 1024u ||
        (uint32_t)abs(vx[2] - vx[1]) >= 1024u ||
        (uint32_t)abs(vx[1] - vx[0]) >= 1024u ||
        (uint32_t)(vy[2] - vy[0]) >= 512u)
        return;

    int64_t base_coord = sw_MakePolyXFP(vx[0]);            /* :460    */
    int64_t base_step  = sw_MakePolyXFPStep(vx[2] - vx[0], vy[2] - vy[0]);
    int64_t bound_coord_us, bound_coord_ls;
    int right_facing;
    if (vy[1] == vy[0]) {                                   /* :466-470 */
        bound_coord_us = 0;
        right_facing = vx[1] > vx[0];
    } else {                                                 /* :471-475 */
        bound_coord_us = sw_MakePolyXFPStep(vx[1] - vx[0], vy[1] - vy[0]);
        right_facing = bound_coord_us > base_step;
    }
    if (vy[2] == vy[1]) bound_coord_ls = 0;                 /* :477-480 */
    else bound_coord_ls = sw_MakePolyXFPStep(vx[2] - vx[1], vy[2] - vy[1]);

    /* CalcIDeltas' denom test :291-296 (the coverage-relevant half —
     * the shading deltas are not) — the literal CROSS product          */
    {
        int32_t denom = ((vx[1] - vx[0]) * (vy[2] - vy[1]))
                     - ((vx[2] - vx[1]) * (vy[1] - vy[0]));
        if (!denom) return;                                 /* :295-296 */
    }

    uint32_t vo = 0, vp = 0;                                /* :513-518 */
    if (core_vertex != 0) vo = 1;
    if (core_vertex == 2) vp = 3;

    struct { uint64_t x_coord[2], x_step[2];
             int32_t y_coord, y_bound; int dec_mode; } tripart[2];
    memset(tripart, 0, sizeof(tripart));

    {   /* :520-529 — the upper half */
        int rf = right_facing;
        tripart[vo].y_coord = vy[0 ^ vo];
        tripart[vo].y_bound = vy[1 ^ vo];
        tripart[vo].x_coord[rf]  = (uint64_t)sw_MakePolyXFP(vx[0 ^ vo]);
        tripart[vo].x_step[rf]   = (uint64_t)bound_coord_us;
        tripart[vo].x_coord[!rf] = (uint64_t)(base_coord +
            ((int64_t)(vy[vo] - vy[0]) * base_step));
        tripart[vo].x_step[!rf]  = (uint64_t)base_step;
        tripart[vo].dec_mode = (int)vo;
    }
    {   /* :531-542 — the lower half */
        int rf = right_facing;
        tripart[vo ^ 1].y_coord = vy[1 ^ vp];
        tripart[vo ^ 1].y_bound = vy[2 ^ vp];
        tripart[vo ^ 1].x_coord[rf]  = (uint64_t)sw_MakePolyXFP(vx[1 ^ vp]);
        tripart[vo ^ 1].x_step[rf]   = (uint64_t)bound_coord_ls;
        tripart[vo ^ 1].x_coord[!rf] = (uint64_t)(base_coord +
            ((int64_t)(vy[1 ^ vp] - vy[0]) * base_step));
        tripart[vo ^ 1].x_step[!rf]  = (uint64_t)base_step;
        tripart[vo ^ 1].dec_mode = (int)vp;
    }

    for (int i = 0; i < 2; i++) {                           /* :544-596 */
        int32_t yi = tripart[i].y_coord, yb = tripart[i].y_bound;
        uint64_t lc = tripart[i].x_coord[0], ls = tripart[i].x_step[0];
        uint64_t rc = tripart[i].x_coord[1], rs = tripart[i].x_step[1];
        if (tripart[i].dec_mode) {
            while (yi > yb) {
                yi--;
                lc -= ls; rc -= rs;
                int32_t y = sw_trunc11(yi);
                if (y < 0) break;        /* the area top — the battery is inside */
                if (y > H - 1) continue;
                sw_span_row(cov, W, H, yi,
                            sw_GetPolyXFP_Int((int64_t)lc),
                            sw_GetPolyXFP_Int((int64_t)rc));
            }
        } else {
            while (yi < yb) {
                int32_t y = sw_trunc11(yi);
                if (y > H - 1) break;
                if (y >= 0) {
                    sw_span_row(cov, W, H, yi,
                                sw_GetPolyXFP_Int((int64_t)lc),
                                sw_GetPolyXFP_Int((int64_t)rc));
                }
                yi++;
                lc += ls; rc += rs;
            }
        }
    }
}

/* the PoC subject: fx_tri_covers_px over the same lattice                */
static void poc_tri(uint8_t *cov, int W, int H,
                    int32_t x0, int32_t y0, int32_t x1, int32_t y1,
                    int32_t x2, int32_t y2) {
    for (int py = 0; py < H; py++)
        for (int px = 0; px < W; px++)
            if (fx_tri_covers_px(px, py, (int)x0, (int)y0,
                                  (int)x1, (int)y1, (int)x2, (int)y2))
                cov[(size_t)py * W + px] = 1;
}

/* one triangle's comparison — returns the mismatch count                */
static long tri_cmp(int32_t x0, int32_t y0, int32_t x1, int32_t y1,
                    int32_t x2, int32_t y2) {
    /* the envelope: [-16,48] coords, bitmap 64x64 covers every span    */
    uint8_t *a = calloc(64 * 64, 1), *b = calloc(64 * 64, 1);
    sw_tri(a, 64, 64, x0, y0, x1, y1, x2, y2);
    poc_tri(b, 64, 64, x0, y0, x1, y1, x2, y2);
    long bad = 0;
    for (size_t i = 0; i < 64 * 64; i++)
        if (a[i] != b[i]) bad++;
    free(a); free(b);
    return bad;
}

/* a small deterministic RNG (the xorshift32 form — self-contained, no
 * libc rand state games across the two batteries)                      */
static uint32_t rng_state = 0x12345678u;
static uint32_t rng32(void) {
    uint32_t x = rng_state;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    rng_state = x;
    return x;
}

static void test_topleft(void) {
    printf("-- TEST A: the top-left rule — fx_tri_covers_px vs the literal "
           "swanstation span walker (631f0fb) --\n");
    /* A1: the EXHAUSTIVE ordered triples of [0,6]^2 (49^3 = 117,649 —
     * the W94-A census; every input ORDER of every lattice triangle,
     * degenerate and collinear included)                              */
    long bad = 0, cases = 0;
    for (int a = 0; a < 49; a++)
        for (int b = 0; b < 49; b++)
            for (int c = 0; c < 49; c++) {
                int x0 = a % 7, y0 = a / 7, x1 = b % 7, y1 = b / 7,
                    x2 = c % 7, y2 = c / 7;
                long m = tri_cmp(x0, y0, x1, y1, x2, y2);
                cases++;
                if (m) { bad++;
                    if (bad <= 3)
                        printf("  lattice mismatch (%d,%d)(%d,%d)(%d,%d): "
                               "%ld px\n", x0, y0, x1, y1, x2, y2, m); }
            }
    CHECK(bad == 0 && cases == 117649,
          "A1 the exhaustive [0,6]^2 ordered-triple sweep (117,649 cases): "
          "the edge-function form == the literal span walker on every one");

    /* A2: 200,000 seeded random triangles in [-16,48]^2                */
    bad = 0;
    for (int k = 0; k < 200000; k++) {
        int32_t x0 = (int32_t)(rng32() % 65) - 16, y0 = (int32_t)(rng32() % 65) - 16;
        int32_t x1 = (int32_t)(rng32() % 65) - 16, y1 = (int32_t)(rng32() % 65) - 16;
        int32_t x2 = (int32_t)(rng32() % 65) - 16, y2 = (int32_t)(rng32() % 65) - 16;
        long m = tri_cmp(x0, y0, x1, y1, x2, y2);
        if (m) { bad++;
            if (bad <= 3)
                printf("  random mismatch (%d,%d)(%d,%d)(%d,%d): %ld px\n",
                       (int)x0, (int)y0, (int)x1, (int)y1, (int)x2, (int)y2, m); }
    }
    CHECK(bad == 0,
          "A2 200,000 seeded random triangles in [-16,48]^2: 0 mismatches "
          "(the W94-A domain re-proved reproducibly)");
}

/* ==================================================================== */
/* TEST B — the dither LUT (quantize8 + DITHER4)                          */
/* ==================================================================== */
static void test_dither(void) {
    printf("-- TEST B: the dither LUT (quantize8/DITHER4, "
           "gpu_types.h:207-210 / gpu_sw_backend.cpp:60-77) --\n");
    CHECK(DITHER4[0][0] == -4 && DITHER4[0][1] == 0 && DITHER4[0][2] == -3 &&
          DITHER4[0][3] == 1 && DITHER4[1][0] == 2 && DITHER4[1][1] == -2 &&
          DITHER4[1][2] == 3 && DITHER4[1][3] == -1 && DITHER4[2][0] == -3 &&
          DITHER4[2][1] == 1 && DITHER4[2][2] == -4 && DITHER4[2][3] == 0 &&
          DITHER4[3][0] == 3 && DITHER4[3][1] == -1 && DITHER4[3][2] == 2 &&
          DITHER4[3][3] == -2,
          "B1 the 4x4 DITHER_MATRIX is gpu_types.h:207-210 verbatim");
    CHECK(quantize8(200, 0, 0, 0) == 200 && quantize8(37, 0, 3, 2) == 37,
          "B2 dither OFF: quantize8 is the identity (the LUT bypass)");
    int all = 1;
    for (int dy = 0; dy < 4; dy++)
        for (int dx = 0; dx < 4; dx++)
            for (int v = 0; v < 512; v++) {
                int d = DITHER4[dy][dx];
                int shifted = (v + d) >> 3;
                int want = shifted < 0 ? 0 : (shifted > 31 ? 31 : shifted);
                int got = quantize8(v, 1, dx, dy) >> 3;
                if (got != want) { all = 0;
                    printf("  dither mismatch dy=%d dx=%d v=%d: got %d want %d\n",
                           dy, dx, v, got, want); }
            }
    CHECK(all, "B3 the LUT domain law: quantize8+>>3 == clamp5((v+D)>>3) on "
          "all 512 values x 16 cells (ComputeDitherLUT, the w130 D1 twin)");
}

/* ==================================================================== */
/* TEST C — NO PER-PIXEL DEPTH (the GPU has no depth buffer)               */
/* ==================================================================== */
static void fb_sentinel(Frame *fb) {
    for (size_t i = 0; i < (size_t)fb->w * fb->h; i++) {
        fb->rgb[i * 3 + 0] = 9; fb->rgb[i * 3 + 1] = 9; fb->rgb[i * 3 + 2] = 9;
        fb->z[i] = 1e30f;
    }
}
static long z_sentinel_count(const Frame *fb) {
    long c = 0;
    for (size_t i = 0; i < (size_t)fb->w * fb->h; i++)
        if (fb->z[i] == 1e30f) c++;
    return c;
}
static long painted_count(const Frame *fb) {
    long c = 0;
    for (size_t i = 0; i < (size_t)fb->w * fb->h; i++)
        if (fb->rgb[i * 3 + 0] != 9 || fb->rgb[i * 3 + 1] != 9 ||
            fb->rgb[i * 3 + 2] != 9) c++;
    return c;
}

static void test_nodepth(void) {
    printf("-- TEST C: no per-pixel depth — the fx blitters paint RGB only "
           "(DrawSpan has no depth test, gpu_sw_backend.cpp:360-403) --\n");
    Frame fb;
    frame_alloc(&fb, 64, 64);

    /* C1: fx_blit_gouraud_tri (the caustic-ring/overlay G4 path)       */
    fb_sentinel(&fb);
    {
        const int c0[3] = { 200, 30, 30 }, c1[3] = { 30, 200, 30 },
                  c2[3] = { 30, 30, 200 };
        fx_blit_gouraud_tri(&fb, 8, 8, c0, 50, 8, c1, 30, 50, c2,
                            1, 1, 1);
        long np = painted_count(&fb);
        CHECK(np > 100, "C1a fx_blit_gouraud_tri paints its triangle "
              "(the RGB plane moves)");
        CHECK(z_sentinel_count(&fb) == (long)fb.w * fb.h,
              "C1b the z plane stays UNTOUCHED — no per-pixel depth write "
              "(the engine OT-sorts these prims; the GPU has no depth test)");
    }

    /* C2: fx_blit_sprite_quad (the snow/rain/flare sprite path) — an
     * axis-aligned quad over a 4x4 idx plane, every texel opaque       */
    fb_sentinel(&fb);
    {
        uint8_t plane[16];
        for (int i = 0; i < 16; i++) plane[i] = (uint8_t)(i % 15 + 1);
        uint16_t clut[16];
        for (int k = 0; k < 16; k++)
            clut[k] = (uint16_t)(0x4000u | (uint16_t)(k + 1));
        fx_blit_sprite_quad(&fb, 10, 10, 49, 10, 10, 49, 49, 49,
                            plane, 4, 4, clut, 128, 128, 128, 1, 1, 1);
        long np = painted_count(&fb);
        CHECK(np > 500, "C2a fx_blit_sprite_quad paints its sprite quad "
              "(the RGB plane moves)");
        CHECK(z_sentinel_count(&fb) == (long)fb.w * fb.h,
              "C2b the z plane stays UNTOUCHED — no per-pixel depth write "
              "(the front_ot/org[1] layering IS the depth law: draw order "
              "alone, lens_flare.c:328)");
    }
    free(fb.rgb); free(fb.z);
}

int main(void) {
    printf("== W188 particle-blitter GPU-semantics gate "
           "(fx_tri_covers_px / quantize8 / the fx blitters) ==\n");
    test_topleft();
    test_dither();
    test_nodepth();
    printf("W188 particle-blitter gate: %ld checks, %s\n", g_checks,
           g_fail ? "FAIL" : "ALL PASS");
    return g_fail;
}
