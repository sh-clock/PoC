/* w189_alloc_gates_harness.c — the W189-M unchecked-allocation catch-up.
 *
 * THE BUG (audit W189-C8, task W189-F13-B — the W176 alloc-check gaps):
 * five allocation sites in the scene load path had no NULL check:
 *
 *   src/sh1_scene.c :1110  modelOrder calloc     -> written at :1119 loop
 *   src/sh1_scene.c :1125  bufs calloc            -> written at :1139 loop
 *   src/sh1_scene.c :1152  billboards calloc     -> written at :1159 loop
 *   src/sh1_scene.c :1179  subchunkRanges calloc  -> written at :1187 loop
 *   src/sh1_scene.c sb_push_vert/idx/item         -> the grow reallocs:
 *        the old form assigned the realloc result OVER the only live
 *        pointer (losing the old block) and then wrote through NULL.
 *
 * On OOM each was an immediate NULL-deref SEGV. The W176 law (the OOM
 * discipline sh1_json.c's parser and the platform file-IO already
 * follow): refuse with failed=1 / a clean early-return, never deref
 * NULL. The fixes: the four sh1x_load callocs refuse their block
 * (modelOrderSize/nBuffers/nb/ns -> 0 — the write loops skip and the
 * consumers' own gates fold to the draw-nothing verdict); the sb_push
 * family takes a failed flag (the refused push returns before any
 * write, the old pointer survives, every later push no-ops) and
 * scene_load_glb_q refuses the load cleanly.
 *
 * THE GATE: drives the REAL code (unity-included, no stub, no copy) with
 * a DETERMINISTIC allocator interposer — calloc/realloc are #defined to
 * logging twins AFTER the platform/json components are included (their
 * own allocator use stays real), so only src/sh1_scene.c's allocations
 * can be made to fail, by call index. Battery:
 *   1. the four sh1x_load calloc refuses — the Nth calloc fails, the
 *      block refuses cleanly, every later block still parses (the
 *      per-block refuse law), no NULL write;
 *   2. the sb_push family — a failed grow sets failed before any write
 *      (n/in/itn unchanged, the OLD pointer survives the refused grow),
 *      later pushes no-op, the success path is byte-identical (same
 *      growth sequence, same values);
 *   3. the control — no injected failure: everything parses/pushes.
 *
 * usage: compiled + driven by tools/tests/w189_alloc_gates_test.py
 *        (or standalone: cc -I src -o w189ag tools/tests/w189_alloc_gates_harness.c -lm)
 */

#include "sh1_platform.c"
#include "sh1_perf.c"
#include "sh1_json.c"
#include "sh1_inflate.c"
#include "sh1_math.c"

/* ---- the deterministic allocator interposer (W189-M) -----------------
 * Defined AFTER the platform/json components (their calloc/realloc use
 * stays the real libc) and BEFORE sh1_scene.c — only the scene
 * component's allocations are counted/failable. The real libc calls
 * inside the twins are plain calls: the #define below only rewrites
 * text that comes AFTER it.                                                */
static int w189_fail_calloc_at = 0;    /* 1-based call index; 0 = never */
static int w189_calloc_n = 0;
static int w189_fail_realloc = 0;       /* 1 = the NEXT realloc fails   */
static void *w189_calloc(size_t nmemb, size_t size) {
    w189_calloc_n++;
    if (w189_fail_calloc_at && w189_calloc_n == w189_fail_calloc_at)
        return NULL;                    /* the injected OOM              */
    return calloc(nmemb, size);
}
static void *w189_realloc(void *ptr, size_t size) {
    if (w189_fail_realloc) { w189_fail_realloc = 0; return NULL; }
    return realloc(ptr, size);
}
#define calloc(nmemb, size) w189_calloc((nmemb), (size))
#define realloc(ptr, size) w189_realloc((ptr), (size))
#include "sh1_scene.c"
#undef calloc
#undef realloc

/* ---- the LATER-component seams (the dms_dump_harness / w189 stub law) -- */
static void sh1x_mapdata_parse(Sh1x *sx, const JValue *sh) {
    (void)sx; (void)sh;
}
int vcam_zone_from_json(const float sw[4], const float rd[4], const char *flags,
                        const char *area, const char *rd_type, const char *mv_y_type,
                        const char *cam_mv_type, float max_hy, float min_hy, float ofs_hy,
                        const char *lens_flare, float fix_x, float fix_y, int end,
                        VcRoadData *out) {
    (void)sw; (void)rd; (void)flags; (void)area; (void)rd_type; (void)mv_y_type;
    (void)cam_mv_type; (void)max_hy; (void)min_hy; (void)ofs_hy; (void)lens_flare;
    (void)fix_x; (void)fix_y; (void)end; (void)out;
    return 0;
}

