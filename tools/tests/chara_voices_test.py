#!/usr/bin/env python3
"""chara_voices_test.py — the W110/W114 chara GLB voicelines + animations gate.

THE LAW (the owner task, verbatim): "Port over and play all voicelines,
embed them in the EXTRAs field of the character's GLB, and at the same
time add ALL animations to the character GLBs so that they can be easily
read on the spot with only the glb necessary. To test, I want you to
chose the cutscene where lisa dies (in nowhere, the only instance BLISA
model is used as opposed to her normal LISA)."

CHECKS (all must pass):
  1. BLISA.ANM      — glbs_chara/BLISA.glb's extras.chara.anm.anmRaw
                      decodes BYTE-IDENTICAL to input/anim/BLS.ANM (the
                      GLB-alone payload law: only the GLB is necessary),
                      and the parsed anm rows exist (keyframeCount 101,
                      boneCount 21 — CHARA_FILE_INFOS' animFile BLS.ANM,
                      chara_file_infos.c:41).
  2. VOICELINES     — the GLB's extras.chara.voices[] carry BOTH Lisa
                      lines with the FULL twin payloads (payload.wav the
                      37800 Hz stereo SwanStation decode + payload.wav44
                      the 44100 Hz zigzag output-stage form + payload.
                      xaBytes the raw sound-group bytes — the vagBytes
                      twin law); the gSDXATable row fields match the
                      decomp's own sd_dat.c rows 566/568 (parsed LIVE
                      from the decomp, never hardcoded here); the XA
                      file law resolves g_FileXaLoc[7] = 0x1096F to
                      XA/35_26008 (file_table.USA.inc).
  3. CORPUS         — every staged glbs_chara/*.glb embeds anmRaw (the
                      ALL-animations law) + the verbatim charaFileInfo
                      row; the corpus is the 38 ILM-stem GLBs of the W118
                      naming law (a chara GLB is named by its source .ILM
                      file basename) covering ALL 43 ILM-model rows (Padlock
                      — a 2ZANKO80.TIM placeholder row, not an ILM model —
                      is the one honest skip; the 5 shared-modelFileIdx
                      alias rows ride their hosts' charaIds metadata:
                      DummyNurse+DummyDoctor -> DUMMY, Cybil+EndingCybil ->
                      SIBYL, Dahlia+EndingDahlia -> DARIA, Kaufmann+
                      EndingKaufmann -> KAU, MonsterIncubator+Incubator ->
                      MAR, chara_file_infos.c:25/:27/:34/:35/:38/:39/:46/:47/
                      :31/:44).
  4. THE CUTSCENE   — the Lisa DEATH cutscene boots end-to-end on its
                      authored room (ER04FD — the NURSE2@MAP7_S01 row,
                      tools/cutscene_audio_table.json): the BLISA actor
                      auto-bound from the DMS roster, the chara animation
                      playing FROM THE GLB's embedded ANM, the bind
                      invariant PASS, and THE VOICELINE firing at the
                      cutscene time the engine plays it (the 4662 row at
                      DMS t=104.0).  The dump is measured (peak/rms) and
                      the voiceline's own presence is PROVEN by the A/B
                      delta: the boot WITH the BLISA GLB minus the boot
                      WITHOUT it is silent everywhere except one
                      contiguous ~9.2 s window — the line itself.  The
                      delta peak equals the payload's own (L+R)/2 peak
                      scaled by 83/128 EXACTLY (the W117 P2(a) serial
                      law: swanstation spu.cpp:1699-1707 sums the CD
                      frame straight into the mix — a Gaussian-inter-
                      polator route would come out ~17% low and low-
                      passed, the distortion family).
  5. THE FIRING    — W114 (TASK-1) MATRIX: every DMS-bearing SD_Call
                      (Sfx_XaAudio*) site of tools/chara_voice_table.json
                      (the 21-site decomp sweep) FIRES at the engine's
                      own DMS row when its cutscene boots: CAFE 4108@159.0
                      (map0_s01_events.c:305; the W116 at-skew — the
                      pre-W116 census wrote 159.5), KITCHEN1 4731@96
                      (map7_s02_2.c:1554), NURSE1 4664@97 (map7_s01_2.
                      c:326 + the map7_s02_2.c:460 twin), NURSE2 4662@104.0
                      (map7_s01_2.c:484 + the :619 twin), LAST12 4696@207,
                      LAST3 4702@313, LAST4 4692@24, LAST5 4698@69,
                      ENDAA 4708@68 (the W116 at-skews: LAST3 281->313,
                      LAST4 25->24, ENDAA 69->68 — the Event_WaitTimer
                      accumulator law, events_util.c:88-95; the matrix
                      below carried the stale pre-W116 times until W119).  The five finale sites (LAST12/LAST3/LAST5/
                      ENDAA + LAST4's second row) landed through the
                      W114 speaker-staging corpus scan: the drivers stage
                      the SPEAKER hard-coded (func_800E9260(Chara_Incubator)
                      map7_s03_3.c:5968, func_800E9260(Chara_EndingCybil)
                      :7104, func_800E9260(Chara_BloodyIncubator) :7330) —
                      NOT through the DMS roster, so their payloads never
                      registered under the roster-only auto-actor law and
                      the rows sat data-only (the "most voicelines are
                      missing" family).  LAST4's 4753@976 row's payload
                      resolves (the corpus scan registers it) and the row
                      is #510-suppressed (the walk's sfxCalls carry the
                      site) but its FIRE stays outside the
                      PoC's LAST4 schedule (the func_800E62CC chain-con-
                      tinuation rows 753..1122 are attributed to the
                      ENDAA key by the ripper's table — the PoC's LAST4
                      timer caps at 730); asserted via the suppression +
                      registration lines.  The seven
                      STATE-MACHINE sites (4149/4150/4152 the map1_s02
                      phone calls, 4661/4658 the UFO-ending machine, 4665
                      the ghost-child world-object spawn, 4699 the
                      map7_s02 func_800DBB34 machine, 4731's player-death
                      twin) have NO DMS — the engine fires them inside
                      SysWork state-step machines the PoC does not port;
                      their payloads are asserted REGISTERED (the corpus
                      scan) so any future state-machine playback inherits
                      them.
  6. THE LIGH      — W114 (TASK-2) WINDOWS: the per-driver takeover law
                      (FOGPOC_LIGHTTRACE): NURSE2 arms ONLY inside rows
                      60..76 and restores at row 77 (map7_s01_2.c:441-463;
                      the map7_s02_2.c:585-601 twin); KITCHEN1 + NURSE1
                      NEVER arm (their drivers never write the DMS light
                      — the old whole-window default wrongly armed both);
                      LAST5 arms the whole timeline (the finale chain's
                      Map_CutsceneObjectsUpdate, map7_s03_3.c:5187-5250
                      called at :5525); HIDDEN1 arms the whole timeline
                      (its own `timer >= 0` guard, map7_s02_2.c:2064-2079);
                      W176: the five END files (ENDAA/ENDBA/ENDBB/ENDAB/
                      ENDC) arm the whole timeline too — their ending-
                      state wrappers (func_800E3B6C/3C48/3D18/3E84, tails
                      map7_s03_3.c:5561/:5591/:5640/:5663) call the same
                      shared updater every tick while their case bodies
                      play the END drivers; the W114 sweep wrongly filed
                      them as never-arm.

Usage: python3 tools/tests/chara_voices_test.py [BIN]
       BIN defaults to the repo's ./fog_poc.  The decomp root is
       $SH1_DECOMP or /home/z/my-project/repos/silent-hill-decomp.
Exit 0 PASS / 1 FAIL.  The dumps go to a temp dir (never the repo).
"""
import base64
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
DECOMP = os.environ.get(
    "SH1_DECOMP", "/home/z/my-project/repos/silent-hill-decomp")
