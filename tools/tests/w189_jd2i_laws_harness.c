/* w189_cast_gates_harness.c — the W189-F defined-cast gate battery.
 *
 * THE FINDING (audit W189-C5, the parser-consumer seam): the sh1_json.c
 * doctrine (jd2i — "defined double->int32 for JSON fields", :375-389) was
 * bypassed at ten consumer sites (sh1_sh1x_ot.c :197/:245/:381/:548-558;
 * sh1_dms.c :2215-2216/:2227-2229/:2461-2462/:2483/:2501/:2521/:2971-2980)
 * — raw (int)/(int32_t) casts of JV_NUM-gated (or UNGATED) ->num reads,
 * all reachable from a hostile GLB through --glb / the mapLink neighbor
 * probe / --cutscene (UBSAN float-cast-overflow on every line; the real
 * hostile-GLB runs are the fix PR's evidence).
 *
 * THIS GATE proves the two laws the fix rides on, WITHOUT any UB:
 *
 *  1. IN-RANGE IDENTITY — jd2i(d) == (int)d for EVERY finite in-range
 *     double (where (int)d is defined), and jd2f(d) == (float)d for every
 *     double at or below the IEC-60559 overflow threshold (where the raw
 *     demotion is defined) — so every well-formed corpus input (node
 *     indices, clut RGB555 rows, baseColorFactor colors, audioCmds u16s,
 *     Q12 offsets) is bit-identical through the accessors.
 *
 *  2. DEFINED HOSTILE RESULT — jd2i(inf/NaN/out-of-range) == INT_MIN
 *     (the x86-64 cvttsd2si "integer indefinite" every validated build
 *     produced), jd2f(finite past the threshold) == +/-inf (the cvtsd2ss
 *     round-to-nearest overflow result), and the consumer forms built on
 *     them are defined: jat(nodes, jd2i(inf)) == NULL (the benign walk
 *     skip), (uint16_t)(jd2i(inf) & 0xFFFF) == 0x0000 (INT_MIN's low 16
 *     bits) and (uint8_t)jd2i(INFINITY * 255.0f + 0.5f) == 0 — exactly
 *     the pre-fix practical x86-64 bytes.
 *
 * usage: gcc -I src -o w189cg tools/tests/w189_cast_gates_harness.c -lm
 *        (and under -fsanitize=undefined,float-cast-overflow: no trap —
 *        the harness itself must execute ZERO raw out-of-range casts)
 */

#include "sh1_platform.c"
#include "sh1_perf.c"
#include "sh1_json.c"
#include <string.h>

static int fails = 0;

static void ok(int cond, const char *name) {
    if (!cond) { printf("FAIL: %s\n", name); fails++; }
    else printf("ok: %s\n", name);
}

/* deterministic PRNG (no rand()): xorshift64* — the sweep is reproducible */
static unsigned long long rngState = 0x9E3779B97F4A7C15ull;
static double rngDouble(void) {
    rngState ^= rngState >> 12; rngState ^= rngState << 25;
    rngState ^= rngState >> 27;
    unsigned long long r = rngState * 2685821657736338717ull;
    /* a uniform double in [0,2): 53-bit mantissa + the top bit range */
    return (double)(r >> 11) * (1.0 / 9007199254740992.0) * 2.0;
}

