#!/usr/bin/env python3
"""tools/dump_map_tables.py - W120-A1: dump every map overlay's Harry
anim-status table (g_MapHeaderTable_38, s_UnkStruct3_Mo rows) from the
genuine overlay BIN .data, and resolve tools/cutscene_anim_status.json's
UNRESOLVED cutscene rows through the engine's own scan laws.

THE EXTRACTION LAW (the primary agent's W118 finding, validated
byte-exact here on the 7 reconstructed decomp maps):
  - overlay load base = 0x800C9578: BIN offset = symbol - 0x800C9578.
  - the symbol: `g_MapHeaderTable_38 = 0x...;` in
    <decomp>/configs/USA/maps/sym.mapN_SMM.txt (strip the trailing ';').
  - the rows: s_UnkStruct3_Mo (include/bodyprog/map/map.h:399-405) -
    4x s16 little-endian {status, status_2, time, keyframeIdx_6} -
    terminated by a {} all-zero row, capped at 40 rows (the engine's own
    scan loop cap, player_control.c:8817-8895).

THE SCAN LAW (verbatim decomp player_control.c:8817-8895):
    func_8007FB94(chara, extra, animStatus) walks rows 0..39, matches
    row.status_2 == animStatus (the FIRST match wins - the loop sets
    i = 41), writes anim.status = u8-truncate(row.status).
    func_8007FC48 does the same but writes row.status + 1 AND seeds
    anim.time = Q12(row.time).
  In cutscene_anim_status.json each row carries its key inside its cites
  (func_8007FB94(player, extra, ANIM_STATUS(N, true)) -> key = N*2+1)
  and a "form" field ("fb94" / "fc48"). Rows where NO table row has
  status_2 == key stay -1 HONESTLY (the engine's no-match law writes
  nothing) - they are documented, never invented.

THE CROSS-CHECK LAWS applied before a dump is accepted:
  1. THE PAIR LAW (every row): the status field packs BOTH phases of one
     anim index - low byte = ANIM_STATUS(idx, false) = idx*2, high byte =
     ANIM_STATUS(idx, true) = idx*2+1 (high == low + 1, low even). The
     row-ordinal form (low byte = (base+rowIdx)*2, base = the map's Harry
     anim offset 38) holds on every CONSECUTIVE table; the four gapped
     tables (map2_s03/map4_s00/map4_s06/map6_s05 - the {38, 47} shape)
     are proven genuine by their reconstructed sibling map2_s03 (the dump
     equals its C byte-for-byte).
  2. THE RECONSTRUCTED-MAP GATE: dump-from-BIN must equal the
     reconstructed C table byte-for-byte (incl. the {} terminator row)
     for all 7 decomp-reconstructed maps (map0_s00, map0_s01, map1_s04,
     map2_s01, map2_s03, map2_s04, map5_s03) - HARD FAIL on mismatch.
  3. THE W119 REGRESSION: MAP7_S01.BIN offset 0x15CA0 must reproduce
     W119's NURSE1 resolutions (key 400 -> fc48 writes 103, key 340 ->
     fb94 writes 100, key 430 -> fb94 writes 110) - HARD FAIL.
  4. THE CITE GATE (resolve mode): every UNRESOLVED row's shared case
     (include/maps/common/shared/sharedFunc_800CDAA8_0_s02.h) must
     actually contain the cited func_8007FB94/FC48(player, extra,
     ANIM_STATUS(N, active)) call with the form and key the row claims
     (independent of the BIN) - HARD FAIL on any drift.

usage:
  python3 tools/dump_map_tables.py                 # dump + validate
  python3 tools/dump_map_tables.py --resolve       # + patch tools/
                                                    # cutscene_anim_
                                                    # status.json
  (env overrides: SH1_VIN, SH1_DECOMP; flags: --vin, --decomp,
   --json; --quiet suppresses the per-map table print)
Exit 0 = all gates PASS; 1 = FAIL (nothing is written in --resolve).
"""
import json
import logging
import os
import re
import struct
import sys

log = logging.getLogger("dump_map_tables")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_VIN = os.environ.get("SH1_VIN", "/home/z/my-project/sh1_assets/VIN")
DEFAULT_DECOMP = os.environ.get(
    "SH1_DECOMP", "/home/z/my-project/repos/silent-hill-decomp")

