# W201-ENEMY — THE ENEMY-AI CONTROLLERS' IN-CUTSCENE LAWS: THE AUDIT RECORD

Branch `w201-enemy-audit` (cut from main d3408a52, v33.368). READ-ONLY front:
**no production code changed** — this file is the deliverable. It maps the
next session's PR wave for the user's standing bug families "missing sound
effects from enemies" and "missing enemies that are supposed to spawn within
cutscenes", from the decomp ground truth to the port's current state.

Scope (per mandate): map7_s03_3.c:3550-3900 read fully plus the surrounding
controller code; the per-frame update path (game_sys_states.c main-loop
ordering); the per-enemy state machines active during the finale cutscenes;
the in-cutscene spawn sites (the CONTROLLER side — what the spawned enemy
DOES per tick); the sibling finale files (map7_s00/s01/s02) at lighter
depth. Every cite below was re-read live in this session against
`/home/z/my-project/repos/silent-hill-decomp` (rev ae9ba34f3).

**THE PREMISE VERDICT (the W197 worklog line 19492's "map7_s03_3.c:3618-3806,
read once never audited" — corrected):** the cited window is the switch body
of `func_800DC6DC` (map7_s03_3.c:3539-3832), the **segmented bolt-path state
machine of the map7_s03 lightning pool** — and that family WAS ported by the
W134-A5 wave (src/sh1_lightning.c, 2573 lines, verbatim with line cites).
What was genuinely never audited — and what this record maps — is the
**enemy controllers proper** (incubus.c, monster_incubator.c, incubator.c,
little_incubus.c, bloodsucker.c) and the **driver→boss seam** (the
`func_800DD9B0/DD9D4/DD9F8/DFB50/DFB74` controller-arm helpers and the
`func_800E9498/E94AC` controller twin swap): **zero ported laws, zero rows in
the corpus, zero state-map entries.** Those are the missing bodies behind
the user's two bug families in the finale.

---

## 1. THE TICK-ORDER MAP — WHERE THE ENEMY CONTROLLER SITS IN THE FRAME

The engine frame during ANY map-event cutscene (the finale family included)
is `GameState_InGame_Update` (src/bodyprog/events/game_sys_states.c:71-189):

1. `g_SysStateFuncs[sysState]()` (:114/:119). For the finale cutscenes
   sysState = `SysState_EventCallback` → `SysState_EventCallback_Update`
   (:805-814): restores `g_DeltaTime = g_DeltaTimeCpy` (:812) **for the
   driver body only**, then calls
   `g_MapOverlayHdr.mapEventFuncs[g_MapEventParam]()` (:813) — **the
   cutscene case body** (map7_s03: header.c:30-40 → `func_800E3390` et al.,
   the D_800F4805 master dispatch; map_events.c:3-104 the flag wiring).
   Before the call, :118 had zeroed `g_DeltaTime`; the body runs with live
   dt, the rest of the frame sees the restored copy.
2. `g_MapOverlayHdr.updateWorldObjects()` (:139, gated on
   BgmStatusFlag_Pause) — map7_s03's `Map_WorldObjectsUpdate`
   (map7_s03_3.c:8196).
3. `Screen_CutsceneCameraStateUpdate()` (:142), `Bgm_Update(false)` (:143).
4. `vcMoveAndSetCamera` (:151), `g_MapOverlayHdr.func_44()` (:153-156) =
   `func_800E9874` (map7_s03_3.c:8233-8252 — the per-frame FX hook: the
   `func_800E1854` state machine + the D_800F4820 epilogue-static block
   :8237-8246: `func_800D5E78`/`func_800D7D08` at :8241-8242, `func_800D917C`
   at :8245).
5. `Player_Update` (:161), `WorldEnv_Update` (:164), weather — **SKIPPED
   for MAP7_S03** (:166-169, the map is excluded from the shared weather
   update).
6. `Game_NpcRoomInitSpawn(true)` (:182) — the chara_spawn-table refill
   (npc_main.c:58-161).
7. **`Game_NpcUpdate()` (:183) — THE ENEMY CONTROLLER TICK + RENDER.**
   Per NPC (npc_main.c:251-366): the radio/despawn bookkeeping, then
   `g_MapOverlayHdr.charaUpdateFuncs[curNpc->model.charaId](...)`
   (**npc_main.c:356** — map7_s03's table at header.c:147-153:
   `Incubus_Update` [22], `MonsterIncubator_Update` [23], `Cybil_Update`
   [26/27], `Dahlia_Update` [30/31], `BloodyLisa_Update` [33],
   `Alessa_Update` [34], `Incubator_Update` [35], `BloodyIncubator_Update`
   [36], `Kaufmann_Update` [37/38], `LittleIncubus_Update` [41]), then
   `WorldGfx_CharaDraw` (:364, inside the `AnimFlag_Visible` gate
   :362-363).
8. `func_8005E89C()` (:184), `WorldGfx_Draw(1)` (:186).

The driver case body (step 1) therefore runs BEFORE the enemy controller
(step 7) in the same frame: a spawn/`SetState`/controller-arm written by the
driver is consumed by the chara's own `*_Update` **the same tick** (this is
the "one engine frame" law the W199 walk cadence established for the FX
families — it holds for the chara side too).

**The frozen-frame law** — the controllers' own two-branch Update. When the
walk's step machine is a `SysState_EventCallback` cutscene the body itself
restores dt (see above), so the controllers run their FULL tick; but the
engines' controllers additionally carry an explicit frozen branch for
`g_DeltaTime == 0`:

- `Incubus_Update` (incubus.c:1036-1061): live branch (:1042-1053) = damage
  tick `func_800DDBBC`, control dispatch `func_800DEC74`, stateStep pass
  `func_800DF044`, movement/gravity `func_800DEE44`, **anim+SFX
  `func_800DEE90`**, collision `func_800DEFE8`, bone cam
  `func_800DED68`, **bolt-pool tick `func_800DF074`**, damage-disable.
  Frozen branch (:1054-1058) = **`func_800DEE90` (anim+SFX),
  `func_800DB608` (the bolt/pool bookkeeping), `func_800DF074` (the bolt
  tick)** — i.e. *the enemy keeps animating, keeps firing its anim-keyframe
  SFX, and keeps its bolt field alive even when the world is frozen.*
- `MonsterIncubator_Update` (monster_incubator.c:974-1002): live branch
  (:983-994) = damage `func_800DFCE4`, dispatch `func_800E05DC`, stateStep
  pass `func_800E08E4`, movement `func_800E0728`, anim `func_800E0774`,
  collision `func_800E0888`, player-proximity `func_800E0670`,
  **`func_800E0914` (the `func_800DD6CC` bolt-pool tick +
  `func_800DF944`)**. Frozen branch (:995-1000) = `func_800DB608`,
  **`func_800E0914`, `func_800E0774` (anim)** — the same three survivals.

This is the single most important law for the port: **an enemy that is
alive at a cutscene freeze point still plays anim + anim-SFX + its
projectile field.** The port's walk has no frozen frames of this class
today (the walk steps with dt), but any future fidelity pass must not gate
enemy anim/SFX on world-freeze states.

## 2. THE CONTROLLER CENSUS — THE LAW FAMILIES, FULLY MAPPED

Census: **9 law families, 43 individual laws** found across
map7_s03_3.c + the five shared controllers. Family-by-family with
trigger / per-tick behavior / SFX / anim / death-end handling:

### F1 — THE BOLT/LIGHTNING POOL (`D_800F3DAC[30]`) — the cited window's true identity

`D_800F3DAC` is a 30-slot pool of segmented electric bolts (each
`s_800F3DAC` = a 29-segment `MATRIX mat_118[29]` chain, map7_s03.h:120-147).
NOT worms/enemies per se — it is the boss's projectile system, and the
"Math_DistanceCheck family" (the W187/W197 cite) is its **path/target
picker**.

| law | cite (map7_s03_3.c unless noted) | trigger | per-tick | SFX | anim | death/end |
|---|---|---|---|---|---|---|
| F1.1 `Math_DistanceCheck` | :3511-3529 | — | the 3-axis squared-distance compare `distMax < abs(SquareRoot12(...))` | — | — | — |
| F1.2 the path state machine `func_800DC6DC` | :3539-3832 (the cited window 3618-3806 = the case bodies) | entry: `field_10==0` → by `field_4E4` (mode 3→18, 4→19, 6→8, 2→2, 7→18, default +++`field_14=170`) | mode-7 live walk (the cutscene bolts): case 18 hold-until-within-`rotationZ/2` (:3805-3813); the fight families' cases 1-17/19 = the sky-target pick `D_800EC798[rand%6]` (:3614), the descend (:3662-3729), the midpoint+jitter chase (:3746-3799) | — | — | each `return false` = the chain walk's segment stop (func_800DCDDC:3899-3902) |
| F1.3 the chain builder `func_800DCDDC` | :3841-3906 | per spawn | walks ≤29 segments; per segment: the orientation solve `func_800DB6D0` (:2924-3088, the ratan2 clamps), the cell-relative Q8 translate `func_800DCD94` (:3834-3839), the `rotationZ` advance, `field_28[i]=0xC0C0C0` (the grey), the accumulated `Rng_GenerateInt(-0x400,0x400-1)` (:3893-3897) | — | — | `field_18 = i` (the segment count) |
| F1.4 the 30-slot tick `func_800DC544` | :3473-3509 | every frame (from `func_800DD6CC` :4198-4213 / `func_800DD868` :4262-4276) | per slot: timer shrink `func_800DC3EC` (:3419-3448, the two half-life ramps ×30), the per-type `field_4F0` callback (:3491-3494), the draw `func_800DBD94` (:3225), `timer -= g_DeltaTime` (:3497) | — | — | timeout → `field_0=0` + free `func_800DD4CC` (:3501-3502) |
| F1.5 the alloc | :3957-3981 (`func_800DD090`) | the spawn helpers | the free-slot scan | — | — | — |
| F1.6 the spawn helpers | `func_800DD0EC` :3982-4031 (mode 3, rotZ 108°, 1.0 s, the random radial offset Q12(1.5)); `func_800DD240` :4033; `func_800DD260` :4038-4053 (mode 4, 43.2°, 0.5 s); `func_800DD2C8` :4055-4070 (mode 4, 180°); `func_800DD32C` :4072-4097 (mode 6, 216°, 2.0 s, the `func_800DC49C` bolt-tip burst callback); `func_800DD3D4` :4099-4111 (the Harry-torso lead); `func_800DD464` :4113-4129 (mode 2, 90°, 1.5 s, the same callback) | the Incubus/Incubator attack state machines (incubus.c:291-435/437-600/602-758; monster_incubator.c:585-758, the bone-6/10 spawns at :617-663) — FIGHT-side | — | **each fires `func_800DBAE8` (F1.7)** | — | the type-3 timeout re-strike `func_800DD4CC` :4131-4152 → `func_800DD260` |
| F1.7 the impact-flash SFX gate `func_800DBAE8` | :3127-3141 | every bolt spawn | the `D_800F3D98[idx]` cooldown vs `D_800EC770[idx].field_6`; on pass → **`Sfx_WithFlagsPlay(D_800EC770[idx].sfxId, pos, vol, None)`** and the randomized cooldown regrow (base + `Rand16()/((SHRT_MAX/(base>>3))+1)`) | **5 table rows** (0x690..0x693/0x692, vols 255/50 — sh1_lightning.c:359-365 has the verbatim table) | — | — |
| F1.8 the timers | `func_800DBABC` :3115-3125 (reset to Q12(1.0)) / `func_800DBBA0` :3143-3153 (+= dt, called from the pool tick :3508) | | | | | |

