#!/usr/bin/env python3
"""worldobj_delta_census.py — W130: the 18-uncatalogued-WorldObjects claim,
re-derived programmatically from the decomp vs the PoC's emission catalogs.

THE CLAIM (the W127-era audit list, the WORKLOG line "18 named WorldObjects
are uncatalogued"): the decomp's per-room object spawn tables (the
WorldObject_Init / WorldObject_PoseInit / WorldObject_PlacementInit /
WorldObject_PosePositionInit / WorldObject_ModelNameSet /
WorldObjects_CommonAdd macro sites — every one is a static s_WorldObject
pose + model-name binding, maps/common/shared.h:151-215) cover more objects
than the PoC's emitted set. This census settles it record by record:

  1. THE DECOMP SIDE: every spawn-table site in src/maps/<overlay>/*.c
     parsed (name literal, resolved g_CommonWorldObjectNames[] /
     WorldObject_CommonModelName() forms, pos/rot floats, file:line).
  2. THE POC SIDE: the emission catalogs — tools/ipd2gltf.py's
     _PROP_ANIMS (the animated WorldObjects) + _STATIC_WORLD_OBJECTS (the
     positioned scenery) — ast-parsed from the frozen producer (read-only;
     the W130 constraint: the producers are mid-CI-run, emission changes
     ship as ready diffs only).
  3. THE DELTA: decomp sites with no matching catalog row (overlay, name,
     the WorldObjects_Add Q8 pos grid), each CLASSIFIED against the
     decomp's own add sites + the catalog's documented exclusion classes:
       carried           — a matching row exists (name [+ Q8 pos] exact)
       dead-data         — the global is never WorldObjects_Add'ed (the
                           documented exclusion class: ROT_POL2, MOV1_HID
                           @map7_s02, BLOOD_HI g_WorldObject_Blood1)
       reachable-carried — only the REACHABLE pose branch is carried (the
                           in-game visible state: ISU_HIDE's cutscene-warp
                           pose, the DR doors' post-479 branch)
       cutscene-swap     — a ModelNameSet model swap inside a cutscene
                           state machine (the STONE2_H/STONE3_H ouroboros
                           swaps — DMS-domain, documented in the rows' src)
       MISSING-engine-fresh — a pose reachable at ENGINE-FRESH state with
                           no row (the genuine gaps: SILVER_H's pre-puzzle
                           pose, the 6 DR levitating doors' pre-479 poses).

THE GATE: the census must re-derive the exact expected residual (the
tracked JSON). Any new uncatalogued object, any classification drift, or a
regression of the 18 claim set fails the gate.

usage: python3 tools/tests/worldobj_delta_census.py [--decomp DIR] [--repo DIR]
       (defaults: $SH1_DECOMP or ../silent-hill-decomp; the parent of tools/)
exit:  0 all PASS (the census is the tracked evidence), 1 any FAIL
"""
import argparse
import ast
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# g_CommonWorldObjectNames (decomp src/bodyprog/events/data.c:52-60);
# WorldObject_CommonModelName(id) = g_CommonWorldObjectNames[id + 2]
# (include/maps/common/shared.h).
COMMON_NAMES = {1: "PAD_NEAR", 2: "AIDKIT_N", 3: "DRINK_NE",
                4: "AMPULE_N", 5: "BULLET_N", 6: "SHELL_NE", 7: "SHOT_NEA"}
PICKUP_IDS = {
    "CommonPickupItemId_FirstAidKit": 0, "CommonPickupItemId_HealthDrink": 1,
    "CommonPickupItemId_Ampoule": 2, "CommonPickupItemId_HandgunBullets": 3,
    "CommonPickupItemId_RifleShells": 4, "CommonPickupItemId_ShotgunShells": 5,
}

