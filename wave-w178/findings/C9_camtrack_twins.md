# W178 §C9 — CAMTRACK EDITOR (cutscene data path) + WALLPAPER/LIVELY TWINS' CUTSCENE PATH

Wave: W178, section C9. Audit-only (no modifications). Ground truth: /home/z/my-project/repos/silent-hill-decomp.

## TASK A — tools/camtrack.html, cutscene path

### A.1 How the editor imports/authors/exports cutscene camera tracks

The cutscene surface in camtrack.html is the **W93-D 'dms' track** — an EDITOR-PREVIEW-ONLY track type
(camtrack.html:8125-8156). Key facts verified by reading the code:

- **Import**: `importDmsCsv()` (camtrack.html:19686-19773) reads the PoC C's `--cutscene FILE.DMS
  --cutscene-dump F.csv` audit dump — one row per (playback frame × actor). Camera columns repeat per
  actor row; the import takes the FIRST row of each frame (`if (Math.round(f) !== lastFrame)` gate,
  :19702). Axis map: engine Y-down meters → GLB (x, −y, −z) at :19719-19720
  (`pos: [gi('cam_px'), -gi('cam_py'), -gi('cam_pz')]`), which matches the C's own
  `sh1_dms_player_apply` (PoC src/sh1_dms.c:8089-8094: `eye.y = -pos[1]/4096, eye.z = -pos[2]/4096`).
- **fovDeg**: taken per-sample from the dump's fovDeg column, gated `(0,180)` with 60 fallback
  (:19717-19721, the V46-R1a hardening; rationale cites the C dump writer's own bound
  sh1_dms.c:708-709-era and sh1_camdat.c:238-240).
- **Playback law**: `dmsTrackFrame()` (:8169-8178) maps playbar time t → playback frame f = t·rate
  (W117 pingPong mirror for that loop mode), then `dmsSample()` (:8184-8197) does a **clamped linear
  lerp between the two adjacent integer-frame samples**. fovDeg lerps the same way and OVERRIDES
  `tr.fovDeg` (:8156).
- **Export parity**: the 'dms' type is rejected at BOTH serialization gates — `trackToJSON()` returns
  null for it (:8263) and `docToJSON`'s tracks map filters `t.type !== 'dms'` (:8397-8399). The C twin
  `sh1_camdat.c camdat_load_track` rejects unknown types, so camdat.json stays clean. VERIFIED-CLEAN.
- **UI surface**: track-list row shows "N fr · rate R · fov fmin…fmax°" (:19489-19493); the
  DMS-camera eye path gizmo at :13014; scrub/seek hints at :13053/:13161 note
  "edit the cutscene in the data, not here".

### A.2 DMS math verification vs decomp (dms.c)

camtrack.html contains **NO independent DMS math** — by design it consumes the PoC C's dump, whose
sampler is the verbatim port. I verified the C's sampler against the decomp law
(src/bodyprog/chara/dms.c) and the JS import/lerp law for consistency:

| Law | Decomp cite | PoC C (src/sh1_dms.c) | camtrack JS |
|---|---|---|---|
| Q12 precise mult | fixed_point.h:196 `Q12_MULT_PRECISE` = FP_MULTIPLY_PRECISE (64-bit) | `DMS_Q12_MULT_PRECISE` :34-35 (int64, >>12) — identical | n/a (float lerp) |
| alpha | dms.c:235 `Q12_FRACT(time)` | `DMS_Q12_FRACT(x) ((x)&0xFFF)` :36 — identical to fixed_point.h:415 | fractional frame `a = f - i` — see note |
| Segment laws | dms.c:220-254: Interpolating (prev=fr, next=fr+1, α=frac), SingleFrame (α=0), Ending (prev=fr−1, α=frac+Q12(1.0)) | `dms_keyframe_interp_get` :564-587 — verbatim incl. Ending's `+Q12(1.0f)` | n/a |
| Hold ranges | dms.c:285-318: freeze in [s,t] at k; else idx −= (t−s); CLAMP(0, count−1) | `dms_keyframe_idx_get` :534-549 — verbatim | n/a |
| Q7.8 kf pos + Q23.8 origin → Q12 | dms.c:115-117/164-171 `Q8_TO_Q12(kf+origin)` (fixed_point.h:359 `<< (12-8)`) | `DMS_Q8_TO_Q12` :37 + `DMS_S32_ADD` :49 (UBSan-safe wrap spellings, bit-identical) | n/a |
| Angle lerp | dms.c:320-323 `Q12_ANGLE_NORM_S(norm(to−from)·α + from)` (fixed_point.h:489 `((angle)<<20)>>20`) | `dms_angle_lerp` :590-594 + `DMS_Q12_ANGLE_NORM_S` :50-51 (`(&0xFFF)<<20)>>20` — same sext12 semantics | n/a |
| s16 store of lerped kf | types.h s16 fields; dms.c:130-137/204-215 assign into s16 | `DMS_S16_STORE` :611 (W81-a3) — wraps like MIPS | n/a |
| FOV | `vcChangeProjectionValue(scr_y)` sets `vcWork.geom_screen_dist` (vc_main.c:222-225); DMS projDist is the raw SetGeomScreen value; 224 ⇒ 2·atan(112/224) = 53.1301° | dump/apply: `fovDeg = 2*atan(112/proj)`, proj≤0 → 53.1301 fallback (:8107-8109, :8134-8135) — 112 = 224-line half-height, atan identity checks out (2·atan(112/224)=53.130°) | dump's fovDeg column used verbatim, gated (0,180) — consistent |

**The JS lerp-vs-engine-law question** (the one real approximation in this path): the dump rows are
the verbatim engine sampler output at INTEGER playback frames; camtrack's `dmsSample` lerps linearly
between adjacent rows. Within a keyframe pair and away from hold-range boundaries + segment ends this
is exact (the engine law is itself linear in α). At an Ending-state boundary (dms.c:244-248) the
engine EXTRAPOLATES (α>1); a linear lerp across the two adjacent integer samples instead gives the
chord — the camtrack comment at :8136-8140 itself documents "within half a frame of the corner at a
kf-pair boundary". This is a bounded (≤ half-frame-of-motion) preview-only deviation, documented
in-code, on an editor-preview path the engine never consumes. Not a defect; NOTE as known/documented.

### A.3 Playback preview — the per-tick camera law (warp re-armed, no springs)

Engine law: during cutscene playback the map drivers call the DMS feed each tick
(`Dms_CharacterTransformGet` / `Dms_CameraTargetsGet` with `vcChangeProjectionValue(...)`,
e.g. map0_s00_2.c / map7_s02_2.c drivers; the PoC player cites this at sh1_dms.c:8279-8286), and the
camera warp flags (`VC_WARP_CAM_F` / `VC_WARP_WATCH_F`, set via `vcUserCamTarget(..., warp)` /
`vcUserWatchTarget(..., warp)` vc_main.c:178-220) are re-armed per call — the user camera/ watch
targets SNAP (no spring/ smoothing) to each DMS sample. `Screen_CutsceneCameraStateUpdate`
(cutscene_border.c:80) drives the black borders + `vcSetEvCamRate(g_Screen_BlackBorderShade)`.

camtrack's preview camera for a 'dms' track:
- Position: `camBody.position.set(ev.pos…)` directly from `evalTrack` = `dmsSample` — a pure snap of
  the lerped sample, no smoothing. ✓ matches the warp law.
- Orientation: `updateTrackCam` (:9374-9436) — the SHARED editor camera path applies the
  **editor turn-smoother** (`turnStepLimited(q, target, dt)` at :9413, "playing: bounded-rate
  approach") and the 'lazy' look-mode integrator. For 'dms' tracks `tr.lookMode` is undefined (never
  set by importDmsCsv), so the lazy branch is skipped; but **`turn.enabled` smoothing still applies**
  to the orbit orientation while playing. This is an EDITOR-ONLY viewport smoothing of the FREE-CAMERA
  orbit (the gizmo body), NOT the engine's cutscene camera law — the engine has no such spring.
  HOWEVER: the PiP "engine view" (`window.SHView.syncAndDraw`, :19396) and the faithful RT are fed
  `evalTrack(tr, state.t)` poses directly (:19395 poseLookAtSet + sync), which ARE pure sample
  positions. So the engine-faithful render path carries no springs; only the editor's orbit gizmo
  view smooths. Documented in-code at :19378 ("dt>0 only while playing: smoothing is
  playback-only"). Classification: not a cutscene-law violation — the faithful RT preview (the
  ground-truth surface) is spring-free; the free-orbit editor camera is a tool affordance.
- fov: `evalTrack` returns per-sample fovDeg (:8156) — the FOV ramp rides the sample like the
  engine's per-tick `vcChangeProjectionValue`. ✓

### A.4 Cutscene TIMELINE VOICES (T7/v1.4.13) — the audio path

- Schedule sources: room GLB `SH1X.audio.cutscenes[NAME].events[]` rows with numeric `at` + `sfxId`
  (`sh1xCutsceneSchedFromExtras` :10303+, kinds xa/xa-voice only, stop/pre-dms data-only) merged with
  every loaded chara GLB's `voices[].sites[].at` (:10464-10473), deduped by (at, sfxId), sorted
  (:19598-19632). Attached at import (`tr.fireSched = dmsResolveFireSchedule(tr)` :19752).
- Fire: `dmsVoiceFireTick` (:19663-19673) fires only while playing, crossing (prev, cur]; backward
  seek re-arms silently. `dmsFireVoice` (:19641-19653) resolves sfxId across every loaded chara
  record (active room first), plays via the same `sh1xVoicesPlayRow` player as the panel.
- The `at` unit = DMS playback frame, the same counter `dmsTrackFrame` runs (:10289-10291) —
  consistent with the C's "[audio] cutscene XA sfxId … fires at t=…" law (W116/W117 WORKLOG cites).
- W108-REMAINS documented: `audio.cutscenes` BGM blocks are data-only recognition (status line,
  :10259-10280); the camtrack mounts a cutscene bgm block as the room bgm when selected (W109 gate)
  — known, documented, no DMS playback of bgm timelines in-editor. KNOWN-REMAIN (WORKLOG v1.4.10
  W108/W109 sections).

TASK A verdict: the camtrack cutscene path is a data-faithful preview surface; no new defects found;
one documented preview-only approximation (Ending-corner chord lerp) and the editor-orbit smoothing
distinction noted above.


## TASK B — Wallpaper twin (app/src/main/cpp/) drift table

Diffed `diff -u PoC/src/<tu> Wallpaper/app/src/main/cpp/<tu>` on the 11 assigned cutscene TUs. Both
repos are shallow clones (1 commit each), so divergence-introducing PoC commits are cited via the
WORKLOG wave records instead of git history.

| TU | diff lines | hunks | classification | severity |
|---|---|---|---|---|
| sh1_bgm.c | 0 | 0 | byte-identical | — |
| sh1_camera.c | 0 | 0 | byte-identical | — |
| sh1_camdat.c | 0 | 0 | byte-identical | — |
| sh1_cutscene_border_tab.h | 0 | 0 | byte-identical | — |
| sh1_mapmsg.c | 0 | 0 | byte-identical | — |
| sh1_lightning.c | 0 | 0 | byte-identical | — |
| sh1_audio.c | 18 | 1 | comment-only drift: the PoC comment documents the W171 per-tick listener staging ("Since W171 the camera side stages it every tick"); the twin carries the pre-W171 comment. Code identical (g_sfxViewCol twin present). The stale comment is the SYMPTOM of F2 (the twin never stages). | cosmetic / symptom |
| sh1_anm.c | 78 | 2 | REAL DRIFT: (1) missing W174 `sh1_anm_npc_status_decrement()` (the engine's `anim->status--`, model.h:166-169; corpus site POOL1 case 12, map5_s02_2.c:606); (2) missing the W170 spawn-undoes-prior-despawn loop on the primary path (Chara_Spawn writes charaId+AnimFlag_Visible unconditionally, spawn.c:95/:117-121; AMUSE2 slot-1 clear → Dahlia case-45 respawn). | HIGH (cutscene anim behavior) |
| sh1_vcam.c | (beyond assigned set, checked for the seam) | 2 | REAL DRIFT: the W171 pan-basis staging (`sh1_audio_sfx_listener_view(view_mat first column)` at vc_set_data_to_vw_system tail) is ABSENT — the twin keeps the pre-W171 early-return form. PoC cite: vc_main.c:2904/:2926/:2930 push + vc_util.c:384-385 Vc_StereoBalanceGet dot. | HIGH (positional SFX pan dead in every cutscene/gameplay fire on Android) |
| sh1_playback_selfview.c | 215 | ~9 | REAL DRIFT: (1) W176 END-file cut-light windows (ENDAA/ENDBA/ENDBB/ENDAB/ENDC rows + the shared-updater rationale) MISSING — twin still lists the 5 END files as never-arm (8 never-arm files) → the endings' scripted DMS light never arms on Android; (2) W171 pan-basis staging call in the W80 compose path MISSING; (3) stale decomp cites only (sh1_camera.c:806→633, sh1_dms.c:7843→6015, vc_main.c:269→254, :259→254, savegame.h:128→100, tickPlayback :13680→13209); (4) the END-border two-forms comment (fade vs instant CutsceneBorder_Reset; W176 Finding 4 remains) is comment-only drift — code identical. | HIGH (endings lighting) |
| sh1_dms.c | 1259 | 56 | REAL DRIFT — the twin predates a whole run of PoC cutscene waves (all verified against PoC WORKLOG): | CRITICAL (the cutscene driver itself) |
| sh1_dms_dr_tab.h | 2086 | 2 big | REAL DRIFT — same waves at the generated-table level: missing Sh1SemCVibPlay/Sh1SemCLightInt/Sh1SemCLensFlare/Sh1SemCEnvPair types, missing playbackGate/timerGe/floorQ12/firesStepReset fields, and the whole regenerated row data (k_semCMsgs etc. re-emitted with the new fields). | CRITICAL (compiled fallback + all row data) |

### sh1_dms.c drift detail (all hunks classified)

Every hunk is a missing PoC wave (no Wallpaper-only code found except the pre-wave forms it retains):

- **W170** (WORKLOG "SESSION W170 RECORD … THE dmsRead SLOT-SEEDING MIS-ATTRIBUTION", PR #829; "the
  ROW-RESIDUE wave: the cutscene world-light multiplier", PR #830; "handMin MAX floors", PR #825-era):
  1. dmsRead spawn-filled slot seeding skip (`nSpawnFree`, both loader sites) — the HALLWAY
     Dahlia/GhostChildAlessa mis-attribution fix (the twin mis-attributes SetState → the character
     never animates).
  2. `sh1_anm_chara_slot_spawn()` live-instance staging at the spawn fire (POOL1's Mumbler case 7).
  3. Timer `floorQ12` (the paired MAX floors; LOCKER cases 9/11/12/13 — the twin's case 9 spans
     1.389 s instead of 0.944 s and delays the `timer >= 16` CAT gate by 0.44 s).
  4. `Sh1DmsSemLightInt` rows + boot snapshot + the per-driver END restoration (90 rows / 25 drivers).
- **W171** (WORKLOG "the LensFlare per-case rows … PR #832", "the pan-basis staging … #828",
  "the direct Vibration_PlayStrength was never extracted", PR #839): lens-flare inhibit rows
  (36 sites/18 drivers) + the END's row-driven Enable (the twin still unconditionally enables at
  END — wrong for AQRM/HSPTL4 which disable at case 0 and never enable); Vibration_PlayStrength
  rows (LOCKER case 8); pan-basis (in vcam/selfview, above).
- **W172** (world-env audit): `Sh1DmsSemEnvPair` instant WorldEnv_PresetsSet rows (9 sites/7 drivers,
  incl. the END default-clause swaps DWSTWY (2,2), SQSU/SIP (7,4), AQRM case 9) — all missing; the
  twin's cutscene END never runs those env swaps.
- **W174** (PR #823-adjacent): `ModelAnim_StatusDecrement` (semClears op 2 + sem_status_dec).
- **W175**: `playbackGate` PLAYER SetState (the playback-End one-shot latch,
  map7_s03_3.c:5889-5896) + the gate patch for old embeds + `sem_player_unfreeze_kind()` and the
  END chain rework — the twin retains the REFUTED form
  (`!sem_player_calls(p,-1,0) && p->semChain → sem_player_write(p,-1,53,1)`), which wrongly applies
  the endings' ControlUnfreeze(true) at the LAST12/LAST5 chained replay segment ends where the engine
  writes NOTHING (the W163-B re-audit record names this exact regression).
- **W161-F3**: the msg `timerGe` guard (`g_Cutscene_Timer >= Q12(x)`, map6_s04_2.c:2578-2581) +
  `sem_timer_after_advance()` — missing; one msg fires early on Android.
- **W169**: the timer_C6 cap-gated step reset (`firesStepReset`, HALLWAY case 10,
  map7_s02_2.c:2195-2203) — missing; that step never resets to the END on Android.
- Stale decomp cites only (game_main.c:274→269-273, :136→133): comment drift, no code.
- Twin's `sh1_lens_flare_enable()` unconditional END call + old END log block: superseded by W171's
  row-driven form (see above).

No `__ANDROID__`/JNI/HW hunks appear in any of the 11 TUs (the JNI/HW seams live in sh1_jni.c /
sh1_hw_*.c / sh1_android_glue.c per the documented seam classes). So ALL the above hunks are REAL
DRIFT, not documented seams.

### Task B — the Java layer (app/src/main/java/): cutscene surface state

Reachability: **YES — the cutscene mode is a first-class scene entry** (W95-P3):
- `Constants.java:101-255`: `SH1_CUTSCENE` pref (default **false** — a room boot until the user picks
  it), the curated trio `CUTSCENE_DMS = "OPEN.DMS"` + `CUTSCENE_CHARA = "HERO.glb"` +
  `CUTSCENE_GLB = "THRFF03.glb"`, `CUTSCENE_ROW_ID = -1`.
- `Sh1ScenesBottomSheetDialogFragment.java:124-137, 208-241`: the "Opening (cutscene)" row sits at
  index 0 of the scene picker, highlighted while armed; picking it sets the pref + `SH1_TRACK` to
  the DMS-camera boot and requests the scene switch. A room pick clears the cutscene pref (W95-P3).
- `Sh1WallpaperService.java:1628-1633` (the boot trio), `:1686-1694` (getBootCutscene → argv),
  `:1935-1938` / `:3154-3157` (nativeBoot with cutscene+chara args), `:2287/:2461/:2549-2557`
  (a pick/cycle/fallback replaces the opening mode).
- `Sh1Native.java:60-78` (`nativeBoot` javadoc), `:315-348` (`nativeAudioCutsceneXaCount` /
  `nativeAudioCutsceneXaRow`).
- Assets: `app/src/main/assets/sh1/` bundles the whole 44-file DMS corpus + HB_BASE/HB_M0S00.ANM
  (54 files); the GLBs come via the CI factory (`scripts/fetch_poc_glbs.sh` → tools feed) — not
  in-repo.

The audio half (Sh1AudioPlayer.java:1764-2095, W111/W149): `scheduleXa` waits for the first
presented frame, arms the cutscene's bound XA rows (cap XA_MAX_ROWS=640, data-only rows skipped),
builds MODE_STATIC one-shots through the bed's buildVoice (84/128 serial gain), and `xaPass`
(100 ms cadence) polls the ENGINE's own fired flag (`nativeAudioCutsceneXaRow` r[3]) — fires at the
engine's exact moment, ducks BGM to W149's 24/40 for the line, restores at stream end, gen-guarded
re-arm/retire. Verified consistent with the C's law (`sh1_audio_cutscene_tick` flips the fired flag
when `timerQ12/4096 >= at`; the timer is in DMS PLAYBACK-FRAME units — sh1_main.c:481,
sh1_playback_selfview.c:566).

Android-specific cutscene bugs found in the Java layer: **none new** — the W95-P3/W111/W149
machines are complete and internally consistent. The cutscene path's real Android bugs are the
C-twin drifts above (they execute inside the native engine the Java layer drives): the twin's
sh1_dms.c lacks the W170-W175 driver families, so e.g. the OPEN boot on Android still mis-times
LOCKER-class timers (no floorQ12), never applies the W170 light-intensity/lens-flare/env rows, and
fires the refuted END unfreeze on chained replays. Also note the W103-f DRIFT A/B classes named in
the task brief: no "W103-f" marker exists in either repo's docs (PoC WORKLOG's W103 section is the
CLUT/camera wave; the wallpaper repo has no W103-f text) — the seam classes the hunks were checked
against are the documented JNI getters (sh1_android_glue.c carries sh1_audio_cutscene_xa_count/_row
at :883/:887 — the documented seam, correctly NOT in the 11 TUs), `__ANDROID__` blocks, and HW
renderer TUs; none of the 11 TUs contain such hunks.

## TASK C — lively: the cutscene surface state

- The twin's engine TUs live in `src/Lively/Lively.Player.Sh1/` (74 files — the C engine only;
  this checkout has NO .cs host files for the Sh1 player: no Program.cs/Form1/csproj, and
  Lively.sln does not list Lively.Player.Sh1 — the C# host side is absent from this clone; the
  main agent's merge is in flight).
- **The cutscene TUs carry the SAME drift as the wallpaper twin** — verified hunk-content-identical
  (diff-of-diffs, headers stripped): sh1_dms.c (1259 lines), sh1_dms_dr_tab.h (2086),
  sh1_playback_selfview.c (215), sh1_anm.c (78), sh1_audio.c (18), sh1_vcam.c (38). So the whole
  W161-F3/W169/W170/W171/W172/W174/W175/W176 wave set is missing here too (the lively twin's last
  recorded carry is W164 per its git head: "twin carry (W164 aggregate)… mirror of PoC main
  7dad0192" — consistent with a pre-W168 vintage).
- **EXTRA drift unique to lively**: `sh1_lightning.c` (98 lines) — the twin predates the PoC
  ln_project/GTE-law wave: `return sz3 != 0` instead of the bit-17 UNRDivide gate
  `!((unsigned)sz3 * 2u <= (unsigned)c->viewH)`, and `sz * 4` / `/ sz` instead of the
  `(SZ3>>2)*4` RotTransPers Q6 law (`otz = sz >> 2`) at all three sprite sites. The wallpaper twin's
  sh1_lightning.c is byte-identical to PoC. (Cutscene-relevant: the map7_s03 ending lightning
  family.) Confidence high (code read; the PoC side's comments cite gte.cpp:416-420 and
  vw_calc.c:234-236).
- **How the lively surface invokes cutscenes**: SH1_PORT.md:23 — `--cutscene` has **NO panel
  surface**; the mode stays CLI-reachable on the shipped exe. The scene dropdown (g_lp_scenes /
  LivelyProperties.json) lists rooms only (44→61 rooms per the W95-C1 picker regen); no cutscene
  entry exists in LivelyProperties.json. So end users cannot reach cutscenes from the lively UI.
- Bundle: `bundle/wallpapers/sh1-wallpaper/sh1/` ships ALL 44 DMS files (incl. OPEN.DMS) + the
  chara ANMs — SH1_PORT.md:23's "which the bundle does not ship" clause is STALE (the bundle does
  ship the corpus; line 15's W94-F2 note correctly says OPEN.DMS ships). Doc drift only.
- Verdict: **the lively gap is a UI-surface gap, not an engine bug** — the engine path
  (`--cutscene`, the DMS TU, the cutscene audio arm) rides the plain build and is CLI-reachable,
  but no wallpaper property exposes it. Combined with the twin drift above, even the CLI cutscene
  playback on lively is the stale pre-W168 engine. This is the current state to report (no fix
  proposed per the brief).

## FINDINGS (numbered)

1. **[HIGH/CRITICAL] Wallpaper+Lively twins: sh1_dms.c + sh1_dms_dr_tab.h are a whole-wave-era
   stale** — the twins lack PoC waves W161-F3 (PR #845 msg timerGe guard), W169 (PR #822
   timer_C6 firesStepReset), W170 (PRs #825/#829/#830: handMin MAX floors, dmsRead slot-seeding
   fix, spawn live-instance staging, world-light rows), W171 (PRs #828/#832/#839: pan-basis
   staging, lens-flare rows, Vibration_PlayStrength), W172 (PR #843 env-preset rows), W174
   (anim-status decrement), W175 (PRs #848/#849 playbackGate + the per-driver END unfreeze law —
   the twins still carry the REFUTED chained-replay unfreeze). 56 hunks, all REAL DRIFT, none
   documented seams. Cites: PoC WORKLOG lines 17504-17881; map cites in the drift detail above.
2. **[HIGH] Both twins: sh1_playback_selfview.c missing the W176 END-file cut-light windows
   (PR #851)** — ENDAA/ENDBA/ENDBB/ENDAB/ENDC never arm their scripted DMS light on Android/lively
   (the twin still lists them as never-arm). The endings' lighting stays at the fixed/last-case
   light. PoC cite: sh1_playback_selfview.c:239-340 (the table + W176 note); the ending wrappers'
   shared updater map7_s03_3.c:5561/:5591/:5640/:5663.
3. **[HIGH] Both twins: the W171 pan-basis staging is absent** (sh1_vcam.c tail +
   selfview compose) — every positional SFX fire (cutscene + gameplay) plays CENTERED (mono) on
   Android/lively; the PoC stages the view-matrix first column each tick (vc_main.c:2904/:2926/
   :2930, Vc_StereoBalanceGet vc_util.c:384-386). The twins' sh1_audio.c comment still describes
   the pre-W171 "documented form" — the symptom confirming the missing carry.
4. **[MEDIUM] Lively only: sh1_lightning.c stale** (98 lines) — old near-plane gate + missing the
   SZ3>>2 RotTransPers law at 3 sprite sites. Wallpaper's copy is current.
5. **[MEDIUM] camtrack: importDmsCsv defaults the DMS event rate to 1 fr/s** (camtrack.html:19740)
   while the C's own default --cutscene-rate is 10.0 (sh1_main.c:3101) and the engine's real clock
   is the per-step schedule (10x/8x/5x/4/1, map0_s00_2.c:142-177; the driver rows
   {fromQ12,rateQ12,capQ12} are in the GLB embed). A fresh import previews the cutscene at 1/10th
   the engine's default speed; voice fires stay FRAME-exact (dmsVoiceFireTick's domain matches
   the C's timerQ12/4096 frame law) but their wall-clock arrival is 10x late unless the user
   hand-sets the rate. No import-time schedule read exists.
6. **[LOW] camtrack: the DMS preview's Ending-state corner is a chord, not the engine's
   extrapolation** — documented in-code (camtrack.html:8136-8140, "within half a frame of the
   corner"); bounded, preview-only, engine never consumes it. Recorded as known/documented, not a
   defect.
7. **[LOW] lively: cutscenes are UI-unreachable** (SH1_PORT.md:23 — no panel surface; the
   properties JSON has no cutscene entry) while the bundle ships all 44 DMS files. The
   doc's "the bundle does not ship" clause is stale. Gap, not a bug per the brief.
8. **[LOW] Both twins: stale decomp cite comments** (sh1_dms.c game_main.c:274→269-273/:136→133;
   selfview sh1_camera.c:806→633, sh1_dms.c:7843→6015, vc_main.c:269→254, savegame.h:128→100,
   tickPlayback :13680→13209) — cosmetic doc drift riding the same stale carry.

## VERIFIED-CLEAN

- camtrack's DMS import axis map (x,−y,−z) == the C's sh1_dms_player_apply (:8089-8094);
  fovDeg = 2·atan(112/proj) with the 53.1301° proj≤0 fallback == both sides.
- The PoC C's DMS sampler is verbatim vs decomp dms.c (Q12_MULT_PRECISE int64, Q12_FRACT &0xFFF,
  the three segment states incl. Ending's α+Q12(1.0), hold-range walk + CLAMP, Q8_TO_Q12(kf+origin),
  sext12 angle lerp, the s16 store) — checked function-by-function, no divergence.
- camtrack's dmsSample lerp is exact in the Interpolating state (the engine law is linear in α
  between the same kf pair); the fov ramp rides per-sample like vcChangeProjectionValue.
- camtrack's export gates: 'dms' tracks are rejected by trackToJSON AND docToJSON — camdat.json
  parity with sh1_camdat.c's unknown-type rejection holds.
- camtrack's faithful-RT/PiP path is spring-free (evalTrack poses → SHView.syncAndDraw directly);
  the free-orbit editor camera's turn-smoother is a tool affordance, never serialized.
- The T7 fire schedule's frame domain and crossing law match the C's
  (sh1_audio_cutscene_tick timerQ12/4096 ≥ at; one-shot latch; scrub re-arms silently).
- Wallpaper twin byte-identical: sh1_bgm.c, sh1_camera.c, sh1_camdat.c, sh1_cutscene_border_tab.h,
  sh1_mapmsg.c, sh1_lightning.c (and the JNI seam getters live where documented).
- Java cutscene surface (W95-P3 picker/argv, W111 XA arm, W149 duck/stream-end, gen guards):
  complete, consistent, no new Android-specific cutscene bug in the Java layer itself.
- The wallpaper and lively twins are drift-IDENTICAL on the shared set (diff-of-diffs) — a single
  carry wave fixes both.

## QUESTIONS

1. The twins' cutscene TUs are one aggregate behind (a pre-W168 vintage per lively's W164 head);
   should the next wave carry the W161-F3→W176 set as one "twin carry" PR per repo (the W117
   precedent) or per-family?
2. camtrack rate default: is the 1 fr/s import default intentional (a slow-motion scrubbing aid),
   or should importDmsCsv read the room GLB's driver rows[{fromQ12,rateQ12,capQ12}] schedule (the
   same embed the fire schedule reads) to reproduce the engine's per-step clock?
3. lively: is the absent C# host checkout (no .cs/.csproj in this clone) expected for this audit
   snapshot, and is a lively panel surface for --cutscene planned (the Android twin's W95-P3
   curated-entry pattern would port 1:1)?
4. SH1_PORT.md:23's "the bundle does not ship [DMS files]" clause vs the 44-file bundle — confirm
   the doc line should be re-worded (doc-only).

STATUS: COMPLETE (all three tasks audited; no modifications made to any repo).
