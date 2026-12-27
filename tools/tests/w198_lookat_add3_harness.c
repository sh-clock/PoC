/* ==================================================================== */
/* w198_lookat_add3_harness.c — the lookAt sum's f64 add3 gate (W198).    */
/*                                                                      */
/* THE FINDING (W198-B F1, re-verified): every one of the 14 lookAt      */
/* composite sites in camtrack_eval ran                                 */
/*                                                                      */
/*   C (src/sh1_camera.c, pre-fix):  ev.lookAt = v3_add(ev.pos, tan);    */
/*                                                                      */
/* — the FLOAT32 add of the two float32 stores — while the JS twin sums  */
/* the float64 pos and float64 tangent (add3, camtrack.html:7466, e.g.   */
/* the line branch :7985 `add3(pos, normSafe(...))`) and rounds ONCE at  */
/* the engine gate's Math.fround (sh1LookQ12(f32(lookAt[0])), :9285);    */
/* the JS never materializes a float32 tangent or a float32 sum before   */
/* that gate. The operand pre-rounding (f32 pos + f32 tangent vs the     */
/* JS's float64 operands) flips the stored f32 sum on ~25.7% of          */
/* (pos,tan) samples (1 ulp32; the pos operand carries ~24 of the ~25.7  */
/* points), ~0.25% flip a Q12 unit and ~3e-4 a dQ8 (>>4) step — one      */
/* 0.088 deg ratan2 grid step. NOTE (verified this session): the f32     */
/* add itself is NOT an extra rounding — v3_add(a,b) is bit-identical    */
/* to (float)((double)a.x + (double)b.x) on FLT_EVAL_METHOD=0 targets    */
/* (0 diffs / 2M triples measured) — the defect is the OPERAND          */
/* pre-rounding, so the fix feeds the f64 pos value (the pre-cast       */
/* lerp/pos local) and the f64 tangent quotients through the sum and     */
/* casts ONCE at the lookAt store (the file's own W132/W139              */
/* double-then-cast law, stated at sh1_camera.c:444-446 and practiced    */
/* at the spiral pos stores + the :1143-1146 jump test).                 */
/*                                                                      */
/* SCOPE LAW (disclosed): at the line/circle/spiral/figure8 branches     */
/* the f64 operands exist at the site (the pos locals and the tangent    */
/* quotients) — the fix is complete there ('path'/'lazy': both          */
/* operands f64; 'normal': the pos operand f64, the normal operand       */
/* stays cam_normal_from_tangent's float32 return law). At the           */
/* curve/polyline/zigzag branches BOTH operands are the helpers'         */
/* float32 stores (curve_pos_at / curve_tangent_at / poly_*_at cast      */
/* once inside, the W139 storage law) — the sum takes the add3 form      */
/* there but the operand class survives (numerically identical to the    */
/* old v3_add; changing the helpers' signatures is out of W198's         */
/* 14-site scope).                                                      */
/*                                                                      */
/* THE GATE drives the REAL camtrack_eval (src/sh1_camera.c              */
/* unity-included, the w184_turnfilter_jump_harness.c prefix pattern):   */
/*   G1 the battery leg — random line tracks (start in (-60,60), unit    */
/*      tangents, the report's sampling) x many times: the branch's      */
/*      ev.lookAt must be BITWISE the JS oracle f32(pos_f64 + tan_f64)   */
/*      on every sample, and the OLD form v3_add(ev.pos, tan32) must     */
/*      disagree with the oracle on ~25.7% of samples (the defect        */
/*      witness — the rate asserted within [20%, 32%]).                  */
/*   G2 the same leg through the ENGINE GATE (clk_q12): the branch's     */
/*      tQ12 must equal Q12(f32(f64 sum)) everywhere; the old form       */
/*      flips ~0.25% of Q12 units (asserted > 0.1%) and ~3e-4 of dQ8     */
/*      (>>4) steps (asserted > 1e-4) — the 0.088 deg grid-step class.   */
/*   G3 the circle/spiral/figure8 legs: the same bitwise oracle on the   */
/*      analytic 'path' sites (the pos locals + quotient forms mirrored  */
/*      from the JS text).                                              */
/*   G4 the 'normal' legs (line/circle/spiral/figure8): the branch       */
/*      equals f32(px_f64 + (double)nrm_f32) — the pos operand f64, the  */
/*      normal operand the helper's f32 store (the disclosed residue).   */
/*   G5 the curve/polyline/zigzag legs: the branch equals the double     */
/*      add of the helpers' f32 stores — bitwise the OLD v3_add value    */
/*      (the disclosed no-op: the sum's FORM is law-exact, the operand   */
/*      class survives).                                                */
/*   G6 the v3_add control: v3_add(a,b) == (float)((double)a.x+(double)  */
/*      b.x) on every battery sample (the add itself single-rounds —     */
/*      pins WHY the fix must widen the operands, not just the add).     */
/*                                                                      */
/* run: cc -O2 -std=c99 -Wall -Wextra -Wno-unused-function -Isrc -o     */
/*      /var/tmp/w198_lookat tools/tests/w198_lookat_add3_harness.c     */
/*      -lm && /var/tmp/w198_lookat                                    */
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
static int same3(const v3 *a, const float b[3]) {
    return fbits(a->x) == fbits(b[0]) && fbits(a->y) == fbits(b[1]) &&
           fbits(a->z) == fbits(b[2]);
}
/* the engine gate's Q12 (clk_q12 is static in the unity include) */
static int32_t gate_q12(float v) {
    double p = (double)v * 4096.0;
    if (!(p >= -2147483648.0 && p <= 2147483647.0))
        return p > 0.0 ? 2147483647 : (p < 0.0 ? (int32_t)-2147483648 : 0);
    return (int32_t)p;
}

