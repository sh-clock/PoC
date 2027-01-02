/* ==================================================================== */
/* W198 — THE DR_WAVE LIVE-TILE DTE GATE HARNESS.                        */
/*                                                                      */
/* Drives the PoC's REAL fx_water_tile_update (src/sh1_water.c          */
/* #included through the full fog_poc.c unity prefix — the w156/w161    */
/* harness pattern) and dumps the 32x32 live tile both as the RAW 5-bit */
/* channels (g_waterTile15) and the 8-bit view (g_waterTileRGB) for a   */
/* list of scroll counters ctr.  The gate                               */
/* (tools/tests/w198_water_dte_gate.py) recomputes the tile from the    */
/* law + the embedded DR_WAVE data (src/dr_wave_data.h) and asserts.    */
/*                                                                      */
/* THE LAW (W198 audit D finding F1; every link re-verified):           */
/*   func_8008E5B4 (decomp lens_flare.c:530-613) composites the live    */
/*   tile through the GPU: two POLY_FT4s (textured, prim 128,128,128)   */
/*   into the VRAM write area D_800AFDA4 {832,224,32,32}, poly[0]       */
/*   OPAQUE then poly[1] SEMI ABR-1 ADDITIVE on top.  Textured          */
/*   non-raw polygon + the engine's dtd=1 (GsInitGraph2 dith=1,         */
/*   draw.c:38; every SetDrawMode site passes dtd=1) => IsDithering-    */
/*   Enabled (swanstation gpu_types.h:88-93) => EVERY pass rides the    */
/*   DTE:                                                               */
/*     pass 0: B = s_dither_lut[y&3][x&3][(tA5*128)>>4]                 */
/*                 = clamp5(((tA5*8) + D)>>3)          (stored)         */
/*     pass 1: F = clamp5(((tB5*8) + D)>>3) (the dither hits the        */
/*                 FOREGROUND INPUT ONLY, gpu_sw_backend.cpp:133-139);  */
/*                 S = min(31, B + F) per channel (ABR-1, blargg        */
/*                 BackgroundPlusForeground :170-178); the blended      */
/*                 value is stored verbatim — NO second dither (:216).  */
/*   The dither indices are the DEST texel coords; the write-area       */
/*   origin (832,224) is 4-aligned so the tile's own (x,y) share       */
/*   (x&3,y&3).                                                         */
/*                                                                      */
/* Build: cc -O1 -std=c99 -I src -o /tmp/w198_water_dte_harness         */
/*          tools/tests/w198_water_dte_harness.c -lm                    */
/* Run:   /tmp/w198_water_dte_harness CTR [CTR...]                      */
/* Output: per ctr, "15" rows (r5,g5,b5 per texel) then "8" rows        */
/*         (r8,g8,b8) — 32 rows each.  Exit 0 always (the gate          */
/*         owns the assertions).                                        */
/* ==================================================================== */

/* the fog_poc.c unity include order, verbatim, up to sh1_water.c
 * (the component under test).  The harness provides the entry points
 * the LATER components own (the w161_animflag_fire_harness.c stub
 * pattern). */
#include "sh1_platform.c"
#include "sh1_perf.c"
#include "sh1_json.c"
#include "sh1_inflate.c"
#include "sh1_math.c"
#include "sh1_scene.c"
#include "sh1_audio.c"
#include "sh1_bgm.c"
#include "sh1_sh1x_ot.c"
#include "sh1_camdat.c"
#include "sh1_camera.c"
#include "sh1_fog.c"
#include "sh1_env.c"
#include "sh1_gte.c"
#include "sh1_billboard.c"
#include "sh1_snow.c"
#include "sh1_rain.c"
#include "sh1_glyph.c"
#include "sh1_mapmsg.c"
#include "sh1_dms.c"
/* W233 harness seam: the fire module's live projection source lives in
 * sh1_vcam.c (sh1_vcam_cutscene_projection — the vcWork.geom_screen_dist
 * carrier the engine's gte_ReadGeomScreen reads, env_effects.c:410);
 * this harness does not include the vcam runtime, so the stub stands in
 * (return 0 = the never-booted camera runtime; fire_frame_begin falls
 * back to FIRE_GEOM_SCREEN 224, the engine's own vcStartCameraSystem
 * invariant, vc_main.c:99 — the same seam law as the stubs above). */
