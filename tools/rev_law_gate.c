/*
 * W236 law gate — the C side. Includes src/sh1_reverb.h (transcription
 * copy 1, VERBATIM from swanstation src/core/spu.c:806-951 @ b3ba834) and
 * replays the vectors rev_law_gate.py generates (copy 2 drives the check).
 * Build:  cc -O2 -I../src -o rev_law_gate rev_law_gate.c
 * Run:    ./rev_law_gate vectors.bin out.bin
 * Output: per case, 2*i32 per frame (post-volume L/R) + the FNV-1a of the
 *         final 512K RAM — the exact fields rev_law_gate.py compares.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "sh1_reverb.h"

static Sh1ReverbState g_rev;

static unsigned int fnv1a(const unsigned char *p, size_t n)
{
    unsigned int h = 0x811C9DC5u;
    size_t i;
    for (i = 0; i < n; i++)
        h = (h ^ p[i]) * 0x01000193u;
    return h;
}

int main(int argc, char **argv)
{
    FILE *f;
    unsigned int ncase, i, j, nframes;
    unsigned short rev[32], mbase, vl, vr;

    if (argc < 3) { fprintf(stderr, "usage: %s vectors.bin out.bin\n",
                            argv[0]); return 2; }
    f = fopen(argv[1], "rb");
    if (!f) { perror(argv[1]); return 2; }
    FILE *o = fopen(argv[2], "wb");
    if (!o) { perror(argv[2]); return 2; }

    if (fread(&ncase, 4, 1, f) != 1) return 2;
    fwrite(&ncase, 4, 1, o);
    for (i = 0; i < ncase; i++) {
        int *outs;
        short *ins;
        if (fread(rev, 2, 32, f) != 32) return 2;
        if (fread(&mbase, 2, 1, f) != 1) return 2;
        if (fread(&vl, 2, 1, f) != 1) return 2;
        if (fread(&vr, 2, 1, f) != 1) return 2;
        if (fread(&nframes, 2, 1, f) != 1) return 2;
        ins  = (short *)malloc(sizeof(short) * 2 * nframes);
        outs = (int *)malloc(sizeof(int) * 2 * nframes);
        if (fread(ins, 2, 2 * (size_t)nframes, f) != 2 * nframes) return 2;

        sh1_reverb_arm(&g_rev, rev, mbase);   /* copy 1: the same law */
        sh1_reverb_set_volumes(&g_rev, (short)vl, (short)vr);
        for (j = 0; j < nframes; j++) {
            int lo, ro;
            sh1_reverb_process(&g_rev, ins[2 * j], ins[2 * j + 1],
                               &lo, &ro);
            outs[2 * j] = lo;
            outs[2 * j + 1] = ro;
        }
        fwrite(outs, 4, 2 * (size_t)nframes, o);
        {
            unsigned int h = fnv1a(g_rev.ram, sizeof(g_rev.ram));
            fwrite(&h, 4, 1, o);
        }
        free(ins);
        free(outs);
    }
    fclose(f);
    fclose(o);
    return 0;
}
