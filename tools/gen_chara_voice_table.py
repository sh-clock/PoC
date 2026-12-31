#!/usr/bin/env python3
"""gen_chara_voice_table.py — build tools/chara_voice_table.json (W110-B:
the chara -> voiceline table).

THE LAW (silent-hill-decomp, every claim cited):
  * XA law: SD_Call(task) with task in [4096,5887] lands in
    Sd_XaAudioPlayTaskAdd (sd_call.c:828-844), xaAudioIdx = task & 0xFFF
    indexes gSDXATable (sd_dat.c:83+); the row's xaFileIdx -> g_FileXaLoc
    (file_info.c:63-74) -> the disc XA file (file_table.USA.inc:2046-2075);
    the drive filter = cdlFilter.file = field_8_24, chan = field_4_24
    (sd_call.c:919-922); the play length = audioLength + 32 VSync ticks
    (sd_call.c:939).
  * Speaker law: the chara the enclosing driver stages — Chara_Spawn/
    Chara_Load/func_800E9260(Chara_X, n) in the same case block (or the
    player when the driver animates only PLAYER_CHARA).  The attribution
    basis is cited per line; the Lisa/BloodyLisa/GhostChildAlessa/Harry/
    Cybil rows are exact (the call site sits in the staged chara's own
    case block).

Every call site below was read in the decomp source today (the survey:
g  grep -rn 'SD_Call(Sfx_XaAudio' + 'SD_Call(4[0-9]{3}|5[0-8]{3})' over
src/ — 21 sites total; sites that only PRELOAD
(Sd_XaPreLoadAudioPreTaskAdd, e.g. map7_s01_2.c:2237) are noted as the
preload of the paired SD_Call site).

T8 (the Lisa monologue pages): the NURSE1 Lisa monologue voicelines are
the finished-message-page SD_Call(audioCmds[i]) rows — the mapmsg law
(events_util.c:564-580, Event_DisplayMapMsgWithAudio): every page that
reaches MapMsgState_Finish fires the map overlay's own audio cmd table
at the running page index.  Those tables (D_800E14E8 / D_800E1500 /
D_800E9CE4) are raw overlay .BIN data (NOT decomp source); the ground
truth is /home/z/my-project/w118/mapmsg_playlists.json.  The 15 unique
ids are expanded into speaker "Lisa" rows below (LISA_MONOLOGUE_DRIVERS).
All 15 resolve to gSDXATable rows on XA/35_26008 (xaFileIdx 7 — the
same rip the 4664/4662 rows decode from, staged at input/xa/).

Output: tools/chara_voice_table.json —
  {schema, charas: {ILM-STEM: {chara, enum, lines: [{sfxId, sfxName,
   row{...}, xaFile, lba, duration..., timeline[], cites[], attribution,
   wavFile}]}}} consumed by ilm2gltf.py (the chara GLB extras' voices
   block) and the corpus tests.

W224 — THE WAVFILE LAW (the XA payload staging closure).  Every line's
`wavFile` = the canonical per-line WAV resource, derived from the
engine's own tables: the row idx (sfxId & 0xFFF — sd_call.c:830's
xaAudioIdxCheck) names the wav inside the rip file's own bucket,
input/xa/wav/<xaFile>/<rowIdx>.wav, and the WAV is the same SwanStation
decode the chara-GLB payload embed runs (tools/xa_adpcm.py
XaRip.decode_stream — the cdlFilter (file,chan) law sd_call.c:919-922,
the seek at the row's own sector sd_call.c:933-943, the audioLength+32
window) — PCM16 stereo at the stream's native rate via xa_adpcm.
wav_bytes.  The field rides a line ONLY when its rip file resolves in a
searched root AND its stream decodes >= 1 sector there (never a dangling
reference); the search order = the stitched dir first (the W133
reconstruction closes the raw slices' short tails), input/xa last —
with input/xa staging the complete g_FileXaLoc[1..8] voice set every
line resolves.  --emit-wavs materializes the wavs themselves (the
derived staging — regenerable, gitignored, the same class as glbs/;
the tracked SOURCE is the rip, the tracked player payload is the GLB
EXTRAs embed — the wav dir is the per-line inspection/listening form).

Usage: python3 tools/gen_chara_voice_table.py [--decomp DIR] [--out FILE]
            [--xa-root DIR ...] [--emit-wavs]
"""

import argparse
import json
import logging
import os
import re
import sys

log = logging.getLogger("gen_chara_voice_table")

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from xa_adpcm import (XaRip, parse_gsd_xa_table, parse_file_xa_loc,
                      parse_xa_file_table, wav_bytes)

DECOMP_DEFAULT = "/home/z/my-project/repos/silent-hill-decomp"

