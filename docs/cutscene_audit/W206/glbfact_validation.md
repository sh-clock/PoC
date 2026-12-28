# W206 — the local GLB factory validation (the pre-CI gate battery)

Branch `w206-glbfact`. The owner's mandate: "Fix the animation bugs! Test
the glb factory locally on a few random cases first (do HERO too, it has the
MOST animations) before wasting 50 mins on a github ci glb factory run!"
Everything below ran on the FULL game rip (`/home/z/projects/SH/work/
sh1_assets`, fresh from the owner's CDN — 493 BG IPDs + SND/ + TIM/) with the
tool at origin/main da8e4346 plus this branch's two fixes.

## 1. THE RANDOM-ROOM BATTERY (11 rooms, tags spread + the fixtures)

Rooms: THR0102, ER04FE, SC0201, SPUFC00, RSUFC00, APU0002 (one per tag:
THR/ER/SC/SPU/RSU/APU; 4 with bed rows, 4 without — the no-bed class keeps the
game's own silence, the W115 verdict) + DR01FE + THRF9FD (the corpus_recipe
§1 exemplars) + THRF905 + SC00FF + THRFF03 (the camtrack_audio_audit
fixtures).

```
python3 tools/ipd2gltf.py \
  --input /home/z/projects/SH/work/sh1_assets/BG \
  --search-roots /home/z/projects/SH/work/sh1_assets/TIM \
  --output /tmp/glbfact_out2 \
  --rooms THR0102,ER04FE,SC0201,SPUFC00,RSUFC00,APU0002,DR01FE,THRF9FD,THRF905,SC00FF,THRFF03 \
  --audio bed
```

- exit 0; 11/11 rooms, 0 failed, 0 empty, 0 validation errors.
- DETERMINISM: an earlier run of the 8-room subset (run 1) and the 11-room
  run (run 2) produced byte-identical whole files for all 8 common rooms
  (sha256 compare, 8/8 identical).
- SH1X.audio audit (a fresh checker walking scenes[0].extras of every GLB
  against tools/audio_bed_table.json): 11/11 PASS — every room carries
  schema w95-audio-1 + format SH1X-AMBIENT; every VAB name matches the
  table; bed row counts match the table exactly (THRF905 2, ER04FE 2,
  SC00FF 2, SC0201/SPUFC00/APU0002 1, DR01FE/RSUFC00/THR0102/THRF9FD/
  THRFF03 0); every room carries the W183-AUD1 ambient embed (programs +
  vags, closure verified) and its bgm block; every bed row with a bank
  carries voices with wav + vagBytes.
- LOADER SMOKE (`./fog_poc --glb <out>/<NAME>.glb --input input --shot
  t=0,file=/dev/null`, engine built `make -j8` clean): 11/11 exit 0
  ("wrote /dev/null").

### BIN byte-identity (corpus_recipe §1's law, HEAD reality)

Fresh BIN chunk sha256 (the NEW baseline the next CI corpus will match):

| room | BIN bytes | sha256 (first 16) |
|------|----------|-------------------|
| THRF9FD | 2115880 | d2901c904e1d3ec0 |
| DR01FE | 1187464 | 3dea46857a922bde |

These do NOT match the historical vintages — by documented evolution, not
defect: corpus_recipe.md §1's exemplar hashes (THRF9FD 1680412 /
DR01FE 1187456) were proven at the W80 converter (55044b7); the W104-G
re-emit census already recorded corpus-wide drift (339 identical / 154
drifted; DR01FE +8 bytes vs the W80 vintage, THRF9FD + the W80→W95
evolution) and the post-W104 waves (rawTex, pickups, rowAnims) moved it
further. The last git-tracked corpus vintage (pre-W115 deletion,
5ba69c90:glbs_all/DR01FE.glb) carries BIN 1270864 sha 79579e861c4021a3 —
also historical. The converter-stability law that HOLDS at HEAD is the
determinism proof above (two runs byte-identical) + zero validation
errors; the corpus re-rip refreshes the baseline wholesale.

## 2. HERO (the most animations) — the chara GLB, emitted from the rip

```
SH1_DECOMP=/home/z/projects/SH/work/silent-hill-decomp python3 tools/ilm2gltf.py \
  --ilm <rip>/CHARA/HERO.ILM --tim <rip>/CHARA/HERO.TIM \
  --anm <rip>/ANIM/HB_BASE.ANM \
  --out /tmp/glbfact_chara/HERO.glb --chara Harry
```

(the map-ANM roster reads the repo's tracked input/anim — all 55 stems
staged, byte-identical to the rip's ANIM/ dir; the single-chara mode keeps
the W128-A1 rip-XA voice law).

THE CENSUS (expected derived from the tool's own table parsers —
tools/chara_anim_infos.json + src/sh1_anm_map_infos.h — diffed against the
GLB):

