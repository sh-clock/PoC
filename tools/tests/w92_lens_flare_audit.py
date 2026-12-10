#!/usr/bin/env python3
"""W92-f Task 2 — the PER-ZONE LENS FLARE audit: emission + consumption.

The decomp's per-zone flare selection (the ground truth this audits):
  * the camera road record carries `lens_flare : 4` (e_LensFlareType,
    include/bodyprog/view/structs.h:61) — one flare type PER ZONE;
  * the engine reads it PER FRAME from the near road the player is in —
    Vc_LensFlareTypeGet (src/bodyprog/view/vc_main.c:108-111,
    0x80080A10: `return vcWork.cur_near_road.road_p->lens_flare;`);
  * the consumer is the world light/flare math — world/effects.c:477
    `lightIntensity = Q12_MULT(func_8003F4DC(..., Vc_LensFlareTypeGet(), ...), g_SysWork.lightIntensity)`
    and func_8003F4DC's switch (effects.c:493-570) maps each type to the
    light direction/weight (Default (0,-90)deg weight 0; Preset1..4
    (-20, 195/-75/15/105)deg) that drives the lens flare sprites
    (shLensFlareExec/Draw, gfx/lens_flare.c) and the water shimmer.

THE EMISSION CHAIN (verified per room by this audit):
  decomp camera_paths.{h,inc}  ->  tools/camera_roads.py + gen_camera_table.py
    (zones[] verbatim + lensFlare/lensFlareIdx per derived camera)
  ->  ipd2gltf _room_cameras ->  GLB SH1X.cameras:
        zones[k].lens_flare          (the verbatim per-zone road record)
        fixedAngles/zoneCameras[i].lensFlare{,Idx}
                                     (the source zone's own flare, the
                                      e_LensFlareType domain 0..5)

THE CONSUMPTION CHAIN (documented; the code cites ride below — every
link exists on main and is exercised by the shipped batteries):
  ENGINE (fog_poc):
    sh1_scene.c:1544-1546  fc->lensFlareIdx = jint("lensFlareIdx") + clamp
                           (the fixedAngles/zoneCameras parse into camFixed[])
    sh1_scene.c:1600       jstr(z, "lens_flare") -> vcam_zone_from_json
                           (the zones[] parse into VcRoadData[])
    sh1_vcam.c:1937-1943   VcRoadData.lens_flare = the e_LensFlareType int
    sh1_vcam.c:470-472     Vc_LensFlareTypeGet (verbatim vc_main.c:108-111)
    sh1_main.c:3704-3708   the --fixcam boot tier: camFixed[fixCam].lensFlareIdx
    sh1_main.c:3719-3721   the --vcam tier: lensFlareFollowRoad per tick
    sh1_preview.c:219 / sh1_main.c:4770
                           A.env.lensFlareType = vcam_lens_flare(...) per tick
    sh1_billboard.c:350+   sh_env_update_pose — func_8003F4DC VERBATIM
                           (the per-type light dir/weight)
    sh1_tvnoise.c:1385+    fx_lens_exec — the light screen projection +
                           the flare gates; sh1_fx_pass.c:35+ paints the
                           sprites (shLensFlareDraw)
  CAMTRACK (v1.4.6, this audit's change):
    addGameCamTrack authors tr.lensFlare = the zone's own lensFlareIdx
    (the portable twin of the engine's fixCam tier) + the live tier
    resolution resolvedLensFlare() at every flare application site.

ASSERTIONS:
  L1 every GLB's SH1X.cameras.zones[k].lens_flare == the decomp overlay's
     camera_paths record [k] lens_flare (table order; END records included).
  L2 every fixedAngles/zoneCameras entry: lensFlareIdx == the e_LensFlareType
     of its OWN zone's road record (entry.zone), and the lensFlare string
     matches the zone's record.
  L3 the corpus census: which zones carry a non-Default flare (the
     per-zone flare landscape the engine selects from).

Usage: w92_lens_flare_audit.py [--decomp DIR] [--repo DIR]
       [--glb-dir DIR ...] [--json OUT]
"""
import argparse
import glob
import json
import os
import re
import struct
import sys

