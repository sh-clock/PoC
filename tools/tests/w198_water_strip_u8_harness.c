/* ==================================================================== */
/* w198_water_strip_u8_harness.c — THE SCHOOL-WATER STRIP BRIGHTNESS     */
/* u8-WRAP GATE (W198-D F2).                                             */
/*                                                                       */
/* THE LAW (independently re-verified against the pinned decomp before   */
/* this gate was written):                                               */
/*   water.c:578 — the Gouraud corner brightness of every stream-strip   */
/*   row corner is                                                      */
/*     ptr->field_23C[j][k] = Q12_MULT_PRECISE(Math_Cos(var_s2 >> 2),    */
/*                                             func_80055D78(...));      */
/*   and field_23C is u8 field_23C[16][2] (water.c:455) — the store      */
/*   TRUNCATES mod 256.  A negative cos·light product (the end-taper     */
/*   angle past 90°, var_s2 > 4096) WRAPS to 256+x (near-white), it      */
/*   does not clamp to 0.  The engine then re-reads the u8 field at the  */
/*   neighbor tapers (water.c:597/:616) and the quad colors              */
/*   (setRGB0Fast, water.c:688-691) — the wrapped value rides all the    */
/*   way to the prim.  The light factor is func_80055D78 = u8 (clamped   */
/*   [0, lightLevelMax], bodyprog_80055028.c:576-621) and cos ∈          */
/*   [-4096, 4096], so the product ∈ [-255, 255] — the old PoC upper     */
/*   clamp (>255) was mathematically dead, the lower clamp (<0) was the  */
/*   divergence (black corners vs the engine's wrapped bright corners).  */
/*                                                                       */
/* REACHABILITY (re-derived): the walk caps var_s4 at len[i] for every   */
/* row but the FIRST scroll step (water.c:648 — the j==0 advance adds    */
/* the scroll with no clamp), so var_s2 exceeds 4096 exactly when a      */
/* nonzero terminator len is authored AND the segment's scroll lands     */
/* past field_26E + termLen = len[i].  The shipped map1_s02 stream has   */
/* terminator len 0 (map1_s02.c:1517, field_28[2] = Q12(0.0f)) so the    */
/* taper branch is dead there (field_26E == len[i] >= var_s4 always) —   */
/* UNREACHABLE on shipped data, live on authored nonzero-terminator      */
/* streams (the harness drives exactly that: len 100, tileLen 2048,      */
/* scroll 1720, terminator 50 — the first-step overshoot class).         */
/*                                                                       */
/* THE GATE: drives the REAL sh1x_school_water_draw (src/sh1_water.c     */
/* unity-included through the full fog_poc.c prefix, the w198_water_dte  */
/* harness pattern) with a synthetic Sh1xPropAnim stream and a constant  */
/* light env (SHENUM_0 + worldLightIntensity 200 => light(pos) == 200    */
/* everywhere), then reads the emitted kind-9 sheet quads (g_fxSheet)    */
/* and asserts:                                                          */
/*   A. the untapered row 0 corners == the light passthrough (cos(0) =   */
/*      4096 => (4096*200)>>12 == 200) — the &0xFF is a no-op on the     */
/*      non-negative path (byte-identity with the old clamp law).        */
/*   B. the tapered row 1 (the scroll overshoot, var_s2 = 136806 >       */
/*      4096): the emitted corners == (raw & 0xFF) with raw recomputed   */
/*      from the harness's own segment table via the SAME kSineTable     */
/*      LUT — and raw < 0 (the negative-product class is LIVE on this    */
/*      stream).  The OLD code emitted 0 here (the clamp) — this is the  */
/*      discriminator leg.                                               */
/*   C. the sweep: for a grid of (len, termLen, scroll) the wrap law     */
/*      holds on EVERY tapered corner; every negative-raw corner emits   */
/*      != 0 (old: 0); at least one negative-raw case exists per grid    */
/*      row that can produce it.                                        */
/*   D. the shipped-data leg: the VERBATIM map1_s02/SU0203 stream table  */
/*      (len Q12(1.6), tileLen Q12(0.5), terminator len 0, heading 90)   */
/*      — NO taper fires, every corner == the light passthrough: the     */
/*      fix is inert on shipped data (old == new == engine).             */
/*                                                                       */
/* usage: driven by tools/tests/w198_water_strip_u8_gate.py              */
/*   (or standalone: cc -O1 -std=c99 -I src -o /tmp/w198wsu8             */
/*      tools/tests/w198_water_strip_u8_harness.c -lm && /tmp/w198wsu8)  */
/* ==================================================================== */

