#!/usr/bin/env python3
"""kdt_bgm.py - Silent Hill 1 (PS1) KDT BGM (background music) emission.

The BGM side of the W95 audio stack: which room plays which KDT song, the
KDT event walk, and (optionally) a pre-rendered one-loop-cycle WAV.

GROUND TRUTH (the game's own code - file:line cites throughout):
  song_control.c:14-20    g_BgmTaskLoad[42]: bgmIdx -> SD task number
  song_control.c:106-120  Sd_BgmSet(bgmIdx): SD_Call(g_BgmTaskLoad[bgmIdx])
  song_control.c:46-89   Sd_BgmControl: Sd_BgmSet(g_MapOverlayHdr.bgmCmd)
  sd_call.c:259-262      SD_Call task 32..71 -> Sd_KdtLoad_TaskAdd
  sd_call.c:1554-1573    Sd_KdtLoad_TaskAdd: SD_Call(task + 173) (the VAB)
  sd_call.c:1580         Sd_KdtLoad: KDT row = g_AudioData[54 + task]
  sd_call.c:1296         Sd_VabLoad: VAB row = g_AudioData[task - 160]
  sd_call.c:1653         SdSeqOpen(g_Sd_KdtBuffer[type], 3) - vab_id 3
  sd_call.c:720-731      func_80046A70: SdSeqPlay(0, 1, 0) starts playback
  sd_dat.c:19-29         g_AudioData[127] (audio_data.<VER>.inc rows)
  audio_data.USA.inc:47-127  MusicKeys VAB + MusicSheet KDT rows
  bgm_update.h:65-109    e_BgmCmd: UpdateLayers=0, UpdateTrack=1, Track2..41
  bgm_update.c:361-365   Bgm_SongChange sets g_MapOverlayHdr.bgmCmd
  bgm_update.c:40-52     Bgm_Update runs header.c .bgmEvent(updateSong)
  libsd.h:22-23          SD_MAGIC_KDT 0x2054444B, SD_MAGIC_KDT1 0x3154444B
  libsd.h:72-80          Seqhdr { form[4]; size_4; tb_8; tracks_C;
                          tr_size_10[32] } (80 B)
  smf_snd.c:878-904      SdSeqOpen (magic check :884, vab_id :895)
  smf_snd.c:929-963      SdSeqPlay -> midi_file_out (:949)
  smf_mid.c:105-137      readvarinum (MIDI varlen; 0x00 byte == delta 0)
  smf_mid.c:165-278      readheader (KDT: division=tb_8, tracks=tracks_C)
  smf_mid.c:700-747      delta_time_conv (480/384: /4, remainder carried)
  smf_mid.c:614-684      readtrack2 - the KDT track event walk
  smf_mid.c:438-476      chanmessage NRPN loop markers (0x63/0x14, 0x63/0x1E)
  smf_mid.c:806-846      midi_file_out KDT header + track setup (tempo2=104
                          default at :827; first delta read at :834)
  smf_mid.c:852-979      midi_smf_main: tempo_14 += tempo2 (:873-887), the
                          chain do-while (:890-919), loop jumps (:931-973)
  smf_main.c:131-157     smf_vsync: 10x midi_smf_main per 60 Hz vsync
                          -> tick rate = 60*10*tempo2/256 Hz
  smf_io.c:27-57         Note2Pitch (PitchTbl[12][128], smf_tables.h:31)
  smf_io.c:918-933       key_on: program compaction (tones != 0 count) +
                          VagAtr[(sp28*16)+tone] key-range tone pick
  smf_io.c:1057-1062     key_on VAG address = sum(size_tab[0..vag)) * 8

The KDT event walk, the tick law and the loop law are ports of
kdt_parse.py (download/w95evidence/w95r2_formats) which itself was written
against the decomp; this module is the self-contained emission-side
rewrite (the ripper-side twin of that dumper).

W155 log law: this module is LIBRARY-FIRST (ipd2gltf.py imports it — no
module-level output) and its CLI stdout report IS the data product of an
inspection run (the ilm2gltf emission-report exception) — no log-like
lines exist, so no logging is wired; zero behavior change.

Usage:
  python3 kdt_bgm.py <FILE.KDT> [VAB_DIR] [--cmd BgmCmd_TrackN] [--wav out]
"""

import struct
import sys

# ============================================================
# g_BgmTaskLoad[42] (song_control.c:14-20, verbatim)
# ============================================================
BGM_TASK_LOAD = [0, 0,
                 32, 33, 34, 35, 36, 37, 38, 39, 40, 41,
                 42, 43, 44, 46, 47, 48, 49, 50, 51, 52,
                 53, 54, 55, 56, 57, 58, 59, 60, 61, 62,
                 64, 65, 66, 67, 68, 69, 45, 70, 71, 63]

# g_BgmChannelSetTask[42] (song_control.c:23-35) as raw channel-set indices
# (SD_TASK_CHANNEL_SET(k) = 0x300 + k, sd_call.h:81-82; the u8 cast that
# indexes g_Sd_SongLayerChannels is sd_call.c:785/:813 - k = task - 31).
BGM_CHANNEL_SET = [0, 0,
                   1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15,
                   16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27,
                   28, 29, 30, 31, 33, 34, 35, 36, 37, 38,
                   14, 39, 40, 32]
assert len(BGM_CHANNEL_SET) == 42 and len(BGM_TASK_LOAD) == 42

# e_BgmCmd (bgm_update.h:65-109): UpdateLayers=0, UpdateTrack=1,
# Track2..41 == their numeric values.
BGM_CMD_SPECIAL = {"BgmCmd_UpdateLayers": 0, "BgmCmd_UpdateTrack": 1}

