# CS-P — Cutscene Particle/VFX Audit (REPORT ONLY — no files modified)

Scope: particle/effect spawn calls inside the 24 cutscene-driver files of the decomp
(`/home/z/my-project/repos/decomp`), cross-checked against the port
(`/home/z/my-project/repos/PoC`). Every claim cites file:line; open files, zero guessing.
User-visible bug under test: **"Missing blood, glass and fire visual effects that are
supposed to run in specific cutscenes."**

Method: grepped all 24 files for `sharedFunc_800CCB8C_0_s01`, `sharedFunc_800CAAD0_1_s05`,
`sharedFunc_800CABF8_1_s05`, `func_8005F6B0`, `func_800625F4`, `func_80064F04`,
`func_8005E70C`, `func_8005E414`, `func_8005E650`, `func_8005F55C`, `Particle_EnvironmentSet`,
`WeatherParticle_SystemUpdate`, plus a full `func_8005xxxx|func_8006xxxx|func_800Cxxxx`
and `Particle_*` sweep (which additionally surfaced `Particle_UfoSpawn`,
`sharedFunc_800CB7F4_1_s01` smoke, and the water family). 25+ lines of context read
around every hit. False positives (excluded, with reasons) are listed in (B.4).

---

## (A) The effect-system map (the decomp ground truth)

### A.1 `func_8005F6B0` — BLOOD SPLASH — `src/bodyprog/gfx/env_effects.c:782-1089`
Signature `func_8005F6B0(s_SubCharacter* chara, VECTOR3* pos, s32 size, s32 type)`:
- `arg3` (type) is remapped through `func_8005F55C` (`env_effects.c:678-762`) which
  consults `g_GameWork.config.extraBloodColor` (the cheat-menu blood-color option;
  value 14 forces type 5 at `env_effects.c:799-802`).
- `arg2` (size) 1..9 selects the burst shape (`env_effects.c:808-870`): e.g. size 8 →
  `var_s5=3` spray quads, `count=0` floor splats, `unkCount=16`; size 9 → `var_s5=1`
  single emitter, `count=0`, `unkCount=16`; size 3 → up to 18, 1..2 floor splats.
- Spawns `ParticleType_1` blood-spray particles at `pos ± rng(-255,256)` per axis
  (`env_effects.c:906-956`), each with a 4-frame sprite anim (`field_C.s_1.field_0`,
  :924-931) and 16/32px size (:938-950).
- Then the floor-splat half: builds `q20_12 dists[150]` (`env_effects.c:788`), sorts the
  camera-relative distances of existing splats (:968-1032), recycles the nearest
  `count` splats and spawns `ParticleType_2` floor pools at `pos ± rng(-1023,1024)x /
  ± rng(-2047,2048)y`, each snapped to the floor via a `Collision_SurfaceGet` raycast
  (:1045-1077) and killed if the surface is a non-stainable floor
  (`func_8005F680`, :764-780). Visual: a spray of small blood sprites plus round
  **floor splats that persist** (they live in the map's `bloodSplats[]` buffer until
  recycled, map.h `g_MapOverlayHdr.bloodSplats`).
- Outside cutscenes the same fn is the combat hit-splash (`bodyprog/chara/combat.c:1523`).

### A.2 `func_800625F4` — BLOOD POOL (growing floor stain) — `env_effects.c:1861-1882`
Spawns one `ParticleType_4`. Args: `pos`, `arg1` = initial radius (raw, stored in
`field_C.s_0.field_2`), `arg2` = color remap through `func_8005F55C`, `arg3` = initial
growth state (`field_10.field_0 = arg3 * Q12(5.0f)`, :1881). Its update/draw
`func_80062708` (`env_effects.c:1884-2100+`) samples 4 collision surfaces around the
pool (:1961-1974), grows the pool over time (clamped to Q12(45), :1928-1932), and draws
a **4x4 grid of 16 semi-transparent quads** (`setPolyFT4` x16, :2044-2063, tpage 43,
clut 147 = the BLOOD/bld-ripple sheet) that darkens as it ages (:2065-2080). Visual: a
blood puddle that visibly spreads on the floor.

### A.3 `func_80064F04` — one-shot marker sprite — `env_effects.c:2629-2642`
Spawns `ParticleType_31` (a single-frame semi-transparent gray-blue quad,
`func_80064FC0` :2644-2689). **No cutscene driver in my block calls it** (only
`map1_s00.c:893`, out of scope). Listed for completeness.

### A.4 `func_8005E70C` — particle CLEAR — `env_effects.c:311-344`
Zeroes particle slots of types {1,2,3,15,16,17,20,21,22} (blood spray, blood splats,
weather-ish types) and **all blood splats**, and clears `D_800C4414`. It is a cleanup,
not a spawn. (`func_8005E414` :233-281 = ordering-table draw-area/offset setup;
`func_8005E650` :283-309 = full particle+blood-splat buffer clear + world-object
re-init. Neither is a visual effect; both are buffer plumbing.)

### A.5 `sharedFunc_800CCB8C_0_s01` — GLASS BURST — `src/maps/common/particles/glass.c:32-158`
Header comment glass.c:28-30: *"Glass-breaking particle effect? Included in M0S01 and
M7S01. Called by cutscene event code."* Args (from the call sites):
`(VECTOR* paneCentre, VECTOR* normalPoint, s16 forceQ12, s32 shardSize, s16 halfWQ12,
s16 halfHQ12, s32 gridStep, s32 slotBase)`. It scatters `ParticleType_Glass0 (23)
+ slotBase` shards over an ellipse (`halfW`x`halfH`; `halfH==0` → disc, glass.c:66-74),
each shard given a ballistic velocity toward `paneCentre−normalPoint` scaled by
`force * rng(64,191)>>7` (:142-144), a spin word (:146-147, :134), gravity
(g_GravitySpeed, :238-240) and floor collision that kills the shard (:263-270). Draw
`sharedFunc_800CD1F8_0_s01` (glass.c:160-367): 16x16-tile textured quad, lit
(`func_80055A90`, :357), size ∝ shard class (`field_B>>4` squared, :185/:216).
Visual: the window blows out into dozens of spinning, lit glass shards that rain down.
Registration: the draw fn is the map-header slot `.func_8C`
(`map0_s01/header.c:77`, `map7_s01/header.c:113`), dispatched from the master particle
loop `func_8005E89C` (`env_effects.c:561+`, slot cases 23-26).

