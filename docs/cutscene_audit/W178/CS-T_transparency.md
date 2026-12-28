# CS-T — Cutscene character-model transparency audit (REPORT ONLY, no code changed)

Task: audit the character-model transparency mechanism of the Silent Hill 1 port
(`/home/z/my-project/repos/PoC`) against the original decompilation
(`/home/z/my-project/repos/decomp`). Known user-visible bug: **"Lack of
transparency — HALLWAY cutscene"** (characters that must render semi-transparent
render opaque).

Scope of this block: the `WorldGfx_CharaModelTransparentSet` mechanism ONLY
(prim semi-trans flag + CLUT STP patch + material blend mode + all call sites +
the port gap + fix design). Fog veil, water, particles, billboards are out of
scope except where needed to answer question 5(d).

**Verdict in one line:** the port has NO runtime equivalent of the engine's
per-character transparency toggle and NO ABE (semi-transparency) blend for
character models at all — neither the runtime CLUT STP patch (Dahlia/Kaufmann/
Alessa in cutscenes) nor the baked-in ILM-prim STP bit (GhostChildAlessa, etc.)
reaches the raster as a blend; every character texel draws opaque. That is
exactly the HALLWAY bug, and it also silently breaks HIDDEN1, LAST3, LAST4,
ENDAA/ENDAB, ENDBA/ENDBB.

---

## (A) The engine law (the original, verified)

### A.1 `WorldGfx_CharaModelTransparentSet` — full body

`src/bodyprog/world/draw.c:1034-1070` (address `0x8003D468`):

```c
void WorldGfx_CharaModelTransparentSet(e_CharaId charaId, bool isTransparent) // 0x8003D468
{
    s16           data[256];
    RECT          rect;
    ...
    model = g_WorldGfxWork.registeredCharaModels[charaId];   // draw.c:1043
    Lm_TransparentPrimSet(model->lmHdr, isTransparent);      // draw.c:1044

    rect.x = model->texture.clutX;                           // draw.c:1046
    rect.y = model->texture.clutY;                           // draw.c:1047
    rect.w = 16;                                             // draw.c:1048
    rect.h = 16;                                             // draw.c:1049

    DrawSync(SyncMode_Wait);                                 // draw.c:1051
    StoreImage(&rect, &data);                                // draw.c:1052

    for (y = 0, i = 0; y < 16; y++)                          // draw.c:1054
        for (x = 0; x < 16; x++, i++)
        {
            if (!isTransparent)
                data[i] &= SHRT_MAX;                         // draw.c:1060 — 0x7FFF, clears bit 15 (STP)
            else
                data[i] |= 1 << 15;                          // draw.c:1064 — sets bit 15 (STP)
        }

    LoadImage(&rect, &data);                                 // draw.c:1069
}
```

It does exactly two things to the registered chara model:

1. **Prim flag** — `Lm_TransparentPrimSet(model->lmHdr, isTransparent)`
   (draw.c:1044) flips one bit in **every primitive of every mesh of every
   model** in the character's LM (ILM) data.
2. **CLUT STP patch** — reads the model's palette bank back from VRAM
   (`StoreImage` of the 16x16 halfword rect at `(model->texture.clutX,
   model->texture.clutY)` = **256 CLUT entries**), ORs `1<<15` into **all 256
   entries** (or ANDs `SHRT_MAX` = `0x7FFF` to clear), writes it back
   (`LoadImage`). `DrawSync(SyncMode_Wait)` at draw.c:1051 blocks until the GPU
   is idle before the VRAM read, so no in-flight primitive races the readback.

Note the rect is the **whole 16x16 bank** (16 rows x 16 entries). The chara TIMs
are 4bpp with 6-12 palette rows (light levels — see A.7); the patch covers all
rows plus stale entries.

### A.2 `Lm_TransparentPrimSet` — exactly what it writes

`src/bodyprog/gfx/materials.c:18-37` (address `0x80056244`) — **not** in a
libkmath/lm header; the decomp has it in `src/bodyprog/gfx/materials.c`
(declared `include/bodyprog/gfx/materials.h:4`):

```c
void Lm_TransparentPrimSet(s_LmHeader* lmHdr, bool isTransparent) // 0x80056244
{
    ...
    for (curModelHdr = &modelHdrs[0]; curModelHdr < &modelHdrs[lmHdr->modelCount]; curModelHdr++)
        for (curMeshHdr = &curModelHdr->meshHdrs[0]; ...; curMeshHdr++)
            for (prim = &curMeshHdr->primitives[0]; ...; prim++)
                prim->bits1.bits.isTransparent = isTransparent;   // materials.c:33
}
```

`s_Primitive` (`include/bodyprog/formats/model.h:22-45`): `bits1` is a `u16` at
prim offset `0x6`; byte `0x6` = `field_6` (the tpage-attribute low byte, set
from the material), byte `0x7` = `materialIdx:7 | isTransparent:1`
(model.h:33-35). So **`isTransparent` is bit 15 of `prim->bits1.flags` = bit 7
of prim byte 0x7** — the top bit of the ILM file's per-primitive `t_page` word
(docs/file_formats/lm.ksy:160-163).

### A.3 Where that bit becomes the GPU code word

Character models are `field_B_0` models: the draw chain is
`npc_main.c:356` (`charaUpdateFuncs`) → `WorldGfx_CharaDraw`
(draw.c:1250-1292) → bone draw `func_80045534` → **`func_80057090`
(bodyprog_80056D8C.c:129-165)** → (modelHdr->field_B_0 set, :155-158)
`func_8005A21C` (:1569) → **`func_8005AC50`** (:1896). In `func_8005AC50` the
packet code word is built as:

