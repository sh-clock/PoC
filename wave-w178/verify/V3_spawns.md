# W178 / V3 — VERIFICATION: C2 spawn findings + C8-F17 ending attribution

Verifier: V3 (zero-trust re-verification, decomp-first). RESEARCH ONLY — no code changed.
Ground truth: `/home/z/my-project/repos/silent-hill-decomp`. Port: `/home/z/my-project/repos/PoC`.
Every cite below re-read in full this session. Verdict scale: CONFIRMED / REFUTED / NEEDS-AMENDMENT.

**The one law that reframes three findings (F1/F3/F7, and half of F17):** the engine's
*catch-up tails* — POOL1 cases 43–46 and the ending master's states 5–8 — are **skip-path
only**. Both drivers carry a pre-switch skip jump:

```c
map7_s03_3.c:5260-5266 (func_800E3390, pre-switch)
    if (Pad_ButtonClickedBind(skip) && D_800F4805 > 0 && D_800F4805 < 4)
    { D_800F4805 = 5; Savegame_EventFlagClear(EventFlag_576); SD_Call(19); }

map5_s02_2.c:503-506 (MapEvent_KaufmannBarFightCutscene, pre-switch)
    if (Pad_ButtonClickedBind(skip) && g_SysWork.sysStateSteps[0] >= 3 && g_SysWork.sysStateSteps[0] < 41)
    { SysWork_StateStepSet(0, 43); }
```

The master's normal path never passes 4: cases 0→1→2→3 (sub-driver), the case-3 sub-driver's
default writes `D_800F4805++` → **4, for which no case label exists** (map7_s03_3.c:5268-5522
has cases 0,1,2,3,5,6,7,8 + default) → the default restore stack. POOL1's normal path:
case 42 `SysWork_StateStepReset()` (:753) sets `sysStateSteps[0] = NO_VALUE` (**−1**,
types.h:44; game.h:506-513) → `switch(-1)` → default → END; cases 43–46 run only via the
skip jump. The port's own dr_tab.h comment already says it (sh1_dms_dr_tab.h:6030-6032:
"the skip-path states 5-8 carry rows that never fire in the headless default").

---

## F1 — the ending master's case-8 spawn family is dead code → **NEEDS-AMENDMENT**

### Confirmed half (the mechanics)
`sem_chain_row_fire` has exactly two call sites (grep exhausts):
- boot: `sh1_dms.c:4169-4173` — `if (r->step == 0 && r->guard == 0)` in `sh1_dms_chain_boot_rows`;
- last segment END: `sh1_dms.c:6471-6475` — `if (r->step == -1 && r->guard == 0)`.

No code path fires step 8 (or any other mid-state row). It is **the chain-rows-only-at-0/-1
law** — not a row-kind mismatch: `sem_chain_row_fire` (sh1_dms.c:4063-4155) has consumers
for every case-8 kind (0 dmsLoad, 1 timerSet, 2 dmsIndexWrite, 4 modelLoad, 5 slotSpawn,
6 slotDespawn-ALL, 14 machineSet). The walk's `semStep` is the *sub-driver's*
`sysStateSteps`, while chain rows' `step` is the *master's* `D_800F4805` — the walk never
advances a master state machine, so no firing site exists. The case-8 data is real
(sh1_dms_dr_tab.h:6106-6110; JSON `chain.spawns2` on all 9 ending entries) and dead.

### Refuted half (the behavior claim)
"On every ending path, the engine's master state 8 re-seeds the whole NPC table" — **false**.
Case 8 runs only via the skip pre-switch (above). On the normal path the engine **also
never runs case 8**; the god spawns come from the sub-drivers:
- no-vial: LAST12 sub-B case 7 `func_800E9260(Chara_Incubator,1)` (:5913) + case 21
  `func_800E9444(Chara_Incubator, &NPC_CHARA(4))` (:6007), Mar shown at case 25 (:6057-6059);
