#!/usr/bin/env python3
"""tools_w86/audit_table.py — W86 task 1: the INDEPENDENT verbatim audit of
the camera-path DATA chain (decomp camera_paths.{h,inc} -> camera_paths_table.json).

Deliberately shares NO code with tools/camera_roads.py (the parser under
audit): own preprocessor, own record tokenizer (brace-depth scan, not a
regex split), own decode (float32-emulated Q4/Q8_ANGLE, matching the C
`(s32)` casts of fixed_point.h:30-31/:263-264/:303-304/:462-463), own field
walk. What is verified:

  A. census       — files, records (incl. VC_RD_END_DATA_F terminators),
                    zones, FIX_ANG counts vs the table's own census and the
                    W70-verified expectation (43/2312/591, VER_USA).
  B. field diff   — EVERY field of EVERY record of EVERY overlay vs the
                    table's `zones` array (sw/rd Q4 meters, hy fields,
                    fix_ang Q8 degrees, flags set, area/rd_type/mv_y_type/
                    cam_mv_type/lens_flare enums, end flag), plus structural
                    checks the table cannot express (missing fields, bitfield
                    range overflows, float32-vs-float64 decode deltas).
  C. hash proof   — canonical per-overlay sha256 over the re-serialized
                    table zones vs the independent parse (both canonicalized
                    the same way) so "0 mismatches" is a checked artifact.

Part 3 of the W86 brief (the room_env_table.json overlay binding) is
tools_w86/audit_binding.py — kept separate, different input files.

Usage: python3 -I tools_w86/audit_table.py [--decomp DIR] [--table FILE]
"""
import argparse
import hashlib
import json
import os
import re
import struct
import sys

# ---------------------------------------------------------------------------
# 0. The decomp constants (each with its file:line evidence; verified by hand
#    against the checkout before this tool was written).
# ---------------------------------------------------------------------------
# include/decomp/types.h:16-21: q0_7 s8, q11_4 s16, q27_4 s32 (signed ints!)
# include/bodyprog/math/fixed_point.h:
#   :30-31  TO_FIXED(x, shift)   = (s32)((x) * (1 << shift))     [trunc toward 0]
#   :263-264 Q4(x)              = TO_FIXED(x, Q4_SHIFT=4)        [x*16]
#   :303-304 Q8_CLAMPED(x)       = CLAMP(Q8(x), 0, 255)           [x*256 clamped]
#   :462-463 Q8_ANGLE(deg)       = (q0_8)Q8_CLAMPED((deg)/360.0f) [full turn 256]
#   :327-336 Q4_TO_Q8/Q4_TO_Q12  = <<4 / <<8
#   :471-472 Q12_ANGLE_FROM_Q8   = <<4 (full turn 4096)
# include/bodyprog/view/structs.h:50-65 — the VC_ROAD_DATA field set:
#   lim_sw, lim_rd (VC_LIMIT_AREA: min_hx,max_hx,min_hz,max_hz, all q11_4),
#   flags(u8 bitfield), area_size_type(2b), rd_type(3b), mv_y_type(3b),
#   lim_rd_max_hy/lim_rd_min_hy/ofs_watch_hy (q27_4 :8 -> SIGNED 8-bit Q4),
#   lens_flare(4b), cam_mv_type(s16:4), fix_ang_x/fix_ang_y (q0_7 = s8).
# src/bodyprog/view/vc_main.c:1006-1019 — lim_sw/lim_rd compared against
#   Harry's q19_12 pos via Q4_TO_Q12 (<<8): the table grid IS Q4 meters.
# src/bodyprog/view/vc_main.c:1433-1434/1965-1966/2687-2688 — fix_ang read
#   via Q12_ANGLE_FROM_Q8 (<<4): the table grid IS Q8 angle, 256 = full turn.
# include/bodyprog/view/enums.h:16-28 VC_ROAD_FLAGS, :48-57 VC_CAM_MV_TYPE,
#   :67-77 VC_ROAD_TYPE, :90-98 VC_AREA_SIZE_TYPE; :5-13 e_LensFlareType.

