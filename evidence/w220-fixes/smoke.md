# PR BODY — w234-amuse1-smoke: the cutscene smoke carrier is a same-tick QUEUE (AMUSE1's missing visual effects, VFX family)

## The bug (verified, not trusted)

The owner's "missing visual effects in cutscenes" family, AMUSE1's parasite
smoke: the walk's stage rows all FIRE (the trace prints the six
`func_800E7944(N)` calls in engine order), but the smoke census is
`live=0 puffs=0 quads=0` on EVERY frame of the whole 60 s walk — nothing
ever draws.

**The reproduction** (pristine `origin/main`, APU0002 + AMUSE1.DMS,
`--benchmark 60000 --fps 30`, the census env `FOGPOC_SNOWDUMP`):

```
$ grep -c 'smoke frame' census.txt        # 60000 census lines (one per frame)
$ grep -v 'live=0 puffs=0 candidates=0 culled=0 quads=0' census.txt | wc -l
0                                          # every single frame: nothing alive
$ grep -c 'smoke i=' census.txt            # individual particle draws
0
```

(Instrumented trace on a debug build: the first request the family's
consume ever sees is `stage=2` — there is NO `stage=0` consume at all.
The START row fires into the carrier and is overwritten before any sync
consumes it.)

## The engine law (verbatim)

`decomp/src/maps/map6_s04/map6_s04_2.c`, the AMUSE1 driver
`func_800E3244` — one `SysWork_StateStepIncrement` case falls INTO the
next case in the same switch dispatch, so **one driver tick runs TWO
smoke-stage calls**:

- `case 6` (`:2507-2517`): `func_800E7944(0)` — the START — then
  `SysWork_StateStepIncrement(0)` (`:2517`) and NO break → falls into
- `case 7` (`:2519-2522`): `Event_CutsceneTimerAdvance(...)` then
  `func_800E7944(2)` — the per-tick re-anchor — `break`.
- Likewise `case 8` (`:2524-2530`, `func_800E7944(1)`) falls into
  `case 9` (`:2531-2535`, `func_800E7944(2)`), and `case 10`
  (`:2537-2544`, `func_800E7944(3)`) into `case 11` (no row).

`func_800E7944` itself (`:3981-4064`): the `arg0 != 3` arm re-anchors the
emitter to the follow bone (`:3996-4028`: `field_14/18 = bone.x/z*16`,
`field_8 = bone.y*16`, `field_6 = field_8 - Q12(0.2)`, the live 14-slot
`vy_8` half-follow); `arg0 == 0` writes the stage-0 config
(`:4034-4042`, `field_4 = 0x1C` = 28 particles) and calls
`sharedFunc_800CB7F4_1_s01()` (`:4044`) — the 28-slot seeded emitter
start; the family update `func_8005E89C` then advances those slots in the
same game frame (`game_sys_states.c:184-185`).

So the engine's same-tick sequence is **stage 0 THEN stage 2** (and
**stage 1 THEN stage 2** at steps 8/9): the START must land before the
re-anchor of the same tick.

## The port break

