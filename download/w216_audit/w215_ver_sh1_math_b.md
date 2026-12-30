# W215-VER-1b — Verification of F5 / F6 / F7 (PoC `src/sh1_math.c` audit, half B)

Scope: the S2 gate bug (F5), the W191 harness-header false claim (F6), and the slerp
lerp-branch normalize fidelity question (F7). F1-F4 and their adjacent cite items are the
other agent's (`w215_ver_sh1_math_a.md`) — untouched here. Every line number below was
opened in the live checkout this session; nothing trusts the audit's numbers unverified.
All patches were prototyped in `/tmp/w215_ver1b/tree` (a minimal tree mirror), gate-run
there, and the repo left untouched: **PoC main `95549c6`, `git status --porcelain` empty,
`src/sh1_math.c` md5 still `60208e88207ac63165c6b1ad58585a3c` (the audit's recorded hash).
No commits, branches, or pushes.**

---

## 1) TRIAGE

| Finding | Verdict | Evidence (all re-measured this session) |
|---|---|---|
| **F5** — the W142 gate `tools/tests/math_quat_laws_test.py` is RED at HEAD; one failing assertion contradicts the W191-fixed code; five assert rotted W142-era line anchors | **CONFIRMED-SHIP (patch B1)** | Run at HEAD: exactly **6 FAIL / 25 PASS**, the six the audit lists. (1) PORT-SOURCE demands the pre-W191 `"double cosHalf = quat_dot64(a, b);"` while the shipped code is the verbatim r170 w-first inline (`sh1_math.c:129-130`, byte-matched against the decoded r170 blob). (2)-(6) CITES expect `quat_from_basis` at 141-173 / `quat_norm` at 67-82 / `sh1_camera.c:904` / `camtrack.html:9288` / `:9307` — all rotted by W191's +26-line shift (actual: 167-199 / 79-96 / position-independent cite at sh1_camera.c:1019-1021 / camtrack.html:9401 / :9420). The gate's `ref_slerp` also still models the pre-W191 xyzw law (probe: it diverges from the shipped port on 25,261/2,000,000 W191-battery pairs, max 5.520e-05) — it was never the r170 law its comment claimed. |
| **F6** — `w191_math_slerp_dot_harness.c:23-30` claims BIT-IDENTICAL immunity on the entire float32 pool via "a 1e8-sample battery" | **CONFIRMED-SHIP (patch B3)** | Contradicted by the same file: T1c (:113-124) CHECKs `u != v` on a concrete diverging float32 pair and PASSES; T2a (:166-168) CHECKs `bad > 1000` and PASSES; the battery loop (:134) is `2000000L`, not 1e8. Re-run this session: **10 checks ALL PASS; battery 2000000 pairs, 25261 diverge, max component diff 5.520e-05** (matches WORKLOG:19086). Nothing in the repo pins the harness's line numbers (grep: only self, the .py wrapper — which only compiles/runs it — and README.md, whose description already states the true law), but the patch is crafted line-count-neutral regardless. |
| **F7** — `quat_slerp`'s lerp branch normalizes via `quat_norm` (camtrack 1e-12 divide law) where r170's slerp calls `this.normalize()` (0-guard, reciprocal multiply, float64) | **CONFIRMED-SHIP (patch B2, line-count-neutral) — code patch shipped, not ledgered** | The r170 law decoded verbatim from the `camtrack.html:15` importmap blob: lerp branch `...this.normalize(),this`; `normalize(){let t=this.length();return 0===t?(this._x=0,this._y=0,this._z=0,this._w=1):(t=1/t,this._x=this._x*t,...)`; `length()` = the xyzw-order float64 sqrt. WORKLOG adjudication search ("lerp branch", "slerp…normalize", "quat_norm/quatNorm", "Number.EPSILON/V46 O1-a", the W142 record :15529 and W191 record :19086): **zero hits — the normalize choice was never adjudicated**. W142 (:15529) adjudicated `quat_norm` itself ("the camtrack quatNorm verbatim … structure untouched") and W191 (:19086) scoped its fix to "only slerp's own accumulate"; neither mentions the lerp tail. Unadjudicated → the file's own W191 standard ("the verbatim form restored for fidelity", sh1_math.c:128 pre-patch) argues restore. Inertness: the only caller guards `ang > maxStep && ang > 1e-7` (sh1_camera.c:1227-1228, opened), so `sqrSinHalf = sin²(ang/2) > sin²(5e-8) ≈ 2.5e-15 ≫ 2.22e-16` — the branch never fires in the shipped domain. |

---

## 2) VERIFIED FACTS (the evidence base)

### 2.1 The shipped code IS the verbatim r170 law (F5.2)

Decoded the base64 `three` importmap entry (`camtrack.html:15`; `const t="170"` confirmed)
and read `Quaternion.slerp` verbatim:

```js
slerp(t,e){if(0===e)return this;if(1===e)return this.copy(t);const n=this._x,i=this._y,r=this._z,s=this._w;
let a=s*t._w+n*t._x+i*t._y+r*t._z;if(a<0?(...):this.copy(t),a>=1)return ...;
const o=1-a*a;if(o<=Number.EPSILON){const t=1-e;return this._w=t*s+e*this._w,this._x=t*n+e*this._x,
this._y=t*i+e*this._y,this._z=t*r+e*this._z,this.normalize(),this}...}
```

- The accumulate `a = s*t._w + n*t._x + i*t._y + r*t._z` with `s=this._w, n=this._x, i=this._y, r=this._z`
  is **w-first, left-assoc** — exactly the shipped `sh1_math.c:129-130`.
  The W142 gate's failing assertion demanded the pre-W191 `quat_dot64(a, b)` call instead;
  the w191 gate (A1) pins the shipped string — the two gates demanded opposite laws.
- `Number.EPSILON` = 2.2204460492503131e-16 = 2^-52 (verified numerically).
- r170 `normalize()` and `length()` quoted in §1's F7 row (the `0===t` guard sets
  `_x=0,_y=0,_z=0,_w=1`; the else-arm is the reciprocal multiply; `length()` is the
  xyzw-order float64 sqrt — i.e. `sqrt(quat_dot64(q,q))`, so the C twin reuses the
  existing helper).

