/* w189_ot_alloc_gates_harness.c — the W189-M catch-up for the
 * sh1_sh1x_ot.c allocation family (the audit's Task 4-A finding).
 *
 * THE BUG (the W176 OOM law's last unchecked family in this loader):
 * scene_load_glb_q and scene_merge assigned unchecked calloc/realloc
 * results straight over the only live pointer:
 *
 *   src/sh1_sh1x_ot.c :317  mat calloc          -> the :318 loop writes
 *   src/sh1_sh1x_ot.c :503  tex calloc          -> the :539+ writes
 *   src/sh1_sh1x_ot.c :523  imgBlobDead calloc  -> the :532 tri-state
 *   src/sh1_sh1x_ot.c :570  texBlob grow (image loop) -> the loop EXITS
 *          with blobCap updated + s->texBlob NULL -> the memcpy writes
 *          through NULL (old block leaked; a re-iterated grow re-mallocs
 *          a fresh block — the earlier images' bytes LOST)
 *   src/sh1_sh1x_ot.c :591  flat-tex realloc     -> the :622 writes
 *   src/sh1_sh1x_ot.c :613  flat-texel blob grow -> the twin of :570
 *   src/sh1_sh1x_ot.c scene_merge :832/:839/:861/:865/:870/:874 — the six
 *          grow reallocs: NULL clobber + the copy loops write through
 *          it, and the counts bump only at the END, so a mid-merge
 *          refusal left the LIVE room with NULL arrays under the OLD
 *          counts.
 *
 * THE GATE: drives the REAL code (unity-included, no stub, no copy —
 * the w189_alloc_gates_harness.c pattern) with a DETERMINISTIC
 * allocator interposer: calloc/realloc are #defined to counting twins
 * AFTER the platform/json/scene components are included (their own
 * allocator use stays real — jparse/glb_open/sb_push never see the
 * interposer), so only sh1_sh1x_ot.c's textual allocation sites are
 * failable, BY CALL INDEX — which the loader runs in a fixed order
 * (#1 mat, #2 tex, #3 imgBlobDead; then the blob/flat reallocs).
 *
 * Battery (over the real shipped GLBs + the driver-built flat /
 * images-stripped variants that route the loader through the flat-tex
 * paths — the shipped rooms are fully textured, so the driver builds
 * the two corner GLBs with the same json-surgery idiom as
 * chunkstream_ab_test.py):
 *   1. the LOADER SWEEP — every interposed call index, one per load:
 *      calloc #1..#3 and realloc #1..#R (R = the successful control's
 *      own realloc count, discovered first). Every injected failure
 *      must come back as the clean 0-return refuse (never a crash);
 *      the ASan build proves the self-cleaning contract (no leak).
 *   2. the MERGE SWEEP — scene_merge(dst=THR, src=DRU) with the k-th
 *      interposed realloc refused: rc==0, dst's COUNTS unchanged, the
 *      CONTENT unchanged within the counts (the committed reallocs
 *      preserve bytes — realloc's own law), src untouched (the rawTex
 *      ownership never moved). After the last refusal the SAME pair
 *      merges successfully — the LIVE-room-uncorrupted contract.
 *   3. the merge CONTROL — counts land exactly at the sums, the merged
 *      tex offsets rebase exactly, the rawTex ownership moves to dst
 *      (src's hasRawTex count drops to 0).
 *   4. the zero-count corner — a hand-built degenerate src (itemCount
 *      1, every other count 0) merges into a zeroed dst with no
 *      realloc(ptr,0) false-OOM (the guards skip the empty grows).
 *
 * usage: compiled + driven by tools/tests/w189_ot_alloc_gates_test.py
 *        (standalone: cc -I src -o w189ot tools/tests/w189_ot_alloc_gates_harness.c
 *                     && ./w189ot THRF9FD.glb DRU0100.glb [flatvar [nulvar]])
 */
#include "sh1_platform.c"
#include "sh1_perf.c"
#include "sh1_json.c"
#include "sh1_inflate.c"
#include "sh1_math.c"
#include "sh1_scene.c"