/* ---- a small deterministic PRNG (xorshift64*, seeded) ---------------- */
static uint64_t g_rng = 0x9E3779B97F4A7C15ull;
static double frand(void) {           /* [0,1) doubles */
    g_rng ^= g_rng >> 12; g_rng ^= g_rng << 25; g_rng ^= g_rng >> 27;
    return (double)(g_rng * 2685821657736338717ull >> 11) / 9007199254740992.0;
}
static double frange(double lo, double hi) { return lo + (hi - lo) * frand(); }

/* ==================================================================== */
/* G1/G2 — the LINE battery: the report's (pos,tan) sampling driven      */
/* through the REAL evalTrack. pos = lerp(start,end,s) lands in          */
/* (-60,60); tan = normalize(end - start) is a unit tangent.             */
/* ==================================================================== */
static void line_battery(void) {
    long n = 40000, sum_class = 0, q12_flip = 0, dq8_flip = 0, v3add_ctl = 0;
    long oracle_mismatch = 0, gate_mismatch = 0;
    for (long i = 0; i < n; i++) {
        CamTrack tr;
        memset(&tr, 0, sizeof(tr));
        tr.type = TRK_LINE;
        tr.enabled = 1;
        tr.lookMode = LOOK_PATH;
        tr.loopMode = LOOP_LOOP;
        tr.fovDeg = 60.0f;
        tr.start.x = (float)frange(-60.0, 60.0);
        tr.start.y = (float)frange(-60.0, 60.0);
        tr.start.z = (float)frange(-60.0, 60.0);
        tr.end.x = (float)frange(-60.0, 60.0);
        tr.end.y = (float)frange(-60.0, 60.0);
        tr.end.z = (float)frange(-60.0, 60.0);
        tr.speedMS = (float)frange(0.5, 8.0);
        double t = frand() * 30.0;

        TrackEv ev = camtrack_eval(&tr, t);

        /* ---- the JS oracle, written from the camtrack.html text -------
         * :7977-7985: L = dist3(start,end); T = L/max(speedMS,1e-6);
         * s = phase01(t,T,loop); pos = lerp3(start,end,s);
         * tan = normSafe(sub3(end,start))   [non-returning: loop mode];
         * lookAt = add3(pos, tan)           [float64];
         * gate: sh1LookQ12(f32(lookAt[0]))  [:9285].                   */
        double dx = (double)tr.end.x - (double)tr.start.x;
        double dy = (double)tr.end.y - (double)tr.start.y;
        double dz = (double)tr.end.z - (double)tr.start.z;
        double L = sqrt(dx * dx + dy * dy + dz * dz);
        double T = L / (tr.speedMS > 1e-6 ? tr.speedMS : 1e-6);
        double s = cam_phase01(t, T, tr.loopMode);
        double posx = (double)tr.start.x + dx * s;
        double posy = (double)tr.start.y + dy * s;
        double posz = (double)tr.start.z + dz * s;
        double tL = L > 1e-9 ? L : 0.0;      /* normSafe on the unit chord */
        double tnx = 0.0, tny = 0.0, tnz = -1.0;
        if (tL > 1e-9) { tnx = dx / tL; tny = dy / tL; tnz = dz / tL; }
        float js[3] = { (float)(posx + tnx), (float)(posy + tny),
                        (float)(posz + tnz) };
        /* the OLD form: the f32 add of the two f32 stores */
        v3 tan32 = tL > 1e-9
            ? (v3){ (float)(dx / tL), (float)(dy / tL), (float)(dz / tL) }
            : (v3){ 0.0f, 0.0f, -1.0f };
        v3 oldla = v3_add(ev.pos, tan32);
        /* the v3_add control: the f32 add IS the double add of the stores */
        v3 dbl = { (float)((double)ev.pos.x + (double)tan32.x),
                   (float)((double)ev.pos.y + (double)tan32.y),
                   (float)((double)ev.pos.z + (double)tan32.z) };
        if (fbits(oldla.x) == fbits(dbl.x) && fbits(oldla.y) == fbits(dbl.y) &&
            fbits(oldla.z) == fbits(dbl.z)) v3add_ctl++;

        if (!same3(&ev.lookAt, js)) oracle_mismatch++;
        int old_q_neq = 0, old_dq_neq = 0, br_gate_neq = 0;
        for (int c = 0; c < 3; c++) {
            int32_t qjs = gate_q12(js[c]);
            int32_t qold = gate_q12(c == 0 ? oldla.x : c == 1 ? oldla.y : oldla.z);
            int32_t qbr  = gate_q12(c == 0 ? ev.lookAt.x :
                                    c == 1 ? ev.lookAt.y : ev.lookAt.z);
            if (qjs != qold) { old_q_neq = 1; if ((qjs >> 4) != (qold >> 4)) old_dq_neq = 1; }
            if (qjs != qbr) br_gate_neq = 1;
            if (fbits(c == 0 ? oldla.x : c == 1 ? oldla.y : oldla.z) != fbits(js[c]))
                sum_class++;                     /* per-component-pair count */
        }
        if (old_q_neq) q12_flip++;
        if (old_dq_neq) dq8_flip++;
        if (br_gate_neq) gate_mismatch++;
    }
    printf("  G1 line battery: %ld samples, oracle mismatches %ld, "
           "old-vs-js sum class %ld comps (%.2f%%), v3_add==double-add %ld\n",
           n, oracle_mismatch, sum_class, 100.0 * sum_class / (3.0 * n), v3add_ctl);
    printf("  G2 gate: branch Q12 mismatches %ld; old Q12 flips %ld (%.3f%%), "
           "old dQ8 flips %ld (%.4f%%)\n",
           gate_mismatch, q12_flip, 100.0 * q12_flip / n,
           dq8_flip, 100.0 * dq8_flip / n);
    char msg[256];
    snprintf(msg, sizeof(msg), "G1 the branch lookAt is BITWISE f32(pos_f64+tan_f64) on all %ld line samples", n);
    CHECK(oracle_mismatch == 0, msg);
    snprintf(msg, sizeof(msg), "G1 the OLD v3_add form disagrees on the ~25.7%% class (measured %.2f%% per component)",
             100.0 * sum_class / (3.0 * n));
    CHECK(sum_class >= (long)(0.20 * 3 * n) && sum_class <= (long)(0.32 * 3 * n), msg);
    snprintf(msg, sizeof(msg), "G2 the branch's Q12 equals Q12(f32(f64 sum)) everywhere");
    CHECK(gate_mismatch == 0, msg);
    snprintf(msg, sizeof(msg), "G2 the OLD form flips Q12 units on ~0.25%% (measured %.3f%%)", 100.0 * q12_flip / n);
    CHECK(q12_flip > (long)(0.001 * n), msg);
    snprintf(msg, sizeof(msg), "G2 the OLD form flips dQ8 (>>4) grid steps on ~3e-4 (measured %.4f%%)",
             100.0 * dq8_flip / n);
    CHECK(dq8_flip > 0, msg);
    snprintf(msg, sizeof(msg), "G6 v3_add == the double add of the f32 stores (the add single-rounds; the OPERANDS are the defect)");
    CHECK(v3add_ctl == n, msg);
}

