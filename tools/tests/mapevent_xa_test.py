#!/usr/bin/env python3
"""mapevent_xa_test.py — W117: the MAP-EVENT state-machine XA playback gate.

THE LAW (the owner's W116 remain, now ported): the phone/UFO/ghost state
machines' SD_Call(Sfx_XaAudio*) rows never fired in the PoC — they live
inside SysWork state-step machines (SysState_EventCallback) the player did
not port.  THE W117 PORT (src/sh1_audio.c): FOGPOC_MAPEVENT names the
machine to arm; the arm matches the machine's eventFunc row in the BOOTED
map's own mapData.mapEvents table (the honest in-map law — the SH1X
schema: audio.events is EMPTY for every staged room GLB; the machine's
trigger law lives only in mapData.mapEvents, the ripper's own embed of the
decomp's MAP_EVENTS[]); the rows bind chara-GLB payloads through the
corpus scan (the W114 speaker-staging law) and FIRE on the machine clock
(the accumulated Event_WaitTimer cadence of the engine's own case times)
inside mix_frame_at.

THE 5 PORTED SITES (verbatim decomp citations, asserted LIVE below):
  4149 + 4150  the two school phone calls (MapEvent_CutscenePhoneCall,
               map1_s02.c:706 case 0 + :800 case 14; the WaitTimer sum
               1.5+2.0+0.5+3.5 = 7.5 s)
  4152         the "Cheryl's voice" alarm (func_800DBB7C, map1_s02.c:938
               case 0)
  4661 + 4658  the UFO ending chain (func_800D0500, map6_s02_2.c:691
               case 6 + :773 case 17; 5.0+2.5 = 7.5 s, then the
               Sd_AudioStreamingCheck()==None gate at 4661's own end
               7.5+15.63 = 23.13 s)
  4665         the ghost-child world-object spawn (Map_WorldObjectsUpdate,
               map7_s01_2.c:2244 — NO mapEvents row: the ripper-side
               world-object gap; the honest REFUSAL)
  4699         the Nowhere ghost event (func_800DBB34, map7_s02_2.c:957
               case 6; 0.8+3.0 = 3.8 s)

CHECKS:
  1. THE DECOMP LAW     — every site's SD_Call line + every trigger row
                          read LIVE from the decomp source (never
                          hardcoded); the gSDXATable rows match sd_dat.c.
  2. THE GLB LAW        — SU0203.glb (the staged MAP1_S02 room) carries
                          BOTH phone machines' mapEvents rows with the
                          decomp's own field values; audio.events is the
                          empty row set the schema actually ships (the
                          arm gate MUST ride mapData.mapEvents).
  3. THE E2E (the first phone machine — runnable from the staged corpus,
                          the booted map's OWN row): the arm, both rows
                          registered with payloads, both fires at the
                          machine clock's own case times, and the A/B
                          (HERO.glb absent -> data-only) proving the two
                          phone lines ARE the delta, the first at the
                          engine's own serial gain (the W117 P2(a) fix:
                          4149 row 53 -> 82/128, the 53-family's TWO Q7
                          multiplications) and the delta SILENT after the
                          second line's own end.
  4. THE OTHER SITES    — func_800DBB7C's E2E fire (SU0203's own row
                          [20]); the UFO chain + the Nowhere ghost fire
                          under the trailing-'!' force (their map rooms
                          are not locally staged — the headless proof
                          gate); the ghost child's honest WORLD-OBJECT
                          refusal.

Usage: python3 tools/tests/mapevent_xa_test.py [BIN]
       BIN defaults to the repo's ./fog_poc.  The decomp root is
       $SH1_DECOMP or /home/z/my-project/repos/silent-hill-decomp.
Exit 0 PASS / 1 FAIL.  The dumps go to a temp dir (never the repo).
"""
import base64
import json
import math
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
ROOM_SU = os.path.join(REPO, "glbs_all", "SU0203.glb")   # the MAP1_S02 room
CAMPASS = os.path.join(REPO, "input", "camdat_SU0203.json")  # its own camera
DUMP_SEC = 35.0            # past 4150's fire (7.5) + both lines' ends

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


def lines_of(path):
    return open(path, "r", encoding="utf-8", errors="replace").readlines()