- animations[] (the DEDICATED glTF field, the owner's #1 law): **786** total
  = 26 own HARRY_BASE_ANIM_INFOS clips (the 26 emittable rows of the 56 —
  exact) + 760 map/weapon clips over 51 files (exact per-file match against
  sh1_anm_map_infos.h: 38 live HB_M files + MTS00/MXS00 rowless + the 3 HBM
  specials + 11 HB_WEP files; the 760 skips only the 5 zero-byte disc
  slots HB_M1S04/HB_M2S03/HB_M4S00/HB_M4S06/HB_M6S05 — no file exists,
  the engine's own never-loaded class).
- extras.chara.mapAnims: the RAW PS1-native payload, **55/55 files** staged,
  no zero-size entries, the 26 not-staged slots exactly the no-file slots
  (the CI gate's disc-true count).
- extras.chara.voices: **132/132 rows payloaded** (the full-rip XA set —
  no data-only rows).
- Storage split verified: ALL clips in animations[] (extras carry only the
  raw payloads + metadata — the owner's law); the per-map HB_M* cutscene
  ANM sets are embedded BOTH as raw bytes (mapAnims) AND as parsed clips
  (the `<STEM>_st<N>_{once,loop}` namespace).
- No defects found in the chara emission at HEAD (the W137-era "749
  animations" WORKLOG number is stale — W188's negative-rate weapon rows
  and the current tables yield 786; the CI gate only pins mapAnims == 55,
  which holds).

## 3. THE AUDIO GATES

- `node tools/tests/camtrack_audio_audit.mjs --glbs-dir /tmp/glbfact_out2`:
  **33/33 PASS** (node v24.24.0), 0 page/console errors — AFTER this
  branch's two fixes (below). Before them the gate FAILED (TimeoutError at
  the first THRF905 wait): the fresh emission carries the W115-swept
  2-row THRF905 bed, the audit's expectations were the stale 1-row law.
- `python3 tools/tests/sfx_dispatch_test.py` (SH1_DECOMP set): **63/63 PASS**.

## 4. DEFECTS FOUND AND FIXED (this branch)

1. **camtrack.html — the SPU-rate floor dropped lawful bed voices.** A bed
   voice whose SPU playback rate (44100*pitch/0x1000) falls below WebAudio's
   3 kHz minimum fails BOTH `decodeAudioData` and `createBuffer`
   (reproduced live: THRF905's W115-swept Sfx_Unk1361 opening-alley drone at
   1680 Hz, map0_s00_2.c:116 — "EncodingError: Unable to decode audio
   data"; the same payload rate-patched to 9819 Hz decodes). The old catch
   nulled the payload and silently DROPPED the voice (liveSources 1 with
   playable 2 — the fourth player of the SH1X.audio "recognised by all
   players" contract losing a lawful bed row). FIX: the k-fold
   sample-and-hold upsample fallback (k = ceil(3000/rate); k=2 for 1680 Hz)
   — the buffer carries k*frames at k*rate so every seconds-domain law
   (sustain loop, frozen-cursor offsets, start offsets) stays EXACT; k=1
   rebuilds the buffer verbatim for any other decode failure. APP_VERSION
   1.4.19.
2. **camtrack_audio_audit.mjs — the stale 1-row THRF905 law.** The gate's
   expectations predated the W115 sweep (rows==1/playable==1/liveSources==1,
   the "bed 1x 9819Hz" note, the single-row weather legs). Updated to the
   current audio_bed_table truth (2 rows: the 1358 creak + the 1361 drone,
   both bootPlay at a fresh boot) + added the bed[1] law checks (rate 1680,
   sustain loop [84, 27776), gain 0.96142*106/127) + the README row.

## 5. THE VALIDATED FACTORY COMMAND LINE (the corpus re-rip)

Rooms (493, the CI poc.yml glb-factory recipe, rip-root mode):

```
python3 tools/ipd2gltf.py --input <RIP_ROOT> --output out/glbs_all --audio all
```

Chara (38 GLBs — 2-CPU boxes: shard or run per-chara; the full walk peaks
~600 MB RSS):

```
SH1_DECOMP=<decomp> python3 tools/ilm2gltf.py --all-chara <RIP_ROOT> --outdir out/glbs_chara
python3 tools/glb_rowanims_embed.py out/glbs_all --hero out/glbs_chara/HERO.glb --write
python3 tools/glb_dms_embed.py --glb-dir $PWD/out/glbs_all
```

The 60-room glbs_v33 refresh rides the same ipd2gltf line with --rooms
(the demo dirs' SH1X.audio carry is the documented caveat — the re-rip
closes it; run camtrack_audio_audit with --glbs-dir pointing at the
fresh dir, not glbs_v33).

## 6. REMAINS

- The full 493-room + 38-chara CI run (the 50-min one) is now justified:
  every local gate is green against the fresh rip.
- The corpus re-rip itself (glbs_v33 60 rooms + glbs_all 493) to carry
  SH1X.audio end-to-end; then the README's default camtrack_audio_audit
  invocation works unchanged.
- The engine C twin was NOT audited for the 2-row THRF905 bed print in this
  pass (the smoke ran with the audio stack's default path; the C parses
  the WAV itself with no rate floor — the engine plays both rows natively;
  worth a one-line status check at the next corpus re-rip).
