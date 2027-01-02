# W234 — the chara per-quad MEAN depth-cull fix (BUG 1 of culling.md)

PR body. Fixes the CONFIRMED bug of
`evidence/w220-cutscene-audit/culling.md` §3 BUG 1 — the owner's
"Incorrect (lack of) culling of models in cutscenes — particularly the LAST
cutscenes": the port applied Gfx_MeshDraw's room law (MAX-of-4 vertex depth,
`<=far` keep, `<=32` clamp) to ALL mesh items — chara skin items included —
while the engine's chara draw path is a different law entirely.

## The engine law (decomp, re-verified line-by-line this wave)

The chara chain: `WorldGfx_CharaDraw` (draw.c:1250-1292, otShift=1 at every
caller — game_sys_states.c:175, npc_main.c:364, load_screen.c:99) →
`func_80045534` (bone.c:264-473, :372) → `func_80057090`
(bodyprog_80056D8C.c:129-165): `modelHdr->field_B_0 != 0` → `func_8005A21C`
(:155-159) → **`func_8005AC50`** (:1896-2042) — NOT the room path
`func_80057344` → `Gfx_MeshDraw`.

`func_8005AC50`'s per-quad depth law is the **MEAN of the four vertex SZ,
with a STRICT far cull and no 32-clamp**:

- GT3: `temp_t4 = (Z[f0]+Z[f1]+Z[f2]+Z[f2]) >> 2` (:1935-1936) — the 4th
  term is f2 AGAIN (a tri's mean is (z0+z1+2*z2)>>2, NOT /3);
- GT4: `temp_t4 = (Z0+Z1+Z2+Z3) >> 2` (:1981-1982);
- cull: `temp_t4 <= 0 || var_t9 < temp_t4 → continue` (:1938-1941/:1984-1987,
  STRICT '<' on the MEAN; `var_t9 = MIN(0x79C<<(otShift+2), fog.far)`
  :1925-1926);
- bucket: `ot[(temp_t4 >> otShift) >> 2]` (:1976/:2036) — no clamp anywhere.

Data side (verified by parsing the staged GLBs this wave): every model in
`glbs_chara/{AR,MAR,HERO,ICU}.glb` carries `flagB0=1`
(`scenes[0].extras.chara.ilm.models[].flagB0` — 21/25/23/7 models, all 1);
room GLBs carry no ilm section (THRF9FD.IPD has field_B_0=0 for all 32
objects); chara materials are ALL `alphaMode=BLEND`. So every chara quad in
the port rode the OPAQUE+BLEND branch's MAX law — the confirmed divergence.

## The fix (src/sh1_water.c)

- New helper `sh1_anm_item_is_chara(vbase, vcount)` — the item→chara identity
  test (the item's vertex slice overlapping any anm instance's
  `[sceneVertBase, +vertCount)` slice — the same test the QD diag,
  `sh1_cutscene_npc_cleared` and `sh1_anm_item_transparent` use).
- In the OPAQUE+BLEND branch, chara items now follow `func_8005AC50`
  verbatim: per-vertex `sh_f2i_sat(floorf(z*256))`; mean
  `(zq0+zq1+zq2+zq3)>>2` (GT4) / `(zq0+zq2+2*zq1)>>2` (GT3 — the v11
  emission maps engine f2 to port vi[1]); keep iff `cq8 > 0 &&
  farCullQ8 >= cq8` (STRICT); bucket `it->otBase + (cq8>>3)`; slabQ8 = cq8;
  NO `<=32` clamp.
- Room/static (non-chara) items keep the MAX code **byte-identically** —
  `Gfx_MeshDraw` :707-734 is their law and it is already verbatim.

This re-implements the W226 fix (verified design; its worktree was wiped
before commit). Consequences fixed, both directions of culling.md §3:
wrongly-culled chara quads at the far boundary (MAX > far while MEAN inside)
and the layering divergence (MAX ≥ MEAN bucketed charas up to 3/4 of the
quad's depth spread too far back).

## Proof

- Room-only controls **byte-identical** (md5): THRF9FD t=0/t=100,
  DRU0100 t=0 — room items never enter the chara branch.
- Chara cutscene shots changed only where the law bites (pixel-diff >24):
  LAST5 t=100 (27px), t=220 (72px), t=240 (72px), LAST12 t=100 (27px),
  t=240 (2px); LAST5 t=155/160 and ENDAA t=100/240 byte-identical (no quad
  in those frames has mean≠max across a bucket/cull boundary).
- Gates: w208_hallway 42 PASS (E leg pre-existing red on pristine main —
  the w161 harness-compile leg, fix in open PR #1270; identical FAIL on the
  control binary); npc_state_map PASS (0 FAIL); cutscene_mode ALL PASS;
  w215_census --sample: class counts unchanged (END=8, MISSING_ANIM=1,
  STALL>10s=5) and the GATE FAIL (6 row mismatches, timing payload drift)
  is **byte-identical on the control binary** — pre-existing on this base,
  not this change.

## Residuals (recorded, not this PR's scope)

- The per-tri far guard at sh1_water.c:~5995-6004 (MAX of the tri's own
  corners) still applies to chara tris; the engine's chara path has no
  per-tri re-cull — a mean-inside quad with one far corner can still lose
  the far tri at raster. W226's verified design did not touch it; left as-is.
- The W80-a2 item-level far pre-cull (sh1_render.c:967-986) kills a whole
  item with no vertex in [1, farCullQ8] — agrees with the mean law whenever
  all verts are beyond far (mean > far too) but can over-cull a mixed
  behind+far item whose mean is inside; exotic, left as-is.
