# W206-INCUBUS — derived law + state (saved mid-flight)

Branch: w206-incubus (worktree /home/z/projects/SH/work/w206_incubus_wt, from main da8e4346)
(The shared PoC checkout was hijacked by a sibling agent's branch; isolated worktree used.)

## THE LAW (re-derived live, zero-trust — NOT the sketch)

Engine sites (silent-hill-decomp, USA config default):
- func_800DEE90 — src/maps/common/characters/incubus.c:945-967. VERBATIM:
  - :952 Math_MatrixTransform(&incubus->position, &incubus->rotation, boneCoords)
  - :954 prevSfxIdx = func_800DDBA4(FP_FROM(anim.time, Q12_SHIFT))   [time>>12]
  - :955-958 if (anim.status != ANIM_STATUS(IncubusAnim_Still,false)) playbackFunc(...)
  - :960 sfxIdx = func_800DDBA4(FP_FROM(anim.time, Q12_SHIFT))
  - :961-964 if (sfxIdx != 13 && sfxIdx != prevSfxIdx) func_800DDB68(incubus, sfxIdx)
- func_800DDB68 — incubus.c:129-132:
  Sfx_WithFlagsPlay(D_800EC8C8[soundIdx].id, &incubus->position, D_800EC8C8[soundIdx].volume_2.val16, SfxFlag_None)
- func_800DDBA4 — incubus.c:134-137: return D_800EC8FC[idx]
- Runs EVERY tick from Incubus_Update (incubus.c:1048 live branch AND :1056 frozen branch).
- s_SfxVolume (include/maps/common/shared.h:36-46): u16 id; union{u8 val8;u16 val16;} volume_2 — read as val16.
- Sfx_WithFlagsPlay (src/bodyprog/sound/sfx.c:151-204): vol q23_8 (255 ≈ full), SfxFlag_None -> Sd_SfxPlay.
- NO PITCH in this family (sketch's "pitch/bands law" — the bands are the kf->row map; pitch is 0).
- incubus.h:42-44: extern s_SfxVolume D_800EC8C8[13]; extern u8 D_800EC8FC[340].

## TABLES (extracted live from sh1_assets/VIN/MAP7_S03.BIN, W120-A1 law offset = VA - 0x800C9578)
- D_800EC8C8 @ BIN 0x23350: 13 rows {id,volQ8} =
  1676,1677,1678,1678,1678,1680,1681,1682,1683,1684,1685,1686,1687 — ALL vol 255.
  (NOTE: 1679 is ABSENT — the sketch's "ids 1676-1687" was loose; ids skip 1679.)
- D_800EC8FC @ BIN 0x23384: 340 u8 bands, values in {0,1,2,3,4,13}; 13 = the silent sentinel.
  Pattern: [0..28]=1, [29..56]=2, [57..75]=3, [76..88]=4, [89..93]=3, [94..104]=4,
  [105..337]=13 mostly (with [251..294]=0 and [295..338]=13), [339]=0.
  (exact bytes in tools/incubus_sfx.json once generated)
- VA law cross-checks (all verified):
  - USA sym.map7_s03.txt:153 INCUBUS_ANIM_INFOS = 0x800EC808; 12 rows * 16B = 0xC0 -> 0x800EC8C8 (adjacency).
  - sh1_anm_npc_infos.h decoded NPC_INCUBUS_ANIM_INFOS from VA 0x800EC808 (same BIN) — matches.
  - sh1_lightning.c precedent: D_800EC770 @ BIN 0x231F8 = 0x800EC770-0x800C9578 (byte-verified vs decomp consts).
  - JAP1 sym map names D_800EC8C8[13]/D_800EC8FC[340] at JAP VAs (different build layout; USA rip is the extraction target).
- BOS.ANM keyframes span 0..338 (< 340) — every real anim.time>>12 indexes in range.

## PORT GAP (confirmed)
- No incubus sfx table/dispatch anywhere in src/ (only k_npcAnimSfx for NPC controllers; Incubus has no Npc_SfxPlay sites — its SFX is the func_800DEE90 family).
- W201 audit (docs/cutscene_audit/W201/enemy_ai_audit.md, F2.5): MISSING; PR-4 = this task.
- Port anim table for Incubus exists: NPC_INCUBUS_ANIM_INFOS (12 rows) in src/sh1_anm_npc_infos.h:199.
- Runtime carrier: AnmCharaInst.lower.anim.time/status (Q12 clock); sh1_audio_sfx_play_at_world = the Sfx_WithFlagsPlay twin (src/sh1_audio.c:2745).
- Gate placement: sh1_chara_tick — prev band read BEFORE anm_playback_exec, fire AFTER (engine wraps playback inside func_800DEE90).
- E2E: fixture-blocked (glbs_all empty, no BOS.GLB/ER03FD.glb in sandbox; THRF9FD.glb only).

## IMPLEMENTATION PLAN
1. tools/gen_incubus_sfx.py — extract both tables from the BIN (VA law + adjacency self-checks vs USA sym map + incubus.h sizes), emit tools/incubus_sfx.json + src/sh1_incubus_anim_sfx.h; --check drift mode.
2. src/sh1_incubus_anim_sfx.h — generated (k_incubusSfx[13], k_incubusSfxBands[340], sentinel 13).
3. sh1_anm.c wiring: anm_incubus_sfx_gate (fire) + prev-band capture in sh1_chara_tick around the playback exec.
4. tools/tests/w206_incubus_sfx_test.py — layers: A law verbatim (decomp read live), B table==BIN (parsed live), C generator idempotence, D runtime twin + wiring (source-anchored + C compile of header), E E2E (fixture-blocked SKIP with spec).
5. Build (make -j8 zero warnings), run gate + npc-sfx regressions, commit, push.
