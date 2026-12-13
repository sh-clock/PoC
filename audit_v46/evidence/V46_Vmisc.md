# V46-V-misc — the two small branches off main a7c13b8 (fxease restart reset + inflate Kraft/slerp eps)

**Agent:** V46-V-misc. **Base:** `origin/main` = `a7c13b8` ("bump version to 33.189", post-W98, so
every site re-located against the +204-line `sh1_main.c`). **Repo:** `/home/z/my-project/repos/PoC`,
worktree `/tmp/v46vm` (sparse: src/tools/glbs_v33/input/docs) + full-checkout worktrees
`/home/z/tmp/v46fc1` (branch 1) and `/home/z/tmp/v46fc2` (branch 2); plain-main build tree
`/home/z/tmp/v46base` (a7c13b8 detached).

**Status note (what this run actually did):** both PR branches were found ALREADY COMPLETE AND
PUSHED to origin — the prior attempt (its fc1/fc2 worktrees survived under `/home/z/tmp/`; the
orchestrator's "lost worktree" was the dead *V46-F3* agent's `/tmp/v46f3`, whose uncommitted diff
the prior attempt salvaged, per branch 2's commit message). The prior attempt evidently died
between `git push` and the report. This run therefore did NOT re-implement: it (1) verified both
pushed diffs byte-for-byte against the pre-verified specs (`V46_A3.md` §6.2 for branch 1,
`V46_R2.md` §O1-a/O1-b for branch 2 — the O1 hunks are byte-identical to R2's pre-validated
patch, blob hashes 8e2dbdb→9355018 / 16df2b6→5b3a1e3), and (2) re-ran EVERY mission gate from
scratch on fresh builds. All gates green; nothing left to push. Details below.

---

## BRANCH 1 — `audit-v46/fxease-restart-reset` = `bc2c727` (PUSHED)

**Fix (A3 §6.2 NIT, the PR #348 follow-up):** `g_fxEasePending` (the PR #348 tick-easing arm) was
missing from the interactive-restart reset list. The K_R list (post-W98: `sh1_main.c` `case K_R:`
at `:579`) resets `g_flaresys.nowEffRate = 0;` (`:798`, the "v41-E2 mirror" comment) but not the
pending-ease gate: the flag is armed by every tick-fired live frame (`live_advance`,
`sh1_preview.c:243`) but consumed only when the flare actually draws (fx_pass sits behind the
`syncDrawExecF`/`flareInhibit` early-outs, `sh1_fx_pass.c:36-38`), so a session whose flare gate
was off carried a stale armed 1 ACROSS the restart — the first post-restart flare frame fired ONE
ease no game tick paid for (tickPending was just zeroed), leaving nowEffRate one halving-step
ahead of the fresh session a restart must equal.

**Diff:** one statement, `g_fxEasePending = 0;` at `sh1_main.c:802`, directly beside the `:798`
nowEffRate mirror (with the full rationale comment). `case K_R:` block spans `:579..860`; the
reset sits in the six-globals tail of the list, exactly where A3 §6.2 prescribed it.

**Gates (all re-run this run, fresh build):**
- `make -j2` in the fc1 tree: **rc=0, ZERO warnings** (`-Wall -Wextra`; stderr file size 0).
- **Grep-proof:** `rg g_fxEasePending src/` now yields **5** sites (was 4 per A3): arm
  `sh1_preview.c:243`, decl `sh1_lens_flare.c:124`, consume+clear `sh1_fx_pass.c:103/107`, and
  **the new reset site `sh1_main.c:802`** inside `case K_R:`.
- **Flare-present boot md5 gate (fresh boots unaffected):** THRF906 `--glb glbs_v33/THRF906.glb
  --preset 4` with `FOGPOC_FXDBG=1`, same cwd for both binaries, `--shot t=…` at
  t ∈ {0, 0.1, 0.2, 0.5, 1, 2, 3, 4, 5} — **9/9 pairs byte-identical** (PNG md5) between the
  plain-a7c13b8 binary and the bc2c727 binary, with IDENTICAL per-shot FXDBG nowRate traces
  (0 / 2003 / 2254 / 2289 / 2290 — 2003-at-t=0.1 and 2254-at-t=0.2 reproduce A3 §6's recorded
  measurements exactly; tgt=2290 throughout). The `--shot` path never arms the flag (A3: the W60
  walk twin eases), so fresh boots are provably unaffected.
- The behavioral restart proof (FOGPOC_RESTARTTEST smoke) was run by the prior attempt and is
  documented verbatim in the push commit `bc2c727` (post-restart nowRate sequence
  0,1376,2067,2417,2574,2617,2598,2543,1271,635 == the fresh session's opening EXACTLY, vs
  main firing 1376 on the no-tick restart frame itself).

**Push:** `git ls-remote origin` = `bc2c727f1defd515b03443737bfd3399f722c1ea
refs/heads/audit-v46/fxease-restart-reset`; local `git rev-parse bc2c727` matches. In sync.

---

## BRANCH 2 — `audit-v46/inflate-kraft-slerp-eps` = `691fb3d` (PUSHED)

**Fix (R2 §O1 pair, the dead V46-F3 agent's salvage):**
- **O1-b (`src/sh1_inflate.c`):** `huff_build` now returns the Kraft residual (0 = complete or
  all-zero; negative = over-subscribed; positive = incomplete) — puff.c `construct()` semantics.
  Callers reject exactly like zlib: the CL tree must be complete ("invalid code lengths set"
  rule); the lit and dist trees reject over-subscribed and reject incomplete EXCEPT the puff
  single-symbol case (`err && (err < 0 || n != count[0]+count[1])`, the RFC 1951 §3.2.7
  one-distance-code stream). `inflate_fixed`'s two call sites (`:121/:124` post-fix) deliberately
  stay UNCHECKED — the RFC fixed distance table is 30 codes × 5 bits = Kraft 30/32, incomplete
  BY DESIGN; checking it would reject every fixed-block stream.
- **O1-a (`src/sh1_math.c:87`):** `quat_slerp`'s lerp-branch threshold `1e-12` →
  `2.2204460492503131e-16` (three.js r170 `Number.EPSILON` = DBL_EPSILON = 2⁻⁵²; the literal
  avoids adding `<float.h>` to the unity TU).

The pushed hunks are byte-identical to R2 §O1's pre-verified minimal patches (R2 §O1-b quoted
them in full; verified line-by-line against the branch diff this run).

**Gates (all re-run this run, fresh build):**
- `make -j2` in the fc2 tree: **rc=0, ZERO warnings** (stderr size 0).
- **The 6-stream battery, rebuilt from scratch this run** (harness: the fc2 and a7c13b8
  `sh1_inflate.c` engines extracted verbatim, one stream per invocation, Python zlib as ground
  truth; payload = 2656-byte slice of `glbs_v33/THRF906.glb`; artifacts copied to
  `v46_evidence/vmisc/`):

  | stream | python zlib | engine @a7c13b8 | engine @691fb3d |
  |---|---|---|---|
  | hostile over-subscribed lit/lens (Kraft 1.25, R2's exact stream `789c05c0010900000080a0eaff680100000001`) | REJECT "invalid literal/lengths set" | **ACCEPTED, 0 bytes** (the bug reproduced) | **REJECTED, 0 bytes** ✓ |
  | RFC-legal single-distance (incomplete dist tree, ONE 1-bit code; hand-packed; decodes `00 01 01 01 01`) | OK 5 B `946d1494…` | OK 5 B, identical | OK 5 B, identical ✓ |
  | zlib L1 (dynamic block) | OK 2656 B `f5e00783…` | identical | identical ✓ |
  | zlib L6 (dynamic) | OK 2656 B | identical | identical ✓ |
  | zlib L9 (dynamic) | OK 2656 B | identical | identical ✓ |
  | zlib Z_FIXED (fixed blocks, BTYPE=01) | OK 2656 B | identical | identical ✓ |

  6/6 rows. The single-distance row was verified at the decision point with an instrumented
  engine copy (`batt_instr`): `[dist] err=16384 n=30 c01=30 -> accept ; nz: 0:1` — the incomplete
  (err>0) distance tree accepted exactly via the single-symbol rule, and `[cl] err=0` (complete
  CL tree) — while `zfixed` proves the inflate_fixed sites must stay unchecked (its fixed-block
  distance table would otherwise reject it). Build note for the row: RFC 1951 §3.2.7 transmits
  the 19 CL code lengths as **3-bit** values (0-7) — my first hand-pack used 7-bit fields and was
  correctly REJECTED by both zlib and the puff-style engine ("invalid code lengths set", engine
  trace `[cl] err=30720`); repacked with 3-bit fields the stream is zlib-clean.
- **`node tools/tests/t2_camtrack_drivers_test.mjs`** (GLB loading runs through the fixed
  inflate): **"passed checks: 3294, warns: 0, FAILS: 0"** — the count did NOT move from the
  3294 baseline, so no a7c13b8 re-baseline was needed (per mission terms).
- **Slerp literal proof:** the literal is exactly 2⁻⁵² — `printf("%a")` → `0x1p-52`,
  `== ldexp(1,-52)` → 1; present at `sh1_math.c:87` in the branch tree.
- **Render identity through the real engine (extra):** the 691fb3d binary renders
  THRF906 `--preset 4` at t=2 byte-identical to the plain-a7c13b8 binary (md5
  `1d52142de8e6e3f463df07ecceb8a3db`, FXDBG nowRate trace 2289 identical) — the fixed engine
  inflates the room's PNG textures and runs the camera slerp path with zero observable change,
  exactly as R2 predicted (the slerp divergent window is unreachable: `quat_dot` returns float,
  so `sqrSinHalf ≥ 1.1920929e-07` for any pair past the `cosHalf>=1` early return).

**Push:** `git ls-remote origin` = `691fb3d29cb01bccb717e01f82ed088d2a7bef5b
refs/heads/audit-v46/inflate-kraft-slerp-eps`; local `git rev-parse 691fb3d` matches. In sync.

---

## Environment / hygiene

- No force-push at any point (both branches were single-commit fast-forward pushes made by the
  prior attempt; this run pushed nothing — the refs were already at these SHAs on origin).
- Build/gate products kept out of the repo trees (untracked or under `/tmp/v46vm`); the battery
  artifacts + t2 log copied to `/home/z/my-project/download/v46_evidence/vmisc/`.
- Gate binaries: `/tmp/v46vm/gate/fog_poc_{main,b1,b2}` (739704 B each, all three trees build
  clean); flare-pair PNGs under `/tmp/v46vm/gate/`.
