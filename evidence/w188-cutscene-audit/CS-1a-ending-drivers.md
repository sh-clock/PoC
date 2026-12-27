# CS-1a — Ending-family cutscene drivers audit (LAST3, LAST4, ENDAA, ENDBA, ENDAB, ENDBB)

Task: line-by-line accuracy audit of the ending-family cutscene drivers in
`src/maps/map7_s03/map7_s03_3.c` (decomp ground truth) vs the PoC port
(`tools/driver_semantics.json` rows + `src/sh1_dms_dr_tab.h` + walk in `src/sh1_dms.c`).

## Driver → decomp function mapping (verified)
| PoC driver | Decomp fn | Lines | Notes |
|---|---|---|---|
| LAST3 | func_800E514C | 6111–6588 | Kaufmann/hospital-roof part 1; called from master func_800E3390 case 3 (vial flag true) |
| LAST4 | func_800E62CC | 6601–7007 | called from func_800E3B6C case 1 (map event 8, flag 578→579); interleaves ENDAA/ENDBA DMS loads (case 38) |
| ENDAA | func_800E787C steps 0–16, 20–22, 31–35 | 7253–7650 | called from func_800E3C48 case 0 (flag 449 true) |
| ENDBA | func_800E86BC steps 0–3, 8–11 | 7660–7867 | called from func_800E3C48 case 0 (flag 449 false) |
| ENDAB | func_800E787C steps 17–19, 23–30 | 7253–7650 | same fn as ENDAA, D_800F4806 flips |
| ENDBB | func_800E86BC steps 4–7 | 7660–7867 | same fn as ENDBA |

DMS-index law (verified against decomp): D_800F4806=0 → FS_BUFFER_20, =1 → FS_BUFFER_18
(sampler `Map_CutsceneObjectsUpdate` reads D_800ED230[D_800F4806], map7_s03_3.c:5187–5254).

