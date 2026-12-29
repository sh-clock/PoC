# SH1X — Silent Hill 1 IPD→glTF extras schema v2.0

Status: DRAFT (this session). Implementation: `tools/ipd2gltf.py` emits it.

## Goal

Carry **every bit of the source IPD (+ embedded PLM) data** in the GLB so:

1. A **stock glTF viewer** renders the room (with the usual z-buffer artifacts —
   documented, unavoidable in pure glTF; geometry is emitted at authored
   positions with NO separation offsets).
2. A **special software renderer** (fog_poc / wallpaper / camtrack) reads
   `extras.SH1X` and reproduces the PS1 engine's painter's-algorithm composite
   **byte-identically** to the game's necessary inputs — no name tables, no
   hacks, no inferred values: the renderer logic matches
   `shdecompilations/silent-hill-decomp` exactly.

## Placement

```
scene.extensions.SH1X (top-level scene extension on scene 0? NO — glTF forbids
                       custom top-level keys; we use scene.extras.SH1X)
```

glTF 2.0 allows `extras` on: scenes, nodes, meshes, materials, accessors...
We use:

- `scenes[0].extras.SH1X` — the room-level verbatim container (header,
  modelInfos, modelBuffers incl. instances/billboards/subchunkRanges,
  subcell table, modelOrder, collision, embedded PLM, texture list,
  file identity). **Byte-identical** reconstruction is possible from this
  node alone.
- `nodes[i].extras.SH1X` — per-instance references for renderer convenience:
  `{ room: <room name>, buffer: <idx>, object: <name>,
     plm_object: <idx into SH1X.plm.objects>, objIdx: <int — the IPD
     modelInfos index, the engine's obj_id> }`, plus the SIBLING keys
  `ot_base: <int>` and `field_B_1: <int>` at the `extras` top level
  (NOT inside SH1X) on every instance node and its `_mN` mesh children.
  (Derived data, *redundant* by design: every value is derivable from the
  scene-level container; the C engine's loader is simpler this way.
  v48 RIP-8: `add_seq` dropped — the consumer parsed but never read it.
  W102 A6-F4 doc fix: the key is `objIdx`, emitted since v14 — the old
  `instance: <idx>` spelling in this doc never matched the emitter.)
- `meshes[i].extras.SH1X` — per-mesh engine view — **NOT EMITTED** (W102
  A6-F4): no ripper vintage ever wrote a mesh-level extras block, and the
  C engine walks NODE extras only (`sh_node_ot_base`/`SH1X.buffer`,
  sh1_sh1x_ot.c:40-97) — the per-mesh data rides the scene-level
  `SH1X.plm.objects[].meshes[]` verbatim container instead. The node
  extras' `ot_base`/`field_B_1` (on every `_mN` child) is the per-mesh
  contract that survives.

## Scene-level container (the verbatim payload)

