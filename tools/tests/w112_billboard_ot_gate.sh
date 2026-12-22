#!/usr/bin/env bash
# w112_billboard_ot_gate.sh — the W112-F Billboard/OT/fog/GPU-limits law gate.
#
# THE AUDIT SCOPE (the owner's list, verbatim): "screen-aligned billboard/foliage
# sprites and anchor-depth OT bucketing; the fog G4 blending over STP holes; the
# GPU 1024x512 primitive limits; interlaced 480i" — audited end-to-end against
# the authorities and found ALL ALREADY LANDED (the w77/W93-A/W104b/W80/W90e
# implementations; src/ untouched by this gate). The gap this closes is the
# SAME class W112-E closed for the GTE transform: none of the five laws had a
# reproducible gate, so a regression in any of them would land silently.
#
# THE LAWS AND THEIR VERBATIM AUTHORITIES (per assertion below):
#  1. SCREEN-ALIGNED SPRITES: Gfx_BillboardDraw projects ONE anchor per sprite
#     (RotTransPers of curBillboardInfo->position, billboard.c:263) and builds a
#     screen-space diamond whose half-sizes scale with 1/depth
#     (depthScaleFactor = Q12(ReadGeomScreen()) / (OTZ<<2), :274; setXY4
#     x, y-2h / x+w, y-h / x-w, y-h / x, y, :294-301) — NOT a look-at-camera
#     quad. The PoC rebuild is sh1_render.c transform_item2's w77 block
#     (:1278-1330); FOGPOC_BBOLD=2 reverts the geometry to the converter's
#     frozen world quad, so DEFAULT != BBOLD=2 proves the rebuild is live.
#  2. ANCHOR-DEPTH OT BUCKET: the sprite is addPrim'd at
#     org[temp_v0_2 >> otShift] = org[OTZ>>1] = org[Q8>>3] (billboard.c:329-332,
#     otShift=1 from WorldGfx_Draw(1), draw.c:432-443 -> WorldMap_ChunksDraw ->
#     WorldMap_Draw, map.c:1431-1443) — the anchor's OWN RotTransPers OTZ, never
#     a corner mean. Gfx_MeshDraw's mesh quads bucket at the MAX vertex SZ
#     (bodyprog_80056D8C.c:707-734, tag[(MAX_SZ >> otShift) >> 2], :1159-1166)
#     with the per-model section base of func_800571D0 (the s_ModelHeader
#     field_B_1 base, bodyprog_80056D8C.c:167-190). ORDERING_TABLE_SIZE = 2048
#     (screen/data.h:56, g_OtTags1[2][2048], data.c:7; GsOT length 11 =
#     log2(2048), data.c:51-54); GsDrawOt walks far bucket -> near, LIFO inside
#     a bucket (addPrim head insertion). FOGPOC_BBOLD=1 reverts the bucket depth
#     to the pre-w77 corner MEAN, so DEFAULT != BBOLD=1 (at a cluster-aimed
#     camera) proves the anchor rule is live.
#  3. FOG G4 OVER STP HOLES: Gfx_MeshDraw's STP branch is the ladder
#     textured GT4 -> SetPriority(1,1) -> semi-trans fog G4 -> SetPriority(0,0)
#     (bodyprog_80056D8C.c:1153-1166; the billboard twin billboard.c:303-335) —
#     the veil blends at the STANDING ABR-1 draw mode (the bucket-2047 DR_MODE
#     SetDrawMode(...,dtd=1,tpage 32), bodyprog_80055028.c:130-131/164-165;
#     untextured semi-trans ALWAYS blends, gpu_sw_backend.cpp:147/156), its
#     gouraud corners = dpcs(fog.color, 4096-min(ramp*16+intensity,4096))
#     (bodyprog_80056D8C.c:1090-1143). The DR_PRIO mask ladder (SetPriority =
#     GP0 0xE6, gpu_commands.cpp:316-331; the check-mask block
#     gpu_sw_backend.cpp:212-216) keeps the veil OFF the marked background
#     under a 0x0000 hole: the hole shows the pure fog wall (W104b, the
#     tree-white-halo law). FOGPOC_STPVEILON=1 restores the W79 composite
#     (hole = background + veil), so DEFAULT != STPVEILON (at a nonzero fog
#     color) proves the hole law is live. NOTE: the default THRF9FD pair has
#     fogColor (0,0,0) — the veil is identically zero there — the gate uses
#     --envpair 2,2 (the THR outdoor preset, fogColor (108,100,116),
#     MAP_EFFECTS_INFOS[1]) to make the law pixel-visible.
#  4. GPU 1024x512 PRIMITIVE LIMITS: an oversized polygon is DROPPED, not
#     clipped — MAX_PRIMITIVE_WIDTH 1024 / MAX_PRIMITIVE_HEIGHT 512
#     (gpu_types.h:16; the rejection gpu_sw_backend.cpp:452-455). The PoC's
#     raster_tri (:563-585) + the 11-bit packet-coordinate wrap (:517-531, the
#     GPUVertexPosition load, gpu_types.h:129-134 / gpu_sw.cpp:671-678).
#     FOGPOC_LIMITDBG=1 must report rejected prims on the stretch poses.
#  5. INTERLACED 480i: the --interlace presentation (sh1_raster.c
#     frame_interlace_*: the dfe=0 draw-to-hidden-field skip
#     gpu_sw_backend.cpp:230-233 with SkipDrawingToActiveField gpu.h:325-330,
#     the field scanout gpu_sw.cpp:592-609, the field toggle gpu.cpp:933-937;
#     the engine's 448-row buffer GsDefDispBuff2(0,32,0,32), draw.c:40,
#     data.h:20/26). --interlace must emit the field PNG.
#
# Run: bash tools/tests/w112_billboard_ot_gate.sh   (needs the built ./fog_poc)
set -u
BIN="${W112_BIN:-./fog_poc}"
OUT="${W112_TESTS_OUT:-/tmp/w112_billboard_ot}"
mkdir -p "$OUT"
cd "$(dirname "$0")/../.."  # tools/tests -> repo root (the --glb/--input paths are repo-relative)
GLB=glbs_all/THRF9FD.glb
CAM=input/camdat.json