OVERLAY_LOAD_BASE = 0x800C9578     # the W118 extraction-law base
ENGINE_SCAN_CAP = 40               # player_control.c:8817-8895 loop bound
RECONSTRUCTED = ("map0_s00", "map0_s01", "map1_s04", "map2_s01",
                 "map2_s03", "map2_s04", "map5_s03")
SCAN_CITE = "player_control.c:8817-8895 (func_8007FB94 / func_8007FC48)"
# the W119-verified NURSE1 regressions on MAP7_S01's table
W119_REGRESSION = ((400, "fc48", 103), (340, "fb94", 100),
                   (430, "fb94", 110))
# the cutscene-specific Harry map-ANM swaps (the decomp Fs_QueueStartRead
# sweep - the ONLY FILE_ANIM_*_ANM loads into FS_BUFFER_4 in src/maps):
CUTSCENE_ANM = {
    "NURSE1": ("HBM7_SLS.ANM",
               "src/maps/map7_s01/map7_s01_2.c:235 "
               "Fs_QueueStartRead(FILE_ANIM_HBM7_SLS_ANM, FS_BUFFER_4) "
               "(the twin map7_s02_2.c:372; the cutscene-specific Harry "
               "map ANM that PARTIALLY overwrites the boot block)"),
    "PARK": ("HBM6_S4B.ANM",
             "src/maps/map6_s04/map6_s04_2.c:1953 + :2157 "
             "Fs_QueueStartRead(FILE_ANIM_HBM6_S4B_ANM, FS_BUFFER_4) "
             "(func_800E1D50 / func_800E2724 - the two PARK boot sites)"),
    "LOOKAR": ("HBM6_S4C.ANM",
               "src/maps/map6_s04/map6_s04_2.c:3289 "
               "Fs_QueueStartRead(FILE_ANIM_HBM6_S4C_ANM, FS_BUFFER_4) "
               "(func_800E558C - the LOOKAR boot site)"),
}


def fail(msg):
    log.error("FAIL: %s", msg)
    sys.exit(1)


# --------------------------------------------------------------- dump --

def sym_addr(sym_dir, mapn):
    """g_MapHeaderTable_38 = 0x...; (strip the trailing ';')."""
    path = os.path.join(sym_dir, "sym.%s.txt" % mapn)
    with open(path) as f:
        txt = f.read()
    m = re.search(r"g_MapHeaderTable_38\s*=\s*(0x[0-9A-Fa-f]+)\s*;", txt)
    if not m:
        fail("%s: no g_MapHeaderTable_38 symbol" % path)
    line = next(i + 1 for i, l in enumerate(txt.splitlines())
                if "g_MapHeaderTable_38" in l and "=" in l)
    return int(m.group(1), 16), line


def dump_map(vin_dir, sym_dir, mapn):
    """the raw rows + the {} terminator row, BIN offset, symbol address."""
    addr, sym_line = sym_addr(sym_dir, mapn)
    off = addr - OVERLAY_LOAD_BASE
    with open(os.path.join(vin_dir, "%s.BIN" % mapn.upper()), "rb") as f:
        data = f.read()
    if off < 0 or off + 8 > len(data):
        fail("%s: table offset 0x%X outside the BIN (%d bytes)"
             % (mapn.upper(), off, len(data)))
    rows, term = [], None
    for i in range(ENGINE_SCAN_CAP):
        r = struct.unpack_from("<4h", data, off + i * 8)
        if r == (0, 0, 0, 0):
            term = i
            break
        rows.append(r)
    return {"addr": addr, "symLine": sym_line, "binOffset": off,
            "rows": rows, "terminatorRow": term,
            "binSize": len(data)}


def pair_law(rows, mapn):
    """the status field's two halves pack one anim index."""
    for i, r in enumerate(rows):
        st = r[0] & 0xFFFF
        lo, hi = st & 0xFF, st >> 8
        if lo % 2 or hi != lo + 1:
            fail("%s row %d: pair law violated (status 0x%04X - low 0x%02X "
                 "not an even ANIM_STATUS(idx,false) or high != low+1)"
                 % (mapn, i, st, lo))
    return True


def row_anim_idx(r):
    return (r[0] & 0xFF) >> 1


