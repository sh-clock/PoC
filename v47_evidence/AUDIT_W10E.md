# AUDIT W10-E — W99-b map-message engine (commit d110a41)

Agent: Audit_Fleet_W10E_MapMsgEngine · Repo: /home/z/my-project/repos/PoC @ c7b4248 (d110a41 audited)
References: /home/z/my-project/repos/decomp (silent-hill-decomp, VER_USA), /home/z/my-project/repos/swanstation
Date: 2026-12-14 · READ-ONLY audit (no repo modifications; build outputs only)

---

## 0. DELTA VERIFIED

`git show d110a41 --stat`: input/FONT16.TIM (new, 8448 B) · src/fog_poc.c +9 · src/sh1_anm.c +27 ·
src/sh1_dms.c +168 · src/sh1_glyph.c +675 (NEW) · src/sh1_glyph.h +105 (NEW) · src/sh1_main.c +50 ·
src/sh1_mapmsg.c +353 (NEW) · src/sh1_raster.c +4.

**Provenance correction to the task brief:** `src/sh1_drool.c`, `src/drool_tim_data.h`, `input/EF.TIM`
were added by **c5c2d94 (W99-c)**, NOT d110a41 (`git log --oneline -- src/sh1_drool.c` → c5c2d94).
They exist in the tree and were spot-audited anyway (§5).

---

## 1. THE 6 FLEET-FINDING FIXES

### F1 CRITICAL — instance-cap refusal guard — VERIFIED (present + repro'd)
- PoC src/sh1_anm.c:92 `#define ANM_MAX_INSTANCES 16`; :787 `static AnmCharaInst g_anmInsts[ANM_MAX_INSTANCES];`
- Guard (sh1_anm.c:1466-1479, post-diff numbering):
  ```c
  if (instances < 1) instances = 1;
  if (instances > ANM_MAX_INSTANCES - g_anmInstCount)
      instances = ANM_MAX_INSTANCES - g_anmInstCount;
  if (instances < 1) {
      fprintf(stderr, "chara %s: the %d instance slots are all in use — "
              "refusing the add ...\n", glbPath, ANM_MAX_INSTANCES);
      return -1;
  }
  int firstInst = g_anmInstCount;
  ```
- Repro (this tree): `./fog_poc --glb glbs_all/THRFF03.glb --input input --chara glbs_chara/AR.glb
  --chara-count 16 --chara glbs_chara/SRL.glb --shot t=0.5,...` →
  `chara glbs_chara/SRL.glb: the 16 instance slots are all in use — refusing the add (the engine's own actor slots are bounded the same way; drop a --chara-count or a chara)` — exit 0, AR's 16 instances still merge. The pre-fix OOB (`g_anmInsts[16]` read at the old sanity/bind block, e.g. current :1544-1548) is structurally consistent with the commit's wild-deref description.

### F2 MAJOR — OPEN driver terminal states 11-13 — VERIFIED (with timing caveats, see F-7)
- Engine ground truth, decomp src/maps/map0_s00/map0_s00_2.c:161-194:
  state 7 `Event_DisplayMapMsg(false, MAP_MSG(15), ...)`; state 8 `Event_WaitTimer(Q12(0.8f), false)`;
  state 9 `MAP_MSG(16)`; state 10 `if (g_Cutscene_Timer >= Q12(72.0f)) SysWork_StateStepIncrement(0)`;
  state 11 `WaitTimer(Q12(1.5f))`; state 12 `MAP_MSG(19)`; state 13 `WaitTimer(Q12(1.0f))`; default = release.
- PoC src/sh1_dms.c:733-791 implements phases 7..13 + 99 with msgState7/waitState8 0.8/msgState9/
  msgState12/waitState11 1.5/waitState13 1.0; timer-integration (rate rows) unchanged; `ended` now from
  the phase walk (:788-791) instead of the dEnd clamp.
- Messages carried VERBATIM (sh1_dms.c:578-580) vs decomp src/maps/map0_s00/map_msgs.inc:3,4,7 (NTSC):
  - `"~J0(2.5)\tCheryl.__Where_could_you_be? ~E "` — byte-identical (tab, `__`, trailing space incl.)
  - `"~J0(1.5)\tIt's_strange... "` — byte-identical
  - `"~J0(3.0)\tCheryl. ~E "` — byte-identical
- Wait semantics vs decomp events_util.c:88-95:
  `g_SysWork.sysStateStepData[1] += g_DeltaTimeRaw; if (delay < g_SysWork.sysStateStepData[1]) increment`
  ⇔ PoC `p->phaseWait += dt; if (p->phaseWait > dr->waitState8)` (accumulate then strict >) ✓.
  Engine Q12(0.8)=3276, accum 136/tick → 25 ticks (0.833 s); PoC measured 25 ticks ✓.
