#!/usr/bin/env python3
"""w233_godbirth_storm_test.py — W233 (W227's blueprint): THE E62CC
GOD-BIRTH STORM E2E gate.

THE OWNER'S #1 ISSUE: "the majority of the end of the cutscene doesn't
play (where god is supposed to be born and lightning effects)" — the
LAST4 (func_800E62CC) storm window. This gate boots the finale room
headless and proves the whole law landed:

  1. THE DEFAULT LAST4 WALK (the headless flags-FALSE law): rc=0, the
     full step walk to the END, the case-33 Cybil guard takes the FALSE
     leg (33 -> 38), the step-36 XA 4753 fire NEVER runs, and the three
     storm hook rows fire (step 0 act 7 = Rng_SetSeed(0) :6626, step 9
     act 5 = D7E50+D947C :6695-6696, step 11 act 4 = the D_800F4820 arm
     :6716-6720).
  2. THE STORM WINDOW RENDERS: the 7-shot md5 series over the storm
     window (t = 72, 78, 84, 90, 96, 102, 108 wall s = the timer's
     Q12(700) gate at frame 700 = wall t 70 through the fade at 112.2)
     is PAIRWISE-DISTINCT — the W219c fast-forward law (the storm tick
     advances per fast-forwarded tick, so consecutive frames differ:
     the CA noise grid + the row-7 spray animate).
  3. THE STORM EVIDENCE LINES: the D_800ED7E0 row-walk spawns print and
     the seeder's thunder-ambient print fire in the storm window
     (FOGPOC_CUTTRACE).
  4. THE Cybil-ALIVE LEG (FOGPOC_FLAG449=1 — the W233 branch-scope
     seam, the FOGPOC_CUTSKIP convention): the walk takes the TRUE leg
     (33 -> 34 -> ... -> 36 -> ... -> 41 -> the END), the step-36
     SD_Call(Sfx_XaAudio657) = 4753 fires (the branch-scoped fire the
     audio table carries @t=975), the case-36 grid-clear hook
     (func_800D7ED0, act 6) prints, and the case-38 ENDAA loadBranch
     queues its read. The leg runs under a kill clock and asserts on
     its TRACE: past the LAST4 END the walk chains toward ENDAA, whose
     standalone boot stalls on this room at origin/main already (the
     nine-walk note below) — the non-termination is the base's, not a
     regression.

  THE NINE-WALK MATRIX NOTE (the W227 blueprint's own list — LAST12
  LAST3 LAST4 LAST5 ENDAA ENDAB ENDBA ENDBB ENDC): only the LAST4
  standalone boot terminates headless on THRF9FD; the other standalone
  boots stall in the per-tick "E-SPLIT arm refused / weather SystemUpdate
  refused" loop at origin/main ALREADY (verified at the base commit
  BEFORE this change — a pre-existing property of the staged room, not a
  regression; the LAST12 + LAST5 coverage lives in
  tools/tests/w197_last5_chain_test.py, the chain boot, which PASSES).
  This gate therefore walks the storm driver (LAST4) on both legs; the
  family no-regression battery is w197 + cutscene_animstatus_gate +
  lightning_family_test + w233_storm_test.

Usage: python3 tools/tests/w233_godbirth_storm_test.py [BIN]
       BIN defaults to the repo's ./fog_poc.  The room GLB comes from
       $W197_LAST5_GLB or THRF9FD.glb next to the binary (the staged
       finale room).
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

BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
GLB = os.environ.get("W197_LAST5_GLB") or \
    os.path.join(REPO, "THRF9FD.glb")

STORM_SHOTS = [72, 78, 84, 90, 96, 102, 108]

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


def run(glbbin, secs, env_extra=None, shots=None, label=""):
    env = dict(os.environ)
    env["FOGPOC_VERBOSE"] = "1"
    env["FOGPOC_CUTTRACE"] = "1"
    env["FOGPOC_STEPTRACE"] = "1"
    if env_extra:
        env.update(env_extra)
    cmd = [glbbin, "--glb", GLB, "--cutscene", "LAST4",
           "--audio-seconds", str(secs)]
    if shots:
        for t, fn in shots:
            cmd += ["--shot", "t=%d,file=%s" % (t, fn)]
    p = subprocess.run(cmd, cwd=REPO, env=env, capture_output=True,
                       text=True, errors="replace", timeout=1200)
    out = (p.stdout or "") + (p.stderr or "")
    return p.returncode, out, cmd


def main():
    if not os.path.isfile(BIN):
        print("FATAL: no built binary at %s (run `make`)" % BIN)
        return 1
    if not os.path.isfile(GLB):
        print("FATAL: no staged finale-room GLB at %s (or set "
              "W197_LAST5_GLB)" % GLB)
        return 1
    tmp = tempfile.mkdtemp(prefix="w233_")

    # ---- 1+2+3. the default LAST4 walk + the md5 series ----------------
    shots = [(t, os.path.join(tmp, "f%d.png" % t)) for t in STORM_SHOTS]
    rc, out, cmd = run(BIN, 140, shots=shots)
    with open(os.path.join(tmp, "last4_default.log"), "w") as f:
        f.write(out)
    check("the default LAST4 storm walk runs rc=0 (%d shots)"
          % len(shots), rc == 0, "rc=%s" % rc)

    steps = [int(m) for m in
             re.findall(r"\[steptrace\] step=(-?\d+) fn=", out)]
    check("the walk reaches the storm window (the default leg's steps "
          "30, 33, 38, 39, 41 present)",
          all(s in steps for s in (30, 33, 38, 39, 41)),
          "max step seen: %s" % (max(steps) if steps else None))
    # the case-33 Cybil guard: the headless flags-FALSE default jumps
    # 33 -> 38 (func_800E62CC :6854, SysWork_StateStepSet(0, 38))
    jump33 = any(steps[i] == 33 and steps[i + 1] == 38
                 for i in range(len(steps) - 1))
    check("the case-33 guard takes the FALSE leg (the 33 -> 38 jump)",
          jump33)
    check("the step-36 XA 4753 fire NEVER runs on the default leg",
          "SD_Call(4753)" not in out)
    for stepno, act in ((0, 7), (9, 5), (11, 4)):
        check("the storm hook row prints: step %d act %d" % (stepno, act),
              ("step %d: the lightning hook (act %d" % (stepno, act))
              in out)

    # the md5 series — pairwise DISTINCT
    md5s = []
    for t, fn in shots:
        if not os.path.isfile(fn):
            check("the shot t=%d renders" % t, False, "no file")
            continue
        md5s.append(hashlib.md5(open(fn, "rb").read()).hexdigest())
    check("the 7 storm-window frames are pairwise-distinct "
          "(t=%s — the storm animates through the window)"
          % STORM_SHOTS, len(md5s) == 7 and len(set(md5s)) == 7,
          "md5s: %s..%s" % (md5s[0][:8] if md5s else "-",
                            md5s[-1][:8] if md5s else "-"))

    check("the D_800ED7E0 row-walk spawn prints fire (the storm rows)",
          re.search(r"\[cuttrace\] the D_800ED7E0 row walks: \d+ god-fx",
                    out) is not None)
    check("the storm seeder's thunder-ambient print fires "
          "(func_800D7D74, the weather machine's rand gate)",
          "the storm seeder fires" in out)

    # ---- 4. the Cybil-alive leg (the FOGPOC_FLAG449 seam) --------------
    # The alive leg walks the full LAST4 machine (33 -> 34 -> ... -> 41 ->
    # the END) and then chains toward ENDAA (the case-38 loadBranch's
    # queued FILE_ANIM_ENDAA_DMS read — "the other buffer; LAST4 keeps
    # playing", the port's own law) — the ENDAA continuation is the
    # standalone-boot stall this room already has at origin/main (the
    # nine-walk note above), so this leg is walked under a hard kill
    # clock and asserted on its TRACE, not on process exit.
    aliveLog = os.path.join(tmp, "last4_flag449.log")
    env449 = dict(os.environ)
    env449["FOGPOC_VERBOSE"] = "1"
    env449["FOGPOC_CUTTRACE"] = "1"
    env449["FOGPOC_STEPTRACE"] = "1"
    env449["FOGPOC_FLAG449"] = "1"
    cmd449 = [BIN, "--glb", GLB, "--cutscene", "LAST4",
              "--audio-seconds", "140"]
    with open(aliveLog, "w") as f449:
        p449 = subprocess.Popen(cmd449, cwd=REPO, env=env449,
                                stdout=f449, stderr=subprocess.STDOUT)
        try:
            p449.wait(timeout=420)
            alive_rc = p449.returncode
        except subprocess.TimeoutExpired:
            p449.kill()
            p449.wait()
            alive_rc = None
    with open(aliveLog, "r", errors="replace") as f449:
        out449 = f449.read()
    steps449 = [int(m) for m in
                re.findall(r"\[steptrace\] step=(-?\d+) fn=", out449)]
    alive_walk = all(s in steps449 for s in (34, 35, 36, 37, 39, 41))
    check("the FOGPOC_FLAG449 walk walks the Cybil-alive leg "
          "(33 -> 34 -> 35 -> 36 -> 37 -> ... -> 39 -> 41, the seam "
          "flips the case-33 guard)", alive_walk,
          "rc=%s (the ENDAA continuation stalls at the base — asserted "
          "on the trace)" % alive_rc)
    check("the step-36 SD_Call(4753) fires on the alive leg "
          "(Sfx_XaAudio657, map7_s03_3.c:6878)",
          "[cutscene] step 36: SD_Call(4753)" in out449)
    check("the case-36 grid-clear hook prints (func_800D7ED0, act 6)",
          "step 36: the lightning hook (act 6" in out449)
    check("the case-38 ENDAA loadBranch fires on the alive leg "
          "(Fs_QueueStartRead(FILE_ANIM_ENDAA_DMS) — the queued read, "
          "map7_s03_3.c:6899)",
          "Fs_QueueStartRead(FILE_ANIM_ENDAA_DMS, FS_BUFFER_18)"
          in out449)

    print()
    print("logs + shots: %s" % tmp)
    if fails:
        print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
        return 1
    print("ALL PASS — the E62CC god-birth storm law (the rows, the "
          "seeder, the noise grid, the bolts, the 4753 alive-leg fire)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
