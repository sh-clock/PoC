#!/usr/bin/env python3
"""w181_cadence_walk_test.py — the per-step cadence dump-walk gate.

The W181 S1 implementation: the --audio-dump/--shot/--r2shot walks' tick
dt is the MEASURED per-driver, per-step vblank grid (the W180 S1 census,
tools/driver_cadence.json — PR #872) fed through the engine's OWN dt
ladder (sh1_dms_cutscene_tick_dt: 68/136/204/273 Q12 at 1/2/3/4+ vb, the
vCount law game_main.c:127-136/:287-295, the V_BLANKS_MAX cap included) —
the #872 §4 mapping rule: per step, dt = ladder(round(mean vb/tick)).

CHECKS (all must pass):
  1. GEN SYNC   — tools/gen_cadence_tab.py regenerates the in-tree
                  src/sh1_dms_cad_tab.h byte-identically, and the
                  generated fallback data (the MAP7_S03 finale class,
                  the 7 FIN_* runs' tick-weighted pooled figure)
                  re-derives from the in-tree JSONs.
  2. LADDER     — the harness (tools/tests/w181_cadence_walk_harness.c,
                  the REAL src/sh1_dms.c unity-included) answers EVERY
                  (driver, fnGroup, step) row of driver_cadence.json with
                  ladder(round(meanVB)) — exhaustively, plus the
                  driver-mean fallback (a step the traces never ticked),
                  the no-semantics form (OPEN: the driver mean, no step
                  axis), the finale class (the pooled figure), the
                  unmeasured fallback (vb=1 = the pre-W181 law), and the
                  engine's own vCount cap (RSU.0 step 10's 6.0 vb ->
                  MIN(k,4) -> 273 Q12, the MIN(GsGetVcount(), 1052) law).
  3. WALK       — the REAL walk (sh1_dms_player_step, the compiled
                  tables armed) driven with the dump path's own law (the
                  dt resolved at the walk-call TOP): every tick's dt
                  matches the JSON's row for the (name, fnGroup, step)
                  the tick started in; the class exemplars must surface
                  their measured rungs (NURSE2's 1.0-vb steps at 68,
                  HSPTL6's 3.0-then-2.0 split at 204/136, PARK.1's 4.00
                  at 273 via the probe — its event-dispatched group is
                  not CLI-walkable, the harness forces the fnGroup).
  4. SOURCES    — the flat 60.24 Hz nominal (sh1_dms_cutscene_tick_nominal)
                  is RETIRED from the dump/shot/r2shot walks (their dt is
                  sh1_dms_cutscene_step_dt, re-resolved PER ITERATION
                  inside the walk loops); the LIVE window (live_advance /
                  live_done) keeps the nominal (the live-presentation
                  law); the dump loop keeps the catch-up form (the
                  accumulator fires N whole ticks per device chunk);
                  the GameState_MapEvent dead-state cites are retired at
                  the touched sites (the corrected cites present:
                  game_sys_states.c:805-813 + game_main.c:258-263).
  5. E2E        — (needs the room GLBs: --glb-dir, or $W181_E2E_GLBS, or
                  the repo's glbs_all/; SKIPPED loudly otherwise) the
                  real binary's --audio-dump walk (FOGPOC_TIMTRACE) per
                  exemplar class: the pristine-main flat walk fired
                  12 s x 4096/68 = 723 ticks for EVERY driver; the
                  per-step walk must consume the profile (the ~2.0
                  classes at exactly 361 = 12 s of 136-Q12 whole ticks,
                  the 3.0-vb blocks at exactly 240, NURSE2's light mix
                  in between, the full before/after table in the
                  source below + the PR body).

Usage: python3 -I tools/tests/w181_cadence_walk_test.py [--bin BIN]
       [--glb-dir DIR] [--no-e2e]
Exit 0 PASS / 1 FAIL.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = os.environ.get("W181_BIN", os.path.join(REPO, "fog_poc"))

LADDER = {1: 68, 2: 136, 3: 204, 4: 273}      # sh1_dms_cutscene_tick_dt


def ladder_dt(mvb):
    vb = (mvb + 500) // 1000
    vb = max(1, min(4, vb))
    return LADDER[vb] / 4096.0, LADDER[vb]


fails = []
checks = 0


def check(name, ok, detail=""):
    global checks
    checks += 1
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — " + detail) if detail else ""))
    if not ok:
        fails.append(name)


def sh(cmd):
    """run + capture; the walk's driver-message prints carry raw glyph
    bytes (the SH1 charset), so decode leniently — the WALK/LOOKUP lines
    the checks parse are pure ASCII."""
    r = subprocess.run(cmd, capture_output=True, cwd=REPO)
    r.stdout = (r.stdout or b"").decode("utf-8", "replace")
    r.stderr = (r.stderr or b"").decode("utf-8", "replace")
    return r


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=BIN)
    ap.add_argument("--glb-dir", default=os.environ.get("W181_E2E_GLBS", ""))
    ap.add_argument("--no-e2e", action="store_true")
    args = ap.parse_args()

    # ---- 1. GEN SYNC --------------------------------------------------
    r = sh(["python3", "tools/gen_cadence_tab.py"])
    check("1 gen_cadence_tab runs clean", r.returncode == 0, r.stdout.strip())
    gen_head = os.path.join(REPO, "src", "sh1_dms_cad_tab.h")
    before = open(gen_head).read()
    r = sh(["python3", "tools/gen_cadence_tab.py"])
    after = open(gen_head).read()
    check("1 the generated header is in sync (idempotent)",
          r.returncode == 0 and before == after
          and "up to date" in r.stdout,
          r.stdout.strip())

    cad = json.load(open(os.path.join(REPO, "tools", "driver_cadence.json")))
    sem = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json")))
    fin = sorted(k for k, v in sem["drivers"].items()
                 if "MAP7_S03" in v.get("overlays", []))
    finruns = {k: v for k, v in cad.items() if k.startswith("FIN_")}
    pooled = int(round(sum(v["meanVB"] * v["ticks"] for v in finruns.values())
                       / sum(v["ticks"] for v in finruns.values()) * 1000))
    hdr = open(gen_head).read()
    check("1 the finale class re-derives (the 9 MAP7_S03 drivers)",
          len(fin) == 9 and all(('"%s"' % n) in hdr for n in fin),
          " ".join(fin))
    check("1 the pooled FIN figure re-derives (%d mvb -> %d Q12)"
          % (pooled, ladder_dt(pooled)[1]),
          ("#define SH1_DMS_CAD_FINALE_MVB %d" % pooled) in hdr)

    # ---- 2. the harness ------------------------------------------------
    cc = sh(["cc", "-O2", "-std=c99", "-w", "-Isrc", "-o",
             "/var/tmp/w181_walk_harness",
             "tools/tests/w181_cadence_walk_harness.c", "-lm"])
    check("2 the harness compiles (the real src/sh1_dms.c)",
          cc.returncode == 0, (cc.stderr or "").strip()[:200])
    if cc.returncode != 0:
        print("cannot continue without the harness")
        return 1

    def probe(name, fn, step, semwalk=1, dms="input/anim/NURSE2.DMS"):
        r = sh(["/var/tmp/w181_walk_harness", dms, "probe",
                name, str(fn), str(step), str(semwalk)])
        m = re.search(r"dt=([0-9.]+) q12=(\d+)", r.stdout)
        return (float(m.group(1)), int(m.group(2))) if m else None

    # the ladder sanity first
    ok = all(probe("NURSE2", 0, s)[1] == q
             for s, q in [(10, 68), (1, 136), (11, 68)])
    check("2 the engine's own rungs (68/136/204/273 Q12)",
          probe("NURSE2", 0, 2)[1] == 136
          and probe("HSPTL6", 0, 1)[1] == 204
          and probe("AMUSE2", 0, 12)[1] == 273
          and probe("NURSE2", 0, 10)[1] == 68)

    # EVERY driver_cadence.json row, exhaustively
    bad = []
    nprobes = 0
    for key, e in sorted(cad.items()):
        stem, _, fns = key.partition(".")
        if not fns:
            continue
        fn = int(fns)
        for s, mvb in e["steps"].items():
            got = probe(stem, fn, int(s))
            nprobes += 1
            want = ladder_dt(int(round(mvb * 1000)))
            if got is None or got[1] != want[1]:
                bad.append("%s step %s: want %d Q12 got %s"
                           % (key, s, want[1], got))
    check("2 every JSON (driver, fnGroup, step) row -> ladder(round(meanVB))"
          " [%d probes]" % nprobes, not bad, "; ".join(bad[:4]))

    # the driver-mean fallback: a step the traces never ticked (step 0)
    bad = []
    for key, e in sorted(cad.items()):
        stem, _, fns = key.partition(".")
        if not fns or "0" in e["steps"]:
            continue
        want = ladder_dt(int(round(e["meanVB"] * 1000)))
        got = probe(stem, int(fns), 0)
        if got is None or got[1] != want[1]:
            bad.append("%s step 0: want %d Q12 got %s"
                       % (key, want[1], got))
    check("2 a step the traces never ticked -> the driver mean", not bad,
          "; ".join(bad[:4]))

    # the no-semantics walk (OPEN: no step axis) -> the driver mean
    got = probe("!OPEN", 0, 0, semwalk=0, dms="input/anim/OPEN.DMS")
    check("2 the no-semantics walk keys on the driver mean (OPEN 1.998 -> 136)",
          got and got[1] == 136, str(got))
    got = probe("!NURSE2", 0, 5, semwalk=0, dms="input/anim/NURSE2.DMS")
    check("2 a no-semantics unlisted file keeps the vb=1 law (NURSE2 loose, "
          "no semantics armed -> 68)",
          got and got[1] == 68, str(got))

    # the finale class -> the pooled figure
    bad = []
    for n in fin:
        for fn in (0, 1):
            got = probe(n, fn, 5)
            if not got or got[1] != ladder_dt(pooled)[1]:
                bad.append(n)
    check("2 the MAP7_S03 finale class walks the pooled figure (%d Q12)"
          % ladder_dt(pooled)[1], not bad, "; ".join(bad[:4]))

    # the unmeasured fallback: the pre-W181 law
    check("2 unmeasured content keeps the vb=1 rung (68 Q12)",
          probe("ZZNOTADMS", 0, 3)[1] == 68)

    # the engine's own vcount cap: RSU.0 step 10 measured 6.0 vb
    check("2 the V_BLANKS_MAX cap (RSU.0 step 10 @6.0 vb -> 273 Q12, the "
          "MIN(GsGetVcount(), 1052) law)",
          probe("RSU", 0, 10)[1] == 273)

    # the heavy rung via the event-dispatched group (not CLI-walkable)
    check("2 PARK.1's 4.00 grid -> the 273 rung (the probe forces the fnGroup)",
          probe("PARK", 1, 3)[1] == 273)

    # ---- 3. the walk ----------------------------------------------------
    def walk(dms, nticks):
        r = sh(["/var/tmp/w181_walk_harness", dms, "walk", str(nticks)])
        rows = []
        for m in re.finditer(r"WALK tick=(\d+) name=(\S+) fn=(\d+) "
                             r"step=(-?\d+) dt=([0-9.]+) q12=(\d+)",
                             r.stdout):
            rows.append((int(m.group(1)), m.group(2), int(m.group(3)),
                         int(m.group(4)), float(m.group(5)), int(m.group(6))))
        return rows

    def expect_dt(name, fn, step):
        if name == "-":
            name = os.path.basename(wdms).split(".")[0].upper()
        key = "%s.%d" % (name, fn)
        e = cad.get(key)
        if not e:
            if name in fin:
                return ladder_dt(pooled)[1]
            return 68
        if str(step) in e["steps"]:
            return ladder_dt(int(round(e["steps"][str(step)] * 1000)))[1]
        return ladder_dt(int(round(e["meanVB"] * 1000)))[1]

    bad = []
    for wdms in ["input/anim/NURSE2.DMS", "input/anim/HSPTL6.DMS",
                 "input/anim/AQRM.DMS", "input/anim/PARK.DMS",
                 "input/anim/OPEN.DMS", "input/anim/LAST12.DMS",
                 "input/anim/AMUSE1.DMS"]:
        rows = walk(wdms, 120)
        if not rows:
            bad.append("%s: no walk rows" % wdms)
            continue
        for (_, name, fn, step, dt, q12) in rows:
            want = expect_dt(name, fn, step)
            if q12 != want:
                bad.append("%s fn%d step %d: want %d got %d"
                           % (wdms, fn, step, want, q12))
    check("3 the real walk's every tick dt == the JSON row for its "
          "(name, fnGroup, step) [7 drivers x 120 ticks]", not bad,
          "; ".join(bad[:5]))

    r = sh(["/var/tmp/w181_walk_harness", "input/anim/HSPTL6.DMS",
            "walk", "400"])
    rungs = set(int(m.group(1)) for m in
                re.finditer(r"q12=(\d+)", r.stdout))
    check("3 HSPTL6's walk runs the heavy head (the 3.0-vb steps 1-14 -> "
          "the 204 rung; its 2.0 tail is the exhaustive probe set above)",
          204 in rungs, "rungs seen: %s"
          % sorted(rungs))
    r = sh(["/var/tmp/w181_walk_harness", "input/anim/AMUSE1.DMS",
            "walk", "600"])
    rungs = set(int(m.group(1)) for m in
                re.finditer(r"q12=(\d+)", r.stdout))
    check("3 AMUSE1's walk surfaces the per-STEP mix (its JSON rows: the "
          "2.0 steps at 136 AND the 3.0 steps at 204 — one driver, two "
          "rungs)", 204 in rungs and 136 in rungs, "rungs seen: %s"
          % sorted(rungs))
    r = sh(["/var/tmp/w181_walk_harness", "input/anim/NURSE2.DMS",
            "walk", "900"])
    rungs = set(int(m.group(1)) for m in
                re.finditer(r"q12=(\d+)", r.stdout))
    check("3 NURSE2 surfaces the light class (the 68 rung — the 1.0-vb "
          "corridor steps)", 68 in rungs, "rungs seen: %s" % sorted(rungs))

    # ---- 4. the source rewires ------------------------------------------
    main_src = open(os.path.join(REPO, "src", "sh1_main.c")).read()

    def fn_body(src, sig, end="^}$"):
        i = src.index(sig)
        j = re.search(end, src[i:], re.M)
        return src[i:i + j.end()] if j else ""

    dump = fn_body(main_src, "static void dump_cs_tick(double dt, void *ctx)")
    check("4 dump_cs_tick resolves the dt through sh1_dms_cutscene_step_dt",
          "sh1_dms_cutscene_step_dt(&g_cutPlayer)" in dump)
    check("4 dump_cs_tick's flat nominal is retired",
          "sh1_dms_cutscene_tick_nominal" not in dump)
    i = dump.index("for (;;)")
    loop = dump[i:]
    check("4 dump_cs_tick re-resolves the dt INSIDE the loop (per step)",
          loop.index("sh1_dms_cutscene_step_dt") < loop.index("break"))
    check("4 the catch-up law stands (the accumulator loop keeps firing "
          "whole ticks)",
          "s_tickAcc < tickDt) break" in loop
          and "s_tickAcc -= tickDt" in loop)

    shot = re.search(r"while \(tSim < shots\[i\]\.t - 1e-12\) \{(.*?)\n        \}",
                     main_src, re.S)
    r2 = re.search(r"while \(tSim < r2Shot\.t - 1e-12\) \{(.*?)\n        \}",
                   main_src, re.S)
    for nm, m in (("--shot", shot), ("--r2shot", r2)):
        body = m.group(1) if m else ""
        check("4 %s re-resolves the dt per iteration through "
              "sh1_dms_cutscene_step_dt" % nm,
              m and "sh1_dms_cutscene_step_dt(ovr.cut)" in body)
        check("4 %s's flat nominal is retired" % nm,
              m and "sh1_dms_cutscene_tick_nominal" not in body)

    # the LIVE window keeps the nominal (the live-presentation law)
    prev_src = open(os.path.join(REPO, "src", "sh1_preview.c")).read()
    check("4 live_advance keeps the nominal (the LIVE-presentation law)",
          "csDomain ? sh1_dms_cutscene_tick_nominal()" in prev_src)
    check("4 live_done keeps the nominal (the LIVE-presentation law)",
          "sh1_dms_cutscene_tick_nominal()" in
          fn_body(main_src, "static int live_done(LiveApp *A)"))
    # and the dump/shot family is the ONLY step_dt consumer set
    nom_sites = len(re.findall(r"sh1_dms_cutscene_tick_nominal\(\)", main_src))
    check("4 the nominal's only sh1_main.c call site is live_done",
          nom_sites == 1, "%d sites" % nom_sites)

    # the dead-state cites retired / the corrected cites present
    for f in ["src/sh1_dms.c", "src/sh1_main.c", "src/sh1_preview.c",
              "src/sh1_playback_selfview.c"]:
        s = open(os.path.join(REPO, f)).read()
        check("4 %s carries the corrected path cite "
              "(game_sys_states.c:805-813)" % os.path.basename(f),
              "game_sys_states.c:805-813" in s)
        check("4 %s has no live GameState_MapEvent_Update cite" %
              os.path.basename(f),
              "game_sys_states.c:1029-1035" not in s)
    dms_src = open(os.path.join(REPO, "src", "sh1_dms.c")).read()
    check("4 the law block cites the dt law (game_main.c:287-295) + the "
          "one-VSync present (game_main.c:258-263)",
          "game_main.c:127-136/:287-295" in dms_src
          and "game_main.c:258-263" in dms_src)

    # ---- 5. E2E (optional) ----------------------------------------------
    glbs = args.glb_dir
    if not glbs:
        cand = os.path.join(REPO, "glbs_all")
        glbs = cand if os.path.isdir(cand) else ""
    if args.no_e2e or not glbs or not os.path.isdir(glbs):
        print("[SKIP] 5 the E2E dump-walk table (no GLB dir; run with "
              "--glb-dir or $W181_E2E_GLBS — see the PR's evidence table)")
    elif not os.path.exists(args.bin):
        print("[SKIP] 5 the E2E (no built binary at %s)" % args.bin)
    else:
        # The BEFORE/AFTER DURATION TABLE (12 s deterministic --audio-dump,
        # FOGPOC_TIMTRACE per-tick timer lines; ticks = the whole-tick law,
        # a partial tick never fires):
        #   driver  class (driver_cadence.json)      flat (main)   per-step
        #   NURSE2  light 1.21 (steps 3-16 @1.0)     723          472
        #   AQRM    2.000                            723          361
        #   NURSE1  2.000                            723          361
        #   OPEN    1.998 (the no-semantics mean)    723          361
        #   LAST12  the finale pool (2014 mvb)       723          361
        #   PARK    fn0's 2.0/3.0 head + fn1's 4.0    723          216
        #          legs (W183: the flag-chained hand-off — fn0's END
        #          arms fn1 via the MAP_EVENTS Tick chain, map_events
        #          .c:52-68, and fn1's steps are the 4.0-vb class —
        #          SLOWER ticks than fn0's old 265-only walk)
        #   HSPTL6  steps 1-14 @3.0, then 2.0        723          240
        #   CAFE    3.087 (the 3.0 block)            723          240
        FLAT = 723                    # 12 s x 4096/68 (the W155 60.24 Hz law)
        rooms = {"AQRM": "THRFF03", "NURSE1": "ERFBFC",
                 "OPEN": "THRFF03", "LAST12": "ER03FD",
                 "PARK": "APU0002", "HSPTL6": "ER00FC",
                 "CAFE": "THR0006", "NURSE2": "ER04FD"}
        for name, room in rooms.items():
            glb = os.path.join(glbs, room + ".glb")
            if not os.path.exists(glb):
                print("[SKIP] 5 %s (no %s in %s)" % (name, room, glbs))
                continue
            with tempfile.TemporaryDirectory() as td:
                env = dict(os.environ, FOGPOC_TIMTRACE="1")
                r = subprocess.run(
                    [args.bin, "--glb", glb, "--cutscene",
                     "input/anim/%s.DMS" % name, "--audio-dump",
                     os.path.join(td, "o.wav"), "--audio-seconds", "12"],
                    capture_output=True, env=env, cwd=REPO)
                err = (r.stderr or b"").decode("utf-8", "replace")
                ticks = len(re.findall(r"^\[TIM\]", err, re.M))
                last = re.findall(r"before=([0-9.-]+)", err)
                tmr = last[-1] if last else "?"
            cls = ("light" if name == "NURSE2" else
                   "2.00" if name in ("AQRM", "NURSE1", "OPEN", "LAST12")
                   else "3.0-block" if name in ("HSPTL6", "CAFE")
                   else "step mix (2.0 head + the 3.0 hold)")
            ok = r.returncode == 0 and 0 < ticks < FLAT
            print("      %-7s %-30s %4d ticks / 12 s (was %d flat), "
                  "walk timer %s DMS s" % (name, cls, ticks, FLAT, tmr))
            if not ok:
                check("5 %s's dump walk consumes its measured grid" % name,
                      False, str(ticks))
            elif name in ("AQRM", "NURSE1", "OPEN", "LAST12"):
                check("5 %s's dump walk runs the ~2.0 grid exactly (361 = "
                      "12 s of 136-Q12 whole ticks, was %d)"
                      % (name, FLAT), ticks == 361, str(ticks))
            elif name in ("HSPTL6", "CAFE"):
                check("5 %s's dump walk runs the 3.0-vb block exactly (240 "
                      "= 12 s of 204-Q12 whole ticks, was %d)"
                      % (name, FLAT), ticks == 240, str(ticks))
            elif name == "NURSE2":
                check("5 NURSE2's dump walk consumes the light grid (the "
                      "1.0-vb corridor steps: faster than the 2.0 class, "
                      "slower than the flat 60.24 Hz law)",
                      361 < ticks < FLAT, str(ticks))
            else:
                check("5 PARK's dump walk consumes its per-STEP mix (PARK."
                      "fn0's 2.0/3.0 head, then the W183 flag-chained "
                      "hand-off into fn1's 4.0-vb legs: between the "
                      "4.0-class rate (181) and the 3.0-class rate "
                      "(240) — the walk timer 92.331 DMS s at the 12 s "
                      "cap is fn1's 81->95 leg, map6_s04_2.c:2072)",
                      181 < ticks < 240, str(ticks))

    print("\nw181_cadence_walk_test: %d checks, %d FAILS" % (checks,
                                                             len(fails)))
    if fails:
        for f in fails:
            print("  FAIL:", f)
        return 1
    print("w181_cadence_walk_test: ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
