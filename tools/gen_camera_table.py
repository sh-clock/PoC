#!/usr/bin/env python3
"""gen_camera_table.py — the g_MapOverlayHdr.cameraPaths tables -> ONE JSON.

W70. The owner's order: the GLTF ripper must COPY the game's specific
fixed angles into the EXTRAs field, "the fixed angles that are present in
the decomp tables, g_MapOverlayHdr.cameraPaths tables (43 files, 2358
zones, 593 fixed-angle)". This tool snapshots ALL 43 decompiled per-map
camera-path tables (src/maps/*/camera_paths.{h,inc}) into
tools/camera_paths_table.json — the checked-in source ipd2gltf
._room_cameras emits each room GLB's SH1X.cameras block from.

TWO LAYERS, both from the decomp (the ground truth; it compiles 1:1):

  1. zones      — the VERBATIM per-zone records in camera_roads
                  .parse_camera_paths's OWN field names (each field IS the
                  C initializer field, decoded meters/degrees, the decomp
                  Y-DOWN frame). The dict shape is directly consumable by
                  camera_roads.settled_camera/select_road (the zero-
                  adapter contract: a consumer re-derives any settled
                  camera from zones alone). ALL records, the
                  VC_RD_END_DATA_F sentinels included (the game's own
                  road scan breaks on them — they are part of the table).
  2. fixedAngles — a CONCRETE GLB-space camera (eye/watch/fov) per
                  FIX_ANG ZONE at its representative spot — the zone's
                  own camera when it wins the spot, the full-table
                  arbitration winner's otherwise (camMvType states
                  which; 6 VER_USA zones are the winner's view — see
                  the isolated-fallback note in CAMERA_SYSTEM.md) —
                  derived with the GAME'S OWN settled math (camera_roads.derive_zone_camera — the
                  verbatim vc_main.c port + the documented representative
                  policy: Harry at the zone's lim_sw center, feet at the
                  world ground y=0, facing fix_ang_y, full-table
                  arbitration; the CAMERA height is the verbatim
                  mv_y_type clamp — vcAdjTgtMvVecYByCurNearRoad).
                  The AUDIT view: every zone of every overlay, at the sw
                  center. The RIPPER re-derives per-room (the sw ∩ room
                  chunk intersection center — the room-local view).

Self-test: the parsed census MUST match the verified counts (43 overlays,
2312 zones, 591 FIX_ANG — the VER_USA build: the tables' #if VERSION_...
release conditionals resolved per the decomp's default build — the plain
un-gated parse mixes both branches of every conditional, which is where
the superseded 2358/593 census came from — and the 43 VC_RD_END_DATA_F
sentinels are records, not zones: 2355 records ride the JSON, zoneCount
counts the 2312 real zones). Re-derived from the decomp checkout
(camera_roads --zone-scan across all 43 overlays, W70-a1/W70-v1).
"""
import argparse
import json
import logging
import os
import sys

log = logging.getLogger("gen_camera_table")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import camera_roads  # noqa: E402  (the W68/W69/W70 verbatim vc_main.c port)

EXPECTED_OVERLAYS = 43
# The VER_USA census (camera_roads._preprocess resolves the tables' #if
# VERSION_... release conditionals for the decomp's default VER_USA build;
# the un-gated plain-text parse that produced the older 2358/593 numbers
# kept BOTH branches of every conditional — 3 PAL-only map0_s00 entries too
# many). The VC_RD_END_DATA_F terminator blocks are records, not zones:
# 2355 records - 43 sentinels = 2312 zones, of which 591 are FIX_ANG.
EXPECTED_ZONES = 2312
EXPECTED_FIXANG = 591

LENS_FLARE_INT = {  # e_LensFlareType (include/bodyprog/view/enums.h:7-12)
    "LensFlareType_Default": 0, "LensFlareType_Custom": 1,
    "LensFlareType_Preset1": 2, "LensFlareType_Preset2": 3,
    "LensFlareType_Preset3": 4, "LensFlareType_Preset4": 5,
}


