# W215-VER-2 — independent verification of the CamtrackJson.java audit + exact patches

Verifier: independent VER-2 agent (zero-trust re-verification, no auditor claims taken on faith).
Audited file: `wallpaper_main/app/src/main/java/xyz/zedler/patrick/doodle/util/CamtrackJson.java` (695 lines, HEAD `6cca705`).
Audit under review: `reports/w215_audit_CamtrackJson.md`.

**Tooling reality check (JDK):** `javac` is NOT installed in this sandbox (JRE-style OpenJDK 21 only: `java` 21.0.13.1, no `javac`, no `jshell`, no gradle caches, no junit jars; `./gradlew test` therefore cannot run). The `java` source-file launcher IS available, so every behavior-critical claim was verified by compiling and RUNNING the exact method texts (verbatim-extracted from the repo files) in a scratch harness (`/tmp/w215_ver2/harness/RunVerify.java`), cross-checked against Node v24.24.0 for the ECMAScript side. This is a full runtime verification of the changed methods; the JUnit suite itself could not be executed — see "test impact" per patch below (all tests were read in full; only `CamtrackDocTest.java` touches `CamtrackJson`).

---

## 1) TRIAGE TABLE

| Finding | Audit claim (S) | Verdict | Reason (independently re-verified) |
|---|---|---|---|
| F1 | DOC-CITE, S2 | **CONFIRMED-SHIP** (comment-only) | `json_number_valid` is at `sh1_json.c:180-201` (both repo copies, diff-identical). The cited `:155-161` is the tail of `jparse_string_raw`'s \uXXXX UTF-8 encoder (verified byte-for-byte: `155: out[n++] = (char)(0x80 | (cp & 0x3F));` … `159: default: p->failed = 1; free(out); return NULL;`). History confirmed: at `519d158` (2026-12-23) the function began at `:153` in the 430-line file (the W146 commit message itself carries the `:155-161` cite); the W197 carry `858ee7c` replaced `sh1_json.c` (current file is byte-identical to `858ee7c`'s version, `git diff 858ee7c HEAD` empty) shifting it to `:180`. |
| F2 | DOC-CITE, S2 | **CONFIRMED-SHIP** (comment-only) | `fog_poc.c` is the 170-line unity shell (`#include "sh1_json.c"` at :31); `rg "jparse_value|json_number_valid|jstr|jnum|jbool|jget|jpush" fog_poc.c` → 0 matches. The quoted line lives at `sh1_json.c:204` and DOES include ` return NULL;` (the Java quote abridges it — confirmed). At the Java file's introduction `be92fa4` (2026-12-21) `fog_poc.c` was already the 103-line shell with no parser (`git show be92fa4:...fog_poc.c | wc -l` = 103; rg = 0 hits) — the body cites were stale on arrival, exactly as the audit says. |
| F3 | DOC-CITE, S2 | **CONFIRMED-SHIP** (comment-only) | Accessors verified at `sh1_json.c:353-359` (jget), `:371-374` (jnum), `:477-480` (jstr), `:481-484` (jbool); none in `fog_poc.c`. The file's other accessor cites are correct (line 91 `sh1_json.c:208-234` = the object member loop; `jpush :48-61`; line 92 `jget, sh1_json.c:353-359`) — all opened and verified exact, confirming the `(fog_poc.c)` remnant is a W146 re-point miss. |
| F4 | CODE-BUG latent, S3 | **CONFIRMED-SHIP** (true-mirror code fix) | Divergence proven by runtime on this JVM (see §2). Zero callers re-verified: `rg "jint\("` and broader `rg "jint"` over `app/src` match only the definition + its javadoc. CamtrackDoc reads int fields via `clampInt(double,...)` → its own `jsToInt32` (CamtrackDoc.java:1510-1536), NOT via `CamtrackJson.jint`. |
| F5 | DOC-CLAIM, S3 | **CONFIRMED-SHIP** (comment-only) | `sh1_json.c:133-140` is the W120 \u0000 reject (`:140: if (cp == 0) { p->failed = 1; free(out); return NULL; }`); the Java `string()` \u branch appends any cp including 0 (line 382 `out.append((char) cp)`), and `JSON.parse` keeps NUL — so the header's "exactly the grammar" is false for `\u0000`. Ledger verified at `PoC/WORKLOG.md:17909` ("STAY RECORDED … NOT defects to fix: … the \u0000 refusal (the char* model law, W120/#486)"). The adjacent :382-383 surrogate claim is TRUE (`sh1_json.c:141` keeps surrogates raw). |
| F6 | DOC-CLAIM, S3 | **CONFIRMED-SHIP** (comment-only) | `sh1_json.c:283-306` is the W120 unbounded-token law (`char small[64]` at :290 with heap fallback growing at :297-303; `json_number_valid(buf, n)` at :318; `strtod` at :324 — a 309-digit literal scans whole and parses to its nearest double, which for 1e308 is FINITE, not inf). Already present at `be92fa4` (`:238/:245/:273` in the 426-line file) — the rationale was false when written, as claimed. |
| F7 | DOC-CLAIM, S3 | **CONFIRMED-SHIP** (comment-only) | `r4` verified at `camtrack.html:7488`; `trackToJSON` (:8285) r4s every numeric field (fovDeg, v3j→r4 for start/end/center/lookAt, speedMS, arcs…); `docToJSON:8419` passes `bounds` raw; `sanitizeLight:8513-8526` passes pos/rot/start/end/offset/ahead vec3s and `speedMS` (`:8521-8522`) raw. Runtime: `JSON.stringify(1e-7)` = `1e-7` (Node) vs `formatNumber(1e-7)` = `0.0000001` — same fields, same writer, byte-divergent. |
| F8 | DOC-CLAIM, S3 | **CONFIRMED-SHIP-CODE** (escape lone surrogates) | ES2019 well-formed stringify verified at runtime (Node v24 = the modern-browser class the reference editor runs in): `JSON.stringify("\uD800")` = `"\ud800"`, valid pairs stay raw. The reference editor's export is native `JSON.stringify(docToJSON(), null, 2)` (`camtrack.html:9005`, `:22508`; there is NO custom string escaper in the export path — `rg QuoteJSONString camtrack.html` → 0). The Java writer emits the lone surrogate raw and `"\uD800".getBytes(UTF_8)` = `[0x3F]` = `'?'` (runtime-proven) — silent corruption where the editor preserves the name. See §3 for the decision and the safety proof. |
| ADJ-1 (`Sh1Camdat.java:378`) | corroborating note | **CONFIRMED-SHIP** (cite fix) | `js_toint32` sits at `sh1_json.c:443-452` (verified: signature :443, body :444-451, close :452); `:288-297` is inside the W120 number scanner. Same W197-carry drift class. (Also note `Sh1WallpaperService.java:1248` already cites `:443-452` correctly — the intended value.) |
| ADJ-2 (`CamtrackDoc.java:1515`) — **NEW, missed by the audit** | — | **CONFIRMED-SHIP** (cite fix) | Found during verification: `CamtrackDoc.java:1515` cites `cpp/sh1_json.c:288` for `js_toint32` — same stale class, same fix (`:443-452`). |
| ADJ-3 (`CamtrackDocTest.java:625-628`) | F6 test-file twin | **CONFIRMED-SHIP** (comment-only) | The rationale comment ("the ENGINE's 64-byte JSON number scanner cannot tokenise (the WHOLE camdat failed to load)") is the same stale pre-W120 story. Assertions (including the ≤63-char token check) remain valid and are NOT touched. |

