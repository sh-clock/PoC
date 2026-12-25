#!/usr/bin/env python3
"""embed_row_fields_test.py — W137: the embedder drops no field the loader
reads.

THE LAW: a cutscene must play the same from the room GLB and from the
compiled table.  tools/glb_dms_embed.py copies the rows of
driver_semantics.json field by field, so a field it does not name is lost
on the GLB route only.  That happened to `timerGuardQ12`: ENDC case 12 fades
out only once g_Cutscene_Timer has passed 375 (map7_s03_3.c:7966-7969).
Without the guard the fade starts at once and the scene ends 11.7 s early.

For every row family this takes the keys the C loader asks for (out of
src/sh1_dms.c) and compares them, row by row, between the JSON and what the
embedder writes.  No GLB, disc or decomp needed.

Usage: python3 tools/tests/embed_row_fields_test.py
Exit 0 PASS / 1 FAIL.
"""
import json
import os
import re
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))
import glb_dms_embed as emb  # noqa: E402

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                          (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


sem = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json")))
src = open(os.path.join(REPO, "src", "sh1_dms.c"), encoding="utf-8",
           errors="ignore").read()
# `guard` is translated to a class number on purpose (guardcls)
TRANSLATED = {"guard"}
FAMS = ("charaStates", "spawns", "waits", "sfxCalls", "timerSteps", "fades",
        "stepInc", "stepReset", "dmsReads", "charaClears", "awaitAnims",
        "timerSets", "vibPlays")
for fam in FAMS:
    # the loop that reads the family is the block that asks for `step`
    keys = set()
    for m in re.finditer(r'jarr\(drv, "%s"\)' % fam, src):
        block = src[m.start():src.find("jarr(drv, ", m.end())]
        got = set(re.findall(r'\bj(?:int|intb|num|str)\(\w+, "(\w+)"',
                             block))
        if "step" in got:
            keys = got - TRANSLATED
            break
    lost, rows = [], 0
    for name, entry in sorted(sem["drivers"].items()):
        out = emb.semantics_fields(name, sem)[fam]
        rows += len(out)
        if len(out) != len(entry.get(fam) or []):
            lost.append("%s: %d rows of %d" % (name, len(out),
                                               len(entry.get(fam) or [])))
            continue
        for a, b in zip(entry.get(fam) or [], out):
            for k in keys:
                if a.get(k) is not None and a[k] != b.get(k):
                    lost.append("%s step %s: %s %s -> %s" % (
                        name, a.get("step"), k, a[k], b.get(k)))
    check("%s: %d rows keep %s" % (fam, rows, ", ".join(sorted(keys))),
          keys and not lost, "; ".join(lost[:4]))
guarded = [(n, r["step"], r["timerGuardQ12"]) for n in sem["drivers"]
           for r in emb.semantics_fields(n, sem)["fades"]
           if r.get("timerGuardQ12") is not None]
check("ENDC case 12 fades past 375 (map7_s03_3.c:7966)",
      guarded == [("ENDC", 12, 375 * 4096)], str(guarded))

print()
if fails:
    print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL PASS — the embed carries every field the loader reads")
