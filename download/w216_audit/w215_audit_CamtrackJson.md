# W215-AUD-2 — CamtrackJson.java zero-trust audit

File: `/home/z/my-project/audit/wallpaper_main/app/src/main/java/xyz/zedler/patrick/doodle/util/CamtrackJson.java` (695 lines, HEAD `6cca705`, 2026-12-30)
References: `/home/z/my-project/audit/PoC/tools/camtrack.html` (22,637 lines, the deployed v1.4.19 editor), `/home/z/my-project/audit/PoC/src/sh1_json.c` + `/home/z/my-project/audit/wallpaper_main/app/src/main/cpp/sh1_json.c` (byte-identical, `diff`-verified), `PoC/src/sh1_camdat.c` + twin (byte-identical), `PoC/src/fog_poc.c` (147 lines) + twin (170 lines), `PoC/WORKLOG.md`, `PoC/AUDIT.md`/`AUDIT_HISTORY.md` (no CamtrackJson mentions), wallpaper git history.

## 1) VERDICT

**FINDINGS-CONFIRMED, 8 total: 3× DOC-CITE (S2), 1× CODE-BUG (S3, latent), 4× DOC-CLAIM (S3). No S1.**
The parse/write engine itself is in excellent shape: the ECMA-262 JSON grammar (number production, escapes, depth cap 64, whitespace, trailing content) was traced case-by-case and is accept/reject-identical to the C twin (`sh1_json.c`) and to `JSON.parse`; the `JSON.stringify(v, null, 2)` writer structure and the `formatNumber` ECMAScript shapes are correct and test-pinned; `duplicateKey()` is a faithful line-by-line port of `camtrack.html:8873-8925` (the V45 `jsonDuplicateKey`). The defects are concentrated in the documentation layer: **all three remaining line/file citations of the engine parser are wrong at this checkout** (the two `fog_poc.c` body cites point at a file in which the cited functions do not exist at all — they were stale on the file's arrival day and survived the W146 re-point that fixed only the header cite; the header's `:155-161` cite, fixed to correct at W146 (`519d158`), drifted +25 lines at the W197 twin carry (`858ee7c`) and now lands inside the string-escape UTF-8 encoder), plus one latent accessor divergence (`jint`), one false "exactly the grammar" header claim (\u0000), one stale engine-behavior rationale (the "64-byte buffer" overflow story), and two byte-compat overclaims (sub-1e-6 passthrough values; lone surrogates).

## 2) FINDINGS

### F1 — DOC-CITE, S2 — header cites `json_number_valid` at `:155-161`; the function is at `:180-201`

Java (lines 37-41, header):
> `* (3) parsing accepts exactly the grammar the engine's own` / `* MINI JSON PARSER (cpp/sh1_json.c — the post-split home; the number` / `* grammar itself at json_number_valid, :155-161) accepts: standard JSON with`

Reference — `wallpaper_main/app/src/main/cpp/sh1_json.c:180-201` (byte-identical in `PoC/src/sh1_json.c`):
> `180: static int json_number_valid(const char *s, size_t n) {` … `200:     return i == n;` / `201: }`

What actually sits at the cited lines — `sh1_json.c:155-161` is the tail of `jparse_string_raw`'s \uXXXX UTF-8 encoder:
> `155:                    out[n++] = (char)(0x80 | (cp & 0x3F));` / `156:                }` / `157:                continue;` / `158:            }` / `159:            default: p->failed = 1; free(out); return NULL;`

History (verified in the wallpaper repo): the W146 re-point commit `519d158` (2026-12-23) wrote `:155-161` against the then-current 430-line `sh1_json.c`, where `json_number_valid` began at `:153` (`git show 519d158:app/src/main/cpp/sh1_json.c | rg -n json_number_valid` → `153:`). The W197 twin carry `858ee7c` (2026-12-29) replaced it with the 495-line PoC state (the W111 escape-free fast-path block at `:78-103` etc.), shifting the function to `:180-201`. Nobody re-pointed the Java cite — the same "+64 parser shift" mechanism the PoC WORKLOG documents for the camtrack.html cluster (PoC/WORKLOG.md:15627: "every accessor cite into sh1_json.c went stale at the W120 #482-#486 merge (the uniform +108 accessor / +64 parser shifts prove the mechanism)"). An auditor following `:155-161` reads *string-escape* code and may conclude the cite refers to something else — actively misleading, not merely drifted.

