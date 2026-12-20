/* ========================================================================== */
/* w130_gte_oracle.c — the W130 GTE fixed-point differential ORACLE           */
/*                                                                            */
/* THE LAW UNDER TEST: the JS twin's GTE fixed-point vertex transform (the    */
/* W130 block inside tools/camtrack.html — the marker-delimited script the    */
/* gate extracts and runs under node) against THIS reference, transcribed     */
/* VERBATIM from the emulator authority (swanstation src/core/gte.cpp +       */
/* gte_types.h + common/bitutils.h, GPL-3 — the same port source the C twin   */
/* src/sh1_gte.c cites). NOTHING here is invented math: every reference line  */
/* carries its swanstation file:line. The C twin TU (src/sh1_gte.c — already  */
/* proven bit-exact vs the same transcription family by the W112 gate,         */
/* tools/tests/gte_rtps_verbatim.py) is CROSS-RUN in this oracle too: the     */
/* gate therefore closes the triangle JS == oracle == TU == swanstation.      */
/*                                                                            */
/* Families (each printed as one line the node side re-computes + diffs):     */
/*  [U]  UNRDivide — the full 65536-entry rhs sweep x 8 representative lhs   */
/*       values (16/224 = the two H the world/light paths feed, 0/1/2, and     */
/*       0x7FFF/0x8000/0xFFFF) + the two documented quirk pairs              */
/*       (gte.cpp:457-458: FE3Fh/7F20h and F015h/780Bh produce 20000h and     */
/*       saturate to 1FFFFh WITHOUT the overflow FLAG) + UNRDivide(H, 0).    */
/*  [R]  RTPS — randomized register sets (RT s16 full range, TR s32 full     */
/*       range incl. the 44-bit MAC wrap corners, V s16 incl. negatives, H,   */
/*       OFX/OFY, both sf encodings, both lm encodings) + the targeted        */
/*       saturation-corner battery (TR at s32 extremes, V at s16 bounds,    */
/*       the PushSXY edges, sz3 = 0 / negative / > 0xFFFF).                   */
/*  [C]  the engine's own COMPOSE (Vw_MultiplyAndTransformMatrix, decomp      */
/*       vw_calc.c:264-280: gte_ldclmv/gte_rtir/gte_stclmv per column +       */
/*       gte_ldlvl/gte_rtirtr/gte_stlvnl) — as swanstation's MulMatVec       */
/*       (gte.cpp:462-490 + TruncateAndSetMACAndIR :129-142): the >>12 MAC    */
/*       s32 store + the clamp16 s16 IR window + the s32 translation store.   */
/*  [V]  the view-register construction (the C twin's gte_build_view,         */
/*       sh1_render.c:361-382 — the s16 Q12 rotation quantize + the          */
/*       Q12_TO_Q8 camera grid + the u16 H register clamp).                   */
/*  [L]  the llrint/sh_f2i_sat quantizers (the round-half-EVEN tie law + the  */
/*       saturated cvt.w.s).                                                  */
/*                                                                            */
/* The game's own encodings drive the defaults: gte_rtps = 0x4A180001 /        */
/* gte_rtpt = 0x4A280030 (decomp include/inline_no_dmpsx.h:8-18) — sf=1,      */
/* lm=0; the fuzz covers both bits of each to exercise the full law.          */
/*                                                                            */
/* Build:  gcc -O2 -I<repo>/src -o <bin> tools/tests/w130_gte_oracle.c         */
/*         (driver: tools/tests/w130_gte_gate.py)                             */
/* Output: one line per case:                                                 */
/*   U <lhs> <rhs> <ref>                                                       */
/*   R <vx> <vy> <vz> <rt0..rt8> <tr0> <tr1> <tr2> <h> <ofx> <ofy> <lm> <sf>  */
/*     <refSx2> <refSy2> <refSz3> <tuSx2> <tuSy2> <tuSz3>                     */
/*   C <rtV0..rtV8> <cam0> <cam1> <cam2> <rm0..rm8> <tm0> <tm1> <tm2>         */
/*     <outRt0..outRt8> <outTr0> <outTr1> <outTr2> <tuRt0..> <tuTr0..>        */
/*   V <viewE0..15> <camPos0..2> <geomH> <rt0..rt8> <camQ8_0..2> <h>          */
/*   L <which> <input-as-double> <expected>                                    */
/* Exit:  0 the vector stream was emitted (the DIFFERENTIAL verdict is the    */
/*        node side's; this side also self-checks TU==REF and exits 1 on any  */
/*        internal mismatch so a bad oracle can never pass silently).          */
/* ========================================================================== */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>