BLISA = os.path.join(REPO, "glbs_chara", "BLISA.glb")
BLS_ANM = os.path.join(REPO, "input", "anim", "BLS.ANM")
ROOM = os.path.join(REPO, "glbs_all", "ER04FD.glb")  # NURSE2's authored room
DUMP_SEC = 115.0            # past the fire (DMS t=104.0) + the line end
SPEAK_LINE = 9.23           # 4662's own duration (s)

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
    l = 0
    while True:
        clen, ctype = struct.unpack("<II", d[12 + 8 * l:20 + 8 * l])
        if ctype == 0x4E4F534A:              # 'JSON'
            return json.loads(d[20 + 8 * l:20 + 8 * l + clen])
        l += 1


def pcm_of(path):
    w = wave.open(path)
    assert w.getnchannels() == 1 and w.getframerate() == 44100, \
        "the dump is the mono 44100 render"
    n = w.getnframes()
    return list(struct.unpack("<%dh" % n, w.readframes(n)))


# ---------------------------------------------------------------- 0. THE JOIN --
# W212: the site at-values join integrity — gen_chara_voice_table.py keys
# at_by_cite on the cite HEAD (the "file:line" before any " (annotation)"
# tail); the W116-era exact-string join silently dropped every annotated
# cite, leaving the STALE pre-W116 site times (NURSE2 101.3, CAFE 159.5,
# ENDAA 69) beside the corrected room rows — the camtrack chara-sites
# merge double-fired them. This layer runs BEFORE the fixture loads (the
# data check stands even when the corpus is not staged).
print("== 0. the site at-values join (chara_voice_table vs "
      "cutscene_audio_table) ==")
_cv = json.load(open(os.path.join(REPO, "tools",
                                  "chara_voice_table.json")))
_cs = json.load(open(os.path.join(REPO, "tools",
                                  "cutscene_audio_table.json")))
_at = {}
for _n, _c in _cs.get("cutscenes", {}).items():
    for _e in _c.get("events", []):
        for _cit in _e.get("cites", []):
            _at[_cit.split(" (", 1)[0]] = (_n, _e.get("at"))
_join_bad, _join_n = [], 0
for _stem, _rec in _cv.get("charas", {}).items():
    for _ln in _rec.get("lines", []):
        for _s in _ln.get("sites", []):
            if "at" not in _s:
                continue
            _join_n += 1
            _want = _at.get((_s.get("cite") or "").split(" (", 1)[0])
            if _want and (_want[0] != _s.get("cutscene") or
                          _want[1] != _s.get("at")):
                _join_bad.append("%s %d@%s!=%s@%s" % (
                    _stem, _ln["sfxId"], _s.get("at"),
                    _want[0], _want[1]))
ok(not _join_bad,
   "0a every site at/cutscene == the room-table event (the head join)",
   "; ".join(_join_bad[:3]) if _join_bad else "%d sites" % _join_n)
ok(any(_s.get("at") == 104.0 for _ln in _cv["charas"]["BLISA"]
       ["lines"] if _ln["sfxId"] == 4662 for _s in _ln["sites"]),
   "0b NURSE2 4662 @ 104.0 (the W116 wait law — was the stale 101.3)")
ok(any(_s.get("at") == 68.0 for _ln in _cv["charas"]["BAR"]["lines"]
       if _ln["sfxId"] == 4708 for _s in _ln["sites"]),
   "0c ENDAA 4708 @ 68.0 (was the stale 69)")
ok(any(_s.get("at") == 159.0 for _ln in _cv["charas"]["SIBYL"]["lines"]
       if _ln["sfxId"] == 4108 for _s in _ln["sites"]),
   "0d CAFE 4108 @ 159.0 (was the stale 159.5)")

# ---------------------------------------------------------------- 1. ANM --
print("== 1. BLISA.glb carries BLS.ANM embedded (the GLB-alone law) ==")
j = glb_json(BLISA)
ch = j["scenes"][0]["extras"]["chara"]
anm = ch["anm"]
raw = base64.b64decode(anm["anmRaw"])
disk = open(BLS_ANM, "rb").read()
ok(len(raw) == len(disk) and raw == disk, "anmRaw byte-identical to BLS.ANM",
   f"{len(raw)} B vs the disc file's {len(disk)} B")
ok(anm.get("file") == "BLS.ANM" and anm.get("keyframeCount") == 101
   and anm.get("boneCount") == 21 and anm.get("rotationBoneCount") == 20
   and anm.get("translationBoneCount") == 1,
   "the parsed ANM rows (101 keyframes, 21 bones: 20 rot + 1 tra)",
   f"file={anm.get('file')} kf={anm.get('keyframeCount')} "
   f"bones={anm.get('boneCount')}")
ok("keyframes" in anm and len(anm["keyframes"]) == 101,
   "the keyframe rows exist (the parsed skeletal form)",
   f"{len(anm.get('keyframes', []))} rows")
