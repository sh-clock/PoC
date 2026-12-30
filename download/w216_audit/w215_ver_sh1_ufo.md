# W215-VER-3 — independent verification of the sh1_ufo.c audit (W215-AUD-3)

Verifier: zero-trust re-verification of every finding in
`/home/z/my-project/audit/reports/w215_audit_sh1_ufo.md` against the live
PoC (main 95549c6) and the decomp (`decomp_ref`). Every number below was
recomputed, every cited decomp/PoC line re-opened, every relevant gate run
before AND after the patch, and both repos restored pristine afterwards.

## 1) TRIAGE

| Finding | Audit verdict | My verdict | Reason |
|---|---|---|---|
| F1 — "819/4096 turn = 72.0 exactly" arithmetic | DOC-CLAIM S3, CONFIRMED | **CONFIRMED-SHIP (with a corrected replacement)** | The angle list {0,819,1638,2457,3276} and the "integer division" law are exact (map6_s01_2.c:737 `Math_Sin(FP_TO(i,Q12_SHIFT)/5)`; fixed_point.h:21-22/39-40 `FP_TO=(x<<s)`, `FP_FROM=(x>>s)`), but the degrees are wrong: 819×360/4096 = **71.982421875** deg, not 72.0. **The audit's own replacement is ALSO wrong in one number: 1638×360/4096 = 143.96484375 deg = 143.96 (2dp), not the audit's "143.97".** Correct set (2dp): {0, 71.98, 143.96, 215.95, 287.93} (Python `Fraction` recomputation; 2457×360/4096 = 215.947265625, 3276×360/4096 = 287.9296875). Exact 72 deg needs 819.2 units — the audit's "819.2" check is right. |
| F2 — "(the census still checks the static rows against the recovered BIN)" | DOC-CLAIM S3, CONFIRMED | **CONFIRMED-SHIP** | w149 F3 (`tools/tests/w149_ufo_family_test.py:273-276`) checks `kUfoEmitMap6S01` rows `r[:3] == (-94208,-4096,73728)` (the ring-center constants, themselves verified against the LIVE decomp text by the same layer's `map6_s01_2.c:735-739` regexes at test lines 245-249) and `r[3:6] == (2048,204,0)` (size/jitter/flags from the LIVE-parsed `Particle_UfoSpawn` calls) — i.e. **decomp SOURCE literals, not a BIN**. w199's D block (`w199_ufo_rows_test.py:183-205`) reads only `MAP1_S03.BIN` (D_800E200C) and `MAP6_S02.BIN` (D_800D3C2C + D_800D3B78). `rg tools/` confirms `kUfoEmitMap6S01` appears ONLY in w149 F3, `kUfoRingTabMap6S01` appears in NO test, and no test opens `MAP6_S01.BIN` for the emitters (its only tools/ consumers are the unrelated map-table/world-pose dumps). The audit's replacement wording ("the w149 F3 census still checks the static rows' size/jitter/flags and the ring-center constants against the decomp source") matches what the gate actually does — shipped with light rewording. |
| F3 — draw-law summary omits the offset's 16-bit truncation | DOC-CLAIM S3, CONFIRMED | **CONFIRMED-SHIP (with a corrected replacement — the audit's own text was technically inexact)** | The omission is real: `ufo.c:101-104` calls `Math_SetSVectorFastSum` and `math.h:256-258` is `*(s32*)&((vec)->vx) = (s32)((x) & 0xFFFF) + (s32)((y) << 16); ((vec)->vz) = (z)`. Working out the packed store exactly: vx receives bits 0-15 of the sum = `(x & 0xFFFF)` as s16 (no carry from `(y<<16)` into bits 0-15 since `(x&0xFFFF) < 2^16`); vy receives bits 16-31 of the sum = the low 16 bits of y, i.e. `(y & 0xFFFF)` as s16 (y's high bits shift out past bit 31); **vz receives the FULL s32 `(z)` — NOT truncated**. So the audit's "each axis TRUNCATED to s16" is wrong for z: only **x and y wrap at ±128 m (Q8 32768)** — x additionally pre-truncated by ufo.c:102's `(u16)` casts on both operands — while z keeps the full s32 difference. Also the audit's "no divergence today" domain evidence is methodologically wrong (it compares each emitter to the cutscene's look-at TARGET, e.g. map4_s05.c:420's (154.31,-15.5,24.07), which is NOT the player; the draw offset is particle − `PLAYER_CHARA().position` per env_effects.c:399-404). I re-verified the five domains via each map's Channeling-Stone trigger AABBs (the actual player position at cutscene entry): MAP1_S03 point[83] (-20,-13) ext 44×24 vs emitter (-14,-11.5,24) ≤ ~61 m; MAP4_S05 point[17] (144,-18) ext 40×40 vs (155,-16,28) ≤ ~86 m; MAP5_S01 point[39] (-160,-16) ext 80×48 vs (-198.25,-14.25,-9.5) ≤ ~118 m (tightest); MAP6_S01 point[12] (-19.5,59) ext 8×10 vs ring center (-23,-1,18) r≤0.68 ≤ ~51 m; MAP6_S02 point[8] (60,-20) ext 40×40 vs formation x 0..4.2 (+drift to ~26.6) y −19 z −18.1..−14 ≤ ~100 m — so the "no wrap in the shipped scenes" CONCLUSION is true, but on a different basis; the shipped comment states only the law. |
| F4 — "a grayscale ramp" should be "green-lifted" | DOC-CLAIM S3, suggested fix | **REJECTED — the existing comment is CORRECT** | Decoded all 16 entries of `g_ufoTimClut` (src/ufo_tim_data.h:149-166) in BGR555 (R=bits 0-4, G=bits 5-9, B=bits 10-14, STP=bit 15): every entry has **R==G==B** — levels 0, 2, 4, 6, 8, 10, 12, 14, 15, 16, 17, 18, 19, 20, 21, 22 — entry 0 = 0x0000, STP bit 15 on 1..15. The audit's claim "R=B with G=R+15" is an arithmetic decoding error: `0x8842` → (2,**2**,2), not (2,17,2); `0xDAD6` → (22,**22**,22), not (22,30,22); `all(G == R+15)` is False (Python-verified). The CLUT IS a true grayscale ramp, so `sh1_ufo.c:139`, `tools/extract_ufo_tim.py:39-40`, AND the third copy of the same wording in `tools/ipd2gltf.py:3060` are all correct — **no patch hunk anywhere** (had F4 been confirmed, the ipd2gltf.py copy would also have needed the same fix). |

Also noted (cosmetic, no impact): the audit's F3 cite "sh1_ufo.c:101-103" is
actually lines 102-104, and F4's "138-140" is actually 137-140 (both quotes
themselves verbatim).

