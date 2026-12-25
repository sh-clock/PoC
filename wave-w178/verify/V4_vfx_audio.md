# W178 / V4 — VERIFICATION: C4 VFX (F1/F2/F3) + C3 AUDIO (F1/F3/F4)

Verifier: V4 (zero-trust re-read of both sides at the cited lines, full context). RESEARCH ONLY — nothing
modified. Decompile = `/home/z/my-project/repos/silent-hill-decomp` (LAW); port = `/home/z/my-project/repos/PoC`.
Verdict scale: CONFIRMED / REFUTED / NEEDS-AMENDMENT (with the amended facts).

---

## 1. C4-F1 — the missing blood system + two unextracted triggers → **CONFIRMED** (2 line-range amendments)

### Verdict
The blood family is absent from the port and BOTH cutscene triggers are unextracted. All load-bearing claims
verified against the decomp; two citation refinements (below) do not change the finding.

### Verified decomp law (verbatim + cites)
* **The spawn fn is `func_8005F6B0`, `env_effects.c:782-1089`** (the C4 doc's "782-984" range stops
  mid-function — the ground-splat half runs :958-1088). Form switch `arg2` (:808-870):
  * `case 8` (:859-863): `var_s5 = 3` droplets, `count = 0`, `unkCount = 16` → **LAST3's form**.
  * `case 9` (:865-869): `var_s5 = 1`, `count = 0`, `unkCount = 16`, plus the exact-position form
    (:911-922: no ±255..256 jitter) and `field_C.s_1.field_3 = 33` (:947-950) → **AMUSE1's form**.
* **Splat anchor `D_800C42E8[24]`** (:877-904): reserved only when `arg2 != 8` — i.e. **AMUSE1 (arg2=9)
  reserves one; LAST3 (arg2=8) does NOT** (LAST3 = droplets only, no ground splats). Anchor tracks the source
  chara at ≤ Q12(1.25)/s per axis (:515-547, the per-frame advance); droplet positions ride the anchor deltas
  (`func_80060044` :1137-1142).
* **Draw dispatch** (:559-577): `field_A==1` → `func_80060044` (droplet), `3/4` → `func_80062708` (ground
  splat). Droplet law (`func_80060044` :1091-1355): lifetime 5233 age ticks (:1122-1135), age advances 2× when
  `field_3==33` (:1112-1115) → **AMUSE1 droplets live ≈0.64 s, LAST3's ≈1.28 s** (Q12 dt, 30 Hz); size =
  `((unkCount*3)+spin)/SZ` (:1163-1165); POLY_FT4 + `setSemiTrans` (:1290); tpage attr byte 0x4B (USA; 0x2B
  green) with rotating 4-corner tex windows (:1300-1303); clut = `(colorType << 6) | 0x13` (:1326-1328);
  darkness tint via `func_80055A90` (:1305-1346). Color map `func_8005F55C` (:678-712): arg3 15 → 0 (red).
* **Trigger 1 — AMUSE1** (map6_s04/map6_s04_2.c): `func_800E73B4` :3878-3905 — gate
  `if (arg0 > Q12(6.0f) && arg0 < Q12(8.0f))` (:3885), position = GTE transform of offset `{10,-17,30}`
  through `g_SysWork.playerBoneCoords[HarryBone_RightHand]` (:3881, :3887-3897), call
  `func_8005F6B0(&NPC_CHARA(0), &sp48, 9, 15)` (USA :3900; `1` pre-USA :3902). Called per frame from case 2
  (:2491-2494) whose timer runs 0→24 at rate Q12(10.0) → the (6,8) window = 0.2 s ≈ 6 droplets at 30 Hz.
* **Trigger 2 — LAST3** (map7_s03/map7_s03_3.c:6454-6472, case 49): timer 418→498 rate 10 (:6455); burst law
  `stepData += dt; if (> Q12(0.3)) { spawn; -= Q12(0.2) - rnd[0,0.1) }` (:6457-6468) → every ~0.2-0.3 s;
  `pos = NPC_CHARA(0).position + (0.2, -0.9, 0.2)` (:6463-6465); `func_8005F6B0(g_SysWork.npcs, &pos, 8, 1)`
  (:6470). (The doc's "80 s birth window" is the timer-domain span 80 units = 8 real seconds at rate 10 —
  amendment, not material.)