### F2 — THE INCUBUS CONTROLLER (`src/maps/common/characters/incubus.c`, 1061 lines)

The boss of the vial/good path ("BOS", NPC2, `Chara_Incubus`=22).

| law | cite (incubus.c) | trigger | per-tick | SFX | anim | death/end |
|---|---|---|---|---|---|---|
| F2.1 Init | :65-122 | controlState==0 (the zeroed spawn `func_800E9444`, map7_s03_3.c:8078-8085) | health 30000/40000 (Easy/else), radius 0.3, **`Chara_AnimSet(ANIM_STATUS(IncubusAnim_3,false), 338)`** :115, `CharaFlag_NoRadioStatic` | — | **Anim_3 @ kf 338 (the hover)** | — |
| F2.2 the dispatch | `func_800DEC74` :855-906 | every tick | Control_1 idle / **2 = the intro anim** (`func_800DDDB0` :210-217 → `anim.status = ANIM_STATUS(IncubusAnim_1,false)`) / **3 = the writhe** (`func_800DDDD8` :219-271 → Anim_2 + the 1.5/2.5/3.5/4.5 s staged steps) / 4/5 = Anim_4 (`func_800DDEEC` :273-280 / `func_800DDF14` :282-289) / 6/7/8 = the attack machines (below) / 10 = the fight-start (`func_800DEA54` :760-767: **the worm-field init `func_800DDB3C`→`func_800DD62C` + `field_EC |= 1<<2` + Control_11**) / 11 = the hover/wait (`func_800DEAF4` :785-813, the 2-5 s + rand timer) / **12 = the death** (`func_800DEBA8` :815-840: Anim_3, 0.5 s, then **EventFlag_578 + Control_13**) / 13 = the post-death (`func_800DEC38` :842-853) | — | the anim writes above | see left |
| F2.3 the attack machines | `func_800DDF3C` :291-435 / `func_800DE2A4` :437-600 / `func_800DE68C` :602-758 | Control 6/7/8 (FIGHT) | the IncubusBone_2-anchored positions; the RNG-gated bolt spawns (F1.6) every tick; the face-player turn `func_800DDCC4` :183-208 (the 120°/s clamp) | via F1.7 | — | → Control_11 |
| F2.4 the damage law | `func_800DDBBC` :139-181 | hit | the no-gun timer (Hard 300 s else 30 s → forced death), `damage *= 10` off-hit, the health<20 mercy kill | — | — | → Control_12 |
| F2.5 **the anim+SFX dispatch** | `func_800DEE90` :945-967 | EVERY tick — live AND frozen (both branches of `Incubus_Update` :1056/:1048) | the playbackFunc advance, then **`prevSfxIdx`/`sfxIdx` from `D_800EC8FC[FP_FROM(anim.time)]` (:954/:960) and `if (sfxIdx != 13 && sfxIdx != prevSfxIdx) func_800DDB68(incubus, sfxIdx)`** (:961-964) → **`Sfx_WithFlagsPlay(D_800EC8C8[idx].id, pos, vol, None)`** (incubus.c:129-132) | **13 id/vol pairs (D_800EC8C8) + the 340-byte anim-time map (D_800EC8FC)** — incubus.h:42-44 | the anim table itself (12 rows, INCUBUS_ANIM_INFOS) | — |
| F2.6 the bolt-field arm | `func_800DF074` :1020-1034 | every tick | `if (controlState NOT in {2,4,13,3,5} && field_EC & 4) func_800DD6CC()` — **the pool tick stops during the intro/death states** | — | — | — |
| F2.7 the bone cam | `func_800DED68` :908-934 | the 6/7/8 states | `Vc_LookAtPositionYSet` on IncubusBone_2 × 0.65 | — | — | — |

### F3 — THE DRIVER→BOSS SEAM (the controller-arm helpers + the twin swap)

