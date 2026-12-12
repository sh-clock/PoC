#!/usr/bin/env python3
"""weather_gate_audit.py — the weather COMPILE-GATE audit (W95-C1b).

The codification of W95-R4's ad-hoc weather scan
(download/w95evidence/w95r4_remains/report.md, Area 4): every corpus GLB's
SH1X.env.particleCompile must equal the class DERIVED LIVE from the decomp's
own per-overlay compile-gate lists.

GROUND TRUTH — the decomp compile gates (parsed LIVE, never hardcoded):
  src/maps/common/particles/particle.c:64-73
    #define MAP_PARTICLE_HAS_SNOW  (14 overlays) / _HAS_RAIN (10 overlays)
  particle.c:75  #define MAP_USE_PARTICLES (HAS_SNOW || HAS_RAIN)
  particle.c:100 #if !MAP_USE_PARTICLES -> the barebones system: an overlay
    in NEITHER list compiles NO particle family, and NO particle ever
    spawns WHATEVER field_17 says. MAP0_S00 and MAP6_S00 are the two
    overlays in BOTH lists (the W93-E worklog's "MAP0_S00 the only overlay
    in both" was true only within the shipped-60 — the W95-R4 Area 4 note).

HISTORY (why this gate exists):
  - W76 (WORKLOG.md:6676-6696): the ripper started emitting
    SH1X.env.particleCompile in {"snow","rain","snow+rain","none"} verbatim
    from those lists (tools/ipd2gltf.py _particle_compile, wired at
    _room_env; the W93-E serving-model corrections — the alley
    THRF905/906 MAP0_S00 snow+rain boot-state, ER03FD->MAP7_S03,
    SU00FF->MAP1_S05 — at WORKLOG.md:9390-9393).
  - W88 (WORKLOG.md:8941-8952, "THE WEATHER GATE"): the rain-in-Nowhere bug
    — camtrack.html's boot sites applied raw env.field17, so ALL 15 Nowhere
    rooms (MAP7_S00/S01/S02, field_17=6 = the heavy-rain recipe,
    particleCompile "none" because those overlays compile NEITHER family)
    booted HEAVY RAIN INDOORS. Fixed by sh1xBootRecipeGated() +
    PARTICLE_SNOW/RAIN_OVERLAYS (tools/camtrack.html:2643-2668) and the
    engine's camdat env arm (src/sh1_main.c:4401-4411); verified "15/15
    boot 0". The engine parses the field at src/sh1_scene.c:1095-1109
    (bit1 snow / bit2 rain / "none" -> 0 / absent -> -1 = a pre-W76 GLB)
    and gates BOTH boot arms — the camdat env row AND the GLB room-original
    field_17 arm (src/sh1_main.c:4449-4458); the explicit --weather CLI
    stays raw (a deliberate user override).
  - W95-R4 (Area 4): a fresh ad-hoc re-derivation over the then-524-file
    corpus (glbs_all 432 + glbs_v33 60 + glbs_anim 28 + glbs 4): 0
    mismatches; file census none 146 / rain 110 / snow 245 / snow+rain 23;
    the shipped 61-room bundle: none 25 / rain 17 / snow 17 / snow+rain 2;
    the "15 shipped Nowhere rooms boot rain" claim re-verified EXACTLY
    (ER00FE, ER01FC, ER01FE, ER02FC [MAP7_S00/S02] + ERFCFC..ERFCFF,
    ERFDFD..ERFDFF, ERFEFD..ERFEFF, ERFFFF [MAP7_S01] — all "none" — plus
    ERFFFE added by W94-H = 16 in the bundle).
  - W95-C1: the corpus fold to 493/493 (glbs_all is now the SINGLE
    full-corpus dir; glbs_v33/glbs/glbs_anim kept as the shipped/CI views)
    — this gate re-targets that layout; the post-fold glbs_all census is
    reported by the run (the 524-file pre-fold union census reconciles:
    the 61 folded rooms were counted once more in their old dirs).

CHECKS (exit 0 = all PASS, exit 1 = any FAIL):
  W1  the decomp lists parse LIVE and match the documented shape (14 snow /
      10 rain / both-lists == {MAP0_S00, MAP6_S00}) — a decomp change FAILs
      loudly so the corpus emitter (ipd2gltf _PARTICLE_*_OVERLAYS) and the
      camtrack table get re-synced, never silently adopted
  W2  per-room, per-dir: expected(env.overlay) == env.particleCompile over
      glbs_all (the 493 post-fold full corpus) + glbs_v33 + glbs +
      glbs_anim — room-by-room, every mismatch enumerated, non-zero exit
  W3  the Nowhere special check (the W88 class): every audited room with an
      overlay in {MAP7_S00, MAP7_S01, MAP7_S02} AND field17 == 6 must be
      "none"; plus the documented 16-room shipped enumeration (the W95-R4
      15 + ERFFFE) verified present, Nowhere-bound, f17=6, "none"
  W4  cross-dir consistency: the same room name in multiple corpus dirs
      must carry the same compile class (a vintage drift would serve
      different weather from different players)

usage: python3 tools/tests/weather_gate_audit.py
           [--decomp /home/z/repos/silent-hill-decomp]
           [--corpus DIR:LABEL ...]   (default: the checkout's glbs_all/
            glbs_v33/ glbs/ glbs_anim/ — the four corpus dirs)
           [--json OUT]              (machine-readable room table + census)
"""
import argparse
import json
import os
import re
import struct
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_DECOMP = "/home/z/repos/silent-hill-decomp"
DEFAULT_CORPUS = [("glbs_all", "the full 493 corpus (post-W95-C1 fold)"),
                  ("glbs_v33", "the curated shipped set"),
                  ("glbs", "the CI set"),
                  ("glbs_anim", "the animtests subset")]

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print("%s  %s" % ("PASS" if ok else "FAIL", name))
    if not ok and detail:
        print("       — %s" % detail)
    return bool(ok)


