#!/usr/bin/env python3
"""step_data_waits_test.py — W137: the waits UFO1-4 count by hand.

THE LAW: case 9 adds g_DeltaTime to g_SysWork.sysStateStepData[0] and
leaves once it has counted enough — `if (... > Q12(6.0f))` in UFO1/UFO2,
Q12(1.8f) in UFO4, and a switch on `... / Q12(0.1f)` whose default clause
(the first value past case 59) leaves in UFO3.  The extractor used to read
the increment as an immediate fall-through, so the UFO never flew off.

Reads the compiled table and the decomp source; no GLB needed.

Usage: python3 tools/tests/step_data_waits_test.py
Env: SH1_DECOMP.  Exit 0 PASS / 1 FAIL.
"""
import os
import re
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DECOMP = os.environ.get("SH1_DECOMP", os.path.join(
    os.path.dirname(REPO), "silent-hill-decomp"))
fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                          (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


tab = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"),
           encoding="utf-8", errors="ignore").read()


def rows(array, driver):
    body = re.search(r"%s\[\] = \{\n(.*?)\n\};" % array, tab, re.S).group(1)
    lines = [l.strip(" {},").split(",") for l in body.split("\n")]
    span = re.search(r'\{ "%s", .*?%s \+ (\d+), (\d+)' % (driver, array), tab)
    off, n = int(span.group(1)), int(span.group(2))
    return [[float(v) for v in l] for l in lines[off:off + n]]


SITES = {"UFO1": ("map1_s03/map1_s03.c", 1548, 6.0),
         "UFO2": ("map4_s05/map4_s05.c", 454, 6.0),
         "UFO3": ("map5_s01/map5_s01.c", 897, (60 * 409 - 1) / 4096.0),
         "UFO4": ("map6_s01/map6_s01_2.c", 827, 7372 / 4096.0)}
for name, (path, line, want) in SITES.items():
    got = [r[2] for r in rows("k_semCWaits", name) if r[0] == 9]
    check("%s case 9 waits %.4f s" % (name, want),
          len(got) == 1 and abs(got[0] - want) < 1e-6, "got %s" % got)
    check("%s case 9 is no immediate fall-through" % name,
          9 not in [r[0] for r in rows("k_semCStepInc", name)])
    src = os.path.join(DECOMP, "src", "maps", path)
    if os.path.isfile(src):
        text = open(src, errors="ignore").read().split("\n")[line - 1]
        check("%s: the site is %s:%d" % (name, path, line),
              "sysStateStepData[0]" in text, text.strip())

print()
if fails:
    print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL PASS — the hand-counted waits")
