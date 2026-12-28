/* ========================================================================== */
/* gte_rtps_ref_harness.c — the W112 GTE differential verification harness    */
/*                                                                            */
/* THE LAW UNDER TEST: the PoC's GTE transform TU (src/sh1_gte.c, the W80-b   */
/* port) against a reference transcribed VERBATIM from the emulator authority */
/* (swanstation src/core/gte.cpp + gte_types.h + common/bitutils.h — GPL-3,  */
/* same port source the TU itself cites). NOTHING here is invented math:      */
/* every reference line carries its swanstation file:line.                    */
/*                                                                            */
/* Three gates, all value-level (the FLAG register is diagnostic only on the   */
/* game's world path — the TU cites but does not carry it; swanstation's      */
/* CheckMACOverflow / TruncateAndSetIR flag writes are FLAG-only side        */
/* effects, gte.cpp:42-69/:102-121):                                          */
/*                                                                            */
/*  [UNR]  the full 65536-entry rhs sweep x a representative lhs grid,       */
/*         plus the two documented quirk pairs (swanstation gte.cpp:457-458:  */
/*         FE3Fh/7F20h and F015h/780Bh produce UNR result 20000h and         */
/*         saturate to 1FFFFh WITHOUT setting the overflow FLAG) and the     */
/*         behind-camera case UNRDivide(H, 0) = 1FFFFh (rhs*2 <= lhs, :416).  */
/*         The reference carries its OWN table transcription (gte.cpp:430-448)*/
/*         and the first check is a 257-byte memcmp against the TU's table.  */
/*  [RTPS] randomized register sets (RT s16 1.3.12, TR s32, V s16, H u16,    */
/*         OFX/OFY s32) with BOTH sf encodings, plus targeted saturation     */
/*         corners: the 44-bit MAC wrap (TR<<12 near +-2^43), sz3 = 0 /      */
/*         negative / > 0xFFFF, the IR windows, the PushSXY edges.            */
/*  [MVMVA] the compose arithmetic — the s16 matrix + the >>12 truncation    */
/*         laws the engine's own compose runs (Vw_MultiplyAndTransformMatrix,*/
/*         decomp vw_calc.c:264-280: gte_ldclmv + gte_rtir + gte_stclmv per   */
/*         column and gte_ldlvl + gte_rtirtr + gte_stlvnl for the            */
/*         translation) — verified here as swanstation's MulMatVec           */
/*         (gte.cpp:462-490): the IR-window clamp + MAC s32 store of every   */
/*         row, for both the tx=None and tx=TR forms (the engine's rtirtr    */
/*         runs TR = the ZEROED VwCrdWsRotMat.t, vw_calc.c:291-293 — the     */
/*         T=0 form).                                                        */
/*                                                                            */
/* The game's own encodings drive the defaults: gte_rtps = 0x4A180001,        */
/* gte_rtpt = 0x4A280030, gte_rtir = 0x4A49E012, gte_rtirtr = 0x4A498012     */
/* (decomp include/inline_no_dmpsx.h:8-18, 44-48, 74-78) — ALL sf=1 (bit 19) */
/* and lm=0 (bit 10): the signed IR window [-0x8000, 0x7FFF] (swanstation   */
/* gte_types.h:126-133).                                                      */
/*                                                                            */
/* Build:  gcc -O2 -I<repo>/src -o <bin> gte_rtps_ref_harness.c               */
/*         (driver: tools/tests/gte_rtps_verbatim.py)                        */
/* Exit:   0 all PASS, 1 any mismatch (a mismatch line names the case).       */
/* ========================================================================== */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

/* ---- the TU under test (its statics become visible here) ----------------- */
#include "sh1_gte.c"

/* ========================================================================== */
/* THE REFERENCE — transcribed from swanstation, verbatim structure           */
/* ========================================================================== */

/* CountLeadingZeros<T> (common/bitutils.h:11-28) for the uint16_t           */
/* specialization UNRDivide uses (gte.cpp:422 casts rhs to uint16_t): the     */
/* sub-32-bit branch `__builtin_clz(uint32(value)) & (bits-1)`. The T==0     */
/* case never reaches it (UNRDivide tests rhs == 0 first, gte.cpp:422).      */
static unsigned ref_clz16(uint16_t v) {
    return (unsigned)__builtin_clz((uint32_t)v) & 15u;   /* bitutils.h:28 */
}

