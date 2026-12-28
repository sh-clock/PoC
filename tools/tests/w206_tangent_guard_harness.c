/* ==================================================================== */
/* w206_tangent_guard_harness.c — the tangent-length guard's falsy      */
/* `|| 1` law gate (the W198 F2 finding, the PRV-Q-corrected form —     */
/* replaces the held #1013 harness whose oracle asserted the C's own   */
/* behavior instead of the twin's).                                     */
/*                                                                      */
/* THE LAW (node-proven this session, W206): JS `||` fires on EVERY     */
/* falsy number: 0, -0 and NaN — `NaN || 1 -> 1`, `0 || 1 -> 1`,        */
/* `-0 || 1 -> 1`; a tiny nonzero (1e-12) is TRUTHY and passes (the     */
/* twin divides by the tiny value). The twin (camtrack.html):          */
/*                                                                      */
/*   circle path/lazy :8018:  const L = Math.hypot(tx, tz) || 1;         */
/*   circle normal   :8022:  const L = Math.hypot(tx, tz) || 1;         */
/*   figure8         :8119:  const L = Math.hypot(tx, tz) || 1;         */
/*                                                                      */
/* The exact C twin law: `if (Ll == 0.0 || isnan(Ll)) Ll = 1.0;`          */
/* (Ll == 0.0 catches -0 too: -0 == 0 is true in IEEE).                */
/*                                                                      */
/* THE HISTORY: the pristine C ran `if (Ll < 1e-9) Ll = 1;` — it       */
/* reset the whole (0,1e-9) band (where the twin divides by the tiny    */
/* value) and passed NaN through (NaN < 1e-9 is false -> Ll stays NaN  */
/* -> EVERY component of the tangent that had a finite numerator       */
/* became NaN, diverging from the twin's finite ones). The first       */
/* W198 fix (#1013) read the twin as exact-zero-only ("NaN is truthy")  */
/* — backwards: NaN is FALSY; the PRV-Q verdict held it. This gate      */
/* pins the corrected law.                                              */
/*                                                                      */
/* THE GATE drives the REAL camtrack_eval (src/sh1_camera.c unity-     */
/* included, the w198_lookat_add3_harness.c pattern) against a JS-law  */
/* oracle written from the twin's text:                                 */
/*   G1 circle  Ll == 0        -> tangent [0,0,0], lookAt == pos        */
/*      (both old and new reset exact 0 — the shared control),         */
/*   G2 circle  Ll == 1e-12    -> the twin divides by the tiny value     */
/*      (a ~unit tangent; the OLD code reset to 1 -> lookAt == pos —    */
/*      THE BAND DISCRIMINATOR: pristine main FAILS this leg),          */
/*   G3 circle 'normal'        -> the same law through                  */
/*      cam_normal_from_tangent (the :589 site),                        */
/*   G4 circle  NaN radiusX    -> the falsy-NaN substitution: tangent   */
/*      [NaN, 0, tz/1] — lookAt.x NaN, lookAt.z FINITE (== pos.z + tz).  */
/*      THE NaN DISCRIMINATOR: pristine main AND the #1013 form both     */
/*      leave lookAt.z NaN (Ll=NaN divides the finite tz into NaN);     */
/*      the corrected law matches the twin. y finite (== pos.y).        */
/*   G5-G7 the figure8 site: the same three legs (Ll==0 control,        */
/*      Ll==1e-12 band discriminator, NaN discriminator),              */
/*   G8 the live-data control: authored radii (13.75) — the guard never */
/*      fires (the loader clamps radiusX/Z >= 0.01, semiX/Z >= 0.02),   */
/*      the oracle == the eval bitwise (the corpus is byte-identical).  */
/*                                                                      */
/* run: cc -O2 -std=c99 -Wall -Wextra -Wno-unused-function -Isrc -o     */
/*      /tmp/w206tg tools/tests/w206_tangent_guard_harness.c -lm &&      */
/*      /tmp/w206tg                                                     */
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