```
SH1X = {
  schema: "SH1X",  version: 2,
  room: "HP0003",
  file: { name: "HP0003.IPD", size: 47104, sha256: "..." },

  header: {          // s_IpdHeader, FILE bytes 0x00..0x54 (84 bytes)
    magic: 20, isLoaded: 0, chunkX: 0, chunkZ: 3,
    lmHdrOff: 4372,                    // 0x1114
    modelInfoCount: 9, modelBufferCount: 9, modelOrderSize: 54,
    padC: [0,...8 zeros],              // bytes 0x0C..0x14, verbatim
    modelInfosOff: 0x188, modelBuffersOff: 0x218,
    textureCount: 0,                   // u8 @0x1C
    subcellTable: [ [ [start,count] x5 ] x5 ],   // bytes 0x1D..0x51 verbatim
    modelOrderOff: 0x47C,
    raw: "<base64 of the 84 header bytes>"
  },

  modelInfos: [ {     // 9 x s_IpdModelInfo (16B each), verbatim
    isExternal: 0, pad: [0,0,0], name: "BM11_FAR", modelHdrPtr: 0,
    raw: "<base64 16B>"
  } ],

  modelBuffers: [ {   // 9 x s_IpdModelBuffer (24B), verbatim
    modelInstanceCount: 1, billboardInstanceCount: 0, subchunkCount: 1, pad: 0,
    minX: 5427, maxX: 5529, minZ: 3481, maxZ: 6040,     // raw s16 Q7.8
    modelInstancesOff: 0x2F0, billboardInstancesOff: 0x314, subchunkRangesOff: 0x314,
    instances: [ {     // 36B each, verbatim
      objIdx: 0, rt: [4096,0,0, 0,4096,0, 0,0,4096], pad: 0,
      t: [5939, -461, 5530],            // s32 Q8 raw
      raw: "<base64 36B>"
    } ],
    billboards: [ { offset: [s16 x3], idx: s8, pad: s8, raw } ],  // 8B each
    subchunkRanges: [ { minX,maxX,minZ,maxZ, raw } ],              // 8B each
    raw: "<base64 24B>"
  } ],

  modelOrder: [0,1,2,...],            // u8 x modelOrderSize, verbatim

  collision: {          // s_IpdCollisionData @0x54, verbatim
    positionX: 0, positionZ: 30720,   // s32 Q23.8
    counts: {splitV: 75, surf: 9, poly: 75, cyl: 0},
    splitVertices: [ {x,y,z, raw} x75 ],       // s16 Q7.8, 6B each
    surfaces: [ { offset:[3], floorType, disableHeight, surfaceCacheIdx,
                   triggerFlagIdx, slopeGradientX, slopeGradientZ, raw } x9 ],
    polygons: [ { offsetX, offsetY, offsetZ (Q7.8 decoded), triggerFlagIdx,
                   splitVertexIdx0/1, surfaceIdx0/1, raw } x75 ],  // 10B each
    cylinders: [ {...} x0 ],
    cellSize: 512, cellCountX: 20, cellCountZ: 20,
    shapeAllocs: [ {shapeLutIdx, surfaceLutIdx} x401 ],
    shapeLut: [u8 x226], surfaceLut: [u8 x25],
    shapePassCounter: 0, stampBuffer: [u8 x256],
    raw: "<base64 of the whole collision block>"
  },

  plm: {              // the embedded LM (s_LmHeader), verbatim
    magic: 0x0630, version: 6, isLoaded: 0,
    materialCount: 3, modelCount: 11,
    order: [0..10],
    materials: [ { name: "HP1F012", texPtr: 0, fieldC:0, fieldD:0,
                   fieldE:0, fieldF:0, field10:0, field12:0,
                   uv14: [0,0], uv16: [0,0], raw: "<base64 24B>" } ],
    objects: [ {      // s_ModelHeader 16B, verbatim
      name: "NULL", meshCount: 9, vertexOffset: 0, normalOffset: 0,
      flagsByte: 0,       // bit0 B0, bits1-3 B1, bits4-5 B4, bits6-7 B6
      meshes: [ {     // s_MeshHeader 24B, verbatim
        primitiveCount, vertexCount, normalCount, unkCount3,
        packs: [ {   // s_Primitive 20B, VERBATIM — the renderer's raw input
          u0,v0, cba, u1,v1, b6, b7, u2,v2, u3,v3,
          faces: [4], normalSlots: [4],
          // v40 audit (D-F5): texIdx/stp decode from B7, not b6 — the
          // decomp's s_Primitive bits1 union (model.h): byte 0x6 = field_6
          // (runtime-only, set to s_Material::field_E at load), byte 0x7 =
          // materialIdx:7 | isTransparent:1 (the u16 flags bit 15 the
          // engine tests, bodyprog_80056D8C.c:850/1152). The ripper has
          // always parsed b7 (ipd2gltf.py _Primitive b7 comment); b6 is
          // 0x00 in ALL 4,771 packs of the shipped archives — the old
          // doc decode bound material 0 for 737/1310 HP0003 packs.
          texIdx: b7&0x7F, semiTransparent: (b7>>7)&1,
          raw: "<base64 20B>"
        } ],
        vertsXY: [ [s16,s16] xN ], vertsZ: [ s16 xN ],
        normals: [ {nx,ny,nz,slotCount} xN ],
        slots: [ u8 xN ],
        headerRaw: "<base64 24B>"
      } ],
      // W102 A6-F4 doc fix: the verbatim 16B blob key is `headerRaw`
      // (the emitter's name since v14; the old `raw` spelling here never
      // matched the emission). Same for meshes[].headerRaw above.
      headerRaw: "<base64 16B>"
    } ]
  },

  textures: [ { name: "HP1F012", tim: "<base64 of the whole TIM file>",
                clutX:.., clutY:.., ... } ],   // the referenced TIMs verbatim

  render: {          // derived, redundant, for consumer convenience (verified
                     // to be pure functions of the verbatim data above)
    otShift: 1,
    otBaseOfFlagB1: {0:2, 1:0, 2:4, 3:33, 4:66, 5:99},   // func_800571D0
    mapCell: 10240, scale: 1/256,
    farCullQ8: ...,   // engine far plane
    addOrder: "buffers(file order) -> instances -> billboards; meshes in PLM order; packs in order"
  }
}
```

## Coverage matrix (every IPD/PLM byte → SH1X field)

| Source bytes | SH1X location | Verbatim raw | Decoded fields |
|---|---|---|---|
| IPD header 0x00–0x54 (84B) | header | ✔ raw b64 | magic, isLoaded, chunkX/Z, lmHdrOff, counts, padC[8], modelInfosOff, modelBuffersOff, textureCount, subcellTable[5][5][2], modelOrderOff |
| modelInfos 9x16B | modelInfos[] | ✔ | isExternal, pad3, name, modelHdrPtr |
| modelBuffers 9x24B | modelBuffers[] | ✔ | counts, AABB Q7.8 raw s16, offsets |
| instances 9x36B | modelBuffers[].instances[] | ✔ | objIdx, rt[9], pad, t[3] |
| billboards n x8B | modelBuffers[].billboards[] | ✔ | offset[3], idx, pad |
| subchunkRanges n x8B | modelBuffers[].subchunkRanges[] | ✔ | minX/maxX/minZ/maxZ |
| modelOrder 54B | modelOrder[] | ✔ (array) | — |
| collision header 0x54–0x88 (52B) | collision | ✔ (inside raw) | posX/Z, counts, offsets, cellSize, cells, LUT sizes, passCounter |
| stampBuffer 256B | collision.stampBuffer | ✔ | — |
| splitV 75x6B | collision.splitVertices[] | ✔ | x,y,z |
| surfaces 9x12B | collision.surfaces[] | ✔ | offset, floorType, disableHeight, cacheIdx, trigIdx, gradients |
| polygons 75x10B | collision.polygons[] | ✔ | offsets, trigIdx, split/surface indices |
| cylinders n x10B | collision.cylinders[] | ✔ | floorType, disableHeight, trigIdx, offset, radius |
| shapeAllocs 401x4B | collision.shapeAllocs[] | ✔ | lut index pairs |
| shapeLut 226B | collision.shapeLut | ✔ | — |
| surfaceLut 25B | collision.surfaceLut | ✔ | — |
| PLM header 20B | plm | ✔ | magic, version, counts, offsets |
| PLM order | plm.order | ✔ | — |
| materials 3x24B | plm.materials[] | ✔ | all 9 fields incl. texPtr |
| objects 11x16B | plm.objects[] | ✔ | name, meshCount, vertexOffset, normalOffset, flagsByte |
| meshes n x24B | plm.objects[].meshes[] | ✔ | counts + 5 offsets |
| packs n x20B | ...meshes[].packs[] | ✔ | u/v x4, cba, b6, faces[4], normalSlots[4] |
| vertsXY n x4B | ...meshes[].vertsXY | ✔ | — |
| vertsZ n x2B | ...meshes[].vertsZ | ✔ | — |
| normals n x4B | ...meshes[].normals[] | ✔ | nx,ny,nz,slotCount |
| slots n x1B | ...meshes[].slots | ✔ | — |
| TIM files | textures[] | ✔ whole-file b64 | parsed dims for reference |

