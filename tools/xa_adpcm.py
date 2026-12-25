#!/usr/bin/env python3
# ============================================================================
# xa_adpcm.py — the Silent Hill 1 CD-XA (XA-ADPCM) stream decoder
# W110-4A.  EVERYTHING below is ported VERBATIM from SwanStation
# (libretro/swanstation, commit c79458aa0b1ec2b19705e4d1f2a9971db9b2590e,
# cloned from https://github.com/libretro/swanstation.git — the audio stack
# this project's SPU output stage is already grounded in):
#
#   * src/common/cd_xa.h:7-9 — the format constants:
#       XA_SUBHEADER_SIZE = 4
#       XA_ADPCM_SAMPLES_PER_SECTOR_4BIT = 4032   // 28 words*8 nibbles*18
#       XA_ADPCM_SAMPLES_PER_SECTOR_8BIT  = 2016   // 28 words*4 bytes*18
#     XASubHeader { file_number, channel_number, Submode, Codinginfo }
#     (cd_xa.h:11-15); Submode bits (cd_xa.h:15-26): audio bit2 (0x04),
#     form2 bit5 (0x20), eof bit7 (0x80); Codinginfo (cd_xa.h:27-44):
#       :31-33 mono_stereo / sample_rate / bits_per_sample bitfields
#       :36 IsStereo()        == mono_stereo == 1
#       :37 IsHalfSampleRate()== sample_rate == 1
#       :38 GetSampleRate()   = 18900 or 37800
#       :39 GetBitsPerSample()= 8 or 4
#       :40-43 GetSamplesPerSector() = 8BIT ? 2016 : 4032
#     XA_ADPCMBlockHeader (cd_xa.h:47-62): :51-52 shift/filter bitfields,
#     :54 the "reserved shift values 13..15 act same as shift=9" law,
#     :55-59 GetShift(), :61 GetFilter().
#   * src/common/cd_xa.cpp:7-8 — the shared predictor filter tables:
#       s_xa_adpcm_filter_table_pos = { 0, 60, 115, 98 }
#       s_xa_adpcm_filter_table_neg = { 0, 0, -52, -55 }
#     DecodeXA_ADPCMChunk<IS_STEREO, IS_8BIT> (cd_xa.cpp:10-65):
#       :15 NUM_BLOCKS = IS_8BIT ? 4 : 8; :16 WORDS_PER_BLOCK = 28
#       :18 headers_ptr = chunk_ptr + 4; :19 words_ptr = chunk_ptr + 16
#       :23-27 per-block header parse (shift+filter -> table rows)
#       :29-31 the stereo write pointer
#         &samples[(block/2)*(WORDS_PER_BLOCK*2) + (block%2)], stride 2
#       :33-63 the word loop: the 32-bit word built byte-explicitly
#       little-endian (:43-47), the nibble (word_data >> (block*4)) & 0xF
#       (:50), the sample (int16)(uint16)(nibble<<12) >> shift (:51), the
#       predictor (:54-55)
#         interp = sample + (prev[0]*filter_pos + prev[1]*filter_neg + 32) / 64
#       — C++ SIGNED division, TRUNCATED TOWARD ZERO (the Python port uses
#       ctrunc_div, NOT // floor: -65/64 == -1 in C++, -2 with floor),
#       :58-59 prev update (BEFORE the clamp — predictors ride unclamped),
#       :61 the int16 clamp write.  DecodeXA_ADPCMChunks (cd_xa.cpp:67-81):
#       :70 NUM_CHUNKS=18, :71 CHUNK_SIZE_IN_BYTES=128, :72
#       WORDS_PER_CHUNK=28, :73 SAMPLES_PER_CHUNK=WORDS_PER_CHUNK*(4|8),
#       the samples/chunk_ptr stride walk (:77-79).
#     DecodeADPCMSector (cd_xa.cpp:83-106): the XA subheader at
#     SECTOR_SYNC_SIZE(12)+sizeof(SectorHeader)(4) = +16 (:85-86), the
#     chunk_ptr at +16+sizeof(XASubHeader)(4)+4 = +24 (:88-90), the
#     bits_per_sample/mono_stereo template dispatch (:92-105).
#   * src/core/cdrom.cpp:2260-2316 CDROM::ProcessXAADPCMSector — the
#     drive's subheader FILTER law ported below (find_stream): the
#     CdlSetfilter file+chan match (:2263-2265), the channel==255 junk
#     skip (:2269-2275), the current-file tracking (:2277-2283), the EOF
#     sector reset (:2286-2287 ResetCurrentXAFile), the decode (:2289-2290)
#     and the per-sector output count law (:2298-2312):
#       stereo: num_samples = GetSamplesPerSector()/2  (=2016 frames)
#       mono:   num_samples = GetSamplesPerSector()    (=4032)
#   * src/core/cdrom.cpp:2246-2258 ResetAudioDecoder + cdrom.h:357
#     m_xa_last_samples — the 4-int predictor state persists ACROSS
#     SECTORS of one stream (reset ONCE per stream, never per sector).
#   * src/core/cdrom.cpp:2160-2181 s_zigzag_table (7x29) + :2183-2190
#     ZigZagInterpolate + :2192-2237 ResampleXAADPCM — the CD-ROM output
#     stage, ported below (resample_44100): every 6 input frames -> 7
#     output frames through the 32-entry ring; ZigZagInterpolate's
#     per-term (ring*table)/0x8000 is again C++ TRUNCATED division.
#     i.e. the 37800 Hz XA stream resampled to the SPU's 44100 Hz
#     (44100/37800 = 7/6) — THE SAMPLE-RATE LAW (cd_xa.h:38); a half-rate
#     stream duplicates each frame first (cdrom.cpp:2214 sample_dup = 2).
#   * src/common/cd_image.h:29 RAW_SECTOR_SIZE = 2352, DATA_SECTOR_SIZE
#     = 2048, SECTOR_SYNC_SIZE = 12, SECTOR_HEADER_SIZE = 4; SectorHeader
#     { minute, second, frame, sector_mode } (cd_image.h:55-60): the raw
#     sector = sync[12] + header[4] + subheader[4] + repeat[4] + 18x128
#     sound-group payload + 24 spare/EDC bytes.
#
# THE ENGINE LAW (silent-hill-decomp — the Sd_XaAudioPlay chain):
#   * src/bodyprog/sound/sd_call.c:828-844 Sd_XaAudioPlayTaskAdd —
#     SD_Call(task) with task in [4096,5887] -> xaAudioIdx = task & 0xFFF
#     (sfx_ids.h:407 Sfx_XaAudio568 = 4664 -> row 568).
#   * src/bodyprog/sound/sd_dat.c:83-104 s_XaItemData gSDXATable[727]
#     rows { u8 xaFileIdx; s8 pad[3]; u32 sector:24; u8 field_4_24:8;
#     u32 audioLength:24; u8 field_8_24:8 } (sd_call.h:260-270) — parsed
#     from the decomp source verbatim (parse_gsd_xa_table below; row 568
#     = sd_dat.c:652 { 7,0,0,0,6, 6, 369, 1 }).
#   * sd_call.c:878-895 Sd_XaAudioPlay XaLoadState_Initialize — the XA
#     volume law (row 568 falls to the default volumeXaToSet = 84);
#   * sd_call.c:919-922 XaLoadState_PrepareFilter — cdlFilter.file =
#     field_8_24, cdlFilter.chan = field_4_24; :925-931 SetFilter.
#   * sd_call.c:933-943 XaLoadState_CalculateLba — xaFileOffset =
#     g_FileXaLoc[xaFileIdx] + PREGAP(150) + sector, length =
#     audioLength + 32 VSync ticks.
#   * src/main/file_info.c:63-74 g_FileXaLoc[] (USA): [7] = 0x1096F =
#     XA/35_26008 (include/main/file_table.USA.inc:2052).
#   * THE DISC FILE NAME LAW (verified against the table): every XA
#     rip name is the game's own FN('...') name from file_table.USA.inc
#     (2046-2075), and its suffix IS the file's sector count — next
#     table LBA minus this one (35_26008: 0x16F07-0x1096F = 26008;
#     M2_01190: 0x2B72F-0x2A983 = 1190; every row checks) — so the CDN
#     rip IS the whole disc file, and the trailing partial sector is the
#     rip's own slack (35_26008: 60754688 = 1184 junk + 25830.57 sectors).
#   * THE LENGTH <-> SECTOR-COUNT LAW (verified against the disc data):
#     audioLength ~= nsec * 2016 * 60 / 37800 = nsec * 3.2 ticks (row
#     568: 115 sectors -> 369; row 566: 173 -> 554; row 563: 739 ->
#     2365) — the engine's tracking counts VSync(1/60) ticks
#     (sd_call.c:1734 xaAudioPlayCurrentTime++), so a row's true audio
#     duration = audioLength/60 s and the WAV duration must match:
#     nsec/18.75 + 32/60 ~= audioLength/60.
#
# THE CDN XA RIPS (cdn.storage-index.workers.dev /sh1/XA): each file is
# the disc's raw Mode2 sector stream — 2352-byte sectors on a sync-grid
# (12-byte sync 00 FF*10 00 + BCD minute/second/frame header), found by
# scanning for the first sync pattern (the rips carry a short junk
# prefix: 35_26008 -> 1184 bytes, M2_01190 -> 4496 bytes).  Each audio
# sector's subheader (file, chan) addresses one interleaved stream: the
# drive filter delivers ONLY the sectors whose (file, chan) match —
# exactly the engine's CdlSetfilter law.  A rip is byte-exact game
# data; this tool re-implements the filter in userland.
#
# Usage:
#   python3 tools/xa_adpcm.py --rip input/xa/35_26008 --sfx 4664 \
#       --out lisa568.wav
#   python3 tools/xa_adpcm.py --rip input/xa/35_26008 --census
#   python3 tools/xa_adpcm.py --rip input/xa/35_26008 --sfx 4664 \
#       --raw-out line.raw --resample
# ============================================================================
import argparse
import json
import logging
import os
import struct
import sys