## 2) THE PATCH (src/sh1_ufo.c only — 3 hunks; F4 rejected = no change)

Applied in place, gates re-run, then restored with
`git checkout -- src/sh1_ufo.c` (both repos verified pristine afterwards).
File: 696 display lines (wc 695) -> 702 (wc 701): net +6 (F1 +1, F2 +0, F3 +5).

### Hunk 1 — F1 (the pentagon angles; 3 lines -> 4)

OLD (sh1_ufo.c:355-357):
```c
 * FP_TO(i,12) = i<<12 and /5 is INTEGER division — the angles
 * {0, 819, 1638, 2457, 3276} q12-turns = {0, 72.0, 144.0, 216.0,
 * 287.9} deg (the Q3.12 LUT: 819/4096 of a full turn = 72.0 exactly) (the truncated pentagon); the radii |vx| are 0.44-0.68 m
```
NEW:
```c
 * FP_TO(i,12) = i<<12 and /5 is INTEGER division — the angles
 * {0, 819, 1638, 2457, 3276} q12-turns = {0, 71.98, 143.96, 215.95,
 * 287.93} deg (819/4096 of a full turn = 71.982421875 deg, not 72.0 —
 * exact 72 deg would need 819.2) (the truncated pentagon); the radii |vx| are 0.44-0.68 m
```
(NB: the audit's suggested replacement said 143.97 — wrong; 1638×360/4096
= 143.96484375 -> 143.96. All five 2dp values above recomputed with exact
rational arithmetic.)

### Hunk 2 — F2 (the census ground truth; 2 lines -> 2, line-count neutral)

OLD (sh1_ufo.c:367-368):
```c
 * survive the copy (the census still checks the static rows against
 * the recovered BIN). */
```
NEW:
```c
 * survive the copy (the w149 F3 census still checks the static rows —
 * the ring-center constants + size/jitter/flags — against the decomp source). */
```

### Hunk 3 — F3 (the offset SVECTOR's truncation law; 2 lines -> 7)

OLD (sh1_ufo.c:103-104):
```c
/*                 the offset SVECTOR = particle Q8 - the PLAYER Q8 (the  */
/*                 scratch field_0, func_8005E89C:399-404), each axis of  */
```
NEW (76-col box, trailing-space padded to match the header box):
```c
/*                 the offset SVECTOR = particle Q8 - the PLAYER Q8 (the  */
/*                 scratch field_0, func_8005E89C:399-404) — the x and    */
/*                 y components TRUNCATED to s16 (Math_SetSVectorFastSum, */
/*                 ufo.c:101-104 + math.h:256-258: the (u16) casts and   */
/*                 the packed *(s32*)&vx store — vx = x & 0xFFFF, vy =    */
/*                 y & 0xFFFF — a wrap at ±128 m (Q8 32768); vz keeps     */
/*                 the FULL s32), each axis of                            */
```
(The line after, unchanged, continues "i != 0 += Rng_SymmetricOffset(...)".)
Deliberately NOT included: the audit's "the five cutscenes stay inside the
domain" clause — the conclusion is true (verified via the five stone-place
trigger AABBs, listed in the triage above) but the audit's stated basis
(emitter vs camera-eye look-at target) does not establish it; the comment
states only the exact law.