**Nothing is dropped, reinterpreted, or replaced.** Unknown/pad bytes ride along
in the `raw` base64 blobs AND as explicit arrays where their layout is known.

## Renderer contract (the consumer side — decomp-verbatim)

1. Read `SH1X` from `scenes[0].extras` (fallback: per-node extras).
2. Rebuild in memory: `modelInfos`, `modelBuffers` (with instance transforms),
   `modelOrder`, the subcell table, and the PLM object/mesh/pack tables.
3. Per frame (decomp `WorldMap_Draw`):
   - subcell (z,x) from camera → range `[start, start+count)` of modelOrder;
   - for each buffer index in range: `WorldMap_SubchunkVisibleCheck`;
   - for each instance: set `modelCoord.workm = rt,t` (+chunkEdge), walk
     meshes; `Gfx_MeshDraw` semantics:
     - quad depth = MAX of 4 vertex SZ (Q8), `<=32→32`, `>far→skip`;
     - bucket = `ot_base + (maxZ >> 3)` (otShift 1);
     - backface cull = dual gte_NormalClip test;
     - semi-transparency from pack b6 bit 7 (engine bit15 of the u16);
   - billboards after the buffer's instances.
4. OT walk far→near, LIFO within bucket. No z-buffer anywhere.

W87-G note (the GLB-native consumer): the shipped PoC consumer (fog_poc)
is GLB-NATIVE for steps 2-3 — `glb_walk_node` walks the glTF nodes/
accessors directly (sh1_sh1x_ot.c) and reads only the WINDOW data from
`SH1X` (subcell table, modelOrder, modelBuffers AABBs/subchunk ranges,
ot_base/buffer per node). The rebuild-in-memory steps above are the
contract for VERBATIM-CONTAINER consumers (other tools that reconstruct
the IPD/PLM from the raw blobs); `tools/tests/sh1x_roundtrip.py` proves
the container is a lossless byte-identical IPD+PLM+TIM source for them.

## v33 additions (S20)

### `sh1x["env"]` — the room's ORIGINAL environment (optional)

Present on v33+ room GLBs. Resolved at rip time from the decomp map
overlay headers (`src/maps/mapN_sMM/header.c` field_16/field_17 — the
original data) + `MAP_INFOS` flags + the `WorldEnv_MapPresetSet` switch
(effects.c:220-267) + the `D_800A9F80..A98` table (effects.c:22-28).
Both presets are the verbatim `WORLD_ENV_PRESETS[21]` (map_info.c:8-387)
— decoded floats (Q12 macros evaluated) + 3-component colors, with the
raw enums alongside the labels (`fogModeRaw`/`lightModeRaw`).

```
"env": {
  "presetIdx0": 7, "presetIdx1": 4,     // the pair (off / flashlight-on)
  "field16": 2, "field17": 0,           // the map header's own fields
  "weather": "none",                    // field_17 as the boot recipe
  "mapType": "SU", "mapFlags": "TwoActiveChunks|Interior",
  "overlay": "MAP1_S02",
  "preset0": { ...full preset... }, "preset1": { ... },
  "src": "<the derivation citation>",
  "contested": true,                    // ONLY when the room cell is
  "envAlternates": [ ... ]              // claimed by overlays with
                                        // different field_16 (floors
                                        // share cells — 17 of 493 rooms)
}
```
Consumers boot `presetIdx0/1` by default (the PoC v33 + the wallpaper
v10.2 do; CLI/camdat envs still override). `contested` rooms: the
primary is the share-weighted pick — offer the alternates if desired.

### material `extras.SH1X.waterLive` — the live DR_WAVE tile

The sewer IPDs carry a material named `"DWAVE"`; the engine redirects
it at EVERY chunk load (`WorldMap_ChunkPropertiesSet` →
`func_8008E4EC`, lens_flare.c:502-507 + map.c:1167-1186) to tpage 13
(x=832) — the region `func_8008E5B4` rewrites per frame (the 32x32
two-quad composite at (832,224)). The ripper flags such materials:

```
"materials[i]": { ..., "extras": { "SH1X": { "waterLive": true,
  "src": "func_8008E4EC lens_flare.c:502-507 + ..." } } }
```
The PoC v33+ samples the ANIMATED tile for these materials (u/v wrap
mod 32); other consumers keep the static art (no-op contract).

## v45 additions (S22 — the water-texture audit)

The v33..v44 water encoding was BROKEN for every non-PoC consumer: the
MIZ floor prims' engine UVs are 15-bit page-texel coords (u 0..31,
v 224..255 — the 32x32 live tile at tpage base (832,0)), but the ripper
normalized them against the DR_WAVE sheet (128x64) — `v` landed at
3.5..3.98, OUT of glTF range, and the material texture was the raw
sheet decode. v45:

### the DWAVE material texture = the LIVE TILE (32x32)

