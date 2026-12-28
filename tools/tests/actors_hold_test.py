#!/usr/bin/env python3
"""actors_hold_test.py — W137: no actor moves while g_Cutscene_Timer is
negative.

THE LAW: every driver reads its actors inside `if (g_Cutscene_Timer >=
Q12(0.0f))` (map0_s00_2.c:226-229).  When a cutscene ends the timer
becomes NO_VALUE and the actors stay where they are.  The port kept
reading at -1, which is the FIRST frame: the actors jumped back to their
opening marks on the tick the cutscene ended.

DWSTWY (map3_s02) ends at tick 180 (6 s); Alessa jumped 2.78 m on it.  The
check starts at tick 170: earlier moves are the file's own (a cut at tick 7
moves her 0.53 m).

Usage: python3 tools/tests/actors_hold_test.py [BIN]
Env: CORPUS (the dir holding glbs_all/ + glbs_chara/; default the repo).
Exit 0 PASS / 1 FAIL.
"""
import math
import os
import subprocess
import sys
import tempfile

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BIN = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else \
    os.path.join(REPO, "fog_poc")
CORPUS = os.environ.get("CORPUS", REPO)
ROOM = os.path.join(CORPUS, "glbs_all", "HU0303.glb")

if not os.path.isfile(ROOM):
    print("[SKIP] no GLB corpus under %s" % CORPUS)
    sys.exit(0)

with tempfile.TemporaryDirectory() as tmp:
    dump = os.path.join(tmp, "v.csv")
    p = subprocess.run([BIN, "--glb", ROOM, "--cutscene", "DWSTWY",
                        "--no-hud", "--chara-vert-dump", dump, "--shot",
                        "t=8,file=" + os.path.join(tmp, "s.png")],
                       cwd=CORPUS, capture_output=True, text=True,
                       timeout=280)
    acc = {}
    for line in open(dump):
        if line.startswith("#"):
            continue
        r = line.split(",")
        a = acc.setdefault((r[1], r[2]), {}).setdefault(int(r[0]),
                                                        [0, 0., 0., 0.])
        a[0] += 1
        for i in range(3):
            a[i + 1] += float(r[5 + i])

worst = (0.0, "", -1)
for (name, _inst), ticks in acc.items():
    c = {t: [v / a[0] for v in a[1:]] for t, a in ticks.items()}
    for t in sorted(c):
        if t >= 170 and t - 1 in c:
            worst = max(worst, (math.dist(c[t], c[t - 1]), name, t))
ended = "the cutscene END" in p.stdout + p.stderr
ok = ended and worst[2] > 0 and worst[0] < 0.1
print("[%s] DWSTWY: the walk ends and no actor jumps — the largest move in "
      "one tick from 170 on is %.3f m (%s, tick %d)" % ("PASS" if ok else "FAIL",
                                            worst[0], worst[1], worst[2]))
sys.exit(0 if ok else 1)