# ============================================================
# g_AudioData[127] - the USA (SLUS-00707) rows, verbatim
# ============================================================
_AUDIO_DATA_USA = [  # g_AudioData[127] (sd_dat.c:19-29) verbatim,
    # include/bodyprog/sound/audio_data.USA.inc (SLUS-00707):
    # (name, typeIdx, vagDataOffset, fileSize, fileOffset); None = the
    # unnamed {0,0,0,0,0} placeholder rows (inc:87/:128).
    ('BASE.VAB', 0, 4128, 136208, 140),
    ('COATION.VAB', 2, 3104, 220032, 539),
    ('FIRST.VAB', 2, 3104, 135072, 25237),
    ('DRILL.VAB', 1, 3104, 27632, 25045),
    ('FUEL.VAB', 1, 3104, 22160, 25303),
    ('HYPER.VAB', 1, 3104, 24272, 25500),
    ('PISTOL.VAB', 1, 3104, 17488, 29275),
    ('RIFEL.VAB', 1, 3104, 27168, 29358),
    ('SHOTGUN.VAB', 1, 3104, 27424, 29456),
    ('SAW.VAB', 1, 3104, 26720, 29442),
    ('MEP000.VAB', 2, 4640, 138928, 28593),
    ('MAP001.VAB', 2, 4128, 203024, 25988),
    ('MEP100.VAB', 2, 5152, 168592, 28661),
    ('MEP101.VAB', 2, 5152, 193392, 28744),
    ('MEP102.VAB', 2, 5664, 170080, 28839),
    ('MEP103.VAB', 2, 5664, 187776, 28923),
    ('MAP105.VAB', 2, 3104, 184416, 26559),
    ('MAP106.VAB', 2, 4640, 115760, 26650),
    ('MAP200.VAB', 2, 4640, 207216, 26707),
    ('MAP201.VAB', 2, 4640, 188304, 26809),
    ('MAP300.VAB', 2, 3104, 12736, 26901),
    ('MAP301.VAB', 2, 5152, 190944, 26908),
    ('MAP302.VAB', 2, 5152, 205584, 27002),
    ('MAP303.VAB', 2, 5152, 197552, 27103),
    ('MAP304.VAB', 2, 5152, 206304, 27200),
    ('MAP305.VAB', 2, 5152, 208112, 27301),
    ('MAP306.VAB', 2, 3104, 96080, 27403),
    ('MAP401.VAB', 2, 3104, 91984, 27450),
    ('MAP402.VAB', 2, 4640, 154048, 27495),
    ('MAP403.VAB', 2, 3104, 165024, 27571),
    ('MAP405.VAB', 2, 4640, 207680, 27652),
    ('MAP500.VAB', 2, 5152, 152768, 27754),
    ('MAP501.VAB', 2, 4640, 136000, 27829),
    ('MEP502.VAB', 2, 4640, 42256, 29015),
    ('MAP503.VAB', 2, 3104, 31664, 27922),
    ('MAP600.VAB', 2, 4640, 206096, 27938),
    ('MAP601.VAB', 2, 3616, 50752, 28039),
    ('MAP602.VAB', 2, 3616, 67424, 28064),
    ('MAP603.VAB', 2, 4640, 161152, 28097),
    ('MEP604.VAB', 2, 5152, 198128, 29036),
    ('MAP700.VAB', 2, 3104, 25136, 28278),
    ('MAP701.VAB', 2, 4640, 207024, 28291),
    ('MAP702.VAB', 2, 5152, 205856, 28393),
    ('MAP703.VAB', 2, 4128, 200752, 28494),
    ('MAP001_2.VAB', 2, 4640, 201200, 26088),
    ('A2.VAB', 3, 6176, 117792, 24634),
    ('B.VAB', 3, 7200, 117648, 24702),
    ('B2.VAB', 3, 6176, 143456, 24765),
    ('C.VAB', 3, 5152, 98448, 24838),
    ('C2.VAB', 3, 5664, 137024, 24888),
    ('D.VAB', 3, 4128, 138624, 24956),
    ('D2.VAB', 3, 3104, 40928, 25025),
    ('E.VAB', 3, 5152, 42000, 25062),
    ('E2.VAB', 3, 4128, 83136, 25084),
    ('F.VAB', 3, 4640, 86848, 25126),
    ('F2.VAB', 3, 6176, 133680, 25171),
    ('G.VAB', 3, 5664, 141408, 25318),
    ('G2.VAB', 3, 4640, 122704, 25389),
    ('H.VAB', 3, 4128, 60192, 25450),
    ('H2.VAB', 3, 3616, 37712, 25481),
    ('I.VAB', 3, 5664, 97392, 25513),
    ('J.VAB', 3, 5152, 114992, 25562),
    ('J2.VAB', 3, 5664, 128256, 25621),
    ('K.VAB', 3, 4128, 73648, 25685),
    ('K2.VAB', 3, 6176, 137600, 25722),
    ('L.VAB', 3, 4640, 139712, 25791),
    ('M.VAB', 3, 4640, 106288, 25863),
    ('N.VAB', 3, 5152, 140400, 29136),
    ('O.VAB', 3, 4128, 80144, 29207),
    ('P.VAB', 3, 4128, 54336, 29248),
    ('Q.VAB', 3, 4640, 129968, 29285),
    ('R.VAB', 3, 3104, 15168, 29350),
    ('S.VAB', 3, 5152, 140672, 29373),
    ('T.VAB', 3, 5152, 61344, 29475),
    ('T2.VAB', 3, 5152, 61344, 29507),
    ('U.VAB', 3, 4128, 90096, 29538),
    ('UFO.VAB', 3, 4128, 134656, 29583),
    ('V.VAB', 3, 4640, 63376, 29651),
    ('W2.VAB', 3, 5152, 109056, 29683),
    ('X.VAB', 3, 5152, 97840, 29739),
    ('Y.VAB', 3, 5152, 137568, 29788),
    ('Z.VAB', 3, 5152, 147936, 29858),
    ('Z2.VAB', 3, 4640, 94400, 29934),
    ('Z3.VAB', 3, 5152, 137296, 29983),
    ('Z4.VAB', 3, 6688, 153152, 30057),
    (None, -1, 0, 0, 0),
    ('A2.KDT', 0, 0, 3236, 24632),
    ('B.KDT', 0, 0, 19340, 24692),
    ('B2.KDT', 0, 0, 9576, 24760),
    ('C.KDT', 0, 0, 4040, 24836),
    ('C2.KDT', 0, 0, 1776, 24887),
    ('D.KDT', 0, 0, 1304, 24955),
    ('D2.KDT', 0, 0, 596, 25024),
    ('E.KDT', 0, 0, 4500, 25059),
    ('E2.KDT', 0, 0, 300, 25083),
    ('F.KDT', 0, 0, 532, 25125),
    ('F2.KDT', 0, 0, 3728, 25169),
    ('G.KDT', 0, 0, 6492, 25314),
    ('G2.KDT', 0, 0, 1344, 25388),
    ('H.KDT', 0, 0, 896, 25449),
    ('H2.KDT', 0, 0, 196, 25480),
    ('I.KDT', 0, 0, 1256, 25512),
    ('J.KDT', 0, 0, 1892, 25561),
    ('J2.KDT', 0, 0, 2560, 25619),
    ('K.KDT', 0, 0, 732, 25684),
    ('K2.KDT', 0, 0, 1860, 25721),
    ('L.KDT', 0, 0, 1176, 25790),
    ('M.KDT', 0, 0, 6000, 25860),
    ('N.KDT', 0, 0, 5476, 29133),
    ('O.KDT', 0, 0, 3952, 29205),
    ('P.KDT', 0, 0, 808, 29247),
    ('Q.KDT', 0, 0, 1820, 29284),
    ('R.KDT', 0, 0, 676, 29349),
    ('S.KDT', 0, 0, 716, 29372),
    ('T.KDT', 0, 0, 8220, 29470),
    ('T2.KDT', 0, 0, 2448, 29505),
    ('U.KDT', 0, 0, 832, 29537),
    ('UFO.KDT', 0, 0, 172, 29582),
    ('V.KDT', 0, 0, 2720, 29649),
    ('W2.KDT', 0, 0, 1688, 29682),
    ('X.KDT', 0, 0, 3128, 29737),
    ('Y.KDT', 0, 0, 1348, 29787),
    ('Z.KDT', 0, 0, 2324, 29856),
    ('Z2.KDT', 0, 0, 4436, 29931),
    ('Z3.KDT', 0, 0, 2496, 29981),
    ('Z4.KDT', 0, 0, 11372, 30051),
    (None, -1, 0, 0, 0),
]

# MusicKeys VAB rows are 45..84 and MusicSheet KDT rows 86..125, both in
# stem-matched order (audio_data.USA.inc:47-86/:88-127): for SD task t
# (32..71) the KDT is row 54+t (sd_call.c:1580) and the paired MusicKeys
# VAB is row t+13 = (t+173)-160 (sd_call.c:1567 + :1296).
KDT_FIRST_ROW = 86          # task 32 -> g_AudioData[86] ('A2.KDT')
VAB_FIRST_ROW = 45          # task 32 -> g_AudioData[45] ('A2.VAB')

# g_Sd_SongLayerChannels[41][16] (sd_dat.c:39-81) - the per-song map of
# layer slot i -> the MIDI channel it drives (0 = unused). Row index is
# the channel-set index k = task - 31 (see BGM_CHANNEL_SET above).
SONG_LAYER_CHANNELS = [
    [0]*16,
    [0, 1, 2, 3, 4, 5, 5, 6, 0, 0, 0, 1, 1, 1, 0, 0],
    [0, 2, 2, 2, 0, 4, 3, 6, 6, 5, 6, 1, 1, 1, 0, 0],
    [0, 2, 2, 2, 2, 2, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0],
    [0]*16,
    [0, 1, 1, 2, 2, 2, 2, 3, 4, 0, 0, 0, 0, 0, 0, 0],
    [0, 1, 2, 3, 3, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0]*16, [0]*16, [0]*16,
    [0, 3, 5, 5, 4, 1, 1, 1, 2, 0, 0, 0, 0, 0, 0, 0],
    [0, 1, 2, 3, 4, 5, 6, 7, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 3, 3, 1, 2, 6, 4, 5, 1, 0, 0, 0, 0, 0, 0, 0],
    [0, 1, 1, 2, 3, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0]*16, [0]*16,
    [0, 1, 2, 3, 3, 3, 4, 5, 6, 6, 0, 0, 0, 0, 0, 0],
    [0, 1, 1, 2, 3, 4, 5, 5, 5, 0, 0, 0, 0, 0, 0, 0],
    [0, 1, 2, 3, 4, 5, 6, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0]*16,
    [0, 1, 2, 3, 4, 5, 6, 7, 0, 0, 0, 0, 0, 0, 0, 0],
    [0]*16,
    [0, 1, 2, 3, 4, 4, 5, 5, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 1, 2, 3, 3, 3, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 1, 2, 3, 3, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0]*16,
    [0, 1, 1, 1, 1, 2, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0]*16,
    [0, 1, 2, 3, 4, 5, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0]*16, [0]*16,
    [0, 1, 2, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 1, 1, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 1, 2, 2, 3, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 1, 2, 3, 4, 5, 6, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0]*16,
    [0, 1, 2, 3, 3, 4, 5, 5, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 1, 2, 3, 4, 5, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 1, 1, 2, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 1, 2, 3, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 1, 1, 2, 2, 3, 3, 4, 5, 6, 7, 0, 0, 0, 0, 0],
]
assert len(SONG_LAYER_CHANNELS) == 41