`DWAVE_TILE0` — the ctr=0 composite of `func_8008E5B4`'s two quads
(exactly the first-frame tile the engine builds; byte-verified against
the PoC's engine-exact composite). The floor prims' `TEXCOORD_0` are
now TILE-relative: `(u/32, (v-224)/32)` — in [0,1] like every other
material. The old GLBs' UVs are distinguished by the extras: the v45
material carries the `"floor"` spec (below) — its absence marks the
legacy sheet-normalized form.

```
"materials[i]": { ..., "extras": { "SH1X": {
  "waterLive": true,
  "tileImage": "DWAVE_TILE0",
  "tile":   { "content": "...", "regen": "..." },
  "floor": {
    "draw": "func_80059E34 arg0==1 ...", "tpage": "(prim->u1&0x1FFFFF)|(0x140<<16)",
    "mode": "15-bit DIRECT color", "abr": "B-F SUBTRACTIVE",
    "flatColor": [56,56,56], "otBucket": 640, "fogVeil": "none",
    "farCull": "MIN(Q8(7.61) << (otShift+2), fog.farDistance)",
    "uvUnits": "engine prims: page-texel u 0..31 / v 224..255; glTF TEXCOORD_0 = (u/32, (v-224)/32)"
  } } }
```

### `envEffects.waterRefract` — the full DR_WAVE payload

Every DR/DRU room's `envEffects` block now carries the verbatim
DR_WAVE.TIM: `"pixels"` (b64 of the 4096 4bpp img_data bytes — the same
encoding as `SH1X.waterTex`), `"clut"` (the 2 rows, 16 u16 each), the
VRAM upload rects (`Fs_QueuePostLoadTim` + the `D_800A908C` descriptor),
and the `liveTile` spec: `vramRect [832,224,32,32]`, the two layer
windows (poly[0] opaque `u 0..32, v (ctr>>1)&0x1F..+32`; poly[1] ABR-1
additive `u ((ctr+1)>>2)&0x1F..+32, v 8..40`), the ctr advance rule
(`D_800AFDAC` ++ per frame with dt != 0 while the light stands inside a
water zone) and the STP note (every CLUT entry >= 0x8000 -> every
composite texel STP-set — only blue-field saturation bA+bB>31 clears bit
15, unreachable by the shipped art). Consumers regenerate the animated
tile from this payload alone — no hardcoded asset needed (the PoC v45
overrides its compiled-in defaults with it; absent = the defaults).

## v46-2 additions (S24/V47 — the field_B_4==2 additive-water class)

The corpus sweep (every IPD embedded PLM + every archive) found the
THIRD water-family class the v45 audit missed: objects with
`s_ModelHeader` byte-11 `field_B_4 == 2` — the engine dispatch
(`func_80057090`, bodyprog_80056D8C.c:136-164) sends them to
`func_80059D50(2)` -> `func_80059E34` **case 2** (:1469-1471):
`packedColor 0x2E808080` (semi ALWAYS ON, flat 128,128,128 = UNITY
modulate), tpage `(prim->u1 & 0x1FFFFF) | (0x20<<16)` (the pack's own
4bpp page X bits | bit 5: **ABR-1 ADDITIVE**, page Y = 0,
`gpu_types.h:158-161`), z-sorted OT bucket
`tag[MAX vertex SZ >> (otShift+2)]` (:1552-1559 — the arg0==2/3 branch,
NOT the fixed 640). Corpus: APU0002 `DRL2_ILI`, RSU01FF `FLOOR4_I`,
SC00FF `G_HIDE_I`/`R_HIDE_I`, SPU0401 `REF_NEAR` (5 objects, 4 rooms).

### material `extras.SH1X.waterAdd` — the additive-water class

```
"materials[i]": { ..., "alphaMode": "BLEND", "extras": { "SH1X": {
  "waterAdd": true,
  "floor": {
    "draw": "func_80059E34 arg0==2 ...", 
    "tpage": "(prim->u1 & 0x1FFFFF) | (0x20<<16) — own bits 0..4 | bit5",
    "mode": "4-bit CLUT (tpage bits 7-8 = 0), page Y = 0",
    "abr": "B+F ADDITIVE saturating (BackgroundPlusForeground, gpu_sw_backend.cpp:171-178)",
    "flatColor": [128, 128, 128],
    "otBucket": "z-sorted: tag[MAX vertex SZ >> (otShift+2)]",
    "fogVeil": "none", "farCull": "same as the water family (Q8(7.61) fog-gated MIN)",
    "uvUnits": "page-texel in-sheet u,v; glTF TEXCOORD_0 = (u/tim_w, v/tim_h) — STANDARD normalization"
  } } }
```

- The pack's own `stp` bit is NOT consulted on this path (0x2E
  unconditional); the per-texel blend gate is the CLUT entry's STP bit
  (gpu_sw_backend.cpp:139-156) — exactly what the `_STP` texture
  variant's alpha marks. So the class export = the stp=1 decode +
  BLEND for EVERY pack of the object, stp=0 packs included. A CLUT row
  with no STP entries yields has_alpha=false -> OPAQUE (engine-exact:
  no texel blends — verified: SPUM103F row 3 = 0/16 STP, so REF_NEAR
  draws fully opaque in the engine).
- The UV basis stays the STANDARD sheet normalization (verified:
  the five objects' prim UVs are all in-sheet, e.g. FLOOR4_I u
  128..255 v 0..127 on the 256-wide RSULH3 sheet).
- The static BLEND is the established ABR-approximation convention
  (the same `_STP` + alphaMode BLEND the stp=1 packs already get); the
  EXTRAS carry the verbatim engine contract for the accurate consumers.

### the DWAVE static-polish (glTF-native, contract-neutral)

The DWAVE (waterLive) material gains `pbrMetallicRoughness.
baseColorFactor [0.4375, 0.4375, 0.4375, 1]` — the glTF-native carrier
of the engine's flat modulate (0x2E383838 -> 56/128) — and the
DWAVE_TILE0 texture's sampler switches to NEAREST (9728/9728): stock
viewers now show the dark dapple at the subtract-term brightness with
texel-1:1 sampling instead of a smeared bright-gray plane. The PNG
stays the documented ctr=0 composite; the extras contract is
unchanged; the PoC ignores baseColorFactor for textured materials
(sh1_sh1x_ot.c:481-513 — untextured-only; the baseColorFactor read itself
at :492) so its engine-exact water path is
untouched (A/B-verified: DR01FE renders byte-identical).

