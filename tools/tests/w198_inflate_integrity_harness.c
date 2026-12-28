/* w198_inflate_integrity_harness.c — the W198-I integrity gate harness:
 * #includes the REAL src/sh1_inflate.c verbatim (the
 * inflate_stored_boundary_harness.c pattern) so the shipped decoder runs;
 * drives png_decode_rgba / png_probe_rgba / inflate_zlib over a file and
 * reports the outcome for the fixture battery in
 * tools/tests/w198_inflate_integrity_gate.py:
 *   "PNG OK w h fnv"  / "PNG FAIL"     (png mode)
 *   "RAW OK n fnv"    / "RAW FAIL"     (raw mode)
 *   "PROBE OK w h"    / "PROBE FAIL"   (probe mode)
 * exit 0 = accepted, 1 = rejected (one clean failure), 2 = I/O error.
 *
 * Build: cc -O2 -std=c99 -Wall -Wextra -Wno-unused-function \
 *          -Isrc -o /tmp/w198ii tools/tests/w198_inflate_integrity_harness.c -lm
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

#include "../../src/sh1_inflate.c"

static unsigned long fnv1a64(const unsigned char *p, size_t n) {
    unsigned long h = 1469598103934665603UL;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 1099511628211UL; }
    return h;
}

int main(int argc, char **argv) {
    if (argc < 3) return 2;
    FILE *f = fopen(argv[2], "rb");
    if (!f) return 2;
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    fseek(f, 0, SEEK_SET);
    uint8_t *buf = (uint8_t *)malloc((size_t)n);
    if (!buf || fread(buf, 1, (size_t)n, f) != (size_t)n) {
        fclose(f); free(buf); return 2;
    }
    fclose(f);
    if (!strcmp(argv[1], "raw")) {
        size_t outN = 0;
        uint8_t *out = inflate_zlib(buf, (size_t)n, &outN);
        free(buf);
        if (!out) { printf("RAW FAIL\n"); return 1; }
        printf("RAW OK %zu %lu\n", outN, fnv1a64(out, outN));
        free(out);
        return 0;
    }
    if (!strcmp(argv[1], "probe")) {
        int w = 0, h = 0;
        int ok = png_probe_rgba(buf, (size_t)n, &w, &h);
        free(buf);
        if (!ok) { printf("PROBE FAIL\n"); return 1; }
        printf("PROBE OK %d %d\n", w, h);
        return 0;
    }
    int w = 0, h = 0;
    uint8_t *rgba = png_decode_rgba(buf, (size_t)n, &w, &h);
    free(buf);
    if (!rgba) { printf("PNG FAIL\n"); return 1; }
    printf("PNG OK %d %d %lu\n", w, h, fnv1a64(rgba, (size_t)w * h * 4));
    free(rgba);
    return 0;
}
