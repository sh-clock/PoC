/* ==================================================================== */
/* W130 — the CLUT/TEXWINDOW/GPU-limits/dither law harness.               */
/*                                                                      */
/* Proves, on the PoC's own raster TU (src/sh1_raster.c, #included       */
/* directly — the w128_d3_clipharness.c pattern):                        */
/*                                                                      */
/*  TEST A — THE TEXWINDOW REGISTER DECODE (sh1_gpu_texwindow): the      */
/*    verbatim SetTextureWindow port (swanstation gpu.cpp:1480-1499) vs  */
/*    an INDEPENDENT re-derivation of the same law from the swanstation  */
/*    source text, over a register battery incl. the mask/offset wrap    */
/*    cases (mask_x=1 clears texel bit-3 blocks; offset_x&mask_x ORs    */
/*    its own masked blocks back — the offset is ANDed with the mask     */
/*    BEFORE the 8-texel shift, gpu.cpp:1495).                           */
/*                                                                      */
/*  TEST B — THE 4bpp/8bpp CLUT LOOKUP (rawtex_entry) vs the swan-       */
/*    station VRAM-halfword reference evaluator (gpu_sw_backend.cpp:91- */
/*    113: Palette4Bit fetches VRAM(page_x + u/4, page_y+v) and picks    */
/*    nibble (u%4)*4 — the 1-stbpp STRIDE law, one halfword per 4/2/1    */
/*    texels at 4/8/15bpp; Palette8Bit fetches VRAM(page_x + u/2) byte   */
/*    (u%2)*8): the PoC's TIM-byte form must equal the halfword form on */
/*    every (u,v) of synthetic sheets, WITH the TWIN mask fold applied  */
/*    (gpu_sw_backend.cpp:87-88) — both identity and a folding window.   */
/*    CLUT EDGES: the idx >= clutN short-row hole (the PoC's documented  */
/*    stale-VRAM-as-0x0000 convention; swanstation wraps the u address   */
/*    % VRAM_WIDTH reading stale VRAM — gpu_sw_backend.cpp:96/:111) and  */
/*    the u%4=3 nibble position.                                         */
/*                                                                      */
/*  TEST C — THE GPU 1024x512 PRIMITIVE LIMITS (the w77 law, raster_tri, */
/*    gpu_sw_backend.cpp:452-458): an over-WIDE (>=1024 engine px) and   */
/*    an over-TALL (>=512 engine px) triangle draw NOTHING (the DROP —   */
/*    swanstation's own `return;'), while a triangle merely outside the  */
/*    drawing area (in-limit, off-FB corners) paints its overlap (the   */
/*    SPAN CLIP — DrawSpan :370-382, vertices outside the area are       */
/*    CLIPPED, not dropped; the two laws are distinct and both hold).   */
/*                                                                      */
/*  TEST D — THE DITHER LUT LAW: the PoC's quantize8 chain ==           */
/*    swanstation's ComputeDitherLUT formula (gpu_sw_backend.cpp:60-77:  */
/*    s_dither_lut[dy][dx][value] = clamp5((value + DITHER_MATRIX) >> 3) */
/*    over the full DITHER_LUT_SIZE=512 domain, all 16 cells — the 4x4   */
/*    matrix gpu_types.h:207-210 with the LUT's 512-entry third axis    */
/*    (gpu_sw_backend.h:20-21).                                          */
/*                                                                      */
/* Build:  cc -O2 -std=c99 -Wall -Wextra -o /tmp/w130 tools/tests/w130_clut_texwin_gate.c -lm */
/* Run:    /tmp/w130                                                    */
/* Exit:   0 = all laws hold; non-zero + a FAIL line = a divergence.     */
/* ==================================================================== */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>

/* clampi lives in sh1_platform.c (static, first in the unity TU); the
 * harness provides the same definition ahead of the raster include.  */
static int clampi(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }

