#!/usr/bin/env python3
"""audit_camera_verbatim.py — the camera-zone verbatim C-block audit.

Matches every zone of the decompiled g_MapOverlayHdr.cameraPaths tables
(src/maps/mapN_sXX/camera_paths.{h,inc}, 43 tables) against the shipped
tools/camera_paths_table.json, record by record, by its lim_sw values
(min_hx, max_hx, min_hz, max_hz): every C record must have exactly one
table zone and vice versa, and every field must be the C initializer's
BINARY value (the Q4/Q8_ANGLE quantized value the game data actually
carries, the b16250b table semantics; the flags text verbatim).

PROVENANCE (W74-a4): the primary's W73 session ran this audit as a
session-local "scripts/audit_camera_verbatim.py" that was never committed
(the WORKLOG W73 §1 citation "0 missing records and 0 non-flags
mismatches across all 43 tables" was therefore not reproducible from the
repo — found by the W74 secondary audit, the 4th phantom-tool occurrence).
This is the verified reconstruction: a separate, self-contained regex
parser (independent of camera_roads.parse_camera_paths — no shared code),
re-run green against the landed table at the W73 HEAD: 0 missing, 0
extra, 0 non-flags mismatches, and the flags now the exact C text too
(0 trailing commas — the #301 fix verified end to end).  Against the
PRE-#301 table it reproduces the W73 verification context exactly:
0 missing / 0 extra / 0 non-flags mismatches with exactly 2355
trailing-comma flags diffs (the defect #301 then stripped).

W74-a9 REWORK (the final-head rebase): the primary's four post-landing
waves (4118c03/c03cb17/329416d @ b16250b) re-derived the table with the
Q4-grid + Q8_ANGLE QUANTIZATION (10046 coords / 4280 hy / 591 cameras),
so the table now carries each initializer's BINARY value (Q4(x) =
(s32)(x*16); Q8_ANGLE(deg) = (q0_8)Q8_CLAMPED(deg/360)) instead of the
float source literal — a4's literal-vs-literal comparison necessarily
FAILS there (1706 sw mismatches).  a9 re-based the comparison on the
decomp macro semantics (see _q4/_q8ang) and re-verified green at
b16250b: 43 tables / 2355 records (2312 zones, 591 FIX_ANG) / 0
missing / 0 extra / 0 non-flags / 0 flags / 0 idx — the W73 §1 claims
verified against the FINAL table.

Version gating: the tables carry #if VERSION_... release conditionals;
they are resolved for VER_USA, the decomp's canonical build (Makefile:29,
"Retail NTSC (1.1)" SLUS-00707 — dates/regions per include/decomp/version.h
:47-80).  A plain ungated parse would keep BOTH branches of every
conditional (2358 records; 3 PAL-only map0_s00 entries too many).

usage: python3 tools/tests/audit_camera_verbatim.py [--decomp DIR]
       [--table FILE] [--version USA]
       (defaults: $SH1_DECOMP or /tmp/sh1_decomp; the repo's
        tools/camera_paths_table.json next to this checkout; USA)
exit:  0 all PASS (the table is the verbatim C data), 1 any FAIL
"""
import argparse
import json
import math
import os
import re
import sys

EXPECTED_OVERLAYS = 43   # the verified census (gen_camera_table.py self-test)
EXPECTED_RECORDS = 2355  # records riding the JSON (2312 zones + 43 sentinels)
EXPECTED_ZONES = 2312
EXPECTED_FIXANG = 591

_VERSION_DATES = {  # include/decomp/version.h:47-53 (build dates)
    "PROTO_981216": 981216, "PROTO_990107": 990107,
    "JAP0": 990126, "USA": 990210, "JAP1": 990602,
    "EUR": 990607, "JAP2": 990616,
}
_VERSION_REGION = {  # version.h:55-80 (which VERSION_* each release defines)
    "JAP0": ("NTSC", "NTSCJ"), "USA": ("NTSC",),
    "JAP1": ("NTSC", "NTSCJ"), "JAP2": ("NTSC", "NTSCJ"), "EUR": ("PAL",),
}

def _q4(x):
    """Q4(x) = (s32)(x * 16) (fixed_point.h:263, TO_FIXED :30-31) — the
    binary Q*.4 grid value; the shipped table carries THIS (the b16250b
    Q4-quantized truth), not the float source literal."""
    return math.trunc(x * 16.0) / 16.0