- triangle: `poly.gt3->code = ((prim->bits1.flags >> 15) * 2) | 0x34;`
  (bodyprog_80056D8C.c:1968)
- quad:     `poly.gt4->code = ((prim->bits1.flags >> 15) * 2) | 0x3C;`
  (bodyprog_80056D8C.c:2027)

`0x34`/`0x3C` are POLY_GT3/POLY_GT4; `isTransparent ? 2 : 0` **sets bit 1
(value 2) of the primitive code word = the PS1 GPU semi-transparency flag
(ABE)**. The same u16 is also copied into the packet's tpage word
(bodyprog_80056D8C.c:1970-1971, `*(s32*)&poly.gt3->u1 = *(s32*)&prim->u1 &
0xFFFFFF` — tpage = `prim->bits1.flags`, whose bits 0-7 are the material's
tpage-attribute byte) and the packet CLUT word = `prim->bits0 +
g_WorldEnvRenderWork.clutY<<16` (:1923, :1970 — the light-level palette row
offset added at draw time).

### A.4 `WorldGfx_CharaModelMaterialSet` — body and callers

`src/bodyprog/world/draw.c:1072-1079` (address `0x8003D550`):

```c
void WorldGfx_CharaModelMaterialSet(s32 charaId, s32 blendMode) // 0x8003D550
{
    model = g_WorldGfxWork.registeredCharaModels[charaId];                       // :1076
    Lm_MaterialFileIdxApply(model->lmHdr, CHARA_FILE_INFOS[charaId].textureFileIdx,
                            &model->texture, blendMode);                         // :1077
    Lm_MaterialFlagsApply(model->lmHdr);                                         // :1078
}
```

`Lm_MaterialFileIdxApply` (materials.c:79-100) → `Lm_MaterialFsImageApply`
(:110-128) → `Material_FsImageApply` (:130-160), which repacks the material's
tpage-attribute byte:

```c
mat->field_E = ((image->tPage[0] & 0x3) << 7) |   // X bits of texture page
               ((blendMode & 0x3) << 5)    |      // Semi-transparency blend mode  (materials.c:155)
               (image->tPage[1] & (1 << 4)) |     // dither/texture-depth flag
               (image->tPage[1] & 0xF);           // Y bits + color depth
```

i.e. **blendMode lands in tpage bits 5-6 = the PS1 ABR (semi-transparency
ratio) field**. `Lm_MaterialFlagsApply` (materials.c:229-267) then pushes the
changed `field_E` into every prim of the matching material:
`curPrim->bits1.bits.field_6 = mat->field_E` (materials.c:293, inside
`Model_MaterialFlagsApply` :269-311).

**Callers:** exactly ONE call site in the whole game —
`src/maps/map7_s03/map7_s03_3.c:6762`:
`WorldGfx_CharaModelMaterialSet(Chara_BloodyIncubator, 0);` (blendMode 0 =
`BlendMode_Average`), fired at func_800E62CC case 19, immediately after
`WorldGfx_CharaModelTransparentSet(Chara_BloodyIncubator, true)` at :6761.
No `src/maps/` call passes any other value; there are no other callers (grep
over the whole decomp `src/`).

### A.5 The GPU law: CLUT STP + prim ABE → blended rendering; which ABR

PS1 rule (as implemented by the reference software GPU the port itself cites —
`sh1_raster.c:1255-1259` quotes swanstation `gpu_sw_backend.cpp:124-157`):

- A texel whose CLUT entry is `0x0000` is a hole (never drawn).
- With the primitive's **ABE bit set (code word bit 1)** a texel whose **CLUT
  entry has STP (bit 15) set** is blended with the framebuffer using the ABR
  mode from the **texture page attribute bits 5-6**; a texel with STP clear
  writes opaque.
- The foreground F is the gouraud-modulated texel (`(texel * vcolor) >> 7`,
  the GT3/GT4 modulate), so the blend is `ABR(B, modulate(texel, light))`.

ABR modes (`e_BlendMode`, `include/gpu.h:24-29`; the port's own annotation
`sh1_raster.c:388-390`): `BlendMode_Average = 0` → `B/2 + F/2`;
`BlendMode_Additive = 1` → `B + F` (5-bit saturating); `BlendMode_Subtractive
= 2` → `B - F` (saturating at 0); (3 = `B + F/4`, unused by the enum).

**Which ABR the chara prims use:** the material blend mode comes from
`CHARA_FILE_INFOS[charaId].materialBlendMode % 4` at model-load time
(`WorldGfx_CharaModelProcessLoad`, draw.c:1238). From
`src/bodyprog/sys/chara_file_infos.c:6-53`:

| chara | materialBlendMode | chara | materialBlendMode |
|---|---|---|---|
| Harry (:9) | Additive | Alessa (:42) | Additive |
| Incubus (:30) | Additive | GhostChildAlessa (:43) | Additive |
| MonsterIncubator (:31) | Average | Incubator (:44) | Additive |
| Dahlia (:38), EndingDahlia (:39) | Additive | **BloodyIncubator (:45)** | Additive |
| Kaufmann (:46), EndingKaufmann (:47) | Additive | GhostDoctor (:50), Parasite (:51) | Additive |

