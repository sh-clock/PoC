#!/usr/bin/env python3
"""ripper_dir_contract_test.py — W104-f the ripper directory contract gate.

The user demand: "The ripper should be optimized to run in the default game
rip directory."  The W104-F audio-stack audit verified the canonical
`--input <rip>/BG` invocation worked (W95: <rip>/SND + <rip>/TIM
auto-discovered) but `--input <rip>` (the rip ROOT itself — the other
natural "cd into the rip and run it" invocation) was a SILENT NO-OP:
os.listdir(<rip>) finds no .IPD (they live in BG/), "processing 0 IPD
files", exit 0, no GLB, no error.

This test gates the W104-f fix (both laws, as shipped on w104/batch3-corpus):

  T1  RIP-ROOT DESCENT — `--input <rip>` (a dir with BG/ carrying the
      IPDs, plus sibling SND/ + TIM/) descends into <rip>/BG, the W95
      sibling auto-detect still fires (3 roots: BG + TIM + SND), and the
      room actually converts (exit 0, "processing 1 IPD files from
      <rip>/BG").
  T2  ZERO-IPD LOUD EXIT — `--input <empty dir>` exits NON-ZERO with the
      "no .IPD room files under ..." message (never a silent 0-room
      success).
  T3  --ROOMS LOUD EXIT — a dir WITH IPDs but --rooms names none of them
      exits NON-ZERO ("--rooms filtered out every .IPD") and first
      WARNS with the unmatched name(s).
  T4  NON-BG DIRECT INPUT — a dir whose IPDs sit DIRECTLY inside (the
      per-room input/ case, name != "BG") is used verbatim — NO descent
      (the regression guard: descent must never hijack a normal input).
  T5  BG SUBDIR CANONICAL (W95 regression) — `--input <rip>/BG` still
      works unchanged: no descent message, 3 roots, exit 0.
  T6  NONEXISTENT INPUT — `--input <nowhere>` exits non-zero (ap.error,
      "is not a directory").
  T7  (W127) ZERO-FLAG DEFAULT — run with NO --input in a CWD carrying
      ./game-rip (the stage_game_rip.sh destination law, the CI
      glb-factory's staged layout): the standard rip dir auto-detects,
      --output defaults to out/glbs_all (both loudly logged), the rip
      root descends into BG/ and the room converts.  The W16X-B
      sh1_assets candidates ride AFTER ./game-rip (the precedence law:
      the CWD's staged destination wins over the box default).
  T8  (W127) ZERO-FLAG NO CANDIDATE — no ./game-rip, no $SH1_RIP_ROOT,
      no sh1_assets pair (a CI-like box): the loud argparse error names
      every standard candidate (never a silent run on an unintended
      directory).  On the AUTHORING box (the sh1_assets pair exists)
      the error branch is unreachable by construction — the gate then
      proves the OWNER'S LAW instead (the W16X-B pick, see T9) and the
      error-message check is documented as the CI-side leg.
  T9  (W16X-B) THE OWNER'S DEFAULT GAME RIP DIRECTORY — the zero-flag
      run with NO env/CWD/repo candidate picks the sh1_assets pair
      (<repo>/../../sh1_assets first, the absolute path last — the
      owner's stated default), the rip root descends into BG/ and the
      room converts: "The ripper should be optimized to run in the
      default game rip directory. ... so it runs without explicit
      paths" — THE LAW, LIVE.  SKIPs (loudly, rc 0) on a box with no
      staged rip.

Usage: ripper_dir_contract_test.py [sh1_assets_dir]
       (default: ../../sh1_assets relative to this file, else
        /home/z/my-project/sh1_assets — needs BG/THR0001.IPD, a real
        room IPD, as the probe)
Exit 0 = all gates pass; 1 = any failure (a message names the gate).
"""
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RIPPER = os.path.join(REPO, "tools", "ipd2gltf.py")

GATES = []


def gate(name, ok, detail=""):
    GATES.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" — {detail}" if detail else ""))
    return ok