- Measured phase trace (FOGPOC_CUTTRACE, this tree, t=21 run, 630 ticks):
  phase 7 (msg15) ticks 83..158 = 76 ticks (2.533 s) ✓ commit's "76 ticks (2.53s)";
  phase 8 = 25 ticks (0.833 s) ✓ ".83"; phase 9 (msg16) = 47 ticks (1.567 s) ✓ "1.57";
  timer first 72.00 at tick 429 (commit "431" — ±2, boundary convention);
  phase 11 = 45 ticks (1.5 s) ✓; phase 12 (msg19) = 92 ticks (3.067 s) ✓ "3.07";
  phase 13 = 31 ticks (1.033 s) ✓; phase 99 (ended) tick 598 (19.933 s) ≈ commit "599 (19.97s)".
- Engine-side derivation of msg-15 duration: timer 26 at tick Z (state 6), case 7 first at Z+1 (init
  call, map_msg.c:119 returns Finish), first true case Z+2 (arms 10240), countdown #k at Z+2+k,
  10240-76*136 ≤ 0 at Z+78 → state 8 at Z+79 ⇒ **78 ticks**, vs the PoC's 76 (see F-7).

### F3 MINOR — RunForward neutral 30.0 — VERIFIED
- decomp src/bodyprog/player/player_control.c:441-462: stick-held branch `duration = Q12(32.0f)` (:451);
  no-stick branch `duration = Q12(30.0f)` (:460).
- PoC src/sh1_anm.c:583 now `ANIM_Q12(30.0f)` (was 32.0) with the citation comment at :534-537
  ("RunForward Q12(30.0f) (:450)... not 32.0 (:441 is the stick-HELD branch)") — substance correct;
  the comment's line refs drift by ~9 lines vs the decomp (30.0 is at :460, 32.0 at :451) — cosmetic.

### F4 MINOR — dump summaries +1 — VERIFIED
- sh1_dms.c:902 `printf("cutscene-dump: %d frames ...", d->totalFrames, ...)` (was `totalFrames + 1`)
- sh1_dms.c:1038 `printf("cutscene-light-dump: %d frames ...", d->totalFrames, ...)` (was `+ 1`)