# ---------------------------------------------------------------------------
# The surveyed call sites — every row hand-verified in the decomp source.
# (file, line, sfxId, sfxEnum-or-raw, speaker chara enum, attribution
# basis, timeline DMS/driver note)
# ---------------------------------------------------------------------------
SITES = [
    # --- Cybil: the cafe intro (CAFE.DMS cutscene, Chara_Cybil spawned at
    # map0_s01_events.c:40; the call sits in cybilChara's own case block,
    # right after Event_CharaAnimCmdExecute(&cybilChara, 7) at :304).
    dict(file="src/maps/map0_s01/map0_s01_events.c", line=305,
         sfxId=4108, sfxEnum="Sfx_XaAudio12", speaker="Chara_Cybil",
         basis="MapEvent_CafeCutscene case 22: the call follows "
               "Event_CharaAnimCmdExecute(&cybilChara, 7) at :304; Cybil "
               "spawned at :40 (Chara_Spawn(Chara_Cybil, ...))",
         dms="CAFE.DMS"),
    # --- Harry: the phone-call cutscenes (map1_s02, the player's own XA
    # lines; no NPC staged - the drivers animate PLAYER_CHARA only).
    dict(file="src/maps/map1_s02/map1_s02.c", line=706,
         sfxId=4149, sfxEnum="Sfx_XaAudio53", speaker="Chara_Harry",
         basis="MapEvent_CutscenePhoneCall case 0: the player's phone "
               "line; the driver stages no NPC",
         dms=None),
    dict(file="src/maps/map1_s02/map1_s02.c", line=800,
         sfxId=4150, sfxEnum="Sfx_XaAudio54", speaker="Chara_Harry",
         basis="MapEvent_CutscenePhoneCall case 14 (the second phone "
               "call; Sd_XaPreLoadAudioPreTaskAdd(Sfx_XaAudio54) at :796)",
         dms=None),
    dict(file="src/maps/map1_s02/map1_s02.c", line=938,
         sfxId=4152, sfxEnum="Sfx_XaAudio56", speaker="Chara_Harry",
         basis="func_800DBB7C case 0: the player's line; no NPC staged",
         dms=None),
    # --- Harry: the UFO ending (map6_s02 func_800D0500 - the UFO4/UFO5
    # TIM sequence; the player is the only staged chara).
    dict(file="src/maps/map6_s02/map6_s02_2.c", line=691,
         sfxId=4661, sfxEnum="Sfx_XaAudio565", speaker="Chara_Harry",
         basis="func_800D0500 case 6 (the UFO ending; "
               "Sd_XaPreLoadAudioPreTaskAdd at :684); no NPC staged",
         dms=None),
    dict(file="src/maps/map6_s02/map6_s02_2.c", line=773,
         sfxId=4658, sfxEnum="Sfx_XaAudio562", speaker="Chara_Harry",
         basis="func_800D0500 case 17 (the UFO ending credits song, "
               "audioLength 10404 ticks ~= 173 s)",
         dms=None),
    # --- Lisa: the final monologue (NURSE1.DMS, Chara_Lisa spawned at
    # map7_s01_2.c:270; the call at case 15 is Lisa's speech, BEFORE the
    # case-19 Chara_BloodyLisa load that swaps her model).
    dict(file="src/maps/map7_s01/map7_s01_2.c", line=326,
         sfxId=4664, sfxEnum="Sfx_XaAudio568", speaker="Chara_Lisa",
         basis="func_800D725C (NURSE1) case 15; Chara_Spawn(Chara_Lisa) "
               "at :270; the Chara_BloodyLisa load that follows (:343, "
               "case 19) is the model swap AFTER the speech",
         dms="NURSE1.DMS"),
    # --- BloodyLisa: the death cutscene (NURSE2.DMS, Chara_BloodyLisa
    # spawned at map7_s01_2.c:415 — the only instance the BLISA model is
    # used in a cutscene; the raw-number call SD_Call(4662) at case 10).
    dict(file="src/maps/map7_s01/map7_s01_2.c", line=484,
         sfxId=4662, sfxEnum=None, speaker="Chara_BloodyLisa",
         basis="func_800D7A60 (NURSE2, the Lisa death cutscene) case 10; "
               "Chara_Spawn(Chara_BloodyLisa) at :415; the DMS actor "
               "roster is HERO+BLS (:554-555)",
         dms="NURSE2.DMS"),
    # --- GhostChildAlessa: the nowhere hallway spawn (the ghost child
    # screams as she appears; spawned at map7_s01_2.c:2236).
    dict(file="src/maps/map7_s01/map7_s01_2.c", line=2244,
         sfxId=4665, sfxEnum="Sfx_XaAudio569",
         speaker="Chara_GhostChildAlessa",
         basis="Map_WorldObjectsUpdate MAP_CHUNK_CELL(-2,-1): the call "
               "follows Chara_Spawn(Chara_GhostChildAlessa) at :2236 "
               "(the preload rode the same spawn at :2237)",
         dms=None),
    # --- the map7_s02 twins (the same two cutscenes in the second Nowhere
    # school overlay).
    dict(file="src/maps/map7_s02/map7_s02_2.c", line=460,
         sfxId=4664, sfxEnum="Sfx_XaAudio568", speaker="Chara_Lisa",
         basis="func_800DA248 (NURSE1@MAP7_S02) case 15; Chara_Lisa "
               "staged by the driver",
         dms="NURSE1.DMS"),
    dict(file="src/maps/map7_s02/map7_s02_2.c", line=619,
         sfxId=4662, sfxEnum=None, speaker="Chara_BloodyLisa",
         basis="func_800DAA4C (NURSE2@MAP7_S02) case 10; "
               "Chara_Spawn(Chara_BloodyLisa) at :549",
         dms="NURSE2.DMS"),
    dict(file="src/maps/map7_s02/map7_s02_2.c", line=957,
         sfxId=4699, sfxEnum="Sfx_XaAudio603",
         speaker="Chara_GhostChildAlessa",
         basis="func_800DBB34 case 6: the call follows "
               "Event_CharaAnimCmdExecute(&NPC_CHARA(0), 11) at :956; "
               "Chara_Spawn(Chara_GhostChildAlessa) at :951",
         dms=None),
    # --- Harry: the scripted scream (func_800DD2D4 case 7, the player's
    # anim-time-gated scream; the SAME XA row the instant-death state
    # plays below).
    dict(file="src/maps/map7_s02/map7_s02_2.c", line=1554,
         sfxId=4731, sfxEnum="Sfx_XaAudio635", speaker="Chara_Harry",
         basis="func_800DD2D4 case 7: the player's scream (anim time "
               ">96); no NPC staged",
         dms=None),
    # --- the finale (map7_s03_3.c): the ending cast.  596/612 ride the
    # BloodyIncubator staging, 600/606 the Incubator staging, 602 the
    # EndingCybil scene (ENDC.DMS), 657 the final EndingCybil exchange.
    dict(file="src/maps/map7_s03/map7_s03_3.c", line=5968,
         sfxId=4696, sfxEnum="Sfx_XaAudio600", speaker="Chara_Incubator",
         basis="func_800E4714 case 16: the call block follows "
               "func_800E9260(Chara_Incubator, 1) staging and the "
               "NPC_CHARA(1) anims (attribution: the staged chara)",
         dms=None),
    dict(file="src/maps/map7_s03/map7_s03_3.c", line=6314,
         sfxId=4702, sfxEnum="Sfx_XaAudio606", speaker="Chara_Incubator",
         basis="func_800E514C case 30: the call block stages "
               "func_800E9260(Chara_Incubator, 3) + "
               "func_800E9444(Chara_Incubator, &NPC_CHARA(4)) "
               "(attribution: the staged chara)",
         dms=None),
    dict(file="src/maps/map7_s03/map7_s03_3.c", line=6647,
         sfxId=4692, sfxEnum="Sfx_XaAudio596",
         speaker="Chara_BloodyIncubator",
         basis="func_800E62CC case 3: the preload (:6642) follows "
               "func_800E9260(Chara_BloodyIncubator, 5) (attribution: "
               "the staged chara)",
         dms=None),
    dict(file="src/maps/map7_s03/map7_s03_3.c", line=6878,
         sfxId=4753, sfxEnum="Sfx_XaAudio657",
         speaker="Chara_EndingCybil",
         basis="func_800E62CC case 36: the block stages "
               "func_800E9260(Chara_EndingCybil, 4) / "
               "func_800E9444(Chara_EndingCybil, g_SysWork.npcs) "
               "(attribution: the staged chara)",
         dms=None),
    dict(file="src/maps/map7_s03/map7_s03_3.c", line=7104,
         sfxId=4698, sfxEnum="Sfx_XaAudio602",
         speaker="Chara_EndingCybil",
         basis="func_800E7380 (ENDC.DMS scene): the driver stages "
               "func_800E9260(Chara_EndingCybil, 5) (attribution: the "
               "staged chara; the ENDC cutscene's own actor)",
         dms="ENDC.DMS"),
    dict(file="src/maps/map7_s03/map7_s03_3.c", line=7330,
         sfxId=4708, sfxEnum="Sfx_XaAudio612",
         speaker="Chara_BloodyIncubator",
         basis="func_800E787C (ENDAB.DMS scene) case 6: "
               "func_800E9260(Chara_BloodyIncubator, 5) at the scene "
               "head (attribution: the staged chara)",
         dms="ENDAB.DMS"),
    # --- Harry: the instant-death scream (Player_LogicUpdate's
    # PlayerState_InstantDeath — the player's own XA line, raw number).
    dict(file="src/bodyprog/player/player_control.c", line=2374,
         sfxId=4731, sfxEnum=None, speaker="Chara_Harry",
         basis="Player_LogicUpdate case PlayerState_InstantDeath "
               "controlState 0: the player's death scream",
         dms=None),
]

# ---------------------------------------------------------------------------
# T8: the NURSE1 Lisa monologue message-page voicelines.  The dialog driver
# (Event_DisplayMapMsgWithAudio) fires one SD_Call(audioCmds[i]) per
# FINISHED message page (events_util.c:564-580: MapMsgState_Finish ->
# SD_Call(audioCmds[*audioIdx]); *audioIdx += 1), so the monologue's
# voicelines ride the map overlay's own audio cmd tables — raw u16 data
# symbols, NOT decomp source (the decomp only shows the &table operand at
# the call site).  Ground truth: /home/z/my-project/w118/mapmsg_playlists
# .json (the extracted per-page audio cmd tables).  Every one of the 15
# unique ids was verified to resolve a live gSDXATable row on xaFileIdx 7
# = XA/35_26008 (g_FileXaLoc[7] = 0x1096F) — the same rip the existing
# 4664/4662 Lisa rows decode from (staged locally at input/xa/35_26008,
# the stage_game_rip.sh CDN law), so the GLB factory resolves every
# payload.  No Sfx_XaAudio* enum exists for these ids in sfx_ids.h (the
# playlists carry raw ids) — the rows carry the raw-call convention, the
# same law as the 4662 row.
# ---------------------------------------------------------------------------
# the shared consumption law (verbatim events_util.c:564-580) — cited in
# every monologue row's cites[]
_EVENTS_UTIL_LAW = (
    "src/bodyprog/events/events_util.c:564-580 Event_DisplayMapMsgWithAudio"
    " — the finished page fires SD_Call(audioCmds[*audioIdx]) at "
    "MapMsgState_Finish and *audioIdx += 1 (events_util.c:575-578; the "
    "page counter D_800E2C64/D_800EB6B0 resets to 0 at the driver's case 0:"
    " map7_s01_2.c:233 / map7_s02_2.c:370)")