# --------------------------------------------------------------------------
# 1. THE DECOMP COMPILE-GATE LISTS (parsed LIVE from particle.c:64-76)
# --------------------------------------------------------------------------
DECOMP_PARTICLE_C = os.path.join("src", "maps", "common", "particles",
                                 "particle.c")

# The documented census (W76/W88/W93-E/W95-R4 all quote it) — the drift
# guard: if the decomp changes the lists the audit must FAIL and say so,
# not silently adopt (the emitter + the camtrack table must be re-synced).
DOC_SNOW_COUNT = 14
DOC_RAIN_COUNT = 10
DOC_BOTH_LISTS = {"MAP0_S00", "MAP6_S00"}


def parse_particle_lists(decomp):
    """-> (snow set, rain set, use_gate present) from the ACTUAL source.

    Reads <decomp>/src/maps/common/particles/particle.c LIVE and extracts
    the defined(MAPN_SMM) symbols from the #define MAP_PARTICLE_HAS_SNOW /
    _HAS_RAIN macro bodies (line continuations included), exactly the
    particle.c:64-73 lists the engine compiles per overlay.
    """
    path = os.path.join(decomp, DECOMP_PARTICLE_C)
    if not os.path.isfile(path):
        sys.exit("FATAL: decomp particle.c not found: %s (use --decomp)" % path)
    text = open(path, "r", encoding="utf-8").read()

    def macro_syms(name):
        m = re.search(r"^#define\s+%s\b(.*?)\)\s*$" % name, text,
                      re.S | re.M)
        if not m:
            return None
        return set(re.findall(r"defined\((MAP\d+_S\d+)\)", m.group(1)))

    snow, rain = macro_syms("MAP_PARTICLE_HAS_SNOW"), \
        macro_syms("MAP_PARTICLE_HAS_RAIN")
    if snow is None or rain is None:
        sys.exit("FATAL: the MAP_PARTICLE_HAS_SNOW/_HAS_RAIN defines did "
                 "not parse from %s" % path)
    use = re.search(r"#define\s+MAP_USE_PARTICLES\b", text)
    return snow, rain, bool(use)


def expected_compile(overlay, snow, rain):
    """The class the engine compiles for the overlay (the ipd2gltf
    _particle_compile semantics, verbatim from the parsed lists)."""
    ov = (overlay or "").upper()
    cs, cr = ov in snow, ov in rain
    if cs and cr:
        return "snow+rain"
    return "snow" if cs else ("rain" if cr else "none")


# --------------------------------------------------------------------------
# 2. THE GLB READER (SH1X extras — the same fields the engine parses)
# --------------------------------------------------------------------------
def read_glb_json(path):
    with open(path, "rb") as fh:
        data = fh.read()
    magic, _ver, _total = struct.unpack("<III", data[:12])
    if magic != 0x46546C67:
        raise ValueError("not a GLB: %s" % path)
    jlen, _jtype = struct.unpack("<II", data[12:20])
    return json.loads(data[20:20 + jlen].decode("utf-8"))


