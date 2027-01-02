/* ==================================================================== */
/* w198_leash_quant_harness.c — the 16 m close-range leash quantization   */
/* gate harness (W198-F4; the w181_cadence_walk_harness.c pattern).       */
/*                                                                        */
/* Compiles the REAL unity-TU prefix through src/sh1_water.c — the SAME   */
/* stub include order src/fog_poc.c owns — and drives                    */
/* sh1x_close_range_points DIRECTLY:                                     */
/*                                                                        */
/*   `w198_leash_quant_harness PX PZ FOG`                                  */
/*     PX PZ  the player's engine Q12 position (staged onto the REAL      */
/*            g_anmInsts[0] "Harry" instance — the REAL                   */
/*            sh1_anm_player_pos walk serves it; the DMS-chara tick       */
/*            that would write the TRS is bypassed, nothing else)         */
/*     FOG    1 = fog ON (the leash branch), 0 = fog OFF (control)        */
/* -> prints                                                               */
/*     CR ret=1 posX=.. posZ=.. projX=.. projZ=..                          */
/*                                                                        */
/* The camera is FIXED: origin, identity quaternion (yaw 0 / pitch 0 /    */
/* the engine +Z forward), so the fog-ON free projection is               */
/* cam + (0, Q12(6)) — projDist Q12(9)*cos(0) = 36864 clamped to the      */
/* +-PROJ_DIST_NEAR = 24576 Z offset, X offset sin(0) = 0 — and the      */
/* leashed projection is player + (0, Q12(14)) = (PX, PZ + 57344).       */
/* The gate places the player so (projPos - player) hits the exact        */
/* boundary deltas of the two magnitude forms and asserts the verdict     */
/* each form dictates (the quantized sh_cs_ret_3d_length law on the       */
/* fixed branch, the exact floor(sqrt) on pristine main — the             */
/* discriminator run REBUILDS this harness from the base tree, the        */
/* W187-AUD hazard rule).                                                  */
/*                                                                        */
/* The components AFTER sh1_water.c in the unity stub order               */
/* (sh1_tim_viewer.c, sh1_playback_selfview.c, sh1_preview.c, sh1_hud.c,  */
/* sh1_mapdata.c, sh1_vcam.c, sh1_main.c) are NOT included; the symbols   */
/* the prefix references from them are stubbed below (r2_ratan2 is the    */
/* VERBATIM sh1_playback_selfview.c:1076-1084 static the included files   */
/* forward-declare).                                                       */
/* ==================================================================== */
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

/* ---- the sh1_main.c accessors (sh1_main.c is NOT included here) -------- */
const char *sh1_main_glb_dir(void) { return ""; }
int sh1_log_verbose(void) { return 0; }

/* ---- the sh1_mapdata.c / sh1_vcam.c seam (both LATER in the unity TU,   */
/* NOT included here): sh1x_mapdata_parse is the STATIC sh1_mapdata.c:293  */
/* defines for sh1_scene.c:806's forward declaration (the r2_ratan2        */
/* discipline); the rest are the globals/externs the included prefix       */
/* references (sh1_scene.c:1914 vcam_zone_from_json, the border tick's     */
/* sh1_vcam_change_projection_value, sh1_anm.c:111-114's floor pair).      */
/* All inert: this harness boots no GLB, no mapdata, no vcam state.  ---- */
static void sh1x_mapdata_parse(Sh1x *sx, const JValue *sh) {
    (void)sx; (void)sh;    /* no SH1X.mapdata extras in this harness */
}
float g_mapdataPlaneY = -1e30f;
float sh1x_floor_at_engine(float x, float zEngine) {
    (void)x; (void)zEngine;
    return -g_mapdataPlaneY;   /* sh1_mapdata.c:882-886's no-probe branch */
}
void sh1_vcam_change_projection_value(int32_t scr_y) { (void)scr_y; }
int vcam_zone_from_json(const float sw[4], const float rd[4], const char *flags,
                        const char *area, const char *rd_type,
                        const char *mv_y_type, const char *cam_mv_type,
                        float max_hy, float min_hy, float ofs_watch_hy,
                        const char *lens_flare, float fix_x, float fix_y,
                        int end, VcRoadData *out) {
    (void)sw; (void)rd; (void)flags; (void)area; (void)rd_type;
    (void)mv_y_type; (void)cam_mv_type; (void)max_hy; (void)min_hy;
    (void)ofs_watch_hy; (void)lens_flare; (void)fix_x; (void)fix_y;
    (void)end; (void)out;
    return 0;   /* no zone parsed — sh1_scene.c's zone loop keeps its zero row */
}

