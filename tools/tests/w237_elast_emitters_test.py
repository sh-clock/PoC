#!/usr/bin/env python3
"""w237_elast_emitters_test.py — W237: THE GOD-BIRTH ENDING EMITTERS E2E
gate (the W234 verdict's #1 remain — "the ELAST G2-G7 ln-hook rows are
stubbed ... the god-birth lightning choreography is missing wholesale").

THE OWNER'S ISSUE: "on LAST5 the majority of the end doesn't play (where
god is supposed to be born and lightning effects)" — the USERPATH W237
audit's ONE real code defect at HEAD. This gate boots the three
ending-continuation walks headless and proves the emitter choreography
landed:

  1. THE WALK COMPLETES (each driver's full step machine, the W137
     interleaved ENDAA/ENDAB halves included) — the no-shot boot (the
     wall-paced walk; the standalone ending boots do not TERMINATE
     headless — the post-END E-SPLIT refusal loop, the nine-walk note
     in w233_godbirth_storm_test.py — so every boot runs under a kill
     clock and asserts on the TRACE, never on process exit).
  2. THE CASE HOOKS FIRE (each driver's own D_800F4820-family writes):
     ENDAA's case-1 arm (:7296-7302) + the case-12 freeze (:7356-7358)
     + the case-17/20/23/27 gate writes (:7420-7427/:7455-7458/:7497/
     :7513-7519) + the case-31 stand-down (:7539-7541); ENDBA's case-1
     arm (:7699-7703) + the case-4 grid-gate clear (:7741) + the USA
     case-8 stand-down (:7770); ENDC's case-0 arm (:7904-7908) + the
     case-3 grid clear (func_800D7ED0 :7924).
  3. THE ROW WALKS SPAWN (the [cuttrace] D_800ED8EC/984/9BC god-fx
     prints — func_800DA774 at :7629/:7855/:8019) and the ENDAA
     standing-bolt window paints (steps 1..6 -> D_800F4830 = 3 ->
     func_800D8858(2), :7644/:8250).
  4. THE PIXEL EVIDENCE (a second, shot-carrying boot per walk): the
     emitter-window frames render and are pairwise-distinct (the
     god-fx sprites + the bolts animate — the W219c fast-forward law),
     and — when W237_BASE_BIN names the pre-W237 binary — the ENDAA
     emitter-window frames DIFFER from the base's at the same wall
     times (the audit's "the frames must DIFFER from pre-ELAST main in
     the emitter window").

THE TWO-BOOT SHAPE: the emitter sprays fill the 80-slot world pool and
the shot fast-forward renders EVERY intermediate tick (the W219 sim
law) — the emitter family's own software-blit cost makes a shot-carrying
boot several times slower than the wall-paced walk, so the completion
checks ride the no-shot boot and the pixel checks ride a short shot
boot that only needs to REACH the shot times.

Usage: python3 tools/tests/w237_elast_emitters_test.py [BIN]
       BIN defaults to the repo's ./fog_poc.  The room GLB comes from
       $W197_LAST5_GLB or THRF9FD.glb next to the binary (the staged
       finale room).  W237_BASE_BIN (optional) = the pre-W237 binary
       for the pixel-diff evidence.
Exit 0 PASS / 1 FAIL.  The shots + logs go to a temp dir (never the repo).
"""
import hashlib
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))   # tools/tests
REPO = os.path.dirname(os.path.dirname(HERE))       # the repo root

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


def boot(glbbin, cutscene, secs, shots, out_path, kill_after):
    """The kill-clocked boot: the standalone ending boots do not
    terminate headless (the post-END E-SPLIT loop); the walk itself
    completes well inside the clock. Returns the full captured output."""
    env = dict(os.environ)
    env["FOGPOC_VERBOSE"] = "1"
    env["FOGPOC_CUTTRACE"] = "1"
    env["FOGPOC_STEPTRACE"] = "1"
    cmd = [glbbin, "--glb", GLB, "--cutscene", cutscene,
           "--audio-seconds", str(secs)]
    for t, fn in shots:
        cmd += ["--shot", "t=%d,file=%s" % (t, fn)]
    with open(out_path, "w") as f:
        p = subprocess.Popen(cmd, cwd=REPO, env=env, stdout=f,
                             stderr=subprocess.STDOUT)
        try:
            p.wait(timeout=kill_after)
            rc = p.returncode
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
            rc = None
    with open(out_path, "r", errors="replace") as f:
        return rc, f.read()


