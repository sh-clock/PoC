# W234: the two verified BGM bugs (bgm-overlap.md #1 + #4) — the persist song + the Track29 payload

Ground truth: `decomp` (SLUS-00707). Fixes on `w234-bgm-persist-track29` (off main 5525b61).
Raw measurement artifacts: `download/w234_bgm_verify.md` + the wav/log pairs `/tmp/w234_{ctrl,fix}_l5.wav`.

## BUG 1 (bgm-overlap.md #1, HIGH — CONFIRMED + FIXED): the persist-song disarm + the restart-with-zero-master

**The engine law (re-verified):** a cutscene's own driver NEVER stops its song at the cutscene end —
`Bgm_Update(false)` runs unconditionally (`game_sys_states.c:143`) and the only stop is the NEXT
room's `Sd_BgmControl` (`song_control.c:46-89`, SD_Call(18) at :68 inside the active-check branch).
The master default clause carries NO Bgm stop row — only `SD_Call(19)` (`map7_s03_3.c:5517`; the
compiled `k_semCExits`/`k_semCSfx` censuses agree: LAST5's row is `{ "LAST5", 1, 2, 0, 19 }`).
The corpus's ONLY cutscene-end stop rows are the fade family: CAFE's `SD_Call(23)`
(`map0_s01_events.c:459`) and OPEN's map-event `SD_Call(22)` (`map0_s00_2.c:1179`, the
`func_800DBE00` map-event fn at the SysState_Gameplay return).

**The port bug:** `sh1_audio_cutscene_disarm` stopped the song for EVERY owned non-sticky program
(`sh1_audio.c:5841-5842`), and the room restore then re-parsed + RESTARTED it (`sh1_main.c:334-343`)
— the restart re-runs the fresh-boot layer fade from the ROOM block's own layerFlags: ER03FD's room
bgm row is the EMPTY-flags hard-mute form, so the master landed at 0.000 forever (the W226 pin —
bit-silent from the walk end; the layer fade-in never has a target to ramp to).

**The fix (two surfaces, one verdict):** the persist family = the cutscene owns a song, no sticky
write, and the walk's own rows carry NO stop row (the census `sh1_dms_sem_bgm_stop_rows`,
`sh1_dms.c` — keyed off the compiled `k_semCSfx` slices: a form-0 sfxId 18/22/23 row; OPEN — no
compiled entry — returns 0 and keeps the disarm stop as its map-event stand-in; CAFE's own row fires
its fade at the walk END through `sem_default_sfx_rows`, `sh1_dms.c:11058`):
- the disarm skips `sh1_bgm_stop` for the persist family (`sh1_audio.c`, `g_csPersistBgm`);
- the room restore rides the SAME keep form as the sticky class (no BGM teardown, NO
  `sh1_bgm_start` restart — the clock/layer/master state carries; `sh1_main.c`
  `cutscene_audio_room_restore_now`).

**Measured (LAST5, ER03FD.glb, 260 s audio dump):** control silent from t=188 to the dump end
(rms 0.0 at t=200..260); fixed — NO silent window in the whole dump (rms 250..341 at t=200..260:
Track35 persists seamlessly past the walk end, exactly the engine's law).

**False-positive gates (both hold):** CAFE keeps stopping (its own `SD_Call(23)` row + the retained
disarm stop: the 260 s dump goes silent at t~190 after the walk END line); OPEN keeps stopping (the
map-event class stand-in at the disarm: the 120 s dump goes silent at t~40).

## BUG 4 (bgm-overlap.md #4, MEDIUM — CONFIRMED + FIXED): the LAST3 step-1 Track29 payload missing from the embed

**The engine row verbatim:** `map7_s03_3.c:6147-6148` `case 1: Bgm_CrossfadeToTrack(BgmCmd_Track29);`
— the walk's own compiled row exists (`sh1_dms_dr_tab.h:5550`), but the GLB embed's LAST3 step-1
row carried NO payload (`w224_glb_bgm_census.txt:38` — `XF LAST3 step=1 track=BgmCmd_Track29 ->
None None`): the ripper's payload resolution skipped any row whose target equals the cutscene's own
start track (`tools/ipd2gltf.py:4395` `or xtr == track`), conflating the data resolution with the
runtime's own fire-time already-active branch (`sh1_audio.c` `sh1_audio_bgm_track_switch`, the
`Sd_ActiveBgmCheck` no-op law, `bgm_utils.c:34-38`).

**The fix:** DROP `xtr == track` from the skip — every resolvable target embeds its payload; the
runtime keeps owning the already-active no-op at fire time. The fresh ER03FD.glb
(`/tmp/w234-glb`, regenerated with `--rooms ER03FD`) now carries the row's payload:
`XF step=1 law=0 track=BgmCmd_Track29 -> payload=BgmCmd_Track29 kdt=T.KDT ev=2780`
(verified by json-parse of the regenerated GLB). The E2E trace (fixed binary + fresh GLB) stages
both slots — `the crossfade target staged: BgmCmd_Track29 (slot 0 — 2780 events)` + Track40
(slot 1 — 3872) — and the step-1 fire routes through the engine's ALREADY-ACTIVE branch. GLBs are
NOT committed (`glbs_all` is untracked); the corpus regeneration is a separate ripper wave.

## The battery (all on the fixed binary, worktree /tmp/w234-bgm)

- `bgm_crossfade_test.py` — ALL PASS
- `bgm_layer_test.py` — ALL PASS
- `bgm_songchange_test.py` — SKIP (the THR0006 corpus carries no SH1X.cutscenes driver embed —
  the pre-existing missing-corpus class, identical on the control binary)
- `bgm_updatetrack_keepsong_test.py` — ALL PASS
- `w187_bgm_rowbound_test.py` — ALL PASS
- `w215_census_walk_test.py --sample` — classes UNCHANGED (control == fixed:
  END=8, MISSING_ANIM=1, MISSING_DIALOGUE=6, STALL>10s=5)

Not touched: bugs #2 and #5 (this round's scope was #1 and #4 only).
