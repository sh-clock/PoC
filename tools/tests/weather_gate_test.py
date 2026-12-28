#!/usr/bin/env python3
"""weather_gate_test.py — the W117 PER-ROOM weather boot gate.

The owner's demanded content addition (the m31 WeatherFx task): a gate over
the test layout that proves THE WEATHER COMPILE GATE — the boot weather is
the ROOM's own map-overlay data, gated by the decomp's per-overlay particle
compilation, with NO RAIN INDOORS.

THE LAW (verbatim, parsed LIVE in this gate — never hardcoded):
  1. src/maps/common/particles/particle.c:64-76 — the per-overlay weather
     COMPILE gate:
       #define MAP_PARTICLE_HAS_SNOW ... (14 overlays)
       #define MAP_PARTICLE_HAS_RAIN ... (10 overlays)
       #define MAP_USE_PARTICLES (HAS_SNOW || HAS_RAIN)
     particle.c:100  #if !MAP_USE_PARTICLES -> the BAREBONES system
     (particle.c:102-146): an overlay in NEITHER list compiles NO particle
     family — NO particle ever spawns WHATEVER field_17 says.
  2. src/bodyprog/game_boot/load_screen.c:33-37  GameBoot_WorldEnvInit ->
     g_MapOverlayHdr.particleEnviromentSet(g_MapOverlayHdr.field_17,
     g_MapOverlayHdr.field_16) — the boot recipe is the map overlay
     header's own fields (called at every map load, game_boot.c:287).
  3. particle.c:3733-3807 Particle_EnvironmentSet — the recipe semantics:
     0 none / 1 snow light / 2 snow heavy / 5 rain light / 6 rain heavy
     (var_s1 = the particle TYPE 0/1/2, var_s0 = the intensity bit).
  => THE BOOT LAW the player must implement: recipe = field_17 IF its
     particle family is compiled for the overlay, ELSE 0. The 15+1 shipped
     Nowhere rooms (MAP7_S00/S01/S02, field_17=6 = the heavy-rain recipe,
     compile "none") boot Particle_EnvironmentSet(0) — NO weather
     particles indoors, whatever the raw field says (the W88 law).
     The rooms that DO boot rain: the rain-compiled overlays with
     field_17 in {5,6} — MAP5_S00 (DR*, 5), MAP6_S03 (DRU*, 5),
     MAP4_S02/S03 (SPU*, 6), MAP6_S00 (RSU*, 6, snow+rain-compiled).

CHECKS (exit 0 = all PASS):
  W1  the decomp compile-gate lists parse LIVE: 14 snow / 10 rain /
      both == {MAP0_S00, MAP6_S00}, MAP_USE_PARTICLES present.
  W2  per staged test room: the GLB's SH1X.env (overlay / field16 /
      field17 / particleCompile) == the decomp overlay header parsed LIVE
      (src/maps/mapN_sMM/header.c .field_16/.field_17) and the compile
      class derived from the LIVE lists — the ripper emission is FAITHFUL.
  W3  per staged test room: the derived boot recipe (the player's law
      above) == the documented expectation: THRF9FD (the outdoor street)
      -> 2 SNOW-HEAVY; SU0203 (school) -> 0; ER04FD (Nowhere, INDOOR) ->
      0 NO RAIN; DR01FE (sewer) -> 5 RAIN.
  W4  the player boot itself: run the binary per staged room and read the
      "[weather] boot Particle_EnvironmentSet(N)" census line; N == W3.
  W5  the un-staged Nowhere class, DATA-level (the GLBs are not local):
      the documented 16 shipped rooms (the W95-R4 15 + ERFFFE) + ER04FD —
      each's overlay (from the repo's own EXTRAS data table,
      tools/room_env_table.json) is a MAP7_S00/S01/S02 header with
      field_17 == 6 (verified against the decomp headers LIVE for 2 of
      them) in NEITHER compile list -> boot recipe 0. NO RAIN INDOORS.
  W6  the decomp-derived RAIN rooms, DATA-level: >= 2 rooms that DO boot
      rain by the same law (a DR sewer MAP5_S00 field_17=5 -> 5; an RSU
      room MAP6_S00 field_17=6 -> 6; an SPU room MAP4_S02 field_17=6 -> 6;
      a DRU room MAP6_S03 field_17=5 -> 5), derived from the decomp
      headers + the LIVE compile lists.
  W7  the full-corpus data census: every room in tools/room_env_table.json
      (493 rooms): the table's weather class == the class derived LIVE
      from the decomp (overlay -> header field_17 + compile lists):
      none / snow / snow+ / rain / rain+ and the compile-gate zeroes.

usage: python3 tools/tests/weather_gate_test.py
           [--decomp DIR]      (default /home/z/my-project/repos/decomp,
                                fallback /home/z/repos/silent-hill-decomp)
           [--rooms DIR]       (default /home/z/my-project/riptest/e2e)
           [--bin BIN]         (default $FOGPOC_BIN, ./fog_poc,
                                /tmp/wfx/fog_poc)
           [--table FILE]      (default tools/room_env_table.json)
"""
import argparse
import json
import os
import re
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
DECOMP_CANDIDATES = ["/home/z/my-project/repos/decomp",
                     "/home/z/repos/silent-hill-decomp"]