# The W127-era audit's 18 (the WORKLOG "18 named WorldObjects are
# uncatalogued" list — the map0_s01 opening-cutscene set, the map7_s03
# baby/nu, and the "animated-vs-static catalog confusion" set the §5
# re-audit already falsified; every member verified against the catalogs
# below). (name, decomp file:line of the binding, expected status:
# "carried" = a catalog row exists in _PROP_ANIMS/_STATIC_WORLD_OBJECTS;
# "dead-data" = the global is never WorldObjects_Add'ed — the W93-G
# verdict "the claimed 18 uncatalogued = 0 TODAY ... 3 dead-data globals"
# (17 carried + ROT_POL2 dead-data; the WORKLOG's map7_s02 MOV1_HID and
# map3_s03 BLOOD_HI dead-data globals sit OUTSIDE the 18-claim list).)
CLAIMED_18 = [
    ("IN1_HIDE",  "map0_s01_events.c:947",  "carried"),
    ("IN_BLD1_",  "map0_s01_events.c:946",  "carried"),
    ("BRK_BLD1",  "map0_s01_events.c:948",  "carried"),
    ("BRK_GLS1",  "map0_s01_events.c:949",  "carried"),
    ("BRK_GLS2",  "map0_s01_events.c:950",  "carried"),
    ("OUT1_HID",  "map0_s01_events.c:951",  "carried"),
    ("OUT_BLD_",  "map0_s01_events.c:952",  "carried"),
    ("NU_HIDE",   "map7_s03_3.c:8153",      "carried"),
    ("BABY_HID",  "map7_s03_3.c:8154",      "carried"),
    ("CUBE9_HI",  "map4_s01_2.c",           "carried"),
    ("KIDN04_H",  "map4_s02.c",             "carried"),
    ("KIDN05_H",  "map4_s05.c",             "carried"),
    ("06LBAG_H",  "map4_s01_2.c",           "carried"),
    ("COVER_HI",  "map7_s02_2.c",           "carried"),
    ("MOV1_HID",  "map4_s01_2.c:1300",      "carried"),
    ("SFLAU_HI",  "map6_s04_2.c:2757",      "carried"),
    ("ROT_POL2",  "map6_s04_2.c:3432",      "dead-data"),
    ("STONE3_H",  "map7_s01_2.c:2148",      "carried"),
]

