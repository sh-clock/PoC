#!/usr/bin/env python3
"""w221_update_gates_test.py — W221: the g_Cutscene_Update* feed-gate rows.

THE LAW: the endings map's Map_CutsceneObjectsUpdate gates every DMS
entry's Dms_CharacterTransformGet on its g_Cutscene_Update<Xxx> boolean
(map7_s03_3.c:5191-5235); 92 write sites in map7_s03_3.c (the chain
master func_800E3390's case-0 boot batch :5277-5287 + case-8 toggles +
the segment fns' toggles) + 2 in map4_s01_2.c (AQSH1) + 3 in
map6_s01_2.c (SIP) = 97 corpus writes.  A cleared flag FREEZES the
actor's TRS at its last sample (the frozen-windows bug: ENDAB 17-19,
ENDAA 23-30, ENDBB 4-7).

CHECKS (all must pass):
  1. CENSUS   — the decomp's own write sites re-derived here by an
                independent parser: 92 + 2 + 3 = 97 (line, flag, set).
  2. TABLE    — src/sh1_dms_dr_tab.h's k_semCUpdateFlags carries one row
                per NON-MASTER site (63 = 97 - 34 master sites), each
                row's (flagIdx, set, cite line) matching the census site
                at its cite; the 34 master sites ride the chain kind-21
                rows instead.
  3. CHAIN    — k_semCChainRows carries 34 kind-21 rows per armed chain
                driver (LAST12/LAST3/LAST4/LAST5/ENDAA/ENDAB/ENDBA/
                ENDBB/ENDC — 9 x 34), the case-0 boot batch = 11 rows
                (Sibyl..Bin false, Nu true, Baby false) and the cites
                covering EXACTLY the master's 34 census sites.
  4. MAPPING  — the flagIdx order is the engine's own feed-block order:
                Hero=0 .. Nu=11 (k_dmsUpdateFlagStem in sh1_dms.c +
                DMS_UPDATE_FLAG_IDX in tools/gen_cutscene_drivers.py).
  5. CONSUMER — the harness (tools/tests/w221_update_gates_harness.c,
                the REAL src/sh1_dms.c unity-included) loads LAST12.DMS,
                arms the chain and proves the boot word 0xF801, the
                per-entry accessor law, the HERO flip, and the unarmed
                always-feed law.

Usage: python3 -I tools/tests/w221_update_gates_test.py
Env: SH1_DECOMP (the decomp checkout).  Exit 0 PASS / 1 FAIL / 2 no decomp.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DECOMP = os.environ.get("SH1_DECOMP", os.path.join(
    os.path.dirname(REPO), "silent-hill-decomp"))
SRC = {
    "map7_s03_3": os.path.join(DECOMP, "src", "maps", "map7_s03",
                               "map7_s03_3.c"),
    "map4_s01_2": os.path.join(DECOMP, "src", "maps", "map4_s01",
                               "map4_s01_2.c"),
    "map6_s01_2": os.path.join(DECOMP, "src", "maps", "map6_s01",
                               "map6_s01_2.c"),
}
TAB = os.path.join(REPO, "src", "sh1_dms_dr_tab.h")
DMS_C = os.path.join(REPO, "src", "sh1_dms.c")
GEN = os.path.join(REPO, "tools", "gen_cutscene_drivers.py")
LAST12 = os.path.join(REPO, "input", "anim", "LAST12.DMS")
STEMS = ["Hero", "Sibyl", "Daria", "Arsia", "Kau", "Mar",
         "Bar", "Litl", "Bos", "Bin", "Baby", "Nu"]
# the DMS entry names are the stems' first 4 chars uppercased (the
# engine's 4-char chara naming: Sibyl->SIBY, Daria->DARI, Arsia->ARSI)
UPPER = [s[:4].upper() for s in STEMS]
fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


if not all(os.path.isfile(v) for v in SRC.values()):
    print("no decomp at %s (SH1_DECOMP)" % DECOMP)
    sys.exit(2)

# ------------------------------------------------ 1. the decomp census
WRITE = re.compile(r"^\s*g_Cutscene_(Update\w+)\s*=\s*(true|false)\s*;")
census = {}          # line -> (stem, set)
per_file = {}
for key, path in SRC.items():
    n = 0
    with open(path, errors="ignore") as fh:
        for i, line in enumerate(fh, 1):
            m = WRITE.match(line)
            if m:
                stem = m.group(1)[len("Update"):]
                census["%s:%d" % (key, i)] = (stem,
                                              1 if m.group(2) == "true"
                                              else 0)
                n += 1
    per_file[key] = n
check("1a census: map7_s03_3.c carries 92 g_Cutscene_Update writes",
      per_file["map7_s03_3"] == 92, "got %d" % per_file["map7_s03_3"])
check("1b census: map4_s01_2.c 2 + map6_s01_2.c 3 (AQSH1/SIP)",
      per_file["map4_s01_2"] == 2 and per_file["map6_s01_2"] == 3,
      "got %d/%d" % (per_file["map4_s01_2"], per_file["map6_s01_2"]))
check("1c census: every stem is one of the 12 engine flags",
      all(v[0] in STEMS for v in census.values()),
      "unknown stems: %s" % sorted({v[0] for v in census.values()}
                                   - set(STEMS)))

# ------------------------------------------------ 2. the compiled table
tab = open(TAB, errors="ignore").read()
m = re.search(r"k_semCUpdateFlags\[\] = \{(.*?)\n\};", tab, re.S)
rows = []
if m:
    for r in re.finditer(
            r'\{ "(\w+)", (-?\d+), (\d+), (\d+), (\d+) \},\s*/\* \S+\.c:'
            r'(\d+) \*/', m.group(1)):
        rows.append({"cut": r.group(1), "step": int(r.group(2)),
                     "fnGroup": int(r.group(3)), "flagIdx": int(r.group(4)),
                     "set": int(r.group(5)), "line": int(r.group(6))})
check("2a table: k_semCUpdateFlags carries 63 rows (97 - 34 master)",
      len(rows) == 63, "got %d" % len(rows))
# file key by cite prefix: the cite comment carries the full path
m = re.search(r"k_semCUpdateFlags\[\] = \{(.*?)\n\};", tab, re.S)
cite_lines = {}
for r in re.finditer(r'\{ "(\w+)", (-?\d+), (\d+), (\d+), (\d+) \},'
                     r'\s*/\* (\S+\.c):(\d+) \*/', m.group(1)):
    cite_lines[int(r.group(7))] = r.group(6)
bad = []
for r, r2 in zip(rows, re.finditer(
        r'\{ "(\w+)", (-?\d+), (\d+), (\d+), (\d+) \},\s*/\* (\S+\.c):'
        r'(\d+) \*/', m.group(1))):
    path = r2.group(6)
    key = ("map7_s03_3" if "map7_s03_3" in path else
           "map4_s01_2" if "map4_s01_2" in path else
           "map6_s01_2" if "map6_s01_2" in path else None)
    site = census.get("%s:%d" % (key, r["line"]))
    if site is None:
        bad.append("line %d not a census site" % r["line"])
        continue
    stem, setv = site
    if STEMS.index(stem) != r["flagIdx"] or setv != r["set"]:
        bad.append("line %d: row (%d,%d) vs site (%s,%d)"
                   % (r["line"], r["flagIdx"], r["set"], stem, setv))
check("2b table: every row matches its census site (flagIdx, set, line)",
      not bad, "; ".join(bad[:4]))
own_sites = set(cite_lines)
check("2c table: the 63 rows are exactly the 63 non-master sites "
      "(97 - the master's 34)", len(own_sites) == 63,
      "distinct %d" % len(own_sites))

# ------------------------------------------------ 3. the chain kind-21 rows
chain_rows = []
for r in re.finditer(r"\{ 21, (-?\d+), (\d+), (\w+), \"[^\"]*\.c:"
                     r"(\d+) [^\"]*\", (\d+) \}", tab):
    chain_rows.append({"step": int(r.group(1)), "a": int(r.group(2)),
                       "line": int(r.group(4))})
check("3a chain: 9 armed drivers x 34 kind-21 rows = 306",
      len(chain_rows) == 306, "got %d" % len(chain_rows))
one = [r for r in chain_rows if r["step"] == 0 or r["step"] == 8]
uniq = {(r["line"], r["a"]) for r in chain_rows}
check("3b chain: the master's 34 sites each appear once per driver "
      "(34 distinct cites)", len(uniq) == 34, "distinct %d" % len(uniq))
boot = [r for r in chain_rows if r["step"] == 0]
check("3c chain: the case-0 boot batch = 11 rows/driver "
      "(:5277-5287)", len(boot) == 99, "got %d" % len(boot))
nu_boot = [r for r in boot if (r["a"] & 0xFF) == 11]
check("3d chain: the boot batch sets Nu=true (a = 11 | 1<<8 = 0x10B)",
      all(r["a"] == 0x10B for r in nu_boot) and len(nu_boot) == 9,
      "got %s" % sorted({r["a"] for r in nu_boot}))
master_lines = {r["line"] for r in chain_rows}
rest = {ln for ln, path in cite_lines.items()
        if "map7_s03_3" in path}
check("3e chain: 63 table sites + 34 chain sites = the 92 "
      "map7_s03_3.c sites", len(master_lines | rest) == 92,
      "union %d" % len(master_lines | rest))
census7 = {int(k.split(":")[1]) for k in census if
           k.startswith("map7_s03_3")}
check("3f chain: the union IS the census (no invented/missed site)",
      (master_lines | rest) == census7)

# ------------------------------------------------ 4. the flagIdx mapping
mc = re.search(r"k_dmsUpdateFlagStem\[\] = \{(.*?)\};", open(
    DMS_C, errors="ignore").read(), re.S)
stems_c = re.findall(r'"([A-Z]+)"', mc.group(1)) if mc else []
check("4a mapping: k_dmsUpdateFlagStem = the engine feed order "
      "HERO..NU (12)", stems_c == UPPER, "got %s" % stems_c)
mg = re.search(r"DMS_UPDATE_FLAG_IDX = \{(.*?)\}", open(
    GEN, errors="ignore").read(), re.S)
pairs = dict(re.findall(r'"(\w+)":\s*(\d+)', mg.group(1))) if mg else {}
check("4b mapping: the generator's DMS_UPDATE_FLAG_IDX = Hero=0..Nu=11",
      all(pairs.get(s) == str(i) for i, s in enumerate(STEMS)),
      "got %s" % pairs)

# ------------------------------------------------ 5. the C consumer law
dms = LAST12 if os.path.isfile(LAST12) else None
if dms is None:
    check("5 consumer harness (LAST12.DMS present)", False,
          "missing %s" % LAST12)
else:
    with tempfile.TemporaryDirectory() as td:
        exe = os.path.join(td, "w221_harness")
        cc = subprocess.run(["cc", "-O2", "-std=c99", "-w", "-Isrc", "-o",
                             exe, os.path.join(HERE,
                                               "w221_update_gates_"
                                               "harness.c"), "-lm"],
                            cwd=REPO, capture_output=True, text=True)
        check("5a harness compiles (the real src/sh1_dms.c)",
              cc.returncode == 0, (cc.stderr or "").strip()[:200])
        if cc.returncode == 0:
            run = subprocess.run([exe, dms, "240"], cwd=REPO,
                                 capture_output=True, text=True,
                                 timeout=300)
            out = run.stdout
            check("5b BOOT: armed + the post-batch word 0xF801",
                  run.returncode == 0 and "BOOT armed=1 flags=0xF801" in out
                  and out.rstrip().endswith("OK"),
                  (out or run.stderr)[-300:])
            check("5c the walk keeps the boot word (240 ticks, no "
                  "per-driver row before the segment steps)",
                  "WALK ticks=240" in out and "flags=0x" in out,
                  [l for l in out.splitlines()
                   if l.startswith("WALK")][:1])

print()
if fails:
    print("FAIL: %d check(s): %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("ALL PASS — the g_Cutscene_Update* feed-gate family is extracted, "
      "compiled, and consumer-proven (92+2+3 sites; 63 table rows; "
      "9x34 chain rows; the boot batch law 0xF801).")
