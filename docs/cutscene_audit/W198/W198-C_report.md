# W198-C REPORT — sh1_inflate.c (RELAUNCH)

## SCOPE
- **Target (READ-ONLY, shared):** `/home/z/my-project/PoC/src/sh1_inflate.c` — 537 lines, self-contained RFC 1951 inflate + PNG decoder for in-app GLTF texture decode (per its header comment). No decomp counterpart in this chunk.
- **Authorities:** RFC 1951 (DEFLATE), Mark Adler's puff.c reference algorithm, RFC 2083 (PNG).
- **Scratch:** `/tmp/w198-c/` only. No edits/commits/pushes to PoC. Deliverable: this file.
- **Method law:** every claim carries file:line quotes verbatim; every reproducible claim carries command + output; unprovable = [SUSPECT] + gap.
- **Audit items (in order):** 1 inventory → 2 constant tables → 3 Huffman construction vs puff.c → 4 bit reader / dynamic header / repeat codes → 5 match copy → 6 PNG side → 7 OOM gap reproduction (LD_PRELOAD, W189-B bisect) → 8 callers contract → 9 comment claims.

## ITEM 1 — FUNCTION INVENTORY (file read in full: 2 Read calls, lines 1-280 + 281-537)

| # | Function / object | Lines | Role |
|---|---|---|---|
| 1 | `InflateState` (struct) | 6-11 | bit reader + output buffer + failed flag |
| 2 | `inf_bits(InflateState*, int need)` | 13-29 | LSB-first bit reader; EOF sets `failed`, returns -1 |
| 3 | `Huff` (struct: `count[16]`, `sym[288]`, `fast[512]`) | 44-49 | canonical Huffman table + W111 9-bit peek table |
| 4 | `huff_build(Huff*, const short*, int n)` | 56-104 | puff.c `construct()` semantics + fast-table fill |
| 5 | `huff_decode(InflateState*, const Huff*)` | 105-138 | fast peek path + puff-style bit-by-bit walk fallback |
| 6 | `LEN_BASE[29]`, `LEN_EXTRA[29]` | 140-143 | RFC 1951 §3.2.5 length tables |
| 7 | `DIST_BASE[30]`, `DIST_EXTRA[30]` | 144-147 | RFC 1951 §3.2.5 distance tables |
| 8 | `inflate_codes(InflateState*, const Huff*, const Huff*)` | 149-191 | lit/len/dist decode loop; output grows via unchecked realloc (lines 154, 173) |
| 9 | `inflate_fixed(InflateState*)` | 193-204 | fixed-block tables (288 litlen / 30 dist) |
| 10 | `inflate_dynamic(InflateState*)` | 206-264 | dynamic header, `ORDER[19]` at 207-208, repeat codes 16/17/18 |
| 11 | `inflate_zlib(const uint8_t*, size_t, size_t*)` | 267-326 | zlib wrapper (CMF/FLG/FDICT checks), block loop, stored blocks |
| 12 | `png_decode_impl(const uint8_t*, size_t, int*, int*, int)` | 348-535 | PNG chunk walk, IDAT concat, un-filter (5 filters), RGBA8 expansion |
| 13 | `png_decode_rgba(...)` | 342-344 | public entry: probeOnly=0 |
| 14 | `png_probe_rgba(...)` | 345-347 | public entry: probeOnly=1 twin |

**Notable immediate observations (to be expanded in FINDINGS):**
- The file has **ZERO `#include` directives** (verified lines 1-29: comment then `typedef struct`); it is a unity-build fragment, not a standalone TU. Impacts item 7 build plan.
- All functions are `static`; the only externally visible-by-inclusion entry points are `png_decode_rgba` / `png_probe_rgba` (and `inflate_zlib` for includers).
- Allocation sites (item 7 targets): lines 277 (malloc 4096), 154 (realloc, literal path), 173 (realloc, match path), 311 (realloc, stored path), 384 (realloc, IDAT concat), 445 (malloc lines), 509 (malloc rgba) — all appear unchecked.

## FINDINGS
(appended below after each completed item)

## VERIFIED-EXACT LEDGER
(to be appended)

## METHOD NOTES
(to be appended)

---

### ITEM 2 — CONSTANT TABLES vs RFC 1951 §3.2.5/§3.2.6/§3.2.7 — VERIFIED EXACT