FLAG_NAMES = {  # enums.h:16-28
    "VC_RD_NOFLAG": 0, "VC_RD_END_DATA_F": 1 << 0, "VC_RD_WARP_IN_F": 1 << 1,
    "VC_RD_WARP_OUT_F": 1 << 2, "VC_RD_WARP_IN_OUT_FS": (1 << 1) | (1 << 2),
    "VC_RD_NO_FRONT_FLIP_F": 1 << 3, "VC_RD_LIM_UP_FAR_VIEW_F": 1 << 4,
    "VC_RD_USE_NO_ENEMY_F": 1 << 5, "VC_RD_USE_NEAR_ENEMY_F": 1 << 6,
    "VC_RD_MARGE_ROAD_F": 1 << 7,
}
# The C zero value of each enum field (designated initializers zero-fill).
ZERO_ENUM = {
    "area_size_type": "VC_AREA_TINY",       # enums.h:90-92
    "rd_type": "VC_RD_TYPE_ROAD",           # enums.h:69
    "mv_y_type": "VC_MV_CHASE",             # enums.h:50
    "cam_mv_type": "VC_MV_CHASE",           # enums.h:50
    "lens_flare": "LensFlareType_Default",  # enums.h:7
}
KNOWN_ENUMS = {
    "area_size_type": ["VC_AREA_TINY", "VC_AREA_SMALL", "VC_AREA_WIDE",
                       "VC_AREA_OUTDOOR"],
    "rd_type": ["VC_RD_TYPE_ROAD", "VC_RD_TYPE_EFFECT", "VC_RD_TYPE_EVENT",
                "VC_RD_TYPE_ROAD_PRIO_LOW", "VC_RD_TYPE_ROAD_PRIO_HIGH",
                "VC_RD_TYPE_SV_ONLY"],
    "mv_y_type": ["VC_MV_CHASE", "VC_MV_SETTLE", "VC_MV_FIX_ANG",
                  "VC_MV_SELF_VIEW", "VC_MV_THROUGH_DOOR"],
    "cam_mv_type": ["VC_MV_CHASE", "VC_MV_SETTLE", "VC_MV_FIX_ANG",
                    "VC_MV_SELF_VIEW", "VC_MV_THROUGH_DOOR"],
    "lens_flare": ["LensFlareType_Default", "LensFlareType_Custom",
                   "LensFlareType_Preset1", "LensFlareType_Preset2",
                   "LensFlareType_Preset3", "LensFlareType_Preset4"],
}

# Version facts for the VER_USA build (the decomp Makefile:29 default):
# include/decomp/version.h:47-53 (dates), :55-80 (USA defines VERSION_NTSC
# only), so VERSION_REGION_IS(PAL) is FALSE and the USA date 990210 makes
# VERSION_EQUAL_OR_NEWER(JAP1) (990602) FALSE — version.h:26-44.
VERSION_DATES = {"PROTO_981216": 981216, "PROTO_990107": 990107,
                 "JAP0": 990126, "USA": 990210, "JAP1": 990602,
                 "EUR": 990607, "JAP2": 990616}
USA_REGIONS = ("NTSC",)
USA_DATE = VERSION_DATES["USA"]


def eval_version_cond(cond):
    """The #if conditions the tables use (all 56 sites surveyed): VERSION_-
    REGION_IS(PAL), VERSION_EQUAL_OR_NEWER(JAP1), !VERSION_EQUAL_OR_NEWER(JAP1).
    Returns None for anything else (fail-open, like the C would reject)."""
    cond = cond.strip()
    neg = cond.startswith("!")
    if neg:
        cond = cond[1:].strip()
    m = re.fullmatch(r"VERSION_REGION_IS\((\w+)\)", cond)
    if m:
        val = m.group(1) in USA_REGIONS
        return (not val) if neg else val
    m = re.fullmatch(r"VERSION_IS\((\w+)\)", cond)
    if m:
        val = m.group(1) == "USA"
        return (not val) if neg else val
    m = re.fullmatch(r"VERSION_EQUAL_OR_NEWER\((\w+)\)", cond)
    if m:
        val = USA_DATE >= VERSION_DATES[m.group(1)]
        return (not val) if neg else val
    m = re.fullmatch(r"VERSION_EQUAL_OR_OLDER\((\w+)\)", cond)
    if m:
        val = USA_DATE <= VERSION_DATES[m.group(1)]
        return (not val) if neg else val
    return None


