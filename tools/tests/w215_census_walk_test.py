#!/usr/bin/env python3
# W215-CENSUS — the 44-cutscene census walk, rebuilt as a REPO TOOL.
#
# The W214 primary ran the all-cutscene census from an AD-HOC /tmp/census_w214
# runner (wiped at the session close).  This tool re-commits that runner's
# job to the repo: walk every input/anim/*.DMS through the port's own
# headless cutscene walk (fog_poc --cutscene ... --audio-dump, the dump-path
# tick the W183-F5 law drives), cache the logs to /tmp/census_w215/logs, and
# classify each cutscene from the walk's OWN trace forms — no wall-clock
# timing ever enters a verdict (a fresh --full run must reproduce the
# committed expected-state byte-for-byte; tools/tests/w215_census_expected.json).
#
# THE WALK (per cutscene; cwd = this worktree's root):
#   FOGPOC_CUTTRACE=1 FOGPOC_VERBOSE=1 FOGPOC_STEPTRACE=1 \
#     stdbuf -o0 -e0 ./fog_poc --cutscene input/anim/<NAME>.DMS --no-hud \
#     --audio-dump <tmp>/<name>.wav --audio-seconds <N>  > <tmp>/<NAME>.log 2>&1
# FOGPOC_STEPTRACE is this tool's one extension of the coordinator's
# verified form (CUTTRACE+VERBOSE): the GENERIC semantics walk's per-tick
# clock is the [steptrace] grid (the OPEN sub-machine keeps its own per-tick
# [cuttrace] t= row; both walks print the [steptrace] step= first-field form
# the W128-C law fixed for the E2E gates), and the STALL verdict needs it.
# The wav is scratch (unlinked after the walk); the log is the material.
#
# THE VERDICT DEFINITIONS — OPERATIVE, from the trace forms alone (each is
# documented in docs/cutscene_audit/W215/census_record.md with its W214
# compatibility note; multi-class allowed, mirroring W214's counting):
#
#   END            the log carries the generic END marker
#                  "[cutscene] driver walk: the DEFAULT clause — the cutscene
#                  END (step N)" (the #1139 trace-form law: BOTH the generic
#                  sem walk and the OPEN sub-machine emit it — the W214
#                  NEVER_ENDS false-verdict class this repo already fixed).
#   STALL>10s      a maximal run of consecutive [steptrace] rows with the
#                  SAME timer value (the frozen-gate signature, W188 §3
#                  RC-1) whose ENGINE-time span — (rows in the run) x (the
#                  per-tick dt of the run's steps, from the SAME cadence
#                  ladder the walk itself reads: tools/driver_cadence.json
#                  -> sh1_dms_cutscene_step_dt, vb=(mvb+500)/1000,
#                  dt=(vb*263*1063>>12)/4096) — exceeds 10 cutscene-seconds,
#                  before the END.  (W214's ">10s" bar, measured on the
#                  walk's own deterministic grid, never on wall time.)
#   MISSING_MSGS   zero "[cutscene] msg N starts at step M" prints while the
#                  semantics rows (tools/driver_semantics.json msgs, step>=0,
#                  the fn groups the walk actually walks — OBSERVED from the
#                  walk's own [steptrace] fn= values, see walked_groups)
#                  carry >=1 msg row.
#                  A msg-free driver (DRIVR/DWSTWY/...) can never fire this.
#   MISSING_ANIM   zero "[cutscene] step N: <target> SetState M
#                  (Chara_AnimStateSet" prints while the semantics rows
#                  (charaStates, step>=0, OBSERVED walked fn groups) carry
#                  >=1 row.
#                  (The #1139 residual class: OPEN's hand-specialized
#                  sub-machine writes the PLAYER statuses without the
#                  print — its census row keeps MISSING_ANIM, the
#                  OPEN-on-sem-walk port owns the fix.)
#   MISSING_TAIL   no END marker within the sized walk window (the window N
#                  is sized from the ENGINE's own measured duration —
#                  driver_cadence.json ticks x tick dt, x1.5 + 30s margin,
#                  the finale family 260 — so the class only fires when the
#                  walk is >1.5x the engine's own pace short of its END, a
#                  genuine no-END walk; the W214 baseline's 10 TAIL rows
#                  included window-under-sizing artifacts this sizing law
#                  removes — the record's deviation note).
#   MISSING_DIALOGUE  zero "[audio] dialogue XA fires: sfxId N" prints while
#                  the semantics rows (msgs with non-empty audioCmds,
#                  step>=0, OBSERVED walked fn groups) carry >=1 voice site —
#                  the decomp's Event_DisplayMapMsgWithAudio audioCmds cursor.
#
# MODES:
#   (default)      walk whatever is missing, then classify: the SAMPLE when
#                  the cache is cold (the cheap gate leg), else the FULL 44.
#   --sample       the fixed representative subset OPEN CAFE2 HALLWAY LAST5
#                  ENDAB AMUSE1 HSPTL2 UFO5.
#   --full         all 44 (walk any missing, then classify all).
#   --from-logs    classify from the cached logs only (no walks; exit 2 if a
#                  needed log is absent or incomplete).
#   --force        re-walk even if a cached log exists.
#   --write-expected  write this run's classification to
#                  tools/tests/w215_census_expected.json (the maintainer's
#                  regen path; the default modes VERIFY against it).
#
# EXIT: 0 = every row matches tools/tests/w215_census_expected.json
# byte-for-byte; 1 = any mismatch (a stale/tampered table fails the gate —
# the discriminating dimension); 2 = environment/usage failure.
#
# This is a MAPPING tool (the W215-CENSUS front): NO engine behavior is
# changed by this branch; if a verdict needs a new trace print to be
# classifiable, that is a FINDING (the (a) trace-form-gap class), not a fix
# to bundle here.

