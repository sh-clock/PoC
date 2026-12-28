#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""w181_sdcall_hex_test.py — the SD_Call hex-literal extraction law gate.

THE BUG (the CS-S audit §B2, W181): the driver-semantics extractor's
`sd` id pattern `[A-Za-z_]\\w*|\\d+` matched the `0` of the C hex literal
`0x13` and then failed on `x13` before `\\s*\\)` — every hex-spelled
SD_Call site was DROPPED from the sweep:
  HP1F03   SD_Call(0x13)   map3_s00_2.c:444  — func_800D0CF8's DEFAULT
           clause (the cutscene END): the dialogue-XA stop that never
           fired (the sfxId-19 family's 31st row);
  HIDDEN1  SD_Call(0x13)   map7_s02_2.c:1804 — the pre-switch Pad skip
           gate (the walk's skipGates row already carries the xaStop
           side; the sweep row is data-only: step -2 never fires);
(the pattern also now accepts the C int suffix form `0x679U` — the
corpus's one suffixed site, out-of-corpus func_800E1398
map7_s02_2.c:2973 = Sfx_Unk1657 = 1657.)

THE LAW (silent-hill-decomp, read LIVE below, never hardcoded):
  SD_Call's task map   sd_call.c:105-149 — the HIGH-BYTE category
                      switch; task 19 < 256 -> SD_BranchCTRL.
  SD_BranchCTRL        sd_call.c:194-249 — case 19 ->
                      Sd_XaAudioStopTaskAdd (the XA stop; the 21->20->19
                      fall-through chains stop more); 0x13 == 19.

The map7_s03 MASTER chain's own two decimal SD_Call(19) rows + the
func_800E3D18 case-2 Sd_SfxStop trio are a SEPARATE law (build_chain
carried no sfxCall family) — they ride the follow-up w181-chain-sfx PR.

CHECKS:
  A. THE DECOMP LAW — the two hex sites + the task map read LIVE from
     the decomp source (the hex form, the guards, the default clause).
  B. THE PATTERN — the extractor's `sd` regex accepts the hex literal
     (0x13/0X13), the hex+U C-suffix form (0x679U) and the decimal/enum
     forms, and the id resolution turns `0x13` into 19.
  C. THE JSON ROWS — HP1F03's sfxCalls carries the (-1, 19) default-
     clause row citing :444; HIDDEN1's carries the (-2, 19) pre-switch
     row citing :1804.
  D. THE COMPILED TAB — HIDDEN1/HP1F03's k_semCSfx slices carry the
     new rows (the default-clause 19 family grows to >= 19 rows; the
     HIDDEN1 -2 row rides as data).
  E. THE C WALK — the per-driver -1 row fires through
     sem_default_sfx_rows at the terminal (the step==-1 loop); no fire
     site exists for step -2 (the pre-switch form is data-only).

Env: POC_REPO (default this file's repo root), SH1_DECOMP (default
<root>/../silent-hill-decomp; the checks skip with a notice when the
decomp is absent).  Exit 0 PASS / 1 FAIL.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get(
    "POC_REPO",
    os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))))
DEC = None
for cand in (os.environ.get("SH1_DECOMP", ""),
             os.path.join(os.path.dirname(REPO), "decomp"),
             os.path.join(os.path.dirname(REPO), "silent-hill-decomp")):
    if cand and os.path.isdir(os.path.join(cand, "src", "maps")):
        DEC = cand
        break

FAILS = []


def check(label, ok, detail=""):
    print(("[PASS] " if ok else "[FAIL] ") + label +
          ((" — %s" % detail) if detail and not ok else ""))
    if not ok:
        FAILS.append(label)


def read(path):
    with open(path, "r", errors="replace") as f:
        return f.read()


def line_of(path, n):
    return read(path).splitlines()[n - 1]