| law | cite | trigger | effect |
|---|---|---|---|
| F3.1 `func_800DD9B0` | incubus.c:26-37 | the driver body | post-init → Control_2; pre-init → stateStep=2 (Init's :103-108 consumes it) — **the intro-animator arm** |
| F3.2 `func_800DD9D4` | incubus.c:39-50 | the driver body | → Control_10 = **the fight start** (the bolt-field burst) |
| F3.3 `func_800DD9F8` | incubus.c:52-63 | the driver body | → Control_3 = the writhe |
| F3.4 `func_800DFB50`/`func_800DFB74` | monster_incubator.c:404-415/:417-428 | the driver body | → MonsterIncubator Control_4 (the rise) / Control_2 (the fight start) |
| F3.5 the call sites | map7_s03_3.c:5416 (`DD9B0` — the Incubus spawn tick), :5500 (`DD9D4` — the vial-path fight start), :6507 (`DD9B0` again — LAST3 case 53), :6648 (`DD9F8` — the writhe, inside func_800E62CC), :5469 (`DFB50`) + :5505 (`DFB74`) — the non-vial twin | | |
| F3.6 **the controller twin swap** | map7_s03_3.c:8092-8100 — `func_800E9498` sets `charaUpdateFuncs[Chara_Incubator] = MonsterIncubator_Update`; `func_800E94AC` restores `Incubator_Update`; fired at :5454/:5504 (non-vial) and :5316 (the case-0 restore) | the branch on `EventFlag_M5S03_KaufmannHasMotorcycleVial` | **the same model id (Chara_Incubator) runs a different controller on the two ending paths** |

### F4 — THE MONSTER INCUBATOR (the MAR god, non-vial path)

`src/maps/common/characters/monster_incubator.c`, 1002 lines.

| law | cite | trigger | per-tick | SFX | anim | death |
|---|---|---|---|---|---|---|
| F4.1 Init | :430-487 | controlState==0 | health 17995.6/30000, **`Chara_AnimSet(ANIM_STATUS(MonsterIncubatorAnim_2,false), 115)`** :468 | — | **Anim_2 @ 115 (the float)** | — |
| F4.2 the dispatch | `func_800E05DC` :848-875 | every tick | Control_1 idle / 2 = the wait (`func_800E0528` :819-846, the 2-5 s+rand timer; **no anim write**) / 3 = the attack (`func_800DFF60` :585-758 — **no anim write**; the bone-6/10 bolt spawns) / 4 = the rise (`func_800DFEF0` :554-567 — waits for Anim_4, set by the linkStatus chain) / 5, 6 = the death/after | `Sfx_WithFalloffAndPitchPlay(Sfx_Unk1673, ...)` :386 (the func_800DFA48 hit-law, fight-side) | via Init + the anim-link chain | `func_800DFCE4` :489-525 → **EventFlag_582** + Control_5 (:512-519) |
| F4.3 the frozen branch | :995-1000 | g_DeltaTime==0 | **the bolt-pool tick (`func_800E0914` :968-972 = `func_800DD6CC` + `func_800DF944`) + the anim** — survives the freeze | — | — | — |

### F5 — THE INCUBATOR TWIN (the chair embryo — the vial path's MAR)

`src/maps/common/characters/incubator.c`, 91 lines. The ONLY controller in
the finale family with clean one-line `Model_AnimStatusSet` writes:
Control_1 → IncubatorAnim_2/false (:64), Control_2 → Anim_3/true (:69),
Control_3 → Anim_1/false (:74). The movement law :24-53 (the
overflow-guarded Q12 multiply; `position.vy` forced to 0). Init = collision
reset only (:87-90).

### F6 — THE LITTLE INCUBUS (LITL)

`src/maps/common/characters/little_incubus.c`, 38 lines — the whole
controller:

| law | cite | law |
|---|---|---|
| F6.1 the spawn anim | :11-16 | controlState==0 → alpha 0, Control_1, **`Chara_AnimSet(ANIM_STATUS(LitteIncubusAnim_1,true), 0)`** |
| F6.2 **the scale pulse** | :18-29 | `D_800EDA00 += dt*10`; `clamped = FP_TO(D_800EDA00)/Q12(80)`; clamp at 1.0; **`scale = Math_Sin(clamped >> 2)`** — a sine pulse on the grow-in |
| F6.3 the bone scale | :36-37 | `Chara_ModelBoneScaleSet(boneCoords, LittleIncubusBone_1, scale,scale,scale)` + Bone_7 — **the fly's body pulses** |

### F7 — THE BLOODSUCKER (map7_s02's tank scene — the sibling sweep)

`src/maps/common/characters/bloodsucker.c`. The cutscene: the driver
loads the model + spawns with the stateStep-17 seed:
map7_s02_2.c:1473-1509 (`Chara_Load` :1479, `SetState(HERO,144)` :1480,
**`Chara_Spawn(Chara_Bloodsucker, 64, Q12(21.5), Q12(-60.8), Q12_ANGLE(-90°), 17)`** :1500,
**`SD_Call(Sfx_Unk1668)`** :1501, the door-object rotations :1504-1507).
The controller's laws (bloodsucker.c): the seed anim :123-126 (`case 17:`
Control_1 + `Chara_AnimSet(ANIM_STATUS(BloodsuckerAnim_7,true), 81)` — the
`#ifdef MAP7_S02` early branch :129-131); **the ambient SFX pair** :59-65
(`SD_Call(Sfx_Unk1525)` once + `Sfx_WithFalloffAndPitchPlay(Sfx_Unk1525,
pos, timer>>5, Q12(16), 0)` with the 0.5/s approach) and :88-113 (the
anim-status-matched `Sfx_Unk1527` gate + the 2.0/s grow + the
`Sd_SfxStop` release). The sibling sweep's other finds: map7_s01_2.c
(the NURSE1/NURSE2 walks' Lisa/BloodyLisa/GhostChildAlessa SetStates —
:429/:443/:560/:956 — the already-ported families); map7_s00_2.c (Lisa
only, no enemies); map7_s02_2.c:3483-3495 the Stalker difficulty-flag
spawns (room-table, not cutscene); map7_s03 has NO map7_s03_1/2/4 (the
s03 dir holds map7_s03_3.c only — the s01/s02 dirs hold _2.c — verified
by ls).

### F8 — THE DRIVER-SIDE IN-CUTSCENE ENEMY ACTIONS (map7_s03_3.c)

