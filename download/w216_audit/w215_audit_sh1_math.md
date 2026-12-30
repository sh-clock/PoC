# W215-AUD-1 — Zero-trust audit of `PoC/src/sh1_math.c` (main 95549c6)

Scope: `/home/z/my-project/audit/PoC/src/sh1_math.c` (250 lines, md5 `60208e88207ac63165c6b1ad58585a3c` — byte-identical to the wallpaper twin `wallpaper_main/app/src/main/cpp/sh1_math.c`, audited on the PoC copy as instructed). References used, all opened and read verbatim: `tools/camtrack.html` (this checkout), the three.js r170 module **decoded from the embedded base64 importmap entry (`camtrack.html:15`)**, `src/sh1_camera.c`, `src/sh1_drool.c`, `src/sh1_vcam.c`, `tools/tests/w191_math_slerp_dot_harness.c` (+ its `.py` wrapper), `tools/tests/w184_turnfilter_jump_harness.c`, `tools/tests/math_quat_laws_test.py`, `tools/tests/camtrack_quat_parity.mjs`, `WORKLOG.md`.

**This file contains NO decomp-ported engine math.** A full read confirms it is purely the camdat/three.js math library (v3/mat4/quat); the engine-math ports named in the task brief (kSineTable, Math_Sin/Cos/DIV_FAST, Q12 angle laws) live in other TUs (W191's premise correction, WORKLOG:19086, says exactly this). No `decomp_ref` (libkmath.s or bodyprog) comparison therefore applies to any function in this file — stated explicitly rather than guessed.

---

## 1) VERDICT

**The laws are clean; the bookkeeping is not.** Every one of the 23 functions was checked against its verbatim reference (the decoded three.js r170 blob + camtrack.html's own JS) and matches formula-for-formula in the file's documented float32-twin convention — my independent 20k-pair differential reproduces the W142-C1 acceptance band (worst 1.75e-6 on view matrices, 9.6e-8 on slerp; all consistent with float32 stores). The real problems: **3 stale camtrack.html cites, 1 wrong numeric claim in the W142 comment, the W142 gate `math_quat_laws_test.py` RED at HEAD (6/31 FAIL — one failing assertion directly contradicts the W191-fixed code), a factually false "IMMUNE / 1e8 battery" paragraph in the W191 harness header, and one latent slerp-lerp-branch fidelity deviation from r170.**

7 findings: **CODE-BUG 2 (1×S2, 1×S3) · DOC-CITE 3 (all S3) · DOC-CLAIM 2 (both S3)**.

---

## 2) FINDINGS

### F1 — DOC-CITE · S3 · confidence HIGH
**`sh1_math.c:10` cites `camtrack.html:7467` for `cross3`; the function is at `camtrack.html:7495`.**

PoC (`src/sh1_math.c:9-12`):
```c
/* W139: cam_normal_from_tangent now runs its cross chain in double (the
 * JS's cross3, camtrack.html:7467), so this float32 twin has no caller
```
Reference — actual `cross3` definition, `tools/camtrack.html:7495`:
```js
const cross3 = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
```
`camtrack.html:7467` is inside the giant DOC_STRING block (lines ~7455–7485), 28 lines above the function. The C law itself (`v3_cross`, sh1_math.c:14-17) matches the JS formula exactly — only the cite is wrong. (The W139 *claim* in the comment is true: `cam_normal_from_tangent` runs its chain in double, `sh1_camera.c:239-264`, and `v3_cross` has no caller in `src/` — verified by grep.)
**Fix:** `camtrack.html:7467` → `camtrack.html:7495`.

### F2 — DOC-CITE · S3 · confidence HIGH
**`sh1_math.c:26` cites `camtrack.html:7463` for `dist3`; the function is at `camtrack.html:7491`.**

PoC (`src/sh1_math.c:25-27`):
```c
/* W184: the TurnFilter jump test now runs its distance in double (the
 * JS's dist3, camtrack.html:7463, Math.hypot — sh1_camera.c's W139 law),
```
Reference — actual `dist3` definition, `tools/camtrack.html:7491`:
```js
const dist3 = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]);
```
Again 28 lines of drift (7463 is DOC_STRING text). The W184 *claim* is true: the jump distance runs in double at `sh1_camera.c:1267-1271` (`jdx/jdy/jdz` widened, `sqrt` of the double sum) and `v3_dist` has no caller in `src/` (the only use is the W184 harness's old-law witness at `w184_turnfilter_jump_harness.c:127`).
**Fix:** `camtrack.html:7463` → `camtrack.html:7491`.

### F3 — DOC-CITE · S3 · confidence HIGH
**`sh1_math.c:65` and `:80-81` cite `camtrack.html:9328-9329` for the quat-norm law; it is at `camtrack.html:9423-9424` (inlined in the tail of `engineLookAtQuat`).**

PoC (`src/sh1_math.c:65-66`):
```c
 * and camtrack.html's quat-norm law (:9328-9329, inlined in the
 * basis->quat tail of engineLookAtQuat — the file has no quatNorm
```
and (`src/sh1_math.c:80-84`):
```c
    /* W142: the JS quat-norm law verbatim (camtrack.html:9328-9329 —
     * inlined in the basis->quat tail of engineLookAtQuat, not a
     * named function):
     *   const l = Math.sqrt(q[0]*q[0] + q[1]*q[1] + q[2]*q[2] + q[3]*q[3]);
     *   if (l > 1e-12) { q[0] /= l; q[1] /= l; q[2] /= l; q[3] /= l; }
```
Reference — the actual law, `tools/camtrack.html:9423-9424`:
```js
  const l = Math.sqrt(q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]);
  if (l > 1e-12) { q[0] /= l; q[1] /= l; q[2] /= l; q[3] /= l; }
```
`camtrack.html:9328-9329` is a comment block for `sh1LookRotZxyNeg` ("row-major Ry(vx)*Rx(vx)..."). The *quoted law text* is verbatim-correct (modulo whitespace), and the claims "inlined in the basis->quat tail of engineLookAtQuat" and "the file has no quatNorm function" are both true (grep: no `quatNorm` function; the law sits in `engineLookAtQuat`, `camtrack.html:9375-9425`). History: this cite was re-anchored to `:9328-9329` by PR #903 (WORKLOG:18670) and has since re-rotted — exactly the merge-time rot class WORKLOG:18681 describes. The same stale cite is also embedded in the W191 harness header (`tools/tests/w191_math_slerp_dot_harness.c:13`).
**Fix:** `:9328-9329` → `:9423-9424` in both `src/sh1_math.c` (two places) and `tools/tests/w191_math_slerp_dot_harness.c:13`.

### F4 — DOC-CLAIM · S3 · confidence HIGH
**`sh1_math.c:68-70` claims the float32 dot "rounds to exactly 1.0f for pairs closer than ~6.9e-4 rad (2*acos(1 - 2^-24) — nextDown(1.0f))". That is not the rounding boundary — it is the angle where the true dot merely *crosses* nextDown(1.0f). The guaranteed round-to-1.0f boundary is ~4.88e-4 rad (2\*acos(1-2^-25), the round-to-nearest midpoint), and the project's own W142 measurement puts the accumulate's actual zeroing at 8.39e-4 rad.**

PoC (`src/sh1_math.c:67-71`):
```c
 * Math.sqrt's the float64 accumulate. The float32
 * accumulate rounds to exactly 1.0f for pairs closer than ~6.9e-4 rad
 * (2*acos(1 - 2^-24) — nextDown(1.0f)), zeroing
 * quat_angle_to and early-returning quat_slerp where the JS interpolates
```
Verified truth (numeric, this session):
- `nextDown(1.0f) = 1 - 2^-24 = 0.9999999403953552` (confirmed).
- **Counterexample to the claim as written:** for the identity-axis pair at θ = 5.5e-4 rad (< 6.9e-4), the float32 accumulate gives `0.999999881` — **not** 1.0f (θ = 6.5e-4 likewise). θ = 4.5e-4 (< 4.88e-4) does give exactly 1.0f. The single-rounding boundary is `2*acos(1-2^-25) = 4.883e-4` (the midpoint between nextDown(1.0f) and 1.0f is 1-2^-25).
- The project's own gate measures the dead zone's max true angle at **8.3895e-04 rad** (`math_quat_laws_test.py` output `[A]`, this session; its docstring: "the dot rounds to exactly 1.0f for pairs closer than ~6.9e-4 rad (2*acos(1 - 2^-24), nextDown(1.0f)'s image; **accumulation noise extends it to ~8.4e-4**)"; WORKLOG:15529: "measured max true angle zeroed 8.39e-4 rad").

So "~6.9e-4" matches neither the guaranteed window (4.88e-4) nor the observed window (8.4e-4) — the comment's formula computes nextDown's image, which is not the rounding boundary. The `sh1_math.c` comment dropped the "accumulation noise extends it" qualifier the gate's docstring carries, leaving a wrong number.
**Fix:** restate as e.g. "rounds to exactly 1.0f for pairs closer than ~4.9e-4 rad (2*acos(1-2^-25) — the round-to-nearest midpoint of nextDown(1.0f) and 1.0f), with the accumulate's own rounding noise extending the zeroing to ~8.4e-4 (the W142-measured dead zone)".

### F5 — CODE-BUG (test gate contradicts the code) · S2 · confidence HIGH
**The W142 gate `tools/tests/math_quat_laws_test.py` is RED at HEAD: 6 FAIL / 25 PASS of 31. One failing assertion directly contradicts the W191-fixed, reference-correct code; the other five assert W142-era line numbers that W191's +26-line shift rotted.**

Run this session (`python3 tools/tests/math_quat_laws_test.py`):
```
  FAIL  sh1_math.c:141-173 IS quat_from_basis (:136 is the fwd decl)
  FAIL  sh1_math.c:67-82 IS quat_norm
  FAIL  sh1_camera.c:904 cites quat_from_basis :141-173
  FAIL  camtrack.html:9288 cites quat_from_basis :141-173
  FAIL  camtrack.html:9307 cites quat_norm :67-82
  FAIL  quat_slerp's cosHalf is the double dot
...
6 FAIL — 25/31 gates
```
The critical one — gate source (`tools/tests/math_quat_laws_test.py:540-541`):
```python
    fails += gate("quat_slerp's cosHalf is the double dot",
                  "double cosHalf = quat_dot64(a, b);" in code)
```
This requires the **pre-W191** form, which PR #978 correctly removed. The shipped code (`src/sh1_math.c:129-130`) is:
```c
    double cosHalf = (double)a.w * b.w + (double)a.x * b.x
                   + (double)a.y * b.y + (double)a.z * b.z;
```
and this inlined **w-first** order is verbatim correct — decoded three.js r170 `slerp` (embedded blob, `camtrack.html:15`): `const n=this._x,i=this._y,r=this._z,s=this._w;let a=s*t._w+n*t._x+i*t._y+r*t._z;`. The gate's own JS-LAW section even asserts the w-first form inside the blob ("embedded r170 slerp's cosHalfTheta is the float64 dot" → checks `let a=s*t._w+n*t._x+i*t._y+r*t._z` — PASS) — the gate demands w-first in the blob but xyzw-in-a-call in the port. The gate's embedded `ref_slerp` (its "parity reference for the main path", documented as "three.js r170 slerp in double") also still computes `double cosHalf = ref_dot64(a, b);` (the xyzw law) — factually the pre-W191 law, i.e. **not** the r170 law it claims to model. Its B2 parity check passes with 0.0 error only because the Q12-grid battery makes both accumulation orders exact in double (products are multiples of 2^-24 with magnitude ≤ 1, sums exact in float64) — the real divergence class (25,261/2,000,000 pairs, max 5.5e-5, per the W191 harness) never appears on that battery.

The five stale-line assertions expect `quat_from_basis` at sh1_math.c:141-173 (actual: **167-199**, fwd decl at 162), `quat_norm` at 67-82 (actual: **79-96**), `sh1_camera.c:904` citing ":141-173" (that cite was made position-independent — "the anchor is the function", sh1_camera.c:1019-1021), and `camtrack.html:9288/:9307` carrying the old cites (camtrack.html's own cites are now `:9413` "quat_from_basis, sh1_math.c:167-199" and `:9421` "quat_norm (sh1_math.c:79-96)" — both correct for the current file, so the gate's expectations fail).

The W191 PR updated its own gate (w191_math_slerp_dot_test.py — ALL PASS this session) but did not update the W142 gate; the WORKLOG W191 record (19086) does not mention `math_quat_laws_test.py`. A permanently-red gate masks any future real break in these laws.
**Fix:** update the gate — PORT-SOURCE to the inlined w-first form (`"double cosHalf = (double)a.w * b.w +"` …), `ref_slerp`'s cosHalf to the w-first law (and correct its comment), and re-anchor the CITES section to the current lines (167-199 / 79-96 / the sh1_camera.c position-independent anchor / camtrack.html:9413+9421 / sh1_vcam.c:2678 / camtrack_quat_parity.mjs:128) or convert them to the "anchor is the function" convention the repo already adopted elsewhere.

### F6 — DOC-CLAIM (W191 harness header) · S3 · confidence HIGH
**`w191_math_slerp_dot_harness.c:23-27` claims the two dot orders are "BIT-IDENTICAL on the entire float32 pool — a 1e8-sample battery below asserts it". Its own T1c/T2a prove the opposite, and the battery is 2,000,000 samples, not 1e8.**

Harness header (`tools/tests/w191_math_slerp_dot_harness.c:23-30`):
```c
/* THE FLOAT32 POOL IS IMMUNE (the no-behavior-change proof): Quat      */
/* stores float32, and widening float32 terms to double makes every      */
/* partial sum in BOTH orders exact (the term magnitudes sit far from    */
/* the double rounding edge), so the two orders are BIT-IDENTICAL on    */
/* the entire float32 pool — a 1e8-sample battery below asserts it.     */
```
Contradicted by the same file: T1c (`:113-124`) — "a concrete FLOAT32 pair (found by the battery below) where the two orders differ — the PoC-level divergence class is REAL" (CHECK `u != v`, PASSES); T2a (`:166-168`) — CHECKs `bad > 1000` ("the divergence class is REAL… not vacuous"); the battery loop is `for (long i = 0; i < 2000000L; i++)` (`:134`) — 2e6, not 1e8. Executed this session: **10 checks ALL PASS, battery: 2000000 pairs, 25261 diverge, max component diff 5.520e-05** (matching WORKLOG:19086's "25,261 pairs … 5.5e-5"). The immunity paragraph is a stale leftover of the pre-battery hypothesis — the "widening makes every partial sum exact" argument is false whenever the smallest product's lowest bit sits more than 53 bits below the running sum's leading bit (exactly what T1c's pair does: w·w ≈ 0.9999976 against ~1e-7-magnitude terms).
**Fix:** delete/rewrite the paragraph: the two orders differ on a thin float32 class (25,261/2,000,000 pairs, max component diff 5.5e-5 — the 2,000,000-pair battery below censuses it); the caller's `ang > 1e-7` guard keeps it unobservable in the shipped domain.

### F7 — CODE-BUG (latent verbatim-fidelity deviation) · S3 · confidence HIGH on the facts (inert in the shipped caller)
**`quat_slerp`'s lerp branch normalizes with `quat_norm` (the camtrack 1e-12 divide law) where three.js r170's slerp calls `this.normalize()` (0-guard, reciprocal multiply, float64, no float store).**

PoC (`src/sh1_math.c:140-148`):
```c
    if (sqrSinHalf <= 2.2204460492503131e-16) {
        Quat r;
        float s = 1.0f - t;
        r.x = s * a.x + t * target.x;
        ...
        return quat_norm(r);
    }
```
Reference — decoded three.js r170 slerp lerp branch:
```js
if(o<=Number.EPSILON){const t=1-e;return this._w=t*s+e*this._w,this._x=t*n+e*this._x,this._y=t*i+e*this._y,this._z=t*r+e*this._z,this.normalize(),this}
```
and r170 `normalize` (the law `this.normalize()` invokes): `normalize(){let t=this.length();return 0===t?(this._x=0,this._y=0,this._z=0,this._w=1):(t=1/t,this._x=this._x*t,this._y=this._y*t,this._z=this._z*t,this._w=this._w*t),this._onChangeCallback(),this}` — a `0===t` guard and **reciprocal multiply**, vs the C's camtrack law (`l > 1e-12`, `q.x = (float)(q.x / l)`). Note the branch's *condition* and blend are correct (EPSILON literal verified = 2^-52; `s*a + t*target` matches `t*s+e*this._w` term-for-term), and the float32 blend domain is pinned by the W142 gate's ref_slerp ("the port's own store points") — but the **normalize choice** was never adjudicated in the ledger, and by the file's own W191 standard ("the verbatim form restored for fidelity"), the lerp branch's tail deviates from the r170 law it twins. Unobservable in the shipped domain: the only caller (`sh1_camera.c:1227-1228`) invokes slerp only when `ang > 1e-7`, so `sqrSinHalf > (5e-8)² = 2.5e-15 ≫ 2.22e-16` — the lerp branch never fires (the W142/W191 records document this inertness).
**Fix (either):** restore the r170 normalize twin in the lerp branch (double length of the blend, `0===l` guard, reciprocal multiply, float store) — and update the W142 gate's `ref_slerp` lerp branch in lockstep; **or** keep `quat_norm` and document the accepted choice in the slerp comment (the camtrack norm, not r170's normalize, is used in the lerp branch — inert under the `ang > 1e-7` caller guard). Given W191's own fidelity rationale, the first is the project-consistent option.

---

## 3) VERIFIED-CLEAN (checked line-by-line against the verbatim references)

All quotes below were opened and read; the three.js quotes come from the r170 module decoded out of the `camtrack.html:15` importmap entry (base64, verified `const t="170"`).

**v3 API** (`sh1_math.c:5-31`)
- `v3_sub/v3_add` ≡ camtrack `sub3/add3` (`camtrack.html:7493-7494`); `v3_dot` = the plain component dot (feeding `v3_len`'s `sqrtf`, the file's accepted W132 sqrt idiom for `Math.hypot`).
- `v3_cross` ≡ `cross3` (`camtrack.html:7495`) formula-for-formula (`a.y*b.z - a.z*b.y, …`). No caller in `src/` — the W139 claim in its comment verified true (the operative twin, `sh1_camera.c:239-264`, runs the chain in double).
- `v3_dist` ≡ `dist3` (`camtrack.html:7491`, `Math.hypot(b-a)`) in the float32-twin domain. No caller in `src/` — the W184 claim verified true (the operative twin, `sh1_camera.c:1267-1271`, runs the jump distance in double).
- `v3_norm` — the `[0,0,-1]` degenerate default and the `> 1e-9` guard direction ≡ `normSafe` (`camtrack.html:7496`: `const L = Math.hypot(d[0], d[1], d[2]); return L > 1e-9 ? [d[0] / L, d[1] / L, d[2] / L] : [0, 0, -1];`). Note (not a finding): the arithmetic is `v3_scale(a, 1.0f/l)` (reciprocal multiply — three.js's own `Vector3.normalize` form, verified in the blob: `normalize(){return this.divideScalar(this.length()||1)}` / `divideScalar(t){return this.multiplyScalar(1/t)}`) rather than normSafe's per-component division — a ≤1 ulp32 hybrid inside the W142-C1-adjudicated float32 class (WORKLOG:15520, "every v3/mat4/quat law CLEAN … differential worst 4.6e-8-1.4e-7").

**mat4 API** (`sh1_math.c:33-50`, `227-248`)
- `mat4_identity` — trivial.
- `mat4_mul` ≡ r170 `multiplyMatrices(a,b)` = A·B in column-major (`r[0]=s*M+a*w+o*C+l*U` with `s=n[0],a=n[4],o=n[8],l=n[12]` — i.e. `Σ_k ae[k*4+r]·be[c*4+k]`, exactly the C loop). Differential vs float64 A·B over 20k random pairs: worst 2.762e-07 (float32-store class).
- `mat4_view_from_quat` ≡ three.js `matrixWorldInverse` = `[R|pos]⁻¹` = R^T with `-R^T·pos` translation (r170 `Camera.updateMatrixWorld` → `matrixWorld.invert()`); differential vs a float64 numeric inverse over 20k random poses: worst 1.753e-06 (components to ±5 — float32 ulp at that magnitude; consistent).
- `mat4_perspective` ≡ r170 `updateProjectionMatrix`+`makePerspective` (WebGL branch `On=2e3`, zoom=1, `view=null`, filmOffset=0, symmetric frustum): `e=t*Math.tan(.5*Vn*this.fov)/this.zoom`, `makePerspective(...,r=-.5*i, r+i, e, e-n, t, this.far, this.coordinateSystem)` → `o[0]=l=2r/(e-t)`, `o[5]=c`, `o[10]=d=-(s+r)/(s-r)`, `o[11]=-1`, `o[14]=p=-2*s*r/(s-r)`, **`o[15]=0`** — the C's `memset`-zeroed `m[15]=0` matches this easily-missed detail. Differential vs the float64 law over 216 fov/aspect/zn/zf combos: worst 4.302e-07 (the `tanf`/float32 evaluation; "exact" reads as formula-exact in this file's dialect — the structure, including every zero entry, is bit-equal).

**Quat API** (`sh1_math.c:53-222`)
- `quat_id` ≡ r170 `identity()` (0,0,0,1).
- `quat_dot64` ≡ r170 `dot`: `dot(t){return this._x*t._x+this._y*t._y+this._z*t._z+this._w*t._w}` — xyzw, in double, exactly as the comment claims (the comment's W191 split — dot()/norm stay xyzw, slerp's own accumulate is w-first — verified true).
- `quat_neg` — full 4-component negation ≡ r170 slerp's target flip (`this._w=-t._w,this._x=-t._x,…`).
- `quat_norm` ≡ the camtrack law verbatim (`camtrack.html:9423-9424`, quoted in F3): double sqrt of the xyzw double accumulate, `l > 1e-12` guard, double divide, float store. The comment's contrast claim is verified true — r170 `normalize()` is `0===t` with reciprocal multiply (quoted in F7); the W142 gate N1/N2/N3 pins this law (bitwise vs `ref_norm`, the `l<=1e-12` no-op guard, the 3e-12 → {1,0,0,0} case).
- `quat_mul` ≡ r170 `multiplyQuaternions` term-for-term (`this._x=n*c+s*a+i*l-r*o, this._y=i*c+s*o+r*a-n*l, this._z=r*c+s*l+n*o-i*a, this._w=s*c-n*a-i*o-r*l`).
- `quat_angle_to` ≡ r170 `angleTo` = `2*Math.acos(Math.abs(Wn(this.dot(t),-1,1)))` with `Wn(t,e,n){return Math.max(e,Math.min(n,t))}` = clamp — the C's two-step clamp + `fabs` is the same law (the comment's "clamp(|dot|, -1, 1)" is a mathematically identical paraphrase of `|clamp(dot,-1,1)|`).
- `quat_slerp` — the W191 w-first accumulate is verbatim r170 (`let a=s*t._w+n*t._x+i*t._y+r*t._z`, `s=this._w,n=this._x,i=this._y,r=this._z`, left-assoc — verified in the blob; the comment's variable mapping is correct); `cosHalf < 0` sign flip ≡ r170; `cosHalf >= 1.0` early-return-a ≡ r170's restore-original branch; the lerp-branch threshold `2.2204460492503131e-16` = 2^-52 = `Number.EPSILON` exactly (verified numerically); the ratio branch computes in double and casts once per component ≡ the W142 gate's ref form ("cast once at the final store"); the straddle-pair claim in the comment (a=b=(4.177032768660449e-05, 2.1477068531608739e-04, -1.0653512150927406e-04, 0.9999999703895297): xyzw→exactly 1.0, w-first→exactly nextDown(1.0)=0.9999999999999999 → the lerp branch) — verified numerically to the bit. Differential vs a full float64 r170-slerp oracle (w-first, incl. the lerp branch): worst 9.617e-08.
- `quat_from_basis` ≡ camtrack's inlined Shepperd (`camtrack.html:9411-9420`) — all four branches term-for-term (tr>0 / m00 / m11 / else, with the same 0.25*s and (m21-m12)-style numerators, [x,y,z,w] mapping identical); `quat_norm` tail ≡ the JS norm tail. Differential vs the float64 JS law over 20k random bases: worst 3.863e-07. camtrack.html's own cites into this file are correct at HEAD (`:9413` "sh1_math.c:167-199", `:9421` "sh1_math.c:79-96" — both verified against the current file).
- `quat_from_euler_yxz` — qy·qx·qz (Hamilton, via `quat_mul`) expands term-for-term to r170 `setFromEuler` 'YXZ': `case"YXZ":this._x=u*c*h+l*d*p,this._y=l*d*h-u*c*p,this._z=l*c*p-u*d*h,this._w=l*c*h+u*d*p` with u=s1,l=c1,d=s2,c=c2,h=c3,p=s3 (the minified preamble mapping verified). Differential vs the float64 YXZ formula: worst 2.149e-07. The comment "q = qY * qX * qZ" verified.
- `quat_axes` ≡ the columns of r170 `makeRotationFromQuaternion` (→ `compose(_zero, q, _one)`; verified compose: `i[0]=(1-(m+g))*y,i[1]=(d+x)*y,i[2]=(p-_)*y,…` with the r=y,l=y+c,etc. mapping → col0=(1-2(y²+z²), 2(xy+wz), 2(xz-wy)), col1=(2(xy-wz), 1-2(x²+z²), 2(yz+wx)), col2=(2(xz+wy), 2(yz-wx), 1-2(x²+y²))) — exactly the C's outX/outY/outZ. Differential: worst 9.873e-07.
- Comment claims verified true: `camtrack.html:15` is the `three` importmap entry (and the blob is genuinely not line-addressable); the r170 revision is `"170"`; `sh1_drool.c:664-665` is exactly `__attribute__((unused))` + `static void drool_init(`; "the file has no quatNorm function" (camtrack inlines it in `engineLookAtQuat`, `camtrack.html:9375-9425`); the W142 quote of r170 `dot()` is verbatim.

**Harnesses (state at HEAD, all executed this session)**
- `w191_math_slerp_dot_harness.c` via `w191_math_slerp_dot_test.py`: **ALL PASS** (10 checks; battery 2,000,000 pairs, 25,261 diverge, max 5.5e-5) — consistent with the code (only the header paragraph is wrong, F6).
- `w184_turnfilter_jump_harness.c` (drives the real `cam_update_track` → `quat_angle_to`/`quat_slerp`): **31 checks, ALL PASS** — consistent with the code.
- `math_quat_laws_test.py`: **6 FAIL / 25 PASS** — see F5.
- Wallper twin: md5-identical (`60208e88…`) — audited on the PoC copy.

---

## 4) KNOWN-DEFERRED / owner-adjudicated (not re-reported as findings)

- **The `t <= 0.0f` / `t >= 1.0f` guards in `quat_slerp`** (vs r170's exact-equality `if(0===e)` / `if(1===e)` — r170 would extrapolate t outside [0,1], the C clamps to the endpoints): explicitly owner-accepted at W142 — WORKLOG:15529 "structure untouched (Number.EPSILON literal, **t-clamps**, sign flip)", and the W142 gate asserts "the t<=0 / t>=1 early returns are verbatim" (PASS). Divergence unreachable anyway: the only caller passes t = min(maxStep/ang, 1) guarded by `ang > maxStep` (sh1_camera.c:1227-1228 ≡ camtrack.html:9465), i.e. t ∈ (0,1).
- **The float32-store/evaluation class of the whole v3/mat4/quat API** (sqrtf lengths, tanf fov, float blends): adjudicated at W142-C1 — WORKLOG:15520 "every v3/mat4/quat law CLEAN (formula-for-formula; live differential worst 4.6e-8-1.4e-7)"; my independent differential reproduces the band. The W139/W184 double-domain moves for the JS-float64 sites are done in sh1_camera.c, not in this file's API-completeness twins.
- **The float32 blend domain of the slerp lerp branch** — pinned by the W142 gate's ref_slerp ("cast once at the final store — the port's own store points"); only the *normalize choice* in that branch is unadjudicated (F7).

## Adjacent observations (out-of-file, cited here because they point at sh1_math.c or share the same rot — for the next cite wave)

- `src/sh1_vcam.c:2678` — "the Shepperd extraction of quat_from_basis, **sh1_math.c:141-173**" — stale (W191 shifted it +26; now 167-199; camtrack.html:9413 already carries the corrected 167-199).
- `tools/tests/camtrack_quat_parity.mjs:128` — "quat_from_basis,\n * **sh1_math.c:141-173**" — stale the same way.
- `src/sh1_camera.c:1257-1258` — cites "camtrack.html:**7463**" (dist3, actually 7491) and "camtrack.html:**9379-9380**" (the jumped test, actually 9474-9475); `src/sh1_camera.c:235` — "camtrack.html:**7965-7972**" (normalFromTangent, actually 7993-7998).
- `tools/tests/w184_turnfilter_jump_harness.c:8,12` — the same ":9379-9380" / ":7463" stale cites.
- `tools/tests/math_quat_laws_test.py` prose labels — "camtrack.html:8997" (the CDN pin is at 9039), ":9347"/":9349" (turnStepLimited's ang/slerp are at 9463/9465), ":9310-9311" (the quatNorm is at 9423-9424), "sh1_camera.c:904" / "sh1_vcam.c:2612" / "camtrack.html:9288"/"9307" — all rotted (see F5).

*No repository was modified: no commits, branches, or pushes; the only file written is this report. Scratch artifacts (`/home/z/w215_diff.c`, `/home/z/w215_diff`, `/tmp/w191m`, `/tmp/w184_jump`, `/tmp/three_r170.js`) were created outside both repos for verification.*