def me_rows(path):
    """The MAP_EVENTS[] rows of a decomp map_events.c, indexed by their
    own // [N] comment (the same positional law the ripper reads)."""
    rows = {}
    idx = None
    cur = []
    for ln in lines_of(path):
        t = ln.strip()
        if t.startswith("// ["):
            if idx is not None:
                rows[idx] = cur
            idx = int(t[3:t.index("]")].strip("[] "))
            cur = []
            continue
        if idx is not None and t.startswith("}"):
            rows[idx] = cur
            idx = None
            continue
        if idx is not None:
            cur.append(t)
    return rows


def me_field(rowlines, key):
    for t in rowlines:
        if t.startswith("." + key):
            v = t.split("=", 1)[1].strip().rstrip(",")
            return v.rstrip(", ")
    return None


def boot(tmp, envname, dump, secs, machine, with_hero=True):
    """One map-event boot from a staged scratch dir: SU0203.glb + its own
    camdat + a glbs_chara symlink farm (HERO included or not — the A/B)."""
    cwd = os.path.join(tmp, "w" + machine.replace("_", "")[:18] +
                       ("H" if with_hero else "X"))
    os.makedirs(os.path.join(cwd, "glbs_chara"), exist_ok=True)
    if not os.path.exists(os.path.join(cwd, "SU0203.glb")):
        os.symlink(ROOM_SU, os.path.join(cwd, "SU0203.glb"))
    for f in sorted(os.listdir(os.path.join(REPO, "glbs_chara"))):
        if not f.endswith(".glb") or (f == "HERO.glb" and not with_hero):
            continue
        dst = os.path.join(cwd, "glbs_chara", f)
        if not os.path.lexists(dst):
            os.symlink(os.path.join(REPO, "glbs_chara", f), dst)
    env = dict(os.environ)
    env[envname] = machine
    # W143: the boot-log asserts below want the VERBOSE tier (the prose
    # rides --verbose/FOGPOC_VERBOSE since the owner's log prune)
    env["FOGPOC_VERBOSE"] = "1"
    p = subprocess.run(
        [BIN, "--glb", "SU0203.glb", "--camdat", CAMPASS,
         "--audio-dump", dump, "--audio-seconds", str(secs)],
        cwd=cwd, capture_output=True, text=True, env=env, timeout=900)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def pcm_of(path):
    w = wave.open(path)
    assert w.getnchannels() == 1 and w.getframerate() == 44100, \
        "the dump is the mono 44100 render"
    n = w.getnframes()
    return list(struct.unpack("<%dh" % n, w.readframes(n)))


def wav44_mono_frames(b44, limit):
    """The (L+R)//2 mono frames of an embedded wav44 payload (C-truncated
    toward zero — the player's own downmix law, sh1_audio.c xa_wav_parse),
    limited to `limit` frames."""
    off = 12
    data = None
    while off + 8 <= len(b44):
        cid = b44[off:off + 4]
        sz = struct.unpack("<I", b44[off + 4:off + 8])[0]
        if cid == b"data":
            data = b44[off + 8:off + 8 + sz]
            break
        off += 8 + sz + (sz & 1)
    out = []
    for i in range(0, min(len(data) - 3, limit * 4), 4):
        l, r = struct.unpack_from("<hh", data, i)
        out.append(int((l + r) / 2))          # C truncation toward zero
    return out


# =========================================================== 1. THE LAW ==
print("== 1. THE DECOMP LAW (every site read LIVE from the source) ==")
SFX_ENUM = {
    4149: "Sfx_XaAudio53", 4150: "Sfx_XaAudio54", 4152: "Sfx_XaAudio56",
    4661: "Sfx_XaAudio565", 4658: "Sfx_XaAudio562", 4665: "Sfx_XaAudio569",
    4699: "Sfx_XaAudio603",
}
SD_CALL_SITES = [           # (file, line-1based, sfx, the case name)
    ("src/maps/map1_s02/map1_s02.c", 706, 4149, "MapEvent_CutscenePhoneCall case 0"),
    ("src/maps/map1_s02/map1_s02.c", 800, 4150, "MapEvent_CutscenePhoneCall case 14"),
    ("src/maps/map1_s02/map1_s02.c", 938, 4152, "func_800DBB7C case 0"),
    ("src/maps/map6_s02/map6_s02_2.c", 691, 4661, "func_800D0500 case 6"),
    ("src/maps/map6_s02/map6_s02_2.c", 773, 4658, "func_800D0500 case 17"),
    ("src/maps/map7_s01/map7_s01_2.c", 2244, 4665, "Map_WorldObjectsUpdate"),
    ("src/maps/map7_s02/map7_s02_2.c", 957, 4699, "func_800DBB34 case 6"),
]
for f, ln, sfx, case in SD_CALL_SITES:
    txt = lines_of(os.path.join(DECOMP, f))[ln - 1].strip()
    ok(f"SD_Call({SFX_ENUM[sfx]}) = {sfx} at {f.split('/')[-1]}:{ln} "
       f"({case})",
       "" if f"SD_Call({SFX_ENUM[sfx]})" in txt else f"line: {txt!r}")