/* RawTexInfo is defined in sh1_scene.c:17-26 ahead of sh1_raster.c in
 * the unity TU (fog_poc.c include order); the harness carries the same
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

/* the raster TU's cutscene-UI hook calls sh1_mapmsg_draw_fb, defined
 * later in the unity build; the harness stubs the seam (w128 pattern). */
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
#define CHECK(cond, msg) do { \
    if (!(cond)) { printf("FAIL: %s\n", msg); g_fail = 1; } \
    else          { printf("ok  : %s\n", msg); } \
} while (0)

/* ==================================================================== */
/* TEST A — the TEXWINDOW register decode (gpu.cpp:1480-1499)            */
/* ==================================================================== */
/* an INDEPENDENT re-derivation of swanstation's SetTextureWindow, kept
 * deliberately literal against the source text (the twin formula the
 * gate cross-checks sh1_gpu_texwindow against — a transcription error
 * would have to hit BOTH forms identically to pass):
 *   mask_x = value & 0x1F;  mask_y = (value>>5) & 0x1F;
 *   offset_x = (value>>10) & 0x1F;  offset_y = (value>>15) & 0x1F;
 *   and_x = ~(mask_x * 8);  and_y = ~(mask_y * 8);        (u8)
 *   or_x = (offset_x & mask_x) * 8;  or_y = (offset_y & mask_y) * 8;  */
static void ref_texwindow(uint32_t value,
                          uint8_t *andX, uint8_t *orX,
                          uint8_t *andY, uint8_t *orY) {
    uint32_t v = value & 0xFFFFFu;                 /* TEXTURE_WINDOW_MASK */
    uint32_t mask_x   = v & 0x1Fu;
    uint32_t mask_y   = (v >> 5) & 0x1Fu;
    uint32_t offset_x = (v >> 10) & 0x1Fu;
    uint32_t offset_y = (v >> 15) & 0x1Fu;
    *andX = (uint8_t)(~(mask_x * 8u) & 0xFFu);
    *andY = (uint8_t)(~(mask_y * 8u) & 0xFFu);
    *orX  = (uint8_t)((offset_x & mask_x) * 8u);
    *orY  = (uint8_t)((offset_y & mask_y) * 8u);
}

