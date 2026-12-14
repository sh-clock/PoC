# AUDIT W10-F — W99-c tools + data (commit c5c2d94)

Agent: Audit_Fleet_W10F_ToolsData · Task W10-F · Repo: /home/z/my-project/repos/PoC @ c7b4248 (branch audit-v47/pkg-staging-guards; c5c2d94 = `5346eb2^`, the audited delta)
Ground truth: /home/z/my-project/repos/decomp (silent-hill-decomp); swanstation @ /home/z/my-project/repos/swanstation
Date: 2026-12 (session v47). All tool runs wrote only under /tmp. Repo read-only.

---

## 1. kdt_bgm.py (1201 lines) — VERDICT: VERBATIM-EXACT (all engine-consumed constants), 2 LOW/INFO findings

### 1.1 What KDT BGM is (decomp ground truth)
KDT = the game's BGM sequencer data ("Audio Metadata" / `AudioType_MusicSheet`, decomp
tools/silentassets/extract.py:52; SND/*.KDT rows in include/main/file_table.USA.inc:1627-1663).
The engine loads a KDT + its paired MusicKeys VAB per bgmCmd:
`song_control.c:119 SD_Call(g_BgmTaskLoad[bgmIdx])` → `sd_call.c:1567 SD_Call(task+173)` (VAB) +
`Sd_TaskPoolAdd(task)` → `sd_call.c:1580 g_AudioData[54+task]` (KDT row) / `:1302 g_AudioData[task-160]`
(VAB row) → `sd_call.c:1653 SdSeqOpen(g_Sd_KdtBuffer[type], 3)` → smf_mid.c walks the events
(readtrack2), smf_main.c:131-157 runs midi_smf_main 10x per 60 Hz vsync.

### 1.2 Every hardcoded constant/table vs decomp (machine-checked, /tmp/w10f_compare_tables.py)

| Tool (tools/kdt_bgm.py) | Decomp source | Result |
|---|---|---|
| `BGM_TASK_LOAD[42]` L58-62 | song_control.c:14-20 `g_BgmTaskLoad[42]` | VERBATIM match, 42/42 |
| `BGM_CHANNEL_SET[42]` L67-71 (k-indices of `SD_TASK_CHANNEL_SET(k)`, sd_call.h:81-82 `#define SD_TASK_CHANNEL_SET(idx) (0x300 + (idx))`) | song_control.c:23-35 `g_BgmChannelSetTask[42]` | VERBATIM match (0,0,1..13,15..38,14,39,40,32) |
| `_AUDIO_DATA_USA[127]` L85-212 | include/bodyprog/sound/audio_data.USA.inc (all 127 rows; struct sd_call.h:273-280 {typeIdx,\_\_pad,vagDataOffset,fileSize,fileOffset}) | VERBATIM match 125/127 rows; rows 85/126 are the two `{0,0,0,0,0}` placeholder rows encoded as `(None,-1,0,0,0)` — a documented in-tool sentinel; UNREACHABLE by any task index (54+task∈86..125, task+13∈45..84 verified) → no engine impact |
| `SONG_LAYER_CHANNELS[41][16]` L224-262 | sd_dat.c:39-81 `g_Sd_SongLayerChannels[41][16]` | VERBATIM match, 41/41 rows |
| `PITCH_TBL[12][128]` (hex L269-356) | src/bodyprog/libsd/smf_tables.h:31 `PitchTbl[12][128]` (1536 u16) | VERBATIM match, 12/12 rows × 128 |
| `_VADPCM_FILTER_POS/NEG` L370-371 | swanstation src/core/spu.cpp:1221-1222 `filter_table_pos[5]={0,60,115,98,122}` / `filter_table_neg[5]={0,0,-52,-55,-60}` | VERBATIM match |
| `KDT_FIRST_ROW=86`/`VAB_FIRST_ROW=45` L218-219 | audio_data.USA.inc row order (A2.KDT at row 86, A2.VAB at row 45) | VERIFIED via all-40 pair check |
| `DEFAULT_TEMPO2=104` L454 | smf_mid.c ~810/827 `p->mf_tempo2_16 = 104;` (midi_file_out, both cases) | VERIFIED |
| `BGM_CMD_SPECIAL` L76 | bgm_update.h:65-109 e_BgmCmd (UpdateLayers=0, UpdateTrack=1, Track2..41) | VERIFIED |

Indexing law (task = g_BgmTaskLoad[bgmIdx]; kdt row 54+task sd_call.c:1580; vab row task+13 =
(task+173)-160 sd_call.c:1567→:1302): all 40 bgmIdx resolve to stem-matched KDT/VAB pairs
(machine-verified). `k = task-31` (channel-set index) holds for all 40 rows (g_BgmChannelSetTask's
k equals g_BgmTaskLoad's task minus 31) → `SONG_LAYER_CHANNELS[BGM_CHANNEL_SET[idx]]` correctly
models `g_Sd_SongLayerChannels[(u8)SD_TASK_CHANNEL_SET(k)]` (the (u8) cast, sd_call.c:785/:813).

### 1.3 Math checked (all against decomp, quotes in §1.5)
- `_read_varinum` L407-423 ≡ smf_mid.c:105-137 `readvarinum` (0x00 = delta 0; multi-byte `(v<<7)+c`).
- `_delta_time_conv` L426-451 ≡ smf_mid.c:700-747 `delta_time_conv` — all 7 division cases (48: *10 &/4; 96: *5 &/4; 192/240: &1 /2; 288/360: /3; 480/384: &3 /4; 768/960: &7 /8). `time_flag` = division for KDT (readheader smf_mid.c:283/290), so conv applies for KDT playback ✓.
- Tempo law: `tempo2 = v*2+2` (smf_mid.c:647-654 `tempo = (((c1&0x7F)*2)+2)`, applied to ALL tracks) ✓; `tick_hz = 600*tempo2/256` (smf_main.c:131-157 smf_vsync runs midi_smf_main 10x per 60 Hz vsync; a tick fires when tempo_14 wraps 256, smf_mid.c:873-887) → default 104 → 243.75 Hz ✓.
- Header: KDT1 → tr_size[n] @16, data_start 16+2n (smf_mid.c:809-811 `loc=(tracks*2)+0x10`); 'KDT ' → 32-entry tr_size @16, data_start 0x50 (smf_mid.c:815). Magic SD_MAGIC_KDT/KDT1 0x2054444B/0x3154444B (libsd.h:22-23) ✓. Seqhdr 80 B (libsd.h:72-80) ✓.
- Event walk ≡ readtrack2 (smf_mid.c:614-684): noteOn/noteOff (vel&0x7F, chain=vel&0x80); keyOff 0x4A (1 byte, no chain) / 0x4B (chains); 0x46 midi ch (v&0xF); 0x47 tempo; 0x48 pitch bend; 0x49 program; 0x63 ctrl; 0x7F EOT consumes 2 bytes (smf_mid.c:671-674 `c1=egetc(p); eof=1`). Chain rule: no delta read for a chained event (midi_smf_main smf_mid.c:890-919 `else if (!readtrack2(p)) {…readvarinum} else if (eof) break`). First delta read pre-playback (midi_file_out :834).
- Loop: NRPN 0x63/0x14 start (loop_start_flag=2 → capture loop_point, loop_count=127), 0x63/0x1E end (flag=1 → jump); 127 NOT decremented (smf_mid.c:939-973 `if (mf_loop_count_22 < 127) decrement`) → infinite ✓.
- `tick_time`: integrates per-tempo tick rates ✓ (hand-checked: tick 24 @tempo2=98 → 0.10449 s = 24/229.6875).
- `_note2_pitch` L764-775 ≡ smf_io.c:27-57 `Note2Pitch` (pitch_steps>>7, PitchTbl[diff%12][cent]<<oct, etc.); call shape `Note2Pitch(note, 0, center, shift)` ≡ smf_io.c:1173.
- key_on compaction `compact_prog` ≡ smf_io.c:918-924 (count tones!=0 before prog); `tones_for_note` ≡ smf_io.c:928-933 (`vag_atr[(sp28*16)+tone]`, `vag!=0 && min<=note<=max`).
- VAG address `body_off + 8*sum(size_tab[0:vag])` ≡ smf_io.c:1057-1062 + :1072 `vag_addr = vag_addr*8; s_attr.addr = vb_start_addr + vag_addr`; size_tab @ `ps*512+2080` = 0x820+ps*0x200 ✓.
- VAB layout: `body_off = 0xA20 + ps*0x200` ≡ smf_snd.c:558 `p->vh_size_8 = 0xA20 + (sd_vab_h->ps * 0x200);` ✓; VagAtr[16*ps] @0x820, size_tab @0x820+ps*0x200 ✓.
- render_wav gain `vel/127 * vol/127 * 1/32` — the 1/32 ≡ bgm_update.c:260-264 `Q12_MULT_PRECISE(curChannelVol, Q12(0.0312f)); if (> Q12(0.0312f)) clamp` (the layer-volume cap); full law (volume_calc smf_io.c:1148 + seq mvol :1150-1151) documented as not modeled — the docstring says so.

### 1.4 Run behavior (deterministic; safe modes only)
- `--help` ✓. No self-test flag; ran against a SYNTHETIC KDT1 built per the decomp format laws
  (/tmp/w10f_test.KDT, /tmp/w10f_make_kdt.py) exercising tempo/chain/keyOff/NRPN/varlen:
  every tick hand-verified — events at ticks 0,24,24,280,284,284,286,287 + track 1 at 0,0,0,0;
  tempo2=98 → 229.69 Hz; loop [280,286] = 1.245 s; `--cmd BgmCmd_Track3` → task 33, B.KDT row 87,
  B.VAB row 46, chSet 2 → layerChannels = sd_dat row 2 ✓.
- Two identical runs → byte-identical output; `render_events()` deterministic (12/12 events).
- Emission: summary (magic/size/division/tracks/dataStart/events/noteOns/noteOffs/perTrack/
  tempoChanges/loop/defaultTickHz) + first-N events + `--cmd` resolution (+ optional VAB join +
  optional WAV). All pure functions of the input file → deterministic.
- NOT-REPRODUCIBLE in this sandbox: "tested against the CDN's real A2/B/J2/C2/I KDTs" and
  "cross-validated against the prior kdt_parse.py … identical on all 5 files" — no KDT/VAB files
  exist here (find over the whole FS), no kdt_parse.py (download/w95evidence does not exist),
  no network. The walk LOGIC is instead verified line-by-line vs decomp (§1.3) — logic level: VERIFIED.

### 1.5 Findings — kdt_bgm.py
- **F1 LOW (latent divergence, KDT1 track cap)** — tools/kdt_bgm.py:497
  `self.tracks = ntracks` (KDT1 branch) vs decomp readheader (smf_mid.c KDT_MODE):
  `smf_song[file_no].mf_tracks_526 = seqh->tracks_C; if (mf_tracks_526 > 32) mf_tracks_526 = 32;`
  — the decomp caps at 32 for BOTH KDT forms; the tool caps only in the 'KDT ' branch (L501
  `self.tracks = min(ntracks, 32)`). A KDT1 with >32 tracks would be over-walked by the tool.
  The class docstring (L473) itself claims "capped at 32, smf_mid.c:271-274" — the code doesn't
  do it for KDT1. No shipped KDT is available locally to prove >32 tracks impossible; latent.
- **F2 INFO (docstring vs code, render_wav voice stealing)** — L962-963 "the oldest is stolen
  when full - voice_check's law, smf_io.c:849-879": voice_check (smf_io.c:819-879) actually
  returns first SPU_OFF / OFF_ENV_ON / (chan,note) match / free `stat_16==0` port — it never
  "steals the oldest". The pre-render is a documented convenience (event stream is the emission);
  attribution imprecise. No engine data impact.
- **F3 INFO (placeholder row encoding)** — L170/L211 `(None, -1, 0, 0, 0)` vs decomp
  `{ 0, 0, 0, 0, 0 }` (audio_data.USA.inc:87/:128): typeIdx −1 vs 0. Documented in-tool sentinel;
  unreachable by any task index (verified). No impact.
- **F4 INFO (citation off-by-ones)** — "smf_io.c:14 smf_port[24]" (actual :15
  `PORT smf_port[24];`); "sd_call.c:1296" for the VAB row (actual :1302 `g_Sd_VabTargetLoad =
  &g_AudioData[task - 160];`); "sd_call.c:1580" (actual :1580 ✓). Content correct; line drift only.

## 2. room_cutscene_table.json (7713 lines) — VERDICT: DATA VERBATIM-EXACT; 3 rows carry stale line citations

### 2.1 Generator
No repo tool emits it (rg over tools/src/docs: no generator; the JSON's own "source" field
describes hand/decomp compilation). It is a hand-assembled artifact (the commit's "fleet
artifacts" language). Schema `SH1X-ROOMCUTSCENE v1` — the same convention family as
tools/map_data_table.json (`schema`/`version`/`source`/`fields`/`overlays`), overlay keys
`MAPN_SMM` uppercase; the 23 overlay keys are a strict subset of map_data_table's 43 ✓
(the 23 are exactly the overlays with cutscene DMS boots).

### 2.2 Corpus claims (commit)
- 23 overlays ✓ (counted), 51 rows ✓ (counted), 44 distinct DMS ✓ — and the 44-DMS set is
  SET-EQUAL to the 44 `FILE_ANIM_*_DMS` entries in file_enum.USA.inc ("exactly the staged
  corpus" ✓, machine-checked /tmp/w10f_trig_verify.py).

### 2.3 Mechanical check of ALL 51 rows (/tmp/w10f_verify_json_mech.py)
- Boot site line text contains `Fs_QueueStartRead(FILE_ANIM_<DMS>_DMS, <buffer>)`: 49/51 exact.
- fileIdx == file_enum.USA.inc index: 51/51 exact.
- Driver function exists in the cited file: 51/51.
- charaLoads present in driver source: all sampled rows FOUND.
- Rate rows: 411 total; 389 verify EXACTLY at the claimed line (rate/from/cap/timer/op);
  22 (in 3 rows, see findings) have drifted line numbers but exact data in the decomp source.

### 2.4 The 12 deep samples (first 3, last 3, seeded 6 middle — /tmp/w10f_sample_json.py, seed 47)
Each verified against decomp: queue site, FILE_ANIM idx, buffer, driver fn, MAP_EVENTS row
(completeFlag/triggerType/sysState/eventParam), g_MapEventFuncs[eventParam], charaLoads, rates.

| # | overlay/DMS | fileIdx | boot (JSON→actual) | trigger | charaLoads | rates |
|---|---|---|---|---|---|---|
| 0 | MAP0_S00/OPEN.DMS | 147 ✓ (enum:149) | map0_s00_2.c:109 ✓ exact | MAP_EVENTS[0]: EventFlag_1/Tick/EventCallback/param 2 = `MapEvent_CutsceneOpening` (map_events.c:13-19; g_MapEventFuncs[2]) ✓ | Chara_Cheryl (map0_s00_2.c:129 `Chara_Load(0, Chara_Cheryl,…)`) ✓ | 6 rows: (4,0,10,22)@142 (6,22,8,26)@154 (7,26,4,72)@162 (8,72,4,72)@167 (9,72,4,72)@172 (10,72,4,72)@177 — all ≡ `g_Cutscene_Timer = MIN(timer + Q12_MULT_PRECISE(g_DeltaTime, Q12(rate)), Q12(cap))` verbatim ✓; timer reset 0 @132 ✓ |
| 1 | MAP0_S01/CAFE.DMS | 28 ✓ (enum:30) | map0_s01_events.c:174 ✓ | [3]: EventFlag_M0S01_CafeCutsceneStarted/Tick/param 3 = `MapEvent_CafeCutscene` ✓ | Chara_Cybil, Chara_AirScreamer ✓ | 18 rows all ≡ `Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(rate), Q12(from), Q12(cap), …)` at the exact lines (208/212/217/251/270/291/299/309/319/329/356/364/369/374/384/389/397/415) ✓ |
| 2 | MAP0_S01/CAFE2.DMS | 29 ✓ (enum:31) | map0_s01_events.c:825 ✓ | [4]: TouchObbFacing/param 5 = `MapEvent_AirScreamerIntroCutscene` ✓ | [] ✓ | 7 rows ≡ MIN idiom @619/643/663/680/693/707/719 ✓ |
| 7 | MAP3_S02/DWSTWY.DMS | 44 ✓ (enum:46) | JSON map3_s02_2.c:317 → ACTUAL :328 (drift −11) | map_events.h[0]: EventFlag_237/Tick/param 5 = `func_800D0608` (g_MapEventFuncs[5], header.c:28) ✓ | [] ✓ (Alessa is `Chara_Spawn`ed @:321, noted) | data EXACT: (2,0,12,60) & (3,0,12,75) ≡ `Event_CutsceneTimerAdvance(&D_800D1FEC, Q12(12.0f), Q12(0.0f), Q12(60.0f)/Q12(75.0f))` @actual 353/358 (JSON cites 342/347, drift −11) |
| 25 | MAP6_S04/PARK.DMS | null (CONTINUATION row — "DMS already in FS_BUFFER_14", boot map6_s04_2.c:1954) ✓ | map6_s04_2.c:1954 ✓ | [6]: EventFlag_443/Tick/param 4 = `func_800E219C` ✓ | [] ✓ | 3 rows ≡ ECTA @2049/2058/2072 exact ✓ |
| 30 | MAP6_S04/AMUSE2B.DMS | 16 ✓ (enum:18) | map6_s04_2.c:3018 ✓ | [13]: EventFlag_451/Tick/param 9 = `func_800E3EF4` ✓ | Chara_Flauros, Chara_Dahlia ✓ | 28 rows all exact at claimed lines ✓ |
| 32 | MAP7_S00/HSPTL6.DMS | 124 ✓ (enum:126) | map7_s00_2.c:140 ✓ | [1]: EventFlag_471/Tick/param 3 = `func_800D0B64` ✓ | [] ✓ | 11 rows exact (rates 2.5/7.5/8.0/6.0 with caps 44/62/65/81/105/150) ✓ |
| 38 | MAP7_S02/KITCHEN1.DMS | 130 ✓ (enum:132) | map7_s02_2.c:1455 ✓ | [22]: TouchAabb/param 16 = `func_800DD2D4` ✓ | Chara_Bloodsucker ✓ | [] (no timer law) ✓ |
| 39 | MAP7_S02/HIDDEN1.DMS | 116 ✓ (enum:118) | map7_s02_2.c:1817 ✓ | [25]: EventFlag_551/Tick/param 20 = `func_800DE1FC` ✓ | Chara_GhostDoctor, Chara_Dahlia, Chara_Kaufmann ✓ | [] ✓ |
| 48 | MAP7_S03/ENDAB.DMS | 47 ✓ (enum:49) | map7_s03_3.c:7289 ✓ | [10]: Tick/param 4 = `func_800E3C48` ✓ | [] ✓ | 15 rows exact @7310…7587 ✓ |
| 49 | MAP7_S03/ENDBB.DMS | 49 ✓ (enum:51) | map7_s03_3.c:7690 ✓ | [10]: Tick/param 4 = `func_800E3C48` ✓ | [] ✓ | 4 rows exact @7710/7714/7745/7792 ✓ |
| 50 | MAP7_S03/ENDC.DMS | 50 ✓ (enum:52) | map7_s03_3.c:7179 ✓ | [11]: Tick/param 5 = `func_800E3D18` ✓ | [] ✓ | 7 rows exact (rates 6.8/12.0/6.5) @7111-7186 ✓ |

The OPEN row (the commit's "spot-verified by the primary"): independently re-verified here —
every field exact (queue @:109 `Fs_QueueStartRead(FILE_ANIM_OPEN_DMS, FS_BUFFER_16)`,
`Dms_HeaderFixOffsets((s_DmsHeader*)FS_BUFFER_16)` @:128, `Chara_Load(0, Chara_Cheryl, …)` @:129,
MAP_EVENTS[0] map_events.c:13-19, rates 6 rows, driver map0_s00_2.c:72). VERIFIED.

`Event_CutsceneTimerAdvance` semantics confirmed vs decomp
include/maps/common/shared/Event_CutsceneTimerAdvance.h (clamp to startTime; += g_DeltaTime*rate;
clamp to endTime; optional autoAdvance) — matches the JSON's {from, rate, cap} + op encoding.

### 2.5 Findings — room_cutscene_table.json
- **F5 MINOR (2 rows: stale boot-site line numbers)** — data correct, citations wrong:
  - MAP2_S01/CHRC.DMS: JSON `"line": 220` → line 220 is `s32 step;`; the actual queue is
    map2_s01_2.c:236 `Fs_QueueStartRead(FILE_ANIM_CHRC_DMS, FS_BUFFER_15);` (drift −16).
  - MAP3_S02/DWSTWY.DMS: JSON `"line": 317` → line 317 is EMPTY; the actual queue is
    map3_s02_2.c:328 `Fs_QueueStartRead(FILE_ANIM_DWSTWY_DMS, FS_BUFFER_24);` (drift −11,
    uniform across the row: rates 342/347→353/358, Dms_HeaderFixOffsets 319→330,
    driver cite 181→192, ARISA/LIGHT/L_INT 378-383→389-394, and the "4/5 scaling" note cites
    :190 which is the `#include "…/Event_CutsceneTimerAdvance.h"` line).
  Both rows' DMS name, FILE_ANIM idx, buffer, driver, trigger, rates data are EXACT vs decomp.
- **F6 MINOR (rate-row line drift in 3 rows)** — 22 of 411 rate rows cite lines that do not
  carry the law text: CHRC (8 rows — 'add' idioms; floor/rate/clamp values verified verbatim in
  the case blocks, e.g. case 6 `if (g_Cutscene_Timer < Q12(1.0f)) {=Q12(1.0f); break;} += …Q12(5.0f);
  if (> Q12(23.0f)) {=Q12(23.0f);}`), HP1F03 (12 rows, drift ~1; e.g. `+= Q12(12.0f)` @185 vs
  cited 186), DWSTWY (2 rows, drift −11). Data exact in all three.
- **F7 INFO (mapEventsSrc ranges off-by-one at the start)** — e.g. JSON
  "src/maps/map0_s00/map_events.c:13-19" while the row block opens at :12 (`// [0]` :11, `{` :12);
  the FIELD VALUES inside the range are exact. Cosmetic.
- Commit claim "every row proven (queue site + driver + trigger + rates)": TRUE in substance
  (all 51 chains exist and all data matches); the LINE NUMBERS in 3 rows are stale (F5/F6).

## 3. extract_drool_tim.py (342 lines) — VERDICT: VERIFIED, byte-reproducible

### 3.1 TIM parse vs PS1 TIM format + repo parsers
- `parse_tim` is byte-for-byte the same as the established family parser
  tools/extract_smoke_tim.py:82 (and extract_acid_tim.py:72): magic 0x10 (u32), flag bpp=0
  (4bpp) + 0x08 (CLUT present) — matches the PS1 TIM spec; CLUT block = 12-byte header
  (len, x, y, w, h) then h rows × w u16; pixel block at 8+blen (PsyQ: block length includes
  its own 12-byte header) with the same 12-byte header; 4bpp nibble expansion
  `[w&0xF, (w>>4)&0xF, (w>>8)&0xF, (w>>12)&0xF]` = low nibble first, left-to-right ✓.
  Same convention as the engine's Fs_QueuePostLoadTim/OpenTIM path (fs_queue.c:643+).
- Real files: EF.TIM = 4bpp, image 128×48, CLUT 1×16 (rect (0,0,16,1)), 3328 B, md5
  07961ae4742dc47c21ec5e226d880882 ✓ (== tool docstring). BLD.TIM = 4bpp, 256×256, CLUT
  16×16 (rect (0,0,16,16)), md5 cdf7c0793a92bf90ccbf29e8315b1a2f ✓ (== docstring).
- Regions: BLD uses CLUT row 1 (`CLUT_ROW_BLD=1`, clut 0x53 → VRAM (304,1)) and u 0..63,
  v 0..255 (64×256 = `g_droolBldIdx[256][64]`); EF whole sheet 128×48 (`g_droolEfIdx[48][128]`),
  CLUT row 0 (clut 0x10E → (224,4)). Independent raw decode cross-check: 0/16384 and 0/6144
  mismatched texels; CLUTs MATCH (BLD row 1, EF row 0).

### 3.2 Ground-truth claims vs decomp (all quoted)
- drool.c:117-120 (droplet): `*(u32*)&(*poly)->u0 = 0x530000; *(u32*)&(*poly)->u1 = 0x6B001F;
  *(u16*)&(*poly)->u2 = 0x1F00; *(u16*)&(*poly)->u3 = 0x1F1F;` → u 0..0x1F, v 0..0x1F,
  clut 0x53, tpage 0x6B ✓.
- drool.c:234-235 (splat frames): `field_16C = (!(field_10.s_1.field_3 & 0x8)) << 5;`
  `field_180 = MIN(field_C.s_2.field_0 / 2456, 7) << 5;` → 2×8 grid, column 0/32, row 0..224 ✓;
  prim stores drool.c:348-351 with `+0x530000` (clut) / `+0x6B0000` (tpage) ✓.
- drool.c:493-496 (strand): `u0 = (field_B*0xC00)+0x010E4000; u1 = (field_B*0xC00)+0x6D407F;
  u2 = +0x4B00; u3 = +0x4B7F;` → u 0..0x7F, v 0x40+12*field_B .. 0x4B+12*field_B, clut 0x010E,
  tpage 0x6D ✓ (0xC00>>8 = 12 per width class; 4 strips fill 48 texels ✓).
- EF.TIM identification (the commit's claim): env_effects.c (src/bodyprog/gfx/) MAP1_S05 case
  (~:142-144) `effectTexFlags = EffectTextureFlag_Fire | EffectTextureFlag_Ef;` and the Ef case
  (~:214-218) `D_800A908C.v = 64; D_800A908C.clutY = CLUT_BASE + 4; Fs_QueueStartReadTim(
  FILE_TIM_EF_TIM, …, &D_800A908C);` ✓; NO_VALUE case (~:125-128) queues BLD.TIM → D_800A9084
  (b_konami.c:43 `Map_EffectTexturesLoad(NO_VALUE);` ✓); NO MAP1_S06 case in the switch ✓
  (cases: NO_VALUE, MAP0_S01, MAP1_S02/03, MAP1_S05, MAP3_S05, MAP4_S01, MAP4_S05, MAP5_S00,
  MAP6_S03, MAPX_S00).
- screen/data.c:112-113: `D_800A9084 = { { 0, 11 }, 0, 0, 304, 0 }` / `D_800A908C = { { 0, 13 },
  0, 0, 224, 0 }` ✓ (tpage 11 / 13, clutX 304 / 224).
- file_enum.USA.inc:1834 `FILE_TIM_EF_TIM = 1832, // TIM/EF.TIM` ✓.
- fs_queue.c:643 `bool Fs_QueuePostLoadTim(s_FsQueueEntry* entry)` ✓ (cited 643-678).
- map1_s05/header.c:59-62 & map1_s06/header.c:64-67: func_6C `Particle_DroolSpawn`, func_70
  `sharedFunc_800CCDD4_1_s05`, func_74 `sharedFunc_800CCE2C_1_s05`, func_78
  `sharedFunc_800CCF30_1_s05` ✓; field_16 = 3/1, field_17 = 0/2 ✓ (map1_s05/header.c:36-37,
  map1_s06/header.c:41-42).
- MINOR stale symbol: docstring "the strand width class = sharedData_800D5BE0_1_s05[i][2]" —
  no `800D5BE0` symbol exists in the current decomp (rg over src/); field_B is set from
  `sharedFunc_800CCE2C_1_s05(arg0,…)` → `field_B = arg0` (drool.c:392). Docstring attribution
  stale; the material law (v = 0x40+12*field_B) is store-verified.

### 3.3 Byte-reproducibility (the commit's generation claim)
- `python3 tools/extract_drool_tim.py tools/../input/EF.TIM tools/../input/BLD.TIM /tmp/…`
  (twice): two runs identical; output BYTE-IDENTICAL to the checked-in src/drool_tim_data.h
  (64143 == 64143 bytes, cmp clean) ✓ — the emitted note embeds the CWD-relative input paths,
  same as the committed header's ("tools/../input/EF.TIM").
- Safety guards exercised: A2 refuse-guard (out == an input TIM → "refusing: out path == an
  input TIM") ✓; missing-EF fallback path emits the documented procedural stand-in with the
  independent VERBATIM/FALLBACK mix (stderr status "EF:FALLBACK BLD:verbatim") ✓; default-out
  guard refuses when src/drool_tim_data.h absent ✓ (per docstring; not triggered here).
- py_compile clean ✓.

## 4. Consumers / wiring at HEAD (c7b4248)
- room_cutscene_table.json: NO consumers (rg src/ tools/ docs/ — only the file's own schema
  string). Unwired ✓ (matches "artifacts for the NEXT integration wave").
- kdt_bgm.py: NO consumers/importers (rg — nothing references it). Staged for the
  "extras.audio.bgm emission (W99-G)" per the commit; consistent.
- drool family: src/sh1_drool.c + src/drool_tim_data.h exist; sh1_drool.c includes
  drool_tim_data.h; Makefile COMPONENTS does NOT list sh1_drool.c and the dependency line does
  not list drool_tim_data.h → NOT wired into the unity build ✓ (matches the commit's
  "NOT yet wired — the call-site integration is the next wave").
- Schema consistency for the future consumer: room_cutscene_table.json follows the
  map_data_table.json convention (schema/version/source/fields/overlays; overlay keys a subset
  of the 43; per-row citations + proven flags). docs/SH1X_EXTRAS_SCHEMA.md documents the
  extras.SH1X container style; no conflicts. No handoff to audit (no consumer exists).

## 5. Commit c5c2d94 claims — status
| Claim | Status |
|---|---|
| kdt_bgm.py "1201 lines" | VERIFIED (wc -l 1201) |
| kdt_bgm.py "py_compile clean" | VERIFIED |
| "g_BgmTaskLoad indexing law ported with cites" | VERIFIED (tables + law, §1.2) |
| "tested against the CDN's real A2/B/J2/C2/I KDTs" | NOT-REPRODUCIBLE (no KDTs/no network in sandbox; walk logic instead verified line-by-line vs decomp) |
| "event stream cross-validated against the prior kdt_parse.py: counts and tick sequences identical on all 5 files" | NOT-REPRODUCIBLE (kdt_parse.py absent; download/w95evidence does not exist) |
| "staged for the extras.audio.bgm emission (the W99-G integration patch)" | VERIFIED as unwired (no consumers) |
| room_cutscene_table.json "23-overlay" | VERIFIED (23) |
| "51 rows" | VERIFIED (51) |
| "44 distinct DMS = exactly the staged corpus" | VERIFIED (set-equal to the 44 FILE_ANIM_*_DMS) |
| "every row proven (queue site + driver + trigger + rates)" | VERIFIED in substance — 49/51 boot lines exact, 389/411 rate lines exact; 3 rows carry stale line numbers (F5/F6) with exact data |
| "The OPEN row spot-verified against the decomp by the primary" | VERIFIED (independently re-verified, §2.4 row 0) |
| drool "compiles standalone 0 warnings" | VERIFIED (cc -std=c99 -Wall -Wextra → 0 warnings, exit 0) |
| "the family's own TIM identified as EF.TIM via EffectTextureFlag_Ef — verified against env_effects.c:142-144" | VERIFIED (§3.2) |
| "NOT yet wired into the unity build" | VERIFIED (Makefile lacks sh1_drool.c) |
| (context note) the TASK brief said d110a41 added input/EF.TIM; git shows EF.TIM entered in c5c2d94 (`git log --follow`: c5c2d94 only) | NOTED (task-brief inaccuracy, no audit impact) |

## 6. Findings index
| ID | Severity | File:line | Summary |
|---|---|---|---|
| F1 | LOW (latent) | tools/kdt_bgm.py:497 vs decomp smf_mid.c readheader | KDT1 branch misses the 32-track cap the decomp applies to all KDT modes; docstring L473 claims the cap |
| F2 | INFO | tools/kdt_bgm.py:962-963 | render_wav docstring attributes "oldest stolen" to voice_check:849-879; voice_check returns free/matching ports, never steals oldest (documented simplification; event stream unaffected) |
| F3 | INFO | tools/kdt_bgm.py:170/211 | placeholder rows (None,-1,0,0,0) vs decomp {0,0,0,0,0}; unreachable by any task index — no impact |
| F4 | INFO | tools/kdt_bgm.py docstring | citation off-by-ones (smf_io.c:14→:15; sd_call.c:1296→:1302); content correct |
| F5 | MINOR | tools/room_cutscene_table.json (MAP2_S01/CHRC boot "line":220; MAP3_S02/DWSTWY boot "line":317) | stale boot-site line numbers (actual :236 / :328); DMS/buffer/fileIdx correct |
| F6 | MINOR | tools/room_cutscene_table.json (CHRC 8 rate rows, HP1F03 12, DWSTWY 2) | 22/411 rate rows cite drifted lines; from/rate/cap data exact in decomp source |
| F7 | INFO | tools/room_cutscene_table.json mapEventsSrc ranges | start off-by-one (e.g. 13-19 vs block open :12); field values exact |
| F8 | INFO | tools/extract_drool_tim.py docstring L25 | "sharedData_800D5BE0_1_s05" symbol does not exist in current decomp (stale name); the 12*field_B law is store-verified |

No CRITICAL/MAJOR findings. Every engine-consumed constant and data table verified
verbatim-exact against the decomp; all three artifacts are deterministic and (for the drool
header) byte-reproducible.
