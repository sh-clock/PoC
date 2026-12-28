/* w198_inflate_oom_harness.c — the W198-FIX-7 unchecked-allocation gate
 * harness (the W198-C audit's F1; the W189-M pattern).
 *
 * THE BUG (audit W198-C F1, [BUG-oom]): ALL SEVEN allocation sites in
 * src/sh1_inflate.c were unchecked:
 *
 *   sh1_inflate.c :277  inflate_zlib initial malloc(4096)
 *   sh1_inflate.c :154  inflate_codes literal-path grow realloc  (+4096)
 *   sh1_inflate.c :173  inflate_codes match-path grow realloc    (+4096)
 *   sh1_inflate.c :311  inflate_zlib stored-block grow realloc   (x2)
 *   sh1_inflate.c :384  png_decode_impl IDAT concat realloc
 *   sh1_inflate.c :445  png_decode_impl un-filter lines malloc
 *   sh1_inflate.c :509  png_decode_impl RGBA expansion malloc
 *
 * On an injected NULL each was one of two failure classes, both wrong:
 *   - SEGV (the PNG path: 8/8 injected failures crashed; the crash lines
 *     155/180/312/386/456/529 cover every site), or
 *   - the MASKED variant (stored-block-first streams): the very next
 *     grow calls realloc(NULL, bigger) — malloc by another name — and
 *     the decode "succeeds": the old block is ORPHANED (the assignment
 *     s->out = realloc(s->out, ..) destroyed the last pointer to it —
 *     C99 7.20.3.4: a failed realloc leaves the old block allocated),
 *     and when the failed grow happened mid-stream the fresh buffer's
 *     head is UNINITIALIZED heap returned as decoded pixels (observed:
 *     "RAW OK" with a wrong FNV hash).
 * Never a clean refuse: the module's own failure contract (NULL, which
 * the callers sh1_sh1x_ot.c:546/:558 already handle with warn + w/h -1
 * + continue) was unreachable under OOM.
 *
 * THE FIX (the W176 law, the #917/#985 class): every site checked; the
 * reallocs take the temp-pointer form (never assign over the owner —
 * the old block survives a refused grow and the existing cleanup paths
 * free it); the mallocs free what is still owned and return NULL. No
 * behavior change on any success path (the growth arithmetic and the
 * per-doubling realloc sequence are exactly the old ones).
 *
 * THE GATE: drives the REAL src/sh1_inflate.c (unity-included verbatim,
 * no stub, no copy) with a DETERMINISTIC allocator interposer —
 * malloc/realloc/free are #defined to counting twins around the
 * component include, so only sh1_inflate.c's allocations are counted
 * and failable, by call ordinal. The twins also keep a LIVE-SET (every
 * block still owned) — after every decode the live-set must be EMPTY:
 * the deterministic leak detector for the masked variant (LSan alone
 * classifies a stale-pointer orphan "still reachable" and stays silent).
 * Battery, per corpus case (a zlib-crafted mixed-filter RGBA PNG, a
 * stored-block-first PNG, a multi-IDAT PNG, three raw zlib streams —
 * fixed/huffman, all-stored, stored-head+dynamic-tail):
 *   1. the CONTROL decode (no injected failure) succeeds, and its
 *      FNV-1a-64 matches the caller-supplied expected hash (the
 *      python3 oracle over the pre-filter pixels) — the success path
 *      is byte-locked;
 *   2. THE FAILN SWEEP: for EVERY allocation ordinal N of the decode
 *      (K is counted live by the control), the Nth allocation fails ->
 *      the decode must return its documented failure contract (NULL /
 *      probe 0) AND leave the live-set EMPTY (no orphaned block). One
 *      clean refuse per N, no SEGV, no leak, no bogus success;
 *   3. the probe twin png_probe_rgba rides the same law (the W111
 *      blob-dead path's callers read 0 as the identical refuse).
 *
 * CONTROL (pristine main, i.e. WITHOUT the W198 fixes): the same gate
 * FAILS — the first injected failure on the PNG path is an immediate
 * NULL-deref SEGV (the process dies inside the sweep), and on the
 * stored-first cases the masked variant returns SUCCESS with a live-set
 * of 1 (the orphan) — either way nonzero. The recorded full-process
 * LD_PRELOAD matrix (the W198-C method) is in the PR body.
 *
 * usage: compiled + driven by tools/tests/w198_inflate_oom_gate.py
 *        (or standalone:
 *           cc -O1 -std=c99 -Wall -Wextra -Wno-unused-parameter \
 *              -Wno-unused-function -Isrc -o /tmp/w198io \
 *              tools/tests/w198_inflate_oom_harness.c -lm
 *           /tmp/w198io sweep  png  <file.png> [expected_fnv]
 *           /tmp/w198io sweep  raw  <file.zlib> [expected_fnv]
 *           /tmp/w198io sweepprobe  <file.png>
 *           /tmp/w198io decode png  <file.png>   (prints PNG OK w h fnv)
 *           /tmp/w198io decode raw  <file.zlib>  (prints RAW OK n fnv))
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

/* ---- the deterministic allocator interposer (the W189-M pattern) -----
 * Defined BEFORE the component include; the #defines below only rewrite
 * text that comes AFTER them, so the twins' own real malloc/realloc/free
 * calls (and the harness main's) stay the real libc. Only the inflate
 * component's allocations are counted / failable / live-tracked.        */