static void test_texwindow(void) {
    printf("-- TEST A: the TEXWINDOW register decode "
           "(gpu.cpp:1480-1499) --\n");
    /* the battery: the power-on default, every single-field form, the
     * full-word wrap cases, and a set of arbitrary 20-bit patterns    */
    static const uint32_t regs[] = {
        0x00000u,                       /* power-on: identity 255/0      */
        0x0001Fu, 0x00003Fu, 0x007C1Fu, 0x001F1Fu,   /* mask-only forms */
        0x003FFFu, 0x00FC00u, 0x1F0000u, 0x03E000u,  /* offset forms    */
        0x008421u, 0x015555u, 0x00ABCDu, 0x1DEAD0u,
        0x00F1C3u, 0x007A5Fu, 0x1F1F1Fu, 0x0C0C0Cu,
    };
    int all = 1;
    for (size_t k = 0; k < sizeof(regs) / sizeof(regs[0]); k++) {
        uint8_t aX, oX, aY, oY, raX, roX, raY, roY;
        sh1_gpu_texwindow(regs[k], &aX, &oX, &aY, &oY);
        ref_texwindow(regs[k], &raX, &roX, &raY, &roY);
        if (aX != raX || oX != roX || aY != raY || oY != roY) {
            printf("  reg 0x%05x: got {%d,%d,%d,%d} want {%d,%d,%d,%d}\n",
                   regs[k], aX, oX, aY, oY, raX, roX, raY, roY);
            all = 0;
        }
    }
    CHECK(all, "A1 the decode matches the independent SetTextureWindow "
          "re-derivation on the 16-word battery");

    /* the power-on default is the identity window (gpu.cpp:121
     * SetTextureWindow(0) -> and=0xFF, or=0 — the W103 contract)     */
    uint8_t aX, oX, aY, oY;
    sh1_gpu_texwindow(0, &aX, &oX, &aY, &oY);
    CHECK(aX == 0xFF && oX == 0 && aY == 0xFF && oY == 0,
          "A2 reg 0 decodes the identity window 255/0 (the game's own "
          "state — it never queues a DR_TWIN)");

    /* the MASK/OFFSET WRAP cases, hand-computed from the register law:
     *   mask_x=1:   and_x = ~8 = 0xF7 — texel bit 3 (the 8..15 block
     *               positions) is CLEARED, folding u 8..15 -> 0..7 and
     *               u 255 -> 247 (the block wraps within the window).
     *   offset_x=1 + mask_x=1: or_x = (1&1)*8 = 8 — the cleared block
     *               is re-ORed at 8: u 0..7 -> 8..15, u 255 -> 255.
     *   offset_x=3 + mask_x=1: or_x = (3&1)*8 = 8 — the offset is ANDed
     *               with the mask BEFORE the shift (gpu.cpp:1495): the
     *               odd bit DROPS, or stays 8 (NOT 24).                  */
    sh1_gpu_texwindow(0x00001u, &aX, &oX, &aY, &oY);
    CHECK(aX == 0xF7 && oX == 0, "A3 mask_x=1 -> and 0xF7/or 0 (bit-3 "
          "block folding)");
    CHECK(((8 & aX) | oX) == 0 && ((15 & aX) | oX) == 7 &&
          ((255 & aX) | oX) == 247,
          "A4 the fold wraps the 8..15 block to 0..7 (u255 -> 247)");
    sh1_gpu_texwindow(0x00401u, &aX, &oX, &aY, &oY);   /* mask=1, off=1 */
    CHECK(aX == 0xF7 && oX == 8, "A5 mask_x=1 + offset_x=1 -> or 8");
    CHECK(((0 & aX) | oX) == 8 && ((7 & aX) | oX) == 15 &&
          ((255 & aX) | oX) == 255,
          "A6 the offset re-ORs the masked block (u0 -> 8, u255 -> 255)");
    sh1_gpu_texwindow(0x00C01u, &aX, &oX, &aY, &oY);   /* mask=1, off=3 */
    CHECK(oX == 8, "A7 offset_x=3 & mask_x=1 -> or 8: the offset is "
          "ANDed with the mask BEFORE the 8-texel shift (gpu.cpp:1495)");
    /* mask_x=0x1F (the full 5-bit mask): and = ~(0xF8) = 0x07 — only the
     * low 3 texel bits survive; offset 0x1F & 0x1F = 0x1F -> or 0xF8: the
     * window pins EVERY coordinate to 0xF8..0xFF (the 8-texel window)    */
    sh1_gpu_texwindow(0x003FFu, &aX, &oX, &aY, &oY);  /* masks 1F/1F */
    CHECK(aX == 0x07 && aY == 0x07, "A8 mask 0x1F -> and 0x07 (full mask)");
    sh1_gpu_texwindow(0xFFFFFu, &aX, &oX, &aY, &oY);  /* mask+off 1F/1F */
    CHECK(oX == 0xF8 && oY == 0xF8,
          "A9 offset 0x1F -> or 0xF8 (the 8-texel window pin)");
    CHECK(((137 & aX) | oX) == 0xF9,
          "A10 any u folds into the pinned 0xF8..0xFF window (137 -> 0xF9)");
}