# the parsed row content probe: keyframes[0] must equal the disc's own
# bytes at dataOffset (the tra int8*3 block then the rot int8*9 block,
# per the ANM header's own counts)
_htra = anm["translationBoneCount"]
_hrot = anm["rotationBoneCount"]
_off = anm["dataOffset"]
want_tra = list(struct.unpack_from("<%db" % (_htra * 3), disk, _off))
want_rot = list(struct.unpack_from("<%db" % (_hrot * 9), disk,
                                  _off + _htra * 3))
k0 = anm["keyframes"][0]
ok(k0["tra"] == want_tra and k0["rot"] == want_rot,
   "keyframe row 0's channels equal the disc bytes at dataOffset",
   f"tra {k0['tra'][:3]} rot[:9] {k0['rot'][:9]}")
kc = anm.get("keyframeChannels", {})
ok(kc.get("count") == 101 and len(kc.get("rotations", [])) == 20
   and len(kc.get("translations", [])) == 1,
   "the keyframeChannels twin (the per-channel form + the law)",
   f"tra {len(kc.get('translations', []))} ch, "
   f"rot {len(kc.get('rotations', []))} ch")
fi = ch["charaFileInfo"]
ok(fi["animFile"] == "BLS.ANM" and fi["modelFile"] == "BLISA.ILM"
   and fi["textureFile"] == "BLISA.TIM"
   and fi["materialBlendMode"] == "BlendMode_Subtractive"
   and fi["field_6"] == "Q8(0.25)" and fi["field_8"] == "NULL"
   and fi["cameraAnchor"] == "CameraAnchor_Character"
   and fi["cameraOffsetY"] == "Q8(-0.5)"
   and fi["decompEnum"] == "Chara_BloodyLisa" and fi["charaId"] == 33,
   "the verbatim CHARA_FILE_INFOS BloodyLisa row",
   f"{fi['animFile']}/{fi['modelFile']}/{fi['textureFile']} "
   f"{fi['materialBlendMode']} {fi['cameraOffsetY']}")

# ------------------------------------------------------- 2. VOICELINES ----
print("== 2. the voicelines (the twin raw+decoded payloads) ==")
sys.path.insert(0, os.path.join(REPO, "tools"))
from xa_adpcm import (parse_gsd_xa_table, parse_file_xa_loc,
                      parse_xa_file_table)          # noqa: E402
rows = parse_gsd_xa_table(os.path.join(
    DECOMP, "src/bodyprog/sound/sd_dat.c"))
locs = parse_file_xa_loc(os.path.join(DECOMP, "src/main/file_info.c"))
ftab = parse_xa_file_table(os.path.join(
    DECOMP, "include/main/file_table.USA.inc"))
by_lba = {f["lba"]: f["name"] for f in ftab}

voices = {v["sfxId"]: v for v in ch["voices"]}
ok(4662 in voices and 4664 in voices,
   "both Lisa lines staged (4662 the death cutscene's own + 4664)",
   ",".join(str(s) for s in sorted(voices)))
for sfx, row_idx in ((4662, 566), (4664, 568)):
    v = voices[sfx]
    r = rows[row_idx]                       # the decomp's own row
    ok(v["gSDXATableRow"] == row_idx
       and v["row"]["sector"] == r["sector"]
       and v["row"]["field_4_24_chan"] == r["field_4_24_chan"]
       and v["row"]["audioLength"] == r["audioLength"]
       and v["row"]["field_8_24_file"] == r["field_8_24_file"],
       f"gSDXATable row {row_idx} matches the decomp (sd_dat.c)",
       f"sector={r['sector']} chan={r['field_4_24_chan']} "
       f"len={r['audioLength']} file={r['field_8_24_file']}")
    xaf = by_lba.get(locs[r["xaFileIdx"]], "?")
    ok(v["xaFile"] == xaf.split("/")[-1],
       f"the XA file law (g_FileXaLoc[{r['xaFileIdx']}] "
       f"0x{locs[r['xaFileIdx']]:X} -> {xaf})")
    p = v["payload"]
    ok(p is not None, f"sfx {sfx}: the payload exists")
    if not p:
        continue
    for key, rate in (("wav", 37800), ("wav44", 44100)):
        b = base64.b64decode(p[key])
        is_riff = b[:4] == b"RIFF" and b[8:12] == b"WAVE"
        w = wave.open(os.devnull) if False else None
        # parse the header inline (no temp file needed)
        chn = struct.unpack("<H", b[22:24])[0]
        hz = struct.unpack("<I", b[24:28])[0]
        bits = struct.unpack("<H", b[34:36])[0]
        dlen = struct.unpack("<I", b[40:44])[0]
        dur = dlen / 2.0 / chn / hz
        ok(is_riff and chn == 2 and bits == 16 and hz == rate,
           f"sfx {sfx}: {key} is a PCM16 stereo WAV @ {rate} Hz",
           f"{len(b)} B, {dur:.3f} s")
        ok(abs(dur - v["durationSec"]) < 0.35,
           f"sfx {sfx}: {key} duration ~ the engine's own budget",
           f"{dur:.3f} s vs engineTicks {v['engineTicks']} "
           f"({v['engineTicks']/60.0:.3f} s)")
    xb = base64.b64decode(p["xaBytes"])
    ok(len(xb) % 2304 == 0 and len(xb) > 0,
       "sfx %d: xaBytes = whole 2304 B sound-group sectors" % sfx,
       f"{len(xb)} B = {len(xb)//2304} sectors")

# ------------------------------------------------------------ 3. CORPUS --
print("== 3. the chara corpus (ALL animations + the verbatim rows) ==")
glbs = sorted(f for f in os.listdir(os.path.join(REPO, "glbs_chara"))
              if f.endswith(".glb"))
bad_anm, bad_fi = [], []
for g in glbs:
    jc = glb_json(os.path.join(REPO, "glbs_chara", g))
    c = jc["scenes"][0].get("extras", {}).get("chara", {})
    if not base64.b64decode(c.get("anm", {}).get("anmRaw", "")):
        bad_anm.append(g)
    if not c.get("charaFileInfo", {}).get("decompEnum"):
        bad_fi.append(g)
ok(not bad_anm, f"every one of {len(glbs)} chara GLBs embeds anmRaw",
   ("missing: " + ",".join(bad_anm)) if bad_anm else
   "the ALL-animations law (the owner's own words)")
ok(not bad_fi, "every GLB carries the verbatim CHARA_FILE_INFOS row",
   ("missing: " + ",".join(bad_fi)) if bad_fi else "")
