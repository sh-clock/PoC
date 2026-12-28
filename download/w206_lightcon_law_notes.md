# W206-LIGHTCON — the lightsets pose family: verified law notes (live decomp reads, 2026-12-29)

## THE LAW (all cites verified live this session)

1. SHARED LIGH/L_IN UPDATER — Map_CutsceneObjectsUpdate (map7_s03_3.c:5189-5252):
   gate g_Cutscene_Timer >= Q12(0.0f); Dms_CharacterTransformGet(&g_SysWork.lightPosition,...,"LIGHT",...) +
   Dms_CharacterTransformGet(&D_800F47D8,...,"L_INT",...); then
   lightRotation.vx = -ratan2(dy, Math_Vector2MagCalcSafeQ6(dx,dz)); .vy = ratan2(dx,dz); .vz = Q12_ANGLE(0).
   (Math_Vector2MagCalcSafeQ6 = Q6_TO_Q12(SquareRoot0(SQUARE(Q12_TO_Q6(x))+SQUARE(Q12_TO_Q6(z)))) — math.h:184-185.
   Port already has the verbatim twin dms_vec2_mag + sh1_dms_light_aim, sh1_dms.c:12297-12328.)
2. AQRM LOCAL DMS LIGHT BLOCK (map4_s01_2.c:1097-1103): same aim form, gated sysStateSteps[0] >= 21,
   timer3 (Q12(217) set at case 21 :1013).
3. THE 8 FIXED-POSE ROWS (verified verbatim):
   - HSPTL6 case 0 (map7_s00_2.c:149-150): pos Q12(18.7,-1.9,-137.8) = {76595,-7782,-564428}; rot Q12_ANGLE(-34,-100,0) = {-386,-1137,0}
   - HSPTL6 case 18 (:251-253): pos Q12(16.3,-1.55,-138.6) = {66764,-6348,-567705}; rot Q12_ANGLE(-18,65,0) = {-204,739,0}
   - AQRM fn2 case 0 (map4_s01_2.c:839-852): sharedData field_20=0xB04B0, field_24=0x132CE; pos (0xB04B0, Q12(-2.0)=-8192, 0x132CE+Q12(1.5)=80281); rot Q12_ANGLE(-90,0,0) = {-1024,0,0}
   - AQRM fn2 case 9 (:949-950): pos Q12(178.8,0,62.8) = {732364,0,257228}; rot Q12_ANGLE(30,-90,0) = {341,-1024,0}
   - AQRM fn2 case 21 (:1009-1010): pos Q12(175.9,-1,22.8) = {720486,-4096,93388}; rot Q12_ANGLE(0,60,0) = {0,682,0} — the engine's own DEAD row (the >= 21 DMS block overwrites within one driver call)
   - HSPTL4 case 0 (map4_s04_2.c:322-324): pos Q12(57,-3,141.8) = {233472,-12288,580812}; rot Q12_ANGLE(-90,0,0) via SetSVectorFastSum = {-1024,0,0}
   - HSPTL3 case 0 (map3_s04_2.c:296-298): pos Q12(58.34,-1.93,141.8) = {238960,-7905,580812}; rot Q12_ANGLE(-15,-177,0) = {-170,-2013,0}
   - SQSU case 0 (map4_s01_2.c:1176-1182): pos Q12(19.6,2,62) = {80281,8192,253952}; rot Q12_ANGLE(90,0,0) = {1024,0,0}
4. AMUSE1 FINALE ORBIT (map6_s04_2.c:2670-2698, post-switch, steps 22..27, EVERY tick):
   posX = FP_FROM(Math_Sin(D_800ED5B6 - Q12(0.2188)) * Q12(4.8), Q12_SHIFT) + Q12(20.0)
   pos = (posX, Q12(-1.0), FP_FROM(Math_Cos(D_800ED5B6 - Q12(0.2188)) * Q12(4.8)) + Q12(100.0))
   rot = (Q12_ANGLE(-39.4), D_800ED5B6 + Q12_ANGLE(182.9), Q12_ANGLE(0.0))   [NOT normalized]
   Q12(0.2188)=896, Q12(4.8)=19660, cx=81920, cy=-4096, cz=409600, rotX=-448, rotYOff=2080 (q3_12)
   (The CAMERA half :2687-2691 radius 5.2/3.7 lag -0.172 is the scripted-cameras family — already ported.)
