# AUDIT W10-D — V46 PR Integrity Forensics (all 40 open PRs)

Agent: Audit_Fleet_W10D_PRGuard · Task W10-D · Read-only audit (no repo writes, no pushes, no comments posted)
Repos audited (current origin mains):
- sh-clock/PoC @ `5f70ba1` (main; was 7801eaa at wave-cut; includes W98 5c4d23e, W98-b 07abf43, W98-c c2505fa, W98-d 7d77b2e, W99-a 821d114)
- sh-clock/Wallpaper @ `c1cc784` (main; was 0031710)
- sh-clock/lively @ `01062fb9` (core-separation; PR #40 base was df58076f)

---

## 1. PoC PR #375 (audit-v46/ct-url-mirror-precedence) — conflict forensics

### PR data
- head.sha `761e71c7b420cd706fbfc8cc1032f9abece17eea` (single commit on merge-base), base.sha `5a0cbec` (main at open time)
- merge-base with origin/main: `a7c13b8` ("bump version to 33.189") — i.e. the PR branch is 1 commit ahead of a7c13b8; main has since moved a7c13b8 → 5f70ba1 (16 commits).
- Commits touching tools/camtrack.html in `a7c13b8..origin/main`: e7e6db2 (#353), 329ceba (#351), b5c6619 (#358), 50a897f (#360), e4b300c (#354), 4681d27 (#357), c90589d (#356), 29d8680 (#355) — camtrack.html delta 225+/24-.

### Where the mechanical forward-apply actually fails (reproduced)
`git apply --check /tmp/pr375.diff` against a checkout of origin/main's camtrack.html:
```
error: patch failed: tools/camtrack.html:6024
error: tools/camtrack.html: patch does not apply
```
Hunk-by-hunk test (7 hunks): hunk @5484 (N-key guard) **OK**, @5500 (K-key guard) **OK**, @5999 (cliCommand envpair precedence) **OK**, **@6024 (cliCommand flashlight) FAIL**, @6036 (urlParams envpair) **OK**, **@6054 (urlParams flashlight) FAIL**, @6565 (DOC_STRING) **OK**.
→ The reported ":5484" label was inaccurate; the failing hunks are the two flashlight hunks (:6024/:6054 old-file numbering).

### Cause — a TRIVIAL CONTEXT-SHIFT collision, not a semantic overlap
The PR's failing hunks carry as **trailing context** the dither-emission line that main's commit `4681d27` (V45 G3-F3, PR #357) rewrote:

PR #375 hunk @6024 (context lines, unchanged by the PR):
```js
     if (U.lensFlare !== 0) parts.push(`--lensflare ${U.lensFlare}`);
-    if (fx ? U.fxOffFlash : V.env.isFlashlightOn) parts.push('--flashlight');
+    if (ph ? U.phaseFlash === true : fx ? U.fxOffFlash : V.env.isFlashlightOn) parts.push('--flashlight');
     if (!V.psxWobble) parts.push('--modern');
     if (V.dither) parts.push('--dither');          // ← PR's context line
```
Main @5f70ba1 (camtrack.html:6084) has rewritten that context line (4681d27):
```js
    if (!V.dither) parts.push('--no-dither');
```
Same for the URL mirror: PR context `if (V.dither) q.set('dither', '1');` vs main :6120 `if (!V.dither) q.set('dither', '0');`.
**Neither of the PR's own changed lines (the flashlight precedence lines) was touched on main** — the collisions are pure 3-line-context bleed from an adjacent line 3 lines below.

### GitHub's real merge: CLEAN
- `git merge-tree --write-tree origin/main origin/audit-v46/ct-url-mirror-precedence` → tree `11f9c30fd01f48a02297d9919b8d025be3d717e7`, **rc=0, zero conflicts**. The merged file contains BOTH sides: `:6101 if (ph ? U.phaseFlash === true : fx ? U.fxOffFlash : V.env.isFlashlightOn) parts.push('--flashlight');` (PR's fix) AND `:6109 if (!V.dither) parts.push('--no-dither');` (main's #357 fix), likewise `:6140`/`:6148` for the URL mirror.
- GitHub API (re-queried live): **`mergeable: True`, `mergeable_state: clean`** — the PR merges via the GitHub button TODAY with no conflict. The mechanical checker's `git apply` (context-exact patch, no 3-way) is the only thing that fails.

### Is the fix still needed on current main? YES — all six targets still pre-fix (main @5f70ba1):
- `tools/camtrack.html:6054` `const [a, b] = fx ? U.fxOffPair : ph ? U.phasePair : [V.envPair0, V.envPair1];` (fx-first, inverts the writer)
- `:6094` `q.set('envpair', (fx ? U.fxOffPair : ph ? U.phasePair : [V.envPair0, V.envPair1]).join(','));`
- `:6076` `if (fx ? U.fxOffFlash : V.env.isFlashlightOn) parts.push('--flashlight');`
- `:6112` `if (fx ? U.fxOffFlash : V.env.isFlashlightOn) q.set('flashlight', '1');`
- `:5535-5536` `if (k === 'n' && !e.ctrlKey && !e.metaKey) { cycleNight();` and `:5549` `} else if (k === 'k' && !e.ctrlKey && !e.metaKey) {` — no `U.effectsOff` guard in either branch
- `:6629` DOC_STRING still `offset[3] m (camera-local; the verbatim Game_FlashlightAttribsSet anchor -0.08,-0.28,0.12)` without the ENGINE-frame/glTF-frame note

### Recommended resolution: **(a) LEAVE the PR as-is** (no force-push, no v47 branch)
GitHub's 3-way merge resolves it cleanly; the "conflict" is a git-apply artifact. A comment to the owner should say exactly: the mechanical git-apply failure comes from #357 (4681d27) rewriting the dither-emission line 3 lines below the PR's flashlight edits in cliCommand/urlParams; GitHub reports the PR mergeable-clean.
Only if the fleet's pipeline REQUIRES `git apply` cleanliness would option (b) apply — a branch `audit-v47/ct-url-mirror-precedence` carrying the identical 7 hunks with only two context lines re-based: hunk @6024's trailing context `if (V.dither) parts.push('--dither');` → `if (!V.dither) parts.push('--no-dither');` (plus its new comment block), hunk @6054's `if (V.dither) q.set('dither', '1');` → `if (!V.dither) q.set('dither', '0');`. NOT created (read-only mandate; also unnecessary).

---

## 2. Wallpaper PR #99 (audit-v46/hw-halfpixel) — binary integrity check

### PR data
- head `df3c4b1` (single commit), base = old main `0031710`; **merge-base with origin/main = `0031710`** (main moved 0031710 → c1cc784 after the branch was cut).
- PR's OWN delta vs merge-base (exactly the intended change, 4 files, no more):
  - `app/src/main/cpp/sh1_hw_shaders.h` (GLES VS half-pixel shift) +15/−
  - `app/src/main/cpp/sh1_hw_vk_spv.h` (re-synced embedded SPIR-V array) 186 changed
  - `app/src/main/cpp/vk/hw_mesh_vk.vert` +5 (source shader delta present: `ndc.x += 1.0 / u_fbSize.x; ndc.y += 1.0 / u_fbSize.y;`)
  - `app/src/main/cpp/vk/hw_mesh_vk.vert.spv` Bin 3280 → 3576 bytes
- The big `git diff origin/main..PR --stat` (13 files, 277+/684−) is the TWO-DIRECTIONAL artifact of main's c1cc784 engine-TU wave being absent from the PR branch — merging does NOT revert those (normal for any PR based behind main).

### Main's vk dir since merge-base: UNCHANGED
- `git diff 0031710..origin/main -- app/src/main/cpp/vk/` → **EMPTY**. Main's `hw_mesh_vk.vert.spv` blob is byte-identical to the merge-base version (`git diff --quiet 0031710 origin/main -- ...vert.spv` → IDENTICAL).
- c1cc784 touched: sh1_anm.c, sh1_camdat.c, sh1_dms.c, sh1_hw_render.c, sh1_main.c, sh1_playback_selfview.c, sh1_render.c, sh1_tvnoise.c, version.properties — **ZERO overlap with the PR's 4 files** (`git diff 0031710..origin/main --stat -- <PR's 4 files>` empty).

### Real merge: CLEAN
- `git merge-tree --write-tree origin/main origin/audit-v46/hw-halfpixel` → tree `6deb5f35d7b9301a3fa8f599aef2270e6523b966`, **rc=0, zero conflicts**; the merged tree's `.spv` blob `5da75d28aaa945f16b575952c0969de8f40619c1` == the PR's `.spv` blob exactly.
- GitHub API: **`mergeable: True`, `mergeable_state: unstable`** ("unstable" = merge commit's CI status not green/pending, NOT a conflict; "dirty" would be the conflict state).

### Verdict: **CLEANLY MERGEABLE.**
The mechanical "binary patch conflict" is `git apply`'s inability to place a binary hunk without blob-level 3-way context; GitHub's real merge takes the PR's .spv wholesale because main never touched the file. The intended source-shader delta is present and the only binary change is the re-synced SPIR-V.

---

## 3. Premise sweep — PoC engine-file PRs (main @ 5f70ba1)

Method: fetched each PR's .diff, read the PR's target "before" lines, then quoted the CURRENT main lines. All engine PRs: **STILL-VALID** (the W98/W98-c/W99-a waves did not land any of these fixes).

| PR | Target on current main (verbatim, file:line) | Verdict |
|----|----|----|
| **#368** anm-chara-kfrange | `src/sh1_anm.c:1444-1446`: `if (c->hasAnm && !c->isPlayer) {` / `c->kfStart = 94;` / `c->kfEnd = c->anm.keyframeCount - 1;` — unconditional 94 seed, inverted range for ANMs < 94 kf still possible | **STILL-VALID** |
| **#369** anm-joints-count-gate | (a) `src/sh1_anm.c:1046` — after the W98 WEIGHTS_0 validation block the code goes straight to `int haveNrm = (nrmAcc >= 0 && glb_accessor(g, nrmAcc, &nv) &&` — NO `jv.count != pv.count` gate anywhere (rg: 0 hits); (b) `src/sh1_anm.c:1512` `for (int i = dst->itemCount - 8; i < dst->itemCount; i++) {` — unclamped (negative start for <8-item scenes) | **STILL-VALID** |
| **#370** selfview-noise-basis | `src/sh1_playback_selfview.c:952-958`: `/* re-orthonormalize (Gram-Schmidt from F) */` … `up[0] = right[1] * f[2] - right[2] * f[1];` (the up-row recompute wipes the m10..m12 noise); `:968` `cp.q = quat_from_lookat(cp.pos, tgt);`, `:972` `(void)up;`; no `quat_from_basis` in sh1_math.c/sh1_playback_selfview.c | **STILL-VALID** |
| **#371** snow-oom-nan-guards | `src/sh1_snow.c:198` & `:373` `if (y < lo || y > hi) continue;` (NaN passes); `:243` `smp = (int *)malloc(sizeof(int) * (size_t)nSmp);` with NO `if (!smp)` after (the :264 LINE-branch malloc has the pre-existing w10 guard at :265 — the :243 one does not); `:334` `S->gh = (int16_t *)malloc(...)` unguarded; `:388` dilate `src` malloc unguarded | **STILL-VALID** |
| **#372** auto-actor-roster-map | `src/sh1_anm.c:791-795` ANM_DMS_NAMES lacks ARSI/ARIS (`{ "CYBL", "Cybil" }, { "ALES", "Alessa" }, { "AR", "Alessa" },` and no ANM_CHARA_STEMS / sh1_anm_dms_glb_stem anywhere); `src/sh1_main.c:4184-4187` `for (int d = 0; dirs[d] && !found; d++) { snprintf(cand, sizeof(cand), "%s/%s.glb", dirs[d], roster[a]);` — direct-name probe only | **STILL-VALID** |
| **#373** fxease-restart-reset | `src/sh1_main.c:798` `g_flaresys.nowEffRate = 0;        /* v41-E2 mirror: the per-shot` is the LAST entry of the restart reset list; `:802` goes straight to `/* V45 audit (E-9): the R2 (self) view RUNTIME state` — NO `g_fxEasePending = 0;` in sh1_main.c (rg: 0 hits in file) | **STILL-VALID** |
| **#374** inflate-kraft-slerp-eps | `src/sh1_inflate.c:31` `static void huff_build(Huff *h, const short *lengths, int n) {` (void, no Kraft residual); `:131` `huff_build(&cl, lengths, 19);` unchecked; `:155-156` `Huff lc; huff_build(&lc, lengths, nlit); Huff dc; huff_build(&dc, lengths + nlit, ndist);` unchecked; `src/sh1_math.c:85` `if (sqrSinHalf <= 1e-12) {   /* three.js Number.EPSILON branch: lerp */` (PR: DBL_EPSILON 2.2204460492503131e-16) | **STILL-VALID** |
| **#381** selfview-dt-trunc | `src/sh1_playback_selfview.c:648` `V->mvSpd = R2_MUL(dist, R2_Q12(30.0));` — the x30 form (R2_DT_Q12=136 exists at :423 but is not used for mvSpd) | **STILL-VALID** |
| **#382** vcam-through-door-mix | `src/sh1_vcam.c:1477-1478` comment `* no-op; the PoC has no Harry bone matrix, so the rate-0 early return is` / `* exact for the PoC's reachable cameras and documented for SELF_VIEW.   */`; `:1494` `watch_tgt_pos[0] += vc_mul_fixed(w_p->cam_pos.vx - watch_tgt_pos[0], 0, VC_Q12_SHIFT);` — the stubbed literal-rate-0 position mix, y/z terms absent | **STILL-VALID** |
| **#383** raster-fade-tile-nodither | `src/sh1_raster.c:1572` `void sh1_cutscene_ui_draw(Frame *fb)` (one-arg pre-fix signature); `:1575` `int dither = 1;   /* both DR_MODEs ship dtd=1 (0xE1000240) */` (TILE dithers under it) | **STILL-VALID** |
| **#384** raster-texel-bias | `src/sh1_render.c:1470` `int v = (s * 32 + 16) / (2 * len);` (pixel-center form); `:1588` & `:1809` `int u = (int)(numU / area);` (plain floor); `src/sh1_water.c:286-287` `int u = u0 + (int)((u1 - u0) * ua); int v = v0 + (int)((v1 - v0) * vb);` (no +0.5 bias) | **STILL-VALID** |
| **#389** selfview-warp-edge | `src/sh1_playback_selfview.c:659` `int edge = want && !V->active;      /* the entry transition           */` — the want-edge form (prevHeld field exists :528/:690/:889 from W98 but is not used for the edge) | **STILL-VALID** |

## 3b. PoC camtrack PRs spot-check (main @ 5f70ba1, tools/camtrack.html unless noted)

| PR | Target on current main (verbatim, file:line) | Verdict |
|----|----|----|
| **#362** ct-url-parse-gates | `:6174-6175` `const m = q.get('envpair').split(',').map(Number);` / `if (m.length === 2 && m.every(isFinite)) { a = m[0]; b = m[1]; }` (permissive); `:6199` `if (q.has('dayenv')) U.dayEnv = Math.max(0, Math.min(20, num('dayenv', 1)));`; `:15532` `fovDeg: isFinite(gi('fovDeg')) ? gi('fovDeg') : 60` (no 0..180 gate) | **STILL-VALID** |
| **#363** ct-editor-rail-ghost | `:9427` `if (tr.type === 'circle' && tr.arcBounds && tr.arcMaxDeg > tr.arcMinDeg) {` and `:9521` `if (v.ghost) { v.ghost.geometry.dispose(); v.ghost.visible = tr.type === 'circle' && tr.arcBounds && tr.arcMaxDeg > tr.arcMinDeg; }` | **STILL-VALID** |
| **#364** ct-json-twin-rules | `:10243` `function sh1xJn(e, k, d) { const v = e ? e[k] : undefined; const n = +v; return (v !== undefined && isFinite(n)) ? n : d; }` (loose +v); `:10430` `w.horiz = sh1xJb(s, 'horizontal', w.horiz !== 0) ? 1 : 0;` (sh1xJb, 5 call sites on main); `:12149` `const tvEl = (x) => (typeof x === 'number' ? x : x === true ? 1 : 0) | 0;` (no saturate) | **STILL-VALID** |
| **#365** ct-camdat-panel | `:15628` `const list = fa.concat(zc).filter(camOk);` (no 32-cam cap); `:15696` `tr.fovDeg = r4(gameFovOf(fa, c.fovDeg));` (no strict gate); `:15772` `lastZoneRow = fa.zone;`; `:15096` `const bucket = Math.floor(zm * 256) >> 3;   /* V44 D-3: corner SZ truncates */` | **STILL-VALID** |
| **#366** ct-panel-sync | `:5713` syncFxUI ends at `if (SV) host.querySelector('#tgl-dither').checked = SV.V.dither;` `}` — the four World&Weather mirror lines (#lensflare-sel/#tgl-psx/#tgl-snow/#tgl-engine) absent | **STILL-VALID** |
| **#367** docs-citation-drift | `AUDIT.md:157` still carries `(\`opts.ps1 = 1\`, sh1_main.c:1466; ... force it, :1647-1657; ...)` (real lines now 1988/2210-2221); `AUDIT.md:808` `2. **--snow-seed is dead** (snow_reset at fog_poc.c:6914 clobbers` (moved to src/sh1_rain.c + resolved); WORKLOG.md also still has sh1_main.c:1466 | **STILL-VALID** |
| **#376** ct-camyaw-frame | `:13771` `camYawDeg: Math.atan2(_wfFwdV.x, _wfFwdV.z) * (180 / Math.PI),` — the engine-frame form (PR: GLTF-frame psi=180−theta) | **STILL-VALID** |
| **#377** ct-audio-twin-rules | `:8711` `for (const row of aud.bed) {`, `:8715` `sfxId: row.sfxId | 0,` — permissive coercions, no strict jint/jintb gates | **STILL-VALID** |
| **#378** ct-numeric-stale-forms | `:842` `return yAry[kukanNo] + Math.trunc((yAry[kukanNo + 1] - yAry[kukanNo]) * amari / kukanW);`; `:2886` `return l1*ay + l2*by + l3*cy;`; `:14677` `if (md > 0.5) {` | **STILL-VALID** |
| **#379** ct-scene-coercions | `:2668` `return { boot: ok ? Math.max(0, Math.min(6, f17)) : 0, raw: f17 };`; `:10383` `if (p) { a.pos = [+p[0], +p[1], +p[2]]; }`; `:10501` `if (typeof e.eventGate === 'string' && e.eventGate.indexOf('|') >= 0) {` | **STILL-VALID** |
| **#380** ct-stale-c-sync | `:1524-1527` the V53 water-light block still present: `* camera (the owner's report: the water effects follow the` / `* player, not the light). Falls through to the trailing anchor` / `* when there is no water / the ray misses the plane.           */` / `let wx, wy, wz, rayHit = false;` — the JS twin still carries the water-ray default anchor the C retired | **STILL-VALID** |

## 3c. PoC tools/CLI PRs (main @ 5f70ba1)

| PR | Target on current main (verbatim, file:line) | Verdict |
|----|----|----|
| **#385** ripper-input-guards | `tools/ipd2gltf.py:3427` `bank = _vab_for(resolver, ov.get("vab"))` (unguarded); `:7952` `_MAP_DATA_TABLE = json.load(open(path))` (corrupt JSON kills the export) | **STILL-VALID** |
| **#386** ripper-sin-trunc | `tools/ipd2gltf.py:4282` `aq = sin_v // 30                      # int div, verbatim` — Python floor division (wrong for sin_v<0, i∈{3,7,11}) | **STILL-VALID** |
| **#387** ilm-audit-spec-pins | `src/sh1_anm.c:1207` `* row-major files (translation at flat[3,7,11]) are detected by the` (legacy tolerance still accepted); `tools/tests/ilm_chara_audit.py:18` `#   F. JOINTS_0 < boneCount everywhere, WEIGHTS_0 == 1.0, UVs within [0,1].`; `tools/ilm2gltf.py:745` `# (max joint index 17 << 255).` (stale Harry-18 max) | **STILL-VALID** |
| **#388** cli-strict-parse | `src/sh1_main.c:2352` & `:2371` `if (sscanf(argv[++i], "%d,%d", &p0, &p1) == 2) {` (no tail/domain checks); `:2417` `g_mapLinkLoad = !!atoi(argv[++i]);`; `:2457` `g_userLightAheadM = (float)atof(v + 6);` | **STILL-VALID** |
| **#375** | See §1 — all six targets pre-fix (fx-first mirrors :6054/:6094, flashlight :6076/:6112, unguarded N/K :5535/:5549, DOC_STRING :6629) | **STILL-VALID + mergeable-clean** |

---

## 4. Wallpaper sweep (main @ c1cc784)

Engine TUs touched by c1cc784: sh1_anm.c, sh1_camdat.c, sh1_dms.c, **sh1_hw_render.c** (:2728/:2753 — the W87-B light-overlay region), sh1_main.c, sh1_playback_selfview.c, sh1_render.c, sh1_tvnoise.c, version.properties. Our HW-file PRs: #98 (sh1_hw_render.c — target region :2285-2300, NO overlap with c1cc784's :2728/:2753), #99 (vk — untouched), #100 (sh1_hw_vk.cpp — untouched). Java/workflow PRs' files were not touched by c1cc784 at all.

| PR | Target on current main (verbatim, file:line) | Verdict |
|----|----|----|
| **#98** hw-mask-max | `app/src/main/cpp/sh1_hw_render.c:2299-2300` `for (int q = 0; q < nv; q++) cz += xv[it->vbase + vi[q]].z;` / `cz /= (float)nv;` — the v11 corner-mean MASK depth (comment at :2289 `* the v11 corner mean. */`); c1cc784's hw_render hunks are at :2728/:2753 (light overlay) — no overlap | **STILL-VALID** |
| **#99** hw-halfpixel | See §2 — real merge clean, .spv taken wholesale | **CLEANLY MERGEABLE** |
| **#100** vk-robustness | `app/src/main/cpp/sh1_hw_vk.cpp:216` `b.srcAccessMask = VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT;` (pre-fix barrier form); `:567` `if (g_pipelineLayout == VK_NULL_HANDLE) { g_vk_failed = true; sh1_vk_hw_shutdown(); return 0; }` | **STILL-VALID** |
| **#101** restart-start-race | `Sh1WallpaperService.java:1457-1467`: `private static void restartEngine(Context context) { if (sEditorSession) { ... Log.i(TAG, "restart deferred: camtrack editor session active"); return; } SharedPreferences prefs = getPrefs(context); sExecutor.execute(() -> {` — no task-side session re-check (the W4-F1 guard absent) | **STILL-VALID** |
| **#102** diag-res-ladder | `Sh1DiagnosticsBottomSheetDialogFragment.java:116` `res == xyz.zedler.patrick.doodle.Constants.SH1.RES_PRESENT ? "640 × 360" : "320 × 224"))` — binary ternary, no ladder | **STILL-VALID** |
| **#103** java-camdat-toint32 | `CamtrackDoc.java:1492` `int iv = (int) v;   // | 0 truncation toward zero, like JS`; `Sh1Camdat.java:279-280` `model.envPair0 = clamp(((Number) pair.opt(0)).intValue(), 0, 20);` / `model.envPair1 = clamp(((Number) pair.opt(1)).intValue(), 0, 20);` — permissive clamp forms | **STILL-VALID** |
| **#104** java-track-resolution | `Sh1WallpaperService.java:919` `track = tracks.optJSONObject(Math.max(0, Math.min(ti, tracks.length() - 1)));` — the clamp-index fallback, no strict resolution | **STILL-VALID** |
| **#105** java-fresh-install-assets | `MainActivity.java:105-110`: onCreate has the v10.6 `Sh1Storage.migrateLegacyCeData(this);` + the comment `// service's copyAssetsIfNeeded funnel and the ACTION_USER_UNLOCKED` — NO pre-copy of filesDir/sh1 (W5-3 absent, rg 0 hits) | **STILL-VALID** |
| **#106** java-selector-track | `AppearanceFragment.java:208` & `:380` `int trackSel = prefs.getInt(PREF.SH1_TRACK, DEF.SH1_TRACK);` — prefs-int selection, no track-name key | **STILL-VALID** |
| **#107** java-byoa-state | `Sh1ScenesBottomSheetDialogFragment.java`: field `:84 private int pendingByoaScene = -1;` exists (pre-existing) but NO `STATE_PENDING_BYOA` and no `onCreate` override (only `:91 public View onCreateView(`) — instance-state persistence absent | **STILL-VALID** |
| **#108** ci-lows | `.github/workflows/android.yml:34` `# build job below runs AFTER the bump (needs:) with ref: main and` (pre-fix comment); `:72/:203/:229/:260` `uses: actions/checkout@v4` unpinned; `:124` `EVENT_SHA=$(git rev-parse HEAD)` sits AFTER the no-bump early exit (no `sha=` output on that path); `diag-unit-hang.yml:12` `- uses: actions/checkout@v4` | **STILL-VALID** |

---

## 5. lively PR #40 (main/core-separation @ 01062fb9, W98 sync; PR base df58076f)

| PR | Target on current main (verbatim, file:line) | Verdict |
|----|----|----|
| **#40** printf-silencer re-graft | `src/Lively/Lively.Player.Sh1/fog_poc.c:15-16` header still says `* the LIVELY_PLAYER seam ONLY (sh1_main.c's #ifdef LIVELY_PLAYER` / `* regions + the D5-1 printf-silencer at the top of sh1_preview.c —` then `#include "sh1_platform.c"` directly (`:21`) — NO LIVELY_PLAYER printf-silencer prelude in fog_poc.c; `sh1_preview.c` has NO `#define printf` (rg 0 hits). The W98 sync (01062fb9) byte-copied 6 TUs and explicitly did NOT touch sh1_preview.c ("no deltas to port"), so the silencer remains dropped | **STILL-VALID** |

---

## 6. Summary verdicts

- **#375**: mechanical "conflict at :5484" is a FALSE ALARM — real failing hunks are :6024/:6054, failing only on trailing-context lines rewritten by main's #357 (4681d27 dither emission); `git merge-tree` rc=0 and GitHub `mergeable: True / state: clean`. Fix still needed on main (all 6 targets quoted pre-fix). **Resolution (a): leave as-is**, optionally comment for the owner.
- **#99**: **CLEANLY MERGEABLE** — main's vk/ dir byte-identical since the PR's merge-base; zero overlap between the PR's 4 files and c1cc784; merge-tree clean; merged .spv == PR's .spv. The "binary patch conflict" is a git-apply limitation only.
- **Premise sweep: 40/40 PRs STILL-VALID** (39 premises verified with quoted current-main lines; #99 covered by §2). No PR was made obsolete by the W98/W98-c/W99-a (PoC), c1cc784 (Wallpaper), or 01062fb9 (lively) main movements.
- **PRs to close as superseded by main: NONE.**
- UNDETERMINED items: none.

Command failures: one 120s timeout on a repo-wide `rg` over the PoC asset corpus (re-run scoped to src/ — succeeded); no command failed twice.
