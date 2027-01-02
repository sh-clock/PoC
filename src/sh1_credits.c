/* ==================================================================== */
/* sh1_credits.c — the Silent Hill 1 (PS1) STAFF ROLL port (W222-A4)     */
/* ==================================================================== */
/*
 * PORTS, verbatim, the engine's credits roll:
 *   screens/stf_roll/credits.c — func_801E2E28 (the per-ending seed
 *   math), func_801E2ED8 (the XA start + scroll-clock seed), func_801E2FC0
 *   (the handoff gate), GameState_Credits_Update's 3 phases (:144-157),
 *   func_801E342C (the roll step machine + the 512x2 top tile), and
 *   func_801E3684 (THE SCROLLER: the fixed-point line index, the y law,
 *   the 3-pass ghost draw), plus Credits_TextDraw's control-code law
 *   (:1001-1181) and Credits_TextPositionSet/ColorSet/BlendSet.
 *   The walk tail: map7_s03_3.c:7348 (the ending event fn tail — case 10
 *   GameFs_StfRollBinLoad, case 13/15 func_801E2E28/ED8) and :8321 (the
 *   credits handoff fn — StfRollBinLoad + 2E28 + 2ED8 for the Bad
 *   endings, then func_801E2FC0 -> Game_StateSetNext(GameState_Credits),
 *   EventFlag_588, back to SysState_Gameplay).  The post-roll tail:
 *   func_800E9C28 (map7_s03_3.c:8360+: Bgm_CrossfadeToTrack(Track5),
 *   isNextFearMode, SysState_StatusMenu — the CS-5 F2 ledger row).
 *
 * THE COORDINATE LAW.  The engine rolls in the 512x448 interlaced mode
 * (Screen_Init(512,true), credits.c:215; the RectInterlacedClear(0,32,
 * 512,448) black fill, :205-207).  All positions are CENTER-relative:
 * the drawing offset is the center of the 448-row draw area (GsDefDisp-
 * Buff2(0,32,0,32) — draw area {0,32,512,448}, center (256,256); the
 * same center-origin space sh1_glyph.c documents), so the roll's y runs
 * -224..+223 and its x -256..+255.  The PoC's frame is the 320x224-class
 * raster; this port maps the 512x448 roll with the UNIFORM scale h/448
 * (the W80 PAR law: the 512x448 credits present at PAR 1.1667, the PoC's
 * own raster at 0.9333 — uniform scaling keeps the glyph aspect square;
 * the 512/448 > w/h width surplus letterboxes as black side bars).
 *
 * THE CLOCK.  D_800C48F0 accumulates VBLANKS (GameState_Credits_Update
 * :152, g_IntervalVBlanks=1 = the 60 Hz tick, :217); SECONDS_TO_FRAMES
 * is the 60 Hz regional rate (fixed_point.h:95 — field_4 = 140 s = 8400,
 * and the finish condition below closes exactly at field_4, the
 * consistency proof).  The scroller doubles it (temp_v1 = clock*2,
 * :457) — the pixel-space clock.  This port derives the clock from the
 * session time (60 per second, held on pause with the cutscene clock —
 * W112-H's law), so every presentation rate shows the same roll.
 *
 * THE SCROLL LAW (func_801E3684, cited per line):
 *   firstIdx = max(0, ((2*clock - 504) * rate) >> 16)        (:457-466)
 *   lastIdx  = min(399, (2*clock * rate) >> 16)              (:468-473)
 *   y(first) = firstIdx*lineStep - 2*clock + 240             (:475)
 *   lines    = lastIdx - firstIdx + 1                        (:476)
 *   tailY    = tailBase - 2*clock + 240                      (:478-479)
 *   (line k's y = k*lineStep - 2*clock + 240; SCREEN_HEIGHT=240,
 *   screen/data.h:12)
 *   when tailY < 240 the KCET tail line draws at tailY too
 *   (:480-491, clamped to -24, finished when < -23);
 *   3 passes: ghost at y-1 and y+1 (semiTrans blend 1 = B+F, color
 *   Q8(0.19)=48), then the solid pass at y (color Q8(0.2525)=64)
 *   (:498-525).
 * The seed math (func_801E2E28 :70-77):
 *   lineStep = (2*len - 504) / 400
 *   tailBase = lineStep*400 + 480
 *   rate     = 0x10000 / lineStep
 *
 * HONEST SUBSTITUTIONS (each disclosed at its site):
 *  - FONT24.TIM (the roll's own 24x24 atlas, TIM/FONT24.TIM,
 *    file_table.USA.inc:1849) is NOT in the staged rip (the local
 *    sh1_assets carries VIN/ only) — the loader probes the rip-dir law
 *    (glbdir/TIM, glbdir, glbdir/1ST, TIM, 1ST, input/anim, input, .)
 *    and, absent it, renders the same law with the FONT16.TIM 12x16
 *    atlas scaled 2x (24x32 cells).  charCodes outside FONT16's 84
 *    glyphs (33..38, 123..132) advance but draw nothing (a one-time
 *    warning names them); the KCET logo run (160..175/184..190) draws
 *    through the engine's OWN ASCII mapping D_801E5E5C/D_801E5E6C
 *    (credits.c:405-415 — the 3D path's mapping).
 *  - The XA "wait XaPlaying" gate (func_801E2ED8 case 2) is collapsed
 *    to the fire tick: the port's synchronous fire writes the stream
 *    state the same tick (the W183-F3 law — Sd_AudioStreamingCheck
 *    reads XaPlaying THIS tick, sd_call.c:840), so the scroll clock
 *    seeds at scrollDelay on the fire.
 *  - The 512x448 interlaced ScanlineClear/Screen_Init pair is the
 *    uniform-scale mapping above (the PoC's own raster stays
 *    progressive; --interlace presents the 448-row weave, W80).
 *  - The VRAM StoreImage/LoadImage save-restore rects (:185-187/:265-
 *    267) have no PoC equivalent (one raster, nothing behind the roll
 *    to restore) — logged at phase entry, not modeled.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>
#include <sys/stat.h>

#include "sh1_log.h"
#include "sh1_credits.h"
#include "sh1_credits_data.h"

/* the XA fire (sh1_audio.c — the dialogue machinery; xaIdx = sfxId &
 * 0xFFF, the volume law's own 723/724/725 cases, sh1_audio.c:5130) */
