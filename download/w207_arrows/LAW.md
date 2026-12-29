# W207 ARROWS — THE CONTROLLER-ARM ROWS (the derived law, verbatim-grounded)

## THE FIVE HELPERS (the arm writes)
- func_800DD9B0 (incubus.c:26-37): if controlState != None -> controlState = IncubusControl_2, stateStep = 0; ELSE stateStep = 2 (the INIT-seed form: Incubus_Init at controlState None reads stateStep != 0 -> controlState = stateStep, stateStep = 0 — incubus.c:103-108).
- func_800DD9D4 (incubus.c:39-50): -> IncubusControl_10 (else stateStep = 10).
- func_800DD9F8 (incubus.c:52-63): -> IncubusControl_3 (else stateStep = 3).
- func_800DFB50 (monster_incubator.c:404-415): if controlState != 0 -> controlState = 4, stateStep = 0; ELSE stateStep = 4 (MonsterIncubator_Init:457-466 reads stateStep).
- func_800DFB74 (monster_incubator.c:417-428): -> controlState = 2 (else stateStep = 2).

## THE CALL SITES (map7_s03_3.c)
- :5416 func_800DD9B0(&NPC_CHARA(2)) — master func_800E3390 case 8 VIAL leg (the skip-path boss spawn; Incubus loads at :5409/:5415, g_Cutscene_UpdateBos = true, timer 670).
- :5469 func_800DFB50(&NPC_CHARA(4)) — master case 8 NO-VIAL leg (Incubator spawn :5453, func_800E9498 :5454, timer 68).
- :5500 func_800DD9D4(&NPC_CHARA(2)) — master `default:` VIAL leg (the cutscene-END boss init).
- :5505 func_800DFB74(&NPC_CHARA(4)) — master `default:` NO-VIAL leg (after func_800E9498 :5504).
- :6507 func_800DD9B0(&NPC_CHARA(2)) — func_800E514C (LAST3) case 53: the EndingDahlia load :6508 + light 0.8. The engine walk (vial TRUE) reaches case 53; control -> 2 -> func_800DDDB0 -> anim.status = ANIM_STATUS(IncubusAnim_1, false) = 2.
- :6648 func_800DD9F8(&NPC_CHARA(2)) — func_800E62CC (LAST4) case 3 (after SD_Call(XaAudio596)); control -> 3 -> func_800DDDD8 -> ANIM_STATUS(IncubusAnim_2, false) = 4 (the egg-laying pose).

## WHAT THE CONTROL STATES DRIVE (the consumers)
Incubus_Update (incubus.c:1036-1061) runs the switch (func_800DEC74 :855-906) EVERY tick:
- control 2 -> func_800DDDB0 (:210-217): stateStep==0 -> anim.status = ANIM_STATUS(IncubusAnim_1,false) [=2]; stateStep++ — RAW status write (NOT Model_AnimStatusSet/KeyframeSet => NO seed, the #1077 fc48 split: status-only).
- control 3 -> func_800DDDD8 (:219-271): stateStep==0 -> anim.status = ANIM_STATUS(IncubusAnim_2,false) [=4] + timer_E8 = 0; then the 1.5/2.5/3.5/4.5s stateStep ladder; at status == ANIM_STATUS(IncubusAnim_4,false)=8 -> control = 5.
- control 10 -> func_800DEA54 (:760-767): hands STRAIGHT to control 11 (func_800DEAF4, timer-gated walk-toward) — NO anim write at entry (the honest no-map).
MonsterIncubator_Update (monster_incubator.c:974+): control 2 -> func_800E0528 (:819-846, timer ladder, NO anim write); control 4 -> func_800DFEF0 (:554-567, NO anim write at entry) — BOTH no-map (the controller's own runtime owns the anim; the port prints the honest no-map, writes the control word).

## THE PORT MAPPING
- NPC2 = "BOS" = Incubus (sh1_anm.c:1843 ANM_DMS_NAMES); NPC4 = "MAR" = MonsterIncubator (:1840).
- The state map needs Incubus rows: control 2 -> status 2 (seedFrom -1, status-only), control 3 -> status 4 (seedFrom -1). "incubus" is in npc_state_map.json's skipped list ("no controlState switch" — the case bodies dispatch to helper fns).
- MonsterIncubator: NO map rows possible (no anim writes at entry) — the control word only.
- The 4 master-site rows are vial-flag-guarded (both legs); the headless flags-FALSE default fires the NO-VIAL legs (DFB74 at the master default; DFB50 never — case 8 else is the skip path).
- The fn-body rows: LAST3 case 53 (step 53), LAST4 case 3 (step 3) — fire at the step entry (sem_setstate_apply precedent).

## FILES
- gen_driver_semantics.py: CALL_PATTERNS["charaArm"] + sweep row + entry list + fold (the crossfade law-2 precedent at :5736-5795).
- gen_cutscene_drivers.py: Sh1SemCCharaArm struct + emit + driver field.
- sh1_dms.c: sem_charaarm_fire + wiring.
- sh1_npc_enemy_state_map.h: the Incubus 2/3 rows (the W130 supplement class).

## THE IMPLEMENTATION (w207-arrows branch)
- tools/gen_driver_semantics.py: the "charaArm" family (CALL_PATTERNS + CHARA_ARM_LAW + the sweep emit + the entry "charaArms" field + the build_chain collection + the master-default law-2 fold onto the vial-branch driver — the crossfade precedent, flag-matched).
- tools/gen_cutscene_drivers.py: the Sh1SemCCharaArm struct {step, fnGroup, control, status, target, chara} + k_semCCharaArms + the driver-index field nCharaArms/charaArms.
- src/sh1_dms.c: sem_charaarm_fire (the control word via sh1_anm_npc_set_control_state — the W187 law, unconditional; the status via sh1_anm_npc_set_status_seed(chara, status, -1) — the #1077 fc48 split, status-only: the incubus case bodies write the RAW anim.status, not the Model_AnimStatus*Set macros) + the slot re-attribution + the two fire sites (sem_enter_step at the step entry; sem_end for the -1 law-2 fold rows).
- THE ROWS (regenerated): LAST3 {step 53, DD9B0, NPC2, ctl 2, status 2} + {step -1, DD9D4, ctl 10, law 2 — the master-default vial fold}; LAST4 {step 3, DD9F8, NPC2, ctl 3, status 4}. The chain carries the 4 master rows (case-8 DD9B0/DFB50 + default DD9D4/DFB74) as data.
- The Incubus state-map: NOT added to k_npcStateMap/k_npcEnemyStateMap — the arm rows carry their own law (control 2 -> status 2, control 3 -> status 4, the RAW-write status-only form); the no-map arms (10, the incubator's 2/4) fire the control word only (the honest no-map — the engine's runtime owns the anim).

## REMAINS (the honest tail)
- The master's case-8 skip-path arms (DD9B0 vial / DFB50 no-vial, map7_s03_3.c:5416/:5469) + the no-vial default arm (DFB74 :5505): chain DATA only — the port's default replay never walks the master's case 8 (the skip path) and the no-vial LAST5 chain ends at its own default (the master's default never runs there; the incubator boss init rides the sibling LAST5 agent's spawn/birth machinery).
- The corpus GLB E2E (BOS.glb staged) — glbs_chara is empty; the gate carries the recorded spec (the w206 pattern).