## Decomp ground truth — LAST3 (func_800E514C, steps 0..63+default)
Full read of lines 6111–6588 done (all cases):
- case 0: Fs_QueueWaitForEmpty; MapMsgAudioIdx=0; Dms_HeaderFixOffsets(FS_BUFFER_18); **D_800F4806=1**; timer=0; **modelLoad EndingKaufmann animDataIdx=2**; SetState PLAYER=51; SetState NPC1=19; Sfx_WithFlagsPlay(Sfx_Unk1670, &NPC1.pos, 0.785, None); light=0.7; **AnimFlagsSet(NPC1, 2) [=hide]** :6136; flags: clear 591, 592, 593, 575 / set 576; UpdateDaria=true; stepInc → 1
- case 1: Bgm_CrossfadeToTrack(Track29) [break]
- case 2: timerAdv(10, 0→12, clamp, auto)
- case 3: timerAdv(10, 13→37, clamp, auto)
- case 4: func_800E941C(); **slotSpawn EndingKaufmann NPC3**; UpdateKau=true; stepInc; break
- case 5: SetState NPC3=25; stepInc → 6
- case 6: timerAdv(10, 38→51, clamp, auto)
- case 7: timerAdv(10, 52→58, clamp, auto)
- case 8: timer=59; SetState NPC3=24; SetState NPC1=20; set 591; stepInc
- case 9: Msg(51)
- case 10: PlayToEnd(NPC1, 21); timerAdv(10, 60→78, clamp, NO-auto)
- case 11: SetState NPC1=22; stepInc
- case 12: Msg(57); timerAdv(10, 60→78, clamp, NO-auto)
- case 13: PlayToEnd(NPC3, 18); timerAdv(10, 79→100, clamp, auto)
- case 14: SetState NPC3=19; timer=101; stepInc
- case 15: Msg(61)
- case 16: SetState NPC1=23; light=0.6; clear 591; stepInc
- case 17: Msg(66); timerAdv(10, 102→116, clamp, NO-auto)
- case 18: timerAdv(10, 102→116, clamp, auto)
- case 19: **slotDespawn NPC1, NPC4**; UpdateMar=false; UpdateDaria=false; LmBufferAssign(1); **modelLoad Incubator animDataIdx=3**; SetState NPC3=20; light=0.7; stepInc
- case 20: timerAdv(10, 117→156, clamp, auto)
- case 21: UpdateBin=true; D_800F482C=Q12_ANGLE(-167.6); if (step!=18) clear 576; **Bgm_NewSongPlay(Track40)**; stepInc
- case 22: timerAdv(10, 157→193, clamp, auto)
- case 23: func_800E941C(); **slotSpawn Incubator NPC4**; **modelLoad BloodyIncubator animDataIdx=1**; stepInc
- case 24: timerAdv(7.5, 194→280, clamp, auto)
- case 25: if Fs_QueueChunksLoad() stepInc else break
- case 26: UpdateMar=true; func_800E941C(); **slotSpawn BloodyIncubator NPC5**; **AnimFlagsClear(NPC5, 2) [=show]** :6294; SetState NPC4=2; **TransparentSet(BloodyIncubator, false)** :6296; light=0.6; XaPreLoad(Sfx_XaAudio606); stepInc
- case 27: timerAdv(10, 281→313, NO-clamp, auto)
- case 28: stepInc; case 29: stepInc
- case 30: SD_Call(Sfx_XaAudio606); stepInc
- case 31: timerAdv(10, 281→320, clamp, NO-auto); if AudioStreamingCheck != XaPlaying stepInc [break]
- case 32: if AudioStreamingCheck != XaPlaying { timerAdv(10,281→320,clamp,NO-auto); break } stepInc
- case 33: func_800D7144(&g_WorldObject_Bin.position); func_800E1788(9); stepInc
- case 34: timer=321; Event_WaitTimer(1.0, false); UpdateBin=false; func_800D70EC(); break
- case 35: UpdateMar=false; **slotDespawn NPC4**; UpdateBar=true; **AnimFlagsSet(NPC5, 2) [=hide]** :6354; SetState NPC5=1; stepInc
- case 36: if AudioStreamingCheck == None { **modelLoad EndingDahlia animDataIdx=3**; stepInc } func_800D70EC(); timerAdv(10, 322→391, clamp, NO-auto)
- case 37: timerAdv(10, 322→391, clamp, auto); if (step!=37) SetState PLAYER=51
- case 38: if Fs_QueueChunksLoad() stepInc; light=0.7; timer=392
- case 39: Msg(68); set 591
- case 40: func_800E941C(); **slotSpawn EndingDahlia NPC1**; stepInc; break
- case 41: UpdateDaria=true; SetState NPC1=22; light=0.6; timer=393; stepInc
- case 42: Msg(70)
- case 43: SetState NPC3=22; light=0.7; UpdateDaria=false; **slotDespawn NPC1**; stepInc
- case 44: Msg(71); timerAdv(10, 394→417, clamp, NO-auto)
- case 45: **modelLoad LittleIncubus animDataIdx=3**; stepInc
- case 46: timerAdv(10, 394→417, clamp, auto)
- case 47: if Fs_QueueChunksLoad() stepInc [break]
- case 48: func_800E941C(); **slotSpawn LittleIncubus NPC0**; UpdateLitl=true; **TransparentSet(BloodyIncubator, true)** :6447; set 576; light=0.5; stepInc
- case 49: timerAdv(10, 418→498, clamp, auto); stepData[0]+=dt; **NPC5.timer_C6 += dt*1/16**; if stepData[0] > 0.3 { rand; pos=NPC0.pos+(0.2,-0.9,0.2); stepData[0] -= 0.2; -= RandInt(rand,0,0.1-1); func_8005F6B0(npcs, &pos, 8, 1) }
- case 50: **slotDespawn NPC5, NPC0**; UpdateLitl=false; UpdateBar=false; **modelLoad Incubus animDataIdx=1**; D_800F4813=1; SetState PLAYER=171; SetState NPC3=24; func_8005E70C(); light=0.7; stepInc
- case 51: timerAdv(10, 499→509, clamp, auto)
- case 52: func_800E941C(); **slotSpawn Incubus NPC2**; D_800F4813=2; UpdateBos=true; stepInc; break
- case 53: func_800DD9B0(&NPC2); **modelLoad EndingDahlia animDataIdx=3**; light=0.8; stepInc
- case 54: timerAdv(10, 510→539, clamp, auto)
- case 55: func_800E941C(); **slotSpawn EndingDahlia NPC1**; UpdateDaria=true; stepInc; break
- case 56: SetState PLAYER=51; SetState NPC1=28; light=0.9; **dmsLoad LAST4 → FS_BUFFER_20**; D_800F4816=0; stepInc
- case 57: timerAdv(10, 540→586, clamp, auto)
- case 58: timerAdv(10, 587→615, NO-clamp, auto); light=0.8
- case 59: func_800E1788(10); func_800DAD54(); func_800DB288(); stepInc
- case 60: timerAdv(10, 587→629, NO-clamp, auto)
- case 61: SetState NPC1=24; stepInc
- case 62: timerAdv(10, 587→730, clamp, auto)
- case 63: ScreenFadeCmd(Auto, true, 0, 0, false)
- default: steps[0]=0; **D_800F4805++**; slotDespawn NPC3, NPC1; UpdateKau=false; UpdateDaria=false; LmBufferAssign(6)
- post-switch: if 62<=step<64 func_800DB154(&g_NpcBoneCoords[HarryBone_Root])

(see CS-1a-poc-LAST3.json / others for the PoC row dumps)

---

# CS-1a AUDIT REPORT — full line-by-line verification (W188)

Repos: PoC /home/z/my-project/work/PoC (HEAD b76ce38a) vs decomp /home/z/my-project/work/silent-hill-decomp.
Every decomp cite below was read in full; every PoC cite below was read in full.

## 1. VERIFICATION PER DRIVER — rows vs decomp (all row families)