So **every chara involved in a transparency call renders ABR-1 additive
(`B+F`)** — with the single exception of the one runtime
`WorldGfx_CharaModelMaterialSet(Chara_BloodyIncubator, 0)` at
map7_s03_3.c:6762, which switches the baby to **ABR-0 average (`B/2+F/2`)** for
its final appearance.

### A.6 The complete engine chain (spawn → init → TransparentSet → draw)

NPC update/draw chain (generic, per frame): `src/bodyprog/events/npc_main.c`
:356 `g_MapOverlayHdr.charaUpdateFuncs[charaId](...)` → :362-365 (if visible)
`WorldGfx_CharaDraw(charaId, boneCoords, 1, timer_C6, model.paletteIdx)`
(draw.c:1250) → `func_80045534` (draw.c:1281) → bone walk
(`src/bodyprog/chara/bone.c:372`) → `func_80057090` → `func_8005A21C` →
`func_8005AC50` (A.3). The `paletteIdx` only selects the light-level palette
row (`WorldGfx_CharaClutYGet`, draw.c:1294-1297 — a CLUT-word offset, bits
6-14); it is NOT the transparency flag.

### A.7 Data-baked transparency (no TransparentSet call)

Some "ghost" characters ship with transparency **baked into the data** — the
ILM prim bit set for all/selected prims and the TIM palette STP bits set — so
they always render blended (their CHARA_FILE_INFOS blend mode is Additive).
Verified by parsing the port's ripped assets (`PoC/input/chara/*`, prim = ILM
byte 0x7 bit 7 per lm.ksy:160-163; STP = CLUT entry bit 15):

| file | prims with isTransparent set | CLUT entries with STP set | CLUT 0x0000 holes |
|---|---|---|---|
| TAR.ILM/TAR.TIM (GhostChildAlessa) | **467/467 (all)** | 154/160 | 6 |
| DARIA.ILM/DARIA.TIM (Dahlia) | 0/437 | 0/176 | 0 |
| KAU.ILM/KAU.TIM (Kaufmann) | 0/508 | 0/192 | 5 |
| AR.ILM/AR.TIM (Alessa) | 0/483 | 154/160 | 6 |
| BAR.ILM/BAR.TIM (BloodyIncubator) | 369/369 (all) | 128/128 | 0 |
| BOS.ILM/BOS.TIM (Incubus) | 20/395 | 80/96 | 1 |
| MAR.ILM/MAR.TIM (Incubator) | 369/369 (all) | (see :44 Additive) | — |
| DOC.TIM (GhostDoctor) | (model rides its ILM) | 112/112 | 0 |

(Chara TIMs are 4bpp, CLUT 16 x 6-12 rows, pixel sheet 64x128-256 halfwords —
DARIA.TIM flags 0x8 bpp=0 clut 16x11, TAR.TIM 16x10, BAR.TIM 16x8, BOS.TIM
16x6.) So: **GhostChildAlessa/GhostDoctor/Incubator/BloodyIncubator (and 20
Incubus prims) are transparent by data; Dahlia/Kaufmann/Alessa are transparent
only via the runtime `WorldGfx_CharaModelTransparentSet` calls; and the
map7_s03 code sometimes turns the baked-transparent BloodyIncubator *opaque*
(`false` args at :6296/:6714) and back.**

---

## (B) The site table — every call site, full context

Exhaustive grep of the decomp `src/` (12 hits total: 11 `TransparentSet` + 1
`MaterialSet`; no other callers exist):

### B.1 `src/maps/common/characters/dahlia.c:459`

- Containing function: `Dahlia_Init` (dahlia.c:445-461), called one-shot from
  `Dahlia_Update` (dahlia.c:35-45) when `dahlia->model.controlState ==
  DahliaControl_None` (0 — the value `Chara_Spawn` sets, spawn.c:107).
- Guard: **`#ifdef MAP7_S02`** (dahlia.c:458). Dahlia_Init is compiled into
  MAP2_S01/MAP3_S06/MAP6_S01/MAP6_S04/MAP7_S02/MAP7_S03 (dahlia.c:16-23), but
  the TransparentSet line only exists in the **MAP7_S02** overlay.
- Above it (dahlia.c:452-456): `WorldGfx_CharaMeshSwap` — under `MAP7_S03`
  `Chara_EndingDahlia` MESH_SWAP_STATUS(0,1); otherwise
  `Chara_Dahlia` MESH_SWAP_STATUS(DahliaSwappableMesh_Head,
  DahliaVariantMesh_1) (the head variant — in HALLWAY the Dahlia rig stands in
  for the ghost girl).
- Args: **`WorldGfx_CharaModelTransparentSet(Chara_Dahlia, true)`** — Dahlia
  renders ABR-1 additive from her first update tick onward (the flag sticks to
  the registered model until something else clears it; nothing in MAP7_S02
  ever passes `false`).
- Effective scenes: every MAP7_S02 spawn of Dahlia — **HALLWAY**
  (map7_s02_2.c:2126 load + :2129 spawn) and **HIDDEN1** (map7_s02_2.c:1825
  load + :1831 spawn).

### B.2 `src/maps/common/characters/kaufmann.c:439`

- Containing function: `Kaufmann_Init` (kaufmann.c:424-441), one-shot from
  `Kaufmann_Update` when `controlState == 0` (kaufmann.c:25-35).