/* the reference's OWN table transcription — swanstation gte.cpp:430-448     */
/* verbatim (independent of the TU's copy; memcmp'd against it below).        */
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

/* UNRDivide(lhs, rhs) — swanstation gte.cpp:414-460 verbatim (the FLAG      */
/* write :418 omitted — FLAG-only).                                           */
static uint32_t ref_unr_divide(uint32_t lhs, uint32_t rhs) {
    if (rhs * 2u <= lhs)                                  /* gte.cpp:416 */
        return 0x1FFFFu;                                  /* gte.cpp:419 */

    const uint32_t shift = (rhs == 0u) ? 16u : ref_clz16((uint16_t)rhs); /* :422 */
    lhs <<= shift;                                        /* :423 */
    rhs <<= shift;                                        /* :424 */

    const uint32_t divisor = rhs | 0x8000u;               /* gte.cpp:450 */
    const int32_t x = (int32_t)(0x101u + (uint32_t)ref_unr_table[((divisor & 0x7FFFu) + 0x40u) >> 7]); /* :451 */
    const int32_t d = ((int32_t)divisor * -x + 0x80) >> 8; /* gte.cpp:452 */
    const uint32_t recip = (uint32_t)(((int64_t)x * (0x20000 + d) + 0x80) >> 8); /* :453 */

    const uint32_t result = (uint32_t)(((uint64_t)lhs * (uint64_t)recip + 0x8000u) >> 16); /* :455 */

    return result < 0x1FFFFu ? result : 0x1FFFFu;         /* gte.cpp:459 */
}

/* the reference register state (the REGS.* fields RTPS touches — the rest of  */
/* the GTE state is untouched by this instruction on the world path)         */
typedef struct {
    int16_t RT[3][3];          /* gte_types.h:96                            */
    int32_t TR[3];             /* gte_types.h:98                            */
    uint32_t H;                /* gte_types.h:107 — zext on use (:267)      */
    int32_t OFX, OFY;          /* gte_types.h:105-106                       */
    int32_t MAC1, MAC2, MAC3;  /* dr32[24..26]                              */
    int32_t IR1, IR2, IR3;     /* dr32[8..11]                               */
    uint16_t SZ3;              /* r32[19]                                   */
    int32_t SXY2[2];           /* dr32[14] — (x, y<<16)                     */
} RefGte;

/* SignExtendMACResult<1..3> — gte.cpp:71-80 (FLAG omitted): sign-extend the  */
/* low 44 bits to int64.                                                     */
static int64_t ref_sext44(int64_t v) {
    return (int64_t)((uint64_t)v << 20) >> 20;            /* gte.cpp:79 */
}

/* TruncateAndSetMAC<1..3> — gte.cpp:83-91 (FLAG omitted): MAC = (int32)(v>>shift). */
static int32_t ref_mac(int64_t v, unsigned shift) {
    return (int32_t)(v >> shift);                         /* gte.cpp:88-90 */
}

/* TruncateAndSetIR<1..3> — gte.cpp:93-126 (FLAG omitted): the IR window.     */
static int32_t ref_ir(int32_t value, int lm) {
    const int32_t lo = lm ? 0 : -(int32_t)(1 << 15);      /* gte.cpp:98 */
    const int32_t hi = (int32_t)((1 << 15) - 1);           /* gte.cpp:24 */
    if (value < lo) return lo;
    if (value > hi) return hi;
    return value;
}

/* clamp16 — the lm=0 IR window, the same law as ref_ir(v, 0): the PoC's      */
/* compose store (sh1_render.c gte_compose_view / the engine's stclmv s16).  */
static int ref_clamp16(int v) {
    if (v < -0x8000) return -0x8000;
    if (v > 0x7FFF) return 0x7FFF;
    return v;
}

/* PushSZ — gte.cpp:382-399 (FLAG omitted): the [0, 0xFFFF] clamp.            */
static uint16_t ref_push_sz(int32_t v) {
    if (v < 0) return 0;
    if (v > 0xFFFF) return 0xFFFF;
    return (uint16_t)v;
}