# ============================================================
# W109: the fresh-boot LAYER FLAGS per map overlay — the W109-A
# survey (download/w109evidence/layer_flag_survey.json, every
# overlay's Map_RoomBgmInit traced at fresh boot: no savegame
# event flags, HP > 0; the flags are the POST-XOR slot-target bits
# a player arms — bit 0 = Layer1/slot 0 (the master), bit n =
# Layer(n+1)). The layer law (bgm_update.c:120-262):
# Bgm_LayersUpdate(fadeSpeed, limits) drives the 8 layer volumes
# toward the flag targets; the slot volumes land as the SEQ
# channels' CC7 (Sd_MidiChannelsVolumeSet, sd_call.c:795-820 —
# slot 0 = the volumeBgm master (v*40)/127, slots 1..7 = the
# per-channel CC7 through g_Sd_SongLayerChannels) — a slot volume
# of 0 MUTES its channels. THE OWNER'S "TWO OVERLAPPED TRACKS"
# REPORT: the OPEN cutscene's B.KDT (Track3 -> row 2) carries
# EVERY noteOn on slots 1..6 — ALL muted at fresh boot: the
# game's intro has NO music, only the Sfx_Unk1361 wind loop.
#   flags None = the overlay's fresh value rides a per-room DATA
#   TABLE (extern-only symbols in the decomp — the bytes live in
#   the unmigrated .data): the law is UNKNOWABLE from source, so
#   layerFlags is NOT emitted and the players fall back to the
#   documented legacy form (all channels audible — never under-
#   muting what the game plays).
# fadeSpeed per overlay (the healthy-player value at the fresh
# path; 240.0 = the engine's effectively-instant form).
# ============================================================
BGM_BOOT_LAYER_FLAGS = {
    # overlay: (post-XOR fresh flag bits, fadeSpeed)  [W109-A survey]
    "MAP0_S00": ([0], 0.1),        # KeepAlive -> XOR {Layer1} (bgm_THR.c:15-40)
    "MAP0_S01": ([], 240.0),       # L1|MuteAll instant hard-mute (bgm_THR.c:115-133 fresh)
    "MAP0_S02": ([0, 1, 2, 3, 4, 5, 6, 7], 0.1),  # ER default 0xFE
    "MAP1_S00": ([0], 0.1),        # SC table[0]
    "MAP1_S01": ([0], 0.1),
    "MAP1_S02": ([0], 0.1),        # SU table[0]
    "MAP1_S03": ([0], 0.1),
    "MAP1_S04": ([0], 0.1),        # SU; the school's own table (header.c:26-34)
    "MAP1_S05": ([0, 1], 0.1),     # Split Head alive, flag4 clear
    "MAP1_S06": ([], 0.1),         # EF133 false -> L1 alone -> XOR strips -> none
    "MAP2_S00": ([0, 1], 0.1),     # THR generic; flashlight DISALLOWED at the
    #                                fresh preset (the allowed branch = [0, 2])
    "MAP2_S01": ([0, 1, 2, 3, 4, 5, 6, 7], 0.1),  # ER default
    "MAP2_S02": ([0, 1], 0.1),     # SPR L2
    "MAP2_S03": ([0, 1], 0.1),     # THR flashlight pair, fresh disallowed
    "MAP2_S04": ([0, 1, 2, 3, 4, 5, 6, 7], 0.1),  # ER default
    "MAP3_S00": (None, 0.15),      # HP per-room data table (extern-only)
    "MAP3_S01": (None, 0.15),
    "MAP3_S02": ([0, 1, 2, 3, 4, 5, 6, 7], 240.0),  # HU Track8 literal 0xFE
    "MAP3_S03": (None, 0.15),      # HU per-room table
    "MAP3_S04": (None, 0.15),
    "MAP3_S05": (None, 0.15),
    "MAP3_S06": ([0, 1, 2, 3, 4, 5, 6, 7], 240.0), # HP Track25 L2-8|KeepAlive
    "MAP4_S00": ([0, 1], 0.1),     # SPR L2
    "MAP4_S01": ([0, 1, 2, 3, 4, 5, 6, 7], 0.1),  # ER default
    "MAP4_S02": ([0, 1], 0.1),     # SPU Track17 L2
    "MAP4_S03": ([], 0.1),         # SPU Track33 default L1|KeepAlive -> XOR -> {}
    "MAP4_S04": ([], 0.15),        # HU Track32 L1
    "MAP4_S05": ([], 0.1),         # SPU Track13 default L1
    "MAP4_S06": ([0, 1], 0.1),     # SPR L2
    "MAP5_S00": (None, 0.25),      # DR per-room table
    "MAP5_S01": (None, 0.2),       # RSR per-room table
    "MAP5_S02": ([0, 1, 2, 3, 4, 5, 6, 7], 0.1),  # ER default
    "MAP5_S03": ([0, 1, 2, 3, 4, 5, 6, 7], 0.1),  # ER default
    "MAP6_S00": ([0, 1, 2], 0.2),  # RSU Track20 L2|L3
    "MAP6_S01": ([0, 1, 2, 3, 4, 5, 6, 7], 0.1),  # ER default; fresh song Track23
    "MAP6_S02": ([0, 1, 2, 3, 4, 5, 6, 7], 0.2),  # RSU Track21 !EF469 -> 0x1FE
    "MAP6_S03": ([0, 1], 0.33),    # DRU L2
    "MAP6_S04": ([0, 1], 0.2),     # APU else L2 (rooms 1/2/4/5)
    "MAP6_S05": ([0, 1], 0.2),
    "MAP7_S00": ([], 0.1),         # ER2 Track10 default L1 -> XOR -> {}
    "MAP7_S01": (None, 0.1),       # ER2 per-room table
    "MAP7_S02": (None, 0.1),
    "MAP7_S03": ([], 0.1),         # ER2 Track35 KeepAlive|MuteAll
}
BGM_BOOT_LAYER_DEFAULT = (None, 0.1)