- Guard: **`#ifdef MAP7_S02`** (kaufmann.c:438). Above it (kaufmann.c:432-436)
  the `WorldGfx_CharaMeshSwap` (`Chara_EndingKaufmann` under MAP7_S03, else
  `Chara_Kaufmann` mesh 1 / none).
- Args: **`WorldGfx_CharaModelTransparentSet(Chara_Kaufmann, true)`**.
- Effective scene: **HIDDEN1** (map7_s02_2.c:1827 load + :1830 spawn). (Kaufmann
  is not spawned in HALLWAY.)

### B.3 `src/maps/map6_s02/map6_s02_2.c:267`

- Containing function: `func_800CF0B8` (map6_s02_2.c:148-372), the Alessa
  "pier/boat" scene — `g_MapEventFuncs[3]` (header.c:25), triggered by
  `MAP_EVENTS[7]` (requiredFlag `EventFlag_409` → completeFlag `EventFlag_410`,
  Tick, `SysState_EventCallback`, eventParam 3 — map_events.c:68-75).
- Case/step: **case 10** (case label at :256), unguarded at the site, after the
  case-8 camera warp and the case-9 2 s wait.
- Args: **`WorldGfx_CharaModelTransparentSet(Chara_Alessa, true)`** (Alessa was
  loaded at case 1 :196 and spawned at case 7 :231).
- **Driver note:** this is a scripted map event, NOT a DMS-driver cutscene —
  `func_800CF0B8` never reads a `FILE_ANIM_*_DMS` (the UFO5.DMS load at :424
  belongs to `func_800CFC34`, a different function in the same file; see the
  file:driver map `audit_cutscene/driver_file_map.txt:18` and the port's own
  `tools/room_cutscene_table.json` MAP6_S02 → UFO5 driver `func_800CFC34`).
  The task brief's "map6_s02_2.c=UFO5" is correct for the DMS corpus but the
  TransparentSet site is in the non-DMS event `func_800CF0B8`.

### B.4-B.5 `src/maps/map7_s03/map7_s03_3.c:6296` and `:6447` — LAST3

Containing function: `func_800E514C` (:6111-6600) = the **LAST3** driver fn
(port table: `LAST3.DMS | driver: map7_s03_3.c:func_800E514C`; LAST3.DMS loaded
by `func_800E4714` case 29 at :6084 when
`Savegame_EventFlagGet(EventFlag_M5S03_KaufmannHasMotorcycleVial)`, else
LAST5 at :6089). Reached from the finale master `func_800E3390` case 3 (:5340-
5348), vial branch only.

| site | case | call | guards |
|---|---|---|---|
| :6296 | case 26 (:6289) | `WorldGfx_CharaModelTransparentSet(Chara_BloodyIncubator, false)` | vial branch; behind case 25's `Fs_QueueChunksLoad()` gate (:6280); BloodyIncubator model registered at case 23 :6272 (`func_800E9260(Chara_BloodyIncubator, 1)`), slot-bound at case 26 :6293 — the `false` reverts its data-baked STP/prim bit to **opaque** for the "birth" close-up |
| :6447 | case 48 (:6441) | `WorldGfx_CharaModelTransparentSet(Chara_BloodyIncubator, true)` | behind case 47's `Fs_QueueChunksLoad()` gate (:6435); the baby goes ghost-transparent again (LittleIncubus spawned at case 48 :6443) |

### B.6-B.9 `src/maps/map7_s03/map7_s03_3.c:6657, :6686, :6714, :6761/:6762` — LAST4

Containing function: `func_800E62CC` (:6601-6933) = the **LAST4** driver fn
(port table: `LAST4.DMS | driver: map7_s03_3.c:func_800E62CC`; LAST4.DMS loaded
at `func_800E514C` case 56 :6533 and `func_800E3390` case 8 :5398, both
vial-branch). Booted from `g_MapEventFuncs[3]` = `func_800E3B6C` (header.c:34)
which calls it at :5551. Also loads ENDAA/ENDBA at its case 38 (:6899/:6903).

| site | case | call | notes/guards |
|---|---|---|---|
| :6657 | case 5 (:6655) | `WorldGfx_CharaModelTransparentSet(Chara_Incubus, true)` | Incubus registered at case 0 :6622 (`func_800E9260(Chara_BloodyIncubator, 5)` swaps the slot to BloodyIncubator anims; Incubus slot-bound at case 52 of func_800E514C :6498). Only 20/395 Incubus prims are STP-baked, so this call makes the WHOLE model additive-blended — the Incubus materialization |
| :6686 | case 9 (:6681) | `WorldGfx_CharaModelTransparentSet(Chara_BloodyIncubator, true)` | BloodyIncubator slot-bound at case 7 :6666 |
| :6714 | case 11 (:6711) | `WorldGfx_CharaModelTransparentSet(Chara_BloodyIncubator, false)` | the baby turns opaque in Harry's arms (`WorldGfx_PlayerHeldItemSet(InvItemId_CutsceneBaby)` at case 13 :6728) |
| :6761 | case 19 (:6758) | `WorldGfx_CharaModelTransparentSet(Chara_BloodyIncubator, true)` | after `Fs_QueueWaitForEmpty` :6759 |
| :6762 | case 19 | `WorldGfx_CharaModelMaterialSet(Chara_BloodyIncubator, 0)` | **the game's only MaterialSet call** — switches the baby's ABR from Additive(1) to **Average(0)** (`B/2+F/2`) for the final ascend |

### B.10 `src/maps/map7_s03/map7_s03_3.c:7413` — ENDAA→ENDAB (Cybil+ run)

