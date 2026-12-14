# W102 Wave Manifest — the logic-focused secondary audit (the 7-aims charter)

Branch: `audit-v49/w102-manifest` (PoC repo). This file is the coordination ground
truth for wave W102. If the sandbox is recycled mid-wave: reclone, `git fetch`,
read THIS branch, and resume from the status table. The canonical project history
is WORKLOG.md on main (read its tail for "THE REMAINS"). This manifest is
orchestrator-owned; agents never edit it.

## The commandments (verbatim from the user, binding on every agent)

1. **PRIORITISE ACCURACY ABOVE ALL ELSE.** Accuracy over modernity: if the PS1 had
   per-vertex lighting, so must the project. Q12 trunc-toward-zero, u8 wrap, LUT
   lookups, per-vertex fog — engine-exact, never "better".
2. **Test everything you touch** — the repo's gates (make, tools/tests/*.mjs,
   RUN_* --test) plus targeted harnesses in /tmp. No unverified claims.
3. **Be efficient** — budget steps; push often; the sandbox can die any minute.
4. **No shortcuts** — no hacks, no manual patches to force output. Evidence-based
   changes only, grounded in VERBATIM code (where possible) / verbatim logic
   (minimum) from silent-hill-decomp and swanstation (both GPL-3.0).
5. **Audit like a real developer** — read every line equally, no tunnel vision,
   do not stop at the first error found, hunt for MISSING components too.
6. **Stress test** — common AND niche cases; visual checks via VLM/pixel peeping
   where applicable.
7. **All changes ship as PRs verified by the main agent.** Never force-push,
   never self-approve, never merge. Harness/debug code only on your branch.
8. **Stop and report** if context runs out or any commandment is impossible.
9. **Never upload PATs/tokens** anywhere public. Tokens live OUTSIDE the repos
   (/home/z/my-project/.pat, .board-token) — never copy them in, never print them.
10. **English only.** Logic-first emphasis this wave (control flow, math,
    ordering, state, bounds, data paths).

## The 7 aims (the project charter)

1. Encode ALL special properties in glTF `EXTRAs` (e.g. water reflections).
2. Port the water effects.
3. User-programmable light source emulating Harry's flashlight — moves in all
   the ways the camera can, disableable, NEVER fires in day modes, must have the
   angle distinction.
4. Port ALL lens effects (lens flare etc.).
5. Embed ALL special animations in EXTRAs + wire up the players (PoC, wallpaper,
   camtrack) — nightmare-school fan, town-center TVs, nightmare-town windmills —
   include ALL.
6. Via EXTRAs, optional related-map insertion to kill the map-edge "cliff"
   illusion — if the user lacks the glTFs, do NOTHING (no error), show the edge
   as before — mainly the wallpaper app.
7. Wire up the wallpaper repo for easy scene insertion (assets + authored
   camtracks); CI builds on asset add/modify; version +1 minor on each
   (1.63.0 -> next minor; the v11–v27 scheme is long replaced).

## Wave W102 sections (9 agents, disjoint edit rights)

