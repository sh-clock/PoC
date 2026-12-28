# W201-LIGHT WIP — the lightSets pose family: the extraction landed, the CONSUMER remains

Branch w201-light (from the W197 WIP + this session's continuation). STATE: the
extraction is COMPLETE and verified; the runtime consumer (the walk's fire +
the orbit tick + the render write-through) is NOT implemented — this branch
is a preserved WIP, NO PR until the consumer lands (the commandments).

## WHAT LANDED (verified this session by the coordinator, live decomp cites)

1. **The lightSets rows (8)** — the fixed-pose writes:
   - HSPTL6 case 0 (map7_s00_2.c:149-150): pos Q12[76595,-7782,-564428] =
     Q12(18.7,-1.9,-137.8) + rot — verified verbatim vs the decomp read.
   - HSPTL6 case 18 (:251-253): Q12(16.3,-1.55,-138.6) + rot(-18,65,0).
   - AQRM fn2 case 0/9/21 (map4_s01_2.c:850/:949/:1009 — the case-21 row is
     the engine's own DEAD row, overwritten by the post-switch DMS LIGHT
     block :1097-1103 within one driver call).
   - HSPTL4 case 0 (map4_s04_2.c:322-324), HSPTL3 case 0 (map3_s04_2.c:296-298),
     SQSU case 0 (map4_s01_2.c:1176-1182, the struct-write form).
2. **The AMUSE1 finale orbit (1 row + 3 params)** — the law verified verbatim
   (map6_s04_2.c:2685-2696): the steps-22..27 window; lightPosition = (sin
   (D_800ED5B6 - Q12(0.2188f))*Q12(4.8f) + Q12(20.0f), Q12(-1.0f), cos(...
   )*Q12(4.8f) + Q12(100.0f)); lightRotation = (Q12_ANGLE(-39.4f),
   D_800ED5B6 + Q12_ANGLE(182.9f), Q12_ANGLE(0.0f)); the per-frame update
   func_800E636C (:3550-3551): base rate D_800EBA30 (case 0 writes 0; the
   Cybil-health ramp's +=50 clamped at 0 — health NO_VALUE) + the extra
   rate D_800ED5B4 = -0x7A = -122 q3_12/s (case 21, :2612). The CAMERA half
   of the same block (Event_CameraPositionSet/LookAtSet :2687-2691, radius
   5.2/3.7 with the -0.172 lag) is the scripted-cameras family (already
   ported W134/W135) — only the LIGHT half is this front's body.
3. **PARK's orbit params (2)** — the same family in PARK's driver.
4. The regen: idempotent, byte-identical modulo the ripRoot provenance
   (re-staged to the canonical /home/z/my-project/sh1_assets this session;
   driver_semantics_test 46/0 PASS, build 0 warnings).

## WHAT REMAINS (the next session's first item — the design is pinned)

- THE CONSUMER: the walk's sem lightSet fire (the sem_lightint_fire_group
  precedent at sh1_dms.c:6981/:7878 — fire at the same step points) + the
  per-tick orbit update (the func_800E636C twin: base+extra rates, the
  Q12_ANGLE_NORM_U normalization) + THE RENDER WRITE-THROUGH: where the
  port's env holds the world light (the study item: Gfx_FlashlightPosition
  Update's NULL-bone branch bodyprog_80055028.c:254-259 + func_8003F4DC's
  Custom branch effects.c:528-569 — the rot->direction math vy=-sin(vx),
  vz=cos(vx)cos(vy), vx=cos(vx)sin(vy) — must write into whatever the
  per-vertex lighting path reads).
- THE GATE (w201_lightset_test.py): the source laws + the census + the
  idempotence + the consumer wiring + the E2E (the orbit moves the light
  during AMUSE1's steps 22-27).
- The render-side light DOES NOT currently consume any pose from the walk —
  this is why AMUSE1's finale orbit light, AQRM's pre-window lights, PARK's
  interstitial light render at static boot poses (the owner's standing bug).
