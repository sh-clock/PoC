#!/usr/bin/env python3
"""W92-f Task 1 — the per-overlay weather compile gate, FULL-CORPUS proof.

W88 landed the gate (PoC ada16c6 + 706fd08): camtrack's three boot sites +
sh1xEnvDefaults go through sh1xBootRecipeGated() + the PARTICLE_*_OVERLAYS
tables, and the engine's camdat env arm (sh1_main.c, v13) is gated by the
loaded room's envParticleCompile. W88 verified 15/15 Nowhere rooms. THIS
audit extends the verification to the ENTIRE shipped corpus (glbs_v33 60 +
glbs_all 432 + the emission source table) by RE-DERIVING the expected state
from the DECOMP's own data:

  (1) the compile gate itself — particle.c:64-76:
        MAP_PARTICLE_HAS_SNOW  (14 overlays) / MAP_PARTICLE_HAS_RAIN (10).
      An overlay in NEITHER list compiles the barebones system
      (particle.c:100-103 `#if !MAP_USE_PARTICLES`) and NO particle ever
      spawns, whatever the boot recipe says.
  (2) the per-map particle family includes — every overlay's .c files
      `#include "../src/maps/common/particles/{fire,glass,acid,smoke,
      water,drool,ufo,particle}.c"` lines (the per-family compile table;
      the family matrix rides along for the W92-f Task 3 report).
  (3) the boot recipe — every overlay's header.c `field_16` / `field_17`,
      applied at every map load: load_screen.c:34-37
      GameBoot_WorldEnvInit -> particleEnviromentSet(field_17, field_16).

ASSERTIONS (the owner's rules, formalized):
  R1  every GLB's SH1X.env.particleCompile == the decomp-derived compile
      string for its overlay (snow / rain / snow+rain / none).
  R2  every GLB's SH1X.env.field17/field16 == the overlay's header.c
      values (primary OR a contested alternate — audit M1: 17 rooms share
      files across overlays with different field_16).
  R3  the GATED boot (the engine truth: family(field17) in compile ?
      field17 : 0) — the GLB's weather label must agree (0 none, 1 snow,
      2 snow+, 5 rain, 6 rain+). NO room whose overlay compiles neither
      family may boot a nonzero recipe. NO INDOOR ROOM BOOTS RAIN/SNOW
      unless the decomp compiles that family for its overlay (the
      compile gate is per-overlay — the ONLY "outdoor-appropriate" test
      the engine itself has).
  R4  the 15 Nowhere rooms (MAP7_S00/S01/S02 overlays) boot 0 particles
      (the W88 fix, re-verified on the corpus).
  R5  the gate TABLES themselves (camtrack.html PARTICLE_*_OVERLAYS,
      ipd2gltf.py _PARTICLE_*_OVERLAYS) == the decomp lists verbatim.
  R6  the emission source table tools/room_env_table.json (493 rooms)
      matches the decomp per room (overlay binding + field17/field16 +
      particleCompile + the gated weather label).

Usage:
  w92_weather_boot_audit.py [--decomp DIR] [--repo DIR] [--json OUT]
      [--glb-dir DIR ...] (default: glbs_v33 + glbs_all under --repo)

Exit 0 = every assertion holds on every room. Any FAIL prints the row
and the FAIL list, exit 1.
"""
import argparse
import glob
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

SNOW_RAIN_SRC = "src/maps/common/particles/particle.c"
HEADER_RE = re.compile(r"^\s*\.field_16\s*=\s*(-?\d+)\s*,\s*$", re.M)
HEADER_RE16 = re.compile(r"\.field_16\s*=\s*(-?\d+)")
HEADER_RE17 = re.compile(r"\.field_17\s*=\s*(-?\d+)")
INCLUDE_RE = re.compile(
    r'#include\s+"(?:\.\./)*src/maps/common/particles/(\w+)\.c"')

# the weather recipe labels (Particle_EnvironmentSet arg0; sh1_rain.c:125
# + the --weather CLI doc, sh1_main.c:1924: 0 none 1 snow 2 snow+ 5 rain
# 6 rain+; the family split is sh1xBootRecipeGated, camtrack.html:2652)
WEATHER_LABEL = {0: "none", 1: "snow", 2: "snow+", 3: "snow+",
                 4: "snow+", 5: "rain", 6: "rain+", 7: "rain+", 8: "rain+"}