LENS_FLARE_INT = {   # e_LensFlareType (include/bodyprog/view/enums.h:7-12)
    "LensFlareType_Default": 0, "LensFlareType_Custom": 1,
    "LensFlareType_Preset1": 2, "LensFlareType_Preset2": 3,
    "LensFlareType_Preset3": 4, "LensFlareType_Preset4": 5,
}


def decomp_zone_flares(decomp):
    """overlay -> [lens_flare string per camera_paths record, in order]"""
    out = {}
    maps = os.path.join(decomp, "src", "maps")
    for ov_dir in sorted(os.listdir(maps)):
        if not ov_dir.startswith("map"):
            continue
        ov = ov_dir.upper()
        best = None
        for name in ("camera_paths.h", "camera_paths.inc"):
            p = os.path.join(maps, ov_dir, name)
            if os.path.isfile(p):
                best = p          # the .h wins; .inc only where no .h
                break
        if best is None:
            continue
        text = open(best, encoding="utf-8").read()
        # THE VER_USA/NTSC TABLE: the PAL conditionals swap field values
        # and even whole records (map0_s00's PAL branch carries its own
        # variant records — 102 raw top-level blocks vs the 99-record
        # NTSC table; both map0_s00 and map5_s02 use the #if/#else form).
        # Keep the #else (non-PAL) side; a bare #if PAL without #else
        # drops (PAL-only).
        text = re.sub(r"#if\s+VERSION_REGION_IS\(PAL\).*?#else(.*?)#endif",
                      r"\1", text, flags=re.S)
        text = re.sub(r"#if\s+VERSION_REGION_IS\(PAL\).*?#endif", "", text,
                      flags=re.S)
        # one record = one TOP-LEVEL brace block. The C designated
        # initializer default for an absent lens_flare is 0
        # (LensFlareType_Default) — the same default the ripper applies
        # (tools/camera_roads.py:330).
        flares = []
        depth, start = 0, None
        for i, ch in enumerate(text):
            if ch == "{":
                if depth == 0:
                    start = i
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    block = text[start:i + 1]
                    m = re.findall(
                        r"\.lens_flare\s*=\s*(LensFlareType_\w+)\s*,",
                        block)
                    if len(m) > 1:
                        raise SystemExit(
                            f"{ov}: a record carries {len(m)} lens_flare — "
                            "shape changed, update the parse")
                    if "cam_mv_type" in block:
                        flares.append(m[0] if m else
                                      "LensFlareType_Default")
        out[ov] = flares
    return out


def read_glb_sh1x(path):
    with open(path, "rb") as fh:
        data = fh.read()
    magic, _v, _t = struct.unpack("<III", data[:12])
    if magic != 0x46546C67:
        raise ValueError(f"not a GLB: {path}")
    jlen, _jt = struct.unpack("<II", data[12:20])
    j = json.loads(data[20:20 + jlen].decode("utf-8"))
    sc0 = (j.get("scenes") or [{}])[0]
    sh = (sc0.get("extras") or {}).get("SH1X")
    if sh is None:
        for n in j.get("nodes", []):
            sh = (n.get("extras") or {}).get("SH1X")
            if sh is not None:
                return sh
    return sh


