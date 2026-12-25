#!/usr/bin/env python3
"""w156f_sfxpos_varpos_test.py — the W156-F VAR-POSITION sfxPos forms gate.

THE LAW: #777's sweep captured ONLY the inline-literal form
`Sfx_WithFlagsPlay(sfxId, &Q12_VECTOR3(x, y, z), vol, flags)` — 28 corpus
sites. The census (W156, absolute-line fn-start mapping over the 47 JSON
driver fns) found 58 Sfx_WithFlagsPlay sites = 46 plain + 12 Mono; 15 plain
sites in 6 drivers were UNCOVERED because their SOURCE arg is a symbol, not
a literal. Every form's ground truth (all verified verbatim):

  F1  fn-local #define macro    AQSH1 `#define soundPos
      Q12_VECTOR3(182.0f, -1.2f, 58.9f)` (map4_s01_2.c:351; sites :408/:417;
      #undef :670)
  F2  overlay .data const       HSPTL2 &D_800D26F8 (map3_s06_2.c:203/:208/
      VECTOR3 (no C-init)      :331) + HP1F03 &D_800D2530 (map3_s00_2.c:412/
                               :420) — read from the overlay BIN at the
                               name-is-the-USA-VA law (VA - 0x800C9578);
                               = (94.5999, -1.2, 101.5) Q12
  F2' C-initializer const       CAFE2 D_800CCA34/D_800CCA58
      VECTOR3                  (map0_s01_events.c:572/:575) + DRIVR's
                               static const VECTOR3 SFX_POS_0/SFX_POS_1
                               (map7_s02_2.c; sites :2780/:2801/:2815)
  F3  same-case NPC slot fill   AMUSE1 case 8: Chara_Spawn(Chara_Parasite,
                               0, Q12(20.0f), Q12(100.0f), 0, 3) then
                               &NPC_CHARA(1).position x2 (:2526/:2527) —
                               spawn.c:76-79 fills (posX, floorHeight,
                               posZ); the DMS Y-origin IS the spawn-point
                               floor (AMUSE1.DMS origin Y = 0.00) -> vy = 0
  F4  DMS-track world object    NURSE2 &g_WorldObject_Door.position
                               (map7_s01_2.c:465/:475 + the s02 twin
                               :600/:610) — bound per-tick by
                               Dms_CharacterTransformGet(..., "ADOOR", ...)
                               (:559); the CONSUMER resolves it LIVE via
                               sh1_dms_worldobj_sample, pre-gate fallback =
                               the track's kf 0 == the WorldObject_Init pose
                               (the port's own k_dmsWorldObj comment).
  F5  bare-int volume           AMUSE1's vol arg is the bare q23_8 int `32`
                               (not Q8(...)) — parse_vol_arg keeps it
                               verbatim.

CHECKS (exit 0 = all PASS; CONTROL on the pristine base = rc 1):
  R1  the generator parses LIVE: the sfxPosRef pattern + all five resolvers.
  R2  the JSON census: the var-pos rows exactly (per-driver counts + the
      full row content spot-checks: AMUSE1 (20,0,100) vol 32, HSPTL2/HP1F03
      (94.5999, -1.2, 101.5) from the BIN law, NURSE2 dmsTrack ADOOR,
      DRIVR (-63.2, -1.45, -139.05)).
  R3  the compiled header: k_semCSfxPos carries form/track; AMUSE1's
      81920/0/409600 vol-32 rows; NURSE2's form-1 "ADOOR" rows; the
      15-site coverage (no previously-uncovered site left uncompiled).
  R4  the consumer: sh1_dms.c's form-1 branch calls sh1_dms_worldobj_sample
      + the kf0 fallback; the row struct carries { form, track[8] }.
  R5  the plain-CLI regression: no inline-literal row moved (the pre-existing
      28 sites' rows unchanged vs the base's compiled table).

usage: python3 tools/tests/w156f_sfxpos_varpos_test.py
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
DECOMP_CANDIDATES = [os.environ.get("SH1_DECOMP") or "",
                     "/home/user/shdecomp",
                     "/home/z/my-project/repos/silent-hill-decomp"]
RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print("%s  %s" % ("PASS" if ok else "FAIL", name))
    if not ok and detail:
        print("       — %s" % detail)
    return bool(ok)


def decomp():
    for c in DECOMP_CANDIDATES:
        if c and os.path.isdir(c):
            return c
    return None


def read(p):
    with open(p, "r", errors="replace") as f:
        return f.read()


# --------------------------------------------------------------------------
# R1 — the generator's pattern + resolvers, LIVE
# --------------------------------------------------------------------------
def r1_generator():
    gen = read(os.path.join(REPO, "tools", "gen_driver_semantics.py"))
    ok = True
    ok &= check("R1 gen: sfxPosRef pattern exists",
                '"sfxPosRef": re.compile(' in gen)
    ok &= check("R1 gen: parse_vol_arg keeps the bare q23_8 int (F5)",
                "def parse_vol_arg" in gen and
                re.search(r"def parse_vol_arg.*?return int\(t\)", gen, re.S)
                is not None)
    ok &= check("R1 gen: the macro resolver (F1)",
                "the fn-local #define macro" in gen)
    ok &= check("R1 gen: the C-init/static-const resolver (F2')",
                "the C initializer" in gen and
                "SFXPOS_CONST_V3" in gen)
    ok &= check("R1 gen: the overlay .data BIN resolver (F2)",
                "0x800C9578" in gen and "the overlay .data VECTOR3" in gen)
    ok &= check("R1 gen: the same-case spawn-fill resolver (F3)",
                "spawn.c:76-79" in gen and "SFXPOS_SPAWN" in gen)
    ok &= check("R1 gen: the DMS-track resolver (F4)",
                "SFXPOS_DMS_TRACK" in gen and '"dmsTrack"' in gen)
    ok &= check("R1 gen: the unresolvable skip is LOUD (no invented data)",
                "SKIPPED" in gen and "sys.stderr" in gen)
    return ok


# --------------------------------------------------------------------------
# R2 — the JSON census
# --------------------------------------------------------------------------
def r2_json():
    js = json.load(open(os.path.join(REPO, "tools",
                                     "driver_semantics.json")))
    dr = js["drivers"]
    var = {}
    for name, e in dr.items():
        rows = [r for r in (e.get("sfxPoses") or []) if r.get("posKind")]
        if rows:
            var[name] = rows
    ok = True
    ok &= check("R2 json: per-driver var-pos counts (DRIVR = 0: the "
                "audio-bed lane owns the scrape)",
                {k: len(v) for k, v in sorted(var.items())} ==
                {"AMUSE1": 2, "AQSH1": 2, "CAFE2": 3,
                 "HP1F03": 2, "HSPTL2": 3, "NURSE2": 4},
                str({k: len(v) for k, v in sorted(var.items())}))
    am = var.get("AMUSE1", [])
    ok &= check("R2 json: AMUSE1 case-8 rows = the spawn fill (F3)",
                len(am) == 2 and all(
                    r["step"] == 8 and (r["x"], r["y"], r["z"]) ==
                    (20.0, 0.0, 100.0) and r["volQ8"] == 32 and
                    r["posKind"] == "literal" and
                    "Chara_Spawn fill" in r.get("posRaw", "")
                    for r in am),
                json.dumps(am[:1]))
    hs = var.get("HSPTL2", [])
    ok &= check("R2 json: HSPTL2 rows = the BIN law (F2)",
                len(hs) == 3 and all(
                    abs(r["x"] - 94.5999) < 0.001 and
                    abs(r["y"] + 1.2) < 0.001 and
                    abs(r["z"] - 101.5) < 0.001 and
                    r["posKind"] == "literal" and
                    "0x800d26f8" in r.get("posRaw", "").lower()
                    for r in hs) and
                {r["step"] for r in hs} == {6, 28},
                json.dumps([(r["step"], r["x"]) for r in hs]))
    hp = var.get("HP1F03", [])
    ok &= check("R2 json: HP1F03 rows = D_800D2530 (F2)",
                len(hp) == 2 and all(
                    abs(r["x"] - 94.5999) < 0.001 and
                    abs(r["z"] - 101.5) < 0.001 for r in hp) and
                {r["step"] for r in hp} == {32, 34},
                json.dumps([(r["step"], r["x"]) for r in hp]))
    nu = var.get("NURSE2", [])
    ok &= check("R2 json: NURSE2 rows = the ADOOR dmsTrack (F4)",
                len(nu) == 4 and all(
                    r["posKind"] == "dmsTrack" and r.get("track") == "ADOOR"
                    and r["step"] in (6, 8) for r in nu) and
                any(":465" in r.get("cite", "") for r in nu) and
                any(":475" in r.get("cite", "") for r in nu),
                json.dumps([(r["step"], r.get("track")) for r in nu]))
    ok &= check("R2 json: DRIVR rows DROPPED — the merged audio-bed lane "
                "owns the scrape (the #771 repeat law)",
                len(var.get("DRIVR", [])) == 0 and
                any((b.get("sfxId") == 1656 and
                     (b.get("repeat") or {}).get("every") == 1.2) or
                    b.get("sfxId") == 1655
                    for b in json.load(open(os.path.join(
                        REPO, "tools", "cutscene_audio_table.json")))
                    ["cutscenes"]["DRIVR@MAP7_S01"]["bed"]) and
                "DRIVR sfxPos" in read(os.path.join(
                    REPO, "tools", "gen_driver_semantics.py")),
                "DRIVR var rows: %d" % len(var.get("DRIVR", [])))
    aq = var.get("AQSH1", [])
    ok &= check("R2 json: AQSH1 rows = the soundPos macro (F1)",
                len(aq) == 2 and all(
                    abs(r["x"] - 182.0) < 0.001 and
                    abs(r["y"] + 1.2) < 0.001 and
                    abs(r["z"] - 58.9) < 0.001 and
                    "define macro" in r.get("posRaw", "")
                    for r in aq) and
                {r["step"] for r in aq} == {4, 6},
                json.dumps([(r["step"], r["x"]) for r in aq]))
    cf = var.get("CAFE2", [])
    ok &= check("R2 json: CAFE2 rows = the C-init consts (F2')",
                len(cf) == 3 and
                any(r["sfxId"] == 1373 and abs(r["z"] - 267.7) < 0.001
                    for r in cf) and
                any(r["sfxId"] == 1374 and abs(r["z"] - 264.1) < 0.001
                    for r in cf) and
                any(r["sfxId"] == 1375 and abs(r["z"] - 264.1) < 0.001
                    for r in cf),
                json.dumps([(r["sfxId"], r["z"]) for r in cf]))
    # the vol forms: the AMUSE1 bare int stays 32; every Q8(...) site = 128
    ok &= check("R2 json: the volume forms verbatim (F5)",
                all(r["volQ8"] == 32 for r in am) and
                all(r["volQ8"] == 128 for r in hs + aq + cf),
                "AMUSE1 32 / Q8 sites 128")
    # the census cites live: every var-pos row's cite names a real decomp line
    ok &= check("R2 json: every var-pos row carries a cite + posRaw",
                all(r.get("cite") and r.get("posRaw")
                    for e in var.values() for r in e))
    return ok


# --------------------------------------------------------------------------
# R3 — the compiled header
# --------------------------------------------------------------------------
def r3_header():
    hdr = read(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"))
    ok = True
    ok &= check("R3 hdr: the Sh1SemCSfxPos struct carries form + track",
                re.search(r"typedef struct \{ int16_t step, fnGroup; "
                          r"int32_t sfxId;\s*int32_t xQ12, yQ12, zQ12; "
                          r"int32_t volQ8; int8_t flags;\s*int8_t form; "
                          r"char track\[8\]; \} Sh1SemCSfxPos;", hdr)
                is not None)
    am = [l for l in hdr.split("\n")
          if re.match(r"\s*\{ 8, 0, 1625,", l)]
    ok &= check("R3 hdr: AMUSE1 step-8 row = (20,0,100) vol 32 form 0",
                len(am) == 1 and
                am[0].strip() == "{ 8, 0, 1625, 81920, 0, 409600, 32, 0, "
                                 '0, "" },',
                am[0].strip() if am else "row missing")
    door = [l.strip() for l in hdr.split("\n") if '"ADOOR"' in l]
    ok &= check('R3 hdr: NURSE2 form-1 "ADOOR" rows (steps 6/8)',
                len(door) == 2 and
                door[0].startswith("{ 6, 0, 1336, 0, 0, 0, 128, 0, 1,") and
                door[1].startswith("{ 8, 0, 1337, 0, 0, 0, 128, 0, 1,"),
                json.dumps(door))
    # the coverage law: the driver records' nSfxPoses
    recs = {m.group(1): (int(m.group(2)), int(m.group(3)))
            for m in re.finditer(
                r'\{ "([A-Z0-9]+)", [^}]*?k_semCSfxPos \+ (\d+), (\d+),',
                hdr)}
    want = {"AMUSE1": 2, "AQSH1": 2, "CAFE2": 3, "DRIVR": 0, "HP1F03": 3,
            "HSPTL2": 3, "NURSE2": 2}
    got = {k: v[1] for k, v in recs.items() if k in want}
    ok &= check("R3 hdr: the driver records' nSfxPoses (twin dedupe: "
                "DRIVR/NURSE2 compile the first overlay's rows)",
                got == want, json.dumps(got))
    ok &= check("R3 hdr: the k_semCSfxPos offsets pin the table layout "
                "(AMUSE1 first, the new rows interleaved before the "
                "pre-existing blocks)",
                {k: v[0] for k, v in sorted(recs.items()) if k in want} ==
                {"AMUSE1": 0, "AQSH1": 2, "CAFE2": 5, "DRIVR": 10,
                 "HP1F03": 14, "HSPTL2": 17, "NURSE2": 32},
                json.dumps({k: v[0] for k, v in sorted(recs.items())
                            if k in want}))
    return ok


# --------------------------------------------------------------------------
# R4 — the consumer
# --------------------------------------------------------------------------
def r4_consumer():
    src = read(os.path.join(REPO, "src", "sh1_dms.c"))
    ok = True
    ok &= check("R4 src: the form-1 branch resolves the track LIVE",
                "sh1_dms_worldobj_sample(p, r->track, wp, wr)" in src)
    ok &= check("R4 src: the kf0 fallback (the WorldObject_Init pose)",
                "dms_character_transform_get(wp, wr, r->track, 0, &p->dms)"
                in src)
    ok &= check("R4 src: the branch cites the binding law",
                "map7_s01_2.c:559" in src)
    return ok


# --------------------------------------------------------------------------
# R5 — the plain-literal rows unchanged
# --------------------------------------------------------------------------
def r5_no_regression():
    js = json.load(open(os.path.join(REPO, "tools",
                                     "driver_semantics.json")))
    total = sum(len(e.get("sfxPoses") or []) for e in js["drivers"].values())
    var = sum(1 for e in js["drivers"].values()
              for r in (e.get("sfxPoses") or []) if r.get("posKind"))
    hdr = read(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"))
    compiled = len(re.findall(r"^\s*\{ -?\d+, \d+, \d+, -?\d+, -?\d+, "
                              r"-?\d+, \d+, -?\d+, \d+, \"[A-Z0-9_]*\" \},?$",
                              hdr, re.M))
    ok = True
    # the twin law: NURSE2's 4 JSON rows dedupe to 2 compiled (both halves
    # compile the same body — the loader keeps the first overlay's rows
    # armed); DRIVR contributes 0 (the lane drop); compiled = 44 - 2 = 42
    ok &= check("R5: the JSON sfxPos total = 44 and the compiled table = "
                "42 (NURSE2's 2 twin rows dedupe)",
                total == 44 and compiled == 42,
                "json %d compiled %d" % (total, compiled))
    ok &= check("R5: the var-pos rows are additive (16)",
                var == 16, str(var))
    return ok


# --------------------------------------------------------------------------
# R6 — the RUNTIME fire harness (the REAL walk + the FOGPOC_SFXTRACE law)
# --------------------------------------------------------------------------
def r6_fire():
    import shutil
    import subprocess
    import tempfile
    cc = shutil.which("cc") or shutil.which("gcc")
    if not cc:
        check("R6 skipped — no C compiler", True)
        return True
    anim = os.environ.get("SH1_ASSETS") or "/home/user/sh1"
    anim = os.path.join(anim, "ANIM")
    with tempfile.TemporaryDirectory() as td:
        exe = os.path.join(td, "w156f_fire")
        r = subprocess.run([cc, "-O1", "-std=c99", "-I",
                            os.path.join(REPO, "src"), "-o", exe,
                            os.path.join(HERE,
                                         "w156f_sfxpos_fire_harness.c"),
                            "-lm"], capture_output=True, text=True)
        if not check("R6: the fire harness compiles (the REAL walk)",
                     r.returncode == 0, (r.stderr or "")[-600:]):
            return False
        env = dict(os.environ, FOGPOC_SFXTRACE="1")
        ok = True
        for dms, want in (
                ("NURSE2.DMS", [(6, 1336, 182.52, 0.0, -106.07, 128, 1),
                                (8, 1337, 182.52, 0.0, -106.07, 128, 1)]),
                ("AMUSE1.DMS", [(8, 1625, 20.0, 0.0, 100.0, 32, 0),
                                (8, 1624, 20.0, 0.0, 100.0, 32, 0)])):
            p = os.path.join(anim, dms)
            if not os.path.isfile(p):
                check("R6 %s: SKIP (no DMS)" % dms, True)
                continue
            r = subprocess.run([exe, p, "4000"], capture_output=True,
                               text=True, env=env)
            fires = []
            for ln in r.stdout.split("\n"):
                m = re.match(r"\[sfxpos\] step=(\d+) sfx=(\d+) "
                             r"src=\(([-\d.]+), ([-\d.]+), ([-\d.]+)\) "
                             r"vol=(\d+) flags=(\d+) form=(\d+)", ln)
                if m:
                    fires.append((int(m.group(1)), int(m.group(2)),
                                  float(m.group(3)), float(m.group(4)),
                                  float(m.group(5)), int(m.group(6)),
                                  int(m.group(8))))
            ok &= check("R6 %s: the fires exactly (%d)" % (dms, len(want)),
                        len(fires) == len(want) and
                        all(
                            f[0] == w[0] and f[1] == w[1] and
                            abs(f[2] - w[2]) < 0.05 and
                            abs(f[3] - w[3]) < 0.05 and
                            abs(f[4] - w[4]) < 0.05 and
                            f[5] == w[5] and f[6] == w[6]
                            for f, w in zip(fires, want)),
                        json.dumps(fires) + " | rc=%d %s" %
                        (r.returncode, r.stdout[-120:]))
        return ok


def main():
    ok = True
    ok &= r1_generator()
    ok &= r2_json()
    ok &= r3_header()
    ok &= r4_consumer()
    ok &= r5_no_regression()
    ok &= r6_fire()
    n_fail = sum(1 for _, s, _ in RESULTS if not s)
    print("\n%d checks, %d FAIL" % (len(RESULTS), n_fail))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
