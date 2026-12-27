/* ==================================================================== */
/* w198_tangent_guard_harness.c — the tangent-length guard's exact-zero  */
/* law gate (W198 F2).                                                   */
/*                                                                      */
/* THE FINDING (W198-B F2, re-verified): the circle and figure8         */
/* tangent guards in camtrack_eval ran                                  */
/*                                                                      */
/*   C (src/sh1_camera.c, pre-fix):  double Ll = sqrt(tx*tx + tz*tz);   */
/*                                   if (Ll < 1e-9) Ll = 1;             */
/*                                                                      */
/* at sh1_camera.c:548-549 (circle path/lazy), :555-556 (circle         */
/* normal) and :752-753 (figure8) — while the JS twin's guard is        */
/*                                                                      */
/*   JS (camtrack.html:8018, :8022 circle; :8119 figure8):              */
/*       const L = Math.hypot(tx, tz) || 1;                             */
/*                                                                      */
/* JS `||` fires ONLY on exact 0 (the sole falsy number): a NaN         */
/* hypot is TRUTHY, so NaN passes through and the tangent is NaN (the   */
/* JS's own law, not a guard); any 0 < L < 1e-9 divides by the tiny     */
/* value, substituting nothing. The C's `< 1e-9` reset diverged on      */
/* the whole (0, 1e-9) band (it divided by 1 where the JS divides by    */
/* L) and agreed on NaN only by accident (NaN < 1e-9 is false).         */
/*                                                                      */
/* THE FIX: `if (Ll == 0.0) Ll = 1.0;` — the exact-zero || 1 law, at    */
/* all three sites; the sqrt form stays (the file's W132 documented     */
/* <=1-ulp Math.hypot idiom). DEAD-ON-DATA: both loaders clamp the      */
/* operands away from the band — radiusX/radiusZ >= 0.01                */
/* (sh1_camdat.c:404-405; JS Math.max(...,0.01), camtrack.html:         */
/* 8574-8575) and semiX/semiZ >= 0.02 (sh1_camdat.c:537-540; JS         */
/* Math.max(...,0.02), camtrack.html:8685-8686) — so a live circle      */
/* Ll >= 0.01 and a live figure8 Ll >= 0.0139 (the F2 measured floor);  */
/* NaN is impossible (jnumfin/fin reject non-finite). The guard can     */
/* fire only on a hand-built CamTrack handed straight to the pure       */
/* camtrack_eval — exactly what this gate does.                         */
/*                                                                      */
/* THE GATE drives the REAL camtrack_eval (src/sh1_camera.c unity-      */
/* included, the w198_lookat_add3_harness.c pattern) against a JS-law   */
/* oracle written from the camtrack.html text (angle law via the        */
/* untouched cam_angle_at; sum via the branch's own v3_add f32 form):   */
/*   G1 circle  Ll == 0        -> tangent [0,0,0], lookAt == pos        */
/*      (both old and new reset exact 0 — the shared case),            */
/*   G2 circle  Ll == 1e-12    -> the JS divides by the tiny value      */
/*      (a ~unit tangent; the OLD code reset to 1 -> lookAt == pos —    */
/*      THE DISCRIMINATOR: the pristine baseline FAILS this check),     */
/*   G3 circle 'normal'        -> the same law through                  */
/*      cam_normal_from_tangent (the :555-556 site — discriminator),    */
/*   G4 circle  NaN radius     -> NaN passes (NaN is truthy): NaN x/z,  */
/*      finite y — the JS's own degenerate behavior (pins that the new  */
/*      guard does NOT swallow NaN),                                   */
/*   G5-G7 the figure8 site: the same three legs (Ll==0, Ll==1e-12 the  */
/*      discriminator, NaN passes),                                    */
/*   G8 the live-data control: authored radii (13.75) — the guard never */
/*      fires (Ll > 1e-9), the oracle == the eval, i.e. the fix is      */
/*      invisible on every loader-clamped track (the t=1.0 corpus is    */
/*      byte-identical).                                                */
/*                                                                      */
/* run: cc -O2 -std=c99 -Wall -Wextra -Wno-unused-function -Isrc -o     */
/*      /tmp/w198tg tools/tests/w198_tangent_guard_harness.c -lm &&     */
/*      /tmp/w198tg                                                     */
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

/* ---- the sh1_main.c accessors (the dms_dump_harness.c stub form) ----- */
const char *sh1_main_glb_dir(void) { return ""; }
int sh1_log_verbose(void) { return 0; }

static int g_fail = 0;
static long g_checks = 0;
#define CHECK(cond, msg) do { \
    g_checks++; \
    if (!(cond)) { printf("FAIL: %s\n", msg); g_fail = 1; } \
    else          { printf("ok  : %s\n", msg); } \
} while (0)

