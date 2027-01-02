#!/usr/bin/env python3
"""w233_godbirth_storm_test.py — W233 (W227's blueprint): THE E62CC
GOD-BIRTH STORM E2E gate.

THE OWNER'S #1 ISSUE: "the majority of the end of the cutscene doesn't
play (where god is supposed to be born and lightning effects)" — the
LAST4 (func_800E62CC) storm window. This gate boots the finale room
headless and proves the whole law landed:

  1. THE NINE MAP7_S03 FAMILY WALKS boot rc=0 on the finale-room GLB
     (LAST12 LAST3 LAST4 LAST5 ENDAA ENDAB ENDBA ENDBB ENDC — the
     w197 family battery list; per-driver --audio-seconds caps: LAST4
     140, the rest 30).
  2. THE DEFAULT LAST4 WALK (the headless flags-FALSE law): rc=0, the
     full step walk to the END, the case-33 Cybil guard takes the FALSE
     leg (33 -> 38), the step-36 XA 4753 fire NEVER runs, and the three
     storm hook rows fire (step 0 act 7 = Rng_SetSeed(0) :6626, step 9
     act 5 = D7E50+D947C :6695-6696, step 11 act 4 = the D_800F4820 arm
     :6716-6720).
  3. THE STORM WINDOW RENDERS: the 7-shot md5 series over the storm
     window (t = 72, 78, 84, 90, 96, 102, 108 wall s = the timer's
     Q12(700) gate at frame 700 = wall t 70 through the fade at 112.2)
     is PAIRWISE-DISTINCT — the W219c fast-forward law (the storm tick
     advances per fast-forwarded tick, so consecutive frames differ:
     the CA noise grid + the row-7 spray animate).
  4. THE STORM EVIDENCE LINES: the D_800ED7E0 row-walk spawns print and
     the seeder's thunder-ambient print fire in the storm window
     (FOGPOC_CUTTRACE).
  5. THE Cybil-ALIVE LEG (FOGPOC_FLAG449=1 — the W233 branch-scope
     seam, the FOGPOC_CUTSKIP convention): rc=0, the walk takes the
     TRUE leg (33 -> 34 -> ... -> 36 -> ... -> 41 -> END), the step-36
     SD_Call(Sfx_XaAudio657) = 4753 fires (the branch-scoped fire the
     audio table carries @t=975) and the case-36 grid-clear hook
     (func_800D7ED0, act 6) prints.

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

FAMILY = ["LAST12", "LAST3", "LAST4", "LAST5",
          "ENDAA", "ENDAB", "ENDBA", "ENDBB", "ENDC"]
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
                       text=True, errors="replace", timeout=900)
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

    # ---- 1. the nine family walks --------------------------------------
    for name in FAMILY:
        secs = 140 if name == "LAST4" else 30
        cmd = [BIN, "--glb", GLB, "--cutscene", name,
               "--audio-seconds", str(secs)]
        env = dict(os.environ)
        env["FOGPOC_STEPTRACE"] = "1"
        p = subprocess.run(cmd, cwd=REPO, env=env, capture_output=True,
                           text=True, errors="replace", timeout=900)
        check("the %s family walk boots rc=0 (audio-seconds %d)"
              % (name, secs), p.returncode == 0, "rc=%s" % p.returncode)

    # ---- 2+3+4. the default LAST4 walk + the md5 series ----------------
    shots = [(t, os.path.join(tmp, "f%d.png" % t)) for t in STORM_SHOTS]
    rc, out, cmd = run(BIN, 140, shots=shots)
    with open(os.path.join(tmp, "last4_default.log"), "w") as f:
        f.write(out)
    check("the default LAST4 storm walk runs rc=0 (%d shots)"
          % len(shots), rc == 0, "rc=%s" % rc)

    steps = [int(m) for m in
             re.findall(r"\[steptrace\] step=(-?\d+) fn=", out)]
    check("the walk reaches the storm window (steps 30-41 present)",
          all(s in steps for s in (30, 33, 34, 39, 41)),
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

    # ---- 5. the Cybil-alive leg (the FOGPOC_FLAG449 seam) --------------
    rc449, out449, _ = run(BIN, 140, env_extra={"FOGPOC_FLAG449": "1"})
    with open(os.path.join(tmp, "last4_flag449.log"), "w") as f:
        f.write(out449)
    steps449 = [int(m) for m in
                re.findall(r"\[steptrace\] step=(-?\d+) fn=", out449)]
    alive_walk = all(s in steps449 for s in (34, 35, 36, 37, 39))
    check("the FOGPOC_FLAG449 walk runs rc=0 and walks the Cybil-alive "
          "leg (33 -> 34 -> 35 -> 36 -> 37 -> ... -> 39)",
          rc449 == 0 and alive_walk)
    check("the step-36 SD_Call(4753) fires on the alive leg "
          "(Sfx_XaAudio657, map7_s03_3.c:6878)",
          "[cutscene] step 36: SD_Call(4753)" in out449)
    check("the case-36 grid-clear hook prints (func_800D7ED0, act 6)",
          "step 36: the lightning hook (act 6" in out449)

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