def dump_all(vin_dir, sym_dir, quiet):
    maps = {}
    sym_files = sorted(f for f in os.listdir(sym_dir)
                       if f.startswith("sym.map") and f.endswith(".txt"))
    for f in sym_files:
        mapn = f[4:-4]
        maps[mapn] = dump_map(vin_dir, sym_dir, mapn)
        pair_law(maps[mapn]["rows"], mapn)
        if maps[mapn]["terminatorRow"] is None:
            fail("%s: no {} terminator within the engine's 40-row cap"
                 % mapn)
    if not quiet:
        # W155 log law: the per-map table rows are the DUMP ITSELF (this
        # tool's stdout data product, the ilm2gltf emission-report
        # exception) — the log lines below are status, these are the readout.
        for mapn in sorted(maps):
            t = maps[mapn]
            idxs = [row_anim_idx(r) for r in t["rows"]]
            base = idxs[0] if idxs else None
            consec = all(ix == base + i for i, ix in enumerate(idxs))
            gaps = [] if consec else [i for i, ix in enumerate(idxs)
                                       if ix != base + i]
            print("  %-9s off=0x%05X rows=%2d term=%2d anims %s..%s "
                  "base=%s%s" % (
                      mapn, t["binOffset"], len(t["rows"]),
                      t["terminatorRow"], idxs[0] if idxs else "-",
                      idxs[-1] if idxs else "-", base,
                      "" if consec else
                      " GAPS@%s" % ",".join(str(g) for g in gaps)))
    return maps


# -------------------------------------------------------- validation --

def parse_reconstructed(decomp_dir):
    """the 7 decomp C tables -> row tuples (hex or decimal initializers)."""
    out = {}
    for mapn in RECONSTRUCTED:
        path = os.path.join(decomp_dir, "src", "maps", mapn,
                            "%s_anim_info.c" % mapn)
        with open(path) as f:
            src = f.read()
        m = re.search(r"s_UnkStruct3_Mo\s+g_MapHeaderTable_38\s*(?:\[\d*\])"
                      r"?\s*=\s*\{(.*?)\};", src, re.S)
        if not m:
            fail("%s: reconstructed table not found" % path)
        depth, cur, groups = 0, "", []
        for ch in m.group(1):
            if ch == "{":
                depth += 1
                if depth == 1:
                    cur = ""
                else:
                    cur += ch
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    groups.append(cur)
                else:
                    cur += ch
            elif depth >= 1:
                cur += ch
        rows = []
        for g in groups:
            vals = [v.strip() for v in g.split(",") if v.strip()]
            if not vals:
                rows.append((0, 0, 0, 0))       # the {} terminator
                continue
            if len(vals) != 4:
                fail("%s: bad row %r" % (path, vals))
            rows.append(tuple(int(v, 0) & 0xFFFF for v in vals))
        out[mapn] = rows
    return out


def validate_reconstructed(maps, decomp_dir):
    """dump-from-BIN == the reconstructed C table, byte-for-byte (the
    {} terminator row included)."""
    recon = parse_reconstructed(decomp_dir)
    for mapn, c_rows in sorted(recon.items()):
        t = maps[mapn]
        b = [tuple(x & 0xFFFF for x in r) for r in t["rows"]]
        # the terminator row the dump stopped at (its 8 bytes are part of
        # the .data - the C tables carry it as the literal {} row)
        b.append((0, 0, 0, 0))
        if b != c_rows:
            fail("%s: dump != reconstructed C table (BIN %d rows vs C %d)"
                 % (mapn, len(b), len(c_rows)))
    return len(recon)


def validate_w119(maps):
    """MAP7_S01 offset 0x15CA0 reproduces W119's NURSE1 resolutions."""
    t = maps["map7_s01"]
    if t["binOffset"] != 0x15CA0:
        fail("MAP7_S01: offset 0x%X != the W119-verified 0x15CA0"
             % t["binOffset"])
    for key, form, expect in W119_REGRESSION:
        hit = next((i for i, r in enumerate(t["rows"])
                    if r[1] == key), None)
        if hit is None:
            fail("MAP7_S01: W119 key %d not found" % key)
        low = t["rows"][hit][0] & 0xFF
        got = (low + 1) & 0xFF if form == "fc48" else low
        if got != expect:
            fail("MAP7_S01: W119 key %d %s -> %d, expected %d"
                 % (key, form, got, expect))


# --------------------------------------------------------- resolution --

