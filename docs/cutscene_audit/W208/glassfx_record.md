# W208 GLASSFX — the record (agent W208-GLASSFX)

Branch `w208-glassfx` (commit `29c3b690`, pushed; base = main `5c99fe76` =
v33.382). Decomp = `/home/z/my-project/repos/silent-hill-decomp` @ ae9ba34f
(read live in this session; every cite below re-read from the tree, never
from another agent's text). Rip root = `/home/z/my-project/sh1_assets`
(ALL 47 MAP*.BIN overlays staged — the SH1_ASSETS default).

THE TASK: salvage the orphaned WIP branch `origin/w207-glassfx` (2 UNGATED
commits by a dead agent, forked at `80132d40` = v33.376) onto current main.
Its diff: the glass-crash SFX family (the named-const positions, the exact
Q12 truncation, the DRIVR cooldown tick, the embed's sfxPoses field).

NOTE ON THE WORKING TREE: the assigned worktree already carried an
UNCOMMITTED salvage when this session started (an earlier incarnation of
W208-GLASSFX died at the deadline with the work applied but ungated). Per
fleet law nothing was trusted: every hunk was re-read against the WIP diff,
every law re-verified live against the decomp, the regenerated tables
re-generated from scratch (idempotent, drift-free), the build re-run clean,
and the gate re-run both ways. Three refinements over the raw WIP were
confirmed correct (see R1-R3 below); the WIP's known corruption was
confirmed dropped.

## A. every decomp cite verified live (file:line, this session)

| # | the law | the cite (re-read live) |
|---|---------|------------------------|
| A1 | CAFE2's glass-pair consts | `map0_s01_events.c:572` `const VECTOR3 D_800CCA34 = { Q12(0.8f), Q12(-1.8f), Q12(267.7f) };`, `:575` `D_800CCA58 = { Q12(0.8f), Q12(-1.8f), Q12(264.1f) };` |
| A2 | the calls | `map0_s01_events.c:689` `Sfx_WithFlagsPlay(Sfx_Unk1373, &D_800CCA34, Q8(0.5f), SfxFlag_None);` (case 15), `:702`/`:703` the 1374/1375 calls `&D_800CCA58` (case 17) — the driver fn is `MapEvent_AirScreamerIntroCutscene` (the CAFE2.DMS playback driver per tools/room_cutscene_table.json's note; the DMS is preloaded by `MapEvent_MapItemTake` `:825`) |
| A3 | DRIVR clock decls | `map7_s01_2.c:1663/:1664` `static const VECTOR3 SFX_POS_0 = { Q12(-63.2f), Q12(-1.45f), Q12(-139.05f) };` / `SFX_POS_1 = { Q12(-62.9f), Q12(0.0f), Q12(-139.1f) };` in `func_800DAE00` (a DRIVR.DMS corpus driver, `Fs_QueueStartRead(FILE_ANIM_DRIVR_DMS)` `:1676`) |
| A4 | the case-0 seed | `map7_s01_2.c:1682` `D_800E1690.field_2 = Q12(0.3f);` |
| A5 | the countdown | `map7_s01_2.c:1691-1704`: `var_s0 = &D_800E1690.field_2;` (`:1691`), `if (*var_s0 == 0) { Sfx_WithFlagsPlay(Sfx_Unk1656, &SFX_POS_0, Q8(0.5f), SfxFlag_None); *var_s0 = Q12(1.2f); }` (`:1692-1696`) `else { *var_s0 -= g_DeltaTime; if (*var_s0 < 0) *var_s0 = 0; }` (`:1697-1703`); the case-2 twin `:1712-1725`; the statement order = the timer advance `:1688` FIRST, then the countdown |
| A6 | the once-form chime | `map7_s01_2.c:1729` `Sfx_WithFlagsPlay(Sfx_Unk1655, &SFX_POS_1, Q8(0.5f), SfxFlag_None);` (case 3) |
| A7 | the map7_s02 twin | `map7_s02_2.c:2749/:2750` the SFX_POS_0/1 decls in `func_800E0CB4` (a DRIVR.DMS corpus driver, `:2762`), `:2768` `D_800EA494.field_2 = Q12(0.3f);`, `:2777-2790` the case-1 countdown, `:2798-2811` the case-2 twin, `:2815` the 1655 chime |
| A8 | AQSH1's macro | `map4_s01_2.c:351` `#define soundPos Q12_VECTOR3(182.0f, -1.2f, 58.9f)` in `func_800D2408` (`Fs_QueueStartRead(FILE_ANIM_AQSH1_DMS)` `:376`), the calls `:408` (DoorOpen0, case 4) and `:417` (DoorClose0, case 6) |
| A9 | HP1F03's extern | `include/maps/map3/map3_s00.h:38` `extern VECTOR3 D_800D2530;`, the calls `map3_s00_2.c:412` (DoorOpen0, `case EventState_CutsceneEnd` = 32, the enum at `:130`) and `:420` (DoorClose0, case 34), in `func_800D0CF8` (`Fs_QueueStartRead(FILE_ANIM_HP1F03_DMS)` `:152`) |
| A10 | the BIN-only cross-check | `map3_s00_2.c:149` the same fn's case-0 INLINE literal `&Q12_VECTOR3(94.6f, -1.2f, 101.5f)` == the BIN-read `D_800D2530` bytes (below) — the strongest value confirmation |
| A11 | the glass-event extern | `include/maps/map7/map7_s01.h:55` `extern VECTOR3 D_800E1504;`, the call `map7_s01_2.c:907` in `func_800D8FF8` — VERIFIED **NOT a corpus driver** (only `Fs_QueueStartReadTim(FILE_TIM_GLASS_TIM, ...)` `:905`, no DMS) so it is never a row; it shares the extern-VECTOR3/BIN mechanism only |
| A12 | the Q12 truncation law | `include/bodyprog/math/fixed_point.h:30-31` `#define TO_FIXED(x, shift) \(s32)((x) * (1 << (shift)))` — the C cast truncates toward zero: Q12(0.8f)=3276 NOT 3277, Q12(1.2f)=4915, Q12(0.3f)=1228 |
| A13 | the arg type law | `include/bodyprog/sound/sfx.h:74` `void Sfx_WithFlagsPlay(e_SfxId sfxId, const VECTOR3* pos, q23_8 vol, s32 sfxFlags);` — any `&IDENT` site is a VECTOR3 by C type-checking, so the BIN fallback is type-safe |
| A14 | HSPTL2's NOT-cooldown class | `map3_s06_2.c:197-210` the `D_800D2738` counter gates (`if (D_800D2738 == 0 && !(g_SysWork.sysStateStepData[0] <= Q12(0.3f)))` `:201`, the fires `:203`/`:208`), `:326-333` the case-28 twin (`:331` the fire, 0.6 s gate) — a stateful sub-machine, NOT the cooldown idiom; skipped + logged, left to the W106 bed rows |
| A15 | the multi-decl scoping need | `map7_s01_2.c:1920` `SFX_POS = { Q12(100.8f), Q12(-1.0f), Q12(-20.0f) }` (func_800DBDE0) and `:1993` `SFX_POS = { Q12(97.8f), ... }` (func_800DC028) — the SAME FILE declares the same name twice more; neither fn is a corpus driver today (verified via the room table), so a flat dict would have been latent-wrong |
| A16 | the W120 overlay base | gen_driver_semantics.py:96 `OVERLAY_BASE = 0x800C9578` (the W120 law, already on main) — applied to the new `Overlay.read_vec3` |

BIN reads, live off the staged rip:
- `MAP3_S00.BIN:0x8FB8` (VA 0x800D2530 − 0x800C9578) = `(387481, -4915, 415744)`
  == Q12-trunc(94.6, -1.2, 101.5) == the `:149` inline literal.
- `MAP7_S01.BIN:0x17F8C` (VA 0x800E1504) = `(-68276, -2908, -251883)` — a live
  nonzero VECTOR3 (the glass event's own position; not a row — see A11).

The consumer, live on main:
- `src/sh1_audio.c:5552` (in `cs_walk_covered_ids`, the W164 arm-2): reads
  `jarr(drv, "sfxPoses")` — the collector EXISTS on main and reads the
  embed's field; `tools/glb_dms_embed.py`'s `semantics_fields` on main does
  NOT emit it (verified from the diff) → the collector was a NO-OP → the
  W123 double-fire class live on main (the walk fires the compiled-table
  row, the W106 bed twin fires BESIDE it). `src/sh1_dms.c` never parses
  `sfxPoses` from the GLB — the walk's sfxPos rows come from the compiled
  table (`sem_cdrv`) on both routes; the embed field's sole consumer is
  the suppression. Mechanism confirmed end-to-end.

## B. the diffstat (commit 29c3b690 vs 5c99fe76)

```
 src/sh1_dms.c                 | 142 ++++++++++++---
 src/sh1_dms_dr_tab.h          | 146 ++++++-------
 tools/driver_semantics.json   | 412 ++++++++++++++++++++++++++++++++++++++----
 tools/gen_cutscene_drivers.py |  34 +++-
 tools/gen_driver_semantics.py | 206 ++++++++++++++++++
 tools/glb_dms_embed.py        |  16 +-
 7 files changed, 1457 insertions(+), 139 deletions(-)
 (incl. tools/tests/w208_glassfx_test.py, +641, new)
```

- `src/sh1_dms.c`: `semSfxPosAccQ12`/`semSfxPosAccArmed` fields + the
  resets on BOTH load routes (the GLB loader + `sh1_dms_sem_reset` — the
  compiled route, which the WIP missed), `sem_sfxpos_row_fire` (the
  extracted W155 fire), the `intervalQ12 > 0` entry-skip, and
  `sem_sfxpos_tick` (the countdown law verbatim) wired in the walk's
  per-tick slot after `sem_blood_tick`.
- `tools/gen_driver_semantics.py`: the `sfxPosNamed` CALL_PATTERN,
  `collect_const_vec3` (multi-decl, last-decl-above-call = C scoping),
  `Overlay.read_vec3`, the cd_seeds/cd_alias_sym cooldown-idiom look-ahead,
  the xQ12/yQ12/zQ12 exact ints on the W155 inline rows, the sfxPosNamed
  sweep branch with the guarded-site skip.
- `tools/gen_cutscene_drivers.py`: `Sh1SemCSfxPos` grew
  `int16_t intervalQ12, phaseQ12`; the row emit prefers the exact Q12
  ints; the sfxPoses dedupe keys interval/phase too.
- `tools/glb_dms_embed.py`: the `sfxPoses` field in `semantics_fields` +
  `family_census` names it.
- regenerated: `tools/driver_semantics.json` (28 → 41 sfxPoses rows),
  `src/sh1_dms_dr_tab.h` (28 → 38 rows after the twin dedupe).
- `tools/npc_anim_sfx.json` (the WIP's known corruption — the `decomp`
  path changed to a wrong dir): NOT carried. Verified absent from the tree.

## C. the gate — tools/tests/w208_glassfx_test.py (78 PASS, 0 FAIL)

```
GATE PASSED (0 failures)
```

Layers: A the source law (A1-A8: 26 checks, every cite re-read live +
the BIN bytes read off the staged rip); B the JSON rows (the exact Q12
ints, intervalQ12=4915/phaseQ12=1228, posSource provenance, the
truncation fixes on the pre-existing W155 rows); C the compiled table
(38 rows, the struct fields, the cooldown rows, the twins' dedupe);
D the embed (the writer + the census + the consumer + a REAL re-embed
E2E on a temp copy of the staged HP0202 room GLB: BIN chunk md5
unchanged, the W106 audio block intact, idempotent); E the wiring; F
regen idempotence (both generators, byte-equal, no drift vs the
committed artifacts); G the E2E — the DRIVR cooldown cadence measured
live at 0.35 s (0 fires — the phase law), 1.9 s (2), 3.8 s (3x1656 +
1x1655), the fire position == SFX_POS_0; HP1F03's BIN-read doors fire
at steps 32/34 with the BIN bytes' position; G3 the double-fire
suppression E2E on the re-embedded HP0202 copy: all 3 bed twins
suppressed (2x1310 + 1x1309), the walk the sole firer.

**THE DISCRIMINATOR (proven by `git stash` of the 6 tracked files +
rebuild + re-run on pristine main): GATE FAILED (39 failures)** — B/C/D4-D6
/E/G1b-d/G2/G3 all FAIL on main (the family is new); the source-law A
layer and the idempotence F layer pass there too (they are the decomp's
own truth / generator invariants, by design). On pristine main the G3
run also MEASURES the double-fire live: 0 bed suppressions (1310x0
1309x0) while the walk fires step-0 1310 from the compiled table — the
W123 class, demonstrated both ways.

## D. the battery (this session, on the branch)

- `python3 -I tools/tests/driver_semantics_test.py` — 46 ok, 0 FAIL
  (incl. section 10: the extractor regen byte-identical WITH the new
  generator; section 11's ERFBFC embed leg SKIPs — the test looks under
  out/glbs_all / glbs_all / nurse1e2e, none of which is this sandbox's
  corpus root — disclosed, pre-existing path coupling).
- `python3 -I tools/tests/w206_lightcon_test.py` — ALL PASS (25).
- `SH1_DECOMP=... SH1_ASSETS=... python3 -I tools/tests/w207_arrows_test.py`
  — GATE PASSED (0 failures; its F layer needs both env roots — its
  hardcoded fallback is the dead machine's `/home/z/projects/SH/work`
  paths, pre-existing; G SKIPs — it wants ER03FD.glb under REPO/glbs_all,
  the sandbox corpus has it at work/corpus/glbs_all — disclosed).
- `python3 -I tools/tests/w201_playersfx_test.py` — **1 pre-existing FAIL
  (D4)**: the check greps `src/sh1_anm.c`, which this branch does NOT
  touch (git diff empty) — the result is identical on pristine main
  (proven by stash). NOT this branch's issue. E2E section SKIPs (fixtures).
- `python3 -I tools/tests/handmin_timer_test.py` — ALL PASS (the CAFE2
  timer laws intact).
- `python3 -I tools/tests/w207_endsnow_test.py` — ALL PASS.
- `python3 -I tools/tests/w206_seedadv_test.py` — failures: none.
- `python3 -I tools/tests/xa_stop_law_test.py` — ALL PASS 35/35.
- `python3 -I tools/tests/bgm_crossfade_test.py` — **2 pre-existing
  failures** (NURSE1/LAST5 E2E legs) — identical on the stashed pristine
  state (proven live). NOT this branch's issue.
- `python3 -I tools/tests/bgm_layer_test.py` — SKIP (THRFF03.glb absent
  at its hardcoded path — pre-existing).
- Build: `make -j4` clean, 0 warnings (-Wall -Wextra).

## E. WIP premises REFUTED / corrected (a killed false positive is a win)

1. **REFUTED — AQRM 1540 as a W123 double-fire member.** It is an
   `SD_Call(Sfx_Unk1540)` sfxCalls row (map4_s01_2.c:863, form-less =
   SD_Call; the stop twin at :942) — the embed ALREADY carried sfxCalls on
   main, so the W164 arm-1 collector covers it. The true sfxPos double-fire
   class is the sfxPoses id set (LOCKER 1364/1436/1437/1446/1448/1449, SIP
   1604/1605/1609/1610, KITCHEN1 1667, GARAGE1 1595, CAFE 1357, HP1F03
   1310 — all verified present as sfxPoses rows).
2. **CORRECTED — the WIP's stale line cites.** The WIP cited the DRIVR
   decls at map7_s01_2.c:1641-1642 and the countdown at :1687-1711; the
   live tree has them at :1663/:1664 and :1691-1704 (the working tree's
   cites were re-verified correct). The WIP's `collect_const_vec3` was a
   flat last-decl-wins dict — latent-wrong for the same-name statics
   (A15); replaced with the last-decl-ABOVE-the-call resolution (C
   scoping). The WIP also missed the `sh1_dms_sem_reset` accumulator
   re-arm (the compiled route would carry a stale countdown across
   re-entries).
3. **CONFIRMED (the WIP's central claims all held up)**: the named-const
   sites, the truncation law, the cooldown idiom + its tick order, the
   embed no-op mechanism, and the HSPTL2 skip class — every one verified
   live (section A). No WIP law was found wrong beyond the cites/scoping
   above.

## F. the honest distance-to-accuracy for this front

- The sfxPos family is now: 38 compiled rows (28 W155 inline + the 10
  named-const/twin rows), exact Q12 ints everywhere, the cooldown law
  modeled verbatim, and the GLB embed carrying the ids so the bed rows
  suppress. The E2E covers DRIVR + HP1F03 live (incl. a real re-embed on
  the staged HP0202 fixture).
- REMAINS (engine-state positions, honestly unmodelled): the corpus
  drivers' `&NPC_CHARA(n).position` sites (AMUSE2's 1625/1624 — already
  carried as sfxCalls withFlagsMonoNoDist rows, no position), the
  `&g_WorldObject_Door.position` door pairs (map7_s01_2.c func_800D7A60,
  map7_s02_2.c func_800DAA4C — the live world-object door positions), and
  func_800E514C's NPC position (map7_s03_3.c) — the position source is
  runtime state, a different family, left unmodelled (the sfxPosNamed
  pattern cannot match them: `&(\w+)\s*,` needs a comma after the ident).
- The HSPTL2 counter-gated doors (D_800D26F8, fires 0.3/1.6/0.6 s INTO the
  cases on the D_800D2738 counter) stay on the W106 bed rows (skipped +
  logged — a stateful sub-machine the rows do not model).
- The glass-event D_800E1504 call (map7_s01_2.c:907) is a non-driver site —
  out of the corpus family by definition; its BIN bytes verified live.
- E2E legs gated on fixtures this sandbox lacks: the w207_arrows/w201/
  bgm_layer E2E walks (disclosed above); MY gate's own E2E ran fully (the
  HP0202 fixture is staged).
- The embed re-embed E2E covered ONE room (HP0202); the other 12 staged
  GLBs were not re-embedded (the re-embed is the coordinator's roll-out
  step, not this branch's — the writer change + idempotence + the one-room
  proof stand as the gate).

## G. what the next session must do

1. **Re-embed the room GLBs at roll-out** (the sfxPoses field is additive;
  `glb_dms_embed.py --glb-dir <corpus> --rooms ...` per the D6 recipe) so
  the W123 double-fires die corpus-wide, not just on the fixture.
2. The **w201 D4 pre-existing failure** (src/sh1_anm.c wiring regex) and
   the two **bgm_crossfade pre-existing E2E failures** (NURSE1/LAST5)
   need an owner — they are main's, not this branch's, but they dirty the
   battery.
3. The **engine-state position family** (g_WorldObject_Door / NPC_CHARA
   positions in corpus drivers) if it is ever wanted: a runtime-position
   consumer would need the walk's own door/NPC state, a new family.
4. The HSPTL2 counter-gate sub-machine (D_800D2738 + stepData thresholds)
   if those doors ever need walk-side firing (today the W106 bed rows
   own them).
5. The still-missing W207 fronts (from FLEET_CONVENTIONS): the
   controller twin-swap runtime (w207-spawnmap WIP), the god-birth
   finale's lightning wiring + visibility windows (LOST — was never
   committed), the blood/fire VFX, the HALLWAY transparency, the BGM
   overlap audit.
