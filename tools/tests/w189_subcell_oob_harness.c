/* w189_subcell_oob_harness.c — the W189-K subcellTable hostile-pair gate.
 *
 * THE BUG (audit W189-C8, F1 hostile-GLB memory safety): the subcellTable
 * parse (src/sh1_scene.c) stored ANY 2-element array pair raw — no element
 * type gate, no domain gate — and the WorldMap_Draw subcell-window
 * consumer (src/sh1_water.c:4715) clamped with `start + count >
 * modelOrderSize`: SUM BEFORE COMPARE.  A hostile GLB pair
 * [2000000000, 2000000000] (both finite, in int range — the parse cast
 * was defined; json_number_valid accepts the literal) made start+count
 * = 4e9 wrap negative (signed overflow, UB; x86 wraps to -294967296),
 * the `>` test went FALSE, the clamp was SKIPPED, and the window loop
 * read modelOrder[2000000000] ~2 GB past the calloc'd order array.
 * Reproduced on pristine main: UBSAN flags the wrap at sh1_water.c:4715,
 * ASAN SEGVs at :4725 (render_frame), plain build SIGSEGVs (exit 139) —
 * through the main --glb load AND the silent mapLink neighbor probe's
 * parse (the (int) cast of a 1e999 element is float-cast-overflow UB at
 * the parse site on main).
 *
 * THE GATE: drives the REAL sh1x_load (unity-included, no stub, no copy)
 * over a doc carrying every row class — the hostile pair, well-formed
 * engine-domain pairs (must pass through UNCHANGED: every ripped GLB is
 * in-domain, u8 pairs with start+count <= orderCount), type-violating
 * rows (strings/bools/objects/wrong arity: the W72 malformed-row law —
 * SKIPPED, keep the {0,0} "draw nothing" cell), and out-of-domain values
 * (fold into [0, modelOrderSize] through jd2i, the W63 defined-cast law).
 * Then calls the consumer's window law DIRECTLY with the hostile pair
 * (belt off braces: the overflow-safe clamp must stand alone) over a
 * heap-allocated modelOrder of exactly modelOrderSize bytes — under ASAN
 * this is the exact site that crashed on main.
 *
 * usage: compiled + driven by tools/tests/w189_subcell_oob_test.py
 *        (or standalone: cc -I src -o w189h tools/tests/w189_subcell_oob_harness.c -lm)
 */

#include "sh1_platform.c"
#include "sh1_perf.c"
#include "sh1_json.c"
#include "sh1_inflate.c"
#include "sh1_math.c"
#include "sh1_scene.c"
#include <string.h>

/* ---- the LATER-component seams (the dms_dump_harness stub law: this
 * prefix stops at sh1_scene.c, so the bodies the unity TU serves from
 * sh1_mapdata.c / sh1_vcam.c keep the link; both are inert for this
 * battery — the doc carries no mapData and no cameras, so sh1x_load's
 * own gates return before either seam matters). ---------------------- */
/* sh1_scene.c:2529 calls it on every sh1x_load; the real body
 * (sh1_mapdata.c:293) parses SH1X.mapData and returns early when the
 * field is absent — this stub is behavior-identical for every doc
 * without mapData (the memset-0 mapData stands). */
static void sh1x_mapdata_parse(Sh1x *sx, const JValue *sh) {
    (void)sx; (void)sh;
}
/* the W82 zones re-quantizer (sh1_vcam.c:2515), reached only under
 * SH1X.cameras.zones; the stub's 0 = "zone refused", the absent-field
 * verdict this doc's cameras-less SH1X produces anyway. */
int vcam_zone_from_json(const float sw[4], const float rd[4], const char *flags,
                        const char *area, const char *rd_type, const char *mv_y_type,
                        const char *cam_mv_type, float max_hy, float min_hy, float ofs_watch_hy,
                        const char *lens_flare, float fix_x, float fix_y, int end,
                        VcRoadData *out) {
    (void)sw; (void)rd; (void)flags; (void)area; (void)rd_type; (void)mv_y_type;
    (void)cam_mv_type; (void)max_hy; (void)min_hy; (void)ofs_watch_hy;
    (void)lens_flare; (void)fix_x; (void)fix_y; (void)end; (void)out;
    return 0;
}

static int fails = 0;

static void ok(int cond, const char *name) {
    if (!cond) { printf("FAIL: %s\n", name); fails++; }
    else printf("ok: %s\n", name);
}

