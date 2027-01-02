#!/usr/bin/env python3
"""adsr_test.py — the W111 SPU ADSR envelope gate.

THE LAW (swanstation src/core/spu.cpp + spu.h — the hardware reference;
every cited line was read in the W111 session):
  - the register pair is the VAB's own VagAtr.adsr1/adsr2 (libsnd.h:131-132);
    the game writes them VERBATIM per voice (adsr_set, smf_io.c:798-806; the
    key-on mask 0x6019F carries SPU_VOICE_ADSR_ADSR1|ADSR2, smf_io.c:1064-1073)
    into the SPU voice registers 0x08/0x0A (WriteVoiceRegister, spu.cpp:642-656).
  - the field decode: spu.h:106-125 (ADSR1: sustain_level 0-3, decay 4-7,
    attack 8-14, attack_exp 15; ADSR2: release 16-20, release_exp 21,
    sustain 22-28, sustain_dec 30, sustain_exp 31).
  - the rate table: ComputeADSRTableEntries, spu.cpp:1033-1072.
  - the tick: VolumeEnvelope::Tick, spu.cpp:1102-1135 (the exponential
    divide (step*level)>>15; the 0x6000 past-top slowdown; the [0,0x7FFF]
    clamp of spu.h:52-53).
  - the phases: UpdateADSREnvelope spu.cpp:1160-1193 + TickADSR
    spu.cpp:1195-1209 + GetNextADSRPhase spu.cpp:1008-1031.
  - key on/off: Voice::KeyOn/KeyOff/ForceOff, spu.cpp:972-1006 (the game's
    own stop rides it: Sd_SfxStop -> SdVoKeyOff, smf_snd.c:1297-1332).
  - the application: SampleVoice spu.cpp:1377-1396 — ApplyVolume(sample,
    adsr_volume), the truncating (sample*level)>>15 of spu.h:309, and
    TickADSR once per output frame after the sample.

THE GATE (the C player vs THIS FILE's independent Python port of the same
swanstation law — written from spu.cpp, not from the C):
  1. THE CORPUS TONE + THE EMISSION PATH — HUFC01.glb (a real bed room):
     the bed voices' GLB "adsr" fields (the ipd2gltf.py:3394 emission —
     the VagAtr u16s at VH 0x820+i*32+16) are cross-read DIRECTLY from
     MAP303.VAB's own bytes; the BGM event voices' pairs cross-read from
     A2.VAB (the kdt_bgm.py:1056 emission).
  2. THE ENVELOPE LAW — the C self-check (FOGPOC_ADSRDUMP, the
     FOGPOC_BGMDUMP precedent) walks the full law per probed pair; EVERY
     checkpoint (frame, level, phase) must equal the Python reference
     EXACTLY (both are integer laws — any divergence is a bug in one of
     them). Two REAL VAB law-variant pairs are probed alongside the bed
     tones (BASE.VAB tone 8 — a true sustain level 2 + the decay phase;
     B.VAB tone 0 — the LINEAR sustain/release modes), re-read live from
     the banks when the rip is present.
  3. THE RENDER — (a) the stripped-adsr GLB (every "adsr" key removed)
     renders BYTE-IDENTICAL to the pre-W111 golden md5 (the no-ADSR
     contract: a tone with no pair keeps the W110 player EXACTLY);
     (b) the corpus dump differs, with the attack ramp costing energy in
     the first 20 ms and the sustain plateau within 1% of flat after;
     (c) the W110-B ONE-SHOT interop: KITCHEN1's CUTSCENE-ONE-SHOT rows
     (ADSR present) fire, sound, and HARD-STOP at their natural end —
     the dump is exactly zero after (no buzz, the verdict stop intact).

Usage: python3 tools/tests/adsr_test.py [BIN]
Exit 0 PASS / 1 FAIL.  The dumps go to a temp dir (never the repo).
"""
import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")

# the W111 walk constants (must match the C harness: sh1_audio.c
# SH1_ADSR_WALK_S / SH1_ADSR_KEYOFF_S)
WALK_FRAMES = 352800            # 8.0 s @ 44100
WALK_KEYOFF = 132300            # 3.0 s