| law | cite | behavior |
|---|---|---|
| F8.1 the spawns | :5409/5415 (the vial path: `func_800E9260(Chara_Incubus,1)` + `func_800E9444`→NPC2), :5447/5453 (non-vial: Chara_Incubator→NPC4), :5913/:6007/:6271 (the god-embryo loads + NPC4), :6272 (BloodyIncubator load), :6293 (BAR→NPC5), **:6427/:6443 (`Chara_LittleIncubus` load + NPC0 — the LITL spawn DURING the cutscene)**, :6481/:6498 (the Incubus reload + NPC2 for LAST3's tail) | the modelLoad/slotSpawn row family — PORTED (the spawns2 rows) |
| F8.2 the blood drip | :6454-6472 (func_800E514C case 49) | the 0.2-0.3 s accumulator + `NPC5.timer_C6 += dt/16` + **`func_8005F6B0(NPC0, pos+(0.2,-0.9,0.2), 8, 1)`** — the LITL drips blood — PORTED (the sem_blood rows, sh1_dms.c:7288-7357) |
| F8.3 the god fade | :7147-7151 (func_800E7380 case 6) | `NPC4.timer_C6 += dt*0.25` clamp 1.0 — PORTED (the timerC6s rows, sh1_dms.c:4884-4895) |
| F8.4 the bolt arms | **:6060-6062** (`func_800DD7D0(&NPC_CHARA(1).position)` + `D_800F4828=1` — the E4714 god-summon scene arms the ground-static grid at Dahlia) + **:6105-6108** (the per-tick `func_800DD868` under the gate) | PORTED (sh1_lightning.c:2390-2401/2529-2531) |
| F8.5 the SetStates | :6055/:6071/:6295 (MAR 1/2/2), :7099 (MAR 3 — LAST5), the BAR states :6355-6821 (+ the ENDA* family's :7412-7732), the BAR transparency/material rows (`WorldGfx_CharaModelTransparentSet`/`MaterialSet` :6296/:6447/:6686/:6714/:6761-6762/:7413/:7706) | the charaStates/charaTransparents/charaMaterialSets rows — PORTED for the BAR/NPC side |
| F8.6 the epilogue bolt choreography | func_800E1854 :4621-4882 (the D_800ED274 row machine) + the spawners func_800E2664 :5008-5031 / func_800E27D0 :5033-5058 (the `func_800DD738` mode-7 bolts, `Q12_ANGLE(54°)/1.0 s` :5029 and `180°/0.5 s` :5057) + the strike RNG `func_800E28F4` :5061-5070 | PORTED (ln_state_machine/ln_strike_conv/ln_strike_god/ln_strike_rng) |

### F9 — THE NPC-SIDE CUTSCENE ACTORS (context, not the audit's target)

Dahlia/Kaufmann/Cybil/Ending*/BloodyLisa/Alessa SetStates during the finale
(map7_s03_3.c:5874/:5899/:6130/:6168-6183/:6528-6559...) — these run the
`Npc_SfxPlay` per-keyframe law (chara_util.c:466-562) from their
controllers' second switches (dahlia.c:354-426 et al.) — the port's
k_npcAnimSfx (39 rows) + anm_npc_sfx_gate (sh1_anm.c:2706-2790) family,
already landed (W187/#896/#802).

## 3. THE PORT-COVERAGE VERDICT TABLE

Classified per family: PORTED (the port site) / PARTIAL (what half is
missing) / MISSING (nothing) / N-A (not reachable in the current corpus).

| # | family / law | verdict | the port site / the missing half | cites |
|---|---|---|---|---|
| F1.1-1.3 | Math_DistanceCheck + the bolt path machine (the mode-7 live path) + the chain builder | **PORTED** | sh1_lightning.c:180-188 (`ln_distance_check`), :1146-1161 (`ln_bolt_path_state` — the mode-7 walk; the fight-families' cases 1-17/19 documented dead-for-the-walk), :1169-1198 (`ln_bolt_build`), :1201-1212 (alloc) | decomp map7_s03_3.c:3511-3535/3539-3832/3841-3906 |
| F1.4 | the 30-slot pool tick + the ground-static arm | **PORTED** | sh1_lightning.c:2390-2401 (`sh1_lightning_ground_static` = DD7D0), :2529-2531 (the D_800F4828 gate = DD868), :1365+ (the pool walk), the W139 cooldown-growth law :1214-1232 | map7_s03_3.c:3473-3509/4241-4297 |
| F1.5-1.6 | the bolt spawn helpers (the fight families) | **N-A** (fight-only: the walks stop at the fight start) — the module documents them dead at sh1_lightning.c:1140-1145 | — | map7_s03_3.c:3957-4152 |
| F1.7 | the impact-flash SFX gate (D_800EC770) | **PORTED** | sh1_lightning.c:359-365 (g_lnFlash — the table VERBATIM from the BIN), :1214-1232 (the reset/tick twins), the fire site in ln_strike_spawn | map7_s03_3.c:3127-3141 |
| F1.8 | D_800EC798 sky targets | **PORTED** (carried verbatim, dead for mode-7 — same verdict as the engine) | sh1_lightning.c:367-376 | map7_s03_3.c:3614/:3787 |
| F2.1 | the Incubus Init seed anim (Anim_3 @ 338) | **MISSING** | the ANM_SPAWN_SEEDS table (sh1_anm.c:5314-5325) has NO Incubus row — the spawn's first-tick anim never lands; the walk's incubus plays Still | incubus.c:115 |
| F2.2 | the Incubus control→anim map (Control_2/3/4/5) | **MISSING** | neither k_npcStateMap (215 rows) nor k_npcEnemyStateMap (10 rows) has ANY Incubus row — the generator skipped it ("no controlState switch", tools/npc_state_map.json) — the helper-dispatch class | incubus.c:210-289 |
| F2.3 | the attack machines | **N-A** (fight-only) | — | incubus.c:291-758 |
| F2.4 | the damage law | **N-A** (fight-only) | — | incubus.c:139-181 |
| F2.5 | **the Incubus anim-SFX dispatch (D_800EC8C8[13] + D_800EC8FC[340])** | **MISSING** | zero port representation (no table extraction, no dispatch site, no gate) — the tables are the map BIN .data at USA VA 0x800EC8C8/0x800EC8FC (sym.map7_s03.txt + incubus.h:42-44), the same W120 base law sh1_lightning.c used for D_800EC770 | incubus.c:945-967/:129-132 |
| F2.6 | the bolt-field arm gate | **N-A** for the walk (Control_10 is the fight start; the walk ends there) — but see F8.4 for the cutscene-side arms | — | incubus.c:1020-1034 |
| F2.7 | the bone cam | **N-A** (fight-only) | — | incubus.c:908-934 |
| F3.1-3.5 | the controller-arm helpers as driver rows | **MISSING** | tools/driver_semantics.json: **0 occurrences of `func_800DD9B0/DD9D4/DD9F8/DFB50/DFB74`** — no CALL_PATTERN, no compiled row, no walk fire; the incubus intro/writhe/fight-start arms never fire | map7_s03_3.c:5416/5500/6507/6648/5469/5505 |
| F3.6 | the controller twin swap (E9498/E94AC) | **MISSING** | unmodeled — see the F4 defect below | map7_s03_3.c:8092-8100/:5454/:5504/:5316 |
| F4.1 | the MonsterIncubator Init seed (Anim_2 @ 115) | **MISSING** | no ANM_SPAWN_SEEDS row for the slotSpawn9444 class (the MAR spawn's first-tick anim) | monster_incubator.c:468 |
| F4.2 | the MonsterIncubator control→anim map | **MISSING (the honest no-map)** | the controller writes NO anim for Control_1/2/3 (only Init's Anim_2 + the linkStatus chain); **the port currently resolves MAR SetState rows through the INCUBATOR twin's rows (k_npcStateMap "Incubator" 1→4/2→7/3→2) — WRONG for every walk past the E9498 swap (LAST5/ENDAA/ENDC family): the engine keeps MonsterIncubatorAnim_2, the port plays IncubatorAnim_2/3/1** | monster_incubator.c:848-875 vs incubator.c:55-77 |
| F4.3 | the frozen branch | **N-A** (the walk never freezes the world) — recorded for the fidelity pass | — | monster_incubator.c:995-1000 |
| F5 | the Incubator twin rows | **PORTED** | k_npcStateMap "Incubator" 1/2/3 → 4/7/2 (incubator.c:64/:69/:74) — correct for the vial-path walks (the swap is E94AC-restored there) | incubator.c:55-77 |
| F6.1 | the LITL spawn anim (Anim_1/true @ 0) | **MISSING** | no ANM_SPAWN_SEEDS row (the ANM_SPAWN_SEEDS stateStep-17 class covers Stalker/Bloodsucker only) | little_incubus.c:11-16 |
| F6.2-6.3 | **the LITL scale pulse** | **MISSING** | no port site (no bone-scale law anywhere in sh1_anm.c — the last3 case-49 window's LITL renders static-sized) | little_incubus.c:18-29/:36-37 |
| F7 | the Bloodsucker cutscene (map7_s02) | **PARTIAL** | the Chara_Spawn seed (stateStep 17) IS ported (ANM_SPAWN_SEEDS "Bloodsucker" 17 → Anim_7/true @ 81, sh1_anm.c:5320); **the in-cutscene ambient SFX pair (Sfx 1525/1527 + the falloff law) is MISSING** — and the whole scene is N-A for walks today (no map7_s02 walk in the corpus) | bloodsucker.c:59-113; map7_s02_2.c:1500-1501 |
| F8.1 | the spawns | **PORTED** | the spawns2 rows (modelLoad/slotSpawn/slotDespawn/anmSwap/anmRestore) — tools/gen_driver_semantics.py:715/3599-3649 | map7_s03_3.c:5409-6507 |
| F8.2 | the blood drip | **PORTED** | sem_blood_splash_apply + the emitter law, sh1_dms.c:7288-7357 | map7_s03_3.c:6454-6472 |
| F8.3 | the god fade | **PORTED** | the timerC6s rows + the AnmCharaInst.timerC6 consumer, sh1_dms.c:4884-4895 + sh1_anm.c:1273-1279 | map7_s03_3.c:7147-7151 |
| F8.4 | the bolt arms | **PORTED** | sh1_lightning.c:2390-2401/2529-2531 | map7_s03_3.c:6060-6108 |
| F8.5 | the SetStates | **PORTED for the NPC/BAR side; MISSING for BOS (no SetState rows exist — the incubus is driven by the F3 arms only); WRONG-TWIN for the post-swap MAR (F4.2)** | sh1_dms.c:6658-6740 | map7_s03_3.c:6055-7099 |
| F8.6 | the epilogue choreography | **PORTED** (the noise-grid paint `func_800D7D08` = the module's documented open item — PARTIAL at the family level) | sh1_lightning.c:837-1057/1397-1453/2504-2553 | map7_s03_3.c:4621-5070 |
| F9 | the NPC Npc_SfxPlay family | **PORTED** | sh1_anm.c:2706-2790 + k_npcAnimSfx (39 rows) + the W187 runtime words (npcControlState/npcFlags, sh1_anm.c:1288-1296/4626-4660) | chara_util.c:466-562 |
| — | the frozen-frame law (the two-branch Update) | **N-A today / a fidelity constraint** | the walk steps with dt; any freeze pass must keep anim+SFX+the bolt field alive | incubus.c:1036-1061; monster_incubator.c:974-1002 |

**Counts by verdict row: 11 PORTED, 2 PARTIAL, 9 MISSING, 7 N-A** (29
table rows bundling the 43 individual laws — F1.6's six spawn helpers, F3's
five arm helpers, F6's pulse pair). The PARTIAL rows: F7 (the seed ported,
the in-cutscene SFX pair missing) and F8.5 (BAR/NPC SetStates ported, BOS
has no rows at all, post-swap MAR resolves the wrong twin). Two PORTED rows
carry their own documented open slices: the F1 bolt-path machine (the
mode-7 live path only — the fight-families' cases are dead-for-the-walk,
sh1_lightning.c:1140-1145) and F8.6's noise-grid paint
(`func_800D7D08` — the module's open item). The MISSING set — F2.1, F2.2,
F2.5, F3.1-5, F3.6, F4.1, F4.2, F6.1, F6.2-3 — is the finale-boss controller
body, the direct material for the next PR wave.

## 4. THE TOP-5 HIGHEST-VALUE MISSING LAWS

1. **F3.1-5 — the controller-arm rows (the driver→boss seam).** The five
   `func_800DD9B0/DD9D4/DD9F8/DFB50/DFB74` sites are the ONLY anim
   drivers the Incubus/MonsterIncubator ever get inside the finale
   cutscenes (no SetState rows exist for BOS at all). Without them the
   LAST3/LAST4 walks' incubus spawns and **plays nothing** — the finale
   instance of "missing enemies within cutscenes". Cites:
   incubus.c:26-63, monster_incubator.c:404-428; the call sites
   map7_s03_3.c:5416/:5500/:6507/:6648/:5469/:5505.
2. **F2.5 — the Incubus anim-SFX family.** The only enemy-SFX law that
   runs in BOTH the live and frozen branches (incubus.c:1056) — 13
   id/volume pairs + the 340-entry anim-time map keyed off the anim
   clock, firing `Sfx_WithFlagsPlay` at the boss position. This is the
   largest single body of "missing sound effects from enemies" in the
   finale. Cites: incubus.c:945-967/:129-132, incubus.h:42-44; the tables
   at MAP7_S03.BIN .data VA 0x800EC8C8/0x800EC8FC (the W120 base
   0x800C9578 law — the same extraction sh1_lightning.c:356-363 already
   did for D_800EC770).
3. **F2.1 + F4.1 + F6.1 — the three finale-boss spawn seeds.** The
   `func_800E9444` class (the zeroed slot spawn) whose first-tick Init
   sets the anim: Incubus Anim_3@338 (incubus.c:115), MonsterIncubator
   Anim_2@115 (monster_incubator.c:468), LittleIncubus Anim_1/true@0
   (little_incubus.c:16). The port's ANM_SPAWN_SEEDS (sh1_anm.c:5314-5325)
   covers the `Chara_Spawn` class only (Stalker/Bloodsucker/Parasite/
   MonsterCybil/Cat) — the finale trio renders at status 0.
4. **F4.2 + F3.6 — the wrong-twin SetState resolution.** For every walk
   past the `func_800E9498` swap (LAST5, the ENDAA/ENDC family), the
   engine's MAR runs `MonsterIncubator_Update` — whose Control_1/2/3
   write NO anim (the god keeps the Init's Anim_2) — while the port
   resolves the same SetState rows through the `Incubator` twin's map
   (1→IncubatorAnim_2, 2→Anim_3/true, 3→Anim_1) and animates a god that
   the engine holds still. Cites: monster_incubator.c:848-875 vs
   incubator.c:55-77; the swap map7_s03_3.c:8092-8100/:5504.
5. **F6.2-3 — the LITL scale pulse.** The sine-pulse bone scale
   (`D_800EDA00 += dt*10; scale = sin(min(…/80,1)>>2)` on bones 1/7) is the
   visible life of the little incubus swarm during LAST3's case-49
   window (the same window the ported blood-drip rows already serve).
   Cites: little_incubus.c:18-29/:36-37.

## 5. THE NEXT-SESSION PR QUEUE (smallest-first, one PR per law)

1. **PR-1 — the finale spawn-seed rows** (smallest; data-only + one
   lookup). Add the three rows to ANM_SPAWN_SEEDS (sh1_anm.c:5314-5325)
   for the `slotSpawn9444` class (the zeroed spawn — the seed fires on the
   spawn row itself, matching the engine's first-tick Init):
   `{ "Incubus", -1, ANIM_STATUS(3,false), 338 }` (incubus.c:115),
   `{ "MonsterIncubator", -1, ANIM_STATUS(2,false), 115 }`
   (monster_incubator.c:468), `{ "LittleIncubus", -1, ANIM_STATUS(1,true), 0 }`
   (little_incubus.c:16). The stateStep-agnostic (-1) form already exists
   (Parasite/MonsterCybil/Cat). Wiring: `sh1_anm_chara_slot_spawn` /
   the spawns2 fire site. Gate: a w201 test asserting the three seeds +
   the LAST3/LAST4 walk's BOS status == 6.
2. **PR-2 — the Incubus state-map rows** (the W130-supplement class —
   hand rows, the generator's fold a follow-up): Control_2 → status 2
   (incubus.c:212-216), Control_3 → 4 (:225-230), Control_4 → 8
   (:275-279), Control_5 → 8 (:283-287). Also the honest no-map row for
   MonsterIncubator 1/2/3 (the controller writes nothing — the print-only
   law, the same form k_npcEnemyStateMap.h:60-61 documents for
   MonsterCybil's delegated AI). Gate: the enemy_state_map_gate re-derives
   every new row from the decomp text.
3. **PR-3 — the controller-arm row family** (the extractor's new
   CALL_PATTERNS + the walk fire). Patterns for
   `func_800DD9B0/DD9D4/DD9F8/DFB50/DFB74` with the target resolution
   (`&NPC_CHARA(n)`); the compiled rows carry (npcSlot, armState); the
   walk fire = `sh1_anm_npc_set_control_state(chara, state)` + the
   state-map consult (PR-2) + the seed-class side effects (DD9B0 on a
   pre-init slot writes stateStep 2 — incubus.c:33-36). The 6 corpus sites:
   map7_s03_3.c:5416/:5500/:6507/:6648/:5469/:5505.
4. **PR-4 — the incubus anim-SFX tables + dispatch** (the biggest audible
   body; data + one consumer). Extract D_800EC8C8[13] + D_800EC8FC[340]
   from MAP7_S03.BIN (the W120 base; the generator law sh1_lightning.c
   :356-363 already established for this BIN) into a generated header; the
   consumer = a new boss-anim-sfx gate in sh1_anm.c's tick riding the
   W187 npcControlState/anim-time infrastructure (anm_npc_sfx_gate's
   sibling): `idx = D_800EC8FC[anim.time >> 12]; if (idx != 13 && idx !=
   prev) Sfx_WithFlagsPlay(D_800EC8C8[idx]…)` (incubus.c:954-964).
5. **PR-5 — the LITL scale pulse** (render-side). The accumulator + the
   sin law + the bones-1/7 scale write on the LittleIncubus instance
   (little_incubus.c:18-37); the consumer is the chara render path
   (sh1_render/sh1_anm's instance draw — the same seam the timerC6 dim
   rides). Scope note: needs the bone-scale consumer; if that seam is
   heavier than expected, split into the accumulator + gate first.
6. **PR-6 — the controller twin-swap law** (fixes the F4.2 defect).
   A walk-side state bit set by the `func_800E9498`/`func_800E94AC` sites
   (map7_s03_3.c:8092-8100; the fires at :5454/:5504/:5316 — the same
   CALL_PATTERN class as PR-3) that flips MAR's controller identity and
   makes the SetState consult use the MonsterIncubator's honest no-map
   (the god holds Anim_2) instead of the Incubator rows.
7. **PR-7 — the Bloodsucker SFX pair rows** (data-only; N-A for walks
   today, lands the law for the corpus expansion). The ambient pair +
   the falloff law (bloodsucker.c:59-113) as rows on the anim-SFX table
   (the k_npcAnimSfx class — the Sfx_WithFalloffAndPitchPlay form needs
   the pitch/volume attributes, the Sd_SfxAttributesUpdate family the
   W199 record already queued).

The queue's dependencies: PR-1 and PR-2 are independent (land first, both
tiny); PR-3 consumes PR-2; PR-4/PR-5/PR-6 independent after PR-1; PR-7
independent anytime.

## 6. THE HONEST REMAINS (not this front's body)

- The FIGHT-side laws (the attack machines, the damage/health laws, the
  difficulty timers, the fight bolt spawns F1.6/F2.3/F2.4/F4) stay N-A
  while the corpus is cutscene-walks-only; they are fully mapped above
  for the day the front expands.
- The map7_s02 bloodsucker TANK scene + the map7_s01/s02 Lisa-family
  cutscenes have no staged walks (the corpus carries NURSE1/NURSE2 for
  map7_s01 — verified — but nothing for s02); the F7 laws are recorded
  for that expansion.
- The noise-grid paint (`func_800D7D08` behind D_800F4838) — the
  sh1_lightning.c header's own documented open item (:52-61), carried
  here unchanged.
- The anim-selection root cause (WORKLOG :19524) overlaps PR-1/PR-2/PR-3:
  the finale-boss half of that defect family is exactly this record's
  MISSING set; the player-side half is the W197-ANIM front.
- The `LitteIncubusControl`/`LittleIncubusBone` enums (little_incubus.h)
  name only states 1/bones 1/7 — the decomp's own honesty; the scale law
  cites stand.

## 7. VERDICT

The lightning/bolt family (the W187/W197 worklog's cited window) is
ported and was re-verified against its decomp cites this session. The
**enemy controllers proper — the Incubus, the MonsterIncubator twin, and
the LittleIncubus — are a 7-law hole** (seeds, state maps, arm rows, SFX
tables, scale, twin swap) with zero ported representation; the Incubus's
anim-SFX family is the largest missing "enemy sound" body in the finale,
and the controller-arm rows are the reason the finale's spawned bosses
play nothing. The wrong-twin SetState resolution is the one
currently-WRONG (not merely missing) law found. No false positives
shipped: this record changes no production code.

— W201-ENEMY, 2026-12-28.
