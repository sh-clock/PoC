# W220 — enemy SFX + enemy spawns inside cutscenes (audit block)

Agent: W220 enemy-SFX/spawn auditor (report reconstructed from the agent's
completed census — its final file-write did not land; every cite below was
verified by the agent at the decomp lines).

Scope: every SFX key-on and every NPC/WorldObject spawn fired from the 44-DMS
driver state machines (the `driver` field of tools/cutscene_audio_table.json).
Out of scope: per-room ambience beds, XA dialogue lengths, the 7 dynamic-position
sfxPos rows already covered by OPEN PR #1162 (branch w218-sfxpos-dynamic,
commit 6c12153 + gate 5d3fd08).

## Ground-truth census (decomp sites, verbatim)

### Dynamic-position rows — #1162-COVERED (do not re-report)
- AMUSE1 case 8 map6_s04_2.c:2526-2527 Sfx_Unk1625/1624 @ &NPC_CHARA(1).position vol 32
- AMUSE1 cases 10/12/14 :2533/:2548/:2561 Sfx_Unk1624 tail (Sfx_WithFalloffAndPitchPlay)
- NURSE2 map7_s01_2.c:465/475 + map7_s02_2.c:600/610 Sfx_DoorOpen/CloseM7S01 @ &g_WorldObject_Door.position
- LAST3 case 0 map7_s03_3.c:6132 Sfx_Unk1670 @ &NPC_CHARA(1).position
#1162 adds these with the sfxPos Dyn class + npcSlot/adoor resolvers
(sh1_dms.c:7895-7933 sem_sfxpos_row_fire — verified present on pristine main).

### Driver-body SFX census (static literal class)
CAFE2  map0_s01_events.c:689/702/703 Sfx_Unk1373/1374/1375 @ D_800CCA34/D_800CCA58 Q8(0.5)
CAFE   map0_s01_events.c:421 Sfx_Unk1357 (case 47)
LOCKER map1_s01.c:901/902/949/958/966/967 Sfx_Unk1437/1436/1448/1449/1446/1364
CHRC   map2_s01_2.c:434/442 Sfx_DoorOpen/CloseM2S01
HP1F03 map3_s00_2.c:149/412/420 Sfx_DoorClose0/DoorOpen0/DoorClose0
HSPTL2 map3_s06_2.c:203/208 + :331 Sfx_DoorOpen0/DoorClose0/DoorClose0
HSPTL5 map4_s04_2.c:487/605/614 Sfx_DoorClose0/DoorOpen0/DoorClose0
AQSH1  map4_s01_2.c:408/417 Sfx_DoorOpen0/DoorClose0 (fn-local soundPos macro)
POOL1  map5_s02_2.c:730/738 Sfx_DoorOpen0/DoorClose0
GARAGE1 map5_s03_2.c:343/356/427/503 Sfx_Unk1597/1596/1595/1595
SIP    map6_s01_2.c:340/350/448/457/508/516 Sfx_Unk1604/1605/1609/1610/1604/1605
HSPTL6 map7_s00_2.c:255/264 Sfx_DoorOpen0/DoorClose0 (+ per-frame :361 1640 tail)
KITCHEN1 map7_s02_2.c:1454 Sfx_Unk1667 (bloodsucker shadow case 0)
DRIVR  map7_s01_2.c:1694/1715/1729 + map7_s02_2.c:2780/2801/2815 Sfx_Unk1656/1655
END-family: LAST4 :6750/:6811, ENDAA :7304/:7318/:7319/:7328/:7360/:7522
  Sfx_Unk1688/1689/1690/1694/1695; ENDBA/ENDBB/ENDC default-clause Sd_SfxStop(1688/1689/1690)
  map7_s03_3.c:7811-7813
XA rows: CAFE :305, NURSE1 :326/:460, KITCHEN1 :1554, LAST12 :5968, LAST3 :6314,
  LAST4 :6647/:6878, LAST5 :7104, ENDAA :7330; control rows Sfx_RadioInterferenceLoop/
  StaticLoop CAFE2 :589/:590, Sfx_Unk1522 HSPTL3/2/RSU, Sfx_Unk1599 RSU, Sfx_Unk1467
  UFO1-5, Sfx_Unk1540 AQRM :863, Sfx_Unk1640 HSPTL6 :162, Sfx_Unk1668 KITCHEN1 :1501,
  Sfx_Unk1611/1613/1612 UFO5

### Driver-body SPAWN census
OPEN Chara_Cheryl (map0_s00_2.c:129/222) | CAFE Chara_Cybil + case-48 clears + loads
Chara_AirScreamer | LOCKER Chara_Cat | CHRC Chara_Dahlia | HP1F03 Chara_Kaufmann |
HSPTL2/3/4/5 Chara_Dahlia/Chara_Lisa | AQSH1/AQRM Chara_Cybil | DWSTWY Chara_Alessa |
POOL1 Chara_Kaufmann + Chara_Mumbler + case-44 RE-spawn | GARAGE1 Chara_Kaufmann |
SIP Chara_Cybil+Dahlia | PARK Chara_MonsterCybil | AMUSE1 Chara_Parasite |
AMUSE2/2B Chara_Flauros + Dahlia | LOOKAR Chara_Alessa x2 | HSPTL6 Chara_Lisa |
NURSE1 Chara_Lisa + Chara_BloodyLisa (cases 19 AND 24) | NURSE2 Chara_BloodyLisa at
PLAYER position | HALLWAY GhostChildAlessa + Dahlia | HIDDEN1 GhostDoctor x2 + Dahlia +
Kaufmann | KITCHEN1 Chara_Bloodsucker (spawnFlags 64, stateStep 17) | LAST12 chain:
func_800E3390 cases 1/6 Chara_Incubus/Incubator 9260+9444 on the MASTER; func_800E3F30
case 0 EndingCybil/Alessa/EndingDahlia; func_800E4714 Alessa/Incubator/despawns | LAST3
EndingKaufmann/Incubator/BloodyIncubator/EndingDahlia/LittleIncubus/Incubus 7+7 | LAST4
BloodyIncubator/EndingCybil/EndingKaufmann | LAST5 EndingCybil + despawns | ENDAA/AB/BA/
BB/ENDC BloodyIncubator/EndingCybil families | UFO1-5 ufoSpawn emitters

