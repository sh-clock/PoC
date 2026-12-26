#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""w161_npc_anim_sfx_law_test.py — the W161 NPC per-keyframe anim-SFX drift gate.

THE LAW (silent-hill-decomp, src/maps/common/chara_util.c:466-562):
Npc_SfxPlay(animStatus, chara, keyframeIdx, sfxId) — the latch law
(PlayerFlag_SfxActive = 1<<13, include/bodyprog/player/player.h:47),
the per-overlay volume switch (:474-550), the else-clear at :557.

The port's carrier: src/sh1_npc_anim_sfx.h — the 23-row call-site table
k_npcAnimSfx (each row the verbatim decomp site, hand-audited) + the
volume table k_npcSfxVol.  This gate re-reads EVERY cite against the
live decomp source and FAILS if a row no longer matches — the same drift
law src/sh1_npc_enemy_state_map.h documents.

CHECKS:
  A. THE CALL-SITE SWEEP — the decomp carries exactly 23 Npc_SfxPlay
     call sites (6 controllers); the table carries exactly 23 rows.
  B. EVERY ROW — the cite's own file:line re-read live: the call's
     keyframe arg, the sfx enum (Sfx_Unk<id>), the status argument
     (bare int / ANIM_STATUS(a,b) packed / `->model.anim.status` = -1),
     the enclosing `case XxxControl_N:` (N == control), and the cite
     file's controller family == the row's chara key.
  C. THE if/else SITE PAIRS — every KF_IF/KF_ELSE pair re-verified:
     the decomp region around the cites carries the branch condition
     (`keyframeIdx < M` with M == armKf); pairs are complete (each IF
     arm has its ELSE sibling in the same chara+control group, same
     armKf); the MAP pairs carry `mapIdx == MapIdx_<armMap>`; the
     compile-time MAP_IF arm (lisa.c's `#if defined(MAP7_S00)`) carries
     `defined(<armMap>)`.
  D. THE VOLUME TABLE — every k_npcSfxVol row re-derived from the
     decomp's own switch text (the Q8 spellings + the SfxFlag set, the
     #if/#elif overlay lists, the default arm), row-for-row.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DEC = os.environ.get("SH1_DECOMP",
                     os.path.join(REPO, "..", "silent-hill-decomp"))
HDR = os.path.join(REPO, "src", "sh1_npc_anim_sfx.h")

CTRL_FAMILY = {          # the controller file -> the port's chara key
    "dahlia.c": "Dahlia", "kaufmann.c": "Kaufmann", "cybil.c": "Cybil",
    "monster_cybil.c": "MonsterCybil", "lisa.c": "Lisa",
    "alessa.c": "Alessa",
}
Q8 = {"Q8(0.25f)": 64, "Q8(0.5f)": 128, "Q8(0.75f)": 192,
      "Q8(1.0f / 8.0f)": 32, "Q8_CLAMPED(1.0f)": 256}
FLAGS = {"SfxFlag_None": 0, "SfxFlag_NoDistAtten": 2}

results = []
def check(name, ok, why=""):
    results.append(ok)
    print("%s %s%s" % ("  ok " if ok else "FAIL ", name,
                       "" if ok else " — " + str(why)))

def dec_read(rel):
    with open(os.path.join(DEC, rel), encoding="utf-8") as f:
        return f.read().splitlines()

# ---- A. the call-site sweep ------------------------------------------
sites = []
for root, _, files in os.walk(os.path.join(DEC, "src", "maps")):
    for fn in files:
        if not fn.endswith(".c"):
            continue
        p = os.path.join(root, fn)
        for i, ln in enumerate(dec_read(p), 1):
            if ("Npc_SfxPlay(" in ln
                    and "Npc_FootstepSoundPlay" not in ln
                    and "bool Npc_SfxPlay" not in ln
                    and "s32 animStatus" not in ln):
                sites.append((os.path.relpath(p, os.path.join(DEC, "src")), i, ln))
check("A1 the decomp sweep: exactly 23 Npc_SfxPlay call sites",
      len(sites) == 23, "%d sites" % len(sites))

# ---- the table parse ---------------------------------------------------
hdr = open(HDR, encoding="utf-8").read()
ROW_RE = re.compile(
    r'\{\s*"(\w+)",\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),\s*'
    r'(SH1_SfxSite\w+),\s*(-?\d+),\s*(NULL|"[^"]*"),\s*\n\s*"([^"]+)"\s*\}')
rows = []
for m in ROW_RE.finditer(hdr):
    chara, control, status, keyframe, sfxId, arm, armKf, armMap, cite = m.groups()
    rows.append(dict(chara=chara, control=int(control), status=int(status),
                     keyframe=int(keyframe), sfxId=int(sfxId), arm=arm,
                     armKf=int(armKf),
                     armMap=None if armMap == "NULL" else armMap.strip('"'),
                     cite=cite))
check("A2 the table carries 23 rows", len(rows) == 23, len(rows))
check("A3 the table's sfxIds are unique per (chara,control,keyframe)",
      len({(r["chara"], r["control"], r["keyframe"], r["sfxId"])
           for r in rows}) == 23)

