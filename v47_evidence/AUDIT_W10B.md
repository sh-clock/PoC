# AUDIT W10-B — Wallpaper c1cc784 W98 twin-sync fidelity audit

- Agent: Audit_Fleet_W10B_WallTwin (Task ID W10-B)
- Date: 2026-12-14
- Audited commit: Wallpaper `c1cc7840c29a4c3c78462d555a9857238bff304b` ("W98 the cutscene loader fixed + the ended letterbox retract", 2026-12-13 10:58:31Z) — verified == origin/main tip (`git ls-remote origin main` → c1cc7840...). Working tree clean at HEAD.
- Reference: PoC `7d77b2e` (W98-d, the twin-sync reference). Pre-sync twin baseline: `0031710` (W97). PoC pre-delta baseline: `0ad09c3` (W97). PoC main at audit time: `5f70ba1`.
- Read-only audit: no repo modifications, no branches/PRs/pushes. All evidence commands reproducible from this file.

---

## 1. The 6 claimed byte-copy TUs — VERDICT: ALL 6 BYTE-IDENTICAL (no drift, not even header comments)

Method: `diff` + `md5sum` of `git -C repos/PoC show 7d77b2e:src/<TU>` vs the twin working-tree file at HEAD (== c1cc784, clean).

| TU | lines | diff exit | MD5 (PoC 7d77b2e == twin c1cc784) | vs PoC main 5f70ba1 |
|---|---|---|---|---|
| sh1_dms.c | 895 | 0 (identical) | 29e30a2b8fd963f7d46c7579f8853946 | identical |
| sh1_anm.c | 1878 | 0 (identical) | fc1c7a222d83e0ace108633ad20cdf57 | identical |
| sh1_playback_selfview.c | 975 | 0 (identical) | d4a450a0624044102ea3e9ee19410769 | identical |
| sh1_camdat.c | 899 | 0 (identical) | de74ebcc47c5b97eeefc4c3bfff9f3a1 | identical |
| sh1_render.c | 2694 | 0 (identical) | 41e6c143a2626fe9f24ba48884982320 | identical |
| sh1_tvnoise.c | 2340 | 0 (identical) | 53da50120fadbcfbf140e6f4bda39611 | identical |

Zero diff lines on all six — the "byte-copied, byte-identical to PoC main" claim is exact. No header-comment drift exists at all (nothing to check against 0031710 headers). Bonus: all six are also identical to PoC main `5f70ba1` (PoC has not moved these files past 7d77b2e), so the twin is current against PoC main too on these TUs.

