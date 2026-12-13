# V46-V-anm — Overlap check + gating of the two ANM fix branches vs the NEW main (a7c13b8, W98's sh1_anm.c wave)

- **Agent:** V46-V-anm (gate agent, PoC)
- **Scope:** `audit-v46/anm-chara-kfrange` (f71c647) and `audit-v46/anm-joints-count-gate` (d262079), both based on f704ada, checked against NEW main a7c13b8 (= W98 5c4d23e + 07abf43 + 445c434), then merged + gated + pushed.
- **Method:** sparse worktrees per branch (`src tools glbs_chara glbs_v33 input docs`; `glbs_all` excluded — 759 MB vs 390 MB free; THRFF03.glb extracted to /tmp and passed as `cutscene_mode_test.py`'s GLB arg). The plain-a7c13b8 reference binary was built first in the branch-1 worktree (detached), used for the md5 gates, then the same worktree merged + incrementally rebuilt. Budget: 4 build configurations (a7c13b8 ref / wt1 merged / wt2 normal / wt2 ASAN) + 2 gate runs (one per branch).

---

## 0. THE OVERLAP CHECK (what W98 actually changed in `src/sh1_anm.c`, f704ada→a7c13b8, +174/−)

W98's hunks (all verified in a7c13b8): B2-F8 (bind-index range check, :205), B2-F2 (mapBuf free — the leak set, :215), **B2-F1 (the anm_frame_data kf CLAMP — the 71 KB map-row over-read, :309)**, B2-F5 (ibm free on bad IBM), **B2-F12 (missing JOINTS_0: skip→REFUSE the parse, the desync rationale)**, **B2-F11 (WEIGHTS_0 rigid-form validation — note: it validates `wv.count == pv.count` for WEIGHTS_0 only)**, B2-F7 (realloc temp-pointer idiom), B2-F9 (GTE single-truncation compose), B2-F14 (dead dt guard removed), **B2-F3 (the CLI `--anm-kf` range clamp in sh1_chara_set_kf_range — the CLI path only, NOT the default)**, B4-F5 (dms re-bind reset), B2-F4 (map load services every player chara).

**Neither branch's fix is in a7c13b8:**

| Check | a7c13b8 (verified `git show a7c13b8:src/sh1_anm.c`) | Verdict |
|---|---|---|
| B1's kf-range conditional | `c->kfStart = 94;` **unconditional** at :1445 (sh1_chara_add) — no `kfEnd >= 94` anywhere | **NOT superseded** |
| B2's JOINTS count gate | no `jv.count` check of any form (B2-F11 checks WEIGHTS_0's count only) | **NOT superseded** |
| B2's CHARA_TRACE clamp | `for (int i = dst->itemCount - 8; ...)` **unclamped** at :1512 | **NOT superseded** |

Both branches are also **not MERGE-REDUNDANT**: a7c13b8 still produces different behavior (B1: the default NPC range for a short ANM is still the inverted 94..55; B2: the hostile count-mismatch still reads OOB). Note one asymmetry found while gating: **plain a7c13b8 no longer SEGVs on the SRL repro** (RC=0) — W98's B2-F1 clamp defuses the OOB read — but SRL then plays *garbage-clamped* frames instead of its true 0..55 animation; the range itself is still wrong, so the fix remains necessary (see the dump proof below).