**Suggested exact fix** (comment-only): in the header, `…the number grammar itself at json_number_valid, :155-161` → `…the number grammar itself at json_number_valid, :180-201`.
**Confidence: certain** (both in-tree copies `diff`-identical; both commits inspected).

### F2 — DOC-CITE, S2 — the depth-cap comment cites `fog_poc.c jparse_value`; `fog_poc.c` contains no `jparse_value` (unity shell since the W66 split)

Java (lines 210-216):
> `/* v9.8 fix (Phase H malformed-JSON battery): the ENGINE's own JSON` / ` * parser caps nesting at depth 64 (fog_poc.c jparse_value:` / ` * "if (p->failed || p->depth > 64) { p->failed = 1; }") — the port`

Reference — `wallpaper_main/app/src/main/cpp/fog_poc.c` is the 170-line unity-build shell:
> `1: /* ============================================================================` / `2:  * fog_poc.c — UNITY BUILD (the W66 core separation, branch cleanup/fog-poc-split)` / … `31: #include "sh1_json.c"`

`rg "jparse_value|json_number_valid|jstr|jnum|jbool|jget|jpush" fog_poc.c` → zero matches. The quoted code actually lives in `sh1_json.c:204`:
> `204:     if (p->failed || p->depth > 64) { p->failed = 1; return NULL; }`

(The Java quote also silently abridges the line, dropping ` return NULL;`.) The header itself (line 38) already states `cpp/sh1_json.c — the post-split home` — the file contradicts itself. History: the W146 re-point commit `519d158` ("cpp/fog_poc.c is the 119-line unity shell since the split") fixed only the header cite; these body cites were **stale on arrival** — at the Java file's introduction commit `be92fa4` (2026-12-21) `fog_poc.c` was already the 103-line shell with no parser (`git show be92fa4:app/src/main/cpp/fog_poc.c | wc -l` → 103; rg for the parser symbols → 0 hits).

**Suggested exact fix** (comment-only): `fog_poc.c jparse_value: "if (p->failed || p->depth > 64) { p->failed = 1; }"` → `sh1_json.c jparse_value (sh1_json.c:204): "if (p->failed || p->depth > 64) { p->failed = 1; return NULL; }"`.
**Confidence: certain.**

### F3 — DOC-CITE, S2 — the typed-accessor banner cites `(fog_poc.c)`; the accessors live in `sh1_json.c`

Java (lines 615-618):
> `/* typed accessors — the jstr()/jnum()/jbool()/jget() lookup helpers   */` / `/* mirror the ENGINE's own semantics (fog_poc.c): wrong-typed values   */` / `/* degrade to the DEFAULT, exactly like the engine's parser            */`