extern int sh1_audio_dialogue_xa_fire(int sfxId);
extern const char *sh1_main_glb_dir(void);

/* ==================================================================== */
/* THE ENGINE TABLES (credits.c verbatim)                                */
/* ==================================================================== */

/* SECONDS_TO_FRAMES = sec * 60 (the NTSC vblank rate, fixed_point.h:95
 * "Frames at 50/60 FPS" — the consistency proof in the banner) */
#define CR_SECONDS_TO_FRAMES(sec) ((sec) * 60)

typedef struct {
    int xaSfxId;
    int scrollDelay;   /* the clock seed when the XA starts (60 Hz)  */
    int field_4;       /* the roll length (60 Hz vblanks)            */
} CrEndingParams;

/* D_801E5558[6] — credits.c:17-54 */
static const CrEndingParams CR_ENDINGS[6] = {
    { 725, CR_SECONDS_TO_FRAMES(0),  CR_SECONDS_TO_FRAMES(145) }, /* 0: unused  */
    { 723, -CR_SECONDS_TO_FRAMES(40), CR_SECONDS_TO_FRAMES(140) }, /* GoodPlus  */
    { 724, -CR_SECONDS_TO_FRAMES(15), CR_SECONDS_TO_FRAMES(145) }, /* Good      */
    { 725, -CR_SECONDS_TO_FRAMES(3),  CR_SECONDS_TO_FRAMES(142) }, /* BadPlus   */
    { 726, -CR_SECONDS_TO_FRAMES(3),  CR_SECONDS_TO_FRAMES(147) }, /* Bad       */
    { 726, -CR_SECONDS_TO_FRAMES(2),  CR_SECONDS_TO_FRAMES(140) }, /* UFO       */
};

/* g_Credits_Colors[7] — credits.c:385-403.  The words are COLOR_RGBC
 * (code 0x64 = the SPRT packet code; the RGB below is the unpacked
 * (r,g,b) of each word, 0x64FF0000 = (0,0,255) blue .. white). */
static const unsigned char CR_COLORS[7][3] = {
    {   0,   0, 255 },  /* 1 blue    0x64FF0000 */
    { 255,   0,   0 },  /* 2 red     0x640000FF */
    { 255,   0, 255 },  /* 3 magenta 0x64FF00FF */
    {   0, 255,   0 },  /* 4 green   0x6400FF00 */
    {   0, 255, 255 },  /* 5 cyan    0x64FFFF00 */
    { 255, 255,   0 },  /* 6 yellow  0x6400FFFF */
    { 255, 255, 255 },  /* 7 white   0x64FFFFFF */
};

/* D_801E5E5C/D_801E5E6C — the KCET-logo glyph codes -> the normal font's
 * charCodes (credits.c:405-415; the 3D path maps them, this port reuses
 * the mapping for the FONT24-less fallback) */
static const unsigned char CR_KCET_MAP0[16] = {
    0x7F, '1', '9', 'A', 'C', 'D', 'E', 'G',
    'H', 'I', 'K', 'L', 'M', 'N', 'O', 'P'
};
static const unsigned char CR_KCET_MAP1[7] = {
    '.', 'Y', 'V', 'U', 'T', 'S', 'R'
};

/* ==================================================================== */
/* MODULE STATE — the engine's own variables, verbatim roles             */
/* ==================================================================== */

enum CrPhase {
    CR_IDLE = 0,      /* not armed                                     */
    CR_PENDING,       /* armed, waiting the handoff gate (func_801E2FC0)*/
    CR_SETUP,         /* func_801E3124: the 1 s settle                 */
    CR_ROLL,          /* func_801E342C: the scroller                   */
    CR_DONE           /* the func_800E9C28 tail fired                  */
};

static struct {
    int      phase;
    int      endingIdx;      /* D_801E5E8C                              */
    int      clock;          /* D_800C48F0 (60 Hz vblanks)              */
    int      lineStep;       /* D_801E5E7C                              */
    int      rate;           /* D_801E5E80 (16.16 of 1/lineStep)        */
    int      tailBase;       /* D_801E5E84                              */
    int      settle;         /* D_801E5E74 (setup: 60)                  */
    int      tail;           /* D_801E5E78 (the 3 s end fade: 180)      */
    int      rollStep;       /* func_801E342C's gameStateSteps[1]       */
    double   tAnchor;        /* the session time the clock was seeded   */
    int      clockAnchor;    /* the clock value at tAnchor              */
    short    widths[256];    /* the LIVE widths copy (the centering
                              * codes mutate it — credits.c:1133-1136)  */
    int      skipEnabled;    /* the extraOptions skip-unlock bit        */
    /* the fallback font */
    int      fontLoaded;     /* 0 none, 1 FONT24, 2 FONT16-2x           */
    uint16_t clut[16];
    int      atlasW, atlasH;
    uint8_t *atlas;          /* expanded 4bpp nibble indices, atlasW*atlasH */
    int      warnedGap;
} cr;