DEFAULT_ROOMS = "/home/z/my-project/riptest/e2e"

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print("%s  %s" % ("PASS" if ok else "FAIL", name))
    if not ok and detail:
        print("       — %s" % detail)
    return bool(ok)


# --------------------------------------------------------------------------
# 1. THE DECOMP LAW — parsed LIVE
# --------------------------------------------------------------------------
PARTICLE_C = os.path.join("src", "maps", "common", "particles", "particle.c")


def parse_compile_lists(decomp):
    """-> (snow set, rain set, use_gate) from particle.c:64-76 LIVE."""
    path = os.path.join(decomp, PARTICLE_C)
    if not os.path.isfile(path):
        sys.exit("FATAL: decomp particle.c not found: %s (use --decomp)" % path)
    text = open(path, encoding="utf-8").read()

    def macro_syms(name):
        m = re.search(r"^#define\s+%s\b(.*?)\)\s*$" % name, text, re.S | re.M)
        if not m:
            return None
        return set(re.findall(r"defined\((MAP\d+_S\d+)\)", m.group(1)))

    snow = macro_syms("MAP_PARTICLE_HAS_SNOW")
    rain = macro_syms("MAP_PARTICLE_HAS_RAIN")
    if snow is None or rain is None:
        sys.exit("FATAL: MAP_PARTICLE_HAS_SNOW/_HAS_RAIN did not parse")
    use = re.search(r"#define\s+MAP_USE_PARTICLES\b", text)
    return snow, rain, bool(use)


def overlay_header_fields(decomp, overlay):
    """-> (field_16, field_17) parsed LIVE from the overlay's header.c
    (the boot call's own arguments, load_screen.c:36)."""
    mo = re.match(r"(MAP(\d+)_S(\d+))", overlay or "")
    if not mo:
        return None
    path = os.path.join(decomp, "src", "maps", mo.group(1).lower(),
                        "header.c")
    if not os.path.isfile(path):
        return None
    text = open(path, encoding="utf-8").read()

    def f(n):
        m = re.search(r"\.%s\s*=\s*(\d+)" % n, text)
        return int(m.group(1)) if m else None
    return (f("field_16"), f("field_17"))


def compile_bits(overlay, snow, rain):
    """The player's sh1_scene.c:1148-1161 encoding: bit1 snow, bit2 rain."""
    ov = (overlay or "").upper()
    return (1 if ov in snow else 0) | (2 if ov in rain else 0)


def boot_recipe(field17, cbits):
    """THE BOOT LAW (sh1_main.c's W76 gate == load_screen.c:36 + the
    particle.c:64-76 compile gate): field_17 if its family is compiled for
    the overlay, else 0."""
    fam = 1 if 1 <= field17 <= 4 else (2 if 5 <= field17 <= 8 else 0)
    if fam == 0 or not (cbits & fam):
        return 0
    return field17


def weather_class(field17, cbits):
    """The table's weather string, derived from the same law (the
    ripper's room_env_table 'weather' semantics: + = the heavy recipe)."""
    r = boot_recipe(field17, cbits)
    if r == 0:
        return "none"
    if r in (1,):
        return "snow"
    if r == 2:
        return "snow+"
    if r == 5:
        return "rain"
    if r == 6:
        return "rain+"
    return "none"          # the unshipped inert recipes 3/4/7/8


# --------------------------------------------------------------------------
# 2. THE GLB READER (the same SH1X.env fields the player parses)
# --------------------------------------------------------------------------
def read_glb_json(path):
    data = open(path, "rb").read()
    magic, _ver, _total = struct.unpack("<III", data[:12])
    if magic != 0x46546C67:
        raise ValueError("not a GLB: %s" % path)
    jlen, _jtype = struct.unpack("<II", data[12:20])
    return json.loads(data[20:20 + jlen].decode("utf-8"))