LISA_MONOLOGUE_DRIVERS = [
    # NURSE1@MAP7_S01 — func_800D725C (map7_s01_2.c): the 5 dialog calls
    # consume D_800E14E8 (14 cmds) in order; the staged speaker is the
    # driver's own Chara_Lisa (:243 Chara_Load, :270 Chara_Spawn).
    dict(
        file="src/maps/map7_s01/map7_s01_2.c", line=274,
        cite="src/maps/map7_s01/map7_s01_2.c:274/:284/:301/:305/:313",
        dms="NURSE1.DMS", table="D_800E14E8",
        ids=[4690, 4677, 4686, 4670, 4669, 4685, 4679, 4689, 4672, 4673,
             4682, 4671, 4665, 4683],
        basis=("func_800D725C (NURSE1@MAP7_S01) cases 4/6/9/10/12: "
               "Event_DisplayMapMsgWithAudio(17/17/18/24/27, &D_800E2C64, "
               "&D_800E14E8) at :274/:284/:301/:305/:313 — every finished "
               "message page fires SD_Call(D_800E14E8[*D_800E2C64]), "
               "*audioIdx += 1 (events_util.c:564-580; the page counter "
               "resets at case 0, map7_s01_2.c:233); the staged speaker "
               "is Chara_Lisa (Chara_Load at :243, Chara_Spawn at :270 — "
               "the same case chain that later fires the case-15 "
               "SD_Call(Sfx_XaAudio568))"),
        tailCite=("map7_s01_2.c:274 — the &D_800E14E8 operand (the raw "
                  "map-overlay audio cmd table, 14 entries; values "
                  "[4690,4677,4686,4670,4669,4685,4679,4689,4672,4673,"
                  "4682,4671,4665,4683] per the w118 mapmsg_playlists.json "
                  "ground truth)"),
    ),
    # map7_s01 func_800D889C: the second Lisa dialog — D_800E1500 =
    # [4665, 4683] (both ids already ride D_800E14E8's tail).  The driver
    # has NO EventCallback row in map7_s01/map_events.c
    # (g_MapEventFuncs[10] = func_800D889C, header.c:35 — eventParam 10
    # is bound only to a SysState_LoadRoom row) — the honest note.
    dict(
        file="src/maps/map7_s01/map7_s01_2.c", line=701,
        cite="src/maps/map7_s01/map7_s01_2.c:701",
        dms=None, table="D_800E1500",
        ids=[4665, 4683],
        basis=("func_800D889C case 1: Event_DisplayMapMsgWithAudio(15, "
               "&D_800E2C64, &D_800E1500) at :701 — the second Lisa "
               "dialog (its two pages close the NURSE1 monologue's own "
               "playlist ids); every finished page fires "
               "SD_Call(D_800E1500[*D_800E2C64]) (events_util.c:564-580). "
               "NOTE the driver carries no EventCallback row in map7_s01/"
               "map_events.c (g_MapEventFuncs[10], unbound — header.c:35); "
               "the speaker attribution rides the D_800E14E8 rows (the "
               "same ids close Lisa's NURSE1 monologue playlist)"),
        tailCite=("map7_s01_2.c:701 — the &D_800E1500 operand (the raw "
                  "map-overlay audio cmd table, 2 entries [4665,4683] per "
                  "the w118 mapmsg_playlists.json ground truth)"),
    ),
    # NURSE1@MAP7_S02 — func_800DA248 (map7_s02_2.c): the 5 dialog calls
    # consume D_800E9CE4 (13 cmds) in order; the staged speaker is the
    # driver's own Chara_Lisa (:380 Chara_Load, :406 Chara_Spawn).
    dict(
        file="src/maps/map7_s02/map7_s02_2.c", line=410,
        cite=("src/maps/map7_s02/map7_s02_2.c:"
               "410-412/:420-421/:435/:439/:447-448"),
        dms="NURSE1.DMS", table="D_800E9CE4",
        ids=[4690, 4677, 4686, 4670, 4669, 4685, 4679, 4689, 4672, 4673,
             4682, 4671, 4660],
        basis=("func_800DA248 (NURSE1@MAP7_S02) cases 4/6/9/10/12: "
               "Event_DisplayMapMsgWithAudio(MAP_MSG(111)/111/112/118/121, "
               "&D_800EB6B0, &D_800E9CE4) at :410/:420/:435/:439/:447 — "
               "every finished message page fires "
               "SD_Call(D_800E9CE4[*D_800EB6B0]), *audioIdx += 1 "
               "(events_util.c:564-580; the page counter resets at case 0, "
               "map7_s02_2.c:370); the staged speaker is Chara_Lisa "
               "(Chara_Load at :380, Chara_Spawn at :406 — the same case "
               "chain that later fires the case-15 SD_Call(Sfx_XaAudio568))"),
        tailCite=("map7_s02_2.c:410 — the &D_800E9CE4 operand (the raw "
                  "map-overlay audio cmd table, 13 entries; values "
                  "[4690,4677,4686,4670,4669,4685,4679,4689,4672,4673,"
                  "4682,4671,4660] per the w118 mapmsg_playlists.json "
                  "ground truth)"),
    ),
]

# expand the monologue pages into SITES rows (one site per (id, driver);
# the first driver seen per id also carries the shared consumption-law
# cite; the per-id playlist position rides the basis string)
_LISA_SEEN = set()
for _drv in LISA_MONOLOGUE_DRIVERS:
    for _pos, _sid in enumerate(_drv["ids"]):
        _first = _sid not in _LISA_SEEN
        _LISA_SEEN.add(_sid)
        _tails = [_drv["tailCite"]]
        if _first:
            _tails.insert(0, _EVENTS_UTIL_LAW)
        SITES.append(dict(
            file=_drv["file"], line=_drv["line"],
            sfxId=_sid, sfxEnum=None, speaker="Chara_Lisa",
            basis=_drv["basis"] + ("; this page's cmd = %s[%d] = %d "
                                   "(audioIdx counter value %d of %d)"
                                   % (_drv["table"], _pos, _sid, _pos,
                                      len(_drv["ids"]))),
            dms=_drv["dms"], cite=_drv["cite"], tailCites=_tails))
del _LISA_SEEN, _drv, _pos, _sid, _first, _tails