/* PushSXY one component — gte.cpp:353-380 (FLAG omitted).                    */
static int32_t ref_push_sxy(int32_t v) {
    if (v < -1024) return -1024;
    if (v > 1023) return 1023;
    return v;
}

/* RTPS(V, shift, lm) — swanstation gte.cpp:632-698 verbatim (the 4:3 aspect  */
/* default branch :687-692; the PGXP block :700-767 is a host-side            */
/* enhancement and the `last` depth-cue tail :769-775 computes IR0 from       */
/* DQA/DQB — the game's fog feeds off SZ3 instead, bodyprog_80056D8C.c:565-  */
/* 567, and the mesh loop reads only gte_stsxy3c/gte_stsz3, :537-538).       */
static void ref_rtps(RefGte *R, const int16_t V[3], unsigned shift, int lm) {
#define dot3(i) \
    ref_sext44(ref_sext44((int64_t)((int64_t)R->TR[i] * 4096) + \
                          (int64_t)R->RT[i][0] * (int64_t)V[0]) + \
               (int64_t)R->RT[i][1] * (int64_t)V[1]) + \
    (int64_t)R->RT[i][2] * (int64_t)V[2]                                    /* :634-637 */

    const int64_t x = dot3(0);
    const int64_t y = dot3(1);
    const int64_t z = dot3(2);
    R->MAC1 = ref_mac(x, shift);                          /* :645 */
    R->MAC2 = ref_mac(y, shift);                          /* :646 */
    R->MAC3 = ref_mac(z, shift);                          /* :647 */
    R->IR1 = ref_ir(R->MAC1, lm);                         /* :648 */
    R->IR2 = ref_ir(R->MAC2, lm);                         /* :649 */
    /* IR3 (:654-655) does not feed Sx/Sy/SZ3 — value-irrelevant here (the  */
    /* TU cites it the same way).                                           */
#undef dot3

    R->SZ3 = ref_push_sz((int32_t)(z >> 12));             /* :658-659 */

    const int64_t result = (int64_t)ref_unr_divide(R->H, R->SZ3); /* :663 */

    const int64_t Sx = result * (int64_t)R->IR1 + (int64_t)R->OFX; /* :691 */
    const int64_t Sy = result * (int64_t)R->IR2 + (int64_t)R->OFY; /* :695 */

    R->SXY2[0] = ref_push_sxy((int32_t)(Sx >> 16));       /* :698 */
    R->SXY2[1] = ref_push_sxy((int32_t)(Sy >> 16));       /* :698 */
}

/* MulMatVec with translation — swanstation gte.cpp:476-490 (the MVMVA core */
/* the engine's own compose drives through gte_rtir (tx=None → zero_T,      */
/* gte.cpp:571-585 → the :462-474 overload) and gte_rtirtr (tx=TR)).          */
/* Returns per-row [MAC (s32 store), IR (window)] — gte.cpp:129-142           */
/* TruncateAndSetMACAndIR.                                                    */
static void ref_mulmatvec(int16_t M[3][3], const int32_t T[3],
                          const int16_t V[3], unsigned shift, int lm,
                          int32_t mac[3], int32_t ir[3]) {
#define dot3(i) \
    ref_sext44(ref_sext44((int64_t)((int64_t)T[i] * 4096) + \
                          (int64_t)M[i][0] * (int64_t)V[0]) + \
               (int64_t)M[i][1] * (int64_t)V[1]) + \
    (int64_t)M[i][2] * (int64_t)V[2]                                      /* :480-482 */
    const int64_t rows[3] = { dot3(0), dot3(1), dot3(2) };
#undef dot3
    for (int i = 0; i < 3; i++) {
        mac[i] = ref_mac(rows[i], shift);                /* :134-138 */
        ir[i] = ref_ir(mac[i], lm);                      /* :141 */
    }
}

/* ========================================================================== */
/* THE FUZZ                                                                   */
/* ========================================================================== */

/* xorshift64* — deterministic, reproducible */
static uint64_t rng_state = 0x9E3779B97F4A7C15ull;
static uint64_t rng_next(void) {
    uint64_t x = rng_state;
    x ^= x >> 12; x ^= x << 25; x ^= x >> 27;
    rng_state = x;
    return x * 0x2545F4914F6CDD1Dull;
}
static uint32_t rng_below(uint32_t n) { return (uint32_t)(rng_next() % n); }

