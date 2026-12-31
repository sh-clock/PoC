#!/usr/bin/env python3
"""w227_savefinal_domain_test.py — the W227 save-final domain gate.

THE BUG (W227-A-5, both agents verified): live_save_final's forcing grid
was the flat 1/30 form (sh1_main.c:2113-2114 pre-fix) while the loop
itself is domain-aware (live_done, sh1_main.c:2085-2090: the cutscene
domain ticks on the 68-Q12 nominal grid via
sh1_dms_cutscene_tick_nominal()). With a cutscene armed + --duration D +
--save-final, the loop's last held tick for D=1.0 was 60x68/4096 =
0.99609375 but the forcing wrote play.t = 1.0 — a 30-grid phase the loop
never reached: the camera forced past the engine's own never-render-a-
partial-tick law, the render-bridge-synced families one floor(t*30) tick
past the loop's held state, the anims at the un-forced sessionT — so the
saved PNG could never equal `--shot t=D` in this domain (BASE md5
6c62fd659b8642fab34299aa43a9bda8 vs the shot's e632a96d5b21ce19264e6
0aa054c423a at D=1.0, OPEN.DMS on THRF9FD).

THE FIX: the forcing branches on sh1_dms_cutscene_domain(A->ovr.cut) —
the cutscene domain lands on floor(D/tickDt)*tickDt (the loop's own
boundary, the --shot terminator's domain-aware law, sh1_main.c:8270-
8273); the map domain keeps the byte-identical 1/30 form.

THIS GATE (needs the built fog_poc + glbs/THRF9FD.glb + input/anim/
OPEN.DMS):
  1. cutscene D=1.0 --save-final logs final t=0.996 (BASE: 1.000);
  2. that PNG is md5-IDENTICAL to `--cutscene ... --shot t=1.0` (the
     documented parity — BASE differs);
  3. on-grid D=0.99609375 lands exactly (md5-identical, t=0.996);
  4. MAP-domain regression: no cutscene, D=6.016 --save-final ==
     `--shot t=6.016` md5 (the else branch untouched).

Usage: python3 tools/tests/w227_savefinal_domain_test.py
Exit 0 PASS / 1 FAIL.
"""
import hashlib
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
BIN = os.environ.get("FOG_POC_BIN", os.path.join(REPO, "fog_poc"))
GLB = os.environ.get("W227_GLB", os.path.join(REPO, "glbs", "THRF9FD.glb"))
CAMDAT = os.environ.get("W227_CAMDAT", os.path.join(REPO, "input", "camdat.json"))
DMS = os.environ.get("W227_DMS", os.path.join(REPO, "input", "anim", "OPEN.DMS"))

fails = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name +
          ((" — " + detail) if detail else ""))
    if not ok:
        fails.append(name)


def run(args, png):
    r = subprocess.run(
        [BIN, "--glb", GLB, "--camdat", CAMDAT,
         "--input", os.path.join(REPO, "input")] + args,
        cwd=REPO, capture_output=True, text=True, timeout=300)
    txt = r.stdout + r.stderr
    m = re.search(r"wrote .*\(final frame, t=([0-9.]+)\)", txt)
    t = float(m.group(1)) if m else None
    md5 = None
    if os.path.isfile(png):
        md5 = hashlib.md5(open(png, "rb").read()).hexdigest()
    return t, md5, txt


def main():
    for p, n in ((BIN, "fog_poc"), (GLB, "GLB"), (CAMDAT, "camdat"), (DMS, "DMS")):
        if not os.path.isfile(p):
            print(f"FAIL: {n} not found at {p}")
            return 1
    with tempfile.TemporaryDirectory() as td:
        cs = ["--cutscene", DMS]

        png1 = os.path.join(td, "sf_d1.png")
        t1, m1, _ = run(cs + ["--benchmark", "--duration", "1.0",
                              "--save-final", png1], png1)
        check("1. cutscene D=1.0 final t=0.996 (the loop's own 68-grid "
              "boundary; BASE logs 1.000)", t1 == 0.996, f"t={t1}")

        png2 = os.path.join(td, "shot_d1.png")
        _, m2, _ = run(cs + ["--shot", "t=1.0,file=" + png2], png2)
        check("2. save-final == `--shot t=1.0` md5 (the documented parity)",
              m1 is not None and m1 == m2, f"{m1} vs {m2}")

        png3 = os.path.join(td, "sf_ongrid.png")
        t3, m3, _ = run(cs + ["--benchmark", "--duration", "0.99609375",
                              "--save-final", png3], png3)
        check("3. on-grid D=0.99609375 lands exactly (t=0.996, md5 match)",
              t3 == 0.996 and m3 == m2, f"t={t3} {m3} vs {m2}")

        png4 = os.path.join(td, "map_sf.png")
        _, m4, _ = run(["--benchmark", "--duration", "6.016",
                        "--save-final", png4], png4)
        png5 = os.path.join(td, "map_shot.png")
        _, m5, _ = run(["--shot", "t=6.016,file=" + png5], png5)
        check("4. MAP-domain D=6.016 parity unchanged (the else branch)",
              m4 is not None and m4 == m5, f"{m4} vs {m5}")

    print("W227 save-final domain gate: " +
          ("PASS" if not fails else f"FAIL {fails}"))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