# ---------------------------------------------------------------------------
# 1. THE DECOMP DERIVATION (never assumed — parsed from the decomp itself)
# ---------------------------------------------------------------------------
def derive_decomp(decomp):
    """-> {overlay: {field16, field17, compile, snow, rain, families:set}}"""
    maps = os.path.join(decomp, "src", "maps")
    if not os.path.isdir(maps):
        raise SystemExit(f"not a decomp checkout: {decomp}")

    # (1) the compile gate — particle.c:64-76 (the MAP_PARTICLE_HAS_* sets)
    pc = os.path.join(decomp, SNOW_RAIN_SRC)
    text = open(pc, encoding="utf-8").read()
    m = re.search(r"#define MAP_PARTICLE_HAS_SNOW[\\\s]*\((.*?)\)[\\\s]*\n"
                  r"\s*#define MAP_PARTICLE_HAS_RAIN[\\\s]*\((.*?)\)[\\\s]*\n"
                  r"\s*#define MAP_USE_PARTICLES", text, re.S)
    if not m:
        raise SystemExit("particle.c:64-76 shape changed — update the parse")
    def _overlays(body):
        return set(re.findall(r"defined\((MAP\d_S\d\d)\)", body))
    snow_set = _overlays(m.group(1))
    rain_set = _overlays(m.group(2))

    # (2) the per-map family includes (fire/glass/acid/smoke/water/drool/ufo
    #     + particle.c itself) — the per-overlay compile table
    family_inc = {}          # family -> {overlay}
    overlay_files = {}       # overlay -> [file, line] citations
    for ov_dir in sorted(os.listdir(maps)):
        if not ov_dir.startswith("map"):
            continue
        ov = ov_dir.upper()
        for fn in sorted(os.listdir(os.path.join(maps, ov_dir))):
            if not fn.endswith(".c"):
                continue
            p = os.path.join(maps, ov_dir, fn)
            for i, line in enumerate(open(p, encoding="utf-8"), 1):
                fm = INCLUDE_RE.search(line)
                if fm:
                    family_inc.setdefault(fm.group(1), set()).add(ov)
                    overlay_files.setdefault((ov, fm.group(1)), []).append(
                        f"src/maps/{ov_dir}/{fn}:{i}")

    # (3) the boot recipe — every overlay header.c field_16/field_17
    out = {}
    for ov_dir in sorted(os.listdir(maps)):
        if not ov_dir.startswith("map"):
            continue
        ov = ov_dir.upper()
        hp = os.path.join(maps, ov_dir, "header.c")
        if not os.path.isfile(hp):
            raise SystemExit(f"{ov}: no header.c — update the parse")
        ht = open(hp, encoding="utf-8").read()
        f16 = HEADER_RE16.search(ht)
        f17 = HEADER_RE17.search(ht)
        if not f16 or not f17:
            raise SystemExit(f"{ov}: header.c missing field_16/field_17")
        snow, rain = ov in snow_set, ov in rain_set
        compile_ = "snow+rain" if snow and rain else (
            "snow" if snow else ("rain" if rain else "none"))
        fams = set()
        for f in ("fire", "glass", "acid", "smoke", "water", "drool",
                  "ufo", "particle"):
            if ov in family_inc.get(f, ()):  # particle.c = every overlay
                fams.add(f)
        out[ov] = {
            "field16": int(f16.group(1)), "field17": int(f17.group(1)),
            "compile": compile_, "snow": snow, "rain": rain,
            "families": sorted(fams),
            "cite": [f"src/maps/{ov_dir}/header.c field_16/"
                     f"field_17"] + [
                c for (o, f), cs in overlay_files.items() if o == ov
                for c in cs if f != "particle"],
        }
    return out, family_inc, snow_set, rain_set


def gated_boot(field17, compile_):
    """sh1xBootRecipeGated (camtrack.html:2652-2668) / the sh1_main.c:4155+
    engine gate, verbatim: family(field17) must be compiled for the
    overlay or the in-game boot is recipe 0 (particle.c:64-76 — the
    barebones system spawns nothing)."""
    if 1 <= field17 <= 4:
        fam = "snow"
    elif 5 <= field17 <= 8:
        fam = "rain"
    else:
        return 0                      # recipe 0 / out of family range
    if compile_ == fam or compile_ == "snow+rain":
        return field17
    return 0


def weather_of(field17, compile_):
    return WEATHER_LABEL[gated_boot(field17, compile_)]