def main():
    sem = json.load(open(os.path.join(REPO, "tools",
                                      "driver_semantics.json")))
    drivers = sem["drivers"]

    # ---- A. THE DECOMP LAW (read LIVE) ---------------------------------
    if DEC:
        hp = os.path.join(DEC, "src/maps/map3_s00/map3_s00_2.c")
        m = re.search(r"default:\s*(.*?)\n    \}", read(hp), re.S)
        check("A1 HP1F03's default clause carries SD_Call(0x13)",
              bool(m) and "SD_Call(0x13);" in m.group(1),
              "map3_s00_2.c:444 (func_800D0CF8, the cutscene END)")

        hid = os.path.join(DEC, "src/maps/map7_s02/map7_s02_2.c")
        blk = "\n".join(line_of(hid, i) for i in range(1801, 1807))
        check("A2 HIDDEN1's pre-switch Pad gate carries SD_Call(0x13)",
              "Pad_ButtonClickedBind(skip)" in blk
              and "SD_Call(0x13);" in line_of(hid, 1804)
              and "SysWork_StateStepSet(0, 9);" in blk,
              "map7_s02_2.c:1801-1805 (func_800DE1FC's skip gate)")

        sd = read(os.path.join(DEC, "src/bodyprog/sound/sd_call.c"))
        check("A3 the task map: SD_Call routes <256 to SD_BranchCTRL",
              "SD_BranchCTRL(task);" in sd and
              re.search(r"case 19:\s*\n\s*Sd_XaAudioStopTaskAdd\(\);",
                        sd) is not None,
              "sd_call.c:105-149 + :228-230 — SD_Call(0x13) == the XA stop")
        u = os.path.join(DEC, "src/maps/map7_s02/map7_s02_2.c")
        check("A4 the one C-suffixed hex form is out-of-corpus",
              line_of(u, 2973).strip() == "SD_Call(0x679U);" and
              "func_800E1398" not in json.dumps(drivers),
              "map7_s02_2.c:2973 (func_800E1398) — 0x679 = Sfx_Unk1657")
    else:
        print("SKIP A (no decomp checkout found)")

    # ---- B. THE PATTERN -------------------------------------------------
    sys.path.insert(0, os.path.join(REPO, "tools"))
    import gen_driver_semantics as gds          # the extractor itself
    pat = gds.CALL_PATTERNS["sd"]
    for form in ("SD_Call(0x13)", "SD_Call(0X13)", "SD_Call(0x679U)",
                 "SD_Call( 19 )", "SD_Call(Sfx_Unk1611)"):
        check("B1 the sd pattern accepts %s" % form,
              pat.search(form + ";") is not None)
    m = pat.search("SD_Call(0x13);")
    check("B2 the hex capture resolves through int(tok, 0)",
          m is not None and int(m.group(1), 0) == 19,
          "got %r" % (m.group(1) if m else None))
    check("B3 the pattern still REJECTS non-literal tails (no over-match)",
          pat.search("SD_Call(id[i]);") is None)

    # ---- C. THE JSON ROWS ----------------------------------------------
    hp = drivers["HP1F03"]["sfxCalls"]
    check("C1 HP1F03's sfxCalls carries the default-clause 0x13 row",
          any(r.get("sfxId") == 19 and r.get("step") == -1 and
              "map3_s00_2.c:444" in r["cite"] for r in hp), str(hp))
    hid = drivers["HIDDEN1"]["sfxCalls"]
    check("C2 HIDDEN1's sfxCalls carries the pre-switch 0x13 row",
          any(r.get("sfxId") == 19 and r.get("step") == -2 and
              "map7_s02_2.c:1804" in r["cite"] for r in hid), str(hid))

    # ---- D. THE COMPILED TAB -------------------------------------------
    tab = read(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"))
    m = re.search(r"k_semCSfx\[\] = \{(.*?)\n\};", tab, re.S)
    rows = re.findall(r"\{\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),\s*(-?\d+)"
                      r"(?:,\s*-?\d+,\s*-?\d+)?\s*\}", m.group(1))
    neg = [(int(a), int(b), int(c), int(d)) for a, b, c, d in rows
           if int(a) < 0]
    check("D1 the tab's default-clause 19 rows gained HP1F03's (>= 19)",
          len([r for r in neg if r[2] == 19 and r[3] == 0]) >= 19,
          "got %d" % len([r for r in neg if r[2] == 19 and r[3] == 0]))
    check("D2 the tab carries HIDDEN1's pre-switch -2/19 row",
          any(r == (-2, 0, 19, 0) for r in neg))

    # ---- E. THE C WALK --------------------------------------------------
    dms = read(os.path.join(REPO, "src", "sh1_dms.c"))
    check("E1 the per-driver -1 rows fire at the terminal",
          "sem_default_sfx_rows" in dms and
          dms.count("sem_default_sfx_rows(p)") >= 2)
    check("E2 no step==-2 sfx dispatch exists (the pre-switch form is "
          "data-only; the pad path rides the skipGates xaStop side)",
          "s->step != -2" not in dms and
          re.search(r"semSfx\[i\];\s*\n.*?s->step != step", dms, re.S)
          is not None)

    print()
    if FAILS:
        print("FAILURES (%d): %s" % (len(FAILS), "; ".join(FAILS)))
        return 1
    print("ALL PASS — the SD_Call hex-literal law")
    return 0


if __name__ == "__main__":
    sys.exit(main())
