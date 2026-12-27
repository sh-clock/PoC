#!/usr/bin/env python3
"""w192_default_spawn_test.py — the W192 default-clause Chara_Spawn gate.

The bug (the W188 CS-8 finding, fixed end to end): the walk's step==-1
spawn rows (the extractor's default-clause sentinel) NEVER fired —
the case-entry fire matches `s->step == step` against the WALKED step
(0..N), and the switch's `default:` body runs at the step PAST the last
labeled case, so the -1 rows were dead data:

  PARK  map6_s04_2.c:1994-1995 — func_800E1D50's default clause:
        Chara_ProcessLoads() + Chara_Spawn(Chara_MonsterCybil, 0,
        Q12(26.5), Q12(108.5), Q12(1.0/32), 3): the post-cutscene boss
        (the compiled -1 row: x=108544 z=444416 rotY=128);
  OPEN  map0_s00_2.c:221-222 — MapEvent_CutsceneOpening's default
        clause: Chara_ProcessLoads() + Chara_Spawn(Chara_Cheryl, 0,
        Q12(-29.5), Q12(128.7), Q12(-0.3125), 1) — the hand-written
        walk had NO rows at all (the attach's early return loaded
        neither the embed nor the compiled tables; the W97 documented
        limitation kept her GLB unreachable past explicit --chara).

The engine fires the spawn on BOTH the skip and the natural END paths
(the call sits AFTER the if(skip)/else — map0_s00_2.c:196-223).

This gate (data + runtime):
  R1  the compiled table carries PARK's -1 row with the engine's exact
      position (k_semCSpawns, the W188 regen);
  R2  the JSON carries both sites' full rows (driver_semantics.json);
  R3  the walk source carries the three fire sites (sem_default_spawn_rows
      + the sem_end 2b call + the OPEN attach rows + the two OPEN END
      fires);
  R4  the RUNTIME fire, natural: the harness walks PARK and OPEN to the
      END and the recorder logs the spawn with the exact Q12 values +
      the slot bookkeeping (SLOT0);
  R5  the RUNTIME fire, skip: OPEN under FOGPOC_CUTSKIP=7 (the est-7
      window) fires the SAME spawn at the SKIP variant's END;
  R6  the OLD-CODE DISCRIMINATOR: the harness built from the BASE tree
      (git a422ff08, the #950 position law alone) shows NO spawn log
      and NO slot write on any path (the rows were dead data there).

The DMS fixtures: $SH1_ASSETS/ANIM/{PARK,OPEN}.DMS first, then the
owner's CDN (the #931 live-fetch precedent), then SKIP (the data checks
still gate).

Exit 0 PASS / 1 FAIL.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
RIP = os.environ.get("SH1_ASSETS", "/home/z/my-project/sh1_assets")
CDN = "https://cdn.storage-index.workers.dev"
TAB = os.path.join(ROOT, "src", "sh1_dms_dr_tab.h")
JSN = os.path.join(ROOT, "tools", "driver_semantics.json")
SRC = os.path.join(ROOT, "src", "sh1_dms.c")
HARNESS = os.path.join(ROOT, "tools", "tests", "w192_default_spawn_harness.c")

oks, fails = [], []


def check(ok, msg):
    (oks if ok else fails).append(msg)
    print("  %s  %s" % ("ok " if ok else "FAIL", msg))


def stage_dms(name):
    """the rip's ANIM dir first, the CDN's live fetch second, None last.
    The cached file keeps its own name — the walk's compiled/embed tables
    key on the file's BASE name (dms_base_name), so a renamed cache
    would silently arm the no-semantics fallback walk."""
    c = os.path.join(RIP, "ANIM", name)
    if os.path.exists(c):
        return c
    cachedir = os.path.join(tempfile.gettempdir(), "w192_cache")
    cache = os.path.join(cachedir, name)
    if os.path.exists(cache) and os.path.getsize(cache) > 0:
        return cache
    try:
        os.makedirs(cachedir, exist_ok=True)
        r = subprocess.run(
            ["curl", "-s", "-o", cache,
             "%s/?path=%%2Fsh1%%2FANIM%%2F%s&download=1" % (CDN, name)],
            capture_output=True, text=True, timeout=120)
        if r.returncode == 0 and os.path.exists(cache) and \
                os.path.getsize(cache) > 0:
            return cache
    except Exception:
        pass
    return None


def build_harness(srcdir, out):
    """compile the harness against SRCDIR (the REAL sh1_dms.c)"""
    import glob
    import shutil
    tmp = tempfile.mkdtemp(prefix="w192h_")
    for f in glob.glob(os.path.join(srcdir, "*.c")) + \
            glob.glob(os.path.join(srcdir, "*.h")):
        shutil.copy(f, tmp)
    shutil.copy(HARNESS, tmp)
    cc = subprocess.run(
        ["cc", "-O1", "-std=c99", "-I", tmp, "-o", out,
         os.path.join(tmp, "w192_default_spawn_harness.c"), "-lm"],
        capture_output=True, text=True)
    return cc.returncode == 0, cc.stderr


def main():
    print("w192: the default-clause Chara_Spawn fire (PARK + OPEN)")

    # R1 — the compiled row (the W188 regen carries the position)
    tab = open(TAB).read()
    # W196: the W187-union field order — rosterShared, hasPos(1), then
    # x/z/rotY, then stateStep/spawnFlags (the #964 payload union)
    m = re.search(r"\{ -1, 0, 0, 0, 1, (\d+), (\d+), (-?\d+), (\d+), "
                  r"\d+, " r'"Chara_MonsterCybil" \}', tab)
    check(m is not None, "the compiled PARK -1 row carries the position "
          "(k_semCSpawns)")
    if m:
        x, z, r, st = (int(m.group(1)), int(m.group(2)),
                       int(m.group(3)), int(m.group(4)))
        check((x, z, r, st) == (108544, 444416, 128, 3),
              "the row is Q12(26.5), Q12(108.5), Q12(1/32), stateStep 3 — "
              "spawn.c:111-115/:96 / map6_s04_2.c:1995 (got %d,%d,%d,%d)"
              % (x, z, r, st))

    # R2 — the JSON rows (both sites)
    import json
    with open(JSN) as f:
        sem = json.load(f)
    pk = [r for r in sem["drivers"]["PARK"]["spawns"] if r["step"] == -1]
    op = [r for r in sem["drivers"]["OPEN"]["spawns"] if r["step"] == -1]
    check(len(pk) == 1 and pk[0]["chara"] == "Chara_MonsterCybil" and
          (pk[0]["x"], pk[0]["z"], pk[0]["angle"]) == (108544, 444416, 128),
          "the JSON PARK -1 row (func_800E1D50, default)")
    check(len(op) == 1 and op[0]["chara"] == "Chara_Cheryl" and
          (op[0]["x"], op[0]["z"], op[0]["angle"]) == (-120832, 527155, -1280),
          "the JSON OPEN -1 row (MapEvent_CutsceneOpening, default)")

    # R3 — the source carries the law (the fire family + the three sites)
    src = open(SRC).read()
    check("static void sem_default_spawn_rows" in src,
          "sem_default_spawn_rows exists (the -1 fire family)")
    check(src.count("sem_default_spawn_rows(p);") == 3,
          "the three fire sites: sem_end 2b + the OPEN walk's skip END + "
          "natural END (got %d)" % src.count("sem_default_spawn_rows(p);"))
    check("ss->xQ12 = -120832;" in src and "ss->rotYQ312 = -1280;" in src,
          "the OPEN attach rows carry the engine's exact Cheryl writes")

    # R4/R5/R6 — the runtime drives (the past-end probe: the harness
    # ticks PAST the END — the engine's SetNext(Gameplay) ends the event
    # FOR GOOD, so every drive asserts SPAWNCOUNT == 1)
    park = stage_dms("PARK.DMS")
    open_ = stage_dms("OPEN.DMS")
    if not park or not open_:
        print("  SKIP (no %s staged — the data checks still gate)" %
              ("PARK.DMS" if not park else "OPEN.DMS"))
        print("\nw192: %d ok, %d FAIL" % (len(oks), len(fails)))
        return 0 if not fails else 1

    okc, err = build_harness(os.path.join(ROOT, "src"), "/tmp/w192h_fix")
    check(okc, "the branch harness compiles")
    if not okc:
        print(err[:800])
        return 1

    def drive(args, env2=None):
        e = dict(os.environ, **env2) if env2 else None
        r = subprocess.run(["/tmp/w192h_fix"] + args,
                           capture_output=True, text=True, env=e)
        return r.stdout + r.stderr

    # PARK — the natural END (the semantics walk)
    out = drive([park, "8000"])
    check("SPAWN at MonsterCybil x=108544 z=444416 rotY=128" in out,
          "PARK: the default-clause MonsterCybil spawn fires at the walk "
          "END with the engine's exact values")
    check("SLOT0 MonsterCybil" in out,
          "PARK: the first-free-slot write (spawn.c:79-101) — NPC0")
    check("SPAWNCOUNT 1" in out, "PARK: exactly ONE fire (the past-end "
          "probe — nothing fires after the END)")
    check(re.search(r"END \d+", out) is not None, "PARK: the walk ends")

    # OPEN — the natural END (the hand-written sub-machine)
    out = drive([open_, "8000"])
    check("SPAWN at Cheryl x=-120832 z=527155 rotY=-1280" in out,
          "OPEN (natural): the default-clause Cheryl spawn fires at the "
          "sub-machine's END")
    check("SLOT0 Cheryl" in out, "OPEN (natural): NPC0 = Cheryl")
    check("SPAWNCOUNT 1" in out, "OPEN (natural): exactly ONE fire")

    # OPEN — the SKIP variant (the engine fires the spawn on BOTH paths)
    out = drive([open_, "8000"], {"FOGPOC_CUTSKIP": "7"})
    check("SPAWN at Cheryl x=-120832 z=527155 rotY=-1280" in out,
          "OPEN (skip, FOGPOC_CUTSKIP=7): the default clause's shared "
          "tail fires the SAME spawn (map0_s00_2.c:221-222)")
    check("the SKIP variant" in out, "OPEN (skip): the SKIP END marker")
    check("SPAWNCOUNT 1" in out, "OPEN (skip est 7): exactly ONE fire")

    # OPEN — the EARLY-skip window (est 4/6, timer < 26: the V2 fleet's
    # double-fire probe — the pre-state-7 phase re-derive used to undo
    # the skip's drvPhase-99 latch the same tick and the re-run's
    # natural END fired the spawn a SECOND time: two actors, NPC0+NPC1)
    out = drive([open_, "8000"], {"FOGPOC_CUTSKIP": "4"})
    check("SPAWNCOUNT 1" in out,
          "OPEN (EARLY skip est 4, timer < 26): exactly ONE fire — the "
          "re-derive guard holds the latch (the engine's SetNext ends "
          "the event for good)")
    nsl = out.count("SLOTLIVE")
    check(nsl == 1 and "SLOTLIVE 0 Cheryl" in out,
          "OPEN (early skip): the actor takes NPC0 alone (no duplicate — "
          "%d live slot(s))" % nsl)

    # R6 — the OLD-CODE discriminator: the BASE tree (the #950 head)
    # carries the dead rows — its harness shows NO spawn on any path.
    base = subprocess.run(
        ["git", "-C", ROOT, "rev-parse", "--verify",
         "a422ff08^{commit}"], capture_output=True, text=True)
    if base.returncode == 0:
        tdir = tempfile.mkdtemp(prefix="w192base_")
        arc = subprocess.run(["git", "-C", ROOT, "archive", "a422ff08"],
                              stdout=subprocess.PIPE)
        subprocess.run(["tar", "-x", "-C", tdir], input=arc.stdout)
        # the harness + its recorder is a passive probe — safe on the base
        import shutil
        shutil.copy(HARNESS, tdir)
        okb, err = build_harness(os.path.join(tdir, "src"), "/tmp/w192h_base")
        check(okb, "the base harness compiles (the #950 head)")
        if okb:
            dead = True
            for args, env2 in (([park, "8000"], None),
                               ([open_, "8000"], None),
                               ([open_, "8000"], {"FOGPOC_CUTSKIP": "7"})):
                e = dict(os.environ, **env2) if env2 else None
                rr = subprocess.run(["/tmp/w192h_base"] + args,
                                    capture_output=True, text=True, env=e)
                o2 = rr.stdout + rr.stderr
                if "SPAWN at" in o2 or "SLOT0 Cheryl" in o2 or \
                        "SLOT0 MonsterCybil" in o2:
                    dead = False
            check(dead, "the OLD-CODE discriminator: the base (#950 head) "
                  "fires NO default-clause spawn on any path (the -1 rows "
                  "were dead data)")
    else:
        print("  SKIP (the base commit a422ff08 not present — the "
              "discriminator's git archive)")

    print("\nw192: %d ok, %d FAIL" % (len(oks), len(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
