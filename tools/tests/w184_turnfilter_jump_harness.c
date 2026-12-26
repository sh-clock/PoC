/* ==================================================================== */
/* w184_turnfilter_jump_harness.c — the TurnFilter jump-distance gate.    */
/*                                                                      */
/* THE FINDING ([F1] MINOR, the W184 zero-trust audit): the C twin of    */
/* camtrack.html's turn-filter jump test ran the displacement through    */
/* the float32 v3_dist chain AND cast the threshold:                     */
/*                                                                      */
/*   JS (camtrack.html:9379-9380, inside updateTrackCam):                */
/*     const jumped = turn.trackId !== tr.id || !turn.prevPos ||         */
/*       dist3(turn.prevPos, ev.pos) >                                  */
/*       Math.max(activeModelInfo().diag * 0.5, 0.5);                    */
/*   dist3 (camtrack.html:7463) = Math.hypot(b0-a0, b1-a1, b2-a2)        */
/*   — FLOAT64 distance, the threshold a compared double, NO float32     */
/*   cast anywhere.                                                     */
/*                                                                      */
/*   C (src/sh1_camera.c, cam_update_track, the pre-fix site):           */
/*     int jumped = (tf->trackId != tr) || !tf->hasPrev ||               */
/*                  v3_dist(tf->prevPos, ev.pos) > (float)jumpThresh;    */
/*   v3_dist = v3_len(v3_sub(a,b)) = sqrtf(float32 sub/dot) — the       */
/*   whole chain float32, plus the (float) threshold cast: two           */
/*   roundings the JS never performs. A wrap displacement within        */
/*   ~1 ulp32 of the threshold flips `jumped` (C slews where JS         */
/*   snaps). The fix is the file's own W132/W139 law — the same law     */
/*   this very function's angleTo/slerp pair already carries             */
/*   (quat_dot64) and every other dist3 site in sh1_camera.c already     */
/*   runs (cam_dist3_d, poly_lut_chords, the TRK_LINE chord): the        */
/*   delta in double from the accepted float32 stores, sqrt of the       */
/*   double sum (the W132 hypot idiom, <=1 ulp vs Math.hypot), the       */
/*   threshold compared uncast in double.                               */
/*                                                                      */
/* THE GATE drives the REAL cam_update_track (src/sh1_camera.c          */
/* unity-included, the dms_dump_harness.c / w181_cadence_walk_harness.c  */
/* prefix pattern) and reads `jumped` off the branch it selects: with    */
/* dt > 0 and the filter enabled, jumped snaps tf->q to the EXACT       */
/* target (bitwise identity for a yaw=pitch=0 fixed track) while        */
/* not-jumped slews tf->q at <= rateDegS — a seeded 90-degree offset     */
/* makes the two outcomes bit-distinct. The expected verdict is          */
/* computed in the harness with double math mirroring the JS op order   */
/* (Math.hypot AND the file's sqrt idiom, verdicts asserted to agree),  */
/* and the OLD float32 chain's verdict is computed alongside as the      */
/* discriminator witness (it must DISAGREE on the ulp-flip case,         */
/* proving the defect real, and agree everywhere else, proving the       */
/* non-flip paths unchanged).                                           */
/*                                                                      */
/* THE CASES (modelDiag = 1.0f -> threshold max(0.5, 0.5) = 0.5 double): */
/*   G1 THE WRAP-ULP FLIP: prev=(0,0,0), pos=(2e-4f, 0,                  */
/*      nextafterf(0.5f,0)) — the float64 distance lands ~1.0e-8 above   */
/*      0.5 (0.17 ulp32: well within the 1-ulp32 wrap class) while the  */
/*      float32 sub/dot/sqrtf chain rounds its dot to EXACTLY 0.25 and  */
/*      sqrtf's it to exactly 0.5f: old C slews, JS snaps.               */
/*   G2/G3 the far-from-threshold sanity pair (5.0 / ~0.0707).          */
/*   G4 the EXACT boundary: distance == 0.5 -> NOT jumped on both       */
/*      sides (strict >).                                               */
/*   G5/G6 one float32 ulp above/below the threshold on the plain axis   */
/*      (both sides agree — the fixed form keeps them).                 */
/*   G7 the short-circuit pair: !hasPrev and a trackId switch force      */
/*      jumped regardless of the distance (the || order stands).        */
/*   G8 a non-0.5 threshold (modelDiag = 4.0f -> 2.0): the boundary     */
/*      strictness and the uncast double compare at a second scale.     */
/*                                                                      */
/* run: cc -O2 -std=c99 -Wall -Wextra -Wno-unused-function -Isrc -o     */
/*      /var/tmp/w184_jump tools/tests/w184_turnfilter_jump_harness.c    */
/*      -lm && /var/tmp/w184_jump                                       */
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

