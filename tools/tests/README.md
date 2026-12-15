# tools/tests — audit & regression harnesses

Everything here is **developer tooling**: it assumes a repo checkout and
(in some cases) reference binaries or Node.js. Nothing in this folder is
needed to build or run the renderer.

| Harness | What it proves |
|---|---|
| `sh1x_roundtrip.py` | GLB → IPD rebuild is **byte-identical** to the source `.IPD` (usage: `python3 sh1x_roundtrip.py <room.glb> <orig.IPD>`) |
| `camtrack_audit.js` | extracts the camtrack.html playback math and dumps per-track CSV ground truth (Node.js; `mkdir -p /tmp/camaudit && node camtrack_audit.js ../camtrack.html camtest_tracks.json /tmp/camaudit/js` — writes `/tmp/camaudit/js_<i>.csv`, exactly the paths `camera_audit_run.sh` reads) |
| `camera_audit_run.sh` | the C-side of the same audit: `fog_poc --cam-dump` CSVs vs the JS ground truth, numerically compared (30 tracks × 401 samples) |
| `v10_stress_test.py` | infinite mode-cycling + post-wrap flashlight ramp stress (240 mode changes, 4 wraps) |
| `v10_bug_repro.py` | minimal reproductions for the v10 bug class (env freeze at wrap) |
| `v10_ab_regression.sh` | pristine-v9 vs v10 A/B byte-identity sweep (set `V9_BIN`/`V10_BIN`) |
| `env_audit.py` | independent Python reference for the env/light math (light grid dump + compare) |
| `glb_attr_audit.py` / `glb_normal_stats.py` | GLB attribute/normal sanity statistics |
| `pngstat.py` | PNG luminance/color statistics for render comparisons |
| `camtest_tracks.json` | the 30-track corpus (all 8 types × look modes) used by the camera audits |
| `fan_anim_check.py` | pixel proof the SH1X propAnims tick: two `--shot` renders one engine tick (1/30 s) apart with a frozen `--cam` — any diff is the prop anim (SU0203 FAN_HIDE) |
| `clut_8bpp_decode_test.py` | W80 CLUT/4-8bpp gate: the ripper's 8bpp CLUT decode vs an independent swanstation fetch (`gpu_sw_backend.cpp:105-113` — low byte = even texel, the fixed 256-entry CLUT row; the cba row selects the block row, the 4bpp/C-twin model) on a synthetic TIM (incl. a 256x2 CLUT row-selection gate + the out-of-block 0x0000 model), shipped 8bpp `HAND.TIM`, plus a 4bpp regression gate |
| `camtrack_fixcam_audit.mjs` | the W70/W72 fixcam end-to-end gate (the reconstructed session-local original, provenance in the header): the editor's one-click game camera carries the game-angle euler through eval + export + re-import |
| `verify_v32_glbs.py` | the v32 corpus check: every ripped room GLB carries scene-level `extras.SH1X.propAnims` |
| `special_case_gifs.py` | v32 special-case motion evidence: deterministic shot replays → palette GIFs + numpy frame diffs (motion proof, no VLM) |
| `audit_camera_verbatim.py` | the camera-zone verbatim audit (the W74 reconstruction of the W73 session-local phantom): every decomp camera_paths record matched against `camera_paths_table.json` — binary Q4/Q8_ANGLE values, flags verbatim |
| `weather_gate_audit.py` | W95-C1b: the weather compile-gate audit — every corpus GLB's `SH1X.env.particleCompile` vs the decomp `particle.c:64-76` lists parsed LIVE (`--decomp`), room-by-room across glbs_all/glbs_v33/glbs/glbs_anim, plus the W88 Nowhere class (MAP7_S00/S01/S02 + field17=6 → "none") + the documented 16-room shipped enumeration; exits non-zero on any mismatch |
| `camtrack_audio_audit.mjs` | W95-P2: the camtrack ambient bed audio gate — the editor's Web Audio player of `SH1X.audio` (the fourth player of the `src/sh1_audio.c` contract): THRF905 (bed rows=1, playable=1, rate 9819Hz, sustain loop [112,12768), gain 0.96142), the mute toggle (the AUDIO button stops/re-starts the sources), the boot-weather gate (synthetic weatherDependent variants of the real THRF905 bytes — no-rain boot silent / rain boot plays), SC00FF (2 rows, both bootPlay false — silent), DR01FE (bed [] — silent), APU0002 (data-only), the scene switch stop/re-start, 0 page/console errors; W109-C (v1.4.10) the BGM LAYER LAW gate: THRFF03's cutscene OPEN block mounted as the ROOM bgm (a JSON-chunk variant — layerFlags [0] + the emitted 16-entry layerChannels row) renders its BGM SILENT while the walk RUNS (every noteOn channel on a managed slot at volume 0) with the master fade rising at 2*dt*fadeSpeed, the same block with the layer fields deleted (the legacy all-audible form) plays at full note gain, and the plain GLB surfaces the cutscene audio blocks on the status line ("cutscenes: OPEN" — the data-only recognition). `node camtrack_audio_audit.mjs [camtrack.html] [--glbs-dir DIR] [--riptest DIR]` — FRESH-CHECKOUT CAVEAT: glbs_v33 does not carry `SH1X.audio` yet and the W95-A reference dir (`/home/z/riptest`) exists only on the authoring machine, so the DEFAULT run fails at fixture resolution (SC00FF is not in glbs_v33 — the 60-room curated dir never carried it); run the gate as `node camtrack_audio_audit.mjs --glbs-dir glbs_all` (30/30 PASS — WORKLOG:9793). Fixtures resolve corpus-first (`--glbs-dir`, default `../../glbs_v33`) with `--riptest` as the fallback, so the default run works unchanged once the corpus re-rips with the audio stack |
| `camtrack_quat_parity.mjs` | FLEET-6 (W108): the lookAt QUAT parity harness — the engine ratan2/LUT chain on both sides (the C `clk_engine_lookat_quat`, dumped by `--cam-dump` under `FOGPOC_QUATDBG=1`, vs the extracted JS `engineLookAtQuat`). LAW-ONLY pass (the C's own pos/lookAt fed to both laws): worst component diff 1.165e-7 (the C's float32 quat print — identical by construction). End-to-end (JS float64 eval vs C float32 eval): 27 discrete grid-bin jumps of 10,426 lookAt samples, worst 0.27 deg — the camera audit's own documented float32-vs-float64 class, discretely amplified at truncation boundaries. Also reports the old-float-vs-engine-law quantization delta (median 0.04 deg ≈ half a ratan2 grid step) |

The engine's own deterministic self-test is simply running the binary:
`./fog_poc --shot t=0` must produce a byte-identical PNG across runs (a
true property, re-verified by the V45 audit — but NOT what CI compares:
on every push the workflow asserts the shot PNG renders NON-EMPTY
(`test -s shots/shot_00000.00.png`) plus the anim-motion diffs
FAN/LIVE/SEWER/TV; there is no cross-run byte-identity cmp step).