## Port coverage matrix (summary — full per-driver dump in the agent's session record)

VERBATIM: CAFE2/CAFE/LOCKER/CHRC/HP1F03 (BIN-resolved posSource)/HSPTL5/AQSH1/
AQRM/POOL1/GARAGE1/SIP/HSPTL6/KITCHEN1/DRIVR/LAST4/LAST5/END*/UFO SFX rows; ALL spawn
families incl. CAFE AirScreamer case 48, POOL1 Mumbler RE-spawn case 44, NURSE2
player-position BloodyLisa, KITCHEN1 Bloodsucker spawnFlags 64, the ending spawns2 sets
(16-22 rows each, charaId/slot/step exact).

## Confirmed bugs

### BUG-1 (DIVERGED — the one NEW non-#1162 finding that survived verification)
HSPTL2's three door SFX ride ONLY the bed timeline (cutscene_audio_table.json), not the
walk — quadruple divergence. decomp map3_s06_2.c:202-210 (case 6) + :328-336 (case 28):
Sfx_WithFlagsPlay(Sfx_DoorOpen0/Close0, &D_800D26F8, Q8(0.5f), SfxFlag_None) x4.
- (a) `at` times keyed on DMS seconds (0.3/1.6/199.6) while the engine fires on the
  per-STEP elapsed accumulator reset at case 5 (D_800D2738=0 at map3_s06_2.c:190);
- (b) case-28's 199.6 s DMS time maps to different wall-time under the 6.0/13.5/10.0
  rate windows than the engine's 0.6-s-after-the-message;
- (c) the posSource &D_800D26F8 resolves position nowhere on the bed path (no x/y/z row);
- (d) volume carried but no position → default/no-attenuation path.
Not a false positive: driver_semantics.json HSPTL2 sfxPoses == 0; sh1_dms_dr_tab.h HSPTL2
row `k_semCSfxPos + 18, 0` — while every other door cutscene (CHRC/HSPTL5/AQSH1/POOL1/
HSPTL6) carries the same sites as sfxPoses rows. Root cause: those files call with
inline Q12_VECTOR3 literals; HSPTL2 passes an extern VECTOR3 — the extractor's pattern
matches literals only. FIX: resolve D_800D26F8's bytes from MAP3_S06.BIN (VA 0x800D26F8
minus the overlay base) and emit the three sfxPoses rows (steps 6/6/28, stepData-relative
offsets), mirroring the HP1F03 W120 posSource law (MAP3_S00.BIN:0x8FB8 precedent).

### BUG-2 (UNRESOLVED candidate — the LAST12 master case-6 tail)
The god-birth staging fires from func_800E3390 (the MASTER dispatcher, cases 1/6), not
the sub-driver fns driver_semantics.json indexes. sh1_dms.c:6300-6340 implements the
master's case-8-row branches + the func_800E9498 twin (cites map7_s03_3.c:5415-5416/
:5454/:8092-8095) — the master-chain IS ported; the OPEN question is whether the
master case-6 ELSE branch's func_800E9498() + func_800DFB74(&NPC_CHARA(4)) at
map7_s03_3.c:5504-5505 also ride the chain rows. One live follow-up.

## Ruled-out suspects (verified at the cited lines)
1. "no runtime SdVoKeyOn dispatch" (A4_audio_stack.md:120-122) — STALE: sh1_audio.c:2575
   sh1_audio_sfx_play/:2720 _at/:2776 _at_world exist; the walk fires through them.
2. KITCHEN1 XaAudio635 missing — NOT a driver-sfxCalls row; fires off the W187
   hero-anim-clock cap row (sh1_dms_dr_tab.h:1049; events[] at 96.0) — present.
3. END-family SFX stops missing — present as sfxCalls "stop" rows (form stop, step -1).
4. "the bed timeline is dead data" — NO: sh1_audio_cutscene_arm (:5565+) arms g_csAt,
   sh1_audio_cutscene_tick (:6445-6479) fires.
5. UFO SFX 1467 + emitters — full row coverage both families.
6. "Chara spawns missing" — every census site maps 1:1 into spawns[] rows.
7. MonsterIncubator cull (#1163) + finale god-birth (#1136/#1138) — carried in the
   spawns2 machinery.

## Open questions
1. BUG-2's master-case-6 tail (above).
2. HSPTL2's D_800D26F8 bytes — needs MAP3_S06.BIN staged + overlay base constant
   confirmed before emitting the fix rows.
3. AMUSE1's Sfx_WithFalloffAndPitchPlay tails — #1162's own out-of-corpus note.