**REJECTED: none.** All 8 audit findings and all 3 adjacent items reproduce. Minor audit-report inaccuracies found during verification (none verdict-flipping) are listed in §6.

---

## 2) F4 DECISION: SHIP the true-mirror `jint` (not LEDGER, not delete)

Evidence (runtime, this JVM — Java 21, harness output verbatim):

```
d=NaN       current=0           proposed=-2147483648     <- DIVERGES (JLS 5.1.3: NaN->0)
d=Infinity  current=2147483647  proposed=-2147483648     <- DIVERGES (JLS 5.1.3 saturates at MAX)
d=1e999     current=2147483647  proposed=-2147483648     <- DIVERGES (parse saturates to +inf)
d=2147483648.0 current=2147483647 proposed=-2147483648   <- DIVERGES (just out of range)
d=1e10      current=2147483647  proposed=-2147483648     <- DIVERGES
d=-Infinity current=-2147483648 proposed=-2147483648     <- agrees by coincidence (saturation floor == INT_MIN)
d=2.7/-2.7/2147483647.0/2147483647.5/-2147483648.0/-2147483648.9/0.0/-0.0/5e-324: identical truncation on both
```

- The C law (`sh1_json.c:386-393`, its contract note at `:375-385`): `jd2i` returns **INT_MIN for EVERY non-fitting value (NaN/±inf/out-of-range)** — "the 'integer indefinite' INT_MIN for EVERY non-fitting value; trunc toward zero in range" — the x86-64 cvttsd2si law. The proposed mirror reproduces this exactly (NaN fails the comparison chain, so it lands on INT_MIN with no special case needed).
- The shipped javadoc ("the number truncated toward zero, else def") is actively false for the divergent class, and the file's stated design is to mirror the engine accessors (banner at :616-618; `jstr`/`jnum`/`jbool`/`jget` are all exact mirrors — verified).
- Zero callers today (verified) → latent-safe.
- The alternative reading (editor-parity ToInt32) already exists in TWO dedicated places (`Sh1Camdat.jsToInt32` :384-401, `CamtrackDoc.jsToInt32` :1520-1536, both with correct `:443-452`-style contracts) — a third copy under a name that the C engine gives to the jd2i accessor would ADD confusion, not remove it. The engine's editor-parity fields use `jint32`/`js_toint32` (`sh1_camdat.c:338/357/379/656-657/668/681/688` — all verified), never `jint`.
- Decision: **SHIP the true-mirror fix** (patch P4). Delete-vs-mirror was an owner call in the audit; the mirror is preferred because it completes the accessor set faithfully and keeps the documented engine law in-tree.

