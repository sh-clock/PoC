#!/usr/bin/env python3
"""eng_cadence_profile.py — the S1 ground-truth generator: the per-driver
(and per-step) vblank cadence of every cutscene, measured on the ORIGINAL
code with the cutscene-emulator harness in its load-following mode.

The engine's frame law (game_main.c:127-136/:282-295): one MainLoop
iteration per presented frame, g_DeltaTime = Q12_MULT(MIN(vCount, 1052),
1063) >> 12 — vCount = the ACTUAL hblanks the last frame took (capped at
V_BLANKS_MAX=4). The cutscene state's present waits ONE vblank minimum
(the MainLoop VSync wait), so the cadence follows the GPU/CPU load: a
2-vblank frame renders at 30 Hz with dt = Q12(136), a 3-vblank frame at
20 Hz with dt = Q12(204) — the engine's OWN dt ladder.

usage: python3 eng_cadence_profile.py [ENG_OUT_DIR] [--census]
       ENG_OUT_DIR  the all.py battery logs (E_VB=0 — the load-following
                    mode; the harness README's "lets the original take
                    the time it needs"). Default /var/tmp/eng_out.
       --census     print the driver-mean table instead of the JSON.
exit:  the profile JSON on stdout.

The battery (the harnesses repo, cutscene-emulator):
  export SH1_DECOMP=... RIP=... EMU=... SEM=<PoC>/tools/driver_semantics.json
  E_VB=0 TICKS=15000 python3 all.py OUTDIR
"""
import json, os, sys
from collections import defaultdict


def profile(out_dir):
    prof = {}
    for f in sorted(os.listdir(out_dir)):
        if not f.endswith(".txt"):
            continue
        name = f[:-4]
        step_sum = defaultdict(float)
        step_n = defaultdict(int)
        drv_sum = drv_n = 0.0
        cur_step = None
        for line in open(os.path.join(out_dir, f)):
            if line.startswith("T "):
                cur_step = int(line.split()[2])
            elif line.startswith("C "):
                fl = line.split()
                try:
                    vb = int(fl[14])          # the C line's V field
                except (ValueError, IndexError):
                    continue
                if vb > 30:
                    continue   # the boot-tick accumulator artifact
                if cur_step is None:
                    continue
                step_sum[cur_step] += vb
                step_n[cur_step] += 1
                drv_sum += vb
                drv_n += 1
        if drv_n:
            prof[name] = {
                "meanVB": round(drv_sum / drv_n, 3),
                "ticks": int(drv_n),
                "steps": {str(s): round(step_sum[s] / step_n[s], 3)
                          for s in sorted(step_sum)},
            }
    return prof


def main():
    census = "--census" in sys.argv
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out = args[0] if args else "/var/tmp/eng_out"
    prof = profile(out)
    if census:
        rows = sorted(prof.items(), key=lambda kv: -kv[1]["meanVB"])
        print("%-18s %6s %6s" % ("driver", "meanVB", "ticks"))
        for name, e in rows:
            print("%-18s %6.2f %6d" % (name, e["meanVB"], e["ticks"]))
        exact2 = sum(1 for _, e in prof.items() if e["meanVB"] == 2.0)
        near2 = sum(1 for _, e in prof.items()
                    if 1.75 <= e["meanVB"] <= 2.25)
        print("\n%d drivers: %d at exactly 2.00, %d in [1.75,2.25], "
              "%d above, %d below" % (len(prof), exact2, near2,
              sum(1 for _, e in prof.items() if e["meanVB"] > 2.25),
              sum(1 for _, e in prof.items() if e["meanVB"] < 1.75)))
    else:
        print(json.dumps(prof, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