- Containing function: `func_800E787C` (:7253-7658) — the Cybil-saved ending
  fn, dispatched by `func_800E3C48` case 0 when `EventFlag_449` (:5569-5574).
  It loads ENDAB.DMS into FS_BUFFER_20 at its own case 1 (:7289) while ENDAA.DMS
  (loaded by `func_800E62CC` case 38 :6899 into FS_BUFFER_18) plays first;
  port table rows: `ENDAA.DMS | driver: func_800E787C` and `ENDAB.DMS |
  driver: func_800E787C`.
- Case/step: **case 17** (:7395) — the phase switch into the ENDAB feed
  (`D_800F4806 = 0`, `Dms_HeaderFixOffsets(FS_BUFFER_20)` :7396-7399).
- Args: **`WorldGfx_CharaModelTransparentSet(Chara_BloodyIncubator, true)`**
  (BloodyIncubator re-registered at case 13 :7369 `func_800E9444`).
- Guards on the path: case 13's `Sd_AudioStreamingCheck()` gate (:7366) and
  case 15's ending-roll `func_801E2ED8()` gate (:7385); the site itself is
  unguarded. Fires in **both** the ENDAA and ENDAB phases' shared fn — i.e. in
  the Cybil+ ending run.

### B.11 `src/maps/map7_s03/map7_s03_3.c:7706` — ENDBA→ENDBB (Cybil− run)

- Containing function: `func_800E86BC` (:7660-7880) — dispatched by
  `func_800E3C48` case 0 when **not** `EventFlag_449` (:5575-5580); loads
  ENDBB.DMS into FS_BUFFER_20 at case 1 (:7690) while ENDBA.DMS (from
  `func_800E62CC` :6903, buffer 18) plays first; port table rows: `ENDBA.DMS |
  driver: func_800E86BC`, `ENDBB.DMS | driver: func_800E86BC`.
- Case/step: **case 1** (:7686) — run start (BGM case 0, then the boot block);
  unguarded.