# W118 the naming law: a chara GLB is named by its source .ILM file
# basename — the room-GLB law (ER04FD.glb from ER04FD.IPD) applied to
# CHARA/.  The 43 ILM-model roster rows collapse onto exactly 38 distinct
# stems (5 pairs share one modelFileIdx, chara_file_infos.c:25/:27/:34/
# :35/:38/:39/:46/:47/:31/:44); every row rides the corpus through either
# its own GLB (the 33 single-tenant stems) or its host's charaIds rows (the
# 5 folds) — the coverage count below sums BOTH forms.
rows_covered = 0
for g in glbs:
    jc = glb_json(os.path.join(REPO, "glbs_chara", g))
    c = jc["scenes"][0].get("extras", {}).get("chara", {})
    # W136-F1b: the W134-A3 *_LAST runtime-override rows (the engine's
    # own func_800E94C0 animFileIdx swap views — SIBYL/KAU/MAR/BAR carry
    # the chara's SECOND row with animFile <stem>_LAST.ANM) are the
    # same e_CharaId a second time: the coverage counts DISTINCT
    # charaIds, so the 4 override rows fold back into their tenants and
    # the corpus law stays exactly the W118 roster (43 ILM rows).
    rows_covered += len({r.get("charaId")
                          for r in c.get("charaIds", {}).get("rows", [])}) or 1
roster_n = 44            # the e_CharaId rows (chara.h:69-125)
roster_ilm = roster_n - 1    # minus Padlock (row 45, the 2ZANKO80.TIM
                             # placeholder — not an ILM model): 43 ILM rows
ok(len(glbs) == 38,
   f"the corpus is the 38 ILM-stem GLBs (the W118 naming law)",
   f"got {len(glbs)}: {','.join(g[:-4] for g in glbs)}")
ok(rows_covered == roster_ilm,
   f"the {len(glbs)} GLBs cover all {roster_ilm} ILM-model chara rows "
   f"({rows_covered} counted: 33 single-tenant GLBs + the 5 folds' "
   f"charaIds rows)",
   "the one honest skip: Padlock — its row is a 2ZANKO80.TIM "
   "placeholder in all three fields (chara_file_infos.c row 45), "
   "not an ILM model")

# --------------------------------------------------------- 4. CUTSCENE --
print("== 4. THE LISA DEATH CUTSCENE end-to-end (NURSE2 on ER04FD) ==")


def boot(out_wav):
    env = dict(os.environ)
    # W143: the per-row registration asserts want the VERBOSE tier
    env["FOGPOC_VERBOSE"] = "1"
    p = subprocess.run(
        [BIN, "--glb", ROOM, "--cutscene", "NURSE2",
         "--audio-dump", out_wav, "--audio-seconds", str(DUMP_SEC)],
        cwd=REPO, capture_output=True, text=True, env=env, timeout=900)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