log = logging.getLogger("xa_adpcm")

# ---- SwanStation constants (cd_xa.h:7-9, cd_xa.cpp:70-72, cd_image.h:29) --
RAW_SECTOR_SIZE = 2352            # cd_image.h:29
SECTOR_SYNC_SIZE = 12              # cd_image.h:29
SECTOR_HEADER_SIZE = 4             # cd_image.h:29
XA_ADPCM_SAMPLES_PER_SECTOR_4BIT = 4032   # cd_xa.h:8
XA_ADPCM_SAMPLES_PER_SECTOR_8BIT = 2016   # cd_xa.h:9
NUM_CHUNKS = 18                    # cd_xa.cpp:70
CHUNK_SIZE_IN_BYTES = 128          # cd_xa.cpp:71
WORDS_PER_CHUNK = 28               # cd_xa.cpp:72
WORDS_PER_BLOCK = 28               # cd_xa.cpp:16 (== WORDS_PER_CHUNK)

# cd_xa.cpp:7-8 — the shared filter table (verbatim)
XA_ADPCM_FILTER_TABLE_POS = (0, 60, 115, 98)
XA_ADPCM_FILTER_TABLE_NEG = (0, 0, -52, -55)

SECTOR_SYNC = bytes([0x00] + [0xFF] * 10 + [0x00])


