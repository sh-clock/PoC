#!/usr/bin/env bash
# w110_backslash_battery.sh — the RUN_CUTSCENES.bat Windows-path simulation
# battery (W110, the "RUN_CUTSCENES.bat fails instantly" audit).
#
# wine/cmd.exe are unavailable on this box, so the Windows run is simulated
# in three layers, each closing a gap a plain POSIX test leaves open:
#
#   A. THE SPLIT-IDIOM UNIT PROBES — the exact both-separator idiom from
#      the six split sites the RUN_CUTSCENES.bat flow routes through
#      (sh1_dms.c:626 the DMS driver attach, sh1_main.c:289 sh1_cutscene_
#      dir_of, sh1_main.c:415 the FONT16 dmsDir, sh1_camdat.c:596 the
#      camdat file base, sh1_anm.c:1555 the chara-ANM dir,
#      sh1_playback_selfview.c:255 the map-ANM dir) is compiled with the
#      `#ifdef _WIN32` companion branch FORCED ACTIVE (the W110_TEST_SPLIT
#      define widens the guard — the code itself is the verbatim idiom), so
#      POSIX exercises exactly the parse a x86_64-windows-gnu build does.
#      Feeds the Windows argv forms the bat actually passes
#      (input\anim\OPEN.DMS, .\input\..., C:\dir\f, mixed separators, bare
#      names) and asserts the split results.
#
#   B. THE ENGINE REFUSAL PROBES — ./fog_poc given the backslash argv forms
#      that DO NOT exist as POSIX files must refuse CLEANLY (rc 1, no
#      signal): the Windows fopen treats '\' as a separator and opens them,
#      POSIX does not — these probes pin the no-crash contract on the
#      divergence point itself.
#
#   C. THE STAGED-ZIP ROW BATTERY (optional: W110_STAGING=<the unzipped
#      package root>) — every CUTSCENE_MAP row booted exactly as the
#      launcher's :run does (`--glb input/ROOM.glb --cutscene-mode NAME
#      --input input --shot t=4`, the POSIX forward-slash form of the bat's
#      `--glb "input\ROOM.glb" ...`); a row whose room GLB is absent from
#      the package is SKIPPED (the launcher's degradation contract — the
#      W110 empty-room fix) and counted, never booted. FAILs if any
#      staged row refuses to boot.
#
# Usage: bash tools/tests/w110_backslash_battery.sh [W110_STAGING=<dir>]
# (from the repo root; part C only runs when W110_STAGING names a staged
# package with cutscene_map.txt + fog_poc inside).
set -u
cd "$(dirname "$0")/../.."   # the repo root

fails=0; passes=0
ok()   { passes=$((passes+1)); printf '  [PASS] %s\n' "$1"; }
bad()  { fails=$((fails+1));  printf '  [FAIL] %s\n' "$1"; }

# ---------------------------------------------------------------- A: idiom --
echo "== A: the both-separator split idiom (the Windows branch forced) =="
cat > /tmp/w110_split_probe.c <<'CEOF'
/* the VERBATIM idiom from the six RUN_CUTSCENES-flow split sites; the guard
 * is widened from `#ifdef _WIN32` to `#if defined(_WIN32) ||
 * defined(W110_TEST_SPLIT)` so this POSIX compile activates exactly the
 * code a Windows build compiles. No other change. */
#include <stdio.h>
#include <string.h>

/* sh1_dms.c:626-637 — the DMS driver attach base (path -> "OPEN") */
static void dms_base(const char *path, char *base, size_t cap) {
    const char *slash = strrchr(path, '/');
#if defined(_WIN32) || defined(W110_TEST_SPLIT)
    { const char *bs = strrchr(path, '\\'); if (bs && (!slash || bs > slash)) slash = bs; }
#endif
    const char *b = slash ? slash + 1 : path;
    size_t n = 0;
    while (b[n] && b[n] != '.' && n < cap - 1) { base[n] = b[n]; n++; }
    base[n] = 0;
    /* the table lookup is upper-cased like sh1_dms.c:635 */
    for (n = 0; base[n]; n++)
        if (base[n] >= 'a' && base[n] <= 'z') base[n] -= 'a' - 'A';
}
/* sh1_main.c:287-294 / :413-420 / sh1_anm.c:1553-1559 /
 * sh1_playback_selfview.c:253-260 — the dir-of form (writes into a copy) */
