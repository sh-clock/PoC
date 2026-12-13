# V46-V — the DMS-roster auto-actor ANM_DMS_NAMES-map probe (branch audit-v46/auto-actor-roster-map)

- Agent: V46-V-actor (fix agent, planned fix from V46_A1.md §F4 + V46_A2.md §M-3)
- Base: `a7c13b8` (W98, main) — checked FIRST per the brief; verdict below.
- Branch: `audit-v46/auto-actor-roster-map` @ `c2fdf63` (a7c13b8 + 1 commit), pushed to origin.
- Worktree: `/home/z/tmp/v46vac` (sparse: src tools glbs_chara input docs glbs_all glbs_v33 — the last two added for the OPEN-boot/t2 gates).

---

## STEP 1 — the check: is ALES→AR already on a7c13b8? **NO — still missing**

W98's "the roster dedupe/count/probe-dir fixes" are B4-F16/B4-F9/B4-F18 — three DIFFERENT
defects in the same loop. The a7c13b8 probe is still direct-name only (`src/sh1_main.c:4185-4189`
at a7c13b8):

```c
            for (int d = 0; dirs[d] && !found; d++) {
                snprintf(cand, sizeof(cand), "%s/%s.glb", dirs[d], roster[a]);
                FILE *f = fopen(cand, "rb");
                if (f) { fclose(f); found = 1; }
            }
```

and `ANM_DMS_NAMES` (a7c13b8 `src/sh1_anm.c:791-796`) is still the W97 map with no
consumer on the load side — nothing in sh1_main.c or sh1_dms.c references it (grep: the only
uses are the sh1_anm.c pairing sites at :1687/:1716).

**Empirical proof on the a7c13b8 build** (worktree built clean, `--cutscene HALLWAY.DMS`,
the corpus file carrying ALES — roster `DAHL ALES HERO LIGH L_IN`):

```
[cutscene] actor ALES: no staged chara GLB (glbs_chara/ALES.glb) — skipped
[cutscene] auto-actor HERO -> glbs_chara/HERO.glb (the DMS roster's own chara load)
```

AR.glb (staged since W98-b) never loads. → NOT SUPERSEDED; implemented.

## STEP 2 — the fix (commit c2fdf63, 2 files, +81/−19)

**`src/sh1_anm.c`**
- `ANM_DMS_NAMES` gains the corpus's own Alessa spellings: `{ "ARSI", "Alessa" },
  { "ARIS", "Alessa" }` (corpus scan via the engine's own roster print across all 44
  staged DMS: ARSI in AMUSE2/AMUSE2B/LAST12/LOOKAR, ARIS in DWSTWY, ALES in HALLWAY —
  the "AR" stem itself is never a roster name).
- New `ANM_CHARA_STEMS[]` — chara name → the ILM STEM (Harry/HERO, Creeper/COC,
  Cheryl/SRL, Alessa/AR per chara_file_infos.c:9/:19/:34/:36/:42), i.e. the staged
  `glbs_chara/<STEM>.glb` file names.
- New public `sh1_anm_dms_glb_stem(dmsName)` — DMS 4-char name → the staged GLB stem
  (ANM_DMS_NAMES → chara → ANM_CHARA_STEMS); NULL when unmapped (lights, unripped
  charas — Lisa, Cybil...).

**`src/sh1_main.c`** (the auto-actor loop)
- The probe now tries the DIRECT name first, then the mapped stem (same 3 dirs,
  B4-F18 dir set kept): `probe[3] = { roster[a], stem-if-different, NULL }`;
  the hit prints `..., via the ANM_DMS_NAMES map` when the stem path fired; the
  skip-note names the mapped stem when one exists.
- The W97 engine-equivalence comment reworded per M-3: the drivers' Chara_Load casts
  are HARD-CODED per-map e_CharaIds (the opening's `Chara_Load(0, Chara_Cheryl, ...)`
  at **map0_s00_2.c:129** — the old ":121 loads Cheryl ... every driver loads the
  charas its DMS names" claim removed); the roster load is stated as a PoC-side
  heuristic; the opening's Cheryl is the DOCUMENTED LIMITATION (named by no corpus
  roster — CHRY/SRL appear in none of the 44 files — so glbs_chara/SRL.glb stays
  reachable via explicit `--chara` only).

## Gates — ALL GREEN (on the branch build)

| Gate | Result |
|---|---|
| `make -j2` | builds, **0 warnings** (`-Wall -Wextra`) |
| **ALES proof** | HALLWAY.DMS: `[cutscene] auto-actor ALES -> glbs_chara/AR.glb (the DMS roster's own chara load, via the ANM_DMS_NAMES map)`; `[anm-chara] glbs_chara/AR.glb: 'Alessa' (charaId 34), 20 joints`; `bind invariant max |dev| 0 m over 976 verts (PASS)`; `[anm-chara] DMS entry 'ALES' -> chara 'Alessa'` (the TRS pairing fires) |
| ARSI/ARIS (bonus, same map) | AMUSE2: `auto-actor ARSI -> glbs_chara/AR.glb ... via the ANM_DMS_NAMES map` + `DMS entry 'ARSI' -> chara 'Alessa'`; DWSTWY: `auto-actor ARIS -> ...` likewise |
| OPEN.DMS boot unchanged | `--glb glbs_all/THRFF03.glb --shot t=9 --cutscene OPEN.DMS`: PNG **md5 `ebdb203b809ae318aca8dd57f1b9e4ca` IDENTICAL before/after** (roster = HERO only; the only log diff is the output filename) |
| `python3 -I tools/tests/cutscene_mode_test.py` | **ALL PASS** (IDENTITY/ARMED/both NEGATIVE; the identity md5 = the same ebdb203b…) |
| `node tools/tests/t2_camtrack_drivers_test.mjs` | **3294 passed, 0 warns, 0 FAILS** — count UNCHANGED from the W98 battery (3294/0), so no baseline re-run was needed (refs self-regenerated per the manifest guard) |
| Extra check | no other test observes the auto-actor/pairing surface (grep of tools/tests: camtrack_dms_audit / corpus_coverage / w93g_worldobj_census touch no chara); dms_crosscheck.py not runnable here — needs `/home/z/my-project/sh1_assets/ANIM/OPEN.DMS` (absent in this sandbox; my change does not touch sh1_dms.c sampling) |

## Branch state

- Local branch `audit-v46/auto-actor-roster-map` = `a7c13b8` + `c2fdf63` (the fix commit).
- **Pushed: `* [new branch] audit-v46/auto-actor-roster-map -> audit-v46/auto-actor-roster-map`**
  (remote now at `c2fdf63ed330e64cdd5b11cf73b2a141f59a2b46`). NOTE: the brief said the
  empty branch existed on the remote at old main — at push time `git ls-remote` showed it
  **gone** (deleted since the brief), so the push was a clean CREATE (normal push, no
  force, nothing overwritten). No force-push performed at any point.
- Side effects of the session: the stale detached worktree `/home/z/tmp/v46fc3` (clean,
  at a7c13b8, created by an earlier attempt at this same branch) was removed to free disk
  (the rootfs hit 100% during commit); `/tmp/v46vac` (my first worktree attempt, outside
  the tool write-root) was removed and recreated at `/home/z/tmp/v46vac`.
