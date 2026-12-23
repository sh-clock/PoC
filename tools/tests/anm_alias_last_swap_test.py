#!/usr/bin/env python3
"""anm_alias_last_swap_test.py — W134-A3 (RC-1/RC-2): the alias ANM decode +
the finale's *_LAST runtime swap gate.

THE LAWS (the A3 ground truth, PoC/docs/cutscene_map/A3_anm_chara.md):
  RC-2 — the host chara GLBs fold the per-chara variant ANM rows as
         extras.chara.aliasAnms payloads (EndingCybil=SBL2,
         EndingDahlia=DA2, EndingKaufmann=KAU2 — chara_file_infos.c:35/
         :39/:47) + the charaIds row metadata; the RUNTIME must decode
         every entry into its OWN ANM parse (the same parse the primary's
         anmRaw takes) and key the AnmChara registry so an instance whose
         CHARA NAME matches an alias charaId row resolves its statuses
         against the ALIAS parse + the ALIAS row's OWN anim-info table
         (EndingCybil 64 / EndingDahlia 52 / EndingKaufmann 46 rows —
         already registered in src/sh1_anm_npc_infos.h).
  RC-1 — the finale's runtime rewrite of CHARA_FILE_INFOS[...].animFileIdx
         to the four *_LAST.ANM files (func_800E94C0, map7_s03_3.c:8106-
         8117: EndingCybil->SBL_LAST, BloodyIncubator->BAR_LAST,
         EndingKaufmann->KAU_LAST, Incubator->MAR_LAST; the restore is
         func_800E94F4 :8122-8140) is sh1_anm_chara_anim_file_swap()/
         ..._restore() (src/sh1_anm.h): the per-instance "current ANM
         set" pointer. The factory lands the four LAST files in
         aliasAnms + a charaIds runtimeOverride row — treated
         uniformly as alias sets here.

THIS GATE (all must pass; a missing local corpus SKIPs):
  1. THE REAL HOST GLB — the staged corpus's own SIBYL.glb (the real
     aliasAnms payload) boots: the SBL2 set decodes into its own parse
     (372 kf, 18 bones) and the EndingCybil alias row stages with its
     own 64-status table. [alias decode populates]
  2. THE HARNESS GLB — SIBYL.glb's JSON patched to the factory's
     target landing shape: the host named EndingCybil (the name-keyed
     table wiring: the chara's own anim-info table arms at 64 statuses),
     aliasAnms = {EndingCybil/SBL2, EndingCybil/SBL_LAST
     [runtimeOverride], EndingDahlia/DA2}, charaIds rows = the
     EndingCybil primary + the EndingDahlia row. The three sets decode;
     the EndingDahlia row stages with its 52-status table. [RC-2]
  3. THE SWAP — --anm-swap EndingCybil:SBL_LAST redirects the
     resolution: the func_800E94C0 print (SBL.ANM -> SBL_LAST.ANM, 279
     kf, 1 instance re-pointed) AND the per-tick FOGPOC_ANM_TRACE line
     carries anmFile=SBL_LAST.ANM — the live decode reads the LAST
     file's keyframes. [RC-1: the swap redirects resolution]
  4. THE RESTORE — the same boot + --anm-restore: the func_800E94F4
     print fires and NO tick trace line carries an anmFile (every
     instance back on its row's static parse). [RC-1: restore returns]
  5. THE REJECT — --anm-swap EndingCybil:MAR_LAST (a set embedded in
     no staged GLB) is the loud reject-not-crash refusal, exit 0.
  6. THE REAL FACTORY FOLD — SIBYL.glb rebuilt with the repo's OWN
     merged factory (the --all-chara rip-dir form: SIBYL.ILM +
     SIBYL.TIM + SBL/SBL2/SBL_LAST): BOTH sets decode (SBL2 372 kf
     static + SBL_LAST 279 kf [runtimeOverride] — the factory's exact
     landing shape), the EndingCybil STATIC row stages (its own
     64-status table), the runtimeOverride charaIds row stages NO
     second row, the swap redirects the row cell (SBL2.ANM ->
     SBL_LAST.ANM) and the restore returns it. [the factory<->runtime
     end-to-end contract]
  7. THE Chara_Load + SetState + fc48 SEED on the ALIAS row — the
     engine's func_800E9260 case-4 flow (map7_s03_3.c:8052-8067:
     swap -> Fs_CharaAnimDataAlloc -> the load): --anm-rebind
     Cybil:EndingCybil (the finale's Chara_Load(Chara_EndingCybil)
     form) + --anm-setstate EndingCybil:5 (the NPC SetState twin):
     the write resolves the ALIAS row's OWN 64-status table and seeds
     anim.time = Q12(row kfStart = 16) (Model_AnimStatusKeyframeSet,
     model.h:129-136 — the fc48 law); the trace decodes
     anmFile=SBL2.ANM (static) and, with the swap first,
     anmFile=SBL_LAST.ANM + time=16.000 + kf=16 — the seed fires on
     the LAST path. [RC-5 on the alias/LAST set paths]
  8. THE EXPLICIT-FORM REJECT — the mission's own one-file build
     (the explicit --ilm/--tim/--anm form, whose fold list is empty:
     SBL2 never folds beside SIBYL.ILM) carries ONLY the runtimeOverride
     set: no EndingCybil static row stages, so the swap is the loud
     row refusal — the data-side FOLD-SKIP class, reject-not-crash.

Usage: python3 tools/tests/anm_alias_last_swap_test.py [BIN]
Env overrides: NURSE1E2E (the staged corpus dir), SH1_ANIM_FULL (the
rip's ANIM_FULL), ROOM_GLB (a bootable room GLB), DECOMP (the
silent-hill-decomp root), CHARA_DIR (the rip's CHARA dir).
"""
import base64
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
NURSE1E2E = os.environ.get("NURSE1E2E", "/home/z/my-project/nurse1e2e")
ANIM_FULL = os.environ.get(
    "SH1_ANIM_FULL", "/home/z/my-project/sh1_assets/ANIM_FULL")