with tempfile.TemporaryDirectory(prefix="w110_") as tmp:
    wavA = os.path.join(tmp, "A.wav")
    rcA, logA = boot(wavA)
    ok(rcA == 0, "the --cutscene NURSE2 boot (rc=0)")
    for needle, name in (
            ("[cutscene] auto-actor BLS -> glbs_chara/BLISA.glb",
             "the BLISA actor auto-bound from the DMS roster"),
            ("ANM from the GLB's own anmRaw extras",
             "the chara animation plays FROM THE GLB's embedded ANM"),
            ("bind invariant max |dev| 0 m over 1004 verts (PASS)",
             "the GLB-alone skin binding invariant"),
            # W116: 104.0 = the decomp-true fire time (case 9's
            # Event_WaitTimer(Q12(0.3f)) accumulates SECONDS while
            # Event_CutsceneTimerAdvance keeps advancing at 10 rows/s —
            # 101 floor + 0.3s*10 = 3 rows -> the case-10 fire at 104;
            # events_util.c:88-95; the old 101.3 mis-read the wait as
            # 0.3 rows).
            ("[audio] cutscene XA row sfxId 4662 suppressed (the W122 "
             "walk fires it",
             "the W123 double-fire law: the walk is the SOLE authority — "
             "the legacy events[] row suppressed"),
            ("[audio] dialogue XA fires: sfxId 4662",
             "THE VOICELINE fires via the walk (once — the sole fire, "
             "not double-fired)"),
            ("chara voiceline registered from glbs_chara/BLISA.glb: "
             "sfxId 4662",
             "the voiceline payload registered from the chara GLB")):
        ok(needle in logA, name, "" if needle in logA else
           f"missing from the boot log: {needle!r}")

    A = pcm_of(wavA)
    pkA = max(max(A), -min(A))
    rmsA = (sum(x * x for x in A) / len(A)) ** 0.5
    print(f"     dump A: {len(A)} frames @ 44100, peak {pkA}, "
          f"rms {rmsA:.1f}")
    ok(pkA > 1000, "the cutscene dump carries audio (the measured peak)",
       f"peak {pkA} rms {rmsA:.1f}")

    # the A/B: without the BLISA GLB the 4662 row is data-only — the
    # dump B is IDENTICAL except the line itself.  (The corpus file is
    # moved away and restored in the finally block below.)
    off = BLISA + ".testoff"
    wavB = os.path.join(tmp, "B.wav")
    try:
        os.rename(BLISA, off)
        rcB, logB = boot(wavB)
        ok(rcB == 0, "the no-BLISA control boot (rc=0)")
        ok("dialogue XA fires: sfxId 4662" not in logB
           and "dialogue XA sfxId 4662: no payload staged" in logB,
           "the control boot's row is data-only (nothing fires — the "
           "W123 walk form)")
        B = pcm_of(wavB)
        n = min(len(A), len(B))
        D = [a - b for a, b in zip(A[:n], B[:n])]
        nz = [i for i, x in enumerate(D) if x != 0]
        if nz:
            t0, t1 = nz[0] / 44100.0, nz[-1] / 44100.0
            span = t1 - t0
            seg = D[nz[0]:nz[-1] + 1]
            pkD = max(max(seg), -min(seg))
            rmsD = (sum(x * x for x in seg) / len(seg)) ** 0.5
        else:
            t0 = t1 = span = pkD = rmsD = 0.0
        ok(len(nz) > 0 and pkD > 8000,
           "the A/B delta IS the voiceline (non-silent, loud)",
           f"delta peak {pkD} rms {rmsD:.1f} over "
           f"[{t0:.3f}, {t1:.3f}] wall s")
        # W114 (the distortion check): the SERIAL-INPUT law — swanstation
        # spu.cpp:1699-1707 sums the CD frame straight into the mix with
        # ApplyVolume(cd, vol) and NO voice interpolator; the measured
        # delta peak must equal the payload's own (L+R)/2 peak scaled by
        # the engine's FULL serial volume chain (the W117 P2(a) fix,
        # sd_call.c:896/:900-901 -> :1170-1172 with the boot default
        # globalVolumeXa = 127, sd_call.c:317): Q7_MULT(84,127) = 83
        # -> 83/128.  A Gaussian-interpolator route (the old W110 bug, DC
        # gain 0.826 at ii=0 + the low-pass) would come out ~17% low
        # here; the pre-W117 code applied one multiplication and ran
        # 84/128 (every line 1-2 LSB hot).
        b44 = base64.b64decode(voices[4662]["payload"]["wav44"])
        _off, _data = 12, None
        while _off + 8 <= len(b44):
            _cid = b44[_off:_off + 4]
            _sz = struct.unpack("<I", b44[_off + 4:_off + 8])[0]
            if _cid == b"data":
                _data = b44[_off + 8:_off + 8 + _sz]
            _off += 8 + _sz + (_sz & 1)
        _mono_pk = 0
        for _i in range(0, len(_data) - 3, 4):
            _l, _r = struct.unpack_from("<hh", _data, _i)
            _m = (_l + _r) // 2
            if abs(_m) > _mono_pk:
                _mono_pk = abs(_m)
        _predicted = _mono_pk * 83 / 128
        ok(abs(pkD - _predicted) <= 2.0,
           "the delta peak = the payload's own peak * 83/128 (the "
           "serial-input law, no interpolator — the engine's own TWO-mult "
           "Q7 serial volume, W117 P2(a))",
           f"measured {pkD} vs predicted {_predicted:.1f} "
           f"(payload mono peak {_mono_pk})")
        ok(abs(span - SPEAK_LINE) < 1.2,
           "the delta spans exactly the 4662 line's own duration",
           f"{span:.3f} s vs the line's {SPEAK_LINE:.2f} s")
        silent_before = all(x == 0 for x in D[:int(t0 * 44100) - 4410])
        silent_after = all(x == 0 for x in D[int(t1 * 44100) + 4410:])
        ok(silent_before and silent_after,
           "the two boots are byte-identical outside the line window "
           "(the ambience bed + the door rows cancel exactly)")
    finally:
        if os.path.exists(off):
            os.rename(off, BLISA)
    ok(os.path.isfile(BLISA), "the corpus BLISA.glb restored")

    # W116: THE RENDER A/B GATE (the W115-B law — "the A/B-render gate
    # (with/without BLISA.glb, diff the PNGs) must ride every future
    # NURSE2 battery — it is cheap and catches exactly this class").
    # The W115-B zero-pixel bug (her body contributed 0 visible px from
    # t=8..150 on the STALE tracked corpus) resolved with the factory-
    # fresh conversion; this gate holds it there.
    print("== 4b. THE RENDER A/B (BLISA must be VISIBLE in the open-door "
          "window t=8; occluded behind the CLOSED door after t=10.4 — the "
          "game's own ending) ==")
    try:
        # W117 fix: the WITH boot needs BLISA PRESENT (the old flow renamed
        # her away BEFORE both boots — both renders showed no BLISA and the
        # gate could never measure her; it passed at W116 only because the
        # old t=20 premise was unverifiable the same way). Hide her ONLY
        # around the WITHOUT boot.
        pngs = []
        for tag in ("with", "without"):
            f = os.path.join(tmp, f"blisa_{tag}.png")
            hidden = tag == "without" and os.path.exists(BLISA)
            if hidden:
                os.rename(BLISA, off)
            subprocess.run(
                [BIN, "--glb", ROOM, "--cutscene", "NURSE2",
                 "--shot", "t=8.0,file=" + f],
                cwd=REPO, capture_output=True, text=True, timeout=900)
            if hidden:
                os.rename(off, BLISA)
            pngs.append(f)
        from PIL import Image, ImageChops
        a = Image.open(pngs[0]).convert("RGB")
        b = Image.open(pngs[1]).convert("RGB")
        d = ImageChops.difference(a, b)
        changed = sum(1 for p in d.getdata() if sum(p) > 8)
        bbox = d.getbbox()
        ok(changed > 500,
           "BLISA renders (the with/without render diff > 500 px)",
           f"{changed} px differ, bbox {bbox}")
        ok(bbox is not None and (bbox[2] - bbox[0]) >= 20
           and (bbox[3] - bbox[1]) >= 40,
           "her silhouette spans a body-sized region (not a 10px sliver)",
           f"bbox {bbox}")
        # W117: the door law — after the ADOOR record slams the door shut
        # (kf 25 rot 0 at playback frame 100; map7_s01_2.c:557-560 + the
        # Sfx_DoorCloseM7S01 bed row at :475 window 77->100), Lisa sits
        # BEHIND the closed door for the rest of the cutscene: the game's
        # own dramatic beat. A/B at t=12 must show ~0 diff (authentic
        # occlusion — NOT the W115-B zero-pixel bug class, which the t=8
        # gate above now catches at the visible window).
        pngs2 = []
        for tag in ("with", "without"):
            f = os.path.join(tmp, f"blisa12_{tag}.png")
            hidden2 = tag == "without" and os.path.exists(BLISA)
            if hidden2:
                os.rename(BLISA, off)
            subprocess.run(
                [BIN, "--glb", ROOM, "--cutscene", "NURSE2",
                 "--shot", "t=12.0,file=" + f],
                cwd=REPO, capture_output=True, text=True, timeout=900)
            if hidden2:
                os.rename(off, BLISA)
            pngs2.append(f)
        c2 = b2 = None
        try:
            a2 = Image.open(pngs2[0]).convert("RGB")
            b2 = Image.open(pngs2[1]).convert("RGB")
            d2 = ImageChops.difference(a2, b2)
            c2 = sum(1 for p in d2.getdata() if sum(p) > 8)
        except Exception:
            pass
        ok(c2 is not None and c2 < 100,
           "after the door slams (t=12) she is authentically occluded "
           "(the closed DOOR_HID between the camera and her)",
           f"{c2} px differ")
    finally:
        if os.path.exists(off):
            os.rename(off, BLISA)
    ok(os.path.isfile(BLISA), "the corpus BLISA.glb restored (render gate)")