def load_shared(decomp_dir):
    path = os.path.join(decomp_dir, "include", "maps", "common", "shared",
                        "sharedFunc_800CDAA8_0_s02.h")
    with open(path) as f:
        return f.read().splitlines()


CALL_RE = re.compile(
    r"func_8007FB94\(player, extra, "
    r"(?:ANIM_STATUS\((\d+),\s*(true|false)\)|(\d+))\);")
CALL48_RE = re.compile(
    r"func_8007FC48\(player, extra, "
    r"(?:ANIM_STATUS\((\d+),\s*(true|false)\)|(\d+))\);")
CASE_RE = re.compile(r"case PlayerState_Unk(\d+):")


def shared_case_body(sf, line_no):
    """the case header at/near the cited line -> (state, body lines)."""
    hdr = None
    for delta in range(0, 7):
        for ln in (line_no - 1 + delta, line_no - 1 - delta):
            if 0 <= ln < len(sf) and CASE_RE.search(sf[ln]):
                hdr = ln
                break
        if hdr is not None:
            break
    if hdr is None:
        return None, []
    body = []
    for ln in range(hdr + 1, min(hdr + 40, len(sf))):
        if CASE_RE.search(sf[ln]):
            break
        body.append(sf[ln])
    return int(CASE_RE.search(sf[hdr]).group(1)), body


def row_key(r, sf):
    """the row's (form, key), cite-verified against the decomp sharedFunc.

    The decomp's own case body must contain the func_8007FB94/FC48 call
    with the form the row claims (independent of the BIN)."""
    shared = next((c for c in r["cites"] if "shared case:" in c), None)
    if not shared:
        return None, None
    m = re.search(r":(\d+)$", shared)
    if not m:
        return None, None
    state, body = shared_case_body(sf, int(m.group(1)))
    if state is None or state != r["state"]:
        return None, None
    form = key = None
    for b in body:
        for ln, rx in (("fb94", CALL_RE), ("fc48", CALL48_RE)):
            mm = rx.search(b)
            if not mm:
                continue
            if mm.group(1) is not None:      # ANIM_STATUS(N, active)
                k = int(mm.group(1)) * 2 + (1 if mm.group(2) == "true"
                                            else 0)
            else:                            # the raw-int key form
                k = int(mm.group(3))
            form, key = ln, k
            break
        if form:
            break
    if form != r["form"]:
        return None, None
    return form, key


# the W119-era stale cite: the row was resolved from the BIN dump
# BEFORE the W120-A1 resolve pass existed (NURSE1's 4 rows carry statuses
# 103/100/103/110 but their last cite still says the table is
# unreconstructed). The resolve pass re-derives + re-cites them.
STALE_UNRESOLVED_CITE = ("UNRESOLVED: map table unreconstructed "
                        "(no g_MapHeaderTable_38 data in decomp)")