### A.6 Fire — `src/maps/common/particles/fire.c`
- `sharedFunc_800CAAD0_1_s05` (`fire.c:26-76`) = INIT/EMITTER START: reads the config
  struct `sharedData_800D8568_1_s05` (type `s_MapOverlayHdr_5C`, `include/bodyprog/map/map.h:294-319`),
  fills up to `field_C` free particle slots (type 8 flame / 10 puff / 12 dormant;
  `fire.c:54-73`) and arms `D_800C4414 |= 1<<0` (:75).
- `sharedFunc_800CABF8_1_s05(idx, respawn)` (`fire.c:78-154`) = per-particle (RE)SPAWN:
  random radius/angle within the config (circular mode when `flags & 1`, :141-150),
  lifetime/age seeds, sprite class `field_B` (:153).
- Per-tick update+draw: `sharedFunc_800CB040_1_s05` (`fire.c:156-318`, flames/puffs —
  textured 64x64 billboards, orange→dark color ramp :184-197, orbit swirl :210-228,
  respawn on age wrap :247-278) and `sharedFunc_800CB884_1_s05` (`fire.c:320-436`,
  embers/smoke — 8x8 gray/red sprites :338-362).
- **Registration dependency (task item 3):** the map overlay header binds
  `.field_5C = &sharedData_800D8568_1_s05`, `.func_60 = sharedFunc_800CABF8_1_s05`,
  `.func_64 = sharedFunc_800CB040_1_s05`, `.func_68 = sharedFunc_800CB884_1_s05` at
  `map4_s01/header.c:61-64`, `map3_s05/header.c:70`(+neighbours), `map1_s05/header.c:56`.
  The master loop calls them: respawn at `env_effects.c:435` and `:470`, dispatch
  `case 8 → func_64` at `env_effects.c:593-595`, `case 9/11 → func_68` at `:598-600`,
  and the fire rise speed reads `g_MapOverlayHdr.field_5C->field_E` at `:416-418`.
  **Without the header registration the INIT fills the buffer but nothing renders or
  moves — invisible fire.** The AQRM cutscene (`map4_s01_2.c:847`) therefore *requires*
  `map4_s01/header.c:61-64`, and the FIRE.TIM texture requires the map-boot loader
  `Map_EffectTexturesLoad` (`env_effects.c:105`, `MapIdx_MAP4_S01` row `:153-158`,
  gated on `!EventFlag_306`; called from `game_boot.c:377`).

### A.7 Smoke — `src/maps/common/particles/smoke.c`
`sharedFunc_800CB7F4_1_s01` (`smoke.c:19-44`) starts the emitter from the config struct
`sharedData_800DEE50_1_s01` (written by the cutscene immediately before): seeds
`field_4` particles of type 13 with pre-aged columns ("already developed at frame 0",
smoke.c:24-40) and arms `D_800C4414 |= 1<<1`. Types 13/14 are advanced/drawn by
`sharedFunc_800CBA38_1_s01` / `sharedFunc_800CBB30_1_s01` (smoke.c:75-217) —
rising gray puffs (3 sprites, `field_B = Rand%3`), fading with age and a dissipate
angle. Registered via map-header `.field_7C/.func_80/.func_84`
(`map1_s01/header.c:75-77`, `map6_s04/header.c:76-78`), dispatched at
`env_effects.c:611-617`.

### A.8 UFO — `src/maps/common/particles/ufo.c`
`Particle_UfoSpawn(VECTOR3* pos, u16 width, u16 height, u32 flags)` (`ufo.c:13-29`)
spawns `ParticleType_Ufo (35)`; draw `sharedFunc_800CE688_1_s03` (`ufo.c:31+`) renders
the ENBAN.TIM saucer sprite; `flags & 1` additionally paints the full-screen
light-beam overlay (ufo.c:66-97). Header comment ufo.c:10-11: the family is
"included in M1S03, M4S05, M5S01, M6S01 and M6S02, drawn during the Channeling Stone
cutscenes". Draw registration: map-header `.func_B4`
(map1_s03/map4_s05/map5_s01/map6_s01/map6_s02 headers), dispatched `env_effects.c:650-651`.

### A.9 Weather — `src/maps/common/particles/particle.c`
`Particle_EnvironmentSet(s8 envType, u32 intensity)` (`particle.c:3733-3827`) packs the
weather recipe (types 0 none / 1 snow / 2 rain / 5-6 rain+wind with the 135000
E32D0 constant, `particle.c:3781-3799`); `WeatherParticle_SystemUpdate(arg, mapIdx,
phase)` (`particle.c:103/151`) is the per-tick weather update (phase 0 = (re)init,
phase != 0 = advance). Cutscenes call the pair to START or CHANGE rain/snow mid-scene.

### A.10 Water — `src/maps/common/particles/water.c`
`sharedFunc_800CBC98_1_s02` (`water.c:70-92`) = burst-start of `ParticleType_Water(27)`
splash particles from the config `sharedData_800E30C8_1_s02` (emitter positions,
directions, speeds — written by the event); `sharedFunc_800CBD58_1_s02` (`water.c:94-107`)
kills all 27/28 water particles (stop). Draw `sharedFunc_800CBDA8_1_s02`
(`water.c:109+`). Used by the map1_s03 drain cutscene and (same family) the map1_s02
waterfall.

### A.11 Effect-texture loading (prerequisite for the visuals)
`Map_EffectTexturesLoad(mapIdx)` (`env_effects.c:105-231`) queues GLASS.TIM
(MAP0_S01, :130-135), WATER.TIM (MAP1_S02/S03, :137-140), FIRE.TIM (MAP1_S05 :142-144,
MAP3_S05 :146-151, MAP4_S01 :153-158 — all gated on the "already seen" event flag),
BLOOD.TIM (MAP4_S05, :160-162). The glass event in map7_s01 loads GLASS.TIM itself
(`map7_s01_2.c:905`); the UFO cutscenes load ENBAN.TIM themselves
(`map1_s03.c:1479`, `map4_s05.c:360`, `map5_s01.c:830`, `map6_s01_2.c:724`;
UFO5 additionally UFO1/UFO6 TIMs at `map6_s02_2.c:479-481`).