### F5 design note — VERIFIED (documentation present)
- sh1_dms.c:674-681 documents the per-step rate schedule + the one-tick boundary convention
  ("the cap is the ROW'S OWN ... the old last-row-cap form overshot each boundary by up to one tick's
  increment"); the scrub re-derivation documented at sh1_main.c:462-482 + sh1_dms.c:718-731.

### The 6th finding — the '~J(' off-by-one — VERIFIED CORRECT
- decomp text_draw.c:812-855: `code = *++mapMsg; arg = *++mapMsg - '0';` (mapMsg at the arg digit) then
  `mapMsg = mapMsg + 2;` (past the '(' — the parse starts at the first digit) and the digit loop
  `digit *= 10; digit -= '0' - c;` with `fractionDigits` counting post-'.' digits, then
  `digit = Q12(digit); for (i = 0; i < fractionDigits; i++) digit /= 10;` then `mapMsg = mapMsg + 1` (past ')').
- PoC sh1_mapmsg.c:167-192: `s += 3; if (*s == '(') s++;` → first digit; `value = value * 10;
  value -= (int)(('0' - d));`; `t = MAPMSG_Q12((double)value); for (i = 0; i < decimals; i++) t /= 10;`
  → identical math (2.5 → 25 → 102400 → 10240 = Q12(2.5) ✓; 1.5 → 6144 ✓; 3.0 → 12288 ✓).
- Timer countdown: engine map_msg.c:158-162 `if (audioType != None && mapMsgTimer > Q12(0)) mapMsgTimer
  -= g_DeltaTimeRaw` (g_DeltaTimeRaw = 136 Q12 @ 30 Hz lockstep, data.c:71 + game_main.c:292
  Q12_MULT(526,1063)>>12) ⇔ PoC sh1_mapmsg.c:288-291 `m->timerQ12 -= (int32_t)(dt * 4096.0)` with
  dt=1/30 → 136 ✓, clamp ≥ 0 ✓, countdown-before-walk ordering ✓.

---

## 2. sh1_mapmsg.c vs the decomp MAP_MSG system — constant-by-constant

| Constant | decomp | PoC | verdict |
|---|---|---|---|
| MAP_MESSAGE_DISPLAY_ALL_LENGTH | 400 (map_msg.h:8, NTSC) | 400 (sh1_mapmsg.c:92) | ✓ |
| ROLLOUT_ADVANCE | 2 (map_msg.c:45, NTSC) | 2 (:93) | ✓ |
| displayLength clamp | CLAMP(0,400) (map_msg.c:156) | >400 → 400 (:281-283) | ✓ |
| NO_VALUE | -1 (types.h:44) | -1 (:91) | ✓ |
| MapMsgState_Finish | NO_VALUE (map_msg.h:58) | "returns -1" doc; tick returns 0/1 | ✓ |
| Event_DisplayMapMsg <= Idle no-advance | events_util.c:189-193 | doc'd; driver phases | ✓ |
| ~J audioType = arg+1 | text_draw.c:824 | :186 `arg + 1` | ✓ |
| MAP_MSG_UNSKIPPABLE flag = 1<<0, ~J0 → type 1 unskippable | map_msg.h:4, :69 | doc'd; FINISH timer-gated | ✓ |
| FINISH condition (plain ~J0 msg) | map_msg.c:177-178 `(... && mapMsgTimer == Q12(0.0f))` | :308 `rolloutDone && audioType != 0 && timerQ12 <= 0` | ✓ (see F-6 for the rollout edge) |
| ~E → returnCode NO_VALUE, stop | text_draw.c:886-889 | :194-195 | ✓ |
| '\0' → Terminate(1), stop | text_draw.c:905-908 | walk ends at '\0' | ✓ |
| rolloutState=NO_VALUE on returnCode != None && < YesOrNo | map_msg.c:296-299 | rolloutDone latch :302 | ✓ law (±1 budget unit, F-6) |
| ~N newline posY += 16 | text_draw.c:788-810 | :196-204 | ✓ |
| ~D displayLength = 400 | text_draw.c:882-884 | :205-208 | ✓ |
| ~C<n> color = STRING_COLORS[n] | text_draw.c:877-880 | :209-212 | ✓ |
| ~M center / ~T tab x=-120 | text_draw.c:866-875 | skipped, "visual only" (:213-215) | ✗ divergence (part of F-3) |
| ' '/'\t' skip, no consume | text_draw.c:773-777 | :140-143 | ✓ |
| '_' pen += 6, no consume | text_draw.c:767-771 | :144-150 | ✓ |
| budget-- per drawn glyph, early return at <=0 AFTER draw | text_draw.c:911-975 | glyphs++ per glyph | ✓ (±1, F-6) |
| line cap | FONT_12X16_LINE_COUNT_MAX = 9 (text_draw.h:30) | MAPMSG_MAX_LINES = 8 "the engine's line cap" (:99) | ✗ F-5 |
| 21-glyph hard wrap | **NTSCJ only** (Gfx_StringDraw_JP, text_draw.c:1625, inside `#if VERSION_REGION_IS(NTSCJ)` @ :1196) | :225-235 | ✗ F-4 |
| draw position | Gfx_StringPositionSet(40,160) (map_msg.c:143) is **overwritten** by Gfx_MapMsg_StringDraw: vx = -(longestLineWidth>>1) (text_draw.c:706/:745), vy = 76-((widthIdx-1)*16) (case 1, :719-721; positionIdx=1 from Gfx_MapMsg_Reset :1012, no ~L anywhere in the shipped .inc files) → screen x centered per longest line, y = 188-(lines-1)*16 bottom-anchored | fixed (40,160) top-left, lines down (:95-96, :342-344) | ✗ F-3 |
| '\n' handling | NTSC map-msg walk has NO '\n' case → default branch draws garbage glyph idx -29, consumes budget (text_draw.c:765-911) | newline, no consume (:151-160) | ✗ divergence (INFO — unreachable in rows 15/16/19) |
| ~J already-armed skip | `while (arg != ' ' && arg != '\t') arg = *++mapMsg;` (text_draw.c:858-862) | skip to ')' (:187-190) | ✗ divergence (INFO — needs 2+ ~J in one msg) |
| timer countdown dt | g_DeltaTimeRaw = 136 Q12/tick | (int)(dt*4096) = 136 | ✓ |

Layering: engine draws border UNDER fade UNDER text (layer idx 6 = DEFAULT_TEXT_LAYER_IDX,
text_draw.h:34; map-msg OT at `g_OtTags0[buf][6]`, text_draw.c:704) ⇔ PoC sh1_raster.c:1630-1634
`sh1_mapmsg_draw_fb(fb->w, fb->h, fb->rgb)` after border+fade in sh1_cutscene_ui_draw ✓.

FONT16 load: engine at boot (game_main.c:103 `Fs_QueueStartReadTim(FILE_1ST_FONT16_TIM, FS_BUFFER_1,
&g_Font16AtlasImg)`); PoC lazily at first cutscene arm (sh1_main.c:295-323, idempotent, searched
input/anim → input → . → DMS dir) — documented deviation, timing-neutral ✓.

---

## 3. sh1_glyph.c/.h — the FONT16 renderer

- **TIM parse** vs the actual input/FONT16.TIM bytes (od):
  `10 00 00 00` magic 0x10 ✓; `08 00 00 00` flag 0x08 = 4bpp (bits 0-1 clear) + CLUT (bit 3) ✓ matches
  the parser's gates (sh1_glyph.c:204-213); CLUT block bnum 0x2C=44 = 12+2*16 (16x1) ✓, entries
  0000 8842 9084 c698 08a1 ... ffff (a 16-step grey ramp; entry 0 = 0x0000, entry 15 = 0xffff=248 in 8-bit) ✓;
  pixel block bnum 0x200C=8204 = 12+2*256*16, w=256 halfwords (1024 texels) x h=16 ✓ (sh1_glyph.c:257-272).
  File 8448 B; consumed 8256; trailing **192** bytes (banner says "196" — comment arithmetic nit).
- **Atlas geometry**: glyph idx → texel col (idx/21)*256 + (idx%21)*12 (sh1_glyph.c:306-311) — matches the
  engine's u=(idx%21)*12 + tpage=(idx/21)|16 (text_draw.c:294-297/:316-321) with swanstation's tpage decode
  (gpu_hw_shadergen.cpp:241-244: X=(tpage&15)*64 hw, Y=((tpage>>4)&1)*256) → the 4 pages side-by-side,
  one 1024x16 strip at VRAM Y 256+240 ✓ text_draw.h:139-140's "single row with 4-pixel padding every 21st
  glyph" (21*12+4=256) ✓.
- **Nibble order**: `hw >> ((tx & 3) * 4)` = low nibble first (sh1_glyph.c:280-284) — independently
  verified: my own Python decode of 'C' (idx 28) is pixel-identical to the glyph rendered in the shot
  (`....####..#.` / `..##....###.` ... row-for-row).
- **CLUT id**: 0x7FD3 = getClut(304,511) = (511<<6)|(304>>4) ✓ (psyq libgpu.h:263; g_Font16AtlasImg
  clut 304/511, screen/data.c:99).
- **Transparency**: nibble 0 skipped (sh1_glyph.c:348). FONT16 CLUT[0]=0x0000 and swanstation discards
  texels whose 15-bit color == 0x0000 (gpu_hw_shadergen.cpp:1055-1056 `if (VECTOR_EQ(texcol,
  TRANSPARENT_PIXEL_COLOR)) discard;`) — correct for THIS font (no other entry is 0x0000). Note the HW
  rule is color-based, not index-based (INFO).
- **Modulation**: out5 = (T5*K5)>>4 clamp 31, K5 = color8>>3 (sh1_glyph.c:317-323) vs swanstation's
  15-bit law `icolor = (T5 * K8) >> 4 ... >> 3` = (T5*K8)>>7 with the FULL 8-bit vertex color
  (gpu_hw_shadergen.cpp:1082-1088). Exact iff K8%8==0: White (128,128,128) exact ✓; STRING_COLORS[6]
  LightGrey (100,100,100) is the only non-multiple-of-8 entry → ±1/31 error (INFO; the driver path uses
  White only).
- **Dithering**: the engine's font DR_TPage is `setDrawTPage(tPage, 0, 1, ...)` = **dtd=1**
  (psyq libgpu.h:275-281: `(dtd)?0x0200:0` — dithering ON, text_draw.c:321), and swanstation applies the
  4x4 dither to textured sprites' modulated color per-pixel (ApplyDithering, gpu_hw_shadergen.cpp:1084-1087).
  The PoC renders undithered and its banner claims "the engine's DTD bit ... only dithers gouraud
  gradients; a flat-color sprite has none" — **the rationale is wrong and the dither is omitted** (F-8).
- **Tables**: FONT_12X16_GLYPH_WIDTHS 84 entries byte-identical to text_draw.c:48-51 ✓ (idx 56 '_')=0 ✓;
  STRING_COLORS 8x3 byte-identical to text_draw.c:58-66 ✓; GLYPH_TABLE_ASCII_OFFSET 39 ('\'' ) ✓
  (text_draw.h:33); cell 12x16, space 6, columns 21, count 84 ✓ (text_draw.h:22-26).
- **String walk** (sh1_glyph.c:438-479) vs Gfx_StringDraw (text_draw.c:240-347): '!'→'\\', '&'→'^'
  remaps ✓; '\v' 10px ✓; '\x01' posX-- ✓; glyph range 0x27..'z' ✓; sizeCpy-- per glyph ✓; '\n' → line
  start + 16 ✓; inline color codes 1..7 ✓; '\0' stop ✓; literal ' ' falls through (zero advance) ✓.
- **Half-height**: quad (posX, posY*2)..(posX+12, posY*2+30) ✓ (text_draw.c:924-928); the PoC's vertical
  sampling (r*16+15)/30 approximates the GPU's affine floor(15r/29) — 8 of 30 rows differ by one texel
  row (INFO; the driver messages use no ~H).
- **Selftest** (FOGPOC_GLYPH_TEST): built standalone, exit 0:
  ```
  glyph16 selftest: input/FONT16.TIM (8448 bytes)
    CLUT block: dx=0 dy=0 w=16 h=1 (16 BGR555 entries; entry 0 = 0x0000 transparent, entry 15 = 0xffff)
    pixel block: dx=0 dy=0 w=256 halfwords x h=16 -> 1024 x 16 texels (4 texture pages of 256, 21 glyphs of 12px + 4px pad)
    atlas: 84 glyphs, cell 12x16, space 6px, widths: '\''=3 'A'=12 '_'=0
    wrote shots/glyph16_selftest.png (320x224 RGB24)
  ```

---

## 4. NEW VERIFIED FINDINGS

### F-N1 HIGH — uninitialized stack "lines" drawn as garbage glyphs (nondeterministic renders)
sh1_mapmsg.c:329 `char lines[MAPMSG_MAX_LINES][MAPMSG_LINE_MAX];` (in sh1_mapmsg_draw_fb) —
mapmsg_walk initializes only rows 0..nlines (:135 `linebuf[0][0] = 0;`, new rows at :152-157/:197-201,
final `*out = 0` :242). The draw loop :334 `for (int i = 0; i < MAPMSG_MAX_LINES && lines[i][0]; i++)`
reads `lines[i][0]` for i beyond the walk's line count — **uninitialized stack memory**; when nonzero it
is drawn as glyphs through sh1_glyph_string_draw at (40, 160+i*16).
Repro (this tree): two IDENTICAL solo runs
`./fog_poc --glb glbs_all/THRFF03.glb --cutscene-mode OPEN --input input --shot t=3.5,file=...`
→ different PNGs (md5 1c9d71472d57a5e9a493550f3d32e087 vs 032ce2bd31a1984c5db7bde6564c6fc6);
pixel diff = 1020 px, maxdelta 248, bbox (40,192)-(65,223) — i.e. garbage glyph rows at the message
lines 3-4 below msg 15's real 2 lines; one garbage glyph decodes as 'J' (atlas-verified). The "max 248
in the glyph band" proof in the commit message includes this garbage. Not ASAN-visible (uninitialized
read; MSAN territory). Fix shape: zero the array (or bound the loop by the walk's return nlines).

### F-N2 HIGH — multi-shot runs do not reset the cutscene player/UI (state accumulates across shots)
The per-shot "engine-fresh state" block (sh1_main.c:5694-5766: sh1x_anims_reset, anims_bind_invalidate,
prop RNG, water, Playback P, Snow/Fire/Glass/Acid/Smoke, ShEnv, Renderer) does **not** reset
g_cutPlayer (timerQ12/drvPhase/phaseWait/msg/ended) nor the cutscene UI (letterbox/fade) nor the mapmsg
singleton. In the shot loop (sh1_main.c:5804-5850) each shot re-simulates from t=0 while playback_step
→ sh1_dms_player_step (sh1_playback_selfview.c:189) keeps stepping the SAME accumulated player.
Repro: 5-shot run `--shot t=3.5 --shot t=8.0 --shot t=16.5 --shot t=19.0 --shot t=21.5`:
the t=16.5 frame has NO message and the letterbox bars ALREADY RETRACTED (row y0 max=141) — the
pre-W99-F2 symptom — while a solo `--shot t=16.5` shows msg 19 (glyph band 203 px ≥ 200) and bars
present (y0/y12 = 0); solo t=19.0 bars present ✓, solo t=21.5 bars gone ✓ (all matching the commit's
claims — so the claims only reproduce as SEPARATE single-shot processes).
Also `--shot t=1.0 --shot t=3.5` second PNG (16c3ccd2...) ≠ solo t=3.5 (6be1444a...).
Impact: any multi-shot cutscene invocation renders wrong cutscene state for every shot after the first;
undermines the t-series proof methodology.

### F-N3 MED — the map-message draw position law diverges from the engine
Engine (text_draw.c): the (40,160) passed at map_msg.c:143 `Gfx_StringPositionSet(SCREEN_WIDTH / 8,
(SCREEN_HEIGHT / 3) * 2)` (SCREEN 320x240 → (40,160)) is **overwritten** before any glyph is drawn:
- text_draw.c:706 `g_StringPosition.vx = -(g_MapMsg_Widths[0] >> 1);`
- text_draw.c:719-721 (positionIdx 1, the default from Gfx_MapMsg_Reset text_draw.c:1012; no ~L code
  exists in any shipped map_msgs .inc — verified by grep) `g_StringPosition.vy = 76 - ((g_MapMsg_WidthIdx
  - 1) * FONT_12X16_GLYPH_SIZE_Y);`
- text_draw.c:745-748 `g_StringPosition.vx = -(longestLineWidth >> 1); glyphPosX = ...; glyphPosY = ...`
→ the message block is HORIZONTALLY CENTERED (per the widths-table line width incl. the '_' 6px
advances) and BOTTOM-ANCHORED at center-relative y=76 (screen y = 76+112 = 188 for 1 line, lines
stacking UP at 16px).
PoC (sh1_mapmsg.c:95-96, :342-344): fixed x=40 left-aligned, y=160, lines stacking DOWN.
Measured impact: msg 15's engine width = 241 px (widths table + 5×6px '_') → engine x = 160-120 = 40
(coincides) but engine y = 188 vs PoC 160 (**28 px low**); msg 16 (~110 px wide) engine x ≈ 105 vs PoC 40
(**both axes wrong**). The commit's "WHITE at (40,160)" cites the overridden call.

### F-N4 MED — the 21-glyph hard line wrap is JPN-only law misapplied to the USA path
sh1_mapmsg.c:222-235 wraps lines at 21 glyphs citing text_draw.c:1609 — but that `for (glyphIdx = 0;
glyphIdx < 21; )` is in **Gfx_StringDraw_JP**, inside `#if VERSION_REGION_IS(NTSCJ)` (text_draw.c:1196+,
the wrap at :1625). The NTSC Gfx_MapMsg_StringDraw wraps ONLY at ~N (text_draw.c:788-810) with the line
cap 9. Consequence: msg 15 (23 glyphs incl. '.') renders as 2 lines in the PoC
("Cheryl. Where could you b" / "e?") vs ONE centered line "Cheryl. Where could you be?" in the engine.

### F-N5 LOW — MAPMSG_MAX_LINES = 8 vs the engine's 9
sh1_mapmsg.c:99 `#define MAPMSG_MAX_LINES 8 /* the engine's line cap */` vs
text_draw.h:30 `#define FONT_12X16_LINE_COUNT_MAX 9` (NTSC; the walk loop `for (lineIdx = 0; lineIdx <
FONT_12X16_LINE_COUNT_MAX;)` text_draw.c:751). A 9-line message loses its last line in the PoC.

### F-N6 LOW — the rollout-complete latch fires one budget unit early
Engine: the walk early-returns when displayLength <= 0 AFTER drawing a glyph (text_draw.c:964-975), so
the ~E/'\0' returnCode (→ rolloutState = NO_VALUE, map_msg.c:296-299) requires budget strictly GREATER
than the glyph count. PoC sh1_mapmsg.c:302 `if (m->displayLength >= glyphs) m->rolloutDone = 1;` — one
budget unit (1/15 s, one tick for even glyph counts) early. No end-timing effect for the timer-gated
(~J0) driver messages (the ~J timer outlasts the rollout by ~50 ticks); a law divergence nonetheless.

### F-N7 LOW — message phases run 1-2 ticks early vs the engine; doc/code contradiction
- sh1_dms.c:735-746 (case 0: case 7): on the FIRST tick with timer ≥ 26 the code calls
  `sh1_mapmsg_start(&p->msg, dr->msgState7)` AND `sh1_mapmsg_tick(&p->msg, dt)` on the SAME step —
  contradicting sh1_mapmsg.c:250-256's own doc ("the driver calls start() on the state-entry tick,
  tick() from the next tick on"). The engine's state 7 spans 78 ticks (init tick + 77 true cases —
  derived §1); the PoC's measures 76.