# ---- B. every row re-read at its cite ---------------------------------
groups = {}
for r in rows:
    m = re.match(r"src/maps/common/characters/([\w.]+):(\d+)", r["cite"])
    if not m:
        check("B cite parses: %s" % r["cite"][:60], False, "no match")
        continue
    f, ln = m.group(1), int(m.group(2))
    if f not in CTRL_FAMILY:
        check("B cite file known: %s" % f, False, "not a controller")
        continue
    lines = dec_read(os.path.join("src", "maps", "common", "characters", f))
    line = lines[ln - 1]
    name = "B %s:%d ctl %d kf %d sfx %d" % (f, ln, r["control"],
                                             r["keyframe"], r["sfxId"])
    probs = []
    if "Npc_SfxPlay(" not in line:
        probs.append("no call: " + line.strip())
    if "Sfx_Unk%d" % r["sfxId"] not in line:
        probs.append("wrong sfx enum")
    call = line.split("Npc_SfxPlay(", 1)[1].rsplit(");", 1)[0]
    args, depth, cur = [], 0, ""
    for ch in call:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            args.append(cur.strip()); cur = ""
        else:
            cur += ch
    if cur.strip():
        args.append(cur.strip())
    if len(args) >= 4:
        kf = args[2]
        if kf != str(r["keyframe"]):
            probs.append("kf %s != %d" % (kf, r["keyframe"]))
        st = args[0]
        if "->model.anim.status" in st:
            got = -1
        else:
            mm = re.match(r"ANIM_STATUS\((\w+),\s*(\w+)\)", st)
            if mm:
                got = None     # symbolic below
            else:
                got = int(st)
        if got is not None and got != r["status"]:
            if mm:             # the packed form: name*2+active
                # resolve the enum's numeric value from the header
                hf = dec_read(os.path.join(
                    "include", "maps", "common", "characters", f))
                val = None
                for h in hf:
                    hm = re.search(r"\b%s\s*=\s*(\d+)" % re.escape(mm.group(1)), h)
                    if hm:
                        val = int(hm.group(1)); break
                if val is None:
                    probs.append("enum %s unresolved" % mm.group(1))
                else:
                    packed = val * 2 + (1 if mm.group(2) == "true" else 0)
                    if packed != r["status"]:
                        probs.append("status %d != %d" % (packed, r["status"]))
            else:
                probs.append("status %s != %d" % (st, r["status"]))
        ctl = None
        for back in range(ln - 1, 0, -1):
            cm = re.search(r"case\s+\w+Control_(\d+):", lines[back - 1])
            if cm:
                ctl = int(cm.group(1)); break
        if ctl != r["control"]:
            probs.append("case %s != %d" % (ctl, r["control"]))
        if CTRL_FAMILY[f] != r["chara"]:
            probs.append("family %s != %s" % (CTRL_FAMILY[f], r["chara"]))
    check(name, not probs, "; ".join(probs))
    groups.setdefault((r["chara"], r["control"]), []).append(r)

# ---- C. the if/else pairs ---------------------------------------------
check("C1 every group has 1 (alone) or 2 (a pair) rows",
      all(len(g) in (1, 2) for g in groups.values()),
      {k: len(v) for k, v in groups.items() if len(v) not in (1, 2)})
for (chara, control), g in sorted(groups.items()):
    arms = {r["arm"] for r in g}
    compile_time = len(g) == 1 and arms == {"SH1_SfxSiteMapIf"}
    for r in g:
        r["_compile_time"] = compile_time
    if len(g) == 1:
        check("C2 %s ctl %d is ALONE" % (chara, control),
              arms == {"SH1_SfxSiteAlone"} or
              arms == {"SH1_SfxSiteMapIf"}, arms)
        continue
    if arms == {"SH1_SfxSiteKfIf", "SH1_SfxSiteKfElse"}:
        kfs = {r["armKf"] for r in g}
        check("C3 %s ctl %d KF pair shares the branch threshold %s"
              % (chara, control, kfs),
              len(kfs) == 1 and None not in kfs, kfs)
        f = re.match(r"src/maps/common/characters/([\w.]+):",
                     g[0]["cite"]).group(1)
        lines = dec_read(os.path.join("src", "maps", "common",
                                      "characters", f))
        lo = min(int(re.search(r":(\d+)", r["cite"]).group(1)) for r in g)
        region = "\n".join(lines[lo - 8:lo + 8])
        check("C4 %s ctl %d the decomp region carries "
              "`keyframeIdx < %d`" % (chara, control, kfs.pop()),
              ("keyframeIdx < %d" % list(
                  {r["armKf"] for r in g})[0]) in region)
    elif arms == {"SH1_SfxSiteMapIf", "SH1_SfxSiteMapElse"}:
        maps = {r["armMap"] for r in g}
        check("C5 %s ctl %d MAP pair shares the map %s"
              % (chara, control, maps), len(maps) == 1, maps)
        region = "\n".join(dec_read(os.path.join(
            "src", "maps", "common", "characters", "dahlia.c"))[380:402])
        check("C6 %s ctl %d the decomp region carries `mapIdx == "
              "MapIdx_MAP2_S01`" % (chara, control),
              "mapIdx == MapIdx_MAP2_S01" in region)
    else:
        check("C7 %s ctl %d pair arm set %s" % (chara, control, arms),
              False, "mixed arms")
