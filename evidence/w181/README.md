S7 EVIDENCE — the player-control freeze law (W181, branch audit/w181-hero-freeze-law)
====================================================================================

The engine law (silent-hill-decomp, all cites re-verified this session):
  player.c:245-266        Player_ControlFreeze: g_Player_DisableControl=true
                          (:257) + Player_ExtraStateSet(PlayerState_Reset) (:266)
  player_control.c:909-916 Player_Update: !DisableControl -> Player_LogicUpdate
                          (the ONLY writer of the default walk/idle statuses) else
                          g_MapOverlayHdr.func_B8 (the frozen updater)
  sharedFunc_800CDAA8_0_s02.h:74-77 "All maps have 52" (HAS_PlayerState_Reset);
                          :291-306 the Reset case's ONE-SHOT
                          Model_AnimStatusSet(&player->model, HarryAnim_Idle,
                          false) = packed status 52
  map0_s00_2.c:108         OPEN's own case 0: Player_ControlFreeze()
  map7_s02_2.c:2108        HALLWAY's own case 0: Player_ControlFreeze()
  Every kind-0 row of the port's k_playerControlCalls (sh1_player_state_map.h:202ff)
  sits at step 0 — the driver's own case 0. Drivers WITHOUT one (NURSE2
  map7_s01_2.c:411-435, AQSH1 map4_s01_2.c:373-394, the END* segments) fire no
  freeze: the engine's own no-freeze law.

THE THREE-SIDED PROOF MATRIX (before = pristine origin/main @ 6053d3f6 worktree
build; after = this branch).  All runs: the port's own [anm-trace] per-tick
status trace + the traced-port harness (cmpanim format, see s7_*_e2e.txt) on
the same room GLB, same session length.

  1. OPEN (un-armed driver — the DEFECT case, room THRFF03):
     before: 4x1 5x131 104x30 105x2247   (engine: 52x1 ... — NO freeze write)
     after:  52x1 4x1 5x130 104x30 105x2247   — the freeze's one-shot 52 LEADS,
              engine parity on the freeze law (the engine's own OPEN.0.txt:
              52x3 then the driver's walk 5, the map rows 104/105).
     cmpanim (engine OPEN.0.txt vs the port, step 0 Harry):
       before: engine 52x1   port 4x1 5x131 104x30 105x2247   THE DEFECT
       after:  engine 52x1   port 52x1 4x1 5x130 104x30 105x2247   THE FIX
     (The port's remaining per-step deltas — the 4-vs-5 packed walk form, the
     ~2x tick counts, the step segmentation of the un-armed driver — are the
     pre-existing W163-rate/DMS-anim-row questions, byte-identical before and
     after this patch; the freeze law itself is now exact.)

  2. HALLWAY (armed, WITH a kind-0 row — the collapse case, room ER04FD):
     [anm-trace] status runs before == after: 52x1 103x203 (204 ticks)
     the FULL traced-port P-line trace (2409 ticks, every actor, pos/rot/status)
     is BYTE-IDENTICAL before vs after (diff: no output)
     the t=3.4 s render pair is md5-identical before vs after
     -> the arm fire and the walk's own step-0 fire collapse into the same
        one-shot 52 write on the first tick (sem_player_write overwrites the
        same pending value); the sequence is unchanged.

  3. NURSE2 (armed, NO kind-0 row — the no-freeze law, room ER04FD):
     [anm-trace] status runs before == after: 4x1 112x2 113x201
     the FULL traced-port trace (2770 ticks) BYTE-IDENTICAL before vs after
     cmpanim (engine NURSE2.0.txt vs the port): the SAME 14-of-54 diffs before
     and after (all pre-existing: the engine's PRE artefact 111x1 vs the port's
     chara-add 4x1 at step 0, the step-2 upper-body 112x2 hold, the W163 rate
     ratio, the BloodyLisa trace-pairing windows) — ZERO Harry-lower deltas
     introduced; the port traces are byte-identical, so the gate holds in the
     strongest form.

FILES
  s7_open_cmpanim.txt    the OPEN cmpanim before/after (the defect + the fix)
  s7_hallway_e2e.txt    the HALLWAY byte-identity proofs
  s7_nurse2_e2e.txt     the NURSE2 byte-identity proofs + cmpanim
  s7_*_{before,after}_t34.png   the render pairs (HALLWAY/NURSE2 md5-identical;
                         OPEN identical at t=3.4 — the freeze's 52 window is
                         the first tick; the trace is the OPEN evidence)