def _q8ang(block, name):
    """Q8_ANGLE(deg) = (q0_8)Q8_CLAMPED(deg/360) (fixed_point.h:462) — an
    unsigned Q0.8 TURN, clamped [0,255]; the table carries the binary
    turn value in degrees (N/256*360)."""
    g = re.search(r"\." + name + r"\s*=\s*Q8_ANGLE\(\s*(-?[\d.]+)f?\s*\)",
                  block)
    if not g:
        return 0.0
    n = math.trunc(float(g.group(1)) / 360.0 * 256.0)
    n = 0 if n < 0 else (255 if n > 255 else n)
    return n / 256.0 * 360.0


# every field this audit compares besides the match key sw/flags
NON_FLAGS_FIELDS = ["rd", "area", "rd_type", "mv_y_type", "cam_mv_type",
                    "lim_rd_max_hy", "lim_rd_min_hy", "ofs_watch_hy",
                    "lens_flare", "fix_ang_x", "fix_ang_y", "end"]


def _resolve_conditionals(text, version="USA"):
    """Resolve the tables' #if/#else/#endif release conditionals for one
    build (own implementation; the macro semantics of
    include/decomp/version.h:26-44).  Unknown condition forms keep every
    branch (fail-open, exactly the plain-text behavior) — loud in census."""
    date = _VERSION_DATES[version]
    regions = _VERSION_REGION[version]

    def eval_cond(cond):
        cond = cond.strip()
        neg = cond.startswith("!")
        if neg:
            cond = cond[1:].strip()
        for macro, fn in (
            (r"VERSION_REGION_IS\((\w+)\)$", lambda r: r in regions),
            (r"VERSION_IS\((\w+)\)$", lambda r: r == version),
            (r"VERSION_EQUAL_OR_NEWER\((\w+)\)$",
             lambda r: date >= _VERSION_DATES[r]),
            (r"VERSION_EQUAL_OR_OLDER\((\w+)\)$",
             lambda r: date <= _VERSION_DATES[r]),
        ):
            m = re.match(macro, cond)
            if m:
                val = fn(m.group(1))
                return (not val) if neg else val
        return None  # unknown condition -> keep all branches

    out, stack = [], []
    # frame: [parent_active, branch_active, seen_true, passthrough]
    for line in text.splitlines():
        s = line.strip()
        m = re.match(r"#\s*if\s+(.*)$", s)
        if m:
            cond = eval_cond(m.group(1))
            parent = all(f[0] or f[3] for f in stack)
            if cond is None:               # unknown: emit every branch
                stack.append([parent, True, True, True])
            else:
                take = parent and cond
                stack.append([parent, take, take, False])
            continue
        if re.match(r"#\s*elif\b", s):
            raise SystemExit("audit: #elif in a camera_paths table — extend "
                             "the resolver (none in the 43-table corpus)")
        if re.match(r"#\s*else\s*$", s):
            if stack and not stack[-1][3]:
                f = stack[-1]
                f[1] = f[0] and not f[2]
                f[2] = f[2] or f[1]
            continue
        if re.match(r"#\s*endif\s*$", s):
            if stack:
                stack.pop()
            continue
        if all(f[0] or f[3] for f in stack) and all(f[1] or f[3] for f in stack):
            out.append(line)
    return "\n".join(out)


