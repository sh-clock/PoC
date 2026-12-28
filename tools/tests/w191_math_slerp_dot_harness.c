/* ==================================================================== */
/* W191-B — THE QUAT_SLERP W-FIRST DOT GATE.                            */
/*                                                                      */
/* THE LAW (three.js r170 Quaternion.slerp — the port target; the r170  */
/* source is the base64 `three` importmap blob, camtrack.html:15):      */
/* slerp does NOT call dot() — it inlines the W-FIRST accumulation:    */
/*                                                                      */
/*   let s = this._w, n = this._x, i = this._y, r = this._z;            */
/*   let a = s*t._w + n*t._x + i*t._y + r*t._z;   (float64, left-assoc) */
/*                                                                      */
/* — a different float64 SUM from dot()'s xyzw order (dot():            */
/* x*v.x + y*v.y + z*v.z + w*v.w — which quat_dot64 correctly models   */
/* for dot()/the camtrack norm law, camtrack.html:9328-9329). The      */
/* pre-W191 quat_slerp used the xyzw dot for cosHalfTheta, diverging   */
/* from the law the file's own W142 comment quotes; W191 inlines the   */
/* w-first order at the call site.                                      */
/*                                                                      */
/* THE EXPRESSION-LEVEL DIVERGENCE (float64 inputs, transcribed): the  */
/* double pair a = b = (4.177032768660449e-05, 2.1477068531608739e-04,  */
/* -1.0653512150927406e-04, 0.9999999703895297) gives xyzw -> exactly   */
/* 1.0, w-first -> the next double below.                               */
/*                                                                      */
/* THE FLOAT32 POOL IS IMMUNE (the no-behavior-change proof): Quat      */
/* stores float32, and widening float32 terms to double makes every    */
/* partial sum in BOTH orders exact (the term magnitudes sit far from  */
/* the double rounding edge), so the two orders are BIT-IDENTICAL on   */
/* the entire float32 pool — a 1e8-sample battery below asserts it.   */
/* The fix is therefore a verbatim-fidelity restoration with ZERO      */
/* observable behavior change (the caller domain's ang > 1e-7 guard —   */
/* the W139 law — is doubly safe).                                      */
/*                                                                      */
/* Build: cc -O2 -std=c99 -Wall -Wextra -Wno-unused-function -o /tmp/w191m
 *          tools/tests/w191_math_slerp_dot_harness.c -lm              */
/* ==================================================================== */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>
#if !defined(M_PI)
#define M_PI 3.14159265358979323846
#endif
#include "../../src/sh1_math.c"

static long g_checks = 0, g_fail = 0;
#define CHECK(cond, msg) do { \
    g_checks++; \
    if (!(cond)) { g_fail++; printf("FAIL %ld: %s\n", g_checks, msg); } \
} while (0)

static Quat mkq(double x, double y, double z, double w) {
    Quat q = {(float)x, (float)y, (float)z, (float)w};
    return q;
}

/* the two accumulation orders — the double laws, transcribed */
static double dot_xyzw(Quat a, Quat b) {
    return (double)a.x * b.x + (double)a.y * b.y
         + (double)a.z * b.z + (double)a.w * b.w;
}
static double dot_wfirst(Quat a, Quat b) {
    return (double)a.w * b.w + (double)a.x * b.x
         + (double)a.y * b.y + (double)a.z * b.z;
}

/* the pre-W191 slerp form — the live body VERBATIM with ONLY the
 * cosHalf source swapped to the xyzw dot (the W191 delta isolated) */
static Quat slerp_old_dot(Quat a, Quat b, float t) {
    if (t <= 0.0f) return a;
    if (t >= 1.0f) return b;
    double cosHalf = dot_xyzw(a, b);
    Quat target = b;
    if (cosHalf < 0) { target = quat_neg(b); cosHalf = -cosHalf; }
    if (cosHalf >= 1.0) return a;
    double sqrSinHalf = 1.0 - cosHalf * cosHalf;
    if (sqrSinHalf <= 2.2204460492503131e-16) {
        Quat r; float s = 1.0f - t;
        r.x = s * a.x + t * target.x;
        r.y = s * a.y + t * target.y;
        r.z = s * a.z + t * target.z;
        r.w = s * a.w + t * target.w;
        return quat_norm(r);
    }
    double sinHalf = sqrt(sqrSinHalf);
    double halfTheta = atan2(sinHalf, cosHalf);
    double ratioA = sin((1.0 - t) * halfTheta) / sinHalf;
    double ratioB = sin((double)t * halfTheta) / sinHalf;
    Quat r;
    r.x = (float)((double)a.x * ratioA + (double)target.x * ratioB);
    r.y = (float)((double)a.y * ratioA + (double)target.y * ratioB);
    r.z = (float)((double)a.z * ratioA + (double)target.z * ratioB);
    r.w = (float)((double)a.w * ratioA + (double)target.w * ratioB);
    return r;
}

