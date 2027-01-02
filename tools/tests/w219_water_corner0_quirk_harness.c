/* ==================================================================== */
/* W219 — THE WATER MESH CORNER-0 QUIRK GATE HARNESS.                    */
/*                                                                      */
/* Drives the PoC's REAL sh1x_water_fx_collect (src/sh1_water.c         */
/* #included through the full fog_poc.c unity prefix — the w198/w156    */
/* harness pattern) on a synthetic SEWER waterRipple room (map5_s00):   */
/* one driver-21 anim, engine-fresh spawn (the RNG stream from seed 1   */
/* exactly like the map-load func_800CB0D8), a native 320x224 frame,    */
/* the default --ps1 GTE path (or the --modern float path with the      */
/* ",modern" suffix) and a fixed identity-orientation camera.           */
/*                                                                      */
/* THE LAW UNDER TEST (W219-B-1, binary-verified by W219-INV1): the     */
/* engine's map5_s00 mesh lattice fill runs 9 rtpt batches under        */
/* `for (i = 0; i < 25; i += 3)` (map5_s00.c:172-186) — 27 stores into  */
/* the 25-slot arrays — and the ONE live out-of-bounds store (SXY2 of   */
/* the phantom "row 5" vertex 26, engine world (-92.75, +0.5,           */
/* +5.84765625) m) lands on sp78[0][0], lattice corner (0,0)'s DEPTH    */
/* slot. Quad [0][0]'s depth cull (:204) and OT-bucket corner-0 term    */
/* (:232) therefore read the packed screen word (sy26<<16)|sx26 of the  */
/* phantom point instead of the true depth — the far-corner water tile  */
/* is effectively never drawn on hardware.                              */
/*                                                                      */
/* Output (stdout), per camera argument "x,y,z[,modern]":               */
/*   == cam <x> <y> <z> <mode>     h <H>    sel12 <mesh selector>       */
/*   true00 <sx> <sy> <sz3>        (corner (0,0)'s TRUE GTE projection  */
/*                                 — the discriminator: it PASSES the   */
/*                                 cull in every gate camera, so any    */
/*                                 [0][0] skip is the quirk alone)      */
/*   q <mesh> <u0> <v0> <u1> <v1> <sel> <bucket>   (one per emitted     */
/*                                 kind-8 entry, in emit order; the     */
/*                                 mesh quads are identified by         */
/*                                 (u0,v0) = (8*mj, 8*mi))             */
/*   end                                                               */
/* The collect's OWN junk word (FOGPOC_W219DBG, the WATERDBG-class test */
/* hook in sh1_water.c) lands on stderr as                              */
/*   W219DBG junk=<int> sx26=<int> sy26=<int>                           */
/* once per collect call — the gate (tools/tests/                      */
/* w219_water_corner0_quirk_gate.py) pairs them with the cameras by     */
/* order and recomputes the whole law independently (the UNR table      */
/* parsed live from src/sh1_gte.c, the w198 parse-the-source style).    */
/*                                                                      */
/* Build: cc -O1 -std=c99 -I src -o /tmp/w219_water_corner0_quirk_harness
/*          tools/tests/w219_water_corner0_quirk_harness.c -lm          */
/* Run:   /tmp/w219_water_corner0_quirk_harness CAM [CAM...]            */
/* Exit 0 always (the gate owns the assertions).                        */
/* ==================================================================== */