/* ---- the sh1_main.c accessors (sh1_main.c is NOT included here;
 * the dms_dump_harness.c stub form) ---------------------------------- */
const char *sh1_main_glb_dir(void) { return ""; }
int sh1_log_verbose(void) { return 0; }

static int g_fail = 0;
static long g_checks = 0;
#define CHECK(cond, msg) do { \
    g_checks++; \
    if (!(cond)) { printf("FAIL: %s\n", msg); g_fail = 1; } \
    else          { printf("ok  : %s\n", msg); } \
} while (0)

/* ---- the JS twin, mirrored in float64 --------------------------------- */

/* dist3 (camtrack.html:7463): Math.hypot(b0-a0, b1-a1, b2-a2) — the
 * float64 distance on the stored components (the C stores are the
 * accepted float32 ones; the double reads them exactly). C99's hypot
 * carries no 3-arg form, so this is the scaled fdlibm-class oracle —
 * the max scaled out, the sqrt of the scaled squares, scaled back —
 * an independent float64 path from the sqrt idiom below (the file's
 * W132 law documents the sqrt form as the accepted Math.hypot twin,
 * <= 1 double ulp apart at these ordinary magnitudes). */
static double js_dist3_hypot(v3 a, v3 b) {
    double dx = fabs((double)b.x - (double)a.x);
    double dy = fabs((double)b.y - (double)a.y);
    double dz = fabs((double)b.z - (double)a.z);
    double m = dx;
    if (dy > m) m = dy;
    if (dz > m) m = dz;
    if (m == 0.0) return 0.0;
    return sqrt((dx/m)*(dx/m) + (dy/m)*(dy/m) + (dz/m)*(dz/m)) * m;
}
/* the file's W132 sqrt idiom — the form the fixed C computes (<= 1 ulp
 * vs Math.hypot; the verdicts are asserted to agree on every case). */
static double js_dist3_sqrt(v3 a, v3 b) {
    double dx = (double)a.x - (double)b.x;
    double dy = (double)a.y - (double)b.y;
    double dz = (double)a.z - (double)b.z;
    return sqrt(dx * dx + dy * dy + dz * dz);
}
/* Math.max(activeModelInfo().diag * 0.5, 0.5) — the double threshold. */
static double js_jump_thresh(float modelDiag) {
    double t = (double)modelDiag * 0.5;
    return t > 0.5 ? t : 0.5;
}
/* the OLD C verdict (the pre-fix form), kept as the discriminator
 * witness: the float32 v3_dist chain AND the (float) threshold cast. */
static int old32_jumped(v3 prev, v3 pos, float modelDiag) {
    double t = js_jump_thresh(modelDiag);
    return v3_dist(prev, pos) > (float)t;
}

/* ---- the driver: the real TurnFilter, `jumped` read off the branch --- */

/* Drive cam_update_track with a controlled TurnFilter and a yaw=pitch=0
 * TRK_FIXED track (ev.pos = tr->position verbatim; the target quat is
 * quat_from_euler_yxz(0,0,0) = bitwise identity). tf->q is seeded 90
 * degrees off the target, dt = 1/30 > 0, enabled = 1, rate 160 deg/s
 * (maxStep ~5.33 deg): jumped -> tf->q == identity (the snap); the
 * not-jumped slew branch leaves tf->q ~84.7 deg off it — the two
 * outcomes are bit-distinct, so `snapped` IS `jumped`.              */