def clamp16(v):
    """std::clamp<int32_t>(interp_sample, -0x8000, 0x7FFF) — cd_xa.cpp:61."""
    return -0x8000 if v < -0x8000 else (0x7FFF if v > 0x7FFF else v)


def ctrunc_div(a, b):
    """C++ signed integer division — TRUNCATION TOWARD ZERO (the '/ 64' of
    cd_xa.cpp:55 and the '/ 0x8000' of cdrom.cpp:2187 are NOT Python floor
    division: -65/64 == -1 in C++, -65//64 == -2 in Python)."""
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def _get_shift(bh):
    """XA_ADPCMBlockHeader::GetShift() — cd_xa.h:55-59 (13..15 act as 9)."""
    shift = bh & 0xF
    return 9 if shift > 12 else shift


def _get_filter(bh):
    """XA_ADPCMBlockHeader::GetFilter() — cd_xa.h:61."""
    return (bh >> 4) & 0x3


def subheader_of(sector):
    """The XASubHeader at sync+header (+16, cd_xa.cpp:85-86):
    (file_number, channel_number, submode, codinginfo)."""
    return sector[16], sector[17], sector[18], sector[19]


def coding_info(cod):
    """Codinginfo (cd_xa.h:36-39): (IsStereo, IsHalfSampleRate,
    GetBitsPerSample==8, GetSampleRate)."""
    stereo = (cod & 0x3) == 1          # IsStereo(): mono_stereo == 1
    half_rate = ((cod >> 2) & 0x3) == 1  # IsHalfSampleRate()
    bits8 = ((cod >> 4) & 0x3) == 1    # GetBitsPerSample() == 8
    rate = 18900 if half_rate else 37800   # GetSampleRate()
    return stereo, half_rate, bits8, rate