- Args: **`WorldGfx_CharaModelTransparentSet(Chara_BloodyIncubator, true)`**
  (the model was registered at func_800E514C case 50 :6481 / re-seeded here via
  the slot spawn at :7290's fn family).

### B.12 The HALLWAY chain (the bug's scene), spawn → init → TransparentSet

- Trigger: `MAP_EVENTS[28]` in `src/maps/map7_s02/map_events.c:247-254` —
  requiredFlag `EventFlag_559`, completeFlag `EventFlag_560`, Tick,
  `SysState_EventCallback`, eventParam 22.
- Dispatch: `g_MapEventFuncs[22] = func_800DF21C`
  (`src/maps/map7_s02/header.c:51`).
- Boot: `func_800DF21C` case 0 loads **HALLWAY.DMS** into FS_BUFFER_11
  (map7_s02_2.c:2117-2119) and spawns (case 0, :2124-2129):
  - `Chara_Load(0, Chara_GhostChildAlessa, ...)` (:2124) +
    `Chara_Spawn(Chara_GhostChildAlessa, 0, ..., 3)` (:2128) → NPC0
  - `Chara_FsImageCalc(&charaTex, Chara_Dahlia, 2)` (:2125) +
    `Chara_Load(1, Chara_Dahlia, ..., LM_BUFFER_2, &charaTex)` (:2126) +
    `Chara_Spawn(Chara_Dahlia, 0, ..., 3)` (:2129) → NPC1
- Update: `g_MapOverlayHdr.charaUpdateFuncs[30] = Dahlia_Update` and
  `[35] = GhostChildAlessa_Update` (`map7_s02/header.c:186-187`) via
  npc_main.c:356.
- **Dahlia:** `Chara_Spawn` sets `model.controlState = 0` (spawn.c:107) →
  first `Dahlia_Update` (dahlia.c:37-40) calls `Dahlia_Init` → `#ifdef
  MAP7_S02` → **`WorldGfx_CharaModelTransparentSet(Chara_Dahlia, true)`**
  (dahlia.c:458-460) → Dahlia renders additive-blended for the whole scene
  (per-tick DMS transforms "ALESSA"/"DAHLIA" at map7_s02_2.c:2241-2242).
- **GhostChildAlessa:** `GhostChildAlessa_Init`
  (`src/maps/common/characters/ghost_child_alessa.c:146-150`) does only
  `Chara_CollisionReset` + a shared-var clear — **no TransparentSet anywhere
  in the ghost-child or Alessa files** (grep of
  `src/maps/common/characters/` for `TransparentSet|STP|0x8003D468` returns
  only dahlia.c:459 and kaufmann.c:439). Her transparency is purely the baked
  data of A.7 (TAR.ILM all-prims STP bit + TAR.TIM 154/160 STP palette entries
  + CHARA_FILE_INFOS Additive). Same for the two GhostDoctors in HIDDEN1
  (`GhostDoctor_Init`, ghost_doctor.c:31-34 — no TransparentSet; DOC.TIM
  112/112 STP).

---

## (C) The port gap (verified, with file:line)

### (a) `tools/gen_cutscene_drivers.py` extracts NO transparency family

- Grep for `Transparent|transparent|STP|stp|semi_trans|semitrans|blend` over
  `PoC/tools/gen_cutscene_drivers.py`: **one** hit — line 698, a comment about
  camera "scripted-blend family" (warp=false camera params). **Zero
  transparency rows are extracted.**
- Same for `PoC/tools/gen_driver_semantics.py` (the semantics census behind
  `driver_semantics.json`): zero hits for
  `transparent|MaterialSet|0x8003D468`. The `CALL_PATTERNS` table
  (gen_driver_semantics.py:99+) has no pattern for
  `WorldGfx_CharaModelTransparentSet`/`WorldGfx_CharaModelMaterialSet`.

### (b) `tools/driver_semantics.json` contains no transparency family

- 44 drivers (`drivers` dict keys AMUSE1…UFO5). The complete set of op/command
  families (75 distinct values) includes `charaState`, `modelLoad`, `spawn`,
  `slotSpawn`, `slotDespawn`, `fsimage`, `fade`, `timerC6`, … — **nothing
  transparency-related**. `rg -i "transparent|stp|semitrans|MaterialSet|
  0x8003D468" tools/driver_semantics.json` → **0 matches**.
- The HALLWAY entry (`drivers.HALLWAY`) DOES carry the spawn rows the chain
  needs — `spawns[]` rows for `Chara_GhostChildAlessa` (load, modelIdx 0) and
  `Chara_Dahlia` (fsimage modelIdx 2 + load, LM_BUFFER_2, modelIdx 1), cited
  `map7_s02_2.c:2124/2125/2126` — but no row ever says "Dahlia becomes
  transparent". `gaps[]` for HALLWAY is empty (the gap is untracked).

### (c) `src/sh1_dms.c` / `src/sh1_anm.c`: no CLUT STP manipulation, no per-chara semi-trans prims

- `PoC/src/sh1_dms.c`: grep `clut|transparent|stp|material` → **0 matches**
  (case-insensitive). The semantic row machinery exists — `sem_spawn2_fire`
  (sh1_dms.c:3883-3953, kinds 0 modelLoad / 1 slotSpawn / 2 slotDespawn / 3
  anmRestore) and `sem_chain_row_fire` (sh1_dms.c:4011-4103, kinds 0-7 and
  12-16) — but has no transparency kind and no code that could fire one.
- `PoC/src/sh1_anm.c`: no CLUT/STP/prim-flag manipulation. All "blend" hits
  are ANIMATION keyframe blending (`anm_blend_linear`/`anm_blend_ease_out`,
  sh1_anm.c:527-564 — the decomp's `Anim_BlendLinear`), unrelated. The chara
  registry (ANM_DMS_NAMES sh1_anm.c:1655-1740, ANM_CHARA_STEMS :1768-1774,
  `sh1_anm_chara_slot_spawn` :4386) stages and poses the GLB instances but
  carries no render-blend state.
- **The converter bakes the STATIC half at extraction time:** `ilm2gltf.py`
  parses the prim STP bit (`self.is_transparent = (self.b7 >> 7) & 1`,
  PoC/tools/ilm2gltf.py:672), keys each texture variant on it
  (`key = (pal_row, pal_x, prim.is_transparent)`, :1224) and decodes with the
  STP rule (`tim.decode(pal, prim.is_transparent)`, :1227 →
  `TimFile.decode` PoC/tools/ipd2gltf.py:5237-5246: stp=0 → `0x0000`→alpha 0,
  else 255; stp=1 → `0x0000`→0, `0x8000`→127, STP-set→127, else 255). It emits
  `alpha_mode="BLEND"` and the extras `sh1xStp`/`sh1xBlendMode`
  (ilm2gltf.py:1402-1431). **The runtime never reads those extras** (`rg
  "sh1xStp|sh1xBlendMode|sh1xPalRow|sh1xPalX" PoC/src/` → 0 matches) — dead
  data.
- Because DARIA.ILM/KAU.ILM prims are STP-clear (A.7), their baked GLB textures
  are fully opaque — the RUNTIME toggle half of the law is missing entirely.

### (d) `sh1_render.c`'s semi-trans paths do NOT apply to character models

The mesh-quad pass decision for every scene DrawItem (chara GLBs are merged
into the same scene: sh1_anm.c:3056/4273 `scene_load_glb_q` + `scene_merge`)
is made in **`PoC/src/sh1_water.c:4796-4799`**:

```c
const PassMode quadPass = m->waterLive ? RP_SUB_TEX
    : m->waterAdd ? RP_ADD_TEX
    : ((m->alphaMode == 0) ? RP_OPAQUE
       : ((m->alphaMode == 1) ? RP_MASK_TEX : RP_BLEND_TEX));
```

`alphaMode` comes from the glTF material (`sh1_sh1x_ot.c:261-268`: MASK→1,
BLEND→2); every ilm2gltf chara material is BLEND → **`RP_BLEND_TEX`**. In
`raster_tri` (`PoC/src/sh1_raster.c`):

- `RP_BLEND_TEX` = per-texel punch-through only: `ta == 0` → skip; **`ta > 0`
  → the full fogged color, opaque** — sh1_raster.c:1098-1114 states it
  outright: *"this includes converter alpha-127 STP-flag texels, which the
  ST-clear engine quad also draws opaque"*. No depth write (:1252-1253 writes
  `fb->z` only for `RP_OPAQUE || RP_MASK_TEX`).
- The only true ABE blend passes are **`RP_ADD_TEX`** (ABR-1 `min(31,B5+F5)`,
  sh1_raster.c:1254-1397 — gated per-texel on `ta >= 128` opaque / `ta < 128`
  blend) and **`RP_SUB_TEX`** (ABR-2, :1399-1459) — and their **only live
  callers are the water-floor families** (`waterAdd`/`waterLive`,
  sh1_water.c:4766-4799, i.e. the `func_80059E34` floors).
- ABR-0 (average) and ABR-3 have **no raster_tri implementation at all**
  (sh1_raster.c:388-404 annotation).
- The other semi-trans implementations in `sh1_render.c` are 2D FX only:
  `fire_abr` (:1940), `glass_abr` (:1966), the splash POLY_FT4 (:1768-1786),
  the lens-flare sprite blit (:196-197), rain (:1625); the fog-veil G4
  composite is sh1_raster.c:1134-1153 / sh1_scene.c:43-61. None of these touch
  character models.

**Root cause of the HALLWAY bug (two independent misses):**
1. Dahlia (and Kaufmann in HIDDEN1, Alessa on the pier) need the *runtime*
   toggle — the port has no row, no state, no API, so they render opaque
   (their baked GLB textures are opaque because the ILM prim bit is clear).
2. GhostChildAlessa (and GhostDoctor/Incubator/BloodyIncubator) are
   STP-baked — the converter correctly emits alpha-127 texels, but the
   runtime's `RP_BLEND_TEX` draws alpha-127 texels **opaque**
   (sh1_raster.c:1110-1114), so even the baked half is lost.

Consequently EVERY site in section B renders wrong in the port wherever a
transparency flag is involved: HALLWAY (Dahlia + ghost child), HIDDEN1
(Kaufmann, Dahlia, 2x GhostDoctor), the RSU pier (Alessa), LAST3 (baby
opaque/transparent toggles), LAST4 (Incubus materialization, baby toggles +
the ABR-0 switch), ENDAA/ENDAB and ENDBA/ENDBB (baby transparent).

---

## (D) Fix design (DO NOT implement — sketch only)

### D.1 Extractor rows (`gen_driver_semantics.py` / `gen_cutscene_drivers.py`)

Add a new `CALL_PATTERNS` entry + family, e.g. `transparentSites[]`, one row
per site with the standard cite format:

```
{ "kind": "charaTransparent", "driver": <fn's driver>, "fn": "...", "step": <case#>,
  "chara": "Chara_Dahlia", "isTransparent": true, "cite": "src/...:NNN (fn, case N)" }
```

Rows to emit (from section B):

| driver (port table) | fn / step | chara | isTransparent |
|---|---|---|---|
| HALLWAY + HIDDEN1 (spawn-time, see below) | Dahlia_Init | Dahlia | true |
| HIDDEN1 (spawn-time) | Kaufmann_Init | Kaufmann | true |
| — (non-DMS event, see below) | func_800CF0B8 / case 10 | Alessa | true |
| LAST3 | func_800E514C / case 26 | BloodyIncubator | false |
| LAST3 | func_800E514C / case 48 | BloodyIncubator | true |
| LAST4 | func_800E62CC / case 5 | Incubus | true |
| LAST4 | func_800E62CC / case 9 | BloodyIncubator | true |
| LAST4 | func_800E62CC / case 11 | BloodyIncubator | false |
| LAST4 | func_800E62CC / case 19 | BloodyIncubator | true |
| LAST4 | func_800E62CC / case 19 | BloodyIncubator | **materialSet blendMode 0** |
| ENDAA + ENDAB (shared fn) | func_800E787C / case 17 | BloodyIncubator | true |
| ENDBA + ENDBB (shared fn) | func_800E86BC / case 1 | BloodyIncubator | true |

Two special row classes:
1. **Spawn-time init rows** for the `#ifdef MAP7_S02` chara inits (B.1/B.2):
   they are not inside a driver function; model them as
   `{ "overlay": "MAP7_S02", "trigger": "charaInit", "chara": "Dahlia"|"Kaufmann",
   "isTransparent": true, "cite": "dahlia.c:459 / kaufmann.c:439" }` and fire
   them in the runtime when the chara's live instance is staged (the engine
   fires them on the first update tick after `Chara_Spawn`, controlState 0 —
   spawn.c:107 + dahlia.c:37-40).