- The doc-conform transitions (case 8→9 :753-755, case 11→12 :774-776) start the message on the
  ADVANCE step, one tick before the engine's init tick (the engine's increment takes effect the next
  tick). Net: msg 15 2 ticks early, msgs 16/19 1 tick early; 'ended' at tick 598 (19.933 s) vs the
  engine's ~600 (20.0 s). The commit presents its measured 19.97 s as "the engine's own walk,
  trace-proven tick by tick" — the PoC's own trace reads 19.93 s and the engine's is ~2 ticks later.

### F-N8 LOW — DTD dithering omitted, with an incorrect banner rationale
text_draw.c:321 `setDrawTPage(tPage, 0, 1, ((glyphIdx / FONT_12X16_ATLAS_COLUMN_COUNT) & 0xF) | 16);`
with psyq libgpu.h:279-281 `setDrawTPage(p, dfe, dtd, tpage)` → `_get_mode` sets 0x0200 = **DTD=1
(dithering ON)** for the font sprites. SwanStation applies the 4x4 dither to the modulated color of
textured prims per-pixel (gpu_hw_shadergen.cpp:1084-1087 `icolor = ApplyDithering(uint2(v_pos.xy),
icolor)`). The PoC renders flat undithered values and sh1_glyph.c:39-41 claims "Dithering is not
applicable: the engine's DTD bit on the font DR_TPAGE ... only dithers gouraud gradients; a flat-color
sprite has none" — the bit is SET and the reference emulator dithers flat sprites (±1/31 checkerboard
on the glyph ramp). (The commit's "max 248" is the undithered 31<<3.)

### INFO findings
- **'\n' law** (see §2 table): the NTSC walk treats raw '\n' as a budget-consuming garbage glyph
  (idx -29); the PoC treats it as a free newline. Unreachable in rows 15/16/19 (no raw '\n'); rows
  18/21/25-38 DO contain "\n" after "~N" — a future port of those rows diverges.
- **~J already-armed skip**: engine stops at ' '/'\t' (text_draw.c:858-862), PoC at ')'
  (sh1_mapmsg.c:187-190). Needs 2+ ~J in one message.
- **"msg 16 at 8.0" does not reproduce**: the msg-16 window is ≈6.13-7.70 s (phase 9 ticks 184..230);
  at t=8.0 (solo or multi) no message is visible. Msg 16 IS visible at t=7.0 (313 px ≥ 200 in the band).
  The other t-series claims (msg 15 at 3.5 [876 px, max 248], msg 19 at 16.5, bars at 19.0, gone at
  21.5) reproduce in the SOLO path.
- **glyph_mod5 5-bit color truncation** (see §3): LightGrey (100,100,100) modulates ±1/31 off;
  White exact.
- **The transparency rule is color-based on HW** (any CLUT entry 0x0000); the PoC skips index 0 —
  equivalent for FONT16 (only entry 0 is 0x0000).
- **"trailing 196 bytes"** in the sh1_glyph.c banner — actual 192 (8448-8-44-8204).
- **Boot noise**: the first cutscene arm prints `glyph16 input/anim/FONT16.TIM: cannot read file`
  to stderr for the expected first-candidate miss before `input/FONT16.TIM` loads.
- **Half-height v-sampling approximation** (see §3) — unused by the driver messages.

---

## 5. sh1_drool.c + drool_tim_data.h + input/EF.TIM (W99-c, not d110a41 — spot audit)

What it is: a port of the Split-Head drool particle family (decomp
src/maps/common/particles/drool.c — the falling/splat droplets + the mouth strands, bound into
MAP1_S05/MAP1_S06 overlays).
- Constants vs drool.c: spawn jitters `Rng_AddGeneratedUInt(posX,-32,31)*16`, `(posY,0,63)*16`,
  `(posZ,-32,31)*16`, `field_B=0`, accel 0, `Rng_GenerateUInt(16,47)` radius, `Rng_GenerateUInt(0,15)`
  orientation, FIVE RNG draws in order ✓ (drool.c:24-32 vs sh1_drool.c:377-386); splat brightness
  `MAX(0xFF - age*16/Q12(0.3), 0)` ✓ (drool.c:171 vs :461-464, Q12(0.3)=1228); death `age > 0x4CC0` ✓
  (drool.c:174); growth/row rate 2456 ✓ (drool.c:186/:235); speed decay Q12_ANGLE(180°)=2048 ✓;
  gravity = g_GravitySpeed/2 per tick ✓ (drool.c:64).
- Embedded data byte-verified vs the rip files (independent Python decode):
  - EF.TIM: pixel 32 hw × 48 rows (128×48 texels), flag 0x08; g_droolEfIdx[48][128] = **0/6144 nibble
    mismatches**; g_droolEfClut[16] == EF.TIM CLUT[0..15] exactly ✓.
  - BLD.TIM: pixel 64 hw × 256 rows; g_droolBldIdx[256][64] (the u 0..63 region the prims address) =
    **0/16384 mismatches**; g_droolBldClut == BLD.TIM CLUT **row 1** (entries 16..31) ✓ — matching the
    engine's clut 0x0053 = getClut(304,1) (the droplet prims' clut attribute, drool.c:117-120).