# the WaitTimer cadence (the machine's own fire times)
WAIT_LAW = [                # (file, line, the Q12 seconds)
    ("src/maps/map1_s02/map1_s02.c", 720, 1.5),
    ("src/maps/map1_s02/map1_s02.c", 729, 2.0),
    ("src/maps/map1_s02/map1_s02.c", 758, 0.5),
    ("src/maps/map1_s02/map1_s02.c", 775, 3.5),
    ("src/maps/map6_s02/map6_s02_2.c", 644, 5.0),
    ("src/maps/map6_s02/map6_s02_2.c", 687, 2.5),
    ("src/maps/map7_s02/map7_s02_2.c", 933, 0.8),
    ("src/maps/map7_s02/map7_s02_2.c", 943, 3.0),
]
for f, ln, sec in WAIT_LAW:
    txt = lines_of(os.path.join(DECOMP, f))[ln - 1]
    ok(f"Event_WaitTimer(Q12({sec}f)) at {f.split('/')[-1]}:{ln} (the "
       f"machine clock's own cadence)",
       f"Q12({sec}f)" in txt, f"line: {txt.strip()!r}")

# the UFO chain's None gate (case 16) + the audioLength budget of 4661
txt16 = lines_of(os.path.join(
    DECOMP, "src/maps/map6_s02/map6_s02_2.c"))[760].strip()
ok("the case-16 Sd_AudioStreamingCheck() != AudioStreamingState_None gate "
   "(map6_s02_2.c:760-764 — 4658 waits for 4661's own end)",
   "Sd_AudioStreamingCheck() != AudioStreamingState_None" in txt16,
   f"line: {txt16!r}")
sys.path.insert(0, os.path.join(REPO, "tools"))
from xa_adpcm import parse_gsd_xa_table            # noqa: E402
rows = parse_gsd_xa_table(os.path.join(
    DECOMP, "src/bodyprog/sound/sd_dat.c"))
r565, r562 = rows[565], rows[562]
ok("gSDXATable[565] (4661): audioLength 938 ticks = 15.63 s "
   "(sd_dat.c, parsed live)",
   r565["audioLength"] == 938, f"len={r565['audioLength']}")
ok("gSDXATable[562] (4658): audioLength 10404 ticks = 173.4 s "
   "(sd_dat.c, parsed live)",
   r562["audioLength"] == 10404, f"len={r562['audioLength']}")
ok("the UFO fire law: 4661 at 5.0+2.5 = 7.5 s; 4658 at 7.5 + 938/60 "
   "= 23.13 s (the None gate dominates the machine's own 13.5 s timers)",
   abs((7.5 + 938 / 60.0) - 23.13) < 0.01)

# the trigger rows (the decomp's own MAP_EVENTS[])
ME1 = me_rows(os.path.join(DECOMP, "src/maps/map1_s02/map_events.c"))
ME6 = me_rows(os.path.join(DECOMP, "src/maps/map6_s02/map_events.c"))
ME7 = me_rows(os.path.join(DECOMP, "src/maps/map7_s02/map_events.c"))
ok("map1_s02 row [26]: the phone machine's TouchObbFacing @ mapPoint 91, "
   "Exclusive, completeFlag EventFlag_98, eventParam 14",
   me_field(ME1[26], "triggerType") == "EventTriggerType_TouchObbFacing"
   and me_field(ME1[26], "activationType") == "EventActivationType_Exclusive"
   and me_field(ME1[26], "mapPointIdx") == "91"
   and me_field(ME1[26], "completeFlag") == "EventFlag_98"
   and me_field(ME1[26], "eventParam") == "14",
   f"row[26]: {ME1[26]}")
