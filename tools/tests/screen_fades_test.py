#!/usr/bin/env python3
"""screen_fades_test.py — W137: the drivers' Event_ScreenFadeCmd calls draw.

THE LAW (events_util.c:215-298, screen/fade.c:50-151): Start arms the fade
and holds nothing; Wait raises the step once the fade-out is complete or the
fade-in is back at None; Auto starts once, then waits. `fadeTimestep` is a
RATE per second, 0 = Q12(3.0f) — NURSE2's Auto fade-out at Q12(0.25)
(map7_s01_2.c:488-493) takes 122 ticks, not 8.

  1. every row of k_semCFades is an Event_ScreenFadeCmd at its cited line,
     with that call's command, direction and type;
  2. the fade steps last as long as the machine takes (ROOMS);
  3. NURSE2's room is lit at 12 s and black at 18 s (ROOMS; needs PIL).

Usage: python3 tools/tests/screen_fades_test.py [BIN]
Env: SH1_DECOMP, ROOMS (the room GLBs; default the repo's glbs_all).
Exit 0 PASS / 1 FAIL.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BIN = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else \
    os.path.join(REPO, "fog_poc")
DECOMP = os.environ.get("SH1_DECOMP", os.path.join(
    os.path.dirname(REPO), "silent-hill-decomp"))
ROOMS = os.path.abspath(os.environ.get("ROOMS",
                                       os.path.join(REPO, "glbs_all")))
CMD = {"ScreenFadeCmd_Start": 0, "ScreenFadeCmd_Wait": 1,
       "ScreenFadeCmd_Auto": 2}
fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


# 1. the table against the decomp's own calls
sem = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json")))
tab = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"),
           encoding="utf-8", errors="ignore").read()
rows = [(n, f) for n, e in sem["drivers"].items() for f in e.get("fades", [])]
m = re.search(r"static const Sh1SemCFade k_semCFades\[\] = \{(.*?)\n\};", tab,
              re.S)
table = m.group(1) if m else ""
lost = [(n, f["cite"]) for n, f in rows
        if "{ %d, %d, %d, %.9g, %d, %d, %d }" % (
            f["step"], f.get("fnGroup", 0), 1 if f["fadeOut"] else 0,
            f.get("fadeTimestepF") or 0.0,
            f["timerGuardQ12"] if f.get("timerGuardQ12") is not None else -1,
            CMD[f["cmd"]], f.get("fadeType") or 0) not in table]
check("the compiled table carries every extracted fade (%d)" % len(rows),
      rows and not lost, "missing: %s" % lost[:3])
if os.path.isdir(os.path.join(DECOMP, "src")):
    bad = []
    for n, f in rows:
        path, line = f["cite"].split(" ")[0].rsplit(":", 1)
        L = open(os.path.join(DECOMP, path), errors="ignore").read()
        L = L.split("\n")[int(line) - 1]
        m = re.search(r"Event_ScreenFadeCmd\((\w+), (\w+), (\w+), ", L)
        typ = {"false": 0, "true": 1}.get(m.group(3), m.group(3)) if m else -1
        if not m or m.group(1) != f["cmd"] or \
                (m.group(2) == "true") != bool(f["fadeOut"]) or \
                int(typ) != (f.get("fadeType") or 0):
            bad.append((n, f["cite"], L.strip()))
    check("%d rows are the calls at their cited lines" % len(rows), not bad,
          "bad: %s" % bad[:3])
else:
    print("[SKIP] the decomp cites (no tree at %s)" % DECOMP)

# 2. the steps' lengths: the tick count of screen/fade.c, +1 for the tick the
#    Wait form reads (HSPTL2 case 14 fades OUT on a screen that is black
#    already: Screen_FadeStart(false) keeps the progress, 3 ticks)
if os.path.isdir(ROOMS) and os.path.exists(BIN):
    room = os.path.join(ROOMS, sorted(os.listdir(ROOMS))[0])
    env = dict(os.environ, FOGPOC_STEPTRACE="1")

    def steps(name, secs):
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run(
                [BIN, "--glb", room, "--cutscene", name + ".DMS",
                 "--audio-dump", "%d,%s" % (secs, os.path.join(d, "a.wav"))],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                universal_newlines=True, env=env, cwd=os.path.dirname(ROOMS),
                timeout=900)
        return r.stdout

    # (cutscene, seconds to run, {step: ticks}) — the engine's own tick
    # counts, from the decomp's driver functions run with fade.c
    for name, secs, want in (
            ("NURSE2", 30, {13: 122}),
            ("HSPTL2", 90, {2: 12, 14: 13, 16: 12, 30: 13}),
            ("DWSTWY", 12, {3: 33}), ("LOOKAR", 10, {5: 33})):
        seq = [int(x) for x in re.findall(r"\[steptrace\] step=(-?\d+)",
                                          steps(name, secs))]
        got = {k: seq.count(k) for k in want}
        check("%s: the fade steps last %s ticks" % (name, want),
              all(abs(got[k] - v) <= 1 for k, v in want.items()), str(got))
else:
    print("[SKIP] the step lengths (no rooms at %s)" % ROOMS)

# 3. the picture
room = os.path.join(ROOMS, "ER04FD.glb")
try:
    from PIL import Image, ImageStat
except ImportError:
    Image = None
if Image and os.path.exists(room) and os.path.exists(BIN):
    with tempfile.TemporaryDirectory() as d:
        mean = {}
        for t in (12, 18):
            png = os.path.join(d, "t%d.png" % t)
            subprocess.run([BIN, "--glb", room, "--cutscene", "NURSE2",
                            "--no-hud", "--shot", "t=%d,file=%s" % (t, png)],
                           stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL,
                           cwd=os.path.dirname(ROOMS), timeout=900)
            if os.path.exists(png):
                mean[t] = ImageStat.Stat(
                    Image.open(png).convert("L")).mean[0]
    check("NURSE2: lit at 12 s, black at 18 s",
          mean.get(12, 0) > 20 and mean.get(18, 255) < 1, str(mean))
else:
    print("[SKIP] the picture (no ER04FD.glb, binary or PIL)")

print("screen_fades_test: %s" % ("ALL PASS" if not fails
                                 else "%d FAIL" % len(fails)))
sys.exit(1 if fails else 0)
