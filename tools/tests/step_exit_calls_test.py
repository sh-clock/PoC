#!/usr/bin/env python3
"""step_exit_calls_test.py — W137: the calls a case makes when it LEAVES
its step.

THE LAW: eight driver cases end in `if (g_SysWork.sysStateSteps[0] != N)
{ ... }` — the body has just advanced the step, so the call runs on the
tick the step is left.  LAST4 (map7_s03_3.c:6877-6889): case 36 starts
the voice line 657, case 37 advances the timer 976 -> 1058 and only then
calls SD_Call(19), the XA stop.  Firing it on entry cut the line in the
tick it started.

  1. every k_semCExits row's cite is that guard's own call in the decomp;
  2. LAST4: the stop comes after step 37's whole timer row, not with the
     line.

Usage: python3 tools/tests/step_exit_calls_test.py [BIN]
Env: SH1_DECOMP, ROOMS (any room GLB; default the repo's glbs_all).
Exit 0 PASS / 1 FAIL.
"""
import glob
import os
import re
import subprocess
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
DECOMP = os.environ.get("SH1_DECOMP", os.path.join(
    os.path.dirname(REPO), "silent-hill-decomp"))
ROOMS = os.environ.get("ROOMS", os.path.join(REPO, "glbs_all"))
fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                          (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


tab = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"),
           encoding="utf-8", errors="ignore").read()
rows = re.findall(r'\{ "(\w+)", \d+, (\d+), (\d), (\d+), "(\w*)" \},'
                  r'   /\* (\S+):(\d+) \*/', tab)
# W201: the kind-3 flagwrite exit rows joined the family (UFO5's 412,
# PARK fn2's 463) — 10 rows now.
check("the step-exit table: 10 rows", len(rows) == 10, "got %d" % len(rows))
if os.path.isdir(os.path.join(DECOMP, "src")):
    bad = []
    for name, step, kind, ident, _tgt, path, line in rows:
        src = open(os.path.join(DECOMP, path), errors="ignore").read()
        L = src.split("\n")
        i = int(line) - 1
        call = ("SD_Call(%s)" % ident if kind == "0" else
                "SysWork_StateStepReset()" if kind == "2" else
                "Savegame_EventFlagSet(EventFlag_%s)" % ident
                if kind == "3" else
                "CharaAnimCmd_SetState")
        guard = "if (g_SysWork.sysStateSteps[0] != %s)" % step
        if call not in L[i] or guard not in " ".join(L[i - 3:i]):
            bad.append((name, step, line))
    check("every row's cite is the call inside `if (sysStateSteps[0] != "
          "N)`", not bad, "bad: %s" % bad)
else:
    print("[SKIP] the decomp cites (no tree at %s)" % DECOMP)

rooms = sorted(glob.glob(os.path.join(ROOMS, "*.glb")))
if not rooms:
    print("[SKIP] the LAST4 walk (no room GLB under %s)" % ROOMS)
else:
    pick = [r for r in rooms if r.endswith("ER03FD.glb")] or rooms
    p = subprocess.run([BIN, "--glb", pick[0], "--cutscene", "LAST4",
                        "--audio-dump", os.devnull, "--audio-seconds",
                        "108"], cwd=REPO, capture_output=True, text=True,
                       timeout=280,
                       env=dict(os.environ, FOGPOC_STEPTRACE="1"))
    # stderr carries the per-tick step trace, stdout the calls: count the
    # ticks spent in step 37 and check the stop is the LEAVING one
    held = len(re.findall(r"\[steptrace\] step=37 ", p.stderr))
    check("LAST4 holds step 37 for its 976 -> 1058 timer row (8.2 s)",
          held > 230, "%d ticks" % held)
    out = p.stdout
    a = out.find("SD_Call(4753)")
    b = out.find("step 37 left: SD_Call(19)")
    check("LAST4: the XA stop fires when step 37 is left",
          0 <= a < b and "step 37: SD_Call(19)" not in out)

    p = subprocess.run([BIN, "--glb", pick[0], "--cutscene", "UFO5",
                        "--audio-dump", os.devnull, "--audio-seconds",
                        "20"], cwd=REPO, capture_output=True, text=True,
                       timeout=280,
                       env=dict(os.environ, FOGPOC_STEPTRACE="1"))
    held = len(re.findall(r"\[steptrace\] step=11 ", p.stderr))
    check("UFO5 holds case 11's 2.5 s wait, then resets (map6_s02_2.c:"
          "523-530)", held >= 75 and
          "step 11 left: SysWork_StateStepReset()" in p.stdout,
          "%d ticks" % held)

print()
if fails:
    print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL PASS — the step-exit calls")
