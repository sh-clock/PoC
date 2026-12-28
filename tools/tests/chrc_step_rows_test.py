#!/usr/bin/env python3
"""chrc_step_rows_test.py — W137: the CHRC rows sit on their own steps.

THE LAW: func_800CED88 (map2_s01_2.c:197-490) copies the step first and
switches on the copy: `step = g_SysWork.sysStateSteps[0]; switch (step)`.
The extractor knew only `switch (g_SysWork.sysStateSteps[0])`, so it filed
every row of the cutscene under "before the switch" (step -2).  No step
ever matched: no message, no voice line, no wait, one second per step.

Reads the decomp's own case labels, by a parser that shares no code with
the extractor, and compares them with the compiled table and with the JSON
the embedder reads.  No GLB needed.

Usage: python3 tools/tests/chrc_step_rows_test.py
Env: SH1_DECOMP.  Exit 0 PASS / 1 FAIL / 2 no decomp.
"""
import json
import os
import re
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DECOMP = os.environ.get("SH1_DECOMP", os.path.join(
    os.path.dirname(REPO), "silent-hill-decomp"))
SRC = os.path.join(DECOMP, "src", "maps", "map2_s01", "map2_s01_2.c")
fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                          (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


if not os.path.isfile(SRC):
    print("no decomp at %s (SH1_DECOMP)" % DECOMP)
    sys.exit(2)

# ------------------------------------------------ the source's own cases
text = open(SRC, errors="ignore").read()
body = text[text.index("void func_800CED88(void)"):]
body = body[body.index("switch (step)"):body.index("\n}\n")]
body = body[:body.index("if (step < 15)")]            # the post-switch tail
truth = {"msgs": [], "waits": [], "charaStates": [], "awaitAnims": [],
         "fades": []}
WHO = {"&PLAYER_CHARA()": "PLAYER", "&dahliaChara": "NPC0"}
case = None
for line in body.split("\n"):
    m = re.match(r"\s*case (\w+):", line)
    if m:
        case = 31 if m.group(1) == "EventState_Skip" else int(m.group(1))
    elif re.match(r"\s*default:", line):
        case = -1
    m = re.search(r"Event_DisplayMapMsgWithAudio\((\w+),", line)
    if m:
        truth["msgs"].append((case, int(m.group(1), 0)))
    m = re.search(r"Event_WaitTimer\(Q12\(([\d.]+)f\)", line)
    if m:
        truth["waits"].append((case, int(float(m.group(1)) * 4096)))
    m = re.search(r"CharaAnimCmd_SetState, ([&\w()]+), (\d+)", line)
    if m:
        truth["charaStates"].append((case, WHO[m.group(1)], int(m.group(2))))
    m = re.search(r"CharaAnimCmd_AwaitAnimEnd, ([&\w()]+),", line)
    if m:
        truth["awaitAnims"].append((case, WHO[m.group(1)]))
    m = re.search(r"Event_ScreenFadeCmd\(\w+, (\w+),", line)
    if m:
        truth["fades"].append((case, m.group(1) == "true"))
check("the source has the switch on the copy", len(truth["msgs"]) == 12,
      "%d messages, %d waits" % (len(truth["msgs"]), len(truth["waits"])))

# ------------------------------------------------ the JSON (the embed)
drv = json.load(open(os.path.join(REPO, "tools",
                                  "driver_semantics.json")))["drivers"]
e = drv["CHRC"]
got = {"msgs": [(r["step"], r["msgIdx"]) for r in e["msgs"]],
       "waits": [(r["step"], r["seconds"]) for r in e["waits"]],
       "charaStates": [(r["step"], r["target"], r["state"])
                        for r in e["charaStates"]],
       "awaitAnims": [(r["step"], r["target"]) for r in e["awaitAnims"]],
       "fades": [(r["step"], r["fadeOut"]) for r in e["fades"]]}
for fam, want in truth.items():
    check("driver_semantics.json: CHRC %s" % fam, got[fam] == want,
          "%d rows" % len(want) if got[fam] == want else
          "got %s, source %s" % (got[fam], want))

# ------------------------------------------------ the compiled table
tab = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"),
           encoding="utf-8", errors="ignore").read()


def rows(array):
    lines = re.search(r"%s\[\] = \{\n(.*?)\n\};" % array, tab,
                      re.S).group(1).split("\n")
    m = re.search(r'\{ "CHRC", k_semCDisp.*?%s \+ (\d+), (\d+)' % array, tab)
    off, n = int(m.group(1)), int(m.group(2))
    return [[v.strip(' "') for v in l.strip(" {},").split(",")]
            for l in lines[off:off + n]]


check("compiled table: CHRC messages",
      [(int(r[0]), int(r[2])) for r in rows("k_semCMsgs")] == truth["msgs"])
check("compiled table: CHRC waits",
      [(int(r[0]), int(float(r[2]) * 4096 + 0.01))
       for r in rows("k_semCWaits")]
      == truth["waits"])
check("compiled table: CHRC animation states",
      # W175 (f32f17c) inserted int8_t playbackGate as field 4 of
      # Sh1SemCState (src/sh1_dms_dr_tab.h:1032-1034: {int16 step,
      # fnGroup, state; int8_t playbackGate; char target[12]}) — the
      # target moved from r[3] to r[4]; this reader was never re-pointed
      # and the gate went RED at every HEAD since (r[3] read the gate
      # byte 0, never "PLAYER"/"NPC0").
      [(int(r[0]), r[4], int(r[2])) for r in rows("k_semCStates")]
      == truth["charaStates"])

# no other driver has an in-case row stranded before its switch
FAMS = ("msgs", "waits", "charaStates", "awaitAnims", "spawns")
stray = ["%s %s" % (n, f) for n, d in sorted(drv.items()) for f in FAMS
         if any(r.get("step") == -2 for r in d.get(f) or [])]
check("no driver has messages, waits, animations or spawns before its "
      "switch", not stray, ", ".join(stray))

print()
if fails:
    print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL PASS — the CHRC rows sit on their own steps")