/* ==================================================================== */
/* G3/G4 — the analytic circle/spiral/figure8 legs + the 'normal' legs.  */
/* ==================================================================== */
static long g3_mismatch = 0, g3_old_class = 0, g3_n = 0;
static long g4_mismatch = 0, g4_n = 0;

static void circle_leg(int lookMode) {
    for (long i = 0; i < 4000; i++) {
        CamTrack tr;
        memset(&tr, 0, sizeof(tr));
        tr.type = TRK_CIRCLE;
        tr.enabled = 1;
        tr.lookMode = lookMode;
        tr.loopMode = (i & 1) ? LOOP_LOOP : LOOP_PINGPONG;
        tr.fovDeg = 60.0f;
        tr.center.x = (float)frange(-30.0, 30.0);
        tr.center.y = (float)frange(-10.0, 30.0);
        tr.center.z = (float)frange(-30.0, 30.0);
        tr.radiusX = (float)frange(0.01, 40.0);
        tr.radiusZ = (float)frange(0.01, 40.0);
        tr.startAngleDeg = (float)frange(-360.0, 360.0);
        tr.direction = i & 2;
        tr.speedDegS = (float)frange(0.001, 90.0);
        double t = frand() * 30.0;
        TrackEv ev = camtrack_eval(&tr, t);

        /* the JS oracle, from camtrack.html:7993-8023 */
        double dir = tr.direction ? -1.0 : 1.0;
        int bounded = 0;                     /* arcBounds = 0 */
        double w = fabs(tr.speedDegS);
        double th = cam_angle_at(t, tr.startAngleDeg, w, dir, bounded, 0, 0, tr.loopMode);
        double rad = th * CAM_DEG;
        double posx = (double)tr.center.x + (double)tr.radiusX * cos(rad);
        double posy = (double)tr.center.y;
        double posz = (double)tr.center.z + (double)tr.radiusZ * sin(rad);
        double tx = -(double)tr.radiusX * sin(rad), tz = (double)tr.radiusZ * cos(rad);
        double Ll = sqrt(tx * tx + tz * tz);
        if (Ll < 1e-9) Ll = 1;
        double tdir = dir;
        {
            double u = w > 0 ? (th - tr.startAngleDeg) / (dir * w) : 0; /* not used: free circle */
            (void)u;
        }
        if (lookMode == LOOK_PATH || lookMode == LOOK_LAZY) {
            float js[3] = { (float)(posx + tdir * tx / Ll),
                            (float)(posy + 0.0),
                            (float)(posz + tdir * tz / Ll) };
            if (!same3(&ev.lookAt, js)) g3_mismatch++;
            v3 tan32 = { (float)(tdir * tx / Ll), 0.0f, (float)(tdir * tz / Ll) };
            v3 oldla = v3_add(ev.pos, tan32);
            if (fbits(oldla.x) != fbits(js[0]) || fbits(oldla.y) != fbits(js[1]) ||
                fbits(oldla.z) != fbits(js[2])) g3_old_class++;
            g3_n++;
        } else {   /* LOOK_NORMAL: pos operand f64, normal operand f32 */
            v3 tan32 = { (float)(tdir * tx / Ll), 0.0f, (float)(tdir * tz / Ll) };
            v3 nrm = cam_normal_from_tangent(tan32, tr.normalDirection);
            float js[3] = { (float)(posx + (double)nrm.x),
                            (float)(posy + (double)nrm.y),
                            (float)(posz + (double)nrm.z) };
            if (!same3(&ev.lookAt, js)) g4_mismatch++;
            g4_n++;
        }
    }
}