def read_env(path):
    """-> the SH1X.env dict (scene form; whole-map node form as fallback —
    the same two forms corpus_coverage_audit.py reads)."""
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
# 3. THE AUDIT
# --------------------------------------------------------------------------
NOWHERE_OVERLAYS = {"MAP7_S00", "MAP7_S01", "MAP7_S02"}
# The documented shipped enumeration — W95-R4 Area 4: the 15 shipped-60
# rooms + ERFFFE (W94-H) = 16 bundled rooms that booted/boot rain indoors
# if the W88 gate breaks.
DOC_SHIPPED_NOWHERE = [
    "ER00FE", "ER01FC", "ER01FE", "ER02FC",             # MAP7_S00/S02
    "ERFCFC", "ERFCFD", "ERFCFE", "ERFCFF",             # MAP7_S01
    "ERFDFD", "ERFDFE", "ERFDFF",
    "ERFEFD", "ERFEFE", "ERFEFF", "ERFFFF",
    "ERFFFE",                                           # + W94-H (MAP7_S01)
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp", default=DEFAULT_DECOMP)
    ap.add_argument("--poc", default=REPO)
    ap.add_argument("--corpus", action="append", metavar="DIR:LABEL",
                    help="a corpus dir to audit (repeatable); defaults to "
                         "glbs_all, glbs_v33, glbs, glbs_anim")
    ap.add_argument("--json", help="write the machine table")
    args = ap.parse_args()

    if args.corpus:
        corpus = []
        for spec in args.corpus:
            d, _, label = spec.partition(":")
            corpus.append((d, label or d))
    else:
        corpus = DEFAULT_CORPUS

    print("== W1: the decomp compile-gate lists (parsed LIVE from %s) =="
          % os.path.join(args.decomp, DECOMP_PARTICLE_C))
    snow, rain, use_gate = parse_particle_lists(args.decomp)
    both = snow & rain
    print("  MAP_PARTICLE_HAS_SNOW  (%d): %s"
          % (len(snow), " ".join(sorted(snow))))
    print("  MAP_PARTICLE_HAS_RAIN  (%d): %s"
          % (len(rain), " ".join(sorted(rain))))
    print("  MAP_USE_PARTICLES gate present: %s; in BOTH lists: %s"
          % (use_gate, " ".join(sorted(both)) or "(none)"))
    check("W1a the snow list parses with the documented 14 overlays",
          len(snow) == DOC_SNOW_COUNT,
          "got %d (%s) — the decomp lists changed vs the W76/W88/W93-E/"
          "W95-R4 citation: re-sync the ipd2gltf _PARTICLE_*_OVERLAYS "
          "emitter + the camtrack PARTICLE_*_OVERLAYS table, then re-emit"
          % (len(snow), " ".join(sorted(snow))))
    check("W1b the rain list parses with the documented 10 overlays",
          len(rain) == DOC_RAIN_COUNT,
          "got %d (%s)" % (len(rain), " ".join(sorted(rain))))
    check("W1c both-lists == {MAP0_S00, MAP6_S00} (the two snow+rain "
          "overlays; the W93-E 'only MAP0_S00' phrase was shipped-set-only)",
          both == DOC_BOTH_LISTS, "got %s" % (" ".join(sorted(both))))
    check("W1d MAP_USE_PARTICLES (the union gate) present at "
          "particle.c:75", use_gate)

    print("")
    print("== W2: every GLB's env.particleCompile vs the decomp lists ==")
    rows = []            # the full room table (for --json)
    by_room = {}         # room -> first-seen row (W3/W4 read this)
    census = {}          # dir -> {class: count}
    w2_fail = 0
    for d, label in corpus:
        root = d if (os.path.isabs(d) or os.path.isdir(d)) \
            else os.path.join(args.poc, d)
        if not os.path.isdir(root):
            sys.exit("FATAL: corpus dir not found: %s (relative to %s)"
                     % (root, os.getcwd()))
        n, bad, env_missing = 0, [], []
        c = {}
        for f in sorted(os.listdir(root)):
            if not f.endswith(".glb"):
                continue
            n += 1
            room = f[:-4]
            e = read_env(os.path.join(root, f))
            if not e or "particleCompile" not in e or "overlay" not in e:
                env_missing.append(f)
                w2_fail += 1
                bad.append("%s: no SH1X.env.overlay/particleCompile" % f)
                continue
            exp = expected_compile(e.get("overlay"), snow, rain)
            got = e.get("particleCompile")
            c[got] = c.get(got, 0) + 1
            row = {"dir": d, "room": room, "overlay": e.get("overlay"),
                   "field17": e.get("field17"), "expected": exp,
                   "particleCompile": got, "ok": exp == got}
            rows.append(row)
            if room not in by_room:
                by_room[room] = row
            if exp != got:
                w2_fail += 1
                bad.append("%s (%s): expected %s, got %s"
                           % (room, e.get("overlay"), exp, got))
        census[d] = c
        summary = ", ".join("%s %d" % (k, c[k])
                            for k in ("none", "rain", "snow", "snow+rain")
                            if k in c)
        print("  %s [%s]: %d GLBs — %s" % (d, label, n, summary))
        if env_missing:
            print("  (no env: %s)" % ", ".join(env_missing))
        check("W2/%s: all %d rooms' env.particleCompile == the decomp "
              "compile class" % (d, n), not bad,
              "; ".join(bad[:10]) + (" (+%d more)" % (len(bad) - 10)
                                     if len(bad) > 10 else ""))

    print("")
    print("== W3: the Nowhere special check (the W88 'rain in Nowhere' "
          "class) ==")
    nw = [r for r in by_room.values() if r["overlay"] in NOWHERE_OVERLAYS]
    nw_f17 = [r for r in nw if r["field17"] == 6]
    nw_bad = [r for r in nw_f17 if r["particleCompile"] != "none"]
    print("  audited MAP7_S00/S01/S02 rooms: %d; with field17==6: %d "
          "(the class the W88 gate zeroes — all must be 'none')"
          % (len(nw), len(nw_f17)))
    if nw:
        print("  overlays: %s" % ", ".join(
            "%s=%d" % (o, sum(1 for r in nw if r["overlay"] == o))
            for o in sorted(NOWHERE_OVERLAYS)))
    check("W3a every MAP7_S00/S01/S02 + field17==6 room is 'none' "
          "(particle.c compiles neither family for those overlays)",
          not nw_bad,
          "; ".join("%s (%s): %s" % (r["room"], r["overlay"],
                                    r["particleCompile"])
                    for r in nw_bad[:10]))
    doc_bad = [room for room in DOC_SHIPPED_NOWHERE
               if not (room in by_room
                       and by_room[room]["overlay"] in NOWHERE_OVERLAYS
                       and by_room[room]["field17"] == 6
                       and by_room[room]["particleCompile"] == "none")]
    check("W3b the documented 16-room shipped set (the W95-R4 15 + ERFFFE) "
          "present + Nowhere-bound + f17=6 + 'none'",
          not doc_bad,
          "missing/wrong: %s" % " ".join(doc_bad))

    print("")
    print("== W4: cross-dir consistency (same room, same class) ==")
    w4_bad = []
    for r in rows:
        if by_room[r["room"]]["particleCompile"] != r["particleCompile"]:
            w4_bad.append("%s: %s in %s vs %s in %s"
                          % (r["room"], r["particleCompile"], r["dir"],
                             by_room[r["room"]]["particleCompile"],
                             by_room[r["room"]]["dir"]))
    check("W4 no room carries different compile classes across the "
          "corpus dirs", not w4_bad,
          "; ".join(w4_bad[:10]) + (" (+%d more)" % (len(w4_bad) - 10)
                                    if len(w4_bad) > 10 else ""))

    print("")
    print("== census (the actual numbers; W95-R4 measured the PRE-fold "
          "524-file union at none 146 / rain 110 / snow 245 / snow+rain 23; "
          "the shipped 61-room bundle at none 25 / rain 17 / snow 17 / "
          "snow+rain 2) ==")
    for d, label in corpus:
        c = census[d]
        print("  %-10s %4d files — none %d / rain %d / snow %d / "
              "snow+rain %d"
              % (d, sum(c.values()), c.get("none", 0), c.get("rain", 0),
                 c.get("snow", 0), c.get("snow+rain", 0)))
    total_mismatch = (w2_fail + len(nw_bad) + len(doc_bad) + len(w4_bad))
    print("  TOTAL: %d GLB files audited across %d dirs — %d mismatches"
          % (len(rows), len(corpus), total_mismatch))

    if args.json:
        json.dump({"checks": [{"name": n, "ok": ok, "detail": d}
                              for n, ok, d in RESULTS],
                   "census": census, "rooms": rows},
                  open(args.json, "w"), indent=1)

    failed = [r for r in RESULTS if not r[1]]
    print("\nWEATHER GATE AUDIT: %d checks, %d pass, %d fail"
          % (len(RESULTS), len(RESULTS) - len(failed), len(failed)))
    if failed:
        print("FAILURES:")
        for n, _ok, detail in failed:
            print("  - %s — %s" % (n, detail))
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