Reference — `sh1_json.c:353-359` (`jget`), `:371-374` (`jnum`), `:477-480` (`jstr`), `:481-484` (`jbool`); `fog_poc.c` has none of them (see F2 evidence). Note the file's *other* accessor cites are correct — line 92: `sh1_json.c:208-234` (the object member loop — verified: `208: if (c == '{') {` … `234:     }`), `jpush :48-61` (verified: `48: static int jpush(…) {` … `61: }`), `jget, sh1_json.c:353-359` (verified exact) — which makes the `(fog_poc.c)` remnant an obvious miss of the W146 re-point.

**Suggested exact fix** (comment-only): `mirror the ENGINE's own semantics (fog_poc.c)` → `mirror the ENGINE's own semantics (cpp/sh1_json.c)`.
**Confidence: certain.**

### F4 — CODE-BUG (latent, zero callers), S3 — `jint` diverges from the engine `jint` for non-finite / out-of-int32 values

Java (lines 671-678):
> `/** engine jint(): the number truncated toward zero, else def */` / `static int jint(Map<String, Object> obj, String key, int def) {` / `  Object v = jget(obj, key);` / `  if (v instanceof Double) {` / `    return (int) (double) (Double) v;` / `  }` / `  return def;` / `}`

Reference — `sh1_json.c:386-393` (jd2i + jint), with its own contract note at `:375-385`:
> `386: static int jd2i(double d) {` / `387:     if (!(d > -2147483649.0 && d < 2147483648.0)) return INT_MIN;` / `388:     return (int)d;   /* in range: truncate toward zero (defined) */` / `…` / `390: static int jint(const JValue *obj, const char *key, int def) {` / `391:     const JValue *v = jget(obj, key);` / `392:     return (v && v->type == JV_NUM) ? jd2i(v->num) : def;` / `393: }`
> and `:382-384`: `…the defined behavior replicates the practical x86-64 cvttsd2si result EXACTLY (the "integer indefinite" INT_MIN for EVERY non-fitting value; trunc toward zero in range)`

Divergence: for a JV_NUM the C `jint` returns **INT_MIN for every non-fitting value (incl. NaN and ±inf)**; Java's `(int)(double)` narrowing (JLS 5.1.3) **saturates**: `NaN→0`, `+inf/1e999→Integer.MAX_VALUE (2147483647)`, `-inf→Integer.MIN_VALUE`. And the editor-parity int fields on the C side do not even use `jint` — they use `jint32`/`js_toint32` (ECMA-262 ToInt32: non-finite→0, wrap mod 2³²; `sh1_json.c:443-459`, applied per `sh1_camdat.c:338/357/379/668/681/688`), which Java's cast also fails to match (`+inf→2147483647` vs ToInt32's `0` — exactly the class the camtrack editor's `| 0` clamps would turn into different exported values, cf. `camtrack.html:8456` `Math.max(-1, Math.min(8, raw.weatherTarget | 0))`: ToInt32(inf)=0 → 0, Java path → 8). In-range values agree (truncate toward zero), so the doc is half-true. Mitigation: `jint` currently has **zero callers** (`rg "jint\(" app/src` → only the definition; CamtrackDoc reads int fields via its own `strictClamp` on raw `Double`s), so the divergence is latent — but the helper is package-visible and its doc actively invites the wrong use ("engine jint()").

**Suggested exact fix**: either delete the unused helper, or make it the true mirror and scope the doc:
```java
/** engine jint() (sh1_json.c:390-393 via jd2i :386-389): truncate toward
 *  zero in range; INT_MIN for every non-fitting value (NaN/±inf/out of
 *  int32 — the x86-64 cvttsd2si "integer indefinite" law), else def */
static int jint(Map<String, Object> obj, String key, int def) {
  Object v = jget(obj, key);
  if (v instanceof Double) {
    double d = (Double) v;
    if (!(d > -2147483649.0 && d < 2147483648.0)) return Integer.MIN_VALUE;
    return (int) d;
  }
  return def;
}
```
(If instead the intent is editor-parity, the twin must be `jint32`/`js_toint32`, as `Sh1Camdat.java:378-395` already implements for its own fields.)
**Confidence: certain** on the divergence and on the zero-caller status; the fix choice is an owner call.

### F5 — DOC-CLAIM, S3 — header's "accepts exactly the grammar the engine's own MINI JSON PARSER accepts" is false: \u0000

Java (lines 364-384, `string()`): the `\u` branch appends any cp including 0:
> `382:               out.append((char) cp);   /* surrogates pass through raw —` / `383:                                           the engine parser does the same */`

Reference — `sh1_json.c:133-140`:
> `133:                /* W120: \u0000 is rejected — the char* data model cannot` / `…` / `138:                 * The Java twin RETAINS the NUL (Java strings can); the` / `139:                 * C model cannot, so the reject is the accurate law. */` / `140:                 if (cp == 0) { p->failed = 1; free(out); return NULL; }`

So `"f\u0000x"` **loads in this parser (and in `JSON.parse`) but is rejected by the engine** — the exact "editor previews something the engine does not boot" class the file's own duplicateKey comment refuses. The behavior asymmetry itself is LEDGERED as a documented deviation (PoC/WORKLOG.md:17909: "STAY RECORDED (documented deviations… NOT defects to fix): … the \u0000 refusal (the char* model law, W120/#486)"), so this finding targets only the header wording: "exactly" is wrong and the Java side nowhere mentions the one documented grammar exception. (The adjacent claim on :382-383 — "surrogates pass through raw — the engine parser does the same" — is TRUE: `sh1_json.c:141` `/* encode UTF-8 (surrogates: keep raw — glTF/camdat are ASCII) */`.)

**Suggested exact fix** (comment-only): after `…accepts: standard JSON with objects, arrays, strings (incl. escapes and 4-hex unicode escapes), numbers, true/false/null.` append: `The one documented exception: \u0000 — the engine's char* model rejects it (sh1_json.c:140, W120/#486); this parser and JSON.parse keep it (Java strings can hold NUL).`
**Confidence: certain** (behavior verified on both sides; ledger verified).

### F6 — DOC-CLAIM, S3 — the v9.8 "64-byte buffer" overflow rationale describes a pre-W120 engine and is false at this checkout (and was false when written)

Java (lines 563-569, `formatNumber` javadoc):
> `* <p><b>v9.8 fix (Phase H harness finding):</b> ECMAScript switches to` / `* the exponential form for {@code |v| >= 1e21} ("1e+308", not a` / `* 309-digit plain integer). The previous plain-decimal expansion was` / `* valid JSON semantically, but the ENGINE's JSON number scanner` / `* tokenises into a 64-byte buffer — a 309-digit literal overflows it` / `* and made the WHOLE camdat fail to load ("JSON parse error").`

Reference — `sh1_json.c:283-306` (the W120 unbounded-token law, present at this checkout **and already present at the Java file's introduction commit `be92fa4`**, verified via `git show be92fa4:app/src/main/cpp/sh1_json.c`):
> `283:         /* W120 (the unbounded token law): ECMA-262 JSONNumber has no` / `284:          * length cap — the old 63-char stack buffer SILENTLY TRUNCATED` / `…` / `290:         char small[64];` / `291:         char *buf = small;` / `…` / `297:                 if (n + 1 >= cap) {` / `298:                     cap = cap * 2;` / `299:                     char *grown = (JValue **)realloc(…` (the heap fallback grows; a 309-digit token is fully scanned, passes `json_number_valid`, and `strtod`s to inf — the camdat **loads**)

So the current engine does NOT fail on a 309-digit literal; the failure mode described ("made the WHOLE camdat fail to load") is the *pre*-W120 behavior the C comment itself records as replaced. The ECMAScript ≥1e21 law is the real and sufficient justification (correctly stated in the same sentence). The stale rationale also lives in `CamtrackDocTest.java:626-630` ("the ENGINE's 64-byte JSON number scanner cannot tokenise (the WHOLE camdat failed to load)") — noted for that file's owner.

**Suggested exact fix** (comment-only): replace the two rationale sentences with: `The previous plain-decimal expansion was valid JSON semantically, but ECMAScript's Number::toString is the reference editor's format — and a 309-digit literal was also hostile to the engine's pre-W120 63-char token buffer (since W120, sh1_json.c:290-306, the scanner grows unbounded and such a literal parses to inf).`
**Confidence: certain** on current behavior (code read + git evidence at both commits).

### F7 — DOC-CLAIM, S3 — "byte-compatible with the reference editor's export" is overbroad: the r4-collapse justification covers only track values, not the raw passthroughs (bounds / light vec3s / ahead / speedMS)

Java (lines 33-37, header):
> `* editor's {@code JSON.stringify(docToJSON(), null, 2)} byte formatting — 2-space` / `* indent, insertion-ordered keys, ECMAScript number formatting — so a` / `* camdat saved by the native editor is byte-compatible with the reference` / `* editor's export;`

vs the file's own caveat (lines 572-575, `formatNumber`):
> `* Sub-{@code 1e-6} exponent formatting for pathological` / `* pass-through bounds values is out of the camdat domain (r4 collapses` / `* every serialized track value below 5e-5 to 0) and stays on the plain` / `* path — valid JSON, identical semantics.`

Reference — `camtrack.html:7488` (r4 verified: `const r4 = v => { const x = Math.round((+v) * 10000) / 10000; return isFinite(x) ? x : +v; };` — the "below 5e-5 collapses to 0" claim is correct for r4'd values), **but** the editor's own export carries raw doubles that bypass r4:
> `8419:       bounds: m.bounds || null,`  (docToJSON)
> `8514:     l.pos = [raw.pos[0], raw.pos[1], raw.pos[2]];` … `8526:   if (raw.ahead != null && typeof raw.ahead === 'number' && isFinite(raw.ahead)) l.ahead = Math.max(0, raw.ahead);`  (sanitizeLight; same for rot/start/end/offset and `speedMS` :8521-8522)

`bounds` are arbitrary GLB float32 geometry (a degenerate vertex at 1e-7 serializes as `"1e-7"` under `JSON.stringify` but as `"0.0000001"` through `formatNumber`'s plain BigDecimal path — the `< 1e-6` exponential regime of ECMAScript Number::toString). Same fields, same writer (`CamtrackJson.write` formats every double). Semantically identical JSON, byte-divergent from the reference editor's export. The javadoc's "out of the camdat domain" is an unenforced assertion about arbitrary GLB geometry.

**Suggested exact fix** (comment-only): in the header, scope the claim — `…byte-compatible with the reference editor's export (the one documented caveat: sub-1e-6 magnitudes, which r4'd track values cannot produce but raw passthroughs — bounds/light vec3s — theoretically can; see formatNumber)`.
**Confidence: high** (JS passthrough sites quoted; the ECMAScript <1e-6 exponential regime is spec).

### F8 — DOC-CLAIM, S3 — "non-ASCII emitted raw, like JSON.stringify" is false for lone surrogates

Java (lines 546-551, `writeString`):
> `        default:` / `          if (c < 0x20) {` / `            sb.append(String.format("\\u%04x", (int) c));` / `          } else {` / `            sb.append(c);    /* non-ASCII emitted raw, like JSON.stringify */`

ES2019 "well-formed JSON.stringify" escapes unpaired surrogates: `JSON.stringify("\uD800") === '"\\ud800"'` — every modern browser (the reference editor's runtime) emits `"\ud800"`. This writer emits the raw char; when the string reaches a UTF-8 file, the encoder substitutes `?` — the round-trip through the Android editor silently corrupts a name that the reference editor preserves. Reachable in principle: `parse()` accepts `"\ud800"` (matching `JSON.parse` and the engine's raw-keep, `sh1_json.c:141`), e.g. in a hand-edited track `name`.

**Suggested exact fix**: either escape lone surrogates (`if (c >= 0xD800 && c <= 0xDFFF` after verifying no pairing — append `String.format("\\u%04x", (int) c)`) to restore ES2019 parity, or scope the comment: `/* non-ASCII emitted raw, like JSON.stringify — lone surrogates excepted (ES2019 escapes them; this writer emits them raw, and UTF-8 output replaces them with '?') */`.
**Confidence: high** on the spec and the JS side; practical impact is hostile/hand-edited-input-only (hence S3).

## 3) VERIFIED-CLEAN (spot-verified exact against references)

- **Number grammar parity (W146 carry)**: `number()` (Java:396-458) implements exactly `'-'? (0 | [1-9][0-9]*)('.'[0-9]+)?([eE][+-]?[0-9]+)?`, traced accept/reject-identical to `json_number_valid` (`sh1_json.c:180-201`) and `JSON.parse`: `01`/`-01`/`00`/`+1`/`-.5`/`.5`/`1.`/`1e`/`1e+`/`--1`/`e1` all rejected on both sides (the C's greedy charset scan + `json_number_valid` yields the same language as Java's inline validation, including in-container residue like `1.2.3` and `1e+5.5` failing the container check on both); `-0` accepted → `-0.0` on both; `1e999` → `+inf` on both (`Double.parseDouble` saturates like `strtod`); trailing content rejected on both (Java:81-84 `trailing content` ↔ `sh1_json.c:343-344`; the C's own comment cites `CamtrackJson.java:79-84`).
- **Depth cap 64**: `MAX_DEPTH=64` (Java:217) with the check at `value()` entry (Java:245-248) has identical off-by-one semantics to `sh1_json.c:204` (`p->depth > 64` at `jparse_value` entry, `depth++` at container open): both accept 65 nested containers, reject the 66th; empty-container early-returns restore depth on both.
- **String escapes**: identical escape set (`n t r b f / " \ uXXXX`), identical rejects (raw control chars `< 0x20` — Java:388-389 ↔ `sh1_json.c:110` (W120); invalid escapes — Java:385-386 ↔ `sh1_json.c:159`; truncated `\u` — Java:365-366 ↔ `sh1_json.c:123`; non-hex — both reject; surrogates kept raw on both — Java:382-383 ↔ `sh1_json.c:141`).
- **Whitespace set** (space/`\t`/`\n`/`\r`): Java:219-228 ↔ `jskip_ws` `sh1_json.c:63-69`; literals exact-prefix `true/false/null` both; BOM rejected by all three.
- **Duplicate-key handling**: parse is LAST-wins like `JSON.parse` (Java:295; `LinkedHashMap.put` also preserves the *first* insertion position for re-put keys, matching JSON.parse property-order semantics) vs the C's FIRST-wins (`sh1_json.c:349-352` W137 note; `jget` :353-359 first match, `jpush` :48-61 appends both) — fully and truthfully documented at Java:88-105, and guarded by `duplicateKey` refusal (see next).
- **`duplicateKey()` (Java:106-193) vs `jsonDuplicateKey` (camtrack.html:8873-8925)**: line-by-line faithful — escape-aware strings with `\uXXXX` DECODED before comparing (the W2-E F2 law; the `sp\u0065edMS`/`speedMS` example at Java:99-101 matches camtrack.html:8883-8888), the `j+5<n` guard + hex-fallback-to-default (both append `'u'` and advance 2), the same 8-entry escape map, the identical "string is a KEY iff next non-ws char is ':'" rule (Java:157-175 ↔ JS:8907-8917), per-object scopes with safe pop-on-empty (Java:183-188 ↔ JS:8921), first-duplicate return (Java:170-172 ↔ JS:8913). The V45 marker cite (Java:88,98 ↔ camtrack.html:8858) is accurate; the caller refusal order (scan before strict parse) matches `importCamdatText` (camtrack.html:8926-8937) via CamtrackDoc:492-500.
- **Correct in-file cites**: `sh1_json.c:208-234` (object member loop), `jpush :48-61`, `jget, sh1_json.c:353-359` (Java:92) — all verified exact in both repo copies; `"JSON parse error"` (Java:568) matches `sh1_camdat.c:599` `LOG_ERR("camdat %s: JSON parse error\n", path)`.
- **Typed accessors** `jstr`/`jnum`/`jbool`/`jget` (Java:620-669): exact type-gated default-on-mismatch semantics of `sh1_json.c:477-480`/`:371-374`/`:481-484`/`:353-359` (only `jint` diverges — F4).
- **Writer formatting = `JSON.stringify(v, null, 2)`**: the JS export call exists verbatim (camtrack.html:9005, 22508: `const json = JSON.stringify(docToJSON(), null, 2);`); `{}`/`[]` for empties, `{\n` + 2-space-per-level indent, `"key": value` with `": "`, `,\n` separators, closing-line indent (Java:491-526) — structurally identical; `writeString` escape set (`\" \\ \n \t \r \b \f`, control chars as lowercase `\u%04x`, `/` unescaped) matches QuoteJSONString (except lone surrogates — F8).
- **`formatNumber` shapes**: integral `< 1e18` → `Long.toString` (JS prints plain integers below 1e21; the 1e18 long-safety bound is sound); `NaN/±Inf` → `null` exactly like `JSON.stringify`; `|v| >= 1e21` → ECMAScript exponential form, traced correct for `1e+308`, `1e21→"1e+21"`, `1.5e+21`, negatives (`-1e+21`), mantissa-strip and explicit `+` sign; `-0.0` → `"0"`; integral `[1e18,1e21)` → plain digits via BigDecimal (ECMAScript stays plain below 1e21); the `"0.0"` strip guard is benign. All pinned by `CamtrackDocTest:175-186` against the shipped `app/src/test/resources/camdat_v13.json` (values verified present: `78.46393585205078` at :21, `1.7012` at :66/:87).
- **Cross-repo drift**: `PoC/src/sh1_json.c` ≡ `wallpaper_main/app/src/main/cpp/sh1_json.c` and `sh1_camdat.c` ≡ twin (byte-identical, `diff`-verified) — no twin-split ambiguity for any cite.
- **`sh1_camera.c`**: no JSON parsing of its own (only the `:911` comment citing `camdat_load_track`'s clamp); the camdat JSON load path is `sh1_camdat.c:599` — no additional contract for this file beyond the accessor/grammar layers checked above.

## 4) KNOWN-DEFERRED / LEDGERED (not re-reported)

- **Last-wins vs first-wins duplicate keys** (Java parse mirrors `JSON.parse`, engine is first-wins): LEDGERED at W146 (PoC/WORKLOG.md:15635, deferred with the V45/#358 prescription) and **resolved** by wallpaper PR #367 / commit `1c1f879` (the `duplicateKey` scanner + CamtrackDoc refusal); the file documents the policy truthfully (Java:88-105, :295). Do not re-report.
- **Leading-zero lenience ('01'/'-01'/'00')**: the W121 verdict (WORKLOG:13290-13311) blocked the carry on PoC #482; #482 merged (WORKLOG:13949-13951) and wallpaper commit `83e7661` landed the strict production — verified present and correct in this file (see VERIFIED-CLEAN). Closed, not open.
- **\u0000 refusal asymmetry** and the **C's surrogate CESU-8 raw emit**: both LEDGERED as documented deviations, "NOT defects to fix" (PoC/WORKLOG.md:17909, W120/#486 + W137 families). Only the Java-side *wording* is reported (F5); no behavior change proposed.
- **PR #376 (the 40-site stale-cite fix, "the Java layer")**: verified it touched ONLY `Sh1Native.java` + `Sh1WallpaperService.java` (merge `e207d96`, branch `w213-java-docs`, 2026-12-30 — `git show --stat` confirms 2 files). **It has zero hunks in CamtrackJson.java**; there is nothing from #376 to verify in this file. The file's own cite debt (F1-F3) is a separate still-open cluster.
- **sh1_camdat.c open PRs #1141/#1142**: no cite in this file targets sh1_camdat.c; no changes proposed there. (Corroborating observation for the F1 drift mechanism, outside this file's scope: `Sh1Camdat.java:378` cites `cpp/sh1_json.c :288-297` for `js_toint32`, which now sits at `:443-452` — same W197-carry drift, for that file's owner.)
- **`CamtrackDocTest` stale rationale** ("the ENGINE's 64-byte JSON number scanner cannot tokenise") — the test-file twin of F6; noted here, fix belongs to the test's owner.