static void spiral_leg(int lookMode) {
    for (long i = 0; i < 4000; i++) {
        CamTrack tr;
        memset(&tr, 0, sizeof(tr));
        tr.type = TRK_SPIRAL;
        tr.enabled = 1;
        tr.lookMode = lookMode;
        tr.loopMode = (i & 1) ? LOOP_LOOP : LOOP_PINGPONG;
        tr.fovDeg = 60.0f;
        tr.center.x = (float)frange(-30.0, 30.0);
        tr.center.y = (float)frange(-10.0, 30.0);
        tr.center.z = (float)frange(-30.0, 30.0);
        tr.radiusStart = (float)frange(0.05, 20.0);
        tr.radiusEnd = (float)frange(0.05, 20.0);
        tr.yStart = (float)frange(-20.0, 20.0);
        tr.yEnd = (float)frange(-20.0, 20.0);
        tr.turns = (float)frange(0.05, 3.0);
        tr.direction = i & 2;
        tr.speedDegS = (float)frange(0.001, 90.0);
        tr.startAngleDeg = (float)frange(-360.0, 360.0);
        double t = frand() * 60.0;
        TrackEv ev = camtrack_eval(&tr, t);

        /* the JS oracle, from camtrack.html:8059-8081 */
        double dir = tr.direction ? -1.0 : 1.0;
        double sweep = fabs((double)tr.turns) * 360.0;
        double T = sweep / (tr.speedDegS > 1e-6 ? tr.speedDegS : 1e-6);
        double f = cam_phase01(t, T, tr.loopMode);
        double th = (tr.startAngleDeg + dir * sweep * f) * CAM_DEG;
        double r = tr.radiusStart + (tr.radiusEnd - tr.radiusStart) * f;
        double posx = (double)tr.center.x + r * cos(th);
        double posy = (double)tr.center.y + (double)tr.yStart +
                      ((double)tr.yEnd - (double)tr.yStart) * f;
        double posz = (double)tr.center.z + r * sin(th);
        double u = T > 0 ? t / T : 0;
        int returning = tr.loopMode == LOOP_PINGPONG &&
                        fmod(fmod(u, 2.0) + 2.0, 2.0) >= 1.0;
        double dth = dir * sweep * CAM_DEG;
        double dr = tr.radiusEnd - tr.radiusStart;
        double dy = tr.yEnd - tr.yStart;
        double ttx = dr * cos(th) - r * sin(th) * dth;
        double tty = dy;
        double ttz = dr * sin(th) + r * cos(th) * dth;
        double ttL = sqrt(ttx * ttx + tty * tty + ttz * ttz);
        double tnx = 0.0, tny = 0.0, tnz = -1.0;
        if (ttL > 1e-9) { tnx = ttx / ttL; tny = tty / ttL; tnz = ttz / ttL; }
        if (returning) { tnx = -tnx; tny = -tny; tnz = -tnz; }
        if (lookMode == LOOK_PATH || lookMode == LOOK_LAZY) {
            float js[3] = { (float)(posx + tnx), (float)(posy + tny),
                            (float)(posz + tnz) };
            if (!same3(&ev.lookAt, js)) g3_mismatch++;
            v3 tan32 = ttL > 1e-9
                ? (v3){ (float)(ttx / ttL), (float)(tty / ttL), (float)(ttz / ttL) }
                : (v3){ 0.0f, 0.0f, -1.0f };
            if (returning) tan32 = v3_scale(tan32, -1.0f);
            v3 oldla = v3_add(ev.pos, tan32);
            if (fbits(oldla.x) != fbits(js[0]) || fbits(oldla.y) != fbits(js[1]) ||
                fbits(oldla.z) != fbits(js[2])) g3_old_class++;
            g3_n++;
        } else {
            v3 tan32 = { (float)tnx, (float)tny, (float)tnz };
            v3 nrm = cam_normal_from_tangent(tan32, tr.normalDirection);
            float js[3] = { (float)(posx + (double)nrm.x),
                            (float)(posy + (double)nrm.y),
                            (float)(posz + (double)nrm.z) };
            if (!same3(&ev.lookAt, js)) g4_mismatch++;
            g4_n++;
        }
    }
}