static void dir_of(char *out, size_t cap) {
    (void)cap;
    char *slash = strrchr(out, '/');
#if defined(_WIN32) || defined(W110_TEST_SPLIT)
    { char *bs = strrchr(out, '\\'); if (bs && (!slash || bs > slash)) slash = bs; }
#endif
    if (slash) *slash = 0;
    else snprintf(out, 512, ".");
}
/* sh1_camdat.c:596-601 — the camdat file base (const view) */
static const char *file_base(const char *f) {
    const char *fb = strrchr(f, '/');
#if defined(_WIN32) || defined(W110_TEST_SPLIT)
    { const char *bs = strrchr(f, '\\'); if (bs && (!fb || bs > fb)) fb = bs; }
#endif
    if (!fb) fb = f; else fb++;
    return fb;
}
static int eq(const char *got, const char *want) { return !strcmp(got, want); }
int main(void) {
    int bad = 0;
    char b[64];
    struct { const char *in, *want; } rows[] = {
        { "input\\anim\\OPEN.DMS",       "OPEN" },
        { "input/anim/OPEN.DMS",         "OPEN" },
        { ".\\input\\anim\\OPEN.DMS",    "OPEN" },
        { "input\\anim/CAFE2.DMS",       "CAFE2" },
        { "input\\anim/RSU.DMS",         "RSU"  },
        { "C:\\sh1x\\ANIM\\CAFE2.DMS",   "CAFE2" },
        { "input\\anim/OPEN.DMS",        "OPEN" },   /* mixed: last sep wins */
        { "input/anim\\OPEN.DMS",        "OPEN" },
        { "OPEN.DMS",                    "OPEN" },
        { "open.dms",                    "OPEN" },
    };
    for (unsigned i = 0; i < sizeof rows / sizeof rows[0]; i++) {
        dms_base(rows[i].in, b, sizeof b);
        if (!eq(b, rows[i].want)) {
            printf("  dms_base(%s) -> %s (want %s)\n", rows[i].in, b, rows[i].want);
            bad++;
        }
    }
    struct { const char *in, *want; } dirs[] = {
        { "input\\THRFF03.glb",   "input" },
        { "input\\APU0002.glb",   "input" },
        { ".\\input\\X.glb",      ".\\input" },
        { "C:\\dir\\f.glb",       "C:\\dir" },
        { "input\\anim\\OPEN.DMS", "input\\anim" },
        { "input/anim/OPEN.DMS",  "input/anim" },
        { "THRFF03.glb",          "." },
    };
    for (unsigned i = 0; i < sizeof dirs / sizeof dirs[0]; i++) {
        char d[512];
        snprintf(d, sizeof d, "%s", dirs[i].in);
        dir_of(d, sizeof d);
        if (!eq(d, dirs[i].want)) {
            printf("  dir_of(%s) -> %s (want %s)\n", dirs[i].in, d, dirs[i].want);
            bad++;
        }
    }
    struct { const char *in, *want; } fbs[] = {
        { "models\\THRF9FD.glb",   "THRF9FD.glb" },
        { "models/THRF9FD.glb",    "THRF9FD.glb" },
        { "THRF9FD.glb",           "THRF9FD.glb" },
        { "C:\\x\\HP0003.glb",     "HP0003.glb" },
    };
    for (unsigned i = 0; i < sizeof fbs / sizeof fbs[0]; i++) {
        if (!eq(file_base(fbs[i].in), fbs[i].want)) {
            printf("  file_base(%s) -> %s (want %s)\n",
                   fbs[i].in, file_base(fbs[i].in), fbs[i].want);
            bad++;
        }
    }
    if (bad) { printf("  %d row(s) BAD\n", bad); return 1; }
    printf("  all split rows OK (dms_base/dir_of/file_base)\n");
    return 0;
}
CEOF
if cc -O1 -std=c99 -Wall -DW110_TEST_SPLIT -o /tmp/w110_split_probe \
       /tmp/w110_split_probe.c 2>/tmp/w110_cc.log && /tmp/w110_split_probe; then
    ok "A: the Windows-branch split idiom handles every backslash form"