/* ---- the PoC C twin TU under cross-check (its statics become visible) ---- */
#include "sh1_gte.c"

/* ========================================================================== */
/* THE REFERENCE — transcribed from swanstation, verbatim structure           */
/* ========================================================================== */

/* CountLeadingZeros<uint16_t> — common/bitutils.h:11-28, the sub-32-bit     */
/* branch `__builtin_clz(uint32(value)) & (bits-1)' (gte.cpp:422's cast).    */
static unsigned ref_clz16(uint16_t v) {
    return (unsigned)__builtin_clz((uint32_t)v) & 15u;
}

/* the reference's OWN table transcription — swanstation gte.cpp:430-448     */
static const uint8_t ref_unr_table[257] = {
    0xFF, 0xFD, 0xFB, 0xF9, 0xF7, 0xF5, 0xF3, 0xF1, 0xEF, 0xEE, 0xEC, 0xEA, 0xE8, 0xE6, 0xE4, 0xE3,
    0xE1, 0xDF, 0xDD, 0xDC, 0xDA, 0xD8, 0xD6, 0xD5, 0xD3, 0xD1, 0xD0, 0xCE, 0xCD, 0xCB, 0xC9, 0xC8,
    0xC6, 0xC5, 0xC3, 0xC1, 0xC0, 0xBE, 0xBD, 0xBB, 0xBA, 0xB8, 0xB7, 0xB5, 0xB4, 0xB2, 0xB1, 0xB0,
    0xAE, 0xAD, 0xAB, 0xAA, 0xA9, 0xA7, 0xA6, 0xA4, 0xA3, 0xA2, 0xA0, 0x9F, 0x9E, 0x9C, 0x9B, 0x9A,
    0x99, 0x97, 0x96, 0x95, 0x94, 0x92, 0x91, 0x90, 0x8F, 0x8D, 0x8C, 0x8B, 0x8A, 0x89, 0x87, 0x86,
    0x85, 0x84, 0x83, 0x82, 0x81, 0x7F, 0x7E, 0x7D, 0x7C, 0x7B, 0x7A, 0x79, 0x78, 0x77, 0x75, 0x74,
    0x73, 0x72, 0x71, 0x70, 0x6F, 0x6E, 0x6D, 0x6C, 0x6B, 0x6A, 0x69, 0x68, 0x67, 0x66, 0x65, 0x64,
    0x63, 0x62, 0x61, 0x60, 0x5F, 0x5E, 0x5D, 0x5D, 0x5C, 0x5B, 0x5A, 0x59, 0x58, 0x57, 0x56, 0x55,
    0x54, 0x53, 0x53, 0x52, 0x51, 0x50, 0x4F, 0x4E, 0x4D, 0x4D, 0x4C, 0x4B, 0x4A, 0x49, 0x48, 0x48,
    0x47, 0x46, 0x45, 0x44, 0x43, 0x43, 0x42, 0x41, 0x40, 0x3F, 0x3F, 0x3E, 0x3D, 0x3C, 0x3C, 0x3B,
    0x3A, 0x39, 0x39, 0x38, 0x37, 0x36, 0x36, 0x35, 0x34, 0x33, 0x33, 0x32, 0x31, 0x31, 0x30, 0x2F,
    0x2E, 0x2E, 0x2D, 0x2C, 0x2C, 0x2B, 0x2A, 0x2A, 0x29, 0x28, 0x28, 0x27, 0x26, 0x26, 0x25, 0x24,
    0x24, 0x23, 0x22, 0x22, 0x21, 0x20, 0x20, 0x1F, 0x1E, 0x1E, 0x1D, 0x1D, 0x1C, 0x1B, 0x1B, 0x1A,
    0x19, 0x19, 0x18, 0x18, 0x17, 0x16, 0x16, 0x15, 0x15, 0x14, 0x14, 0x13, 0x12, 0x12, 0x11, 0x11,
    0x10, 0x0F, 0x0F, 0x0E, 0x0E, 0x0D, 0x0D, 0x0C, 0x0C, 0x0B, 0x0A, 0x0A, 0x09, 0x09, 0x08, 0x08,
    0x07, 0x07, 0x06, 0x06, 0x05, 0x05, 0x04, 0x04, 0x03, 0x03, 0x02, 0x02, 0x01, 0x01, 0x00, 0x00,
    0x00
};

