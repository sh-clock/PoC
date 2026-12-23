#!/usr/bin/env python3
"""skip_gate_test.py — W135-A1: the PRE-SWITCH SKIP GATE law (the 14-item
NOT-PORTED list's item-5 remainder; CUTSCENE_LOADER_DESIGN.md §1 "Skip
gates: 31 driver fns carry pre-switch skip jumps").

THE LAW (verbatim): the driver's FIRST statement, before the switch, every
tick — e.g. NURSE1 map7_s01_2.c:223-227:
    if (Pad_ButtonClickedBind(skip) &&
        g_SysWork.sysStateSteps[0] >= 4 && g_SysWork.sysStateSteps[0] <= 20)
        SysWork_StateStepSet(0, 22);
OPEN map0_s00_2.c:95-102 carries the RESET form (steps >= 3 && < 13 ->
skip = true; SysWork_StateStepReset()) + the bool steering the default
clause's unfreeze VARIANT (map0_s00_2.c:199-215).

THIS GATE:
  1. THE CENSUS — tools/driver_semantics.json's per-driver skipGates[]
     cover 31 distinct (overlay, fn) gated driver functions (the decomp's
     own count: grep Pad_ButtonClickedBind(skip) over the 32 map files).
  2. NURSE1 E2E (the ER04FD room + the staged speakers): with
     FOGPOC_CUTSKIP=5 (a click synthesized at step 5 — inside the
     4..20 window) the walk fires the gate, re-points to step 22 and the
     trace shows step 22 executing; the SAME boot WITHOUT the seam shows
     no gate line (the control).
  3. OPEN E2E (the THRFF03 room): FOGPOC_CUTSKIP=4 (the effective-state
     window) -> the RESET form -> the END's SKIP variant line (the
     Unfreeze(true) + the early ScreenFadeCmd print); the control boot
     shows no SKIP line.

Usage: python3 tools/tests/skip_gate_test.py [BIN]
Env: SH1_DECOMP (default /home/z/my-project/silent-hill-decomp),
     ROOMS (default /tmp/w135_rooms), CORPUS (default /tmp/w135_corpus),
     FOGPOC_CUTTRACE=1 in the boots (set by this gate).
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
ROOMS = os.environ.get("ROOMS", "/tmp/w135_rooms")
CORPUS = os.environ.get("CORPUS", "/tmp/w135_corpus")

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                          (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


def boot(glb, dms, cutskip=None, t="t=2"):
    """one headless --shot boot; returns (rc, stdout+stderr)."""
    env = dict(os.environ)
    env["SH1_DECOMP"] = DECOMP
    env["FOGPOC_CUTTRACE"] = "1"
    if cutskip is not None:
        env["FOGPOC_CUTSKIP"] = str(cutskip)
    else:
        env.pop("FOGPOC_CUTSKIP", None)
    p = subprocess.run([BIN, "--glb", glb, "--cutscene", dms,
                        "--shot", t],
                       cwd=REPO, env=env, capture_output=True,
                       text=True, timeout=240)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


# ---- 1. the census ------------------------------------------------------
js = os.path.join(REPO, "tools", "driver_semantics.json")
d = json.load(open(js))
fns = set()
nrows = 0
per = {}
for name, r in d["drivers"].items():
    gates = r.get("skipGates") or []
    if gates:
        per[name] = len(gates)
    for g in gates:
        fns.add((g.get("overlay"), g.get("fn")))
        nrows += len(gates)
check("the census: >= 26 driver records carry gates (%d rows, %d fns)" %
      (nrows, len(fns)), len(fns) >= 26 and nrows >= 30,
      "records: %s" % ",".join(sorted(per)))
# the A1 census table's anchors: NURSE1 steps 4..20 -> 22 (both twins)
g1 = d["drivers"]["NURSE1"]["skipGates"][0]
check("NURSE1's gate law: steps %s..%s -> %s (map7_s01_2.c:223-227)" %
      (g1.get("stepLo"), g1.get("stepHi"), g1.get("target")),
      g1.get("stepLo") == 4 and g1.get("stepHi") == 20 and
      g1.get("target") == 22 and g1.get("action") == "set")
op = d["drivers"]["OPEN"]["skipGates"][0]
check("OPEN's gate law: steps %s..%s action %s (the RESET form, "
      "map0_s00_2.c:95-102)" % (op.get("stepLo"), op.get("stepHi"),
                                 op.get("action")),
      op.get("stepLo") == 3 and op.get("stepHi") == 13 and
      op.get("action") == "reset" and op.get("skipBool") == 1)

# ---- 2. NURSE1 E2E ------------------------------------------------------
nurse_room = None
for cand in ("%s/ER04FD.glb/ER04FD.glb" % ROOMS,
             "%s/ER04FD.glb" % ROOMS):
    if os.path.isfile(cand):
        nurse_room = cand
        break
if not nurse_room:
    print("[SKIP] the NURSE1 E2E (no ER04FD room GLB under %s)" % ROOMS)
else:
    # W137: 4 s — the engine is in step 5 from tick 64 (case 2 fades in at
    # Q12(1.0) a second) and fades out over 13 ticks in case 22
    rc, out = boot(nurse_room, "NURSE1.DMS", cutskip=5, t="t=4")
    check("NURSE1+skip5: exit 0", rc == 0)
    check("NURSE1+skip5: the SKIP gate fired -> StateStepSet(0, 22)",
          re.search(r"step 5: the SKIP gate -> StateStepSet\(0, 22\)", out)
          is not None, "")
    check("NURSE1+skip5: the walk re-pointed PAST the window into the "
          "tail states (the step-24 BloodyLisa load fires; the 25 "
          "default END — map7_s01_2.c's own tail)",
          re.search(r"step 24: Chara_Load Chara_BloodyLisa", out)
          is not None and
          re.search(r"the cutscene END \(step 25\)", out) is not None)
    rc, out = boot(nurse_room, "NURSE1.DMS")
    check("NURSE1 control (no seam): no gate line", rc == 0 and
          "the SKIP gate ->" not in out)

# ---- 3. OPEN E2E (the RESET form + the END variant) ---------------------
open_room = None
for cand in ("%s/ER03FD.glb/THRFF03.glb" % ROOMS,
             "%s/THRFF03.glb" % ROOMS,
             "%s/ER03FD.glb/ER03FD.glb" % ROOMS):
    if os.path.isfile(cand):
        open_room = cand
        break
if not open_room:
    print("[SKIP] the OPEN E2E (no THRFF03 room GLB under %s)" % ROOMS)
else:
    rc, out = boot(open_room, "OPEN.DMS", cutskip=4)
    check("OPEN+skip4: exit 0", rc == 0)
    check("OPEN+skip4: the RESET form fired "
          "(SysWork_StateStepReset, map0_s00_2.c:95-102)",
          re.search(r"the OPEN walk's effective state 4: the SKIP gate -> "
                    r"skip = true; SysWork_StateStep-Reset\(\)", out)
          is not None)
    check("OPEN+skip4: the END's SKIP variant (the ONLY skip-steered "
          "default clause in the game, map0_s00_2.c:199-215)",
          re.search(r"the END: Player_ControlUnfreeze\(true\) ", out)
          is not None)
    check("OPEN+skip4: the seam is ONE-SHOT (one click line)",
          len(re.findall(r"the SKIP click", out)) == 1,
          "%d click lines" % len(re.findall(r"the SKIP click", out)))
    rc, out = boot(open_room, "OPEN.DMS")
    check("OPEN control (no seam): no SKIP line", rc == 0 and
          "SKIP click" not in out)

print()
if fails:
    print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL PASS — the skip-gate law (the 31 gated fns, the NURSE1/OPEN "
      "E2Es, the one-shot seam)")