/* the fog_poc.c unity include order, verbatim, up to sh1_water.c
 * (the component under test).  The harness provides the entry points
 * the LATER components own (the w198_water_dte_harness.c stub set). */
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
 * (the w198 stub set — sh1_glass.c's break rows reach r2_ratan2) */
static int32_t r2_ratan2(int32_t y, int32_t x) {
    if (x == 0 && y == 0) return 0;
    double a = atan2((double)y, (double)x);
    int32_t r = (int32_t)(a / (M_PI * 2.0) * 4096.0);
    return (int32_t)((int32_t)(((uint32_t)((int32_t)(r))) << 20) >> 20);
}

/* the synthetic room: one driver-21 waterRipple entry, the engine-fresh
 * spawn stream (g_propRngSeed = 1 — the map-load reset contract) */
static Scene  g_scn;
static ShEnv  g_env;
static Renderer g_R;
static PostEnt g_post[128];

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: %s X,Y,Z[,modern] [X,Y,Z...]\n",
                argc > 0 ? argv[0] : "w219_water_corner0_quirk_harness");
        return 2;
    }
    for (int i = 1; i < argc; i++) {
        float cx = 0, cy = 0, cz = 0;
        int modern = 0;
        {
            char buf[128];
            snprintf(buf, sizeof(buf), "%s", argv[i]);
            char *fields[5];
            int nf = 0;
            for (char *tok = strtok(buf, ","); tok && nf < 5;
                 tok = strtok(NULL, ","))
                fields[nf++] = tok;
            if (nf < 3) {
                fprintf(stderr, "bad camera %s\n", argv[i]);
                return 2;
            }
            cx = (float)atof(fields[0]);
            cy = (float)atof(fields[1]);
            cz = (float)atof(fields[2]);
            if (nf >= 4 && !strcmp(fields[3], "modern")) modern = 1;
        }
        /* the fresh room: zeroed Scene (one driver-21 anim), zeroed env
         * (no DARKENV/FLASHLIGHT flags -> the darkness gate passes; the
         * zeroed light probe makes brt = 8 deterministically)          */
        memset(&g_scn, 0, sizeof(g_scn));
        memset(&g_env, 0, sizeof(g_env));
        memset(&g_R, 0, sizeof(g_R));
        g_R.sc = &g_scn;
        g_R.env = &g_env;
        g_R.opts.ps1 = modern ? 0 : 1;
        Sh1x *sx = &g_scn.sh1x;
        sx->nAnims = 1;
        sx->anims[0].driver = 21;
        g_propRngSeed = 1u;               /* the engine-fresh spawn seed */
        sh1x_water_ripple_spawn(sx);
        Frame fb;
        memset(&fb, 0, sizeof(fb));
        fb.w = 320;                       /* native: fxpX = fxpY = 1    */
        fb.h = 224;
        CamPose cam;
        memset(&cam, 0, sizeof(cam));
        cam.pos.x = cx; cam.pos.y = cy; cam.pos.z = cz;
        cam.q = quat_id();                /* identity: the view rotation
                                           * is exact, the whole GTE law
                                           * is hand-derivable          */
        cam.fovDeg = 53.1301f;            /* the shipped default -> H 224 */
        int nPost = 0, seq = 0;
        printf("== cam %g %g %g %s\n", cx, cy, cz, modern ? "modern" : "ps1");
        /* the reference register build (the collect's own construction):
         * H + corner (0,0)'s TRUE projection — the discriminator       */
        {
            mat4 view = mat4_view_from_quat(cam.pos, cam.q);
            mat4 proj = mat4_perspective(cam.fovDeg, (float)fb.w / (float)fb.h,
                                         0.05f, 100.0f);
            ShGteView rgv;
            gte_build_view(&rgv, &view, &cam.pos, 112.0f * proj.m[5]);
            int32_t sx0, sy0, sz0;
            gte_rtps_world(&sx0, &sy0, &sz0, &rgv, -93.5f, -0.5f,
                           -9.59765625f);  /* lattice (0,0): row 0 z Q8
                                             2457 = 9.59765625 m        */
            printf("h %d\n", rgv.h);
            printf("sel12 %d\n", sx->anims[0].wrSel[12]);
            printf("true00 %d %d %d\n", (int)sx0, (int)sy0, (int)sz0);
        }
        /* the component under test (the W219DBG hook prints the collect's
         * OWN junk word to stderr once per call)                        */
        sh1x_water_fx_collect(&fb, &g_R, &cam, g_post, &nPost, &seq, 128);
        for (int e = 0; e < nPost; e++) {
            if (g_post[e].kind != 8) continue;
            const FxWaterQuad *w = &g_fxWater[g_post[e].tri0];
            printf("q %d %d %d %d %d %d %d\n", w->mesh, w->u0, w->v0,
                   w->u1, w->v1, w->sel, g_post[e].bucket);
        }
        printf("end\n");
        fflush(stdout);
    }
    return 0;
}