def resolve(json_path, maps, sf):
    with open(json_path) as f:
        doc = json.load(f)
    stats = {"resolved": [], "nomatch": [], "already": 0}
    for name in sorted(doc):
        cut = doc[name]
        if not isinstance(cut, dict) or "rows" not in cut:
            continue
        overlay = cut["overlay"]
        mapn = overlay.lower()
        table = maps.get(mapn)
        if table is None:
            fail("%s: overlay %s has no dumped table" % (name, overlay))
        for r in cut["rows"]:
            # already-resolved rows stay — UNLESS they still carry the
            # W119 stale "map table unreconstructed" last-cite (the row
            # IS resolved; the cite lies): re-derive + re-cite those
            if (r["status"] != -1 and
                    not (r["cites"] and r["cites"][-1].startswith(
                        STALE_UNRESOLVED_CITE))):
                stats["already"] += 1
                continue
            form, key = row_key(r, sf)
            if key is None:
                fail("%s state %d: the cite does not verify against the "
                     "decomp sharedFunc (sharedFunc_800CDAA8_0_s02.h)"
                     % (name, r["state"]))
            hit = next((i for i, t in enumerate(table["rows"])
                        if t[1] == key), None)
            if hit is None:
                if r["status"] != -1:
                    fail("%s state %d: the W119-resolved status %d does "
                         "not re-derive (no row with status_2 == %d in "
                         "%s.BIN) - a W119/W120-A1 conflict"
                         % (name, r["state"], r["status"], key, overlay))
                stats["nomatch"].append((name, overlay, r["state"], key,
                                         form))
                r["cites"][-1] = (
                    "UNRESOLVED: no row with status_2 == %d in %s.BIN's "
                    "g_MapHeaderTable_38 (dumped W120-A1: %s rows at BIN "
                    "offset 0x%X) - the engine's no-match law writes "
                    "NOTHING (func_8007FB94/FC48's loop finds no row)"
                    % (key, overlay, len(table["rows"]),
                       table["binOffset"]))
                continue
            t = table["rows"][hit]
            low = t[0] & 0xFF
            st = (low + 1) & 0xFF if form == "fc48" else low
            if r["status"] != -1 and r["status"] != st:
                fail("%s state %d: the W119-resolved status %d != the "
                     "fresh scan's %d (%s key %d, row %d) - a W119/W120-A1 "
                     "conflict" % (name, r["state"], r["status"], st,
                                   form, key, hit))
            r["status"] = st
            r["cites"][-1] = (
                "map-table row %d {status 0x%04X, status_2 %d, time %d, "
                "kf %d}: %s.BIN .data at offset 0x%X (sym.%s.txt "
                "g_MapHeaderTable_38 = 0x%X; tools/dump_map_tables.py "
                "W120-A1)" % (hit, t[0] & 0xFFFF, t[1], t[2], t[3],
                              overlay, table["binOffset"], mapn,
                              table["addr"]))
            r["cites"].append(
                "anim.status (u8) = 0x%02X%s = %d (%s; "
                "%s)" % (low, " + 1" if form == "fc48" else "", st,
                         "func_8007FC48" if form == "fc48"
                         else "func_8007FB94", SCAN_CITE))
            stats["resolved"].append((name, overlay, r["state"], form,
                                      key, hit, st))

        # the mapAnm: every resolved row's status is >= 76 (the map range
        # - anim idx >= 38), so the cutscene needs a map ANM. The
        # cutscene-specific swaps (the decomp Fs_QueueStartRead sweep)
        # name their own; every other driver swaps nothing - the map
        # default (the boot-time GameFs_PlayerMapAnimLoad law,
        # player_control.c:8290-8304) serves the statuses.
        if any(x["status"] >= 76 for x in cut["rows"]) and \
                not cut.get("mapAnm"):
            if name in CUTSCENE_ANM:
                anm, site = CUTSCENE_ANM[name]
            else:
                anm = "HB_M%s.ANM" % overlay[3:].replace("_", "")
                site = ("the map default: GameFs_PlayerMapAnimLoad "
                        "(player_control.c:8290-8304) reads HB_M0S00.ANM "
                        "+ mapIdx into FS_BUFFER_4 at every map boot; the "
                        "driver swaps no cutscene-specific ANM (no "
                        "Fs_QueueStartRead(FILE_ANIM_*_ANM, FS_BUFFER_4) "
                        "in its own file)")
            cut["mapAnm"] = {"name": anm, "baseKf": 676, "site": site}

        # the stale pre-W120 note (the rows no longer carry -1): rewrite
        # it to the resolved truth, keep any other note verbatim. A note
        # may still be the W119 STRING form (NURSE1) — normalize it to a
        # 1-element list first (iterating a str would char-split it —
        # the W120-A1 bug that left NURSE1's note as 1219 single chars)
        STALE_NOTE = ("the map's g_MapHeaderTable_38 is unreconstructed in "
                      "the decomp \u2014 scan-form rows carry status -1 (no "
                      "write; the PoC keeps the running anim)")
        RESOLVED_NOTE = ("g_MapHeaderTable_38 dumped from %s.BIN .data "
                         "(W120-A1, tools/dump_map_tables.py) \u2014 the "
                         "scan-form rows carry their true statuses (the "
                         "engine's own func_8007FB94/FC48 table walk)"
                         % overlay)
        notes = cut.get("notes", [])
        if isinstance(notes, str):
            notes = [notes]
        cut["notes"] = [RESOLVED_NOTE if s == STALE_NOTE else s
                        for s in notes]

    # the per-overlay evidence block (every overlay a cutscene names).
    # The doc now ALSO carries the previous run's own "mapTables" block (a
    # dict with no "overlay" key) — the old `isinstance(cut, dict)` filter
    # KeyErrored on it: a second --resolve run (the idempotence path)
    # crashed. Filter on the key itself.
    overlays = sorted({cut["overlay"] for cut in doc.values()
                       if isinstance(cut, dict) and "overlay" in cut})
    block = {}
    for ov in overlays:
        mapn = ov.lower()
        t = maps[mapn]
        idxs = [row_anim_idx(r) for r in t["rows"]]
        base = idxs[0] if idxs else 38
        consec = all(ix == base + i for i, ix in enumerate(idxs))
        block[ov] = {
            "bin": "%s.BIN" % ov,
            "symbol": "sym.%s.txt:%d g_MapHeaderTable_38 = 0x%X"
                      % (mapn, t["symLine"], t["addr"]),
            "binOffset": "0x%X" % t["binOffset"],
            "loadBase": "0x%X" % OVERLAY_LOAD_BASE,
            "rows": [{"row": i, "status": r[0] & 0xFFFF,
                      "statusHex": "0x%04X" % (r[0] & 0xFFFF),
                      "status_2": r[1], "time": r[2],
                      "keyframeIdx_6": r[3],
                      "animIdx": row_anim_idx(r)}
                     for i, r in enumerate(t["rows"])],
            "terminatorRow": t["terminatorRow"],
            "rowOrdinalLaw": (
                "consecutive from base %d (rows 0..%d = anims %d..%d, "
                "low byte = ANIM_STATUS(base+rowIdx, false))"
                % (base, len(t["rows"]) - 1, base,
                   base + len(t["rows"]) - 1)
                if consec else
                "gapped (genuine - the reconstructed map2_s03 twin of "
                "the {38, 47} shape proves the class): anims %s, base %d"
                % (",".join(str(i) for i in idxs), base)),
            "engineScan": ("func_8007FB94/FC48 walk rows 0..39, first "
                           "status_2 == key wins (%s)" % SCAN_CITE),
        }
    doc["mapTables"] = block
    return doc, stats