/* the fog_poc.c unity include order, verbatim, up to sh1_water.c
 * (the component under test; the w198_water_dte_harness.c pattern) */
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
    (void)sw; (void)rd; (void)flags; (void)area; (void)rd_type; (void)mv_y_type;
    (void)cam_mv_type; (void)max_hy; (void)min_hy; (void)ofs_watch_hy;
    (void)lens_flare; (void)fix_x; (void)fix_y; (void)end; (void)out;
    return 0;
}

/* ---- the sh1_mapdata.c statics declared in sh1_scene.c --------------- */
static void sh1x_mapdata_parse(Sh1x *sx, const JValue *sh) {
    (void)sx; (void)sh;
}

/* ==================================================================== */
/* the gate                                                              */
/* ==================================================================== */
static int g_fail = 0, g_ok = 0;

static void check(int ok, const char *msg) {
    if (ok) { g_ok++; printf("  ok   %s\n", msg); }
    else    { g_fail++; printf("  FAIL %s\n", msg); }
}

#define LIGHT 200   /* the constant env light (worldLightIntensity 200) */

/* one draw over a synthetic stream: 1 horizontal segment [0] + the
 * terminator [1]; returns the emitted sheet-quad count (the quads sit
 * in g_fxSheet[0..n)).  The stream is placed at game Q12 (0, 0, 81920)
 * heading 0 — glTF (0, 0, -20) — directly in front of the identity-quat
 * camera at the origin (every corner projects, vis=1).                   */
static int draw_stream(int len, int termLen, int scroll, int tileLen,
                       int heading) {
    static PostEnt post[256];
    int nPost = 0, seq = 0;
    Frame fb; memset(&fb, 0, sizeof(fb));
    frame_alloc(&fb, 320, 224);
    ShEnv env; memset(&env, 0, sizeof(env));
    env.field_0 = 0;              /* SHENUM_0: no falloff table          */
    env.field_20 = LIGHT << 5;    /* worldLightIntensity >> 5 == LIGHT   */
    env.field_3 = 255;            /* max brightness                      */
    Renderer R; memset(&R, 0, sizeof(R));
    R.env = &env;
    R.opts.ps1 = 0;               /* the float projection (the brightness
                                   * line under test is common to both)  */
    CamPose cam; memset(&cam, 0, sizeof(cam));
    cam.pos.x = 0.0f; cam.pos.y = 0.0f; cam.pos.z = 0.0f;
    cam.q = quat_id();
    cam.fovDeg = 55.0f;
    Sh1xPropAnim a; memset(&a, 0, sizeof(a));
    a.seeded = 1;
    a.wfHasStream = 1;
    a.wfSurfaceOn = 1;
    a.wfSegCount = 1;
    a.wfSeg[0].x = 0; a.wfSeg[0].y = 0; a.wfSeg[0].z = 4096 * 20;
    a.wfSeg[0].len = len;
    a.wfSeg[0].horiz = 1;
    a.wfSeg[0].heading = heading;
    a.wfSeg[0].width = 1638;      /* Q12(0.4) — the map1_s02 width       */
    a.wfSeg[0].tileLen = tileLen;
    a.wfScroll[0] = scroll;
    a.wfSeg[1].len = termLen;     /* the terminator (index wfSegCount)   */
    a.wfSeg[1].y = 409;
    a.wfSeg[1].width = 1638;
    g_nFxSheet = 0;               /* the collect's own per-frame reset   */
    g_nFxWater = 0;
    sh1x_school_water_draw(&fb, &R, &cam, &a, post, &nPost, &seq, 256);
    free(fb.rgb); free(fb.z);
    return g_nFxSheet;
}

/* the engine's row-1 raw brightness for a (len, termLen, scroll) triple,
 * recomputed from the harness's own table walk + the SAME kSineTable
 * LUT the engine/PoC share (water.c:551 + :578):
 *   var_s2 = ((scroll - (len - termLen)) << 12) / termLen      (row 1)
 *   raw    = (Math_Cos(var_s2 >> 2) * light) >> 12             (LIGHT) */
