#!/usr/bin/env python3
"""w198_leash_quant_gate.py — W198-F4 (W198-D finding F5): the 16 m
close-range leash's shift-quantized magnitude gate.

THE BUG THIS GATES (src/sh1_water.c, sh1x_close_range_points): the engine
leashes the fog-ON projection at

    draw.c:377-379  if (vwRet3DLength(projPos.vx - player->position.vx,
                                     Q12(0.0f),
                                     projPos.vz - player->position.vz)
                       > Q12(16.0f))

vwRet3DLength (vc_main.c:2944-2954, 0x80085B1C) is the SHIFT-QUANTIZED
magnitude:

    mag   = MAX(MAX(ABS(x), ABS(y)), ABS(z));
    shift = Math_MagnitudeShiftGet(mag);      // player_control.c:9390-9411
    x >>= shift; y >>= shift; z >>= shift;
    return SquareRoot0(SQUARE(x)+SQUARE(y)+SQUARE(z)) << shift;

with the shift classes (player_control.c:9390-9411): 0 below Q12(4)=16384,
4 up to Q12(64)-1=262143, 8 up to Q12(1024)-1, else 12. The 16 m leash
band (separation ~65536 Q12, max component >= 65536/sqrt(2) > 16384) is
the SHIFT-4 class: the returned magnitude is a multiple of 16 Q12 counts
(16/4096 m = 3.90625 mm), floor-shifted per component (>> floors toward
-inf: magnitudes FLOOR for positive components, CEIL for negative ones),
within one lattice step of the exact floor(sqrt) on either side.

The PoC had the EXACT form —
    int64_t mag = (int64_t)floor(sqrt((double)dx*dx + (double)dz*dz));
(the site's own comment flagged it: "the port's exact-isqrt idiom ... vs
the engine's pre-shift form") — so the leash verdict differed from the
engine's wherever the two forms straddle Q12(16):

  POSITIVE axis:  exact in (65536, 65551] -> the PoC leashed, the engine
                  holds (quantized = 65536): a 15-count (3.66 mm) band.
  NEGATIVE axis:  the floor-shift's magnitude-CEIL inflates the shifted
                  components: e.g. (dx, dz) = (-65473, -2881) -> exact
                  65536 (the PoC held) but quantized 65552 (the engine
                  LEASHED) — the opposite flip.

THE #993 TWIN LAW: W194 P2-1 (PR #993) already ported the exact
vwRet3DLength mirror for the r2 family (r2_sqrt0 / r2_magnitude_shift_get
/ r2_ret_3d_length, sh1_playback_selfview.c:1248-1272; the vc_* pair,
sh1_vcam.c:176/240-255). Those statics live LATER in the unity TU than
sh1_water.c, so the fix ports the same twin locally (sh_cs_sqrt0 /
sh_cs_magnitude_shift_get / sh_cs_ret_3d_length) — the TU-ordering twin
discipline (cf. r2_ratan2). sh1_sh1x_ot.c's sh_cs_dist_edge_q8 KEEPS the
exact double form BY PROOF: its components are Q8 counts (16 m = 4096
counts, deep in the shift-0 class < 16384 counts = 64 m at the Q8 scale
where the pre-shift is the identity) — every admission/ranking decision
sits below the quantization boundary, so the forms are equal there.

WHAT THIS GATE DOES (the w189/w181 unity-prefix harness class; every
run REBUILDS both harnesses — the W187-AUD hazard rule):
  1. compiles tools/tests/w198_leash_quant_harness.c against THIS tree
     (the real unity prefix through src/sh1_water.c; the player staged on
     the REAL g_anmInsts walk) AND against the pristine-main base tree
     (--base, default /tmp/w198-fix4/base — `git worktree add
     /tmp/w198-fix4/base origin/main`);
  2. THE LAW: on the branch build the leash verdict follows the
     QUANTIZED form — one boundary case per disagreement direction plus
     both agreement edges, each asserted against the expectation
     recomputed HERE from vc_main.c:2944-2954 (independent python
     transcription, exact integer arithmetic);
  3. THE DISCRIMINATOR: on the base build the verdict follows the EXACT
     form (the old site's own law), and in every disagreement case the
     two builds' outputs DIFFER — proving the gate catches the bug it
     was written for and the fix changes exactly this band;
  4. THE SWEEP: the full positive axis band dx in [65520, 65560] through
     BOTH builds — the verdicts must flip exactly where the python band
     math says (disagreement iff exact in (65536, 65551]);
  5. THE CONTROLS: posX/posZ always echo the player; the fog-OFF branch
     never leashes (player + 1 m facing, draw.c:386-391).

usage: python3 tools/tests/w198_leash_quant_gate.py [--base DIR]
exit:  0 all PASS, 1 any FAIL
"""
import argparse
import math
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
HARNESS = os.path.join(HERE, "w198_leash_quant_harness.c")