`src/sh1_smoke.c`'s W197 carrier was a ONE-SLOT pending
(`g_smokeCsPendingStage`, origin/main `sh1_smoke.c:478-481`):
`sh1_smoke_cutscene_stage` (`:605-612`) writes the slot,
`smoke_cutscene_consume` (`:614-694`, called at the sync head `:676`)
reads it. The port's semantics walk (`sh1_dms_sem_walk`) fires the
fall-through steps 6→7 **inside one walk call** — the stage-0 one-shot row
(sem_smoke_group, `sh1_dms.c:9255`) and then the step-7 per-tick
stage-2 row (sem_smoke_tick, `sh1_dms.c:9284`) both push into the single
slot before the smoke family's sync ever runs. The second push
OVERWRITES the first: the START is lost, the re-anchor lands on an
all-FREE buffer (the armed cutscene's hold parked the family at boot),
and the census stays `live=0` forever. Same at 8→9 (stage 1 lost).

(The suspect class from the finding is REFUTED: the "MSB" anchor itself
resolves correctly — `dms_character_transform_get` returns the live track
sample (world Q12 ≈ x=15.0 m, y=-0.16 m, z=98.9 m, in-room), the tick /
emit / draw path and the census wiring are sound — the MAP1_S01 family
draws, and the post-fix MAP6_S04 family draws through the same path. The
break is the carrier alone.)

## The fix

`src/sh1_smoke.c` (this branch): the one-slot pending becomes a FIFO
QUEUE — `sh1_smoke_cutscene_stage` pushes (stage, x, y, z) onto a ring;
`smoke_cutscene_consume` drains it WHOLE at the smoke sync head, in fire
order — the engine's own same-tick sequence 0→2 / 1→2, applied before
the same tick's particle update exactly as in the engine. The queue bound
is the walk's own smokeStage row cap (`SH1_DMS_SEM_SMOKESTAGES` = 8,
`sh1_dms.c:1454-1456`; a 9-slot ring holds all 8, a 9th push is the
loud stderr reject — never a silent drop). No engine-body change: the
per-stage apply (`smoke_cutscene_stage_apply`) is the W197
stage-for-stage port, untouched.

## The A/B

**Census** (`FOGPOC_SNOWDUMP`, same 60 s AMUSE1 walk):

| binary | live>0 frames | live counts | quads | `smoke i=` draws |
|---|---|---|---|---|
| control (origin/main) | 0 / 60000 | — | 0 | 0 |
| fixed (this branch) | 371 / 60000 | 28×293, 27×70, 26×8 | 0..28 per frame | 9313 |

The window is the engine's own: the START at walk tick ~172 (t≈5.7 s),
the kill (`func_800E7944(3)`) at t≈15.5 s.

**Renders** (deterministic `--shot` pairs, control vs fixed, 320×224):

| t | differing px | bbox (screen) | max channel Δ | mean lum ctrl → fix |
|---|---|---|---|---|
| 8 s | 159 (0.222%) | x 155..171, y 103..116 | 231 | 24.3 → 100.5 |
| 12 s | 164 (0.229%) | x 153..171, y 104..115 | 198 | 24.3 → 93.4 |
| 14 s | 1507 (2.102%) | x 90..144, y 74..123 | 75 | 49.4 → 70.5 |

The bright puff plume appears over the dark scene (plume luminance range
32..255); at t=14 (the parasite close-up) the diff region widens to the
shrunken plume behind the parasite. Every differing pixel got brighter
(smoke added over the untouched scene — nothing else moved).

## Gates

- `w197_vfxwire_test.py` — ALL PASS (A/B/C incl. the E2E stage-order
  trace: runs 0 | 2+ | 1 | 2+ | 3×2).
- `cutscene_mode_test.py` — ALL PASS.
- `w181_blood_module_test.py` — ALL PASS; `w181_cadence_walk_test.py` —
  ALL PASS (46 checks).
- `w151_glass_rng_law_test.py` — ALL PASS (9/9);
  `w151_glass_walk_law_test.py` — ALL PASS (12/12);
  `w215_glassvis_test.py` — GATE PASSED (51 ok);
  `cutscene_fire_rows_test.py` — W179 GATE: ALL PASS.
- `w215_census_walk_test.py --sample` — FAIL (7 row mismatches vs the
  committed table): PRE-EXISTING — the control binary (pristine
  origin/main) fails identically, and the fixed and control outputs are
  byte-identical (the census walk is `--audio-dump` based: the family
  sync never runs there, so this fix cannot move it; the stale-table
  mismatch is this base's own, reproducible on the control).
- `envfx_boot_census_test.py` E1/E2/E6 PASS; the E3 fixture legs need
  the authoring-machine `riptest` corpus (the tool README's documented
  fresh-checkout caveat) — unavailable here, identical for control.

## Corpus note

The smoke census is NOT visible through the `--audio-dump` path — that
flag renders the deterministic bed then exits (`sh1_main.c:7449` the
`return 0`) BEFORE the walk loop: an audio-dump run never ticks the
particle families. The window must be audited on the plain walk
(`--benchmark`/`--shot`) with `FOGPOC_SNOWDUMP`.