# PitchTbl[12][128] (smf_tables.h:31) packed as hex, 1536 u16 LE - the
# verbatim table Note2Pitch indexes (smf_io.c:27-57). Do NOT regenerate it
# with 0x1000*2^((n+c/128)/12): 775/1536 entries differ by 1 from that
# closed form - the shipped table is the ground truth.
_PITCH_TBL_HEX = (
    "0010011003100510071009100b100c100e101010121014101610181019101b101d101f10"
    "211023102510271028102a102c102e103010321034103510371039103b103d103f104110"
    "43104410461048104a104c104e105010521054105510571059105b105d105f1061106310"
    "6510661068106a106c106e107010721074107610781079107b107d107f10811083108510"
    "871089108b108d108e10901092109410961098109a109c109e10a010a210a410a510a710"
    "a910ab10ad10af10b110b310b510b710b910bb10bd10bf10c010c210c410c610c810ca10"
    "cc10ce10d010d210d410d610d810da10dc10de10e010e110e310e510e710e910eb10ed10"
    "ef10f110f310f510f710f910fb10fd10ff10011103110511071109110b110d110f111111"
    "13111411161118111a111c111e11201122112411261128112a112c112e11301132113411"
    "361138113a113c113e11401142114411461148114a114c114e1150115211541156115811"
    "5a115c115e11601162116411661168116a116c116e11701172117411761178117a117c11"
    "7e11801182118411861188118a118d118f11911193119511971199119b119d119f11a111"
    "a311a511a711a911ab11ad11af11b111b311b511b711b911bb11bd11bf11c211c411c611"
    "c811ca11cc11ce11d011d211d411d611d811da11dc11de11e011e211e511e711e911eb11"
    "ed11ef11f111f311f511f711f911fb11fd11ff1102120412061208120a120c120e121012"
    "12121412161219121b121d121f12211223122512271229122b122d123012321234123612"
    "38123a123c123e12401243124512471249124b124d124f1251125312561258125a125c12"
    "5e12601262126412671269126b126d126f1271127312751278127a127c127e1280128212"
    "8412871289128b128d128f1291129312961298129a129c129e12a012a212a512a712a912"
    "ab12ad12af12b212b412b612b812ba12bc12be12c112c312c512c712c912cc12ce12d012"
    "d212d412d612d912db12dd12df12e112e312e612e812ea12ec12ee12f112f312f512f712"
    "f912fc12fe12001302130413061309130b130d130f1311131413161318131a131d131f13"
    "21132313251328132a132c132e13301333133513371339133c133e134013421344134713"
    "49134b134d13501352135413561359135b135d135f1361136413661368136a136d136f13"
    "71137313761378137a137c137f1381138313851388138a138c138e139113931395139713"
    "9a139c139e13a113a313a513a713aa13ac13ae13b013b313b513b713ba13bc13be13c013"
    "c313c513c713ca13cc13ce13d013d313d513d713da13dc13de13e013e313e513e713ea13"
    "ec13ee13f113f313f513f713fa13fc13fe1301140314051408140a140c140f1411141314"
    "161418141a141d141f1421142314261428142a142d142f1431143414361438143b143d14"
    "3f1442144414471449144b144e14501452145514571459145c145e146014631465146714"
    "6a146c146e1471147314761478147a147d147f1481148414861489148b148d1490149214"
    "9414971499149c149e14a014a314a514a714aa14ac14af14b114b314b614b814bb14bd14"
    "bf14c214c414c714c914cb14ce14d014d314d514d714da14dc14df14e114e314e614e814"
    "eb14ed14f014f214f414f714f914fc14fe1400150315051508150a150d150f1511151415"
    "161519151b151e1520152315251527152a152c152f1531153415361539153b153d154015"
    "4215451547154a154c154f1551155415561559155b155d1560156215651567156a156c15"
    "6f1571157415761579157b157e1580158315851588158a158d158f159215941597159915"
    "9c159e15a115a315a615a815ab15ad15b015b215b515b715ba15bc15bf15c115c415c615"
    "c915cb15ce15d015d315d515d815da15dd15df15e215e415e715e915ec15ef15f115f415"
    "f615f915fb15fe1500160316051608160a160d1610161216151617161a161c161f162116"
    "2416271629162c162e1631163316361638163b163e1640164316451648164a164d165016"
    "5216551657165a165d165f1662166416671669166c166f1671167416761679167c167e16"
    "81168316861689168b168e1690169316961698169b169e16a016a316a516a816ab16ad16"
    "b016b216b516b816ba16bd16c016c216c516c716ca16cd16cf16d216d516d716da16dd16"
    "df16e216e416e716ea16ec16ef16f216f416f716fa16fc16ff160217041707170a170c17"
    "0f171217141717171a171c171f172217241727172a172c172f173217341737173a173c17"
    "3f174217441747174a174d174f175217551757175a175d175f176217651768176a176d17"
    "70177217751778177a177d1780178317851788178b178e1790179317961798179b179e17"
    "a117a317a617a917ac17ae17b117b417b617b917bc17bf17c117c417c717ca17cc17cf17"
    "d217d517d717da17dd17e017e217e517e817eb17ed17f017f317f617f917fb17fe170118"
    "0418061809180c180f181218141817181a181d181f182218251828182b182d1830183318"
    "361839183b183e1841184418471849184c184f185218551857185a185d18601863186618"
    "68186b186e1871187418761879187c187f188218851887188a188d189018931896189818"
    "9b189e18a118a418a718aa18ac18af18b218b518b818bb18be18c018c318c618c918cc18"
    "cf18d218d418d718da18dd18e018e318e618e918eb18ee18f118f418f718fa18fd180019"
    "0219051908190b190e191119141917191a191d191f192219251928192b192e1931193419"
    "37193a193d193f194219451948194b194e195119541957195a195d196019631965196819"
    "6b196e197119741977197a197d1980198319861989198c198f199219951998199b199d19"
    "a019a319a619a919ac19af19b219b519b819bb19be19c119c419c719ca19cd19d019d319"
    "d619d919dc19df19e219e519e819eb19ee19f119f419f719fa19fd19001a031a061a091a"
    "0c1a0f1a121a151a181a1b1a1e1a211a241a271a2a1a2d1a301a331a361a391a3c1a3f1a"
    "421a451a481a4b1a4e1a511a551a581a5b1a5e1a611a641a671a6a1a6d1a701a731a761a"
    "791a7c1a7f1a821a851a881a8b1a8f1a921a951a981a9b1a9e1aa11aa41aa71aaa1aad1a"
    "b01ab31ab71aba1abd1ac01ac31ac61ac91acc1acf1ad21ad51ad91adc1adf1ae21ae51a"
    "e81aeb1aee1af11af51af81afb1afe1a011b041b071b0a1b0e1b111b141b171b1a1b1d1b"
    "201b231b271b2a1b2d1b301b331b361b391b3d1b401b431b461b491b4c1b4f1b531b561b"
    "591b5c1b5f1b621b661b691b6c1b6f1b721b751b791b7c1b7f1b821b851b891b8c1b8f1b"
    "921b951b981b9c1b9f1ba21ba51ba81bac1baf1bb21bb51bb81bbc1bbf1bc21bc51bc81b"
    "cc1bcf1bd21bd51bd81bdc1bdf1be21be51be91bec1bef1bf21bf51bf91bfc1bff1b021c"
    "061c091c0c1c0f1c131c161c191c1c1c201c231c261c291c2d1c301c331c361c3a1c3d1c"
    "401c431c471c4a1c4d1c511c541c571c5a1c5e1c611c641c671c6b1c6e1c711c751c781c"
    "7b1c7e1c821c851c881c8c1c8f1c921c961c991c9c1c9f1ca31ca61ca91cad1cb01cb31c"
    "b71cba1cbd1cc11cc41cc71ccb1cce1cd11cd51cd81cdb1cdf1ce21ce51ce91cec1cef1c"
    "f31cf61cf91cfd1c001d031d071d0a1d0d1d111d141d171d1b1d1e1d221d251d281d2c1d"
    "2f1d321d361d391d3d1d401d431d471d4a1d4d1d511d541d581d5b1d5e1d621d651d691d"
    "6c1d6f1d731d761d7a1d7d1d801d841d871d8b1d8e1d911d951d981d9c1d9f1da31da61d"
    "a91dad1db01db41db71dbb1dbe1dc11dc51dc81dcc1dcf1dd31dd61dda1ddd1de01de41d"
    "e71deb1dee1df21df51df91dfc1d001e031e061e0a1e0d1e111e141e181e1b1e1f1e221e"
    "261e291e2d1e301e341e371e3b1e3e1e421e451e491e4c1e501e531e571e5a1e5e1e611e"
    "651e681e6c1e6f1e731e761e7a1e7d1e811e841e881e8b1e8f1e931e961e9a1e9d1ea11e"
    "a41ea81eab1eaf1eb21eb61eb91ebd1ec11ec41ec81ecb1ecf1ed21ed61ed91edd1ee11e"
    "e41ee81eeb1eef1ef21ef61efa1efd1e011f041f081f0c1f0f1f131f161f1a1f1d1f211f"
    "251f281f2c1f2f1f331f371f3a1f3e1f421f451f491f4c1f501f541f571f5b1f5e1f621f"
    "661f691f6d1f711f741f781f7b1f7f1f831f861f8a1f8e1f911f951f991f9c1fa01fa41f"
    "a71fab1faf1fb21fb61fba1fbd1fc11fc51fc81fcc1fd01fd31fd71fdb1fde1fe21fe61f"
    "e91fed1ff11ff41ff81ffc1f"
)

def _pitch_tbl():
    d = bytes.fromhex(_PITCH_TBL_HEX)
    flat = struct.unpack("<1536H", d)
    return [list(flat[i * 128:(i + 1) * 128]) for i in range(12)]

PITCH_TBL = _pitch_tbl()


# ============================================================
# SPU ADPCM decode (copied verbatim from ipd2gltf.py:3048-3080 - the
# DuckStation-verbatim port; swanstation src/core/spu.cpp:1221-1222 taps)
# ============================================================
_VADPCM_FILTER_POS = (0, 60, 115, 98, 122)
_VADPCM_FILTER_NEG = (0, 0, -52, -55, -60)


def _vadpcm_decode_block(blk, s1, s2):
    """SPU::Voice::DecodeBlock (swanstation spu.cpp:1211-1250) verbatim
    port: 16-byte block -> 28 samples. shift>12 acts as 9, filter clamps
    to 4 (spu.h:191-197); nibbles LOW first (spu.h:199)."""
    shift = blk[0] & 0x0F
    fidx = (blk[0] >> 4) & 0x07
    if shift > 12:
        shift = 9
    if fidx > 4:
        fidx = 4
    fp = _VADPCM_FILTER_POS[fidx]
    fn = _VADPCM_FILTER_NEG[fidx]
    out = []
    for i in range(14):
        b = blk[2 + i]
        for nib in (b & 0x0F, b >> 4):
            sample = (nib << 12 if nib < 8 else (nib << 12) - 0x10000) >> shift
            sample = (sample + ((s1 * fp) >> 6) + ((s2 * fn) >> 6)) & 0xFFFFFFFF
            if sample & 0x80000000:
                sample -= 0x100000000
            if sample < -32768:
                sample = -32768
            elif sample > 32767:
                sample = 32767
            out.append(sample)
            s2 = s1
            s1 = sample
    return out, s1, s2


# ============================================================
# KDT parse
# ============================================================
def _read_varinum(d, off):
    """readvarinum (smf_mid.c:105-137): MIDI variable-length quantity; a
    single 0x00 byte is a delta of 0."""
    c = d[off]
    off += 1
    if c == 0:
        return 0, off
    value = c
    if c & 0x80:
        value = c & 0x7F
        while True:
            c = d[off]
            off += 1
            value = (value << 7) + (c & 0x7F)
            if not (c & 0x80):
                break
    return value, off


def _delta_time_conv(delta, hosei, division):
    """delta_time_conv (smf_mid.c:700-747) verbatim: the raw varlen delta
    plus the carried remainder -> (internal tick, new remainder)."""
    if division in (48,):
        delta = delta * 10 + hosei
        hosei = delta & 3
        delta //= 4
    elif division in (96,):
        delta = delta * 5 + hosei
        hosei = delta & 3
        delta //= 4
    elif division in (192, 240):
        delta += hosei
        hosei = delta & 1
        delta //= 2
    elif division in (288, 360):
        delta //= 3
    elif division in (480, 384):
        delta += hosei
        hosei = delta & 3
        delta //= 4
    elif division in (768, 960):
        delta += hosei
        hosei = delta & 7
        delta //= 8
    return delta, hosei


DEFAULT_TEMPO2 = 104      # smf_mid.c:827 (midi_file_out KDT track setup)


def tick_hz(tempo2):
    """The tick law: midi_smf_main runs 10x per 60 Hz vsync (smf_main.c:131-157)
    and a tick fires when tempo_14 (+= tempo2 per call, smf_mid.c:873-887)
    wraps 256 -> 60*10*tempo2/256 Hz."""
    return 600.0 * tempo2 / 256.0