else
    bad "A: the split idiom (compile/run — see /tmp/w110_cc.log)"
fi

# ------------------------------------------------------------- B: refusal --
echo "== B: the engine refuses backslash argv forms cleanly (POSIX divergence point) =="
FOGPOC="${W110_BIN:-./fog_poc}"   # W110_BIN: the binary under test (a
                                   # clean-room build of the branch under
                                   # audit, immune to co-resident edits)
if [ -x "$FOGPOC" ]; then
    "$FOGPOC" --glb 'input\THRFF03.glb' --cutscene-mode OPEN --input input \
        >/tmp/w110_b1.log 2>&1
    rc=$?
    if [ $rc -eq 1 ] && ! grep -q "Segmentation\|Aborted" /tmp/w110_b1.log; then
        ok "B1: --glb input\\THRFF03.glb -> clean refusal (rc=1), no crash"
    else
        bad "B1: --glb input\\THRFF03.glb -> rc=$rc (want 1, no signal)"
    fi
    "$FOGPOC" --glb glbs_all/THRFF03.glb --cutscene 'input\anim\OPEN.DMS' \
        --input input >/tmp/w110_b2.log 2>&1
    rc=$?
    if [ $rc -eq 1 ] && ! grep -q "Segmentation\|Aborted" /tmp/w110_b2.log; then
        ok "B2: --cutscene input\\anim\\OPEN.DMS -> clean refusal (rc=1), no crash"
    else
        bad "B2: --cutscene input\\anim\\OPEN.DMS -> rc=$rc (want 1, no signal)"
    fi
else
    echo "  (skipped: no ./fog_poc — build it or pass W110_BIN=<the binary>)"
fi

# ------------------------------------------------------ C: the row battery --
if [ -n "${W110_STAGING:-}" ] && [ -d "$W110_STAGING" ]; then
    echo "== C: the staged-zip row battery ($W110_STAGING) =="
    stage="$W110_STAGING"
    if [ ! -f "$stage/cutscene_map.txt" ] || [ ! -x "$stage/fog_poc" ]; then
        bad "C: $stage lacks cutscene_map.txt/fog_poc (not a staged package?)"
    else
        booted=0; skipped=0
        while read -r dms room; do
            [ -n "$dms" ] || continue
            if [ ! -f "$stage/input/$room.glb" ]; then
                skipped=$((skipped+1))
                echo "  (skip) $dms — room GLB not in the package ($room), the launcher contract"
                continue
            fi
            out="/tmp/w110_row_$dms.png"; rm -f "$out"
            ( cd "$stage" && ./fog_poc --glb "input/$room.glb" \
                --cutscene-mode "$dms" --input input \
                --shot t=4,file="$out" ) >/tmp/w110_row_$dms.log 2>&1
            if [ $? -eq 0 ] && [ -s "$out" ]; then
                booted=$((booted+1))
            else
                bad "C: $dms on $room refused to boot (see /tmp/w110_row_$dms.log)"
            fi
        done < "$stage/cutscene_map.txt"
        ok "C: $booted staged row(s) booted rc=0 + PNG; $skipped degraded to the launcher skip contract"
    fi
else
    echo "== C: skipped (set W110_STAGING=<the unzipped package root> to run) =="
fi

echo "w110_backslash_battery: PASS=$passes FAIL=$fails"
[ $fails -eq 0 ]