- Full line-by-line of the strand draw/fall math NOT re-derived (outside the audited delta; the module
  carries per-line citations; the spot-checked constants all match).

## 6. BUILD + SMOKE GATES

- `make -j2` → `cc -O2 -std=c99 -Wall -Wextra -Wno-unused-parameter -o fog_poc src/fog_poc.c -lm`,
  **0 warnings** ✓ (grep -ci warning = 0).
- Boot lines (verbatim, `./fog_poc --glb glbs_all/THRFF03.glb --cutscene-mode OPEN --input input ...`):
  ```
  glyph16 input/anim/FONT16.TIM: cannot read file
  mapLink: 7 neighbor room(s) merged (cliff continuation)
  mapData: MAP0_S01 [THR] 15 pts, 176 ct, 23 ev, 0 spawns (0 inst), 3 zones
  [cutscene] input/anim/OPEN.DMS: 1 segments, 73 playback frames (2.43 s @30), origin (-0.80, 0.00, 140.43) m (engine Y-down), camera 73 kf / 0 holds, 1 actor: HERO(67 kf/2 holds)
  [cutscene] FONT16.TIM loaded (the map messages render)
  cutscene: camera track active, rate 1 playback frames / s (total 14.20 s wall) [driver script: the per-step rates]
  [cutscene] auto-actor HERO -> glbs_chara/HERO.glb (the DMS roster's own chara load)
  ```
  (14.20 s wall = 22/10 + 4/8 + 46/4 — the driver's rate schedule ✓.)
- Pixel-verified (solo runs): msg 15 visible t=3.5 (876 px ≥ 150, max 248, bbox from x=40 y=160) ✓;
  msg 16 visible t=7.0 (313 px ≥ 200) ✓ / NOT visible t=8.0 (window ends 7.70 s); msg 19 visible t=16.5
  (203 px ≥ 200) ✓; letterbox bars present t=19.0 (y0/y12/y218 = 0) ✓, retracted/gone t=21.5 (y0=255) ✓.
- `python3 -I tools/tests/cutscene_mode_test.py` → **ALL PASS** (IDENTITY md5
  ebdb203b809ae318aca8dd57f1b9e4ca == ebdb203b809ae318aca8dd57f1b9e4ca at t=9 — no message active at
  t=9, so the garbage bug is invisible to this gate).
- `dms_crosscheck.py` (dumps regenerated from input/anim) → **PASS** (open 73 + amuse1 1220 + park 784
  rows, 0 mismatches) ✓.
- Glyph selftest → exit 0, PNG written ✓ (§3).

## 7. CLAIMS IN THE COMMIT MESSAGE vs REPRODUCTION

| Claim | Verdict |
|---|---|
| 6 fleet findings fixed | F1-F5 + the '(' off-by-one all VERIFIED present/correct (§1) |
| build 0 warnings | ✓ |
| msg 15 visible at t=3.5/5.0, max 248 | ✓ (solo; the 248 band includes the F-N1 garbage rows) |
| msg 16 at 8.0 | ✗ (window 6.13-7.70 s; visible at 7.0) |
| msg 19 at 16.5 | ✓ solo only (multi-shot broken, F-N2) |
| bars still present 19.0 / retracting 20.5 / gone 21.5 | ✓ solo (19.0 present, 21.5 gone verified; 20.5 not re-shot) |
| phase trace 76/.83/1.57/72@431/1.5/3.07/ended 599 | ✓ reproduced as 76/25t/47t/72@429/45t/92t/ended 598 (±2 ticks; see F-N7 — and the engine's own walk is ~2 ticks later than the PoC's) |
| cutscene_mode ALL PASS; dms 14/14*; dms_crosscheck PASS 73+1220+784 | ✓ (crosscheck rerun PASS; cutscene_mode ALL PASS) |
| FONT16 lazy load, graceful absent | ✓ (with the cosmetic first-candidate stderr line) |
| rows 15/16/19 VERBATIM | ✓ byte-identical |
| "WHITE at (40,160)" | ✗ the law (see F-N3) |
| "the 21-glyph hard line wrap (text_draw.c:1609)" | ✗ JPN-only (F-N4) |