/* ---- the JS-law oracles (camtrack.html:8005-8023 circle,              */
/* :8099-8123 figure8), written from the twin's text: the guard is      */
/* `Math.hypot(tx, tz) || 1` — the FALSY law: 0, -0 and NaN all          */
/* substitute 1 (node-proven); a tiny nonzero divides. The angle rides  */
/* the untouched cam_angle_at (the W89-C-verified law); the lookAt sum  */
/* rides the branch's own f64-add3 form (W198 F1 — one cast at the      */
/* store, matching the eval). Each oracle returns the guard's actual   */
/* pre-guard Ll so the caller can pin the band.                        */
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
    if (Ll == 0.0 || isnan(Ll)) Ll = 1.0;   /* the JS || 1: falsy -> 1 */
    double tdir = dir;                 /* LOOP_LOOP: the W117 flip never fires */
    double px = (double)tr->center.x + (double)tr->radiusX * cos(rad);
    double py = (double)tr->center.y;
    double pz = (double)tr->center.z + (double)tr->radiusZ * sin(rad);
    if (tr->lookMode == LOOK_NORMAL) {
        v3 tan = { (float)(tdir * tx / Ll), 0.0f, (float)(tdir * tz / Ll) };
        v3 nrm = cam_normal_from_tangent(tan, tr->normalDirection);
        out->x = (float)(px + (double)nrm.x);
        out->y = (float)(py + (double)nrm.y);
        out->z = (float)(pz + (double)nrm.z);
    } else {
        out->x = (float)(px + tdir * tx / Ll);
        out->y = (float)(py);
        out->z = (float)(pz + tdir * tz / Ll);
    }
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
    if (Ll == 0.0 || isnan(Ll)) Ll = 1.0;   /* the JS || 1: falsy -> 1 */
    double px = (double)tr->center.x + (double)tr->semiX * sin(rad);
    double py = (double)tr->center.y;
    double pz = (double)tr->center.z + (double)tr->semiZ * sin(2.0 * rad);
    out->x = (float)(px + dir * tx / Ll);
    out->y = (float)(py);
    out->z = (float)(pz + dir * tz / Ll);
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
    printf("== W206: the tangent-length guard is the twin's falsy || 1 law "
           "(PRV-Q-corrected) ==\n");
    char msg[256];
    v3 js;

    /* ---- G1: circle, Ll == 0 exactly (both radii 0) — the shared      */
    /* control: 0 is falsy, the twin substitutes 1, the tangent is       */
    /* [0,0,0], lookAt == pos. The OLD code resets exact 0 too. -------- */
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

    /* ---- G2: circle, Ll ~ 1e-12 (radii 1e-12, 45 deg) — THE BAND      */
    /* DISCRIMINATOR: the twin divides by the tiny value (a ~unit        */
    /* tangent); the OLD code reset to 1 (tangent ~1e-12, lookAt == pos)*/
    {
        CamTrack tr = mk_circle(LOOK_PATH, 1e-12f, 1e-12f, 45.0f);
        TrackEv ev = camtrack_eval(&tr, 1.0);
        double Ll = circle_js_lookAt(&tr, 1.0, &js);
        snprintf(msg, sizeof(msg),
                 "G2 precondition: the circle Ll is in the (0,1e-9) band (measured %.3e)", Ll);
        CHECK(Ll > 0.0 && Ll < 1e-9, msg);
        snprintf(msg, sizeof(msg),
                 "G2 circle Ll==1e-12: the eval divides by the tiny value — the twin law (moved %.6f m)",
                 (double)(ev.lookAt.x - ev.pos.x));
        CHECK(ev.hasLookAt && same3(&ev.lookAt, &js), msg);
        /* the moved-by-~0.707 witness (the OLD form stays at pos) */
        CHECK(fabsf(ev.lookAt.x - ev.pos.x) > 0.5f &&
              fabsf(ev.lookAt.z - ev.pos.z) > 0.5f,
              "G2 circle Ll==1e-12: the tangent is ~unit (the old form left lookAt == pos)");
    }

    /* ---- G3: the circle 'normal' site (the :589 guard) --------------- */
    {
        CamTrack tr = mk_circle(LOOK_NORMAL, 1e-12f, 1e-12f, 45.0f);
        TrackEv ev = camtrack_eval(&tr, 1.0);
        double Ll = circle_js_lookAt(&tr, 1.0, &js);
        (void)Ll;
        CHECK(ev.hasLookAt && same3(&ev.lookAt, &js),
              "G3 circle normal Ll==1e-12: the same falsy law at the :589 site");
    }

    /* ---- G4: circle, NaN radiusX — THE NaN DISCRIMINATOR: NaN is     */
    /* FALSY (node: NaN || 1 -> 1), so the twin substitutes 1 and the    */
    /* FINITE components divide by 1: tangent [NaN, 0, tz] — lookAt.x    */
    /* NaN, lookAt.y == pos.y, lookAt.z FINITE == pos.z + tz. The       */
    /* pristine `Ll < 1e-9` (NaN < 1e-9 false -> Ll stays NaN) AND the   */
    /* #1013 exact-zero form BOTH leave lookAt.z NaN (tz/NaN) — the     */
    /* audit F2 case-(b) divergence the fix exists to close. ---------- */
    {
        CamTrack tr = mk_circle(LOOK_PATH, (float)NAN, 5.0f, 30.0f);
        TrackEv ev = camtrack_eval(&tr, 1.0);
        circle_js_lookAt(&tr, 1.0, &js);
        CHECK(ev.hasLookAt && isnan(ev.lookAt.x) && !isnan(ev.lookAt.y) &&
              !isnan(ev.lookAt.z),
              "G4 circle NaN radiusX: x NaN, y finite, z FINITE (the falsy->1 substitution)");
        CHECK(isnan(js.x) && !isnan(js.y) && !isnan(js.z),
              "G4 oracle: the twin's own NaN law (x NaN, z finite)");
        CHECK(ev.lookAt.y == js.y && ev.lookAt.z == js.z,
              "G4 circle NaN: the finite y/z components are bitwise the twin's");
    }

    /* ---- G5: figure8, Ll == 0 exactly (both semis 0) — control ------- */
    {
        CamTrack tr = mk_fig8(LOOK_PATH, 0.0f, 0.0f, 10.0f);
        TrackEv ev = camtrack_eval(&tr, 1.0);
        double Ll = fig8_js_lookAt(&tr, 1.0, &js);
        CHECK(Ll == 0.0, "G5 precondition: the figure8 Ll==0 leg is exact 0");
        CHECK(ev.hasLookAt && same3(&ev.lookAt, &js),
              "G5 figure8 Ll==0: tangent [0,0,0], lookAt == pos (both forms reset exact 0)");
    }

    /* ---- G6: figure8, Ll ~ 1e-12 (semis 1e-12, 0 deg: Ll = sqrt(5)e-12)
     * — THE BAND DISCRIMINATOR at the figure8 site. -------------------- */
    {
        CamTrack tr = mk_fig8(LOOK_PATH, 1e-12f, 1e-12f, 0.0f);
        TrackEv ev = camtrack_eval(&tr, 1.0);
        double Ll = fig8_js_lookAt(&tr, 1.0, &js);
        snprintf(msg, sizeof(msg),
                 "G6 precondition: the figure8 Ll is in the (0,1e-9) band (measured %.3e)", Ll);
        CHECK(Ll > 0.0 && Ll < 1e-9, msg);
        snprintf(msg, sizeof(msg),
                 "G6 figure8 Ll==1e-12: the eval divides by the tiny value — the twin law (moved %.6f m)",
                 (double)(ev.lookAt.x - ev.pos.x));
        CHECK(ev.hasLookAt && same3(&ev.lookAt, &js), msg);
        CHECK(fabsf(ev.lookAt.x - ev.pos.x) > 0.2f ||
              fabsf(ev.lookAt.z - ev.pos.z) > 0.2f,
              "G6 figure8 Ll==1e-12: the tangent is ~unit (the old form left lookAt == pos)");
    }

    /* ---- G7: figure8, NaN semiX — the NaN DISCRIMINATOR (the G4 law  */
    /* at the figure8 site: tangent [NaN, 0, tz], lookAt.z FINITE). ----- */
    {
        CamTrack tr = mk_fig8(LOOK_PATH, (float)NAN, 1.5f, 0.0f);
        TrackEv ev = camtrack_eval(&tr, 1.0);
        fig8_js_lookAt(&tr, 1.0, &js);
        CHECK(ev.hasLookAt && isnan(ev.lookAt.x) && !isnan(ev.lookAt.y) &&
              !isnan(ev.lookAt.z),
              "G7 figure8 NaN semiX: x NaN, y finite, z FINITE (the falsy->1 substitution)");
        CHECK(isnan(js.x) && !isnan(js.y) && !isnan(js.z),
              "G7 oracle: the twin's own NaN law (x NaN, z finite)");
        CHECK(ev.lookAt.y == js.y && ev.lookAt.z == js.z,
              "G7 figure8 NaN: the finite y/z components are bitwise the twin's");
    }

    /* ---- G8: the live-data control — authored radii (the loader's     */
    /* clamp floor is 0.01/0.02): the guard never fires, the eval is     */
    /* bitwise the twin law (== the OLD behavior: the guards differ      */
    /* only inside (0,1e-9] and on NaN — the corpus shots are            */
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
              "G8 live-data control (figure8): bitwise the twin law on authored semis");
    }

    printf("w206 tangent-guard harness: %ld checks, %s\n", g_checks,
           g_fail ? "FAIL" : "ALL PASS");
    return g_fail;
}
