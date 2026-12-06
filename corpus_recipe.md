# W80 corpus recipe — the 493-room glbs_all expansion (verified, resumable)

Branch `w80-corpus` (this worktree). Shipped corpus stays untouched
(`glbs_v33/` 60 + `glbs_anim/` 28 + `glbs/` 4 = 92 files, 61 unique rooms:
the 28 `glbs_anim` rooms are all also in `glbs_v33`; `glbs/` adds SU0300).
`glbs_all/` = the remaining 432 rooms of the 493-IPD full corpus in
`/home/z/my-project/sh1_assets/BG` (493 IPDs + 694 TIMs + 11 PLMs + 2 BINs;
all 493 stems conform to the TAG+4hex room pattern, tags: THR 128, HU 58,
ER 58, SC 42, SU 40, SPU 33, SPR 32, RSR 27, RSU 23, HP 20, DR 17, APU 9,
DRU 6 — all 13 are real `_MAP_INFOS` map tags, no non-room IPDs).

## 1. THE VERIFIED EMISSION COMMAND

Tool: `tools/ipd2gltf.py` at origin/main (55044b7), run from this worktree.

```sh
python3 tools/ipd2gltf.py \
  --input /home/z/my-project/sh1_assets/BG \
  --search-roots /home/z/my-project/sh1_assets/TIM \
  --output glbs_all \
  --rooms <NAME>[,<NAME>...]
```

### Verification (byte-identity vs the shipped corpus, BIN chunk)

- `THRF9FD` — the briefing's exemplar — BIN chunk BYTE-IDENTICAL to
  `glbs_v33/THRF9FD.glb` with `--input <BG>` ALONE (no search roots):
  sha256 a4279664…efd8b3, 1680412 bytes, on the first candidate command.
- `ERFFFF` — BIN byte-identical the same way (389612 bytes).
- `DR01FE` — BIN byte-identical to `glbs_v33/DR01FE.glb` (1187456 bytes)
  only WITH the engine-TIM search root (its DWAVE → DR_WAVE.TIM payload);
  root = `sh1_assets/TIM` or the repo's `input/` — byte-identical from
  either (the overlapping TIMs are content-identical). This is the shipped
  corpus's own recipe: WORKLOG.md:395 —
  `python3 tools/ipd2gltf.py --input <ipd dir> --output <out> --search-roots <tim dir>`.
- Hence the expansion command above: it is the shipped corpus's option set
  (per the DR01FE proof + the WORKLOG recipe), and every emitted room keeps
  the full-BG mapLink roster (see §3).

### Documented deltas vs the STALE shipped BINs (why a few differ)

The shipped BINs are historical, heterogeneous artifacts (emitted
piecemeal across sessions; only the JSON extras were refreshed since —
WORKLOG W71 "92/92 GLBs refreshed ... BIN chunks byte-identical"). No
single option set reproduces every shipped BIN with the current tool:

1. THRF9FD under the TIM root GAINS its 27 leaf billboards (247 quads):
   the current tool auto-restores foliage from the real engine
   `TIM/BG_ETC.TIM` (v10 leaf-texture contract, "place the real
   BG_ETC.TIM in any search root ... to restore them" — the tool's
   documented, owner-prescribed behavior; the shipped THRF9FD predates it
   and has the anchors DROPPED, as does a BG-only emission).
2. SU0203 differs by +2 meshes/+1060 BIN bytes under ANY option set
   (tool-version drift in the stale shipped BIN; not options-related).
   Its SH1X JSON also shows two informational doc-string drifts
   (`render.quadBucket`, `userLight.dayModes`) present in all fresh
   emissions.
3. Rooms referencing engine-common textures (water `DR_WAVE.TIM`,
   billboards `BG_ETC.TIM`, TV/FIRE/... TIMs) need the TIM root; BG-only
   emissions of those rooms omit the waterRefract payload (a documented
   fidelity loss — "DR_WAVE.TIM not resolved — the live-tile payload
   omitted").

Decision: glbs_all rooms are ALL emitted with the TIM-root command above —
uniform, full-fidelity, canonical-recipe. `SU0203.TIM00` stays unresolved
(no TIM00 exists anywhere in the rip; same as shipped).

## 2. BATCH PROCEDURE (resumable; ~25 rooms per batch)

For batch N (rooms list in the per-batch log below):

1. Emit: the command above with `--rooms` = the batch's comma list
   (one invocation per batch).
2. Verify EVERY emitted GLB loads + renders (the loader smoke, briefing
   §4) — all-loadable before commit:
   `./fog_poc --glb glbs_all/<NAME>.glb --input input --shot t=0,file=/dev/null`
   (engine built with `make -j4`, clean). Exit 0 + "wrote /dev/null" = pass.
3. mapLink audit for the batch (see §3) — appended below.
4. `git add glbs_all corpus_recipe.md && git commit -m "corpus batch N: <rooms>" && git push` (branch w80-corpus).

Progress: batch log below. Remaining batches resume from the first room of
`glbs_all`-missing stems in `sh1_assets/BG` (alphabetical), skipping the 61
already-shipped rooms.

## 3. mapLink COVERAGE (the neighbor-IPD cliff)

`SH1X.mapLink.neighbors` is built from the INPUT-DIR ROSTER (all 493 IPD
stems — `ipd2gltf.py:8669` `input_room_names`, `_room_maplink` :2417): the
full-corpus input gives every room its maximal neighbor list. A neighbor
cell counts as a MAPLINK GAP when the adjacent grid cell `(chunkX+dx,
chunkZ+dz)` (same map tag, 8-neighborhood) has NO `.IPD` in the rip —
the "mapLink cliff class" (rooms at the edge of the extracted grid;
consumers probe `<tag><hex>.glb` at runtime and silently no-op, so a gap
only limits seamless neighbor streaming, never loading).

Per-batch gap lists: the "mapLink gaps" entries below.

## 4. BATCH LOG

(batch entries appended after every committed batch)