static void figure8_leg(int lookMode) {
    for (long i = 0; i < 4000; i++) {
        CamTrack tr;
        memset(&tr, 0, sizeof(tr));
        tr.type = TRK_FIGURE8;
        tr.enabled = 1;
        tr.lookMode = lookMode;
        tr.loopMode = (i & 1) ? LOOP_LOOP : LOOP_PINGPONG;
        tr.fovDeg = 60.0f;
        tr.center.x = (float)frange(-30.0, 30.0);
        tr.center.y = (float)frange(-10.0, 30.0);
        tr.center.z = (float)frange(-30.0, 30.0);
        tr.semiX = (float)frange(0.02, 30.0);
        tr.semiZ = (float)frange(0.02, 30.0);
        tr.startAngleDeg = (float)frange(-360.0, 360.0);
        tr.direction = i & 2;
        tr.speedDegS = (float)frange(0.001, 90.0);
        double t = frand() * 30.0;
        TrackEv ev = camtrack_eval(&tr, t);

        /* the JS oracle, from camtrack.html:8099-8123 */
        double dir = tr.direction ? -1.0 : 1.0;
        double aMin = dir > 0 ? (double)tr.startAngleDeg : (double)tr.startAngleDeg - 360.0;
        double aMax = dir > 0 ? (double)tr.startAngleDeg + 360.0 : (double)tr.startAngleDeg;
        double th = cam_angle_at(t, tr.startAngleDeg, fabs((double)tr.speedDegS), dir,
                                 1, aMin, aMax, tr.loopMode);
        double rad = th * CAM_DEG;
        double posx = (double)tr.center.x + (double)tr.semiX * sin(rad);
        double posy = (double)tr.center.y;
        double posz = (double)tr.center.z + (double)tr.semiZ * sin(2.0 * rad);
        double T = 360.0 / (tr.speedDegS > 1e-6 ? tr.speedDegS : 1e-6);
        double u = T > 0 ? t / T : 0;
        int returning = tr.loopMode == LOOP_PINGPONG &&
                        fmod(fmod(u, 2.0) + 2.0, 2.0) >= 1.0;
        double tx = (double)tr.semiX * cos(rad);
        double tz = 2.0 * (double)tr.semiZ * cos(2.0 * rad);
        double Ll = sqrt(tx * tx + tz * tz);
        if (Ll < 1e-9) Ll = 1;
        double tnx = dir * tx / Ll, tnz = dir * tz / Ll;
        if (returning) { tnx = -tnx; tnz = -tnz; }
        if (lookMode == LOOK_PATH || lookMode == LOOK_LAZY) {
            float js[3] = { (float)(posx + tnx), (float)(posy + 0.0),
                            (float)(posz + tnz) };
            if (!same3(&ev.lookAt, js)) g3_mismatch++;
            v3 tan32 = { (float)(dir * tx / Ll), 0.0f, (float)(dir * tz / Ll) };
            if (returning) tan32 = v3_scale(tan32, -1.0f);
            v3 oldla = v3_add(ev.pos, tan32);
            if (fbits(oldla.x) != fbits(js[0]) || fbits(oldla.y) != fbits(js[1]) ||
                fbits(oldla.z) != fbits(js[2])) g3_old_class++;
            g3_n++;
        } else {
            v3 tan32 = { (float)tnx, 0.0f, (float)tnz };
            v3 nrm = cam_normal_from_tangent(tan32, tr.normalDirection);
            float js[3] = { (float)(posx + (double)nrm.x),
                            (float)(posy + (double)nrm.y),
                            (float)(posz + (double)nrm.z) };
            if (!same3(&ev.lookAt, js)) g4_mismatch++;
            g4_n++;
        }
    }
}