static int w198_fail_at = 0;     /* 1-based call ordinal; 0 = never fail */
static int w198_ord = 0;

#define W198_LIVE_MAX 256
static void *w198_livep[W198_LIVE_MAX];
static size_t w198_livesz[W198_LIVE_MAX];
static int w198_liven = 0;

static void w198_live_add(void *p, size_t n) {
    if (!p) return;
    if (w198_liven < W198_LIVE_MAX) {
        w198_livep[w198_liven] = p;
        w198_livesz[w198_liven] = n;
        w198_liven++;
    }
}
static void w198_live_del(void *p) {
    if (!p) return;
    for (int i = 0; i < w198_liven; i++)
        if (w198_livep[i] == p) {
            w198_livep[i] = w198_livep[w198_liven - 1];
            w198_livesz[i] = w198_livesz[w198_liven - 1];
            w198_liven--;
            return;
        }
}

static void *w198_malloc(size_t n) {
    w198_ord++;
    if (w198_fail_at && w198_ord == w198_fail_at) return NULL;
    void *p = malloc(n);
    if (p) w198_live_add(p, n);
    return p;
}
static void *w198_realloc(void *p, size_t n) {
    w198_ord++;
    if (w198_fail_at && w198_ord == w198_fail_at) return NULL;
    /* find the tracked entry BEFORE the realloc (p is never touched
     * after it — the -Wuse-after-free law); on success the entry is
     * replaced in place, a previously-untracked block (realloc(NULL,..))
     * is added */
    int idx = -1;
    if (p)
        for (int i = 0; i < w198_liven; i++)
            if (w198_livep[i] == p) { idx = i; break; }
    void *q = realloc(p, n);
    if (q) {
        if (idx >= 0) {
            w198_livep[idx] = q;
            w198_livesz[idx] = n;
        } else {
            w198_live_add(q, n);
        }
    }
    return q;
}
static void w198_free(void *p) {
    w198_live_del(p);
    free(p);
}

#define malloc(n) w198_malloc(n)
#define realloc(p, n) w198_realloc((p), (n))
#define free(p) w198_free(p)
#include "../../src/sh1_inflate.c"
#undef malloc
#undef realloc
#undef free

static int fails = 0;

static void ok(int cond, const char *name) {
    if (!cond) { printf("FAIL: %s\n", name); fails++; }
    else printf("ok: %s\n", name);
}

static unsigned long fnv1a64(const unsigned char *p, size_t n) {
    unsigned long h = 1469598103934665603UL;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 1099511628211UL; }
    return h;
}

/* one decode with the injector armed as the caller set it (the caller
 * owns w198_ord / w198_fail_at / the live-set); returns 1 on success */
static int decode_once(int rawMode, const uint8_t *d, size_t n,
                       unsigned long *fnv, int *w, int *h, size_t *rawN) {
    w198_ord = 0;
    if (rawMode) {
        size_t oN = 0;
        uint8_t *out = inflate_zlib(d, n, &oN);
        if (!out) return 0;
        if (fnv) *fnv = fnv1a64(out, oN);
        if (rawN) *rawN = oN;
        w198_free(out);      /* twin-allocated: untrack + real free */
        return 1;
    }
    int ww = 0, hh = 0;
    uint8_t *rgba = png_decode_rgba(d, n, &ww, &hh);
    if (!rgba) return 0;
    if (fnv) *fnv = fnv1a64(rgba, (size_t)ww * hh * 4);
    if (w) *w = ww;
    if (h) *h = hh;
    w198_free(rgba);        /* twin-allocated: untrack + real free */
    return 1;
}

