# W206 seedadv — DERIVED LAWS (verbatim decomp cites, all verified live)

## 1. THE fc48 SEED SPLIT (the seed applied only at Model_AnimStatusKeyframeSet sites)
- include/bodyprog/chara/model.h:129-136 `Model_AnimStatusKeyframeSet(model, animIdx, isActive, animInfos, offset)`
  macro: if stateStep==0: anim.status=ANIM_STATUS(animIdx,isActive); stateStep++; **anim.time=Q12(animInfos[ANIM_STATUS+off].startKeyframeIdx); anim.keyframeIdx=startKeyframeIdx** (THE SEED).
- model.h:144-151 `Model_AnimStatusSet(model, animIdx, isActive)` inline: if stateStep==0: status+stateStep ONLY (NO seed — keeps the live pose/continue).
- lisa.c:138-145 THE SPLIT: LisaControl_5 -> KeyframeSet(LisaAnim_1,true,INFOS,0) [SEEDED]; LisaControl_20 -> Set(LisaAnim_1,true) [NOT SEEDED].
- cybil.c:253 CybilControl_10 -> Model_AnimStatusSet(CybilAnim_11, true) [NOT SEEDED, active]. cybil.c:154 KeyframeSet(CybilAnim_21,false,CYBIL_ANIM_INFOS,1) [SEEDED with offset 1 — reads infos[status+1].startKeyframeIdx].
- PORT DEFECT: src/sh1_anm.c:4890 sh1_anm_npc_set_status ALWAYS seeds when ai->startKeyframeIdx != ANM_NO_VALUE — wrong for the Set-only control rows (Lisa 20, Cybil 10). k_npcStateMap has no seed column; gen_npc_state_map.py ANIM_CALL matches both forms without recording which.
- 58 KeyframeSet(,true,) sites vs the Set-only actives: lisa.c:144, cybil.c:253 (the ONLY two active unseeded rows).

## 2. THE CONTROL-STATE AUTO-ADVANCE
- lisa.c:155-163 LisaControl_7: `Model_AnimStatusSet(LisaAnim_4,false)` then EVERY TICK `if (lisa->model.anim.keyframeIdx == 72) { controlState = LisaControl_20; stateStep = 0; }` (LisaAnim_4 PlayOnce range 59..72 — the lisa.h:63+ table comment).
- PORT DEFECT: no auto-advance exists; Lisa fired at map3_s04_2.c:335 (control 7) freezes at kf 72 (PlayOnce self-links at end) instead of blending into LisaAnim_1 (status 3, UNSEEDED — lisa.c:144).
- puppet_nurse.c:113-142 (PuppetNurse_Init): charPalette=(stateStep-1)%3; stateStepDiv3=(stateStep-1)/3; charaQuery=stateStepDiv3/3; switch: case0->PuppetNurseControl_11, case1->Control_10, case2->Control_9; ALL: stateStep=0, anim.time=Q12(459), keyframeIdx=459, then :162-165 status=ANIM_STATUS(PuppetNurseAnim_17,false)=34. THE SPAWN SEED (kf 459). ANM_SPAWN_SEEDS in sh1_anm.c has NO PuppetNurse row.
- Nurse controllers' per-frame auto-advances (enemy AI): Control1 :392-396, Control2 :419-423, Control6_7 :627-631, Control8 :677-689 (status==ANIM_STATUS(PuppetNurseAnim_18,false) -> control 9 etc.) — combat path, not cutscene.

## 3. THE NPC AnimLock/Unlock/Reset (pose freeze)
- events_util.c:97-171 Event_CharaAnimCmdExecute: AnimLock -> g_MapOverlayHdr.charaAnimLock(chara); AnimUnlock -> charaAnimUnlock; AnimReset(player) -> playerAnimUnlock+playerAnimReset; AnimReset(NPC) -> charaControlStateReset.
- chara_util.c:72-85 Chara_AnimLock: `flags &= ~AnimFlag_Unlocked`; Chara_AnimUnlock: `|= AnimFlag_Unlocked`. chara_util.c:67-70 Chara_ControlStateReset: resetControlState=true (consumed by Chara_AnimStateReset chara.h:272-280: controlState=0, stateStep=0).
- anim.c:17-29 Anim_TimestepGet: returns 0 when !(flags & AnimFlag_Unlocked) -> THE POSE FREEZE (time stops; bones still update — anim.c:267/332/387/451 gate `Unlocked||Visible`).
- THE 6 CORPUS ROWS (all NPC_CHARA(0)): map4_s04_2.c:498 lock / :503 unlock (HSPTL5 func_800D23E4, Lisa, steps 2/3); map6_s04_2.c:2263 lock / :2268 unlock + :2273 AwaitAnimEnd (func_800E2950 — NOT in cutscene_anim_status.json, no player rows); map7_s03_3.c:5753 lock / :5761 unlock (func_800E3F30 = the LAST12 prelude per gen_chara_voice_table.py:344+, steps 2/4).
- PORT DEFECT: k_semCAnimFlags = the AnimFlag_Visible family ONLY (player + NPC targets, 8 rows HALLWAY/SIP); NO NPC AnimLock rows; the player lock family exists (sh1_dms.c:6673-6681 kinds 4/5). anm_timestep_get (sh1_anm.c:328-331) already honors AnmFlag_Unlocked.

## Corpus facts
- Lisa SetState fired: 5,7,8,9,11,12,13,21,17,18,6,10 (map3_s04_2.c:311/335/380, map4_s04_2.c:342/492/516/543/581/597, map7_s01_2.c:293/309/334/426/1806, map7_s02_2.c:429/443/560/956). Control 20 never driver-fired — only reachable via the 7@72 auto-advance.
- NURSE1 npcSetStates: 5,17,18; NURSE2: 6 (map7_s01_2.c) — Lisa rows, NOT nurse. Nurses spawn via Chara_SpawnFlagsSet(16,...) map7_s01_2.c:2602-2610.
- map7_s03 finale: func_800E3F30 (LAST12 prelude) NPC0=EndingCybil SetState 21@step1, lock@2, unlock@4.
- glbs_all: 0 NURSE/SIBYL/LISA GLBs staged -> E2E fixture-blocked.

## Implementation state (if interrupted)
- Branch w206-seedadv created (HEAD da8e4346).
- PLANNED: (a) gen_npc_state_map.py seed column + regen; (b) sh1_anm_npc_set_status seed param; sh1_dms consumers pass row->seed; (c) ANM_NPC_AUTOADV table {Lisa,7,72,20} tick hook (unseeded write); ANM_SPAWN_SEEDS + PuppetNurse/PuppetDoctor (34, kf459, any stateStep); (d) NPC lock rows table + sh1_anm_npc_set_unlock(charaName,set) + fire next to sem_animflag_fire (sh1_dms.c:8222).
