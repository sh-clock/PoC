# W215-VER-1a — Verification of the comment-only findings F1-F4 + the adjacent stale-cite list (PoC `src/sh1_math.c`, main 95549c6)

Half A of the W215 audit verification. Scope: **F1, F2, F3, F4** (all in `src/sh1_math.c` + F3's third embed in the W191 harness header) and the **5 adjacent stale-cite items**. F5/F6/F7 are the other agent's — untouched. Every cited line was opened in the live files; nothing below trusts the auditor's numbers. All patches were applied to a scratch copy of the tree, compile-checked, gate-run, and **reverted** — the repo is byte-pristine at the end of this session (`git status --porcelain` empty; `src/sh1_math.c` md5 back to `60208e88207ac63165c6b1ad58585a3c`, the audit's recorded hash).

---

## 1) TRIAGE TABLE

| Finding | Location (live line) | Claim | Verdict | Evidence (opened this session) |
|---|---|---|---|---|
| **F1** | `src/sh1_math.c:10` | cites `camtrack.html:7467` for `cross3`; actual 7495 | **CONFIRMED-SHIP** | `camtrack.html:7467` = DOC_STRING text (`'Units: meters / degrees / seconds. …'`); `cross3` is defined at **7495** (`const cross3 = (a, b) => [a[1]*b[2] - …]`). 7495 − 7467 = 28. The C law (`sh1_math.c:14-17`) matches the JS formula exactly — cite-only fix. |
| **F2** | `src/sh1_math.c:26` | cites `camtrack.html:7463` for `dist3`; actual 7491 | **CONFIRMED-SHIP** | `camtrack.html:7463` = DOC_STRING zigzag text; `dist3` is at **7491** (`const dist3 = (a, b) => Math.hypot(b[0]-a[0], …)`). Same +28. |
| **F3** | `src/sh1_math.c:65` and `:80` | cite `camtrack.html:9328-9329` for the quat-norm law; actual 9423-9424 | **CONFIRMED-SHIP** | `camtrack.html:9328-9329` = inside `sh1LookRotZxyNeg` (`const nA = -rot[0], …` / `/* ---- Math_RotMatrix0 ---- */`). The law is at **9423-9424** in the tail of `engineLookAtQuat` (function spans 9375-9426): `const l = Math.sqrt(q[0] * q[0] + …); if (l > 1e-12) { q[0] /= l; … }` — matches the comment's quote at `sh1_math.c:83-84` verbatim modulo whitespace. "No quatNorm function" verified (rg `quatNorm` over camtrack.html: 0 hits). **Third embed** of the same stale cite at `tools/tests/w191_math_slerp_dot_harness.c:13` — included in this patch set (the audit's F3 fix lists it; F6's paragraph is at :23-30, disjoint). |
| **F4** | `src/sh1_math.c:68-69` | "~6.9e-4 rad (2*acos(1 - 2^-24) — nextDown(1.0f))" is the wrong boundary | **CONFIRMED-SHIP** | Recomputed in exact float32 (below): nextDown(1.0f) = 1 − 2^-24 = 0.9999999403953552; 2·acos(1−2^-24) = **6.9053e-4**; 2·acos(1−2^-25) = **4.8828e-4**. Counterexample holds: identity-axis pair at θ = 5.5e-4 and 6.5e-4 (both < 6.9e-4) → float32 accumulate = 0.9999999403953552 (**not** 1.0f); θ = 4.5e-4 → exactly 1.0f. Measured single-rounding boundary = 4.8828125e-4 = 2·acos(1−2^-25) exactly. The extension: symmetric-pair accumulation noise rounds the dot **up** to 1.0f at θ = 5.5e-4 (mechanism of the wider dead zone); gate `[A]` measures the dead-zone max true angle **8.3895e-4**; gate docstring verified carrying "accumulation noise extends it to ~8.4e-4"; WORKLOG:15529 verified: "measured max true angle zeroed **8.39e-4 rad**". |
| **Adj-1** | `src/sh1_vcam.c:2678` | "sh1_math.c:141-173" (quat_from_basis) → actual 167-199 | **CONFIRMED-SHIP** | `sh1_math.c`: fwd decl at **162**, `static Quat quat_from_basis(…) {` at **167**, closing `}` at **199**. Line 141 is inside `quat_slerp`'s ratio branch. Same-width digit fix; box-comment alignment preserved. |
| **Adj-2** | `tools/tests/camtrack_quat_parity.mjs:128` | "sh1_math.c:141-173" → 167-199 | **CONFIRMED-SHIP** | Same verification as Adj-1. The .mjs extracts camtrack functions **by name** (`extractFunction('engineLookAtQuat')`), so no camtrack.html line pins exist inside it. |
| **Adj-3** | `src/sh1_camera.c:1257-1259` | "camtrack.html:7463" (dist3) and "camtrack.html:9379-9380" (the turn-filter step) | **CONFIRMED-SHIP** | 7463 is DOC_STRING; dist3 at **7491** (F2). `camtrack.html:9379-9380` is `const dQ8 = [];` / `for (let i = 0; i < 3; i++) {` — inside `engineLookAtQuat`, NOT the turn-filter step. The "jumped" test with `Math.max(activeModelInfo().diag * 0.5, 0.5)` is at **9474-9475** inside `updateTrackCam` (function head 9469); the comment's threshold law is exactly there. The cite is split across lines 1258-1259 (`(camtrack.html:` / `9379-9380)`). |
| **Adj-4** | `src/sh1_camera.c:235` | "camtrack.html:7965-7972" (normalFromTangent) → actual 7993-7998 | **CONFIRMED-SHIP** | `camtrack.html:7965-7972` = `zigzagPoints`' for-loop. `normalFromTangent` head at **7993**; the cited internals (normSafe / cross3 / Math.hypot checks) at **7994-7998**; full function 7993-8000. +28 again. |
| **Adj-5** | `tools/tests/w184_turnfilter_jump_harness.c:8` and `:12` | ":9379-9380" / ":7463" | **CONFIRMED-SHIP** | :8 — the quoted JS law at harness lines 9-11 matches `camtrack.html:9474-9475` verbatim (and "inside updateTrackCam" is correct — head at 9469). :12 — dist3 is at **7491**. Same-width; box alignment preserved. |

