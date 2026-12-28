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
stems — `ipd2gltf.py:10437` `input_room_names`, `_room_maplink` :3645): the
full-corpus input gives every room its maximal neighbor list. A neighbor
cell counts as a MAPLINK GAP when the adjacent grid cell `(chunkX+dx,
chunkZ+dz)` (same map tag, 8-neighborhood) has NO `.IPD` in the rip —
the "mapLink cliff class" (rooms at the edge of the extracted grid;
consumers probe `<tag><hex>.glb` at runtime and silently no-op, so a gap
only limits seamless neighbor streaming, never loading).

Per-batch gap lists: the "mapLink gaps" entries below.

## 4. BATCH LOG

(batch entries appended after every committed batch)

### Batch 1 — 24 rooms (2026-12-06T03:55:45Z)
rooms: APU0000 APU00FE APUFEFD APUFEFE APUFF00 APUFFFF DR0001 DR00FF DR0101 DR01FF DRFDFD DRFDFE DRFDFF DRFE00 DRFEFD DRFEFE DRFEFF DRFF01 DRFFFF DRU0000 DRU0001 DRU0200 DRUFF00 DRUFF01
emission: exit 0; smoke 24/24 load+render OK (fog_poc --shot t=0,file=/dev/null)
  [mapLink] batch 1: 100 missing neighbor cells across 24 rooms
  APU0000: 3 neighbors, 5 missing-cell(s): APUFF01(dx-1,dz+1), APU0001(dx+0,dz+1), APU01FF(dx+1,dz-1), APU0100(dx+1,dz+0), APU0101(dx+1,dz+1)
  APU00FE: 3 neighbors, 5 missing-cell(s): APUFFFD(dx-1,dz-1), APU00FD(dx+0,dz-1), APU01FD(dx+1,dz-1), APU01FE(dx+1,dz+0), APU01FF(dx+1,dz+1)
  APUFEFD: 2 neighbors, 6 missing-cell(s): APUFDFC(dx-1,dz-1), APUFDFD(dx-1,dz+0), APUFDFE(dx-1,dz+1), APUFEFC(dx+0,dz-1), APUFFFC(dx+1,dz-1), APUFFFD(dx+1,dz+0)
  APUFEFE: 3 neighbors, 5 missing-cell(s): APUFDFD(dx-1,dz-1), APUFDFE(dx-1,dz+0), APUFDFF(dx-1,dz+1), APUFEFF(dx+0,dz+1), APUFFFD(dx+1,dz-1)
  APUFF00: 3 neighbors, 5 missing-cell(s): APUFEFF(dx-1,dz-1), APUFE00(dx-1,dz+0), APUFE01(dx-1,dz+1), APUFF01(dx+0,dz+1), APU0001(dx+1,dz+1)
  APUFFFF: 6 neighbors, 2 missing-cell(s): APUFEFF(dx-1,dz+0), APUFE00(dx-1,dz+1)
  DR0001: 4 neighbors, 4 missing-cell(s): DRFF00(dx-1,dz-1), DRFF02(dx-1,dz+1), DR0002(dx+0,dz+1), DR0102(dx+1,dz+1)
  DR00FF: 5 neighbors, 3 missing-cell(s): DRFFFE(dx-1,dz-1), DRFF00(dx-1,dz+1), DR00FE(dx+0,dz-1)
  DR0101: 3 neighbors, 5 missing-cell(s): DR0002(dx-1,dz+1), DR0102(dx+0,dz+1), DR0200(dx+1,dz-1), DR0201(dx+1,dz+0), DR0202(dx+1,dz+1)
  DR01FF: 4 neighbors, 4 missing-cell(s): DR00FE(dx-1,dz-1), DR02FE(dx+1,dz-1), DR02FF(dx+1,dz+0), DR0200(dx+1,dz+1)
  DRFDFD: 3 neighbors, 5 missing-cell(s): DRFCFC(dx-1,dz-1), DRFCFD(dx-1,dz+0), DRFCFE(dx-1,dz+1), DRFDFC(dx+0,dz-1), DRFEFC(dx+1,dz-1)
  DRFDFE: 5 neighbors, 3 missing-cell(s): DRFCFD(dx-1,dz-1), DRFCFE(dx-1,dz+0), DRFCFF(dx-1,dz+1)
  DRFDFF: 5 neighbors, 3 missing-cell(s): DRFCFE(dx-1,dz-1), DRFCFF(dx-1,dz+0), DRFC00(dx-1,dz+1)
  DRFE00: 5 neighbors, 3 missing-cell(s): DRFD01(dx-1,dz+1), DRFE01(dx+0,dz+1), DRFF00(dx+1,dz+0)
  DRFEFD: 3 neighbors, 5 missing-cell(s): DRFDFC(dx-1,dz-1), DRFEFC(dx+0,dz-1), DRFFFC(dx+1,dz-1), DRFFFD(dx+1,dz+0), DRFFFE(dx+1,dz+1)
  DRFEFE: 6 neighbors, 2 missing-cell(s): DRFFFD(dx+1,dz-1), DRFFFE(dx+1,dz+0)
  DRFEFF: 6 neighbors, 2 missing-cell(s): DRFFFE(dx+1,dz-1), DRFF00(dx+1,dz+1)
  DRFF01: 3 neighbors, 5 missing-cell(s): DRFE01(dx-1,dz+0), DRFE02(dx-1,dz+1), DRFF00(dx+0,dz-1), DRFF02(dx+0,dz+1), DR0002(dx+1,dz+1)
  DRFFFF: 5 neighbors, 3 missing-cell(s): DRFFFE(dx+0,dz-1), DRFF00(dx+0,dz+1), DR00FE(dx+1,dz-1)
  DRU0000: 4 neighbors, 4 missing-cell(s): DRUFFFF(dx-1,dz-1), DRU00FF(dx+0,dz-1), DRU01FF(dx+1,dz-1), DRU0101(dx+1,dz+1)
  DRU0001: 4 neighbors, 4 missing-cell(s): DRUFF02(dx-1,dz+1), DRU0002(dx+0,dz+1), DRU0101(dx+1,dz+0), DRU0102(dx+1,dz+1)
  DRU0200: 1 neighbors, 7 missing-cell(s): DRU01FF(dx-1,dz-1), DRU0101(dx-1,dz+1), DRU02FF(dx+0,dz-1), DRU0201(dx+0,dz+1), DRU03FF(dx+1,dz-1), DRU0300(dx+1,dz+0), DRU0301(dx+1,dz+1)
  DRUFF00: 3 neighbors, 5 missing-cell(s): DRUFEFF(dx-1,dz-1), DRUFE00(dx-1,dz+0), DRUFE01(dx-1,dz+1), DRUFFFF(dx+0,dz-1), DRU00FF(dx+1,dz-1)
  DRUFF01: 3 neighbors, 5 missing-cell(s): DRUFE00(dx-1,dz-1), DRUFE01(dx-1,dz+0), DRUFE02(dx-1,dz+1), DRUFF02(dx+0,dz+1), DRU0002(dx+1,dz+1)

### Batch 2 — 24 rooms (2026-12-06T03:57:38Z)
rooms: ER0000 ER0001 ER00FC ER00FD ER00FF ER0100 ER0101 ER01FD ER01FF ER0200 ER02FD ER02FE ER02FF ER0300 ER03FE ER03FF ER0400 ER0402 ER04FD ER04FE ER04FF ERFB00 ERFBFC ERFBFD
emission: exit 0; smoke 24/24 load+render OK (fog_poc --shot t=0,file=/dev/null)
  [mapLink] batch 2: 42 missing neighbor cells across 24 rooms
  ER0001: 5 neighbors, 3 missing-cell(s): ERFF02(dx-1,dz+1), ER0002(dx+0,dz+1), ER0102(dx+1,dz+1)
  ER00FC: 5 neighbors, 3 missing-cell(s): ERFFFB(dx-1,dz-1), ER00FB(dx+0,dz-1), ER01FB(dx+1,dz-1)
  ER0101: 5 neighbors, 3 missing-cell(s): ER0002(dx-1,dz+1), ER0102(dx+0,dz+1), ER0202(dx+1,dz+1)
  ER02FD: 7 neighbors, 1 missing-cell(s): ER03FC(dx+1,dz-1)
  ER0400: 5 neighbors, 3 missing-cell(s): ER05FF(dx+1,dz-1), ER0500(dx+1,dz+0), ER0501(dx+1,dz+1)
  ER0402: 2 neighbors, 6 missing-cell(s): ER0302(dx-1,dz+0), ER0303(dx-1,dz+1), ER0403(dx+0,dz+1), ER0501(dx+1,dz-1), ER0502(dx+1,dz+0), ER0503(dx+1,dz+1)
  ER04FD: 3 neighbors, 5 missing-cell(s): ER03FC(dx-1,dz-1), ER04FC(dx+0,dz-1), ER05FC(dx+1,dz-1), ER05FD(dx+1,dz+0), ER05FE(dx+1,dz+1)
  ER04FE: 5 neighbors, 3 missing-cell(s): ER05FD(dx+1,dz-1), ER05FE(dx+1,dz+0), ER05FF(dx+1,dz+1)
  ER04FF: 5 neighbors, 3 missing-cell(s): ER05FE(dx+1,dz-1), ER05FF(dx+1,dz+0), ER0500(dx+1,dz+1)
  ERFB00: 4 neighbors, 4 missing-cell(s): ERFAFF(dx-1,dz-1), ERFA00(dx-1,dz+0), ERFA01(dx-1,dz+1), ERFB01(dx+0,dz+1)
  ERFBFC: 3 neighbors, 5 missing-cell(s): ERFAFB(dx-1,dz-1), ERFAFC(dx-1,dz+0), ERFAFD(dx-1,dz+1), ERFBFB(dx+0,dz-1), ERFCFB(dx+1,dz-1)
  ERFBFD: 5 neighbors, 3 missing-cell(s): ERFAFC(dx-1,dz-1), ERFAFD(dx-1,dz+0), ERFAFE(dx-1,dz+1)

  anomaly: ER0200 1 LONE triangle (VALIDATION: mesh 10 prim 6 — the OT per-quad semantics degrade to the per-triangle path for it; engine-degenerate class, GLB loads+renders, consumer contract note)