/* ==================================================================== */
/* TEST B — the 4bpp/8bpp CLUT lookup + the TWIN mask (rawtex_entry)     */
/* ==================================================================== */
/* the swanstation reference evaluator, built on the VRAM halfword form
 * (gpu_sw_backend.cpp:91-113): a W-texel-wide 4bpp sheet is W/4 HALF-
 * WORDS per row — the "1-stbpp stride" law (one VRAM halfword holds 4
 * texels at 4bpp, 2 at 8bpp, 1 at 15bpp); Palette4Bit reads
 * VRAM(page_x + u/4, page_y + v) and selects nibble (u%4)*4, Palette8Bit
 * reads VRAM(page_x + u/2, ...) and selects byte (u%2)*8. The entry:
 * CLUT[(clut_x + idx) % VRAM_WIDTH] at the fixed clut_y — here the
 * PoC's own contract (idx < clutN; the short row holes at 0x0000).   */
static uint16_t ref_fetch(const uint16_t *vram, int hwW, int u, int v,
                          int bpp, const uint16_t *clut, int clutN) {
    uint16_t hw = vram[(size_t)v * hwW + (size_t)(u / (bpp == 4 ? 4 : 2))];
    int idx = (bpp == 4) ? ((hw >> ((u % 4) * 4)) & 0xF)
                         : ((hw >> ((u % 2) * 8)) & 0xFF);
    return (unsigned)idx < (unsigned)clutN ? clut[idx] : 0x0000;
}