No REJECTED items: every finding in the audit's F1-F4 + adjacent list reproduced exactly as claimed. One imprecision inside F4's arithmetic narrative (not affecting the verdict) and one line-number slip inside the audit's F5 text are noted in §6.

---

## 2) F4 — the numeric verification (python, exact float32 via struct round-trip)

```
nextDown(1.0f)            = 0.9999999403953552          (= 1 - 2^-24, confirmed)
2*acos(1 - 2^-24)         = 6.905339694e-4               (the comment's "~6.9e-4" — where the TRUE dot crosses nextDown, NOT the rounding boundary)
2*acos(1 - 2^-25)         = 4.882812512e-4               (the round-to-nearest midpoint boundary — 1-2^-25 is the midpoint of 1.0f and nextDown(1.0f))
measured rounding boundary= 4.882812516e-4               (binary search on fl32(cos(theta/2)) == 1.0f — equals 2*acos(1-2^-25) to 1 ulp)

float32 accumulate, identity-axis pair  a=(0,0,0,1), b=rotX(theta/2)   (old pre-W142 float32 quat_dot):
  theta = 4.5e-4   -> 1.0                      exactly 1.0f: True
  theta = 4.8828e-4-> 1.0                      exactly 1.0f: True
  theta = 4.9e-4   -> 0.9999999403953552       exactly 1.0f: False   <- refutes "~6.9e-4" as the boundary
  theta = 5.5e-4   -> 0.9999999403953552       exactly 1.0f: False   <- the claimed counterexample class (< 6.9e-4, NOT 1.0f)
  theta = 6.5e-4   -> 0.9999999403953552       exactly 1.0f: False
  theta = 6.9053e-4-> 0.9999999403953552       exactly 1.0f: False

same-quat norm accumulate q=(s,0,0,c): at theta = 5.5e-4 the w*w product term rounds to 0.9999998807907104 (= 1-2^-23 — the audit's "0.999999881" is this product term); the full left-assoc accumulate lands on 0.99999994. Either way NOT 1.0f — the refutation stands under both readings of "the float32 accumulate".

symmetric pair a=rotX(-th/2), b=rotX(+th/2) (the accumulation-noise class): theta = 5.5e-4 -> exactly 1.0f (True); theta = 8.39e-4 / 8.4e-4 -> 0.99999994 (False).
  => noise can round the dot UP to 1.0f well past the 4.88e-4 midpoint boundary — the mechanism that widens the dead zone.
```

