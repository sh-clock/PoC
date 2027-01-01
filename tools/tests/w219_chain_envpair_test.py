#!/usr/bin/env python3
"""W219 — the endings-chain boot env pair gate (W218-A2 item B).

The law (verbatim, live decomp): the endings-chain master func_800E3390's
case 0 runs WorldEnv_PresetsSet(18, 18) at map7_s03_3.c:5274 (one line
BEFORE the LensFlareDisable at :5275, before the LAST12.DMS read :5305) —
the endings' boot env, the verbatim WorldEnv_PresetsSet twin of
world/effects.c:301-305 (TransitionStart(PrimitiveType_None) + Update).

The W218-A2 audit verdict: the sweep emitted the rows (CALL_PATTERNS
fired at the chain sweep) but build_chain's collector had NO
worldEnvPair arm — the `worldEnvPairs = []` init and the
`chain["worldEnvPairs"]` emit were dead code (the W183 bloodClear class:
extracted then silently dropped for want of a branch). Known-open as
W178 remains #3 / the #843 NEEDS_WORK item.

This gate proves the closed loop on the current tree:
  A  the JSON carries the 9 ending drivers' chain.worldEnvPairs rows
     (all step 0 / idx0 18 / idx1 18 / the :5274 cite);
  B  the compiled k_semCChainRows carries a kind-20 row per ending
     driver (a = (18<<8)|18 = 4626) and the spans include it;
  C  build_chain has the collector arm (the bare-list worldEnvPairs
     append — NOT the sub-driver entry["worldEnvPairs"] collector) and
     the compile loop emits ch["worldEnvPairs"];
  D  sem_chain_row_fire has the case-20 arm -> sem_envpair_apply with
     the (a>>8, a&0xFF) unpack, riding the chain-boot case-0 pass.

usage: python3 tools/tests/w219_chain_envpair_test.py   (repo root)
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
fails = []


def ok(msg):
    print("  PASS  " + msg)


def bad(msg):
    print("  FAIL  " + msg)
    fails.append(msg)


# ---- A. the JSON side ------------------------------------------------------
print("A. tools/driver_semantics.json — chain.worldEnvPairs")
doc = json.load(open(os.path.join(ROOT, "tools/driver_semantics.json")))
rows = []
for n, e in doc.get("drivers", {}).items():
    ch = e.get("chain") or {}
    if ch.get("master"):
        rows += [(n, r) for r in (ch.get("worldEnvPairs") or [])]
ENDINGS = {"ENDAA", "ENDAB", "ENDBA", "ENDBB", "ENDC",
           "LAST3", "LAST4", "LAST5", "LAST12"}
if {n for n, _ in rows} == ENDINGS and len(rows) == 9:
    ok("all 9 ending drivers carry exactly one chain.worldEnvPairs row")
else:
    bad("chain.worldEnvPairs row set is %r (x%d) — expected 9 endings x1"
        % (sorted({n for n, _ in rows}), len(rows)))
if all(r.get("step") == 0 and r.get("idx0") == 18 and r.get("idx1") == 18
       and "map7_s03_3.c:5274" in str(r.get("cite")) for _, r in rows):
    ok("every row is step 0 / (18,18) / the map7_s03_3.c:5274 cite")
else:
    bad("a row deviates from step 0 / (18,18) / the :5274 cite")
# the SUB-DRIVER envPair rows are untouched (the 12 k_semCEnvPairs law)
sub = sum(len(e.get("worldEnvPairs") or [])
          for e in doc["drivers"].values())
if sub >= 12:
    ok("the sub-driver worldEnvPairs rows are still present (%d)" % sub)
else:
    bad("the sub-driver worldEnvPairs rows regressed (%d < 12)" % sub)

# ---- B. the compiled table -------------------------------------------------
print("B. src/sh1_dms_dr_tab.h — k_semCChainRows kind 20")
tab = open(os.path.join(ROOT, "src/sh1_dms_dr_tab.h")).read()
n20 = tab.count("{ 20, 0, 4626, NULL")
if n20 == 9:
    ok("k_semCChainRows carries the 9 kind-20 rows (a=(18<<8)|18=4626,"
       " step 0, guard 0)")
else:
    bad("k_semCChainRows carries %d kind-20 rows — expected 9" % n20)
if "k_semCChainRows + 0, 39," in tab:
    ok("the ending drivers' chain-row spans include the new row (nRows 39 — both W219 rows)")
else:
    bad("the per-driver nRows spans do not include the new row")

# ---- C. the extractor arm + the compile loop -------------------------------
print("C. tools/gen_driver_semantics.py + gen_cutscene_drivers.py")
ext = open(os.path.join(ROOT, "tools/gen_driver_semantics.py")).read()
i = ext.index("def build_chain")
seg = ext[i:i + 20000]
if ('elif k == "worldEnvPair":' in seg and
        "worldEnvPairs.append({x: r2.get(x) for x in" in seg):
    ok("build_chain has the worldEnvPair collector arm (the bare-list"
       " form — the dead init/emit pair is live now)")
else:
    bad("build_chain lacks the worldEnvPair collector arm")
gen = open(os.path.join(ROOT, "tools/gen_cutscene_drivers.py")).read()
if 'for r in (ch.get("worldEnvPairs") or []):' in gen and \
   '"kind": 20' in gen:
    ok("the chain compile loop emits ch['worldEnvPairs'] as kind 20")
else:
    bad("the chain compile loop lacks the kind-20 emit")

# ---- D. the fire side ------------------------------------------------------
print("D. src/sh1_dms.c — the case-20 arm")
dms = open(os.path.join(ROOT, "src/sh1_dms.c")).read()
seg = dms[dms.index("sem_chain_row_fire(Sh1DmsPlayer"):]
seg = seg[:9000]
if "case 20:" in seg and \
   "sem_envpair_apply((int)r->a >> 8, (int)r->a & 0xFF" in seg:
    ok("sem_chain_row_fire's case 20 -> sem_envpair_apply(a>>8, a&0xFF)")
else:
    bad("sem_chain_row_fire has no case-20 -> sem_envpair_apply arm")
if "static void sem_envpair_apply(int idx0, int idx1, int step," in dms:
    ok("the sem_envpair_apply forward declaration rides the chain fire")
else:
    bad("the sem_envpair_apply forward declaration is missing")

print("")
if fails:
    print("W219 CHAIN-ENVPAIR GATE: %d FAILURE(S)" % len(fails))
    sys.exit(1)
print("W219 CHAIN-ENVPAIR GATE: ALL PASS")
