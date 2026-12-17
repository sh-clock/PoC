#!/usr/bin/env python3
# ============================================================================
# ilm_padlock_row_test.py — W115 the TIM-model roster-row regression gate.
#
# The CI run #875 glb-factory crash: on the FULL staged rip the 44th
# roster row (Chara_Padlock — chara_file_infos.c:53) "resolved": its
# animFileIdx AND modelFileIdx AND textureFileIdx are ALL
# FILE_1ST_2ZANKO80_TIM, and the full rip STAGES 1ST/2ZANKO80.TIM, so
# --all-chara opened a TIM as an ILM -> "bad LM magic 0x10 (want '0')"
# after 43 good conversions.  (The W114-R1 mini-rip never staged 1ST/,
# so the trio never resolved and the row was silently skipped — which
# is exactly why the local proof passed and CI died.)
#
# Gates:
#   P1 ROSTER LAW — load_chara_roster on the decomp: 44 rows; 'None'
#      filtered; exactly 43 rows whose modelFile ends .ILM; the
#      non-ILM rows are the None/Padlock placeholder class (modelFile
#      '2ZANKO80.TIM').  W118: those 43 ILM rows collapse onto exactly 38
#      DISTINCT .ILM stems (the 5 shared-modelFileIdx pairs —
#      chara_file_infos.c: DummyNurse+DummyDoctor->DUMMY, Cybil+
#      EndingCybil->SIBYL, Dahlia+EndingDahlia->DARIA, Kaufmann+
#      EndingKaufmann->KAU, MonsterIncubator+Incubator->MAR) — the
#      naming law's own arithmetic.
#   P2 THE CRASH REPRO — a synthetic rip carrying ONLY 1ST/2ZANKO80.TIM:
#      --all-chara exits 0, prints the loud Padlock SKIP (the TIM wording),
#      emits NO "bad LM magic"/Traceback, and produces 0 GLBs.  Pre-W115
#      this run crashed with the exact CI traceback.
#   P3 FULL-RIP LAW (optional, only when SH1_FULL_RIP points at a real
#      staged rip): --all-chara emits exactly 38 GLBs (the W118 ILM-
#      basename naming law: one <ILM-stem>.glb per ILM; no alias
#      <CharaName>.glb) + the Padlock skip.
#
# Usage: ilm_padlock_row_test.py [--decomp DIR] [--full-rip DIR]
# Exit 0 = all gates pass; 1 = any failure (the failing gate is named).
# ============================================================================
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)