static int fails = 0;

static void ok(int cond, const char *name) {
    if (!cond) { printf("FAIL: %s\n", name); fails++; }
    else printf("ok: %s\n", name);
}

/* the doc: modelOrder [1,2,3] + one modelBuffer carrying TWO billboards
 * and TWO subchunkRanges (+ an authored subchunkCount 3 that the clamp
 * law must fold to the parsed ns). The sh1x_load calloc order over this
 * doc is deterministic: #1 modelOrder, #2 bufs, #3 billboards,
 * #4 subchunkRanges (no cameras -> no camZones calloc).                */
static const char *DOC =
    "{\"scene\":0,\"scenes\":[{\"nodes\":[0],\"extras\":{\"SH1X\":{"
    "\"header\":{\"chunkX\":0,\"chunkZ\":0},"
    "\"modelOrder\":[1,2,3],"
    "\"modelBuffers\":[{"
    "\"modelInstanceCount\":4,\"billboardInstanceCount\":2,\"subchunkCount\":3,"
    "\"minX\":-100,\"maxX\":100,\"minZ\":-50,\"maxZ\":50,"
    "\"billboards\":["
    "{\"offset\":[1,2,3],\"idx\":7},{\"offset\":[4,5,6],\"idx\":8}],"
    "\"subchunkRanges\":["
    "{\"minX\":-1,\"maxX\":2,\"minZ\":-3,\"maxZ\":4},"
    "{\"minX\":-5,\"maxX\":6,\"minZ\":-7,\"maxZ\":8}]"
    "}]}}}],\"nodes\":[{}],\"meshes\":[]}";

/* one sh1x_load over the doc with calloc #N injected to fail */
static Sh1x g_sx;
static void load_at(int fail_at) {
    JValue *j = json_parse(DOC, strlen(DOC));
    memset(&g_sx, 0, sizeof(g_sx));
    w189_fail_calloc_at = fail_at;
    w189_calloc_n = 0;
    sh1x_load(&g_sx, j, 1);
    w189_fail_calloc_at = 0;
    jfree(j);
}

