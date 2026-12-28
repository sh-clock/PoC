#!/usr/bin/env python3
"""W199b — the flagWrite rows' GUARD (the W183-E1b compile dropped it).

THE LAW (silent-hill-decomp, read live): the driver fns' own
Savegame_EventFlagSet/Clear sites ride their case bodies' guards — the
headless walk (the W127 all-flags-FALSE law) must take the same branch
every other guarded family takes (sem_guard_pass, the branch law
guard_class: 1 = a flag-TRUE component, the loud reject). The live site
that proved the defect: UFO5's case-0 four-stone conjunction

    if (Savegame_EventFlagGet(EventFlag_456) &&
        Savegame_EventFlagGet(EventFlag_457) &&
        Savegame_EventFlagGet(EventFlag_458) &&
        Savegame_EventFlagGet(EventFlag_459))
    {
        Savegame_EventFlagSet(EventFlag_469);   // map6_s02_2.c:419
    }

Under flags-FALSE the engine NEVER sets 469 — but the W183-E1b compile
dropped the guard text entirely (the Sh1SemCFlagWrite struct carried no
guard field; sem_flagwrite_fire_group checked nothing), so the headless
walk set 469 at step 0: an engine-impossible state (469-TRUE forces case
10 -> 12 at map6_s02_2.c:512-519; the walk's stepSet rows correctly took
the flags-FALSE 10 -> 11 — the two reads disagreed on the same flag).

THE FIX: the compile carries guard_class(guard) on every row (the same
classifier the other families ride, gen_cutscene_drivers.py:436) + the
fire sites (sem_enter_step's group + sem_end's -1 rows) check
sem_guard_pass. The unguarded writes (UFO5's EventFlag_417 at :435, the
AQRM/PARK case-0 rows) keep firing.

KNOWN RESIDUAL (documented, NOT this PR): UFO5's EventFlag_412 write
sits in the case-9 step-EXIT tail (`Event_WaitTimer(Q12(2.5f), false);
if (g_SysWork.sysStateSteps[0] != 9) { Set(412); }`, map6_s02_2.c:501-
506) — a `steps != N`-tail form the guard classifier loud-rejects
(class 4): it never fires in the headless walk (inert — nothing else
reads 412 there; the UFO-ending slideshow's own reader is fn1, which
the flags-false walk ends before). The correct handling is the
k_semCExits step-exit family (a kind-3 flagwrite exit) — the next PR's
surface.

GATES:
  A) the compiled table: the 469 row carries guard 1; the 417 row
     guard 0; the guarded-class census (12 rows with class 1-6).
  B) the generator round trip: the table regenerates byte-identically.
  C) the E2E (the staged RSU01FF fixture, or the CDN-built one): the
     UFO5 walk SKIPS the 469 write at step 0 (the trace's "guard branch
     not taken") and still FIRES the unguarded 417.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)   # tools/ -> the repo root

DEC = os.environ.get("SH1_DECOMP",
                      "/home/z/my-project/repos/silent-hill-decomp")
TAB = os.path.join(os.path.dirname(REPO_ROOT), "src",
                 "sh1_dms_dr_tab.h")
GEN = os.path.join(os.path.dirname(HERE), "gen_cutscene_drivers.py")

fails = []


def check(name, ok, detail=""):
    print("%-4s %s%s" % ("ok" if ok else "FAIL", name,
                         (" — " + detail) if detail else ""))
    if not ok:
        fails.append(name)


def main():
    src = open(TAB, encoding="utf-8").read()
    # ---- A: the table rows -------------------------------------------------
    m469 = re.search(r"\{ 0, 0, 0, 469, (\d+) \}", src)
    m417 = re.search(r"\{ 0, 0, 0, 417, (\d+) \}", src)
    check("A1 the UFO5 469 row compiles with the guard field", m469)
    check("A2 469's guard class is 1 (the four-stone conjunction, the"
          " loud reject)", m469 and m469.group(1) == "1",
          m469.group(1) if m469 else "?")
    check("A3 417's guard class is 0 (unguarded — still fires)",
          m417 and m417.group(1) == "0", m417.group(1) if m417 else "?")
    guarded = re.findall(
        r"\{ -?\d+, -?\d+, \d, -?\d+, ([1-6]) \}", src)
    check("A4 the guarded-class census (12 rows carry a live guard "
          "class)", len(guarded) == 12, "found %d" % len(guarded))
    # the struct carries the field
    check("A5 Sh1SemCFlagWrite carries the guard field",
          "int8_t op; int32_t flagIdx; int8_t guard; } Sh1SemCFlagWrite"
          in src)

    # ---- B: the regen round trip ------------------------------------------
    with tempfile.TemporaryDirectory() as td:
        before = open(TAB, "rb").read()
        env = dict(os.environ)
        env["SH1_DECOMP"] = DEC
        r = subprocess.run([sys.executable, GEN],
                           cwd=os.path.dirname(REPO_ROOT),
                           env=env, capture_output=True, text=True,
                           timeout=300)
        check("B1 gen_cutscene_drivers.py runs clean", r.returncode == 0,
              r.stderr[-200:] if r.returncode else "")
        after = open(TAB, "rb").read()
        check("B2 the table regenerates byte-identically",
              before == after)
        if before != after:
            open(os.path.join(td, "diff.txt"), "wb").write(
                b"--- before\n" + before + b"\n--- after\n" + after)

    # ---- C: the E2E ---------------------------------------------------------
    glb = None
    for c in ("/home/z/my-project/glbs_ufo/RSU01FF.glb",
              os.path.join(REPO_ROOT, "glbs_all", "RSU01FF.glb")):
        if os.path.isfile(c):
            glb = c
            break
    if glb is None:
        print("skip C (no staged RSU01FF fixture — the CDN build path)")
    else:
        env = dict(os.environ)
        env["FOGPOC_CUTTRACE"] = "1"
        r = subprocess.run(
            [os.path.join(os.path.dirname(REPO_ROOT), "fog_poc"),
             "--glb", glb,
             "--cutscene", "UFO5.DMS", "--shot", "t=20"],
            cwd=os.path.dirname(REPO_ROOT), env=env,
            capture_output=True, text=True,
            timeout=600)
        out = r.stdout + r.stderr
        check("C1 the walk runs", r.returncode == 0)
        skipped = re.search(r"step 0: Savegame_EventFlagSet\(EventFlag_"
                            r"469\) — the guard branch not taken "
                            r"\(class 1", out)
        check("C2 the 469 write is SKIPPED under flags-false (the "
              "engine's own conjunction law)", bool(skipped))
        fired = re.search(r"step 0: Savegame_EventFlagSet\(EventFlag_"
                          r"417\) — the case body's own flag write "
                          r"\(the compiled row\)", out)
        check("C3 the unguarded 417 write still FIRES", bool(fired))
        wrong = re.search(r"step 0: Savegame_EventFlagSet\(EventFlag_"
                          r"469\) — the case body's own flag write", out)
        check("C4 the OLD behavior (469 fired unconditionally) is gone",
              wrong is None)

    print("\n%d checks, %d FAIL" % (12 - len(fails) + (0 if glb else -4),
                                    len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