def _decomp_default():
    for c in (os.environ.get("SH1_DECOMP"),
              os.path.join(os.path.dirname(TOOLS), "silent-hill-decomp"),
              "/home/z/my-project/repos/silent-hill-decomp"):
        if c and os.path.isfile(os.path.join(c, "src/bodyprog/sys/chara_file_infos.c")):
            return c
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp", default=_decomp_default())
    ap.add_argument("--full-rip", default=os.environ.get("SH1_FULL_RIP"))
    args = ap.parse_args()
    fails = []

    if not args.decomp:
        print("FATAL: P0 no decomp root (SH1_DECOMP or --decomp)")
        return 1

    # ---- P1: the roster law -------------------------------------------------
    sys.path.insert(0, TOOLS)
    os.environ.setdefault("SH1_DECOMP", args.decomp)
    from ilm2gltf import load_chara_roster  # noqa: E402
    roster = load_chara_roster(args.decomp)
    ilm_rows = {n: i for n, i in roster.items()
                if (i["modelFile"] or "").upper().endswith(".ILM")}
    tim_rows = {n: i for n, i in roster.items()
                if (i["modelFile"] or "").upper().endswith(".TIM")}
    if len(roster) != 44:
        fails.append(f"P1 roster size {len(roster)} != 44")
    if "None" in roster:
        fails.append("P1 'None' row not filtered")
    if len(ilm_rows) != 43:
        fails.append(f"P1 ILM-model rows {len(ilm_rows)} != 43")
    stems = {i["modelFile"][:-4].upper() for i in ilm_rows.values()}
    if len(stems) != 38:
        fails.append(f"P1 ILM-model rows collapse onto {len(stems)} distinct "
                     f"stems != 38 (the W118 naming law's own arithmetic: "
                     "43 rows - 5 shared-modelFileIdx pairs)")
    else:
        print(f"P1 PASS extra: the 43 ILM rows collapse onto 38 distinct "
              f"stems (the W118 naming law) — "
              f"{sorted(n for n, i in roster.items() if (i['modelFile'] or '').upper().endswith('.ILM') and sum(1 for j in roster.values() if (j['modelFile'] or '').upper() == (i['modelFile'] or '').upper()) > 1)}")
    if set(tim_rows) != {"Padlock"}:
        fails.append(f"P1 TIM-model rows {sorted(tim_rows)} != ['Padlock']")
    for n, i in roster.items():
        mf = (i["modelFile"] or "").upper()
        if not (mf.endswith(".ILM") or mf.endswith(".TIM")):
            fails.append(f"P1 row {n} modelFile {i['modelFile']} neither ILM nor TIM")
    print(f"P1 PASS: roster {len(roster)} rows, 43 ILM-model, "
          f"TIM-model placeholder rows {sorted(tim_rows)}")

    # ---- P2: the crash repro (synthetic rip carrying ONLY the 1ST TIM) -------
    rip = tempfile.mkdtemp(prefix="sh1_padlock_rip_")
    try:
        os.makedirs(os.path.join(rip, "1ST"))
        # a minimal plausible TIM: magic 0x10 + sector pad — content does not
        # matter, only that the Padlock trio RESOLVES under the rip (the
        # full-CI-rip condition the mini-rip never met)
        with open(os.path.join(rip, "1ST", "2ZANKO80.TIM"), "wb") as f:
            f.write(bytes([0x10, 0, 0, 0, 0x08, 0, 0, 0]) + b"\x00" * 2040)
        out = os.path.join(rip, "out")
        r = subprocess.run(
            [sys.executable, os.path.join(TOOLS, "ilm2gltf.py"),
             "--all-chara", rip, "--outdir", out, "--decomp", args.decomp],
            capture_output=True, text=True)
        so = r.stdout + r.stderr
        if r.returncode != 0:
            fails.append(f"P2 --all-chara exit {r.returncode} (pre-W115 crash class)")
        if "bad LM magic" in so or "Traceback" in so:
            fails.append("P2 the Padlock TIM was opened as an ILM (the CI #875 crash)")
        if "SKIP Padlock" not in so or "not an ILM" not in so:
            fails.append("P2 the loud Padlock SKIP wording missing")
        glbs = [f for f in (os.listdir(out) if os.path.isdir(out) else [])
                if f.endswith(".glb")]
        if glbs:
            fails.append(f"P2 synthetic rip emitted {len(glbs)} GLB(s) (want 0)")
        if "SKIP Padlock" in so:
            print("P2 PASS: 1ST/2ZANKO80.TIM staged -> loud SKIP, exit 0, 0 GLBs")
    finally:
        shutil.rmtree(rip, ignore_errors=True)

    # ---- P3 (optional): the full-rip 38-GLB naming law -----------------------
    if args.full_rip and os.path.isdir(args.full_rip):
        out = tempfile.mkdtemp(prefix="sh1_full_rip_out_")
        try:
            r = subprocess.run(
                [sys.executable, os.path.join(TOOLS, "ilm2gltf.py"),
                 "--all-chara", args.full_rip, "--outdir", out,
                 "--decomp", args.decomp],
                capture_output=True, text=True)
            glbs = sorted(f for f in os.listdir(out) if f.endswith(".glb"))
            n = len(glbs)
            retired = {"DummyDoctor.glb", "EndingCybil.glb", "EndingDahlia.glb",
                       "EndingKaufmann.glb", "Incubator.glb"}
            if (r.returncode != 0 or n != 38 or "SKIP Padlock" not in r.stdout
                    or retired & set(glbs)):
                fails.append(f"P3 full rip: exit {r.returncode}, {n} GLBs "
                             f"(want 38 — the W118 ILM-basename naming law; "
                             f"retired aliases present: {sorted(retired & set(glbs))})")
            else:
                print("P3 PASS: full rip -> 38 ILM-stem chara GLBs (no alias "
                      "<CharaName>.glb) + the Padlock skip")
        finally:
            shutil.rmtree(out, ignore_errors=True)

    if fails:
        for m in fails:
            print("FATAL: " + m)
        return 1
    print("ILM PADLOCK ROW TEST: ALL GATES PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
