#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""math_quat_laws_test.py — W142: the quat dot/length float64 laws gate.

The W139 wave fixed the float32-vs-float64 class in sh1_camera.c (the JS
builds every table in float64 — fixed to the double pipeline, cast once at
each final store). W142's audit found the same class remaining in the
quaternion helpers of src/sh1_math.c, and this gate pins the fix:

  F1 (audit/w142-math-quat-float64): quat_dot accumulated in float32 and
     the float32-rounded value fed quat_angle_to's acos, quat_slerp's
     cosHalf, and quat_norm's sqrtf. The JS law computes the dot in
     float64 on every side:
       - three.js r170 Quaternion.js (the port target, camtrack.html:9039):
           dot( v ) {
               return this._x * v._x + this._y * v._y + this._z * v._z
                   + this._w * v._w;                       (float64)
           }
           angleTo( q ) {
               return 2 * Math.acos( Math.abs(
                   MathUtils.clamp( this.dot( q ), - 1, 1 ) ) );
           }
           slerp( qb, t ) {
               ...
               let cosHalfTheta = w * qb._w + x * qb._x + y * qb._y
                   + z * qb._z;                            (float64)
               if ( cosHalfTheta < 0 ) { ... cosHalfTheta = - cosHalfTheta; }
               if ( cosHalfTheta >= 1.0 ) { ... return this; }
               const sqrSinHalfTheta = 1.0 - cosHalfTheta * cosHalfTheta;
               if ( sqrSinHalfTheta <= Number.EPSILON ) { ... }
               ...
           }
       - camtrack.html's own quatNorm (engineLookAtQuat, :9423-9424):
           const l = Math.sqrt(q[0] * q[0] + q[1] * q[1]
                               + q[2] * q[2] + q[3] * q[3]);
           if (l > 1e-12) { q[0] /= l; q[1] /= l; q[2] /= l; q[3] /= l; }
     (JS numbers are float64: every dot/length on the JS side is a
     float64 accumulate.) Measured consequence of the float32 port: the
     dot rounds to exactly 1.0f for pairs closer than ~6.9e-4 rad
     (2*acos(1 - 2^-24), nextDown(1.0f)'s image; accumulation noise
     extends it to ~8.4e-4), so quat_angle_to returned 0.0 and
     quat_slerp's `cosHalf >= 1.0` early-return fired (returned a, no
     interpolation) for pairs the JS interpolates. LATENT in the shipped
     consumer (turn_step_limited, sh1_camera.c:1227-1228, only fires
     slerp when ang > maxStep ~= 0.09 rad at 160 deg/s / 30 fps) — this
     gate FAILS on pristine main (72913af) and PASSES on the branch.

  F2 (audit/w142-math-cites, stacked): the stale-cite cluster re-pointed
     — quat_from_basis is sh1_math.c:167-199 (:162 is the fwd decl;
     re-anchored W215 after W191's +26-line shift), quat_norm is
     :79-96, the __attribute__((unused)) pattern
     is sh1_drool.c:664-665 (not :656), and quat_from_lookat was removed
     in V51 (the surviving Shepperd law is quat_from_basis).

Sections:
  JS-LAW      — live-parses tools/camtrack.html: the r170 pin, the
                turnStepLimited slerp/angleTo call sites, the quatNorm
                form, and the EMBEDDED three.js r170 module (decoded from
                the importmap data: URL) carrying the float64-dot laws.
  CITES       — the F2 re-points, verified against the actual file lines.
  PORT-SOURCE — src/sh1_math.c now feeds angle_to/slerp/norm from the
                double dot, with the branch structure UNCHANGED (the
                Number.EPSILON literal, the t<=0/t>=1 early returns, the
                sign flip, the cosHalf>=1.0 return, quat_mul).
  NUMERICAL   — a compiled harness (cc; includes the real src/sh1_math.c):
                (i)  the dead-zone battery — the old float32 law zeroes
                     the angle for near-identical pairs where the port
                     must match the JS law to <1e-12 and interpolate;
                (ii) dyadic/rotation batteries — port vs the float64 law;
                (iii) the behavior-inert proof on the shipped consumer
                     band (angle pairs > 0.09 rad): old-vs-new decisions
                     identical, angle/slerp within the float32 dot's own
                     rounding (measured <= 2.5e-6 rad / 1 float ULP).

Usage: python3 tools/tests/math_quat_laws_test.py   (needs cc)
Exit:  0 all PASS, 1 any FAIL
"""
import base64
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))

GATES = []


def gate(name, ok, detail=""):
    GATES.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" +
          (f" — {detail}" if detail else ""))
    return 0 if ok else 1


def text_of(path):
    return open(path, "r", encoding="utf-8", errors="replace").read()


# -----------------------------------------------------------------------
# the compiled harness: the REAL src/sh1_math.c + the two reference laws
# (the JS float64 law and the pre-W142 float32 law), one battery each
# -----------------------------------------------------------------------
HARNESS = r"""
/* math_quat_laws_harness.c — the W142 quat-law battery (compiled by
 * math_quat_laws_test.py; the mapmsg_walk_forms_test.py unity form).
 * Includes the REAL src/sh1_math.c, then checks its shipped quat laws
 * against the two hand-rolled references: ref_* = the JS law (three.js
 * r170 float64 dot; camtrack quatNorm), old_* = the pre-W142 float32
 * law (the float accumulate quat_dot). */
#define _GNU_SOURCE
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <stdint.h>
#include <math.h>

#include "sh1_math.c"      /* the unity form: the REAL shipped laws */

static int fails = 0;
#define CHECK(cond, name) do { \
    if (cond) printf("  PASS  %s\n", name); \
    else { printf("  FAIL  %s\n", name); fails++; } \
} while (0)