Pre-sync deficit check (W97 baseline): at 0031710 all six were already identical to PoC 0ad09c3 — i.e. the twin entered W98 clean, and the W98 delta (below) is the only thing that landed. The claimed V45 E1-F1 deficit (sh1_tvnoise.c slideDoor parity, PoC PR #360) lived in the 0ad09c3..7d77b2e window and is closed by the byte-copy.

## 2. sh1_main.c 3-way — VERDICT: CLEAN (grafts byte-untouched; body == PoC except the 3 known pre-existing W96 comment forms)

### 2a. PoC 7d77b2e vs twin c1cc784 — full diff = 5 hunks, all accounted for

`diff -u` (853 lines, 5 hunks) — every hunk classified:

| Hunk | PoC lines | Twin lines | Class | Content |
|---|---|---|---|---|
| 1 | -292,23 | +292,15 | W96 comment form #1 + #2 (comment-only; code lines identical) | PoC's long "W96: the map0_s00 case-0 boot VERBATIM (MapEvent_CutsceneOpening, map0_s00_2.c:108-131)..." comment + separate "the engine's own load gap..." comment vs the twin's single shorter W96 comment |
| 2 | -363,10 | +355,7 | W96 comment form #3 (comment-only; code identical) | PoC's 4-line "W96: the player's anim status returns to the standing default (the --chara boot's own: the sharedFunc's PlayerState_WalkForward entry status 4 ...)" vs twin's 1-line "/* W96: the player's anim status returns to the standing default */" |
| 3 | -1923,9 | +1912,776 | GRAFT — pure insertion, **0 deleted PoC lines** | The whole `#ifdef __ANDROID__ ... #endif /* __ANDROID__ backend */` block (twin 1918–2678) + the `#elif defined(__ANDROID__)` dispatch (twin 2683) |
| 4 | -3357,6 | +4113,15 | GRAFT — pure insertion | The `--hw gles|vk` flag block `#if defined(__ANDROID__) && defined(SH1_HW_RENDER) ... #endif` (twin 4118–4127) |
| 5 | -5857,8 | +6622,9 | GRAFT — tail | PoC's 5 trailing blank lines replaced by the tail seam `#ifdef SH1_HW_RENDER / #include "sh1_hw_render.c" / #endif` (twin 6625–6630) |

Code statement in hunks 1–2 is byte-identical on both sides (`sh1_cutscene_border_force_show(); sh1_screen_fade_timestep_reset(); sh1_screen_fade_tick(0, 0); sh1_cutscene_event_fade_cmd(1, 0, 0 /*Black*/, 3 * 4096 /*Q12(3.0)*/);` and `sh1_anm_player_set_status(4);`).

### 2b. The three W96 comment forms are PRE-EXISTING drift (not introduced by c1cc784)

- The twin's comment text is byte-identical between 0031710 and c1cc784 at both sites:
  - twin 0031710:271–278 == twin c1cc784:295–302 (the short case-0 boot comment)
  - twin 0031710:326 == twin c1cc784:358 (the one-line disarm comment)
- PoC 0ad09c3 ALREADY had the long forms (PoC 0ad09c3:271–294) — the divergence predates W98 (the twin kept its W96-era wording at the W97 sync; the W97-baseline diff PoC-0ad09c3-vs-twin-0031710 shows the same two comment hunks: `@@ -268,23 +268,15 @@` / `@@ -331,10 +323,7 @@`).
- Neither side's comment text changed inside the W98 delta (the delta hunks don't touch these comments — see §3).

### 2c. The 4 graft regions — byte-untouched from 0031710 (region-body compare 761/10/7 verified)

| Region | 0031710 lines | c1cc784 lines | cmp result |
|---|---|---|---|
| R1: `#ifdef __ANDROID__` ANativeWindow backend block | 1803–2563 | 1918–2678 | IDENTICAL — 761 lines |
| R2: `#elif defined(__ANDROID__)` dispatch line in run_realtime | 2568 | 2683 | IDENTICAL — 1 line |
| R3: `--hw` flag block (`#if defined(__ANDROID__) && defined(SH1_HW_RENDER)` .. `#endif`) | 3998–4007 (10 body lines; 3996–4007 with the 2-line lead comment = 12) | 4118–4127 | IDENTICAL — 12 lines incl. lead comment |
| R4: tail `#ifdef SH1_HW_RENDER / #include "sh1_hw_render.c" / #endif` (with 3-line comment) | 6475–6480 | 6625–6630 | IDENTICAL — 6 lines |

This matches the commit claim "the 4 __ANDROID__ graft regions byte-untouched, region-body compare 761/10/7 lines identical" (761 = R1, 10 = R3 body `#if`..`#endif`, 7 = R4 with the preceding blank; R2 is the 1-line `#elif`). PoC 7d77b2e's sh1_main.c contains **0** occurrences of `__ANDROID__` (grafts exist only in the twin, as designed).

## 3. Delta completeness (PoC 0ad09c3..7d77b2e → twin) — VERDICT: COMPLETE, ZERO MISSING HUNKS