static void test_rawtex(void) {
    printf("-- TEST B: the 4bpp/8bpp CLUT lookup + TWIN "
           "(rawtex_entry, gpu_sw_backend.cpp:87-124) --\n");

    /* ---- a synthetic 4bpp sheet: 32x8 texels = 8 halfwords x 8 rows.
     * The PoC's sheet bytes are the LITTLE-ENDIAN bytes of the SAME
     * halfwords the VRAM reference reads — the two forms must agree on
     * every (u,v).                                                       */
    const int W = 32, H = 8, hwW = W / 4;      /* 4bpp: W/4 halfwords   */
    uint16_t vr[8 * 8];
    uint8_t sheet[8 * 8 * 2];                  /* H rows x W/2 bytes    */
    /* a distinct halfword pattern (deterministic, nibble-visible)      */
    for (int y = 0; y < H; y++)
        for (int x = 0; x < hwW; x++) {
            uint16_t h = (uint16_t)(0x1000u * ((x + 1) % 2) +
                                    (uint16_t)(y * 0x0111u + x * 0x0042u));
            vr[(size_t)y * hwW + x] = h;
            sheet[(size_t)y * W / 2 + x * 2 + 0] = (uint8_t)(h & 0xFF);
            sheet[(size_t)y * W / 2 + x * 2 + 1] = (uint8_t)(h >> 8);
        }
    /* the CLUT: 16 distinct entries (5-bit visible values + STP bits)  */
    uint16_t clut[16];
    for (int k = 0; k < 16; k++)
        clut[k] = (uint16_t)((k * 2 + 1) | ((k & 1) ? 0x8000 : 0));
    RawTexInfo rt;
    memset(&rt, 0, sizeof(rt));
    rt.sheet = sheet; rt.sheetW = W; rt.sheetH = H; rt.bpp = 4;
    rt.clut = clut; rt.clutN = 16; rt.stp = 0;
    rt.andX = 0xFF; rt.orX = 0; rt.andY = 0xFF; rt.orY = 0;

    int all4 = 1;
    for (int v = 0; v < H; v++)
        for (int u = 0; u < W; u++) {
            uint16_t got = rawtex_entry(&rt, u, v);
            uint16_t want = ref_fetch(vr, hwW, u, v, 4, clut, 16);
            if (got != want) { all4 = 0;
                printf("  4bpp mismatch at u=%d v=%d: got %04x want %04x\n",
                       u, v, got, want); }
        }
    CHECK(all4, "B1 4bpp: the TIM-byte nibble fetch == the VRAM halfword "
          "form on all 32x8 (u,v) — the u/4 stride + nibble (u%4)*4 law");
    /* the nibble-position edge: u%4 == 3 (the highest nibble of the
     * halfword) — covered above; assert it explicitly for the record    */
    CHECK(rawtex_entry(&rt, 3, 0) == ref_fetch(vr, hwW, 3, 0, 4, clut, 16),
          "B2 4bpp edge: the u%4==3 nibble position agrees");

    /* ---- the TWIN mask fold through a NON-identity window: mask_x=1
     * (and 0xF7 — the 8-texel block fold) on the same sheet. The
     * reference applies (u&and)|or to the u8 coordinate BEFORE the
     * fetch, exactly gpu_sw_backend.cpp:87-88.                          */
    uint8_t aX, oX, aY, oY;
    sh1_gpu_texwindow(0x00001u, &aX, &oX, &aY, &oY);   /* mask_x=1 */
    rt.andX = aX; rt.orX = oX; rt.andY = aY; rt.orY = oY;
    int allT = 1;
    for (int v = 0; v < H; v++)
        for (int u = 0; u < 256; u++) {
            int fu = (u & aX) | oX, fv = (v & aY) | oY;
            /* the folded coordinate may leave the sheet: the PoC's
             * out-of-sheet hole (rawtex_entry's own guard) — the reference
             * reads the same hole convention (the sheet's VRAM rest is
             * the documented stale-VRAM-as-0x0000 model)                 */
            uint16_t want = (fu < 0 || fu >= W || fv < 0 || fv >= H)
                          ? 0x0000
                          : ref_fetch(vr, hwW, fu, fv, 4, clut, 16);
            uint16_t got = rawtex_entry(&rt, u, v);
            if (got != want) { allT = 0;
                printf("  TWIN mismatch at u=%d v=%d: got %04x want %04x\n",
                       u, v, got, want); }
        }
    CHECK(allT, "B3 the TWIN mask fold: (u&andX)|orX pre-fetch, the "
          "u255->247 block wrap agrees on all 256 u x 8 v");

    /* ---- an 8bpp sheet: 16x4 texels = 8 halfwords x 4 rows; the byte
     * fetch is byte (u%2) of halfword u/2 (the u/2 stride law)          */
    const int W8 = 16, H8 = 4, hwW8 = W8 / 2;
    uint16_t vr8[8 * 4];
    uint8_t sheet8[4 * 16];                     /* H8 rows x W8 bytes  */
    for (int y = 0; y < H8; y++)
        for (int x = 0; x < hwW8; x++) {
            uint16_t h = (uint16_t)(0xC0DEu + y * 0x101u + x * 0x17u);
            vr8[(size_t)y * hwW8 + x] = h;
            sheet8[(size_t)y * W8 + x * 2 + 0] = (uint8_t)(h & 0xFF);
            sheet8[(size_t)y * W8 + x * 2 + 1] = (uint8_t)(h >> 8);
        }
    uint16_t clut8[256];
    for (int k = 0; k < 256; k++)
        clut8[k] = (uint16_t)(k * 131u + 7u);
    memset(&rt, 0, sizeof(rt));
    rt.sheet = sheet8; rt.sheetW = W8; rt.sheetH = H8; rt.bpp = 8;
    rt.clut = clut8; rt.clutN = 256; rt.stp = 0;
    rt.andX = 0xFF; rt.orX = 0; rt.andY = 0xFF; rt.orY = 0;
    int all8 = 1;
    for (int v = 0; v < H8; v++)
        for (int u = 0; u < W8; u++) {
            uint16_t got = rawtex_entry(&rt, u, v);
            uint16_t want = ref_fetch(vr8, hwW8, u, v, 8, clut8, 256);
            if (got != want) { all8 = 0;
                printf("  8bpp mismatch at u=%d v=%d: got %04x want %04x\n",
                       u, v, got, want); }
        }
    CHECK(all8, "B4 8bpp: the TIM-byte fetch == the VRAM halfword form "
          "on all 16x4 (u,v) — the u/2 stride + byte (u%2)*8 law");

    /* ---- THE CLUT EDGE: the short-row hole. An 8bpp row with clutN=16
     * (a hand-trimmed short CLUT): indices 16..255 are OUT of the row —
     * swanstation reads stale VRAM at (clut_x + idx)%1024 (the u-address
     * wrap, gpu_sw_backend.cpp:111); the PoC's documented convention
     * models the stale read as the 0x0000 hole (the TV-paint/TimFile
     * palette precedent, W103). Both model absent data; the gate pins
     * the PoC's own law: idx >= clutN -> 0x0000, ALWAYS.                */
    memset(&rt, 0, sizeof(rt));
    rt.sheet = sheet8; rt.sheetW = W8; rt.sheetH = H8; rt.bpp = 8;
    rt.clut = clut8; rt.clutN = 16; rt.stp = 0;
    rt.andX = 0xFF; rt.orX = 0; rt.andY = 0xFF; rt.orY = 0;
    int holes = 0, nonholes = 0;
    for (int v = 0; v < H8; v++)
        for (int u = 0; u < W8; u++) {
            int idx = (vr8[(size_t)v * hwW8 + u / 2] >> ((u % 2) * 8)) & 0xFF;
            uint16_t got = rawtex_entry(&rt, u, v);
            if (idx >= 16) { if (got == 0x0000) holes++; else nonholes++; }
            else if (got != clut8[idx]) nonholes += 100;   /* in-row must hit */
        }
    CHECK(nonholes == 0 && holes > 0,
          "B5 the CLUT edge: idx >= clutN -> the 0x0000 hole (the PoC's "
          "documented stale-VRAM convention), in-row entries hit");
}