---

## 3) F8 DECISION: SHIP-CODE (escape lone surrogates in `writeString`)

Why SHIP-CODE rather than SHIP-COMMENT:

1. The file's raison d'être (header item (2)) is byte-compatibility with the reference editor's export — the export is native `JSON.stringify` (verified: `camtrack.html:9005`, `:22508`; no custom escaper exists in the file), and ES2019 `JSON.stringify` escapes lone surrogates. Runtime-verified on Node v24: `"\uD800"` → `"\ud800"`, `"\uDC00"` → `"\udc00"`, valid pairs (incl. `U+DBFF U+DFFF` and emoji) stay raw.
2. Without the fix, a lone surrogate that legally parses in (`parse()` keeps it raw, matching `JSON.parse` and the engine's raw-keep at `sh1_json.c:141` — e.g. a hand-edited track `name` carrying `"\ud800"`) is silently corrupted to `'?'` on save: runtime-proven `"\uD800".getBytes(UTF_8)` = `[0x3F]`. The reference editor preserves the name. That is a real round-trip data-loss class, not just a comment inaccuracy.
3. Safety (runtime-proven, see §5): the patched writer is byte-identical to JSON.stringify on all 21 battery cases, byte-identical to the CURRENT writer on every non-lone-surrogate case, and byte-identical over the ENTIRE shipped `camdat_v13.json` (whole-document write + every string in the tree). No existing test pins lone-surrogate raw emission (the only writer test, `jsonWriterFormatting`, is pure ASCII; the byte-compat test's input is BMP-non-surrogate).
4. Only LONE surrogates change; paired surrogates (astral chars) must and do stay raw (JSON.stringify emits them raw — verified cases 12/13/19).

---

## 4) EXACT PATCHES

All patches are against `wallpaper_main` HEAD `6cca705`. OLD blocks were extracted verbatim from the live files (byte-exact, em-dashes and all) and re-checked as unique substrings. The two code patches (P4, P8) were applied to a scratch copy and compile+behavior verified (§5).

### P1 (F1) — header number-grammar cite re-point
FILE: `app/src/main/java/xyz/zedler/patrick/doodle/util/CamtrackJson.java`

OLD:
```java
 * grammar itself at json_number_valid, :155-161) accepts: standard JSON with
```
NEW:
```java
 * grammar itself at json_number_valid, :180-201) accepts: standard JSON with
```

### P2 (F2) — depth-cap comment: cite the real home, restore the elided `return NULL;`
FILE: `app/src/main/java/xyz/zedler/patrick/doodle/util/CamtrackJson.java`

OLD:
```java
     * parser caps nesting at depth 64 (fog_poc.c jparse_value:
     * "if (p->failed || p->depth > 64) { p->failed = 1; }") — the port
     * previously recursed without a cap, so a hostile/corrupted camdat
     * with thousands of nested arrays crashed the editor with a
     * StackOverflowError instead of a clean ParseException. Same limit,
     * same semantics (reject the whole document). */
```
NEW:
```java
     * parser caps nesting at depth 64 (sh1_json.c jparse_value :204:
     * "if (p->failed || p->depth > 64) { p->failed = 1; return NULL; }")
     * — the port previously recursed without a cap, so a hostile or
     * corrupted camdat with thousands of nested arrays crashed the editor
     * with a StackOverflowError instead of a clean ParseException. Same
     * limit, same semantics (reject the whole document). */
```

### P3 (F3) — typed-accessor banner: cite the accessor home
FILE: `app/src/main/java/xyz/zedler/patrick/doodle/util/CamtrackJson.java`

OLD:
```java
  /* mirror the ENGINE's own semantics (fog_poc.c): wrong-typed values   */
```
NEW:
```java
  /* mirror the ENGINE's own semantics (sh1_json.c): wrong-typed values  */
```
(Note: `(sh1_json.c)` rather than the audit's `(cpp/sh1_json.c)` — matches the file's own body-cite style at :91-92 and keeps the banner line at the same width as the line above it. Both are accurate; the header at :38 already states `cpp/sh1_json.c — the post-split home`.)

### P4 (F4) — `jint`: the true mirror of engine `jint`/`jd2i` (code)
FILE: `app/src/main/java/xyz/zedler/patrick/doodle/util/CamtrackJson.java`

OLD:
```java
  /** engine jint(): the number truncated toward zero, else def */
  static int jint(Map<String, Object> obj, String key, int def) {
    Object v = jget(obj, key);
    if (v instanceof Double) {
      return (int) (double) (Double) v;
    }
    return def;
  }
```
NEW:
```java
  /** engine jint() (sh1_json.c:390-393 via jd2i :386-389): truncate toward
   *  zero in range; INT_MIN for every non-fitting value (NaN/-inf/+inf/out
   *  of int32 — the x86-64 cvttsd2si "integer indefinite" law), else def */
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

### P5 (F5) — header: document the one grammar exception
FILE: `app/src/main/java/xyz/zedler/patrick/doodle/util/CamtrackJson.java`

OLD:
```java
 * objects, arrays, strings (incl. escapes and 4-hex unicode escapes),
 * numbers, true/false/null.</p>
```
NEW:
```java
 * objects, arrays, strings (incl. escapes and 4-hex unicode escapes),
 * numbers, true/false/null. The one documented exception: the NUL escape
 * (backslash-u0000) — the engine's char* model rejects it (sh1_json.c:140,
 * W120/#486); this parser and JSON.parse keep it (Java strings can hold
 * NUL).</p>
```
(The exception text deliberately spells the escape as "backslash-u0000" instead of writing the literal sequence: JLS 3.3 processes `\uXXXX` even inside comments, and the file's own convention at :99-100 already avoids the literal form.)

### P6 (F6) — formatNumber javadoc: replace the stale pre-W120 rationale
FILE: `app/src/main/java/xyz/zedler/patrick/doodle/util/CamtrackJson.java`

OLD:
```java
   * <p><b>v9.8 fix (Phase H harness finding):</b> ECMAScript switches to
   * the exponential form for {@code |v| >= 1e21} ("1e+308", not a
   * 309-digit plain integer). The previous plain-decimal expansion was
   * valid JSON semantically, but the ENGINE's JSON number scanner
   * tokenises into a 64-byte buffer — a 309-digit literal overflows it
   * and made the WHOLE camdat fail to load ("JSON parse error"). Java's
```
NEW:
```java
   * <p><b>v9.8 fix (Phase H harness finding):</b> ECMAScript switches to
   * the exponential form for {@code |v| >= 1e21} ("1e+308", not a
   * 309-digit plain integer). The previous plain-decimal expansion was
   * valid JSON semantically, but ECMAScript's Number::toString is the
   * reference editor's export format — and a 309-digit literal was
   * also hostile to the engine's pre-W120 63-char token buffer (the
   * current scanner, sh1_json.c:283-306, grows unbounded and scans such
   * a literal whole, to its nearest double). Java's