# ---------------------------------------------------------------------------
# W134-B4finale: THE ENDING-FAMILY PLAYLIST ROWS (the same raw-overlay law
# as the T8 Lisa rows above — the finale drivers' msg playlists are raw
# .BIN data; the decomp source carries only the &table operand at the call
# sites).  The ground truth is the LIVE MAP7_S03.BIN extraction (the W120
# overlay-base law: array VA - 0x800C9578; the values below are re-verified
# against the BIN in main() whenever it is staged — fail-loud, never
# trusted silently).
#
# THE PRELUDE (LAST12 part 1 — func_800E3F30, the two-fn driver's first
# half; the W134-A6/A7 records' "Cybil prelude"): D_800ED768[10] = the 9
# XA ids + the 0 terminator (the array runs to g_Cutscene_MapMsgAudioCmds
# = 0x800ED77C — the USA sym gap law: 0x14 bytes = 10 u16 entries),
# consumed by the driver's four msgs (15/21/22/23, cases 5/7/12/15 at
# map7_s03_3.c:5765/:5773/:5795/:5812).  The case-0 staging:
#   func_800E9260(Chara_EndingCybil,   1) :5725 + slot NPC0 :5729
#   func_800E9260(Chara_Alessa,        2) :5726 + slot NPC2
#   func_800E9260(Chara_EndingDahlia,  3) :5727 + slot NPC1 :5730
# The page-run law (gen_driver_semantics.py:2179-2206: the page chain
# walks MAP_MESSAGES[msgIdx] until the ~E page, inclusive) distributes the
# playlist exactly as the engine's own g_Cutscene_MapMsgAudioIdx walk
# (reset at case 0 :5723; one SD_Call per finished page, events_util.c:
# 564-580):
#   * msgs 15..20 (the ~E-terminated run) = DAHLIA's final-meeting
#     monologue ("I was shocked to realize the talisman of Metraton was
#     being used.  In spite of the lost soul returning at last, just a
#     little longer and all would have been for naught.  It's all because
#     of that man.  We must be thankful to him.  Even though Alessa has
#     been stopped, his little girl still has to go.  What a pity...") —
#     4724/4750/4723/4706/4764/4700 in page order -> Chara_EndingDahlia.
#   * msg 21 "Freeze!" — 4796 -> Chara_EndingCybil (the exchange's
#     animated actor is NPC0 EndingCybil: SetState 21 :5746 -> 22 :5782;
#     the gun-draw interjection).
#   * msg 22 "What in the devil's name...!" — 4807 -> Chara_EndingCybil
#     (CONFIDENCE NOTE, inferred: the case-11 flash func_800D6804(
#     &NPC_CHARA(1) Dahlia -> &NPC_CHARA(0) Cybil) :5792 precedes the
#     line and NPC0's SetState 23 :5801 follows it — the struck-actor
#     reading; the audio's f0 profile (p25 234 Hz over 9 voiced frames)
#     matches the 4796 Cybil class (p25 218 Hz), not the Dahlia monologue
#     class (p25 142-183 Hz); the alternative reading is Dahlia's retort
#     to the gun — the row carries the ambiguity note).
#   * msg 23 (the empty ~J0(1.1) ~E interstitial) consumes D_800ED768[9]
#     = the 0 terminator — SD_Call(0), no audio fires (the honest note:
#     the array's terminator is the 10th page's own cmd).
#
# THE ENDC PLAYLIST (func_800E8D20 — ENDC.DMS, the ending-C driver):
#   D_800ED9B4[2] = [4814, 4815], consumed by the driver's single msg (98,
#   case 10 at map7_s03_3.c:7956).  The msg-98 page run = MAP_MESSAGES[98]
#   / [99]: "Harry." / "Go. " — the dying EndingCybil's farewell (the
#   driver's ONLY staged chara is Chara_EndingCybil: func_800E9444(
#   Chara_EndingCybil, &NPC_CHARA(0)) at :7896; the case-5/8 anims NPC0
#   25/28 + PLAYER 173/172 :7966/:7984).  -> Chara_EndingCybil, both rows.
# ---------------------------------------------------------------------------
_PRELUDE_MONOLOGUE = [   # (sfxId, msgIdx, the verbatim page text)
    (4724, 15, "I was shocked to realize the talisman of Metraton "
                "was being used"),
    (4750, 16, "In spite of the lost soul returning at last,"),
    (4723, 17, "Just a little longer and all would have been for "
                "naught."),
    (4706, 18, "It's all because of that man. We must be thankful to "
                "him."),
    (4764, 19, "Even though Alessa has been stopped,"),
    (4700, 20, "his little girl still has to go. What a pity..."),
]

for _pos, (_sid, _mi, _txt) in enumerate(_PRELUDE_MONOLOGUE):
    SITES.append(dict(
        file="src/maps/map7_s03/map7_s03_3.c", line=5765,
        sfxId=_sid, sfxEnum=None, speaker="Chara_EndingDahlia",
        basis=("func_800E3F30 (the LAST12 two-fn driver's prelude half) "
               "case 5: Event_DisplayMapMsgWithAudio(15, "
               "&g_Cutscene_MapMsgAudioIdx, &D_800ED768) at "
               "map7_s03_3.c:5765 — the msg-15 page run (MAP_MESSAGES"
               "[15..20], the ~E terminator on page 20) fires "
               "D_800ED768[audioIdx++] per finished page (events_util.c:"
               "564-580); this row = page %d of the monologue "
              "(MAP_MESSAGES[%d]: '%s') — DAHLIA's final-meeting "
               "monologue; the staged speaker is Chara_EndingDahlia "
               "(func_800E9260(Chara_EndingDahlia, 3) + func_800E9444("
               "Chara_EndingDahlia, &NPC_CHARA(1)), map7_s03_3.c:5727/"
               ":5730 — the case-0 staging of this same state machine)"
               % (_pos, _mi, _txt)),
        dms="LAST12.DMS",
        cite="src/maps/map7_s03/map7_s03_3.c:5765 (func_800E3F30, case 5)",
        tailCites=[
            "MAP7_S03.BIN D_800ED768[10] @ VA 0x800ED768 (array VA - "
            "0x800C9578, the W120-proven overlay-base law; the array "
            "runs to g_Cutscene_MapMsgAudioCmds = 0x800ED77C, the USA "
            "sym gap law, 10 u16 entries) = [4724,4750,4723,4706,4764,"
            "4700,4796,4775,4807,0]",
            _EVENTS_UTIL_LAW,
            "MAP7_S03.BIN MAP_MESSAGES[%d] @ 0x800ECFEC+%d (the map7_s03 "
            "sym: 'type:u32 size:0x190' — 100 msg pointers), the string "
            "at ptr[%d]-0x800C9578: '%s'" % (_mi, _mi * 4, _mi, _txt),
        ]))
del _pos, _sid, _mi, _txt

SITES.append(dict(
    file="src/maps/map7_s03/map7_s03_3.c", line=5773,
    sfxId=4796, sfxEnum=None, speaker="Chara_EndingCybil",
    basis=("func_800E3F30 (the LAST12 prelude) case 7: "
           "Event_DisplayMapMsgWithAudio(21, &g_Cutscene_MapMsgAudioIdx, "
           "&D_800ED768) at map7_s03_3.c:5773 — the msg-21 page (the "
           "~E-terminated single page 'Freeze!', MAP_MESSAGES[21]); the "
           "exchange's animated actor is NPC0 EndingCybil (SetState 21 "
           ":5746 -> 22 :5782 — the gun-draw interjection; the case-0 "
           "staging func_800E9260(Chara_EndingCybil, 1) + func_800E9444("
           "Chara_EndingCybil, &NPC_CHARA(0)), :5725/:5729)"),
    dms="LAST12.DMS",
    cite="src/maps/map7_s03/map7_s03_3.c:5773 (func_800E3F30, case 7)",
    tailCites=[
        "MAP7_S03.BIN D_800ED768[6] = 4796 (the array extraction law: "
        "VA 0x800ED768 - 0x800C9578; the msg-15 page run consumed "
        "entries 0..5, this is the msg-21 page's own cmd)",
        _EVENTS_UTIL_LAW,
        "MAP7_S03.BIN MAP_MESSAGES[21]: '~J0(1.2)\tFreeze! ~E '",
    ]))