### 2.2 The gate's ref_slerp was the pre-W191 law (F5.3) — measured proof

Probe (`/tmp/w215_ver1b/straddle_probe2.c`, the W191 battery generator verbatim,
2,000,000 pairs): the shipped port vs the gate's OLD ref_slerp (xyzw cosHalf + `ref_norm`
tail) — **25,261 pairs diverge, max component diff 5.520e-05** (identical to the W191
harness's own census); the shipped port vs the FIXED ref_slerp (w-first cosHalf + r170
normalize twin) — **0 divergences (bitwise) on all 2,000,000 pairs** (the battery fires the
lerp branch 27,025 times, so the twin tail is exercised). The old ref_slerp's B2 pass at
HEAD is battery luck, not law: the gate's [B] battery keeps half-angles in 1e-3..pi-1e-3,
so cosHalf never approaches the 1-ulp64-of-1.0 boundary where the two accumulation orders
diverge observably (the divergent class needs |cosHalf| within ~1.1e-16 of 1.0).

### 2.3 The current line anchors (every one opened)

| Anchor | Verified current truth |
|---|---|
| `quat_from_basis` | `sh1_math.c:167-199`; fwd decl at `:162` (audit's claim confirmed) |
| `quat_norm` | `sh1_math.c:79-96` |
| sh1_camera.c cite | `:1019-1021` — "Shepperd (quat_from_basis, sh1_math.c — line cites here are drift- * fragile …; the anchor is the function)" (position-independent since #903's fixup) |
| camtrack.html cites | **`:9401`** "extraction of quat_from_basis, sh1_math.c:167-199 — same branches)" and **`:9420`** "/* quat_norm (sh1_math.c:79-96) — the LUT basis…" — **NOT :9413/:9421 as the audit's F5 text says** (the audit's own numbers carry a 12/1-line slip; the A-agent's report §6 independently found the same 9401/9420). This patch set anchors to the verified 9401/9420. |
| sh1_vcam.c cite | `:2678` "the Shepperd extraction of quat_from_basis, sh1_math.c:141-173" — stale content (141-173), still present at HEAD (the A-agent's Adj-1 re-points it in their set) |
| camtrack_quat_parity.mjs cite | `:128` "quat_from_basis, * sh1_math.c:141-173" — stale content, present at HEAD (A-agent's Adj-2) |
| CDN pin / turnStepLimited / quatNorm | `camtrack.html:9039` (`const THREE_CDN = '…three@0.170.0'`), `:9463` (`const ang = q.angleTo(target);`), `:9465` (the `ang > maxStep && ang > 1e-7` slerp line), `:9423-9424` (the quatNorm law) — all opened; the gate's old labels 8997/9347/9349/9310/9311 were rotted, content checks all still pass |
| The caller guard | `sh1_camera.c:1227-1228` `if (ang > maxStep && ang > 1e-7) return quat_slerp(...)` inside `turn_step_limited` (`:1224-1230`) |

### 2.4 WORKLOG adjudication search (F7 decision basis)

Queries run against WORKLOG.md (2.1 MB): `lerp branch` (0 hits), `lerp-branch|lerp.branch|the lerp`
(1 hit, unrelated W-mapmsg clamp), `slerp.*normalize|normalize.*slerp` (0), `quat_norm|quatNorm`
(W142 :15529 — the quat_norm function law; W144 :15530/:15596 — cite re-points; #903 :18670 — the
position-independent anchor; none about the lerp tail), `Number.EPSILON|V46 O1|O1-a` (only W142
:15529), `this.normalize|normalize()|reciprocal` (only GTE/UNR material). **Verdict: unadjudicated →
SHIP** per the project's W191 standard. The audit's alternative (keep + document) is inferior to
restoration under that standard, and the restore is provably inert (§1 F7 row).

---

## 3) THE EXACT PATCHES

Three files. B1+B2+B3 form the B half; the A-agent's set (F1-F4 + Adj-1..Adj-5) is disjoint
from B2/B3 and overlaps B3 only in the harness `:13` cite re-point (see §5).

### Patch B1 — `tools/tests/math_quat_laws_test.py` (F5 fix + F7 lockstep; +9 lines, no external line pins on this file — grep-verified)

**(a) PORT-SOURCE — the contradictory assertion becomes the W191 law** (same string the
w191 gate's A1 pins):

```python
# OLD
    fails += gate("quat_slerp's cosHalf is the double dot",
                  "double cosHalf = quat_dot64(a, b);" in code)
# NEW
    fails += gate("quat_slerp's cosHalf is the inlined W-FIRST dot "
                  "(W191 — r170's own slerp law)",
                  "double cosHalf = (double)a.w * b.w + (double)a.x * b.x\n"
                  "                   + (double)a.y * b.y + (double)a.z * b.z;" in code)
```

**(b) HARNESS `ref_slerp` — cosHalf to the w-first law + honest comment** (unique context:
the comment block directly above `static Quat ref_slerp`):

```c
/* OLD */
/* three.js r170 slerp in double, cast once at the final store (the
 * port's own store points) — the parity reference for the main path. */
static Quat ref_slerp(Quat a, Quat b, float t) {
    if (t <= 0.0f) return a;
    if (t >= 1.0f) return b;
    double cosHalf = ref_dot64(a, b);
/* NEW */
/* three.js r170 slerp in double, cast once at the final store (the
 * port's own store points) — the parity reference for the main path.
 * W215: cosHalf is the W-FIRST inlined accumulate (r170 slerp's own
 * law — the pre-W191 xyzw ref_dot64 order was not); the lerp tail is
 * r170's normalize() twin, same as the port. */
static Quat ref_slerp(Quat a, Quat b, float t) {
    if (t <= 0.0f) return a;
    if (t >= 1.0f) return b;
    double cosHalf = (double)a.w * b.w + (double)a.x * b.x
                   + (double)a.y * b.y + (double)a.z * b.z;
```

**(c) HARNESS `ref_slerp` lerp tail — the r170 normalize twin** (unique context: the lerp
branch inside ref_slerp — the `old_slerp` witness below keeps its own `old_norm` tail):

```c
/* OLD (inside ref_slerp only) */
        Quat r = { s * a.x + t * target.x, s * a.y + t * target.y,
                   s * a.z + t * target.z, s * a.w + t * target.w };
        return ref_norm(r);
    }
/* NEW */
        Quat r = { s * a.x + t * target.x, s * a.y + t * target.y,
                   s * a.z + t * target.z, s * a.w + t * target.w };
        double l = sqrt(ref_dot64(r, r));
        if (l == 0.0) { r.x = r.y = r.z = 0.0f; r.w = 1.0f; return r; }
        double inv = 1.0 / l;
        r.x = (float)(r.x * inv); r.y = (float)(r.y * inv);
        r.z = (float)(r.z * inv); r.w = (float)(r.w * inv);
        return r;
    }
```

**(d) CITES — re-anchored to the current checkout** (six blocks):

```python
# OLD
    ok = (len(math_lines) >= 173 and
          math_lines[140].startswith("static Quat quat_from_basis(v3 x, v3 y, v3 z) {") and
          math_lines[172] == "}")
    fails += gate("sh1_math.c:141-173 IS quat_from_basis (:136 is the fwd decl)",
                  ok)
    ok = (len(math_lines) >= 82 and
          math_lines[66].startswith("static Quat quat_norm(Quat q) {") and
          math_lines[81] == "}")
    fails += gate("sh1_math.c:67-82 IS quat_norm", ok)
# NEW
    ok = (len(math_lines) >= 199 and
          math_lines[166].startswith("static Quat quat_from_basis(v3 x, v3 y, v3 z) {") and
          math_lines[198] == "}")
    fails += gate("sh1_math.c:167-199 IS quat_from_basis (:162 is the fwd decl)",
                  ok)
    ok = (len(math_lines) >= 96 and
          math_lines[78].startswith("static Quat quat_norm(Quat q) {") and
          math_lines[95] == "}")
    fails += gate("sh1_math.c:79-96 IS quat_norm", ok)
```

```python
# OLD
    ok = ("quat_from_basis, sh1_math.c:141-173" in
          text_of(os.path.join(REPO, "src", "sh1_camera.c")))
    fails += gate("sh1_camera.c:904 cites quat_from_basis :141-173", ok)
    ok = ("quat_from_basis, sh1_math.c:141-173" in
          text_of(os.path.join(REPO, "src", "sh1_vcam.c")))
    fails += gate("sh1_vcam.c:2612 cites quat_from_basis :141-173 "
                  "(quat_from_lookat was removed in V51)", ok)
    fails += gate("camtrack.html:9288 cites quat_from_basis :141-173",
                  "quat_from_basis, sh1_math.c:141-173" in html)
    fails += gate("camtrack.html:9307 cites quat_norm :67-82",
                  "quat_norm (sh1_math.c:67-82)" in html)
# NEW
    cam = text_of(os.path.join(REPO, "src", "sh1_camera.c"))
    ok = ("(quat_from_basis, sh1_math.c" in cam and
          "the anchor is the function" in cam)
    fails += gate("sh1_camera.c:1019-1021 cites quat_from_basis "
                  "position-independently (the anchor is the function)", ok)
    ok = ("quat_from_basis, sh1_math.c:141-173" in
          text_of(os.path.join(REPO, "src", "sh1_vcam.c")))
    fails += gate("sh1_vcam.c:2678 cites quat_from_basis :141-173 "
                  "(quat_from_lookat was removed in V51)", ok)
    fails += gate("camtrack.html:9401 cites quat_from_basis :167-199",
                  "quat_from_basis, sh1_math.c:167-199" in html)
    fails += gate("camtrack.html:9420 cites quat_norm :79-96",
                  "quat_norm (sh1_math.c:79-96)" in html)
```

Note the sh1_vcam.c check: the label re-anchors :2612→:2678 but the CONTENT still pins the
string currently at HEAD ("141-173") — this gate matches the current checkout exactly, per
the coordination instruction. See §5 for the lockstep delta required when the A-agent's
Adj-1/Adj-2 re-points land.

**(e) JS-LAW + HARNESS + docstring prose labels** (content checks unchanged, labels re-pointed):
`camtrack.html:8997`→`9039` (docstring + gate label), `:9347`→`9463`, `:9349`→`9465`,
`:9310`→`9423` (docstring + gate label), `:9311`→`9424` (both branches of the guard gate),
HARNESS `[C]` `sh1_camera.c:1094-1100`→`1224-1230`, HARNESS `[N]` `:9310-9311`→`:9423-9424`,
docstring `sh1_camera.c:1095-1098`→`1227-1228`, docstring F2 note updated to
"quat_from_basis is sh1_math.c:167-199 (:162 is the fwd decl; re-anchored W215 after W191's
+26-line shift), quat_norm is :79-96". (The `:1095-1098`/`:1094-1100` docstring/harness
labels were not in the audit's list; they are the same rot class in the same file and were
verified against `turn_step_limited` at :1224-1230 — included, flagged here as slightly
beyond the audit's enumerated list.)

**(f) NEW PORT-SOURCE gate for the F7 twin** (inserted after the Number.EPSILON gate):

```python
    fails += gate("the slerp lerp-branch tail is r170's normalize() twin "
                  "(W215: the dot-order length, 0 === l -> {0,0,0,1}, the "
                  "reciprocal multiply — quat_norm is out of the branch)",
                  "double l = sqrt(quat_dot64(r, r));" in code and
                  "if (l == 0.0) { r.x = r.y = r.z = 0.0f; r.w = 1.0f; "
                  "return r; }" in code and
                  "double inv = 1.0 / l;" in code and
                  "(float)(r.x * inv)" in code and
                  "return quat_norm(r);" not in code)
```

### Patch B2 — `src/sh1_math.c` (F7: the r170 normalize twin in the lerp branch) — **LINE-COUNT-NEUTRAL**

The slerp region `:113-148` is rewritten **36 lines → 36 lines** (the comment budget is
re-spent: the 11-line W191 comment block compresses to a 6-line header merged with the
function header; the freed lines fund the twin; the branch condition, the cosHalf law, the
sign flip, the early return, and the blend math are untouched — only the tail changes and
the comments are re-worded):

```c
/* OLD (sh1_math.c:113-148) */
/* three.js Quaternion.slerp: this=qA rotates toward qB by t (mathematically
 * the standard slerp with sign fix + linear blend near 0 angle) */
static Quat quat_slerp(Quat a, Quat b, float t) {
    if (t <= 0.0f) return a;
    if (t >= 1.0f) return b;
    /* W191: three.js r170's slerp does NOT call dot() — it INLINES the
     * W-FIRST accumulation (Quaternion.js slerp: let a = s*t._w + n*t._x
     * + i*t._y + r*t._z, with s = this._w, n = this._x, i = this._y,
     * r = this._z — left-assoc), a DIFFERENT float64 sum from dot()'s
     * xyzw order (quat_dot64 above models dot()/the camtrack norm law
     * and stays xyzw). The straddle class: a = b = (4.177032768660449e-05,
     * 2.1477068531608739e-04, -1.0653512150927406e-04, 0.9999999703895297)
     * gives xyzw -> exactly 1.0 (the early-return), w-first -> the next
     * double below (the lerp branch). Unobservable in the caller domain
     * (sh1_camera.c's ang > 1e-7 guard keeps both orders strictly < 1 —
     * the W139 law); the verbatim form restored for fidelity. */
    double cosHalf = (double)a.w * b.w + (double)a.x * b.x
                   + (double)a.y * b.y + (double)a.z * b.z;
    Quat target = b;
    if (cosHalf < 0) {
        target = quat_neg(b);
        cosHalf = -cosHalf;
    }
    if (cosHalf >= 1.0) return a; /* identical */
    double sqrSinHalf = 1.0 - cosHalf * cosHalf;
    /* three.js r170: the lerp branch fires at o <= Number.EPSILON
     * (= DBL_EPSILON = 2.220446049250313e-16), not 1e-12 (V46 O1-a) */
    if (sqrSinHalf <= 2.2204460492503131e-16) {
        Quat r;
        float s = 1.0f - t;
        r.x = s * a.x + t * target.x;
        r.y = s * a.y + t * target.y;
        r.z = s * a.z + t * target.z;
        r.w = s * a.w + t * target.w;
        return quat_norm(r);
    }
/* NEW (36 lines; the r170 tail: length() = the dot() xyzw order via the
 * existing quat_dot64 helper, 0 === l -> {0,0,0,1} exactly as r170 sets
 * _x=0,_y=0,_z=0,_w=1, then the reciprocal multiply with the cast once at
 * the final float store — the file's own W142 convention) */
/* three.js Quaternion.slerp: this=qA rotates toward qB by t. W191: r170's
 * slerp does NOT call dot() — it INLINES the W-FIRST accumulation
 * (s = this._w, n = this._x, i = this._y, r = this._z; a = s*t._w +
 * n*t._x + i*t._y + r*t._z, left-assoc), a DIFFERENT float64 sum from
 * dot()'s xyzw order (quat_dot64 above models dot()/the camtrack norm
 * law, stays xyzw) — the verbatim form restored for fidelity. */
static Quat quat_slerp(Quat a, Quat b, float t) {
    if (t <= 0.0f) return a;
    if (t >= 1.0f) return b;
    double cosHalf = (double)a.w * b.w + (double)a.x * b.x
                   + (double)a.y * b.y + (double)a.z * b.z;
    Quat target = b;
    if (cosHalf < 0) {
        target = quat_neg(b);
        cosHalf = -cosHalf;
    }
    if (cosHalf >= 1.0) return a; /* identical */
    double sqrSinHalf = 1.0 - cosHalf * cosHalf;
    /* three.js r170: the lerp branch fires at o <= Number.EPSILON
     * (= DBL_EPSILON = 2.220446049250313e-16), not 1e-12 (V46 O1-a);
     * unreachable in the caller domain (ang > 1e-7). W215: the tail
     * is r170's this.normalize() twin — the dot()-order length in
     * double, 0 === l -> {0,0,0,1}, reciprocal multiply, NOT quat_norm. */
    if (sqrSinHalf <= 2.2204460492503131e-16) {
        Quat r; float s = 1.0f - t;
        r.x = s * a.x + t * target.x;
        r.y = s * a.y + t * target.y;
        r.z = s * a.z + t * target.z;
        r.w = s * a.w + t * target.w;
        double l = sqrt(quat_dot64(r, r));
        if (l == 0.0) { r.x = r.y = r.z = 0.0f; r.w = 1.0f; return r; }
        double inv = 1.0 / l;
        r.x = (float)(r.x * inv); r.y = (float)(r.y * inv);
        r.z = (float)(r.z * inv); r.w = (float)(r.w * inv);
        return r;
    }
```

Comment content deliberately moved out of `sh1_math.c` (documented nowhere else it
mattered): the straddle-pair worked example and the explicit caller-guard sentence — both
remain verbatim in the W191 gate artifact `w191_math_slerp_dot_harness.c:18-30` and
`:113-124`, and in WORKLOG:19086; the caller-guard fact is re-stated in the new branch
comment ("unreachable in the caller domain (ang > 1e-7)"). The w191 gate's A4 pin
("W-FIRST accumulate is inlined at quat_slerp's own call") lives in the `quat_dot64`
comment (`:63`) — untouched. The w191 A1 pin (the cosHalf two-liner) is byte-preserved.

### Patch B3 — `tools/tests/w191_math_slerp_dot_harness.c` (F6) — **LINE-COUNT-NEUTRAL**

The false immunity paragraph `:23-30` (8 lines) is replaced 1:1 by the true law (8 lines),
and the stale cite at `:13` is re-pointed (same-width digit swap):

```c
/* OLD (:13) */
/* for dot()/the camtrack norm law, camtrack.html:9328-9329). The      */
/* NEW (:13) */
/* for dot()/the camtrack norm law, camtrack.html:9423-9424). The      */

/* OLD (:23-30) */
/* THE FLOAT32 POOL IS IMMUNE (the no-behavior-change proof): Quat      */
/* stores float32, and widening float32 terms to double makes every    */
/* partial sum in BOTH orders exact (the term magnitudes sit far from  */
/* the double rounding edge), so the two orders are BIT-IDENTICAL on   */
/* the entire float32 pool — a 1e8-sample battery below asserts it.   */
/* The fix is therefore a verbatim-fidelity restoration with ZERO      */
/* observable behavior change (the caller domain's ang > 1e-7 guard —   */
/* the W139 law — is doubly safe).                                      */
/* NEW (8 lines) */
/* THE FLOAT32 DIVERGENCE CLASS (the real census, not immunity):       */
/* widening float32 terms to double makes every PRODUCT exact, but    */
/* the partial SUMS still round when the products span more than 53    */
/* bits, so the two orders DIFFER on a thin float32 class — the        */
/* 2,000,000-pair battery below censuses it (25,261 pairs diverge,     */
/* max component diff 5.5e-5; T1c's pair is one). The fix is a         */
/* verbatim-fidelity restoration confined to that sub-visual class;    */
/* the caller's ang > 1e-7 guard keeps it unobservable (the W139 law). */
```

(All three numbers were re-measured this session — see §4. The paragraph now agrees with
the file's own T1c/T2a checks, the `.py` wrapper's docstring, and the README entry, all of
which already state the true law.)

---

## 4) GATE OUTPUTS — RED → GREEN proof

**RED (HEAD, before):** `python3 tools/tests/math_quat_laws_test.py` → **`6 FAIL — 25/31 gates`**:

```
  FAIL  sh1_math.c:141-173 IS quat_from_basis (:136 is the fwd decl)
  FAIL  sh1_math.c:67-82 IS quat_norm
  FAIL  sh1_camera.c:904 cites quat_from_basis :141-173
  FAIL  camtrack.html:9288 cites quat_from_basis :141-173
  FAIL  camtrack.html:9307 cites quat_norm :67-82
  FAIL  quat_slerp's cosHalf is the double dot
```
(all NUMERICAL sections PASS at HEAD — the harness compiles and every quat law holds;
only the six bookkeeping/law assertions fail).

**GREEN stage 1 (patch B1 applied to the gate, code still pristine HEAD):**
`ALL PASS — 31/31 gates` — proves the F5 re-anchor + w-first fix are correct against the
current checkout.

**GREEN stage 2 (B1 + B2 + B3, the full B set):**

```
  PASS  quat_slerp's cosHalf is the inlined W-FIRST dot (W191 — r170's own slerp law)
  PASS  the slerp lerp-branch tail is r170's normalize() twin (W215: the dot-order length, 0 === l -> {0,0,0,1}, the reciprocal multiply — quat_norm is out of the branch)
  ...
  [B] max angle err 0.000e+00, max slerp comp err 0.000e+00
      PASS  B2 port slerp == the float64-law slerp (main path, both sign sides)
  ...
ALL PASS — 32/32 gates            (31 re-anchored + the new F7 twin pin)
```

**The other gates (unchanged behavior, re-run after B2/B3):**

- `w191_math_slerp_dot_test.py`: **ALL PASS** (A1-A4 source checks + B1/B2 battery) —
  at HEAD, with B2, and with B2+B3 (the F6 header edit and the F7 code change do not
  touch any of its pins; the harness battery prints `2000000 pairs, 25261 diverge, max
  component diff 5.520e-05`, 10 checks ALL PASS).
- `w184_turnfilter_jump_harness.c` (unity build with the patched `src/`, the real
  `cam_update_track`): **31 checks, ALL PASS** — identical to HEAD (the F7 branch is
  unreachable in its domain).
- Battery probe (`straddle_probe2.c`, the W191 generator): port vs OLD ref 25,261
  divergent (max 5.520e-05) / port vs FIXED ref **0 of 2,000,000** — the ref_slerp fix is
  the port's law, bitwise.
- CI note: `.github/workflows/poc.yml` does not invoke any of these three gates (grep of
  the tracked workflow), so no CI-ordering concern.

---

## 5) LINE-COUNT NEUTRALITY + COORDINATION

| File | Edit | Neutrality |
|---|---|---|
| `src/sh1_math.c` | B2: slerp region `:113-148` | **NEUTRAL — 36 → 36 lines** (file stays 249 newlines / 250 editor lines). Verified post-patch: `:162` fwd decl, `:167-199` quat_from_basis, `:79-96` quat_norm all unchanged, so the live `camtrack.html:9401/:9420` cites, the gate's re-anchored CITES, and every other sh1_math.c pin below the region hold without any combined-anchor work. This was the decisive reason to prefer neutrality: a non-neutral F7 would have re-rotted `camtrack.html:9401` (167-199) and required a 3-file combined anchor set. |
| `tools/tests/w191_math_slerp_dot_harness.c` | B3 | **NEUTRAL — 8 → 8 lines** (paragraph) + a same-width digit swap (`:13`). Nothing in the repo pins this file's line numbers (grep census: the harness itself, the `.py` wrapper (compile+run only), README (content description, no lines) — neutral regardless, per instruction). |
| `tools/tests/math_quat_laws_test.py` | B1 | **NOT neutral — +9 lines** (docstring/comment/harness growth). Safe: grep census found zero line-number pins on this file anywhere in the repo (the only mentions of `math_quat_laws` are the WORKLOG's historical records, which the gate's own "live code/docs only" convention excludes, and the file itself). |

**Coordination with the A-agent set (F1-F4 + Adj-1..Adj-5, `w215_ver_sh1_math_a.md`):**

1. **sh1_math.c:** their edits (line 10, line 26, lines 65-71, line 80 — all in comment
   blocks ABOVE quat_slerp) are line-count-neutral per their verified numstat (10/10);
   with them, `quat_norm` stays 79-96 and `quat_from_basis` stays 167-199 (their §3 states
   this explicitly, matching my post-B2 anchors). **Assumption, stated:** the B anchors
   remain valid iff the A patches are line-count-neutral as instructed/verified; if any
   future wave edits sh1_math.c non-neutrally, the gate fails loudly at the CITES section
   and must be re-anchored in that wave (the designed lockstep behavior). B2's region
   (:113-148) and their regions (:9-12, :25-29, :55-87) are disjoint — the sets merge clean.
2. **The harness `:13` cite (F3 site 3):** the A set also carries the identical
   same-width edit (`9328-9329` → `9423-9424`). **Land it once** — it is byte-identical
   in both patch sets.
3. **The sh1_vcam.c:2678 / camtrack_quat_parity.mjs:128 content checks (the ordering
   coupling):** the B gate pins the CURRENT checkout (the stale "141-173" strings still at
   HEAD, labels re-anchored to :2678/:128). The A set's Adj-1/Adj-2 re-point those two
   cites to "167-199". Therefore: **if the A re-points land, the B gate's two content
   assertions must be updated in the same PR** — the exact lockstep delta (tested green in
   the prototype tree, `ALL PASS — 32/32`):

```python
# sh1_vcam.c check -> assert the re-pointed content
    ok = ("quat_from_basis, sh1_math.c:167-199" in
          text_of(os.path.join(REPO, "src", "sh1_vcam.c")))
    fails += gate("sh1_vcam.c:2678 cites quat_from_basis :167-199 "
                  "(quat_from_lookat was removed in V51)", ok)
# camtrack_quat_parity.mjs check -> same
                  "quat_from_basis,\n * sh1_math.c:167-199" in mjs)
# (label: "...the surviving quat_from_basis :167-199")
```

   Recommended landing order: A+B together in one wave with this delta folded in (the
   end state has zero stale `141-173` strings repo-wide and a fully green gate); B alone
   is green at pristine HEAD as delivered.

**Pin census (F5.6, whole-repo grep of src/, tools/, docs (git), Makefile*, *.md, *.py,
*.c, *.mjs):** the only live pins on the anchors this set touches are
`camtrack.html:9401/:9420` (the cites themselves — asserted by the fixed gate),
`sh1_camera.c:1019-1021` (asserted), the w191 gate's A1 string (now consistent with the
fixed W142 gate), and the two stale-cite strings at `sh1_vcam.c:2678` /
`camtrack_quat_parity.mjs:128` (covered by item 3 above). Pre-existing stale pins NOT
touched by this set (next cite wave, per the A-agent's L-list): `camera_roads.py:65`
("sh1_math.c:210"), `t2_camtrack_drivers_test.mjs:146` ("src/sh1_math.c:30") — both are
above slerp, so even a non-neutral F7 would not have shifted them further; with the
neutral B2 they are exactly as before.

---

## 6) RESIDUALS / next actions

1. Land B1+B2+B3 (one PR or three per the repo's one-PR-per-issue convention: B2 is the
   code fix, B1 its gate, B3 the F6 doc fix), folding in the §5.3 lockstep delta if the
   A set lands in the same wave, and de-duplicating the harness `:13` edit.
2. The wallpaper twin (`wallpaper_main/app/src/main/cpp/sh1_math.c`, md5-identical to the
   PoC copy at HEAD) carries the same F7 tail — the standard twin carry is required for
   B2 (and B3's twin, if the wallpaper tree mirrors tools/tests) when the PoC side merges.
3. Not touched (verified, out of half-B scope): the t<=0/t>=1 clamp guards
   (owner-accepted at W142), the float32 blend/store class of the lerp branch
   (W142-adjudicated, modeled by the gate), the F4 numeric-claim text in sh1_math.c:68-71
   (A-agent's), and the audit's own `:9413/:9421` slip — corrected to the verified
   `:9401/:9420` in every anchor this set writes.

*No repository was modified: no commits, branches, or pushes; PoC main stays `95549c6`
with `git status --porcelain` empty and `src/sh1_math.c` md5 `60208e88…`. All prototyping,
patch scripts, probes, and the minimal tree live under `/tmp/w215_ver1b/` (outside both
repos); the only file written in the workspace is this report.*