/* ---- the deterministic allocator interposer (the W189-M twin) --------
 * AFTER sh1_scene.c (its own calloc/realloc — jparse, glb_open, the
 * sb_push family — stays the real libc), BEFORE sh1_sh1x_ot.c: only
 * this component's allocation text is counted/failable.                    */
static int ot_fail_calloc_at = 0;    /* 1-based call index; 0 = never */
static int ot_calloc_n = 0;
static int ot_fail_realloc_at = 0;   /* 1-based call index; 0 = never */
static int ot_realloc_n = 0;
static void *ot_calloc(size_t nmemb, size_t size) {
    ot_calloc_n++;
    if (ot_fail_calloc_at && ot_calloc_n == ot_fail_calloc_at)
        return NULL;                 /* the injected OOM               */
    return calloc(nmemb, size);
}
static void *ot_realloc(void *ptr, size_t size) {
    ot_realloc_n++;
    if (ot_fail_realloc_at && ot_realloc_n == ot_fail_realloc_at)
        return NULL;                 /* the injected OOM (old block kept)*/
    return realloc(ptr, size);
}
#define calloc(nmemb, size) ot_calloc((nmemb), (size))
#define realloc(ptr, size) ot_realloc((ptr), (size))
/* sh1_audio.c is not in this unity prefix — the loader only calls it
 * on the !quiet path (never taken here); the stub keeps the link
 * honest and must PRECEDE the include (the real TU sees sh1_audio.c's
 * own definition earlier in the unity order; there is no header). */
int sh1_audio_parse(const JValue *json) { (void)json; return 0; }
#include "sh1_sh1x_ot.c"
#undef calloc
#undef realloc

/* ---- the LATER-component seams (the w189_alloc_gates stub law) -------- */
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
/* sh1_raster.c's TEXWINDOW decode — the identity mask pair is a safe
 * stand-in (the loader's twin-compare note only LOGS a disagreement) */
void sh1_gpu_texwindow(uint32_t value, uint8_t *andX, uint8_t *orX,
                       uint8_t *andY, uint8_t *orY) {
    (void)value; *andX = 255; *orX = 0; *andY = 255; *orY = 0;
}
/* sh1_render.c (the W88 bind-cache reset — a no-op for the harness) */
static void sh1x_anims_bind_scene_reset(void) {}

static int fails = 0;

static void ok(int cond, const char *name) {
    if (!cond) { printf("FAIL: %s\n", name); fails++; }
    else printf("ok: %s\n", name);
}

/* one quiet load with the injected failure; the counters are reset by
 * the loader's own fixed order (#1 mat, #2 tex, #3 imgBlobDead). */
static Scene g_sc;
static int load_at(const char *glb, int fail_calloc, int fail_realloc) {
    memset(&g_sc, 0, sizeof(g_sc));
    ot_fail_calloc_at = fail_calloc;
    ot_fail_realloc_at = fail_realloc;
    ot_calloc_n = 0;
    ot_realloc_n = 0;
    int rc = scene_load_glb_q(&g_sc, glb, 1);
    ot_fail_calloc_at = 0;
    ot_fail_realloc_at = 0;
    return rc;
}

/* ---- the dst/src logical-state snapshot (the merge contract's own) --- */
typedef struct {
    int texCount, matCount, vertCount, idxCount, itemCount;
    size_t texBlobSize;
    int tex0w, tex0off, mat0tex, item0mat, item0vbase, idx0;
    float vert0, vert8;
    int blob0, blobLast;
    float diag;
} MergeSnap;

static void snap(const Scene *s, MergeSnap *o) {
    o->texCount = s->texCount;   o->matCount = s->matCount;
    o->vertCount = s->vertCount; o->idxCount = s->idxCount;
    o->itemCount = s->itemCount; o->texBlobSize = s->texBlobSize;
    o->tex0w = s->texCount ? s->tex[0].w : -1;
    o->tex0off = s->texCount ? (int)s->tex[0].off : -1;
    o->mat0tex = s->matCount ? s->mat[0].texIdx : -1;
    o->item0mat = s->itemCount ? s->item[0].matIdx : -1;
    o->item0vbase = s->itemCount ? s->item[0].vbase : -1;
    o->idx0 = s->idxCount ? (int)s->idxs[0] : -1;
    o->vert0 = s->vertCount ? s->verts[0] : -1e30f;
    o->vert8 = s->vertCount > 1 ? s->verts[8] : -1e30f;
    o->blob0 = s->texBlobSize ? s->texBlob[0] : -1;
    o->blobLast = s->texBlobSize ? s->texBlob[s->texBlobSize - 1] : -1;
    o->diag = s->bounds.diag;
}