### Batch 3 — 24 rooms (2026-12-06T03:59:14Z)
rooms: ERFBFE ERFBFF ERFC00 ERFC01 ERFD00 ERFD01 ERFDFC ERFE00 ERFE01 ERFEFC ERFF00 ERFF01 ERFFFC ERFFFD ERFFFE HP0002 HP00FE HP0102 HP0202 HP0300 HP0301 HP0302 HP03FF HPFF00
emission: exit 0; smoke 24/24 load+render OK (fog_poc --shot t=0,file=/dev/null)
  [mapLink] batch 3: 63 missing neighbor cells across 24 rooms
  ERFBFE: 5 neighbors, 3 missing-cell(s): ERFAFD(dx-1,dz-1), ERFAFE(dx-1,dz+0), ERFAFF(dx-1,dz+1)
  ERFBFF: 5 neighbors, 3 missing-cell(s): ERFAFE(dx-1,dz-1), ERFAFF(dx-1,dz+0), ERFA00(dx-1,dz+1)
  ERFC00: 7 neighbors, 1 missing-cell(s): ERFB01(dx-1,dz+1)
  ERFC01: 4 neighbors, 4 missing-cell(s): ERFB01(dx-1,dz+0), ERFB02(dx-1,dz+1), ERFC02(dx+0,dz+1), ERFD02(dx+1,dz+1)
  ERFD01: 5 neighbors, 3 missing-cell(s): ERFC02(dx-1,dz+1), ERFD02(dx+0,dz+1), ERFE02(dx+1,dz+1)
  ERFDFC: 5 neighbors, 3 missing-cell(s): ERFCFB(dx-1,dz-1), ERFDFB(dx+0,dz-1), ERFEFB(dx+1,dz-1)
  ERFE01: 5 neighbors, 3 missing-cell(s): ERFD02(dx-1,dz+1), ERFE02(dx+0,dz+1), ERFF02(dx+1,dz+1)
  ERFEFC: 5 neighbors, 3 missing-cell(s): ERFDFB(dx-1,dz-1), ERFEFB(dx+0,dz-1), ERFFFB(dx+1,dz-1)
  ERFF01: 5 neighbors, 3 missing-cell(s): ERFE02(dx-1,dz+1), ERFF02(dx+0,dz+1), ER0002(dx+1,dz+1)
  ERFFFC: 5 neighbors, 3 missing-cell(s): ERFEFB(dx-1,dz-1), ERFFFB(dx+0,dz-1), ER00FB(dx+1,dz-1)
  HP0002: 4 neighbors, 4 missing-cell(s): HPFF01(dx-1,dz-1), HPFF02(dx-1,dz+0), HPFF03(dx-1,dz+1), HP0103(dx+1,dz+1)
  HP00FE: 3 neighbors, 5 missing-cell(s): HPFFFD(dx-1,dz-1), HPFFFE(dx-1,dz+0), HP00FD(dx+0,dz-1), HP01FD(dx+1,dz-1), HP01FE(dx+1,dz+0)
  HP0102: 6 neighbors, 2 missing-cell(s): HP0103(dx+0,dz+1), HP0203(dx+1,dz+1)
  HP0202: 5 neighbors, 3 missing-cell(s): HP0103(dx-1,dz+1), HP0203(dx+0,dz+1), HP0303(dx+1,dz+1)
  HP0300: 5 neighbors, 3 missing-cell(s): HP04FF(dx+1,dz-1), HP0400(dx+1,dz+0), HP0401(dx+1,dz+1)
  HP0301: 5 neighbors, 3 missing-cell(s): HP0400(dx+1,dz-1), HP0401(dx+1,dz+0), HP0402(dx+1,dz+1)
  HP0302: 3 neighbors, 5 missing-cell(s): HP0203(dx-1,dz+1), HP0303(dx+0,dz+1), HP0401(dx+1,dz-1), HP0402(dx+1,dz+0), HP0403(dx+1,dz+1)
  HP03FF: 3 neighbors, 5 missing-cell(s): HP02FE(dx-1,dz-1), HP03FE(dx+0,dz-1), HP04FE(dx+1,dz-1), HP04FF(dx+1,dz+0), HP0400(dx+1,dz+1)
  HPFF00: 4 neighbors, 4 missing-cell(s): HPFEFF(dx-1,dz-1), HPFE00(dx-1,dz+0), HPFE01(dx-1,dz+1), HPFF01(dx+0,dz+1)

### Batch 4 — 24 rooms (2026-12-06T04:00:21Z)
rooms: HPFFFF HU0000 HU0002 HU0003 HU00FC HU00FD HU00FE HU00FF HU0100 HU0101 HU0102 HU01FC HU01FD HU01FE HU0200 HU0201 HU0202 HU0203 HU02FC HU02FD HU02FE HU02FF HU0300 HU0301
emission: exit 0; smoke 24/24 load+render OK (fog_poc --shot t=0,file=/dev/null)
  [mapLink] batch 4: 27 missing neighbor cells across 24 rooms
  HPFFFF: 4 neighbors, 4 missing-cell(s): HPFEFE(dx-1,dz-1), HPFEFF(dx-1,dz+0), HPFE00(dx-1,dz+1), HPFFFE(dx+0,dz-1)
  HU0003: 5 neighbors, 3 missing-cell(s): HUFF04(dx-1,dz+1), HU0004(dx+0,dz+1), HU0104(dx+1,dz+1)
  HU00FC: 4 neighbors, 4 missing-cell(s): HUFFFB(dx-1,dz-1), HUFFFC(dx-1,dz+0), HU00FB(dx+0,dz-1), HU01FB(dx+1,dz-1)
  HU00FD: 7 neighbors, 1 missing-cell(s): HUFFFC(dx-1,dz-1)
  HU01FC: 5 neighbors, 3 missing-cell(s): HU00FB(dx-1,dz-1), HU01FB(dx+0,dz-1), HU02FB(dx+1,dz-1)
  HU0203: 5 neighbors, 3 missing-cell(s): HU0104(dx-1,dz+1), HU0204(dx+0,dz+1), HU0304(dx+1,dz+1)
  HU02FC: 5 neighbors, 3 missing-cell(s): HU01FB(dx-1,dz-1), HU02FB(dx+0,dz-1), HU03FB(dx+1,dz-1)
  HU0300: 5 neighbors, 3 missing-cell(s): HU04FF(dx+1,dz-1), HU0400(dx+1,dz+0), HU0401(dx+1,dz+1)
  HU0301: 5 neighbors, 3 missing-cell(s): HU0400(dx+1,dz-1), HU0401(dx+1,dz+0), HU0402(dx+1,dz+1)

### Batch 5 — 24 rooms (2026-12-06T04:02:04Z)
rooms: HU0302 HU0303 HU03FC HU03FD HU03FE HU03FF HUFC00 HUFC01 HUFC02 HUFCFC HUFCFD HUFCFE HUFCFF HUFD00 HUFD01 HUFD02 HUFDFD HUFDFE HUFDFF HUFE00 HUFE01 HUFE02 HUFEFD HUFEFE
emission: exit 0; smoke 24/24 load+render OK (fog_poc --shot t=0,file=/dev/null)
  [mapLink] batch 5: 59 missing neighbor cells across 24 rooms
  HU0302: 5 neighbors, 3 missing-cell(s): HU0401(dx+1,dz-1), HU0402(dx+1,dz+0), HU0403(dx+1,dz+1)
  HU0303: 3 neighbors, 5 missing-cell(s): HU0204(dx-1,dz+1), HU0304(dx+0,dz+1), HU0402(dx+1,dz-1), HU0403(dx+1,dz+0), HU0404(dx+1,dz+1)
  HU03FC: 3 neighbors, 5 missing-cell(s): HU02FB(dx-1,dz-1), HU03FB(dx+0,dz-1), HU04FB(dx+1,dz-1), HU04FC(dx+1,dz+0), HU04FD(dx+1,dz+1)
  HU03FD: 5 neighbors, 3 missing-cell(s): HU04FC(dx+1,dz-1), HU04FD(dx+1,dz+0), HU04FE(dx+1,dz+1)
  HU03FE: 5 neighbors, 3 missing-cell(s): HU04FD(dx+1,dz-1), HU04FE(dx+1,dz+0), HU04FF(dx+1,dz+1)
  HU03FF: 5 neighbors, 3 missing-cell(s): HU04FE(dx+1,dz-1), HU04FF(dx+1,dz+0), HU0400(dx+1,dz+1)
  HUFC00: 5 neighbors, 3 missing-cell(s): HUFBFF(dx-1,dz-1), HUFB00(dx-1,dz+0), HUFB01(dx-1,dz+1)
  HUFC01: 5 neighbors, 3 missing-cell(s): HUFB00(dx-1,dz-1), HUFB01(dx-1,dz+0), HUFB02(dx-1,dz+1)
  HUFC02: 3 neighbors, 5 missing-cell(s): HUFB01(dx-1,dz-1), HUFB02(dx-1,dz+0), HUFB03(dx-1,dz+1), HUFC03(dx+0,dz+1), HUFD03(dx+1,dz+1)
  HUFCFC: 2 neighbors, 6 missing-cell(s): HUFBFB(dx-1,dz-1), HUFBFC(dx-1,dz+0), HUFBFD(dx-1,dz+1), HUFCFB(dx+0,dz-1), HUFDFB(dx+1,dz-1), HUFDFC(dx+1,dz+0)
  HUFCFD: 4 neighbors, 4 missing-cell(s): HUFBFC(dx-1,dz-1), HUFBFD(dx-1,dz+0), HUFBFE(dx-1,dz+1), HUFDFC(dx+1,dz-1)
  HUFCFE: 5 neighbors, 3 missing-cell(s): HUFBFD(dx-1,dz-1), HUFBFE(dx-1,dz+0), HUFBFF(dx-1,dz+1)
  HUFCFF: 5 neighbors, 3 missing-cell(s): HUFBFE(dx-1,dz-1), HUFBFF(dx-1,dz+0), HUFB00(dx-1,dz+1)
  HUFD02: 5 neighbors, 3 missing-cell(s): HUFC03(dx-1,dz+1), HUFD03(dx+0,dz+1), HUFE03(dx+1,dz+1)
  HUFDFD: 6 neighbors, 2 missing-cell(s): HUFDFC(dx+0,dz-1), HUFEFC(dx+1,dz-1)
  HUFE02: 6 neighbors, 2 missing-cell(s): HUFD03(dx-1,dz+1), HUFE03(dx+0,dz+1)
  HUFEFD: 5 neighbors, 3 missing-cell(s): HUFDFC(dx-1,dz-1), HUFEFC(dx+0,dz-1), HUFFFC(dx+1,dz-1)