/* ==================================================================== */
/* THE FONT LOAD — FONT24.TIM (the roll's own) else FONT16.TIM 2x        */
/* ==================================================================== */

static uint8_t *cr_read_file(const char *path, long *lenOut) {
    struct stat st;
    FILE *f;
    long sz;
    uint8_t *d;
    if (stat(path, &st) != 0 || !S_ISREG(st.st_mode)) return NULL;
    f = fopen(path, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END); sz = ftell(f); fseek(f, 0, SEEK_SET);
    if (sz <= 0) { fclose(f); return NULL; }
    d = (uint8_t *)malloc((size_t)sz);
    if (!d) { fclose(f); return NULL; }
    if (fread(d, 1, (size_t)sz, f) != (size_t)sz) { free(d); fclose(f); return NULL; }
    fclose(f);
    if (lenOut) *lenOut = sz;
    return d;
}

/* a 4bpp-CLUT TIM parse (the sh1_glyph.c discipline: magic/flag gates,
 * block bounds vs the file length, w counts VRAM halfwords) */
static int cr_tim_parse(const uint8_t *d, long sz) {
    long o = 0;
    uint32_t magic, flag;
    if (sz < 8) return 0;
    magic = d[0] | (d[1] << 8) | ((uint32_t)d[2] << 16) | ((uint32_t)d[3] << 24);
    if (magic != 0x00000010) return 0;
    flag = d[4] | (d[5] << 8) | ((uint32_t)d[6] << 16) | ((uint32_t)d[7] << 24);
    o = 8;
    if (flag & 8) { /* the CLUT block */
        uint32_t bsz = d[o] | (d[o+1] << 8) | ((uint32_t)d[o+2] << 16) | ((uint32_t)d[o+3] << 24);
        int cx, cy, cw, ch, i;
        if (bsz < 12 || o + (long)bsz > sz) return 0;  /* bsz counts
         * the whole block INCLUDING itself (FONT16.TIM: clut 44 = 4+8+
         * 32, pixel 8204 = 4+8+8192 — the byte-probe at the boundary) */
        cx = d[o+4] | (d[o+5] << 8); cy = d[o+6] | (d[o+7] << 8);
        cw = d[o+8] | (d[o+9] << 8); ch = d[o+10] | (d[o+11] << 8);
        (void)cx; (void)cy;
        if (cw * ch < 16 || o + 12 + 2L * cw * ch > sz) return 0;
        for (i = 0; i < 16; i++) {
            int ex = i % cw, ey = i / cw;
            long p = o + 12 + 2L * (ey * cw + ex);
            cr.clut[i] = (uint16_t)(d[p] | (d[p+1] << 8));
        }
        o += (long)bsz;          /* the self-inclusive advance             */
    } else {
        return 0;   /* the fonts are CLUT TIMs                          */
    }
    {   /* the pixel block */
        uint32_t bsz = d[o] | (d[o+1] << 8) | ((uint32_t)d[o+2] << 16) | ((uint32_t)d[o+3] << 24);
        int px, py, pw, ph, x, y;
        if (bsz < 12 || o + (long)bsz > sz) return 0;   /* self-inclusive */
        px = d[o+4] | (d[o+5] << 8); py = d[o+6] | (d[o+7] << 8);
        pw = d[o+8] | (d[o+9] << 8); ph = d[o+10] | (d[o+11] << 8);
        (void)px; (void)py;
        if (pw < 1 || ph < 1 || (long)pw * 2 * ph > sz) return 0;
        cr.atlasW = pw * 4;   /* 4bpp: w counts VRAM halfwords           */
        cr.atlasH = ph;
        cr.atlas = (uint8_t *)malloc((size_t)cr.atlasW * cr.atlasH);
        if (!cr.atlas) return 0;
        for (y = 0; y < ph; y++) {
            const uint8_t *row = d + o + 12 + (long)y * pw * 2;
            for (x = 0; x < cr.atlasW; x++) {
                int byte = row[x >> 1];
                cr.atlas[y * cr.atlasW + x] = (x & 1) ? (byte >> 4) : (byte & 0xF);
            }
        }
        return 1;
    }
}

static int cr_probe_tim(const char *base, char *out, size_t outSz) {
    const char *glbDir = sh1_main_glb_dir();
    if (!glbDir || !glbDir[0]) glbDir = ".";
    static char a[600], b[600], c[600];
    const char *cands[9];
    int n = 0;
    snprintf(a, sizeof a, "%s/TIM", glbDir);
    snprintf(b, sizeof b, "%s", glbDir);
    snprintf(c, sizeof c, "%s/1ST", glbDir);
    cands[n++] = a; cands[n++] = b; cands[n++] = c;
    cands[n++] = "TIM"; cands[n++] = "1ST";
    cands[n++] = "input/anim"; cands[n++] = "input"; cands[n++] = ".";
    for (int i = 0; i < n; i++) {
        struct stat st;
        snprintf(out, outSz, "%s/%s.TIM", cands[i], base);
        if (stat(out, &st) == 0 && S_ISREG(st.st_mode)) return 1;
    }
    return 0;
}