/* ---- the JS law (three.js r170, float64) ----------------------------- */
static double ref_dot64(Quat a, Quat b) {
    return (double)a.x * b.x + (double)a.y * b.y + (double)a.z * b.z + (double)a.w * b.w;
}
static double ref_clamp(double d) { return d > 1.0 ? 1.0 : (d < -1.0 ? -1.0 : d); }
static double ref_angle(Quat a, Quat b) {      /* three.js angleTo */
    return 2.0 * acos(fabs(ref_clamp(ref_dot64(a, b))));
}
static Quat ref_norm(Quat q) {                 /* camtrack quatNorm */
    double l = sqrt(ref_dot64(q, q));
    if (l > 1e-12) {
        q.x = (float)(q.x / l); q.y = (float)(q.y / l);
        q.z = (float)(q.z / l); q.w = (float)(q.w / l);
    }
    return q;
}
/* three.js r170 slerp in double, cast once at the final store (the
 * port's own store points) — the parity reference for the main path.
 * W215: cosHalf is the W-FIRST inlined accumulate (r170 slerp's own
 * law — the pre-W191 xyzw ref_dot64 order was not); the lerp tail is
 * r170's normalize() twin, same as the port. */
static Quat ref_slerp(Quat a, Quat b, float t) {
    if (t <= 0.0f) return a;
    if (t >= 1.0f) return b;
    double cosHalf = (double)a.w * b.w + (double)a.x * b.x
                   + (double)a.y * b.y + (double)a.z * b.z;
    Quat target = b;
    if (cosHalf < 0) { target = quat_neg(b); cosHalf = -cosHalf; }
    if (cosHalf >= 1.0) return a;
    double sqrSinHalf = 1.0 - cosHalf * cosHalf;
    if (sqrSinHalf <= 2.2204460492503131e-16) {
        float s = 1.0f - t;
        Quat r = { s * a.x + t * target.x, s * a.y + t * target.y,
                   s * a.z + t * target.z, s * a.w + t * target.w };
        double l = sqrt(ref_dot64(r, r));
        if (l == 0.0) { r.x = r.y = r.z = 0.0f; r.w = 1.0f; return r; }
        double inv = 1.0 / l;
        r.x = (float)(r.x * inv); r.y = (float)(r.y * inv);
        r.z = (float)(r.z * inv); r.w = (float)(r.w * inv);
        return r;
    }
    double sinHalf = sqrt(sqrSinHalf);
    double halfTheta = atan2(sinHalf, cosHalf);
    double ratioA = sin((1.0 - t) * halfTheta) / sinHalf;
    double ratioB = sin((double)t * halfTheta) / sinHalf;
    Quat r;
    r.x = (float)(a.x * ratioA + target.x * ratioB);
    r.y = (float)(a.y * ratioA + target.y * ratioB);
    r.z = (float)(a.z * ratioA + target.z * ratioB);
    r.w = (float)(a.w * ratioA + target.w * ratioB);
    return r;
}