static uint32_t fbits(float f) { uint32_t u; memcpy(&u, &f, 4); return u; }
static int same3(const v3 *a, const v3 *b) {
    return fbits(a->x) == fbits(b->x) && fbits(a->y) == fbits(b->y) &&
           fbits(a->z) == fbits(b->z);
}

/* ---- the JS-law oracles (camtrack.html:8005-8023 circle,             */
/* :8099-8123 figure8), written from the twin's text: the guard is      */
/* `Math.hypot(tx, tz) || 1` — exact 0 only; NaN passes. The angle      */
/* rides the untouched cam_angle_at (the W89-C-verified law); the sum   */
/* rides the branch's own v3_add f32 form (this branch does not touch   */
/* the lookAt sum — that is W198 F1's separate fix). Each oracle        */
/* returns the guard's actual pre-guard Ll so the caller can pin the    */
/* band.                                                                */
static double circle_js_lookAt(const CamTrack *tr, double t, v3 *out) {
    double dir = tr->direction ? -1.0 : 1.0;
    int bounded = tr->arcBounds && tr->arcMaxDeg > tr->arcMinDeg;
    double w = fabs(tr->speedDegS);
    double th = cam_angle_at(t, tr->startAngleDeg, w, dir, bounded,
                             bounded ? tr->arcMinDeg : 0,
                             bounded ? tr->arcMaxDeg : 0, tr->loopMode);
    double rad = th * CAM_DEG;
    double tx = -(double)tr->radiusX * sin(rad), tz = (double)tr->radiusZ * cos(rad);
    double Ll = sqrt(tx * tx + tz * tz);
    if (Ll == 0.0) Ll = 1.0;          /* the JS || 1: exact 0 only */
    double tdir = dir;                 /* LOOP_LOOP: the W117 flip never fires */
    v3 pos = { (float)((double)tr->center.x + (double)tr->radiusX * cos(rad)),
               tr->center.y,
               (float)((double)tr->center.z + (double)tr->radiusZ * sin(rad)) };
    v3 tan = { (float)(tdir * tx / Ll), 0.0f, (float)(tdir * tz / Ll) };
    if (tr->lookMode == LOOK_NORMAL)
        *out = v3_add(pos, cam_normal_from_tangent(tan, tr->normalDirection));
    else
        *out = v3_add(pos, tan);
    return sqrt(tx * tx + tz * tz);    /* the pre-guard length */
}

static double fig8_js_lookAt(const CamTrack *tr, double t, v3 *out) {
    double dir = tr->direction ? -1.0 : 1.0;
    double aMin = dir > 0 ? (double)tr->startAngleDeg
                          : (double)tr->startAngleDeg - 360.0;
    double aMax = dir > 0 ? (double)tr->startAngleDeg + 360.0
                          : (double)tr->startAngleDeg;
    double th = cam_angle_at(t, tr->startAngleDeg, fabs((double)tr->speedDegS),
                             dir, 1, aMin, aMax, tr->loopMode);
    double rad = th * CAM_DEG;
    double tx = (double)tr->semiX * cos(rad);
    double tz = 2.0 * (double)tr->semiZ * cos(2.0 * rad);
    double Ll = sqrt(tx * tx + tz * tz);
    if (Ll == 0.0) Ll = 1.0;          /* the JS || 1: exact 0 only */
    v3 pos = { (float)((double)tr->center.x + (double)tr->semiX * sin(rad)),
               tr->center.y,
               (float)((double)tr->center.z + (double)tr->semiZ * sin(2.0 * rad)) };
    v3 tan = { (float)(dir * tx / Ll), 0.0f, (float)(dir * tz / Ll) };
    if (tr->lookMode == LOOK_NORMAL)
        *out = v3_add(pos, cam_normal_from_tangent(tan, tr->normalDirection));
    else
        *out = v3_add(pos, tan);
    return sqrt(tx * tx + tz * tz);
}

/* a minimal circle track (memset-zeroed then the fields the eval reads) */
static CamTrack mk_circle(int lookMode, float rX, float rZ, float startDeg) {
    CamTrack tr;
    memset(&tr, 0, sizeof(tr));
    tr.type = TRK_CIRCLE;
    tr.enabled = 1;
    tr.lookMode = lookMode;
    tr.loopMode = LOOP_LOOP;
    tr.fovDeg = 60.0f;
    tr.center.x = 3.5f; tr.center.y = 1.25f; tr.center.z = -7.75f;
    tr.radiusX = rX; tr.radiusZ = rZ;
    tr.startAngleDeg = startDeg;
    tr.speedDegS = 0.0f;              /* th == startAngleDeg for all t */
    return tr;
}