def fixed_record(r):
    """One derived fixed camera (the GLB-space concrete camera)."""
    c, w = r["cam_glb"], r["watch_glb"]
    out = {
        "zone": r["zone"],
        "camMvType": r["cam_mv_type"],
        "eye": [round(c[0], 4), round(c[1], 4), round(c[2], 4)],
        "watch": [round(w[0], 4), round(w[1], 4), round(w[2], 4)],
        "fovDeg": r["fovDeg"],
        "lensFlare": r["lens_flare"],
        "lensFlareIdx": LENS_FLARE_INT.get(r["lens_flare"], 0),
        "fixAng": [r["road"]["fix_ang_x"], r["road"]["fix_ang_y"]],
        "spot": [round(r["spot"][0], 4), round(-r["spot"][1], 4)],
    }
    if r.get("isolated"):
        out["isolated"] = True
    return out


def build_overlay(decomp, overlay_name):
    entries, path = camera_roads.load_overlay(decomp, overlay_name)
    zones = [dict(e, idx=i) for i, e in enumerate(entries)]
    # the census counts ZONES; the VC_RD_END_DATA_F terminator blocks ride
    # the verbatim zones array (the game's own road scan breaks on them)
    # but are not zones (vc_main.c:993) — same rule as camera_roads
    # --zone-scan.
    n_zones = sum(1 for e in entries if not e["end"])
    fixed = []
    n_isolated = 0
    for i, e in enumerate(entries):
        if e["end"] or e["cam_mv_type"] != "VC_MV_FIX_ANG":
            continue
        r = camera_roads.derive_zone_camera(entries, i)
        if r is None:
            raise SystemExit(f"{overlay_name} zone {i}: derive_zone_camera "
                             "returned None on a FIX_ANG record")
        if r.get("isolated"):
            n_isolated += 1
        fixed.append(fixed_record(r))
    out = {
        "source": f"src/maps/{overlay_name.lower()}/"
                  f"{os.path.basename(path)} (g_MapOverlayHdr.cameraPaths — "
                  "structs.h:46-48, header.c:149)",
        "zoneCount": n_zones,
        "fixAngCount": len(fixed),
        "zones": zones,
        "fixedAngles": fixed,
    }
    if n_isolated:
        out["isolatedCount"] = n_isolated
    return out, n_zones


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--decomp", default="/tmp/sh1_decomp",
                    help="the silent-hill-decomp checkout")
    ap.add_argument("--out", default=os.path.join(HERE,
                                                   "camera_paths_table.json"))
    ap.add_argument("-v", "--verbose", action="count", default=0,
                    help="log law (W155): -v = INFO milestones, -vv = "
                         "DEBUG detail; default WARNING (quiet success)")
    a = ap.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if a.verbose >= 2 else
        (logging.INFO if a.verbose >= 1 else logging.WARNING),
        format="%(levelname)s %(message)s")

    maps_dir = os.path.join(a.decomp, "src", "maps")
    overlays = sorted(d for d in os.listdir(maps_dir)
                      if d.startswith("map") and
                      os.path.isdir(os.path.join(maps_dir, d)) and
                      any(os.path.isfile(os.path.join(maps_dir, d, n))
                          for n in ("camera_paths.h", "camera_paths.inc")))
    overlays = [o.upper() for o in overlays]
    if len(overlays) != EXPECTED_OVERLAYS:
        raise SystemExit(f"expected {EXPECTED_OVERLAYS} overlays with "
                         f"camera_paths tables, found {len(overlays)}")

    table = {
        "schema": "SH1X-CAMS",
        "version": 2,
        "source": "silent-hill-decomp g_MapOverlayHdr.cameraPaths — the 43 "
                  "per-map decompiled tables (src/maps/mapN_sXX/"
                  "camera_paths.{h,inc}); verbatim C data, the ground truth "
                  "(structs.h:46-48)",
        "zoneFields": "camera_roads.parse_camera_paths field names (each "
                      "IS the C initializer field): sw/lim_sw, rd/lim_rd "
                      "[minHx,maxHx,minHz,maxHz], flags, end, area, rd_type, "
                      "mv_y_type, cam_mv_type, lim_rd_max_hy, lim_rd_min_hy, "
                      "ofs_watch_hy, lens_flare, fix_ang_x/fix_ang_y; +idx "
                      "(the table order). Directly consumable by "
                      "camera_roads.settled_camera/select_road.",
        "axisMap": [1, -1, -1],
        "axisNote": "zones are DECOMP frame (Y-DOWN, meters, yaw deg 0=+Z "
                    "90=+X); GLB = (x,-y,-z) — the ipd2gltf SCALE-section "
                    "map. fixedAngles eye/watch are ALREADY GLB.",
        "fovDeg": 53.1301,
        "fovSrc": "SetGeomScreen(SCREEN_GEOM_DIST = gsScreenHeight = 224) "
                  "on the engine-native NTSC 320x224 raster (draw.c:35 + "
                  "screen/data.h:43-50; 240 is the PAL branch): fovY = "
                  "2*atan(112/224) = 53.130102 deg (vertical, the "
                  "three.js/PoC fovDeg convention)",
        "units": "meters (Q4 decoded), degrees (Q8_ANGLE decoded); "
                 "hx/hy/hz as in the C initializers",
        "derivation": "fixedAngles = camera_roads.derive_zone_camera (the "
                      "verbatim vc_main.c settled-camera port: FIX_ANG "
                      "vcMakeIdealCamPosForFixAngCam :1952-2024 + the "
                      "fix-ang watch target :1418-1435; the chase/road "
                      "family vcMakeIdealCamPosUseVC_ROAD_DATA :2098-2212) "
                      "at Harry = the zone's lim_sw center, feet y=0 "
                      "(the camera height = the verbatim mv_y_type clamp "
                      "of vcAdjTgtMvVecYByCurNearRoad), facing fix_ang_y "
                      "(FIX_ANG) or the road long axis (chase), FULL-table "
                      "arbitration with the isolated fallback. W89b: the "
                      "room-local emission (ipd2gltf._room_cameras) expands "
                      "each chase/road zone into its settled BRANCHES (the "
                      "two road-long-axis facings x the two lock sides, "
                      "deduped, the default first) and annotates the "
                      "rect-lim_rd FIX_ANG entries with eyeRect/"
                      "facingDependent (camera_roads.fix_ang_eye_rect)",
        "overlays": {},
    }
    n_zones = n_fix = 0
    for ov in overlays:
        o, cnt = build_overlay(a.decomp, ov)
        table["overlays"][ov] = o
        n_zones += cnt
        n_fix += o["fixAngCount"]
    table["zoneCount"] = n_zones
    table["fixAngCount"] = n_fix

    if n_zones != EXPECTED_ZONES or n_fix != EXPECTED_FIXANG:
        raise SystemExit(f"census mismatch: {len(overlays)} overlays / "
                         f"{n_zones} zones / {n_fix} fixAng (expected "
                         f"{EXPECTED_OVERLAYS}/{EXPECTED_ZONES}/"
                         f"{EXPECTED_FIXANG}) — the decomp changed or the "
                         "parser regressed; re-derive before shipping")

    with open(a.out, "w") as f:
        json.dump(table, f, separators=(",", ":"), ensure_ascii=False)
        f.write("\n")
    log.info("wrote %s: %d overlays, %d zones, %d fixed angles "
             "(self-test PASS — the verified census)", a.out,
             len(overlays), n_zones, n_fix)
    n_iso = sum(o.get("isolatedCount", 0) for o in table["overlays"].values())
    if n_iso:
        log.info("isolated/shadowed FIX_ANG zones: %d — flagged, "
                 "derived from their own records", n_iso)


if __name__ == "__main__":
    main()