### the billboard leaf punch-through (comment + rule fix)

The leaf decode's punch-through rule is the FETCHED-COLOR rule
(`texture_color.bits == 0` -> not drawn, swanstation
gpu_sw_backend.cpp:124 — the same rule the room-texture decode
applies), NOT the 4bpp index-0 rule the old comment asserted. Output
identical on the shipped asset (the real window references indices
0-8 and row-2 entry 0 is 0x0000); the rule + comment are now
hardware-exact.

## v50 additions (W70 — the game's own fixed cameras)

### `scenes[0].extras.SH1X.cameras` — the fixed-angle cameras block

Emitted per room GLB by `ipd2gltf._room_cameras(room, chunkX, chunkZ)`
(`glbs_extras_refresh.py --w70-cams` refreshes it in place; the room's
chunk coordinates read from the GLB's own `SH1X.header`):

- `source`, `axisMap`, `fovDeg` (53.1301 — the PS1-exact
  `SetGeomScreen(SCREEN_GEOM_DIST)` fov: 2*atan(112/224) NTSC /
  2*atan(120/240) PAL), `fovSrc`, `units`, `derivation` — the block's
  self-describing docs (the axisMap is the decomp->GLB frame map).
- `zoneCount` / `fixAngCount` — the OVERLAY-WIDE counts (the whole
  g_MapOverlayHdr.cameraPaths table; one overlay serves many rooms).
- `roomZoneCount` — the room's own filtered count.
- `zones[]` — the overlay's FULL verbatim zone records (the unbiased
  C initializer fields, Q4 meters / Q8_ANGLE degrees, the decomp
  Y-DOWN frame, END sentinels included) — the audit/re-derivation
  copy; the engine keeps only the counts.
- `fixedAngles[]` — the room's derived fixed cameras (concrete
  GLB-space `eye`/`watch`/`fovDeg`/`lensFlareIdx`/`zone` +
  `camMvType`/`fixAng`/`spot` records; FIX_ANG zones first, then the
  chase/road-family representatives; through-door skipped). The room
  filter: a zone is relevant when its `lim_sw` rect intersects the
  room's 40x40 m map chunk (`CHUNK_SIZE` ipd.h:19; the header grid
  cell n covers world [n*40, (n+1)*40) per axis — the terrain grid's
  floor semantics; the +0.5 m seam margin makes the boundary
  convention immaterial), and the camera derives AT THE ROOM (the
  sw-chunk intersection center). TWO more gates keep the chunk filter
  honest against the room's OWN geometry: W77 (audit D1) the
  representative SPOT must lie inside the room's collision extent +1 m
  (`SH1X.collision.splitVertices`, decomp meters), and W86 (audit c)
  the LOOK gate — the eye→watch ray's XZ projection must intersect
  the room's own RENDERED-geometry rect +1 m (the union world AABB of
  the GLB's nodes; `render_bounds` at emission, the GLB's own accessors
  at refresh) — a per-room GLB carries only its own chunk of
  geometry, so a camera that looks AWAY from the room renders the fog
  void in every consumer (the W86 audit class: RSRFEFF z6 / RSUFBFE
  z17 / RSUFC00 z11+z14 / RSUFCFE z18, 2.4-6.6% non-fog content,
  dropped; the RSU sewer IPDs carry the whole corridor's collision —
  RSUFC00 44×56 m vs its own 7×12.5 m mesh — so the D1 collision gate
  alone could not catch them). The LOOK test is XZ-only by design (the
  game's own cameras ride the mv_y bands above/below the visible
  band — the DR dock camera 4.3 m above the walkway). Capped at 32
  per room (the engine's `SH1X_MAX_FIXED_CAMS`; an overflowing block
  carries a `truncated` marker).

Consumer side: `sh1_scene.c` parses `fixedAngles` + `zoneCameras` into
the ONE `camFixed` array (the concatenation — the W79 index-stability
contract; strict numeric vec3s, |v| <= 1e5, degenerate fov -> the block
default, hostile block defaults -> 53.1301); `--fixcam N` boots the Nth
camera of that concatenation (overrides `--cam`; W86-d: past the true
fixed angles N reaches the chase/rail zone cameras — MOVING-camera
previews, NOT fixed angles — and the engine prints a `note:` line when
the booted entry is one); `camdat_resolve_fixcams` re-resolves a fixed
track's `fixCam` reference from the BOOTED GLB (position <- eye,
fov <- the game fov, AND the aim: the eye->watch euler in the app's
YXZ convention — `atan2(-dx,-dz)` yaw / `atan2(dy,hypot(dx,dz))`
pitch, reproducing `quat_from_lookat(eye, watch)` exactly); the
camtrack Game cameras panel suggests them in two visually separate
groups — FIXED ANGLES vs MOVING-CAMERA PREVIEWS (one click authors the
concrete camera + `fixCam`; the preview tracks are named
`"(moving preview)"` (pre-W89b GLBs) / `"(moving preview · −z/+1)"`
(their branch) on the current W89b corpus; see
`tools/tests/camtrack_fixcam_audit.mjs`).

## W87-G additions (the effect-texture blocks)

### `sh1x["fireTex"]` / `sh1x["glassTex"]` / `sh1x["acidTex"]` / `sh1x["smokeTex"]`