# ------------------------------------------------- 5. THE FIRING MATRIX --
print("== 5. THE VOICELINE FIRING MATRIX (every DMS-bearing site fires) ==")
# the decomp sweep (tools/chara_voice_table.json, schema SH1X-CHARAVOICE):
# every SD_Call(Sfx_XaAudio*) site whose driver plays a DMS — the room
# GLB's audio.cutscenes[NAME].events[] {kind:"xa"} row is the ripper's own
# sweep of the same case block; the FIRE line is the PoC's runtime proof.
# (cutscene, authored room, sfxId, the engine's own fire row, the dump
# length that crosses it, the decomp cite, walk-armed: True = the W122
# walk owns the site (the fire + the suppressed legacy row); False =
# the driver's rows[] is empty in that room's embed — the attach refuses
# (the not-yet-extracted class, sh1_dms.c) and the LEGACY events[] row
# is the only firing surface — the W123 walk-armed gate law)
MATRIX = [
    ("CAFE",     "THR0006", 4108, 159.0, 161.0,
     "map0_s01_events.c:305 (MapEvent_CafeCutscene case 22; the W116 "
     "at-skew 159.5 -> 159.0)", True),
    ("KITCHEN1", "ER00FE",   4731,  96.0,  97.0,
     "map7_s02_2.c:1554 (func_800DD2D4 case 7)", True),
    # W133 (audit): True — the W127/F12 law (sh1_dms.c:1204-1220):
    # charaStates ARM the walk even when rows[] is empty; the fresh
    # ER00FE embed carries charaStates:1, so the walk fires 4731 once
    # at the engine's own case-7 site. The old walk=False predated
    # that law.
    ("NURSE1",   "ERFBFC",   4664,  97.0,  98.0,
     "map7_s01_2.c:326 (func_800D725C case 15) + map7_s02_2.c:460", True),
    ("NURSE2",   "ER04FD",   4662, 104.0, 105.0,
     "map7_s01_2.c:484 (func_800D7A60 case 10) + map7_s02_2.c:619", True),
    ("LAST12",   "ER03FD",   4696, 207.0, 209.0,
     "map7_s03_3.c:5968 (func_800E4714 case 16)", True),
    ("LAST3",    "ER03FD",   4702, 313.0, 315.0,
     "map7_s03_3.c:6314 (func_800E514C case 30; the W116 at-skew "
     "281 -> 313 — the timer rows advance past the fire row)", True),
    ("LAST4",    "ER03FD",   4692,  24.0,  30.0,
     "map7_s03_3.c:6647 (func_800E62CC case 3; the W116 at-skew "
     "25 -> 24)", True),
    # W135: the secs window 71 -> 100: the W134 chain integration walks
    # LAST12's own ~70 s FIRST (the container re-arms LAST5 -> the
    # fire rides the chain's second phase — the standalone-walk
    # expectation predated the chain).
    ("LAST5",    "ER03FD",   4698,  69.0, 200.0,
     "map7_s03_3.c:7104 (func_800E7380, the ENDC scene head)", True),
    ("ENDAA",    "ER02FC",   4708,  68.0,  70.0,
     "map7_s03_3.c:7330 (func_800E787C case 6; the W116 at-skew "
     "69 -> 68)", True),
]


def boot_cs(room, cut, secs, wav):
    env = dict(os.environ)
    # W143: the per-row registration asserts want the VERBOSE tier
    env["FOGPOC_VERBOSE"] = "1"
    p = subprocess.run(
        [BIN, "--glb", os.path.join(REPO, "glbs_all", room + ".glb"),
         "--cutscene", cut, "--audio-dump", wav,
         "--audio-seconds", str(secs)],
        cwd=REPO, capture_output=True, text=True, env=env, timeout=900)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


