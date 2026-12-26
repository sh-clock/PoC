#!/usr/bin/env python3
"""bgm_crossfade_test.py — W135-A6: the BGM crossfade/newSong rows +
the rumble rows (NOT-PORTED item 10's tail: "BGM Track40/29/35/5
crossfades" + the rumble row).

THE LAWS (the decomp):
  Bgm_CrossfadeToTrack(BgmCmd_TrackN) — the ending drivers' crossfade
  sites (LAST3's Track29 map7_s03_3.c:6148; the master's Track40 :5365;
  ENDAA/ENDBA's Track35 :7276/:7683; NURSE1's Track4 :261; CAFE's
  Track9; AMUSE2's Track36; GARAGE1's Track34; CAFE2's Track30);
  Bgm_NewSongPlay (LAST3 case 21's Track40, map7_s03_3.c:6262 — the
  no-fade direct play class);
  Vibration_Rumble() (vibration.c:252-256) — the pre-switch pad-vibration
  gates under step windows (map7_s03_3.c:6609/:7089/:7270/:7677).

THIS GATE:
  1. THE CENSUS — the crossfade rows (law 0) + the newSong rows (law 1)
     + the rumble rows with the verbatim guards.
  2. THE E2E — NURSE1's step-1 Track4 crossfade fires (the runtime row);
     LAST5's fnGroup-1 rumble fires in the step window.

Usage: python3 tools/tests/bgm_crossfade_test.py [BIN]
Env: SH1_DECOMP, ROOMS (default /tmp/w135_rooms).
Exit 0 PASS / 1 FAIL.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
DECOMP = os.environ.get("SH1_DECOMP",
                        "/home/z/my-project/silent-hill-decomp")
# W135: the default corpus — the REPO's glbs_all first (a /tmp staging
# dir is wiped by the sandbox recycling mid-session — the W135 E2E runs
# passed then failed the SAME tree when /tmp/w135_rooms vanished).
# W136-T4: the PARTIAL-recycle trap closed too — a /tmp/w135_rooms that
# exists but lacks ER03FD (the LAST5 room) shadowed the default and
# failed the E2E on a tree that passes against the repo corpus. The
# candidates are probed for the rooms this gate boots (ER04FD NURSE1 +
# ER03FD LAST5): the FIRST candidate carrying BOTH wins, the repo's
# glbs_all checked FIRST (the stated W135 law: "the REPO's glbs_all
# first — a /tmp default is a trap").
ROOMS = os.environ.get("ROOMS")
if not ROOMS:
    _need = ("ER04FD", "ER03FD")
    for _cand in (os.path.join(REPO, "glbs_all"), "/tmp/w135_rooms"):
        if all(os.path.isfile(os.path.join(_cand, r + ".glb")) for r in _need):
            ROOMS = _cand
            break
    ROOMS = ROOMS or os.path.join(REPO, "glbs_all")

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                          (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


d = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json")))

# ---- 1. the census ------------------------------------------------------
xf = {}
for name, r in d["drivers"].items():
    c = r.get("crossfades") or []
    if c:
        xf[name] = [x.get("bgm") for x in c]
want = {"AMUSE2": ["BgmCmd_Track36"], "CAFE": ["BgmCmd_Track9"],
        "CAFE2": ["BgmCmd_Track30"], "ENDAA": ["BgmCmd_Track35"],
        "ENDBA": ["BgmCmd_Track35"], "GARAGE1": ["BgmCmd_Track34"],
        "LAST3": ["BgmCmd_Track29", "BgmCmd_Track40"],
        "NURSE1": ["BgmCmd_Track4",
                   "BgmCmd_Track4"],
        # W181: the UFO ending's event-chain driver (fnGroup 1 step 0
        # Track41 + fnGroup 2 step 1 Track5 — map6_s02_2.c:620/:1797)
        # + LAST3's walk-END chain-master law-2 row (the master's case-6
        # Track40, map7_s03_3.c:5365, compiled onto the vial driver as
        # the default-clause row)
        "UFO5": ["BgmCmd_Track41", "BgmCmd_Track5"]}
check("the crossfade census: 12 rows over 9 drivers with the verbatim "
      "track ids", xf == want, "got %s" % xf)
ns = {}
for name, r in d["drivers"].items():
    n = r.get("newSongs") or []
    if n:
        ns[name] = [x.get("bgm") for x in n]
check("the newSong census (the Bgm_NewSongPlay class — LAST3's Track40, "
      "map7_s03_3.c:6262)", "BgmCmd_Track40" in ns.get("LAST3", []),
      "got %s" % ns)
rb = {}
for name, r in d["drivers"].items():
    x = r.get("rumbles") or []
    if x:
        rb[name] = [(rr.get("lo"), rr.get("hi")) for rr in x]
check("the rumble census: 6 rows (ENDAA/ENDAB/ENDBA/ENDBB/LAST4/LAST5 — "
      "the map7_s03_3.c:6609/:7089/:7270/:7677 gates)",
      set(rb) == {"ENDAA", "ENDAB", "ENDBA", "ENDBB", "LAST4", "LAST5"},
      "got %s" % sorted(rb))
check("LAST4's rumble window: lo>=12 unbounded (:6609's `steps >= 12`)",
      rb.get("LAST4") and rb["LAST4"][0][0] >= 12 and
      rb["LAST4"][0][1] == -2, "got %s" % rb.get("LAST4"))

# ---- 2. the E2Es ----------------------------------------------------------
def boot(room, dms, secs, trace=False):
    env = dict(os.environ)
    env["SH1_DECOMP"] = DECOMP
    if trace:
        env["FOGPOC_CUTTRACE"] = "1"
    for p in ("%s/%s.glb/%s.glb" % (ROOMS, room, room),
              "%s/%s.glb" % (ROOMS, room)):
        if os.path.isfile(p):
            b = subprocess.run([BIN, "--glb", p, "--cutscene", dms,
                                "--shot", "t=%d" % secs],
                               cwd=REPO, env=env, capture_output=True,
                               text=True, timeout=400)
            return b.returncode, (b.stdout or "") + (b.stderr or "")
    return None, ""


# W183 (the D1-class measurement repair): the row's [cutscene] fire print
# is sh1_dms_step_trace()-gated (verbose OR FOGPOC_CUTTRACE) — without the
# trace flag the regex can NEVER match (the row itself fires by t=3).
rc, out = boot("ER04FD", "NURSE1", 3, trace=True)
check("NURSE1 E2E: the step-1 crossfade row fires (Track4)",
      rc == 0 and re.search(r"step 1: Bgm_CrossfadeToTrack\(BgmCmd_"
                            r"Track4\) — the BGM row fires", out)
      is not None)
rc, out = boot("ER03FD", "LAST5", 400, trace=True)
check("LAST5 E2E: the fnGroup-1 rumble row fires in its step window "
      "(map7_s03_3.c:7089, steps 6..9)",
      rc == 0 and re.search(r"the rumble row fires \(window 6\.\.9\)",
                            out) is not None)

print()
if fails:
    print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL PASS — the BGM crossfade/newSong rows + the rumble rows")