/* The one doc, every row class at a known (z,x) cell. modelOrder = 4
 * entries -> modelOrderSize = 4; modelBuffers [{}] + order -> hasExtras=1
 * (the consumer's gate). Rows 2..4 exercise absent/non-array rows.     */
static const char *DOC =
    "{\"scene\":0,\"scenes\":[{\"nodes\":[0],\"extras\":{\"SH1X\":{"
    "\"header\":{\"chunkX\":0,\"chunkZ\":0,\"subcellTable\":["
    /* z=0 */ "[[2000000000,2000000000],[1,2],[0,4],[\"1\",\"2\"],[true,false]],"
    /* z=1 */ "[[1e999,1e999],[-5,3],[3],[3,2,1],{\"start\":1,\"count\":2}],"
    /* z=2 */ "[],"
    /* z=3 */ "\"garbage\""
    /* z=4 (row absent) */
    "]},"
    "\"modelOrder\":[0,1,2,3],\"modelBuffers\":[{}]}}}],"
    "\"nodes\":[{}],\"meshes\":[]}";

static const Sh1x *g_sx;   /* freed at exit — ASAN-clean by construction */

/* THE CONSUMER'S WINDOW LAW, transcribed verbatim from src/sh1_water.c's
 * WorldMap_Draw subcell window (the W189-K branch form — the compare is
 * the overflow-safe split; on main it was `start + count > modelOrderSize`,
 * the sum-before-compare that wrapped on the hostile pair). Returns the
 * number of modelOrder reads; the reads themselves are the OOB site. */
static int window_reads(const Sh1x *sx, int z, int x) {
    int start = sx->subcell[z][x][0];
    int count = sx->subcell[z][x][1];
    if (start < 0 || count < 0) { start = 0; count = sx->modelOrderSize; }
    if (start > sx->modelOrderSize || count > sx->modelOrderSize - start)
        count = sx->modelOrderSize - start;
    int reads = 0;
    for (int i = 0; i < count; i++) {
        volatile int b = sx->modelOrder[start + i];
        (void)b;
        reads++;
    }
    return reads;
}