/* ==================================================================== */
/* TEST C — the 1024x512 primitive limits vs the drawing-area clip       */
/* ==================================================================== */
static uint8_t g_tex[2 * 2 * 4];

static void fb_clear(Frame *fb) {
    for (size_t i = 0; i < (size_t)fb->w * fb->h; i++) {
        fb->rgb[i * 3 + 0] = 9; fb->rgb[i * 3 + 1] = 9; fb->rgb[i * 3 + 2] = 9;
        fb->z[i] = 1e30f;
    }
}
static long count_painted(const Frame *fb) {
    long c = 0;
    for (size_t i = 0; i < (size_t)fb->w * fb->h; i++)
        if (fb->z[i] != 1e30f) c++;
    return c;
}

static RVert mkvert(float sx, float sy, float z) {
    RVert v;
    memset(&v, 0, sizeof(v));
    v.sx = sx; v.sy = sy; v.z = z;
    v.u = 0.25f; v.v = 0.25f;
    v.vcol[0] = v.vcol[1] = v.vcol[2] = 240;
    v.ocol[0] = v.ocol[1] = v.ocol[2] = 0;
    return v;
}

static RenderOpts g_opts = { 1, 1, 0 };   /* ps1 + dither, affine UV */

static void test_limits(void) {
    printf("-- TEST C: the 1024x512 primitive limits + the area clip "
           "(raster_tri, gpu_sw_backend.cpp:452-458/:370-382) --\n");
    /* W188 (RND1): #883's raster_tri signature grew the diagRule param
     * (the W182 #823 quad-split diagonal law) — this gate's four call
     * sites were never updated, so it stopped COMPILING on main (the
     * same API-drift class the W183 battery found in the w179 blend
     * harness, repaired at #889).  Every call here is a STANDALONE
     * triangle (not an emission-contract quad half), so the correct
     * rule is DIAG_OFF — the pure GPU top-left fill law, per the enum's
     * own contract at sh1_raster.c:589-595 ("DIAG_OFF at every non-quad
     * caller keeps the pure top-left law").  zSlab stays -1.0f (no flat
     * per-quad OTZ slab — the W128-D law is a quad-site concern).      */
    Frame fb;
    frame_alloc(&fb, 320, 224);

    /* the OVER-WIDE drop: engine corners -560..+560 output px = the
     * engine-lattice pair (-720,+400) — a 1120-px pairwise span >= 1024
     * (the corners stay inside the 11-bit load window [-1024,1023], so
     * no w90e wrap interferes with the size test)                       */
    fb_clear(&fb);
    {
        RVert A = mkvert(-560.0f,  80.0f, 3.0f);
        RVert B = mkvert( 560.0f,  80.0f, 3.0f);
        RVert C = mkvert(   0.0f, 200.0f, 3.0f);
        raster_tri(&fb, &A, &B, &C, g_tex, 2, 2, NULL, RP_OPAQUE,
                   &g_opts, 1, 1, 1.0f, 1.0f, -1.0f, DIAG_OFF);
        CHECK(count_painted(&fb) == 0, "C1 the over-WIDE (>=1024 engine px) "
              "triangle draws NOTHING — swanstation's own `return;' "
              "(gpu_sw_backend.cpp:456-458), the DROP not the clip");
    }
    /* the OVER-TALL drop: a 540-px engine y span (>= 512)              */
    fb_clear(&fb);
    {
        RVert A = mkvert(100.0f, -260.0f, 3.0f);
        RVert B = mkvert(120.0f, -260.0f, 3.0f);
        RVert C = mkvert(110.0f,  280.0f, 3.0f);
        raster_tri(&fb, &A, &B, &C, g_tex, 2, 2, NULL, RP_OPAQUE,
                   &g_opts, 1, 1, 1.0f, 1.0f, -1.0f, DIAG_OFF);
        CHECK(count_painted(&fb) == 0, "C2 the over-TALL (>=512 engine px) "
              "triangle draws NOTHING (the span >= MAX_PRIMITIVE_HEIGHT)");
    }
    /* the drawing-area CLIP (NOT the drop): an in-limit triangle whose
     * corners sit OUTSIDE the 320x224 framebuffer — swanstation clamps
     * the SPAN to the drawing area (DrawSpan :370-382: the x span
     * clipped to [left,right], the rows to [top,bottom]) and the pixel
     * walk below does the same: the overlap PAINTS, the rest clips.     */
    fb_clear(&fb);
    {
        RVert A = mkvert(-40.0f,  80.0f, 3.0f);
        RVert B = mkvert( 40.0f,  80.0f, 3.0f);
        RVert C = mkvert(  0.0f, 200.0f, 3.0f);
        raster_tri(&fb, &A, &B, &C, g_tex, 2, 2, NULL, RP_OPAQUE,
                   &g_opts, 1, 1, 1.0f, 1.0f, -1.0f, DIAG_OFF);
        long n = count_painted(&fb);
        CHECK(n > 500, "C3 the out-of-area in-limit triangle paints its "
              "OVERLAP (the span clip — clamped, not dropped)");
        CHECK(fb.z[(size_t)100 * fb.w + 20] != 1e30f &&
              fb.z[(size_t)100 * fb.w + 10] != 1e30f,
              "C4 the clipped triangle's on-screen body is covered");
        /* nothing painted at a row OUTSIDE the triangle's y span        */
        CHECK(fb.z[(size_t)20 * fb.w + 20] == 1e30f,
              "C5 the area clip leaves rows outside the triangle clear");
    }
    /* the boundary is EXACT: 1023-px wide draws, 1024-px does not
     * (the >= in gpu_sw_backend.cpp:452: `>= MAX_PRIMITIVE_WIDTH')     */
    fb_clear(&fb);
    {
        RVert A = mkvert(-463.5f, 100.0f, 3.0f);
        RVert B = mkvert( 559.5f, 100.0f, 3.0f);
        RVert C = mkvert(   48.0f, 200.0f, 3.0f);
        /* engine pairwise span: (559.5-160) - (-463.5-160) = 1023.0     */
        raster_tri(&fb, &A, &B, &C, g_tex, 2, 2, NULL, RP_OPAQUE,
                   &g_opts, 1, 1, 1.0f, 1.0f, -1.0f, DIAG_OFF);
        CHECK(count_painted(&fb) > 0, "C6 a 1023-px engine span still "
              "draws (the limit is >=, 1024 — gpu_types.h:16)");
    }
    free(fb.rgb); free(fb.z);
}

