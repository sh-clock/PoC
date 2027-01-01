# CUTSCENE SYSTEM — Full Engine Map & Implementation Plan

Status: REPLACES the W80-era CUTSCENE_LOADER_DESIGN.md (2026-12-21, W134).
Ground truth: the 6-agent full mapping fleet (W134) — every claim below is
backed by verbatim decomp cites in `docs/cutscene_map/`:

- `A1_driver_states.md` — the driver state-machine layer (the 44-DMS/52-fn
  census, every event primitive verbatim, the advance gates, the END law)
- `A2_dms_data.md` — the DMS binary format + the getters' interpolation/
  past-last-row/Ending-extrapolation laws + the 44-file census
- `A3_anm_chara.md` — the ANM skeletal system, the 108-file inventory +
  load sites, the unified kf addressing (the 676 derivation), SetState,
  the 5 default-animation root causes (RC-1..RC-5)
- `A4_audio_stack.md` — the SND/KDT/VAB/XA/BGM/SFX/ambience stack, the
  formats, the load law, the crash root-cause candidates
- `A5_camera.md` — the per-tick cutscene camera pipeline, the warp/shot-cut
  law, the border 224→377 zoom law, the 9 divergence classes
- `A6_presentation_fx.md` — the message/fade/control laws + the LAST5
  ending storyboard (46 elements) + the missing list (19 M)

A cutscene is NOT a DMS file. It is a seven-layer engine composition:

```
[1] MASTER DISPATCH   per-map outer state machine on savegame/event flags
    (the finale: D_800F4805 branches ENDAA/ENDBA/ENDAB/ENDBB by flag)
[2] DRIVER           the sysStateSteps switch fn (52 instantiations over 44
                     DMS): loads files, fires SetState/msgs/fades/sfx/waits,
                     advances the cutscene timer at per-step rates, ENDS
[3] DMS DATA         the camera track + actor blocking (keyframed, Q7.8)
[4] ANM DATA         the skeletal keyframes (base ANM + the FS_BUFFER_4 map
                     block + weapon block + per-chara variant/finale files)
[5] AUDIO            XA voicelines (message-page-gated), SFX (VAB tones),
                     BGM (KDT sequences), ambience (per-room VAB tasks)
[6] CAMERA           the per-tick warp path + the border zoom + scripted
                     cameras
[7] PRESENTATION     messages/subtitles, fades (black/white/letterbox),
                     control freeze/restore, FX (lightning/static/weather)
```

The port (`--cutscene NAME`) currently models [2] (the semantics walk,
W122-W133) + parts of [3][4][5][7]. The gap list is §5; the honest
NOT-PORTED list is §6; the plan is §7.

---

## 1. THE DRIVER LAYER (A1)

The engine laws (verbatim in A1 §1-§2):

- **Step advance**: `SysWork_StateStep*` (game.h) — a step runs its whole
  case body in ONE tick; gates (msg display / wait timer / fade / awaitAnim
  / audioGate) make it RE-RUN the same body next tick; unbroken
  fall-through chains run the whole chain in one tick and re-dispatch at
  the incremented step NEXT tick.
- **Timer**: `Event_CutsceneTimerAdvance` (Event_CutsceneTimerAdvance.h:17-43)
  — `timer = MIN(timer + dt*Q12(rate), Q12(end))`, with clamp-up,
  no-advance and autoAdvance bools PER STEP. The rate is DMS frames per
  SECOND; a 302-frame DMS at 6.5/s runs 46.5 s.
- **Message-gated blocking**: `Event_DisplayMapMsgWithAudio`
  (events_util.c:564-580) — the driver step blocks while the page lives;
  each page-FINISH fires the next `audioCmds[]` XA line (map_msg.c:96-283).
- **Page duration = the XA line's own length**: `~J0(n.n)` arms
  `mapMsgTimer = Q12(n.n)` (the audio type-1 unskippable timer; map_msg.c:159-187);
  the page auto-finishes at 0 — the extraction must NOT approximate this
  with rollout+1 s.
- **END**: the default clause after the trailing states — the full restore
  stack: `g_Cutscene_Timer = NO_VALUE` → unfreeze → `SysWork_StateSetNext(Gameplay)`
  → border retract → `vcReturnPreAutoCamWork(true)` → flag sets → chara
  clears → light/flash restore (map7_s03_3.c:5493-5522).
