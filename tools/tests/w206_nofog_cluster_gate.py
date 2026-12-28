#!/usr/bin/env python3
"""W206 — THE NOFOG MASK-CLUSTER BILLBOARD-COLOR GATE.

THE BUG (W206 audit, render chunk, finding A-3; every cite verified live):
  transform_item2's cluster gate
      if (env && R->fogEnabled && bbCluster) { isBillboard = 1; ... }
  tied the MASK-cluster BILLBOARD COLOR law (Gfx_BillboardDraw's NCT
  colors, billboard.c:152-250) to the renderer's fog flag.  The engine
  computes the billboard colors for EVERY fog state:

      billboard.c:141-145   if (!worldEnvWork->isFogEnabled)
                                fogAlpha = Q12(1.0f);
                            else
                                fogAlpha = Q12(1.0f) - Q8_TO_Q12(...);
      billboard.c:152-250   the color law runs ON (only the fogAlpha
                            multiply is skipped when fog is off);
      billboard.c:303       the VEIL alone is fog-gated (isFogEnabled).

  So every fog-off boot (--nofog; a camdat with nighton=false;
  --worldstage — sh1_main.c:7118 lists the fogEnabled=0 setters) dropped
  the leaf clusters onto the func_80057658 mesh light with its light<8
  cliff (the documented bush-flicker law this path exists to replace),
  while the w77 diamond rebuild (bbCluster-gated, NOT fog-gated) kept
  billboard geometry — colors and geometry diverged.  The v7 note's own
  claim ("the debug flag now only affects the fog ramp/veil/clear ...
  never the light mode") was false for the cluster color PATH until
  this fix.

THE GATE (E2E, the FOGPOC_BBDUMP v20 diag seam — sh1_billboard.c:103-111
writes one "anchor=(...) fogOn=N ..." line per cluster per frame):
  R1  --nofog boot:      >= 1 anchor line with fogOn=0   (the LAW;
                         the OLD code writes ZERO — the discriminator)
  R2  default boot:      >= 1 anchor line with fogOn=1   (the control;
                         true on OLD and NEW)
  R3  both boots wrote their --shot PNG (the render ran).

Usage:  python3 tools/tests/w206_nofog_cluster_gate.py
        (needs the built fog_poc + glbs/THRF9FD.glb — the BILLBOARDS_g*
        MASK-cluster room; $FOG_POC_BIN / $W206_GLB override)
Exit:   0 all PASS, 1 any FAIL
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = os.environ.get("FOG_POC_BIN", os.path.join(REPO, "fog_poc"))
GLB = os.environ.get("W206_GLB", os.path.join(REPO, "glbs", "THRF9FD.glb"))
CAMDAT = os.environ.get("W206_CAMDAT", os.path.join(REPO, "input", "camdat.json"))

if not os.path.isfile(BIN):
    print(f"FAIL: built fog_poc not found at {BIN} (build first)")
    sys.exit(1)
if not os.path.isfile(GLB):
    for c in (os.path.join(REPO, "THRF9FD.glb"),
              os.path.join(REPO, "input", "THRF9FD.glb")):
        if os.path.isfile(c):
            GLB = c
            break
    else:
        print(f"FAIL: cluster-room GLB not found ({GLB})")
        sys.exit(1)


def run_boot(workdir, tag, extra):
    """One --shot boot in its own scratch dir; returns (fogOn counts, ok)."""
    bbd = os.path.join(workdir, f"bbdump_{tag}.txt")
    png = os.path.join(workdir, f"shot_{tag}.png")
    env = dict(os.environ, FOGPOC_BBDUMP="1")
    # sh_billboard.c appends to CWD's bbdump.txt — run with cwd=workdir and
    # rename the file after each boot so the two runs never mix.
    r = subprocess.run(
        [BIN, "--glb", GLB, "--camdat", CAMDAT, "--input",
         os.path.join(REPO, "input"),
         "--shot", f"t=1.0,file={png}"] + extra,
        cwd=workdir, env=env, capture_output=True, text=True, timeout=180)
    produced = os.path.join(workdir, "bbdump.txt")
    if os.path.isfile(produced):
        os.replace(produced, bbd)
    counts = {}
    if os.path.isfile(bbd):
        txt = open(bbd, encoding="utf-8", errors="replace").read()
        for m in re.finditer(r"fogOn=(\d)", txt):
            counts[m.group(1)] = counts.get(m.group(1), 0) + 1
    return counts, os.path.isfile(png), r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    fails = 0

    def gate(name, ok, detail=""):
        nonlocal fails
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))
        if not ok:
            fails += 1

    with tempfile.TemporaryDirectory(prefix="w206_nofog_") as td:
        print("== W206 nofog MASK-cluster billboard-color gate "
              f"({os.path.basename(GLB)})")
        c_nofog, png_nofog, rc_nofog, log_nofog = run_boot(td, "nofog", ["--nofog"])
        # the control: a DAY-stage boot — the shipped camdat boots
        # nighton=true (the night env preset carries isFogEnabled=0, so
        # fogOn=0 there too); --worldstage 1 is the classic foggy-street
        # day boot with env fog ON (the v13+ law: the camdat fogon hint no
        # longer gates the pipeline — sh1_main.c:7115-7125).
        c_fog, png_fog, rc_fog, log_fog = run_boot(td, "fog", ["--worldstage", "1"])

        print(f"  nofog boot: rc={rc_nofog} fogOn counts={c_nofog} png={png_nofog}")
        print(f"  default boot: rc={rc_fog} fogOn counts={c_fog} png={png_fog}")

        gate("R1 the law: --nofog runs the billboard color path (fogOn=0 lines)",
             c_nofog.get("0", 0) >= 1,
             f"{c_nofog.get('0', 0)} fogOn=0 anchor lines "
             "(0 on the unfixed tree — the discriminator)")
        gate("R2 control: the default boot still colors the clusters (fogOn=1)",
             c_fog.get("1", 0) >= 1, f"{c_fog.get('1', 0)} fogOn=1 anchor lines")
        gate("R3a the --nofog boot rendered (--shot PNG written)", png_nofog)
        gate("R3b the default boot rendered (--shot PNG written)", png_fog)

    print("=" * 72)
    if fails:
        print(f"W206 nofog-cluster gate: {fails} FAIL")
        return 1
    print("W206 nofog-cluster gate: ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