def parse_table_c(text):
    """Regex-parse one preprocessed VC_ROAD_DATA table into zone dicts
    (a separate implementation from camera_roads.parse_camera_paths)."""
    entries = []
    # records are uniform 4-space-indented designated-initializer blocks;
    # the inner lim_sw/lim_rd closes sit at 8 spaces, so the lazy .*? stops
    # at the record's own closing brace
    for m in re.finditer(r"\n?    \{\n(.*?)\n    \},?", text, re.S):
        block = m.group(1)
        sw = re.search(r"\.lim_sw\s*=\s*\{(.*?)\}", block, re.S)
        rd = re.search(r"\.lim_rd\s*=\s*\{(.*?)\}", block, re.S)
        if not (sw and rd):
            continue  # not a camera-path record

        def quad(lim):
            def f(name):
                g = re.search(r"\." + name +
                              r"\s*=\s*Q4\(\s*(-?[\d.]+)f?\s*\)", lim)
                # Q4(x) = (s32)(x*16): the binary Q4 grid the table carries
                # (the b16250b Q4-quantized truth; the W73 first cut shipped
                # the float source literal instead)
                return _q4(float(g.group(1))) if g else None
            v = (f("min_hx"), f("max_hx"), f("min_hz"), f("max_hz"))
            return v if None not in v else None

        def word(name):
            g = re.search(r"\." + name + r"\s*=\s*(\w+)", block)
            return g.group(1) if g else None

        def num(name, macro):
            g = re.search(r"\." + name + r"\s*=\s*" + macro +
                          r"\(\s*(-?[\d.]+)f?\s*\)", block)
            return _q4(float(g.group(1))) if g else None

        swv, rdv = quad(sw.group(1)), quad(rd.group(1))
        if swv is None or rdv is None:
            continue
        fl = re.search(r"\.flags\s*=\s*([^\n]+?)\s*,?\s*\n", block)
        flags = fl.group(1).strip().rstrip(",").strip() if fl else ""
        entries.append({
            "sw": swv, "rd": rdv, "flags": flags,
            "end": "VC_RD_END_DATA_F" in flags,
            # absent field == the C zero initializer (enums.h:90-98:
            # VC_AREA_TINY / VC_RD_TYPE_ROAD / VC_MV_CHASE / default flare)
            "area": word("area_size_type") or "VC_AREA_TINY",
            "rd_type": word("rd_type") or "VC_RD_TYPE_ROAD",
            "mv_y_type": word("mv_y_type") or "VC_MV_CHASE",
            "cam_mv_type": word("cam_mv_type") or "VC_MV_CHASE",
            "lim_rd_max_hy": num("lim_rd_max_hy", "Q4"),
            "lim_rd_min_hy": num("lim_rd_min_hy", "Q4"),
            "ofs_watch_hy": num("ofs_watch_hy", "Q4"),
            "lens_flare": word("lens_flare") or "LensFlareType_Default",
            "fix_ang_x": _q8ang(block, "fix_ang_x"),
            "fix_ang_y": _q8ang(block, "fix_ang_y"),
        })
    return entries


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(
        description="the camera-zone verbatim C-block audit (WORKLOG W73 §1)")
    ap.add_argument("--decomp",
                    default=os.environ.get("SH1_DECOMP", "/tmp/sh1_decomp"),
                    help="the silent-hill-decomp checkout")
    ap.add_argument("--table", default=os.path.join(
        here, "..", "camera_paths_table.json"),
        help="the shipped camera_paths_table.json to audit")
    ap.add_argument("--version", default="USA",
                    choices=sorted(_VERSION_DATES),
                    help="game release the conditionals resolve to")
    a = ap.parse_args()

    table = json.load(open(a.table))
    if table.get("schema") != "SH1X-CAMS":
        raise SystemExit("audit: not a SH1X-CAMS table: %s" % a.table)
    maps_dir = os.path.join(a.decomp, "src", "maps")
    if not os.path.isdir(maps_dir):
        raise SystemExit("audit: no decomp at %s (--decomp)" % a.decomp)

    overlays = {}
    for d in sorted(os.listdir(maps_dir)):
        p = os.path.join(maps_dir, d)
        if not (d.startswith("map") and os.path.isdir(p)):
            continue
        srcs = [n for n in ("camera_paths.h", "camera_paths.inc")
                if os.path.isfile(os.path.join(p, n))]
        if len(srcs) == 1:
            overlays[d.upper()] = os.path.join(p, srcs[0])
        elif len(srcs) > 1:
            raise SystemExit("audit: both camera_paths.h and .inc in %s" % d)
    if len(overlays) != EXPECTED_OVERLAYS:
        raise SystemExit("audit: expected %d tables, found %d"
                         % (EXPECTED_OVERLAYS, len(overlays)))

    t_overlays = table.get("overlays", {})
    missing_tables = sorted(set(overlays) - set(t_overlays))
    extra_tables = sorted(set(t_overlays) - set(overlays))
    if missing_tables or extra_tables:
        print("FAIL  table set mismatch: no-C %s / no-table %s"
              % (missing_tables, extra_tables))

    tot = dict(tables=0, records=0, zones=0, fixang=0, missing=0, extra=0,
               nonflags=0, flags=0, flags_comma=0, idx=0)
    for name, path in sorted(overlays.items()):
        text = _resolve_conditionals(open(path).read(), a.version)
        crecs = parse_table_c(text)
        tzs = t_overlays.get(name, {}).get("zones", [])
        # match every zone by its lim_sw values (multiset-aware: duplicate
        # sw quadruples pop one table zone each, a full match preferred)
        pool = {}
        for z in tzs:
            pool.setdefault(tuple(z["sw"]), []).append(z)
        t_missing = t_extra = t_nonflags = t_flags = t_comma = t_idx = 0
        for i, r in enumerate(crecs):
            bucket = pool.get(tuple(r["sw"]))
            if not bucket:
                t_missing += 1
                print("  MISSING  %s[%d] sw=%s flags=%s"
                      % (name, i, r["sw"], r["flags"]))
                continue
            def same(z):
                for f in NON_FLAGS_FIELDS:
                    rv = list(r[f]) if isinstance(r[f], tuple) else r[f]
                    if rv != z[f]:
                        return False
                return r["flags"] == z["flags"]

            pick = next((z for z in bucket if same(z)), bucket[0])
            bucket.pop(bucket.index(pick))
            if pick.get("idx") != i:
                t_idx += 1
            for f in NON_FLAGS_FIELDS:
                rv = list(r[f]) if isinstance(r[f], tuple) else r[f]
                if rv != pick[f]:
                    t_nonflags += 1
                    print("  NONFLAGS %s[%d] %s: C %r vs table %r"
                          % (name, i, f, rv, pick[f]))
            if r["flags"] != pick["flags"]:
                if r["flags"] == pick["flags"].rstrip(","):
                    t_comma += 1     # exactly a trailing separator
                else:
                    t_flags += 1
                    print("  FLAGS    %s[%d]: C %r vs table %r"
                          % (name, i, r["flags"], pick["flags"]))
        for bucket in pool.values():
            for z in bucket:
                t_extra += 1
                print("  EXTRA    %s idx=%s sw=%s" % (name, z.get("idx"),
                                                      z.get("sw")))
        tot["tables"] += 1
        tot["records"] += len(crecs)
        tot["zones"] += sum(1 for r in crecs if not r["end"])
        tot["fixang"] += sum(1 for r in crecs
                             if r["cam_mv_type"] == "VC_MV_FIX_ANG")
        tot["missing"] += t_missing
        tot["extra"] += t_extra
        tot["nonflags"] += t_nonflags
        tot["flags"] += t_flags
        tot["flags_comma"] += t_comma
        tot["idx"] += t_idx
        print("%s  %-9s records %3d zones %3d | missing %d extra %d "
              "non-flags %d flags %d (trailing-comma %d) idx-mismatch %d"
              % ("PASS" if not (t_missing or t_extra or t_nonflags
                                 or t_flags or t_comma) else "FAIL",
                 name, len(crecs), sum(1 for r in crecs if not r["end"]),
                 t_missing, t_extra, t_nonflags, t_flags, t_comma, t_idx))

    census_ok = (tot["records"] == EXPECTED_RECORDS and
                 tot["zones"] == EXPECTED_ZONES and
                 tot["fixang"] == EXPECTED_FIXANG)
    print("TOTAL tables %d | records %d (zones %d, FIX_ANG %d) census %s"
          % (tot["tables"], tot["records"], tot["zones"], tot["fixang"],
             "PASS" if census_ok else
             "FAIL (expected %d/%d/%d)" % (EXPECTED_RECORDS,
                                            EXPECTED_ZONES, EXPECTED_FIXANG)))
    print("TOTAL missing %d | extra %d | non-flags mismatches %d | "
          "flags mismatches %d (of which trailing-comma-only %d) | "
          "idx mismatches %d"
          % (tot["missing"], tot["extra"], tot["nonflags"], tot["flags"],
             tot["flags_comma"], tot["idx"]))
    ok = (census_ok and tot["missing"] == 0 and tot["extra"] == 0
          and tot["nonflags"] == 0 and tot["flags"] == 0
          and tot["flags_comma"] == 0 and tot["idx"] == 0
          and not missing_tables and not extra_tables)
    print("VERDICT:", "PASS — the table is the verbatim C data"
          if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