static uint8_t *load_file(const char *path, size_t *n) {
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END);
    long len = ftell(f);
    fseek(f, 0, SEEK_SET);
    uint8_t *buf = (uint8_t *)malloc((size_t)len);
    if (!buf || fread(buf, 1, (size_t)len, f) != (size_t)len) {
        fclose(f); free(buf); return NULL;
    }
    fclose(f);
    *n = (size_t)len;
    return buf;
}

int main(int argc, char **argv) {
    /* usage:
     *   w198 sweep png <file.png> [expected_fnv]   the decode sweep
     *   w198 sweep raw <file.zlib> [expected_fnv]  the inflate_zlib sweep
     *   w198 sweepprobe <file.png>                 the probe-twin sweep
     *   w198 decode png|raw <file>                 plain decode (no
     *                                              injection) for the
     *                                              GLB-corpus identity
     *                                              leg                          */
    if (argc < 3) { printf("usage: see the harness header\n"); return 2; }
    const char *mode = argv[1];
    int rawMode = 0, probeMode = 0;
    const char *path = NULL;
    const char *fnvArg = NULL;
    if (!strcmp(mode, "sweepprobe")) {
        probeMode = 1;
        path = argv[2];
        fnvArg = argv[3];
    } else if (!strcmp(mode, "sweep") || !strcmp(mode, "decode")) {
        if (argc < 4) { printf("usage: see the harness header\n"); return 2; }
        rawMode = !strcmp(argv[2], "raw");
        path = argv[3];
        fnvArg = argv[4];
    } else {
        printf("bad mode %s\n", mode);
        return 2;
    }
    unsigned long want = 0;
    int haveWant = 0;
    if (fnvArg) { want = strtoul(fnvArg, NULL, 10); haveWant = 1; }

    size_t n = 0;
    uint8_t *d = load_file(path, &n);
    if (!d) { printf("FAIL: cannot read %s\n", path); return 2; }

    if (!strcmp(mode, "decode")) {
        /* the plain decode (no injection) — the corpus identity leg */
        unsigned long f = 0;
        int w = 0, h = 0;
        size_t rN = 0;
        w198_ord = 0; w198_fail_at = 0; w198_liven = 0;
        int good = decode_once(rawMode, d, n, &f, &w, &h, &rN);
        if (!good) printf("%s FAIL\n", rawMode ? "RAW" : "PNG");
        else if (rawMode) printf("RAW OK %zu %lu\n", rN, f);
        else printf("PNG OK %d %d %lu\n", w, h, f);
        int rc = good ? 0 : 1;
        if (good && w198_liven != 0) {   /* control must be leak-free too */
            printf("FAIL: decode leaks %d block(s)\n", w198_liven);
            rc = 1;
        }
        free(d);
        return rc;
    }

    /* ---- 1. the control: no injected failure, must succeed ---------- */
    unsigned long f = 0;
    int w = 0, h = 0;
    size_t rN = 0;
    int good;
    w198_ord = 0; w198_fail_at = 0; w198_liven = 0;
    if (probeMode)
        good = png_probe_rgba(d, n, &w, &h);   /* the probe's own K */
    else
        good = decode_once(rawMode, d, n, &f, &w, &h, &rN);
    ok(good, "control: decode succeeds with no injected failure");
    ok(w198_liven == 0, "control: no leaked blocks");
    if (haveWant && good && !probeMode)
        ok(f == want, "control: FNV matches the python oracle");
    int K = w198_ord;
    ok(K > 0, "control: at least one allocation was made");

    /* ---- 2. the FAILN sweep: every allocation ordinal --------------- */
    for (int i = 1; i <= K; i++) {
        w198_ord = 0;
        w198_fail_at = i;
        w198_liven = 0;
        int res;
        unsigned long f2 = 0;
        int w2 = 0, h2 = 0;
        size_t r2 = 0;
        if (probeMode)
            res = png_probe_rgba(d, n, &w2, &h2);
        else
            res = decode_once(rawMode, d, n, &f2, &w2, &h2, &r2);
        char name[160];
        snprintf(name, sizeof name,
                 "FAILN=%d/%d: clean refuse (failure contract), no crash",
                 i, K);
        ok(!res, name);
        snprintf(name, sizeof name,
                 "FAILN=%d/%d: live-set empty (no orphaned block)", i, K);
        ok(w198_liven == 0, name);
        w198_fail_at = 0;
    }

    printf(fails ? "W198 INFLATE-OOM %s: FAIL (%d)\n"
                 : "W198 INFLATE-OOM %s: ALL PASS (K=%d)\n",
           probeMode ? "PROBE-SWEEP" : "SWEEP", K);
    free(d);
    return fails != 0;
}