class KdtBank:
    """One parsed .KDT file (the Seqhdr + the full track event walk).

    Header (Seqhdr, libsd.h:72-80; readheader KDT_MODE, smf_mid.c:265-278;
    the layout choice smf_mid.c:806-816):
      form[4] = 'KDT1' -> data starts at 16 + tracks*2 (the u16 tr_size[]
      ride at offset 16); form[3] != '1' ('KDT ') -> the fixed 0x50 header
      with tr_size[32] at 16.
      size_4  = data size, tb_8 = division (480 for every shipped KDT),
      tracks_C = track count (capped at 32, smf_mid.c:271-274).
    Track k spans [data_start + sum(tr_size[:k]), +tr_size[k]).

    events: one dict per walked event, in file order, each carrying
    (track, tick, type, chain + the event's verbatim parameters). The
    walk is the readtrack2 port (smf_mid.c:614-684) with the midi_file_out
    first-delta read (smf_mid.c:834), the chain rule (a 2-byte event whose
    operand has bit7 set chains the next event AT THE SAME tick - no delta
    is read; midi_smf_main:890-919) and delta_time_conv (smf_mid.c:730-735
    for division 480).
    """

    def __init__(self, path):
        self.path = path
        d = open(path, "rb").read()
        self.data = d
        self.file_size = len(d)
        magic = d[0:4]
        if magic not in (b"KDT1", b"KDT "):
            raise ValueError(f"{path}: not a KDT (magic {magic!r}; "
                             "SD_MAGIC_KDT/KDT1 libsd.h:22-23)")
        self.magic = magic.decode("ascii")
        self.size_4, self.division, ntracks = struct.unpack_from("<III", d, 4)
        if magic == b"KDT1":
            self.tracks = ntracks
            self.tr_sizes = list(struct.unpack_from("<%dH" % ntracks, d, 16))
            self.data_start = 16 + ntracks * 2        # smf_mid.c:809-811
        else:
            self.tracks = min(ntracks, 32)
            self.tr_sizes = list(struct.unpack_from("<32H", d, 16))
            self.data_start = 0x50                    # smf_mid.c:815
        self.events = []          # the flat, file-order event stream
        self.tempo_changes = []   # (tick, tempo2) - the global timeline
        self.loop_markers = []    # the NRPN 0x63/0x14 + 0x63/0x1E markers
        self._walk()

    # -- the readtrack2 walk -----------------------------------------
    def _walk(self):
        d = self.data
        division = self.division
        for tr in range(self.tracks):
            size = self.tr_sizes[tr]
            if size == 0:
                continue
            off = self.data_start + sum(self.tr_sizes[:tr])
            end = off + size
            tick = 0
            hosei = 0
            chain = False      # first delta was read pre-playback (smf_mid.c:834)
            eof = False
            midi_ch = 0       # p->midi_ch_27 (SMF zero-init; set by op 0x46)
            last_note = None # p->status_value_25 (smf_mid.c:633)
            prog_by_chan = {}
            while off < end and not eof:
                if not chain:
                    delta, off = _read_varinum(d, off)
                    delta, hosei = _delta_time_conv(delta, hosei, division)
                    tick += delta
                b = d[off]
                ev = {"track": tr, "tick": tick, "chain": False}
                if b < 0x80:
                    # note-on (vel 0 == key_off, smf_mid.c:622-634)
                    note = b
                    vel_raw = d[off + 1]
                    off += 2
                    vel = vel_raw & 0x7F
                    chain = bool(vel_raw & 0x80)
                    last_note = note
                    ev["type"] = "noteOn" if vel else "noteOff"
                    ev.update({"note": note, "vel": vel, "channel": midi_ch,
                               "prog": prog_by_chan.get(midi_ch, 0)})
                else:
                    op = b & 0x7F
                    if op == 0x7F:                     # end-of-track
                        off += 2                        # smf_mid.c:671-674
                        ev["type"] = "endOfTrack"
                        eof = True
                        chain = False
                    elif op in (0x4A, 0x4B):           # key-off (1 byte)
                        off += 1
                        chain = (op == 0x4B)            # 0x4B chains (:643-645)
                        ev["type"] = "keyOff"
                        ev["note"] = last_note
                        ev["channel"] = midi_ch
                    else:
                        v_raw = d[off + 1]
                        off += 2
                        v = v_raw & 0x7F
                        chain = bool(v_raw & 0x80)
                        if op == 0x46:                 # midi channel (:666-669)
                            ev["type"] = "midiChannel"
                            ev["channel"] = v & 0xF
                            midi_ch = v & 0xF
                        elif op == 0x47:               # tempo (:647-654)
                            ev["type"] = "tempo"
                            ev["value"] = v
                            ev["tempo2"] = v * 2 + 2
                            ev["tickHz"] = tick_hz(v * 2 + 2)
                            self.tempo_changes.append((tick, v * 2 + 2))
                        elif op == 0x48:               # pitch bend (:656-659)
                            ev["type"] = "pitchBend"
                            ev["value"] = v
                            ev["channel"] = midi_ch
                        elif op == 0x49:               # program change (:661-664)
                            ev["type"] = "programChange"
                            ev["prog"] = v
                            ev["channel"] = midi_ch
                            prog_by_chan[midi_ch] = v
                        else:                          # control change (:676-679)
                            ev["type"] = "controlChange"
                            ev["ctrl"] = op
                            ev["value"] = v
                            ev["channel"] = midi_ch
                            if op == 0x63 and v == 0x14:   # loop START
                                ev["loopMarker"] = "start"
                                self.loop_markers.append(
                                    {"track": tr, "tick": tick, "kind": "start"})
                            elif op == 0x63 and v == 0x1E:  # loop END
                                ev["loopMarker"] = "end"
                                self.loop_markers.append(
                                    {"track": tr, "tick": tick, "kind": "end"})
                ev["chain"] = chain and not eof
                self.events.append(ev)

    # -- derived timelines -------------------------------------------
    def loop(self):
        """The KDT loop (NRPN markers, smf_mid.c:438-476 + the jumps at
        smf_mid.c:931-973): the 0x63/0x14 marker captures every track's
        position (loop_point, loop_count = 127 = the infinite-loop sentinel
        - 127 is NOT decremented, smf_mid.c:948-953); 0x63/0x1E jumps all
        tracks back to it. Song-level: [startTick, endTick] forever."""
        starts = [m["tick"] for m in self.loop_markers if m["kind"] == "start"]
        ends = [m["tick"] for m in self.loop_markers if m["kind"] == "end"]
        if not starts or not ends:
            return None
        return {"startTick": min(starts), "endTick": max(ends),
                "count": "infinite (loop_count 127, smf_mid.c:939-953)",
                "citations": ["smf_mid.c:438-476 (chanmessage NRPN)",
                              "smf_mid.c:931-973 (midi_smf_main loop jump)"]}

    def tick_time(self, tick):
        """Absolute seconds for a tick on the global tempo timeline (the
        0x47 tempo applies to ALL tracks of the song, smf_mid.c:649-653;
        default tempo2 = 104, smf_mid.c:827). Sub-tick ordering of a tempo
        vs. same-tick events of other tracks follows the engine's track
        order only at runtime; merging at the tempo's own tick is the
        documented approximation."""
        t = 0.0
        last = 0
        tempo2 = DEFAULT_TEMPO2
        for at, t2 in self.tempo_changes:
            if at >= tick:
                break
            t += (at - last) / tick_hz(tempo2)
            tempo2, last = t2, at
        t += (tick - last) / tick_hz(tempo2)
        return t

    def summary(self):
        per_track = {}
        for ev in self.events:
            per_track.setdefault(ev["track"], {"events": 0, "notes": 0})
            per_track[ev["track"]]["events"] += 1
            if ev["type"] in ("noteOn", "noteOff"):
                per_track[ev["track"]]["notes"] += 1
        n_on = sum(1 for e in self.events if e["type"] == "noteOn")
        n_off = sum(1 for e in self.events if e["type"] in ("noteOff", "keyOff"))
        return {
            "magic": self.magic, "fileSize": self.file_size, "size_4": self.size_4,
            "division": self.division, "tracks": self.tracks,
            "dataStart": self.data_start,
            "events": len(self.events), "noteOns": n_on,
            "noteOffs": n_off, "perTrack": per_track,
            "tempoChanges": self.tempo_changes,
            "loop": self.loop(),
            "defaultTickHz": tick_hz(DEFAULT_TEMPO2),
        }