import json
import math
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))          # tools/tests
REPO = os.path.dirname(os.path.dirname(HERE))               # repo root
LOGDIR = os.environ.get("W215_CENSUS_LOGDIR", "/tmp/census_w215/logs")
WAVDIR = os.environ.get("W215_CENSUS_WAVDIR", "/tmp/census_w215/wav")
EXPECTED = os.path.join(HERE, "w215_census_expected.json")
SEMANTICS = os.path.join(REPO, "tools", "driver_semantics.json")
CADENCE = os.path.join(REPO, "tools", "driver_cadence.json")
SAMPLE = ["OPEN", "CAFE2", "HALLWAY", "LAST5", "ENDAB", "AMUSE1", "HSPTL2",
          "UFO5"]
# the finale family the cadence census pooled (src/sh1_dms_cad_tab.h
# k_dmsCadFinale + SH1_DMS_CAD_FINALE_MVB 2014): no per-driver log exists.
FINALES = ["ENDAA", "ENDAB", "ENDBA", "ENDBB", "ENDC",
           "LAST12", "LAST3", "LAST4", "LAST5"]
STALL_BAR_S = 10.0
FINALE_WINDOW_S = 260          # the finale family's unmeasured engine time


# ---- the deterministic cadence ladder (sh1_dms_cutscene_step_dt's own law)
def _tick_dt(mvb):
    vb = max(1, min(4, (int(mvb) + 500) // 1000))   # V_BLANKS_MAX 4
    return ((vb * 263 * 1063) >> 12) / 4096.0


def _load_cadence():
    with open(CADENCE, "r", encoding="utf-8") as f:
        return json.load(f)


def _load_semantics():
    with open(SEMANTICS, "r", encoding="utf-8") as f:
        return json.load(f)["drivers"]


def _load_corpus():
    with open(os.path.join(REPO, "tools", "room_cutscene_table.json"),
              "r", encoding="utf-8") as f:
        return [os.path.splitext(n)[0] for n in
                json.load(f)["corpus"]["pocDmsFiles"]]


def walked_groups(sem, rows):
    """The fn groups the walk ACTUALLY walked, from the walk's own trace:
    the set of fn= values over the [steptrace] grid (the ground truth of
    what the walk did).  The successor-law prediction (0, then every
    successor while the current group's dispatch is not 'event' —
    sh1_dms.c:11246-11287) is the FALLBACK when the grid is empty; the
    prediction alone is NOT sufficient: the master-chain files attach a
    COMPILED chain (k_semCChains, src/sh1_dms_dr_tab.h:6995-7006 — the
    armed entries) whose FIRST segment may enter at fnGroup != 0 —
    LAST12's 1-segment chain enters at fn group 1 (func_800E4714;
    sh1_dms_chain_segment0, sh1_dms.c:6145-6170), so its fg0 rows
    (func_800E3F30) never run and must not count as walked.  AQRM/PARK
    -> {0} (event dispatch, never auto-follow); UFO5 -> {0,1,2};
    LAST12 -> {1}; LAST5 -> {0,1}."""
    obs = {int(r[1]) for r in rows}
    if obs:
        return obs
    fgs = sem.get("fnGroups") or []
    if not fgs:
        return {0}
    groups, i = {0}, 0
    while i + 1 < len(fgs) and fgs[i].get("dispatch") != "event":
        i += 1
        groups.add(i)
    return groups


def window_seconds(name, cad):
    """The sized walk window N (audio seconds = the walk's engine-seconds:
    each dump-path tick consumes its dt of the audio timeline).  From the
    ENGINE's own measured ticks (driver_cadence.json), x1.5 + 30s margin;
    the finale family (no per-driver log) walks the fixed 260."""
    if name in FINALES:
        return FINALE_WINDOW_S
    secs = 0.0
    for k, e in cad.items():
        if k.split(".")[0] == name and isinstance(e, dict):
            secs += e.get("ticks", 0) * _tick_dt(e.get("meanVB", 1.0) * 1000)
    return int(min(300, max(60, math.ceil(secs * 1.5) + 30)))


# ---- the trace-form regexes (the walk's own prints; see the docstring)
END_RE = re.compile(
    r"\[cutscene\] driver walk: the DEFAULT clause — the cutscene END "
    r"\(step (-?\d+)\)")
MSG_START_RE = re.compile(r"\[cutscene\] msg (\d+) starts at step (-?\d+)")
SETSTATE_RE = re.compile(
    r"\[cutscene\] step (-?\d+): (\S+) SetState (\d+) \(Chara_AnimStateSet")
PLAYER_STATUS_RE = re.compile(
    r"\[cuttrace\] step (-?\d+): the player's status (\d+)")
NPC_ANIMROW_RE = re.compile(r"\[cuttrace\] NPC anim row (\d+) fires")
XA_FIRE_RE = re.compile(r"\[audio\] dialogue XA fires: sfxId (\d+)")
STEPTRACE_RE = re.compile(
    r"\[steptrace\] step=(-?\d+) fn=(\d+) timer=([0-9.]+)")
DUMPED_RE = re.compile(r"\[audio\] dumped (\d+) frames \(([0-9.]+) s\)")
NEVER_FOLLOW_RE = re.compile(
    r"\[cutscene\] fn group (\d+) END — event-dispatched groups")
HANDOFF_RE = re.compile(
    r"\[cuttrace\] fn group (\d+) END — the sequential hand-off to group (\d+)")
CRASH_RE = re.compile(r"Segmentation fault|Aborted|Assertion|PANIC")


def classify(name, text, sem, cad):
    """The deterministic classifier: text (the walk log) -> the verdict row.
    Only trace forms and the committed tables decide — never wall time."""
    rows = STEPTRACE_RE.findall(text)
    msgs = MSG_START_RE.findall(text)
    setstates = SETSTATE_RE.findall(text)
    plstat = PLAYER_STATUS_RE.findall(text)
    npcrows = NPC_ANIMROW_RE.findall(text)
    xa = XA_FIRE_RE.findall(text)
    end = END_RE.search(text)
    dumped = DUMPED_RE.search(text)
    never_follow = NEVER_FOLLOW_RE.search(text)
    handoffs = HANDOFF_RE.findall(text)

    groups = walked_groups(sem, rows)
    exp_msgs = [m for m in sem.get("msgs", [])
                if m.get("step", -1) >= 0 and m.get("fnGroup", 0) in groups]
    exp_anims = [c for c in sem.get("charaStates", [])
                 if c.get("step", -1) >= 0 and c.get("fnGroup", 0) in groups]
    exp_voice = [m for m in exp_msgs if m.get("audioCmds")]

    classes = []
    if end:
        classes.append("END")
    else:
        classes.append("MISSING_TAIL")
    if not msgs and exp_msgs:
        classes.append("MISSING_MSGS")
    if not setstates and exp_anims:
        classes.append("MISSING_ANIM")
    if not xa and exp_voice:
        classes.append("MISSING_DIALOGUE")

    # STALL>10s: frozen-timer runs, span in engine seconds on the walk's own
    # per-tick dt ladder (the run's steps' mvb; rule 2 falls back to the
    # driver mean, rule 3 the finale family, rule 4 the 1000 default —
    # exactly sh1_dms_cutscene_step_dt's ladder, sh1_dms.c:13171-13214).
    steps_ladder = {}
    drv_mean = {}
    for k, e in cad.items():
        if not isinstance(e, dict):
            continue
        base, _, fg = k.partition(".")
        if base == name:
            try:
                fg = int(fg)
            except ValueError:
                continue
            drv_mean[fg] = e.get("meanVB", 1.0) * 1000
            for s, mvb in (e.get("steps") or {}).items():
                steps_ladder[(fg, int(s))] = mvb * 1000

    def tick_dt_row(step, fn):
        if (fn, step) in steps_ladder:
            mvb = steps_ladder[(fn, step)]
        elif fn in drv_mean:
            mvb = drv_mean[fn]
        elif name in FINALES:
            mvb = 2014
        else:
            mvb = 1000
        return _tick_dt(mvb)

    stalls, run_val, run_span, run_step, run_fn = [], None, 0.0, None, None
    engine_s = 0.0
    for s, fn, t in rows:
        fn = int(fn)
        dt = tick_dt_row(int(s), fn)
        engine_s += dt
        if t == run_val:
            run_span += dt
            continue
        if run_val is not None and run_span > STALL_BAR_S:
            stalls.append({"timer": run_val, "step": run_step, "fn": run_fn,
                           "spanS": round(run_span, 2)})
        run_val, run_span, run_step, run_fn = t, dt, s, fn
    if run_val is not None and run_span > STALL_BAR_S:
        stalls.append({"timer": run_val, "step": run_step, "fn": run_fn,
                       "spanS": round(run_span, 2)})
    if stalls:
        classes.append("STALL>10s")

    return {
        "name": name,
        "classes": classes,
        "walk": {
            "endStep": int(end.group(1)) if end else None,
            "ticks": len(rows),
            "engineSeconds": round(engine_s, 1),
            "timerMax": max((float(t) for _, _, t in rows), default=0.0),
            "walkedFnGroups": sorted(groups),
            "neverAutoFollow": bool(never_follow),
            "handoffs": [int(h[1]) for h in handoffs],
        },
        "stalls": stalls,
        "forms": {
            "msgStarts": len(msgs),
            "setState": len(setstates),
            "playerStatus": len(plstat),
            "npcAnimRows": len(npcrows),
            "xaFires": len(xa),
            "xaIds": sorted(set(int(i) for i in xa)),
        },
        "expected": {
            "msgRows": len(exp_msgs),
            "charaStateRows": len(exp_anims),
            "voiceMsgRows": len(exp_voice),
        },
        "windowComplete": bool(dumped),
        "crashed": bool(CRASH_RE.search(text)),
    }


# ---- the runner
def _log_complete(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return False
    return bool(DUMPED_RE.search(text) or END_RE.search(text))


def run_walk(name, window, force=False):
    os.makedirs(LOGDIR, exist_ok=True)
    os.makedirs(WAVDIR, exist_ok=True)
    log = os.path.join(LOGDIR, name + ".log")
    if os.path.exists(log) and not force and _log_complete(log):
        return name, "cached"
    wav = os.path.join(WAVDIR, name.lower() + ".wav")
    env = dict(os.environ)
    env.update(FOGPOC_CUTTRACE="1", FOGPOC_VERBOSE="1", FOGPOC_STEPTRACE="1")
    cmd = ["stdbuf", "-o0", "-e0", "./fog_poc",
           "--cutscene", "input/anim/%s.DMS" % name, "--no-hud",
           "--audio-dump", wav, "--audio-seconds", str(window)]
    with open(log, "w", encoding="utf-8") as out:
        p = subprocess.Popen(cmd, cwd=REPO, env=env, stdout=out,
                             stderr=subprocess.STDOUT,
                             start_new_session=True)
        rc = p.wait()
    if os.path.exists(wav):
        try:
            os.unlink(wav)     # the log is the census material, not the wav
        except OSError:
            pass
    return name, ("walked rc=%d" % rc)


def main():
    usage = ("usage: w215_census_walk_test.py "
             "[--sample|--full|--from-logs] [--force] [--quiet] "
             "[--write-expected]\n")
    args = set(sys.argv[1:])
    if any(a not in ("--sample", "--full", "--from-logs", "--force",
                     "--quiet", "--write-expected") for a in args):
        sys.stderr.write(usage)
        return 2
    quiet = "--quiet" in args
    force = "--force" in args

    corpus = _load_corpus()
    cad, sems = _load_cadence(), _load_semantics()
    names = SAMPLE[:] if "--sample" in args else corpus
    if "--from-logs" not in args:
        have = {n for n in corpus
                if _log_complete(os.path.join(LOGDIR, n + ".log"))}
        if "--sample" not in args and "--full" not in args and not have:
            names = SAMPLE[:]        # cold cache: the cheap sample first
        todo = [n for n in names if force or n not in have]
        if todo:
            jobs = {n: window_seconds(n, cad) for n in todo}
            if not quiet:
                print("[census] walking %d cutscene(s): %s" % (
                    len(todo), ", ".join("%s(N=%d)" % (n, jobs[n])
                                         for n in todo)))
            with ThreadPoolExecutor(max_workers=3) as ex:
                futs = [ex.submit(run_walk, n, jobs[n], force) for n in todo]
                for fu in futs:
                    name, status = fu.result()
                    if not quiet:
                        print("[census]   %-8s %s" % (name, status))

    results = []
    for n in names:
        log = os.path.join(LOGDIR, n + ".log")
        if not os.path.exists(log):
            sys.stderr.write("[census] MISSING LOG for %s (--from-logs "
                             "refuses to guess)\n" % n)
            return 2
        with open(log, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
        if not DUMPED_RE.search(text) and not END_RE.search(text):
            sys.stderr.write("[census] INCOMPLETE LOG for %s (no dump/END "
                             "line — re-run without --from-logs)\n" % n)
            return 2
        results.append(classify(n, text, sems[n], cad))

    # the table (NAME | verdict classes | the stall point | notes)
    print("| NAME | verdict classes | stall point | notes |")
    print("|---|---|---|---|")
    n_clean = 0
    counts = {}
    for r in results:
        cls = "|".join(r["classes"])
        if r["classes"] == ["END"]:
            n_clean += 1
        for c in r["classes"]:
            counts[c] = counts.get(c, 0) + 1
        stall = ", ".join("t=%s step=%s fn=%s %.1fs" % (s["timer"], s["step"],
                                                        s["fn"], s["spanS"])
                          for s in r["stalls"]) or "-"
        notes = []
        if r["crashed"]:
            notes.append("CRASH MARKER IN LOG")
        if not r["windowComplete"] and "MISSING_TAIL" not in r["classes"]:
            notes.append("window-incomplete")
        if r["walk"]["neverAutoFollow"]:
            notes.append("fn0-only (event groups never follow)")
        if r["walk"]["handoffs"]:
            notes.append("handoff->%s" % r["walk"]["handoffs"])
        notes.append("%dt %.0fs; msgs %d/%d, setstate %d/%d, xa %d/%d"
                     % (r["walk"]["ticks"], r["walk"]["engineSeconds"],
                        r["forms"]["msgStarts"], r["expected"]["msgRows"],
                        r["forms"]["setState"],
                        r["expected"]["charaStateRows"],
                        r["forms"]["xaFires"], r["expected"]["voiceMsgRows"]))
        print("| %s | %s | %s | %s |" % (r["name"], cls, stall,
                                         "; ".join(notes)))
    print("\n[census] %d/%d clean END; class counts: %s" % (
        n_clean, len(results),
        ", ".join("%s=%d" % kv for kv in sorted(counts.items())) or "-"))

    if "--write-expected" in args:
        with open(EXPECTED, "w", encoding="utf-8") as f:
            json.dump({"schema": "w215-census-1",
                       "note": "generated by tools/tests/"
                               "w215_census_walk_test.py --full "
                               "--write-expected; verify byte-identical on "
                               "a fresh --full run (timing-free classes "
                               "only)",
                       "rows": results}, f, indent=1, sort_keys=True)
            f.write("\n")
        print("[census] WROTE the expected-state (%d rows) to %s" %
              (len(results), EXPECTED))
        return 0

    # the gate: byte-for-byte against the committed expected-state
    if not os.path.exists(EXPECTED):
        sys.stderr.write("[census] NO committed expected-state at %s — "
                         "run with --write-expected first\n" % EXPECTED)
        return 1
    with open(EXPECTED, "r", encoding="utf-8") as f:
        exp = json.load(f)
    got = {r["name"]: r for r in results}
    bad = []
    for row in exp["rows"]:
        n = row["name"]
        if n not in got:
            if "--full" in args:
                bad.append("%s: absent from this run" % n)
            continue      # --sample: the cheap leg checks only its own rows
        if json.dumps(got[n], sort_keys=True) != json.dumps(row,
                                                             sort_keys=True):
            bad.append("%s: row mismatch (classes %s vs committed %s)" %
                       (n, got[n]["classes"], row["classes"]))
    if len(results) > len(exp["rows"]):
        bad.append("row count %d vs committed %d" % (len(results),
                                                     len(exp["rows"])))
    if bad:
        for b in bad:
            sys.stderr.write("[census] MISMATCH %s\n" % b)
        sys.stderr.write("[census] GATE FAIL: the table is stale or "
                         "tampered (%d mismatch(es))\n" % len(bad))
        return 1
    if not quiet:
        print("[census] GATE PASS: all %d rows match the committed "
              "expected-state" % len(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