The four effect-family TEXTURE sheets (the waterTex contract, W39: the
verbatim 4bpp nibble sheet — LOW nibble = even u, row-major from the
upload origin — plus the CLUT rows the prims address; a missing TIM
resolves to no block and the consumer's compiled-in fallback sheet
stands). Emitters `ipd2gltf._room_{fire,glass,acid,smoke}_tex`.
W87-V3 reconciliation: `fireTex` SHIPS in the Fire rooms on main since
589c313/d28883b (the VERBATIM 128x136 FIRE.TIM as `SH1X.fireTex` in all
17 fire rooms / 18 GLBs, byte-faithful to `src/fire_tim_data.h`; the
engine override gate is `fw >= 128 && fh >= 136`); the branch's old
192-wide zero-padded shape was DROPPED in favor of main's verbatim-width
emission. glass/acid/smoke are still absent from the shipped corpus
(0/288) — refresh in place with `glbs_extras_refresh.py --fx-tex
--fx-tex-dir DIR` (the four families; fire also has main's narrower
surgical mode `--fire-tex --tim-root DIR`, Fire rooms only).

| block | TIM | payload | the family gate (build_sh1x) | decomp source |
|---|---|---|---|---|
| `fireTex` | FIRE.TIM | the VERBATIM 128x136 sheet (the authentic FIRE.TIM; every fire.c-addressed texel is u 0..127, v 0..135 — the consumer gate `fw >= 128 && fh >= 136`) + the 2 CLUT rows (224,8)/(224,9) | `effectTexFlag` contains Fire (MAP1_S05 Fire&#124;Ef, MAP3_S05/MAP4_S01) | env_effects.c:209-212 (D_800A9094.v=120, pixels → VRAM (832,120)) + fire.c sharedFunc_800CB040/800CB884 (the tier UVs; tpage 0x6D/0x4D/0x0D, clut 0x20E/0x24E) |
| `glassTex` | GLASS.TIM | the 64x64 sheet (the 4x4 shard grid) + the ONE CLUT row (224,0) (clut 0x000E) | `effectTexFlag == Glass` (MAP0_S01, env row gated !EventFlag_47) OR overlay MAP7_S01 (the Nowhere window-break cutscene reloads the sheet) | env_effects.c:130-135/197-198 (D_800A908C → VRAM (832,0)) + map7_s01_2.c:905 (the cutscene reload) + glass.c:273-280 (the 16x16 cell math, tpage 0x2D) |
| `acidTex` | BLOOD.TIM | the whole 128x128 sheet + the 2 CLUT rows (224,0)/(224,1) (clut 0x000E/0x004E) | overlay MAP4_S03 (the Twinfeeler-fight load) or MAP4_S05 (env Blood) | map4_s03.c:1840-1849 func_800DA718 (FILE_TIM_BLOOD_TIM → D_800A908C when EventFlag_323 && !325) + env_effects.c:160-162/220-222 + acid.c:142-156/334-364 (the 2x2 glob grid, tpage 0x2D/0x4D) |
| `smokeTex` | BLD.TIM | the 32x96 REGION only — BLD sheet texels u 224..255, v 160..255 (the three 32x32 puffs) + the ONE CLUT row (304,4) (clut 0x0113) | overlay MAP1_S01 or MAP6_S04 (the smoke family; BLD.TIM is the BOOT-loaded common sheet, nothing reloads at map load) | b_konami.c:43 → env_effects.c:125-128 (FILE_TIM_BLD_TIM → D_800A9084 → VRAM (704,0), CLUT (304,0..15)) + smoke.c:110-114 (u0 224, v0 160+32*field_B, tpage 0x2B) |

Common fields: `tim`, `bpp` (4), `width`, `height`, `pixels` (b64),
`clut` (rows of 16 raw u16, bit 15 = STP), `vram` (the upload origin +
CLUT position, NTSC), `tpage`/`tpages`, `clutWords`, `regions` (the
addressed UV windows with per-region decomp citations), `src` (the full
load chain). Consumer: `sh1_scene.c` parses all four (fireTex 1217-1256,
glassTex 1262-1297, acidTex 1303-1340, smokeTex 1347-1382) and OVERRIDES
the compiled-in sheets (`fire_tim_data.h`/`glass_tim_data.h`/
`acid_tim_data.h`/`smoke_tim_data.h`); the families themselves gate on
`SH1X.envEffects.effectTexFlag` + the overlay binding (sh1_main.c
3899-3952: fire `envFlagIsFire && fireOverlay`, glass
`envFlagIsGlass && glassOverlay`, acid/smoke overlay-only).

Engine-true nuance: MAP7_S01 rooms carry NO `envEffects` block
(`env_effects.c` has no MAP7_S01 row — the GLASS.TIM reload is the
cutscene's own `Fs_QueueStartReadTim`), so their glass family is
consumer-FORCED (`--glass`); the `glassTex` block still supplies the
authentic sheet for the override.

## W103 additions (the CLUT/4-8bpp/texture-window pipeline)

### material `extras.SH1X.rawTex` — the raw engine texture payload

The MESH material now ALSO carries the raw engine texture data (the
converter's RGBA8 image stays the DEFAULT — stock viewers and every
legacy consumer are untouched; the extras are ADDITIVE JSON-only, the
BIN chunk byte-identical, the corpus contract). Emitter:
`ipd2gltf._material_for`'s standard TEX path (every TIM-resolved room
mesh material; NOT the leaf billboards, NOT the waterLive/waterAdd
families — those keep their own contracts). Consumer:
`sh1_sh1x_ot.c`'s material parse (the malformed-block loud fallback
RGBA8 rule), fed to `sh1_raster.c`'s `rawtex_entry`/`rawtex_unpack` —
the mesh raster's OWN texel decode:

```
materials[i].extras.SH1X.rawTex = {
  width, height        // texel dims (4bpp: img_w * 4)
  bpp: 4 | 8          // the TIM's own depth (the 8bpp payload law)
  pixels: "<b64>"     // the TIM img_data bytes verbatim (4bpp: 2
                      //   texels/byte, LOW nibble = even u; 8bpp: 1
                      //   texel/byte, low byte = even texel)
  clut: [16|256 u16]  // the pack cba's block row — the FIXED row the
                      //   GPU looks up (swanstation gpu_sw_backend.cpp:96/:111)
  cba, stp            // the packet's own clut word + the material's
                      //   STP variant key (provenance)
  twin: { andX, orX, andY, orY, reg }   // the GPU texture window
}
```

THE RUNTIME LAW (the survey's missed-decomp-additions item, now closed):
the mesh raster samples through the GPU's own texel pipeline —
`texcoord = (u8 & twin.andX) | twin.orX` (gpu_sw_backend.cpp:87-88),
the 4bpp nibble / 8bpp byte fetch, the CLUT row lookup, the 0x0000
hole skip + the STP bit alpha — REPLACING the converter's offline
RGBA8 pre-expansion for mesh quads. The TWIN values emitted are the
ENGINE's own register state: the game NEVER queues a DR_TWIN (no
SetTexWindow call anywhere in the decomp src; the mesh packets of
func_8005AC50 bodyprog_80056D8C.c:1923-1931 carry only their own
cba/tpage words), so the register holds the power-on default —
mask 0 → and 255 / or 0, the IDENTITY on the u8 texel coordinate
(gpu.cpp:121 SetTextureWindow(0), gpu.cpp:1493-1495). The old
`iu %= tw` wrap is GONE: a coordinate that steps outside the sheet
(possible only for TIMs narrower than the u8 texel range) reads the
REST of the tpage on hardware — modeled as the established
stale-VRAM-as-0x0000 hole. GLBs predating W103 (no rawTex block) take
the RGBA8 fallback — the graceful no-op, byte-identical.

Verification (the A/B gates, this branch): BIN-chunk md5 identical
before/after the emission change on THRF9FD + DR01FE (fcc90cc4 /
9bae8441, the pristine-converter baseline); the runtime A/B — the
same binary over the rawTex GLB vs its rawTex-stripped twin (same
BIN) — renders BYTE-IDENTICAL on THRF9FD (e80af94f), DR01FE
(9282938f, the water room) and HP0003 (a655363e, the 128-wide
half-page TIM room), with FOGPOC_RAWTEXDBG proving the LIVE CLUT
samples ran; the t2 drivers suite 3294 checks / 0 FAILS / 0 warns;
VLM-compare of the A/B pair: functionally identical, no corruption.

## W122 additions (A3 — the DMS cutscene driver-semantics data)

`scenes[0].extras.SH1X.cutscenes.<NAME>.driver` gains the pinned
extension `msgs[]` / `charaStates[]` / `spawns[]` / `waits[]` (+ the
documented additive `sfxCalls[]`, `audioArrays{}`, `msgTexts{}`,
`gaps[]`, `semanticsLaw`) — `rows[]`/`anims[]`/`mapAnm` stay exactly
as-is.  The full field law, the BIN extraction laws and the 44-driver
census: **docs/DRIVER_SEMANTICS_CENSUS.md**; the extractor:
`tools/gen_driver_semantics.py` -> `tools/driver_semantics.json`; the
emitter: `tools/glb_dms_embed.py`; the gate:
`tools/tests/driver_semantics_test.py`.

## W183-AUD2: the audio block (`scenes[0].extras.SH1X.audio`)

The owner's full audio-stack law: "During the ipd conversion, the ambient
audio (if any) corresponding to the room should be extracted too. The
ipd2gltf ripper should embed this audio into the EXTRAs field of the gltf
generated. This should be recognised by all players. The audio should be
stored in a format that is as close to the original ps1 format as
possible. The ripper should be optimized to run in the default game rip
directory."

The exact layout (emitter: `tools/ipd2gltf.py` `_room_audio` /
`_ambient_embed` / `_room_bgm`; the room->sound mapping:
`tools/audio_bed_table.json`, generated by `tools/gen_audio_table.py`):