### LAST3 (func_800E514C, map7_s03_3.c:6111–6588) — 65 cases read in full
PoC rows (tools/driver_semantics.json drivers.LAST3 + compiled sh1_dms_dr_tab.h k_semCAnimFlags+35 count 3):
- animFlags 3/3 ✓ — :6136 set NPC1 (case 0, hide Dahlia), :6294 clear NPC5 (case 26, show BloodyIncubator), :6354 set NPC5 (case 35, hide). Steps/targets/polarity all correct.
- charaStates 19/19 ✓ (6129,6130,6168,6182,6183,6197,6211,6220,6243,6295,6355,6374,6401,6413,6485,6486,6528,6529,6559).
- spawns2 22/22 ✓ — modelLoad EndingKaufmann(2)@0, slotSpawn EndingKaufmann NPC3@4, slotDespawn NPC1+NPC4@19, modelLoad Incubator(3)@19, slotSpawn Incubator NPC4@23, modelLoad BloodyIncubator(1)@23, slotSpawn BloodyIncubator NPC5@26, slotDespawn NPC4@35, modelLoad EndingDahlia(3)@36, slotSpawn EndingDahlia NPC1@40, slotDespawn NPC1@43, modelLoad LittleIncubus(3)@45, slotSpawn LittleIncubus NPC0@48, slotDespawn NPC5+NPC0@50, modelLoad Incubus(1)@50, slotSpawn Incubus NPC2@52, modelLoad EndingDahlia(3)@53, slotSpawn EndingDahlia NPC1@55, slotDespawn NPC3+NPC1@default.
- charaTransparents 2/2 ✓ — :6296 (false), :6447 (true) with set flags 0/1 correct.
- timerC6s 1/1 ✓ — case 49 NPC5 grow rate 1/16 (0.0625).
- lightIntensities 12/12 ✓ (0.7/0.6/0.7/0.6/0.7/0.6/0.7/0.5/0.7/0.8/0.9/0.8 at the right steps).
- flagWrites 10/10 ✓ incl. the guarded case-21 clear of 576 (`if (steps[0] != 18)`).
- msgs 7/7 ✓ — msgIdx 51/57/61/66/68/70/71 + audioCmds array + the case-0 audioIdx reset (6121) captured.
- timerSteps 26/26 ✓ — every Event_CutsceneTimerAdvance's rate/from/to/clampToEnd/autoAdvance match (incl. case 24 rate 7.5, cases 27/58/60 clampToEnd=false, cases 10/12/17/31/32/36/44 autoAdvance=false).
- timerSets 6/6 ✓ (0/59/101/321/392/393). crossfades 1 + chain-law row ✓ (Track29@case 1; the case-6 master Track40 law-2 default row per W181). newSongs 1/1 ✓ (Track40@case 21, :6262).
- sfxCalls 1/1 ✓ (SD_Call(Sfx_XaAudio606) case 30) — but see MISSING-1 (the case-0 positional Sfx_WithFlagsPlay :6132).
- dmsLoads 1/1 ✓ (LAST4→FS_BUFFER_20 case 56, :6533). dmsIndexWrites 1/1 ✓ (case 0 = 1, :6125). machineSets 1/1 ✓ (default `++` :6572).
- stepInc 34/34 ✓ (exact case list). stepSet 0 ✓ (none in fn). stepReset 0 ✓.
- audioGates 3/3 ✓ (31 notXaPlaying, 32 playing, 36 none). awaitAnims 2/2 ✓ (10 NPC1:21, 13 NPC3:18). waits 1/1 ✓ (case 34 1.0 s).
- fades 1/1 ✓ (case 63 Auto/out/type0). bloodSplash 1/1 ✓ (case 49, size 8 type 1, NPC0-offset (0.2,-0.9,0.2) Q12, window 0.3). bloodClear 1/1 ✓ (case 50 func_8005E70C).
- falls 65/65 ✓ — every case's fall/break verdict matches the decomp switch (0,5,8,11,14,16,19,21,23,25,26,28,29,30,32,33,35,41,43,45,48,50,53,56,59,61 fall; the rest break).
- Empty families correct: charaClears/spawns/charaMaterialSets/fireStarts/fireKills/bloodPools/lensFlares/skipGates/songChanges/worldEnvPairs/rumbles/vibPlays/boneCams/camShifts/heroRotYs (no such decomp sites in this fn).