def md5_of(fn):
    return hashlib.md5(open(fn, "rb").read()).hexdigest()


def main():
    global BIN, GLB
    if not os.path.isfile(BIN):
        print("FATAL: no built binary at %s (run `make`)" % BIN)
        return 1
    if not os.path.isfile(GLB):
        print("FATAL: no staged finale-room GLB at %s (or set "
              "W197_LAST5_GLB)" % GLB)
        return 1
    tmp = tempfile.mkdtemp(prefix="w237_")

    # ---- 1. the ENDAA walk (func_800E787C) ----------------------------
    rc, out = boot(BIN, "ENDAA", 100, [],
                   os.path.join(tmp, "endaa.log"), 150)
    steps = sorted(set(int(m) for m in
                       re.findall(r"\[steptrace\] step=(-?\d+) fn=", out)))
    check("the ENDAA walk covers the full machine (steps 0..35, the "
          "ENDAA/ENDAB interleaved halves, the 36 default)",
          all(s in steps for s in (1, 2, 6, 7, 9, 11, 12, 16, 17, 20,
                                   23, 27, 31, 35, 36)),
          "max step: %s" % (steps[-1] if steps else None))
    hooks = set((int(a), int(b), int(c)) for a, b, c in
                re.findall(r"step (\d+): the lightning hook \(act (\d+), "
                           r"arg (\d+)", out))
    for stepno, act, arg in ((1, 8, 0), (12, 10, 3), (17, 10, 4),
                             (20, 10, 5), (23, 10, 6), (27, 10, 7),
                             (31, 10, 8)):
        check("the ENDAA case hook fires: step %d (act %d, arg %d)"
              % (stepno, act, arg), (stepno, act, arg) in hooks)
    check("the ENDAA walk END fires the default-clause stand-down "
          "(the -1 row — D_800F4820 = 0, :7592)",
          "the END: the lightning hook's default-clause clear" in out)
    check("the D_800ED8EC row-walk spawn prints fire (the ENDAA rows, "
          "func_800DA774 @ :7629)",
          re.search(r"\[cuttrace\] the D_800ED8EC row walks: \d+ god-fx",
                    out) is not None)
    check("the standing-bolt window paints (D_800F4830 = 3 -> "
          "func_800D8858(2), :7644/:8250)",
          re.search(r"\[cuttrace\] the D_800F4830 bolt paints: anchor 2",
                    out) is not None)

    # ---- 2. the ENDBA walk (func_800E86BC) ----------------------------
    rc, out_b = boot(BIN, "ENDBA", 100, [],
                     os.path.join(tmp, "endba.log"), 150)
    hooks_b = set((int(a), int(b), int(c)) for a, b, c in
                  re.findall(r"step (\d+): the lightning hook \(act (\d+), "
                             r"arg (\d+)", out_b))
    for stepno, act, arg in ((1, 8, 1), (4, 10, 9), (8, 9, 1)):
        check("the ENDBA case hook fires: step %d (act %d, arg %d)"
              % (stepno, act, arg), (stepno, act, arg) in hooks_b)
    check("the ENDBA walk END fires the default-clause stand-down "
          "(:7819)",
          "the END: the lightning hook's default-clause clear" in out_b)
    check("the D_800ED984 row-walk spawn prints fire (the ENDBA rows, "
          "func_800DA774 @ :7855)",
          re.search(r"\[cuttrace\] the D_800ED984 row walks: \d+ god-fx",
                    out_b) is not None)

    # ---- 3. the ENDC walk (func_800E8D20) -----------------------------
    rc, out_c = boot(BIN, "ENDC", 100, [],
                     os.path.join(tmp, "endc.log"), 150)
    hooks_c = set((int(a), int(b), int(c)) for a, b, c in
                  re.findall(r"step (\d+): the lightning hook \(act (\d+), "
                             r"arg (\d+)", out_c))
    for stepno, act, arg in ((0, 8, 2), (3, 10, 10)):
        check("the ENDC case hook fires: step %d (act %d, arg %d)"
              % (stepno, act, arg), (stepno, act, arg) in hooks_c)
    check("the ENDC walk END fires the default-clause stand-down "
          "(:7979)",
          "the END: the lightning hook's default-clause clear" in out_c)
    check("the D_800ED9BC row-walk spawn prints fire (the ENDC rows, "
          "func_800DA774 @ :8019)",
          re.search(r"\[cuttrace\] the D_800ED9BC row walks: \d+ god-fx",
                    out_c) is not None)

    # ---- 4. THE PIXEL EVIDENCE (the shot boots) -----------------------
    # The emitter windows in wall time (the 10x sampler law): the row
    # windows are steps 2..11 (timer 0..98 -> wall ~0-10 s) and 16..30
    # (timer 99..340 -> wall ~10-34 s, the letterbox holds included);
    # the standing-bolt window is the first ~6 wall seconds.
    # The shot windows target the VISIBLE emitter rows: t=3 the
    # standing-bolt + near-anchor window (steps 2-6, D_800F4830 = 3),
    # t=14 the step-12/13 near-anchor chain, t=22 the step-17+ grid-on
    # window. THE PAGE-HOLD WINDOWS ARE BYTE-SAME ON BOTH BUILDS BY
    # DESIGN (the engine's own letterbox holds — e.g. the step-3 pages
    # and the late msg-87/90 farewell windows paint black frames; the
    # far-anchor rows (100.3, -10, -139.6) paint sub-pixel at 59 m) —
    # the pixel law is asserted on the three VISIBLE windows.
    endaa_shots = [(t, os.path.join(tmp, "endaa_f%d.png" % t))
                   for t in (3, 14, 22)]
    rc, _ = boot(BIN, "ENDAA", 40, endaa_shots,
                 os.path.join(tmp, "endaa_shots.log"), 300)
    md5s = [md5_of(fn) for _, fn in endaa_shots if os.path.isfile(fn)]
    check("the ENDAA emitter-window frames render (3 shots)",
          len(md5s) == 3)
    check("the ENDAA emitter-window frames are pairwise-distinct (the "
          "god-fx sprites + the bolts animate through the window)",
          len(md5s) == 3 and len(set(md5s)) == 3,
          "md5s: %s..%s" % (md5s[0][:8] if md5s else "-",
                            md5s[-1][:8] if md5s else "-"))

    if BASE_BIN and os.path.isfile(BASE_BIN):
        base_shots = [(t, os.path.join(tmp, "base_endaa_f%d.png" % t))
                      for t, _ in endaa_shots]
        rc, _ = boot(BASE_BIN, "ENDAA", 40, base_shots,
                     os.path.join(tmp, "base_endaa.log"), 260)
        diffs = []
        for (t, mine_fn), (_, base_fn) in zip(endaa_shots, base_shots):
            if os.path.isfile(mine_fn) and os.path.isfile(base_fn):
                da = open(base_fn, "rb").read()
                db = open(mine_fn, "rb").read()
                same = (da == db)
                diffs.append((t, same))
        check("the ENDAA emitter-window frames DIFFER from the pre-W237 "
              "binary (the emitter sprites/bolts paint — the audit's "
              "pixel law)", len(diffs) == 3 and
              all(not same for _, same in diffs),
              "per t: %s" % ", ".join("t=%d:%s" % (t, "DIFFERS" if not s
                                        else "same") for t, s in diffs))
    else:
        print("note: W237_BASE_BIN not set — the pre-W237 pixel-diff "
              "evidence leg skipped (set it to the base binary to run)")

    print()
    print("logs + shots: %s" % tmp)
    if fails:
        print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
        return 1
    print("ALL PASS — the god-birth ending emitters (the ENDAA/ENDBA/"
          "ENDC rows, the weather machines, the standing bolts, the "
          "freeze window)")
    return 0


if __name__ == "__main__":
    BIN = sys.argv[1] if len(sys.argv) > 1 else \
        os.path.join(REPO, "fog_poc")
    GLB = os.environ.get("W197_LAST5_GLB") or \
        os.path.join(REPO, "THRF9FD.glb")
    BASE_BIN = os.environ.get("W237_BASE_BIN") or ""
    sys.exit(main())
