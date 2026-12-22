#!/usr/bin/env python3
"""xa_stream_clock_test.py — W137: a voice line ends by the clock, not by
the mixer.

THE LAW: Sd_AudioStreamingCheck reports a line as streaming until the XA
stop task has run, and that task is added once VSync(SyncMode_Count) -
vSyncTimeSinceBoot passes xaAudioLength = gSDXATable[idx].audioLength +
32 (sd_call.c:935, :1732-1736, :1785-1796).  The output plays no part, so
muting must not change a cutscene: with --mute the mixer never ran, the
line never ended, and NURSE2 froze at step 14's gate (map7_s01_2.c:500),
LAST3 at 31 and ENDAA at 13.

  1. NURSE2's line 4662: its registered length is the decomp table's;
  2. NURSE2 walks to its END, muted and unmuted, through the same steps.

Usage: python3 tools/tests/xa_stream_clock_test.py [BIN]
Env: SH1_DECOMP, CORPUS (the dir holding glbs_all/ + glbs_chara/; default
the repo).  Exit 0 PASS / 1 FAIL.
"""
import json
import os
import re
import struct
import subprocess
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BIN = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else \
    os.path.join(REPO, "fog_poc")
DECOMP = os.environ.get("SH1_DECOMP", os.path.join(
    os.path.dirname(REPO), "silent-hill-decomp"))
CORPUS = os.environ.get("CORPUS", REPO)
ROOM = os.path.join(CORPUS, "glbs_all", "ER04FD.glb")
LISA = os.path.join(CORPUS, "glbs_chara", "BLISA.glb")
fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                          (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


if not (os.path.isfile(ROOM) and os.path.isfile(LISA)):
    print("[SKIP] no GLB corpus under %s" % CORPUS)
    sys.exit(0)

with open(LISA, "rb") as f:
    n = struct.unpack_from("<I", f.read(20), 12)[0]
    doc = json.loads(f.read(n))
row = [v for v in doc["scenes"][0]["extras"]["chara"]["voices"]
       if v.get("sfxId") == 4662]
sd = os.path.join(DECOMP, "src", "bodyprog", "sound", "sd_dat.c")
if row and os.path.isfile(sd):
    t = open(sd, errors="ignore").read()
    t = t[t.index("gSDXATable[727]"):]
    rows = re.findall(r"\{([^{}]*)\}", t)
    want = int(rows[4662 - 4096].split(",")[6])
    check("line 4662's length is gSDXATable[566].audioLength",
          row[0].get("engineTicks") == want,
          "%s vs %d VBlanks" % (row[0].get("engineTicks"), want))

walks = {}
for mute in (False, True):
    p = subprocess.run([BIN, "--glb", ROOM, "--cutscene", "NURSE2"] +
                       (["--mute"] if mute else []) +
                       ["--audio-dump", os.devnull, "--audio-seconds", "30"],
                       cwd=CORPUS, capture_output=True, text=True,
                       timeout=280,
                       env=dict(os.environ, FOGPOC_STEPTRACE="1"))
    walks[mute] = re.findall(r"\[steptrace\] step=(-?\d+) ", p.stderr)
    check("NURSE2 reaches its END%s" % (" muted" if mute else ""),
          "the DEFAULT clause" in p.stdout + p.stderr,
          "last step %s" % (walks[mute][-1] if walks[mute] else "none"))
check("muting changes no step of the walk", walks[False] == walks[True],
      "%d vs %d iterations" % (len(walks[False]), len(walks[True])))

print()
if fails:
    print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL PASS — the XA stream clock")
