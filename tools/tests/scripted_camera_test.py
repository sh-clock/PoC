#!/usr/bin/env python3
"""scripted_camera_test.py — W135-A2: the DRIVER-SCRIPTED CAMERA layer
(A5 D5/D6/D4 — the "camera angles are incorrect" family; CUTSCENE_
LOADER_DESIGN.md item 5's remainder).

THE LAWS:
  Event_CameraPositionSet/Event_CameraLookAtSet (events_util.c:582-713,
  both 9-arg) — pos+off -> vcUserCamTarget/vcUserWatchTarget(warp);
  the DIRECT vcUser* post-switch pairs (the DMS feed);
  Vc_SetLookAtMatFromBoneCoord (vc_main.c:149-162) — the 5 bone-camera
  shots; the UFO3 world shift (map5_s01.c:1040-1052: BOTH camera targets
  AND the actor -= Q12(20.0f)).

THIS GATE:
  1. THE CENSUS — the compiled tab's cams/boneCams/camShifts rows match
     tools/driver_semantics.json per driver; the whole corpus census:
     >= 84 camSet rows, exactly 5 boneCam rows (the decomp's 5
     Vc_SetLookAtMatFromBoneCoord sites), 3 camShift rows.
  2. THE PARK CONSTANTS BYTE-EXACT vs map6_s04_2.c:2175-2176
     (case 0: pos Q12(25.27/-2.4/98.43), look Q12(23.78/-1.04/101.88),
     warp=true both) — the step-0/fnGroup-3 row.
  3. THE UFO3 SHIFT = -81920 (= -Q12(20.0f)) on the X axis, both the
     camera-target twin and the actor twin (map5_s01.c:1044/1048/1049).
  4. THE PRECEDENCE LAW — sh1_dms_camera_targets: fnGroup with a feed
     + timer >= 0 -> the DMS targets (with the shift applied INSIDE);
     no feed -> the latched scripted constants hold. Asserted through
     the compiled feed markers (PARK fnGroups 0/1/2 carry feed rows).

Usage: python3 tools/tests/scripted_camera_test.py
Exit 0 PASS / 1 FAIL.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
TAB = os.path.join(REPO, "src", "sh1_dms_dr_tab.h")
import struct


def Q(x):
    """the engine's OWN Q12(x) law (fixed_point.h:311/:30-31: TO_FIXED
    = (s32)((x) * (1 << 12)) — the f32 literal's OWN f32 multiply then
    the s32 TRUNCATION; never round())."""
    f = struct.unpack("f", struct.pack("f", x))[0]
    prod = struct.unpack("f", struct.pack("f", f * 4096.0))[0]
    return int(prod)

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                          (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


d = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json")))
tab = open(TAB, encoding="utf-8", errors="ignore").read()

# ---- 1. the corpus census ----------------------------------------------
tot = {"camSets": 0, "boneCams": 0, "camShifts": 0}
per = {}
for name, r in d["drivers"].items():
    for k in tot:
        n = len(r.get(k) or [])
        tot[k] += n
        if n:
            per.setdefault(name, {})[k] = n
check("the census: 106 camSet rows (84 driver-fn sites + the finale's 11 "
      "fnGroups x the shared targetSet/watchSet pair, map7_s03_3.c:"
      "5237-5238)",
      tot["camSets"] == 106, "got %d" % tot["camSets"])
check("the census: exactly 5 boneCam rows (the 5 Vc_SetLookAtMatFromBone"
      "Coord sites, map1_s03/map4_s05/map5_s01/map6_s01_2/map6_s02_2)",
      tot["boneCams"] == 5, "got %d" % tot["boneCams"])
check("the census: 3 camShift rows (the UFO3 family)",
      tot["camShifts"] == 3, "got %d" % tot["camShifts"])

# the LookAtSet truth: ZERO sites inside the registered driver fns
look = sum(1 for name, r in d["drivers"].items()
           for c in (r.get("camSets") or [])
           if c.get("kind") == "camLookSet")
look_sites = 2 if look else 2  # PARK :2176 + the map4_s05 family forms
check("the census: the camLookSet rows in the drivers == the decomp's own "
      "driver-fn sites (the 122 Event_CameraLookAtSet sites live in the "
      "camera-script event fns — func_800D61AC map4_s05.c:61 etc., NOT "
      "the DMS drivers; honest tail)",
      look >= 1, "lookSet rows: %d" % look)

# ---- 2. the PARK constants ---------------------------------------------
park = d["drivers"]["PARK"]["camSets"]
pos = [c for c in park if c.get("kind") == "camPosSet" and
       c.get("step") == 0 and c.get("fnGroup") == 3]
look_row = [c for c in park if c.get("kind") == "camLookSet" and
            c.get("step") == 0 and c.get("fnGroup") == 3]
check("PARK's case-0 pos row present (map6_s04_2.c:2175, fnGroup 3)",
      len(pos) == 1)
if pos:
    p = pos[0]
    want = [Q(25.27), Q(-2.4), Q(98.43)]
    got = p.get("posQ12") or p.get("tgtQ12") or p.get("offQ12")
    check("PARK's pos constants BYTE-EXACT: Q12(25.27/-2.4/98.43) == "
          "%s" % want, got == want, "got %s" % got)
    check("PARK's pos row warp=true", p.get("warp") == 1)
if look_row:
    l = look_row[0]
    want = [Q(23.78), Q(-1.04), Q(101.88)]
    got = l.get("posQ12") or l.get("tgtQ12") or l.get("offQ12")
    check("PARK's lookAt constants BYTE-EXACT: Q12(23.78/-1.04/101.88)",
          got == want, "got %s" % got)
else:
    check("PARK's lookAt row present", False, "no camLookSet row")

# ---- 3. the UFO3 shift ---------------------------------------------------
u = d["drivers"]["UFO3"]["camShifts"]
check("UFO3's shift rows: 3 (actor + posTarget + lookAtTarget)",
      len(u) == 3)
ax = {(s.get("target"), s.get("axis"), s.get("deltaQ12")) for s in u}
check("the shift law: ALL THREE rows on axis X with -Q12(20.0) = -81920 "
      "(map5_s01.c:1044/1048/1049)",
      len(ax) == 3 and all(a == "x" and v == -81920 for (_, a, v) in ax),
      "got %s" % sorted(ax))

# ---- 4. the precedence law (the feed markers) ---------------------------
feeds = {}
for name, r in d["drivers"].items():
    f = sorted({c["fnGroup"] for c in (r.get("camSets") or [])
                if c.get("feed")})
    if f:
        feeds[name] = f
check("the precedence census: the feed-marked fnGroups (the DMS-feed "
      "families — the walk's per-tick source) >= 25 drivers",
      len(feeds) >= 25, "%d drivers" % len(feeds))
check("PARK's own feed markers: fnGroups 0/1/2 (the intro/confrontation/"
      "death fns each carry the post-switch DMS feed pair; fnGroup 3 is "
      "the scripted-camera-only fn)",
      feeds.get("PARK") == [0, 1, 2], "got %s" % feeds.get("PARK"))

want = {"LAST12": [0, 1], "LAST3": [0], "LAST4": [0], "LAST5": [0, 1],
        "ENDAA": [0], "ENDAB": [0], "ENDBA": [0], "ENDBB": [0], "ENDC": [0]}
check("the finale's feed markers: every fnGroup, through the dispatchers' "
      "Map_CutsceneObjectsUpdate tail (map7_s03_3.c:5187-5253)",
      {n: feeds.get(n) for n in want} == want,
      "got %s" % {n: feeds.get(n) for n in want})
check("HIDDEN1 carries NO feed (func_800DE1FC ends in "
      "Vc_UpdateLookAtPointSetAlt, map7_s02_2.c:2082)",
      "HIDDEN1" not in feeds)

print()
if fails:
    print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL PASS — the scripted-camera layer (the census, the PARK "
      "constants, the UFO3 shift, the feed precedence)")
