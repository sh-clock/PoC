#!/usr/bin/env python3
"""w227_lzc_gte_gate.py — the W227 GTE Lzc law gate.

THE BUG (W227, the randomized fog-chunk audit, W227-B-1): sh1_fog.c's
lzc32 was a plain CLZ while the engine's Lzc (bodyprog_80055028.c:362 —
fog.depthShift = 0x20 - Lzc(nearDist - 1)) is libgte's GTE LZCS/LZCR
WRAPPER (smp_00.o .text+0x1f4, 0x1C bytes: mtc2 $a0,$30 = LZCS; mfc2
$v0,$31 = LZCR) whose count is SIGN-AWARE (swanstation gte.cpp:33-40
CountLeadingBits + :307-311 the LZCS write: a negative input counts
leading ONES; 0 and -1 both return 32). The plain CLZ returns 0 for
EVERY negative bit-pattern, so every nearDist <= 0 got depthShift 32
(C UB at (0x10 << 33)) where the engine has depthShift in [0,31] and
its own negative-temp OOB fill walk. Latent-only (all shipped feeds
positive: the THR static 55296>>4 = 3456, the live path a convex blend
of positive presets) — but the law must be exact. Corroboration: the
engine's own other Lzc sites (combat.c:42-52 consumes LZCR only for
x > 0; world/effects.c:637 passes a NEGATIVE max-min unguarded — the
sign-aware law relied upon).

THIS GATE:
  1. compiles a harness that #includes the REAL src/sh1_fog.c (stdint +
     clampi shim) and asserts lzc32 == the swanstation CountLeadingBits
     reference on the edge table + a 2^20 deterministic LCG sweep;
  2. the THR identity (no shipped-data change): engine_fog_init_from_preset
     -> depthShift 12, fogIntensity 48, fogRamp[108] = 253 (the
     AUDIT.md-documented values);
  3. the latent corner: engine_fog_set_distances(f, -258*16, ...) ->
     nearQ8 -258, depthShift 9 (BASE: 32) — the engine's own
     Lzc(-259) = 23 law;
  4. the JS twin: extracts camtrack.html's lzc32 and runs the same edge
     table under node.

Usage: python3 tools/tests/w227_lzc_gte_gate.py
Exit 0 PASS / 1 FAIL.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))

HARNESS = r"""
#include <stdint.h>
#include <stdio.h>
#include <string.h>
static int clampi(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }
#include "__FOG_SRC__"

/* the GTE reference — swanstation gte.cpp:33-40 CountLeadingBits */
static int gte_count_leading_bits(uint32_t value) {
    if (value & 0x80000000u) value ^= 0xFFFFFFFFu;
    if (value == 0u) return 32;
    int n = 0;
    while (!(value & 0x80000000u)) { value <<= 1; n++; }
    return n;
}