def main():
    ap = argparse.ArgumentParser(
        description="W92-f per-zone lens flare emission + consumption audit")
    ap.add_argument("--decomp", default="/home/z/repos/decomp")
    ap.add_argument("--repo", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    ap.add_argument("--glb-dir", action="append", default=None)
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    repo = os.path.abspath(a.repo)

    decomp = decomp_zone_flares(a.decomp)
    print(f"decomp overlays with camera_paths tables: {len(decomp)} "
          f"({sum(len(v) for v in decomp.values())} records, "
          f"{sum(1 for v in decomp.values() for f in v if f != 'LensFlareType_Default')} "
          f"non-Default zone flares)")

    dirs = a.glb_dir or [os.path.join(repo, "glbs_v33"),
                         os.path.join(repo, "glbs_all"),
                         os.path.join(repo, "glbs_anim"),
                         os.path.join(repo, "glbs")]
    fails = []
    rows = []
    census = {}
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for path in sorted(glob.glob(os.path.join(d, "*.glb"))):
            room = os.path.splitext(os.path.basename(path))[0]
            sh = read_glb_sh1x(path)
            cams = (sh or {}).get("cameras") or {}
            env = (sh or {}).get("env") or {}
            ov = env.get("overlay")
            ref = decomp.get(ov)
            if ref is None:
                fails.append((room, f"overlay {ov} has no camera_paths "
                                    "table in the decomp"))
                continue
            zones = cams.get("zones") or []
            # L1: the verbatim per-zone flare, table order
            for k, z in enumerate(zones):
                got = z.get("lens_flare")
                if k >= len(ref):
                    fails.append((room, f"zone {k}: GLB has {len(zones)} "
                                        f"zones, decomp {len(ref)}"))
                    break
                if got != ref[k]:
                    fails.append((room, f"zone {k}: GLB '{got}' != decomp "
                                        f"'{ref[k]}'"))
                census[got] = census.get(got, 0) + 1
            if len(zones) != len(ref):
                fails.append((room, f"zone count {len(zones)} != decomp "
                                    f"{len(ref)}"))
            # L2: the derived cameras carry their OWN zone's flare
            zone_by_idx = {z.get("idx", k): z for k, z in enumerate(zones)}
            n_checked = 0
            for key in ("fixedAngles", "zoneCameras"):
                for e in cams.get(key) or []:
                    zi = e.get("zone")
                    z = zone_by_idx.get(zi)
                    if z is None:
                        fails.append((room, f"{key} entry zone {zi}: no "
                                            "such zone in the table"))
                        continue
                    want = LENS_FLARE_INT.get(z.get("lens_flare"))
                    if e.get("lensFlareIdx") != want:
                        fails.append((room,
                                      f"{key} zone {zi}: lensFlareIdx "
                                      f"{e.get('lensFlareIdx')} != its own "
                                      f"zone's {want}"))
                    if e.get("lensFlare") != z.get("lens_flare"):
                        fails.append((room,
                                      f"{key} zone {zi}: lensFlare "
                                      f"'{e.get('lensFlare')}' != zone's "
                                      f"'{z.get('lens_flare')}'"))
                    n_checked += 1
            rows.append({
                "room": room, "dir": os.path.basename(d), "overlay": ov,
                "zones": len(zones),
                "nonDefaultZones": sum(1 for f in ref
                                       if f != "LensFlareType_Default"),
                "derivedCams": n_checked,
                "derivedNonDefault": sum(
                    1 for key in ("fixedAngles", "zoneCameras")
                    for e in cams.get(key) or []
                    if (e.get("lensFlareIdx") or 0) != 0),
            })

    print(f"\n=== W92-f lens flare audit — {len(rows)} GLB rooms "
          f"({', '.join(os.path.basename(d) for d in dirs)}) ===")
    rooms_with_flare = [r for r in rows if r["derivedNonDefault"] > 0]
    print(f"rooms whose derived game cameras include a NON-DEFAULT zone "
          f"flare: {len(rooms_with_flare)}")
    for r in sorted(rooms_with_flare,
                    key=lambda x: (x["overlay"], x["room"]))[:40]:
        print(f"  {r['room']:<8} {r['dir']:<9} {r['overlay']:<9} "
              f"{r['nonDefaultZones']:>3}/{r['zones']:<3} non-Default zones"
              f" -> {r['derivedNonDefault']} derived cams carry one")
    print(f"corpus zone-flare census: {json.dumps(census, sort_keys=True)}")

    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump({"rows": rows, "fails": fails,
                       "census": census,
                       "decomp": {k: v for k, v in decomp.items()}},
                      fh, indent=1, sort_keys=True)
        print(f"[json] {a.json}")

    if fails:
        print(f"\n=== FAIL: {len(fails)} ===")
        for room, msg in fails:
            print(f"  {room}: {msg}")
        sys.exit(1)
    print("\nALL PASS — every GLB carries the decomp's per-zone lens_flare "
          "verbatim (table order), and every derived game camera carries "
          "its own zone's flare (string + e_LensFlareType idx).")
    sys.exit(0)


if __name__ == "__main__":
    main()
