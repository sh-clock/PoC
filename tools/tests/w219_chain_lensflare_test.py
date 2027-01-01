#!/usr/bin/env python3
"""W219 — the endings-chain boot LensFlare Disable gate (W218-A2 item A).

The law (verbatim, live decomp): func_800E3390's case 0 — the endings-chain
master's boot — runs WorldEnv_PresetsSet(18,18) at map7_s03_3.c:5274 THEN
LensFlare_LensFlareDisable() at :5275, BEFORE the LAST12.DMS read (:5305),
and NO Enable exists anywhere in the chain (the epilogue :5513-5522 carries
none — flare_inhibit_f stays true until the next map load's shLensFlareInit,
lens_flare.c:28-35).

The chain.lensFlares rows were extracted into driver_semantics.json since
W171 (build_chain's collector arm) but NEVER compiled (no chain-row kind)
and NEVER fired — the runtime gap the W218-A2 audit named item A.

This gate proves the closed loop on the current tree:
  A  the JSON still carries the 9 ending drivers' chain.lensFlares rows
     (all step 0 / set 1 / the :5275 cite);
  B  the compiled k_semCChainRows carries a kind-19 row per ending driver
     (a = 1 = Disable, step 0, guard 0) AND the per-driver nRows spans
     include it;
  C  sem_chain_row_fire has the case-19 arm -> sem_lensflare_apply, and
     the chain-boot pass (sh1_dms_chain_boot_rows) fires the step-0
     guard-0 rows at attach — the row rides it;
  D  no kind-19 row carries set 0 (no Enable was invented) and the walk's
     END law still never forces one (the W171 gate's own section-D law).

usage: python3 tools/tests/w219_chain_lensflare_test.py   (repo root)
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
fails = []


def ok(msg):
    print("  PASS  " + msg)


def bad(msg):
    print("  FAIL  " + msg)
    fails.append(msg)


# ---- A. the JSON side ------------------------------------------------------
print("A. tools/driver_semantics.json — chain.lensFlares (extracted since W171)")
doc = json.load(open(os.path.join(ROOT, "tools/driver_semantics.json")))
chain_drvs = {n: e for n, e in doc.get("drivers", {}).items()
              if (e.get("chain") or {}).get("master")}
rows = []
for n, e in chain_drvs.items():
    rows += [(n, r) for r in (e["chain"].get("lensFlares") or [])]
ENDINGS = {"ENDAA", "ENDAB", "ENDBA", "ENDBB", "ENDC",
           "LAST3", "LAST4", "LAST5", "LAST12"}
if {n for n, _ in rows} == ENDINGS and len(rows) == 9:
    ok("all 9 ending drivers carry exactly one chain.lensFlares row")
else:
    bad("chain.lensFlares row set is %r (x%d) — expected the 9 endings x1"
        % (sorted({n for n, _ in rows}), len(rows)))
if all(r.get("step") == 0 and r.get("set") == 1 and
       "map7_s03_3.c:5275" in str(r.get("cite")) for _, r in rows):
    ok("every row is step 0 / set 1 / the map7_s03_3.c:5275 cite")
else:
    bad("a row deviates from step 0 / set 1 / the :5275 cite")

# ---- B. the compiled table -------------------------------------------------
print("B. src/sh1_dms_dr_tab.h — k_semCChainRows kind 19 (compiled since W219)")
tab = open(os.path.join(ROOT, "src/sh1_dms_dr_tab.h")).read()
k19 = re.findall(r"\{\s*19,\s*0,\s*1,\s*NULL,\s*"
                 r'"src/maps/map7_s03/map7_s03_3\.c:5275[^"]*",\s*0\s*\}',
                 tab)
if len(k19) == 9:
    ok("k_semCChainRows carries the 9 kind-19 rows (a=1 Disable, step 0,"
       " guard 0, the :5275 cite)")
else:
    bad("k_semCChainRows carries %d kind-19 rows — expected 9" % len(k19))
if not re.search(r"\{\s*19,\s*-?\d+,\s*0,\s*NULL,", tab):
    ok("no kind-19 Enable row exists (the chain has no Enable site)")
else:
    bad("a kind-19 set-0 row was invented — the chain has no Enable")
if re.search(r"k_semCChainRows \+ \d+, 39,", tab):
    ok("the ending drivers' chain-row spans include the new row (nRows 39 — both W219 rows)")
else:
    bad("the per-driver nRows spans do not include the new row")

# ---- C. the fire side ------------------------------------------------------
print("C. src/sh1_dms.c — the case-19 arm + the chain-boot pass")
dms = open(os.path.join(ROOT, "src/sh1_dms.c")).read()
seg = dms[dms.index("sem_chain_row_fire(Sh1DmsPlayer"):]
seg = seg[:9000]
if "case 19:" in seg and "sem_lensflare_apply((int)r->a" in seg:
    ok("sem_chain_row_fire's case 19 -> sem_lensflare_apply((int)r->a, ...)")
else:
    bad("sem_chain_row_fire has no case-19 -> sem_lensflare_apply arm")
m = re.search(r"sh1_dms_chain_boot_rows\(Sh1DmsPlayer \*p,[\s\S]*?"
              r"for \(int i = 0; i < ch->nRows; i\+\+\) \{[\s\S]*?"
              r"if \(r->step == 0 && r->guard == 0\)", dms)
if m:
    ok("sh1_dms_chain_boot_rows still fires the step-0 guard-0 rows at"
       " attach — the row rides it")
else:
    bad("the chain-boot pass's step-0 guard-0 fire loop is gone")

# ---- D. the END law unchanged ---------------------------------------------
print("D. the END law — no forced Enable (the engine runs none)")
if "no LensFlare row in this" in dms:
    ok("the END block keeps the no-row honest print (unchanged by W219)")
else:
    bad("the END block's no-row law text was disturbed")

print("")
if fails:
    print("W219 CHAIN-LENSFLARE GATE: %d FAILURE(S)" % len(fails))
    sys.exit(1)
print("W219 CHAIN-LENSFLARE GATE: ALL PASS")