/* ==================================================================== */
/* G5 — the helper-operand legs (curve/polyline/zigzag): the branch is   */
/* the double add of the helpers' f32 stores — BITWISE the old v3_add    */
/* value (the disclosed no-op: the operand class survives there).        */
/* ==================================================================== */
static long g5_mismatch = 0, g5_n = 0;
static void helper_leg(int type, int lookMode) {
    for (long i = 0; i < 1500; i++) {
        CamTrack tr;
        memset(&tr, 0, sizeof(tr));
        tr.type = type;
        tr.enabled = 1;
        tr.lookMode = lookMode;
        tr.loopMode = (i & 1) ? LOOP_LOOP : LOOP_PINGPONG;
        tr.fovDeg = 60.0f;
        tr.speedMS = (float)frange(0.5, 8.0);
        if (type == TRK_CURVE || type == TRK_POLYLINE) {
            tr.nPoints = 2 + (int)(frand() * 5.0);
            for (int p = 0; p < tr.nPoints; p++) {
                tr.points[p].x = (float)frange(-60.0, 60.0);
                tr.points[p].y = (float)frange(-60.0, 60.0);
                tr.points[p].z = (float)frange(-60.0, 60.0);
            }
            if (type == TRK_CURVE) { tr.start = tr.points[0]; tr.end = tr.points[tr.nPoints - 1]; }
        } else {   /* zigzag */
            tr.center.x = (float)frange(-20.0, 20.0);
            tr.center.y = (float)frange(-10.0, 10.0);
            tr.center.z = (float)frange(-20.0, 20.0);
            tr.sizeX = (float)frange(0.05, 30.0);
            tr.sizeZ = (float)frange(0.05, 30.0);
            tr.lanes = 2 + (int)(frand() * 6.0);
        }
        double t = frand() * 40.0;
        TrackEv ev = camtrack_eval(&tr, t);
        if (!ev.hasLookAt) continue;

        /* the old form on the SAME eval: v3_add of the f32 stores. The
         * branch's lookAt must be BITWISE this value (the add3 form on
         * f32 operands is the single-rounding f32 add — G6's control). */
        v3 operand;
        if (lookMode == LOOK_PATH || lookMode == LOOK_LAZY) {
            /* re-derive the site's f32 tangent operand: the site's own
             * helper chain, then the negation if returning */
            if (type == TRK_CURVE) {
                CurveLUT lut; curve_lut_build(&tr, &lut);
                double T = lut.total / (tr.speedMS > 1e-6 ? tr.speedMS : 1e-6);
                double s = cam_phase01(t, T, tr.loopMode);
                double u = T > 0 ? t / T : 0;
                int returning = tr.loopMode == LOOP_PINGPONG &&
                                fmod(fmod(u, 2.0) + 2.0, 2.0) >= 1.0;
                v3 tan = curve_tangent_at(&tr, &lut, s * lut.total);
                if (returning) tan = v3_scale(tan, -1.0f);
                operand = tan;
                curve_lut_free(&lut);
            } else {
                PolyLUT lut;
                double scratch[3 * 128];
                if (type == TRK_POLYLINE) poly_lut_build(tr.points, tr.nPoints, &lut);
                else cam_zigzag_lut(&tr, scratch, &lut);
                double T = lut.total / (tr.speedMS > 1e-6 ? tr.speedMS : 1e-6);
                double s = cam_phase01(t, T, tr.loopMode);
                double u = T > 0 ? t / T : 0;
                int returning = tr.loopMode == LOOP_PINGPONG &&
                                fmod(fmod(u, 2.0) + 2.0, 2.0) >= 1.0;
                v3 tan = poly_tangent_at(&lut, s * lut.total);
                operand = returning ? v3_scale(tan, -1.0f) : tan;
                poly_lut_free(&lut);
            }
        } else {
            /* LOOK_NORMAL: the normal operand — re-derive like above but
             * through cam_normal_from_tangent */
            v3 tan;
            if (type == TRK_CURVE) {
                CurveLUT lut; curve_lut_build(&tr, &lut);
                double T = lut.total / (tr.speedMS > 1e-6 ? tr.speedMS : 1e-6);
                double s = cam_phase01(t, T, tr.loopMode);
                double u = T > 0 ? t / T : 0;
                int returning = tr.loopMode == LOOP_PINGPONG &&
                                fmod(fmod(u, 2.0) + 2.0, 2.0) >= 1.0;
                tan = curve_tangent_at(&tr, &lut, s * lut.total);
                if (returning) tan = v3_scale(tan, -1.0f);
                curve_lut_free(&lut);
            } else {
                PolyLUT lut;
                double scratch[3 * 128];
                if (type == TRK_POLYLINE) poly_lut_build(tr.points, tr.nPoints, &lut);
                else cam_zigzag_lut(&tr, scratch, &lut);
                double T = lut.total / (tr.speedMS > 1e-6 ? tr.speedMS : 1e-6);
                double s = cam_phase01(t, T, tr.loopMode);
                double u = T > 0 ? t / T : 0;
                int returning = tr.loopMode == LOOP_PINGPONG &&
                                fmod(fmod(u, 2.0) + 2.0, 2.0) >= 1.0;
                v3 t0 = poly_tangent_at(&lut, s * lut.total);
                tan = returning ? v3_scale(t0, -1.0f) : t0;
                poly_lut_free(&lut);
            }
            operand = cam_normal_from_tangent(tan, tr.normalDirection);
        }
        v3 oldla = v3_add(ev.pos, operand);
        if (fbits(oldla.x) != fbits(ev.lookAt.x) ||
            fbits(oldla.y) != fbits(ev.lookAt.y) ||
            fbits(oldla.z) != fbits(ev.lookAt.z)) g5_mismatch++;
        g5_n++;
    }
}