int main(void) {
    int fails = 0;
    static const uint32_t edges[] = {
        0u, 1u, 2u, 3u, 0x7Fu, 0x80u, 0xFFu, 0x100u,
        0x7FFFFFFFu, 0x80000000u, 0x80000001u, 0xFFFFFFFFu,
        0xFFFFFEFEu /* -258 */, 0xFFFFFEFDu /* -259 */,
        0xFFFFFF00u /* -256 */, 0xFFFFFFF0u /* -16 */,
        3455u /* THR nearDist-1 */, 3456u, 29u, 30u, 0x0000FFFFu,
        0x00010000u
    };
    for (unsigned i = 0; i < sizeof(edges)/sizeof(edges[0]); i++) {
        int got = lzc32(edges[i]);
        int want = gte_count_leading_bits(edges[i]);
        if (got != want) {
            printf("FAIL edge lzc32(0x%08X)=%d want %d\n", edges[i], got, want);
            fails++;
        }
    }
    uint32_t x = 0x12345678u;   /* deterministic LCG sweep */
    for (int i = 0; i < (1 << 20); i++) {
        x = x * 1664525u + 1013904223u;
        if (lzc32(x) != gte_count_leading_bits(x)) {
            printf("FAIL sweep 0x%08X: %d vs %d\n", x, lzc32(x),
                   gte_count_leading_bits(x));
            fails++;
            break;
        }
    }
    {   /* the THR identity — no shipped-data change */
        EngineFog f;
        memset(&f, 0, sizeof f);
        engine_fog_init_from_preset(&f, &FOG_PRESET_THR);
        if (f.nearQ8 != 3456 || f.depthShift != 12 ||
            f.fogIntensity != 48 || f.fogRamp[108] != 253) {
            printf("FAIL THR identity near=%d ds=%d inten=%d ramp108=%d "
                   "(want 3456/12/48/253)\n", f.nearQ8, f.depthShift,
                   f.fogIntensity, f.fogRamp[108]);
            fails++;
        }
    }
    {   /* the latent corner — the engine's Lzc(-259) = 23 law */
        EngineFog f;
        memset(&f, 0, sizeof f);
        engine_fog_set_distances(&f, -258 * 16, -258 * 16 + 4096);
        if (f.nearQ8 != -258 || f.farQ8 != -258 + 256 ||
            f.depthShift != 9) {
            printf("FAIL corner near=%d far=%d ds=%d (want -258/-2/9)\n",
                   f.nearQ8, f.farQ8, f.depthShift);
            fails++;
        }
    }
    printf(fails ? "HARNESS FAILS: %d\n" : "harness ok\n", fails);
    return fails ? 1 : 0;
}
"""

JS_CASES = "[[0,32],[1,31],[2,30],[3,30],[0x7FFFFFFF,1],[0x80000000,1]," \
           "[0x80000001,1],[0xFFFFFFFF,32],[0xFFFFFEFE,23],[0xFFFFFEFD,23]," \
           "[0xFFFFFF00,24],[0xFFFFFFF0,28],[3455,20],[3456,20],[29,27]," \
           "[30,27],[0x0000FFFF,16],[0x00010000,15]]"


def main():
    fails = []
    with tempfile.TemporaryDirectory() as td:
        harness_path = os.path.join(td, 'w227_lzc_harness.c')
        with open(harness_path, 'w') as fh:
            fh.write(HARNESS.replace(
                '__FOG_SRC__',
                os.path.join(REPO, 'src', 'sh1_fog.c')))
        bin_path = os.path.join(td, 'w227_lzc_harness')
        cc = os.environ.get('CC', 'cc')
        r = subprocess.run([cc, '-std=c99', '-O1', '-Wno-unused-function',
                            '-o', bin_path, harness_path],
                           capture_output=True, text=True)
        print('  compile rc=%d' % r.returncode +
              ('  ' + r.stderr.strip()[:300] if r.stderr.strip() else ''))
        if r.returncode != 0:
            fails.append('compile')
        else:
            r = subprocess.run([bin_path], capture_output=True, text=True)
            print('  ' + r.stdout.strip().replace('\n', '\n  '))
            if r.returncode != 0:
                fails.append('C harness')

        # the JS twin
        html_path = os.path.join(REPO, 'tools', 'camtrack.html')
        src = open(html_path, encoding='utf-8', errors='replace').read()
        m = re.search(r'function lzc32\(v\) \{.*?\n  \}', src, re.S)
        if not m:
            print('  FAIL js twin: lzc32 not found in camtrack.html')
            fails.append('js extract')
        else:
            js = (m.group(0) +
                  '\nconst cases = %s;\nlet fails = 0;\n'
                  'for (const [v, want] of cases) {\n'
                  '  const got = lzc32(v);\n'
                  '  if (got !== want) { console.log("FAIL js lzc32(" + v + ")=" '
                  '+ got + " want " + want); fails++; }\n'
                  '}\n'
                  'process.exit(fails ? 1 : 0);\n' % JS_CASES)
            r = subprocess.run(['node', '-e', js], capture_output=True,
                               text=True)
            print('  js twin rc=%d' % r.returncode +
                  ('  ' + r.stdout.strip()[:300] if r.stdout.strip() else ''))
            if r.returncode != 0:
                fails.append('js twin')

    print('W227 Lzc gate: ' + ('PASS' if not fails else 'FAIL ' + str(fails)))
    return 0 if not fails else 1


if __name__ == '__main__':
    sys.exit(main())