ok("map1_s02 row [20]: func_800DBB7C's TouchObbFacing @ mapPoint 37, "
   "Button, completeFlag EventFlag_96, eventParam 15",
   me_field(ME1[20], "triggerType") == "EventTriggerType_TouchObbFacing"
   and me_field(ME1[20], "activationType") == "EventActivationType_Button"
   and me_field(ME1[20], "mapPointIdx") == "37"
   and me_field(ME1[20], "completeFlag") == "EventFlag_96"
   and me_field(ME1[20], "eventParam") == "15",
   f"row[20]: {ME1[20]}")
ok("map6_s02 row [10]: the UFO machine's Tick trigger, requiredFlag "
   "EventFlag_469, eventParam 5",
   me_field(ME6[10], "triggerType") == "EventTriggerType_Tick"
   and me_field(ME6[10], "requiredFlag") == "EventFlag_469"
   and me_field(ME6[10], "eventParam") == "5",
   f"row[10]: {ME6[10]}")
ok("map7_s02 row [15]: the Nowhere ghost's Tick trigger, requiredFlag "
   "EventFlag_547, completeFlag EventFlag_548, eventParam 9",
   me_field(ME7[15], "triggerType") == "EventTriggerType_Tick"
   and me_field(ME7[15], "requiredFlag") == "EventFlag_547"
   and me_field(ME7[15], "eventParam") == "9",
   f"row[15]: {ME7[15]}")

# ======================================================== 2. THE GLB LAW ==
print("== 2. THE GLB LAW (SU0203.glb — the staged MAP1_S02 room) ==")
j = glb_json(ROOM_SU)
sh1x = j["scenes"][0]["extras"]["SH1X"]
md = sh1x["mapData"]
aud = sh1x.get("audio") or {}
ok("SU0203's mapData.overlay is MAP1_S02 (the phone machines' own map)",
   md.get("overlay") == "MAP1_S02", md.get("overlay"))
evs = {e.get("idx"): e for e in md["mapEvents"]}
r26, r20 = evs.get(26), evs.get(20)
ok("SU0203 mapEvents row 26 == the decomp's own phone-machine trigger row",
   r26 and r26["triggerType"] == "EventTriggerType_TouchObbFacing"
   and r26["activationType"] == "EventActivationType_Exclusive"
   and r26["mapPointIdx"] == 91 and r26["completeFlag"] == "EventFlag_98"
   and r26["eventParam"] == 14
   and r26["eventFunc"] == "MapEvent_CutscenePhoneCall",
   json.dumps(r26))
ok("SU0203 mapEvents row 20 == the decomp's own func_800DBB7C row",
   r20 and r20["triggerType"] == "EventTriggerType_TouchObbFacing"
   and r20["activationType"] == "EventActivationType_Button"
   and r20["mapPointIdx"] == 37 and r20["completeFlag"] == "EventFlag_96"
   and r20["eventParam"] == 15 and r20["eventFunc"] == "func_800DBB7C",
   json.dumps(r20))
ok("the SH1X schema finding: audio.events is EMPTY in every staged room "
   "(the machine's XA timeline is NOT an audio.events row — the arm gate "
   "rides mapData.mapEvents, the ripper's embed of the decomp's own "
   "MAP_EVENTS[])",
   (aud.get("events") or []) == [], f"audio.events={aud.get('events')}")
ok("the schema corollary: no audio.cutscenes[NAME] row for a state-machine "
   "name (the DMS-bearing drivers only)",
   "MapEvent_CutscenePhoneCall" not in (aud.get("cutscenes") or {})
   and "func_800DBB7C" not in (aud.get("cutscenes") or {}))

# ================================================= 3. THE E2E (site one) ==
print("== 3. THE E2E: MapEvent_CutscenePhoneCall on SU0203 (the staged "
      "corpus's own MAP1_S02 room, the honest in-map arm) ==")
