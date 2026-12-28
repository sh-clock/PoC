#!/usr/bin/env python3
"""w207_endsnow_test.py — W207 ENDSNOW gate: the END-family weather wiring.

THE LAW (the owner's user bug #1's remaining body — the weather/Particle_
EnvironmentSet sequences the W197 record left unwired):
  func_800E787C (ENDAA/ENDAB, map7_s03_3.c:7253): the pre-switch pair
    if (g_SysWork.sysStateSteps[0] == 31) Particle_EnvironmentSet(2, 127);   :7259-7262
    if (g_SysWork.sysStateSteps[0] >= 31) WeatherParticle_SystemUpdate(      :7264-7267
        0, g_SavegamePtr->mapIdx, g_SysWork.sysStateSteps[0] != 31);
  func_800E86BC (ENDBA/ENDBB, map7_s03_3.c:7660): the same pair at step 8
    (:7666-7673). The >= arm fires EVERY TICK from the gate step (the
    arg3 = steps[0] != gate step — the ONE case-0 re-init tick at the gate
    step itself, the default case every tick after).
  Particle_EnvironmentSet (particle.c:3733+) = the recipe re-pack (arg1 127
  keeps the draw case; arg0 2 = snow + wind; E0CB0 + the D0A60 merge);
  WeatherParticle_SystemUpdate(0, mapIdx, 0) = the case-0 re-init (the
  recipe sync, the lock re-arm, SnowInit, NO draw — particle.c:186-423);
  WeatherParticle_SystemUpdate(0, mapIdx, 1) = the default case (the
  transition driver + WeatherParticle_Update — the UPDATE IS THE DRAW —
  + the beyond-banks zero, particle.c:425-635; on MAP7_S03 the automatic
  per-tick call is DISABLED — game_sys_states.c:166-169 — the driver's own
  call is the ONLY tick source).

CHECKS:
  A. THE LIVE DECOMP CENSUS — both sites verbatim from the decomp source
     (the enclosing fns, the gate steps, the args, the >= per-tick arms).
  B. THE GENERATED ROWS == the census (tools/driver_semantics.json's
     weathers[] for ENDAA/ENDBA: envSet (2,127) entry + sysUpdate tick
     forms; the corpus bound: no other driver carries weather rows).
  C. THE E2E — the ENDAA walk (room ER03FD) fires EnvironmentSet(2,127)
     EXACTLY ONCE at step 31 + the case-0 SystemUpdate at 31 + the
     per-tick SystemUpdate(1) from step 32 (>= 2 fires); the OLD-code
     discriminator: the pristine-main binary fires ZERO of all three.

Run: SH1_DECOMP=<decomp> python3 tools/tests/w207_endsnow_test.py
  Env: SH1_DECOMP (default /home/z/my-project/repos/decomp), CORPUS (the
  dir holding glbs_all/; default the repo), CC. The ER03FD room GLB +
  DMS embeds are auto-built when absent (the w197_vfxwire staging law).
Exit 0 PASS / 1 FAIL.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("ENDSNOW_REPO",
                      os.path.abspath(os.path.join(HERE, "..", "..")))
DECOMP = os.environ.get("SH1_DECOMP",
                        "/home/z/my-project/repos/decomp")
CORPUS = os.environ.get("CORPUS", REPO)
BIN = os.path.join(REPO, "fog_poc")
GLB = os.path.join(CORPUS, "glbs_all", "ER03FD.glb")
MAIN_BIN = os.path.abspath(os.path.join(REPO, "..", "PoC", "fog_poc"))

fails = 0


def check(name, ok, detail=""):
    global fails
    if not ok:
        fails += 1
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" +
          (f" — {detail}" if detail else ""))


def text_of(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def stage_corpus():
    """The w197_vfxwire staging law: build the room GLB (ONE room per
    invocation) + the DMS embeds when absent."""
    if os.path.isfile(GLB):
        return
    glbs_all = os.path.dirname(GLB)
    os.makedirs(glbs_all, exist_ok=True)
    rip = os.environ.get(
        "SH1_ASSETS", "/home/z/my-project/sh1_assets")
    r = subprocess.run([sys.executable,
                        os.path.join(REPO, "tools", "ipd2gltf.py"),
                        "--input", rip,
                        "--output", glbs_all, "--rooms", "ER03FD",
                        "--audio", "all"], capture_output=True, text=True)
    if r.returncode:
        print(f"[SKIP] C: ER03FD build failed: {r.stderr[-200:]}")
        return
    subprocess.run([sys.executable,
                    os.path.join(REPO, "tools", "glb_dms_embed.py")],
                   cwd=CORPUS, capture_output=True, text=True)


def run_walk(binpath, out_path):
    env = dict(os.environ, FOGPOC_STEPTRACE="1", FOGPOC_VERBOSE="1")
    with tempfile.TemporaryDirectory(prefix="w207es_") as tmp:
        with open(out_path, "w") as out_f:
            subprocess.run(["stdbuf", "-o0", "-e0", binpath,
                            "--glb", GLB, "--cutscene", "ENDAA", "--no-hud",
                            "--audio-dump", os.path.join(tmp, "w.wav"),
                            "--audio-seconds", "75"],
                           cwd=CORPUS, stdout=out_f,
                           stderr=subprocess.STDOUT, text=True, timeout=420,
                           env=env)


def main():
    print("=" * 72)
    print("W207-ENDSNOW: THE END-FAMILY WEATHER WIRING")
    print("=" * 72)

    print("== A. THE LIVE DECOMP CENSUS ==")
    src = os.path.join(DECOMP, "src/maps/map7_s03/map7_s03_3.c")
    if not os.path.isfile(src):
        print(f"[SKIP] A: no decomp at {DECOMP}")
    else:
        t = text_of(src)
        lines = t.splitlines()

        def fn_of(n):
            last = "?"
            for i in range(min(n, len(lines))):
                if re.match(r"(void|static\s+\S+)\s+func_\w+\(", lines[i]):
                    last = lines[i]
            return last

        siteA = t.count("Particle_EnvironmentSet(2, 127);")
        check("A1 both EnvironmentSet(2,127) sites present (ENDAA :7260 + "
              "ENDBA :7667)", siteA == 2, f"count {siteA}")
        check("A2 the ENDAA gate step == 31 with the per-tick >= arm + "
              "the != step-arg (map7_s03_3.c:7259-7267)",
              "if (g_SysWork.sysStateSteps[0] == 31)" in t and
              "g_SysWork.sysStateSteps[0] != 31" in t)
        check("A3 the ENDAA site's enclosing fn is func_800E787C (:7253)",
              "func_800E787C" in fn_of(7260))
        check("A4 the ENDBA site's enclosing fn is func_800E86BC (:7660)",
              "func_800E86BC" in fn_of(7667))
        check("A5 the ENDBA gate step == 8 (:7665-7673)",
              re.search(r"sysStateSteps\[0\] == 8\)\s*\n\s*\{\s*\n\s*"
                        r"Particle_EnvironmentSet\(2, 127\)", t) is not None)

    print("== B. THE GENERATED ROWS ==")
    sem_path = os.path.join(REPO, "tools", "driver_semantics.json")
    if not os.path.isfile(sem_path):
        check("B0 driver_semantics.json exists", False)
    else:
        sem = json.load(open(sem_path))
        drvs = sem["drivers"]

        def rows_of(name):
            return [r for r in drvs.get(name, {}).get("weathers", [])]

        endaa = rows_of("ENDAA")
        endba = rows_of("ENDBA")
        env_a = [r for r in endaa if r.get("form") == "envSet"]
        sys_a = [r for r in endaa if r.get("form") != "envSet"]
        env_b = [r for r in endba if r.get("form") == "envSet"]
        sys_b = [r for r in endba if r.get("form") != "envSet"]
        check("B1 ENDAA envSet row: (2,127) entry-fire at step 31, "
              "func_800E787C, live cite",
              len(env_a) == 1 and env_a[0]["arg0"] == 2 and
              env_a[0]["arg1"] == 127 and env_a[0]["step"] == 31 and
              env_a[0]["repeat"] == "entry" and
              "map7_s03_3.c:7260" in env_a[0]["cite"],
              json.dumps(env_a))
        check("B2 ENDAA sysUpdate row: the per-tick form at step >= 31 "
              "(the != step-arg), live cite",
              len(sys_a) == 1 and sys_a[0]["step"] == 31 and
              "map7_s03_3.c:7265" in sys_a[0]["cite"],
              json.dumps(sys_a))
        check("B3 ENDBA envSet row: (2,127) entry-fire at step 8, "
              "func_800E86BC, live cite",
              len(env_b) == 1 and env_b[0]["arg0"] == 2 and
              env_b[0]["arg1"] == 127 and env_b[0]["step"] == 8 and
              "map7_s03_3.c:7667" in env_b[0]["cite"],
              json.dumps(env_b))
        check("B4 ENDBA sysUpdate row: the per-tick form at step >= 8",
              len(sys_b) == 1 and sys_b[0]["step"] == 8 and
              "map7_s03_3.c:7672" in sys_b[0]["cite"],
              json.dumps(sys_b))
        others = sorted(n for n, d in drvs.items()
                        if n not in ("ENDAA", "ENDBA", "RSU")
                        and d.get("weathers"))
        check("B5 the corpus bound: ONLY ENDAA + ENDBA + RSU carry weather "
              "rows (ENDAA/ENDBA = the one-state-machine-two-DMS-files law "
              ":7253/:7660; RSU = func_800EB11C's own three sites "
              "map6_s00.c:184-186/:236-237/:303-304; every other "
              "Particle_EnvironmentSet site is a map-EVENT or boot site, "
              "never a walk row)", others == [], f"extra: {others}")
        # B6-B8: THE RSU LAW (func_800EB11C, map6_s00.c) — the resort
        # cutscene's own weather sequence: case 0 boots the snow recipe +
        # the case-0 re-init + the snow->rain TARGET cross-fade
        # (sharedFunc_800D0B18_0_s00(6)); case 10 switches to (6,127);
        # the default clause re-asserts (6,127) at the walk's end.
        rsu = rows_of("RSU")

        def rsu_row(step, form):
            return [r for r in rsu if r["step"] == step
                    and r["form"] == form]
        c0e, c0s, c0t = (rsu_row(0, "envSet"), rsu_row(0, "sysUpdate"),
                         rsu_row(0, "target"))
        check("B6 RSU case 0: envSet(2,127) + sysUpdate(0) + target(6) "
              "— the boot snow + the case-0 re-init + the snow->rain "
              "cross-fade (map6_s00.c:184-186)",
              len(c0e) == 1 and c0e[0]["arg0"] == 2 and
              c0e[0]["arg1"] == 127 and len(c0s) == 1 and
              c0s[0]["arg3"] == 0 and len(c0t) == 1 and
              c0t[0]["arg0"] == 6,
              f"case0={[r.get('form') for r in rsu if r['step'] == 0]}")
        r10 = rsu_row(10, "envSet") + rsu_row(10, "sysUpdate")
        check("B7 RSU case 10: envSet(6,127) + sysUpdate(0) "
              "(map6_s00.c:236-237)",
              len(rsu_row(10, "envSet")) == 1 and
              rsu_row(10, "envSet")[0]["arg0"] == 6 and
              len(rsu_row(10, "sysUpdate")) == 1,
              f"case10={[r.get('form') for r in rsu if r['step'] == 10]}")
        rm1 = rsu_row(-1, "envSet") + rsu_row(-1, "sysUpdate")
        check("B8 RSU default: envSet(6,127) + sysUpdate(0) at the walk's "
              "end (map6_s00.c:303-304)",
              len(rsu_row(-1, "envSet")) == 1 and
              rsu_row(-1, "envSet")[0]["arg0"] == 6 and
              len(rsu_row(-1, "sysUpdate")) == 1,
              f"default={[r.get('form') for r in rsu if r['step'] == -1]}")

    print("== C. THE E2E (the ENDAA walk on ER03FD) ==")
    if not (os.path.isfile(BIN) and os.path.isfile(
            os.path.join(REPO, "input", "anim", "ENDAA.DMS"))):
        print("  SKIP (no built fog_poc / ENDAA.DMS — sections A-B still "
              "gate)")
    else:
        stage_corpus()
        if not os.path.isfile(GLB):
            print("  SKIP (no ER03FD.glb — sections A-B still gate)")
        else:
            with tempfile.NamedTemporaryFile(prefix="w207es_branch_",
                                             suffix=".log",
                                             delete=False) as bf:
                branch_log = bf.name
            run_walk(BIN, branch_log)
            log = text_of(branch_log)
            os.unlink(branch_log)
            env_fires = re.findall(
                r"step 31: Particle_EnvironmentSet\(2, 127\)", log)
            sys0 = re.findall(
                r"step 31: WeatherParticle_SystemUpdate\(0, mapIdx, 0\)",
                log)
            sysN = re.findall(
                r"WeatherParticle_SystemUpdate\(0, mapIdx, 1\)", log)
            check("C1 the EnvironmentSet(2,127) fires EXACTLY ONCE at "
                  "step 31", len(env_fires) == 1, f"n={len(env_fires)}")
            check("C2 the case-0 re-init SystemUpdate fires at the gate "
                  "step (the ONE != step-arg tick)", len(sys0) == 1,
                  f"n={len(sys0)}")
            check("C3 the per-tick SystemUpdate(1) draw runs from step 32 "
                  "(>= 100 fires in the window)",
                  len(sysN) >= 100, f"n={len(sysN)}")
            # the OLD-code discriminator: pristine main fires ZERO
            # (MAIN_BIN is a SIBLING pristine checkout — when it resolves
            # to THIS tree's own binary (the same real path) there is no
            # pristine reference on this machine: SKIP, not FAIL)
            _cur = os.path.abspath(os.path.join(REPO, "fog_poc"))
            _have_pristine = (os.path.isfile(MAIN_BIN) and
                             os.path.realpath(MAIN_BIN) !=
                             os.path.realpath(_cur))
            if _have_pristine:
                with tempfile.NamedTemporaryFile(
                        prefix="w207es_main_", suffix=".log",
                        delete=False) as mf:
                    main_log = mf.name
                run_walk(MAIN_BIN, main_log)
                mlog = text_of(main_log)
                os.unlink(main_log)
                mtotal = len(re.findall(
                    r"Particle_EnvironmentSet\(2, 127\)|"
                    r"WeatherParticle_SystemUpdate", mlog))
                check("C4 the OLD-code discriminator: the pristine-main "
                      "binary fires ZERO weather rows on the same walk",
                      mtotal == 0, f"n={mtotal}")
            else:
                print("  [SKIP] C4 (no pristine-main binary at "
                      f"{MAIN_BIN})")

    print()
    if fails:
        print(f"FAIL: {fails} check(s)")
        return 1
    print("ALL PASS — the END-family weather wiring "
          "(ENDAA/ENDAB + ENDBA/ENDBB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