5. ORBIT STATE (q3_12 angle D_800ED5B6, base rate D_800EBA30, extra rate D_800ED5B4):
   - PARK (MapEvent_CutsceneCybilDeath) case 0 (:2309-2310): D_800EBA30=0; D_800ED5B6=0
   - AMUSE1 (func_800E3244) case 0 (:2453-2454): D_800EBA30=0; D_800ED5B6=0
   - AMUSE1 case 21 (:2612): D_800ED5B4 = -0x7A (= -122 q3_12/s)
   - boot (:3419/:3424): D_800ED5B4=0; D_800ED5B6=0
6. ORBIT UPDATE func_800E636C (map6_s04_2.c:3531-3551), called every game frame from
   Map_WorldObjectsUpdate (:3469, cell (0,2) arm; game_sys_states.c:137-139 calls updateWorldObjects),
   gate: !EventFlag_443 || EventFlag_467 (both true during AMUSE1 chain 11->12 and PARK's event 10
   predecessors... AMUSE1 is event 11 [448->449], PARK/CybilDeath is event 10 [470->447]; 443 set by
   func_800E219C's end (:2109) i.e. AFTER AMUSE1's OWN event 6 [442->443]; 467 set at func_800E219C end :2114):
   - D_800ED5B6 += Q12_MULT_PRECISE(g_DeltaTime, D_800EBA30)   [ (s64)a*b >> 12 ]
   - D_800ED5B6  = Q12_ANGLE_NORM_U(Q12_MULT_PRECISE(g_DeltaTime, D_800ED5B4) + D_800ED5B6)  [ & 4095 ]
   - base-rate ramp: controlState==1 -> health>0 ? -=50 : +=50, CLAMP(-455,0); else CLAMP(-227,0) arm.
     During AMUSE1/PARK cutscenes NPC health is NO_VALUE (=-1) -> +=50 -> clamped at 0 => BASE STAYS 0,
     so the finale rate is the extra term alone: -122 q3_12/s. (W201 record's claim VERIFIED by the code read.)
   - g_DeltaTime: q19_12 seconds (screen/data.h:117, data.c:66), TIMESTEP at cutscene tick = the 136-Q12 step
     (Q12(1/30) = 136; the dms-light-aim harness's "engine's 136-Q12 tick step").
7. RENDER CARRIERS (engine): g_SysWork.lightPosition/lightRotation read by Gfx_FlashlightPositionUpdate's
   NULL-bone branch (bodyprog_80055028.c:254-259) + func_8003F4DC Custom branch (effects.c:528-569):
   dir vy=-sin(vx), vz=cos(vx)cos(vy), vx=cos(vx)sin(vy) (verify exact form in effects.c before wiring).

## W205 board note ("extraction verified... building the consumer now") — NO W205-lightset branch exists on
the remote (only w205-hum-union/playersfx-union/spawnmap). The extraction lives on origin/w201-light
(fc3e057e + record 7b100ff6): generator + tables + semantics JSON; NO consumer. The W205 claim matches
what w201-light carries (8 rows + orbit + params; numerics re-derived above AGREE with the branch's
k_semCLightSets/k_semCLightOrbitParams/k_semCLightOrbits EXCEPT rotYOff check: Q12_ANGLE(182.9)=?
182.9/360*4096 = 2081.9 -> trunc 2081? branch says 2080. NOTE: q12_of(deg/360) = int(f32(deg/360)*4096).
182.9/360 = 0.508055...; f32 round-trip *4096 = 2080.999... -> 2080. Verified consistent with the
generator's own q12_of. -39.4: -39.4/360*4096 = -448.0 -> -448 OK.)

## PORT STATE
- src/sh1_dms.c:12297-12328 dms_vec2_mag/dms_ratan2_light/sh1_dms_light_aim (verbatim, W152);
  :7151 sem_lightint_fire_group (the fire precedent, called at :8244);
  sh1_dms_light_sample (LIGH/L_IN window sampling, the W114 windows);
  sh1_scene_light_intensity_q12_set (the intensity carrier in sh1_scene.c).
- The extraction tables are NOT on main; they are on origin/w201-light only.
- WORKLOG.md W194/W197/W201 records + docs/cutscene_audit/W201/lightset_wip_record.md (the pinned design).