- **Mid-cutscene DMS container swap**: AMUSE2→AMUSE2B (map6_s04_2.c:3014-3034)
  — the driver swaps the DMS buffer mid-walk. `g_Cutscene_Timer=NO_VALUE`
  windows (UFO1, AMUSE2 case 43) freeze the DMS body OFF.
- **Master dispatch**: the ending family's outer machine on D_800F4805
  (map7_s03_3.c:5268-5531) branches the sub-drivers by savegame flags
  (EventFlag_449, the vial) — LAST12→(LAST5|func_800E514C)→END*.
- **Skip gates**: 31 driver fns carry pre-switch skip jumps (e.g. NURSE1
  map7_s01_2.c:223-227: steps 4..20 → jump to 22).

## 2. THE DMS LAYER (A2)

- Layout: header (fixup-relative offsets, `Dms_HeaderFixOffsets`), 277
  camera segments + actor entries over the 44 files; each segment = a shot.
- The getters (`Dms_CameraTargetsGet`/`Dms_CharacterTransformGet`): Q7.8
  lerp at `alpha = Q12_FRACT(time)`; the **Ending state** at each segment's
  last frame extrapolates `alpha ∈ [1,2]` (the ≤1-kf pull-through before
  every camera CUT; 1-kf segments are hard-cut landing frames).
- **Past-the-last-row law**: CLAMP to the final keyframe row — the track
  HOLDS the final row forever (dms.c:316); the cutscene's end is the
  DRIVER's terminator, never DMS EOF.
- LAST5.DMS: 302 frames, 8 segments, natural end at playback frame 301;
  the final shot [202..301] = 100 frames @ 6.5/s = 15.4 s (41% of wall).
  Tracks: HERO/MAR/DARI/LIGH/L_INT — the LIGH track (81 kfs) is the DMS's
  own lightning strobe.

## 3. THE ANM/CHARA LAYER (A3) — the "default animations" bug

The engine has FOUR non-default animation sources; the port covers only
the first:

| # | Engine mechanism | Cite | Port state |
|---|---|---|---|
| 1 | per-map Harry kf block at kf≥676 (HB_M*/HBM* → FS_BUFFER_4) | player_control.c:8290-8304 | DONE (W119/W127) |
| 2 | weapon block kf 568..675 (HB_WEP* → FS_BUFFER_12) | player_control.c:8409-8464 | NOT PLAYABLE (slots zeroed) |
| 3 | per-chara variant ANMs (SBL2/DA2/KAU2/...) in CHARA_FILE_INFOS | chara_file_infos.c | DATA-ONLY (folded, never decoded at runtime) |
| 4 | the finale's runtime rewrite of `animFileIdx` → SBL_LAST/BAR_LAST/KAU_LAST/MAR_LAST | map7_s03_3.c:8106-8117 | NEVER PORTED |

RC-1..RC-5 (A3 §7) are the root causes of "the models play their default
animations". RC-5: an NPC with no registered table falls to the synthetic
whole-file PlayLoop default — the exact symptom; `k_dmsNpcSetStateFiles`
covers only NURSE1+NURSE2 today.

## 4. THE AUDIO LAYER (A4)

- SND = 90 .VAB + 40 .KDT (+ BASE.VAB in 1ST/) + 30 XA (9 dialogue/ending
  + 21 STR movies). All loaded by raw LBAs from `g_AudioData[127]` through
  one 32-entry task pool — never the filetable.
- VAB = VH (`pBAV`, VabHdr + ProgAtr + VagAtr[16*ps] + size table) + VB
  (SPU-ADPCM body). KDT = `KDT1` magic + Seqhdr (80 B) + MIDI-flavored
  per-track streams (NRPN loops).
- SFX: `g_Vab_InfoTable[420]` id→bank/prog/note + the 24-voice
  first-SPU_OFF allocation law. **The port has no runtime SdVoKeyOn
  dispatch — the "sound effects are not here" verdict.**
- BGM: per-room KDT/VAB pairs, task 32-71; ambience 162-204 (+reverb
  depths). Per-room assignment data DONE (audio_bed_table.json).
- XA: `g_SDXATable[727]` + one-stream exclusivity + the VBlank
  `audioLength+32` completion law. XA decode DONE (swanstation-verbatim).