- `git -C repos/PoC diff --stat 0ad09c3..7d77b2e -- <7 TUs>` == **573 insertions(+), 155 deletions(-)** across exactly 7 files — the commit's "git diff --stat == 573+/155- exactly" claim VERIFIED.
- The PoC delta over ALL of `src/` touches exactly those 7 TUs and nothing else → no other engine file changed, so nothing outside the 7 could be missing.
- The 6 byte-copy TUs: byte-identical to the delta's end state (§1) — the full delta is present by construction. Per-TU applied-delta check (twin 0031710→c1cc784 vs PoC 0ad09c3→7d77b2e): numstat matches AND the sorted multiset of changed lines is IDENTICAL for all six:

| TU | PoC delta | twin applied delta | multiset |
|---|---|---|---|
| sh1_dms.c | +30/−11 | +30/−11 | IDENTICAL |
| sh1_anm.c | +149/−25 | +149/−25 | IDENTICAL |
| sh1_playback_selfview.c | +51/−16 | +51/−16 | IDENTICAL |
| sh1_camdat.c | +133/−72 | +133/−72 | IDENTICAL |
| sh1_render.c | +15/−1 | +15/−1 | IDENTICAL |
| sh1_tvnoise.c | +18/−3 | +18/−3 | IDENTICAL |

- sh1_main.c: PoC delta numstat **+177/−27**, 16 hunks; twin applied delta (0031710→c1cc784) numstat **+177/−27**, 16 hunks; sorted multiset of changed lines IDENTICAL (byte-for-byte). Every PoC delta hunk (the B1-F1/B4-F1 scratch-swap load, B4-F3 pre-arm camera POSE restore, B4-F4 re-arm light restore, 4th resolver form, key-edge repeat filter, ended-at-driver-cap disarm, etc.) is present in the twin. **No missing hunk.**
- Untouched-but-checked TUs (the "no PoC delta since 0ad09c3" claim): sh1_fx_pass.c, sh1_lens_flare.c, sh1_preview.c, sh1_scene.c, sh1_water.c, sh1_raster.c, sh1_mapdata.c are all byte-identical to PoC 7d77b2e at c1cc784. sh1_hud.c / sh1_billboard.c / sh1_env.c differ from PoC 7d77b2e ONLY by pure-insertion v33.8-WP graft hunks (e.g. sh1_hud.c `194a195,225` live_apply_env_transition; sh1_billboard.c `567a568,622` sh_clz32/sh_progress_weight; sh1_env.c `293a294,307` transition state fields + `471a486,495` the v43 WA1-1 primType clear) — all pre-existing, allowed by the twin contract, untouched by c1cc784.

## 4. Version + build state

### 4a. version.properties — CONSISTENT

`version.properties` (repo root; consumed by `app/build.gradle:55` via `file('../version.properties')`):
```
-versionName=1.60.0
-versionCode=69
+versionName=1.61.0
+versionCode=70
```
Matches the commit message "Version 1.60.0 -> 1.61.0 (code 69 -> 70)". Current HEAD file: `versionName=1.61.0` / `versionCode=70`.

### 4b. The version-bump-on-asset-update CI — workflow intact, references the right files

`.github/workflows/android.yml` (unchanged by c1cc784):
- bump job `needs: [anim-gate, unit-tests]`, push-to-main only;
- ASSET set = `app/src/main/assets/` → PATCH bump; CODE set = `app/src/main/cpp/ app/src/main/java/ app/src/main/res/ app/src/main/AndroidManifest.xml app/build.gradle build.gradle settings.gradle app/proguard-rules.pro gradle.properties gradle/ .github/workflows/` → MINOR bump; versionCode +1 each. The user's "every asset update bumps the version" contract is wired correctly.

### 4c. FINDING W10B-F1 (VERIFIED, MEDIUM — release pipeline, not engine): the c1cc784 push is CI-RED and v1.61.0 has NO tag/release

- c1cc784 carries the version bump in-commit (a manual bump). The workflow's W75-a5 guard (android.yml:93–101) makes the bump job FAIL LOUDLY on any pushed range that modifies version.properties. Verified from the actual GitHub run (push of c1cc784, run created 2026-12-13T11:03:10Z):
  - unit-tests: success; anim-gate: success; **bump: FAILURE** at step "Detect changes and bump the version (asset=PATCH, code=MINOR)" — log verbatim: `FATAL: the pushed range itself modified version.properties (a manual version bump). This job only ever tags the bot-computed` ... `##[error]Process completed with exit code 1.`; build: SKIPPED; verify-release: SKIPPED.