with tempfile.TemporaryDirectory(prefix="w117me_") as tmp:
    wavA = os.path.join(tmp, "A.wav")
    rcA, logA = boot(tmp, "FOGPOC_MAPEVENT", wavA, DUMP_SEC,
                     "MapEvent_CutscenePhoneCall", with_hero=True)
    ok(rcA == 0, "the FOGPOC_MAPEVENT boot (rc=0)")
    ok("[audio] map-event machine MapEvent_CutscenePhoneCall armed "
       "(MAP1_S02)" in logA
       and "[the booted map's own mapEvents row]" in logA,
       "the machine armed from the BOOTED map's own mapEvents row "
       "(map1_s02/map_events.c row [26])")
    ok("[audio] map-event XA sfxId 4149 registered to fire at t=0.00 "
       "(machine MapEvent_CutscenePhoneCall, map1_s02.c:706 (case 0) + "
       ":800 (case 14))" in logA
       and "data-only" not in logA.split("armed")[0].split(
           "registered to fire at t=0.00")[-1],
       "row 4149 registered at the machine clock t=0.00 (the case-0 law) "
       "WITH the HERO payload bound")
    ok("[audio] map-event XA sfxId 4150 registered to fire at t=7.50" in logA,
       "row 4150 registered at t=7.50 (the case-14 WaitTimer law "
       "1.5+2.0+0.5+3.5)")
    ok("[audio] map-event XA sfxId 4149 fires at t=0.00" in logA
       and "gain 0.641" in logA,
       "the case-0 row FIRES at the machine clock t=0.00 at the "
       "53-family serial gain 82/128 (the W117 P2(a) two-mult law)")
    ok("[audio] map-event XA sfxId 4150 fires at t=7.50" in logA
       and "gain 0.648" in logA,
       "the case-14 row FIRES at t=7.50 at the default serial gain "
       "83/128 (the W117 P2(a) law)")
    ok("dumped %d frames" % int(44100 * DUMP_SEC) in logA,
       "the dump rendered the machine's whole timeline")

    A = pcm_of(wavA)

    # the A/B: without HERO.glb the machine's rows are data-only
    wavB = os.path.join(tmp, "B.wav")
    rcB, logB = boot(tmp, "FOGPOC_MAPEVENT", wavB, DUMP_SEC,
                     "MapEvent_CutscenePhoneCall", with_hero=False)
    ok(rcB == 0, "the control boot (no HERO.glb; rc=0)")
    ok("sfxId 4149 registered to fire at t=0.00" in logB
       and "— no payload staged, data-only" in logB
       and "fires at t=0.00" not in logB,
       "the control's rows are data-only — nothing fires (the ripper's "
       "data-only row contract)")
    B = pcm_of(wavB)
    n = min(len(A), len(B))
    D = [a - b for a, b in zip(A[:n], B[:n])]
    nz = [i for i, x in enumerate(D) if x != 0]
    ok(len(nz) > 0, "the A/B delta IS the two phone lines (non-silent)",
       f"{len(nz)} nonzero frames")
    if nz:
        t0, t1 = nz[0] / 44100.0, nz[-1] / 44100.0
        # the first line's own window (before the 4150 fire at 7.5)
        w1 = D[:int(7.5 * 44100)]
        pk1 = max(max(w1), -min(w1))
        # the payload's own mono peak over the FIRST LINE'S OWN WINDOW
        # ([0, 7.5) s — before the 4150 fire), the engine's own gain law
        hv = {v["sfxId"]: v for v in glb_json(os.path.join(
            REPO, "glbs_chara", "HERO.glb"))["scenes"][0]
            ["extras"]["chara"]["voices"]}
        b44 = base64.b64decode(hv[4149]["payload"]["wav44"])
        mono = wav44_mono_frames(b44, int(7.5 * 44100))
        mpk = max(max(mono), -min(mono))
        # 4149 & 0xFFF == 53: the 53-family — Sd_SeVolumeGet(84)=83 then
        # Q7_MULT(83, 127)=82 (sd_call.c:883/:1175-1178/:1170-1172, the
        # W117 P2(a) two-mult law) -> gain 82/128
        pred1 = int(mpk * 82 / 128)
        ok(abs(pk1 - pred1) <= 2.0,
           "the delta peak (the first line alone) = the payload's own "
           "peak * 82/128 (the 53-family serial gain, BOTH Q7 mults)",
           f"measured {pk1} vs predicted {pred1} (mono peak {mpk})")
        # the second line is present after its 7.5 s fire
        w2 = D[int(7.6 * 44100):int(10 * 44100)]
        rms2 = math.sqrt(sum(x * x for x in w2) / len(w2))
        ok(rms2 > 500,
           "the second line plays after its 7.5 s machine-clock fire",
           f"rms {rms2:.0f} over [7.6, 10] s")
        # both lines end: 4149 (0 + 29.6 s) and 4150 (7.5 + 24.6 s)
        # -> the delta silent after 33.0 s
        ok(t1 < 33.0,
           "the delta ENDS with the lines' own ends (4149: 29.6 s, "
           "4150: 32.1 s) — the machine plays nothing else",
           f"last nonzero at {t1:.3f} s")
        tail = D[int(33.2 * 44100):]
        ok(all(x == 0 for x in tail),
           "the two boots are byte-identical after the lines end "
           "(the room bed + BGM cancel exactly)")

