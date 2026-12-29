#!/usr/bin/env python3
"""W205-B — THE CROSS-MODULE HARNESS-STUB GATE (a pre-existing main
breakage, re-found on v33.379 after the sandbox loss).

THE DEFECT (main, from 2506fc0 + the W206/W207 extern growth):
sh1_dms.c externs three later-component families its callers in the
walk resolved nowhere in the harness link (the harnesses compile the
REAL src/sh1_dms.c but not the defining modules):
  1. the W199 UFO cutscene block (sh1_dms.c:867-874 — hold/arm/spawn/
     emitter_get/emitter_set/skip/count/ring_vy, defined in sh1_ufo.c);
  2. the W206 seed variants (sh1_dms.c:838-840 —
     sh1_anm_npc_set_status_seed / sh1_anm_npc_set_unlock, defined in
     sh1_anm.c);
  3. the W206 lightcon carrier (sh1_dms.c:7438 —
     sh1_cutscene_light_fixed_pose, defined in sh1_playback_selfview.c).
The harness runners' compile legs FAIL at ld ("undefined reference") —
the harness battery has been red since each family landed.

THE FIX: the verbatim-signature inert stubs in every affected harness
(the same law the older seams follow: cf. w198_leash_quant_harness.c's
real sh1_ufo.c include, the "no-sh1_anm.c link law" stubs). w156 keeps
its real sh1_ufo.c include and takes only the non-UFO trio.

Gate sections:
  A. the law — the extern declarations exist in sh1_dms.c; the
     definitions exist in their real modules; the harnesses carry the
     stubs.
  B. the compile — every harness that includes sh1_dms.c links clean.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import glob

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

fails = []
STUB_ALL = ["dms_dump_harness.c", "w161_animflag_fire_harness.c",
            "w181_cadence_walk_harness.c", "w192_default_spawn_harness.c"]
# these include the REAL src/sh1_anm.c (its own definitions of the seed
# variants are live): only the UFO family + the lightcon carrier stub
STUB_UFO_LIGHT = ["w190_animlock_pose_harness.c", "w198_anm_reject_harness.c",
                  "w198_anm_shiftmask_harness.c"]
# keeps its real sh1_ufo.c: only the W206 trio stubs
STUB_TRIO = ["w156_counter_walk_harness.c"]


def check(cond, msg):
    print(("  PASS  " if cond else "  FAIL  ") + msg)
    if not cond:
        fails.append(msg)


def read(path):
    with open(path, errors="ignore") as f:
        return f.read()


def main():
    print("A. the law (the externs + the definitions + the stubs)")
    dms = read(os.path.join(ROOT, "src/sh1_dms.c"))
    syms = ["sh1_ufo_cutscene_hold", "sh1_ufo_cutscene_arm",
            "sh1_ufo_cutscene_spawn", "sh1_ufo_cutscene_emitter_get",
            "sh1_ufo_cutscene_emitter_set", "sh1_ufo_cutscene_skip",
            "sh1_ufo_cutscene_count", "sh1_ufo_cutscene_ring_vy",
            "sh1_anm_npc_set_status_seed", "sh1_anm_npc_set_unlock",
            "sh1_cutscene_light_fixed_pose"]
    check(all(s in dms for s in syms),
          "the extern block carries the 11-symbol family (sh1_dms.c)")
    ufo = read(os.path.join(ROOT, "src/sh1_ufo.c"))
    check(all(s in ufo for s in syms[:8]),
          "the UFO definitions live in sh1_ufo.c (the real module)")
    anm = read(os.path.join(ROOT, "src/sh1_anm.c"))
    check("void sh1_anm_npc_set_status_seed(const char *charaName," in anm
          and "void sh1_anm_npc_set_unlock(const char *charaName," in anm,
          "the seed variants live in sh1_anm.c")
    sv = read(os.path.join(ROOT, "src/sh1_playback_selfview.c"))
    check("sh1_cutscene_light_fixed_pose" in sv,
          "the lightcon carrier lives in sh1_playback_selfview.c")
    for h in STUB_ALL:
        src = read(os.path.join(ROOT, "tools/tests", h))
        check("void sh1_ufo_cutscene_hold(void) {}" in src and
              "int32_t sh1_ufo_cutscene_ring_vy(int idx) { (void)idx; "
              "return 0; }" in src and
              "void sh1_anm_npc_set_status_seed(const char *charaName," in src
              and "void sh1_cutscene_light_fixed_pose(const int32_t posQ12[3],"
              in src,
              "%s carries the full 11-stub block" % h)
    for h in STUB_UFO_LIGHT:
        src = read(os.path.join(ROOT, "tools/tests", h))
        check('#include "sh1_anm.c"' in src and
              "void sh1_ufo_cutscene_hold(void) {}" in src and
              "void sh1_cutscene_light_fixed_pose(const int32_t posQ12[3],"
              in src and
              "void sh1_anm_npc_set_status_seed" not in src,
              "%s carries the UFO+lightcon stubs only (its real sh1_anm.c "
              "owns the seed variants)" % h)
    w190 = read(os.path.join(ROOT, "tools/tests",
                            "w190_animlock_pose_harness.c"))
    check("float g_mapdataPlaneY = -1e30f;" in w190 and
          "float sh1x_floor_at_engine(float x, float zEngine)" in w190,
          "w190 carries the sh1_mapdata.c pair (the datum + the floor probe "
          "— its own pre-existing link gap, closed with the same PR)")
    for h in STUB_TRIO:
        src = read(os.path.join(ROOT, "tools/tests", h))
        check('#include "sh1_ufo.c"' in src and
              "void sh1_anm_npc_set_status_seed(const char *charaName," in src
              and "void sh1_cutscene_light_fixed_pose(const int32_t posQ12[3],"
              in src,
              "%s keeps its real sh1_ufo.c + carries the W206 trio stubs" % h)

    print("\nB. the compile (every sh1_dms.c-including harness links clean)")
    harnesses = sorted(
        f for f in glob.glob(os.path.join(ROOT, "tools/tests/*harness.c"))
        if '#include "sh1_dms.c"' in read(f))
    check(len(harnesses) >= 10,
          "the harness census (%d sh1_dms.c-including harnesses)" %
          len(harnesses))
    for h in harnesses:
        name = os.path.basename(h)
        tmp = tempfile.mkdtemp(prefix="w205b_")
        try:
            for f in (glob.glob(os.path.join(ROOT, "src/*.c")) +
                      glob.glob(os.path.join(ROOT, "src/*.h"))):
                shutil.copy(f, tmp)
            shutil.copy(h, tmp)
            cc = subprocess.run(
                ["cc", "-O1", "-std=c99", "-I", tmp, "-o",
                 os.path.join(tmp, "t"), os.path.join(tmp, name), "-lm"],
                capture_output=True, text=True)
            check(cc.returncode == 0,
                  "%s compiles + links (%s)" %
                  (name, "OK" if cc.returncode == 0 else
                   (cc.stderr.strip().splitlines()[-1][:100]
                    if cc.stderr.strip() else "?")))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    print()
    if fails:
        print("W205-B GATE: %d FAILURE(S)" % len(fails))
        for f in fails:
            print("  - " + f)
        sys.exit(1)
    print("W205-B GATE: ALL PASS")


if __name__ == "__main__":
    main()