def read_env(path):
    j = read_glb_json(path)
    sc0 = (j.get("scenes") or [{}])[0]
    sh = ((sc0.get("extras") or {}).get("SH1X"))
    if sh is None:
        for n in j.get("nodes", []):
            sh = ((n.get("extras") or {}).get("SH1X"))
            if sh is not None:
                break
    return (sh or {}).get("env")


# --------------------------------------------------------------------------
# 3. THE PLAYER BOOT (the census line)
# --------------------------------------------------------------------------
def player_boot_recipe(bin_path, glb, camdat):
    """-> the N the player logged at boot (the census line), or None."""
    cmd = [bin_path, "--glb", glb]
    if camdat and os.path.isfile(camdat):
        cmd += ["--camdat", camdat]
        cwd = None
    else:
        cwd = os.path.dirname(os.path.abspath(camdat or glb))
    try:
        out = subprocess.run(cmd + ["--shot", "t=0,file=/dev/null"],
                             capture_output=True, text=True, timeout=180,
                             cwd=cwd).stdout
    except Exception as e:
        return None, "the binary run failed: %s" % e
    m = re.search(r"\[weather\] boot Particle_EnvironmentSet\((-?\d+)\)", out)
    return (int(m.group(1)) if m else None), out


# --------------------------------------------------------------------------
# 4. THE GATE
# --------------------------------------------------------------------------
# the documented staged-room expectations (the task's own law, derived at
# W3 from the LIVE decomp — these are the ASSERTIONS, not the source):
STAGED = [
    # room      overlay   f16 f17  compile-class  boot-recipe  note
    ("THRF9FD", "MAP2_S00", 1, 2, "snow",         2,   "the outdoor street boots SNOW-HEAVY (MAP2_S00 header.c:63-64 field_16=1/field_17=2 — the W93-E serving of the town after the radio pickup, map0_s01/map_events.c:68-78; map0_s00's own header.c:50-51 carries the same (1,2))"),
    ("SU0203",  "MAP1_S02", 2, 0, "rain",         0,   "the alt-school interior: field_17=0 (map1_s02/header.c:56-57) -> NONE"),
    ("ER04FD",  "MAP7_S01", 2, 6, "none",         0,   "the INDOOR Nowhere room: field_17=6 (map7_s01/header.c:82-83) but MAP7_S01 compiles NEITHER family (particle.c:64-73) -> 0. NO RAIN INDOORS"),
    ("DR01FE",  "MAP5_S00", 2, 5, "rain",         5,   "the sewer boots RAIN (map5_s00/header.c field_17=5, MAP5_S00 in the rain list, particle.c:72)"),
]

# the documented 16 shipped Nowhere rooms with the rain RECIPE in their raw
# field_17 (the W95-R4 enumeration — the class the W88 gate zeroes):
DOC_NOWHERE = [
    "ER00FE", "ER01FC", "ER01FE", "ER02FC",             # MAP7_S00/S02
    "ERFCFC", "ERFCFD", "ERFCFE", "ERFCFF",             # MAP7_S01
    "ERFDFD", "ERFDFE", "ERFDFF",
    "ERFEFD", "ERFEFE", "ERFEFF", "ERFFFF",
    "ERFFFE",                                           # + W94-H (MAP7_S01)
]
# the decomp-derived RAIN-booting rooms (the families that DO fire):
DOC_RAIN = [
    ("DR0100", "MAP5_S00", 5, "the real sewer (field_17=5, rain list)"),
    ("RSUFB00", "MAP6_S00", 6, "the alt-resort (field_17=6, snow+rain) -> 6"),
    ("SPU0100", "MAP4_S02", 6, "the alt-central-town (field_17=6, rain)"),
    ("DRU0100", "MAP6_S03", 5, "the alt-sewer (field_17=5, rain)"),
]