static void cr_font_load(void) {
    char path[600];
    long sz;
    uint8_t *d;
    if (cr.fontLoaded) return;
    if (cr_probe_tim("FONT24", path, sizeof path) && (d = cr_read_file(path, &sz))) {
        if (cr_tim_parse(d, sz)) {
            free(d);
            cr.fontLoaded = 1;
            LOG_INFO("[credits] FONT24.TIM loaded (%s) — the roll's own 24x24 atlas\n",
                     path);
            return;
        }
        free(d);
    }
    if (cr_probe_tim("FONT16", path, sizeof path) && (d = cr_read_file(path, &sz))) {
        if (cr_tim_parse(d, sz)) {
            free(d);
            cr.fontLoaded = 2;
            LOG_WARN("[credits] FONT24.TIM not staged — the FONT16.TIM 12x16 atlas "
                     "at 2x substitutes (the 24x24 law, the glyph bitmap not: "
                     "TIM/FONT24.TIM, file_table.USA.inc:1849, is not in the rip)\n");
            return;
        }
        free(d);
    }
    cr.fontLoaded = -1;
    LOG_WARN("[credits] no font TIM staged — the roll draws positions only "
             "(stage FONT24.TIM per the rip's TIM/ dir law)\n");
}

/* ==================================================================== */
/* THE TEXT STATE + Credits_TextDraw's control-code law                  */
/* ==================================================================== */

typedef struct {
    int  x, y;          /* the pen, CENTER-relative                    */
    int  leftMargin;    /* the \r/\n restore                          */
    int  lineHeight;    /* the string-internal leading (24)           */
    int  r, g, b;       /* the modulate color (Q8 of the engine)      */
    int  semiTrans;     /* the ghost passes                            */
} CrTextState;

static CrTextState crText;

/* Credits_TextPositionSet — credits.c:958-963 */
static void cr_text_position_set(int x, int y) {
    crText.x = x; crText.y = y; crText.leftMargin = x;
}

/* Credits_TextColorSet — credits.c:965-968 (the Q8 color words; the
 * modulate neutral is 128, the effective out = texel*C/128) */
static void cr_text_color_set(int r, int g, int b) {
    crText.r = r; crText.g = g; crText.b = b;
}

/* Credits_TextBlendSet — credits.c:975-999 (semiTrans + blend 1) */
static void cr_text_blend_set(int semiTrans, int blend) {
    (void)blend;   /* blend 1 = B+F — the ghost add below              */
    crText.semiTrans = semiTrans ? 1 : 0;
}

/* the frame binding, set per sh1_credits_frame */
static int    crFbW, crFbH;
static uint8_t *crFbRgb;
static double crScale;      /* h/448, the uniform law                   */
static int    crXOff;       /* the letterbox bar (512*scale - w)/2      */

/* engine center-relative (x,y) + a cell (cw x ch at scale) -> the
 * framebuffer rect; returns 0 when fully off-raster */
static int cr_map_rect(int x, int y, int cw, int ch,
                       int *ox, int *oy, int *ow, int *oh) {
    double fx = (x + 256.0) * crScale + crXOff;
    double fy = (y + 224.0) * crScale;
    *ox = (int)floor(fx); *oy = (int)floor(fy);
    *ow = (int)ceil(cw * crScale); *oh = (int)ceil(ch * crScale);
    if (*ox >= crFbW || *oy >= crFbH || *ox + *ow <= 0 || *oy + *oh <= 0)
        return 0;
    return 1;
}

/* one glyph cell: sample the atlas (u,v,srcW x srcH) into the mapped
 * rect (ow x oh), the modulate + blend laws per pixel */
static void cr_cell_draw(int x, int y, int cw, int ch,
                         int u, int v, int srcW, int srcH) {
    int ox, oy, ow, oh, ix, iy;
    if (!cr.atlas) return;
    if (u < 0 || v < 0 || u + srcW > cr.atlasW || v + srcH > cr.atlasH) return;
    if (!cr_map_rect(x, y, cw, ch, &ox, &oy, &ow, &oh)) return;
    for (iy = 0; iy < oh; iy++) {
        int sy = oy + iy;
        if (sy < 0 || sy >= crFbH) continue;
        for (ix = 0; ix < ow; ix++) {
            int sx = ox + ix;
            int tu, tv, nib;
            uint16_t cv;
            int tr5, tg5, tb5, mr, mg, mb;
            uint8_t *p;
            if (sx < 0 || sx >= crFbW) continue;
            tu = u + ix * srcW / ow;
            tv = v + iy * srcH / oh;
            nib = cr.atlas[tv * cr.atlasW + tu];
            cv = cr.clut[nib];
            if (cv == 0x0000) continue;   /* the CLUT-transparency rule */
            tr5 = (cv & 0x1F) << 3; if (tr5) tr5 |= 7;
            tg5 = ((cv >> 5) & 0x1F) << 3; if (tg5) tg5 |= 7;
            tb5 = ((cv >> 10) & 0x1F) << 3; if (tb5) tb5 |= 7;
            /* the SPRT modulate (out = T*C/128, 5-bit clamp then 8-bit) */
            mr = (tr5 * crText.r) >> 7; if (mr > 255) mr = 255;
            mg = (tg5 * crText.g) >> 7; if (mg > 255) mg = 255;
            mb = (tb5 * crText.b) >> 7; if (mb > 255) mb = 255;
            p = crFbRgb + (sy * crFbW + sx) * 3;
            if (crText.semiTrans) {       /* blend 1: B+F, saturated    */
                p[0] = (uint8_t)(p[0] + mr > 255 ? 255 : p[0] + mr);
                p[1] = (uint8_t)(p[1] + mg > 255 ? 255 : p[1] + mg);
                p[2] = (uint8_t)(p[2] + mb > 255 ? 255 : p[2] + mb);
            } else {
                p[0] = (uint8_t)mr; p[1] = (uint8_t)mg; p[2] = (uint8_t)mb;
            }
        }
    }
}