```
SH1X.audio = {
  schema:  "w95-audio-1",          // the versioned contract (NEVER renamed)
  format:  "SH1X-AMBIENT",         // W16X-A: the embed's identity marker —
                                   //   additive (the ILM-chara format
                                   //   precedent); all players surface it
  formatLaw: "...",                // the marker's own law string

  src: {                           // the room->sound chain PROVENANCE
    overlay:       "MAP0_S00",     // the room's overlay (header.c)
    ambienceIdx:   2,              // header.c .ambienceIdx (map.h:441)
    task:          170,            // g_AmbienceTaskLoad[idx]
                                   //   (song_control.c:38-44)
    vab:           "MEP000.VAB",   // g_AudioData[task-160].name
                                   //   (sd_call.c:1296, sd_dat.c:24)
    reverbDepth:   20,             // g_Sd_ReverbDepths[task-170]
                                   //   (sd_call.c:1314-1321)
    bgmEvent, bgmCmd, chain: "...",// the BGM side + the citation string
  },

  bed: [ { ... } ],                // W95-R5: the per-room LOOPING ambience
                                   //   rows the map code Sd_SfxPlay's
                                   //   (98 rows / 81 rooms) — each with
                                   //   voices[]: { vag, tone, center,
                                   //   shift, keyRange, toneVol, pan,
                                   //   mode, adsr, pitch, sampleRate,
                                   //   frames, loop{start,end,sustain},
                                   //   wav (b64 PCM16 mono + smpl),
                                   //   vagBytes (b64 RAW 4-bit SPU-ADPCM) }

  events: [ ... ],                 // the one-shot event rows (data-only
                                   //   under --audio bed)

  vab: {                           // W118: the WHOLE ambient .VAB bank —
    name, sha256, ps, ts, vs, mvol, fileSize,
    vabBytes: "<b64>",             //   BYTE-EXACT the disc file's first
    vabBytesSize, vabBytesLaw,     //   fsize bytes (pVAB + VabHdr 32 B +
    note: "..."                    //   ProgAtr[128] + VagAtr[16*ps] +
                                   //   u16 vag_size[256] + the ADPCM body)
  },

  ambient: {                       // W183-AUD1: the per-room AMBIENT
    schema: "w183-ambient-1",      //   PROGRAM EMBED (EVERY room with an
    src: { ...the same chain... }, //   ambience chain — 493/493 rooms)
    programs: [ {                   // the VAB's own program table:
      prog:    0,                   //   the RAW ProgAtr index (the sfx
      compact: 0,                   //   dispatch's vabProgIdx & 0xFF,
      tones:  4, mvol, mpan, mode, prior,   //   sd_call.c:423-424); the
                                   //   compacted index (smf_snd.c:1240-46)
      toneRows: [ {                 // the program's VagAtr rows — the
        tone, vag, center, shift,   //   SAME fields the bed voices carry
        keyRange: [min, max],       //   (SdVoKeyOn's selection law,
        toneVol, pan, mode, adsr     //   smf_snd.c:1250-1257): the pitch
      } ]                           //   is NOT precomputed — the player
    } ],                            //   derives it at play time
    vags: [ {                       // the SAMPLES: every VAG ONCE —
      vag:    1,                    //   byte-exact the disc's own slice
      bytes:  "<b64>",              //   through the engine's address law
      size:   12416,                //   (vh + sum(size[0..vag))*8, len
      frames: 21728,                //   size[vag]*8 — smf_io.c:1057-62);
      loop: { start, end, sustain } //   4-bit SPU-ADPCM blocks; the SPU
    } ],                            //   loop points from the block flags
    law: "..."                      //   (0x04/0x01/0x02)
  },

  bgm: {                           // W99-G (w99-bgm-1): the room's KDT
    schema: "w99-bgm-1",           //   background music — the SEQ side
    src: { bgmCmd, bgmEvent, kdt, vab, layerFlags, ... },
    events: [ ... ],               // the timed track rows (the KDT walk)
    vags: [ ... ],                  // the per-VAG dedupe table (W99-G1)
    kdt: {                         // W127: the RAW MusicSheet bytes —
      name, sha256, size, magic, division, tracks, trSizes,
      kdtBytes: "<b64>",           //   BYTE-EXACT the disc .KDT (Seqhdr
      kdtBytesSize, kdtBytesLaw, note //   + tr_size[] + the event streams)
    },
    vab: {                         // W127: the RAW MusicKeys bank —
      name, sha256, ps, ts, vs, mvol, fileSize,
      vabBytes: "<b64>",           //   BYTE-EXACT the disc .VAB's first
      vabBytesSize, vabBytesLaw, note  //  fsize bytes (SPU VAB id 3)
    }
  }
}
```

The near-PS1 storage laws (the "as close to the original ps1 format as
possible" contract), every payload BYTE-EXACT the disc files under the
rip's `SND/` dir:

- the ambient bank: `vab.vabBytes` (the whole .VAB — W118) beside the
  structured `ambient.programs[]/vags[]` (W183-AUD1) and the played
  `bed[].voices[].vagBytes/wav` (W95-R5/W101);
- the music pair: `bgm.kdt.kdtBytes` (the raw KDT/SEQ MusicSheet) +
  `bgm.vab.vabBytes` (the MusicKeys .VAB) beside the derived
  `bgm.events[]/vags[]` (W99-G1);
- the decode law carried in every `*BytesLaw` field: DuckStation
  `SPU::Voice::DecodeBlock` (16-byte block = 28 samples, the block flags
  carry the SPU loop points).

COVERAGE (the live corpus, the standard rip `/home/z/my-project/sh1_assets`):
**493/493 rooms** carry the `ambient` block (every overlay's
`.ambienceIdx` resolves to one of **34 distinct ambient VABs** under
`SND/`); **81 rooms** additionally carry `bed` rows (the map code
Sd_SfxPlay's a looping source — 98 rows); every room with a table row
carries its `bgm` block. 412 rooms carry the ambient program table with
NO bed rows (the game plays no looping ambience there — the W115/W118
sweep's proven verdict; the ambient block is data the map's own
Sd_SfxPlay law sounds exactly as the engine does).

PLAYER RECOGNITION (the "recognised by all players" contract — all four
parse the block and NAME it):
- the PoC engine C (`src/sh1_audio.c` `ambient_embed_parse`,
  sh1_audio.c:843-908): the status tail ", ambient progs=N vags=M" +
  the closure law + the first-VAG byte spot-check vs the retained bank;
- `tools/camtrack.html` v1.4.17 (`sh1xAmbientFromExtras`): the
  `audioState().ambient {schema, programs, vags, closure, spot}`
  observables + the "· ambient progs=N vags=M" note segment;
- the wallpaper twin (`app/src/main/cpp/sh1_audio.c`) and the lively
  twin (`src/Lively/Lively.Player.Sh1/sh1_audio.c`): the PoC TU carried
  (the twin-carry law) — the same parse, the same status tail.

Gates: `tools/tests/w183_ambient_corpus_test.py` (the corpus gate, 70/70)
+ `tools/tests/ambient_roombed_test.py` (the W127 owner-law gate) + the
round-trip gate `tools/tests/ambient_roundtrip_test.py` (rip -> EXTRAs ->
every player's parser recognizes the SAME bytes: the C tail, the camtrack
observables, the twins' carried-TU identity) +
`tools/tests/camtrack_ambient_embed_gate.mjs` (the camtrack structural +
live legs).