/* ---- the pre-W142 port law (the float32 accumulate) ------------------ */
static float old_dot(Quat a, Quat b) {
    return a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w;
}
static double old_angle(Quat a, Quat b) {
    return 2.0 * acos(fabs(ref_clamp((double)old_dot(a, b))));
}
static Quat old_norm(Quat q) {
    float l = sqrtf(old_dot(q, q));
    if (l > 1e-12f) { q.x /= l; q.y /= l; q.z /= l; q.w /= l; }
    return q;
}
static Quat old_slerp(Quat a, Quat b, float t) {
    if (t <= 0.0f) return a;
    if (t >= 1.0f) return b;
    double cosHalf = (double)old_dot(a, b);
    Quat target = b;
    if (cosHalf < 0) { target = quat_neg(b); cosHalf = -cosHalf; }
    if (cosHalf >= 1.0) return a;
    double sqrSinHalf = 1.0 - cosHalf * cosHalf;
    if (sqrSinHalf <= 2.2204460492503131e-16) {
        float s = 1.0f - t;
        Quat r = { s * a.x + t * target.x, s * a.y + t * target.y,
                   s * a.z + t * target.z, s * a.w + t * target.w };
        return old_norm(r);
    }
    double sinHalf = sqrt(sqrSinHalf);
    double halfTheta = atan2(sinHalf, cosHalf);
    double ratioA = sin((1.0 - t) * halfTheta) / sinHalf;
    double ratioB = sin((double)t * halfTheta) / sinHalf;
    Quat r;
    r.x = (float)(a.x * ratioA + target.x * ratioB);
    r.y = (float)(a.y * ratioA + target.y * ratioB);
    r.z = (float)(a.z * ratioA + target.z * ratioB);
    r.w = (float)(a.w * ratioA + target.w * ratioB);
    return r;
}

/* ---- deterministic battery sources ----------------------------------- */
static uint32_t lcg = 12345;
static double rnd(void) { lcg = (uint32_t)(1103515245u * lcg + 12345u); return lcg / 2147483648.0; }
static Quat randquat(void) {  /* Q12-grid components, double-normalized */
    double v[4];
    for (int i = 0; i < 4; i++) v[i] = ((int)(rnd() * 8192) - 4096) / 4096.0;
    double n = sqrt(v[0]*v[0] + v[1]*v[1] + v[2]*v[2] + v[3]*v[3]);
    Quat q = { (float)(v[0]/n), (float)(v[1]/n), (float)(v[2]/n), (float)(v[3]/n) };
    return q;
}
static Quat rotq(Quat q, double ha, double ax, double ay, double az) {
    /* q * (axis*sin(ha), cos(ha)) — the Hamilton product, stored float */
    double s = sin(ha), c = cos(ha);
    double bx = ax*s, by = ay*s, bz = az*s;
    Quat r;
    r.x = (float)(q.w*bx + q.x*c + q.y*bz - q.z*by);
    r.y = (float)(q.w*by - q.x*bz + q.y*c + q.z*bx);
    r.z = (float)(q.w*bz + q.x*by - q.y*bx + q.z*c);
    r.w = (float)(q.w*c  - q.x*bx - q.y*by - q.z*bz);
    return r;
}
static double maxcomp(Quat a, Quat b) {
    double m = fabs((double)a.x - b.x);
    if (fabs((double)a.y - b.y) > m) m = fabs((double)a.y - b.y);
    if (fabs((double)a.z - b.z) > m) m = fabs((double)a.z - b.z);
    if (fabs((double)a.w - b.w) > m) m = fabs((double)a.w - b.w);
    return m;
}
static int quateq(Quat a, Quat b) {
    return a.x == b.x && a.y == b.y && a.z == b.z && a.w == b.w;
}