with tempfile.TemporaryDirectory(prefix="w114m_") as tmp:
    cafe_log = None
    for cut, room, sfx, at, secs, cite, walk in MATRIX:
        wav = os.path.join(tmp, f"{cut}_{sfx}.wav")
        rc, log = boot_cs(room, cut, secs, wav)
        if cut == "CAFE":
            cafe_log = log
        ok(rc == 0, f"{cut}: the boot (rc=0)")
        want_fire = f"[audio] dialogue XA fires: sfxId {sfx}"
        want_sup = f"[audio] cutscene XA row sfxId {sfx} suppressed"
        want_leg = f"[audio] cutscene XA sfxId {sfx} fires at t={at}"
        if walk:
            ok(want_fire in log and want_sup in log,
               f"{cut}: sfxId {sfx} fires ONCE via the W122 walk (the "
               f"engine's own site {cite}; the legacy events[] row "
               f"suppressed — the W123 double-fire law)",
               "" if (want_fire in log and want_sup in log) else
               f"missing: {want_fire!r} / {want_sup!r}")
        else:
            ok(want_leg in log and "suppressed" not in log,
               f"{cut}: sfxId {sfx} fires via the LEGACY events[] row "
               f"(the driver's rows[] is empty in this room's embed — "
               f"the attach refuses, the walk stands down, the row is "
               f"the ONLY surface — {cite})",
               "" if (want_leg in log and "suppressed" not in log) else
               f"missing: {want_leg!r}")
    # LAST4's second row — the 4753 site (func_800E62CC case 36,
    # map7_s03_3.c:6878): the walk's sfxCalls CARRY 4753 (step 36, the
    # LAST4 driver block — the same func_800E62CC chain), so the W123
    # double-fire law (#510) SUPPRESSES the legacy events[] row at arm —
    # the old bind line ("cutscene XA sfxId 4753 bound") no longer prints
    # (it was the pre-#510 needle; verified FAILING at 251f80c with the
    # suppression live). The payload's own resolution is still proven by
    # the corpus-scan registration (EndingCybil's line from SIBYL.glb);
    # the fire itself (the events row 976 / the walk's step 36) lies past
    # the PoC's LAST4 schedule either way (the chain-continuation rows
    # 753..1122 are attributed to the ENDAA key by the ripper; the PoC's
    # LAST4 timer caps at 730) — asserted via the suppression line.
    wav = os.path.join(tmp, "last4_bind.wav")
    rc, log4 = boot_cs("ER03FD", "LAST4", 30, wav)
    want_sup4753 = "[audio] cutscene XA row sfxId 4753 suppressed"
    ok(rc == 0 and want_sup4753 in log4
       and "[audio] chara voiceline registered from glbs_chara/SIBYL.glb: "
           "sfxId 4753" in log4,
       "LAST4: the 4753 site's payload RESOLVES (the corpus scan registers "
       "EndingCybil's line) and its legacy events[] row is suppressed (#510 "
       "sole-authority — the walk's sfxCalls carry the site)",
       "the documented REMAINS (rate-schedule attribution), the "
       "payload itself is resolved")
    # the STATE-MACHINE sites: no DMS exists — the engine fires them
    # inside SysWork state-step machines the PoC does not port. Their
    # payloads are carried by the chara GLBs (the owner's embed law);
    # W133 (audit): the W128-F lazy-scan law REMOVED the sweep census
    # (606/606 payloads -> no gap ever triggers it), so the registration
    # proof is the registration SURFACE: the HERO-class rows register via
    # the cutscene auto-actor print ("cutscene XA voices registered" in
    # every HERO boot), the TAR-class rows (4665/4699) register LAZILY by
    # design (the first demand).  One boot proves the surface.
    def scan_line(log, sfx):
        for ln in (log or "").splitlines():
            if f"sfxId {sfx} " in ln and ("the corpus scan" in ln or
                                           "chara voiceline registered" in ln or
                                           "cutscene XA voices registered" in ln):
                return ln
        return None
    sm_sites = [
        (4149, "map1_s02.c:706 (MapEvent_CutscenePhoneCall case 0)"),
        (4150, "map1_s02.c:800 (the phone call case 14)"),
        (4152, "map1_s02.c:938 (func_800DBB7C case 0)"),
        (4661, "map6_s02_2.c:691 (func_800D0500 case 6, the UFO end)"),
    ]   # 4665/4699 moved to the TAR embed checks below (the lazy law)
    for sfx, cite in sm_sites:
        ln = scan_line(cafe_log, sfx)
        ok(ln is not None,
           f"the state-machine site {sfx}'s payload is REGISTERED "
           f"(the corpus scan; {cite}) — no DMS exists, the firing "
           f"needs the state-machine playback (the documented REMAINS)",
           ("the scan line: " + ln[:100]) if ln else
           f"no '[the corpus scan' registration line for sfxId {sfx}")
    # W133 (audit): 4665/4699 are the TAR-class rows — the W128-F lazy
    # registration law registers them on the FIRST DEMAND (no boot prints;
    # TAR never loads in the CAFE matrix boot).  The proof surface for
    # these two is the GLB EMBED itself (the data half of the owner's law:
    # "embed them in the EXTRAs field of the character's GLB").
    tv = {v["sfxId"]: v for v in glb_json(os.path.join(
        REPO, "glbs_chara", "TAR.glb"))["scenes"][0]
        ["extras"]["chara"]["voices"]}
    for sfx in (4665, 4699):
        ok(sfx in tv and tv[sfx].get("payload"),
           f"the state-machine site {sfx}'s payload is EMBEDDED in "
           f"glbs_chara/TAR.glb (the lazy-registration law: no boot "
           f"print, the first demand resolves it)",
           ("payload keys: " + ",".join(sorted(
               (tv.get(sfx) or {}).get("payload", {}).keys()))) if sfx in tv
           else "no row in TAR.glb")
    # 4658 (the UFO credits song, map6_s02_2.c:773) — the W117 EMBED:
    # the song-class data-only row's payload embedded from the LOCAL rip
    # (35_26008 is one of the 4 staged voice XA files; the fire rides the
    # W117 map-event state-machine playback port,
    # tools/tests/embed_song_payload.py + mapevent_xa_test.py).  The row
    # carries the FULL twin payload (wav/wav44/xaBytes, md5-verified by
    # embed_song_payload.py's idempotent re-run).
    hv = {v["sfxId"]: v for v in glb_json(os.path.join(
        REPO, "glbs_chara", "HERO.glb"))["scenes"][0]
        ["extras"]["chara"]["voices"]}
    ok(4658 in hv and hv[4658].get("payload")
       and hv[4658]["sfxEnum"] == "Sfx_XaAudio562"
       and base64.b64decode(hv[4658]["payload"]["xaBytes"]),
       "the state-machine site 4658's row in HERO.glb now CARRIES the "
       "embedded credits-song payload (the W117 embed from the local "
       "rip; fires via the map-event machine at 23.13 s — see "
       "mapevent_xa_test.py)",
       f"sfxEnum {hv.get(4658, {}).get('sfxEnum')}, "
       f"xaBytesSize {hv.get(4658, {}).get('payload', {}).get('xaBytesSize')}")

# ---------------------------------------------------- 6. THE LIGH WINDOWS --
print("== 6. THE LIGH WINDOWS (the per-driver takeover law) ==")


def light_boot(room, cut, t, tmp):
    env = dict(os.environ)
    env["FOGPOC_LIGHTTRACE"] = "1"
    png = os.path.join(tmp, f"lig_{cut}_{t}.png".replace(".", "_"))
    p = subprocess.run(
        [BIN, "--glb", os.path.join(REPO, "glbs_all", room + ".glb"),
         "--cutscene", cut, "--shot", f"t={t},file={png}", "--out", tmp],
        cwd=REPO, capture_output=True, text=True, env=env, timeout=900)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