# The expected residual of the SITE-LEVEL census (the decomp Init/
# PlacementInit/PosePositionInit sites with no matching Q8-pos catalog
# row), classified. Any drift (a new uncatalogued object, a
# classification change) fails the gate. Every row hand-verified against
# the decomp (the add sites' flag gates) and the catalogs.
EXPECTED_RESIDUAL = {
    # name -> (overlay, file:line, classification)
    "SILVER_H": ("MAP1_S01", "map1_s01.c:1048",
                 "MISSING-engine-fresh (the pre-puzzle Init pose "
                 "(-99,-2.68,23.73) rot (0,0,0), the !PianoPuzzleSolved "
                 "branch :1047-1049; the catalog carries only the "
                 "post-puzzle rest pose (-98.8,0,22.8) :1050-1052 as the "
                 "silverDrop _PROP_ANIMS row — ungated. The add: chunk "
                 "(-3,0) while !PickupSilverMedallion=70 (:1111-1113) — "
                 "the pre-puzzle pose IS the engine-fresh draw)"),
    "BLOOD_HI": ("MAP3_S03", "map3_s03.c:912",
                 "dead-data (g_WorldObject_Blood1 — the ONLY reference "
                 "in the whole decomp is this Init; never "
                 "WorldObjects_Add'ed. The catalog's BLOOD_HI row is the "
                 "LIVE g_WorldObject_Blood2 PlacementInit (:913) — the "
                 "(-141.7,-0.05,60.2) pose, flag 250 gated — carried)"),
    "ISU_HIDE": ("MAP4_S04", "map4_s04_2.c:678",
                 "reachable-carried (the PlacementInit pose (57.8,0,0) is "
                 "pre-cutscene — the add gate Get(337)&&!Get(338) "
                 "(:691-697) blocks it engine-fresh; the carried row is "
                 "the cutscene-warp pose (57.8,0,141) with the vz steps "
                 "(:337/:369/:393) — the only state a player ever sees)"),
    "MOV1_HID": ("MAP7_S02", "map7_s02_2.c:3471",
                 "dead-data (g_WorldObject_Mov1 — the ONLY reference in "
                 "map7_s02 is this PlacementInit; zero add sites. The "
                 "map4_s01 MOV1_HID pair IS carried (both "
                 "D_800D7FF0/D_800D8020 rows))"),
    "DR1L_HID": ("MAP7_S01", "map7_s01_2.c:2187",
                 "MISSING-engine-fresh (the pre-479 pose (-20.9,0,-20.9), "
                 "the else branch :2186-2192 — the FIRST Nowhere visit; "
                 "the catalog carries only the post-479 (-100.9,0,-60.9) "
                 "slideDoor rows (:2178-2183). Adds: cells (-1,-1)+(-3,-2) "
                 ":2445-2451, ungated by 479 — the PRE-479 pose is the "
                 "engine-fresh draw)"),
    "DR1R_HID": ("MAP7_S01", "map7_s01_2.c:2188",
                 "MISSING-engine-fresh (see DR1L_HID)"),
    "DR3L_HID": ("MAP7_S01", "map7_s01_2.c:2189",
                 "MISSING-engine-fresh (see DR1L_HID)"),
    "DR3R_HID": ("MAP7_S01", "map7_s01_2.c:2190",
                 "MISSING-engine-fresh (see DR1L_HID)"),
    "DR2L_HID": ("MAP7_S01", "map7_s01_2.c:2191",
                 "MISSING-engine-fresh (see DR1L_HID)"),
    "DR2R_HID": ("MAP7_S01", "map7_s01_2.c:2192",
                 "MISSING-engine-fresh (see DR1L_HID)"),
}


# The ENGINE consumption path per catalog driver (the 18-claim types'
# bindings — the driver strings the rows carry -> the engine's own law,
# every citation in this repo's src/ + the decomp):
#   static      — sh1x_anims_draw_apply's posed-node hold (sh1_scene.c
#                 :1773 driver 23: the authored item matrix carries the
#                 WorldObject_Init pose — the WorldObjects_Add law it
#                 mirrors: draw.c:477-486 posQ12>>4/Q8, rotX/Z Q10)
#   cutscene    — driver 7 (sh1_scene.c:1772, the idle default — the
#                 DMS/chara domain drives the pose: the W117 ADOOR law
#                 sh1_render.c sh1x_anims_draw_apply, map7_s01_2.c:555-560)
#   slideDoor   — driver 16 (sh1_scene.c:1765: the doorRattle/slide law)
#   spinRng     — driver 0 (sh1_scene.c:1749: the rng spin — FAN_HIDE law,
#                 map6_s04_2.c)
DRIVER_ENGINE_PATH = {
    "static":   "driver 23 (sh1_scene.c:1773) — the posed-node hold at the "
                "WorldObject_Init pose; drawn by the item walk",
    "cutscene": "driver 7 (sh1_scene.c:1772) — the idle default; the pose "
                "is the DMS/chara domain (the W117 ADOOR inline law, "
                "sh1_render.c sh1x_anims_draw_apply)",
    "slideDoor": "driver 16 (sh1_scene.c:1765) — the slide/rattle door law",
    "spinRng":   "driver 0 (sh1_scene.c:1749) — the rng spin law",
    "tag-manifest": "the attach class (ipd2gltf _STATIC_WORLD_OBJECTS "
                "attach — the PlmIndex ladder import)",
}


def wo_q8_pos(m):
    """ipd2gltf._wo_q8_pos — the WorldObjects_Add Q8 grid (>>4 floor)."""
    raw = int(m * 4096.0)          # Q12 trunc-toward-0
    return (raw >> 4 << 4) / 4096.0


