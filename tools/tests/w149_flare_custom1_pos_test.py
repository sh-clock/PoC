#!/usr/bin/env python3
"""w149_flare_custom1_pos_test.py — the W149 Custom(1) POSITION-half gate.

THE MANDATE (the W148 census C8 residual, W89-f): the engine's
LensFlareType_Custom(1) flare light FOLLOWS A CHARACTER'S BONE — the light
POSITION is the bone's composed hierarchy matrix applied to the authored
lightPosition offset. The PoC modeled the DIRECTION half (the -15 deg
lightRotation through the camera-frame stand-in, sh1_billboard.c:380-381)
and the presets; the position half was the documented residual ("no bone
follows a character here", sh1_lens_flare.c's old header). W149 ports it
verbatim: the g_lensFlareBoneArmed carrier (sh1_env.c) feeds the ONE-light
anchor's bone branch, the cutscene LIGH takeover NULLs it and the restore
re-arms it (sh1_playback_selfview.c).

THE LAW (verbatim, parsed LIVE from the decomp — never hardcoded):
  1. func_8003F4DC (effects.c:493-571): the Custom/default case yields the
     bone coordinate — `*lightBoneCoord = sysWork->lensFlareBoneCoord;`
     (:515-517); the Default/Preset cases yield NULL (:519-525).
  2. Game_FlashlightAttribsSet (effects.c:211-219): lightBoneCoord =
     playerBoneCoords[HarryBone_Torso] (:214 — the POSITION feed),
     lensFlareBoneCoord = playerBoneCoords[HarryBone_Root] (:215 — the
     DIRECTION feed), lightPosition = Q12(-0.08,-0.28,0.12) (:217),
     lightRotation = (-15 deg, 0, 0) (:218).
  3. Gfx_FlashlightPositionUpdate (bodyprog_80055028.c:231-280), the
     coord1 branch (:261-275): Vw_CoordHierarchyMatrixCompute(coord1) ->
     tempSvec = Q12_TO_Q8(posX/Y/Z) (:265-267, the >>4 lattice) ->
     ApplyMatrix (:269) -> lightPos = Q8_TO_Q12(vec + mat.t) (:272-274,
     the <<4 store).
  4. The scripted cutscene arms NULL the pair (map7_s02_2.c:1841-1842:
     g_SysWork.lightBoneCoord = NULL; g_SysWork.lensFlareBoneCoord = NULL)
     so the DMS "LIGHT" free light drives the position instead; the
     cutscene end restores the attribs (Game_FlashlightAttribsSet,
     map7_s01_2.c:457-463, the HIDDEN1 end map7_s02_2.c:2055).
  5. HarryBone_Root = 0 / HarryBone_Torso = 1 (harry.h:81-82) — the PoC
     bone indices (the ANM skin write's composed bone world,
     sh1_anm.c:2719-2730, is the GsGetLws product
     Vw_CoordHierarchyMatrixCompute consumes).

CHECKS (exit 0 = all PASS):
  D1-D5  the decomp law parses LIVE at every cite above.
  P1     the PoC carrier (sh1_env.c: g_lensFlareBoneArmed + the bone
         branch's verbatim fixed-point law — the >>4 offset lattice, the
         row-dot >>12, the <<4 store, the (x,-y,-z) flip, bone 1).
  P2     the cutscene wiring (sh1_playback_selfview.c: the LIGH arm NULLs
         the carrier, the restore re-arms).
  R1     the runtime probe (FOGPOC_FLAREBONE trace, a --cutscene boot with
         the player chara staged): trace lines present (the carrier LIVE).
  R2     the trace lines obey the law: the light pos recomputed from each
         line's t/off/R (the exact engine fixed point, in this file) ==
         the line's stored pos (the %.6f round trip).
  R3     the light MOVES with the character: the bone translation takes
         more than 5 distinct values over the walk (the animation).
  R4     the negative: the plain boot (no cutscene, no staged chara) has
         NO trace lines — the carrier is inert, the documented stand-in
         chain (the v49/V53 anchor) covers it unchanged.
  C1     (only with --control-bin BIN) the CONTROL: a pristine-main binary
         produces NO trace lines — the gate discriminates (fails there).

usage: python3 tools/tests/w149_flare_custom1_pos_test.py
          [--bin PATH]   (default $FOGPOC_BIN, ./fog_poc)
          [--decomp DIR] (default $DECOMP, /home/z/my-project/agentwork/decomp,
                          /home/z/my-project/repos/decomp)
          [--room GLB]   (default $W149_ROOM,
                          /home/z/my-project/w149corpus/glbs_all/THRFF03.glb)
          [--chara DIR]  (default $W149_CHARA,
                          /home/z/my-project/w149corpus/glbs_chara)
          [--control-bin PATH]  (a pristine-main build, for the C1 CONTROL)
exit:  0 all PASS, 1 any FAIL
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DECOMP_CANDIDATES = [
    os.environ.get("DECOMP") or "/home/z/my-project/agentwork/decomp",
    "/home/z/my-project/repos/decomp",
]
ROOM_CANDIDATES = [
    os.environ.get("W149_ROOM") or
    "/home/z/my-project/w149corpus/glbs_all/THRFF03.glb",
    os.path.join(REPO, "glbs_all", "THRFF03.glb"),
]
CHARA_CANDIDATES = [
    os.environ.get("W149_CHARA") or
    "/home/z/my-project/w149corpus/glbs_chara",
    os.path.join(REPO, "glbs_chara"),
]

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print("%s  %s" % ("PASS" if ok else "FAIL", name))
    if not ok and detail:
        print("       — %s" % detail)
    return bool(ok)


def first_existing(cands):
    for c in cands:
        if c and os.path.exists(c):
            return c
    return None


def read(path):
    return open(path, encoding="utf-8", errors="replace").read()


# --------------------------------------------------------------------------
# A. THE DECOMP LAW, parsed LIVE
# --------------------------------------------------------------------------
def decomp_law_checks(decomp):
    print("== D: the decomp law (parsed LIVE from %s) ==" % decomp)

    # D1 — func_8003F4DC's Custom branch yields lensFlareBoneCoord
    fx = read(os.path.join(decomp, "src", "bodyprog", "world", "effects.c"))
    m = re.search(r"static q19_12 func_8003F4DC\(.*?\{(.*?)\n\}", fx, re.S)
    body = m.group(1) if m else ""
    check("D1: func_8003F4DC Custom/default yields "
          "`*lightBoneCoord = sysWork->lensFlareBoneCoord;` (effects.c:516)",
          "*lightBoneCoord = sysWork->lensFlareBoneCoord;" in body,
          "the Custom-case write is absent from the function body")
    check("D1b: the Default/Preset cases yield NULL (effects.c:524)",
          re.search(r"case LensFlareType_Preset4:\s*\n\s*\*lightBoneCoord = NULL;",
                    body) is not None,
          "the preset NULL write is absent")

    # D2 — Game_FlashlightAttribsSet arms the bone pair
    m = re.search(r"void Game_FlashlightAttribsSet\(void\).*?\{(.*?)\n\}",
                  fx, re.S)
    body = m.group(1) if m else ""
    check("D2: Game_FlashlightAttribsSet lightBoneCoord = "
          "playerBoneCoords[HarryBone_Torso] (effects.c:214)",
          "g_SysWork.lightBoneCoord     = &g_SysWork.playerBoneCoords"
          "[HarryBone_Torso];" in body)
    check("D2b: lensFlareBoneCoord = playerBoneCoords[HarryBone_Root] "
          "(effects.c:215)",
          "g_SysWork.lensFlareBoneCoord = &g_SysWork.playerBoneCoords"
          "[HarryBone_Root];" in body)
    check("D2c: lightPosition = Q12(-0.08f,-0.28f,0.12f) "
          "(effects.c:217, the coord1 offset)",
          re.search(r"Math_Vector3Set\(&g_SysWork\.lightPosition,\s*"
                    r"Q12\(-0\.08f\),\s*Q12\(-0\.28f\),\s*Q12\(0\.12f\)\);",
                    body) is not None)
    check("D2d: lightRotation = (-15 deg, 0, 0) (effects.c:218)",
          re.search(r"Math_SVectorSet\(&g_SysWork\.lightRotation,\s*"
                    r"Q12_ANGLE\(-15\.0f\),\s*Q12_ANGLE\(0\.0f\),\s*"
                    r"Q12_ANGLE\(0\.0f\)\);", body) is not None)

    # D3 — Gfx_FlashlightPositionUpdate's coord1 branch
    g2 = read(os.path.join(decomp, "src", "bodyprog", "gfx",
                           "bodyprog_80055028.c"))
    m = re.search(r"void Gfx_FlashlightPositionUpdate\(.*?\{(.*?)\n\}",
                  g2, re.S)
    body = m.group(1) if m else ""
    check("D3: the coord1 branch — Q12_TO_Q8 triple "
          "(bodyprog_80055028.c:265-267)",
          re.search(r"tempSvec\.vx = Q12_TO_Q8\(posX\);\s*\n\s*"
                    r"tempSvec\.vy = Q12_TO_Q8\(posY\);\s*\n\s*"
                    r"tempSvec\.vz = Q12_TO_Q8\(posZ\);", body)
          is not None)
    check("D3b: ApplyMatrix(&mat, &tempSvec, &vec) (:269)",
          "ApplyMatrix(&mat, &tempSvec, &vec);" in body)
    check("D3c: lightPos = Q8_TO_Q12(vec + mat.t) (:272-274)",
          re.search(r"transformedLightPos->vx = Q8_TO_Q12\(vec\.vx \+ "
                    r"mat\.t\[0\]\);", body) is not None)
    check("D3d: Vw_CoordHierarchyMatrixCompute(coord1, &mat) (:263)",
          re.search(r"Vw_CoordHierarchyMatrixCompute\(coord1, &mat\);",
                    body) is not None)

    # D4 — a scripted cutscene arm NULLs the pair
    m7 = read(os.path.join(decomp, "src", "maps", "map7_s02",
                           "map7_s02_2.c"))
    seg = re.search(r"g_SysWork\.lightBoneCoord     = NULL;\s*\n\s*"
                    r"g_SysWork\.lensFlareBoneCoord = NULL;", m7)
    check("D4: the scripted arm NULLs the pair "
          "(map7_s02_2.c:1841-1842, the HIDDEN1 arm)",
          seg is not None)

    # D5 — the bone enum
    hh = read(os.path.join(decomp, "include", "maps", "common", "characters",
                           "harry.h"))
    check("D5: HarryBone_Root = 0 / HarryBone_Torso = 1 (harry.h:81-82)",
          re.search(r"HarryBone_Root\s*=\s*0,", hh) is not None and
          re.search(r"HarryBone_Torso\s*=\s*1,", hh) is not None)


# --------------------------------------------------------------------------
# B. THE PoC PORT SURFACE (source presence + wiring)
# --------------------------------------------------------------------------
def poc_source_checks():
    print("== P: the PoC port surface ==")

    env = read(os.path.join(REPO, "src", "sh1_env.c"))
    m = re.search(r"static void sh_user_light_world_pos\(.*?\{(.*?)\n\}",
                  env, re.S)
    body = m.group(1) if m else ""
    check("P1: the carrier field (g_lensFlareBoneArmed, sh1_env.c)",
          "static int g_lensFlareBoneArmed = 1;" in env,
          "the carrier is absent from sh1_env.c")
    check("P1b: the bone read — sh1_anm_player_bone_world(1 /* "
          "HarryBone_Torso */)", re.search(
              r"sh1_anm_player_bone_world\(1 /\* HarryBone_Torso, "
              r"harry\.h:82 \*/", body) is not None,
          "the coord1 bone read (Torso) is absent")
    check("P1c: the Q12_TO_Q8 offset lattice (the >>4 engine form)",
          re.search(r"int32_t off\[3\] = \{ \(\(int32_t\)\( ox \* 4096\.0f\)"
                    r"\) >> 4,", body) is not None,
          "the >>4 quantization is absent")
    check("P1d: the ApplyMatrix row-dot (the >>12 products)",
          re.search(r"\(int64_t\)bR\[i \* 3 \+ 0\] \* off\[0\] \+", body)
          is not None and ">> 12)" in body,
          "the row-dot MAC law is absent")
    check("P1e: the Q8_TO_Q12 store (the <<4 form)",
          re.search(r"\(float\)\(\(vec\[0\] \+ bT\[0\]\) << 4\) \* "
                    r"\(1\.0f / 4096\.0f\)", body) is not None,
          "the <<4 store is absent")
    check("P1f: the engine->glTF flip at the store (x,-y,-z)",
          re.search(r"float py = -\(float\)\(\(vec\[1\] \+ bT\[1\]\) << 4\)",
                    body) is not None,
          "the y flip is absent")
    check("P1g: the mode-0 gate (the authored surfaces keep their paths)",
          re.search(r"g_lensFlareBoneArmed && g_userLightMode == 0", body)
          is not None)

    pb = read(os.path.join(REPO, "src", "sh1_playback_selfview.c"))
    check("P2: the LIGH arm NULLs the carrier "
          "(sh1_lens_flare_bone_arm(0) at the takeover)",
          re.search(r"s_cutLightBoot\.boneArmed = g_lensFlareBoneArmed;\s*\n"
                    r"\s*sh1_lens_flare_bone_arm\(0\);", pb) is not None,
          "the scripted NULL arm is absent from the LIGH takeover")
    check("P2b: the restore re-arms (the Game_FlashlightAttribsSet class)",
          re.search(r"sh1_lens_flare_bone_arm\(s_cutLightBoot\.boneArmed\);",
                    pb) is not None,
          "the restore re-arm is absent")

    lf = read(os.path.join(REPO, "src", "sh1_lens_flare.c"))
    check("P3: the residual is CLOSED (the header documents the PORTED "
          "position half, not the W89-f unmodeled one)",
          "POSITION HALF IS PORTED" in lf and
          "THE CUSTOM FLARE PATH IS UNMODELED" not in lf)


# --------------------------------------------------------------------------
# C. THE ENGINE FIXED POINT (the R2 reference — the same truncating
#    semantics the C branch runs; the bone world is already Q12/Q8 integers)
# --------------------------------------------------------------------------
def law_pos(t, off, R):
    """Gfx_FlashlightPositionUpdate coord1 branch, verbatim:
    vec[i] = (R[i][0..2] . off) >> 12;  pos[i] = ((vec[i] + t[i]) << 4)
    -> glTF meters = (x, -y, -z) of the engine Q12 values."""
    out = []
    for i in range(3):
        v = (R[i * 3 + 0] * off[0] + R[i * 3 + 1] * off[1] +
             R[i * 3 + 2] * off[2]) >> 12
        q12 = (v + t[i]) << 4
        out.append(q12)
    # engine Q12 -> glTF meters, the (x,-y,-z) flip at the store
    return (out[0] / 4096.0, -out[1] / 4096.0, -out[2] / 4096.0)


FLAREBONE_RE = re.compile(
    r"\[flarebone\] \d+ bone=1 t=\((-?\d+),(-?\d+),(-?\d+)\) "
    r"off=\((-?\d+),(-?\d+),(-?\d+)\) "
    r"R=\((-?\d+),(-?\d+),(-?\d+),(-?\d+),(-?\d+),(-?\d+),(-?\d+),"
    r"(-?\d+),(-?\d+)\) pos=\((-?\d+\.\d+),(-?\d+\.\d+),(-?\d+\.\d+)\)")


def parse_lines(log):
    rows = []
    for m in FLAREBONE_RE.finditer(log):
        g = [int(x) for x in m.groups()[:15]]
        rows.append({
            "t": g[0:3], "off": g[3:6], "R": g[6:15],
            "pos": tuple(float(x) for x in m.groups()[15:18]),
        })
    return rows


def probe(binpath, room, chara_dir, tag, cutscene=True):
    """One deterministic --shot boot in a staging cwd (glbs_chara +
    input symlinked — the auto-actor's own probe dirs, sh1_main.c:5467);
    returns (rc, log)."""
    tmp = tempfile.mkdtemp(prefix="w149_%s_" % tag)
    for name, src in (("glbs_chara", chara_dir),
                      ("input", os.path.join(REPO, "input"))):
        dst = os.path.join(tmp, name)
        if not os.path.exists(dst):
            os.symlink(src, dst)
    env = dict(os.environ)
    env["FOGPOC_FLAREBONE"] = "1"
    cmd = [binpath, "--glb", room,
           "--shot", "t=9,file=%s.png" % os.path.join(tmp, "shot"),
           "--out", tmp]
    if cutscene:
        cmd += ["--cutscene", "OPEN.DMS"]
    p = subprocess.run(cmd, cwd=tmp, env=env, capture_output=True,
                       text=True, timeout=600)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def runtime_checks(binpath, room, chara_dir):
    print("== R: the runtime probe (FOGPOC_FLAREBONE) ==")
    if not (binpath and os.path.isfile(binpath)):
        check("R0: the binary exists (%s)" % (binpath or "none"), False)
        return
    rc, log = probe(binpath, room, chara_dir, "cs", cutscene=True)
    check("R0: the cutscene boot renders (rc=0, the track active)",
          rc == 0 and "cutscene: camera track active" in log,
          "rc=%d" % rc)
    rows = parse_lines(log)
    check("R1: the trace lines exist (the carrier LIVE over the walk)",
          len(rows) > 100, "got %d lines" % len(rows))
    if not rows:
        return

    # R2 — every line obeys the law (the exact engine fixed point here)
    bad = []
    for i, r in enumerate(rows):
        exp = law_pos(r["t"], r["off"], r["R"])
        got = r["pos"]
        if any(abs(e - g) > 1e-5 for e, g in zip(exp, got)):
            if len(bad) < 3:
                bad.append("line %d: law %r vs store %r" % (i, exp, got))
    check("R2: every trace line obeys the coord1 law "
          "(recomputed from t/off/R, %d lines)" % len(rows),
          not bad, "; ".join(bad))

    # R3 — the light MOVES with the character (the animation)
    dist = len(set(tuple(r["t"]) for r in rows))
    check("R3: the bone translation takes > 5 distinct values over the "
          "walk (the light follows the character's animation)",
          dist > 5, "only %d distinct t" % dist)

    # R4 — the negative: no staged chara, no trace (the stand-in stands)
    rc2, log2 = probe(binpath, room, chara_dir, "plain", cutscene=False)
    rows2 = parse_lines(log2)
    check("R4: the plain boot (no cutscene) emits NO trace lines — the "
          "carrier is inert without a staged player chara",
          rc2 == 0 and len(rows2) == 0,
          "rc=%d, %d lines" % (rc2, len(rows2)))


def control_check(control_bin, room, chara_dir):
    print("== C: the CONTROL (a pristine-main binary) ==")
    if not control_bin:
        print("SKIP  C1: no --control-bin given (the CONTROL is the "
              "manual half of the report)")
        return
    rc, log = probe(control_bin, room, chara_dir, "ctl", cutscene=True)
    rows = parse_lines(log)
    check("C1: the pristine-main binary produces NO trace lines — this "
          "gate FAILS there (the carrier is the W149 delta)",
          rc == 0 and len(rows) == 0,
          "rc=%d, %d lines" % (rc, len(rows)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=os.environ.get("FOGPOC_BIN")
                    or os.path.join(REPO, "fog_poc"))
    ap.add_argument("--decomp", default=None)
    ap.add_argument("--room", default=None)
    ap.add_argument("--chara", default=None)
    ap.add_argument("--control-bin", default=None)
    a = ap.parse_args()

    decomp = a.decomp or first_existing(DECOMP_CANDIDATES)
    room = a.room or first_existing(ROOM_CANDIDATES)
    chara = a.chara or first_existing(CHARA_CANDIDATES)
    if not decomp:
        print("FAIL  no decomp tree found (candidates: %s)" %
              DECOMP_CANDIDATES)
        sys.exit(1)
    if not room or not chara:
        print("SKIP  the runtime probe needs a room GLB + a glbs_chara dir "
              "(--room/--chara); running the source-law halves only")

    decomp_law_checks(decomp)
    poc_source_checks()
    if room and chara:
        runtime_checks(a.bin, room, chara)
        control_check(a.control_bin, room, chara)

    failed = [r for r in RESULTS if not r[1]]
    print("")
    print("W149 FLARE CUSTOM(1) POSITION TEST: %d checks, %d pass, %d fail"
          % (len(RESULTS), len(RESULTS) - len(failed), len(failed)))
    if failed:
        print("FAILURES:")
        for n, _ok, d in failed:
            print("  - %s — %s" % (n, d))
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
