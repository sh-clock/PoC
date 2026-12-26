#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""w183_audioless_walk_test.py — W183-F5 (front 5 of the W182 sweep): the
AUDIO-LESS ROOM'S WALK + OPEN's trace surface.

THE MEASURED DEFECTS (the W182 sweep's front 5, WORKLOG W182 record):
  5. "THE AUDIO-LESS ROOM KILLS THE WALK (a --audio none GLB -> g_disabled
      -> the dump never registers the cutscene tick — AMUSE2B@APUFFFF = 0
      steptrace rows; the engine walks the driver whether or not the room
      sounds; sh1_audio.c:2769/:6184) + OPEN's W99 sub-machine has zero
      trace surface."

THE ROOT CAUSES (this session, reproduce-first on main @ 642203ce):
  - DEFECT A (the audio-less room): sh1_audio_dump's g_disabled early
    return — a GLB staged `--audio none` carries no SH1X.audio node, the
    parse sets g_disabled (sh1_audio.c:2770) and the dump returned 0
    BEFORE the loop, so the REGISTERED dump tick (sh1_main.c's dump_cs_tick
    — keyed on g_cutPlayer.dms.buf, NOT the audio arm) never fired once:
    the cutscene driver never walked a tick (0 FOGPOC_STEPTRACE rows, no
    END, "nothing to dump" the whole surface). THE ENGINE LAW: the game
    loop is UNCONDITIONAL — SysState_EventCallback_Update dispatches
    g_MapOverlayHdr.mapEventFuncs[g_MapEventParam]() without consulting
    audio presence (game_sys_states.c:805-813), and every Sd_* site in
    the driver bodies degrades to its no-audio no-op; the W103-A law
    ("a registered tick must run the loop") extends to the disabled
    class: the audio-less path = no sounds, the WALK complete.
    THE FIX: the early return is now `g_disabled && !g_dumpTick` — the
    registered tick runs the loop; the WAV renders silence.
  - DEFECT B (OPEN's zero trace surface): OPEN is the one driver the
    semantics-table generator skips (sh1_dms.c's hand-written s_openDriver
    W99 sub-machine, map0_s00_2.c's EventStates 7..13), and the
    FOGPOC_STEPTRACE emission lived ONLY inside sh1_dms_sem_walk — the
    no-semantics sub-machine walk never emitted a row (the sweep's
    OPEN@THRFF03 dump: 0 rows for a walk that completes). THE FIX: the
    sub-machine emits the same per-tick [steptrace] row on its own axes
    (the effective EventState 4/6/7..13, the driver's own msg rows
    15/16/19) and the natural END prints the default-clause marker
    (the release used to latch silently).

THE LAW THIS GATE PINS:
  A. AMUSE2B@APUFFFF on the --audio-none GLB (the sweep's own defect
     form, freshly staged): the dump walk RUNS (rows > 0 — pristine
     main has 0 rows, the defect's own discrimination), COMPLETES (the
     DEFAULT-clause END + SysWork_StateSetNext in the log), displays
     the FULL expected msg row set (derived LIVE from tools/driver_
     semantics.json — regeneration-proof), rc 0, and the WAV is honest
     SILENCE (the audio-less path = no sounds: all-zero samples).
  B. OPEN@THRFF03 (audio-bearing, default staging): the trace surface
     EXISTS (rows > 500 — pristine main has 0), the state ladder walks
     the engine's own EventStates 4 -> 6 -> 7..13, the driver's three
     DisplayMapMsg rows (15/16/19, map0_s00_2.c:163/:173/:189) appear
     in msgIdx, the natural END marker fires, and the pacing is
     engine-class (ticks within [0.75, 1.25] x the engine's own 603 —
     tools/driver_cadence.json OPEN.0).
  C. The FOGPOC_AUDIO=0 form (the env-var disable of an AUDIO-BEARING
     GLB — the same g_disabled site): the walk still runs and ENDS
     (the law covers both disable forms: the no-node GLB and the env
     var; the WAV is silence).

DISCRIMINATION: every layer's row-count check fails on pristine main
BY CONSTRUCTION (0 rows there — the measured defect); the branch
passes. A regression that re-couples the walk to the audio state (the
g_disabled gate reappearing, the tick registration breaking) fails
layer A/C; a regression that drops the sub-machine's trace emission
fails layer B.

Usage: python3 tools/tests/w183_audioless_walk_test.py [--bin BIN]
       [--glb-dir DIR] [--skip-long]
Env:   W183_E2E_GLBS (a dir holding an AUDIO-LESS APUFFFF.glb + a
       THRFF03.glb; otherwise the gate AUTO-STAGES both from the rip
       root — $SH1_ASSETS or /home/z/my-project/sh1_assets — with
       tools/ipd2gltf.py, ~1 min; SKIPPED loudly when absent)
Exit:  0 all PASS, 1 any FAIL
"""
import json
import math
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))

# the OPEN sub-machine's own law (the hand-written s_openDriver rows —
# map0_s00_2.c's EventStates machine the W99 sub-machine replays):
# the state ladder the walk's effective-state model names + the three
# DisplayMapMsg rows (map0_s00_2.c:163/:173/:189, MAP0_S00 map_msgs.inc)
OPEN_STATE_LADDER = {4, 6, 7, 8, 9, 10, 11, 12, 13}
OPEN_MSG_LADDER = {15, 16, 19}
OPEN_END_MARK = "the OPEN sub-machine's default clause"
OPEN_END_MARK2 = "SysWork_StateSetNext(SysState_Gameplay)"

TRACE_RE = re.compile(
    r"\[steptrace\] step=(-?\d+) fn=(\d+) timer=([0-9.]+) "
    r"msgIdx=(-?\d+) audioIdx=(-?\d+)")


def load_json(p):
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def run_walk(binary, glb, dms, seconds, tmp, env_extra=None):
    """One --audio-dump walk (the sweep's own form) with the steptrace on.
    Returns (rc, stdout+stderr text, wav path)."""
    wav = os.path.join(tmp, "w183_%s_%d.wav" % (dms, seconds))
    env = dict(os.environ)
    env["FOGPOC_STEPTRACE"] = "1"
    env.pop("FOGPOC_MSGTRACE", None)
    env.pop("FOGPOC_CUTTRACE", None)
    if env_extra:
        env.update(env_extra)
    cmd = [binary, "--glb", glb, "--cutscene", dms,
           "--audio-dump", wav, "--audio-seconds", str(int(seconds))]
    try:
        r = subprocess.run(cmd, cwd=REPO, env=env, capture_output=True,
                            text=True, errors="replace",
                            timeout=int(seconds) * 2 + 300)
        return r.returncode, (r.stdout or "") + (r.stderr or ""), wav
    except subprocess.TimeoutExpired:
        return 99, "TIMEOUT", wav


def parse_traces(log):
    rows = []
    for m in TRACE_RE.finditer(log):
        rows.append((int(m.group(1)), float(m.group(3)),
                     int(m.group(4)), int(m.group(5))))
    return rows


def rows_displayed(rows):
    got = set(r[2] for r in rows)
    got.discard(-1)
    return got


def wav_is_silence(path, seconds=5):
    """the audio-less path = no sounds: the dumped WAV's samples are
    all zero (the honest silence artifact — the walk complete, the mix
    empty)."""
    import array
    import wave
    try:
        with wave.open(path, "rb") as w:
            n = min(w.getnframes(), w.getframerate() * seconds)
            raw = w.readframes(n)
            a = array.array("h")
            raw = raw[:len(raw) // 2 * 2]
            a.frombytes(raw)
            return max((abs(x) for x in a), default=0) == 0
    except Exception:
        return False


def find_glb_dir(cli_dir):
    for cand in (cli_dir, os.environ.get("W183_E2E_GLBS", ""),
                 os.environ.get("D1_E2E_GLBS", ""),
                 os.environ.get("W181_E2E_GLBS", "")):
        if cand and os.path.isdir(cand):
            if os.path.exists(os.path.join(cand, "APUFFFF.glb")) and \
               os.path.exists(os.path.join(cand, "THRFF03.glb")):
                return cand
    return ""


def stage_glbs(rip):
    """auto-stage the two room GLBs from the rip root (the defect's own
    forms): APUFFFF with --audio none (THE audio-less room GLB) and
    THRFF03 with the default audio (the audio-bearing room)."""
    out = tempfile.mkdtemp(prefix="w183_f5_glbs_")
    bg = os.path.join(rip, "BG")
    tim = os.path.join(rip, "TIM")
    if not os.path.isdir(bg):
        return ""
    for room, extra in (("APUFFFF", ["--audio", "none"]), ("THRFF03", [])):
        cmd = [sys.executable, os.path.join(REPO, "tools", "ipd2gltf.py"),
               "--input", bg, "--output", out, "--rooms", room,
               "--search-roots", tim] + extra
        r = subprocess.run(cmd, cwd=REPO, capture_output=True,
                           text=True, errors="replace", timeout=900)
        if r.returncode != 0 or \
           not os.path.exists(os.path.join(out, room + ".glb")):
            print("[stage] %s failed: %s" % (room, (r.stderr or "")[:300]))
            return ""
    return out


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=os.path.join(REPO, "fog_poc"))
    ap.add_argument("--glb-dir", default="")
    ap.add_argument("--skip-long", action="store_true",
                    help="skip the AMUSE2B completion layer (CI form)")
    args = ap.parse_args()

    fails = 0

    def check(name, ok, detail=""):
        nonlocal fails
        print("  %-4s %s%s" % ("PASS" if ok else "FAIL", name,
                               (" — %s" % detail) if detail else ""))
        if not ok:
            fails += 1
        return ok

    cad = load_json(os.path.join(REPO, "tools", "driver_cadence.json"))
    sem = load_json(os.path.join(REPO, "tools", "driver_semantics.json"))

    print("== 0. the window law (the engine's own lengths)")
    eng = {}
    for dms in ("AMUSE2B", "OPEN"):
        e = cad.get(dms + ".0")
        if not check("driver_cadence.json carries %s.0" % dms, bool(e)):
            return 1
        eng[dms] = e["ticks"] * e["meanVB"] / 60.0
        print("       %s: %d ticks @ meanVB %.3f = %.1f s engine time"
              % (dms, e["ticks"], e["meanVB"], eng[dms]))
    # NOTE (the honest residual, documented): AMUSE2B's cadence row is the
    # WHOLE machine's census (AMUSE2+AMUSE2B share fn func_800E3EF4 — the
    # engine never plays the split's second half standalone), so layer A
    # pins completion + the row set, NOT a pacing ratio; OPEN (a true
    # standalone) carries the pacing window.

    if not os.path.exists(args.bin):
        print("[SKIP] no built binary at %s" % args.bin)
        return 1
    glbdir = find_glb_dir(args.glb_dir)
    if not glbdir:
        rip = os.environ.get("SH1_ASSETS", "")
        if not os.path.isdir(rip):
            rip = "/home/z/my-project/sh1_assets"
        print("== [stage] no pre-staged GLB dir — staging the defect's own "
              "forms from %s (APUFFFF --audio none + THRFF03 default; "
              "~1 min)" % rip)
        glbdir = stage_glbs(rip)
    if not glbdir:
        print("[SKIP] no room-GLB dir (run with --glb-dir / $W183_E2E_GLBS "
              "holding an AUDIO-LESS APUFFFF.glb + a THRFF03.glb, or stage "
              "the rip at $SH1_ASSETS)")
        return 1
    print("       GLB dir: %s" % glbdir)
    apuglb = os.path.join(glbdir, "APUFFFF.glb")
    thrglb = os.path.join(glbdir, "THRFF03.glb")
    tmp = tempfile.mkdtemp(prefix="w183_f5_")

    # ---- A. the audio-less room's walk (AMUSE2B@APUFFFF) ----------------
    if args.skip_long:
        print("== A. [SKIP] --skip-long (the AMUSE2B completion layer)")
    else:
        print("== A. AMUSE2B@APUFFFF on the --audio-none GLB — the "
              "audio-less walk (the sweep's defect form)")
        window = int(math.ceil(eng["AMUSE2B"] * 1.2)) + 25
        rc, log, wav = run_walk(args.bin, apuglb, "AMUSE2B", window, tmp)
        rows = parse_traces(log)
        check("A: rc 0 and the walk TICKED — %d steptrace rows "
              "(pristine main: 0 — the measured defect)"
              % len(rows), rc == 0 and len(rows) > 500,
              "rc %d, %d ticks" % (rc, len(rows)))
        if rows:
            check("A: the walk ENDs (the DEFAULT clause — the cutscene "
                  "END + SysWork_StateSetNext)",
                  "the DEFAULT clause — the cutscene END" in log and
                  "SysWork_StateSetNext" in log,
                  "last step %d" % rows[-1][0])
            exp = set(m["msgIdx"] for m in sem["drivers"]["AMUSE2B"]["msgs"]
                      if m.get("fnGroup", 0) == 0)
            got = rows_displayed(rows)
            check("A: the FULL msg row set displays (%d rows — LIVE-derived "
                  "from driver_semantics.json)" % len(exp), got == exp,
                  "got %d, missing %s" % (len(got), sorted(exp - got)))
        check("A: the WAV is honest SILENCE (the audio-less path = no "
              "sounds)", wav_is_silence(wav), wav)

    # ---- B. OPEN's trace surface (the W99 sub-machine) ------------------
    print("== B. OPEN@THRFF03 — the W99 sub-machine's trace surface "
          "(pristine main: 0 rows)")
    window = int(math.ceil(eng["OPEN"] * 1.2)) + 25
    rc, log, wav = run_walk(args.bin, thrglb, "OPEN", window, tmp)
    rows = parse_traces(log)
    check("B: rc 0 and the walk TICKED — %d steptrace rows (pristine "
          "main: 0 — the zero-trace-surface defect)" % len(rows),
          rc == 0 and len(rows) > 500, "rc %d, %d ticks" % (rc, len(rows)))
    if rows:
        steps = set(r[0] for r in rows)
        steps.discard(-1)
        check("B: the state ladder walks the engine's EventStates "
              "(4 -> 6 -> 7..13, map0_s00_2.c:104-195)",
              OPEN_STATE_LADDER <= steps,
              "got %s" % sorted(steps))
        msgs = rows_displayed(rows)
        check("B: the driver's three DisplayMapMsg rows display "
              "(15/16/19, map0_s00_2.c:163/:173/:189)",
              OPEN_MSG_LADDER <= msgs, "got %s" % sorted(msgs))
        check("B: the natural END marker fires (the default clause's own "
              "release)", OPEN_END_MARK in log and OPEN_END_MARK2 in log,
              "")
        e = cad["OPEN.0"]
        ratio = float(len(rows)) / float(e["ticks"])
        check("B: the pacing is engine-class (ticks %d vs the engine's %d "
              "= %.2fx, in [0.75, 1.25])" % (len(rows), e["ticks"], ratio),
              0.75 <= ratio <= 1.25)

    # ---- C. the FOGPOC_AUDIO=0 form (the env-var disable) ---------------
    print("== C. OPEN@THRFF03 with FOGPOC_AUDIO=0 — the env-var disable "
          "(the same g_disabled site, an AUDIO-BEARING GLB)")
    rc, log, wav = run_walk(args.bin, thrglb, "OPEN", 30, tmp,
                            env_extra={"FOGPOC_AUDIO": "0"})
    rows = parse_traces(log)
    check("C: rc 0 and the walk TICKED — %d rows" % len(rows),
          rc == 0 and len(rows) > 500, "rc %d, %d ticks" % (rc, len(rows)))
    if rows:
        check("C: the walk ENDs (the sub-machine's default clause)",
              OPEN_END_MARK in log)
    check("C: the WAV is honest SILENCE", wav_is_silence(wav), wav)

    print("== %s" % ("ALL PASS" if fails == 0 else "%d FAIL" % fails))
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
