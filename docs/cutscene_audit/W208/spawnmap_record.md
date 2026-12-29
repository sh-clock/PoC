# W208 SPAWNMAP RECORD (the controller twin-swap family, R2 salvage)

The god-birth finale's Incubus/MonsterIncubator dispatch-table swap — salvaged
from the orphaned w207-spawnmap WIP (2 dead agents' work, forked at v33.376)
onto main 9db44268 (v33.384+), re-verified law-by-law live at decomp rev
ae9ba34f by the coordinator before shipping.

## THE ENGINE LAWS (re-read live this session, R2)

1. THE TWIN SWAP — map7_s03_3.c:8092-8100: `func_800E9498()` writes
   `g_MapOverlayHdr.charaUpdateFuncs[Chara_Incubator] = MonsterIncubator_Update`;
   `func_800E94AC()` writes `Incubator_Update`. The dispatch-table default is
   `Incubator_Update` (header.c:152, the charaUpdateFuncs initializer read
   live). The arm sites: `:5454` (the case-8 no-vial body, immediately after
   `func_800E9444(Chara_Incubator, &NPC_CHARA(4))` at :5453) and `:5504` (the
   default body's else arm). The restores: `:5316` (the master's case-0
   `func_800E94AC()` — re-writes the default at every finale entry) and
   `:7096` (func_800E7380 case 0, the line immediately before the MAR
   `Event_CharaAnimCmdExecute(SetState, &NPC_CHARA(4), 3, false)` at :7099).
2. THE INCUBUS HELPER-DISPATCH ROWS — the control switch `func_800DEC74`
   (incubus.c:855-906) routes every case to a HELPER fn, and the helpers write
   `model.anim.status = ANIM_STATUS(IncubusAnim_N, active)` directly — NOT the
   `Model_AnimStatusSet` call form the generator's ANIM_CALL regex matches
   (the double filter-gap). The four rows (verified live):
   - Control 2 -> `func_800DDDB0` (incubus.c:210-217):
     `stateStep == 0` gate -> `ANIM_STATUS(IncubusAnim_1, false)` = 1*2+0 = 2
   - Control 3 -> `func_800DDDD8` (:219-231): `ANIM_STATUS(IncubusAnim_2, false)`
     = 2*2+0 = 4 (plus `incubusProps.timer_E8 = Q12(0.0f)`)
   - Control 4 -> `func_800DDEEC` (:273-280): `ANIM_STATUS(IncubusAnim_4, false)`
     = 4*2+0 = 8
   - Control 5 -> `func_800DDF14` (:282-289): = 8
   ANIM_STATUS = `((animIdx << 1) | (isActive ? 1 : 0))` (anim.h:50-51, read
   live); IncubusAnim_1/2/4 = 1/2/4 (incubus.h:27-31, read live).
3. THE HONEST NO-MAPS — Incubus 12/13 (the death states, `func_800DEBA8`
   :815-840 / `func_800DEC38` :842-853) are GUARDED writes
   (`stateStep == 0 && anim.status != ANIM_STATUS(IncubusAnim_3, true)`) —
   conditional on anim HISTORY, not the entry one-shot a static table
   expresses: rows-off. Incubus 1 (idle), 10 (the fight start, `func_800DEA54`
   :760-767), 11 (the wait, `func_800DEAF4` :785-813) and the attack machines
   6/7/8 write NO anim. MonsterIncubator's ONLY anim write is Init's
   `Chara_AnimSet(chara, ANIM_STATUS(MonsterIncubatorAnim_2, false), 115)` at
   monster_incubator.c:468 (the :562/:911 hits are READS — verified by grep:
   exactly 1 write in the file).
4. THE TWIN-STATE SEMANTICS — the swap state is the ENGINE's dispatch-table
   write: it survives every sub-driver hand-off until the next
   func_800E9498/func_800E94AC fire. The walk therefore resets it at BOOT
   only (never per-segment); the case-0 restore re-writes the same default
   value at every finale entry (:5316).

## THE PORT (the R2 diff)

- `src/sh1_npc_enemy_state_map.h`: the four Incubus helper-dispatch rows
  (states 2/3/4/5 -> packed 2/4/8/8) + the honest no-maps (12/13 guarded,
  MonsterIncubator zero rows).
- `src/sh1_anm.h/.c`: `sh1_anm_incubator_twin_set(int monsterTwin)` + the
  twin consumers (the Chara_Incubator slot-spawn SEED resolution + the
  SetState resolution's controller-map consult) — fitted onto main's #1082
  spawn-seed API (kept main's form, additive only).
- `src/sh1_dms.c`: `Sh1DmsSemCtrlTwin` rows (`semCtrlTwinSwaps`), the
  `semCtrlTwinMonster` state (boot-only reset), the chain row switch cases
  17/18 (the 9498/94AC fires with the guard-class trace), `sem_ctrltwin_apply`,
  and the twin-aware `sem_setstate_apply` consult — coexisting with the #1118
  poison-leg arm placement.
- `tools/gen_cutscene_drivers.py` + `tools/gen_driver_semantics.py`: the
  `ctrlTwinSwaps` extraction (the walk-fn sweep finds func_800E7380's :7096 —
  the one corpus site; the :5454/:5504/:5316 sites are spawn-chain/master
  bodies the generator's classification does not sweep).
- `tools/tests/w192_default_spawn_harness.c` (+ the dms_dump/w156/w161/w181
  harness stubs: the twin extern joins their seam lists).
- Regenerated: `src/sh1_dms_dr_tab.h` + `tools/driver_semantics.json` (the
  canonical invocation; RAW-identical idempotence proven — the fresh regen
  equals the committed file byte-for-byte with the same paths).

## THE GATE + BATTERY

- `tools/tests/w208_spawnmap_test.py`: **25 PASS, 0 FAIL, 0 SKIP** — A the
  live decomp laws (11 checks), B the generated rows + the no-maps, C the
  wiring (the boot-only reset asserted by count), D the harness link.
- `driver_semantics_test.py`: 46 ok, 0 FAIL.
- `w207_arrows_test.py`: GATE PASSED (0 failures; the G E2E SKIP-disclosed —
  no ER03FD room GLB staged). NOTE the F4 leg is PROVENANCE-PATH-SENSITIVE:
  it byte-compares a fresh regen whose `decomp` key follows the gate's own
  path resolution — running via the work/silent-hill-decomp symlink writes a
  different key than the committed file's. The w206_incubus C1/C2 drift legs
  are the SAME class (normalized: byte-identical — proven). Both gates lack
  the #1051 normalization; a follow-up PR should carry it (the same fix
  driver_semantics_test #11 got in W206).
- Build: 0 warnings.

## THE HONEST REMAINS

- The :5454/:5504 arm sites + :5316 restore are MASTER/spawn-chain bodies
  the generator classifies outside the walk-fn sweep — only :7096 rides the
  rows today. The god-birth's no-vial arm therefore reaches the twin swap
  only via the master's own chain execution (the port's master chain rows);
  if a future audit finds the master's case-8 body unswept, THAT is the gap.
- The MonsterIncubator post-swap SetState still lands no anim row (the
  engine's own law — the Init seed is the only writer; #1082 covers it).
- The BOS chara GLB E2E (the live incubus walk) is fixture-blocked this
  session (the corpus re-rip queue).