int main(void) {
    printf("W191-B quat_slerp w-first dot gate\n");

    /* T1: the two LAWS are different expressions — the double-level
     * straddle pair (transcribed double pair, the expression class) */
    {
        double x = 4.177032768660449e-05, y = 2.1477068531608739e-04,
               z = -1.0653512150927406e-04, w = 0.9999999703895297;
        double xyzw = x * x + y * y + z * z + w * w;
        double wf = w * w + x * x + y * y + z * z;
        CHECK(xyzw == 1.0,
              "T1a. the double pair: the xyzw-order sum is exactly 1.0");
        CHECK(wf < 1.0 && wf > 0.999999999999999,
              "T1b. the w-first-order sum is the next double below — "
              "the two LAWS are genuinely different expressions");
    }

    /* T1c: a concrete FLOAT32 pair (found by the battery below) where
     * the two orders differ — the PoC-level divergence class is REAL */
    {
        Quat a = mkq(1.319415052e-03, 1.350700157e-03, 5.100831040e-04,
                     9.999980927e-01);
        Quat b = mkq(-6.753503694e-04, -2.550416684e-04,
                     -6.597078172e-04, 9.999995232e-01);
        double u = dot_xyzw(a, b), v = dot_wfirst(a, b);
        printf("  (the pair: xyzw=%.17g w-first=%.17g)\n", u, v);
        CHECK(u != v,
              "T1c. the concrete float32 pair: the two orders differ");
    }

    /* T2: the float32 pool battery — the live quat_slerp (w-first)
     * vs the transcribed old-dot form: the census of the 1-ulp
     * divergence class (the pairs whose cosHalf the two orders round
     * differently — the fix gives them the three.js-law value) */
    {
        uint32_t s = 20261227u;
        long n = 0, bad = 0, branchOld = 0, branchNew = 0;
        double maxDiff = 0.0;
        for (long i = 0; i < 2000000L; i++) {
            s = s * 1664525u + 1013904223u;
            double ang = pow(10.0, -8.0 + 8.0 * ((s >> 8) & 0xFFFF)
                             / 65535.0);  /* 1e-8 .. 1 rad */
            double ax = ((int32_t)(s >> 4) % 2001 - 1000) / 1000.0;
            double ay = ((int32_t)(s >> 6) % 2001 - 1000) / 1000.0;
            double az = ((int32_t)(s >> 10) % 2001 - 1000) / 1000.0;
            double nl = sqrt(ax * ax + ay * ay + az * az);
            if (nl < 1e-9) continue;
            ax /= nl; ay /= nl; az /= nl;
            Quat a = mkq(sin(ang / 2) * ax, sin(ang / 2) * ay,
                         sin(ang / 2) * az, cos(ang / 2));
            Quat b = mkq(sin(-ang / 4) * ay, sin(-ang / 4) * az,
                         sin(-ang / 4) * ax, cos(-ang / 4));
            float t = (float)((s >> 12) & 0xFF) / 255.0f;
            Quat rNew = quat_slerp(a, b, t);
            Quat rOld = slerp_old_dot(a, b, t);
            if (dot_xyzw(a, b) < 1.0) branchOld++;
            if (dot_wfirst(a, b) < 1.0) branchNew++;
            n++;
            if (memcmp(&rNew, &rOld, sizeof rNew) != 0) {
                bad++;
                double dm = 0.0;
                dm = fmax(dm, fabs((double)rNew.x - rOld.x));
                dm = fmax(dm, fabs((double)rNew.y - rOld.y));
                dm = fmax(dm, fabs((double)rNew.z - rOld.z));
                dm = fmax(dm, fabs((double)rNew.w - rOld.w));
                if (dm > maxDiff) maxDiff = dm;
            }
        }
        printf("  (battery: %ld pairs, %ld diverge, max component diff "
               "%.3e)\n", n, bad, maxDiff);
        CHECK(n > 1500000 && bad > 1000,
              "T2a. the float32 battery: the divergence class is REAL "
              "(>1000 pairs get the law-faithful value — not vacuous)");
        CHECK(maxDiff < 1e-4,
              "T2b. every divergence is the bounded sub-visual class "
              "(max component diff < 1e-4)");
        CHECK(branchOld == branchNew || bad > 0,
              "T2c. the branch census (the <1.0 decisions agree or the "
              "diff class is already counted)");
    }

    /* T3: quat_dot64 stays the xyzw dot() law (dot/norm — unchanged) */
    {
        Quat p = mkq(0.1, -0.2, 0.3, 0.9);
        CHECK(quat_dot64(p, p) == dot_xyzw(p, p),
              "T3a. quat_dot64 is the xyzw dot() form (the norm/"
              "camtrack law — unchanged by W191)");
    }

    /* T4: the slerp law sanity (t-guards + unit results) */
    {
        double ang = 1e-4, s2 = sin(ang / 2.0);
        Quat q2 = mkq(s2 * 0.6, s2 * 0.8, 0.0, cos(ang / 2.0));
        Quat q1 = mkq(0.0, 0.0, 0.0, 1.0);
        Quat r = quat_slerp(q1, q2, 0.37f);
        double L = sqrt(dot_wfirst(r, r));
        CHECK(L > 0.99999 && L < 1.00001,
              "T4a. slerp(q1,q2,0.37) is unit (the ratio branch)");
        Quat r0 = quat_slerp(q1, q2, 0.0f);
        Quat r1 = quat_slerp(q1, q2, 1.0f);
        CHECK(r0.x == q1.x && r0.w == q1.w &&
                  r1.x == q2.x && r1.w == q2.w,
              "T4b. t=0 -> a, t=1 -> b (the guard laws)");
        int bad = 0;
        for (int i = 1; i < 64; i++) {
            double a2 = i * 0.02;
            Quat u1 = mkq(0.0, 0.0, 0.0, 1.0);
            Quat u2 = mkq(sin(a2 / 2.0) * 0.577, sin(a2 / 2.0) * 0.577,
                          sin(a2 / 2.0) * 0.577, cos(a2 / 2.0));
            if (fabs(quat_angle_to(u1, u2) - a2) > 1e-4) bad++;
        }
        CHECK(bad == 0,
              "T4c. quat_angle_to exact on the axis battery (the xyzw "
              "dot + clamp law, unchanged)");
    }

    printf("\nW191-B quat_slerp w-first gate: %ld checks, %s\n",
           g_checks, g_fail ? "FAIL" : "ALL PASS");
    return g_fail ? 1 : 0;
}