def run(args, cwd=None, env=None):
    """Run the ripper CLI (W155 log law: -v — the gates below assert on
    the INFO milestones), returning (exit_code, combined output)."""
    p = subprocess.run([sys.executable, RIPPER, "-v"] + args,
                       capture_output=True, text=True, cwd=cwd, env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    assets = sys.argv[1] if len(sys.argv) > 1 else ""
    if not assets:
        here = os.path.join(REPO, "..", "sh1_assets")
        assets = here if os.path.isdir(here) else "/home/z/my-project/sh1_assets"
    probe_ipd = os.path.join(assets, "BG", "THR0001.IPD")
    if not os.path.isfile(probe_ipd):
        print(f"SKIP: probe IPD {probe_ipd} not found (assets dir {assets})")
        return 0                      # the environment lacks the assets
    print("=" * 72)
    print("W104-f RIPPER DIRECTORY CONTRACT TEST")
    print("=" * 72)

    tmp = tempfile.mkdtemp(prefix="w104f_rip_contract_")
    try:
        # ---- the fake rip: <rip>/{BG,SND,TIM}, one real room IPD ----
        rip = os.path.join(tmp, "myrip")
        for sub in ("BG", "SND", "TIM"):
            os.makedirs(os.path.join(rip, sub))
        shutil.copy(probe_ipd, os.path.join(rip, "BG", "THR0001.IPD"))

        # T1 — the rip root itself descends into BG/
        out1 = os.path.join(tmp, "out_root")
        rc, out = run(["--input", rip, "--output", out1, "--rooms", "THR0001",
                       "--dry-run"])
        gate("T1 rip-root descent: exit 0", rc == 0, f"rc={rc}")
        gate("T1 descent logged",
             "rip root detected: the IPD input is" in out and
             os.path.join(rip, "BG") in out)
        gate("T1 processing from the descended BG dir",
             "processing 1 IPD files from" in out and
             f"processing 1 IPD files from {os.path.join(rip, 'BG')}" in out)
        gate("T1 W95 sibling roots still auto-discovered (BG+TIM+SND)",
             "discovery: 3 roots" in out)
        gate("T1 the room parsed", "THR0001: grid=(" in out)

        # T2 — a dir with NO .IPD at all: loud non-zero exit
        empty = os.path.join(tmp, "not_a_rip")
        os.makedirs(empty)
        rc, out = run(["--input", empty, "--output", os.path.join(tmp, "o2")])
        gate("T2 zero-IPD exit non-zero", rc != 0, f"rc={rc}")
        gate("T2 zero-IPD loud message",
             "no .IPD room files under" in out and empty in out)

        # T3 — IPDs present but --rooms matches none: loud non-zero exit
        rc, out = run(["--input", os.path.join(rip, "BG"),
                       "--output", os.path.join(tmp, "o3"),
                       "--rooms", "NOSUCHROOM"])
        gate("T3 rooms-filter-empty exit non-zero", rc != 0, f"rc={rc}")
        gate("T3 rooms-filter loud message",
              "--rooms filtered out every .IPD" in out)
        gate("T3 unmatched names warned",
             "match no .IPD" in out and "NOSUCHROOM" in out)

        # T4 — IPDs directly in a NON-BG dir: NO descent (verbatim input)
        direct = os.path.join(tmp, "direct_rooms")
        os.makedirs(direct)
        shutil.copy(probe_ipd, os.path.join(direct, "THR0001.IPD"))
        rc, out = run(["--input", direct, "--output", os.path.join(tmp, "o4"),
                       "--rooms", "THR0001", "--dry-run"])
        gate("T4 direct-IPD dir: exit 0, no descent",
             rc == 0 and "rip root detected" not in out and
             f"processing 1 IPD files from {direct}" in out)

        # T5 — the canonical <rip>/BG invocation unchanged (W95 regression)
        rc, out = run(["--input", os.path.join(rip, "BG"),
                       "--output", os.path.join(tmp, "o5"),
                       "--rooms", "THR0001", "--dry-run"])
        gate("T5 <rip>/BG canonical: exit 0, no descent message",
             rc == 0 and "rip root detected" not in out)
        gate("T5 W95 sibling roots (3) still discovered",
             "discovery: 3 roots" in out)

        # T6 — nonexistent --input: loud non-zero (argparse error exit 2)
        rc, out = run(["--input", os.path.join(tmp, "nowhere"),
                       "--output", os.path.join(tmp, "o6")])
        gate("T6 nonexistent input exit non-zero", rc != 0, f"rc={rc}")
        gate("T6 nonexistent input message",
             "is not a directory" in out)

        # T7 (W127) — ZERO-FLAG run in the default game rip directory: a
        # CWD carrying ./game-rip (the stage_game_rip.sh destination law —
        # the CI glb-factory stages game-rip/) auto-detects --input, the
        # --output defaults to out/glbs_all, the rip root descends into
        # BG/ and the room converts.  $SH1_RIP_ROOT is scrubbed for the
        # run (the candidate ORDER test: ./game-rip must win on its own —
        # an authoring box exporting SH1_RIP_ROOT must not satisfy the
        # walk before the CWD candidate; the ambient_roombed_test covers
        # the $SH1_RIP_ROOT-first leg).
        zcwd = os.path.join(tmp, "zeroflag")
        os.makedirs(os.path.join(zcwd, "game-rip"))
        for sub in ("BG", "SND", "TIM"):
            os.makedirs(os.path.join(zcwd, "game-rip", sub))
        shutil.copy(probe_ipd,
                    os.path.join(zcwd, "game-rip", "BG", "THR0001.IPD"))
        env7 = dict(os.environ)
        env7.pop("SH1_RIP_ROOT", None)
        rc, out = run(["--rooms", "THR0001", "--dry-run"], cwd=zcwd, env=env7)
        gate("T7 zero-flag --input auto-detect: exit 0", rc == 0, f"rc={rc}")
        gate("T7 the auto-detect logged the standard rip dir",
             "W127 default --input:" in out and
             os.path.join(zcwd, "game-rip") in out)
        gate("T7 the default --output logged (out/glbs_all)",
             "W127 default --output:" in out and "glbs_all" in out)
        gate("T7 rip root descended + room parsed",
             "rip root detected: the IPD input is" in out and
             "processing 1 IPD files from" in out and
             "THR0001: grid=(" in out)

        # T8 (W127) — zero-flag run with NO standard rip dir anywhere: the
        # loud argparse error naming the candidates (never a silent run
        # on an unintended directory).  $SH1_RIP_ROOT must be scrubbed so
        # the authoring machine's env cannot satisfy the candidate walk.
        # W16X-B: the NEW sh1_assets candidates are MACHINE defaults that
        # cannot be scrubbed from a temp CWD — on the authoring box (the
        # rip staged at <repo>/../../sh1_assets or the absolute default)
        # the error branch is UNREACHABLE by construction: the zero-flag
        # run must pick the owner's default instead (T9's law).  The
        # gate handles BOTH box classes deterministically: a CI-like box
        # (no sh1_assets pair) keeps the loud-error assertions; the
        # authoring box asserts the OWNER'S LAW LIVE (the pick + the
        # conversion — the same leg as T9, so the error-path coverage is
        # documented as the CI-side leg).
        zempty = os.path.join(tmp, "nozero")
        os.makedirs(zempty)
        repo = REPO
        box_default = next((c for c in (
            os.path.join(repo, "..", "..", "sh1_assets"),
            "/home/z/my-project/sh1_assets") if os.path.isdir(c)), None)
        env_save = os.environ.pop("SH1_RIP_ROOT", None)
        try:
            rc, out = run(["--rooms", "THR0001", "--dry-run",
                           "--output", os.path.join(tmp, "o8")], cwd=zempty)
        finally:
            if env_save is not None:
                os.environ["SH1_RIP_ROOT"] = env_save
        if box_default is None:
            gate("T8 no candidate: exit non-zero (argparse error 2)", rc == 2,
                 f"rc={rc}")
            gate("T8 the loud error names the standard candidates (incl. "
                 "the W16X-B sh1_assets pair)",
                 "no --input and no standard game rip directory found" in out and
                 "$SH1_RIP_ROOT" in out and "game-rip" in out and
                 "sh1_assets" in out and
                 "stage_game_rip.sh" in out)
        else:
            print(f"  [W16X-B] the box carries the owner's default game rip "
                  f"directory ({box_default}) — the loud-error branch is "
                  f"unreachable here (the CI-side leg); the zero-flag run "
                  f"picks it instead (the owner's law, asserted as T9)")
            gate("T8 (authoring box) the zero-flag run resolves a rip (the "
                 "sh1_assets machine default), never a silent error",
                 rc == 0 and "W127 default --input:" in out, f"rc={rc}")

        # T9 (W16X-B) — THE OWNER'S DEFAULT GAME RIP DIRECTORY, LIVE: the
        # zero-flag run with a scrubbed env + a candidate-free CWD picks
        # the sh1_assets pair and converts the probe room.  The owner's
        # law (verbatim): "The ripper should be optimized to run in the
        # default game rip directory." + the task's reading (the rip =
        # /home/z/my-project/sh1_assets) — so it runs WITHOUT explicit
        # paths.  SKIP (rc 0, loud) when the box stages no rip.
        env9 = dict(os.environ)
        env9.pop("SH1_RIP_ROOT", None)
        if box_default is not None:
            rc9, out9 = run(["--rooms", "THR0001", "--dry-run",
                             "--output", os.path.join(tmp, "o9")],
                            cwd=zempty, env=env9)
            gate("T9 the zero-flag run picks the owner's default game rip "
                 "directory (runs without explicit paths)",
                 rc9 == 0 and "W127 default --input:" in out9 and
                 box_default in out9, f"rc={rc9}")
            gate("T9 the pick logged the sh1_assets candidate (the "
                 "W16X-B pair: <repo>/../../sh1_assets, then the "
                 "absolute)",
                 "sh1_assets" in out9)
            gate("T9 the owner-default rip root descends into BG/ + the "
                 "room parses (the zero-flag conversion)",
                 "rip root detected: the IPD input is" in out9 and
                 "processing 1 IPD files from" in out9 and
                 "THR0001: grid=(" in out9)
        else:
            print("  [SKIP T9] the box stages no sh1_assets rip — the "
                  "owner-default leg needs the default game rip "
                  "directory (CI boxes: the loud-error branch, T8)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("=" * 72)
    bad = [g for g in GATES if not g[1]]
    if bad:
        print(f"FAIL ({len(bad)}/{len(GATES)} gates):")
        for name, _, detail in bad:
            print(f"  FAIL {name}" + (f" — {detail}" if detail else ""))
        return 1
    print(f"RIPPER DIRECTORY CONTRACT: PASS ({len(GATES)}/{len(GATES)} gates)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