# the corpus facts (the tracked glbs_all corpus, verified this session):
#   HUFC01 (MAP303.VAB): bed row 0 Sfx_Unk1525 vag 9, row 1 Sfx_Unk1527
#   vag 16; the BGM (A2.KDT/A2.VAB) first noteOn's voice vag 2.
HUFC01 = os.path.join(REPO, "glbs_all", "HUFC01.glb")
BED_PAIRS = {9: (39935, 57323), 16: (33023, 57319)}   # vag -> (adsr1, adsr2)
BGM_FIRST_VAG, BGM_FIRST_PAIR = 2, (33023, 57325)
# the law-variant probe pairs (the 2026-12-16 VAB census — real register
# values the game's banks carry; re-verified live when the rip exists):
#   BASE.VAB tone 8: sustain_level 2 (the decay phase + a real sustain
#   plateau), sustain rate 28 dec exp (an audible sustain decay);
#   B.VAB tone 0: sustain rate 98 dec LINEAR + release rate 64 LINEAR
#   (the non-exponential modes);
#   B2.VAB tone 0: attack rate 39 exp (the rate<40 step>>=2 side of the
#   past-0x6000 slowdown, spu.cpp:1121);
#   C.VAB tone 0: attack rate 42 exp (the both-halved middle branch,
#   spu.cpp:1126-1127) + sustain_level 10 (another real plateau).
PROBE_BANKS = [("BASE.VAB", (0xADD2, 0xC72E)),
               ("B.VAB", (0x80FF, 0x5890)),
               ("B2.VAB", (0xA7FF, 0xDFE9)),
               ("C.VAB", (0xAAFA, 0xCF2E))]

# the KITCHEN1 one-shot cutscene (the W110-B interop: ER00FE, MAP702.VAB —
# rows at t=0 carry ADSR and stop at their natural end ~0.68 s)
KITCHEN_GLB = os.path.join(REPO, "glbs_all", "ER00FE.glb")

# the pre-W111 golden: the 3.0 s dump of the adsr-stripped HUFC01 GLB as
# the PRE-CHANGE binary rendered it (captured 2026-12-16, the W111
# session's baseline run — the (c) no-ADSR exactness proof). If a future
# legitimate mixer change breaks it, re-capture with this same test's
# strip_glb() + the documented command and update the constant.
# W237 PRE-AUTHORIZATION (the reverb convolver, #1321): the convolver is
# a legitimate mixer change — the wet term ADDS to the dry sum by law for
# reverbOn voices (the bed voices carry VagAtr mode & 4, smf_snd.c:1520-
# 1527), and HUFC01's own g_Sd_ReverbDepths row is 60 (a strong wet), so
# the first corpus-staged run after #1321 WILL see (c) fail. That fail is
# EXPECTED: re-capture per the paragraph above (from THIS corpus GLB — a
# fresh rip is NOT equivalent: primary-verified W237, a fresh HUFC01 rip
# renders 22bffc9e8e1153970403359d1345ec87 on the pre-reverb binary and
# 5f92f218961508bc7d89243e24a41d5e on post-#1321 main — the delta is the
# wet term alone; neither equals the golden, so the golden is anchored to
# the canonical glbs_all corpus, which is per-box staging by design).
FLAT_GOLDEN_MD5 = "73957936d57fdedd8fec9818e9ffe226"

# the rip's SND root (the audio_corpus_audit.py default-root law)
SND_ROOTS = ("/home/z/my-project/sh1_assets/SND", "/home/z/sndfull")

fails = 0


def ok(cond, name, detail=""):
    global fails
    stat = "PASS" if cond else "FAIL"
    if not cond:
        fails += 1
    print(f"[{stat}] {name}" + (f" — {detail}" if detail else ""))
    return cond


def glb_json(path):
    d = open(path, "rb").read()
    off = 12
    while off < len(d):
        clen, ctype = struct.unpack("<II", d[off:off + 8])
        off += 8
        if ctype == 0x4E4F534A:            # 'JSON'
            return json.loads(d[off:off + clen].rstrip(b" ")), d, off, clen
        off += clen
    raise SystemExit(f"{path}: no JSON chunk")