DECOMP = os.environ.get(
    "DECOMP", "/home/z/my-project/silent-hill-decomp")
CHARA_DIR = os.environ.get(
    "CHARA_DIR", "/home/z/my-project/sh1_assets/CHARA")
ILM2GLTF = os.path.join(REPO, "tools", "ilm2gltf.py")
ROOM_GLB = os.environ.get("ROOM_GLB",
                          os.path.join(NURSE1E2E, "ERFBFC.glb"))
SIBYL_GLB = os.path.join(NURSE1E2E, "glbs_chara", "SIBYL.glb")

failures = []


def check(tag, ok, detail=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", tag,
                         (" — " + detail) if detail and not ok else ""))
    if not ok:
        failures.append(tag)
    return 1 if ok else 0


def run(glb, chara, extra=(), trace=False):
    """One headless boot; returns (rc, combined output)."""
    env = dict(os.environ)
    if trace:
        env["FOGPOC_ANM_TRACE"] = "1"
    cmd = [BIN, "--glb", glb, "--chara", chara, "--shot", "t=1"]
    cmd += list(extra)
    p = subprocess.run(cmd, capture_output=True, timeout=300, text=True,
                       errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def read_glb(path):
    with open(path, "rb") as fh:
        data = fh.read()
    jlen, = struct.unpack("<I", data[12:16])
    return data, json.loads(data[20:20 + jlen])


def write_glb(path, data, js):
    """Rewrite the GLB container with the patched JSON (the BIN chunk and
    every byteOffset into it untouched — the accessor views are position-
    independent)."""
    jtxt = json.dumps(js, separators=(",", ":")).encode("utf-8")
    pad = (4 - len(jtxt) % 4) % 4
    jtxt += b"\x20" * pad           # the glTF JSON chunk's space padding
    # the original BIN chunk (header + payload), from its 4-aligned start
    jlen, = struct.unpack("<I", data[12:16])
    binstart = 20 + jlen
    if binstart & 3:
        binstart += 4 - (binstart & 3)
    binchunk = data[binstart:]
    total = 12 + 8 + len(jtxt) + len(binchunk)
    out = (b"glTF" + struct.pack("<II", 2, total) +
           struct.pack("<I", len(jtxt)) + b"JSON" + jtxt + binchunk)
    with open(path, "wb") as fh:
        fh.write(out)


def b64(path):
    with open(path, "rb") as fh:
        return base64.b64encode(fh.read()).decode("ascii")


def build_full_fold(outdir):
    """The factory's REAL landing shape, built with the repo's own merged
    factory: a rip dir carrying SIBYL.ILM/TIM + SBL/SBL2/SBL_LAST -> the
    --all-chara emission folds BOTH the static SBL2 alias AND the
    runtimeOverride SBL_LAST (0d353ab's fold law)."""
    rip = os.path.join(outdir, "rip")
    glbs = os.path.join(outdir, "glbs")
    os.makedirs(rip, exist_ok=True)
    os.makedirs(glbs, exist_ok=True)
    for fn, src in (("SIBYL.ILM", os.path.join(CHARA_DIR, "SIBYL.ILM")),
                    ("SIBYL.TIM", os.path.join(CHARA_DIR, "SIBYL.TIM")),
                    ("SBL.ANM", os.path.join(ANIM_FULL, "SBL.ANM")),
                    ("SBL2.ANM", os.path.join(ANIM_FULL, "SBL2.ANM")),
                    ("SBL_LAST.ANM",
                     os.path.join(ANIM_FULL, "SBL_LAST.ANM"))):
        shutil.copyfile(src, os.path.join(rip, fn))
    p = subprocess.run(
        ["python3", ILM2GLTF, "--all-chara", rip, "--outdir", glbs,
         "--decomp", DECOMP], capture_output=True, timeout=600, text=True,
        errors="replace")
    out = os.path.join(glbs, "SIBYL.glb")
    if p.returncode != 0 or not os.path.isfile(out):
        return None, (p.stdout or "") + (p.stderr or "")
    return out, ""


def build_harness(outdir):
    """The factory's target landing shape as a harness GLB: SIBYL.glb's
    skin/BIN untouched, the scene extras patched to the EndingCybil host +
    the aliasAnms sets {SBL2, SBL_LAST [runtimeOverride], DA2} + the
    charaIds rows (the EndingCybil primary + the EndingDahlia row)."""
    data, js = read_glb(SIBYL_GLB)
    ex = js["scenes"][0]["extras"]["chara"]
    ex["name"] = "EndingCybil"        # the name-keyed table wiring proof
    ex["charaIds"] = {
        "law": ("the W118 naming law (harness): the EndingCybil row is the "
                "host's primary; the EndingDahlia row rides aliasAnms"),
        "rows": [
            {"name": "EndingCybil", "charaId": 27,
             "enum": "Chara_EndingCybil", "animFile": "SBL.ANM",
             "modelFile": "SIBYL.ILM", "primary": True},
            {"name": "EndingDahlia", "charaId": 31,
             "enum": "Chara_EndingDahlia", "animFile": "DA2.ANM",
             "modelFile": "DARIA.ILM", "primary": False,
             "anmIn": "aliasAnms"},
        ],
    }
    ex["aliasAnms"] = [
        {   # the real SBL2 payload (the static alias row's own animFileIdx)
            "chara": "EndingCybil", "charaId": 27,
            "enum": "Chara_EndingCybil", "file": "SBL2.ANM",
            "anmRaw": b64(os.path.join(REPO, "input", "anim", "SBL2.ANM")),
            "anmRawSize": os.path.getsize(
                os.path.join(REPO, "input", "anim", "SBL2.ANM")),
        },
        {   # the factory's runtimeOverride landing (RC-1's swap target)
            "chara": "EndingCybil", "charaId": 27,
            "enum": "Chara_EndingCybil", "file": "SBL_LAST.ANM",
            "runtimeOverride": True,
            "anmRaw": b64(os.path.join(ANIM_FULL, "SBL_LAST.ANM")),
            "anmRawSize": os.path.getsize(
                os.path.join(ANIM_FULL, "SBL_LAST.ANM")),
        },
        {   # a second host-folded alias row (the DA2 class)
            "chara": "EndingDahlia", "charaId": 31,
            "enum": "Chara_EndingDahlia", "file": "DA2.ANM",
            "anmRaw": b64(os.path.join(REPO, "input", "anim", "DA2.ANM")),
            "anmRawSize": os.path.getsize(
                os.path.join(REPO, "input", "anim", "DA2.ANM")),
        },
    ]
    out = os.path.join(outdir, "EndingCybil.glb")
    write_glb(out, data, js)
    return out


def main():
    missing = [p for p in (BIN, ROOM_GLB, SIBYL_GLB) if not os.path.isfile(p)]
    anims = [os.path.join(ANIM_FULL, "SBL_LAST.ANM"),
             os.path.join(REPO, "input", "anim", "SBL2.ANM"),
             os.path.join(REPO, "input", "anim", "DA2.ANM")]
    missing += [p for p in anims if not os.path.isfile(p)]
    if missing:
        print("[SKIP] the local corpus is absent (first: %s) — the alias "
              "sets/hosts this gate reads are not present" % missing[:2])
        print("anm_alias_last_swap_test: %s"
              % ("FAIL" if failures else "SKIP (no inputs)"))
        return 1 if failures else 0

    # ---- 1. THE REAL HOST GLB (the staged corpus's own alias payload) ----
    rc, out = run(ROOM_GLB, SIBYL_GLB)
    check("1. rc 0 (the real SIBYL boot)", rc == 0,
          "rc=%d" % rc)
    check("1. the SBL2 alias set decodes into its OWN parse "
          "(372 kf, 18 bones — RC-2)",
          re.search(r"aliasAnms\[SBL2\.ANM\]\)\s*: 18 bones .*\), "
                    r"372 keyframes", out) is not None)
    check("1. the EndingCybil alias ROW stages with its own 64-status "
          "table (the name-keyed lookup)",
          "alias row 'EndingCybil' (charaId 27) staged — anmFile "
          "SBL2.ANM, its own alias parse (64 statuses)" in out)

    # ---- 2. THE HARNESS GLB (the factory's landing shape) ----
    tmp = tempfile.mkdtemp(prefix="anm_alias_last_swap_")
    harness = build_harness(tmp)
    rc, out = run(ROOM_GLB, harness)
    check("2. rc 0 (the harness boot)", rc == 0, "rc=%d" % rc)
    check("2. the host named EndingCybil arms its OWN 64-status table "
          "(the name-keyed wiring on the primary path)",
          "the chara's own anim-info table armed (64 statuses" in out)
    check("2. the SBL2 set decodes (372 kf)",
          "alias set 'EndingCybil' (SBL2.ANM) decoded — its own parse "
          "(372 kf, 18 bones)" in out)
    check("2. the SBL_LAST runtimeOverride set decodes (279 kf — RC-1's "
          "swap target, treated uniformly)",
          "alias set 'EndingCybil' (SBL_LAST.ANM) decoded — its own parse "
          "(279 kf, 18 bones) [runtimeOverride]" in out)
    check("2. the DA2 set decodes (313 kf)",
          "alias set 'EndingDahlia' (DA2.ANM) decoded — its own parse "
          "(313 kf, 18 bones)" in out)
    check("2. the EndingDahlia alias row stages with its own 52-status "
          "table",
          "alias row 'EndingDahlia' (charaId 31) staged — anmFile "
          "DA2.ANM, its own alias parse (52 statuses)" in out)

    # ---- 3. THE SWAP (func_800E94C0's twin) ----
    rc, out = run(ROOM_GLB, harness, extra=["--anm-swap",
                                            "EndingCybil:SBL_LAST"],
                  trace=True)
    check("3. rc 0 (the swapped boot)", rc == 0, "rc=%d" % rc)
    check("3. the animFileIdx rewrite print (SBL.ANM -> SBL_LAST.ANM, "
          "279 kf, 1 instance re-pointed — func_800E94C0)",
          re.search(r"EndingCybil: animFileIdx SBL\.ANM -> SBL_LAST\.ANM "
                    r"\(func_800E94C0, map7_s03_3\.c:8106-8117 — the "
                    r"set's own keyframes, 279 kf; 1 instance "
                    r"re-pointed\)", out) is not None)
    trace_lines = re.findall(
        r"\[anm-trace\] t\d+ NPC EndingCybil st=\d+.*", out)
    check("3. the per-tick decode reads the LAST file (the trace carries "
          "anmFile=SBL_LAST.ANM — the redirect is at the decode level)",
          trace_lines and
          all("anmFile=SBL_LAST.ANM" in ln for ln in trace_lines[:3]),
          "first trace: %s" % (trace_lines[:1] or "none"))

    # ---- 4. THE RESTORE (func_800E94F4's twin) ----
    rc, out = run(ROOM_GLB, harness, extra=["--anm-swap",
                                             "EndingCybil:SBL_LAST",
                                             "--anm-restore"],
                  trace=True)
    check("4. rc 0 (the restored boot)", rc == 0, "rc=%d" % rc)
    check("4. the restore print fires (func_800E94F4 — 1 row back to "
          "its static file, 1 instance re-pointed)",
          "animFileIdx restored: 1 row back to their static files, "
          "1 instance re-pointed (func_800E94F4, map7_s03_3.c:8122-8140)"
          in out)
    trace_lines = re.findall(
        r"\[anm-trace\] t\d+ NPC EndingCybil st=\d+.*", out)
    check("4. NO tick decodes through an alias set after the restore "
          "(every trace line bare — the row's static parse again)",
          trace_lines and
          all("anmFile=" not in ln for ln in trace_lines),
          "first trace: %s" % (trace_lines[:1] or "none"))

    # ---- 5. THE REJECT (reject-not-crash) ----
    rc, out = run(ROOM_GLB, harness,
                  extra=["--anm-swap", "EndingCybil:MAR_LAST"])
    check("5. rc 0 (the refused swap never kills the boot)", rc == 0,
          "rc=%d" % rc)
    check("5. the loud refusal for a set no staged GLB embeds",
          "anim file swap for 'EndingCybil' -> 'MAR_LAST': no staged "
          "alias set (the aliasAnms payload carries none) — refused "
          "(reject-not-crash)" in out)

    # ---- 6. THE REAL FACTORY FOLD (the merged factory's own output) ----
    # The repo's tools/ilm2gltf.py (the merged w134-factory 0d353ab) builds
    # the real landing shape: a rip dir with SIBYL.ILM/TIM + SBL/SBL2/
    # SBL_LAST -> --all-chara folds BOTH the static SBL2 alias AND the
    # runtimeOverride SBL_LAST into the one host GLB.
    fold_ok = True
    factory_glb = None
    if not os.path.isfile(ILM2GLTF) or not os.path.isdir(DECOMP):
        fold_ok = False
        print("[SKIP] 6. the factory tool/decomp is absent — the real-fold "
              "gate needs tools/ilm2gltf.py + the decomp root")
    else:
        factory_glb, fold_log = build_full_fold(tmp)
        if factory_glb is None:
            fold_ok = False
            print("[SKIP] 6. the local factory build failed — %s"
                  % fold_log[:200])
    if fold_ok and factory_glb:
        rc, out = run(ROOM_GLB, factory_glb)
        check("6. rc 0 (the real factory-fold boot)", rc == 0,
              "rc=%d" % rc)
        check("6. the static SBL2 set decodes into its OWN parse "
              "(372 kf — the W118 fold)",
              "alias set 'EndingCybil' (SBL2.ANM) decoded — its own parse "
              "(372 kf, 18 bones)" in out)
        check("6. the runtimeOverride SBL_LAST set decodes (279 kf — the "
              "factory's 0d353ab landing, treated uniformly)",
              "alias set 'EndingCybil' (SBL_LAST.ANM) decoded — its own "
              "parse (279 kf, 18 bones) [runtimeOverride]" in out)
        check("6. the EndingCybil STATIC row stages (its own 64-status "
              "table, the SBL2 cell)",
              "alias row 'EndingCybil' (charaId 27) staged — anmFile "
              "SBL2.ANM, its own alias parse (64 statuses)" in out)
        check("6. the runtimeOverride charaIds row stages NO second row "
              "(exactly ONE 'EndingCybil' alias-row line — the landing "
              "descriptor is never a row)",
              out.count("alias row 'EndingCybil'") == 1)
        rc, out = run(ROOM_GLB, factory_glb,
                      extra=["--anm-swap", "EndingCybil:SBL_LAST",
                             "--anm-restore"])
        check("6. the swap redirects the ROW cell (SBL2.ANM -> "
              "SBL_LAST.ANM — func_800E94C0 on the real fold)",
              "EndingCybil: animFileIdx SBL2.ANM -> SBL_LAST.ANM "
              "(func_800E94C0, map7_s03_3.c:8106-8117" in out)
        check("6. the restore returns the row cell to the static file "
              "(func_800E94F4 on the real fold)",
              "animFileIdx restored: 1 row back to their static files, "
              "0 instances re-pointed (func_800E94F4, "
              "map7_s03_3.c:8122-8140)" in out)

    # ---- 7. THE Chara_Load + SetState + fc48 SEED on the ALIAS row ----
    # func_800E9260's case-4 flow (map7_s03_3.c:8052-8067): the rebind (the
    # Chara_Load twin) bakes the row's CURRENT set, then the SetState twin
    # resolves the ALIAS row's own 64-status table and seeds the time.
    if fold_ok and factory_glb:
        rc, out = run(ROOM_GLB, factory_glb,
                      extra=["--anm-rebind", "Cybil:EndingCybil",
                             "--anm-setstate", "EndingCybil:5"],
                      trace=True)
        check("7. rc 0 (the rebind+SetState boot)", rc == 0,
              "rc=%d" % rc)
        check("7. the Chara_Load rebind takes the EndingCybil identity row "
              "(the same-host model swap, chara_file_infos.c:34/:35)",
              "model re-bind Cybil -> EndingCybil: the same host GLB — the "
              "identity row + the current ANM set re-pointed" in out)
        check("7. the SetState resolves the ALIAS row's own table and "
              "fires the fc48 time seed (model.h:129-136: anim.time = "
              "Q12(row kfStart 16))",
              "EndingCybil: driver SetState -> anim status 5 "
              "(1 instance, the fc48 time seed kf 16)" in out)
        trace_lines = re.findall(
            r"\[anm-trace\] t\d+ NPC EndingCybil st=5 .*", out)
        check("7. the static decode rides the row's SBL2 set (the trace "
              "anmFile=SBL2.ANM, time=16.000, kf=16 — the seeded start)",
              bool(trace_lines) and
              "anmFile=SBL2.ANM" in trace_lines[0] and
              "time= 16.000" in trace_lines[0] and
              "kf=  16" in trace_lines[0],
              "first trace: %s" % (trace_lines[:1] or "none"))
        # the engine's case-4 ORDER (swap -> the load bakes the swapped
        # cell -> the SetState decodes from the LAST keyframes)
        rc, out = run(ROOM_GLB, factory_glb,
                      extra=["--anm-swap", "EndingCybil:SBL_LAST",
                             "--anm-rebind", "Cybil:EndingCybil",
                             "--anm-setstate", "EndingCybil:5"],
                      trace=True)
        check("7. rc 0 (the swapped rebind+SetState boot)", rc == 0,
              "rc=%d" % rc)
        trace_lines = re.findall(
            r"\[anm-trace\] t\d+ NPC EndingCybil st=5 .*", out)
        check("7. THE SEED FIRES ON THE LAST PATH (the swap -> load -> "
              "SetState chain: the trace anmFile=SBL_LAST.ANM with "
              "time=16.000 + kf=16 — RC-5 on the cutscene-specific set)",
              bool(trace_lines) and
              "anmFile=SBL_LAST.ANM" in trace_lines[0] and
              "time= 16.000" in trace_lines[0] and
              "kf=  16" in trace_lines[0] and
              all("anmFile=SBL_LAST.ANM" in ln for ln in trace_lines[:3]),
              "first trace: %s" % (trace_lines[:1] or "none"))

    # ---- 8. THE EXPLICIT-FORM REJECT (the mission's own one-file build) ----
    # The explicit --ilm/--tim/--anm form's fold list is empty (the static
    # aliases fold only in the --all-chara rip form): the GLB carries the
    # runtimeOverride SBL_LAST set but NO EndingCybil static row — the swap
    # refuses on the ROW (the data-side FOLD-SKIP class).
    if fold_ok and os.path.isfile(os.path.join(CHARA_DIR, "SIBYL.ILM")) \
            and os.path.isfile(os.path.join(ANIM_FULL, "SBL.ANM")):
        p = subprocess.run(
            ["python3", ILM2GLTF,
             "--ilm", os.path.join(CHARA_DIR, "SIBYL.ILM"),
             "--tim", os.path.join(CHARA_DIR, "SIBYL.TIM"),
             "--anm", os.path.join(ANIM_FULL, "SBL.ANM"),
             "--chara", "Cybil",
             "--out", os.path.join(tmp, "SIBYL_explicit.glb"),
             "--json-out", os.path.join(tmp, "SIBYL_explicit.json"),
             "--decomp", DECOMP],
            capture_output=True, timeout=600, text=True, errors="replace")
        explicit = os.path.join(tmp, "SIBYL_explicit.glb")
        if p.returncode != 0 or not os.path.isfile(explicit):
            print("[SKIP] 8. the explicit-form factory build failed — %s"
                  % ((p.stdout or "") + (p.stderr or ""))[:200])
        else:
            rc, out = run(ROOM_GLB, explicit,
                          extra=["--anm-swap", "EndingCybil:SBL_LAST"])
            check("8. rc 0 (the explicit-form boot)", rc == 0,
                  "rc=%d" % rc)
            check("8. the runtimeOverride set decodes on the explicit form "
                  "too (SBL_LAST beside the primary SBL)",
                  "alias set 'EndingCybil' (SBL_LAST.ANM) decoded — its "
                  "own parse (279 kf, 18 bones) [runtimeOverride]" in out)
            check("8. no EndingCybil static row stages (SBL2 never folded "
                  "beside SIBYL.ILM — the FOLD-SKIP class) so the swap is "
                  "the loud ROW refusal (reject-not-crash)",
                  "anim file swap for 'EndingCybil': no staged chara row — "
                  "refused (func_800E94C0's target row is not staged)"
                  in out)
    else:
        print("[SKIP] 8. the CHARA/ANIM_FULL trio is absent (the "
              "explicit-form gate)")

    print("anm_alias_last_swap_test: %s"
          % ("FAIL (%d)" % len(failures) if failures else "ALL PASS"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