- vial: LAST3 (`func_800E514C`) cases 19/23/26/45/50/52 — Incubator NPC4 (:6271),
  LittleIncubus NPC0 (:6443), **Incubus NPC2 (:6481 load / :6498 spawn)**.

The port fires these: `driver_semantics.json` LAST12.spawns2 carries
`{step 7 modelLoad Chara_Incubator}` + `{step 21 slotSpawn NPC4}` (cites :5913/:6007) and
LAST3 carries the full vial set; **driver_semantics_test.py gates exactly these rows**
("LAST12's own rows: the Incubator MODEL LOAD + the GOD SLOT SPAWN", test lines ~664-672).
So "the port today plays LAST12→LAST5 **with the god spawn silently missing**" is refuted:
the god (Incubator/NPC4) spawns and shows in the port's walk.

Also amended: "the chain walk (segments LAST12-fg1→LAST5-fg0→LAST5-fg1)" is **not one walk**.
`k_semCChains` (dr_tab.h:6385-6394): LAST12 = armed, `segs+0, nSegs=1` (sub-B only);
LAST5 = armed, `segs+1, nSegs=2` ({70F0, 7380}). Two separate boots; the LAST12→LAST5
container-swap hand-off does *not* trigger (`sh1_dms_swap_handoff` requires the successor's
min step > the load row's step; LAST5's min step 0 ≤ 29, sh1_dms.c:3267-3305).

### What actually diverges (the amended finding)
1. The skip INPUT is unmodeled: the headless replay never presses skip, so even a faithful
   engine would not fire states 5–8. The step-8 rows are dead *by engine law too*; the port
   simply also lacks the skip-button law (guard class 4 rows never pass `sem_guard_pass`,
   sh1_dms.c:3898-3918 → default reject).