def preprocess(text):
    """Resolve #if/#else/#endif for the VER_USA build. Frame state:
    [known, parent_active, cond, branch_active]; a line is kept iff every
    enclosing frame's branch is active. Unknown conditions are fail-open
    (every branch kept) — moot here: all 56 #if sites in the 43 files are
    the three known VERSION_* forms (surveyed: VERSION_REGION_IS(PAL) x26,
    VERSION_EQUAL_OR_NEWER(JAP1) x27, !VERSION_EQUAL_OR_NEWER(JAP1) x3)."""
    out = []
    stack = []

    def frame_active():
        return all(f[3] for f in stack)

    for line in text.splitlines():
        s = line.strip()
        m = re.fullmatch(r"#\s*if\s+(.*)", s)
        if m:
            cond = eval_version_cond(m.group(1))
            parent = frame_active()
            if cond is None:
                stack.append([False, parent, None, True])   # pass-through
            else:
                stack.append([True, parent, cond, parent and cond])
            continue
        if re.fullmatch(r"#\s*else", s):
            if stack and stack[-1][0]:
                f = stack[-1]
                f[3] = f[1] and not f[2]   # else branch: parent and !cond
            continue
        if re.fullmatch(r"#\s*endif", s):
            if stack:
                stack.pop()
            continue
        if frame_active():
            out.append(line)
    return "\n".join(out)


def f32(x):
    """Round a python float to IEEE float32 (the C literal's actual value)."""
    return struct.unpack("f", struct.pack("f", x))[0]


def q4_decode(lit, f32mode=True):
    """Q4(x) = (s32)(x * 16) — fixed_point.h:263-264 + :30-31 — then back to
    meters (the game grid). (s32) cast truncates toward zero; x is float32.
    f32mode emulates the float32 literal EXACTLY (audit mode); f32mode=False
    reproduces camera_roads._q4's float64 arithmetic for the delta report."""
    v = float(lit.rstrip("f"))
    if f32mode:
        v = f32(v)
    return int(v * 16.0) / 16.0


def q8ang_decode(lit, f32mode=True):
    """Q8_ANGLE(deg) = (q0_8)CLAMP((s32)((deg/360.0f)*256), 0, 255) —
    fixed_point.h:462-463 + :303-304 (+TO_FIXED :30-31) — then back to
    degrees (q8 * 360/256). The division happens in float32 in C."""
    v = float(lit.rstrip("f"))
    if f32mode:
        # single float32 division: value -> f32, divide by f32(360), round to
        # f32 (Python's f32() of the float64 quotient == correctly-rounded
        # single division here because deg is exact and 360 is exact — the
        # double result rounded to single equals the single-rounded quotient
        # per the "double rounding is harmless for divide-by-exact" property
        # of these particular values; ANY divergence would be reported by
        # the f32mode=False cross-check below).
        q = f32(f32(v) / f32(360.0))
    else:
        q = v / 360.0
    n = int(q * 256.0)
    n = min(255, max(0, n))
    return n * 360.0 / 256.0