int main(void) {
    /* ---- 1. IN-RANGE IDENTITY: jd2i(d) == (int)d wherever (int)d is
     * defined — the fix's no-behavior-change contract, checked on the
     * corpus classes the ten sites consume + the boundary + 2M random
     * doubles across the whole defined domain ------------------------ */
    {
        long checked = 0, bad = 0;
        /* corpus classes (well-formed inputs the sites see) */
        for (int i = 0; i < 4096; i++) {                    /* node idx  */
            double d = (double)i;
            if (jd2i(d) != (int)d) bad++;
            checked++;
        }
        for (int i = 0; i < 65536; i++) {                   /* clut/u16  */
            double d = (double)i;
            if (jd2i(d) != (int)d) bad++;
            checked++;
        }
        for (int i = -65536; i <= 65536; i++) {             /* Q12 ints  */
            double d = (double)i;
            if (jd2i(d) != (int)d) bad++;
            checked++;
        }
        /* the boundary of the defined domain: C11 6.3.1.4 defines (int)d
         * iff trunc-toward-zero(d) is representable, i.e.
         * -2147483649.0 < d < 2147483648.0 — jd2i's guard is exactly
         * that domain (the comment's own claim, checked here). All the
         * probes are exact .0/.5 halves — a literal like
         * 2147483647.9999999 rounds UP to 2147483648.0 in the double
         * store, past the domain (the raw compare would itself trap
         * under UBSAN). */
        static const double edge[] = {
            -2147483648.0, -2147483648.5, -2147483647.0, -2147483647.5,
            -1.0, -0.5, -0.0, 0.0, 0.5, 1.0, 1.5,
            2147483646.5, 2147483647.0, 2147483647.5
        };
        for (size_t i = 0; i < sizeof(edge)/sizeof(edge[0]); i++) {
            if (jd2i(edge[i]) != (int)edge[i]) bad++;
            checked++;
        }
        /* 2M random doubles across the whole defined domain */
        for (int i = 0; i < 2000000; i++) {
            double t = rngDouble() - 1.0;              /* [-1, 1)      */
            double d;
            switch (i & 3) {
                case 0: d = t * 2147483648.0; break;   /* full int32   */
                case 1: d = t * 1e9; break;            /* Q12-scale    */
                case 2: d = t * 65536.0; break;        /* u16-scale    */
                default: d = t * 3.0; break;           /* color-scale  */
            }
            /* keep only the defined-domain draws */
            if (!(d > -2147483649.0 && d < 2147483648.0)) continue;
            if (jd2i(d) != (int)d) bad++;
            checked++;
        }
        ok(bad == 0, "jd2i == (int) for every defined-domain double");
        printf("  (%ld values checked, %ld mismatches)\n", checked, bad);
    }

    /* ---- 2. DEFINED HOSTILE RESULT: jd2i's out-of-domain law -------
     * (the raw (int) comparison would itself be UB — asserted against
     * the DOCUMENTED x86-64 cvttsd2si "integer indefinite" INT_MIN
     * instead, which is what every validated build produced) */
    {
        static const double hostile[] = {
            2147483648.0, -2147483649.0,
            2147483648.5, -2147483649.5, 1e100, -1e100, 4e9, -4e9
        };
        int bad = 0;
        for (size_t i = 0; i < sizeof(hostile)/sizeof(hostile[0]); i++)
            if (jd2i(hostile[i]) != INT_MIN) bad++;
        if (jd2i(INFINITY) != INT_MIN) bad++;      /* 1e999 parses to inf */
        if (jd2i(-INFINITY) != INT_MIN) bad++;
        if (jd2i(NAN) != INT_MIN) bad++;
        ok(bad == 0, "jd2i(inf/NaN/out-of-range) == INT_MIN (the cvttsd2si result)");
    }

    /* ---- 3. the SITE-1/2 consumer form: jat(nodes, jd2i(inf)) —
     * the hostile index maps to INT_MIN -> jat NULL -> the benign skip */
    {
        const char *doc = "[{\"mesh\":0},{\"mesh\":1}]";
        JValue *nodes = json_parse(doc, strlen(doc));
        ok(nodes != NULL, "nodes doc parses");
        if (nodes) {
            ok(jat(nodes, jd2i(INFINITY)) == NULL,
               "jat(nodes, jd2i(inf)) == NULL (the benign skip)");
            ok(jat(nodes, jd2i(0)) != NULL,
               "jat(nodes, jd2i(0)) resolves (in-range untouched)");
            ok(jat(nodes, jd2i(1)) != NULL &&
               jat(nodes, jd2i(1)) == jat(nodes, 1),
               "jd2i index bit-identical to the raw (int) index");
            jfree(nodes);
        }
    }

    /* ---- 4. the SITE-3 consumer form: (uint16_t)(jd2i(x) & 0xFFFF) ---
     * in-range clut rows bit-identical; the hostile row keeps the
     * pre-fix practical x86-64 byte 0x0000 (INT_MIN's low 16 bits) */
    {
        int bad = 0;
        for (int i = 0; i < 32768; i++)                  /* RGB555 rows */
            if ((uint16_t)(jd2i((double)i) & 0xFFFF) != (uint16_t)i) bad++;
        if ((uint16_t)(jd2i(INFINITY) & 0xFFFF) != 0x0000) bad++;
        if ((uint16_t)(jd2i(-1.0) & 0xFFFF) != 0xFFFF) bad++;
        ok(bad == 0, "site-3 form: clut rows identical; inf -> 0x0000");
    }

    /* ---- 5. jd2f: in-range identity + the threshold law -------------
     * Below the IEC-60559 overflow threshold (2^128 - 2^103) the raw
     * (float) is defined (exact or rounds) — jd2f must equal it
     * bit-for-bit. At/past it (and for finite |d| > FLT_MAX + half-ulp)
     * jd2f returns +/-inf, the cvtsd2ss result. NaN/inf pass through. */
    {
        const double threshold = 3.4028235677973366e+38; /* 2^128-2^103 */
        long checked = 0, bad = 0;
        /* the literal IS the exact double 2^128-2^103 (the IEC-60559
         * round-to-nearest overflow threshold, half an ulp above
         * FLT_MAX) — checked against the hex-float form */
        ok(threshold == 0x1.ffffffp+127,
           "the threshold literal is exactly 2^128-2^103 (0x1.ffffffp+127)");
        /* corpus colors 0..1 + generic magnitudes */
        for (int i = 0; i <= 1000; i++) {
            double d = i / 1000.0;
            if (jd2f(d) != (float)d) bad++;
            checked++;
        }
        /* the band up to the threshold: raw (float) still defined */
        double probes[] = { 0.0, -0.0, 1e-300, -1e-300, 3.4e38, -3.4e38,
                           3.4028234663852886e+38 /* FLT_MAX */,
                           3.4028234663852887e+38,
                           3.4028235170913126e+38 /* midpoint */,
                           3.4028235677973365e+38 /* threshold - 1ulp8 */,
                           1e30, -1e30, 1e38, -1e38 };
        for (size_t i = 0; i < sizeof(probes)/sizeof(probes[0]); i++) {
            if (!(jd2f(probes[i]) == (float)probes[i])) bad++;
            checked++;
        }
        for (int i = 0; i < 2000000; i++) {
            double t = rngDouble() - 1.0;
            double d;
            switch (i & 3) {
                case 0: d = t; break;                    /* colors      */
                case 1: d = t * 1e38; break;             /* wide band   */
                case 2: d = t * threshold; break;        /* to overflow */
                default: d = t * 1e30; break;
            }
            if (d >= threshold || d <= -threshold) continue; /* raw UB */
            if (!(jd2f(d) == (float)d)) bad++;
            checked++;
        }
        ok(bad == 0, "jd2f == (float) bit-for-bit below the threshold");
        printf("  (%ld values checked, %ld mismatches)\n", checked, bad);
        /* the hostile band: +/-inf, the cvtsd2ss overflow result; the
         * raw (float) there is the 6.3.1.5 UB the fix removes */
        ok(jd2f(threshold) == INFINITY &&
           jd2f(3.4028235677973367e+38) == INFINITY &&
           jd2f(1e39) == INFINITY && jd2f(INFINITY) == INFINITY,
           "jd2f(finite >= threshold) == +inf (the cvtsd2ss result)");
        ok(jd2f(-threshold) == -INFINITY &&
           jd2f(-1e39) == -INFINITY && jd2f(-INFINITY) == -INFINITY,
           "jd2f(finite <= -threshold) == -inf");
        ok(jd2f(INFINITY) == INFINITY && jd2f(-INFINITY) == -INFINITY,
           "jd2f(+/-inf) passthrough (Annex F)");
        ok(isnan(jd2f(NAN)), "jd2f(NaN) passthrough (Annex F)");
    }

    /* ---- 6. the SITE-4 consumer form: (uint8_t)jd2i(f*255+0.5) ------
     * in-range colors byte-identical (the DRU0100 [0.4375 x4] case);
     * the hostile inf-derived product keeps the pre-fix practical byte 0 */
    {
        int bad = 0;
        for (int i = 0; i <= 1000; i++) {
            float f = i / 1000.0f;
            if ((uint8_t)jd2i(f * 255.0f + 0.5f) !=
                (uint8_t)(int)(f * 255.0f + 0.5f)) bad++;
        }
        if ((uint8_t)jd2i(jd2f(INFINITY) * 255.0f + 0.5f) != 0) bad++;
        if ((uint8_t)jd2i(0.4375f * 255.0f + 0.5f) != 112) bad++; /* 0.4375 */
        if ((uint8_t)jd2i(1.0f * 255.0f + 0.5f) != 255) bad++;
        ok(bad == 0, "site-4 form: colors byte-identical; inf-derived -> 0");
    }

    /* ---- 7. the parse-level reachability of the hostile trigger -----
     * "[1e999]" parses (the mini parser's charset keeps e/E) and
     * strtod yields inf — the audit's own premise, checked here */
    {
        JValue *v = json_parse("[1e999]", 7);
        ok(v != NULL, "1e999 parses (inf value, legal grammar)");
        if (v) {
            const JValue *e = jat(v, 0);
            ok(e && e->type == JV_NUM && isinf(e->num),
               "the element is JV_NUM inf — the pre-fix (int)e->num was UB");
            ok(jd2i(e->num) == INT_MIN, "jd2i of the parsed inf: INT_MIN");
            jfree(v);
        }
    }

    printf(fails ? "W189 CAST GATES: FAIL (%d)\n"
                 : "W189 CAST GATES: ALL PASS\n", fails);
    return fails != 0;
}