2. The master's default fires at the wrong point: engine = after the case-3 sub-driver
   (70F0/514C END, i.e., between the port's LAST5-fg0 and LAST5-fg1 segments); port = after
   the LAST segment (7380's END), approximating 3D18's default with the master's −1 rows.

### Minimal faithful fix spec
- Do NOT fire the step-8 rows unconditionally (that would despawn-ALL + double-spawn the god
  on paths where the engine does neither).
- Add a skip-path arm to the chain walker: a skip input (or a `--ending-skip` replay flag)
  that, while the master is "in states 1–3" (any segment before the last), jumps to the
  state-5 fade row (`{15,-2,5,...,4}` dr_tab.h:6088) and fires rows step 5→6→7→8 in order,
  honouring guards (with F2's fix: vial rows class 1, no-vial class 2, headless default
  takes the else = Incubator/68/LAST5). Rows already exist; only the firing path is new.
- Move/duplicate the master-default (−1) rows to the point between the LAST5-fg0 END and
  the LAST5-fg1 segment (the engine's master default runs before the boss fight, 7380 is a
  later event), or document the approximation in the chain's `law` field.

### Tests
Existing: `driver_semantics_test.py` §5/§7 (chain data + the case-8 rows present, the
god-birth rows), `container_swap_test.py` (ENDAA/ENDBA interleaved E2E),
`cutscene_clock_gate.py` (LAST12 17/18 audio gates, LAST5 timing 282.17),
`w161_animflag_numeric_test.py` (ending animFlags counts). New gate: a steptrace E2E that
boots LAST5 with the skip flag and asserts the log lines "master state 8:
func_800E9490(&NPC_CHARA(i)) — despawn ALL NPCs" + "func_800E9444(Chara_Incubator,
&NPC_CHARA(4))" + timer=68 (and, with F2 fixed, asserts NO Incubus lines in the headless
default).

---

## F2 — the case-8 god rows carry guard=0 → **CONFIRMED** (latent, skip-path)

### Verified decomp law (map7_s03_3.c:5380-5470, read in full)
```c
case 8:
    for (i = 0; i < ARRAY_SIZE(g_SysWork.npcs); i++) func_800E9490(&NPC_CHARA(i));  // :5381-5384
    if (Savegame_EventFlagGet(EventFlag_M5S03_KaufmannHasMotorcycleVial)) {          // :5386
        ... LAST3→BUF18 if !D_800F4815 (:5390); LAST4→BUF20 if !D_800F4816 (:5398);
        D_800F4806 = 1 (:5402);
        if (D_800F4813 != 2) { if (!D_800F4813) { WorldGfx_CharaLmBufferAssign(CHARA_FORCE_FREE_ALL);
            func_800E9260(Chara_Incubus, 1); } func_800E941C(); }                    // :5404-5413
        func_800E9444(Chara_Incubus, &NPC_CHARA(2)); func_800DD9B0(&NPC_CHARA(2));    // :5415-5416
        ... UpdateBos = true; g_Cutscene_Timer = Q12(670.0f);                          // :5428-5429
    } else {                                                                          // :5431
        ... LAST5→BUF18 if !D_800F4817 (:5435); D_800F4806 = 1 (:5441);
        if (D_800F4813 != 2) { if (!D_800F4813) { ...FREE_ALL; func_800E9260(Chara_Incubator, 1); }
            func_800E941C(); }                                                        // :5442-5451
        func_800E9444(Chara_Incubator, &NPC_CHARA(4)); func_800E9498();               // :5453-5454
        ... UpdateMar = true; g_Cutscene_Timer = Q12(68.0f); func_800DFB50(&NPC_CHARA(4)); // :5466-5469
    }
```
Order inside case 8: **despawn-ALL first**, then buffer loads, then D_800F4806=1, then the
god model load, then the slot spawn + controller handoff, then the Update-flag flip +
timer, then the common tail (`func_800D9394`, UpdateHero=true, PLAYER show :5477,
`Map_CutsceneObjectsUpdate()`, `D_800F4805=NO_VALUE`, lightning, fade-in).

### Verified port state
`sh1_dms_dr_tab.h:6107-6110` — all four god rows `guard 0`:
`{4,8,-2,"Chara_Incubus",…,0}`, `{5,8,2,"Chara_Incubus",…,0}`,
`{4,8,-2,"Chara_Incubator",…,0}`, `{5,8,4,"Chara_Incubator",…,0}`; while the sibling
case-8 rows carry the vial guards: timer 2744320 (=Q12(670)) guard **1**, timer 278528
(=Q12(68)) guard **2**, LAST3/LAST4 loads guard **1**, LAST5 load guard **2**
(dr_tab.h:6078-6083). The JSON `chain.spawns2` rows carry **no guard field at all**, and
the generator HARDCODES it: `gen_cutscene_drivers.py` ~:1565-1576, the spawns2
`crow.append({... "guard": 0})` (dmsLoads/timerSets use `guardcls(r.get("guard"))`).

### Consequence (confirmed as stated)
Wiring F1's skip path without this fix fires BOTH gods (Incubus NPC2 + Incubator NPC4).
Note the engine's model load is double-guarded (`D_800F4813 != 2` / `!D_800F4813` — the
"god already loaded" latch set by LAST3 :6483/:6500), while the slot spawn is unconditional
within the branch.

### Minimal faithful fix spec
1. Extractor (`gen_driver_semantics.py`): emit the guard on `chain.spawns2` rows from the
   enclosing `if (Savegame_EventFlagGet(...))` / `else` context — Incubus modelLoad+slotSpawn
   → `guard: vial-TRUE`, Incubator pair → `vial-FALSE`; slotDespawn-ALL and dmsIndexWrites
   stay unguarded (common body).
2. `gen_cutscene_drivers.py` spawns2 row: `"guard": guardcls(r.get("guard"))` instead of 0.
3. Optional fidelity: encode the `D_800F4813` latch (skip the case-8 modelLoad + 941C when
   the sub-driver already loaded the god) — as a guard class or a chain-law note.
4. Ordering constraint: despawn-ALL fires before any case-8 load/spawn (already true in row
   order).