PASS=0; FAIL=0
ok()  { echo "  PASS  $1"; PASS=$((PASS+1)); }
bad() { echo "  **FAIL $1"; FAIL=$((FAIL+1)); }

echo "== W112-F: the billboard/OT/fog/GPU-limits/480i law gate ($GLB) =="

# --- 1. the screen-aligned sprite rebuild is the DEFAULT (billboard.c:259-301) ---
"$BIN" --glb "$GLB" --camdat "$CAM" --input input --shot t=5,file="$OUT/align_default.png" >/dev/null 2>&1
FOGPOC_BBOLD=2 "$BIN" --glb "$GLB" --camdat "$CAM" --input input --shot t=5,file="$OUT/align_static.png" >/dev/null 2>&1
if [ -s "$OUT/align_default.png" ] && [ -s "$OUT/align_static.png" ]; then
    if cmp -s "$OUT/align_default.png" "$OUT/align_static.png"; then
        bad "screen-aligned rebuild inert (default == FOGPOC_BBOLD=2 static geometry)"
    else
        ok "screen-aligned diamond rebuild is LIVE (default != static-quad BBOLD=2)"
    fi
else
    bad "renders missing (build ./fog_poc first?)"
fi

# --- 2. the anchor-depth OT bucket (billboard.c:263-266/:329-332) ---
# A camera aimed AT a leaf cluster: the corner-MEAN rule (FOGPOC_BBOLD=1)
# layers the leaves a bucket or more too far back against the geometry they
# overlap, so the anchor rule must show as a pixel difference.
CLUSTERCAM="-265,1.8,104,-268.6,5.3,102.5"
"$BIN" --glb "$GLB" --input input --cam "$CLUSTERCAM" --shot t=0,file="$OUT/ot_anchor.png" >/dev/null 2>&1
FOGPOC_BBOLD=1 "$BIN" --glb "$GLB" --input input --cam "$CLUSTERCAM" --shot t=0,file="$OUT/ot_mean.png" >/dev/null 2>&1
if [ -s "$OUT/ot_anchor.png" ] && [ -s "$OUT/ot_mean.png" ]; then
    if cmp -s "$OUT/ot_anchor.png" "$OUT/ot_mean.png"; then
        bad "anchor-depth bucket inert (default == corner-mean BBOLD=1)"
    else
        ok "anchor-depth OT bucket is LIVE (default != corner-mean BBOLD=1 at a cluster-aimed cam)"
    fi
else
    bad "cluster-aimed renders missing"
fi

# --- 3. the fog G4 over STP holes: the hole takes NOTHING (W104b) ---
# --envpair 2,2 = the THR outdoor fog preset (fogColor 108,100,116): the
# default black-fog pair has a zero veil (the toggle is a no-op there).
"$BIN" --glb "$GLB" --camdat "$CAM" --input input --envpair 2,2 --shot t=5,file="$OUT/veil_default.png" >/dev/null 2>&1
FOGPOC_STPVEILON=1 "$BIN" --glb "$GLB" --camdat "$CAM" --input input --envpair 2,2 --shot t=5,file="$OUT/veil_on.png" >/dev/null 2>&1
if [ -s "$OUT/veil_default.png" ] && [ -s "$OUT/veil_on.png" ]; then
    if cmp -s "$OUT/veil_default.png" "$OUT/veil_on.png"; then
        bad "STP-hole veil law inert (default == STPVEILON=1 background+veil)"
    else
        ok "fog-G4-over-STP-holes law is LIVE (hole takes NOTHING; != STPVEILON=1 composite)"
    fi
else
    bad "veil renders missing"
fi

# --- 4. the GPU 1024x512 primitive limits DROP oversized prims ---
nrej=$(FOGPOC_LIMITDBG=1 "$BIN" --glb "$GLB" --camdat "$CAM" --input input --shot t=5,file="$OUT/limits.png" 2>&1 | grep -c 'LIMITDBG.*rejected prim' || true)
if [ "${nrej:-0}" -ge 1 ]; then
    ok "GPU 1024x512 primitive limit is LIVE ($nrej rejected prims on this pose)"
else
    bad "no rejected oversized prim at this pose (limit broken or pose regressed?)"
fi

# --- 5. the interlaced 480i presentation emits its field PNG ---
rm -f "$OUT/int_odd.png" "$OUT/int_even.png" "$OUT/int_480i.png"
"$BIN" --glb "$GLB" --camdat "$CAM" --input input --interlace --shot t=5,file="$OUT/int.png" >/dev/null 2>&1
if [ -s "$OUT/int_odd.png" ] || [ -s "$OUT/int_even.png" ]; then
    ok "480i interlace presentation is LIVE (field PNG written)"
else
    bad "--interlace wrote no field PNG"
fi

echo ""
echo "== W112-F gate RESULT: $PASS pass, $FAIL fail =="
[ "$FAIL" -eq 0 ] || exit 1
exit 0