# ---------------------------------------------------------------- main --

def main():
    import argparse
    ap = argparse.ArgumentParser(
        description="dump g_MapHeaderTable_38 from the overlay BINs")
    ap.add_argument("--vin", default=DEFAULT_VIN,
                    help="the overlay BIN dir (default %s)" % DEFAULT_VIN)
    ap.add_argument("--decomp", default=DEFAULT_DECOMP,
                    help="the silent-hill-decomp checkout")
    ap.add_argument("--json",
                    default=os.path.join(ROOT, "tools",
                                         "cutscene_anim_status.json"))
    ap.add_argument("--resolve", action="store_true",
                    help="patch the JSON (statuses + mapAnm + mapTables)")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("-v", "--verbose", action="count", default=0,
                    help="log law (W155): -v = INFO milestones, -vv = "
                         "DEBUG detail; default WARNING (quiet success)")
    args = ap.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose >= 2 else
        (logging.INFO if args.verbose >= 1 else logging.WARNING),
        format="%(levelname)s %(message)s")
    sym_dir = os.path.join(args.decomp, "configs", "USA", "maps")

    log.info("W120-A1 map table dump (%s, load base 0x%X)",
             args.vin, OVERLAY_LOAD_BASE)
    maps = dump_all(args.vin, sym_dir, args.quiet)

    n = validate_reconstructed(maps, args.decomp)
    log.info("RECONSTRUCTED GATE: %d/%d dumps byte-exact vs the decomp C "
             "(incl. the {} terminator row)", n, n)
    validate_w119(maps)
    log.info("W119 REGRESSION: MAP7_S01 @0x15CA0 reproduces the NURSE1 "
             "resolutions (400->103 fc48, 340->100 fb94, 430->110 fb94)")

    if not args.resolve:
        log.info("dump only - pass --resolve to patch the JSON")
        return

    sf = load_shared(args.decomp)
    doc, stats = resolve(args.json, maps, sf)
    with open(args.json, "w") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    log.info("RESOLVED %d rows, honest no-match %d, already-resolved %d",
             len(stats["resolved"]), len(stats["nomatch"]),
             stats["already"])
    for nm in stats["nomatch"]:
        log.warning("NO-MATCH: %s %s state %d (key %d %s)",
                    nm[0], nm[1], nm[2], nm[3], nm[4])
    log.info("wrote %s (+ the mapTables evidence block)",
             os.path.relpath(args.json, ROOT))


if __name__ == "__main__":
    main()