int main(void) {
    printf("[A] the dead-zone battery: 3000 tiny-rotation pairs (1e-5..1e-3 rad)\n");
    {
        int div = 0, negdiv = 0, portZero = 0, slerpStuck = 0;
        double maxPortErr = 0, deadMax = 0;
        for (int i = 0; i < 3000; i++) {
            Quat q = randquat();
            double ax = rnd()-0.5, ay = rnd()-0.5, az = rnd()-0.5;
            double n = sqrt(ax*ax + ay*ay + az*az);
            ax /= n; ay /= n; az /= n;
            double ha = pow(10.0, -5.0 + 2.0*rnd());
            Quat b = rotq(q, ha, ax, ay, az);
            Quat nb = quat_neg(b);      /* the sign-flip twin: dot -> -dot */
            /* the positive side: dot ~ +1 */
            float d32 = old_dot(q, b);
            double d64 = ref_dot64(q, b);
            double refa = ref_angle(q, b);
            double porta = quat_angle_to(q, b);
            if (fabs(porta - refa) > maxPortErr) maxPortErr = fabs(porta - refa);
            if (d32 == 1.0f && d64 < 1.0) {          /* the divergence class */
                div++;
                if (refa > deadMax) deadMax = refa;
                if (porta == 0.0) portZero++;
                Quat r = quat_slerp(q, b, 0.5f);
                if (quateq(r, q)) slerpStuck++;
            }
            /* the sign-flip side: dot ~ -1 (cosHalf < 0 -> the negation
             * path — the old law flips to exactly +1.0f just the same) */
            float nd32 = old_dot(q, nb);
            double nd64 = ref_dot64(q, nb);
            double nrefa = ref_angle(q, nb);
            double nporta = quat_angle_to(q, nb);
            if (fabs(nporta - nrefa) > maxPortErr) maxPortErr = fabs(nporta - nrefa);
            if (nd32 == -1.0f && nd64 > -1.0) {
                negdiv++;
                if (nporta == 0.0) portZero++;
                Quat r = quat_slerp(q, nb, 0.5f);
                if (quateq(r, q)) slerpStuck++;
            }
        }
        printf("    divergence pairs: %d pos + %d neg; old-law dead zone max true angle %.4e rad\n",
               div, negdiv, deadMax);
        CHECK(div >= 1 && negdiv >= 1,
              "A1 the old float32 law HAS the dead zone (dot rounds to +-1.0f)");
        CHECK(deadMax > 1e-4,
              "A2 the dead zone is the ~6.9e-4-rad class (measured max true angle > 1e-4)");
        CHECK(portZero == 0,
              "A3 the port angle is nonzero for every dead-zone pair (old: 0.0)");
        CHECK(maxPortErr <= 1e-12,
              "A4 port quat_angle_to == the JS law 2*acos(clamp(|dot64|)) to <1e-12");
        CHECK(slerpStuck == 0,
              "A5 port quat_slerp INTERPOLATES the dead-zone pairs (old: returned a)");
    }

    printf("[B] the parity battery: rotations (1e-3..pi-1e-3 half-angle) + dyadic Q12 grid\n");
    {
        double maxAngErr = 0, maxSlerpErr = 0;
        const float ts[3] = { 0.25f, 0.5f, 0.8125f };
        for (int i = 0; i < 2000; i++) {
            Quat q = randquat();
            double ax = rnd()-0.5, ay = rnd()-0.5, az = rnd()-0.5;
            double n = sqrt(ax*ax + ay*ay + az*az);
            ax /= n; ay /= n; az /= n;
            double ha = 1e-3 + (M_PI - 2e-3) * rnd();
            Quat b = rotq(q, ha, ax, ay, az);
            double e = fabs(quat_angle_to(q, b) - ref_angle(q, b));
            if (e > maxAngErr) maxAngErr = e;
            for (int k = 0; k < 3; k++) {
                Quat rp = quat_slerp(q, b, ts[k]);
                Quat rr = ref_slerp(q, b, ts[k]);
                double c = maxcomp(rp, rr);
                if (c > maxSlerpErr) maxSlerpErr = c;
            }
        }
        /* dyadic float32 components (the Q12/4096 grid — exact in float32,
         * exact dot in float64): the port angle must be the exact law */
        for (int i = 0; i < 512; i++) {
            Quat a, b;
            a.x = (float)(((int)(rnd()*8192) - 4096) / 4096.0);
            a.y = (float)(((int)(rnd()*8192) - 4096) / 4096.0);
            a.z = (float)(((int)(rnd()*8192) - 4096) / 4096.0);
            a.w = (float)(((int)(rnd()*8192) - 4096) / 4096.0);
            b.x = (float)(((int)(rnd()*8192) - 4096) / 4096.0);
            b.y = (float)(((int)(rnd()*8192) - 4096) / 4096.0);
            b.z = (float)(((int)(rnd()*8192) - 4096) / 4096.0);
            b.w = (float)(((int)(rnd()*8192) - 4096) / 4096.0);
            double e = fabs(quat_angle_to(a, b) - ref_angle(a, b));
            if (e > maxAngErr) maxAngErr = e;
        }
        printf("    max angle err %.3e, max slerp comp err %.3e\n", maxAngErr, maxSlerpErr);
        CHECK(maxAngErr <= 1e-12, "B1 port angle == the float64 law on every pair");
        CHECK(maxSlerpErr <= 1e-9,
              "B2 port slerp == the float64-law slerp (main path, both sign sides)");
        Quat q0 = randquat(), q1 = rotq(q0, 0.7, 0.3, 0.5, 0.8);
        CHECK(quateq(quat_slerp(q0, q1, 0.0f), q0) &&
              quateq(quat_slerp(q0, q1, 1.0f), q1),
              "B3 the t<=0 / t>=1 early returns still return a / b verbatim");
    }

    printf("[C] the behavior-inert proof: the shipped consumer band (> 0.09 rad)\n");
    {   /* turn_step_limited (sh1_camera.c:1224-1230) at 160 deg/s, 30 fps */
        double maxStep = 160.0 * (M_PI / 180.0) / 30.0;   /* ~= 0.0933 rad */
        double maxdAng = 0, maxdComp = 0, snapdAng = 0;
        int decisionDiff = 0, nSlerp = 0, nSnap = 0;
        for (int i = 0; i < 4500; i++) {
            Quat q = randquat();
            double ax = rnd()-0.5, ay = rnd()-0.5, az = rnd()-0.5;
            double n = sqrt(ax*ax + ay*ay + az*az);
            ax /= n; ay /= n; az /= n;
            /* two bands: clearly above maxStep (the slerp side — the band
             * the finding calls the shipped consumer band) and clearly
             * below (the snap side — both return target verbatim, so the
             * angle diff there is behavior-irrelevant; reported only) */
            double ha = (i < 4000)
                ? 0.055 + (M_PI/2 - 0.065) * rnd()      /* ang 0.11 .. pi-0.13 */
                : 0.020 + 0.021 * rnd();                /* ang 0.04 .. 0.082 */
            Quat b = rotq(q, ha, ax, ay, az);
            double aOld = old_angle(q, b), aNew = quat_angle_to(q, b);
            int dOld = (aOld > maxStep && aOld > 1e-7);
            int dNew = (aNew > maxStep && aNew > 1e-7);
            if (dOld != dNew) decisionDiff++;
            if (dOld && dNew) {
                nSlerp++;
                if (fabs(aNew - aOld) > maxdAng) maxdAng = fabs(aNew - aOld);
                float tOld = (float)(maxStep / aOld < 1.0 ? maxStep / aOld : 1.0);
                float tNew = (float)(maxStep / aNew < 1.0 ? maxStep / aNew : 1.0);
                double c = maxcomp(old_slerp(q, b, tOld), quat_slerp(q, b, tNew));
                if (c > maxdComp) maxdComp = c;
            } else {
                nSnap++;
                if (fabs(aNew - aOld) > snapdAng) snapdAng = fabs(aNew - aOld);
            }
        }
        printf("    %d slerp-side + %d snap-side pairs; slerp-side max |dang| %.3e rad,\n"
               "    max slerp comp diff %.3e (snap-side |dang| %.3e, inert: both return target)\n",
               nSlerp, nSnap, maxdAng, maxdComp, snapdAng);
        CHECK(decisionDiff == 0,
              "C1 the slerp-vs-snap DECISION is identical old-vs-new (the gate thresholds)");
        CHECK(maxdAng <= 1e-5,
              "C2 the slerp-side angle agrees within the float32 dot's own acos "
              "image (4.8e-6 measured; the 1e-4 dead-zone class never sees it)");
        CHECK(maxdComp <= 5e-6,
              "C3 the slerped quat agrees at the ~1e-6 level (1.8e-6 measured, the "
              "t=maxStep/ang feedback; the old code's dead zone was EXACTLY a)");
    }

    printf("[N] quat_norm: the camtrack quatNorm law (camtrack.html:9423-9424)\n");
    {
        int normDiff = 0;
        for (int i = 0; i < 256; i++) {
            Quat q = randquat();
            double sc[2] = { 0.7, 1.3 };
            double s = sc[i & 1];
            Quat u = { (float)(q.x*s), (float)(q.y*s), (float)(q.z*s), (float)(q.w*s) };
            if (!quateq(quat_norm(u), ref_norm(u))) normDiff++;
        }
        CHECK(normDiff == 0,
              "N1 port quat_norm == the float64 law (bitwise; the JS Math.sqrt accumulate)");
        Quat tiny = { 1e-20f, 0.0f, 0.0f, 0.0f };
        Quat tn = quat_norm(tiny);
        CHECK(tn.x == 1e-20f && tn.y == 0 && tn.z == 0 && tn.w == 0,
              "N2 the l > 1e-12 guard verbatim: l <= 1e-12 leaves q UNCHANGED");
        Quat small = { 3e-12f, 0.0f, 0.0f, 0.0f };
        Quat sn = quat_norm(small);
        CHECK(sn.x == 1.0f && sn.y == 0 && sn.z == 0 && sn.w == 0,
              "N3 l > 1e-12 normalizes (3e-12 -> {1,0,0,0})");
    }

    printf("[quat] %s (%d fails)\n", fails ? "FAIL" : "ALL PASS", fails);
    return fails ? 1 : 0;
}
"""


def build_harness():
    return HARNESS


def main():
    print("=" * 72)
    print("W142 MATH QUAT-LAWS TEST (dot/length float64 + the stale cites)")
    print("=" * 72)
    fails = 0
    math_src = text_of(os.path.join(REPO, "src", "sh1_math.c"))
    math_lines = math_src.splitlines()

    # ---- JS-LAW: the operative reference, live-parsed ------------------
    print("== JS-LAW: tools/camtrack.html (the operative reference) ==")
    html = text_of(os.path.join(REPO, "tools", "camtrack.html"))
    fails += gate("the r170 pin (camtrack.html:9039)",
                  "const THREE_CDN = 'https://cdn.jsdelivr.net/npm/three@0.170.0';" in html)
    fails += gate("turnStepLimited's angle law is three.js's own "
                  "q.angleTo (camtrack.html:9463)",
                  "const ang = q.angleTo(target);" in html)
    fails += gate("turnStepLimited's step law is three.js's own q.slerp "
                  "(camtrack.html:9465)",
                  "if (ang > maxStep && ang > 1e-7) q.slerp(target, "
                  "Math.min(maxStep / ang, 1));" in html)
    i = html.find("const l = Math.sqrt(q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]);")
    fails += gate("the quatNorm length is the float64 Math.sqrt accumulate "
                  "(camtrack.html:9423)", i != -1,
                  f"found at line {html[:i].count(chr(10)) + 1}" if i != -1 else "")
    if i != -1:
        j = html.find("if (l > 1e-12) { q[0] /= l; q[1] /= l; q[2] /= l; q[3] /= l; }", i)
        fails += gate("the quatNorm guard is l > 1e-12 (camtrack.html:9424)",
                      j != -1 and j - i < 200)
    else:
        fails += gate("the quatNorm guard is l > 1e-12 (camtrack.html:9424)", False)

    # the SHIPPED camtrack.html embeds three.js r170 itself (importmap
    # data: URL) — decode it and pin the float64-dot laws inside it
    m = re.search(r'"three":\s*"data:text/javascript;base64,([A-Za-z0-9+/=]+)"', html)
    if m:
        three = base64.b64decode(m.group(1)).decode("utf-8", errors="replace")
        fails += gate("the embedded three.js module is r170 (const t=\"170\")",
                      'const t="170"' in three)
        fails += gate("embedded r170 Quaternion.dot is the float64 accumulate",
                      "dot(t){return this._x*t._x+this._y*t._y+this._z*t._z"
                      "+this._w*t._w}" in three)
        fails += gate("embedded r170 angleTo = 2*acos(|clamp(dot,-1,1)|)",
                      "2*Math.acos(Math.abs(Wn(this.dot(t),-1,1)))" in three)
        fails += gate("embedded r170 slerp's cosHalfTheta is the float64 dot",
                      "let a=s*t._w+n*t._x+i*t._y+r*t._z" in three)
        fails += gate("embedded r170 slerp's lerp branch fires at "
                      "Number.EPSILON",
                      "const o=1-a*a;if(o<=Number.EPSILON" in three)
    else:
        fails += gate("the importmap embeds the three.js module (data: URL)",
                      False)

    # ---- CITES: the F2 re-points, against the actual file lines --------
    print("== CITES: the F2 re-points (verified at the cited lines) ==")
    ok = (len(math_lines) >= 199 and
          math_lines[166].startswith("static Quat quat_from_basis(v3 x, v3 y, v3 z) {") and
          math_lines[198] == "}")
    fails += gate("sh1_math.c:167-199 IS quat_from_basis (:162 is the fwd decl)",
                  ok)
    ok = (len(math_lines) >= 96 and
          math_lines[78].startswith("static Quat quat_norm(Quat q) {") and
          math_lines[95] == "}")
    fails += gate("sh1_math.c:79-96 IS quat_norm", ok)
    drool = text_of(os.path.join(REPO, "src", "sh1_drool.c")).splitlines()
    ok = (len(drool) >= 665 and
          drool[663].strip() == "__attribute__((unused))" and
          drool[664].startswith("static void drool_init("))
    fails += gate("sh1_drool.c:664-665 IS the __attribute__((unused)) pattern "
                  "(:656 is the emitter origin)", ok)

    # the stale cite strings are gone from src/ + tools/ (WORKLOG is a
    # historical log — live code/docs only; this gate quotes the stale
    # strings itself and is excluded)
    stale = ["sh1_math.c:114-146", "sh1_math.c:51-55", "sh1_math.c:126-157",
             "sh1_math.c:116-133", "sh1_drool.c:656"]
    self_path = os.path.abspath(__file__)
    hits = []
    for root in ("src", "tools"):
        for dirpath, _dirs, files in os.walk(os.path.join(REPO, root)):
            for f in files:
                p = os.path.abspath(os.path.join(dirpath, f))
                if p == self_path:
                    continue
                if not f.endswith((".c", ".h", ".py", ".js", ".mjs", ".html",
                                   ".md", ".json", ".sh")):
                    continue
                t = text_of(p)
                for s in stale:
                    if s in t:
                        hits.append(f"{os.path.relpath(p, REPO)}: {s}")
    fails += gate("no stale sh1_math.c/sh1_drool.c cite remains in src/ + tools/",
                  not hits, "; ".join(hits[:4]))
    cam = text_of(os.path.join(REPO, "src", "sh1_camera.c"))
    ok = ("(quat_from_basis, sh1_math.c" in cam and
          "the anchor is the function" in cam)
    fails += gate("sh1_camera.c:1019-1021 cites quat_from_basis "
                  "position-independently (the anchor is the function)", ok)
    ok = ("quat_from_basis, sh1_math.c:167-199" in
          text_of(os.path.join(REPO, "src", "sh1_vcam.c")))
    fails += gate("sh1_vcam.c:2678 cites quat_from_basis :167-199 "
                  "(quat_from_lookat was removed in V51)", ok)
    fails += gate("camtrack.html:9401 cites quat_from_basis :167-199",
                  "quat_from_basis, sh1_math.c:167-199" in html)
    fails += gate("camtrack.html:9420 cites quat_norm :79-96",
                  "quat_norm (sh1_math.c:79-96)" in html)
    mjs = text_of(os.path.join(REPO, "tools", "tests",
                               "camtrack_quat_parity.mjs"))
    fails += gate("camtrack_quat_parity.mjs names the removed-in-V51 "
                  "quat_from_lookat + the surviving quat_from_basis :167-199",
                  "removed-in-V51" in mjs and
                  "quat_from_basis,\n * sh1_math.c:167-199" in mjs)

    # ---- PORT-SOURCE: the F1 structure ----------------------------------
    print("== PORT-SOURCE: src/sh1_math.c (the double dot; branches intact) ==")
    code = re.sub(r"/\*.*?\*/", "", math_src, flags=re.S)
    fails += gate("the double twin quat_dot64 exists with the (double) casts",
                  "static double quat_dot64(Quat a, Quat b)" in code and
                  "(double)a.x * b.x + (double)a.y * b.y + (double)a.z * b.z"
                  " + (double)a.w * b.w" in code)
    fails += gate("the float32 quat_dot is gone (no caller was left)",
                  "static float quat_dot(" not in code)
    fails += gate("quat_angle_to's clamp argument is the double dot",
                  "double d = quat_dot64(a, b);" in code)
    fails += gate("quat_slerp's cosHalf is the inlined W-FIRST dot "
                  "(W191 — r170's own slerp law)",
                  "double cosHalf = (double)a.w * b.w + (double)a.x * b.x\n"
                  "                   + (double)a.y * b.y + (double)a.z * b.z;" in code)
    fails += gate("quat_norm's length is sqrt of the double dot, guard "
                  "l > 1e-12 verbatim",
                  "double l = sqrt(quat_dot64(q, q));" in code and
                  "if (l > 1e-12)" in code and
                  "q.x = (float)(q.x / l);" in code)
    fails += gate("the slerp lerp-branch threshold is the Number.EPSILON "
                  "literal (V46 O1-a, unchanged)",
                  "2.2204460492503131e-16" in code)
    fails += gate("the slerp lerp-branch tail is r170's normalize() twin "
                  "(W215: the dot-order length, 0 === l -> {0,0,0,1}, the "
                  "reciprocal multiply — quat_norm is out of the branch)",
                  "double l = sqrt(quat_dot64(r, r));" in code and
                  "if (l == 0.0) { r.x = r.y = r.z = 0.0f; r.w = 1.0f; "
                  "return r; }" in code and
                  "double inv = 1.0 / l;" in code and
                  "(float)(r.x * inv)" in code and
                  "return quat_norm(r);" not in code)
    fails += gate("the t<=0 / t>=1 early returns are verbatim",
                  "if (t <= 0.0f) return a;" in code and
                  "if (t >= 1.0f) return b;" in code)
    fails += gate("the cosHalf<0 sign flip is verbatim",
                  "if (cosHalf < 0)" in code and
                  "target = quat_neg(b);" in code and
                  "cosHalf = -cosHalf;" in code)
    fails += gate("the cosHalf >= 1.0 return is verbatim",
                  "if (cosHalf >= 1.0) return a;" in code)
    fails += gate("quat_mul's Hamilton product is untouched",
                  "r.w = a.w * b.w - a.x * b.x - a.y * b.y - a.z * b.z;" in code)

    # ---- NUMERICAL: the compiled harness --------------------------------
    print("== NUMERICAL: the compiled harness (the real src/sh1_math.c) ==")
    cc = os.environ.get("CC", "cc")
    with tempfile.TemporaryDirectory(prefix="w142_quat_") as tmp:
        csrc = os.path.join(tmp, "harness.c")
        open(csrc, "w").write(build_harness())
        exe = os.path.join(tmp, "harness")
        comp = subprocess.run(
            [cc, "-O2", "-std=c99", "-Wall", "-Wextra", "-Wno-unused-parameter",
             "-Wno-unused-function", "-D_POSIX_C_SOURCE=200809L",
             "-I", os.path.join(REPO, "src"),
             csrc, "-lm", "-o", exe],
            capture_output=True, text=True)
        if comp.returncode != 0:
            fails += gate("the harness compiles from the real sources",
                          False, comp.stderr[-400:])
        else:
            if comp.stderr.strip():
                print("    (cc: %s)" % comp.stderr.strip()[-200:])
            fails += gate("the harness compiles from the real sources", True)
            run = subprocess.run([exe], capture_output=True, text=True,
                                 timeout=300)
            print("    " + run.stdout.replace("\n", "\n    ").rstrip())
            fails += gate("every quat law holds (harness exit 0)",
                          run.returncode == 0, f"rc={run.returncode}")

    print("=" * 72)
    n = len(GATES)
    bad = sum(1 for _, ok, _ in GATES if not ok)
    print(f"{'ALL PASS' if bad == 0 else f'{bad} FAIL'} — {n - bad}/{n} gates")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