static int drive_jumped(v3 prevPos, int hasPrev, v3 pos, float modelDiag,
                        int sameTrack) {
    static CamTrack tr;          /* stable address for the trackId test */
    memset(&tr, 0, sizeof(tr));
    tr.type = TRK_FIXED;
    tr.enabled = 1;
    tr.lookMode = LOOK_FIXED;    /* the else branch: ev.yaw = ev.pitch = 0 */
    tr.position = pos;
    tr.fovDeg = 60.0f;
    TurnFilter tf;
    turn_init(&tf);              /* enabled = 1, rateDegS = 160 */
    tf.trackId = sameTrack ? &tr : NULL;
    tf.hasPrev = hasPrev;
    tf.prevPos = prevPos;
    tf.q.x = 0.0f;               /* 90 deg about Y vs the identity target */
    tf.q.y = 0.707106781f;
    tf.q.z = 0.0f;
    tf.q.w = 0.707106781f;
    tf.hasQ = 1;
    CamPose cp = cam_update_track(&tf, &tr, 0.0, 1.0 / 30.0, modelDiag);
    /* the raw track eval must carry our controlled pos verbatim */
    if (cp.pos.x != pos.x || cp.pos.y != pos.y || cp.pos.z != pos.z) {
        printf("     (drive: ev.pos drifted from tr->position!)\n");
        g_fail = 1;
    }
    Quat want = quat_from_euler_yxz(0.0f, 0.0f, 0.0f);
    return tf.q.x == want.x && tf.q.y == want.y &&
           tf.q.z == want.z && tf.q.w == want.w;
}

/* one case: the JS-expected verdict (both float64 forms, asserted to
 * agree), the real TurnFilter's actual outcome, and the old-chain
 * witness (must agree with the JS everywhere EXCEPT the flip case). */
static void run_case(const char *name, v3 prev, int hasPrev, v3 pos,
                     float modelDiag, int sameTrack, int flipCase) {
    double T = js_jump_thresh(modelDiag);
    double dh = js_dist3_hypot(prev, pos);
    double ds = js_dist3_sqrt(prev, pos);
    int jsH = dh > T, jsS = ds > T;
    char msg[256];
    snprintf(msg, sizeof(msg),
             "%s: the float64 forms agree on the verdict (hypot %.17g, "
             "sqrt %.17g, thresh %.17g)", name, dh, ds, T);
    CHECK(jsH == jsS, msg);
    snprintf(msg, sizeof(msg),
             "%s: the TurnFilter %s the JS float64 verdict (jumped=%d)",
             name, "AGREES with", jsH);
    CHECK(drive_jumped(prev, hasPrev, pos, modelDiag, sameTrack) == jsH,
          msg);
    /* the witness: the old chain's own verdict against the JS one */
    if (flipCase) {
        snprintf(msg, sizeof(msg),
                 "%s: the OLD float32 chain DISAGREES here (the defect "
                 "witness — pre-fix C gave the wrong verdict)", name);
        CHECK(old32_jumped(prev, pos, modelDiag) != jsH, msg);
    } else {
        snprintf(msg, sizeof(msg),
                 "%s: the OLD float32 chain agrees here (behavior "
                 "unchanged)", name);
        CHECK(old32_jumped(prev, pos, modelDiag) == jsH, msg);
    }
}

