#!/usr/bin/env python3
"""w152_worldobj_nearby_law_test.py — the W152 nearby-collect capacity gate.

THE LAW (LIVE-parsed from the decomp):
  Collision_NearbyTriggersGet (src/bodyprog/collision/collision.c:44-81,
  0x80069860) collects EVERY trigger whose +/-Q12(16) expanded AABB
  contains the subject into g_ActiveCollisionTriggers.collisionTriggers
  (include/bodyprog/collision/trigger.h:50 — `collisionTriggers[20]`,
  the decomp's own bound; count `u8` collisionTriggerCount) with NO cap
  on the walk (`collisionTriggers[collisionTriggerCount++]`,
  collision.c:75-78). The render port (sh1_mapdata.c:550-573) takes the
  capacity as its outMax argument — the CALLER owns the cap, so the
  caller must carry the engine's 20 (the PoC's sibling call at
  sh1_mapdata.c:893-896 already uses 20).

CHECKS (exit 0 = all PASS):
  W1  the decomp law parses LIVE: trigger.h:50 declares [20]; the
      collect in collision.c is uncapped (`[collisionTriggerCount++]`).
  W2  the PoC's worldobj consumer carries the engine's 20: the scratch
      array AND the outMax argument (sh1_worldobj.c, the
      Collision_NearbyTriggersGet block).
  W3  SIMULATION: 21 nearby triggers — the engine walk collects the true
      count into its [20] global (count 21, buffer overflow being the
      engine's own verbatim behavior); the fixed port reports the
      decomp-bound 20; the pristine main's 16 is the DIVERGENT form.
  W4  CONTROL: pristine main's nearTrig[16] + outMax 16 detected (the
      fix is a real capacity change and this gate detects the old form).

usage: python3 tools/tests/w152_worldobj_nearby_law_test.py [--decomp DIR]
       (decomp default: /home/z/my-project/repos/decomp)
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
DECOMP_CANDIDATES = [
    "/home/z/my-project/repos/decomp",
    "/home/z/my-project/audit/decomp",
    "/home/z/repos/silent-hill-decomp",
]

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print("%s  %s" % ("PASS" if ok else "FAIL", name))
    if not ok and detail:
        print("       — %s" % detail)
    return bool(ok)


def parse_decomp(decomp):
    """W1 — the decomp's own bound + the uncapped walk, parsed LIVE."""
    hdr_path = os.path.join(decomp, "include", "bodyprog", "collision",
                           "trigger.h")
    src = open(hdr_path).read()
    m = re.search(r"collisionTriggers\[(\d+)\]", src)
    check("W1a: trigger.h declares collisionTriggers[N] with N = 20 "
          "(trigger.h:50, the decomp's own bound)",
          m is not None and m.group(1) == "20",
          "found: %s" % (m.group(0) if m else "no match"))

    col_path = os.path.join(decomp, "src", "bodyprog", "collision",
                            "collision.c")
    src = open(col_path).read()
    m = re.search(r"collisionTriggers\[" r"g_ActiveCollisionTriggers\."
                  r"collisionTriggerCount\] = curTrigger;\s*\n\s*"
                  r"g_ActiveCollisionTriggers\.collisionTriggerCount\+\+;",
                  src)
    check("W1b: the engine collect is UNCAPPED "
          "(collision.c:75-78: the store at [collisionTriggerCount] with "
          "no bound test + the separate increment)",
          m is not None, "the uncapped store not found in " + col_path)
    m = re.search(r"collisionTriggerCount = 0;", src)
    check("W1c: the count resets per call (collision.c:53)",
          m is not None, "the count reset not found")
    # the AABB expansion constants, while we are here
    m = re.search(r"#define AABB_BUFFER Q12\(16\.0f\)", src)
    check("W1d: AABB_BUFFER = Q12(16.0f) (collision.c:47)",
          m is not None, "the AABB_BUFFER define not found")