---

## (B) The site table

### B.1 Effect spawn/stop sites (ranked by user-visible importance)

| # | Driver | Containing fn | Case/step | Call + args | Visual effect | Decomp cite | Port extracted? | Port wired? | What's needed |
|---|--------|---------------|-----------|-------------|---------------|-------------|----------------|-------------|----------------|
| 1 | **CAFE2** (café window crash — the famous Air Screamer dive) | `MapEvent_AirScreamerIntroCutscene` (map0_s01_events.c:577; CAFE2.DMS loaded map0_s01_events.c:825/971; port driverFns confirm) | case 15 (timer ≈115→146) | `sharedFunc_800CCB8C_0_s01(&D_800CCA1C, &D_800CCA28, Q12(2.5f), Q12(0.05f), Q12(0.6f), Q12(0.4f), Q12(0.1f), 0)` + Sfx_Unk1373 (:689) | Front window bursts: dozens of shards from (0.8,−1.4,267.7) toward (0.3,−1.4,267.7), speed Q12(2.5), 0.6x0.4 pane, size 0.05 | map0_s01_events.c:688 (consts :570-571); glass.c:32 | **YES** — sh1_glass.c:236-240 ports this exact call (kGlassBreakMap0S01[0]) | **PARTIAL** — room-level stand-in: enabled via scene GLB (sh1_main.c:7087-7100), breaks at the derived fixed tick 258 (sh1_glass.c:188-189, derivation :180-187), ticked on the playback clock (sh1_preview.c:394-398). NOT driven by the driver step machine; sh1_dms.c has zero glass hooks. **Glass SFX missing too** (see C.3) | Add a `glassBreak` semantic family to gen_driver_semantics.py + a `Sh1DmsSemGlass` row in sh1_dms.c firing the port's `glass_break` at step 15; also extract Sfx_Unk1373/1374/1375 |
| 2 | **CAFE2** | same fn | case 17 (timer ≈146→147) | `sharedFunc_800CCB8C_0_s01(&D_800CCA40, &D_800CCA4C, Q12(3.0f), Q12(0.08f), Q12(0.4f), Q12(0.4f), Q12(0.058f), 0)` + Sfx_Unk1374/1375 (:702-703) | Second window at (0.8,−1.4,273.9) bursts with more force (Q12(3.0)) | map0_s01_events.c:701 (consts :573-574) | **YES** — sh1_glass.c:241-244 (kGlassBreakMap0S01[1]) | **PARTIAL** — same as #1; the module does fire both breaks (nBreaks=2, sh1_glass.c:628) at tick 258 + 53 (sh1_glass.c:184-185) | Same as #1 |
| 3 | **AQRM** (the "other church" altar — the powder ignites, Harry passes out, Cybil finds him; msgs 91-97 map4_s01_2.c:91-97) | `func_800D3420` (map4_s01_2.c:787; AQRM.DMS loaded :691) | case 0 | Config write `sharedData_800D8568_1_s05 = {field_1=3, flags=(1<<4)\|(1<<0), field_C=0xFA(250), ...}` (:828-843) then `sharedFunc_800CAAD0_1_s05()` | **250-particle fire burst** at (0xB04B0,~−2,0x132CE) with circular radius, scene light set at the fire (:849-852), `lightIntensity Q12(2.5)` (:858), fire roar Sfx_Unk1540 (:863); fire killed at case 9 (:936-938) and end (:1062-1064); Cybil spawns case 10 (:956) | map4_s01_2.c:828-847; fire.c:26-76 | **YES** — sh1_fire.c:174-178 ports the verbatim AQRM config (kFireCfgMap4S01); Sfx_Unk1540 rows extracted (AQRM sfxCalls cite :863/:942) | **PARTIAL/WRONG-MODE** — the family exists (enable sh1_main.c:7058-7061, tick sh1_preview.c:386-390) but boots in sustained mode `field_1=0` from t=0 (sh1_fire.c:63-72 "the PoC has no cutscene scripting", `g_fireBootMode=0` :542-548) — an always-on room fire, not the cutscene burst→kill sequence; no case-0 start / case-9 kill | Drive `fire_emitter_start` with the cutscene's mode-3 boot at AQRM step 0 and the case-9 slot-zero kill from the driver walk (the module already ports the whole mode state machine, sh1_fire.c:69-72) |
| 4 | **AMUSE1** (possessed-Cybil scene — Harry throws the red liquid/aglaophotis, the parasite bursts out) | helper `func_800E73B4(timer)` (map6_s04_2.c:3878-3905), called every tick from `func_800E3244` case 2 (:2493); AMUSE1.DMS loaded :2467 | case 2, while cutscene timer in (Q12(6.0), Q12(8.0)) — the throw impact | `func_8005F6B0(&NPC_CHARA(0), &sp48, 9, 15)` (USA) / `(..., 9, 1)` (pre-USA) where `sp48` = Harry's **right-hand bone** world pos + offset (10,−17,30) (:3887-3897) | **Red-liquid splash**: size 9 = 1 emitter, 16-particle spray at the bottle-impact point on Cybil (blood sprites; no floor splats). The decomp itself flags the arg change as "@bugfix?" (:3899-3903) | map6_s04_2.c:3878-3905, call site :2493 | **NO** — no port module implements `func_8005F6B0` (grep `8005F6B0` in PoC src → 0 hits); BLOOD.TIM asset IS extracted (input/BLOOD.TIM → acid_tim_data.h, sh1_platform.c:164-170) | **NO** | Port `func_8005F6B0` (+`func_8005F55C`) as a blood family keyed to the driver step; the AMUSE1 site needs the right-hand-bone position from the chara tick |
| 5 | **AMUSE1** | `func_800E7944(stage)` (map6_s04_2.c:3981-4067) — smoke controller; called at case 6 (start, :2515), case 7/9 (follow, :2521/:2534), case 8 (shrink, :2528), case 10 (stop, :2543), default (stop, :2657) | case 6 (timer 59) | stage 0: config `{field_0=1 (square spawn), field_4=0x1C(28), field_A=0x266, field_1=0x1C, field_C=−0x199, field_E=0x51, field_1C=0x8000, field_12=−0x80}` then `sharedFunc_800CB7F4_1_s01()` (:4032-4044) | **Smoke billowing from Cybil** (emitter follows her head/mouth bone — `npcBoneCoordBuffer[0x1F]`/`[1]`, :4001-4016), the parasite writhing inside; stage 1 shrinks the puffs; stage 3 kills them | map6_s04_2.c:3981-4067 + call sites :2515-2657 | **YES** — sh1_smoke.c ports the MAP6_S04 config verbatim (header cites map6_s04_2.c:3996-4046) | **PARTIAL** — room-level stand-in (enable sh1_main.c:7158-7160, tick sh1_preview.c:405-409); the bone-following emitter is documented **UNREACHABLE** (sh1_smoke.c:156 — the `--smoke-at` stand-in); start/shrink/stop not step-driven | Add smoke start/stop semantic rows; feed the NPC bone position (the port's chara tick has bone coords) into the emitter each tick |
| 6 | **LAST3** (the Incubus birth — the red spray as the god is born from Alessa) | `func_800E514C` (map7_s03_3.c:6111; LAST3 fn per port driverFns) | case 49, while timer advances 418→498, re-firing every ~0.2-0.3 s (`sysStateStepData[0] > Q12(0.3)`, :6460-6468) | `func_8005F6B0(g_SysWork.npcs, &pos, 8, 1)` where `pos` = NPC0(LittleIncubus) position + (0.2,−0.9,0.2) (:6463-6465) | **Repeating blood spurts** on the newborn Incubus (size 8 = 3 spray quads, 16-particle) during the birth; cleared at case 50 (`func_8005E70C()`, :6487) when the Incubus model swaps in | map7_s03_3.c:6460-6471, clear :6487 | **NO** — no `func_8005F6B0` port (see #4) | **NO** | Same blood family as #4; fire rows at LAST3 step 49 (interval + pos from NPC0) + step 50 clear |
| 7 | **HP1F03** (hospital reception — Kaufmann intro; the wounded-monster aftermath) | `func_800D0CF8` (map3_s00_2.c:124; HP1F03.DMS loaded :152) | case 0 | `func_800625F4(&Q12_VECTOR3(95.8f, 0.0f, 101.27f), 0x48, 2, 1)` ×3 (95.8/101.27, 96.05/101.07, 96.1/100.68) | **Three spreading blood pools** on the reception floor as the cutscene opens (radius 0x48, color 2, growth 1) — the aftermath the scene is staged around | map3_s00_2.c:163-165 | **NO** — no `func_800625F4` port (grep → 0); the BLD-ripple pool texture sheet IS extracted (bld_ripple_data.h, sh1_platform.c:142-145) | **NO** | Port `func_800625F4`+`func_80062708` (the 16-quad growing pool); 3 spawn rows at HP1F03 step 0 |
| 8 | **POOL1** (Annie's Bar — Kaufmann shoots the Mumbler) | `MapEvent_KaufmannBarFightCutscene` (map5_s02_2.c:497; POOL1.DMS loaded :528) | case 21 (timer 207; the shot) and skip-path case 45 | `func_800625F4(&Q12_VECTOR3(139.3f, 0.0f, 23.6f), 120, 3, 1)` | **The Mumbler's blood pool spreading on the bar floor** (radius 120, color 3) right after the gunshot; blood-spray particles cleared at case 46 (:789-793) | map5_s02_2.c:650, :781, clear :789-793 | **NO** — same as #7 | **NO** | Same pool family; spawn row at POOL1 step 21 (+45) |
| 9 | **ENDAA/ENDAB** (ending A — Harry in the rain with the baby) | `func_800E787C` (map7_s03_3.c:7253; ENDAB.DMS :7289; port driverFns map ENDAA+ENDAB to this fn) | step 31 (start), every step ≥31 (per-tick) | `Particle_EnvironmentSet(2, 127)` (:7260) + `WeatherParticle_SystemUpdate(0, mapIdx, step != 31)` (:7265) | **Rain starts mid-ending** (env type 2 = rain) and keeps falling through the epilogue | map7_s03_3.c:7258-7266 | **YES (system)** — the weather system is fully ported (sh1_rain.c/sh1_snow.c; `particle_environment_set` sh1_rain.c:903; AUDIT.md:12-17) | **NO (event)** — no cutscene hook: rain comes only from the scene GLB's static weather; `Particle_EnvironmentSet`/`WeatherParticle_SystemUpdate` appear nowhere in sh1_dms.c | Add environment-set rows (fn, step, args) to the semantics + a sem hook calling `particle_environment_set`/`sh_particle_weather_target_set` at step 31 |
| 10 | **ENDBA/ENDBB** (ending B — the rain over the town) | `func_800E86BC` (map7_s03_3.c:7660; ENDBB.DMS :7690; port maps ENDBA+ENDBB here) | step 8 (start), every step ≥8 | `Particle_EnvironmentSet(2, 127)` (:7667) + `WeatherParticle_SystemUpdate(0, mapIdx, step != 8)` (:7672) | Same rain-start for the B ending | map7_s03_3.c:7665-7673 | **YES (system)** | **NO (event)** | Same as #9 |
| 11 | **RSU** (the sewer exit — Harry emerges into the rain at the lake) | `func_800EB11C` (map6_s00.c:101; RSU.DMS loaded :170) | case 0 (rain on), case 10 (heavy), default/end (keep heavy) | `Particle_EnvironmentSet(2,127)` + `WeatherParticle_SystemUpdate(0, mapIdx, 0)` (:184-185); then `Particle_EnvironmentSet(6,127)` + update at case 10 (:236-237) and end (:303-304) | **The light→heavy rain transition** as Harry steps out of the sewer (type 6 = rain+wind, E32D0=135000, particle.c:3791-3799) | map6_s00.c:184-186, :236-238, :303-304 | **YES (system + recipe)** — the exact map6_s00 recipe is ported as the K_W debug key (sh1_main.c:1518-1538, citing map6_s00.c:184-186) | **NO (event)** — the recipe exists only behind the debug key; not fired by the RSU driver walk | Environment-set rows at RSU steps 0/10/default calling the already-ported recipe |
| 12 | **OPEN** file (the Cheryl-spotted scene of the opening) | `MapEvent_CutsceneCherylSpotted` (map0_s00_2.c:409; same file as the OPEN driver `MapEvent_CutsceneOpening` :72, which itself has no effect calls) | case 1 | `WeatherParticle_SystemUpdate(0, g_SavegamePtr->mapIdx, 0)` | One-shot (re)sync of the falling **snow** as the scene begins (the opening snow over the street) | map0_s00_2.c:501 | **YES (system)** — snow family ported (sh1_snow.c) | **NO (event)** — snow only from the scene GLB boot weather | Environment-set/update row at step 1 |
| 13 | **UFO1** (Channeling Stone, school rooftop; "What?" / "That light!?") | `func_800DCDDC` (map1_s03.c:1438; UFO1.DMS :1480; ENBAN.TIM :1479) | cases 6/7/8/9 (per-frame while held) | `Particle_UfoSpawn(&D_800E200C, Q12(0.5f), Q12(0.05f), 0)` ×3 + case 8 `(..., Q12(0.5f), Q12(0.05f), 0)` with head-bone camera (:1532-1535) | **A single UFO saucer** drifting up-left over the school; Sfx_Unk1467 hum (:1485-1486) | map1_s03.c:1523, 1528, 1534, 1539 | **YES** — sh1_ufo.c ports the family; kUfoEmitMap1S03 (sh1_ufo.c:314) documents this exact site (header cites map1_s03.c:1523-1539); Sfx_Unk1467 rows extracted | **PARTIAL** — room-level POST-event stand-in: saucers always-on once the overlay binds (enable sh1_main.c:7225-7229, tick sh1_preview.c:422-426), fixed emitter positions (binary-only D_800E200C = documented (0,0,0) stand-in, sh1_ufo.c:182, :313); the driver's per-frame spawn + saucer motion not step-driven | ufoSpawn rows at steps 6-9 (the module already ports the spawn call verbatim); optionally drive the emitter pos per step |
| 14 | **UFO2** (lakeside pier; the channeling stone over the lake) | `func_800D6BC0` (map4_s05.c:316; UFO2.DMS :361; ENBAN.TIM :360) | cases 6/7 (far), 8 (close-up), 9 (drift-away) | `Particle_UfoSpawn(&D_800D7D88, Q12(0.6f), Q12(0.15f), 0)` (:411/:416/:426); case 8 close-up `(..., Q12(1.0f), Q12(0.2f), 1)` — **arg3&1 = the full-screen beam** (:421) | The saucer over the lake + the **light-beam full-screen overlay** during the close-up; the emitter (155,−16,28) is code-initialized (:394-396) and bobs (:429-452) | map4_s05.c:411, 416, 421, 426 | **YES** — kUfoEmitMap4S05 + kUfoEmitMap4S05Beam (sh1_ufo.c:320-325) | **PARTIAL** — same stand-in model; the beam variant is ported (sh1_ufo.c:67-70) but its case-8 timing and the bobbing motion are not step-driven | ufoSpawn rows at steps 6-9 incl. the beam flag at step 8 |
| 15 | **UFO3** (hospital roof front) | `func_800EC42C` (map5_s01.c:777; UFO3.DMS :831) | cases 6/7 (far), 8 (close-up+beam), 9 (eratic drift, 1015) | `Particle_UfoSpawn(&D_800F0180, Q12(0.5f), Q12(0.05f), 0)` (:880/:885/:1015); case 8 `(..., Q12(1.0f), Q12(0.1f), 1)` (:890) | Saucer + beam; the emitter flies a scripted dodge pattern (:897-1013) | map5_s01.c:880, 885, 890, 1015 | **YES** — kUfoEmitMap5S01(+Beam) (sh1_ufo.c:328-333; D_800F0180 documented binary-only) | **PARTIAL** — stand-in; the dodge pattern (mulX/mulZ table :897-1010) not ported | spawn rows + optionally the dodge table |
| 16 | **UFO4** (hospital roof rear — **5 saucers**) | `func_800D2658` (map6_s01_2.c:680; UFO4.DMS :725) | cases 6/7 (all 5), 8 (close-up, only saucer 0 beams), 9 (scatter) | `for i<5: Particle_UfoSpawn(&D_800D4174[i], Q12(0.5f), Q12(0.05f), i==0)` (:777/:786/:795/:823) | **A ring of five saucers** (radius table D_800D4114, :735-740) that scatter outward at case 9 (:802-819) | map6_s01_2.c:775-824 | **YES** — kUfoEmitMap6S01[5]+Beam[5] (sh1_ufo.c:339-346) | **PARTIAL** — stand-in; scatter motion not step-driven | spawn rows for the 5-emitter loop |
| 17 | **UFO5** (the boat — **15 saucers**, the last stone spot) | `func_800CFC34` (map6_s02_2.c:376; UFO5.DMS :424) | cases 6/8 (all 15), 9 (far variant), tail steps | `for i<15: Particle_UfoSpawn(&D_800D3B78[i], Q12(0.5f), Q12(0.05f)/Q12(0.15f), 0)` (:473/:489/:498/:582); case 7 loads UFO1/UFO6 TIMs (:479-481) | **Fifteen saucers** over the lake ("That light!?" msg 24); the ending-UFO setup | map6_s02_2.c:471-498, 578-582 | **YES** — kUfoEmitMap6S02[15] (sh1_ufo.c:356-377) | **PARTIAL** — stand-in (15 fixed emitters) | spawn rows |
| 18 | **LOCKER-file smoke event** (school chemistry — the chemical poured on the hand statue; the fumes reveal the gold medallion) | `func_800D7308` (map1_s01.c:176 — a scripted map EVENT in the LOCKER file; the LOCKER driver itself `func_800D87C0` :813 has **no** effect calls) | case 6 (start, Sfx_Unk1433 hiss :236), case 9 (kill 13/14 slots, :265-272) | config `sharedData_800DEE50_1_s01 = {field_0=0 (disc), field_4=0x96(150), field_A=0x2E1, field_6=Q12(−1.5), field_8=Q12(−1.0), field_C=Q12(−0.4), field_E=0x51, field_1=0x20, origin=(−59.2, 99.5), ...}` (:238-250) then `sharedFunc_800CB7F4_1_s01()` (:252) | **A 150-puff column of fumes** rising from the statue (0.5 m disc radius, −1.5→−1.0 column), dissipating; killed 6 s later | map1_s01.c:238-252, kill :265-272; smoke.c:19-44 | **YES** — sh1_smoke.c ports this config verbatim (header cites map1_s01.c:238-252) | **PARTIAL** — room-level stand-in (sh1_main.c:7158-7160); not step-driven; Sfx_Unk1433 not extracted (LOCKER sfxCalls is empty — the fn is not the driver fn) | smoke start/stop rows for this event + the hiss SFX |
| 19 | **Drain-valve water** (alt-school courtyard — the valve opens the drain spout) | `MapEvent_DrainageValveInteract` (map1_s03.c:575 — map event in the UFO1 file) | case 4 (config :620-698), case 8 (start), case 11 (stop) | `sharedFunc_800CBC98_1_s02()` + `func_800CE0CC(0)/(1)/(2 if rubber ball)` (:740-746); stop `sharedFunc_800CBD58_1_s02()` (:860) | **Water splash-burst + falling droplets** from the broken pipe into the drain (2-3 emitters incl. a 180° directed spout, config :620-643; droplet discs D_800E3A40, :645-698) | map1_s03.c:740-746, stop :860 | **PARTIAL** — the water family is ported (sh1_water.c "waterfall droplets water.c:20-107 logic", :500; map1_s03's drain **vertical stream** is handled, sh1_water.c:738) | **PARTIAL** — replayed as static scene-driver data (`particles/<waterfall>` stream block, sh1_scene.c:1941; driver 22 :1903), not from the cutscene steps (start/stop at cases 8/11 not wired) | water start/stop rows (or accept the scene-driver stream as the stand-in) |
| 20 | **Nowhere clock glass** (map event in the DRIVR file — NOT the DRIVR cutscene itself) | `func_800D8FF8` (map7_s01_2.c:891; registered g_MapEventFuncs[18] map7_s01/header.c:43; the DRIVR driver `func_800DAE00` :1661 has no effect calls) | case 6 (after 5 clock ticks, :934-947) | `sharedFunc_800CCB8C_0_s01(&D_800CC594, &D_800CC5A0, Q12(2.4f), Q12(0.022f), Q12(0.18f), Q12(0.2f), Q12(0.05f), 0)` + Sfx_Unk1658 (:963); GLASS.TIM loaded by the event itself (:905) | **The clock-case glass shatters** in Harry's face (small pane 0.18x0.2 at (−16.67,−1.23,−61.50)), Harry recoils (anim 167, :964) | map7_s01_2.c:962 (consts :893-894) | **YES** — sh1_glass.c:246-251 ports this exact call (kGlassBreakMap7S01) | **PARTIAL** — same room-stand-in model as #1/#2 (MAP7_S01 overlay bind, sh1_main.c:7088-7099; break at tick 243, sh1_glass.c:188); the 5-tick clock wait + SFX not driven | glassBreak row for this event fn; Sfx_Unk1658/1660/1661 extraction |
| 21 | **UFO2-file pre-event clear** | `func_800D6800` (map4_s05.c:218 — map event in the UFO2 file) | case 2 | `func_8005E70C()` (:250) | Clears blood/weather particles before the pier scene | map4_s05.c:250 | n/a (cleanup) | **NO** | low priority; a `particlesClear` row |
| 22 | **END chain entries** (before LAST4 / LAST5) | `func_800E3B6C` (map7_s03_3.c:5533) and `func_800E3D18` (:5594) | case 0 | `func_8005E70C()` (:5546, :5608) | Clears leftover blood/particles as each ending chain phase begins | map7_s03_3.c:5546, 5608 | n/a (cleanup) | **NO** | same as #21 |
| 23 | **LAST3** clear (Incubus swap) | `func_800E514C` case 50 | case 50 | `func_8005E70C()` (:6487) | Blood cleared when LittleIncubus → Incubus | map7_s03_3.c:6487 | n/a (cleanup) | **NO** | rides along with #6 |

### B.2 Files/drivers with NO particle/effect spawn calls (verified clean)
- `map0_s00_2.c` — OPEN driver `MapEvent_CutsceneOpening` (:72, OPEN.DMS :109): no
  effect calls (the only weather call in the file is site #12, a different fn).
- `map2_s01_2.c` — CHRC (`func_800CED88`, CHRC.DMS :220): dialogue/anim only; the
  other `func_800CEB9C/CEC30/CED44/CF798/CF7C4` hits are door/item message events.
- `map3_s02_2.c` (DWSTWY), `map3_s04_2.c` (HSPTL3), `map3_s06_2.c` (HSPTL2),
  `map4_s04_2.c` (HSPTL4/5), `map5_s03_2.c` (GARAGE1), `map7_s00_2.c` (HSPTL6),
  `map7_s02_2.c` (DRIVR-copy `func_800E0CB4` :2747, HALLWAY/HIDDEN1/KITCHEN1/NURSE1/2):
  zero effect calls (grep for all 8005/8006/800C/Particle/TIM-effect patterns).
- `map6_s01_2.c` — SIP driver (`func_800D13D8`, SIP.DMS :250): no effect calls (the
  file's only particle calls belong to UFO4, site #16).
- `map6_s04_2.c` — AMUSE2 (`func_800E3EF4`), AMUSE2B (:3018 area), LOOKAR
  (`func_800E558C`), PARK (`MapEvent_CutsceneCybilDeath` :2293): no direct effect
  calls (their visuals ride on the AMUSE1-site systems already listed).
- `map4_s01_2.c` — AQSH1 (`func_800D1FF0`/`func_800D2408`, AQSH1.DMS :376) and SQSU
  (`func_800D4410`, SQSU.DMS :1164): no effect calls (only the AQRM fire + buffer
  clears :936/:1062).
- `map7_s03_3.c` — LAST12 (`func_800E3F30`/`func_800E4714`), LAST4 (`func_800E62CC`),
  LAST5 (`func_800E70F0`/`func_800E7380`), ENDC (`func_800E8D20`): no direct effect
  calls (the ending rain lives in ENDAA/AB + ENDBA/BB, sites #9/#10).
- `map0_s01_events.c` — CAFE (1) (`MapEvent_CafeCutscene` :140, CAFE.DMS :174): no
  effect calls (the glass belongs to CAFE2).

### B.3 Guard notes for the famous sites
- CAFE2 glass: no guard besides step order; the events set `EventFlag_46/47` around it
  (:653/:674/:727) and `EventFlag_47` also gates the GLASS.TIM boot load
  (env_effects.c:130-135).
- AQRM fire: gated upstream by `!EventFlag_306` for the FIRE.TIM load
  (env_effects.c:153-158); the cutscene sets EventFlag_312 at case 0 (:868) and
  EventFlag_306 at the end (:1071) so the fire never re-arms (`Savegame_EventFlagSet(EventFlag_306)` map4_s01_2.c:1071).
- AMUSE1 blood: guarded by the timer window (6.0, 8.0) only; the parasite spawn
  (case 8, `Chara_Spawn(Chara_Parasite)`, :2525) and its SFX 1624/1625 (:2526-2527)
  ARE extracted (AMUSE1 sfxCalls/spawns in driver_semantics.json) — only the
  liquid/smoke visuals are missing.
- LAST3 blood: guarded by `sysStateStepData[0] > Q12(0.3)` with a random 0-0.1 s
  jitter (:6460-6468).

### B.4 False positives excluded (checked, not effects)
- `map0_s00_2.c:1581/:1624 func_8005C478` — 2D point-to-segment parameterization
  (bodyprog_math_8005BF38.c:174) used by `func_800DCDA8`/`func_800DCF38` for the
  alley fog-wall/floor interpolation. Math helper, no visuals.
- `map6_s00.c:629 func_80055ECC` — light color computation
  (bodyprog/gfx/bodyprog_80055028.c:642) for the lake shimmer in the RSU file. Not a
  particle.
- `map5_s01.c:290 func_8005487C` — item-screen display helper
  (bodyprog/items/item_screens_3.c:3527), inside the fishing-hook item setup
  `func_800CD860` (map5_s01.c:230-296). Not a cutscene effect.
- `map6_s02_2.c:1191/:1209 func_800CED74` — camera helper (first-person boat camera
  control, map6_s02_2.c:38-113). Not a particle.
- `map1_s03.c:25-207 func_800CDCE0/CE0CC/CE164` — these ARE real water-droplet
  particle fns (ParticleType_28), but their driver-side calls are the drain-valve
  rows already covered in site #19 (nothing else in the file calls them).

---

## (C) The port gap analysis

### C.1 The port has NO particle family in the cutscene pipeline
- `tools/driver_semantics.json` (schema SH1X-DRIVERSEMANTICS, 44 dms drivers) has
  families: `animFlags, arrays, audioGates, awaitAnims, boneCams, camSets, camShifts,
  chain, charaClears, charaStates, crossfades, dmsIndexWrites, dmsLoads, dmsReads,
  driverFns, driverSteps, fades, falls, flagWrites, fnGroups, fxFlags, gaps,
  heroRotYs, lensFlares, lightIntensities, loadBranches, lookAtPointAlts,
  machineSets, msgs, newSongs, overlays, rumbles, sfxCalls, sfxPoses, skipGates,
  spawns, spawns2, startStep, stepInc, stepReset, stepSet, texts, timerC6s,
  timerSets, timerSteps, vibPlays, waits` — **there is no particle/glass/fire/blood/
  smoke/ufo/weather family.** (`fxFlags` = the LAST12 `D_800EDA04` Nowhere flag var,
  not env effects.)
- `tools/gen_cutscene_drivers.py` — the generated driver walk structs in
  `src/sh1_dms.c` (`Sh1DmsSemSfx` :853, `Sh1DmsSemRumble` :891, `Sh1DmsSemVibPlay`
  :898, `Sh1DmsSemTimerC6` :964, camShift etc.) have **no particle sem struct** and
  `sh1_dms.c` contains zero calls into any particle module (grep for
  glass/fire/smoke/ufo/blood → only driver names and comments).

### C.2 The particle ports exist but are ROOM-level stand-ins, not cutscene-driven
- **Glass** `src/sh1_glass.c`: verbatim break configs for CAFE2 (:236-244) and the
  Nowhere clock (:246-251); break event ticks 258/243 derived from the driver timer
  chains (:180-189). Enabled from the scene GLB (`glass_init` sh1_main.c:7087;
  `A.glass.enabled` :7097-7100 — MAP0_S01 needs `SH1X.envEffects.effectTexFlag=="Glass"`,
  MAP7_S01 binds on the overlay alone), ticked on the playback clock in the live loop
  (`glass_sync_live` sh1_preview.c:394-398) and rendered via `A.R.glass`
  (sh1_main.c:7364, :7406-7437, :7675-7712). **Nobody calls it from a driver step** —
  the break fires at the fixed derived tick whenever the room is loaded, and the
  dump path (`dump_cs_tick`, sh1_main.c:436-503) does not tick it at all.
- **Fire** `src/sh1_fire.c`: kFireCfgMap4S01 (:174-178) is the verbatim AQRM config,
  but the module boots sustained mode `field_1=0` from t=0 by its own documentation
  ("the PoC has no cutscene scripting", :63-72; `g_fireBootMode=0` :542-548). Enable:
  sh1_main.c:7058-7061 (needs `effectTexFlag` Fire + overlay MAP4_S01 in the GLB —
  data-dependent, UNVERIFIED whether the corpus GLB carries it); tick:
  sh1_preview.c:386-390. The fire ROAR sfx rows ARE replayed (AQRM sfxCalls
  Sfx_Unk1540 cites map4_s01_2.c:863/:942), so the port can play a fire sound over a
  room-stand-in fire but never the burst→burnout sequence.
- **Smoke** `src/sh1_smoke.c`: both configs (MAP1_S01 hand-statue fumes, MAP6_S04
  parasite smoke) ported verbatim (header :19-44); enable sh1_main.c:7158-7160, tick
  sh1_preview.c:405-409. The MAP6_S04 bone-following emitter is documented
  **UNREACHABLE** (sh1_smoke.c:156) — a `--smoke-at` fixed-position stand-in.
- **UFO** `src/sh1_ufo.c`: all five cutscenes' spawn sites documented in the header
  with decomp cites (map1_s03.c:1523-1539, map4_s05.c:411-426, map5_s01.c:880-1015,
  map6_s01_2.c:775-825, map6_s02_2.c:471-598); emitter tables :314-377 (binary-only
  arrays are documented (0,0,0) stand-ins, :313). The module "models the POST-event
  room … fires the overlay's per-frame [spawn] every tick" (:176-182). Enable:
  sh1_main.c:7225-7229; tick: sh1_preview.c:422-426. Sfx_Unk1467 replayed (semantics).
- **Weather/rain** `src/sh1_rain.c`/`sh1_snow.c` + `particle_environment_set`
  (sh1_rain.c:903, boot calls sh1_main.c:6841-6961): the ENDAB/ENDBB/RSU
  `Particle_EnvironmentSet`+`WeatherParticle_SystemUpdate` sequences have no driver
  hook; the RSU recipe exists only as the K_W debug key (sh1_main.c:1518-1568).
- **Blood** — **nothing**: no module implements `func_8005F6B0` (splash) or
  `func_800625F4` (pool); grep over PoC src returns 0 hits for both addresses. The
  textures are already extracted (input/BLOOD.TIM → acid_tim_data.h; the pool sheet
  bld_ripple_data.h, sh1_platform.c:142-145), so the asset side is ready.
- **Water** `src/sh1_water.c`: the map1_s02 waterfall + map1_s03 drain vertical
  stream replay as static scene-driver data (sh1_scene.c:1903/:1941,
  "the particles/<waterfall> stream block"); the drain-valve burst start/stop
  (map1_s03.c:740/:860) are not step-driven.

### C.3 Missing SFX riding on the same sites (audio carries the scene even when VFX is absent)
- The glass-crash SFX `Sfx_Unk1373/1374/1375` (map0_s01_events.c:689/:702-703) are
  **not extracted anywhere** in driver_semantics.json (grep `1373` over the whole
  file → 0 matches). Root cause: gen_driver_semantics.py's `sfxPos` regex
  (tools/gen_driver_semantics.py:334-335) only matches
  `Sfx_WithFlagsPlay(id, &Q12_VECTOR3(...))` — inline literals — while the glass SFX
  pass named consts (`&D_800CCA34`, `&D_800CCA58`). CAFE2's `sfxCalls` list contains
  only the two case-0 radio loops. So the port's CAFE2 replay currently has NEITHER
  the glass NOR its sound.
- Same regex gap affects the smoke hiss (Sfx_Unk1433, `&Q12_VECTOR3` inline but in a
  non-driver fn, map1_s01.c:236) and the Nowhere clock SFX (Sfx_Unk1658/1660/1661,
  map7_s01_2.c:907/:936/:963 — named consts).
- Extracted and replayed correctly: fire roar (AQRM Sfx_Unk1540), UFO hum
  (Sfx_Unk1467, all five UFO drivers), AMUSE1 parasite squeals (1624/1625), ending
  rumble SFX (1688-1690).

### C.4 Bottom line for the reported bug
"Missing blood, glass and fire": **blood = fully missing (no module at all)**;
**glass = ported but only as a room stand-in keyed to a fixed tick (works only if
the room GLB binds it, and the crash SFX is missing)**; **fire = ported with the
right config but boots as an always-on room fire, never the cutscene burst**. The
cutscene runtime (`sh1_dms.c`) has no mechanism to fire any of them.

---

## (D) Recommended fix order

1. **Add a particle/fx semantic family to the extractor** (`tools/gen_driver_semantics.py`
   + `tools/gen_cutscene_drivers.py`): one row per call site — {fn, step, kind
   (glassBreak/fireStart/fireKill/smokeStart/smokeStop/ufoSpawn/waterStart/waterStop/
   envSet/weatherUpdate/particlesClear/bloodSplash/bloodPool), args (verbatim Q12),
   guard}. All sites are enumerable from (B.1). While there, fix the `sfxPos` regex to
   accept named VECTOR3 consts (C.3) so the glass/smoke/clock SFX ride along.
2. **Port `func_8005F6B0` + `func_8005F55C` (blood splash) and `func_800625F4` +
   `func_80062708` (blood pool)** as a new `sh1_blood.c` family (textures already in
   the tree). Wire AMUSE1 step 2 (timer 6-8, right-hand bone), LAST3 step 49
   (interval + NPC0 pos) + step 50 clear, HP1F03 step 0 (x3 pools), POOL1 steps 21/45
   + step 46 clear. This alone fixes the literal "missing blood".
3. **Drive the existing glass module from the walk**: a `Sh1DmsSemGlass` row firing
   `glass_break` at CAFE2 steps 15/17 (replacing the fixed-tick heuristic), and the
   map7_s01 clock event at its case 6. Keep the room bind as the enable.
4. **Drive the fire mode sequence for AQRM**: at step 0 set `field_1=3` +
   `fire_emitter_start` (the module already ports the whole mode machine,
   sh1_fire.c:69-72); at step 9 and end, zero the slots (the case-9/:936 and
   end/:1062 clears).
5. **Smoke step rows**: MAP1_S01 event case 6 start / case 9 kill; AMUSE1 cases
   6/7/8/9/10/default (start/follow/shrink/stop), feeding the NPC bone position to
   the emitter (the chara tick already computes bone coords).
6. **Environment/weather rows**: ENDAA/AB step 31, ENDBA/BB step 8, RSU steps
   0/10/default, OPEN-file CherylSpotted step 1 — call the already-ported
   `particle_environment_set` + `sh_particle_weather_target_set` (the K_W recipe,
   sh1_main.c:1518-1538, is the exact code to lift).
7. **UFO spawn rows** at steps 6-9 of UFO1-5 (all five sites already documented in
   sh1_ufo.c's header; optionally port the per-step emitter motion — UFO3's dodge
   table, UFO4's scatter, UFO5's tail skips).
8. **Water start/stop rows** for the drain-valve event (map1_s03.c:740/:860) — or
   accept the existing scene-driver waterfall as the stand-in and document it.
9. Low priority: `particlesClear` rows (`func_8005E70C` sites #21/#22) so state
   doesn't bleed between chain phases once blood/smoke exist.

Verification hooks for each fix: the decomp cites in column 6 are the ground truth;
the port modules' own headers (sh1_glass.c:180-187, sh1_fire.c:63-76,
sh1_smoke.c:19-44, sh1_ufo.c:10-66) already document the exact engine laws they
emulate, so the remaining work is purely the *event wiring*, not the effect math.
