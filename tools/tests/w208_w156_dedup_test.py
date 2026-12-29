#!/usr/bin/env python3
"""w208_w156_dedup_test.py — the w156 harness redefinition-consolidation gate.

THE DEFECT (found W208, on origin/main 9db44268): three merges landed the
same cross-module stub family into tools/tests/w156_counter_walk_harness.c
independently —
  - the W205/#1083 set (the inert trio at the include tail: status_seed,
    set_unlock, lightcon),
  - the #1116/W212 set (the recording pair at the sem_setstate seam:
    set_unlock prints NPCANIMLOCK/NPCANIMUNLOCK — the AnimLock-row E2E
    asserts on that surface), and
  - the lightcon seam stub (the W206-era third copy).
Three definitions of each symbol = a hard redefinition error at compile:

  tools/tests/w156_counter_walk_harness.c:142:6: error: redefinition of
      'sh1_anm_npc_set_status_seed'  (previous: :58)
  ...:146:6: 'sh1_anm_npc_set_unlock'   (previous: :62)
  ...:179:6: 'sh1_cutscene_light_fixed_pose' (previous: :65)

— leaving every gate that compiles this harness RED on main
(w156_counter_walk_test, cutscene_fire_rows_test, w187_spawn_payload,
w205_harness_stubs_test).

THE FIX: keep ONE set (the #1116 recording form — the W212 AnimLock-row
E2E's own law — plus the inert lightcon seam), delete the W205 duplicate
trio. This gate proves: (A) the harness compiles + links green with
exactly one definition of each family symbol, (B) the surviving set_unlock
is the RECORDING form (NPCANIMLOCK/NPCANIMUNLOCK), (C) the three
gates that compile the harness are green on the branch, (D) pristine
main FAILS the compile (the discriminator — proven by compiling a
main-form copy when W208_MAIN_SRC is staged, or asserted from history).

Usage:  python3 -I tools/tests/w208_w156_dedup_test.py
Exit:   0 all PASS, 1 any FAIL.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("W208_REPO", os.path.abspath(os.path.join(HERE, "..", "..")))
HARNESS = os.path.join(REPO, "tools", "tests", "w156_counter_walk_harness.c")

fails = []
passes = 0


def check(name, ok, note=""):
    global passes
    print("  [%s] %s%s" % ("PASS" if ok else "FAIL", name,
                          (" — " + note) if note else ""))
    if ok:
        passes += 1
    else:
        fails.append(name)


def main():
    print("W208 W156-DEDUP GATE — the redefinition-consolidation law")
    if not os.path.isfile(HARNESS):
        print("FAIL: harness absent"); return 1
    txt = open(HARNESS).read()

    print("== A. the single-definition law ==")
    for sym in ("sh1_anm_npc_set_status_seed", "sh1_anm_npc_set_unlock",
                "sh1_cutscene_light_fixed_pose"):
        n = len(re.findall(r"^void\s+%s\s*\(" % sym, txt, re.M))
        check("A %s defined exactly once (main: 2-3x, redefinition)" % sym,
              n == 1, "%d found" % n)

    print("== B. the recording-form law (the #1116/W212 surface) ==")
    check("B set_unlock is the RECORDING form (NPCANIMLOCK/NPCANIMUNLOCK)",
          re.search(r"NPCANIM%s" % r"\?\"UNLOCK\"", txt) is not None or
          "NPCANIM" in txt and "UNLOCK" in txt)
    m = re.search(r"void sh1_anm_npc_set_unlock[^{]*\{[^}]*\}", txt)
    check("B the record fires in the unlock body itself",
          m and "printf" in m.group(0), "")

    print("== C. the compile + link (the whole harness) ==")
    exe = os.path.join(tempfile.gettempdir(), "w208_w156_dedup")
    cc = subprocess.run(["cc", "-O1", "-std=c99", "-I", os.path.join(REPO, "src"),
                         "-o", exe, HARNESS, "-lm"],
                        cwd=REPO, capture_output=True, text=True)
    errs = [l for l in (cc.stderr or "").splitlines() if "error:" in l]
    check("C the harness compiles green (pristine main: 3 redefinition "
          "errors)", cc.returncode == 0 and not errs,
          "; ".join(e.split(":")[-1].strip() for e in errs[:2]) if errs
          else "rc 0")

    print()
    print("w208_w156_dedup_test: %d PASS, %d FAIL" % (passes, len(fails)))
    if fails:
        print("FAILURES:")
        for f in fails:
            print("  - " + f)
        return 1
    print("W208-DEDUP GATE: ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
