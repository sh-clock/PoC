#!/usr/bin/env python3
"""last5_attribution_test.py — the W220-A1 DRIVER-ATTRIBUTION gate.

THE LAW (the label-preservation law, sh1_dms.c's sh1_dms_chain_boot_rows):
a --cutscene-mode NAME boot arms NAME's OWN driver. The finale chain
master's case-0 container swap (Fs_QueueStartRead(FILE_ANIM_LAST12_DMS,
FS_BUFFER_20) + D_800F4806 = 0, map7_s03_3.c:5307/:5311) stands down when
the boot requests a LATER chain segment's own DMS (LAST5 — the no-vial leg
the engine serves sampled in FS_BUFFER_18, :5435/:5441), so a LAST5 boot
walks LAST5's rows (func_800E70F0/func_800E7380 — its own 9 msgs /
6 stepInc), NOT LAST12's. Before W220-A1 both boots armed the LAST12
driver table and rendered byte-identical (the W219-A4 §3 finding).

CHECKS (all must pass):
  1. ATTRIBUTION — the armed driver IS the boot's own name: the
     "driver SEMANTICS armed from the COMPILED tables (NAME:" line names
     LAST5 for the LAST5 boot and LAST12 for the LAST12 boot (its own
     chain head — unchanged behavior), and never the other way round.
     The E-SPLIT refusal's "active driver (NAME)" (when it fires) too.
  2. DIVERGENCE  — the two boots' t=4 renders DIFFER (before the fix
     they were byte-identical: md5(LAST5_t4) == md5(LAST12_t4)).
  3. WALK        — with FOGPOC_STEPTRACE=1 the LAST5 boot walks its OWN
     first message (74 — func_800E70F0 case 1, map7_s03_3.c:7029), not
     LAST12's (24).

Usage: python3 -I last5_attribution_test.py [BIN] [GLB]
       BIN defaults to the repo's ./fog_poc, GLB to THRF9FD.glb (the
       repo-staged room — the loose input/anim/LAST5.DMS / LAST12.DMS
       serve the containers; no corpus needed). When the staged GLB
       carries the SH1X cutscene embed (the corpus ER03FD), the embed's
       "driver table from the ROOM GLB embed (NAME:" line is asserted
       too; the embed-less GLB exercises the compiled-fallback leg.
Exit 0 PASS / 1 FAIL. The renders go to a temp dir (the repo's shots/
is never touched)."""

import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))


def boot(bin_path, glb, name, shot, env_extra=None):
    """One --cutscene-mode boot; returns (log text, exit code)."""
    env = dict(os.environ)
    env["FOGPOC_STEPTRACE"] = "1"
    if env_extra:
        env.update(env_extra)
    cmd = [bin_path, "--glb", glb, "--cutscene-mode", name,
           "--input", os.path.join(REPO, "input"),
           "--shot", "t=4,file=" + shot]
    r = subprocess.run(cmd, cwd=REPO, env=env, capture_output=True,
                       text=True, timeout=600)
    return r.stdout + r.stderr, r.returncode


def main():
    bin_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
    glb = sys.argv[2] if len(sys.argv) > 2 else os.path.join(REPO, "THRF9FD.glb")
    ok = True

    def check(cond, label, detail=""):
        nonlocal ok
        print("[%s] %s%s" % ("PASS" if cond else "FAIL", label,
                             (" — " + detail) if detail else ""))
        if not cond:
            ok = False

    with tempfile.TemporaryDirectory() as td:
        logs, pngs = {}, {}
        for name in ("LAST5", "LAST12"):
            png = os.path.join(td, "%s_t4.png" % name)
            log, rc = boot(bin_path, glb, name, png)
            logs[name], pngs[name] = log, png
            check(rc == 0, "%s boot exits 0" % name, "rc=%d" % rc)

        # 1. ATTRIBUTION — the armed driver is the boot's own name
        for name, other in (("LAST5", "LAST12"), ("LAST12", "LAST5")):
            own = "driver SEMANTICS armed from the COMPILED tables (%s:" % name
            wrong = "driver SEMANTICS armed from the COMPILED tables (%s:" % other
            check(own in logs[name],
                  "%s boot arms its OWN compiled driver" % name)
            check(wrong not in logs[name],
                  "%s boot does not arm the OTHER driver" % other)
            # the embed line, when the staged GLB carries the embed
            emb_own = "driver table from the ROOM GLB embed (%s:" % name
            emb_other = "driver table from the ROOM GLB embed (%s:" % other
            has_embed = ("driver table from the ROOM GLB embed (" in logs[name])
            if has_embed:
                check(emb_own in logs[name] and emb_other not in logs[name],
                      "%s boot's embed table names %s" % (name, name))
            # the E-SPLIT refusal names the ACTIVE driver (when it fires)
            act = "active driver (%s)" % name
            act_other = "active driver (%s)" % other
            if "active driver (" in logs[name]:
                check(act in logs[name] and act_other not in logs[name],
                      "%s boot's E-SPLIT refusals name %s" % (name, name))

        # 2. DIVERGENCE — the renders are no longer byte-identical
        def md5(p):
            import hashlib
            with open(p, "rb") as f:
                return hashlib.md5(f.read()).hexdigest()
        a, b = md5(pngs["LAST5"]), md5(pngs["LAST12"])
        check(a != b, "the t=4 renders DIVERGE (LAST5 != LAST12)",
              "%s vs %s" % (a[:12], b[:12]))

        # 3. WALK — each boot walks its OWN first msg (steptrace)
        check("msgIdx=74" in logs["LAST5"],
              "LAST5 walks its own first msg (74 — func_800E70F0 case 1)")
        check("msgIdx=24" in logs["LAST12"],
              "LAST12 walks its own first msg (24)")

    print("last5_attribution_test: %s" % ("ALL PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