int main(void) {
    printf("== W184: the TurnFilter jump distance in float64 (the W139 "
           "law) ==\n");
    const float DIAG = 1.0f;     /* -> max(diag*0.5, 0.5) = 0.5 exactly */
    const double ULP32 = 5.9604644775390625e-8;  /* 2^-24 at 0.5 */

    /* G1: THE NEAR-THRESHOLD WRAP-ULP FLIP. prev=(0,0,0),
     * pos=(2e-4f, 0, nextafterf(0.5f, 0)) — the float64 distance is
     * ~1.0e-8 above 0.5 (within 1 ulp32) while the float32 chain's dot
     * rounds to EXACTLY 0.25 -> sqrtf gives exactly 0.5f -> the strict
     * compare says not-jumped: pre-fix C SLEWED where JS SNAPS. */
    {
        v3 prev = {0.0f, 0.0f, 0.0f};
        v3 pos = {2.0e-4f, 0.0f, nextafterf(0.5f, 0.0f)};
        double d = js_dist3_hypot(prev, pos);
        char msg[256];
        snprintf(msg, sizeof(msg),
                 "G1a the case sits within 1 ulp32 ABOVE the threshold "
                 "(d=%.17g, d-0.5=%.3e)", d, d - 0.5);
        CHECK(d > 0.5 && (d - 0.5) <= ULP32, msg);
        run_case("G1 the wrap-ulp flip", prev, 1, pos, DIAG, 1, 1);
    }

    /* G2/G3: the far-from-threshold sanity pair — both sides agree, the
     * behavior is unchanged there (no flip possible that far out). */
    {
        v3 zero = {0.0f, 0.0f, 0.0f};
        v3 far = {5.0f, 0.0f, 0.0f};
        v3 near = {3.0f, 2.0f, 1.0f};
        v3 nudged = {3.05f, 2.04f, 1.03f};   /* d ~ 0.0707, far below 0.5 */
        run_case("G2 far above (d=5)", zero, 1, far, DIAG, 1, 0);
        run_case("G3 far below (d~0.07)", near, 1, nudged, DIAG, 1, 0);
    }

    /* G4: the EXACT boundary — dist == thresh on both sides (0.5 is
     * exact in float32 AND float64): strict > -> NOT jumped. */
    {
        v3 zero = {0.0f, 0.0f, 0.0f};
        v3 half = {0.5f, 0.0f, 0.0f};
        char msg[256];
        snprintf(msg, sizeof(msg),
                 "G4a the boundary distance is EXACTLY the threshold in "
                 "float64 (d=%.17g)", js_dist3_hypot(zero, half));
        CHECK(js_dist3_hypot(zero, half) == 0.5, msg);
        run_case("G4 exact-0.5 boundary", zero, 1, half, DIAG, 1, 0);
    }

    /* G5/G6: one float32 ulp above/below the threshold on the plain
     * axis — both sides agree, the fixed form keeps them. */
    {
        v3 zero = {0.0f, 0.0f, 0.0f};
        v3 up = {nextafterf(0.5f, 1.0f), 0.0f, 0.0f};
        v3 down = {nextafterf(0.5f, 0.0f), 0.0f, 0.0f};
        run_case("G5 0.5+1ulp32 axis", zero, 1, up, DIAG, 1, 0);
        run_case("G6 0.5-1ulp32 axis", zero, 1, down, DIAG, 1, 0);
    }

    /* G7: the short-circuit pair — !hasPrev and a trackId switch each
     * force jumped with a ZERO distance (the || order stands: trackId,
     * hasPrev, distance). */
    {
        v3 zero = {0.0f, 0.0f, 0.0f};
        CHECK(drive_jumped(zero, 0, zero, DIAG, 1) == 1,
              "G7a !hasPrev forces jumped (zero distance)");
        CHECK(drive_jumped(zero, 1, zero, DIAG, 0) == 1,
              "G7b a trackId switch forces jumped (zero distance)");
    }

    /* G8: a non-0.5 threshold (modelDiag = 4.0f -> 2.0): the boundary
     * strictness and the uncast double compare at a second scale. */
    {
        v3 zero = {0.0f, 0.0f, 0.0f};
        v3 two = {2.0f, 0.0f, 0.0f};
        /* one float32 ulp above 2.0 (2.0000001f would round back DOWN to
         * 2.0f — below half a ulp32 at this scale) */
        v3 above = {nextafterf(2.0f, 3.0f), 0.0f, 0.0f};
        v3 below = {1.9f, 0.0f, 0.0f};
        run_case("G8a exact-2.0 boundary", zero, 1, two, 4.0f, 1, 0);
        run_case("G8b just above 2.0", zero, 1, above, 4.0f, 1, 0);
        run_case("G8c below 2.0", zero, 1, below, 4.0f, 1, 0);
    }

    printf("w184 turnfilter jump harness: %ld checks, %s\n", g_checks,
           g_fail ? "FAIL" : "ALL PASS");
    return g_fail;
}