### Batch 6 — 24 rooms (2026-12-06T04:08:05Z)
rooms: HUFEFF HUFF00 HUFF01 HUFF02 HUFF03 HUFFFD HUFFFE HUFFFF RSR00FB RSR00FC RSR00FD RSR00FE RSR00FF RSR01FB RSR01FC RSR01FD RSR01FE RSR01FF RSRFBFF RSRFCFF RSRFD03 RSRFDFB RSRFDFC RSRFE00
emission: exit 0; smoke 24/24 load+render OK (fog_poc --shot t=0,file=/dev/null)
  [mapLink] batch 6: 67 missing neighbor cells across 24 rooms
  HUFF02: 7 neighbors, 1 missing-cell(s): HUFE03(dx-1,dz+1)
  HUFF03: 4 neighbors, 4 missing-cell(s): HUFE03(dx-1,dz+0), HUFE04(dx-1,dz+1), HUFF04(dx+0,dz+1), HU0004(dx+1,dz+1)
  HUFFFD: 6 neighbors, 2 missing-cell(s): HUFEFC(dx-1,dz-1), HUFFFC(dx+0,dz-1)
  RSR00FB: 5 neighbors, 3 missing-cell(s): RSRFFFA(dx-1,dz-1), RSR00FA(dx+0,dz-1), RSR01FA(dx+1,dz-1)
  RSR00FF: 6 neighbors, 2 missing-cell(s): RSR0000(dx+0,dz+1), RSR0100(dx+1,dz+1)
  RSR01FB: 3 neighbors, 5 missing-cell(s): RSR00FA(dx-1,dz-1), RSR01FA(dx+0,dz-1), RSR02FA(dx+1,dz-1), RSR02FB(dx+1,dz+0), RSR02FC(dx+1,dz+1)
  RSR01FC: 5 neighbors, 3 missing-cell(s): RSR02FB(dx+1,dz-1), RSR02FC(dx+1,dz+0), RSR02FD(dx+1,dz+1)
  RSR01FD: 5 neighbors, 3 missing-cell(s): RSR02FC(dx+1,dz-1), RSR02FD(dx+1,dz+0), RSR02FE(dx+1,dz+1)
  RSR01FE: 5 neighbors, 3 missing-cell(s): RSR02FD(dx+1,dz-1), RSR02FE(dx+1,dz+0), RSR02FF(dx+1,dz+1)
  RSR01FF: 3 neighbors, 5 missing-cell(s): RSR0000(dx-1,dz+1), RSR0100(dx+0,dz+1), RSR02FE(dx+1,dz-1), RSR02FF(dx+1,dz+0), RSR0200(dx+1,dz+1)
  RSRFBFF: 1 neighbors, 7 missing-cell(s): RSRFAFE(dx-1,dz-1), RSRFAFF(dx-1,dz+0), RSRFA00(dx-1,dz+1), RSRFBFE(dx+0,dz-1), RSRFB00(dx+0,dz+1), RSRFCFE(dx+1,dz-1), RSRFC00(dx+1,dz+1)
  RSRFCFF: 1 neighbors, 7 missing-cell(s): RSRFBFE(dx-1,dz-1), RSRFB00(dx-1,dz+1), RSRFCFE(dx+0,dz-1), RSRFC00(dx+0,dz+1), RSRFDFE(dx+1,dz-1), RSRFDFF(dx+1,dz+0), RSRFD00(dx+1,dz+1)
  RSRFD03: 0 neighbors, 8 missing-cell(s): RSRFC02(dx-1,dz-1), RSRFC03(dx-1,dz+0), RSRFC04(dx-1,dz+1), RSRFD02(dx+0,dz-1), RSRFD04(dx+0,dz+1), RSRFE02(dx+1,dz-1), RSRFE03(dx+1,dz+0), RSRFE04(dx+1,dz+1)
  RSRFDFB: 3 neighbors, 5 missing-cell(s): RSRFCFA(dx-1,dz-1), RSRFCFB(dx-1,dz+0), RSRFCFC(dx-1,dz+1), RSRFDFA(dx+0,dz-1), RSRFEFA(dx+1,dz-1)
  RSRFDFC: 4 neighbors, 4 missing-cell(s): RSRFCFB(dx-1,dz-1), RSRFCFC(dx-1,dz+0), RSRFCFD(dx-1,dz+1), RSRFDFD(dx+0,dz+1)
  RSRFE00: 3 neighbors, 5 missing-cell(s): RSRFDFF(dx-1,dz-1), RSRFD00(dx-1,dz+0), RSRFD01(dx-1,dz+1), RSRFE01(dx+0,dz+1), RSRFF01(dx+1,dz+1)

### Batch 7 — 24 rooms (2026-12-06T09:43:42Z)
rooms: RSRFEFB RSRFEFC RSRFEFD RSRFEFE RSRFEFF RSRFF00 RSRFFFB RSRFFFC RSRFFFD RSRFFFE RSRFFFF RSU01FF RSUFB00 RSUFB01 RSUFB02 RSUFB03 RSUFBFE RSUFBFF RSUFC00 RSUFC01 RSUFC02 RSUFC03 RSUFCFE RSUFD01
emission: exit 0; smoke 24/24 load+render OK (fog_poc --shot t=0,file=/dev/null)
  [mapLink] batch 7: 68 missing neighbor cells across 24 rooms
  RSRFEFB: 5 neighbors, 3 missing-cell(s): RSRFDFA(dx-1,dz-1), RSRFEFA(dx+0,dz-1), RSRFFFA(dx+1,dz-1)
  RSRFEFC: 7 neighbors, 1 missing-cell(s): RSRFDFD(dx-1,dz+1)
  RSRFEFD: 6 neighbors, 2 missing-cell(s): RSRFDFD(dx-1,dz+0), RSRFDFE(dx-1,dz+1)
  RSRFEFE: 5 neighbors, 3 missing-cell(s): RSRFDFD(dx-1,dz-1), RSRFDFE(dx-1,dz+0), RSRFDFF(dx-1,dz+1)
  RSRFEFF: 5 neighbors, 3 missing-cell(s): RSRFDFE(dx-1,dz-1), RSRFDFF(dx-1,dz+0), RSRFD00(dx-1,dz+1)
  RSRFF00: 4 neighbors, 4 missing-cell(s): RSRFE01(dx-1,dz+1), RSRFF01(dx+0,dz+1), RSR0000(dx+1,dz+0), RSR0001(dx+1,dz+1)
  RSRFFFB: 5 neighbors, 3 missing-cell(s): RSRFEFA(dx-1,dz-1), RSRFFFA(dx+0,dz-1), RSR00FA(dx+1,dz-1)
  RSRFFFF: 7 neighbors, 1 missing-cell(s): RSR0000(dx+1,dz+1)
  RSU01FF: 0 neighbors, 8 missing-cell(s): RSU00FE(dx-1,dz-1), RSU00FF(dx-1,dz+0), RSU0000(dx-1,dz+1), RSU01FE(dx+0,dz-1), RSU0100(dx+0,dz+1), RSU02FE(dx+1,dz-1), RSU02FF(dx+1,dz+0), RSU0200(dx+1,dz+1)
  RSUFB00: 4 neighbors, 4 missing-cell(s): RSUFAFF(dx-1,dz-1), RSUFA00(dx-1,dz+0), RSUFA01(dx-1,dz+1), RSUFCFF(dx+1,dz-1)
  RSUFB01: 5 neighbors, 3 missing-cell(s): RSUFA00(dx-1,dz-1), RSUFA01(dx-1,dz+0), RSUFA02(dx-1,dz+1)
  RSUFB02: 5 neighbors, 3 missing-cell(s): RSUFA01(dx-1,dz-1), RSUFA02(dx-1,dz+0), RSUFA03(dx-1,dz+1)
  RSUFB03: 3 neighbors, 5 missing-cell(s): RSUFA02(dx-1,dz-1), RSUFA03(dx-1,dz+0), RSUFA04(dx-1,dz+1), RSUFB04(dx+0,dz+1), RSUFC04(dx+1,dz+1)
  RSUFBFE: 2 neighbors, 6 missing-cell(s): RSUFAFD(dx-1,dz-1), RSUFAFE(dx-1,dz+0), RSUFAFF(dx-1,dz+1), RSUFBFD(dx+0,dz-1), RSUFCFD(dx+1,dz-1), RSUFCFF(dx+1,dz+1)
  RSUFBFF: 4 neighbors, 4 missing-cell(s): RSUFAFE(dx-1,dz-1), RSUFAFF(dx-1,dz+0), RSUFA00(dx-1,dz+1), RSUFCFF(dx+1,dz+0)
  RSUFC00: 5 neighbors, 3 missing-cell(s): RSUFCFF(dx+0,dz-1), RSUFDFF(dx+1,dz-1), RSUFD00(dx+1,dz+0)
  RSUFC01: 7 neighbors, 1 missing-cell(s): RSUFD00(dx+1,dz-1)
  RSUFC03: 5 neighbors, 3 missing-cell(s): RSUFB04(dx-1,dz+1), RSUFC04(dx+0,dz+1), RSUFD04(dx+1,dz+1)
  RSUFCFE: 3 neighbors, 5 missing-cell(s): RSUFBFD(dx-1,dz-1), RSUFCFD(dx+0,dz-1), RSUFCFF(dx+0,dz+1), RSUFDFD(dx+1,dz-1), RSUFDFF(dx+1,dz+1)
  RSUFD01: 5 neighbors, 3 missing-cell(s): RSUFD00(dx+0,dz-1), RSUFE00(dx+1,dz-1), RSUFE01(dx+1,dz+0)

  anomaly: RSRFEFE 2 PLM instances skipped (DIRT1, DIRT2 — pos group 5) + RSRFEFF 1 (DIRT2 — pos group 13): the referenced objects exist in NO library of the rip (RSR_GLB.PLM carries only DIRT1_NE..DIRT4_NE; the prefix-stage candidates DIRT1_NE..DIRT4_NE have different signatures, so the tool refuses to guess). ENGINE-AUTHENTIC skip, not a ripper gap: Lm_ModelFind (decomp src/bodyprog/gfx/materials.c:353-384, 0x80056CB4) resolves placed-object names by EXACT 8-byte compare — COMPARE_FILENAMES compares the two u32 words of u_Filename (include/decomp/types.h:89-91) after StringCopy's strncpy(.,.,8) (materials.c:386-391) — so "DIRT1" (DIRT1\0\0\0) never matches "DIRT1_NE" (DIRT1_NE); on a miss WorldMap_ModelLocationFind returns WorldModelLocation_None (src/bodyprog/world/map.c:571-576 global PLM, :641-651 chunk PLMs) and the instance is never spawned. Both rooms load+render (degraded = those dirt decals only). RSR01FE/RSRFFFE also contain DIRT strings but resolve cleanly (0 skipped).
  anomaly: RSU01FF FLOOR4_I carries the water-family s_ModelHeader flags (B0=0 B4=2 — the engine draws it through func_80059D50/func_80059E34, waterAdd additive CLUT glow); exported with the class contract in the material extras (NOT the standard path) — informational, load+render OK, 0 validation errors.