```
(Corrects one detail vs the audit's suggested text: a 309-digit literal (1e308 expanded) strtod-parses to the finite 1e308, NOT to inf — "parses to inf" would have repeated the inaccurate-rationale class.)

### P7 (F7) — header: scope the byte-compatibility claim
FILE: `app/src/main/java/xyz/zedler/patrick/doodle/util/CamtrackJson.java`

OLD:
```java
 * camdat saved by the native editor is byte-compatible with the reference
 * editor's export; (3) parsing accepts exactly the grammar the engine's
```
NEW:
```java
 * camdat saved by the native editor is byte-compatible with the reference
 * editor's export (the one documented caveat: sub-1e-6 magnitudes, which
 * r4'd track values cannot produce but raw passthroughs — bounds and the
 * light vec3s — theoretically can; see formatNumber); (3) parsing
 * accepts exactly the grammar the engine's
```

### P8 (F8) — `writeString`: escape lone surrogates (ES2019 parity) (code)
FILE: `app/src/main/java/xyz/zedler/patrick/doodle/util/CamtrackJson.java`

OLD:
```java
        default:
          if (c < 0x20) {
            sb.append(String.format("\\u%04x", (int) c));
          } else {
            sb.append(c);    /* non-ASCII emitted raw, like JSON.stringify */
          }