def parse_decomp_sites(decomp):
    """Every spawn-table macro site: file, line, overlay, kind, var, name,
    pos, rot. The name may be a literal, g_CommonWorldObjectNames[i] or
    WorldObject_CommonModelName(PickupId) — resolved."""
    F = lambda s: float(s[:-1] if s.endswith("f") else s)
    name_alt = (r'"(?:[^"]+)"|g_CommonWorldObjectNames\[\d\]'
                r'|WorldObject_CommonModelName\(CommonPickupItemId_\w+\)')
    num = r'(-?[\d.]+f?|\d+)'
    pats = [
        # WorldObject_Init(objPose, NAME, posX, posY, posZ, rotX, rotY,
        # rotZ) — shared.h:458: SIX numeric args (pos 3 + rot 3). The
        # prior W130 draft joined SEVEN num groups -> ZERO Init sites
        # parsed (every WorldObject_Init line failed the match): the
        # whole richest spawn-table class (SILVER_H's two branches, the
        # Nowhere DR-door Inits, ...) was invisible to the census.
        ("Init", re.compile(
            r'WorldObject_Init\s*\(\s*([^,]+),\s*(' + name_alt + r'),\s*'
            + r"\s*,\s*".join([num] * 6) + r'\s*\)')),
        ("PlacementInit", re.compile(
            r'WorldObject_PlacementInit\s*\(\s*([^,]+),\s*(' + name_alt + r'),\s*'
            + r"\s*,\s*".join([num] * 3) + r'\s*\)')),
        ("PosePositionInit", re.compile(
            r'WorldObject_PosePositionInit\s*\(\s*([^,]+),\s*(' + name_alt + r'),\s*'
            + r"\s*,\s*".join([num] * 3) + r'\s*\)')),
        ("PoseInit", re.compile(
            r'WorldObject_PoseInit\s*\(\s*([^,]+),\s*'
            + r"\s*,\s*".join([num] * 6) + r'\s*\)')),
        ("ModelNameSet", re.compile(
            r'WorldObject_ModelNameSet\s*\(\s*([^,]+),\s*(' + name_alt + r')\s*\)')),
        ("CommonAdd", re.compile(
            r'WorldObjects_CommonAdd\s*\(\s*(CommonPickupItemId_\w+),\s*(\w+)\s*\)')),
    ]
    def resolve(tok):
        m = re.match(r'"([^"]+)"', tok)
        if m: return m.group(1)
        m = re.match(r'g_CommonWorldObjectNames\[(\d)\]', tok)
        if m: return COMMON_NAMES.get(int(m.group(1)))
        m = re.match(r'WorldObject_CommonModelName\((CommonPickupItemId_\w+)\)', tok)
        if m: return COMMON_NAMES[2 + PICKUP_IDS[m.group(1)]]
        return None
    sites = []
    mapsdir = os.path.join(decomp, "src", "maps")
    for root, _dirs, files in os.walk(mapsdir):
        for fn in sorted(files):
            if not fn.endswith(".c"):
                continue
            path = os.path.join(root, fn)
            overlay = os.path.basename(os.path.dirname(path)).upper()
            rel = os.path.relpath(path, decomp)
            for i, line in enumerate(open(path, encoding="utf-8",
                                         errors="replace"), 1):
                for kind, pat in pats:
                    m = pat.search(line)
                    if not m:
                        continue
                    if kind == "CommonAdd":
                        sites.append(dict(kind=kind, overlay=overlay, file=rel,
                                          line=i, var=m.group(2),
                                          name=COMMON_NAMES[2 + PICKUP_IDS[m.group(1)]]))
                        continue
                    g = m.groups()
                    name = resolve(g[1]) if kind != "PoseInit" else None
                    if kind in ("Init",):
                        pos, rot = [F(g[k]) for k in (2, 3, 4)], [F(g[k]) for k in (5, 6, 7)]
                    elif kind in ("PlacementInit", "PosePositionInit"):
                        pos, rot = [F(g[k]) for k in (2, 3, 4)], [0.0, 0.0, 0.0]
                    elif kind == "PoseInit":
                        pos, rot = [F(g[k]) for k in (1, 2, 3)], [F(g[k]) for k in (4, 5, 6)]
                    else:
                        pos, rot = None, None
                    sites.append(dict(kind=kind, overlay=overlay, file=rel,
                                      line=i, var=g[0].strip(), name=name,
                                      pos=pos, rot=rot))
    return sites