static int snap_eq(const MergeSnap *a, const MergeSnap *b) {
    return a->texCount == b->texCount && a->matCount == b->matCount &&
           a->vertCount == b->vertCount && a->idxCount == b->idxCount &&
           a->itemCount == b->itemCount && a->texBlobSize == b->texBlobSize &&
           a->tex0w == b->tex0w && a->tex0off == b->tex0off &&
           a->mat0tex == b->mat0tex && a->item0mat == b->item0mat &&
           a->item0vbase == b->item0vbase && a->idx0 == b->idx0 &&
           a->vert0 == b->vert0 && a->vert8 == b->vert8 &&
           a->blob0 == b->blob0 && a->blobLast == b->blobLast &&
           a->diag == b->diag;
}

static int count_rawtex(const Scene *s) {
    int n = 0;
    for (int i = 0; i < s->matCount; i++)
        if (s->mat[i].hasRawTex) n++;
    return n;
}

/* one fresh dst+src pair loaded from the two GLBs, merged under the
 * injected realloc failure; asserts the full refusal contract, then
 * frees both (the ASan build's leak check is the contract's backstop). */
static void merge_case(const char *glbDst, const char *glbSrc,
                       int fail_realloc, int retry_after, const char *label) {
    Scene dst, src, keep;
    int rc = load_at(glbDst, 0, 0);
    if (rc != 1) { printf("FAIL: %s: dst load rc=%d\n", label, rc); fails++; return; }
    dst = g_sc;
    rc = load_at(glbSrc, 0, 0);
    if (rc != 1) { printf("FAIL: %s: src load rc=%d\n", label, rc); fails++; return; }
    src = g_sc;
    keep = src;                     /* the untouched-src reference copy  */
    int srcRaw0 = count_rawtex(&src);
    MergeSnap before, after;
    snap(&dst, &before);

    ot_realloc_n = 0;
    ot_fail_realloc_at = fail_realloc;
    int mrc = scene_merge(&dst, &src);
    ot_fail_realloc_at = 0;

    char nm[256];
    snprintf(nm, sizeof(nm), "%s: merge rc==0 (refuse-not-crash)", label);
    ok(mrc == 0, nm);
    snap(&dst, &after);
    snprintf(nm, sizeof(nm), "%s: dst counts + content unchanged", label);
    ok(snap_eq(&before, &after), nm);
    snprintf(nm, sizeof(nm), "%s: src untouched (counts + rawTex owned)", label);
    ok(src.itemCount == keep.itemCount && src.texCount == keep.texCount &&
       src.matCount == keep.matCount && src.texBlobSize == keep.texBlobSize &&
       count_rawtex(&src) == srcRaw0, nm);

    if (retry_after) {
        /* the LIVE-ROOM-UNCORRUPTED proof: after the refused merge the
         * SAME pair merges cleanly and the counts land at the sums */
        mrc = scene_merge(&dst, &src);
        snprintf(nm, sizeof(nm), "%s: the post-refuse retry merges (rc==1)", label);
        ok(mrc == 1, nm);
        snprintf(nm, sizeof(nm), "%s: retry counts land at the sums", label);
        ok(dst.texCount == before.texCount + keep.texCount &&
           dst.matCount == before.matCount + keep.matCount &&
           dst.itemCount == before.itemCount + keep.itemCount &&
           dst.vertCount == before.vertCount + keep.vertCount, nm);
    }
    scene_free(&dst);
    scene_free(&src);
}