# ---------------------------------------------------------------------------
# 2. THE GLB READER (SH1X extras — the same fields the engine parses)
# ---------------------------------------------------------------------------
def read_glb_sh1x(path):
    with open(path, "rb") as fh:
        data = fh.read()
    magic, _v, _t = struct.unpack("<III", data[:12])
    if magic != 0x46546C67:
        raise ValueError(f"not a GLB: {path}")
    jlen, _jt = struct.unpack("<II", data[12:20])
    j = json.loads(data[20:20 + jlen].decode("utf-8"))
    sc0 = (j.get("scenes") or [{}])[0]
    sh = (sc0.get("extras") or {}).get("SH1X")
    if sh is None:
        for n in j.get("nodes", []):
            sh = (n.get("extras") or {}).get("SH1X")
            if sh is not None:
                return sh
    return sh


# ---------------------------------------------------------------------------
# 3. THE AUDIT
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(
        description="W92-f full-corpus weather compile gate audit")
    ap.add_argument("--decomp", default="/home/z/repos/decomp")
    ap.add_argument("--repo", default=os.path.join(HERE, "..", ".."))
    ap.add_argument("--glb-dir", action="append", default=None,
                    help="a GLB dir to audit (repeatable; default "
                         "glbs_v33 + glbs_all)")
    ap.add_argument("--json", default=None,
                    help="write the full table as JSON here")
    a = ap.parse_args()
    repo = os.path.abspath(a.repo)

    decomp, family_inc, snow_set, rain_set = derive_decomp(a.decomp)

    # ---- R5: the gate tables themselves == the decomp lists -----------
    fails = []
    def fail(rule, room, msg):
        fails.append((rule, room, msg))
        print(f"FAIL {rule} {room}: {msg}")

    cam = os.path.join(repo, "tools", "camtrack.html")
    ipd = os.path.join(repo, "tools", "ipd2gltf.py")
    for path, tag, sfx in ((cam, "camtrack.html", "const"),
                           (ipd, "ipd2gltf.py", "_")):
        t = open(path, encoding="utf-8").read()
        for kind, ref in (("SNOW", snow_set), ("RAIN", rain_set)):
            pat = (r"PARTICLE_" + kind + r"_OVERLAYS\s*=\s*new Set\(\["
                   if sfx == "const" else
                   r"_PARTICLE_" + kind + r"_OVERLAYS\s*=\s*\{")
            m = re.search(pat + r"(.*?)" + (r"\]\)" if sfx == "const"
                                             else r"\}"), t, re.S)
            if not m:
                fail("R5", tag, f"{kind} table not found")
                continue
            got = set(re.findall(r"(MAP\d_S\d\d)", m.group(1)))
            if got != ref:
                fail("R5", tag,
                     f"PARTICLE_{kind}_OVERLAYS {sorted(got ^ ref)} != "
                     f"particle.c decomp {sorted(ref)}")

    # ---- the corpus dirs ----------------------------------------------
    dirs = a.glb_dir or [os.path.join(repo, "glbs_v33"),
                         os.path.join(repo, "glbs_all")]
    rows = []
    n_rooms = 0
    for d in dirs:
        for path in sorted(glob.glob(os.path.join(d, "*.glb"))):
            room = os.path.splitext(os.path.basename(path))[0]
            sh = read_glb_sh1x(path)
            env = (sh or {}).get("env")
            if env is None:
                fail("R0", room, f"{d}: no SH1X.env block")
                continue
            n_rooms += 1
            ov = env.get("overlay")
            d17 = decomp.get(ov)
            if d17 is None:
                fail("R1", room, f"unknown overlay {ov}")
                continue
            # R1 compile parity
            if env.get("particleCompile") != d17["compile"]:
                fail("R1", room,
                     f"particleCompile {env.get('particleCompile')} != "
                     f"decomp {d17['compile']} for {ov}")
            # R2 the verbatim boot recipe (primary or contested alternate)
            alt_ok = any(al.get("field16") == env.get("field16") and
                         al.get("overlay") == ov
                         for al in env.get("envAlternates", []))
            if env.get("field17") != d17["field17"]:
                fail("R2", room,
                     f"field17 {env.get('field17')} != header.c "
                     f"{d17['field17']} for {ov}")
            if env.get("field16") != d17["field16"] and not alt_ok:
                fail("R2", room,
                     f"field16 {env.get('field16')} != header.c "
                     f"{d17['field16']} for {ov} (no matching alternate)")
            # R3 the gated boot — the engine truth + the weather label
            boot = gated_boot(env.get("field17", 0),
                              env.get("particleCompile", "none"))
            decomp_boot = gated_boot(d17["field17"], d17["compile"])
            label = WEATHER_LABEL[boot]
            if env.get("weather") != label:
                fail("R3", room,
                     f"weather '{env.get('weather')}' != gated label "
                     f"'{label}' (field17={env.get('field17')}, compile="
                     f"{env.get('particleCompile')})")
            if boot != decomp_boot:
                fail("R3", room,
                     f"gated boot {boot} != decomp gated boot {decomp_boot}")
            # R3b the owner's NO-RAIN/SNOW-INDOORS rule: an Interior room
            # may only boot a family the decomp COMPILES for its overlay
            # (the per-overlay compile gate is the engine's own rule —
            # particle.c:64-76; there is no per-room weather logic).
            interior = "Interior" in (env.get("mapFlags") or "")
            if interior and boot != 0:
                fam = "snow" if boot <= 4 else "rain"
                if d17["compile"] not in (fam, "snow+rain"):
                    fail("R3", room,
                         f"INDOOR room boots {fam} but {ov} compiles "
                         f"{d17['compile']}")
            # R4 the Nowhere rooms (W88) — 0 particles at boot
            if ov in ("MAP7_S00", "MAP7_S01", "MAP7_S02") and boot != 0:
                fail("R4", room,
                     f"Nowhere room boots {boot} (overlay {ov})")
            rows.append({
                "room": room, "dir": os.path.basename(d), "overlay": ov,
                "field16": env.get("field16"), "field17": env.get("field17"),
                "compile": env.get("particleCompile"),
                "weather": env.get("weather"), "boot": boot,
                "decompBoot": decomp_boot, "interior": interior,
            })

    # ---- R6: the emission source table (493 rooms) --------------------
    ret_path = os.path.join(repo, "tools", "room_env_table.json")
    if os.path.isfile(ret_path):
        tab = json.load(open(ret_path, encoding="utf-8"))
        for room, e in sorted(tab.items()):
            ov = e.get("overlay")
            d17 = decomp.get(ov)
            if d17 is None:
                fail("R6", room, f"unknown overlay {ov}")
                continue
            if e.get("particleCompile") != d17["compile"]:
                fail("R6", room, f"table compile {e.get('particleCompile')}"
                                 f" != decomp {d17['compile']}")
            if e.get("field17") != d17["field17"]:
                fail("R6", room, f"table field17 {e.get('field17')} != "
                                 f"header.c {d17['field17']}")
            gated = weather_of(e.get("field17", 0),
                              e.get("particleCompile", "none"))
            if e.get("weather") != gated:
                fail("R6", room, f"table weather {e.get('weather')} != "
                                 f"gated {gated}")
    else:
        fail("R6", "tools/room_env_table.json", "not found")

    # ---- the report -----------------------------------------------------
    print(f"\n=== W92-f weather boot audit — {n_rooms} GLB rooms "
          f"({', '.join(os.path.basename(d) for d in dirs)}) + the 493-row "
          f"emission table ===")
    booted = [r for r in rows if r["boot"] != 0]
    print(f"rooms booting particles: {len(booted)} "
          f"({sum(1 for r in booted if r['boot'] in (1,2,3,4))} snow, "
          f"{sum(1 for r in booted if r['boot'] in (5,6,7,8))} rain); "
          f"boot 0: {sum(1 for r in rows if r['boot'] == 0)}")
    for r in sorted(rows, key=lambda x: (x["overlay"], x["room"])):
        if r["boot"] != 0:
            print(f"  {r['room']:<8} {r['dir']:<9} {r['overlay']:<9} "
                  f"f16={r['field16']} f17={r['field17']} "
                  f"compile={r['compile']:<9} boot={r['boot']} "
                  f"({WEATHER_LABEL[r['boot']]})"
                  f"{' [interior]' if r['interior'] else ''}")
    nw = [r for r in rows
          if r["overlay"] in ("MAP7_S00", "MAP7_S01", "MAP7_S02")]
    print(f"Nowhere MAP7_S00/S01/S02 rooms: {len(nw)}, all boot 0: "
          f"{all(r['boot'] == 0 for r in nw)}")

    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump({
                "decomp": {k: {kk: vv for kk, vv in v.items() if kk != "cite"}
                           for k, v in decomp.items()},
                "familyIncludes": {f: sorted(v) for f, v in family_inc.items()},
                "rows": rows, "fails": fails,
            }, fh, indent=1, sort_keys=True)
        print(f"[json] {a.json}")

    if fails:
        print(f"\n=== FAIL: {len(fails)} ===")
        for rule, room, msg in fails:
            print(f"  {rule} {room}: {msg}")
        sys.exit(1)
    print("\nALL PASS — every corpus room boots exactly the decomp's own "
          "gated recipe; the gate tables match particle.c:64-76 verbatim.")
    sys.exit(0)


if __name__ == "__main__":
    main()