/* the missing-glyph reporter (the FONT16 fallback's coverage gap) */
static void cr_warn_gap(int code) {
    static int named[256];
    if (cr.warnedGap || named[code]) return;
    named[code] = 1;
    if (!cr.warnedGap) {
        cr.warnedGap = 1;
        LOG_WARN("[credits] charCodes outside the FONT16 fallback (33..38, "
                 "123..132) advance but draw no glyph — stage FONT24.TIM "
                 "for the full atlas\n");
    }
}

/* Credits_TextDraw — credits.c:1001-1181, the control-code law verbatim
 * (the widths mutation, the centering scan, the KCET runs, the offsets) */
static void cr_text_draw(const unsigned char *str) {
    int textX = crText.x, textY = crText.y;
    int leftMargin = crText.leftMargin;
    int lineHeight = crText.lineHeight;
    const unsigned char *strPtr = str;
    unsigned int charCode;
    if (!str) return;
    charCode = *strPtr;
    while (charCode != 0) {
        int charWidth = cr.widths[charCode];
        if (charCode >= 33 && charCode < 133) {
            /* the 24x24 grid: idx = code-'!', col = idx%10, row = idx/10
             * (credits.c:1052-1059 — u = col*24, v = row*24) */
            int idx = (int)charCode - 33;
            int col = idx % 10, row = idx / 10;
            if (cr.fontLoaded == 1) {
                cr_cell_draw(textX, textY, 24, 24, col * 24, row * 24, 24, 24);
            } else if (cr.fontLoaded == 2) {
                if (charCode >= 39 && charCode < 123) {
                    /* FONT16: 84 glyphs from '\'' (39), 21 cols of 12
                     * across 4 pages (the page stride 256 texels —
                     * sh1_glyph.c:22-25/:90-104) — drawn 2x (24x32) */
                    int g = (int)charCode - 39;
                    cr_cell_draw(textX, textY, 24, 32,
                                 (g % 21) * 12 + (g / 21) * 256, 0, 12, 16);
                } else {
                    cr_warn_gap((int)charCode);
                }
            } else {
                cr_warn_gap((int)charCode);
            }
        } else if (charCode >= 160 && charCode < 176) {
            int idx = (int)charCode - 160;   /* credits.c:1067-1077     */
            if (cr.fontLoaded == 1) {
                /* the 16x16 KCET cells: u=240, v=idx*16 (:1073-1075)  */
                cr_cell_draw(textX, textY + 4, 16, 16, 240, idx * 16, 16, 16);
            } else {
                unsigned int mc = CR_KCET_MAP0[idx];
                if (mc >= 39 && mc < 123 && cr.fontLoaded == 2) {
                    int g = (int)mc - 39;
                    cr_cell_draw(textX, textY + 4, 24, 32,
                                 (g % 21) * 12 + (g / 21) * 256, 0, 12, 16);
                }
            }
        } else if (charCode >= 184 && charCode < 191) {
            int idx = (int)charCode - 184;   /* credits.c:1080-1091     */
            if (cr.fontLoaded == 1) {
                /* u=128, v=240+idx*16 (:1086-1088)                    */
                cr_cell_draw(textX, textY + 4, 16, 16, 128, 240 + idx * 16, 16, 16);
            } else {
                unsigned int mc = CR_KCET_MAP1[idx];
                if (mc >= 39 && mc < 123 && cr.fontLoaded == 2) {
                    int g = (int)mc - 39;
                    cr_cell_draw(textX, textY + 4, 24, 32,
                                 (g % 21) * 12 + (g / 21) * 256, 0, 12, 16);
                }
            }
        } else if (charCode >= 1 && charCode < 8) {
            /* the color codes — g_Credits_Colors (credits.c:1093-1096) */
            crText.r = CR_COLORS[charCode - 1][0];
            crText.g = CR_COLORS[charCode - 1][1];
            crText.b = CR_COLORS[charCode - 1][2];
        } else if (charCode >= 208 && charCode < 216) {
            /* the centering code: scan ahead, sum widths, write the
             * half/full/-half/-full slots (credits.c:1098-1137)        */
            const unsigned char *scanPtr = strPtr + 1;
            int widthSum = 0;
            for (;;) {
                unsigned int nextChar = *scanPtr++;
                if (nextChar == (charCode + 8) || nextChar == charCode ||
                    nextChar == 10 || nextChar == 13 || nextChar == 12)
                    break;
                if ((nextChar >= 240 && nextChar < 248) ||
                    (nextChar >= 248 && nextChar < 256) ||
                    (nextChar >= 224 && nextChar < 232) ||
                    (nextChar >= 232 && nextChar < 240))
                    continue;
                widthSum += cr.widths[nextChar];
            }
            cr.widths[charCode + 16] = (short)(widthSum / 2);
            cr.widths[charCode + 32] = (short)(-(widthSum / 2));
            cr.widths[charCode + 24] = (short)widthSum;
            cr.widths[charCode + 40] = (short)-widthSum;
        }
        /* the offsets switch (credits.c:1141-1168) */
        switch ((int)charCode) {
        case 10: textX = leftMargin; textY += lineHeight; break;  /* \n  */
        case 11: textY += lineHeight; break;                      /* \v  */
        case 13: textX = leftMargin; break;                       /* \r  */
        case 12: textX = crText.x; textY = crText.y; break;       /* \f  */
        default: textX += charWidth; break;
        }
        strPtr++;
        charCode = *strPtr;
    }
    crText.x = textX;
    crText.y = textY;
}

