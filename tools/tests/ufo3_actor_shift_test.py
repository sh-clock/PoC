#!/usr/bin/env python3
"""ufo3_actor_shift_test.py — W137: UFO3 moves Harry with its camera.

THE LAW: func_800EC42C's feed (map5_s01.c:1040-1053) subtracts Q12(20.0f)
from the HERO position (:1044) and from both camera targets (:1048-1049).
UFO3.DMS puts Harry at x = -147.78; the engine draws him at -167.78, in
front of the shifted camera.

Usage: python3 tools/tests/ufo3_actor_shift_test.py [BIN]
Env: CORPUS (the dir holding glbs_all/ + glbs_chara/; default the repo).
Exit 0 PASS / 1 FAIL.  The room-GLB boot needs the camera rows loaded
(PoC #588); a loose-file boot does not.
"""
import os
import subprocess
import sys
import tempfile

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BIN = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else \
    os.path.join(REPO, "fog_poc")
CORPUS = os.environ.get("CORPUS", REPO)
ROOM = os.path.join(CORPUS, "glbs_all", "RSRFCFF.glb")

if not os.path.isfile(ROOM):
    print("[SKIP] no GLB corpus under %s" % CORPUS)
    sys.exit(0)

with tempfile.TemporaryDirectory() as tmp:
    dump = os.path.join(tmp, "v.csv")
    subprocess.run([BIN, "--glb", ROOM, "--cutscene", "UFO3", "--no-hud",
                    "--chara-vert-dump", dump, "--shot",
                    "t=3,file=" + os.path.join(tmp, "s.png")],
                   cwd=CORPUS, capture_output=True, timeout=280)
    xs = [float(r[5]) for r in (l.split(",") for l in open(dump)
                                if not l.startswith("#"))
          if r[1] == "Harry" and r[0] == "60"]
x = sum(xs) / len(xs) if xs else 0.0
ok = bool(xs) and abs(x + 167.78) < 0.5
print("[%s] UFO3: Harry stands at x = -147.78 - 20.0 = -167.78 — got %.2f"
      % ("PASS" if ok else "FAIL", x))
sys.exit(0 if ok else 1)