results = []
def check(name, ok, detail=""):
    results.append((name, ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}{(' — ' + detail) if detail else ''}")

# ------------------------------------------------------------- the law
# vwRet3DLength (vc_main.c:2944-2954) + Math_MagnitudeShiftGet
# (player_control.c:9390-9411), transcribed independently here.
def engine_ret3d_len(x, y, z):
    mag = max(abs(x), abs(y), abs(z))
    if mag < 16384:          # < Q12(4.0)
        shift = 0
    elif mag > 262143:       # > Q12(64.0) - 1
        shift = 12 if mag > 4194303 else 8   # > Q12(1024.0) - 1
    else:
        shift = 4
    # C arithmetic >> == python >> (floor); SquareRoot0 = floor sqrt
    x >>= shift; y >>= shift; z >>= shift
    return math.isqrt(x * x + y * y + z * z) << shift

# the OLD site's form (pristine main): the exact floor(sqrt)
def poc_exact_mag(dx, dz):
    return math.floor(math.sqrt(dx * dx + dz * dz))

LEASH = 65536  # Q12(16.0f), draw.c:379

# the harness camera is FIXED: origin, identity quat -> yaw 0, pitch 0,
# engine +Z forward. The fog-ON free projection is cam + (0, Q12(6))
# (projDist = Q12(9)*cos(0) = 36864, the Z offset clamped to
# PROJ_DIST_NEAR = 24576, the X offset sin(0) = 0); the leashed
# projection is player + (0, Q12(14)) = (PX, PZ + 57344).
FREE_X, FREE_Z = 0, 24576
FAR = 57344  # Q12(14)

def place_for_delta(dx, dz):
    """the player Q12 pos that makes (projPos - player) == (dx, dz) at the
    harness's fixed camera (projFree = (0, 24576))."""
    return (FREE_X - dx, FREE_Z - dz)

def expected_proj(px, pz, form):
    """the expected (projX, projZ) under the given magnitude form
    ('quant' = the engine's vwRet3DLength, 'exact' = the old site)."""
    dx = FREE_X - px
    dz = FREE_Z - pz
    mag = engine_ret3d_len(dx, 0, dz) if form == "quant" else poc_exact_mag(dx, dz)
    if mag > LEASH:
        return (px + 0, pz + FAR)      # sin_q12(0)=0, cos_q12(0)=4096
    return (FREE_X, FREE_Z)

CR_RE = None  # compiled per-run below

def run_case(binpath, px, pz, fog):
    p = subprocess.run([binpath, str(px), str(pz), str(fog)],
                       capture_output=True, text=True)
    out = p.stdout.strip()
    if p.returncode != 0 or not out.startswith("CR ret=1"):
        return None, out + p.stderr
    f = {}
    for tok in out.split()[2:]:
        k, _, v = tok.partition("=")
        f[k] = int(v)
    return f, out

def build_harness(src_root, tag, tmpdir):
    """compile the harness against src_root's REAL components (REBUILT
    every run — the W187-AUD hazard rule)."""
    binpath = os.path.join(tmpdir, f"w198_leash_harness_{tag}")
    cc = subprocess.run(
        ["cc", "-O2", "-std=c99", "-w", "-I", os.path.join(src_root, "src"),
         "-o", binpath, HARNESS, "-lm"],
        capture_output=True, text=True)
    if cc.returncode != 0:
        print(cc.stderr[:3000])
        return None
    return binpath

def main():
    global CR_RE
    import re
    CR_RE = re.compile(r"")
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="/tmp/w198-fix4/base",
                    help="the pristine-main worktree (origin/main) for the "
                         "discriminator build")
    args = ap.parse_args()

    # ---- 0. the band math, asserted on the python transcription --------
    # the positive-axis disagreement band: exact in (65536, 65551] leashes
    # under 'exact' but holds under 'quant'
    band = [d for d in range(65520, 65561)
            if (poc_exact_mag(d, 0) > LEASH) != (engine_ret3d_len(d, 0, 0) > LEASH)]
    check("BAND MATH: the positive-axis disagreement set is exactly "
          "(Q12(16), Q12(16)+15] = 65537..65551 (the 15-count / 3.66 mm band; "
          "the lattice step is 16 Q12 = 3.90625 mm)",
          band == list(range(65537, 65552)),
          f"got {band[:3]}..{band[-3:] if band else ''} ({len(band)} counts)")
    # the opposite flip exists on the negative side (magnitude-ceil):
    # (-65473, -2881): exact 65536 hold vs quant 65552 LEASH
    neg = ((-65473, -2881), engine_ret3d_len(-65473, 0, -2881),
           poc_exact_mag(-65473, -2881))
    check("BAND MATH: the negative-component flip (dx,dz)=(-65473,-2881): "
          "exact 65536 (hold) vs quant 65552 (LEASH) — the floor-shift's "
          "magnitude-ceil",
          neg[1] == 65552 and neg[2] == 65536
          and not (neg[2] > LEASH) and neg[1] > LEASH,
          f"quant={neg[1]} exact={neg[2]}")
    # the quantized value is a multiple of the lattice step in the band
    check("BAND MATH: shift-4 quantized values are multiples of 16 Q12",
          all(engine_ret3d_len(d, 0, e) % 16 == 0
              for d in range(16384, 262144, 997)
              for e in (0, 1, 65537, -65473, -2881)))

    # ---- 1. build both harnesses (REBUILT, the hazard rule) ------------
    with tempfile.TemporaryDirectory(prefix="w198_leash_") as tmp:
        new_bin = build_harness(REPO, "new", tmp)
        check("BUILD: the harness compiles against THIS tree (the real "
              "unity prefix through src/sh1_water.c)", new_bin is not None)
        base_bin = None
        if os.path.isdir(args.base):
            base_bin = build_harness(args.base, "old", tmp)
            check(f"BUILD: the discriminator harness compiles against the "
                  f"pristine-main base ({args.base})", base_bin is not None)
        else:
            check("BUILD: the pristine-main base worktree is present "
                  "(git worktree add /tmp/w198-fix4/base origin/main)",
                  False, args.base)
        if not new_bin or not base_bin:
            return 1

        # ---- 2. THE LAW + 3. THE DISCRIMINATOR ------------------------
        # (name, dx, dz, disagree?) — every disagreement direction plus
        # both agreement edges and the far/near controls.
        cases = [
            ("POS-BAND-LO",  65537,     0, True),   # exact leash / quant hold
            ("POS-BAND-HI",  65551,     0, True),
            ("POS-DIAG",     46342, 46342, True),   # exact 65537 / quant 65520
            ("NEG-FLIP",   -65473, -2881, True),    # exact hold / quant LEASH
            ("EDGE-AT",      65536,     0, False),  # both hold
            ("EDGE-ABOVE",   65552,     0, False),  # both leash
            ("FAR",          80000,     0, False),  # both leash, deep
            ("NEAR",             0, 16384, False),  # both hold, 4 m
        ]
        for name, dx, dz, disagree in cases:
            px, pz = place_for_delta(dx, dz)
            fn, _ = run_case(new_bin, px, pz, 1)
            fo, _ = run_case(base_bin, px, pz, 1)
            if fn is None or fo is None:
                check(f"{name}: both harness runs produced a CR line", False)
                continue
            eq = expected_proj(px, pz, "quant")
            eo = expected_proj(px, pz, "exact")
            ok_new = (fn["projX"], fn["projZ"]) == eq and \
                     (fn["posX"], fn["posZ"]) == (px, pz)
            ok_old = (fo["projX"], fo["projZ"]) == eo
            check(f"LAW {name} (d=({dx},{dz})): the branch leash verdict is "
                  f"the QUANTIZED form's {eq}", ok_new,
                  f"got ({fn['projX']},{fn['projZ']}) want {eq}")
            check(f"DISC {name}: the pristine-main verdict is the EXACT "
                  f"form's {eo}", ok_old,
                  f"got ({fo['projX']},{fo['projZ']}) want {eo}")
            if disagree:
                check(f"FLIP {name}: the two builds DISAGREE (the fix "
                      f"changes this band — the discriminator)",
                      (fn["projX"], fn["projZ"]) != (fo["projX"], fo["projZ"]),
                      f"new {eq} vs old {eo}")
            else:
                check(f"AGREE {name}: both builds match (outside the band "
                      f"the fix is inert)",
                      (fn["projX"], fn["projZ"]) == (fo["projX"], fo["projZ"]))

        # ---- 4. THE SWEEP: the full positive-axis band ----------------
        mismatches_new, mismatches_old, flips = [], [], []
        for d in range(65520, 65561):
            px, pz = place_for_delta(d, 0)
            fn, _ = run_case(new_bin, px, pz, 1)
            fo, _ = run_case(base_bin, px, pz, 1)
            eq = expected_proj(px, pz, "quant")
            eo = expected_proj(px, pz, "exact")
            if (fn["projX"], fn["projZ"]) != eq: mismatches_new.append(d)
            if (fo["projX"], fo["projZ"]) != eo: mismatches_old.append(d)
            if (fn["projX"], fn["projZ"]) != (fo["projX"], fo["projZ"]):
                flips.append(d)
        expect_flips = list(range(65537, 65552))
        check("SWEEP: dx in [65520, 65560] — the branch matches the "
              "quantized law at every count", not mismatches_new,
              f"mismatches at {mismatches_new[:8]}")
        check("SWEEP: dx in [65520, 65560] — pristine main matches the "
              "exact law at every count", not mismatches_old,
              f"mismatches at {mismatches_old[:8]}")
        check("SWEEP: the builds flip at exactly the 15-count band "
              "65537..65551 and nowhere else", flips == expect_flips,
              f"flipped at {flips}")

        # ---- 5. THE CONTROLS ------------------------------------------
        px, pz = place_for_delta(65537, 0)   # the POS-BAND-LO geometry
        fn, _ = run_case(new_bin, px, pz, 0)
        ok = (fn is not None and (fn["projX"], fn["projZ"]) == (px, pz + 4096)
              and (fn["posX"], fn["posZ"]) == (px, pz))
        check("CONTROL: fog OFF — no leash at any distance (player + 1 m "
              "facing, draw.c:386-391)", ok,
              f"got ({fn['projX']},{fn['projZ']}) want ({px},{pz + 4096})")

    bad = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(bad)}/{len(results)} PASS"
          + (f"; FAIL: {', '.join(bad)}" if bad else ""))
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