/* ==================================================================== */
/* THE SEED + THE STATE MACHINE                                          */
/* ==================================================================== */

/* func_801E2E28 — credits.c:62-78 (the per-ending seed math) */
static void cr_seed(int idx) {
    int var1, var0;
    cr.endingIdx = idx;
    /* Sd_XaPreLoadAudioPreTaskAdd — the port's fire does the preload +
     * play in one synchronous step (see the XA fire below) */
    var1 = (CR_ENDINGS[idx].field_4 * 2) - 504;
    var0 = var1 / SH1_CREDITS_N_LINES;
    cr.lineStep = var0;
    cr.tailBase = (var0 * SH1_CREDITS_N_LINES) + 480;
    cr.rate = 0x10000 / var0;
}

int sh1_credits_ending_from_name(const char *name) {
    if (!name) return -1;
    if (!strcmp(name, "goodplus") || !strcmp(name, "good+") ||
        !strcmp(name, "1")) return SH1_CREDITS_GOODPLUS;
    if (!strcmp(name, "good") || !strcmp(name, "2")) return SH1_CREDITS_GOOD;
    if (!strcmp(name, "badplus") || !strcmp(name, "bad+") ||
        !strcmp(name, "3")) return SH1_CREDITS_BADPLUS;
    if (!strcmp(name, "bad") || !strcmp(name, "4")) return SH1_CREDITS_BAD;
    if (!strcmp(name, "ufo") || !strcmp(name, "5")) return SH1_CREDITS_UFO;
    return -1;
}

void sh1_credits_set_ending(int idx) {
    if (idx >= 0 && idx <= 5) {
        cr.endingIdx = idx;
        LOG_INFO("[credits] ending index %d (XA %d, scrollDelay %d, "
                 "length %d vblanks)\n", idx, CR_ENDINGS[idx].xaSfxId,
                 CR_ENDINGS[idx].scrollDelay, CR_ENDINGS[idx].field_4);
    }
}

static int cr_userEnding = -1;   /* --credits-ending (the CLI override) */
int sh1_credits_user_ending(int idx) { cr_userEnding = idx; return 0; }

static void cr_arm(const char *why) {
    if (cr.phase != CR_IDLE) return;
    /* the ending: --credits-ending's override, else the flags-FALSE
     * default Bad (func_800E16FC, map7_s03_3.c:8182-8190) */
    if (cr_userEnding >= 0) cr.endingIdx = cr_userEnding;
    else if (cr.endingIdx == 0) cr.endingIdx = SH1_CREDITS_BAD;
    cr.phase = CR_PENDING;
    cr.rollStep = 0;
    memcpy(cr.widths, g_Credits_Widths, sizeof cr.widths);
    cr_font_load();
    LOG_INFO("[credits] ARMED (%s) — GameFs_StfRollBinLoad (the STF_ROLL.BIN "
             "overlay + FONT24, credits_init.c:36-43) + func_801E2E28(seed) "
             "-> the func_801E2FC0 handoff gate\n", why);
}

void sh1_credits_boot_arm(void) {
    cr_arm("--credits-boot");
}

/* the ending-family drivers (the CS-1a census: the drivers whose walks "
 * end into the credits handoff — map7_s03_3.c's func_800E787C/:800E86BC "
 * families + ENDC/LAST3/LAST4/LAST5) */
int sh1_credits_walk_end_arm(const char *driverName) {
    static const char *family[] = {
        "ENDAA", "ENDAB", "ENDBA", "ENDBB", "ENDC",
        "LAST3", "LAST4", "LAST5", NULL
    };
    int i;
    if (!driverName) return 0;
    for (i = 0; family[i]; i++)
        if (!strcmp(driverName, family[i])) break;
    if (!family[i]) return 0;
    if (cr.phase != CR_IDLE) return 0;
    /* the ending index: the engine derives it from the savegame flags
     * (func_800E16FC, map7_s03_3.c:8182-8190: flag 449 -> GoodPlus else
     * Good; no vial -> +2).  The headless flags-FALSE law (the PoC's
     * standing MAP_EVENTS precedent): Good(2) + 2 = Bad(4), XA 726 —
     * unless --credits-ending overrode it. */
    {
        int idx = cr_userEnding >= 0 ? cr_userEnding : SH1_CREDITS_BAD;
        cr_seed(idx);
        LOG_INFO("[credits] the ending walk END (%s) — the engine's handoff "
                 "fn (map7_s03_3.c:8321): StfRollBinLoad + func_801E2E28(%d)"
                 " + func_801E2ED8\n", driverName, idx);
    }
    cr_arm(driverName);
    return 1;
}

int sh1_credits_active(void) {
    return cr.phase != CR_IDLE && cr.phase != CR_DONE;
}