/* UNRDivide(lhs, rhs) — swanstation gte.cpp:414-460 verbatim (FLAG-only     */
/* write :418 omitted).                                                       */
static uint32_t ref_unr_divide(uint32_t lhs, uint32_t rhs) {
    if (rhs * 2u <= lhs)                                  /* gte.cpp:416 */
        return 0x1FFFFu;                                   /* gte.cpp:419 */
    const uint32_t shift = (rhs == 0u) ? 16u : ref_clz16((uint16_t)rhs); /* :422 */
    lhs <<= shift;                                        /* :423 */
    rhs <<= shift;                                        /* :424 */
    const uint32_t divisor = rhs | 0x8000u;               /* :450 */
    const int32_t x = (int32_t)(0x101u + (uint32_t)ref_unr_table[((divisor & 0x7FFFu) + 0x40u) >> 7]); /* :451 */
    const int32_t d = ((int32_t)divisor * -x + 0x80) >> 8; /* :452 */
    const uint32_t recip = (uint32_t)(((int64_t)x * (0x20000 + d) + 0x80) >> 8); /* :453 */
    const uint32_t result = (uint32_t)(((uint64_t)lhs * (uint64_t)recip + 0x8000u) >> 16); /* :455 */
    return result < 0x1FFFFu ? result : 0x1FFFFu;         /* :459 */
}

/* SignExtendMACResult<1..3> — gte.cpp:71-80 (FLAG-only): the low 44 bits     */
/* sign-extended to int64.                                                    */
static int64_t ref_sext44(int64_t v) {
    return (int64_t)((uint64_t)v << 20) >> 20;            /* gte.cpp:79 */
}

/* TruncateAndSetMAC<1..3> — gte.cpp:83-91 (FLAG-only): MAC = (int32)(v>>s). */
static int32_t ref_mac(int64_t v, unsigned shift) {
    return (int32_t)(v >> shift);                          /* :88-90 */
}

/* TruncateAndSetIR<1..3> — gte.cpp:93-126 (FLAG-only): the IR window.       */
static int32_t ref_ir(int32_t value, int lm) {
    const int32_t lo = lm ? 0 : -(int32_t)(1 << 15);      /* :98 */
    const int32_t hi = (int32_t)((1 << 15) - 1);           /* :24 */
    if (value < lo) return lo;
    if (value > hi) return hi;
    return value;
}

/* clamp16 — the lm=0 IR window (the engine's gte_stclmv s16 store).         */
static int32_t ref_clamp16(int32_t v) {
    if (v < -0x8000) return -0x8000;
    if (v > 0x7FFF) return 0x7FFF;
    return v;
}

/* PushSZ — gte.cpp:382-399 (FLAG-only): the [0, 0xFFFF] clamp.              */
static uint32_t ref_push_sz(int32_t v) {
    if (v < 0) return 0;
    if (v > 0xFFFF) return 0xFFFF;
    return (uint32_t)v;
}

/* PushSXY, one component — gte.cpp:353-380 (FLAG-only).                     */
static int32_t ref_push_sxy(int32_t v) {
    if (v < -1024) return -1024;
    if (v > 1023) return 1023;
    return v;
}

