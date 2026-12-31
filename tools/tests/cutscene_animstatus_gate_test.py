#!/usr/bin/env python3
"""cutscene_animstatus_gate_test.py — the W120-A1 ANIM-STATUS GATE.

tools/cutscene_anim_status.json carries the PoC's per-cutscene Harry
anim-status schedule. The W120-A1 wave resolved the 127 UNRESOLVED rows
from the map overlays' own .data (g_MapHeaderTable_38, dumped by tools/
dump_map_tables.py). This gate keeps them honest FOREVER:

  A. THE -1 GATE (always runs, JSON alone): a row may stay status -1
     ONLY as a DOCUMENTED honest no-match — its cites must carry the
     "UNRESOLVED: no row with status_2 == K in OVERLAY.BIN's
     g_MapHeaderTable_38 ... no-match law writes NOTHING" record. A
     bare -1 (no doc) FAILS — no row may quietly regress to unresolved.

  B. THE BYTE GATE (runs when the overlay BINs + the decomp checkout
     are present — the W120-A1 dump inputs): everything is re-derived
     from the genuine assets, the JSON is never trusted on its own:
       1. RECONSTRUCTED — the 7 decomp-reconstructed maps' dumps equal
          their C tables byte-for-byte (dump_map_tables' own gate).
       2. W119 — MAP7_S01 @0x15CA0 reproduces the W119 NURSE1
          resolutions (400->103 fc48, 340->100 fb94, 430->110 fb94).
       3. RESOLVED ROWS — every status >= 0 row (form fb94/fc48) is
          re-derived: key parsed from its own decomp cite (ANIM_STATUS
          law: N*2+active), the overlay's table re-walked (first
          status_2 == key row wins), status = low byte (+1 for fc48)
          — must EQUAL the JSON's status.
       4. NO-MATCH PROOF — every -1 row's documented key is re-checked
          against the re-dumped table: NO row may have status_2 == key
          (the no-match claim is TRUE, not merely asserted).
       5. MAPTABLES BLOCK — the per-overlay evidence block matches a
          fresh dump (rows, offsets, terminator), and every overlay a
          cutscene names has an entry.
       6. MAP ANM — every cutscene whose rows carry a map-range status
          (>= 76 — anim idx >= 38) has a mapAnm record (the headerless
          map ANM the statuses index).

Exit 0 PASS / 1 FAIL. Env overrides: SH1_VIN (overlay BINs), SH1_DECOMP.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
# argv[1] may override the JSON (the gate's own negative test uses it)
JSON_PATH = (sys.argv[1] if len(sys.argv) > 1 else
             os.path.join(REPO, "tools", "cutscene_anim_status.json"))
VIN = os.environ.get("SH1_VIN", "/home/z/my-project/sh1_assets/VIN")
DECOMP = os.environ.get("SH1_DECOMP",
                        "/home/z/my-project/repos/silent-hill-decomp")

NOMATCH_RE = re.compile(
    r"UNRESOLVED: no row with status_2 == (\d+) in ([A-Z0-9_]+)\.BIN's "
    r"g_MapHeaderTable_38 .*no-match law writes NOTHING")
# the cite call shape. NOTE: a few earlier-wave cites typo the func
# name (e.g. "func_8007F94" for func_8007FB94) - the key law (the
# ANIM_STATUS args) is unaffected; the form falls back to the row's
# own form field when the name is not the exact FB94/FC48 spelling.
CITE_KEY_RE = re.compile(
    r"func_8007(FB94|FC48|F\w*?)\(player, extra, "
    r"(?:ANIM_STATUS\((\d+),\s*(true|false)\)|(\d+))\):")

failures = []


def check(tag, ok, detail=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", tag,
                         (" — " + detail) if detail else ""))
    if not ok:
        failures.append(tag)
    return 0 if ok else 1


def cite_key(row):
    """(form, key) from the row's own decomp cite (ANIM_STATUS law)."""
    for c in row["cites"]:
        m = CITE_KEY_RE.search(c)
        if m:
            form = ("fb94" if m.group(1) == "FB94" else
                    "fc48" if m.group(1) == "FC48" else row.get("form"))
            if m.group(2) is not None:
                key = int(m.group(2)) * 2 + \
                    (1 if m.group(3) == "true" else 0)
            else:
                key = int(m.group(4))
            return form, key
    return None, None