/* ---- [UNR] the reciprocal table gate -------------------------------------- */
static int gate_unr(void) {
    int n = 0, mism = 0;
    /* gate 0: the reference's own table transcription vs the TU's table     */
    if (memcmp(ref_unr_table, SH1_GTE_UNR_TABLE, sizeof(ref_unr_table)) != 0) {
        fprintf(stderr, "FAIL [UNR] the 257-entry table transcription "
                        "diverges from the TU's copy (gte.cpp:430-448)\n");
        mism++;
    }
    /* the two documented quirk pairs FIRST as known-answer asserts (they    */
    /* also prove neither side is vacuous): gte.cpp:457-458 — FE3Fh/7F20h    */
    /* and F015h/780Bh produce 20000h and saturate to 1FFFFh.                */
    if (ref_unr_divide(0xFE3Fu, 0x7F20u) != 0x1FFFFu ||
        sh1_gte_unr_divide(0xFE3Fu, 0x7F20u) != 0x1FFFFu ||
        ref_unr_divide(0xF015u, 0x780Bu) != 0x1FFFFu ||
        sh1_gte_unr_divide(0xF015u, 0x780Bu) != 0x1FFFFu) {
        fprintf(stderr, "FAIL [UNR] the quirk pair FE3F/7F20 or F015/780B "
                        "(gte.cpp:457-458): TU=%u REF=%u\n",
                        sh1_gte_unr_divide(0xFE3Fu, 0x7F20u),
                        ref_unr_divide(0xFE3Fu, 0x7F20u));
        mism++;
    }
    /* the behind-camera saturation: UNRDivide(H, 0) = 1FFFFh (rhs*2 <= lhs) */
    if (sh1_gte_unr_divide(224u, 0u) != 0x1FFFFu ||
        ref_unr_divide(224u, 0u) != 0x1FFFFu) {
        fprintf(stderr, "FAIL [UNR] UNRDivide(H, 0) behind-camera saturation\n");
        mism++;
    }
    /* the full rhs sweep x the representative lhs grid: the two H values    */
    /* the world/light paths feed (224 = SetGeomScreen(SCREEN_GEOM_DIST),    */
    /* 16 = the flashlight item screen's H), plus the saturation/corners.    */
    static const uint32_t lhs_grid[] = { 16, 224, 1, 2, 0, 0x7FFF, 0x8000, 0xFFFF };
    for (uint32_t rhs = 0; rhs <= 0xFFFF; rhs++) {
        for (size_t g = 0; g < sizeof(lhs_grid) / sizeof(lhs_grid[0]); g++) {
            const uint32_t lhs = lhs_grid[g];
            const uint32_t a = sh1_gte_unr_divide(lhs, rhs);
            const uint32_t b = ref_unr_divide(lhs, rhs);
            n++;
            if (a != b) {
                if (mism < 8)
                    fprintf(stderr, "FAIL [UNR] lhs=%u rhs=%u: TU=%u REF=%u\n",
                            lhs, rhs, a, b);
                mism++;
            }
        }
    }
    printf("[UNR] %d cases (65536 rhs x %d lhs + quirk pair + H,0): %d mismatches\n",
           n, (int)(sizeof(lhs_grid) / sizeof(lhs_grid[0])), mism);
    return mism;
}