def strip_glb(src, dst):
    """Remove EVERY 'adsr' key (bed voices + bgm event voices), keeping the
    GLB byte layout (the JSON chunk re-serialized + space-padded to the
    original length — the ripper's own padding form)."""
    j, d, joff, clen = glb_json(src)
    aud = j["scenes"][0]["extras"]["SH1X"]["audio"]
    n = 0
    for row in aud.get("bed") or []:
        for v in row.get("voices") or []:
            if "adsr" in v:
                v.pop("adsr")
                n += 1
    for e in (aud.get("bgm") or {}).get("events") or []:
        for v in e.get("voices") or []:
            if "adsr" in v:
                v.pop("adsr")
                n += 1
    js2 = json.dumps(j, separators=(",", ":")).encode()
    if len(js2) > clen:
        raise SystemExit("strip: serialized JSON longer than the chunk")
    js2 += b" " * (clen - len(js2))
    open(dst, "wb").write(d[:joff] + js2 + d[joff + clen:])
    return n


def vag_atrs(vab_path):
    """The VagAtr rows read RAW from a .VAB (the libsnd.h:113-137 layout:
    ps = u16 @0x12; VagAtr[16*ps] @0x820, 32 B each; adsr1 @+16, adsr2
    @+18, prog @+20, vag @+22) — an independent read, NOT the ripper's
    class."""
    d = open(vab_path, "rb").read()
    ps = struct.unpack_from("<H", d, 0x12)[0]
    out = []
    for i in range(16 * ps):
        o = 0x820 + i * 32
        adsr1, adsr2, prog, vag = struct.unpack_from("<HHHH", d, o + 16)
        out.append((adsr1, adsr2, prog, vag))
    return out


# ======================================================================
# the independent swanstation port (spu.cpp — the law, verbatim)
# ======================================================================
def _s32(v):
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v >= 0x80000000 else v


_TABLE = [[None] * 128 for _ in range(2)]


def _table(dec, rate):
    """ComputeADSRTableEntries (spu.cpp:1042-1070)."""
    if _TABLE[dec][rate] is None:
        if rate < 48:
            ticks = 1
            if dec:
                step = _s32(((-8 + (rate & 3)) & 0xFFFFFFFF)
                            << (11 - (rate >> 2)))
            else:
                step = (7 - (rate & 3)) << (11 - (rate >> 2))
        else:
            ticks = 1 << ((rate >> 2) - 11)
            if dec:
                step = -8 + (rate & 3)
            else:
                step = 7 - (rate & 3)
        _TABLE[dec][rate] = (ticks, step)
    return _TABLE[dec][rate]


def _decode(adsr1, adsr2):
    """The ADSRRegister field decode (spu.h:106-125)."""
    return dict(
        sustain_level=adsr1 & 0xF,
        decay_rate=(adsr1 >> 4) & 0xF,
        attack_rate=(adsr1 >> 8) & 0x7F,
        attack_exp=(adsr1 >> 15) & 1,
        release_rate=adsr2 & 0x1F,
        release_exp=(adsr2 >> 5) & 1,
        sustain_rate=(adsr2 >> 6) & 0x7F,
        sustain_dec=(adsr2 >> 14) & 1,
        sustain_exp=(adsr2 >> 15) & 1,
    )


def _env_reset(e, rate, dec, exp_):
    """VolumeEnvelope::Reset (spu.cpp:1074-1082)."""
    e["rate"], e["dec"], e["exp"] = rate, dec, exp_
    e["counter"] = _table(dec, rate)[0]


def _update(r, e, phase):
    """UpdateADSREnvelope (spu.cpp:1160-1193) — returns the target."""
    if phase == 0:
        _env_reset(e, 0, 0, 0)
        return 0
    if phase == 1:
        _env_reset(e, r["attack_rate"], 0, r["attack_exp"])
        return 32767
    if phase == 2:
        _env_reset(e, r["decay_rate"] << 2, 1, 1)
        return min((r["sustain_level"] + 1) * 0x800, 0x7FFF)
    if phase == 3:
        _env_reset(e, r["sustain_rate"], r["sustain_dec"], r["sustain_exp"])
        return 0
    if phase == 4:
        _env_reset(e, r["release_rate"] << 2, 1, r["release_exp"])
        return 0
    raise AssertionError(phase)


def _env_tick(e, level):
    """VolumeEnvelope::Tick (spu.cpp:1102-1135) — Python's >> on ints is
    the C arithmetic (floor) shift, so the exponential divide is exact."""
    e["counter"] -= 1
    if e["counter"] > 0:
        return level
    ticks, step = _table(e["dec"], e["rate"])
    e["counter"] = ticks
    if e["exp"]:
        if e["dec"]:
            step = (step * level) >> 15
        else:
            if level >= 0x6000:
                if e["rate"] < 40:
                    step >>= 2
                elif e["rate"] >= 44:
                    e["counter"] >>= 2
                else:
                    step >>= 1
                    e["counter"] >>= 1
    nl = level + step
    if nl < 0:
        nl = 0
    if nl > 0x7FFF:
        nl = 0x7FFF
    return nl