Gate + WORKLOG cross-checks (both opened):
- `tools/tests/math_quat_laws_test.py:38-41` (docstring) carries: "the dot rounds to exactly 1.0f for pairs closer than ~6.9e-4 rad (2\*acos(1 - 2^-24), nextDown(1.0f)'s image; **accumulation noise extends it to ~8.4e-4**)" — verified verbatim. The gate's parenthetical is honest about what 6.9e-4 is ("nextDown's image"); the sh1_math.c comment dropped both the qualifier and the extension, leaving a wrong number.
- Gate `[A]` output (run this session, HEAD): "old-law dead zone max true angle **8.3895e-04 rad**".
- `WORKLOG.md:15529` (W142 record, PoC #653): "the port's float32 quat_dot rounded to exactly 1.0f below ~6.9e-4 rad — angle_to's dead zone (**measured max true angle zeroed 8.39e-4 rad**)". Both numbers verified present.

**Corrected comment** (fits the same 7 lines, all lines ≤ 78 wide; see patch P3): boundary restated as ~4.9e-4 rad = 2·acos(1−2^-25) round-to-nearest midpoint, with the accumulate's rounding noise extending the zeroing to ~8.4e-4 (the W142 dead zone). Line-budget casualties vs the audit's suggested wording: "the accumulate's" → "its", "W142-measured" → "W142", and the original's trailing ", in the quaternion helpers" dropped (26 chars; could not fit). All three key numbers and the class tag survive.

---

## 3) LINE-COUNT NEUTRALITY (the constraint check, per file)

Gate-pin grep (`rg "sh1_math\.c:" src/ tools/` + `.mjs` + anchors `quat_norm|quat_from_basis`): pins into `sh1_math.c` exist at `tools/tests/math_quat_laws_test.py:476-527` (the W142 gate's CITES section — the F5 agent's fix), `tools/camtrack.html:9401` ("quat_from_basis, sh1_math.c:167-199"), `tools/camtrack.html:9420` ("quat_norm (sh1_math.c:79-96)"), `tools/camera_roads.py:65` ("sh1_math.c:210"), `tools/tests/t2_camtrack_drivers_test.mjs:146` ("src/sh1_math.c:30"). Pins into `sh1_camera.c` exist throughout src/tools (camtrack.html:8742/9253/9274/9297/9303/9387, camera_pertick_gate.py, camtrack_mag_exact_gate.mjs, w198 harness, math_quat_laws_test.py:513). Pins into `sh1_vcam.c` (math_quat_laws_test.py:516, camtrack.html:9374's 2623-2679, sh1_dms.c, sh1_water.c, …).

| File | Edits | Neutrality |
|---|---|---|
| `src/sh1_math.c` | 4 blocks: line 10 (F1), line 26 (F2), lines 65-71 (F3+F4, 7→7 lines), line 80 (F3) | **NEUTRAL — verified.** The 65-71 reflow is exactly 7 lines (max width 78; file's comment norm 71-78). `git diff --numstat`: 10 added / 10 removed. quat_norm stays at 79-96 and quat_from_basis at 167-199 (the live camtrack.html:9401/:9420 pins and the F5 re-anchor both hold). Compile: identical binary behavior (unity-include TU compiled clean, edited and pristine). |
| `src/sh1_camera.c` | line 235 (Adj-4), lines 1257+1259 (Adj-3) | **NEUTRAL — verified.** 3 added / 3 removed; every edit is a same-width digit substitution inside an existing comment line; no reflow. |
| `src/sh1_vcam.c` | line 2678 (Adj-1) | **NEUTRAL — verified.** 1/1; same-width ("141-173"→"167-199"), trailing box-comment spaces untouched. |
| `tools/tests/camtrack_quat_parity.mjs` | line 128 (Adj-2) | **NEUTRAL — verified.** 1/1, same-width. |
| `tools/tests/w184_turnfilter_jump_harness.c` | lines 8, 12 (Adj-5) | **NEUTRAL — verified.** 2/2, same-width, box alignment preserved. Compiled + run with the edits: "31 checks, ALL PASS" (identical to HEAD). No external gate pins this file's line numbers (rg: only self-references + a w198 comment). |
| `tools/tests/w191_math_slerp_dot_harness.c` | line 13 (F3 site 3) | **NEUTRAL — verified.** 1/1, same-width, box alignment preserved. `w191_math_slerp_dot_test.py` re-run with the edit: **ALL PASS** (its A1-A4 checks pin code strings and line-63 comment text, both untouched). |

---

## 4) SHIP-SET PATCHES (verified: applied → compiled → gates run → reverted)

### P1 — `src/sh1_math.c:10` (F1)

```
OLD:
/* W139: cam_normal_from_tangent now runs its cross chain in double (the
 * JS's cross3, camtrack.html:7467), so this float32 twin has no caller
NEW:
/* W139: cam_normal_from_tangent now runs its cross chain in double (the
 * JS's cross3, camtrack.html:7495), so this float32 twin has no caller
```

### P2 — `src/sh1_math.c:26` (F2)

```
OLD:
/* W184: the TurnFilter jump test now runs its distance in double (the
 * JS's dist3, camtrack.html:7463, Math.hypot — sh1_camera.c's W139 law),
NEW:
/* W184: the TurnFilter jump test now runs its distance in double (the
 * JS's dist3, camtrack.html:7491, Math.hypot — sh1_camera.c's W139 law),
```

### P3 — `src/sh1_math.c:65-71` (F3 site 1 + F4; 7 lines → 7 lines, max width 78)

```
OLD:
 * and camtrack.html's quat-norm law (:9328-9329, inlined in the
 * basis->quat tail of engineLookAtQuat — the file has no quatNorm
 * function) Math.sqrt's the float64 accumulate. The float32 accumulate
 * rounds to exactly 1.0f for pairs closer than ~6.9e-4 rad
 * (2*acos(1 - 2^-24) — nextDown(1.0f)), zeroing
 * quat_angle_to and early-returning quat_slerp where the JS interpolates
 * (the W139 float32-vs-float64 class, in the quaternion helpers). */
NEW:
 * and camtrack.html's quat-norm law (:9423-9424, inlined in the basis->quat
 * tail of engineLookAtQuat — the file has no quatNorm function) Math.sqrt's
 * the float64 accumulate. The float32 accumulate rounds to exactly 1.0f for
 * pairs closer than ~4.9e-4 rad (2*acos(1 - 2^-25) — the round-to-nearest
 * midpoint), its rounding noise extending the zeroing to ~8.4e-4 (the W142
 * dead zone), zeroing quat_angle_to and early-returning quat_slerp where the
 * JS interpolates (the W139 float32-vs-float64 class). */
```

### P4 — `src/sh1_math.c:80` (F3 site 2)

```
OLD:
    /* W142: the JS quat-norm law verbatim (camtrack.html:9328-9329 —
     * inlined in the basis->quat tail of engineLookAtQuat, not a
NEW:
    /* W142: the JS quat-norm law verbatim (camtrack.html:9423-9424 —
     * inlined in the basis->quat tail of engineLookAtQuat, not a
```

### P5 — `tools/tests/w191_math_slerp_dot_harness.c:13` (F3 site 3, per the audit's F3 fix)

```
OLD:
/* — a different float64 SUM from dot()'s xyzw order (dot():            */
/* x*v.x + y*v.y + z*v.z + w*v.w — which quat_dot64 correctly models   */
/* for dot()/the camtrack norm law, camtrack.html:9328-9329). The      */
NEW:
/* — a different float64 SUM from dot()'s xyzw order (dot():            */
/* x*v.x + y*v.y + z*v.z + w*v.w — which quat_dot64 correctly models   */
/* for dot()/the camtrack norm law, camtrack.html:9423-9424). The      */
```

### P6 — `src/sh1_vcam.c:2678` (Adj-1)

```
OLD:
    /* rotation matrix with columns right|up|back -> quaternion (the
     * Shepperd extraction of quat_from_basis, sh1_math.c:141-173)         */
NEW:
    /* rotation matrix with columns right|up|back -> quaternion (the
     * Shepperd extraction of quat_from_basis, sh1_math.c:167-199)         */
```

### P7 — `tools/tests/camtrack_quat_parity.mjs:128` (Adj-2)

```
OLD:
/* the OLD form (three.js Matrix4.lookAt -> quat — the removed-in-V51
 * quat_from_lookat; the surviving Shepperd law is quat_from_basis,
 * sh1_math.c:141-173) in pure JS, for the before/after evidence: the
NEW:
/* the OLD form (three.js Matrix4.lookAt -> quat — the removed-in-V51
 * quat_from_lookat; the surviving Shepperd law is quat_from_basis,
 * sh1_math.c:167-199) in pure JS, for the before/after evidence: the
```

### P8 — `src/sh1_camera.c:235` (Adj-4)

```
OLD:
 * W139: normalFromTangent's internals run in float64 on both sides
 * (camtrack.html:7965-7972: normSafe / cross3 / Math.hypot checks); the
NEW:
 * W139: normalFromTangent's internals run in float64 on both sides
 * (camtrack.html:7993-7998: normSafe / cross3 / Math.hypot checks); the
```

### P9 — `src/sh1_camera.c:1257` + `:1259` (Adj-3; the cite is split across the line break)

```
OLD:
     /* W139: the jump distance in double — dist3 is Math.hypot float64
      * (camtrack.html:7463) and the threshold is the uncast double
      * Math.max(diag*0.5, 0.5) of the turn-filter step (camtrack.html:
      * 9379-9380). The old v3_dist + (float)jumpThresh pair ran the
NEW:
     /* W139: the jump distance in double — dist3 is Math.hypot float64
      * (camtrack.html:7491) and the threshold is the uncast double
      * Math.max(diag*0.5, 0.5) of the turn-filter step (camtrack.html:
      * 9474-9475). The old v3_dist + (float)jumpThresh pair ran the
```

### P10 — `tools/tests/w184_turnfilter_jump_harness.c:8` and `:12` (Adj-5)

```
OLD:
/*   JS (camtrack.html:9379-9380, inside updateTrackCam):                */
NEW:
/*   JS (camtrack.html:9474-9475, inside updateTrackCam):                */

OLD:
/*   dist3 (camtrack.html:7463) = Math.hypot(b0-a0, b1-a1, b2-a2)        */
NEW:
/*   dist3 (camtrack.html:7491) = Math.hypot(b0-a0, b1-a1, b2-a2)        */
```

---

## 5) LEDGER — new discoveries (NOT in the audit's list; verified this session; exact patches below)

The audit's adjacent list was **not exhaustive**. The same rot family — a +28-line growth of camtrack.html's DOC_STRING block (7456-7476) that shifted every function below it — has 19 more live stale cites that I opened and verified. All are same-width comment edits (zero line-shift risk). Recommended: fold into the same cite-wave PR; final call belongs to the committer.

| # | Location | Stale cite | Verified actual (opened) |
|---|---|---|---|
| L1 | `src/sh1_camera.c:100` | `camtrack.html:7463` | `7491` (dist3) |
| L2 | `src/sh1_camera.c:215` | `camtrack.html:7862-7869` | `7890-7897` (curveTangentAt's sub3 fallback loop; 7862-7869 = curveParamAt) |
| L3 | `src/sh1_camera.c:224` | `camtrack.html:7468` | `7496` (normSafe) |
| L4 | `src/sh1_camera.c:277` | `camtrack.html:7883-7889` | `7911-7917` (pointsLUT; 7883-7889 = curvePosAt/curveTangentAt) |
| L5 | `src/sh1_camera.c:287` | `camtrack.html:7463` | `7491` |
| L6 | `src/sh1_camera.c:341` | `camtrack.html:7910-7913` | `7938-7941` (polyPosAt; the lerp3 at 7941) |
| L7 | `src/sh1_camera.c:355` | `camtrack.html:7915-7927` | `7943-7955` (polyTangentAt) |
| L8 | `src/sh1_camera.c:385` | `camtrack.html:7931-7944`, `:7939-7941` | `7959-7972` (zigzagPoints), `:7967-7969` (the pts.push sites) |
| L9 | `src/sh1_camera.c:435` | `camtrack.html:7463` | `7491` |
| L10 | `src/sh1_camera.c:445` | `camtrack.html:7464`, `:7980` | `7492` (lerp3), `:8008` (`pos = lerp3(tr.start, tr.end, s)`; 7980 = zigzagLUT's `return lut;`) |
| L11 | `src/sh1_camera.c:578` | `camtrack.html:8018` | `8046` (`const L = Math.hypot(tx, tz) || 1;`) |
| L12 | `src/sh1_camera.c:592` | `camtrack.html:8019` | `8047` (`lookAt = add3(pos, [tdir * tx / L, 0, tdir * tz / L]);`) |
| L13 | `src/sh1_camera.c:604` | `camtrack.html:8022` | `8050` |
| L14 | `src/sh1_camera.c:631` | `camtrack.html:8035` | `8063` (`lookAt = add3(pos, returning ? [-tan[0],…] : tan);`) |
| L15 | `src/sh1_camera.c:677` | `camtrack.html:8055/:8056` | `8083/:8084` (the two `lookAt = add3(pos, …)` lines) |
| L16 | `src/sh1_camera.c:733` | `camtrack.html:8077-8078` | `8105-8106` (spiral `normSafe([dr * Math.cos(th) …])`) |
| L17 | `src/sh1_camera.c:751` | `camtrack.html:8077-8080` | `8105-8108` |
| L18 | `src/sh1_camera.c:798` | `camtrack.html:8096/:8097` | `8124/:8125` (the add3 pair) |
| L19 | `src/sh1_camera.c:1037-1038` | `camtrack.html:7466`, `:9285` | `7494` (add3), `:9377` (the `f32()`/Math.fround Q12 gate in engineLookAtQuat; 9285 = sh1LookSqHiLo comment text) |
| L20 | `tools/tests/w184_turnfilter_jump_harness.c:92` | `camtrack.html:7463` | `7491` |
| L21 | `tools/camera_roads.py:65` | `sh1_math.c:210` | `sh1_math.c:239` (mat4_perspective; 210 = inside quat_from_euler_yxz) |
| L22 | `tools/tests/t2_camtrack_drivers_test.mjs:146` | `src/sh1_math.c:30 mat4_mul` | `src/sh1_math.c:41` (mat4_mul; 30 = the v3_dist `__attribute__((unused))` line — the W184 insert shifted it +11) |

### LEDGER patch blocks

```
# L1 — src/sh1_camera.c:100
OLD:
/* dist3 (camtrack.html:7463, Math.hypot) — the double chord; the sqrt
NEW:
/* dist3 (camtrack.html:7491, Math.hypot) — the double chord; the sqrt

# L2 — src/sh1_camera.c:215
OLD:
        /* degenerate derivative: fall back to the table chord (the JS's
         * sub3 on the float64 samples, camtrack.html:7862-7869) */
NEW:
        /* degenerate derivative: fall back to the table chord (the JS's
         * sub3 on the float64 samples, camtrack.html:7890-7897) */

# L3 — src/sh1_camera.c:224
OLD:
    /* normSafe (camtrack.html:7468): divide in double, [0,0,-1] default */
NEW:
    /* normSafe (camtrack.html:7496): divide in double, [0,0,-1] default */

# L4 — src/sh1_camera.c:276-277
OLD:
                              * float64 table (pointsLUT keeps P verbatim,
                              * camtrack.html:7883-7889); the polyline path
NEW:
                              * float64 table (pointsLUT keeps P verbatim,
                              * camtrack.html:7911-7917); the polyline path

# L5 — src/sh1_camera.c:287
OLD:
 * (camtrack.html:7463, Math.hypot; the sqrt form is the file's W132
NEW:
 * (camtrack.html:7491, Math.hypot; the sqrt form is the file's W132

# L6 — src/sh1_camera.c:341
OLD:
     * (camtrack.html:7910-7913) lerps the float64 table in float64; the
NEW:
     * (camtrack.html:7938-7941) lerps the float64 table in float64; the

# L7 — src/sh1_camera.c:355
OLD:
   (camtrack.html:7915-7927); the old float32 v3_sub/v3_len/v3_norm chain
NEW:
   (camtrack.html:7943-7955); the old float32 v3_sub/v3_len/v3_norm chain

# L8 — src/sh1_camera.c:385
OLD:
   (camtrack.html:7931-7944, the pushes at :7939-7941); the old port
NEW:
   (camtrack.html:7959-7972, the pushes at :7967-7969); the old port

# L9 — src/sh1_camera.c:435
OLD:
        /* W139: dist3 in double (camtrack.html:7463, Math.hypot; the
NEW:
        /* W139: dist3 in double (camtrack.html:7491, Math.hypot; the

# L10 — src/sh1_camera.c:445
OLD:
         * (the JS's own op order, camtrack.html:7464 `lerp3`, used at :7980)
NEW:
         * (the JS's own op order, camtrack.html:7492 `lerp3`, used at :8008)

# L11 — src/sh1_camera.c:578
OLD:
             * `Math.hypot(tx, tz) || 1` (camtrack.html:8018) — JS `||`
NEW:
             * `Math.hypot(tx, tz) || 1` (camtrack.html:8046) — JS `||`

# L12 — src/sh1_camera.c:592
OLD:
            /* W198: the sum rides the twin's f64 add3 (camtrack.html:8019
NEW:
            /* W198: the sum rides the twin's f64 add3 (camtrack.html:8047

# L13 — src/sh1_camera.c:604
OLD:
             * JS twin of this branch: camtrack.html:8022). */
NEW:
             * JS twin of this branch: camtrack.html:8050). */

# L14 — src/sh1_camera.c:631
OLD:
            /* W198: the sum takes the twin's add3 form (camtrack.html:8035
NEW:
            /* W198: the sum takes the twin's add3 form (camtrack.html:8063

# L15 — src/sh1_camera.c:677
OLD:
            /* W198: the add3 form (camtrack.html:8055/:8056) on the helpers'
NEW:
            /* W198: the add3 form (camtrack.html:8083/:8084) on the helpers'

# L16 — src/sh1_camera.c:733
OLD:
             * camtrack.html:8077-8078 `normSafe([dr * Math.cos(th) -
NEW:
             * camtrack.html:8105-8106 `normSafe([dr * Math.cos(th) -

# L17 — src/sh1_camera.c:751
OLD:
             * materializes a float32 tangent, camtrack.html:8077-8080) and
NEW:
             * materializes a float32 tangent, camtrack.html:8105-8108) and

# L18 — src/sh1_camera.c:798
OLD:
            /* W198: the add3 form (camtrack.html:8096/:8097) on the helpers'
NEW:
            /* W198: the add3 form (camtrack.html:8124/:8125) on the helpers'

# L19 — src/sh1_camera.c:1037-1038
OLD:
/* float64 (add3, camtrack.html:7466) and rounds once at the Q12 gate's  */
/* Math.fround (:9285); W198 made the 14 lookAt sites ride the twin's    */
NEW:
/* float64 (add3, camtrack.html:7494) and rounds once at the Q12 gate's  */
/* Math.fround (:9377); W198 made the 14 lookAt sites ride the twin's    */

# L20 — tools/tests/w184_turnfilter_jump_harness.c:92
OLD:
/* dist3 (camtrack.html:7463): Math.hypot(b0-a0, b1-a1, b2-a2) — the
NEW:
/* dist3 (camtrack.html:7491): Math.hypot(b0-a0, b1-a1, b2-a2) — the

# L21 — tools/camera_roads.py:65
OLD:
sh1_math.c:210) on the same 320x224 raster (sh1_main.c:2172 — the default
NEW:
sh1_math.c:239) on the same 320x224 raster (sh1_main.c:2172 — the default

# L22 — tools/tests/t2_camtrack_drivers_test.mjs:146
OLD:
function mat4Mul(a, b) {  /* column-major a*b (src/sh1_math.c:30 mat4_mul) */
NEW:
function mat4Mul(a, b) {  /* column-major a*b (src/sh1_math.c:41 mat4_mul) */
```

**Not yet verified — same cohort, needs the next dedicated sweep** (each requires opening the claimed content at cite and cite+28): `src/sh1_camera.c:76` (7755-7775), `:588` (8574-8575), `:854` (8119), `:856` (8685-8686), `:860` (8120-8122), `:909` (8213), `:912` (8578); plus every other live `camtrack.html:NNNN` cite in `src/` (sh1_vcam.c, sh1_playback_selfview.c, …) and `tools/`. Recipe: the DOC_STRING growth moved every camtrack.html line below ~7455 down by exactly +28; pre-growth cites are all suspect, and every one of the 22 checked above was exactly +28.

---

## 6) GATE INTERACTIONS + cross-check notes for the F5/F6/F7 agent

1. **W142 gate (`math_quat_laws_test.py`) at HEAD: 6 FAIL / 25 PASS (reproduced this session — matches the audit's F5).** With my ship-set applied it becomes **8 FAIL / 23 PASS**: the two additional FAILs are the gate's stale CITES expectations `"sh1_vcam.c:2612 cites quat_from_basis :141-173"` and `"camtrack_quat_parity.mjs … :141-173"` (gate lines 514-527), which my correct re-points (167-199) no longer satisfy. **Ordering dependency: this ship-set must land in the same PR as (or after) the F5 gate re-anchor to 167-199 / the "anchor is the function" convention.** Everything else in the gate is unchanged by my edits (the CITES line-index checks read the same lines; the PORT-SOURCE checks strip comments; the "no stale cite" string list is unaffected).
2. **w191 gate: ALL PASS** with P5 applied (10 checks + battery). **w184 harness: compiles + 31/31 PASS** with P10 applied (unity include of the real sources, `-I src`).
3. **Audit F5 cross-check correction:** the audit says camtrack.html's own cites are at `:9413` and `:9421`. They are actually at **`camtrack.html:9401`** ("extraction of quat_from_basis, sh1_math.c:167-199") and **`camtrack.html:9420`** ("/* quat_norm (sh1_math.c:79-96) …"). The F5 gate fix should anchor to 9401/9420. (Also minor: `engineLookAtQuat` spans 9375-**9426**, not 9375-9425.)
4. **Audit F4 nuance (verdict unaffected):** the audit's counterexample value "0.999999881" is the rounded `w*w` product term (1−2^-23) of the same-quat norm accumulate; the full left-assoc float32 accumulate of that pair lands on nextDown (0.99999994). Both readings refute the "~6.9e-4 boundary" claim; my corrected comment uses the measured pair-dot values.
5. **Wallpaper twin:** `wallpaper_main/app/src/main/cpp/sh1_math.c` (byte-identical md5 per the audit) is a separate repo, absent from this workspace — it carries the same F1-F4 comment text and will need the mirror patches P1-P4; not touched here.
6. **v3_cross / v3_dist caller claims (F1/F2 supporting claims): verified true** — rg over `src/`: no callers (only comments + the definitions); the operative twins run in double (`cam_normal_from_tangent` sh1_camera.c:239-264; the jump distance sh1_camera.c:1267-1271).

---

## 7) Repository state

- No commits, branches, or pushes. All verification edits were applied to the working tree, exercised (compile + gates + line counts), then reverted with `git checkout --`.
- Final state: `git status --porcelain` **empty**; `src/sh1_math.c` md5 `60208e88207ac63165c6b1ad58585a3c` (byte-identical to HEAD and to the audit's recorded hash).
- Scratch artifacts (`/tmp/w215_*.py`, `/tmp/w215_tu*`, `/tmp/w184_jump_v`) are outside both repos. The only file written is this report.