/* ---- [RTPS] the perspective transform gate -------------------------------- */
static int gate_rtps(long iters) {
    int mism = 0, n = 0;
    RefGte R;
    int16_t V[3];
    for (long it = 0; it < iters; it++) {
        /* the register inputs on the console's grids — FULL ranges: the     */
        /* 44-bit wrap needs |TR<<12| near 2^43, the saturation corners      */
        /* need the s16/s32 extremes. */
        for (int i = 0; i < 3; i++) {
            for (int j = 0; j < 3; j++)
                R.RT[i][j] = (int16_t)rng_next();
            R.TR[i] = (int32_t)rng_next();
        }
        for (int i = 0; i < 3; i++)
            V[i] = (int16_t)rng_next();
        /* H: mostly the game's registers (224 world, 16 light), sometimes   */
        /* arbitrary u16 — the zext-on-use register semantic.                */
        R.H = (it % 4 == 0) ? (uint32_t)rng_below(0x10000) : (it & 1 ? 224u : 16u);
        R.OFX = (int32_t)rng_next();
        R.OFY = (int32_t)rng_next();
        /* sf: 3 of 4 run the game's sf=1 (0x4A180001 bit 19); sf=0 rows    */
        /* exercise the shift-0 path of the same law. lm is ALWAYS 0 — the  */
        /* shipped encodings (bit 10 = 0 on all four).                       */
        const unsigned shift = (it % 4 == 3) ? 0u : 12u;

        int16_t out_xy[2];
        uint16_t sz_out;
        sh1_gte_rtps(V[0], V[1], V[2], R.RT, R.TR, (uint16_t)R.H,
                     R.OFX, R.OFY, 0, shift ? 1 : 0, out_xy, &sz_out);

        ref_rtps(&R, V, shift, 0);

        n++;
        if (sz_out != R.SZ3 || out_xy[0] != (int16_t)R.SXY2[0] ||
            out_xy[1] != (int16_t)R.SXY2[1]) {
            if (mism < 8)
                fprintf(stderr,
                        "FAIL [RTPS] case %ld: TU=(%d,%d,%u) REF=(%d,%d,%u) "
                        "V=(%d,%d,%d) TR=(%d,%d,%d) H=%u shift=%u\n",
                        it, out_xy[0], out_xy[1], sz_out,
                        R.SXY2[0], R.SXY2[1], R.SZ3,
                        V[0], V[1], V[2], R.TR[0], R.TR[1], R.TR[2],
                        R.H, shift);
            mism++;
        }
    }
    /* targeted saturation corners the random sweep cannot hit reliably      */
    {
        static const int32_t tr_corners[] = { 0, 1, -1, 0x7FFFFFFF,
                                              -(int32_t)0x7FFFFFFF - 1,
                                              0x100000, -0x100000, 4096, -4096 };
        static const int16_t v_corners[] = { 0, 1, -1, 32767, -32768, 4096, -4096, 256, -256 };
        static const uint32_t h_corners[] = { 224, 16, 0, 1, 0xFFFF, 0x8000 };
        static const int16_t rt_corners[] = { 0, 1, -1, 4096, -4096, 32767, -32768, 2048 };
        for (size_t a = 0; a < sizeof(tr_corners) / sizeof(tr_corners[0]); a++)
        for (size_t b = 0; b < sizeof(tr_corners) / sizeof(tr_corners[0]); b++)
        for (size_t c = 0; c < sizeof(tr_corners) / sizeof(tr_corners[0]); c++)
        for (size_t vi = 0; vi < sizeof(v_corners) / sizeof(v_corners[0]); vi++)
        for (size_t h = 0; h < sizeof(h_corners) / sizeof(h_corners[0]); h++)
        for (int sf = 0; sf < 2; sf++) {
            for (int i = 0; i < 3; i++) {
                R.TR[i] = tr_corners[(i == 0) ? a : (i == 1 ? b : c)];
                V[i] = v_corners[vi];
                for (int j = 0; j < 3; j++) {
                    R.RT[i][j] = rt_corners[(i * 3 + j) % 8];
                    if (i == j && (j & 1) == 0) R.RT[i][j] = 4096; /* identity-ish rows */
                }
            }
            R.H = h_corners[h];
            R.OFX = (int32_t)h_corners[h] << 8;   /* offset corners */
            R.OFY = -((int32_t)h_corners[h] << 8);
            const unsigned shift = sf ? 12u : 0u;

            int16_t out_xy[2];
            uint16_t sz_out;
            sh1_gte_rtps(V[0], V[1], V[2], R.RT, R.TR, (uint16_t)R.H,
                         R.OFX, R.OFY, 0, sf, out_xy, &sz_out);
            ref_rtps(&R, V, shift, 0);
            n++;
            if (sz_out != R.SZ3 || out_xy[0] != (int16_t)R.SXY2[0] ||
                out_xy[1] != (int16_t)R.SXY2[1]) {
                if (mism < 8)
                    fprintf(stderr, "FAIL [RTPS/corner] TR=(%d,%d,%d) V=%d H=%u sf=%d "
                            "TU=(%d,%d,%u) REF=(%d,%d,%u)\n",
                            R.TR[0], R.TR[1], R.TR[2], V[1], R.H, sf,
                            out_xy[0], out_xy[1], sz_out,
                            R.SXY2[0], R.SXY2[1], R.SZ3);
                mism++;
            }
        }
    }
    printf("[RTPS] %d cases (random + saturation corners): %d mismatches\n", n, mism);
    return mism;
}