### Tests
`driver_semantics_test.py`'s case-8 gate should be extended: the two Incubus rows carry
guard=vial-TRUE and the two Incubator rows guard=vial-FALSE (it currently only checks row
existence). New gate: with F1's skip E2E, assert exactly ONE "func_800E9444" line at state 8.

---

## F3 — POOL1 case-44 Mumbler re-spawn unguarded → **NEEDS-AMENDMENT**

### Verified decomp law (map5_s02_2.c:760-769, read in full)
```c
case 44:
    if (!D_800D94F4)
    {
        Chara_ProcessLoads();
        NPC_CHARA(0).model.charaId = Chara_Kaufmann;                    // :764 — the NPC0 write
        Chara_Spawn(Chara_Mumbler, 0, Q12(140.5f), Q12(23.0f), Q12_ANGLE(0.0f), 17);  // :765
        D_800D94F4 = 1;                                                  // :766
    }
    Chara_ModelCharaIdClear(&NPC_CHARA(0), 0, 0);                        // :769
```
`D_800D94F4` census: 0 at case 0 (:546), 1 at case 7 (:581), 2 at case 21 (:652), read at
:761/:778. So on the normal path (case 7 ran) the case-44 body is a no-op except the
NPC0 clear (already empty since case 35's clear). CONFIRMED: the spawn + the NPC0=Kaufmann
write are **skip-path-only** (see the header law: skip during steps 3–40 jumps to 43; on the
skip path cases 6/7 never ran, so D_800D94F4 is still 0 and the tail re-creates Kaufmann +
the Mumbler). Also confirmed: the engine's normal path **ends at case 42** (`SysWork_
StateStepReset()` → NO_VALUE(−1) → default :800-824, which does NOT clear NPC1 — the
Mumbler stays live into gameplay).

### Verified port state
- Data divergence CONFIRMED: `driver_semantics.json` POOL1.spawns carries BOTH
  `{step 7 spawn Chara_Mumbler}` and `{step 44 spawn Chara_Mumbler}` — the step-44 row has
  no guard/skip field; the NPC0=Kaufmann write is unmodeled; the case-44 charaClear (npc 0)
  is present.
- **But the walk never fires it**: POOL1's compiled entry carries the stepReset row
  `{step 42}` (JSON `stepReset`), and the walk's terminal form ends the walk when it enters
  a stepReset step (sh1_dms.c:6404-6409, `sem_step_in(p, p->semStepReset, ...)`; POOL1
  step 42 has no wait/exit-call to hold it). Steps 43/44/46 (fades, the spawn, the clear)
  are **dead data in the port** — mirroring the engine, where they are skip-only.
  Therefore "the port spawns two Mumblers on the normal path" is REFUTED, and the POOL1 E2E
  (`pool1_statusdec_test.py`, FOGPOC_CUTTRACE walk) does **not** show a double spawn.
- Latent landmine (re-derived, worth recording): if a future skip law walks step 44, the
  current row order would be harmful — the walk fires spawns before clears inside
  `sem_enter_step` (sh1_dms.c:5510 vs :5621), so the unguarded spawn would take the first
  free slot (0, freed at case 35) and the same-step npc-0 clear would then read
  `semSlots[0]="Mumbler"` and call `sh1_anm_chara_slot_despawn("Mumbler")` — despawning
  the LIVE Mumbler (engine: Mumbler survives). The render layer itself never doubles
  (`sh1_anm_chara_slot_spawn` is per-host, sh1_anm.c:4386-4444 — "already staged" no-op).

### Minimal faithful fix spec
1. Tag the step-44 spawn row with the skip-path class (the D_800D94F4==0 latch == "case 7
   never ran" == the skip tail) — same guard family as the ending master's state-5-8 rows.
2. Model the `NPC_CHARA(0).model.charaId = Chara_Kaufmann` write (:764) as a skip-path
   slot-seed row (a new op or a slotSpawn-without-instance class) so the following npc-0
   clear despawns Kaufmann, never the Mumbler.
3. If/when a skip input exists: jump `sysStateSteps` 3..40 → 43 (the pre-switch law
   :503-506) and walk 43→46→default.
4. New gate: POOL1 E2E asserts the walk's last step is 42 (the reset terminal) and that no
   "step 44: Chara_Spawn" steptrace line exists on the normal path; with a skip flag, assert
   the Mumbler line fires exactly once and NPC0 holds "Kaufmann" at the clear.

### Tests
Existing: `pool1_statusdec_test.py` (the real POOL1 walk, currently asserts only the
step-12 decrement — extend as above); `w170_kind0_spawn_test.py` (the kind-0 staging law).

---

## F7 — the master's case-8 PLAYER show missing from the chain animFlags → **CONFIRMED** (latent, LOW)

Engine: `Model_AnimFlagsSet(&PLAYER_CHARA().model, 2);` at map7_s03_3.c:5477 (case-8 common
tail, after `g_Cutscene_UpdateHero = true;` :5475). Port: the chain data carries **no
animFlags class at all** — verified key list of `LAST12.chain` / all 9 ending entries:
`branches, calls, crossfades, dmsIndexWrites, dmsLoads, dmsTable, event, fades, flagWrites,
law, lensFlares, lightIntensities, loadBranches, machine, machineSets, machines, master,
masterCite, skip, spawns2, stepSets, timerSets` (no `animFlags`). The 26 sub-driver sites
are covered (w161_animflag_numeric_test.py counts: LAST12 6, LAST3 3, LAST4 4, LAST5 1 …).

Impact as claimed: idempotent on both flag paths (PLAYER last shown at sub-A's default
:5831; sub-B never hides him) — and, per the F1 amendment, doubly latent because case 8 is
skip-only. **Fix spec**: add a chain `animFlags` row class (kind: animFlag, step 8, target
PLAYER, set 1) emitted by the generator alongside spawns2, fired by `sem_chain_row_fire`
through the existing `Model_AnimFlagsSet` twin (`sh1_anm.c`'s W155 gate); extend the w161
counts table by 1 master row. New gate: the skip E2E (F1) asserts the PLAYER-show trace at
master state 8.

---

## F17 — ending-family fn↔DMS attribution → **NEEDS-AMENDMENT** (severity DOWNGRADED)

### The engine's true ending chain (re-traced end-to-end this session)
Map events (map7_s03/map_events.c, MAP_EVENTS[13]) — the engine plays the ending as
**event-gated segments around an unmodelable boss fight**:
- **[7]** no requiredFlag → `func_800E3390` (the master): case 0 boot (LAST12.DMS→BUF20
  :5307); case 1/2 sub-A(449)/sub-B; case 3 `vial ? func_800E514C (LAST3, samples BUF18,
  D_800F4806=1 :6123-6125) : func_800E70F0 (LAST5 part 1, samples BUF18 :7015-7017)`;
  sub-driver default → D_800F4805=4 → **default :5493-5522** = the restore + the boss
  handoff: `vial ? func_800DD9D4(&NPC_CHARA(2)) : (func_800E9498() + func_800DFB74(&NPC_CHARA(4)))`
  + flag 577.
- **[8]** requires **EventFlag_578** (the Incubus' death — sole writer incubus.c:833) →
  `func_800E3B6C` → `func_800E62CC` = **LAST4.DMS** (samples BUF20, D_800F4806=0 :6615-6617;
  its case 38 queues **ENDAA→BUF18 (:6899, 449) / ENDBA→BUF18 (:6903)**).
- **[9]** requires 579 (=[8] complete) → FMV → 580.
- **[10]** requires 580 → `func_800E3C48` → `449 ? func_800E787C (samples ENDAA BUF18 +
  queues ENDAB→BUF20 :7281-7289) : func_800E86BC (samples ENDBA BUF18 + queues ENDBB→BUF20
  :7690)` — the interleaved ENDAA/ENDAB and ENDBA/ENDBB players (D_800F4806 flips
  :7396/:7438/:7483/:7538, :7721/:7760).
- **[11]** requires **EventFlag_582** (the MonsterIncubator's death — sole writer
  monster_incubator.c:514) → `func_800E3D18` → case 1 `func_800E7380` (D_800F4806=1 :7095 →
  samples BUF18; timer 69→301; msgs 82/84/86/87/90 with the D_800ED898 set; EndingCybil(5)
  load :7134; NPC4 despawn :7157; case 11 queues **ENDC→BUF20 only if 449** :7177-7180),
  case 2 sets 584 (449) / 586 (else) → **[2]** `func_800E3E84` → `func_800E8D20` = **ENDC.DMS**
  (samples BUF20, D_800F4806=0 :7891-7893; PLAYER SetState 173/172 :7933/:7947, hide/show
  :7901/:7942, msg 98) or **[4]** FMV.

### The decisive exclusivity law (REFUTES the finding's engine trace)
[8]–[10] and [11] are **mutually exclusive by path**. 578's only writer is the Incubus
controller; 582's only writer is the MonsterIncubator controller; `charaUpdateFuncs
[Chara_Incubator]` is swapped to `MonsterIncubator_Update` **only** by `func_800E9498`
(:8092-8095) — called at master case 8 no-vial (:5454) and master default no-vial (:5504).
On the vial path the swap never runs (case 0's `func_800E94AC` set `Incubator_Update`
:5316), so 582 can never be set → [11]/7380/ENDC **never play on vial paths**, and
[8]–[10] never play on no-vial paths. `map7_s03_3.c:8215` states the same idiom:
`if (flag577 && !flag578 && !flag582)` (the boss-fight window).
Therefore the claim "func_800E7380 runs in map event [11] AFTER the ENDAA/ENDBA players
[event [10]] and samples BUF18 = ENDAA/ENDBA part 2" is **wrong**: on the only paths where
7380 runs (no-vial), nothing has overwritten BUF18 since sub-B case 29 queued
**LAST5.DMS→BUF18** (:6089), so **7380 samples LAST5.DMS part 2 (timer 69–301)** — exactly
the port's own attribution. The port's own data agrees: cutscene_anim_status.json's LAST5
rows carry 7380's PLAYER SetStates at `at=69` (:7098) and `at=201` (:7155).

### Confirmed parts (the data-integrity core)
1. `room_cutscene_table.json` + `driver_semantics.json` carry the CORRECT sampler
   attribution (verified row by row): ENDAA→787C, ENDAB→787C, ENDBA→**86BC**, ENDBB→86BC,
   ENDC→**8D20**, LAST4→62CC, LAST5→{70F0, 7380}, LAST12→{3F30, 4714}, LAST3→514C.
2. `tools/cutscene_anim_status.json` is the stale vintage: **ENDBA→func_800E62CC** with 7
   rows byte-identical to LAST4's (cites :6621-6831 — 62CC's own sites), and
   **ENDC→func_800E7380 with 0 rows** ("no PLAYER SetState commands" — false even for 7380,
   which has SetState 51 :7098 and 162 :7155, correctly filed under LAST5). ENDC's real
   rows (8D20's PLAYER 173/172 + NPC0 26/25/28 + hide/show) are missing entirely.
3. This leaks into the build: `gen_cutscene_drivers.py:73/:112-116` reads the anim JSON and
   emits `Sh1DmsTabAnim` schedules — ENDC's compiled PLAYER anim-status schedule is EMPTY
   and ENDBA's carries LAST4's statuses (the legacy-tab fallback surface).
4. `A1_driver_states.md` ending rows are load-site-attributed: line 617 calls 62CC the
   "ENDAA/ENDBA driver" (it loads ENDAA/ENDBA at case 38 but samples LAST4), line 619
   calls 7380 "ENDC" (it loads ENDC at case 11; the sampler is 8D20, itself labeled
   "ENDC-part2 / UFO ending finale" line 622). A1's detail columns + line 649 do carry the
   full D_800F4806 sampler law, but the fn labels mislead — the correction note is due.
5. The gate law is real and unmodeled: [8] ← 578 (incubus.c:833), [11] ← 582
   (monster_incubator.c:514); the port's chain branches carry only 449/vial (dr_tab.h:
   6046-6074). Also confirmed: the W2a fnGroups-append rule (gen_cutscene_drivers.py
   ~:1519-1524) concatenates 7380 after 70F0 because both fnGroups are "sequential" — the
   engine's edge (582 + the boss fight) between them is not modeled.

### Severity call
**Downgrade from "the port plays the WRONG ENDING content".** The default (flags-FALSE =
no-vial) walk plays sub-B → 70F0 → 7380 = the engine's no-vial sequence with the correct
content and the correct DMS attribution; what is missing is the boss-fight gap (unmodelable
gameplay) and the ENDC tail. The wrong-content exposure is (a) the stale anim-status rows
(now feeding compiled fallback schedules), (b) any future vial/449 replay (the vial family
LAST3/LAST4/ENDAA/AB/ENDBA/BB chains are armed=0 and never walked). Data-integrity bug:
HIGH for the JSONs/doc; playback: MEDIUM.

### Minimal faithful fix spec
1. Regenerate `cutscene_anim_status.json` from the current room_cutscene_table sampler
   attribution: ENDBA ← 86BC's ENDBA-stretch rows (its cases 1–3, e.g. PLAYER 176 :7687 —
   currently under ENDBB, which itself keeps only its cases 4+ stretch, per the F10
   per-case sampler convention); ENDC ← 8D20's rows (PLAYER 173 @ case 5 :7933, 172 @
   case 8 :7947, npcSetStates NPC0 26/25/28 :7915/:7932/:7948, PLAYER hide/show
   :7901/:7942); ENDC.driver = func_800E8D20. LAST5's own 7380-carried rows stay (they are
   correct).
2. Add a cross-JSON consistency gate: for every ending-family DMS, cutscene_anim_status
   `.driver`(s) ⊆ room_cutscene_table `driver` set (would have caught both ENDBA and ENDC).
3. Model the gate law in the chain data: add the 578/582 boss-death flags as guard classes
   (e.g. 7/8) on the [8]-family and [11]-family rows/segments, and the 449-gated ENDC tail
   as a successor segment of the no-vial+449 path (engine order: 7380 END → [2] 8D20).
   Keep the default LAST5 walk (content-correct); document the boss-fight gap in `chain.law`.
4. Correct A1_driver_states.md lines 617/619/622 (62CC = the LAST4 player that *queues*
   ENDAA/ENDBA; 7380 = the LAST5-part-2 player that *queues* ENDC; 8D20 = the ENDC player).
5. Note in the W178 record that F17's "engine truth" trace (7380-after-[10]) is amended per
   the exclusivity law above.

### Tests
Existing: `driver_semantics_test.py` §5 (the chain graph, branches, case-8 rows),
`container_swap_test.py` (ENDAA/ENDBA interleaved E2E — the 787C/86BC two-buffer walk),
`cutscene_clock_gate.py` (ending walk steps/timing), `cutscene_animstatus_gate_test.py`
(anim-status row statuses — needs the new attribution-consistency section).
New gates: (i) the cross-JSON attribution check (spec item 2); (ii) an ENDC E2E that boots
ENDC.DMS and asserts 8D20's PLAYER SetState trace (173 @ case 5) — impossible today
(empty schedule) and green after the regeneration.

---

## F8 — ending per-actor DMS-sample gating (g_Cutscene_Update*) → **CONFIRMED**

### Verified decomp law (map7_s03_3.c:5187-5254, read in full)
`Map_CutsceneObjectsUpdate` samples each actor's DMS TRS only while its flag is set:
`if (g_Cutscene_UpdateHero) Dms_CharacterTransformGet(&PLAYER_CHARA()…, "HERO", …, D_800ED230[D_800F4806]);`
and likewise Sibyl→NPC0, Daria→NPC1, Arsia→NPC2, Kau→NPC3, Mar→NPC4, Bar→NPC5,
Litl→NPC0, Bos→NPC2, **Bin→g_WorldObject_Bin (:5227-5230), Baby→g_WorldObject_Baby
(:5231-5234)**; then the camera + "LIGHT"/"L_INT" (ungated). Flag-write census re-verified:
master case 0 all-off-but-Nu (:5277-5287); case 8 flips all off + Bos(vial)/Mar(no-vial)
(:5418-5428/:5456-5466); sub-B sets Arsia/Daria (:5857-5858), clears Daria (:6003),
Arsia/Nu (:6045-6046), sets Mar (:6057), clears Arsia (:6079); 62CC Bar (:6682), Bos
(:6693), Sibyl (:6844), Bar (:6865), Kau (:6911/:6927). The flags gate TRS sampling, not
the draw (an unsampled actor holds its last pose and still renders until its
slot-despawn/visible-clear).

### Verified port state
`sh1_chara_bind_dms` (sh1_anm.c:3290-3320) pairs every DMS entry to its actor
unconditionally at load ("MAR"→MonsterIncubator, "BAR"→BloodyIncubator, "LITL"→
LittleIncubus, "BOS"→Incubus, sh1_anm.c:1723-1726) and there is no Update-flag emulation
anywhere (grep for g_Cutscene_Update* over PoC src: only the explanatory comment at
sh1_anm.c:1708-1712). Net effect as claimed: actors keep DMS-animating through the
engine's freeze windows (e.g. the god's MAR track drives NPC4 from walk start instead of
from case 25's UpdateMar=true) — a wrong-motion artifact, not a cull.

### Minimal faithful fix spec
Add a per-actor sample-gate to the semantics schema: a `dmsSampleGates` row class
{step, target ("HERO"/"SIBYL"/…/"BIN"/"BABY"), on/off} extracted from every
`g_Cutscene_Update* = true/false` write (the census above; ~30 sites in map7_s03_3.c),
consumed by the walk's per-tick sampler (the `dmsIdx` pairing stays; the gate only
freezes/resumes TRS reads — the actor keeps rendering). Ordering: the gate flips fire at
step entry like animFlags; the master's case-8 flip rides F1's skip path. The SetState rows
are unaffected (the engine fires them regardless of the sample gate).

### Tests
New gate: a LAST5 E2E asserting the MAR track's first TRS write to NPC4 lands at case 25's
timer window (≈232+) rather than at timer 0; a LAST12 E2E asserting Daria freezes after
case 21's gate-off. Existing: `driver_semantics_test.py` (would carry the new row class),
`cutscene_clock_gate.py` (ending walk landmarks).

---

## Summary table

| Finding | Verdict | One-line fix |
|---|---|---|
| C2-F1 case-8 dead code | NEEDS-AMENDMENT | rows are dead by ENGINE law (skip-path only) — add the skip input path + fix the master-default firing point; do NOT fire step-8 unconditionally |
| C2-F2 god rows guard=0 | CONFIRMED | extractor emits chain.spawns2 guards; generator `guardcls(...)`; Incubus→1, Incubator→2 |
| C2-F3 POOL1 case-44 | NEEDS-AMENDMENT | row is dead data (walk ends at the step-42 reset; engine 43–46 = skip tail); add the skip guard + the NPC0=Kaufmann seed row |
| C2-F7 PLAYER show :5477 | CONFIRMED | add a chain animFlags row class (step 8, PLAYER, set) |
| C8-F17 ending attribution | NEEDS-AMENDMENT | regenerate cutscene_anim_status.json (ENDBA←86BC, ENDC←8D20), add the cross-JSON gate, model the 578/582 boss-death gates + the ENDC tail; the "7380 = ENDAA/ENDBA part 2" trace is refuted (path-exclusive events); default-walk content is CORRECT — severity downgraded to data-integrity HIGH / playback MEDIUM |
| C2-F8 Update-flag gating | CONFIRMED | add a dmsSampleGates row class (~30 sites) + walk-side TRS freeze |