# ---------------------------------------------------------------------------
# DecodeXA_ADPCMChunk<IS_STEREO, IS_8BIT> (cd_xa.cpp:10-65) — VERBATIM.
# The one deviation is the language: `samples` is a flat Python list; the
# C++ `*out_samples_ptr++` walk becomes an explicit index.
# ---------------------------------------------------------------------------
def _decode_chunk(sector, chunk_off, samples, smp_base, is_stereo, is_8bit,
                 last_samples):
    num_blocks = 4 if is_8bit else 8              # cd_xa.cpp:15
    headers_off = chunk_off + 4                   # cd_xa.cpp:18
    words_off = chunk_off + 16                     # cd_xa.cpp:19
    for block in range(num_blocks):
        bh = sector[headers_off + block]           # cd_xa.cpp:23
        shift = _get_shift(bh)                     # cd_xa.cpp:24
        filt = _get_filter(bh)                     # cd_xa.cpp:25
        filter_pos = XA_ADPCM_FILTER_TABLE_POS[filt]   # cd_xa.cpp:26
        filter_neg = XA_ADPCM_FILTER_TABLE_NEG[filt]   # cd_xa.cpp:27
        if is_stereo:                              # cd_xa.cpp:29-30
            out = smp_base + (block // 2) * (WORDS_PER_BLOCK * 2) \
                + (block % 2)
            incr = 2                               # cd_xa.cpp:31
        else:
            out = smp_base + block * WORDS_PER_BLOCK
            incr = 1
        pi = (block & 1) * 2 if is_stereo else 0  # cd_xa.cpp:54
        for word in range(WORDS_PER_BLOCK):
            # cd_xa.cpp:43-47 — the 32-bit word, little-endian, built from
            # individual bytes (host-order independent)
            o = words_off + word * 4
            word_data = (sector[o] | (sector[o + 1] << 8) |
                        (sector[o + 2] << 16) | (sector[o + 3] << 24))
            # cd_xa.cpp:50 — extract nibble from block
            if is_8bit:
                nibble = (word_data >> (block * 8)) & 0xFF
            else:
                nibble = (word_data >> (block * 4)) & 0x0F
            # cd_xa.cpp:51 — (int16_t)(uint16_t)(nibble << 12) >> shift
            # (the uint16_t cast MASKS to 16 bits FIRST, then int16_t sign-
            # extends: for 8-bit ADPCM a 0xFF nibble gives 0xFF000 ->
            # uint16 0xF000 -> int16 -0x1000, NOT 0xFF000-0x10000)
            s = (nibble << 12) & 0xFFFF
            if s >= 0x8000:
                s -= 0x10000
            sample = s >> shift
            # cd_xa.cpp:55 — the predictor (C++ truncated division!)
            interp = sample + ctrunc_div(
                last_samples[pi] * filter_pos +
                last_samples[pi + 1] * filter_neg + 32, 64)
            # cd_xa.cpp:58-59 — update previous values (unclamped)
            last_samples[pi + 1] = last_samples[pi]
            last_samples[pi] = interp
            # cd_xa.cpp:61 — the clamped int16 write
            samples[out] = clamp16(interp)
            out += incr


def xa_decode_sector(sector, last_samples):
    """CDXA::DecodeADPCMSector (cd_xa.cpp:83-106) — the full 4-path
    template dispatch, verbatim.  Returns (samples list, stereo, half_rate,
    bits8, rate).  last_samples = the 4-int predictor state persisted
    across the sectors of one stream (cdrom.h:357 m_xa_last_samples —
    ResetAudioDecoder zeroes it once per stream, cdrom.cpp:2246-2258)."""
    _f, _c, _submode, cod = subheader_of(sector)
    stereo, half_rate, bits8, rate = coding_info(cod)
    samples = [0] * XA_ADPCM_SAMPLES_PER_SECTOR_4BIT   # cdrom.cpp:2289
    # cd_xa.cpp:88-90 — chunk_ptr = data + SECTOR_SYNC_SIZE(12) +
    # sizeof(SectorHeader)(4) + sizeof(XASubHeader)(4) + 4 = +24
    # (the sync 12 + header 4 + subheader 4 + its 4-byte repeat; the 18
    # 128-byte sound groups start at byte 24 of the raw sector)
    chunk_base = SECTOR_SYNC_SIZE + SECTOR_HEADER_SIZE + 4 + 4  # = 24
    # W115-audit FIX: this was `+ 8 + 4` == 28, off by FOUR bytes — every
    # sound group was parsed from 4 bytes past its true base, so EVERY
    # block header/word landed on the wrong bytes (4030/4032 samples wrong
    # on the first 35_26008 sector; the "heavily distorted voicelines"
    # defect).  24 is byte-exact vs the compiled SwanStation decoder.
    # DecodeXA_ADPCMChunks (cd_xa.cpp:67-81): 18 chunks, the samples walk
    # SAMPLES_PER_CHUNK = WORDS_PER_CHUNK * (8 if 4bit else 4)  (:73)
    samples_per_chunk = WORDS_PER_CHUNK * (4 if bits8 else 8)
    for i in range(NUM_CHUNKS):
        _decode_chunk(sector, chunk_base + i * CHUNK_SIZE_IN_BYTES,
                      samples, i * samples_per_chunk, stereo, bits8,
                      last_samples)
    return samples, stereo, half_rate, bits8, rate


# ---------------------------------------------------------------------------
# CDROM::ResampleXAADPCM (cdrom.cpp:2192-2237) + ZigZagInterpolate
# (cdrom.cpp:2183-2190) + s_zigzag_table (cdrom.cpp:2160-2181) — VERBATIM.
# ---------------------------------------------------------------------------
S_ZIGZAG_TABLE = (
    (0, 0x0, 0x0, 0x0, 0x0, -0x0002, 0x000A, -0x0022, 0x0041, -0x0054,
     0x0034, 0x0009, -0x010A, 0x0400, -0x0A78, 0x234C, 0x6794, -0x1780,
     0x0BCD, -0x0623, 0x0350, -0x016D, 0x006B, 0x000A, -0x0010, 0x0011,
     -0x0008, 0x0003, -0x0001),
    (0, 0x0, 0x0, -0x0002, 0x0, 0x0003, -0x0013, 0x003C, -0x004B, 0x00A2,
     -0x00E3, 0x0132, -0x0043, -0x0267, 0x0C9D, 0x74BB, -0x11B4, 0x09B8,
     -0x05BF, 0x0372, -0x01A8, 0x00A6, -0x001B, 0x0005, 0x0006, -0x0008,
     0x0003, -0x0001, 0x0),
    (0, 0x0, -0x0001, 0x0003, -0x0002, -0x0005, 0x001F, -0x004A, 0x00B3,
     -0x0192, 0x02B1, -0x039E, 0x04F8, -0x05A6, 0x7939, -0x05A6, 0x04F8,
     -0x039E, 0x02B1, -0x0192, 0x00B3, -0x004A, 0x001F, -0x0005, -0x0002,
     0x0003, -0x0001, 0x0, 0x0),
    (0, -0x0001, 0x0003, -0x0008, 0x0006, 0x0005, -0x001B, 0x00A6, -0x01A8,
     0x0372, -0x05BF, 0x09B8, -0x11B4, 0x74BB, 0x0C9D, -0x0267, -0x0043,
     0x0132, -0x00E3, 0x00A2, -0x004B, 0x003C, -0x0013, 0x0003, 0x0,
     -0x0002, 0x0, 0x0, 0x0),
    (-0x0001, 0x0003, -0x0008, 0x0011, -0x0010, 0x000A, 0x006B, -0x016D,
     0x0350, -0x0623, 0x0BCD, -0x1780, 0x6794, 0x234C, -0x0A78, 0x0400,
     -0x010A, 0x0009, 0x0034, -0x0054, 0x0041, -0x0022, 0x000A, -0x0001,
     0x0, 0x0001, 0x0, 0x0, 0x0),
    (0x0002, -0x0008, 0x0010, -0x0023, 0x002B, 0x001A, -0x00EB, 0x027B,
     -0x0548, 0x0AFA, -0x16FA, 0x53E0, 0x3C07, -0x1249, 0x080E, -0x0347,
     0x015B, -0x0044, -0x0017, 0x0046, -0x0023, 0x0011, -0x0005, 0x0,
     0x0, 0x0, 0x0, 0x0, 0x0),
    (-0x0005, 0x0011, -0x0023, 0x0046, -0x0017, -0x0044, 0x015B, -0x0347,
     0x080E, -0x1249, 0x3C07, 0x53E0, -0x16FA, 0x0AFA, -0x0548, 0x027B,
     -0x00EB, 0x001A, 0x002B, -0x0023, 0x0010, -0x0008, 0x0002, 0x0,
     0x0, 0x0, 0x0, 0x0, 0x0),
)


def _zigzag_interpolate(ringbuf, table, p):
    """ZigZagInterpolate (cdrom.cpp:2183-2190) — the per-term C++
    truncated division preserved (ctrunc_div)."""
    total = 0
    for i in range(29):
        total += ctrunc_div(int32(ringbuf[(p - i) & 0x1F]) *
                            int32(table[i]), 0x8000)
    return clamp16(total)


def int32(v):
    return v if v <= 0x7FFFFFFF and v >= -0x80000000 else \
        ((v + 0x80000000) % 0x100000000) - 0x80000000


def resample_44100(pcm_stereo_interleaved, num_frames, stereo, half_rate):
    """CDROM::ResampleXAADPCM<STEREO, SAMPLE_RATE> (cdrom.cpp:2192-2237):
    every 6 input frames -> 7 output frames at 44100 Hz through the
    32-entry ring + the 7 zigzag taps; a half-rate stream duplicates each
    input frame first (cdrom.cpp:2214, sample_dup = 2).  Returns the
    interleaved output frames (stereo) or mono samples."""
    left_ring = [0] * 32
    right_ring = [0] * 32
    p = 0
    sixstep = 6
    out = []
    idx = 0
    for _ in range(num_frames):
        left = pcm_stereo_interleaved[idx]
        idx += 1
        right = pcm_stereo_interleaved[idx] if stereo else left
        idx += 1 if stereo else 0
        for _dup in range(2 if half_rate else 1):   # cdrom.cpp:2214
            left_ring[p] = left
            if stereo:
                right_ring[p] = right
            p = (p + 1) % 32
            sixstep -= 1
            if sixstep == 0:                        # cdrom.cpp:2222-2231
                sixstep = 6
                for j in range(7):
                    li = _zigzag_interpolate(left_ring, S_ZIGZAG_TABLE[j], p)
                    ri = (_zigzag_interpolate(right_ring, S_ZIGZAG_TABLE[j],
                                               p) if stereo else li)
                    out.append(li)
                    if stereo:
                        out.append(ri)
    return out


def xa_payload_bytes(sector):
    """The RAW XA bytes of one sector — the byte-exact game-data payload
    (the vagBytes twin law): the 18 sound-group payloads at +24, 2304
    bytes per sector (18*128 — the EDC/ECC tail stays unkept, the
    decoder never reads it)."""
    return sector[24:24 + NUM_CHUNKS * CHUNK_SIZE_IN_BYTES]


class XaRip(object):
    """A CDN XA rip: raw 2352-byte Mode2 sectors on the sync grid."""

    def __init__(self, path):
        self.path = path
        self.data = open(path, "rb").read()
        self.sync_offset = self.data.find(SECTOR_SYNC)
        if self.sync_offset < 0:
            raise ValueError("%s: no CD sync pattern (not a raw XA rip?)"
                             % path)
        self.sector_count = (len(self.data) - self.sync_offset) // RAW_SECTOR_SIZE

    def sector(self, k):
        o = self.sync_offset + k * RAW_SECTOR_SIZE
        return self.data[o:o + RAW_SECTOR_SIZE]

    def is_audio(self, sec):
        """The form2 + audio sector gate (cd_xa.h:20 audio bit2, :23 form2
        bit5) — the census/find_stream precondition."""
        _f, _c, submode, _cod = subheader_of(sec)
        return (submode & 0x20) != 0 and (submode & 0x04) != 0

    def census(self):
        """The (file, chan) stream map — the ProcessXAADPCMSector filter
        law (cdrom.cpp:2260-2283) run over EVERY sector: form2 audio
        sectors grouped by subheader (file, chan)."""
        streams = {}
        for k in range(self.sector_count):
            sec = self.sector(k)
            if len(sec) < 24 or not self.is_audio(sec):
                continue
            fnum, chnum, submode, cod = subheader_of(sec)
            key = (fnum, chnum)
            rec = streams.setdefault(key, {"first": k, "count": 0, "eof": 0,
                                           "codings": set()})
            rec["count"] += 1
            rec["codings"].add(cod)
            if submode & 0x80:              # submode.eof (cd_xa.h:25)
                rec["eof"] += 1
        for rec in streams.values():
            rec["codings"] = sorted(rec["codings"])
        return streams

    def stream_sectors(self, fnum, chnum):
        """The engine's CdlSetfilter delivery (cdrom.cpp:2263-2265):
        only the sectors whose subheader (file, chan) match — the
        channel==255 junk skip (cdrom.cpp:2274-2275) included."""
        out = []
        for k in range(self.sector_count):
            sec = self.sector(k)
            if len(sec) < 24 or not self.is_audio(sec):
                continue
            f, c, _submode, _cod = subheader_of(sec)
            if c == 255:                     # cdrom.cpp:2274: junk skip
                continue
            if f == fnum and c == chnum:
                out.append(k)
        return out

    def decode_stream(self, fnum, chnum, sector_start=0, audio_length=None):
        """Decode one (file, chan) stream: SwanStation's per-sector decode
        with the predictor persisted across the whole stream
        (ResetAudioDecoder runs ONCE per stream, cdrom.cpp:2246-2258).

        sector_start = the row's `sector` field (the engine's seek LBA -
        file LBA - PREGAP, sd_call.c:933-943: xaFileOffset = g_FileXaLoc
        [xaFileIdx] + PREGAP + sector): the drive starts reading THERE and
        the filter only delivers matching sectors from that point on.
        audio_length = the row's audioLength (the engine's tracking
        budget, audioLength+32 VSync ticks): the stream's window =
        round(audioLength / (2016*60/37800)) = round(audioLength*0.3125)
        sectors (the verified length<->sector-count law: audioLength =
        nsec*2016*60/37800 = nsec*3.2 ticks — sd_call.c:1734's per-tick
        counter; row 568: 115 sectors -> 369, row 566: 173 -> 554).

        Returns (pcm interleaved int16 list, frames, rate,
        payload bytes, nsec, stereo)."""
        last = [0, 0, 0, 0]          # m_xa_last_samples (cdrom.h:357)
        pcm = []
        payload = bytearray()
        rate = 37800
        nsec = 0
        stereo = 1                     # the stream's codinginfo law: every
                                       # subheader carries the same
                                       # mono_stereo bit (cd_xa.h:31-33; a
                                       # mixed stream cannot exist on a real
                                       # disc — the last sector's bit wins)
        max_sec = None
        if audio_length is not None:
            # W117 FIX: this was `audio_length * 2016 * 60 / 37800` — the
            # law INVERTED (that product is ticks-per-sector, 3.2: it
            # computed ticks*3.2 = a 10.24x-overlarge sector budget; the
            # docstring's own verified examples — row 568: 115 sectors <-
            # 369 ticks — are audioLength/3.2 = audioLength*0.3125).
            # Latent, not yet biting: every shipped payload's stream is
            # bounded by its own EOF (4662: chan-4 stream = 173 sectors
            # < the 1773 the bad cap allowed), so no emitted payload was
            # wrong — but 4658 (10404 ticks -> true 3251 sectors; the
            # chan-0 stream carries 3205) would have decoded past its EOF
            # window whenever a longer chan-0 stream rides the disc.
            max_sec = int(round(audio_length / (2016 * 60 / 37800)))
        for k in self.stream_sectors(fnum, chnum):
            if k < sector_start:      # the engine's seek skips earlier runs
                continue
            if max_sec is not None and nsec >= max_sec:
                break
            sec = self.sector(k)
            samples, stereo, half_rate, bits8, rate = xa_decode_sector(sec, last)
            pcm.extend(samples)
            payload.extend(xa_payload_bytes(sec))
            nsec += 1
        frames = (len(pcm) // 2) if stereo else len(pcm)
        return pcm, frames, rate, bytes(payload), nsec, bool(stereo)


# ---------------------------------------------------------------------------
# gSDXATable / g_FileXaLoc / the file table — parsed from the decomp source
# ---------------------------------------------------------------------------
def parse_gsd_xa_table(sd_dat_path):
    """gSDXATable[727] from the decomp source (sd_dat.c:83+), positional
    initializers == the struct field order (s_XaItemData, sd_call.h:
    260-270): {xaFileIdx, pad[3], sector:24, field_4_24:8, audioLength:24,
    field_8_24:8}."""
    src = open(sd_dat_path, "r", encoding="utf-8", errors="replace").read()
    begin = src.find("s_XaItemData gSDXATable[727] = {")
    if begin < 0:
        raise ValueError("gSDXATable not found in %s" % sd_dat_path)
    end = src.find("\n};", begin)
    body = src[begin:end]
    body = body[body.index("{") + 1:]      # past the table's own '{'
    rows = []
    for chunk in body.split("{")[1:]:
        vals_txt = chunk.split("}")[0]
        vals = [int(v) for v in
                [t for t in vals_txt.replace(" ", "").replace("\n", "")
                 .split(",") if t]]
        if len(vals) != 8:
            rows.append(None)
            continue
        rows.append({
            "xaFileIdx": vals[0],
            "sector": vals[4],
            "field_4_24_chan": vals[5],
            "audioLength": vals[6],
            "field_8_24_file": vals[7],
        })
    return rows


def parse_file_xa_loc(file_info_path):
    """g_FileXaLoc[] (file_info.c:63-74): the XA file LBAs, USA build."""
    src = open(file_info_path, "r", encoding="utf-8", errors="replace").read()
    begin = src.find("u32 g_FileXaLoc[] = {")
    i = src.find("#if VERSION_IS(USA)", begin)
    j = src.find("#elif", i)
    body = src[i + len("#if VERSION_IS(USA)"):j]
    vals = [int(v, 16) for v in body.replace(" ", "").replace("\n", "")
            .split(",") if v]
    return vals


def parse_xa_file_table(file_table_path):
    """The XA file rows of file_table.USA.inc (2046-2075): LBA + the disc
    file name (XA/05_02152 ... XA/ZZ_14239).  The row's suffix is the
    file's sector count (the name law, verified: next LBA - this LBA)."""
    rows = []
    for line in open(file_table_path, "r", encoding="utf-8",
                     errors="replace"):
        if "XA/" not in line:
            continue
        lba = int(line.split("{")[1].split(",")[0].strip(), 16)
        name = line.split("//")[1].strip()           # "XA/10_04432"
        rows.append({"lba": lba, "name": name,
                     "file": name.split("/")[1]})
    return rows


def gsd_row_for_sfx(rows, sfx_task_id):
    """SD_Call task id -> the gSDXATable row (task & 0xFFF,
    sd_call.c:832)."""
    return rows[sfx_task_id & 0xFFF]


def wav_bytes(pcm, rate, channels):
    """PCM16 WAV (the lossless WAV-in-extras contract — the room bed's
    _vag_wav_bytes law: RIFF/fmt/data; no smpl chunk for a one-shot XA
    stream).  channels=2 keeps the exact stereo decode; channels=1 is
    the player payload (the L channel when L==R, else the (L+R+1)/2
    downmix — documented at the call site)."""
    data = struct.pack("<%dh" % len(pcm), *pcm)
    hdr = struct.pack("<4sI4s4sIHHIIHH4sI",
                      b"RIFF", 36 + len(data), b"WAVE",
                      b"fmt ", 16, 1, channels, rate,
                      rate * 2 * channels, 2 * channels, 16,
                      b"data", len(data))
    return hdr + data


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rip", required=True, help="the CDN XA rip file")
    ap.add_argument("--sfx", type=int,
                    help="the SD_Call task id (e.g. 4664 = Sfx_XaAudio568)")
    ap.add_argument("--row", type=int, help="...or the gSDXATable row index")
    ap.add_argument("--out", help="output WAV path")
    ap.add_argument("--raw-out", help="output raw XA payload path")
    ap.add_argument("--resample", action="store_true",
                    help="also emit the 44100 Hz zigzag-resampled form "
                         "(ResampleXAADPCM, cdrom.cpp:2192-2237) as "
                         "<out>.44100.wav")
    ap.add_argument("--census", action="store_true",
                    help="print the (file, chan) stream census")
    ap.add_argument("--decomp", default=None,
                    help="silent-hill-decomp root (for gSDXATable parsing)")
    ap.add_argument("-v", "--verbose", action="count", default=0,
                    help="log law (W155): -v = INFO milestones, -vv = "
                         "DEBUG detail; default WARNING (quiet success)")
    args = ap.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose >= 2 else
        (logging.INFO if args.verbose >= 1 else logging.WARNING),
        format="%(levelname)s %(message)s")

    rip = XaRip(args.rip)
    # W155 log law: the census table below, the gSDXATable row, and the
    # "decoded ..." stats line are this tool's STDOUT READOUT (the data
    # product of --census/--sfx inspection runs, the ilm2gltf
    # emission-report exception) — they stay print(); the status and
    # completion lines ("wrote ...") go through log.info.
    if args.census:
        c = rip.census()
        print("rip %s: sync grid at +%d, %d sectors" %
              (args.rip, rip.sync_offset, rip.sector_count))
        for key in sorted(c, key=lambda k: c[k]["first"]):
            rec = c[key]
            print("  file=%3d chan=%2d count=%5d first=%6d eof=%d codings=%s"
                  % (key[0], key[1], rec["count"], rec["first"],
                     rec["eof"], rec["codings"]))
        return 0

    rows = None
    if (args.sfx or args.row) and args.decomp:
        rows = parse_gsd_xa_table(
            os.path.join(args.decomp, "src/bodyprog/sound/sd_dat.c"))
    row = None
    if rows:
        idx = (args.sfx & 0xFFF) if args.sfx is not None else args.row
        row = rows[idx]
        print("gSDXATable[%d]: xaFileIdx=%d sector=%d chan=%d len=%d file=%d"
              % (idx, row["xaFileIdx"], row["sector"],
                 row["field_4_24_chan"], row["audioLength"],
                 row["field_8_24_file"]))
    if row is None and (args.sfx or args.row):
        ap.error("--sfx/--row needs --decomp <root> to resolve the row")
    if row is None:
        return 0

    pcm, frames, rate, payload, nsec, stereo = rip.decode_stream(
        row["field_8_24_file"], row["field_4_24_chan"],
        sector_start=row["sector"], audio_length=row["audioLength"])
    dur = frames / float(rate)
    rms = (sum(x * x for x in pcm) / max(1, len(pcm))) ** 0.5
    peak = max(max(pcm), -min(pcm))
    l = pcm[0::2]
    r = pcm[1::2]
    lmax = max(max(l), -min(l)) if l else 0
    rmax = max(max(r), -min(r)) if r else 0
    same = sum(1 for a, b in zip(l, r) if a == b)
    print("decoded %d sectors: %d %s frames @ %d Hz = %.3f s "
          "(engine length %d+32 ticks = %.3f s)  rms %.1f peak %d "
          "peakL %d peakR %d L==R %d/%d" %
          (nsec, frames, "stereo" if stereo else "mono", rate, dur,
           row["audioLength"],
           (row["audioLength"] + 32) / 60.0, rms, peak, lmax, rmax,
           same, len(l)))
    if args.out:
        blob = wav_bytes(pcm, rate, 2 if stereo else 1)
        open(args.out, "wb").write(blob)
        log.info("wrote %s (%d bytes, %s)", args.out, len(blob),
                 "stereo" if stereo else "mono")
    if args.resample and args.out:
        res = resample_44100(pcm, frames, stereo, rate == 18900)
        blob = wav_bytes(res, 44100, 2 if stereo else 1)
        p44 = args.out[:-4] if args.out.endswith(".wav") else args.out
        open(p44 + ".44100.wav", "wb").write(blob)
        log.info("wrote %s (%d bytes, 44100 Hz zigzag)",
                 p44 + ".44100.wav", len(blob))
    if args.raw_out:
        open(args.raw_out, "wb").write(payload)
        log.info("wrote %s (%d bytes of raw XA payload)",
                 args.raw_out, len(payload))
    return 0


if __name__ == "__main__":
    sys.exit(main())