/* ============ 1. the loader batteries ================================
 * One battery per GLB: the control discovers the interposed calloc/
 * realloc counts, then every index is injected once. The calloc order
 * inside scene_load_glb_q is FIXED: #1 the mat array, then the rawTex
 * clut callocs (the CHECKED graceful-fallback sites — a refused clut
 * keeps the load alive, the material falls back to RGBA8), then the
 * tex array and imgBlobDead LAST (the unchecked trio: #1, #C-1, #C
 * must REFUSE). Every interposed realloc is an unchecked grow (the
 * blob/flat family) — each must refuse.                                   */
static void loader_battery(const char *glb, const char *label) {
    char nm[112];
    int rc = load_at(glb, 0, 0);
    snprintf(nm, sizeof(nm), "%s control: loads (rc 1, items>0)", label);
    ok(rc == 1 && g_sc.itemCount > 0 && g_sc.texCount >= 1 &&
       g_sc.matCount >= 1, nm);
    int C = ot_calloc_n, R = ot_realloc_n;
    printf("# %s: %d interposed calloc(s), %d realloc(s) in a clean load "
           "(items=%d tex=%d mat=%d rawTex=%d)\n", label, C, R,
           g_sc.itemCount, g_sc.texCount, g_sc.matCount,
           count_rawtex(&g_sc));
    scene_free(&g_sc);

    for (int n = 1; n <= C; n++) {
        rc = load_at(glb, n, 0);
        /* the unchecked trio (mat #1, tex #C-1, imgBlobDead #C) must
         * REFUSE; the clut callocs in between are the CHECKED sites —
         * the W103 graceful RGBA8 fallback keeps the load alive (the
         * interposer control: a refused CHECKED site must not trip
         * the refuse) */
        int want_refuse = (n == 1 || n >= C - 1);
        snprintf(nm, sizeof(nm), "%s calloc#%d (%s) OOM: %s",
                 label, n, want_refuse ? "unchecked" : "clut, checked",
                 want_refuse ? "the clean refuse" : "rc 1 fallback");
        ok(rc == (want_refuse ? 0 : 1), nm);
        if (rc == 1)
            scene_free(&g_sc);   /* the fallback keeps a live scene */
    }
    for (int k = 1; k <= R; k++) {
        rc = load_at(glb, 0, k);
        snprintf(nm, sizeof(nm), "%s realloc#%d OOM: the clean refuse",
                 label, k);
        ok(rc == 0, nm);
    }
}

/* ============ 2. the merge battery ====================================
 * The control merge discovers the merge's own interposed realloc count
 * K (the six pre-flight grows, minus the count-gated skips) and proves
 * the merged content; the sweep then refuses each grow in turn.      */
static void merge_battery(const char *glbDst, const char *glbSrc,
                          const char *label) {
    Scene dst, src;
    int rc = load_at(glbDst, 0, 0);
    if (rc != 1) { printf("FAIL: %s: dst load\n", label); fails++; return; }
    dst = g_sc;
    rc = load_at(glbSrc, 0, 0);
    if (rc != 1) { printf("FAIL: %s: src load\n", label); fails++; return; }
    src = g_sc;

    int texOff = dst.texCount, matOff = dst.matCount;
    int vertOff = dst.vertCount;
    size_t blobOff = dst.texBlobSize;
    int dItem = dst.itemCount;
    int dRaw0 = count_rawtex(&dst), srcRaw0 = count_rawtex(&src);
    int sTexN = src.texCount, sMatN = src.matCount;
    int sVertN = src.vertCount, sIdxN = src.idxCount, sItem = src.itemCount;
    size_t sBlobN = src.texBlobSize;
    int sTex0w = src.texCount ? src.tex[0].w : -1;
    int sTex0off = src.texCount ? (int)src.tex[0].off : -1;
    int sItem0mat = src.itemCount ? src.item[0].matIdx : -1;
    int sItem0vbase = src.itemCount ? src.item[0].vbase : -1;
    MergeSnap dBefore;
    snap(&dst, &dBefore);

    ot_realloc_n = 0;
    int mrc = scene_merge(&dst, &src);
    int K = ot_realloc_n;            /* the sweep bound */
    printf("# %s control: %d interposed realloc(s), rc=%d "
           "(src texBlobSize=%d)\n", label, K, mrc, (int)sBlobN);
    ok(mrc == 1, "merge control: rc==1");
    ok(dst.texCount == dBefore.texCount + sTexN &&
       dst.matCount == dBefore.matCount + sMatN &&
       dst.vertCount == dBefore.vertCount + sVertN &&
       dst.idxCount == dBefore.idxCount + sIdxN &&
       dst.itemCount == dBefore.itemCount + sItem &&
       dst.texBlobSize == dBefore.texBlobSize + sBlobN,
       "merge control: every count lands at the sum");
    ok(dst.itemCount > 0 && dItem < dst.itemCount &&
       dst.item[dItem].vbase == sItem0vbase + vertOff &&
       dst.item[dItem].matIdx == (sItem0mat >= 0 ? sItem0mat + matOff
                                                : -1),
       "merge control: the first merged item rebases "
       "(vbase += vertOff; the -1 sentinel survives)");
    ok(sTexN == 0 || sTex0w <= 0 ||
       (int)dst.tex[texOff].off == sTex0off + (int)blobOff,
       "merge control: the first merged tex off rebases by blobOff");
    ok(count_rawtex(&dst) == dRaw0 + srcRaw0,
       "merge control: the rawTex ownership moved to dst");
    scene_free(&dst);               /* src freed by the merge itself */

    for (int k = 1; k <= K; k++) {
        char lab[96];
        snprintf(lab, sizeof(lab), "%s realloc#%d OOM", label, k);
        merge_case(glbDst, glbSrc, k, k == K, lab);
    }
}