- Consequence (verified via `git ls-remote` + releases API): **no `v1.61.0` tag exists on origin; no release; no APK built for the W98 state.** The guard's own message documents the recovery: "Tag the manual version yourself (the versionName now in version.properties)" — i.e. a manual `v1.61.0` tag push (the `tags: ['v*']` on-demand path) is still pending.
- Pre-existing pattern, same class: the W96/W97 manual bumps 1.58.0/1.59.0 are also untagged (only v1.60.0 exists in the v1.5x/1.6x range, from the bot path after e020283).

### 4d. FINDING W10B-F2 (VERIFIED, HIGH for the release pipeline — pre-existing, NOT caused by c1cc784): the android-ci build job fails at the smoke test — 5 orphan GLBs

- The push of e020283 (PR #97, 2026-12-13T10:50Z — the first push after the W97 staging that reached the build job): bump success (tag v1.60.0 at f1a30f1), **build FAILURE** at step "Smoke test — verify the APKs exist, are zips and contain the native lib + the scene corpus", log verbatim:
  `AssertionError: GLBs without a camdat models[] entry (invisible in the picker): ['AR.glb', 'COC.glb', 'HERO.glb', 'SRL.glb', 'THRFF03.glb']`
  and verify-release: FAILURE ("tag exists without both APK assets").
- Still true at HEAD c1cc784 (verified in the tree): `app/src/main/assets/sh1/` has 66 GLBs; `camdat.json` `models[]` has 61 entries; AR/COC/HERO/SRL (chara actor GLBs, staged W94-G2 a268a19, re-emitted W97 0031710) and THRFF03.glb (cutscene room, staged W95-T1 b7009ae — "THRFF03 is NOT a camdat model") are all absent from models[] — deliberate staging, but it trips the w58 smoke guard (`assert not orphans`).
- Net effect: the last published release with APKs is **v1.53.0 (2026-12-10)**; v1.60.0 is an orphaned tag with no release; v1.61.0 has no tag; the next push that reaches the build job will fail at smoke again until the guard learns the chara/cutscene GLB class (e.g. an allow-list) or the GLBs move out of the smoke's corpus set. Engine fidelity is unaffected; the W98 commit's own verification ("host engine build OK", graft gate, anim suite) is a host-path claim and did not cover the APK smoke.

## 5. cutscene_ui HW-tail gap — VERDICT: STILL OPEN (unchanged by c1cc784, as expected)

- c1cc784 did NOT touch sh1_hw_render.c (not in its 8-file stat). Range 0031710..c1cc784 over the file = **+23/−0, all from e020283 (PR #97, the W87-B light-overlay stages)** — the commit's provenance claim verified; nothing after 0031710 added the cutscene draws.
- `grep -n "sh1_cutscene_ui_draw\|sh1_mapdata_debug_draw" app/src/main/cpp/sh1_hw_render.c` → only a COMMENT mention (line 2774); zero call sites.
- The HW draw tail ends at (sh1_hw_render.c:2778–2780):
  ```c
      fx_light_overlap_fans(fb, R, cam);
      g_dbgFrame++;
  }
  ```
- The SW twin tail (sh1_water.c, byte-identical to PoC src/sh1_water.c) has (4174, 4181, 4186):
  ```c
      fx_light_overlap_fans(fb, R, cam);
      ...
      sh1_cutscene_ui_draw(fb);
      ...
      sh1_mapdata_debug_draw(fb, R, cam, &viewProj);
  ```
- The gap is self-documented in the HW tail (sh1_hw_render.c:2771–2778): "(The twin continues with the W90b/W96 cutscene UI layer, sh1_cutscene_ui_draw at sh1_water.c:4181 — the HW tail still lacks it; flagged for the owning wave, NOT silently ported here: the cutscene surface's Android presentation is the primary's call.)"
- Status: **OPEN** — on the HW (GLES/Vulkan) renderer, the cutscene letterbox bars + screen fade (and the mapdata debug overlay) are not drawn. Flag remains on the primary's to-do list.

## 6. Sanity: c1cc784 touched ONLY the 7 engine TUs + version.properties

`git show c1cc784 --stat`: exactly 8 files — app/src/main/cpp/{sh1_anm.c, sh1_camdat.c, sh1_dms.c, sh1_main.c, sh1_playback_selfview.c, sh1_render.c, sh1_tvnoise.c} + version.properties (8 files, +575/−157 = the PoC 573/155 + version 2/2). NO assets, NO Java, NO gradle, NO workflows, NO sh1_hw_render.c. Matches the claim "ASSETS: none". Clean.

---

## Verdict summary

| Check | Verdict |
|---|---|
| 6 byte-copy TUs vs PoC 7d77b2e | **PASS** — all byte-identical (MD5-verified), also identical to PoC main |
| sh1_main.c grafts vs 0031710 | **PASS** — 4 regions byte-untouched (761/12/6-line regions + 1-line #elif) |
| sh1_main.c body vs PoC 7d77b2e | **PASS** — differs only by grafts + the 3 pre-existing W96 comment forms |
| Delta completeness (0ad09c3..7d77b2e) | **PASS** — 573+/155- exact; per-TU numstat + changed-line multiset identical; 16/16 sh1_main.c hunks; zero missing |
| Version 1.61.0/70 | **PASS** (consistent) |
| Bump-on-asset-update CI wiring | **PASS** (right path sets) |
| CI/release state at HEAD | **FAIL (process)** — W10B-F1 (bump-guard FATAL, v1.61.0 untagged/unreleased) + W10B-F2 (smoke orphan-GLB failure, v1.60.0 orphaned tag; last shipped APK v1.53.0) |
| cutscene_ui HW-tail gap | **OPEN** (unchanged; documented in-code) |
| Accidental asset/Java changes | **NONE** (8 files only) |

**Engine twin fidelity: 100% — no infidelities found. All defects found are release-pipeline/process, none introduced by c1cc784's engine content.**

### Next actions recommended
1. (Primary) Resolve W10B-F2: teach the smoke guard the chara/cutscene GLB class (allow-list AR/COC/HERO/SRL/THRFF03 or move them out of the asserted corpus set) — otherwise every future build run fails at smoke.
2. (Primary) Ship the W98 state: push tag `v1.61.0` manually (the W75-a5 guard's documented recovery) once the build can go green — or fold a fix-forward commit (without touching version.properties) so the bot can tag.
3. (Primary, existing to-do) Port sh1_cutscene_ui_draw (+ sh1_mapdata_debug_draw) into the HW draw tail (sh1_hw_render.c after line 2778) when the cutscene-on-HW surface decision lands.

## Evidence artifacts in this directory
- diff_sh1_{dms,anm,playback_selfview,camdat,render,tvnoise}.txt — empty (identical) 
- main_poc_vs_twin.diff — PoC 7d77b2e vs twin c1cc784 sh1_main.c (5 hunks)
- main_w97base_poc_vs_twin.diff — PoC 0ad09c3 vs twin 0031710 sh1_main.c (baseline, same 5-hunk shape)
- twin_w97_to_w98_main.diff — twin 0031710→c1cc784 sh1_main.c (16 hunks, +177/−27)
- poc_delta_main.diff — PoC 0ad09c3→7d77b2e sh1_main.c (16 hunks, +177/−27)
- poc_sh1_main_{0ad09c3,7d77b2e}.c, twin_sh1_main_{0031710,c1cc784}.c — extracted versions
- graft1..graft4 region extracts (0031710 vs c1cc784, all cmp-identical)
- poc_delta_lines.txt / twin_delta_lines.txt — sorted changed-line multisets (cmp-identical)
