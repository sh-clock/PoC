#!/usr/bin/env python3
"""w198_anm_shiftmask_gate.py — W198-F1: the bone-active mask's 5-bit
SLLV wrap gate.

THE LAW (independently re-verified before the fix; anim.c:119):
    if (activeBoneFlags & (1 << boneIdx))     -- decomp, u32 flags
On the MIPS target the shift is SLLV, which masks the variable shift
amount to the low 5 bits — the ENGINE tests bit (boneIdx & 31), so bones
32..63 re-test bits 0..31 of the mask. The PoC's old bare `1u <<
boneIdx` was UNDEFINED BEHAVIOR in ISO C for boneIdx >= 32:

  - x86-64: SHL r/m32, CL applies the same 5-bit count mask — the
    accidental architectural match (PROVEN by the plain-leg value
    assertions passing bit-identically before and after the fix);
  - AArch64: LSL Wd,Wn,Wm does NOT mask — a shift >= 32 yields 0, so
    every bone >= 32 fails the gate and keeps its zero-init matrix (the
    collapse: anm_bones_init only writes m for rotIdx < 0 bones).

REACHABILITY (the real corpus, repo-tracked input/anim/): MTH.ANM
(Floatstinger) 44 bones / activeBoneFlags 0xFFFFFFFF / bones 32..43 all
carrying rot channels; WRM.ANM (Twinfeeler) 53 bones / 0xFFFFFFFF /
bones 32..52 all carrying rot channels. Every other corpus ANM has
boneCount <= 26; the player path (Harry) is 18 bones.

THE FIX: `1u << (boneIdx & 31)` — the engine's own wrap spelled as
defined C (the W194 #993 hardware-wrap-replication class).

THE GATE (the w189_cast_gates_test.py law — the harness source is
compiled TWICE, fresh into a tempdir every run, never a reused binary):
  1. the VALUE half — plain -O2 build: the real-corpus legs must pass
     (the channel law on MTH/WRM: every bone past 31 gates in under the
     file's own 0xFFFFFFFF and lands its rotation data; the wrapped-bit
     law: bone 33 out under 0xFFFFFFFD while its low twin bone 1 is out
     too and 32/34/31 stay in; the full wrap sweep; the WRM twins).
  2. the UBSAN half — the SAME harness under
     -fsanitize=shift-exponent must run with ZERO "runtime error:"
     lines (the new form is defined C). The scope is surgical on
     purpose: the shift-EXPONENT class is the architectural-divergence
     class this fix owns (x86 SHL masks the count to 5 bits, AArch64
     LSL does NOT — the exponent >= width case differs BY HARDWARE),
     while the TU's two interp sites (`*f0 << 5` / `*f0 << scaleLog2` on
     negative s8 channel bytes, sh1_anm.c's anim.c:135-136/:160-161
     verbatim forms) are the separate shift-BASE class (left shift of a
     negative value — C99 6.5.7p4 UB but hardware-UNIFORM: x86 SHL and
     AArch64 LSL produce the identical two's-complement bit pattern, so
     it can never diverge by platform; disclosed in the PR body as the
     follow-up it is, out of this minimal fix's scope).
     This is the discriminator: on the OLD bare `1u << boneIdx` form the
     leg-A/D updates fire
       shift exponent NN is too large for 32-bit type 'unsigned int'
     at the gate line (bones 32..43 / 32..52), so pristine main FAILS
     this gate through this leg while the value half still passes
     (x86-64's accidental 5-bit mask) — the sanitizer stderr is the
     differential, exactly the W189 cast-sweep contract.

Usage: python3 -I tools/tests/w198_anm_shiftmask_gate.py   (needs cc)
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
HARNESS = os.path.join(HERE, "w198_anm_shiftmask_harness.c")


def build(tmp, name, *extra):
    bin_ = os.path.join(tmp, name)
    cc = subprocess.run(
        ["cc", "-O2", "-std=c99", "-w", "-I", "src", "-o", bin_, *extra,
         os.path.relpath(HARNESS, REPO), "-lm"],
        cwd=REPO, capture_output=True, text=True)
    if cc.returncode != 0:
        print("w198_anm_shiftmask_gate: FAIL (%s build)" % name)
        print(cc.stderr[:2000])
        return None
    return bin_


def main():
    if not os.path.isfile(HARNESS):
        print("w198_anm_shiftmask_gate: FAIL (harness missing)")
        return 1
    for p in ("input/anim/MTH.ANM", "input/anim/WRM.ANM"):
        if not os.path.isfile(os.path.join(REPO, p)):
            print("w198_anm_shiftmask_gate: SKIP (the repo-tracked "
                  "corpus file %s is absent — a broken/sparse checkout)"
                  % p)
            return 0
    with tempfile.TemporaryDirectory(prefix="w198sm_") as tmp:
        # 1) the VALUE half
        plain = build(tmp, "w198sm_plain")
        if plain is None:
            return 1
        r = subprocess.run([plain], cwd=REPO, capture_output=True, text=True,
                           timeout=300)
        sys.stdout.write(r.stdout)
        if r.returncode != 0:
            print("w198_anm_shiftmask_gate: FAIL (value assertions)")
            return 1

        # 2) the UBSAN half: zero shift-exponent reports on the same run
        # (-fsanitize=shift-exponent — the surgical scope this fix owns;
        # the interp sites' separate shift-BASE class is disclosed in the
        # gate docstring and the PR body, out of this minimal fix's scope)
        san = build(tmp, "w198sm_san", "-fsanitize=shift-exponent")
        if san is None:
            return 1
        r2 = subprocess.run([san], cwd=REPO, capture_output=True, text=True,
                            timeout=300)
        sys.stdout.write(r2.stdout)
        reports = [l for l in r2.stderr.splitlines()
                   if "runtime error:" in l]
        if reports:
            print("w198_anm_shiftmask_gate: FAIL (%d sanitizer report(s)):"
                  % len(reports))
            for l in reports[:10]:
                print("  " + l)
            return 1
        print("w198_anm_shiftmask_gate: ALL PASS (values + shift-exponent "
              "UBSAN clean)")
        return 0


if __name__ == "__main__":
    sys.exit(main())