/* RTPS — swanstation gte.cpp:632-698 verbatim, the 4:3 aspect default       */
/* (:687-692; the wide branches are host display features).                   */
static void ref_rtps(const int16_t V[3], const int16_t RT[3][3],
                     const int32_t TR[3], uint32_t H, int32_t OFX, int32_t OFY,
                     unsigned shift, int lm,
                     int32_t *sx2Out, int32_t *sy2Out, uint32_t *sz3Out) {
#define dot3(i) \
    ref_sext44(ref_sext44((int64_t)((int64_t)TR[i] * 4096) + \
                          (int64_t)RT[i][0] * (int64_t)V[0]) + \
               (int64_t)RT[i][1] * (int64_t)V[1]) + \
    (int64_t)RT[i][2] * (int64_t)V[2]                                      /* :634-637 */
    const int64_t x = dot3(0);
    const int64_t y = dot3(1);
    const int64_t z = dot3(2);
    const int32_t mac1 = ref_mac(x, shift);                /* :645 */
    const int32_t mac2 = ref_mac(y, shift);                /* :646 */
    const int32_t ir1 = ref_ir(mac1, lm);                  /* :648 */
    const int32_t ir2 = ref_ir(mac2, lm);                  /* :649 */
    /* IR3 (:654-655) feeds neither Sx/Sy nor SZ3 — cited, not computed.     */
    (void)ref_mac(z, shift);
    const uint32_t sz3 = ref_push_sz((int32_t)(z >> 12));  /* :658-659 */
    const int64_t result = (int64_t)ref_unr_divide(H, sz3); /* :663 */
    const int64_t Sx = result * (int64_t)ir1 + (int64_t)OFX; /* :691 */
    const int64_t Sy = result * (int64_t)ir2 + (int64_t)OFY; /* :695 */
    *sx2Out = ref_push_sxy((int32_t)(Sx >> 16));          /* :698 */
    *sy2Out = ref_push_sxy((int32_t)(Sy >> 16));          /* :698 */
    *sz3Out = sz3;
#undef dot3
}

/* the engine compose (decomp vw_calc.c:264-280 = the C twin's               */
/* gte_compose_view, sh1_render.c:274-302) — swanstation's MulMatVec rows    */
/* (gte.cpp:476-490 with the ZEROED T of vw_calc.c:291-293):                 */
/*   tin = s16keep(tmQ8 - camQ8)                                             */
/*   per column j: out.rt[i][j] = s16(clamp16(dot3(rtView[i], 0, Rm[.][j]) >> 12)) */
/*   out.tr[i]  = (int32)(dot3(rtView[i], 0, tin) >> 12)                     */
static void ref_compose_view(const int16_t rtView[3][3], const int camQ8[3],
                             const int16_t Rm[3][3], const int tmQ8[3],
                             int16_t outRt[3][3], int32_t outTr[3]) {
    int16_t tin[3];
    for (int i = 0; i < 3; i++)
        tin[i] = (int16_t)(int)((unsigned)tmQ8[i] - (unsigned)camQ8[i]);
    for (int j = 0; j < 3; j++)
        for (int i = 0; i < 3; i++) {
            int64_t mac = ref_sext44(ref_sext44((int64_t)rtView[i][0] * (int64_t)Rm[0][j]) +
                                     (int64_t)rtView[i][1] * (int64_t)Rm[1][j]) +
                          (int64_t)rtView[i][2] * (int64_t)Rm[2][j];
            outRt[i][j] = (int16_t)ref_clamp16(ref_mac(mac, 12));
        }
    for (int i = 0; i < 3; i++) {
        int64_t mac = ref_sext44(ref_sext44((int64_t)rtView[i][0] * (int64_t)tin[0]) +
                                 (int64_t)rtView[i][1] * (int64_t)tin[1]) +
                      (int64_t)rtView[i][2] * (int64_t)tin[2];
        outTr[i] = ref_mac(mac, 12);
    }
}

/* sh_f2i_sat — the C twin's saturated float->int (sh1_water.c:2154-2158,    */
/* the cvt.w.s MIPS semantics). llrint — the C twin's llrintf quantizer.      */
static int ref_f2i_sat(double v) {
    if (v != v) return INT32_MAX;
    if (v >= 2147483648.0) return INT32_MAX;
    if (v < -2147483648.0) return INT32_MIN;
    return (int)v;
}
static long long ref_llrint(double v) { return llrint(v); }

/* the view-register construction (the C twin's gte_build_view,              */
/* sh1_render.c:361-382, on DOUBLE inputs so the JS float64 feed matches).   */
static void ref_build_view(const double *viewE, const double *camPos,
                           double geomScreenH,
                           int16_t rt[3][3], int camQ8[3], int *hOut) {
    for (int i = 0; i < 3; i++)
        for (int j = 0; j < 3; j++) {
            double v = viewE[j * 4 + i];
            if ((i == 1 || i == 2) != (j == 1 || j == 2)) v = -v;
            rt[i][j] = (int16_t)llrint(v * 4096.0);
        }
    camQ8[0] = ref_f2i_sat(floor(camPos[0] * 4096.0)) >> 4;
    camQ8[1] = ref_f2i_sat(floor(-camPos[1] * 4096.0)) >> 4;
    camQ8[2] = ref_f2i_sat(floor(-camPos[2] * 4096.0)) >> 4;
    int h = (int)floor(geomScreenH + 0.5);
    if (h < 0) h = 0;
    if (h > 0xFFFF) h = 0xFFFF;
    *hOut = h;
}