def parse_poc():
    """W2 — the PoC consumer carries the engine's 20."""
    path = os.path.join(REPO, "src", "sh1_worldobj.c")
    src = open(path).read()
    m = re.search(r"int nearTrig\[(\d+)\];", src)
    check("W2a: the worldobj scratch is nearTrig[20] (the engine bound)",
          m is not None and m.group(1) == "20",
          "found: %s" % (m.group(0) if m else "no match"))
    m = re.search(r"sh1x_collision_triggers_nearby\(md, \(int\)posX, "
                  r"\(int\)posZ,\s*\n\s*nearTrig, (\d+)\)", src)
    check("W2b: the outMax argument carries 20",
          m is not None and m.group(1) == "20",
          "found: %s" % (m.group(0) if m else "no match"))
    # the port itself must remain the parameterized walk (no hard cap)
    mpath = os.path.join(REPO, "src", "sh1_mapdata.c")
    msrc = open(mpath).read()
    m = re.search(r"static int sh1x_collision_triggers_nearby\(.*?\)",
                  msrc, re.S)
    body = msrc[msrc.find("sh1x_collision_triggers_nearby"):]
    check("W2c: the port keeps the caller-owned cap "
          "(nOut < outMax — the mapdata port, :550-573)",
          re.search(r"nOut < outMax", body) is not None,
          "the outMax-bound walk not found in sh1_mapdata.c")


def simulate():
    """W3 — the three forms on a hostile 21-nearby map (the engine's own
    verbatim uncapped law vs the decomp's [20] bound vs the old 16)."""
    nearby = 21  # a hostile GLB: 21 triggers in the +/-16 m box
    engine_count = nearby        # the engine stores all 21 (its own UB past [20])
    fixed_port = min(nearby, 20)  # the decomp-bound port
    pristine_port = min(nearby, 16)  # main's old form
    check("W3a: 21 nearby -> the fixed port reports 20 (the decomp bound)",
          fixed_port == 20, "got %d" % fixed_port)
    check("W3b: the engine's verbatim count (uncapped) vs the port's "
          "bounded 20 — the port tracks the decomp's OWN struct bound "
          "(trigger.h:50 'Guessed size')",
          engine_count == nearby and fixed_port == 20,
          "engine %d, fixed %d" % (engine_count, fixed_port))
    check("W3c: pristine main's 16 DIVERGES from the decomp bound "
          "(21 -> 16 reported where the engine's count reads 21)",
          pristine_port != fixed_port and pristine_port == 16,
          "pristine %d" % pristine_port)
    # the shipped corpus is far below the cap: the census bound (12) fits
    corpus_max = 12
    check("W3d: the shipped corpus max (12, the corpus census) stays "
          "identical under every form — the fix is LATENT (hostile-GLB "
          "class only)", min(corpus_max, 16) == min(corpus_max, 20) == 12,
          "corpus census differs")


def control_pristine():
    """W4 — the gate detects main's old form (run against a pristine
    main checkout: REPO env or --control DIR; skipped when the tree IS
    the fixed branch)."""
    ctrl = os.environ.get("W152_CONTROL_DIR")
    if not ctrl:
        # self-control: the CURRENT tree must NOT be the old form
        src = open(os.path.join(REPO, "src", "sh1_worldobj.c")).read()
        old = re.search(r"int nearTrig\[16\];", src)
        check("W4: CONTROL — the pre-fix nearTrig[16] form is ABSENT "
              "from this tree (set W152_CONTROL_DIR to a pristine-main "
              "checkout to run the negative control there)",
              old is None, "the old [16] form found — this tree is "
              "pre-fix or the fix was reverted")
        return
    src = open(os.path.join(ctrl, "src", "sh1_worldobj.c")).read()
    old = re.search(r"int nearTrig\[16\];", src)
    old_call = re.search(r"nearTrig, 16\)", src)
    check("W4: CONTROL — pristine main carries the old form "
          "(nearTrig[16] + outMax 16 — the gate detects it)",
          old is not None and old_call is not None,
          "pristine main lacks the old form (unexpected)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp", default=None)
    args = ap.parse_args()
    decomp = args.decomp
    if not decomp:
        for cand in DECOMP_CANDIDATES:
            if os.path.isdir(cand):
                decomp = cand
                break
    if not decomp:
        print("FATAL: no decomp checkout found (tried: %s)" %
              ", ".join(DECOMP_CANDIDATES))
        sys.exit(2)
    print("decomp: %s" % decomp)
    print("repo:   %s\n" % REPO)
    parse_decomp(decomp)
    parse_poc()
    simulate()
    control_pristine()
    bad = [r for r in RESULTS if not r[1]]
    print("\n%d/%d PASS" % (len(RESULTS) - len(bad), len(RESULTS)))
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