def main():
    with open(JSON_PATH) as f:
        doc = json.load(f)
    cuts = {k: v for k, v in doc.items()
            if isinstance(v, dict) and "rows" in v}

    # ---------------- A. the -1 gate (JSON alone) ----------------
    bare = []
    for name, cut in sorted(cuts.items()):
        for r in cut["rows"]:
            if r["status"] == -1 and not any(
                    NOMATCH_RE.search(c) for c in r["cites"]):
                bare.append("%s state %d" % (name, r["state"]))
    check("A. no bare -1 rows (every -1 is a documented no-match)",
          not bare, "bare: %s" % (bare[:4] or "none"))

    n_res = sum(1 for c in cuts.values() for r in c["rows"]
                if r["status"] >= 0)
    n_neg = sum(1 for c in cuts.values() for r in c["rows"]
                if r["status"] == -1)
    # W179: 158 -> 151 — the ENDBA/ENDBB split fix removed the 7-row
    # func_800E62CC duplicate (the six LAST4 anims mis-keyed under ENDBA
    # by the ripper's one-step chain shift) and re-filed func_800E86BC's
    # case-1/case-8 106 rows from ENDBB to ENDBA (its ENDBA.DMS windows).
    # W224/ENDC: 151 -> 153 — ENDC's entry gains its 2 real PLAYER
    # SetState rows (func_800E8D20 case 5 :7933 state 173 -> status 103
    # at timer 39; case 8 :7947 state 172 -> status 101 at timer 123) —
    # the entry previously claimed 'DMS TRS only'.
    # W224/9rows: 153 -> 162 - the 9 missing PLAYER SetState rows join
    # the flat schedules: AQRM +2 (func_800D3420 case 1 :875 state 142
    # -> status 100 at timer3 96; case 6 :910 state 51 -> status 93 at
    # timer3 115), ENDAA +3 (func_800E787C's selector-1 stretches:
    # cases 20/23/31 :7444/:7475/:7549), ENDAB +1 (case 17 :7408,
    # USA-gated), PARK +3 (func_800E219C :2044/:2067 +
    # MapEvent_CutsceneCybilDeath :2340).
    # W224/AMUSE2B: 162 -> 152 — the AMUSE2/AMUSE2B window split: both
    # entries held func_800E3EF4's full 10-row schedule (20 rows); the
    # split keeps AMUSE2's 8 pre-swap rows (cases 2-41,
    # map6_s04_2.c:2783-2997) and AMUSE2B's 2 post-swap rows (case 47's
    # (10,0,10) restart :3052 re-zeroes the timeline; case 50 :3065 at
    # 30, case 59 :3109 at 110) = 10 rows, -8 net.
    check("A. corpus shape (43 entries, 152 rows: %d resolved, %d "
          "documented no-match)" % (n_res, n_neg),
          len(cuts) == 43 and n_res + n_neg == 152,
          "%d entries, %d rows" % (len(cuts), n_res + n_neg))

    # A2. the fc48 TIME-SEED invariant (the sh1_anm.c fix's data law):
    # every fc48 row is the odd active half, and the map anim-info row at
    # that status starts at the cite's `time` keyframe — the value the
    # engine's func_8007FC48 writes to anim.time (player_control.c:8877-
    # 8880) and the PoC seeds in sh1_anm_player_set_status. The map
    # tables are the generated sh1_anm_map_infos.h rows (the engine's
    # HARRY_BASE_ANIM_INFOS[76+i] copy law); the statuses are the table
    # indices, so startKeyframeIdx must equal the cite's time.
    def map_anim_starts():
        path = os.path.join(REPO, "src", "sh1_anm_map_infos.h")
        with open(path) as f:
            txt = f.read()
        tables = {}
        for m in re.finditer(
                r"static const AnmInfo MI_(\w+)\[\] = \{(.*?)\n\};",
                txt, re.S):
            name, body = m.group(1), m.group(2)
            starts = {}
            for line in body.splitlines():
                ms = re.search(r"ANIM_STATUS\((\d+),\s*(true|false)\)",
                               line)
                if not ms:
                    continue
                st = int(ms.group(1)) * 2 + \
                    (1 if ms.group(2) == "true" else 0)
                me = re.search(r",\s*(\d+|ANM_NO_VALUE),\s*(\d+)\s*\}"
                               r"\s*,?\s*$", line)
                if me and me.group(1) != "ANM_NO_VALUE":
                    starts[st] = int(me.group(1))
            tables[name] = starts
        return tables

    tables = map_anim_starts()
    bad = []
    n_fc48 = 0
    for name, cut in sorted(cuts.items()):
        ov = cut.get("overlay")
        t = tables.get("map" + ov[3:].lower()) if ov else None
        for r in cut["rows"]:
            if r.get("form") != "fc48":
                continue
            if r["status"] % 2 == 0:
                bad.append("%s state %d: fc48 status %d is even"
                           % (name, r["state"], r["status"]))
                continue
            mt = re.search(r"time (\d+)", " ".join(r["cites"]))
            if not mt:
                continue          # the row carries no time cite (CAFE etc.);
                                  # the map-table start kf is not in the JSON
            n_fc48 += 1
            if t is None:
                bad.append("%s state %d: no map anim-info table %s"
                           % (name, r["state"], "map" + ov[3:].lower()))
                continue
            want = int(mt.group(1))
            got = t.get(r["status"])
            if got != want:
                bad.append("%s state %d: status %d start kf %s != time %d"
                           % (name, r["state"], r["status"], got, want))
    check("A2. the %d fc48 time seeds match the map anim-info start kfs"
          % n_fc48, not bad, "first: %s" % (bad[:3] or "none"))

    if not (os.path.isdir(VIN) and os.path.isdir(DECOMP)):
        print("[SKIP] B. the byte gate (assets absent: %s / %s) — part A "
              "still gated the JSON" % (VIN, DECOMP))
        print("cutscene_animstatus_gate_test: %s"
              % ("FAIL" if failures else "PASS (A)"))
        return 1 if failures else 0

    # ---------------- B. the byte gate (fresh dump) ----------------
    sys.path.insert(0, os.path.join(REPO, "tools"))
    import dump_map_tables as dmt
    sym_dir = os.path.join(DECOMP, "configs", "USA", "maps")
    maps = dmt.dump_all(VIN, sym_dir, True)

    check("B1. RECONSTRUCTED gate (7/7 dumps byte-exact vs the decomp C)",
          dmt.validate_reconstructed(maps, DECOMP) == 7)
    dmt.validate_w119(maps)
    check("B2. W119 regression (MAP7_S01 @0x15CA0)", True,
          "400->103 fc48, 340->100 fb94, 430->110 fb94")

    # B3. every resolved row re-derived from the BIN + its own cite
    bad = []
    for name, cut in sorted(cuts.items()):
        t = maps.get(cut["overlay"].lower())
        if t is None:
            bad.append("%s: overlay %s undumped" % (name, cut["overlay"]))
            continue
        for r in cut["rows"]:
            if r["status"] == -1 or r.get("form") == "direct":
                continue
            form, key = cite_key(r)
            if key is None or form != r.get("form"):
                bad.append("%s state %d: cite key/form unverifiable"
                           % (name, r["state"]))
                continue
            hit = next((x for x in t["rows"] if x[1] == key), None)
            if hit is None:
                bad.append("%s state %d: key %d has NO row (but the row "
                           "claims resolved)" % (name, r["state"], key))
                continue
            low = hit[0] & 0xFF
            st = (low + 1) & 0xFF if form == "fc48" else low
            if st != r["status"]:
                bad.append("%s state %d: status %d != re-derived %d"
                           % (name, r["state"], r["status"], st))
    check("B3. all %d resolved rows re-derived from the BIN .data" % n_res,
          not bad, "first: %s" % (bad[:3] or "none"))

    # B4. every -1's no-match claim re-proven against the dump
    bad = []
    for name, cut in sorted(cuts.items()):
        t = maps.get(cut["overlay"].lower())
        for r in cut["rows"]:
            if r["status"] != -1:
                continue
            doc_line = next((c for c in r["cites"]
                             if NOMATCH_RE.search(c)), None)
            m = NOMATCH_RE.search(doc_line)
            key = int(m.group(1))
            if m.group(2) != cut["overlay"]:
                bad.append("%s state %d: doc names %s, overlay is %s"
                           % (name, r["state"], m.group(2),
                              cut["overlay"]))
            if any(x[1] == key for x in t["rows"]):
                bad.append("%s state %d: key %d DOES match a row — the "
                           "-1 is NOT honest" % (name, r["state"], key))
            form, ckey = cite_key(r)
            if ckey is not None and ckey != key:
                bad.append("%s state %d: doc key %d != cite key %d"
                           % (name, r["state"], key, ckey))
    check("B4. the %d no-match claims re-proven true" % n_neg, not bad,
          "first: %s" % (bad[:3] or "none"))

    # B5. the mapTables evidence block == a fresh dump
    mt = doc.get("mapTables", {})
    named = {c["overlay"] for c in cuts.values()}
    missing = sorted(named - set(mt))
    bad = []
    for ov in sorted(named & set(mt)):
        t = maps[ov.lower()]
        e = mt[ov]
        if e["binOffset"] != "0x%X" % t["binOffset"]:
            bad.append("%s: offset %s != 0x%X" % (ov, e["binOffset"],
                                                  t["binOffset"]))
        rows = e["rows"]
        if len(rows) != len(t["rows"]) or any(
                rows[i]["status_2"] != t["rows"][i][1] or
                rows[i]["status"] != (t["rows"][i][0] & 0xFFFF)
                for i in range(len(rows))):
            bad.append("%s: rows diverge from the fresh dump" % ov)
        if e["terminatorRow"] != t["terminatorRow"]:
            bad.append("%s: terminator %s != %s" % (
                ov, e["terminatorRow"], t["terminatorRow"]))
    check("B5. mapTables block matches a fresh dump; every named "
          "overlay covered", not missing and not bad,
          "missing: %s; bad: %s" % (missing[:3] or "none",
                                    bad[:3] or "none"))

    # B6. every map-range cutscene names its map ANM
    bad = [name for name, cut in sorted(cuts.items())
           if any(r["status"] >= 76 for r in cut["rows"])
           and not cut.get("mapAnm")]
    check("B6. every map-range cutscene carries its mapAnm", not bad,
          "bare: %s" % (bad[:4] or "none"))

    # B7. the COMPILED artifact too: src/sh1_dms_dr_tab.h's k_dmsTabAnims
    # spans must equal the JSON rows (atQ12 = at*4096, status; mapAnm name)
    hdr = os.path.join(REPO, "src", "sh1_dms_dr_tab.h")
    with open(hdr) as f:
        hsrc = f.read()
    files_body = re.search(r"k_dmsTabFiles\[\] = \{(.*?)\n\};",
                            hsrc, re.S).group(1)
    anims_body = re.search(r"k_dmsTabAnims\[\] = \{(.*?)\n\};",
                            hsrc, re.S).group(1)
    anims = [(int(a), int(b)) for a, b in re.findall(
        r"\{\s*(-?\d+),\s*(-?\d+)\s*\}", anims_body)]
    files = {}
    for m in re.finditer(r'\{\s*"([A-Z0-9_]+)",\s*(-?\d+),\s*(-?\d+),'
                         r'\s*(-?\d+),\s*(-?\d+),\s*([^,]+),'
                         r'\s*(-?\d+)\s*\}', files_body):
        files[m.group(1)] = (int(m.group(4)), int(m.group(5)),
                              m.group(6).strip().strip('"'))
    # the not-yet-extracted DMS class (HIDDEN1/KITCHEN1 — the embed
    # tool's own documented refusal: no rate rows -> no compiled entry)
    NO_TABLE = {"HIDDEN1", "KITCHEN1"}
    bad = []
    for name, cut in sorted(cuts.items()):
        if name not in files:
            if name not in NO_TABLE:
                bad.append("%s: no k_dmsTabFiles entry" % name)
            continue
        first, cnt, anm = files[name]
        rows = cut["rows"]
        if cnt != len(rows) or first + cnt > len(anims):
            bad.append("%s: count %d != %d JSON rows" % (
                name, cnt, len(rows)))
            continue
        for i, r in enumerate(rows):
            aq, st = anims[first + i]
            if aq != int(round(r["at"] * 4096)) or st != r["status"]:
                bad.append("%s row %d: compiled {%d,%d} != JSON "
                           "{%d,%d}" % (name, i, aq, st,
                                        int(round(r["at"] * 4096)),
                                        r["status"]))
        want = cut.get("mapAnm", {}).get("name", "NULL")
        if (anm if anm != "NULL" else "NULL") != want:
            bad.append("%s: mapAnm %s != %s" % (name, anm, want))
    check("B7. the compiled k_dmsTabAnims spans equal the JSON rows "
          "(atQ12/status/mapAnm)", not bad, "first: %s" % (bad[:3] or
                                                            "none"))

    print("cutscene_animstatus_gate_test: %s"
          % ("FAIL (%d)" % len(failures) if failures else "ALL PASS"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