def _next_phase(phase):
    """GetNextADSRPhase (spu.cpp:1008-1031)."""
    return {1: 2, 2: 3, 3: 3}.get(phase, 0)


def ref_walk(adsr1, adsr2):
    """The full envelope walk — KeyOn at frame 0, one TickADSR per frame
    (the SampleVoice cadence, spu.cpp:1395-1396), KeyOff at WALK_KEYOFF.
    Returns [(level, phase)] per frame — the level frame f sounds."""
    r = _decode(adsr1 & 0xFFFF, adsr2 & 0xFFFF)
    e = {"counter": 0}
    phase, level = 1, 0                    # KeyOn (spu.cpp:972-988)
    target = _update(r, e, 1)
    out = []
    for f in range(WALK_FRAMES):
        if f == WALK_KEYOFF and phase not in (0, 4):   # KeyOff (990-997)
            phase = 4
            target = _update(r, e, 4)
        out.append((level, phase))
        if phase != 0:
            level = _env_tick(e, level)                # TickADSR (1195-1209)
            if phase != 3:
                reached = (level <= target if e["dec"]
                          else level >= target)
                if reached:
                    phase = _next_phase(phase)
                    target = _update(r, e, phase)
    return out


def ref_stats(w):
    atk = next(i for i, (l, p) in enumerate(w) if p != 1)
    dec = next((i for i, (l, p) in enumerate(w) if p == 3), -1)
    sus = w[dec][0] if dec >= 0 else -1
    rz = next((i for i, (l, p) in enumerate(w)
               if i >= WALK_KEYOFF and p == 0), -1)
    return dict(attack_done=atk, decay_done=dec, sustain_lvl=sus,
                release_zero=rz, end_phase=w[-1][1])


# ======================================================================
# the C harness output
# ======================================================================
def run_boot(args, env_extra=None, dump=None):
    env = dict(os.environ)
    if env_extra:
        env.update(env_extra)
    out = subprocess.run([BIN] + args, env=env, capture_output=True,
                         text=True, timeout=900, cwd=REPO)
    return out.returncode, (out.stdout or "") + (out.stderr or "")


def parse_adsr_walks(log):
    """[(a1, a2, {f: (lvl, ph)}, {stat: value})] from the C self-check."""
    walks, cur = [], None
    for line in log.splitlines():
        if line.startswith("[adsr] probe:"):
            a1 = a2 = None
            for tok in line.split():
                if tok.startswith("adsr1="):
                    a1 = int(tok.split("=")[1], 16)
                elif tok.startswith("adsr2="):
                    a2 = int(tok.split("=")[1], 16)
            if a1 is None or a2 is None:
                continue
            cur = {"a1": a1, "a2": a2, "pts": {}, "stats": None}
            walks.append(cur)
            continue
        if cur is None:
            continue
        if line.startswith("[adsr] env "):
            m = line.split()
            cur["pts"][int(m[2].split("=")[1])] = (
                int(m[3].split("=")[1]), int(m[4].split("=")[1]))
        elif line.startswith("[adsr] done:"):
            stats = {}
            for tok in line.replace("[adsr] done:", "").split()[1:]:
                k, v = tok.split("=")
                stats[k] = int(v)
            cur["stats"] = stats
    return walks


def pcm_of(path):
    w = wave.open(path)
    assert w.getnchannels() == 1 and w.getframerate() == 44100, \
        "the dump is the mono 44100 render"
    n = w.getnframes()
    return list(struct.unpack("<%dh" % n, w.readframes(n)))


def energy(x, t0, t1):
    seg = x[int(t0 * 44100):int(t1 * 44100)]
    return sum(v * v for v in seg)