/* ==================================================================== */
/* THE SCROLLER — func_801E3684 verbatim                                 */
/* ==================================================================== */

/* returns the engine's `result` (the tail line has left the screen) */
static int cr_scroller(void) {
    int temp_v1 = cr.clock * 2;
    int var_s0 = ((temp_v1 - 504) * cr.rate) >> 16;
    int var_v1 = (temp_v1 * cr.rate) >> 16;
    int sp14, sp18, var_s6, var_s4, var_s5;
    int result, temp_fp;
    if (var_s0 < 0) var_s0 = 0;
    if (var_v1 >= SH1_CREDITS_N_LINES) var_v1 = SH1_CREDITS_N_LINES - 1;
    sp14 = (var_s0 * cr.lineStep) - temp_v1 + 240;
    sp18 = (var_v1 - var_s0) + 1;
    var_s6 = (cr.tailBase - temp_v1) + 240;
    temp_fp = var_s6 < 240;
    if (temp_fp) {
        result = var_s6 < -23;
        var_s4 = -1;
        if (var_s6 < -23) var_s6 = -24;
    } else {
        result = 0;
        var_s4 = -1;
    }
    /* the ghost passes then the solid pass (:498-525) */
    cr_text_blend_set(1, 1);
    cr_text_color_set(48, 48, 48);          /* Q8_COLOR(0.19f)          */
    for (var_s5 = 2; var_s5 >= 0; var_s5--, var_s4 += 2) {
        int var_s3, var_s1, lineIdx;
        if (var_s5 == 0) {
            var_s4 = 0;
            cr_text_blend_set(0, 0);
            cr_text_color_set(64, 64, 64);  /* Q8_COLOR(0.2525f)        */
        }
        var_s3 = sp14 + var_s4;
        lineIdx = var_s0;
        for (var_s1 = sp18; var_s1 > 0; var_s1--, lineIdx++, var_s3 += cr.lineStep) {
            cr_text_position_set(0, var_s3);
            cr_text_draw((const unsigned char *)g_CreditList[lineIdx]);
        }
        if (temp_fp) {
            cr_text_position_set(0, var_s6 + var_s4);
            cr_text_draw((const unsigned char *)g_CreditsTailLine);
        }
    }
    return result;
}

/* the top tile — func_801E342C:295-305 (a 512x2 black RECT at
 * y=-FRAMEBUFFER_HEIGHT_PROGRESSIVE=-224, drawn over the glyph tops) */
static void cr_top_tile(void) {
    int x0, y0, w0, h0, x, y;
    if (!cr_map_rect(-256, -224, 512, 2, &x0, &y0, &w0, &h0)) return;
    if (h0 < 1) h0 = 1;
    for (y = y0; y < y0 + h0; y++) {
        if (y < 0 || y >= crFbH) continue;
        for (x = 0; x < crFbW; x++) {
            uint8_t *p = crFbRgb + (y * crFbW + x) * 3;
            p[0] = p[1] = p[2] = 0;
        }
    }
}

/* the whole-frame black fill — Screen_RectInterlacedClear(0,32,512,448,
 * 0,0,0), credits.c:205-207 */
static void cr_clear_black(void) {
    if (crFbRgb)
        memset(crFbRgb, 0, (size_t)crFbW * crFbH * 3);
}

/* ==================================================================== */
/* THE FRAME — GameState_Credits_Update's phases on the session clock    */
/* ==================================================================== */

/* the session-time law: every phase is a PURE function of (t - armT),
 * so ANY render path (the window loops' per-frame calls, the benchmark
 * tick, the deterministic --shot's single render after the simulate)
 * paints the same roll — the state carries only the arm moment, the
 * fire latch and the skip offset. */
static double cr_armT = -1.0;      /* the session time of the arm       */
static double cr_lastT = 0.0;      /* the last frame's session time     */
static double cr_skipOff = 0.0;    /* the skip law's clock jump         */
static int    cr_fired = 0;        /* the XA fire latch                 */
static int    cr_rollBegan = 0;    /* the 1 s settle log latch          */
static int    cr_ended = 0;        /* the 3 s tail + DONE log latch     */

/* the roll's natural end: the tail line's y < -23 (func_801E3684's
 * result) — 2*clock > tailBase + 263 */
static int cr_finish_clock(void) {
    return (cr.tailBase + 263) / 2 + 1;
}