int32_t sh1_vcam_cutscene_projection(void) { return 0; }
#include "sh1_fire.c"
#include "sh1_glass.c"
#include "sh1_acid.c"
#include "sh1_smoke.c"
#include "sh1_drool.c"
#include "sh1_ufo.c"
#include "sh1_blood.c"
#include "sh1_raster.c"
#include "sh1_lens_flare.c"
#include "sh1_lightning.c"
#include "sh1_render.c"
#include "sh1_anm.c"
#include "sh1_tvnoise.c"
#include "sh1_fx_pass.c"
#include "sh1_water.c"

/* ---- the sh1_main.c accessors (sh1_main.c is NOT included here) ----- */
int sh1_log_verbose(void) { return 0; }
const char *sh1_main_glb_dir(void) { return ""; }

/* ---- the sh1_vcam.c seam (sh1_vcam.c is NOT included here) ---------- */
void sh1_vcam_change_projection_value(int32_t v) { (void)v; }
int vcam_zone_from_json(const float sw[4], const float rd[4], const char *flags,
                        const char *area, const char *rd_type, const char *mv_y_type,
                        const char *cam_mv_type, float max_hy, float min_hy,
                        float ofs_watch_hy, const char *lens_flare, float fix_x,
                        float fix_y, int end, VcRoadData *out) {
    (void)sw; (void)rd; (void)flags; (void)area; (void)rd_type;
    (void)mv_y_type; (void)cam_mv_type; (void)max_hy; (void)min_hy;
    (void)ofs_watch_hy; (void)lens_flare; (void)fix_x; (void)fix_y;
    (void)end; (void)out;
    return 0;   /* malformed record: the caller skips (no cam zones) */
}

/* ---- the sh1_mapdata.c statics declared in sh1_scene.c (the unity    */
/*      forward-declaration seam — sh1_mapdata.c is NOT included here) - */
static void sh1x_mapdata_parse(Sh1x *sx, const JValue *sh) {
    (void)sx; (void)sh;   /* no mapData extras in this harness */
}

/* ---- the sh1_playback_selfview.c seam (NOT included here) ------------
 * W215 (glassvis): sh1_glass.c's walk rows now reach glass_break (the
 * module's verbatim break table fires from the driver walk), and its
 * pane-angle law needs r2_ratan2 — defined in sh1_playback_selfview.c:
 * 1155-1163, which this harness does NOT include (the fog_poc unity
 * build defines it in the same TU, AFTER sh1_glass.c). The body is
 * VERBATIM (R2_ANGNORM inlined — the 12-bit signed wrap, selfview's
 * own law at :1073). */
static int32_t r2_ratan2(int32_t y, int32_t x) {
    if (x == 0 && y == 0) return 0;
    double a = atan2((double)y, (double)x);
    int32_t r = (int32_t)(a / (M_PI * 2.0) * 4096.0);
    /* SIGNED normalization to [-2048, 2047] (R2_ANGNORM, selfview :1073) */
    return (int32_t)((int32_t)(((uint32_t)((int32_t)(r))) << 20) >> 20);
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: %s CTR [CTR...]\n",
                argc > 0 ? argv[0] : "w198_water_dte_harness");
        return 2;
    }
    for (int i = 1; i < argc; i++) {
        long ctr = strtol(argv[i], NULL, 10);
        fx_water_tile_update((int)ctr);
        printf("== ctr %d\n", (int)ctr);
        for (int y = 0; y < 32; y++) {
            printf("15");
            for (int x = 0; x < 32; x++) {
                unsigned short c = g_waterTile15[y][x];
                printf(" %d,%d,%d", c & 31, (c >> 5) & 31, (c >> 10) & 31);
            }
            printf("\n");
        }
        for (int y = 0; y < 32; y++) {
            printf("8");
            for (int x = 0; x < 32; x++)
                printf(" %d,%d,%d", g_waterTileRGB[y][x][0],
                       g_waterTileRGB[y][x][1], g_waterTileRGB[y][x][2]);
            printf("\n");
        }
    }
    return 0;
}