## 5. THE CAMERA LAYER (A5)

Per-tick: driver lerps the DMS track → sets targets →
`vcChangeProjectionValue(lerped projDist)` → `vcUserCamTarget/vcUserWatchTarget(warp=true)`
→ `Screen_CutsceneCameraStateUpdate` (may override projection with the
border zoom) → `vcExecCamera` (skips ALL auto-camera branches, hard-glues
position+angle, roll 0). The spring/lag NEVER runs on the DMS path —
warp=true is re-armed EVERY tick (43/43 sites) so shot cuts are instant.

**The border law (the #1 "wrong camera angles" cause):** the no-flag
letterboxed cutscenes run `vcChangeProjectionValue(SCREEN_GEOM_DIST +
Q12_MULT(377-SCREEN_GEOM_DIST, shade))` EVERY tick (cutscene_border.c:179-182)
— a 224→377 zoom (fov 53.1°→33.1°) that OVERRIDES the DMS
projectionDistance. The port computes but never CONSUMES it on the
cutscene render path (D1), force-shows the letterbox unconditionally (D2),
and warps only the first tick on the opt-in dynamics mode (D3).

## 6. HONEST NOT-PORTED LIST (everything the engine does that the port does not)

W136 RECONCILIATION (the list below is the W134 author's 14-item ledger as
originally written; the W134/W135/W136 waves have since LANDED items 1-11 —
each now carries its landing wave + its standing gate; the live tail is
#12 (out of scope) and #14 (the live KDT interpreter). The W136-F0 corpus
law: the chara corpus is built from the COMPLETE rip (all 108 ANM banks —
HERO 786 animations (26 base + 587 map + 75 wep + 76 HBM6 + 22 HBM7) incl. the 53 HB_* map/wep sets + 132 voiced payloads — the W226 verdict SUPERSEDES the W136-era 749 count: the old count dropped 37 real decomp-backed rows (+19 W188 weapon reverse-play Anim_PlayOnce rows the old rate<=0 filter dropped, +18 W148 variable-duration rows incl. the 2 HBM6_S4B/S4C specials), and the 5 duplicate HB_WEP2_st28..32 names are BY DESIGN (Hammer/SteelPipe share HB_WEP2.ANM); the full row-by-row ledger: download/W226_hero786_verdict.md;
SIBYL/KAU/BAR/MAR carry their *_LAST runtime-override folds) — the stale
103-file-missing ANIM dir was the "DEFAULT animations everywhere" root
cause; the room corpus is the 39-GLB glbs_all rebuild + the
W136-T4 driver-embed families (the GLB-alone law)).

1. ~~The finale's 4 cutscene ANM files (SBL_LAST/BAR_LAST/KAU_LAST/MAR_LAST)
   — neither folded into any GLB nor runtime-swapped (RC-1).~~
   LANDED W134-A3: the four *_LAST ANMs folded into their hosts
   (SIBYL 84 clips incl. 21 SBL_LAST / KAU 20 incl. 4 KAU_LAST / BAR 20
   incl. 9 BAR_LAST / MAR + the MAR_LAST override row) with the runtime
   animFileIdx swap + restore (func_800E94C0/func_800E94F4) — the standing
   gate anm_alias_last_swap_test.py (ALL PASS).
2. ~~The Ending* alias ANMs' runtime decode — SBL2/DA2/KAU2 ride as data
   only; no staged instance carries an Ending* name (RC-2).~~
   LANDED W134 (the ANM runtime lane): the aliasAnms decode — every
   Ending*/alias row stages its own status table + the name-keyed
   instance rebind (the same gate above; the npc state maps).
3. ~~The weapon ANM region (statuses 57..75, kf 568..675) (RC-4).~~
   LANDED W134/W127: the HB_WEP* region parsed into the chara GLBs'
   animations[] + the KF_WEP_BASE 568 law — the gates
   cutscene_animstatus_gate_test.py + the weapon-anm battery (green).
4. ~~Every non-NURSE1/2 cutscene's NPC SetState coverage beyond the
   generated controlState maps (RC-5).~~
   LANDED W134/W135: the npcSetState block (161 rows/30 drivers —
   npc_state_map 0 FAIL) + the per-cutscene controlState maps through the
   compiled/embedded driver tables (W136-T4: the embed now carries them).
5. ~~The master dispatch layer [1] — the ending family's flag-branch chain
   (D_800F4805), PARK's event-triggered fn group (gameplay interleave),
   the skip gates (31 drivers), the UFO3 world shift, the scripted
   `Event_CameraPositionSet` cameras (97 sites), the 5 bone-camera shots.~~
   LANDED W134/W135: the master-chain graph (LAST12->LAST5->END, the
   D_800F4805 branches, driver_semantics 53/0), the skip gates
   (skip_gate_test), the UFO3 shift (camShifts rows — now ALSO embedded),
   the scripted cameras (97 sites + the shared map7_s03 feed markers,
   scripted_camera_test ALL PASS), the 5 bone cams.
6. ~~The mid-cutscene DMS container swap (AMUSE2B) + the NO_VALUE
   off-windows.~~
   LANDED W134/W135 (+W136-T4 the embed path): the container swap
   walk-side row + the restore stack ORDER — container_swap_test ALL PASS.
7. ~~The border camera zoom consumer + the conditional letterbox
   (D1/D2/D3).~~
   LANDED W134-A6/D1: the border fov consumer + the letterbox class table
   (35 ForceShow/8 FadeIn/1 NONE) + the per-tick warp — camera_pertick +
   camera_limup gates green.
8. LANDED (W136-T2) — the per-tick message-body concurrency (msg+timer+
   wait in one tick): the walk's msg gate now runs the INIT tick and the
   FINISH tick to the case's own break (no stolen timer/wait ticks, no
   in-tick re-dispatch while a message is live — the case body re-runs
   per tick, map7_s01_2.c:273-277); the standing gate
   tools/tests/msg_concurrency_test.py (the CONTROL binary fails it).
