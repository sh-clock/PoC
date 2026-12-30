# W215 GLASSVIS — the record (agent W215-GLASSVIS, Task ID 2)

Branch `w215-glassvis` (from origin/main `95549c67` = v33.387; main did NOT
move past the base at fetch — no rebase needed). Decomp =
`/home/z/my-project/repos/silent-hill-decomp` @ `ae9ba34f3`, every cite
below re-read LIVE in this session (this is launch attempt 5; the
worktree carried the un-committed prior-attempt diff — per fleet law
nothing was trusted until re-verified: every decomp cite re-read, the
generated tables re-generated (idempotent, byte-identical), the build
re-run clean, the gate re-run both ways, all four E2E legs re-run by
hand). Rip root `/home/z/my-project/sh1_assets` (canonical regen).

THE MISSION (W178 CS-P D.3): the glass VISUAL break fired from the
cutscene DRIVER WALK (CAFE2 steps 15/17) instead of the room-stand-in
fixed tick — resolving the double-fire question and the dump-path tick
(W178 C.2).

---

## A. the decomp law (every cite re-read live @ae9ba34f3)

| # | the law | the cite |
|---|---------|---------|
| A1 | the glass burst fn | `src/maps/common/particles/glass.c:32` `void sharedFunc_800CCB8C_0_s01(VECTOR* arg0, VECTOR* arg1, s16 arg2, s32 arg3, s16 arg4, s16 arg5, s32 arg6, s32 arg7)`; header comment `:28-30` *"Glass-breaking particle effect? Included in M0S01 and M7S01. Called by cutscene event code."* — the BREAK EVENT itself |
| A2 | CAFE2 window consts | `src/maps/map0_s01/map0_s01_events.c:570` `const VECTOR3 D_800CCA1C = { Q12(0.8f), Q12(-1.4f), Q12(267.7f) };` (the pane centre), `:571` `D_800CCA28 = { Q12(0.3f), Q12(-1.4f), Q12(267.7f) };` (the normal point) |
| A3 | CAFE2 window 2 consts | `:573` `D_800CCA40 = { Q12(0.8f), Q12(-1.4f), Q12(273.9f) };`, `:574` `D_800CCA4C = { Q12(0.3f), Q12(-1.4f), Q12(273.9f) };` |
| A4 | the case-15 call | `map0_s01_events.c:688` `sharedFunc_800CCB8C_0_s01(&D_800CCA1C, &D_800CCA28, Q12(2.5f), Q12(0.05f), Q12(0.6f), Q12(0.4f), Q12(0.1f), 0);` — inside `MapEvent_AirScreamerIntroCutscene` (`:577`, the CAFE2.DMS driver), case 15 (`:687`), `SysWork_StateStepIncrement(0)` the same tick (`:690`) = once per visit |
| A5 | the case-17 call | `map0_s01_events.c:701` `sharedFunc_800CCB8C_0_s01(&D_800CCA40, &D_800CCA4C, Q12(3.0f), Q12(0.08f), Q12(0.4f), Q12(0.4f), Q12(0.058f), 0);` — case 17 (`:700`), increment `:704` |
| A6 | the whole-decomp census | exactly THREE call sites in src/: the two above + `src/maps/map7_s01/map7_s01_2.c:962` (the Nowhere clock event, below). NO other caller exists — the engine fires the break from the cutscene/driver code ONLY, NO room-level path |
| A7 | Q12 truncation | `include/bodyprog/math/fixed_point.h:30-31` `#define TO_FIXED(x, shift) \` / `(s32)((x) * (1 << (shift)))` — the C cast truncates toward ZERO: Q12(0.8)=3276, Q12(-1.4)=-5734, Q12(267.7)=1096499, Q12(0.3)=1228, Q12(273.9)=1121894, Q12(2.5)=10240, Q12(0.05)=204, Q12(0.6)=2457, Q12(0.4)=1638, Q12(0.1)=409, Q12(3.0)=12288, Q12(0.08)=327, Q12(0.058)=237 — every one re-derived and matching the extracted rows |
| A8 | the Nowhere clock site | `map7_s01_2.c:962` `sharedFunc_800CCB8C_0_s01(&D_800CC594, &D_800CC5A0, Q12(2.4f), Q12(0.022f), Q12(0.18f), Q12(0.2f), Q12(0.05f), 0);` (consts `:893-894`, fn `func_800D8FF8` `:891`) — **a MAP EVENT**, not a driver: registered `src/maps/map7_s01/header.c:43` (the g_MapEventFuncs table; `map_events.c:385` `.eventParam = 18`), it loads GLASS.TIM itself (`:905`), no DMS read; the file's DMS drivers are `func_800DAE00` (`:1661`, FILE_ANIM_DRIVR_DMS `:1676`) and the S02 twin `func_800E0CB4` (`map7_s02_2.c:2747`) — NEITHER carries a glass call |
| A9 | the CAFE no-fire law | CAFE's own driver `MapEvent_CafeCutscene` (`map0_s01_events.c:140`, loads FILE_ANIM_CAFE_DMS `:174`) never calls the glass family — in the engine, standing in the cafe room while CAFE (not CAFE2) plays breaks NOTHING |

### The Nowhere clock scoping decision (A8)

`func_800D8FF8` is a map EVENT fn (the clock-case interaction in
Nowhere: 5 ticks at ≥1.4 s, then case 6 breaks the glass in Harry's
face + anim 167), NOT one of the 44 corpus DMS driver fns. The
glassBreak family extracts the `sharedFunc_800CCB8C_0_s01` call sites
INSIDE the driver walk fns — the clock site is out of the corpus
family BY DEFINITION (the W208 glassfx record's A11 precedent: a
non-driver site is never a row). The port's existing room-stand-in
model covers it unchanged (MAP7_S01 overlay bind, stand-in tick 253
per the W117/W185 banner). Disclosed, not silently dropped: the
generator's CALL_PATTERNS comment + the compiled table's family
comment + the JSON `source` text + the gate's A6/A6b/A6c/A6d legs all
carry the scoping.

---

## B. the family design (rows, args, positions source)

**`tools/gen_driver_semantics.py`** — the `glassBreak` CALL_PATTERN
(the 8-arg call form: `&IDENT, &IDENT,` five `Q12(x)` scalars, the
slot int) + the sweep branch: arg0 (pane centre) / arg1 (normal point)
resolve through the W208 `sfxPosNamed` order (the fn-local macro → the
last const-initializer at/above the call, C scoping → the overlay BIN
at VA-0x800C9578); the five scalars through `q12_of` (the A7
truncation law). An unresolvable position emits NOTHING + the loud
warning (never a wrong row). Corpus result: **2 rows, both on CAFE2**
(fnGroup 0); the other 43 drivers carry the empty family (the A6
census: no other driver fn calls the family).

**`tools/gen_cutscene_drivers.py`** — `Sh1SemCGlassBreak {int16 step,
fnGroup, overlay, breakIdx, slot; int32 oxQ12..gridQ12}` (16 fields)
+ `k_semCGlassBreaks` (2 rows) + the per-driver binding
(`CAFE2: k_semCGlassBreaks + 0, 2` — every other driver `+0, 0`).
`overlay` = the port module's family index (0 MAP0_S01 / 1 MAP7_S01 —
the verbatim break table binding); `breakIdx` = the per-overlay source
order = `sh1_glass.c`'s own `kGlassBreakMap0S01[0/1]` index (the
module hand's table index — the W179 fire-cfg law: the row hands the
module's OWN verbatim table, the same law fireStarts/smokeStages
follow).

**The positions needed NO stand-in**: both panes/normals resolve
through the const VECTOR3 initializers at `map0_s01_events.c:570/571/
573/574` (the `oxSource`/`nxSource` provenance fields carry the cites)
— the BIN fallback path exists (the W208 `Overlay.read_vec3`) but was
never needed. **No unextractable const** in this family.

**The runtime rows** (`src/sh1_dms.c`): `Sh1DmsSemGlassBreak` (the
same 16 fields) + the player array (`SH1_DMS_SEM_GLASSBREAKS` = 4,
the loud-reject bound; the corpus max is 2) loaded from BOTH routes —
the GLB embed's `glassBreaks[]` (embed-first) and the compiled
`k_semCGlassBreaks` (incl. the `sh1_dms_sem_load_glassbreaks` patch
class: every published embed predates the family, so the compiled
rows back-fill — the W207 weathers precedent).

## C. the walk fire + THE DOUBLE-FIRE RESOLUTION (the PR's core)

The fire: `sem_enter_step` calls `sem_glass_group` (the same
case-entry ONE-SHOT law as the smoke stages — the engine's
once-per-visit case law, A4/A5) → `sem_glass_break_apply` →
`sh1_glass_cutscene_break(overlay, breakIdx)` (the module hand) + the
CUTTRACE line carrying the verbatim args. The walk-top
`sem_glass_hold_arm` (one pass per arm, latched, re-armed at every
`sh1_dms_sem_reset`) calls `sh1_glass_cutscene_hold(overlay)` BEFORE
the first step dispatch.

THE COEXISTENCE LAW (documented in the `sh1_glass.c` module header):
the ENGINE fires the break from the driver case ONLY (A6: three call
sites, no room path) — so **while ANY cutscene is armed in a glass
room the WALK owns the break and the room-stand-in fixed-tick
heuristic STANDS DOWN** (`g_glassCsHold` → `breakTick = -1` at
`glass_reset` AND at the head of `glass_cutscene_consume`, so both a
fresh boot and an already-armed instance stand down). The hold is
armed at THREE sites: the boot (`sh1_main.c` main's
`ovr.cut && glassOverlay >= 0` — the W179 ANY-armed-cutscene
discipline, rows or no rows), the runtime re-arm
(`live_cutscene_arm`), and the walk's first tick
(`sem_glass_hold_arm` — the dump path's only arm: `--audio-dump` has
no App boot). Once armed the hold NEVER clears in-process: the
engine's `EventFlag_46/47` law (the windows stay broken for the save),
and — measured — CAFE's own driver never breaks anything (A9): a
stand-in firing DURING any walk is the engine violation (the gate's
D3). The re-arm clear (`sh1_glass_cutscene_reset`) drops only the
stale PENDING row + the dump binding (a row fired at the last tick of
a prior walk must not phantom into the next walk's first sync). The
stand-in stays ONLY for the no-walk preview modes (the plain room
render, `--glass-break`) — the D4 leg proves it still fires at its
event tick (227 + 52 = 279 on MAP0_S01, the W117/W185 event clock).
The CAFE2 trace shows EXACTLY 2 breaks (one per window), never 4
(D1a/D2a) and never 0 during CAFE2 (D3 is CAFE, the negative).

## D. the dump path (W178 C.2 closed)

`dump_cs_tick` (`src/sh1_main.c`) now calls
`sh1_glass_cutscene_dump_tick(stall)` once per dump walk tick: the
module's own headless `Glass` instance binds to the armed hold's
overlay (nothing ticks when no walk rows are armed — the CAFE dump
ticks NOTHING), consumes the pending break rows at the head (the
engine's driver-then-family order), then advances one 30 Hz family
tick (dt 136/gravity 1337; the 4-vblank 273 rung takes the
`glass_sync_live_stall` stall form verbatim — dt 273, ticksDone += 2).
This is the particle families' FIRST dump tick (no fire/smoke/blood
twin exists yet — W178 C.2 named the gap; the record's next-queue
carries the others).

## E. the embed decision

The family follows the W208 sfxPoses/D6 precedent — the data path the
other players consume: `tools/glb_dms_embed.py`'s `semantics_fields`
emits `glassBreaks[]` (the full rows + provenance + cites) and
`family_census` names it; `sh1_dms.c`'s GLB tab loader parses it
(embed-first, the full-row-identity dedupe). The published corpus GLBs
predate the family → the compiled-table back-fill (B) keeps the walk
firing without a re-embed; at roll-out the coordinator re-embeds the
rooms (the W208 G.1 recipe). The one-room proof ran the REAL writer on
a THR0006-shaped fixture — the sandbox's 13-room corpus lacks the real
THR0006 (the CAFE2 room; the W214 wipe) and the CDN was unreachable
this session (502/409 on the listing + direct fetch — attempted), so
the fixture is a SYNTHESIZED minimal GLB container (disclosed; the
writer/validator round-trip is the proof: glassBreaks lands in the
CAFE2 driver node, the BIN chunk md5 unchanged, idempotent, the rows
byte-equal the JSON's).

## F. the gate — tools/tests/w215_glassvis_test.py

**GATE PASSED (57 ok, 0 failures)** on the branch. Layers: A the
decomp law live (A1-A8b: 12 checks — the consts, the calls, the
whole-src census, the clock scoping, the CAFE no-fire law, the Q12
table); B the generated rows (the JSON CAFE2 rows == the re-derived
decomp verbatim, the compiled table, the module parity — the walk's
hand fires the module's own byte-equal table, the 43 no-row verdicts,
the embed writer fields); C the wiring (the loader, the resets, the
step fire, the hold arm, the stand-down, the dump tick, the boot +
re-arm); D the E2E (below); E the embed round-trip; F the dr_tab regen
idempotence.

**THE DISCRIMINATION (proven by `git stash` of the 18 tracked files +
rebuild + re-run on pristine main 95549c67): GATE FAILED (35
failures)** — B: 12 failures (no rows anywhere), C: 12 (no wiring), D:
9 (D1a/D1b/D1c/D1e/D1f/D2a/D2b/D2d/D4 — 0 breaks, no module fire, no
beacon), E2/E5 (no writer field). The A layer (12) + F1 pass there BY
DESIGN (the decomp's own truth / the generator invariants — the W208
precedent); the D1d/D2c/D3 negatives pass vacuously on main (nothing
fires at all there — the double-fire the W178 audit measured cannot
even form without the rows). B+D fail in the fix's exact dimension.

### The E2E legs (all run by hand too, the canonical fleet form)

- **D1 the CAFE2 dump walk** (`FOGPOC_CUTTRACE=1 FOGPOC_VERBOSE=1
  ./fog_poc --cutscene input/anim/CAFE2.DMS --no-hud --audio-dump …`):
  the walk completes to the natural END (step 22 default clause);
  EXACTLY 2 breaks — step 15 `pane=(3276,-5734,1096499)Q12
  normal=(1228,-5734,1096499)Q12 force=10240 size=204 halfW=2457
  halfH=1638 grid=409 slot=0` and step 17 `pane=(3276,-5734,1121894)Q12
  normal=(1228,-5734,1121894)Q12 force=12288 size=327 halfW=1638
  halfH=1638 grid=237 slot=0` (the decomp's exact ints); 0 stand-in
  beacons (no double fire); the module consumed both rows headlessly
  (the dump-path tick) + the hold-arm trace line.
- **D2 the live-with-room walk** (THRFF03.glb — the staged MAP0_S01 +
  Glass room; the real CAFE2 room THR0006 is not staged): the boot
  arms the hold (`breaks=2 @tick -1`), the module fires both rows
  through the live consume path, 0 beacons.
- **D3 the CAFE negative** (the same room, CAFE.DMS): NOTHING fires —
  no walk rows, no stand-in (the A9 law).
- **D4 the plain no-cutscene render**: the stand-in fires 2 breaks at
  ticks 227/279 (its documented preview home).

## G. build + battery

- Build: `make -j4` ZERO warnings (-Wall -Wextra).
- Regen: the CANONICAL invocation — 46 ok / 0 FAIL, section 10
  byte-identical (the JSON); `gen_cutscene_drivers.py` byte-identical
  (the dr_tab). Both raw-identical re-runs.
- `tools/tests/w215_glassvis_test.py`: 57 ok, 0 FAIL.
- `w208_glassfx_test.py`: GATE PASSED (the family this builds on —
  intact).
- `w151_glass_walk_law_test.py`: ALL PASS (12/12 — the pre-existing
  glass walk law).
- `handmin_timer_test.py`: ALL PASS (the open draft #1129's law
  untouched).
- `w156_counter_walk` 6/0; `w181_cadence_walk` ALL PASS (the known
  w181 link dirt from the conventions is GONE on current main —
  verified passing, no fix needed); the four w198 gates ALL PASS;
  `w187_spawn_payload` ALL PASS.
- PRE-EXISTING main dirt (each verified IDENTICAL on the stashed
  pristine main — NOT this branch's): `w161_animflag_numeric` 3 FAIL
  (the stale 28-count sfxPos checks post-W208 + the LAST3.DMS staging
  gap), `w205_harness_stubs` 3 FAIL (the `sh1_anm_chara_spawn_seed`
  harness-link gap that grew in sh1_dms.c + the w161 11-stub check
  stale after W208's real-include), `w192_default_spawn` (the same
  spawn_seed ld), `w190_animlock` T3 (the hardcoded dead decomp path;
  with `SH1_DECOMP` set the generator --check passes rc=0),
  `envfx_boot_census` E3 legs (the riptest fixture paths),
  `w151_glass_rng_law` (dead hardcoded DECOMP_CANDIDATES),
  `dms_corpus_crosscheck` + `cutscene_fire_rows` (fixture/path),
  `bgm_crossfade` 2 (the known NURSE1/LAST5 E2E), `w156_drivr_dmsload`
  (1) / `w156_fade_dedupe` (10) / `w156_alias_clears` (11).

## H. the diff (18 files, +1060/-48 + the new gate)

`src/sh1_glass.c` (the coexistence law + the walk hands + the dump
instance + the beacon), `src/sh1_dms.c` (the sem family end-to-end),
`src/sh1_dms_dr_tab.h` (regen: the struct + 2 rows + 44 bindings),
`src/sh1_main.c` (the dump tick + the boot/re-arm holds),
`tools/gen_driver_semantics.py` + `tools/gen_cutscene_drivers.py` +
`tools/glb_dms_embed.py` + `tools/driver_semantics.json` (the family),
the 9 walk-harness stub blocks (the verbatim-signature inert seams —
the w198 water pair also gains the `r2_ratan2` seam body: the real
sh1_glass.c's new extern `sh1_glass_cutscene_dump_tick` pulls
`glass_break`'s call graph into those links, and `r2_ratan2` lives in
sh1_playback_selfview.c which they do not include; the body is the
R2_ANGNORM-inlined verbatim of selfview:1155-1163), and the gate
`tools/tests/w215_glassvis_test.py` (new, 645 lines).

## I. THE HONEST REMAINS

1. **The walk proves the EVENT fire, not the pixel output.** The
   driver walk now fires the module's verbatim break table at the
   engine's own steps with the engine's own args — the EVENT layer is
   exact. The rendered shard cloud itself is the pre-existing W117/
   W151/W185 module approximation (the RNG law, the ballistic/spin/
   gravity laws, the 16x16 textured quads) — no new rendering math was
   added or verified here.
2. **The Nowhere clock event stays on the room stand-in** (A8 — a map
   event, out of the driver-walk family by definition). Its SFX
   (Sfx_Unk1658/1660/1661) and the 5-tick clock wait remain unported —
   the W208 record's non-driver-site verdict, unchanged.
3. **The dump path's tick is a headless approximation**: one 30 Hz
   family tick per dump tick with the 273-rung stall form; the
   68/204 rungs' fractional vblank coalescing is not modeled (the
   only observable there is the break-event fires themselves, which
   the D1 legs gate).
4. **The stand-in survives in a MAP7_S01 room during a cutscene-less
   session only** (its tick-253 clock-event model is an in-game
   interaction, which cannot fire during a cutscene anyway — the
   price of the coexistence law; disclosed in the module header).
5. **The embed one-room proof used a synthesized fixture** (the real
   THR0006 is not staged; the CDN was down this session — 502/409
   both tried). The corpus re-embed is the coordinator's roll-out
   step; until then the compiled back-fill drives the walk.
6. **Drive-by findings → the next queue** (NOT this branch): the
   `sh1_anm_chara_spawn_seed` harness-stub gap (w205/dms_dump/w192
   links), the stale w161 28-count checks, the w190 T3 dead-path
   default, the w151 rng-law dead candidates, the fire/smoke/blood
   dump-path ticks (W178 C.2's remaining families), and the glass
   SFX `Sfx_Unk1373/1374/1375` extraction gap (W178 C.3 — the named-
   const SFX regex; the W208 sfxPosNamed mechanism now exists to fix
   it if wanted).
7. The W178 audit's stand-in tick numbers ("258/243") were the
   pre-W185 derivation; the module's own W185 banner (227/253) is the
   law this branch leaves unchanged — the brief's "re-derive, do not
   trust" rule applied.