void sh1_credits_frame(double sessionT, int w, int h, unsigned char *rgb) {
    double dt;
    int clock;
    if (cr.phase == CR_IDLE || cr.phase == CR_DONE) return;
    crFbW = w; crFbH = h; crFbRgb = rgb;
    crScale = (double)h / 448.0;
    crXOff = (int)(((double)w - 512.0 * crScale) / 2.0);
    if (crXOff < 0) crXOff = 0;
    if (cr_armT < 0.0) {
        /* the arm moment: the session time the arm frame saw (the boot
         * arm at parse time lands at t=0; the walk-tail arm at the END
         * frame's time, carried by cr_lastT)                          */
        cr_armT = cr_lastT;
        cr_skipOff = 0.0;
    }
    cr_lastT = sessionT;
    dt = sessionT - cr_armT;
    if (dt < 0.0) dt = 0.0;

    if (!cr_fired) {
        /* the PENDING gate (func_801E2FC0) + the XA fire (func_801E2ED8)
         * — the first frame after the arm; the scroll clock seeds at
         * scrollDelay (the W183-F3 same-tick XaPlaying law)            */
        cr_fired = 1;
        LOG_INFO("[credits] the func_801E2FC0 gate passed -> GameState_Credits"
                 " — SD_Call(%d) (the per-ending XA), the scroll clock seeds"
                 " at %d (func_801E2ED8, credits.c:88-100)\n",
                 CR_ENDINGS[cr.endingIdx].xaSfxId,
                 CR_ENDINGS[cr.endingIdx].scrollDelay);
        sh1_audio_dialogue_xa_fire(CR_ENDINGS[cr.endingIdx].xaSfxId);
    }

    if (dt < 1.0) {
        /* func_801E3124: the 1 s settle (D_801E5E74 = 60) over the
         * interlaced black clear (:205-207)                              */
        cr_clear_black();
        return;
    }
    if (!cr_rollBegan) {
        cr_rollBegan = 1;
        LOG_INFO("[credits] the 1 s settle done — THE ROLL begins "
                 "(func_801E342C: lineStep %d, tailBase %d)\n",
                 cr.lineStep, cr.tailBase);
    }
    /* the clock: scrollDelay + the post-settle session time * 60 (the
     * D_800C48F0 vblank accumulator, credits.c:152, held on pause with
     * the cutscene clock — W112-H) + the skip offset                     */
    clock = CR_ENDINGS[cr.endingIdx].scrollDelay +
            (int)((dt - 1.0) * 60.0) + (int)cr_skipOff;
    cr.clock = clock;

    cr_clear_black();
    (void)cr_scroller();
    cr_top_tile();

    if (clock > cr_finish_clock() + 180) {   /* the 3 s tail (D_801E5E78) */
        if (!cr_ended) {
            cr_ended = 1;
            LOG_INFO("[credits] the roll complete (clock %d past the finish"
                     " %d + the 3 s tail) — the post-credits tail "
                     "(func_800E9C28, map7_s03_3.c:8360+): Bgm_CrossfadeToTrack"
                     "(Track5), isNextFearMode=true, clearGameCount++, "
                     "SysState_StatusMenu (the NEXT FEAR ranking screen — no "
                     "menu surface in the port; the CS-5 F2 ledger row)\n",
                     clock, cr_finish_clock());
        }
        cr.phase = CR_DONE;
    }
}

/* the skip law (func_801E342C:285-290): the extraOptions ending-unlock
 * bit + the controller skip -> D_800C48F0 = field_4 + D_801E5E84/2 +
 * SD_Call(19) (the XA stop — the port's fire-time exclusivity already
 * owns the stream; the clock jump is the law ported; the engine's
 * target lands past the finish threshold — the immediate end). */
void sh1_credits_skip(void) {
    if (cr.phase != CR_ROLL && cr.phase != CR_SETUP && cr.phase != CR_PENDING)
        return;
    if (cr_armT < 0.0) return;
    {
        int target = CR_ENDINGS[cr.endingIdx].field_4 + (cr.tailBase / 2);
        cr_skipOff = (double)(target - CR_ENDINGS[cr.endingIdx].scrollDelay) -
                     (cr_lastT - cr_armT - 1.0) * 60.0;
        /* the skip also ends the phase-machine's roll step             */
        cr.phase = CR_ROLL;
        LOG_INFO("[credits] SKIP — D_800C48F0 = field_4 + D_801E5E84/2 = %d, "
                 "SD_Call(19) (credits.c:285-290)\n", target);
    }
}

/* ==================================================================== */
/* THE LAW DUMP — the gate's ground truth (FOGPOC_CREDITS_DUMP=1)        */
/* ==================================================================== */

void sh1_credits_dump_samples(void) {
    /* sampled (clock, firstIdx, lastIdx, yFirst, tailY) rows per ending,
     * computed by the SAME law the scroller runs — the python gate
     * recomputes them independently from the BIN's own numbers and
     * diffs (tools/tests/credits_roll_test.py) */
    int e;
    printf("[credits-dump] version 1\n");
    for (e = 1; e <= 4; e++) {
        int var1 = (CR_ENDINGS[e].field_4 * 2) - 504;
        int var0 = var1 / SH1_CREDITS_N_LINES;
        int tailBase = (var0 * SH1_CREDITS_N_LINES) + 480;
        int rate = 0x10000 / var0;
        int s;
        printf("[credits-dump] ending %d xa %d delay %d len %d lineStep %d "
               "tailBase %d rate %d\n", e, CR_ENDINGS[e].xaSfxId,
               CR_ENDINGS[e].scrollDelay, CR_ENDINGS[e].field_4,
               var0, tailBase, rate);
        for (s = 0; s <= 10; s++) {
            int clock = CR_ENDINGS[e].scrollDelay +
                        (CR_ENDINGS[e].field_4 - CR_ENDINGS[e].scrollDelay) * s / 10;
            int temp = clock * 2;
            int s0 = ((temp - 504) * rate) >> 16; if (s0 < 0) s0 = 0;
            int v1 = (temp * rate) >> 16;
            if (v1 >= SH1_CREDITS_N_LINES) v1 = SH1_CREDITS_N_LINES - 1;
            int yF = (s0 * var0) - temp + 240;
            int tY = (tailBase - temp) + 240;
            printf("[credits-dump] ending %d clock %d firstIdx %d lastIdx %d "
                   "yFirst %d tailY %d\n", e, clock, s0, v1, yF, tY);
        }
    }
}