int main(void) {
    /* ============ 1. the four sh1x_load calloc refuses ================ */

    /* the CONTROL: no injected failure — everything parses */
    load_at(0);
    ok(g_sx.modelOrderSize == 3 && g_sx.modelOrder[0] == 1 &&
       g_sx.modelOrder[2] == 3 && g_sx.hasExtras == 1 && g_sx.nBuffers == 1,
       "control: modelOrder {1,2,3} + 1 buffer + hasExtras");
    ok(g_sx.bufs[0].billboards && g_sx.bufs[0].billboards[1].off[0] == 4 &&
       g_sx.bufs[0].billboards[1].idx == 8,
       "control: billboards[1] = {4,5,6} idx 8");
    ok(g_sx.bufs[0].subchunkRanges && g_sx.bufs[0].subchunkRanges[1].maxZ == 8,
       "control: subchunkRanges[1].maxZ == 8");
    ok(g_sx.bufs[0].subchunkCount == 2,
       "control: subchunkCount 3 folds to ns 2 (the v24.1 clamp law)");
    sh1x_free(&g_sx);

    /* calloc #1: modelOrder refuses -> the write loop never runs, the
     * modelBuffers block stays out (modelOrderSize 0), hasExtras 0 */
    load_at(1);
    ok(g_sx.modelOrder == NULL && g_sx.modelOrderSize == 0,
       "OOM modelOrder: NULL + size 0 (the write loop refused)");
    ok(g_sx.bufs == NULL && g_sx.hasExtras == 0,
       "OOM modelOrder: bufs block skipped, hasExtras 0 (window dark)");
    sh1x_free(&g_sx);

    /* calloc #2: bufs refuses -> nBuffers 0, no NULL write, hasExtras 0
     * (modelOrder keeps its parsed table — the refuse is per-block) */
    load_at(2);
    ok(g_sx.bufs == NULL && g_sx.nBuffers == 0,
       "OOM bufs: NULL + nBuffers 0 (the write loop refused)");
    ok(g_sx.modelOrderSize == 3 && g_sx.modelOrder[1] == 2 && g_sx.hasExtras == 0,
       "OOM bufs: modelOrder keeps its parsed table, hasExtras 0");
    sh1x_free(&g_sx);

    /* calloc #3: billboards refuse -> nb folds to 0, the k-loop skips;
     * the buffer's OTHER fields + subchunkRanges still parse */
    load_at(3);
    ok(g_sx.bufs != NULL && g_sx.bufs[0].billboards == NULL &&
       g_sx.hasExtras == 1,
       "OOM billboards: NULL table, hasExtras 1 (per-block refuse)");
    ok(g_sx.bufs[0].modelInstanceCount == 4 && g_sx.bufs[0].maxZ == 50,
       "OOM billboards: the buffer's own fields still parsed");
    ok(g_sx.bufs[0].subchunkRanges != NULL &&
       g_sx.bufs[0].subchunkRanges[0].minX == -1,
       "OOM billboards: subchunkRanges still parsed (no cascade)");
    sh1x_free(&g_sx);

    /* calloc #4: subchunkRanges refuse -> ns folds to 0 AND the
     * subchunkCount clamp folds the CONSUMER's loop bound to 0 */
    load_at(4);
    ok(g_sx.bufs != NULL && g_sx.bufs[0].subchunkRanges == NULL,
       "OOM subchunkRanges: NULL table");
    ok(g_sx.bufs[0].subchunkCount == 0,
       "OOM subchunkRanges: subchunkCount folded to 0 (consumer iterates "
       "zero times — the zero-model refuse)");
    ok(g_sx.bufs[0].billboards != NULL && g_sx.bufs[0].billboards[0].off[2] == 3,
       "OOM subchunkRanges: billboards still parsed");
    sh1x_free(&g_sx);

    /* ============ 2. the sb_push family (the grow reallocs) =========== */

    /* vert: the FIRST grow (cap 0 -> 4096*8) refuses — failed set BEFORE
     * any write: v stays NULL, n stays 0, and a later push no-ops */
    {
        SceneBuild b; memset(&b, 0, sizeof(b));
        w189_fail_realloc = 1;
        sb_push_vert(&b, 1, 2, 3, 4, 5, 6, 7, 8);
        ok(b.failed == 1 && b.v == NULL && b.n == 0,
           "sb_push_vert OOM: failed=1, no write (v NULL, n 0)");
        sb_push_vert(&b, 9, 9, 9, 9, 9, 9, 9, 9);
        ok(b.failed == 1 && b.n == 0,
           "sb_push_vert: later pushes no-op after the refuse");
    }
    /* idx: the same law for the index grow (icap 0 -> 8192) */
    {
        SceneBuild b; memset(&b, 0, sizeof(b));
        w189_fail_realloc = 1;
        sb_push_idx(&b, 42u);
        ok(b.failed == 1 && b.i == NULL && b.in == 0,
           "sb_push_idx OOM: failed=1, no write (i NULL, in 0)");
    }
    /* item: the same law for the item grow (itcap 0 -> 128) */
    {
        SceneBuild b; memset(&b, 0, sizeof(b));
        DrawItem it; memset(&it, 0, sizeof(it));
        w189_fail_realloc = 1;
        sb_push_item(&b, it);
        ok(b.failed == 1 && b.it == NULL && b.itn == 0,
           "sb_push_item OOM: failed=1, no write (it NULL, itn 0)");
    }
    /* mid-stream: a refused grow must NOT clobber the live block (the
     * old form assigned the NULL over the only pointer — the block was
     * lost even before the deref crashed) */
    {
        SceneBuild b; memset(&b, 0, sizeof(b));
        float *old = (float *)malloc(8 * sizeof(float));
        b.v = old; b.cap = 8; b.n = 8;
        w189_fail_realloc = 1;
        sb_push_vert(&b, 1, 1, 1, 1, 1, 1, 1, 1);
        ok(b.failed == 1 && b.v == old && b.n == 8,
           "sb_push_vert OOM mid-stream: the old block survives, n frozen");
        old[0] = 1.0f;    /* still writable — the caller may free it */
        free(old);
    }
    /* success: the growth sequence and the pushed bytes are unchanged */
    {
        SceneBuild b; memset(&b, 0, sizeof(b));
        sb_push_vert(&b, 1, 2, 3, 4, 5, 6, 7, 8);
        sb_push_vert(&b, 9, 10, 11, 12, 13, 14, 15, 16);
        sb_push_idx(&b, 7u); sb_push_idx(&b, 123u);
        DrawItem it; memset(&it, 0, sizeof(it)); it.matIdx = 3;
        sb_push_item(&b, it);
        ok(b.failed == 0 && b.cap == 4096 * 8 && b.n == 16 &&
           b.v[0] == 1.0f && b.v[8] == 9.0f && b.v[15] == 16.0f,
           "sb_push success: verts byte-identical (cap/n/values)");
        ok(b.icap == 8192 && b.in == 2 && b.i[0] == 7u && b.i[1] == 123u,
           "sb_push success: indices byte-identical");
        ok(b.itcap == 128 && b.itn == 1 && b.it[0].matIdx == 3,
           "sb_push success: items byte-identical");
        free(b.v); free(b.i); free(b.it);
    }

    printf(fails ? "W189 ALLOCGATES: FAIL (%d)\n" : "W189 ALLOCGATES: ALL PASS\n",
           fails);
    return fails != 0;
}