2. **The Alessa pier site** (B.3) is a non-DMS `SysState_EventCallback` map
   event (MAP6_S02 `MAP_EVENTS[7]`), outside the 44-driver corpus. Either
   extend the census to selected non-DMS events, or carry the row keyed on the
   event (overlay MAP6_S02, eventParam 3, step 10). Design decision required —
   flagged, not solved here.

### D.2 Runtime state (the CLUT STP toggle + prim flag equivalent)

- Add per-chara-model render state in `sh1_anm.c` (the port's chara registry
  already keys everything by chara name — ANM_CHARA_STEMS :1768, slot spawn
  :4386): e.g. `sh1_anm_chara_transparent_set(const char *chara, bool on)` +
  `sh1_anm_chara_blend_mode_set(const char *chara, int abr)` (default ABR from
  CHARA_FILE_INFOS: Additive for all affected chars — B/A.5 table).
- Fire it from the semantic row dispatchers in `sh1_dms.c`:
  `sem_spawn2_fire` (sh1_dms.c:3883 — add the kind) for walk rows and
  `sem_chain_row_fire` (sh1_dms.c:4011) for chain rows; the spawn-time init
  class fires inside the case-1 slotSpawn staging (sh1_dms.c:3917-3929 /
  sh1_anm_chara_slot_spawn) when the row set says so.
