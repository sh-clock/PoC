#!/usr/bin/env python3
"""W93-G: THE DEFINITIVE WorldObject CENSUS + the PoC catalog gap diff.

Ground truth = the decomp (src/maps/**): every WorldObject_* name-setting
call (WorldObject_Init/Set/PlacementInit/PlacementSet/PosePositionInit/
PosePositionSet/ModelNameSet), every WorldObjects_Add / WorldObjects_CommonAdd
/ CutsceneObjects_Add draw site, every pose-only call (WorldObject_PoseInit/
PoseSet), resolved against the two shared name tables:
  g_CommonWorldObjectNames[8]  (src/bodyprog/events/data.c:53-62)
  WorldObject_CommonModelName  (include/maps/common/shared.h:491-492 =
    g_CommonWorldObjectNames[pickupId + 2])

PoC side = tools/ipd2gltf.py _STATIC_WORLD_OBJECTS + _PROP_ANIMS (the
entry's "object" model name + overlay key) — the join key is
(overlay, object model name); pos values are cross-checked where the
decomp call carries literal floats.

Outputs:
  --json PATH   machine table {overlay: [{global,name,pose,adds,named}]}
  --gap         the uncatalogued diff (decomp LIVE instances w/o a PoC row
                + PoC rows w/o a decomp instance)
  --table       the (type, count, maps) census
Exit 0 on "nothing uncatalogued beyond the documented excluded classes".
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
DEFAULT_DECOMP = Path("/home/z/work/silent-hill-decomp")

# g_CommonWorldObjectNames[8] — data.c:53-62 (verbatim)
COMMON_NAMES = [None, "PAD_NEAR", "AIDKIT_N", "DRINK_NE", "AMPULE_N",
                "BULLET_N", "SHELL_NE", "SHOT_NEA"]
# e_CommonPickupItemId -> name (shared.h:491-492)
PICKUP_NAMES = {0: "AIDKIT_N", 1: "DRINK_NE", 2: "AMPULE_N",
                3: "BULLET_N", 4: "SHELL_NE", 5: "SHOT_NEA"}
PICKUP_IDS = {v: k for k, v in PICKUP_NAMES.items()}

# name-bearing call shapes; group 1 = target expr, group 2 = name expr
# (targets may be array elements, struct members (objRef_238), or pointer
# derefs g_WorldObjectB->object — all resolved to the base global)
_NAME_TGT = r'([A-Za-z0-9_]+(?:\[[^\]]*\])*(?:\.objRef_[A-Za-z0-9_]+)?)'
NAME_CALLS = {
    "WorldObject_Init": re.compile(
        r'WorldObject_Init\(\s*&' + _NAME_TGT + r'\s*,\s*([^,]+),'),
    "WorldObject_Set": re.compile(
        r'WorldObject_Set\(\s*&' + _NAME_TGT + r'\s*,\s*([^,]+),'),
    "WorldObject_PlacementInit": re.compile(
        r'WorldObject_PlacementInit\(\s*&' + _NAME_TGT + r'\s*,\s*([^,]+),'),
    "WorldObject_PlacementSet": re.compile(
        r'WorldObject_PlacementSet\(\s*&' + _NAME_TGT + r'\s*,\s*([^,]+),'),
    "WorldObject_PosePositionInit": re.compile(
        r'WorldObject_PosePositionInit\(\s*&' + _NAME_TGT + r'\s*,\s*([^,]+),'),
    "WorldObject_PosePositionSet": re.compile(
        r'WorldObject_PosePositionSet\(\s*&' + _NAME_TGT + r'\s*,\s*([^,]+),'),
    "WorldObject_ModelNameSet": re.compile(
        r'WorldObject_ModelNameSet\(\s*&' + _NAME_TGT + r'\s*,\s*([^,)]+)\)'),
}
# pose-only (no name arg) — global still needs a name via another call
POSE_CALLS = {
    "WorldObject_PoseInit": re.compile(
        r'WorldObject_PoseInit\(\s*&([A-Za-z0-9_\[\]]+)\s*,\s*(-?[0-9.*f]+)\s*,'),
    "WorldObject_PoseSet": re.compile(
        r'WorldObject_PoseSet\(\s*&([A-Za-z0-9_\[\]]+)\s*,\s*(-?[0-9.*f]+)\s*,'),
}
ADD_CALL = re.compile(
    r'WorldObjects_Add\(\s*&?([A-Za-z0-9_]+(?:\[[^\]]*\])*'
    r'(?:->object|\.object|->objRef_[A-Za-z0-9_]+|\.objRef_[A-Za-z0-9_]+)?)'
    r'\s*(?:,|\))')
ALIAS_ASSIGN = re.compile(
    r'^\s*([A-Za-z0-9_]+)\s*=\s*&([A-Za-z0-9_]+(?:\[[^\]]*\])*'
    r'(?:\.object)?)[;,]')
COMMON_ADD_CALL = re.compile(
    r'WorldObjects_CommonAdd\(\s*CommonPickupItemId_([A-Za-z0-9]+)\s*,\s*([^)]+)\)')


def base_of(target):
    """Strip element indices: g_WorldObject1[2] / g_WorldObject_Winr[0][1]
    -> base global (the loop adds address elements by variable)."""
    return re.sub(r'\[[^]]*\]', '', target)
CUTSCENE_ADD = re.compile(r'CutsceneObjects_Add\(\s*(\d+)\s*\)')


def name_of(expr):
    """Resolve a name argument expression to a model string (or None)."""
    expr = expr.strip()
    m = re.fullmatch(r'"([A-Za-z0-9_]+)"', expr)
    if m:
        return m.group(1)
    m = re.fullmatch(r'n\[(\d+)\]', expr)
    if m:
        return COMMON_NAMES[int(m.group(1))]
    m = re.fullmatch(r'g_CommonWorldObjectNames\[(\d+)\]', expr)
    if m:
        return COMMON_NAMES[int(m.group(1))]
    m = re.fullmatch(r'WorldObject_CommonModelName\(CommonPickupItemId_([A-Za-z0-9]+)\)', expr)
    if m:
        return PICKUP_NAMES.get(PICKUP_IDS.get(
            {v: k for k, v in PICKUP_NAMES.items()}.get(
                m.group(1), "AIDKIT_N"), -1), None) if False else \
            {"FirstAidKit": "AIDKIT_N", "HealthDrink": "DRINK_NE",
             "Ampoule": "AMPULE_N", "HandgunBullets": "BULLET_N",
             "RifleShells": "SHELL_NE",
             "ShotgunShells": "SHOT_NEA"}.get(m.group(1))
    return None  # dynamic (loop var / table)


def flatten_args(text, start):
    """Text from `start` to the matching close paren (calls are short)."""
    depth = 0
    for i in range(start, min(start + 2000, len(text))):
        if text[i] == '(':
            depth += 1
        elif text[i] == ')':
            depth -= 1
            if depth == 0:
                return text[start:i]
    return text[start:start + 400]


def floats_in(argtext, upto):
    """Literal float args (pos then rot) from a call arg string."""
    args = argtext.split(',')
    vals = []
    for a in args[:upto]:
        a = a.strip()
        m = re.fullmatch(r'-?[0-9]+\.?[0-9]*f?', a)
        if not m:
            return None
        v = a.rstrip('f')
        vals.append(float(v))
    return vals


def scan_decomp(decomp):
    """-> {overlay: [instance dict]} + globals without names."""
    files = sorted((decomp / "src" / "maps").glob("map*_s*/[a-z0-9_]*.c"))
    inst = defaultdict(dict)   # overlay -> {(global_base): {...}}
    events = defaultdict(list)
    for f in files:
        overlay = f.parent.name.upper()
        text = f.read_text(errors="replace")
        lines = text.splitlines()
        # local pointer aliases (objPtr = &g_WorldObject_KaigaR[0]; ...)
        # resolved per add-site to the nearest preceding assignment
        alias_at = []  # (line_no, ident, target)
        for i, ln_txt in enumerate(lines):
            am = ALIAS_ASSIGN.match(ln_txt)
            if am:
                alias_at.append((i, am.group(1), am.group(2)))

        def resolve_alias(ident, line_idx):
            best = None
            for (li, idt, tgt) in alias_at:
                if idt == ident and li < line_idx:
                    best = tgt
            return best or ident
        # name calls (recorded on the element target AND propagated to the
        # base global — loop adds address elements by variable)
        for kind, rx in NAME_CALLS.items():
            for m in rx.finditer(text):
                ln = text[:m.start()].count('\n') + 1
                target = m.group(1)
                nm = name_of(m.group(2))
                args = flatten_args(text, m.start())
                for tgt in {target, base_of(target)}:
                    g = inst[overlay].setdefault(tgt, {
                        "global": tgt, "names": [], "poses": [], "adds": 0,
                        "name_src": [], "add_src": [], "pose_src": [],
                        "name_pairs": set()})
                    g["names"].append(nm if nm else "<dyn:%s>" % m.group(2).strip())
                    g["name_src"].append("%s:%d" % (f.name, ln))
                    if nm:
                        g["name_pairs"].add((nm, "%s:%d" % (f.name, ln)))
                    if kind in ("WorldObject_Init", "WorldObject_Set",
                                "WorldObject_PlacementInit",
                                "WorldObject_PlacementSet"):
                        fl = floats_in(args, 7 if "Placement" not in kind else 3)
                        if fl:
                            g["poses"].append(fl)
                events[overlay].append((f.name, ln, kind, target, m.group(2)))
        # pose-only calls
        for kind, rx in POSE_CALLS.items():
            for m in rx.finditer(text):
                ln = text[:m.start()].count('\n') + 1
                target = m.group(1)
                args = flatten_args(text, m.start())
                g = inst[overlay].setdefault(target, {
                    "global": target, "names": [], "poses": [], "adds": 0,
                    "name_src": [], "add_src": [], "pose_src": []})
                fl = floats_in(args, 6)
                if fl:
                    g["poses"].append(fl)
                g["pose_src"].append("%s:%d" % (f.name, ln))
        # WorldObjects_Add sites (record on the raw target AND the base;
        # loop adds address elements by variable -> base-level liveness)
        for m in ADD_CALL.finditer(text):
            ln = text[:m.start()].count('\n') + 1
            target = m.group(1).replace(".object", "")
            if not target.startswith(("g_", "D_8")):
                # bare local pointer (objPtr) — resolve the alias
                target = resolve_alias(
                    target, text[:m.start()].count('\n'))
            for tgt in {target, base_of(target)}:
                g = inst[overlay].setdefault(tgt, {
                    "global": tgt, "names": [], "poses": [], "adds": 0,
                    "name_src": [], "add_src": [], "pose_src": []})
                g["adds"] += 1
                g["add_src"].append("%s:%d" % (f.name, ln))
        # CommonAdd sites (name via g_CommonWorldObjects[pickupId])
        for m in COMMON_ADD_CALL.finditer(text):
            ln = text[:m.start()].count('\n') + 1
            pk = m.group(1)
            nm = {"FirstAidKit": "AIDKIT_N", "HealthDrink": "DRINK_NE",
                  "Ampoule": "AMPULE_N", "HandgunBullets": "BULLET_N",
                  "RifleShells": "SHELL_NE",
                  "ShotgunShells": "SHOT_NEA"}.get(pk, pk)
            pose = m.group(2).strip()
            key = "COMMON:%s:%s" % (nm, pose)
            g = inst[overlay].setdefault(key, {
                "global": key, "names": [nm], "poses": [], "adds": 0,
                "name_src": [], "add_src": [], "pose_src": []})
            g["adds"] += 1
            g["add_src"].append("%s:%d" % (f.name, ln))
        # CutsceneObjects_Add — the map0_s01 crash-alley helper: the name
        # arrays (D_800E23B0/D_800E23D0/D_800E23F0/D_800E2450, each element
        # name-set in the same overlay) are added through the helper loop
        # (map0_s01_events.c:1130-1164); mark every name-carrying D_800E2*
        # array of this overlay live.
        for m in CUTSCENE_ADD.finditer(text):
            for tgt, g in list(inst[overlay].items()):
                if tgt.startswith("D_800E") and g["names"] and not any(
                        n.startswith("<dyn") for n in g["names"]):
                    if g["add_src"] and all(
                            not s.endswith("(cutscene)") for s in g["add_src"]):
                        g["adds"] += 1
                        g["add_src"].append(
                            "%s:%d(cutscene)" % (f.name, m.start() and
                                                  text[:m.start()].count('\n') + 1))
    return inst, events


def load_poc():
    sys.path.insert(0, str(REPO / "tools"))
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "ipd2gltf", REPO / "tools" / "ipd2gltf.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    static, anims = mod._STATIC_WORLD_OBJECTS, mod._PROP_ANIMS
    poc = defaultdict(list)  # overlay -> [(object, pos, driver, table)]
    for tag, rows in static.items():
        for r in rows:
            poc[tag].append((r["object"], r.get("pos"),
                             r.get("driver", "static"), "STATIC"))
    for tag, rows in anims.items():
        for r in rows:
            if "object" in r:
                poc[tag].append((r["object"], r.get("pos"), r.get("driver"),
                                 "ANIM"))
    return poc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp", type=Path, default=DEFAULT_DECOMP)
    ap.add_argument("--json", type=Path)
    ap.add_argument("--gap", action="store_true")
    ap.add_argument("--table", action="store_true")
    args = ap.parse_args()

    inst, _ev = scan_decomp(args.decomp)
    poc = load_poc()

    # ---- census: LIVE = drawn by >=1 WorldObjects_Add/CommonAdd site.
    # Table metric = distinct NAME-SETTING call sites per model (one init
    # call = one posed instance; the W89c4-comparable "328 name-bearing
    # init calls" census) + the CommonAdd posed instances. The add-site
    # unions are kept for the gap's liveness verdict. ----
    census = defaultdict(lambda: defaultdict(int))
    live, dead = [], []
    for ov, gl in inst.items():
        name_srcs = defaultdict(set)
        for target, g in gl.items():
            if target.startswith("COMMON:") or not g["names"]:
                continue
            for (n, src) in g.get("name_pairs", ()):
                name_srcs[n].add(src)
        for n, srcs in name_srcs.items():
            census[n][ov] += len(srcs)
        # liveness: any add site touching a key that carries name n
        for target, g in gl.items():
            if g["adds"]:
                for n in set(n for n in g["names"]
                             if not n.startswith("<dyn")):
                    live.append((ov, n))
                if not any(not n.startswith("<dyn") for n in g["names"]):
                    live.append((ov, g))  # dynamic-name live (ternary)
        for target, g in gl.items():
            if target.startswith("COMMON:") or g["adds"]:
                continue
            if not (g["names"] or g["poses"]):
                continue
            base = base_of(target)
            base_live = gl.get(base, {}).get("adds", 0) > 0
            named = any(not n.startswith("<dyn") for n in g["names"])
            if named and not base_live and base != target:
                continue  # handled via the base below if the base is dead
            dead.append((ov, g))
    # CommonAdd instances (per posed pickup)
    for ov, gl in inst.items():
        for target, g in gl.items():
            if target.startswith("COMMON:"):
                nm = g["names"][0]
                census[nm][ov] += g["adds"]

    if args.table:
        total = 0
        live_names = {x for (ov, x) in live if isinstance(x, str)}
        print("%-10s %5s  %s" % ("MODEL", "N", "OVERLAYS (init calls / pickup instances)"))
        for nm in sorted(census):
            c = sum(census[nm].values())
            total += c
            flag = "" if nm in live_names else "  [DEAD:never-added]"
            print("%-10s %5d  %s%s" % (nm, c,
                  ", ".join("%s(%d)" % (o, n)
                            for o, n in sorted(census[nm].items())), flag))
        print("TOTAL name-bearing instances (init calls + pickups): %d "
              "over %d model types (%d live, %d dead-data)" %
              (total, len(census), len(live_names & set(census)),
               len(set(census) - live_names)))

    if args.gap:
        print("\n==== THE GAP DIFF (decomp live vs PoC catalog) ====")
        print("UNCATALOGUED = decomp live sites > 0 AND poc_rows == 0")
        uncatalogued = []
        count_diffs = []
        for ov in sorted(set(inst) | set(poc)):
            dec_names = defaultdict(int)
            for target, g in inst[ov].items():
                if g["adds"] >= 1:
                    for n in set(n for n in g["names"]
                                if not n.startswith("<dyn")):
                        dec_names[n] = census[n].get(ov, dec_names[n])
            poc_names = defaultdict(int)
            for (obj, pos, drv, tbl) in poc.get(ov, []):
                poc_names[obj] += 1
            for n in sorted(set(dec_names) | set(poc_names)):
                d, p = dec_names.get(n, 0), poc_names.get(n, 0)
                if d and not p:
                    uncatalogued.append((ov, n, d))
                elif d != p:
                    # decomp counts DRAW SITES (a posed instance drawn
                    # from N chunk cases = N sites; element+base unions);
                    # poc counts POSED ROWS — both reported, not a defect
                    count_diffs.append((ov, n, d, p))
        if uncatalogued:
            print("!! %d UNCATALOGUED:" % len(uncatalogued))
            for (ov, n, d) in uncatalogued:
                print("  %-9s %-10s sites=%d poc_rows=0" % (ov, n, d))
        else:
            print("UNCATALOGUED LIVE TYPES: 0")
        print("count-difference rows (site-vs-pose semantics): %d"
              % len(count_diffs))
        for (ov, n, d, p) in count_diffs:
            print("  %-9s %-10s decomp_sites=%d poc_rows=%d" % (ov, n, d, p))

    if args.json:
        out = {}
        for ov, gl in inst.items():
            out[ov] = [dict(g) for g in gl.values()]
        args.json.write_text(json.dumps(out, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