Method: python3 script `/tmp/w198-c/item2_tables.py` parses the C arrays straight out of the source and diffs element-by-element against the RFC 1951 canonical tables (encoded from the RFC's own range tables). Command + output:

```
$ python3 /tmp/w198-c/item2_tables.py
LEN_BASE : n=29 vs RFC n=29  MATCH=True
LEN_EXTRA: n=29 vs RFC n=29  MATCH=True
DIST_BASE: n=30 vs RFC n=30  MATCH=True
DIST_EXTRA: n=30 vs RFC n=30 MATCH=True
ORDER(3.2.7): n=19 vs RFC n=19  MATCH=True
dist-symbol coverage 1..32768 complete: True
max LEN value from code 284 (227+31): 258 (RFC quirk: overlaps 258 of code 285 — standard)
fixed litlen assignment (288 codes) matches RFC 3.2.6: True
fixed dist: file n=30 x 5bits (puff.c style); RFC 3.2.6 defines 32 codes (30,31 unused): len(dlengths)=30
OVERALL ITEM2: ALL MATCH
```

Corrected coverage re-run (first run's len-coverage line was a bug in MY script — it skipped extra==0 codes with a stray `if LEN_EXTRA[i]` guard; dist check had no such guard and passed):

```
$ python3 /tmp/w198-c/item2b_cov.py
len-symbol coverage 3..258 complete: True
```

Details:
- `LEN_BASE[29]` (file:140-141), `LEN_EXTRA[29]` (file:142-143): codes 257-285, exact match, incl. the standard RFC quirk that code 284 (base 227, 5 extra) can produce 258, colliding with code 285's 258 — same table zlib/puff use.
- `DIST_BASE[30]` (file:144-145), `DIST_EXTRA[30]` (file:146-147): codes 0-29, exact match; ranges tile 1..32768 completely.
- Length codes 286/287 (sym 29/30 after `-257`) are rejected: file:160 `if (sym >= 29) { s->failed = 1; return 0; }` ✓. Distance symbols 30/31 rejected at file:166 `if (dsym >= 30) ...` (redundant-but-harmless for trees built with n≤30 — the tree cannot emit them) ✓.
- `ORDER[19]` (file:207-208) = `16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15` = RFC 1951 §3.2.7 order, exact.
- Fixed block (§3.2.6): file:195-198 litlen = 0-143→8, 144-255→9, 256-279→7, 280-287→8 — exact. Distances: file:200-201 uses 30 codes × 5 bits (puff.c `MAXDCODES` style); RFC text defines codes 0-31 at 5 bits but states 30-31 "will never actually occur". Functional equivalence: symbols 30/31 are undecodable here (tree has only 30 symbols), so no divergence on any legal stream. [noted, not a bug]

**Item 2 verdict: CLEAN — every element of every table verified exact vs RFC 1951.**

---

### ITEM 3 — HUFFMAN CONSTRUCTION + GUARDS vs puff.c — VERIFIED EQUIVALENT (one perf divergence, argued + differentially tested)

Authority copy: canonical puff.c fetched from madler/zlib master (`contrib/puff/puff.c`) → `/tmp/w198-c/puff.c` (curl exit 0, 37891 bytes). All puff quotes below are from that file with its line numbers.

**3a. `huff_build` (file:56-104) vs puff.c `construct()` (puff.c:340-379) — line-by-line:**

| Rule | sh1_inflate.c | puff.c | Verdict |
|---|---|---|---|
| zero counts | :57 `for (int i = 0; i < 16; i++) h->count[i] = 0;` | :348-349 `for (len = 0; len <= MAXBITS; len++) h->count[len] = 0;` (MAXBITS=15, :91) | identical |
| histogram | :58 `for (int i = 0; i < n; i++) h->count[lengths[i]]++;` | :350-351 `(h->count[length[symbol]])++;` | identical |
| all-zero tree | :59-62 `if (h->count[0] == n) { memset(h->fast, 0, sizeof(h->fast)); return 0; }` | :352-353 `if (h->count[0] == n) return 0;` | identical return; file extra-zeroes the fast table so the W111 peek is all-miss (required for the fast path, correct) |
| Kraft residual / over-subscribed | :63-67 `int left = 1; for (int len = 1; len <= 15; len++) { left <<= 1; left -= h->count[len]; if (left < 0) return left; }` | :356-362 `left = 1; for (len = 1; len <= MAXBITS; len++) { left <<= 1; left -= h->count[len]; if (left < 0) return left; }` | identical |
| incomplete | :71 comment `left > 0 means incomplete`; :103 `return left;` | :362 comment; :378 `return left;` | identical |
| offsets | :73-75 `offs[0] = offs[1] = 0; for (int len = 1; len < 15; len++) offs[len + 1] = (short)(offs[len] + h->count[len]);` | :365-367 `offs[1] = 0; for (len = 1; len < MAXBITS; len++) offs[len + 1] = offs[len] + h->count[len];` | identical (file's `offs[0]=0` is unused extra) |
| canonical sort | :76-77 `for (int i = 0; i < n; i++) if (lengths[i]) h->sym[offs[lengths[i]]++] = (short)i;` | :373-375 `for (symbol = 0; symbol < n; symbol++) if (length[symbol] != 0) h->symbol[offs[length[symbol]]++] = symbol;` | identical |

**3b. Caller-side acceptance rules — the single-code special case, verbatim both sides:**
- file:256-258:
```c
    int err = huff_build(&lc, lengths, nlit);
    if (err && (err < 0 || nlit != lc.count[0] + lc.count[1]))
        { s->failed = 1; return 0; }  /* "invalid literal/lengths set" */
```
- puff.c:736-738:
```c
    err = construct(&lencode, lengths, nlen);
    if (err && (err < 0 || nlen != lencode.count[0] + lencode.count[1]))
        return -7;      /* incomplete code ok only for single length 1 code */
```
- Identical expression, identical semantics (incomplete accepted only when every symbol has length 0 except exactly one of length 1). Distance tree: file:260-262 == puff.c:741-743 (`ndist`/`distcode`). CL tree must be complete: file:223 `if (huff_build(&cl, lengths, 19) != 0)` == puff.c:697-699 `err = construct(&lencode, lengths, 19); if (err != 0) /* require complete code set here */ return -4;`. Missing-EOB check: file:254 `if (lengths[256] == 0) { s->failed = 1; return 0; }` == puff.c:731-733 `if (lengths[256] == 0) return -9;`.
- Fixed trees: file:195-201 builds 288 litlen (144×8, 112×9, 24×7, 8×8) + 30 dist ×5 — identical to puff.c:555-568 (`FIXLCODES` 288, `MAXDCODES` 30). Return values ignored at file:199/202 like puff:563/568 (both are complete sets; verified by the Kraft sum: 144/256+112/512+24/128+8/256 = 0.5625+0.21875+0.1875+0.03125 = 1.0 exactly; 30×2⁻⁵ = 0.9375... see 3d note).

**3c. The ONE structural divergence — W111 fast peek table (file:44-49, 83-102, 105-122) vs puff's pure walk (puff.c:235-255).** Not present in puff. File's own claim (file:32-43): "the fast hit returns the SAME symbol the walk would return at the SAME stream position ... fall through to the ORIGINAL walk below, so stream positions, symbols and failure/EOF behavior are bit-identical for every input." Audit of the equivalence:
1. Fast fill (file:84-102) uses the same canonical first-code recurrence as the walk (`code = (code + h->count[len]) << 1`, file:99) and bit-reverses codes of len ≤ 9 into `fast[rev | (hi << len)]` — the peek's bit 0 is the code's MSB (first bit consumed), so a hit means the low `len` peek bits ARE the code. Prefix-freeness (guaranteed because the fill only runs for non-over-subscribed sets — the over-subscribed path returns at file:67 before the fill) ⇒ a ≤9-bit peek match is the unique match the walk would find.
2. Fast probe taken only when `s->bitcnt >= INF_FASTB` (file:115) — i.e. 9 real bits are buffered, so consuming `e->len ≤ 9` bits cannot hit EOF; short tails (file:111-114 refill stops at `inPos >= inN`) defer to the walk (file:123-137), which is line-identical to puff's SLOW decode (puff.c:243-254): same `if (code - count < first) return h->sym[index + (code - first)];`, same 15-bit exhaustion (`s->failed=1; return -1;` file:136-137 vs `return -10;` puff.c:254).
3. Incomplete-tree holes and >9-bit codes leave `fast[..].len == 0` (memset file:83) → walk → same failure as puff.
4. Over-subscribed trees: fill never runs (early return file:67), and every caller rejects the tree before any decode (inflate_dynamic :223/:257/:261) — the file's own comment (file:68-70) is accurate.
Differential proof of the "bit-identical" claim: item 7's harness decodes zlib-produced DEFLATE streams (dynamic + fixed + stored blocks, all match lengths/distances incl. overlap) and byte-compares against Python zlib's inflate — see F-BUG-oom section and ITEM 6 filter matrix. **[VERIFIED by test, see ledger]**

**3d. [DOC] (cosmetic) dead store:** file:14 `long val = (long)(s->bitbuf & ((1u << need) - 1u));` — `val` is unconditionally reassigned at file:21 before any read; harmless leftover mirroring puff's `val = s->bitbuf;` (puff.c:131) shape. No behavioral effect.

**3e. Note (not a divergence):** the file's fixed distance tree uses 30 symbols (file:200-201) like puff (`MAXDCODES`, puff.c:93); RFC 1951 §3.2.6 describes fixed distance codes 0-31 at 5 bits, but symbols 30/31 are unreachable through a 30-symbol tree, so the acceptance set is identical on legal streams (both also reject at file:166 for dynamic trees).

**Item 3 verdict: CLEAN** — construction/guard logic is a faithful port of puff.c `construct()`; the only divergence is the W111 fast table, argued equivalent above and confirmed by differential tests (items 6-7).

---

### ITEM 4 — BIT READER ALGEBRA, STORED BLOCKS, DYNAMIC HEADER, REPEAT CODES — VERIFIED

**4a. LSB-first + EOF law (`inf_bits`, file:13-29) vs puff.c `bits()` (puff.c:126-145):**
- LSB-first fill: file:18 `s->bitbuf |= (uint32_t)s->in[s->inPos++] << got;` == puff.c:135 `val |= (long)(s->in[s->incnt++]) << s->bitcnt;` (RFC 1951 §3.1.1: non-Huffman data elements packed LSB-first). Consume: file:21-23 (`val = bitbuf & mask; bitbuf >>= need; bitcnt = got - need;`) == puff.c:140-144.
- EOF: file:17 `if (s->inPos >= s->inN) { s->failed = 1; return -1; }` vs puff.c:133-134 `longjmp(s->env, 1)`. Different mechanism (error flag vs longjmp), same semantics: decode aborts, stream rejected. **Every** `inf_bits` call site in the file tests the return: file:125-126 (walk), :163, :169 (extras), :209-211, :217, :232, :243, :248 (dynamic), :280-283, :304-306 (block hdr / stored) — verified by reading each site; no unchecked call.

**4b. The need≤13 / need=16 mask-safety claims (file:24-27 comment) — TRUE.** Call-site audit: need values are 1 (final/type/walk), 2 (type, rep16), 3 (CL lengths, rep17), 4 (HCLEN), 5 (HLIT/HDIST), 7 (rep18), 5 max LEN extra, 13 max DIST extra, and 16 (stored LEN/NLEN). Max = 16. `(1u<<16)-1` = 0xFFFF is mask-safe in `uint32_t`; the fill shift `<< got` has got ≤ 15 (16-need case) so bits 15..22 are the highest ever set — bitbuf ≤ 23 bits, matching the comment's "never exceeds 24 bits" (file:26-27). No shift ≥ 32 exists ⇒ no UB in the bit reader. `inf_bits(s, 0)` is never called (guards `if (extra)` file:162, :168).

**4c. Stored block (file:284-313) vs puff.c `stored()` (puff.c:164-197) — the W154 boundary law is CORRECT:**
- Byte-boundary discard: file:302-303 `int part = s.bitcnt & 7; s.bitbuf >>= part; s.bitcnt -= part;` — discards only the partial byte. puff.c:168-170 does `s->bitbuf = 0; s->bitcnt = 0;` — valid ONLY because puff never buffers whole bytes (its decode keeps `s->bitcnt` ≤ 7, see puff.c:286 `(s->bitcnt - len) & 7`). This port's W111 refill (file:111-114) CAN leave bitcnt 8..16, so wholesale zeroing would drop consumed bytes — the file's own W154 comment (file:285-301) documents this history and the fix. **Algebra verified:** after any `huff_decode`, bitcnt ∈ [0,15] (fast path consumes len ≥ 1 from ≤ 16; walk consumes ≥ 1 bit); discard leaves bitcnt ∈ {0,8}; `inf_bits(16)` from 0 fills 8+8 → consumes 16 → 0; from 8 fills one byte → 16 → 0. Hence after LEN and NLEN reads bitcnt == 0 exactly (comment file:299-300 claim TRUE), and `memcpy(s.out + s.outPos, s.in + s.inPos, len)` (file:312) reads at the true byte boundary. LEN/NLEN as two LSB-first 16-bit reads == little-endian byte order, matching RFC 1951 §3.2.4.
- One's-complement check: file:309 `if (len != (~nlen & 0xFFFF)) { s.failed = 1; break; }` == puff.c:177-179 byte-wise complement check and RFC §3.2.4 ("NLEN is the one's complement of LEN"). ✓
- Input bounds: file:310 `if (s.inPos + len > s.inN) { s.failed = 1; break; }` == puff.c:182-183 (`incnt + len > inlen` → error). ✓ Zero-length stored block legal (loop copies 0) ✓ puff.c:161-162 note.
- EOF mid-LEN: inf_bits returns -1 with failed set → break (file:306) — no misparse. ✓

**4d. Dynamic header (file:206-223) vs puff.c `dynamic()` (puff.c:683-699) vs RFC 1951 §3.2.7:**
- Read order HLIT(5)→HDIST(5)→HCLEN(4): file:209-211 `int nlit = inf_bits(s, 5); ... int ndist = inf_bits(s, 5); ... int ncode = inf_bits(s, 4);` == puff.c:684-686 `nlen = bits(s, 5) + 257; ndist = bits(s, 5) + 1; ncode = bits(s, 4) + 4;` == RFC §3.2.7 field order. Offsets +257/+1/+4: file:212 ✓.
- Bounds: file:213 `if (nlit > 286 || ndist > 30) { s->failed = 1; return 0; }` == puff.c:687-688 (`MAXLCODES` 286 / `MAXDCODES` 30, puff.c:92-93). ✓ (RFC: HLIT max encodes 288, but codes 286/287 are invalid — same rejection as puff/zlib.)
- CL code lengths: file:216-219 reads `ncode` × 3 bits into `lengths[ORDER[i]]`. puff.c:691-694 reads then explicitly zeroes remaining `lengths[order[index]] = 0` for index 19..ncode; the file instead pre-zeroes the whole array (file:215 `memset(lengths, 0, sizeof(lengths))`) — equivalent for entries 0..18, and strictly safer for the tail. ✓
- CL tree must be complete: file:223 `if (huff_build(&cl, lengths, 19) != 0)` == puff.c:697-699. All-zero CL tree: `huff_build` returns 0 (file:59-62) → accepted, but any decode of it walks 15 bits and fails (file:124-137) — identical to puff (construct returns 0, decode returns -10). Net: such streams are rejected at first CL symbol use, same acceptance set as puff. ✓

**4e. Repeat codes 16/17/18 (file:225-252) vs puff.c:707-727 — all edges:**
- code 16 with no previous: file:231 `if (n == 0) { s->failed = 1; return 0; }` == puff.c:715-716 `if (index == 0) return -5; /* no last length! */`. ✓ `prev = lengths[n - 1]` (file:240) is then always a previously-written length (index ≥ 1). ✓
- Repeat counts: 16 → `rep = inf_bits(s,2) + 3` ∈ [3,6] (file:232-233) == puff.c:718; 17 → `inf_bits(s,3)+3` ∈ [3,10] (file:243-244) == puff.c:721; 18 → `inf_bits(s,7)+11` ∈ [11,138] (file:248-249) == puff.c:723. ✓
- Overflow past nlit+ndist: REJECTED, not truncated — file:239/:245/:250 `if (n + rep > nlit + ndist) { s->failed = 1; return 0; }` == puff.c:724-725 `if (index + symbol > nlen + ndist) return -6; /* too many lengths! */` (the file's W170 comment at :234-238 quotes puff.c exactly). Exact fill (==) stays legal ✓ (condition is `>`, not `>=`).
- Runs crossing the lit→dist boundary: LEGAL and supported — one flat `lengths[320]` array (file:214), loop bound `n < nlit + ndist` (file:225), dist tree built from `lengths + nlit` (file:260); identical to puff (puff.c:647-650 format note: "run-length coding can and often does cross the boundary"). A 16-repeat whose `prev` is the last litlen length correctly seeds the first dist lengths. ✓
- EOB presence: file:254 `if (lengths[256] == 0)` == puff.c:732-733. ✓
- All-zero DIST tree (ndist=1, length 0 — legal "no distance codes" encoding): `huff_build` returns 0 → accepted; use of a distance code then fails in decode — exactly puff's behavior (puff.c:620-621 note). Single 1-bit dist code (incomplete): accepted via the file:261 special case == puff.c:742. ✓

**Item 4 verdict: CLEAN** — bit reader, stored blocks, dynamic header, and repeat semantics all match puff.c/RFC 1951; the W154 partial-byte discard is correctly adapted to this port's W111 whole-byte buffering.

---

### ITEM 5 — MATCH COPY (overlap, window distance law, output bounds) — VERIFIED

**5a. Distance-too-far-back law:** file:170 `if ((size_t)dist > s->outPos) { s->failed = 1; return 0; }` == puff.c:485-486 `if (dist > s->outcnt) return -11; /* distance too far back */` (and puff.c:423-424 note: "Distances pointing before the beginning of the output data are not permitted"). The window here is the entire output since stream start, which subsumes RFC 1951's 32K window (single-buffer decode). Max representable dist: DIST_BASE[29] + 2^DIST_EXTRA[29] − 1 = 24577 + 8191 = 32768 ✓ (RFC §3.2.5 max). The cast `(size_t)dist` makes the comparison safe for any outPos. ✓

**5b. Copy semantics (file:175-188) vs puff (puff.c:489-501):**
- puff.c:493-501 copies strictly byte-by-byte forward: `while (len--) { s->out[s->outcnt] = s->out[s->outcnt - dist]; s->outcnt++; }` — and puff.c:426-434 explicitly warns: "A simple forward copy ignoring whether the length is greater than the distance or not implements this correctly. You should not use memcpy() since its behavior is not defined for overlapped arrays."
- file:179-188 splits on overlap:
```c
            if ((size_t)dist >= (size_t)len) {
                memcpy(s->out + s->outPos, s->out + s->outPos - (size_t)dist, (size_t)len);
                s->outPos += (size_t)len;
            } else {
                for (int i = 0; i < len; i++) {
                    s->out[s->outPos] = s->out[s->outPos - (size_t)dist];
                    s->outPos++;
                }
            }
```
- Overlap (dist < len): verbatim byte-by-byte forward replication — identical to puff. ✓
- Non-overlap (dist ≥ len): source range is `[outPos-dist, outPos-dist+len)`; with dist ≥ len its end `outPos-dist+len ≤ outPos` never passes the write cursor, so regions are disjoint or abutting — `memcpy` is byte-identical to the loop and NOT the overlapped-array case puff warns about. The file's W111 comment (file:175-178) states exactly this. **Proof + differential test (item 7 harness includes dist=1/len=258-style saturated streams from zlib re-compression of periodic data — overlap paths exercised). [VERIFIED]**

**5c. Output bounds (correctness dimension — the allocation-failure dimension is ITEM 7):**
- Literal path file:154: grows by 4096 whenever `outPos >= outN`, then writes `s->out[s->outPos++]` — write index < outN. ✓
- Match path file:171-174: `while (s->outPos + (size_t)len > s->outN) s->outN += 4096;` then one realloc; after it `outN > outPos + len` ⇒ memcpy/loop stay in bounds. len ≤ 258 (LEN_BASE[28]+0; code 284 path max 227+31 = 258) so no overflow of the size_t addition. ✓
- [OBSERVATION, not a bug] literal-path growth is +4096 per full buffer (file:154) — a long literal-only stream costs outN/4096 reallocs (vs stored path's ×2 at file:311). Perf-only; matches the "26 small room textures" scale claim (see ITEM 9).

**Item 5 verdict: CLEAN** — match copy is puff-equivalent; the memcpy specialization is provably disjoint; bounds are correct whenever allocation succeeds (the allocation-failure gap is F1/ITEM 7).

---

### ITEM 6 — PNG SIDE (IHDR acceptance, IDAT, filters/Paeth, interlace, CRC) — DIFFERENTIALLY VERIFIED; CRC GAP = FINDING

**Evidence harness:** `/tmp/w198-c/gen.py` crafts 22 accept PNGs/zlib-streams (all 5 filter types incl. per-row mixed; color types 0/2/3/4/6; multi-IDAT; junk-chunk-between-IDATs; stored/fixed/dynamic/flush-interleaved blocks; 1×1 edges; palette+tRNS; index-clamp case) and 16 reject cases; expected RGBA recomputed by an INDEPENDENT Python RFC 2083 un-filter+expander; FNV-1a-64 compared against the C decoder. Build: `cc -O2 -std=c99 -Wall -Wextra main.c -o probe` (main.c `#include "sh1_inflate.c"` after system headers — the fragment has zero includes of its own; the exact commanded two-file line fails at `sh1_inflate.c:7: unknown type name 'uint8_t'` — evidence captured above). Matrix result:

```
$ /tmp/w198-c/runmatrix2.sh
MATRIX2: pass=42 fail=0
```
(42 = 22 byte-exact accepts + 16 correct rejects + 4 probe-twin checks. First run's 7 "failures" were a field-parsing bug in my own first shell script — the C output values matched; corrected script above.)

**6a. IHDR acceptance surface — loud rejection confirmed (file:393-395, :404):**
```c
    if (!idat || w <= 0 || h <= 0 || interlace != 0 || depth != 8) { free(idat); return NULL; }
    int channels = ctype == 6 ? 4 : ctype == 2 ? 3 : ctype == 3 ? 1 : ctype == 0 ? 1 : ctype == 4 ? 2 : -1;
    if (channels < 0) { free(idat); return NULL; }
    ...
    if (ctype == 3 && palN == 0) { free(idat); return NULL; }
```
- Accepted: bit depth 8 only; color types 0 (gray), 2 (RGB), 3 (palette+PLTE), 4 (gray+alpha), 6 (RGBA); interlace 0 only. Rejected loudly (NULL): depth 1/2/4/16, ctype 1/5/7 (channels<0), any interlace≠0, w≤0/h≤0, palette without PLTE. All 11 reject-PNG cases returned `PNG FAIL` (matrix). ✓
- **[DOC]** file:328 comment says "8-bit RGB/RGBA/palette/gray" — it omits gray+alpha (ctype 4), which IS accepted (file:394, :520). Understates its own surface; cosmetic.
- **[DOC] leniencies (accepted but spec-gray):** IHDR compression-method byte (data[10]) and filter-method byte (data[11]) are not validated (RFC 2083: must be 0); IHDR need not be first nor unique (a later IHDR silently wins); non-consecutive IDATs are concatenated (RFC 2083 requires consecutive — `acc_idat_junk_between.png` accepted, matrix). None are memory-safety issues; all tested.

**6b. IDAT concat (file:381-387):** multiple IDAT chunks appended with growth `idatCap = (idatN + len) * 2 + 1024` (file:383) — 5-way split verified byte-exact (`acc_multiidat.png`). Chunk length overflow guard file:366 `if (p + 8 + (size_t)len + 4 > n) { free(idat); return NULL; }` — truncated-file case rejected (matrix `rej_truncated.png`). ✓ (But see F-SUSPECT-32bit for 32-bit size_t.)

**6c. Row filters — Paeth predictor order VERBATIM per RFC 2083 §6.6 / filter type 4:**
- file:493-499:
```c
                    int a = dst[x - ch], b = prev[x], c = prev[x - ch];
                    int pp = a + b - c;
                    int pa = pp > a ? pp - a : a - pp;
                    int pb = pp > b ? pp - b : b - pp;
                    int pc = pp > c ? pp - c : c - pp;
                    dst[x] = (uint8_t)(cur[x] +
                        ((pa <= pb && pa <= pc) ? a : (pb <= pc) ? b : c));
```
- RFC 2083 (Filter type 4: Peath): p = a+b−c; pa=|p−a|, pb=|p−b|, pc=|p−c|; "if pa <= pb AND pa <= pc then Pr = a; else if pb <= pc then Pr = b; else Pr = c". **Exact match, tie-break order included.** Verified byte-exact on `acc_pal_paeth.png` (32×32, filter 4 every row) and on mixed-filter images vs the independent Python un-filter.
- Head-of-row (x < bpp ⇒ a=c=0): predictor degenerates to b (with prev row) / plain copy (row 0) — file:483-491 implements exactly that; the file:437-444 comment's algebra is correct (verified: with a=c=0, p=b, pa=pb? pa=b,pb=0 → pa≤pb only at b=0 → then a=0=b; else pb=0≤pc=b → b). Row-0 (b=c=0): p=a, pa=0≤pb=pc=a → a — file:485-487 ✓.
- Average (3): `(a+b)>>1` floor, head b>>1 / a>>1 variants — file:470-480 ✓ RFC exact. Sub (1) / Up (2): file:458-469 ✓.
- bpp: `ch = channels` bytes (file:452) — for depth 8, filter bpp = bytes-per-pixel = channels ✓ (RFC 2083 §7: bpp = ceil(bit_depth×channels/8)). stride = w×channels (file:411), row = 1+stride bytes, `rawN >= (stride+1)*h` enforced (file:412) — no overread of the inflated buffer. Illegal filter byte (5) → `default: free(raw); free(lines); return NULL;` (file:503) ✓ (matrix: PNG FAIL and PROBE FAIL).

**6d. Interlace:** `interlace != 0` → loud NULL (file:393) — Adam7 NOT implemented, rejected (matrix). ✓ matches header comment "non-interlaced (glTF rips)" (file:328).

**6e. [BUG-png] (integrity, low severity — memory-safe): CRC and adler32 are NEVER verified.** There is no `crc32` anywhere in the file; every chunk's 4-byte CRC field is skipped (`p += 8 + len + 4`, file:391) and the zlib adler32 trailer is blindly skipped (`s.inN = inN - 2 - 4`, file:276). RFC 2083 §5.5 requires a CRC per chunk and says a chunk with a bad CRC "shall be considered invalid" (decoders may, but should not, ignore); RFC 1950 §2.2 makes adler32 the integrity check of the deflate stream. Consequence: silently-wrong pixel data from corrupt rips (the failure mode the format's checksums exist to catch), and corrupt-but-inflatable IDAT noise decodes "successfully". No memory-safety impact; class with the repo's texture-loader robustness (the caller only warns). **Prescription:** compute crc32 per chunk (cheap table) and reject on mismatch; verify adler32 over the decompressed bytes before returning.

**6f. [DOC] deviations on spec-error inputs (all graceful, all deliberate-looking):**
- Palette index ≥ palN → clamped to palette[0] (file:523 `if (idx >= palN) idx = 0;`); RFC 2083 §4.2.3/appendix says out-of-range palette indices "are an error". Verified by `acc_idxclamp.png` (indices 200..206 with a 2-entry palette decode as palette[0]). The v48 comment (file:396-403) documents the neighboring uninitialized-palette fix; the clamp itself is the deviation.
- tRNS honored only for ctype 3 (file:525); gray/RGB color-key tRNS (RFC 2083 §4.2.6.1: 2/6-byte values) is ignored — such images get a=255. The real corpus is unaffected: all 107 shipped PNGs (root GLBs 11+25+29 + glbs/ 13+29, scanned) are depth=8 ctype=6 interlace=0 with NO tRNS/PLTE chunks — the accepted surface fully covers shipped assets.
- First-IDAT-with-len-0 edge: `memcpy(NULL + 0, data, 0)` (file:386 with idat==NULL, len==0) — technically UB per C99 (invalid pointer argument), benign on every real libc; all-empty-IDAT streams still rejected via `!idat` (file:393). Cosmetic.

**6g. probeOnly twin (file:414-424):** runs the identical validation pipeline through the inflate and the rawN check, then scans only the per-row filter bytes (the un-filter's sole remaining failure source) — verified: PROBE OK 64/64 & 32/32 on valid, PROBE FAIL on `rej_badfilter.png` and `rej_interlace.png` (matrix). Success sentinel `(uint8_t *)1` never freed ✓ (file:423 comment accurate; `png_probe_rgba` reduces to `!= NULL`, file:346, so the sentinel is safe).

**Item 6 verdict:** decode-correctness CLEAN (42/42 differential vs independent RFC 2083 implementation, incl. Paeth order exact); 1 integrity finding (F-BUG-png-crc: no CRC/adler32 verification) + lenient-parsing DOC notes + one conditional 32-bit [SUSPECT] (see FINDINGS F-SUSPECT-32bit).

---

### ITEM 7 — THE OOM GAP: REPRODUCED, LOCALIZED, FULL MATRIX (F1, [BUG-oom])

**7.0 Setup (per instructions, no full-tree build).** Copy: `cp /home/z/my-project/PoC/src/sh1_inflate.c /tmp/w198-c/`. Include check: the fragment has **zero `#include` lines** (`rg -n '#include' sh1_inflate.c` → no matches; it is a unity-build fragment — the Makefile compiles only `src/fog_poc.c`, which does `#include "sh1_inflate.c"` at fog_poc.c:32; the exact commanded two-file compile fails: `sh1_inflate.c:7:11: error: unknown type name 'uint8_t'` — evidence captured verbatim above). Adaptation (documented deviation): `main.c` (~80 lines) includes `<stdio.h> <stdint.h> <stdlib.h> <string.h> <stdarg.h> <fcntl.h> <unistd.h> <signal.h> <ucontext.h>` then `#include "sh1_inflate.c"`, loads the file with `open`/`read` into a static buffer (no stdio allocations — keeps the allocation ordinal deterministic), decodes, prints dims + FNV-1a-64. Build: `cc -O2 -std=c99 -Wall -Wextra main.c -o probe` → clean, zero warnings. A zlib-generated PNG texture (python3 `zlib`/`struct`/`zlib.crc32`, 64×64 RGBA, mixed per-row filters 0-4) decodes byte-exact vs the expected hash (matrix, item 6). `-g` and `-no-pie`/`-O0` variants built only for addr2line localization; a SIGSEGV handler in main.c prints fault address, RIP and the return address at `[RSP]`.

**7.1 The injector** (`/tmp/w198-c/failnth.c`, ~60 lines): `LD_PRELOAD` override of `malloc`/`realloc`/`calloc`; every allocation gets an ordinal printed to stderr as `[alloc] #N kind(size)`; the allocation whose ordinal equals `FAILN` returns NULL (the W189-B method; with ≤8 allocations per PNG decode a full linear enumeration of every N is stronger than bisect — every allocation instance is tested). `dlsym(RTLD_NEXT)` bootstrap uses a static bump allocator (no allocation side effects).

**7.2 Baseline allocation sequence (PNG path, `acc_rgba_mixed.png`, no failure):**
```
$ LD_PRELOAD=./failnth.so ./probe png cases/acc_rgba_mixed.png
[alloc] #1 realloc(21912)   <- file:384 IDAT concat  (idatCap=(0+10444)*2+1024)
[alloc] #2 malloc(4096)     <- file:277 inflate_zlib initial output
[alloc] #3 realloc(8192)    <- file:154/:173 inflate_codes growth (+4096)
[alloc] #4 realloc(12288)   <- file:154/:173
[alloc] #5 realloc(16384)   <- file:154/:173
[alloc] #6 realloc(20480)   <- file:154/:173  (raw = 64*257 = 16448)
[alloc] #7 malloc(16384)    <- file:445 lines (stride*h = 256*64)
[alloc] #8 malloc(16384)    <- file:509 rgba (w*h*4)
PNG OK 64 64 13020580841433992533
```

**7.3 FAILURE MATRIX — every N injected, PNG path: ALL 8 CRASH (exit 139 = SIGSEGV).** Crash sites resolved with `addr2line -e probe_O0 -f -i <RIP|RET>` (RET = return address read from `[RSP]` when the RIP is inside libc `memcpy`):

| FAILN | failed alloc (site) | crash evidence | resolved crash site |
|---|---|---|---|
| 1 | realloc IDAT (file:384) | `SEGV fault_addr=(nil)` in memcpy, RET→`sh1_inflate.c:387` | **file:386** `memcpy(idat + idatN, data, len);` with `idat==NULL` |
| 2 | malloc 4096 (file:277) | RIP→`inflate_codes` **sh1_inflate.c:155** | **file:155** `s->out[s->outPos++] = (uint8_t)sym;` with `s->out==NULL` |
| 3 | realloc 8192 (file:154/:173) | RIP→`inflate_codes` **sh1_inflate.c:155** | **file:155** |
| 4 | realloc 12288 (file:173) | memcpy RET→`inflate_codes` **sh1_inflate.c:182** | **file:180-181** match-copy `memcpy(s->out + s->outPos, ...)` with `s->out==NULL` |
| 5 | realloc 16384 (file:173) | memcpy RET→`inflate_codes` **sh1_inflate.c:182** | **file:180-181** |
| 6 | realloc 20480 (file:154/:173) | RIP→`inflate_codes` **sh1_inflate.c:155** | **file:155** |
| 7 | malloc lines (file:445) | memcpy RET→`png_decode_impl` **sh1_inflate.c:457** | **file:456** `memcpy(dst, cur, stride);` (filter 0, `lines==NULL`) |
| 8 | malloc rgba (file:509) | RIP→`png_decode_impl` **sh1_inflate.c:529** | **file:529** `dst[x * 4 + 0] = r;` with `rgba==NULL` |

Representative raw commands/output (all in scratch transcript):
```
$ FAILN=2 LD_PRELOAD=./failnth.so ./probe_O0 png cases/acc_rgba_mixed.png
[alloc] #1 realloc(21912)
[alloc] #2 malloc(4096) <<INJECTED-NULL
SEGV fault_addr=(nil) RIP=0x401870 RET=(nil)
$ addr2line -e probe_O0 -f -i 0x401870
inflate_codes
/tmp/w198-c/sh1_inflate.c:155
```
This confirms and localizes the prior wave's report ("OOM injection SEGVs at inflate_codes"): the literal-path unchecked `realloc` at file:154 detonates at file:155; the match-path one at file:173 detonates at file:180/185; the stored-path one at file:311 detonates at file:312 (`raw_fixed.bin` FAILN=5: `SEGV ... RET=0x40230d` → `addr2line` → `inflate_zlib sh1_inflate.c:313`, i.e. the `memcpy` at file:312).

**7.4 The minimal literal-first repro** (no PNG needed — one single literal): `raw_tiny.bin` = zlib stream of `b'X'` (fixed block, one literal):
```
$ FAILN=1 LD_PRELOAD=./failnth.so ./probe_O0 raw cases/raw_tiny.bin
[alloc] #1 malloc(4096) <<INJECTED-NULL
SEGV fault_addr=(nil) RIP=0x401870 ...      -> inflate_codes sh1_inflate.c:155
```

**7.5 NEW: the masked-survive + LEAK variant (stream-shape dependent).** On stored-block-first streams (`raw_stored.bin`, `raw_dyn.bin`, `raw_fixed.bin` — zlib emits stored blocks for the incompressible segments), failing an EARLIER growth allocation does NOT crash: the very next growth step calls `realloc(NULL, bigger)` — which the C library treats as `malloc` — so the decode continues on a fresh buffer and "succeeds":
```
$ FAILN=1 LD_PRELOAD=./failnth.so ./probe_O0 raw cases/raw_dyn.bin
[alloc] #1 malloc(4096) <<INJECTED-NULL
[alloc] #2 realloc(8192) ... (all succeed)
RAW OK 230000 17029734537036433296          exit=0  <-- NOT a clean refuse!
```
In these runs the buffer owned before the failed `realloc` is ORPHANED: file:154/:173/:311 assign `s->out = realloc(s->out, ...)` — per C99 §7.20.3.4 the old block stays allocated when realloc returns NULL, and the assignment destroys the last pointer to it (heap leak: 4096–32768 bytes per masked failure, unbounded across a boot that decodes many images). So the failure set is worse than "crash": **any** allocation failure is either a SEGV or a silent leak-plus-bogus-success — never a clean refusal.

**7.6 Complete allocation enumeration (evidence: `rg -n 'malloc|realloc|calloc|alloca' sh1_inflate.c` → 7 hits, lines 154, 173, 277, 311, 384, 445, 509):**

| # | Site (verbatim) | Checked? | Failure detonation (demonstrated) |
|---|---|---|---|
| 1 | :277 `s.out = (uint8_t *)malloc(4096); s.outN = 4096;` | NO | write/memcpy through NULL → SEGV :155/:180/:312, or masked-leak |
| 2 | :154 `s->out = (uint8_t *)realloc(s->out, s->outN);` (literal path) | NO | SEGV :155; leak of old block |
| 3 | :173 `s->out = (uint8_t *)realloc(s->out, s->outN);` (match path) | NO | SEGV :180/:185; leak |
| 4 | :311 `while (s.outPos + len > s.outN) { s.outN *= 2; s.out = (uint8_t *)realloc(s.out, s.outN); }` (stored) | NO | SEGV :312 (memcpy); leak |
| 5 | :384 `idat = (uint8_t *)realloc(idat, idatCap);` (IDAT concat) | NO | SEGV :386 (memcpy); leak of prior IDAT bytes |
| 6 | :445 `uint8_t *lines = (uint8_t *)malloc(stride * (size_t)h);` | NO | SEGV :456-:491 (un-filter writes); `raw` NOT freed on this path → leak |
| 7 | :509 `uint8_t *rgba = (uint8_t *)malloc((size_t)w * h * 4);` | NO | SEGV :529 (RGBA writes); `lines` already freed only at :532 on success → leak |

(All other `free` calls — :323, :366, :393, :395, :404, :408, :412, :420, :421, :503, :506, :532 — are correctly paired on the non-OOM failure paths; no double-free found. The v48 comment's claim "every other failure path frees it [idat]" is TRUE — verified per-path reading.)

**7.7 Fix prescription (repo's W176 class: clean refuse — return failure, free owned memory, no partial state):**
1. :277 — `if (!(s.out = malloc(4096))) return NULL;` (nothing owned yet; `*outN` untouched).
2. :154 / :173 / :311 — never assign over the owner: `uint8_t *t = (uint8_t *)realloc(s->out, s->outN); if (!t) { s->failed = 1; return 0; } s->out = t;` — `inflate_codes` returning 0 already propagates as failure (`inflate_zlib` :315/:317 set `s.failed` and break; :323 then frees the STILL-VALID `s.out` — with the temp-pointer pattern the old block is reachable again, so the existing cleanup frees it: no leak, no SEGV). For :311 same pattern with `break` instead of `return`.
3. :384 — `uint8_t *t = (uint8_t *)realloc(idat, idatCap); if (!t) { free(idat); return NULL; } idat = t;`
4. :445 — `if (!lines) { free(raw); return NULL; }`
5. :509 — `if (!rgba) { free(lines); return NULL; }` (`raw` is already freed at :506 before this point).
Callers already treat NULL as skip-with-warning (see ITEM 8), so a clean refuse propagates without any caller change.

**F1 verdict [BUG-oom]: CONFIRMED, REPRODUCED, EXTENDED.** All 7 allocation sites unchecked; 6 distinct SEGV lines demonstrated (155, 180, 312, 386, 456, 529) covering every site; plus the previously-unreported masked-leak-and-bogus-success variant. Prior-wave claim "SEGVs at inflate_codes" confirmed as the dominant PNG-path manifestation (#2..#6).

---

### ITEM 8 — CALLERS CONTRACT (who calls the entry points; failure behavior)

Grep evidence (`rg -n 'sh1_inflate|png_decode_rgba|png_probe_rgba|inflate_zlib' src/`):
- The file is a unity-build fragment: included ONCE, by `src/fog_poc.c:32` (`#include "sh1_inflate.c"`), compiled as the sole TU (`Makefile:10` `SRC = src/fog_poc.c`; `Makefile:22` lists sh1_inflate.c as a COMPONENT prerequisite only — for rebuild tracking). All its functions are `static`.
- Entry points and their ONLY callers:
  - `png_decode_rgba` — `src/sh1_sh1x_ot.c:558`: `uint8_t *rgba = png_decode_rgba(g.bin + off, len, &w, &h); if (!rgba) { if (!quiet) LOG_WARN("warning: image %d failed to decode\n", i); s->tex[i].w = s->tex[i].h = -1; continue; }` — on failure: optional stderr warning, texture marked w/h = −1, loop continues. The −1 gates the draw path (`t->w <= 0` culls the quad — sh1_sh1x_ot.c:515 comment). **Clean refuse would be handled correctly.**
  - `png_probe_rgba` — `src/sh1_sh1x_ot.c:546`: identical failure handling (warn unless quiet, w/h −1, continue); the W111 blob-dead path (sh1_sh1x_ot.c:503-532) chooses probe vs decode per material.
  - `inflate_zlib` — internal only, `png_decode_impl` file:407 (`if (!raw) return NULL;` — idat already freed, ownership clean).
  - Input provenance: `g.bin + off, len` — a GLB BIN-chunk slice already bounds-checked by the caller (sh1_sh1x_ot.c:538-543: negative offset/length rejected, `off + len > g.binLen` rejected) — so the decoder never sees attacker-sized lengths beyond the actual blob.
- **Out-of-chunk observation (context only, sh1_sh1x_ot.c is NOT my chunk):** the caller itself carries the same unchecked-alloc class at sh1_sh1x_ot.c:501/:521 (`calloc` TexInfo / imgBlobDead — unchecked) and :568/:613/:867 (`realloc` texBlob — unchecked, same assign-over-owner shape). A W176 sweep of sh1_inflate.c alone will not close the OOM surface for the texture-load path.

---

### ITEM 9 — THE FILE'S OWN COMMENT CLAIMS

1. **"need<=13" (file:25)** — TRUE as scoped: the comment itself says "for the huffman/extra reads; the stored-block LEN/NLEN reads below use need=16 (the widest...)". Call-site audit (item 4b): max need = 13 for huffman/extra, 16 for stored; mask/shift safety holds; "bitbuf never exceeds 24 bits" TRUE (max 23). VERIFIED.
2. **"puff-style bit-by-bit decode" (file:3)** — STALE-BUT-DOCUMENTED [DOC]: the W111 block (file:32-43) replaced pure bit-by-bit with the 9-bit peek table + walk fallback; the walk IS still puff's. The header phrase oversells "bit-by-bit", but the in-file W111 comment is accurate and the equivalence is differentially verified (items 3c, 6). [DOC]
3. **"26 small room textures" (file:4)** — [SUSPECT]/STALE: no GLB in the repo has 26 images. Scanned (python3, GLB JSON chunk): root `DRU0100.glb` 11, `SPU0401.glb` 25, `THRF9FD.glb` 29; `glbs/SU0203.glb` 13, `glbs/THRF9FD.glb` 29; `glbs_chara_full/` — no .glb files; **no file anywhere with exactly 26 images** (command + per-file counts in METHOD NOTES). The claim is unverifiable against current assets — likely a stale count from an earlier room set (the repo has a documented history of stale counts: Makefile:15-17 "the count in this comment went stale twice"). Gap: no historical corpus to check against.
4. **"self-contained: no zlib dependency" (file:3)** — TRUE: zero `#include` lines, no zlib symbols; only libc (stdint/stddef/stdlib/string implied by the includer). VERIFIED (with the caveat that "self-contained" means unity-fragment — it does not compile standalone; item 7.0).
5. **"even on ARM" (file:4)** — [DOC]/aspirational: no ARM build exists in the repo (Makefile = host `cc`; Makefile.mingw = Windows; no cross/m32 flags found). Harmless, but see F2 (the 32-bit [SUSPECT] would become live on a 32-bit ARM port).
6. **W154/W170/W111/v48/W176-era comments** — each verified in its item: W154 stored-block boundary law (4c, correct), W170 repeat-boundary law (4e, matches puff.c:724-725 verbatim), W111 fast-table claims (3c, differentially verified), v48 idat-free-on-truncation (7.6, true), v48 palette-guard (6a, verified by `rej_pal_noplte.png`), W111 probe-twin claims (6g, verified).
7. **Perf numbers** ("68M calls per boot", "0.38 s of a 0.63 s run", "73 MB per boot") — historical profiler context, not verifiable from this file; no profile data in the chunk. Not findings, just noted as unprovable-from-chunk.

---

### FINDINGS INDEX (consolidated; detail + evidence in the item sections above)

| ID | Class | One-liner | Where |
|---|---|---|---|
| **F1** | **[BUG-oom]** | All 7 allocation sites unchecked (`:277 :154 :173 :311 :384 :445 :509`); OOM injection SEGVs 8/8 on the PNG path at 6 distinct lines (155, 180, 312, 386, 456, 529 — prior wave's "SEGVs at inflate_codes" confirmed and localized to `:154→:155`/`:173→:180`); NEW: stored-first streams instead MASK the failure — silent leak of the orphaned buffer + bogus success (`RAW OK` exit 0 with injected NULL). W176 fix prescription per site in 7.7. | ITEM 7 |
| **F2** | **[SUSPECT]** | 32-bit `size_t` port hazard: chunk-length guard `:366` (`p + 8 + (size_t)len + 4 > n`) wraps when `len == 0xFFFFFFFF` (≡ `p+11` mod 2^32) → guard passes → `memcpy` OOB at `:386`; same class at `:383` (`idatCap` arithmetic), `:391` (`p +=`), `:445`/`:509` (w·h overflow). UNREACHABLE in current builds (host cc x86-64 + mingw, `size_t` 64-bit — verified no -m32/ARM flags in either Makefile); becomes live on any 32-bit port (the header's own "even on ARM"). Gap: no 32-bit toolchain in sandbox to compile-prove. | ITEMS 6/9 |
| **F3** | **[BUG-png]** (integrity, low severity, memory-safe) | Neither PNG chunk CRCs (RFC 2083 §5.5) nor the zlib adler32 trailer (RFC 1950 §2.2) are ever verified — corrupt-but-well-formed streams decode "successfully" with silently wrong pixels. Prescription: per-chunk crc32 + adler32 over the decompressed bytes before returning. | ITEM 6e |
| **F4** | **[DOC]** | Comment claims: "26 small room textures" unprovable — NO GLB in the repo has 26 images (11/25/29 root, 13/29 glbs/, 107 total scanned) — stale count; header omits gray+alpha (ctype 4) which IS accepted; "puff-style bit-by-bit" superseded by the W111 peek table (accurately documented in-file at :32-43, stale in the header); dead store `:14`; "self-contained" true only as unity-fragment (zero `#include`s — fails standalone compilation). "need<=13" and the ≤24-bit bitbuf bound are TRUE as scoped. | ITEMS 9, 3d |
| **F5** | **[DOC]** (leniencies/deviations, all graceful) | Palette index ≥ palN clamps to palette[0] (RFC 2083: "is an error"); tRNS honored only for ctype 3 (color-key tRNS for gray/RGB ignored → a=255); IHDR compression/filter-method bytes unchecked; IHDR not required first/unique; non-consecutive IDATs accepted; first-empty-IDAT `memcpy(NULL, src, 0)` — technically UB, benign. Real corpus (107/107 depth-8 ctype-6 RGBA, no tRNS) unaffected. | ITEM 6f |
| **F6** | **[OBSERVATION]** (perf only) | Literal-path output growth is +4096 per full buffer (`:154`) → O(outN/4096) reallocs on literal-heavy streams (stored path doubles instead, `:311`); consistent with the "small room textures" scale, not a correctness issue. | ITEM 5c |

**Counts by class:** [BUG-oom] 1 · [BUG-codec] 0 · [BUG-png] 1 (+1 integrity) · [DOC] 2 (F4, F5) · [SUSPECT] 1 (F2) · [OBSERVATION] 1 (F6).

---

## VERIFIED-EXACT LEDGER (50 entries; each with evidence in the item sections)

**Constant tables (ITEM 2, script diff):** 1. LEN_BASE 29/29 exact · 2. LEN_EXTRA 29/29 · 3. DIST_BASE 30/30 · 4. DIST_EXTRA 30/30 · 5. ORDER 19/19 vs §3.2.7 · 6. fixed litlen 288-entry assignment vs §3.2.6 · 7. fixed dist 30×5 == puff MAXDCODES · 8. length tiling 3..258 + dist tiling 1..32768 complete; len/dist symbol overflow guards `:160`/`:166`.
**Huffman (ITEM 3, vs canonical puff.c from madler/zlib master):** 9. count loop · 10. all-zero rule · 11. Kraft/over-subscribed · 12. offs recurrence · 13. canonical sort · 14. single-code acceptance expression verbatim (lit + dist) · 15. CL completeness · 16. EOB-presence check · 17. walk == puff SLOW decode · 18. W111 fast-path equivalence (differential, 42/42).
**Bit reader / dynamic header / repeats (ITEM 4):** 19. HLIT/HDIST/HCLEN order+addends · 20. 286/30 bounds · 21. 3-bit CL lengths + zero-fill equivalence · 22. repeat counts [3,6]/[3,10]/[11,138] · 23. code-16-at-0 rejected · 24. repeat-overflow `>` (== legal) · 25. lit→dist boundary crossing legal · 26. all-zero/single-code dist trees accepted per spec · 27. LSB-first == RFC 3.1.1 == puff bits · 28. EOF law checked at every call site · 29. need≤13/16 mask-safety + bitbuf≤23 bits · 30. stored discard `&7` + post-LEN/NLEN `bitcnt==0` algebra · 31. LEN/NLEN complement check · 32. stored input bounds.
**Match copy (ITEM 5):** 33. distance law == puff −11 · 34. overlap byte-loop == puff; dist≥len memcpy disjointness proof · 35. output bounds correct given allocation success.
**zlib wrapper:** 36. CM=8/FCHECK/FDICT rejections demonstrated (raw_rej_badcm/fdict).
**PNG (ITEM 6, 42/42 differential vs independent Python RFC 2083 implementation):** 37. IHDR acceptance surface + 11 loud rejections · 38. IDAT concat (5-way split; junk-between) · 39. Paeth predictor order verbatim (incl. head/row-0 degenerations) · 40. Sub/Up/Average verbatim · 41. bpp/stride/rawN guards · 42. interlace reject · 43. illegal filter byte reject (+probe) · 44. palette-without-PLTE reject · 45. probe twin == decode acceptance set · 46. caller failure contract (warn + w/h −1 + continue).
**OOM (ITEM 7):** 47. 8/8 PNG-path allocation failures SEGV; crash lines 155/180/312/386/456/529 via RIP/RET + addr2line; minimal literal repro; masked-leak variant RAW-OK-exit-0 · 48. every free paired on non-OOM paths, no double-free; v48 idat-free claim true.
**Corpus/environment:** 49. all 107 shipped GLB PNGs are depth-8 ctype-6 interlace-0 no-tRNS (decoder surface covers them) · 50. zero `#include` lines (unity fragment; commanded two-file compile fails; adapted single-file build clean under `-O2 -std=c99 -Wall -Wextra`).

---

## METHOD NOTES

- **Environment:** cc/gcc (no gdb, no valgrind in sandbox — crash localization done with a SIGSEGV handler printing fault-addr/RIP/RET-from-[RSP] + `addr2line`, both -O2 -g -no-pie and -O0 -g -no-pie variants; -O2 for behavior, -O0 for clean line attribution); python3 with zlib 1.4.4 (corpus generation, independent un-filter/expected-hash oracle, GLB scanning).
- **puff.c provenance:** fetched `contrib/puff/puff.c` from `github.com/madler/zlib` master (`curl` exit 0, 37891 bytes → `/tmp/w198-c/puff.c`); all puff quotes are that file with its own line numbers.
- **Commands (reproducible, scratch only in /tmp/w198-c/):** `item2_tables.py`, `item2b_cov.py`, `gen.py`, `main.c`, `failnth.c`, `runmatrix2.sh`, the FAILN sweeps and `addr2line` invocations (all outputs quoted in-line above).
- **My own harness bugs, honestly recorded (both fixed, no false positives shipped):** (1) first len-coverage check had a stray `if LEN_EXTRA[i]` guard skipping extra==0 codes → printed False; corrected script → True (the C tables were right, my script was wrong). (2) first matrix shell script mis-parsed 3-field expected lines → 7 phantom "mismatches" whose got/expect values visibly matched; corrected script → 42/42. The exact commanded two-file compile also fails (fragment has no includes) — adapted per item 7.0 with evidence.
- **Read-only discipline:** PoC untouched — `git -C PoC status --porcelain` shows only the pre-existing untracked `input/THRF9FD.glb` (not created by this agent; all my writes were /tmp/w198-c/* and the report); md5 of the audited copy == the original (`eade5e61c5b7ecfb49c65d836bc21516`).
- **Determinism of the OOM ordinal sweep:** probe I/O uses `open`/`read`/`write`/`vsnprintf` and a static buffer only (no stdio heap allocations), so allocation ordinals are stable run-to-run; full linear enumeration of N (1..8) used instead of bisection (≤8 allocations per decode — strictly stronger than W189-B bisect).
- **Relaunch discipline:** report file created with SCOPE + inventory in the first minutes; every item appended immediately after completion (this file's section order is the append order).

**BOTTOM LINE:** codec core (RFC 1951 + tables + huffman + bit reader + match copy) and the PNG decode path are CLEAN — verified exact against RFC/puff and byte-exact against an independent oracle on 42 differential cases; the actionable defects are F1 (OOM: 7 unchecked allocations — SEGV or silent-leak-plus-bogus-success; prescription ready) and F3 (no CRC/adler32 integrity), plus the conditional F2 and documentation drift F4/F5.