Merge conflicts: **none** — git auto-merged both (the branch hunks and W98's hunks sit in disjoint regions of sh1_anm.c: B1's kf block ~:1445 vs W98's nearest hunks at :1287/:1594; B2's count gate lands after W98's B2-F11 block, and the trace clamp at :1531 is in a region W98 never touched). Both merges were then verified hunk-by-hunk (both sides present) before building.

---

## 1. BRANCH 1 — `audit-v46/anm-chara-kfrange` — **UNIQUE + GATED + PUSHED** (f71c647 → merge e08d400)

Merge: `origin/main` (a7c13b8) into the branch — auto-clean; merged tree has BOTH the `if (c->kfEnd >= 94)` conditional (sh1_anm.c:1456) and W98's full set (B2-F1/F11/F12 markers present). Not redundant: a7c13b8's unconditional `kfStart=94` (verified) still gives SRL the inverted default range; the fix changes the default range itself.

| Gate | Result |
|---|---|
| 1. `make -j2` (a7c13b8 ref build, then merged incremental rebuild) | **0 warnings** both times (`-O2 -std=c99 -Wall -Wextra -Wno-unused-parameter`) |
| 2. SRL repro `--glb glbs_v33/SU0203.glb --chara glbs_chara/SRL.glb` | plain a7c13b8: **RC=0** (no SEGV — W98's B2-F1 clamp defuses the crash, but the range is still inverted). Merged: **RC=0 at t=0.5/1/2/3/5**, the branch note prints (`56 kf < the Creeper Idle seed 94 - defaulting the NPC range to 0..55`), so the fix is active. |
| 2a. Default == explicit | merged default t=2.0 md5 `83469ff43f88549d7c1277452fac93c7` == the explicit `--anm-kf 0:55` form (same figure as the pre-W98 branch's evidence) |
| 2b. Playing, not frozen (`--anm-dump`, 1082 rows = 2 hdr + 60×18) | bone 11 t1 = **−183 → −191 → −195** over ticks 0/9/19, bone 2 m01 −65 → −128 → −67 → −125 — **exactly the pre-W98 branch's figures**, i.e. the fix's behavior is unchanged by the W98 merge |
| 3. HERO/AR/COC renders vs plain a7c13b8 | HERO t=1 `93b72de63ac5bcb43dc6ac83f0106945`, AR t=1 `93b72de6…`, COC t=1 `93b72de6…`, HERO t=3 `83469ff43f88549d7c1277452fac93c7` — **byte-identical in every case** (the fix only alters the default range of ANMs shorter than 95 kf; HERO/AR/COC keep 94..end) |
| 4. `cutscene_mode_test.py` | **ALL PASS** (exit 0; IDENTITY md5 `ccb21c8ddc0e8a897440936dae29a9f0` == `ccb21c8d…`, ARMED differs, both NEGATIVEs pass) |

**Push:** `f71c647..e08d400 → origin/audit-v46/anm-chara-kfrange`.

---

## 2. BRANCH 2 — `audit-v46/anm-joints-count-gate` — **UNIQUE + GATED + PUSHED** (d262079 → merge 966c999)

Merge: auto-merged (count gate after W98's B2-F11 block; trace clamp intact at :1531; W98 markers intact). **Resolution decision, empirically settled:** the auto-merge first gave the branch's count gate in its authored SKIP form; I tested W98's B2-F12 REFUSE discipline for it (free+return 0) — **it fails the graceful gate**: `sh1_main.c:4237` treats `sh1_chara_add` failure as fatal (`ci < 0 → return 1`), so the hostile GLB exits RC=1 at boot with NO render. Reverted to the branch's authored skip form (the task's own rule: the branch's hunks are authoritative for the count gate; W98's refuse stays authoritative for *their* missing-attribute hunk). The merged comment documents the trade-off.

| Gate | Result |
|---|---|
| 1. `make -j2` | **0 warnings** (normal `-O2`); the `-O1 -g` ASAN build shows the same **2 pre-existing** `-Wformat-truncation` warnings as pristine (sh1_main.c + sh1_anm.c:135-class, `-O1`-only analysis) |
| 2. Hostile JOINTS GLB (per V46_A1's method, artifact re-verified this session: COC prim0 POSITION 22 vs JOINTS_0 **VEC4/5121 count 1**, the accessor the LAST bufferView at the BIN tail — `49580+4 == 49584 == BIN len`) | ASAN: **RC=0, 0 ASAN errors**, the note `chara /tmp/hostile_joints.glb: primitive 0 JOINTS_0 count 1 != POSITION count 22`, the remaining 200 verts parse/bind/render, the shot PNG written. The bind invariant prints **(CHECK) 1.28906 m over 200 verts** — the engine's own audit diagnostic showing the B2-F12 desync number for the skipped-prim class (printed, not fatal, by the check's own design); the shipped corpus stays **0 m PASS** (COC 222 verts verified). |
| 3. 6-item CHARA_TRACE scene (`FOGPOC_CHARA_TRACE=1`, /tmp/room2.glb (2 items) + COC.glb (4) = 6) | normal + ASAN: **RC=0, exactly 6 `[chara-item]` lines (indices 0..5), 0 ASAN errors** (pre-merge: ASAN SEGV at sh1_chara_add:1424) |
| 3a. Last-8 intent preserved (76-item scene, SU0203 + COC) | traces **exactly items 68..75 (8 lines)** — unchanged from the pre-W98 branch's evidence |
| 4. `cutscene_mode_test.py` | **ALL PASS** (exit 0; IDENTITY md5 `ccb21c8d…` — byte-identical to the branch-1 merged run, both merges agree bit-for-bit) |
| + md5 bonus vs plain a7c13b8 | HERO/AR/COC t=1 `93b72de6…` ×3, HERO t=3 `83469ff4…` — **byte-identical** (the gate never fires on the shipped corpus) |

**Push:** `d262079..966c999 → origin/audit-v46/anm-joints-count-gate`.

---

## 3. Summary + next actions

| Branch | vs a7c13b8 | Merge | Gates | Verdict |
|---|---|---|---|---|
| anm-chara-kfrange | fix absent (unconditional kfStart=94 at :1445) | clean, both sides verified | all 4 PASS | **UNIQUE+GATED+PUSHED** (e08d400) |
| anm-joints-count-gate | both fixes absent (no jv.count gate; unclamped :1512) | clean; count gate kept in the branch's skip form after the refuse variant empirically failed the graceful gate (fatal exit 1) | all PASS | **UNIQUE+GATED+PUSHED** (966c999) |

Next actions: (1) both branches are now W98-current and can be PR'd to main in either order (they touch disjoint sh1_anm.c regions; the second PR's merge will be trivial); (2) if the maintainers later want the count-mismatch class under W98's B2-F12 refuse discipline instead, it needs a non-fatal sh1_main path first (`ci < 0` is a boot exit today); (3) SRL on plain a7c13b8 no longer crashes but plays garbage-clamped frames — worth remembering when reading old crash reports: B2-F1's clamp masks the symptom, only this branch's fix restores the true 0..55 playback.
