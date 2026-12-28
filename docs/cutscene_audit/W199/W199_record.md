# W199 — THE CUTSCENE DISPLAY PATH, WAVE 6: THE UFO CUTSCENE SPAWN FAMILY

The mandate: the owner's standing focus — the cutscene display path, "assume
ALL current code is incorrect", line-by-line vs the decomp, one PR per
verified issue, no false positives. This wave: **user bug #1's remaining
body** — the smoke/UFO/water/weather cutscene VFX wiring (W187's honest
verdict: "the modules exist, the walk wiring does not"). The UFO family was
chosen first (the largest sub-family: 5 cutscenes, the module existed as a
room-level always-on approximation, and the walk wiring was entirely
absent).

## THE FLEET (wave 1 — six sectioned audit agents, all read-only)

| agent | block | the key returns |
|---|---|---|
| W199-A | the five drivers verbatim (decomp) | 20 spawn sites (4 per driver — the coordinator's 22 corrected); the full step tables with cites; **Vc_SetLookAtMatFromBoneCoord's arg3 is a WORLD-ABSOLUTE CAMERA EYE position** (vc_main.c:149-162 — the coordinator's "look-at target" premise corrected); the binary-table status (all .data, with the USA VA→file offsets at base 0x800C9578); Sd_SfxAttributesUpdate's inverted-attenuation vol law (sd_call.c:502-592); UFO5's D_800D3C8C has exactly 3 writes (init :437, accumulate :576); UFO2 has NO Sd_SfxStop; UFO5's fade-down is steps==11||13; UFO4's pitch is dead code (passes 0); UFO3's pitch divisor is >>8; UFO3's mulX drives vy (axis-swapped names); the UFO5 step-9 spawn's jitter is 0.15 |
| W199-B | the PoC row pipeline | the full insertion map (extractor→json→compiled table→embed→walk loader→dispatch) with every anchor + the invariants: the sentinel arity derives; the index-pinned gate hazard (append at the struct TAIL); the Q12 truncation law; the embed-first two-source law; the reset sites ×3; the per-tick wiring at the (b1.45) blood slot |
| W199-C | the ufo module | the module surface map + the WALK-LEAK trace (the room-level cadence ticks per walk tick from t=0 — a law violation); the w149 test inventory (R1-R5 don't arm cutscenes — the hold won't break them); the proposed API (the fire-hold precedent); the hazards (the 30 Hz wall grid vs the per-call spawn — one CALL = one engine frame; the backward-jump reset) |
| W199-D | the walk cadence | **one walk CALL == one engine game frame** (fire ONCE per iteration, NO dt multiplication); the measured per-step holds (UFO1 23/78/150/181; UFO3 17/53/149/121; UFO4 55 at step 9; UFO5 241 at step 10); the timer-row hold law (rate Q12(40)/s to cap Q12(30) = 0.75 s — the "rate 30/s = 1 s" premise corrected); the msgLive fast-forward's ±1-tick drift (the falls-absent embed route); **NEW BUG: UFO3's case-3 timerSet was not extracted (the bare `= 0` literal — the timer stays NO_VALUE through steps 1-5, freezing the DMS camera through the msg-18 scene)** |
| W199-E | the UFO5 composition | the current walk enters ALL THREE fnGroups (the over-walk — #1004's territory); PR #1004 is consumer-side only (no JSON/extractor overlap); the post-switch extraction needs the equality fan-out (the W180 range law's sibling); **THE RECOVERED BINARY TABLES from the CDN's /sh1/VIN** (MAP*.BIN @ base 0x800C9578: UFO1's D_800E200C = (-14,-11.5,24); UFO3's D_800F0180 = (-198.25,-14.25,-9.5); UFO5's 15 emitters + the skip table 7.0-7.9 s; UFO4's D_800D4114 ring radii/speeds) — every value re-verified byte-exact by the coordinator; the stale ipd2gltf cite (the tail runs on 10/12/13, not 11/12/13) |
| W199-F | the follow-up families | **the look-at (boneCams) family is ALREADY PORTED end-to-end on main** (the coordinator's premise was stale — verified rows/loader/law/consumer); **the hum family (Sd_SfxAttributesUpdate) is a TOTAL port gap** — 33 map sites (the UFO 5 are 15 of them; UFO2's hum loops at FULL VOLUME forever in the port where the engine leaves it silent); HIDDEN1's lookAtPointAlt is data-mapped but runtime-dead |

## THE TWO PRs

### PR A — `w199b-flagwrite-guard` (a pre-existing live sim bug the wave found)

The flagWrite family's W183-E1b compile DROPPED the guard text: the struct
had no guard field, both fire sites checked nothing. UFO5's case-0
EventFlag_469 (the four-stone conjunction, map6_s02_2.c:416-420) fired
unconditionally under the headless flags-false law — an engine-impossible
state (469-true forces case 10→12 at :512-519 while the walk's stepSet
rows correctly took the flags-false 10→11: the flag store and the branch
decision disagreed on the same flag). The fix: guard_class on every row +
sem_guard_pass at both fire sites. 12 corpus rows carry a live guard class;
the unguarded writes (417, the AQRM/PARK case-0 rows) keep firing.
**Known residual (documented in the PR): UFO5's EventFlag_412 write sits in
the case-9 step-EXIT tail (the `steps != 9` form, map6_s02_2.c:501-506) —
the classifier loud-rejects it (class 4, inert in the headless walk); the
correct handling is the k_semCExits step-exit family (a kind-3 flagwrite
exit) — the next PR's surface.**

### PR B — `w199-ufo-spawn-rows` (the family itself; stacked on PR A)

The full UFO cutscene spawn family, verbatim:

- **The extractor**: the `ufoSpawn` CALL_PATTERN (the 20 sites: the
  single-saucer forms + the loop forms with the ARRAY_SIZE resolution
  through the decomp headers' extern declarations) + the UFO5 post-switch
  EQUALITY FAN-OUT (`steps == 10 || == 12 || == 13` → one row per step, the
  W180 range law's sibling) + the per-saucer skip gate carried as the row's
  guard.
- **The tables**: the compiled `k_semCUfoSpawns` (22 rows) + the GLB embed
  (`ufoSpawns[]`) — the embed-first two-source law, the generated-table
  union law respected (the regen is idempotent, byte-identical).
- **The module (sh1_ufo.c)**: the recovered disc-BIN tables (UFO1's
  D_800E200C @ MAP1_S03.BIN 0x18A94; UFO3's D_800F0180 @ MAP5_S01.BIN
  0x26C08; UFO5's D_800D3B78[15] @ 0xA600 + the D_800D3C2C[15] skip table @
  0xA6B4; UFO4's D_800D4114[5] @ MAP6_S01.BIN 0xAB9C — every value
  byte-verified against the BINs at the W120 base 0x800C9578); the MAP6_S01
  ring init computed at reset through the verbatim sine LUT (the engine's
  own case-0 law, map6_s01_2.c:735-740); the armed-cutscene hold (the
  g_fireCsHold precedent — the room-level POST-event approximation stands
  down while ANY cutscene is armed in a UFO room; ufo_init clears it per
  boot); the per-request spawn (ONE per engine frame, the per-saucer mask).
- **The walk (sh1_dms.c)**: the per-tick `sem_ufo_tick` at the (b1.45)
  blood slot — the in-switch rows fire per iteration with the per-driver
  motion laws VERBATIM (UFO1's post-spawn drift, UFO2's vy-bob latch +
  vx drift, UFO3's 63-bucket flight path with the two teleports, UFO4's
  ring expansion through the LUT, each in its fn's own statement order);
  the UFO5 tail's own D_800D3C8C accumulator (never reset between steps,
  the case-0 init law) + the per-saucer skip gate + the ascent drift
  (3.5/1.2/-0.2 m/s inside the same gate); the arm at
  sh1_dms_driver_attach (the DMS base IS the overlay identity).
- **The hold (sh1_main.c)**: the boot arm + the runtime re-arm twin (any
  cutscene in a UFO room stands the room-level cadence down — the engine
  NEVER spawns the family outside the five drivers' spawn steps).

## THE VERIFICATION (wave 2 — the coordinator's own E2E + visual)

- The extractor: 20 sites → 22 rows, every step/size/jitter/flag/count
  matches the fleet's verified tables (the gate's A1/A2).
- The per-step spawn counts == the engine's own frame counts (W199-D's
  measured cadence): UFO1 23/78/150/181, UFO2 23/78/150/181, UFO3
  17/53/149/121, UFO4 23/78/150/55, UFO5 23/78/150/241 — and ZERO spawns
  outside the spawn steps (the hold).
- The staggered skip: the mask 15 → 14 → 12 → 11 → 9 → 7 → 6 → 4 → 2 → 1 →
  0 across the 7.0-7.9 s marks, the first drop at bit 0 (the table's
  smallest entry) — the engine's exact per-saucer order.
- The ascent drift: the three axes agree on the same elapsed drift time
  (~3 s at t=13, ~5.4 s at t=16 — a later-stopping saucer), rates exactly
  3.5/1.2/-0.2 m/s.
- The close-up: with the HERO chara GLB staged, the bone cam engages (the
  saucer at SZ=483 Q8 = 1.89 m from the eye, half=34 px) — 3612 differing
  pixels vs --no-ufo; the VLM confirms "a glowing white saucer-shaped
  sprite" appears in the WITH half only.
- The gates: `w199_ufo_rows_test.py` 24/24; `w199b_flagwrite_guard_test.py`
  12/12; `driver_semantics_test.py` 46/0 (the regen idempotence holds);
  the w183/w149/cutscene_mode failure sets are IDENTICAL to pristine main
  (pre-existing fixture-dependent skips, no regressions).
- The build: 0 warnings.

## THE MAPPED-BUT-UNFIXED QUEUE (the next waves)

1. **The saucer-hum family (W199-F's census)** — Sd_SfxAttributesUpdate is
   modeled NOWHERE in the port. The five UFO walks fire SD_Call(1467) at
   FULL volume with no case-0 mute, no pitch wobble, no 0.25/s-in /
   0.5/s-out envelope. UFO2's hum (correctly stop-row-less, matching the
   engine) loops at FULL VOLUME forever — the engine leaves it silent. The
   fix shape: the runtime twin (the inverted-attenuation vol law, the
   relative-pitch key-on latch, the no-op-if-not-playing gate) + the five
   per-tick laws as a per-driver runtime hook. Also un-blocks 18 further
   map sites (the valve/flashlight/ambience drivers) + the engine-side
   SfxFlag_UpdateAttribs forms. A PR of its own.
2. **The UFO5 412 write's step-exit timing** — the k_semCExits kind-3
   flagwrite exit (see PR A's residual note).
3. **UFO3's case-3 timerSet gap** (W199-D) — the bare `= 0` literal was not
   extracted; the timer stays NO_VALUE through steps 1-5 (the DMS camera
   freezes through the msg-18 scene) + one extra from-clamp tick at step 6.
   A small extractor-pattern PR (the Q12-literal form's bare twin).
4. **The smoke family (AMUSE1's stages 0/2/1/2/3)** — the module has
   smoke_stage() but no walk rows (W187's census; the func_800E7944 stage
   law + the bone-anchor recompute + the type-13/14 kill clear).
5. **The ENDAB/ENDBB ending epilogues' Particle_EnvironmentSet(2,127) +
   the per-step WeatherParticle_SystemUpdate** (map7_s03_3.c:7260/:7667 —
   W187's mapped-remaining; the particle_environment_set() module exists).
6. **The falls-absent embed route's ±1-tick spawn drift** (W199-D hazard 1)
   — the `falls` family is not embedded (glb_dms_embed's FAMS census omits
   it), so the W152 boundary uses the msgLive fast-forward. Embedding
   `falls` removes the drift.
7. **HIDDEN1's lookAtPointAlt runtime branch** (W199-F) — the data exists,
   the vc_set_data_to_vw_system branch does not.
8. **The stale ipd2gltf MAP6_S02 catalog cite** (steps 10/12/13, not
   11/12/13) — a docs line to fix with the next ipd2gltf touch.

## THE HONEST DISTANCE-TO-ACCURACY (the owner's required verdict)

With this wave (both PRs), the five UFO cutscenes' saucer VFX are wired
end-to-end: the right steps, the right per-step sizes/jitter/beam forms,
the recovered real emitter positions, the five motion laws, the staggered
skip, the ascent, and the room model's stand-down during walks. **What
still separates the CUTSCENE DISPLAY PATH from true PS1 playback** (the
standing list, updated):

1. The saucer HUM (audible: full-volume, no envelope/wobble — the sharpest
   remaining UFO gap, UFO2's forever-hum).
2. The smoke/weather/environment-set cutscene wiring (user bug #1's
   remaining sub-families: AMUSE1's smoke stages, the ENDAB/ENDBB snow).
3. The footsteps family (Npc_FootstepSoundPlay, 74 sites) + the player-half
   anim SFX (func_80071620, 8 sites) — user bug #2's remaining body.
4. The lightsets family (the scripted lightPosition/lightRotation rows —
   AMUSE1's finale orbiting light &c., W194-A P2).
5. The enemy-AI controllers' state/timer SFX + movement laws inside
   cutscenes (still unaudited).
6. UFO3's timerSet gap (small, mapped).
7. The pre-existing battery failures on main (fixture-dependent).
8. The documented architectural deviations (the falls-absent ±1-tick
   drift, the one-voice BGM crossfade, the bone/emitter stand-ins where
   binary data remains unrecovered).

**The commandments (re-embedded): PRIORITIZE ACCURACY ABOVE ALL ELSE; TEST
ALL WORK PRIOR TO SHIPPING; NO FALSE POSITIVES; ONE PR PER ISSUE; CITE THE
DECOMP LINES; NEVER FORCE PUSH; ACCURACY OVER MODERNITY; VERBATIM-GROUNDED
FIXES; COORDINATE VIA WORKLOG.MD; RE-FETCH origin/main BEFORE OPENING ANY
PR; REGENERATE THE GENERATED TABLES; ENGLISH ONLY.**
