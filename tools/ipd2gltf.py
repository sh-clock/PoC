#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
 ipd2gltf — Silent Hill 1 (PS1) .IPD room files → per-room glTF 2.0 (.GLB) converter.

v11 — REWRITTEN against the FULL decompilation (shdecompilations/silent-hill-decomp)
and SwanStation.  Every structural decision below cites the decomp source it was
ported from.  v10 and earlier were written before the decomp was complete; v11
replaces the remaining reverse-engineered guesses with verbatim engine logic:
the draw-order system (subcell table + model order list), the per-object PLM
render flags, and — the fix for the flat-surface flickering — the TRIANGLE
EMISSION CONTRACT that the consumer's ordering-table machinery reconstructs
(see EMISSION CONTRACT below).

v12 — OT LAYER SEPARATION (the z-buffer layering contract).  The PS1 engine
has NO depth buffer: rooms are layered by the ordering table (section bases
+ LIFO add order), and the room data USES that — same-plane overlapping
quads from different models (and 1-PS1-unit-offset shells with the engine
winner FARTHER) are authored into the IPDs and resolved deterministically
by paint order on hardware.  A depth-buffered viewer (three.js, any glTF
renderer) cannot express painter's-order ties: those surfaces flicker
per-pixel as the camera moves.  v12 added an export-time pass that receded
each LOSING layer along the winning plane's normal (winners keep offset 0)
so the engine's composite IS the depth-buffer composite; v14 REMOVED that
pass (it mutated authored geometry and left visible seams at room
corners): geometry now ships at AUTHORED positions and the engine-exact
painter consumer (fog_poc.c) reproduces the OT composite from the SH1X
extras (ot_base + add order + buckets).  The output validator still
counts and DOCUMENTS the coincident pairs (informational).


Confirmed IPD/PLM/TIM layout (offsets are file-relative unless noted; every
field cross-verified against the decomp's runtime structs — the IPD file IS the
serialized s_IpdHeader, the PLM IS the serialized s_LmHeader):
  IPD_FILE_HEADER (84 = 0x54 bytes)  [decomp: include/bodyprog/formats/ipd.h
                                       s_IpdHeader — field names in brackets]
      u8  id            @0   = 0x14  [magic = IPD_HEADER_MAGIC 20]
      u8  flag          @1   [isLoaded]
      s8  x_pos         @2   [chunkX] (map grid X; runtime copy is set from the
                                      grid lookup, which itself comes from the
                                      FILE NAME digits via ConvertHexToS8 —
                                      world_map.c:388-393; identical values)
      s8  y_pos         @3   [chunkZ]
      u32 plm_offset    @4   [lmHdr — relocated to a pointer at load]
      u8  obj_num       @8   [modelCount] (entries in the model-info list)
      u8  pos_num       @9   [modelBufferCount] (entries in the buffer list)
      u8  unk1_num      @10  [modelOrderCount] (entries in the model ORDER list)
      u8  unk2          @11  (observed 0)
      u8  pad[8]        @12  (observed 0; nonzero is reported loudly)
      u32 obj_name_off  @20  [modelInfos — s_IpdModelInfo list, 16 bytes each]
      u32 obj_data_off  @24  [modelBuffers — s_IpdModelBuffer list, 24 bytes each]
      u8  subcell_table @28  [s_IpdHeader.textureCount + unk_1D[51]: the
                              per-subcell DRAW-RANGE table.  WorldMap_Draw
                              (world_map.c:1349-1352) indexes it
                              `&textureCount + subcellZ*10 + subcellX*2` —
                              5x5 subcells (CHUNK_SUBCELL_SIZE = Q8(8.0f),
                              world_map.c:1310), each entry (u8 start, u8
                              count) indexing the model ORDER list.  The
                              engine draws ONLY the current subcell's range
                              each frame — a spatial draw-window system.]
      u32 order_off     @80  [modelOrderList — u8[modelOrderCount] of buffer
                              indices; the buffers to draw, per subcell range]
  IPD_OBJNAME_DATA (16 bytes) = s_IpdModelInfo:
      u32 flag @0 [isGlobalPlm: 0 = mesh in the embedded PLM, 1 = in
                   <PREFIX>_GLB.PLM], char name[8] @4, s32 modelHdr_ptr @12
                   (relocated at load; ignored on disk)
  IPD_POS_HEADER (24 bytes) = s_IpdModelBuffer:
      u8  obj_num  @0  [modelInstanceCount]
      u8  unk1_num @1  [field_1 = BILLBOARD ANCHOR COUNT (the field_10 list)]
      u8  unk2_num @2  [subcellCount (the subcellPositions list)]
      u8  unk3     @3  (observed 0)
      s16 minX @4, maxX @6, minZ @8, maxZ @10  [q7_8 — the buffer's world XZ
                   bounding rect, consumed by WorldMap_SubcellVisibleCheck's
                   Vw_AabbVisibleInFrustumCheck (world_map.c:1430-1433)]
      u32 data_offset @12 [modelInstances — 36 bytes each]
      u32 unk1_offset @16 [field_10 — billboard anchors, 8 bytes each]
      u32 unk2_offset @20 [subcellPositions — Q7.8 XZ visibility rects]
      unk1 = BILLBOARD FOLIAGE ANCHOR TABLE (decompilation name: IpdModelBuffer.field_10):
      unk1_num entries x 8 bytes at unk1_offset, each (s16 x, y, z, w) in Q8 world units
      (chunk-relative) = one ANCHOR for an engine-drawn camera-facing billboard cluster;
      w selects the cluster (0 -> Gfx_BillboardDraw type 1 = 12-quad tree canopy,
      1 -> type 2 = 5-quad bush).  DEFINITIVE evidence: the Silent Hill decompilation
      (shdecompilations/silent-hill-decomp) world_map.c WorldMap_Draw iterates
      modelBuffer->field_10 AFTER that buffer's instances and calls
      Gfx_BillboardDraw(1|2, vx+chunkBoundX, vy, vz+chunkBoundZ) per entry
      (world_map.c:1378-1398); billboard_draw.c D_800AE204/D_800AE4DC hold the exact
      ring geometry (radii, angles, height offsets, quad sizes), and the leaf texture
      is the real disc file TIM/BG_ETC.TIM (filetable index FILE_TIM_BG_ETC_TIM=1799,
      66 blocks = 16896 bytes in the USA filetable; auto-discovered by name like any
      other TIM).  The engine uploads it ONCE at boot: GameState_KcetLogo_Update
      (b_konami.c:149, KcetLogoStateStep_Init) -> GameFs_BgEtcGfxLoad
      (world_draw.c:80-85) queues FILE_TIM_BG_ETC_TIM with IMAGE={.tPage={0,12},
      .clutX=192} (u=v=clutY=0) -> Fs_QueuePostLoadTim (fsqueue.c:643-676) keeps the
      TIM's own block sizes but relocates them: the 4bpp pixel block (32 halfwords
      x 256 rows = a 128x256-texel sheet) lands at VRAM page 12 (x=0+((12&0xF)<<6)=
      768, y=0) and the 11 x 16-color CLUT block lands at (192,0).  Gfx_BillboardDraw
      (billboard_draw.c:260-261) then hardcodes tPage=44 (= page 12, x=768, 4bpp;
      setPolyGT4 code 0x3C has the ST bit CLEAR so the tpage ABR bits are INACTIVE)
      and clut=140 (= VRAM (192,2) = CLUT ROW 2, the third palette of the relocated
      block) and samples the UV window u[0,63] v[128,191] (D_800AE4DC field_8/9/A/B
      -> combined halfwords 0x8000/0x803F/0xBF00/0xBF3F) = texel columns 0-63 of
      rows 128-191 of the uploaded sheet - a 64x64 window.
      The quads are OPAQUE punch-through (PS1 4bpp texel INDEX 0 is fully transparent;
      CLUT row 2's color 0 is 0x0000 with STP=0 -> ~67.6% of the window is holes,
      and the window's texels reference palette indices 0-8 only).
      TEST/LEAVES.TIM (filetable 1768) is referenced NOWHERE in the decompiled code
      (full-text search: only fileenum.h/filetable.c list it) and is NEVER used -
      v10+ has NO fallback to it (a fallback would trade accuracy for convenience;
      the sourcing is BG_ETC.TIM or a LOUD drop, per the user's instruction).
      The PLM libraries' LEAF_1/LEAF_2 single triangles are NEVER rendered by this
      path (unplaced library entries).
      DIAMOND SIZE (engine-exact, v9 CORRECTION of the v8 reading): the psyq
      library disassembly (lib/libgte/smp_02.o, function RotTransPers) ends
      `mfc2 $2, $19; ...; jr $ra; sra $2, $2, 2` -> the C helper returns
      SZ3 >> 2 (the GTE depth shifted right by 2).  Gfx_BillboardDraw then does
      `temp_a0 = ret << 2` = the RAW GTE depth (Q8 world units; view-matrix
      translations are Q8 - vw_main.c `Q12_TO_Q8(ref_x)` etc., and the mesh
      path stores the same raw depth via gte_stsz3 for its fog far-clip test
      `MIN(0x79C << (otShift+2), fog.farDistance)`), and rasterizes
      halfW_px = Q12_MULT(field_6, Q12(ReadGeomScreen()) / temp_a0)
      = field_6 * H / z.  The GTE projects a world offset dx at depth z to
      H * dx / z pixels, so the diamond's world half-width IS field_6 in FULL
      Q8 units (542 -> 2.12 m; total diamond 4.23 x 3.02 m), half-height
      field_8 (387 -> 1.51 m; the screen diamond spans 2*half_h = 3.02 m from
      the BOTTOM VERTEX at the ring position to the apex straight above it).
      Ring offsets (radius, positionY) are Q8 units applied directly (no /4).
      BILLBOARD OT BUCKET (v11, engine-verbatim): Gfx_BillboardDraw addPrims at
      `ot->org[RotTransPers_ret >> otShift]` (billboard_draw.c:317-320, 326) —
      the ANCHOR-center depth (a single RotTransPers of the quad's ring
      position), Q6 units (SZ3>>2), >> otShift(=1) — and with NO per-model
      layer base.  The consumer reconstructs this from a MASK material's four
      corners (their mean equals the anchor depth by the diamond's symmetry),
      so the billboard quads are emitted with the SAME pair pattern as mesh
      quads (see EMISSION CONTRACT) to be reconstructed as quads.
  IPD_OBJ_DATA (36 bytes) = s_IpdModelInstance { s_ModelHeader* modelHdr;
      MATRIX mat }:  s32 obj_id @0 (index into the model-info list; the engine
      relocates it to the resolved modelHdr pointer —
      WorldMap_ModelBufferLinkObjectLists, world_map.c:1273-1291), s16 rt[9]
      @4 (the GTE MATRIX 3x3 rotation, row-major, 1.3.12 fixed point, applied
      as v' = R.v — the GTE MACs compute row-dot-vector), s16 pad @22,
      s32 tx @24, s32 ty @28, s32 tz @32 (the MATRIX translation, Q8 world
      units; upper 16 bits are sign-extension of the stored 16-bit value -
      verified on all 2010 records; WorldMap_Draw adds chunkBoundX/Z directly
      to t[0]/t[2], confirming Q8)
  PLM_FILE_HEADER (20 bytes) = s_LmHeader:
      u16 id @0 = 0x0630 (byte @0 = magic '0' = LM_HEADER_MAGIC, byte @1
      = version 6 = LM_VERSION — lm.h:36-38; byte @2 is the runtime
      isLoaded bool, NOT a version, and never read by the parse below),
      u8 tex_num @3
      [materialCount], u32 tex_name_offset @4 [materials — 24 bytes each =
      s_Material], u32 obj_num @8 [modelCount; bytes 0x9..0xB are padding,
      verified zero across every provided archive], u32 obj_start_offset @12
      [modelHdrs], u32 unk_data @16 [modelOrder — unused by the map draw path]
  PLM texture names: 24 bytes each at tex_name_offset (s_Material.name)
  PLM_OBJ_HEADER (16 bytes) = s_ModelHeader (formats/model.h):
      char name[8] @0, u8 mesh_num @8 [meshCount], u8 b @9 [vertexOffset],
      u8 c @10 [normalOffset], u8 d @11 (render flags bitfield:
        bit0    = field_B_0  — alternate transform path func_8005A21C
        bits1-3 = field_B_1  — the ORDERING-TABLE SECTION BASE selector:
                   func_80057090 (bodyprog_80056D8C.c:139) computes
                   otTag = &ot->org[func_800571D0(field_B_1)] and every
                   Gfx_MeshDraw addPrim lands at
                   org[base + ((MAX_vertex_SZ >> otShift) >> 2)]:
                   0->2, 1->0, 2->4, 3->33, 4->66, 5->99 (func_800571D0,
                   verbatim).  v11 EXPORTS THE TRUE VALUE per object and
                   cross-checks the consumer's name table against it.
        bits4-5 = field_B_4  — alternate draw path func_80059D50 (1..3)
        bits6-7 = unk_B_6), u32 data_offset @12 [meshHdrs]
      vertexOffset/normalOffset (b/c): when nonzero, the engine copies each
      mesh's vertices into the shared GTE scratch AT THAT OFFSET
      (func_8005759C, bodyprog_80056D8C.c:299-325) and the pack face indices
      address the OFFSET buffer.  Every object in every provided archive has
      b=c=0 (mesh-local indices); a nonzero value is a loud, hard error in
      v11 (the offset semantics would change face indexing — refusing to
      guess, exactly like the padding checks).
  PLM_DATA_HEADER (24 bytes) = s_MeshHeader:
      u8 pack_num @0 [primitiveCount], u8 vert_num @1 [vertexCount],
      u8 num_c @2 [normalCount], u8 num_d @3 [unkCount_3],
      u32 pack_offset @4 [primitives], u32 vert_xy_offset @8 [verticesXy],
      u32 vert_z_offset @12 [verticesZ], u32 normal_offset @16 [normals],
      u32 end_offset @20 [unkPtr_14 — the normal SLOT table]
  vertices:  vert_xy = s16 x,y per vertex (4 bytes each); vert_z = s16 z (2 bytes each)
  normals:   num_c entries of 4 bytes at normal_offset: (s8 nx, s8 ny, s8 nz, u8 slot_count)
             followed at end_offset by num_d 1-byte entries: slot -> vertex index.
             A pack corner references slot j = pack.normals[k]; its vertex is B[j] and its
             normal vector is A[g] where g is the group whose cumulative slot range
             contains j.  EVIDENCE: sum(slot_count)==num_d for 1936/1936 meshes,
             B[slot]==faces[k] for 280500/280500 corners, and this interpretation makes
             dot(cross(v1-v0,v2-v0), n) positive for 100% of faces.
             DEVIATION from legacy: the legacy tool read A[normals[k]] directly, which
             selects the wrong normal for most corners (only valid by accident when
             normals[k] < num_c) - corrected here.  The legacy also did not rotate
             object-local normals by the instance rotation matrix; we do.
  packs (20 bytes) = s_Primitive:
             u8 u0@0, v0@1, u16 cba@2, u8 u1@4, v1@5,
             u8 tex_num:7|stp:1 @7 (byte 6 is s_Primitive's bitfield view:
             materialIdx:7 | isTransparent:1 — the engine's
             `prim->bits1.flags & (1 << 15)` semi-transparency test,
             bodyprog_80056D8C.c:849),
             u8 u2@8, v2@9, u8 u3@10, v3@11,
             u8 faces[4] @12 [faceIdxs], u8 normals[4] @16 [field_10]
             quads are triangulated by the GPU as (v0,v1,v2) + (v1,v3,v2)
             (the PS1 GT4's two triangles; the corner order is a Z pattern —
             corners 1 and 2 are ADJACENT, the shared edge v1-v2 is the
             diagonal); faces[3]==0xFF or faces[3]==faces[2] marks a triangle
             (the second GT4 triangle is degenerate — it rasterizes to zero
             area exactly like the real hardware, see EMISSION CONTRACT).
  TIM (4bpp CLUT): 8-byte header (u8 id@0=0x10, u8 flags@4: bits0-1 bpp, bit3 has-CLUT),
      u32 clut_len @8 (includes its own 12-byte header), u16 cx@12, cy@14, cw@16, ch@18,
      CLUT data @20; image block at 8+clut_len: u32 img_len, u16 x,y,w,h, data at +12.
      4bpp: low nibble = even pixel.  CLUT color = BGR555 + STP bit.
      cba selects palette: px=(cba&0x3F)<<4, py=(cba&0x7FC0)>>6;
      palette byte offset = py*cw*2 + px*2 (VRAM-linear, legacy-identical).

DRAW ORDER (v11, engine-verbatim — world_map.c WorldMap_ChunksDraw/WorldMap_Draw):
  The engine's per-frame add order is: active chunks in order -> for the
  CURRENT subcell (the one containing the camera), the modelOrderList range
  [start, start+count) -> each buffer's instances in order, then that
  buffer's billboard anchors -> per instance: the model's meshes in order ->
  Gfx_MeshDraw's primitives in pack order.  Ordering-table ties (two quads in
  the same OT bucket) resolve LIFO: the FIRST-added quad is drawn LAST and
  wins — so the add order IS the layering.
  MEASURED on the provided corpus (THRF9FD): every one of the 25 subcell
  ranges lists its buffers in ASCENDING index order — the order list is a
  spatial SELECTION system (which buffers to draw near the player), not a
  reordering.  Therefore the engine's within-frame buffer order equals the
  file's buffer order everywhere, and the export emits: buffers in file
  order, instances in file order, meshes in PLM order, packs in pack order,
  billboards after their own buffer's instances (world_map.c:1378 runs the
  field_10 loop after the instance loop) — the engine's add order for every
  co-drawn pair, verified per subcell.  (Buffers that no subcell range
  references are never drawn by the engine; they are still exported — the
  wallpaper shows the whole scene, a documented static deviation — and
  reported loudly.)

EMISSION CONTRACT (v11 — THE flat-surface flicker fix):
  The consumer (the wallpaper engine, fog_poc.c) has NO depth buffer: it
  reconstructs each source quad from the GLB triangle stream by the pattern
  idx[k+3]==idx[k+1] && idx[k+5]==idx[k+2] and then applies the ENGINE's
  per-quad ordering-table semantics verbatim (Gfx_MeshDraw,
  bodyprog_80056D8C.c:690-997):
    * OT bucket = otBase + ((MAX of the FOUR vertex depths >> 1) >> 2)
      (lines 705-717: field_18 = max over all four faceIdx vertices), with
      `<=0 -> no entry`, `<=32 -> 32`, `> far -> whole quad skipped`;
    * backface cull = the dual gte_NormalClip test (lines 734-748 and the
      identical blocks in every fog/enum branch): the quad is skipped iff
      nclip(v0,v1,v2) <= 0 AND nclip(v3,v1,v2) >= 0 — draw iff EITHER drawn
      triangle is front-facing (this is what keeps grazing, near-edge-on
      quads STABLE: one half still front-facing draws the whole quad);
    * within a bucket: LIFO by add order.
  v10 and earlier emitted the reversed-winding pair (v2,v1,v0)+(v2,v3,v1):
  the same corner SETS and the same glTF CCW orientation, but the pair
  CANNOT match the reconstruction pattern (idx[k+3]=v2 != idx[k+1]=v1) —
  measured on the shipped GLB: 0.2% of quads reconstructed, 6302 lone
  triangles.  Every quad then degraded to two independent triangles with
  per-TRIANGLE buckets (a quad's halves can split across buckets) and a
  per-triangle cull with an undefined 4th vertex — the two mechanisms behind
  the frame-to-frame popping on flat surfaces (floors at grazing angles near
  the fog horizon have near-degenerate screen triangles whose nclip sign
  flips with the GTE vertex snap each frame).
  v11 emits every quad as (v0,v2,v1) + (v2,v3,v1):
    * identical corner sets, identical diagonal (v1-v2), identical glTF CCW
      orientation and pixel coverage as v10 (the three.js editor render is
      UNCHANGED — only the index order inside the stream moves);
    * the pattern matches: idx[k+3]=v2==idx[k+1], idx[k+5]=v1==idx[k+2] —
      the consumer reconstructs vi=(v0,v2,v1,v3), a permutation of the four
      corners, so its max-depth bucket and far cull run over ALL FOUR
      vertices exactly like the engine;
    * degenerate triangles (faces[3]==0xFF or ==faces[2]): the second
      triangle is STILL EMITTED with v3:=v2 — a zero-area triangle that
      rasterizes to nothing exactly like the GT4 on real hardware, keeping
      the pack a reconstructable quad (the engine's own second nclip is 0
      for these, and the consumer's reconstructed cull reproduces exactly
      that).  v10 DROPPED the second triangle, turning every one of the 632
      triangle-packs into lone triangles on the broken per-triangle path.
  Billboard (MASK) quads are emitted with the engine's own GT4 pair
  (top,right,left)+(right,bottom,left) — setXY4's corner order,
  billboard_draw.c:285-289 — so they reconstruct as quads too (their
  MASK bucket is the anchor-center depth, reproduced from the four corners'
  mean).

Coordinate conversion (documented):
  source: PS1 world with Y pointing DOWN (height = -Y; evidence: YUKA='floor'
  objects sit at each room's maximum source Y and their winding/normals point
  to the +Y (downward/ground) side, so the player-visible side is -Y = up).
  glTF :  pos = ( (x + 10240*x_pos), -(y), -(z + 10240*y_pos) ) / 256
          nrm = normalize( -(R*(nx,ny,nz)) mapped by (x,-y,-z) )
          The position map is a 180-degree rotation about X (determinant +1,
          orientation-preserving).  Because the PS1 GPU front face is the winding
          LEFT-hand (void) side, triangle winding is REVERSED from the stored order
          and normals are NEGATED, so glTF front faces (CCW) and normals both point
          into the room void - identical to the legacy OBJ tool's orientation.
  UV   :  glTF origin is top-left, PS1 UV origin is top-left: uv = (u/img_w, v/img_h).
"""
import argparse
import hashlib
import json
import logging
import math
import os
import struct
import sys
from dataclasses import dataclass, field

import numpy as np

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

log = logging.getLogger("ipd2gltf")

# ---------------------------------------------------------------------------
# constants
# ---------------------------------------------------------------------------
SCALE = 1.0 / 256.0        # PS1 unit -> meters (legacy map scale, made exact)
# World units per map grid cell.  AUTHORITATIVE (v8, silent-hill-decomp):
#   include/bodyprog/map/terrain.h:  #define CHUNK_SIZE 40.0f
#   src/bodyprog/world/world_map.c:  chunkBoundX = ipdHdr->chunkX * Q8(CHUNK_SIZE)
#     -> every world-space placement (geometry + billboard anchors) uses
#        signed_cell * 10240 Q8 units (256 units = 1 m).
#   The room's cell comes from the file name's last 4 hex digits via
#   ConvertHexToS8() (world_map.c) - identical to our s8(x@2)/s8(y@3) reads.
# The legacy sh_ipd2obj tool hardcoded map_max = 10246 (a MEASURED max geometry
# extent, not the game's cell stride) - 6 units (2.3 cm) per cell of drift;
# rectified to the engine value in v8 per the decompilation ground truth.
MAP_CELL = 10240           # = Q8(CHUNK_SIZE=40.0f) world units per map cell
GLTF_MAGIC = 0x46546C67   # ASCII "glTF" little-endian
CHUNK_JSON = 0x4E4F534A    # 'JSON'
CHUNK_BIN = 0x004E4942     # 'BIN'

u8 = lambda b, o: b[o]
s8 = lambda b, o: struct.unpack_from("<b", b, o)[0]
u16 = lambda b, o: struct.unpack_from("<H", b, o)[0]
s16 = lambda b, o: struct.unpack_from("<h", b, o)[0]
u32 = lambda b, o: struct.unpack_from("<I", b, o)[0]
s32 = lambda b, o: struct.unpack_from("<i", b, o)[0]


# ---------------------------------------------------------------------------
# SH1X v3 — ENGINE FX TABLES, VERBATIM from silent-hill-decomp.
# These do NOT live in IPD/PLM files (they live in decomp C tables + map
# overlay scripts), so the converter emits them HARDCODED with the source
# file:line in every comment. Consumers treat any absent v3 field as
# "feature off, render exactly as before" (old v2 GLBs stay supported).
# Design doc: docs/SH1X_EXTRAS_V3_FX.md. Grounds: session10_evidence/
# {WATER,LENS,ANIMS_MAPLINK,FLASHLIGHT}.md (verbatim quotes).
# ---------------------------------------------------------------------------

# Map_EffectTexturesLoad switch — src/bodyprog/gfx/env_effects.c:104-169.
# MapIdx values from include/bodyprog/map/map.h:26-70. Flag names from
# include/bodyprog/gfx/env_effects.h:4-14 (EffectTextureFlag_* enum).
# EventFlag conditions (47/284/306) are story flags; the engine loads the
# effect only while the flag is UNSET (checked at map load).
#
# W102 A6-F4: the mapIdx-keyed table below is REMOVED as dead code — it
# was superseded by the OVERLAY-keyed _OVERLAY_ENV_FX (W76) at the last
# emission site (_room_env_fx binds by the room's SH1X.env overlay, never
# by mapIdx) and had zero remaining references. Its content survives in
# the overlay table below (the mapIdx comments ride there): 1 Glass, 5/6
# Water, 8 Fire|Ef, 20/23 Fire, 27 Blood, 29/36 WaterRefract.

# W76: the OVERLAY-bound effect textures the v3 emission skipped (the
# fire/glass/blood families). The engine's mapIdx rows map to the
# overlays per the decomp comments; a room GLB resolves its overlay via the
# SH1X.env binding (room_env_table.json), so these are now emitted per room
# (the unbiased data — the players' particle systems are the follow-up).
# NOTE the "tim" value is the LIST of TIMs the engine loads for the overlay
# (env_effects.c:142-144,209-218): the Fire|Ef row loads BOTH FIRE.TIM and
# EF.TIM, so the emitted envEffects.tim is a list there and a 1-element
# list for every other family (the C consumer gates on effectTexFlag only,
# sh1_scene.c:1026-1039).
_OVERLAY_ENV_FX = {
    "MAP0_S01": ("Glass", ["GLASS.TIM"], 47),
    "MAP1_S05": ("Fire|Ef", ["FIRE.TIM", "EF.TIM"], None),
    "MAP3_S05": ("Fire", ["FIRE.TIM"], 284),
    "MAP4_S01": ("Fire", ["FIRE.TIM"], 306),
    "MAP4_S05": ("Blood", ["BLOOD.TIM"], None),
}


# s_WaterZone tables — src/bodyprog/sys/map_info.c:389-401 (WATER_LIGHT_
# ZONES_0/1), struct include/bodyprog/map/map.h:271-281 (s_WaterZone:
# u8 isEnabled; q11_4 illumination; q11_4 minX/maxX/minZ/maxZ — the decomp
# inits them with Q4(...) so the raw q11_4 equals meters*16; illumination
# 8 = water plane height in the same Q4).
# ONLY the two sewer areas carry water zones (map_info.c:527-528).
_WATER_ZONES = {
    "DR":  [(True, 8, -120.0, 80.0, -120.0, 40.0),
            (True, 8,    0.0, 40.0,    0.0, 80.0)],   # !JAP0 row included
    "DRU": [(True, 8, -160.0,  40.0, -160.0, 160.0),
            (True, 8, -160.0, 160.0, -160.0,  40.0)],
}

# MAP_INFOS — src/bodyprog/sys/map_info.c:515-532 (tag + flags per area).
# activeChunks: OneActiveChunks->1, TwoActiveChunks->2, else 4 (WorldGfx_
# MapInit, src/bodyprog/world/draw.c:242-273). isExterior = !MapFlag_
# Interior. MapType indices at include/bodyprog/map/map.h:111-126.
_MAP_INFOS = [
    # (tag, activeChunks, isExterior)   MapType
    ("THR", 4, True),   # 0  Old Silent Hill
    ("SC",  2, False),  # 1  school (A)
    ("SU",  2, False),  # 2  school (B) nightmare
    ("SPR", 4, True),   # 3  resort (A)
    ("SPU", 4, True),   # 4  resort (B)
    ("RSR", 4, True),   # 5  lakeside (A)
    ("RSU", 4, True),   # 6  lakeside (B)
    ("APR", 4, True),   # 7  apartments (A)
    ("APU", 4, True),   # 8  apartments (B)
    ("ER",  2, False),  # 9  interiors (misc)
    ("ER",  2, False),  # 10 (same tag; map7 headers bind this row)
    ("DR",  4, True),   # 11 real sewers
    ("DRU", 4, True),   # 12 alt sewers
    ("HP",  2, False),  # 13 hospital (A)
    ("HU",  2, False),  # 14 hospital (B)
    ("XXX", 4, True),   # 15 MapFlag_3 (special)
]

# Overlay (mapN_sXX) -> area tag binding — every src/maps/*/header.c
# `.mapInfo = &MAP_INFOS[...]` line, verbatim (evidence: ANIMS_MAPLINK.md;
# map0_s00/header.c:43 THR ... map7_s03/header.c:43 ER2).
# v27 CORRECTION (map_info.c:515-532 read directly): the RUNTIME tag
# string for BOTH ER-area MAP_INFOS entries (ER and the map7 "ER2") is
# "ER" — the nowhere overlays bind to the SAME ER-prefixed room files
# (the second of the two { "ER", ... } rows). Room files are always
# TAG+4hex; there are no ER2-prefixed files on disc.
_OVERLAY_TO_TAG = {
    "MAP0_S00": "THR", "MAP0_S01": "THR", "MAP0_S02": "ER",
    "MAP1_S00": "SC",  "MAP1_S01": "SC",  "MAP1_S02": "SU",
    "MAP1_S03": "SU",  "MAP1_S04": "SU",  "MAP1_S05": "SU",
    "MAP1_S06": "SC",  "MAP2_S00": "THR", "MAP2_S01": "ER",
    "MAP2_S02": "SPR", "MAP2_S03": "THR", "MAP2_S04": "ER",
    "MAP3_S00": "HP",  "MAP3_S01": "HP",  "MAP3_S02": "HU",
    "MAP3_S03": "HU",  "MAP3_S04": "HU",  "MAP3_S05": "HU",
    "MAP3_S06": "HP",  "MAP4_S00": "SPR", "MAP4_S01": "ER",
    "MAP4_S02": "SPU", "MAP4_S03": "SPU", "MAP4_S04": "HU",
    "MAP4_S05": "SPU", "MAP4_S06": "SPR", "MAP5_S00": "DR",
    "MAP5_S01": "RSR", "MAP5_S02": "ER",  "MAP5_S03": "ER",
    "MAP6_S00": "RSU", "MAP6_S01": "ER",  "MAP6_S02": "RSU",
    "MAP6_S03": "DRU", "MAP6_S04": "APU", "MAP6_S05": "APU",
    "MAP7_S00": "ER",  "MAP7_S01": "ER",  "MAP7_S02": "ER",
    "MAP7_S03": "ER",
}

# Prop anims — code-driven WorldObjects (decomp map overlay scripts).
# There is NO data-driven prop animation in SH1 (ANM is characters-only);
# every animated prop is C code calling WorldObjects_Add per frame
# (ANIMS_MAPLINK.md, section A5). The converter emits the VERBATIM driver
# parameters. Coordinates are ENGINE Q12 meters (y-down); consumers apply
# the standard axis map (x,-y,-z). NOTE: no windmills exist in SH1
# (verified zero decomp hits — the user's example is aspirational).
# W87-F RE-VERIFICATION (the full sweep of all 43 overlays):
#   * zero windmill/fuusha/kazaguruma hits in the decomp source (byte-
#     searched src/ + include/; the only "WIND" strings are WINDOW_H
#     WorldObjects and StREWIND in psyq/libds.h:163);
#   * the complete WorldObject model-name inventory (every
#     WorldObject_Init/PlacementInit/ModelNameSet across maps/) has NO
#     windmill — the only rotating-blade models are FAN_HIDE (map1_s02,
#     the 2 nightmare-school fans) and FAN0_HID (map4_s02, the 16-fan
#     array), both catalogued below;
#   * the room-geometry "WIND"-named models are FLAT WALL PANELS, not
#     windmills: WIND1_FA (3.24x1.49x0.17 m) / WIND2_FA (3.24x0.78x0.17)
#     in SC0103 and WINDX_HI (1.14x3.24x0.32) x3 in SC0200 — windows/
#     notice boards (bbox-measured from the GLBs);
#   * the nearest candidate, ROT_POL2 (map6_s04_2.c:3432
#     WorldObject_ModelNameSet(&g_WorldObject3, "ROT_POL2")), is DEAD
#     DATA: it is the file's ONLY reference — never WorldObjects_Add'ed,
#     and no room GLB carries the model;
#   * the "windmills" memory traces to the THRF906 Balkan wheelchair's
#     spoked wheels (WHEEL1_H/WHEEL2_H spinRng, map0_s00_2.c:1188-1240),
#     long nicknamed "windmill wheels" in the WORKLOG — see the
#     animtests/ANIMS.md W87-F relabel.
# ---- v36: the TV screen paint tables (func_800D88C8, map4_s03) --------
# Decoded VERBATIM from VIN/MAP4_S03.BIN (the compiled map overlay, load
# base g_OvlDynamic = 0x800C9578, main.c:26): D_800DB7D4 @0x1225C,
# D_800DB7E4[3][3] @0x1226C, D_800DB874[16] @0x122FC (16 entries x 10
# bytes, ending exactly at D_800DB914 = 0x800DB874+0xA0), plus the static
# D_800DB91C init (clutX=448). The anchor (Q12(160),Q12(0),Q12(40)) and
# the flicker 188/164/(pad&0xB) are func_800D7718 literals
# (map4_s03.c:535-548). Corner pairs are RAW Q8 offsets from the anchor;
# the cross-wiring (c1=(B.x,A.y,B.z), c2=(A.x,B.y,A.z)) is
# func_800D761C (map4_s03.c:492-501), applied by the CONSUMERS.
_TV_PAINT_SCREENS = [
    {"big": 0, "cA": [1009, -565, 3018], "cB": [782, -394, 3018]},
    {"big": 0, "cA": [754, -565, 3018], "cB": [526, -394, 3018]},
    {"big": 0, "cA": [498, -565, 3018], "cB": [269, -394, 3018]},
    {"big": 0, "cA": [1009, -373, 3018], "cB": [782, -202, 3018]},
    {"big": 0, "cA": [754, -373, 3018], "cB": [526, -202, 3018]},
    {"big": 0, "cA": [498, -373, 3018], "cB": [269, -202, 3018]},
    {"big": 0, "cA": [1009, -181, 3018], "cB": [782, -10, 3018]},
    {"big": 0, "cA": [754, -181, 3018], "cB": [526, -10, 3018]},
    {"big": 0, "cA": [498, -181, 3018], "cB": [269, -10, 3018]},
    {"big": 1, "cA": [1847, -728, 3423], "cB": [1440, -295, 3016]},
]
_TV_PAINT_STYLES = [
    {"tp": 0x1D, "clut": 0x05C, "u0":   8, "v0": 212, "du":   1, "dv":  1, "ru":  0, "rv":  0},
    {"tp": 0x1D, "clut": 0x01C, "u0":   0, "v0":   0, "du":  40, "dv": 55, "ru": 68, "rv": 60},
    {"tp": 0x1D, "clut": 0x05C, "u0":   0, "v0": 128, "du": 124, "dv": 62, "ru":  4, "rv":  1},
    {"tp": 0x1D, "clut": 0x05C, "u0":   0, "v0": 192, "du": 124, "dv": 62, "ru":  2, "rv":  0},
    {"tp": 0x1D, "clut": 0x01C, "u0": 128, "v0": 128, "du":  96, "dv": 56, "ru": 32, "rv":  8},
    {"tp": 0x0C, "clut": 0x15C, "u0": 128, "v0":   0, "du": 120, "dv": 62, "ru":  2, "rv":  0},
    {"tp": 0x0C, "clut": 0x19C, "u0": 128, "v0": 128, "du": 125, "dv": 62, "ru":  3, "rv":  0},
    {"tp": 0x0C, "clut": 0x19C, "u0": 128, "v0": 192, "du": 125, "dv": 62, "ru":  3, "rv":  0},
    {"tp": 0x0D, "clut": 0x19C, "u0":   0, "v0":   0, "du": 125, "dv": 62, "ru":  3, "rv":  0},
    {"tp": 0x0D, "clut": 0x19C, "u0":   0, "v0":  64, "du": 125, "dv": 62, "ru":  3, "rv":  0},
    {"tp": 0x0D, "clut": 0x19C, "u0":   0, "v0": 128, "du": 125, "dv": 62, "ru":  3, "rv":  0},
    {"tp": 0x0D, "clut": 0x19C, "u0":   0, "v0": 192, "du": 125, "dv": 62, "ru":  3, "rv":  0},
    {"tp": 0x1C, "clut": 0x29C, "u0":   0, "v0": 128, "du": 125, "dv": 62, "ru":  3, "rv":  0},
    {"tp": 0x1C, "clut": 0x29C, "u0":   0, "v0": 192, "du": 122, "dv": 62, "ru":  6, "rv":  0},
    {"tp": 0x1C, "clut": 0x2DC, "u0": 128, "v0": 128, "du": 125, "dv": 62, "ru":  3, "rv":  0},
    {"tp": 0x1C, "clut": 0x29C, "u0": 128, "v0": 192, "du": 122, "dv": 62, "ru":  6, "rv":  0},
]


_WATER_FLOOR_SRC = (
    "func_8008E4EC lens_flare.c:497-502 (img0 {tPage{0,13}} all-zero -> "
    "Material_FsImageApply materials.c:130-160: field_E=45 = 4bpp page-13 "
    "x832 ABR-1 ADDITIVE, field_10=0 -> CLUT (0,0)) + WorldMap_"
    "TexturesInit map.c:137-190 (fullPage slot i: CLUT strip (16*i, 0); "
    "pixels (512+64*i, 0) holds for slots 0-2 ONLY — slots 3-7 are "
    "tpages 21-25 = VRAM x 320..576, y-base 256, map.c:150-167) + "
    "Texture_Get materials.c:178-222 (slots in PLM "
    "material-table order) + LmFilter_IsHalfPage map.c:1226-1241 (name "
    "ends 'H' = half page)"
)


# ---------------------------------------------------------------------------
# v45 (S22 water-texture audit): the DR_WAVE live-tile machinery, emitted as
# GLB data so consumers reproduce the engine water WITHOUT any hardcoded
# asset.  All engine facts below are byte/code-verified:
#   - Map_EffectTexturesLoad env_effects.c:164-168/201-202 loads
#     DR_WAVE.TIM via Fs_QueueStartReadTim(&D_800A908C); Fs_QueuePostLoadTim
#     (fs_queue.c:643-678) relocates pixels to page 13 x=832 y=0 and the
#     CLUT strip (rows 0..1) to (224,0) — the TIM's own (0,0) header rects
#     are overridden by the descriptor (data.c:118
#     {tPage{0,13}, u=0, v=0, clutX=224, clutY=0}).
#   - func_8008E5B4 (lens_flare.c:525-608) re-draws the 32x32 live tile at
#     VRAM (832,224) every frame the light stands inside a water zone: two
#     32x32 POLY_FT4s (tpage 45 = 4bpp, TX 13 (x 832), ABR-1 ADDITIVE, clut
#     WATER_CLUT (224,0) row 0, prim color (128,128,128) = identity
#     modulation) into the draw-area rect D_800AFDA4 {832,224,32,32}:
#       poly[0] OPAQUE:  window u 0..32,  v (ctr>>1)&0x1F .. +32
#       poly[1] SEMI:    window u ((ctr+1)>>2)&0x1F .. +32, v 8..40
#     ctr = D_800AFDAC, ++ when g_DeltaTime != 0 (lens_flare.c:554-557).
#   - The 15-bit halfwords the two quads write keep the texel STP bit
#     (swanstation gpu_sw_backend.cpp:131 carries (texture_color.bits &
#     0x8000) through the modulation); every DR_WAVE CLUT entry >= 0x8000,
#     so every tile texel ends STP-set (only a blue-field saturation
#     bA+bB>31 clears bit 15 — blargg carry — never reached by the shipped
#     art, max 14+14=28).
#   - The MIZ water-floor models (field_B_4 = 1) draw through
#     func_80059E34(1) (bodyprog_80056D8C.c:1435-1560): tpage forced to
#     (prim->u1 & 0x1FFFFF)|(0x140<<16) = 0x14D — bits 7-8 = 2 (15-bit
#     DIRECT color), bits 5-6 = 2 (ABR-2 B-F SUBTRACTIVE) — flat color
#     (56,56,56) (packedColor 0x2E383838), FIXED OT bucket org[640], NO fog
#     veil; the prims sample the live tile as RGB555 with page-texel UVs
#     u 0..31 / v 224..255 (byte-verified across the DR corpus).
#   - The v33..v44 GLBs normalized those UVs against the DR_WAVE sheet
#     (128x64) -> v 3.5..3.98 OUT of glTF range and embedded the raw sheet
#     as the material texture: every non-waterLive consumer rendered
#     garbage.  v45: the material texture is the LIVE TILE (the ctr=0
#     composite) and the UVs are tile-relative (u/32, (v-224)/32).
# ---------------------------------------------------------------------------
def _dr_wave_parts(tim):
    """(idx array, clut rows) from a DR_WAVE TimFile — the raw 4bpp sheet."""
    w, h = tim.width, tim.height          # 128 x 64 texels
    img = np.frombuffer(tim.img_data, dtype=np.uint8)
    if img.size < w // 2 * h:
        img = np.pad(img, (0, w // 2 * h - img.size))
    img = img[: w // 2 * h].reshape(h, w // 2)
    idx = np.empty((h, w), dtype=np.uint8)
    idx[:, 0::2] = img & 0x0F            # low nibble = even u (decode() parity)
    idx[:, 1::2] = img >> 4
    rows = []
    for r in range(tim.clut_h):
        rows.append([int(c) for c in struct.unpack_from(
            f"<{tim.clut_w}H", tim.clut_data, r * tim.clut_w * 2)])
    return idx, rows


def _dr_wave_live_tile(tim):
    """The 32x32 live tile at ctr=0, EXACT per func_8008E5B4 (lens_flare.c:
    525-608): poly[0] OPAQUE window (u 0..32, v 0..32) then poly[1] SEMI
    ABR-1 ADDITIVE window (u 0..32, v 8..40) over it, per-5-bit-channel
    saturating add, STP carried (bit 15).  Returns the RGBA uint8 tile
    (32x32x4) — the engine writes 15-bit halfwords; the 8-bit view is the
    PS1 DAC bit replication (v<<3 | v>>2) exactly like TimFile.decode."""
    idx, rows = _dr_wave_parts(tim)
    if len(rows) < 2 or idx.shape != (64, 128):
        return None, rows
    pal0 = np.array(rows[0], dtype=np.uint16)
    vA, uB, vB = 0, 0, 8                  # ctr=0: (0>>1)&0x1F = 0, ((0+1)>>2)&0x1F = 0
    A = pal0[idx[vA:vA + 32, 0:32]]        # layer A: rows 0..31, cols 0..31
    B = pal0[idx[vB:vB + 32, uB:uB + 32]]  # layer B: rows 8..39,  cols 0..31
    ch = lambda c, s: ((c >> s) & 0x1F).astype(np.int16)
    r5 = np.clip(ch(A, 0) + ch(B, 0), 0, 31)
    g5 = np.clip(ch(A, 5) + ch(B, 5), 0, 31)
    b5 = np.clip(ch(A, 10) + ch(B, 10), 0, 31)
    # bit 15 of the additive result: fg STP carried; a blue-field saturation
    # (bA+bB>31) would clear it (never reached by the shipped art).  Layer A
    # alone also leaves bit 15 set (every CLUT entry >= 0x8000) — the tile
    # is STP-set everywhere either way.
    rep = lambda v: ((v << 3) | (v >> 2)).astype(np.uint8)
    tile = np.stack([rep(r5), rep(g5), rep(b5),
                     np.full(r5.shape, 255, dtype=np.uint8)], axis=-1)
    return tile, rows


def _dr_wave_payload(resolver, room_name, report):
    """The SH1X.envEffects.waterRefract block — the full DR_WAVE payload
    (upload rects, CLUT rows, raw nibbles, live-tile layer formulas) so
    compatible players regenerate the animated tile from the GLB alone.
    Graceful no-op (None) when DR_WAVE.TIM does not resolve."""
    entry = None
    try:
        entry, _rec = resolver.resolve("DR_WAVE", room_name)
    except Exception:
        entry = None
    if entry is None:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: waterRefract: DR_WAVE.TIM not resolved — "
                f"the live-tile payload omitted (the room's static floor "
                f"texture stays the ctr=0 composite already embedded)")
        return None
    try:
        tim = TimFile("DR_WAVE", entry.read_bytes())
        tile, rows = _dr_wave_live_tile(tim)
    except Exception as e:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: waterRefract: DR_WAVE.TIM: {e}")
        return None
    if tile is None:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: waterRefract: DR_WAVE.TIM is "
                f"{tim.width}x{tim.height} {tim.clut_w}x{tim.clut_h} CLUT "
                f"— not the 128x64/2-row sheet; payload omitted")
        return None
    nibbles = tim.img_data
    return {
        "upload": {
            "pixels": [832, 0], "clut": [224, 0], "clutRows": len(rows),
            "src": "Fs_QueuePostLoadTim fs_queue.c:643-678 + D_800A908C "
                   "data.c:118 {tPage{0,13}, u=0, v=0, clutX=224, "
                   "clutY=0}; Map_EffectTexturesLoad env_effects.c:201-202",
        },
        "srcSize": [tim.width, tim.height],
        "srcBpp": 4,
        "pixels": _b64(nibbles),
        "pixelsNote": "the 4096 TIM img_data bytes verbatim (4bpp: 2 "
                      "texels/byte, LOW nibble = even u — the TimFile "
                      "layout; b64). Same encoding as SH1X.waterTex.",
        "clut": rows,
        "liveTile": {
            "vramRect": [832, 224, 32, 32],
            "layers": [
                {"quad": 0, "blend": "opaque", "tpage": 45, "clutRow": 0,
                 "primColor": [128, 128, 128],
                 "u": [0, 32], "v0": "(ctr>>1)&0x1F", "vSpan": 32},
                {"quad": 1, "blend": "semi ABR-1 ADDITIVE (tpage 45 "
                                     "bits 5-6 = 01)", "clutRow": 0,
                 "primColor": [128, 128, 128],
                 "u0": "((ctr+1)>>2)&0x1F", "uSpan": 32, "v": [8, 40]},
            ],
            "ctr": "D_800AFDAC: ++ while g_DeltaTime != 0 inside "
                   "func_8008E5B4 (lens_flare.c:554-557), which runs every "
                   "frame the light stands inside a water zone "
                   "(shLensFlareExec lens_flare.c:79-93)",
            "stp": "every DR_WAVE CLUT entry >= 0x8000 -> every composite "
                   "texel STP-set (bit 15; the modulation carries it, "
                   "swanstation gpu_sw_backend.cpp:131); only blue-field "
                   "saturation (bA+bB>31) clears bit 15 — unreachable by "
                   "the shipped art (max 14+14)",
            "src": "func_8008E5B4 lens_flare.c:525-608",
        },
        "consumers": {
            "glint": "func_8008E794 lens_flare.c:610-681 — clut row+1 "
                     "((224,1)), window u 64..127 v 0..31, OT bucket 641",
            "causticRing": "func_8008EA68 lens_flare.c:683+ — the G4/G3 "
                           "ring + glint at OT buckets 641/639",
            "ripple": "map5_s00 quads — NOT this sheet: mesh tpage 43 "
                      "(0x2B, ABR-1 additive) / sprite tpage 75 (0x4B, "
                      "ABR-2 subtractive), both page 11 x 704 = the "
                      "boot-loaded BLD.TIM strip (env_effects.c:126 + "
                      "data.c:117 D_800A9084), u 224..255, v 160+(sel<<5) "
                      "(map5_s00.c:160-161/227-228)",
        },
        "src": "DR_WAVE.TIM (verbatim bytes above) + lens_flare.c",
    }


def _room_water_floor(room, resolver, report):
    """v37: SH1X.waterFloor — the room's slot-0 CLUT row 0 (16 raw u16).

    V44 (the VIN water-CLUT research) — THE CORRECT INTERPRETATION:
    the MIZ water-floor models (field_B=0x10, the ONLY users of the
    DWAVE material in the shipped DR corpus) draw through
    func_80059E34(1): a FLAT code-0x2E POLY_FT4 whose tpage is FORCED
    to 15-bit DIRECT color (prim->u1 | 0x140<<16,
    bodyprog_80056D8C.c:1546), flat color (56,56,56) (0x2E383838),
    fixed OT bucket org[640] — the live 32x32 tile at (832,224) is
    sampled as RGB555 DIRECTLY, NO CLUT. The nibble/CLUT interpretation
    was func_80059E34's UNUSED arg0==2 variant (var_a2=0x20). The
    prim UVs are u 0..31 / v 224..255 in 15-bit texel units (u8
    byte-verified in DR0100/DR01FE/DR01FF/DRFD00/DRFDFE + DRU0000/0100/
    0200). This block is emitted RECORD-ONLY (consumer compat/audit);
    the direct-color consumer (fog_poc.c v44) never reads it.

    Emitted ONLY for rooms whose material table carries "DWAVE" (the
    waterLive floor material) AND whose slot-0 TIM resolves locally; a
    miss emits nothing (graceful no-op).
    """
    if room.plm is None:
        return None
    names = []
    for raw in room.plm.tex_raws:
        names.append(raw[:8].decode("ascii", "replace").rstrip("\x00"))
    if not any(n == "DWAVE" for n in names):
        return None
    slot0 = None
    for n in names:
        if n.endswith("H"):        # LmFilter_IsHalfPage map.c:1226-1241
            continue
        slot0 = n
        break
    if slot0 is None:
        return None
    entry = None
    try:
        entry, _rec = resolver.resolve(slot0, room.name)
    except Exception:
        entry = None
    if entry is None:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room.name}: waterFloor: slot-0 TIM {slot0} not resolved — "
                f"waterFloor extras omitted (legacy floor path)")
        return None
    try:
        tim = TimFile(slot0, entry.read_bytes())
        row, _py = tim.palette(0)
    except Exception as e:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room.name}: waterFloor: slot-0 TIM {slot0}: {e}")
        return None
    return {
        "clutSource": slot0,
        "clut15": [int(c) & 0xFFFF for c in row],
        "slot0": {"clutX": 0, "clutY": 0, "pixelX": 512, "pixelY": 0,
                  "src": "WorldMap_TexturesInit map.c:153-166 fullPage slot 0"},
        "floorUv": {"pageTexel15": True, "patchU": [0, 31], "patchV": [224, 255],
                     "note": "V44: the MIZ quads' UVs are 15-bit TEXEL "
                              "coords on the live tile (u 0..31, v 224..255; "
                              "normalized by the DR_WAVE image's 128x64 -> "
                              "u_norm*4, v_norm*2-7 recover the tile); "
                              "the record-only clut15 belongs to the UNUSED "
                              "func_80059E34 arg0==2 variant"},
        "src": _WATER_FLOOR_SRC,
    }


def _tv_paint_extras(room, resolver=None, report=None):
    """The SH1X.tvPaint block for the tvNoise rooms (the MAP4_S03 overlay's
    area tag). The palette STRIP reconstructs the paint's CLUT bank rows
    0..11 (VRAM x 448..703, 256 entries wide). The paint samples it with
    swanstation's Palette4Bit path (the quads are drawn 4bpp — tpage
    (field_0 & 0x1F) | 0x20, mode bits 7-8 = 0), so ONLY columns 0..15
    (VRAM x 448..463) are ever consumed; the rest is GLB-compat dead
    data:
      x 448..463  = the TV TIMs' own CLUT rows (TV1 0..2, TV2 5..6,
                    TV3 10..11; rows 3,4,7,8,9 = fresh-boot stale = 0)
      x 464..511  = the tpage-7 region (the paper-map marking atlas only
                    loads there AFTER the map screen; fresh-boot stale=0)
      x 512..703  = the room's streamed fullPage texture slots 0..2
                    (tpages 8/9/10, Texture_Init map.c:152-167) — filled
                    from THIS room's first three PLM texture TIMs' pixel
                    rows 0..11 (the engine's runtime LRU stream content
                    VARIES per active chunk; the approximation is fixed
                    and documented here).
    Everything else (the corner tables, the style table, the flicker
    constants) is verbatim data. Returns None when the room's overlay
    has no tvNoise entry."""
    pa = _room_prop_anims(room.name)
    if not any(e.get("driver") == "tvNoise" for e in pa):
        return None
    # ---- the strip: TV clut rows + the room TIM rows (a direct raw-
    # halfword parse — the TV/SPU effect TIMs are 4bpp CLUT files like
    # every room sheet; the copies below are bpp-agnostic raw VRAM) --
    def _tim4_parts(raw):
        """(clut_rows [[u16]], pixel_rows [[u16 x img_w]], img_w, img_h) for
        a 4bpp CLUT TIM (PMODE bits 0-1 == 0, CLT bit 3 — the same gate as
        TimFile), or None on any structural mismatch. The returned rows are
        RAW VRAM halfwords (bpp-agnostic byte copies)."""
        # v48 (RIP-1): _resolve_bytes() returns None for an unresolvable
        # TIM (both call sites below pass it straight through) — len(None)
        # raised TypeError and killed the ENTIRE room export (whole-map
        # mode then silently dropped the room), leaving the documented
        # "not resolved/4bpp" report+continue handler below unreachable.
        if raw is None or len(raw) < 20 or raw[0] != 0x10:
            return None
        flags = u32(raw, 4)
        if not (flags & 8) or (flags & 3) != 0:   # need 4bpp CLUT TIM
            return None
        # v48 (RIP-2): a corrupt CLUT-block length (e.g. clen 0xFFFFFFFF)
        # or a truncated CLUT/image makes u16()/struct.unpack_from raise
        # struct.error BEFORE the length checks can reject the blob — the
        # crash killed the ENTIRE room export (same class as RIP-1). Per
        # the docstring ("or None on any structural mismatch") every
        # malformed blob returns None instead.
        try:
            clen = u32(raw, 8)
            cw, ch = u16(raw, 16), u16(raw, 18)
            clut = raw[20:20 + (clen - 12)]   # data = clen-12 after the 12-byte block hdr
            io = 8 + clen
            iw, ih = u16(raw, io + 8), u16(raw, io + 10)
            pix = raw[io + 12:io + 12 + iw * 2 * ih]
            if len(clut) < cw * 2 * ch or len(pix) < iw * 2 * ih:
                return None
            rows = [list(struct.unpack_from(f"<{cw}H", clut, r * cw * 2))
                    for r in range(ch)]
            prows = [list(struct.unpack_from(f"<{iw}H", pix, y * iw * 2))
                     for y in range(ih)]
        except (struct.error, IndexError, ValueError):
            return None
        return rows, prows, iw, ih

    def _resolve_bytes(name):
        if resolver is None:
            return None
        try:
            entry, _rec = resolver.resolve(name, room.name)
        except Exception:
            return None
        if entry is None:
            return None
        try:
            return entry.read_bytes()
        except Exception:
            return None

    strip = [[0] * 256 for _ in range(12)]
    tv_rows = {0: ("TV1.TIM", 0), 1: ("TV1.TIM", 1), 2: ("TV1.TIM", 2),
               5: ("TV2.TIM", 0), 6: ("TV2.TIM", 1),
               10: ("TV3.TIM", 0), 11: ("TV3.TIM", 1)}
    for r, (name, row) in tv_rows.items():
        parts = _tim4_parts(_resolve_bytes(name))
        if parts is None:
            if report is not None:
                report.setdefault("problems", []).append(
                    f"{room.name}: tvPaint palette strip: {name} not "
                    f"resolved/4bpp (its CLUT row emitted as 0)")
            continue
        clut_rows, _prows, _w, _h = parts
        # v48 (RIP-2): a TV TIM with fewer CLUT rows (or a narrower row)
        # than tv_rows samples raised IndexError here — the same
        # whole-room-export kill class; degrade to the documented 0 row.
        try:
            rowvals = [clut_rows[row][c] & 0xFFFF for c in range(16)]
        except IndexError:
            if report is not None:
                report.setdefault("problems", []).append(
                    f"{room.name}: tvPaint palette strip: {name} CLUT "
                    f"smaller than the paint samples (its CLUT row "
                    f"emitted as 0)")
            continue
        strip[r][:16] = rowvals
    # the room's first three TIMs (the PLM texture-table order = the
    # engine's material binding order): pixel rows 0..11 (the sheets'
    # rows are img_w halfwords each)
    if room.plm is not None:
        for si, tname in enumerate(room.plm.tex_names[:3]):
            parts = _tim4_parts(_resolve_bytes(tname))
            if parts is None:
                if report is not None:
                    report.setdefault("problems", []).append(
                        f"{room.name}: tvPaint palette strip: room TIM "
                        f"{tname} not resolved/4bpp (its slot emitted as 0)")
                continue
            _cl, prows, iw, ih = parts
            # v40 audit (D-F6): the strip column = VRAM x - 448 (the
            # paint CLUT base, fs_queue.c:643-682 clutX=448 D_800DB91C).
            # fullPage slot i (i <= 2 ONLY — this strip reads si in
            # {0,1,2}) uploads at VRAM x 512 + 64*i: map.c:150-167 runs
            # tPage[1] = 8,9,10 for slots 0-2, then the y==11 -> 21 jump
            # makes slots 3-7 tpages 21-25 = x (tp&0xF)<<6 = 320..576,
            # y-base 256 (fs_queue.c:657 x = u + ((tPage[1]&0xF)<<6);
            # :660 y = v + ((tPage[1]<<4)&0x100))
            # => strip column 64 + 64*si, which is what the comment always
            # claimed ("strip x 512 + si*64"). The old `48 + si*64` put
            # slot 0 at VRAM 496 (16 into the stale region before the
            # first slot), shifted every slot 16 left, left columns
            # 240-255 zero, and polluted 48-63 into the non-slot region —
            # measured on the shipped SPU0401.glb (slot data at 48-239).
            base = 64 + si * 64
            for r in range(min(12, len(prows))):
                hw = prows[r]
                for c in range(min(64, len(hw), 256 - base)):
                    strip[r][base + c] = hw[c] & 0xFFFF
    return {
        "anchor": [160.0, 0.0, 40.0],
        "anchorSrc": "func_800D7718:535 Vw_WorldScreenMatrixAtPositionGet"
                     "(Q12(160), Q12(0), Q12(40))",
        "screens": [dict(s) for s in _TV_PAINT_SCREENS],
        "styles": [dict(s) for s in _TV_PAINT_STYLES],
        "flickBright": 188, "flickDim": 164, "flickMask": 11,
        "paletteStrip": strip,
        "src": "map4_s03.c:1252-1409 (func_800D88C8) + the VIN/"
               "MAP4_S03.BIN tables (D_800DB7D4/D_800DB7E4/D_800DB874, "
               "overlay base 0x800C9578) + Fs_QueuePostLoadTim "
               "(fs_queue.c:643-682, clutX=448 static D_800DB91C) + "
               "swanstation gpu_sw_backend.cpp ShadePixel (Palette4Bit)",
    }


_PROP_ANIMS = {
    # ---- map0_s00: Balkan wheelchair (map0_s00_2.c:1186-1195 init,
    # 1232-1240 update — the verbatim RNG spin with |1| doubled add) ----
    "MAP0_S00": [
        {"object": "WHEEL1_H", "pos": [-268.32, -0.44, 245.72],
         "rot0": [-43.0, -115.0, 0.0],
         "driver": "spinRng", "axis": "z", "rngBase": -90.0, "rngMask": 0x1FF,
         "chunkGate": [-7, "5|6"], "eventGate": 24,
         "eventGatePolarity": "clear",
         "sound": "Sfx_Unk1358",
         "src": "map0_s00_2.c:1232-1240 (!Get(24) — drive-while-CLEAR)"},
        {"object": "WHEEL2_H", "pos": [-268.32, -0.44, 245.72],
         "rot0": [-43.0, -115.0, 0.0],
         "driver": "spinRng", "axis": "z", "rngBase": -90.0, "rngMask": 0x1FF,
         "chunkGate": [-7, "5|6"], "eventGate": 24,
         "eventGatePolarity": "clear", "sharedRot": "WHEEL1_H",
         "sound": "Sfx_Unk1358",
         "src": "map0_s00_2.c:1232-1240 (!Get(24) — drive-while-CLEAR)"},
    ],
    # ---- map1_s01 reception rattling doors (map1_s01.c:1205-1266) ----
    "MAP1_S01": [
        {"object": "TOBIRA00", "pos": [-58.81, -1.3, 18.0198],
         "rot0": [0, 0, 0], "driver": "doorRattle",
         "oneIn": 32, "kickMin": 2, "kickMax": 9,
         "bounceLimit": -1.8, "holdAfterFlag": -2.9,
         "chunkGate": [-2, 0], "eventGate": 76,
         "eventGatePolarity": "clear",
         "sound": "Sfx_Unk1435",
         "src": "map1_s01.c:1205-1266 (!Get(76) :1209 — drive-while-CLEAR; "
                "1-in-32 kick :1213-1215, bounce -1.8 :1245, hold -2.9 "
                ":1260)"},
        {"object": "TOBIRA01", "pos": [-58.81, -1.3, 18.0198],
         "rot0": [0, 0, 0], "driver": "doorRattle",
         "oneIn": 32, "kickMin": 2, "kickMax": 9,
         "bounceLimit": -1.8, "holdAfterFlag": -2.9,
         "chunkGate": [-2, 0], "eventGate": 76,
         "eventGatePolarity": "clear", "sharedRot": "TOBIRA00",
         "sound": "Sfx_Unk1435",
         "src": "map1_s01.c:1033 (init, same pos as TOBIRA00 :1032), "
                "1263-1265 (rotation COPIED from TOBIRA00 — the engine "
                "adds both leaves of the double door with the one live "
                "rotation vector, copy at :1264)"},
        {"object": "SILVER_H", "pos": [-98.8, 0.0, 22.8],
         "rot0": [-90.0, 28.5, 0.0], "driver": "cutscene",
         "cutscene": "silverDrop (orbit+gravity, map1_s01.c:447-466: "
                "case-12 orbit :450-452, case-13 gravity drop :455-465)",
         "src": "map1_s01.c:447-466, 476-480 (case-15 rest warp), 1052 (init)"},
    ],
    # ---- map1_s02 nightmare school (fans + doors + waterfall) ----
    "MAP1_S02": [
        {"object": "FAN_HIDE", "pos": [100.0, -1.6, 142.9],
         "rot0": [0, 0, 0], "driver": "spinRng", "axis": "z",
         "rngBase": -180.0, "rngMask": 0x1FF, "chunkGate": [2, 3],
         "sound": "Sfx_Unk1455",
         "src": "map1_s02.c:1559-1586 (chunk (2,3) :1559; spin :1561-1562; "
                "add :1564; sfx :1573/:1577)"},
        {"object": "FAN_HIDE", "pos": [100.0, -1.6, 145.25],
         "rot0": [0, 0, 0], "driver": "spinRng", "axis": "z",
         "rngBase": -205.0, "rngMask": 0x1FF, "chunkGate": [2, 3],
         "sound": "Sfx_Unk1455",
         "src": "map1_s02.c:1566-1569 (spin :1566-1567, add :1569; "
                "pos g_ObjPosC[1] init :1450-1451)"},
        {"object": "DOOR_HID", "pos": [18.37, -0.8, 59.51],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "bathroomDoor ramp to -112.5deg (map1_s02.c:983-1017)",
         "holdFlag": 96,
         "src": "map1_s02.c:983-1017"},
        {"object": "DOOR1_HI", "pos": [58.4, 0.0, -59.6],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "clockTowerDoor ramp+snap 90deg (map1_s02.c:1173-1297)",
         "src": "map1_s02.c:1173-1297"},
        {"object": "DOOR2_HI", "pos": [58.4, 0.0, -60.4],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "clockTowerDoor ramp+snap 180deg (map1_s02.c:1173-1297)",
         "src": "map1_s02.c:1173-1297"},
        # Drain-water particle system (the "waterfall" of the school-key
        # puzzle) — NON-WorldObject 2D particles like <ripples>/<light>;
        # the emitter/velocity/CLUT tables sharedData_800E30C8_1_s02 are
        # extern-only binary .data (map1_s02.h) — constants not in the
        # decomp repo, the GATES are decompiled (map1_s02.c:1542-1562).
        {"object": "BOX_HIDE", "pos": [54.47, 0.0, -60.0],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "boxRise: player+box vy += dt*D_800E1FE4 (ramp "
                "0->Q12(0.4), func_800DCF00 map1_s02.c:1316-1379; Sfx_"
                "Unk1451; sets EventFlag_120); static add chunk (1,-2)",
         "chunkGate": [1, -2], "sound": "Sfx_Unk1451",
         "src": "map1_s02.c:1460, 1316-1379, 1622 (add, chunk (1,-2) "
                ":1616)"},
        {"object": "<waterfall>", "driver": "particles",
         "eventGate": 113, "eventGatePolarity": "set",
         "chunkGate": [-1, -2],
         "gate": "PLAYER_IN_MAP_CHUNK(-1,-2) && Get(EventFlag_"
                 "M1S03_KeyDownTheDrain=113) — spawn on entering the "
                 "chunk, despawn on leaving (map1_s02.c:1537-1557; spawn "
                 ":1541, despawn :1554)",
         "spawn": "sharedFunc_800CBC98_1_s02 (water.c:70-92): field_74 "
                 "particles from the emitter table below (the v39 stream "
                 "block — map1_s02.c:1488-1522 IS in the decomp)",
         "despawn": "sharedFunc_800CBD58_1_s02 (water.c:94-107)",
         # v39: the emitter table VERBATIM — map1_s02.c:1488-1522
         # (Map_WorldObjectsInit fills sharedData_800E30C8_1_s02).
         # s_MapOverlayHdr_94 include/bodyprog/map/map.h:341-360.
         # Decoded meters/degrees; raw Q12 = meters*4096, headings are
         # Q3.12 angles (4096/rev; 0=+Z, 90=+X). field names follow the
         # struct. The terminator slot (idx=2) carries len 0.
         "stream": {
             "segments": [
                 {"x": -16.4, "y": 0.1, "z": -51.2, "len": 1.6,
                  "horizontal": True, "heading": 90.0,
                  "width": 0.4, "tileLen": 0.5, "scrollSpeed": 0.05,
                  "spread": 0.4, "rampHalf": 0.5, "flowBase": 0.05},
                 {"x": -14.8, "y": 0.1, "z": -51.2, "len": 1.6,
                  "horizontal": True, "heading": 270.0,
                  "width": 0.4, "tileLen": 0.5, "scrollSpeed": 0.05,
                  "spread": 0.4, "rampHalf": 0.5, "flowBase": 0.05},
                 {"len": 0.0, "y": 0.1, "width": 0.4,
                  "spread": 0.4, "rampHalf": 0.5},
             ],
             "droplets": 10, "segmentCount": 2,
             "struct": "s_MapOverlayHdr_94 map.h:341-360",
             "src": "map1_s02.c:1488-1522 (field_0/10/18/28/30/34/3C/"
                    "44/4C/5C/64/6c arrays, field_74=10, field_78=2, "
                    "the idx=2 terminator)",
         },
         "src": "map1_s02.c:1542-1562; src/maps/common/particles/"
                "water.c:20-107"},
    ],
    # ---- map1_s03 locker suite (map1_s03.c:1928-2153) ----
    "MAP1_S03": [
        {"object": "TOBIRA2_", "pos": [-61.0, -1.05, 20.97],
         "rot0": [0, 0, 0], "driver": "kickSwing",
         "kickVelRaw": -128, "kickVelDeg": -11.25,
         "openLimitRaw": -1920, "openLimitDeg": -168.75,
         "bounceHiRaw": -1791, "bounceHiDeg": -157.412,
         "settleRaw": -1790, "settleDeg": -157.3242,
         "reboundVelRaw": 32, "reboundVelDeg": 2.8125,
         "cutscene": "locker kick (state 6->7 :1952-1958, map1_s03.c:"
                "1949-1996; swing :1962-1983, settle :1994)",
         "chunkGate": [-2, 0],
         "sound": "Sfx_Unk1460",
         "src": "map1_s03.c:1949-1996"},
        {"object": "TOBIRA01", "pos": [-58.81, -1.4, 18.02],
         "rot0": [0, 0, 0], "driver": "doorRattle",
         "oneIn": 32, "kickMin": 2, "kickMax": 9,
         "bounceLimit": -1.8, "holdAfterFlag": -2.9,
         "chunkGate": [-2, 0], "eventGate": 101, "eventGateAlt": 102,
         "eventGatePolarity": "clear-or",
         "sound": "Sfx_Unk1435",
         "src": "map1_s03.c:1998-2042 (kick state D_800E20E8 — set by "
                "the TOBIRA2_ locker kick at :1957, SHARED with TOBIRA2_'s "
                "swing :1962; gate !Get(101)||!Get(102) :1998 — drive while "
                "EITHER is CLEAR)"},
        {"object": "TOBIRA00", "pos": [-58.81, -1.4, 18.02],
         "rot0": [0, 0, 0], "driver": "doorRattle",
         "oneIn": 32, "kickMin": 2, "kickMax": 9,
         "bounceLimit": -1.8, "holdAfterFlag": -2.9,
         "chunkGate": [-2, 0], "eventGate": 101, "eventGateAlt": 102,
         "eventGatePolarity": "clear-or", "sharedRot": "TOBIRA01",
         "sound": "Sfx_Unk1435",
         "src": "map1_s03.c:1594 (init pos), 2144-2146 (rotation.vy "
                "COPIED from TOBIRA01's live rotation at :2144 immediately "
                "before the add — the follower leaf of the locker double "
                "door; rattle math shared with TOBIRA01: 1998-2042)"},
        {"object": "VALVE_HI", "pos": [-10.49, -0.7, -12.92],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "valve hand-tracking (map1_s03.c:890-988)",
         "src": "map1_s03.c:890-988"},
        # ---- W87-F: the UFO family (ufo.c: "UFO effect included in
        # M1S03, M4S05, M5S01, M6S01 and M6S02, drawn during the
        # Channeling Stone cutscenes. Draws the ENBAN.TIM sprite").
        # NON-WorldObject 2D particles (Particle_UfoSpawn -> the
        # ParticleType_Ufo slot; the draw is sharedFunc_800CE688_1_s03,
        # ufo.c:40+ — the ENBAN.TIM sprite + the arg3&1 full-screen
        # beam variant). W149: the runtime consumer LANDED —
        # src/sh1_ufo.c (the module + tick + the sh1_water.c collect +
        # the fire-blit sheet 6), the sh1_scene.c parse branch
        # (driver "ufo" -> 24) and the ufoOverlay binding (the five map
        # headers' func_B4 slot); the SH1X.ufoTex EXTRAs block
        # (_room_ufo_tex) carries the verbatim ENBAN.TIM bytes. The
        # entries carry the constants for the catalog; the emitter
        # ORIGINS stay cutscene .data (binary-only for MAP1_S03/
        # MAP5_S01/MAP6_S02 — the documented (0,0,0) stand-in +
        # --ufo-at; MAP4_S05's (155,-16,28) and MAP6_S01's ring center
        # are code-verbatim in sh1_ufo.c).
        {"object": "<ufo>", "pos": None,
         "driver": "ufo", "cutsceneOnly": True,
         "sprite": "ENBAN.TIM",
         "count": 1, "stateVar": "D_800E200C",
         "spawnSizeRaw": 2048, "spawnJitterRaw": 204,
         "spawnUnits": "raw Q12 (arg1/arg2 of Particle_UfoSpawn; "
                       "field_C.s_0.field_0 = arg1/2, .field_2 = "
                       "Q12_TO_Q8(arg2), ufo.c:23-27)",
         "spawn": "steps 6/7/8/9: Particle_UfoSpawn(&D_800E200C, "
                  "Q12(0.5), Q12(0.05), 0) — map1_s03.c:1523, 1528, "
                  "1534, 1539 (arg1 -> field_C.s_0.field_0 = arg1/2, "
                  "arg2 -> field_2 = Q12_TO_Q8(arg2), ufo.c:20-26)",
         "drift": "step 9, after stepData > Q12(4.0): vx += dt*Q12(-1.2), "
                  "vy += dt*Q12(-0.4) (map1_s03.c:1542-1545); step ends "
                  "at stepData > Q12(6.0) (:1548)",
         "timLoad": "map1_s03.c:1479 (Fs_QueueStartReadTim(FILE_TIM_"
                    "ENBAN_TIM, FS_BUFFER_1, &D_800E2004))",
         "end": "EventFlag_456 set + ChannelingStone added "
                "(map1_s03.c:1566-1567)",
         "src": "map1_s03.c:1479, 1523-1546, 1566-1567; ufo.c:13-26"},
    ],
    # ---- map1_s05 the moving bars (the SU boss-arena contraption: the
    # SPHERE_H + WHEEL_HI spins, map1_s05.c:363-367 ungated const spins;
    # user-classified "the moving bars" — the room SU00FF, the SplitHead
    # finale arena of the alternate school, paper map = school BF) ------
    "MAP1_S05": [
        {"object": "SPHERE_H", "pos": [19.7, 1.58, -19.1],
         "rot0": [0, 0, 0], "driver": "spinConst", "axis": "y",
         "rate": -90.0, "label": "moving bar (upper)",
         "src": "map1_s05.c:363-364 (spin :363, add :364; init :314)"},
        {"object": "WHEEL_HI", "pos": [19.7, -0.06, -19.1],
         "rot0": [0, 0, 0], "driver": "spinConst", "axis": "y",
         "rate": 15.0, "label": "moving bar (lower)",
         "src": "map1_s05.c:366-367 (spin :366, add :367; init :316)"},
        {"object": "<light>", "pos": [19.7, -3.0, -19.1],
         "driver": "lightFlicker",
         "base": 1.35, "ampA": 0.9, "ampB": 0.6,
         "baseRaw": 5529, "ampARaw": 3686, "ampBRaw": 2457,
         "per0": 64, "per1": 64, "amp": 48,
         "rerollA": [32, 63], "rerollB": [32, 95],
         "rampThreshRaw": 262144,
         "eventGate": 129, "eventGatePolarity": "set",
         "src": "map1_s05.c:336-360 (flicker; init :284-307: "
                "D_800D86FC[0..1]=0x40 :286-287, D_800D86FE=48 :305; light "
                "pos :319-321; Get(129) :336 — drive-while-SET)"},
    ],
    # ---- map2_s00 streets west (drawbridge + chain door) ----
    "MAP2_S00": [
        {"object": "AXIS1_HI", "pos": [205.0, 0.0, -80.0],
         "rot0": [0, 0, -49.94], "driver": "cutscene",
         "cutscene": "drawbridge press1 dt*0x88 / press2 dt*Q12(0.1/3) to 0",
         "eventGate": 166, "sharedRot": "AXIS2_BA",
         "sound": "Sfx_Unk1481-1485",
         "src": "map2_s00.c:1638-1646, 1745-1752"},
        {"object": "AXIS2_BA", "pos": [205.0, 0.0, -80.0],
         "rot0": [0, 0, -49.94], "driver": "cutscene", "sharedRot": "AXIS1_HI",
         "cutscene": "drawbridge (paired deck)",
         "eventGate": 166,
         "src": "map2_s00.c:1638-1646, 1745-1752"},
        {"object": "AXIS1_HI", "pos": [-35.0, 0.0, 360.0],
         "rot0": [0, 0, -49.94], "driver": "cutscene",
         "cutscene": "drawbridge second pair (shared D_800F5344 state)",
         "attachRoom": "THRFE08",
         "eventGate": 166, "sharedRot": "AXIS2_BA#2", "pair": 2,
         "chunkGate": [-2, 8],
         "src": "map2_s00.c:2145-2146 (added from MAP_CHUNK_CELL(-2,8) "
                "= room THRFE08; the pos cell (-1,9) is room THRFF09 "
                "which does not exist on disc — the engine adds the pair "
                "from the PLAYER's room chunk, not the pos cell)"},
        {"object": "AXIS2_BA", "pos": [-35.0, 0.0, 360.0],
         "rot0": [0, 0, -49.94], "driver": "cutscene", "sharedRot": "AXIS1_HI",
         "cutscene": "drawbridge (paired deck, second)", "pair": 2,
         "attachRoom": "THRFE08",
         "eventGate": 166, "chunkGate": [-2, 8],
         "src": "map2_s00.c:2145-2146"},
        {"object": "DOOR1_BA", "pos": [-263.0, 0.0, -104.0],
         "rot0": [0, 0, 0], "driver": "dampedSwing",
         "angAccelRaw": -113, "angVelFloorRaw": -56, "vyFloorRaw": -91,
         "angAccelDeg": -9.931640625, "angVelFloorDeg": -4.921875,
         "vyFloorDeg": -8.002, "vyFloorUnits": "linear Q12(-0.02222f)="
                "-91 raw = -8.002deg in Q12_ANGLE (map2_s00.c:1941-1943)",
         "postEventVyDeg": 8.0, "postEventVyRaw": 91,
         "eventGate": 168, "sharedRot": "CHAIN2_1",
         "sound": "Sfx_Unk1393/1394",
         "src": "map2_s00.c:1913-1944 (name :2052, swing-state init "
                ":2055/:2079, post-event vy :2084; add :2192)"},
        {"object": "CHAIN1_1", "pos": [-262.0, 0.0, -104.0],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "STATIC pre-event chain set (SVECTOR3_Zero rot, pos "
                "D_800F56CC[0] = (-262,0,-104); rendered while !Get(169) "
                "&& !Get(170) — the pre-cutscene state)",
         "eventGate": 169, "eventGatePolarity": "clear",
         "src": "map2_s00.c:2041-2043 (names), 2199-2201 (adds)"},
        {"object": "CHAIN1_2", "pos": [-262.0, 0.0, -104.0],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "STATIC pre-event chain set (SVECTOR3_Zero rot, pos "
                "D_800F56CC[0] = (-262,0,-104); rendered while !Get(169) "
                "&& !Get(170) — the pre-cutscene state)",
         "eventGate": 169, "eventGatePolarity": "clear",
         "src": "map2_s00.c:2041-2043 (names), 2199-2201 (adds)"},
        {"object": "CHAIN1_3", "pos": [-262.0, 0.0, -104.0],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "STATIC pre-event chain set (SVECTOR3_Zero rot, pos "
                "D_800F56CC[0] = (-262,0,-104); rendered while !Get(169) "
                "&& !Get(170) — the pre-cutscene state)",
         "eventGate": 169, "eventGatePolarity": "clear",
         "src": "map2_s00.c:2041-2043 (names), 2199-2201 (adds)"},
        {"object": "CHAIN2_1", "pos": [-263.0, 0.0, -104.0],
         "rot0": [0, 0, 0], "driver": "dampedSwing",
         "angAccelRaw": -113, "angVelFloorRaw": -56, "vyFloorRaw": -91,
         "postEventVyDeg": 8.0, "postEventVyRaw": 91,
         "eventGate": 168, "sharedRot": "DOOR1_BA",
         "src": "map2_s00.c:1913-1944"},
        {"object": "CHAIN2_2", "pos": [-263.0, 0.0, -104.0],
         "rot0": [0, 0, 0], "driver": "dampedSwing",
         "angAccelRaw": -113, "angVelFloorRaw": -56, "vyFloorRaw": -91,
         "postEventVyDeg": 8.0, "postEventVyRaw": 91,
         "eventGate": 168, "sharedRot": "DOOR1_BA",
         "src": "map2_s00.c:2045 (name), 2206-2207 (added with the LIVE "
                "swing rot D_800F538C, same pos D_800F56CC[1]=-263/0/-104 "
                "as CHAIN2_1 — the second animated chain of the set; the "
                "chain2 half renders while Get(169), !Get(170))"},
        # CHAIN2_3 / CHAIN2_4: STATIC adds (SVECTOR3_Zero rot, fixed pos
        # D_800F56CC[0]=-262/0/-104, map2_s00.c:2046-2047 (names),
        # 2208-2209 (adds)) — no
        # per-frame mutation; carried for set completeness (render-only
        # while Get(169) && !Get(170)).
        {"object": "CHAIN2_3", "pos": [-262.0, 0.0, -104.0],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "static add with SVECTOR3_Zero rot (map2_s00.c:2208) — "
                "no per-frame mutation; eventGate 169 set/170 clear",
         "eventGate": 169, "eventGatePolarity": "set",
         "src": "map2_s00.c:2046, 2208"},
        {"object": "CHAIN2_4", "pos": [-262.0, 0.0, -104.0],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "static add with SVECTOR3_Zero rot (map2_s00.c:2209) — "
                "no per-frame mutation; eventGate 169 set/170 clear",
         "eventGate": 169, "eventGatePolarity": "set",
         "src": "map2_s00.c:2047, 2209"},
    ],
    # ---- map3 hospital elevators + cabinet (SHARED slide code) ----
    "MAP3_S01": [
        {"object": "DR1L_HID", "pos": [59.1, 0.0, 19.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 0, "axis": "z", "speed": 0.35,
         "accel": 0.8, "resetZ": 19.1, "chunkGate": [1, 0],
         "sound": "Sfx_Unk1499-1502",
         "src": "sharedFunc_800D15F0_3_s01.h:331-365"},
        # W102 A4-F1: the dead legacy "dir": -1 field is REMOVED (all 5
        # DR1R_HID entries). No consumer ever read it (fog_poc.c, camtrack
        # .html and the wallpaper twin all gate the sign on slideIdx&1 —
        # sharedFunc_800D15F0_3_s01.h:336/:349 `(i & 1) ? vx : -vx`), and
        # it CONTRADICTED the engine: i=1 is ODD -> +vx (the door slides
        # +vz), the field said -1. The parity is carried by slideIdx.
        {"object": "DR1R_HID", "pos": [59.1, 0.0, 19.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 1, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 19.1, "chunkGate": [1, 0],
         "src": "sharedFunc_800D15F0_3_s01.h:331-365"},
        {"object": "DR3L_HID", "pos": [59.1, 0.0, 19.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 2, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 19.1, "chunkGate": [1, 0],
         "cutscene": "elevator ride states 14-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:331-365): outer set i<4, "
                "slideSign -vz (i even, :336/:349)",
         "slideSign": "-vz (i=2, even)",
         "src": "map3_s01.c:362 (init 59.1/0/19.1), 433-463 (add+reset "
                "chunk 1,0), sharedFunc_800D15F0_3_s01.h:331-365 "
                "(via map3_s01.c:130 include)"},
        {"object": "DR3R_HID", "pos": [59.1, 0.0, 19.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 3, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 19.1, "chunkGate": [1, 0],
         "cutscene": "elevator ride states 14-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:331-365): outer set i<4, "
                "slideSign +vz (i odd, :336/:349)",
         "slideSign": "+vz (i=3, odd)",
         "src": "map3_s01.c:363, 433-463, sharedFunc_800D15F0_3_s01.h:"
                "331-365"},
        {"object": "DR2L_HID", "pos": [59.1, 0.0, 19.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 4, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 19.1, "chunkGate": [1, 0],
         "cutscene": "elevator ride states 15-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:342-355): inner set i>=4, "
                "slideSign -vz (i even, :354)",
         "slideSign": "-vz (i=4, even)",
         "src": "map3_s01.c:364, 433-463, sharedFunc_800D15F0_3_s01.h:"
                "331-365"},
        {"object": "DR2R_HID", "pos": [59.1, 0.0, 19.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 5, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 19.1, "chunkGate": [1, 0],
         "cutscene": "elevator ride states 15-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:342-355): inner set i>=4, "
                "slideSign +vz (i odd, :354)",
         "slideSign": "+vz (i=5, odd)",
         "src": "map3_s01.c:365, 433-463, sharedFunc_800D15F0_3_s01.h:"
                "331-365"},
    ],
    "MAP3_S03": [
        {"object": "DR1L_HID", "pos": [19.1, 0.0, 59.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 0, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 59.1, "chunkGate": [0, 1],
         "src": "sharedFunc_800D15F0_3_s01.h:331-365 + map3_s03.c:892 (init), 934-948 (add+reset chunk 0,1)"},
        {"object": "DR1R_HID", "pos": [19.1, 0.0, 59.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 1, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 59.1, "chunkGate": [0, 1],
         "src": "sharedFunc_800D15F0_3_s01.h:331-365 + map3_s03.c:893 (init), 934-948"},
        {"object": "DR3L_HID", "pos": [19.1, 0.0, 59.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 2, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 59.1, "chunkGate": [0, 1],
         "cutscene": "elevator ride states 14-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:331-365): outer set i<4, "
                "slideSign -vz (i even, :336/:349)",
         "slideSign": "-vz (i=2, even)",
         "src": "map3_s03.c:894 (init), 934-948 (add+reset chunk 0,1), "
                "sharedFunc_800D15F0_3_s01.h:331-365 (via :886 include)"},
        {"object": "DR3R_HID", "pos": [19.1, 0.0, 59.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 3, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 59.1, "chunkGate": [0, 1],
         "cutscene": "elevator ride states 14-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:331-365): outer set i<4, "
                "slideSign +vz (i odd, :336/:349)",
         "slideSign": "+vz (i=3, odd)",
         "src": "map3_s03.c:895, 934-948, sharedFunc_800D15F0_3_s01.h:"
                "331-365"},
        {"object": "DR2L_HID", "pos": [19.1, 0.0, 59.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 4, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 59.1, "chunkGate": [0, 1],
         "cutscene": "elevator ride states 15-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:342-355): inner set i>=4, "
                "slideSign -vz (i even, :354)",
         "slideSign": "-vz (i=4, even)",
         "src": "map3_s03.c:896, 934-948, sharedFunc_800D15F0_3_s01.h:"
                "331-365"},
        {"object": "DR2R_HID", "pos": [19.1, 0.0, 59.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 5, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 59.1, "chunkGate": [0, 1],
         "cutscene": "elevator ride states 15-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:342-355): inner set i>=4, "
                "slideSign +vz (i odd, :354)",
         "slideSign": "+vz (i=5, odd)",
         "src": "map3_s03.c:897, 934-948, sharedFunc_800D15F0_3_s01.h:"
                "331-365"},
    ],
    "MAP3_S04": [
        {"object": "DR1L_HID", "pos": [19.1, 0.0, 59.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 0, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 59.1, "chunkGate": [0, 1],
         "src": "sharedFunc_800D15F0_3_s01.h:331-365 + map3_s04_2.c:501 (init), 530-545 (add+reset chunk 0,1)"},
        {"object": "DR1R_HID", "pos": [19.1, 0.0, 59.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 1, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 59.1, "chunkGate": [0, 1],
         "src": "sharedFunc_800D15F0_3_s01.h:331-365 + map3_s04_2.c:502 (init), 530-545"},
        {"object": "DR3L_HID", "pos": [19.1, 0.0, 59.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 2, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 59.1, "chunkGate": [0, 1],
         "cutscene": "elevator ride states 14-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:331-365): outer set i<4, "
                "slideSign -vz (i even, :336/:349)",
         "slideSign": "-vz (i=2, even)",
         "src": "map3_s04_2.c:503 (init), 530-545 (add+reset chunk 0,1), "
                "sharedFunc_800D15F0_3_s01.h:331-365 (via :495 include)"},
        {"object": "DR3R_HID", "pos": [19.1, 0.0, 59.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 3, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 59.1, "chunkGate": [0, 1],
         "cutscene": "elevator ride states 14-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:331-365): outer set i<4, "
                "slideSign +vz (i odd, :336/:349)",
         "slideSign": "+vz (i=3, odd)",
         "src": "map3_s04_2.c:504, 530-545, sharedFunc_800D15F0_3_s01.h:"
                "331-365"},
        {"object": "DR2L_HID", "pos": [19.1, 0.0, 59.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 4, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 59.1, "chunkGate": [0, 1],
         "cutscene": "elevator ride states 15-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:342-355): inner set i>=4, "
                "slideSign -vz (i even, :354)",
         "slideSign": "-vz (i=4, even)",
         "src": "map3_s04_2.c:505, 530-545, sharedFunc_800D15F0_3_s01.h:"
                "331-365"},
        {"object": "DR2R_HID", "pos": [19.1, 0.0, 59.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 5, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 59.1, "chunkGate": [0, 1],
         "cutscene": "elevator ride states 15-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:342-355): inner set i>=4, "
                "slideSign +vz (i odd, :354)",
         "slideSign": "+vz (i=5, odd)",
         "src": "map3_s04_2.c:506, 530-545, sharedFunc_800D15F0_3_s01.h:"
                "331-365"},
    ],
    "MAP3_S05": [
        {"object": "TANA_HID", "pos": [60.0, 0.0, -21.6],
         "rot0": [0, 180.0, 0], "driver": "cutscene",
         "cutscene": "cabinetPush dt*playerRadius clamp 61.25 (map3_s05)",
         "eventGate": 282, "eventGatePolarity": "set",
         "sound": "Sfx_Unk1535",
         "src": "map3_s05.c:858-905, 935-940, 995-1009 "
                "(EventFlag_M3S05_CabinetPushed = 282; Get(282))"},
        # v28.1 FIX (verified vs decomp): map3_s05's doors are placed at
        # (19.1, 0, 59.1) — grid cell (0,1), the same cell as map3_s03/
        # map3_s04 — NOT (59.1, 0, 19.1) as previously catalogued (x/z
        # had been swapped from map3_s01); resetZ is 59.1
        # (map3_s05.c:947-952, 1056-1070).
        {"object": "DR1L_HID", "pos": [19.1, 0.0, 59.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 0, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 59.1, "chunkGate": [0, 1],
         "src": "sharedFunc_800D15F0_3_s01.h:331-365 + map3_s05.c:947 (init), "
                "1056-1070 (add+reset chunk 0,1)"},
        {"object": "DR1R_HID", "pos": [19.1, 0.0, 59.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 1, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 59.1, "chunkGate": [0, 1],
         "src": "sharedFunc_800D15F0_3_s01.h:331-365 + map3_s05.c:948, "
                "1056-1070"},
        {"object": "DR3L_HID", "pos": [19.1, 0.0, 59.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 2, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 59.1, "chunkGate": [0, 1],
         "cutscene": "elevator ride states 14-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:331-365): outer set i<4, "
                "slideSign -vz (i even, :336/:349)",
         "slideSign": "-vz (i=2, even)",
         "src": "map3_s05.c:949 (init), 1056-1070 (add+reset chunk 0,1), "
                "sharedFunc_800D15F0_3_s01.h:331-365 (via :921 include)"},
        {"object": "DR3R_HID", "pos": [19.1, 0.0, 59.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 3, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 59.1, "chunkGate": [0, 1],
         "cutscene": "elevator ride states 14-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:331-365): outer set i<4, "
                "slideSign +vz (i odd, :336/:349)",
         "slideSign": "+vz (i=3, odd)",
         "src": "map3_s05.c:950, 1056-1070, sharedFunc_800D15F0_3_s01.h:"
                "331-365"},
        {"object": "DR2L_HID", "pos": [19.1, 0.0, 59.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 4, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 59.1, "chunkGate": [0, 1],
         "cutscene": "elevator ride states 15-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:342-355): inner set i>=4, "
                "slideSign -vz (i even, :354)",
         "slideSign": "-vz (i=4, even)",
         "src": "map3_s05.c:951, 1056-1070, sharedFunc_800D15F0_3_s01.h:"
                "331-365"},
        {"object": "DR2R_HID", "pos": [19.1, 0.0, 59.1], "rot0": [0, 0, 0],
         "driver": "slideDoor", "slideIdx": 5, "axis": "z", "speed": 0.35, "accel": 0.8,
         "resetZ": 59.1, "chunkGate": [0, 1],
         "cutscene": "elevator ride states 15-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:342-355): inner set i>=4, "
                "slideSign +vz (i odd, :354)",
         "slideSign": "+vz (i=5, odd)",
         "src": "map3_s05.c:952, 1056-1070, sharedFunc_800D15F0_3_s01.h:"
                "331-365"},
    ],
    # ---- map4_s01/2/3 hospital objects ----
    "MAP4_S01": [
        {"object": "MOV1_HID", "pos": [178.2681, -0.387, 63.6814],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "cabinetPush dt*0.22 clamp 63.6814 (pre-push 62.7466)",
         "eventGate": 302, "sound": "Sfx_Unk1538",
         "src": "map4_s01_2.c:301-322, 1302-1334"},
        # W76-a4 (typing fix): CUBE9_HI is the cutscene-TRANSIENT variant —
        # the [1] cube added ONLY while D_800D8018==1 (cutscene steps 35-38);
        # engine-fresh adds the [0] CUBE90_H only. Emitted UNGATED in the
        # W76 e1f19d7 addition (contradicting the CUBE90_H entry's own
        # excluded-class note); cutsceneOnly restores the decomp semantics.
        {"object": "CUBE9_HI", "pos": [180.5647, -0.502, 63.8853], "rot0": [0.0, 0.0, 0.0], "driver": "static", "cutsceneOnly": True, "src": ("map4_s01_2.c:1313 (WorldObject_PlacementInit(&WorldObject_D_800D80E0[1], \"CUBE9_HI\", 180.5647f, -0.502f, 63.8853f)); :1339 (the ONLY add is the indexed WorldObjects_Add(&WorldObject_D_800D80E0[D_800D8018].object...) — engine-fresh index 0 (:1316) adds the [0] CUBE90_H variant; index 1 only inside cutscene steps 35 (:565) .. 38 (:582))")}
    ],
    "MAP4_S02": [
        {"object": "FAN0_HID", "pos": None, "rot0": [0, 0, 0],
         "driver": "fanArray", "axis": "x",
         "bladeCount": 16, "count": 16, "rate": 90.0, "spinSplit": 7,
         "spinSplitUnits": "map4_s02.c:144-151: i<7 angle -= dt*Q12_ANGLE(90), "
                "i>=7 angle += dt*Q12_ANGLE(90) (per-fan state D_800ED8B0[i], "
                "u16[16] per map4_s02.h:20 — the raw angle WRAPS at 65536, "
                "not at the Q12_ANGLE 4096 circle)",
         "alternate": True, "chunkGate": [1, 0],
         "positions": [[53.211, -2.375, 32.5], [56.575, -2.875, 27.5],
                        [65.45, -2.875, 27.5], [68.8, -2.375, 32.5]],
         "posSwitch": "map4_s02.c:113-165 (switch :115-142): the switch sets "
                "the base ONLY at "
                "i==0->p0 (Math_SetSVectorFast resets rot to 0,0,0), "
                "i==4->p1, i==7->p2 (+objRot.vy=180, STICKY — cases 11 and "
                "the default do not touch objRot), i==11->p3; AFTER every "
                "WorldObjects_Add the loop runs objPos.vz -= Q12(5.0f) "
                "(map4_s02.c:164, the add :160) — each fan is 5.0m further -z than the "
                "previous one until the next switch reset",
         "posPerInst": [[53.211, -2.375, 32.5], [53.211, -2.375, 27.5],
                        [53.211, -2.375, 22.5], [53.211, -2.375, 17.5],
                        [56.575, -2.875, 27.5], [56.575, -2.875, 22.5],
                        [56.575, -2.875, 17.5],
                        [65.45, -2.875, 27.5], [65.45, -2.875, 22.5],
                        [65.45, -2.875, 17.5], [65.45, -2.875, 12.5],
                        [68.8, -2.375, 32.5], [68.8, -2.375, 27.5],
                        [68.8, -2.375, 22.5], [68.8, -2.375, 17.5],
                        [68.8, -2.375, 12.5]],
         "posPerInstSrc": "map4_s02.c:113-162 (per-iteration "
                "objPos.vz -= Q12(5.0f) AFTER the add)",
         "rotY180From": 7,
         "sound": "Sfx_Unk1542",
         "src": "map4_s02.c:55, 108-165 (add+decrement loop), 197-205 (sfx)"},
    ],
    "MAP4_S03": [
        {"object": "REF_NEAR", "pos": [164.0, 0.0, 52.0],
         "rot0": [0, 0, 0], "driver": "tvNoise",
         "cutsceneOnly": True,
         "lcgA": 0x7169AC35, "lcgXorA": 0xA547B39E,
         "lcgB": 0x892D719C, "lcgXorB": 0xC65A4B97,
         "durationShift": 5, "durationBase": 0x555,
         "tim": ["TV1.TIM", "TV2.TIM", "TV3.TIM"],
         "chunkGate": ["3|4", 1], "eventGate": 324,
         "src": "map4_s03.c:405-464, 527-595, 696-828, 1252-1409; the "
                "REF_NEAR WorldObject pose = D_800DB7C8 (Q12(164),Q12(0),"
                "Q12(52)) decoded from VIN/MAP4_S03.BIN; cutsceneOnly: the "
                "WorldObjects_Add at func_800D7718:551 fires only when "
                "D_800E0698.field_0 != 0 (engine-fresh master 0 = not "
                "drawn; --anims-demo seeds master 3)"},
        # W87-V5: the SPU0301 attach — the TV driver's gate spans BOTH
        # cells of the TV shop's row: func_800DA3E0 (map4_s03.c:1777-1782)
        # ticks func_800D7718() while PLAYER_IN_MAP_CHUNK_X(3) ||
        # PLAYER_IN_MAP_CHUNK_X(4) with PLAYER_IN_MAP_CHUNK_Z(1) — chunk
        # (3,1) = SPU0301, (4,1) = SPU0401 (the WorldObject pos cell the
        # entry above attaches to). The vintage tag-manifest emission also
        # reached SPU0301 (plus SPU0100/SPU03FD — WRONG, no gate there:
        # SPU0100 is MAP4_S02 (fans, map4_s02.c:158 PLAYER_IN_MAP_CHUNK
        # (1,0)); SPU03FD is the Z(-3) fence zone, map4_s03.c:1684-1716);
        # the v36 D_800DB7C8 pos-cell attach kept only SPU0401 and the
        # df11aa7 corpus refresh dropped SPU0301 with it (regression).
        {"object": "REF_NEAR", "pos": [164.0, 0.0, 52.0],
         "rot0": [0, 0, 0], "driver": "tvNoise",
         "cutsceneOnly": True,
         "lcgA": 0x7169AC35, "lcgXorA": 0xA547B39E,
         "lcgB": 0x892D719C, "lcgXorB": 0xC65A4B97,
         "durationShift": 5, "durationBase": 0x555,
         "tim": ["TV1.TIM", "TV2.TIM", "TV3.TIM"],
         "chunkGate": ["3|4", 1], "eventGate": 324,
         "attachRoom": "SPU0301",
         "src": "map4_s03.c:1777-1782 (func_800DA3E0: the TV tick "
                "func_800D7718() runs while PLAYER_IN_MAP_CHUNK_X(3) || "
                "PLAYER_IN_MAP_CHUNK_X(4), PLAYER_IN_MAP_CHUNK_Z(1) — the "
                "player in SPU0301's chunk (3,1) drives the TV wall at the "
                "D_800DB7C8 pose (164,0,52) in the neighbor cell (4,1) = "
                "SPU0401; the engine loads it as one of the 4 active "
                "chunks); the driver data as the SPU0401 entry — map4_s03."
                "c:405-464, 527-595, 696-828, 1252-1409; cutsceneOnly: the "
                "master gate D_800E0698.field_0 != 0 (func_800D7718:541, "
                "the WorldObjects_Add at :552)"},
        {"object": "FENCE_HI", "pos": [130.5, 0.0, -93.0],
         "rot0": [0, 0, 0], "driver": "fallOnce",
         "rotLimit": 90.0, "vyMax": 15.0,
         "eventGate": 320, "chunkGate": ["3|4", -3],
         "sound": "Sfx_Unk1555",
         "src": "map4_s03.c:1692-1716, 1638 (init)"},
    ],
    # ---- map4_s04 hospital-nowhere wake-up chair (map4_s04_2.c) ----
    "MAP4_S04": [
        {"object": "ISU_HIDE", "pos": [57.8, 0.0, 141.0],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "wake-up cutscene discrete steps: g_WorldObject0."
                "position.vz = 141.0 (map4_s04_2.c:340) -> 140.8 (:372) -> "
                "140.95 (:396); PlacementInit (57.8,0,0) at :681 — the "
                "placement z is dead data, the chair only ever draws "
                "during/after the cutscene steps (added in chunk (1,3) "
                "while Get(337) && !Get(338), :691-697)",
         "eventGate": 337, "eventGatePolarity": "set",
         "eventGateAlt": 338, "eventGateAltPolarity": "clear",
         "cutsceneOnly": True,
         "chunkGate": [1, 3],
         "src": "map4_s04_2.c:681 (init), 340, 372, 396 (vz steps), "
                "691-697 (add); flag 337 set by the map4_s01 event "
                "(map4_s01/map_events.c), 338 set at cutscene end "
                "(map4_s04_2.c:420)"},
    ],
    # ---- map4_s05 the channeling-stone UFO (W87-F; ufo.c family) ------
    "MAP4_S05": [
        {"object": "<ufo>", "pos": None,
         "driver": "ufo", "cutsceneOnly": True,
         "sprite": "ENBAN.TIM",
         "count": 1, "stateVar": "D_800D7D88",
         "spawnSizeRaw": 2457, "spawnJitterRaw": 614,
         "closeSizeRaw": 4096, "closeJitterRaw": 819,
         "spawnUnits": "raw Q12 (arg1/arg2 of Particle_UfoSpawn; "
                       "field_C.s_0.field_0 = arg1/2, .field_2 = "
                       "Q12_TO_Q8(arg2), ufo.c:23-27; close* = the step-8 "
                       "arg3&1 call)",
         "spawn": "steps 6/7/9: Particle_UfoSpawn(&D_800D7D88, Q12(0.6), "
                  "Q12(0.15), 0) — map4_s05.c:411, 416, 426; step 8 the "
                  "close-up variant (Q12(1.0), Q12(0.2), 1) :421 (arg3&1 "
                  "= the full-screen beam sprite, ufo.c:40+)",
         "drift": "step 9: D_800D7D95!=0: vy -= dt*Q12(3.5) while vy > "
                  "Q12(-17.5) (:433-436); else vy += dt*Q12(3.5) while "
                  "vy < Q12(-14.5) (:441-444) — the vertical bob; after "
                  "stepData > Q12(0.5): vx -= dt*Q12(2.5) (:449-452); "
                  "step ends at stepData > Q12(6.0) (:454-457)",
         "timLoad": "map4_s05.c:360 (Fs_QueueStartReadTim(FILE_TIM_"
                    "ENBAN_TIM, FS_BUFFER_1, &D_800D7D64))",
         "end": "EventFlag_457 set (map4_s05.c:470)",
         "src": "map4_s05.c:360, 411-458, 470; ufo.c:13-26"},
    ],
    # ---- map5_s03 roaches (map5_s03_2.c:664-693, 712, 743) ----
    "MAP5_S03": [
        {"object": "MOVACHES", "pos": [104.2225, -0.1683, 60.0667],
         "rot0": [0, 0, 0], "driver": "translate",
         "axis": "z", "speed": 0.14, "clampState5": 60.35,
         "clampState6": 60.44,
         "cutscene": "player+object co-move (map5_s03_2.c:664-693)",
         "chunkGate": [2, 1], "sound": "Sfx_Unk1520/1538",
         "src": "map5_s03_2.c:664-693, 710-791"},
    ],
    # ---- map5_s00 ripples: NON-WorldObject 2D (12 particles) ----
    "MAP5_S00": [
        {"object": "<ripples>", "driver": "waterRipple",
         "count": 12, "box": [-92.75, -91.25, 7.35, 8.85], "y": 0.5,
         "walkMin": -32, "walkMax": 31, "tMax": 4095,
         "halfSizeK": 1.5, "clutBase": 160, "clutSel": 3,
         "gate": "player x<=-80 z>=0 AND !(flashlightAllowed&&darkness)",
         # v40 (audit G2): the MESH half of the effect (map5_s00.c:169-236,
         # the field_B==0 particle branch) — the 4x4 semi-trans grid at
         # x -93.5+col*0.75, z 9.6-row*0.75, y 0.5 (engine), UV rows
         # 160+(sel<<5)+8i..+7 (page-704 window), tpage 43 ADDITIVE, prim
         # (field_160,0,0) red-only, the brightness probe
         # func_80055D78(-92.0, 0.5, 8.1) < 129 -> 8/0, per-quad culls
         # 200/160 + the OT 2048 bucket — the SPRITE data above is the
         # OTHER half (map5_s00.c:118-166); both halves fire together.
         "mesh": {"grid": "4x4", "x0": -93.5, "xStep": 0.75,
                  "z0": 9.6, "zStep": 0.75, "y": 0.5,
                  "clutBase": 160, "clutSel": 3,
                  "brightnessProbe": [-92.0, 0.5, 8.1],
                  "src": "map5_s00.c:169-236"},
         "src": "map5_s00.c:20-48, 89-94, 154-157, 169-236"},
    ],
    # ---- map5_s02 green-lion safe door (map5_s02_2.c) ----
    "MAP5_S02": [
        {"object": "BDOOR1_H", "pos": [134.5318, 0.0, 59.471],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "safe cutscene discrete steps: g_WorldObject_BDoor1"
                ".rotation.vy = Q12_ANGLE(-142.21deg) (map5_s02_2.c:289 "
                "and :362) then -7.5deg (:310 and :387); re-entry state "
                "rot.vy=-7.5 while Get(M5S02_UsedSafeKey) (:884-887); added "
                "in chunk (3,1) unconditionally (:922, the gate :895)",
         "chunkGate": [3, 1],
         "src": "map5_s02_2.c:860 (WorldObject_Init \"BDOOR1_H\", "
                "134.5318, 0.0, 59.471, 0,0,0), 884-887, 289, 310, 362, "
                "387, 922"},
        # W76-a4 (typing fix): 06LBAG_H is cutscene-ONLY — the sole add
        # lives inside MapEvent_KaufmannBarFightCutscene while
        # g_SysWork.sysStateSteps[0] < 27; the v43-fix header documented
        # this excluded class ("added inside cutscene state machines")
        # before the W76 e1f19d7 addition emitted it UNGATED.
        {"object": "06LBAG_H", "pos": [138.8426, 0.0, 20.2635], "rot0": [0.0, 180.0, 0.0], "driver": "static", "cutsceneOnly": True, "src": ("map5_s02_2.c:880 (WorldObject_Init(&g_WorldObject_06LBag, \"06LBAG_H\", 138.8426f, 0.0f, 20.2635f, 0.0f, 180.0f, 0.0f)); :827-829 (the ONLY add — inside MapEvent_KaufmannBarFightCutscene (:497), while g_SysWork.sysStateSteps[0] < 27: engine-fresh NEVER added)")}
    ],
    # ---- map5_s01 the channeling-stone UFO (W87-F; ufo.c family) — the
    # LAKESIDE landing-strip flyby: a 59-phase (stepData/Q12(0.1)) piecewise
    # direction table drives the ONE saucer, with two teleport waypoints
    # (case 25: vy=-13.0 vz=2.5; case 46: vy=-15.75 vz=-12.25) ----------
    "MAP5_S01": [
        {"object": "<ufo>", "pos": None,
         "driver": "ufo", "cutsceneOnly": True,
         "sprite": "ENBAN.TIM",
         "count": 1, "stateVar": "D_800F0180",
         "spawnSizeRaw": 2048, "spawnJitterRaw": 204,
         "closeSizeRaw": 4096, "closeJitterRaw": 409,
         "spawnUnits": "raw Q12 (arg1/arg2 of Particle_UfoSpawn; "
                       "field_C.s_0.field_0 = arg1/2, .field_2 = "
                       "Q12_TO_Q8(arg2), ufo.c:23-27; close* = the step-8 "
                       "arg3&1 call)",
         "spawn": "steps 6/7/9: Particle_UfoSpawn(&D_800F0180, Q12(0.5), "
                  "Q12(0.05), 0) — map5_s01.c:880, 885, 1015; step 8 the "
                  "close-up variant (Q12(1.0), Q12(0.1), 1) :890 (arg3&1 "
                  "= the full-screen beam sprite, ufo.c:40+)",
         "drift": "step 9: switch (stepData/Q12(0.1)) — the piecewise "
                  "direction table (map5_s01.c:897-1005): cases 0-3 + "
                  "default: mulX=mulZ=0; 4-6/11-13/18-20: (-0.9,+1.0); "
                  "15-17/21-24: (+1.2,+1.0); case 25 TELEPORT (vy=Q12"
                  "(-13.0), vz=Q12(2.5), :936-942); 26-27/31-33/37-39/"
                  "43-45: (-1.2,-1.2); 28-30/34-36/40-42: (+1.2,-1.2); "
                  "case 46 TELEPORT (vy=Q12(-15.75), vz=Q12(-12.25), "
                  ":972-978); 47-49/56-58: (+0.6,-1.6); 50-55: (-0.6,"
                  "-1.6); 59: (0,-1.6). Then vy += dt*mulX*4, vz += "
                  "dt*mulZ*4 (:1012-1013)",
         "timLoad": "map5_s01.c:830 (Fs_QueueStartReadTim(FILE_TIM_"
                    "ENBAN_TIM, FS_BUFFER_1, &D_800F0178))",
         "end": "EventFlag_458 set + ChannelingStone added "
                "(map5_s01.c:1029-1030)",
         "src": "map5_s01.c:830, 880-1015, 1029-1030; ufo.c:13-26"},
    ],
    # ---- map6_s03 corpse (map6_s03.c:266-336; init :202) ----
    "MAP6_S03": [
        {"object": "SITAI_NE", "pos": [75.0, 0.5, 19.7],
         "rot0": [0, 180.0, 0], "driver": "rngWalk",
         "rotBase": 0x800, "vzBase": 19.7, "dirMask": 0x1F, "dirBias": 0x20,
         "vzStep": "rand%5-2", "chunkGate": [1, 0],
         "sound": "Sfx_Unk1614",
         "src": "map6_s03.c:266-336 (walk; init :202)"},
    ],
    # ---- map6_s04 the amusement park (carousel + ferris wheel + the
    # 12-seat spinning carnival ride; user-classified "carnival rides") --
    # CAROUSEL VERDICT (S20 decomp audit, user question "is the camera ON
    # the carousel?"): BOTH, in different contexts. Normal play incl. the
    # Cybil fight: the platform/canopy/fence ring ROTATE IN WORLD SPACE
    # (one shared accumulator D_800ED5B6, masked 0xFFF; rate = D_800EBA30
    # + D_800ED5B4 — fresh 0, fight -455 ~= -40deg/s, ending -122) and
    # the horses stay at FIXED xz/yaw (extern tables D_800EBAAC/EBAD4/
    # EBAFC), only bobbing +/-0.2 (map6_s04_2.c:3615-3643). The ENDING
    # CUTSCENE steps 22-27 (func_800E3244, map6_s04_2.c:2684-2697): the
    # camera ORBITS the center (20,-2,100) at radius 5.2 driven by the
    # SAME accumulator + the light rides along (radius 4.8, yaw+182.9)
    # — so the platform is static in camera space and the ENVIRONMENT
    # appears to rotate (the user's memory). No GsInitCoordinate2/RotMatrix
    # world rotation anywhere in map6_s04. Speed 0 at engine-fresh: the
    # carousel stands still until the boss fight / the ending. ---------
    # The 10 carousel horse slots (map6_s04_2.c:3615-3644): i<6 ride
    # g_WorldObject0[1] = UMA2_HID (phase i*4096/3), i>=6 ride
    # g_WorldObject0[0] = UMA1_HID (phase i*2048+2048) — the MODEL split
    # is per the WorldObjects_Add(&g_WorldObject0[var_a0_2]) index at
    # :3637 (var_a0_2 = 1 for i<6, 0 for i>=6).
    "MAP6_S04": [
        {"object": "UMA2_HID", "driver": "sineBob",
         "attach": "tag-manifest",
         "count": 6, "instRange": [0, 5],
         "posPerInst": [[24.0, 0.0, 105.2], [26.5, 0.0, 99.15],
                        [22.5, 0.0, 93.95], [16.0, 0.0, 94.8],
                        [13.5, 0.0, 100.85], [17.5, 0.0, 106.05]],
         "rot0PerInst": [[0, 37.529296875, 0], [0, 157.5, 0],
                         [0, 277.470703125, 0], [0, 15.029296875, 0],
                         [0, 195.029296875, 0], [0, 0.0, 0]],
         "phaseFormula": "Math_Sin((D_800ED5B6*4) + (Q12(1.0f)*i)/3) — "
                 "map6_s04_2.c:3624 (the i<6 branch; var_a0_2=1 -> "
                 "g_WorldObject0[1] = UMA2_HID, :3427/:3637)",
         "phasePerInst": [0, 1365, 2730, 4096, 5461, 6826],
         "bobDiv": 5, "angleMul": 4, "carousel": "D_800ED5B6",
         "speedSrc": "D_800EBA30 (0) + D_800ED5B4 (0; -0x7A=-122 after "
                     "Cybil, map6_s04_2.c:2612) - BOTH terms add each tick "
                     "(3550-3551), then &0xFFF",
         "data": "posPerInst/rot0PerInst = D_800EBAAC/EBAD4/EBAFC[0..5] "
                 "decoded VERBATIM from VIN/MAP6_S04.BIN (overlay base "
                 "0x800C9578; the offsets + the base (20,0,100) "
                 "Q12, map6_s04_2.c:3617-3618/3420-3422)",
         "gate": "!Get(443) || Get(467) — the whole carousel/horse "
                "block runs while the compound holds (map6_s04_2.c:3546)",
         "src": "map6_s04_2.c:3427, 3615-3645, 3550-3551, 3546"},
        {"object": "UMA1_HID", "driver": "sineBob",
         "attach": "tag-manifest",
         "count": 4, "instRange": [6, 9],
         "posPerInst": [[20.8, 0.0, 103.05], [23.0, 0.0, 99.2],
                        [19.2, 0.0, 96.95], [17.0, 0.0, 100.8]],
         "rot0PerInst": [[0, 0.0, 0], [0, 0.0, 0], [0, 0.0, 0], [0, 0.0, 0]],
         "phaseFormula": "Math_Sin((D_800ED5B6*4) + (Q12(1.0f)*i)/2 + "
                 "Q12(0.5f)) — map6_s04_2.c:3630-3631 (the i>=6 branch; "
                 "var_a0_2=0 -> g_WorldObject0[0] = UMA1_HID, :3426/:3637)",
         "phasePerInst": [14336, 16384, 18432, 20480],
         "bobDiv": 5, "angleMul": 4, "carousel": "D_800ED5B6",
         "speedSrc": "D_800EBA30 (0) + D_800ED5B4 (0; -0x7A=-122 after "
                     "Cybil, map6_s04_2.c:2612) - BOTH terms add each tick "
                     "(3550-3551), then &0xFFF",
         "data": "posPerInst/rot0PerInst = D_800EBAAC/EBAD4/EBAFC[6..9] "
                 "decoded VERBATIM from VIN/MAP6_S04.BIN (overlay base "
                 "0x800C9578; the offsets + the base (20,0,100) "
                 "Q12, map6_s04_2.c:3617-3618/3420-3422)",
         "gate": "!Get(443) || Get(467) — the whole carousel/horse "
                "block runs while the compound holds (map6_s04_2.c:3546)",
         "src": "map6_s04_2.c:3426, 3615-3645, 3550-3551, 3546"},
        {"object": "MGR_KOYA", "pos": [20.0, 1.0, 100.0],
         "rot0": [0, 0, 0], "driver": "carouselSpin",
         "radius": 8.0, "chunkGate": [0, 2],
         "gate": "!Get(443) || Get(467) — the whole carousel/horse "
                "block runs while the compound holds (map6_s04_2.c:3546)",
         "src": "map6_s04_2.c:3648-3660, 3546"},
        {"object": "MGR_STR_", "pos": [20.0, 1.0, 100.0],
         "rot0": [0, 11.25, 0], "driver": "carouselSpin",
         "rotOffsetDeg": 11.25,
         "rotFormula": "rot.vy = D_800ED5B6 + Q12_ANGLE(11.25) — same pos "
                "as MGR_KOYA (map6_s04_2.c:3658-3660)",
         "radius": 8.0, "chunkGate": [0, 2],
         "gate": "!Get(443) || Get(467) — the whole carousel/horse "
                "block runs while the compound holds (map6_s04_2.c:3546)",
         "src": "map6_s04_2.c:3429, 3658-3660, 3546"},
        {"object": "SAKU2_BA", "pos": [20.0, -0.3, 100.0],
         "rot0": [0, 90.0, 0], "driver": "carouselSpin",
         "rotOffsetDeg": 90.0,
         "rotFormula": "rot.vy = D_800ED5B6 + Q12_ANGLE(90) — the i==0 "
                "spoke of the 8-spoke fence ring (the i==0 add at "
                "map6_s04_2.c:3689); added at the HUB pos (20,-0.3,100), "
                "the ring sectors (radius 7.5) live in the model geometry",
         "radius": 7.5, "chunkGate": [0, 2],
         "gate": "!Get(443) || Get(467) — the whole carousel/horse "
                "block runs while the compound holds (map6_s04_2.c:3546)",
         "src": "map6_s04_2.c:3430, 3666-3692, 3546"},
        {"object": "SAK_POL_", "pos": [20.0, 0.0, 100.0],
         "rot0": [0, 90.0, 0], "driver": "carouselSpin",
         "count": 7, "instRange": [1, 7],
         "rotStepDeg": 45.0,
         "rotFormula": "rot.vy = D_800ED5B6 + Q12_ANGLE(90) + i*Q12_ANGLE(45) "
                "for the 7 fence-pole sectors i=1..7 (the add loop "
                "map6_s04_2.c:3675-3691, the SAK_POL_ add at :3685; the "
                "8th sector, i==0, is the SAKU2_BA gate at :3689); pos.y=0 "
                "from the 2nd add on (:3692), all added at the HUB pos (20,0,100)",
         "posPerInst": [[20.0, 0.0, 100.0]] * 7,
         "radius": 7.5, "chunkGate": [0, 2],
         "gate": "!Get(443) || Get(467) — the whole carousel/horse "
                "block runs while the compound holds (map6_s04_2.c:3546)",
         "src": "map6_s04_2.c:3431, 3675-3691, 3546"},
        {"object": "MGR_DRL_", "pos": [20.0, 0.0, 100.0],
         "rot0": [0, 0, 0], "driver": "carouselSpin",
         "count": 4, "rotStepDeg": 90.0,
         "rotFormula": "rot.vy = D_800ED5B6 + i*Q12_ANGLE(90) — 4 doll "
                "adds (map6_s04_2.c:3705-3713), each ALSO adds DRL2_ILI; "
                "both models added at &D_800ED740 = (20,0,100) (the hub "
                "pos; the 0.8 ring is only the visibility AABB)",
         "posPerInst": [[20.0, 0.0, 100.0]] * 4,
         "radius": 0.8, "chunkGate": [0, 2],
         "gate": "!Get(443) || Get(467) — the whole carousel/horse "
                "block runs while the compound holds (map6_s04_2.c:3546)",
         "src": "map6_s04_2.c:3433, 3705-3713, 3546"},
        {"object": "DRL2_ILI", "pos": [20.0, 0.0, 100.0],
         "rot0": [0, 0, 0], "driver": "carouselSpin",
         "count": 4, "rotStepDeg": 90.0,
         "rotFormula": "rot.vy = D_800ED5B6 + i*Q12_ANGLE(90) — 4 adds "
                "paired with MGR_DRL_ at the same pose "
                "(map6_s04_2.c:3712-3713)",
         "posPerInst": [[20.0, 0.0, 100.0]] * 4,
         "radius": 0.8, "chunkGate": [0, 2],
         "gate": "!Get(443) || Get(467) — the whole carousel/horse "
                "block runs while the compound holds (map6_s04_2.c:3546)",
         "src": "map6_s04_2.c:3434, 3705-3713, 3546"},
        {"object": "CHAIR_HI", "pos": [22.8, 0.0, 96.6],
         "rot0": [0, -42.28, 0], "driver": "cutscene",
         "cutscene": "STATIC carousel chair (Math_SetSVectorFastSum rot "
                "y 0xFE1F = -481 raw q3.12; drawn while D_800ED5B8 == 0 — "
                "vanishes after the AMUSE1 case 21)",
         "src": "map6_s04_2.c:3719-3728"},
        {"object": "FW1_BACK", "pos": [8.7, -13.8, -28.0],
         "rot0": [0, 0, 0], "driver": "ferrisWheel",
         "rateRaw": 186413, "rateDegPS": 4.0, "wrapRaw": 1258291,
         "wrapDeg": 27.0, "wrapPeriodS": 6.75, "arms": 5,
         "armStepRaw": 307, "armStepDeg": 27.0, "arm0Raw": -739,
         "arm0Deg": -65.0, "boxRadius": [10.0, 11.25],
         "pendVelRaw": -279620, "pendVelDegPS": -6.0,
         "pendVelFloorRaw": -139810, "pendVelFloorDegPS": -3.0,
         "pendSettleRaw": -93206, "pendSettleDeg": -2.0,
         "eventGate": 452, "eventGatePolarity": "clear",
         "driveGate": "!Get(452) && PLAYER_NEAR_POS(vx,8.0,20.0) && "
                "PLAYER_NEAR_POS(vz,-28.0,22.0) && AABB visible "
                "(map6_s04_2.c:3493-3497)",
         "src": "map6_s04_2.c:3436, 3732-3843"},
        {"object": "FW2_BACK", "pos": [8.7, -13.8, -28.0],
         "rot0": [0, 0, 0], "driver": "ferrisWheel",
         "rateRaw": 186413, "rateDegPS": 4.0, "wrapRaw": 1258291,
         "wrapDeg": 27.0, "wrapPeriodS": 6.75, "arms": 5,
         "armStepRaw": 307, "armStepDeg": 27.0, "arm0Raw": -739,
         "arm0Deg": -65.0, "boxRadius": [10.0, 11.25],
         "eventGate": 452, "eventGatePolarity": "clear",
         "driveGate": "!Get(452) && PLAYER_NEAR_POS(vx,8.0,20.0) && "
                "PLAYER_NEAR_POS(vz,-28.0,22.0) && AABB visible "
                "(map6_s04_2.c:3493-3497)",
         "src": "map6_s04_2.c:3437, 3821-3824 (all three backing models "
                "added at each of the 5 arm poses)"},
        {"object": "FW3WIR_H", "pos": [8.7, -13.8, -28.0],
         "rot0": [0, 0, 0], "driver": "ferrisWheel",
         "rateRaw": 186413, "rateDegPS": 4.0, "wrapRaw": 1258291,
         "wrapDeg": 27.0, "wrapPeriodS": 6.75, "arms": 5,
         "armStepRaw": 307, "armStepDeg": 27.0, "arm0Raw": -739,
         "arm0Deg": -65.0, "boxRadius": [10.0, 11.25],
         "eventGate": 452, "eventGatePolarity": "clear",
         "driveGate": "!Get(452) && PLAYER_NEAR_POS(vx,8.0,20.0) && "
                "PLAYER_NEAR_POS(vz,-28.0,22.0) && AABB visible "
                "(map6_s04_2.c:3493-3497)",
         "src": "map6_s04_2.c:3438, 3821-3824 (all three backing models "
                "added at each of the 5 arm poses)"},
        {"object": "FWBOX1_B", "pos": [8.7, -13.8, -28.0],
         "rot0": [0, 0, 0], "driver": "ferrisWheel", "cabin": True,
         "rateRaw": 186413, "rateDegPS": 4.0, "wrapRaw": 1258291,
         "wrapDeg": 27.0, "wrapPeriodS": 6.75, "arms": 5,
         "armStepRaw": 307, "armStepDeg": 27.0, "arm0Raw": -739,
         "arm0Deg": -65.0, "boxRadius": [10.0, 11.25],
         "cabinRadius": 11.25,
         "pendVelRaw": -279620, "pendVelDegPS": -6.0,
         "pendVelFloorRaw": -139810, "pendVelFloorDegPS": -3.0,
         "pendSettleRaw": -93206, "pendSettleDeg": -2.0,
         "pendulum": "cabin pendulum (3 branches, map6_s04_2.c:3764-3811): "
                "idle timer, vel += dt*Q12(-68.2667) floored -34.1334, "
                "angle += dt*vel, settle -22.7554 else vel >>= 1; rot.vx = "
                "D_800EBB10[i]>>12 (:3829)",
         "parity": "g_WorldObject7[(D_800EBB34+i)&1] — the wrap counter "
                "D_800EBB34 + arm index selects FWBOX1_B (even) vs "
                "FWBOX2_B (odd) at each arm (map6_s04_2.c:3838); t=0 "
                "(D_800EBB34=0): arms 0,2,4",
         "parityMod": 0,
         "eventGate": 452, "eventGatePolarity": "clear",
         "driveGate": "!Get(452) && PLAYER_NEAR_POS(vx,8.0,20.0) && "
                "PLAYER_NEAR_POS(vz,-28.0,22.0) && AABB visible "
                "(map6_s04_2.c:3493-3497)",
         "src": "map6_s04_2.c:3439, 3764-3842"},
        {"object": "FWBOX2_B", "pos": [8.7, -13.8, -28.0],
         "rot0": [0, 0, 0], "driver": "ferrisWheel", "cabin": True,
         "rateRaw": 186413, "rateDegPS": 4.0, "wrapRaw": 1258291,
         "wrapDeg": 27.0, "wrapPeriodS": 6.75, "arms": 5,
         "armStepRaw": 307, "armStepDeg": 27.0, "arm0Raw": -739,
         "arm0Deg": -65.0, "boxRadius": [10.0, 11.25],
         "cabinRadius": 11.25,
         "pendVelRaw": -279620, "pendVelDegPS": -6.0,
         "pendVelFloorRaw": -139810, "pendVelFloorDegPS": -3.0,
         "pendSettleRaw": -93206, "pendSettleDeg": -2.0,
         "pendulum": "cabin pendulum (3 branches, map6_s04_2.c:3764-3811): "
                "idle timer, vel += dt*Q12(-68.2667) floored -34.1334, "
                "angle += dt*vel, settle -22.7554 else vel >>= 1; rot.vx = "
                "D_800EBB10[i]>>12 (:3829)",
         "parity": "g_WorldObject7[(D_800EBB34+i)&1] — the wrap counter "
                "D_800EBB34 + arm index selects FWBOX1_B (even) vs "
                "FWBOX2_B (odd) at each arm (map6_s04_2.c:3841); t=0 "
                "(D_800EBB34=0): arms 1,3",
         "parityMod": 1,
         "eventGate": 452, "eventGatePolarity": "clear",
         "driveGate": "!Get(452) && PLAYER_NEAR_POS(vx,8.0,20.0) && "
                "PLAYER_NEAR_POS(vz,-28.0,22.0) && AABB visible "
                "(map6_s04_2.c:3493-3497)",
         "src": "map6_s04_2.c:3440, 3764-3842"},
        {"object": "WHEEL_BA", "pos": [-16.0, -1.5, -64.0],
         "rot0": [0, 0, 0], "driver": "lissajousOrbit",
         "count": 12, "freqARaw": 807, "freqBRaw": 1126,
         "freqADegPS": 70.9, "freqBDegPS": 99.0, "radius": 4.0,
         "yOff": -1.5, "angleDiv": 30, "eventGate": 453,
         "eventGatePolarity": "clear",
         "label": "the 12-seat spinning carnival ride (the ride "
                  "capsules orbit the center at radius 4, bobbing "
                  "+/-4 y — user-classified 'carnival rides', the "
                  "'balloons' label was wrong)",
         "src": "map6_s04_2.c:3845-3871; gate :3499-3505 (!Get(453) — drive-while-CLEAR, live at engine-fresh)"},
        # ---- W89c2 (§2.3-C): SFLAU_HI — the post-cutscene Flauros.
        # There IS a room add site (Map_WorldObjectsUpdate adds it
        # per-frame while EventFlag_454 is set, map6_s04_2.c:3510-3513)
        # — the v40 "no room add site" exclusion was half-wrong — but
        # the POSE is written by the DMS/cutscene path
        # (Dms_CharacterTransformGet(&g_WorldObject_SFlauros.position,
        # .rotation, "SFLAU", ...) :3230/:3234 + func_800DEC3C :2871 +
        # func_800DF5B0 :2962), binary, NOT map-source: legitimately
        # non-attachable at a fixed pose -> manifest-only (pos=None,
        # the STONE2_H contract) with the flag-454 gate verbatim.
        {"object": "SFLAU_HI", "pos": None,
         "rot0": None, "driver": "static",
         "eventGate": 454, "eventGatePolarity": "set",
         "poseBin": "DMS (not in repo)",
         "initPose": "DMS-ONLY: the pose is written by the cutscene "
                "path (Dms_CharacterTransformGet ... \"SFLAU\" ... "
                "FS_BUFFER_14, map6_s04_2.c:3230/:3234 — the AMUSE2.DMS "
                "data is NOT in the repo; func_800DEC3C :2871 and "
                "func_800DF5B0 :2962 write it pre-DMS) — no map-source "
                "literal exists",
         "cutscene": "post-cutscene Flauros at rest: added per-frame "
                "while Get(EventFlag_454) (map6_s04_2.c:3509-3513 — the "
                "flag SET by the DMS path itself :3234); engine-fresh "
                "(454 clear) NEVER drawn",
         "src": ("map6_s04_2.c:2757 (WorldObject_ModelNameSet(&g_WorldObject_SFlauros.object, \"SFLAU_HI\")); "
                 ":3510-3513 (the per-frame add while Get(EventFlag_454)); :3230/:3234 (Dms_CharacterTransformGet "
                 "\"SFLAU\" — the DMS pose source); map6_s04.h:151 (extern s_WorldObjectPose g_WorldObject_SFlauros)")},
    ],
    # ---- map6_s01 the channeling-stone UFO x5 (W87-F; ufo.c family) —
    # the LIGHTHOUSE-adjacent 5-saucer formation: positions init from the
    # binary radius table D_800D4114[i] (extern .data, values NOT in the
    # decomp repo) on a 5-point ring around (-23,-1,18); case 9's escape
    # spiral is a per-saucer radial accel table ------------------------
    "MAP6_S01": [
        {"object": "<ufo>", "pos": None,
         "driver": "ufo", "cutsceneOnly": True,
         "sprite": "ENBAN.TIM",
         "count": 5, "stateVar": "D_800D4174[5]",
         "spawnSizeRaw": 2048, "spawnJitterRaw": 204,
         "closeSizeRaw": 2048, "closeJitterRaw": 204,
         "spawnUnits": "raw Q12 (arg1/arg2 of Particle_UfoSpawn; "
                       "field_C.s_0.field_0 = arg1/2, .field_2 = "
                       "Q12_TO_Q8(arg2), ufo.c:23-27; close* = the step-8 "
                       "arg3&1 call — ONLY saucer 0 beams, sizes unchanged)",
         "init": "cutscene step 0 (map6_s01_2.c:735-739): vx = FP_FROM("
                 "D_800D4114[i].vx * Sin(i/5)) - Q12(23.0), vy = FP_FROM("
                 "D_800D4114[i].vx * Cos(i/5)) - Q12(1.0), vz = Q12(18.0)"
                 " — the radius table D_800D4114 is BINARY-ONLY (.data; "
                 "values not in the repo, same class as map7_s02 STONE2_H)",
         "spawn": "steps 6/7/9: loop i<ARRAY_SIZE(D_800D4174)=5 "
                  "Particle_UfoSpawn(&D_800D4174[i], Q12(0.5), Q12(0.05), "
                  "0) — map6_s01_2.c:775-779, 784-788, 821-825; step 8 the "
                  "close-up variant (Q12(0.5), Q12(0.05), i==0) :793-797 "
                  "(ONLY saucer 0 gets the arg3&1 full-screen beam, "
                  "ufo.c:40+)",
         "drift": "step 9 (map6_s01_2.c:802-818), while stepData > "
                  "Q12(0.8): var_s4 = Q12(1)-Cos(min((stepData-Q12(0.8))"
                  ">>2, Q12(0.25))); per saucer temp = (var_s4*"
                  "D_800D4114[i].vy + D_800D4114[i].vy)*1.2; vx += dt*"
                  "MULT(temp, Sin(i/5)); vy += dt*MULT(temp, Cos(i/5)) "
                  "(:814-817) — the escape spiral; step ends at stepData "
                  "> Q12(1.8) (:829-831)",
         "timLoad": "map6_s01_2.c:725 (Fs_QueueStartRead(FILE_ANIM_"
                    "UFO4_DMS, FS_BUFFER_13) — the DMS cutscene anim) + "
                    "the ENBAN.TIM load (ufo.c:11)",
         "end": "EventFlag_459 set + ChannelingStone added "
                "(map6_s01_2.c:843-844)",
         "src": "map6_s01_2.c:725, 735-739, 775-830, 843-844; ufo.c:13-26"},
    ],
    # ---- map6_s02 the channeling-stone UFO x15 (W87-F; ufo.c family) —
    # the finale: FIFTEEN saucers, staggered by the binary D_800D3C2C[i]
    # time table (extern .data), all drifting (+3.5,+1.2,-0.2) m/s after
    # 1.5 s; Get(469) (the UFO ending flag) swaps in the UFO1/UFO6 TIMs
    # and un-staggers the formation -------------------------------
    "MAP6_S02": [
        {"object": "<ufo>", "pos": None,
         "driver": "ufo", "cutsceneOnly": True,
         "sprite": "ENBAN.TIM",
         "count": 15, "stateVar": "D_800D3B78[15]",
         "spawnSizeRaw": 2048, "spawnJitterRaw": 204,
         "farJitterRaw": 614,
         "spawnUnits": "raw Q12 (arg1/arg2 of Particle_UfoSpawn; "
                       "field_C.s_0.field_0 = arg1/2, .field_2 = "
                       "Q12_TO_Q8(arg2), ufo.c:23-27; farJitter = the "
                       "step-9 far variant 0.15)",
         "init": "the 15 start positions are BINARY-ONLY (the array is "
                 "overlay .data; no init loop in the decomp — the "
                 "D_800D3C2C[i] stagger table likewise, consumed at "
                 "map6_s02_2.c:580)",
         "spawn": "steps 6/8/9: loop i<15 Particle_UfoSpawn(&D_800D3B78"
                  "[i], Q12(0.5), Q12(0.05), 0) — map6_s02_2.c:471-474, "
                  "487-490; step 9 the far variant (Q12(0.5), Q12(0.15), "
                  "0) :495-498; the per-frame tail :578-592 (steps 11/12/"
                  "13, :573-574; skipped per saucer while !Get(469) && "
                  "D_800D3C8C >= D_800D3C2C[i], :580)",
         "drift": "the tail (map6_s02_2.c:584-588): after D_800D3C8C > "
                  "Q12(1.5): vx += dt*3.5, vy += dt*1.2, vz += dt*(-0.2) "
                  "— ALL 15 drift NE while the stagger holds",
         "timLoad": "map6_s02_2.c:423 (ENBAN.TIM, &D_800D3B70) + :477-"
                    "481 (Get(469): FILE_TIM_UFO1_TIM + FILE_TIM_UFO6_"
                    "TIM into &D_800D3B44[0..1] — the UFO ENDING pair; "
                    "flag 469 set at :419)",
         "end": "the default case returns to gameplay "
                "(SysWork_StateSetNext(SysState_Gameplay), "
                "map6_s02_2.c:556)",
         "src": "map6_s02_2.c:419, 423, 471-498, 578-592; ufo.c:13-26"},
    ],
    # ---- map7 nowhere (stones, beans, bin, belt) ----
    "MAP7_S00": [
{"object": "DR1R_HID", "pos": [60.8, 0.0, -137.45],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "gateDoor slide (the SIX-door set, shared "
                "D_800D4370 z-states; state slot D_800D4370[0] (i>=2 reads i-2, map7_s00_2.c:726))",
         "chunkGate": [1, -4], "sound": "Sfx_Unk1640",
         "src": "map7_s00_2.c:720-731 (add loop), 507-545 (slide)"},
        {"object": "DR1L_HID", "pos": [60.8, 0.0, -137.45],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "gateDoor slide (the SIX-door set, shared "
                "D_800D4370 z-states; state slot D_800D4370[1])",
         "chunkGate": [1, -4], "sound": "Sfx_Unk1640",
         "src": "map7_s00_2.c:720-731 (add loop), 507-545 (slide)"},
        {"object": "DR2R_HID", "pos": [60.8, 0.0, -137.45],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "gateDoor slide (the SIX-door set, shared "
                "D_800D4370 z-states; state slot D_800D4370[2] "
                "(i=4 reads i-2, map7_s00_2.c:726))",
         "chunkGate": [1, -4], "sound": "Sfx_Unk1640",
         "src": "map7_s00_2.c:720-731 (add loop), 507-545 (slide)"},
        {"object": "DR2L_HID", "pos": [60.8, 0.0, -137.45],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "gateDoor slide (the SIX-door set, shared "
                "D_800D4370 z-states; state slot D_800D4370[3] "
                "(i=5 reads i-2, map7_s00_2.c:726))",
         "chunkGate": [1, -4], "sound": "Sfx_Unk1640",
         "src": "map7_s00_2.c:720-731 (add loop), 507-545 (slide)"},
        {"object": "DR3R_HID", "pos": [60.8, 0.0, -137.45],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "gateDoor slide: slot 0 (i=0, even) += dt*vel "
                "clamp Q12(-129.45) (map7_s00_2.c:527-545, the += at "
                ":539-542)",
         "chunkGate": [1, -4], "sound": "Sfx_Unk1640",
         "src": "map7_s00_2.c:507-545, 720-731"},
        {"object": "DR3L_HID", "pos": [60.8, 0.0, -137.45],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "gateDoor slide: slot 1 (i=1, odd) -= dt*vel "
                "clamp Q12(-145.45) (map7_s00_2.c:527-545, the -= at "
                ":531-534)",
         "chunkGate": [1, -4],
         "src": "map7_s00_2.c:507-545, 720-731"},
    ],
    "MAP7_S01": [
        {"object": "STONE1_H", "pos": [-139.5, -1.35, -140.6],
         "rot0": [0, 90.0, 0], "driver": "stoneChoreo",
         "states": [
             {"slide": "vz = (step*409)/8192 - 575897 (case 1)"},
             {"drop": "vel += g_GravitySpeed>>1 (Q12_MULT(vCount,10419)>>1 = 668/tick); vy clamps at -4300"},
             {"wobble": "rotZ -= 284/s; vy = cos(rotZ)*614 - 4914; vz = sin(rotZ)*(-614) - 575488; 0.5s"},
             {"tumble": "vel += g_GravitySpeed (Q12_MULT(vCount,10419)>>12 = 1337 raw/tick — the consumer's constant, fog_poc.c stoneChoreo case 4 'a->stoneVel += 1337'; H_BLANKS_GRAVITY_SCALE 10419 itself is only the per-H-blank scale, game_main.c:135/294); rotZ -= 1365/s; vy += vel*dt; vz += 1228/s; until vy >= 0"},
             {"rest": "pos (-139.5,-0.05,-140.0) rotZ -1024"}],
         "sound": "Sfx_Unk1647/1648/1649",
         "src": "map7_s01_2.c:1485-1559 (case-13 choreography), 2152 (init)"},
        {"object": "DR1L_HID", "pos": [-100.9, 0.0, -60.9],
         "rot0": [0, 0, 0], "driver": "slideDoor", "slideIdx": 0, "axis": "z",
         "speed": 0.1, "accel": 0.25, "resetZ": -60.9,
         "chunkCells": [[-3, -2], [-1, -1]],
         "cutscene": "levitating-door cutscene (local, "
                "map7_s01_2.c:2039-2063): case 2 moves the outer 4 "
                "doors, cases 3/4 all 6; vz += dt*(i&1 ? +D_800E16A8[k] : "
                "-D_800E16A8[k]), accel dt*Q12(0.25) clamped Q12(0.1); the "
                "shared elevator slide (0.35/0.8) is ALSO compiled in "
                "(map7_s01_2.c:2010 include); positions reset to "
                "(-100.9,0,-60.9) at the end (:2090-2093) — also the post-479 "
                "PlacementInit pose (:2178-2183; pre-479 it is "
                "(-20.9,0,-20.9), :2187-2192)",
         "slideSign": "-vz (i=0, even)",
         "src": "map7_s01_2.c:2178 (init), 2039-2063 (slide), "
                "2445-2451 (add chunks (-1,-1)/(-3,-2))"},
        {"object": "DR1R_HID", "pos": [-100.9, 0.0, -60.9],
         "rot0": [0, 0, 0], "driver": "slideDoor", "slideIdx": 1, "axis": "z",
         "speed": 0.1, "accel": 0.25, "resetZ": -60.9,
         "chunkCells": [[-3, -2], [-1, -1]],
         "cutscene": "levitating-door cutscene (local, "
                "map7_s01_2.c:2039-2063) — outer set i<4, slideSign +vz "
                "(i odd, :2044/:2062)",
         "slideSign": "+vz (i=1, odd)",
         "src": "map7_s01_2.c:2179 (init), 2039-2063 (slide), 2445-2451"},
        {"object": "DR3L_HID", "pos": [-100.9, 0.0, -60.9],
         "rot0": [0, 0, 0], "driver": "slideDoor", "slideIdx": 2, "axis": "z",
         "speed": 0.1, "accel": 0.25, "resetZ": -60.9,
         "chunkCells": [[-3, -2], [-1, -1]],
         "cutscene": "levitating-door cutscene (local, "
                "map7_s01_2.c:2039-2063) — outer set i<4, slideSign -vz "
                "(i even, :2044/:2062); PLUS the shared elevator ride "
                "states 14-16 (sharedFunc_800D15F0_3_s01.h:331-365 via "
                "map7_s01_2.c:2010 include)",
         "slideSign": "-vz (i=2, even)",
         "src": "map7_s01_2.c:2180 (init), 2039-2063, 2445-2451, "
                "sharedFunc_800D15F0_3_s01.h:331-365"},
        {"object": "DR3R_HID", "pos": [-100.9, 0.0, -60.9],
         "rot0": [0, 0, 0], "driver": "slideDoor", "slideIdx": 3, "axis": "z",
         "speed": 0.1, "accel": 0.25, "resetZ": -60.9,
         "chunkCells": [[-3, -2], [-1, -1]],
         "cutscene": "levitating-door cutscene (local, "
                "map7_s01_2.c:2039-2063) — outer set i<4, slideSign +vz "
                "(i odd, :2044/:2062); PLUS the shared elevator ride "
                "states 14-16 (sharedFunc_800D15F0_3_s01.h:331-365)",
         "slideSign": "+vz (i=3, odd)",
         "src": "map7_s01_2.c:2181 (init), 2039-2063, 2445-2451, "
                "sharedFunc_800D15F0_3_s01.h:331-365"},
        {"object": "DR2L_HID", "pos": [-100.9, 0.0, -60.9],
         "rot0": [0, 0, 0], "driver": "slideDoor", "slideIdx": 4, "axis": "z",
         "speed": 0.1, "accel": 0.25, "resetZ": -60.9,
         "chunkCells": [[-3, -2], [-1, -1]],
         "cutscene": "levitating-door cutscene (local, "
                "map7_s01_2.c:2039-2063) — inner set i>=4 moves only from "
                "case 3 on (D_800E16A8[1], :2056-2063); PLUS the shared "
                "elevator ride states 15-16 (inner set, "
                "sharedFunc_800D15F0_3_s01.h:342-355)",
         "slideSign": "-vz (i=4, even)",
         "src": "map7_s01_2.c:2182 (init), 2039-2063, 2445-2451, "
                "sharedFunc_800D15F0_3_s01.h:331-365"},
        {"object": "DR2R_HID", "pos": [-100.9, 0.0, -60.9],
         "rot0": [0, 0, 0], "driver": "slideDoor", "slideIdx": 5, "axis": "z",
         "speed": 0.1, "accel": 0.25, "resetZ": -60.9,
         "chunkCells": [[-3, -2], [-1, -1]],
         "cutscene": "levitating-door cutscene (local, "
                "map7_s01_2.c:2039-2063) — inner set i>=4 from case 3 on "
                "(:2056-2063); PLUS the shared elevator ride states 15-16 "
                "(inner set, sharedFunc_800D15F0_3_s01.h:342-355)",
         "slideSign": "+vz (i=5, odd)",
         "src": "map7_s01_2.c:2183 (init), 2039-2063, 2445-2451, "
                "sharedFunc_800D15F0_3_s01.h:331-365"},
    ],
    "MAP7_S02": [
        {"object": "BEAN1_HI", "pos": [62.3, -1.4, -61.0],
         "objectPerInst": ["BEAN%d_HI" % (i // 2 + 1) for i in range(16)],
         "objectPerInstSrc": "map7_s02_2.c:3434-3437: beanObjName[4] = "
                "(i >> 1) + '1' — TWO beans per model, BEAN1_HI..BEAN8_HI",
         "initRangeY": [-1.45, -1.3501], "initRangeZ": [-61.07, -60.93],
         "rot0": "rand16(0..4095)", "driver": "gravityScatter",
         "count": 16, "scatterAmp": 2.2, "gravityRaw": 10419,
         "gravityUnits": "H_BLANKS_GRAVITY_SCALE Q12(9.8*0.25956907477)="
                "10419 raw per H-BLANK; the per-tick velocity increment is "
                "g_GravitySpeed = Q12_MULT(vCount,10419) = 1337 raw at the "
                "30Hz tick (vCount 526) — game_main.c:132-137,295",
         "vyClampRaw": 20480, "floorY": 0.0,
         "scatterInit": "amp[i] = FP_FROM(sin(Rng(0,511)|0x200)*Q12(2.2), 12); angle[i] = Rng(0,4095)",
         "cutsceneOnly": True,
         "cutsceneSrc": "map7_s02_2.c:1042-1176 (func_800DC14C, the "
                "bag cutscene): the beans are added ONLY "
                "inside the bag cutscene (case 14 :1127-1162 loops until "
                "floorHitCount==16; engine-fresh they never draw)",
         "sound": "Sfx_Unk1662/1651",
         "src": "map7_s02_2.c:1127-1162, 3434-3446"},
        # STONE2_H — v28.1 FIX (audit A M1, re-verified): the previous pos
        # [-139.5,-1.35,-140.6] + rot0 [0,90,0] were FABRICATED (copied from
        # map7_s01's STONE1_H at map7_s01_2.c:2152). D_800EBB64 is
        # extern-only in the repo (map7_s02.h:104; binary .data @
        # 0x800EDF08 per sym.map7_s02.txt:405) and there is NO
        # WorldObjects_Add for it anywhere — the only pos values the decomp
        # pins are the slide-start vz -140.6 (:2645) and the rest pose
        # (-139.5,-0.05,-140.0) rotZ -0.25 (:2695-2698). No posed node is
        # emitted (pos=None => manifest-only; cutsceneOnly suppresses
        # consumer draw).
        {"object": "STONE2_H", "pos": None,
         "rot0": None, "driver": "stoneChoreo",
         "initPose": "BINARY-ONLY: s_WorldObjectPose D_800EBB64 @ "
                "0x800EDF08 (extern map7_s02.h:104) — the initial pos/rot "
                "are NOT in the decomp repo; the choreography pins only "
                "the slide-start vz -140.6 (map7_s02_2.c:2645) and the "
                "final rest pose (-139.5,-0.05,-140.0) rotZ -0.25 "
                "(:2695-2698)",
         "cutscene": "stoneChoreo (map7_s02_2.c:2627-2703): slide "
                "vz=(step*0.1)/2-140.6 (:2645); drop vel += g_GravitySpeed>>1, vy "
                "clamp -1.05; wobble rot.vz += dt*Q12(-0.0694)=-284 raw "
                "(:2668), vy=cos(rotZ)*0.15-(1.2-1), vz=sin(rotZ)*(-0.15)"
                "-140.5; tumble rot.vz += dt*Q12(-0.3333)=-1365 raw "
                "(:2682), vy += vel*dt, vz += dt*0.3; model swaps "
                "STONE2_H->STONE3_H at step 1 end (:2639); NEVER "
                "WorldObjects_Add'ed in the decomp (no add call exists)",
         "cutsceneOnly": True,
         "src": "map7_s02_2.c:2627-2703 (rates :2668/:2682; model swap "
                ":2639; slide :2645; rest :2695-2698), map7_s02.h:104, "
                "sym.map7_s02.txt:405"},
        # ---- the nowhere elevator doors (6; the same shared set that
        # map7_s01's levitating-door cutscene slides) — the SHARED
        # elevator slide code is compiled in (map7_s02_2.c:3111 include)
        # and IS invokable here: map event [153] (map_events.c:1444-1451,
        # TouchObbFacing+Button at mapPoint 23 (-102.5,-59.5) — right at
        # the doors at -100.9/0/-60.9, map7_s02/map_points.h:158-164)
        # enters SysState_EventCallback with eventParam 42 →
        # g_MapEventFuncs[42] = sharedFunc_800D15F0_3_s01 (header.c:71
        # registration; game_sys_states.c:818 dispatch) — the elevator
        # ride cutscene slides the doors (states 14-16) and resets vz to
        # -60.9 on exit (shared default case, :385-391). The flag-549-
        # gated examine event [154] (MAP_MSG(132) "The elevator doesn't
        # appear to be working", map7_s02_2.c:226) is the BROKEN-elevator
        # message at mapPoint 14. Engine-fresh (no event run) the doors
        # sit closed at the authored pose, added in chunks
        # (-1,-1)/(-3,-2) (map7_s02_2.c:3681-3687).
        {"object": "DR1L_HID", "pos": [-100.9, 0.0, -60.9],
         "rot0": [0, 0, 0], "driver": "slideDoor", "slideIdx": 0, "axis": "z",
         "speed": 0.35, "accel": 0.8, "resetZ": -60.9,
         "chunkCells": [[-3, -2], [-1, -1]],
         "cutscene": "elevator ride states 14-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:331-365 via map7_s02_2.c:3111; "
                "invoked by map event [153] — TouchObbFacing+Button at "
                "mapPoint 23 (-102.5,-59.5) → eventParam 42 = "
                "sharedFunc_800D15F0_3_s01 (map_events.c:1444-1451, "
                "header.c:71); vz resets to -60.9 on exit "
                "(shared default :385-391))",
         "slideSign": "-vz (i=0, even)",
         "src": "map7_s02_2.c:3465, 3681-3687 (add chunks (-1,-1)/"
                "(-3,-2)), sharedFunc_800D15F0_3_s01.h:331-365, "
                "map7_s02.h:109"},
        {"object": "DR1R_HID", "pos": [-100.9, 0.0, -60.9],
         "rot0": [0, 0, 0], "driver": "slideDoor", "slideIdx": 1, "axis": "z",
         "speed": 0.35, "accel": 0.8, "resetZ": -60.9,
         "chunkCells": [[-3, -2], [-1, -1]],
         "cutscene": "elevator ride states 14-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:331-365 via map7_s02_2.c:3111; "
                "invoked by map event [153] — TouchObbFacing+Button at "
                "mapPoint 23 (-102.5,-59.5) → eventParam 42 = "
                "sharedFunc_800D15F0_3_s01 (map_events.c:1444-1451, "
                "header.c:71); vz resets to -60.9 on exit "
                "(shared default :385-391))",
         "slideSign": "+vz (i=1, odd)",
         "src": "map7_s02_2.c:3466, 3681-3687, sharedFunc_800D15F0_3_s01.h:"
                "331-365, map7_s02.h:109"},
        {"object": "DR3L_HID", "pos": [-100.9, 0.0, -60.9],
         "rot0": [0, 0, 0], "driver": "slideDoor", "slideIdx": 2, "axis": "z",
         "speed": 0.35, "accel": 0.8, "resetZ": -60.9,
         "chunkCells": [[-3, -2], [-1, -1]],
         "cutscene": "elevator ride states 14-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:331-365 via map7_s02_2.c:3111; "
                "invoked by map event [153] — TouchObbFacing+Button at "
                "mapPoint 23 (-102.5,-59.5) → eventParam 42 = "
                "sharedFunc_800D15F0_3_s01 (map_events.c:1444-1451, "
                "header.c:71); vz resets to -60.9 on exit "
                "(shared default :385-391))",
         "slideSign": "-vz (i=2, even)",
         "src": "map7_s02_2.c:3467, 3681-3687, sharedFunc_800D15F0_3_s01.h:"
                "331-365, map7_s02.h:109"},
        {"object": "DR3R_HID", "pos": [-100.9, 0.0, -60.9],
         "rot0": [0, 0, 0], "driver": "slideDoor", "slideIdx": 3, "axis": "z",
         "speed": 0.35, "accel": 0.8, "resetZ": -60.9,
         "chunkCells": [[-3, -2], [-1, -1]],
         "cutscene": "elevator ride states 14-16 (shared code, "
                "sharedFunc_800D15F0_3_s01.h:331-365 via map7_s02_2.c:3111; "
                "invoked by map event [153] — TouchObbFacing+Button at "
                "mapPoint 23 (-102.5,-59.5) → eventParam 42 = "
                "sharedFunc_800D15F0_3_s01 (map_events.c:1444-1451, "
                "header.c:71); vz resets to -60.9 on exit "
                "(shared default :385-391))",
         "slideSign": "+vz (i=3, odd)",
         "src": "map7_s02_2.c:3468, 3681-3687, sharedFunc_800D15F0_3_s01.h:"
                "331-365, map7_s02.h:109"},
        {"object": "DR2L_HID", "pos": [-100.9, 0.0, -60.9],
         "rot0": [0, 0, 0], "driver": "slideDoor", "slideIdx": 4, "axis": "z",
         "speed": 0.35, "accel": 0.8, "resetZ": -60.9,
         "chunkCells": [[-3, -2], [-1, -1]],
         "cutscene": "elevator ride states 15-16 (shared code, inner set "
                "i>=4, sharedFunc_800D15F0_3_s01.h:342-355 via "
                "map7_s02_2.c:3111; invoked by map event [153] — "
                "TouchObbFacing+Button at mapPoint 23 (-102.5,-59.5) → "
                "eventParam 42 = sharedFunc_800D15F0_3_s01 "
                "(map_events.c:1444-1451, header.c:71); vz resets to "
                "-60.9 on exit (shared default :385-391))",
         "slideSign": "-vz (i=4, even)",
         "src": "map7_s02_2.c:3469, 3681-3687, sharedFunc_800D15F0_3_s01.h:"
                "331-365, map7_s02.h:109"},
        {"object": "DR2R_HID", "pos": [-100.9, 0.0, -60.9],
         "rot0": [0, 0, 0], "driver": "slideDoor", "slideIdx": 5, "axis": "z",
         "speed": 0.35, "accel": 0.8, "resetZ": -60.9,
         "chunkCells": [[-3, -2], [-1, -1]],
         "cutscene": "elevator ride states 15-16 (shared code, inner set "
                "i>=4, sharedFunc_800D15F0_3_s01.h:342-355 via "
                "map7_s02_2.c:3111; invoked by map event [153] — "
                "TouchObbFacing+Button at mapPoint 23 (-102.5,-59.5) → "
                "eventParam 42 = sharedFunc_800D15F0_3_s01 "
                "(map_events.c:1444-1451, header.c:71); vz resets to "
                "-60.9 on exit (shared default :385-391))",
         "slideSign": "+vz (i=5, odd)",
         "src": "map7_s02_2.c:3470, 3681-3687, sharedFunc_800D15F0_3_s01.h:"
                "331-365, map7_s02.h:109"},
        # ---- dagger-room doors (EventFlag_557) ----
        {"object": "DOR1_HID", "pos": [21.15, -0.8, -60.0],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "dagger-room doors fly open (EventFlag_557 set): "
                "rotation.vy = Q12_ANGLE(+25deg) at cutscene step 5 "
                "(map7_s02_2.c:1504); added in chunk (0,-2) only while "
                "Get(557) (:3546-3553)",
         "eventGate": 557, "eventGatePolarity": "set",
         "chunkGate": [0, -2],
         "src": "map7_s02_2.c:3425 (init 21.15/-0.8/-60.0), 1504, "
                "3546-3553"},
        {"object": "DOR2_HID", "pos": [21.15, -0.1, -60.0],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "dagger-room doors fly open: rotation.vy = "
                "Q12_ANGLE(+58deg) (map7_s02_2.c:1505); added in chunk "
                "(0,-2) while Get(557)",
         "eventGate": 557, "eventGatePolarity": "set",
         "chunkGate": [0, -2],
         "src": "map7_s02_2.c:3426, 1505, 3546-3553"},
        {"object": "DOR3_HID", "pos": [21.15, -0.1, -61.5],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "dagger-room doors fly open: rotation.vy = "
                "Q12_ANGLE(-50deg) (map7_s02_2.c:1506); added in chunk "
                "(0,-2) while Get(557)",
         "eventGate": 557, "eventGatePolarity": "set",
         "chunkGate": [0, -2],
         "src": "map7_s02_2.c:3427, 1506, 3546-3553"},
        {"object": "DOR4_HID", "pos": [21.15, -0.8, -61.5],
         "rot0": [0, 0, 0], "driver": "cutscene",
         "cutscene": "dagger-room doors fly open: rotation.vy = "
                "Q12_ANGLE(-15deg) (map7_s02_2.c:1507); added in chunk "
                "(0,-2) while Get(557)",
         "eventGate": 557, "eventGatePolarity": "set",
         "chunkGate": [0, -2],
         "src": "map7_s02_2.c:3428, 1507, 3546-3553"},
        # ---- W89c2 (§2.3-D): COVER_HI — the Disk-of-Ouroboros stand
        # cover, cutscene-ONLY (the 06LBAG_H pattern exactly: the sole
        # adds live inside a cutscene state machine — steps 2/3/4 of
        # map event [25]'s func_800DE1FC, the Ouroboros scene that also
        # owns g_SysWork.lensFlareBoneCoord :1842; engine-fresh NEVER
        # added, so cutsceneOnly suppresses the consumer draw).
        {"object": "COVER_HI", "pos": [139.71, 0.3, -59.55],
         "rot0": [0, 0, 0], "driver": "static", "cutsceneOnly": True,
         "src": ("map7_s02_2.c:3421 (WorldObject_PlacementInit(&g_WorldObject_Cover, \"COVER_HI\", 139.71f, 0.3f, -59.55f)); "
                 ":1862/:1867/:1871 (the ONLY adds — steps 2/3/4 of map event [25]'s func_800DE1FC (:1778), "
                 "WorldObjects_Add(&g_WorldObject_Cover.object, &g_WorldObject_Cover.position, &SVECTOR3_Zero)); "
                 "map_events.c:224-232 (event [25]: requiredFlag EventFlag_550, Tick, SysState_EventCallback, "
                 "eventParam 20 -> func_800DE1FC at header.c:49); :1842 (g_SysWork.lensFlareBoneCoord = NULL — the Ouroboros stand scene)")},
    ],
    "MAP7_S03": [
        {"object": "BIN_HIDE", "pos": [140.0, 0.0, -100.0],
         "rot0": [0, 0, 0], "driver": "binSpin",
         "cutscene": "binSpin rot.vx = D_800F482C; -= Q12_DIV(dt, Q12(3.6))"
                " = 100 deg/s (map7_s03_3.c:8198-8202); runs while "
                "g_Cutscene_UpdateBin (step 21 :6253-6255) — DEMO-gated",
         "src": "map7_s03_3.c:8198-8202, 6253-6255"},
        {"object": "REAL_HID", "pos": [100.0, 0.0, -140.0],
         "rot0": [0, 0, 0], "driver": "scrollBelt",
         "cutscene": "scrollBelt vz = base - (dt*2.67 wrap 20), 3 copies",
         "count": 3, "spacing": 20.0, "speed": 2.67,
         "src": "map7_s03_3.c:8147 (name), 8254-8298 (func_800E98EC: "
                "advance dt*2.67 wrap 20 :8261-8267; 3 copies :8269-8284; "
                "add while D_800F4818 :8286-8288)"},
        # Belt riders (map7_s03_3.c:8286-8296): each of the 3 copies adds
        # REAL_HID (flag D_800F4818), URA_HIDE (D_800F4819) and UNDER_HI
        # (D_800F481A) — the SAME belt math, gated per-object by the ending
        # sequence flags; scroll pauses while D_800F4819==2 (:8259-8262).
        {"object": "URA_HIDE", "pos": [100.0, 0.0, -140.0],
         "rot0": [0, 0, 0], "driver": "scrollBelt",
         "cutscene": "scrollBelt vz = base - (dt*2.67 wrap 20), 3 copies "
                "(-20/0/+20) — the 2nd belt rider (g_WorldObject_Ura, "
                "model URA_HIDE, map7_s03_3.c:8148; gated D_800F4819)",
         "count": 3, "spacing": 20.0, "speed": 2.67,
         "src": "map7_s03_3.c:8148, 8254-8298 (add :8290-8292)"},
        {"object": "UNDER_HI", "pos": [100.0, 0.0, -140.0],
         "rot0": [0, 0, 0], "driver": "scrollBelt",
         "cutscene": "scrollBelt vz = base - (dt*2.67 wrap 20), 3 copies "
                "(-20/0/+20) — the 3rd belt rider (g_WorldObject_Under, "
                "model UNDER_HI, map7_s03_3.c:8149; gated D_800F481A)",
         "count": 3, "spacing": 20.0, "speed": 2.67,
         "src": "map7_s03_3.c:8149, 8254-8298 (add :8294-8296)"},
    ],
}

# v43 (RIP2-4): the MAP7 slideDoor "chunkCells" expansion. The engine adds
# the six levitating doors on the EXACT diagonal pair of add-chunks —
#     case MAP_CHUNK_CELL(-1, -1):
#     case MAP_CHUNK_CELL(-3, -2):
#         for (i = 0; i < 6; i++) WorldObjects_Add(&g_WorldObject_Dr[i]...)
# (map7_s01_2.c:2445-2451, map7_s02_2.c:3681-3687) — and the emitted
# chunkGate's per-axis-OR encoding ("x-alts", "z-alts") CANNOT express a
# diagonal pair: the old ["-1|-3", "-1|-2"] cross-products to the 4 cells
# (-1,-1)/(-1,-2)/(-3,-1)/(-3,-2), of which (-1,-2) (Stone1/Ana + SavePad,
# map7_s01_2.c:2465-2493) and (-3,-1) (no case) are spurious — the engine
# never draws the doors there. Entries carrying "chunkCells" are expanded
# here into ONE propAnims entry PER engine add-chunk, each with an
# EXACT-CELL chunkGate [x, z] (every consumer — fog_poc.c, camtrack.html,
# the Wallpaper twin — decodes a 2-int gate as the single exact cell).
# The doors' pos cell (-3,-2) comes FIRST: _room_prop_anims attaches by
# pos-cell, and the consumers bind an object's items to the FIRST matching
# entry — the binding entry must be the one whose gate passes in the room
# where the object lives (render stays bit-identical; the second entry
# carries the other engine add-chunk for any gate-applying consumer, e.g.
# a neighbor merge: the union of the two entries' cells IS the engine's
# exact pair).
for _ovl in list(_PROP_ANIMS):
    _expanded = []
    for _e in _PROP_ANIMS[_ovl]:
        _cells = _e.get("chunkCells")
        if not _cells:
            _expanded.append(_e)
            continue
        for _cell in _cells:
            _e2 = dict(_e)
            del _e2["chunkCells"]
            _e2["chunkGate"] = list(_cell)
            _expanded.append(_e2)
    _PROP_ANIMS[_ovl] = _expanded


def _room_env_fx(room_name, resolver=None, report=None):
    """v3 envEffects + waterZones for one room GLB (AREA-level data).

    Tag from the room filename prefix (THR/HP/DR/...). The effect-texture
    FLAG is per OVERLAY (MapIdx), not per area — a room GLB cannot know its
    overlay — EXCEPT the sewers, where the flag is constant for the whole
    area (DR/DRU = WaterRefract, env_effects.c:131-136) and is attached so
    sewer GLBs are self-contained. v39: the SAME for the nightmare school
    (the room->overlay binding in the SH1X.env table (derive_room_env's
    map_points coverage) resolves MAP1_S02/MAP1_S03 rooms; the flag is
    area-constant for every room those overlays load: Water = WATER.TIM,
    env_effects.c:137-139) — the school rooms get the SAME self-contained
    treatment as the sewers. v45: the DR/DRU envEffects block carries the
    full waterRefract payload (the DR_WAVE bytes + live-tile formulas —
    _dr_wave_payload) so the animated water tile regenerates from the GLB
    alone. Returns ({}, []) for areas with no FX
    (the graceful no-op contract — old behavior preserved)."""
    tag = _room_tag(room_name)
    known = {t[0] for t in _MAP_INFOS}
    if tag not in known:
        return {}, []
    zones = []
    for z in _WATER_ZONES.get(tag, ()):
        # illumination is emitted RAW q11_4 (Q4) exactly as stored in
        # WATER_LIGHT_ZONES (map_info.c:389-401; all 4 rows = 8); the
        # engine consumes it via Q4_TO_Q12 (lens_flare.c:88) => meters =
        # raw/16. "illuminationMeters" is the decoded convenience field;
        # the bounds minX..maxZ are decoded meters (q11_4 raw/16).
        zones.append({
            "enabled": z[0], "illumination": z[1],
            "illuminationQ4": z[1],
            "illuminationMeters": z[1] / 16.0,
            "minX": z[2], "maxX": z[3], "minZ": z[4], "maxZ": z[5],
            "units": "illumination: Q4 (raw); meters = value/16 (engine "
                     "lens_flare.c:88 Q4_TO_Q12(illum)); bounds: meters "
                     "(s_WaterZone q11_4 raw / 16)",
            "struct": "s_WaterZone map.h:271-281",
        })
    env = {}
    # W76: the overlay-bound fire/glass/blood effect textures (the v3
    # emission only carried the area-constant Water/WaterRefract). The
    # overlay comes from the SH1X.env binding; an unbound room emits
    # nothing (the graceful no-op contract).
    _ov = (_room_env_table().get(room_name.upper()) or {}).get("overlay")
    _fx = _OVERLAY_ENV_FX.get(_ov)
    # W77: the SU exclusion was too wide — the overlay family binds PER
    # OVERLAY, and MAP1_S05 (Fire|Ef) is a SU-area overlay whose rooms
    # (SU00FF) fell through to the SU water branch below and emitted
    # NOTHING (the water branch only knows MAP1_S02/S03). The DR/DRU areas
    # keep their WaterRefract branch (their overlays MAP5_S00/MAP6_S03 are
    # not in _OVERLAY_ENV_FX anyway); SU rooms resolve by overlay: S02/S03
    # -> Water (unchanged), S05 -> Fire|Ef.
    if _fx is not None and tag not in ("DR", "DRU"):
        env = {"effectTexFlag": _fx[0], "tim": _fx[1], "eventFlag": _fx[2],
               "mapIdx": None,
               "src": "env_effects.c Map_EffectTexturesLoad (the overlay's "
                      "effect texture row; the flag-dependent rows load "
                      "while the event flag is UNSET)"}
    elif tag in ("DR", "DRU"):
        env = {"effectTexFlag": "WaterRefract", "tim": "DR_WAVE.TIM",
               "mapIdx": 29 if tag == "DR" else 36,
               "eventFlag": None,
               "src": "env_effects.c:131-136 (MapIdx_MAP5_S00/MAP6_S03)"}
        # v45 (S22 water-texture audit): the full DR_WAVE payload — the
        # live tile, its scroll formulas and the raw sheet nibbles — so
        # consumers reproduce the animated water WITHOUT hardcoded assets.
        if resolver is not None:
            payload = _dr_wave_payload(resolver, room_name, report)
            if payload is not None:
                env["waterRefract"] = payload
    elif tag == "SU":
        # v39: the nightmare school — the overlay binding comes from the
        # SH1X.env table (derive_room_env). MAP1_S02 = mapIdx 5, MAP1_S03 = 6
        # (include/bodyprog/map/map.h:26-70). Both load WATER.TIM
        # (env_effects.c:137-139). Rooms whose overlay binding is unknown
        # (not in the env table) emit nothing (the no-op contract).
        ov = (_room_env_table().get(room_name.upper()) or {}).get("overlay")
        if ov == "MAP1_S02":
            env = {"effectTexFlag": "Water", "tim": "WATER.TIM",
                   "mapIdx": 5, "eventFlag": None,
                   "src": "env_effects.c:137-139 (MapIdx_MAP1_S02)"}
        elif ov == "MAP1_S03":
            env = {"effectTexFlag": "Water", "tim": "WATER.TIM",
                   "mapIdx": 6, "eventFlag": None,
                   "src": "env_effects.c:137-139 (MapIdx_MAP1_S03)"}
    return env, zones


_WATER_TEX_SRC = (
    "Map_EffectTexturesLoad env_effects.c:205-207 (case EffectTextureFlag_"
    "Water: Fs_QueueStartReadTim(FILE_TIM_WATER_TIM, ..., &D_800A908C)) + "
    "Fs_QueuePostLoadTim fs_queue.c:643-678 (the D_800A908C NTSC upload "
    "descriptor data.c:118 = {tPage {0,13}, u=0, v=0, clutX=224, clutY=0}: "
    "pixels -> VRAM page 13 x=832 y=0 (128x128 texels, 4bpp), CLUT rows "
    "0/1 -> (224,0)/(224,1)). Consumers draw with tpage 45 (0x2D: page X "
    "13, ABR-1 ADDITIVE, 4bpp) + clut words 0xE (row 0) / 0x4E (row 1) — "
    "water.c:424/489-490, the setSemiTrans(1) additive quads."
)


def _room_water_tex(room_name, resolver, report):
    """v39: SH1X.waterTex — the WATER.TIM effect texture, VERBATIM.

    Emitted for rooms whose envEffects is the school Water effect (the
    overlay binding resolved MAP1_S02/MAP1_S03). The block carries the
    full decoded TIM: 128x128 4bpp pixels (2 texels/byte, low nibble =
    even u), the 2 CLUT rows (16 u16 each, raw 15-bit), the VRAM upload
    positions and the tpage/clut words the game's draw code uses. The
    pixel regions the school water samples (water.c):
      u 64..95,  v 64..127 — the stream surface strip tile (32x64)
      u 64..95 / 96..127, v 0..63 / 64..127 — the 4 droplet sprites
      u 0..63, v 32*frame..+31 — the map1_s03 spray frames (4 frames)
    The pixels are the RAW 4bpp nibble sheet (unbiased, no palette
    applied). A missing WATER.TIM resolves to None (the consumer's
    legacy approximation path — graceful no-op)."""
    entry = None
    try:
        entry, _rec = resolver.resolve("WATER", room_name)
    except Exception:
        entry = None
    if entry is None:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: waterTex: WATER.TIM not resolved — "
                f"waterTex extras omitted (legacy approximation path)")
        return None
    try:
        tim = TimFile("WATER", entry.read_bytes())
    except Exception as e:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: waterTex: WATER.TIM: {e}")
        return None
    if tim.width != 128 or tim.height != 128 or tim.clut_w != 16 \
            or tim.clut_h < 2:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: waterTex: WATER.TIM is {tim.width}x"
                f"{tim.height} clut {tim.clut_w}x{tim.clut_h} — unexpected "
                f"layout, waterTex extras omitted")
        return None
    # V45 R1-F1 (the _tim4_parts v48 RIP-2 contract): TimFile does NOT
    # raise on truncated data — it records "CLUT truncated" / "image
    # data truncated" and leaves clut_data/img_data SHORT. The header-only
    # gate above passes, so the 2-row CLUT unpack below raised
    # struct.error (the whole-room-export kill class) and the pixels
    # slice emitted silently-short pixels. None instead.
    if tim.problems:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: waterTex: WATER.TIM truncated "
                f"({'; '.join(tim.problems)}) — extras omitted")
        return None
    clut_rows = []
    for r in range(2):
        row = struct.unpack_from("<16H", tim.clut_data, r * 32)
        clut_rows.append([int(c) & 0xFFFF for c in row])
    return {
        "tim": "WATER.TIM", "bpp": 4,
        "width": 128, "height": 128,
        "pixels": _b64(bytes(tim.img_data[:8192])),
        "clut": clut_rows,
        "vram": {"pixelX": 832, "pixelY": 0, "clutX": 224, "clutY": 0,
                 "note": "NTSC D_800A908C upload (data.c:118); PAL "
                          "(224,0)->(928,432) (data.c:95 + CLUT_BASE "
                          "env_effects.c:107)"},
        "tpage": 45, "clutWords": [14, 78],
        "regions": {
            "streamStrip": {"u": [64, 95], "v": [64, 127],
                             "src": "water.c:693-696 (u 64..95, v 64..127 "
                                     "body tiles; leading window "
                                     "v [127-t,127])"},
            "dropletSprites": {"u": [[64, 95], [96, 127]],
                                    "v": [[0, 63], [64, 127]],
                                    "src": "water.c:424-433 (u0 0x40/0x60 "
                                            "+ (frame&2)*16, v window "
                                            "field_17C + (frame&1)<<6)"},
            "sprayFrames": {"u": [0, 63], "v": [0, 127],
                             "frames": 4, "frameV": 32,
                             "src": "map1_s03.c:164-167 (u 0..63, "
                                     "v 32*frame..+31)"},
        },
        "src": _WATER_TEX_SRC,
    }


_FIRE_TEX_SRC = (
    "Map_EffectTexturesLoad env_effects.c:209-212 (case EffectTextureFlag_"
    "Fire: D_800A9094.v = 120; Fs_QueueStartReadTim(FILE_TIM_FIRE_TIM, "
    "..., &D_800A9094)) + Fs_QueuePostLoadTim fs_queue.c:643-678 (the "
    "D_800A9094 NTSC upload descriptor data.c:114 = {tPage {0,13}, u=0, "
    "v=120, clutX=224, clutY=8}: pixels -> VRAM page 13 x=832 y=120 (4bpp), "
    "CLUT rows -> (224,8)/(224,9)) + fire.c sharedFunc_800CB040/800CB884 "
    "(the packed UV/tpage writes decoded to the regions below). Consumers "
    "draw the flames with tpage 0x6D (page 13, 4bpp, ABR-3 B+F/4 — every "
    "tier: the u1 packed store's tpage word is 0x006D in all branches), "
    "the state-10 puff + state-9 ember with tpage 0x4D (ABR-2 B-F) and the "
    "state-11 smoke with tpage 0x0D (ABR-0 B/2+F/2); clut words 0x20E "
    "(row 0, (224,8)) / 0x24E (row 1, (224,9)). W87: the REAL disc sheet "
    "(sh1_assets/TIM/FIRE.TIM = TIM/FIRE.TIM, FILE_TIM_FIRE_TIM 1845) is "
    "128x136 texels + 2 CLUT rows — every fire.c-addressed texel is u "
    "0..127, v 0..135, so 128x136 is the FULL addressed sheet (the pre-W87 "
    ">=192-wide gate rejected it; 192 was the FALLBACK header's own "
    "dead-space padding u 128..191, which no draw code reads)."
)


def _room_fire_tex(room_name, resolver, report):
    """W77: SH1X.fireTex — the FIRE.TIM effect texture, VERBATIM (the
    waterTex contract: 4bpp nibble sheet, low nibble = even u, plus the
    CLUT rows). Emitted for rooms whose envEffects is a Fire family
    (effectTexFlag contains "Fire" — MAP1_S05 Fire|Ef, MAP3_S05/MAP4_S01
    Fire). The engine uploads the image at VRAM (832,120) (D_800A9094.v =
    120, env_effects.c:209-212) and the two CLUT rows at (224,8)/(224,9);
    the sprite UVs below are SHEET-relative (u = VRAM x - 832, v = VRAM y
    - 120), so the sheet must be >= 128 x 136 texels for every region the
    draw code addresses (every flame tier rides tpage 0x6D = VRAM page 13;
    tier-2 = u 64..127 v 192..255, the same u column as flameB one band
    lower — the u1 store's tpage word is 0x006D in both branches,
    fire.c:178-181; the REAL disc FIRE.TIM is exactly 128x136 — W87: the
    old >=192-wide gate rejected it, 192 was the FALLBACK sheet's own
    dead-space padding u 128..191 that no draw code reads). A missing
    FIRE.TIM resolves to None (the consumer's documented procedural
    fallback sheet)."""
    entry = None
    try:
        entry, _rec = resolver.resolve("FIRE", room_name)
    except Exception:
        entry = None
    if entry is None:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: fireTex: FIRE.TIM not resolved — "
                f"fireTex extras omitted (consumer fallback sheet)")
        return None
    try:
        tim = TimFile("FIRE", entry.read_bytes())
    except Exception as e:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: fireTex: FIRE.TIM: {e}")
        return None
    if tim.width < 128 or tim.height < 136 or tim.clut_w != 16 \
            or tim.clut_h < 2:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: fireTex: FIRE.TIM is {tim.width}x"
                f"{tim.height} clut {tim.clut_w}x{tim.clut_h} — smaller "
                f"than the addressed 128x136 sheet, fireTex extras omitted")
        return None
    # V45 R1-F1 (the _tim4_parts v48 RIP-2 contract): TimFile does NOT
    # raise on truncated data — it records "CLUT truncated" / "image
    # data truncated" and leaves clut_data/img_data SHORT. The header-only
    # gate above passes, so the 2-row CLUT unpack below raised
    # struct.error (the whole-room-export kill class) and the pixels
    # slice emitted silently-short pixels. None instead.
    if tim.problems:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: fireTex: FIRE.TIM truncated "
                f"({'; '.join(tim.problems)}) — extras omitted")
        return None
    clut_rows = []
    for r in range(min(2, tim.clut_h)):
        row = struct.unpack_from("<16H", tim.clut_data, r * 32)
        clut_rows.append([int(c) & 0xFFFF for c in row])
    return {
        "tim": "FIRE.TIM", "bpp": 4,
        "width": int(tim.width), "height": int(tim.height),
        "pixels": _b64(bytes(tim.img_data[:tim.img_w * 2 * tim.img_h])),
        "clut": clut_rows,
        "vram": {"pixelX": 832, "pixelY": 120, "clutX": 224, "clutY": 8,
                 "note": "NTSC D_800A9094 upload (data.c:114; v overridden "
                         "to 120 by the Fire case, env_effects.c:210)"},
        "tpages": {"flameA": 0x6D, "flameB": 0x6D, "puffEmber": 0x4D,
                   "smoke": 0x0D},
        "clutWords": [0x20E, 0x24E],
        "regions": {
            "puff8": {"u": [0, 7], "v": [0, 7],
                      "clutWords": [0x24E, 0x20E], "tpages": [0x4D, 0x0D],
                      "src": "800CB040 else-branch = state 10 puff (u 0..7, "
                              "v 120..127 through clut 0x24E row 1, tpage "
                              "0x4D ABR-2, color 120,128,128) and 800CB884 "
                              "state 11 smoke (same 8x8 through clut 0x20E "
                              "row 0, tpage 0x0D ABR-0, color 255,"
                              "192-(age>>6),128)"},
            "flameA": {"u": [0, 63], "v": [8, 71], "clutWord": 0x20E,
                       "tpage": 0x6D,
                       "src": "800CB040 field_B < 2 (u0 0,v0 128 .. u3 63,"
                              " v3 191)"},
            "flameB": {"u": [64, 127], "v": [8, 71], "clutWord": 0x20E,
                       "tpage": 0x6D,
                       "src": "800CB040 field_B == 2 (u 64..127, v 128..191)"},
            "flameC": {"u": [64, 127], "v": [72, 135], "clutWord": 0x20E,
                       "tpage": 0x6D,
                       "src": "800CB040 field_B >= 3 (tpage 0x6D u 64..127 "
                              "= sheet 64..127, v 192..255 — the SAME u "
                              "column as flameB one band lower; the u1 "
                              "store's tpage word is 0x006D in both "
                              "branches, fire.c:178-181)"},
            "ember": {"u": [0, 63], "v": [72, 135], "clutWord": 0x24E,
                      "tpage": 0x4D,
                      "src": "800CB884 state 9 (u 0..63, v 192..255, clut "
                             "0x24E, tpage 0x4D)"},
        },
        "src": _FIRE_TEX_SRC,
    }


_GLASS_TEX_SRC = (
    "Map_EffectTexturesLoad env_effects.c:130-135 (case MapIdx_MAP0_S01: "
    "EffectTextureFlag_Glass = 1 << 1 while Savegame_EventFlagGet"
    "(EventFlag_47) is UNSET — the cafe Air Screamer cutscene breaks the "
    "window) + :197-198 (case Glass: Fs_QueueStartReadTim(FILE_TIM_GLASS_"
    "TIM, ..., &D_800A908C)) + Fs_QueuePostLoadTim fs_queue.c:643-678 (the "
    "D_800A908C NTSC upload descriptor data.c:113 = {tPage {0,13}, u=0, "
    "v=0, clutX=224, clutY=0}: pixels -> VRAM page 13 x=832 y=0 (4bpp), "
    "CLUT row -> (224,0)). The draw (sharedFunc_800CD1F8_0_s01, glass.c:"
    "273-280) addresses the sheet through the packed UV/tpage stores of "
    "field_B (u8 = 0x80 + 16*k + r): u0 = (field_B & 3) << 4 -> u "
    "0/16/32/48, v0 = ((field_B << 10) & 0x3000) >> 8 -> v 0/16/32/48, "
    "u1/u3 = u0 + 15, v2/v3 = v0 + 15, clut 0x000E (VRAM (224, 0)) — ONE "
    "row — in the u0 store, tpage 0x002D (page 13, ABR-1 = B + F/2, 4bpp) "
    "in the u1 store: a 4x4 grid of 16x16-texel shard sprites on the "
    "64x64 sheet (cell (col,row) = (r&3, r>>2) of the spawn's random "
    "nibble r, glass.c:134). MAP7_S01 reloads the SAME TIM into the SAME "
    "descriptor for the Nowhere window-break cutscene (map7_s01_2.c:905, "
    "Fs_QueueStartReadTim(FILE_TIM_GLASS_TIM, FS_BUFFER_1, &D_800A908C))."
)


def _room_glass_tex(room_name, resolver, report):
    """W87-G: SH1X.glassTex — the GLASS.TIM effect sheet, VERBATIM (the
    fireTex contract: 4bpp nibble sheet, low nibble = even u, plus the
    addressed CLUT row). Emitted for rooms whose overlay binds the glass
    family: MAP0_S01 (env Effects Glass, the _OVERLAY_ENV_FX row — gated
    !EventFlag_47) and MAP7_S01 (the Nowhere window-break cutscene's own
    GLASS.TIM reload, map7_s01_2.c:905 — env_effects.c has NO MAP7_S01
    row, so those rooms carry no envEffects block; the consumer binds the
    family by SH1X.env.overlay and the sheet override rides here). The
    prim addresses the top-left 64x64 texels (the 4x4 shard grid) and the
    ONE CLUT row (224,0) (clut word 0x000E); the consumer slice takes
    exactly that region of this sheet. A missing GLASS.TIM resolves to
    None (the consumer's documented procedural fallback sheet)."""
    entry = None
    try:
        entry, _rec = resolver.resolve("GLASS", room_name)
    except Exception:
        entry = None
    if entry is None:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: glassTex: GLASS.TIM not resolved — "
                f"glassTex extras omitted (consumer fallback sheet)")
        return None
    try:
        tim = TimFile("GLASS", entry.read_bytes())
    except Exception as e:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: glassTex: GLASS.TIM: {e}")
        return None
    if tim.width < 64 or tim.height < 64 or tim.clut_w != 16 \
            or tim.clut_h < 1:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: glassTex: GLASS.TIM is {tim.width}x"
                f"{tim.height} clut {tim.clut_w}x{tim.clut_h} — smaller "
                f"than the addressed 64x64 sheet, glassTex extras omitted")
        return None
    # V45 R1-F1 (the _tim4_parts v48 RIP-2 contract): TimFile does NOT
    # raise on truncated data — it records "CLUT truncated" / "image
    # data truncated" and leaves clut_data/img_data SHORT. The header-only
    # gate above passes, so the CLUT-row unpack below raised
    # struct.error (the whole-room-export kill class) and — the audit's
    # silent-data-loss half — the pixels slice emitted a SHORT payload for
    # the declared sheet. None instead.
    if tim.problems:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: glassTex: GLASS.TIM truncated "
                f"({'; '.join(tim.problems)}) — extras omitted")
        return None
    # the ONE CLUT row the prim's clut 0x000E addresses ((224,0))
    row = struct.unpack_from("<16H", tim.clut_data, 0)
    return {
        "tim": "GLASS.TIM", "bpp": 4,
        "width": int(tim.width), "height": int(tim.height),
        "pixels": _b64(bytes(tim.img_data[:tim.img_w * 2 * tim.img_h])),
        "clut": [[int(c) & 0xFFFF for c in row]],
        "vram": {"pixelX": 832, "pixelY": 0, "clutX": 224, "clutY": 0,
                 "note": "NTSC D_800A908C upload (data.c:113; v=0/"
                         "clutY=CLUT_BASE set by the Glass case, "
                         "env_effects.c:117-118)"},
        "tpage": 0x2D, "clutWords": [0x00E],
        "regions": {
            "shards": {"u": [0, 63], "v": [0, 63], "grid": [4, 4],
                       "cell": [16, 16],
                       "src": "sharedFunc_800CD1F8_0_s01 glass.c:273-280 "
                              "(u0 = (field_B & 3) << 4, v0 = ((field_B << "
                              "10) & 0x3000) >> 8; the spawn's random "
                              "nibble r = bits 0..3 picks cell (r&3, r>>2), "
                              "glass.c:134)"},
        },
        "src": _GLASS_TEX_SRC,
    }


_ACID_TEX_SRC = (
    "Map_EffectTexturesLoad env_effects.c:160-162 (case MapIdx_MAP4_S05: "
    "EffectTextureFlag_Blood, no event gate) + :220-222 (case Blood: "
    "Fs_QueueStartReadTim(FILE_TIM_BLOOD_TIM, ..., &D_800A908C)) — and "
    "MAP4_S03's OWN npcSpawnEvent func_800DA718 (map4_s03.c:1840-1849) "
    "loads the SAME FILE_TIM_BLOOD_TIM into the SAME D_800A908C when "
    "EventFlag_323 is set and EventFlag_325 is not (the Twinfeeler "
    "fight). Fs_QueuePostLoadTim fs_queue.c:643-678 (D_800A908C data.c:"
    "113 = {tPage {0,13}, u=0, v=0, clutX=224, clutY=0}: pixels -> VRAM "
    "(832,0) 4bpp, the 2-row CLUT block -> (224,0)/(224,1)). The draw "
    "(acid.c:142-156 and :334-364, the packed UV/tpage/clut stores "
    "decoded): TWO stacked POLY_FT4 passes per glob from ONE 128x128 "
    "sheet — pass 1 (dark) u = (i & 1) * 64, v = (i & 2) * 64, 64x64 "
    "texels, clut 0x000E (row (224,0)), tpage 0x002D (page 13, ABR-1 = "
    "B + F/2, 4bpp); pass 2 (bright) the same packet copied, clut 78 "
    "(0x004E, row (224,1)), tpage 77 (0x004D, ABR-2 = B - F) — a 2x2 "
    "grid of 64x64 glob sprites (i & 1 the column, i & 2 the row). The "
    "engine's own blood-splat particles (ParticleType_1, env_effects.c "
    "func_80060044) read the same sheet."
)


def _room_acid_tex(room_name, resolver, report):
    """W87-G: SH1X.acidTex — the acid family's BLOOD.TIM sheet, VERBATIM
    (the fireTex contract). There is NO acid-specific TIM in the game's
    file table; the family draws BLOOD.TIM (the whole 128x128 4bpp sheet
    + the 2 CLUT rows (224,0)/(224,1)), uploaded through D_800A908C by
    the MAP4_S05 Blood env row or MAP4_S03's own Twinfeeler-fight load —
    so the block is emitted for rooms whose overlay is MAP4_S03 or
    MAP4_S05 (the consumer's acidOverlay family set). A missing
    BLOOD.TIM resolves to None (the consumer's documented procedural
    fallback sheet)."""
    entry = None
    try:
        entry, _rec = resolver.resolve("BLOOD", room_name)
    except Exception:
        entry = None
    if entry is None:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: acidTex: BLOOD.TIM not resolved — "
                f"acidTex extras omitted (consumer fallback sheet)")
        return None
    try:
        tim = TimFile("BLOOD", entry.read_bytes())
    except Exception as e:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: acidTex: BLOOD.TIM: {e}")
        return None
    if tim.width < 128 or tim.height < 128 or tim.clut_w != 16 \
            or tim.clut_h < 2:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: acidTex: BLOOD.TIM is {tim.width}x"
                f"{tim.height} clut {tim.clut_w}x{tim.clut_h} — smaller "
                f"than the addressed 128x128 sheet, acidTex extras omitted")
        return None
    # V45 R1-F1 (the _tim4_parts v48 RIP-2 contract): TimFile does NOT
    # raise on truncated data — it records "CLUT truncated" / "image
    # data truncated" and leaves clut_data/img_data SHORT. The header-only
    # gate above passes, so the 2-row CLUT unpack below raised
    # struct.error (the whole-room-export kill class) and the pixels
    # slice emitted silently-short pixels. None instead.
    if tim.problems:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: acidTex: BLOOD.TIM truncated "
                f"({'; '.join(tim.problems)}) — extras omitted")
        return None
    clut_rows = []
    for r in range(2):
        row = struct.unpack_from("<16H", tim.clut_data, r * 32)
        clut_rows.append([int(c) & 0xFFFF for c in row])
    return {
        "tim": "BLOOD.TIM", "bpp": 4,
        "width": int(tim.width), "height": int(tim.height),
        "pixels": _b64(bytes(tim.img_data[:tim.img_w * 2 * tim.img_h])),
        "clut": clut_rows,
        "vram": {"pixelX": 832, "pixelY": 0, "clutX": 224, "clutY": 0,
                 "note": "NTSC D_800A908C upload (data.c:113; the 2-row "
                         "CLUT block occupies (224..239, 0..1))"},
        "tpages": {"pass1Dark": 0x2D, "pass2Bright": 0x4D},
        "clutWords": [0x00E, 0x04E],
        "regions": {
            "globs": {"u": [0, 127], "v": [0, 127], "grid": [2, 2],
                      "cell": [64, 64],
                      "src": "acid.c:142-156/:334-364 (u = (i & 1) * 64, "
                             "v = (i & 2) * 64, 64x64 texels per glob; "
                             "pass 1 clut 0x000E tpage 0x2D, pass 2 clut "
                             "0x004E tpage 0x4D)"},
        },
        "src": _ACID_TEX_SRC,
    }


_SMOKE_TEX_SRC = (
    "The smoke family (src/maps/common/particles/smoke.c, the MAP1_S01 "
    "hand-statue fumes / the MAP6_S04 parasite-cutscene smoke) reads the "
    "BOOT-LOADED common effects sheet: BLD.TIM, loaded ONCE at the Konami "
    "logo (b_konami.c:43 -> Map_EffectTexturesLoad(NO_VALUE) "
    "env_effects.c:125-128: Fs_QueueStartReadTim(FILE_TIM_BLD_TIM, ..., "
    "&D_800A9084)) — D_800A9084 (data.c:112, NTSC) = {tPage {0,11}, u=0, "
    "v=0, clutX=304, clutY=0}: pixels -> VRAM (704,0) 4bpp, the 16-row "
    "CLUT block -> (304..319, 0..15). The draw (sharedFunc_800CBB30_1_"
    "s01, smoke.c:110-114, the packed stores decoded): u0 = 0xE0 (224), "
    "v0 = 160 + 32 * field_B, clut 0x0113 (= 275 -> VRAM (304, 4)) in the "
    "u0 store; u1 = 0xFF (255), tpage 0x2B (= 43: page X base 11 = VRAM "
    "x 704, ABR-1 = B + F/2, 4bpp) in the u1 store; u2 = 224, v2 = 191 + "
    "32 * field_B — THREE 32x32 puff sprites stacked at BLD sheet texels "
    "u 224..255, v 160..255 (sprite = field_B = Rng_Rand16() % 3, "
    "smoke.c:71). MAP1_S01 / MAP6_S04 have NO Map_EffectTexturesLoad row "
    "(env_effects.c:123-169) — nothing reloads at map load, the boot-time "
    "BLD.TIM upload is what the smoke reads."
)


def _room_smoke_tex(room_name, resolver, report):
    """W87-G: SH1X.smokeTex — the smoke family's BLD.TIM REGION (not the
    whole 256x256 sheet): the 32x96 strip the prim addresses — BLD
    sheet-local texels u 224..255 (VRAM x 928..959 on tpage 11), v
    160..255, plus the ONE CLUT row (304,4) (clut word 0x0113 = row 4 of
    the BLD CLUT block). Emitted for rooms whose overlay binds the smoke
    family (MAP1_S01 / MAP6_S04 — the consumer's smokeOverlay set). A
    missing BLD.TIM resolves to None (the consumer's documented
    procedural fallback sheet)."""
    entry = None
    try:
        entry, _rec = resolver.resolve("BLD", room_name)
    except Exception:
        entry = None
    if entry is None:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: smokeTex: BLD.TIM not resolved — "
                f"smokeTex extras omitted (consumer fallback sheet)")
        return None
    try:
        tim = TimFile("BLD", entry.read_bytes())
    except Exception as e:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: smokeTex: BLD.TIM: {e}")
        return None
    # the addressed region: u 224..255, v 160..255 of the BLD sheet (the
    # prim's u0/v0 base 224/160 + the 3 stacked 32x32 sprites, smoke.c:
    # 110-114); the sheet must cover it.
    if tim.width < 256 or tim.height < 256 or tim.clut_w != 16 \
            or tim.clut_h < 5:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: smokeTex: BLD.TIM is {tim.width}x"
                f"{tim.height} clut {tim.clut_w}x{tim.clut_h} — does not "
                f"cover the addressed u 224..255 v 160..255 region, "
                f"smokeTex extras omitted")
        return None
    # V45 R1-F1 (the _tim4_parts v48 RIP-2 contract): TimFile does NOT
    # raise on truncated data — it records "CLUT truncated" / "image
    # data truncated" and leaves clut_data/img_data SHORT. The header-only
    # gate above passes, so the row-4 CLUT unpack below raised
    # struct.error (the whole-room-export kill class) and the region
    # slice emitted silently-short pixels. None instead.
    if tim.problems:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: smokeTex: BLD.TIM truncated "
                f"({'; '.join(tim.problems)}) — extras omitted")
        return None
    row_w = tim.img_w * 2                  # bytes per sheet row (4bpp)
    reg = bytearray()
    for v in range(160, 256):
        reg += tim.img_data[v * row_w + 112:v * row_w + 128]  # u 224..255
    # the ONE CLUT row the prim's clut 0x0113 addresses ((304,4) = row 4)
    crow = struct.unpack_from("<16H", tim.clut_data, 4 * 32)
    return {
        "tim": "BLD.TIM", "bpp": 4,
        "width": 32, "height": 96,
        "pixels": _b64(bytes(reg)),
        "clut": [[int(c) & 0xFFFF for c in crow]],
        "vram": {"regionX": 928, "regionY": 160, "sheetX": 704,
                 "sheetY": 0, "clutX": 304, "clutY": 4,
                 "note": "the BLD.TIM boot upload via D_800A9084 "
                         "(b_konami.c:43 -> env_effects.c:125-128): sheet "
                         "-> VRAM (704,0) tpage 11, CLUT block -> "
                         "(304..319, 0..15); the puff strip the prim "
                         "addresses is sheet texels (224,160)..(255,255) = "
                         "VRAM (928,160)..(959,255)"},
        "tpage": 0x2B, "clutWords": [0x113],
        "regions": {
            "puffs": {"u": [0, 31], "v": [0, 95], "sprites": 3,
                       "cell": [32, 32],
                       "src": "sharedFunc_800CBB30_1_s01 smoke.c:110-114 "
                              "(u0 224, v0 160 + 32 * field_B, u1 255; "
                              "sprite = field_B = Rng_Rand16() % 3, "
                              "smoke.c:71)"},
        },
        "src": _SMOKE_TEX_SRC,
    }


_UFO_TEX_SRC = (
    "ufo.c:10-11 (\"UFO effect included in M1S03, M4S05, M5S01, M6S01 and "
    "M6S02, drawn during the Channeling Stone cutscenes. Draws the "
    "`ENBAN.TIM` sprite (loaded by the map event code)\") + the five "
    "cutscene loads (map1_s03.c:1479 / map4_s05.c:360 / map5_s01.c:830 / "
    "map6_s01_2.c:725 / map6_s02_2.c:423, Fs_QueueStartReadTim(FILE_TIM_"
    "ENBAN_TIM) into each map's own s_FsImageDesc .data) + the draw's own "
    "constants (ufo.c:145-148), decoded bit-exact through dumpTPage's own "
    "field split (libgpu.h:266-270: bits 7-8 TP, bits 5-6 ABR, bit 4 the "
    "y page, bits 0-3 the x page): the tpage word 44 = 0b0101100 = 4bpp "
    "page 12 (VRAM x 768, y 0) with ABR-1 = B + F additive, the prim UVs "
    "u 128..255 (page-local) and v polyV..polyV+63 (polyV = "
    "(Rng_GenerateUInt(0,1) == 0) << 6, the sheet's TWO stacked 128x64 "
    "frames), the clut getClut(768, 128) = the ONE 16-entry row at VRAM "
    "(768,128). The page-local u 128..255 + Fs_QueuePostLoadTim's own x = "
    "u + ((tPage[1] & 0xF) << 6) (fs_queue.c:657) and y = v + ((tPage[1] "
    "<< 4) & 0x100) (fs_queue.c:660) put the 128-TEXEL-wide sheet at VRAM "
    "(896, 0): the D_* descriptor is the inferred {tPage {0,12}, u=128, "
    "v=0, clutX=768, clutY=128} (the descriptors themselves are binary "
    "overlay .data; u=128 is the only u whose upload covers the prim's "
    "u 128..255 window exactly). ENBAN.TIM is the disc file TIM/ENBAN.TIM: "
    "4bpp, 128x128 texels, ONE 16-entry CLUT row — a grayscale ramp (entry "
    "0 = 0x0000 the hole; entries 1..15 carry the STP bit 15, so every "
    "drawn texel blends through the prim's RECT_BLEND)."
)


def _room_ufo_tex(room_name, resolver, report):
    """W149: SH1X.ufoTex — the UFO family's ENBAN.TIM sheet, VERBATIM (the
    fireTex contract: the 4bpp nibble sheet, low nibble = even u, plus the
    ONE CLUT row). Emitted for rooms whose SH1X.env.overlay binds one of
    the five Channeling-Stone overlays MAP1_S03 / MAP4_S05 / MAP5_S01 /
    MAP6_S01 / MAP6_S02 (the consumer's own ufoOverlay binding — the
    acidTex/smokeTex overlay gate law). A missing ENBAN.TIM resolves to
    None (the consumer's compiled-in ufo_tim_data.h default — the same
    bytes when the header was generated from the authentic TIM)."""
    entry = None
    try:
        entry, _rec = resolver.resolve("ENBAN", room_name)
    except Exception:
        entry = None
    if entry is None:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: ufoTex: ENBAN.TIM not resolved — "
                f"ufoTex extras omitted (consumer fallback sheet)")
        return None
    try:
        tim = TimFile("ENBAN", entry.read_bytes())
    except Exception as e:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: ufoTex: ENBAN.TIM: {e}")
        return None
    # the addressed region is the WHOLE sheet: u 0..127 (the prim's page-12
    # u 128..255 minus the sheet base), v 0..127 (the two stacked frames)
    if tim.width < 128 or tim.height < 128 or tim.clut_w != 16 \
            or tim.clut_h < 1:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: ufoTex: ENBAN.TIM is {tim.width}x"
                f"{tim.height} clut {tim.clut_w}x{tim.clut_h} — smaller "
                f"than the addressed 128x128 sheet, ufoTex extras omitted")
        return None
    # V45 R1-F1 (the _tim4_parts v48 RIP-2 contract): a truncated TIM
    # records its problems and leaves the data SHORT — reject instead of
    # crashing the room export (the fireTex class).
    if tim.problems:
        if report is not None:
            report.setdefault("problems", []).append(
                f"{room_name}: ufoTex: ENBAN.TIM truncated "
                f"({'; '.join(tim.problems)}) — extras omitted")
        return None
    clut_rows = []
    for r in range(min(1, tim.clut_h)):
        row = struct.unpack_from("<16H", tim.clut_data, r * 32)
        clut_rows.append([int(c) & 0xFFFF for c in row])
    return {
        "tim": "ENBAN.TIM", "bpp": 4,
        "width": int(tim.width), "height": int(tim.height),
        "pixels": _b64(bytes(tim.img_data[:tim.img_w * 2 * tim.img_h])),
        "clut": clut_rows,
        "vram": {"pixelX": 896, "pixelY": 0, "clutX": 768, "clutY": 128,
                 "note": "the per-map s_FsImageDesc upload (binary overlay "
                         ".data, inferred from the draw's UVs — ufo.c:145-"
                         "148): pixels at VRAM (896,0) page 12 (the prim's "
                         "page-local u 128..255 = the sheet's u 0..127; "
                         "fs_queue.c:657 x = 128 + 768), CLUT row at "
                         "(768,128)"},
        "tpage": 44, "clutWords": [0x2030],
        "regions": {
            "frames": {"u": [0, 127], "v": [0, 127], "frames": 2,
                       "cell": [128, 64],
                       "src": "ufo.c:112-117 (polyV = (Rng_GenerateUInt(0,1)"
                              " == 0) << 6 — the 0/64 row pair) + :146-148 "
                              "(u0 128, u1 255, v polyV..polyV+63 through "
                              "clut (768,128), tpage 44)"},
        },
        "src": _UFO_TEX_SRC,
    }


# ================== W95: the ambient audio stack (SH1X.audio) ==================
#
# The verbatim SH1 sound chain (silent-hill-decomp citations):
#   room -> overlay header.c .ambienceIdx (map.h:441)
#        -> g_AmbienceTaskLoad[40] (song_control.c:38-44)
#        -> SD_Call(task 162..204) -> Sd_VabLoad: g_AudioData[task-160]
#          (sd_call.c:1296, sd_dat.c:24) -> the per-map AMBIENT VAB loaded
#          into SPU VAB id 2 + the per-map reverb depth
#          g_Sd_ReverbDepths[task-170] (sd_call.c:1314-1321).
#   The load starts NO playback: map overlay code plays the ambience as
#   looping positional SFX (Sd_SfxPlay/Sfx_WithFlagsPlay, sfxId - 1280 ->
#   g_Vab_InfoTable[row] -> SdVoKeyOn plays every tone of the program
#   whose key range covers the note, smf_snd.c:1217-1295), started on
#   chunk entry and STOPPED explicitly on leaving (e.g. the hospital
#   basement elevator hum, map3_s03.c:1160-1163).
#   The per-room BED sets are the W95-R5 derivation (tools/
#   audio_bed_table.json, generated by tools/gen_audio_table.py — every
#   row carries its verbatim guard + file:line citations).
#
# The emitted audio is a LOSSLESS decode of what the SPU plays: VAG ADPCM
# -> PCM16 mono WAV (the swanstation SPU::Voice::DecodeBlock port,
# spu.cpp:1211-1250) at the SPU playback rate 44100*pitch/0x1000
# (Note2Pitch smf_io.c:27-57), with the SPU loop points as both a RIFF
# smpl chunk and plain JSON frame indices.

_AUDIO_TABLE = None
_CUTSCENE_TABLE = None


def _audio_table():
    """tools/audio_bed_table.json (gen_audio_table.py output). Unreadable
    table -> no SH1X.audio emission (the graceful no-op contract, the
    room_env_table precedent)."""
    global _AUDIO_TABLE
    if _AUDIO_TABLE is None:
        import os as _os
        p = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),
                          "audio_bed_table.json")
        try:
            _AUDIO_TABLE = json.load(open(p))
        except Exception as _e:
            _AUDIO_TABLE = {}
            log.warning("audio_bed_table.json: %s unreadable (%s) — "
                        "SH1X.audio will NOT be emitted (re-run "
                        "tools/gen_audio_table.py)", p, _e)
    return _AUDIO_TABLE


# swanstation src/core/spu.cpp:1221-1222 (the SPU ADPCM predictor taps)
_VADPCM_FILTER_POS = (0, 60, 115, 98, 122)
_VADPCM_FILTER_NEG = (0, 0, -52, -55, -60)


def _vadpcm_decode_block(blk, s1, s2):
    """SPU::Voice::DecodeBlock (swanstation spu.cpp:1211-1250) verbatim
    port: 16-byte block -> 28 samples. shift>12 acts as 9, filter clamps
    to 4 (spu.h:191-197); nibbles LOW first (spu.h:199)."""
    shift = blk[0] & 0x0F
    fidx = (blk[0] >> 4) & 0x07
    if shift > 12:
        shift = 9
    if fidx > 4:
        fidx = 4
    fp = _VADPCM_FILTER_POS[fidx]
    fn = _VADPCM_FILTER_NEG[fidx]
    out = []
    for i in range(14):
        b = blk[2 + i]
        for nib in (b & 0x0F, b >> 4):
            sample = (nib << 12 if nib < 8 else (nib << 12) - 0x10000) >> shift
            sample = (sample + ((s1 * fp) >> 6) + ((s2 * fn) >> 6)) & 0xFFFFFFFF
            if sample & 0x80000000:
                sample -= 0x100000000
            if sample < -32768:
                sample = -32768
            elif sample > 32767:
                sample = 32767
            out.append(sample)
            s2 = s1
            s1 = sample
    return out, s1, s2


class _VabBank:
    """One parsed ambient VAB (the SH1 layout, derived from the driver:
    vh = 0xA20 + ps*0x200 — VabHdr 32 B (libsnd.h:79-95) + ProgAtr[128]
    0x800 B + VagAtr[16*ps] 0x200*ps B + u16 vag_size[256]; programs are
    indexed "compacted" (the count of ProgAtr.tones != 0 before them,
    smf_snd.c:1240-46). Cached by content sha1 (34 distinct VABs -> 34
    parses for 493 rooms)."""

    def __init__(self, name, data):
        self.name = name
        self.data = data
        if data[:4] != b"pVAB" and data[:4] != bytes(
                (0x70, 0x42, 0x41, 0x56)):
            raise ValueError(f"{name}: not a VAB (magic {data[:4]!r})")
        # VabHdr (libsnd.h:79-95, 32 B): form 'VABp', ver 7, id, fshift,
        # reserved0, ps, ts, vs, mvol, pan, attr, reserved, ...
        self.form, self.ver, self.vabid = struct.unpack_from("<IIl", data, 0)
        # VabHdr.ps @0x12 counts the programs with tones != 0 (the
        # "compacted" program indexing, smf_snd.c:1240-46); the on-disk
        # VagAtr array is 16*ps entries.
        self.ps = struct.unpack_from("<H", data, 0x12)[0]
        self.ts = struct.unpack_from("<H", data, 0x14)[0]
        self.vs = struct.unpack_from("<H", data, 0x16)[0]
        (self.mvol, self.pan, self.attr1, self.attr2) = \
            struct.unpack_from("<BBBB", data, 0x18)
        self.fsize = struct.unpack_from("<I", data, 0x0C)[0]
        self.body_off = 0xA20 + self.ps * 0x200          # smf_snd.c:558
        self.size_tab = struct.unpack_from("<256H", data,
                                           0x820 + self.ps * 0x200)
        # ProgAtr[128] @0x20 (tones, mvol, mpan, mode, prior)
        self.progs = []
        for i in range(128):
            tones, mvol, mpan, mode, prior = struct.unpack_from(
                "<BBBBB", data, 0x20 + i * 16)[:5]
            self.progs.append({"tones": tones, "mvol": mvol, "mpan": mpan,
                               "mode": mode, "prior": prior})
        # VagAtr[16*ps] @0x820 (psyq/libsnd.h:137, 32 B each): prior u8 @0,
        # mode @1, vol @2, pan @3, center @4, shift @5, min @6, max @7,
        # vib/por/pb @8..15, adsr1 u16 @16, adsr2 @18, prog u16 @20
        # (the compacted program index), vag u16 @22, reserved @24-31.
        self.vagatrs = []
        for i in range(16 * self.ps):
            o = 0x820 + i * 32
            (prior, mode, vol, pan, center, shift, mn, mx) = \
                struct.unpack_from("<8B", data, o + 0)
            adsr1, adsr2, prog_a, vag = struct.unpack_from(
                "<HHHH", data, o + 16)
            self.vagatrs.append({
                "progA": prog_a, "tone": i % 16, "vag": vag, "vol": vol,
                "pan": pan, "center": center, "shift": shift,
                "min": mn, "max": mx, "mode": mode,
                "adsr1": adsr1, "adsr2": adsr2,
            })
        # verify the size table closes the file exactly (smf_snd.c:1428-33)
        body = sum(self.size_tab[1:self.vs + 1]) * 8
        if body != self.fsize - self.body_off:
            raise ValueError(
                f"{name}: VAG body {body} != fsize {self.fsize} - vh "
                f"{self.body_off} (corrupt VAB?)")

    def compact_prog(self, prog):
        """Map a raw program index to the compacted VagAtr index (the
        count of programs with tones != 0 before it, smf_snd.c:1240-46)."""
        n = 0
        for i in range(prog):
            if self.progs[i]["tones"] != 0:
                n += 1
        return n

    def tones_for_note(self, prog, note):
        """SdVoKeyOn's selection law (smf_snd.c:1250-1257): every tone of
        the program whose key range (VagAtr.min..max) covers the note."""
        cp = self.compact_prog(prog)
        return [a for a in self.vagatrs
                if a["progA"] == cp and a["vag"] != 0
                and a["min"] <= note <= a["max"]]

    def decode_vag(self, vag_no):
        """Decode VAG #vag_no (1-based) to PCM16 samples + the SPU loop
        points as sample frames. Returns (samples, loop_start_frame,
        loop_end_frame, sustain) — sustain is True only for a loop_end |
        loop_repeat block (flags 0x03, swanstation spu.cpp:1421-1428;
        flags 0x01 alone is a one-shot end -> ADSR release)."""
        if not (1 <= vag_no <= 255):
            raise ValueError(f"vag #{vag_no} out of range")
        off = self.body_off + 8 * sum(self.size_tab[0:vag_no])
        size = 8 * self.size_tab[vag_no]
        samples = []
        ls = le = None
        le_flags = 0
        s1 = s2 = 0
        for bi in range(size // 16):
            blk = self.data[off + bi * 16: off + bi * 16 + 16]
            f = blk[1]
            if f & 0x04:
                ls = bi          # loop_start: repeat address (incl. block)
            if f & 0x01:
                le = bi           # loop_end: jump after this block
                le_flags = f
            sm, s1, s2 = _vadpcm_decode_block(blk, s1, s2)
            samples.extend(sm)
        loop_start = 28 * ls if ls is not None else None
        loop_end = 28 * (le + 1) if le is not None else None
        sustain = bool(le_flags & 0x02)
        return samples, loop_start, loop_end, sustain

    def vag_bytes(self, vag_no):
        """The RAW byte-exact VAG #vag_no payload — the 4-bit SPU-ADPCM
        blocks exactly as they ride on the disc's VB half of the .VAB
        (the address law is key_on's own, smf_io.c:1057-1062: VAG
        address = sum(size_tab[0..vag)) * 8). W101: the ambient bed's
        twin of the bgm.vags payload law — the "closest to the original"
        archival form (byte-exact game data, zero re-encode), riding
        BESIDE the lossless PCM16 WAV decode the players consume."""
        if not (1 <= vag_no <= 255):
            raise ValueError(f"vag #{vag_no} out of range")
        off = self.body_off + 8 * sum(self.size_tab[0:vag_no])
        size = 8 * self.size_tab[vag_no]
        return self.data[off:off + size]


def _snd_index(resolver):
    """All .VAB files under the search roots (the rip's SND dir rides the
    roots — see main()'s rip-root auto-detection). Cached on the resolver
    (the _leaf_texture_cache precedent)."""
    idx = getattr(resolver, "_snd_index", None)
    if idx is not None:
        return idx
    idx = {}
    excl = getattr(resolver, "_audio_excludes", ())
    for root in resolver.roots:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames
                           if os.path.join(dirpath, d) not in excl]
            if os.path.abspath(dirpath) in excl:
                dirnames[:] = []
                continue
            for fn in filenames:
                if fn.upper().endswith(".VAB"):
                    name = fn[:-4].upper()
                    p = os.path.join(dirpath, fn)
                    if name in idx and idx[name] != p:
                        # duplicate name in several roots: keep the first,
                        # deterministically (the roots' order), and note it
                        continue
                    idx.setdefault(name, p)
    resolver._snd_index = idx
    return idx


def _vab_for(resolver, name):
    """Parse (and cache by sha1) the named VAB. Returns _VabBank | None."""
    if not name:
        return None
    cache = getattr(resolver, "_vab_cache", None)
    if cache is None:
        cache = {}
        resolver._vab_cache = cache
    stem = name.upper()
    if stem.endswith(".VAB"):
        stem = stem[:-4]
    path = _snd_index(resolver).get(stem)
    if path is None:
        return None
    import hashlib as _hl
    data = open(path, "rb").read()
    sha = _hl.sha1(data).hexdigest()
    if sha not in cache:
        cache[sha] = _VabBank(name, data[:struct.unpack_from("<I", data, 12)[0]])
        cache[sha].sha256 = _hl.sha256(data).hexdigest()
        cache[sha].path = path
    return cache[sha]


def _note2_pitch(note, cent, sample_note, sample_cent, tbl):
    """Note2Pitch verbatim (smf_io.c:27-57)."""
    total_cent = cent + sample_cent
    pitch_steps = (total_cent + 127) if total_cent < 0 else total_cent
    pitch_steps = pitch_steps >> 7
    final_note = note + pitch_steps
    cent_offset = total_cent - (pitch_steps << 7)
    note_diff = final_note - sample_note
    if note_diff >= 0:
        return tbl[note_diff % 12][cent_offset] << (note_diff // 12)
    abs_diff = -note_diff
    return tbl[(12 - (abs_diff % 12)) % 12][cent_offset] >> ((abs_diff + 11) // 12)


def _vag_wav_bytes(samples, rate, loop_start, loop_end):
    """RIFF PCM16 mono WAV + the smpl forward-loop chunk (the SPU loop
    points in frames: dwStart inclusive, dwEnd exclusive)."""
    pcm = struct.pack("<%dh" % len(samples), *samples)
    fmt = struct.pack("<4sIHHIIHH", b"fmt ", 16, 1, 1, rate, rate * 2, 2, 16)
    chunks = [fmt, struct.pack("<4sI", b"data", len(pcm)) + pcm]
    if loop_start is not None:
        smpl = struct.pack("<7I", 0, 0, 0, 60, 0, 0, 0)
        smpl += struct.pack("<2I", 1, 0)
        smpl += struct.pack("<6I", 0, 0, loop_start, loop_end, 0, 0)
        chunks.append(struct.pack("<4sI", b"smpl", len(smpl)) + smpl)
    body = b"".join(chunks)
    return struct.pack("<4sI4s", b"RIFF", 4 + len(body), b"WAVE") + body


def _audio_boot_play(classification, condition):
    """The fresh-boot play verdict for a bed row (a pure function of the
    raw classification + condition, the build_sh1x "decoded fields are
    pure functions of the raws" contract).

    The savegame event flags are a cleared bitfield on a fresh boot
    (g_SavegamePtr->eventFlags[52], savegame.h:57/:148-150 — a flag reads
    false until Savegame_EventFlagSet). Therefore:
      - no condition (BED-CHUNK / BED-UNCONDITIONAL / BED-POSITIONAL):
        plays at boot.
      - a NEGATED flag ("!Savegame_EventFlagGet(EventFlag_N)" or
        "!EventFlag_N"): true while cleared -> plays at fresh boot (the
        THRF905 wheelchair creak plays from the start until
        CutsceneAlleyNightmare completes).
      - a POSITIVE flag requirement: cleared at boot -> data-only.
      - weather beds (the classification/condition mentions weather):
        weatherDependent — players evaluate against the runtime (boot)
        weather, the same derivation as env.particleCompile.
      - runtime-motion conditions (the APU0002 carousel squeak plays
        only while the carousel rotates): the carousel stands still at
        boot -> data-only.
    """
    cls = (classification or "").lower()
    cond = (condition or "").strip()
    if "weather" in cls or "weather" in cond.lower():
        return True, True
    if not cond:
        return True, False
    if cond.startswith("!"):
        return True, False
    low = cond.lower()
    if low.startswith("carousel") or "rotating" in low:
        return False, False
    if low.startswith(("savegame_eventflagget", "eventflag")):
        return False, False
    # unknown condition: the conservative data-only default
    return False, False


def _audio_voices(bank, tbl, rows, room_name, report):
    """Attach the decoded SPU voices (PCM16 WAV b64 + the verbatim play
    parameters) to each bed/event row. Mutates and returns the rows."""
    for b in rows:
        row = {
            "sfx": b.get("sfx"), "sfxId": b.get("sfxId"),
            "tone": b.get("tone"), "prog": b.get("prog"),
            "note": b.get("note"), "volumeMin": b.get("volumeMin"),
            "type": b.get("type"),
            "classification": b.get("classification"),
            "condition": b.get("condition"), "guard": b.get("guard"),
            "pos": b.get("pos"), "volume": b.get("volume"),
            "loopEvidence": b.get("loopEvidence"),
            "citations": b.get("citations") or b.get("cites") or [],
        }
        row["bootPlay"], row["weatherDependent"] = _audio_boot_play(
            b.get("classification"), b.get("condition"))
        # V51 B-F1: carry the row's OWN timeline. The table rows
        # (gen_cutscene_audio.py:181-183) carry at/stopAt/repeat +
        # bootPlay=(at==0); the old rebuild DROPPED them and re-derived
        # bootPlay — every cutscene SFX fired at ARM (measured: at in
        # 0/79 rows, bootPlay=true 79/79; 59 rows in 25/47 cutscenes
        # mistimed; 9 stopAt rows never stopped).
        if "bootPlay" in b:
            row["bootPlay"] = bool(b["bootPlay"])
        if "weatherDependent" in b:
            row["weatherDependent"] = bool(b["weatherDependent"])
        for _k in ("at", "stopAt", "repeat"):
            if b.get(_k) is not None:
                row[_k] = b[_k]
        try:
            atrs = bank.tones_for_note(b["prog"], b["note"])
            if not atrs:
                # the pinned-tone path (Sd_SfxWithPitchPlay pins
                # toneIdx = audioVabIdx, sd_call.c:594-651) as a fallback
                cp = bank.compact_prog(b["prog"])
                atrs = [a for a in bank.vagatrs
                        if a["progA"] == cp and a["tone"] == b["tone"]
                        and a["vag"] != 0]
            waves = []
            for atr in atrs:
                samples, ls, le, sustain = bank.decode_vag(atr["vag"])
                pitch = _note2_pitch(b["note"], 0, atr["center"],
                                     atr["shift"], tbl)
                rate = (44100 * pitch + 0x800) // 0x1000
                wav = _vag_wav_bytes(samples, rate, ls if sustain else None,
                                     le if sustain else None)
                # W101: the raw byte-exact 4-bit SPU-ADPCM payload rides
                # beside the WAV — the SAME law the KDT BGM's vags table
                # established in W99-G1 (kdt_bgm.py render_events): the
                # ambient bed is PS1 data first, "modern enough to play"
                # second. The wav stays the players' playback payload (all
                # four consumers parse it — src/sh1_audio.c wav_parse, the
                # camtrack WebAudio decodeAudioData, the wallpaper JNI
                # per-voice AudioTrack path); vagBytes is the archival +
                # re-decode form (a player that wants the SPU-exact walk
                # decodes it with the same DuckStation
                # SPU::Voice::DecodeBlock law the wav was decoded with).
                raw = bank.vag_bytes(atr["vag"])
                waves.append({
                    "vag": atr["vag"], "tone": atr["tone"],
                    "center": atr["center"], "shift": atr["shift"],
                    "keyRange": [atr["min"], atr["max"]],
                    "toneVol": atr["vol"], "pan": atr["pan"],
                    "mode": atr["mode"],
                    "adsr": [atr["adsr1"], atr["adsr2"]],
                    "pitch": pitch, "sampleRate": rate,
                    "rateLaw": "44100*pitch/0x1000",
                    # the SFX voice volume law (SdUtKeyOnV,
                    # smf_snd.c:1480-1498): m = (VabHdr.mvol *
                    # ProgAtr[raw prog].mvol * VagAtr.vol) >> 7, then the
                    # pan law at pan 64 (centered) keeps m, and
                    # l = ((m * VabHdr.mvol) >> 7 * 127) >> 7 — mvol
                    # enters twice (the decomp's own quirk). The hint is
                    # that SPU register value / 0x3FFF (full scale).
                    "gain": round(((((bank.mvol *
                                     bank.progs[b["prog"]]["mvol"] *
                                     atr["vol"]) >> 7) * bank.mvol >> 7)
                                   * 127 >> 7) / 16383.0, 5),
                    "frames": len(samples),
                    "loop": {"start": ls, "end": le, "sustain": sustain},
                    "wav": _b64(wav),
                    "vagBytes": _b64(raw),
                    "vagBytesSize": len(raw),
                    "vagBytesLaw": ("raw 4-bit SPU-ADPCM blocks, base64 — "
                                    "the byte-exact game payload (the "
                                    "bgm.vags W99-G1 law); decode law: "
                                    "DuckStation SPU::Voice::DecodeBlock "
                                    "(16 B block = 28 samples, the block "
                                    "flags carry the SPU loop points)"),
                })
            row["voices"] = waves
            if not waves and report is not None:
                report.setdefault("problems", []).append(
                    f"{room_name}: audio: sfxId {b['sfxId']} (prog "
                    f"{b['prog']} note {b['note']}) matched no VagAtr "
                    f"in {bank.name}")
        except Exception as e:
            row["voices"] = []
            if report is not None:
                report.setdefault("problems", []).append(
                    f"{room_name}: audio: sfxId {b.get('sfxId')}: {e}")
        b.clear()
        b.update(row)
    return rows


def _vag_loop_scan(data, off, size):
    """W183-AUD1: the SPU loop points of one raw VAG — the flag-byte walk
    of the ADPCM blocks (decode_vag's own scan, :3317-3327, WITHOUT the
    sample decode): block flag 0x04 = the loop_start repeat address,
    0x01 = the loop_end jump, 0x02 = sustain (the swanstation spu.cpp
    :1421-1428 law the bed voices' loop field carries)."""
    ls = le = None
    le_flags = 0
    for bi in range(size // 16):
        f = data[off + bi * 16 + 1]
        if f & 0x04:
            ls = bi            # loop_start: repeat address (incl. block)
        if f & 0x01:
            le = bi            # loop_end: jump after this block
            le_flags = f
    return (28 * ls if ls is not None else None,
            28 * (le + 1) if le is not None else None,
            bool(le_flags & 0x02))


def _ambient_programs(bank):
    """W183-AUD1: the room's ambienceIdx VAB program table + its samples.

    Derives (cached ON the bank object — the _vab_for sha cache means 34
    distinct VABs -> 34 derivations for 493 rooms) the two tables the
    per-room ambient embed carries:
      programs[] — the PROGRAM TABLE: every ProgAtr row with tones != 0
        (the "compacted" set, smf_snd.c:1240-46) with its own RAW program
        index (the sfx dispatch's vabProgIdx & 0xFF, sd_call.c:423-424)
        beside the compacted one, the ProgAtr fields verbatim, and its
        tone rows — the VagAtr fields in the bed voices' OWN form (vag,
        tone, center, shift, keyRange, toneVol, pan, mode, adsr);
      vags[] — the SAMPLES: every VAG of the bank emitted ONCE (the
        bgm.vags dedupe law, W99-G1) as the byte-exact raw 4-bit
        SPU-ADPCM payload (base64) + the frame count + the SPU loop
        points (the flag-byte walk above) — the "closest to the original
        ps1 format" payload, the SAME law the bed voices' vagBytes and
        the bgm.vags table established.
    """
    cached = getattr(bank, "ambient_tables", None)
    if cached is not None:
        return cached
    programs = []
    for i, p in enumerate(bank.progs):
        if p["tones"] == 0:
            continue          # the compacted law: no tones, no VagAtr rows
        cp = bank.compact_prog(i)
        tones = [a for a in bank.vagatrs
                if a["progA"] == cp and a["vag"] != 0]
        programs.append({
            "prog": i, "compact": cp,
            "tones": p["tones"], "mvol": p["mvol"], "mpan": p["mpan"],
            "mode": p["mode"], "prior": p["prior"],
            "toneRows": [{
                "tone": a["tone"], "vag": a["vag"],
                "center": a["center"], "shift": a["shift"],
                "keyRange": [a["min"], a["max"]],
                "toneVol": a["vol"], "pan": a["pan"], "mode": a["mode"],
                "adsr": [a["adsr1"], a["adsr2"]],
            } for a in tones],
        })
    vags = []
    for vag_no in range(1, bank.vs + 1):
        size = 8 * bank.size_tab[vag_no]
        if size <= 0:
            continue          # an unused slot: no sample on the disc
        off = bank.body_off + 8 * sum(bank.size_tab[0:vag_no])
        ls, le, sustain = _vag_loop_scan(bank.data, off, size)
        vags.append({
            "vag": vag_no,
            "bytes": _b64(bank.data[off:off + size]),
            "size": size,
            "frames": 28 * (size // 16),
            "loop": {"start": ls, "end": le, "sustain": sustain},
        })
    bank.ambient_tables = (programs, vags)
    return bank.ambient_tables


def _ambient_embed(bank, rec, ov, room_name, report, note=None):
    """SH1X.audio.ambient — W183-AUD1: the per-room ambient program embed.

    The owner's law ("During the ipd conversion, the ambient audio (if
    any) corresponding to the room should be extracted too... stored in
    a format that is as close to the original ps1 format as possible"):
    for EVERY room with an ambience chain (.ambienceIdx -> task -> the
    per-map ambient VAB — all 493 rooms carry one), the emission now
    carries the room's OWN ambience as the structured, near-PS1 form:
    the program table (ProgAtr + the VagAtr tone rows) + the per-VAG raw
    sample rows. This is the SAME form the W106-era bed stack
    established (the bed voices' VagAtr fields + the bgm.vags
    byte-exact raw ADPCM dedupe table) — NO new payload format: the
    raw ADPCM bytes are the disc's own 4-bit SPU-ADPCM blocks, and the
    program table is the VAB's own ProgAtr/VagAtr law re-expressed as
    rows (the same fields the bed voices carry, so a player that parses
    a bed voice parses a tone row).

    Relationship to the older payloads (the duplication is the
    established self-containment law — the bed voices' vagBytes ride
    beside the whole-bank vabBytes the same way):
      * audio.vab.vabBytes (W118) stays the whole-file archival form;
      * audio.bed[] stays the PLAYED ambience (the rooms where the map
        code Sd_SfxPlay's a looping source — the WAV decode rides
        there, the players' playback payload);
      * audio.ambient is the per-PROGRAM addressable form — a player
        that wants the room's ambience by program (any sfxId of the
        map: sfxId-1280 -> g_Vab_InfoTable -> prog -> these rows)
        needs no VAB parser to find the program, its tone rows, or the
        sample bytes.
    """
    out = {
        "schema": "w183-ambient-1",
        "src": {
            "overlay": rec["overlay"],
            "ambienceIdx": ov.get("ambienceIdx"),
            "task": ov.get("task"),
            "vab": ov.get("vab"),
            "reverbDepth": ov.get("reverbDepth"),
            "chain": ("header.c .ambienceIdx (map.h:441) -> "
                      "g_AmbienceTaskLoad[40] (song_control.c:38-44) -> "
                      "SD task 170..204 -> g_AudioData[task-160] "
                      "(sd_call.c:1296) -> the per-map ambient VAB (SPU "
                      "VAB id 2); the playback: Sd_SfxPlay(sfxId) -> "
                      "g_Vab_InfoTable[sfxId-1280] (sd_dat.c:815, "
                      "vabProgIdx = (type<<8)|prog, sd_call.c:423-424) "
                      "-> SdVoKeyOn(prog & 0x7F, note*0x100) "
                      "(smf_snd.c:1217-1295): the compacted program "
                      "table + every tone whose key range covers the "
                      "note"),
        },
        "programs": [],
        "vags": [],
        "law": ("the room's OWN ambienceIdx VAB as the near-PS1 form: "
                "programs[] = the VAB's ProgAtr/VagAtr table as rows "
                "(raw prog idx = the sfx dispatch's vabProgIdx & 0xFF, "
                "compact = the smf_snd.c:1240-46 compacted index; "
                "toneRows carry the SAME VagAtr fields the bed voices "
                "do — a pitch is NOT precomputed: the player derives "
                "Note2Pitch(note, 0, center, shift) at play time, "
                "smf_io.c:27-57); vags[] = every VAG once, the "
                "byte-exact raw 4-bit SPU-ADPCM blocks base64 (the "
                "bgm.vags W99-G1 law — decode: DuckStation "
                "SPU::Voice::DecodeBlock, 16 B block = 28 samples, the "
                "block flags carry the SPU loop points 0x04/0x01/0x02; "
                "address law: VAG addr = sum(size_tab[0..vag))*8, "
                "smf_io.c:1057-1062); closure: sum(vags[].size) == "
                "fsize - vh (the bank's own size table, "
                "smf_snd.c:1428-33). The block rides inside the "
                "recognized SH1X.audio embed (schema w95-audio-1 + the "
                "SH1X-AMBIENT marker) — additive under the same "
                "player contract (the graceful-no-op law). toneRows = "
                "the program's tones WITH a sample (vag != 0 — the "
                "SdVoKeyOn selection law's own filter, smf_snd.c:1250-"
                "1257); ProgAtr.tones is the VAB's own raw slot count"),
    }
    if bank is None:
        if note:
            out["note"] = note
        return out
    programs, vags = _ambient_programs(bank)
    out["programs"] = programs
    out["vags"] = vags
    return out


def _room_audio(room_name, resolver, report):
    """SH1X.audio — the room's ambient audio (the W95 stack).

    Emits the UNBIASED original configuration (the env/weather contract):
    the overlay's ambience chain provenance, the per-map ambient VAB
    identity, and the W95-R5 per-room BED — each looping ambient source
    with its verbatim guard, play parameters, and a lossless PCM16 WAV
    decode (mono, the SPU playback rate, the SPU loop points). The
    consumer default (all players): play the bed entries whose
    classification is an unconditional chunk/overlay bed; conditional
    entries ride as data with their verbatim condition. Rooms with no
    bed get audio: null (the game plays no looping ambience there — the
    per-map VAB alone does not sound).

    W183-AUD1: `ambient` (schema w183-ambient-1) — the per-room ambient
    program embed — rides for EVERY room with an ambience chain: the
    .ambienceIdx VAB's program table + its raw per-VAG samples (see
    _ambient_embed). Rooms with no bed keep the game's own silence (the
    ambient block is data — a player sounds it only through the map's
    own Sd_SfxPlay law, exactly as the engine does)."""
    mode = getattr(resolver, "audio_mode", "bed")
    if mode == "none":
        return None
    table = _audio_table()
    if not table or not table.get("rooms"):
        return None
    rec = table["rooms"].get(room_name)
    if rec is None:
        return None
    ov = table["overlays"].get(rec["overlay"]) or {}
    out = {
        "schema": "w95-audio-1",
        # W16X-A: THE AMBIENT EMBED'S SCHEMA MARKER — "SH1X-AMBIENT", the
        # self-describing identity of the room's ambient audio block (the
        # owner's law: "This should be recognised by all players"). The
        # ILM-chara precedent (the chara GLB's extras carry format:
        # "ILM-chara", ilm2gltf.py:1684): a player that meets a room GLB
        # identifies the ambient embed by NAME, independent of the
        # historical w95-audio-1 version marker. BOTH stay — the schema
        # remains the versioned contract (every shipped GLB + all four
        # players' parses); the format marker is ADDITIVE (the
        # graceful-no-op law: an old player ignores it, a player that
        # knows it can discover the block without tribal knowledge).
        "format": "SH1X-AMBIENT",
        "formatLaw": ("the room's ambient audio embed identity — "
                      "recognised by the four players (the PoC "
                      "src/sh1_audio.c, tools/camtrack.html, the "
                      "wallpaper twin app/src/main/cpp/sh1_audio.c, the "
                      "lively twin src/Lively/Lively.Player.Sh1/"
                      "sh1_audio.c); the PS1-close payload laws it covers: "
                      "bed[].voices[].vagBytes + vab.vabBytes (the raw "
                      "4-bit SPU-ADPCM, byte-exact the disc .VAB halves) "
                      "beside the lossless PCM16 WAV decodes; W183-AUD1: "
                      "ambient (schema w183-ambient-1) — the per-room "
                      "ambienceIdx VAB's own program table (programs[]."
                      "toneRows, the VagAtr fields) + its samples "
                      "(vags[].bytes, the bgm.vags raw-ADPCM dedupe law) "
                      "for EVERY room with an ambience chain; the schema "
                      "field stays w95-audio-1 (the versioned contract, "
                      "never renamed)"),
        "src": {
            "overlay": rec["overlay"],
            "ambienceIdx": ov.get("ambienceIdx"),
            "task": ov.get("task"),
            "vab": ov.get("vab"),
            "reverbDepth": ov.get("reverbDepth"),
            "bgmEvent": ov.get("bgmEvent"),
            "bgmCmd": ov.get("bgmCmd"),
            "chain": "header.c .ambienceIdx -> g_AmbienceTaskLoad "
                     "(song_control.c:38-44) -> SD task -> g_AudioData"
                     "[task-160] (sd_call.c:1296) -> the per-map ambient "
                     "VAB (SPU VAB id 2)",
        },
        "bed": [],
        "events": [],
    }
    bed_rows = rec.get("bed", [])
    # v46 (B9-1): a FOUND-but-corrupt/truncated VAB must not kill the room
    # export — _VabBank.__init__ deliberately raises (bad magic :3033-3035,
    # short header struct.error :3038+, size-table mismatch :3077-3080) and
    # the exception used to propagate build_sh1x -> export_room's re-raise
    # (:8865-8867), so ONE bad file under the auto-detected <rip>/SND root
    # failed EVERY room of that overlay (the v48 RIP-1/RIP-2 TIM class).
    # The _tim4_parts contract: unreadable -> no payload + a loud report/
    # stderr warning, the room still exports (bed data rows ride without
    # their wav payloads, exactly like the not-found path below).
    _vab_err = None
    try:
        bank = _vab_for(resolver, ov.get("vab"))
    except Exception as _e:
        bank = None
        _vab_err = _e
        log.warning("%s: unreadable (%s) — SH1X.audio emitted WITHOUT "
                    "wav payloads (corrupt/truncated VAB)",
                    ov.get('vab'), _e)
    if bank is None:
        if report is not None:
            if _vab_err is not None:
                report.setdefault("problems", []).append(
                    f"{room_name}: audio: {ov.get('vab')} unreadable "
                    f"({_vab_err}) — bed emitted WITHOUT wav payloads "
                    f"(corrupt/truncated VAB; re-rip the SND dir)")
            else:
                report.setdefault("problems", []).append(
                    f"{room_name}: audio: {ov.get('vab')} not found under the "
                    f"search roots — bed emitted WITHOUT wav payloads "
                    f"(add the rip's SND dir to --search-roots)")
        # still emit the data rows (no wav) so consumers keep the config
        out["bed"] = [dict(b, voices=[], wav=None) for b in bed_rows]
        out["events"] = list(rec.get("events", []))
        # W183-AUD1: the per-room ambient program embed rides this path
        # too — the ambience chain identity survives a missing bank (the
        # bed's own data-only precedent); the tables stay empty + the
        # note names the missing payload, loudly.
        out["ambient"] = _ambient_embed(
            None, rec, ov, room_name, report,
            note=(f"{ov.get('vab')} " + ("unreadable" if _vab_err is not None
                                        else "not found under the search roots")
                  + " — programs/vags emitted EMPTY (re-rip the rip's SND "
                    "dir / add it to --search-roots)"))
        # W99-G: the KDT BGM rides this path too — it depends on the
        # MusicKeys VAB, not the ambient bank (a room with a missing
        # ambient bank still carries its BGM song data)
        bgm = _room_bgm(room_name, resolver, report)
        if bgm is not None:
            out["bgm"] = bgm
        return out
    tbl = table.get("pitchTbl")
    out["bed"] = _audio_voices(bank, tbl, [dict(b) for b in bed_rows],
                               room_name, report)
    if mode == "all":
        # --audio all: the event one-shots ride WITH their WAV payloads
        # too (data + sound; consumers may wire them to map events later)
        out["events"] = _audio_voices(bank, tbl,
                                      [dict(e) for e in rec.get("events", [])],
                                      room_name, report)
    else:
        out["events"] = list(rec.get("events", []))
    out["vab"] = {
        "name": bank.name, "sha256": getattr(bank, "sha256", None),
        "ps": bank.ps, "ts": bank.ts, "vs": bank.vs, "mvol": bank.mvol,
        "fileSize": bank.fsize,
        # W118: the RAW VAB PAYLOAD — the byte-exact .VAB bank the engine
        # loads for this room's overlay (the SFX bank: every sfxId of the
        # map resolves inside it, sfxId-1280 -> g_Vab_InfoTable -> the
        # program/tone the driver keys on). The owner's law: "The audio
        # should be stored in a format that is as close to the original
        # ps1 format as possible" — the .VAB IS the original PS1 form
        # (pVAB magic + VabHdr + ProgAtr/VagAtr headers + the 4-bit
        # SPU-ADPCM VB half, fsize bytes = g_AudioData[task-160].fileSize
        # — the engine's own file-size law, the bed voice payload's
        # byte-exactness twin). All players recognize it GLB-alone: the
        # bed rows already carry their per-VAG vagBytes + the lossless
        # WAV decode; this is the WHOLE bank (the "some sound effects
        # are missing" class — every other SFX of the map is playable
        # from it), the anmRaw precedent's audio twin (sh1_anm.c:845+:
        # the GLB's own embedded bytes are the payload of record).
        "vabBytes": _b64(bank.data),
        "vabBytesSize": len(bank.data),
        "vabBytesLaw": ("raw .VAB bank bytes, base64 — byte-exact the disc "
                        "file's first fsize bytes (header pVAB+VabHdr 32 B "
                        "+ ProgAtr[128] + VagAtr[16*ps] + u16 vag_size[256]"
                        " + the ADPCM body; the size table closes it: "
                        "sum(size[1..vs])*8 == fsize - vh — smf_snd.c:"
                        "1428-33); decode law: the same DuckStation "
                        "SPU::Voice::DecodeBlock the wav/vagBytes use"),
        "note": "the SH1 VAB layout: vh = 0xA20 + ps*0x200 (VabHdr 32 B "
                "+ ProgAtr[128] + VagAtr[16*ps] + u16 vag_size[256]; "
                "smf_snd.c:558/624/680/1428)",
    }
    # W183-AUD1: THE PER-ROOM AMBIENT PROGRAM EMBED — the room's OWN
    # ambience (the .ambienceIdx chain -> the per-map ambient VAB) as
    # the structured near-PS1 form: the program table (ProgAtr/VagAtr
    # rows) + the per-VAG raw sample rows (the same laws the bed
    # voices + bgm.vags established). Emitted for EVERY room with an
    # ambience chain — the 412 rooms with no bed rows (the game plays
    # no LOOPING source there — the W115/W118 sweep's proven verdict)
    # still carry their ambience's own program table + samples, so any
    # player can reach the room's ambient bank by program without a
    # VAB parser, GLB-alone.
    out["ambient"] = _ambient_embed(bank, rec, ov, room_name, report)
    # W99-G: the KDT BGM (w99-bgm-1) rides INSIDE the audio dict — the
    # bed's own schema conventions. Emitted for every room with a table
    # row; absent only when the table/kdt_bgm is missing or --bgm none.
    bgm = _room_bgm(room_name, resolver, report)
    if bgm is not None:
        out["bgm"] = bgm
    return out


def _kdt_index(resolver):
    """All .KDT files under the search roots (the _snd_index precedent,
    mirrored for the MusicSheet side). Cached on the resolver."""
    idx = getattr(resolver, "_kdt_index_cache", None)
    if idx is not None:
        return idx
    idx = {}
    excl = getattr(resolver, "_audio_excludes", ())
    for root in resolver.roots:
        for dirpath, dirnames, filenames in os.walk(root):
            if os.path.abspath(dirpath) in excl:
                dirnames[:] = []
                continue
            dirnames[:] = [d for d in dirnames
                          if os.path.join(dirpath, d) not in excl]
            for fn in filenames:
                if fn.upper().endswith(".KDT"):
                    idx.setdefault(fn[:-4].upper(), os.path.join(dirpath, fn))
    resolver._kdt_index_cache = idx
    return idx


def _room_bgm(room_name, resolver, report, cutscene=None):
    """SH1X.audio.bgm — the room's KDT background music (w99-bgm-1).

    The static header.c .bgmCmd resolved through song_control.c's
    g_BgmTaskLoad indexing to the KDT + paired MusicKeys VAB, with the
    full timed event stream (the ripper-side twin of the bed: the walk,
    the tick law, the NRPN loop markers, the per-note resolved VAG
    voices). UpdateLayers/UpdateTrack rooms ride data-only (the
    .bgmEvent routine owns the song choice at runtime — the env/weather
    contract: emit the UNBIASED static default + the verbatim dynamic
    law).

    W106: `cutscene` overrides the (bgmEvent, bgmCmd) pair — the CUTSCENE
    audio stack's own song (e.g. OPEN.DMS under map0_s00 boots
    BgmCmd_Track3 even though the authored room THRFF03's own overlay
    is UpdateTrack data-only). The src gains the cutscene provenance.
    """
    if getattr(resolver, "audio_mode", "bed") == "none":
        return None
    mode = getattr(resolver, "bgm_mode", "events")
    if mode == "none":
        return None
    table = _audio_table()
    if not table or not table.get("rooms"):
        return None
    if cutscene is None:
        rec = table["rooms"].get(room_name)
        if rec is None:
            return None
        ov = table["overlays"].get(rec["overlay"]) or {}
        bgm_event, bgm_cmd = ov.get("bgmEvent"), ov.get("bgmCmd")
        overlay_name = rec.get("overlay")
        cs_layer_flags = cs_fade = None
        cs_layer_known = True
    else:
        bgm_event = cutscene.get("bgmEvent") or "Map_RoomBgmInit"
        bgm_cmd = cutscene.get("bgmCmd")
        overlay_name = cutscene.get("overlay")
        # W109: the cutscene's OWN contextual layer state (the G1/G2/G3
        # surveys — the overlay's law at the story point the cutscene
        # runs) overrides the overlay's fresh-boot form; None = the
        # data-table overlays (no flags — the legacy form).
        cs_layer_flags = cutscene.get("layerFlags")
        cs_fade = cutscene.get("fadeSpeed")
        # layerKnown False = the survey's EXPLICIT null — the room's cell
        # in the per-room data table is unknowable: suppress the overlay's
        # fresh-boot default entirely (the legacy all-audible form).
        cs_layer_known = cutscene.get("layerKnown", True)
    try:
        try:
            import kdt_bgm as _kdt_mod  # tools/kdt_bgm.py (the script's own dir
        except ImportError:            # — a caller with a different cwd/module
            sys.path.insert(0, os.path.dirname(  # path still finds it)
                os.path.abspath(__file__)))
            import kdt_bgm as _kdt_mod
    except ImportError as e:
        report.setdefault("problems", []).append(
            f"{room_name}: bgm: tools/kdt_bgm.py not importable ({e}) — "
            "the w99-bgm-1 block is skipped")
        return None
    info = _kdt_mod.room_bgm_info(bgm_event, bgm_cmd, map_type=overlay_name)
    if not cs_layer_known:
        # the explicit-null contract: no layerFlags at all (the legacy
        # form) — the overlay default would be the WRONG room's cell
        info = dict(info)
        info["layerFlags"] = None
        info["layerFlagsNote"] = (
            "suppressed — the cutscene's room cell rides a per-room data "
            "table absent from the decomp sources (the W109 surveys' "
            "explicit null); the players keep the legacy all-audible form")
    elif cs_layer_flags is not None or cs_fade is not None:
        # the cutscene context overrides the overlay's fresh-boot law
        info = dict(info)
        if cs_layer_flags is not None:
            info["layerFlags"] = cs_layer_flags
            info["layerFlagsNote"] = (
                "the cutscene's own contextual state (the W109 G1/G2/G3 "
                "surveys — the overlay's Map_RoomBgmInit flags at the "
                "story point this cutscene runs)")
        if cs_fade is not None:
            info["fadeSpeed"] = cs_fade
    src = {
        "bgmEvent": bgm_event,          # header.c .bgmEvent (map.h:439-441)
        "bgmCmd": bgm_cmd,              # header.c .bgmCmd
        "bgmIdx": info["bgmIdx"],       # e_BgmCmd (bgm_update.h:65-109)
        "task": info.get("task"),       # g_BgmTaskLoad[bgmIdx] (song_control.c:14-20,119)
        "kdt": info.get("kdt"), "vab": info.get("vab"),
        "kdtRow": info.get("kdtRow"), "vabRow": info.get("vabRow"),
        # W109: the LAYER LAW inputs — the verbatim song row
        # (g_Sd_SongLayerChannels[41][16], sd_dat.c:39-81 — which SEQ
        # channels ride which layer slot) + the fresh-boot layer flags
        # (the overlay's Map_RoomBgmInit boot form — MAP0_S00's KeepAlive
        # XOR = {Layer1}, bgm_THR.c:22-40 + bgm_update.c:170-176) + the
        # Q12(0.1)/s fade speed. The PLAYERS drive the 8 layer volumes
        # toward these targets and mute every channel whose slot's
        # volume is 0 (CC7 = 0, smf_io.c:1549) — the game NEVER plays
        # the full arrangement at once.
        "layerChannels": info.get("layerChannels"),
        "layerFlags": info.get("layerFlags"),
        "fadeSpeed": info.get("fadeSpeed", 0.1),
        "channelSetIdx": info.get("channelSetIdx"),
        "layerLaw": ("bgm_update.c:120-262 (Bgm_LayersUpdate: the flag-"
                     "bit targets, the Q12 fade, bgmChannelVols) + "
                     "sd_call.c:795-820 (Sd_MidiChannelsVolumeSet: slot 0 "
                     "= the volumeBgm master (v*40)/127, slots 1..7 = the "
                     "per-channel CC7) + sd_dat.c:39-81 (the song row) + "
                     "smf_io.c:1549 (control_change ch,7) + smf_io.c:700 "
                     "(the unmanaged default CC7 = 127). layerFlags ABSENT "
                     "(the per-room data-table overlays — the W109-A null "
                     "rows) = the law unknowable: the legacy all-audible "
                     "form"),
        "chain": ("header.c .bgmCmd -> e_BgmCmd (bgm_update.h:65-109) -> "
                  "g_BgmTaskLoad[bgmIdx] (song_control.c:14-20, Sd_BgmSet "
                  ":106-120) -> SD task 32..71 (sd_call.c:259-262) -> KDT "
                  "g_AudioData[54+task] (sd_call.c:1580) + MusicKeys VAB "
                  "g_AudioData[task+13] (Sd_KdtLoad_TaskAdd SD_Call(task+173) "
                  "sd_call.c:1567 -> Sd_VabLoad row task-160 sd_call.c:1296) "
                  "-> SdSeqOpen(kdt, vab_id 3) (sd_call.c:1653) -> "
                  "SdSeqPlay(0,1,0) (sd_call.c:724)"),
        "bgmEventLaw": ("Bgm_Update runs .bgmEvent(updateSong) "
                        "(bgm_update.c:40-52); Bgm_SongChange rewrites "
                        "g_MapOverlayHdr.bgmCmd (bgm_update.c:361-365) — "
                        "e.g. bgm_THR.c:87-108 (MAP0_S01 Track9/30/6), "
                        "bgm_HP.c:13-16 (hospital Track25/16); the static "
                        "header value is the unbiased default (the "
                        "env/weather contract)"),
        "citations": info.get("citations", []),
    }
    if cutscene is not None:
        src["cutscene"] = cutscene.get("provenance")
    if not info.get("kdt"):
        return {"schema": "w99-bgm-1", "src": src, "events": [],
                "note": ("bgmCmd UpdateLayers/UpdateTrack — no static song; "
                         "the .bgmEvent routine selects it at runtime "
                         "(see src.bgmEventLaw)")}
    kpath = _kdt_index(resolver).get(info["kdt"][:-4])
    vpath = _snd_index(resolver).get(info["vab"][:-4])
    if kpath is None:
        report.setdefault("problems", []).append(
            f"{room_name}: bgm: {info['kdt']} not found under the search "
            f"roots — bgm emitted WITHOUT events (add the rip's SND dir "
            f"to --search-roots)")
        return {"schema": "w99-bgm-1", "src": src, "events": [],
                "note": f"{info['kdt']} not found under the search roots "
                        "(data-only)"}
    # renderer cache by KDT content (the _vab_for sha1 precedent):
    # 493 rooms share ~40 songs -> ~40 walks total.
    cache = getattr(resolver, "_bgm_render_cache", None)
    if cache is None:
        cache = {}
        resolver._bgm_render_cache = cache
    ksha = hashlib.sha1(open(kpath, "rb").read()).hexdigest()
    # W102 A6-F1 (hostile-input audit, the v48 RIP-1/RIP-2 class): a
    # FOUND-but-corrupt KDT (a track-size table claiming past EOF -> the
    # readtrack2 walk reads d[off] out of the buffer; a <16-byte blob ->
    # struct.error in the header unpack) or a corrupt paired MusicKeys VAB
    # (KdtVab raises: bad magic / short header / size-table mismatch) used
    # to propagate _room_bgm -> build_sh1x -> export_room's re-raise and
    # kill the ENTIRE room export (repro: a C2.KDT with tr_sizes[3]=0xFFFF
    # under the rip's SND dir -> "export failed: index out of range", NO
    # GLB written) — while the documented contract (v46 B9-1, v48 RIP-1/2)
    # is a LOUD report + the room still exports with its BGM data rows.
    # Same guard shape as the ambient bank in _room_audio.
    try:
        if ksha not in cache:
            cache[ksha] = _kdt_mod.KdtRenderer(
                kpath, {info["vab"]: vpath} if vpath else {}, bgm_cmd)
        r = cache[ksha]
        events = r.render_events()
    except Exception as e:             # noqa: BLE001 — the ripper never dies on audio
        log.warning("%s: unreadable (%s) — SH1X.audio.bgm emitted "
                    "WITHOUT the event stream (corrupt/truncated KDT or "
                    "MusicKeys VAB)", info['kdt'], e)
        report.setdefault("problems", []).append(
            f"{room_name}: bgm: {info['kdt']} unreadable ({e}) — bgm "
            f"emitted WITHOUT events (corrupt/truncated KDT or MusicKeys "
            f"VAB; re-rip the SND dir)")
        return {"schema": "w99-bgm-1", "src": src, "events": [],
                "note": f"{info['kdt']} unreadable ({e}) — data-only "
                        f"(corrupt/truncated KDT or MusicKeys VAB)"}
    src["kdtFile"] = {"size": info.get("kdtFileSize"),
                      "offset": info.get("kdtFileOffset")}
    if vpath is not None:
        src["vabFile"] = {"size": info.get("vabFileSize"),
                          "offset": info.get("vabFileOffset")}
    if r.vab is not None:
        src["division"] = r.kdt.division
        src["tracks"] = r.kdt.tracks
        lp = r.kdt.loop()
        if lp:
            src["loop"] = lp
        src["tickLaw"] = ("internal tick = raw delta/4 (division 480; "
                           "delta_time_conv smf_mid.c:730-735); tick rate = "
                           "60*10*tempo2/256 Hz (smf_main.c:131-157 runs "
                           "midi_smf_main 10x per vsync; a tick fires when "
                           "tempo_14 — += tempo2 per call — wraps 256, "
                           "smf_mid.c:873-887); default tempo2 = 104 = "
                           "243.75 Hz (smf_mid.c:827)")
    out = {"schema": "w99-bgm-1", "src": src, "events": events}
    # W99-G1: the per-song VAG payload table (each referenced VAG once —
    # the notes' voices reference them by number; byte-exact raw 4-bit
    # SPU-ADPCM, base64 — the closest-to-original payload contract)
    if getattr(r, "last_vags", None):
        out["vags"] = r.last_vags
    # W127: the RAW PS1 MUSIC FORM — the MusicKeys .VAB bank (the VH+VB
    # halves in the one disc file) + the MusicSheet .KDT bytes, both
    # byte-exact the disc files. The owner's law ("The audio should be
    # stored in a format that is as close to the original ps1 format as
    # possible") got its ambient-side twin in W118 (SH1X.audio.vab.
    # vabBytes — the whole per-map SFX bank); the BGM side carried only
    # the per-VAG dedupe (vags, W99-G1) + the derived event rows. These
    # two blocks complete the law on the music side: the .KDT IS the
    # original PS1 form of the track rows (Seqhdr + u16 tr_size[] +
    # the track event streams the events[] rows decode — the same bytes
    # g_Sd_KdtBuffer[type] holds, sd_call.c:1580/:1653), the .VAB IS the
    # original PS1 form of the bank (pVAB + VabHdr + ProgAtr/VagAtr +
    # the 4-bit ADPCM VB half — the SPU VAB id 3 the MusicKeys load
    # fills). The players keep consuming events[] + vags[] (all four
    # already do, byte-identical contracts); these bytes are the
    # GLB-alone payload of record (the anmRaw precedent's audio twin,
    # sh1_anm.c:845+ — any player that wants the SPU-exact walk decodes
    # them with the same laws the derived rows encode).
    out["kdt"] = {
        "name": info["kdt"],
        "sha256": hashlib.sha256(r.kdt.data).hexdigest(),
        "size": r.kdt.file_size,
        "magic": r.kdt.magic,
        "division": r.kdt.division,
        "tracks": r.kdt.tracks,
        "trSizes": r.kdt.tr_sizes,
        "kdtBytes": _b64(r.kdt.data),
        "kdtBytesSize": len(r.kdt.data),
        "kdtBytesLaw": ("raw .KDT MusicSheet bytes, base64 — byte-exact "
                        "the disc file (Seqhdr 'KDT1'/'KDT ' + the u16 "
                        "tr_size[] table + the track event streams; the "
                        "engine's own loader: Sd_KdtLoad reads "
                        "g_AudioData[54+task] (sd_call.c:1580) -> "
                        "SdSeqOpen(g_Sd_KdtBuffer[type], 3) (sd_call.c:"
                        "1653); the event walk: readtrack2 smf_mid.c:"
                        "614-684 + the chain/delta laws smf_mid.c:890-"
                        "919/:730-735 the events[] rows decode)"),
        "note": ("the SH1 KDT layout (Seqhdr libsd.h:72-80; KDT1: data "
                 "starts at 16+tracks*2, 'KDT ': the fixed 0x50 header — "
                 "smf_mid.c:806-816)"),
    }
    if r.vab is not None:
        out["vab"] = {
            "name": r.vab.name,
            "sha256": hashlib.sha256(r.vab.data).hexdigest(),
            "ps": r.vab.ps, "ts": r.vab.ts, "vs": r.vab.vs,
            "mvol": r.vab.mvol, "fileSize": r.vab.fsize,
            "vabBytes": _b64(r.vab.data),
            "vabBytesSize": len(r.vab.data),
            "vabBytesLaw": ("raw .VAB MusicKeys bank bytes, base64 — "
                            "byte-exact the disc file's first fsize bytes "
                            "(header pVAB+VabHdr 32 B + ProgAtr[128] + "
                            "VagAtr[16*ps] + u16 vag_size[256] + the "
                            "ADPCM body; the size table closes it: "
                            "sum(size[1..vs])*8 == fsize - vh — "
                            "smf_snd.c:1428-33); loaded by "
                            "Sd_KdtLoad_TaskAdd's SD_Call(task+173) "
                            "(sd_call.c:1567 -> Sd_VabLoad :1296) into "
                            "SPU VAB id 3 (sd_call.c:1653); decode law: "
                            "the same DuckStation SPU::Voice::"
                            "DecodeBlock the wav/vagBytes forms use"),
            "note": ("the SH1 VAB layout: vh = 0xA20 + ps*0x200 (VabHdr "
                     "32 B + ProgAtr[128] + VagAtr[16*ps] + u16 "
                     "vag_size[256]; smf_snd.c:558/624/680/1428)"),
        }
    else:
        # the ambient bed's "bank not found" precedent (:3504-3507) — the
        # room still exports its BGM data rows, loudly
        report.setdefault("problems", []).append(
            f"{room_name}: bgm: MusicKeys VAB {info['vab']} not found "
            f"under the search roots — bgm emitted WITHOUT voice "
            f"payloads and the raw bank (add the rip's SND dir to "
            f"--search-roots)")
    if mode == "wav" and r.vab is not None:
        try:
            wav = r.render_wav()
            if wav:
                out["wav"] = _b64(wav)
                out["wavNote"] = ("the one-loop-cycle pre-render (mono PCM16, "
                                  "kdt_bgm.py render_wav): the 24-voice cap "
                                  "law + the documented gain simplification "
                                  "(smf_io.c:14 smf_port[24]; bgm_update.c:"
                                  "260-264)")
        except Exception as e:            # noqa: BLE001 — the ripper never dies on audio
            report.setdefault("problems", []).append(
                f"{room_name}: bgm: render_wav failed: {e}")
    return out


def _cutscene_table():
    """tools/cutscene_audio_table.json (gen_cutscene_audio.py output —
    the W106 table: every DMS cutscene's audio, the decomp-traced overlay
    + driver SFX timeline). Unreadable table -> no SH1X.audio.cutscenes
    emission (the graceful no-op contract, the audio_bed_table precedent)."""
    global _CUTSCENE_TABLE
    if _CUTSCENE_TABLE is None:
        import os as _os
        p = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),
                          "cutscene_audio_table.json")
        try:
            _CUTSCENE_TABLE = json.load(open(p))
        except Exception as _e:
            _CUTSCENE_TABLE = {}
            log.warning("cutscene_audio_table.json: %s unreadable (%s) — "
                        "SH1X.audio.cutscenes will NOT be emitted (re-run "
                        "tools/gen_cutscene_audio.py)", p, _e)
    return _CUTSCENE_TABLE


def _cutscene_audio(room_name, resolver, report):
    """SH1X.audio.cutscenes — the W106 cutscene-audio stack.

    For every DMS whose AUTHORED ROOM is this GLB's room (the W102
    RUN_CUTSCENES authored-room law — the DMS camera-track cell -> the
    room name; OPEN.DMS -> THRFF03): the cutscene's own audio program,
    the decomp truth (a DMS plays under ONE map overlay's event state
    machine):
      * the ACTIVE overlay's .bgmCmd song + .ambienceIdx ambient VAB
        (the cutscene's overlay — NOT necessarily the room's own: OPEN
        plays under map0_s00 while its authored room THRFF03 rides the
        map0_s01 overlay in free-roam — game_boot.c:84 boots
        MapIdx_MAP0_S00, title.c:310);
      * the driver's own SFX bed (Sd_SfxPlay loops/one-shots with their
        DMS-timeline seconds — 'at' fields), rendered through the SAME
        _audio_voices law (the SdVoKeyOn tone-key covering law, the
        lossless PCM16 WAV decode) but against the CUTSCENE overlay's
        ambient VAB;
      * the cutscene's Bgm_* commands as data + the effective start song
        resolved through the SAME _room_bgm KDT machinery (the full
        timed event stream + raw vags);
      * the XA voice lines as DATA-ONLY rows (CD-XA streams are not in
        any VAB — gSDXATable/sd_call.c:828-844; a future XA consumer
        reads them from the disc files).
    A cutscene block rides in the room's audio dict as
    audio.cutscenes[NAME]; players with no such block stay silent (the
    graceful no-op contract)."""
    if getattr(resolver, "audio_mode", "bed") == "none":
        return None
    table = _cutscene_table()
    cutscenes = table.get("cutscenes")
    if not cutscenes:
        return None
    atable = _audio_table()
    pitch_tbl = atable.get("pitchTbl") if atable else None
    out = {}
    for name, rec in cutscenes.items():
        if room_name not in rec.get("rooms", []):
            continue
        bgmf = rec.get("bgm") or {}
        track = bgmf.get("track")
        src = {
            "dms": rec.get("dms"), "overlay": rec.get("overlay"),
            "driver": rec.get("driver"), "driverFile": rec.get("file"),
            "track": track, "trackSource": bgmf.get("source"),
            "overlayBgmCmd": bgmf.get("overlayBgmCmd"),
            "ambienceIdx": bgmf.get("ambienceIdx"),
            "vab": bgmf.get("vab"), "task": bgmf.get("task"),
            "reverbDepth": bgmf.get("reverbDepth"),
            "chain": ("the DMS plays under the overlay's event state "
                      "machine (room_cutscene_table.json — every "
                      "Fs_QueueStartRead(FILE_ANIM_*_DMS) site); audio = "
                      "the ACTIVE overlay's .bgmCmd song + .ambienceIdx "
                      "VAB (map.h:439-441) + the driver's own "
                      "Sd_SfxPlay/Sd_SfxStop/Bgm_*/XA commands "
                      "(download/w106evidence/cutscene_audio_rows.json — "
                      "the 10-pass verbatim trace, citations per row)"),
            "citations": bgmf.get("citations") or [],
        }
        bed_rows = [dict(b) for b in rec.get("bed", [])]
        # the VAB slot law (sd_call.c:423-424 typeIdx = vabProgIdx>>8 ->
        # vab_h[type] — smf_snd.c:8): AudioType_Ambient tones live in the
        # ACTIVE overlay's per-map VAB, AudioType_BaseAudio tones in
        # BASE.VAB (the boot SE bank — the doors/radio class). Group the
        # rows by their bank and render each group through the SAME
        # _audio_voices law, merging back in row order.
        groups = {}
        for i, b in enumerate(bed_rows):
            groups.setdefault(b.get("type") or "Ambient", []).append(i)
        bed = list(bed_rows)
        amb_bank = _vab_for(resolver, bgmf.get("vab"))
        base_bank = _vab_for(resolver, "BASE.VAB")
        for typ, idxs in groups.items():
            if typ == "Ambient":
                bank, bankname = amb_bank, bgmf.get("vab")
            elif typ == "BaseAudio":
                bank, bankname = base_bank, "BASE.VAB"
            else:
                report.setdefault("problems", []).append(
                    f"{room_name}: cutscene {name}: row type {typ} has no "
                    f"VAB in the corpus (Weapon/MusicKeys bank absent) — "
                    f"rows emitted WITHOUT wav payloads")
                bank = None
                bankname = f"<{typ}>"
            if bank is not None and pitch_tbl:
                rendered = _audio_voices(bank, pitch_tbl,
                                         [bed[i] for i in idxs], room_name,
                                         report)
                for i, row in zip(idxs, rendered):
                    bed[i] = row
            else:
                report.setdefault("problems", []).append(
                    f"{room_name}: cutscene {name}: {bankname} not found "
                    f"under the search roots — {typ} rows emitted WITHOUT "
                    f"wav payloads (add the rip's SND dir to "
                    f"--search-roots)")
        # the cutscene's own song: the effective track at t=0 resolved
        # through the SAME KDT machinery (the full event stream + vags)
        cs_bgm = None
        if track and not str(track).startswith("BgmCmd_Update"):
            cs_bgm = _room_bgm(room_name, resolver, report, cutscene={
                "bgmEvent": bgmf.get("bgmEvent") or "Map_RoomBgmInit",
                "bgmCmd": track,
                "overlay": rec.get("overlay"),
                "layerFlags": bgmf.get("layerFlags"),
                "fadeSpeed": bgmf.get("fadeSpeed"),
                "layerKnown": bgmf.get("layerKnown", True),
                "provenance": (f"{rec.get('dms')}: the cutscene's "
                               f"effective song ({track}) — {bgmf.get('source')}"),
            })
        out[name] = {
            "schema": "w106-cutscene-audio-1", "src": src, "bed": bed,
            "events": [dict(e) for e in rec.get("events", [])],
            "notes": rec.get("notes"),
        }
        if cs_bgm is not None:
            out[name]["bgm"] = cs_bgm
        # W135-A6: THE CROSSFADE LAW ROWS (the ending family's Bgm_*
        # driver calls, tools/cutscene_audio_table.json's per-cutscene
        # crossfades[] — the extractor's decomp-live census). EVERY
        # resolvable target resolves its payload through the SAME
        # _room_bgm KDT machinery (the full timed event stream + vags of
        # the TARGET track — the runtime's pending-slot stash at the
        # cutscene arm, sh1_bgm's pending parse). W234 (BUG 4): the
        # target==start-track class is NO LONGER skipped at the embed —
        # the runtime's own fire-time already-active branch owns the
        # engine's no-op semantics (Sd_ActiveBgmCheck false,
        # bgm_utils.c:34-38 — sh1_audio.c's sh1_audio_bgm_track_switch),
        # and the embed must carry the payload so the SAME row is a REAL
        # switch whenever the ARMED song differs from the target (the
        # chain class: LAST12's Track35 live -> LAST3's step-1
        # Bgm_CrossfadeToTrack(Track29), map7_s03_3.c:6148 — the old
        # skip left that row a data-only no-op in the embed). The rumble
        # rows (the pad vibration) are not audio — they ride the walk's
        # compiled tables (gen_cutscene_drivers).
        xf_rows = [dict(x) for x in (rec.get("crossfades") or [])]
        for xr in xf_rows:
            xtr = xr.get("track")
            if (not xtr or str(xtr).startswith("BgmCmd_Update")):
                continue      # the Update* family: no payload
            xbgm = _room_bgm(room_name, resolver, report, cutscene={
                "bgmEvent": bgmf.get("bgmEvent") or "Map_RoomBgmInit",
                "bgmCmd": xtr,
                "overlay": rec.get("overlay"),
                "layerFlags": bgmf.get("layerFlags"),
                "fadeSpeed": bgmf.get("fadeSpeed"),
                "layerKnown": bgmf.get("layerKnown", True),
                "provenance": (
                    f"{rec.get('dms')}: the crossfade/new-song target "
                    f"({xtr}, step {xr.get('step')}) — "
                    f"{xr.get('cite')}"),
            })
            if xbgm is not None:
                xr["bgm"] = xbgm
            else:
                report.setdefault("problems", []).append(
                    f"{room_name}: cutscene {name}: the crossfade target "
                    f"{xtr} (step {xr.get('step')}) did not resolve — the "
                    f"row rides data-only (the runtime's trace-only fire)")
        if xf_rows:
            out[name]["crossfades"] = xf_rows
    return out or None


def _room_census():
    """W107: the game's IPD inventory (tools/room_census.json — generated
    by tools/gen_room_census.py from the decomp's file_table.USA.inc).
    THE LAW: WorldMap_MakeGrid (map.c:386-419) iterates the WHOLE
    g_FileTable for FileType_Ipd rows — the grid is the DISC's own IPD
    census, NOT the rooms of the current conversion/load. Loaded lazily
    and cached; a repo without the table returns None (the caller then
    falls back to the input-dir roster — the pre-W107 form)."""
    global _CENSUS_CACHE
    if _CENSUS_CACHE is not None:
        return _CENSUS_CACHE
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "room_census.json")
    data = None
    try:
        with open(path, "r") as f:
            data = json.load(f)
        if not isinstance(data, dict) or not isinstance(data.get("tags"), dict):
            data = None
    except Exception:
        data = None
    if data is not None:
        rooms = set()
        for rooms_list in data["tags"].values():
            rooms.update(rooms_list)
        _CENSUS_CACHE = rooms
    else:
        _CENSUS_CACHE = set()
    return _CENSUS_CACHE


_CENSUS_CACHE = None


def _room_maplink(room_name, known_rooms):
    """v3 mapLink — the WorldMap_MakeGrid contract (map.c:386-419): one
    combined world per area tag; a room's grid neighbors are the rooms at
    (chunkX+dx, chunkZ+dz), cells decoded from the 4 hex filename digits
    (ConvertHexToS8).
    W107 (the RUN_THR map-edge fix): the neighbor census is the DISC's
    own IPD inventory — tools/room_census.json (the g_FileTable law,
    map.c:400-417) — UNION the caller's `known_rooms` roster (the input
    dir's IPDs; a custom rip may hold rooms beyond the USA table). The
    OLD form (the current conversion's emitted rooms only) wrote an
    EMPTY list for every subset conversion — the release regeneration
    converts 5 demo rooms, so the zip's THRF9FD carried neighbors == []
    and the runtime merge (sh1x_load_neighbors probes exactly the
    declared list) merged NOTHING — the owner's RUN_THR map-edge cliff.
    A neighbor still absent from the set is omitted; consumers ALSO
    probe filenames at runtime so a missing neighbor GLB is a silent
    no-op (task 6's requirement)."""
    tag = _room_tag(room_name)
    if len(room_name) != len(tag) + 4 or len(tag) == 0:
        return None
    hexpart = room_name[len(tag):len(tag) + 4].upper()
    if len(hexpart) != 4 or not all(c in "0123456789ABCDEF" for c in hexpart):
        return None
    try:
        hx = int(hexpart[:2], 16)
        hz = int(hexpart[2:4], 16)
    except ValueError:
        return None
    cx = hx - 256 if hx > 127 else hx
    cz = hz - 256 if hz > 127 else hz
    info = next((t for t in _MAP_INFOS if t[0] == tag), None)
    if info is None:
        return None
    neighbors = []
    census = _room_census()
    grid_rooms = census | set(known_rooms or ())
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            if dx == 0 and dz == 0:
                continue
            nb = f"{tag}{(cx + dx) & 0xFF:02X}{(cz + dz) & 0xFF:02X}"
            if nb in grid_rooms:
                neighbors.append({"dx": dx, "dz": dz, "room": nb,
                                  "file": nb + ".glb"})
    return {
        "tag": tag, "chunkX": cx, "chunkZ": cz,
        "activeChunks": info[1], "isExterior": info[2],
        "neighbors": neighbors,
        "probe": "consumers probe <tag><hexXX><hexZZ>.glb at runtime; "
                 "missing file = silent no-op (mapLink task 6)",
        "src": "MAP_INFOS map_info.c:515-532; WorldMap_MakeGrid map.c:386-419",
    }


def _room_tag(room_name):
    """Area tag of a room stem (variable length: THR/SPR/DRU are 3 chars,
    SC/SU/ER/DR/HP/HU are 2 — room_prefix() already decodes exactly this)."""
    return room_prefix(room_name)


def _wo_q10_rot(deg):
    """Engine WorldObjects_Add (world/draw.c:503-504, 572-574): the LIVE
    rotation x/z are stored Q12_TO_Q10 (arithmetic >>2 = floor) and drawn
    back Q10_TO_Q12 (<<2); rot vy stays full Q12_ANGLE. Authored
    WorldObject_Init poses therefore land on the engine's own 0.3515625deg
    grid for rot x/z when they reach the draw matrix."""
    raw = int(deg * 4096.0 / 360.0)          # Q12_ANGLE trunc-toward-0
    return (raw >> 2 << 2) * 360.0 / 4096.0  # floor to the 4-raw grid


def _wo_q8_pos(m):
    """WorldObjects_Add stores the position Q12_TO_Q8 (>>4 = floor) — the
    engine's own 1/16 m grid on the animated WorldObject translation."""
    raw = int(m * 4096.0)                   # Q12 trunc-toward-0
    return (raw >> 4 << 4) / 4096.0



# ---- v40: THE STATIC WorldObjects CATALOG (338 pos-attached entries, 33
# overlays) ---- The positioned scenery/item models the game ADDS at
# runtime with NO animation driver: SavePads (PAD_NEAR), notes/paper/
# maps, sign posts, decorative scenery, fixed item pickups (their
# binary-decoded g_WorldObjectPose_* poses (the per-map tables)). Extracted VERBATIM
# from the decomp by the session-40 research agent R5 (every value with
# file:line evidence; the binary pose tables decoded from VIN/MAP*.BIN
# at overlay base 0x800C9578, the method validated against
# map6_s04_2.c:3873) — see
# download/session40_evidence/R5_static_worldobjects.md. Entry shape =
# the _PROP_ANIMS conventions: pos engine Q12 meters (y-down), rot0
# degrees, chunkGate [xSpec,zSpec] with "a|b" OR-strings, eventGate int
# or "a|b|c" OR-string + eventGatePolarity "clear"(live at fresh)/"set"
# (hidden at fresh), the optional eventGate2 + eventGate2Polarity = the
# AND second flag (e.g. map1_s01 HAKO_HID 76-set AND 77-clear). The one
# non-attachable entry (MAP6_S04 SFLAU_HI — a cutscene DMS pose, no room
# add site) is NOT carried here: engine-true it never enters a room.
_STATIC_WORLD_OBJECTS = {
    # ---- v43 (audit RIP2-1, fixer F11a): the overlays the v40 catalog
    # omitted — every value re-extracted VERBATIM from the decomp and
    # machine-verified (poses/rots from the init calls, gates from the
    # add sites, flag numbers cross-checked against event_flags.h).
    # ---- W89c2 census state. CARRIED (no longer excluded): the common
    # pickups of ALL 11 previously-uncatalogued overlays (map0_s01/
    # map0_s02/map2_s02/map5_s01/map5_s02/map5_s03/map6_s00/map6_s01/
    # map6_s03/map7_s01/map7_s02 — 51 WorldObjects_CommonAdd instances;
    # the s_Pose tables decoded VERBATIM from the overlay .data
    # VIN/MAP*.BIN at base 0x800C9578, the v40 method), and the map7_s02
    # COVER_HI (cutscene-only, the 06LBAG_H pattern — now a _PROP_ANIMS
    # entry) + the map6_s04 SFLAU_HI (manifest-only, the DMS pose).
    # EXCLUDED classes, documented (machine-checkable census rows): the
    # DEAD-DATA never-added globals — map6_s04 ROT_POL2
    # (WorldObject_ModelNameSet(&g_WorldObject3, "ROT_POL2")
    # map6_s04_2.c:3432; ZERO WorldObjects_Add sites — the windmill
    # verdict comment above), map7_s02 MOV1_HID
    # (WorldObject_PlacementInit(&g_WorldObject_Mov1, "MOV1_HID",
    # -21.7317f, -0.387f, -57.2073f) map7_s02_2.c:3471; ZERO add sites
    # — the STONE2_H no-add-site class), and — the W93-G census discovery —
    # map3_s03 g_WorldObject_Blood1 (WorldObject_Init(&g_WorldObject_Blood1,
    # "BLOOD_HI", -141.5f, 0.0f, 61.4f, 0.0f, -41.0f, 0.0f) map3_s03.c:912;
    # its ONLY reference — never WorldObjects_Add'ed; the LIVE blood pair is
    # g_WorldObject_Blood0 (BLOOD_NE, added :1140) + g_WorldObject_Blood2
    # (BLOOD_HI, added :1072-1075 — the carried row below)), the map7_s02
    # cutscene BED3 add
    # (inside the cutscene state machine only), the map4_s01 CUBE9_HI +
    # the map6_s01 bar interior (cutscene-TRANSIENT but CARRIED:
    # CUBE9_HI/06LBAG_H as cutsceneOnly _PROP_ANIMS entries, CUBE90_H +
    # the 7 bar objects carried ungated), and map7_s01 STONE1_H (carried
    # as the animated stoneChoreo _PROP_ANIMS entry — same object/pose,
    # not duplicated). The 21 identical (object,pos,rot0) pairs between
    # MAP7_S01/MAP7_S02 — plus the W89c2 pickup pairs (8 instances, the
    # shared EventFlag_M7S01_* gates, identical VIN poses) — are the
    # intended B-F3 same-tag sibling-dedupe class (one copy is
    # engine-true for any state a player can see). ----
    "MAP0_S01": [
        {"object": "KNIFE_HI", "pos": [5.09, -1.01, 274.12], "rot0": [0.0, 32.0, 0.0], "driver": "static", "chunkGate": [0, 6], "eventGate": 35, "eventGatePolarity": "clear", "src": ("map0_s01_events.c:954 (WorldObject_Init(&g_WorldObject_KitchenKnife, \"KNIFE_HI\", 5.09f, -1.01f, 274.12f, 0.0f, 32.0f, 0.0f)); :1013 (chunk(0,6) add; chunk-UNGATED add (Map_WorldObjectsUpdate adds while !Get flag; the café room IS cell (0,6) — THR0006))")},
        {"object": "FLASH_HI", "pos": [5.18, -1.0, 267.28], "rot0": [-3.0, 111.0, 0.0], "driver": "static", "chunkGate": [0, 6], "eventGate": 36, "eventGatePolarity": "clear", "src": ("map0_s01_events.c:955 (WorldObject_Init(&g_WorldObject_Flashlight, \"FLASH_HI\", 5.18f, -1.0f, 267.28f, -3.0f, 111.0f, 0.0f)); :1003 (chunk(0,6) add; chunk-UNGATED add (the café room IS cell (0,6) — THR0006))")},
        {"object": "MAP_HIDE", "pos": [5.24, -1.0, 267.21], "rot0": [0.0, 57.0, 0.0], "driver": "static", "chunkGate": [0, 6], "eventGate": 38, "eventGatePolarity": "clear", "src": ("map0_s01_events.c:956 (WorldObject_Init(&g_WorldObject_Map, \"MAP_HIDE\", 5.24f, -1.0f, 267.21f, 0.0f, 57.0f, 0.0f)); :998 (chunk(0,6) add; chunk-UNGATED add (the café room IS cell (0,6) — THR0006))")},
        {"object": "RADIO_HI", "pos": [2.31, -0.6, 273.95], "rot0": [0.0, 147.0, 0.0], "driver": "static", "chunkGate": [0, 6], "eventGate": 37, "eventGatePolarity": "clear", "src": ("map0_s01_events.c:957 (WorldObject_Init(&g_WorldObject_PocketRadio, \"RADIO_HI\", 2.31f, -0.6f, 273.95f, 0.0f, 147.0f, 0.0f)); :1008 (chunk(0,6) add; chunk-UNGATED add (the café room IS cell (0,6) — THR0006))")},
        # ---- W89-g: the CRASH-ALLEY BUILDING SET (the W76/W81 "DMS-only"
        # claim REFUTED — the buildings are NOT DMS cutscene data: they are
        # ordinary WorldObjects the overlay adds EVERY FRAME from
        # Map_WorldObjectsUpdate's three-branch gate
        # (map0_s01_events.c:1025-1037), at the fixed overlay anchor
        # g_CutscenePosition = (0, 0, 280) — the ONLY write is the init
        # Math_Vector3Set (:944); no PLAYER_IN_MAP_CHUNK gate anywhere ->
        # OVERLAY-WIDE adds = the tag-manifest attach class (the carousel
        # precedent).  The models live as UNPLACED library entries in the
        # room PLMs (THR0006: IN_BLD1_/IN1_HIDE/BRK_*; THRFF06:
        # OUT1_HID/OUT_BLD_ — measured on the shipped glbs_all GLBs), so
        # the posed emission imports them through the PlmIndex ladder.
        # Engine-fresh (all flags clear) the ELSE branch (:1035 ->
        # CutsceneObjects_Add(0) :1130-1141) draws IN1_HIDE + IN_BLD1_
        # ungated; flag 47 set (the cafe glass broken — the aftermath)
        # swaps to IN1_HIDE + BRK_BLD1/BRK_GLS1/BRK_GLS2 (:1025-1027 ->
        # CutsceneObjects_Add(2) :1151-1164); the AirScreamer intro window
        # (45 set, 46 clear) draws OUT1_HID + OUT_BLD_ (:1029-1033 ->
        # CutsceneObjects_Add(1) :1143-1150) — a cutscene-transient state
        # (the CUBE9_H cutsceneOnly class).
        {"object": "IN1_HIDE", "pos": [0.0, 0.0, 280.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "attach": "tag-manifest", "src": ("map0_s01_events.c:947 (WorldObject_ModelNameSet(&D_800E23D0[0], \"IN1_HIDE\")); :944 (g_CutscenePosition = Q12(0,0,280) — the ONLY write); :1025/:1035/:1130-1139 (the per-frame three-branch add: drawn UNGATED engine-fresh (the ELSE branch) and again under flag 47 — hidden ONLY during the transient intro window (45 set && !46 && !47))")},
        {"object": "IN_BLD1_", "pos": [0.0, 0.0, 280.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "attach": "tag-manifest", "src": ("map0_s01_events.c:946 (WorldObject_ModelNameSet(&D_800E23B0[0], \"IN_BLD1_\")); :944 (g_CutscenePosition = Q12(0,0,280)); :1035-1037 (the ELSE branch -> CutsceneObjects_Add(0) :1136-1141 adds D_800E23B0 at g_CutscenePosition, SVECTOR3_Zero rot) — engine-fresh UNGATED; hidden once the intro starts (45) or the glass breaks (47))")},
        {"object": "BRK_BLD1", "pos": [0.0, 0.0, 280.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "attach": "tag-manifest", "eventGate": 47, "eventGatePolarity": "set", "src": ("map0_s01_events.c:948 (WorldObject_ModelNameSet(&D_800E23F0[0], \"BRK_BLD1\")); :1025-1027 (Get(47) -> CutsceneObjects_Add(2) :1151-1164 adds D_800E23F0 at g_CutscenePosition (0,0,280), SVECTOR3_Zero rot) — the broken-glass aftermath state (permanent once flag 47 sets; hidden at engine-fresh)")},
        {"object": "BRK_GLS1", "pos": [0.0, 0.0, 280.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "attach": "tag-manifest", "eventGate": 47, "eventGatePolarity": "set", "src": ("map0_s01_events.c:949 (WorldObject_ModelNameSet(&D_800E23F0[1], \"BRK_GLS1\")); :1025-1027 (Get(47) -> CutsceneObjects_Add(2) :1151-1164, pos g_CutscenePosition (0,0,280), rot SVECTOR3_Zero)")},
        {"object": "BRK_GLS2", "pos": [0.0, 0.0, 280.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "attach": "tag-manifest", "eventGate": 47, "eventGatePolarity": "set", "src": ("map0_s01_events.c:950 (WorldObject_ModelNameSet(&D_800E23F0[2], \"BRK_GLS2\")); :1025-1027 (Get(47) -> CutsceneObjects_Add(2) :1151-1164, pos g_CutscenePosition (0,0,280), rot SVECTOR3_Zero)")},
        {"object": "OUT1_HID", "pos": [0.0, 0.0, 280.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "attach": "tag-manifest", "cutsceneOnly": True, "src": ("map0_s01_events.c:951 (WorldObject_ModelNameSet(&D_800E2450[0], \"OUT1_HID\")); :1029-1033 (Get(45) && !Get(46) -> CutsceneObjects_Add(1) :1143-1150 adds D_800E2450 at g_CutscenePosition (0,0,280), SVECTOR3_Zero rot) — the AirScreamer-intro CUTSCENE WINDOW ONLY (engine-fresh NEVER drawn: the CUBE9_H cutsceneOnly class; also suppressed once the glass breaks (47))")},
        {"object": "OUT_BLD_", "pos": [0.0, 0.0, 280.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "attach": "tag-manifest", "cutsceneOnly": True, "src": ("map0_s01_events.c:952 (WorldObject_ModelNameSet(&D_800E2450[1], \"OUT_BLD_\")); :1029-1033 (Get(45) && !Get(46) -> CutsceneObjects_Add(1) :1143-1150, pos g_CutscenePosition (0,0,280), rot SVECTOR3_Zero) — the intro cutscene window only (cutsceneOnly; engine-fresh NEVER drawn)")},
        {"object": "DRINK_NE", "pos": [5.099853515625, -1.0, 273.699951171875], "rot0": [0.0, 51.943359375, 0.0], "driver": "static", "chunkGate": [0, 6], "eventGate": 596, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800DE12C (g_WorldObjectPose_HealthDrink0)", "src": ("map0_s01_events.c:1111 (chunk(0,6): !Get(EventFlag_M0S01_HealthDrink0=596) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink0)); pose g_WorldObjectPose_HealthDrink0 decoded VERBATIM from VIN/MAP0_S01.BIN (overlay base 0x800C9578, sym.map0_s01.txt:298 @0x800DE12C): pos Q12 raw (20889, -4096, 1121075), rot raw (0x0000, 0x024F, 0x0000)")},
        {"object": "DRINK_NE", "pos": [4.949951171875, -1.0, 267.5], "rot0": [0.0, 68.994140625, 0.0], "driver": "static", "chunkGate": [0, 6], "eventGate": 597, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800DE140 (g_WorldObjectPose_HealthDrink1)", "src": ("map0_s01_events.c:1119 (chunk(0,6): !Get(EventFlag_M0S01_HealthDrink1=597) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink1)); pose g_WorldObjectPose_HealthDrink1 decoded VERBATIM from VIN/MAP0_S01.BIN (overlay base 0x800C9578, sym.map0_s01.txt:299 @0x800DE140): pos Q12 raw (20275, -4096, 1095680), rot raw (0x0000, 0x0311, 0x0000)")},

    ],
    "MAP0_S02": [
        {"object": "PAD_NEAR", "pos": [-100.47, -1.575, 22.22], "rot0": [0.0, -75.8, 0.0], "driver": "static", "chunkGate": [-3, 0], "src": ("map0_s02_events.c:133 (WorldObject_PoseInit(&g_WorldObjectPose_SavePad0, -100.47f, -1.575f, 22.22f, 0.0f, -75.8f, 0.0f)); :149 (chunk(-3,0) add; name g_CommonWorldObjectNames[1] (data.c:54))")},
        {"object": "PAD_NEAR", "pos": [-178.08, -0.705, 22.0298], "rot0": [0.0, 12.1, 0.0], "driver": "static", "chunkGate": [-5, 0], "src": ("map0_s02_events.c:134 (WorldObject_PoseInit(&g_WorldObjectPose_SavePad1, -178.08f, -0.705f, 22.0298f, 0.0f, 12.1f, 0.0f)); :161 (chunk(-5,0) add; name g_CommonWorldObjectNames[1] (data.c:54))")},
        {"object": "PAD_NEAR", "pos": [-146.4248, -0.911, 21.325], "rot0": [0.0, 8.0, 0.0], "driver": "static", "chunkGate": [-4, 0], "src": ("map0_s02_events.c:135 (WorldObject_PoseInit(&g_WorldObjectPose_SavePad2, -146.4248f, -0.911f, 21.325f, 0.0f, 8.0f, 0.0f)); :170 (chunk(-4,0) add; name g_CommonWorldObjectNames[1] (data.c:54))")},
        {"object": "WINU_0_N", "pos": [-100.0, 0.0, 20.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-3, 0], "eventGate": 131, "eventGatePolarity": "clear", "src": ("map0_s02_events.c:130 (Math_Vector3Set(&g_WorldObjectPose_Winr, Q12(-100.0f), Q12(0.0f), Q12(20.0f))); :155 (chunk(-3,0) add; name g_WorldObject_Winr[0][1] (:120-127); idx=!Get(131) — flag 131 CLEAR selects the [i][1] WINU column)")},
        {"object": "WINU_1_H", "pos": [-100.0, 0.0, 20.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-3, 0], "eventGate": 131, "eventGatePolarity": "clear", "src": ("map0_s02_events.c:130 (Math_Vector3Set(&g_WorldObjectPose_Winr, Q12(-100.0f), Q12(0.0f), Q12(20.0f))); :155 (chunk(-3,0) add; name g_WorldObject_Winr[1][1] (:120-127); idx=!Get(131) — flag 131 CLEAR selects the [i][1] WINU column)")},
        {"object": "WINU_2_H", "pos": [-100.0, 0.0, 20.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-3, 0], "eventGate": 131, "eventGatePolarity": "clear", "src": ("map0_s02_events.c:130 (Math_Vector3Set(&g_WorldObjectPose_Winr, Q12(-100.0f), Q12(0.0f), Q12(20.0f))); :155 (chunk(-3,0) add; name g_WorldObject_Winr[2][1] (:120-127); idx=!Get(131) — flag 131 CLEAR selects the [i][1] WINU column)")},
        {"object": "WINU_4_N", "pos": [-100.0, 0.0, 20.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-3, 0], "eventGate": 131, "eventGatePolarity": "clear", "src": ("map0_s02_events.c:130 (Math_Vector3Set(&g_WorldObjectPose_Winr, Q12(-100.0f), Q12(0.0f), Q12(20.0f))); :155 (chunk(-3,0) add; name g_WorldObject_Winr[3][1] (:120-127); idx=!Get(131) — flag 131 CLEAR selects the [i][1] WINU column)")},
        {"object": "WINR_0_N", "pos": [-100.0, 0.0, 20.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-3, 0], "eventGate": 131, "eventGatePolarity": "set", "src": ("map0_s02_events.c:130 (Math_Vector3Set(&g_WorldObjectPose_Winr, Q12(-100.0f), Q12(0.0f), Q12(20.0f))); :155 (chunk(-3,0) add; name g_WorldObject_Winr[0][0] (:120-127); idx=!Get(131) — flag 131 SET selects the [i][0] WINR column)")},
        {"object": "WINR_1_H", "pos": [-100.0, 0.0, 20.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-3, 0], "eventGate": 131, "eventGatePolarity": "set", "src": ("map0_s02_events.c:130 (Math_Vector3Set(&g_WorldObjectPose_Winr, Q12(-100.0f), Q12(0.0f), Q12(20.0f))); :155 (chunk(-3,0) add; name g_WorldObject_Winr[1][0] (:120-127); idx=!Get(131) — flag 131 SET selects the [i][0] WINR column)")},
        {"object": "WINR_2_H", "pos": [-100.0, 0.0, 20.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-3, 0], "eventGate": 131, "eventGatePolarity": "set", "src": ("map0_s02_events.c:130 (Math_Vector3Set(&g_WorldObjectPose_Winr, Q12(-100.0f), Q12(0.0f), Q12(20.0f))); :155 (chunk(-3,0) add; name g_WorldObject_Winr[2][0] (:120-127); idx=!Get(131) — flag 131 SET selects the [i][0] WINR column)")},
        {"object": "WINR_4_N", "pos": [-100.0, 0.0, 20.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-3, 0], "eventGate": 131, "eventGatePolarity": "set", "src": ("map0_s02_events.c:130 (Math_Vector3Set(&g_WorldObjectPose_Winr, Q12(-100.0f), Q12(0.0f), Q12(20.0f))); :155 (chunk(-3,0) add; name g_WorldObject_Winr[3][0] (:120-127); idx=!Get(131) — flag 131 SET selects the [i][0] WINR column)")},
        {"object": "GAS_HIDE", "pos": [-177.2998, -1.2522, 21.125], "rot0": [0.0, -145.55, 0.0], "driver": "static", "chunkGate": [-5, 0], "eventGate": 62, "eventGatePolarity": "set", "eventGate2": 60, "eventGate2Polarity": "clear", "src": ("map0_s02_events.c:136 (WorldObject_Init(&g_WorldObject_Gas, \"GAS_HIDE\", -177.2998f, -1.2522f, 21.125f, 0.0f, -145.55f, 0.0f)); :164 (chunk(-5,0) add; Get(M0S02_UnlockedGasolineTank=62) && !Get(M0S02_PickupGasolineTank=60))")},
        {"object": "COSMO_HI", "pos": [-145.75, -0.92, 18.3274], "rot0": [0.0, -55.1, 0.0], "driver": "static", "chunkGate": [-4, 0], "eventGate": 58, "eventGatePolarity": "set", "eventGate2": 144, "eventGate2Polarity": "clear", "src": ("map0_s02_events.c:138 (WorldObject_Init(&g_WorldObject_Cosmo, \"COSMO_HI\", -145.75f, -0.92f, 18.3274f, 0.0f, -55.1f, 0.0f)); :173 (chunk(-4,0) add; Get(M0S02_UnlockedChannelingStone=58) && !Get(M0S02_PickupChannelingStone=144))")},
        {"object": "KATANA1_", "pos": [-140.8628, -0.5511, 62.3404], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-4, 1], "eventGate": 56, "eventGatePolarity": "clear", "src": ("map0_s02_events.c:137 (WorldObject_PlacementInit(&g_WorldObject_Katana, \"KATANA1_\", -140.8628f, -0.5511f, 62.3404f)); :189 (chunk(-4,1) add; PlacementInit (no rotation; added with SVECTOR3_Zero); !Get(M0S02_PickupKatana=56))")},
        {"object": "AIDKIT_N", "pos": [-147.125, -1.39990234375, 22.199951171875], "rot0": [0.0, 79.98046875, 0.0], "driver": "static", "chunkGate": [-4, 0], "eventGate": 598, "eventGatePolarity": "clear", "pickupId": "FirstAidKit", "poseBin": "0x800D0330 (g_WorldObjectPose_FirstAidKit)", "src": ("map0_s02_events.c:197 (chunk(-4,0): !Get(EventFlag_M0S02_FirstAidKit=598) WorldObjects_CommonAdd(CommonPickupItemId_FirstAidKit, g_WorldObjectPose_FirstAidKit)); pose g_WorldObjectPose_FirstAidKit decoded VERBATIM from VIN/MAP0_S02.BIN (overlay base 0x800C9578, sym.map0_s02.txt:128 @0x800D0330): pos Q12 raw (-602624, -5734, 90931), rot raw (0x0000, 0x038E, 0x0000)")},
        {"object": "DRINK_NE", "pos": [-141.726806640625, -1.25, 21.0], "rot0": [0.0, 28.916015625, 0.0], "driver": "static", "chunkGate": [-4, 0], "eventGate": 599, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800D0344 (g_WorldObjectPose_HealthDrink0)", "src": ("map0_s02_events.c:205 (chunk(-4,0): !Get(EventFlag_M0S02_HealthDrink0=599) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink0)); pose g_WorldObjectPose_HealthDrink0 decoded VERBATIM from VIN/MAP0_S02.BIN (overlay base 0x800C9578, sym.map0_s02.txt:129 @0x800D0344): pos Q12 raw (-580513, -5120, 86016), rot raw (0x0000, 0x0149, 0x0000)")},
        {"object": "DRINK_NE", "pos": [-141.0, -1.25, 19.02490234375], "rot0": [0.0, 19.951171875, 0.0], "driver": "static", "chunkGate": [-4, 0], "eventGate": 600, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800D0358 (g_WorldObjectPose_HealthDrink1)", "src": ("map0_s02_events.c:214 (chunk(-4,0): !Get(EventFlag_M0S02_HealthDrink1=600) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink1)); pose g_WorldObjectPose_HealthDrink1 decoded VERBATIM from VIN/MAP0_S02.BIN (overlay base 0x800C9578, sym.map0_s02.txt:130 @0x800D0358): pos Q12 raw (-577536, -5120, 77926), rot raw (0x0000, 0x00E3, 0x0000)")},
        {"object": "DRINK_NE", "pos": [-137.75, -1.25, 18.599853515625], "rot0": [0.0, 28.916015625, 0.0], "driver": "static", "chunkGate": [-4, 0], "eventGate": 601, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800D036C (g_WorldObjectPose_HealthDrink2)", "src": ("map0_s02_events.c:222 (chunk(-4,0): !Get(EventFlag_M0S02_HealthDrink2=601) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink2)); pose g_WorldObjectPose_HealthDrink2 decoded VERBATIM from VIN/MAP0_S02.BIN (overlay base 0x800C9578, sym.map0_s02.txt:131 @0x800D036C): pos Q12 raw (-564224, -5120, 76185), rot raw (0x0000, 0x0149, 0x0000)")},
        {"object": "BULLET_N", "pos": [-182.875, 0.0, 19.474853515625], "rot0": [0.0, 61.962890625, 0.0], "driver": "static", "chunkGate": [-5, 0], "eventGate": 602, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800D0380 (g_WorldObjectPose_HandgunBullets)", "src": ("map0_s02_events.c:230 (chunk(-5,0): !Get(EventFlag_M0S02_HandgunBullets=602) WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets)); pose g_WorldObjectPose_HandgunBullets decoded VERBATIM from VIN/MAP0_S02.BIN (overlay base 0x800C9578, sym.map0_s02.txt:132 @0x800D0380): pos Q12 raw (-749056, 0, 79769), rot raw (0x0000, 0x02C1, 0x0000)")},
        {"object": "DRINK_NE", "pos": [-100.309814453125, -1.56982421875, 18.869873046875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-3, 0], "eventGate": 603, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800D0394 (g_WorldObjectPose_HealthDrink3)", "src": ("map0_s02_events.c:238 (chunk(-3,0): !Get(EventFlag_M0S02_HealthDrink3=603) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink3)); pose g_WorldObjectPose_HealthDrink3 decoded VERBATIM from VIN/MAP0_S02.BIN (overlay base 0x800C9578, sym.map0_s02.txt:133 @0x800D0394): pos Q12 raw (-410869, -6430, 77291), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "DRINK_NE", "pos": [-100.369873046875, -1.56982421875, 18.739990234375], "rot0": [0.0, 83.935546875, 0.0], "driver": "static", "chunkGate": [-3, 0], "eventGate": 604, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800D03A8 (g_WorldObjectPose_HealthDrink4)", "src": ("map0_s02_events.c:246 (chunk(-3,0): !Get(EventFlag_M0S02_HealthDrink4=604) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink4)); pose g_WorldObjectPose_HealthDrink4 decoded VERBATIM from VIN/MAP0_S02.BIN (overlay base 0x800C9578, sym.map0_s02.txt:134 @0x800D03A8): pos Q12 raw (-411115, -6430, 76759), rot raw (0x0000, 0x03BB, 0x0000)")},

    ],
    "MAP1_S00": [
        {"object": "PICT00_H", "pos": [133.294, -0.8614, 19.04], "rot0": [0.0, 162.6, 0.0], "driver": "static", "chunkGate": [3, 0], "src": ("map1_s00.c:796 (WorldObject_Init(&g_WorldObject9, \"PICT00_H\", 133.294f, -0.8614f, 19.04f,0.0f, 162.6f, 0.0f)); :959-961 (PLAYER_IN_MAP_CHUNK(3,0) ->WorldObjects_Add(&g_WorldObject9.object, &g_WorldObject9.position,&g_WorldObject9.rotation))")},
        {"object": "PAPER1_H", "pos": [133.63, -0.816, 17.089], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [3, 0], "src": ("map1_s00.c:797 (WorldObject_PlacementInit(&g_WorldObject1[0], \"PAPER1_H\", 133.63f,-0.816f, 17.089f)); :963-966 (chunk(3,0) loop i=0..5WorldObjects_Add(&g_WorldObject1[i].object, ..., &SVECTOR3_Zero))")},
        {"object": "NOTE_HID", "pos": [133.991, -0.8, 16.307], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [3, 0], "src": ("map1_s00.c:798 (WorldObject_PlacementInit(&g_WorldObject1[1], \"NOTE_HID\", 133.991f, -0.8f,16.307f)); :963-966 (same loop add)")},
        {"object": "TINORI1_", "pos": [133.6, -1.7, 16.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [3, 0], "src": ("map1_s00.c:799 (WorldObject_PlacementInit(&g_WorldObject1[2], \"TINORI1_\", 133.6f, -1.7f,16.0f)); :963-966 (same loop add)")},
        {"object": "TINORI2_", "pos": [133.6, -1.19, 18.2], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [3, 0], "src": ("map1_s00.c:800 (WorldObject_PlacementInit(&g_WorldObject1[3], \"TINORI2_\", 133.6f, -1.19f,18.2f)); :963-966 (same loop add)")},
        {"object": "TINORI3_", "pos": [134.486, -1.19, 18.2], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [3, 0], "src": ("map1_s00.c:801 (WorldObject_PlacementInit(&g_WorldObject1[4], \"TINORI3_\", 134.486f,-1.19f, 18.2f)); :963-966 (same loop add)")},
        {"object": "GRID2_HI", "pos": [134.4, -0.91, 17.9568], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [3, 0], "src": ("map1_s00.c:802 (WorldObject_PlacementInit(&g_WorldObject1[5], \"GRID2_HI\", 134.4f, -0.91f,17.9568f)); :963-966 (same loop add)")},
        {"object": "GOLD_HID", "pos": [-12.2, -1.0999, -67.88], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, -2], "eventGate": 71, "eventGatePolarity": "set", "src": ("map1_s00.c:803 (WorldObject_PlacementInit(&g_WorldObject2, \"GOLD_HID\", -12.2f, -1.0999f,-67.88f)); :843-852 (chunk(-1,-2): if Get(EventFlag_71)WorldObjects_Add(&g_WorldObject2.object, ...))")},
        {"object": "ANA3_HID", "pos": [-12.72, -1.0, -68.5999], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, -2], "eventGate": 71, "eventGatePolarity": "clear", "src": ("map1_s00.c:805 (WorldObject_PlacementInit(&g_WorldObject4, \"ANA3_HID\", -12.72f, -1.0f,-68.5999f)); :849-852 (else branch: WorldObjects_Add(&g_WorldObject4.object, ...))")},
        {"object": "SILVER_H", "pos": [-13.5198, -1.0999, -69.0999], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, -2], "eventGate": 72, "eventGatePolarity": "set", "src": ("map1_s00.c:804 (WorldObject_PlacementInit(&g_WorldObject3, \"SILVER_H\", -13.5198f,-1.0999f, -69.0999f)); :854-857 (chunk(-1,-2): if Get(EventFlag_72)WorldObjects_Add(&g_WorldObject3.object, ...))")},
        {"object": "ANA2_HID", "pos": [-12.7898, -1.0, -69.6199], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, -2], "eventGate": 72, "eventGatePolarity": "clear", "src": ("map1_s00.c:806 (WorldObject_PlacementInit(&g_WorldObject5, \"ANA2_HID\", -12.7898f, -1.0f,-69.6199f)); :858-861 (else branch: WorldObjects_Add(&g_WorldObject5.object, ...))")},
        {"object": "R_HIDE_I", "pos": [19.5799, 0.0, -18.3], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, -1], "eventGate": 72, "eventGatePolarity": "set", "src": ("map1_s00.c:808 (WorldObject_PlacementInit(&g_WorldObject6[1], \"R_HIDE_I\", 19.5799f, 0.0f,-18.3f)); :888-893 (chunk(0,-1): if Get(EventFlag_72)WorldObjects_Add(&g_WorldObject6[1].object, ...))")},
        {"object": "REDX_HID", "pos": [20.4568, -0.8345, -17.97], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, -1], "eventGate": 72, "eventGatePolarity": "clear", "src": ("map1_s00.c:807 (WorldObject_PlacementInit(&g_WorldObject6[0], \"REDX_HID\", 20.4568f,-0.8345f, -17.97f)); :895-898 (else branch: WorldObjects_Add(&g_WorldObject6[0].object,...))")},
        {"object": "G_HIDE_I", "pos": [19.5799, 0.0, -18.3], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, -1], "eventGate": 73, "eventGatePolarity": "set", "src": ("map1_s00.c:809 (WorldObject_PlacementInit(&g_WorldObject0, \"G_HIDE_I\", 19.5799f, 0.0f,-18.3f)); :900-903 (chunk(0,-1): if Get(EventFlag_73)WorldObjects_Add(&g_WorldObject0.object, ...)); also flickered during the boiler cutscenemap1_s00.c:666-676 (case 5 modulo 0.8499/0.45 timer add)")},
        {"object": "PAD_NEAR", "pos": [61.8531, -0.805, 140.6099], "rot0": [0.0, 92.9, 0.0], "driver": "static", "chunkGate": [1, 3], "src": ("map1_s00.c:810 (WorldObject_Init(&g_WorldObject7, g_CommonWorldObjectNames[1]=\"PAD_NEAR\",61.8531f, -0.805f, 140.6099f, 0.0f, 92.9f, 0.0f)); :883-886 (PLAYER_IN_MAP_CHUNK(1,3) ->WorldObjects_Add(&g_WorldObject7...))")},
        {"object": "MAP_HIDE", "pos": [96.9405, -0.3365, 21.0918], "rot0": [0.0, 66.8, 0.0], "driver": "static", "chunkGate": [2, 0], "eventGate": 67, "eventGatePolarity": "clear", "src": ("map1_s00.c:811 (WorldObject_Init(&g_WorldObject8, \"MAP_HIDE\", 96.9405f, -0.3365f,21.0918f, 0.0f, 66.8f, 0.0f)); :969-974 (chunk(2,0): if !Get(EventFlag_M1S00_PickupMap=67)WorldObjects_Add(&g_WorldObject8...))")},
        {"object": "BULLET_N", "pos": [59.72998046875, -0.5, 18.369873046875], "rot0": [0.0, 33.92578125, 0.0], "driver": "static", "chunkGate": [1, 0], "eventGate": 605, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800DD71C (g_WorldObjectPose_HandgunBullets0)", "src": ("map1_s00.c:977-982 (chunk(1,0): if !Get(EventFlag_M1S00_HandgunBullets0=605)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets0););pose g_WorldObjectPose_HandgunBullets0 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800DD71C+0x0): pos Q12 raw (244654, -2048, 75243), rot raw(0x0000,0x0182,0x0000)")},
        {"object": "BULLET_N", "pos": [103.0498046875, -0.5498046875, 139.0], "rot0": [0.0, 15.99609375, 0.0], "driver": "static", "chunkGate": [2, 3], "eventGate": 606, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800DD71C (g_WorldObjectPose_HandgunBullets1)", "src": ("map1_s00.c:985-990 (chunk(2,3): !Get(M1S00_HandgunBullets1=606) WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets1);); pose g_WorldObjectPose_HandgunBullets1 decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800DD71C+0x1): pos Q12 raw (422092, -2252,569344), rot raw (0x0000,0x00B6,0x0000)")},
        {"object": "BULLET_N", "pos": [141.199951171875, -0.68994140625, 105.099853515625], "rot0": [0.0, 9.931640625, 0.0], "driver": "static", "chunkGate": [3, 2], "eventGate": 607, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800DD71C (g_WorldObjectPose_HandgunBullets2)", "src": ("map1_s00.c:993-998 (chunk(3,2): !Get(M1S00_HandgunBullets2=607) WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets2);); pose g_WorldObjectPose_HandgunBullets2 decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800DD71C+0x2): pos Q12 raw (578355, -2826,430489), rot raw (0x0000,0x0071,0x0000)")},
        {"object": "DRINK_NE", "pos": [61.269775390625, -0.869873046875, 143.2998046875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [1, 3], "eventGate": 608, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800DD71C (g_WorldObjectPose_HealthDrink)", "src": ("map1_s00.c:1001-1006 (chunk(1,3): !Get(M1S00_HealthDrink=608) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink);); pose g_WorldObjectPose_HealthDrink decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800DD71C+0x3): pos Q12 raw (250961, -3563,586956), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "AIDKIT_N", "pos": [60.539794921875, -0.89990234375, 142.5], "rot0": [0.0, 14.94140625, 0.0], "driver": "static", "chunkGate": [1, 3], "eventGate": 609, "eventGatePolarity": "clear", "pickupId": "FirstAidKit", "poseBin": "0x800DD71C (g_WorldObjectPose_FirstAidKit)", "src": ("map1_s00.c:1009-1014 (chunk(1,3): !Get(M1S00_FirstAidKit=609) WorldObjects_CommonAdd(CommonPickupItemId_FirstAidKit, g_WorldObjectPose_FirstAidKit);); pose g_WorldObjectPose_FirstAidKit decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800DD71C+0x4): pos Q12 raw (247971, -3686,583680), rot raw (0x0000,0x00AA,0x0000)")},
    ],
    "MAP1_S01": [
        {"object": "PANELG_H", "pos": [-59.2, -1.0, 99.5], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, 2], "eventGate": 69, "eventGatePolarity": "clear", "eventGate2": 74, "eventGate2Polarity": "set", "src": ("map1_s01.c:1037 (WorldObject_ModelNameSet(&g_WorldObject_PanelgH, \"PANELG_H\")); :1039(Math_Vector3Set(&D_800DF080, Q12(-59.2f), Q12(-1.0f), Q12(99.5f))); :1072-1077(chunk(-2,2): if Get(EventFlag_74) && !Get(M1S01_PickupGoldMedallion=69)WorldObjects_Add(&g_WorldObject_PanelgH, &D_800DF080, &SVECTOR3_Zero))")},
        {"object": "HAND2_HI", "pos": [-59.2, -1.0, 99.5], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, 2], "eventGate": 74, "eventGatePolarity": "set", "src": ("map1_s01.c:1036 (WorldObject_ModelNameSet(&g_WorldObject_Hand2Hi, \"HAND2_HI\")); :1078(chunk(-2,2): if Get(EventFlag_74) WorldObjects_Add(&g_WorldObject_Hand2Hi, &D_800DF080,&SVECTOR3_Zero))")},
        {"object": "HAND_HID", "pos": [-59.2, -1.0, 99.5], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, 2], "eventGate": 74, "eventGatePolarity": "clear", "src": ("map1_s01.c:1035 (WorldObject_ModelNameSet(&g_WorldObject_HandHid, \"HAND_HID\")); :1080-1083(else: WorldObjects_Add(&g_WorldObject_HandHid, &D_800DF080, &SVECTOR3_Zero))")},
        {"object": "ACID_HID", "pos": [-101.2, -1.3, 100.3], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-3, 2], "eventGate": 68, "eventGatePolarity": "clear", "src": ("map1_s01.c:1041 (WorldObject_PosePositionInit(&g_WorldObject_AcidHid, \"ACID_HID\", -101.2f,-1.3f, 100.3f)); :1086-1091 (chunk(-3,2): if !Get(M1S01_PickupChemical=68)WorldObjects_Add(&g_WorldObject_AcidHid.object, ...))")},
        {"object": "FUTA1_HI", "pos": [-98.2798, -0.58, 19.93], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-3, 0], "eventGate": 71, "eventGatePolarity": "set", "src": ("map1_s01.c:1042 (WorldObject_PosePositionInit(&g_WorldObject_Futa1Hi, \"FUTA1_HI\",-98.2798f, -0.58f, 19.93f)); :1099-1104 (chunk(-3,0): if Get(EventFlag_71)WorldObjects_Add(&g_WorldObject_Futa1Hi.object, ...))")},
        {"object": "FUTA2_HI", "pos": [-99.44, -0.85, 19.93], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-3, 0], "eventGate": 71, "eventGatePolarity": "clear", "src": ("map1_s01.c:1043 (WorldObject_PosePositionInit(&g_WorldObject_Futa2Hi, \"FUTA2_HI\", -99.44f,-0.85f, 19.93f)); :1105-1108 (else: WorldObjects_Add(&g_WorldObject_Futa2Hi.object, ...))")},
        {"object": "HAKO_HID", "pos": [-58.81, -1.4, 18.0198], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, 0], "eventGate": 76, "eventGatePolarity": "set", "eventGate2": 77, "eventGate2Polarity": "clear", "src": ("map1_s01.c:1033 (WorldObject_PosePositionInit(&g_WorldObject_HakoHid, \"HAKO_HID\", -58.81f,-1.4f, 18.0198f)); :1094-1097 (chunk(-2,0) -> func_800D9EC4()); :1253-1256 (inside:else-if !Get(EventFlag_77) WorldObjects_Add(&g_WorldObject_HakoHid.object, ...) whileGet(76))")},
        {"object": "BULLET_N", "pos": [-61.0, -1.0, 102.7998046875], "rot0": [0.0, 17.9296875, 0.0], "driver": "static", "chunkGate": [-2, 2], "eventGate": 610, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800DD518 (g_WorldObjectPose_HandgunBullets0)", "src": ("map1_s01.c:1131-1137 (chunk(-2,2): !Get(M1S01_HandgunBullets0=610)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets0);); pose g_WorldObjectPose_HandgunBullets0decoded VERBATIM from VIN BIN (overlay base 0x800C9578, table addr 0x800DD518+0x0): posQ12 raw (-249856, -4096, 421068), rot raw (0x0000,0x00CC,0x0000)")},
        {"object": "AIDKIT_N", "pos": [-61.669921875, -0.75, 140.289794921875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, 3], "eventGate": 611, "eventGatePolarity": "clear", "pickupId": "FirstAidKit", "poseBin": "0x800DD518 (g_WorldObjectPose_FirstAidKit)", "src": ("map1_s01.c:1139-1146 (chunk(-2,3): !Get(M1S01_FirstAidKit=611) WorldObjects_CommonAdd(CommonPickupItemId_FirstAidKit, g_WorldObjectPose_FirstAidKit);); pose g_WorldObjectPose_FirstAidKit decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800DD518+0x1): pos Q12 raw (-252600, -3072,574627), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "DRINK_NE", "pos": [-142.199951171875, -0.699951171875, 145.989990234375], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-4, 3], "eventGate": 612, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800DD518 (g_WorldObjectPose_HealthDrink)", "src": ("map1_s01.c:1148-1154 (chunk(-4,3): !Get(M1S01_HealthDrink=612) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink);); pose g_WorldObjectPose_HealthDrink decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800DD518+0x2): pos Q12 raw (-582451, -2867,597975), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "BULLET_N", "pos": [-143.244873046875, 0.0, 21.202880859375], "rot0": [0.0, 92.98828125, 0.0], "driver": "static", "chunkGate": [-4, 0], "eventGate": 613, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800DD518 (g_WorldObjectPose_HandgunBullets1)", "src": ("map1_s01.c:1156-1162 (chunk(-4,0): !Get(M1S01_HandgunBullets1=613)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets1);); pose g_WorldObjectPose_HandgunBullets1decoded VERBATIM from VIN BIN (overlay base 0x800C9578, table addr 0x800DD518+0x3): posQ12 raw (-586731, 0, 86847), rot raw (0x0000,0x0422,0x0000)")},
        {"object": "BULLET_N", "pos": [-17.7998046875, -0.699951171875, 55.329833984375], "rot0": [0.0, 8.96484375, 0.0], "driver": "static", "chunkGate": [-1, 1], "eventGate": 614, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800DD518 (g_WorldObjectPose_HandgunBullets2)", "src": ("map1_s01.c:1164-1170 (chunk(-1,1): !Get(M1S01_HandgunBullets2=614)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets2);); pose g_WorldObjectPose_HandgunBullets2decoded VERBATIM from VIN BIN (overlay base 0x800C9578, table addr 0x800DD518+0x4): posQ12 raw (-72908, -2867, 226631), rot raw (0x0000,0x0066,0x0000)")},
    ],
    "MAP1_S02": [
        {"object": "KEY_HIDE", "pos": [-16.51, -0.11, -51.54], "rot0": [0.0, -19.3, 0.0], "driver": "static", "chunkGate": [-1, -2], "eventGate": 114, "eventGatePolarity": "clear", "eventGate2": 113, "eventGate2Polarity": "set", "src": ("map1_s02.c:1464 (WorldObject_Init(&g_WorldObject_KeyHide1, \"KEY_HIDE\", -16.51f, -0.11f,-51.54f, 0.0f, -19.3f, 0.0f)); :1537-1548 (chunk(-1,-2): if Get(M1S03_KeyDownTheDrain=113)&& !Get(M1S02_PickupClassroomKey=114) WorldObjects_Add(&g_WorldObject_KeyHide1...))")},
        {"object": "BOLL_HID", "pos": [100.124, -1.08, 101.166], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [2, 2], "eventGate": 110, "eventGatePolarity": "clear", "src": ("map1_s02.c:1465 (WorldObject_PlacementInit(&g_WorldObject_BollHid, \"BOLL_HID\", 100.124f,-1.08f, 101.166f)); :1588-1593 (chunk(2,2): if !Get(M1S02_PickupRubberBall=110)WorldObjects_Add(&g_WorldObject_BollHid.object, ..., &SVECTOR3_Zero))")},
        {"object": "GUN_HIDE", "pos": [17.8643, -0.04, 59.5135], "rot0": [0.0, -215.3, 0.0], "driver": "static", "chunkGate": [0, 1], "eventGate": 95, "eventGatePolarity": "clear", "src": ("map1_s02.c:1455 (WorldObject_Init(&g_WorldObject_GunHide, \"GUN_HIDE\", 17.8643f, -0.04f,59.5135f, 0.0f, -215.3f, 0.0f)); :1596-1601 (chunk(0,1): if !Get(M1S02_PickupShotgun=95)WorldObjects_Add(&g_WorldObject_GunHide...))")},
        {"object": "RING1_HI", "pos": [60.5, -1.04, -61.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [1, -2], "src": ("map1_s02.c:1456 (WorldObject_Init(&g_WorldObject_Ring1Hi, \"RING1_HI\", 60.5f, -1.04f,-61.0f, 0.0f, 0.0f, 0.0f)); :1616-1618 (chunk(1,-2):WorldObjects_Add(&g_WorldObject_Ring1Hi.object, &g_WorldObject_Ring1Hi.position,&g_WorldObject_Ring1Hi.rotation))")},
        {"object": "RING2_HI", "pos": [60.5, -1.04, -59.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [1, -2], "src": ("map1_s02.c:1457 (WorldObject_Init(&g_WorldObject_Ring2Hi, \"RING2_HI\", 60.5f, -1.04f,-59.0f, 0.0f, 0.0f, 0.0f)); :1619 (same block add)")},
        {"object": "KEY_HIDE", "pos": [139.199, -0.8753, 99.3733], "rot0": [0.0, 46.2, 0.0], "driver": "static", "chunkGate": [3, 2], "eventGate": 93, "eventGatePolarity": "clear", "src": ("map1_s02.c:1461 (WorldObject_Init(&g_WorldObject_KeyHide, \"KEY_HIDE\", 139.199f, -0.8753f,99.3733f, 0.0f, 46.2f, 0.0f)); :1652-1657 (chunk(3,2): if !Get(M1S02_PickupPictureCard=93)WorldObjects_Add(&g_WorldObject_KeyHide...))")},
        {"object": "PHONE3_H", "pos": [18.974, -0.9, 143.515], "rot0": [0.0, -78.3, 0.0], "driver": "static", "chunkGate": [0, 3], "eventGate": 99, "eventGatePolarity": "clear", "src": ("map1_s02.c:1462 (WorldObject_Init(&g_WorldObject_Phone3H, \"PHONE3_H\", 18.974f, -0.9f,143.515f, 0.0f, -78.3f, 0.0f)); :1660-1666 (chunk(0,3): if !Get(EventFlag_99)WorldObjects_Add(&g_WorldObject_Phone3H...))")},
        {"object": "PHONE2_H", "pos": [18.974, -0.9, 143.515], "rot0": [0.0, -78.3, 0.0], "driver": "static", "chunkGate": [0, 3], "eventGate": 99, "eventGatePolarity": "clear", "src": ("map1_s02.c:1463 (WorldObject_Init(&g_WorldObject_Phone2H, \"PHONE2_H\", 18.974f, -0.9f,143.515f, 0.0f, -78.3f, 0.0f)); :1665 (same block add)")},
        {"object": "PAD_NEAR", "pos": [60.14, -0.902, 141.763], "rot0": [0.0, 92.4, 0.0], "driver": "static", "chunkGate": [1, 3], "src": ("map1_s02.c:1466 (WorldObject_Init(&g_WorldObjectB, g_CommonWorldObjectNames[1]=\"PAD_NEAR\",60.14f, -0.902f, 141.763f, 0.0f, 92.4f, 0.0f)); :1669-1672 (chunk(1,3):WorldObjects_Add(&g_WorldObjectB.object, ...))")},
        {"object": "AMPULE_N", "pos": [19.0498046875, -1.0, -58.159912109375], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, -2], "eventGate": 615, "eventGatePolarity": "clear", "pickupId": "Ampoule", "poseBin": "0x800E1EEC (g_WorldObjectPose_Ampoule0)", "src": ("map1_s02.c:1681-1686 (chunk(0,-2): !Get(M1S02_Ampoule0=615) WorldObjects_CommonAdd(CommonPickupItemId_Ampoule, g_WorldObjectPose_Ampoule0);); pose g_WorldObjectPose_Ampoule0 decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800E1EEC+0x0): pos Q12 raw (78028, -4096,-238223), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "SHOT_NEA", "pos": [19.14990234375, -1.0, -57.72998046875], "rot0": [0.0, 15.99609375, 0.0], "driver": "static", "chunkGate": [0, -2], "eventGate": 616, "eventGatePolarity": "clear", "pickupId": "ShotgunShells", "poseBin": "0x800E1EEC (g_WorldObjectPose_ShotgunShells0)", "src": ("map1_s02.c:1689-1694 (chunk(0,-2): !Get(M1S02_ShotgunShells0=616) WorldObjects_CommonAdd(CommonPickupItemId_ShotgunShells, g_WorldObjectPose_ShotgunShells0);); pose g_WorldObjectPose_ShotgunShells0 decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800E1EEC+0x1): pos Q12 raw (78438, -4096,-236462), rot raw (0x0000,0x00B6,0x0000)")},
        {"object": "SHOT_NEA", "pos": [19.099853515625, -1.0, -57.39990234375], "rot0": [0.0, 22.939453125, 0.0], "driver": "static", "chunkGate": [0, -2], "eventGate": 617, "eventGatePolarity": "clear", "pickupId": "ShotgunShells", "poseBin": "0x800E1EEC (g_WorldObjectPose_ShotgunShells1)", "src": ("map1_s02.c:1697-1702 (chunk(0,-2): !Get(M1S02_ShotgunShells1=617) WorldObjects_CommonAdd(CommonPickupItemId_ShotgunShells, g_WorldObjectPose_ShotgunShells1);); pose g_WorldObjectPose_ShotgunShells1 decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800E1EEC+0x2): pos Q12 raw (78233, -4096,-235110), rot raw (0x0000,0x0105,0x0000)")},
        {"object": "AIDKIT_N", "pos": [98.199951171875, -0.5498046875, 140.099853515625], "rot0": [0.0, 16.962890625, 0.0], "driver": "static", "chunkGate": [2, 3], "eventGate": 618, "eventGatePolarity": "clear", "pickupId": "FirstAidKit", "poseBin": "0x800E1EEC (g_WorldObjectPose_FirstAidKit0)", "src": ("map1_s02.c:1705-1710 (chunk(2,3): !Get(M1S02_FirstAidKit0=618)WorldObjects_Add(g_CommonWorldObjects, &g_WorldObjectPose_FirstAidKit0.position, ...)); poseg_WorldObjectPose_FirstAidKit0 decoded VERBATIM from VIN BIN (overlay base 0x800C9578, tableaddr 0x800E1EEC+0x3): pos Q12 raw (402227, -2252, 573849), rot raw (0x0000,0x00C1,0x0000)")},
        {"object": "BULLET_N", "pos": [97.519775390625, -0.5498046875, 138.599853515625], "rot0": [0.0, 41.923828125, 0.0], "driver": "static", "chunkGate": [2, 3], "eventGate": 619, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800E1EEC (g_WorldObjectPose_HandgunBullets0)", "src": ("map1_s02.c:1713-1718 (chunk(2,3): !Get(M1S02_HandgunBullets0=619)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets0);); pose g_WorldObjectPose_HandgunBullets0decoded VERBATIM from VIN BIN (overlay base 0x800C9578, table addr 0x800E1EEC+0x4): posQ12 raw (399441, -2252, 567705), rot raw (0x0000,0x01DD,0x0000)")},
        {"object": "BULLET_N", "pos": [21.85986328125, -0.509765625, 141.89990234375], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, 3], "eventGate": 620, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800E1EEC (g_WorldObjectPose_HandgunBullets1)", "src": ("map1_s02.c:1721-1726 (chunk(0,3): !Get(M1S02_HandgunBullets1=620)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets1);); pose g_WorldObjectPose_HandgunBullets1decoded VERBATIM from VIN BIN (overlay base 0x800C9578, table addr 0x800E1EEC+0x5): posQ12 raw (89538, -2088, 581222), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "BULLET_N", "pos": [57.39990234375, -0.409912109375, 18.08984375], "rot0": [0.0, 12.919921875, 0.0], "driver": "static", "chunkGate": [1, 0], "eventGate": 621, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800E1EEC (g_WorldObjectPose_HandgunBullets2)", "src": ("map1_s02.c:1729-1734 (chunk(1,0): !Get(M1S02_HandgunBullets2=621)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets2);); pose g_WorldObjectPose_HandgunBullets2decoded VERBATIM from VIN BIN (overlay base 0x800C9578, table addr 0x800E1EEC+0x6): posQ12 raw (235110, -1679, 74096), rot raw (0x0000,0x0093,0x0000)")},
        {"object": "AMPULE_N", "pos": [97.56689453125, -0.553955078125, 18.07080078125], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [2, 0], "eventGate": 622, "eventGatePolarity": "clear", "pickupId": "Ampoule", "poseBin": "0x800E1EEC (g_WorldObjectPose_Ampoule1)", "src": ("map1_s02.c:1737-1742 (chunk(2,0): !Get(M1S02_Ampoule1=622) WorldObjects_CommonAdd(CommonPickupItemId_Ampoule, g_WorldObjectPose_Ampoule1);); pose g_WorldObjectPose_Ampoule1 decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800E1EEC+0x7): pos Q12 raw (399634, -2269,74018), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "DRINK_NE", "pos": [61.289794921875, -0.85986328125, 143.2998046875], "rot0": [0.0, 23.994140625, 0.0], "driver": "static", "chunkGate": [1, 3], "eventGate": 623, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800E1EEC (g_WorldObjectPose_HealthDrink0)", "src": ("map1_s02.c:1745-1750 (chunk(1,3): !Get(M1S02_HealthDrink0=623) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink0);); pose g_WorldObjectPose_HealthDrink0 decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800E1EEC+0x8): pos Q12 raw (251043, -3522,586956), rot raw (0x0000,0x0111,0x0000)")},
        {"object": "AIDKIT_N", "pos": [61.409912109375, -0.889892578125, 139.989990234375], "rot0": [0.0, 50.9765625, 0.0], "driver": "static", "chunkGate": [1, 3], "eventGate": 624, "eventGatePolarity": "clear", "pickupId": "FirstAidKit", "poseBin": "0x800E1EEC (g_WorldObjectPose_FirstAidKit1)", "src": ("map1_s02.c:1753-1758 (chunk(1,3): !Get(M1S02_FirstAidKit1=624)WorldObjects_Add(g_CommonWorldObjects, &g_WorldObjectPose_FirstAidKit1.position, ...)); poseg_WorldObjectPose_FirstAidKit1 decoded VERBATIM from VIN BIN (overlay base 0x800C9578, tableaddr 0x800E1EEC+0x9): pos Q12 raw (251535, -3645, 573399), rot raw (0x0000,0x0244,0x0000)")},
        {"object": "DRINK_NE", "pos": [109.5, -0.5498046875, 56.89990234375], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [2, 1], "eventGate": 625, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800E1EEC (g_WorldObjectPose_HealthDrink1)", "src": ("map1_s02.c:1761-1766 (chunk(2,1): !Get(M1S02_HealthDrink1=625) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink1);); pose g_WorldObjectPose_HealthDrink1 decoded VERBATIM fromVIN BIN (overlay base 0x800C9578, table addr 0x800E1EEC+0xA): pos Q12 raw (448512, -2252,233062), rot raw (0x0000,0x0000,0x0000)")},
    ],
    "MAP1_S03": [
        {"object": "BALL_HID", "pos": [-10.25, 0.2, -17.75], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, -1], "eventGate": 111, "eventGatePolarity": "set", "src": ("map1_s03.c:1591 (WorldObject_PlacementInit(&g_WorldObject6, \"BALL_HID\", -10.25f, 0.2f,-17.75f)); :1617-1624 (chunk(-1,-1): if Get(M1S02_UsedRubberBall=111)WorldObjects_Add(&g_WorldObject6.object, ..., &SVECTOR3_Zero))")},
        {"object": "KEY_HIDE", "pos": [-60.3184, -0.00732422, 20.23], "rot0": [0.0, 53.2, 5.3], "driver": "static", "chunkGate": [-2, 0], "eventGate": 108, "eventGatePolarity": "clear", "eventGate2": 107, "eventGate2Polarity": "set", "src": ("map1_s03.c:1598 (WorldObject_Init(&g_WorldObject7, \"KEY_HIDE\", -60.3184f, -0.00732422f,20.23f, 0.0f, 53.2f, 5.3f)); :1627-1634 (chunk(-2,0): if Get(EventFlag_107) &&!Get(M1S03_PickupLibraryReserveKey=108) WorldObjects_Add(&g_WorldObject7...))")},
        {"object": "HAKO1_HI", "pos": [-58.81, -1.4, 18.02], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, 0], "eventGate": 101, "eventGatePolarity": "set", "eventGate2": 102, "eventGate2Polarity": "set", "src": ("map1_s03.c:1596 (WorldObject_PlacementInit(&g_WorldObject3, \"HAKO1_HI\", -58.81f, -1.4f,18.02f)); added in the locker-open states: :1937-1940 (g_DeltaTime==0 branch,Get(101)&&Get(102)), :2104 (locker swing states 4/5), :2135 (afterM1S03_LockerOpened=103); func_800DE828 called from chunk(-2,0) :1627-1629")},
        {"object": "HAKO2_HI", "pos": [-61.0, -0.9, 20.97], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, 0], "eventGate": 105, "eventGatePolarity": "set", "src": ("map1_s03.c:1597 (WorldObject_PlacementInit(&g_WorldObject4, \"HAKO2_HI\", -61.0f, -0.9f,20.97f)); :1932-1935 (Get(105) branch), :1948-1990 (105&&!106 swing), :1991-1995 (106settled) \u2014 TOBIRA2_ family door states; func_800DE828 from chunk(-2,0)")},
        {"object": "SHOT_NEA", "pos": [-137.39990234375, -0.509765625, 98.199951171875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-4, 2], "eventGate": 626, "eventGatePolarity": "clear", "pickupId": "ShotgunShells", "poseBin": "0x800E2020 (g_WorldObjectPose_ShotgunShells0)", "src": ("map1_s03.c:1772-1778 (chunk(-4,2): !Get(M1S03_ShotgunShells0=626) WorldObjects_CommonAdd(CommonPickupItemId_ShotgunShells, g_WorldObjectPose_ShotgunShells0);); pose g_WorldObjectPose_ShotgunShells0 decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800E2020+0x0): pos Q12 raw (-562790, -2088,402227), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "BULLET_N", "pos": [-141.89990234375, -0.509765625, 144.369873046875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-4, 3], "eventGate": 627, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800E2020 (g_WorldObjectPose_HandgunBullets0)", "src": ("map1_s03.c:1780-1786 (chunk(-4,3): !Get(M1S03_HandgunBullets0=627)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets0);); pose g_WorldObjectPose_HandgunBullets0decoded VERBATIM from VIN BIN (overlay base 0x800C9578, table addr 0x800E2020+0x1): posQ12 raw (-581222, -2088, 591339), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "DRINK_NE", "pos": [-21.89990234375, -0.509765625, 62.7998046875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, 1], "eventGate": 628, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800E2020 (g_WorldObjectPose_HealthDrink0)", "src": ("map1_s03.c:1788-1794 (chunk(-1,1): !Get(M1S03_HealthDrink0=628) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink0);); pose g_WorldObjectPose_HealthDrink0 decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800E2020+0x2): pos Q12 raw (-89702, -2088,257228), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "BULLET_N", "pos": [-141.469970703125, 0.0, 60.08984375], "rot0": [0.0, 97.998046875, 0.0], "driver": "static", "chunkGate": [-4, 1], "eventGate": 629, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800E2020 (g_WorldObjectPose_HandgunBullets1)", "src": ("map1_s03.c:1796-1802 (chunk(-4,1): !Get(M1S03_HandgunBullets1=629)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets1);); pose g_WorldObjectPose_HandgunBullets1decoded VERBATIM from VIN BIN (overlay base 0x800C9578, table addr 0x800E2020+0x3): posQ12 raw (-579461, 0, 246128), rot raw (0x0000,0x045B,0x0000)")},
        {"object": "BULLET_N", "pos": [-141.2998046875, 0.0, 60.579833984375], "rot0": [0.0, 90.966796875, 0.0], "driver": "static", "chunkGate": [-4, 1], "eventGate": 630, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800E2020 (g_WorldObjectPose_HandgunBullets2)", "src": ("map1_s03.c:1804-1810 (chunk(-4,1): !Get(M1S03_HandgunBullets2=630)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets2);); pose g_WorldObjectPose_HandgunBullets2decoded VERBATIM from VIN BIN (overlay base 0x800C9578, table addr 0x800E2020+0x4): posQ12 raw (-578764, 0, 248135), rot raw (0x0000,0x040B,0x0000)")},
        {"object": "SHOT_NEA", "pos": [-141.759765625, 0.0, 60.509765625], "rot0": [0.0, 66.97265625, 0.0], "driver": "static", "chunkGate": [-4, 1], "eventGate": 631, "eventGatePolarity": "clear", "pickupId": "ShotgunShells", "poseBin": "0x800E2020 (g_WorldObjectPose_ShotgunShells1)", "src": ("map1_s03.c:1812-1818 (chunk(-4,1): !Get(M1S03_ShotgunShells1=631) WorldObjects_CommonAdd(CommonPickupItemId_ShotgunShells, g_WorldObjectPose_ShotgunShells1);) -- NOTE pickupId swap vs flag name, verbatim code; poseg_WorldObjectPose_ShotgunShells1 decoded VERBATIM from VIN BIN (overlay base 0x800C9578, tableaddr 0x800E2020+0x5): pos Q12 raw (-580648, 0, 247848), rot raw (0x0000,0x02FA,0x0000)")},
        {"object": "BULLET_N", "pos": [-58.579833984375, -0.89990234375, 140.06982421875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, 3], "eventGate": 632, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800E2020 (g_WorldObjectPose_HandgunBullets3)", "src": ("map1_s03.c:1820-1826 (chunk(-2,3): !Get(M1S03_HandgunBullets3=632)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets3);) -- NOTE pickupId swap vs flagname, verbatim code; pose g_WorldObjectPose_HandgunBullets3 decoded VERBATIM from VIN BIN(overlay base 0x800C9578, table addr 0x800E2020+0x6): pos Q12 raw (-239943, -3686,573726), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "DRINK_NE", "pos": [-96.89990234375, -0.5498046875, 63.099853515625], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-3, 1], "eventGate": 633, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800E2020 (g_WorldObjectPose_HealthDrink1)", "src": ("map1_s03.c:1828-1834 (chunk(-3,1): !Get(M1S03_HealthDrink1=633) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink1);); pose g_WorldObjectPose_HealthDrink1 decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800E2020+0x7): pos Q12 raw (-396902, -2252,258457), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "DRINK_NE", "pos": [-48.5, -0.5498046875, 56.7998046875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, 1], "eventGate": 634, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800E2020 (g_WorldObjectPose_HealthDrink2)", "src": ("map1_s03.c:1836-1842 (chunk(-2,1): !Get(M1S03_HealthDrink2=634) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink2);); pose g_WorldObjectPose_HealthDrink2 decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800E2020+0x8): pos Q12 raw (-198656, -2252,232652), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "AIDKIT_N", "pos": [-101.829833984375, -1.7099609375, 138.619873046875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-3, 3], "eventGate": 635, "eventGatePolarity": "clear", "pickupId": "FirstAidKit", "poseBin": "0x800E2020 (g_WorldObjectPose_FirstAidKit)", "src": ("map1_s03.c:1844-1850 (chunk(-3,3): !Get(M1S03_FirstAidKit=635) WorldObjects_CommonAdd(CommonPickupItemId_FirstAidKit, g_WorldObjectPose_FirstAidKit);); pose g_WorldObjectPose_FirstAidKit decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800E2020+0x9): pos Q12 raw (-417095, -7004,567787), rot raw (0x0000,0x0000,0x0000)")},
    ],
    "MAP1_S06": [
        {"object": "REDX_HID", "pos": [20.4568, -0.8345, -17.97], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, -1], "src": ("map1_s06.c:482 (WorldObject_PosePositionInit(&D_800DAF84, \"REDX_HID\", 20.4568f, -0.8345f,-17.97f)); :517-520 (PLAYER_IN_MAP_CHUNK(0,-1): WorldObjects_Add(&D_800DAF84.object, ...,&SVECTOR3_Zero))")},
        {"object": "KEY_HIDE", "pos": [20.9021, -0.002, -17.26], "rot0": [0.0, -37.45, 0.0], "driver": "static", "chunkGate": [0, -1], "eventGate": 137, "eventGatePolarity": "clear", "src": ("map1_s06.c:483 (WorldObject_Init(&D_800DAFB4, \"KEY_HIDE\", 20.9021f, -0.002f, -17.26f,0.0f, -37.45f, 0.0f)); :521-524 (chunk(0,-1): if !Get(M1S06_PickupKGordonKey=137)WorldObjects_Add(&D_800DAFB4...))")},
        {"object": "PAD_NEAR", "pos": [61.8531, -0.805, 140.61], "rot0": [0.0, 92.9, 0.0], "driver": "static", "chunkGate": [1, 3], "src": ("map1_s06.c:489 (WorldObject_Init(&D_800DAFF4, g_CommonWorldObjectNames[1]=\"PAD_NEAR\",61.8531f, -0.805f, 140.61f, 0, 92.9f, 0.0f)); :512-515 (PLAYER_IN_MAP_CHUNK(1,3):WorldObjects_Add(&D_800DAFF4.object, ...))")},
        {"object": "PICT00_H", "pos": [133.294, -0.8614, 19.04], "rot0": [0.0, 162.6, 0.0], "driver": "static", "chunkGate": [3, 0], "src": ("map1_s06.c:490 (WorldObject_Init(&D_800DB024, \"PICT00_H\", 133.294f, -0.8614f, 19.04f,0.0f, 162.6f, 0.0f)); :578-581 (PLAYER_IN_MAP_CHUNK(3,0):WorldObjects_Add(&D_800DB024.object, ...))")},
        {"object": "MAP_HIDE", "pos": [96.9405, -0.3365, 21.092], "rot0": [0.0, 66.8, 0.0], "driver": "static", "chunkGate": [2, 0], "eventGate": 67, "eventGatePolarity": "clear", "src": ("map1_s06.c:491 (WorldObject_Init(&D_800DB064, \"MAP_HIDE\", 96.9405f, -0.3365f, 21.092f,0.0f, 66.8f, 0.0f)); :504-510 (chunk(2,0): if !Get(M1S00_PickupMap=67)WorldObjects_Add(&D_800DB064...))")},
    ],
    "MAP2_S00": [
        {"object": "SKB2_NEA", "pos": [-186.68, -0.483, 300.829], "rot0": [4.1, -74.05, -9.5], "driver": "static", "chunkGate": [-5, 7], "eventGate": 147, "eventGatePolarity": "clear", "src": ("map2_s00.c:2020 (WorldObject_Init(&g_WorldObject1, \"SKB2_NEA\", -186.68f, -0.483f,300.829f, 4.1f, -74.05f, -9.5f)); :2122-2126 (case MAP_CHUNK_CELL(-5,7): if!Get(EventFlag_147) WorldObjects_Add(&g_WorldObject1...))")},
        {"object": "IRONPIPE", "pos": [-187.591, -0.093, 300.271], "rot0": [4.4, 36.8, 2.9], "driver": "static", "chunkGate": [-5, 7], "eventGate": 161, "eventGatePolarity": "clear", "src": ("map2_s00.c:2019 (WorldObject_Init(&g_WorldObject_IronPipe, \"IRONPIPE\", -187.591f, -0.093f,300.271f, 4.4f, 36.8f, 2.9f)); :2128-2131 (case MAP_CHUNK_CELL(-5,7): if!Get(M2S00_PickupSteelPipe=161) WorldObjects_Add(&g_WorldObject_IronPipe...))")},
        {"object": "PPR1_NEA", "pos": [-154.56, 0.0, 1.78], "rot0": [0.0, -51.7, 0.0], "driver": "static", "chunkGate": [-4, "0|-1"], "eventGate": 148, "eventGatePolarity": "clear", "src": ("map2_s00.c:2021 (WorldObject_Init(&g_WorldObject2, \"PPR1_NEA\", -154.56f, 0.0f, 1.78f,0.0f, -51.7f, 0.0f)); :2134-2140 (case MAP_CHUNK_CELL(-4,0)/(-4,-1): if!Get(M2S00_DogHouseNoteFound=148) WorldObjects_Add(&g_WorldObject2...))")},
        {"object": "PPR2_NEA", "pos": [-154.6, 0.0, 2.22], "rot0": [0.0, 74.3, 0.0], "driver": "static", "chunkGate": [-4, "0|-1"], "eventGate": 148, "eventGatePolarity": "clear", "src": ("map2_s00.c:2022 (WorldObject_Init(&g_WorldObject3, \"PPR2_NEA\", -154.6f, 0.0f, 2.22f, 0.0f,74.3f, 0.0f)); :2139 (same case block add)")},
        {"object": "MAP_NEAR", "pos": [-43.694, -3.1824, 345.764], "rot0": [6.7, 6.1, 0.0], "driver": "static", "chunkGate": [-2, 8], "eventGate": 171, "eventGatePolarity": "clear", "src": ("map2_s00.c:2061 (WorldObject_Init(&g_WorldObject8, \"MAP_NEAR\", -43.694f, -3.1824f,345.764f, 6.7f, 6.1f, 0.0f)); :2143-2150 (case MAP_CHUNK_CELL(-2,8): if!Get(M2S00_PickupMap=171) WorldObjects_Add(&g_WorldObject8...))")},
        {"object": "PAD_NEAR", "pos": [117.681641, -1.01, 216.263], "rot0": [0.0, 193.51, 0.0], "driver": "static", "chunkGate": ["2|3", 5], "src": ("map2_s00.c:2055-2057 (WorldObject_ModelNameSet(&D_800F56EC, g_CommonWorldObjectNames[1]);WorldObject_PoseInit(&D_800F570C, 117.681641f, -1.01f, 216.263f, 0.0f, 193.51f, 0.0f));:2213-2231 (case MAP_CHUNK_CELL(2,5)/(3,5): WorldObjects_Add(&D_800F56EC,&D_800F570C.position, &D_800F570C.rotation))")},
        {"object": "PAD_NEAR", "pos": [116.3013, -0.905, 299.1139], "rot0": [0.0, 84.56, 0.0], "driver": "static", "chunkGate": ["2|3", 7], "src": ("map2_s00.c:2058 (WorldObject_PoseInit(&D_800F572C, 116.3013f, -0.905f, 299.1139f, 0.0f,84.56f, 0.0f)); :2254-2257 (case MAP_CHUNK_CELL(2,7)/(3,7): WorldObjects_Add(&D_800F56EC,&D_800F572C.position, &D_800F572C.rotation))")},
        {"object": "PAD_NEAR", "pos": [-44.234, -3.453, 345.2], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [-2, 8], "src": ("map2_s00.c:2059 (WorldObject_PoseInit(&D_800F574C, -44.234f, -3.453f, 345.2f, 0.0f,180.0f, 0.0f)); :2152 (case MAP_CHUNK_CELL(-2,8): WorldObjects_Add(&D_800F56EC,&D_800F574C.position, &D_800F574C.rotation))")},
        {"object": "JO0A_HID", "pos": [111.94, -0.81, 216.25], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": ["2|3", 5], "eventGate": 154, "eventGatePolarity": "clear", "src": ("map2_s00.c:2023 (WorldObject_PlacementInit(&g_WorldObjectB[0], \"JO0A_HID\", 111.94f,-0.81f, 216.25f)); :2215-2218 (case MAP_CHUNK_CELL(2,5)/(3,5): if!Get(M2S00_LockOfLionOpen=154) WorldObjects_Add(&g_WorldObjectB->object, ...))")},
        {"object": "JO0B_HID", "pos": [111.94, -0.57, 216.25], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": ["2|3", 5], "eventGate": 155, "eventGatePolarity": "clear", "src": ("map2_s00.c:2024 (WorldObject_PlacementInit(&g_WorldObjectB[1], \"JO0B_HID\", 111.94f,-0.57f, 216.25f)); :2220-2223 (same case: if !Get(M2S00_LockOfWoodmanOpen=155)WorldObjects_Add(&g_WorldObjectB[1]...))")},
        {"object": "JO0C_HID", "pos": [111.94, -0.32, 216.25], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": ["2|3", 5], "eventGate": 156, "eventGatePolarity": "clear", "src": ("map2_s00.c:2025 (WorldObject_PlacementInit(&g_WorldObjectB[2], \"JO0C_HID\", 111.94f,-0.32f, 216.25f)); :2225-2228 (same case: if !Get(M2S00_LockOfScarecrowOpen=156)WorldObjects_Add(&g_WorldObjectB[2]...))")},
        {"object": "KEY_HIDE", "pos": [185.76, -0.59, 116.12], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [4, 2], "eventGate": 150, "eventGatePolarity": "clear", "src": ("map2_s00.c:2026 (WorldObject_Init(&g_WorldObject4[0], \"KEY_HIDE\", 185.76f, -0.59f,116.12f, 0.0f, 0.0f, 0.0f)); :2233-2238 (case MAP_CHUNK_CELL(4,2): if!Get(M2S00_PickupKeyOfLion=150) WorldObjects_Add(&g_WorldObject4[0]...))")},
        {"object": "KEY_NEAR", "pos": [-190.42, 0.0, 376.63], "rot0": [0.0, 58.5, 0.0], "driver": "static", "chunkGate": [-5, 9], "eventGate": 151, "eventGatePolarity": "clear", "src": ("map2_s00.c:2027 (WorldObject_Init(&g_WorldObject4[1], \"KEY_NEAR\", -190.42f, 0.0f, 376.63f,0.0f, 58.5f, 0.0f)); :2240-2245 (case MAP_CHUNK_CELL(-5,9): if!Get(M2S00_PickupKeyOfWoodman=151) WorldObjects_Add(&g_WorldObject4[1]...))")},
        {"object": "KEY_NEAR", "pos": [99.4, -0.35, -33.26], "rot0": [1.6, 0.0, 0.9], "driver": "static", "chunkGate": [2, -1], "eventGate": 152, "eventGatePolarity": "clear", "src": ("map2_s00.c:2028 (WorldObject_Init(&g_WorldObject4[2], \"KEY_NEAR\", 99.4f, -0.35f, -33.26f,1.6f, 0.0f, 0.9f)); :2247-2252 (case MAP_CHUNK_CELL(2,-1): if!Get(M2S00_PickupKeyOfScarecrow=152) WorldObjects_Add(&g_WorldObject4[2]...))")},
        {"object": "DRILL_NE", "pos": [236.7151, -0.281, 345.046], "rot0": [2.8, 7.5, -180.5], "driver": "static", "chunkGate": [5, 8], "eventGate": 64, "eventGatePolarity": "clear", "src": ("map2_s00.c:2017 (WorldObject_Init(&g_WorldObject_RockDrill, \"DRILL_NE\", 236.7151f,-0.281f, 345.046f, 2.8f, 7.5f, -180.5f)); :2288-2308 (case MAP_CHUNK_CELL(5,8): if!Get(M2S00_PickupRockDrill=64) WorldObjects_Add(&g_WorldObject_RockDrill...) +Savegame_EventFlagSet(EventFlag_66))")},
        {"object": "CHAINSAW", "pos": [-82.3, -0.7, -91.6], "rot0": [-17.0, 18.1, -7.22], "driver": "static", "chunkGate": ["-3|-2", -3], "eventGate": 63, "eventGatePolarity": "clear", "src": ("map2_s00.c:2018 (WorldObject_Init(&g_WorldObject_Chainsaw, \"CHAINSAW\", -82.3f, -0.7f,-91.6f, -17.0f, 18.1f, -7.22f)); :2360-2371 (case MAP_CHUNK_CELL(-3,-3)/(-2,-3): if!Get(M2S00_PickupChainsaw=63) WorldObjects_Add(&g_WorldObject_Chainsaw...) +Savegame_EventFlagSet(EventFlag_65))")},
        {"object": "AIDKIT_N", "pos": [-62.519775390625, 0.0, -32.509765625], "rot0": [0.0, 155.91796875, 0.0], "driver": "static", "chunkGate": [-2, -1], "eventGate": 636, "eventGatePolarity": "clear", "pickupId": "FirstAidKit", "poseBin": "0x800F1A28 (g_WorldObjectPose_FirstAidKit0)", "src": ("map2_s00.c:2411-2416 (PLAYER_IN_MAP_CHUNK(-2,-1): if !Get(M2S00_FirstAidKit0=636)WorldObjects_CommonAdd(CommonPickupItemId_FirstAidKit, g_WorldObjectPose_FirstAidKit0);); poseg_WorldObjectPose_FirstAidKit0 decoded VERBATIM from VIN BIN (overlay base 0x800C9578, tableaddr 0x800F1A28+0x0): pos Q12 raw (-256081, 0, -133160), rot raw (0x0000,0x06EE,0x0000)")},
        {"object": "BULLET_N", "pos": [55.599853515625, 0.0, -34.849853515625], "rot0": [0.0, 8.96484375, 0.0], "driver": "static", "chunkGate": [1, -1], "eventGate": 637, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800F1A28 (g_WorldObjectPose_HandgunBullets0)", "src": ("map2_s00.c:2419-2424 (PLAYER_IN_MAP_CHUNK(1,-1): if !Get(M2S00_HandgunBullets0=637)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets0););pose g_WorldObjectPose_HandgunBullets0 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x1): pos Q12 raw (227737, 0, -142745), rot raw(0x0000,0x0066,0x0000)")},
        {"object": "BULLET_N", "pos": [55.2998046875, 0.0, -34.64990234375], "rot0": [0.0, 18.984375, 0.0], "driver": "static", "chunkGate": [1, -1], "eventGate": 638, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800F1A28 (g_WorldObjectPose_HandgunBullets1)", "src": ("map2_s00.c:2427-2432 (PLAYER_IN_MAP_CHUNK(1,-1): if !Get(M2S00_HandgunBullets1=638)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets1););pose g_WorldObjectPose_HandgunBullets1 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x2): pos Q12 raw (226508, 0, -141926), rot raw(0x0000,0x00D8,0x0000)")},
        {"object": "DRINK_NE", "pos": [98.85986328125, -1.14990234375, -35.5498046875], "rot0": [0.0, 107.9296875, 0.0], "driver": "static", "chunkGate": [2, -1], "eventGate": 639, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800F1A28 (g_WorldObjectPose_HealthDrink0)", "src": ("map2_s00.c:2435-2440 (PLAYER_IN_MAP_CHUNK(2,-1): if !Get(M2S00_HealthDrink0=639)WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink0);); poseg_WorldObjectPose_HealthDrink0 decoded VERBATIM from VIN BIN (overlay base 0x800C9578, tableaddr 0x800F1A28+0x3): pos Q12 raw (404930, -4710, -145612), rot raw (0x0000,0x04CC,0x0000)")},
        {"object": "BULLET_N", "pos": [96.81982421875, 0.0, -128.39990234375], "rot0": [0.0, 27.94921875, 0.0], "driver": "static", "chunkGate": [2, -4], "eventGate": 640, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800F1A28 (g_WorldObjectPose_HandgunBullets2)", "src": ("map2_s00.c:2443-2448 (PLAYER_IN_MAP_CHUNK(2,-4): if !Get(M2S00_HandgunBullets2=640)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets2););pose g_WorldObjectPose_HandgunBullets2 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x4): pos Q12 raw (396574, 0, -525926), rot raw(0x0000,0x013E,0x0000)")},
        {"object": "SHOT_NEA", "pos": [96.39990234375, 0.0, -129.2998046875], "rot0": [0.0, 23.994140625, 0.0], "driver": "static", "chunkGate": [2, -4], "eventGate": 641, "eventGatePolarity": "clear", "pickupId": "ShotgunShells", "poseBin": "0x800F1A28 (g_WorldObjectPose_ShotgunShells0)", "src": ("map2_s00.c:2451-2456 (PLAYER_IN_MAP_CHUNK(2,-4): if !Get(M2S00_ShotgunShells0=641)WorldObjects_CommonAdd(CommonPickupItemId_ShotgunShells, g_WorldObjectPose_ShotgunShells0););pose g_WorldObjectPose_ShotgunShells0 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x5): pos Q12 raw (394854, 0, -529612), rot raw(0x0000,0x0111,0x0000)")},
        {"object": "DRINK_NE", "pos": [112.81982421875, -1.0, 219.2099609375], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [2, 5], "eventGate": 642, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800F1A28 (g_WorldObjectPose_HealthDrink1)", "src": ("map2_s00.c:2459-2464 (PLAYER_IN_MAP_CHUNK(2,5): if !Get(M2S00_HealthDrink1=642)WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink1);); poseg_WorldObjectPose_HealthDrink1 decoded VERBATIM from VIN BIN (overlay base 0x800C9578, tableaddr 0x800F1A28+0x6): pos Q12 raw (462110, -4096, 897884), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "BULLET_N", "pos": [117.591796875, -0.909912109375, 219.434814453125], "rot0": [0.0, 29.970703125, 0.0], "driver": "static", "chunkGate": [2, 5], "eventGate": 643, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800F1A28 (g_WorldObjectPose_HandgunBullets3)", "src": ("map2_s00.c:2467-2472 (PLAYER_IN_MAP_CHUNK(2,5): if !Get(M2S00_HandgunBullets3=643)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets3););pose g_WorldObjectPose_HandgunBullets3 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x7): pos Q12 raw (481656, -3727, 898805), rot raw(0x0000,0x0155,0x0000)")},
        {"object": "BULLET_N", "pos": [115.719970703125, -1.0, 216.309814453125], "rot0": [0.0, 59.94140625, 0.0], "driver": "static", "chunkGate": [2, 5], "eventGate": 644, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800F1A28 (g_WorldObjectPose_HandgunBullets4)", "src": ("map2_s00.c:2475-2480 (PLAYER_IN_MAP_CHUNK(2,5): if !Get(M2S00_HandgunBullets4=644)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets4););pose g_WorldObjectPose_HandgunBullets4 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x8): pos Q12 raw (473989, -4096, 886005), rot raw(0x0000,0x02AA,0x0000)")},
        {"object": "BULLET_N", "pos": [112.832763671875, -1.0, 299.10888671875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [2, 7], "eventGate": 645, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800F1A28 (g_WorldObjectPose_HandgunBullets5)", "src": ("map2_s00.c:2483-2488 (PLAYER_IN_MAP_CHUNK(2,7): if !Get(M2S00_HandgunBullets5=645)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets5););pose g_WorldObjectPose_HandgunBullets5 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x9): pos Q12 raw (462163, -4096, 1225150), rot raw(0x0000,0x0000,0x0000)")},
        {"object": "BULLET_N", "pos": [115.14794921875, -1.0, 296.364990234375], "rot0": [0.0, 12.919921875, 0.0], "driver": "static", "chunkGate": [2, 7], "eventGate": 646, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800F1A28 (g_WorldObjectPose_HandgunBullets6)", "src": ("map2_s00.c:2491-2496 (PLAYER_IN_MAP_CHUNK(2,7): if !Get(M2S00_HandgunBullets6=646)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets6););pose g_WorldObjectPose_HandgunBullets6 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0xA): pos Q12 raw (471646, -4096, 1213911), rot raw(0x0000,0x0093,0x0000)")},
        {"object": "BULLET_N", "pos": [-249.25, -0.14990234375, 144.5], "rot0": [0.0, 59.94140625, 0.0], "driver": "static", "chunkGate": [-7, 3], "eventGate": 647, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800F1A28 (g_WorldObjectPose_HandgunBullets7)", "src": ("map2_s00.c:2499-2504 (PLAYER_IN_MAP_CHUNK(-7,3): if !Get(M2S00_HandgunBullets7=647)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets7););pose g_WorldObjectPose_HandgunBullets7 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0xB): pos Q12 raw (-1020928, -614, 591872), rot raw(0x0000,0x02AA,0x0000)")},
        {"object": "BULLET_N", "pos": [185.2998046875, 0.0, 114.7998046875], "rot0": [0.0, 24.9609375, 0.0], "driver": "static", "chunkGate": [4, 2], "eventGate": 648, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800F1A28 (g_WorldObjectPose_HandgunBullets8)", "src": ("map2_s00.c:2507-2512 (PLAYER_IN_MAP_CHUNK(4,2): if !Get(M2S00_HandgunBullets8=648)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets8););pose g_WorldObjectPose_HandgunBullets8 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0xC): pos Q12 raw (758988, 0, 470220), rot raw(0x0000,0x011C,0x0000)")},
        {"object": "DRINK_NE", "pos": [-41.64990234375, -3.099853515625, 347.10986328125], "rot0": [0.0, 125.947265625, 0.0], "driver": "static", "chunkGate": [-2, 8], "eventGate": 649, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800F1A28 (g_WorldObjectPose_HealthDrink2)", "src": ("map2_s00.c:2515-2520 (PLAYER_IN_MAP_CHUNK(-2,8): if !Get(M2S00_HealthDrink2=649)WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink2););pose g_WorldObjectPose_HealthDrink2 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0xD): pos Q12 raw (-170598, -12697, 1421762), rot raw(0x0000,0x0599,0x0000)")},
        {"object": "DRINK_NE", "pos": [-248.849853515625, -0.14990234375, 145.224853515625], "rot0": [0.0, 19.951171875, 0.0], "driver": "static", "chunkGate": [-7, 3], "eventGate": 650, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800F1A28 (g_WorldObjectPose_HealthDrink3)", "src": ("map2_s00.c:2523-2528 (PLAYER_IN_MAP_CHUNK(-7,3): if !Get(M2S00_HealthDrink3=650)WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink3););pose g_WorldObjectPose_HealthDrink3 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0xE): pos Q12 raw (-1019289, -614, 594841), rot raw(0x0000,0x00E3,0x0000)")},
        {"object": "DRINK_NE", "pos": [-176.844970703125, 0.0, -31.845947265625], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-5, -1], "eventGate": 651, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800F1A28 (g_WorldObjectPose_HealthDrink4)", "src": ("map2_s00.c:2531-2536 (PLAYER_IN_MAP_CHUNK(-5,-1): if !Get(M2S00_HealthDrink4=651)WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink4););pose g_WorldObjectPose_HealthDrink4 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0xF): pos Q12 raw (-724357, 0, -130441), rot raw(0x0000,0x0000,0x0000)")},
        {"object": "BULLET_N", "pos": [-186.344970703125, 0.0, -55.8408203125], "rot0": [0.0, 31.9921875, 0.0], "driver": "static", "chunkGate": [-5, -2], "eventGate": 652, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800F1A28 (g_WorldObjectPose_HandgunBullets9)", "src": ("map2_s00.c:2539-2544 (PLAYER_IN_MAP_CHUNK(-5,-2): if !Get(M2S00_HandgunBullets9=652)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets9););pose g_WorldObjectPose_HandgunBullets9 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x10): pos Q12 raw (-763269, 0, -228724), rot raw(0x0000,0x016C,0x0000)")},
        {"object": "DRINK_NE", "pos": [-71.5078125, -0.6298828125, -188.65283203125], "rot0": [0.0, 14.94140625, 0.0], "driver": "static", "chunkGate": [-2, -5], "eventGate": 653, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800F1A28 (g_WorldObjectPose_HealthDrink5)", "src": ("map2_s00.c:2547-2552 (PLAYER_IN_MAP_CHUNK(-2,-5): if !Get(M2S00_HealthDrink5=653)WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink5););pose g_WorldObjectPose_HealthDrink5 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x11): pos Q12 raw (-292896, -2580, -772722), rot raw(0x0000,0x00AA,0x0000)")},
        {"object": "BULLET_N", "pos": [-58.455810546875, 0.0, -146.434814453125], "rot0": [0.0, 36.9140625, 0.0], "driver": "static", "chunkGate": [-2, -4], "eventGate": 654, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800F1A28 (g_WorldObjectPose_HandgunBullets10)", "src": ("map2_s00.c:2555-2560 (PLAYER_IN_MAP_CHUNK(-2,-4): if !Get(M2S00_HandgunBullets10=654)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets10););pose g_WorldObjectPose_HandgunBullets10 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x12): pos Q12 raw (-239435, 0, -599797), rot raw(0x0000,0x01A4,0x0000)")},
        {"object": "DRINK_NE", "pos": [-97.428955078125, -1.099853515625, -51.616943359375], "rot0": [0.0, 126.9140625, 0.0], "driver": "static", "chunkGate": [-3, -2], "eventGate": 655, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800F1A28 (g_WorldObjectPose_HealthDrink6)", "src": ("map2_s00.c:2563-2568 (PLAYER_IN_MAP_CHUNK(-3,-2): if !Get(M2S00_HealthDrink6=655)WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink6););pose g_WorldObjectPose_HealthDrink6 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x13): pos Q12 raw (-399069, -4505, -211423), rot raw(0x0000,0x05A4,0x0000)")},
        {"object": "DRINK_NE", "pos": [-97.907958984375, -1.0, -131.2998046875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-3, -4], "eventGate": 656, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800F1A28 (g_WorldObjectPose_HealthDrink7)", "src": ("map2_s00.c:2571-2576 (PLAYER_IN_MAP_CHUNK(-3,-4): if !Get(M2S00_HealthDrink7=656)WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink7););pose g_WorldObjectPose_HealthDrink7 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x14): pos Q12 raw (-401031, -4096, -537804), rot raw(0x0000,0x0000,0x0000)")},
        {"object": "DRINK_NE", "pos": [144.10498046875, -0.761962890625, 381.411865234375], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [3, 9], "eventGate": 657, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800F1A28 (g_WorldObjectPose_HealthDrink8)", "src": ("map2_s00.c:2579-2584 (PLAYER_IN_MAP_CHUNK(3,9): if !Get(M2S00_HealthDrink8=657)WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink8););pose g_WorldObjectPose_HealthDrink8 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x15): pos Q12 raw (590254, -3121, 1562263), rot raw(0x0000,0x0000,0x0000)")},
        {"object": "DRINK_NE", "pos": [144.833984375, -0.761962890625, 380.90185546875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [3, 9], "eventGate": 658, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800F1A28 (g_WorldObjectPose_HealthDrink9)", "src": ("map2_s00.c:2587-2592 (PLAYER_IN_MAP_CHUNK(3,9): if !Get(M2S00_HealthDrink9=658)WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink9););pose g_WorldObjectPose_HealthDrink9 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x16): pos Q12 raw (593240, -3121, 1560174), rot raw(0x0000,0x0000,0x0000)")},
        {"object": "DRINK_NE", "pos": [-188.89990234375, -1.14990234375, 375.599853515625], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-5, 9], "eventGate": 659, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800F1A28 (g_WorldObjectPose_HealthDrink10)", "src": ("map2_s00.c:2595-2600 (PLAYER_IN_MAP_CHUNK(-5,9): if !Get(M2S00_HealthDrink10=659)WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink10););pose g_WorldObjectPose_HealthDrink10 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x17): pos Q12 raw (-773734, -4710, 1538457), rot raw(0x0000,0x0000,0x0000)")},
        {"object": "DRINK_NE", "pos": [21.099853515625, -1.14990234375, 17.7998046875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, 0], "eventGate": 660, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800F1A28 (g_WorldObjectPose_HealthDrink11)", "src": ("map2_s00.c:2603-2608 (PLAYER_IN_MAP_CHUNK(0,0): if !Get(M2S00_HealthDrink11=660)WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink11););pose g_WorldObjectPose_HealthDrink11 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x18): pos Q12 raw (86425, -4710, 72908), rot raw(0x0000,0x0000,0x0000)")},
        {"object": "SHOT_NEA", "pos": [146.7998046875, 0.639892578125, -95.7998046875], "rot0": [0.0, 158.994140625, 0.0], "driver": "static", "chunkGate": [3, -3], "eventGate": 661, "eventGatePolarity": "clear", "pickupId": "ShotgunShells", "poseBin": "0x800F1A28 (g_WorldObjectPose_ShotgunShells1)", "src": ("map2_s00.c:2611-2616 (PLAYER_IN_MAP_CHUNK(3,-3): if !Get(M2S00_ShotgunShells1=661)WorldObjects_CommonAdd(CommonPickupItemId_ShotgunShells, g_WorldObjectPose_ShotgunShells1););pose g_WorldObjectPose_ShotgunShells1 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x19): pos Q12 raw (601292, 2621, -392396), rot raw(0x0000,0x0711,0x0000)")},
        {"object": "AIDKIT_N", "pos": [146.14990234375, 1.039794921875, -95.0], "rot0": [0.0, 66.97265625, 0.0], "driver": "static", "chunkGate": [3, -3], "eventGate": 662, "eventGatePolarity": "clear", "pickupId": "FirstAidKit", "poseBin": "0x800F1A28 (g_WorldObjectPose_FirstAidKit1)", "src": ("map2_s00.c:2619-2624 (PLAYER_IN_MAP_CHUNK(3,-3): if !Get(M2S00_FirstAidKit1=662)WorldObjects_CommonAdd(CommonPickupItemId_FirstAidKit, g_WorldObjectPose_FirstAidKit1););pose g_WorldObjectPose_FirstAidKit1 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x1A): pos Q12 raw (598630, 4259, -389120), rot raw(0x0000,0x02FA,0x0000)")},
        {"object": "BULLET_N", "pos": [21.594970703125, -0.60791015625, 63.48583984375], "rot0": [0.0, 23.994140625, 0.0], "driver": "static", "chunkGate": [0, 1], "eventGate": 663, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800F1A28 (g_WorldObjectPose_HandgunBullets11)", "src": ("map2_s00.c:2627-2632 (PLAYER_IN_MAP_CHUNK(0,1): if !Get(M2S00_HandgunBullets11=663)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets11););pose g_WorldObjectPose_HandgunBullets11 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x1B): pos Q12 raw (88453, -2490, 260038), rot raw(0x0000,0x0111,0x0000)")},
        {"object": "BULLET_N", "pos": [22.432861328125, -0.60791015625, 63.474853515625], "rot0": [0.0, 11.953125, 0.0], "driver": "static", "chunkGate": [0, 1], "eventGate": 664, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800F1A28 (g_WorldObjectPose_HandgunBullets12)", "src": ("map2_s00.c:2635-2640 (PLAYER_IN_MAP_CHUNK(0,1): if !Get(M2S00_HandgunBullets12=664)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets12););pose g_WorldObjectPose_HandgunBullets12 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x1C): pos Q12 raw (91885, -2490, 259993), rot raw(0x0000,0x0088,0x0000)")},
        {"object": "BULLET_N", "pos": [-190.449951171875, 0.0, 301.449951171875], "rot0": [0.0, 59.94140625, 0.0], "driver": "static", "chunkGate": [-5, 7], "eventGate": 665, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800F1A28 (g_WorldObjectPose_HandgunBullets13)", "src": ("map2_s00.c:2643-2648 (PLAYER_IN_MAP_CHUNK(-5,7): if !Get(M2S00_HandgunBullets13=665)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets13););pose g_WorldObjectPose_HandgunBullets13 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x1D): pos Q12 raw (-780083, 0, 1234739), rot raw(0x0000,0x02AA,0x0000)")},
        {"object": "BULLET_N", "pos": [-190.7998046875, 0.0, 301.199951171875], "rot0": [0.0, 29.970703125, 0.0], "driver": "static", "chunkGate": [-5, 7], "eventGate": 666, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800F1A28 (g_WorldObjectPose_HandgunBullets14)", "src": ("map2_s00.c:2651-2656 (PLAYER_IN_MAP_CHUNK(-5,7): if !Get(M2S00_HandgunBullets14=666)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets14););pose g_WorldObjectPose_HandgunBullets14 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x1E): pos Q12 raw (-781516, 0, 1233715), rot raw(0x0000,0x0155,0x0000)")},
        {"object": "AIDKIT_N", "pos": [127.159912109375, -1.0, 218.60888671875], "rot0": [0.0, 9.931640625, 0.0], "driver": "static", "chunkGate": [3, 5], "eventGate": 667, "eventGatePolarity": "clear", "pickupId": "FirstAidKit", "poseBin": "0x800F1A28 (g_WorldObjectPose_FirstAidKit2)", "src": ("map2_s00.c:2659-2664 (PLAYER_IN_MAP_CHUNK(3,5): if !Get(M2S00_FirstAidKit2=667)WorldObjects_CommonAdd(CommonPickupItemId_FirstAidKit, g_WorldObjectPose_FirstAidKit2););pose g_WorldObjectPose_FirstAidKit2 decoded VERBATIM from VIN BIN (overlay base 0x800C9578,table addr 0x800F1A28+0x1F): pos Q12 raw (520847, -4096, 895422), rot raw(0x0000,0x0071,0x0000)")},
    ],
    "MAP2_S01": [
        {"object": "ITEM_HID", "pos": [19.8289, -1.3633, 24.0735], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, 0], "eventGate": 176, "eventGatePolarity": "set", "eventGate2": 177, "eventGate2Polarity": "clear", "src": ("map2_s01_2.c:558 (WorldObject_PosePositionInit(&g_WorldObject_Item, \"ITEM_HID\", 19.8289f, -1.3633f, 24.0735f)); :573 (chunk(0,0) add; PosePositionInit (rot zero); Get(176) && !Get(M2S01_PickupFlauros=177) — the Flauros)")},
        {"object": "KEY_HIDE", "pos": [20.073, -0.858, 24.1469], "rot0": [0.0, 23.0, 0.0], "driver": "static", "chunkGate": [0, 0], "eventGate": 178, "eventGatePolarity": "clear", "src": ("map2_s01_2.c:559 (WorldObject_Init(&g_WorldObject_Key, \"KEY_HIDE\", 20.073f, -0.858f, 24.1469f, 0.0f, 23.0f, 0.0f)); :578 (chunk(0,0) add; !Get(M2S01_PickupDrawbridgeKey=178) — the drawbridge key)")},
        {"object": "PAD_NEAR", "pos": [18.3345, -0.9102, 14.1985], "rot0": [0.0, 10.5, 0.0], "driver": "static", "chunkGate": [0, 0], "src": ("map2_s01_2.c:560 (WorldObject_Init(&g_WorldObject_SavePad, \"PAD_NEAR\", 18.3345f, -0.9102f, 14.1985f, 0.0f, 10.5f, 0.0f)); :586 (chunk(0,0) add; name g_CommonWorldObjectNames[1] via WorldObject_Init (data.c:54))")},
        {"object": "DRINK_NE", "pos": [15.5, -1.12, 25.25], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, 0], "eventGate": 668, "eventGatePolarity": "clear", "src": ("map2_s01_2.c:552 (s_Pose g_WorldObjectPose_HealthDrink = { { Q12(15.5f), Q12(-1.12f), Q12(25.25f) }, { Q12_ANGLE(0.0f), Q12_ANGLE(0.0f), Q12_ANGLE(0.0f) } }); :616 (chunk(0,0) add; WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink=3 -> \"DRINK_NE\", s_Pose literal); !Get(M2S01_HealthDrink=668))")},
    ],
    # ---- W89c2: MAP2_S02 was NOT in the static catalog (the
    # v43 excluded-classes comment carried it as a binary-only-pose
    # pickup overlay) — the 5 WorldObjects_CommonAdd instances below
    # are decoded VERBATIM from the overlay .data (VIN/MAP2_S02.BIN).
    "MAP2_S02": [
        {"object": "DRINK_NE", "pos": [-19.203857421875, -1.0, -69.699951171875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, -2], "eventGate": 669, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800ED8D4 (g_WorldObjectPose_HealthDrink0)", "src": ("map2_s02.c:259 (chunk(-1,-2): !Get(EventFlag_M2S02_HealthDrink0=669) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink0)); pose g_WorldObjectPose_HealthDrink0 decoded VERBATIM from VIN/MAP2_S02.BIN (overlay base 0x800C9578, sym.map2_s02.txt:384 @0x800ED8D4): pos Q12 raw (-78659, -4096, -285491), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "DRINK_NE", "pos": [-9.828857421875, -0.14990234375, -103.517822265625], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, -3], "eventGate": 670, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800ED8E8 (g_WorldObjectPose_HealthDrink1)", "src": ("map2_s02.c:267 (chunk(-1,-3): !Get(EventFlag_M2S02_HealthDrink1=670) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink1)); pose g_WorldObjectPose_HealthDrink1 decoded VERBATIM from VIN/MAP2_S02.BIN (overlay base 0x800C9578, sym.map2_s02.txt:385 @0x800ED8E8): pos Q12 raw (-40259, -614, -424009), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "BULLET_N", "pos": [-14.511962890625, -0.14990234375, -97.414794921875], "rot0": [0.0, 19.951171875, 0.0], "driver": "static", "chunkGate": [-1, -3], "eventGate": 671, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800ED8FC (g_WorldObjectPose_HandgunBullets0)", "src": ("map2_s02.c:275 (chunk(-1,-3): !Get(EventFlag_M2S02_HandgunBullets0=671) WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets0)); pose g_WorldObjectPose_HandgunBullets0 decoded VERBATIM from VIN/MAP2_S02.BIN (overlay base 0x800C9578, sym.map2_s02.txt:386 @0x800ED8FC): pos Q12 raw (-59441, -614, -399011), rot raw (0x0000, 0x00E3, 0x0000)")},
        {"object": "BULLET_N", "pos": [-145.47998046875, 1.429931640625, -15.5], "rot0": [0.0, 69.9609375, 0.0], "driver": "static", "chunkGate": [-4, -1], "eventGate": 672, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800ED910 (g_WorldObjectPose_HandgunBullets1)", "src": ("map2_s02.c:283 (chunk(-4,-1): !Get(EventFlag_M2S02_HandgunBullets1=672) WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets1)); pose g_WorldObjectPose_HandgunBullets1 decoded VERBATIM from VIN/MAP2_S02.BIN (overlay base 0x800C9578, sym.map2_s02.txt:387 @0x800ED910): pos Q12 raw (-595886, 5857, -63488), rot raw (0x0000, 0x031C, 0x0000)")},
        {"object": "DRINK_NE", "pos": [-195.39990234375, -1.304931640625, 11.89990234375], "rot0": [0.0, 14.94140625, 0.0], "driver": "static", "chunkGate": [-5, 0], "eventGate": 673, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800ED924 (g_WorldObjectPose_HealthDrink2)", "src": ("map2_s02.c:291 (chunk(-5,0): !Get(EventFlag_M2S02_HealthDrink2=673) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink2)); pose g_WorldObjectPose_HealthDrink2 decoded VERBATIM from VIN/MAP2_S02.BIN (overlay base 0x800C9578, sym.map2_s02.txt:388 @0x800ED924): pos Q12 raw (-800358, -5345, 48742), rot raw (0x0000, 0x00AA, 0x0000)")},
    ],
    "MAP2_S04": [
        {"object": "PAD_NEAR", "pos": [-60.9976, -0.8289, 20.1067], "rot0": [0.0, -100.7, 0.0], "driver": "static", "chunkGate": [-2, 0], "src": ("map2_s04.c:193 (WorldObject_Init(&g_WorldObject_SavePad0, \"PAD_NEAR\", -60.9976f, -0.8289f, 20.1067f, 0.0f, -100.7f, 0.0f)); :205 (chunk(-2,0) add; name g_CommonWorldObjectNames[1] (data.c:54))")},
        {"object": "SHOTGUN_", "pos": [-59.484, -0.8443, 18.1517], "rot0": [0, -23.3, 0], "driver": "static", "chunkGate": [-2, 0], "eventGate": 95, "eventGatePolarity": "clear", "src": ("map2_s04.c:196 (WorldObject_Init(&g_WorldObject_Shotgun, \"SHOTGUN_\", -59.484f, -0.8443f, 18.1517f, 0, -23.3f, 0)); :209 (chunk(-2,0) add; !Get(M1S02_PickupShotgun=95 — flag shared with map1_s02))")},
        {"object": "MAP_HIDE", "pos": [-20.0, 0.0, 20.45], "rot0": [0, 180.0, 0], "driver": "static", "chunkGate": [-1, 0], "eventGate": 171, "eventGatePolarity": "clear", "src": ("map2_s04.c:194 (WorldObject_Init(&g_WorldObject_Map, \"MAP_HIDE\", -20.0f, 0.0f, 20.45f, 0, 180.0f, 0)); :217 (chunk(-1,0) add; !Get(M2S00_PickupMap=171 — flag shared with map2_s00))")},
        {"object": "PAD_NEAR", "pos": [-102.8699, -1.25, 57.15], "rot0": [0, -117.55, 0], "driver": "static", "chunkGate": [-3, 1], "src": ("map2_s04.c:195 (WorldObject_Init(&g_WorldObject_SavePad1, \"PAD_NEAR\", -102.8699f, -1.25f, 57.15f, 0, -117.55f, 0)); :229 (chunk(-3,1) add; name g_CommonWorldObjectNames[1] (data.c:54))")},
        {"object": "SHOT_NEA", "pos": [-17.23, -0.4, 16.73], "rot0": [0.0, 104.0, 0.0], "driver": "static", "chunkGate": [-1, 0], "eventGate": 674, "eventGatePolarity": "clear", "src": ("map2_s04.c:180 (s_Pose g_WorldObjectPose_ShotgunShells0 = { { Q12(-17.23f), Q12(-0.4f), Q12(16.73f) }, { Q12_ANGLE(0.0f), Q12_ANGLE(104.0f), Q12_ANGLE(0.0f) } }); :240 (chunk(-1,0) add; WorldObjects_CommonAdd(CommonPickupItemId_ShotgunShells=5 -> g_CommonWorldObjectNames[5+2]=\"SHOT_NEA\" — items.h e_CommonPickupItemId + shared.h WorldObject_CommonModelName + data.c:52-61); !Get(M2S04_ShotgunShells0=674))")},
        {"object": "BULLET_N", "pos": [-18.39, -1.4, 20.87], "rot0": [0.0, 123.0, 0.0], "driver": "static", "chunkGate": [-1, 0], "eventGate": 675, "eventGatePolarity": "clear", "src": ("map2_s04.c:181 (s_Pose g_WorldObjectPose_HandgunBullets0 = { { Q12(-18.39f), Q12(-1.4f), Q12(20.87f) }, { Q12_ANGLE(0.0f), Q12_ANGLE(123.0f), Q12_ANGLE(0.0f) } }); :248 (chunk(-1,0) add; WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets=3 -> g_CommonWorldObjectNames[3+2]=\"BULLET_N\"); !Get(M2S04_HandgunBullets0=675))")},
        {"object": "BULLET_N", "pos": [-18.14, -1.4, 20.81], "rot0": [0.0, 31.0, 0.0], "driver": "static", "chunkGate": [-1, 0], "eventGate": 676, "eventGatePolarity": "clear", "src": ("map2_s04.c:182 (s_Pose g_WorldObjectPose_HandgunBullets1 = { { Q12(-18.14f), Q12(-1.4f), Q12(20.81f) }, { Q12_ANGLE(0.0f), Q12_ANGLE(31.0f), Q12_ANGLE(0.0f) } }); :256 (chunk(-1,0) add; WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets=3 -> \"BULLET_N\"); !Get(M2S04_HandgunBullets1=676))")},
        {"object": "SHOT_NEA", "pos": [-59.33, -0.815, 18.27], "rot0": [0.0, 30.0, 0.0], "driver": "static", "chunkGate": [-2, 0], "eventGate": 677, "eventGatePolarity": "clear", "src": ("map2_s04.c:183 (s_Pose g_WorldObjectPose_ShotgunShells1 = { { Q12(-59.33f), Q12(-0.815f), Q12(18.27f) }, { Q12_ANGLE(0.0f), Q12_ANGLE(30.0f), Q12_ANGLE(0.0f) } }); :264 (chunk(-2,0) add; WorldObjects_CommonAdd(CommonPickupItemId_ShotgunShells=5 -> \"SHOT_NEA\"); !Get(M2S04_ShotgunShells1=677))")},
        {"object": "BULLET_N", "pos": [-60.94, -0.815, 21.27], "rot0": [0.0, 108.0, 0.0], "driver": "static", "chunkGate": [-2, 0], "eventGate": 678, "eventGatePolarity": "clear", "src": ("map2_s04.c:184 (s_Pose g_WorldObjectPose_HandgunBullets2 = { { Q12(-60.94f), Q12(-0.815f), Q12(21.27f) }, { Q12_ANGLE(0.0f), Q12_ANGLE(108.0f), Q12_ANGLE(0.0f) } }); :272 (chunk(-2,0) add; WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets=3 -> \"BULLET_N\"); !Get(M2S04_HandgunBullets2=678))")},
        {"object": "BULLET_N", "pos": [-102.2, -1.4, 60.86], "rot0": [0.0, 20.0, 0.0], "driver": "static", "chunkGate": [-3, 1], "eventGate": 679, "eventGatePolarity": "clear", "src": ("map2_s04.c:185 (s_Pose g_WorldObjectPose_HandgunBullets3 = { { Q12(-102.2f), Q12(-1.4f), Q12(60.86f) }, { Q12_ANGLE(0.0f), Q12_ANGLE(20.0f), Q12_ANGLE(0.0f) } }); :280 (chunk(-3,1) add; WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets=3 -> \"BULLET_N\"); !Get(M2S04_HandgunBullets3=679))")},
        {"object": "SHELL_NE", "pos": [-98.2, -1.4, 60.9], "rot0": [0.0, 23.0, 0.0], "driver": "static", "chunkGate": [-3, 1], "eventGate": 680, "eventGatePolarity": "clear", "src": ("map2_s04.c:186 (s_Pose g_WorldObjectPose_RifleShells = { { Q12(-98.2f), Q12(-1.4f), Q12(60.9f) }, { Q12_ANGLE(0.0f), Q12_ANGLE(23.0f), Q12_ANGLE(0.0f) } }); :288 (chunk(-3,1) add; WorldObjects_CommonAdd(CommonPickupItemId_RifleShells=4 -> g_CommonWorldObjectNames[4+2]=\"SHELL_NE\"); !Get(M2S04_RifleShells=680))")},
    ],
    "MAP3_S00": [
        {"object": "TRUNK_HI", "pos": [97.2496, 0.0, 100.3428], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [2, 2], "eventGate": 198, "eventGatePolarity": "clear", "src": ("map3_s00_2.c:466 (WorldObject_PlacementInit(&g_WorldObject0, \"TRUNK_HI\", 97.2496f, 0.0f,100.3428f)); :484-489 (PLAYER_IN_MAP_CHUNK(2,2): if !Get(EventFlag_198)WorldObjects_Add(&g_WorldObject0.object, ..., &SVECTOR3_Zero))")},
        {"object": "BIRD_HID", "pos": [98.4512, 0.0, 101.087], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [2, 2], "src": ("map3_s00_2.c:467 (WorldObject_PlacementInit(&g_WorldObject1[0], \"BIRD_HID\", 98.4512f,0.0f, 101.087f)); :490 (chunk(2,2): WorldObjects_Add(&g_WorldObject1[0].object, ...))")},
        {"object": "BIRD2_HI", "pos": [98.4512, 0.0, 101.087], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [2, 2], "src": ("map3_s00_2.c:468 (WorldObject_PlacementInit(&g_WorldObject1[1], \"BIRD2_HI\", 98.4512f,0.0f, 101.087f)); :491 (same block add)")},
        {"object": "PAD_NEAR", "pos": [26.0, -1.0198, 144.5498], "rot0": [0.0, 163.8, 0.0], "driver": "static", "chunkGate": [0, 3], "src": ("map3_s00_2.c:469 (WorldObject_Init(&g_WorldObject2,g_CommonWorldObjectNames[1]=\"PAD_NEAR\", 26.0f, -1.0198f, 144.5498f, 0.0f, 163.8f, 0.0f));:494-496 (PLAYER_IN_MAP_CHUNK(0,3): WorldObjects_Add(&g_WorldObject2.object, ...))")},
        {"object": "MAP_HIDE", "pos": [24.6, -1.56, 143.16], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [0, 3], "eventGate": 207, "eventGatePolarity": "clear", "src": ("map3_s00_2.c:470 (WorldObject_Init(&g_WorldObject3, \"MAP_HIDE\", 24.6f, -1.56f, 143.16f,0.0f, 180.0f, 0.0f)); :498-504 (chunk(0,3): if !Get(M3S00_PickupMap=207)WorldObjects_Add(&g_WorldObject3...))")},
        {"object": "MAP2_HID", "pos": [24.6, -1.56, 143.16], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [0, 3], "eventGate": 207, "eventGatePolarity": "set", "src": ("map3_s00_2.c:471 (WorldObject_Init(&g_WorldObject4, \"MAP2_HID\", 24.6f, -1.56f, 143.16f,0.0f, 180.0f, 0.0f)); :500 (else branch: Get(207) -> WorldObjects_Add(&g_WorldObject4...))")},
        {"object": "AIDKIT_N", "pos": [27.6, -0.45, 143.6], "rot0": [0.0, -90.0, 0.0], "driver": "static", "chunkGate": [0, 3], "eventGate": 199, "eventGatePolarity": "clear", "src": ("map3_s00_2.c:472 (WorldObject_Init(&g_WorldObject5,WorldObject_CommonModelName(CommonPickupItemId_FirstAidKit)=\"AIDKIT_N\", 27.6f, -0.45f,143.6f, 0.0f, -90.0f, 0.0f)); :507-510 (chunk(0,3): if !Get(M3S00_FirstAidKit=199)WorldObjects_Add(&g_WorldObject5...))")},
    ],
    "MAP3_S01": [
        {"object": "BOT_HIDE", "pos": [20.3, 0.0, 59.25], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, 1], "eventGate": 205, "eventGatePolarity": "clear", "src": ("map3_s01.c:355 (WorldObject_PlacementInit(&g_WorldObject1, \"BOT_HIDE\", 20.3f, 0.0f,59.25f)); :379-384 (PLAYER_IN_MAP_CHUNK(0,1): if !Get(M3S01_PickupPlasticBottle=205)WorldObjects_Add(&g_WorldObject1.object, ..., &SVECTOR3_Zero))")},
        {"object": "MAP_HIDE", "pos": [60.0, 0.0, 60.0], "rot0": [0.0, 9.7, 0.0], "driver": "static", "chunkGate": [1, 1], "eventGate": 208, "eventGatePolarity": "clear", "src": ("map3_s01.c:356 (WorldObject_Init(&g_WorldObject2, \"MAP_HIDE\", 60.0f, 0.0f, 60.0f, 0.0f,9.7f, 0.0f)); :387-392 (chunk(1,1): if !Get(M3S01_PickupMap=208)WorldObjects_Add(&g_WorldObject2...))")},
        {"object": "KEY_HIDE", "pos": [100.3, 0.0, 58.9], "rot0": [0.0, 72.8, 0.0], "driver": "static", "chunkGate": [2, 1], "eventGate": 209, "eventGatePolarity": "clear", "src": ("map3_s01.c:357 (WorldObject_Init(&g_WorldObject5, \"KEY_HIDE\", 100.3f, 0.0f, 58.9f, 0.0f,72.8f, 0.0f)); :395-400 (chunk(2,1): if !Get(M3S01_PickupBasementKey=209)WorldObjects_Add(&g_WorldObject5...))")},
        {"object": "BT4_HIDE", "pos": [59.1, 0.0, 19.1], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [1, 0], "eventGate": 1558, "eventGatePolarity": "set", "eventGate2": 1552, "eventGate2Polarity": "set", "src": ("map3_s01.c:359 (WorldObject_PlacementInit(&g_WorldObject3[1], \"BT4_HIDE\", 59.1f, 0.0f,19.1f)); :465-468 (chunk(1,0): if Get(MapMark_AltHospital2F_OperatingPrepRoomArrow=1552)&& Get(MapMark_AltHospital2F_CorridorMidArrows=1558)WorldObjects_Add(&g_WorldObject3[1]...))")},
        {"object": "BT3_HIDE", "pos": [59.1, 0.0, 19.1], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [1, 0], "eventGate": 1558, "eventGatePolarity": "clear", "eventGate2": 1552, "eventGate2Polarity": "clear", "src": ("map3_s01.c:358 (WorldObject_PlacementInit(&g_WorldObject3[0], \"BT3_HIDE\", 59.1f, 0.0f,19.1f)); :469-472 (else branch: WorldObjects_Add(&g_WorldObject3[0]...))")},
        {"object": "PAD_NEAR", "pos": [26.0, -1.0198, 144.5498], "rot0": [0.0, 163.8, 0.0], "driver": "static", "chunkGate": [0, 3], "src": ("map3_s01.c:366 (WorldObject_Init(&g_WorldObject6, g_CommonWorldObjectNames[1]=\"PAD_NEAR\",26.0f, -1.0198f, 144.5498f, 0.0f, 163.8f, 0.0f)); :519-521 (PLAYER_IN_MAP_CHUNK(0,3):WorldObjects_Add(&g_WorldObject6...))")},
        {"object": "MAP_HIDE", "pos": [24.6, -1.56, 143.16], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [0, 3], "eventGate": 207, "eventGatePolarity": "clear", "src": ("map3_s01.c:367 (WorldObject_Init(&g_WorldObject7, \"MAP_HIDE\", 24.6f, -1.56f, 143.16f,0.0f, 180.0f, 0.0f)); :523-525 (chunk(0,3): if !Get(M3S00_PickupMap=207)WorldObjects_Add(&g_WorldObject7...))")},
        {"object": "MAP2_HID", "pos": [24.6, -1.56, 143.16], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [0, 3], "eventGate": 207, "eventGatePolarity": "set", "src": ("map3_s01.c:368 (WorldObject_Init(&g_WorldObject8, \"MAP2_HID\", 24.6f, -1.56f, 143.16f,0.0f, 180.0f, 0.0f)); :529 (else branch add)")},
        {"object": "AIDKIT_N", "pos": [27.6, -0.45, 143.6], "rot0": [0.0, -90.0, 0.0], "driver": "static", "chunkGate": [0, 3], "eventGate": 199, "eventGatePolarity": "clear", "src": ("map3_s01.c:369 (WorldObject_Init(&g_WorldObject9,WorldObject_CommonModelName(CommonPickupItemId_FirstAidKit)=\"AIDKIT_N\", 27.6f, -0.45f,143.6f, 0.0f, -90.0f, 0.0f)); :532-534 (chunk(0,3): if !Get(M3S00_FirstAidKit=199)WorldObjects_Add(&g_WorldObject9...))")},
        {"object": "DRINK_NE", "pos": [19.699951171875, -0.89990234375, 59.949951171875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, 1], "eventGate": 681, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800D4CF0", "src": ("map3_s01.c:538-543 (PLAYER_IN_MAP_CHUNK(0,1): if !Get(M3S01_HealthDrink=681)WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectAPos));g_WorldObjectAPos decoded VERBATIM from VIN/MAP3_S01.BIN @0x800D4CF0 (overlay base0x800C9578): pos Q12 raw (80691, -3686, 245555), rot raw (0x0000,0x0000,0x0000)")},
    ],
    "MAP3_S03": [
        {"object": "BLUE_HID", "pos": [-20.0, 0.0, 140.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, 3], "eventGate": "265|266|267|268", "eventGatePolarity": "set", "posVariants": "x=-20.0|-19.6, y=0.0|+0.4 (flags 265-268 slot states; ALL variants land in cell (-1,3))", "src": ("map3_s03.c:897-900 (WorldObject_ModelNameSet(&g_WorldObject_Colors[0], \"BLUE_HID\"));:949-1054 (case MAP_CHUNK_CELL(-1,3): colorsPos.vz=Q12(140.0f); vx=Q12(-20.0f) orQ12(-19.6f)/Q12(-20.4f), vy=Q12(0.0f)/Q12(\u00b10.4f) from the placed-slot EventFlags 265-268;WorldObjects_Add(&g_WorldObject_Colors[0], &colorsPos, &SVECTOR3_Zero))")},
        {"object": "GREEN_HI", "pos": [-20.0, 0.0, 140.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, 3], "eventGate": "269|270|271|272", "eventGatePolarity": "set", "posVariants": "x=-20.0|-19.6, y=0.0|-0.4 (flags 269-272)", "src": ("map3_s03.c:897-900 (WorldObject_ModelNameSet(&g_WorldObject_Colors[1], \"GREEN_HI\"));:949-1054 (case MAP_CHUNK_CELL(-1,3): colorsPos.vz=Q12(140.0f); vx=Q12(-20.0f) orQ12(-19.6f)/Q12(-20.4f), vy=Q12(0.0f)/Q12(\u00b10.4f) from the placed-slot EventFlags 269-272;WorldObjects_Add(&g_WorldObject_Colors[1], &colorsPos, &SVECTOR3_Zero))")},
        {"object": "YELLOW_H", "pos": [-20.0, 0.0, 140.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, 3], "eventGate": "273|274|275|276", "eventGatePolarity": "set", "posVariants": "x=-20.0|-20.4, y=0.0|-0.4 (flags 273-276)", "src": ("map3_s03.c:897-900 (WorldObject_ModelNameSet(&g_WorldObject_Colors[2], \"YELLOW_H\"));:949-1054 (case MAP_CHUNK_CELL(-1,3): colorsPos.vz=Q12(140.0f); vx=Q12(-20.0f) orQ12(-19.6f)/Q12(-20.4f), vy=Q12(0.0f)/Q12(\u00b10.4f) from the placed-slot EventFlags 273-276;WorldObjects_Add(&g_WorldObject_Colors[2], &colorsPos, &SVECTOR3_Zero))")},
        {"object": "RED_HIDE", "pos": [-20.0, 0.0, 140.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, 3], "eventGate": "277|278|279|280", "eventGatePolarity": "set", "posVariants": "x=-20.0|-20.4, y=0.0|+0.4 (flags 277-280)", "src": ("map3_s03.c:897-900 (WorldObject_ModelNameSet(&g_WorldObject_Colors[3], \"RED_HIDE\"));:949-1054 (case MAP_CHUNK_CELL(-1,3): colorsPos.vz=Q12(140.0f); vx=Q12(-20.0f) orQ12(-19.6f)/Q12(-20.4f), vy=Q12(0.0f)/Q12(\u00b10.4f) from the placed-slot EventFlags 277-280;WorldObjects_Add(&g_WorldObject_Colors[3], &colorsPos, &SVECTOR3_Zero))")},
        {"object": "PLATE_HI", "pos": [-140.15, 0.0, 59.75], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [-4, 1], "eventGate": 243, "eventGatePolarity": "clear", "src": ("map3_s03.c:902 (WorldObject_Init(&g_WorldObject_Plate0, \"PLATE_HI\", -140.15f, 0.0f,59.75f, 0.0f, 180.0f, 0.0f)); :1067-1070 (case MAP_CHUNK_CELL(-4,1): if!Get(M3S03_PickupPlateOfHatter=243) WorldObjects_Add(&g_WorldObject_Plate0...))")},
        {"object": "BLOOD_HI", "pos": [-141.7, -0.05, 60.2], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-4, 1], "eventGate": 250, "eventGatePolarity": "set", "src": ("map3_s03.c:911 (WorldObject_PlacementInit(&g_WorldObject_Blood2, \"BLOOD_HI\", -141.7f,-0.05f, 60.2f)); :1072-1075 (same case: if Get(EventFlag_250)WorldObjects_Add(&g_WorldObject_Blood2...))")},
        {"object": "PLATE_HI", "pos": [-20.0, 0.0, -19.2], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, -1], "eventGate": 244, "eventGatePolarity": "clear", "src": ("map3_s03.c:903 (WorldObject_PlacementInit(&g_WorldObject_Plate1, \"PLATE_HI\", -20.0f, 0.0f,-19.2f)); :1092-1096 (case MAP_CHUNK_CELL(-1,-1): if !Get(M3S03_PickupPlateOfCat=244)WorldObjects_Add(&g_WorldObject_Plate1...))")},
        {"object": "PANEL_HI", "pos": [-140.0, 0.0, -20.0], "rot0": [0.0, 90.0, 0.0], "driver": "static", "chunkGate": [-4, -1], "eventGate": 242, "eventGatePolarity": "clear", "src": ("map3_s03.c:904 (WorldObject_Init(&g_WorldObject_Panel, \"PANEL_HI\", -140.0f, 0.0f, -20.0f,0.0f, 90.0f, 0.0f)); :1099-1103 (case MAP_CHUNK_CELL(-4,-1): if!Get(M3S03_PickupPlateOfTurtle=242) WorldObjects_Add(&g_WorldObject_Panel...))")},
        {"object": "LIGHTER_", "pos": [-100.7, 0.0, 57.95], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [-3, 1], "eventGate": 252, "eventGatePolarity": "clear", "src": ("map3_s03.c:906 (WorldObject_Init(&g_WorldObject_Lighter, \"LIGHTER_\", -100.7f, 0.0f,57.95f, 0.0f, 180.0f, 0.0f)); :1114-1118 (case MAP_CHUNK_CELL(-3,1): if!Get(M3S03_PickupLighter=252) WorldObjects_Add(&g_WorldObject_Lighter...))")},
        {"object": "ALCOHOL_", "pos": [-60.8, 0.0, 21.6], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, 0], "eventGate": 251, "eventGatePolarity": "clear", "src": ("map3_s03.c:907 (WorldObject_PlacementInit(&g_WorldObject_Alcohol, \"ALCOHOL_\", -60.8f,0.0f, 21.6f)); :1121-1125 (case MAP_CHUNK_CELL(-2,0): if!Get(M3S03_PickupDisinfectingAlcohol=251) WorldObjects_Add(&g_WorldObject_Alcohol...))")},
        {"object": "KEY_HIDE", "pos": [-99.2, 0.0, 22.55], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-3, 0], "eventGate": 255, "eventGatePolarity": "clear", "src": ("map3_s03.c:908 (WorldObject_PlacementInit(&g_WorldObject_Key, \"KEY_HIDE\", -99.2f, 0.0f,22.55f)); :1128-1132 (case MAP_CHUNK_CELL(-3,0): if!Get(M3S03_PickupBasementStoreroomKey=255) WorldObjects_Add(&g_WorldObject_Key...))")},
        {"object": "BLOOD_NE", "pos": [-57.45, -0.9, -21.05], "rot0": [0.0, 90.0, 0.0], "driver": "static", "chunkGate": [-2, -1], "eventGate": 249, "eventGatePolarity": "clear", "src": ("map3_s03.c:905 (WorldObject_Init(&g_WorldObject_Blood0, \"BLOOD_NE\", -57.45f, -0.9f,-21.05f, 0.0f, 90.0f, 0.0f)); :1135-1139 (case MAP_CHUNK_CELL(-2,-1): if!Get(M3S03_PickupBloodPack=249) WorldObjects_Add(&g_WorldObject_Blood0...))")},
        {"object": "PAD_NEAR", "pos": [-58.6104, -1.0, -59.1241], "rot0": [0.0, 9.0, 0.0], "driver": "static", "chunkGate": [-2, -2], "src": ("map3_s03.c:909 (WorldObject_Init(&g_WorldObject_SavePad,g_CommonWorldObjectNames[1]=\"PAD_NEAR\", -58.6104f, -1.0f, -59.1241f, 0.0f, 9.0f, 0.0f));:1142-1144 (case MAP_CHUNK_CELL(-2,-2): WorldObjects_Add(&g_WorldObject_SavePad.object,...))")},
        {"object": "AIDKIT_N", "pos": [-18.39990234375, -0.39990234375, 20.64990234375], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, 0], "eventGate": 682, "eventGatePolarity": "clear", "pickupId": "FirstAidKit", "poseBin": "0x800D6B64 (g_WorldObjectPose_FirstAidKit0)", "src": ("map3_s03.c:1164-1169 (PLAYER_IN_MAP_CHUNK(-1,0): if !Get(M3S03_FirstAidKit0=682)WorldObjects_CommonAdd(CommonPickupItemId_FirstAidKit, g_WorldObjectPose_FirstAidKit0);); pose g_WorldObjectPose_FirstAidKit0decoded VERBATIM from VIN BIN (overlay base 0x800C9578, table addr 0x800D6B64+0x0): posQ12 raw (-75366, -1638, 84582), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "DRINK_NE", "pos": [-101.199951171875, -1.0, -58.199951171875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-3, -2], "eventGate": 683, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800D6B64 (g_WorldObjectPose_HealthDrink)", "src": ("map3_s03.c:1172-1178 (chunk(-3,-2): !Get(M3S03_HealthDrink=683) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink);); pose g_WorldObjectPose_HealthDrink decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800D6B64+0x1): pos Q12 raw (-414515, -4096,-238387), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "BULLET_N", "pos": [-62.5498046875, -0.89990234375, -21.199951171875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, -1], "eventGate": 684, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800D6B64 (g_WorldObjectPose_HandgunBullets)", "src": ("map3_s03.c:1180-1186 (chunk(-2,-1): !Get(M3S03_HandgunBullets=684)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets);); pose g_WorldObjectPose_HandgunBulletsdecoded VERBATIM from VIN BIN (overlay base 0x800C9578, table addr 0x800D6B64+0x2): posQ12 raw (-256204, -3686, -86835), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "AIDKIT_N", "pos": [-57.39990234375, -0.89990234375, -17.199951171875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, -1], "eventGate": 685, "eventGatePolarity": "clear", "pickupId": "FirstAidKit", "poseBin": "0x800D6B64 (g_WorldObjectPose_FirstAidKit1)", "src": ("map3_s03.c:1188-1194 (chunk(-2,-1): !Get(M3S03_FirstAidKit1=685) WorldObjects_CommonAdd(CommonPickupItemId_FirstAidKit, g_WorldObjectPose_FirstAidKit1);); pose g_WorldObjectPose_FirstAidKit1 decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800D6B64+0x3): pos Q12 raw (-235110, -3686,-70451), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "SHOT_NEA", "pos": [-61.39990234375, -0.699951171875, -60.449951171875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, -2], "eventGate": 686, "eventGatePolarity": "clear", "pickupId": "ShotgunShells", "poseBin": "0x800D6B64 (g_WorldObjectPose_ShotgunShells)", "src": ("map3_s03.c:1196-1202 (chunk(-2,-2): !Get(M3S03_ShotgunShells=686) WorldObjects_CommonAdd(CommonPickupItemId_ShotgunShells, g_WorldObjectPose_ShotgunShells);); pose g_WorldObjectPose_ShotgunShells decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800D6B64+0x4): pos Q12 raw (-251494, -2867,-247603), rot raw (0x0000,0x0000,0x0000)")},
    ],
    "MAP3_S04": [
        {"object": "PLATE_NE", "pos": [100.0, 0.0, 60.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [2, 1], "eventGate": 241, "eventGatePolarity": "clear", "src": ("map3_s04_2.c:497 (WorldObject_PlacementInit(&g_WorldObject_Plate, \"PLATE_NE\", 100.0f,0.0f, 60.0f)); :519-523 (case MAP_CHUNK_CELL(2,1): if !Get(M3S04_PickupPlateOfQueen=241)WorldObjects_Add(&g_WorldObject_Plate.object, ..., &SVECTOR3_Zero))")},
        {"object": "PAD_NEAR", "pos": [102.5972, -0.8191, 58.7896], "rot0": [0.0, 86.0, 0.0], "driver": "static", "chunkGate": [2, 1], "src": ("map3_s04_2.c:498 (WorldObject_Init(&g_WorldObject_SavePad,g_CommonWorldObjectNames[1]=\"PAD_NEAR\", 102.5972f, -0.8191f, 58.7896f, 0.0f, 86.0f,0.0f)); :525 (same case: WorldObjects_Add(&g_WorldObject_SavePad.object, ...))")},
        {"object": "DRINK_NE", "pos": [142.849853515625, -0.89990234375, 58.199951171875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [3, 1], "eventGate": 687, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800D59E8 (g_WorldObjectPose_HealthDrink0)", "src": ("map3_s04_2.c:589-594 (PLAYER_IN_MAP_CHUNK(3,1): if !Get(M3S04_HealthDrink0=687)WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink0);); pose g_WorldObjectPose_HealthDrink0decoded VERBATIM from VIN BIN (overlay base 0x800C9578, table addr 0x800D59E8+0x0): posQ12 raw (585113, -3686, 238387), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "BULLET_N", "pos": [100.099853515625, -0.849853515625, 97.89990234375], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [2, 2], "eventGate": 691, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800D59E8 (g_WorldObjectPose_HandgunBullets)", "src": ("map3_s04_2.c:597-602 (PLAYER_IN_MAP_CHUNK(2,2): if !Get(M3S04_HandgunBullets=691)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets);); pose g_WorldObjectPose_HandgunBulletsdecoded VERBATIM from VIN BIN (overlay base 0x800C9578, table addr 0x800D59E8+0x1): posQ12 raw (410009, -3481, 400998), rot raw (0x0000,0x0000,0x0000)")},
    ],
    "MAP3_S05": [
        {"object": "HAMMER_H", "pos": [140.4485, -0.5, -18.9], "rot0": [-87.05, -73.2, 0.0], "driver": "static", "chunkGate": [3, -1], "eventGate": 289, "eventGatePolarity": "clear", "src": ("map3_s05.c:927 (WorldObject_Init(&g_WorldObject7, \"HAMMER_H\", 140.4485f, -0.5f, -18.9f,-87.05f, -73.2f, 0.0f)); :1015-1020 (chunkX==GRID(3) && chunkZ==GRID(-1): if!Get(M3S05_PickupHammer=289) WorldObjects_Add(&g_WorldObject7...))")},
        {"object": "TAPE_HID", "pos": [59.64, -0.85, -100.27], "rot0": [0.0, 7.5, 0.0], "driver": "static", "chunkGate": [1, -3], "eventGate": 253, "eventGatePolarity": "clear", "src": ("map3_s05.c:928 (WorldObject_Init(&g_WorldObject2, \"TAPE_HID\", 59.64f, -0.85f, -100.27f,0.0f, 7.5f, 0.0f)); :971-974 (chunk(1,-3): if !Get(M3S05_PickupVideoTape=253)WorldObjects_Add(&g_WorldObject2...))")},
        {"object": "BED3_HID", "pos": [19.6, 0.0, -99.6], "rot0": [0.0, 90.0, 0.0], "driver": "static", "chunkGate": [0, -3], "src": ("map3_s05.c:929 (WorldObject_Init(&g_WorldObject3, \"BED3_HID\", 19.6f, 0.0f, -99.6f, 0.0f,90.0f, 0.0f)); :976-978 (chunk(0,-3): WorldObjects_Add(&g_WorldObject3.object, ...))")},
        {"object": "KEY_HIDE", "pos": [20.6587, -0.81055, -98.93555], "rot0": [0.0, -31.7, 0.0], "driver": "static", "chunkGate": [0, -3], "eventGate": 257, "eventGatePolarity": "clear", "src": ("map3_s05.c:930 (WorldObject_Init(&g_WorldObject4, \"KEY_HIDE\", 20.6587f, -0.81055f,-98.93555f, 0.0f, -31.7f, 0.0f)); :980-983 (same chunk: if!Get(M3S05_PickupExaminationRoomKey=257) WorldObjects_Add(&g_WorldObject4...))")},
        {"object": "DOR1_HID", "pos": [20.0, 0.0, -20.0], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [0, -1], "eventGate": 284, "eventGatePolarity": "clear", "src": ("map3_s05.c:938/941/943 (WorldObject_ModelNameSet(&g_WorldObject5, \"DOR1_HID\");Math_Vector3Set(&D_800DD420, Q12(20.0f), Q12(0.0f), Q12(-20.0f));Math_SetSVectorFast(&D_800DD440, Q12_ANGLE(0.0f), Q12_ANGLE(180.0f), Q12_ANGLE(0.0f)));:1002-1008 (chunk(0,-1): if !Get(EventFlag_284) WorldObjects_Add(&g_WorldObject5,&D_800DD420, &D_800DD440))")},
        {"object": "DOR2_HID", "pos": [20.0, 0.0, -20.0], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [0, -1], "eventGate": 284, "eventGatePolarity": "clear", "src": ("map3_s05.c:939/:1006-1007 (\"DOR2_HID\" added closed together with DOR1 while !Get(284))")},
        {"object": "DOR2_HID", "pos": [19.9998, -0.682, -21.05005], "rot0": [58.05, 180.0, 0.0], "driver": "static", "chunkGate": [0, -1], "eventGate": 284, "eventGatePolarity": "set", "src": ("map3_s05.c:942/944 (Math_Vector3Set(&D_800DD430, Q12(19.9998f), Q12(-0.682f),Q12(-21.05005f)); Math_SetSVectorFast(&D_800DD448, Q12_ANGLE(58.05f), Q12_ANGLE(180.0f),Q12_ANGLE(0.0f))); :1009-1012 (else: Get(284) WorldObjects_Add(&g_WorldObject6,&D_800DD430, &D_800DD448))")},
        {"object": "AMPULE_N", "pos": [18.0, -1.0, -60.39990234375], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, -2], "eventGate": 692, "eventGatePolarity": "clear", "pickupId": "Ampoule", "poseBin": "0x800DAC84 (g_WorldObjectPose_Ampoule)", "src": ("map3_s05.c:1072-1077 (PLAYER_IN_MAP_CHUNK(0,-2): if !Get(M3S05_Ampoule=692)WorldObjects_CommonAdd(CommonPickupItemId_Ampoule, g_WorldObjectPose_Ampoule);); pose g_WorldObjectPose_Ampoule decodedVERBATIM from VIN BIN (overlay base 0x800C9578, table addr 0x800DAC84+0x0): pos Q12 raw(73728, -4096, -247398), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "DRINK_NE", "pos": [18.0, -1.0, -57.89990234375], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, -2], "eventGate": 693, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800DAC84 (g_WorldObjectPose_HealthDrink)", "src": ("map3_s05.c:1080-1085 (chunk(0,-2): !Get(M3S05_HealthDrink=693) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink);); pose g_WorldObjectPose_HealthDrink decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800DAC84+0x1): pos Q12 raw (73728, -4096,-237158), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "BULLET_N", "pos": [58.0, -0.89990234375, -17.75], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [1, -1], "eventGate": 694, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800DAC84 (g_WorldObjectPose_HandgunBullets)", "src": ("map3_s05.c:1088-1093 (chunk(1,-1): !Get(M3S05_HandgunBullets=694)WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets);); pose g_WorldObjectPose_HandgunBulletsdecoded VERBATIM from VIN BIN (overlay base 0x800C9578, table addr 0x800DAC84+0x2): posQ12 raw (237568, -3686, -72704), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "SHOT_NEA", "pos": [57.949951171875, -0.89990234375, -20.699951171875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [1, -1], "eventGate": 695, "eventGatePolarity": "clear", "pickupId": "ShotgunShells", "poseBin": "0x800DAC84 (g_WorldObjectPose_ShotgunShells)", "src": ("map3_s05.c:1096-1101 (chunk(1,-1): !Get(M3S05_ShotgunShells=695) WorldObjects_CommonAdd(CommonPickupItemId_ShotgunShells, g_WorldObjectPose_ShotgunShells);); pose g_WorldObjectPose_ShotgunShells decoded VERBATIM from VINBIN (overlay base 0x800C9578, table addr 0x800DAC84+0x3): pos Q12 raw (237363, -3686,-84787), rot raw (0x0000,0x0000,0x0000)")},
    ],
    "MAP3_S06": [
        {"object": "PAD_NEAR", "pos": [26.0, -1.02, 144.55], "rot0": [0.0, 163.8, 0.0], "driver": "static", "chunkGate": [0, 3], "src": ("map3_s06_2.c:411 (WorldObject_Init(&g_WorldObject_SavePad,g_CommonWorldObjectNames[1]=\"PAD_NEAR\", 26.0f, -1.02f, 144.55f, 0.0f, 163.8f, 0.0f));:420-424 (PLAYER_IN_MAP_CHUNK_X(0) && Z(3): WorldObjects_Add(&g_WorldObject_SavePad...))")},
        {"object": "MAP_HIDE", "pos": [24.6, -1.56, 143.16], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [0, 3], "eventGate": 207, "eventGatePolarity": "clear", "src": ("map3_s06_2.c:412 (WorldObject_Init(&g_WorldObject_Map, \"MAP_HIDE\", 24.6f, -1.56f, 143.16f,0.0f, 180.0f, 0.0f)); :426-428 (same chunk: if !Get(M3S00_PickupMap=207)WorldObjects_Add(&g_WorldObject_Map...))")},
        {"object": "MAP2_HID", "pos": [24.6, -1.56, 143.16], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [0, 3], "eventGate": 207, "eventGatePolarity": "set", "src": ("map3_s06_2.c:413 (WorldObject_Init(&g_WorldObject_Map2, \"MAP2_HID\", 24.6f, -1.56f,143.16f, 0.0f, 180.0f, 0.0f)); :430-432 (else: WorldObjects_Add(&g_WorldObject_Map2...))")},
        {"object": "AIDKIT_N", "pos": [27.6, -0.45, 143.6], "rot0": [0.0, -90.0, 0.0], "driver": "static", "chunkGate": [0, 3], "eventGate": 199, "eventGatePolarity": "clear", "src": ("map3_s06_2.c:415 (WorldObject_Init(&g_WorldObject_FirstAidKit,WorldObject_CommonModelName(CommonPickupItemId_FirstAidKit)=\"AIDKIT_N\", 27.6f, -0.45f,143.6f, 0.0f, -90.0f, 0.0f)); :435-437 (same chunk: if !Get(M3S00_FirstAidKit=199)WorldObjects_Add(&g_WorldObject_FirstAidKit...))")},
        {"object": "KEY_HIDE", "pos": [95.734, -0.8062, 99.8885], "rot0": [0.0, -35.9, 0.0], "driver": "static", "chunkGate": [2, 2], "eventGate": 296, "eventGatePolarity": "clear", "eventGate2": 297, "eventGate2Polarity": "set", "src": ("map3_s06_2.c:414 (WorldObject_Init(&g_WorldObject_Key, \"KEY_HIDE\", 95.734f, -0.8062f,99.8885f, 0.0f, -35.9f, 0.0f)); :442-449 (PLAYER_IN_MAP_CHUNK_X(2) && Z(2): if!Get(M3S06_PickupAntiqueShopKey=296) && Get(EventFlag_297)WorldObjects_Add(&g_WorldObject_Key...))")},
    ],
    "MAP4_S01": [
        {"object": "MOV1_HID", "pos": [174.81, -1.4197, 21.3344], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [4, 0], "eventGate": 310, "eventGatePolarity": "clear", "src": ("map4_s01_2.c:1300 (WorldObject_PlacementInit(&WorldObject_D_800D8020, \"MOV1_HID\", 174.81f, -1.4197f, 21.3344f)); :1350 (chunk(4,0) add; the SECOND MOV1_HID (D_800D8020 — the D_800D7FF0 one at (178.2681,-0.387,63.6814) is the cutscene entry in _PROP_ANIMS); !Get(M4S01_PickupAxe=310))")},
        {"object": "PAD_NEAR", "pos": [183.3833, -1.2673, 60.951], "rot0": [0.0, 66.01, 0.0], "driver": "static", "chunkGate": [4, 1], "src": ("map4_s01_2.c:1309 (WorldObject_PoseInit(&WorldObject_D_800D8070, 183.3833f, -1.2673f, 60.951f, 0.0f, 66.01, 0.0f)); :1332 (chunk(4,1) add; name g_CommonWorldObjectNames[1] (:1308, data.c:54); pose D_800D8070)")},
        {"object": "PAD_NEAR", "pos": [23.4, -0.91, 60.8], "rot0": [0.0, 90.4, 0.0], "driver": "static", "chunkGate": [0, 1], "src": ("map4_s01_2.c:1310 (WorldObject_PoseInit(&WorldObject_D_800D8090, 23.4f, -0.91f, 60.8f, 0.0f, 90.4f, 0.0f)); :1356 (chunk(0,1) add; name g_CommonWorldObjectNames[1] (:1308); the second pose D_800D8090, chunk (0,1))")},
        {"object": "WALLX_HI", "pos": [181.22, 0.0, 61.2015], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [4, 1], "eventGate": 313, "eventGatePolarity": "set", "src": ("map4_s01_2.c:1311 (WorldObject_PlacementInit(&WorldObject_D_800D80B0, \"WALLX_HI\", 181.22f, 0.0f, 61.2015f)); :1336 (chunk(4,1) add; Get(EventFlag_313))")},
        {"object": "CUBE90_H", "pos": [180.5647, -0.502, 63.8853], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [4, 1], "src": ("map4_s01_2.c:1312 (WorldObject_PlacementInit(&WorldObject_D_800D80E0[0], \"CUBE90_H\", 180.5647f, -0.502f, 63.8853f)); :1339 (chunk(4,1) add; index D_800D8018=0 at engine-fresh (set 1 only inside cutscene steps 35-38 :565/:582 — the CUBE9_HI [1] variant is that transient, not carried))")},
    ],
    "MAP4_S02": [
        {"object": "KIDN04_H", "pos": [-119.8019, 5.0, 107.861], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": ["-3|-4", 2], "src": ("map4_s02.c:52 (WorldObject_PlacementInit(&g_WorldObject_Kidn04, \"KIDN04_H\", -119.8019f,5.0f, 107.861f)); :84-89 (if PLAYER_IN_MAP_CHUNK(-3,2) || PLAYER_IN_MAP_CHUNK(-4,2)WorldObjects_Add(&g_WorldObject_Kidn04.object, ..., &SVECTOR3_Zero) +Collision_TriggerFlagBitsSet(2))")},
    ],
    "MAP4_S03": [
        {"object": "PAD_NEAR", "pos": [217.15, -1.25, -22.9], "rot0": [0.0, -173.0, 0.0], "driver": "static", "chunkGate": [5, -1], "src": ("map4_s03.c:1646 (WorldObject_Init(&g_WorldObject_SavePad,g_CommonWorldObjectNames[1]=\"PAD_NEAR\", 217.15f, -1.25f, -22.9f, 0.0f, -173.0f, 0.0f));:1678-1681 (PLAYER_IN_MAP_CHUNK(5,-1): WorldObjects_Add(&g_WorldObject_SavePad.object,&g_WorldObject_SavePad.position, &g_WorldObject_SavePad.rotation))")},
        {"object": "MAL5_21_", "pos": [117.2464, -0.685, 145.896], "rot0": [-36.0, 243.0, 60.21], "driver": "static", "chunkGate": ["2|3", 3], "eventGate": 328, "eventGatePolarity": "clear", "src": ("map4_s03.c:1638 (WorldObject_Init(&g_WorldObject_Mal5_21, \"MAL5_21_\", 117.2464f, -0.685f,145.896f, -36.0f, 243.0f, 60.21f)); :1732-1737 (if(PLAYER_IN_MAP_CHUNK_X(2)||PLAYER_IN_MAP_CHUNK_X(3)) && PLAYER_IN_MAP_CHUNK_Z(3): if!Get(M4S03_PickupHuntingRifle=328) WorldObjects_Add(&g_WorldObject_Mal5_21...))")},
        {"object": "MAL6_27_", "pos": [132.0, -0.75, 140.0], "rot0": [90.0, 90.0, 0.0], "driver": "static", "chunkGate": ["2|3", 3], "eventGate": 327, "eventGatePolarity": "clear", "src": ("map4_s03.c:1640 (WorldObject_ModelNameSet(&g_WorldObject_Mal6[0], \"MAL6_27_\")); :1643-1644(Math_Vector3Set(&g_WorldObject_UnkPos, Q12(132.0f), Q12(-0.75f), Q12(140.0f));Math_SetSVectorFast(&g_WorldObject_UnkRot, Q12_ANGLE(90.0f), Q12_ANGLE(90.0f),Q12_ANGLE(0.0f))); :1739-1743 (same chunk block: if !Get(EventFlag_327)Collision_TriggerFlagBitsSet(2); WorldObjects_Add(&g_WorldObject_Mal6[0],&g_WorldObject_UnkPos, &g_WorldObject_UnkRot))")},
        {"object": "MAL6_28_", "pos": [132.0, -0.75, 140.0], "rot0": [90.0, 90.0, 0.0], "driver": "static", "chunkGate": ["2|3", 3], "eventGate": 327, "eventGatePolarity": "set", "src": ("map4_s03.c:1641 (WorldObject_ModelNameSet(&g_WorldObject_Mal6[1], \"MAL6_28_\")); :1744-1748(else: Collision_TriggerFlagBitsClear(Objects); WorldObjects_Add(&g_WorldObject_Mal6[1],&g_WorldObject_UnkPos, &g_WorldObject_UnkRot))")},
        {"object": "AIDKIT_N", "pos": [217.75, -0.5, -17.2998046875], "rot0": [0.0, 101.953125, 0.0], "driver": "static", "chunkGate": [5, -1], "eventGate": 696, "eventGatePolarity": "clear", "pickupId": "FirstAidKit", "poseBin": "0x800DB930 (g_WorldObjectPose_FirstAidKit)", "src": ("map4_s03.c:1751-1756 (PLAYER_IN_MAP_CHUNK(5,-1): if !Get(M4S03_FirstAidKit=696)WorldObjects_Add(g_CommonWorldObjects, &g_WorldObjectPose_FirstAidKit.position,&g_WorldObjectPose_FirstAidKit.rotation)); pose g_WorldObjectPose_FirstAidKit decoded VERBATIMfrom VIN BIN (overlay base 0x800C9578, table addr 0x800DB930+0x0): pos Q12 raw (891904,-2048, -70860), rot raw (0x0000,0x0488,0x0000)")},
        {"object": "SHELL_NE", "pos": [220.0498046875, -0.5, -21.0], "rot0": [0.0, 73.916015625, 0.0], "driver": "static", "chunkGate": [5, -1], "eventGate": 697, "eventGatePolarity": "clear", "pickupId": "RifleShells", "poseBin": "0x800DB930 (g_WorldObjectPose_RifleShells0)", "src": ("map4_s03.c:1759-1764 (chunk(5,-1): if !Get(M4S03_RifleShells0=697)WorldObjects_CommonAdd(CommonPickupItemId_RifleShells, g_WorldObjectPose_RifleShells0);); poseg_WorldObjectPose_RifleShells0 decoded VERBATIM from VIN BIN (overlay base 0x800C9578, tableaddr 0x800DB930+0x1): pos Q12 raw (901324, -2048, -86016), rot raw (0x0000,0x0349,0x0000)")},
        {"object": "SHELL_NE", "pos": [219.849853515625, -0.5, -20.949951171875], "rot0": [0.0, 21.97265625, 0.0], "driver": "static", "chunkGate": [5, -1], "eventGate": 698, "eventGatePolarity": "clear", "pickupId": "RifleShells", "poseBin": "0x800DB930 (g_WorldObjectPose_RifleShells1)", "src": ("map4_s03.c:1767-1772 (chunk(5,-1): if !Get(M4S03_RifleShells1=698)WorldObjects_CommonAdd(CommonPickupItemId_RifleShells, g_WorldObjectPose_RifleShells1);); poseg_WorldObjectPose_RifleShells1 decoded VERBATIM from VIN BIN (overlay base 0x800C9578, tableaddr 0x800DB930+0x2): pos Q12 raw (900505, -2048, -85811), rot raw (0x0000,0x00FA,0x0000)")},
    ],
    "MAP4_S04": [
        {"object": "PAD_NEAR", "pos": [106.687, -1.02, 144.601], "rot0": [0.0, 163.0, 0.0], "driver": "static", "chunkGate": [2, 3], "src": ("map4_s04_2.c:676 (WorldObject_Init(&g_WorldObjectSavepad,g_CommonWorldObjectNames[1]=\"PAD_NEAR\", 106.687f, -1.02f, 144.601f, 0.0f, 163.0f, 0.0f));:682-685 (PLAYER_IN_MAP_CHUNK(2,3): WorldObjects_Add(&g_WorldObjectSavepad.object, ...))")},
    ],
    "MAP4_S05": [
        {"object": "KIDN05_H", "pos": [-114.89, 5.0, 108.36], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-3, 2], "eventGate": 348, "eventGatePolarity": "set", "src": ("map4_s05.c:494 (WorldObject_PlacementInit(&g_WorldObject_Kidn05, \"KIDN05_H\", -114.89f, 5.0f, 108.36f)); :532 (chunk(-3,2) add; engine gate PLAYER_IN_MAP_CHUNK_Z(2) (X-any; :522); chunkGate = the pos cell; Get(EventFlag_348) branch. NOTE: map4_s05 KIDN04_H (:493/:537, the !348 else branch, SAME pose (-119.8019,5,107.861)) is the same corpse the existing MAP4_S02 entry already carries (map4_s02.c:52/:84-89, chunk X -3|-4 Z 2 — the B-F3 same-tag identical-pose dedupe class; the MAP4_S05 copy below is the W76 full-entry alignment addition — deduped at emission, one copy emits)")},
        {"object": "KIDN04_H", "pos": [-119.8019, 5.0, 107.861], "rot0": [0.0, 0.0, 0.0], "driver": "static", "src": ("map4_s05.c:493 (WorldObject_PlacementInit(&g_WorldObject_Kidn04, \"KIDN04_H\", -119.8019f, 5.0f, 107.861f))")}
    ],
    "MAP5_S00": [
        {"object": "MAP_NEAR", "pos": [41.2, -0.7, -48.7], "rot0": [0.0, -100.1, 0.0], "driver": "static", "chunkGate": [1, -2], "eventGate": 361, "eventGatePolarity": "clear", "src": ("map5_s00.c:1248 (WorldObject_Init(&g_WorldObject_Map, \"MAP_NEAR\", 41.2f, -0.7f, -48.7f,0.0f, -100.1f, 0.0f)); :1284-1291 (PLAYER_IN_MAP_CHUNK(1,-2): if !Get(M5S00_PickupMap=361)WorldObjects_Add(&g_WorldObject_Map.object, ...))")},
        {"object": "PAD_NEAR", "pos": [40.503, -0.709, -48.7925], "rot0": [0.0, 5.7, 0.0], "driver": "static", "chunkGate": [1, -2], "src": ("map5_s00.c:1251 (WorldObject_Init(&g_WorldObject_SavePad0,g_CommonWorldObjectNames[1]=\"PAD_NEAR\", 40.503f, -0.709f, -48.7925f, 0.0f, 5.7f, 0.0f));:1293-1295 (same chunk: WorldObjects_Add(&g_WorldObject_SavePad0.object, ...))")},
        {"object": "PAD_NEAR", "pos": [-86.469, -1.041, -103.4905], "rot0": [0.0, 206.3, 0.0], "driver": "static", "chunkGate": [-3, -3], "src": ("map5_s00.c:1252 (WorldObject_Init(&g_WorldObject_SavePad1,g_CommonWorldObjectNames[1]=\"PAD_NEAR\", -86.469f, -1.041f, -103.4905f, 0.0f, 206.3f,0.0f)); :1298-1303 (PLAYER_IN_MAP_CHUNK(-3,-3):WorldObjects_Add(&g_WorldObject_SavePad1.object, ...))")},
        {"object": "SHOT_NEA", "pos": [58.369873046875, 0.0, 13.1298828125], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [1, 0], "eventGate": 699, "eventGatePolarity": "clear", "pickupId": "ShotgunShells", "poseBin": "0x800DAAD0 (g_WorldObjectPose_ShotgunShells)", "src": ("map5_s00.c:1317-1322 (PLAYER_IN_MAP_CHUNK(1,0): if !Get(M5S00_ShotgunShells=699)WorldObjects_CommonAdd(CommonPickupItemId_ShotgunShells, D_800DAAD0)) -- pose symbolD_800DAAD0 IS the address; pose g_WorldObjectPose_ShotgunShells decoded VERBATIM from VIN BIN(overlay base 0x800C9578, table addr 0x800DAAD0+0x0): pos Q12 raw (239083, 0, 53780), rotraw (0x0000,0x0000,0x0000)")},
        {"object": "DRINK_NE", "pos": [56.5, 0.0, 13.5498], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [1, 0], "eventGate": 700, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800DAAE4 (g_WorldObjectPose_HealthDrink0)", "src": ("map5_s00.c:1325-1330 (chunk(1,0): !Get(M5S00_HealthDrink0=700) CommonAdd(HealthDrink,D_800DAAE4)); pose g_WorldObjectPose_HealthDrink0 decoded VERBATIM from VIN BIN (overlay base0x800C9578, table addr 0x800DAAE4+0x1): pos Q12 raw (unverified — the v47 MAP5_S00 raws were mis-slotted one entry off; needs a VIN/MAP5_S00.BIN re-decode), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "BULLET_N", "pos": [57.2998, 0.0, 13.71], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [1, 0], "eventGate": 701, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800DAAF8 (g_WorldObjectPose_HandgunBullets0)", "src": ("map5_s00.c:1333-1338 (chunk(1,0): !Get(M5S00_HandgunBullets0=701)CommonAdd(HandgunBullets, D_800DAAF8)); pose g_WorldObjectPose_HandgunBullets0 decoded VERBATIMfrom VIN BIN (overlay base 0x800C9578, table addr 0x800DAAF8+0x2): pos Q12 raw (234700, 0, 56156), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "SHELL_NE", "pos": [47.3699, 0.0, 13.9099], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [1, 0], "eventGate": 702, "eventGatePolarity": "clear", "pickupId": "RifleShells", "poseBin": "0x800DAB0C (g_WorldObjectPose_RifleShells)", "src": ("map5_s00.c:1341-1346 (chunk(1,0): !Get(M5S00_RifleShells=702) CommonAdd(RifleShells,D_800DAB0C)); pose g_WorldObjectPose_RifleShells decoded VERBATIM from VIN BIN (overlay base0x800C9578, table addr 0x800DAB0C+0x3): pos Q12 raw (unverified — the v47 MAP5_S00 raws were mis-slotted one entry off; needs a VIN/MAP5_S00.BIN re-decode), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "AIDKIT_N", "pos": [-29.0898, 0.0, -17.3899], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, -1], "eventGate": 703, "eventGatePolarity": "clear", "pickupId": "FirstAidKit", "poseBin": "0x800DAB20 (g_WorldObjectPose_FirstAidKit0)", "src": ("map5_s00.c:1349-1355 (PLAYER_IN_MAP_CHUNK(-1,-1): if !Get(M5S00_FirstAidKit0=703)WorldObjects_Add(g_CommonWorldObjects, &D_800DAB20.position, &D_800DAB20.rotation)); poseg_WorldObjectPose_FirstAidKit0 decoded VERBATIM from VIN BIN (overlay base 0x800C9578, tableaddr 0x800DAB20+0x4): pos Q12 raw (-119152, 0, -71229), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "AIDKIT_N", "pos": [-42.4099, 0.0, -6.5898], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, -1], "eventGate": 704, "eventGatePolarity": "clear", "pickupId": "FirstAidKit", "poseBin": "0x800DAB34 (g_WorldObjectPose_FirstAidKit1)", "src": ("map5_s00.c:1357-1362 (PLAYER_IN_MAP_CHUNK(-2,-1): if !Get(M5S00_FirstAidKit1=704)CommonAdd(FirstAidKit, D_800DAB34)); pose g_WorldObjectPose_FirstAidKit1 decoded VERBATIMfrom VIN BIN (overlay base 0x800C9578, table addr 0x800DAB34+0x5): pos Q12 raw (unverified — the v47 MAP5_S00 raws were mis-slotted one entry off; needs a VIN/MAP5_S00.BIN re-decode), rot raw (0x0000,0x0000,0x0000)")},
        {"object": "DRINK_NE", "pos": [-58.97, -1.0, -96.1699], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, -3], "eventGate": 705, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800DAB48 (g_WorldObjectPose_HealthDrink1)", "src": ("map5_s00.c:1365-1370 (PLAYER_IN_MAP_CHUNK(-2,-3): if !Get(M5S00_HealthDrink1=705)CommonAdd(HealthDrink, D_800DAB48)); pose g_WorldObjectPose_HealthDrink1 decoded VERBATIMfrom VIN BIN (overlay base 0x800C9578, table addr 0x800DAB48+0x6): pos Q12 raw (-241541, -4096, -393912),rot raw (0x0000,0x0000,0x0000)")},
        {"object": "BULLET_N", "pos": [-60.8899, -1.0, -96.2798], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, -3], "eventGate": 706, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800DAB5C (g_WorldObjectPose_HandgunBullets1)", "src": ("map5_s00.c:1373-1378 (chunk(-2,-3): if !Get(M5S00_HandgunBullets1=706)CommonAdd(HandgunBullets, D_800DAB5C)); pose g_WorldObjectPose_HandgunBullets1 decoded VERBATIMfrom VIN BIN (overlay base 0x800C9578, table addr 0x800DAB5C+0x7): pos Q12 raw (unverified — the v47 MAP5_S00 raws were mis-slotted one entry off; needs a VIN/MAP5_S00.BIN re-decode), rot raw (0x0000,0x0000,0x0000)")},
    ],
    "MAP5_S01": [
        {"object": "RSRMAP_H", "pos": [-46.5, 0.0, 2.5], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, "0|-1"], "eventGate": 370, "eventGatePolarity": "clear", "src": ("map5_s01.c:1058 (WorldObject_PlacementInit(&g_WorldObject0, \"RSRMAP_H\", -46.5f, 0.0f, 2.5f)); :1084 (chunk(-2,0|-1) add; engine gate (PLAYER_IN_MAP_CHUNK(-2,0)||PLAYER_IN_MAP_CHUNK(-2,-1)); !Get(M5S01_PickupMap=370))")},
        {"object": "FOOK_HID", "pos": [52.15, -1.359, -57.925], "rot0": [0.0, 0.0, 5.8], "driver": "static", "chunkGate": [1, -2], "eventGate": 371, "eventGatePolarity": "clear", "src": ("map5_s01.c:1059 (WorldObject_Init(&g_WorldObject1, \"FOOK_HID\", 52.15f, -1.359f, -57.925f, 0.0f, 0.0f, 5.8f)); :1092 (chunk(1,-2) add; !Get(EventFlag_371))")},
        {"object": "SHELL_NE", "pos": [-60.239990234375, -0.14990234375, 8.519775390625], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, 0], "eventGate": 707, "eventGatePolarity": "clear", "pickupId": "RifleShells", "poseBin": "0x800F018C (g_WorldObjectPose_RifleShells0)", "src": ("map5_s01.c:1100 (chunk(-2,0): !Get(EventFlag_M5S01_RifleShells0=707) WorldObjects_CommonAdd(CommonPickupItemId_RifleShells, g_WorldObjectPose_RifleShells0)); pose g_WorldObjectPose_RifleShells0 decoded VERBATIM from VIN/MAP5_S01.BIN (overlay base 0x800C9578, sym.map5_s01.txt:388 @0x800F018C): pos Q12 raw (-246743, -614, 34897), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "BULLET_N", "pos": [-61.669921875, -0.14990234375, 7.059814453125], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, 0], "eventGate": 708, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800F01A0 (g_WorldObjectPose_HandgunBullets)", "src": ("map5_s01.c:1108 (chunk(-2,0): !Get(EventFlag_M5S01_HandgunBullets=708) WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets)); pose g_WorldObjectPose_HandgunBullets decoded VERBATIM from VIN/MAP5_S01.BIN (overlay base 0x800C9578, sym.map5_s01.txt:389 @0x800F01A0): pos Q12 raw (-252600, -614, 28917), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "AIDKIT_N", "pos": [-60.83984375, -0.14990234375, 13.93994140625], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, 0], "eventGate": 709, "eventGatePolarity": "clear", "pickupId": "FirstAidKit", "poseBin": "0x800F01B4 (g_WorldObjectPose_FirstAidKit)", "src": ("map5_s01.c:1116 (chunk(-2,0): !Get(EventFlag_M5S01_FirstAidKit=709) WorldObjects_CommonAdd(CommonPickupItemId_FirstAidKit, g_WorldObjectPose_FirstAidKit)); pose g_WorldObjectPose_FirstAidKit decoded VERBATIM from VIN/MAP5_S01.BIN (overlay base 0x800C9578, sym.map5_s01.txt:390 @0x800F01B4): pos Q12 raw (-249200, -614, 57098), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "DRINK_NE", "pos": [-65.519775390625, 1.448974609375, -174.22998046875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, -5], "eventGate": 710, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800F01C8 (g_WorldObjectPose_HealthDrink)", "src": ("map5_s01.c:1124 (chunk(-2,-5): !Get(EventFlag_M5S01_HealthDrink=710) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink)); pose g_WorldObjectPose_HealthDrink decoded VERBATIM from VIN/MAP5_S01.BIN (overlay base 0x800C9578, sym.map5_s01.txt:391 @0x800F01C8): pos Q12 raw (-268369, 5935, -713646), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "SHELL_NE", "pos": [-65.56298828125, 1.448974609375, -173.98486328125], "rot0": [0.0, 49.921875, 0.0], "driver": "static", "chunkGate": [-2, -5], "eventGate": 711, "eventGatePolarity": "clear", "pickupId": "RifleShells", "poseBin": "0x800F01DC (g_WorldObjectPose_RifleShells1)", "src": ("map5_s01.c:1132 (chunk(-2,-5): !Get(EventFlag_M5S01_RifleShells1=711) WorldObjects_CommonAdd(CommonPickupItemId_RifleShells, g_WorldObjectPose_RifleShells1)); pose g_WorldObjectPose_RifleShells1 decoded VERBATIM from VIN/MAP5_S01.BIN (overlay base 0x800C9578, sym.map5_s01.txt:392 @0x800F01DC): pos Q12 raw (-268546, 5935, -712642), rot raw (0x0000, 0x0238, 0x0000)")},

    ],
    "MAP5_S02": [
        {"object": "BOX091_H", "pos": [134.3162, -0.504, 62.472], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [3, 1], "eventGate": 375, "eventGatePolarity": "clear", "src": ("map5_s02_2.c:865 (Math_Vector3Set(&g_WorldObject_UnkPos[0], Q12(134.3162f), Q12(-0.504f), Q12(62.472f))); :899 (chunk(3,1) add; name g_WorldObject_Box[0]; the !Get(375) branch (safe closed))")},
        {"object": "BOX191_H", "pos": [134.3162, -0.504, 62.472], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [3, 1], "eventGate": 375, "eventGatePolarity": "clear", "src": ("map5_s02_2.c:865 (Math_Vector3Set(&g_WorldObject_UnkPos[0], Q12(134.3162f), Q12(-0.504f), Q12(62.472f))); :900 (chunk(3,1) add; name g_WorldObject_Box[1]; the !Get(375) branch)")},
        {"object": "BOX092_H", "pos": [134.5752, 0.0, 62.4656], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [3, 1], "eventGate": 375, "eventGatePolarity": "set", "src": ("map5_s02_2.c:870 (Math_Vector3Set(&g_WorldObject_UnkPos[1], Q12(134.5752f), Q12(0.0f), Q12(62.4656f))); :904 (chunk(3,1) add; name g_WorldObject_Box[2]; the Get(375) branch (safe open))")},
        {"object": "BOX192_H", "pos": [134.5752, 0.0, 62.4656], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [3, 1], "eventGate": 375, "eventGatePolarity": "set", "src": ("map5_s02_2.c:870 (Math_Vector3Set(&g_WorldObject_UnkPos[1], Q12(134.5752f), Q12(0.0f), Q12(62.4656f))); :905 (chunk(3,1) add; name g_WorldObject_Box[3]; the Get(375) branch)")},
        {"object": "KEY_HIDE", "pos": [134.5752, -0.1067, 62.4656], "rot0": [0.0, -27.51, 0.0], "driver": "static", "chunkGate": [3, 1], "eventGate": 375, "eventGatePolarity": "set", "eventGate2": 376, "eventGate2Polarity": "clear", "src": ("map5_s02_2.c:872 (WorldObject_Init(&g_WorldObject_Key, \"KEY_HIDE\", 134.5752f, -0.1067f, 62.4656f, 0.0f, -27.51f, 0.0f)); :909 (chunk(3,1) add; Get(375) && !Get(M5S02_PickupSafeKey=376) — the safe key)")},
        {"object": "DRUG_HID", "pos": [134.6792, -0.1561, 59.1995], "rot0": [0.0, -6.4, 0.0], "driver": "static", "chunkGate": [3, 1], "eventGate": 377, "eventGatePolarity": "set", "src": ("map5_s02_2.c:877 (WorldObject_PoseInit(&g_WorldObject_UnkPose1[0], 134.6792f, -0.1561f, 59.1995f, 0.0f, -6.4f, 0.0f)); :917 (chunk(3,1) add; name via ModelNameSet(:874); Get(M5S02_UsedSafeKey=377); drug bottle #0 of 3)")},
        {"object": "DRUG_HID", "pos": [134.8038, -0.1561, 59.29], "rot0": [0.0, 170.7, 0.0], "driver": "static", "chunkGate": [3, 1], "eventGate": 377, "eventGatePolarity": "set", "src": ("map5_s02_2.c:878 (WorldObject_PoseInit(&g_WorldObject_UnkPose1[1], 134.8038f, -0.1561f, 59.29f, 0.0f, 170.7f, 0.0f)); :918 (chunk(3,1) add; Get(M5S02_UsedSafeKey=377); drug bottle #1 of 3)")},
        {"object": "DRUG_HID", "pos": [134.8704, -0.2054, 59.25], "rot0": [0.0, -3.0, 20.4], "driver": "static", "chunkGate": [3, 1], "eventGate": 377, "eventGatePolarity": "set", "src": ("map5_s02_2.c:879 (WorldObject_PoseInit(&g_WorldObject_UnkPose1[2], 134.8704f, -0.2054f, 59.25f, 0.0f, -3.0f, 20.4f)); :919 (chunk(3,1) add; Get(M5S02_UsedSafeKey=377); drug bottle #2 of 3)")},
        {"object": "DALY_HID", "pos": [135.9241, -1.1517, 60.315], "rot0": [0.0, 9.8, 0.0], "driver": "static", "chunkGate": [3, 1], "src": ("map5_s02_2.c:873 (WorldObject_Init(&g_WorldObject_Daly, \"DALY_HID\", 135.9241f, -1.1517f, 60.315f, 0.0f, 9.8f, 0.0f)); :923 (chunk(3,1) add)")},
        {"object": "PAD_NEAR", "pos": [135.5022, -1.3, 21.71], "rot0": [0.0, 11.4, 0.0], "driver": "static", "chunkGate": [3, 0], "src": ("map5_s02_2.c:859 (WorldObject_PoseInit(&g_WorldObject_UnkPose0, 135.5022f, -1.3f, 21.71f, 0.0f, 11.4f, 0.0f)); :928 (chunk(3,0) add; name g_CommonWorldObjectNames[1] (:858, data.c:54))")},
        {"object": "OBJ00_HI", "pos": [139.2938, 0.0, 25.4083], "rot0": [0.0, 33.5, 0.0], "driver": "static", "chunkGate": [3, 0], "eventGate": 380, "eventGatePolarity": "clear", "src": ("map5_s02_2.c:881 (WorldObject_Init(&g_WorldObject_Obj00, \"OBJ00_HI\", 139.2938f, 0.0f, 25.4083f, 0.0f, 33.5f, 0.0f)); :932 (chunk(3,0) add; !Get(EventFlag_380))")},
        {"object": "DRINK_NE", "pos": [131.599853515625, -1.2998046875, 21.599853515625], "rot0": [0.0, 56.953125, 0.0], "driver": "static", "chunkGate": [3, 0], "eventGate": 712, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800D949C (g_WorldObjectPose_HealthDrink0)", "src": ("map5_s02_2.c:940 (chunk(3,0): !Get(EventFlag_M5S02_HealthDrink0=712) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink0)); pose g_WorldObjectPose_HealthDrink0 decoded VERBATIM from VIN/MAP5_S02.BIN (overlay base 0x800C9578, sym.map5_s02.txt:193 @0x800D949C): pos Q12 raw (539033, -5324, 88473), rot raw (0x0000, 0x0288, 0x0000)")},
        {"object": "DRINK_NE", "pos": [131.7998046875, -1.2998046875, 21.659912109375], "rot0": [0.0, 78.92578125, 0.0], "driver": "static", "chunkGate": [3, 0], "eventGate": 713, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800D94B0 (g_WorldObjectPose_HealthDrink1)", "src": ("map5_s02_2.c:948 (chunk(3,0): !Get(EventFlag_M5S02_HealthDrink1=713) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink1)); pose g_WorldObjectPose_HealthDrink1 decoded VERBATIM from VIN/MAP5_S02.BIN (overlay base 0x800C9578, sym.map5_s02.txt:194 @0x800D94B0): pos Q12 raw (539852, -5324, 88719), rot raw (0x0000, 0x0382, 0x0000)")},
        {"object": "SHELL_NE", "pos": [135.909912109375, -1.119873046875, 62.889892578125], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [3, 1], "eventGate": 714, "eventGatePolarity": "clear", "pickupId": "RifleShells", "poseBin": "0x800D94C4 (g_WorldObjectPose_RifleShells)", "src": ("map5_s02_2.c:956 (chunk(3,1): !Get(EventFlag_M5S02_RifleShells=714) WorldObjects_CommonAdd(CommonPickupItemId_RifleShells, g_WorldObjectPose_RifleShells)); pose g_WorldObjectPose_RifleShells decoded VERBATIM from VIN/MAP5_S02.BIN (overlay base 0x800C9578, sym.map5_s02.txt:195 @0x800D94C4): pos Q12 raw (556687, -4587, 257597), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "DRINK_NE", "pos": [135.699951171875, -1.119873046875, 59.75], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [3, 1], "eventGate": 715, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800D94D8 (g_WorldObjectPose_HealthDrink2)", "src": ("map5_s02_2.c:964 (chunk(3,1): !Get(EventFlag_M5S02_HealthDrink2=715) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink2)); pose g_WorldObjectPose_HealthDrink2 decoded VERBATIM from VIN/MAP5_S02.BIN (overlay base 0x800C9578, sym.map5_s02.txt:196 @0x800D94D8): pos Q12 raw (555827, -4587, 244736), rot raw (0x0000, 0x0000, 0x0000)")},

    ],
    "MAP5_S03": [
        {"object": "PAD_NEAR", "pos": [58.1048, -0.9, 62.5574], "rot0": [0.0, 17.41, 0.0], "driver": "static", "chunkGate": [1, 1], "src": ("map5_s03_2.c:711 (WorldObject_PoseInit(&g_WorldObjectPose_SavePad[0], 58.1048f, -0.9f, 62.5574f, 0.0f, 17.41f, 0.0f)); :744 (chunk(1,1) add; name g_CommonWorldObjectNames[1] (:710, data.c:54))")},
        {"object": "PAD_NEAR", "pos": [57.905, -0.9, 22.5574], "rot0": [0.0, 17.41, 0.0], "driver": "static", "chunkGate": [1, 0], "src": ("map5_s03_2.c:712 (WorldObject_PoseInit(&g_WorldObjectPose_SavePad[1], 57.905f, -0.9f, 22.5574f, 0.0f, 17.41f, 0.0f)); :749 (chunk(1,0) add; name g_CommonWorldObjectNames[1]; the second pose, chunk (1,0))")},
        {"object": "MAG_HIDE", "pos": [61.1727, 0.43, 18.6243], "rot0": [0.0, 60.3, 0.0], "driver": "static", "chunkGate": [1, 0], "eventGate": 386, "eventGatePolarity": "clear", "src": ("map5_s03_2.c:713 (WorldObject_Init(&g_WorldObject_Mag, \"MAG_HIDE\", 61.1727f, 0.43f, 18.6243f, 0.0f, 60.3f, 0.0f)); :753 (chunk(1,0) add; !Get(M5S03_PickupMagnet=386))")},
        {"object": "DRINK_NE", "pos": [102.85986328125, -0.89990234375, 63.099853515625], "rot0": [0.0, 22.939453125, 0.0], "driver": "static", "chunkGate": [2, 1], "eventGate": 716, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800D3BFC (g_WorldObjectPose_HealthDrink0)", "src": ("map5_s03_2.c:761 (chunk(2,1): !Get(EventFlag_M5S03_HealthDrink0=716) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink0)); pose g_WorldObjectPose_HealthDrink0 decoded VERBATIM from VIN/MAP5_S03.BIN (overlay base 0x800C9578, sym.map5_s03.txt:148 @0x800D3BFC): pos Q12 raw (421314, -3686, 258457), rot raw (0x0000, 0x0105, 0x0000)")},
        {"object": "SHOT_NEA", "pos": [100.75, -1.079833984375, 20.93994140625], "rot0": [0.0, 23.994140625, 0.0], "driver": "static", "chunkGate": [2, 0], "eventGate": 717, "eventGatePolarity": "clear", "pickupId": "ShotgunShells", "poseBin": "0x800D3C10 (g_WorldObjectPose_ShotgunShells)", "src": ("map5_s03_2.c:769 (chunk(2,0): !Get(EventFlag_M5S03_ShotgunShells=717) WorldObjects_CommonAdd(CommonPickupItemId_ShotgunShells, g_WorldObjectPose_ShotgunShells)); pose g_WorldObjectPose_ShotgunShells decoded VERBATIM from VIN/MAP5_S03.BIN (overlay base 0x800C9578, sym.map5_s03.txt:149 @0x800D3C10): pos Q12 raw (412672, -4423, 85770), rot raw (0x0000, 0x0111, 0x0000)")},
        {"object": "DRINK_NE", "pos": [100.139892578125, -0.659912109375, 20.68994140625], "rot0": [0.0, 33.92578125, 0.0], "driver": "static", "chunkGate": [2, 0], "eventGate": 718, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800D3C24 (g_WorldObjectPose_HealthDrink1)", "src": ("map5_s03_2.c:777 (chunk(2,0): !Get(EventFlag_M5S03_HealthDrink1=718) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink1)); pose g_WorldObjectPose_HealthDrink1 decoded VERBATIM from VIN/MAP5_S03.BIN (overlay base 0x800C9578, sym.map5_s03.txt:150 @0x800D3C24): pos Q12 raw (410173, -2703, 84746), rot raw (0x0000, 0x0182, 0x0000)")},

    ],
    "MAP6_S00": [
        {"object": "WINDOW_H", "pos": [-155.0, 3.0, 20.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": ["-4|-5", 0], "src": ("map6_s00.c:381 (WorldObject_PlacementInit(&g_WorldObject_Window, \"WINDOW_H\", -155.0f, 3.0f, 20.0f)); :441 (chunk(-4|-5,0) add; engine gate PLAYER_IN_MAP_CHUNK_Z(0) && (PLAYER_IN_MAP_CHUNK_X(-4)||X(-5)))")},
        {"object": "DROPEN1_", "pos": [-190.5, 0.0, 132.5], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-5, "2|3"], "eventGate": 424, "eventGatePolarity": "set", "src": ("map6_s00.c:382 (WorldObject_PlacementInit(&g_WorldObject_DrOpen1, \"DROPEN1_\", -190.5f, 0.0f, 132.5f)); :451 (chunk(-5,2|3) add; engine gate PLAYER_IN_MAP_CHUNK_X(-5) && (Z(3)||Z(2)); Get(EventFlag_424) branch (door open))")},
        {"object": "DROPEN2_", "pos": [-190.5, -0.05, 132.214], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-5, "2|3"], "eventGate": 424, "eventGatePolarity": "set", "src": ("map6_s00.c:383 (WorldObject_PlacementInit(&g_WorldObject_DrOpen2, \"DROPEN2_\", -190.5f, -0.05f, 132.214f)); :452 (chunk(-5,2|3) add; engine gate X(-5) && (Z(3)||Z(2)); Get(EventFlag_424) branch)")},
        {"object": "DRCLOSE_", "pos": [-189.5, 0.0, 132.5], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-5, "2|3"], "eventGate": 424, "eventGatePolarity": "clear", "src": ("map6_s00.c:384 (WorldObject_PlacementInit(&g_WorldObject_DrClose, \"DRCLOSE_\", -189.5f, 0.0f, 132.5f)); :458 (chunk(-5,2|3) add; engine gate X(-5) && (Z(3)||Z(2)); the !Get(EventFlag_424) else branch (door closed))")},
        {"object": "DRINK_NE", "pos": [-44.559814453125, 0.0, 143.2998046875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, 3], "eventGate": 719, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800F0048 (g_WorldObjectPose_HealthDrink)", "src": ("map6_s00.c:470 (chunk(-2,3): !Get(EventFlag_M6S00_HealthDrink=719) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink)); pose g_WorldObjectPose_HealthDrink decoded VERBATIM from VIN/MAP6_S00.BIN (overlay base 0x800C9578, sym.map6_s00.txt:388 @0x800F0048): pos Q12 raw (-182517, 0, 586956), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "SHOT_NEA", "pos": [-43.369873046875, 0.0, 142.43994140625], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-2, 3], "eventGate": 720, "eventGatePolarity": "clear", "pickupId": "ShotgunShells", "poseBin": "0x800F005C (g_WorldObjectPose_ShotgunShells)", "src": ("map6_s00.c:478 (chunk(-2,3): !Get(EventFlag_M6S00_ShotgunShells=720) WorldObjects_CommonAdd(CommonPickupItemId_ShotgunShells, g_WorldObjectPose_ShotgunShells)); pose g_WorldObjectPose_ShotgunShells decoded VERBATIM from VIN/MAP6_S00.BIN (overlay base 0x800C9578, sym.map6_s00.txt:389 @0x800F005C): pos Q12 raw (-177643, 0, 583434), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "AIDKIT_N", "pos": [-163.83984375, 2.0, -76.309814453125], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-5, -2], "eventGate": 721, "eventGatePolarity": "clear", "pickupId": "FirstAidKit", "poseBin": "0x800F0070 (g_WorldObjectPose_FirstAidKit)", "src": ("map6_s00.c:486 (chunk(-5,-2): !Get(EventFlag_M6S00_FirstAidKit=721) WorldObjects_CommonAdd(CommonPickupItemId_FirstAidKit, g_WorldObjectPose_FirstAidKit)); pose g_WorldObjectPose_FirstAidKit decoded VERBATIM from VIN/MAP6_S00.BIN (overlay base 0x800C9578, sym.map6_s00.txt:390 @0x800F0070): pos Q12 raw (-671088, 8192, -312565), rot raw (0x0000, 0x0000, 0x0000)")},

    ],
    "MAP6_S01": [
        {"object": "PAD_NEAR", "pos": [-19.237060546875, -0.90576171875, 60.533], "rot0": [0.0, 78.93, 0.0], "driver": "static", "chunkGate": [-1, 1], "src": ("map6_s01_2.c:868 (WorldObject_Init(&D_800D5374, \"PAD_NEAR\", -19.237060546875f, -0.90576171875f, 60.533f, 0.0f, 78.93f, 0.0f)); :888 (chunk(-1,1) add; name g_CommonWorldObjectNames[1] (data.c:54))")},
        {"object": "DOOR2_HI", "pos": [-21.38, -0.95, 58.7], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [-1, 1], "src": ("map6_s01_2.c:869 (WorldObject_Init(&D_800D53A4[0], \"DOOR2_HI\", -21.38f, -0.95f, 58.7f, 0.0, 180.0f, 0.0f)); :894 (chunk(-1,1) add; added while !D_800D5345 (:866/:890) — the bar-cutscene transient flag, FALSE at engine-fresh (set true only during cutscene steps 26-30, :403/:424))")},
        {"object": "BRI3_HID", "pos": [-21.29, -1.434814453125, 60.31], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [-1, 1], "src": ("map6_s01_2.c:870 (WorldObject_Init(&D_800D53A4[1], \"BRI3_HID\", -21.29f, -1.434814453125f, 60.31f, 0.0, 180.0f, 0.0f)); :894 (chunk(-1,1) add; added while !D_800D5345 (:866/:890) — the bar-cutscene transient flag, FALSE at engine-fresh (set true only during cutscene steps 26-30, :403/:424))")},
        {"object": "BAR1_HID", "pos": [-21.31, -1.71, 59.87], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [-1, 1], "src": ("map6_s01_2.c:871 (WorldObject_Init(&D_800D53A4[2], \"BAR1_HID\", -21.31f, -1.71f, 59.87f, 0.0, 180.0f, 0.0f)); :894 (chunk(-1,1) add; added while !D_800D5345 (:866/:890) — the bar-cutscene transient flag, FALSE at engine-fresh (set true only during cutscene steps 26-30, :403/:424))")},
        {"object": "WID1_HID", "pos": [-21.38, -0.95, 57.8], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [-1, 1], "src": ("map6_s01_2.c:872 (WorldObject_Init(&D_800D53A4[3], \"WID1_HID\", -21.38f, -0.95f, 57.8f, 0.0, 180.0f, 0.0f)); :894 (chunk(-1,1) add; added while !D_800D5345 (:866/:890) — the bar-cutscene transient flag, FALSE at engine-fresh (set true only during cutscene steps 26-30, :403/:424))")},
        {"object": "WID2_HID", "pos": [-21.38, -0.95, 60.05], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [-1, 1], "src": ("map6_s01_2.c:873 (WorldObject_Init(&D_800D53A4[4], \"WID2_HID\", -21.38f, -0.95f, 60.05f, 0.0, 180.0f, 0.0f)); :894 (chunk(-1,1) add; added while !D_800D5345 (:866/:890) — the bar-cutscene transient flag, FALSE at engine-fresh (set true only during cutscene steps 26-30, :403/:424))")},
        {"object": "GLAS2_HI", "pos": [-21.4, -1.4208984375, 58.77], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [-1, 1], "src": ("map6_s01_2.c:874 (WorldObject_Init(&D_800D53A4[5], \"GLAS2_HI\", -21.4f, -1.4208984375f, 58.77f, 0.0, 180.0f, 0.0f)); :894 (chunk(-1,1) add; added while !D_800D5345 (:866/:890) — the bar-cutscene transient flag, FALSE at engine-fresh (set true only during cutscene steps 26-30, :403/:424))")},
        {"object": "RIGHT_HI", "pos": [-19.6, -0.825, 59.4], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [-1, 1], "src": ("map6_s01_2.c:875 (WorldObject_Init(&D_800D53A4[6], \"RIGHT_HI\", -19.6f, -0.825f, 59.4f, 0.0, 180.0f, 0.0f)); :894 (chunk(-1,1) add; added while !D_800D5345 (:866/:890) — the bar-cutscene transient flag, FALSE at engine-fresh (set true only during cutscene steps 26-30, :403/:424))")},
        {"object": "SHELL_NE", "pos": [-18.599853515625, -0.89990234375, 57.019775390625], "rot0": [0.0, 27.94921875, 0.0], "driver": "static", "chunkGate": [-1, 1], "eventGate": 722, "eventGatePolarity": "clear", "pickupId": "RifleShells", "poseBin": "0x800D4128 (g_WorldObjectPose_RifleShells)", "src": ("map6_s01_2.c:903 (chunk(-1,1): !Get(EventFlag_M6S01_RifleShells=722) WorldObjects_CommonAdd(CommonPickupItemId_RifleShells, g_WorldObjectPose_RifleShells)); pose g_WorldObjectPose_RifleShells decoded VERBATIM from VIN/MAP6_S01.BIN (overlay base 0x800C9578, sym.map6_s01.txt:143 @0x800D4128): pos Q12 raw (-76185, -3686, 233553), rot raw (0x0000, 0x013E, 0x0000)")},
        {"object": "BULLET_N", "pos": [-18.2998046875, -0.519775390625, 58.81982421875], "rot0": [0.0, 54.931640625, 0.0], "driver": "static", "chunkGate": [-1, 1], "eventGate": 723, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800D413C (g_WorldObjectPose_HandgunBullets)", "src": ("map6_s01_2.c:911 (chunk(-1,1): !Get(EventFlag_M6S01_HandgunBullets=723) WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets)); pose g_WorldObjectPose_HandgunBullets decoded VERBATIM from VIN/MAP6_S01.BIN (overlay base 0x800C9578, sym.map6_s01.txt:144 @0x800D413C): pos Q12 raw (-74956, -2129, 240926), rot raw (0x0000, 0x0271, 0x0000)")},
        {"object": "DRINK_NE", "pos": [-19.5, -0.89990234375, 57.119873046875], "rot0": [0.0, 9.931640625, 0.0], "driver": "static", "chunkGate": [-1, 1], "eventGate": 724, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800D4150 (g_WorldObjectPose_HealthDrink)", "src": ("map6_s01_2.c:919 (chunk(-1,1): !Get(EventFlag_M6S01_HealthDrink=724) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink)); pose g_WorldObjectPose_HealthDrink decoded VERBATIM from VIN/MAP6_S01.BIN (overlay base 0x800C9578, sym.map6_s01.txt:145 @0x800D4150): pos Q12 raw (-79872, -3686, 233963), rot raw (0x0000, 0x0071, 0x0000)")},

    ],
    "MAP6_S02": [
        {"object": "PAD_NEAR", "pos": [-18.85, 3.06, -21.16], "rot0": [0.0, 111.6, 0.0], "driver": "static", "chunkGate": [-1, -1], "src": ("map6_s02_2.c:1075 (WorldObject_Init(&g_WorldObject_SavePad, \"PAD_NEAR\", -18.85f, 3.06f, -21.16f, 0.0f, 111.6f, 0.0f)); :1102 (chunk(-1,-1) add; name g_CommonWorldObjectNames[1] (data.c:54))")},
    ],
    "MAP6_S03": [
        {"object": "YUKABFO1", "pos": [-20.0, 0.0, 34.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, 0], "eventGate": 435, "eventGatePolarity": "clear", "src": ("map6_s03.c:197 (WorldObject_ModelNameSet(&g_WorldObject0[0], \"YUKABFO1\")); :199(Math_Vector3Set(&g_WorldObjectPos0, Q12(-20.0f), Q12(0.0f), Q12(34.0f))); :232-263 (ifMAP_CHUNK_IDX(player.vx) < 0: temp_s0 = (eventFlags[13] >> 19) & 1 [= flag 435];WorldObjects_Add(&g_WorldObject0[temp_s0], &g_WorldObjectPos0, &SVECTOR3_Zero) +CollisionTriggerFlag_Objects) -- gate is 'player in any WEST (x<0) chunk', attach cell is(-1,0)")},
        {"object": "YUKAAFT1", "pos": [-20.0, 0.0, 34.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, 0], "eventGate": 435, "eventGatePolarity": "set", "src": ("map6_s03.c:198 (WorldObject_ModelNameSet(&g_WorldObject0[1], \"YUKAAFT1\")); :251-256 (sameadd, flag-435 branch: CollisionTriggerFlag_Block | Unused3)")},
        {"object": "MP_DRNBK", "pos": [-22.0, 0.0, 26.4], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, 0], "eventGate": 436, "eventGatePolarity": "clear", "src": ("map6_s03.c:202 (WorldObject_PlacementInit(&g_WorldObject2, \"MP_DRNBK\", -22.0f, 0.0f,26.4f)); :337-343 (PLAYER_IN_MAP_CHUNK(-1,0): if !Get(M6S03_PickupMap=436)WorldObjects_Add(&g_WorldObject2.object, ..., &SVECTOR3_Zero))")},
        {"object": "DRINK_NE", "pos": [20.869873046875, 0.0, 75.519775390625], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, 1], "eventGate": 725, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800DBEE4 (g_WorldObjectPose_HealthDrink0)", "src": ("map6_s03.c:373 (chunk(0,1): !Get(EventFlag_M6S03_HealthDrink0=725) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink0)); pose g_WorldObjectPose_HealthDrink0 decoded VERBATIM from VIN/MAP6_S03.BIN (overlay base 0x800C9578, sym.map6_s03.txt:212 @0x800DBEE4): pos Q12 raw (85483, 0, 309329), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "BULLET_N", "pos": [18.60986328125, 0.0, 75.169921875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, 1], "eventGate": 726, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800DBEF8 (g_WorldObjectPose_HandgunBullets)", "src": ("map6_s03.c:381 (chunk(0,1): !Get(EventFlag_M6S03_HandgunBullets=726) WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets)); pose g_WorldObjectPose_HandgunBullets decoded VERBATIM from VIN/MAP6_S03.BIN (overlay base 0x800C9578, sym.map6_s03.txt:213 @0x800DBEF8): pos Q12 raw (76226, 0, 307896), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "DRINK_NE", "pos": [26.35986328125, 0.0, 60.159912109375], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, 1], "eventGate": 727, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800DBF0C (g_WorldObjectPose_HealthDrink1)", "src": ("map6_s03.c:389 (chunk(0,1): !Get(EventFlag_M6S03_HealthDrink1=727) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink1)); pose g_WorldObjectPose_HealthDrink1 decoded VERBATIM from VIN/MAP6_S03.BIN (overlay base 0x800C9578, sym.map6_s03.txt:214 @0x800DBF0C): pos Q12 raw (107970, 0, 246415), rot raw (0x0000, 0x0000, 0x0000)")},

    ],
    "MAP6_S04": [
        {"object": "PAD_NEAR", "pos": [-13.6, -1.0, -28.3], "rot0": [0.0, -165.0, 0.0], "driver": "static", "chunkGate": [-1, -1], "src": ("map6_s04_2.c:3442 (WorldObject_Init(&g_WorldObject9,g_CommonWorldObjectNames[1]=\"PAD_NEAR\", -13.6f, -1.0f, -28.3f, 0.0f, -165.0f, 0.0f));:3488-3489 (case MAP_CHUNK_CELL(-1,-1): WorldObjects_Add(&g_WorldObject9.object,&g_WorldObject9.position, &g_WorldObject9.rotation))")},
    ],
    "MAP7_S00": [
        {"object": "PAD_NEAR", "pos": [15.63, -0.91, -140.55], "rot0": [0.0, -90.0, 0.0], "driver": "static", "chunkGate": [0, -4], "src": ("map7_s00_2.c:698 (WorldObject_Init(&g_WorldObject1,g_CommonWorldObjectNames[1]=\"PAD_NEAR\", 15.63f, -0.91f, -140.55f, 0.0f, -90.0f, 0.0f));:733-735 (PLAYER_IN_MAP_CHUNK(0,-4): WorldObjects_Add(&g_WorldObject1.object,&g_WorldObject1.position, &g_WorldObject1.rotation))")},
    ],
    "MAP7_S01": [
        {"object": "DIARY_HI", "pos": [-180.0, 0.0, -140.755], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [-5, -4], "eventGate": 569, "eventGatePolarity": "set", "src": ("map7_s01_2.c:2112 (WorldObject_Init(&g_WorldObject_Diary, \"DIARY_HI\", -180.0f, 0.0f, -140.755f, 0.0f, 180.0f, 0.0f)); :2227 (chunk(-5,-4) add; Get(EventFlag_569))")},
        {"object": "KAIGAR_H", "pos": [56.0, -1.9, -19.25], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [1, -1], "eventGate": 498, "eventGatePolarity": "clear", "src": ("map7_s01_2.c:2118 (Math_Vector3Set(&g_WorldObject_UnkPos0, Q12(56.0f), Q12(-1.9f), Q12(-19.25f))); :2335 (chunk(1,-1) add; name g_WorldObject_KaigaR[0]; the !Get(498) pick (objPtr))")},
        {"object": "KAIGAR2_", "pos": [56.0, -1.9, -19.25], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [1, -1], "eventGate": 498, "eventGatePolarity": "set", "src": ("map7_s01_2.c:2118 (Math_Vector3Set(&g_WorldObject_UnkPos0, Q12(56.0f), Q12(-1.9f), Q12(-19.25f))); :2335 (chunk(1,-1) add; name g_WorldObject_KaigaR[1]; the Get(498) pick)")},
        {"object": "KAIGAL_H", "pos": [56.0, -1.9, -21.45], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [1, -1], "eventGate": 499, "eventGatePolarity": "clear", "src": ("map7_s01_2.c:2123 (Math_Vector3Set(&g_WorldObject_UnkPos1, Q12(56.0f), Q12(-1.9f), Q12(-21.45f))); :2342 (chunk(1,-1) add; name g_WorldObject_KaigaL[0]; the !Get(499) pick)")},
        {"object": "KAIGAL2_", "pos": [56.0, -1.9, -21.45], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [1, -1], "eventGate": 499, "eventGatePolarity": "set", "src": ("map7_s01_2.c:2123 (Math_Vector3Set(&g_WorldObject_UnkPos1, Q12(56.0f), Q12(-1.9f), Q12(-21.45f))); :2342 (chunk(1,-1) add; name g_WorldObject_KaigaL[1]; the Get(499) pick)")},
        {"object": "KEY_HIDE", "pos": [-181.05, 0.0, -20.0], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [-5, -1], "eventGate": 527, "eventGatePolarity": "clear", "src": ("map7_s01_2.c:2126 (WorldObject_Init(&g_WorldObject_Key0, \"KEY_HIDE\", -181.05f, 0.0f, -20.0f, 0.0f, 180.0f, 0.0f)); :2301 (chunk(-5,-1) add; g_WorldObject_Key0; !Get(M7S01_PickupKeyOfPhaleg=527))")},
        {"object": "GOFU_HID", "pos": [17.072, -1.6, -19.2], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, -1], "eventGate": 535, "eventGatePolarity": "clear", "src": ("map7_s01_2.c:2127 (WorldObject_PlacementInit(&g_WorldObject_Gofu, \"GOFU_HID\", 17.072f, -1.6f, -19.2f)); :2359 (chunk(0,-1) add; !Get(M7S01_PickupAmuletOfSolomon=535))")},
        {"object": "KEY_HIDE", "pos": [141.811, -0.4, -21.4512], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [3, -1], "eventGate": 524, "eventGatePolarity": "clear", "src": ("map7_s01_2.c:2128 (WorldObject_PlacementInit(&g_WorldObject_Key1, \"KEY_HIDE\", 141.811f, -0.4f, -21.4512f)); :2366 (chunk(3,-1) add; g_WorldObject_Key1; !Get(M7S01_PickupBirdCageKey=524))")},
        {"object": "PENCHI_H", "pos": [-19.2, 0.0, -97.45], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, -3], "eventGate": 522, "eventGatePolarity": "clear", "src": ("map7_s01_2.c:2129 (WorldObject_PlacementInit(&g_WorldObject_Penchi, \"PENCHI_H\", -19.2f, 0.0f, -97.45f)); :2373 (chunk(-1,-3) add; !Get(M7S01_PickupPliers=522))")},
        {"object": "DRIVER_H", "pos": [-19.2, 0.0, -97.45], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, -3], "eventGate": 523, "eventGatePolarity": "clear", "src": ("map7_s01_2.c:2130 (WorldObject_PlacementInit(&g_WorldObject_Driver, \"DRIVER_H\", -19.2f, 0.0f, -97.45f)); :2377 (chunk(-1,-3) add; !Get(M7S01_PickupScrewdriver=523))")},
        {"object": "ZUKAN_HI", "pos": [99.8, 0.0, -20.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [2, -1], "src": ("map7_s01_2.c:2131 (WorldObject_PlacementInit(&g_WorldObject_Zukan, \"ZUKAN_HI\", 99.8f, 0.0f, -20.0f)); :2383 (chunk(2,-1) add)")},
        {"object": "SCRAP_HI", "pos": [100.0, 0.0, -20.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [2, -1], "eventGate": 393, "eventGatePolarity": "set", "src": ("map7_s01_2.c:2132 (WorldObject_PlacementInit(&g_WorldObject_Scrap, \"SCRAP_HI\", 100.0f, 0.0f, -20.0f)); :2387 (chunk(2,-1) add; Get(M5S03_SeenSecondNewspaper=393))")},
        {"object": "KEY1_HID", "pos": [-140.0, 0.0, -20.0], "rot0": [0.0, 90.0, 0.0], "driver": "static", "chunkGate": [-4, -1], "eventGate": 490, "eventGatePolarity": "clear", "src": ("map7_s01_2.c:2143 (WorldObject_PoseInit(&g_WorldObject_UnkPose2, -140.0f, 0.0f, -20.0f, 0.0f, 90.0f, 0.0f)); :2348 (chunk(-4,-1) add; name g_WorldObject_Key1_2[0]; the !Get(490) branch)")},
        {"object": "KEY2_HID", "pos": [-140.0, 0.0, -20.0], "rot0": [0.0, 90.0, 0.0], "driver": "static", "chunkGate": [-4, -1], "eventGate": 490, "eventGatePolarity": "set", "eventGate2": 525, "eventGate2Polarity": "clear", "src": ("map7_s01_2.c:2143 (WorldObject_PoseInit(&g_WorldObject_UnkPose2, -140.0f, 0.0f, -20.0f, 0.0f, 90.0f, 0.0f)); :2352 (chunk(-4,-1) add; name g_WorldObject_Key1_2[1]; the Get(490) && !Get(525) branch)")},
        {"object": "KEY_HIDE", "pos": [-60.0, 0.0, -140.8], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [-2, -4], "eventGate": 486, "eventGatePolarity": "set", "eventGate2": 529, "eventGate2Polarity": "clear", "src": ("map7_s01_2.c:2138 (WorldObject_PoseInit(&g_WorldObject_UnkPose1, -60.0f, 0.0f, -140.8f, 0.0f, 180.0f, 0.0f)); :2396 (chunk(-2,-4) add; name g_WorldObject_Key2 (ModelNameSet :2141); Get(486) && !Get(M7S02_PickupKeyOfAratron=529) — key of Aratron)")},
        {"object": "FUTA1_HI", "pos": [-60.0, 0.0, -140.8], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [-2, -4], "eventGate": 486, "eventGatePolarity": "clear", "src": ("map7_s01_2.c:2138 (WorldObject_PoseInit(&g_WorldObject_UnkPose1, -60.0f, 0.0f, -140.8f, 0.0f, 180.0f, 0.0f)); :2403 (chunk(-2,-4) add; name g_WorldObject_Futa[0]; the !Get(486) else branch)")},
        {"object": "FUTA2_HI", "pos": [-60.0, 0.0, -140.8], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [-2, -4], "eventGate": 486, "eventGatePolarity": "set", "src": ("map7_s01_2.c:2138 (WorldObject_PoseInit(&g_WorldObject_UnkPose1, -60.0f, 0.0f, -140.8f, 0.0f, 180.0f, 0.0f)); :2399 (chunk(-2,-4) add; name g_WorldObject_Futa[1]; the Get(486) branch)")},
        {"object": "CAMERA_H", "pos": [-19.6, -0.8, -142.2], "rot0": [0.0, 126.7, 0.0], "driver": "static", "chunkGate": [-1, -4], "eventGate": 519, "eventGatePolarity": "clear", "src": ("map7_s01_2.c:2144 (WorldObject_Init(&g_WorldObject_Camera, \"CAMERA_H\", -19.6f, -0.8f, -142.2f, 0.0f, 126.7f, 0.0f)); :2427 (chunk(-1,-4) add; !Get(M7S01_PickupCamera=519))")},
        {"object": "STONE3_H", "pos": [-139.5, -0.05, -140.0], "rot0": [0.0, 90.0, -90.0], "driver": "static", "chunkGate": [-4, -4], "eventGate": 487, "eventGatePolarity": "set", "eventGate2": 521, "eventGate2Polarity": "clear", "src": ("map7_s01_2.c:2148 (WorldObject_Init(&g_WorldObject_Stone0, \"STONE3_H\", -139.5f, -0.05f, -140.0f, 0.0f, 90.0f, -90.0f)); :2435 (chunk(-4,-4) add; the Get(487) init branch (:2148; the !487 branch is STONE1_H at (-139.5,-1.35,-140.6) — carried as the animated stoneChoreo entry in _PROP_ANIMS, NOT duplicated here); add gate !Get(M7S01_PickupStoneOfTime=521))")},
        {"object": "KUBOMI_H", "pos": [-139.5, 0.0, -138.1], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-4, -4], "src": ("map7_s01_2.c:2174 (WorldObject_PlacementInit(&g_WorldObject_Kubomi, \"KUBOMI_H\", -139.5f, 0.0f, -138.1f)); :2438 (chunk(-4,-4) add)")},
        {"object": "DOOR_HID", "pos": [182.5247, 0.0, -106.064], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [4, -3], "src": ("map7_s01_2.c:2155 (WorldObject_Init(&g_WorldObject_Door, \"DOOR_HID\", 182.5247f, 0.0f, -106.064f, 0.0f, 0.0f, 0.0f)); :2442 (chunk(4,-3) add)")},
        {"object": "RING_NEA", "pos": [-178.381, -0.5716, -98.846], "rot0": [0.0, 0.0, -32.5], "driver": "static", "chunkGate": [-5, -3], "eventGate": 520, "eventGatePolarity": "clear", "src": ("map7_s01_2.c:2156 (WorldObject_Init(&g_WorldObject_Ring, \"RING_NEA\", -178.381f, -0.5716f, -98.846f, 0.0f, 0.0f, -32.5f)); :2456 (chunk(-5,-3) add; !Get(M7S01_PickupRingOfContract=520))")},
        {"object": "GOFU_B_H", "pos": [-181.9, -0.57, -101.2], "rot0": [0.0, 59.0, 0.0], "driver": "static", "chunkGate": [-5, -3], "eventGate": 536, "eventGatePolarity": "clear", "src": ("map7_s01_2.c:2157 (WorldObject_Init(&g_WorldObject_Gofu_B, \"GOFU_B_H\", -181.9f, -0.57f, -101.2f, 0.0f, 59.0f, 0.0f)); :2460 (chunk(-5,-3) add; !Get(M7S01_PickupCrestOfMercury=536))")},
        {"object": "ANA_HIDE", "pos": [-16.6661, -0.7271, -61.6368], "rot0": [0.0, 90.0, 0.0], "driver": "static", "chunkGate": [-1, -2], "eventGate": 563, "eventGatePolarity": "clear", "src": ("map7_s01_2.c:2171 (WorldObject_Init(&g_WorldObject_Ana, \"ANA_HIDE\", -16.6661f, -0.7271f, -61.6368f, 0.0f, 90.0f, 0.0f)); :2472 (chunk(-1,-2) add; the !Get(563) else branch (the hole))")},
        {"object": "STONE_HI", "pos": [-16.6692, -0.71, -61.533], "rot0": [0.0, 90.0, 0.0], "driver": "static", "chunkGate": [-1, -2], "eventGate": 563, "eventGatePolarity": "set", "src": ("map7_s01_2.c:2172 (WorldObject_Init(&g_WorldObject_Stone1, \"STONE_HI\", -16.6692f, -0.71f, -61.533f, 0.0f, 90.0f, 0.0f)); :2468 (chunk(-1,-2) add; the Get(563) branch)")},
        {"object": "WINDOW_H", "pos": [-16.666, -1.235, -61.503], "rot0": [0.0, 90.0, 0.0], "driver": "static", "chunkGate": [-1, -2], "eventGate": 489, "eventGatePolarity": "set", "src": ("map7_s01_2.c:2173 (WorldObject_Init(&g_WorldObject_Window, \"WINDOW_H\", -16.666f, -1.235f, -61.503f, 0.0f, 90.0f, 0.0f)); :2482 (chunk(-1,-2) add; the Get(489) branch)")},
        {"object": "KEYX1_HI", "pos": [-16.6692, -1.23, -61.6], "rot0": [25.6, 90.0, 0.0], "driver": "static", "chunkGate": [-1, -2], "eventGate": 489, "eventGatePolarity": "clear", "src": ("map7_s01_2.c:2159 (Math_Vector3Set(&g_WorldObject_UnkPos2, Q12(-16.6692f), Q12(-1.23f), Q12(-61.6f))); :2477 (chunk(-1,-2) add; the !Get(489) branch pose/rot (UnkPos2/UnkRot1))")},
        {"object": "KEYX1_HI", "pos": [-16.6692, -1.23, -61.6], "rot0": [-113.0, 90.0, 0.0], "driver": "static", "chunkGate": [-1, -2], "eventGate": 489, "eventGatePolarity": "set", "eventGate2": 526, "eventGate2Polarity": "clear", "src": ("map7_s01_2.c:2159 (Math_Vector3Set(&g_WorldObject_UnkPos2, Q12(-16.6692f), Q12(-1.23f), Q12(-61.6f))); :2486 (chunk(-1,-2) add; the Get(489) branch (UnkRot2); add gate !Get(M7S01_PickupKeyOfHagith=526))")},
        {"object": "KEYX2_HI", "pos": [-16.6692, -1.23, -61.6], "rot0": [126.8, 90.0, 0.0], "driver": "static", "chunkGate": [-1, -2], "eventGate": 489, "eventGatePolarity": "clear", "src": ("map7_s01_2.c:2159 (Math_Vector3Set(&g_WorldObject_UnkPos2, Q12(-16.6692f), Q12(-1.23f), Q12(-61.6f))); :2478 (chunk(-1,-2) add; the !Get(489) branch pose/rot (UnkRot3))")},
        {"object": "KEYX2_HI", "pos": [-16.6692, -1.23, -61.6], "rot0": [90.9, 90.0, 0.0], "driver": "static", "chunkGate": [-1, -2], "eventGate": 489, "eventGatePolarity": "set", "src": ("map7_s01_2.c:2159 (Math_Vector3Set(&g_WorldObject_UnkPos2, Q12(-16.6692f), Q12(-1.23f), Q12(-61.6f))); :2489 (chunk(-1,-2) add; the Get(489) branch (UnkRot4), ungated by pickup)")},
        {"object": "PAD_NEAR", "pos": [-16.6226, -1.2396, -59.0691], "rot0": [0.0, 105.21, 0.0], "driver": "static", "chunkGate": [-1, -2], "src": ("map7_s01_2.c:2114 (WorldObject_PoseInit(&g_WorldObject_UnkPose0, -16.6226f, -1.2396f, -59.0691f, 0.0f, 105.21f, 0.0f)); :2492 (chunk(-1,-2) add; name g_CommonWorldObjectNames[1] (:2113, data.c:54))")},
        {"object": "SHELL_NE", "pos": [-182.949951171875, -1.25, -102.828857421875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-5, -3], "eventGate": 27, "eventGatePolarity": "clear", "pickupId": "RifleShells", "poseBin": "0x800E15C8 (g_WorldObjectPose_RifleShells)", "src": ("map7_s01_2.c:2503 (chunk(-5,-3): !Get(EventFlag_M7S01_RifleShells=27) WorldObjects_CommonAdd(CommonPickupItemId_RifleShells, g_WorldObjectPose_RifleShells)); pose g_WorldObjectPose_RifleShells decoded VERBATIM from VIN/MAP7_S01.BIN (overlay base 0x800C9578, sym.map7_s01.txt:218 @0x800E15C8): pos Q12 raw (-749363, -5120, -421187), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "BULLET_N", "pos": [-20.7998046875, -1.0, -139.599853515625], "rot0": [0.0, 85.95703125, 0.0], "driver": "static", "chunkGate": [-1, -4], "eventGate": 28, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800E15DC (g_WorldObjectPose_HandgunBullets0)", "src": ("map7_s01_2.c:2511 (chunk(-1,-4): !Get(EventFlag_M7S01_HandgunBullets0=28) WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets0)); pose g_WorldObjectPose_HandgunBullets0 decoded VERBATIM from VIN/MAP7_S01.BIN (overlay base 0x800C9578, sym.map7_s01.txt:219 @0x800E15DC): pos Q12 raw (-85196, -4096, -571801), rot raw (0x0000, 0x03D2, 0x0000)")},
        {"object": "DRINK_NE", "pos": [98.599853515625, -1.0, -19.099853515625], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [2, -1], "eventGate": 29, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800E15F0 (g_WorldObjectPose_HealthDrink0)", "src": ("map7_s01_2.c:2519 (chunk(2,-1): !Get(EventFlag_M7S01_HealthDrink0=29) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink0)); pose g_WorldObjectPose_HealthDrink0 decoded VERBATIM from VIN/MAP7_S01.BIN (overlay base 0x800C9578, sym.map7_s01.txt:220 @0x800E15F0): pos Q12 raw (403865, -4096, -78233), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "BULLET_N", "pos": [-182.2998046875, -0.699951171875, -20.449951171875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-5, -1], "eventGate": 30, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800E1604 (g_WorldObjectPose_HandgunBullets1)", "src": ("map7_s01_2.c:2527 (chunk(-5,-1): !Get(EventFlag_M7S01_HandgunBullets1=30) WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets1)); pose g_WorldObjectPose_HandgunBullets1 decoded VERBATIM from VIN/MAP7_S01.BIN (overlay base 0x800C9578, sym.map7_s01.txt:221 @0x800E1604): pos Q12 raw (-746700, -2867, -83763), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "SHOT_NEA", "pos": [-20.5, -0.699951171875, -59.769775390625], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, -2], "eventGate": 31, "eventGatePolarity": "clear", "pickupId": "ShotgunShells", "poseBin": "0x800E1618 (g_WorldObjectPose_ShotgunShells)", "src": ("map7_s01_2.c:2535 (chunk(-1,-2): !Get(EventFlag_M7S01_ShotgunShells=31) WorldObjects_CommonAdd(CommonPickupItemId_ShotgunShells, g_WorldObjectPose_ShotgunShells)); pose g_WorldObjectPose_ShotgunShells decoded VERBATIM from VIN/MAP7_S01.BIN (overlay base 0x800C9578, sym.map7_s01.txt:222 @0x800E1618): pos Q12 raw (-83968, -2867, -244817), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "AIDKIT_N", "pos": [-17.39990234375, -0.5, -58.059814453125], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, -2], "eventGate": 32, "eventGatePolarity": "clear", "pickupId": "FirstAidKit", "poseBin": "0x800E162C (g_WorldObjectPose_FirstAidKit)", "src": ("map7_s01_2.c:2543 (chunk(-1,-2): !Get(EventFlag_M7S01_FirstAidKit=32) WorldObjects_CommonAdd(CommonPickupItemId_FirstAidKit, g_WorldObjectPose_FirstAidKit)); pose g_WorldObjectPose_FirstAidKit decoded VERBATIM from VIN/MAP7_S01.BIN (overlay base 0x800C9578, sym.map7_s01.txt:223 @0x800E162C): pos Q12 raw (-71270, -2048, -237813), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "BULLET_N", "pos": [61.430908203125, -0.89990234375, -57.1279296875], "rot0": [0.0, 14.94140625, 0.0], "driver": "static", "chunkGate": [1, -2], "eventGate": 33, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800E1640 (g_WorldObjectPose_HandgunBullets2)", "src": ("map7_s01_2.c:2551 (chunk(1,-2): !Get(EventFlag_M7S01_HandgunBullets2=33) WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets2)); pose g_WorldObjectPose_HandgunBullets2 decoded VERBATIM from VIN/MAP7_S01.BIN (overlay base 0x800C9578, sym.map7_s01.txt:224 @0x800E1640): pos Q12 raw (251621, -3686, -233996), rot raw (0x0000, 0x00AA, 0x0000)")},
        {"object": "DRINK_NE", "pos": [57.5, -0.89990234375, -61.2998046875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [1, -2], "eventGate": 86, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800E1654 (g_WorldObjectPose_HealthDrink1)", "src": ("map7_s01_2.c:2559 (chunk(1,-2): !Get(EventFlag_M7S01_HealthDrink1=86) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink1)); pose g_WorldObjectPose_HealthDrink1 decoded VERBATIM from VIN/MAP7_S01.BIN (overlay base 0x800C9578, sym.map7_s01.txt:225 @0x800E1654): pos Q12 raw (235520, -3686, -251084), rot raw (0x0000, 0x0000, 0x0000)")},

    ],
    "MAP7_S02": [
        {"object": "DIARY_HI", "pos": [-180.0, 0.0, -140.755], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [-5, -4], "eventGate": 569, "eventGatePolarity": "set", "src": ("map7_s02_2.c:3407 (WorldObject_Init(&g_WorldObject_Diary, \"DIARY_HI\", -180.0f, 0.0f, -140.755f, 0.0f, 180.0f, 0.0f)); :3512 (chunk(-5,-4) add; Get(EventFlag_569))")},
        {"object": "KAIGAR_H", "pos": [56.0, -1.9, -19.25], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [1, -1], "eventGate": 498, "eventGatePolarity": "clear", "src": ("map7_s02_2.c:3413 (Math_Vector3Set(&g_WorldObject_UnkPos0, Q12(56.0f), Q12(-1.9f), Q12(-19.25f))); :3517 (chunk(1,-1) add; KaigaR[Get(498) ? 1 : 0] — the [0] pick)")},
        {"object": "KAIGAR2_", "pos": [56.0, -1.9, -19.25], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [1, -1], "eventGate": 498, "eventGatePolarity": "set", "src": ("map7_s02_2.c:3413 (Math_Vector3Set(&g_WorldObject_UnkPos0, Q12(56.0f), Q12(-1.9f), Q12(-19.25f))); :3517 (chunk(1,-1) add; KaigaR[Get(498) ? 1 : 0] — the [1] pick)")},
        {"object": "KAIGAL_H", "pos": [56.0, -1.9, -21.45], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [1, -1], "eventGate": 499, "eventGatePolarity": "clear", "src": ("map7_s02_2.c:3417 (Math_Vector3Set(&g_WorldObject_UnkPos1, Q12(56.0f), Q12(-1.9f), Q12(-21.45f))); :3518 (chunk(1,-1) add; KaigaL[Get(499) ? 1 : 0] — the [0] pick)")},
        {"object": "KAIGAL2_", "pos": [56.0, -1.9, -21.45], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [1, -1], "eventGate": 499, "eventGatePolarity": "set", "src": ("map7_s02_2.c:3417 (Math_Vector3Set(&g_WorldObject_UnkPos1, Q12(56.0f), Q12(-1.9f), Q12(-21.45f))); :3518 (chunk(1,-1) add; KaigaL[Get(499) ? 1 : 0] — the [1] pick)")},
        {"object": "STONE_HI", "pos": [-16.6692, -0.71, -61.533], "rot0": [0.0, 90.0, 0.0], "driver": "static", "chunkGate": [-1, -2], "src": ("map7_s02_2.c:3479 (WorldObject_Init(&g_WorldObject_Stone, \"STONE_HI\", -16.6692f, -0.71f, -61.533f, 0.0f, 90.0f, 0.0f)); :3522 (chunk(-1,-2) add)")},
        {"object": "WINDOW_H", "pos": [-16.666, -1.235, -61.503], "rot0": [0.0, 90.0, 0.0], "driver": "static", "chunkGate": [-1, -2], "src": ("map7_s02_2.c:3480 (WorldObject_Init(&g_WorldObject_Window, \"WINDOW_H\", -16.666f, -1.235f, -61.503f, 0.0f, 90.0f, 0.0f)); :3523 (chunk(-1,-2) add)")},
        {"object": "PAD_NEAR", "pos": [-16.6226, -1.2396, -59.0691], "rot0": [0.0, 105.21, 0.0], "driver": "static", "chunkGate": [-1, -2], "src": ("map7_s02_2.c:3409 (WorldObject_PoseInit(&g_WorldObject_UnkPose0, -16.6226f, -1.2396f, -59.0691f, 0.0f, 105.21f, 0.0f)); :3524 (chunk(-1,-2) add; name g_CommonWorldObjectNames[1] (:3406, data.c:54))")},
        {"object": "KEYX2_HI", "pos": [-16.6692, -1.23, -61.6], "rot0": [90.9, 90.0, 0.0], "driver": "static", "chunkGate": [-1, -2], "src": ("map7_s02_2.c:3478 (WorldObject_Init(&g_WorldObject_KeyX2, \"KEYX2_HI\", -16.6692f, -1.23f, -61.6f, 90.9f, 90.0f, 0.0f)); :3525 (chunk(-1,-2) add)")},
        {"object": "BED3_HID", "pos": [139.6, 0.0, -59.6], "rot0": [0.0, 90.0, 0.0], "driver": "static", "chunkGate": [3, -2], "eventGate": 551, "eventGatePolarity": "set", "src": ("map7_s02_2.c:3420 (WorldObject_Init(&g_WorldObject_Bed3, \"BED3_HID\", 139.6f, 0.0f, -59.6f, 0.0f, 90.0f, 0.0f)); :3531 (chunk(3,-2) add; Get(EventFlag_551); the cutscene-step add (:1943) is the same bed, cutscene-only)")},
        {"object": "KEY_HIDE", "pos": [140.6558, -0.81, -58.937], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [3, -2], "eventGate": 551, "eventGatePolarity": "set", "eventGate2": 539, "eventGate2Polarity": "clear", "src": ("map7_s02_2.c:3472 (WorldObject_PlacementInit(&g_WorldObject_Key2, \"KEY_HIDE\", 140.6558f, -0.81f, -58.937f)); :3534 (chunk(3,-2) add; Get(551) && !Get(M7S02_PickupDiskOfOuroboros=539) — the disk of Ouroboros)")},
        {"object": "ANK_HIDE", "pos": [21.5767, -1.3956, -100.8592], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, -3], "eventGate": 537, "eventGatePolarity": "clear", "src": ("map7_s02_2.c:3422 (WorldObject_PlacementInit(&g_WorldObject_Ank, \"ANK_HIDE\", 21.5767f, -1.3956f, -100.8592f)); :3542 (chunk(0,-3) add; !Get(M7S02_PickupAnkh=537))")},
        {"object": "REF2_HID", "pos": [20.3, 0.0, -60.75], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, -2], "eventGate": 557, "eventGatePolarity": "set", "src": ("map7_s02_2.c:3424 (WorldObject_PlacementInit(&g_WorldObject_Ref[1], \"REF2_HID\", 20.3f, 0.0f, -60.75f)); :3549 (chunk(0,-2) add; the Get(557) branch (refrigerator open))")},
        {"object": "REF1_HID", "pos": [20.3, 0.0, -60.75], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, -2], "eventGate": 557, "eventGatePolarity": "clear", "src": ("map7_s02_2.c:3423 (WorldObject_PlacementInit(&g_WorldObject_Ref[0], \"REF1_HID\", 20.3f, 0.0f, -60.75f)); :3557 (chunk(0,-2) add; the !Get(557) else branch (refrigerator closed))")},
        {"object": "SWORD_HI", "pos": [20.3, 0.0, -60.75], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, -2], "eventGate": 557, "eventGatePolarity": "clear", "eventGate2": 538, "eventGate2Polarity": "clear", "src": ("map7_s02_2.c:3431 (WorldObject_PlacementInit(&g_WorldObject_Sword, \"SWORD_HI\", 20.3f, 0.0f, -60.75f)); :3560 (chunk(0,-2) add; !Get(557) && !Get(M7S02_PickupDaggerOfMelchior=538) — the dagger of Melchior)")},
        {"object": "CHAIN1_H", "pos": [20.3, 0.0206, -60.75], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, -2], "eventGate": 552, "eventGatePolarity": "set", "src": ("map7_s02_2.c:3430 (WorldObject_PlacementInit(&g_WorldObject_Chain1[1], \"CHAIN1_H\", 20.3f, 0.0206f, -60.75f)); :3566 (chunk(0,-2) add; the Get(552) branch)")},
        {"object": "CHAIN1_N", "pos": [20.3, 0.31, -60.75], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, -2], "eventGate": 552, "eventGatePolarity": "clear", "src": ("map7_s02_2.c:3429 (WorldObject_PlacementInit(&g_WorldObject_Chain1[0], \"CHAIN1_N\", 20.3f, 0.31f, -60.75f)); :3570 (chunk(0,-2) add; the !Get(552) else branch)")},
        {"object": "JELLY_NE", "pos": [62.55, -0.9, -61.05], "rot0": [0.0, 90.0, 0.0], "driver": "static", "chunkGate": [1, -2], "eventGate": 556, "eventGatePolarity": "clear", "src": ("map7_s02_2.c:3432 (WorldObject_Init(&g_WorldObject_Jelly, \"JELLY_NE\", 62.55f, -0.9f, -61.05f, 0.0f, 90.0f, 0.0f)); :3596 (chunk(1,-2) add; !Get(EventFlag_556))")},
        {"object": "KEY_HIDE", "pos": [62.2, 0.0, -61.1], "rot0": [0.0, 0.0, 90.0], "driver": "static", "chunkGate": [1, -2], "eventGate": 556, "eventGatePolarity": "set", "eventGate2": 528, "eventGate2Polarity": "clear", "src": ("map7_s02_2.c:3448 (WorldObject_Init(&g_WorldObject_Key0, \"KEY_HIDE\", 62.2f, 0.0f, -61.1f, 0.0f, 0.0f, 90.0f)); :3600 (chunk(1,-2) add; Get(556) && !Get(M7S02_PickupKeyOfBethor=528) — the key of Bethor)")},
        {"object": "WALL9_HI", "pos": [103.9, 0.0, -99.5], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [2, -3], "eventGate": 560, "eventGatePolarity": "set", "src": ("map7_s02_2.c:3449 (WorldObject_PlacementInit(&g_WorldObject_Wall9, \"WALL9_HI\", 103.9f, 0.0f, -99.5f)); :3607 (chunk(2,-3) add; Get(EventFlag_560))")},
        {"object": "DOOR9_HI", "pos": [104.0, -1.6, -100.2], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [2, -3], "eventGate": 560, "eventGatePolarity": "set", "src": ("map7_s02_2.c:3450 (WorldObject_PlacementInit(&g_WorldObject_Door9, \"DOOR9_HI\", 104.0f, -1.6f, -100.2f)); :3608 (chunk(2,-3) add; Get(EventFlag_560))")},
        {"object": "GOFU_HID", "pos": [17.072, -1.6, -19.2], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [0, -1], "eventGate": 535, "eventGatePolarity": "clear", "src": ("map7_s02_2.c:3451 (WorldObject_PlacementInit(&g_WorldObject_Gofu, \"GOFU_HID\", 17.072f, -1.6f, -19.2f)); :3615 (chunk(0,-1) add; !Get(M7S01_PickupAmuletOfSolomon=535))")},
        {"object": "DRIVER_H", "pos": [-19.2, 0.0, -97.45], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, -3], "eventGate": 523, "eventGatePolarity": "clear", "src": ("map7_s02_2.c:3452 (WorldObject_PlacementInit(&g_WorldObject_Driver, \"DRIVER_H\", -19.2f, 0.0f, -97.45f)); :3622 (chunk(-1,-3) add; !Get(M7S01_PickupScrewdriver=523))")},
        {"object": "ZUKAN_HI", "pos": [99.8, 0.0, -20.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [2, -1], "src": ("map7_s02_2.c:3453 (WorldObject_PlacementInit(&g_WorldObject_Zukan, \"ZUKAN_HI\", 99.8f, 0.0f, -20.0f)); :3627 (chunk(2,-1) add)")},
        {"object": "SCRAP_HI", "pos": [100.0, 0.0, -20.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [2, -1], "eventGate": 393, "eventGatePolarity": "set", "src": ("map7_s02_2.c:3454 (WorldObject_PlacementInit(&g_WorldObject_Scrap, \"SCRAP_HI\", 100.0f, 0.0f, -20.0f)); :3630 (chunk(2,-1) add; Get(M5S03_SeenSecondNewspaper=393))")},
        {"object": "KEY_HIDE", "pos": [-60.0, 0.0, -140.8], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [-2, -4], "eventGate": 486, "eventGatePolarity": "set", "eventGate2": 529, "eventGate2Polarity": "clear", "src": ("map7_s02_2.c:3460 (WorldObject_PoseInit(&g_WorldObject_UnkPose2, -60.0f, 0.0f, -140.8f, 0.0f, 180.0f, 0.0f)); :3639 (chunk(-2,-4) add; name g_WorldObject_Key1 (ModelNameSet :3451); Get(486) && !Get(M7S02_PickupKeyOfAratron=529) — key of Aratron)")},
        {"object": "FUTA2_HI", "pos": [-60.0, 0.0, -140.8], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [-2, -4], "eventGate": 486, "eventGatePolarity": "set", "src": ("map7_s02_2.c:3460 (WorldObject_PoseInit(&g_WorldObject_UnkPose2, -60.0f, 0.0f, -140.8f, 0.0f, 180.0f, 0.0f)); :3641 (chunk(-2,-4) add; name g_WorldObject_Futa[1]; the Get(486) branch)")},
        {"object": "FUTA1_HI", "pos": [-60.0, 0.0, -140.8], "rot0": [0.0, 180.0, 0.0], "driver": "static", "chunkGate": [-2, -4], "eventGate": 486, "eventGatePolarity": "clear", "src": ("map7_s02_2.c:3460 (WorldObject_PoseInit(&g_WorldObject_UnkPose2, -60.0f, 0.0f, -140.8f, 0.0f, 180.0f, 0.0f)); :3645 (chunk(-2,-4) add; name g_WorldObject_Futa[0]; the !Get(486) else branch)")},
        {"object": "KUBOMI_H", "pos": [-139.5, 0.0, -138.1], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-4, -4], "src": ("map7_s02_2.c:3481 (WorldObject_PlacementInit(&g_WorldObject_Kubomi, \"KUBOMI_H\", -139.5f, 0.0f, -138.1f)); :3667 (chunk(-4,-4) add)")},
        {"object": "CAMERA_H", "pos": [-19.6, -0.8, -142.2], "rot0": [0.0, 126.7, 0.0], "driver": "static", "chunkGate": [-1, -4], "eventGate": 519, "eventGatePolarity": "clear", "src": ("map7_s02_2.c:3461 (WorldObject_Init(&g_WorldObject_Camera, \"CAMERA_H\", -19.6f, -0.8f, -142.2f, 0.0f, 126.7f, 0.0f)); :3673 (chunk(-1,-4) add; !Get(M7S01_PickupCamera=519))")},
        {"object": "DOOR_HID", "pos": [182.5247, 0.0, -106.064], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [4, -3], "src": ("map7_s02_2.c:3462 (WorldObject_Init(&g_WorldObject_Door, \"DOOR_HID\", 182.5247f, 0.0f, -106.064f, 0.0f, 0.0f, 0.0f)); :3678 (chunk(4,-3) add)")},
        {"object": "RING_NEA", "pos": [-178.381, -0.5716, -98.846], "rot0": [0.0, 0.0, -32.5], "driver": "static", "chunkGate": [-5, -3], "eventGate": 520, "eventGatePolarity": "clear", "src": ("map7_s02_2.c:3463 (WorldObject_Init(&g_WorldObject_Ring, \"RING_NEA\", -178.381f, -0.5716f, -98.846f, 0.0f, 0.0f, -32.5f)); :3692 (chunk(-5,-3) add; !Get(M7S01_PickupRingOfContract=520))")},
        {"object": "GOFU_B_H", "pos": [-181.9, -0.57, -101.2], "rot0": [0.0, 59.0, 0.0], "driver": "static", "chunkGate": [-5, -3], "eventGate": 536, "eventGatePolarity": "clear", "src": ("map7_s02_2.c:3464 (WorldObject_Init(&g_WorldObject_Gofu_B, \"GOFU_B_H\", -181.9f, -0.57f, -101.2f, 0.0f, 59.0f, 0.0f)); :3696 (chunk(-5,-3) add; !Get(M7S01_PickupCrestOfMercury=536))")},
        {"object": "GOFUA_HI", "pos": [59.7776, -1.8433, -96.1695], "rot0": [0.0, 90.0, 0.0], "driver": "static", "chunkGate": [1, -3], "eventGate": 540, "eventGatePolarity": "set", "src": ("map7_s02_2.c:3473 (WorldObject_Init(&g_WorldObject_GofuA[0], \"GOFUA_HI\", 59.7776f, -1.8433f, -96.1695f, 0.0f, 90.0f, 0.0f)); :3703 (chunk(1,-3) add; Get(EventFlag_540))")},
        {"object": "GOFUB_HI", "pos": [59.77, -1.2757, -95.924], "rot0": [90.0, 180.0, 0.0], "driver": "static", "chunkGate": [1, -3], "eventGate": 541, "eventGatePolarity": "set", "src": ("map7_s02_2.c:3474 (WorldObject_Init(&g_WorldObject_GofuA[1], \"GOFUB_HI\", 59.77f, -1.2757f, -95.924f, 90.0f, 180.0f, 0.0f)); :3708 (chunk(1,-3) add; Get(EventFlag_541))")},
        {"object": "GOFUC_HI", "pos": [60.2471, -1.8104, -95.917], "rot0": [0.0, 90.0, 0.0], "driver": "static", "chunkGate": [1, -3], "eventGate": 542, "eventGatePolarity": "set", "src": ("map7_s02_2.c:3475 (WorldObject_Init(&g_WorldObject_GofuA[2], \"GOFUC_HI\", 60.2471f, -1.8104f, -95.917f, 0.0f, 90.0f, 0.0f)); :3713 (chunk(1,-3) add; Get(EventFlag_542))")},
        {"object": "GOFUD_HI", "pos": [59.9993, -1.5943, -95.9087], "rot0": [90.0, 0.0, 0.0], "driver": "static", "chunkGate": [1, -3], "eventGate": 543, "eventGatePolarity": "set", "src": ("map7_s02_2.c:3476 (WorldObject_Init(&g_WorldObject_GofuA[3], \"GOFUD_HI\", 59.9993f, -1.5943f, -95.9087f, 90.0f, 0.0f, 0.0f)); :3718 (chunk(1,-3) add; Get(EventFlag_543))")},
        {"object": "GOFUE_HI", "pos": [60.2496, -1.2691, -95.9105], "rot0": [90.0, 0.0, 0.0], "driver": "static", "chunkGate": [1, -3], "eventGate": 544, "eventGatePolarity": "set", "src": ("map7_s02_2.c:3477 (WorldObject_Init(&g_WorldObject_GofuA[4], \"GOFUE_HI\", 60.2496f, -1.2691f, -95.9105f, 90.0f, 0.0f, 0.0f)); :3723 (chunk(1,-3) add; Get(EventFlag_544))")},
        {"object": "PAD_NEAR", "pos": [58.9993, -0.82, -99.0521], "rot0": [0.0, -86.1, 0.0], "driver": "static", "chunkGate": [1, -3], "src": ("map7_s02_2.c:3410 (WorldObject_PoseInit(&g_WorldObject_UnkPose1, 58.9993f, -0.82f, -99.0521f, 0.0f, -86.1f, 0.0f)); :3726 (chunk(1,-3) add; name g_CommonWorldObjectNames[1]; the second SavePad pose (UnkPose1))")},
        {"object": "SHELL_NE", "pos": [-182.949951171875, -1.25, -102.828857421875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-5, -3], "eventGate": 27, "eventGatePolarity": "clear", "pickupId": "RifleShells", "poseBin": "0x800E9E24 (g_WorldObjectPose_RifleShells)", "src": ("map7_s02_2.c:3772 (chunk(-5,-3): !Get(EventFlag_M7S01_RifleShells=27) WorldObjects_CommonAdd(CommonPickupItemId_RifleShells, g_WorldObjectPose_RifleShells)); pose g_WorldObjectPose_RifleShells decoded VERBATIM from VIN/MAP7_S02.BIN (overlay base 0x800C9578, sym.map7_s02.txt:243 @0x800E9E24): pos Q12 raw (-749363, -5120, -421187), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "BULLET_N", "pos": [-20.7998046875, -1.0, -139.599853515625], "rot0": [0.0, 85.95703125, 0.0], "driver": "static", "chunkGate": [-1, -4], "eventGate": 28, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800E9E38 (g_WorldObjectPose_HandgunBullets0)", "src": ("map7_s02_2.c:3780 (chunk(-1,-4): !Get(EventFlag_M7S01_HandgunBullets0=28) WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets0)); pose g_WorldObjectPose_HandgunBullets0 decoded VERBATIM from VIN/MAP7_S02.BIN (overlay base 0x800C9578, sym.map7_s02.txt:244 @0x800E9E38): pos Q12 raw (-85196, -4096, -571801), rot raw (0x0000, 0x03D2, 0x0000)")},
        {"object": "DRINK_NE", "pos": [98.599853515625, -1.0, -19.099853515625], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [2, -1], "eventGate": 29, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800E9E4C (g_WorldObjectPose_HealthDrink0)", "src": ("map7_s02_2.c:3788 (chunk(2,-1): !Get(EventFlag_M7S01_HealthDrink0=29) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink0)); pose g_WorldObjectPose_HealthDrink0 decoded VERBATIM from VIN/MAP7_S02.BIN (overlay base 0x800C9578, sym.map7_s02.txt:245 @0x800E9E4C): pos Q12 raw (403865, -4096, -78233), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "BULLET_N", "pos": [-182.2998046875, -0.699951171875, -20.449951171875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-5, -1], "eventGate": 30, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800E9E60 (g_WorldObjectPose_HandgunBullets1)", "src": ("map7_s02_2.c:3796 (chunk(-5,-1): !Get(EventFlag_M7S01_HandgunBullets1=30) WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets1)); pose g_WorldObjectPose_HandgunBullets1 decoded VERBATIM from VIN/MAP7_S02.BIN (overlay base 0x800C9578, sym.map7_s02.txt:246 @0x800E9E60): pos Q12 raw (-746700, -2867, -83763), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "SHOT_NEA", "pos": [-20.5, -0.699951171875, -59.769775390625], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, -2], "eventGate": 31, "eventGatePolarity": "clear", "pickupId": "ShotgunShells", "poseBin": "0x800E9E74 (g_WorldObjectPose_ShotgunShells)", "src": ("map7_s02_2.c:3804 (chunk(-1,-2): !Get(EventFlag_M7S01_ShotgunShells=31) WorldObjects_CommonAdd(CommonPickupItemId_ShotgunShells, g_WorldObjectPose_ShotgunShells)); pose g_WorldObjectPose_ShotgunShells decoded VERBATIM from VIN/MAP7_S02.BIN (overlay base 0x800C9578, sym.map7_s02.txt:247 @0x800E9E74): pos Q12 raw (-83968, -2867, -244817), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "AIDKIT_N", "pos": [-17.39990234375, -0.5, -58.059814453125], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [-1, -2], "eventGate": 32, "eventGatePolarity": "clear", "pickupId": "FirstAidKit", "poseBin": "0x800E9E88 (g_WorldObjectPose_FirstAidKit)", "src": ("map7_s02_2.c:3812 (chunk(-1,-2): !Get(EventFlag_M7S01_FirstAidKit=32) WorldObjects_CommonAdd(CommonPickupItemId_FirstAidKit, g_WorldObjectPose_FirstAidKit)); pose g_WorldObjectPose_FirstAidKit decoded VERBATIM from VIN/MAP7_S02.BIN (overlay base 0x800C9578, sym.map7_s02.txt:248 @0x800E9E88): pos Q12 raw (-71270, -2048, -237813), rot raw (0x0000, 0x0000, 0x0000)")},
        {"object": "BULLET_N", "pos": [61.430908203125, -0.89990234375, -57.1279296875], "rot0": [0.0, 14.94140625, 0.0], "driver": "static", "chunkGate": [1, -2], "eventGate": 33, "eventGatePolarity": "clear", "pickupId": "HandgunBullets", "poseBin": "0x800E9E9C (g_WorldObjectPose_HandgunBullets2)", "src": ("map7_s02_2.c:3820 (chunk(1,-2): !Get(EventFlag_M7S01_HandgunBullets2=33) WorldObjects_CommonAdd(CommonPickupItemId_HandgunBullets, g_WorldObjectPose_HandgunBullets2)); pose g_WorldObjectPose_HandgunBullets2 decoded VERBATIM from VIN/MAP7_S02.BIN (overlay base 0x800C9578, sym.map7_s02.txt:249 @0x800E9E9C): pos Q12 raw (251621, -3686, -233996), rot raw (0x0000, 0x00AA, 0x0000)")},
        {"object": "DRINK_NE", "pos": [57.5, -0.89990234375, -61.2998046875], "rot0": [0.0, 0.0, 0.0], "driver": "static", "chunkGate": [1, -2], "eventGate": 86, "eventGatePolarity": "clear", "pickupId": "HealthDrink", "poseBin": "0x800E9EB0 (g_WorldObjectPose_HealthDrink1)", "src": ("map7_s02_2.c:3828 (chunk(1,-2): !Get(EventFlag_M7S01_HealthDrink1=86) WorldObjects_CommonAdd(CommonPickupItemId_HealthDrink, g_WorldObjectPose_HealthDrink1)); pose g_WorldObjectPose_HealthDrink1 decoded VERBATIM from VIN/MAP7_S02.BIN (overlay base 0x800C9578, sym.map7_s02.txt:250 @0x800E9EB0): pos Q12 raw (235520, -3686, -251084), rot raw (0x0000, 0x0000, 0x0000)")},

    ],
    "MAP7_S03": [
        {"object": "NU_HIDE", "pos": [139.7, 0.0, -99.1], "rot0": [0.0, -90.0, 0.0], "driver": "static", "src": ("map7_s03_3.c:8153 (WorldObject_Init(&g_WorldObject_Nu, \"NU_HIDE\", 139.7f, 0.0f, -99.1f, 0.0f, -90.0f, 0.0f))")},
        {"object": "BABY_HID", "pos": [140.0, 0.0, -100.0], "rot0": [0.0, 0.0, 0.0], "driver": "static", "src": ("map7_s03_3.c:8154 (WorldObject_Init(&g_WorldObject_Baby, \"BABY_HID\", 140.0f, 0.0f, -100.0f, 0.0f, 0.0f, 0.0f))")},
    ],
}

def _room_prop_anims(room_name, max_entries=64):
    """v3 propAnims — the FULL animated-WorldObjects catalog
    (download/session12_evidence/ALL_ANIMATED_OBJECTS_CATALOG.md; 3 parallel
    decomp sweeps, every value verbatim file:line cited).

    Entries with a concrete pos list attach to the room whose 40m cell
    contains them (cell from the filename digits, CHUNK_SIZE 40). Entries
    with pos=None / table refs / cutscene-only / non-object drivers (ripple,
    flicker) attach to EVERY room of the overlay's AREA TAG as `manifest`
    entries — consumers render the driver effects regardless of room cell
    (the engine updates them per overlay, not per room)."""
    out = []
    tag = _room_tag(room_name)
    if len(room_name) != len(tag) + 4 or len(tag) == 0:
        return out
    hexpart = room_name[len(tag):len(tag) + 4].upper()
    if len(hexpart) != 4 or not all(c in "0123456789ABCDEF" for c in hexpart):
        return out
    try:
        hx = int(hexpart[:2], 16)
        hz = int(hexpart[2:4], 16)
    except ValueError:
        return out
    rcx = hx - 256 if hx > 127 else hx
    rcz = hz - 256 if hz > 127 else hz
    # v40: the animated catalog AND the static WorldObjects catalog (the
    # positioned scenery the game adds with no animation driver — SavePads,
    # notes/maps, sign posts, fixed pickups; every value verbatim, R5).
    _catalogs = [(_PROP_ANIMS, False), (_STATIC_WORLD_OBJECTS, True)]
    for _cat, _is_static in _catalogs:
      for overlay, entries in _cat.items():
        if _OVERLAY_TO_TAG.get(overlay) != tag:
            continue
        for e in entries:
            pos = e.get("pos")
            entry = dict(e)
            entry["overlay"] = overlay
            # v27.2: attachRoom override — the engine adds some objects
            # from the PLAYER's room chunk even when their pos cell maps
            # to a different (or nonexistent) room (e.g. the drawbridge
            # second pair: MAP_CHUNK_CELL(-2,8) = THRFE08, pos cell
            # (-1,9) = THRFF09 which does not exist on disc).
            _aroom = e.get("attachRoom")
            if _aroom is not None and room_name.upper() != _aroom.upper():
                continue
            # v27: posPerInst entries (fanArray) attach by their FIRST
            # instance pose cell — the engine adds the array only in that
            # one chunk (map4_s02 PLAYER_IN_MAP_CHUNK(1,0)).
            # W63 (f3): attach:"tag-manifest" — the engine adds SOME
            # posPerInst arrays OVERLAY-WIDE, with NO player-chunk gate:
            # the carousel horses (map6_s04_2.c:3546-3645 — no
            # PLAYER_IN_MAP_CHUNK anywhere in the overlay; the per-frame
            # add is gated by the event flags (!Get(443) || Get(467),
            # :3546) + the per-instance Vw_AabbVisibleInScreenCheck
            # (:3621) ONLY). The FIRST-instance cell still computes the
            # pos fields verbatim (the entry is byte-identical to the
            # v27 attach wherever that matched, e.g. APU0002); every
            # room of the overlay's AREA TAG carries the manifest entry
            # (the pre-v36 attach, restored explicitly with the data).
            _manifest = e.get("attach") == "tag-manifest"
            if _manifest:
                # emission-control key only (the decomp citation lives in
                # the catalog + the W63 comment above) — stripped from the
                # emitted entry so the v27-attached rooms (APU0002) keep a
                # byte-identical emission.
                entry.pop("attach", None)
            _ppc = e.get("posPerInst")
            if pos is None and isinstance(_ppc, list) and _ppc:
                pos = _ppc[0]
            entry["posUnits"] = "engine Q12 meters (y-down)" \
                if isinstance(pos, list) else "manifest (overlay-level)"
            if isinstance(pos, list) and len(pos) >= 3 and \
                    all(isinstance(v, (int, float)) for v in pos):
                if _aroom is None:
                    # pos-cell attach (the default); attachRoom entries are
                    # governed by the override above instead
                    pcx = int(pos[0] // 40)
                    pcz = int(pos[2] // 40)
                    if (pcx != rcx or pcz != rcz) and not _manifest:
                        continue
                # v27.2: the WorldObjects_Add Q8 grid on the emitted pose
                entry["pos"] = [
                    _wo_q8_pos(pos[0]), _wo_q8_pos(pos[1]), _wo_q8_pos(pos[2])]
            # v27.2: rot0 on the engine's WorldObjects_Add Q10 grid (x/z)
            r0 = entry.get("rot0")
            if isinstance(r0, list) and len(r0) == 3 and \
                    all(isinstance(v, (int, float)) for v in r0):
                entry["rot0"] = [_wo_q10_rot(r0[0]), r0[1], _wo_q10_rot(r0[2])]
            if isinstance(entry.get("posPerInst"), list):
                entry["posPerInst"] = [
                    [_wo_q8_pos(p[0]), _wo_q8_pos(p[1]), _wo_q8_pos(p[2])]
                    if isinstance(p, list) and len(p) == 3 else p
                    for p in entry["posPerInst"]]
            # v40 (audit B-F1 guard): a LOUD warning when a static entry's
            # pos cell disagrees with its authored chunkGate — the F1-class
            # pose-decode error signature (the entry then lands in a room
            # whose PLAYER_IN_MAP_CHUNK never matches the gate and the
            # object is invisible everywhere).
            if _is_static and isinstance(pos, list) and \
                    isinstance(entry.get("chunkGate"), list):
                pcx = int(pos[0] // 40); pcz = int(pos[2] // 40)
                gx, gz = entry["chunkGate"][0], entry["chunkGate"][1]
                gxv = gx if not isinstance(gx, str) else None
                gzv = gz if not isinstance(gz, str) else None
                if gxv is not None and gzv is not None and (pcx != gxv or pcz != gzv):
                    logging.warning(
                        "%s: static '%s' pos cell (%d,%d) != chunkGate (%s,%s) "
                        "— check the pose decode",
                        room_name, entry.get("object"), pcx, pcz, gx, gz)
            out.append(entry)
    # v40 (audit B-F3): dedupe IDENTICAL statics that sibling overlays of
    # the SAME area tag add at the same pose (HP0003 was getting 3x
    # PAD_NEAR + 3x MAP_HIDE + 3x MAP2_HID + 3x AIDKIT_N — the same-tag
    # overlays each carry their own copy for the shared cell; the game
    # runs only ONE overlay's init per visit, so ONE copy is engine-true
    # for any state a player can see). Key = object + pos + rot0 (the
    # verbatim pose identity).
    seen_static = {}
    dedup_out = []
    for e in out:
        if e.get("driver") != "static":
            dedup_out.append(e); continue
        key = (e.get("object"),
               tuple(round(v, 4) for v in e.get("pos", ())) if isinstance(e.get("pos"), list) else None,
               tuple(round(v, 4) for v in e.get("rot0", ())) if isinstance(e.get("rot0"), list) else None)
        if key in seen_static:
            logging.info(
                "%s: static '%s' dedup (overlay %s == overlay %s pose)",
                room_name, e.get("object"), e.get("overlay"), seen_static[key])
            continue
        seen_static[key] = e.get("overlay")
        dedup_out.append(e)
    return dedup_out[:max_entries]


def _anim_initial_poses(e, rng_seed="sh1x-v27"):
    """v27: the engine t=0 WorldObject poses for ONE catalog anim entry,
    as engine meters (y-down). Multi-instance drivers get one pose per
    instance (the same math the engine runs at update t=0 / its INIT):
      * default            -> the authored pos
      * posPerInst         -> the per-instance list (fanArray; the verbatim
                              switch semantics of map4_s02.c:108-118)
      * gravityScatter     -> 16 deterministic rolls in the verbatim init
                              ranges (map7_s02_2.c:3476-3488; engine rolls
                              Rng_Rand16 at init - unknowable exactly, the
                              RANGES are verbatim; fixed seed = reproducible
                              builds)
      * ferrisWheel        -> the 5 arm poses at master=0 (map6_s04_2.c:
                              3814-3845: angle = -739+i*307 Q12_ANGLE
                              counts, pos = (8.7, 10*cos(a)-13.8, 10*sin(a)-28));
                              CABIN entries ("cabin": true — FWBOX1_B/
                              FWBOX2_B) ride radius 11.25 instead of 10
                              (:3829-3831), pendulum angle 0 at t=0
                              (D_800EBB10 statics start 0, :3832); the
                              two cabins are PARITY-selected per arm
                              (WorldObjects_Add(&g_WorldObject7
                              [(D_800EBB34+i)&1], :3838) — ONE cabin
                              per arm; t=0 = FWBOX1_B arms 0,2,4 +
                              FWBOX2_B arms 1,3; "parityMod" filters)
      * lissajousOrbit     -> the 12 balloon poses at master=0 (3856-3874)
    Entries whose pos is not a concrete list of numbers return [] (no
    emission - the position data is not in the decomp repo)."""
    drv = e.get("driver", "")
    pos = e.get("pos")
    if drv == "ferrisWheel":
        out = []
        # cabins (FWBOX1_B/FWBOX2_B) sit at radius 11.25 on the same arm
        # angles (map6_s04_2.c:3829-3831); the wheel models at 10
        # (:3819-3822). Pendulum rot.vx = D_800EBB10[i]>>12 = 0 at t=0.
        radius = 11.25 if e.get("cabin") else 10.0
        # V45 R2-F1 (AUDIT_V45_R2.md finding 1): the engine adds ONE cabin
        # per arm, parity-selected — WorldObjects_Add(&g_WorldObject7
        # [(D_800EBB34+i)&1], ...) at map6_s04_2.c:3838 (FWBOX1_B at
        # g_WorldObject7[0], FWBOX2_B at [1]; the names at :3439-3440).
        # The BSS wrap counter D_800EBB34 starts 0, so t=0 gives FWBOX1_B
        # the EVEN arms (0,2,4) and FWBOX2_B the ODD arms (1,3) — 5
        # cabin instances total, not 5+5. "parityMod" (0/1 on the two
        # cabin catalog entries) filters; the 3 backing models carry no
        # parityMod and keep all 5 arms (the engine's for(j<3) adds all
        # three per arm, :3821-3824). The t=0 pose math is unchanged.
        parity = e.get("parityMod")
        for i in range(int(e.get("arms", 5))):
            if parity is not None and (i & 1) != parity:
                continue          # g_WorldObject7[(0+i)&1] at t=0
            a_cnt = e.get("arm0Raw", -739) + i * e.get("armStepRaw", 307)
            a = math.radians(a_cnt * 360.0 / 4096.0)
            out.append([8.7, radius * math.cos(a) - 13.8,
                        radius * math.sin(a) - 28.0])
        return out
    if drv == "lissajousOrbit":
        out = []
        for i in range(int(e.get("count", 12))):
            # engine (map6_s04_2.c:3856-3860): aq = Math_Sin(0 + i<<10)/30
            # and ryCnt = (i<<12)/12 — INTEGER DIVISION, C semantics:
            # TRUNCATION TOWARD ZERO. v46 (B9-3): the old comment claimed
            # "all operands positive here so // is exact" — FALSE for
            # i in {3,7,11}: Math_Sin(3<<10) = sin(270 deg) = -4096, and
            # the C computes -4096/30 = -136 while Python's // floors to
            # -137 (a 6 mm y error + a temp/xz error on those seats'
            # t=0 poses; the live driver sh1_render.c:2345 truncs
            # correctly, only the static emission was wrong).
            sin_v = int(math.sin((i << 10) * (2.0 * math.pi / 4096.0)) * 4096.0)
            aq = -(-sin_v // 30) if sin_v < 0 else sin_v // 30   # C trunc
            vy = math.sin(aq * math.pi / 2048.0) * 4.0 - 1.5
            temp = math.cos(aq * math.pi / 2048.0) * 4.0
            ry_cnt = (i << 12) // 12             # int div, verbatim
            ry = math.radians(ry_cnt * 360.0 / 4096.0)
            out.append([temp * math.sin(ry) - 16.0, vy,
                        temp * math.cos(ry) - 64.0])
        return out
    if drv == "gravityScatter":
        import random as _random
        rng = _random.Random(f"{rng_seed}:{e.get('object')}")
        out = []
        n = int(e.get("count", 16))
        # engine (map7_s02_2.c:3476-3488): position rolls are
        # Rng_GenerateInt(Q12(lo), Q12(hi) - 1) — INCLUSIVE INTEGER raw
        # ranges (rng.h:62-63); reproduce them exactly in Q12 raws.
        ry = e.get("initRangeY", [-1.45, -1.3501])
        rz = e.get("initRangeZ", [-61.07, -60.93])
        ry0, ry1 = int(ry[0] * 4096.0), int(ry[1] * 4096.0) - 1
        rz0, rz1 = int(rz[0] * 4096.0), int(rz[1] * 4096.0) - 1
        px = float(pos[0])
        for i in range(n):
            out.append([px, rng.randint(ry0, ry1) / 4096.0,
                        rng.randint(rz0, rz1) / 4096.0])
        return out
    if drv == "scrollBelt":
        # map7_s03_3.c:8331-8344: 3 segment copies vz = base, base-20,
        # base+20 (g_WorldObject_UnkPos (100,0,-140)); scroll = 0 at t=0.
        n = int(e.get("count", 3))
        sp = float(e.get("spacing", 20.0))
        out = []
        for i in range(n):
            off = 0.0 if i == 0 else (-sp if i == 1 else sp)
            out.append([float(pos[0]), float(pos[1]),
                        float(pos[2]) + off])
        return out
    if isinstance(e.get("posPerInst"), list) and e["posPerInst"]:
        return [list(p) for p in e["posPerInst"]
                if isinstance(p, list) and len(p) == 3]
    if isinstance(pos, list) and len(pos) >= 3 and \
            all(isinstance(v, (int, float)) for v in pos):
        return [list(pos)]
    return []


# ---------------------------------------------------------------------------
# TIM texture decoding (PS1 4bpp/8bpp CLUT images)
# ---------------------------------------------------------------------------
class TimFile:
    """Parsed 4bpp/8bpp CLUT TIM. Decodes palette variants on demand.

    W80 (the owner's CLUT/4-8bpp pipeline item): 8bpp CLUT TIMs decode
    with the PS1 GPU's own fetch semantics — swanstation
    gpu_sw_backend.cpp:105-113 (GPUTextureMode::Palette8Bit):
    halfword = VRAM(tpage_x + u/2, tpage_y + v), byte = hw >> ((u%2)*8)
    (LOW byte = the EVEN texel), CLUT entry = VRAM(clut_x + index,
    clut_y) — a single FIXED 256-entry row (the 8bpp lookup never steps
    to another row; x alone wraps % VRAM_WIDTH, gpu_sw_backend.cpp:111
    — a row-base near the right edge wraps WITHIN the row).  The C
    twin's own TIM viewer has decoded 8bpp this way since V43 E-17-2
    (sh1_tim_viewer.c:102-114); this closes the same gap on the ripper
    side.  Direct-color TIMs (bpp 2/3) stay unsupported (SH1 room packs
    never reference them; a CLUT block is required)."""

    def __init__(self, name, data):
        self.name = name
        self.data = data
        self.problems = []
        if len(data) < 20:
            raise ValueError(f"TIM too small ({len(data)} bytes)")
        if data[0] != 0x10:
            raise ValueError(f"bad TIM id 0x{data[0]:02X}")
        self.flags = data[4]
        self.bpp = self.flags & 3
        self.has_clut = bool((self.flags >> 3) & 1)
        if not self.has_clut:
            raise ValueError("TIM has no CLUT (direct-color TIMs unsupported)")
        if self.bpp not in (0, 1):
            raise ValueError(
                f"TIM bpp={self.bpp} (4bpp/8bpp CLUT only; direct-color "
                f"TIMs unsupported)")
        self.clut_len = u32(data, 8)
        self.clut_x, self.clut_y = u16(data, 12), u16(data, 14)
        self.clut_w, self.clut_h = u16(data, 16), u16(data, 18)
        self.clut_data = data[20:8 + self.clut_len]
        io = 8 + self.clut_len
        self.img_len = u32(data, io)
        self.img_x, self.img_y = u16(data, io + 4), u16(data, io + 6)
        self.img_w, self.img_h = u16(data, io + 8), u16(data, io + 10)
        self.img_data = data[io + 12:io + 12 + self.img_w * 2 * self.img_h]
        # texel width: 4bpp packs 4 texels/halfword, 8bpp packs 2
        self.width = self.img_w * (4 if self.bpp == 0 else 2)
        self.height = self.img_h
        if len(self.clut_data) < self.clut_w * 2 * self.clut_h:
            self.problems.append("CLUT truncated")
        if len(self.img_data) < self.img_w * 2 * self.img_h:
            self.problems.append("image data truncated")

    def palette(self, cba):
        """Return the palette (u16 array) selected by a pack's cba field.

        Both bpp: the cba's (px, py) selects the ROW py of the CLUT block
        (the game's cba is block-relative — every shipped room TIM's CLUT
        block loads at VRAM (0,0) and the pack cbas carry px=0, py=0..15,
        e.g. THRF9FD's THR7201F rows 0..13; the C twin sh1_tim_viewer.c:54-58
        indexes the same block rows).  The hardware LOOKUP is then one FIXED
        row — GetPixel(XBase + index, YBase), x alone wrapping % VRAM_WIDTH
        (swanstation gpu_sw_backend.cpp:101/:112) — the 16/256 entries never
        step into the next row.  4bpp reads 16 entries (legacy-identical);
        8bpp (W80) reads up to 256.  An 8bpp row py outside the block or a
        256-entry read past the block's right edge reads NEIGHBOR VRAM on
        hardware; here it is 0x0000 (the same stale-VRAM-models-as-0 choice
        as the TV-paint plane, sh1_scene.c sh_tvpaint_vram) and reported
        loudly.  (Shipped 8bpp census: 141/142 TIMs carry exactly one 256x1
        row; the one 256x2 is COLORS.TIM.)"""
        px = (cba & 0x3F) << 4
        py = (cba & 0x7FC0) >> 6
        if self.bpp == 0:
            off = py * self.clut_w * 2 + px * 2  # VRAM-linear (legacy-identical)
            if off + 32 > len(self.clut_data):
                raise ValueError(f"palette ({px},{py}) outside CLUT "
                                 f"({self.clut_w}x{self.clut_h})")
            return struct.unpack_from("<16H", self.clut_data, off), py
        # 8bpp: the packet's row py of the block, the fixed-row fetch
        if px + 256 > self.clut_w:
            self.problems.append(
                f"8bpp cba clut x {px} + 256 > CLUT width {self.clut_w} - "
                f"entries past the block read neighbor VRAM on hardware, "
                f"decoded as 0x0000")
        if py >= self.clut_h:
            self.problems.append(
                f"8bpp cba clut row {py} outside the CLUT block "
                f"({self.clut_w}x{self.clut_h}) - hardware reads a "
                f"neighbor VRAM row; decoded as 0x0000")
            return (0,) * 256, py
        off = py * self.clut_w * 2 + px * 2
        n = max(0, min(256, self.clut_w - px))
        entries = (struct.unpack_from(f"<{n}H", self.clut_data, off)
                   if n > 0 else ())
        return tuple(entries) + (0,) * (256 - len(entries)), py

    def decode(self, palette, stp):
        """Decode full image with given palette; PS1 alpha rules (legacy-identical).

        stp=0 : color==0x0000 -> alpha 0 ; else 255
        stp=1 : 0x0000 -> 0 ; 0x8000 -> 127 ; STP bit set -> 127 ; else 255
        Color 5->8 bit conversion uses PS1 DAC bit replication (v<<3 | v>>2);
        DEVIATION from legacy which truncated v*8.226 (loses the top level: 31->254).
        8bpp (W80): 2 texels per halfword — LOW byte = the even texel,
        high byte the odd (swanstation (u%2)*8 select, gpu_sw_backend.cpp:110;
        the C twin sh1_tim_viewer.c:112-114, V43 E-17-2).
        """
        h, w = self.height, self.width
        img = np.frombuffer(self.img_data, dtype=np.uint8)
        if self.bpp == 0:
            if img.size < w // 2 * h:
                img = np.pad(img, (0, w // 2 * h - img.size))
            img = img[: w // 2 * h].reshape(h, w // 2)
            idx = np.empty((h, w), dtype=np.uint8)
            # 4bpp: low nibble first (even x), high nibble second (odd x)
            idx[:, 0::2] = img & 0x0F
            idx[:, 1::2] = img >> 4
        else:
            # 8bpp: one texel per byte — the little-endian halfword makes
            # byte j the index of texel j directly (low byte = even texel)
            if img.size < w * h:
                img = np.pad(img, (0, w * h - img.size))
            idx = img[: w * h].reshape(h, w).copy()
        pal = np.array(palette, dtype=np.uint16)
        c = pal[idx]                                    # h x w u16 colors
        r5 = (c & 0x001F).astype(np.uint8)
        g5 = ((c >> 5) & 0x1F).astype(np.uint8)
        b5 = ((c >> 10) & 0x1F).astype(np.uint8)
        rep = lambda v: ((v << 3) | (v >> 2)).astype(np.uint8)
        rgb = np.stack([rep(r5), rep(g5), rep(b5)], axis=-1)   # h w 3
        stp_bit = (c & 0x8000) != 0
        # v40 audit (D-F1): opaque-branch transparency is EXACT 0x0000 only.
        # The old `(c & 0x7FFF) == 0` also caught 0x8000 (STP-set black) —
        # the docstring ("stp=0: color==0x0000 -> alpha 0; else 255") and
        # the hardware disagree: SwanStation's sampler discards a texel
        # only when `texture_color.bits == 0` (gpu_sw_backend.cpp:124,
        # the FULL 16 bits) — 0x8000 is an OPAQUE BLACK texel. Measured on
        # the shipped corpus: 5,103 of 40,927 texture packs (12.5%) in 22
        # of 44 rooms carry the 0x8000 texel inside their UV window; 298
        # opaque-only packs shipped as alphaMode BLEND purely from this.
        black = (c == 0)
        alpha = np.full((h, w), 255, dtype=np.uint8)
        alpha[black] = 0
        if stp:
            alpha[stp_bit & ~black] = 127
            alpha[stp_bit & black] = 127
        return np.concatenate([rgb, alpha[..., None]], axis=-1)  # h w 4 RGBA


# ---------------------------------------------------------------------------
# directory-tree TIM discovery (multi-root, recursive, archive-aware)
# ---------------------------------------------------------------------------
# Texture files are NOT assumed to sit beside the IPD files.  Discovery scans
# the --input directory and every --search-roots directory recursively and
# case-insensitively, and descends into ZIP archives detected by PK magic
# (extension does not matter), including zips nested inside zips.
MAX_ZIP_DEPTH = 3                      # zip inside zip inside zip is plenty
TEXTURE_EXTS = {".TIM"}                # compared case-insensitively
PK_MAGIC = b"PK\x03\x04"


class DiscoveredFile:
    """One file found by discovery: on disk, or inside a (nested) archive."""

    __slots__ = ("vpath", "size", "sha1", "ext", "root", "in_archive", "_read")

    def __init__(self, vpath, size, sha1, ext, root, in_archive, reader):
        self.vpath = vpath            # display path; "!" separates archive levels
        self.size = size
        self.sha1 = sha1
        self.ext = ext                # uppercased extension, "." included
        self.root = root              # discovery root the file hangs from
        self.in_archive = in_archive
        self._read = reader

    def read_bytes(self):
        return self._read()

    def sort_key(self):
        """Deterministic representative preference: real file before archive
        entry, shorter path first, then lexicographic."""
        return (self.in_archive, len(self.vpath), self.vpath)

    def to_json(self):
        return {"path": self.vpath, "size": self.size, "sha1": self.sha1,
                "ext": self.ext, "in_archive": self.in_archive}


def _scan_archive_blob(vpath, blob, depth, root, out, stats):
    """Index every entry of an in-memory zip archive, recursing into nested
    zips (depth-limited).  Problems are collected in stats, never raised."""
    import io as _io
    import zipfile as _zf
    try:
        zf = _zf.ZipFile(_io.BytesIO(blob))
    except Exception as e:
        stats["archive_errors"].append(f"{vpath}: not readable as archive: {e}")
        return
    stats["archives_scanned"].append(vpath)
    for info in zf.infolist():
        if info.is_dir():
            continue
        inner = f"{vpath}!/{info.filename}"
        try:
            data = zf.read(info.filename)
        except Exception as e:
            stats["archive_errors"].append(f"{inner}: read failed: {e}")
            continue
        _base, ext = os.path.splitext(info.filename)
        out.append(DiscoveredFile(inner, len(data),
                                  hashlib.sha1(data).hexdigest(), ext.upper(),
                                  root, True, (lambda d=data: d)))
        if depth + 1 < MAX_ZIP_DEPTH and data[:4] == PK_MAGIC:
            _scan_archive_blob(inner, data, depth + 1, root, out, stats)


def discover_files(roots, exclude_prefixes=(), log=None):
    """Walk every root recursively; index all files plus archive contents.

    Returns (entries, stats).  Unreadable items are recorded in stats, never
    raised - the audit reports surface them loudly instead.
    """
    log = log or logging.getLogger("ipd2gltf")
    stats = {"roots": [], "folders_scanned": 0, "files_indexed": 0,
             "archives_scanned": [], "archive_errors": [], "scan_errors": []}
    entries = []
    excl = [os.path.abspath(p) for p in exclude_prefixes]
    for root in roots:
        root = os.path.abspath(root)
        if not os.path.isdir(root):
            stats["scan_errors"].append(f"root is not a directory: {root}")
            continue
        stats["roots"].append(root)
        for dirpath, dirnames, filenames in os.walk(root):
            dp = os.path.abspath(dirpath)
            dirnames[:] = sorted(
                d for d in dirnames
                if not any(os.path.join(dp, d) == e or
                           os.path.join(dp, d).startswith(e + os.sep)
                           for e in excl))
            stats["folders_scanned"] += 1
            for f in sorted(filenames):
                p = os.path.join(dp, f)
                if any(p == e or p.startswith(e + os.sep) for e in excl):
                    continue
                try:
                    with open(p, "rb") as fh:
                        blob = fh.read()
                except OSError as e:
                    stats["scan_errors"].append(f"{p}: {e}")
                    continue
                _base, ext = os.path.splitext(f)
                entries.append(DiscoveredFile(
                    p, len(blob), hashlib.sha1(blob).hexdigest(), ext.upper(),
                    root, False, (lambda pp=p: open(pp, "rb").read())))
                stats["files_indexed"] += 1
                if blob[:4] == PK_MAGIC:
                    _scan_archive_blob(p, blob, 0, root, entries, stats)
    # overlapping roots can yield the same vpath twice - keep one
    uniq = {}
    for e in entries:
        uniq.setdefault(e.vpath, e)
    entries = list(uniq.values())
    log.info("discovery: %d roots, %d folders, %d disk files, %d archive "
             "entries, %d archives scanned", len(stats["roots"]),
             stats["folders_scanned"], stats["files_indexed"],
             len(entries) - stats["files_indexed"],
             len(stats["archives_scanned"]))
    return entries, stats


class TextureRegistry:
    """Lookup indexes over the discovered files for every strategy."""

    def __init__(self, entries):
        self.entries = entries
        self.by_name = {}       # "ER221.TIM" (upper)   -> [entries]
        self.by_stem = {}       # "ER221"               -> [entries]
        self.by_hash = {}       # content sha1          -> [entries]
        self.by_rel = {}        # normalized relpath or path suffix -> [entries]
        for e in entries:
            name = os.path.basename(e.vpath).upper()
            stem = os.path.splitext(name)[0]
            self.by_name.setdefault(name, []).append(e)
            self.by_stem.setdefault(stem, []).append(e)
            self.by_hash.setdefault(e.sha1, []).append(e)
            rels = []
            try:
                rels.append(os.path.relpath(e.vpath, e.root))
            except ValueError:
                pass
            if "!" in e.vpath:              # archive inner paths
                rels.extend(e.vpath.split("!/")[1:])
            for r in rels:
                n = r.replace("\\", "/").lower().lstrip("./")
                segs = [s for s in n.split("/") if s]
                if not segs:
                    continue
                for k in (1, 2, 3):         # full path and 1/2/3-segment tails
                    if len(segs) >= k:
                        self.by_rel.setdefault("/".join(segs[len(segs) - k:]),
                                               []).append(e)

    def tim_stats(self):
        """Duplicate/ignore statistics over discovered TIM files."""
        tim = [e for e in self.entries if e.ext in TEXTURE_EXTS]
        groups = {}
        for e in tim:
            groups.setdefault(e.sha1, []).append(e)
        multi = {h: [e.vpath for e in sorted(g, key=DiscoveredFile.sort_key)]
                 for h, g in groups.items() if len(g) > 1}
        return {"tim_files_found": len(tim),
                "tim_unique_by_content": len(groups),
                "tim_duplicate_entries_ignored": len(tim) - len(groups),
                "duplicate_groups": multi}


class VirtualTree:
    """The original CD-rip directory listing (dir_list.txt, Windows-style
    paths) as a read-only evidence source.  It records WHERE each file lived
    in the source layout (e.g. sh1rip/BG/ER221.TIM) - used as folder-hint
    evidence for path-suffix matching and as explicit evidence for
    missing-texture reports."""

    def __init__(self, path):
        import re as _re
        self.path = os.path.abspath(path)
        self.files = {}         # upper filename -> [(raw line, rip-relative)]
        self.lines = 0
        with open(self.path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                self.lines += 1
                parts = [p for p in _re.split(r"[\\/]+", line) if p]
                parts = [p for p in (_re.sub(r"^[A-Za-z]:", "", p) for p in parts)
                         if p]
                if len(parts) < 2 or "." not in parts[-1]:
                    continue          # directory (or drive) line
                lower = [p.lower() for p in parts]
                rel = ("/".join(parts[lower.index("sh1rip"):])
                       if "sh1rip" in lower else "/".join(parts))
                self.files.setdefault(parts[-1].upper(), []).append((line, rel))

    def lookup(self, filename):
        """All known original locations for a filename (with extension)."""
        return self.files.get(filename.upper(), [])


class TextureResolver:
    """Deterministic, evidence-ranked texture resolver.

    Strategy ladder (first stage with candidates wins; see module docstring):
      1 referenced_path - the reference carries a path itself
      2 exact_filename  - <ref>.TIM anywhere in the scanned tree (legacy rule
                          generalized: legacy open_tim opened name+".TIM" in the
                          working directory, case-sensitively)
      3 stem_no_ext     - reference stored with another extension spelling
      4 tree_path       - original-layout folder hints from dir_list.txt
      5 convention      - room-family naming inference (INFERRED, flagged)
    Ambiguity (same stage, different content) is a reported defect - nothing
    is chosen silently.  Identical-content candidates in several folders are
    duplicates of one texture: one deterministic representative is chosen and
    every location is logged.  Missing references keep their original-tree
    locations as evidence; placeholders are never substituted.
    """

    _STRATEGY_ORDER = ("referenced_path", "exact_filename", "stem_no_ext",
                       "tree_path", "convention")

    def __init__(self, roots, tree=None, exclude_prefixes=(), log=None):
        self.log = log or logging.getLogger("ipd2gltf")
        self.tree = tree
        self.roots = [os.path.abspath(r) for r in roots]
        entries, self.discovery_stats = discover_files(self.roots,
                                                       exclude_prefixes,
                                                       self.log)
        self.registry = TextureRegistry(entries)
        self.plm_index = None            # set up by main() after discovery
        self.object_ledger = []          # object-reference resolution records
        self._obj_ledger_cache = {}      # (room, NAME, source) -> record
        self.stats = {"refs": 0, "resolved": 0, "unresolved": 0,
                      "ambiguous": 0, "resolved_by_strategy": {},
                      "duplicate_locations": 0, "tim_parse_failures": 0,
                      "png_conversions": 0,
                      "distinct_referenced_names": 0,
                      "distinct_resolved_names": 0}
        self.resolutions = []          # one record per (room, ref) pair
        self._pairs = set()
        self._names = set()
        self._names_resolved = set()
        self._tim_cache = {}           # sha1 -> TimFile | None

    # -- resolution ------------------------------------------------------
    @staticmethod
    def _convention_candidates(stem, room):
        """Name candidates derived from room-family naming conventions.
        Real-world example: the DR* rooms reference texture "DWAVE" while the
        original rip stores it as TIM/DR_WAVE.TIM.  This is INFERRED name
        evidence only - it is logged, and a convention match is accepted only
        when exactly one .TIM candidate exists on disk."""
        out = []
        fams = []
        if len(room) >= 2:
            fams.append(room[:2])
        if len(room) >= 1:
            fams.append(room[:1])
        for fam in dict.fromkeys(fams):
            if not stem or fam[0] != stem[0]:
                continue
            cand = f"{fam}_{stem[1:]}"
            if cand != stem and cand not in out:
                out.append(cand)
            if stem.startswith(fam) and len(stem) > len(fam):
                cand = f"{fam}_{stem[len(fam):]}"
                if cand != stem and cand not in out:
                    out.append(cand)
        return out

    def resolve(self, name, room=""):
        """Resolve one texture reference.  Returns (entry | None, record)."""
        raw = (name or "").strip()
        base = os.path.basename(raw.replace("\\", "/"))
        stem = os.path.splitext(base)[0].upper()
        record = {"ref": raw, "room": room, "status": "unresolved",
                  "strategy": None, "chosen": None, "candidates": [],
                  "duplicates": [], "tree_evidence": [],
                  "convention_candidates": [], "problems": []}
        if not stem:
            record["problems"].append("empty texture reference")
            return None, record

        cand = []      # (DiscoveredFile, strategy)

        def add(entries, strategy):
            for e in entries:
                if e.ext in TEXTURE_EXTS:
                    cand.append((e, strategy))

        # 1. referenced path (only when the reference actually carries one)
        if "/" in raw or "\\" in raw:
            norm = raw.replace("\\", "/").lower().lstrip("./")
            segs = [s for s in norm.split("/") if s]
            for k in sorted({len(segs), 2, 1}):
                if len(segs) >= k:
                    add(self.registry.by_rel.get("/".join(segs[-k:]), []),
                        "referenced_path")
        # 2. exact filename, whole tree, case-insensitive (legacy rule)
        add(self.registry.by_name.get(stem + ".TIM", []), "exact_filename")
        # 3. stem with a different extension spelling
        if not cand:
            add(self.registry.by_stem.get(stem, []), "stem_no_ext")
        # virtual-tree evidence - always collected for the report
        if self.tree is not None:
            for _raw, rel in self.tree.lookup(stem + ".TIM"):
                if rel not in record["tree_evidence"]:
                    record["tree_evidence"].append(rel)
        # 4. tree path: original-layout folder hints matched on disk
        if not cand and self.tree is not None:
            for _raw, rel in self.tree.lookup(stem + ".TIM"):
                segs = rel.lower().split("/")
                for k in (2, 3):
                    if len(segs) >= k:
                        add(self.registry.by_rel.get("/".join(segs[-k:]), []),
                            "tree_path")
        # 5. naming conventions (INFERRED)
        if not cand and room:
            for c in self._convention_candidates(stem, room):
                record["convention_candidates"].append(c)
                add(self.registry.by_name.get(c + ".TIM", []), "convention")
                if self.tree is not None:
                    for _raw, rel in self.tree.lookup(c + ".TIM"):
                        ev = f"{rel}  (convention candidate {c})"
                        if ev not in record["tree_evidence"]:
                            record["tree_evidence"].append(ev)

        # ---- decision ----
        entry = None
        for stage in self._STRATEGY_ORDER:
            stage_map = {}
            for e, s in cand:
                if s == stage:
                    stage_map.setdefault(e.vpath, e)
            stage_entries = list(stage_map.values())
            if not stage_entries:
                continue
            if len({e.sha1 for e in stage_entries}) > 1:
                record["status"] = "ambiguous"
                record["problems"].append(
                    f"{len(stage_entries)} files with DIFFERENT content match "
                    f"{raw!r} at stage {stage!r}: "
                    f"{sorted(e.vpath for e in stage_entries)}")
            else:
                entry = sorted(stage_entries, key=DiscoveredFile.sort_key)[0]
                record["status"] = "resolved"
                record["strategy"] = stage
                record["chosen"] = entry.to_json()
                record["candidates"] = [e.to_json() for e
                                        in sorted(stage_entries,
                                                  key=DiscoveredFile.sort_key)]
                record["duplicates"] = [e.vpath for e in stage_entries
                                        if e.vpath != entry.vpath]
            break
        return entry, record

    def load_tim(self, name, room="", report=None):
        """Resolve + parse the TIM for reference `name` used by `room`.

        Returns a TimFile (cached by content hash) or None.  Every decision,
        duplicate location and problem is logged in the resolver's resolution
        records and, if given, the per-room export report.
        """
        raw = (name or "").strip()
        pair = (room, raw.upper())
        entry, record = self.resolve(raw, room)
        if pair not in self._pairs:
            self._pairs.add(pair)
            self.resolutions.append(record)
            self.stats["refs"] += 1
            if record["status"] == "resolved":
                self.stats["resolved"] += 1
                s = record["strategy"]
                self.stats["resolved_by_strategy"][s] = \
                    self.stats["resolved_by_strategy"].get(s, 0) + 1
            elif record["status"] == "ambiguous":
                self.stats["ambiguous"] += 1
            else:
                self.stats["unresolved"] += 1
                if not record["problems"]:
                    locs = record["tree_evidence"] or ["no original-tree entry"]
                    record["problems"].append(
                        f"texture {raw!r} not found in any scanned root "
                        f"(disk + archives); original tree: {', '.join(locs)}")
            self.stats["duplicate_locations"] += len(record["duplicates"])
            self._names.add(raw.upper())
            if record["status"] == "resolved":
                self._names_resolved.add(raw.upper())
            self.stats["distinct_referenced_names"] = len(self._names)
            self.stats["distinct_resolved_names"] = len(self._names_resolved)
            self.log.info("texture %-10s [%s]: %s%s%s", raw, room,
                          record["status"],
                          f" via {record['strategy']}" if record["strategy"] else "",
                          f" -> {record['chosen']['path']}"
                          if record["chosen"] else "")
        tim = None
        if entry is not None:
            if entry.sha1 not in self._tim_cache:
                try:
                    tim = TimFile(raw, entry.read_bytes())
                except Exception as e:
                    self.stats["tim_parse_failures"] += 1
                    record["problems"].append(
                        f"TIM parse failed ({entry.vpath}): {e}")
                    record["status"] = "parse_failed"
                    self.log.error("texture %s: TIM parse failed: %s", raw, e)
                self._tim_cache[entry.sha1] = tim
            else:
                tim = self._tim_cache[entry.sha1]
        if report is not None:
            for p in record["problems"]:
                msg = f"texture {raw}: {p}"
                if msg not in report["problems"]:
                    report["problems"].append(msg)
            report.setdefault("tex_assignments", {})[raw] = {
                "status": record["status"], "strategy": record["strategy"],
                "source": record["chosen"],
                "duplicates": record["duplicates"],
                "tree_evidence": record["tree_evidence"],
                "problems": record["problems"],
            }
        return tim

    def unresolved_names(self):
        """Distinct referenced texture names that never resolved."""
        return sorted(self._names - self._names_resolved)

    def find_glb(self, ipd_stem):
        """Companion <PREFIX>_GLB.PLM for an IPD, searched across the whole
        discovered tree (not just the IPD folder).  Returns DiscoveredFile."""
        prefix = ipd_stem[:-4] if len(ipd_stem) > 4 else ipd_stem
        cands = [e for e in self.registry.by_name.get(f"{prefix}_GLB.PLM", [])
                 if e.ext == ".PLM"]
        if not cands:
            return None
        return sorted(cands, key=DiscoveredFile.sort_key)[0]

    # The engine's billboard leaf texture: TIM/BG_ETC.TIM (filetable 1799),
    # uploaded at boot into VRAM page 12 by GameFs_BgEtcGfxLoad and sampled
    # by Gfx_BillboardDraw at tpage 44 / clut 140 over the window
    # u[0,63] v[128,191] with CLUT row 2.  Resolved through the SAME
    # evidence ladder as room textures so every decision is logged.
    # TEST/LEAVES.TIM is NOT a fallback (unreferenced dev leftover; a
    # fallback would be a loss in accuracy - user instruction).
    BG_ETC_TEX_NAME = "BG_ETC.TIM"
    # Engine constants (billboard_draw.c Gfx_BillboardDraw, verbatim):
    BILLBOARD_TPAGE = 44          # tPage = 44 -> page 12 (VRAM x=768, 4bpp)
    BILLBOARD_CLUT = 140          # clut = 140 -> VRAM (192,2)
    # Loader constants (world_draw.c GameFs_BgEtcGfxLoad, verbatim): the
    # s_FsImageDesc relocates the TIM's pixel block to page 12 (u=v=0 ->
    # VRAM (768,0)) and its CLUT block to (192,0); Fs_QueuePostLoadTim keeps
    # the TIM's own block widths/heights.
    BG_ETC_LOAD_CLUT_X, BG_ETC_LOAD_CLUT_Y = 192, 0
    # Gfx_BillboardDraw UV window (D_800AE4DC field_8/9/A/B combined
    # halfwords 0x8000/0x803F/0xBF00/0xBF3F -> corner UVs):
    BILLBOARD_UV_WINDOW = (0, 63, 128, 191)     # u0, u1, v0, v1

    def load_leaf_texture(self, room="<ENGINE_BILLBOARD>"):
        """Resolve + decode the billboard leaf texture (TIM/BG_ETC.TIM).

        Returns {"png": bytes, "source": str, "status": str} or None.

        Engine chain, verbatim from the decompilation:
          * GameState_KcetLogo_Update (b_konami.c:149, the FIRST boot
            state) -> GameFs_BgEtcGfxLoad (world_draw.c:80-85) queues
            FILE_TIM_BG_ETC_TIM (1799) with IMAGE={.tPage={0,12},
            .clutX=192} (u=v=clutY=0) - the sheet is in VRAM before any
            map and persists all game;
          * Fs_QueuePostLoadTim (fsqueue.c:643-676) relocates the TIM's
            pixel block to x=0+((12&0xF)<<6)=768 (page 12), y=0, and its
            CLUT block to (192,0), keeping the TIM's own block sizes
            (real file: 32 halfwords x 256 rows = 128x256 texels, 11
            16-color palettes);
          * Gfx_BillboardDraw (billboard_draw.c:260-261) renders with
            tPage=44 (page 12, 4bpp) and clut=140 = VRAM (192,2) = CLUT
            ROW 2 of the relocated block, sampling the window
            u[0,63] v[128,191] = texel columns 0-63 of rows 128-191.

        Decoding extracts exactly that 64x64 window with palette row 2 and
        the PS1 OPAQUE-primitive punch-through rule (texel INDEX 0 fully
        transparent - setPolyGT4 code 0x3C has the ST bit clear; CLUT row
        2's color 0 is 0x0000 with STP=0; every other texel opaque).  This
        index-0 rule is the engine's own; it coincides with the room-texture
        pipeline's color==0 rule on this data because the window references
        palette indices 0-8 only (9-15 are unreferenced) - proven on the
        real disc file.  There is NO LEAVES.TIM fallback.
        """
        raw = self.BG_ETC_TEX_NAME
        pair = (room, raw.upper())
        entry, record = self.resolve(raw, room)
        if pair not in self._pairs:
            self._pairs.add(pair)
            self.resolutions.append(record)
            self.stats["refs"] += 1
            if record["status"] == "resolved":
                self.stats["resolved"] += 1
                s = record["strategy"]
                self.stats["resolved_by_strategy"][s] = \
                    self.stats["resolved_by_strategy"].get(s, 0) + 1
            elif record["status"] == "ambiguous":
                self.stats["ambiguous"] += 1
            else:
                self.stats["unresolved"] += 1
                if not record["problems"]:
                    locs = record["tree_evidence"] or ["no original-tree entry"]
                    record["problems"].append(
                        f"billboard leaf texture {raw!r} (engine file "
                        f"TIM/BG_ETC.TIM, filetable 1799, loaded by "
                        f"GameFs_BgEtcGfxLoad into VRAM page 12) not found "
                        f"in any scanned root (disk + archives); original "
                        f"tree: {', '.join(locs)}")
            self.stats["duplicate_locations"] += len(record["duplicates"])
            self._names.add(raw.upper())
            if record["status"] == "resolved":
                self._names_resolved.add(raw.upper())
            self.stats["distinct_referenced_names"] = len(self._names)
            self.stats["distinct_resolved_names"] = len(self._names_resolved)
            self.log.info("texture %-10s [%s]: %s%s%s", raw, room,
                          record["status"],
                          f" via {record['strategy']}" if record["strategy"] else "",
                          f" -> {record['chosen']['path']}"
                          if record["chosen"] else "")
        if record["status"] == "ambiguous" or record["status"] == "parse_failed":
            # ambiguity between different BG_ETC.TIM contents is a DEFECT:
            # refuse to guess (nothing chosen silently)
            self.log.error(
                "billboard leaf texture BG_ETC.TIM: %s - billboards will be "
                "DROPPED loudly", record["status"])
            return None
        if entry is None:
            return None
        try:
            tim = TimFile(raw, entry.read_bytes())
        except Exception as e:
            self.stats["tim_parse_failures"] += 1
            record["problems"].append(
                f"BG_ETC.TIM parse failed ({entry.vpath}): {e}")
            record["status"] = "parse_failed"
            self.log.error("billboard leaf texture BG_ETC.TIM: parse failed: %s", e)
            return None
        # ---- engine placement math (Fs_QueuePostLoadTim, verbatim) ------
        # pixel block -> VRAM (768, 0) = page 12 base: the billboard's u is
        # the sheet's texel column; its v is the sheet's row.  The engine
        # window must fit inside the uploaded sheet.
        u0, u1, v0, v1 = self.BILLBOARD_UV_WINDOW
        if tim.width < u1 + 1 or tim.height < v1 + 1:
            record["problems"].append(
                f"BG_ETC.TIM sheet is {tim.width}x{tim.height} texels - too "
                f"small for the engine window u[{u0},{u1}] v[{v0},{v1}] "
                f"(real disc file: 128x256)")
            record["status"] = "parse_failed"
            self.log.error(
                "billboard leaf texture BG_ETC.TIM: %dx%d sheet cannot hold "
                "the engine 64x64 window - refusing to guess",
                tim.width, tim.height)
            return None
        # clut 140 -> VRAM (192,2); the loader put the CLUT block at
        # (192,0) -> palette ROW 2 - 0 = row 2, and the row starts at
        # halfword column 192 - 192 = 0 (CLUT x coords are in halfwords,
        # same units as the s_FsImageDesc clutX).
        clut_x, clut_y = ((self.BILLBOARD_CLUT & 0x3F) << 4,
                          self.BILLBOARD_CLUT >> 6)
        row = clut_y - self.BG_ETC_LOAD_CLUT_Y
        col_hw = clut_x - self.BG_ETC_LOAD_CLUT_X   # halfword column
        # (for the real file col_hw is 0: the row starts exactly at x=192)
        if row < 0 or col_hw < 0 or \
                row >= tim.clut_h or col_hw + 16 > tim.clut_w:
            record["problems"].append(
                f"BG_ETC.TIM CLUT is {tim.clut_w}x{tim.clut_h} - cannot hold "
                f"the engine palette at VRAM ({clut_x},{clut_y}) "
                f"(row {row}, halfword column {col_hw})")
            record["status"] = "parse_failed"
            self.log.error(
                "billboard leaf texture BG_ETC.TIM: CLUT too small for the "
                "engine clut 140 row - refusing to guess")
            return None
        # ---- decode the engine window with palette row `row` ------------
        # OPAQUE-primitive punch-through, engine-literal (W1-x47 audit fix):
        # the discard is on the FETCHED 16-bit CLUT COLOR, NOT the 4bpp
        # index — swanstation gpu_sw_backend.cpp:124 `if (texture_color.bits
        # == 0) return;` (all texture modes; the same rule the room-texture
        # decode applies, see the v40 note at the TimFile.decode path).  An
        # index whose color is 0x0000 is transparent regardless of its value;
        # index 0 happens to be color 0x0000 in the real row-2 palette, but
        # indices 9-15 (also 0x0000 here) would punch through too under the
        # hardware rule — the old index-0-only reading coincided on this
        # asset only because the window references indices 0-8.
        h, w = tim.height, tim.width
        img = np.frombuffer(tim.img_data, dtype=np.uint8)
        if img.size < w // 2 * h:
            img = np.pad(img, (0, w // 2 * h - img.size))
        img = img[: w // 2 * h].reshape(h, w // 2)
        idx = np.empty((h, w), dtype=np.uint8)
        idx[:, 0::2] = img & 0x0F
        idx[:, 1::2] = img >> 4
        win_idx = idx[v0:v1 + 1, u0:u1 + 1]
        pal = np.array(struct.unpack_from(
            "<16H", tim.clut_data,
            row * tim.clut_w * 2 + col_hw * 2), dtype=np.uint16)
        c = pal[win_idx]
        rep = lambda v: ((v << 3) | (v >> 2)).astype(np.uint8)
        rgb = np.stack([rep(c & 0x1F), rep((c >> 5) & 0x1F),
                        rep((c >> 10) & 0x1F)], axis=-1)
        alpha = np.full(win_idx.shape, 255, dtype=np.uint8)
        alpha[c == 0] = 0    # texture_color.bits == 0 -> not drawn
        variant = np.concatenate([rgb, alpha[..., None]], axis=-1)
        if not HAS_PIL:
            raise RuntimeError("Pillow required for texture embedding")
        img_out = Image.fromarray(variant)
        import io as _io
        buf = _io.BytesIO()
        img_out.save(buf, format="PNG", optimize=False)
        return {"png": buf.getvalue(),
                "source": (f"discovered {record['chosen']['path']} "
                           f"(TIM/BG_ETC.TIM, engine billboard texture: "
                           f"window u[{u0},{u1}] v[{v0},{v1}] of the "
                           f"{w}x{h} sheet, CLUT row {row} = engine clut "
                           f"{self.BILLBOARD_CLUT} at VRAM ({clut_x},"
                           f"{clut_y}))"),
                "status": "discovered_bg_etc_tim"}


# ---------------------------------------------------------------------------
# PLM parsing (geometry library, embedded in IPD or standalone GLB)
# ---------------------------------------------------------------------------
@dataclass
class Pack:
    tex_num: int
    stp: int
    cba: int
    uv: tuple            # ((u0,v0),(u1,v1),(u2,v2),(u3,v3))
    faces: tuple
    normal_slots: tuple
    b6: int = 0          # raw byte @6 of s_Primitive (the u16 'bits1' low
                         # byte — set to s_Material::field_E by the engine)
    b7: int = 0          # raw byte @7 (texIdx:7 | stp:1) — the engine's
                         # bits1.flags bit-15 semi-transparency test


@dataclass
class Mesh:
    verts: list          # [(x,y,z)] local
    normals_a: list       # [(nx,ny,nz,slot_count)]
    slot_normal: list     # slot -> A-group index
    slot_vertex: bytes    # slot -> vertex index
    packs: list
    verts_xy: tuple = ()  # raw s16 (x,y) pairs per vertex (SH1X verbatim)
    verts_z: tuple = ()   # raw s16 z per vertex (SH1X verbatim)
    header_raw: bytes = b""   # the 24B s_MeshHeader verbatim


@dataclass
class PlmObject:
    name: str
    d_flag: int            # raw flags byte @11 of s_ModelHeader
    vertex_offset: int     # byte @9 [s_ModelHeader.vertexOffset]
    normal_offset: int     # byte @10 [s_ModelHeader.normalOffset]
    meshes: list
    header_raw: bytes = b""   # the 16B s_ModelHeader verbatim (SH1X)

    # ---- s_ModelHeader flag bitfield (decomp formats/model.h, verbatim) ----
    @property
    def flag_b0(self):          # bit 0: alternate transform path func_8005A21C
        return self.d_flag & 1

    @property
    def flag_b1(self):          # bits 1-3: OT section base selector
        return (self.d_flag >> 1) & 7

    @property
    def flag_b4(self):          # bits 4-5: alternate draw path func_80059D50
        return (self.d_flag >> 4) & 3

    @property
    def unk_b6(self):           # bits 6-7: unknown
        return (self.d_flag >> 6) & 3

    # func_800571D0 (bodyprog_80056D8C.c:167-190) — the OT section base
    # for this object's primitives, VERBATIM:  0->2, 1->0, 2->4, 3->33,
    # 4->66, 5->99 (default/unknown -> 2).
    OT_BASE_OF_FLAG_B1 = {0: 2, 1: 0, 2: 4, 3: 33, 4: 66, 5: 99}

    @property
    def ot_base(self):
        return self.OT_BASE_OF_FLAG_B1.get(self.flag_b1, 2)


# v48 RIP-7 (D4-2): the old CONSUMER_IPD_MODEL_LAYERS cross-check table is
# REMOVED. The consumer deleted its hardcoded IPD_MODEL_LAYERS name table in
# v24 (commit 2cf6676, "IPD_MODEL_LAYERS table REMOVED"; the table predates
# the PoC repo's source-only import — no surviving tree carries it, so there
# is no component:line to cite); the authoritative contract is the per-node
# extras.ot_base this tool emits (SH1X_EXTRAS_SCHEMA).
# The stale one-room-snapshot cross-check fired "NOT in the consumer's
# IPD_MODEL_LAYERS table" for every object with field_B_1 != 0 absent from
# the snapshot — 56 false problems across 5 of 6 rooms in the corpus, 0
# genuine mismatches.


@dataclass
class PlmLibrary:
    source_name: str
    tex_names: list
    objects: dict          # name -> PlmObject (first match, legacy-identical)
    obj_order: list
    header_raw: bytes = b""     # the 20B s_LmHeader verbatim (SH1X)
    tex_raws: tuple = ()        # per-material 24B raw blocks (SH1X)
    order_raw: tuple = ()       # u8 model order verbatim (SH1X)
    trailing_raw: bytes = b""   # bytes after the last mesh table — SH1X
                                # (some PLMs carry unreferenced trailing
                                # data; the contract is EVERY byte)
    all_objects: list = field(default_factory=list)   # EVERY object header
                                # in FILE order, duplicates included (SH1X)

    @classmethod
    def parse(cls, data, base, source_name):
        if u16(data, base) != 0x0630:
            raise ValueError(f"{source_name}: bad PLM id 0x{u16(data, base):04X} at 0x{base:X}")
        tex_num = u8(data, base + 3)
        tex_off = u32(data, base + 4)
        # AUTHORITATIVE (v8, decomp s_LmHeader): modelCount is u8 @0x8; bytes
        # 0x9..0xB are padding (verified zero across every provided archive).
        # A nonzero pad byte is reported loudly instead of corrupting the count.
        obj_num = u8(data, base + 8)
        if any(data[base + 9 + k] for k in range(3)):
            raise ValueError(
                f"{source_name}: LmHeader modelCount padding bytes nonzero "
                f"({data[base + 9:base + 12].hex()}) - refusing to guess")
        obj_start = u32(data, base + 12)
        tex_names = []
        tex_raws = []
        for t in range(tex_num):
            o = base + tex_off + 24 * t
            tex_names.append(data[o:o + 24].decode("ascii", "replace").rstrip("\x00"))
            tex_raws.append(bytes(data[o:o + 24]))
        order_raw = tuple(data[base + u32(data, base + 16) + i]
                          for i in range(obj_num))
        lib = cls(source_name, tex_names, {}, [],
                  header_raw=bytes(data[base:base + 20]),
                  tex_raws=tuple(tex_raws), order_raw=order_raw)
        for i in range(obj_num):
            ooff = base + obj_start + 16 * i
            name = data[ooff:ooff + 8].decode("ascii", "replace").rstrip("\x00")
            mesh_num = u8(data, ooff + 8)
            vert_off = u8(data, ooff + 9)    # s_ModelHeader.vertexOffset
            nrm_off = u8(data, ooff + 10)    # s_ModelHeader.normalOffset
            d_flag = u8(data, ooff + 11)
            # s_ModelHeader.vertexOffset/normalOffset: when nonzero the engine
            # copies each mesh's vertices into the shared GTE scratch AT that
            # offset (func_8005759C) and the pack face indices address the
            # OFFSET buffer — mesh-local indexing would be WRONG.  Every
            # object in every provided archive has 0/0 (verified); a nonzero
            # value is a hard, loud error (refusing to guess).
            if vert_off != 0 or nrm_off != 0:
                raise ValueError(
                    f"{source_name}:{name}: s_ModelHeader vertexOffset="
                    f"{vert_off} normalOffset={nrm_off} — nonzero scratch "
                    f"offsets change face indexing (engine func_8005759C "
                    f"copies mesh verts at [vertexOffset..]) and are not "
                    f"supported; refusing to guess")
            data_off = u32(data, ooff + 12)
            meshes = []
            for m in range(mesh_num):
                moff = base + data_off + 24 * m
                pack_num, vert_num = u8(data, moff), u8(data, moff + 1)
                num_c, num_d = u8(data, moff + 2), u8(data, moff + 3)
                pack_off = u32(data, moff + 4)
                vxy_off = u32(data, moff + 8)
                vz_off = u32(data, moff + 12)
                nrm_off = u32(data, moff + 16)
                end_off = u32(data, moff + 20)
                # bounds guards (fail loudly rather than read garbage)
                end_of = lambda o, n: o + n <= len(data)
                if not (end_of(base + vxy_off, vert_num * 4)
                        and end_of(base + vz_off, vert_num * 2)
                        and end_of(base + nrm_off, num_c * 4)
                        and end_of(base + end_off, num_d)
                        and end_of(base + pack_off, pack_num * 20)):
                    raise ValueError(
                        f"{source_name}:{name} mesh{m}: table out of file bounds")
                verts = []
                verts_xy = []
                verts_z = []
                for v in range(vert_num):
                    verts_xy.append((s16(data, base + vxy_off + v * 4),
                                     s16(data, base + vxy_off + v * 4 + 2)))
                    verts_z.append(s16(data, base + vz_off + v * 2))
                    verts.append((verts_xy[-1][0], verts_xy[-1][1], verts_z[-1]))
                normals_a = []
                for n in range(num_c):
                    o = base + nrm_off + n * 4
                    normals_a.append((s8(data, o), s8(data, o + 1),
                                      s8(data, o + 2), u8(data, o + 3)))
                slot_normal = []
                for gi, a in enumerate(normals_a):
                    slot_normal.extend([gi] * a[3])
                slot_vertex = data[base + end_off: base + end_off + num_d]
                packs = []
                for j in range(pack_num):
                    poff = base + pack_off + j * 20
                    b7 = u8(data, poff + 7)
                    packs.append(Pack(
                        tex_num=b7 & 0x7F,
                        stp=(b7 >> 7) & 1,
                        cba=u16(data, poff + 2),
                        uv=((u8(data, poff), u8(data, poff + 1)),
                            (u8(data, poff + 4), u8(data, poff + 5)),
                            (u8(data, poff + 8), u8(data, poff + 9)),
                            (u8(data, poff + 10), u8(data, poff + 11))),
                        faces=(u8(data, poff + 12), u8(data, poff + 13),
                               u8(data, poff + 14), u8(data, poff + 15)),
                        normal_slots=(u8(data, poff + 16), u8(data, poff + 17),
                                      u8(data, poff + 18), u8(data, poff + 19)),
                        b6=u8(data, poff + 6),
                        b7=b7,
                    ))
                meshes.append(Mesh(verts, normals_a, slot_normal, slot_vertex, packs,
                                   verts_xy=tuple(verts_xy),
                                   verts_z=tuple(verts_z),
                                   header_raw=bytes(data[moff:moff + 24])))
            obj = PlmObject(name, d_flag, vert_off, nrm_off, meshes,
                            header_raw=bytes(data[ooff:ooff + 16]))
            lib.obj_order.append(name)
            # SH1X keeps EVERY object header (duplicates included) keyed by
            # their file index — the verbatim contract; `objects` (name ->
            # first match) stays legacy-identical for the render path.
            lib.all_objects.append(obj)
            if name not in lib.objects:      # first match wins (legacy-identical)
                lib.objects[name] = obj
        # SH1X: capture every byte after the last table (unreferenced
        # trailing data some PLMs carry) — computed by the caller, which
        # knows the file end (parse_ipd sets trailing_raw).
        return lib


# ---------------------------------------------------------------------------
# PLM archive discovery & object index (whole directory tree)
# ---------------------------------------------------------------------------
PLM_MAGIC = 0x0630


def plm_object_signature(obj, tex_names):
    """Content signature of a PLM object, used for cross-library identity.

    Two objects count as THE SAME object when their geometry is identical
    (same sorted vertex set per mesh, same pack faces/UVs/normal slots/cba)
    AND their effective texture binding is identical: pack.tex_num is only an
    index into the OWNING library's texture table, so it is resolved to the
    texture NAME here (a per-room table ordering difference is then neutral).
    stp (semi-transparency) is part of the identity.  This is exactly the
    evidence that legitimates importing e.g. DRFFFF's 'DAI' from a sibling
    room: all 5 sibling copies reduce to one signature.
    """
    parts = []
    for mesh in obj.meshes:
        packs = tuple(
            (p.cba, p.stp, tuple(p.uv), tuple(p.faces), tuple(p.normal_slots),
             tex_names[p.tex_num] if p.tex_num < len(tex_names) else None)
            for p in mesh.packs)
        parts.append((tuple(sorted(mesh.verts)), packs))
    return repr((len(obj.meshes), parts))


class PlmIndex:
    """Index of every PLM archive found anywhere in the scanned tree, plus
    every IPD's embedded PLM: object name -> [(location, library)].

    Locations are labels such as "BG:APU_GLB.PLM" (disk), "ITEM/KATANA.PLM"
    (inside an archive) or "EMB:DR00FF" (embedded in an IPD).  All lookups
    are case-insensitive; parse failures are recorded loudly, never raised.
    """

    def __init__(self, log=None):
        self.log = log or logging.getLogger("ipd2gltf")
        self.libs = []            # [dict(label, lib, key, in_archive)]
        self.by_name = {}         # UPPER object name -> [lib dicts]
        self.errors = []
        self.stats = {"plm_archives_indexed": 0, "embedded_libraries_indexed": 0,
                      "object_entries": 0, "unique_object_names": 0,
                      "parse_failures": 0}

    # -- population ------------------------------------------------------
    def _add_library(self, label, lib, sort_key, in_archive):
        rec = {"label": label, "lib": lib, "key": sort_key,
               "in_archive": in_archive}
        self.libs.append(rec)
        for name in lib.obj_order:
            obj = lib.objects.get(name)
            if obj is None:
                continue
            self.by_name.setdefault(name.upper(), []).append(rec)
            self.stats["object_entries"] += 1

    def add_discovered(self, entry):
        """Index a discovered file as a PLM archive (.PLM extension or a
        0x0630 magic header regardless of extension).  Returns True if the
        file was recognized as a PLM (successfully or not)."""
        try:
            data = entry.read_bytes()
        except Exception as e:
            self.errors.append(f"{entry.vpath}: read failed: {e}")
            return False
        if entry.ext != ".PLM" and (len(data) < 2 or
                                    u16(data, 0) != PLM_MAGIC):
            return False                      # not a PLM: not our business
        try:
            lib = PlmLibrary.parse(data, 0, entry.vpath)
        except Exception as e:
            self.errors.append(f"{entry.vpath}: PLM parse failed: {e}")
            self.stats["parse_failures"] += 1
            self.stats["plm_archives_indexed"] += 1
            return True
        self._add_library(entry.vpath, lib, entry.sort_key(), entry.in_archive)
        self.stats["plm_archives_indexed"] += 1
        return True

    def add_embedded(self, stem, data, plm_off):
        """Index the PLM embedded in one IPD as a virtual library EMB:<stem>."""
        try:
            lib = PlmLibrary.parse(data, plm_off, f"EMB:{stem}")
        except Exception as e:
            self.errors.append(f"EMB:{stem}: embedded PLM parse failed: {e}")
            self.stats["parse_failures"] += 1
            return False
        self._add_library(f"EMB:{stem}", lib, (1, 0, f"EMB:{stem}"), False)
        self.stats["embedded_libraries_indexed"] += 1
        return True

    def finalize(self):
        self.stats["unique_object_names"] = len(self.by_name)
        self.stats["archives_indexed"] = [
            {"location": r["label"], "objects": len(r["lib"].obj_order),
             "tex_names": r["lib"].tex_names} for r in self.libs]
        return self.stats

    # -- lookup ----------------------------------------------------------
    def find_object(self, name, exclude_labels=()):
        """All libraries containing an object with this exact name
        (case-insensitive), as [(label, lib, lib_rec)], deterministic order."""
        out = []
        for rec in self.by_name.get((name or "").upper(), []):
            if rec["label"] in exclude_labels:
                continue
            out.append((rec["label"], rec["lib"], rec))
        out.sort(key=lambda t: (t[2]["in_archive"], len(t[0]), t[0]))
        return out

    def find_prefix(self, name, exclude_labels=(), min_chars=3):
        """All (library, object-name) pairs whose object name shares a common
        prefix of >= min_chars with `name` (case-insensitive); exact matches
        excluded (find_object's business).  Every distinct object name in a
        library is listed - the ambiguity log must be complete."""
        ref = (name or "").upper()
        out = []
        for cand, recs in self.by_name.items():
            if cand == ref:
                continue
            common = 0
            for a, b in zip(ref, cand):
                if a != b:
                    break
                common += 1
            if common < min_chars:
                continue
            for rec in recs:
                if rec["label"] in exclude_labels:
                    continue
                out.append((rec["label"], rec["lib"], rec, cand))
        out.sort(key=lambda t: (t[2]["in_archive"], len(t[0]), t[0]))
        return out


# ---------------------------------------------------------------------------
# object-reference resolution (evidence ladder, fail-loud)
# ---------------------------------------------------------------------------
def resolve_object_reference(room, inst, resolver):
    """Resolve one instance's object reference through the evidence ladder.

    On success the instance carries resolved_lib/resolved_from (geometry
    imported verbatim from the winning library).  On failure the record says
    exactly why, listing every candidate considered.  Returns the ledger
    record; nothing is ever chosen silently or substituted.
    """
    ledger = resolver.object_ledger
    key = (room.name, inst.obj_name.upper(), inst.source)
    cached = resolver._obj_ledger_cache.get(key)
    if cached is not None:
        rec, rlib, rname = cached
        if rlib is not None:            # re-apply resolution to this instance
            inst.resolved_lib = rlib
            inst.resolved_from = rec.get("chosen") or ""
            inst.resolved_obj_name = rname or ""
        rec["instances"] = rec.get("instances", 0) + 1
        return rec

    def _finish():
        """Single exit point: cache (record + applied resolution) and ledger."""
        resolver._obj_ledger_cache[key] = (rec, inst.resolved_lib,
                                           inst.resolved_obj_name)
        ledger.append(rec)
        rec["instances"] = 1
        return rec

    flag_lib = room.plm if inst.source == "ipd" else room.glb
    flag_label = (f"{room.name}(embedded)" if inst.source == "ipd"
                  else (os.path.basename(flag_lib.source_name) if flag_lib
                        else f"{room.name[:-4]}_GLB.PLM"))
    rec = {"room": room.name, "ref": inst.obj_name, "source": inst.source,
           "expected_library": flag_label, "status": None, "strategy": None,
           "chosen": None, "candidates": [], "reason": "",
           "archives_scanned": [r["label"] for r in
                                (resolver.plm_index.libs if resolver.plm_index
                                 else [])],
           "folders_scanned": (resolver.discovery_stats.get("folders_scanned")
                               if resolver.discovery_stats else 0),
           "tree_evidence": [], "instances": 0}
    if resolver.tree is not None:
        stem = inst.obj_name.upper()
        hits = [k for k in resolver.tree.files if k.split(".")[0] == stem]
        for k in sorted(hits):
            for raw, rel in resolver.tree.files[k]:
                ev = f"{rel}  (file {k})"
                if ev not in rec["tree_evidence"]:
                    rec["tree_evidence"].append(ev)

    def _resolve_from(cands, strategy, note="", lookup_name=None):
        """Accept the candidate set only if all candidates are one object by
        signature; otherwise record the ambiguity and fail.  lookup_name is
        the name the candidates were FOUND by (differs from the reference in
        the name_variant stage)."""
        lname = (lookup_name or inst.obj_name).upper()
        sigs = {}
        obj_get = []
        for label, lib, *_ in cands:
            names = [n for n in lib.obj_order if n.upper() == lname]
            obj = lib.objects.get(names[0]) if names else None
            obj_get.append((label, lib, obj))
            sigs[label] = plm_object_signature(obj, lib.tex_names) if obj else None
        for (label, lib, obj), sig in zip(obj_get, [sigs[l[0]] for l in obj_get]):
            if obj is None:
                continue
            rec["candidates"].append({
                "location": label, "strategy": strategy,
                "object": (lookup_name or inst.obj_name),
                "object_signature": sig,
                "meshes": len(obj.meshes),
                "verts": sum(len(m.verts) for m in obj.meshes),
                "packs": sum(len(m.packs) for m in obj.meshes)})
        distinct = {s for s in sigs.values()}
        if len(distinct) == 1 and None not in distinct:
            label, lib, obj = obj_get[0]
            inst.resolved_lib = lib
            inst.resolved_from = label
            inst.resolved_obj_name = (lookup_name or inst.obj_name)
            rec["status"] = "resolved"
            rec["strategy"] = strategy
            rec["chosen"] = label
            rec["reason"] = (
                f"all {len(cands)} candidates share one object signature "
                f"(identical geometry and effective texture binding); "
                f"geometry imported verbatim from {label}{note}")
            return rec
        rec["status"] = "ambiguous"
        rec["strategy"] = strategy
        rec["reason"] = (
            f"{len(distinct)} different object signatures among "
            f"{len(cands)} candidates for {inst.obj_name!r} - cannot "
            f"disambiguate safely, nothing chosen")
        return rec

    # 1. flag-designated library (legacy semantics)
    if flag_lib is not None and inst.obj_name in flag_lib.objects:
        rec["status"] = "resolved"
        rec["strategy"] = "flag_library"
        rec["reason"] = "exact name in the flag-designated library (legacy semantics)"
        return _finish()

    idx = resolver.plm_index
    if idx is None:
        rec["status"] = "missing_object"
        rec["reason"] = "no PLM index available"
        return _finish()

    # 2. exact name in any other indexed library
    cands = idx.find_object(inst.obj_name, exclude_labels=(flag_label,))
    if cands:
        _resolve_from(cands, "sibling_exact")
        return _finish()
    # 3. normalized name variants (trailing '_', case is already folded)
    norm = inst.obj_name.rstrip("_").upper()
    if norm != inst.obj_name.upper():
        cands = idx.find_object(norm, exclude_labels=(flag_label,))
        if cands:
            _resolve_from(cands, "name_variant",
                          note=" (normalized name match)", lookup_name=norm)
            return _finish()
    # 4. shared-stem prefix, only if unambiguous
    pcands = idx.find_prefix(inst.obj_name, exclude_labels=(flag_label,))
    if pcands:
        # group by candidate object NAME; signatures keyed by (name, library)
        # so multiple same-prefix objects inside ONE library are all counted
        by_cand = {}
        for label, lib, recd, cand_name in pcands:
            by_cand.setdefault(cand_name, []).append((label, lib, recd))
        sigs = {}
        flat = []
        for cand_name, lst in sorted(by_cand.items()):
            for label, lib, _ in lst:
                obj = lib.objects.get(cand_name)
                if obj is None:
                    continue
                flat.append((label, lib, cand_name))
                sigs[(cand_name, label)] = plm_object_signature(
                    obj, lib.tex_names)
        if len(set(sigs.values())) == 1 and sigs:
            label, lib, cand_name = flat[0]
            inst.resolved_lib = lib
            inst.resolved_from = label
            inst.resolved_obj_name = cand_name
            rec["status"] = "resolved"
            rec["strategy"] = "prefix_inferred"
            rec["chosen"] = label
            rec["candidates"] = [
                {"location": lb, "strategy": "prefix_inferred",
                 "object_name": cn, "object_signature": sv}
                for (cn, lb), sv in sorted(sigs.items())]
            rec["reason"] = (f"INFERRED: unique object signature among prefix "
                             f"candidates sharing >= 3 leading characters; "
                             f"matched {cand_name!r} in {label}")
            return _finish()
        # ambiguous or empty -> fall through to missing with full candidate log
        rec["candidates"] = [
            {"location": lb, "strategy": "prefix_inferred",
             "object_name": cn, "object_signature": sv}
            for (cn, lb), sv in sorted(sigs.items())]
    rec["status"] = "missing_object"
    rec["reason"] = (
        f"object {inst.obj_name!r} not found in the flag-designated library "
        f"{flag_label!r} nor in any of the {len(idx.libs)} indexed PLM "
        f"archives/embedded libraries")
    if rec["candidates"]:
        rec["reason"] += (f"; prefix-stage candidates exist but are ambiguous "
                          f"(different signatures) - refusing to guess")
    return _finish()


# ---------------------------------------------------------------------------
# Billboard foliage clusters (tree canopies / bushes)
# ---------------------------------------------------------------------------
# Transcribed from the Silent Hill decompilation
# (github.com/shdecompilations/silent-hill-decomp):
#   src/bodyprog/gfx/billboard_draw.c  - D_800AE204 (quad table) and
#   D_800AE4DC (cluster composition), Gfx_BillboardDraw();
#   src/bodyprog/world/world_map.c     - the modelBuffer->field_10 loop that
#   calls Gfx_BillboardDraw(1|2, ...) per unk1/field_10 entry (w selects the
#   cluster type).
# Each quad: (positionY, radius, angle_deg, half_w, half_h), ALL values in
# FULL Q8 world units relative to the billboard ANCHOR (source axes: X east,
# Y DOWN, Z south; angle measured around the Y axis, quad anchor/bottom vertex
# at anchor + (radius*sin(angle), positionY, radius*cos(angle))).
# SIZE PROOF (v9): half_w/half_h are the world-space half-extents directly:
# Gfx_BillboardDraw computes halfW_px = Q12_MULT(field_6,
# Q12(ReadGeomScreen())/temp_a0) with temp_a0 = (RotTransPers() << 2) = the
# raw GTE depth in Q8 world units (libgte smp_02.o returns SZ3>>2; view
# matrices are Q8), and the GTE projects a world offset dx at depth z to
# H*dx/z pixels -> world half-width = field_6 Q8 = 2.12 m for the largest
# canopy diamond (total 4.23 x 3.02 m).
_BILLBOARD_QUAD_TABLE = [
    # ---- cluster type 1 (w=0): big tree canopy, 12 quads (D_800AE204[0..11]) ----
    (89,   102, 160.0, 542, 387),
    (21,   306, 300.0, 573, 356),
    (4,    306,  60.0, 558, 356),
    (-30,  289, 200.0, 527, 418),
    (-64,  255, 270.0, 527, 465),
    (-115, 306,  30.0, 449, 387),
    (-200, 289, 100.0, 589, 465),
    (-285, 221, 180.0, 496, 387),
    (-370, 272, 250.0, 465, 387),
    (-455, 255, 300.0, 449, 387),
    (-642, 170,   0.0, 418, 310),
    (-727, 136,  80.0, 387, 310),
    # ---- cluster type 2 (w=1): small bush, 5 quads (D_800AE204[12..16]) ----
    (13,   30,  220.0, 270, 270),
    (-64,  60,   50.0, 360, 240),
    (-115, 100, 180.0, 340, 190),
    (-141, 30,  100.0, 270, 240),
    (-192, 70,  320.0, 340, 180),
]
BILLBOARD_TYPES = {
    0: {"name": "canopy_12", "quads": _BILLBOARD_QUAD_TABLE[0:12]},
    1: {"name": "bush_5", "quads": _BILLBOARD_QUAD_TABLE[12:17]},
}

# The engine's billboard leaf texture (AUTHORITATIVE, v10):
#   filetable.c.USA.inc /* 1799 */ TIM/BG_ETC.TIM (FILE_TIM_BG_ETC_TIM), 66
#   blocks = 16896 bytes on disc: a 4bpp CLUT TIM whose pixel block is a
#   128x256-texel sheet with an 11 x 16-color CLUT block.  The engine loads
#   it ONCE at boot (GameState_KcetLogo_Update -> GameFs_BgEtcGfxLoad ->
#   Fs_QueuePostLoadTim) into VRAM page 12 (x=768, y=0) with the CLUT block
#   relocated to (192,0).  Gfx_BillboardDraw hardcodes tPage=44 (= VRAM
#   page 12, x=768, 4bpp, ABR bits set but INACTIVE because the ST bit is
#   clear) and clut=140 (= VRAM (192,2) = CLUT ROW 2 of the relocated
#   block); the quads sample the window u[0,63] v[128,191] = texel columns
#   0-63 of sheet rows 128-191.  Rendering is OPAQUE punch-through (PS1 4bpp
#   texel INDEX 0 fully transparent; setPolyGT4 code 0x3C has ST clear; the
#   window references palette colors 1-8 = dark greens, ~67.6% transparent
#   index 0), so alphaMode=MASK with cutoff 0.5 is engine-exact in glTF.
#   History: a synthetic reconstruction was used in v5 and REJECTED by the
#   user as too inaccurate; v6 dropped the billboards while the texture was
#   believed exe-embedded; v8/v9 textured the rings with TEST/LEAVES.TIM
#   (filetable 1768 - a dev-folder file referenced by NO decompiled code;
#   its bitmap/CLUT are byte-identical to the engine's BG_ETC window and
#   palette row 2, so those exports were visually right); v10 re-sources
#   the texture to the ENGINE-AUTHORITATIVE TIM/BG_ETC.TIM - the file
#   GameFs_BgEtcGfxLoad actually uploads into the billboard's texture page
#   (the embedded PNG is byte-identical to v9's).  v10 AUTO-DISCOVERS
#   BG_ETC.TIM through the standard texture resolver (exact_filename
#   strategy, like every other TIM) and exports the engine-exact rings
#   textured with it.  If BG_ETC.TIM is absent from every scanned root, the
#   drop is LOUD: every dropped anchor is recorded in
#   report['leaf_billboards_dropped'] and logged as a WARNING; no other
#   texture, material or mesh is ever affected.  There is NO LEAVES.TIM
#   fallback (user instruction: a fallback is a loss in accuracy).
#   --leaf-texture <PNG> overrides the discovered TIM with a user-supplied
#   extraction.
LEAF_TEXTURE_W, LEAF_TEXTURE_H = 64, 64     # the engine UV window size


# ---------------------------------------------------------------------------
# IPD parsing (room assembly)
# ---------------------------------------------------------------------------
@dataclass
class CollisionData:
    """s_IpdCollisionData @0x54, fully parsed + verbatim (SH1X contract).

    Array offsets in the FILE are RELATIVE TO 0x54 (the collision block
    start) — measured on HP0000..HP0003 + THRF9FD (the splitV/surf/poly
    tables tile the region between modelOrder and the PLM exactly when
    read as 0x54+field; absolute-reading overlaps the instance tables).
    """
    position_x: int = 0            # s32 Q23.8
    position_z: int = 0
    n_split_v: int = 0
    n_surface: int = 0
    n_polygon: int = 0
    n_cylinder: int = 0
    split_vertices: tuple = ()      # ((x,y,z) s16 Q7.8, ...)
    surfaces: tuple = ()           # dicts, parsed bitfields
    polygons: tuple = ()           # dicts
    cylinders: tuple = ()
    cell_size: int = 0             # s16 Q8
    cell_count_x: int = 0
    cell_count_z: int = 0
    shape_allocs: tuple = ()       # ((shapeLutIdx, surfaceLutIdx) s16, ...)
    shape_lut_size: int = 0
    surface_lut_size: int = 0
    shape_lut: tuple = ()           # u8
    surface_lut: tuple = ()         # u8
    shape_pass_counter: int = 0
    stamp_buffer: tuple = ()        # u8 x 256
    header_raw: bytes = b""        # 0x54..0x88 verbatim
    problems: list = field(default_factory=list)
    # W102 A6-F2 (hostile-input audit): every array the bounds guards
    # below DROP (an out-of-file offset — a corrupt/hand-edited IPD) is
    # recorded here; parse_ipd forwards the list into room.problems so a
    # hostile file can never export with silently-empty decoded tables
    # (the counts stay verbatim — the roundtrip contract survives, but
    # the DECODED fields are then NOT pure functions of the raws and
    # consumers like the W77 D1 camera gate would read empties).


def parse_collision(data):
    """Parse the s_IpdCollisionData at FILE offset 0x54 (fixed header
    position; ipd.ksy collision_offset).  Offsets are collision-relative."""
    co = 0x54
    if len(data) < co + 0x34:
        # W102 A6-F2: a too-small file has NO collision block at all.
        # The old silent None return (SH1X.collision = null) becomes a
        # LOUD problems-carrying empty CollisionData — the caller's
        # verbatim raw capture is empty either way, but the report now
        # says why (a hostile/truncated IPD can no longer pass silently).
        c = CollisionData()
        c.problems.append(
            f"collision: file is {len(data)}B — smaller than the 0x88-byte "
            f"s_IpdCollisionData header position; no collision parsed")
        return c
    c = CollisionData()
    c.position_x, c.position_z = s32(data, co), s32(data, co + 4)
    c.n_split_v, c.n_surface, c.n_polygon, c.n_cylinder = (
        data[co + 8], data[co + 9], data[co + 10], data[co + 11])
    # array offsets are RELATIVE TO THE COLLISION BLOCK (0x54): the runtime
    # struct's pointers are ipdHdr-relative and PTR_OFFSET_RESOLVE'd against
    # the collision block start; measured — the splitV/surf/poly tables then
    # tile the gap between modelOrder and the PLM exactly (HP0003:
    # 0x4b4..0x1113 vs lmHdr 0x1114).
    sv_off, su_off, pg_off, cy_off = struct.unpack_from("<IIII", data, co + 12)
    sa_off = u32(data, co + 0x20)
    sv_off += co; su_off += co; pg_off += co; cy_off += co; sa_off += co
    c.cell_size = s16(data, co + 0x1C)
    c.cell_count_x, c.cell_count_z = data[co + 0x1E], data[co + 0x1F]
    c.shape_lut_size, c.surface_lut_size = u16(data, co + 0x24), u16(data, co + 0x24 + 2)
    shl_off, sul_off = struct.unpack_from("<II", data, co + 0x28)
    shl_off += co; sul_off += co
    c.shape_pass_counter = data[co + 0x30]
    c.stamp_buffer = tuple(data[co + 0x34:co + 0x134])
    c.header_raw = bytes(data[co:co + 0x34])
    end = len(data)
    def ok(off, n):
        return off + n <= end
    if ok(sv_off, c.n_split_v * 6) and c.n_split_v:
        c.split_vertices = tuple(
            struct.unpack_from("<3h", data, sv_off + 6 * i)
            for i in range(c.n_split_v))
    elif c.n_split_v:
        c.problems.append(
            f"collision: splitVertices table at 0x{sv_off:X} "
            f"({c.n_split_v} x 6B) out of file bounds — DECODED FIELD "
            f"EMPTIED (the verbatim blockRaw keeps the source bytes)")
    if ok(su_off, c.n_surface * 12) and c.n_surface:
        surfs = []
        for i in range(c.n_surface):
            o = su_off + 12 * i
            u16v = u16(data, o + 6)
            surfs.append({
                "offset": list(struct.unpack_from("<3h", data, o)),
                "floorType": u16v & 0x1F,
                "disableHeight": (u16v >> 5) & 7,
                "surfaceCacheIdx": (u16v >> 8) & 3,
                "triggerFlagIdx": (u16v >> 11) & 0xF,
                "slopeGradientX": s16(data, o + 8),
                "slopeGradientZ": s16(data, o + 10),
                "raw": bytes(data[o:o + 12]),
            })
        c.surfaces = tuple(surfs)
    elif c.n_surface:
        c.problems.append(
            f"collision: surfaces table at 0x{su_off:X} "
            f"({c.n_surface} x 12B) out of file bounds — DECODED FIELD "
            f"EMPTIED (the verbatim blockRaw keeps the source bytes)")
    if ok(pg_off, c.n_polygon * 10) and c.n_polygon:
        polys = []
        for i in range(c.n_polygon):
            o = pg_off + 10 * i
            # decomp s_IpdPolygon layout (formats/ipd.h), 10 bytes:
            #   bytes 0-1: offsetX:14 | triggerFlagIdxHigh:2   (u16)
            #   bytes 2-3: offsetY:14 | triggerFlagIdxLow:2    (u16)
            #   bytes 4-5: offsetZ (s16, no bits)
            #   bytes 6-9: splitVertexIdx0/1, surfaceIdx0/1
            # The engine combines the nibbles as (High << 2) | Low with High
            # from word0/offsetX (collision.c:1066, ray.c:464) — v43 RIP2-3:
            # the old (Low << 2) | High (the ksy form) swapped them.
            wx, wy = u16(data, o), u16(data, o + 2)
            polys.append({
                "offsetX": wx & 0x3FFF,
                "offsetY": wy & 0x3FFF,
                "offsetZ": s16(data, o + 4),
                "triggerFlagIdx": ((wx >> 14) & 3) << 2 | ((wy >> 14) & 3),
                "splitVertexIdx0": data[o + 6],
                "splitVertexIdx1": data[o + 7],
                "surfaceIdx0": data[o + 8],
                "surfaceIdx1": data[o + 9],
                "raw": bytes(data[o:o + 10]),
            })
        c.polygons = tuple(polys)
    elif c.n_polygon:
        c.problems.append(
            f"collision: polygons table at 0x{pg_off:X} "
            f"({c.n_polygon} x 10B) out of file bounds — DECODED FIELD "
            f"EMPTIED (the verbatim blockRaw keeps the source bytes)")
    if ok(cy_off, c.n_cylinder * 10) and c.n_cylinder:
        cyls = []
        for i in range(c.n_cylinder):
            o = cy_off + 10 * i
            # decomp s_IpdCylinder layout (formats/ipd.h:71-77): word0 =
            # floorType:5 | disableHeight:3 | triggerFlagIdx:4  -> bits 8-11
            # (v43 RIP2-2: was >>12, the 4 pad bits — the engine reads
            # cylinder->triggerFlagIdx directly, collision.c:1762).
            u16v = u16(data, o)
            cyls.append({
                "floorType": u16v & 0x1F,
                "disableHeight": (u16v >> 5) & 7,
                "triggerFlagIdx": (u16v >> 8) & 0xF,
                "offset": list(struct.unpack_from("<3h", data, o + 2)),
                "radius": s16(data, o + 8),
                "raw": bytes(data[o:o + 10]),
            })
        c.cylinders = tuple(cyls)
    elif c.n_cylinder:
        c.problems.append(
            f"collision: cylinders table at 0x{cy_off:X} "
            f"({c.n_cylinder} x 10B) out of file bounds — DECODED FIELD "
            f"EMPTIED (the verbatim blockRaw keeps the source bytes)")
    n_alloc = (c.cell_count_x * c.cell_count_z) + 1
    if ok(sa_off, n_alloc * 4) and n_alloc > 1:
        c.shape_allocs = tuple(
            struct.unpack_from("<2h", data, sa_off + 4 * i)
            for i in range(n_alloc))
    elif n_alloc > 1:
        c.problems.append(
            f"collision: shapeAllocs table at 0x{sa_off:X} "
            f"({n_alloc} x 4B) out of file bounds — DECODED FIELD EMPTIED "
            f"(the verbatim blockRaw keeps the source bytes)")
    if ok(shl_off, c.shape_lut_size) and c.shape_lut_size:
        c.shape_lut = tuple(data[shl_off:shl_off + c.shape_lut_size])
    elif c.shape_lut_size:
        c.problems.append(
            f"collision: shapeLut at 0x{shl_off:X} ({c.shape_lut_size}B) "
            f"out of file bounds — DECODED FIELD EMPTIED")
    if ok(sul_off, c.surface_lut_size) and c.surface_lut_size:
        c.surface_lut = tuple(data[sul_off:sul_off + c.surface_lut_size])
    elif c.surface_lut_size:
        c.problems.append(
            f"collision: surfaceLut at 0x{sul_off:X} ({c.surface_lut_size}B) "
            f"out of file bounds — DECODED FIELD EMPTIED")
    return c


@dataclass
class Instance:
    obj_name: str
    source: str            # 'ipd' | 'glb'
    rt: tuple              # 9 s16 values, row-major 3x3 (1.3.12 fixed point)
    t: tuple               # (tx, ty, tz)
    context: str = ""      # "pos group g entry e" for error reporting
    group: int = 0         # index of the owning model buffer (pos group) —
                           # the engine's draw unit (WorldMap_Draw iterates
                           # modelBuffers; the billboard loop runs per buffer)
    resolved_lib: object = None   # PlmLibrary the object was imported from
    resolved_from: str = ""      # index label of that library
    resolved_obj_name: str = ""  # object name inside resolved_lib (prefix case)
    obj_idx: int = -1      # modelInfos index (the engine's obj_id) — SH1X
    raw: bytes = b""       # the 36B s_IpdModelInstance verbatim — SH1X

    @property
    def lookup_name(self):
        return self.resolved_obj_name or self.obj_name

    @property
    def effective_source(self):
        if self.resolved_lib is not None:
            return f"imported:{self.resolved_from}"
        return self.source


@dataclass
class Room:
    name: str
    path: str
    x_pos: int
    y_pos: int
    pos_num: int = 0
    instances: list = field(default_factory=list)
    unplaced: list = field(default_factory=list)   # embedded-PLM objects never placed
    sub_objects: list = field(default_factory=list) # unk1 table entries (leaf placements)
    problems: list = field(default_factory=list)
    # ---- v11: the engine's DRAW-ORDER system (WorldMap_Draw, world_map.c) ----
    order_count: int = 0            # unk1_num @10 [modelOrderCount]
    model_order: list = field(default_factory=list)   # u8 buffer indices
    subcell_table: dict = field(default_factory=dict)  # (z,x) -> (start,count)
    buffer_subcells: dict = field(default_factory=dict)  # buffer -> [(z,x)]
    order_problems: list = field(default_factory=list)
    # per-buffer billboard anchor records, keyed by buffer index (the engine
    # draws a buffer's field_10 anchors AFTER that buffer's instances)
    buffer_billboards: dict = field(default_factory=dict)
    # ---- SH1X verbatim capture (byte-identical extras contract) ----
    header_raw: bytes = b""            # the 84B s_IpdHeader verbatim
    model_info_raws: tuple = ()        # per-modelInfo 16B raw blocks
    model_buffer_raws: tuple = ()      # per-modelBuffer 24B raw blocks
    billboard_raws: dict = field(default_factory=dict)   # buffer -> [8B blocks]
    subchunk_raws: dict = field(default_factory=dict)    # buffer -> [8B blocks]
    file_size: int = 0
    file_sha256: str = ""
    # collision (s_IpdCollisionData @0x54) — fully parsed + verbatim
    collision: object = None
    collision_raw: bytes = b""          # 0x54 .. lmHdr (incl. arrays) verbatim


def parse_ipd(path, resolver):
    """Parse one IPD file into a Room (instances referencing PLM libraries)."""
    data = open(path, "rb").read()
    stem = os.path.splitext(os.path.basename(path))[0]
    # W102 A6-F3 (hostile-input audit, W102 V4 hoisted): the s_IpdHeader is
    # 84 bytes; a shorter file used to crash at the Room constructor's own
    # s8/s8/u8 reads (5B/0B files — raw struct.error) and, past those, at the
    # u32(data, 80) modelOrderOff read / the subcell-table reads.  Fail with
    # a readable message instead, BEFORE any struct is touched.
    if len(data) < 0x54:
        raise ValueError(
            f"{stem}: IPD is {len(data)}B — smaller than the 84-byte "
            f"s_IpdHeader (formats/ipd.h); refusing to parse")
    room = Room(stem, path, s8(data, 2), s8(data, 0 + 3), pos_num=u8(data, 9))
    room.file_size = len(data)
    room.file_sha256 = hashlib.sha256(data).hexdigest()
    room.header_raw = bytes(data[0:0x54])
    room.collision = parse_collision(data)
    # W102 A6-F2: forward the collision parse's dropped-array problems
    # into the room's loud report channel (a corrupt/hand-edited IPD used
    # to export with silently-empty decoded collision tables).
    if room.collision is not None and getattr(room.collision, "problems", None):
        room.problems.extend(
            f"{stem}: {p}" for p in room.collision.problems)
    if u8(data, 0) != 0x14:
        raise ValueError(f"{stem}: bad IPD id 0x{u8(data, 0):02X}")
    plm_off = u32(data, 4)
    obj_num, pos_num = u8(data, 8), u8(data, 9)
    room.order_count = u8(data, 10)          # [modelOrderCount]
    if u8(data, 11) != 0:                   # unk2 @11: observed 0 everywhere
        room.problems.append(f"{stem}: IPD header byte @11 is "
                             f"{u8(data, 11)} (expected 0) — reported, not guessed")
    pad_12_19 = data[12:20]
    if any(pad_12_19):
        room.problems.append(f"{stem}: IPD header pad bytes 12..19 nonzero "
                             f"({pad_12_19.hex()}) — reported, not guessed")
    name_off = u32(data, 20)
    data_off = u32(data, 24)
    order_off = u32(data, 80)               # [modelOrderList]
    room.plm = PlmLibrary.parse(data, plm_off, f"{stem}(embedded)")
    # SH1X: the full verbatim collision block (header + arrays) spans
    # 0x54 .. plm_off (the PLM start) — includes every array between.
    room.collision_raw = bytes(data[0x54:plm_off]) if plm_off > 0x54 else b""
    # SH1X: unreferenced trailing bytes of the embedded PLM (after the
    # LAST mesh table, to the file end) — the byte-identical contract.
    last_end = plm_off + 20
    for obj in room.plm.all_objects:
        for mesh in obj.meshes:
            # every table of this mesh, PLM-relative
            mh = mesh.header_raw
            po, vx, vz, nm_, sl = struct.unpack_from("<IIIII", mh, 4)
            last_end = max(last_end,
                           plm_off + po + len(mesh.packs) * 20,
                           plm_off + vx + len(mesh.verts) * 4,
                           plm_off + vz + len(mesh.verts) * 2,
                           plm_off + nm_ + len(mesh.normals_a) * 4,
                           plm_off + sl + len(mesh.slot_vertex))
    if len(data) > last_end:
        room.plm.trailing_raw = bytes(data[last_end:])
    glb_ent = resolver.find_glb(stem)
    room.glb = None
    if glb_ent is not None:
        room.glb = PlmLibrary.parse(glb_ent.read_bytes(), 0,
                                    os.path.basename(glb_ent.vpath))
    # ---- v11: the per-subcell DRAW-RANGE table + model ORDER list ----------
    # WorldMap_Draw (world_map.c:1349-1352):
    #   temp_fp = &ipdHdr->textureCount + (subcellZ * 10) + (subcellX * 2);
    #   for (i = temp_fp[0]; i < (temp_fp[1] + temp_fp[0]); i++)
    #       modelBuffer = &ipdHdr->modelBuffers[ipdHdr->modelOrderList[i]];
    # textureCount sits at runtime offset 0x1C = FILE offset 28; the table is
    # 5x5 entries of (u8 start, u8 count) = 50 bytes at file 28..77; the
    # model order list is u8[modelOrderCount] at file order_off (header @80).
    if room.order_count:
        if order_off + room.order_count > len(data):
            room.problems.append(
                f"{stem}: model order list at 0x{order_off:X}+{room.order_count} "
                f"out of file bounds — order data NOT parsed")
        else:
            room.model_order = [u8(data, order_off + i)
                                for i in range(room.order_count)]
            oob = [v for v in room.model_order if v >= pos_num]
            if oob:
                room.problems.append(
                    f"{stem}: model order list references nonexistent model "
                    f"buffers {sorted(set(oob))} (pos_num={pos_num})")
    for sz in range(5):
        for sx in range(5):
            o = 28 + sz * 10 + sx * 2
            start, count = u8(data, o), u8(data, o + 1)
            room.subcell_table[(sz, sx)] = (start, count)
    # buffer -> subcells that draw it (and per-range ascending-order check:
    # the engine's within-range order is the list order — MEASURED ascending
    # in every provided file, which is why file order == engine add order)
    for (sz, sx), (start, count) in room.subcell_table.items():
        seg = room.model_order[start:start + count] if room.model_order else []
        if len(seg) != count:
            room.order_problems.append(
                f"subcell ({sx},{sz}) range [{start},{start + count}) exceeds "
                f"the model order list ({len(room.model_order)} entries)")
            continue
        for b in seg:
            room.buffer_subcells.setdefault(b, []).append((sx, sz))
        if seg != sorted(seg):
            room.order_problems.append(
                f"subcell ({sx},{sz}) model order range is NOT ascending "
                f"({seg}) — the engine would draw these buffers in THIS "
                f"order, which differs from the file order; the export's "
                f"file-order emission may mis-layer same-bucket ties "
                f"between these buffers (reported loudly, not guessed)")
    unreferenced = [b for b in range(pos_num)
                    if b not in room.buffer_subcells]
    if unreferenced:
        room.order_problems.append(
            f"model buffers {unreferenced} are referenced by NO subcell "
            f"range — the engine NEVER draws them; still exported (the "
            f"wallpaper shows the whole scene — documented static "
            f"deviation) and reported here")
    # name list
    names = []
    model_info_raws = []
    for i in range(obj_num):
        o = name_off + 16 * i
        if o + 16 > len(data):
            room.problems.append(f"objname entry {i} out of bounds")
            break
        names.append((s32(data, o),
                      data[o + 4:o + 12].decode("ascii", "replace").rstrip("\x00")))
        model_info_raws.append(bytes(data[o:o + 16]))
    room.model_info_raws = tuple(model_info_raws)
    used_names = set()
    model_buffer_raws = []
    for pi in range(pos_num):
        poff = data_off + 24 * pi
        if poff + 24 > len(data):
            room.problems.append(f"pos group {pi} header out of bounds")
            break
        pobj_num = u8(data, poff)
        unk1_num = u8(data, poff + 1)
        unk2_num = u8(data, poff + 2)
        model_buffer_raws.append(bytes(data[poff:poff + 24]))
        pdata_off = u32(data, poff + 12)
        punk1_off = u32(data, poff + 16)
        punk2_off = u32(data, poff + 20)
        room.billboard_raws[pi] = []
        room.subchunk_raws[pi] = []
        for j in range(pobj_num):
            doff = pdata_off + 36 * j
            if doff + 36 > len(data):
                room.problems.append(f"{stem}: pos group {pi} instance {j} out of bounds")
                break
            obj_id = s32(data, doff)
            if not (0 <= obj_id < len(names)):
                room.problems.append(
                    f"{stem}: pos group {pi} instance {j}: obj_id {obj_id} out of range")
                continue
            flag, name = names[obj_id]
            rt = tuple(s16(data, doff + 4 + k * 2) for k in range(9))
            tx, ty, tz = s32(data, doff + 24), s32(data, doff + 28), s32(data, doff + 32)
            ctx = f"pos group {pi} entry {j}"
            if flag == 0:
                used_names.add(name)
                room.instances.append(Instance(name, "ipd", rt, (tx, ty, tz), ctx,
                                               group=pi, obj_idx=obj_id,
                                               raw=bytes(data[doff:doff + 36])))
            elif flag == 1:
                used_names.add(name)
                room.instances.append(Instance(name, "glb", rt, (tx, ty, tz), ctx,
                                               group=pi, obj_idx=obj_id,
                                               raw=bytes(data[doff:doff + 36])))
            else:
                room.problems.append(f"{stem}: unknown objname flag {flag} for {name!r}")
        # ---- billboard foliage anchor table ("unk1" / decomp field_10) ------
        # unk1: unk1_num entries x 8 bytes at punk1_off, each (s16 x, y, z, w)
        # in Q8 world units (chunk-relative) - the ANCHOR POSITIONS of
        # camera-facing foliage billboard clusters.
        #
        # DEFINITIVE semantics (silent-hill-decomp, src/bodyprog/world/world_map.c,
        # Ipd_ChunkDraw loop over modelBuffer->field_10):
        #   switch ((s8)entry->pad) {          // the w field
        #     case 0: Gfx_BillboardDraw(1, vx+chunkBoundX, vy, vz+chunkBoundZ, ...)
        #     case 1: Gfx_BillboardDraw(2, ...)
        #   }
        # Gfx_BillboardDraw (src/bodyprog/gfx/billboard_draw.c) draws a RING of
        # screen-aligned diamond quads (type 1 = 12 quads = tree canopy, type 2
        # = 5 quads = bush) around the anchor using the hardcoded D_800AE204
        # table, textured with the REAL ENGINE DISC FILE TIM/BG_ETC.TIM
        # (filetable index 1799, uploaded at boot into VRAM page 12 by
        # GameFs_BgEtcGfxLoad; tpage 44 = page 12, clut 140 = (192,2) = CLUT
        # row 2; window u[0,63] v[128,191] of the 128x256 4bpp sheet; opaque
        # punch-through rendering - ST bit clear, texel index 0 transparent).
        # The PLM libraries' LEAF_1/LEAF_2 triangles are never rendered by
        # this path (they are unplaced library entries).
        #
        # SCALE (Q8 = IPD world units /256, decomp-verified, v9):
        #   * entry positions are Q8 chunk-relative (decomp: Q8_TO_Q12(vx +
        #     chunkBoundX) - same convention as instance translations);
        #   * D_800AE204 ring offsets (positionY 89..-727, radius 102..306) are
        #     Q8 units applied directly: the type-1 ring spans anchor+0.35 ..
        #     anchor-2.84 m in the Y-DOWN source (i.e. 0.35 m below to 2.84 m
        #     ABOVE the anchor);
        #   * quad half-sizes (field_6/field_8, 387..589) are ALSO full Q8
        #     units: RotTransPers returns SZ3>>2 (libgte disassembly), so
        #     Gfx_BillboardDraw's `temp_a0 = ret<<2` is the raw Q8 depth and
        #     halfW_px = field_6*H/z means world half-width = field_6 Q8
        #     (542 -> 2.12 m half-width, 4.23 x 3.02 m diamond).  The v6-v8
        #     "/4" reading was WRONG (it misread the RotTransPers return as
        #     the raw depth); rectified in v9.
        for k in range(unk1_num):
            if punk1_off + 8 * k + 8 > len(data):
                room.problems.append(
                    f"{stem}: pos group {pi} billboard entry {k} out of bounds")
                break
            sx, sy, sz, sw = struct.unpack_from("<4h", data, punk1_off + 8 * k)
            room.billboard_raws[pi].append(
                bytes(data[punk1_off + 8 * k:punk1_off + 8 * k + 8]))
            if sw not in BILLBOARD_TYPES:
                room.problems.append(
                    f"{stem}: pos group {pi} billboard entry {k}: unknown "
                    f"cluster type w={sw} - entry NOT placed (witnessed values "
                    f"across provided data are 0 and 1 only)")
                room.sub_objects.append(
                    {"group": pi, "index": k, "x": sx, "y": sy, "z": sz,
                     "w": sw, "cluster": None, "quads": 0,
                     "reason": f"unknown cluster type w={sw}"})
                continue
            room.sub_objects.append(
                {"group": pi, "index": k, "x": sx, "y": sy, "z": sz,
                 "w": sw, "cluster": BILLBOARD_TYPES[sw]["name"],
                 "quads": len(BILLBOARD_TYPES[sw]["quads"])})
            room.buffer_billboards.setdefault(pi, []).append(
                {"group": pi, "index": k, "x": sx, "y": sy, "z": sz,
                 "w": sw, "cluster": BILLBOARD_TYPES[sw]["name"],
                 "quads": len(BILLBOARD_TYPES[sw]["quads"])})
        # subchunk visibility ranges (s_SubchunkRange 8B each) — SH1X verbatim
        for k in range(unk2_num):
            if punk2_off + 8 * k + 8 > len(data):
                room.problems.append(
                    f"{stem}: pos group {pi} subchunk range {k} out of bounds")
                break
            room.subchunk_raws[pi].append(
                bytes(data[punk2_off + 8 * k:punk2_off + 8 * k + 8]))
    room.model_buffer_raws = tuple(model_buffer_raws)
    # unplaced embedded-PLM objects (never referenced by position data).
    # DEFAULT: not exported (the IPD's position data is the authoritative placement;
    # exporting them at identity transform would fabricate placement, which the legacy
    # tool did only as a completeness hack).  --include-unused puts them in a clearly
    # labeled node at identity transform, matching legacy behavior.
    room.unplaced = [n for n in dict.fromkeys(room.plm.obj_order) if n not in used_names]
    # object-reference resolution (flag-library -> sibling -> variant -> prefix).
    # One ledger record per distinct (room, name, source) - the COMPLETE
    # reference ledger, resolved and unresolved alike, as required by the
    # audit spec.  Nothing is skipped silently.
    if resolver.plm_index is not None:
        for inst in room.instances:
            resolve_object_reference(room, inst, resolver)
    return room


# ---------------------------------------------------------------------------
# Billboard foliage cluster meshes (engine-exact rings; textured with the
# auto-discovered TIM/BG_ETC.TIM, or --leaf-texture; dropped loudly only
# when neither is available)
# ---------------------------------------------------------------------------
# Quad geometry follows Gfx_BillboardDraw exactly: each diamond has its
# BOTTOM VERTEX at the ring position, apex 2*half_h straight up (source
# -Y), side vertices +-half_w along the tangent at half_h above the bottom
# vertex, and the engine UV window u[0,63] x v[128,191] of the BG_ETC sheet
# assigned to the corners exactly as the decompiled packet code writes them
# (top=(0,128), right=(63,128), left=(0,191), bottom=(63,191) - relative to
# the 64x64 window these are (0,0),(63,0),(0,63),(63,63)).
# ENGINE SIZE (v9, CORRECTED): half_w/half_h are used as FULL Q8 world
# units.  Proof chain: libgte smp_02.o RotTransPers returns SZ3>>2
# (`mfc2 $2, $19; jr $ra; sra $2, $2, 2`), so Gfx_BillboardDraw's
# `temp_a0 = ret << 2` is the RAW GTE depth (Q8 world units - the view
# matrix pipeline is Q8, and the mesh path stores the same raw depth via
# gte_stsz3 for its fog far-clip comparison), and
# halfW_px = Q12_MULT(field_6, Q12(H)/temp_a0) = field_6*H/z.  The GTE
# projects a world offset dx at depth z to H*dx/z pixels, therefore the
# diamond's world half-width IS field_6 Q8 (542 -> 2.12 m; 4.23 x 3.02 m
# diamond).  (v6-v8 divided by 4 - a misreading of the RotTransPers return
# - and produced quarter-size diamonds; rectified here.)
# VERTICAL (engine-literal, only mode): the rasterizer puts the BOTTOM
# vertex at the ring position's screen y and the apex 2*half_h above it -
# with a level camera that is exactly "diamond hangs UP from the ring
# position" in world space (setXY4(x, y-2h, x+w, y-h, x-w, y-h, x, y)).
# ORIENTATION (the ONLY forced deviation, minimal): the engine draws every
# diamond SCREEN-ALIGNED (it rotates to face the camera each frame); a
# static glTF file cannot track a viewer.  Each engine diamond is exported
# as exactly ONE vertical quad whose horizontal axis is the RING TANGENT at
# the diamond's angle - i.e. the quad's normal is the radial direction at
# that ring slot (the negation of the engine's own computed per-slot normal
# D_800AE204.field_C = (-sin, 0, -cos)).  NO geometry is added, removed or
# duplicated: 12 quads per canopy anchor, 5 per bush anchor, exactly the
# engine's per-cluster quad count, at the engine's exact ring positions,
# sizes, UVs and texture.  (The v8 "crossed-quad pair" - a 90-degree
# rotated duplicate added per diamond - was an ADDED artifact and has been
# REMOVED.)  doubleSided is engine-exact (the PSX GPU has no backface
# culling; the engine draws both windings of every quad).


def _leaf_material(builder, report, leaf_texture_png, leaf_texture_source):
    """Billboard leaf material bound to the REAL engine texture.

    v10: the texture is either the auto-discovered TIM/BG_ETC.TIM (engine
    window u[0,63] v[128,191], CLUT row 2 - see TextureLibrary.
    load_leaf_texture) or a --leaf-texture PNG override.  Returns the
    material index.  Engine-exact properties: alphaMode MASK cutoff 0.5
    (opaque punch-through; PS1 4bpp texel index 0 transparent, ST bit clear)
    and doubleSided (engine quads are camera-facing; static tangential
    diamonds are seen from both sides).
    """
    key = ("BILLBOARD",)
    if key in builder._material_keys:
        return builder._material_keys[key]
    if leaf_texture_png[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(
            f"billboard leaf texture from {leaf_texture_source!r} is not a PNG "
            f"(bad magic {leaf_texture_png[:8]!r}); the engine texture is "
            f"TIM/BG_ETC.TIM (filetable 1799; VRAM tpage 44 = page 12, "
            f"clut 140 = (192,2) = CLUT row 2, window u[0,63] v[128,191] "
            f"of the 128x256 sheet)")
    img_idx = builder.add_image(leaf_texture_png, "BILLBOARD_LEAF")
    tex_idx = builder.add_texture(img_idx)
    mat_idx = builder.add_material(
        key, "BILLBOARD_LEAF", tex_idx=tex_idx,
        has_alpha=True, alpha_mode="MASK", alpha_cutoff=0.5,
        double_sided=True)
    return mat_idx


def build_billboard_meshes(room, builder, report, leaf_texture=None,
                          anchors=None):
    """One mesh per unk1/field_10 anchor: the engine's billboard quad ring.

    v11: `anchors` selects WHICH buffer's anchors to build (the engine runs
    the field_10 loop once per model buffer, AFTER that buffer's instances —
    world_map.c:1378; the export interleaves accordingly).  None = all
    anchors (v10 behavior, used by the loud-drop bookkeeping).

    v10 POLICY (unchanged): textured with the REAL engine texture - either
    the auto-discovered TIM/BG_ETC.TIM (filetable 1799, uploaded at boot
    into VRAM page 12 by GameFs_BgEtcGfxLoad; decoded as the engine window
    u[0,63] v[128,191] with CLUT row 2 and PS1 index-0 punch-through
    alpha) or a --leaf-texture PNG override.  `leaf_texture` is a dict
    {"png": bytes, "source": str, "status": str} or None.  Only when None
    are the leaf billboards DROPPED - and every dropped anchor is loudly
    reported in report['leaf_billboards_dropped'] (never a silent drop).
    There is NO LEAVES.TIM fallback (user instruction: a fallback is a
    loss in accuracy - LEAVES.TIM is referenced by no decompiled code).

    Returns the created mesh indices (also records cluster stats in report).
    """
    mesh_indices = []
    if not room.sub_objects:
        return mesh_indices
    if not leaf_texture:
        # ---- DROP, loudly: no real leaf texture available in any root ------
        # ONLY the leaf billboards are dropped; every other texture, material
        # and mesh of the room is untouched (proven by corpus regression).
        # v11: the drop report is AGGREGATED across per-buffer calls — each
        # call counts ONLY its own `anchors` scope (a buffer's field_10
        # entries), so the totals equal the single-pass v10 numbers exactly.
        cur = [e for e in (room.sub_objects if anchors is None else anchors)
               if e.get("cluster")]
        by_cluster = {}
        for e in cur:
            by_cluster[e["cluster"]] = by_cluster.get(e["cluster"], 0) + 1
        drop = report.get("leaf_billboards_dropped")
        if drop is None:
            drop = report["leaf_billboards_dropped"] = {
                "anchors_dropped": 0,
                "clusters": {},
                "quads_not_drawn": 0,
                "entries": [],
                "unplaced_entries": [],
                "reason": (
                "the engine billboard leaf texture TIM/BG_ETC.TIM "
                "(filetable index 1799; loaded at boot into VRAM page 12 by "
                "GameFs_BgEtcGfxLoad and sampled by Gfx_BillboardDraw at VRAM "
                "tpage 44, clut 140 = (192,2) = CLUT row 2, window "
                "u[0,63] v[128,191] of the 128x256 sheet) was not found in "
                "any scanned root or archive; the v5 synthetic "
                "reconstruction was judged too inaccurate by the user and is "
                "REMOVED - the foliage billboards are dropped rather than "
                "rendered inaccurately"),
            }
        # aggregate THIS call's (per-buffer) anchors into the drop report
        drop["anchors_dropped"] += len(cur)
        for k, v in by_cluster.items():
            drop["clusters"][k] = drop["clusters"].get(k, 0) + v
        drop["quads_not_drawn"] += sum(e.get("quads", 0) for e in cur)
        drop["entries"].extend(dict(e) for e in cur)
        if anchors is None:      # only the full-room call reports unplaced
            drop["unplaced_entries"] = [dict(e) for e in room.sub_objects
                                        if not e.get("cluster")]
        drop["policy"] = (
            "drop the leaf billboards entirely; provide the real texture "
            "either as a discoverable BG_ETC.TIM in any search root (the "
            "standard resolver picks it up automatically) or via "
            "--leaf-texture <PNG> to export the engine-exact rings.  "
            "There is NO TEST/LEAVES.TIM fallback: that dev-folder file "
            "is referenced by no decompiled code and substituting it "
            "would be a loss in accuracy (user instruction).")
        drop["scope"] = (
            "ONLY the engine-drawn leaf billboards (unk1/field_10 "
            "foliage anchors) are dropped.  NO TIM-derived texture, "
            "material, mesh, or any other room geometry is affected - "
            "verified by byte-level regression on the full corpus.")
        return mesh_indices
    mat_idx = _leaf_material(builder, report, leaf_texture["png"],
                             leaf_texture["source"])
    report["billboard_texture"] = {
        "status": leaf_texture["status"],
        "source": leaf_texture["source"],
        "engine_facts": {
            "file": "TIM/BG_ETC.TIM",
            "filetable_index": 1799,
            "disc_size": "66 blocks = 16896 bytes",
            "loader": "GameState_KcetLogo_Update (b_konami.c:149) -> "
                      "GameFs_BgEtcGfxLoad (world_draw.c:80-85) -> "
                      "Fs_QueuePostLoadTim: pixel block -> VRAM page 12 "
                      "(768,0), CLUT block -> (192,0)",
            "format": "4bpp CLUT TIM, 128x256-texel sheet, 11 x 16-color "
                      "palettes (window references colors 1-8)",
            "vram": "tpage 44 = page 12 (x=768, 4bpp); clut 140 = (192,2) "
                    "= CLUT row 2 of the relocated block",
            "uv_window": "u[0,63] v[128,191] = texel columns 0-63 of "
                         "sheet rows 128-191 (a 64x64 window)",
            "rendering": "opaque punch-through (ST bit clear; texel index 0 "
                         "transparent) -> glTF alphaMode MASK cutoff 0.5",
            "no_fallback": "TEST/LEAVES.TIM (filetable 1768) is referenced "
                           "by no decompiled code and is NEVER used as a "
                           "fallback (user instruction: a fallback is a "
                           "loss in accuracy)",
        },
    }
    mx = MAP_CELL * room.x_pos
    mz = MAP_CELL * room.y_pos
    # v11: stats MERGE across per-buffer calls (the export now invokes this
    # builder once per model buffer, in the engine's add order)
    stats = report.setdefault("billboards",
                              {"anchors": 0, "canopies": 0, "bushes": 0,
                               "quads": 0, "unplaced": 0})
    for e in (room.sub_objects if anchors is None else anchors):
        cluster = BILLBOARD_TYPES.get(e.get("w"))
        if cluster is None:
            stats["unplaced"] += 1
            continue
        ax, ay, az = e["x"], e["y"], e["z"]
        pos, nrm, uv, idx = [], [], [], []
        for (py, rad, ang_deg, hw, hh) in cluster["quads"]:
            th = math.radians(ang_deg)
            s, c = math.sin(th), math.cos(th)
            # ENGINE SIZE (v9, corrected): hw/hh are FULL Q8 world units.
            # RotTransPers returns SZ3>>2 (libgte smp_02.o disassembly), so
            # Gfx_BillboardDraw's `temp_a0 = ret << 2` IS the raw GTE depth
            # (Q8 world units; the mesh path stores the identical raw depth
            # via gte_stsz3 and clips it against the same
            # `MIN(0x79C << (otShift+2), fog.farDistance)`), and
            # halfW_px = Q12_MULT(field_6, Q12(H)/temp_a0) = field_6*H/z.
            # The GTE projects a world offset dx at depth z to H*dx/z pixels,
            # so the world half-width is field_6 Q8 units as-is (no /4).
            # Ring offsets (radius / positionY) are Q8 units applied directly.
            # source-space ring position and tangent (angle around Y axis):
            # func_8005B55C computes position = (field_2*sin(angle),
            # positionY, field_2*cos(angle)) relative to the anchor.
            cx, cy, cz = ax + rad * s, ay + py, az + rad * c
            tx, tz = c, -s                       # ring tangent (source XZ)
            # diamond corners in SOURCE coords (Y down), engine-literal: the
            # screen-space diamond setXY4(x, y-2h, x+w, y-h, x-w, y-h, x, y)
            # with a level camera = bottom vertex AT the ring position, apex
            # 2*hh straight up (source -Y), side vertices +-hw along the
            # tangent at hh above the bottom vertex.
            corners = [
                (cx,           cy - 2 * hh, cz),            # top apex
                (cx + hw * tx, cy - hh,     cz + hw * tz),  # right side
                (cx - hw * tx, cy - hh,     cz - hw * tz),  # left side
                (cx,           cy,           cz),            # bottom (ring pos)
            ]
            uvs = [(0, 0), (63, 0), (0, 63), (63, 63)]   # engine window u[0,63]
            # v[128,191] of the BG_ETC sheet, mapped to the 64x64 window as
            # v-128 (corner order & assignment exactly as the decomp writes
            # them: top=(0,128), right=(63,128), left=(0,191),
            # bottom=(63,191))
            # STATIC-EXPORT ORIENTATION (the only forced deviation, minimal):
            # the engine rotates every diamond to face the camera
            # (screen-aligned); a static glTF cannot track a viewer, so the
            # ONE exported quad per engine diamond is oriented with its
            # horizontal axis along the RING TANGENT (normal = radial
            # direction = -D_800AE204.field_C, the engine's own computed
            # per-slot normal).  NO duplicated/rotated copies are added (the
            # v8 crossed-quad pair was an added artifact, removed in v9);
            # the engine draws both windings (PSX has no backface culling)
            # -> doubleSided material.
            gn = np.array([s, 0.0, c])             # radial outward (source)
            gn = np.array([gn[0], -gn[1], -gn[2]])  # -> glTF axes
            base = len(pos)
            for (sx_, sy_, sz_), (uu, vv) in zip(corners, uvs):
                gp = np.array([(sx_ + mx) * SCALE, -sy_ * SCALE,
                               -(sz_ + mz) * SCALE], dtype=np.float64)
                pos.append(tuple(gp))
                nrm.append((float(gn[0]), float(gn[1]), float(gn[2])))
                uv.append((uu / LEAF_TEXTURE_W, vv / LEAF_TEXTURE_H))
            # EMISSION (v11, engine-verbatim GT4 pair): the engine's setXY4
            # (billboard_draw.c:285-289) writes the corners in the order
            # (top, right, left, bottom) and the GPU draws the GT4 as
            # (top,right,left)+(right,bottom,left) — the shared edge is
            # right-left (the diamond's horizontal diagonal).  The pair is
            # emitted in EXACTLY that order so the consumer's reconstruction
            # pattern (idx[k+3]==idx[k+1] && idx[k+5]==idx[k+2]) rebuilds the
            # quad (MASK items are never nclip-culled — Gfx_BillboardDraw has
            # no cull — and their OT bucket is the ANCHOR-center depth,
            # reproduced from the four corners' mean).
            idx.extend([base + 0, base + 1, base + 2,
                        base + 1, base + 3, base + 2])
            stats["quads"] += 1          # exactly the engine's quad count
        if not idx:
            continue
        prim = {
            "attributes": {
                "POSITION": builder.add_positions(pos),
                "NORMAL": builder.add_normals(nrm),
                "TEXCOORD_0": builder.add_uvs(uv),
            },
            "indices": builder.add_indices(idx),
            "material": mat_idx,
            "mode": 4,
        }
        tname = "TREE_CANOPY" if e["w"] == 0 else "TREE_BUSH"
        mesh_indices.append(builder.add_mesh(
            f"{tname}_g{e['group']}i{e['index']}", [prim]))
        stats["anchors"] += 1
        stats["canopies" if e["w"] == 0 else "bushes"] += 1
        stats["static_orientation"] = (
            "single tangential quad per engine diamond (the engine draws "
            "every diamond camera-aligned; the static export freezes each "
            "diamond at its ring slot facing radially outward - "
            "-D_800AE204.field_C - with NO added geometry)")
        stats["diamond_sizes"] = (
            "full Q8: half-width field_6, half-height field_8 (largest "
            "canopy diamond 4.23 x 3.02 m) - v9 correction of the v8 /4 "
            "misreading, per the libgte RotTransPers disassembly")
    report["billboards"] = stats
    return mesh_indices


# ---------------------------------------------------------------------------
# glTF 2.0 / GLB writer
# ---------------------------------------------------------------------------
class GltfBuilder:
    """Hand-rolled glTF 2.0 writer with full control over accessors and embedding."""

    def __init__(self):
        self.bin = bytearray()
        self.json = {"asset": {"version": "2.0",
                               "generator": "ipd2gltf v11 (Silent Hill 1 IPD converter, decomp-verified emission contract)"},
                     "scene": 0,
                     "scenes": [{"name": "room", "nodes": []}],
                     "nodes": [], "meshes": [], "materials": [],
                     "textures": [], "images": [], "samplers": [], "accessors": [],
                     "bufferViews": [], "buffers": []}
        self.extensions_used = set()
        self._material_keys = {}
        self._image_hashes = {}
        self.stats = {"meshes": 0, "primitives": 0}

    # ---- binary plumbing ----
    def _pad(self):
        while len(self.bin) % 4:
            self.bin.append(0)

    def _add_view(self, blob, name=None):
        self._pad()
        off = len(self.bin)
        self.bin.extend(blob)
        self.json["bufferViews"].append(
            {"buffer": 0, "byteOffset": off, "byteLength": len(blob)})
        if name:
            self.json["bufferViews"][-1]["name"] = name
        return len(self.json["bufferViews"]) - 1

    def _accessor(self, arr, ctype, atype, count, minv=None, maxv=None, name=None):
        arr = np.ascontiguousarray(arr)
        view = self._add_view(arr.tobytes())
        acc = {"bufferView": view, "componentType": ctype, "count": count, "type": atype}
        if minv is not None:
            acc["min"] = [float(x) for x in minv]
            acc["max"] = [float(x) for x in maxv]
        if name:
            acc["name"] = name
        self.json["accessors"].append(acc)
        return len(self.json["accessors"]) - 1

    def add_positions(self, positions):
        p = np.asarray(positions, dtype="<f4")
        if p.ndim != 2 or p.shape[1] != 3 or p.shape[0] == 0:
            raise ValueError("bad position array")
        return self._accessor(p, 5126, "VEC3", p.shape[0],
                              p.min(axis=0).tolist(), p.max(axis=0).tolist())

    def add_normals(self, normals):
        n = np.asarray(normals, dtype="<f4")
        m = np.linalg.norm(n.astype(np.float64), axis=1)
        if np.any(m < 1e-6):
            raise ValueError("zero-length normal in accessor")
        return self._accessor(n, 5126, "VEC3", n.shape[0])

    def add_uvs(self, uvs):
        u = np.asarray(uvs, dtype="<f4")
        return self._accessor(u, 5126, "VEC2", u.shape[0])

    def add_indices(self, indices):
        # v48 RIP-4 (D3-1): the overflow check must run BEFORE the <u2
        # cast — after it every element is <= 65535 by TYPE (the guard was
        # unreachable), and a >= 65536 input either raised OverflowError at
        # the cast (guard bypassed) or silently wrapped mod 65536 (65537 -> 1).
        i_raw = np.asarray(indices)
        if i_raw.size and int(i_raw.max(initial=0)) > 65535:
            raise ValueError("index overflow for UNSIGNED_SHORT")
        i = np.asarray(indices, dtype="<u2")
        return self._accessor(i, 5123, "SCALAR", i.shape[0])

    def add_image(self, png_bytes, name):
        h = hashlib.sha1(png_bytes).hexdigest()
        if h in self._image_hashes:
            return self._image_hashes[h]
        view = self._add_view(png_bytes, name)
        self.json["images"].append({"bufferView": view, "mimeType": "image/png",
                                    "name": name})
        idx = len(self.json["images"]) - 1
        self._image_hashes[h] = idx
        return idx

    def add_texture(self, image_idx, nearest=False):
        # v46-2: NEAREST (9728) optional — the engine samples textures
        # texel-1:1 (no filtering); the default LINEAR stays for room sheets
        # (the established corpus look), but the 32x32 DWAVE live tile MUST
        # be nearest or stock bilinear viewers smear the dapple.
        filt = 9728 if nearest else 9729
        self.json["samplers"].append({"magFilter": filt, "minFilter": filt,
                                      "wrapS": 10497, "wrapT": 10497})
        sidx = len(self.json["samplers"]) - 1
        self.json["textures"].append({"sampler": sidx, "source": image_idx})
        return len(self.json["textures"]) - 1

    def add_material(self, key, name, tex_idx=None, has_alpha=False,
                     base_color=(0.5, 0.5, 0.5, 1.0), double_sided=False,
                     alpha_mode=None, alpha_cutoff=None, extras=None,
                     tex_base_color=None):
        if key in self._material_keys:
            return self._material_keys[key]
        mat = {"name": name,
               "pbrMetallicRoughness": {"metallicFactor": 0.0, "roughnessFactor": 1.0},
               "extensions": {"KHR_materials_unlit": {}}}
        if tex_idx is not None:
            mat["pbrMetallicRoughness"]["baseColorTexture"] = {"index": tex_idx}
            if tex_base_color is not None:
                # v46-2: the glTF-native carrier of the ENGINE's flat-color
                # modulate (e.g. the water floor's 0x2E383838 -> 56/128) —
                # multiplies the sampled texel in stock viewers WITHOUT
                # touching the extras contract or the texture image itself.
                # (The PoC consumes baseColorFactor only for UNEXTURED
                # materials — sh1_sh1x_ot.c:292-317 — so its engine-exact water
                # path is unaffected; no double-modulation.)
                mat["pbrMetallicRoughness"]["baseColorFactor"] = \
                    list(tex_base_color)
        else:
            mat["pbrMetallicRoughness"]["baseColorFactor"] = list(base_color)
        if alpha_mode:
            mat["alphaMode"] = alpha_mode
        elif has_alpha:
            mat["alphaMode"] = "BLEND"
        if alpha_cutoff is not None:
            mat["alphaCutoff"] = alpha_cutoff
        if double_sided:
            mat["doubleSided"] = True
        if extras is not None:
            mat["extras"] = extras
        self.json["materials"].append(mat)
        self.extensions_used.add("KHR_materials_unlit")
        idx = len(self.json["materials"]) - 1
        self._material_keys[key] = idx
        return idx

    def add_mesh(self, name, primitives):
        self.json["meshes"].append({"name": name, "primitives": primitives})
        self.stats["meshes"] += 1
        self.stats["primitives"] += len(primitives)
        return len(self.json["meshes"]) - 1

    def add_node(self, name, mesh_idx=None, children=None, root=True,
                 extras=None):
        node = {"name": name}
        if mesh_idx is not None:
            node["mesh"] = mesh_idx
        if children:
            node["children"] = list(children)
        if extras:
            # glTF 2.0 core "extras": application-specific data. We emit the
            # engine's per-model ORDERING-TABLE SECTION BASE (func_80057090 ->
            # func_800571D0 applied to the PLM s_ModelHeader field_B_1) so a
            # GLTF-native consumer can reproduce the engine's 6-band OT
            # layer architecture for ANY room without a hardcoded per-room
            # model-name table (the THRF9FD-only IPD_MODEL_LAYERS survey in
            # fog_poc.c misses every other room's models and flattens them
            # all to the default base 2 - the poster flicker on HP0003).
            # Attached to BOTH the per-instance parent node and each _mN
            # mesh child: a consumer walking nodes reads it exactly where it
            # computes the draw item's OT base. Billboard nodes carry
            # ot_base 0 (Gfx_BillboardDraw adds at org[z>>otShift] with NO
            # section base).
            node["extras"] = extras
        self.json["nodes"].append(node)
        idx = len(self.json["nodes"]) - 1
        if root:
            self.json["scenes"][0]["nodes"].append(idx)
        return idx

    def write_glb(self, path):
        self.json["extensionsUsed"] = sorted(self.extensions_used)
        self._pad()                       # pad BIN first, then record exact length
        # v43 (RIP-3-3): an empty-BIN GLB (e.g. a zero-mesh room: no
        # bufferViews) must NOT emit buffer 0 — glTF 2.0 requires
        # buffer.byteLength >= 1 and the GLB container binds buffer 0 to
        # the BIN chunk, which is absent when self.bin is empty.
        if self.bin:
            self.json["buffers"].append({"byteLength": len(self.bin)})
        js = json.dumps(self.json, separators=(",", ":"), ensure_ascii=False)
        jb = js.encode("utf-8")
        padj = (4 - len(jb) % 4) % 4
        jb += b" " * padj
        self._pad()
        total = 12 + 8 + len(jb) + (8 + len(self.bin) if self.bin else 0)
        out = struct.pack("<III", GLTF_MAGIC, 2, total)
        out += struct.pack("<II", len(jb), CHUNK_JSON) + jb
        if self.bin:
            out += struct.pack("<II", len(self.bin), CHUNK_BIN) + bytes(self.bin)
        with open(path, "wb") as f:
            f.write(out)
        return total


# ---------------------------------------------------------------------------
# room export: geometry construction
# ---------------------------------------------------------------------------
def transform_instance(inst, room):
    """Return (R 3x3 float, t 3-vector float, map offset) for an instance."""
    R = np.array(inst.rt, dtype=np.float64).reshape(3, 3) / 4096.0
    t = np.array(inst.t, dtype=np.float64)
    m = np.array([MAP_CELL * room.x_pos, 0.0, MAP_CELL * room.y_pos],
                 dtype=np.float64)
    return R, t, m


# =====================================================================
# v12/v13: OT LAYER SEPARATION — the pass REMOVED in v14 (see the v14
# note in export_room).  The z-offset recession pass (winners keep
# offset 0, losers recede 1-3 PS1 units along the winner normal)
# mutated authored geometry and left visible seams at room corners;
# v14 ships geometry at AUTHORED positions and the engine-exact painter
# consumer (fog_poc.c) reproduces the OT composite from the SH1X
# extras (ot_base + add order).  The pass's geometry helpers that the
# OUTPUT VALIDATOR still uses for its informational coincident-pair
# census survive below: _layer_hull2 / _layer_clip_area /
# _layer_plane_basis.  The v12/v13 constants (LAYER_EPS* etc.) died
# with the pass and were removed with it.
# =====================================================================


def _layer_hull2(pts):
    """Convex hull of 2D points (monotone chain)."""
    pts = sorted(set((float(p[0]), float(p[1])) for p in pts))
    if len(pts) < 3:
        return pts
    def cr(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo = []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    up = []
    for p in reversed(pts):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def _layer_clip_area(ha, hb, want_poly=False):
    """Area of the intersection of two convex polygons (Sutherland-
    Hodgman).  No shapely dependency: exact, allocation-light."""
    if len(ha) < 3 or len(hb) < 3:
        return ([], 0.0) if want_poly else 0.0
    # orient the clip polygon's edge normals toward its interior:
    # for a CCW polygon (positive signed area) the interior lies LEFT of
    # every directed edge -> left normal (-dy, dx); CW polygons flip it.
    sarea = 0.0
    for i in range(len(hb)):
        x1, y1 = hb[i]
        x2, y2 = hb[(i + 1) % len(hb)]
        sarea += x1 * y2 - x2 * y1
    sgn = 1.0 if sarea >= 0.0 else -1.0
    poly = list(ha)
    for k in range(len(hb)):
        if len(poly) < 3:
            return ([], 0.0) if want_poly else 0.0
        ax, ay = hb[k]
        bx, by = hb[(k + 1) % len(hb)]
        nx, ny = -sgn * (by - ay), sgn * (bx - ax)
        out, inside = [], []
        for px, py in poly:
            d = nx * (px - ax) + ny * (py - ay)
            (inside if d >= 0 else out).append((px, py, d))
        if not inside:
            return ([], 0.0) if want_poly else 0.0
        if not out:
            continue
        res = []
        for i in range(len(poly)):
            px, py = poly[i]
            d = nx * (px - ax) + ny * (py - ay)
            qx, qy = poly[(i + 1) % len(poly)]
            dq = nx * (qx - ax) + ny * (qy - ay)
            if d >= 0:
                res.append((px, py))
            if (d >= 0) != (dq >= 0):
                t = d / (d - dq)
                res.append((px + t * (qx - px), py + t * (qy - py)))
        poly = res
    if len(poly) < 3:
        return ([], 0.0) if want_poly else 0.0
    area = 0.0
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        area += x1 * y2 - x2 * y1
    if want_poly:
        return poly, abs(area) * 0.5
    return abs(area) * 0.5


def _layer_plane_basis(n):
    tmp = [abs(float(n[0])), abs(float(n[1])), abs(float(n[2]))]
    axis = tmp.index(min(tmp))
    e1 = np.array([0.0 if t == axis else 1.0 for t in range(3)])
    e1 = e1 - n * float(np.dot(e1, n))
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(n, e1)
    return e1, e2


def build_instance_meshes(room, inst, lib, resolver, builder, report,
                          layer_offsets=None, inst_key=None,
                          out_mesh_pack_offsets=None):
    """Convert one object instance into glTF meshes (one per PLM mesh).

    out_mesh_pack_offsets (optional dict) receives, per PLM mesh index mi,
    the FLAT per-quad offset list in consumer walk order ([x,y,z] or None
    per reconstructed quad) — the engine-exact consumer subtracts these
    from the bucket depth (see extras.layer_offsets)."""
    obj = lib.objects.get(inst.lookup_name)
    if obj is None:
        report["problems"].append(
            f"object {inst.obj_name!r} ({inst.effective_source}) not found in "
            f"{lib.source_name} - instance skipped")
        return []
    R, t, m = transform_instance(inst, room)
    mesh_indices = []
    for mi, mesh in enumerate(obj.meshes):
        prim_groups = {}     # material key -> {pos:[], nrm:[], uv:[], idx:[], qoff:[]}
        corner_cache = {}    # per material key: (pos,nrm,uv) tuple -> vertex index
        for pack_pi, pack in enumerate(mesh.packs):
            # ---- v12: this pack's OT-layer separation offset (if any) ----
            layer_off = None
            if layer_offsets is not None:
                layer_off = layer_offsets.get((inst_key, mi, pack_pi))
            # ---- material key ----
            if pack.tex_num == 0x7F:
                mat_key = ("NOTEX",)
                tex_w = tex_h = None
            elif pack.tex_num >= len(lib.tex_names):
                report["problems"].append(
                    f"{inst.obj_name} mesh{mi}: tex_num {pack.tex_num} >= "
                    f"{len(lib.tex_names)} - treated as untextured")
                mat_key = ("NOTEX",)
                tex_w = tex_h = None
            else:
                tex_name = lib.tex_names[pack.tex_num]
                # v46-2 (S24/V47 water audit — the field_B_4==2 class): the
                # engine dispatches field_B_4 2 to func_80059D50(2) ->
                # func_80059E34 case 2 (bodyprog_80056D8C.c:1469-1471):
                # packedColor 0x2E808080 — SEMI ALWAYS ON (the pack's own
                # stp bit is NOT consulted on this path; the standard
                # 0x3E/0x34 selection of func_8005AC50 never runs), flat
                # (128,128,128) = UNITY modulate, tpage = own bits 0..4 |
                # 0x20 (4bpp CLUT, ABR-1 ADDITIVE, page Y=0), z-sorted OT
                # bucket.  The per-texel blend gate is the CLUT-entry STP
                # bit (swanstation gpu_sw_backend.cpp:139-156 —
                # `color.bits & 0x8000u` after the modulate) — exactly the
                # _STP texture variant's alpha.  So the class export = the
                # stp=1 decode + the waterAdd extras + BLEND, even for
                # packs whose own stp bit is 0 (the engine draws them semi
                # regardless).  Corpus: APU0002 DRL2_ILI, RSU01FF FLOOR4_I,
                # SC00FF G_HIDE_I/R_HIDE_I, SPU0401 REF_NEAR.
                water_add_class = (obj.flag_b4 == 2)
                stp_eff = 1 if water_add_class else pack.stp
                mat_key = ("TEXA", tex_name, pack.cba, stp_eff) \
                    if water_add_class else \
                    ("TEX", tex_name, pack.cba, pack.stp)
                tex_w = tex_h = None
                # v45: the waterLive packs' UVs are live-tile page-texel
                # coords (the note at the tex_w assignment below); flips
                # True only for the field_B_4 in {1,3} objects' DWAVE packs.
                water_tile_uv = False
                tim = report["tim_cache"].get(tex_name, False)
                if tim is False:
                    # directory-tree discovery + evidence-ranked resolution:
                    # every decision, duplicate location and problem is logged
                    # in the per-room report and the global resolution log
                    tim = resolver.load_tim(tex_name, room.name, report)
                    report["tim_cache"][tex_name] = tim
                if tim is not None:
                    report["tex_referenced"].add(tex_name)
                    try:
                        pal, pal_y = tim.palette(pack.cba)
                        variant = tim.decode(pal, stp_eff)
                        report["tex_variants"].setdefault(
                            (tex_name, pal_y, stp_eff), variant)
                        if water_add_class:
                            report["water_add_class_packs"] = \
                                report.get("water_add_class_packs", 0) + 1
                    except Exception as e:
                        report["problems"].append(
                            f"{inst.obj_name} mesh{mi}: texture {tex_name}: {e}")
                        mat_key = ("MISSING", tex_name)
                    else:
                        tex_w, tex_h = tim.width, tim.height
                        report["tex_ok"].add(tex_name)
                        # v45 (S22 water-texture audit): the DWAVE packs of
                        # water-floor models (the object's field_B_4 in
                        # {1,3} -> the func_80059E34 draw path with its
                        # forced 15-bit tpage) sample the 32x32 LIVE TILE at
                        # the tpage base (832,0): the prim UVs are page-texel
                        # coords (u 0..31 = the tile's halfword columns, v
                        # 224..255 = the tile's rows).  Normalizing them
                        # against the DR_WAVE sheet (128x64) produced
                        # v 3.5..3.98 — OUT of glTF range, the broken water
                        # textures of every shipped GLB since v33.  The UVs
                        # are now TILE-relative: (u/32, (v-224)/32).
                        if tex_name == "DWAVE" and obj.flag_b4 in (1, 3):
                            water_tile_uv = True
                            report["water_uv_tile_normalized"] = \
                                report.get("water_uv_tile_normalized", 0) + 1
                else:
                    report["tex_missing"].add(tex_name)
                    mat_key = ("MISSING", tex_name)
            # ---- triangles of this pack ----
            # glTF winding is the REVERSE of the stored order (see module docstring):
            # PS1 front = winding left-hand side = void/player side.
            # Each corner keeps its ORIGINAL index so UV (pack.uv) and normal slot
            # (pack.normal_slots) stay bound to the correct vertex.
            f0, f1, f2, f3 = pack.faces
            # ---- v11 EMISSION CONTRACT (see module docstring) ---------------
            # The PS1 GT4 draws this pack as (v0,v1,v2)+(v1,v3,v2) — corners
            # in Z order, the shared edge v1-v2 the diagonal.  The glTF export
            # REVERSES the winding (glTF CCW front = the void side) but MUST
            # keep the pair reconstructable as ONE quad by the consumer's
            # pattern (fog_poc.c: idx[k+3]==idx[k+1] && idx[k+5]==idx[k+2]):
            #   tri1 = (v0, v2, v1)   — a cyclic rotation of the reversed
            #                            (v2,v1,v0): same CCW orientation,
            #                            idx[k+1]=v2, idx[k+2]=v1
            #   tri2 = (v2, v3, v1)   — the reversed second half, with
            #                            idx[k+3]=v2==idx[k+1] and
            #                            idx[k+5]=v1==idx[k+2]: PATTERN MATCH
            # The consumer then reconstructs vi=(v0,v2,v1,v3) — a permutation
            # of the four corners — and applies the ENGINE's per-quad OT
            # semantics (bucket = MAX of the four vertex depths, per-quad far
            # cull, dual-nclip cull).  v10's (v2,v1,v0)+(v2,v3,v1) could never
            # match the pattern (measured: 0.2% coverage) — the root cause of
            # the flat-surface flickering (per-triangle buckets + a per-
            # triangle cull with an undefined 4th vertex).
            # Degenerate packs (f3==0xFF or f3==f2): the second triangle is
            # STILL EMITTED with v3:=v2 — zero area, rasterizing to nothing
            # exactly like the GT4 on real hardware, keeping the pack a
            # reconstructable quad (the engine's second nclip is 0 for these
            # and the consumer's reconstructed cull reproduces exactly that).
            # f3==f1/f0 (never observed in any provided file): emitted with
            # the STORED index — the engine draws those as (v1,v3,v2) with
            # the repeated corner too; reported loudly below.
            tri_pack_drop = False
            if max(f0, f1, f2) >= len(mesh.verts):
                report["repairs"].append(
                    f"{inst.obj_name} mesh{mi}: face indices {pack.faces} exceed "
                    f"vert_num {len(mesh.verts)} - pack dropped")
                continue
            v3 = f2 if f3 == 0xFF else f3     # 0xFF marks a triangle (v3:=v2)
            if f3 == 0xFF or f3 == f2:
                report["repairs_degenerate_quads"] += 1
            elif f3 == f1 or f3 == f0:
                report["repairs"].append(
                    f"{inst.obj_name} mesh{mi}: quad faces {pack.faces} repeat "
                    f"corner {'f1' if f3 == f1 else 'f0'} in f3 (never observed "
                    f"in provided data) - emitted with the stored index, "
                    f"engine-verbatim (the GT4 draws it as-is)")
            if v3 >= len(mesh.verts):
                report["repairs"].append(
                    f"{inst.obj_name} mesh{mi}: quad 2nd tri indices OOB - dropped")
                tri_pack_drop = True
            tris = [
                [(f0, 0, 0), (f2, 2, 2), (f1, 1, 1)],        # tri1 (CCW)
            ]
            if not tri_pack_drop:
                tris.append([(f2, 2, 2), (v3, 3, 3), (f1, 1, 1)])  # tri2
            for t_i, tri in enumerate(tris):
                corner_data = []
                bad_normal = False
                for vi, ui, si in tri:
                    if vi >= len(mesh.verts):
                        bad_normal = True
                        break
                    slot = pack.normal_slots[si]
                    if slot >= len(mesh.slot_normal):
                        report["repairs"].append(
                            f"{inst.obj_name} mesh{mi}: normal slot {slot} >= "
                            f"{len(mesh.slot_normal)} - pack dropped")
                        bad_normal = True
                        break
                    g = mesh.slot_normal[slot]
                    n = mesh.normals_a[g]
                    lp = mesh.verts[vi]
                    # world transform (exact in float64), then glTF axis flip;
                    # normals are NEGATED (source normals point into the solid,
                    # PS1 renders the void side - see module docstring)
                    wp = R.dot(np.array(lp, dtype=np.float64)) + t + m
                    gp = np.array([wp[0], -wp[1], -wp[2]]) * SCALE
                    if layer_off is not None:
                        # v12 OT layer separation: recede this losing layer
                        # along the winning plane's normal (winners keep 0);
                        # the corner cache key uses the offset position, so
                        # offset and unoffset corners never share a vertex
                        gp = gp + layer_off
                    wn = -R.dot(np.array(n[:3], dtype=np.float64))
                    gn = np.array([wn[0], -wn[1], -wn[2]])
                    nl = np.linalg.norm(gn)
                    if nl < 1e-9:
                        # documented fallback: zero stored normal -> flat face normal
                        # (computed from the REVERSED winding so it faces the void)
                        report["repairs_zero_normals"] += 1
                        a, b, c = (np.array(mesh.verts[tri[0][0]], dtype=np.float64),
                                   np.array(mesh.verts[tri[1][0]], dtype=np.float64),
                                   np.array(mesh.verts[tri[2][0]], dtype=np.float64))
                        fn = R.dot(np.cross(b - a, c - a))
                        gn = np.array([fn[0], -fn[1], -fn[2]])
                        nl = np.linalg.norm(gn)
                        if nl < 1e-9:
                            bad_normal = True
                            break
                    gn = gn / nl
                    if tex_w:
                        uu, vv = pack.uv[ui]
                        if water_tile_uv:
                            # v45: the MIZ water-floor prims' UVs are the
                            # 15-bit page-texel coords on the 32x32 live
                            # tile (u 0..31, v 224..255) — normalized
                            # tile-relative (see the pack-loop note)
                            guv = (uu / 32.0, (vv - 224.0) / 32.0)
                        else:
                            guv = (uu / tex_w, vv / tex_h)
                    else:
                        guv = (0.0, 0.0)
                    corner_data.append((tuple(gp), tuple(gn), guv))
                if bad_normal or len(corner_data) != 3:
                    continue
                gk = mat_key
                grp = prim_groups.setdefault(gk, {"pos": [], "nrm": [], "uv": [],
                                                  "idx": [], "cache": {},
                                                  "qoff": []})
                cache = grp["cache"]
                ids = []
                for cd in corner_data:
                    key = (cd[0], cd[1], cd[2])
                    if key in cache:
                        ids.append(cache[key])
                    else:
                        grp["pos"].append(cd[0])
                        grp["nrm"].append(cd[1])
                        grp["uv"].append(cd[2])
                        cache[key] = len(grp["pos"]) - 1
                        ids.append(cache[key])
                grp["idx"].extend(ids)
                if t_i == 0:
                    # one entry per PACK (= one reconstructed quad of 6
                    # indices) — the consumer reads it at quad granularity
                    if layer_off is not None:
                        grp["qoff"].append([float(layer_off[0]),
                                            float(layer_off[1]),
                                            float(layer_off[2])])
                    else:
                        grp["qoff"].append(None)
        # ---- emit primitives ----
        prims = []
        for gk, grp in prim_groups.items():
            if not grp["idx"]:
                continue
            mat_idx = _material_for(builder, gk, report)
            prims.append({
                "attributes": {
                    "POSITION": builder.add_positions(grp["pos"]),
                    "NORMAL": builder.add_normals(grp["nrm"]),
                    "TEXCOORD_0": builder.add_uvs(grp["uv"]),
                },
                "indices": builder.add_indices(grp["idx"]),
                "material": mat_idx,
                "mode": 4,
            })
        if not prims:
            continue
        mesh_idx = builder.add_mesh(f"{inst.obj_name}_{mi}", prims)
        mesh_indices.append(mesh_idx)
        # flat per-quad offset list in CONSUMER WALK ORDER (prim order,
        # quad order within prim) — 2 entries per pack (its 2 triangles
        # reconstruct as 1 quad); nulls for unoffset packs
        qflat = []
        for gk2, grp2 in prim_groups.items():
            qflat.extend(grp2["qoff"])
        if any(o is not None for o in qflat):
            out_mesh_pack_offsets[len(mesh_indices) - 1] = qflat
    return mesh_indices


# Neutral placeholder color for untextured polys (packs with tex_num=0x7F).
# The in-game color of these polygons is supplied by the game engine at runtime
# (the IPD pack stores no color: the u/v/cba fields are ZERO for all 161
# untextured packs across the provided corpus, and no lighting data exists in
# the IPD).  This value is a documented neutral, NOT a claim about the game's
# appearance; override it with --untextured-color when the target look is known
# (e.g. dark foliage greens for THR outdoor rooms).
UNTEXTURED_COLOR = (0.5, 0.5, 0.5)


def _material_for(builder, gk, report):
    """Create/find the glTF material for a primitive group key."""
    if gk[0] == "NOTEX":
        name = "UNTEXTURED_GOURAUD"
        key = ("NOTEX",)
        if UNTEXTURED_COLOR != (0.5, 0.5, 0.5):
            # only annotate the name when overridden, so default runs keep
            # the exact material name audited in previous validation runs
            name = "UNTEXTURED_GOURAUD_" + "".join(
                f"{int(round(c * 255)):02X}" for c in UNTEXTURED_COLOR)
            key = ("NOTEX", name)
        return builder.add_material(key, name, tex_idx=None,
                                    base_color=(*UNTEXTURED_COLOR, 1.0))
    if gk[0] == "MISSING":
        name = f"MISSING_TEX_{gk[1]}"
        report["missing_material_faces"] = report.get("missing_material_faces", 0) + 1
        return builder.add_material(("MISSING", gk[1]), name, tex_idx=None,
                                    base_color=(0.5, 0.45, 0.45, 1.0))
    _tag, tex_name, cba, stp = gk
    pal_y = (cba & 0x7FC0) >> 6
    key = ("TEXA" if _tag == "TEXA" else "TEX", tex_name, pal_y, stp)
    # texture/sampler entries are created ONLY when a new material is created:
    # previously every primitive group added a texture even when the material
    # already existed, leaving orphaned glTF texture objects (47 textures for
    # 10 materials in APU0002).  Renders are unchanged; the JSON is lean.
    if key in builder._material_keys:
        return builder._material_keys[key]
    variant = report["tex_variants"][(tex_name, pal_y, stp)]
    has_alpha = bool((variant[..., 3] < 255).any())
    if not HAS_PIL:
        raise RuntimeError("Pillow required for texture embedding")
    # v45 (S22 water-texture audit): the DWAVE material's texture is the
    # 32x32 LIVE TILE (the ctr=0 composite of func_8008E5B4's two quads),
    # NOT the 128x64 DR_WAVE sheet — the engine redirects every DWAVE
    # material to the live tile (func_8008E4EC) and the MIZ floor prims
    # sample the tile directly as 15-bit RGB555 (func_80059E34(1)).  The
    # sheet itself rides the SH1X.envEffects.waterRefract payload
    # (srcNibbles + clut rows) so consumers regenerate the ANIMATED tile
    # from the GLB alone.  The static PNG view = the first-frame tile: a
    # naive viewer shows approximately the right water; the waterLive
    # extras below carries the exact engine contract.
    if _tag == "TEX" and tex_name == "DWAVE":
        tile_png = report.get("water_tile_png")
        if tile_png is None:
            tim = report.get("tim_cache", {}).get("DWAVE")
            if tim is None or tim is False:
                report.setdefault("problems", []).append(
                    "DWAVE material: DR_WAVE.TIM not in the tim cache — "
                    "the live-tile texture CANNOT be built")
                tile = variant[:32, :32] if variant.shape[0] >= 32 and \
                    variant.shape[1] >= 32 else variant
            else:
                tile, _rows = _dr_wave_live_tile(tim)
                if tile is None:
                    report.setdefault("problems", []).append(
                        "DWAVE material: DR_WAVE.TIM is not the 128x64 "
                        "2-row sheet — the live tile fell back to the "
                        "sheet decode")
                    tile = variant
            img = Image.fromarray(tile)
            import io as _io
            buf = _io.BytesIO()
            img.save(buf, format="PNG", optimize=False)
            tile_png = buf.getvalue()
            report["water_tile_png"] = tile_png
        png = tile_png
        iname = "DWAVE_TILE0"
        img_idx = builder.add_image(png, iname)
        # v46-2: NEAREST sampler + baseColorFactor 56/128 — the two glTF-
        # native carriers of the engine's water-floor look (texel-1:1
        # sampling + the 0x2E383838 flat modulate) so STOCK viewers show
        # the dark dapple (the actual subtract-term brightness), not a
        # bright gray plane.  The PNG stays the documented ctr=0 composite;
        # the extras contract is untouched; the PoC/camtrack/wallpaper
        # consumers render from the extras (fog_poc.c ignores
        # baseColorFactor for textured materials).
        tex_idx = builder.add_texture(img_idx, nearest=True)
        mname = f"{tex_name}_pal{pal_y}" + ("_STP" if stp else "")
        extras = {"SH1X": {
            "waterLive": True,
            "tileImage": "DWAVE_TILE0",
            "tile": {
                "content": "the ctr=0 composite of func_8008E5B4's two "
                           "32x32 quads (the live tile's first frame); the "
                           "engine rewrites the tile every frame the light "
                           "stands inside a water zone",
                "regen": "SH1X.envEffects.waterRefract (srcNibbles + clut "
                         "+ liveTile layers) regenerates the animated tile",
            },
            "floor": {
                "draw": "func_80059E34 arg0==1 (the field_B_4==1 models; "
                        "bodyprog_80056D8C.c:1435-1560 via "
                        "func_80059D50); the FIXED otBucket 640 below is "
                        "the arg0==1 branch ONLY — arg0==3 z-buckets at "
                        "tag[maxSZ>>(otShift+2)] with the same 0x140 "
                        "tpage/color (:1552-1559)",
                "tpage": "(prim->u1 & 0x1FFFFF) | (0x140<<16) — 0x14D for "
                         "the MIZ prims (their own bits 0..4 = 13)",
                "mode": "15-bit DIRECT color (tpage bits 7-8 = 2)",
                "abr": "B-F SUBTRACTIVE (tpage bits 5-6 = 2; "
                       "bg - flat-modulated tile texel, clamped 0)",
                "flatColor": [56, 56, 56],
                "otBucket": 640,
                "fogVeil": "none — the func_80059E34 packet replaces "
                           "Gfx_MeshDraw's STP-branch veil draw",
                "farCull": "g_WorldEnvRenderWork.isFogEnabled ? MIN(Q8"
                           "(7.61) << (otShift+2), fog.farDistance) : "
                           "Q8(7.61) << (otShift+2) "
                           "(bodyprog_80056D8C.c:1475-1476 — the MIN is "
                           "fog-gated, not unconditional)",
                "uvUnits": "engine prims: page-texel u 0..31 / v 224..255 "
                           "(the 32x32 live tile at VRAM (832,224) = "
                           "D_800AFDA4, lens_flare.c:536 — page-texel "
                           "v 224..255 on the 0x14D tpage whose base is "
                           "(832,0), the DR_WAVE sheet); "
                           "glTF TEXCOORD_0 = (u/32, (v-224)/32) — "
                           "tile-relative, IN range",
            },
            "src": "func_8008E4EC lens_flare.c:497-502 + "
                   "WorldMap_ChunkPropertiesSet map.c:1181 (the DWAVE "
                   "material redirect to tpage 13) + func_80059E34 "
                   "bodyprog_80056D8C.c:1435-1560 (the floor draw)",
        }}
        return builder.add_material(key, mname, tex_idx=tex_idx,
                                    has_alpha=has_alpha, extras=extras,
                                    tex_base_color=(0.4375, 0.4375, 0.4375, 1.0))
    # ---- v46-2 (S24/V47): the field_B_4==2 additive-water class --------
    # (func_80059E34 case 2 — the same draw family as the subtractive water
    # floor, but ADDITIVE: packedColor 0x2E808080 semi-always, flat UNITY,
    # 4bpp CLUT tpage own|0x20, z-sorted bucket.)
    if _tag == "TEXA":
        img = Image.fromarray(variant)
        import io as _io
        buf = _io.BytesIO()
        img.save(buf, format="PNG", optimize=False)
        png = buf.getvalue()
        iname = f"{tex_name}_pal{pal_y}" + ("_stp" if stp else "") + "_WADD"
        img_idx = builder.add_image(png, iname)
        tex_idx = builder.add_texture(img_idx)
        mname = iname
        extras = {"SH1X": {
            "waterAdd": True,
            "floor": {
                "draw": "func_80059E34 arg0==2 (the field_B_4==2 models; "
                        "bodyprog_80056D8C.c:1435-1560 via func_80059D50 "
                        "dispatched by func_80057090:136-164); the z-sorted "
                        "otBucket below is the arg0==2/3 shared branch — "
                        "NOT the arg0==1 fixed 640 (:1552-1559)",
                "tpage": "(prim->u1 & 0x1FFFFF) | (0x20<<16) — the pack's "
                         "own bits 0..4 (its 4bpp page X) with bit 5 set "
                         "(bodyprog_80056D8C.c:1546, var_a2=0x20 for "
                         "arg0==2)",
                "mode": "4-bit CLUT (tpage bits 7-8 = 0), page Y = 0",
                "abr": "B+F ADDITIVE saturating (tpage bits 5-6 = 1; "
                       "swanstation BackgroundPlusForeground "
                       "gpu_sw_backend.cpp:171-178); the pack's own stp "
                       "bit is NOT consulted — 0x2E semi is unconditional "
                       "(:1469-1471); the per-texel blend gate is the CLUT "
                       "entry's STP bit 15 (gpu_sw_backend.cpp:139-156), "
                       "which the _STP texture alpha marks exactly",
                "flatColor": [128, 128, 128],
                "otBucket": "z-sorted: tag[MAX vertex SZ >> (otShift+2)] "
                            "(bodyprog_80056D8C.c:1552-1559)",
                "fogVeil": "none — the func_80059E34 packet replaces "
                           "Gfx_MeshDraw's STP-branch veil draw",
                "farCull": "same as the water family: "
                           "isFogEnabled ? MIN(Q8(7.61) << (otShift+2), "
                           "fog.farDistance) : Q8(7.61) << (otShift+2) "
                           "(bodyprog_80056D8C.c:1475-1476)",
                "uvUnits": "engine prims: page-texel coords on the pack's "
                           "own 4bpp page (in-sheet u,v); glTF TEXCOORD_0 = "
                           "(u/tim_w, v/tim_h) — the STANDARD normalization "
                           "(NOT tile-relative)",
            },
            "src": "func_80057090 bodyprog_80056D8C.c:136-164 (the "
                   "field_B_4 dispatch) + func_80059E34 :1457-1566 (case "
                   "2: :1469-1471) + swanstation gpu_sw_backend.cpp:171-178 "
                   "(BackgroundPlusForeground)",
        }}
        return builder.add_material(key, mname, tex_idx=tex_idx,
                                    has_alpha=has_alpha, extras=extras)
    img = Image.fromarray(variant)
    import io as _io
    buf = _io.BytesIO()
    img.save(buf, format="PNG", optimize=False)
    png = buf.getvalue()
    iname = f"{tex_name}_pal{pal_y}" + ("_stp" if stp else "")
    img_idx = builder.add_image(png, iname)
    tex_idx = builder.add_texture(img_idx)
    mname = f"{tex_name}_pal{pal_y}" + ("_STP" if stp else "")
    # W103 (the CLUT/4-8bpp/TWIN pipeline item): the material ALSO carries
    # the RAW engine texture payload so the runtime mesh raster can decode
    # through the GPU's own texel pipeline instead of this pre-expanded
    # RGBA8 view. The RGBA8 image above stays the DEFAULT (stock glTF
    # viewers + every legacy consumer); the rawTex extras are ADDITIVE
    # JSON-only data (the BIN chunk — images + geometry buffers — is
    # untouched, the corpus byte-identity contract).
    extras = None
    rtim = report["tim_cache"].get(tex_name)
    if rtim is not None and rtim.bpp in (0, 1):
        try:
            pal_row, _py = rtim.palette(cba)
        except ValueError:
            pal_row = None
        if pal_row is not None:
            sheet = bytes(rtim.img_data[:rtim.img_w * 2 * rtim.img_h])
            extras = {"SH1X": {"rawTex": {
                "content": "the raw engine texture payload — the 4bpp/8bpp "
                           "sheet + the packet's own CLUT row + the GPU "
                           "texture window; the runtime raster decodes the "
                           "texel through the GPU's own pipeline (tpage-"
                           "local nibble/byte -> CLUT row + the TWIN mask) "
                           "instead of the pre-expanded RGBA8 view",
                "width": int(rtim.width), "height": int(rtim.height),
                "bpp": 4 if rtim.bpp == 0 else 8,
                "pixels": _b64(sheet),
                "pixelsNote": "the TIM img_data bytes verbatim (4bpp: 2 "
                              "texels/byte, LOW nibble = even u — the "
                              "TimFile layout; 8bpp: 1 texel/byte, low "
                              "byte = even texel; same encoding as "
                              "SH1X.waterTex/fireTex)",
                "clut": [int(c) & 0xFFFF for c in pal_row],
                "clutNote": "the pack cba's block row (the packet clut "
                            "word the engine writes verbatim — prim->u0 + "
                            "clutY<<16 with clutY=0 for room meshes, "
                            "func_8005AC50 :1926; the 16/256-entry FIXED "
                            "row the GPU looks up, swanstation "
                            "gpu_sw_backend.cpp:96/:111)",
                "cba": int(cba),
                "stp": bool(stp),
                "twin": {"andX": 255, "orX": 0, "andY": 255, "orY": 0,
                         "reg": 0},
                "twinNote": "the GPU texture-window register state the "
                            "mesh path runs with: the game NEVER queues a "
                            "DR_TWIN (no SetTexWindow call anywhere in the "
                            "decomp src — the register holds the power-on "
                            "default, gpu.cpp:121 SetTextureWindow(0) -> "
                            "mask_x=0 -> and_x=~0=0xFF, or_x=0 — the "
                            "IDENTITY on the u8 texel coordinate; the "
                            "runtime law is (u & andX) | orX, "
                            "swanstation gpu_sw_backend.cpp:87-88)",
                "src": "swanstation gpu_sw_backend.cpp:87-124 (the "
                       "Palette4Bit/Palette8Bit fetch + the window mask) "
                       "+ gpu.cpp:1480-1497 (SetTextureWindow) + the "
                       "decomp's mesh packet build (func_8005AC50 "
                       "bodyprog_80056D8C.c:1923-1931: the prim's own "
                       "cba/tpage words, no TWIN)",
            }}}
    return builder.add_material(key, mname, tex_idx=tex_idx,
                                has_alpha=has_alpha, extras=extras)


def _instance_marker_matrix(room, inst):
    """4x4 column-major node matrix for a MISSING_OBJECT marker node: the
    exact world transform the skipped instance WOULD have had (same mapping
    as real vertices: R*local + t + map-offset, then (x,-y,-z)*SCALE)."""
    R = np.array(inst.rt, dtype=np.float64).reshape(3, 3) / 4096.0
    t = np.array(inst.t, dtype=np.float64)
    m = np.array([MAP_CELL * room.x_pos, 0.0, MAP_CELL * room.y_pos],
                 dtype=np.float64)
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = t + m
    G = np.eye(4)
    G[0, 0], G[1, 1], G[2, 2] = SCALE, -SCALE, -SCALE
    out = G.dot(M)
    return [float(x) for x in out.flatten(order="F")]


def _role_assessment(instances):
    """Honest, transform-derived description of what a missing object's
    instances look like (placement pattern, height, spread).  No invented
    semantics - this characterizes the PLACEMENT, not the object."""
    if not instances:
        return "no instances"
    tys = [i.t[1] for i in instances]
    xs = [i.t[0] for i in instances]
    zs = [i.t[2] for i in instances]
    tilts = any(abs(i.rt[0] - 0x1000) > 0x10 or abs(i.rt[4] - 0x1000) > 0x10
                or abs(i.rt[8] - 0x1000) > 0x10 for i in instances)
    level = ("ground level (ty=0)" if all(t == 0 for t in tys)
             else f"ty range [{min(tys)},{max(tys)}]")
    return (f"{len(instances)} instances, {level}, "
            f"spread over x[{min(xs)},{max(xs)}] z[{min(zs)},{max(zs)}], "
            f"{'tilted' if tilts else 'upright'} rotations - consistent with "
            f"visually placed props, not collision-only markers")


def _b64(b):
    import base64 as _b64mod
    return _b64mod.b64encode(bytes(b)).decode("ascii")


# ---- v33 (S20): the room's ORIGINAL environment ------------------------
# WORLD_ENV_PRESETS[21] VERBATIM from src/bodyprog/sys/map_info.c:8-387
# (decomp, USA 1.1). The pair indices come from WorldEnv_MapPresetSet
# (effects.c:220-267) + D_800A9F80..A98 (effects.c:22-28) resolved per
# room from the map overlay headers (src/maps/mapN_sMM/header.c) via
# scripts/derive_room_env.py -> tools/room_env_table.json.
_WORLD_ENV_PRESETS = [
    {"idx": 0, "flags": [], "lightLevelMax": 255, "lightMode": "None",
     "spotLightIntensity": 0.0, "worldLightIntensity": 1.15,
     "worldTint": [1.0, 1.0, 1.0], "fogMode": "Off",
     "fogDistance": 100.0, "fogColor": [60, 60, 68],
     "snowColor": [64, 64, 64], "rainColor": [12, 12, 28]},
    {"idx": 1, "flags": [], "lightLevelMax": 255, "lightMode": "None",
     "spotLightIntensity": 0.0, "worldLightIntensity": 1.1,
     "worldTint": [0.95, 1.0, 1.08], "fogMode": "On",
     "fogDistance": 13.5, "fogColor": [108, 100, 116],
     "snowColor": [48, 48, 48], "rainColor": [14, 14, 30]},
    {"idx": 2, "flags": [], "lightLevelMax": 255, "lightMode": "Directional",
     "spotLightIntensity": 0.6, "worldLightIntensity": 0.6,
     "worldTint": [0.9, 1.0, 1.05], "fogMode": "On",
     "fogDistance": 14.0, "fogColor": [100, 92, 108],
     "snowColor": [48, 48, 48], "rainColor": [13, 13, 29]},
    {"idx": 3, "flags": ["FlashlightAllowed", "EnableBrightness", "EnableLensFlare"],
     "lightLevelMax": 255, "lightMode": "Spot",
     "spotLightIntensity": 1.3, "worldLightIntensity": 0.0,
     "worldTint": [0.95, 1.0, 1.08], "fogMode": "Off",
     "fogDistance": 40.0, "fogColor": [0, 0, 0],
     "snowColor": [48, 48, 48], "rainColor": [12, 12, 12]},
    {"idx": 4, "flags": ["FlashlightAllowed", "EnableBrightness", "EnableLensFlare"],
     "lightLevelMax": 255, "lightMode": "Spot",
     "spotLightIntensity": 0.7, "worldLightIntensity": 0.0,
     "worldTint": [0.9, 1.0, 1.05], "fogMode": "Off",
     "fogDistance": 40.0, "fogColor": [0, 0, 0],
     "snowColor": [48, 48, 48], "rainColor": [12, 12, 12]},
    {"idx": 5, "flags": ["FlashlightAllowed", "EnableBrightness", "EnableLensFlare"],
     "lightLevelMax": 255, "lightMode": "Spot",
     "spotLightIntensity": 1.3, "worldLightIntensity": 0.1,
     "worldTint": [0.95, 1.0, 1.08], "fogMode": "FollowLight",
     "fogDistance": 13.5, "fogColor": [68, 60, 76],
     "enableTintLightOverlap": True, "pointLightTint": [24, 16, 32],
     "worldTint2": [85, 75, 75],
     "snowColor": [32, 32, 40], "rainColor": [12, 12, 28]},
    {"idx": 6, "flags": ["Dark", "FlashlightAllowed", "EnableBrightness"],
     "lightLevelMax": 255, "lightMode": "None",
     "spotLightIntensity": 0.0, "worldLightIntensity": 0.44,
     "worldTint": [0.4, 0.7, 1.0], "fogMode": "On",
     "fogDistance": 14.0, "fogColor": [0, 0, 0],
     "snowColor": [16, 16, 24], "rainColor": [8, 8, 20]},
    {"idx": 7, "flags": ["Dark", "FlashlightAllowed", "EnableBrightness"],
     "lightLevelMax": 255, "lightMode": "None",
     "spotLightIntensity": 0.0, "worldLightIntensity": 0.44,
     "worldTint": [0.4, 0.7, 1.0], "fogMode": "On",
     "fogDistance": 9.29987, "fogColor": [0, 0, 0],
     "snowColor": [16, 16, 24], "rainColor": [8, 8, 20]},
    {"idx": 8, "flags": ["FlashlightAllowed", "EnableBrightness"],
     "lightLevelMax": 80, "lightMode": "Spot",
     "spotLightIntensity": 0.35, "worldLightIntensity": 0.4,
     "worldTint": [0.7, 0.8, 1.0], "fogMode": "On",
     "fogDistance": 40.0, "fogColor": [0, 0, 0],
     "snowColor": [64, 64, 64], "rainColor": [12, 12, 12]},
    {"idx": 9, "flags": ["FlashlightAllowed", "EnableBrightness"],
     "lightLevelMax": 255, "lightMode": "Spot",
     "spotLightIntensity": 1.8, "worldLightIntensity": 0.15,
     "worldTint": [1.0, 0.7, 0.6], "fogMode": "Off",
     "fogDistance": 40.0, "fogColor": [0, 0, 0],
     "snowColor": [64, 32, 16], "rainColor": [24, 12, 12]},
    {"idx": 10, "flags": ["FlashlightAllowed", "EnableBrightness", "UseLighter"],
     "lightLevelMax": 146, "lightMode": "Spot",
     "spotLightIntensity": 0.5, "worldLightIntensity": 0.0,
     "worldTint": [1.0, 0.8, 0.6], "fogMode": "Off",
     "fogDistance": 40.0, "fogColor": [0, 0, 0],
     "snowColor": [32, 24, 16], "rainColor": [18, 8, 8]},
    {"idx": 11, "flags": ["FlashlightAllowed", "EnableBrightness"],
     "lightLevelMax": 255, "lightMode": "Spot",
     "spotLightIntensity": 1.8, "worldLightIntensity": 0.15,
     "worldTint": [1.3, 0.4, 0.2], "fogMode": "Off",
     "fogDistance": 40.0, "fogColor": [0, 0, 0],
     "snowColor": [64, 32, 16], "rainColor": [24, 12, 12]},
    {"idx": 12, "flags": ["FlashlightAllowed", "EnableBrightness", "EnableLensFlare"],
     "lightLevelMax": 255, "lightMode": "Spot",
     "spotLightIntensity": 1.3, "worldLightIntensity": 0.1,
     "worldTint": [0.95, 1.0, 1.08], "fogMode": "Off",
     "fogDistance": 40.0, "fogColor": [0, 0, 0],
     "snowColor": [48, 48, 48], "rainColor": [12, 12, 12]},
    {"idx": 13, "flags": [], "lightLevelMax": 255, "lightMode": "None",
     "spotLightIntensity": 0.0, "worldLightIntensity": 0.78,
     "worldTint": [0.74, 0.85, 1.0], "fogMode": "On",
     "fogDistance": 13.5, "fogColor": [92, 84, 100],
     "snowColor": [16, 16, 24], "rainColor": [8, 8, 20]},
    {"idx": 14, "flags": ["FlashlightAllowed", "EnableBrightness", "EnableLensFlare"],
     "lightLevelMax": 56, "lightMode": "Spot",
     "spotLightIntensity": 0.7, "worldLightIntensity": 0.05,
     "worldTint": [1.1, 0.6, 0.65], "fogMode": "Off",
     "fogDistance": 40.0, "fogColor": [0, 0, 0],
     "snowColor": [48, 48, 48], "rainColor": [12, 12, 12]},
    {"idx": 15, "flags": ["FlashlightAllowed", "EnableBrightness"],
     "lightLevelMax": 196, "lightMode": "Spot",
     "spotLightIntensity": 1.2, "worldLightIntensity": 0.2,
     "worldTint": [0.7, 0.45, 0.45], "fogMode": "Off",
     "fogDistance": 40.0, "fogColor": [0, 0, 0],
     "snowColor": [64, 32, 16], "rainColor": [24, 12, 12]},
    {"idx": 16, "flags": ["FlashlightAllowed", "EnableBrightness"],
     "lightLevelMax": 255, "lightMode": "Spot",
     "spotLightIntensity": 1.4, "worldLightIntensity": 0.05,
     "worldTint": [0.85, 0.6, 0.6], "fogMode": "Off",
     "fogDistance": 40.0, "fogColor": [0, 0, 0],
     "snowColor": [64, 32, 16], "rainColor": [24, 12, 12]},
    {"idx": 17, "flags": [], "lightLevelMax": 255, "lightMode": "None",
     "spotLightIntensity": 0.0, "worldLightIntensity": 1.0,
     "worldTint": [0.95, 0.9, 0.9], "fogMode": "On",
     "fogDistance": 6.5, "fogColor": [108, 100, 100],
     "snowColor": [48, 48, 48], "rainColor": [14, 14, 30]},
    {"idx": 18, "flags": ["FlashlightAllowed", "EnableBrightness", "EnableLensFlare"],
     "lightLevelMax": 255, "lightMode": "Spot",
     "spotLightIntensity": 2.5, "worldLightIntensity": 0.15,
     "worldTint": [1.0, 0.7, 0.7], "fogMode": "Off",
     "fogDistance": 40.0, "fogColor": [0, 0, 0],
     "snowColor": [64, 32, 16], "rainColor": [24, 12, 12]},
    {"idx": 19, "flags": ["Dark", "FlashlightAllowed", "EnableBrightness"],
     "lightLevelMax": 255, "lightMode": "None",
     "spotLightIntensity": 0.0, "worldLightIntensity": 0.55,
     "worldTint": [0.5, 0.88, 1.25], "fogMode": "On",
     "fogDistance": 15.0, "fogColor": [0, 0, 0],
     "snowColor": [16, 16, 24], "rainColor": [8, 8, 20]},
    {"idx": 20, "flags": ["FlashlightAllowed", "EnableBrightness", "EnableLensFlare"],
     "lightLevelMax": 255, "lightMode": "Spot",
     "spotLightIntensity": 0.8, "worldLightIntensity": 0.2,
     "worldTint": [0.95, 1.0, 1.08], "fogMode": "Off",
     "fogDistance": 40.0, "fogColor": [0, 0, 0],
     "snowColor": [48, 48, 48], "rainColor": [12, 12, 12]},
]

# audit m4: the raw enum values ride alongside the labels (Off=0/On=1/
# Zero=2/FollowLight=3 — effects.h:39-43; None/Spot/Directional — the
# UnkGfxEnum game.h SHENUM order) so a consumer never infers from labels.
for _p in _WORLD_ENV_PRESETS:
    _p["fogModeRaw"] = {"Off": 0, "On": 1, "Zero": 2, "FollowLight": 3}[_p["fogMode"]]
    _p["lightModeRaw"] = {"None": 0, "Spot": 1, "Directional": 2}[_p["lightMode"]]

_ROOM_ENV_TABLE = None
def _room_env_table():
    global _ROOM_ENV_TABLE
    if _ROOM_ENV_TABLE is None:
        import os as _os
        p = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),
                          "room_env_table.json")
        try:
            _ROOM_ENV_TABLE = json.load(open(p))
        except Exception as _e:
            _ROOM_ENV_TABLE = {}
            log.warning("room_env_table.json: %s unreadable (%s) — "
                        "SH1X.env will NOT be emitted (re-run "
                        "scripts/derive_room_env.py)", p, _e)
    return _ROOM_ENV_TABLE


_CAMERA_TABLE = None
def _camera_table():
    """v50 (W70): the g_MapOverlayHdr.cameraPaths snapshot (the 43
    decompiled per-map tables — tools/camera_paths_table.json, generated by
    tools/gen_camera_table.py from the decomp source; the VERBATIM zone
    records + the derived fixedAngle cameras). Unreadable table -> no
    SH1X.cameras emission (the graceful no-op contract)."""
    global _CAMERA_TABLE
    if _CAMERA_TABLE is None:
        import os as _os
        p = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),
                          "camera_paths_table.json")
        try:
            _CAMERA_TABLE = json.load(open(p))
        except Exception as _e:
            _CAMERA_TABLE = {}
            log.warning("camera_paths_table.json: %s unreadable (%s) — "
                        "SH1X.cameras will NOT be emitted (re-run "
                        "tools/gen_camera_table.py)", p, _e)
    return _CAMERA_TABLE



_LENS_FLARE_INT = {  # e_LensFlareType (include/bodyprog/view/enums.h:7-12)
    "LensFlareType_Default": 0, "LensFlareType_Custom": 1,
    "LensFlareType_Preset1": 2, "LensFlareType_Preset2": 3,
    "LensFlareType_Preset3": 4, "LensFlareType_Preset4": 5,
}

_CAMERA_ROADS = None


def _camera_roads():
    """Lazy-load tools/camera_roads.py (the verbatim vc_main.c camera
    port — W68/W69/W70) by path, so this module works from any cwd/import
    context (the same importlib pattern glbs_extras_refresh.py uses for
    this file itself)."""
    global _CAMERA_ROADS
    if _CAMERA_ROADS is None:
        import importlib.util as ilu
        _p = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "camera_roads.py")
        _spec = ilu.spec_from_file_location("camera_roads", _p)
        _CAMERA_ROADS = ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_CAMERA_ROADS)
    return _CAMERA_ROADS


def _cr_lens_idx(name):
    return _LENS_FLARE_INT.get(name, 0)

def _room_cameras(room_name, chunk_x=None, chunk_z=None, geo_bounds=None,
                  render_bounds=None):
    """v50 (W70): SH1X.cameras — the game's OWN fixed camera system for
    the room, copied VERBATIM from the decomp tables into the GLB EXTRAs
    (the owner's order: 'copy specific fixed angles (EXTRAS FIELD) and
    support these fixed angles that are present in the decomp tables').

    The block carries BOTH layers (see docs/CAMERA_SYSTEM.md):
      zones       — the room's overlay's camera-path records VERBATIM
                    (camera_roads.parse_camera_paths's own field names —
                    each field IS the C initializer field; decomp Y-DOWN
                    frame, meters/degrees; directly consumable by
                    camera_roads.settled_camera/select_road) — the
                    UNBIASED copy; a consumer re-derives any settled
                    camera from zones alone.
      fixedAngles — the zone cameras as CONCRETE GLB-space cameras
                    (eye/watch/fovDeg), the game's own settled math
                    (camera_roads.derive_zone_camera — the verbatim
                    vc_main.c port) at the documented room-local spot.

    THE ROOM FILTER: the zone table is MAP-WIDE (one overlay serves many
    rooms), but each room GLB carries only its own chunk of geometry —
    so with chunk_x/chunk_z (the IPD header's s8 grid cell) the zones
    are filtered to the room's 40x40 m map chunk (CHUNK_SIZE ipd.h:19;
    the grid cell n -> world rect [n*40, (n+1)*40) per axis (the
    terrain grid's floor semantics, world/map.c; the event-code
    MAP_CHUNK_IDX_FROM_GRID algebra game.h:41-59 states the same
    left-inclusive convention), decomp
    frame — the MAP_CHUNK_IDX/MAP_CHUNK_IDX_FROM_GRID algebra,
    game.h:41-59): relevant = lim_sw intersects the room chunk (+0.5 m
    margin at the seams). fixedAngles derive AT THE ROOM: the sw ∩
    chunk intersection center. FIX_ANG zones first (the game's specific
    fixed angles), then the chase/road-family representatives (labeled
    camMvType; a chase camera is never static in-game — the entry is
    the settled camera with Harry walking along the road). Through-door
    zones need the live rail (skipped — camera_roads --dms for those).
    chunk_x/chunk_z None -> the whole overlay, spot = the sw center
    (the standalone-table view; still correct, just not room-local).

    render_bounds — W86 (audit c): optional (x0, x1, z0, z1) DECOMP-frame
    XZ rect of the room's own RENDERED geometry (the builder's world
    AABB, map_room_aabb — NOT the collision extent: corridor rooms carry
    the WHOLE corridor's collision (RSUFC00: collision 44x56 m vs its own
    7x12.5 m mesh — the W77 D1 collision gate alone still admitted
    seam-toe zones), so the W86 LOOK gate measures against the room's
    own MESH extent: the eye->watch ray's XZ projection must intersect
    render_bounds (+1 m seam margin, the same tolerance class as the
    W77 D1 gate)). The game's camera for Harry at the spot is authentic
    even when the eye sits in the NEXT room (the corridor-mount class —
    the game renders 4 active chunks, ACTIVE_CHUNK_COUNT_MAX 4
    terrain.h:8, WorldMap_ChunkInit map.c:659-702), but a per-room GLB
    carries only its own chunk of geometry: a camera whose LOOK misses
    the room's render extent shows void in every consumer (the W86
    audit class — 5 shipped entries in glbs_all, all dropping with the
    eye 2.5-5.5 m outside the room's own mesh and the ray missing the
    +1 m-inflated rect by 1.0-5.5 m of advance: RSRFEFF zone 6
    (FIX_ANG — the room's only true fixed angle, mounted one cell
    north looking away), RSUFBFE zone 17, RSUFC00 zones 11+14, RSUFCFE
    zone 18; verified 0 such entries in glbs_v33/glbs_anim). A corridor
    camera mounted outside but looking INTO this room PASSES (the ray
    enters the rect — RSUFC00 zones 12/13, eyes 1.1/3.3 m outside the
    mesh, watches inside; render-verified room content at the frame
    bottom) — only the looking-away cameras drop. The test is XZ-only:
    the camera height vs the mesh y band is not a correctness measure
    (SPRFC02 zones 33/34 ride 0.45 m ABOVE the mesh AABB top and the 3D
    ray misses the box, yet the render shows 42-51% room content — the
    game's own cameras ride the mv_y bands above the visible band too,
    e.g. the DR dock camera 4.3 m above the walkway). None = no gate
    (the standalone-table view / a caller without the mesh AABB).

    W89b (the F-B/F-C/F-E emission wave — audit/w88/cam-angles.md sections
    4 F-B/F-C/F-E; additive, backward-compatible schema):
      * zoneCameras BRANCHES (F-B): a MOVING-camera preview is ONE branch
        of a two-branch (x2) system — the settled road camera's base
        angle is eye_yaw+180 (Harry's heading ALONG the road, either
        long-axis direction) locked to +/- 12 deg (ANGLE_DELTA_RANGE,
        vc_main.c:2117-2133). Every zoneCameras ZONE now emits up to 4
        entries in the order (facing+, side+1), (facing-, side+1),
        (facing+, side-1), (facing-, side-1) — index 0 is the pre-W89b
        default (bit-identical), so --fixcam 0 and every player default
        are unchanged; zoneCameras indices >= 1 shift by the inserted
        branches. Each entry carries "branch": {"facing": "+x"|"−x"|
        "+z"|"−z" (the road long axis, U+2212 minus), "side": 1|-1}.
        DEDUPE: branches whose emitted (eye, watch) — rounded to the
        schema's 4 decimals — coincide with an earlier branch are folded
        into it (SELF_VIEW zones have no lock side and emit 2; a clamp-
        pinned eye+watch emits fewer). Each branch runs the same W86
        LOOK gate as the default (a look-away branch shows void in a
        per-room GLB and drops).
      * fixedAngles POSE ANNOTATIONS (F-C): the FIX_ANG eye moves with
        Harry inside the zone whenever lim_rd is a rect (the
        vcMakeIdealCamPosForFixAngCam out-distance + the lim_rd clamp,
        vc_main.c:1952-2023). The primary eye/angle stay the current
        policy; the entries additionally carry "eyeRect": [xmin, zmin,
        xmax, zmax] (GLB frame, the reachable eye bbox over the zone's
        lim_sw grid — only when the XZ spread > 5 cm; a POINT lim_rd
        pins the eye and emits nothing) and "facingDependent": true when
        the eye at the spot differs > 5 cm between the policy facing and
        its reverse (the live cam_offset_forward term,
        vc_main.c:2002-2013).
      * the INTERIOR SPOT (F-E): the representative spot is clamped to
        the chunk INTERIOR (the 0.5 m seam margin stays on the zone
        PRE-filter only), and the fallback winner-scan bounds are the
        interior too — a zone whose sw meets the chunk only inside the
        margin band is skipped (its camera represented a boundary sliver
        of the zone; THR05FE z7 shipped a spot 0.25 m OUTSIDE its own
        chunk).

    The room->overlay binding rides the SAME SH1X.env table binding
    (derive_room_env's map_points coverage; room_env_table.json) —
    rooms without a binding emit nothing (no-op contract)."""
    e = _room_env_table().get(room_name.upper())
    if not e:
        return None
    ov = e.get("overlay")
    tab = _camera_table()
    o = (tab.get("overlays") or {}).get(ov)
    if not o:
        return None
    zones = o.get("zones") or []
    fixed = []
    chase = []
    if chunk_x is None or chunk_z is None:
        spots = None
    else:
        spots = (chunk_x * 40.0, (chunk_x + 1) * 40.0,
                 chunk_z * 40.0, (chunk_z + 1) * 40.0)
    _cr = _camera_roads()
    M = 0.5   # the seam margin (meters)

    def _looks_into_room(res):
        """W86 (audit c) LOOK gate on one derivation result — see the
        inline comment below (W89b: lifted into a closure so the F-B
        branch expansion runs the SAME gate per branch; the gate math is
        byte-identical to the inline form it replaces)."""
        if render_bounds is None:
            return True
        rx0, rx1, rz0, rz1 = render_bounds
        ex, ez = res["cam_glb"][0], -res["cam_glb"][2]
        wx, wz = res["watch_glb"][0], -res["watch_glb"][2]
        dx, dz = wx - ex, wz - ez
        # the forward ray (t >= 0) vs the inflated rect, XZ slab test
        t0, t1 = 0.0, float("inf")
        for p, d, lo, hi in ((ex, dx, rx0 - 1.0, rx1 + 1.0),
                             (ez, dz, rz0 - 1.0, rz1 + 1.0)):
            if abs(d) < 1e-9:
                if p < lo or p > hi:
                    return False
                continue
            a, b = (lo - p) / d, (hi - p) / d
            if a > b:
                a, b = b, a
            t0, t1 = max(t0, a), min(t1, b)
            if t0 > t1:
                return False
        return True

    for i, z in enumerate(zones):
        if z.get("end"):
            continue
        spot = None
        if spots is not None:
            sw = z["sw"]
            # W77 (audit D2): normalise an inverted rect (the decomp data
            # carries min>max records; the C treats them as a band).
            sx0, sx1 = min(sw[0], sw[1]), max(sw[0], sw[1])
            sz0, sz1 = min(sw[2], sw[3]), max(sw[2], sw[3])
            lo_x = max(sx0, spots[0] - M)
            hi_x = min(sx1, spots[1] + M)
            lo_z = max(sz0, spots[2] - M)
            hi_z = min(sz1, spots[3] + M)
            if hi_x < lo_x or hi_z < lo_z:
                continue          # the switch zone never enters this room
            # W89b (audit F-E): the representative SPOT rect is the chunk
            # INTERIOR (NO seam margin) — the W73 margin-extended rect let
            # the spot land in the 0.5 m seam band (THR05FE z7 shipped a
            # spot 0.25 m OUTSIDE its own chunk; THRF906 z69 / SPU0100 z1 /
            # SPU0401 z19 / SPU03FD z24 shipped <=1 m seam slivers), so
            # the emitted camera represented a boundary sliver of the
            # zone instead of the room. The zone PRE-FILTER above keeps
            # the W73 +0.5 m margin (which zones this room considers at
            # all); a zone whose sw meets the chunk ONLY inside the margin
            # band — sw cap chunk-interior EMPTY — is SKIPPED here (its
            # camera is not room-local; the seam-sliver class).
            ix0, ix1 = max(sx0, spots[0]), min(sx1, spots[1])
            iz0, iz1 = max(sz0, spots[2]), min(sz1, spots[3])
            if ix1 < ix0 or iz1 < iz0:
                continue          # sw intersects only the seam margin
            spot = ((ix0 + ix1) / 2.0, (iz0 + iz1) / 2.0)
        # W73 -> W89b (audit F-E): the fallback winner-scan BOUNDS are the
        # chunk INTERIOR too (was chunk + margin). The scan is part of the
        # SPOT derivation: a margin-extended scan could return a margin
        # spot — the exact F-E defect — so the interior rect now bounds
        # it. The pre-filter above keeps the W73 margin (the zones this
        # room CONSIDERS), and every zone reaching this call has a
        # non-empty sw cap chunk-interior (the test above), so the scan
        # rect is never artificially empty; a zone that wins NOWHERE in
        # the interior returns None below exactly as W73 specified (its
        # camera is not room-local).
        bounds = (None if spots is None else
                  (spots[0], spots[1], spots[2], spots[3]))
        r = _cr.derive_zone_camera(zones, i, spot=spot, bounds=bounds)
        if r is None:
            continue              # through-door (live rail) / math failure
        # W77 (audit D1): the representative SPOT must lie inside the
        # room's own collision geometry (the walkable extent), not merely
        # the 40 m chunk — the chunk filter alone admitted neighbouring-
        # chunk zones whose sw only touches the seam (APU00FF zone 8,
        # SCFD00 zone 15), shipping a camera that looks away from the
        # room. A 1 m margin tolerates the seam vertices.
        if geo_bounds is not None:
            gx0, gx1, gz0, gz1 = geo_bounds
            if not (gx0 - 1.0 <= r["spot"][0] <= gx1 + 1.0 and
                    gz0 - 1.0 <= r["spot"][1] <= gz1 + 1.0):
                continue
        # W86 (audit c): the LOOK gate — the eye->watch ray must look
        # INTO the room's own RENDERED geometry (render_bounds, the
        # builder's world AABB; see the docstring). XZ-only: the camera
        # height vs the mesh y band is not a correctness measure (the
        # game's own cameras ride the mv_y bands above/below the visible
        # band — e.g. the DR dock camera 4.3 m above the walkway; and
        # SPRFC02 zones 33/34, 0.45 m above the mesh box, render 42-51%
        # room content). The +1 m inflation is the same seam-tolerance
        # class as the W77 D1 gate (10 shipped spots legitimately sit
        # 0.008-0.581 m outside their collision extent; the 5 gate
        # drops all miss the inflated rect by >=1.0 m of advance — the
        # inflation is inconsequential to the current corpus, a safety
        # margin only).
        if not _looks_into_room(r):
            continue              # the camera looks away from this room
        # W89b (audit F-B): the MOVING-camera preview BRANCHES. The game's
        # settled road camera is a two-branch (x2) system — the base angle
        # eye_yaw+180 (Harry's heading ALONG the road: either long-axis
        # direction) locked to +/- ANGLE_DELTA_RANGE (12 deg,
        # vc_main.c:2117-2133: `else if (delta_angle >= Q12_ANGLE(0.0f))
        # { delta_angle = ANGLE_DELTA_RANGE; } else { delta_angle =
        # -ANGLE_DELTA_RANGE; }`). The pre-W89b emission froze ONE branch
        # (positive axis, side +1); the W88 audit measured 83/84 shipped
        # previews re-aiming by up to 148 deg when Harry walks the other
        # direction — an equally valid game state. Emit ALL of them, in
        # the declared order (index 0 = the pre-W89b default, so every
        # player default and --fixcam 0 boot the SAME camera as before):
        #   (facing+, side +1), (facing-, side +1),
        #   (facing+, side -1), (facing-, side -1)
        # with the DEDUPE rule: branches whose emitted (eye, watch)
        # (rounded to the schema's 4 decimals — what a consumer sees)
        # coincide with an earlier branch are folded into it (the game
        # states are indistinguishable in the emitted data): a SELF_VIEW
        # zone has no lock side (the side never enters its math) and
        # emits 2 entries (the two facings); a zone whose lim_rd clamp
        # pins both eye and watch emits fewer. Each branch runs the SAME
        # W86 LOOK gate as the default (a branch that looks away from
        # this room's own geometry shows void in a per-room GLB — the
        # W86 drop class; the reverse-facing branch of an end-of-road
        # camera legitimately drops). The SPOT is branch-independent
        # (road selection never reads the facing) — all branches share
        # the default branch's resolved spot.
        branches = None
        if z["cam_mv_type"] != "VC_MV_FIX_ANG":
            facings = _cr.zone_camera_branch_facings(z)
            branches = []
            seen = set()
            for facing, side in facings:
                if not branches:
                    b = r          # index 0: the default derivation above
                else:
                    b = _cr.derive_zone_camera(zones, r["zone"],
                                               spot=r["spot"], bounds=bounds,
                                               facing=facing, side=side)
                    if b is None or "error" in b:
                        continue   # a math failure on one branch only
                    if not _looks_into_room(b):
                        continue   # this branch looks away from the room
                key = (tuple(round(v, 4) for v in b["cam_glb"]),
                       tuple(round(v, 4) for v in b["watch_glb"]))
                if key in seen:
                    continue       # the DEDUPE rule (identical emission)
                seen.add(key)
                b = dict(b)
                b["branch"] = {"facing": facing, "side": side}
                branches.append(b)
            if not branches:
                continue
        fixed.append((z, r, branches))
    # FIX_ANG first (the specific fixed angles), then the chase family
    fixed.sort(key=lambda zr: 0 if zr[0]["cam_mv_type"] == "VC_MV_FIX_ANG"
               else 1)
    # W79: the SCHEMA SPLIT (the owner's report — "some are perfect, I
    # recognize them but others are still wrong"): only the VC_MV_FIX_ANG
    # records are the game's FIXED ANGLES (the owner's W70 order was "the
    # 593 fixed-angle" FIX_ANG records). The chase/road-family entries are
    # MOVING cameras in-game (a settled camera with Harry walking along
    # the road) — a PREVIEW, not a fixed angle. They move to their own
    # `zoneCameras` key (labeled, still emitted — the unbiased data stays
    # available); `fixedAngles` carries ONLY the true fixed angles.
    # INDEX STABILITY: the concatenation [fixedAngles..., zoneCameras...]
    # is byte-identical to the pre-W79 single list (the sort above is
    # unchanged), so every --fixcam N / camdat fixCam index keeps pointing
    # at the same camera.
    # W89b (audit F-B): expand the branch lists into the emission order —
    # each zone's entries stay ADJACENT (index 0 = the pre-W89b default
    # first, then the other branches in the declared order), so the
    # [fixedAngles..., zoneCameras...] concatenation keeps every
    # fixedAngles index and every zone's DEFAULT index-0 entry stable
    # (--fixcam 0 boots the same camera in every room; zoneCameras
    # indices >= 1 legitimately shift by the inserted branches — every
    # pre-W89b entry remains present as its zone's first entry).
    emitted = []
    for z, r, branches in fixed:
        if branches:
            emitted.extend((z, b) for b in branches)
        else:
            emitted.append((z, r))
    out_fixed = []
    out_zone = []
    for z, r in emitted[:32]:     # the engine cap (Sh1xCam[32] — entry
                                  # count incl. branches; the 493-room
                                  # corpus max is 24, never hit)
        c, w = r["cam_glb"], r["watch_glb"]
        rec = {
            "zone": r["zone"],
            "camMvType": z["cam_mv_type"],
            "eye": [round(c[0], 4), round(c[1], 4), round(c[2], 4)],
            "watch": [round(w[0], 4), round(w[1], 4), round(w[2], 4)],
            "fovDeg": r["fovDeg"],
            "lensFlare": z["lens_flare"],
            "lensFlareIdx": _cr_lens_idx(z["lens_flare"]),
            "fixAng": [z["fix_ang_x"], z["fix_ang_y"]],
            # W75 (audit F4): the spot is emitted in the GLB frame like
            # eye/watch — the derivation's (x,z) is decomp, so the GLB
            # spot is (x, -z). The old block mixed frames (a consumer
            # placing Harry at the decomp spot in GLB coords landed
            # hundreds of metres away).
            "spot": [round(r["spot"][0], 4), round(-r["spot"][1], 4)],
        }
        if r.get("isolated"):
            rec["isolated"] = True
        if "branch" in r:
            # W89b (audit F-B): the branch annotation (additive; every
            # zoneCameras entry carries it, index 0 included).
            rec["branch"] = {"facing": r["branch"]["facing"],
                             "side": r["branch"]["side"]}
        if z["cam_mv_type"] == "VC_MV_FIX_ANG":
            # W89b (audit F-C): the pose-dependence annotations. The
            # FIX_ANG eye MOVES with Harry inside the zone whenever lim_rd
            # is a rect (vcMakeIdealCamPosForFixAngCam vc_main.c:1952-2023:
            # offset_dist = (max(|out_dx|,|out_dz|)>>1)+Q12(1.5) from
            # Harry's out-distance to lim_rd, the position
            # chara + fwd*sin/cos(chara_eye_ang_y) +
            # offset*sin/cos(fix_ang_y+180), then the lim_rd clamp) —
            # the primary eye/angle stay the current policy; these fields
            # only WARN the consumer:
            #   eyeRect           [xmin, zmin, xmax, zmax] GLB frame (the
            #                     same frame as eye/watch/spot; the
            #                     decomp rect is (x, -z)) — the reachable
            #                     eye bbox over the zone's lim_sw grid
            #                     (camera_roads.fix_ang_eye_rect), only
            #                     when the XZ spread > 5 cm (a genuinely
            #                     roaming eye; a POINT lim_rd pins the
            #                     eye exactly and emits nothing)
            #   facingDependent   true when the eye at the representative
            #                     spot differs > 5 cm between the policy
            #                     facing (fix_ang_y) and its reverse —
            #                     the live cam_offset_forward term
            #                     (vc_main.c:2002-2013) follows Harry's
            #                     heading
            rect, fdep = _cr.fix_ang_eye_rect(zones, r["zone"],
                                              spot=r["spot"])
            if rect is not None:
                rec["eyeRect"] = rect
            if fdep:
                rec["facingDependent"] = True
            out_fixed.append(rec)
        else:
            out_zone.append(rec)
    out = {
        "source": o["source"],
        "zoneCount": o["zoneCount"],
        "fixAngCount": o["fixAngCount"],   # the overlay's FULL FIX_ANG count
        "roomZoneCount": len(out_fixed) + len(out_zone),
        # W79: fixedAngles = the TRUE fixed angles only (VC_MV_FIX_ANG);
        # zoneCameras = the chase/road-family previews (MOVING cameras
        # in-game; labeled camMvType). [fixedAngles + zoneCameras] keeps
        # the pre-W79 index order (see the split note above).
        "roomFixAngCount": len(out_fixed),
        "roomZoneCameraCount": len(out_zone),
        "roomFilter": ("lim_sw intersects the room chunk ("
                       f"chunkX={chunk_x}, chunkZ={chunk_z}, 40 m grid, "
                       "+0.5 m seam margin; W89b: the representative spot "
                       "is clamped to the chunk interior, zones whose sw "
                       "meets the chunk only in the margin band are "
                       "skipped)") if spots is not None else
                      "none (the whole overlay table)",
        "axisMap": tab.get("axisMap", [1, -1, -1]),
        "fovDeg": tab.get("fovDeg", 53.1301),
        "fovSrc": tab.get("fovSrc"),
        "units": tab.get("units"),
        "derivation": tab.get("derivation"),
        "zones": zones,
        "fixedAngles": out_fixed,
        "zoneCameras": out_zone,
    }
    if len(emitted) > 32:
        out["truncated"] = len(emitted) - 32   # entries beyond the engine cap
    return out

# W76: the decomp's per-overlay particle compile gate
# (src/maps/common/particles/particle.c:64-73). MAP_PARTICLE_HAS_SNOW /
# _HAS_RAIN are compile-time #defines over the map overlay symbols; an
# overlay in NEITHER list compiles the barebones particle system and NO
# particle ever spawns (e.g. MAP7_S00/S01/S02 with field_17=6 render
# nothing). The GLB env carries the fact so the players can gate the
# field_17 boot recipe exactly like the engine.
_PARTICLE_SNOW_OVERLAYS = {
    "MAP0_S00", "MAP0_S01", "MAP0_S02", "MAP1_S00", "MAP1_S06",
    "MAP2_S00", "MAP2_S02", "MAP3_S00", "MAP3_S01", "MAP3_S06",
    "MAP5_S01", "MAP5_S03", "MAP6_S00", "MAP7_S03",
}
_PARTICLE_RAIN_OVERLAYS = {
    "MAP0_S00", "MAP1_S02", "MAP1_S03", "MAP4_S02", "MAP4_S03",
    "MAP4_S04", "MAP4_S05", "MAP5_S00", "MAP6_S00", "MAP6_S03",
}


def _particle_compile(overlay):
    """The overlay's compiled particle families, verbatim from the
    particle.c:64-73 lists: 'snow', 'rain', 'snow+rain' or 'none'."""
    ov = (overlay or "").upper()
    cs = ov in _PARTICLE_SNOW_OVERLAYS
    cr = ov in _PARTICLE_RAIN_OVERLAYS
    if cs and cr:
        return "snow+rain"
    return "snow" if cs else ("rain" if cr else "none")


def _room_env(room_name):
    """v33 (S20): SH1X.env — the room's ORIGINAL WorldEnv pair. The map
    overlay header's field_16/field_17 (decomp src/maps/mapN_sMM/header.c,
    the ORIGINAL data) + MAP_INFOS flags -> WorldEnv_MapPresetSet
    (effects.c:220-267) -> the D_800A9F80..A98 pair. The presets are the
    verbatim WORLD_ENV_PRESETS[21] (map_info.c). Consumers boot this pair
    by default (the fog/lighting the room ACTUALLY ships with).
    HONESTY (audit M1): the room->overlay binding is derived from the
    decomp's map_points/camera coverage — 17 of 493 rooms are CONTESTED
    (the same room file serves overlays with different field_16; floors
    share cells); those carry contested:true + envAlternates."""
    e = _room_env_table().get(room_name.upper())
    if not e:
        return None
    out = {
        "presetIdx0": e["presetIdx0"], "presetIdx1": e["presetIdx1"],
        "field16": e["field16"], "field17": e["field17"],
        "weather": e["weather"], "mapType": e["tag"],
        "mapFlags": e["mapFlags"], "overlay": e["overlay"],
        "particleCompile": _particle_compile(e["overlay"]),
        "preset0": _WORLD_ENV_PRESETS[e["presetIdx0"]],
        "preset1": _WORLD_ENV_PRESETS[e["presetIdx1"]],
        "src": e["src"],
    }
    if e.get("inferredOverlay"):
        out["overlayInferred"] = True
    if e.get("contested"):
        # audit M1: the SAME room file serves several overlays whose
        # field_16 differs (floors/contexts share cells) — the primary is
        # the share-weighted pick; the alternates are the other overlays'
        # own pairs. A consumer may offer the alternates; the boot default
        # stays the primary.
        out["contested"] = True
        out["envAlternates"] = e["alternates"]
    return out


_MAP_DATA_TABLE = None


def _map_data_table():
    """tools/map_data_table.json (gen_map_data.py output). Unreadable
    table -> no SH1X.mapData emission (the graceful no-op contract, the
    room_env_table precedent — v46 B9-2: this was the only one of the
    four table loaders without the guard; a missing/corrupt file raised
    inside _room_mapdata -> build_sh1x -> the export_room re-raise and
    killed EVERY room of EVERY map)."""
    global _MAP_DATA_TABLE
    if _MAP_DATA_TABLE is None:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "map_data_table.json")
        try:
            _MAP_DATA_TABLE = json.load(open(p))
        except Exception as _e:
            _MAP_DATA_TABLE = {}
            log.warning("map_data_table.json: %s unreadable (%s) — "
                        "SH1X.mapData will NOT be emitted (re-run "
                        "tools/gen_map_data.py)", p, _e)
    return _MAP_DATA_TABLE


def _room_mapdata(room_name):
    """W76: SH1X.mapData — the room's overlay's map points and collision
    triggers (the verbatim per-map tables: s_MapPoint2d, s_CollisionTrigger)
    plus the map type's speed zones (MAP_INFOS[tag].speedZones,
    map_info.c). W78 adds the overlay's map events (s_EventData MAP_EVENTS[]
    + g_MapEventFuncs[]) and chara spawns (s_SpawnInfo charaSpawnInfos[2][16]
    + charaGroupIds). W89c4 adds the overlay's MAP_MESSAGES[] string table
    (g_MapOverlayHdr.mapMessages, VER_USA branch — the shared 0-14 block +
    the overlay's own rows) and the header.c BGM/ambience fields
    (bgmEvent/bgmCmd/ambienceIdx — DATA ONLY, no audio work). The tables are
    pre-generated by tools/gen_map_data.py from the decomp (the VER_USA
    census; the field citations ride in `fields`, the per-overlay file
    citations in `src`); an unbound room / absent table emits nothing."""
    e = _room_env_table().get(room_name.upper())
    if not e:
        return None
    t = _map_data_table()
    ov = e.get("overlay")
    od = (t.get("overlays") or {}).get(ov)
    if not od:
        return None
    tag = e.get("tag")
    out = {
        "source": t.get("source"),
        "overlay": ov,
        "mapType": tag,
        "speedZones": (t.get("speedZones") or {}).get(tag, []),
        "mapPoints": od.get("mapPoints", []),
        "collisionTriggers": od.get("collisionTriggers", []),
        # W78: the map events + the chara spawns (verbatim, table order)
        "mapEventFuncs": od.get("mapEventFuncs", []),
        "mapEvents": od.get("mapEvents", []),
        "charaGroupIds": od.get("charaGroupIds", []),
        "charaSpawns": od.get("charaSpawns", []),
        # W89c4: the message table + the BGM/ambience header fields
        "mapMessages": od.get("mapMessages", []),
        "bgm": od.get("bgm"),
        "fields": t.get("fields", {}),
        "src": od.get("src", {}),
    }
    note = (t.get("notes") or {}).get(ov)
    if note:
        out["note"] = note
    return out


def build_sh1x(room, resolver, report, known_rooms=None, render_bounds=None):
    """Assemble the SH1X verbatim extras container for one room.

    Every field is the RAW source value (Q7.8/Q23.8/s16 units as stored).
    Byte-identical IPD+PLM reconstruction is possible from the `raw` blobs
    alone (see tools/sh1x_roundtrip.py); the decoded fields exist for
    consumer convenience and are pure functions of the raws.

    v3: adds the engine FX blocks (envEffects, waterZones, mapLink,
    propAnims, userLight defaults) — hardcoded decomp table values with
    per-field source citations (docs/SH1X_EXTRAS_V3_FX.md). All v3 fields
    are OPTIONAL for consumers: an absent/empty block = feature off, the
    pre-v3 render behavior unchanged (graceful no-op contract).
    `known_rooms` (optional set of room names in this conversion) enables
    mapLink neighbor emission; None skips mapLink.
    render_bounds (W86, audit c) — optional (x0, x1, z0, z1) DECOMP-frame
    XZ rect of the room's own RENDERED geometry (the world AABB of the
    room's nodes; GLB-frame (x,-y,-z) flipped to decomp). Shapes ONLY
    SH1X.cameras (the W86 LOOK gate); None = no gate.
    """
    sh1x = {
        "schema": "SH1X", "version": 3,
        "room": room.name,
        "file": {"name": room.name + ".IPD", "size": room.file_size,
                 "sha256": room.file_sha256},
        # ---- s_IpdHeader, 84 bytes verbatim + decoded ------------------
        "header": {
            "magic": room.header_raw[0],
            "isLoaded": room.header_raw[1],
            "chunkX": room.x_pos,   # s8 @2 (decomp ipd.h: s8 chunkX @2; the
            "chunkZ": room.y_pos,   # s8 @3  Room() already reads s8 — the old
                                    # s16() here OVERLAPPED bytes 3..4: e.g.
                                    # HP0003 chunkZ read 0x0314=788 instead
                                    # of 3 — the painter consumer would have
                                    # computed WRONG chunk edges + subcells)
            "lmHdrOff": u32(room.header_raw, 4),
            "modelInfoCount": room.header_raw[8],
            "modelBufferCount": room.header_raw[9],
            "modelOrderSize": room.header_raw[10],
            "padC": list(room.header_raw[12:20]),
            "modelInfosOff": u32(room.header_raw, 0x14),
            "modelBuffersOff": u32(room.header_raw, 0x18),
            "textureCount": room.header_raw[0x1C],
            "subcellTable": [[list(room.subcell_table[(z, x)])
                              for x in range(5)] for z in range(5)],
            "modelOrderOff": u32(room.header_raw, 0x50),
            "raw": _b64(room.header_raw),
        },
        # ---- s_IpdModelInfo list, 16B each -----------------------------
        "modelInfos": [
            {"isExternal": s32(r, 0), "pad": list(r[1:4]),
             "name": r[4:12].decode("ascii", "replace").rstrip("\x00"),
             "modelHdrPtr": u32(r, 12), "raw": _b64(r)}
            for r in room.model_info_raws],
        # ---- s_IpdModelBuffer list + children, verbatim -----------------
        "modelBuffers": [],
        "modelOrder": list(room.model_order),
        # ---- s_IpdCollisionData, verbatim -------------------------------
        "collision": _sh1x_collision(room),
        # ---- the embedded PLM (s_LmHeader), verbatim ---------------------
        "plm": _sh1x_plm(room.plm),
    }
    # ---- v3 engine FX blocks (docs/SH1X_EXTRAS_V3_FX.md) ----------------
    env_fx, water_zones = _room_env_fx(room.name, resolver, report)
    if env_fx:
        sh1x["envEffects"] = env_fx
    if water_zones:
        sh1x["waterZones"] = water_zones
    # v33 (S20): the room's ORIGINAL environment (the WorldEnv pair + the
    # map-load weather) — see _room_env above.
    renv = _room_env(room.name)
    if renv:
        sh1x["env"] = renv
    # W76: SH1X.mapData — the verbatim map points / collision triggers /
    # speed zones; W78 adds the map events + the chara spawns; W89c4 adds
    # the MAP_MESSAGES table + the BGM/ambience fields (see _room_mapdata).
    rmd = _room_mapdata(room.name)
    if rmd is not None:
        sh1x["mapData"] = rmd
    if known_rooms is not None:
        ml = _room_maplink(room.name, known_rooms)
        if ml is not None:
            sh1x["mapLink"] = ml
    # v50 (W70): SH1X.cameras — the game's OWN fixed camera system for
    # the room's overlay, copied verbatim from the decomp
    # g_MapOverlayHdr.cameraPaths tables (43 files, 2312 zones, 591
    # FIX_ANG — the VER_USA build census; the pre-audit 2358/593 parse
    # kept both branches of the tables' #if release conditionals) + the
    # derived GLB-space fixedAngle cameras. Consumers:
    # the PoC --fixcam / camdat fixCam resolution + the camtrack editor's
    # suggestions. Absent table / unbound room -> nothing (no-op).
    # W77 (audit D1): the room's collision extent (decomp meters) — the
    # camera spots must lie inside the room's own walkable geometry.
    _geo = None
    _col = sh1x.get("collision")
    if isinstance(_col, dict) and _col.get("splitVertices"):
        _px, _pz = _col.get("positionX", 0), _col.get("positionZ", 0)
        _xs = [(_px + v["x"]) / 256.0 for v in _col["splitVertices"]]
        _zs = [(_pz + v["z"]) / 256.0 for v in _col["splitVertices"]]
        if _xs and _zs:
            _geo = (min(_xs), max(_xs), min(_zs), max(_zs))
    rcams = _room_cameras(room.name, room.x_pos, room.y_pos, geo_bounds=_geo,
                           render_bounds=render_bounds)
    if rcams is not None:
        sh1x["cameras"] = rcams
    pa = _room_prop_anims(room.name)
    if pa:
        sh1x["propAnims"] = pa
    # v36: the TV screen paint tables (the tvNoise rooms — MAP4_S03's area)
    tvp = _tv_paint_extras(room, resolver, report)
    if tvp is not None:
        sh1x["tvPaint"] = tvp
    # v37: the WATER FLOOR palette (the slot-0 CLUT row 0 the DWAVE floor
    # redirect reads the live tile's 4bpp nibbles through)
    wfl = _room_water_floor(room, resolver, report)
    if wfl is not None:
        sh1x["waterFloor"] = wfl
    # v39: the WATER.TIM effect texture (the school Water rooms — the
    # stream surface + droplet + spray sprites sample it; water.c)
    if env_fx.get("effectTexFlag") == "Water":
        wtx = _room_water_tex(room.name, resolver, report)
        if wtx is not None:
            sh1x["waterTex"] = wtx
    # W77: the FIRE.TIM effect texture (the Fire-family rooms — MAP1_S05
    # Fire|Ef, MAP3_S05/MAP4_S01 Fire; fire.c samples the 128x136 sheet
    # uploaded at VRAM (832,120)). Absent -> the consumer's documented
    # procedural fallback sheet (the graceful no-op contract).
    if "Fire" in (env_fx.get("effectTexFlag") or ""):
        ftx = _room_fire_tex(room.name, resolver, report)
        if ftx is not None:
            sh1x["fireTex"] = ftx
    # W87-G: the GLASS/ACID/SMOKE effect-texture sheets — the fireTex
    # contract for the three families the W77 emission skipped (the
    # consumer parses all three — W82 glass / W83 acid+smoke — but no
    # emitter existed; 0/288 shipped GLBs carry them). The gate is the
    # room's overlay binding (SH1X.env.overlay — the consumer's own
    # family gate): the glass MAP0_S01 rooms carry the envEffects Glass
    # flag (env_effects.c:130-135) and MAP7_S01 reloads GLASS.TIM in the
    # Nowhere window-break cutscene (map7_s01_2.c:905); MAP4_S03 loads
    # BLOOD.TIM in the Twinfeeler fight (map4_s03.c:1840-1849) and
    # MAP4_S05 through the env Blood row (env_effects.c:160-162 +
    # 220-222); the smoke family (MAP1_S01 / MAP6_S04) reads the
    # boot-loaded BLD.TIM (b_konami.c:43 -> env_effects.c:125-128).
    _ov = (renv or {}).get("overlay")
    if env_fx.get("effectTexFlag") == "Glass" or _ov == "MAP7_S01":
        gtx = _room_glass_tex(room.name, resolver, report)
        if gtx is not None:
            sh1x["glassTex"] = gtx
    if _ov in ("MAP4_S03", "MAP4_S05"):
        atx = _room_acid_tex(room.name, resolver, report)
        if atx is not None:
            sh1x["acidTex"] = atx
    if _ov in ("MAP1_S01", "MAP6_S04"):
        stx = _room_smoke_tex(room.name, resolver, report)
        if stx is not None:
            sh1x["smokeTex"] = stx
    # W149: the UFO family's ENBAN.TIM effect sheet — the fireTex contract
    # for the five Channeling-Stone overlays (ufo.c:10-11). The gate is the
    # room's OWN overlay binding (SH1X.env.overlay — the consumer's own
    # family gate, exactly the acid/smoke overlay-binding law; the <ufo>
    # propAnims manifest rows attach area-wide, so gating on them would
    # waste the payload on every SU/SPU/RSR/RSU/ER room of the tag).
    if _ov in ("MAP1_S03", "MAP4_S05", "MAP5_S01", "MAP6_S01", "MAP6_S02"):
        utx = _room_ufo_tex(room.name, resolver, report)
        if utx is not None:
            sh1x["ufoTex"] = utx
    # W95: the ambient audio (the per-map VAB + the W95-R5 per-room bed
    # with lossless PCM16 WAV payloads). Emitted for EVERY room (the
    # bed may be an empty list — a valid, important answer); absent only
    # when the table is missing or --audio none.
    aud = _room_audio(room.name, resolver, report)
    # W106: the cutscene-audio blocks ride INSIDE the audio dict
    # (audio.cutscenes[NAME] — the DMS corpus whose authored room is this
    # room; the decomp truth: the cutscene's own overlay song + driver
    # SFX timeline). Emitted through the ripper's own voice/bg machinery.
    cs = _cutscene_audio(room.name, resolver, report)
    if cs is not None:
        if aud is None:
            aud = {"bed": [], "events": [],
                   "src": "cutscene-audio only (the ambient table row is "
                          "absent — see gen_audio_table.py)"}
        aud["cutscenes"] = cs
    if aud is not None:
        sh1x["audio"] = aud
    # userLight defaults: the engine's flashlight attribs (Game_Flashlight
    # AttribsSet effects.c:210-218) — consumers may override everything;
    # the PoC's standing directive (light rides the CAMERA) is the default
    # consumer behavior, so only the verbatim constants ride here.
    sh1x["userLight"] = {
        "mode": "Spot",
        "localOffset": [-0.08, -0.28, 0.12],   # meters, engine frame
        "rotation": [-15.0, 0.0, 0.0],          # degrees (pitch, yaw, roll)
        "intensityDefault": 1.0,                # g_SysWork.lightIntensity
        "ramp": {"ratePerSec": 4.0, "range": [0, 4096],
                 "units": "Q12; WorldEnv_Update effects.c:417-426"},
        "dayModes": "never Spot EXCEPT field_16==3 overlays: ER03FD/"
                    "SU00FF carry preset pair {9,9} (D_800A9F98, "
                    "effects.c:28/257-259) and preset 9 IS Spot "
                    "(map_info.c table idx 9, spotLightIntensity "
                    "Q12(1.8)) — isFlashlightUnavailable is set for "
                    "{9,9} (effects.c:342-349) but the day/flashlight-off "
                    "state stays Spot (WorldEnv_Update blends current "
                    "from transition[0], effects.c:454)",
        "src": "Game_FlashlightAttribsSet effects.c:210-218; "
               "WorldEnv_Update effects.c:417-426",
    }
    for pi, br in enumerate(room.model_buffer_raws):
        buf = {
            "modelInstanceCount": br[0],
            "billboardInstanceCount": br[1],
            "subchunkCount": br[2],
            "pad": br[3],
            "minX": s16(br, 4), "maxX": s16(br, 6),
            "minZ": s16(br, 8), "maxZ": s16(br, 10),
            "modelInstancesOff": u32(br, 12),
            "billboardInstancesOff": u32(br, 16),
            "subchunkRangesOff": u32(br, 20),
            "instances": [], "billboards": [], "subchunkRanges": [],
            "raw": _b64(br),
        }
        for inst in room.instances:
            if inst.group != pi:
                continue
            buf["instances"].append({
                "objIdx": inst.obj_idx,
                "rt": list(inst.rt),
                "pad": struct.unpack_from("<H", inst.raw, 22)[0],
                "t": list(inst.t),
                "raw": _b64(inst.raw),
            })
        for k, r in enumerate(room.billboard_raws.get(pi, ())):
            x, y, z, w = struct.unpack_from("<4h", r)
            buf["billboards"].append(
                {"offset": [x, y, z], "idx": w, "raw": _b64(r)})
        for r in room.subchunk_raws.get(pi, ()):
            buf["subchunkRanges"].append(
                {"minX": s16(r, 0), "maxX": s16(r, 2),
                 "minZ": s16(r, 4), "maxZ": s16(r, 6), "raw": _b64(r)})
        sh1x["modelBuffers"].append(buf)
    # ---- referenced TIMs, whole-file verbatim --------------------------
    texs = []
    for name in sorted(report["tex_ok"]):
        tim = report["tim_cache"].get(name)
        if tim is not None and getattr(tim, "data", None):
            texs.append({"name": name, "size": len(tim.data),
                         "sha256": hashlib.sha256(tim.data).hexdigest(),
                         "tim": _b64(tim.data)})
    sh1x["textures"] = texs
    # ---- derived render constants (redundant, documented) ---------------
    sh1x["render"] = {
        "otShift": 1,
        "otBaseOfFlagB1": dict(PlmObject.OT_BASE_OF_FLAG_B1),
        "mapCell": MAP_CELL, "scale": SCALE,
        "addOrder": ("modelOrder[subcell range] -> buffers in list order -> "
                     "instances in order, then billboards; meshes in PLM "
                     "order; packs in pack order (WorldMap_Draw, "
                     "world_map.c:1349-1447)"),
        "quadBucket": ("ot_base + (MAX vertex SZ Q8 >> 3)  [otShift 1: "
                       "((maxZ >> 1) >> 2)]; <=32 -> 32; > farCull -> "
                       "skip (farCull = the isFogEnabled-gated MIN below)"),
        "farCullQ8": 0x79C << 3,
        # engine Gfx_MeshDraw (bodyprog_80056D8C.c:61-70):
        # isFogEnabled ? MIN(0x79C<<(otShift+2), fog.far)
        #              : 0x79C<<(otShift+2) — the MIN is fog-gated
        "semiTransBit": "pack byte @7 bit 7 (engine prim->bits1.flags & (1<<15))",
    }
    return sh1x


def _sh1x_plm_objects(plm):
    """Every s_ModelHeader in FILE order (duplicates included — the SH1X
    verbatim contract; `objects`-by-name drops later duplicates)."""
    out = []
    for o in plm.all_objects:
        out.append({
            "name": o.name, "meshCount": len(o.meshes),
            "vertexOffset": o.vertex_offset,
            "normalOffset": o.normal_offset,
            "flagsByte": o.d_flag,
            "fieldB0": o.flag_b0, "fieldB1": o.flag_b1,
            "fieldB4": o.flag_b4, "unkB6": o.unk_b6,
            "otBase": o.ot_base,
            "meshes": [
                {"primitiveCount": len(mesh.packs),
                 "vertexCount": len(mesh.verts),
                 "normalCount": len(mesh.normals_a),
                 "unkCount3": len(mesh.slot_vertex),
                 "vertsXY": [list(v) for v in mesh.verts_xy],
                 "vertsZ": list(mesh.verts_z),
                 "normals": [{"nx": n[0], "ny": n[1], "nz": n[2],
                              "slotCount": n[3]} for n in mesh.normals_a],
                 "slots": list(mesh.slot_vertex),
                 "packs": [
                     {"u0": p.uv[0][0], "v0": p.uv[0][1], "cba": p.cba,
                      "u1": p.uv[1][0], "v1": p.uv[1][1],
                      "b6": p.b6, "b7": p.b7,
                      "texIdx": p.tex_num, "semiTransparent": p.stp,
                      "u2": p.uv[2][0], "v2": p.uv[2][1],
                      "u3": p.uv[3][0], "v3": p.uv[3][1],
                      "faces": list(p.faces),
                      "normalSlots": list(p.normal_slots),
                      "raw": _b64(struct.pack(
                          "<BBH8B4B4B",
                          p.uv[0][0], p.uv[0][1], p.cba,
                          p.uv[1][0], p.uv[1][1],
                          p.b6, p.b7,
                          p.uv[2][0], p.uv[2][1],
                          p.uv[3][0], p.uv[3][1],
                          p.faces[0], p.faces[1], p.faces[2], p.faces[3],
                          p.normal_slots[0], p.normal_slots[1],
                          p.normal_slots[2], p.normal_slots[3]))}
                     for p in mesh.packs],
                 "headerRaw": _b64(mesh.header_raw)}
                for mesh in o.meshes],
            "headerRaw": _b64(o.header_raw)})
    return out


def _sh1x_collision(room):
    c = room.collision
    if c is None:
        return None
    return {
        "positionX": c.position_x, "positionZ": c.position_z,
        "counts": {"splitV": c.n_split_v, "surface": c.n_surface,
                   "polygon": c.n_polygon, "cylinder": c.n_cylinder},
        "splitVertices": [{"x": v[0], "y": v[1], "z": v[2],
                           "raw": _b64(struct.pack("<3h", *v))}
                          for v in c.split_vertices],
        "surfaces": [dict(s, raw=_b64(s["raw"])) for s in c.surfaces],
        "polygons": [dict(p, raw=_b64(p["raw"])) for p in c.polygons],
        "cylinders": [dict(y, raw=_b64(y["raw"])) for y in c.cylinders],
        "cellSize": c.cell_size,
        "cellCountX": c.cell_count_x, "cellCountZ": c.cell_count_z,
        "shapeAllocs": [list(a) for a in c.shape_allocs],
        "shapeLutSize": c.shape_lut_size,
        "surfaceLutSize": c.surface_lut_size,
        "shapeLut": list(c.shape_lut),
        "surfaceLut": list(c.surface_lut),
        "shapePassCounter": c.shape_pass_counter,
        "stampBuffer": list(c.stamp_buffer),
        "headerRaw": _b64(c.header_raw),
        "blockRaw": _b64(room.collision_raw),
    }


def _sh1x_plm(plm):
    return {
        "magic": u16(plm.header_raw, 0),
        "version": plm.header_raw[1],
        "isLoaded": plm.header_raw[2],
        "texNameOff": u32(plm.header_raw, 4),
        "objNum": plm.header_raw[8],
        "pad": list(plm.header_raw[9:12]),
        "objStartOff": u32(plm.header_raw, 12),
        "orderOff": u32(plm.header_raw, 16),
        "order": list(plm.order_raw),
        "trailingRaw": _b64(plm.trailing_raw),
        "materials": [
            {"name": r[:8].decode("ascii", "replace").rstrip("\x00"),
             "texPtr": u32(r, 8), "fieldC": r[12], "fieldD": r[13],
             "fieldE": r[14], "fieldF": r[15],
             "field10": u16(r, 16), "field12": u16(r, 18),
             "uv14": [r[20], r[21]], "uv16": [r[22], r[23]],
             "raw": _b64(r)}
            for r in plm.tex_raws],
        "objects": _sh1x_plm_objects(plm),
        "headerRaw": _b64(plm.header_raw),
    }


def export_room(room, resolver, out_dir, include_unused=False, builder=None,
                known_rooms=None):
    """Export one room to <name>.glb (default) or append it into a shared
    whole-map builder (--whole-map mode).

    When `builder` is given, NO file is written by this call: the room's
    scene-root nodes are re-parented under ONE new root node named exactly
    `room.name` (identity transform - vertices already carry absolute
    map-grid world coordinates, engine CHUNK_SIZE=10240 semantics), the report
    counters describe this room's contribution (per-room deltas with the
    same meaning as a per-room file), and the caller writes the combined
    <PREFIX>_MAP.glb.  Returns a report dict.
    """
    shared = builder is not None
    report = {
        "room": room.name, "path": room.path,
        "grid_pos": [room.x_pos, room.y_pos],
        "problems": list(room.problems),
        "repairs": [], "repairs_degenerate_quads": 0, "repairs_zero_normals": 0,
        "tex_variants": {}, "tim_cache": {}, "tex_assignments": {},
        "tex_referenced": set(), "tex_ok": set(), "tex_missing": set(),
        "instances": 0, "meshes": 0, "vertices": 0, "triangles": 0,
        "skipped_instances": [], "imported_objects": [],
        "degraded": False, "degradation_reasons": [],
    }
    if not shared:
        builder = GltfBuilder()
    # builder-state snapshots: per-room deltas in shared mode; in per-room
    # mode all snapshots are 0 so the values are identical to before
    # (stats["meshes"] always equals len(json["meshes"]))
    s_meshes = builder.stats["meshes"]
    s_prims = builder.stats["primitives"]
    s_mats = len(builder.json["materials"])
    s_imgs = len(builder.json["images"])
    s_texs = len(builder.json["textures"])
    s_nodes = len(builder.json["nodes"])
    s_roots = len(builder.json["scenes"][0]["nodes"])
    name_counts = {}
    ledger_by_key = {(r["room"], r["ref"].upper(), r["source"]): r
                     for r in resolver.object_ledger}
    imported_seen = {}
    # billboard foliage clusters (engine Gfx_BillboardDraw rings; generated
    # from the unk1/field_10 anchor table, NOT from the PLM LEAF objects -
    # see parse_ipd evidence block).  v10: textured with the REAL engine
    # texture - --leaf-texture PNG override first, else the auto-discovered
    # TIM/BG_ETC.TIM (filetable 1799, engine window + CLUT row 2) through
    # the standard resolver; only when neither exists are they DROPPED with
    # a loud per-anchor report (leaf_billboards_dropped) - never silently,
    # and with NO LEAVES.TIM fallback.
    leaf_texture = None
    leaf_path = getattr(resolver, "leaf_texture_path", None)
    if leaf_path:
        try:
            with open(leaf_path, "rb") as f:
                leaf_png = f.read()
        except OSError as e:
            raise RuntimeError(
                f"--leaf-texture: cannot read {leaf_path!r}: {e}") from e
        leaf_texture = {"png": leaf_png,
                        "source": f"--leaf-texture {leaf_path}",
                        "status": "user_supplied"}
    else:
        # lazily discover+decode BG_ETC.TIM once per resolver (cached)
        cache = getattr(resolver, "_leaf_texture_cache", False)
        if cache is False:
            cache = resolver.load_leaf_texture()
            resolver._leaf_texture_cache = cache
        leaf_texture = cache
    # ---- v11: THE ENGINE ADD ORDER (WorldMap_Draw, world_map.c:1349-1399) --
    # For each model buffer (pos group) in FILE order — measured identical to
    # the engine's modelOrderList order inside every subcell range (all 25
    # ranges ascending) — emit the buffer's INSTANCES (file order), THEN the
    # buffer's BILLBOARD anchors (world_map.c:1378 runs the field_10 loop
    # after the instance loop of the same buffer).  Ordering-table ties
    # resolve LIFO in the consumer, so this add order IS the layering; v10
    # emitted ALL billboards FIRST (inverting billboard-vs-mesh ties) and all
    # instances in one flat pass (identical relative order to this code for
    # instances, but wrong for billboards).
    inst_by_group = {}
    for inst in room.instances:
        inst_by_group.setdefault(inst.group, []).append(inst)
    emit_groups = sorted(set(list(inst_by_group.keys()) +
                             list(room.buffer_billboards.keys())))
    report["draw_order"] = {
        "policy": ("engine WorldMap_Draw order: per model buffer (file "
                   "order = the modelOrderList's ascending order in every "
                   "subcell range, measured), instances first, then that "
                   "buffer's billboard anchors; meshes in PLM order, packs "
                   "in pack order"),
        "groups_emitted": list(emit_groups),
        "order_problems": list(room.order_problems),
        "model_order_count": room.order_count,
        "model_order": list(room.model_order),
        "subcell_table": {f"({z},{x})": list(v)
                          for (z, x), v in sorted(room.subcell_table.items())},
        "buffer_subcells": {str(b): [list(s) for s in subs]
                            for b, subs in sorted(room.buffer_subcells.items())},
    }
    report["problems"].extend(
        f"draw order: {p}" for p in room.order_problems)
    # ---- SH1X v14: NO LAYER SEPARATION ---------------------------------
    # The v12/v13c z-offset recession pass (1-3 PS1 units along the winner
    # normal) is REMOVED: it mutated authored geometry and left visible
    # seams at room corners (user report, white background).  The correct
    # contract: geometry at AUTHORED positions (stock glTF viewers render
    # the room as-is, z-buffer quirks included), and the ENGINE-EXACT
    # painter consumer reads the verbatim SH1X extras below — reproducing
    # WorldMap_Draw/Gfx_MeshDraw ordering-table semantics bit-identically
    # with zero geometry mutation.
    layer_offsets, layer_info = None, {"disabled": True, "reason": (
        "v14: removed — geometry stays authored; the engine-exact consumer "
        "paints from SH1X extras (OT bases + add order + buckets), not "
        "from depth-separated geometry")}
    report["layer_separation"] = layer_info
    inst_key_of = {id(inst): i for i, inst in enumerate(room.instances)}
    # ---- v11: PLM object render flags (s_ModelHeader byte @11) + the
    # consumer cross-check.  field_B_1 selects the ordering-table section
    # base (func_80057090 -> func_800571D0: 0->2, 1->0, 2->4, 3->33, 4->66,
    # 5->99).  The consumer (fog_poc.c) maps model NAMES to field_B_1 via a
    # hardcoded table (IPD_MODEL_LAYERS); every mismatch between the TRUE
    # PLM byte and that table is a layering defect in the rendered
    # wallpaper — reported loudly here so the two never silently diverge.
    plm_flags, flag_problems = [], []
    seen_objs = {}
    for inst in room.instances:
        lib = inst.resolved_lib if inst.resolved_lib is not None else (
            room.plm if inst.source == "ipd" else room.glb)
        if lib is None:
            continue
        obj = lib.objects.get(inst.lookup_name)
        if obj is None or inst.lookup_name in seen_objs:
            continue
        seen_objs[inst.lookup_name] = True
        entry = {
            "object": inst.lookup_name, "library": lib.source_name,
            "flags_byte": obj.d_flag, "field_B_0": obj.flag_b0,
            "field_B_1": obj.flag_b1, "ot_base": obj.ot_base,
            "field_B_4": obj.flag_b4, "unk_B_6": obj.unk_b6,
        }
        # v48 RIP-7 (D4-2): the consumer's stale name-table cross-check is
        # removed (see the CONSUMER_IPD_MODEL_LAYERS removal note above) —
        # the verbatim PLM flags stay in the entry; the authoritative
        # layering contract is the per-node extras.ot_base emission.
        if obj.flag_b0 or obj.flag_b4 or obj.unk_b6:
            if obj.flag_b4 in (1, 2, 3):
                # the WATER family — exported with the class contract since
                # v45 (B4 1/3: waterLive subtractive live-tile floors) and
                # v46-2 (B4 2: waterAdd additive 4bpp-CLUT glow floors —
                # func_80059E34 case 2); the material extras carry the
                # verbatim engine draw spec.
                flag_problems.append(
                    f"object {inst.lookup_name!r}: water-family "
                    f"s_ModelHeader flags (B0={obj.flag_b0} B4="
                    f"{obj.flag_b4}) — the engine draws it through "
                    f"func_80059D50/func_80059E34 "
                    f"({'waterLive (subtractive live tile)' if obj.flag_b4 != 2 else 'waterAdd (additive CLUT glow)'}); "
                    f"exported with the class contract in the material "
                    f"extras (NOT the standard path)")
            else:
                flag_problems.append(
                    f"object {inst.lookup_name!r}: nonstandard "
                    f"s_ModelHeader flags (B0={obj.flag_b0} B4="
                    f"{obj.flag_b4} unk_B6={obj.unk_b6}) — the engine would "
                    f"use an alternate transform/draw path (func_8005A21C / "
                    f"func_80059D50); exported via the standard path, "
                    f"deviation reported")
        plm_flags.append(entry)
    report["plm_object_flags"] = {
        "semantics": ("s_ModelHeader byte @11 bitfield (decomp "
                      "formats/model.h): bit0 field_B_0 (alternate transform "
                      "path), bits1-3 field_B_1 (the ORDERING-TABLE SECTION "
                      "BASE selector — func_80057090/func_800571D0: "
                      "0->2, 1->0, 2->4, 3->33, 4->66, 5->99), bits4-5 "
                      "field_B_4 (alternate draw path), bits6-7 unknown"),
        "objects": plm_flags,
        "problems": flag_problems,
        "node_extras_emitted": ("every instance/mesh node carries glTF "
                                "extras {ot_base, field_B_1} with the TRUE "
                                "engine section base from this table; "
                                "billboard nodes carry ot_base 0 "
                                "(Gfx_BillboardDraw adds with no base). A "
                                "consumer reads extras.ot_base instead of a "
                                "hardcoded per-room model-name table"),
    }
    report["problems"].extend(flag_problems)
    for g in emit_groups:
        for inst in inst_by_group.get(g, ()):
            lib = inst.resolved_lib if inst.resolved_lib is not None else (
                room.plm if inst.source == "ipd" else room.glb)
            obj = lib.objects.get(inst.lookup_name) if lib is not None else None
            if obj is None:
                # ---- explicit, loud skip (never silent) ----
                lrec = ledger_by_key.get((room.name, inst.obj_name.upper(),
                                          inst.source), {})
                skip = {
                    "room": room.name, "context": inst.context,
                    "object": inst.obj_name, "source": inst.source,
                    "expected_asset": "PLM object " + (
                        "in the IPD's embedded PLM" if inst.source == "ipd"
                        else f"in {room.name[:-4]}_GLB.PLM"),
                    "expected_library": lrec.get("expected_library"),
                    "archives_scanned": lrec.get("archives_scanned"),
                    "folders_scanned": lrec.get("folders_scanned"),
                    "candidates_considered": lrec.get("candidates"),
                    "resolution_status": lrec.get("status"),
                    "reason": lrec.get("reason") or "object not present in its library",
                    "tree_evidence": lrec.get("tree_evidence"),
                    "role_assessment": _role_assessment(
                        [i for i in room.instances
                         if i.obj_name == inst.obj_name]),
                    "materiality": ("geometry for this reference is absent from "
                                    "every provided source; visual accuracy of the "
                                    "room is reduced where the instances stand"),
                }
                report["skipped_instances"].append(skip)
                if not report["degraded"]:
                    report["degraded"] = True
                reason = (f"object {inst.obj_name!r} unresolved: "
                          f"{lrec.get('reason') or 'not in its library'}")
                if reason not in report["degradation_reasons"]:
                    report["degradation_reasons"].append(reason)
                # marker node at the exact intended transform (no fabricated
                # geometry: an empty, clearly-named node for scene inspection)
                builder.add_node(f"MISSING_OBJECT_{inst.obj_name}", None, None)
                builder.json["nodes"][-1]["matrix"] = _instance_marker_matrix(room, inst)
                continue
            if inst.resolved_lib is not None:
                ilrec = ledger_by_key.get(
                    (room.name, inst.obj_name.upper(), inst.source), {})
                imp = imported_seen.setdefault(inst.obj_name, {
                    "object": inst.obj_name, "imported_from": inst.resolved_from,
                    "instances": 0, "strategy": ilrec.get("strategy"),
                    "reason": ilrec.get("reason")})
                imp["instances"] += 1
            report["instances"] += 1
            mesh_pack_offsets = {}
            mesh_indices = build_instance_meshes(room, inst, lib, resolver,
                                                 builder, report,
                                                 layer_offsets=None,
                                                 inst_key=inst_key_of[id(inst)],
                                                 out_mesh_pack_offsets=None)
            if not mesh_indices:
                continue
            n = name_counts.get(inst.obj_name, 0)
            name_counts[inst.obj_name] = n + 1
            node_name = inst.obj_name if n == 0 else f"{inst.obj_name}#{n}"
            if inst.resolved_lib is not None:
                node_name = f"{node_name}@{os.path.basename(inst.resolved_from)}"
            # per-model OT section base from the object's OWN PLM header
            # (engine func_80057090 -> func_800571D0), emitted as node extras
            obj_meta = None
            obj = lib.objects.get(inst.lookup_name)
            if obj is not None:
                # SH1X node extras: derived references into the scene-level
                # SH1X container (kept for loader convenience; redundant by
                # design — see docs/SH1X_EXTRAS_SCHEMA.md)
                obj_meta = {
                    "ot_base": obj.ot_base, "field_B_1": obj.flag_b1,
                    "SH1X": {
                        "room": room.name, "buffer": inst.group,
                        "object": inst.obj_name,
                        "plm_object": (room.plm.obj_order.index(inst.obj_name)
                                       if inst.obj_name in room.plm.obj_order
                                       else -1),
                        "objIdx": inst.obj_idx,
                        # v48 RIP-8 (D4-5): add_seq DROPPED — the consumer
                        # parses it (sh1_sh1x_ot.c:107 jint -> item.addSeq :139)
                        # but NEVER reads item.addSeq (3 occurrences in all
                        # of fog_poc.c: the struct decl + two assignments); the
                        # draw order is reproduced structurally by the emission
                        # order (sh1x["render"]["addOrder"]). Write-only field.
                    },
                }
            mesh_nodes = [builder.add_node(f"{node_name}_m{j}", mi, root=False,
                                           extras=dict(obj_meta) if obj_meta else None)
                          for j, mi in enumerate(mesh_indices)]
            builder.add_node(node_name, None, mesh_nodes, extras=obj_meta)

        # ---- this buffer's billboard anchors (engine: the field_10 loop
        # runs AFTER the instance loop of the SAME buffer)
        anchors = room.buffer_billboards.get(g)
        if anchors:
            bb = build_billboard_meshes(room, builder, report, leaf_texture,
                                        anchors=anchors)
            for j, mi in enumerate(bb):
                # engine Gfx_BillboardDraw: AddPrim at org[z>>otShift] with
                # NO section base - billboards ride the base-0 OT section
                builder.add_node(f"BILLBOARDS_g{g}_{j}", mi,
                                 extras={"ot_base": 0, "billboard": True})
    if include_unused and room.unplaced:
        # v27.2: posed-emission objects (fans, rattling doors, the chain-door
        # set, the wheelchair, park rides, the beans) are UNPLACED models —
        # --include-unused used to double-emit them (an UNUSED_ node at the
        # origin PLUS the posed node). Skip every name the posed emission
        # below will emit.
        try:
            _pa_skip = _room_prop_anims(room.name)
        except Exception:
            _pa_skip = []
        _posed_names = set()
        for _pe in _pa_skip:
            _pn = _pe.get("object", "")
            if _pn and not _pn.startswith("<"):
                _posed_names.add(_pn.upper())
            for _opn in _pe.get("objectPerInst") or []:
                _posed_names.add(str(_opn).upper())
        unused_children = []
        for un in room.unplaced:
            if un.upper() in _posed_names:
                continue                    # v27.2: posed below, not UNUSED_
            obj = room.plm.objects.get(un)
            if obj is None or not obj.meshes:
                continue
            fake = Instance(un, "ipd", (0x1000, 0, 0, 0, 0x1000, 0, 0, 0, 0x1000),
                            (0, 0, 0), "unused")
            mi = build_instance_meshes(room, fake, room.plm, resolver, builder, report)
            if mi:
                umeta = {"ot_base": obj.ot_base, "field_B_1": obj.flag_b1}
                mesh_nodes = [builder.add_node(f"UNUSED_{un}_m{j}", m, root=False,
                                               extras=umeta)
                              for j, m in enumerate(mi)]
                unused_children.append(builder.add_node(f"UNUSED_{un}", None,
                                                        mesh_nodes, extras=umeta))
        if unused_children:
            builder.json["nodes"].append({"name": "UNPLACED_MESHES",
                                          "children": unused_children})
            builder.json["scenes"][0]["nodes"].append(len(builder.json["nodes"]) - 1)

    # ---- v27: POSED EMISSION of unplaced animated WorldObjects -----------
    # The engine's animated props (fans, rattling doors, the chain-door set,
    # the wheelchair, park rides) are NOT IPD instances: map overlay C code
    # adds them per frame via WorldObjects_Add with an authored pose
    # (ANIMS_MAPLINK evidence). Their MODELS sit unplaced in the room's
    # embedded PLM or a sibling library. This block emits each catalog
    # propAnims entry's object as REAL geometry:
    #   * local-space meshes (identity rt, t = -chunkOrigin => local verts)
    #   * glTF node translation = the engine WorldObject pos (axis map
    #     (x, -y, -z)), NO rotation: the consumer applies the driver's rot0
    #     and live rotation exactly like WorldObjects_Draw composes one
    #     matrix from the full rot each frame (fog_poc sh1x_anim_apply).
    # Objects already placed as room instances animate through the normal
    # name bind and are NOT re-emitted. Poses with no known position (table
    # refs whose values are not in the decomp repo) are skipped loudly.
    try:
        _pa = _room_prop_anims(room.name)
    except Exception as ex:                          # never break the export
        _pa = []
        report["problems"].append(
            f"{room.name}: propAnims emission skipped ({ex})")
    _placed_upper = {n.upper() for n in room.plm.obj_order
                     if n not in room.unplaced} if room.plm else set()
    # v40 (audit B-F4): the per-OBJECT emitted-instance counter — a SECOND
    # catalog ENTRY with the same object name (the DOR2_HID closed/open
    # pair, HU00FF) previously emitted animInst 0 again, so the engine's
    # bind merged both posed node groups into ONE bound to the FIRST
    # entry (the gated variant's pose never applied). Continuing the
    # numbering per object name gives each entry its own bind group
    # (the '#N' node suffix + animInst the bind groups by).
    _emitted_inst = {}
    for _e in _pa:
        _obj_name = _e.get("object", "")
        if (not _obj_name or _obj_name.startswith("<")
                or (not isinstance(_e.get("pos"), (list, str))
                    and not isinstance(_e.get("posPerInst"), list))):
            continue                    # <light>/<ripples>/None: manifest
        if _obj_name.upper() in _placed_upper:
            continue                    # placed: the bind drives it
        # ---- locate the model (this room's PLM, else the PlmIndex ladder) --
        _lib = None
        _lname = _obj_name
        _opi = _e.get("objectPerInst")
        if room.plm:
            for _n in room.plm.obj_order:
                if _n.upper() == _obj_name.upper():
                    _lib, _lname = room.plm, _n
                    break
        if _lib is None and resolver is not None and resolver.plm_index:
            _cands = resolver.plm_index.by_name.get(_obj_name.upper()) or []
            if _cands:
                _cands = sorted(_cands,
                                key=lambda r: (r["in_archive"],
                                               len(r["label"]), r["label"]))
                _lib, _lname = _cands[0]["lib"], _obj_name
        if _lib is None:
            report.setdefault("prop_anim_unemitted", []).append({
                "object": _obj_name, "reason":
                "model not present in any scanned PLM/IPD (geometry absent "
                "from the provided sources)"})
            continue
        _obj = _lib.objects.get(_lname) if _lib is not None else None
        if _obj is None or not _obj.meshes:
            report.setdefault("prop_anim_unemitted", []).append({
                "object": _obj_name, "reason": "model found but empty"})
            continue
        # ---- initial poses (engine t=0) per instance -----------------------
        _poses = _anim_initial_poses(_e)
        if not _poses:
            # v27.2: LOUD skip — table-ref/no-pos entries (sineBob's horse
            # tables, tvNoise's screen tables) previously vanished silently
            report.setdefault("prop_anim_unemitted", []).append({
                "object": _obj_name,
                "reason": "no initial pose data (table refs not in the "
                          "decomp repo — see the entry's data/src fields)"})
            continue
        _mvec = (MAP_CELL * room.x_pos, 0, MAP_CELL * room.y_pos)
        _base_i = _emitted_inst.get(_obj_name.upper(), 0)
        _emitted_inst[_obj_name.upper()] = _base_i + len(_poses)
        for _i, _p in enumerate(_poses):
            # v27.2: per-instance object names (map7_s02 beans: BEAN1_HI..
            # BEAN8_HI — beanObjName[4] = (i >> 1) + '1'). Resolve the
            # INSTANCE's model in the room PLM (exact-case name) so each
            # bean gets ITS geometry, its ot_base and its field_B_1.
            _ilname, _iobj = _lname, _obj
            if isinstance(_opi, list) and _i < len(_opi) and _opi[_i]:
                _in = str(_opi[_i])
                _ilname = _in
                if room.plm:
                    for _n in room.plm.obj_order:
                        if _n.upper() == _in.upper():
                            _ilname = _n
                            break
                _o2 = _lib.objects.get(_ilname) if _lib is not None else None
                if _o2 is not None and _o2.meshes:
                    _iobj = _o2
                else:
                    report.setdefault("prop_anim_unemitted", []).append({
                        "object": _in, "inst": _i,
                        "reason": "per-instance model missing/empty"})
                    continue
            _nname = _obj_name if (_i + _base_i) == 0 else f"{_obj_name}#{_i + _base_i}"
            # NOTE: the Instance carries the PLM OBJECT name (the lookup
            # key); the glTF NODE name gets the #N instance suffix.
            _fake = Instance(_ilname, "ipd",
                             (0x1000, 0, 0, 0, 0x1000, 0, 0, 0, 0x1000),
                             (-_mvec[0], 0, -_mvec[2]), "propAnimPosed")
            if _lib is not room.plm:
                _fake.resolved_lib = _lib
                _fake.resolved_from = getattr(_lib, "source_name", "sibling")
                _fake.resolved_obj_name = _ilname
            _mi = build_instance_meshes(room, _fake, _lib, resolver,
                                        builder, report)
            if not _mi:
                continue
            _meta = {"ot_base": _iobj.ot_base, "field_B_1": _iobj.flag_b1,
                     "animInst": _i + _base_i}
                     # v48 RIP-9 (D4-4): "propAnimPosed": True dropped —
                     # write-only (no reader in ipd2gltf.py, fog_poc.c reads
                     # only animInst :2912 + cutsceneOnly :2913)
            if _e.get("cutsceneOnly"):
                _meta["cutsceneOnly"] = True   # engine-fresh: NOT drawn
            _mn = [builder.add_node(f"{_nname}_m{j}", m, root=False,
                                    extras=dict(_meta))
                   for j, m in enumerate(_mi)]
            _ni = builder.add_node(_nname, None, _mn, extras=_meta)
            # glTF node translation (meters, axis map (x,-y,-z)); NO rotation:
            # the consumer's driver owns the full rotation (rot0 at rest).
            builder.json["nodes"][_ni]["translation"] = [
                float(_p[0]), float(-_p[1]), float(-_p[2])]
            report.setdefault("prop_anim_posed", []).append(
                {"object": _obj_name, "inst": _i,
                 "pos": [float(v) for v in _p],
                 "library": getattr(_lib, "source_name", "embedded")})
    # Geometry-only IPD (pos_num == 0, no object name list): the embedded PLM objects
    # ARE the room content - export them at identity transform + map offset, exactly
    # like the legacy tool does for such files. Deterministic rule, documented.
    if room.pos_num == 0 and not room.instances and room.plm.obj_order:
        report["container_only"] = True
        for name in room.plm.obj_order:
            fake = Instance(name, "ipd", (0x1000, 0, 0, 0, 0x1000, 0, 0, 0, 0x1000),
                            (0, 0, 0), "container")
            mi = build_instance_meshes(room, fake, room.plm, resolver, builder, report)
            if mi:
                cobj = room.plm.objects.get(name)
                cmeta = ({"ot_base": cobj.ot_base, "field_B_1": cobj.flag_b1}
                         if cobj is not None else None)
                mesh_nodes = [builder.add_node(f"{name}_m{j}", m, root=False,
                                               extras=cmeta)
                              for j, m in enumerate(mi)]
                builder.add_node(name, None, mesh_nodes, extras=cmeta)
    if shared:
        # re-parent this room's scene roots under ONE node named after the
        # room: the map scene then has exactly one root per room, identity
        # transform (absolute coordinates are baked into the vertices)
        room_roots = builder.json["scenes"][0]["nodes"][s_roots:]
        del builder.json["scenes"][0]["nodes"][s_roots:]
        report["map_parent_node"] = builder.add_node(room.name, None,
                                                     room_roots)
        # ---- SH1X verbatim extras: whole-map mode stores per-room SH1X
        # containers on the per-room ROOT node's extras (each room is
        # self-contained); the per-room file mode puts the SAME container
        # on scenes[0].extras.SH1X (below). v3: known_rooms = every room
        # of this map (the shared builder's roster) so mapLink neighbors
        # resolve within the combined world.
        room_root_node = builder.json["nodes"][report["map_parent_node"]]
        room_root_node["extras"] = room_root_node.get("extras") or {}
        try:
            # v40 audit (D-F4): whole-map mode crashed with NameError —
            # this line referenced `map_rooms`, a main() LOCAL (verified:
            # `--whole-map THR` on the test corpus = "ERROR ... name
            # 'map_rooms' is not defined", NO map GLB ever written). Use
            # the known_rooms PARAMETER (main() passes input_room_names —
            # every room of this conversion; _room_maplink matches
            # same-tag neighbors only, so the superset is safe and
            # identical to the per-room mode's semantics).
            # W86 (audit c): the room's own RENDERED-geometry XZ rect —
            # the room's subtree AABB (map_room_aabb's own composed-
            # transform union), GLB (x,-y,-z) flipped to decomp. Shapes
            # SH1X.cameras' LOOK gate only (see _room_cameras).
            _rb = None
            _rlo, _rhi, _rm, _rp = map_room_aabb(builder,
                                                 report["map_parent_node"])
            if _rlo is not None:
                _rb = (_rlo[0], _rhi[0], -_rhi[2], -_rlo[2])
            room_root_node["extras"]["SH1X"] = build_sh1x(
                room, resolver, report, known_rooms=known_rooms,
                render_bounds=_rb)
        except Exception as e:
            report["problems"].append(f"SH1X emission failed: {e}")
            raise
        room_meshes = builder.json["meshes"][s_meshes:]
        mats_used = {p["material"] for m in room_meshes
                     for p in m["primitives"] if "material" in p}
        assigned_images = set()
        for mi in mats_used:
            bct = builder.json["materials"][mi].get(
                "pbrMetallicRoughness", {}).get("baseColorTexture")
            if bct is not None:
                assigned_images.add(
                    builder.json["textures"][bct["index"]]["source"])
        # per-room counters, same semantics as a per-room file:
        # materials = distinct materials used by this room's primitives;
        # images = distinct texture variants bound by this room's geometry
        # (in whole-map mode some PNGs are shared with other rooms via
        # content dedup - the count of distinct variants is unchanged)
        report.update({
            "output": None, "bytes": 0,
            "meshes": builder.stats["meshes"] - s_meshes,
            "primitives": builder.stats["primitives"] - s_prims,
            "materials": len(mats_used),
            "images": len(assigned_images),
            "nodes": len(builder.json["nodes"]) - s_nodes,
            "png_conversions": len(builder.json["images"]) - s_imgs,
            # v48 RIP-6 (D3-3): the per-room vertices/triangles were
            # ALWAYS 0 (no writer anywhere — serialized straight into the
            # --report JSON). Same accessor math as the whole-map summary
            # (L8700-8703), over THIS room's mesh range [s_meshes:].
            "vertices": sum(
                builder.json["accessors"][p["attributes"]["POSITION"]]["count"]
                for m in builder.json["meshes"][s_meshes:]
                for p in m["primitives"]),
            "triangles": sum(
                builder.json["accessors"][p["indices"]]["count"] // 3
                for m in builder.json["meshes"][s_meshes:]
                for p in m["primitives"]),
        })
    else:
        out_path = os.path.join(out_dir, f"{room.name}.glb")
        # ---- SH1X verbatim extras on the scene (the room's whole IPD+PLM
        # data, byte-identical; docs/SH1X_EXTRAS_SCHEMA.md).  A stock glTF
        # viewer ignores it; the engine-exact consumer paints from it.
        # v3: known_rooms = the caller-provided input-dir roster (the full
        # grid available to THIS conversion — neighbors not converted are
        # simply absent; consumers probe filenames at runtime anyway).
        scene0 = builder.json["scenes"][0]
        scene0["extras"] = scene0.get("extras") or {}
        # W86 (audit c): the room's own RENDERED-geometry XZ rect — the
        # union world AABB of every scene root (a per-room file carries
        # only this room's nodes), GLB (x,-y,-z) flipped to decomp.
        # Shapes SH1X.cameras' LOOK gate only (see _room_cameras).
        _rb = _scene_room_render_bounds(builder)
        try:
            scene0["extras"]["SH1X"] = build_sh1x(
                room, resolver, report, known_rooms=known_rooms,
                render_bounds=_rb)
        except Exception as e:
            report["problems"].append(f"SH1X emission failed: {e}")
            raise
        # v51 (W80 corpus batch 8): a ZERO-MODEL IPD (modelInfoCount ==
        # modelBufferCount == modelOrderSize == 0, s_IpdHeader
        # include/bodyprog/formats/ipd.h:168-170 — e.g. RSUFF05/RSUFF06,
        # authentic RSU grid filler cells) is a VALID engine chunk that
        # draws nothing: WorldMap_ChunkInit (map.c:659-702, 0x80042C3C)
        # loads it with NO model-count gate and WorldMap_Draw's model walk
        # (map.c:1348) iterates zero times. The GLB must stay LOADABLE for
        # the mapLink runtime probe (a present-but-unloadable neighbor GLB
        # would break seamless streaming, mapLink task 6), so emit ONE
        # identity root node (no mesh) — the consumer loader's "GLB has no
        # scene nodes" rejection is a loader contract, not engine behavior.
        # Non-empty rooms are untouched (the scene already has root nodes).
        if not builder.json["scenes"][0]["nodes"]:
            builder.add_node(
                room.name, None, None, root=True,
                extras={"emptyCell": True,
                        "note": ("zero-model IPD (modelInfoCount == "
                                 "modelBufferCount == modelOrderSize == 0): "
                                 "an authentic empty map cell the engine "
                                 "loads and draws nothing for "
                                 "(WorldMap_ChunkInit map.c:659-702)")})
        size = builder.write_glb(out_path)
        report.update({"output": out_path, "bytes": size,
                       "meshes": builder.stats["meshes"],
                       "primitives": builder.stats["primitives"],
                       "materials": len(builder.json["materials"]),
                       "images": len(builder.json["images"]),
                       "nodes": len(builder.json["nodes"]),
                       "png_conversions": len(builder.json["images"]),
                       # v48 RIP-6 (D3-3): same as the whole-map block above
                       # — the single-room builder's meshes are exactly this
                       # room's ([s_meshes:] == all of them here).
                       "vertices": sum(
                           builder.json["accessors"][p["attributes"]["POSITION"]]["count"]
                           for m in builder.json["meshes"][s_meshes:]
                           for p in m["primitives"]),
                       "triangles": sum(
                           builder.json["accessors"][p["indices"]]["count"] // 3
                           for m in builder.json["meshes"][s_meshes:]
                           for p in m["primitives"])})
    # imported objects (verbatim cross-library geometry) into the report
    report["imported_objects"] = list(imported_seen.values())
    # tex_variants_struct is needed by the reconciliation below - build first
    report["tex_variants_struct"] = [
        {"tex": k[0], "pal_y": k[1], "stp": k[2],
         "h": int(v.shape[0]), "w": int(v.shape[1])}
        for k, v in report["tex_variants"].items()]
    # ---- billboard foliage (unk1 / field_10) table report ----
    # Every unk1 entry of every pos group, its cluster type, and the engine
    # semantics (decomp-verified Gfx_BillboardDraw ring).
    placed = {}
    for e in room.sub_objects:
        if e.get("cluster"):
            placed[e["cluster"]] = placed.get(e["cluster"], 0) + 1
    report["sub_objects"] = {
        "semantics": (
            "unk1 table of IPD_POS_HEADER (decompilation name: "
            "IpdModelBuffer.field_10): unk1_num entries x 8 bytes, each "
            "(s16 x, y, z, w) = one Q8 world-space ANCHOR for an engine-drawn "
            "camera-facing billboard foliage cluster; w selects the cluster "
            "(0 -> Gfx_BillboardDraw type 1: 12-quad tree canopy, 1 -> type 2: "
            "5-quad bush).  Verified against the Silent Hill decompilation "
            "(world_map.c WorldMap_Draw + gfx/billboard_draw.c D_800AE204: "
            "diamond size field_6/field_8 in FULL Q8 units - world half-width "
            "= field_6, per the libgte RotTransPers disassembly - ring "
            "offsets in Q8; bottom vertex at the ring position, apex "
            "2*half_h above).  The PLM libraries' LEAF_1/LEAF_2 triangles are "
            "NOT rendered by this path.  Legacy deviation: the legacy tool "
            "placed one LEAF_1 per TREE02 at the FIRST entry only.  Export "
            "policy (v10): the billboard rings are textured with the REAL "
            "engine texture TIM/BG_ETC.TIM (filetable 1799, loaded at boot "
            "into VRAM page 12 by GameFs_BgEtcGfxLoad; window u[0,63] "
            "v[128,191], CLUT row 2), auto-discovered "
            "by the standard resolver, or a --leaf-texture PNG override; only "
            "when neither is available are the foliage billboards DROPPED and "
            "every dropped anchor reported in leaf_billboards_dropped (there "
            "is NO LEAVES.TIM fallback)."),
        "pos_groups_with_table": sorted({e["group"] for e in room.sub_objects}),
        "entries": [dict(e) for e in room.sub_objects],
        "clusters_by_type": placed,
        # True only when the table had valid entries AND they were exported
        # (False either for empty tables or for the v6 drop policy - the
        # distinguishing evidence is the leaf_billboards_dropped block).
        "billboards_exported": bool(placed) and
        "leaf_billboards_dropped" not in report,
        "unplaced_entries": [e for e in room.sub_objects if not e.get("cluster")],
    }
    # ---- texture count reconciliation: what 'images' vs 'tex ok' MEAN ----
    # (meshes are scoped to THIS room's contribution: [s_meshes:] is all
    #  meshes in per-room mode, so default behavior is byte-identical; in
    #  whole-map mode materials may be shared with earlier rooms - their
    #  indices are correctly included via the material set)
    mats_used = set()
    for mesh in builder.json["meshes"][s_meshes:]:
        for prim in mesh["primitives"]:
            if "material" in prim:
                mats_used.add(prim["material"])
    assigned_images = set()
    for mi in mats_used:
        bct = builder.json["materials"][mi].get(
            "pbrMetallicRoughness", {}).get("baseColorTexture")
        if bct is not None:
            assigned_images.add(
                builder.json["textures"][bct["index"]]["source"])
    img_names = {i: builder.json["images"][i].get("name", "")
                 for i in sorted(assigned_images)}
    rec = report["texture_reconciliation"] = {
        "counters": {
            "tex_ok_distinct_tim_files": len(report["tex_ok"]),
            "tex_missing_distinct_names": len(report["tex_missing"]),
            "images_embedded": len(img_names),
            "images_actively_assigned": len(assigned_images & set(img_names)),
            "images_unused": sorted(img_names[i] for i in
                                     set(img_names) - assigned_images),
            "textures_created": len(builder.json["textures"]) - s_texs,
            "materials_created": len(builder.json["materials"]) - s_mats,
            "materials_used_by_primitives": len(mats_used),
        },
        "explanation": (
            "'tex ok' counts distinct source TIM files resolved and bound; "
            "'images' counts embedded PNGs, one per distinct (texture, "
            "palette row, stp) decoding used by geometry - one TIM can "
            "yield several images when several CLUT rows are referenced; "
            "an image named BILLBOARD_LEAF (present when billboard foliage "
            "anchors exist) is the real engine leaf texture TIM/BG_ETC.TIM "
            "(engine window u[0,63] v[128,191], CLUT row 2; auto-discovered) "
            "or the --leaf-texture override (not a room "
            "TIM); without either, the leaf billboards are dropped and no "
            "such image exists"
            + ("  WHOLE-MAP MODE: materials and PNGs are content-deduplicated "
                "across rooms, so materials_created/images here count THIS "
                "room's contribution; the distinct variant set is identical "
                "to a per-room file."
               if shared else "")),
        "texture_tables": {
            ("embedded" if lib is room.plm else lib.source_name): lib.tex_names
            for lib in ([room.plm, room.glb] if room.glb is not None
                        else [room.plm])},
        "referenced_texture_names": sorted(report["tex_referenced"]),
        "resolved_tim_files": sorted(report["tex_ok"]),
        "missing_tim_files": sorted(report["tex_missing"]),
        "images": [],
    }
    for i, name in img_names.items():
        parts = name.rsplit("_pal", 1)
        tex = parts[0] if parts else name
        pal = parts[1] if len(parts) > 1 else ""
        m_pal = None
        m_stp = False
        dims = None
        if pal:
            tail = pal.split("_")
            try:
                m_pal = int(tail[0])
            except ValueError:
                pass
            m_stp = "stp" in tail
        for v in report.get("tex_variants_struct", []):
            if (v["tex"] == tex and v["pal_y"] == m_pal
                    and bool(v["stp"]) == m_stp):
                dims = [v["w"], v["h"]]
                break
        rec["images"].append({
            "image": name, "source_tim": tex, "pal": m_pal, "stp": m_stp,
            "assigned": i in assigned_images, "dims": dims})
    # tex_variants_struct already built above; record the variant table
    report["texture_reconciliation"]["variants"] = [
        {**v, "image": f"{v['tex']}_pal{v['pal_y']}" + ("_stp" if v["stp"] else "")}
        for v in report["tex_variants_struct"]]
    report["tex_variants"] = {str(k): list(v.shape)
                              for k, v in report["tex_variants"].items()}
    for s in ("tex_referenced", "tex_ok", "tex_missing"):
        report[s] = sorted(report[s])
    report["tim_cache"] = {k: ("ok" if v is not None else "missing")
                           for k, v in report["tim_cache"].items()}
    if report["meshes"] == 0:
        report["problems"].append("empty room: no geometry exported")
    if report["degraded"]:
        report["problems"].append(
            f"{room.name}: {len(report['skipped_instances'])} instance(s) "
            f"skipped because referenced objects are unresolvable - export "
            f"DEGRADED (see skipped_instances)")
    return report


# ---------------------------------------------------------------------------
# whole-map export (--whole-map PREFIX): assembly, overlap & coverage proof
# ---------------------------------------------------------------------------
def room_prefix(stem):
    """Map prefix of a room stem: room names are PREFIX + 4 hex digits
    (signed-cell coordinates), e.g. APU0002 -> APU, THRF9FD -> THR, SC0304
    -> SC.  A stem without a 4-hex-digit tail is its own prefix."""
    if len(stem) > 4 and all(c in "0123456789abcdefABCDEF" for c in stem[-4:]):
        return stem[:-4].upper()
    return stem.upper()


# Max extent (meters) of world-AABB contact between rooms in ADJACENT map
# cells that is still classified as the expected shared-wall / threshold /
# lintel case rather than a suspicious overlap.  Cells are 10240 source
# units = 40.02 m; walls/thresholds are thin structures hugging the cell
# boundary.  Measured on the APU map (see whole-map report): all adjacent-
# cell contacts are below this value.
MAP_BOUNDARY_CONTACT_TOL_M = 1.0


def _gltf_node_local_matrix(nd):
    """One glTF node's local 4x4 (column-major storage -> row-major math),
    the same composition validate_glb's _vl_node_local performs."""
    if "matrix" in nd:
        return np.array(nd["matrix"], dtype=np.float64).reshape(4, 4).T
    tr = nd.get("translation", [0, 0, 0])
    qv = nd.get("rotation", [0, 0, 0, 1])
    sc = nd.get("scale", [1, 1, 1])
    x, y, z, w = qv
    rm = np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
        [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
        [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]],
        dtype=np.float64)
    for c in range(3):
        rm[:, c] *= sc[c]
    M = np.eye(4)
    M[:3, :3] = rm
    M[:3, 3] = tr
    return M


def map_room_aabb(builder, node_idx):
    """Union world AABB (glTF meters) and mesh/prim counts of a room's node
    subtree.  v43 (RIP-3-2): the subtree's node transforms are COMPOSED
    before the union — propAnimPosed nodes carry the world position in the
    node translation while their mesh vertices stay LOCAL (the fake
    instance translation cancels the map offset), so raw POSITION accessor
    min/max are NOT world AABBs for posed nodes (DRU0100 SITAI_NE: local
    x in [-0.828, 0.754] with node translation x=75.0 — the old proof's
    AABB was off by 40.8 m in x-lo).  Each accessor min/max box is pushed
    through the node's composed world matrix (all 8 corners; the
    validate_glb _vl_walk pattern) before unioning.  Baked geometry nodes
    keep identity transforms, so their AABBs are unchanged."""
    nodes = builder.json["nodes"]
    lo = hi = None
    meshes = prims = 0
    stack = [(node_idx, np.eye(4))]
    while stack:
        ni, parent = stack.pop()
        n = nodes[ni]
        M = parent @ _gltf_node_local_matrix(n)
        if "mesh" in n:
            meshes += 1
            for prim in builder.json["meshes"][n["mesh"]]["primitives"]:
                prims += 1
                acc = builder.json["accessors"][prim["attributes"]["POSITION"]]
                mn, mx = acc["min"], acc["max"]
                for cx in (mn[0], mx[0]):
                    for cy in (mn[1], mx[1]):
                        for cz in (mn[2], mx[2]):
                            w = M[:3, :3] @ (cx, cy, cz) + M[:3, 3]
                            if lo is None:
                                lo, hi = [float(w[0]), float(w[1]),
                                          float(w[2])], [float(w[0]),
                                                         float(w[1]),
                                                         float(w[2])]
                            else:
                                for k in range(3):
                                    lo[k] = min(lo[k], float(w[k]))
                                    hi[k] = max(hi[k], float(w[k]))
        for ch in n.get("children", ()):
            stack.append((ch, M))
    return lo, hi, meshes, prims


def _scene_room_render_bounds(builder):
    """W86 (audit c): the room's own RENDERED-geometry XZ rect in the
    DECOMP frame — the union world AABB of every scene[0] root (a per-room
    file carries only this room's nodes; each root is the same
    composed-transform walk map_room_aabb runs), (x, -z)-flipped to the
    decomp frame the camera derivations live in.  None when the scene has
    no POSITION accessors (a zero-model cell — no gate; such a cell ships
    no cameras anyway).  Shapes only SH1X.cameras (the W86 LOOK gate —
    see _room_cameras.render_bounds)."""
    lo = hi = None
    for ri in builder.json["scenes"][0]["nodes"]:
        rlo, rhi, _m, _p = map_room_aabb(builder, ri)
        if rlo is None:
            continue
        if lo is None:
            lo, hi = rlo, rhi
        else:
            for k in range(3):
                lo[k] = min(lo[k], rlo[k])
                hi[k] = max(hi[k], rhi[k])
    if lo is None:
        return None
    return (lo[0], hi[0], -hi[2], -lo[2])


def analyze_map_overlap(prefix, rooms, room_reports, builder, validation):
    """'NO OVERLAPS' correctness proof for a whole-map export.

    (a) cell occupancy: every room must sit on its own signed map cell
        (x_pos, y_pos from the IPD header == file-name digits); two rooms
        on one cell would be STACKED - a loud validation error.
    (b) pairwise world AABBs: for rooms in ADJACENT cells the decisive
        metric is the PENETRATION along the cell-separation axes (x for
        horizontal neighbors, z for vertical, both for diagonal) - i.e. how
        deep the geometry crosses the shared cell boundary.  A shared
        boundary wall/threshold is thin in that direction (measured on the
        APU map: max 0.55 m) while its extent ALONG the wall (up to 36 m)
        is NOT an overlap; penetration beyond MAP_BOUNDARY_CONTACT_TOL_M,
        touching/overlap between NON-adjacent cells, or same-cell stacking
        is flagged loudly with the measured overlap box.
    (c) containment evidence: each room's geometry is expressed in its own
        cell-local source coordinates (corner-origin convention: local
        [0..~10246] per cell - measured geometry extent; the CELL STRIDE is
        the engine's 10240 = Q8(CHUNK_SIZE 40.0f), so rooms may legitimately
        poke a few units into neighbors) with the per-axis poke distances
        beyond the nominal cell, and must live predominantly (>= 50% per
        axis) inside its own cell - a room placed in the wrong cell lands
        almost entirely outside and is flagged.
    Returns the analysis dict (JSON-serializable)."""
    cells = {r.name: (int(r.x_pos), int(r.y_pos)) for r in rooms}
    occupancy = {}
    for name in sorted(cells):
        occupancy.setdefault(cells[name], []).append(name)
    stacked = {f"{c[0]},{c[1]}": names
               for c, names in sorted(occupancy.items()) if len(names) > 1}
    aabbs, local_ext, containment = {}, {}, {}
    cell_m = MAP_CELL * SCALE
    for rep in room_reports:
        lo, hi, _m, _p = map_room_aabb(builder, rep["map_parent_node"])
        aabbs[rep["room"]] = (lo, hi)
        cx, cy = cells[rep["room"]]
        # cell-local source extents (undo the map offset + axis flip):
        # gltf x = (x_local + cell*cx)/256, gltf z = -(z_local + cell*cy)/256
        if lo is not None:
            lx = [lo[0] * 256 - cx * MAP_CELL, hi[0] * 256 - cx * MAP_CELL]
            lz = [-hi[2] * 256 - cy * MAP_CELL, -lo[2] * 256 - cy * MAP_CELL]
            local_ext[rep["room"]] = {
                "x_units": [round(v, 1) for v in lx],
                "z_units": [round(v, 1) for v in lz],
            }
            # containment: majority of each axis' extent inside the own
            # cell rect [0..MAP_CELL] (corner-origin convention; measured
            # room geometry spans up to ~10246 units > the 10240 stride,
            # hence small legitimate pokes);
            # poke = how far geometry reaches beyond the nominal cell
            def _frac(rng):
                inter = min(rng[1], MAP_CELL) - max(rng[0], 0.0)
                return max(0.0, inter) / max(rng[1] - rng[0], 1e-9)
            containment[rep["room"]] = {
                "inside_fraction_x": round(_frac(lx), 4),
                "inside_fraction_z": round(_frac(lz), 4),
                "poke_units": {
                    "x_neg": round(min(lx[0], 0.0), 1),
                    "x_pos": round(max(lx[1] - MAP_CELL, 0.0), 1),
                    "z_neg": round(min(lz[0], 0.0), 1),
                    "z_pos": round(max(lz[1] - MAP_CELL, 0.0), 1)},
            }
    names = sorted(aabbs)
    pairs = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            (lo1, hi1), (lo2, hi2) = aabbs[names[i]], aabbs[names[j]]
            if lo1 is None or lo2 is None:
                continue
            dims = [min(hi1[k], hi2[k]) - max(lo1[k], lo2[k])
                    for k in range(3)]
            if any(d < -1e-9 for d in dims):
                continue          # strictly disjoint
            # boxes touch or overlap (a zero-dim intersection = touching,
            # including fully coincident flat geometry - still a placement
            # fact to classify, never silently ignored)
            touch_only = any(d <= 1e-9 for d in dims)
            c1, c2 = cells.get(names[i]), cells.get(names[j])
            dc = (abs(c1[0] - c2[0]), abs(c1[1] - c2[1]))
            # penetration = overlap along the cell-separation axes only:
            # x (axis 0) for horizontal separation, z (axis 2) for vertical;
            # the extent along a shared boundary WALL (the other axes) is
            # not an overlap (a 36 m long, 0.02 m thick wall is a wall)
            sep_axes = [k for k, d in ((0, dc[0]), (2, dc[1])) if d]
            penetration = max((dims[k] for k in sep_axes), default=0.0)
            extent = max(dims)
            if dc == (0, 0):
                cls, verdict = "STACKED_SAME_CELL", "defect"
            elif touch_only:
                cls = ("ADJACENT_CELL_TOUCH" if max(dc) == 1
                       else "NON_ADJACENT_TOUCH")
                verdict = ("expected-boundary" if max(dc) == 1 else "flagged")
            elif max(dc) == 1:
                if penetration <= MAP_BOUNDARY_CONTACT_TOL_M:
                    cls, verdict = "ADJACENT_CELL_CONTACT", "expected-boundary"
                else:
                    cls, verdict = "ADJACENT_CELL_LARGE_OVERLAP", "flagged"
            else:
                cls, verdict = "NON_ADJACENT_OVERLAP", "flagged"
            pairs.append({
                "room_a": names[i], "room_b": names[j],
                "cell_a": list(c1), "cell_b": list(c2),
                "overlap_dims_m": [round(d, 4) for d in dims],
                "max_extent_m": round(extent, 4),
                "penetration_m": round(penetration, 4),
                "separation_axes": ["x" if k == 0 else "z" for k in sep_axes],
                "class": cls, "verdict": verdict,
            })
    n_contact = sum(1 for p in pairs
                    if p["class"] in ("ADJACENT_CELL_CONTACT",
                                      "ADJACENT_CELL_TOUCH"))
    n_flag = sum(1 for p in pairs if p["verdict"] == "flagged")
    result = {
        "cell_size_m": round(cell_m, 4),
        "tolerance_m": MAP_BOUNDARY_CONTACT_TOL_M,
        "room_cells": {n: list(cells[n]) for n in sorted(cells)},
        "cell_occupancy": {f"{c[0]},{c[1]}": names
                           for c, names in sorted(occupancy.items())},
        "stacked_cells": stacked,
        "room_world_aabbs_m": {n: {"min": [round(v, 3) for v in aabbs[n][0]],
                                    "max": [round(v, 3) for v in aabbs[n][1]]}
                               for n in names if aabbs[n][0] is not None},
        "room_local_extents_source_units": local_ext,
        "room_containment": containment,
        "pairwise_overlaps": pairs,
        "summary": {
            "rooms": len(names),
            "distinct_cells": len(occupancy),
            "stacked_cells": len(stacked),
            "touching_or_overlapping_pairs": len(pairs),
            "adjacent_boundary_contact_pairs": n_contact,
            "flagged_pairs": n_flag,
            "disjoint_pairs": len(names) * (len(names) - 1) // 2 - len(pairs),
            "verdict": (
                "NO OVERLAPS: every room on its own map cell, no stacked "
                "rooms, no flagged pairwise geometry overlaps (touching "
                "or thin contacts only at adjacent-cell boundaries)"
                if not stacked and not n_flag
                else "OVERLAP DEFECTS PRESENT - see stacked_cells / "
                     "pairwise_overlaps"),
        },
    }
    if stacked:
        validation["errors"].append(
            f"{prefix} map: rooms STACKED on shared map cells: {stacked}")
    for p in pairs:
        if p["verdict"] == "flagged":
            validation["warnings"].append(
                f"{prefix} map: {p['class']} between {p['room_a']} "
                f"(cell {p['cell_a']}) and {p['room_b']} (cell {p['cell_b']}): "
                f"overlap {p['overlap_dims_m']} m, boundary penetration "
                f"{p['penetration_m']} m along {p['separation_axes']}")
    for n, c in sorted(containment.items()):
        if c["inside_fraction_x"] < 0.5 or c["inside_fraction_z"] < 0.5:
            validation["warnings"].append(
                f"{prefix} map: {n} (cell {cells.get(n)}) geometry lives "
                f"mostly OUTSIDE its own map cell (inside fractions "
                f"x={c['inside_fraction_x']}, z={c['inside_fraction_z']}) "
                f"- placement suspect")
    return result


def map_coverage(prefix, rooms, tree):
    """Which rooms of this map exist in the input vs the original rip
    (--tree listing).  A partial map is documented loudly, never silently
    presented as complete."""
    have = sorted(r.name for r in rooms)
    orig = []
    if tree is not None:
        for fname in tree.files:
            stem, ext = os.path.splitext(fname)
            if ext.upper() != ".IPD":
                continue
            if room_prefix(stem) == prefix:
                orig.append(stem.upper())
        orig = sorted(set(orig))
    missing = sorted(set(orig) - set(have))
    extra = sorted(set(have) - set(orig))
    if tree is None:
        note = ("completeness unknown: no --tree original-rip listing given "
                f"({len(have)} room(s) exported)")
        complete = None            # unknown, honestly reported as null
    elif not orig:
        note = ("no rooms of this map prefix in the original rip listing "
                "(prefix unknown to the tree) - completeness unknown")
        complete = None
    elif not missing and not extra:
        note = f"complete: all {len(orig)} original-rip rooms present"
        complete = True
    else:
        note = (f"PARTIAL map: {len(missing)} of {len(orig)} original-rip "
                f"rooms are absent from the input directory - the exported "
                f"map covers only the provided material (never silently "
                f"passed off as complete)")
        complete = False
    return {
        "rooms_in_input": have,
        "rooms_in_original_rip": orig,
        "missing_from_input": missing,
        "present_but_not_in_rip_listing": extra,
        "complete": complete,
        "note": note,
        "tree_evidence": ("dir_list.txt (original rip layout)"
                         if tree is not None else
                         "none (--tree not given): completeness unknown"),
    }


# ---------------------------------------------------------------------------
# validation harness (self-audit)
# ---------------------------------------------------------------------------
def validate_glb(path, tex_aliases=None):
    """Structural + semantic self-validation of a GLB file. Returns checks dict.

    tex_aliases: optional mapping {TIM stem UPPER -> set of TIM stems whose
    FILE CONTENT is byte-identical}.  Content-identical TIMs discovered
    under different names (e.g. APU01F.TIM == APUMGR2F.TIM, sha1-equal)
    legitimately share ONE embedded PNG in whole-map exports, so a material
    named after one alias may be bound to an image named after another -
    the binding is still exact.  Without the alias map (per-room default)
    the material-image name check is strict, exactly as in previous
    audited versions."""
    checks = {"path": path, "errors": [], "warnings": []}
    ok = lambda name: checks.setdefault("passed", []).append(name)
    data = open(path, "rb").read()
    if len(data) < 12:
        checks["errors"].append("file < 12 bytes")
        return checks
    magic, ver, total = struct.unpack_from("<III", data, 0)
    if magic != GLTF_MAGIC:
        checks["errors"].append(f"bad magic 0x{magic:X}")
        return checks
    if ver != 2:
        checks["errors"].append(f"glTF version {ver}")
    if total != len(data):
        checks["errors"].append(f"header length {total} != file size {len(data)}")
    ok("container header")
    jlen, jtype = struct.unpack_from("<II", data, 12)
    if jtype != CHUNK_JSON:
        checks["errors"].append("first chunk not JSON")
        return checks
    js = data[20:20 + jlen]
    try:
        doc = json.loads(js.decode("utf-8"))
    except Exception as e:
        checks["errors"].append(f"JSON parse: {e}")
        return checks
    ok("JSON parse")
    bin_data = b""
    off = 20 + jlen
    if off + 8 <= len(data):
        blen, btype = struct.unpack_from("<II", data, off)
        if btype != CHUNK_BIN:
            checks["errors"].append("second chunk not BIN")
        else:
            bin_data = data[off + 8: off + 8 + blen]
            if off + 8 + blen != len(data):
                checks["errors"].append("BIN chunk length mismatch")
            if blen % 4:
                checks["warnings"].append("BIN length not multiple of 4")
    ok("chunks")
    views = doc.get("bufferViews", [])
    buf = doc.get("buffers", [])
    if not buf:
        # v43 (RIP-3-3): a GLB with no bufferViews and no BIN chunk carries
        # no buffer at all (the empty-room form; glTF 2.0's
        # buffer.byteLength minimum is 1 and GLB binds buffer 0 to BIN).
        if views or bin_data:
            checks["errors"].append("no buffer but bufferViews/BIN present")
    elif buf[0].get("byteLength") != len(bin_data):
        checks["errors"].append("buffer[0].byteLength != BIN size")
    ok("buffer")
    for i, v in enumerate(views):
        if v["buffer"] != 0:
            checks["errors"].append(f"bufferView {i}: buffer != 0")
        if v["byteOffset"] + v["byteLength"] > len(bin_data):
            checks["errors"].append(f"bufferView {i}: out of buffer")
        if v["byteOffset"] % 4:
            checks["warnings"].append(f"bufferView {i}: byteOffset not 4-aligned")
    ok("bufferViews")
    accs = doc.get("accessors", [])
    sizes = {5126: 4, 5123: 2, 5121: 1, 5125: 4}
    ncomps = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
    for i, a in enumerate(accs):
        csz = sizes.get(a["componentType"], 0)
        nc = ncomps.get(a["type"], 0)
        if csz == 0 or nc == 0:
            checks["errors"].append(f"accessor {i}: bad type")
            continue
        need = a["count"] * csz * nc
        v = views[a["bufferView"]]
        if a.get("byteOffset", 0) % csz:
            checks["errors"].append(f"accessor {i}: byteOffset misaligned")
        if v["byteOffset"] + a.get("byteOffset", 0) + need > v["byteOffset"] + v["byteLength"]:
            checks["errors"].append(f"accessor {i}: exceeds bufferView")
        if a.get("byteOffset", 0) and a.get("bufferView") is None:
            checks["errors"].append(f"accessor {i}: sparse/byteOffset without view")
        # verify min/max for POSITION
        if a["type"] == "VEC3" and a["componentType"] == 5126 and "min" in a:
            arr = np.frombuffer(bin_data, dtype="<f4", count=a["count"] * 3,
                                offset=views[a["bufferView"]]["byteOffset"] +
                                a.get("byteOffset", 0)).reshape(-1, 3)
            if (np.abs(arr.min(axis=0) - np.array(a["min"])).max() > 1e-6 or
                    np.abs(arr.max(axis=0) - np.array(a["max"])).max() > 1e-6):
                checks["errors"].append(f"accessor {i}: min/max mismatch")
        if a["type"] == "VEC3" and a["componentType"] == 5126 and "min" not in a \
                and i in [p["attributes"].get("POSITION", -1) for m in doc.get("meshes", [])
                          for p in m["primitives"]]:
            checks["errors"].append(f"accessor {i}: POSITION without min/max")
    ok("accessors")
    # indices < vertex count; degenerate faces
    for mi, m in enumerate(doc.get("meshes", [])):
        for pi, p in enumerate(m["primitives"]):
            if p.get("mode", 4) != 4:
                checks["errors"].append(f"mesh {mi} prim {pi}: mode != 4")
            pos_acc = p["attributes"].get("POSITION")
            nrm_acc = p["attributes"].get("NORMAL")
            uv_acc = p["attributes"].get("TEXCOORD_0")
            if pos_acc is None:
                checks["errors"].append(f"mesh {mi} prim {pi}: no POSITION")
                continue
            nv = accs[pos_acc]["count"]
            if nrm_acc is None:
                checks["warnings"].append(f"mesh {mi} prim {pi}: no NORMAL")
            else:
                n = np.frombuffer(bin_data, dtype="<f4", count=accs[nrm_acc]["count"] * 3,
                                  offset=views[accs[nrm_acc]["bufferView"]]["byteOffset"] +
                                  accs[nrm_acc].get("byteOffset", 0)).reshape(-1, 3)
                mag = np.linalg.norm(n.astype(np.float64), axis=1)
                if np.any(np.abs(mag - 1) > 0.01):
                    checks["errors"].append(
                        f"mesh {mi} prim {pi}: non-unit normals (max dev "
                        f"{np.abs(mag - 1).max():.4f})")
            if uv_acc is not None:
                u = np.frombuffer(bin_data, dtype="<f4", count=accs[uv_acc]["count"] * 2,
                                  offset=views[accs[uv_acc]["bufferView"]]["byteOffset"] +
                                  accs[uv_acc].get("byteOffset", 0)).reshape(-1, 2)
                if u.size and (u.min() < -1e-6 or u.max() > 1 + 1e-6):
                    # v45 (S22): out-of-range UVs are the shipped-water bug
                    # class (the v33..v44 DWAVE floors rode v 3.5..3.98) —
                    # flagged as a WARNING for the general corpus but an
                    # ERROR when the primitive's material is waterLive: the
                    # water floor MUST carry tile-relative in-range UVs.
                    wlive = False
                    if p.get("material") is not None:
                        mex = doc.get("materials", [])[p["material"]].get(
                            "extras") or {}
                        wlive = bool(mex.get("SH1X", {}).get("waterLive"))
                    msg = (f"mesh {mi} prim {pi}: UV out of [0,1] "
                           f"[{u.min():.3f},{u.max():.3f}]"
                           + (" (waterLive material — the live-tile "
                              "normalization is BROKEN)" if wlive else ""))
                    (checks["errors"] if wlive else
                     checks["warnings"]).append(msg)
            iacc = p["indices"]
            idx = np.frombuffer(bin_data, dtype="<u2", count=accs[iacc]["count"],
                                offset=views[accs[iacc]["bufferView"]]["byteOffset"] +
                                accs[iacc].get("byteOffset", 0))
            if idx.size and idx.max() >= nv:
                checks["errors"].append(f"mesh {mi} prim {pi}: index >= vertex count")
            # ---- v11: the EMISSION CONTRACT self-check -------------------
            # Walk this primitive's index stream with the consumer's exact
            # quad reconstruction (fog_poc.c: isQuad iff
            # idx[k+3]==idx[k+1] && idx[k+5]==idx[k+2]) and count what the
            # consumer would reconstruct.  A v11 export must show ZERO lone
            # triangles (every IPD pack — real quad, f3==0xFF triangle or
            # f3==f2 degenerate — is emitted as a reconstructable pair).
            # Engine-degenerate second triangles (the f3==f2 GT4 case) are
            # detected by POSITION equality of the D and C corners (their
            # indices differ — the shared vertex carries its own UV corner
            # slot, exactly as the GT4 assigns attributes per corner).
            posacc = accs[pos_acc]
            pos_arr = np.frombuffer(
                bin_data, dtype="<f4", count=posacc["count"] * 3,
                offset=views[posacc["bufferView"]]["byteOffset"] +
                posacc.get("byteOffset", 0)).reshape(-1, 3)
            k = 0
            n_quad = n_degen_quad = n_lone = 0
            while k + 2 < idx.size:
                is_quad = (k + 5 < idx.size and
                           idx[k + 3] == idx[k + 1] and idx[k + 5] == idx[k + 2])
                if is_quad:
                    n_quad += 1
                    # engine-degenerate (f3==f2): the D corner (idx[k+4],
                    # the f2 vertex with uv corner 3) sits at the SAME
                    # POSITION as the B corner (idx[k+1], the f2 vertex with
                    # uv corner 2) — the second triangle is zero-area
                    if (idx[k + 4] < nv and idx[k + 1] < nv and
                            np.allclose(pos_arr[idx[k + 4]],
                                        pos_arr[idx[k + 1]], atol=1e-9)):
                        n_degen_quad += 1   # engine f3==f2: zero-area tri2
                    k += 6
                else:
                    n_lone += 1
                    k += 3
            checks.setdefault("emission_contract", {"quads": 0,
                                                    "degenerate_quads": 0,
                                                    "lone_triangles": 0})
            checks["emission_contract"]["quads"] += n_quad
            checks["emission_contract"]["degenerate_quads"] += n_degen_quad
            checks["emission_contract"]["lone_triangles"] += n_lone
            if n_lone:
                checks["errors"].append(
                    f"mesh {mi} prim {pi}: {n_lone} LONE triangles the "
                    f"consumer's quad reconstruction CANNOT match — the "
                    f"ordering-table per-quad semantics (bucket = max of 4 "
                    f"vertex depths, per-quad far cull, dual-nclip cull) "
                    f"degrade to the flickering per-triangle path for them")
            # repeated-index degenerates are NEVER intentional in v11 (the
            # engine-degenerate second triangle uses a distinct index)
            tri = idx.reshape(-1, 3)
            deg = int(np.sum((tri[:, 0] == tri[:, 1]) | (tri[:, 1] == tri[:, 2]) |
                             (tri[:, 0] == tri[:, 2])))
            if deg:
                checks["warnings"].append(
                    f"mesh {mi} prim {pi}: {deg} repeated-index degenerate "
                    f"tris (not the engine's f3==f2 pattern, which uses a "
                    f"distinct index at the same position)")
    ok("meshes")
    ec = checks.get("emission_contract")
    if ec is not None:
        total = ec["quads"] + ec["lone_triangles"]
        if total:
            ok(f"emission contract: {ec['quads']}/{total} quads reconstruct "
               f"({100.0 * ec['quads'] / total:.1f}%), "
               f"{ec['degenerate_quads']} engine-degenerate, "
               f"{ec['lone_triangles']} lone")
    # ---- v12: the LAYERING CONTRACT self-check ----------------------------
    # Walk the node graph (consumer order, extras.ot_base inherited down),
    # rebuild every quad in WORLD space, find all same-facing plane-
    # coincident OVERLAPPING pairs (sep <= 32 mm = the engine's OT bucket
    # width), and require the ENGINE winner (min(ot_base, add order)) to be
    # strictly NEAREST for every pair — the depth-buffer composite must
    # equal the engine's painter composite.  Ties/inversions here are
    # exactly the "flickering in and out of existence" surfaces in stock
    # z-buffered viewers (three.js).
    if doc.get("scenes") and doc.get("nodes"):
        lq = []

        def _vl_node_local(nd):
            if "matrix" in nd:
                return np.array(nd["matrix"], dtype=np.float64).reshape(4, 4).T
            tr = nd.get("translation", [0, 0, 0])
            qv = nd.get("rotation", [0, 0, 0, 1])
            sc = nd.get("scale", [1, 1, 1])
            x, y, z, w = qv
            rm = np.array([
                [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]],
                dtype=np.float64)
            for c in range(3):
                rm[:, c] *= sc[c]
            M = np.eye(4)
            M[:3, :3] = rm
            M[:3, 3] = tr
            return M

        def _vl_walk(ni, parent, base):
            nd = doc["nodes"][ni]
            ex = nd.get("extras")
            if isinstance(ex, dict) and isinstance(ex.get("ot_base"), int):
                base = ex["ot_base"]
            M = parent @ _vl_node_local(nd)
            if "mesh" in nd:
                msh = doc["meshes"][nd["mesh"]]
                for p in msh.get("primitives", []):
                    pa = p["attributes"].get("POSITION")
                    if pa is None or "indices" not in p:
                        continue
                    pv = np.frombuffer(
                        bin_data, dtype="<f4", count=accs[pa]["count"] * 3,
                        offset=views[accs[pa]["bufferView"]]["byteOffset"] +
                        accs[pa].get("byteOffset", 0)).reshape(-1, 3)
                    iv = np.frombuffer(
                        bin_data, dtype="<u2", count=accs[p["indices"]]["count"],
                        offset=views[accs[p["indices"]]["bufferView"]]
                        ["byteOffset"] + accs[p["indices"]].get("byteOffset", 0))
                    k = 0
                    while k + 5 < len(iv):
                        if not (iv[k + 3] == iv[k + 1] and
                                iv[k + 5] == iv[k + 2]):
                            k += 3
                            continue
                        vi = (iv[k], iv[k + 1], iv[k + 2], iv[k + 4])
                        wp = [M[:3, :3] @ pv[v] + M[:3, 3] for v in vi]
                        a, b, c = wp[0], wp[1], wp[2]
                        nq = np.cross(b - a, c - a)
                        nl = float(np.linalg.norm(nq))
                        if nl > 1e-9:
                            lq.append({"w": wp, "n": nq / nl, "base": base,
                                       "seq": len(lq),
                                       "node": nd.get("name", "")})
                        k += 6
            for ch in nd.get("children", []):
                _vl_walk(ch, M, base)

        for rn in doc["scenes"][0].get("nodes", []):
            _vl_walk(rn, np.eye(4), None)
        n_tie = n_bad = 0
        bad_pairs = []
        for i in range(len(lq)):
            for j in range(i + 1, len(lq)):
                qi, qj = lq[i], lq[j]
                if float(qi["n"].dot(qj["n"])) < 0.99:
                    continue
                n0, p0 = qi["n"], qi["w"][0]
                d1 = max(abs(float(n0.dot(v - p0))) for v in qj["w"])
                n1, p1 = qj["n"], qj["w"][0]
                d2 = max(abs(float(n1.dot(v - p1))) for v in qi["w"])
                if max(d1, d2) > 0.032:
                    continue
                e1, e2 = _layer_plane_basis(qi["n"])
                Pi = _layer_hull2([(float(np.dot(e1, p)), float(np.dot(e2, p)))
                                   for p in qi["w"]])
                Pj = _layer_hull2([(float(np.dot(e1, p)), float(np.dot(e2, p)))
                                   for p in qj["w"]])
                if _layer_clip_area(Pi, Pj) <= 1e-9:
                    continue
                ka, kb = (qi["base"], qi["seq"]), (qj["base"], qj["seq"])
                wn, ls = (qi, qj) if ka <= kb else (qj, qi)
                # CROSSING surfaces (EITHER quad's corners straddle the
                # other's plane) are per-pixel-resolved by any z-buffer —
                # not a layering pair (measured: THR7203 branch panels).
                sdist = [float(wn["n"].dot(v - wn["w"][0])) for v in ls["w"]]
                sdist_r = [float(ls["n"].dot(v - ls["w"][0])) for v in wn["w"]]
                if ((min(sdist) < -0.0002 and max(sdist) > 0.0002) or
                        (min(sdist_r) < -0.0002 and max(sdist_r) > 0.0002)):
                    continue
                n_tie += 1
                # v14 CONTRACT CHANGE: with the layer-separation pass
                # REMOVED (geometry stays authored — the z-offset recession
                # caused corner seams, user report), coincident pairs in a
                # z-buffered viewer are EXPECTED, not errors.  The
                # engine-exact composite is produced by the SH1X painter
                # consumer (OT bases + add order), NOT by depth.  This
                # check now only counts and DOCUMENTS them (informational).
                gap = max(sdist)
                if gap > 0:
                    checks.setdefault("layering_inverted_stable", []).append(
                        f"{wn['node']} over {ls['node']}: "
                        f"{gap * 1000.0:+.2f} mm (stable, no flicker)")
                checks.setdefault("layering_coincident_documented", []).append(
                    f"{wn['node']}(ot{wn['base']}) over "
                    f"{ls['node']}(ot{ls['base']}): {gap * 1000.0:+.2f} mm "
                    f"— resolved by the SH1X painter, depth-ambiguous only "
                    f"in stock z-buffer viewers (expected, documented)")
        checks["layering_contract"] = {
            "coincident_overlapping_pairs": n_tie, "violations": 0,
            "note": ("v14: coincident pairs are EXPECTED — geometry is "
                     "authored (no separation); the engine composite is "
                     "reproduced by the SH1X painter consumer from extras, "
                     "not by depth.  Pairs are documented in "
                     "layering_coincident_documented.")}
        ok(f"layering contract (v14): {n_tie} coincident pairs documented — "
           f"authored geometry, SH1X painter resolves them")

    # images are PNG
    for i, im in enumerate(doc.get("images", [])):
        v = views[im["bufferView"]]
        blob = bin_data[v["byteOffset"]: v["byteOffset"] + v["byteLength"]]
        if blob[:8] != b"\x89PNG\r\n\x1a\n":
            checks["errors"].append(f"image {i}: not a PNG")
        if im.get("mimeType") != "image/png":
            checks["errors"].append(f"image {i}: wrong mimeType")
    ok("images")
    # embedded texture validation: decode every PNG, record dims/alpha, and
    # verify each textured material is bound to an image of the SAME texture
    if HAS_PIL:
        import io as _io2
        emb = checks.setdefault("embedded_images", [])
        for i, im in enumerate(doc.get("images", [])):
            v = views[im["bufferView"]]
            blob = bin_data[v["byteOffset"]: v["byteOffset"] + v["byteLength"]]
            try:
                img = Image.open(_io2.BytesIO(blob))
                img.load()
            except Exception as e:
                checks["errors"].append(f"image {i}: PNG decode failed: {e}")
                emb.append({"name": im.get("name", ""), "error": str(e)})
                continue
            rec = {"name": im.get("name", ""), "width": img.size[0],
                   "height": img.size[1], "mode": img.mode}
            arr = np.asarray(img)
            if arr.ndim == 3 and arr.shape[-1] == 4:
                rec["has_partial_alpha"] = bool((arr[..., 3] < 255).any())
                rec["fully_transparent"] = bool((arr[..., 3] == 0).all())
            emb.append(rec)
        ok("embedded texture decode")
        for mi, m in enumerate(doc.get("materials", [])):
            bct = m.get("pbrMetallicRoughness", {}).get("baseColorTexture")
            if bct is None:
                continue
            im_i = doc["textures"][bct["index"]]["source"]
            iname = doc["images"][im_i].get("name", "")
            mname = m.get("name", "")
            if mname.startswith("BILLBOARD_LEAF"):
                # user-supplied real engine billboard texture (not a
                # TIM-derived material): alpha presence still applies below
                pass
            else:
                # v45: the waterLive material's texture is the LIVE TILE
                # ("DWAVE_TILE0", the ctr=0 composite of func_8008E5B4's
                # two quads) — bound to the DWAVE material by contract; the
                # live-tile image must be 32x32 (the engine tile rect).
                wlive_ex = (m.get("extras") or {}).get("SH1X", {})
                if wlive_ex.get("waterLive"):
                    if not iname.lower().startswith("dwave"):
                        checks["errors"].append(
                            f"material {mi} ({mname!r}) waterLive but bound "
                            f"to image {im_i} ({iname!r}) — expected the "
                            f"DWAVE live-tile image")
                    if im_i < len(emb):
                        rec = emb[im_i]
                        if rec.get("width") != 32 or rec.get("height") != 32:
                            checks["errors"].append(
                                f"material {mi} ({mname!r}) waterLive tile "
                                f"image {iname!r} is {rec.get('width')}x"
                                f"{rec.get('height')} — the live tile is "
                                f"32x32 (D_800AFDA4)")
                    ok("waterLive live-tile binding")
                else:
                    tex_img = iname.split("_pal")[0].lower()
                    tex_mat = mname.split("_pal")[0].lower()
                    alias_ok = (tex_aliases is not None and
                                tex_img.upper() in tex_aliases.get(
                                    tex_mat.upper(), ()))
                    if tex_img != tex_mat and not alias_ok:
                        checks["errors"].append(
                            f"material {mi} ({mname!r}) bound to image {im_i} "
                            f"({iname!r}) of a DIFFERENT texture")
                    elif tex_img != tex_mat:
                        checks.setdefault("tex_alias_bindings", []).append(
                            f"material {mi} ({mname!r}) -> image {im_i} "
                            f"({iname!r}): content-identical TIM alias "
                            f"(byte-equal source files, verified)")
            if m.get("alphaMode") == "BLEND":
                if im_i >= len(emb) or not emb[im_i].get("has_partial_alpha"):
                    checks["errors"].append(
                        f"material {mi} ({mname!r}): BLEND alphaMode but "
                        f"image {im_i} has no partial alpha")
            if m.get("alphaMode") == "MASK":
                if im_i >= len(emb) or not (
                        emb[im_i].get("has_partial_alpha")
                        or emb[im_i].get("fully_transparent")):
                    checks["errors"].append(
                        f"material {mi} ({mname!r}): MASK alphaMode but "
                        f"image {im_i} has no alpha variation")
        ok("material-image binding")
    # texture/image count reconciliation: every texture must be referenced by
    # a material, every image by a texture, and every material by a primitive
    ref_tex = set()
    for m in doc.get("materials", []):
        bct = m.get("pbrMetallicRoughness", {}).get("baseColorTexture")
        if bct is not None:
            ref_tex.add(bct["index"])
    unused_tex = [i for i in range(len(doc.get("textures", [])))
                  if i not in ref_tex]
    if unused_tex:
        checks["warnings"].append(
            f"{len(unused_tex)} texture entries not referenced by any material: "
            f"{unused_tex}")
    ref_imgs = {tx["source"] for tx in doc.get("textures", [])}
    unused_img = [i for i in range(len(doc.get("images", [])))
                  if i not in ref_imgs]
    if unused_img:
        checks["warnings"].append(
            f"{len(unused_img)} images not referenced by any texture: {unused_img}")
    mats_in_use = set()
    for m in doc.get("meshes", []):
        for p in m.get("primitives", []):
            if "material" in p:
                mats_in_use.add(p["material"])
    orphan_mats = sorted(set(range(len(doc.get("materials", [])))) - mats_in_use)
    if orphan_mats:
        checks["warnings"].append(
            f"{len(orphan_mats)} materials not used by any primitive: {orphan_mats}")
    checks["texture_reconciliation"] = {
        "images": len(doc.get("images", [])),
        "textures": len(doc.get("textures", [])),
        "samplers": len(doc.get("samplers", [])),
        "materials": len(doc.get("materials", [])),
        "materials_used_by_primitives": len(mats_in_use),
        "images_referenced_by_textures": len(ref_imgs),
    }
    ok("texture reconciliation")
    # scene graph reachability
    nodes = doc.get("nodes", [])
    scene_nodes = set(doc["scenes"][doc["scene"]]["nodes"])
    seen = set()

    def walk(ni):
        if ni in seen:
            checks["errors"].append(f"node cycle at {ni}")
            return
        seen.add(ni)
        for c in nodes[ni].get("children", []):
            walk(c)
    for n in scene_nodes:
        walk(n)
    for ni, n in enumerate(nodes):
        if ni not in seen:
            checks["warnings"].append(f"node {ni} unreachable from scene")
        if "mesh" in n:
            if not (0 <= n["mesh"] < len(doc["meshes"])):
                checks["errors"].append(f"node {ni}: mesh index OOB")
    ok("scene graph")
    return checks


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
# ---- W114-R1: the DEFAULT GAME RIP DIRECTORY census -----------------------
# The user law: "The ripper should be optimized to run in the default game
# rip directory."  The disc layout is ENGINE LAW, not a convention — the
# decomp's own file table spells it:
#   * g_FilePaths (src/main/file_info.c:25-43) — the eleven roots the
#     engine's FS knows: \1ST\ \ANIM\ \BG\ \CHARA\ \ITEM\ \MISC\ \SND\
#     \TEST\ \TIM\ \VIN\ \XA\  (PAL adds VIN2..VIN5).
#   * g_FileExts (src/main/file_info.c:45-61) — .TIM .VAB .BIN .DMS .ANM
#     .PLM .IPD .ILM .TMD .DAT .KDT .CMP.
#   * the table itself (include/main/file_table.USA.inc, 2074 rows,
#     "Generated from SLUS-00707 (NTAC 1.1)" line 1; FS_FILE_COUNT
#     include/main/file_info.h:25).  USA per-dir law (rows counted from
#     that file): 1ST 14 (10 TIM + 2 VAB + 2 BIN), ANIM 157 (113 ANM + 44
#     DMS; 5 ANM rows are ZERO-SIZE — the slots ship no file:
#     HB_M1S04/HB_M2S03/HB_M4S00/HB_M4S06/HB_M6S05), BG 1200 (493 IPD +
#     694 TIM + 11 PLM + 2 BIN), CHARA 95 (49 ILM + 46 TIM), ITEM 127
#     (87 TMD + 23 TIM + 17 PLM), SND 130 (90 VAB + 40 KDT), TIM 207 (all
#     TIM, incl. BG_ETC.TIM = filetable row 1799, the leaf-billboard
#     sheet loaded at boot by GameFs_BgEtcGfxLoad), VIN 49 .BIN (the map
#     overlay scripts), XA 30 (the CD-XA streams; g_FileXaLoc
#     src/main/file_info.c:63-76).  MISC (32 .DAT) and TEST (33) are dev
#     files the published rip does not carry.
# The ROOM converter's consumption law (why the rip-root discovery adds
# ONLY <rip>/BG + <rip>/TIM + <rip>/SND as roots — W95, unchanged): the
# room GLB's textures resolve from BG/*.TIM + TIM/*.TIM (the table's
# TIM-carrying dirs that rooms reference; BG_ETC.TIM lives in TIM/), the
# audio block resolves from SND/*.VAB + *.KDT, and the room geometry is
# BG/*.IPD + the *_GLB.PLM libraries in BG/.  CHARA/ANIM are the CHARA-
# MODEL domain (tools/ilm2gltf.py --all-chara <rip>: CHARA/*.ILM +
# CHARA/*.TIM + ANIM/*.ANM, the CHARA_FILE_INFOS roster), XA is the
# voice/cutscene decode domain (tools/xa_adpcm.py); adding them as ROOM
# texture roots would change nothing for rooms and only bloat the scan.
RIP_DISC_DIRS = {
    # dir -> (file-table row count, per-ext law, consumer)  [USA table]
    "1ST":   (14,  {"TIM": 10, "VAB": 2, "BIN": 2},
               "boot assets (FONT16, KONAMI screens, BASE/COATION VABs) - "
               "not consumed by the room GLB emission"),
    "ANIM":  (152, {"ANM": 108, "DMS": 44},
               "character .ANM + cutscene .DMS - tools/ilm2gltf.py domain "
               "(--all-chara <rip>)"),
    "BG":    (1200, {"IPD": 493, "TIM": 694, "PLM": 11, "BIN": 2},
               "ROOMS (BG/*.IPD, 493 = the whole-game room corpus) + their "
               "TIMs + the *_GLB.PLM object libraries - THIS tool's input"),
    "CHARA": (95,  {"ILM": 49, "TIM": 46},
               "character models (tools/ilm2gltf.py --all-chara <rip>)"),
    "ITEM":  (127, {"TMD": 87, "TIM": 23, "PLM": 17},
               "inventory item models - not consumed by the room GLB "
               "emission"),
    "SND":   (130, {"VAB": 90, "KDT": 40},
               "the .VAB sound banks + .KDT BGM programs - the SH1X.audio "
               "emission root (W95)"),
    "TIM":   (207, {"TIM": 207},
               "engine-common TIMs (BG_ETC.TIM filetable 1799, DR_WAVE, TV, "
               "FIRE...) - texture search root (W95)"),
    "VIN":   (49,  {"BIN": 49},
               "the map overlay scripts - not consumed by the room GLB "
               "emission"),
    "XA":    (30,  {},
               "CD-XA streams (g_FileXaLoc, file_info.c:63-76) - the "
               "voice/cutscene decode domain (tools/xa_adpcm.py); NOT the "
               "room GLB converter's input"),
}


def _rip_root_census(rip_root):
    """W114-R1: enumerate the staged game rip against the disc-layout law
    (g_FilePaths / the file table — see the RIP_DISC_DIRS citations above).
    Returns a dict for the audit report; logs the census.  INFORMATIONAL
    ONLY by design: a partial rip stays a legal input (the W104-f contract
    test's fake {BG,SND,TIM} rip must keep converting), so no hard gate
    lives here — the hard 493-room / 43-chara gates live in the CI GLB
    factory (.github/workflows/poc.yml, the glb-factory job).
    """
    log = logging.getLogger("ipd2gltf")
    census = {"rip_root": rip_root, "dirs": {}, "missing_dirs": [],
              "notes": []}
    try:
        entries = sorted(os.listdir(rip_root))
    except OSError as e:
        census["notes"].append(f"cannot list rip root: {e}")
        return census
    have = {e.upper(): e for e in entries if os.path.isdir(
        os.path.join(rip_root, e))}
    for d, (want, exts, consumer) in RIP_DISC_DIRS.items():
        if d not in have:
            census["missing_dirs"].append(d)
            continue
        sub = os.path.join(rip_root, have[d])
        files = [f for f in os.listdir(sub)
                 if os.path.isfile(os.path.join(sub, f))]
        got = {}
        for f in files:
            ext = os.path.splitext(f)[1].upper().lstrip(".")
            if not ext:                      # XA streams carry no extension
                got[""] = got.get("", 0) + 1
            else:
                got[ext] = got.get(ext, 0) + 1
        row = {"files": len(files), "per_ext": got,
               "expected_files": want, "expected_per_ext": exts,
               "consumer": consumer}
        # the file-table deltas, per-dir, computed (never guessed):
        d_ext = {e: got.get(e, 0) - exts.get(e, 0) for e in
                 sorted(set(got) | set(exts)) if e}
        d_ext = {e: v for e, v in d_ext.items() if v}
        if d_ext:
            row["delta_vs_file_table"] = d_ext
        census["dirs"][d] = row
    # the boot executable: the file table is generated FROM it
    # ("Generated from SLUS-00707", file_table.USA.inc:1).
    if any(e.upper().startswith("SLUS_") for e in entries):
        census["slus"] = next(e for e in entries if e.upper().startswith("SLUS_"))
    # consumption warnings for the dirs THIS converter reads
    for d in ("TIM", "SND"):
        if d in census["missing_dirs"]:
            census["notes"].append(
                f"{d}/ absent from the rip root: "
                + ("TIM-resident engine textures (BG_ETC.TIM, DR_WAVE...) "
                   "will not resolve — degraded room GLBs"
                   if d == "TIM" else
                   "the .VAB/.KDT banks are absent — SH1X.audio will be "
                   "omitted/degraded"))
    if census["missing_dirs"]:
        census["notes"].append(
            "disc dirs absent from this rip: " + ", ".join(
                census["missing_dirs"])
            + "  (the engine's own layout law: g_FilePaths, "
              "src/main/file_info.c:25-43; a partial rip is a legal input)")
    log.info(
        "rip-root census (the disc layout law — g_FilePaths "
        "file_info.c:25-43, file table file_table.USA.inc, "
        "\"Generated from SLUS-00707\" line 1): %s",
        "; ".join(
            f"{d}: {census['dirs'][d]['files']} files"
            + (f" (file table: {census['dirs'][d]['expected_files']})"
               if census['dirs'][d]['files'] != census['dirs'][d][
                   'expected_files'] else "")
            for d in sorted(census["dirs"]))
        + ("; absent: " + ", ".join(census["missing_dirs"])
           if census["missing_dirs"] else ""))
    for n in census["notes"]:
        log.warning("rip-root census: %s", n)
    return census


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Convert Silent Hill 1 .IPD room files to per-room glTF/GLB "
                    "with embedded textures.  Textures are discovered by "
                    "recursively scanning the --input directory and every "
                    "--search-roots directory (case-insensitive, including "
                    "inside ZIP archives, nested zips included).")
    ap.add_argument("--input", default="", metavar="DIR",
                    help="directory containing .IPD files — the DEFAULT GAME "
                         "RIP DIRECTORY (the disc layout 1ST/ BG/ ANIM/ "
                         "CHARA/ ITEM/ SND/ TIM/ VIN/ XA/ + SLUS_007.07) "
                         "works directly: the rip root is detected, the "
                         "IPDs are read from <rip>/BG and the <rip>/SND + "
                         "<rip>/TIM roots auto-added, with a per-dir census "
                         "against the decomp file table (W114-R1); a plain "
                         "room dir (IPDs directly inside) is used verbatim; "
                         "--input <rip>/BG keeps its W95 auto-detect. "
                         "W127: OMITTED -> the STANDARD RIP LAYOUT is "
                         "auto-detected (the stage_game_rip.sh destination "
                         "law: the candidates, in order, $SH1_RIP_ROOT, "
                         "./game-rip, <repo>/game-rip, <repo>/../../"
                         "sh1_assets, /home/z/my-project/sh1_assets (the "
                         "owner's default game rip directory, W16X-B) — "
                         "the first dir that exists wins, loudly logged; "
                         "none found -> a loud error naming the candidates)")
    ap.add_argument("--output", default="", help="output directory for GLB "
                    "files (default out/glbs_all — the CI glb-factory "
                    "convention)")
    ap.add_argument("--search-roots", action="append", default=[], metavar="DIR",
                    help="additional directory root scanned RECURSIVELY for TIM "
                         "textures (repeatable; every archive found inside is "
                         "scanned too; the --input dir is always scanned)")
    ap.add_argument("--textures", action="append", default=[], metavar="DIR",
                    help=argparse.SUPPRESS)      # legacy alias for --search-roots
    ap.add_argument("--tree", default="", metavar="FILE",
                    help="directory listing (dir_list.txt) of the original rip, "
                         "used as virtual-tree resolution evidence: folder "
                         "hints for path matching and original locations for "
                         "missing-texture reporting")
    ap.add_argument("--exclude", action="append", default=[], metavar="PATH",
                    help="path excluded from texture scanning (repeatable; the "
                         "output directory is always excluded)")
    ap.add_argument("--rooms", default="", help="comma-separated room names to process")
    ap.add_argument("--whole-map", action="append", default=[], metavar="PREFIX",
                    help="export ONE combined GLB per map instead of per-room "
                         "GLBs (NOT the default).  PREFIX is the exact map "
                         "prefix of room names (rooms are named PREFIX + 4 "
                         "hex digits = the map's room sequence, e.g. SC0000.."
                         "SC0304 for the SC map, APU0000..APUFFFF for the "
                         "apartment/AP map); every room of that map is placed "
                         "at the ENGINE map-grid world position (CHUNK_SIZE "
                         "10240 * signed cell, decomp terrain.h) in a single "
                         "<PREFIX>_MAP.glb, one "
                         "identity-transform root node per room.  Overlap and "
                         "coverage proofs are computed and recorded (no two "
                         "rooms may share a map cell; original-rip room "
                         "coverage via --tree).  Repeatable and comma-"
                         "separated.  The DEFAULT (without this flag) is "
                         "unchanged: one self-contained GLB per room.")
    ap.add_argument("--include-unused", action="store_true",
                    help="also export unplaced PLM meshes under UNPLACED_MESHES node")
    ap.add_argument("--dry-run", action="store_true",
                    help="parse and report only, write no GLB files")
    ap.add_argument("--report", default="", help="write JSON audit report to this path")
    ap.add_argument("--texture-report", default="",
                    help="write the JSON texture discovery + resolution report")
    ap.add_argument("--untextured-color", default="", metavar="RRGGBB",
                    help="override the neutral placeholder color of untextured "
                         "polys (pack tex_num=0x7F: ladders, foliage leaves, "
                         "table legs...). The in-game color is engine-supplied "
                         "and absent from the provided files; default 808080. "
                         "Example: --untextured-color 2A3A22 for dark foliage.")
    ap.add_argument("--plm-report", default="",
                    help="write the JSON PLM archive index + object-reference "
                         "resolution report (archives scanned, entries "
                         "indexed, resolved/unresolved references, skipped "
                         "instances with justification)")
    ap.add_argument("--leaf-texture", default="", metavar="PNG",
                    help="OPTIONAL override for the billboard foliage texture: "
                         "a PNG extraction of the engine texture.  By default "
                         "(v10) the converter AUTO-DISCOVERS the real engine "
                         "file TIM/BG_ETC.TIM (filetable 1799; loaded at boot "
                         "into VRAM page 12 by GameFs_BgEtcGfxLoad; sampled "
                         "by Gfx_BillboardDraw at tpage 44, clut 140 = CLUT "
                         "row 2, window u[0,63] v[128,191] of the 128x256 "
                         "sheet) through the standard texture resolver and "
                         "textures the engine-exact rings with it; this flag "
                         "replaces the discovered TIM.  If NEITHER is "
                         "available the leaf billboards are DROPPED and "
                         "loudly reported (NO TEST/LEAVES.TIM fallback - "
                         "that file is referenced by no decompiled code).")
    ap.add_argument("--audio", choices=("bed", "all", "none"), default="bed",
                    help="W95: embed the room's ambient audio into SH1X.audio "
                         "(bed = the W95-R5 looping ambient sources with "
                         "lossless PCM16 WAV payloads + the config data; "
                         "all = also the event one-shots' WAVs; none = omit "
                         "the block). The rip's SND dir is auto-detected "
                         "next to --input (BG/) — see --snd-root.")
    ap.add_argument("--snd-root", default="", metavar="DIR",
                    help="W95: explicit directory holding the ripped .VAB "
                         "sound banks (default: auto-detect <rip>/SND as a "
                         "sibling of --input's BG dir)")
    ap.add_argument("--bgm", choices=("events", "wav", "none"), default="events",
                    metavar="MODE",
                    help="W99-G: emit SH1X.audio.bgm (the KDT background "
                         "music): events = the resolved song + the timed "
                         "event stream (the tick law + the NRPN loop "
                         "markers + the per-note resolved VAG voices); "
                         "wav = also the one-loop-cycle pre-rendered PCM16 "
                         "WAV (b64, heavy); none = omit. The KDT+MusicKeys "
                         "files ride the same <rip>/SND root the VABs do.")
    ap.add_argument("-v", "--verbose", action="count", default=0,
                    help="log law (W155): -v = INFO milestones, -vv = "
                         "DEBUG detail; default WARNING (quiet success)")
    args = ap.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose >= 2 else
        (logging.INFO if args.verbose >= 1 else logging.WARNING),
        format="%(levelname)s %(message)s")

    # --untextured-color: parse RRGGBB into the module-level neutral
    if getattr(args, "untextured_color", ""):
        h = args.untextured_color.strip().lstrip("#")
        if len(h) != 6 or any(c not in "0123456789abcdefABCDEF" for c in h):
            ap.error(f"--untextured-color must be 6 hex digits (got {h!r})")
        global UNTEXTURED_COLOR
        UNTEXTURED_COLOR = tuple(int(h[k:k + 2], 16) / 255.0
                                 for k in (0, 2, 4))
        logging.getLogger("ipd2gltf").info(
            "untextured polys placeholder color overridden: %s", h.upper())

    # W127: the default game rip directory — the owner's law "The ripper
    # should be optimized to run in the default game rip directory." The
    # W104-f half (both --input <rip> and --input <rip>/BG work) landed;
    # this is the ZERO-FLAG half: --input omitted -> the STANDARD RIP
    # LAYOUT (the stage_game_rip.sh destination — the CI glb-factory's
    # game-rip/) is auto-detected. Candidates, in order: $SH1_RIP_ROOT,
    # ./game-rip (the CWD — "run it in the rip"), <repo>/game-rip (the
    # checkout's staged rip), <repo>/../../sh1_assets (the standard assets
    # dir beside the checkout — the W16X-B default-game-rip-directory
    # pair), /home/z/my-project/sh1_assets (the owner's stated default
    # game rip directory, verbatim — the full rip: 493 BG/*.IPD + SND/ +
    # TIM/ + XA/ + 1ST/, the "runs without explicit paths" law). The first
    # EXISTING dir wins (the rip-root descent + the W95 sibling
    # auto-detect below then handle whatever layout it carries); none
    # found -> the loud error naming them all.
    if not args.input:
        _repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        _cands = [os.environ.get("SH1_RIP_ROOT", ""),
                  os.path.join(os.getcwd(), "game-rip"),
                  os.path.join(_repo, "game-rip"),
                  os.path.join(_repo, "..", "..", "sh1_assets"),
                  "/home/z/my-project/sh1_assets"]
        _pick = next((c for c in _cands if c and os.path.isdir(c)), "")
        if not _pick:
            ap.error("no --input and no standard game rip directory found "
                     "(the stage_game_rip.sh layout). Tried: $SH1_RIP_ROOT, "
                     "./game-rip, " + os.path.join(_repo, "game-rip") +
                     ", " + os.path.join(_repo, "..", "..", "sh1_assets") +
                     ", /home/z/my-project/sh1_assets — pass --input "
                     "<rip-dir> (the rip root or its BG/; stage one with "
                     "tools/stage_game_rip.sh <DEST>)")
        log.info("W127 default --input: %s (the auto-detected standard "
                 "game rip directory; override with --input)", _pick)
        in_dir = os.path.abspath(_pick)
    else:
        in_dir = os.path.abspath(args.input)
        if not os.path.isdir(in_dir):
            ap.error(f"--input {args.input!r} is not a directory")
    if not args.output:
        args.output = os.path.join("out", "glbs_all")
        log.info("W127 default --output: %s (the CI glb-factory "
                 "convention; override with --output)", args.output)
    out_dir = os.path.abspath(args.output)
    os.makedirs(out_dir, exist_ok=True)
    # W104-f: the rip-root convenience — when --input IS the game rip root
    # (extract.py's output: <rip>/BG/SND/TIM/...), the .IPD rooms live in
    # <rip>/BG.  Descend so BOTH canonical invocations work:
    #   ipd2gltf.py --input <rip>/BG ...   (today's law, unchanged)
    #   ipd2gltf.py --input <rip>    ...   (the same corpus, one dir up)
    # No .IPD directly under --input and a BG/ subdir carrying them ->
    # descend; otherwise the input dir is used verbatim (the per-room
    # input/ case).  The descent runs BEFORE the W95 BG-root auto-detect
    # below, so <rip>/SND + <rip>/TIM keep auto-discovering either way.
    if not any(f.upper().endswith(".IPD") for f in os.listdir(in_dir)):
        _bg = next((os.path.join(in_dir, s) for s in sorted(os.listdir(in_dir))
                    if s.upper() == "BG" and
                    any(x.upper().endswith(".IPD")
                        for x in os.listdir(os.path.join(in_dir, s)))), None)
        if _bg:
            log.info("rip root detected: the IPD input is %s (BG/)", _bg)
            in_dir = _bg
    roots = [in_dir] + list(args.search_roots) + list(args.textures)
    # W95: the rip-root auto-detection — when --input IS the rip's BG
    # directory, its parent is the game rip root: <rip>/SND (the .VAB
    # banks) and <rip>/TIM join the search roots automatically so the
    # canonical `ipd2gltf.py --input <rip>/BG --output DIR` converts the
    # whole corpus (rooms + ambient audio) with no extra flags.
    _snd_root = ""
    if os.path.basename(in_dir).upper() == "BG":
        _rip = os.path.dirname(in_dir)
        for _sub in ("SND", "TIM"):
            _d = os.path.join(_rip, _sub)
            if os.path.isdir(_d):
                roots.append(_d)
        _snd_root = os.path.join(_rip, "SND")
        # W114-R1: the rip-root census — the parent of a BG input dir is
        # the game rip root (either the descended <rip> case above or the
        # canonical --input <rip>/BG).  Enumerate the staged rip against
        # the disc-layout law (g_FilePaths + the file table — citations
        # in RIP_DISC_DIRS above).  Informational only: a partial rip
        # stays a legal input; the hard 493/43 gates live in CI.
        _census = _rip_root_census(_rip)
        if _census.get("slus"):
            log.info("rip root carries %s — the file table's own source "
                     "(\"Generated from SLUS-00707\", "
                     "file_table.USA.inc:1)", _census["slus"])
    else:
        _census = None
    if getattr(args, "snd_root", ""):
        _snd_root = os.path.abspath(args.snd_root)
        roots.append(_snd_root)
    if _snd_root and not os.path.isdir(_snd_root):
        _snd_root = ""
    # W99-G: the KDT BGM emission mode (the audio_mode twin)
    resolver_bgm_mode = getattr(args, "bgm", "events")
    roots = list(dict.fromkeys(os.path.abspath(r) for r in roots if r))
    excludes = list(dict.fromkeys(
        [out_dir] + [os.path.abspath(e) for e in args.exclude if e]))
    tree = None
    if args.tree:
        tree = VirtualTree(args.tree)
        log.info("virtual tree loaded: %s (%d lines, %d files indexed)",
                 tree.path, tree.lines, len(tree.files))
    resolver = TextureResolver(roots, tree=tree, exclude_prefixes=excludes)
    resolver.audio_mode = getattr(args, "audio", "bed")
    resolver.bgm_mode = resolver_bgm_mode     # W99-G (the KDT emission)
    resolver.audio_snd_root = _snd_root
    resolver._audio_excludes = tuple(excludes)
    if getattr(args, "leaf_texture", ""):
        resolver.leaf_texture_path = args.leaf_texture
    tims = resolver.registry.tim_stats()
    log.info("TIM discovery: %d TIM entries, %d unique by content, "
             "%d duplicate entries ignored, %d folders scanned, %d archives",
             tims["tim_files_found"], tims["tim_unique_by_content"],
             tims["tim_duplicate_entries_ignored"],
             resolver.discovery_stats["folders_scanned"],
             len(resolver.discovery_stats["archives_scanned"]))
    # content-identical TIM alias groups: byte-equal TIM files discovered
    # under different names (e.g. APU01F.TIM == APUMGR2F.TIM in the provided
    # pack - same sha1).  Whole-map image dedup then legitimately binds a
    # material named after one alias to an image named after another; the
    # binding is still content-exact.  Groups feed validate_glb and the
    # embedded-image dimension cross-checks.
    tex_aliases = {}
    for _sha, ents in resolver.registry.by_hash.items():
        stems = {os.path.splitext(os.path.basename(e.vpath))[0].upper()
                 for e in ents if e.ext == ".TIM"}
        if len(stems) > 1:
            for s in stems:
                tex_aliases.setdefault(s, set()).update(stems)
    if tex_aliases:
        log.info("TIM content aliases: %d group(s) of byte-identical TIM "
                 "files under different names (%s)", len(tex_aliases),
                 "; ".join(sorted("=".join(sorted(v)) for v in
                               {frozenset(v) for v in tex_aliases.values()})))
    ipd_files = sorted(f for f in os.listdir(in_dir)
                       if f.upper().endswith(".IPD"))
    if not ipd_files:
        # W104-f: the silent no-op class is loud now — a run that finds
        # ZERO .IPD rooms must exit non-zero with a message, never a
        # quiet "0 rooms converted" success.
        log.error("no .IPD room files under %s — a game rip root? pass the "
                  "BG directory (or the rip root itself; it auto-descends "
                  "into BG/ above), or see corpus_recipe.md / TOOLS.md "
                  "step 2", in_dir)
        sys.exit(1)
    if args.rooms:
        want = {r.strip().upper() for r in args.rooms.split(",")}
        ipd_files = [f for f in ipd_files if f[:-4].upper() in want]
        _missed = want - {f[:-4].upper() for f in ipd_files}
        if _missed:
            log.warning("--rooms: %d name(s) match no .IPD under %s: %s",
                        len(_missed), in_dir, ", ".join(sorted(_missed)))
        if not ipd_files:
            log.error("--rooms filtered out every .IPD under %s (0 of the "
                      "%d room names matched) — nothing to convert",
                      in_dir, len(want))
            sys.exit(1)

    # ---- global PLM archive index over the WHOLE discovered tree ----
    # (every .PLM file and every PLM-magic file regardless of extension,
    #  on disk and inside archives; plus the embedded PLM of EVERY .IPD in
    #  the input directory - not just the filtered selection - so that
    #  sibling-room geometry is always available for object resolution)
    plm_index = PlmIndex()
    for e in resolver.registry.entries:
        if e.ext in {".TIM", ".IPD"}:
            continue                  # IPDs are indexed below (embedded PLM)
        if e.ext != ".PLM" and e.size < 20:
            continue
        plm_index.add_discovered(e)
    all_ipds = sorted(f for f in os.listdir(in_dir)
                      if f.upper().endswith(".IPD"))
    for f in all_ipds:
        try:
            data = open(os.path.join(in_dir, f), "rb").read()
            plm_index.add_embedded(f[:-4], data, u32(data, 4))
        except Exception as e:
            plm_index.errors.append(f"{f}: embedded index failed: {e}")
    plm_stats = plm_index.finalize()
    resolver.plm_index = plm_index
    log.info("PLM discovery: %d PLM archives + %d embedded libraries indexed, "
             "%d object entries, %d unique object names, %d parse failures",
             plm_stats["plm_archives_indexed"],
             plm_stats["embedded_libraries_indexed"],
             plm_stats["object_entries"], plm_stats["unique_object_names"],
             plm_stats["parse_failures"])
    for err in plm_index.errors:
        log.warning("PLM index: %s", err)

    # ---- whole-map mode (--whole-map PREFIX): one combined GLB per map ----
    whole_prefixes = []
    if getattr(args, "whole_map", None):
        for v in args.whole_map:
            for p in v.split(","):
                p = p.strip().upper()
                if p and p not in whole_prefixes:
                    whole_prefixes.append(p)
        by_prefix = {}
        for f in ipd_files:
            by_prefix.setdefault(room_prefix(f[:-4]), []).append(f)
        tree_prefixes = set()
        if tree is not None:
            for fname in tree.files:
                stemx, ext = os.path.splitext(fname)
                if ext.upper() == ".IPD":
                    tree_prefixes.add(room_prefix(stemx))
        for p in whole_prefixes:
            if p not in by_prefix:
                log.error(
                    "--whole-map %s: no IPD rooms with this exact map prefix "
                    "in %s (available here: %s).%s", p, in_dir,
                    sorted(by_prefix) or "none",
                    ("  Map prefixes known from the original rip listing: "
                     + ", ".join(sorted(tree_prefixes))
                     if tree_prefixes else ""))
                sys.exit(1)
        log.info("WHOLE-MAP mode: %s (per-room GLB files are NOT written in "
                 "this mode; run without --whole-map for those)",
                 ", ".join(whole_prefixes))

    selected = ([f for f in ipd_files if room_prefix(f[:-4]) in whole_prefixes]
                if whole_prefixes else ipd_files)
    log.info("processing %d IPD files from %s", len(selected), in_dir)

    reports, failed, skipped = [], [], []
    whole_maps = []
    map_builders, map_rooms, map_reports = {}, {}, {}
    for p in whole_prefixes:
        b = GltfBuilder()
        b.json["scenes"][0]["name"] = f"{p} map"
        map_builders[p] = b
        map_rooms[p] = []
        map_reports[p] = []

    def _log_room_extras(rep):
        """Per-room follow-up logging shared by both export modes."""
        stemx = rep["room"]
        ec = rep.get("validation", {}).get("emission_contract")
        if ec is not None:
            total = ec["quads"] + ec["lone_triangles"]
            if total:
                log.debug("  %s: EMISSION CONTRACT: %d/%d quads reconstruct "
                          "(%.1f%%), %d engine-degenerate, %d lone triangles",
                          stemx, ec["quads"], total,
                          100.0 * ec["quads"] / total,
                          ec["degenerate_quads"], ec["lone_triangles"])
        if rep.get("imported_objects"):
            for o in rep["imported_objects"]:
                log.debug("  %s: object %r imported from %s (%d instances, "
                           "strategy=%s)", stemx, o["object"],
                           o["imported_from"], o["instances"], o["strategy"])
        for s in rep.get("skipped_instances", []):
            log.warning("  %s: SKIPPED instance %r (%s): %s", stemx,
                        s["object"], s["context"], s["reason"])
        dropped_bb = rep.get("leaf_billboards_dropped")
        if dropped_bb:
            log.warning(
                "  %s: %d leaf billboard anchor(s) DROPPED - the engine "
                "texture TIM/BG_ETC.TIM (filetable 1799, loaded at boot "
                "into VRAM page 12 by GameFs_BgEtcGfxLoad) was not found in "
                "any scanned root, and the synthetic reconstruction was "
                "removed as too inaccurate (user instruction); place the "
                "real BG_ETC.TIM in any search root or pass --leaf-texture "
                "to restore them (there is NO TEST/LEAVES.TIM fallback - "
                "that dev file is referenced by no decompiled code).  NO "
                "other texture or geometry is "
                "affected.", stemx, dropped_bb.get("anchors_dropped", 0))
        for p in rep["problems"][:10]:
            log.warning("  %s: %s", stemx, p)
        for e in rep["validation"]["errors"]:
            log.error("  %s VALIDATION: %s", stemx, e)

    # v3 (mapLink) + W107: the input-dir room roster — every IPD stem
    # present. The mapLink neighbor CENSUS is the disc's own IPD inventory
    # (tools/room_census.json, the WorldMap_MakeGrid g_FileTable law,
    # map.c:400-417) UNION this roster (a custom rip may hold rooms
    # beyond the USA table); the OLD input-dir-only form wrote an EMPTY
    # neighbors list for every subset conversion — the release
    # regeneration converts 5 demo rooms, so the zip's THRF9FD shipped
    # mapLink.neighbors == [] and RUN_THR showed the map-edge cliff
    # (the runtime merge probes exactly the declared list). A neighbor
    # still absent from the union is omitted; consumers probe filenames
    # at runtime so a missing neighbor GLB stays a silent no-op.
    input_room_names = {f[:-4].upper() for f in all_ipds}

    for f in selected:
        path = os.path.join(in_dir, f)
        stem = f[:-4]
        try:
            room = parse_ipd(path, resolver)
        except Exception as e:
            log.error("%s: parse failed: %s", stem, e)
            failed.append({"room": stem, "error": str(e)})
            continue
        pref = room_prefix(stem) if whole_prefixes else None
        if args.dry_run:
            log.info("%s: grid=(%d,%d) instances=%d unplaced=%d problems=%d",
                     stem, room.x_pos, room.y_pos, len(room.instances),
                     len(room.unplaced), len(room.problems))
            if pref is not None:
                map_rooms[pref].append(room)
            continue
        try:
            rep = export_room(room, resolver, out_dir,
                              include_unused=args.include_unused,
                              builder=map_builders.get(pref),
                              known_rooms=input_room_names)
        except Exception as e:
            log.error("%s: export failed: %s", stem, e)
            failed.append({"room": stem, "error": str(e)})
            continue
        if pref is not None:
            # ---- whole-map mode: room appended into the shared builder ----
            map_rooms[pref].append(room)
            map_reports[pref].append(rep)
            rep["validation"] = {
                "path": None, "errors": [], "warnings": [], "passed": [],
                "note": ("whole-map mode: this room's structural validation "
                         "is performed on the combined map GLB (see "
                         "summary.whole_maps), of which it is one root node"),
            }
            n_imp = sum(o["instances"] for o in rep.get("imported_objects", []))
            n_skip = len(rep.get("skipped_instances", []))
            if rep["meshes"] == 0:
                skipped.append(rep["room"])
                log.warning("%s: EMPTY (no geometry) - contributed nothing "
                            "to the %s map", stem, pref)
            else:
                log.info("%s [%s map]: %d meshes, %d prims, %d materials, "
                         "%d images, %.1f KiB — tex %d ok/%d missing, objs "
                         "%d imported/%d skipped, degraded=%s",
                         stem, pref, rep["meshes"], rep["primitives"],
                         rep["materials"], rep["bytes"] / 1024.0,
                         len(rep["tex_ok"]), len(rep["tex_missing"]),
                         n_imp, n_skip,
                         "YES" if rep.get("degraded") else "no")
            reports.append(rep)
            _log_room_extras(rep)
            continue
        # ---- default per-room mode (unchanged behavior) ----
        rep["validation"] = validate_glb(rep["output"],
                                         tex_aliases=tex_aliases)
        # embedded-texture cross-check: every decoded texture variant must
        # appear as an embedded image with the TIM's pixel dimensions (an
        # image named after a byte-identical TIM alias counts - the content
        # is the same).  v45 exception: the DWAVE material's embedded image
        # is the 32x32 LIVE TILE (the engine redirect — func_8008E4EC —
        # makes the floor sample the animated tile, not the sheet); the
        # 128x64 sheet rides the SH1X.envEffects.waterRefract payload's
        # srcNibbles, and the variant stays the sheet decode for the report.
        img_dims = {e["name"]: (e["width"], e["height"])
                    for e in rep["validation"].get("embedded_images", [])}
        for v in rep.get("tex_variants_struct", []):
            if v["tex"] == "DWAVE" and any(
                    n.lower().startswith("dwave") and d == (32, 32)
                    for n, d in img_dims.items()):
                continue
            if not any((n.split("_pal")[0] == v["tex"] or
                        n.split("_pal")[0].upper() in tex_aliases.get(
                            v["tex"].upper(), ()))
                       and d == (v["w"], v["h"])
                       for n, d in img_dims.items()):
                rep["validation"]["errors"].append(
                    f"texture {v['tex']}: no embedded image with the expected "
                    f"{v['w']}x{v['h']} pixel dimensions")
        nerr = len(rep["validation"]["errors"])
        n_imp = sum(o["instances"] for o in rep.get("imported_objects", []))
        n_skip = len(rep.get("skipped_instances", []))
        if rep["meshes"] == 0:
            skipped.append(rep["room"])
            log.warning("%s: EMPTY (no geometry) - %s", stem, rep["output"])
        else:
            log.info("%s: %d meshes, %d prims, %d materials, %d images, "
                     "%.1f KiB — tex %d ok/%d missing, objs %d imported/"
                     "%d skipped, degraded=%s, %d validation errors",
                     stem, rep["meshes"], rep["primitives"],
                     rep["materials"], rep["images"], rep["bytes"] / 1024.0,
                     len(rep["tex_ok"]), len(rep["tex_missing"]),
                     n_imp, n_skip,
                     "YES" if rep.get("degraded") else "no", nerr)
        reports.append(rep)
        _log_room_extras(rep)

    # ---- write each whole-map GLB + overlap / coverage proof ----
    for pref in whole_prefixes:
        rooms_p, reps_p = map_rooms[pref], map_reports[pref]
        if args.dry_run:
            cov = map_coverage(pref, rooms_p, tree)
            occ = {}
            for r in rooms_p:
                occ.setdefault((int(r.x_pos), int(r.y_pos)), []).append(r.name)
            log.info("%s map (dry run): %d room(s) %s, cells %s, coverage "
                     "%d/%d original-rip rooms",
                     pref, len(rooms_p), [r.name for r in rooms_p],
                     {f"{c[0]},{c[1]}": n for c, n in sorted(occ.items())},
                     len(cov["rooms_in_input"]),
                     len(cov["rooms_in_original_rip"]) or len(rooms_p))
            continue
        builder = map_builders[pref]
        if not reps_p:
            log.error("%s map: no rooms exported successfully - map GLB "
                      "NOT written", pref)
            failed.append({"room": f"{pref}_MAP",
                           "error": "no rooms exported into the map"})
            continue
        map_path = os.path.join(out_dir, f"{pref}_MAP.glb")
        size = builder.write_glb(map_path)
        val = validate_glb(map_path, tex_aliases=tex_aliases)
        # embedded-texture cross-check for EVERY room of the map: each
        # decoded texture variant must appear as an embedded map image with
        # the TIM's pixel dimensions (an image named after a byte-identical
        # TIM alias counts - same content)
        img_dims = {e["name"]: (e["width"], e["height"])
                    for e in val.get("embedded_images", [])}
        for rep in reps_p:
            for v in rep.get("tex_variants_struct", []):
                # v45 DWAVE live-tile exception (the whole-map twin of the
                # per-room check above): the DR_WAVE TIM's 128x64 sheet
                # rides the SH1X.envEffects.waterRefract payload's
                # srcNibbles — the map GLB embeds the full sheet (128x64),
                # NOT the material-redirected live tile (32x32), and the
                # engine redirect (func_8008E4EC) samples the region
                # func_8008E5B4 rewrites per frame — an expected absence,
                # never a validation error (the same exception the per-room
                # twin has carried since v45).
                if v["tex"] == "DWAVE" and any(
                        n.lower().startswith("dwave") and d == (32, 32)
                        for n, d in img_dims.items()):
                    continue
                if not any((n.split("_pal")[0] == v["tex"] or
                            n.split("_pal")[0].upper() in tex_aliases.get(
                                v["tex"].upper(), ()))
                           and d == (v["w"], v["h"])
                           for n, d in img_dims.items()):
                    val["errors"].append(
                        f"{rep['room']}: texture {v['tex']}: no embedded image "
                        f"with the expected {v['w']}x{v['h']} pixel dimensions "
                        f"in {pref}_MAP.glb")
        overlap = analyze_map_overlap(pref, rooms_p, reps_p, builder, val)
        coverage = map_coverage(pref, rooms_p, tree)
        verts = sum(builder.json["accessors"][p["attributes"]["POSITION"]]["count"]
                    for m in builder.json["meshes"] for p in m["primitives"])
        tris = sum(builder.json["accessors"][p["indices"]]["count"] // 3
                   for m in builder.json["meshes"] for p in m["primitives"])
        os_ = overlap["summary"]
        n_orig = len(coverage["rooms_in_original_rip"]) or len(rooms_p)
        mrep = {
            "map": pref,
            "legacy_check": (
                "sh_ipd2obj (legacy C) has NO whole-map mode: it converts each "
                "file separately, one OBJ per IPD.  Its default WORLD "
                "POSITIONING (local + cell * signed cell-index from the file "
                "name) is what this map export generalizes per room, so the "
                "combined <PREFIX>_MAP.glb equals the union of the legacy "
                "per-room OBJs (same grid placement) in one file.  CELL "
                "STRIDE (v8): the engine's CHUNK_SIZE = 40.0f = 10240 units "
                "(decomp terrain.h / world_map.c), rectified from the legacy "
                "tool's measured 10246 - rooms shift by 6 units per cell "
                "toward the engine-true placement."),
            "output": map_path, "bytes": size,
            "rooms": [r.name for r in rooms_p],
            "cells": {rep["room"]: rep["grid_pos"] for rep in reps_p},
            "meshes": builder.stats["meshes"],
            "primitives": builder.stats["primitives"],
            "materials": len(builder.json["materials"]),
            "images": len(builder.json["images"]),
            "nodes": len(builder.json["nodes"]),
            "vertices": verts, "triangles": tris,
            "validation": val,
            "overlap_analysis": overlap,
            "coverage": coverage,
            "degraded_rooms": [rep["room"] for rep in reps_p
                               if rep.get("degraded")],
            "rooms_with_missing_textures": [rep["room"] for rep in reps_p
                                            if rep["tex_missing"]],
        }
        whole_maps.append(mrep)
        log.info("%s map: %d rooms (%d/%d original-rip rooms present), "
                 "%d meshes, %d prims, %d materials, %d images, %d nodes, "
                 "%d verts, %d tris, cell occupancy %d distinct / %d "
                 "stacked, overlap verdict: %s (%d boundary-contact pairs, "
                 "%d flagged), %d validation errors, %.1f KiB -> %s",
                 pref, len(rooms_p), len(rooms_p), n_orig,
                 mrep["meshes"], mrep["primitives"], mrep["materials"],
                 mrep["images"], mrep["nodes"], verts, tris,
                 os_["distinct_cells"], os_["stacked_cells"],
                 os_["verdict"], os_["adjacent_boundary_contact_pairs"],
                 os_["flagged_pairs"], len(val["errors"]), size / 1024.0,
                 map_path)
        if coverage["missing_from_input"]:
            log.warning("  %s map: PARTIAL - missing original-rip rooms not "
                        "in the input: %s", pref,
                        coverage["missing_from_input"])
        for e in val["errors"]:
            log.error("  %s_MAP VALIDATION: %s", pref, e)
        for w in val["warnings"]:
            log.warning("  %s_MAP validation warning: %s", pref, w)
    if whole_prefixes and not args.dry_run:
        log.info("whole-map exports: %s",
                 ", ".join(f"{m['map']} ({len(m['rooms'])} rooms, "
                           f"{m['bytes'] / 1024.0:.1f} KiB)"
                           for m in whole_maps) or "none")
    # ---- the completion aggregate (the log law's totals line) ----
    if reports or failed or skipped:
        log.info("done: %d room(s) exported, %d failed, %d empty — "
                 "%.1f MiB -> %s", len(reports), len(failed), len(skipped),
                 sum(r["bytes"] for r in reports) / 1048576.0, out_dir)
    resolver.stats["png_conversions"] = sum(
        r.get("png_conversions", 0) for r in reports)
    # ---- object-reference resolution aggregates ----
    o_stats = {"references": len(resolver.object_ledger)}
    by_status = {}
    by_strategy = {}
    for r in resolver.object_ledger:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
        if r.get("strategy"):
            by_strategy[r["strategy"]] = by_strategy.get(r["strategy"], 0) + 1
    o_stats["by_status"] = by_status
    o_stats["by_strategy"] = by_strategy
    total_skipped_inst = sum(len(r.get("skipped_instances", []))
                             for r in reports)
    summary = {
        "input": in_dir, "output": out_dir,
        "mode": ("whole-map (" + ", ".join(whole_prefixes) + ")"
                  if whole_prefixes else "per-room (default)"),
        "search_roots": resolver.roots,
        "texture_discovery": {**resolver.discovery_stats, "tim": tims},
        "texture_resolution": {
            "stats": resolver.stats,
            "unresolved_names": resolver.unresolved_names(),
            "resolutions": resolver.resolutions,
        },
        "plm_discovery": {**plm_stats, "errors": plm_index.errors},
        "object_resolution": {
            "stats": o_stats,
            "unresolved_references": [r for r in resolver.object_ledger
                                      if r["status"] not in
                                      ("resolved", "resolved_flag_library")],
            "skipped_instances_total": total_skipped_inst,
            "skipped_instances": [
                s for r in reports
                for s in r.get("skipped_instances", [])],
            "imported_objects": [
                {"room": r["room"], **o}
                for r in reports for o in r.get("imported_objects", [])],
            "ledger": resolver.object_ledger,
        },
        "texture_reconciliation": {
            r["room"]: r.get("texture_reconciliation", {}) for r in reports},
        "processed": len(reports) + len(failed),
        "exported": len(reports), "failed": failed, "empty": skipped,
        "whole_maps": whole_maps,
        "rooms_degraded": [
            {"room": r["room"],
             "reasons": r.get("degradation_reasons", []),
             "skipped_instances": len(r.get("skipped_instances", []))}
            for r in reports if r.get("degraded")],
        "rooms_with_missing_textures": [r["room"] for r in reports
                                        if r["tex_missing"]],
        "leaf_billboards_dropped_total": sum(
            r.get("leaf_billboards_dropped", {}).get("anchors_dropped", 0)
            for r in reports),
        "rooms_with_dropped_leaf_billboards": [
            {"room": r["room"],
             "anchors_dropped": r.get("leaf_billboards_dropped", {}).get(
                 "anchors_dropped", 0),
             "clusters": r.get("leaf_billboards_dropped", {}).get(
                 "clusters", {})}
            for r in reports if r.get("leaf_billboards_dropped")],
        "rooms_with_validation_errors": [r["room"] for r in reports
                                         if r["validation"]["errors"]],
        "resolver_stats": resolver.stats,
        "rip_root_census": _census,
        "reports": reports,
    }
    if args.report:
        with open(args.report, "w") as fh:
            json.dump(summary, fh, indent=1, default=str)
        log.info("report written to %s", args.report)
    if args.texture_report:
        with open(args.texture_report, "w") as fh:
            json.dump({"discovery": summary["texture_discovery"],
                       "resolution": summary["texture_resolution"],
                       "per_room_reconciliation":
                           summary["texture_reconciliation"]}, fh, indent=1)
        log.info("texture report written to %s", args.texture_report)
    if args.plm_report:
        with open(args.plm_report, "w") as fh:
            json.dump({"plm_discovery": summary["plm_discovery"],
                       "object_resolution": summary["object_resolution"]},
                      fh, indent=1, default=str)
        log.info("PLM/object report written to %s", args.plm_report)
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