/* ==================================================================== */
/* TEST D — the dither LUT law (quantize8 == ComputeDitherLUT)           */
/* ==================================================================== */
static void test_dither(void) {
    printf("-- TEST D: the dither LUT (quantize8 vs gpu_sw_backend.cpp:"
           "60-77 ComputeDitherLUT) --\n");
    /* swanstation's LUT: s_dither_lut[dy][dx][value] =
     *   clamp5((value + DITHER_MATRIX[dy][dx]) >> 3),
     * DITHER_LUT_SIZE = 512 (gpu_sw_backend.h:20-21), the matrix 4x4
     * (gpu_types.h:207-210). The PoC's chain: quantize8(c,d,x,y) =
     * clamp(c + D, 0, 255) then the caller's >>3 — prove output
     * equality over the FULL 512-value domain x all 16 cells.          */
    int all = 1;
    for (int dy = 0; dy < 4; dy++)
        for (int dx = 0; dx < 4; dx++)
            for (int value = 0; value < 512; value++) {
                int d = DITHER4[dy][dx];
                int shifted = (value + d) >> 3;   /* C arithmetic shift */
                int want = shifted < 0 ? 0 : (shifted > 31 ? 31 : shifted);
                int got = quantize8(value, 1, dx, dy) >> 3;
                if (got != want) { all = 0;
                    printf("  dither mismatch dy=%d dx=%d v=%d: got %d "
                           "want %d\n", dy, dx, value, got, want); }
            }
    CHECK(all, "D1 quantize8+>>3 == clamp5((v+D)>>3) on all 512 values x "
          "16 cells (the full [4][4][512] LUT domain, ComputeDitherLUT)");
    /* the dither-OFF entries (gpu_sw_backend.cpp:133-134's (2,3) idle
     * cell): the LUT is bypassed — plain truncation                  */
    CHECK(quantize8(200, 0, 0, 0) == 200,
          "D2 dither off: quantize8 is the identity (the LUT bypass)");
    /* the matrix itself is the GPU's own (gpu_types.h:207-210)          */
    CHECK(DITHER4[0][0] == -4 && DITHER4[0][1] == 0 && DITHER4[0][2] == -3 &&
          DITHER4[0][3] == 1 && DITHER4[1][0] == 2 && DITHER4[1][1] == -2 &&
          DITHER4[1][2] == 3 && DITHER4[1][3] == -1 && DITHER4[2][0] == -3 &&
          DITHER4[2][1] == 1 && DITHER4[2][2] == -4 && DITHER4[2][3] == 0 &&
          DITHER4[3][0] == 3 && DITHER4[3][1] == -1 && DITHER4[3][2] == 2 &&
          DITHER4[3][3] == -2,
          "D3 the 4x4 DITHER_MATRIX values are gpu_types.h:207-210 "
          "verbatim (the task's '5x4' LUT is the 4x4 matrix + the "
          "512-entry third axis)");
}

int main(void) {
    for (int i = 0; i < 2 * 2 * 4; i++) g_tex[i] = 255;
    printf("== W130 CLUT/TEXWINDOW/GPU-limits/dither law harness "
           "(src/sh1_raster.c) ==\n");
    test_texwindow();
    test_rawtex();
    test_limits();
    test_dither();
    if (g_fail) {
        printf("== W130 harness: FAIL — a law divergence ==\n");
        return 1;
    }
    printf("== W130 harness: PASS — the TEXWINDOW register decode, the "
           "4bpp/8bpp CLUT stride+TWIN laws, the 1024x512 drop vs the "
           "area clip, and the dither LUT all hold ==\n");
    return 0;
}