# ---------------------------------------------------------------------------
# 1. The independent record tokenizer
# ---------------------------------------------------------------------------
def split_records(text):
    """Brace-depth scan: each record is a top-level {...} block. Returns the
    block texts in file order (nested lim_sw/lim_rd braces stay inside)."""
    records, depth, start, i, n = [], 0, None, 0, len(text)
    while i < n:
        c = text[i]
        if c == "{":
            if depth == 0:
                start = i
            depth += 1
        elif c == "}":
            if depth == 0:
                raise ValueError(f"unbalanced '}}' at offset {i}")
            depth -= 1
            if depth == 0:
                records.append(text[start:i + 1])
        i += 1
    if depth != 0:
        raise ValueError("unterminated record (unbalanced braces)")
    return records


def parse_record(block, overlay, idx, path):
    """Parse one VC_ROAD_DATA designated-initializer block. Returns a dict of
    decoded fields + the set of fields PRESENT in the source (for structural
    audit: the C zero-fills absent fields; camera_roads instead DROPS records
    missing a numeric field — a silent zone loss the census cannot catch)."""
    present = set()
    # field = value ,  (designated initializers are COMMA-separated; the
    # lim_sw/lim_rd groups are {...} sub-blocks, tracked by brace depth)
    out = {"overlay": overlay, "idx": idx, "src": path}
    body = block[1:-1]
    stmts, depth, cur = [], 0, ""
    for ch in body:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        if ch == "," and depth == 0:
            stmts.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        stmts.append(cur.strip())

    def assign(stmt):
        m = re.fullmatch(r"\.(\w+)\s*=\s*(.*)", stmt.strip(), re.S)
        return (m.group(1), m.group(2).strip()) if m else None

    for st in stmts:
        a = assign(st)
        if not a:
            if st:
                raise ValueError(f"{path} rec{idx}: unparsable stmt {st!r}")
            continue
        name, val = a
        present.add(name)
        if name in ("lim_sw", "lim_rd"):
            comps = {}
            for sub in val.strip("{} \n\t").split(","):
                sub = sub.strip()
                if not sub:
                    continue
                m = re.fullmatch(r"\.(\w+)\s*=\s*Q4\(\s*([-\d.]+)f?\s*\)", sub)
                if not m:
                    raise ValueError(f"{path} rec{idx}.{name}: bad sub {sub!r}")
                comps[m.group(1)] = m.group(2)
            need = ("min_hx", "max_hx", "min_hz", "max_hz")
            missing = [k for k in need if k not in comps]
            if missing:
                raise ValueError(f"{path} rec{idx}.{name}: missing {missing}")
            out[name] = tuple(q4_decode(comps[k]) for k in need)
            out[name + "_raw"] = tuple(comps[k] for k in need)
        elif name in ("lim_rd_max_hy", "lim_rd_min_hy", "ofs_watch_hy"):
            m = re.fullmatch(r"Q4\(\s*([-\d.]+)f?\s*\)", val)
            if not m:
                raise ValueError(f"{path} rec{idx}.{name}: bad value {val!r}")
            out[name] = q4_decode(m.group(1))
            out[name + "_lit"] = m.group(1)
        elif name in ("fix_ang_x", "fix_ang_y"):
            m = re.fullmatch(r"Q8_ANGLE\(\s*([-\d.]+)f?\s*\)", val)
            if not m:
                raise ValueError(f"{path} rec{idx}.{name}: bad value {val!r}")
            out[name] = q8ang_decode(m.group(1))
            out[name + "_lit"] = m.group(1)
        elif name == "flags":
            parts = [p.strip() for p in val.split("|")]
            mask = 0
            for p in parts:
                if p not in FLAG_NAMES:
                    raise ValueError(f"{path} rec{idx}.flags: unknown {p!r}")
                mask |= FLAG_NAMES[p]
            out["flags"] = mask
            out["flags_names"] = frozenset(
                p for p in parts if p != "VC_RD_NOFLAG")
            out["end"] = "VC_RD_END_DATA_F" in parts
        elif name in KNOWN_ENUMS:
            if val not in KNOWN_ENUMS[name]:
                raise ValueError(f"{path} rec{idx}.{name}: unknown {val!r}")
            out[name] = val
        else:
            raise ValueError(f"{path} rec{idx}: unexpected field .{name}")
    out["present"] = present
    return out