9. ~~The page-duration = XA-length law (~J0 timer verbatim).~~
    ~~LANDED W134-A2 (the page gate clamped to the XA payload's decoded
    length — sh1_audio_dialogue_xa_length)~~ + W136-T2's per-tick body
    concurrency (msg+timer+wait in one tick; the gate
    msg_concurrency_test.py). W225: the W134-A2 half is REVERTED — the
    clamp (#1190) shifted whole walks LATE (the HALLWAY D4 regression) and
    the mandate was mis-spec'd vs the engine: the page timer counts the
    authored ~J ALONE (map_msg.c:159-163; the complete mapMsgTimer reference
    set — map_msg.c:82/:159-162/:179/:230/:243 + text_draw.c:802/:837/
    :1635/:1666 — never reads the stream; Sd_XaAudioLengthGet has ZERO
    callers engine-wide) and the page advance CUTS the still-playing line
    (SD_Call(19), map_msg.c:277-280). The stream's audioLength+32 VBlank
    auto-stop (sd_call.c:935/:1785-1797) is a PARALLEL clock the page never
    reads. The under-reported-~J worry is retired as a non-issue: the
    engine itself never protects it.
10. ~~The LAST5 ending's: master chain row, Incubator model load/spawn
    (func_800E9260/func_800E9444), the lightning family (func_800E1788/
    800E1854 states, the 16×6 bolt renderer func_800E2968/E2C28, the strike
    spawners, the D_800ED274 choreography, static-on-Harry
    func_800DAD54/DB288/DB154, the ground-static grid, D_800F4820 dolly
    overlay), the light-intensity steps, ENDC.DMS load, the restore block,
    the rumble, BGM Track40/29/35/5 crossfades.~~
    LANDED W134-A5/A6 + W135 (the lightning module src/sh1_lightning.c
    + the lightning_family T1-T7 + lightning_table_check byte-exact; the
    god staging + the live-instance rebind W135-A5; the ENDC load + the
    restore block; the rumble + the Track crossfades — bgm_crossfade_test
    ALL PASS; the LAST5 E2E walks the chain to the DEFAULT-clause END).
11. ~~SFX: the runtime SdVoKeyOn dispatch (the ~420 ids: doors, footsteps,
    weapons, one-shots); the weapon VAB banks (tasks 163-169).~~
    LANDED W134 (the SdVoKeyOn dispatch law — sfx_dispatch_test 29/29)
    + W136-T3 (the 24-voice two-pass allocation/steal/drop + the 3D pan +
    the reverb data — spu_laws_test 44/44).
12. FMV STR movies (21 files, MDEC video) — documented out of scope.
13. ~~Reverb (data only), 3D positional SFX, the SPU voice steal law.~~
    PORTED W136-T3 (src/sh1_audio.c + the gate tools/tests/spu_laws_test.py):
    the SdVoKeyOn 24-voice allocation law verbatim (pass 1 the first
    hardware-SPU_OFF voice smf_snd.c:1259-1268, pass 2 the first
    driver-free voice — THE STEAL :1271-1285, both fail the NO_VALUE drop
    :1287-1290 + sd_call.c:488-499, the SdUtKeyOnV rr_off kill :1420-1426
    + the Voice::KeyOn restart spu.cpp:972-988); the 3D pan law
    (Vc_StereoBalanceGet vc_util.c:361-388 — the Q6 offset, VectorNormal,
    the view-matrix first-column dot >> 17, CLAMP ±127 — armed by the
    sh1_audio_sfx_listener_view basis, the balance cut at sd_call.c:437/441);
    the reverb registers as DATA ONLY (_spu_rev_param[172] /
    sd_reverb_area_size[10] / _spu_rev_startaddr[10] / g_Sd_ReverbDepths[36]
    verbatim, the boot dump + the per-voice reverbOn bit — the ProcessReverb
    convolver itself stays the future renderer's law, spu.cpp:1553-1633).
    The engine truth: the SPU hardware (swanstation) has NO allocation
    law of its own — keying a busy voice just restarts it; the game's own
    driver law above GOVERNS every SFX key-on.
14. BGM as a live KDT interpreter (the port plays the pre-baked event
    stream; tempo drift/NRPN loops are frozen at emission).

## 7. THE PLAN (waves, each landed + tested + pushed)

**W134-A (this session, P0 — the owner's three key focuses):**
- A1. `Sh1MapMsg.chain` 8→64 + bounded `set_chain` — THE crash family
  (11 msg rows carry 10-15 pages; the write walks 2-7 pointers past the
  struct).
- A2. The page gate clamped to the XA payload's decoded length (the
  voiceline-skip fix) + the message-init tick runs the whole case body
  (the init-tick half LANDED — W136-T2, the standing msg_concurrency gate).
- A3. RC-1+RC-2: fold the 4 finale ANMs into the host GLBs (SIBYL/BAR/
  KAU/MAR) + the runtime alias/LAST decode + the driver-side animFileIdx
  swap (the func_800E94C0 law).
- A4. The LAST5 chain: the master dispatch row (LAST12→LAST5), the
  Incubator load/spawn rows, ENDC.DMS.
- A5. The lightning family port (the bolt renderer + choreography + static
  families) as a new module hooked at the walk's fx rows.
- A6. The border camera fov law (D1/D2/D3) — consume
  `vc_work.geom_screen_dist` on the cutscene render path.
- A7. Extractor: clamp/autoAdvance bools for ALL drivers (A2-D2 — LAST5
  runs 10-20 s fast), the spawn/model-load rows (func_800E9260/800E9444),
  the master-chain rows, NPC SetState coverage.
- A8. The local GLB factory battery (HERO + BAR + SIBYL + KAU + MAR +
  random) — NEVER a CI-only factory change; the audit script
  (scripts/w134_glb_anim_audit.py) is the gate.
- A9. SFX: the SdVoKeyOn runtime dispatch from the embedded VAB banks.

**W134-B (follow-up):** the skip gates; the scripted cameras + bone
cameras; the UFO3 shift; the AMUSE2B container swap; the weapon ANM
region; the restore stack's full sequencing; BGM crossfade rows for the
finale; the twins' carry + the corpus rebuild + the CI factory.

Each wave: local battery (make + the full test suite + the E2E random-
cutscene smoke + LAST5 deep-check) before push; VLM screenshot checks on
the LAST5 ending (god visible + bolts); WORKLOG + board updates.

## 8. STORAGE MANDATE (the owner's law, restated)

ALL animations in the chara GLB's DEDICATED `animations[]` field (never
EXTRAs-only): the base set + the map-ANM clips + EVERY alias set + the
finale LAST sets, namespaced `<STEM>_`. Voicelines + raw payloads stay in
EXTRAs. The room GLBs + the chara GLBs must remain the ONLY files the
player needs.