- Engine-faithful semantics: the flag belongs to the MODEL (registered model
  in the engine — draw.c:1043), persists across steps until the next call, and
  affects every texel of every prim of that chara (the CLUT patch ORs STP into
  all 256 entries). `false` restores opaque (AND 0x7FFF).

### D.3 Where the blend applies (the actual port render path)

- **Pass override:** the quad-pass decision `PoC/src/sh1_water.c:4796-4799` —
  when the item's owning chara instance has the transparent flag set, force
  the pass to the ABR pass: `RP_ADD_TEX` (ABR-1 additive, already implemented
  engine-exactly at sh1_raster.c:1254-1397, including the per-texel STP gate
  `ta>=128 → opaque / ta<128 → blend` and the no-depth-write law :1252) —
  or to a new `RP_AVG_TEX` (ABR-0 `B/2+F/2`) when the chara's blend mode was
  switched by the one MaterialSet row (map7_s03_3.c:6762; ABR-0 currently has
  NO raster_tri implementation — sh1_raster.c:388-404 — so it must be added:
  `dst5 = (B5>>1) + (F5>>1)` per the two-step dither form used by the
  ABR-1/2 branches).
- **Per-texel gate:** with the CLUT STP patch the engine makes ALL non-`0x0000`
  texels blend (A.7 data: DARIA 0 zero-entries → everything blends; KAU 5
  holes stay holes). The port's baked GLB textures for DARIA/KAU are the
  stp=0 decode (alpha 255 everywhere), so a plain `RP_ADD_TEX` would leave
  them opaque (the `ta>=128` branch). Two options:
  1. (preferred, data-faithful) Have `ilm2gltf.py` emit BOTH stp variants per
     chara material (it already keys variants by `prim.is_transparent`,
     ilm2gltf.py:1224 — extend the key set with a forced-stp twin) and have
     the runtime swap the item's texture binding to the stp=1 variant when the
     flag is on (alpha 127 = "blends", 0 = hole — exactly the converter
     contract of sh1_raster.c:1261-1263); or
  2. a `forceStp` item flag consumed by `raster_tri` so the `ta>=128` branch
     also blends for that item (one extra pass variant).
  For the already-baked chars (TAR/BAR/DOC/MAR/BOS-partial) option 1 needs no
  new data — their stp=1 variants exist; only DARIA/KAU/AR need the forced
  twin.
- **Where in the frame:** the same mesh-quad loop that already applies
  `timer_C6` fading to chara items (`sh1_render.c:604-613` /
  `transform_item2`) and the ANM gates keyed by vbase (`sh1_water.c:2608-2615`
  `sh1_anm_item_despawned`, :2733 `sh1_anm_item_hidden`) — the transparent
  flag lookup rides the same vbase→instance mapping.
- **Ordering:** semi-trans prims never write depth (engine: OT insertion only;
  port already obeys for RP_ADD_TEX/RP_BLEND_TEX — sh1_raster.c:1252-1253), so
  the additive chara correctly composites over the already-drawn background
  and under later OT buckets, like the hardware.

### D.4 Resulting PS1 blend

- Default (all affected chars): **ABR-1, BackgroundPlusForeground —
  `dst5 = min(31, B5 + F5)`, F5 = dither-quantized `modulate(texel,
  gouraud-light)`** — the port's RP_ADD_TEX already implements this verbatim
  (sh1_raster.c:1318-1397, the two-step 5-bit form).
- The single MaterialSet site (LAST4 case 19): **ABR-0, `dst5 = (B5>>1) +
  (F5>>1)`** — needs the new branch.

---

## (E) Uncertainties / UNVERIFIED

1. **`Lm_TransparentPrimSet` "libkmath" location:** the task suggested it might
   live in a libkmath/lm header. In this decomp it is game code at
   `src/bodyprog/gfx/materials.c:18` (`0x80056244`) — verified; no libkmath
   copy exists in the tree.
2. **Ending-name letter semantics** (which of ENDAA/ENDAB is "GOOD+"):
   irrelevant to the mechanism, but note `func_800E787C` is the shared fn for
   ENDAA and ENDAB, and `func_800E86BC` for ENDBA and ENDBB (port table
   rows + the two DMS loads at :7289/:7690 vs :6899/:6903). I did not verify
   which ending index each corresponds to.
3. **Ripped-asset fidelity:** the A.7 ILM/TIM bit counts were parsed from
   `PoC/input/chara/*` (the port's ripped assets), not from the original CD.
   If the rip differs from the retail BINs the counts could differ; the
   MECHANISM claims do not depend on the exact counts.
4. **`WorldGfx_CharaClutYGet` palette-row law** (draw.c:1294-1297,
   `(paletteIdx << 10) & 0xFC00`): I verified it is a CLUT-word offset added
   to the packet CLUT at draw time (func_8005AC50 :1923/:1970) and that it is
   the light-level palette selector, NOT transparency — but I did not audit
   the palette-bank VRAM layout it implies. UNVERIFIED beyond this.
5. **Port replay coverage of the pier scene:** whether the port replays
   `func_800CF0B8` (the MAP6_S02 Alessa event, a non-DMS callback) at all is
   UNVERIFIED — its driver corpus is the 44 DMS files, and this event loads no
   DMS. The fix design flags it as a corpus-extension decision.
6. **The exact `SyncMode_Wait` enum value** (draw.c:1051) was not traced to
   its Psy-Q definition; the behavior (block until GPU idle) is the standard
   `DrawSync(0)`. Cosmetic uncertainty only.