### NOT patched (F4 rejected)
`sh1_ufo.c:139`, `tools/extract_ufo_tim.py:39-40`, `tools/ipd2gltf.py:3060`
— "a grayscale ramp" is arithmetically correct for `g_ufoTimClut`
(R==G==B in all 16 entries).

## 3) LINE-COUNT DISCIPLINE (requirement 6)

`rg --no-follow "sh1_ufo\.c:[0-9]+" tools/ src/` — **ZERO line-pinned
citations** anywhere (Makefiles list the file as a unit; WORKLOG/AUDIT
mentions carry no internal line numbers; w149 reads the file whole and
regexes code/table content only). Therefore line-count neutrality is NOT
required; the patch is F2-neutral and +6 lines total (F1 +1, F3 +5). The
hunks were additionally chosen so the file's table regexes
(`static const UfoEmitter <name>\[(\d+)\] = \{(.*?)\n\};`, non-greedy, re.S)
are untouched: all comment edits sit above/outside the tables.

## 4) GATE COMPATIBILITY (before/after, identical outputs)

| Gate | Reads sh1_ufo.c? | Before | After | Result |
|---|---|---|---|---|
| `w149_ufo_family_test.py --decomp decomp_ref` | YES (F3 tables + F5 code, whole-file read) | 73 PASS / 6 FAIL | 73 PASS / 6 FAIL, `diff` before-vs-after **IDENTICAL** | **F1-F5 ALL PASS both runs** — the F5 layer is comment-text-insensitive (proven by the identical run), the F3 static-row/beam-table regexes still match. The 6 FAILs are the asset-absent environment layers only: F6 (no /home/z/my-project/sh1_assets/TIM/ENBAN.TIM) + R3/R4/R5 (no staged corpus rooms / fog_poc run) — identical before and after, i.e. NOT caused by the patch. |
| `w199_ufo_rows_test.py` | NO (A: driver_semantics.json; B: sh1_dms_dr_tab.h + GLB; C/D: assets) | A1/A2/B1/B2 ok, B3/C skip, D crashes (missing VIN BINs) | identical (`diff` = none) | Unaffected. Env note: in THIS sandbox the D block crashes (FileNotFoundError MAP1_S03.BIN) rather than printing "skip D" because /home/z/my-project/sh1_assets/VIN exists with only MAP7_S03.BIN — a pre-existing environment artifact, unchanged by the patch. |
| `w201_ufo3timer_test.py` | NO (grep: zero sh1_ufo refs) | 14 ok / 1 FAIL (C0 gen_driver_semantics exit — pre-existing env) | identical (`diff` = none) | Unaffected. |

Key w149 lines (both runs):
```
[PASS] F3 map6_s01_2.c:735-739 the ring center (-23,-1,18)
[PASS] F3 PoC kUfoEmitMap6S01 ring x5
[PASS] F3 PoC kUfoEmitMap6S01Beam (ONLY saucer 0 beams)
[PASS] F5 sh1_ufo.c: the RNG law (the module stream)
[PASS] F5 sh1_ufo.c: the free-slot wrap law
... 73x [PASS] total; FAILs only: F6 ENBAN.TIM (absent asset) + R3/R4/R5 (no staged rooms)
```

## 5) PRISTINE-STATE PROOF

After the gate runs: `git checkout -- src/sh1_ufo.c`;
`git status --porcelain` in PoC = EMPTY; `cmp` against the pre-patch stash =
byte-identical; decomp_ref `git status --porcelain` = EMPTY.

## 6) NEXT ACTIONS

1. Ship the 3-hunk comment patch above (docs-only; no code, no table regen).
2. Optional (out of this patch's scope, per the audit's §5): mirror the s16
   offset-wrap law (x/y only; vz full s32) in sh1_water.c's collect comment
   — the PoC collect (sh1_water.c:4140-4142) uses the full s32 on every
   axis, which is provably equivalent inside the five cutscene domains
   (trigger-AABB verification above) but not for hostile `--ufo-at`
   origins >128 m from the viewer in x/y.
3. Optional: extend w149 F3 or w199 D with a
   `kUfoRingTabMap6S01`-vs-`MAP6_S01.BIN@0xAB9C` check so the F2
   parenthetical could have been made true instead of corrected (the ring
   input table is currently censused by no test at all).
