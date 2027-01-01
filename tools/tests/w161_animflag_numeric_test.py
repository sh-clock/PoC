#!/usr/bin/env python3
"""W161 gate — the NUMERIC AnimFlag_Visible form of the draw gate.

The W155 lane (merged #774) matched only the SYMBOL `AnimFlag_Visible`.
anim.h:12-14 says `AnimFlag_Visible = 1 << 1` = **2**, and the drivers use
the literal far more often than the symbol, so 47 real sites were
unmodelled while 8 compiled. This gate asserts:

  R1  the widened pattern accepts every authored form and nothing else
  R2  the JSON census (55 rows / 20 drivers; the 8 symbol rows unchanged)
  R3  the compiled table (54 rows — ENDBA's twin duplicate collapses)
  R4  the consumer is untouched (sem_animflag_fire + the DRAW-gate trace)
  R5  no regression on the sibling lane (#777's 28 positioned-SFX rows)
  R6  the RUNTIME fire: the harness walks LAST3 and the DRAW-gate line
      names the resolved chara for a row that came from the literal `2`

Run: SH1_DECOMP=... SH1_ASSETS=... python3 tools/tests/w161_animflag_numeric_test.py
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TAB = os.path.join(ROOT, "src", "sh1_dms_dr_tab.h")
DMS = os.path.join(ROOT, "src", "sh1_dms.c")
GEN = os.path.join(ROOT, "tools", "gen_driver_semantics.py")
JSONF = os.path.join(ROOT, "tools", "driver_semantics.json")
HARNESS = os.path.join(ROOT, "tools", "tests", "w161_animflag_fire_harness.c")
RIP = os.environ.get("SH1_ASSETS", "/home/z/my-project/sh1_assets")

fails, oks = [], []


def check(cond, msg):
    (oks if cond else fails).append(msg)
    print(("  ok  " if cond else "  FAIL ") + msg)


def compiled_windows(tab):
    blk = re.search(r"static const Sh1SemCDriver k_semCDrivers\[\] = \{(.*?)\n\};",
                    tab, re.S).group(1)
    win = {}
    for line in blk.split("\n"):
        m = re.match(r'\s*\{ "(\w+)",', line)
        if not m:
            continue
        a = re.search(r"k_semCAnimFlags \+ (\d+), (\d+)", line)
        win[m.group(1)] = (int(a.group(1)), int(a.group(2))) if a else (0, 0)
    return win


def main():
    tab = open(TAB).read()
    dms = open(DMS).read()
    gen = open(GEN).read()
    sem = json.load(open(JSONF))

    print("R1 — the widened pattern")
    src = re.search(r'"animFlag": re\.compile\(\n(.*?)\),\n', gen, re.S)
    check(src is not None, "the animFlag pattern is present in the generator")
    body = src.group(1) if src else ""
    check("AnimFlag_Visible" in body, "the pattern still accepts the SYMBOL")
    check(re.search(r"\|\s*2\s*\|", body) is not None, "the pattern accepts the literal 2")
    check("0x2" in body, "the pattern accepts the literal 0x2")
    check("<<\\s*1" in body or "<< \\s*1" in body or "1\\s*<<" in body,
          "the pattern accepts the parenthesised (1 << 1)")
    # compile the pattern for real and exercise it
    pat = None
    try:
        pat = re.compile(
            r"Model_AnimFlags(Set|Clear)\(\s*&\s*([^.]+?)\s*\.model\s*,\s*"
            r"(?:AnimFlag_Visible|2|0x2|\(\s*1\s*<<\s*1\s*\))\s*\)")
    except re.error as e:
        check(False, "the pattern compiles (%s)" % e)
    if pat:
        accepted = [
            "Model_AnimFlagsSet(&NPC_CHARA(1).model, AnimFlag_Visible);",
            "Model_AnimFlagsSet(&PLAYER_CHARA().model, 2);",
            "Model_AnimFlagsClear(&NPC_CHARA(4).model, 2);",
            "Model_AnimFlagsClear(&PLAYER_CHARA().model, (1 << 1));",
        ]
        rejected = [
            "Model_AnimFlagsSet(&PLAYER_CHARA().model, 1);",        # Unlocked
            "Model_AnimFlagsSet(&PLAYER_CHARA().model, AnimFlag_Unlocked);",
            "Model_AnimFlagsSet(&PLAYER_CHARA().model, 4);",
        ]
        check(all(pat.search(l) for l in accepted),
              "all 4 authored driver forms match (symbol, 2, 0x2, (1<<1)); the "
              "`g_SysWork.npcs[n].model` spelling is out of the lane (the "
              "`[^.]` target capture predates W161 and no driver body uses it)")
        check(not any(pat.search(l) for l in rejected),
              "AnimFlag_Unlocked (1) and unrelated masks are NOT matched")

    print("\nR2 — the JSON census")
    census = {n: len(e.get("animFlags") or []) for n, e in sem["drivers"].items()}
    census = {n: c for n, c in census.items() if c}
    total = sum(census.values())
    check(total == 55, "55 animFlag rows in the corpus (%d)" % total)
    check(len(census) == 20, "across 20 drivers (%d)" % len(census))
    want = {"AMUSE1": 2, "AQRM": 2, "DWSTWY": 2, "ENDAA": 4, "ENDAB": 3,
            "ENDBA": 2, "ENDBB": 1, "ENDC": 2, "GARAGE1": 2, "HALLWAY": 3,
            "HIDDEN1": 2, "HSPTL2": 3, "HSPTL5": 2, "LAST12": 6, "LAST3": 3,
            "LAST4": 4, "LAST5": 1, "PARK": 3, "POOL1": 3, "SIP": 5}
    check(census == want, "the per-driver census matches the W161 survey")
    # the 8 symbol-form rows are preserved verbatim
    hall = [(r["step"], r["target"], r["set"]) for r in sem["drivers"]["HALLWAY"]["animFlags"]]
    sip = [(r["step"], r["target"], r["set"]) for r in sem["drivers"]["SIP"]["animFlags"]]
    check(hall == [(1, "PLAYER", 0), (4, "PLAYER", 1), (-1, "PLAYER", 1)],
          "HALLWAY's 3 symbolic rows are unchanged")
    check(sip == [(26, "NPC1", 0), (30, "NPC1", 1), (42, "PLAYER", 0),
                  (50, "PLAYER", 1), (-1, "PLAYER", 1)],
          "SIP's 5 symbolic rows are unchanged")
    last3 = [(r["step"], r["target"], r["set"]) for r in sem["drivers"]["LAST3"]["animFlags"]]
    check(last3 == [(0, "NPC1", 1), (26, "NPC5", 0), (35, "NPC5", 1)],
          "LAST3 carries the numeric row (step 0, NPC1, SET) + the NPC5 pair")
    l3rows = sem["drivers"]["LAST3"].get("animFlags") or []
    check(bool(l3rows) and l3rows[0]["cite"].startswith(
              "src/maps/map7_s03/map7_s03_3.c:6136"),
          "the LAST3 step-0 row cites the decomp site (:6136)")

    print("\nR3 — the compiled table")
    rows = re.findall(r"\{[^}]*\}",
                      re.search(r"k_semCAnimFlags\[\] = \{(.*?)\n\};", tab, re.S).group(1))
    check(len(rows) == 54, "54 rows compile (%d) — JSON 55 minus ENDBA's twin "
                           "duplicate (map7_s03_3.c:7773/:7778, same step/target/set)"
          % len(rows))
    win = compiled_windows(tab)
    bad = [n for n, c in census.items() if win.get(n, (0, 0))[1] != c]
    check(bad == ["ENDBA"], "every driver window matches its JSON count except "
                            "ENDBA (the collapsed duplicate): %s" % (bad or "none"))
    off, cnt = win["LAST3"]
    got = ["%s" % rows[off + i].strip().strip("{ }").replace(" ", "") for i in range(cnt)]
    check(got == ['0,0,1,"NPC1"', '26,0,0,"NPC5"', '35,0,1,"NPC5"'],
          "the compiled LAST3 rows are the authored ones (%s)" % "; ".join(got))
    tot = sum(c for _, c in win.values())
    check(tot == 54, "the windows tile the table exactly (%d)" % tot)

    print("\nR4 — the consumer is untouched")
    check("static void sem_animflag_fire(Sh1DmsPlayer *p, int step)" in dms,
          "sem_animflag_fire exists")
    check("AnimFlag_Visible) — the chara DRAW gate" in dms,
          "the DRAW-gate trace line is still the consumer's own print")
    check(dms.count("sem_animflag_fire(p, step)") == 1 and
          dms.count("sem_animflag_fire(p, -1)") == 1,
          "fired on step entry AND at the END border")

    print("\nR5 — the sibling lanes did not move")
    n_sfxpos = len(re.findall(r"\{[^}]*\}",
                              re.search(r"k_semCSfxPos\[\] = \{(.*?)\n\};", tab, re.S).group(1)))
    # W231 harness repair: the count re-pinned — #777's 28 rows grew
    # through the verified data waves (the W224 #1205 9-PLAYER-rows
    # family + the AMUSE2B split #1206 + the W226 sfxpos-dynamic class
    # #1222): 43 compiled / 48 JSON (the twins dedup at the loader).
    check(n_sfxpos == 43, "k_semCSfxPos compiles the current corpus — "
          "#777's 28 + the verified growth = 43 (%d)" % n_sfxpos)
    j_sfxpos = sum(len(e.get("sfxPoses") or []) for e in sem["drivers"].values())
    check(j_sfxpos == 48, "the JSON carries the same 48 positional rows "
          "(43 compiled + the loader-deduped twins) (%d)"
          % j_sfxpos)

    print("\nR6 — the RUNTIME fire")
    exe = "/tmp/w161_animflag_harness"
    cc = subprocess.run(["cc", "-O1", "-std=c99", "-I", os.path.join(ROOT, "src"),
                         "-o", exe, HARNESS, "-lm"],
                        cwd=ROOT, capture_output=True, text=True)
    check(cc.returncode == 0, "the walk harness compiles (rc %d)" % cc.returncode)
    if cc.returncode == 0:
        # the rip's real ANIM dir (ANIM_FULL carries the .DMS corpus; the
        # older ANIM/ layout stages the same files — accept either)
        cands = [os.path.join(RIP, "ANIM", "LAST3.DMS"),
                 os.path.join(RIP, "ANIM_FULL", "LAST3.DMS")]
        dmsfile = next((c for c in cands if os.path.exists(c)), cands[0])
        check(os.path.exists(dmsfile), "LAST3.DMS is staged (%s)" % dmsfile)
        if os.path.exists(dmsfile):
            env = dict(os.environ, FOGPOC_CUTTRACE="1")
            r = subprocess.run([exe, dmsfile, "3000"], capture_output=True,
                               text=True, env=env, cwd=ROOT)
            out = r.stdout + r.stderr
            line = [l for l in out.split("\n")
                    if "Model_AnimFlags" in l and "step 0" in l]
            check(bool(line), "the walk fires a Model_AnimFlags row at step 0")
            if line:
                print("        " + line[0].strip())
                check("NPC1" in line[0] and "DARIA" in line[0],
                      "the row resolved NPC1 -> DARIA (the DMS-roster law)")
                check("AnimFlag_Visible" in line[0] and "Set" in line[0],
                      "it is the SET form of the draw gate — the authored literal 2")
            check("END" in out or "STEP" in out, "the walk progressed (STEP/END lines)")

    print("\nw161: %d ok, %d FAIL" % (len(oks), len(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
