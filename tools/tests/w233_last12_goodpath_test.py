#!/usr/bin/env python3
"""w233_last12_goodpath_test.py — THE LAST12 GOOD-PATH CHAIN's closure gate.

THE DEFECT (the W226 census): LAST12's k_semCChainSegs mapped ONLY the
master's no-flags default (the FALSE side): the headless replay's savegame
flags are all FALSE, so func_800E3390 case 1 (map7_s03_3.c:5324-5334) takes
`else { D_800F4805++; func_800E4714(); }` — the Bad path. The GOOD path
(`if (Savegame_EventFlagGet(EventFlag_449)) func_800E3F30();` — fg0, the 9
voiceline ids 4724/4750/4723/4706/4764/4700/4796/4775/4807 of the
D_800ED768 prefix) was carried in the tables with payloads but NO surface
walked it: the old segment derivation DROPPED TRUE-branch calls
(gen_cutscene_drivers.py's `if "Savegame_EventFlagGet" in guard and
"else (of" not in guard: continue`).

THE FIX (W233): the generator emits the flag-scoped ALTERNATE segment list
per chain (LAST12@449-TRUE: [{LAST12,0,func_800E3F30},{LAST12,1,
func_800E4714}] — the TRUE callee then the unconditional case-2 callee,
map7_s03_3.c:5336-5338) as k_semCChainSegs' segsAlt span + the branch flag
idx on Sh1SemCChain; the walk's chain arm/hand-off/fade-concat/vis-keep
select the list by sh1x_event_flag_get(449) — VERBATIM the master's own
case-1 test — and the FOGPOC_EVENTFLAGS knob (the FOGPOC_CUTSKIP env-seam
class) stages the flag before the arm.

GATES:
  G1 the knob banner arms + the Good path walks (fn=0 rows: func_800E3F30's
     own steps 0..15 with msgs 15/21/22/23 at 5/7/12/15).
  G2 the 9 Good-path XA ids fire (the D_800ED768 prefix).
  G3 the chain CONTINUES past the Good path (fn=1 walks — case 2's
     unconditional func_800E4714) and the walk ENDs.
  G4 NO REGRESSION: the default walk (no knob) still arms the FALSE side
     first (fn=1 rows, ZERO fn=0 rows) and ENDs — the Bad path untouched.

Exit 0 PASS / 1 FAIL. """
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
GOOD_IDS = {"4724", "4750", "4723", "4706", "4764",
            "4700", "4796", "4775", "4807"}

fails = []


def check(name, cond, why=""):
    print("  %s %s%s" % ("PASS" if cond else "FAIL", name,
                         (" — %s" % why) if why else ""))
    if not cond:
        fails.append(name)


def run(env_extra):
    env = dict(os.environ)
    env["FOGPOC_STEPTRACE"] = "1"
    env["FOGPOC_CUTTRACE"] = "1"
    env["FOGPOC_VERBOSE"] = "1"
    env.update(env_extra)
    p = subprocess.run([BIN, "--cutscene", "LAST12", "--input", "input",
                        "--shot", "t=400,file=/dev/null"],
                       cwd=REPO, env=env, capture_output=True, text=True,
                       timeout=400)
    return (p.stdout or "") + (p.stderr or "")


def xa_ids(out):
    xa = re.findall(r"\[audio\] dialogue XA fires: sfxId (\d+)", out)
    xa += re.findall(r"\[audio\] dialogue XA sfxId (\d+): no payload "
                     r"staged", out)
    return set(xa)


print("G1-G3 — the GOOD path (FOGPOC_EVENTFLAGS=449):")
out = run({"FOGPOC_EVENTFLAGS": "449"})
check("G1a the STAGED-FLAG KNOB arms",
      "the STAGED-FLAG KNOB" in out)
rows = re.findall(r"\[steptrace\] step=(-?\d+) fn=(-?\d+) ", out)
fn0 = [r for r in rows if r[1] == "0"]
fn1 = [r for r in rows if r[1] == "1"]
check("G1b the Good path walks (fn=0 rows > 100)",
      len(fn0) > 100, "got %d" % len(fn0))
steps0 = {int(r[0]) for r in fn0}
check("G1c the Good path's own steps visit (5/7/12/15 — msgs 15/21/22/23)",
      {"5", "7", "12", "15"} <= {str(s) for s in steps0},
      "visited %s" % sorted(steps0))
xa = xa_ids(out)
check("G2 the 9 Good-path XA ids fire (the D_800ED768 prefix)",
      GOOD_IDS <= xa, "missing %s" % sorted(GOOD_IDS - xa))
check("G3 the chain continues to fn=1 (case 2's unconditional E4714) + END",
      len(fn1) > 50 and "the cutscene END" in out,
      "fn1 rows %d" % len(fn1))

print("G4 — NO REGRESSION (the default flags-FALSE walk):")
out = run({})
rows = re.findall(r"\[steptrace\] step=(-?\d+) fn=(-?\d+) ", out)
fn0d = [r for r in rows if r[1] == "0"]
fn1d = [r for r in rows if r[1] == "1"]
check("G4 the Bad path unchanged (fn=1 walks first, ZERO fn=0 rows, END)",
      len(fn1d) > 100 and len(fn0d) == 0 and "the cutscene END" in out,
      "fn1 %d fn0 %d" % (len(fn1d), len(fn0d)))

print("=" * 72)
if fails:
    print("w233_last12_goodpath_test: %d FAIL" % len(fails))
    sys.exit(1)
print("w233_last12_goodpath_test: ALL PASS")