* Combat caller `combat.c:1523` confirmed as the same system (out of cutscene scope).

### Verified port state
* `rg ParticleType_1|8005F6B0|800E73B4|blood` over `PoC/src`: only the acid family's BLOOD.TIM sheet
  (`acid_tim_data.h`, a different system) and the `BloodyLisa/BloodyIncubator` chara names. **No blood
  module.** ✔
* `driver_semantics.json`: AMUSE1 `fxFlags = 0`, no fx/blood rows; LAST3 `fxFlags = 0`; LAST3 `spawns2` kinds
  are `modelLoad/slotSpawn/slotDespawn` only. `fxFlags` rows exist ONLY for LAST12 (3 rows, `D_800EDA04`). ✔
* No walk consumer: `sh1_dms.c`'s `sem_*_fire` surface (dmsload/spawn2/dmsidx/machine/cam/chain/sfxpos/
  lensflare/lightint/envpair/lnHooks…) has no fx/blood dispatch. ✔

### Amendments (non-material)
1. Spawn fn spans **:782-1089** (not 782-984).
2. **LAST3 has NO ground splats/splat anchor** (arg2==8 skips the D_800C42E8 reserve); only AMUSE1 anchors.

### Minimal faithful fix spec
* **Module** — new `src/sh1_blood.c` in the fire/smoke family pattern: droplet slots (pos/size unkCount/
  colorType/spin/age/anchorIdx) + `D_800C42E8[24]` anchor-follow law + the two age rates (33→2×) + lifetime
  5233; render as semi-trans POLY_FT4 quads through the existing fx pass (fire's `fire_blit_quad` route).
  One open data question: the droplet sheet's VRAM residency (tpage attr 0x4B / clut `type<<6|0x13`) — pin
  with a VRAM dump/hardware capture before choosing the sheet (BLD.TIM is NOT it).
* **Extractor** — two `CALL_PATTERNS`: `func_800E73B4\(\s*g_Cutscene_Timer\s*\)` (AMUSE1 case 2) and
  `func_8005F6B0\(\s*([^;]+?)\);` gated to driver fns (LAST3 case 49; combat.c excluded) → a `csFx` row kind
  `{kind:"blood", form:9|8, step, cite}`; compile via `gen_cutscene_drivers.py` into `k_semC*` rows.
* **Walk consumer** — `sem_blood_fire` in `sh1_dms.c` `sem_enter_step`: form 9 = per-tick while the walk's
  timer ∈ (6,8) in AMUSE1 step 2, droplet at the DMS actor's right-hand bone + GTE offset (10,-17,30),
  colorType 15; form 8 = the accumulator law (fire every 0.2-0.3 s during LAST3 case 49 at
  NPC0+(0.2,-0.9,0.2), 3 jittered droplets, no anchor).
* **Test** — (a) unit: tick the module 30 Hz across timer 6→8: ≥5 droplets spawn, 0 after 8; lifetime/kill at
  age 5233; (b) E2E: `--cutscene AMUSE1` render at the walk time where `timerQ12 ≈ Q12(7)` shows red droplets
  at Harry's right hand (non-zero diff vs the module-off baseline); `--cutscene LAST3` during case 49 shows
  the droplet cloud at the Incubator.

---

## 2. C4-F3 — AQRM fire lit at case 0 / killed at case 9, unextracted → **CONFIRMED**

### Verified decomp law
* **Lit — `map4_s01/map4_s01_2.c:828-847`** (func_800D3420 case 0): the config block written field-by-field —
  `field_1 = 3` (mode 3), `flags = (1<<4)|(1<<0)`, `field_C = 0xFA` (250), `field_12/14 = -0x2333/-0x1333`,
  `field_1C = 0x400`, `field_E = -0x800`, `field_3/4/5 = 0x40/0x80/0xFF`, `field_8 = 0x80`,
  `field_20/24 = 0xB04B0/0x132CE` (= Q12(176.29, 19.17 — the doc's 19.14 is a rounding slip)),
  `field_6 = 0x14`, `field_A = 0x1000`, `field_2 = 8` — then `sharedFunc_800CAAD0_1_s05()` (:847). Plus the
  light at the origin + `lightIntensity = Q12(2.5)` (:849-858), `WorldEnv_TransitionStart(11,11,…)` (:854),
  `SD_Call(Sfx_Unk1540)` (:863). **This is the ONLY `sharedFunc_800CAAD0_1_s05` call in map4_s01** (grep:
  1 hit) — the engine's room has **no fire at all outside the cutscene window**.
* **Mode law** (`env_effects.c:428-473`): mode 0 = re-spawn every dormant slot (:430-438, sustain); mode 1 =
  ramp field_10→Q12(1.0) (:440-443); mode 2 = kill all (:445-458); **mode 3 = ramp field_10→0 AND re-spawn
  dormant slots gated `Rng(0,4095) > field_10 && Rng(0,15) != 0`** (:460-473) — the visible "burns down" law.
  No later `field_1` writes in the driver (verified by grep) — mode 3 runs the whole scene.
* **Killed — case 9, :933-953**: `for (i = ARRAY_SIZE(g_Particle_Buffer)-1; i >= 0; i--)
  g_Particle_Buffer[i].field_A = 0;` (all 450 slots) + `D_800D5AF9 = false; Sd_SfxStop(Sfx_Unk1540);
  g_Cutscene_Timer3 = Q12(140.0f); WorldEnv_PresetsSet(7, 4)` + the light restore (intensity 1.0, position
  (178.8, 0, 62.8), rot 30/-90) (:941-950).

### Verified port state
* `sh1_fire.c:174-178` — `kFireCfgMap4S01` = the case-0 block **verbatim** (mode 3 in the table). BUT
  `fire_reset` (:544-553) overwrites `cfg.field_1 = g_fireBootMode` with `g_fireBootMode = 0` (:542) —
  **every room boots sustained mode 0**, per the module's own header (:63-72: "all three rooms boot the
  engine's OWN sustained mode field_1 == 0 … a later cutscene port can drive the field_1 = 3 → 1 sequence").
* The mode state machine is ported whole (`fire_frame_begin` :334-363 = env_effects.c:428-473 1:1) and the
  family renders during cutscene playback (ER0401 → overlay MAP4_S01; `sh1_preview.c:386-390`,
  `sh1_main.c:7363`). No kill path exists (no caller).
* `driver_semantics.json` AQRM: no fire rows (no pattern for `sharedFunc_800CAAD0_1_s05` or the buffer-kill
  loop — the `CALL_PATTERNS` list verified). The audio side IS extracted (1540@0, 1540stop@9 sfxCalls rows).

### Minimal faithful fix spec
* **Extractor**: a `csFx` fire family — `fxFireStart` (`sharedFunc_800CAAD0_1_s05\(\s*\);` + the preceding
  config block identity) and `fxFireKill` (the `g_Particle_Buffer[i].field_A = 0` loop) → rows
  `{kind:"fireStart", cfg:"Map4S01", mode:3, step:0}` / `{kind:"fireKill", step:9}`.
* **Walk consumer**: `sem_fire_start`/`sem_fire_kill` in `sh1_dms.c`; module API in `sh1_fire.c`:
  `sh1_fire_cutscene_start(mode=3)` (apply the config + emitter start — the machine already supports mode 3)
  and `sh1_fire_kill()` (all slots → 0). The 1540 SFX stop rides the existing sfxCalls row.
* **Standing-fire suppression**: while AQRM is armed, don't boot the room-mode standing fire (glass
  precedent — the module's own event-tick law); pre-cutscene and post-cutscene room = no fire (engine law).
* **Test**: unit — arm AQRM: fire off at t=0 pre-step-0; at step 0 mode==3 and `field_10` ramps down; at
  step 9 all particles dead within one tick. E2E — `--cutscene AQRM` render at case 0 (burning fireplace at
  (176.29, 19.17), light 2.5) vs case 9 (no fire prims, env 7/4, light 1.0): the diff shows the fire vanish;
  a mid-scene capture shows the mode-3 burn-down (fewer/smaller flames than t=0).

---

## 3. C4-F2 — AMUSE1 parasite smoke rows absent; standing stand-in emitter → **CONFIRMED** (1 anchor amendment)

### Verified decomp law
Driver rows (map6_s04_2.c, func_800E3244): `func_800E7944(0)` case 6 (:2515), `(2)` case 7 (:2521), `(1)`
case 8 (:2528), `(2)` case 9 (:2534), `(3)` case 10 (:2543), `(3)` on the default/skip path (:2657).
`func_800E7944` (:3981-4066):
* **Bone-follow block** (:3996-4028, runs for arg0 != 3): `D_800EBB7C != 0` → anchor
  `npcBoneCoordBuffer[0x1F]` + offset (0, -14, 20); else → `npcBoneCoordBuffer[1]` + offset (0, -41, -21);
  writes the smoke config's `field_14/18` (x/z) + `field_8` (y) + `field_6 = field_8 - Q12(0.2)` and drops
  live type-14 puffs by the y-delta (:4015-4028).
* **Stage 0** (:4032-4045): the config (`field_0=1, field_2=0, field_4=0x1C` (28 puffs), `field_A=0x266,
  field_1=0x1C, field_C=-0x199, field_E=0x51, field_1C=0x8000, field_12=-0x80`) + `sharedFunc_800CB7F4_1_s01()`
  — which itself sets `D_800C4414 |= 1<<1` (smoke.c:43) — + `D_800EBB7C = 0`.
* **Stage 1** (:4047-4053): `field_A=0x11E, field_1=0x10, field_12=0` + `D_800EBB7C = 1` (the shrink +
  retarget to the emerged parasite's bone).
* **Stage 3** (:4054-4065): `D_800C4414 &= ~(1<<1)` + every type 13/14 slot → 0.
* **Amendment (anchor detail)**: at case 6/7 the anchor is **bone[1] = NPC slot-0's bone 1** (the Cybil body
  — NPC slot 1 = the parasite, pre-loaded at case 0 `Chara_Load(1, Chara_Parasite,
  &npcBoneCoordBuffer[30], …)` :2475, activated by case 8's `Chara_Spawn(Chara_Parasite, 0, Q12(20),
  Q12(100), 0, 3)` :2525). The doc's "anchored at npcBoneCoordBuffer[0x1F]" is true only AFTER case 8's
  stage-1 write; the case-6 spawn anchors at bone[1] with offset (0,-41,-21).
* **Room-mode law**: `D_800C4414` bit 1 is set ONLY by the emitter start at case 6 and cleared at case
  10/skip (:4044/:4056 are the only map6_s04 sites) — **the engine's MAP6_S04 has NO smoke outside the
  cutscene** (the port's APU-room standing column is off-engine in room mode too — supports suppressing it
  under cutscene arming).

### Verified port state
* `sh1_smoke.c:453-455` — `kSmokeCfgMap6S04` = the stage-0 config verbatim; `smoke_reset` (:457-488) boots
  stage 0 with `field_14/18/8` = the **MAP1_S01 origin stand-in** (-59.2, 99.5) (:472-477, "the NPC bone the
  PoC does not animate") and `smoke_start` from frame 0 (:485-487). `smoke_stage(1/3)` is
  `__attribute__((unused))` (:498-517, "The PoC boots stage 0 only — the cutscene is not scripted"). ✔
* The family ticks during cutscene playback (`sh1_preview.c:405-409`), enabled by the room's overlay
  (`sh1_scene.c:1273+` smokeOverlay). `driver_semantics.json` AMUSE1: no smoke rows. ✔

### Minimal faithful fix spec
* **Extractor**: `csSmokeStage` pattern `func_800E7944\(\s*([0-3])\s*\)` → rows `{kind:"smokeStage",
  stage:0|1|2|3, step}` (6 sites).
* **Walk consumer**: `sem_smoke_stage` → `sh1_smoke.c` public `sh1_smoke_cutscene_stage(stage)` —
  un-suppress `smoke_stage(1/3)`, add stage 0 (re-anchor + start) and stage 2 (anchor refresh); the anchor's
  port stand-in = the DMS actor bone if available, else the driver's known body position (the case-8 spawn
  point (20, 100) for stage ≥1).
* **Standing suppression**: when AMUSE1 is armed, don't boot the room-mode column at t=0; the case-6 row
  starts it (engine law: no pre-cutscene smoke).
* **Test**: `--cutscene AMUSE1`: smoke absent pre-case-6, present during cases 6-10 at the anchor, cleared
  after case 10 and on the skip path. E2E render diff at case 7 (smoke column visible near the body) vs
  case 11 (gone).

---

## 4. C3-F1 — HSPTL2's Sd_AmbienceControl step gates are data-only → **CONFIRMED**

### Verified decomp law
* `map3_s06/map3_s06_2.c:214-218` (case 7): `if (Sd_AmbienceControl() == 0) { SysWork_StateStepIncrement(0); }`;
  `:353-361` (case 32): the same gate with `else break;` before falling into default (the END).
* `Sd_AmbienceControl` (`song_control.c:145-188`): returns NO_VALUE while
  `Sd_AudioStreamingCheck() != AudioStreamingState_None || Fs_QueueGetLength() > 0` (:147-151) — then the
  ambience-switch machine (:154-185: `SD_Call(17)` all-SFX stop + `Sd_AmbienceSet` only when the room's
  ambience actually differs). At HSPTL2 the room ambience is already active, so the gate in practice = **hold
  the step until the current XA voiceline finishes** (+FS queue idle).
* The msg sequence (rows verified): msg 16 @ case 6 → gate @ 7 → msg 17 @ case 9; msg 33 (last) @ case 28 →
  gate @ 32 → default/END.

### Verified port state
* `driver_semantics.json` HSPTL2: `audioGates: []` (only AMUSE2/ENDAA/LAST12/LAST3/NURSE2 carry audioGates
  rows) — the two AMB gates produce NO rows; the stepInc rows 7/32 carry `guard:
  "if (Sd_AmbienceControl() == 0) {"` as **text only**. ✔
* `sh1_dms.c` (~:7326): stepInc is gated only by `sem_agate_at(p, step)` (the
  Sd_AudioStreamingCheck/audioGates class); `Sd_AmbienceControl` appears nowhere in `PoC/src`. ✔
* Consequence (as claimed): the walk advances step 7 immediately while msg-16's XA still streams; msg-17's
  line pre-stops it (one-stream XA exclusivity), and the step-32 fall-to-END cuts msg-33's line (sem_end's
  implicit SD_Call(19)).

### Minimal faithful fix spec
* **Extractor**: an `ambGate` pattern (`Sd_AmbienceControl\(\)\s*==\s*0` on the stepInc guard) → a new
  `ambGates` row list `{step}` for HSPTL2 7/32 (or extend the existing audioGate row kind with a `class`
  field).
* **Walk consumer**: in the stepInc gate, hold the increment while the row's class is `amb` AND the port's
  dialogue XA is still streaming (the same predicate `sem_agate_at` uses — the port's XA stream state).
  The engine's FS-queue term is a no-op in the port; the ambience-switch quiesce needs no model (the room
  ambience never differs mid-HSPTL2).
* **Test**: unit — drive the walk with a mocked XA clock: step 7 does not advance until the msg-16 line's
  `audioLength+32` elapses; integration — `--cutscene HSPTL2` log shows the step-7 dwell ≈ the line length,
  and msg-17 fires after msg-16's clock completes.

---

## 5. C3-F3 — bed-lane loops can't be stopped by walk stop-rows → **NEEDS-AMENDMENT**
(mechanism CONFIRMED; the named symptom is REFUTED — the stops ARE modeled via the bed rows' `stopAt`)

### Verified mechanism (the claim's first half — TRUE)
* `cs_fire_row` (`sh1_audio.c:3048-3057`) fires bed voices with **no `sfx_bind_record`**. ✔
* `sh1_audio_sfx_stop` (`sh1_audio.c:2643-2666`) iterates `g_sfxBind` ONLY. ✔
* The walk's sfxStop rows exist (AMUSE1 sfxCalls: 1624@13, 1625/1624@def — verified in the JSON) and are
  **dead for bed-lane voices** (no walk voice exists for those ids). ✔

### The amendment (the claim's second half — the stops are NOT missing)
* The bed lane has its own stop path: rows carry `stopAt` (parsed at `sh1_audio.c:4795`), and
  `sh1_audio_cutscene_tick` (:5330-5350) key-offs a row's voices when `t >= stopAt` ("the row's stopAt is
  the driver's own Sd_SfxStop … the Release law").
* Verified values: **AMUSE1 1624 stopAt=202.0** (= the engine's case-13 `timer >= Q12(202)` law,
  map6_s04_2.c:2559-2568); **AMUSE2 1635/1636 stopAt=357.0** (= case 31, :2945-2946, after case-30's
  311→357 window); **AMUSE2B 1636 stopAt=145.0** (= step 63). The tick's `t` is the engine timer domain
  (`timerQ12/4096`, sh1_main.c:481 + sh1_playback_selfview.c:566) — the exact engine law.
* Default-clause stops land at END (`sh1_cutscene_audio_end` → `cutscene_audio_room_restore` → disarm →
  bed_stop, sh1_main.c:279-304) — which IS the engine's behavior for 1625 (stopped at the default clause).
* **Therefore "AMUSE1's parasite pair loops ~20 s past the engine's case-13 stop" is REFUTED**: 1624 stops
  at timer 202, 1625 at END — both match the engine. No audible fix is required.

### Residual fix (data hygiene only — pick one)
(a) Add `sfx_bind_record` in `cs_fire_row` so the walk's sfxStop rows become authoritative (stopAt kept as
the timeline fallback; key-off is idempotent); or (b) suppress/annotate the dead walk sfxStop rows whose
sfxId is bed-covered (extend the W134-A9 suppression to STOP rows). **Test** (either way): `--cutscene
AMUSE1` at timer 205 → 1624 silent, 1625 looping; at END both silent; the walk log shows no dead-stop rows.

---

## 6. C3-F4 — mid-cutscene room ambience dropped → **CONFIRMED** (1 classification amendment)

### Verified decomp law
* **The engine keeps the room's systems running during cutscenes** (`game_sys_states.c`): the sys-state fn
  runs (:110-130), and — regardless of state — `if (!paused && updateWorldObjects) g_MapOverlayHdr.updateWorldObjects();`
  (:135-140) and `Bgm_Update(false)` (:143). **No driver stops the BGM**; the XA-voiceline duck lowers
  `volumeBgm` to 24 while lines play (sd_call.c:861-866).
* **Carousel pair** (AMUSE1/LOOKAR's room): `Map_WorldObjectsUpdate` (map6_s04_2.c:3454, bound via
  header.c:61) chunk-default case :3515-3523 — `SD_Call(Sfx_Unk1616); SD_Call(Sfx_Unk1615);` once
  (`D_800ED840 == 0` latch) then per-frame positional updates (`func_800E75B8(1616, &D_800CC7C0, …)` +
  `Sfx_WithFalloffAndPitchPlay(1615, &D_800CC7CC, …)`). It keeps firing during the cutscene via the
  :135-140 law. ✔
* **Heartbeat pair 1495/1503**: `map7_s02_2.c:1746-1748` — **amendment**: these sit in `func_800DDEC8`
  (:1699), which is **map event 18's cutscene driver** (header.c:47 / map_events.c:220
  `.eventParam = 18`), NOT a WorldObjectsUpdate (that's `Map_WorldObjectsUpdate` at :3503) and not HIDDEN1
  (func_800DE1FC). The substantive law stands: the hidden-room scene's own case-9 fires the pair per frame
  positionally with a volume ramp — and the port carries **no bed row** for 1495/1503, only the note
  "The hidden-room heartbeat loops Sfx_Unk1495/1503 continue" (cutscene_audio_table.json:1665).
* The room's ambient bed (the ambienceIdx VAB loops) is never stopped at cutscene start — only an ambience
  CHANGE issues `SD_Call(17)` (song_control.c:170-175), which HSPTL2's gate never triggers mid-scene.

### Verified port state
* `sh1_audio_cutscene_arm` stops the room program at arm: `sh1_audio_bed_stop(); sh1_bgm_stop();
  cs_pool_reset();` (`sh1_audio.c:4753-4756`). ✔
* Restore happens only at END/disarm: `cutscene_audio_room_restore` (`sh1_main.c:279-293`, re-parses the
  room GLB, `sh1_audio_bed_start` + `sh1_bgm_start`). ✔
* The cutscene's own bed rows do NOT include the room ambience: AMUSE1's bed = 1625/1624 only; the carousel
  1616/1615 ride the ROOM program (audio_bed_table.json's APU rows with the engine's guards), which the arm
  stops; the heartbeat has no row at all. The XA duck law exists (`sh1_bgm_xa_duck`) but has nothing to duck
  — the arm-time `sh1_bgm_stop` silences the track the engine would keep playing (ducked) under the lines.
  **The owner's "missing background music" symptom is consistent with this for every cutscene without a
  driver BGM row (AMUSE1 among them).** ✔

### Minimal faithful fix spec
* **Design**: revert the arm-time stop for the SAME-ROOM case — the engine's law is "the cutscene plays IN
  the room": (1) at arm, keep the room's bed rows sounding (skip `sh1_audio_bed_stop`); (2) keep the BGM
  alive (skip `sh1_bgm_stop`) and let the existing XA duck ride it; (3) keep the W108 cross-program stop for
  the arm-refusal/different-room path only (the regression that motivated the stop); (4) cutscene bed rows
  keep firing additively (no id overlap with the room bed — W123-safe).
* **Test**: `--cutscene AMUSE1` at t=5 (before the first XA line): the ambienceIdx-35 bed + carousel
  1616/1615 + Track39 BGM audible; during an XA line the BGM ducks 40→24 and restores at Cleanup (the
  duck's own test); at END no double-restore. Plus a regression pass for the W108 "two related audio
  tracks" case (arm refusal across rooms still stops the old program).

---

## 7. EFFORT RANKING (smallest high-quality fix first)

1. **C3-F1 (HSPTL2 amb gates)** — 2 rows + one gate class reusing the existing XA-streaming hold; smallest,
   verbatim law, immediately audible (voicelines stop being cut).
2. **C4-F3 (AQRM fire lit/kill)** — the module, config, mode machine and the 1540 SFX stop already exist;
   needs 2 row kinds + 2 consumer calls + standing-fire suppression under arming.
3. **C4-F2 (smoke stages)** — the stage API half-exists (`smoke_stage`); needs the anchor stand-in decision
   + rows/consumer.
4. **C3-F4 (room ambience)** — an arm-path design reversal with one regression risk (W108's cross-program
   bleed); the largest owner-symptom payoff ("missing background music").
5. **C4-F1 (blood)** — a new engine module + extractor rows + consumer + one data question (the droplet
   sheet residency); the largest but the owner's headline symptom.

(C3-F3 needs no audible fix — stopAt already models the stops; data hygiene only.)

## 8. NOT RE-VERIFIED (out of V4's scope, taken from the C3/C4 docs on trust)
The AQRM GLB fireTex emission caveat (glbs_extras_refresh.py), the W164 bed-twin timing derivations
(`at`-time arithmetic), the C4 F4-F9 findings (glass/UFO/god-FX/weather/lightning/fxFlags), and the
radio fixed-voice law (C3-F2 — not in V4's assignment).