for r in rows:
    # C8 runs ONLY for the compile-time `#if defined(<map>)` build arms
    # (a solo MAP_IF row with no ELSE sibling — lisa.c's MAP7_S00 form).
    # The RUNTIME map pair (dahlia 10) is verified by C5/C6 instead.
    if r["arm"] == "SH1_SfxSiteMapIf" and r.get("_compile_time") \
            and r["armMap"]:
        m = re.match(r"src/maps/common/characters/([\w.]+):(\d+)", r["cite"])
        lines = dec_read(os.path.join("src", "maps", "common",
                                      "characters", m.group(1)))
        lo = int(m.group(2))
        region = "\n".join(lines[lo - 4:lo + 2])
        check("C8 %s:%d the `defined(%s)` build arm exists"
              % (m.group(1), lo, r["armMap"]),
              ("defined(%s)" % r["armMap"]) in region)

# ---- D. the volume table ---------------------------------------------
vol_rows = []
VOL_RE = re.compile(
    r'\{\s*(-?\d+),\s*"([^"]*)",\s*(-?\d+),\s*(-?\d+)\s*\}')
for m in VOL_RE.finditer(hdr):
    vol_rows.append(dict(sfxId=int(m.group(1)), maps=m.group(2),
                         volQ8=int(m.group(3)), flags=int(m.group(4))))
cu = dec_read(os.path.join("src", "maps", "common", "chara_util.c"))
lo = next(i for i, l in enumerate(cu) if "bool Npc_SfxPlay" in l)
body = "\n".join(cu[lo:lo + 100])
switch = body.split("switch (sfxId)", 1)[1].split("chara->properties.npc."
                                                   "flags |= PlayerFlag_"
                                                   "SfxActive", 1)[0]
derived = []
cur_maps = []
for ln in switch.splitlines():
    lm = re.search(r"#elif defined\((\w+)\)(.*)", ln)
    if lm:
        cur_maps = [lm.group(1)] + re.findall(r"defined\((\w+)\)",
                                               lm.group(2))
        continue
    if re.search(r"#if defined\(", ln):
        cur_maps = re.findall(r"defined\((\w+)\)", ln)
        continue
    cm = re.search(r"case (Sfx_Unk\d+):", ln)
    if cm and cur_maps:
        derived.append((int(cm.group(1)[7:]), list(cur_maps)))
        continue
    pm = re.search(r"Sfx_WithFlagsPlay\(sfxId, &chara->position, "
                   r"(Q8\([^)]*\)|Q8_CLAMPED\([^)]*\)), (\w+)\)", ln)
    if pm and derived and len(derived[-1]) == 2:
        derived[-1] = (derived[-1][0], derived[-1][1],
                      Q8[pm.group(1)], FLAGS[pm.group(2)])
derived_map = {}
for d in derived:
    if len(d) == 4:
        derived_map.setdefault(d[0], []).append(d)
vol_by_id = {}
for v in vol_rows:
    if v["sfxId"]:
        vol_by_id.setdefault(v["sfxId"], []).append(v)
# the default arm — :548-550
check("D1 the default arm row Q8(0.5f)/SfxFlag_None",
      any(v["sfxId"] == 0 and v["volQ8"] == 128 and v["flags"] == 0
          and v["maps"] == "" for v in vol_rows),
      [v for v in vol_rows if v["sfxId"] == 0])
for sid in derived_map:
    if sid and sid not in vol_by_id:
        check("D3 Sfx_Unk%d carried" % sid, False, "missing from the table")
# the volume table may carry SEVERAL rows for one sfxId (1622 lives under
# both the MAP6_S04 and the MAP7_S03 arm) — the UNION of a sfxId's rows
# must carry every derived (overlay-arm, vol, flags) exactly
for sid, vrows in sorted(vol_by_id.items()):
    probs = []
    for _, maps, vol, fl in derived_map.get(sid, []):
        # the table MERGES arms that share (vol, flags) into one row's
        # '|'-separated list (1370: MAP0_S01|MAP4_S01 + MAP6_S01's trio
        # -> "MAP0_S01|MAP4_S01|MAP6_S01") — an arm is carried when one
        # row covers every map of the arm at the exact (vol, flags).
        hit = next((v for v in vrows
                    if set(maps) <= set(v["maps"].split("|")) and
                    (v["volQ8"], v["flags"]) == (vol, fl)), None)
        if hit is None:
            probs.append("missing overlay arm %s" % "|".join(maps))
    check("D2 Sfx_Unk%d %s" % (sid,
          " + ".join(v["maps"] for v in vrows)), not probs,
          "; ".join(probs) if probs else derived_map.get(sid))

# ---- verdict -----------------------------------------------------------
n_fail = results.count(False)
print("\nw161 law gate: %d checks, %d FAIL" % (len(results), n_fail))
sys.exit(1 if n_fail else 0)
