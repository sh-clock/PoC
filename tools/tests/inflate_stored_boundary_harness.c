/* inflate_stored_boundary_harness.c — W154 gate harness: #includes the
 * REAL src/sh1_inflate.c verbatim (the lightning_family_test.c pattern)
 * so the shipped decoder runs; exposes the static inflate_zlib through
 * a file-to-file main.
 *
 * Build: cc -O2 -std=c99 -Wall -Wextra -Wno-unused-function \
 *          -Isrc -o /tmp/infstored tools/tests/inflate_stored_boundary_harness.c -lm
 * Run:   /tmp/infstored <in.zlib> <out.bin>   (exit 0 = decode OK)
 *        /tmp/infstored <in.zlib>             (exit 1 = decode rejected)
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

#include "../../src/sh1_inflate.c"

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    FILE *f = fopen(argv[1], "rb");
    if (!f) return 2;
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    fseek(f, 0, SEEK_SET);
    uint8_t *buf = (uint8_t *)malloc((size_t)n);
    if (fread(buf, 1, (size_t)n, f) != (size_t)n) { fclose(f); return 2; }
    fclose(f);
    size_t outN = 0;
    uint8_t *out = inflate_zlib(buf, (size_t)n, &outN);
    free(buf);
    if (!out) return 1;
    if (argc >= 3) {
        FILE *fo = fopen(argv[2], "wb");
        if (!fo) return 2;
        fwrite(out, 1, outN, fo);
        fclose(fo);
    }
    free(out);
    return 0;
}