int main(void) {
    JValue *j = json_parse(DOC, strlen(DOC));
    ok(j != NULL, "hostile SH1X doc parses (grammar-legal numbers incl. 1e999)");
    if (!j) { printf("W189 SUBCELL: FAIL (%d)\n", ++fails); return 1; }

    static Sh1x sx;
    sh1x_load(&sx, j, 1);   /* quiet=1: no boot prints */
    g_sx = &sx;

    /* the load-side facts (the consumer's hasExtras gate) */
    ok(sx.modelOrderSize == 4, "modelOrderSize == 4");
    ok(sx.nBuffers == 1, "nBuffers == 1");
    ok(sx.hasExtras == 1, "hasExtras == 1 (the window is live)");

    /* THE HOSTILE PAIR: clamped into the engine domain [0, modelOrderSize]
     * (main stored {2000000000, 2000000000} raw — this is the differential;
     * the same binary on main FAILS here) */
    ok(sx.subcell[0][0][0] == 4 && sx.subcell[0][0][1] == 4,
       "hostile [2000000000,2000000000] -> {4,4} (clamped to modelOrderSize)");

    /* WELL-FORMED pairs pass through UNCHANGED (behavior-identical: every
     * ripped GLB pair is u8 (start,count) with start+count <= orderCount,
     * ipd2gltf.py:7055-7063 — THRF9FD's row 0 is [0,3],[3,5],[8,6],[14,6],
     * [20,4] over orderCount 149, all far in-domain) */
    ok(sx.subcell[0][1][0] == 1 && sx.subcell[0][1][1] == 2,
       "well-formed [1,2] -> {1,2} (passthrough)");
    ok(sx.subcell[0][2][0] == 0 && sx.subcell[0][2][1] == 4,
       "well-formed [0,4] -> {0,4} (full-range passthrough)");

    /* TYPE-VIOLATING rows are SKIPPED — the file's malformed-row law (the
     * W72 cameras precedent :1718-1733; the V45 non-array/absent default
     * {0,0} "draw nothing" cell) */
    ok(sx.subcell[0][3][0] == 0 && sx.subcell[0][3][1] == 0,
       "string elements [\"1\",\"2\"] -> {0,0} (skipped, no ->num punning)");
    ok(sx.subcell[0][4][0] == 0 && sx.subcell[0][4][1] == 0,
       "bool elements [true,false] -> {0,0} (skipped)");
    ok(sx.subcell[1][2][0] == 0 && sx.subcell[1][2][1] == 0,
       "1-element row [3] -> {0,0} (arity gate)");
    ok(sx.subcell[1][3][0] == 0 && sx.subcell[1][3][1] == 0,
       "3-element row [3,2,1] -> {0,0} (arity gate)");
    ok(sx.subcell[1][4][0] == 0 && sx.subcell[1][4][1] == 0,
       "object row {\"start\":1,\"count\":2} -> {0,0} (the V45 hand-edited "
       "spelling — skipped, no NULL-key segfault, no punned read)");

    /* OUT-OF-DOMAIN values fold into [0, modelOrderSize] through jd2i
     * (the W63 defined-cast law: 1e999 -> inf -> INT_MIN -> 0 here — on
     * main the raw (int)inf was float-cast-overflow UB at the parse) */
    ok(sx.subcell[1][0][0] == 0 && sx.subcell[1][0][1] == 0,
       "inf pair [1e999,1e999] -> {0,0} (jd2i + domain fold)");
    ok(sx.subcell[1][1][0] == 0 && sx.subcell[1][1][1] == 3,
       "negative [-5,3] -> {0,3} (fold to 0)");

    /* absent / non-array rows keep the memset-0 table */
    ok(sx.subcell[2][0][0] == 0 && sx.subcell[2][0][1] == 0 &&
       sx.subcell[2][4][0] == 0 && sx.subcell[2][4][1] == 0,
       "empty row [] -> {0,0} cells");
    ok(sx.subcell[3][0][0] == 0 && sx.subcell[3][0][1] == 0 &&
       sx.subcell[3][2][0] == 0 && sx.subcell[3][2][1] == 0,
       "string row \"garbage\" -> {0,0} cells");
    ok(sx.subcell[4][0][0] == 0 && sx.subcell[4][0][1] == 0,
       "absent row 4 -> {0,0} cells");

    /* THE WRAP WITNESS (defined arithmetic — the unsigned-multiply idiom,
     * the w64-s2/W62-B precedent): 2e9 + 2e9 computed in unsigned then
     * reinterpreted is -294967296, i.e. NEGATIVE — exactly why main's
     * `start + count > modelOrderSize` test went false and the clamp was
     * skipped (the signed sum itself is UB, C11 6.5/5). */
    ok((int)(2000000000u + 2000000000u) == -294967296,
       "wrap witness: 2e9+2e9 == -294967296 (why main's compare failed)");

    /* THE CONSUMER, called directly with the hostile pair — the
     * overflow-safe clamp must stand alone (belt off braces: even a
     * future parse regression cannot reach the loop). modelOrder is a
     * heap alloc of EXACTLY modelOrderSize bytes: under ASAN this is the
     * exact site that crashed on main (sh1_water.c:4725). */
    {
        static Sh1x hx;
        memset(&hx, 0, sizeof(hx));
        hx.modelOrderSize = 4;
        hx.modelOrder = (uint8_t *)calloc(4, 1);   /* the 4-byte heap array */
        hx.subcell[0][0][0] = 2000000000;
        hx.subcell[0][0][1] = 2000000000;
        int r = window_reads(&hx, 0, 0);
        ok(r == 0, "consumer: hostile {2e9,2e9} direct -> 0 reads (no OOB)");
        /* the well-formed verdicts are unchanged from main's arithmetic */
        hx.subcell[0][1][0] = 1; hx.subcell[0][1][1] = 2;
        ok(window_reads(&hx, 0, 1) == 2, "consumer: well-formed {1,2} -> 2 reads");
        hx.subcell[0][2][0] = 3; hx.subcell[0][2][1] = 10;
        ok(window_reads(&hx, 0, 2) == 1, "consumer: {3,10} clamps to 1 read "
           "(identical verdict to main's non-overflow arithmetic)");
        free(hx.modelOrder);
    }
    /* and the parsed hostile doc's own cell through the same law */
    ok(window_reads(&sx, 0, 0) == 0,
       "consumer: parsed hostile cell {4,4} -> 0 reads (start at end)");
    ok(window_reads(&sx, 0, 1) == 2,
       "consumer: parsed well-formed cell {1,2} -> 2 reads");

    sh1x_free(g_sx);
    jfree(j);
    printf(fails ? "W189 SUBCELL: FAIL (%d)\n" : "W189 SUBCELL: ALL PASS\n",
           fails);
    return fails != 0;
}