SITES.append(dict(
    file="src/maps/map7_s03/map7_s03_3.c", line=5795,
    sfxId=4775, sfxEnum=None, speaker="Chara_EndingCybil",
    basis=("func_800E3F30 (the LAST12 prelude) case 12: "
           "Event_DisplayMapMsgWithAudio(22, &g_Cutscene_MapMsgAudioIdx, "
           "&D_800ED768) at map7_s03_3.c:5795 — the msg-22 page ('What in "
           "the devil's name...!', MAP_MESSAGES[22]); the array's own "
           "cursor law (events_util.c:564-580: each page-FINISH fires "
           "audioCmds[*audioIdx++] — the caller's static idx shared across "
           "all four displays, reset ONCE at case 0 :5723) puts D_800ED768"
           "[7] = 4775 on this page (entries 0..5 = the msg-15 run, [6] = "
           "msg-21's 4796, [7] = msg-22's, [8] = msg-23's 4807); "
           "ATTRIBUTION CONFIDENCE: inferred — the case-11 flash "
           "func_800D6804(&NPC_CHARA(1) Dahlia -> &NPC_CHARA(0) Cybil) at "
           ":5792 precedes the line and NPC0 EndingCybil's SetState 23 at "
           ":5801 follows it (the struck-actor reading: the flash strikes "
           "Cybil and the struck actor's cry rides the struck anim); the "
           "alternative reading is Dahlia's retort to the gun — the "
           "ambiguity is carried on the row (the W135-B4 fix: this row "
           "was missing entirely — the enum has no Sfx_XaAudio679 name, "
           "the generator's enum-name dependency skipped it while the "
           "engine's own gSDXATable[679] = {8,0,0,0,8435,3,183,20} is a "
           "live XA line)"),
    dms="LAST12.DMS",
    cite="src/maps/map7_s03/map7_s03_3.c:5795 (func_800E3F30, case 12)",
    tailCites=[
        "MAP7_S03.BIN D_800ED768[7] = 4775 (the array extraction law: "
        "VA 0x800ED768 - 0x800C9578; the msg-22 page's own cmd — the "
        "msg-15 page run consumed entries 0..5, [6] is the msg-21 cmd)",
        _EVENTS_UTIL_LAW,
        "MAP7_S03.BIN MAP_MESSAGES[22]: \"~J0(2.6)\tWhat_in_the_"
        "devil's_name...! ~E \"",
        "gSDXATable[679] @ sd_dat.c:763: { 8, 0, 0, 0, 8435, 3, 183, 20 } "
        "— the sector-8435/chan-3/file-20 line on XA 40_10384, 183 "
        "ticks (3.05 s; the ~J0(2.6) page timer), contiguous after "
        "HERO's row 678 (sector 8428..8435)",
    ]))

SITES.append(dict(
    file="src/maps/map7_s03/map7_s03_3.c", line=5812,
    sfxId=4807, sfxEnum=None, speaker="Chara_EndingCybil",
    basis=("func_800E3F30 (the LAST12 prelude) case 15: "
           "Event_DisplayMapMsgWithAudio(23, &g_Cutscene_MapMsgAudioIdx, "
           "&D_800ED768) at map7_s03_3.c:5812 — the msg-23 page (the "
           "~E-terminated empty page '~J0(1.1)\t~E ', MAP_MESSAGES[23]; "
           "the array's cursor law puts D_800ED768[8] = 4807 on this "
           "page — the prior W131 row carried the msg-22 attribution by "
           "an index slip, corrected W135-B4); ATTRIBUTION CONFIDENCE: "
           "inferred — the struck-actor reading (NPC0 EndingCybil struck "
           "at case 11, SetState 23 at case 13, SetState 24 at this "
           "case 15) — the empty page's 97-tick (1.6 s) line is the "
           "struck Cybil's non-verbal breath/grunt over the fall anim; "
           "the audio's f0 profile (p25 234 Hz) matches the 4796 Cybil "
           "class (p25 218 Hz), not the Dahlia monologue class (p25 "
           "142-183 Hz); the ambiguity is carried on the row"),
    dms="LAST12.DMS",
    cite="src/maps/map7_s03/map7_s03_3.c:5812 (func_800E3F30, case 15)",
    tailCites=[
        "MAP7_S03.BIN D_800ED768[8] = 4807 (the array extraction law: "
        "VA 0x800ED768 - 0x800C9578; the msg-23 page's own cmd — entries "
        "0..5 = the msg-15 run, [6] = msg-21's 4796, [7] = msg-22's "
        "4775)",
        _EVENTS_UTIL_LAW,
        "MAP7_S03.BIN MAP_MESSAGES[23]: '~J0(1.1)\t~E '",
        "gSDXATable[711] @ sd_dat.c:795: { 8, 0, 0, 0, 9906, 2, 97, 24 } — "
        "the sector-9906/chan-2/file-24 line on XA 40_10384, 97 ticks",
    ]))

for _sid, _mi, _txt in ((4814, 98, "Harry."), (4815, 99, "Go.")):
    SITES.append(dict(
        file="src/maps/map7_s03/map7_s03_3.c", line=7956,
        sfxId=_sid, sfxEnum=None, speaker="Chara_EndingCybil",
        basis=("func_800E8D20 (the ENDC.DMS driver) case 10: "
               "Event_DisplayMapMsgWithAudio(98, &g_Cutscene_MapMsg"
               "AudioIdx, &D_800ED9B4) at map7_s03_3.c:7956 — the msg-98 "
               "page run (MAP_MESSAGES[98]/[99]: 'Harry.' / 'Go. ' — the "
               "dying Cybil's farewell to Harry); the driver's ONLY "
               "staged chara is Chara_EndingCybil (func_800E9444("
               "Chara_EndingCybil, &NPC_CHARA(0)) at :7896, case 0; the "
               "case-5/8 anims NPC0 25/28 + PLAYER 173/172 at :7966/"
               ":7984) — the msg-98 page ('%s')" % _txt),
        dms="ENDC.DMS",
        cite="src/maps/map7_s03/map7_s03_3.c:7956 (func_800E8D20, case 10)",
        tailCites=[
            "MAP7_S03.BIN D_800ED9B4[2] @ VA 0x800ED9B4 (array VA - "
            "0x800C9578, the W120 overlay-base law) = [4814,4815]",
            _EVENTS_UTIL_LAW,
            "MAP7_S03.BIN MAP_MESSAGES[%d]: '%s'" % (_mi, _txt),
        ]))
del _sid, _mi, _txt

# the live BIN re-verification (fail-loud; the law the block above
# claims).  Only checked when the generator RUNS (never at import time —
# ilm2gltf imports this module for parse_chara_file_infos).
_ENDING_BIN_CHECK = dict(
    vin_candidates=[
        os.environ.get("SH1_VIN_DIR") or "",
        "/home/z/my-project/sh1_assets/VIN/MAP7_S03.BIN",
    ],
    arrays={
        0x800ED768: (10, [4724, 4750, 4723, 4706, 4764, 4700, 4796, 4775,
                          4807, 0], "D_800ED768"),
        0x800ED9B4: (2, [4814, 4815], "D_800ED9B4"),
    },
    msg_text={15: "talisman_of_Metraton", 16: "lost_soul", 20: "pity",
              21: "Freeze", 22: "devil", 98: "Harry", 99: "Go"},
)


def _verify_ending_playlists():
    """Re-verify the W134-B4finale playlist values against the live
    MAP7_S03.BIN (the fail-loud law): every array value + every quoted
    page text must match the extraction, else SystemExit.  Returns the
    BIN path checked, or None (not staged — the values stay on their
    cited evidence)."""
    import struct
    for cand in _ENDING_BIN_CHECK["vin_candidates"]:
        if not cand or not os.path.isfile(cand):
            continue
        blob = open(cand, "rb").read()
        for va, (n, want, nm) in _ENDING_BIN_CHECK["arrays"].items():
            got = list(struct.unpack_from("<%dH" % n, blob,
                                          va - 0x800C9578))
            if got != want:
                sys.exit("gen_chara_voice_table: %s mismatch: BIN %r != "
                         "the table's %r (the W134-B4finale extraction "
                         "law is stale — re-extract before shipping)"
                         % (nm, got, want))
        ptrs = struct.unpack_from("<100I", blob, 0x800ECFEC - 0x800C9578)
        for mi, needle in _ENDING_BIN_CHECK["msg_text"].items():
            off = ptrs[mi] - 0x800C9578
            txt = blob[off:blob.index(b"\x00", off)].decode("latin-1")
            if needle not in txt:
                sys.exit("gen_chara_voice_table: MAP_MESSAGES[%d] does not "
                         "carry '%s' (got %r — the cited page text is "
                         "stale)" % (mi, needle, txt[:60]))
        return cand
    return None