def parse_poc_catalogs(repo):
    """The emission catalogs: _PROP_ANIMS + _STATIC_WORLD_OBJECTS from
    tools/ipd2gltf.py via ast (the producer is frozen — read-only)."""
    src = os.path.join(repo, "tools", "ipd2gltf.py")
    tree = ast.parse(open(src, encoding="utf-8").read())
    rows = []
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in ("_PROP_ANIMS", "_STATIC_WORLD_OBJECTS")):
            for k, v in zip(node.value.keys, node.value.values):
                for e in v.elts:
                    row = {}
                    for dk, dv in zip(e.keys, e.values):
                        try:
                            row[dk.value] = ast.literal_eval(dv)
                        except Exception:
                            row[dk.value] = None
                    rows.append((node.targets[0].id, k.value.upper(), row))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp",
                    default=os.environ.get("SH1_DECOMP",
                              os.path.join(os.path.dirname(ROOT), "silent-hill-decomp")))
    ap.add_argument("--repo", default=ROOT)
    ap.add_argument("--evidence", default=os.path.join(
        ROOT, "evidence", "w130_worldobj_delta_census.json"))
    a = ap.parse_args()
    if not os.path.isdir(a.decomp):
        raise SystemExit(f"census: no decomp at {a.decomp} (--decomp)")
    sites = parse_decomp_sites(a.decomp)
    rows = parse_poc_catalogs(a.repo)
    poc = {}
    for _cat, ov, r in rows:
        poc.setdefault((ov, r.get("object")), []).append(r)

    # ---- A. the 18-object claim set (17 carried + 1 dead-data) --------
    fails = 0
    def gate(name, ok, detail=""):
        nonlocal fails
        print(("PASS  " if ok else "FAIL  ") + name + ((" — " + detail) if detail else ""))
        if not ok:
            fails += 1
    print("=" * 72)
    print("W130 WORLDOBJECT DELTA CENSUS (the 18-claim + the site-level residual)")
    print("=" * 72)
    claim_rows = []
    for name, cite, expect in CLAIMED_18:
        rows_for = [r for k, v in poc.items() if k[1] == name
                    for r in v]
        n_rows = len(rows_for)
        drivers = {}
        for r in rows_for:
            d = r.get("driver") or r.get("attach") or "?"
            drivers[d] = DRIVER_ENGINE_PATH.get(
                d, "the engine path (see sh1_scene.c:1749-1773)")
        carried = n_rows > 0
        ok = (carried if expect == "carried" else not carried)
        claim_rows.append(dict(name=name, decompCite=cite, status=expect,
                               catalogRows=n_rows, drivers=drivers))
        gate(f"the 18-claim: {name} [{expect}] ({cite})", ok,
             f"{n_rows} catalog rows" if ok else
             f"{n_rows} catalog rows (expected {expect})")
    gate("the 18-claim verdict: 0 uncatalogued — 17 carried + 1 dead-data",
         sum(1 for r in claim_rows if r["status"] == "carried"
             and r["catalogRows"] > 0) == 17 and
         sum(1 for r in claim_rows if r["status"] == "dead-data"
             and r["catalogRows"] == 0) == 1)

    # ---- A2. the dead-data member's zero-add proof (the decomp grep) ----
    # ROT_POL2 = g_WorldObject3 in map6_s04: no WorldObjects_Add site.
    m6 = os.path.join(a.decomp, "src", "maps", "map6_s04")
    adds = 0
    for fn in os.listdir(m6):
        if fn.endswith(".c"):
            txt = open(os.path.join(m6, fn), encoding="utf-8",
                       errors="replace").read()
            adds += len(re.findall(r"WorldObjects_Add\s*\(\s*&g_WorldObject3\b",
                                   txt))
    gate("ROT_POL2 dead-data: zero WorldObjects_Add sites for "
         "g_WorldObject3 in map6_s04", adds == 0, f"{adds} add sites")

    # ---- B. the site-level delta (Init/Placement/PosePosition: name+pos) --
    residual = {}
    for s in sites:
        if s["kind"] not in ("Init", "PlacementInit", "PosePositionInit"):
            continue
        rows_for = poc.get((s["overlay"], s["name"]))
        if not rows_for:
            residual.setdefault((s["overlay"], s["name"]),
                               dict(overlay=s["overlay"], name=s["name"],
                                    file=s["file"], line=s["line"], pos=s["pos"],
                                    why="no-row"))
            continue
        if not any(isinstance(r.get("pos"), list) and
                   [wo_q8_pos(v) for v in r["pos"]] ==
                   [wo_q8_pos(v) for v in s["pos"]] for r in rows_for):
            residual.setdefault((s["overlay"], s["name"]),
                                dict(overlay=s["overlay"], name=s["name"],
                                     file=s["file"], line=s["line"], pos=s["pos"],
                                     why="pos-mismatch"))
    # ---- C. the ModelNameSet-only sites (cutscene/DMS-pose objects) ----
    # The tracked swap-tier: the ouroboros cutscene's ModelNameSet swaps on
    # g_WorldObject_Stone0 — STONE2_H @ map7_s01_2.c:1478 (case 11) and
    # STONE3_H @ map7_s02_2.c:2639 (the map7_s02 twin) have NO own rows
    # (the DMS-domain pose the carried twin rows document: MAP7_S01
    # carries STONE1_H/STONE3_H, MAP7_S02 carries STONE2_H) + ROT_POL2
    # (dead-data). A gap beyond this set = a new uncatalogued object.
    mns_gaps = set()
    for s in sites:
        if s["kind"] in ("ModelNameSet", "CommonAdd"):
            if (s["overlay"], s["name"]) not in poc:
                mns_gaps.add((s["overlay"], s["name"],
                              f"{os.path.basename(s['file'])}:{s['line']}"))
    TRACKED_MNS_GAPS = {("MAP6_S04", "ROT_POL2"),
                        ("MAP7_S01", "STONE2_H"), ("MAP7_S02", "STONE3_H")}
    got = {(g[0], g[1]) for g in mns_gaps}
    gate("the ModelNameSet-only gaps are exactly the tracked swap tier "
         f"({sorted(TRACKED_MNS_GAPS)})", got == TRACKED_MNS_GAPS,
         f"extra={sorted(got - TRACKED_MNS_GAPS)} "
         f"missing={sorted(TRACKED_MNS_GAPS - got)}")

    # merge the expected classifications
    residual_exp = {k: v for k, v in EXPECTED_RESIDUAL.items()}
    res_out = {}
    for key, info in residual.items():
        name = key[1]
        exp = residual_exp.get(name)
        if exp and exp[0] == key[0]:
            info["classification"] = exp[2]
            info["expected"] = True
        else:
            info["classification"] = "UNCLASSIFIED — a NEW uncatalogued object"
            info["expected"] = False
        res_out[name] = info
    gate("the site-level residual is exactly the tracked set "
         f"({len(EXPECTED_RESIDUAL)} rows)", len(residual) == len(EXPECTED_RESIDUAL)
         and all(r.get("expected") for r in res_out.values()),
         f"residual={sorted(res_out)}")
    unexp = [n for n, r in res_out.items() if not r.get("expected")]
    gate("no NEW uncatalogued object", not unexp, str(unexp))

    # ---- D. the census totals + the evidence file ----
    from collections import Counter
    kinds = Counter(s["kind"] for s in sites)
    ev = dict(
        schema="w130-worldobj-delta-census-1",
        src=dict(
            decomp=str(a.decomp),
            law="the per-room object spawn tables: WorldObject_Init / "
                "WorldObject_PoseInit / WorldObject_PlacementInit / "
                "WorldObject_PosePositionInit (include/maps/common/shared.h:"
                "448-486: Init 6 numeric args, PlacementInit/"
                "PosePositionInit 3, PoseInit 6 no-name), "
                "WorldObject_ModelNameSet + WorldObjects_CommonAdd; the "
                "emission catalogs tools/ipd2gltf.py _PROP_ANIMS (the animated "
                "set) + _STATIC_WORLD_OBJECTS (the scenery set)",
            sitesTotal=len(sites), sitesByKind=dict(kinds),
            catalogRows=len(rows)),
        claim18=[dict(name=r["name"], decompCite=r["decompCite"],
                      status=r["status"], catalogRows=r["catalogRows"],
                      drivers=r["drivers"])
                 for r in claim_rows],
        residual=[dict(name=n, overlay=r["overlay"],
                       decompCite=f"{os.path.basename(r['file'])}:{r['line']}",
                       pos=r["pos"], classification=r["classification"])
                  for n, r in sorted(res_out.items())],
        modelNameSetGaps=[dict(overlay=o, name=n, cite=c)
                          for o, n, c in sorted(mns_gaps)],
        emissionPatch=[  # the ready diff payloads (NOT applied — W130 freeze)
            dict(name="SILVER_H", overlay="MAP1_S01",
                 row=dict(object="SILVER_H", pos=[-99.0, -2.68, 23.73],
                         rot0=[0.0, 0.0, 0.0], driver="static",
                         chunkGate=[-3, 0],
                         eventGate=70, eventGatePolarity="clear",
                         eventGate2=75, eventGate2Polarity="clear",
                         src="map1_s01.c:1047-1049 (the !PianoPuzzleSolved "
                             "Init), :1111-1113 (the chunk (-3,0) add while "
                             "!M1S01_PickupSilverMedallion=70 — the draw "
                             "gate)"),
                 also="the existing silverDrop rest-pose row (_PROP_ANIMS) "
                      "gains eventGate=70 clear + eventGate2=75 set (the "
                      "post-puzzle branch :1050-1052; drawn while !70)"),
            dict(name="DR doors (6)", overlay="MAP7_S01",
                 row=dict(object="DR{1,2,3}{L,R}_HID", pos=[-20.9, 0.0, -20.9],
                          rot0=[0, 0, 0], driver="static",
                          chunkCells=[[-1, -1], [-3, -2]], eventGate=479,
                          eventGatePolarity="clear",
                          src="map7_s01_2.c:2186-2192 (the pre-479 else-branch "
                               "Inits — the FIRST Nowhere visit), :2445-2451 "
                               "(the add cells, ungated by 479)"),
                 also="the 6 existing post-479 slideDoor rows gain eventGate="
                      "479 polarity set (the if-branch :2178-2183)"),
        ],
    )
    with open(a.evidence, "w", encoding="utf-8") as f:
        json.dump(ev, f, indent=1, sort_keys=True)
    print(f"\nevidence: {os.path.relpath(a.evidence, a.repo)} "
          f"({len(claim_rows)} claim rows, {len(res_out)} residual, "
          f"{len(ev['emissionPatch'])} patch payloads)")
    if fails:
        print(f"\n{fails} FAIL(s)")
        return 1
    print("\nALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