static CamTrack mk_fig8(int lookMode, float sX, float sZ, float startDeg) {
    CamTrack tr;
    memset(&tr, 0, sizeof(tr));
    tr.type = TRK_FIGURE8;
    tr.enabled = 1;
    tr.lookMode = lookMode;
    tr.loopMode = LOOP_LOOP;
    tr.fovDeg = 60.0f;
    tr.center.x = -2.25f; tr.center.y = 4.5f; tr.center.z = 9.5f;
    tr.semiX = sX; tr.semiZ = sZ;
    tr.startAngleDeg = startDeg;
    tr.speedDegS = 0.0f;
    return tr;
}

int main(void) {
    printf("== W198 F2: the tangent-length guard is the twin's exact-zero || 1 law ==\n");
    char msg[256];
    v3 js;

    /* ---- G1: circle, Ll == 0 exactly (both radii 0) — the shared case:
     * the JS substitutes 1, the tangent is [0,0,0], lookAt == pos. The
     * OLD code resets exact 0 too, so this leg passes on both. -------- */
    {
        CamTrack tr = mk_circle(LOOK_PATH, 0.0f, 0.0f, 30.0f);
        TrackEv ev = camtrack_eval(&tr, 1.0);
        double Ll = circle_js_lookAt(&tr, 1.0, &js);
        CHECK(Ll == 0.0, "G1 precondition: the circle Ll==0 leg is exact 0");
        CHECK(ev.hasLookAt && same3(&ev.lookAt, &js),
              "G1 circle Ll==0: tangent [0,0,0], lookAt == pos (both forms reset exact 0)");
        CHECK(fbits(ev.lookAt.x) == fbits(ev.pos.x) &&
              fbits(ev.lookAt.y) == fbits(ev.pos.y) &&
              fbits(ev.lookAt.z) == fbits(ev.pos.z),
              "G1 circle Ll==0: lookAt is bitwise the pos (the degenerate tangent)");
    }

    /* ---- G2: circle, Ll ~ 1e-12 (radii 1e-12, 45 deg) — THE
     * DISCRIMINATOR: the JS divides by the tiny value (a ~unit
     * tangent); the OLD code reset to 1 (tangent ~1e-12, lookAt == pos). */
    {
        CamTrack tr = mk_circle(LOOK_PATH, 1e-12f, 1e-12f, 45.0f);
        TrackEv ev = camtrack_eval(&tr, 1.0);
        double Ll = circle_js_lookAt(&tr, 1.0, &js);
        snprintf(msg, sizeof(msg),
                 "G2 precondition: the circle Ll is in the (0,1e-9) band (measured %.3e)", Ll);
        CHECK(Ll > 0.0 && Ll < 1e-9, msg);
        snprintf(msg, sizeof(msg),
                 "G2 circle Ll==1e-12: the eval divides by the tiny value — the JS law (moved %.6f m)",
                 (double)(ev.lookAt.x - ev.pos.x));
        CHECK(ev.hasLookAt && same3(&ev.lookAt, &js), msg);
        /* the moved-by-~0.707 witness (the OLD form stays at pos) */
        CHECK(fabsf(ev.lookAt.x - ev.pos.x) > 0.5f &&
              fabsf(ev.lookAt.z - ev.pos.z) > 0.5f,
              "G2 circle Ll==1e-12: the tangent is ~unit (the old form left lookAt == pos)");
    }

    /* ---- G3: the circle 'normal' site (the :555-556 guard) ------------ */
    {
        CamTrack tr = mk_circle(LOOK_NORMAL, 1e-12f, 1e-12f, 45.0f);
        TrackEv ev = camtrack_eval(&tr, 1.0);
        double Ll = circle_js_lookAt(&tr, 1.0, &js);
        (void)Ll;
        CHECK(ev.hasLookAt && same3(&ev.lookAt, &js),
              "G3 circle normal Ll==1e-12: the same exact-zero law at the :555-556 site");
    }

    /* ---- G4: circle, NaN radius — NaN is TRUTHY: it passes through,
     * the tangent and the lookAt are NaN (the JS's own degenerate law;
     * pins that the new guard does NOT swallow NaN). Both old and new
     * agree here (NaN < 1e-9 is false too) — the shared NaN case. ----- */
    {
        CamTrack tr = mk_circle(LOOK_PATH, (float)NAN, 5.0f, 30.0f);
        TrackEv ev = camtrack_eval(&tr, 1.0);
        circle_js_lookAt(&tr, 1.0, &js);
        CHECK(ev.hasLookAt && isnan(ev.lookAt.x) && isnan(ev.lookAt.z) &&
              !isnan(ev.lookAt.y) && !isnan(js.y) && isnan(js.x) && isnan(js.z),
              "G4 circle NaN: the length passes through (NaN || 1 keeps NaN); x/z NaN, y finite");
        CHECK(ev.lookAt.y == js.y,
              "G4 circle NaN: the finite middle component rides the pos (bitwise)");
    }

    /* ---- G5: figure8, Ll == 0 exactly (both semis 0) ------------------ */
    {
        CamTrack tr = mk_fig8(LOOK_PATH, 0.0f, 0.0f, 10.0f);
        TrackEv ev = camtrack_eval(&tr, 1.0);
        double Ll = fig8_js_lookAt(&tr, 1.0, &js);
        CHECK(Ll == 0.0, "G5 precondition: the figure8 Ll==0 leg is exact 0");
        CHECK(ev.hasLookAt && same3(&ev.lookAt, &js),
              "G5 figure8 Ll==0: tangent [0,0,0], lookAt == pos (both forms reset exact 0)");
    }

    /* ---- G6: figure8, Ll ~ 1e-12 (semis 1e-12, 0 deg: Ll = sqrt(5)e-12)
     * — THE DISCRIMINATOR at the :752-753 site. ------------------------ */
    {
        CamTrack tr = mk_fig8(LOOK_PATH, 1e-12f, 1e-12f, 0.0f);
        TrackEv ev = camtrack_eval(&tr, 1.0);
        double Ll = fig8_js_lookAt(&tr, 1.0, &js);
        snprintf(msg, sizeof(msg),
                 "G6 precondition: the figure8 Ll is in the (0,1e-9) band (measured %.3e)", Ll);
        CHECK(Ll > 0.0 && Ll < 1e-9, msg);
        snprintf(msg, sizeof(msg),
                 "G6 figure8 Ll==1e-12: the eval divides by the tiny value — the JS law (moved %.6f m)",
                 (double)(ev.lookAt.x - ev.pos.x));
        CHECK(ev.hasLookAt && same3(&ev.lookAt, &js), msg);
        CHECK(fabsf(ev.lookAt.x - ev.pos.x) > 0.2f ||
              fabsf(ev.lookAt.z - ev.pos.z) > 0.2f,
              "G6 figure8 Ll==1e-12: the tangent is ~unit (the old form left lookAt == pos)");
    }

    /* ---- G7: figure8, NaN semi — NaN passes --------------------------- */
    {
        CamTrack tr = mk_fig8(LOOK_PATH, (float)NAN, 1.5f, 0.0f);
        TrackEv ev = camtrack_eval(&tr, 1.0);
        fig8_js_lookAt(&tr, 1.0, &js);
        CHECK(ev.hasLookAt && isnan(ev.lookAt.x) && isnan(ev.lookAt.z) &&
              !isnan(ev.lookAt.y) && isnan(js.x) && isnan(js.z),
              "G7 figure8 NaN: the length passes through (NaN || 1 keeps NaN); x/z NaN, y finite");
    }

    /* ---- G8: the live-data control — authored radii (the loader's     */
    /* clamp floor is 0.01/0.02): the guard never fires, the eval is     */
    /* bitwise the JS law (== the OLD behavior: the two guards differ    */
    /* only inside (0,1e-9] and on nothing else — the corpus shots are    */
    /* byte-identical). ------------------------------------------------- */
    {
        CamTrack tr = mk_circle(LOOK_PATH, 13.75f, 13.75f, 19.0f);
        tr.speedDegS = 30.0f;
        TrackEv ev = camtrack_eval(&tr, 2.75);
        double Ll = circle_js_lookAt(&tr, 2.75, &js);
        snprintf(msg, sizeof(msg),
                 "G8 precondition: authored radii put Ll above the band (measured %.3f)", Ll);
        CHECK(Ll >= 0.01, msg);
        CHECK(ev.hasLookAt && same3(&ev.lookAt, &js),
              "G8 live-data control: the guard is invisible on loader-clamped tracks");

        CamTrack t8 = mk_fig8(LOOK_PATH, 2.0f, 1.5f, 0.0f);
        t8.speedDegS = 12.0f;
        TrackEv ev8 = camtrack_eval(&t8, 3.25);
        double L8 = fig8_js_lookAt(&t8, 3.25, &js);
        (void)L8;
        CHECK(ev8.hasLookAt && same3(&ev8.lookAt, &js),
              "G8 live-data control (figure8): bitwise the JS law on authored semis");
    }

    printf("w198 tangent-guard harness: %ld checks, %s\n", g_checks,
           g_fail ? "FAIL" : "ALL PASS");
    return g_fail;
}