int main(int argc, char **argv) {
    const char *thr = argc > 1 ? argv[1] : "THRF9FD.glb";
    const char *dru = argc > 2 ? argv[2] : "DRU0100.glb";
    /* the driver-built corner GLBs: [3] = one-flat-material THR (the
     * flat-tex realloc), [4] = images-stripped all-flat THR (the
     * flat-texel blob grow from a NULL blob) */
    const char *flat = argc > 3 ? argv[3] : NULL;
    const char *nul  = argc > 4 ? argv[4] : NULL;

    /* ============ 1. the loader sweep ================================ */
    loader_battery(thr, "THR");
    if (flat) loader_battery(flat, "flat variant");
    if (nul) {
        loader_battery(nul, "no-image variant");
        /* the no-image variant's whole point: the flat blob grow from
         * a NULL blob must be among the swept reallocs (R >= 2: the
         * flat tex grow + the blob grow) */
        int rc = load_at(nul, 0, 0);
        if (rc == 1) {
            int R = ot_realloc_n;
            char nm[96];
            snprintf(nm, sizeof(nm),
                     "no-image variant: the flat-texel blob grow "
                     "actually runs (R=%d >= 2)", R);
            ok(R >= 2, nm);
            scene_free(&g_sc);
        }
    }

    /* ============ 2. the merge sweeps ================================ */
    merge_battery(thr, dru, "merge THR+DRU");  /* DRU's blob is empty */
    merge_battery(thr, thr, "merge THR+THR");  /* THR's blob is not  */

    /* ============ 3. the zero-count corner =========================== */
    {
        Scene dz, sz;
        memset(&dz, 0, sizeof(dz));
        memset(&sz, 0, sizeof(sz));
        DrawItem *it = (DrawItem *)malloc(sizeof(DrawItem));
        memset(it, 0, sizeof(DrawItem));
        it->matIdx = -1;
        sz.item = it; sz.itemCount = 1;   /* everything else 0 / NULL */
        ot_realloc_n = 0;
        int mrc = scene_merge(&dz, &sz);
        ok(mrc == 1, "zero-corner: rc==1 (no realloc(ptr,0) false-OOM)");
        ok(ot_realloc_n == 1,
           "zero-corner: exactly ONE grow (item) — the empty ones skip");
        ok(dz.itemCount == 1 && dz.item[0].matIdx == -1,
           "zero-corner: the -1 matIdx sentinel survives the merge");
        scene_free(&dz);           /* the merge's scene_free(src) freed sz's */
    }

    printf(fails ? "W189 OT ALLOCGATES: FAIL (%d)\n"
                 : "W189 OT ALLOCGATES: ALL PASS\n", fails);
    return fails != 0;
}