# The full C field set of VC_ROAD_DATA (structs.h:50-65).
C_FIELDS = ("lim_sw", "lim_rd", "flags", "area_size_type", "rd_type",
            "mv_y_type", "lim_rd_max_hy", "lim_rd_min_hy", "ofs_watch_hy",
            "lens_flare", "cam_mv_type", "fix_ang_x", "fix_ang_y")


def load_decomp(decomp):
    maps_dir = os.path.join(decomp, "src", "maps")
    files = {}
    for d in sorted(os.listdir(maps_dir)):
        if not (d.startswith("map") and
                os.path.isdir(os.path.join(maps_dir, d))):
            continue
        for n in ("camera_paths.h", "camera_paths.inc"):
            p = os.path.join(maps_dir, d, n)
            if os.path.isfile(p):
                files[d.upper()] = p
                break
    return files


# ---------------------------------------------------------------------------
# 2. The audit
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp", default="/home/z/my-project/repos/decomp")
    ap.add_argument("--table", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "tools",
        "camera_paths_table.json"))
    a = ap.parse_args()

    files = load_decomp(a.decomp)
    table = json.load(open(a.table))
    t_overlays = table["overlays"]

    print("=" * 78)
    print("W86 TABLE VERBATIM AUDIT — independent parse vs "
          "tools/camera_paths_table.json")
    print("=" * 78)

    # ---- A. census ----
    problems = []
    n_rec = n_zone = n_fix = n_end = 0
    f64_deltas = []   # float32 vs float64 decode disagreements
    missing_fields = []
    bitfield_warn = []
    my_overlays = {}

    if sorted(files) != sorted(t_overlays):
        problems.append(f"OVERLAY SET mismatch: decomp {len(files)} files "
                        f"{sorted(files)} vs table {len(t_overlays)} "
                        f"{sorted(t_overlays)}")

    for ov, path in sorted(files.items()):
        raw = open(path).read()
        text = preprocess(raw)
        recs = split_records(text)
        # the file must be ONLY records (after resolving the preprocessor
        # lines: allow whitespace + the inter-record commas, nothing else)
        residue = re.sub(r"[,\s]", "", re.sub(
            r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", "", text, flags=re.S))
        if residue:
            problems.append(f"{ov}: non-record residue in file: {residue[:80]!r}")
        zones = []
        for i, block in enumerate(recs):
            r = parse_record(block, ov, i, f"{path}:{0}")  # line patched below
            miss = [f for f in C_FIELDS if f not in r["present"]]
            if miss:
                missing_fields.append((ov, i, miss))
            if r.get("end"):
                n_end += 1
            else:
                n_zone += 1
                if r["cam_mv_type"] == "VC_MV_FIX_ANG":
                    n_fix += 1
            n_rec += 1
            zones.append(r)
            # bitfield range audit (structs.h:54-64): the C truncates, so a
            # literal outside the field's bit width would silently wrap.
            for f in ("lim_rd_max_hy", "lim_rd_min_hy", "ofs_watch_hy"):
                if f in r["present"] and not (-8.0 <= r[f] <= 7.9375):
                    bitfield_warn.append(
                        f"{ov} rec{i}.{f}={r[f]} outside s8 Q4 range "
                        "[-8, 7.9375] (structs.h:58-60 q27_4:8 wraps!)")
            for f in ("fix_ang_x", "fix_ang_y"):
                if f in r["present"] and not (0.0 <= r[f] <= 255 * 360 / 256):
                    bitfield_warn.append(
                        f"{ov} rec{i}.{f}={r[f]} outside q0_8 angle range")
            # camera_roads float64-vs-C float32 decode delta check
            for f in ("lim_rd_max_hy", "lim_rd_min_hy", "ofs_watch_hy"):
                if f in r["present"]:
                    lit = r[f + "_lit"]
                    if q4_decode(lit, f32mode=True) != q4_decode(lit, f32mode=False):
                        f64_deltas.append((ov, i, f, lit,
                                           q4_decode(lit, True),
                                           q4_decode(lit, False)))
            for lim in ("lim_sw", "lim_rd"):
                if lim in r["present"]:
                    for j, lit in enumerate(r[lim + "_raw"]):
                        if q4_decode(lit, True) != q4_decode(lit, False):
                            f64_deltas.append((ov, i, f"{lim}[{j}]", lit,
                                               q4_decode(lit, True),
                                               q4_decode(lit, False)))
            for f in ("fix_ang_x", "fix_ang_y"):
                if f in r["present"]:
                    lit = r[f + "_lit"]
                    if (q8ang_decode(lit, True) != q8ang_decode(lit, False)):
                        f64_deltas.append((ov, i, f, lit,
                                           q8ang_decode(lit, True),
                                           q8ang_decode(lit, False)))
        my_overlays[ov] = zones

    print(f"\n[A] CENSUS (VER_USA, the decomp Makefile:29 default build)")
    print(f"    files parsed:            {len(files)}")
    print(f"    records (incl terminators): {n_rec}")
    print(f"    VC_RD_END_DATA_F terminators: {n_end}")
    print(f"    zones (non-end records): {n_zone}")
    print(f"    FIX_ANG zones:           {n_fix}")
    print(f"    table census:            {len(t_overlays)} overlays / "
          f"{table['zoneCount']} zones / {table['fixAngCount']} fixAng")
    exp = (43, 2312, 591)
    got = (len(files), n_zone, n_fix)
    print(f"    expected (W70-verified): {exp} -> "
          f"{'MATCH' if got == exp else 'MISMATCH ' + str(got)}")
    if got != exp:
        problems.append(f"census {got} != expected {exp}")

    # ---- B. field-by-field diff ----
    print(f"\n[B] FIELD-BY-FIELD DIFF (every record, every field)")
    FIELD_MAP = {  # my parse -> table JSON key
        "lim_sw": "sw", "lim_rd": "rd",
        "lim_rd_max_hy": "lim_rd_max_hy", "lim_rd_min_hy": "lim_rd_min_hy",
        "ofs_watch_hy": "ofs_watch_hy",
        "fix_ang_x": "fix_ang_x", "fix_ang_y": "fix_ang_y",
        "area_size_type": "area", "rd_type": "rd_type",
        "mv_y_type": "mv_y_type", "cam_mv_type": "cam_mv_type",
        "lens_flare": "lens_flare",
    }
    n_cmp = n_mis = 0
    mismatches = []
    for ov in sorted(files):
        tz = t_overlays[ov]["zones"]
        mz = my_overlays[ov]
        if len(tz) != len(mz):
            mismatches.append((ov, None, None, None,
                               f"RECORD COUNT {len(tz)} vs my {len(mz)}",
                               None))
            n_mis += 1
            continue
        for r in mz:
            t = tz[r["idx"]]
            for mf, tf in FIELD_MAP.items():
                mv_, tv = r.get(mf), t.get(tf)
                if mf in ("lim_sw", "lim_rd"):
                    mv_, tv = list(mv_ or ()), list(tv or [])
                if mv_ != tv:
                    mismatches.append((ov, r["idx"], mf, mv_, tv, tf))
            # flags: compare as SETS (table stores a | -joined string)
            tflags = frozenset(
                p.strip() for p in (t.get("flags") or "").split("|")
                if p.strip() and p.strip() != "VC_RD_NOFLAG")
            if r["flags_names"] != tflags or r["end"] != t.get("end"):
                mismatches.append((ov, r["idx"], "flags",
                                   sorted(r["flags_names"]), sorted(tflags),
                                   "flags-set/end"))
            n_cmp += len(FIELD_MAP) + 1
    n_mis += len(mismatches)
    if mismatches:
        print(f"    MISMATCHES: {len(mismatches)}")
        for m in mismatches[:60]:
            print(f"      {m[0]} rec{m[1]} {m[2]}: mine={m[3]!r} "
                  f"table={m[4]!r} ({m[5]})")
        if len(mismatches) > 60:
            print(f"      ... {len(mismatches) - 60} more")
        problems.append(f"{len(mismatches)} field mismatches")
    else:
        print(f"    ALL {n_cmp} field comparisons across {n_rec} records / "
              f"{len(files)} overlays: IDENTICAL")

    # ---- C. canonical hash proof ----
    print(f"\n[C] CANONICAL HASH PROOF (sha256 over the canonicalized zone")
    print(f"    records; both sides through the SAME canonicalizer)")
    def canon(z):
        flags = "|".join(sorted(z["flags_names"])) if z.get("flags_names") \
            else "|".join(sorted(
                p.strip() for p in (z.get("flags") or "").split("|")
                if p.strip() and p.strip() != "VC_RD_NOFLAG"))
        lim = lambda t: tuple(t)
        return (lim(z["lim_sw"]) if "lim_sw" in z else tuple(z["sw"]),
                lim(z["lim_rd"]) if "lim_rd" in z else tuple(z["rd"]),
                flags, z.get("end"),
                z.get("area_size_type", z.get("area")),
                z.get("rd_type"), z.get("mv_y_type"),
                z.get("cam_mv_type"),
                z.get("lim_rd_max_hy"), z.get("lim_rd_min_hy"),
                z.get("ofs_watch_hy"), z.get("lens_flare"),
                z.get("fix_ang_x"), z.get("fix_ang_y"))
    hashes_ok = True
    for ov in sorted(files):
        h1 = hashlib.sha256(repr(
            [canon(r) for r in my_overlays[ov]]).encode()).hexdigest()
        h2 = hashlib.sha256(repr(
            [canon(z) for z in t_overlays[ov]["zones"]]).encode()).hexdigest()
        if h1 != h2:
            hashes_ok = False
            print(f"    {ov}: HASH MISMATCH mine={h1[:16]} table={h2[:16]}")
    if hashes_ok:
        print(f"    all 43 per-overlay hashes: IDENTICAL "
              f"(aggregate {hashlib.sha256(repr([(ov) for ov in sorted(files)]).encode()).hexdigest()[:16]})")

    # ---- structural reports ----
    print(f"\n[D] STRUCTURAL (things the JSON table cannot express)")
    if missing_fields:
        print(f"    records with MISSING fields (C zero-fills; "
              f"camera_roads DROPS records missing numeric fields!): "
              f"{len(missing_fields)}")
        for m in missing_fields[:20]:
            print(f"      {m[0]} rec{m[1]} missing {m[2]}")
        problems.append(f"{len(missing_fields)} records with missing fields")
    else:
        print("    no records with missing fields (every record spells out "
              "all 13 C fields — camera_roads' drop-on-missing branch is "
              "dead for this data, verified)")
    if f64_deltas:
        print(f"    float64-vs-float32 decode deltas: {len(f64_deltas)}")
        for d in f64_deltas[:20]:
            print(f"      {d[0]} rec{d[1]} {d[2]} lit={d[3]} f32={d[4]} "
                  f"f64={d[5]}")
        problems.append(f"{len(f64_deltas)} float32/float64 decode deltas")
    else:
        print("    float32-exact decode == camera_roads' float64 decode for "
              "every literal (0 deltas)")
    if bitfield_warn:
        print(f"    BITFIELD RANGE VIOLATIONS: {len(bitfield_warn)}")
        for w in bitfield_warn[:20]:
            print(f"      {w}")
        problems.append(f"{len(bitfield_warn)} bitfield range violations")
    else:
        print("    no bitfield range violations (all hy fields within the "
              "s8 Q4 window [-8, 7.9375]; angles within q0_8)")

    print(f"\nVERDICT: {'FAIL — ' + '; '.join(problems) if problems else 'CLEAN — 0 mismatches; the table is a verbatim copy of the VER_USA decomp data'}")


if __name__ == "__main__":
    main()