/* ========================================================================== */
/* THE VECTOR STREAM + THE INTERNAL TU CROSS-CHECK                             */
/* ========================================================================== */

static uint64_t rng_state = 0x9E3779B97F4A7C15ull;
static uint64_t rng_next(void) {
    uint64_t x = rng_state;
    x ^= x >> 12; x ^= x << 25; x ^= x >> 27;
    rng_state = x;
    return x * 0x2545F4914F6CDD1Dull;
}
static uint32_t rng_below(uint32_t n) { return (uint32_t)(rng_next() % n); }

static int g_internalMismatch = 0;

int main(int argc, char **argv) {
    long rtpsN = (argc > 1) ? atol(argv[1]) : 300000;
    long composeN = (argc > 2) ? atol(argv[2]) : 60000;

    /* ---- [U] the UNR reciprocal sweep ---------------------------------- */
    {
        static const uint32_t lhs_grid[] = { 16, 224, 1, 2, 0, 0x7FFF, 0x8000, 0xFFFF };
        for (uint32_t rhs = 0; rhs <= 0xFFFF; rhs++)
            for (size_t g = 0; g < sizeof(lhs_grid) / sizeof(lhs_grid[0]); g++) {
                const uint32_t lhs = lhs_grid[g];
                uint32_t ref = ref_unr_divide(lhs, rhs);
                uint32_t tu = sh1_gte_unr_divide(lhs, rhs);
                if (ref != tu) g_internalMismatch++;
                printf("U %u %u %u\n", lhs, rhs, ref);
            }
        /* the documented quirk pairs + the behind-camera saturation */
        printf("U %u %u %u\n", 0xFE3Fu, 0x7F20u, ref_unr_divide(0xFE3Fu, 0x7F20u));
        printf("U %u %u %u\n", 0xF015u, 0x780Bu, ref_unr_divide(0xF015u, 0x780Bu));
        printf("U %u %u %u\n", 224u, 0u, ref_unr_divide(224u, 0u));
    }

    /* ---- [R] the RTPS differential -------------------------------------- */
    for (long it = 0; it < rtpsN; it++) {
        int16_t RT[3][3], V[3];
        int32_t TR[3];
        for (int i = 0; i < 3; i++) {
            for (int j = 0; j < 3; j++) RT[i][j] = (int16_t)rng_next();
            TR[i] = (int32_t)rng_next();
        }
        for (int i = 0; i < 3; i++) V[i] = (int16_t)rng_next();
        uint32_t H = (it % 4 == 0) ? rng_below(0x10000) : (it & 1 ? 224u : 16u);
        int32_t OFX = (int32_t)rng_next(), OFY = (int32_t)rng_next();
        unsigned shift = (it % 4 == 3) ? 0u : 12u;
        int lm = (int)(rng_next() & 1);

        int32_t rSx2, rSy2; uint32_t rSz3;
        ref_rtps(V, RT, TR, H, OFX, OFY, shift, lm, &rSx2, &rSy2, &rSz3);
        int16_t tOut[2]; uint16_t tSz;
        sh1_gte_rtps(V[0], V[1], V[2], RT, TR, (uint16_t)H, OFX, OFY,
                     lm, shift ? 1 : 0, tOut, &tSz);
        if ((int16_t)rSx2 != tOut[0] || (int16_t)rSy2 != tOut[1] ||
            rSz3 != tSz) g_internalMismatch++;

        printf("R %d %d %d", V[0], V[1], V[2]);
        for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++)
            printf(" %d", RT[i][j]);
        printf(" %d %d %d %u %d %d %d %u",
               TR[0], TR[1], TR[2], H, OFX, OFY, lm, shift);
        printf(" %d %d %u %d %d %u\n", rSx2, rSy2, rSz3,
               (int)tOut[0], (int)tOut[1], (unsigned)tSz);
    }
    /* the targeted saturation corners */
    {
        static const int32_t tr_corners[] = { 0, 1, -1, 0x7FFFFFFF,
                                              -(int32_t)0x7FFFFFFF - 1,
                                              0x100000, -0x100000, 4096, -4096,
                                              536870912, -536870912 };
        static const int16_t v_corners[] = { 0, 1, -1, 32767, -32768,
                                             4096, -4096, 256, -256, 2048 };
        static const uint32_t h_corners[] = { 224, 16, 0, 1, 0xFFFF, 0x8000 };
        static const int16_t rt_corners[] = { 0, 1, -1, 4096, -4096,
                                              32767, -32768, 2048 };
        for (size_t a = 0; a < sizeof(tr_corners) / sizeof(tr_corners[0]); a++)
        for (size_t vi = 0; vi < sizeof(v_corners) / sizeof(v_corners[0]); vi++)
        for (size_t h = 0; h < sizeof(h_corners) / sizeof(h_corners[0]); h++)
        for (int sf = 0; sf < 2; sf++)
        for (int lm = 0; lm < 2; lm++) {
            int16_t RT[3][3], V[3];
            int32_t TR[3];
            for (int i = 0; i < 3; i++) {
                TR[i] = tr_corners[(i + (int)a) % 11];
                V[i] = v_corners[(vi + i) % 10];
                for (int j = 0; j < 3; j++)
                    RT[i][j] = rt_corners[(i * 3 + j + (int)a) % 8];
            }
            uint32_t H = h_corners[h];
            int32_t OFX = (int32_t)(H << 8), OFY = -((int32_t)(H << 8));
            unsigned shift = sf ? 12u : 0u;
            int32_t rSx2, rSy2; uint32_t rSz3;
            ref_rtps(V, RT, TR, H, OFX, OFY, shift, lm, &rSx2, &rSy2, &rSz3);
            int16_t tOut[2]; uint16_t tSz;
            sh1_gte_rtps(V[0], V[1], V[2], RT, TR, (uint16_t)H, OFX, OFY,
                         lm, sf, tOut, &tSz);
            if ((int16_t)rSx2 != tOut[0] || (int16_t)rSy2 != tOut[1] ||
                rSz3 != tSz) g_internalMismatch++;
            printf("R %d %d %d", V[0], V[1], V[2]);
            for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++)
                printf(" %d", RT[i][j]);
            printf(" %d %d %d %u %d %d %d %u",
                   TR[0], TR[1], TR[2], H, OFX, OFY, lm, shift);
            printf(" %d %d %u %d %d %u\n", rSx2, rSy2, rSz3,
                   (int)tOut[0], (int)tOut[1], (unsigned)tSz);
        }
    }

    /* ---- [C] the engine compose differential ------------------------------ */
    for (long it = 0; it < composeN; it++) {
        int16_t rtView[3][3], Rm[3][3];
        int camQ8[3], tmQ8[3];
        for (int i = 0; i < 3; i++) {
            for (int j = 0; j < 3; j++) {
                rtView[i][j] = (int16_t)rng_next();
                Rm[i][j] = (int16_t)rng_next();
            }
            camQ8[i] = (int32_t)rng_next();
            tmQ8[i] = (int32_t)rng_next();
        }
        int16_t rRt[3][3]; int32_t rTr[3];
        ref_compose_view(rtView, camQ8, Rm, tmQ8, rRt, rTr);
        /* the C twin's own compose (sh1_render.c gte_compose_view) on the
           same inputs — via its TU primitives: */
        int16_t tRt[3][3]; int32_t tTr[3];
        {
            int16_t tin[3];
            for (int i = 0; i < 3; i++)
                tin[i] = (int16_t)(int)((unsigned)tmQ8[i] - (unsigned)camQ8[i]);
            for (int j = 0; j < 3; j++)
                for (int i = 0; i < 3; i++) {
                    const int64_t mac = sh1_gte_dot3(rtView[i], 0,
                                                     Rm[0][j], Rm[1][j], Rm[2][j]);
                    tRt[i][j] = (int16_t)ref_clamp16((int32_t)(mac >> 12));
                }
            for (int i = 0; i < 3; i++)
                tTr[i] = (int32_t)(sh1_gte_dot3(rtView[i], 0,
                                                 tin[0], tin[1], tin[2]) >> 12);
        }
        for (int i = 0; i < 3; i++) {
            if (rRt[i][0] != tRt[i][0] || rRt[i][1] != tRt[i][1] ||
                rRt[i][2] != tRt[i][2] || rTr[i] != tTr[i])
                g_internalMismatch++;
        }
        printf("C");
        for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++)
            printf(" %d", rtView[i][j]);
        for (int i = 0; i < 3; i++) printf(" %d", camQ8[i]);
        for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++)
            printf(" %d", Rm[i][j]);
        for (int i = 0; i < 3; i++) printf(" %d", tmQ8[i]);
        for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++)
            printf(" %d", rRt[i][j]);
        for (int i = 0; i < 3; i++) printf(" %d", rTr[i]);
        printf("\n");
    }

    /* ---- [V] the view-register construction ------------------------------- */
    {
        long viewN = 4000;
        static const double vals[] = { 0.0, 1.0, -1.0, 0.5, -0.5, 0.1, -0.1,
                                      0.7071067811865476, -0.7071067811865476,
                                      0.9396926207859084, 0.3420201433256687,
                                      -0.3420201433256687, -0.9396926207859084,
                                      1e-7, -1e-7, 0.25, -0.25, 0.125 };
        for (long it = 0; it < viewN; it++) {
            double viewE[16], camPos[3];
            for (int i = 0; i < 16; i++)
                viewE[i] = vals[rng_below(sizeof(vals) / sizeof(vals[0]))];
            /* the camera grid: sane room cameras + the far/hostile class */
            for (int i = 0; i < 3; i++) {
                const double m[] = { 1.0, 256.0, 0.0009765625, 1e5, -1e5, 0.0 };
                camPos[i] = (double)(int32_t)rng_next() / 65536.0 * m[rng_below(6)];
            }
            double geomH = (it % 5 == 0) ? 224.0 :
                           (it % 5 == 1 ? 112.0 * 2.0 :
                            (it % 5 == 2 ? 0.0 :
                             (it % 5 == 3 ? 65536.5 : 224.4999)));
            int16_t rt[3][3]; int camQ8[3], h;
            ref_build_view(viewE, camPos, geomH, rt, camQ8, &h);
            printf("V");
            for (int i = 0; i < 16; i++) printf(" %.17g", viewE[i]);
            for (int i = 0; i < 3; i++) printf(" %.17g", camPos[i]);
            printf(" %.17g", geomH);
            for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++)
                printf(" %d", rt[i][j]);
            for (int i = 0; i < 3; i++) printf(" %d", camQ8[i]);
            printf(" %d\n", h);
        }
    }

    /* ---- [L] the quantizer edges ------------------------------------------ */
    {
        static const double ties[] = { 2.5, 3.5, -2.5, -3.5, 0.5, 1.5, -0.5,
                                       4096.5, 4097.5, -4096.5, 8191.5,
                                       2.9, -2.9, 0.0, -0.0,
                                       2147483647.0, -2147483648.0,
                                       2147483648.0, -2147483649.0,
                                       0.49999999999999994, 0.5000000000000001 };
        for (size_t i = 0; i < sizeof(ties) / sizeof(ties[0]); i++) {
            printf("L llr %.17g %lld\n", ties[i], ref_llrint(ties[i]));
            printf("L f2i %.17g %d\n", ties[i], ref_f2i_sat(ties[i]));
        }
        /* the f2i-only saturation family (llrint is only ever fed the s16/Q12
           quantize ranges on the real path; the hostile float class belongs
           to f2i's saturated domain) */
        static const double sat[] = { 1e20, -1e20, 1e300, -1e300, 4e9, -4e9 };
        for (size_t i = 0; i < sizeof(sat) / sizeof(sat[0]); i++)
            printf("L f2i %.17g %d\n", sat[i], ref_f2i_sat(sat[i]));
    }

    fflush(stdout);
    if (g_internalMismatch) {
        fprintf(stderr, "ORACLE SELF-CHECK FAILED: %d internal REF-vs-TU "
                        "mismatches (the C twin diverged from the swanstation "
                        "transcription — do not trust this stream)\n",
                g_internalMismatch);
        return 1;
    }
    return 0;
}