/* ---- [MVMVA] the compose arithmetic gate (s16 matrix + >>12 truncation) -- */
static int gate_mvmva(long iters) {
    int mism = 0, n = 0;
    int16_t M[3][3], V[3];
    static const int32_t zero_T[3] = { 0, 0, 0 };   /* swanstation gte.cpp:571 */
    for (long it = 0; it < iters; it++) {
        int32_t T[3];
        for (int i = 0; i < 3; i++) {
            for (int j = 0; j < 3; j++)
                M[i][j] = (int16_t)rng_next();     /* full s16 1.3.12 range */
            V[i] = (int16_t)rng_next();
            T[i] = (it & 1) ? (int32_t)rng_next() : 0; /* rtirtr's TR vs the ZEROED TR */
        }
        const unsigned shift = (it % 4 == 3) ? 0u : 12u; /* the game's sf=1 + sf=0 rows */

        /* the TU's compose arithmetic: sh1_gte_dot3 (the 44-bit wraps) +    */
        /* the >>shift MAC store + clamp16 (the s16 stclmv IR window, lm=0)  */
        int32_t macTu[3], irTu[3];
        for (int i = 0; i < 3; i++) {
            const int64_t row = sh1_gte_dot3(M[i], T[i], V[0], V[1], V[2]);
            macTu[i] = (int32_t)(row >> shift);
            irTu[i] = ref_clamp16((int32_t)(row >> shift));
        }
        int32_t macRef[3], irRef[3];
        ref_mulmatvec(M, T, V, shift, 0, macRef, irRef);
        n++;
        for (int i = 0; i < 3; i++) {
            if (macTu[i] != macRef[i] || irTu[i] != irRef[i]) {
                if (mism < 8)
                    fprintf(stderr, "FAIL [MVMVA] row %d: TU mac=%d ir=%d REF mac=%d ir=%d "
                            "(T=%d V=(%d,%d,%d) shift=%u)\n",
                            i, macTu[i], irTu[i], macRef[i], irRef[i],
                            T[i], V[0], V[1], V[2], shift);
                mism++;
                break;
            }
        }
        /* the tx=None form (gte_rtir — the engine's per-column compose):    */
        /* the T term is absent entirely (gte.cpp:462-474); the TU models    */
        /* it as the T=0 dot — bit-identical, asserted here.                */
        int32_t macRefZ[3], irRefZ[3];
        ref_mulmatvec(M, zero_T, V, shift, 0, macRefZ, irRefZ);
        for (int i = 0; i < 3; i++) {
            const int64_t rowZ = sh1_gte_dot3(M[i], 0, V[0], V[1], V[2]);
            if ((int32_t)(rowZ >> shift) != macRefZ[i] ||
                ref_clamp16((int32_t)(rowZ >> shift)) != irRefZ[i]) {
                if (mism < 8)
                    fprintf(stderr, "FAIL [MVMVA/txNone] row %d diverged\n", i);
                mism++;
                break;
            }
        }
    }
    printf("[MVMVA] %d cases (tx=TR + tx=None, sf in {12,0}): %d mismatches\n", n, mism);
    return mism;
}

int main(int argc, char **argv) {
    long rtps_iters = (argc > 1) ? atol(argv[1]) : 2000000;
    long mvmva_iters = (argc > 2) ? atol(argv[2]) : 500000;
    printf("W112 GTE differential harness: TU=src/sh1_gte.c vs swanstation gte.cpp\n");

    const int m1 = gate_unr();
    const int m2 = gate_rtps(rtps_iters);
    const int m3 = gate_mvmva(mvmva_iters);
    const int total = m1 + m2 + m3;
    printf("%s: %d total mismatches\n", total ? "FAIL" : "PASS", total);
    return total ? 1 : 0;
}