/* ---- r2_ratan2: the static the included components forward-declare      */
/* (sh1_water.c's `static int32_t r2_ratan2(int32_t, int32_t);` — defined  */
/* in sh1_playback_selfview.c:1076-1084, NOT included here; the VERBATIM   */
/* definition, the R2_ANGNORM macro inlined) ----------------------------- */
static int32_t r2_ratan2(int32_t y, int32_t x) {
    if (x == 0 && y == 0) return 0;
    double a = atan2((double)y, (double)x);
    int32_t r = (int32_t)(a / (M_PI * 2.0) * 4096.0);
    /* R2_ANGNORM (sh1_playback_selfview.c:994): (a<<20)>>20 signed-wrap —
     * the unsigned-shift idiom keeps the exact 12-bit wrap bit pattern */
    return (int32_t)(((uint32_t)((int32_t)(r)) << 20) >> 20);
}

int main(int argc, char **argv) {
    if (argc < 4) {
        fprintf(stderr, "usage: %s PX PZ FOG   (player engine Q12, fog 0/1)\n",
                argv[0]);
        return 2;
    }
    int32_t px = (int32_t)strtoll(argv[1], NULL, 10);
    int32_t pz = (int32_t)strtoll(argv[2], NULL, 10);
    int fog = atoi(argv[3]);

    /* stage the ONE player instance the REAL sh1_anm_player_pos walk finds:
     * chara "Harry" (isPlayer), one instance, the TRS written directly (the
     * DMS chara tick's own write target — sh1_anm.c:3344-3345 memcpy pair) */
    memset(&g_anmCharas[0], 0, sizeof(g_anmCharas[0]));
    snprintf(g_anmCharas[0].name, sizeof(g_anmCharas[0].name), "Harry");
    g_anmCharas[0].isPlayer = 1;
    g_anmCharas[0].curSet = -1;
    g_anmCharas[0].transpState = -1;
    g_anmCharas[0].abrOverride = -1;
    memset(&g_anmInsts[0], 0, sizeof(g_anmInsts[0]));
    g_anmInsts[0].c = &g_anmCharas[0];
    g_anmInsts[0].posQ12[0] = px;
    g_anmInsts[0].posQ12[1] = 0;
    g_anmInsts[0].posQ12[2] = pz;
    g_anmInsts[0].rotQ312[0] = 0;
    g_anmInsts[0].rotQ312[1] = 0;
    g_anmInsts[0].rotQ312[2] = 0;
    g_anmInstCount = 1;
    g_anmCharaCount = 1;

    Scene sc;
    memset(&sc, 0, sizeof(sc));
    /* exterior FourActiveChunks-class map: interiorMulti = 0, so the fog
     * branch's projDist is the full Q12_MULT(cos(pitch), Q12(9)) law */
    sc.sh1x.mapLink.isExterior = 1;
    sc.sh1x.mapLink.activeChunks = 4;

    ShEnv env;
    memset(&env, 0, sizeof(env));
    env.isFogEnabled = fog;

    Renderer R;
    memset(&R, 0, sizeof(R));
    R.env = fog ? &env : NULL;

    CamPose cam;
    memset(&cam, 0, sizeof(cam));
    cam.pos.x = 0.0f; cam.pos.y = 0.0f; cam.pos.z = 0.0f;
    cam.q = quat_id();
    cam.fovDeg = 60.0f;
    mat4 view = mat4_view_from_quat(cam.pos, cam.q);

    int32_t posX = 0, posZ = 0, projX = 0, projZ = 0;
    int ret = sh1x_close_range_points(&sc, &R, &cam, &view,
                                      &posX, &posZ, &projX, &projZ);
    printf("CR ret=%d posX=%d posZ=%d projX=%d projZ=%d\n",
           ret, posX, posZ, projX, projZ);
    return 0;
}
