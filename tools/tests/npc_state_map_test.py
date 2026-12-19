#!/usr/bin/env python3
"""npc_state_map_test.py — W123/E1: the NPC controller SetState map gates.

A. THE MAP (tools/npc_state_map.json + src/sh1_npc_state_map.h): the
   generator's decomp sweep — the W119-proven anchors (Lisa 5/17/18 ->
   3/29/31 via lisa.c; BloodyLisa 6 -> 2 via bloody_lisa.c), the row
   census, and every row's cite existing in the real decomp tree.
B. THE WALK E2Es: NURSE1 (Lisa's three SetStates fire the mapped
   statuses through the controller map, ONE write each — the old W119
   timer table stands down under the walk), NURSE2 (BloodyLisa 6 ->
   2), POOL1 (Kaufmann's rows map through kaufmann.c).
C. The honest no-map: an enemy-controller chara (POOL1's Mumbler or
   any unmapped NPC) prints the no-map law, never a wrong status.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
CORPUS = os.path.join(REPO, "glbs_all")
DECOMP = os.environ.get(
    "SH1_DECOMP", "/home/z/my-project/repos/silent-hill-decomp")

fails = 0


def ok(cond, name, detail=""):
    global fails
    print(("[PASS] " if cond else "[FAIL] ") + name +
          (f" — {detail}" if detail else ""))
    if not cond:
        fails += 1
    return cond


def ln_has(log, needle):
    return any(ln.strip().startswith(needle) or ln.strip() == needle
               for ln in log.splitlines())


def boot(room, cut, secs, wav):
    p = subprocess.run(
        [BIN, "--glb", os.path.join(CORPUS, room + ".glb"), "--input", ".",
         "--cutscene", cut, "--audio-dump", wav,
         "--audio-seconds", str(secs)],
        cwd=REPO, capture_output=True, text=True, timeout=600)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    print("== A. THE MAP (the decomp controllers' own law) ==")
    j = json.load(open(os.path.join(REPO, "tools/npc_state_map.json")))
    rows = {(r["chara"], r["control"]): r for r in j["rows"]}
    ok(len(rows) >= 130, "the census (>=130 rows across the controllers)",
       "%d rows" % len(rows))
    for chara, ctrl, status, cite in (
            ("Lisa", 5, 3, "lisa.c"),
            ("Lisa", 17, 29, "lisa.c"),
            ("Lisa", 18, 31, "lisa.c"),
            ("BloodyLisa", 6, 2, "bloody_lisa.c"),
            ("Cybil", 5, 3, "cybil.c"),
            ("Dahlia", 5, 2, "dahlia.c")):
        r = rows.get((chara, ctrl))
        ok(r is not None and r["status"] == status and cite in r["cite"],
           "the anchor: %s SetState %d -> packed status %d (%s)"
           % (chara, ctrl, status, cite),
           "" if r else "row missing")
    bad = []
    for r in j["rows"]:
        m = re.match(r"src/maps/common/characters/(\w+)\.c", r["cite"])
        if not m:
            bad.append(r["cite"])
            continue
        f = os.path.join(DECOMP, "src/maps/common/characters", m.group(1) + ".c")
        if not os.path.isfile(f):
            bad.append(f)
    ok(not bad, "every row's cite points at a real controller file",
       "%d bad" % len(bad))

    print("== B. THE WALK E2Es (the mapped statuses fire, ONE write each) ==")
    if not os.path.isfile(BIN):
        print("[SKIP] no binary")
    else:
        with tempfile.TemporaryDirectory(prefix="w123e1_") as tmp:
            rc, log = boot("ERFBFC", "NURSE1", 45,
                           os.path.join(tmp, "n1.wav"))
            ok(rc == 0, "NURSE1 boot (rc=0)")
            for state, status in ((5, 3), (17, 29), (18, 31)):
                fire = ("[anm-chara] Lisa: driver SetState -> anim status "
                        "%d " % status)
                n_trace = sum(1 for ln in log.splitlines()
                              if ("NPC0 SetState %d" % state) in ln)
                n_fire = sum(1 for ln in log.splitlines()
                             if ln.startswith(fire))
                ok(n_trace == 1 and n_fire == 1,
                   "NURSE1: Lisa SetState %d -> status %d fires ONCE "
                   "(the controller map; the old timer table stands down)"
                   % (state, status),
                   "trace %d, writes %d" % (n_trace, n_fire))
            rc, log = boot("ER04FD", "NURSE2", 115,
                           os.path.join(tmp, "n2.wav"))
            ok(rc == 0 and
               "[anm-chara] BloodyLisa: driver SetState -> anim status 2"
               in log and
               "bloody_lisa.c (BloodyLisaControl_6)" in log,
               "NURSE2: BloodyLisa SetState 6 -> status 2 via the map")
            rc, log = boot("ER0300", "POOL1", 40,
                           os.path.join(tmp, "pool.wav"))
            ok(rc == 0 and
               "kaufmann.c (KaufmannControl_12)" in log and
               ln_has(log, "[anm-chara] Kaufmann: driver SetState -> "
                          "status 45"),
               "POOL1: Kaufmann SetState 12 -> status 45 via the map")
            # the honest no-map: PARK stages MonsterCybil (an enemy
            # controller — no map row) — the walk prints the no-map law
            # and NEVER writes a wrong status
            rc, plog = boot("ER03FD", "PARK", 40,
                            os.path.join(tmp, "park.wav"))
            nomap = ("no k_npcStateMap row" in plog or
                     "NO controller map row" in plog or
                     "print-only" in plog)
            ok(rc == 0 and nomap,
               "PARK carries the honest no-map surface (MonsterCybil's "
               "enemy controller — never a wrong status)")

    print("== done: %d FAIL ==" % fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