# Chara enum -> the CHARA_FILE_INFOS row (chara_file_infos.c:8-52, the
# e_CharaId order — chara.h:69-125) -> the GLB stem = the modelFile ILM
# stem.  Parsed live below; only the enum -> row name needs this map.
CHARA_ROW_NAMES = {
    "Chara_Harry": "Harry", "Chara_AirScreamer": "AirScreamer",
    "Chara_NightFlutter": "NightFlutter", "Chara_Groaner": "Groaner",
    "Chara_Wormhead": "Wormhead", "Chara_LarvalStalker": "LarvalStalker",
    "Chara_Stalker": "Stalker", "Chara_GreyChild": "GreyChild",
    "Chara_Mumbler": "Mumbler", "Chara_HangedScratcher": "HangedScratcher",
    "Chara_Creeper": "Creeper", "Chara_Romper": "Romper",
    "Chara_Chicken": "Chicken", "Chara_SplitHead": "SplitHead",
    "Chara_Floatstinger": "Floatstinger", "Chara_PuppetNurse": "PuppetNurse",
    "Chara_DummyNurse": "DummyNurse", "Chara_PuppetDoctor": "PuppetDoctor",
    "Chara_DummyDoctor": "DummyDoctor", "Chara_Twinfeeler": "Twinfeeler",
    "Chara_Bloodsucker": "Bloodsucker", "Chara_Incubus": "Incubus",
    "Chara_MonsterIncubator": "MonsterIncubator",
    "Chara_MonsterCybil": "MonsterCybil", "Chara_LockerDeadBody":
    "LockerDeadBody", "Chara_Cybil": "Cybil", "Chara_EndingCybil":
    "EndingCybil", "Chara_Cheryl": "Cheryl", "Chara_Cat": "Cat",
    "Chara_Dahlia": "Dahlia", "Chara_EndingDahlia": "EndingDahlia",
    "Chara_Lisa": "Lisa", "Chara_BloodyLisa": "BloodyLisa",
    "Chara_Alessa": "Alessa", "Chara_GhostChildAlessa": "GhostChildAlessa",
    "Chara_Incubator": "Incubator", "Chara_BloodyIncubator":
    "BloodyIncubator", "Chara_Kaufmann": "Kaufmann",
    "Chara_EndingKaufmann": "EndingKaufmann", "Chara_Flauros": "Flauros",
    "Chara_LittleIncubus": "LittleIncubus", "Chara_GhostDoctor":
    "GhostDoctor", "Chara_Parasite": "Parasite", "Chara_Padlock": "Padlock",
}

# The Lisa/BloodyLisa pairing: the 568 monologue belongs to the Lisa
# cutscene whose END loads the BloodyLisa model (the transformation), so
# the owner's E-gate pairing (BLISA.glb carries the 568 WAV) attaches the
# line to BOTH stems; the attribution cites make the direction explicit.
LISA_568_ALSO_ON = "Chara_BloodyLisa"