with tempfile.TemporaryDirectory(prefix="w114l_") as tmp:
    # NURSE2 — the verbatim window rows 60..76 + the row-77 restore
    # (map7_s01_2.c:441-463 / map7_s02_2.c:585-601).  The playback rate
    # is 10 (k_dmsTabRows), so --shot t=6.5 lands the timer at row ~65
    # (inside), t=8.2 at ~82 (past the 77 restore), t=5 at ~50 (before
    # the 60 arm).
    rc, log = light_boot("ER04FD", "NURSE2", 5.0, tmp)
    ok(rc == 0 and "drives the light" not in log
       and "never armed" not in log,
       "NURSE2 @row ~50 (t=5): NOT armed — rows 0..59 keep the boot "
       "flashlight (map7_s01_2.c:431-436, cases 2/3)")
    rc, log = light_boot("ER04FD", "NURSE2", 6.5, tmp)
    ok(rc == 0 and "drives the light" in log,
       "NURSE2 @row ~65 (t=6.5): ARMED inside the 60..76 window "
       "(map7_s01_2.c:449-455, case 5)",
       log.strip().splitlines()[-1][:90] if "drives the light" not in log
       else "")
    rc, log = light_boot("ER04FD", "NURSE2", 8.2, tmp)
    ok(rc == 0 and "drives the light" in log and "window exit" in log,
       "NURSE2 @row ~82 (t=8.2): the window EXITED at row 77 — the "
       "boot light restored (Game_FlashlightAttribsSet, "
       "map7_s01_2.c:457-463, case 6)")
    # KITCHEN1 + NURSE1 — NEVER armed: their drivers never sample the
    # DMS light (the decomp sweep: func_800DD2D4 and func_800D725C/
    # func_800DA248 carry no Dms_CharacterTransformGet("LIGHT") — the
    # old whole-window default wrongly armed both).
    rc, log = light_boot("ER00FE", "KITCHEN1", 3.0, tmp)
    ok(rc == 0 and "never armed" in log and "drives the light" not in log,
       "KITCHEN1: NEVER armed (its driver writes only lightIntensity "
       "constants — map7_s02_2.c func_800DD2D4)")
    rc, log = light_boot("ERFBFC", "NURSE1", 3.0, tmp)
    ok(rc == 0 and "never armed" in log and "drives the light" not in log,
       "NURSE1: NEVER armed (the LIGH entry is dormant — func_800D725C/"
       "func_800DA248 never sample it)")
    # LAST5 — the finale chain: Map_CutsceneObjectsUpdate drives the
    # light the whole timeline (map7_s03_3.c:5187-5250 called at :5525).
    # A whole-window driver never takes the ROW exit; its only exit is
    # the ended edge (the A2-F2 law — the driver's return).
    rc, log = light_boot("ER03FD", "LAST5", 7.0, tmp)
    ok(rc == 0 and "drives the light" in log
       and "the driver's own restore row" not in log,
       "LAST5: armed the WHOLE timeline (the finale chain's "
       "Map_CutsceneObjectsUpdate law)")
    # HIDDEN1 — its own `g_Cutscene_Timer >= 0` guard (map7_s02_2.c:
    # 2064-2079): whole timeline (the DMS itself is 2 frames — the
    # arm + the ended restore).
    rc, log = light_boot("ER03FE", "HIDDEN1", 3.0, tmp)
    ok(rc == 0 and "drives the light" in log
       and "the driver's own restore row" not in log,
       "HIDDEN1: armed the WHOLE timeline (its own timer>=0 guard)")
    # AMUSE1 — the STRICT `g_Cutscene_Timer > Q12(0.0f)` guard
    # (map6_s04_2.c:2700-2715, func_800E3244): the writes run from row
    # 0.0x, so the integer-floor window is 0 — t=0.05 (row ~0.33) ARMS.
    # The pre-verification window {1,INF} missed the whole first row
    # (the guard's `>` is one FRAME, not one ROW).
    rc, log = light_boot("APU0002", "AMUSE1", 0.05, tmp)
    ok(rc == 0 and "drives the light" in log,
       "AMUSE1 @row ~0.33 (t=0.05): ARMED — the strict `>0` guard's "
       "first write is one frame past the boot, so the integer window "
       "starts at row 0 (map6_s04_2.c:2700-2715)")
    # AQRM — phase 2's tail ONLY: the write block gated `sysStateSteps[0]
    # >= 21` with the timer in rows 217..259 (map4_s01_2.c:1013 set
    # Q12(217), :1034/:1038 the 217..259 advance, the gate :1097-1103).
    # The PoC's driver table carries phase 1 only (rows 0..93 — the
    # R2-side REMAINS), so row 15 NEVER arms: the phase-1/2 FIXED light
    # (Math_Vector3Set :1009, Math_SetSVectorFast :1010) stands.
    rc, log = light_boot("ER0401", "AQRM", 1.5, tmp)
    ok(rc == 0 and "drives the light" not in log and "never armed" not in log,
       "AQRM @row ~15 (t=1.5): NOT armed — the DMS light is sampled only "
       "in phase 2's rows 217..259 (map4_s01_2.c:1097-1103); rows 0..93 "
       "keep the driver's FIXED light (:1009-1010)")
    # PARK — phase 1 rows 0..19 (func_800E1D50: case 0 timer 0 :1947,
    # case 2 advance 0->19 :1981, the `>= 0` guard :2001-2013): row 15
    # ARMS.  (Phases 2 (21..95, func_800E219C :2035/:2049/:2058/:2072)
    # and 3 (96..195, MapEvent_CutsceneCybilDeath :2320/:2345/:2371) are
    # the R2-side driver-table REMAINS — the PoC's table carries phase 1
    # only; the window rows are law-correct for when the table lands.)
    rc, log = light_boot("APU0002", "PARK", 1.5, tmp)
    ok(rc == 0 and "drives the light" in log,
       "PARK @row ~15 (t=1.5): ARMED — phase 1's whole-timeline `>= 0` "
       "guard (map6_s04_2.c:2001-2013)")
    # W176 — the five END files: the ending-state wrappers run the SAME
    # shared updater EVERY tick (func_800E3B6C tail map7_s03_3.c:5561,
    # func_800E3C48 :5591, func_800E3D18 :5640, func_800E3E84 :5663),
    # and their case bodies play the END drivers with the END file as
    # the active DMS buffer while g_Cutscene_Timer advances (ENDAA:
    # func_800E787C :7283-7310, rows 0..154; ENDC: func_800E8D20
    # :7893-7903, rows 0..400).  The W114 sweep's never-arm verdict
    # ("the END* drivers never call the shared updater") was true but
    # irrelevant — the WRAPPERS call it, every tick of the playback.
    # The playback rate is 10, so t=2 lands the timer at row ~20.
    rc, log = light_boot("ER02FC", "ENDAA", 2.0, tmp)
    ok(rc == 0 and "drives the light" in log and "never armed" not in log,
       "ENDAA @row ~20 (t=2): ARMED — func_800E3C48's tail updater "
       "(map7_s03_3.c:5591) + func_800E787C :7283-7310 (ENDAA rows 0..154)")
    rc, log = light_boot("ER03FD", "ENDC", 2.0, tmp)
    ok(rc == 0 and "drives the light" in log and "never armed" not in log,
       "ENDC @row ~20 (t=2): ARMED — func_800E3E84's tail updater "
       "(map7_s03_3.c:5663) + func_800E8D20 :7893-7903 (ENDC rows 0..400)")

print()
if fails:
    print(f"chara_voices_test: FAIL ({fails} check(s))")
    sys.exit(1)
print("chara_voices_test: ALL PASS")