def find_decomp(arg):
    if arg:
        return arg
    for c in DECOMP_CANDIDATES:
        if os.path.isdir(os.path.join(c, "src", "maps")):
            return c
    return DECOMP_CANDIDATES[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp", default=None)
    ap.add_argument("--rooms", default=DEFAULT_ROOMS)
    ap.add_argument("--bin", dest="binp", default=None)
    ap.add_argument("--table",
                    default=os.path.join(REPO, "tools", "room_env_table.json"))
    args = ap.parse_args()
    decomp = find_decomp(args.decomp)
    binp = (args.binp or os.environ.get("FOGPOC_BIN")
            or (os.path.join(REPO, "fog_poc")
                if os.path.isfile(os.path.join(REPO, "fog_poc")) else None)
            or "/tmp/wfx/fog_poc")

    print("== W1: the decomp compile gate (parsed LIVE from %s) =="
          % os.path.join(decomp, PARTICLE_C))
    snow, rain, use_gate = parse_compile_lists(decomp)
    both = snow & rain
    print("  MAP_PARTICLE_HAS_SNOW  (%d): %s" % (len(snow), " ".join(sorted(snow))))
    print("  MAP_PARTICLE_HAS_RAIN  (%d): %s" % (len(rain), " ".join(sorted(rain))))
    print("  in BOTH lists: %s" % (" ".join(sorted(both)) or "(none)"))
    check("W1a the snow list carries the documented 14 overlays "
          "(particle.c:64-68)", len(snow) == 14,
          "got %d (%s)" % (len(snow), " ".join(sorted(snow))))
    check("W1b the rain list carries the documented 10 overlays "
          "(particle.c:70-73)", len(rain) == 10,
          "got %d (%s)" % (len(rain), " ".join(sorted(rain))))
    check("W1c both-lists == {MAP0_S00, MAP6_S00} (particle.c:71/75)",
          both == {"MAP0_S00", "MAP6_S00"}, "got %s" % " ".join(sorted(both)))
    check("W1d MAP_USE_PARTICLES (the union gate) present at "
          "particle.c:75", use_gate)

    print("")
    print("== W2/W3: the staged test rooms — the GLB EXTRAs vs the decomp ==")
    rooms_dir = args.rooms
    for room, ov_exp, f16_exp, f17_exp, pc_exp, rec_exp, note in STAGED:
        glb = os.path.join(rooms_dir, room + ".glb")
        if not os.path.isfile(glb):
            check("W2/%s: the room GLB is staged" % room, False, glb)
            continue
        env = read_env(glb) or {}
        hf = overlay_header_fields(decomp, env.get("overlay") or ov_exp)
        # W2: the ripper emission is faithful to the decomp header
        check("W2/%s: GLB env {field16=%s, field17=%s, overlay=%s} == the "
              "decomp header %s {field16=%s, field17=%s} (load_screen.c:36)"
              % (room, env.get("field16"), env.get("field17"),
                 env.get("overlay"), env.get("overlay") or ov_exp,
                 hf and hf[0], hf and hf[1]),
              env.get("overlay") == ov_exp
              and env.get("field16") == f16_exp and env.get("field17") == f17_exp
              and hf == (f16_exp, f17_exp),
              "GLB says {%s, %s, %s}; the decomp header says %s"
              % (env.get("overlay"), env.get("field16"), env.get("field17"), hf))
        # W2b: the compile class == the LIVE decomp lists
        cbits = compile_bits(env.get("overlay"), snow, rain)
        exp_class = ("snow+rain" if cbits == 3 else
                     ("snow" if cbits & 1 else ("rain" if cbits & 2 else "none")))
        check("W2b/%s: GLB env.particleCompile '%s' == the decomp compile "
              "class '%s' (particle.c:64-73)" % (room, env.get("particleCompile"),
                                                 exp_class),
              env.get("particleCompile") == exp_class,
              "GLB %s vs expected %s" % (env.get("particleCompile"), exp_class))
        # W3: the derived boot recipe
        rec = boot_recipe(env.get("field17", -1), cbits)
        check("W3/%s: the derived boot recipe Particle_EnvironmentSet(%d) == "
              "%d — %s" % (room, rec, rec_exp, note),
              rec == rec_exp,
              "derived %d (field17=%s, compile bits %d); expected %d"
              % (rec, env.get("field17"), cbits, rec_exp))

    print("")
    print("== W4: the player boot census (binary %s) ==" % binp)
    if not os.path.isfile(binp):
        check("W4: the player binary exists", False, binp)
    else:
        camdat = os.path.join(rooms_dir, "camdat.json")
        for room, _ov, _f16, _f17, _pc, rec_exp, _note in STAGED:
            glb = os.path.join(rooms_dir, room + ".glb")
            if not os.path.isfile(glb):
                continue
            got, raw = player_boot_recipe(binp, glb, camdat)
            check("W4/%s: the player boots Particle_EnvironmentSet(%d)"
                  % (room, rec_exp), got == rec_exp,
                  "the census line says %r (full boot output:\n%s)"
                  % (got, (raw or "")[:1200]))

    print("")
    print("== W5: the un-staged Nowhere class — the data-level gate ==")
    table = {}
    if os.path.isfile(args.table):
        table = json.load(open(args.table))
    if not table:
        check("W5: the repo EXTRAS data table is readable", False, args.table)
    else:
        # two of the 15 spot-verified against the decomp headers LIVE
        spot = {"ER01FC": "MAP7_S00", "ERFCFC": "MAP7_S01"}
        for room, ov in spot.items():
            hf = overlay_header_fields(decomp, ov)
            check("W5a/%s: the decomp %s header has field_17 == 6 (the raw "
                  "heavy-rain recipe; parsed LIVE)" % (room, ov),
                  hf is not None and hf[1] == 6, "header says %s" % (hf,))
        bad = []
        for room in DOC_NOWHERE + ["ER04FD"]:
            e = table.get(room)
            if not e:
                bad.append("%s: not in the data table" % room)
                continue
            cbit = compile_bits(e.get("overlay"), snow, rain)
            if e.get("overlay") not in ("MAP7_S00", "MAP7_S01", "MAP7_S02") \
                    or e.get("field17") != 6:
                bad.append("%s: overlay=%s field17=%s (not the documented "
                           "class)" % (room, e.get("overlay"), e.get("field17")))
            elif cbit != 0:
                bad.append("%s: compile bits %d — expected NEITHER family"
                           % (room, cbit))
            elif boot_recipe(e.get("field17", -1), cbit) != 0:
                bad.append("%s: derived a non-zero recipe" % room)
        check("W5b: the %d documented Nowhere rain-recipe rooms (the 15 "
              "shipped + ERFFFE + ER04FD) ALL boot 0 — NO RAIN INDOORS "
              "(particle.c:64-76 zeroes the uncompiled family)"
              % len(DOC_NOWHERE + ["ER04FD"]), not bad, "; ".join(bad[:6]))

    print("")
    print("== W6: the decomp-derived RAIN rooms — the data-level gate ==")
    if not table:
        check("W6: the repo EXTRAS data table is readable", False, args.table)
    else:
        bad = []
        for room, ov_exp, f17_exp, note in DOC_RAIN:
            hf = overlay_header_fields(decomp, ov_exp)
            cbit = compile_bits(ov_exp, snow, rain)
            rec = boot_recipe(f17_exp, cbit)
            e = table.get(room, {})
            ok = (hf is not None and hf[1] == f17_exp and rec != 0
                  and e.get("overlay") == ov_exp
                  and boot_recipe(e.get("field17", -1),
                                  compile_bits(e.get("overlay"), snow, rain))
                  == rec)
            if not ok:
                bad.append("%s: header %s, table %s" % (room, hf, e))
            else:
                print("    %s (%s): field_17=%d, compiled -> "
                      "Particle_EnvironmentSet(%d) — %s"
                      % (room, ov_exp, f17_exp, rec, note))
        check("W6: >=2 decomp-derived RAIN rooms boot their rain by the "
              "same law (the DR/DRU sewers, the RSU/SPU heavy rooms)",
              not bad and len(DOC_RAIN) >= 2, "; ".join(bad[:4]))

    print("")
    print("== W7: the full-corpus data census (the table vs the decomp) ==")
    if not table:
        check("W7: the repo EXTRAS data table is readable", False, args.table)
    else:
        hdr_cache = {}
        bad, census = [], {}
        for room, e in sorted(table.items()):
            ov = e.get("overlay")
            if ov not in hdr_cache:
                hdr_cache[ov] = overlay_header_fields(decomp, ov)
            hf = hdr_cache[ov]
            if hf is None or hf[1] is None:
                bad.append("%s: the %s header did not parse" % (room, ov))
                continue
            if hf[1] != e.get("field17"):
                bad.append("%s (%s): table field17=%s vs the decomp header %s"
                           % (room, ov, e.get("field17"), hf[1]))
                continue
            cbit = compile_bits(ov, snow, rain)
            exp = weather_class(hf[1], cbit)
            census[exp] = census.get(exp, 0) + 1
            if e.get("weather") != exp:
                bad.append("%s (%s): table weather '%s' vs the decomp law '%s'"
                           % (room, ov, e.get("weather"), exp))
        print("    derived census: %s" % " ".join(
            "%s %d" % (k, census[k]) for k in ("none", "snow", "snow+",
                                               "rain", "rain+")
            if k in census))
        check("W7: all %d rooms' weather class == the decomp law "
              "(field_17 + the compile gate), %d mismatches"
              % (len(table), len(bad)), not bad, "; ".join(bad[:8]))

    print("")
    failed = [r for r in RESULTS if not r[1]]
    print("WEATHER GATE TEST: %d checks, %d pass, %d fail"
          % (len(RESULTS), len(RESULTS) - len(failed), len(failed)))
    if failed:
        print("FAILURES:")
        for n, _ok, d in failed:
            print("  - %s — %s" % (n, d))
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
