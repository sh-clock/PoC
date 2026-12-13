# V46-V-sv — selfview/snow overlap gate vs W98 main (a7c13b8)

**Agent:** gate agent V46-V-sv · **Date:** 2026-12-13 · **Main under test:** `a7c13b8` (= `5c4d23e` "W98: the cutscene loader line-by-line audit + fix wave" + the 33.189 version bump).

**W98's `sh1_playback_selfview.c` +67** (verified by direct diff read): B3-F4 warp re-arm in `sh1_cutscene_anim_script_reset`, B4-F4 `sh1_cutscene_light_restore` export + disarm/re-arm sites in `sh1_main.c`, the map-ANM not-found message, B3-F6 the dtQ12 truncation ×2 (`(int32_t)(dt*4096.0)`), B3-F3 the dynamics-path `sh1_chara_tick`, **the R2 falloff multiply-first ramp** (`r2view_tick`), plus `sh1_anm.c` B2-F9 the GTE single-truncation compose, `sh1_dms.c` and `sh1_main.c` fixes. **`sh1_snow.c` is NOT in W98's diff.**

Worktrees (sparse, cone, `src tools glbs glbs_v33 glbs_chara input docs` + `glbs` for the camera audit's `glbs/THRF9FD.glb`): `/tmp/v46vs-base` (detached @ a7c13b8), `/tmp/v46vs2`, `/tmp/v46vs3`.

---

## Branch 1 — `audit-v46/selfview-rate-mulorder` (300cdf8, K1-F2) — **SUPERSEDED (no push)**

W98's message lists "the R2 falloff multiply-first ramp" as fixed, and the commit's hunk `@@ -760,9 +795,9 @@` on `sh1_playback_selfview.c` is exactly that. **Proof — current main `a7c13b8`, `src/sh1_playback_selfview.c:798-800`** (the old `:762-766` region, shifted +35 by W98's earlier hunks in the same file):

```c
797:            if (dist >= R2_DIST_ZERO)        max_rate = 0;
798:            else if (dist >= R2_DIST_FULL)   max_rate = (int32_t)(
799:                ((int64_t)R2_EFF_MAX * (int64_t)((int32_t)R2_DIST_ZERO - dist)) /
800:                (int64_t)(R2_DIST_ZERO - R2_DIST_FULL));
801:            else                             max_rate = R2_EFF_MAX;
```

Branch 300cdf8's form is the same law (int64 multiply-before-divide); main's form even adds the explicit `(int64_t)` cast on the divisor. The K1-F2 defect no longer exists on main. **Not pushed, not deleted** — recommend retirement by the fleet lead. No build/gate spend on this branch.

## Branch 2 — `audit-v46/selfview-noise-basis` (6561364, K1-F3) — **UNIQUE + GATED + PUSHED**

**Overlap check.** W98's "GTE single-truncation compose" is **B2-F9 in `sh1_anm.c`** (the ANM bone world-rotation compose `wR[b] = parentR·localR` — ONE truncation of the SUMMED products, per `Vw_MultiplyAndTransformMatrix`) — a **different compose site** from K1-F3's pose submit. K1-F3's target is still the OLD form on main:

- `a7c13b8:src/sh1_playback_selfview.c:952-958` — the Gram-Schmidt **wipes** `up` (`up = right × f` recomputed; the m10..m12 additions discarded),
- `:968` `cp.q = quat_from_lookat(cp.pos, tgt);` (f-only pose), `:972 (void)up;`,
- `a7c13b8:src/sh1_math.c` contains **no** `quat_from_basis` (grep: 0).

→ K1-F3 NOT in main → unique → merge + gate + push.

**Merge.** `origin/main` merged clean (no conflicts — W98's selfview hunks sit at `:52/:68/:106/:205/:218/:252/:267/:760`, K1-F3's at `:361/:914+`; `sh1_math.c` untouched by W98). Post-merge both fixes verified present: K1-F3 `quat_from_basis` submit at merged `sh1_playback_selfview.c:981` (+ `sh1_math.c:106-134`), W98's falloff at merged `:800`, `sh1_cutscene_light_restore` wired in `sh1_main.c:290/384/604`. Merge commit `1066770`.

**Gates.**

| Gate | Result |
|---|---|
| `make -j2` | clean, **0 warnings** (`/tmp/build_vs2.log`) |
| `node tools/tests/t2_camtrack_drivers_test.mjs` | **3294 passed / 0 warns / 0 FAILS** — identical to the plain-a7c13b8 baseline run (3294/0/0; W98's own battery number held, no re-baselining needed) |
| camera audit (local sed'd variant, `AUD=/tmp/camaudit-vs2`; `/tmp/camaudit` untouched — it did not even exist) | **ALL 30 TRACKS MATCH** (12,030 rows; worst rel err **8.41e-07** ≤ 3e-05) — identical to the **baseline run on plain a7c13b8** (ALL 30 MATCH, worst 8.41e-07). **Delta: NONE.** |

**Camera-audit delta analysis (per V46_R2.md §K1-F3's decomp law).** The decomp (`vc_main.c:2906-2926`, `vcSetDataToVwSystem` SELF_VIEW branch) composes `cam_mat*noise_mat` and submits the product **as the view matrix** (`:2921-2926`) — a render-side stage applied **after** `evalTrack` produces the track pose. The camera audit compares the C float32 `evalTrack` dump (t, pos, look, yaw, pitch, fov over 30 tracks × 401 samples) against the camtrack.html JS float64 ground truth, and that ground truth contains **no noise-basis stage at all**; none of the 30 camtest tracks enters the R2 restricted zone (needs the camera inside THR x[201.8, 230.0] with self-view active per the file's own header). Identical audit output on baseline vs branch is therefore the **expected** outcome: the gate proves K1-F3 leaked nothing into the shared playback math, while the fix's effect lives exclusively in the selfview restricted-zone render pose (the noised right/up m-terms now reaching the model quaternion).

**Pushed:** `6561364..1066770 → origin/audit-v46/selfview-noise-basis` (normal).

## Branch 3 — `audit-v46/snow-oom-nan-guards` (69b4976, M1) — **UNIQUE + GATED + PUSHED**

**Overlap check.** W98's diff touches only `sh1_anm.c / sh1_dms.c / sh1_main.c / sh1_playback_selfview.c` (+ `tools/package_release.sh`, `version.txt`); **`sh1_snow.c` untouched** → the 3 malloc guards + total NaN band tests remain unique. Merge trivial/clean → `cc82cb5`.

**Gates.**

| Gate | Result |
|---|---|
| `make -j2` | clean, **0 warnings** (`/tmp/build_vs3.log`) |
| t2 | **3294 passed / 0 warns / 0 FAILS** (identical to baseline) |
| NaN hostile proof | **REJECTED, no `lrintf(NaN)`** — see below |

**NaN hostile proof (per V46_R2.md §M1-b's harness).** Built `/tmp/hostile_nan.glb` (builder `/tmp/mk_hostile_nan.py`): a hostile "canopy" quad whose **Y components are all NaN** (XZ real, spanning ±6 m, so containment math is exact and height is the only poison) submitted as the **first** scene item, directly over a real `y = 0.5` floor quad; fixed-track camdat probing XZ (0,0). Instrument: `LD_PRELOAD=/tmp/lrintf_watch.so` (a `lrintf` interposer that counts NaN arguments — total interposition is guaranteed because the default `-fmath-errno` build keeps all 36 of fog_poc's `lrintf` call sites as PLT calls, verified via objdump).

| Binary | Same hostile input + `--snow --shot t=4` | `lrintf(NaN)` calls |
|---|---|---|
| plain `a7c13b8` (baseline) | exit 0, PNG written (silent garbage) | **512** (the 512 datum-sampler probes: `snow_gnd_at`'s non-total band test accepts the NaN, `best = NaN` sticks, every probe feeds `lrintf(NaN·256)`) |
| branch 3 merged (`cc82cb5`) | exit 0, PNG written | **0** — the total band test `!(y >= lo && y <= hi)` at both source sites (`snow_gnd_at` + grid fill) rejects the NaN **before any `lrintf`** |

The two PNGs are byte-identical (md5 `b674635d…`): at t=4 the poison is render-silent — exactly why this class is registered MINOR. The harm is the formal `lrintf(NaN)` domain error/UB plus the garbage datum/grid propagating into the `Collision_SurfaceGet` proxy and its four `sh1_mapdata.c` floor-probe callers; the fix removes the UB with **zero render collateral** (identical pixels, now NaN-free).

**Pushed:** `69b4976..cc82cb5 → origin/audit-v46/snow-oom-nan-guards` (normal).

---

## Budget & artifacts

3 builds (base / vs2 / vs3) + 3 t2 runs + 2 camera-audit runs + 1 hostile A/B pair — within the ~3-build/3-gate budget; branch 1 consumed none (paper supersede).

Artifacts: worktrees `/tmp/v46vs-base /tmp/v46vs2 /tmp/v46vs3`; audit runners `/tmp/camarun_base.sh /tmp/camarun_vs2.sh` (sed'd `camera_audit_run.sh` variants, `AUD` → `/tmp/camaudit-vs2base` / `/tmp/camaudit-vs2`); JS ground truth in both AUD dirs (identical md5 — `camtrack.html` is byte-identical across worktrees); hostile set `/tmp/hostile_nan.glb`, `/tmp/hostile_fixed.camdat.json`, `/tmp/mk_hostile_nan.py`, `/tmp/lrintf_watch.c/.so`; renders `/tmp/nanproof/nan_base.png` ≡ `nan_fixed.png`; build logs `/tmp/build_vs2.log /tmp/build_vs3.log`.

## Verdicts

| Branch | Verdict |
|---|---|
| `audit-v46/selfview-rate-mulorder` (300cdf8) | **SUPERSEDED** — multiply-first int64 live on main `a7c13b8` `sh1_playback_selfview.c:798-800`; not pushed |
| `audit-v46/selfview-noise-basis` (→ 1066770) | **UNIQUE + GATED + PUSHED** — make 0 warn; t2 3294/0/0; camera audit ALL 30 MATCH (worst 8.41e-07, zero delta vs a7c13b8 baseline, expected per the §K1-F3 decomp law) |
| `audit-v46/snow-oom-nan-guards` (→ cc82cb5) | **UNIQUE + GATED + PUSHED** — make 0 warn; t2 3294/0/0; NaN hostile GLB rejected (lrintf(NaN): 512 → **0**) |