| Agent (board name) | Section | Edit worktree / branch | Key files |
|---|---|---|---|
| LogicAudit_Agent_w102_A1_WaterFamily | Water family logic (aims 1,2) + drool render wiring | wt/poc-A1 `audit-v49/water-family-logic` | src/sh1_water.c sh1_acid.c sh1_drool.c sh1_glass.c + *_tim_data.h + tools/extract_* |
| LogicAudit_Agent_w102_A2_LensFlare | Lens flare + fx pass (aim 4) | wt/poc-A2 `audit-v49/lens-flare-logic` | src/sh1_lens_flare.c sh1_fx_pass.c flare_tim_data.h tools/extract_flare_tim.py + per-zone chain |
| LogicAudit_Agent_w102_A3_Flashlight | Programmable light (aim 3) | wt/poc-A3 `audit-v49/flashlight-logic` | src/sh1_env.c light paths in sh1_render.c/sh1_vcam.c/sh1_hw_render.c |
| LogicAudit_Agent_w102_A4_BillboardTv | Fan/TV/windmill anims (aim 5 engine side) | wt/poc-A4 `audit-v49/billboard-tv-logic` | src/sh1_billboard.c sh1_tvnoise.c tv_tim_data.h tools/extract_tv_tim.py |
| LogicAudit_Agent_w102_A5_CamtrackCam | Camera/camdat/camtrack editor logic | wt/poc-A5 `audit-v49/camtrack-cam-logic` | src/sh1_camdat.c sh1_camera.c sh1_vcam.c tools/camtrack.html docs/CAMERA_SYSTEM.md |
| LogicAudit_Agent_w102_A6_GltfRipper | glTF ripper EXTRAs emission (aims 1,5,6 encode) | wt/poc-A6 `audit-v49/ripper-extras-logic` | tools/ipd2gltf.py ilm2gltf.py glbs_extras_refresh.py |
| LogicAudit_Agent_w102_A7_MapLink | MapLink/mapmsg/OT logic (aim 6 engine side) | wt/poc-A7 `audit-v49/maplink-mapmsg-logic` | src/sh1_mapdata.c sh1_mapmsg.c sh1_sh1x_ot.c |
| LogicAudit_Agent_w102_A8_WallpaperApp | Android app + CI/version (aims 5,6,7 app side) | wt/wallpaper-A8 `audit-v49/wallpaper-app-logic` | app/** .github/workflows version.properties |
| LogicAudit_Agent_w102_A9_LivelyTwin | Lively twin parity + Lively surfaces | wt/lively-A9 `audit-v49/lively-twin-parity` | twin TUs, bundle/, SH1_PORT.md, schemas/ |

Wave 2 (verification) and the PR wave follow after section reports return.
The orchestrator: LogicAudit_Agent_h3x9_audit-7-aims.

## Collision rules (checked at launch, 2026-12-14)

Open PRs at launch — do NOT duplicate; mark covered-by-#N instead:
- PoC: #396 bgm-rate-clamp, #397 font16-dir-sentinel, #398 makefile-components,
  #399 ct-bgm-loopstart-guard (camtrack.html BGM), #400 glbs-full-rip-reemit.
- wallpaper: #98 hw-mask-max, #99 hw-halfpixel, #100 vk-robustness,
  #101 restart-start-race, #102 diag-res-ladder, #103 java-camdat-toint32,
  #104 java-track-resolution, #105 java-fresh-install-assets,
  #106 java-selector-track, #107 java-byoa-state, #108 ci-lows, #109 ci-smoke.
- lively: #40 printf-silencer, #41 z-tab-routing.

Active wave w101 (board) — areas to AVOID auditing deeply:
sh1_anm.c (skin/pose), sh1_dms.c, sh1_playback_selfview.c, sh1_bgm.c,
RUN_CUTSCENES packaging, the renderer CLUT/TWIN/480i runtime survey.

## Known missing components at launch (from WORKLOG "THE REMAINS", unverified)

1. Corpus re-emit harvest (background job lost to sandbox wipe; #400 covers
   the glbs/ corpus — do not re-do).
2. **Drool RENDER wiring** — the family's blit pass into sh1_water.c pass 2
   (module + EF.TIM + scene binding committed; the render emit remains). [A1]
3. Room->cutscene auto-boot runtime wiring (room_cutscene_table → sh1_dms.c
   player). [w101-adjacent — only report, do not implement]
4. Renderer runtime CLUT/4-8bpp/texture-window raster path. [w101-D1 surveyed —
   report dependency only]
5. Camera fleet remains: far-watch enemy branch, head-bone self-view mix,
   variable g_DeltaTime. [A5]
6. KDT BGM dynamic-layer laws (bgmEvent runtime song switching — data-only in
   extras today). [w101-adjacent — report only]

## Status (orchestrator updates)

- [x] Board registration (starting) — LogicAudit_Agent_h3x9_audit-7-aims
- [x] Clones: PoC (main, 33.203), wallpaper (main, 1.63.0/code72), lively
      (core-separation), refs: silent-hill-decomp, swanstation (shallow)
- [x] Worktrees created for A1–A9 + this manifest
- [x] Wave 1 COMPLETE (9/9 sections; A1+A2 relaunched after launch-timeout,
      both recovered fully)
- [x] Wave 2 verification COMPLETE (V1–V6; every finding CONFIRMED, zero
      false positives; V1 caught the fu1 polarity defect in the new drool
      code — fixed + gated; 5 verifier hardenings applied to the branches:
      fu1 flip 23f1f1f, chaseKill reset 75cf071, cite fix c2982e6, IPD guard
      hoist 3d4fea4, case-blind dup d22afd8)
- [x] audit-v49/integration @ 48ddb3b (all 7 branches merged, union driver on
      the logs; gates: make 0-warn, THRF9FD md5 == main, fixcam 30/30,
      drool staged 381db2a3, hostile maplink 1-merged)
- [x] Twin ports COMPLETE: wallpaper twin (TW1, retry after an environment
      outage; 14 byte-copies + 2 three-ways, graft md5s pre==post, the
      hostile/drool gates re-proven on the twin) and lively twin (TW2;
      byte-copies + sh1_main.c 3-way, parity md5 99bfc9e2 == the integration
      build, the animstatus-vintage decomposition documented)
- [x] PR WAVE OPENED (11/11): PoC #401-#407, wallpaper #110-#111,
      lively #42-#43 — all for main-agent verification
- [ ] Main-agent merge verdicts (third-party; not this wave's scope)

## The PR wave (2026-12-14)

| PR | repo | branch | content |
|---|---|---|---|
| #401 | PoC | water-family-logic | drool render emit (remains #2 closed) + fu1 + LOWs |
| #402 | PoC | lens-flare-logic | the chase-kill port + census closure |
| #403 | PoC | flashlight-logic | aim keys un-deadened + env-dump + the aim-3 battery |
| #404 | PoC | billboard-tv-logic | the census + the dead dir field |
| #405 | PoC | camtrack-cam-logic | the 273 stall law (remains #5c) + the remains verdicts |
| #406 | PoC | ripper-extras-logic | hostile-input hardening + schema docs |
| #407 | PoC | maplink-mapmsg-logic | hostile guard + ~L4 rows + aim-6 battery |
| #110 | wallpaper | wallpaper-app-logic | restartEngine guard + AFD leak (aim-7 verified) |
| #111 | wallpaper | twin-sync-wallpaper | the integration delta ported to the twin |
| #42 | lively | lively-twin-parity | zero-drift record + SH1_PORT.md |
| #43 | lively | twin-sync-lively | the integration delta ported (contains #42) |

Known merge notes for the primary: PoC main advanced to 507cd26 (v33.207,
the W103 wave) after this wave's base — #405's sh1_vcam.c will conflict
with W103's camera additions (TW2 proved the conflict-free resolution
shape); the wallpaper #111 is based on 79ddf76 (1.65.0, #98-#109 already
merged beneath it). The WORKLOG/AUDIT appends across the 7 PoC branches
are union-class (both-keep).

## Wave-1 results (branch tips, 2026-12-14)

| Agent | Branch tip | Findings |
|---|---|---|
| A1 WaterFamily | audit-v49/water-family-logic @ 28a64ac | F1+F2 HIGH: REMAINS #2 drool render emit CONFIRMED missing → implemented (draw halves + dispatch + Q6 magnitude, decomp drool.c verbatim); F1 strand Q12-unconverted endpoints; F3-F7 LOW (doc/Makefile/acid strict-compare/comment). waterFloor record-only documented; "fxTex" does not exist (A4 note stale) |
| A2 LensFlare | audit-v49/lens-flare-logic @ d3f54aa | F1 MAJOR: missing chase-kill (lens_flare.c:199-203) → ported w/ per-tick verdict twin + carry; flare family census CLOSED (1 TIM family, 5 dir presets, shimmer trio ported); gates 5/5 byte-identical + 33723/0 zone audit |
| A3 Flashlight | audit-v49/flashlight-logic @ 5133ec5 | F1a+F1b: runtime aim keys T/G/A/E dead on GLB-default rooms (g_userLightRotGlbDefault never cleared) + paused aim latch → fixed; F2 env-dump on shot path → fixed. Aim-3 (a)-(e) ALL PASS post-fix; intensity/color user surface intentionally absent (engine-faithful) |
| A4 BillboardTv | audit-v49/billboard-tv-logic @ 6a7edce | F1 MINOR: dead "dir":-1 slideDoor field removed (6 entries, no consumer). Census: 0 uncatalogued families; fans/TVs verbatim-verified (windmills = THRF906 wheelchair wheels memory, 0 decomp hits); PR #360 re-derived CORRECT; TV channels 1/2 need room→cutscene auto-boot (remain #3) |
| A5 CamtrackCam | audit-v49/camtrack-cam-logic @ c562f31 | F1 HIGH: --vcam fixed dt=136 vs variable g_DeltaTime + stall law 273 (game_main.c:291) → fixed (REMAINS #5c CLOSED); far-watch NOT PORTABLE (needs NPC subsystem); head-bone = documented delta; all camera gates green post-fix |
| A6 GltfRipper | audit-v49/ripper-extras-logic @ ba77bf2 | F1 MAJOR: hostile KDT/VAB killed whole room export → data-only block; F2 MODERATE: silent collision-table emptying → loud problems; F3 LOW <84B IPD; F4 DOC schema drift. EXTRAs emission completeness PASS; good-path regen byte-identical |
| A7 MapLink | audit-v49/maplink-mapmsg-logic @ e9169ec | F1 MAJOR: hostile mapLink self/dup/../-traversal merged → guarded; F2 MINOR: ~L4 top-anchor rows unimplemented (+false comment) → verbatim positionIdx switch; F3 LOW standalone \n. Aim-6 (a) transform correct-by-construction, (b) absence byte-identical, (c) no regression — 3/3 PASS |
| A8 WallpaperApp | audit-v49/wallpaper-app-logic @ 75ab4f6 | F1 MEDIUM: restartEngine headless boot on 0 consumers → guarded (merge-clean vs #101); F2 LOW AFD leak. Aim-7: BYOA VERIFIED, CI triggers YES (pipeline red since e020283 = covered-by-#109), version automation PRESENT (manual twin-sync bumps are the exception, fleet-discipline fix); aims 5/6 app-side VERIFIED |
| A9 LivelyTwin | audit-v49/lively-twin-parity @ 50236ece | ZERO drift (PoC 3228925..0e14f03 src/ delta EMPTY; 55/56 TUs byte-identical, sh1_main.c seam-verified via plain-eval line-identity); SH1_PORT.md vintage record appended; E-7 118/0; gates 0.2892/38790/1014 PASS; Lively surfaces: aim-3 exposed, aim-5 default-ON by design, aim-6 wired-not-exposed (intentional) |

Cross-cutting for wave 3: the twins (wallpaper cpp + lively) BYTE-COPY the TUs my
PoC fixes touched (sh1_sh1x_ot.c, sh1_mapmsg.c, sh1_vcam.c, sh1_fx_pass.c,
sh1_lens_flare.c, sh1_water.c, sh1_drool.c, sh1_scene.c) and 3-way sh1_main.c /
sh1_env.c — the wave-1 fixes must be ported to both twins at PR time (V6 census
is authoritative). ipd2gltf.py touched by BOTH A4 (catalog dir field) and A6
(parse fixes) — order A6 after A4 or merge both.