def main():
    if not os.path.isfile(BIN):
        print("SKIP: fog_poc not built")
        return 0
    if not os.path.exists(HUFC01):
        print("SKIP: glbs_all/HUFC01.glb absent (the corpus)")
        return 0
    snd_root = next((d for d in SND_ROOTS if os.path.isdir(d)), None)

    with tempfile.TemporaryDirectory(prefix="w111_") as tmp:
        # ------------------------------------------------ 1. the corpus
        print("== 1. the corpus tone + the emission path ==")
        j, _, _, _ = glb_json(HUFC01)
        aud = j["scenes"][0]["extras"]["SH1X"]["audio"]
        bed = aud["bed"]
        got = {}
        for row in bed:
            for v in row["voices"]:
                got[v["vag"]] = tuple(v["adsr"])
        ok(set(got.items()) == set(BED_PAIRS.items()),
           "the HUFC01 bed voices' adsr pairs (the GLB extras)",
           f"{got} (the ipd2gltf.py:3394 emission)")
        if snd_root:
            at = vag_atrs(os.path.join(snd_root, "MAP303.VAB"))
            for vag, pair in BED_PAIRS.items():
                ok(any((a1, a2) == pair and g == vag
                       for a1, a2, p, g in at),
                   f"vag {vag}'s pair {pair} is MAP303.VAB's own VagAtr "
                   f"data (the raw +0x820 read)", "")
        else:
            print("note: no SND rip — the VAB cross-reads skipped")
        ev = next(e for e in aud["bgm"]["events"]
                  if e.get("type") == "noteOn")
        v0 = ev["voices"][0]
        ok(v0["vag"] == BGM_FIRST_VAG and tuple(v0["adsr"]) ==
           BGM_FIRST_PAIR,
           "the BGM event voice carries the bank pair (kdt_bgm.py:1056)",
           f"vag {v0['vag']} adsr {tuple(v0['adsr'])}")
        if snd_root:
            at = vag_atrs(os.path.join(snd_root, "A2.VAB"))
            ok(any((a1, a2) == BGM_FIRST_PAIR and g == BGM_FIRST_VAG
                   for a1, a2, p, g in at),
               "the BGM pair is A2.VAB's own VagAtr data", "")
        # the probe pairs are real bank data (re-verified live)
        for bank, pair in PROBE_BANKS:
            if snd_root and os.path.exists(os.path.join(snd_root, bank)):
                at = vag_atrs(os.path.join(snd_root, bank))
                ok(any((a1, a2) == pair and g != 0 for a1, a2, p, g in at),
                   f"the probe pair {pair[0]:#06x},{pair[1]:#06x} is "
                   f"{bank}'s own data", "")

        # ------------------------------------------ 2. the envelope law
        print("== 2. the envelope law — the C vs the Python port ==")
        probe_env = ";".join(f"{a1:#x},{a2:#x}" for _, (a1, a2)
                             in PROBE_BANKS)
        wavA = os.path.join(tmp, "A.wav")
        rc, log = run_boot(
            ["--glb", HUFC01, "--audio-dump", wavA,
             "--audio-seconds", "0.05"],
            {"FOGPOC_ADSRDUMP": "1", "FOGPOC_ADSR_PROBE": probe_env})
        ok(rc == 0, "the FOGPOC_ADSRDUMP boot (rc=0)", "")
        walks = parse_adsr_walks(log)
        ok(len(walks) == 2 + len(PROBE_BANKS),
           f"the self-check walked {2 + len(PROBE_BANKS)} pairs "
           f"(2 bed + {len(PROBE_BANKS)} probes)", f"got {len(walks)}")
        # the C parsed the GLB pairs verbatim (the wiring proof)
        ok([w["a1"] for w in walks[:2]] ==
           [BED_PAIRS[9][0], BED_PAIRS[16][0]],
           "the C's bed probes carry the GLB pairs (the parse wiring)", "")
        total_pts = total_bad = 0
        for w in walks:
            ref = ref_walk(w["a1"], w["a2"])
            bad = 0
            for f, (lvl, ph) in sorted(w["pts"].items()):
                if ref[f] != (lvl, ph):
                    bad += 1
                    if bad < 3:
                        print(f"     MISMATCH {w['a1']:#x},{w['a2']:#x} "
                              f"f={f}: C ({lvl},{ph}) vs "
                              f"ref {ref[f]}")
            total_pts += len(w["pts"])
            total_bad += bad
            st, rs = w["stats"], ref_stats(ref)
            name = f"pair {w['a1']:#06x},{w['a2']:#06x}"
            ok(bad == 0, f"{name}: all {len(w['pts'])} checkpoints equal "
               f"the reference", "")
            ok(abs(st["attack_done"] - rs["attack_done"]) == 0 and
               abs(st["decay_done"] - rs["decay_done"]) == 0,
               f"{name}: the attack/decay phase timing exact",
               f"C {st['attack_done']}/{st['decay_done']} vs ref "
               f"{rs['attack_done']}/{rs['decay_done']}")
            ok(abs(st["sustain_lvl"] - rs["sustain_lvl"]) <= 0x800,
               f"{name}: the sustain plateau within a decay step",
               f"C {st['sustain_lvl']} vs ref {rs['sustain_lvl']}")
            ok(abs(st["release_zero"] - rs["release_zero"]) <= 2,
               f"{name}: the released-to-zero timing within 2 frames",
               f"C {st['release_zero']} vs ref {rs['release_zero']} "
               f"(key-off at {WALK_KEYOFF})")
        ok(total_bad == 0,
           f"the full-law sweep: {total_pts} checkpoints, 0 mismatches",
           "")

        # ------------------------------------------------ 3. the render
        print("== 3. the render proofs ==")
        # (c) the no-ADSR exactness — the stripped GLB == the pre-W111
        # golden (byte-identical)
        stripped = os.path.join(tmp, "HUFC01_noadsr.glb")
        n = strip_glb(HUFC01, stripped)
        ok(n == 515, "the strip removed every adsr key", f"{n} keys")
        wavB = os.path.join(tmp, "B.wav")
        rc, logB = run_boot(["--glb", stripped, "--audio-dump", wavB,
                             "--audio-seconds", "3.0"],
                            {"FOGPOC_ADSRDUMP": "1"})
        ok(rc == 0, "the stripped-adsr boot (rc=0)", "")
        md5B = hashlib.md5(open(wavB, "rb").read()).hexdigest()
        ok(md5B == FLAT_GOLDEN_MD5,
           "(c) the no-ADSR render is BYTE-IDENTICAL to the pre-W111 "
           "golden", f"md5 {md5B}")
        ok("[adsr] probe: no ADSR voices in the bed (the flat law)"
           in logB,
           "the stripped boot's self-check: the envelope never engages",
           "")
        # the corpus dump (the envelope applied)
        rc, _logA2 = run_boot(["--glb", HUFC01, "--audio-dump",
                               os.path.join(tmp, "A2.wav"),
                               "--audio-seconds", "3.0"])
        A = pcm_of(os.path.join(tmp, "A2.wav"))
        B = pcm_of(wavB)
        md5A = hashlib.md5(open(os.path.join(tmp, "A2.wav"), "rb")
                           .read()).hexdigest()
        ok(md5A != md5B, "the ADSR dump differs from the flat dump "
           "(the envelope is applied)", "")
        eA, eB = energy(A, 0, 0.02), energy(B, 0, 0.02)
        ok(eA < eB, "the first 20 ms carry less energy (the attack ramp)",
           f"env {eA:.0f} < flat {eB:.0f}")
        eA2, eB2 = energy(A, 0.02, 0.15), energy(B, 0.02, 0.15)
        ok(0.99 <= eA2 / eB2 <= 1.01,
           "the sustain plateau is within 1% of flat after the attack",
           f"ratio {eA2 / eB2:.4f}")
        # (d) the W110-B ONE-SHOT interop — KITCHEN1's CUTSCENE-ONE-SHOT
        # rows (ADSR present) hard-stop at their natural end
        if os.path.exists(KITCHEN_GLB):
            wavK = os.path.join(tmp, "K.wav")
            rc, logK = run_boot(["--glb", KITCHEN_GLB, "--cutscene",
                                 "KITCHEN1", "--audio-dump", wavK,
                                 "--audio-seconds", "1.5"])
            ok(rc == 0, "the KITCHEN1 one-shot boot (rc=0)", "")
            K = pcm_of(wavK)
            pk = max(max(K), -min(K))
            ok(pk > 1000, "the one-shot rows sound (the peak)", f"{pk}")
            ok(all(v == 0 for v in K[int(0.75 * 44100):]),
               "the one-shot rows HARD-STOP at their natural end — "
               "exactly zero after (no buzz; the W110-B verdict stop "
               "intact WITH the envelope)", "")
        else:
            print("note: glbs_all/ER00FE.glb absent — the one-shot "
                  "interop check skipped")

    if fails:
        print(f"adsr_test: FAIL ({fails} check(s))")
        return 1
    print("adsr_test: ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