```
NEW:
```java
        default:
          if (c < 0x20) {
            sb.append(String.format("\\u%04x", (int) c));
          } else if (Character.isHighSurrogate(c)
              && i + 1 < s.length() && Character.isLowSurrogate(s.charAt(i + 1))) {
            sb.append(c).append(s.charAt(++i));   /* valid pair: raw */
          } else if (c >= 0xD800 && c <= 0xDFFF) {
            /* lone surrogate — ES2019 JSON.stringify escapes it (the
             * reference editor's export carries the escaped form); a
             * raw emit would corrupt to '?' through a UTF-8 file */
            sb.append(String.format("\\u%04x", (int) c));
          } else {
            sb.append(c);    /* non-ASCII emitted raw, like JSON.stringify */
          }
```
Semantics (runtime-verified against Node v24 on a 21-case battery, including every pairing edge):
- high surrogate followed by a low surrogate → both emitted raw (JSON.stringify parity; `++i` consumes the pair inside the same iteration);
- any other surrogate (lone high, lone low, reversed pair) → emitted as lowercase `\uXXXX`;
- everything else (incl. all BMP non-surrogate text such as the shipped file's em-dashes) → raw, unchanged.
The comment avoids the literal backslash-u sequence (JLS 3.3; file convention at :99-100).

### P-ADJ1 (ADJ-1) — Sh1Camdat.java stale js_toint32 cite
FILE: `app/src/main/java/xyz/zedler/patrick/doodle/util/Sh1Camdat.java`

OLD:
```java
   * v46 (W5-1): ECMA-262 ToInt32 — the engine's js_toint32 (cpp/sh1_json.c
   * :288-297, applied to these very fields via jint32) WRAPS finite
```
NEW:
```java
   * v46 (W5-1): ECMA-262 ToInt32 — the engine's js_toint32 (cpp/sh1_json.c
   * :443-452, applied to these very fields via jint32) WRAPS finite