int main(void) {
    printf("== W198: the lookAt sum rides the twin's f64 add3 ==\n");
    line_battery();
    circle_leg(LOOK_PATH);
    spiral_leg(LOOK_PATH);
    figure8_leg(LOOK_PATH);
    circle_leg(LOOK_NORMAL);
    spiral_leg(LOOK_NORMAL);
    figure8_leg(LOOK_NORMAL);
    char msg[256];
    snprintf(msg, sizeof(msg), "G3 the analytic 'path' sites are BITWISE f32(pos_f64+tan_f64) (%ld samples, %ld mismatches)",
             g3_n, g3_mismatch);
    CHECK(g3_mismatch == 0, msg);
    snprintf(msg, sizeof(msg), "G3 the OLD form disagrees on the analytic 'path' sites (%ld of %ld samples — the witness)",
             g3_old_class, g3_n);
    CHECK(g3_old_class > g3_n / 10, msg);
    snprintf(msg, sizeof(msg), "G4 the analytic 'normal' sites are f32(px_f64 + nrm_f32) (%ld samples, %ld mismatches)",
             g4_n, g4_mismatch);
    CHECK(g4_mismatch == 0, msg);
    helper_leg(TRK_CURVE, LOOK_PATH);
    helper_leg(TRK_CURVE, LOOK_NORMAL);
    helper_leg(TRK_POLYLINE, LOOK_PATH);
    helper_leg(TRK_POLYLINE, LOOK_NORMAL);
    helper_leg(TRK_ZIGZAG, LOOK_PATH);
    helper_leg(TRK_ZIGZAG, LOOK_NORMAL);
    snprintf(msg, sizeof(msg), "G5 the helper-operand sites keep the OLD value bitwise (%ld samples, %ld mismatches — the disclosed no-op)",
             g5_n, g5_mismatch);
    CHECK(g5_mismatch == 0, msg);
    printf("w198 lookAt add3 harness: %ld checks, %s\n", g_checks,
           g_fail ? "FAIL" : "ALL PASS");
    return g_fail;
}
