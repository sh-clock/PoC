# W206-LIGHTCON HANDOFF (session cut at the step limit — extraction merged, consumer NOT built)

## STATE
- Worktree /tmp/w206lc (branch w206-lightcon2 from fresh origin/main 0c795505) has an IN-PROGRESS,
  UNCOMMITTED merge of origin/w201-light with ALL 5 conflicts RESOLVED as the union:
  - tools/gen_cutscene_drivers.py (4 conflicts: families tuple, struct tail, init format, args —
    ufoSpawns/humLoops + falls/vibPlays + lightSets/lightOrbitParams/lightOrbits) — RESOLVED, copied here
    as w206_resolved_gen_cutscene_drivers.py
  - tools/gen_driver_semantics.py (1 conflict: hum sweep + lightSet emission) — RESOLVED, copied here
    as w206_resolved_gen_driver_semantics.py
  - src/sh1_dms_dr_tab.h — STILL UU (regenerate after adopting the resolved generators:
    python3 tools/gen_driver_semantics.py --decomp $SH1_DECOMP --rip-root $SH1_ASSETS --out tools/driver_semantics.json
    then python3 tools/gen_cutscene_drivers.py; commit the merge)
- The law notes (every decomp cite + numeric re-derived live): w206_lightcon_law_notes.md (this dir).

## THE CONSUMER DESIGN (pinned, from docs/cutscene_audit/W201/lightset_wip_record.md on w201-light +
my live verification) — NOT YET IMPLEMENTED
1. Embed loader (src/sh1_dms.c, mirror the lightIntensities parse at :3062): lightSets ->
   {step,fnGroup,posQ12[3],rotQ12[3],hasRot}, lightOrbitParams -> {step,fnGroup,var,value}
   (var 0=D_800ED5B6 angle, 1=D_800EBA30 base rate, 2=D_800ED5B4 extra rate), lightOrbits ->
   {fnGroup,stepLo,stepHi,phaseQ12,radiusQ12,cxQ12,cyQ12,czQ12,rotXQ12,rotYOffQ12,rotZQ12}.
   Struct fields next to semLightInts (:1403); compiled-twin copy at the no-embed fallback (:4878 pattern).
2. Fire (sh1_dms.c, at the :8248 sem_lightint_fire_group site):
   - sem_lightset_fire_group: one-shot per step visit — write pose+rot to the scene light carrier.
   - sem_lightorbitparam_fire_group: one-shot state writes (AMUSE1 case 0 base=0/angle=0;
     case 21 extra=-122; PARK case 0 base=0/angle=0).
3. Orbit tick (the walk's per-frame advance, e.g. the :10518/:10531 timer sites) — the func_800E636C twin:
   angle += (s64)dt*base >> 12; angle = (((s64)dt*extra >> 12) + angle) & 4095;  dt = the 136-Q12 tick
   (Q12(1/30); the dms-light-aim harness's step). Base stays 0 during every carrying cutscene
   (NPC health NO_VALUE -> the +=50 branch clamps at 0, map6_s04_2.c:3554-3569 — verified).
   Then, for steps in [22,27] (the lightOrbit row window): pos = ((sin(angle-896)*19660)>>12)+81920,
   -4096, ((cos(angle-896)*19660)>>12)+409600; rot = (-448, angle+2080, 0) — write to the carrier.
   (sh_math_sin is the port's Math_Sin twin, sh1_vcam.c:236.)
4. Render write-through: the scene user-light pose carrier (sh1_scene.c holds the lightIntensity twin
   at :820-843 — add sh1_scene_light_pose_q12_set/get beside it; the env user-light precedence chain
   is in sh1_env.c:824). The engine side: Gfx_FlashlightPositionUpdate's NULL-bone branch
   (bodyprog_80055028.c:254-259) + func_8003F4DC's Custom branch (effects.c:528-569).
5. Gate: tools/tests/w206_lightcon_test.py — R1 rows == live decomp parse (all numerics in the law notes),
   R2 regen idempotent (the _norm byte-compare pattern, driver_semantics_test.py:842-872),
   R3 the consumer wiring (the marker-span compile harness pattern, harnesses/dms-light-aim/build.sh),
   E2E fixture-blocked (no staged AMUSE1/ER03FD GLB: glbs_all/ is empty; repo root has only
   DRU0100/SPU0401/THRF9FD).

## VERIFICATION NOTES (zero-trust re-derivation results)
- The W205 board note's "extraction verified (8 fixed rows + orbit...)" matches origin/w201-light's
  actual content — but NO w205 lightset branch exists on the remote (the w205-* branches are
  hum-union/playersfx-union/spawnmap); the "building the consumer now" work did NOT survive.
- Every w201-light numeric re-derived live and AGREES (8 fixed rows incl. the AQRM sharedData
  0xB04B0/0x132CE+Q12(1.5) form; the orbit {896,19660,81920,-4096,409600,-448,2080,0}; params incl.
  -122). The one subtlety: rotYOff 2080 (not 2081) — the generator's q12_of truncation of
  f32(182.9/360)*4096.
- The AQRM case-21 row is the engine's own DEAD row (the >=21 DMS LIGHT block overwrites it) —
  carried verbatim per the extraction.