# ============================================================
# the paired MusicKeys VAB (standalone minimal _VabBank copy,
# ipd2gltf.py:3083-3187 - cites smf_snd.c:558/624/680/1428 +
# psyq/libsnd.h:79-137)
# ============================================================
class KdtVab:
    """The MusicKeys VAB that Sd_KdtLoad_TaskAdd loads alongside the KDT
    (sd_call.c:1567: SD_Call(task+173) -> vab_id 3, sd_call.c:1653).

    Layout: vh = 0xA20 + ps*0x200 (VabHdr 32 B + ProgAtr[128] 0x800 B +
    VagAtr[16*ps] 0x200*ps + u16 vag_size[256]). Programs are indexed
    COMPACTED at key-on time: the count of ProgAtr.tones != 0 before the
    MIDI program (key_on, smf_io.c:918-924). NOTE the MusicKeys VABs ship
    with more 'tones != 0' programs than ps covers (e.g. A2.VAB ps=7 with
    27 such programs) - the KDTs only reference programs 0..ps-1, whose
    compacted index equals the raw index; entries past 16*ps would read the
    size-table region of the buffer and are flagged, never hit in practice.
    """

    def __init__(self, name, data):
        self.name = name
        self.data = data
        if data[:4] != b"pVAB" and data[:4] != bytes((0x70, 0x42, 0x41, 0x56)):
            raise ValueError(f"{name}: not a VAB (magic {data[:4]!r})")
        self.form, self.ver, self.vabid = struct.unpack_from("<IIl", data, 0)
        self.ps = struct.unpack_from("<H", data, 0x12)[0]
        self.ts = struct.unpack_from("<H", data, 0x14)[0]
        self.vs = struct.unpack_from("<H", data, 0x16)[0]
        (self.mvol, self.pan, self.attr1, self.attr2) = \
            struct.unpack_from("<BBBB", data, 0x18)
        self.fsize = struct.unpack_from("<I", data, 0x0C)[0]
        self.body_off = 0xA20 + self.ps * 0x200          # smf_snd.c:558
        self.size_tab = struct.unpack_from("<256H", data,
                                           0x820 + self.ps * 0x200)
        self.progs = []
        for i in range(128):
            tones, mvol, mpan, mode, prior = struct.unpack_from(
                "<BBBBB", data, 0x20 + i * 16)[:5]
            self.progs.append({"tones": tones, "mvol": mvol, "mpan": mpan,
                               "mode": mode, "prior": prior})
        self.vagatrs = []
        for i in range(16 * self.ps):
            o = 0x820 + i * 32
            (prior, mode, vol, pan, center, shift, mn, mx) = \
                struct.unpack_from("<8B", data, o + 0)
            adsr1, adsr2, prog_a, vag = struct.unpack_from("<HHHH", data, o + 16)
            self.vagatrs.append({
                "progA": prog_a, "tone": i % 16, "vag": vag, "vol": vol,
                "pan": pan, "center": center, "shift": shift,
                "min": mn, "max": mx, "mode": mode,
                "adsr1": adsr1, "adsr2": adsr2,
            })
        body = sum(self.size_tab[1:self.vs + 1]) * 8
        if body != self.fsize - self.body_off:
            raise ValueError(
                f"{name}: VAG body {body} != fsize {self.fsize} - vh "
                f"{self.body_off} (corrupt VAB?)")

    def compact_prog(self, prog):
        """The key_on compaction (smf_io.c:918-924): the count of programs
        with ProgAtr.tones != 0 before `prog`."""
        n = 0
        for i in range(prog):
            if self.progs[i]["tones"] != 0:
                n += 1
        return n

    def tones_for_note(self, prog, note):
        """SdVoKeyOn's selection law (key_on, smf_io.c:928-933): every tone
        of ProgAtr[prog] (tone < tones) whose VagAtr[(sp28*16)+tone] has
        vag != 0 and min <= note <= max."""
        cp = self.compact_prog(prog)
        tones = self.progs[prog]["tones"] if prog < 128 else 0
        out = []
        for tone in range(tones):
            idx = cp * 16 + tone
            if idx >= len(self.vagatrs):
                continue    # past the on-disk VagAtr array (never shipped)
            a = self.vagatrs[idx]
            if a["vag"] != 0 and a["min"] <= note <= a["max"]:
                out.append(a)
        return out

    def decode_vag(self, vag_no):
        """Decode VAG #vag_no (1-based) to PCM16 samples + the SPU loop
        points as frames (the ipd2gltf.py:3160-3187 pattern; the address
        law itself is key_on's, smf_io.c:1057-1062). Returns (samples,
        loop_start, loop_end, sustain)."""
        if not (1 <= vag_no <= 255):
            raise ValueError(f"vag #{vag_no} out of range")
        off = self.body_off + 8 * sum(self.size_tab[0:vag_no])
        size = 8 * self.size_tab[vag_no]
        samples = []
        ls = le = None
        le_flags = 0
        s1 = s2 = 0
        for bi in range(size // 16):
            blk = self.data[off + bi * 16: off + bi * 16 + 16]
            f = blk[1]
            if f & 0x04:
                ls = bi          # loop_start: repeat address
            if f & 0x01:
                le = bi           # loop_end: jump after this block
                le_flags = f
            sm, s1, s2 = _vadpcm_decode_block(blk, s1, s2)
            samples.extend(sm)
        loop_start = 28 * ls if ls is not None else None
        loop_end = 28 * (le + 1) if le is not None else None
        sustain = bool(le_flags & 0x02)
        return samples, loop_start, loop_end, sustain


def _note2_pitch(note, cent, sample_note, sample_cent, tbl):
    """Note2Pitch verbatim (smf_io.c:27-57; ipd2gltf.py:3243-3254 copy)."""
    total_cent = cent + sample_cent
    pitch_steps = (total_cent + 127) if total_cent < 0 else total_cent
    pitch_steps = pitch_steps >> 7
    final_note = note + pitch_steps
    cent_offset = total_cent - (pitch_steps << 7)
    note_diff = final_note - sample_note
    if note_diff >= 0:
        return tbl[note_diff % 12][cent_offset] << (note_diff // 12)
    abs_diff = -note_diff
    return tbl[(12 - (abs_diff % 12)) % 12][cent_offset] >> ((abs_diff + 11) // 12)


# ============================================================
# bgmCmd -> KDT+VAB resolution (song_control.c's indexing law)
# ============================================================
def bgm_cmd_value(bgm_cmd):
    """bgmCmd symbolic name or int -> the e_BgmCmd value
    (BgmCmd_TrackN == N; bgm_update.h:65-109)."""
    if bgm_cmd is None:
        return None
    if isinstance(bgm_cmd, bool):
        return None
    if isinstance(bgm_cmd, int):
        return bgm_cmd
    s = str(bgm_cmd).strip()
    if s in BGM_CMD_SPECIAL:
        return BGM_CMD_SPECIAL[s]
    if s.startswith("BgmCmd_Track"):
        try:
            return int(s[len("BgmCmd_Track"):])
        except ValueError:
            return None
    try:
        return int(s)
    except ValueError:
        return None


def room_bgm_info(bgm_event, bgm_cmd, map_type=None):
    """The full resolution dict for a map overlay's .bgmEvent/.bgmCmd pair
    (header.c fields, map.h:439-441). The indexing law:

        bgmIdx = bgmCmd                                   (e_BgmCmd value)
        task  = g_BgmTaskLoad[bgmIdx]                      song_control.c:14-20 (Sd_BgmSet :119)
        kdt   = g_AudioData[54 + task]                     sd_call.c:1580
        vab   = g_AudioData[(task + 173) - 160]            sd_call.c:1567 -> :1296

    bgmCmd 0/1 (UpdateLayers/UpdateTrack) mean 'no song of one's own':
    Sd_BgmSet returns without loading (song_control.c:106-120) and the
    .bgmEvent routine drives the choice instead (Bgm_Update,
    bgm_update.c:40-52 - e.g. bgm_THR.c:87-108 MAP0_S01 picks Track9/30/6,
    bgm_HP.c:13-16 picks Track25/16). The STATIC header value is the
    unbiased default (the same contract as the ambience side).
    """
    idx = bgm_cmd_value(bgm_cmd)
    out = {
        "bgmEvent": bgm_event,
        "bgmCmd": bgm_cmd,
        "bgmIdx": idx,
        "mapType": map_type,
        "citations": [
            "song_control.c:14-20 g_BgmTaskLoad[42]",
            "song_control.c:106-120 Sd_BgmSet -> SD_Call(g_BgmTaskLoad[bgmIdx])",
            "sd_call.c:259-262 SD_Call task 32..71 -> Sd_KdtLoad_TaskAdd",
            "sd_call.c:1580 KDT row = g_AudioData[54 + task]",
            "sd_call.c:1567 SD_Call(task+173) -> :1296 VAB row = g_AudioData[task+13]",
            "sd_call.c:1653 SdSeqOpen(g_Sd_KdtBuffer[type], 3)",
            "audio_data.USA.inc:47-127 (the MusicKeys/MusicSheet rows)",
        ],
    }
    if idx is None or idx < 2 or idx >= len(BGM_TASK_LOAD):
        out.update({"task": None, "kdt": None, "vab": None})
        return out
    task = BGM_TASK_LOAD[idx]
    krow = 54 + task
    vrow = task + 13
    kdt = _AUDIO_DATA_USA[krow]
    vab = _AUDIO_DATA_USA[vrow]
    flags, fade = BGM_BOOT_LAYER_FLAGS.get(
        (map_type or ""), BGM_BOOT_LAYER_DEFAULT)
    out.update({
        "task": task,
        "kdtRow": krow, "vabRow": vrow,
        "kdt": kdt[0], "kdtFileSize": kdt[3], "kdtFileOffset": kdt[4],
        "vab": vab[0], "vabFileSize": vab[3], "vabFileOffset": vab[4],
        "channelSetIdx": BGM_CHANNEL_SET[idx],
        "layerChannels": SONG_LAYER_CHANNELS[BGM_CHANNEL_SET[idx]],
        "layerChannelsNote":
            "g_Sd_SongLayerChannels[41][16] (sd_dat.c:39-81) row for this "
            "song: layer slot i -> the MIDI channel it drives (0 = unused); "
            "indexed by the u8 cast of the channel-set task (sd_call.c:785/"
            ":813), i.e. g_BgmChannelSetTask[bgmIdx] & 0xFF = task-31 "
            "(song_control.c:23-35, sd_call.h:81-82)",
        "layerFlags": flags,
        "layerFlagsNote":
            ("the fresh-boot layer set the players arm (the post-XOR "
             "slot-target bits, bgm_update.c:174-181 — the W109-A "
             "per-overlay survey of every Map_RoomBgmInit fresh-boot "
             "form); null = the overlay's fresh value rides a per-room "
             "data table absent from the decomp sources — the law is "
             "unknowable, NOT emitted, and the players keep the "
             "documented legacy all-audible form"),
        "fadeSpeed": fade,
        "vabId": 3,   # AudioType_MusicKeys (sd_call.h:96-103; sd_call.c:1653)
    })
    return out


def resolve_room_bgm(bgm_event, bgm_cmd, map_type=None):
    """bgmEvent/bgmCmd -> (kdt_name, vab_name) - song_control.c's
    g_BgmTaskLoad indexing (see room_bgm_info for the full law)."""
    info = room_bgm_info(bgm_event, bgm_cmd, map_type)
    return info.get("kdt"), info.get("vab")


# ============================================================
# the renderer
# ============================================================
class KdtRenderer:
    """The note-event stream (and optional pre-rendered WAV) for one room
    bgm: a KDT, its paired MusicKeys VAB (vab_paths: {name: path}), and
    the room's bgmCmd (for the src provenance)."""

    def __init__(self, kdt_path, vab_paths=None, room_bgm_cmd=None):
        self.kdt = KdtBank(kdt_path)
        self.vab_paths = dict(vab_paths or {})
        self.room_bgm_cmd = room_bgm_cmd
        stem = self.kdt.path.replace("\\", "/").rsplit("/", 1)[-1]
        stem = stem[:-4] if stem[-4:].upper() == ".KDT" else stem
        self.kdt_name = stem.upper() + ".KDT"
        self.vab_name = stem.upper() + ".VAB"
        self.vab = self._load_vab()
        self.src = room_bgm_info(None, room_bgm_cmd) if room_bgm_cmd else None
        if self.src:
            self.src["bgmEvent"] = None
        self._vag_cache = {}

    def _load_vab(self):
        if not self.vab_paths:
            return None
        want = self.vab_name
        hit = None
        for name, path in self.vab_paths.items():
            if name.upper() == want:
                hit = path
                break
        if hit is None and len(self.vab_paths) == 1:
            hit = next(iter(self.vab_paths.values()))
        if hit is None:
            return None
        data = open(hit, "rb").read()
        return KdtVab(self.vab_name, data[:struct.unpack_from("<I", data, 12)[0]])

    # -- the song resolution (the requested API shape) ---------------
    @staticmethod
    def resolve_room_bgm(bgm_event, bgm_cmd, map_type=None):
        """bgmEvent/bgmCmd -> (kdt_name, vab_name): song_control.c's
        g_BgmTaskLoad indexing (see room_bgm_info for the full law)."""
        return resolve_room_bgm(bgm_event, bgm_cmd, map_type)

    # -- the timed event stream --------------------------------------
    def render_events(self):
        """The timed event stream: every KDT event with absolute tick,
        seconds (the 60*10*tempo2/256 Hz law), the channel's program and,
        when the VAB is present, the resolved VAG tones per note-on
        (key_on smf_io.c:918-933 + Note2Pitch smf_io.c:27-57).

        W99-G1: the RAW 4-bit ADPCM VAG payloads ride a per-song `vags`
        table (each referenced VAG emitted ONCE — the notes share them),
        byte-exact game data, base64. The address law is key_on's own
        (smf_io.c:1057-1062: VAG address = sum(size_tab[0..vag)) * 8);
        the decode law for players: DuckStation SPU::Voice::DecodeBlock
        (16-byte block = 28 samples; the block flags carry the SPU loop
        points 0x04/0x01/0x02)."""
        bank = self.vab
        out = []
        vag_table = {}        # vag number -> emitted row (the dedupe)     
        for ev in self.kdt.events:
            row = {
                "track": ev["track"], "tick": ev["tick"],
                "time": round(self.kdt.tick_time(ev["tick"]), 6),
                "type": ev["type"],
            }
            for k in ("note", "vel", "channel", "prog", "value", "ctrl",
                      "tempo2", "tickHz", "loopMarker", "chain"):
                if k in ev:
                    row[k] = ev[k]
            if ev["type"] == "noteOn" and bank is not None:
                voices = []
                for atr in bank.tones_for_note(ev["prog"], ev["note"]):
                    pitch = _note2_pitch(ev["note"], 0, atr["center"],
                                          atr["shift"], PITCH_TBL)
                    rate = (44100 * pitch + 0x800) // 0x1000
                    # W99-G1: the payload rides the per-song vags table
                    # (emitted once per VAG — the notes reference it)     
                    import base64 as _b64mod
                    vag_no = atr["vag"]
                    if vag_no not in vag_table:
                        _off = bank.body_off + 8 * sum(bank.size_tab[0:vag_no])
                        _size = 8 * bank.size_tab[vag_no]
                        vag_table[vag_no] = {
                            "vag": vag_no,
                            "bytes": _b64mod.b64encode(
                                bank.data[_off:_off + _size]).decode("ascii"),
                            "size": _size,
                            "note": ("raw 4-bit SPU-ADPCM blocks, base64 — "
                                     "the byte-exact game payload; decode "
                                     "law: DuckStation SPU::Voice::"
                                     "DecodeBlock (16 B block = 28 samples, "
                                     "the flags carry the SPU loop points)"),
                        }
                    voices.append({
                        "vag": atr["vag"], "tone": atr["tone"],
                        "center": atr["center"], "shift": atr["shift"],
                        "keyRange": [atr["min"], atr["max"]],
                        "toneVol": atr["vol"], "pan": atr["pan"],
                        "adsr": [atr["adsr1"], atr["adsr2"]],
                        "pitch": pitch, "sampleRate": rate,
                        "rateLaw": "44100*pitch/0x1000",
                    })
                row["voices"] = voices
            out.append(row)
        if vag_table:
            self.last_vags = [vag_table[k] for k in sorted(vag_table)]
        else:
            self.last_vags = []
        return out

    # -- the optional pre-render -------------------------------------
    def render_wav(self, sample_rate=44100):
        """OPTIONAL pre-render: mix ONE loop cycle (tick 0 .. loop end, or
        the track end without markers) of the BGM as mono PCM16 WAV bytes,
        or None when the VAB is unavailable / nothing resolves.

        The voice decode is the bed's exact pattern (KdtVab.decode_vag ->
        _vadpcm_decode_block, the DuckStation-verbatim port). Scheduling:
        every key-on starts at its event's tick (-> seconds) at the
        Note2Pitch rate; at most 24 voices sound at once (the SPU port
        count, smf_io.c:14 smf_port[24]; the oldest is stolen when full -
        voice_check's law, smf_io.c:849-879); a sustain VAG repeats its
        [loop_start, loop_end) region (the SPU 0x04/0x01 block flags), a
        one-shot plays out (the ADSR release after key-off is not modeled).

        GAIN IS A DOCUMENTED SIMPLIFICATION:
        PERFORMANCE NOTE: the mix is a pure-Python per-sample loop -
        roughly 1-2 minutes per minute of song (A2.KDT's 50 s cycle
        renders in ~1:45); long KDTs (B.KDT, 120 s cycle, ~6 k events)
        take several minutes. The EVENT STREAM is the required emission;
        the pre-render is a consumer convenience.

        GAIN IS A DOCUMENTED SIMPLIFICATION:
        vel/127 * VagAtr.vol/127 * 1/32 - the 1/32 is the layer-volume cap
        the game itself clamps the BGM channel volumes to (Q12(0.0312),
        bgm_update.c:260-264); the full law multiplies volume_calc
        (smf_io.c:1148), the seq mvol (smf_io.c:1150-1151) and the runtime
        layer/channel volumes (bgm_update.c:183-268) - the consumer drives
        those from `events` (each voice row carries the verbatim
        vol/pan/adsr/pitch). The mix is peak-normalized to 0.8 of full scale. Pitch
        bends and control changes ride as data."""
        if self.vab is None:
            return None
        evs = self.kdt.events
        if not evs:
            return None
        lp = self.kdt.loop()
        cyc_end_tick = lp["endTick"] if lp else max(e["tick"] for e in evs)
        cyc_end = self.kdt.tick_time(cyc_end_tick)
        n_out = int(cyc_end * sample_rate) + 1
        mix = [0.0] * n_out

        # gather the key-on schedule: (t0, one-shot?, atr, note, gain)
        sched = []
        for ev in evs:
            if ev["type"] != "noteOn":
                continue
            t0 = self.kdt.tick_time(ev["tick"])
            for atr in self.vab.tones_for_note(ev["prog"], ev["note"]):
                gain = (ev["vel"] / 127.0) * (atr["vol"] / 127.0) * 0.03125
                sched.append((t0, atr, ev["note"], gain))
        if not sched:
            return None
        # the 24-voice slot simulation (smf_port[24], smf_io.c:14): a
        # sustain voice holds its slot to the cycle end; a one-shot frees
        # it after its length; when all 24 ring, the OLDEST is stolen
        # (voice_check, smf_io.c:849-879) - a stolen voice's already-mixed
        # tail stays in the mix (the engine's key-off release is not
        # modeled). Voices are mixed AT assignment time.
        slots = []      # [t_start, t_free]
        added = 0
        for t0, atr, note, gain in sched:
            key = atr["vag"]
            if key not in self._vag_cache:
                self._vag_cache[key] = self.vab.decode_vag(atr["vag"])
            samples, ls, le, sustain = self._vag_cache[key]
            holds = sustain and ls is not None and le is not None and le > ls
            t_free = None if holds else t0 + len(samples) / 44100.0
            si = next((i for i, s in enumerate(slots)
                       if s[1] is not None and s[1] <= t0), None)
            if si is None:
                if len(slots) < 24:
                    slots.append([t0, t_free])
                else:   # steal the oldest-started slot
                    slots[min(range(len(slots)), key=lambda k: slots[k][0])] = \
                        [t0, t_free]
            else:
                slots[si] = [t0, t_free]
            added += self._schedule_voice(atr, note, t0, mix, sample_rate,
                                          gain)
        if added == 0:
            return None
        # peak-normalize to 0.8 of full scale, then clip + pack
        peak = max((abs(s) for s in mix), default=0.0) or 1.0
        full = 32767.0
        scale = (0.8 * full / peak) if peak > 0.8 * full else 1.0
        pcm = struct.pack("<%dh" % n_out,
                          *(_clamp16(s * scale) for s in mix))
        fmt = struct.pack("<4sIHHIIHH", b"fmt ", 16, 1, 1,
                          sample_rate, sample_rate * 2, 2, 16)
        body = fmt + struct.pack("<4sI", b"data", len(pcm)) + pcm
        return struct.pack("<4sI4s", b"RIFF", 4 + len(body), b"WAVE") + body

    def _schedule_voice(self, atr, note, t0, mix, sample_rate, gain):
        """Mix one key-on voice at t0: the VAG decoded once (cached), the
        Note2Pitch rate, and the SPU loop semantics - a sustain voice
        (loop_end|loop_repeat flags 0x03) repeats [loop_start, loop_end)
        for the rest of the cycle; a one-shot plays its full length (the
        ADSR release after key-off is not modeled - documented)."""
        key = atr["vag"]
        if key not in self._vag_cache:
            self._vag_cache[key] = self.vab.decode_vag(atr["vag"])
        samples, ls, le, sustain = self._vag_cache[key]
        if not samples:
            return 0
        pitch = _note2_pitch(note, 0, atr["center"], atr["shift"], PITCH_TBL)
        rate = (sample_rate * pitch + 0x800) // 0x1000
        if rate <= 0:
            return 0
        start = int(t0 * sample_rate)
        if start >= len(mix):
            return 0
        n = len(samples)
        loops = sustain and ls is not None and le is not None and le > ls
        i = 0
        out_i = start
        while out_i < len(mix):
            seg_end = le if loops else n
            while i < seg_end and out_i < len(mix):
                mix[out_i] += samples[i] * gain
                i += 1
                out_i += 1
            if not loops:
                break
            i = ls      # SPU repeat address (the 0x04/0x01 block flags)
        return 1


def _clamp16(x):
    return max(-32768, min(32767, int(round(x))))


# ============================================================
# CLI (the test harness)
# ============================================================
def _main(argv):
    import argparse
    ap = argparse.ArgumentParser(
        description="KDT BGM emission test: parse + resolve + (optional) render")
    ap.add_argument("kdt")
    ap.add_argument("vab_dir", nargs="?",
                    help="directory holding the paired .VAB (and more)")
    ap.add_argument("--cmd", default="",
                    help="bgmCmd to resolve (e.g. BgmCmd_Track3)")
    ap.add_argument("--first", type=int, default=12,
                    help="events to print per track")
    ap.add_argument("--wav", default="",
                    help="write the one-cycle pre-render to this .wav")
    args = ap.parse_args(argv)

    bank = KdtBank(args.kdt)
    s = bank.summary()
    print("=== %s ===" % args.kdt)
    print("magic=%s size_4=%d division=%d tracks=%d data_start=%d "
          "sum(tr_size)=%d file=%d B"
          % (s["magic"], s["size_4"], s["division"], s["tracks"],
             s["dataStart"], sum(bank.tr_sizes), s["fileSize"]))
    print("events=%d noteOns=%d noteOffs=%d | default tick %.2f Hz "
          "(tempo2=%d, smf_main.c:131-157 x10/vsync)"
          % (s["events"], s["noteOns"], s["noteOffs"], s["defaultTickHz"],
             DEFAULT_TEMPO2))
    if s["tempoChanges"]:
        for tick, t2 in s["tempoChanges"]:
            print("  tempo change @ tick %d -> tempo2=%d (%.2f Hz ticks)"
                  % (tick, t2, tick_hz(t2)))
    else:
        print("  no tempo events (default tempo2=104 -> 243.75 Hz)")
    if s["loop"]:
        print("loop: start tick %d, end tick %d (%.3f s) -> %s"
              % (s["loop"]["startTick"], s["loop"]["endTick"],
                 bank.tick_time(s["loop"]["endTick"]), s["loop"]["count"]))
    else:
        print("loop: none (plays once)")

    per = s["perTrack"]
    for tr in sorted(per):
        st = per[tr]
        print("  track %2d: %4d events (%d note on/off)" %
              (tr, st["events"], st["notes"]))

    # first events
    print("--- first %d events ---" % args.first)
    shown = {}
    for ev in bank.events:
        tr = ev["track"]
        if shown.get(tr, 0) >= args.first:
            continue
        shown[tr] = shown.get(tr, 0) + 1
        t = bank.tick_time(ev["tick"])
        desc = {"noteOn": "NOTE-ON note=%(note)d vel=%(vel)d ch=%(channel)d "
                          "prog=%(prog)d",
                "noteOff": "NOTE-OFF note=%(note)d",
                "keyOff": "KEY-OFF note=%(note)s (track status)",
                "midiChannel": "MIDI CH <- %(channel)d",
                "tempo": "TEMPO 0x%(value)02X -> tempo2=%(tempo2)d "
                         "(%(tickHz).2f Hz ticks)",
                "pitchBend": "PITCH BEND <- 0x%(value)02X",
                "programChange": "PROGRAM <- %(prog)d (ch %(channel)d)",
                "controlChange": "CTRL 0x%(ctrl)02X <- 0x%(value)02X",
                "endOfTrack": "END-OF-TRACK"}[ev["type"]] % ev
        if ev["type"] == "controlChange" and ev.get("loopMarker"):
            desc += "  << KDT LOOP %s MARKER" % ev["loopMarker"].upper()
        if ev.get("chain"):
            desc += " [chain]"
        print("  [tr%2d t=%6d %8.3fs] %s" % (tr, ev["tick"], t, desc))

    # resolution
    if args.cmd:
        info = room_bgm_info(None, args.cmd)
        print("--- resolve %s ---" % args.cmd)
        print("  bgmIdx=%s task=%s kdt=%s (row %s) vab=%s (row %s)"
              % (info["bgmIdx"], info["task"], info["kdt"], info.get("kdtRow"),
                 info["vab"], info.get("vabRow")))
        print("  channelSetIdx=%s layerChannels=%s"
              % (info.get("channelSetIdx"), info.get("layerChannels")))

    # optional VAB join + render
    if args.vab_dir:
        import os
        vmap = {}
        for fn in os.listdir(args.vab_dir):
            if fn.upper().endswith(".VAB"):
                vmap[fn[:-4].upper() + ".VAB"] = os.path.join(args.vab_dir, fn)
        r = KdtRenderer(args.kdt, vmap, args.cmd or None)
        print("--- paired VAB %s ---" % r.vab_name)
        if r.vab is None:
            print("  not found under %s (voices unresolved)" % args.vab_dir)
        else:
            print("  ps=%d ts=%d vs=%d mvol=%d body_off=0x%X fsize=%d"
                  % (r.vab.ps, r.vab.ts, r.vab.vs, r.vab.mvol,
                     r.vab.body_off, r.vab.fsize))
            evs = r.render_events()
            vags = {}
            for e in evs:
                for v in e.get("voices", []):
                    vags.setdefault(v["vag"], 0)
                    vags[v["vag"]] += 1
            print("  distinct VAGs triggered: %s" % sorted(vags.items()))
        if args.wav:
            w = r.render_wav()
            if w is None:
                print("  render_wav: None (no VAB or no resolvable notes)")
            else:
                open(args.wav, "wb").write(w)
                print("  render_wav: %d B WAV -> %s" % (len(w), args.wav))
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