def parse_chara_file_infos(decomp):
    """The live CHARA_FILE_INFOS parse (chara_file_infos.c:6-53): per row
    the anim/model/texture file ids (names resolved through
    file_enum.USA.inc + file_table.USA.inc), field_6, blend mode, camera
    fields.  The row order == the e_CharaId order (chara.h:69-125)."""
    src = open(os.path.join(decomp, "src/bodyprog/sys/chara_file_infos.c"),
               encoding="utf-8", errors="replace").read()
    enum_txt = open(os.path.join(decomp, "include/main/file_enum.USA.inc"),
                    encoding="utf-8", errors="replace").read()
    id2enum = {}
    for m in re.finditer(r"(FILE_[A-Z0-9_]+)\s*=\s*(\d+)", enum_txt):
        id2enum[int(m.group(2))] = m.group(1)
    # file_table.USA.inc: idx -> the disc name ("CHARA/BLISA.ILM")
    idx2file = {}
    for line in open(os.path.join(decomp,
                                  "include/main/file_table.USA.inc"),
                     encoding="utf-8", errors="replace"):
        if "{" not in line or "//" not in line:
            continue
        try:
            idx = int(line.split("/*")[1].split("*/")[0].strip())
            idx2file[idx] = line.split("//")[1].strip()
        except (ValueError, IndexError):
            continue
    rows = []
    body = src[src.index("s_CharaFileInfo CHARA_FILE_INFOS[] = {"):]
    body = body[body.index("{") + 1:]
    for chunk in body.split("/* ")[1:]:
        rowname = chunk.split("*/")[0].strip()
        rowtxt = chunk.split("*/")[1]
        rec = {"row": rowname}
        toks = re.findall(r"(FILE_[A-Z0-9_]+|NO_VALUE)", rowtxt)
        for field, tok in zip(("animFileIdx", "modelFileIdx",
                               "textureFileIdx"), toks[:3]):
            rec[field] = tok
            if tok.startswith("FILE_"):
                idx = next((i for i, e in id2enum.items() if e == tok), None)
                disc = idx2file.get(idx) if idx is not None else None
                rec[field + "Disc"] = disc
                rec[field + "Name"] = (disc.split("/")[-1] if disc else None)
        m = re.search(r"BlendMode_(\w+)", rowtxt)
        rec["materialBlendMode"] = "BlendMode_" + (m.group(1) if m else "?")
        # field_8 (the 7th column): the camera-anchor work pointer — NULL
        # or &D_800A90B4/&D_800A90A4 (chara_file_infos.c:10-11/:20 — the
        # AirScreamer/NightFlutter/Romper rows carry one)
        m = re.search(r"(NULL|&D_[0-9A-Fa-f]+)\s*,\s*CameraAnchor", rowtxt)
        rec["field_8"] = (m.group(1) if m else None)
        # the Q8 tokens in row order: [0] = field_6 (the 4th column),
        # [-1] = cameraOffsetY (the last column) - verbatim chara_file_
        # infos.c:8-52 layout
        q8s = re.findall(r"Q8\((-?[\d.]+)f?\)", rowtxt)
        rec["field_6"] = ("Q8(%s)" % q8s[0]) if q8s else None
        rec["cameraOffsetY"] = ("Q8(%s)" % q8s[-1]) if q8s else None
        m = re.search(r"CameraAnchor_(\w+)", rowtxt)
        rec["cameraAnchor"] = "CameraAnchor_" + (m.group(1) if m else "?")
        rows.append(rec)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp", default=DECOMP_DEFAULT)
    ap.add_argument("--out", default=os.path.join(HERE,
                                                  "chara_voice_table.json"))
    ap.add_argument("--xa-root", action="append", dest="xa_roots",
                    metavar="DIR", default=[],
                    help="an extra rip dir searched for the voice XA "
                         "files (e.g. the full game rip's XA/ or "
                         "XA_stitched/); may repeat.  Searched BEFORE "
                         "the repo's own input/xa fallback.")
    ap.add_argument("--emit-wavs", action="store_true",
                    help="materialize every line's wavFile — decode the "
                         "line's XA stream (the xa_adpcm law) and write "
                         "input/xa/wav/<xaFile>/<rowIdx>.wav (the "
                         "derived staging; regenerable, gitignored)")
    ap.add_argument("-v", "--verbose", action="count", default=0,
                    help="log law (W155): -v = INFO milestones, -vv = "
                         "DEBUG detail; default WARNING (quiet success)")
    args = ap.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose >= 2 else
        (logging.INFO if args.verbose >= 1 else logging.WARNING),
        format="%(levelname)s %(message)s")

    # W134-B4finale: the live MAP7_S03.BIN re-verification of the ending
    # playlist values (fail-loud when the BIN is staged; the portable
    # fallback notes the absence)
    _vin = _verify_ending_playlists()
    if _vin:
        log.info("ending playlists re-verified live against %s (the "
                 "D_800ED768/D_800ED9B4 extraction law)", _vin)
    else:
        log.warning("MAP7_S03.BIN not staged — the ending playlist rows "
                    "ride their cited extraction evidence (the values "
                    "are fixed; the check is fail-loud whenever the BIN "
                    "returns)")

    rows = parse_gsd_xa_table(os.path.join(
        args.decomp, "src/bodyprog/sound/sd_dat.c"))
    locs = parse_file_xa_loc(os.path.join(
        args.decomp, "src/main/file_info.c"))
    ft = parse_xa_file_table(os.path.join(
        args.decomp, "include/main/file_table.USA.inc"))
    by_lba = {r["lba"]: r["file"] for r in ft}

    # W130-A2: THE XA FILE TRUTH MAP — every voice XA file's TRUE sector
    # count, straight from the engine's own layout table: the file at
    # g_FileXaLoc[i] runs to g_FileXaLoc[i+1] (the next XA file's LBA),
    # so trueSectors = locs[i+1] - locs[i] (file_info.c:63-74, USA).
    # The ripper/stager/factory gates measure the STAGED copy against
    # this law — a CDN rip that carries fewer sectors is tail-truncated
    # and the voice streams riding the missing tail decode data-only
    # (the W129 find: all 8 CDN XA rips 15-178 sectors short; the 21
    # data-only rows are exactly the missing-tail streams).
    xa_files = {}
    for i in range(1, len(locs) - 1):
        if not locs[i] or not locs[i + 1]:
            continue
        nm = by_lba.get(locs[i])
        if nm and locs[i + 1] > locs[i]:
            xa_files[nm] = {"lba": locs[i],
                            "trueSectors": locs[i + 1] - locs[i]}

    chara_infos = parse_chara_file_infos(args.decomp)
    row_by_name = {r["row"]: r for r in chara_infos}

    # the at-times from the cutscene audio table (the already-measured
    # cutscene timelines; keyed by the call-site cite). W212: keyed on
    # the cite HEAD (the "file:line" before any " (annotation)" tail) —
    # the audio table's cites are annotated ("...c:305 (case 22
    # SD_Call(...) - ...)") while this table's SITES carry the bare
    # "file:line" form, so the exact-string join silently DROPPED every
    # annotated cite (the W116-corrected values 104.0/159.0/68.0 never
    # reached the sites; the committed table still carried the stale
    # 101.3/159.5/69 — the camtrack's chara-sites merge then fired them
    # BESIDE the corrected room rows: the NURSE2 4662 double fire at
    # 101.3+104.0, ENDAA 4708 at 68+69).
    at_by_cite = {}
    try:
        cs_table = json.load(open(os.path.join(HERE,
                                               "cutscene_audio_table.json")))
        for name, cs in cs_table.get("cutscenes", {}).items():
            for ev in cs.get("events", []):
                for c in ev.get("cites", []):
                    head = c.split(" (", 1)[0]
                    at_by_cite[head] = (name, ev.get("at"))
    except (OSError, ValueError):
        pass

    # one LINE per (chara, sfxId): the same XA row called at several
    # call sites (the map7_s01/map7_s02 twins, the player scream's two
    # states) merges into ONE line whose sites[] carry every context
    charas = {}
    for s in SITES:
        idx = s["sfxId"] & 0xFFF
        row = rows[idx]
        lba = locs[row["xaFileIdx"]]
        xa_file = by_lba.get(lba)
        speaker_enum = s["speaker"]
        rowname = CHARA_ROW_NAMES[speaker_enum]
        info = row_by_name[rowname]
        stem = info.get("modelFileIdxName", "").replace(".ILM", "") \
            if info.get("modelFileIdxName") else None
        cite = s.get("cite") or "%s:%d" % (s["file"], s["line"])
        site = {
            "cite": cite,
            "driver": s["basis"],
            "dms": s.get("dms"),
        }
        at = at_by_cite.get(cite)
        if at:
            site["cutscene"] = at[0]
            site["at"] = at[1]
        rec = charas.setdefault(
            stem, {"chara": rowname, "enum": speaker_enum, "lines": []})
        line = next((l for l in rec["lines"]
                     if l["sfxId"] == s["sfxId"]), None)
        if line is None:
            line = {
                "sfxId": s["sfxId"],
                "sfxEnum": s["sfxEnum"] or
                           ("SD_Call(%d) [raw]" % s["sfxId"]),
                "gSDXATableRow": idx,
                "row": {"xaFileIdx": row["xaFileIdx"],
                        "sector": row["sector"],
                        "field_4_24_chan": row["field_4_24_chan"],
                        "audioLength": row["audioLength"],
                        "field_8_24_file": row["field_8_24_file"]},
                "xaFile": xa_file,
                "xaFileLba": "0x%X" % lba,
                "durationSec": round(row["audioLength"] / 60.0, 3),
                "engineTicks": row["audioLength"],
                "speaker": rowname,
                "speakerEnum": speaker_enum,
                "sites": [],
                "cites": ["sd_call.c:828-844 Sd_XaAudioPlayTaskAdd "
                          "(task & 0xFFF -> gSDXATable[%d])" % idx,
                          "sd_dat.c:%d (the row)" % (84 + idx),
                          "sd_call.c:919-922 cdlFilter.file=%d, chan=%d" % (
                              row["field_8_24_file"],
                              row["field_4_24_chan"]),
                          "sd_call.c:939 length = audioLength(%d) + 32 "
                          "ticks" % row["audioLength"]],
            }
            rec["lines"].append(line)
        line["sites"].append(site)
        line["cites"].insert(len(line["cites"]) - 4, cite)
        # the site's own extra citations (the mapmsg law + the playlist
        # data source — T8), inserted just before the trailing XA-law
        # block so the cites read [sites..., law tails..., the 4 XA laws]
        for tc in s.get("tailCites", []):
            line["cites"].insert(len(line["cites"]) - 4, tc)

    # the owner's E-gate pairing: BLISA also carries the Lisa monologue
    # (the transformation cutscene's own voice — see LISA_568_ALSO_ON).
    if LISA_568_ALSO_ON in CHARA_ROW_NAMES:
        bl = CHARA_ROW_NAMES[LISA_568_ALSO_ON]
        blstem = row_by_name[bl].get("modelFileIdxName", "") \
            .replace(".ILM", "")
        lisastem = row_by_name["Lisa"].get("modelFileIdxName", "") \
            .replace(".ILM", "")
        for ln in charas.get(lisastem, {}).get("lines", []):
            if ln["sfxId"] == 4664:
                cp = json.loads(json.dumps(ln))
                cp["pairedAlsoOn"] = (
                    "the transformation cutscene (map7_s01_2.c func_800D725C "
                    "case 19) swaps the speaking Lisa to Chara_BloodyLisa "
                    "right after this line; carried on both stems")
                charas.setdefault(blstem, {"chara": bl,
                                          "enum": "Chara_BloodyLisa",
                                          "lines": []})["lines"].append(cp)

    # T8: the regen-preserve law — the hand-curated rows the SITES sweep
    # cannot rebuild ride the PREVIOUS output verbatim.  The W116 map2_s01
    # dialog set (g_Cutscene_MapMsgAudioCmds, map2_s01_2.c:171 — 20 rows:
    # DARIA 14 + HERO 7 extra, with the dialogMsgIdx/dialogText/
    # attributionBasis fields) was authored straight into the table; the
    # sweep here rebuilds every SITES-driven line from the LIVE decomp
    # data and carries the hand-curated rows through untouched, so a
    # regen is always a superset (no existing row is ever dropped).
    prev = {}
    try:
        with open(args.out, "r", encoding="utf-8") as f:
            prev = json.load(f).get("charas", {})
    except (OSError, ValueError):
        pass
    # the curated site-enrichment overlay: the previous rows carry
    # cutscene/at annotations on their sites that the fresh rebuild can
    # no longer re-derive; restore them per site cite so no existing row
    # loses its timeline context. (W212: the at_by_cite join now keys on
    # the cite HEAD, so the W116-annotated room-table cites resolve
    # again — the overlay is the SAFETY NET for sites whose cites the
    # room table does not carry at all, no longer the stale-value
    # preserver it was: the fresh rebuild's values win wherever the head
    # join resolves.)
    for stem, pc in prev.items():
        pnc = charas.get(stem)
        if not pnc:
            continue
        for pln in pc.get("lines", []):
            ln = next((x for x in pnc.get("lines", [])
                       if x["sfxId"] == pln["sfxId"]), None)
            if ln is None:
                continue
            for psite in pln.get("sites", []):
                if "cutscene" not in psite:
                    continue
                site = next((x for x in ln.get("sites", [])
                             if x.get("cite") == psite.get("cite")), None)
                if site is not None and "cutscene" not in site:
                    site["cutscene"] = psite["cutscene"]
                    if "at" in psite:
                        site["at"] = psite["at"]
    fresh_keys = {(stem, ln["sfxId"])
                  for stem, c in charas.items() for ln in c["lines"]}
    preserved = []
    for stem, pc in prev.items():
        rec = charas.setdefault(stem, {"chara": pc.get("chara"),
                                        "enum": pc.get("enum"),
                                        "lines": []})
        for ln in pc.get("lines", []):
            if (stem, ln["sfxId"]) not in fresh_keys:
                rec["lines"].append(ln)
                preserved.append("%s:%d" % (stem, ln["sfxId"]))
    if preserved:
        log.info("preserved %d hand-curated rows (not SITES-driven): %s",
                 len(preserved), ",".join(preserved))

    # W224: THE WAV STAGING PASS — every line's wavFile (the XA payload
    # staging closure; see the module docstring's W224 law).  The rip
    # search order = --xa-root entries first (the full rip's XA/ or
    # XA_stitched/), then the repo's own input/XA_stitched (the W133
    # reconstruction, when materialized), then the tracked input/xa —
    # the same root-order law ilm2gltf.py's decode walks.  The
    # verification level: the line's (file, chan) stream must yield >= 1
    # sector at/after the row's own seek sector in the resolved rip
    # (the raw CDN slices run 15-178 sectors short of the g_FileXaLoc
    # truth — the W129/W133 law — so a tail-riding line resolves ONLY
    # from a stitched dir; wavFile then rides the stitched resolution).
    xa_search = list(args.xa_roots)
    for cand in (os.path.join(REPO, "input", "XA_stitched"),
                 os.path.join(REPO, "input", "xa")):
        if cand not in xa_search:
            xa_search.append(cand)
    rip_cache = {}          # path -> XaRip (one 60 MB read per file)
    sect_cache = {}         # (path, fnum, chan) -> [sector idx, ...]
    n_wav = n_emit = 0
    n_rows = sum(len(c["lines"]) for c in charas.values())
    for stem, c in sorted(charas.items()):
        for ln in c["lines"]:
            xaf = ln.get("xaFile")
            if not xaf:
                continue
            rip_path = None
            for r in xa_search:
                p = os.path.join(r, xaf)
                if os.path.isfile(p):
                    rip_path = p
                    break
            if rip_path is None:
                continue
            row = ln["row"]
            key = (rip_path, row["field_8_24_file"],
                   row["field_4_24_chan"])
            if rip_path not in rip_cache:
                rip_cache[rip_path] = XaRip(rip_path)
            if key not in sect_cache:
                sect_cache[key] = rip_cache[rip_path].stream_sectors(
                    row["field_8_24_file"], row["field_4_24_chan"])
            secs = [k for k in sect_cache[key]
                    if k >= row["sector"]]
            if not secs:
                continue          # the stream rides the rip's short tail
            ln["wavFile"] = "input/xa/wav/%s/%d.wav" % (
                xaf, ln["gSDXATableRow"])
            n_wav += 1
            if not args.emit_wavs:
                continue
            # the same decode the GLB payload embed runs — PCM16 stereo
            # at the stream's native rate (xa_adpcm.wav_bytes).
            pcm, frames, rate, _payload, nsec, stereo = \
                rip_cache[rip_path].decode_stream(
                    row["field_8_24_file"], row["field_4_24_chan"],
                    sector_start=row["sector"],
                    audio_length=row["audioLength"])
            if nsec == 0 or not pcm:
                ln.pop("wavFile", None)
                n_wav -= 1
                continue
            out_wav = os.path.join(REPO, "input", "xa", "wav", xaf,
                                   "%d.wav" % ln["gSDXATableRow"])
            os.makedirs(os.path.dirname(out_wav), exist_ok=True)
            with open(out_wav, "wb") as f:
                f.write(wav_bytes(pcm, rate, 2 if stereo else 1))
            n_emit += 1
    log.info("wavFile: %d/%d rows resolved a staged rip stream "
             "(%d wav%s written to input/xa/wav/)",
             n_wav, n_rows, n_emit,
             "" if n_emit == 1 else "s")
    if n_wav < n_rows:
        log.warning("wavFile: %d row(s) resolved no staged stream — the "
                    "rip set is incomplete for the voice table (searched: "
                    "%s)", n_rows - n_wav, "; ".join(xa_search))

    out = {
        "schema": "SH1X-CHARAVOICE",
        "version": 1,
        "source": ("silent-hill-decomp: every SD_Call(Sfx_XaAudio*) and "
                   "raw-number XA SD_Call site (21 total; "
                   "Sd_XaPreLoadAudioPreTaskAdd preloads noted as the "
                   "paired call's own) + the T8 mapmsg monologue pages "
                   "(Event_DisplayMapMsgWithAudio's finished pages fire "
                   "SD_Call(audioCmds[i]), events_util.c:564-580; the "
                   "D_800E14E8/D_800E1500/D_800E9CE4 playlists from the "
                   "w118 mapmsg_playlists.json ground truth — 15 unique "
                   "Lisa ids) + the W134-B4finale ending-family playlists "
                   "(the LAST12 prelude's D_800ED768[10] — the Dahlia "
                   "monologue msgs 15..20, EndingCybil's 'Freeze!' msg 21 "
                   "and 'What in the devil's name...!' msg 22 — and the "
                   "ENDC D_800ED9B4[2] farewell, both extracted from "
                   "MAP7_S03.BIN at VA-0x800C9578 and re-verified live), "
                   "the gSDXATable/g_FileXaLoc/file_table law "
                   "(sd_call.c:828-844, sd_dat.c:83+, file_info.c:63-74), "
                   "the speaker attribution = the chara staged in the "
                   "call's own case block (cited per line; the monologue "
                   "pages = the driver's own staged Chara_Lisa).  The XA "
                   "decode law = tools/xa_adpcm.py (SwanStation cd_xa.cpp "
                   "verbatim)"),
        "speakerLaw": ("the chara staged in the call's case block "
                       "(Chara_Spawn/Chara_Load/func_800E9260(Chara_X)); "
                       "the player when only PLAYER_CHARA animates; the "
                       "finale rows carry 'attribution: the staged chara' "
                       "in their basis strings; the W134-B4finale ending "
                       "rows attribute the playlist pages by the driver's "
                       "own staging + the page's own text (the D_800ED768 "
                       "monologue = the staged Chara_EndingDahlia, the "
                       "prelude exchange + the D_800ED9B4 farewell = the "
                       "staged Chara_EndingCybil; the ambiguous 4807 row "
                       "carries its confidence note)"),
        "charas": charas,
        # W130-A2: the XA file truth map — the engine's g_FileXaLoc law
        # (the file at locs[i] runs to locs[i+1]); the stager/factory
        # gates measure the staged rip against trueSectors (a short rip
        # = the tail-truncated CDN class; the 21 data-only voice rows).
        "xaFiles": xa_files,
        "counts": {"charas": len(charas),
                   "lines": sum(len(c["lines"]) for c in charas.values()),
                   # W224: the wavFile closure count (the staging law —
                   # every line's rip resolved a decodable stream).
                   "wavFiles": n_wav},
    }
    with open(args.out, "w") as f:
        json.dump(out, f, indent=1)
    log.info("wrote %s: %d charas, %d lines (%d wavFile)", args.out,
             out["counts"]["charas"], out["counts"]["lines"], n_wav)
    for stem, c in sorted(charas.items()):
        log.debug("%-8s %s: %s", stem, c["chara"],
                  [l["sfxId"] for l in c["lines"]])
    return 0


if __name__ == "__main__":
    sys.exit(main())