### Batch 8 — 24 rooms (2026-12-06, commit 0b188b3; log entry reconstructed 2026-12-07 by the W85 session — the batch-8 commit landed the GLBs + the ripper empty-cell fix with no recipe log entry)
rooms: RSUFD02 RSUFD03 RSUFDFE RSUFE02 RSUFE03 RSUFF02 RSUFF03 RSUFF05 RSUFF06 RSUFFFF SC0000 SC0001 SC0002 SC0003 SC00FE SC00FF SC0100 SC0101 SC0102 SC0103 SC01FF SC0200 SC0201 SC0202
emission: exit 0; re-emitted at the W85 session — all 24 GLBs BYTE-IDENTICAL to the committed files (deterministic); smoke re-verified: 22/24 load+render OK + 2 EXCLUDED (RSUFF05/RSUFF06, the zero-model anomaly below)
  [mapLink] batch 8: 66 missing neighbor cells across 24 rooms
  RSUFD02: 7 neighbors, 1 missing-cell(s): RSUFE01(dx+1,dz-1)
  RSUFD03: 5 neighbors, 3 missing-cell(s): RSUFC04(dx-1,dz+1), RSUFD04(dx+0,dz+1), RSUFE04(dx+1,dz+1)
  RSUFDFE: 1 neighbors, 7 missing-cell(s): RSUFCFD(dx-1,dz-1), RSUFCFF(dx-1,dz+1), RSUFDFD(dx+0,dz-1), RSUFDFF(dx+0,dz+1), RSUFEFD(dx+1,dz-1), RSUFEFE(dx+1,dz+0), RSUFEFF(dx+1,dz+1)
  RSUFE02: 6 neighbors, 2 missing-cell(s): RSUFE01(dx+0,dz-1), RSUFF01(dx+1,dz-1)
  RSUFE03: 5 neighbors, 3 missing-cell(s): RSUFD04(dx-1,dz+1), RSUFE04(dx+0,dz+1), RSUFF04(dx+1,dz+1)
  RSUFF02: 3 neighbors, 5 missing-cell(s): RSUFE01(dx-1,dz-1), RSUFF01(dx+0,dz-1), RSU0001(dx+1,dz-1), RSU0002(dx+1,dz+0), RSU0003(dx+1,dz+1)
  RSUFF03: 3 neighbors, 5 missing-cell(s): RSUFE04(dx-1,dz+1), RSUFF04(dx+0,dz+1), RSU0002(dx+1,dz-1), RSU0003(dx+1,dz+0), RSU0004(dx+1,dz+1)
  RSUFF05: 1 neighbors, 7 missing-cell(s): RSUFE04(dx-1,dz-1), RSUFE05(dx-1,dz+0), RSUFE06(dx-1,dz+1), RSUFF04(dx+0,dz-1), RSU0004(dx+1,dz-1), RSU0005(dx+1,dz+0), RSU0006(dx+1,dz+1)
  RSUFF06: 1 neighbors, 7 missing-cell(s): RSUFE05(dx-1,dz-1), RSUFE06(dx-1,dz+0), RSUFE07(dx-1,dz+1), RSUFF07(dx+0,dz+1), RSU0005(dx+1,dz-1), RSU0006(dx+1,dz+0), RSU0007(dx+1,dz+1)
  RSUFFFF: 0 neighbors, 8 missing-cell(s): RSUFEFE(dx-1,dz-1), RSUFEFF(dx-1,dz+0), RSUFE00(dx-1,dz+1), RSUFFFE(dx+0,dz-1), RSUFF00(dx+0,dz+1), RSU00FE(dx+1,dz-1), RSU00FF(dx+1,dz+0), RSU0000(dx+1,dz+1)
  SC0002: 7 neighbors, 1 missing-cell(s): SCFF03(dx-1,dz+1)
  SC0003: 5 neighbors, 3 missing-cell(s): SCFF03(dx-1,dz+0), SC0004(dx+0,dz+1), SC0104(dx+1,dz+1)
  SC00FE: 4 neighbors, 4 missing-cell(s): SCFFFD(dx-1,dz-1), SC00FD(dx+0,dz-1), SC01FD(dx+1,dz-1), SC01FE(dx+1,dz+0)
  SC00FF: 7 neighbors, 1 missing-cell(s): SC01FE(dx+1,dz-1)
  SC0100: 7 neighbors, 1 missing-cell(s): SC02FF(dx+1,dz-1)
  SC0103: 5 neighbors, 3 missing-cell(s): SC0004(dx-1,dz+1), SC0104(dx+0,dz+1), SC0204(dx+1,dz+1)
  SC01FF: 5 neighbors, 3 missing-cell(s): SC01FE(dx+0,dz-1), SC02FE(dx+1,dz-1), SC02FF(dx+1,dz+0)
  SC0200: 6 neighbors, 2 missing-cell(s): SC02FF(dx+0,dz-1), SC03FF(dx+1,dz-1)

  anomaly: RSUFF05/RSUFF06 are ZERO-MODEL IPDs (modelInfoCount == modelBufferCount == modelOrderSize == 0 — s_IpdHeader include/bodyprog/formats/ipd.h:168-170) with ZERO PLM objects: authentic RSU grid filler cells the engine loads and draws NOTHING for (WorldMap_ChunkInit map.c:659-702, 0x80042C3C loads the chunk with NO model-count gate; WorldMap_Draw's model walk map.c:1348/0x80044090 iterates modelOrder, which is empty, zero times). They stay in glbs_all as the authentic empty cells; the batch-8 ripper fix (tools/ipd2gltf.py v51 empty-cell branch) emits ONE identity root node so the GLB passes the loader's "no scene nodes" gate. W149 (audit/w149-rsu-boot): the consumer loader's NEXT gate — "GLB has no drawable meshes" (src/sh1_sh1x_ot.c, the v43 E-03-3 quiet contract) — died with the boot ("fog_poc --glb RSUFF05.glb --cutscene RSU" exited before the walk could start, killing the RSU cutscene voicelines), so scene_load_glb_q now ACCEPTS a NODEFUL-but-meshless GLB verbatim to the engine's own law (the zero-model chunk loads and WorldMap_Draw iterates zero times): the room boots with itemCount 0 and draws nothing, and a meshless mapLink NEIGHBOR still merges nothing (scene_merge's itemCount<=0 silent no-op — its fields now freed). EXCLUDED from the smoke-all-loadable contract (no geometry exists to emit; fabricating a mesh would be a fidelity lie). The rip's third zero-model IPD, ER02FC, is shipped (glbs_v33) and passes the smoke — its drawable geometry is its 4 PLM object types (REAL_HID/URA_HIDE/UNDER_HI/BABY_HID).
  anomaly: SC0100/SC0103 reference texture TIM00 (no TIM00 exists anywhere in the rip — the same class as the shipped SU0203.TIM00); informational, 0 validation errors, both load+render OK.

### Batch 9 — 24 rooms (2026-12-07T00:36:27Z)
rooms: SC0203 SC0300 SC0301 SC0302 SC0303 SC0304 SCFC00 SCFC01 SCFC02 SCFC03 SCFCFE SCFD01 SCFD02 SCFD03 SCFDFE SCFE01 SCFE02 SCFE03 SCFEFE SCFEFF SCFF00 SCFF01 SCFF02 SCFF04
emission: exit 0; smoke 24/24 load+render OK (fog_poc --shot t=0,file=/dev/null)
  [mapLink] batch 9: 70 missing neighbor cells across 24 rooms
  SC0203: 6 neighbors, 2 missing-cell(s): SC0104(dx-1,dz+1), SC0204(dx+0,dz+1)
  SC0300: 3 neighbors, 5 missing-cell(s): SC02FF(dx-1,dz-1), SC03FF(dx+0,dz-1), SC04FF(dx+1,dz-1), SC0400(dx+1,dz+0), SC0401(dx+1,dz+1)
  SC0301: 5 neighbors, 3 missing-cell(s): SC0400(dx+1,dz-1), SC0401(dx+1,dz+0), SC0402(dx+1,dz+1)
  SC0302: 5 neighbors, 3 missing-cell(s): SC0401(dx+1,dz-1), SC0402(dx+1,dz+0), SC0403(dx+1,dz+1)
  SC0303: 4 neighbors, 4 missing-cell(s): SC0204(dx-1,dz+1), SC0402(dx+1,dz-1), SC0403(dx+1,dz+0), SC0404(dx+1,dz+1)
  SC0304: 2 neighbors, 6 missing-cell(s): SC0204(dx-1,dz+0), SC0205(dx-1,dz+1), SC0305(dx+0,dz+1), SC0403(dx+1,dz-1), SC0404(dx+1,dz+0), SC0405(dx+1,dz+1)
  SCFC00: 3 neighbors, 5 missing-cell(s): SCFBFF(dx-1,dz-1), SCFB00(dx-1,dz+0), SCFB01(dx-1,dz+1), SCFCFF(dx+0,dz-1), SCFDFF(dx+1,dz-1)
  SCFC01: 5 neighbors, 3 missing-cell(s): SCFB00(dx-1,dz-1), SCFB01(dx-1,dz+0), SCFB02(dx-1,dz+1)
  SCFC02: 5 neighbors, 3 missing-cell(s): SCFB01(dx-1,dz-1), SCFB02(dx-1,dz+0), SCFB03(dx-1,dz+1)
  SCFC03: 3 neighbors, 5 missing-cell(s): SCFB02(dx-1,dz-1), SCFB03(dx-1,dz+0), SCFB04(dx-1,dz+1), SCFC04(dx+0,dz+1), SCFD04(dx+1,dz+1)
  SCFCFE: 1 neighbors, 7 missing-cell(s): SCFBFD(dx-1,dz-1), SCFBFE(dx-1,dz+0), SCFBFF(dx-1,dz+1), SCFCFD(dx+0,dz-1), SCFCFF(dx+0,dz+1), SCFDFD(dx+1,dz-1), SCFDFF(dx+1,dz+1)
  SCFD03: 5 neighbors, 3 missing-cell(s): SCFC04(dx-1,dz+1), SCFD04(dx+0,dz+1), SCFE04(dx+1,dz+1)
  SCFDFE: 3 neighbors, 5 missing-cell(s): SCFCFD(dx-1,dz-1), SCFCFF(dx-1,dz+1), SCFDFD(dx+0,dz-1), SCFDFF(dx+0,dz+1), SCFEFD(dx+1,dz-1)
  SCFE02: 7 neighbors, 1 missing-cell(s): SCFF03(dx+1,dz+1)
  SCFE03: 5 neighbors, 3 missing-cell(s): SCFD04(dx-1,dz+1), SCFE04(dx+0,dz+1), SCFF03(dx+1,dz+0)
  SCFEFE: 4 neighbors, 4 missing-cell(s): SCFDFD(dx-1,dz-1), SCFDFF(dx-1,dz+1), SCFEFD(dx+0,dz-1), SCFFFD(dx+1,dz-1)
  SCFEFF: 7 neighbors, 1 missing-cell(s): SCFDFF(dx-1,dz+0)
  SCFF02: 7 neighbors, 1 missing-cell(s): SCFF03(dx+0,dz+1)
  SCFF04: 2 neighbors, 6 missing-cell(s): SCFE04(dx-1,dz+0), SCFE05(dx-1,dz+1), SCFF03(dx+0,dz-1), SCFF05(dx+0,dz+1), SC0004(dx+1,dz+0), SC0005(dx+1,dz+1)

  anomaly: SC0203/SC0302/SCFC00/SCFC03/SCFE02/SCFE03/SCFF01 reference texture TIM00 (no TIM00 exists anywhere in the rip — the same class as the shipped SU0203.TIM00); informational, 0 validation errors, all load+render OK.

### Batch 10 — 24 rooms (2026-12-07T00:42:02Z)
rooms: SCFFFE SCFFFF SPR0000 SPR0001 SPR0002 SPR00FD SPR00FE SPR00FF SPR03FF SPRFA00 SPRFA02 SPRFAFF SPRFB00 SPRFBFF SPRFC00 SPRFC02 SPRFCFD SPRFCFE SPRFCFF SPRFD00 SPRFD02 SPRFDFD SPRFDFE SPRFDFF
emission: exit 0; smoke 24/24 load+render OK (fog_poc --shot t=0,file=/dev/null)
  [mapLink] batch 10: 87 missing neighbor cells across 24 rooms
  SCFFFE: 5 neighbors, 3 missing-cell(s): SCFEFD(dx-1,dz-1), SCFFFD(dx+0,dz-1), SC00FD(dx+1,dz-1)
  SPR0000: 5 neighbors, 3 missing-cell(s): SPR01FF(dx+1,dz-1), SPR0100(dx+1,dz+0), SPR0101(dx+1,dz+1)
  SPR0001: 5 neighbors, 3 missing-cell(s): SPR0100(dx+1,dz-1), SPR0101(dx+1,dz+0), SPR0102(dx+1,dz+1)
  SPR0002: 3 neighbors, 5 missing-cell(s): SPRFF03(dx-1,dz+1), SPR0003(dx+0,dz+1), SPR0101(dx+1,dz-1), SPR0102(dx+1,dz+0), SPR0103(dx+1,dz+1)
  SPR00FD: 3 neighbors, 5 missing-cell(s): SPRFFFC(dx-1,dz-1), SPR00FC(dx+0,dz-1), SPR01FC(dx+1,dz-1), SPR01FD(dx+1,dz+0), SPR01FE(dx+1,dz+1)
  SPR00FE: 5 neighbors, 3 missing-cell(s): SPR01FD(dx+1,dz-1), SPR01FE(dx+1,dz+0), SPR01FF(dx+1,dz+1)
  SPR00FF: 5 neighbors, 3 missing-cell(s): SPR01FE(dx+1,dz-1), SPR01FF(dx+1,dz+0), SPR0100(dx+1,dz+1)
  SPR03FF: 0 neighbors, 8 missing-cell(s): SPR02FE(dx-1,dz-1), SPR02FF(dx-1,dz+0), SPR0200(dx-1,dz+1), SPR03FE(dx+0,dz-1), SPR0300(dx+0,dz+1), SPR04FE(dx+1,dz-1), SPR04FF(dx+1,dz+0), SPR0400(dx+1,dz+1)
  SPRFA00: 3 neighbors, 5 missing-cell(s): SPRF9FF(dx-1,dz-1), SPRF900(dx-1,dz+0), SPRF901(dx-1,dz+1), SPRFA01(dx+0,dz+1), SPRFB01(dx+1,dz+1)
  SPRFA02: 0 neighbors, 8 missing-cell(s): SPRF901(dx-1,dz-1), SPRF902(dx-1,dz+0), SPRF903(dx-1,dz+1), SPRFA01(dx+0,dz-1), SPRFA03(dx+0,dz+1), SPRFB01(dx+1,dz-1), SPRFB02(dx+1,dz+0), SPRFB03(dx+1,dz+1)
  SPRFAFF: 3 neighbors, 5 missing-cell(s): SPRF9FE(dx-1,dz-1), SPRF9FF(dx-1,dz+0), SPRF900(dx-1,dz+1), SPRFAFE(dx+0,dz-1), SPRFBFE(dx+1,dz-1)
  SPRFB00: 5 neighbors, 3 missing-cell(s): SPRFA01(dx-1,dz+1), SPRFB01(dx+0,dz+1), SPRFC01(dx+1,dz+1)
  SPRFBFF: 6 neighbors, 2 missing-cell(s): SPRFAFE(dx-1,dz-1), SPRFBFE(dx+0,dz-1)
  SPRFC00: 5 neighbors, 3 missing-cell(s): SPRFB01(dx-1,dz+1), SPRFC01(dx+0,dz+1), SPRFD01(dx+1,dz+1)
  SPRFC02: 1 neighbors, 7 missing-cell(s): SPRFB01(dx-1,dz-1), SPRFB02(dx-1,dz+0), SPRFB03(dx-1,dz+1), SPRFC01(dx+0,dz-1), SPRFC03(dx+0,dz+1), SPRFD01(dx+1,dz-1), SPRFD03(dx+1,dz+1)
  SPRFCFD: 3 neighbors, 5 missing-cell(s): SPRFBFC(dx-1,dz-1), SPRFBFD(dx-1,dz+0), SPRFBFE(dx-1,dz+1), SPRFCFC(dx+0,dz-1), SPRFDFC(dx+1,dz-1)
  SPRFCFE: 6 neighbors, 2 missing-cell(s): SPRFBFD(dx-1,dz-1), SPRFBFE(dx-1,dz+0)
  SPRFCFF: 7 neighbors, 1 missing-cell(s): SPRFBFE(dx-1,dz-1)
  SPRFD00: 5 neighbors, 3 missing-cell(s): SPRFC01(dx-1,dz+1), SPRFD01(dx+0,dz+1), SPRFE01(dx+1,dz+1)
  SPRFD02: 1 neighbors, 7 missing-cell(s): SPRFC01(dx-1,dz-1), SPRFC03(dx-1,dz+1), SPRFD01(dx+0,dz-1), SPRFD03(dx+0,dz+1), SPRFE01(dx+1,dz-1), SPRFE02(dx+1,dz+0), SPRFE03(dx+1,dz+1)
  SPRFDFD: 5 neighbors, 3 missing-cell(s): SPRFCFC(dx-1,dz-1), SPRFDFC(dx+0,dz-1), SPRFEFC(dx+1,dz-1)

### Batch 11 — 24 rooms (2026-12-07T00:50:47Z)
rooms: SPRFE00 SPRFEFD SPRFEFE SPRFEFF SPRFF00 SPRFF01 SPRFF02 SPRFFFD SPRFFFE SPRFFFF SPU0000 SPU0001 SPU0002 SPU00FF SPU0101 SPU0203 SPU02FD SPU0303 SPU03FF SPU05FF SPUFA02 SPUFC00 SPUFC02 SPUFCFD
emission: exit 0; smoke 24/24 load+render OK (fog_poc --shot t=0,file=/dev/null)
  [mapLink] batch 11: 92 missing neighbor cells across 24 rooms
  SPRFE00: 6 neighbors, 2 missing-cell(s): SPRFD01(dx-1,dz+1), SPRFE01(dx+0,dz+1)
  SPRFEFD: 5 neighbors, 3 missing-cell(s): SPRFDFC(dx-1,dz-1), SPRFEFC(dx+0,dz-1), SPRFFFC(dx+1,dz-1)
  SPRFF00: 7 neighbors, 1 missing-cell(s): SPRFE01(dx-1,dz+1)
  SPRFF01: 6 neighbors, 2 missing-cell(s): SPRFE01(dx-1,dz+0), SPRFE02(dx-1,dz+1)
  SPRFF02: 3 neighbors, 5 missing-cell(s): SPRFE01(dx-1,dz-1), SPRFE02(dx-1,dz+0), SPRFE03(dx-1,dz+1), SPRFF03(dx+0,dz+1), SPR0003(dx+1,dz+1)
  SPRFFFD: 5 neighbors, 3 missing-cell(s): SPRFEFC(dx-1,dz-1), SPRFFFC(dx+0,dz-1), SPR00FC(dx+1,dz-1)
  SPU0000: 7 neighbors, 1 missing-cell(s): SPU01FF(dx+1,dz-1)
  SPU0001: 7 neighbors, 1 missing-cell(s): SPU0102(dx+1,dz+1)
  SPU0002: 4 neighbors, 4 missing-cell(s): SPUFF03(dx-1,dz+1), SPU0003(dx+0,dz+1), SPU0102(dx+1,dz+0), SPU0103(dx+1,dz+1)
  SPU00FF: 4 neighbors, 4 missing-cell(s): SPUFFFE(dx-1,dz-1), SPU00FE(dx+0,dz-1), SPU01FE(dx+1,dz-1), SPU01FF(dx+1,dz+0)
  SPU0101: 4 neighbors, 4 missing-cell(s): SPU0102(dx+0,dz+1), SPU0200(dx+1,dz-1), SPU0201(dx+1,dz+0), SPU0202(dx+1,dz+1)
  SPU0203: 1 neighbors, 7 missing-cell(s): SPU0102(dx-1,dz-1), SPU0103(dx-1,dz+0), SPU0104(dx-1,dz+1), SPU0202(dx+0,dz-1), SPU0204(dx+0,dz+1), SPU0302(dx+1,dz-1), SPU0304(dx+1,dz+1)
  SPU02FD: 1 neighbors, 7 missing-cell(s): SPU01FC(dx-1,dz-1), SPU01FD(dx-1,dz+0), SPU01FE(dx-1,dz+1), SPU02FC(dx+0,dz-1), SPU02FE(dx+0,dz+1), SPU03FC(dx+1,dz-1), SPU03FE(dx+1,dz+1)
  SPU0303: 1 neighbors, 7 missing-cell(s): SPU0202(dx-1,dz-1), SPU0204(dx-1,dz+1), SPU0302(dx+0,dz-1), SPU0304(dx+0,dz+1), SPU0402(dx+1,dz-1), SPU0403(dx+1,dz+0), SPU0404(dx+1,dz+1)
  SPU03FF: 0 neighbors, 8 missing-cell(s): SPU02FE(dx-1,dz-1), SPU02FF(dx-1,dz+0), SPU0200(dx-1,dz+1), SPU03FE(dx+0,dz-1), SPU0300(dx+0,dz+1), SPU04FE(dx+1,dz-1), SPU04FF(dx+1,dz+0), SPU0400(dx+1,dz+1)
  SPU05FF: 0 neighbors, 8 missing-cell(s): SPU04FE(dx-1,dz-1), SPU04FF(dx-1,dz+0), SPU0400(dx-1,dz+1), SPU05FE(dx+0,dz-1), SPU0500(dx+0,dz+1), SPU06FE(dx+1,dz-1), SPU06FF(dx+1,dz+0), SPU0600(dx+1,dz+1)
  SPUFA02: 0 neighbors, 8 missing-cell(s): SPUF901(dx-1,dz-1), SPUF902(dx-1,dz+0), SPUF903(dx-1,dz+1), SPUFA01(dx+0,dz-1), SPUFA03(dx+0,dz+1), SPUFB01(dx+1,dz-1), SPUFB02(dx+1,dz+0), SPUFB03(dx+1,dz+1)
  SPUFC00: 3 neighbors, 5 missing-cell(s): SPUFBFF(dx-1,dz-1), SPUFB00(dx-1,dz+0), SPUFB01(dx-1,dz+1), SPUFC01(dx+0,dz+1), SPUFD01(dx+1,dz+1)
  SPUFC02: 1 neighbors, 7 missing-cell(s): SPUFB01(dx-1,dz-1), SPUFB02(dx-1,dz+0), SPUFB03(dx-1,dz+1), SPUFC01(dx+0,dz-1), SPUFC03(dx+0,dz+1), SPUFD01(dx+1,dz-1), SPUFD03(dx+1,dz+1)
  SPUFCFD: 3 neighbors, 5 missing-cell(s): SPUFBFC(dx-1,dz-1), SPUFBFD(dx-1,dz+0), SPUFBFE(dx-1,dz+1), SPUFCFC(dx+0,dz-1), SPUFDFC(dx+1,dz-1)
  anomaly: SPRFEFE 5 PLM instances skipped (PIPE3 — pos groups 10/12/16/18), export marked DEGRADED by the ripper. ENGINE-AUTHENTIC skip, not a ripper gap: the PIPE3 modelInfo isExternal=1 (SH1X modelInfos), so WorldMap_ModelLinkObjectLists (map.c:1262-1290, 0x80043E50) resolves it ONLY against the external array = [&g_WorldMapWork.globalPlm.lmHdr], count 1 (WorldMap_ChunkInit map.c:698-700 -> WorldMap_ChunkPropertiesSet map.c:1184) — for an SPR room that is the area global SPR_GLB.PLM (MAP_INFOS map_info.c:519 FILE_BG_SPR_GLB_PLM), which carries PIPE1/PIPE2 but NO "PIPE3" (exact 8-byte COMPARE_FILENAMES, LmHeader_ModelHeaderSearch map.c:1292-1311). The 4 candidates the ripper found (EMB:SPRFDFD, EMB:SPU03FF, EMB:SPUFD04, EMB:SPUFDFD — 3 distinct signatures) live in OTHER rooms embedded libraries, which the engine never searches for an external reference; the ripper refuses to guess (conservative) and the skipped instances match hardware (modelHdr NULL -> WorldMap_Draw map.c:1408-1412 skips the instance). Room loads+renders (degraded = those 5 pipe props only).
  anomaly: SPU05FF references texture TIM00 (no TIM00 exists anywhere in the rip — the same class as the shipped SU0203.TIM00); informational, 0 validation errors, load+render OK.

### Batch 12 — 24 rooms (commit 88b0ed9; log entry reconstructed 2026-12-07T04:31Z by the W86 session — the batch-12 commit landed the GLBs with no recipe log entry, per the batch-8 precedent f1fa766)
rooms: SPUFCFE SPUFCFF SPUFD00 SPUFD02 SPUFD04 SPUFD05 SPUFDFD SPUFDFE SPUFDFF SPUFE00 SPUFEFF SPUFF00 SPUFF01 SPUFF02 SPUFFFF SU0000 SU0002 SU0003 SU00FE SU0100 SU0101 SU0102 SU0103 SU01FF
emission: exit 0; re-emitted at the W86 session — all 24 GLBs BYTE-IDENTICAL to the committed files (deterministic, cmp 24/24); smoke re-verified 24/24 load+render OK (fog_poc --shot t=0,file=/dev/null)
  [mapLink] batch 12: 66 missing neighbor cells across 24 rooms
  SPUFCFE: 5 neighbors, 3 missing-cell(s): SPUFBFD(dx-1,dz-1), SPUFBFE(dx-1,dz+0), SPUFBFF(dx-1,dz+1)
  SPUFCFF: 5 neighbors, 3 missing-cell(s): SPUFBFE(dx-1,dz-1), SPUFBFF(dx-1,dz+0), SPUFB00(dx-1,dz+1)
  SPUFD00: 5 neighbors, 3 missing-cell(s): SPUFC01(dx-1,dz+1), SPUFD01(dx+0,dz+1), SPUFE01(dx+1,dz+1)
  SPUFD02: 1 neighbors, 7 missing-cell(s): SPUFC01(dx-1,dz-1), SPUFC03(dx-1,dz+1), SPUFD01(dx+0,dz-1), SPUFD03(dx+0,dz+1), SPUFE01(dx+1,dz-1), SPUFE02(dx+1,dz+0), SPUFE03(dx+1,dz+1)
  SPUFD04: 1 neighbors, 7 missing-cell(s): SPUFC03(dx-1,dz-1), SPUFC04(dx-1,dz+0), SPUFC05(dx-1,dz+1), SPUFD03(dx+0,dz-1), SPUFE03(dx+1,dz-1), SPUFE04(dx+1,dz+0), SPUFE05(dx+1,dz+1)
  SPUFD05: 1 neighbors, 7 missing-cell(s): SPUFC04(dx-1,dz-1), SPUFC05(dx-1,dz+0), SPUFC06(dx-1,dz+1), SPUFD06(dx+0,dz+1), SPUFE04(dx+1,dz-1), SPUFE05(dx+1,dz+0), SPUFE06(dx+1,dz+1)
  SPUFDFD: 3 neighbors, 5 missing-cell(s): SPUFCFC(dx-1,dz-1), SPUFDFC(dx+0,dz-1), SPUFEFC(dx+1,dz-1), SPUFEFD(dx+1,dz+0), SPUFEFE(dx+1,dz+1)
  SPUFDFE: 6 neighbors, 2 missing-cell(s): SPUFEFD(dx+1,dz-1), SPUFEFE(dx+1,dz+0)
  SPUFDFF: 7 neighbors, 1 missing-cell(s): SPUFEFE(dx+1,dz-1)
  SPUFE00: 6 neighbors, 2 missing-cell(s): SPUFD01(dx-1,dz+1), SPUFE01(dx+0,dz+1)
  SPUFEFF: 6 neighbors, 2 missing-cell(s): SPUFEFE(dx+0,dz-1), SPUFFFE(dx+1,dz-1)
  SPUFF00: 7 neighbors, 1 missing-cell(s): SPUFE01(dx-1,dz+1)
  SPUFF01: 6 neighbors, 2 missing-cell(s): SPUFE01(dx-1,dz+0), SPUFE02(dx-1,dz+1)
  SPUFF02: 3 neighbors, 5 missing-cell(s): SPUFE01(dx-1,dz-1), SPUFE02(dx-1,dz+0), SPUFE03(dx-1,dz+1), SPUFF03(dx+0,dz+1), SPU0003(dx+1,dz+1)
  SPUFFFF: 5 neighbors, 3 missing-cell(s): SPUFEFE(dx-1,dz-1), SPUFFFE(dx+0,dz-1), SPU00FE(dx+1,dz-1)
  SU0002: 7 neighbors, 1 missing-cell(s): SUFF03(dx-1,dz+1)
  SU0003: 5 neighbors, 3 missing-cell(s): SUFF03(dx-1,dz+0), SU0004(dx+0,dz+1), SU0104(dx+1,dz+1)
  SU00FE: 5 neighbors, 3 missing-cell(s): SUFFFD(dx-1,dz-1), SU00FD(dx+0,dz-1), SU01FD(dx+1,dz-1)
  SU0100: 7 neighbors, 1 missing-cell(s): SU02FF(dx+1,dz-1)
  SU0103: 5 neighbors, 3 missing-cell(s): SU0004(dx-1,dz+1), SU0104(dx+0,dz+1), SU0204(dx+1,dz+1)
  SU01FF: 6 neighbors, 2 missing-cell(s): SU02FE(dx+1,dz-1), SU02FF(dx+1,dz+0)
  note: SPUFD01/SPUFD03 have NO .IPD in the rip (authentic missing SPU grid cells — they appear as the mapLink gaps of their neighbors, never as rooms); the commit message named only the first five rooms (SPUFCFE/SPUFCFF/SPUFD00/SPUFD02/SPUFD04) but the commit itself added all 24 listed here.
  anomaly: SU0003/SU00FE/SU0100/SU0103 reference texture TIM00 (no TIM00 exists anywhere in the rip — the same class as the shipped SU0203.TIM00); informational, 0 validation errors, all load+render OK.

### Batch 13 — 24 rooms (2026-12-07T04:31:38Z)
rooms: SU0200 SU0201 SU0202 SU0301 SU0302 SU0303 SU0304 SUFC00 SUFC01 SUFC02 SUFC03 SUFD00 SUFD01 SUFD02 SUFD03 SUFE01 SUFE02 SUFE03 SUFEFF SUFF00 SUFF01 SUFF02 SUFF04 THR0000
emission: exit 0; smoke 24/24 load+render OK (fog_poc --shot t=0,file=/dev/null)
  [mapLink] batch 13: 53 missing neighbor cells across 24 rooms
  SU0200: 6 neighbors, 2 missing-cell(s): SU02FF(dx+0,dz-1), SU03FF(dx+1,dz-1)
  SU0301: 5 neighbors, 3 missing-cell(s): SU0400(dx+1,dz-1), SU0401(dx+1,dz+0), SU0402(dx+1,dz+1)
  SU0302: 5 neighbors, 3 missing-cell(s): SU0401(dx+1,dz-1), SU0402(dx+1,dz+0), SU0403(dx+1,dz+1)
  SU0303: 4 neighbors, 4 missing-cell(s): SU0204(dx-1,dz+1), SU0402(dx+1,dz-1), SU0403(dx+1,dz+0), SU0404(dx+1,dz+1)
  SU0304: 2 neighbors, 6 missing-cell(s): SU0204(dx-1,dz+0), SU0205(dx-1,dz+1), SU0305(dx+0,dz+1), SU0403(dx+1,dz-1), SU0404(dx+1,dz+0), SU0405(dx+1,dz+1)
  SUFC00: 3 neighbors, 5 missing-cell(s): SUFBFF(dx-1,dz-1), SUFB00(dx-1,dz+0), SUFB01(dx-1,dz+1), SUFCFF(dx+0,dz-1), SUFDFF(dx+1,dz-1)
  SUFC01: 5 neighbors, 3 missing-cell(s): SUFB00(dx-1,dz-1), SUFB01(dx-1,dz+0), SUFB02(dx-1,dz+1)
  SUFC02: 5 neighbors, 3 missing-cell(s): SUFB01(dx-1,dz-1), SUFB02(dx-1,dz+0), SUFB03(dx-1,dz+1)
  SUFC03: 3 neighbors, 5 missing-cell(s): SUFB02(dx-1,dz-1), SUFB03(dx-1,dz+0), SUFB04(dx-1,dz+1), SUFC04(dx+0,dz+1), SUFD04(dx+1,dz+1)
  SUFD00: 6 neighbors, 2 missing-cell(s): SUFCFF(dx-1,dz-1), SUFDFF(dx+0,dz-1)
  SUFD03: 5 neighbors, 3 missing-cell(s): SUFC04(dx-1,dz+1), SUFD04(dx+0,dz+1), SUFE04(dx+1,dz+1)
  SUFE02: 7 neighbors, 1 missing-cell(s): SUFF03(dx+1,dz+1)
  SUFE03: 5 neighbors, 3 missing-cell(s): SUFD04(dx-1,dz+1), SUFE04(dx+0,dz+1), SUFF03(dx+1,dz+0)
  SUFEFF: 5 neighbors, 3 missing-cell(s): SUFDFE(dx-1,dz-1), SUFDFF(dx-1,dz+0), SUFEFE(dx+0,dz-1)
  SUFF02: 7 neighbors, 1 missing-cell(s): SUFF03(dx+0,dz+1)
  SUFF04: 2 neighbors, 6 missing-cell(s): SUFE04(dx-1,dz+0), SUFE05(dx-1,dz+1), SUFF03(dx+0,dz-1), SUFF05(dx+0,dz+1), SU0004(dx+1,dz+0), SU0005(dx+1,dz+1)
  anomaly: SU0200/SU0201/SUFC01/SUFC02/SUFC03/SUFD01/SUFD03/SUFE01/SUFE03/SUFF01/THR0000 reference texture TIM00 (no TIM00 exists anywhere in the rip — the same class as the shipped SU0203.TIM00); informational, 0 validation errors, all load+render OK.

### Batch 14 — 24 rooms (2026-12-08T09:37:58Z)
rooms: THR0001 THR0002 THR0003 THR0004 THR0005 THR0006 THR00FD THR00FE THR00FF THR0100 THR0101 THR0102 THR0103 THR0109 THR01FD THR01FE THR01FF THR0200 THR0201 THR0202 THR0203 THR0205 THR0207 THR02FC
emission: exit 0; in-flight recovery — the 24 GLBs sat UNTRACKED (a prior agent died mid-batch, no log entry); this session merged origin/main 9b18475 first (docs/test merges; the one tool change, the W86-c camera LOOK gate, is a BYTE-NO-OP for these 24 rooms — proven by the re-emit), re-emitted all 24 with the canonical command: cmp 24/24 BYTE-IDENTICAL to the in-flight files (deterministic); smoke 24/24 load+render OK (fog_poc --shot t=0,file=/dev/null)
  [mapLink] batch 14: 47 missing neighbor cells across 24 rooms
  THR0003: 7 neighbors, 1 missing-cell(s): THR0104(dx+1,dz+1)
  THR0004: 6 neighbors, 2 missing-cell(s): THR0104(dx+1,dz+0), THR0105(dx+1,dz+1)
  THR0005: 5 neighbors, 3 missing-cell(s): THR0104(dx+1,dz-1), THR0105(dx+1,dz+0), THR0106(dx+1,dz+1)
  THR0006: 3 neighbors, 5 missing-cell(s): THRFF07(dx-1,dz+1), THR0007(dx+0,dz+1), THR0105(dx+1,dz-1), THR0106(dx+1,dz+0), THR0107(dx+1,dz+1)
  THR00FD: 5 neighbors, 3 missing-cell(s): THRFFFC(dx-1,dz-1), THR00FC(dx+0,dz-1), THR01FC(dx+1,dz-1)
  THR0103: 6 neighbors, 2 missing-cell(s): THR0104(dx+0,dz+1), THR0204(dx+1,dz+1)
  THR0109: 0 neighbors, 8 missing-cell(s): THR0008(dx-1,dz-1), THR0009(dx-1,dz+0), THR000A(dx-1,dz+1), THR0108(dx+0,dz-1), THR010A(dx+0,dz+1), THR0208(dx+1,dz-1), THR0209(dx+1,dz+0), THR020A(dx+1,dz+1)
  THR01FD: 6 neighbors, 2 missing-cell(s): THR00FC(dx-1,dz-1), THR01FC(dx+0,dz-1)
  THR0203: 5 neighbors, 3 missing-cell(s): THR0104(dx-1,dz+1), THR0204(dx+0,dz+1), THR0304(dx+1,dz+1)
  THR0205: 1 neighbors, 7 missing-cell(s): THR0104(dx-1,dz-1), THR0105(dx-1,dz+0), THR0106(dx-1,dz+1), THR0204(dx+0,dz-1), THR0206(dx+0,dz+1), THR0304(dx+1,dz-1), THR0306(dx+1,dz+1)
  THR0207: 1 neighbors, 7 missing-cell(s): THR0106(dx-1,dz-1), THR0107(dx-1,dz+0), THR0108(dx-1,dz+1), THR0206(dx+0,dz-1), THR0208(dx+0,dz+1), THR0306(dx+1,dz-1), THR0308(dx+1,dz+1)
  THR02FC: 4 neighbors, 4 missing-cell(s): THR01FB(dx-1,dz-1), THR01FC(dx-1,dz+0), THR02FB(dx+0,dz-1), THR03FB(dx+1,dz-1)
  anomaly: THR01FF 12 PLM instances skipped (01_NEAR1 pos group 7 ×8, 00_NEAR1 pos group 7 ×2, 00_NEAR pos group 8 ×2), export marked DEGRADED by the ripper. ENGINE-AUTHENTIC skip, not a ripper gap: the three modelInfos are isExternal=1 (SH1X modelInfos) so WorldMap_ModelLinkObjectLists (map.c:1262-1290, 0x80043E50) resolves them ONLY against the external array = [&g_WorldMapWork.globalPlm.lmHdr], count 1 (WorldMap_ChunkInit map.c:695-700 -> WorldMap_ChunkPropertiesSet map.c:1184) — for a THR room that is the area global THR_GLB.PLM, which carries 25 objects (LEAF_1, LEAF_2, THR0001..THR0042, TREE02 — parsed this session) and NO 00_NEAR/00_NEAR1/01_NEAR1; the objects exist in NO library of the rip (this session's scan of all 11 disk archives + every IPD-embedded PLM: only the distinct XX_NEAR family — IN5_NEAR/KEY_NEAR/NU_NEAR/A0_NEAR/51_NEAR/... — different names, ambiguous signatures, so the tool refuses to guess). Lm_ModelFind resolves by EXACT 8-byte COMPARE_FILENAMES (materials.c:353-384, 0x80056CB4; include/decomp/types.h:89-91), never matches, WorldMap_ModelLocationFind returns WorldModelLocation_None (map.c:571-576 global, :641-651 chunk) and the instance is never spawned. Room loads+renders (degraded = those 12 near-sign props only). Note: THR01FF's 4th NEAR ref '01_NEAR' (also isExternal=1, also absent from THR_GLB.PLM) was IMPORTED by the tool from EMB:RSR01FB via the documented sibling_exact strategy (content-identical signature, 1 instance) — a ripper best-effort restoration, not an engine path.
  anomaly: THR0001/THR01FF/THR0205/THR0207/THR02FC reference texture TIM00 (no TIM00 exists anywhere in the rip — the same class as the shipped SU0203.TIM00); informational, 0 validation errors, all load+render OK.

### Batch 15 — 24 rooms (2026-12-08T09:46:12Z)
rooms: THR02FD THR02FE THR02FF THR0300 THR0301 THR0302 THR0303 THR0305 THR0307 THR0309 THR03FC THR03FD THR03FE THR03FF THR0402 THR0403 THR04FD THR04FE THR0505 THR0508 THR05FD THRF8FB THRF900 THRF901
emission: exit 0; smoke 24/24 load+render OK (fog_poc --shot t=0,file=/dev/null); 0 validation errors, 0 lone triangles, 0 PLM skips across the batch
  [mapLink] batch 15: 85 missing neighbor cells across 24 rooms
  THR02FD: 7 neighbors, 1 missing-cell(s): THR01FC(dx-1,dz-1)
  THR0300: 5 neighbors, 3 missing-cell(s): THR04FF(dx+1,dz-1), THR0400(dx+1,dz+0), THR0401(dx+1,dz+1)
  THR0301: 6 neighbors, 2 missing-cell(s): THR0400(dx+1,dz-1), THR0401(dx+1,dz+0)
  THR0302: 7 neighbors, 1 missing-cell(s): THR0401(dx+1,dz-1)
  THR0303: 5 neighbors, 3 missing-cell(s): THR0204(dx-1,dz+1), THR0304(dx+0,dz+1), THR0404(dx+1,dz+1)
  THR0305: 1 neighbors, 7 missing-cell(s): THR0204(dx-1,dz-1), THR0206(dx-1,dz+1), THR0304(dx+0,dz-1), THR0306(dx+0,dz+1), THR0404(dx+1,dz-1), THR0405(dx+1,dz+0), THR0406(dx+1,dz+1)
  THR0307: 1 neighbors, 7 missing-cell(s): THR0206(dx-1,dz-1), THR0208(dx-1,dz+1), THR0306(dx+0,dz-1), THR0308(dx+0,dz+1), THR0406(dx+1,dz-1), THR0407(dx+1,dz+0), THR0408(dx+1,dz+1)
  THR0309: 0 neighbors, 8 missing-cell(s): THR0208(dx-1,dz-1), THR0209(dx-1,dz+0), THR020A(dx-1,dz+1), THR0308(dx+0,dz-1), THR030A(dx+0,dz+1), THR0408(dx+1,dz-1), THR0409(dx+1,dz+0), THR040A(dx+1,dz+1)
  THR03FC: 4 neighbors, 4 missing-cell(s): THR02FB(dx-1,dz-1), THR03FB(dx+0,dz-1), THR04FB(dx+1,dz-1), THR04FC(dx+1,dz+0)
  THR03FD: 7 neighbors, 1 missing-cell(s): THR04FC(dx+1,dz-1)
  THR03FE: 7 neighbors, 1 missing-cell(s): THR04FF(dx+1,dz+1)
  THR03FF: 6 neighbors, 2 missing-cell(s): THR04FF(dx+1,dz+0), THR0400(dx+1,dz+1)
  THR0402: 4 neighbors, 4 missing-cell(s): THR0401(dx+0,dz-1), THR0501(dx+1,dz-1), THR0502(dx+1,dz+0), THR0503(dx+1,dz+1)
  THR0403: 3 neighbors, 5 missing-cell(s): THR0304(dx-1,dz+1), THR0404(dx+0,dz+1), THR0502(dx+1,dz-1), THR0503(dx+1,dz+0), THR0504(dx+1,dz+1)
  THR04FD: 6 neighbors, 2 missing-cell(s): THR04FC(dx+0,dz-1), THR05FC(dx+1,dz-1)
  THR04FE: 6 neighbors, 2 missing-cell(s): THR04FF(dx+0,dz+1), THR05FF(dx+1,dz+1)
  THR0505: 0 neighbors, 8 missing-cell(s): THR0404(dx-1,dz-1), THR0405(dx-1,dz+0), THR0406(dx-1,dz+1), THR0504(dx+0,dz-1), THR0506(dx+0,dz+1), THR0604(dx+1,dz-1), THR0605(dx+1,dz+0), THR0606(dx+1,dz+1)
  THR0508: 0 neighbors, 8 missing-cell(s): THR0407(dx-1,dz-1), THR0408(dx-1,dz+0), THR0409(dx-1,dz+1), THR0507(dx+0,dz-1), THR0509(dx+0,dz+1), THR0607(dx+1,dz-1), THR0608(dx+1,dz+0), THR0609(dx+1,dz+1)
  THR05FD: 3 neighbors, 5 missing-cell(s): THR04FC(dx-1,dz-1), THR05FC(dx+0,dz-1), THR06FC(dx+1,dz-1), THR06FD(dx+1,dz+0), THR06FE(dx+1,dz+1)
  THRF8FB: 3 neighbors, 5 missing-cell(s): THRF7FA(dx-1,dz-1), THRF7FB(dx-1,dz+0), THRF7FC(dx-1,dz+1), THRF8FA(dx+0,dz-1), THRF8FC(dx+0,dz+1)
  THRF900: 5 neighbors, 3 missing-cell(s): THRF8FF(dx-1,dz-1), THRF800(dx-1,dz+0), THRF801(dx-1,dz+1)
  THRF901: 5 neighbors, 3 missing-cell(s): THRF800(dx-1,dz-1), THRF801(dx-1,dz+0), THRF802(dx-1,dz+1)
  anomaly: THR02FF/THR0305/THR0309/THR03FD/THR0402 reference texture TIM00 (no TIM00 exists anywhere in the rip — the same class as the shipped SU0203.TIM00); informational, 0 validation errors, all load+render OK.

### Re-emission — ERFFFE (W94-H, 2026-12-12) — the real MAP7_S01 glass room
room: ERFFFE (the Nowhere round-window room, overlay MAP7_S01, env {7,4} field17=6
  compile=none — the W80-D3 corrected serving binding, room_env_table.json).
source: ERFFFE.IPD fetched FRESH from the CDN /sh1/BG (52736 B; the full 493-IPD
  + 694-TIM + 11-PLM + 2-BIN mirror re-downloaded to a local sh1_assets — the
  exact roster corpus_recipe.md §1 documents).
emission: `python3 tools/ipd2gltf.py --input sh1_assets/BG --search-roots
  sh1_assets/TIM --output glbs_all --rooms ERFFFE` (the §1 canonical option set)
  + the idempotence gates (`glbs_extras_refresh.py --w70-cams --map-data` /
  --fx-tex --fx-tex-dir TIM / --w93e-env --env --anims — ALL "nothing stale").
diff vs the shipped W80 batch-3 file (expected vintage drift, all additive):
  + SH1X.glassTex (the W87-G emitter, GLASS.TIM 64x64 — the file the MAP7_S01
    Nowhere window-break cutscene reloads, map7_s01_2.c:905; the shipped W80
    vintage predates the emitter);
  + SHOT_NEA/AIDKIT_N pickup instances (2 meshes, 4 nodes, +1400 BIN bytes —
    the W93-G catalog vintage the shipped BIN predates);
  mapData docstring drift (the W94-D map2_s00 @hack citation update, values
  identical). BIN roundtrip FULL FILE BYTE-IDENTICAL vs the CDN original
  (sh1x_roundtrip 52736/52736 B, PLM + all 4 TIMs identical).
verified: loader smoke OK; glass render A/B on the real room (the round
  window at glTF (-16.67,1.24,61.50), the verbatim map7_s01_2.c:962 break
  pane) — --glass-break 0.5 vs --no-glass, matched camera: 737 diff px @t=0.6
  (the burst at the window), 378 px @t=1.0 (mid-flight), 0 px @t>=1.4 (every
  shard dead — the y>0 floor rule); corpus census 18/18 (counts unchanged
  432/60/28/4 — ERFFFE was already in glbs_all); fixcam 30/30.

### Batch3 — the FULL 493-room re-emit (W104-G, 2026-12-14) — the audio-complete corpus

ALL 493 rooms re-emitted in ONE wave (branch w104/batch3-corpus; driver +
per-room logs + reports under /home/z/my-project/w104/w104g): the §1
canonical command (`--input sh1_assets/BG --search-roots sh1_assets/TIM`,
the W95 sibling auto-detect adds ../SND — logged `discovery: 3 roots, 3
folders, 1537 disk files` = 1200 BG + 207 TIM + 130 SND), 3 parallel
workers (the briefing's 8-way adapted to the 2-CPU/4-GB box; each emission
process peaks ~566 MB RSS), 493/493 rooms, exit 0. THE PAYLOAD GAINS vs the
degraded tracked vintage (0 bgm / 0 vagBytes — the W104-F audit's finding):
SH1X.audio.bgm 324 resolved + 169 data-only (the decomp expectation exact),
72/72 bed voices carry vagBytes, 11,446 rawTex materials over 474 rooms
(the W103 emission), 258 rooms with fx texture keys; 1467.6 MB (was 796.1).
VERIFIED: bed 52 rooms / 67 rows / 72 voices (decomp-exact);
fidelity_batch3.py (no ripper imports — the W104-F method): 72 vagBytes ==
the on-disc VAB slices, 72 bed WAVs == the independent spu.cpp:1211-1250
decode, 1661 bgm vags byte-exact, 324 KDT first-vags decodable; byte
stability (THRF9FD/DR01FE/HP0003): the W80 converter (55044b7) reproduces
all three tracked BINs from the same assets (75f4847c/04494aa8/664d9656) —
converter-stable; the new emission: DR01FE + HP0003 BINs byte-identical,
THRF9FD drifted by the documented W80→W95 evolution (+8 BRK/IN/OUT meshes,
+11 per-CLUT-row materials), corpus-wide 339 BINs identical / 154 drifted;
the current converter deterministic (two runs byte-identical). GATES AFTER
THE REPLACEMENT: audio_corpus_audit --snd-root sh1_assets/SND --dirs
glbs_all PASS (52 bed rooms, 5 seeded re-decodes PCM byte-identical; the
pre-refresh md5 manifest REGENERATED — the untouched demo dirs' BINs
verified identical); corpus_coverage_audit 20/20 (mapLink roster-exact
493/493); loader smoke 6 rooms exit 0 (THRF9FD + 5 batch3 neighbors merged
— the W104-b3 rawTex ownership fix in scene_merge, the double-free class).
ALSO LANDED (the same wave): W104-f the ripper default-dir law (--input
<rip-ROOT> auto-descends into BG/; zero IPDs / a --rooms filter that
matches none exits NON-ZERO with a loud message —
tools/tests/ripper_dir_contract_test.py, 15 gates, PASS) + the TOOLS.md
note. REMAINS: the demo dirs (glbs 4 / glbs_v33 60 / glbs_anim 28) still
carry the W95-C2-injected audio (no bgm/vagBytes/rawTex) — the next batch.