### LAST4 (func_800E62CC, :6601–7007) — 43 cases read in full
- animFlags 4/4 ✓ — :6667 clear NPC5 (case 7 show), :6683 set NPC5 (case 9 hide), :6845 clear NPC0 (case 33 show — SEE BUG-1: unguarded branch row), :6860 set NPC0 (case 34 hide).
- charaStates 17/17 ✓; spawns2 10/10 ✓ BUT the case-27 pair and the case-33 slotSpawn carry NO guard (SEE BUG-1/BUG-2); charaTransparents 4/4 ✓ (:6657 Incubus true, :6686 BI true, :6714 BI false, :6761 BI true); charaMaterialSets 1/1 ✓ (:6762 BloodyIncubator blendMode 0); timerC6s 3/3 ✓ (case 8 NPC2 grow 0.15, case 9 NPC5 set 0.751, case 10 NPC5 decay 0.25 — cap/floor law verified in walk sh1_dms.c:8456-8517).
- lightIntensities 1/1 ✓ (case 0 = 1.0); flagWrites 3/3 ✓ (592@9, 593@11, 593@29); timerSteps 21/21 ✓ (incl. case 6/20 clamp=false, case 15/23 autoAdvance=false); timerSets 1/1 ✓ (case 0 = 0).
- dmsLoads 2/2 ✓ with guards — case 38 ENDAA (guard `if (EventFlag_449)` → class 1, never fires in the flags-false default) / ENDBA (else → class 2, fires). Matches engine semantics for the resolved branch.
- dmsIndexWrites 1/1 ✓ (case 0 = 0); machineSets 1/1 ✓ (default `++` :6931); stepSet 1/1 ✓ (case 33 → 38, the JUMP law; the walk applies it sh1_dms.c:8083-8120 — its own comment cites this exact site).
- stepInc 21/21 ✓ (case 33's true-branch stepInc correctly never fires on the jump tick — the jump returns first). rumbles 1/1 ✓ (pre-switch `step>=12` Vibration_Rumble :6609).
- sfxCalls 7/7 ✓ (SD_Call 596@3, withFlagsMonoNoDist 1689@17/1688@27, stops 1689@27/1688@default, SD_Call 657@36, SD_Call(19) atExit@37). waits 1/1 ✓ (case 2 0.3 s). fades 1/1 ✓ (case 41 Auto/out/0). loadBranches 1/1 ✓.
- falls 43/43 ✓ (0,3,5,7,9,11,13,17,19,21,25,27,29,31,34,36,39 fall; rest break). Empty families correct.

### ENDAA (func_800E787C steps 1-16, 20-22, 31-35) + ENDAB (steps 17-19, 23-30) — fn read in full (:7253–7650)
- driverSteps ranges ✓ — ENDAA [0,16],[20,22],[31,99]; ENDAB [17,19],[23,30] — exactly the D_800F4806=1/=0 windows (writes at :7283,:7438,:7538 vs :7396,:7483). The interleaved twin-fn walk is implemented (sh1_dms_split_follow sh1_dms.c:3842-3864 + sh1_dms_split_enter + the dual-container sem_dmsidx_fire → sh1_dms_container_select :4584-4597).
- ENDAA: animFlags 4/4 ✓ (:7295 clear NPC5 c1, :7370 clear NPC5 c13, :7449 set PLAYER c20, :7555 set PLAYER c31); charaStates 11/11 ✓; spawns2 3/3 ✓ (modelLoad BloodyIncubator(5)@1, slotSpawn BloodyIncubator NPC5@13, slotDespawn NPC0@default); flagWrites 1/1 ✓ (575@13); timerSteps 10/10 ✓ (incl. case 2 clamp/no-auto, case 3 no-clamp/auto, case 33 no-clamp, case 35 clamp/no-auto); timerSets 3/3 ✓ (0@1, 155@20, 225@31); dmsIndexWrites 3/3 ✓; dmsLoads 1/1 ✓ (ENDAB→FS_BUFFER_20 @case 1, :7289 — the loading driver carries the row); machineSets 1/1 ✓; stepInc 12/12 ✓; fades 8/8 ✓ (incl. type-1 0.5 steps @11/@14, type-2 @34); audioGates 1/1 ✓ (case 13 class none, :7366); sfxCalls 8/8 ✓; crossfades 1/1 ✓ (Track35@case 0, :7276); worldEnvPairs 1/1 ✓ (9,9 @case 31, :7556); rumbles ✓ (1<=step<14).
- ENDAB: animFlags 3/3 ✓ (:7405 set NPC5 c17, :7423 clear PLAYER c17, :7494 clear PLAYER c23); charaStates 7/7 ✓ (the USA-branch SetState 51/5 rows at 17/23 are correct for the USA target); charaTransparents 1/1 ✓ (:7413 BI true); timerSteps 5/5 ✓ (cases 18,24,26,28,29 — 24/26 clamp=false per decomp); timerSets 2/2 ✓ (0@17, 61@23); dmsIndexWrites 2/2 ✓; stepInc 4/4 ✓ (17,23,25,27); fades 3/3 ✓ (19,23,30); sfxCalls 2/2 ✓ (stop 1689 + 1690 @27); worldEnvPairs 1/1 ✓ (9,9 @23).
- falls: ENDAA 11 fall / 14 break ✓; ENDAB 4 fall / 8 break ✓ — all match the switch.
- MISSING in this fn: the func_801E2ED8() stepInc GUARDS at ENDAA case 15 (:7385) and ENDBB case 7 (:7753) are carried only as guard TEXT (no `gated` flag, no audioGate row) — the walk fires those stepIncs immediately (see MISSING-2).

### ENDBA (func_800E86BC steps 0-3, 8-11) + ENDBB (steps 4-7) — fn read in full (:7660–7867)
- driverSteps ✓ — ENDBA [0,3],[8,99]; ENDBB [4,7] (writes :7692,:7760 = 1 vs :7721 = 0).
- ENDBA: animFlags 1 row in the compiled table (k_semCAnimFlags+13 = {8,0,1,PLAYER}) — the JSON's two #if/#else rows (:7773 USA+ / :7778 pre-USA, identical set PLAYER at case 8) dedup to one, semantically correct. charaStates 2/2 ✓ (PLAYER 176 @1/@8); spawns2 1/1 ✓ (slotDespawn NPC5 @case 8, :7761); charaTransparents 1/1 ✓ (BI true @case 1, :7706); timerSteps 3/3 ✓; timerSets 1/1 ✓ (161@8); dmsIndexWrites 2/2 ✓; dmsLoads 1/1 ✓ (ENDBB→FS_BUFFER_20 @case 1, :7690); machineSets 1/1 ✓; stepInc 3/3 ✓; fades: JSON 5 → compiled 4 (the two identical case-8 Start/false/0 rows :7775/:7784 dedup — benign); sfxCalls 3/3 ✓ (default stops 1688/1689/1690 :7811-7813); crossfades 1/1 ✓ (Track35@case 0, :7683); worldEnvPairs 2/2 ✓ ((17,17)@:7779 pre-USA + (9,9)@:7787 — both fire, final state (9,9) = the USA outcome, benign); rumbles ✓ (1<=step<6).
- ENDBB: animFlags 1/1 ✓ (:7736 clear PLAYER @case 4 — the show-Harry-for-the-burn row); charaStates 2/2 ✓ (PLAYER 51 USA-branch :7729 + NPC5 11 :7732); flagWrites 1/1 ✓ (575@case 4, :7738); timerSteps 1/1 ✓; timerSets 1/1 ✓ (0@4); dmsIndexWrites 1/1 ✓; stepInc 2/2 ✓ (4, 7 — the 7 guarded by func_801E2ED8, text-only); fades 1/1 ✓ (case 6); sfxCalls 3/3 ✓ (same default stops).
- falls: ENDBA {1,8,10} fall ✓; ENDBB {4} fall ✓.

### The master chain (func_800E3390/3B6C/3C48) — shared `chain` block (identical 23,056 bytes on all six drivers) verified row-by-row:
branches (5327/5343/5571) ✓, calls 10/10 ✓, crossfades (5365 Track40) ✓, dmsIndexWrites (5311/5402/5441) ✓, dmsLoads 4/4 ✓ (LAST12/LAST3/LAST4/LAST5 with vial guards), fades 4/4 ✓ (5352/5491/5510/5511), flagWrites 13/13 ✓, lensFlares (5275) ✓, loadBranches 5 ✓, machineSets 17/17 ✓ (incl. the skip-gate `= 5` pre-switch), machines 5 with MAP_EVENTS cites ✓, spawns2 6/6 ✓ (anmRestore@5317, slotDespawn ALL@5383, Incubus modelLoad+slotSpawn NPC2@5409/5415, Incubator modelLoad+slotSpawn NPC4@5447/5453), stepSets (5357) ✓, timerSets 4/4 ✓.

## 2. THE CULLING PATH — end-to-end verification (the "lack of culling" family)
- Engine: Model_AnimFlagsSet/Clear(&X.model, 2) = the AnimFlag_Visible draw gate; draw sites npc_main.c:362-365 (NPC) / game_sys_states.c:173-179 (player). All 10 sites in my six drivers have rows with the right step/slot/polarity (see §1) — 3 (LAST3) + 4 (LAST4) + 4 (ENDAA) + 3 (ENDAB) + 1 (ENDBA) + 1 (ENDBB) = 16 rows; decomp sites: 6136,6294,6354 / 6667,6683,6845,6860 / 7295,7370,7449,7555 / 7405,7423,7494 / 7773|7778 (dedup) / 7736. NO MISSING animFlag rows in this block.
- Walk: sem_animflag_fire (sh1_dms.c:5920-5966) fires per tick at step match → sh1_anm_npc_set_visible / sh1_anm_player_set_visible (sh1_anm.c:3833-3867) — flags |= / &= ~ AnmFlag_Visible on lower+upper. Fired from sem_enter_step:6635 (per-tick, engine case-rerun law) and sem_end:7250 (step -1 restore rows).
- Render: sh1_anm_item_hidden (sh1_anm.c:3872-3882) is CONSUMED by the main render path — render_frame's item loop, sh1_water.c:2909-2919 `if (sh1_anm_item_hidden(sc->item[i].vbase)) continue;` — the item span is skipped exactly like the engine's skipped WorldGfx_CharaDraw. ✓ The PoC's cull chain is complete and correctly wired.
- Conclusion for the reported "lack of culling in the LAST cutscenes": within MY six drivers every hide/show site is modeled and consumed. The culling-family defects I could confirm are NOT missing animFlag rows; they are (a) the un-guarded branch spawn/hide pair at LAST4 case 33 (BUG-1 — an extra character shown, the inverse defect), and (b) the missing g_Cutscene_Update* sampling gates (MISSING-3) which make frozen characters keep moving (motion where the engine freezes — perceived as wrong culling/choreography).

## 3. CONFIRMED BUGS (each traced both sides, every relevant line read)

### BUG-1 [CONFIRMED] LAST4 case 33's 449-branch spawn is compiled UNGUARDED → phantom EndingCybil in the whole Bad-ending (ENDBA/ENDBB) walk
- Decomp law: map7_s03_3.c:6838-6856 — `case 33: if (Savegame_EventFlagGet(EventFlag_449)) { func_800E941C(); func_800E9444(Chara_EndingCybil, g_SysWork.npcs); /*NPC0*/ g_Cutscene_UpdateSibyl = true; Model_AnimFlagsClear(&NPC_CHARA(0).model, 2); SysWork_StateStepIncrement(0); } else { SysWork_StateStepSet(0, 38); } break;` — on 449-false (Cybil dead) NO Cybil spawn; NPC0 stays empty for the rest of the chain (LAST12 fn1 spawns no NPC0; LAST4's else path jumps to 38; func_800E86BC never fills NPC0).
- PoC rows: tools/driver_semantics.json drivers.LAST4.spawns2 — `{"step": 33, "kind": "slotSpawn", "charaId": "Chara_EndingCybil", "slot": "NPC0", cite ":6842"}` — NO guard field; drivers.LAST4.animFlags — `{33, set=0 (show), NPC0}` also unguarded. Compiled: sh1_dms_dr_tab.h k_semCSpawns2 slice for LAST4 starts at +43 (10 rows); the case-33 slotSpawn is the compiled row k_semCSpawns2+48 = `{33, 0, 1, 0, NULL, "Chara_EndingCybil"}` and the show row is k_semCAnimFlags+40 = `{33, 0, 0, "NPC0"}`; the Sh1SemCSpawn2 struct (`:1036 { int16_t step, fnGroup; int8_t kind, slot; const char *swapStem; char chara[24]; }`) has NO guard field at all.
- Trace: the walk's step-33 tick runs sem_enter_step (sh1_dms.c:8071) BEFORE the JUMP law (:8083-8120). sem_enter_step's spawns2 fire loop (:6734-6748) matches step 33 unconditionally → sem_spawn2_fire kind 1 (:4659-4683) → semSlots[0]="EndingCybil" + sh1_anm_chara_slot_spawn("EndingCybil") (a live, drawn instance), and sem_animflag_fire (:5920) shows NPC0. THEN the jump row (class 2 — the else of the 449-if, per the walk's own comment at sh1_dms.c:8086-8092 documenting this exact site) re-points to 38 and returns. Cases 34-37 (which contain the engine's re-hide at :6860) never run. The walk's only reachable route resolution is all-flags-FALSE (sem_guard_pass :4604-4619, class 1 = "the flags-default reject"), so EVERY walk of LAST4 (direct arm or chain) takes the else — and carries the phantom visible Cybil in NPC0 into the ENDBA ending (ENDBA's dmsReads then seed NPC0=SIBYL and the instance samples + draws all ending long).
- Fix: add a guard field to Sh1SemCSpawn2 (+ the JSON rows: `guard: "if (Savegame_EventFlagGet(EventFlag_449)) {"` on the :6842 slotSpawn row and the :6845 animFlag row), thread it through sem_enter_step's fire loops via sem_guard_pass — or, minimally, generator-side: skip rows whose citation sits inside a class-1 (flag-TRUE) branch when the same case carries a class-2 stepSet jump to a later step.

### BUG-2 [CONFIRMED — minor] LAST4 case 27's 449-branch double modelLoad fires both legs
- Decomp: :6798-6808 — `if (EventFlag_449) func_800E9260(Chara_EndingCybil, 4); else func_800E9260(Chara_EndingKaufmann, 4);` — exactly one loads.
- PoC: drivers.LAST4.spawns2 has BOTH modelLoad rows at step 27 (:6803 EndingCybil, :6807 EndingKaufmann), both unguarded → sem_spawn2_fire kind 0 fires both: on the flags-false route the EndingCybil model is staged AND its SBL2↔SBL_LAST anm-swap window runs (sh1_anm_chara_anim_file_swap) — an extra model + a wrong anm-set swap the engine never performs on this route. Cosmetic-to-moderate (no slot spawn rides it in this case, but the row's swap re-points the EndingCybil row's instances).
- Fix: same guard mechanism as BUG-1 (guard `if (EventFlag_449)` on the :6803 row, `else` on :6807).

## 4. MISSING (decomp functionality with no PoC model)

### MISSING-1: LAST3 case 0's positional SFX — Sfx_WithFlagsPlay(Sfx_Unk1670, &NPC_CHARA(1).position, Q8_CLAMPED(0.785), SfxFlag_None), map7_s03_3.c:6132
- No row in ANY family: drivers.LAST3.sfxPoses = 0 rows, sfxCalls = 1 (the case-30 SD_Call only). The corpus-wide rule (sfxPoses = constant-position sites only; NPC-position sites unextracted — the only other instance is PARK's map6_s04_2.c:2526/2527) drops it. Fix: extend the extractor's sfxPoses to the &NPC_CHARA(n).position form (npc-relative position at fire time).

### MISSING-2: the ending credits-roll subsystem (func_801E2E28/func_801E2ED8/GameFs_StfRollBinLoad)
- Decomp: ENDAA case 10 GameFs_StfRollBinLoad (:7348), case 13 func_801E2E28(g_EndingIdx) (:7371), case 15 `if (func_801E2ED8()) stepInc` (:7385); ENDBA case 1 GameFs_StfRollBinLoad (:7705); ENDBB case 4 func_801E2E28 (:7740), case 7 `if (func_801E2ED8()) stepInc` (:7753); (also func_800E9AC8 :8327-8339 — another agent's). credits.c:17-110: per-ending XA (Sfx_XaAudio723-726) + the scroll-delay table; func_801E2ED8's state machine FIRES the ending credits XA (SD_Call at credits.c:88) and only then returns true.
- PoC: zero rows for func_801E2E28/GameFs_StfRollBinLoad anywhere (grep 0 hits); the two func_801E2ED8 mentions exist only as guard TEXT on the stepInc rows (ENDAA stepInc[8], ENDBB stepInc[1]) with NO `gated` flag — the walk fires those stepIncs immediately, so (a) the ending-specific credits MUSIC never plays, (b) ENDAA step 15/ENDBB step 7 do not hold for the credits-XA start, and (c) no credits text scroll is rendered.
- Fix: minimally, mark those two stepInc rows `gated: true` + add an sfxCalls row for the per-ending XA fired inside the gate (Sfx_XaAudio723 Good+ / 724 Good / 725 Bad+ / 726 Bad by g_EndingIdx); fully, port the stf_roll screen (sh1_glyph-side renderer).

### MISSING-3: the g_Cutscene_Update{Hero,Sibyl,Daria,Arsia,Kau,Mar,Bar,Litl,Bos} DMS sampling gates
- Decomp: Map_CutsceneObjectsUpdate (:5187-5254) samples each chara's DMS track ONLY while its Update* bool is set; the drivers flip the bools per case (my block: LAST3 :6144,:6162,:6238-6239,:6254,:6290,:6343,:6348,:6352,:6400,:6416,:6445,:6478-6479,:6501,:6522,:6577-6578; LAST4 :6682,:6693,:6748,:6764,:6844,:6865,:6911,:6927; ENDAA/AB :7401-7403,:7439-7441,:7485,:7490-7491,:7544-7546; ENDBA/BB :7693-7694,:7723-7724,:7766-7767).
- PoC: no rows, no walk state (grep for UpdateHero/UpdateBar/... = 0 hits in src/); sh1_chara_tick (sh1_anm.c:2606-2620) samples EVERY instance's dmsIdx every tick while timerQ12 >= 0.
- Divergent windows (engine FREEZES the actor; PoC keeps moving it): ENDAB steps 17-19 (PLAYER shown at :7423 but UpdateHero=false → engine holds the ENDAA pose; NPC0/Cybil frozen), ENDAA steps 23-30 (Sibyl+Hero off; engine freezes both while BAR drives NPC5), ENDBB steps 4-7 (PLAYER shown at :7736 with UpdateHero=false → frozen Harry during the burn; PoC moves him). This is the "incorrect culling/choreography of models in the LAST cutscenes" perception: actors keep animating/moving through windows the engine freezes them in.
- Fix: model the bools as walk state (a per-slot updateGate row family from the driver writes; gate the per-instance dmsIdx sampling on it in sh1_chara_tick), and the same for the master's writes (:5277-5287, :5418-5429, :5456-5467, :5475).

### MISSING-4: the Bin/Nu/Baby world objects + their DMS tracks + the held baby
- Decomp: Map_WorldObjectsInit (:8142-8161 — g_WorldObject_Bin "BIN_HIDE", Nu "NU_HIDE", Baby "BABY_HID"), Map_WorldObjectsUpdate (:8196-8213 — UpdateBin spins it by D_800F482C at dt/3.6, UpdateNu/UpdateBaby add them), the DMS "BIN"/"BABY" track reads (:5227-5234), LAST3 case 21 UpdateBin=true + D_800F482C=Q12_ANGLE(-167.6) (:6254-6255), case 33 func_800D7144(&g_WorldObject_Bin.position) (:6335), LAST4 case 13 WorldGfx_PlayerHeldItemSet(InvItemId_CutsceneBaby) (:6728) — Harry visibly carries the baby through steps 13-19.
- PoC: zero rows (grep BIN_HIDE/NU_HIDE/BABY_HID/CutsceneBaby/HeldItem = 0); sh1_worldobj.c only implements the map7_s01 ADOOR door; sh1_dms_worldobj_sample only matches "ADOOR". The god-birth's spinning bin and the held baby — both on screen for ~90 s of LAST3/LAST4 — do not exist in the PoC.
- Fix: extend k_dmsWorldObj/the worldobj runtime with the map7_s03 BIN/BABY entries (DMS-sampled TRS + the UpdateBin spin law), and add a heldItem row family (or a hardcoded Harry-attachment) for InvItemId_CutsceneBaby at LAST4 case 13 (off at case 19's func_8003D01C).

### MISSING-5: the map7_s03 ending fx tails (god-fx particles/flames/static + weather) and the func_800E1788 camera-mode machine
- Decomp: the D_800F4820-gated post-switch feeds — LAST4 :6935-7006 (D_800ED7E0[step] particle rows + rand flame func_800D7D74(0) + D_800F4830/func_800D8858 static states + func_800D71A4(32)), ENDAA/ENDAB :7605-7640 (D_800ED8EC + flames), ENDBA/ENDBB :7825-7866 (D_800ED984 + flames); LAST3 case 59 func_800DAD54()+func_800DB288() + steps 62-63 func_800DB154(&g_NpcBoneCoords[HarryBone_Root]) (:6549-6551, :6584-6587); pre-switch Particle_EnvironmentSet(2,127) + WeatherParticle_SystemUpdate at ENDAA step==31/>=31 (:7258-7266) and ENDBA step==8/>=8 (:7665-7673); the func_800E1788 camera-mode writes LAST3 :6336(9)/:6549(10), LAST4 :6658(11)/:6668(12)/:6691(13)/:6729(14)/:6751(15) selecting the func_800E1854 (:4621-4882) cinematic-camera/particle machine.
- PoC: only the LAST5/E7380 tail is ported (sh1_lightning.c's epilogue family + k_semLnHooks sh1_dms.c:6583-6602 — LAST12/LAST5 only). Zero rows/hook for the LAST3/LAST4/ENDAA/ENDBA tails, the camera-mode machine, or the ash/snow weather of the final scenes.
- (The WorldEnv_TransitionStart(17,17,S32,&D_800F483C,...) fog ramps — ENDAA :7452/:7463/:7468/:7557/:7564-7578, ENDBA :7788/:7793 — are likewise unmodeled; sh1_dms_dr_tab.h's own W172 comment marks the ramped family "a separate family" that was never built.)

### MISSING-6 (minor, corpus-wide): Sd_XaPreLoadAudioPreTaskAdd sites
- LAST3 :6300 (Sfx_XaAudio606), LAST4 :6642 (596), :6863 (657) — no XaPreLoad row exists anywhere in the corpus (0 grep hits). Harmless in the PoC's synchronous audio path, but the rows are absent.

## 5. REFUTED (checked, not bugs)
- ENDBA's duplicate animFlags rows :7773/:7778 (#if/#else twins) — deduped in the compiled table to one row (k_semCAnimFlags+13), idempotent set. REFUTED as a bug.
- ENDBA's duplicate case-8 fade rows :7775/:7784 and worldEnvPairs (17,17)+(9,9) at step 8 — deduped/last-wins; final state matches the USA outcome. REFUTED.
- LAST3's crossfade step -1 Track40 "law 2" row (the master's case-6 crossfade compiled onto LAST3's default) — documented W181 design (the engine's own already-active no-op); sem fires it as a no-op. REFUTED.
- The ENDAA/ENDAB/ENDBA/ENDBB interleaving — correctly modeled via driverSteps ranges + sh1_dms_split_follow/handoff + sh1_dms_container_select. REFUTED as a concern.
- The culling render path (sh1_anm_item_hidden consumed at render_frame sh1_water.c:2917) — present and correct. REFUTED as a gap.
- bloodSplash case 49's 'interval' model (fixed 0.3 s vs the engine's 0.2-0.3 s randomized window) — an approximation; the emitter-claiming/pos law matches; earlier waves' documented model. Not re-reported as a bug (noted only).

## 6. PR overlap note
I could not open PRs #802/#895/#896/#897/#925 from this sandbox. BUG-1/BUG-2 concern the spawns2/animFlags guard mechanism (not Npc_SfxPlay, which #802 drafts). MISSING-1..6 are extraction/runtime gaps I found no trace of in the repo (no TODO/comment covers them except the W172 "separate family" note for the fog ramps).

---

# VERDICT

## CORRECT (verified with evidence)
1. ALL 16 AnimFlag_Visible hide/show sites in the six drivers have correct rows (step/slot/polarity) — §1, §2. The user-visible "culling" mechanism itself (walk fire + instance flag + render item-span skip) is complete and correct.
2. All row families with decomp sites are 100% row-complete and value-correct for LAST3 (19 states/22 spawns2/26 timers/34 stepInc/65 falls/…), LAST4 (17/10/21/21/43/…), ENDAA (11/3/10/12/…), ENDAB (7/1/5/4/…), ENDBA (2/1/3/3/…), ENDBB (2/0/1/2/…) — §1. Every timerSteps row's rate/from/to/clamp/autoAdvance matches; every falls verdict matches; the guarded flagWrites carry their guards; the case-27/38/33 branch dmsLoads/stepSet rows carry working guard classes.
3. The interleaved ENDAA↔ENDAB / ENDBA↔ENDBB twin-fn walk (driverSteps + dmsIndexWrites + split-follow/container-select) and the shared master chain (branches/calls/flagWrites/machineSets/dmsLoads/spawns2/timerSets) are faithful, including the skip path and the vial/449 branch tables.
4. The timerC6 fade ramps (incl. the 0.751 odd value), charaTransparents/materialSets (BloodyIncubator/Incubus CLUT-STP + blend), bloodSplash/bloodClear of the Kaufmann scene, msgs (51/57/61/66/68/70/71 + audioCmds), BGM (Track29 crossfade, Track40 newSong, Track35 ends) — all verified correct.
5. ENDBA's #if/#else duplicate rows are safely deduped.

## BROKEN (fix required)
1. [CONFIRMED] LAST4 case-33 unguarded Cybil slotSpawn + show (map7_s03_3.c:6842/:6845 vs PoC k_semCSpawns2+43 row / k_semCAnimFlags+40 {33,0,0,NPC0}, fired at sh1_dms.c:6734-6748 + :6635 before the class-2 jump at :8083-8120) — phantom EndingCybil drawn through the whole 449-false (default) ending. Fix: guard field on Sh1SemCSpawn2/Sh1SemCAnimFlag (or extractor branch-skip for class-1-branch rows under a class-2 jump).
2. [CONFIRMED, minor] LAST4 case-27 both modelLoads fire (map7_s03_3.c:6803/:6807) — extra EndingCybil model + anm-swap window on the else route. Same fix.

## MISSING (no PoC model)
1. Sfx_Unk1670 positional SFX at LAST3 case 0 (map7_s03_3.c:6132) — one row absent.
2. The credits-roll subsystem (func_801E2E28/:7371/:7740, GameFs_StfRollBinLoad/:7348/:7705, func_801E2ED8 gates/:7385/:7753 incl. the per-ending credits XA Sfx_XaAudio723-726 and the hold at ENDAA 15/ENDBB 7).
3. The g_Cutscene_Update* DMS sampling gates (frozen-actor windows: ENDAB 17-19, ENDAA 23-30, ENDBB 4-7 + all the per-case bool writes) — actors keep moving where the engine freezes them.
4. The Bin/Nu/Baby world objects (the god-birth's spinning bin LAST3 21-34, the held baby LAST4 13-19) + BIN/BABY DMS tracks + D_800F482C spin law.
5. The ending fx tails (god-fx/flame/static feeds + the func_800E1788 camera-mode machine + the final scenes' weather/Particle_EnvironmentSet) and the WorldEnv_TransitionStart fog ramps.
6. Sd_XaPreLoadAudioPreTaskAdd rows (corpus-wide).

## Distance-to-accuracy for this block
Row-level accuracy of what IS modeled: very high — I found zero wrong constants, zero wrong steps, zero wrong slots across ~470 rows audited (the six drivers + the shared chain); the two CONFIRMED defects are both about BRANCH GUARDING of rows, not row content. Structural accuracy of the scenes end-to-end: moderate — the endings' visual identity beyond the character choreography (credits roll + music, frozen-actor windows, the bin/baby props, the fx/flame/weather tails, the fog ramps) is unmodeled, roughly 6 subsystems. Honest estimate: the driver-table layer of this block is ~97% faithful (2 guarded-row bugs in 470 rows); the full-scene fidelity of the six endings as a viewer experience is ~70-75% — the missing props/fx/credits families above account for the remaining gap, with BUG-1 (the phantom Cybil) the single most visible character-level defect.