static int row1_raw(int len, int termLen, int scroll) {
    int f26E = len - termLen;
    int var_s2 = ((scroll - f26E) << 12) / termLen;
    return (int)(((int64_t)sh_cos_q12(var_s2 >> 2) * LIGHT) >> 12);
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

int main(void) {
    /* ---- LEG A+B: the scroll-overshoot stream (the authored class) -- */
    /* len 100, tileLen 2048, scroll 1720, terminator 50: the j==0 row
     * advance adds the scroll unclamped (water.c:648), so row 1 sits at
     * var_s4 = 1720 > field_26E + termLen = 100 — the taper fires with
     * var_s2 = ((1720-50)<<12)/50 = 136806 > 4096: the angle is past
     * 90° and cos < 0.  The emitted quad k=0 carries rows 0 (corners
     * 0,1) and 1 (corners 2,3) — sh1_water.c:1006-1009.                   */
    int n = draw_stream(100, 50, 1720, 2048, 0);
    check(n >= 2, "the overshoot stream emits strip quads (>= 2)");
    int c00 = g_fxSheet[0].cr[0], c01 = g_fxSheet[0].cr[1];
    check(c00 == LIGHT && c01 == LIGHT,
          "A: row 0 (untapered, var_s2 = 0, cos = 4096) == the light "
          "passthrough 200 — the &0xFF is a no-op on non-negative");
    int raw1 = row1_raw(100, 50, 1720);
    int exp1 = raw1 & 0xFF;
    int c10 = g_fxSheet[0].cr[2], c11 = g_fxSheet[0].cr[3];
    char buf[192];
    snprintf(buf, sizeof(buf),
             "B1: the tapered row 1 raw product is NEGATIVE (raw %d < 0 "
             "— cos past 90 deg on var_s2 136806)", raw1);
    check(raw1 < 0, buf);
    snprintf(buf, sizeof(buf),
             "B2: row 1 emitted corners %d/%d == raw & 0xFF == %d (the "
             "engine's u8 field_23C store, water.c:455/:578) — NOT the "
             "old clamp's 0", c10, c11, exp1);
    check(raw1 < 0 && c10 == exp1 && c11 == exp1, buf);

    /* ---- LEG C: the sweep — the wrap law on every tapered corner ---- */
    {
        int lawOk = 1, negSeen = 0, nonZeroOnNeg = 1, cases = 0;
        int lens[3] = { 100, 6553, 300 };
        int terms[3] = { 50, 4096, 25 };
        for (int li = 0; li < 3; li++)
            for (int ti = 0; ti < 3; ti++) {
                if (terms[ti] > lens[li]) continue;   /* sane authoring */
                for (int sc = 0; sc < 2048; sc += 37) {
                    int f26E = lens[li] - terms[ti];
                    if (sc <= f26E) continue;   /* the taper can't fire */
                    int qn = draw_stream(lens[li], terms[ti], sc, 2048, 0);
                    if (qn < 1) continue;
                    cases++;
                    int raw = row1_raw(lens[li], terms[ti], sc);
                    int want = raw & 0xFF;
                    /* quad 0 corners 2,3 = row 1's k=0/1 */
                    if (g_fxSheet[0].cr[2] != want ||
                        g_fxSheet[0].cr[3] != want) lawOk = 0;
                    if (raw < 0) {
                        negSeen++;
                        if (g_fxSheet[0].cr[2] == 0 &&
                            g_fxSheet[0].cr[3] == 0) nonZeroOnNeg = 0;
                    }
                }
            }
        snprintf(buf, sizeof(buf),
                 "C1: the wrap law holds on all %d swept overshoot cases "
                 "(emitted == raw & 0xFF)", cases);
        check(cases > 0 && lawOk, buf);
        snprintf(buf, sizeof(buf),
                 "C2: negative-raw cases seen (%d) and EVERY one emits "
                 "non-zero (the old clamp emitted 0 on all of them)",
                 negSeen);
        check(negSeen > 0 && nonZeroOnNeg, buf);
    }

    /* ---- LEG D: the shipped map1_s02 stream — the fix is inert ------- */
    /* the VERBATIM emitter table (map1_s02.c:1488-1521 / the SU0203 GLB
     * stream block): len Q12(1.6) = 6553, tileLen Q12(0.5) = 2048, the
     * terminator len 0 (map1_s02.c:1517) — field_26E == len >= var_s4
     * always, the taper NEVER fires, every row keeps var_s2 = 0.        */
    {
        int allok = 1, total = 0;
        for (int sc = 0; sc < 2048; sc += 91) {
            int qn = draw_stream(6553, 0, sc, 2048, 1024 /* 90 deg */);
            for (int q = 0; q < qn; q++)
                for (int c = 0; c < 4; c++) {
                    total++;
                    if (g_fxSheet[q].cr[c] != LIGHT ||
                        g_fxSheet[q].cg[c] != LIGHT ||
                        g_fxSheet[q].cb[c] != LIGHT) allok = 0;
                }
        }
        snprintf(buf, sizeof(buf),
                 "D: the shipped map1_s02 law (terminator len 0): every "
                 "one of the %d emitted corners == the light passthrough "
                 "— old == new == engine on shipped data", total);
        check(total > 0 && allok, buf);
    }

    printf("\n%d ok, %d FAIL\n", g_ok, g_fail);
    return g_fail ? 1 : 0;
}