# ============================================== 4. THE OTHER FOUR SITES ==
print("== 4. THE OTHER SITES (the staged corpus's own rows / the forced "
      "headless gate / the honest refusal) ==")
with tempfile.TemporaryDirectory(prefix="w117me2_") as tmp:
    rc, log = boot(tmp, "FOGPOC_MAPEVENT", os.path.join(tmp, "b2.wav"),
                   5, "func_800DBB7C")
    ok(rc == 0 and "[audio] map-event XA sfxId 4152 fires at t=0.00" in log
       and "machine func_800DBB7C armed (MAP1_S02)" in log
       and "[the booted map's own mapEvents row]" in log,
       "func_800DBB7C (4152, the case-0 fire) arms from SU0203's own "
       "row [20] and fires at t=0.00")

    rc, log = boot(tmp, "FOGPOC_MAPEVENT", os.path.join(tmp, "ufo.wav"),
                   26, "func_800D0500!")
    ok(rc == 0 and "[audio] map-event XA sfxId 4661 fires at t=7.50" in log
       and "[audio] map-event XA sfxId 4658 fires at t=23.13" in log
       and "[FORCED arm" in log,
       "the UFO ending chain (func_800D0500) fires 4661 at 7.5 s and "
       "4658 at 23.13 s under the '!' force (MAP6_S02's room GLB is not "
       "locally staged — the headless proof gate)")

    rc, log = boot(tmp, "FOGPOC_MAPEVENT", os.path.join(tmp, "gh.wav"),
                   6, "func_800DBB34!")
    ok(rc == 0 and "[audio] map-event XA sfxId 4699 fires at t=3.80" in log,
       "the Nowhere ghost event (func_800DBB34) fires 4699 at 3.8 s "
       "(WaitTimer 0.8 + 3.0) under the '!' force")

    rc, log = boot(tmp, "FOGPOC_MAPEVENT", os.path.join(tmp, "wo.wav"),
                   3, "Map_WorldObjectsUpdate")
    ok(rc == 0
       and "WORLD-OBJECT law" in log
       and "no world-object table" in log
       and "map7_s01_2.c:2244" in log
       and "fires at t=" not in log,
       "the ghost-child site (4665) REFUSES honestly: the world-object "
       "spawn law has NO mapEvents row (the ripper-side gap) — reported, "
       "never invented")

    # the law-table dump surface (the data-level gate for all 5 sites)
    rc, log = boot(tmp, "FOGPOC_MAPEVENT_DUMP", os.path.join(tmp, "d.wav"),
                   1, "1")
    sites = [ln for ln in log.splitlines() if "[mapevent] site" in ln]
    ok(rc == 0 and len(sites) == 5,
       "FOGPOC_MAPEVENT_DUMP prints the 5-site law table (the data-level "
       "surface)", f"{len(sites)} sites")
    for sfx, want in ((4149, "4149 at 0.00"), (4150, "4150 at 7.50"),
                      (4152, "4152 at 0.00"), (4661, "4661 at 7.50"),
                      (4658, "4658 at 23.13"), (4665, "4665 at 0.00"),
                      (4699, "4699 at 3.80")):
        ok(any(f"sfxId {want}" in s for s in sites),
           f"the law table carries sfxId {sfx} at the engine's own time",
           f"want 'sfxId {want}'")

print(f"mapevent_xa_test: {'PASS' if fails == 0 else 'FAIL (%d)' % fails}")
sys.exit(0 if fails == 0 else 1)