```

### P-ADJ2 (ADJ-2, NEW) — CamtrackDoc.java stale js_toint32 cite
FILE: `app/src/main/java/xyz/zedler/patrick/doodle/util/CamtrackDoc.java`

OLD:
```java
   * ECMA-262 ToInt32 (the engine's js_toint32, cpp/sh1_json.c:288) — wrap
```
NEW:
```java
   * ECMA-262 ToInt32 (the engine's js_toint32, cpp/sh1_json.c:443-452) — wrap
```

### P-ADJ3a (ADJ-3) — CamtrackDocTest.java stale rationale (F6 twin; assertions untouched)
FILE: `app/src/test/java/xyz/zedler/patrick/doodle/util/CamtrackDocTest.java`

OLD:
```java
    // v9.8 fix: |v| >= 1e21 must serialize in the ECMAScript exponential
    // form ("1e+308") — the previous plain-decimal expansion of 1e308
    // emitted a 309-digit literal that the ENGINE's 64-byte JSON number
    // scanner cannot tokenise (the WHOLE camdat failed to load).
```
NEW:
```java
    // v9.8 fix: |v| >= 1e21 must serialize in the ECMAScript exponential
    // form ("1e+308") — the ECMAScript shape is the reference editor's
    // export format, and a 309-digit plain literal was also hostile to
    // the engine's pre-W120 63-char token buffer (the current scanner,
    // sh1_json.c:283-306, grows unbounded and scans such a literal whole).
```

### P-ADJ3b (ADJ-3, second hunk) — the "63-char token budget" phrasing on the assertion
FILE: `app/src/test/java/xyz/zedler/patrick/doodle/util/CamtrackDocTest.java`

OLD:
```java
    // NO number literal may exceed the engine's 63-char token budget
```
NEW:
```java
    // NO number literal exceeds 63 chars (the engine's pre-W120 token
    // budget — a conservative invariant; the current scanner is unbounded)
```
(The `Assert.assertTrue(... token.length() <= 63)` assertion itself is untouched and remains a valid sufficient-condition pin of the exponential form.)

---

## 5) RUNTIME VERIFICATION EVIDENCE (harness: `/tmp/w215_ver2/harness/RunVerify.java`)

Method: the source-file launcher (`java RunVerify.java`, Java 21) with the VERBATIM repo text of `CamtrackJson` appended (package stripped; the current `writeString` copied in verbatim via sed-extract), plus the two candidate patch bodies. All checks PASSED:

- **F4**: full divergence table (§2). Proposed body == C `jd2i` law on all 17 probes (NaN, ±inf, ±1e999, every int32 boundary, in-range truncations).
- **F8**: 21-case writeString battery vs Node v24 `JSON.stringify` — patched==node on ALL cases; current==node on every case except the 9 lone-surrogate cases (exactly the F8 divergence); the patched form emits `\ud800`/`\udc00` for lone units, raw for valid pairs (incl. `U+DBFF U+DFFF`), correct on the tricky pairing cases (pair-then-lone, lone-then-pair, reversed pair, mixed).
- **F8 corruption proof**: current writer's lone surrogate through a UTF-8 encode/decode round-trip = `"?"` (bytes `[0x3F]`); patched writer survives (`"\ud800"`).
- **Parse parity**: `CamtrackJson.parse("\"\\ud800\"")` keeps the lone surrogate raw (JSON.parse/engine parity), and `write(parse(...))` is a fixed point under the patched writer.
- **formatNumber**: all 10 test-pinned shapes from `CamtrackDocTest.jsNumberFormatting` reproduced green; `formatNumber(1e-7)` = `0.0000001` vs `JSON.stringify(1e-7)` = `1e-7` (F7 divergence); `formatNumber(1e308)` = `1e+308` (6 chars).
- **End-to-end**: `CamtrackJson.write(CamtrackJson.parse(shipped camdat_v13.json))` is BYTE-IDENTICAL to the shipped file (modulo the trailing newline), and the patched writer produces byte-identical output over the whole document AND over every string inside it — the F8 patch provably changes nothing for real camdats.
- **Test impact (desk-check, JUnit not runnable here)**: only `CamtrackDocTest.java` references `CamtrackJson` (verified by rg over `app/src`). No test input contains a lone surrogate (the shipped resource's only non-ASCII is BMP em-dashes/typographic quotes on line 12; every other literal is ASCII). `jint` has zero test callers. Comment-only patches (P1-P3, P5-P7, P-ADJ1/2/3) cannot affect assertions. P4/P8 change behavior only on inputs no test exercises, and P8 is proven byte-identical on the byte-compat test's actual input.
- **Exact-text patch verification (final gate)**: all 12 patches were applied verbatim by script to a scratch copy of the live files (each OLD block first verified as a unique substring of its target — all 12 OLD-OK), and the fully patched `CamtrackJson` was compiled and run: 13 direct-call `jint` checks against the C `jd2i` law (all pass: NaN/±inf/±1e999/2^31/1e10/-2^31-1 → MIN_VALUE; in-range truncations exact; wrong-type/absent → def) plus the full 21-case battery with the patched file's OWN writer (== Node `JSON.stringify` on every case) plus the end-to-end shipped-camdat byte-identity — **ALL CHECKS PASSED**. Scratch tree: `/tmp/w215_ver2/patchtest/`.

## 6) AUDIT-REPORT INACCURACIES FOUND DURING VERIFICATION (none verdict-flipping)

1. `858ee7c` date: the audit says 2026-12-29; git author/commit dates are 2026-12-27.
2. "495-line PoC state" of `sh1_json.c` at the W197 carry: actual 494 lines (`wc -l`), both at `858ee7c` and at HEAD.
3. F6's quote of `sh1_json.c:299` renders the realloc as `(JValue **)realloc(...)`; the actual text is `(char *)realloc(buf == small ? NULL : buf, cap)` — transcription slip; the quoted law (heap fallback grows) is real.
4. VERIFIED-CLEAN's "writeString escape set … matches QuoteJSONString": there is no `QuoteJSONString` in `camtrack.html` (rg = 0 hits); the export uses native `JSON.stringify` (and `QuoteJSONString` is the ECMA-262 spec's abstract operation that `JSON.stringify` implements). Substance correct; read as a spec reference it actually STRENGTHENS F8.
5. F4's mitigation wording "CamtrackDoc reads int fields via its own `strictClamp`": no method named `strictClamp` exists; the real mechanism is `clampInt(double,…)` → `jsToInt32` (CamtrackDoc.java:1510-1536). Substance correct (CamtrackDoc does not use `CamtrackJson.jint`).
6. F4's parenthetical "(Sh1Camdat.java:378-395 …)" — `jsToInt32` there spans :384-401.
7. The audit cites the test-file stale rationale at "CamtrackDocTest.java:626-630"; the comment actually spans :624-628 (with the related :638 line). Same content.
8. F6's suggested replacement text said such a literal "parses to inf" — a 309-digit literal (1e308) is finite; P6's text corrects this before shipping.

## 7) OBSERVATIONS (ledger-only; no patches proposed)

- **Reverse-direction stale cites (C → Java)**, out of this audit's scope and NOT patchable wallpaper-side (the C files are byte-parity twins of the PoC; fixes must go PoC-first and be twin-carried per the repo's own W197 discipline): `sh1_json.c:108` cites `CamtrackJson.java:280-281` for the raw-control reject (now at :388-389); `sh1_json.c:315` cites `CamtrackJson.java:288-346` for the number grammar (now :396-458); `sh1_json.c:338` cites `CamtrackJson.java:79-84` for trailing content (still essentially correct — the block is :79-84).
- **lively twin (item 5)**: `github.com/sh-clock/lively` branch `core-separation` EXISTS but is the Windows C#/WinUI lively twin — root tree: `.github, assets, bundle/wallpapers/sh1-wallpaper, docs/audits, resources, schemas, scripts, src (Lively.* C# projects incl. Lively.Player.Sh1), tools` + `SH1_PORT.md`/`WORKLOG.md`; ZERO `.java` files anywhere. `app/src/main/java/xyz/zedler/patrick/doodle/util/CamtrackJson.java` does NOT exist there (404 on the raw path; also 404 for `CamtrackDoc.java`, `Sh1Camdat.java`, `app/build.gradle`, and the whole `app/src/main/cpp` tree). Verified via raw.githubusercontent.com probes (the GitHub REST API was rate-limited from this IP and no token is in the env; the HTML tree listing + raw probes are direct evidence). **Conclusion: the wallpaper repo is the only home of these Java files — no lively-side PR is needed for any patch in this report.**
- Depth-64 parity re-verified by desk-check: Java `value()` entry check `depth > 64` with `depth++` at container open ≡ `sh1_json.c:204` `p->depth > 64` at `jparse_value` entry with `p->depth++` at container open — both accept 65 nested containers, reject the 66th, empty-container early-returns restore depth on both.
- `"JSON parse error"` (CamtrackJson.java:568) matches `sh1_camdat.c:599` `LOG_ERR("camdat %s: JSON parse error\n", path)` — verified.
- Duplicate-key parity spot-checks verified: `jsonDuplicateKey` at `camtrack.html:8873-8925`, V45 marker :8858, `importCamdatText` scan-before-parse :8926-8937, and the Java twin's refusal at `CamtrackDoc.java:492-500`.

## 8) REPO STATE

Both repos were touched only by read operations; no commits, branches, or pushes were made. Final `git status --porcelain` (both repos): EMPTY (pristine).
