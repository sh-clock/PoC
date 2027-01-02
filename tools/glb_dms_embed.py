#!/usr/bin/env python3
"""glb_dms_embed.py — W114-R2: the DMS bytes + the DMS driver tables INTO
the room GLBs (the owner's law, verbatim):

    "the DMS bytes into the room GLBs (the room GLB = the only file for
     its cutscenes — the law's room half)"  +  "The DMS cutscene driver
     tables as GLB extras."

For every room that owns DMS cutscenes (the 44-file input/anim/*.DMS
corpus -> the authored rooms), this post-processor embeds into that
room's GLB (scenes[0].extras.SH1X):

  SH1X.cutscenes.<NAME>.dmsBytes  — base64 of the byte-exact
                                     input/anim/<NAME>.DMS rip copy
        .dmsSize                   — the payload byte count
        .dmsSha256                 — the payload digest (embed-time
                                     integrity; the C loader checks
                                     dmsSize, the test re-checks sha)
        .law                       — the decomp citation of the engine's
                                     own DMS load path (the row's boot
                                     site: Fs_QueueStartRead(FILE_ANIM_
                                     <NAME>_DMS, FS_BUFFER_n) + Dms_
                                     HeaderFixOffsets, dms.c:16)
  SH1X.cutscenes.<NAME>.driver    — the driver table rows for the
                                     cutscene from the gen_cutscene_
                                     drivers output (what it emits:
                                     src/sh1_dms_dr_tab.h — the
                                     decomp-proven per-step timer laws
                                     of tools/room_cutscene_table.json,
                                     the anim-status rows of tools/
                                     cutscene_anim_status.json, and the
                                     map-ANM name/base): rows[]
                                     {fromQ12,rateQ12,capQ12} in
                                     state-machine order (consecutive
                                     duplicates collapsed), anims[]
                                     {atQ12,status} timer-sorted
                                     (-1 = UNRESOLVED), mapAnm {name,
                                     baseKf}. A fresh consumer can
                                     drive the cutscene with ONLY the
                                     GLB (the PoC player reads it
                                     GLB-first in sh1_dms.c; the
                                     compiled table is the fallback).

The DMS -> ROOM mapping is the W93-D law package_release.sh derives at
package time (the RUN_CUTSCENES rule): the overlay -> the dominant area
tag of its bound rooms (tools/room_env_table.json); the DMS's own
camera POSITION extent midpoint -> the 40 m cell (terrain.h CHUNK_SIZE /
world_map.c ConvertHexToS8); room = tag + cell hex. OPEN.DMS ->
THRFF03 (MapEvent_CutsceneOpening's map0_s00 cell (-1,3)), CAFE.DMS ->
THR0006, ... 28 rooms over the 44 files.

The BIN chunk is NEVER touched (the write recomputes only the GLB
lengths + the JSON chunk; BIN byte-identical, md5-proven). The write is
temp+rename and validates AFTER the swap: re-parse, walk-diff the JSON
(only /scenes[0]/extras/SH1X/cutscenes paths may differ), md5 the BIN,
and re-decode every dmsBytes against the rip file. Idempotent: a second
run replaces the block with byte-identical output.

Usage:
  python3 tools/glb_dms_embed.py                 # the whole 28-room corpus
  python3 tools/glb_dms_embed.py --rooms THRFF03,THR0006
  python3 tools/glb_dms_embed.py --dry-run       # report, no write
  python3 tools/glb_dms_embed.py --glb-dir glbs_all   (default)
Exit 0 = all rooms embedded + verified; 1 = any refusal.
"""
import base64
import collections
import hashlib
import json
import logging
import math
import os
import struct
import sys

log = logging.getLogger("glb_dms_embed")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANIM = os.path.join(ROOT, "input", "anim")
CUT_TABLE = os.path.join(ROOT, "tools", "room_cutscene_table.json")
ENV_TABLE = os.path.join(ROOT, "tools", "room_env_table.json")
DR_TAB_H = os.path.join(ROOT, "src", "sh1_dms_dr_tab.h")
SEM_JSON = os.path.join(ROOT, "tools", "driver_semantics.json")

GLTF_MAGIC = 0x46546C67           # b'glTF'
CHUNK_JSON = 0x4E4F534A           # b'JSON'
CHUNK_BIN = 0x004E4942            # b'BIN\0'

LAW_TMPL = ("the room GLB is the only file for its cutscenes (the owner's "
            "W113/W114 law). The engine loads this DMS from the disc ANIM "
            "folder into the driver's own buffer at {boot} (file index "
            "FILE_ANIM_{NAME}_DMS = {fileIdx}, include/main/file_enum.USA"
            ".inc), then relocates it in place with Dms_HeaderFixOffsets "
            "(src/bodyprog/chara/dms.c:16); the PoC embeds the byte-exact "
            "rip copy of input/anim/{NAME}.DMS here and src/sh1_dms.c "
            "reads it GLB-FIRST (the loose copy is the fallback only).")
DRIVER_LAW = ("the DMS cutscene driver table as GLB extras (W114-R2). "
              "rows = the tools/gen_cutscene_drivers.py output for this "
              "file (src/sh1_dms_dr_tab.h): the decomp-proven per-step "
              "timer laws of tools/room_cutscene_table.json "
              "(Event_CutsceneTimerAdvance + the inline MIN/add idioms, "
              "consecutive duplicates collapsed, Q12; the walk: floor "
              "clamp-up, advance, cap, autoAdvance on the next tick). "
              "anims = the SetState anim-status schedule (tools/"
              "cutscene_anim_status.json; status -1 = UNRESOLVED, the "
              "engine's no-row-matching write-nothing law). mapAnm = the "
              "file's headerless map ANM name/baseKf. A fresh consumer "
              "drives the cutscene with only the GLB; the PoC player "
              "reads this GLB-first (sh1_dms_driver_attach), the "
              "compiled k_dmsTabFiles is the fallback.")
OPEN_DRIVER_LAW = DRIVER_LAW + (" OPEN keeps the PoC player's own "
                                "compiled full driver (sh1_dms.c's "
                                "s_openDriver: the W99 map-message "
                                "sub-machine + the terminal holds — the "
                                "driver's own CODE, not table data); the "
                                "rows embedded here are the same rate "
                                "law for a fresh consumer.")

# W122-A3: the driver-SEMANTICS law text (the pinned schema extension's
# provenance — carried into every GLB so a fresh consumer knows exactly
# what each row means and where it came from).
SEM_LAW = ("the W122 driver-semantics data (tools/gen_driver_semantics."
            "py -> tools/driver_semantics.json; the decomp sweep of this "
            "file's driver function(s) + the overlay-BIN reads). LAW: "
            "Event_DisplayMapMsgWithAudio(msgIdx, &audioIdx, audioCmds) "
            "displays the message and BLOCKS the state step (events_util."
            "c:564-580); every FINISHED message page fires the NEXT "
            "audioCmds[] XA voice-line (SD_Call(audioCmds[audioIdx]), "
            "audioIdx += 1) and the audioIdx starts at 0 (the driver's "
            "case-0 reset — e.g. map7_s01_2.c:233); a SelectEntry0 "
            "advances the step. audioCmds = the overlay BIN's u16 array "
            "at (symbol VA - 0x800C9578) (the W120 overlay-base law; the "
            "length by the precedence law: in-source literal > USA sym "
            "size > JAP sym gap > the gSDXATable range). msg text = the "
            "overlay's MAP_MESSAGES table read from the same BIN. "
            "charaStates = Event_CharaAnimCmdExecute(SetState, ...). "
            "spawns = Chara_Spawn/Chara_Load/Chara_FsImageCalc rows "
            "(x/z/angle in q19_12/q3_12 ints, C-faithful Q12). waits = "
            "Event_WaitTimer rows (seconds = the raw Q12 int; secondsF = "
            "the float twin). EMISSION CHOICE for the direct SD_Call "
            "sites: they are the dedicated sfxCalls[] rows (step/sfxId/"
            "sfxEnum/cite) — NOT msgs[] rows — so msgs[] stays strictly "
            "the Event_DisplayMapMsgWithAudio sites (a sfxCall is a ONE-"
            "shot at that step, not a message-gated audioCmds walk). "
            "steps: the driver case number; -1 = the default clause; -2 = "
            "before the switch. The plain Event_DisplayMapMsg sites (no "
            "audio) ride as msgs[] rows with audioCmds: [] + plain: true. "
            "W127: fnGroups[] = the content-deduped driver-fn groups "
            "(the sequential sub-drivers AQRM/LAST5/PARK; twin overlays "
            "collapse) — every row carries fnGroup, the walk keys "
            "(fnGroup, step). msgs[].audioAdjacent = the u16s past the "
            "array end (the engine's u8-cursor read-past window, "
            "events_util.c:577-578). dmsReads[] = the drivers' own "
            "Dms_CharacterTransformGet(&NPC_CHARA(n), ..., \"NAME\") "
            "slot attributions (chara.h:39 + spawn.c:79-101 — the slot "
            "timeline, NOT the DMS roster order); charaClears[] = the "
            "ModelCharaIdClear slot frees. awaitAnims[] = the "
            "PlayToEnd/AwaitAnimEnd gates (events_util.c:110-133). "
            "timerSets[] = the direct g_Cutscene_Timer = Q12(x) writes. "
            "stepInc/stepReset/crossfades carry the per-row fnGroup. "
            "W136-T4: THE A7 ROW FAMILIES — cams[] (the camSets rows: "
            "kind 0/1 = the Event_CameraPositionSet/LookAtSet constants "
            "[vx/vy/vzQ12, warp]; kind 2/3 = the targetSet/watchSet "
            "DMS-feed markers — the fnGroup's post-switch "
            "Dms_CameraTargetsGet feed tail, map0_s00_2.c:226-233), "
            "boneCams[] (Vc_SetLookAtMatFromBoneCoord, vc_main.c:149-162), "
            "camShifts[] (the UFO3 world-shift family, map5_s01.c:1044-1049), "
            "dmsLoads[] (the mid-walk Fs_QueueStartRead(FILE_ANIM_*_DMS) "
            "container re-arms, D-1), machines[] (the D_800F4805 machine "
            "writes), dmsIndex[] (the D_800F4806 live-DMS selector writes), "
            "jumps[] (the UNCONDITIONAL SysWork_StateStepSet(0,N) rows — "
            "the W135-F1 field order {step, target, fnGroup}), agates[] "
            "(the Sd_AudioStreamingCheck class pairs), spawns2[] (the "
            "func_800E9260/9444/9490/94C0 model-load family, E10-E12), "
            "skipGates[] (the pre-switch Pad_ButtonClickedBind(skip) blocks, "
            "the A1 census 2.4). W179: fireStarts[]/fireKills[] = the "
            "cutscene fire lit (the case body's OWN s_MapOverlayHdr_5C "
            "config write + the sharedFunc_800CAAD0_1_s05() emitter "
            "start, map4_s01_2.c:828-847; mode = the engine's field_1 "
            "write, cfg = the fire overlay index 0/1/2) and the BACKWARD "
            "all-slot clear (map4_s01_2.c:936-939 case 9 + :1062-1065 "
            "the default). W181: bloodSplashes[]/bloodPools[]/"
            "bloodClears[] = the cutscene blood family (the splash/pool/"
            "clear of func_8005F6B0/func_800625F4/func_8005E70C, "
            "env_effects.c:782-1089/:1861-1882/:311-344; the splash rows "
            "carry the engine's own window/interval re-fire semantics — "
            "the compiled Sh1SemCBloodSplash posMode/repeat ints are the "
            "embed's own strings). W199: ufoSpawns[] = the per-frame "
            "saucer rows (Particle_UfoSpawn, ufo.c:13-29 — the five "
            "Channeling-Stone drivers' 20 sites; sizeQ12/jitterQ12 = the "
            "arg1/arg2 Q12 ints, flags = the arg3 form, emitters = the "
            "loop's saucer count, tail = UFO5's post-switch block rows "
            "under steps 10/12/13, map6_s02_2.c:578-592). The same rows tools/gen_cutscene_drivers.py "
            "compiles into src/sh1_dms_dr_tab.h (k_semC*) — the embed and "
            "the compiled tables carry the same data, so the two sources "
            "never disagree; the embed serves FIRST (the room GLB is the "
            "only file the player needs — the owner's law).")

# OPEN's driver rows: the compiled Sh1DmsDriver literals (sh1_dms.c
# s_openDriver — the table form). The rates are the same rows tools/
# room_cutscene_table.json carries for MAP0_S00; the anim statuses are
# the resolved SetState rows (map0_s00_2.c:53/74 chains).
OPEN_RATES = [(0.0, 10.0, 22.0), (22.0, 8.0, 26.0), (26.0, 4.0, 72.0)]
OPEN_ANIMS = [(0.0, 4), (22.0, 104)]
OPEN_MAPANM = ("HB_M0S00.ANM", 676)


# ---------------------------------------------------------------- io --
def read_glb(path):
    """the glbs_extras_refresh.py read (verbatim): the JSON + BIN chunks."""
    d = open(path, "rb").read()
    magic, ver, total = struct.unpack("<III", d[:12])
    if magic != GLTF_MAGIC:
        raise SystemExit(f"{path}: not a GLB")
    off = 12
    js_b = None
    bin_b = b""
    while off < total:
        clen, ctype = struct.unpack("<II", d[off:off + 8])
        off += 8
        if ctype == CHUNK_JSON:
            js_b = d[off:off + clen]
        elif ctype == CHUNK_BIN:
            bin_b = d[off:off + clen]
        off += clen
    if js_b is None:
        raise SystemExit(f"{path}: no JSON chunk")
    return js_b, bin_b


def serialize_json(js):
    """the ripper's own GLB JSON serialization (write_glb, verbatim)."""
    jb = json.dumps(js, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    padj = (4 - len(jb) % 4) % 4
    return jb + b" " * padj


def walk_diff(a, b, path="", out=None):
    """the glbs_extras_refresh.py deep diff (verbatim shape)."""
    if out is None:
        out = []
    if type(a) != type(b):
        out.append((path, "TYPE", a, b))
        return out
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append((path + "/" + k, "ADDED", None, b[k]))
            elif k not in b:
                out.append((path + "/" + k, "REMOVED", a[k], None))
            else:
                walk_diff(a[k], b[k], path + "/" + k, out)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append((path, "LEN", a, b))
        for i, (x, y) in enumerate(zip(a, b)):
            walk_diff(x, y, path + f"[{i}]", out)
    elif a != b:
        out.append((path, "VAL", a, b))
    return out


# ------------------------------------------------------- the mapping --
def dms_room_map():
    """the W93-D law (package_release.sh's RUN_CUTSCENES derivation,
    verbatim): DMS name -> the authored room (<TAG><CX><CZ>).

    Returns (pairs, by_room): pairs = [(dmsBase, room)] in sorted order;
    by_room = {room: [dmsBase,...]}.
    """
    cut = json.load(open(CUT_TABLE))
    env = json.load(open(ENV_TABLE))
    if not os.path.isdir(ANIM):
        raise SystemExit(f"{ANIM}: the DMS corpus is missing")
    ov_tags = collections.defaultdict(collections.Counter)
    for room, row in env.items():
        if isinstance(row, dict) and "overlay" in row and len(room) >= 6:
            ov_tags[row["overlay"]][room[:-4]] += 1
    dms_ov = {}
    for ov, rows in cut.get("overlays", {}).items():
        for row in rows:
            key = str(row.get("dms", "")).upper()
            if key.endswith(".DMS"):
                key = key[:-4]
            dms_ov.setdefault(key, ov)
    real = set(env.keys())
    for d in ("glbs_all", "glbs"):
        p = os.path.join(ROOT, d)
        if os.path.isdir(p):
            real |= {f[:-4] for f in os.listdir(p) if f.endswith(".glb")}
    pairs = []
    for f in sorted(os.listdir(ANIM)):
        name = f.upper()
        if not name.endswith(".DMS"):
            continue
        name = name[:-4]
        ov = dms_ov.get(name)
        tags = ov_tags.get(ov)
        if not ov or not tags:
            continue          # not a tabled cutscene — no authored room
        d = open(os.path.join(ANIM, f), "rb").read()
        ox, oy, oz = struct.unpack_from("<iii", d, 12)   # s_DmsHeader.origin
        k, = struct.unpack_from("<h", d, 28)             # cameraEntry.kfCount
        ko, = struct.unpack_from("<I", d, 40)            # cameraEntry.kfOffset
        xs, zs = [], []
        for i in range(k):                                 # 8 x Q8 fields/row
            kf = struct.unpack_from("<8h", d, ko + 16 * i)
            xs.append((kf[0] + ox) / 256.0)                # pos x, Q8 -> m
            zs.append((kf[2] + oz) / 256.0)                # pos z, Q8 -> m
        cx = math.floor((min(xs) + max(xs)) / 2 / 40.0)
        cz = math.floor((min(zs) + max(zs)) / 2 / 40.0)
        tag = tags.most_common(1)[0][0]
        room = "%s%02X%02X" % (tag, cx & 0xFF, cz & 0xFF)
        if room not in real:
            continue          # not a room the game/census knows
        pairs.append((name, room))
    by_room = collections.defaultdict(list)
    for n, r in pairs:
        by_room[r].append(n)
    return pairs, by_room


# -------------------------------------------------- the driver table --
def parse_dr_tab_h():
    """src/sh1_dms_dr_tab.h — the gen_cutscene_drivers output — parsed
    into {name: {rows, anims, mapAnm, baseKf}} (the EXACT rows the PoC
    player's compiled fallback walks; the embed must carry the same
    data so the GLB-first and the fallback walks are identical)."""
    txt = open(DR_TAB_H).read()
    rows = []
    body = txt[txt.index("k_dmsTabRows[] = {"):]
    body = body[:body.index("};")]
    for line in body.splitlines():
        line = line.strip()
        if line.startswith("{"):
            a, b, c = [int(x.strip()) for x in line.strip("{ },").split(",")]
            rows.append((a, b, c))
    anims = []
    body = txt[txt.index("k_dmsTabAnims[] = {"):]
    body = body[:body.index("};")]
    for line in body.splitlines():
        line = line.strip()
        if line.startswith("{"):
            a, b = [int(x.strip()) for x in line.strip("{ },").split(",")]
            anims.append((a, b))
    files = {}
    body = txt[txt.index("k_dmsTabFiles[] = {"):]
    body = body[:body.index("};")]
    for line in body.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        # { "NAME", first, count, animFirst, animCount, "MAPANM"|NULL, base },
        parts = [p.strip() for p in line.strip("{ },").split(",")]
        name = parts[0].strip('"')
        if name == "NULL":
            continue                   # the terminator row
        first, count = int(parts[1]), int(parts[2])
        afirst, acount = int(parts[3]), int(parts[4])
        anm = None if parts[5] == "NULL" else parts[5].strip('"')
        base = int(parts[6])
        files[name] = {
            "rows": rows[first:first + count],
            "anims": anims[afirst:afirst + acount],
            "mapAnm": anm,
            "baseKf": base,
        }
    return files


def q12(v):
    # the source literals are q19_12: round(v * 4096) (fixed_point.h Q12())
    return int(round(v * 4096.0))


def open_driver_rows():
    """OPEN's rows — not in the generated table (it has its own full
    sub-machine driver in sh1_dms.c); the table form of sh1_dms.c's
    compiled s_openDriver (the same rate laws room_cutscene_table.json
    carries for MAP0_S00 + the resolved SetState statuses)."""
    return {
        "rows": [(q12(a), q12(b), q12(c)) for a, b, c in OPEN_RATES],
        "anims": [(q12(a), b) for a, b in OPEN_ANIMS],
        "mapAnm": OPEN_MAPANM[0],
        "baseKf": OPEN_MAPANM[1],
    }


def boot_sites():
    """the per-DMS boot-site citation (room_cutscene_table.json: the
    Fs_QueueStartRead line that queues the file) + the file index."""
    cut = json.load(open(CUT_TABLE))
    out = {}
    for ov, rows in cut.get("overlays", {}).items():
        for row in rows:
            key = str(row.get("dms", "")).upper()
            if key.endswith(".DMS"):
                key = key[:-4]
            boot = (row.get("boot") or {}).get("site") or ""
            out.setdefault(key, (boot, row.get("fileIdx")))
    return out


# ------------------------------------------------------------ embed --
def load_driver_semantics():
    """tools/driver_semantics.json — the gen_driver_semantics.py output
    (absent => the empty corpus: the embed degrades to the W114-R2 shape
    and says so in each driver node's gaps note)."""
    if not os.path.isfile(SEM_JSON):
        return {"drivers": {}}
    return json.load(open(SEM_JSON))


def guardcls(g):
    """W135-A4: the A7 guard class (the same law gen_cutscene_drivers.py
    compiles): 0 none; 1 the savegame TRUE branch; 2 the FALSE
    else-branch; 3 the Sd_AudioStreamingCheck hold; 4 another guarded
    form. The walk's sem_guard_pass resolves the headless default from
    the class."""
    if not g:
        return 0
    if "Savegame_EventFlagGet" in g:
        return 1 if g.startswith("if (") else 2
    if "Sd_AudioStreamingCheck" in g:
        return 3
    return 4


# ------------------------------------------------- W136-T4: the A7 rows --
# The ten row families the W127-era pinned schema did NOT carry (the
# stale-embed root cause: the embeds armed the walk's msgs/states but
# never the camera/load/jump rows, so the GLB-first boot ran the walk
# WITHOUT semFeedFn[]/semJumps/... — the compiled-table patch-overs of
# W134-W2a/W135-A1 were the papered symptom). The mapping below is the
# gen_cutscene_drivers.py compilation law VERBATIM (the same rows
# k_semC* carry), so the embed and the compiled tables never disagree:
# the EMIT KEY NAMES are exactly the ones src/sh1_dms.c's embed loader
# parses (sh1_dms_glb_tab_load's W136-T4 block).

def _dedupe(rows, key):
    """the gen_cutscene_drivers.py twin-overlay dedupe (D-11): rows equal
    by full row content drop."""
    out_r, seen = [], set()
    for r in rows:
        k = key(r)
        if k in seen:
            continue
        seen.add(k)
        out_r.append(r)
    return out_r


def _rowkey(r, fields):
    return tuple(tuple(v) if isinstance(v, list) else v
                 for v in (r.get(f) for f in fields))


def dms_stem(f):
    """FILE_ANIM_NURSE2_DMS -> "NURSE2" (the compiled Sh1SemCDmsLoad's
    own file field form — sh1_dms_dr_tab.h's k_semCDmsLoads rows carry
    the stem; the container re-arm keys on it)."""
    f = str(f or "")
    if f.startswith("FILE_ANIM_"):
        f = f[len("FILE_ANIM_"):]
    if f.endswith("_DMS"):
        f = f[:-4]
    return f


def fs_buffer(b):
    """"FS_BUFFER_18" -> 18 (gen_cutscene_drivers.py fs_buffer, verbatim: the
    buffer a dmsLoads row fills)."""
    return int(str(b)[len("FS_BUFFER_"):])


def wrval(w):
    """the machine write class (gen_cutscene_drivers.py wrval, verbatim):
    0 "++"; 1 "= 0"; 2 "= NO_VALUE" (value -1); 3 "= N" (value N);
    4 another write form."""
    w = str(w or "")
    if w == "++":
        return (0, 0)
    if w == "= 0":
        return (1, 0)
    if w in ("= NO_VALUE", "= NO_VALUE "):
        return (2, -1)
    if w.startswith("= "):
        try:
            return (3, int(w[2:]))
        except ValueError:
            return (4, 0)
    return (4, 0)


def sp2kind(k):
    return {"modelLoad": 0, "slotSpawn": 1, "slotDespawn": 2,
            "anmRestore": 3}.get(k, 4)


def sp2slot(s):
    s = str(s or "")
    if s == "ALL":
        return -1
    return int(s[3:]) if s.startswith("NPC") else -2


def skip_kind(a):
    return {"set": 0, "reset": 1, "setraw": 2}.get(a, 0)


def skip_excl(r, i):
    ex = r.get("excl") or []
    return ex[i] if len(ex) > i else -1


def camkind(k):
    return {"camPosSet": 0, "camLookSet": 1,
            "targetSet": 2, "watchSet": 3}.get(k, 4)


def a7_family_rows(name, entry):
    """the W136-T4 A7 row families for one DMS — the compiled-table
    shapes (the gen_cutscene_drivers.py mapping, verbatim): cams/
    boneCams/camShifts/dmsLoads/machines/dmsIndex/jumps/agates/
    spawns2/skipGates. Every row carries the per-row provenance (cite/
    fn/overlay) the same way msgs[]/charaStates[] do."""
    out = {}
    # cams — the camSets rows the compiled tables carry (the targetSet/
    # watchSet feed markers + the isConst pos/look constants; the dynamic
    # Math_Sin rows stay JSON-only, the honest data — the generator's
    # own emit filter)
    cams = [r for r in _dedupe(entry.get("camSets") or [],
                               lambda r: _rowkey(
                                   r, ["fnGroup", "step", "kind", "warp",
                                       "isConst", "posQ12", "tgt", "feed"]))
            if r.get("kind") in ("targetSet", "watchSet")
            or r.get("isConst")]
    out["cams"] = [{"step": r.get("step", 0),
                    "fnGroup": r.get("fnGroup", 0),
                    "kind": camkind(r.get("kind", "")),
                    "warp": (r.get("warp") if r.get("warp") is not None
                             else -1),
                    "vxQ12": (r.get("posQ12") or [0, 0, 0])[0],
                    "vyQ12": (r.get("posQ12") or [0, 0, 0])[1],
                    "vzQ12": (r.get("posQ12") or [0, 0, 0])[2],
                    "cite": r["cite"], "fn": r["fn"],
                    "overlay": r["overlay"]}
                   for r in cams]
    out["boneCams"] = [{"step": r.get("step", 0),
                        "fnGroup": r.get("fnGroup", 0),
                        "bone": r.get("bone", 2),
                        "vxQ12": (r.get("posQ12") or [0, 0, 0])[0],
                        "vyQ12": (r.get("posQ12") or [0, 0, 0])[1],
                        "vzQ12": (r.get("posQ12") or [0, 0, 0])[2],
                        "cite": r["cite"], "fn": r["fn"],
                        "overlay": r["overlay"]}
                       for r in _dedupe(entry.get("boneCams") or [],
                                        lambda r: _rowkey(
                                            r, ["fnGroup", "step", "bone",
                                                "posQ12", "rotRaw"]))]
    # camShifts — the ONE family row (the decomp writes the same delta on
    # the actor + both camera targets inside one DMS feed; a divergent
    # family is the loud refusal, exactly the generator's law)
    shifts = _dedupe(entry.get("camShifts") or [],
                     lambda r: _rowkey(r, ["fnGroup", "step", "target",
                                           "axis", "deltaQ12"]))
    fam = set((r.get("axis"), r.get("deltaQ12"), r.get("fnGroup", 0))
              for r in shifts)
    if len(fam) > 1:
        raise SystemExit(
            "glb_dms_embed: %s carries a DIVERGENT camShift family %s — "
            "the one-row form needs the engine's own consistent family"
            % (name, sorted(fam)))
    out["camShifts"] = [{"fnGroup": shifts[0].get("fnGroup", 0),
                         "axis": {"x": 0, "y": 1, "z": 2}.get(
                             shifts[0].get("axis"), 0),
                         "deltaQ12": shifts[0].get("deltaQ12", 0),
                         "cite": shifts[0]["cite"], "fn": shifts[0]["fn"],
                         "overlay": shifts[0]["overlay"]}
                        ] if shifts else []
    # heroRotYs — W167 (HALLWAY audit): the ONE pending hero-rotation
    # offset (PLAYER_CHARA().rotation.vy += Q12_ANGLE(deg) inside the
    # DMS feed, map7_s02_2.c:2255 / map6_s04_2.c:3404); a divergent
    # family refuses loudly, exactly the camShifts law above.
    hrots = _dedupe(entry.get("heroRotYs") or [],
                    lambda r: _rowkey(r, ["fnGroup", "step", "deltaQ12"]))
    hfam = set((r.get("deltaQ12"), r.get("fnGroup", 0)) for r in hrots)
    if len(hfam) > 1:
        raise SystemExit(
            "glb_dms_embed: %s carries a DIVERGENT heroRotY family %s -- "
            "the one-row form needs the engine's own consistent offset"
            % (name, sorted(hfam)))
    out["heroRotYs"] = [{"fnGroup": hrots[0].get("fnGroup", 0),
                         "deltaQ12": hrots[0].get("deltaQ12", 0),
                         "cite": hrots[0]["cite"], "fn": hrots[0]["fn"],
                         "overlay": hrots[0]["overlay"]}
                        ] if hrots else []
    out["dmsLoads"] = [{"step": r.get("step", 0),
                        "fnGroup": r.get("fnGroup", 0),
                        "file": dms_stem(r.get("file", "")),
                        "fileRaw": str(r.get("file", "")),
                        "guard": guardcls(r.get("guard")),
                        "buf": fs_buffer(r.get("buffer")),
                        "cite": r["cite"], "fn": r["fn"],
                        "overlay": r["overlay"]}
                       for r in _dedupe(entry.get("dmsLoads") or [],
                                        lambda r: _rowkey(
                                            r, ["fnGroup", "step", "file",
                                                "guard"]))]
    out["machines"] = [{"step": r.get("step", 0),
                        "fnGroup": r.get("fnGroup", 0),
                        "write": wrval(r.get("write", ""))[0],
                        "value": wrval(r.get("write", ""))[1],
                        "writeRaw": r.get("write", ""),
                        "cite": r["cite"], "fn": r["fn"],
                        "overlay": r["overlay"]}
                       for r in _dedupe(entry.get("machineSets") or [],
                                        lambda r: _rowkey(
                                            r, ["fnGroup", "step",
                                                "write"]))]
    out["dmsIndex"] = [{"step": r.get("step", 0),
                        "fnGroup": r.get("fnGroup", 0),
                        "value": r.get("value", 0),
                        "cite": r["cite"], "fn": r["fn"],
                        "overlay": r["overlay"]}
                       for r in _dedupe(entry.get("dmsIndexWrites") or [],
                                        lambda r: _rowkey(
                                            r, ["fnGroup", "step",
                                                "value"]))]
    # jumps — the UNCONDITIONAL in-case StateStepSet rows, the W135-F1
    # field order {step, target, fnGroup} VERBATIM (the compiled
    # Sh1SemCJump's own order; the postmortem's phantom-row lesson)
    out["jumps"] = [{"step": r.get("step", 0),
                     "target": r.get("target", 0),
                     "fnGroup": r.get("fnGroup", 0),
                     "cite": r["cite"], "fn": r["fn"],
                     "overlay": r["overlay"]}
                    for r in _dedupe(entry.get("stepSet") or [],
                                     lambda r: _rowkey(
                                         r, ["fnGroup", "step", "target"]))
                    if r.get("cond") == "unconditional"
                    and r.get("step", 0) >= 0]
    out["agates"] = [{"step": r.get("step", 0),
                      "cls": 1 if r.get("class") == "playing" else 0,
                      "fnGroup": r.get("fnGroup", 0),
                      "cite": r["cite"], "fn": r["fn"],
                      "overlay": r["overlay"]}
                     for r in _dedupe(entry.get("audioGates") or [],
                                      lambda r: _rowkey(
                                          r, ["fnGroup", "step",
                                              "class"]))]
    # spawns2 — the func_800E9260/9444/9490/94C0 family; the
    # anmSwapDuring LAST stem for the row's own charaId rides as
    # swapStem (the generator's own derivation)
    out["spawns2"] = []
    for s in _dedupe(entry.get("spawns2") or [],
                     lambda r: _rowkey(r, ["fnGroup", "step", "kind",
                                           "charaId", "slot"])):
        stem = None
        sw = s.get("anmSwapDuring") or {}
        if sw:
            for pair in (sw.get("last") or []):
                if pair.get("chara") == s.get("charaId"):
                    # FILE_ANIM_MAR_LAST_ANM -> the stem "MAR_LAST"
                    f = str(pair.get("file", ""))
                    if f.startswith("FILE_ANIM_"):
                        f = f[len("FILE_ANIM_"):]
                    if f.endswith("_ANM"):
                        f = f[:-4]
                    stem = f
        out["spawns2"].append({"step": s.get("step", 0),
                               "fnGroup": s.get("fnGroup", 0),
                               "kind": sp2kind(s.get("kind", "")),
                               "slot": sp2slot(s.get("slot", "")),
                               # W189: the A7 guard class (the same
                               # guardcls law the timerSets rows carry)
                               # — LAST4's 449-TRUE rows suppress in the
                               # headless flags-FALSE default (the
                               # phantom-Cybil class); the negated !449
                               # forms fire; 0 fires always
                               "guard": guardcls(s.get("guard")),
                               "swapStem": stem,
                               "chara": s.get("charaId", ""),
                               "cite": s["cite"], "fn": s["fn"],
                               "overlay": s["overlay"]})
    # skipGates — the pre-switch Pad blocks (the A1 census 2.4); the
    # compiled Sh1SemCSkipGate's own field set
    out["skipGates"] = [{"fnGroup": r.get("fnGroup", 0),
                         "stepLo": r.get("stepLo", 0) or 0,
                         "stepHi": r.get("stepHi", 0) or 0,
                         "target": (r.get("target", -1)
                                    if r.get("target") is not None else -1),
                         "loStrict": 1 if r.get("loStrict") else 0,
                         "hiStrict": 1 if r.get("hiStrict") else 0,
                         "kind": skip_kind(r.get("action", "set")),
                         "exclA": skip_excl(r, 0),
                         "exclB": skip_excl(r, 1),
                         "xaStop": 1 if r.get("xaStop") else 0,
                         "action": r.get("action", "set"),
                         "cite": r["cite"], "fn": r["fn"],
                         "overlay": r["overlay"]}
                        for r in _dedupe(entry.get("skipGates") or [],
                                         lambda r: _rowkey(
                                             r, ["fnGroup", "action",
                                                 "target", "stepLo",
                                                 "stepHi", "loStrict",
                                                 "hiStrict"]))]
    return out


def semantics_fields(name, sem):
    """the W122 pinned-schema extension fields for one DMS: msgs[],
    charaStates[], spawns[], waits[] (+ sfxCalls[], audioArrays[],
    msgTexts{}, gaps[] — the documented additive provenance).

    The PINNED SHAPE (AGENT_CONTEXT.md):
      msgs[]        : { "step", "msgIdx", "audioCmds": [...],
                        "audioArr": "D_800E14E8", "text": "...",
                        "cite": "...", "fn": "...", "overlay": "...",
                        "audioIdxVar": "...", "audioIdxReset": "...",
                        "plain": true }   (plain = the audio-less
                        Event_DisplayMapMsg gate; audioCmds: [])
      charaStates[] : { "step", "target": "PLAYER"|"NPC0"|...,
                        "state": <s16>, "cite" }
      spawns[]      : { "step", "chara", "x": Q12m, "z": Q12m,
                        "angle", "cite", "kind" }
      waits[]       : { "step", "seconds": Q12 }
    plus the additive: sfxCalls[] (the direct SD_Call sites + the W157
    Sd_SfxStop / NULL-Mono-NoDist WithFlagsPlay rows, form-tagged —
    the documented emission choice), audioArrays{} (the per-symbol BIN
    provenance: va/count/how/cite), msgTexts{} (the raw MAP_MESSAGES
    strings + the table rows) and gaps[] (the honest extraction gaps).
    """
    entry = (sem.get("drivers") or {}).get(name)
    if not entry:
        return None
    msgs = []
    for m in entry.get("msgs", []):
        row = {
            "step": m["step"],
            "msgIdx": m.get("msgIdx"),
            "audioCmds": list(m.get("audioCmds") or []),
            "audioArr": m.get("audioArr"),
            "cite": m["cite"],
            "fn": m["fn"],
            "overlay": m["overlay"],
            # W127/F3: the row's driver-fn group (the sequential
            # sub-drivers AQRM/LAST5/PARK — the walk keys (fnGroup,
            # step), never a flat step space)
            "fnGroup": m.get("fnGroup", 0),
            # W127/F9: the READ-PAST TAIL — the u16s past the array's
            # end in the overlay .data (the engine's u8 audioIdx cursor
            # keeps reading: NURSE1's 13th page-finish fires 4665 =
            # D_800E1500's first entry — the adjacent array)
            "audioAdjacent": list(m.get("audioAdjacent") or []),
        }
        if m.get("audioIdxVar"):
            row["audioIdxVar"] = m["audioIdxVar"]
        if m.get("audioIdxReset"):
            row["audioIdxReset"] = m["audioIdxReset"]
        if m.get("plain"):
            row["plain"] = True
            row["audioArr"] = None
        # W161-F3: the timer guard (the message's >= test after the same
        # tick's timer advance — map6_s04_2.c:2581)
        if m.get("timerGe"):
            row["timerGuardQ12"] = m["timerGuardQ12"]
            row["timerGe"] = True
        # the message TEXT (bytes verbatim from the overlay BIN's
        # MAP_MESSAGES table, JSON-escaped — the ~J/~N/~E language)
        text = entry.get("texts", {}).get(
            "%s|%s" % (m["overlay"], m.get("msgIdx")))
        if text is not None and not isinstance(text, dict):
            row["text"] = text
        # W122-A4: the FULL page list — the message's consecutive
        # strings until the ~E page (map_msg.c's g_MapMsg_CurrentIdx++
        # walk; ONE audioCmd fires per page Finish — the monologue law).
        # W127/F4: the engine's chain is UNBOUNDED (map_msg.c:229-283) —
        # the extractor's 64-page honest bound (was 8; 17 rows were
        # truncated).
        pages = m.get("pages") or []
        if pages:
            row["pages"] = list(pages)
            if pages and "~E" not in pages[-1] and len(pages) >= 64:
                row["pagesTruncated"] = True
        msgs.append(row)
    fields = {
        # W127/F3: THE FN GROUPS — the ordered content-deduped driver-fn
        # list (the sequential sub-drivers walk fn1's graph then hand off
        # to fn2's step 0; the twin overlays collapse to one group).
        # W195R: each entry carries its own "dispatch" class ("event" /
        # "event-chain" / "sequential", from tools/driver_semantics.json)
        # — the walk's fn-group terminal reads it (semFnDisp):
        # "event-chain" = the chainLink's Tick-event hand-off GATED ON
        # ITS SAVEGAME FLAG (UFO5's EventFlag_469, map_events.c:93-101),
        # which the headless flags-FALSE replay never sets, so the walk
        # NEVER auto-follows it (the measured chained walk ran 2810
        # ticks vs the engine's own 624, driver_cadence.json UFO5.0).
        # OPTIONAL: the C loader defaults a missing field to
        # "sequential" (the pre-W195 embed behavior, unchanged).
        "fnGroups": [{"fn": g["fn"], "overlay": g["overlay"],
                      "dispatch": g.get("dispatch", "sequential")}
                     for g in entry.get("fnGroups", [])],
        "msgs": msgs,
        # W175: playbackGate — 1 = the Player_AnimPlaybackStateGet()
        # Active->End transition gate (func_800E4714 case 3,
        # map7_s03_3.c:5889-5896): the SetState fires at the FIRST End
        # tick, not the step's entry. OPTIONAL: the C loader defaults it
        # to 0 (old-vintage embeds parse unchanged; the compiled-table
        # gate patch fills them).
        "charaStates": [{"step": c["step"], "target": c["target"],
                         "state": c["state"], "cite": c["cite"],
                         "fn": c["fn"], "overlay": c["overlay"],
                         "fnGroup": c.get("fnGroup", 0)}
                        | ({"playbackGate": c["playbackGate"]}
                           if c.get("playbackGate") else {})
                        for c in entry.get("charaStates", [])],
        "spawns": [dict(s) for s in entry.get("spawns", [])],
        "waits": [{"step": w["step"], "seconds": w["seconds"],
                   "secondsF": w.get("secondsF"),
                   "incSubStep": w.get("incSubStep"),
                   "raw": w.get("raw"), "cite": w["cite"],
                   "fn": w["fn"], "overlay": w["overlay"],
                   "fnGroup": w.get("fnGroup", 0)}
                  for w in entry.get("waits", [])],
        "sfxCalls": [dict(s) for s in entry.get("sfxCalls", [])],
        # W208 (the glass-crash salvage): the POSITIONAL
        # Sfx_WithFlagsPlay rows (the W155 family + the named-const
        # resolution — CAFE2's glass crash, the DRIVR clock twins, the
        # AQSH1/HP1F03 doors). The W164 arm-2 bed-row suppression
        # (cs_walk_covered_ids, sh1_audio.c) reads THIS field: without
        # it the collector finds nothing and every sfxPos id with a W106
        # bed twin fires TWICE (the W123 double-fire class — LOCKER
        # 1436/1437/1446/1448/1449/1364, SIP 1604/1605/1609/1610,
        # KITCHEN1 1667, GARAGE1 1595, CAFE 1357, HP1F03 1310, AQRM 1540
        # — live on main; the embed never carried the family, so the
        # arm's collection was a no-op). Embedded verbatim (dict rows,
        # the same law as sfxCalls) so the suppression sees the ids and
        # the walk becomes the sole firer.
        "sfxPoses": [dict(s) for s in entry.get("sfxPoses", [])],
        # W231 (the sfx falloff-law audit): the per-tick
        # Sfx_WithFalloffAndPitchPlay rows (sfx.c:250-296 — the
        # Sd_SfxAttributesUpdate OVERWRITE stream; AMUSE1's parasite-bed
        # 1624 voice at steps 9/11/13). Embedded verbatim (dict rows,
        # the same law as sfxPoses) so the walk's sem_falloff_tick arms
        # on the GLB path; the compiled k_semCSfxFalloffs twin is the
        # no-embed fallback.
        "sfxFalloffLoops": [dict(s) for s in
                             entry.get("sfxFalloffLoops", [])],
        # W122-A4: the player-walk gate fields — the timer rows with the
        # VERBATIM bools, the immediate fall-through markers, the fade /
        # crossfade gates and the END (stepReset) markers.
        "timerSteps": [{"step": t["step"], "fromQ12": t["fromQ12"],
                         "rateQ12": t["rateQ12"], "capQ12": t["capQ12"],
                         "clampToEnd": t.get("clampToEnd"),
                         "autoAdvance": t.get("autoAdvance"),
                         # W156: the hand-MIN rows (the inline
                         # MIN(timer + rate*dt, cap) advances) ride the
                         # flag; absent = the Event_CutsceneTimerAdvance
                         # law (the pre-W156 embeds read identically)
                         "handMin": t.get("handMin", False),
                         # W170: the paired MAX floor (LOCKER cases
                         # 9/11/12/13 — map1_s01.c:912/:928/:935/:945);
                         # absent = -1 = no floor (the pre-W170 embeds
                         # read identically)
                         "floorQ12": t.get("floorQ12", -1),
                         "cite": t["cite"], "fn": t["fn"],
                         "overlay": t["overlay"],
                         "fnGroup": t.get("fnGroup", 0)}
                        for t in entry.get("timerSteps", [])],
        # W217-F2: the STANDALONE MAX lifts — a case body's
        # `g_Cutscene_Timer = MAX(g_Cutscene_Timer, Q12(v))` with NO
        # hand-MIN in the same case (CAFE2 case 10,
        # map0_s01_events.c:651 — the corpus's one site; the LOCKER
        # pairs ride the timerSteps rows' floorQ12). The walk applies
        # the lift-only-if-lower every tick the case holds.
        "timerMaxes": [{"step": t["step"],
                        "fnGroup": t.get("fnGroup", 0),
                        "floorQ12": t.get("floorQ12", -1),
                        "cite": t["cite"], "fn": t["fn"],
                        "overlay": t.get("overlay")}
                       for t in entry.get("timerMaxes", [])],
        # W127/F3: the flat step lists carry the fn group per row (the
        # walk keys (fnGroup, step)); the legacy INT form stays as the
        # backward-compat twin (a pre-W127 embed reads the same)
        "stepInc": [{"step": s["step"],
                     "fnGroup": s.get("fnGroup", 0),
                     "gated": s.get("gated", False)}
                    for s in entry.get("stepInc", [])],
        "fades": [{"step": f["step"], "cmd": f.get("cmd"),
                   "fadeOut": f.get("fadeOut"),
                   "fadeType": f.get("fadeType"),
                   "fadeTimestepQ12": f.get("fadeTimestepQ12"),
                   "fadeTimestepF": f.get("fadeTimestepF"),
                   "incSubStep": f.get("incSubStep"),
                   # W137: the fade that arms only past a timer value
                   # (ENDC case 12, map7_s03_3.c:7966-7969) — the loader
                   # reads the key, the row used to lose it here
                   **({"timerGuardQ12": f["timerGuardQ12"]}
                      if f.get("timerGuardQ12") is not None else {}),
                   "cite": f["cite"], "fn": f["fn"],
                   "overlay": f["overlay"],
                   "fnGroup": f.get("fnGroup", 0)}
                  for f in entry.get("fades", [])],
        "crossfades": [{"step": c["step"],
                        "fnGroup": c.get("fnGroup", 0),
                        # W181 (sub-bug 3): the row's own law rides (2 =
                        # the chain-master class — the walk-END
                        # default-clause row)
                        "law": c.get("law", 0),
                        "track": c.get("bgm", ""),
                        "bgm": c.get("bgm", "")}
                       for c in entry.get("crossfades", [])] +
                      [{"step": c["step"],
                        "fnGroup": c.get("fnGroup", 0),
                        "law": 1, "track": c.get("bgm", ""),
                        "bgm": c.get("bgm", "")}
                       for c in entry.get("newSongs", [])],
        # W181 (the S3/BGM family remainder): the sticky map-header
        # Bgm_SongChange rows (bgm_update.c:361-367 — the write makes the
        # post-cutscene map KEEP the target; the runtime consumer applies
        # the engine's own UpdateLayers no-write guard). The pre-W181
        # embeds carry no songChanges key — absent = no row (read
        # identically by the older loaders).
        "songChanges": [{"step": c["step"],
                         "fnGroup": c.get("fnGroup", 0),
                         "track": c.get("bgm", ""),
                         "cite": c["cite"]}
                        for c in entry.get("songChanges", [])],
        "rumbles": [{"fnGroup": c.get("fnGroup", 0),
                      "lo": c.get("lo", -2), "hi": c.get("hi", -2),
                      "cite": c["cite"]}
                     for c in entry.get("rumbles", [])],
        # W171: the direct Vibration_PlayStrength rows (LOCKER case 8 —
        # VibScriptIdx_Unk18 @ 96%, map1_s01.c:900); absent = no
        # direct-play row (the pre-W171 embeds read identically)
        "vibPlays": [{"step": c.get("step", 0),
                       "fnGroup": c.get("fnGroup", 0),
                       "scriptIdx": c.get("scriptIdx", -1),
                       "strength": c.get("strength", 0),
                       "cite": c["cite"]}
                      for c in entry.get("vibPlays", [])],
        # W189: `gate` rides the stepReset rows — HALLWAY case 10's
        # reset is CAP-GATED (inside the timer_C6 test,
        # map7_s02_2.c:2197-2203): the walk HOLDS the step and the
        # cap-crossing path fires the END (the naive case-entry END
        # skipped the whole ~120-tick ghost fade).
        "stepReset": [{"step": s["step"],
                       "fnGroup": s.get("fnGroup", 0),
                       **({"gate": s["gate"]}
                          if s.get("gate") else {})}
                      for s in entry.get("stepReset", [])],
        # W127: THE JUMP LAW — every SysWork_StateStepSet(0,N) MAIN-step
        # re-point, `cond`-classed (unconditional/pad-skip/savegame/audio/
        # timer/counter) + the verbatim guard; target -1/NO_VALUE = the
        # END. And the AUDIO-STREAMING GATES (class none = the step
        # advances when no XA line streams; playing = advances when one
        # does). The walk consults both; the gated stepInc markers carry
        # `gated` so the gate owns the advance.
        "stepSet": [{"step": s["step"], "target": s.get("target"),
                     "cond": s.get("cond"), "guard": s.get("guard"),
                     "targetRaw": s.get("targetRaw"),
                     "cite": s["cite"], "fn": s["fn"],
                     "overlay": s["overlay"],
                     "fnGroup": s.get("fnGroup", 0)}
                    for s in entry.get("stepSet", [])],
        "audioGates": [{"step": g["step"], "class": g.get("class"),
                        "cmp": g.get("cmp"), "state": g.get("state"),
                        "cite": g["cite"], "fn": g["fn"],
                        "overlay": g["overlay"],
                        "fnGroup": g.get("fnGroup", 0)}
                       for g in entry.get("audioGates", [])],
        # W127/F5: THE NPC-SLOT ATTRIBUTION — the drivers' own
        # Dms_CharacterTransformGet(&NPC_CHARA(n), ..., "NAME") reads
        # (the engine's own statement of which chara each slot carries)
        # + the Chara_ModelCharaIdClear slot frees (the spawn timeline).
        "dmsReads": [{"step": r["step"], "npc": r["npc"],
                      "name": r["name"], "cite": r["cite"],
                      "fn": r["fn"], "overlay": r["overlay"],
                      "fnGroup": r.get("fnGroup", 0)}
                     for r in entry.get("dmsReads", [])],
        "charaClears": [{"step": r["step"], "npc": r["npc"],
                         "cite": r["cite"], "fn": r["fn"],
                         "overlay": r["overlay"],
                         "fnGroup": r.get("fnGroup", 0),
                         **({"op": r["op"]} if r.get("op") else {})}
                        for r in entry.get("charaClears", [])],
        # W127/F8: THE AWAIT-ANIM GATES — Event_CharaAnimPlayToEnd /
        # CharaAnimCmd_AwaitAnimEnd (the step holds until the chara's
        # playback reaches End, events_util.c:110-133/:715-731).
        "awaitAnims": [{"step": r["step"], "target": r["target"],
                        "state": r.get("state"), "form": r.get("form"),
                        "cite": r["cite"], "fn": r["fn"],
                        "overlay": r["overlay"],
                        "fnGroup": r.get("fnGroup", 0)}
                       for r in entry.get("awaitAnims", [])],
        # W148: THE timer_C6 RAMP ROWS — the SubCharacter fade factor the
        # chara draw consumes (WorldGfx_CharaDraw's `timer` arg, draw.c:
        # 1250-1292; the compiled k_semCTimerC6s twin — LAST5 fn1 case 6's
        # NPC4 0.25/s ramp to 1.0 = the god's birth fade-to-black).
        "timerC6s": [{"step": r["step"], "npc": r["npc"],
                       "op": r.get("op"),
                       "rateQ12": (int(round((r.get("rateF") or 0)
                                              * 4096.0))
                                    if r.get("rateF") is not None else 0),
                       "valueQ12": r.get("valueQ12", 0),
                       "capQ12": r.get("capQ12", -1),
                       "floorQ12": r.get("floorQ12", -1),
                       # W189: the cap block's own SysWork_StateStepReset
                       # (HALLWAY case 10) — the W169 runtime path fires
                       # the END when THIS slot's RAW value crosses the
                       # cap (the engine reads the TEST slot alone,
                       # map7_s02_2.c:2197).
                       "firesStepReset": 1 if r.get("firesStepReset") else 0,
                       "cite": r["cite"], "fn": r["fn"],
                       "overlay": r["overlay"],
                       "fnGroup": r.get("fnGroup", 0)}
                      for r in entry.get("timerC6s", [])],
        # W127/F11: THE DIRECT TIMER WRITES — g_Cutscene_Timer = Q12(x)
        # (the case body's own assignment, map7_s01_2.c:296 NURSE1
        # case 8's 21.0f). W135-A4: `guard` = the A7 guard class (0 none;
        # 1 savegame-TRUE; 2 the FALSE else; 3 the Sd_AudioStreamingCheck
        # hold) — the guarded body's write fires under the same branch law
        # the dmsLoads rows ride (AMUSE2 case 43's NO_VALUE,
        # map6_s04_2.c:3012-3018).
        # W170 (lightIntensity audit): the case bodies' own WORLD-LIGHT
        # multiplier writes — g_SysWork.lightIntensity = Q12(x) — the
        # value WorldEnv_Update multiplies the whole light by every frame
        # (effects.c:476-478). The GLB-alone law: the walk reads these
        # FIRST, the compiled k_semCLightInts twin is the no-embed
        # fallback (the same rows, one fire body).
        "lightIntensities": [{"step": r.get("step", 0),
                              "fnGroup": r.get("fnGroup", 0),
                              "valueQ12": r.get("valueQ12", 0),
                              "cite": r["cite"], "fn": r["fn"],
                              "overlay": r["overlay"]}
                             for r in entry.get("lightIntensities", [])],
        # W201 (hum): the saucer-hum envelope rows — ONE row per driver
        # fn (the (fnGroup, sfxId) dedupe is the generator's own). The
        # GLB-alone law: the walk reads these FIRST, the compiled
        # k_semCHumLoops twin is the no-embed fallback.
        "humLoops": [{"step": r.get("step", 0),
                      "fnGroup": r.get("fnGroup", 0),
                      "sfxId": r.get("sfxId", 1467),
                      "initAtt": r.get("initAtt", 255),
                      "rampUpRateQ12": r.get("rampUpRateQ12", 1024),
                      "rampUpCapQ12": r.get("rampUpCapQ12", 4080),
                      "rampDownRateQ12": r.get("rampDownRateQ12", 2048),
                      "fadeForm": r.get("fadeForm", "ge10"),
                      "wobble": r.get("wobble", "ufo1"),
                      "timerPhase": r.get("timerPhase", 0),
                      "doubleDt": r.get("doubleDt", 0),
                      "keyOff": r.get("keyOff", 0),
                      "cite": r["cite"], "fn": r["fn"],
                      "overlay": r["overlay"]}
                     for r in entry.get("humLoops", [])],
        # W206 (lightcon): the lightsets pose family — the case bodies'
        # FIXED lightPosition/lightRotation writes (the 8 rows), the
        # AMUSE1/PARK orbit state writes (var 0 = the angle
        # D_800ED5B6, 1 = the base rate D_800EBA30, 2 = the extra rate
        # D_800ED5B4), and the one orbit-pose row (the steps-22..27
        # per-tick block, map6_s04_2.c:2682-2698). The GLB-alone law:
        # the walk reads these FIRST, the compiled k_semCLight* twins
        # are the no-embed fallback.
        "lightSets": [{"step": r.get("step", 0),
                       "fnGroup": r.get("fnGroup", 0),
                       "posQ12": r.get("posQ12") or [0, 0, 0],
                       "rotQ12": r.get("rotQ12") or [0, 0, 0],
                       "hasRot": 1 if r.get("hasRot") else 0,
                       "cite": r["cite"], "fn": r["fn"],
                       "overlay": r["overlay"]}
                      for r in entry.get("lightSets", [])],
        "lightOrbitParams": [{"step": r.get("step", 0),
                              "fnGroup": r.get("fnGroup", 0),
                              "var": {"D_800ED5B6": 0,
                                      "D_800EBA30": 1,
                                      "D_800ED5B4": 2}.get(
                                          r.get("var"), 0),
                              "valueQ12": r.get("value", 0),
                              "cite": r["cite"], "fn": r["fn"],
                              "overlay": r["overlay"]}
                             for r in entry.get("lightOrbitParams", [])],
        "lightOrbits": [{"fnGroup": r.get("fnGroup", 0),
                         "stepLo": r.get("stepLo", 0),
                         "stepHi": r.get("stepHi", 0),
                         "phaseQ12": r.get("phaseQ12", 0),
                         "radiusQ12": r.get("radiusQ12", 0),
                         "cxQ12": r.get("cxQ12", 0),
                         "cyQ12": r.get("cyQ12", 0),
                         "czQ12": r.get("czQ12", 0),
                         "rotXQ12": r.get("rotXQ12", 0),
                         "rotYOffQ12": r.get("rotYOffQ12", 0),
                         "rotZQ12": r.get("rotZQ12", 0),
                         "cite": r["cite"], "fn": r["fn"],
                         "overlay": r["overlay"]}
                        for r in entry.get("lightOrbits", [])],
        # W171 (lens-flare audit): the case bodies' LensFlare_LensFlare
        # Disable/Enable rows -- the flare + water-shimmer inhibit
        # boolean (lens_flare.c:36-44). set = 1 Disable, 0 Enable; step
        # -1 = the driver's own default clause. The GLB-alone law: the
        # walk reads these FIRST, the compiled k_semCLensFlares twin is
        # the no-embed fallback (the same rows, one fire body).
        "lensFlares": [{"step": r.get("step", 0),
                        "fnGroup": r.get("fnGroup", 0),
                        "set": 1 if r.get("set") else 0,
                        "cite": r["cite"], "fn": r["fn"],
                        "overlay": r["overlay"]}
                       for r in entry.get("lensFlares", [])],
        # W172 (world-env audit): the case bodies' instant env-preset
        # switches -- WorldEnv_PresetsSet(idx0, idx1) (world/effects.c:301).
        # The GLB-alone law: the walk reads these FIRST, the compiled
        # k_semCEnvPairs twin is the no-embed fallback.
        "worldEnvPairs": [{"step": r.get("step", 0),
                           "fnGroup": r.get("fnGroup", 0),
                           "idx0": r.get("idx0", 0),
                           "idx1": r.get("idx1", 0),
                           "cite": r["cite"], "fn": r["fn"],
                           "overlay": r["overlay"]}
                          for r in entry.get("worldEnvPairs", [])],
        # W219 (the eased WorldEnv transitions): the RAMPED switch rows +
        # the carrier advance rows. The GLB-alone law: the walk reads
        # these FIRST, the compiled k_semCEnvTransitions twin is the
        # no-embed fallback (the same two-source law as every family).
        "worldEnvTransitions": [{"step": r.get("step", 0),
                                 "fnGroup": r.get("fnGroup", 0),
                                 "idx0": r.get("idx0", 0),
                                 "idx1": r.get("idx1", 0),
                                 "varId": r.get("varId", 0),
                                 "startQ12": r.get("startQ12", 0),
                                 "endQ12": r.get("endQ12", 409600),
                                 "seedQ12": (r["seedQ12"]
                                             if r.get("seedQ12") is not None
                                             else -1),
                                 "cite": r["cite"], "fn": r["fn"],
                                 "overlay": r["overlay"]}
                                for r in entry.get("worldEnvTransitions",
                                                   [])],
        "worldEnvTransitionRates": [{"step": r.get("step", 0),
                                     "fnGroup": r.get("fnGroup", 0),
                                     "varId": r.get("varId", 0),
                                     "rateQ12": r.get("rateQ12", 0),
                                     "clampMaxQ12": (r["clampMaxQ12"]
                                                     if r.get("clampMaxQ12")
                                                     is not None else -1),
                                     "cite": r["cite"], "fn": r["fn"],
                                     "overlay": r["overlay"]}
                                    for r in entry.get(
                                        "worldEnvTransitionRates", [])],
        # W179 (chara-transparency audit): the case bodies'
        # WorldGfx_CharaModelTransparentSet/CharaModelMaterialSet rows
        # (draw.c:1034-1070/:1072-1079) — the whole-model semi-
        # transparency toggle + the one ABR switch. The GLB-alone law:
        # the walk reads these FIRST, the compiled k_semCTransparents/
        # k_semCMaterialSets twins are the no-embed fallback.
        "charaTransparents": [{"step": r.get("step", 0),
                               "fnGroup": r.get("fnGroup", 0),
                               "chara": r.get("chara", ""),
                               "set": 1 if r.get("set") else 0,
                               "cite": r["cite"], "fn": r["fn"],
                               "overlay": r["overlay"]}
                              for r in entry.get("charaTransparents", [])],
        "charaMaterialSets": [{"step": r.get("step", 0),
                               "fnGroup": r.get("fnGroup", 0),
                               "chara": r.get("chara", ""),
                               "blendMode": r.get("blendMode", 0),
                               "cite": r["cite"], "fn": r["fn"],
                               "overlay": r["overlay"]}
                              for r in entry.get("charaMaterialSets", [])],
        # W179 (AQRM fire audit): the cutscene fire lit/kill rows — the
        # case body's OWN s_MapOverlayHdr_5C config write + the
        # sharedFunc_800CAAD0_1_s05() emitter start
        # (map4_s01_2.c:828-847) and the BACKWARD all-slot clear
        # (map4_s01_2.c:936-939 case 9 + :1062-1065 the default). The
        # GLB-alone law: the walk reads these FIRST, the compiled
        # k_semCFireStarts/k_semCFireKills twins are the no-embed
        # fallback (the same rows, one fire body). cfg = the port's fire
        # overlay index (0 MAP1_S05 / 1 MAP3_S05 / 2 MAP4_S01).
        "fireStarts": [{"step": r.get("step", 0),
                         "fnGroup": r.get("fnGroup", 0),
                         "mode": r.get("mode", 0),
                         "cfg": r.get("cfg", ""),
                         "cite": r["cite"], "fn": r["fn"],
                         "overlay": r["overlay"]}
                        for r in entry.get("fireStarts", [])],
        # W199 (the UFO spawn audit): the per-frame saucer rows -- the
        # five Channeling-Stone drivers' Particle_UfoSpawn sites (the
        # spawn args + the emitter count + the arg3 form; the tail=1
        # rows are UFO5's post-switch block under steps 10/12/13)
        "ufoSpawns": [{"step": r.get("step", 0),
                        "fnGroup": r.get("fnGroup", 0),
                        "sizeQ12": r.get("sizeQ12", 0),
                        "jitterQ12": r.get("jitterQ12", 0),
                        "flags": r.get("flags", 0),
                        "emitters": r.get("emitters", 1),
                        "tail": r.get("tail", 0),
                        "cite": r["cite"], "fn": r["fn"],
                        "overlay": r["overlay"]}
                       for r in entry.get("ufoSpawns", [])],
        "fireKills": [{"step": r.get("step", 0),
                        "fnGroup": r.get("fnGroup", 0),
                        "cite": r["cite"], "fn": r["fn"],
                        "overlay": r["overlay"]}
                       for r in entry.get("fireKills", [])],
        # W215 (glassvis): the cutscene glass break rows -- the driver
        # fns' own sharedFunc_800CCB8C_0_s01 call sites (glass.c:32-158,
        # the glass family's BREAK EVENT -- CAFE2's two cafe windows at
        # steps 15/17, map0_s01_events.c:688/:701; the consts
        # D_800CCA1C/D_800CCA28 @:570-571 / D_800CCA40/D_800CCA4C
        # @:573-574). breakIdx = the per-overlay source order (the port
        # module's own verbatim table index), overlay = the module's
        # family binding (the fire's cfg law); the o*/n* Q12 pairs = the
        # pane centre / normal point (the named VECTOR3 consts resolved
        # through the W208 sfxPosNamed order) and force/size/halfW/
        # halfH/grid the Q12 scalars -- the exact ints the engine passes.
        # The map7_s01 clock site (map7_s01_2.c:962) is a NON-driver map
        # event -- out of the corpus family by definition (the W208
        # glassfx A11 precedent).
        "glassBreaks": [{"step": r.get("step", 0),
                         "fnGroup": r.get("fnGroup", 0),
                         "overlay": r.get("overlay", ""),
                         "breakIdx": r.get("breakIdx", 0),
                         "slot": r.get("slot", 0),
                         "oxQ12": r.get("oxQ12", 0),
                         "oyQ12": r.get("oyQ12", 0),
                         "ozQ12": r.get("ozQ12", 0),
                         "nxQ12": r.get("nxQ12", 0),
                         "nyQ12": r.get("nyQ12", 0),
                         "nzQ12": r.get("nzQ12", 0),
                         "forceQ12": r.get("forceQ12", 0),
                         "sizeQ12": r.get("sizeQ12", 0),
                         "halfWQ12": r.get("halfWQ12", 0),
                         "halfHQ12": r.get("halfHQ12", 0),
                         "gridQ12": r.get("gridQ12", 0),
                         "oxSource": r.get("oxSource", ""),
                         "nxSource": r.get("nxSource", ""),
                         "cite": r["cite"], "fn": r["fn"]}
                        for r in entry.get("glassBreaks", [])],
        # W197 (vfxwire audit): the cutscene smoke stage rows -- the
        # func_800E7944 family (AMUSE1's parasite smoke: stage 0 the
        # verbatim config + the 28-slot seeded start, 1 the shrink + the
        # parasite follow switch, 2 the per-tick re-anchor, 3 the kill;
        # map6_s04_2.c:2515/:2521/:2528/:2534/:2543/:2657). dmsChara =
        # the emitter's DMS track (MSB/ICU, map6_s04_2.c:2703-2704) +
        # offQ12 = the bone offset in world space (the engine's Q8
        # SVECTOR * 16, :3998-4007); repeat "tick" = the stage-2
        # per-tick re-anchor, "entry" = the step-entry one-shot.
        "smokeStages": [{"step": r.get("step", 0),
                          "fnGroup": r.get("fnGroup", 0),
                          "stage": r.get("stage", 0),
                          "repeat": r.get("repeat", "entry"),
                          "dmsChara": r.get("dmsChara", ""),
                          "offQ12": r.get("offQ12") or [0, 0, 0],
                          "cite": r["cite"], "fn": r["fn"],
                          "overlay": r["overlay"]}
                         for r in entry.get("smokeStages", [])],
        # W207 (ENDSNOW): the cutscene weather rows -- the END family's
        # pre-switch EnvironmentSet(2,127) + the per-tick SystemUpdate
        # >= window (map7_s03_3.c:7258-7266/:7665-7673) + RSU's recipe
        # switches incl. the D0B18(6) cross-fade (map6_s00.c:184-186/
        # :236-237/:303-304). form "envSet"(arg0,arg1) / "sysUpdate"
        # (arg3: 0 the case-0 re-init at entry, "ne"+stepGe the per-tick
        # window arg3 = step != stepGe) / "target"(arg0 the D0B18);
        # overlay = the driver fn's compile overlay (the family binding).
        "weathers": [{"step": r.get("step", 0),
                       "fnGroup": r.get("fnGroup", 0),
                       "form": r.get("form", "envSet"),
                       "arg0": r.get("arg0", 0),
                       "arg1": r.get("arg1", 0),
                       "stepGe": r.get("stepGe", -1),
                       "repeat": r.get("repeat", "entry"),
                       "arg3": r.get("arg3", 0),
                       "arg3ne": 1 if r.get("arg3ne") else 0,
                       "cite": r["cite"], "fn": r["fn"],
                       "overlay": r["overlay"]}
                      for r in entry.get("weathers", [])],
        # W181 (blood audit): the cutscene blood family -- the splash /
        # pool / clear rows (func_8005F6B0 / func_800625F4 /
        # func_8005E70C, env_effects.c:782-1089/:1861-1882/:311-344). The
        # same two-source law as every family: the embed serves FIRST,
        # the compiled k_semCBloodSplashes/k_semCBloodPools/
        # k_semCBloodClears twins are the no-embed fallback. The splash
        # rows carry the engine's own repeat semantics (window =
        # re-fire every tick the timer is inside (winLoQ12, winHiQ12) --
        # the AMUSE1 helper func_800E73B4; interval = the accumulator
        # re-fire of LAST3 case 49; once = the one-shot).
        "bloodSplashes": [{"step": r.get("step", 0),
                            "fnGroup": r.get("fnGroup", 0),
                            "size": r.get("size", 0),
                            "type": r.get("type", 0),
                            "posMode": r.get("posMode", "npc0Offset"),
                            "repeat": r.get("repeat", "once"),
                            "dmsChara": r.get("dmsChara", ""),
                            "emitterNpc": r.get("emitterNpc", 0),
                            "offQ12": r.get("offQ12") or [0, 0, 0],
                            "winLoQ12": r.get("winLoQ12", 0),
                            "winHiQ12": r.get("winHiQ12", 0),
                            "intervalQ12": r.get("intervalQ12", 0),
                            "cite": r["cite"], "fn": r["fn"],
                            "overlay": r["overlay"]}
                           for r in entry.get("bloodSplashes", [])],
        "bloodPools": [{"step": r.get("step", 0),
                         "fnGroup": r.get("fnGroup", 0),
                         "x": r.get("x", 0.0), "y": r.get("y", 0.0),
                         "z": r.get("z", 0.0),
                         "radius": r.get("radius", 0),
                         "colorArg": r.get("colorArg", 0),
                         "growthArg": r.get("growthArg", 0),
                         "cite": r["cite"], "fn": r["fn"],
                         "overlay": r["overlay"]}
                        for r in entry.get("bloodPools", [])],
        "bloodClears": [{"step": r.get("step", 0),
                          "fnGroup": r.get("fnGroup", 0),
                          "filtered": 1 if r.get("filtered") else 0,
                          "cite": r["cite"], "fn": r["fn"],
                          "overlay": r["overlay"]}
                         for r in entry.get("bloodClears", [])],
        "timerSets": [{"step": r["step"], "var": r["var"],
                       "valueQ12": r["valueQ12"],
                       "valueF": r.get("valueF"),
                       "guard": guardcls(r.get("guard")),
                       "cite": r["cite"], "fn": r["fn"],
                       "overlay": r["overlay"],
                       "fnGroup": r.get("fnGroup", 0)}
                      for r in entry.get("timerSets", [])],
        "audioArrays": {k: dict(v) for k, v in
                        entry.get("arrays", {}).items()},
        "msgTexts": {k: (v if isinstance(v, str) else dict(v))
                    for k, v in entry.get("texts", {}).items()},
        "gaps": list(entry.get("gaps", [])),
        "driverFns": list(entry.get("driverFns", [])),
        "overlays": list(entry.get("overlays", [])),
        "semanticsLaw": SEM_LAW,
    }
    # W136-T4: THE A7 ROW FAMILIES — cams/boneCams/camShifts/dmsLoads/
    # machines/dmsIndex/jumps/agates/spawns2/skipGates, the compiled-table
    # shapes (the same rows k_semC* carry; the embed and the compiled
    # tables never disagree). The embed loader parses these keys, the
    # walk's consumption sites read them FIRST (the owner's GLB-alone
    # law — the room GLB is the only file the player needs).
    fields.update(a7_family_rows(name, entry))
    if not entry.get("gaps"):
        fields["gaps"] = []
    if name == "OPEN":
        fields["gaps"] = fields["gaps"] + [
            "OPEN: the driver fn (MapEvent_CutsceneOpening, map0_s00_2.c:"
            "72-234) is the DMS boot + walk only — the intro's message/"
            "audio sites live in the FOLLOW-ON map-event fns (MapEvent_"
            "CutsceneCherylSpotted etc., map0_s00_2.c:409-1170), outside "
            "the table's driver corpus; the PoC player's compiled s_openDriver "
            "(sh1_dms.c) walks them (the OPEN_DRIVER_LAW)."]
    return fields


def build_cutscenes_block(by_room_subset):
    """the SH1X.cutscenes object for the given rooms' DMS files."""
    drtab = parse_dr_tab_h()
    opens = open_driver_rows()
    boots = boot_sites()
    sem = load_driver_semantics()
    block = {}
    for room in sorted(by_room_subset):
        for name in sorted(by_room_subset[room]):
            src = os.path.join(ANIM, name + ".DMS")
            raw = open(src, "rb").read()
            boot, fileIdx = boots.get(name, ("", None))
            node = {
                "dmsBytes": base64.b64encode(raw).decode("ascii"),
                "dmsSize": len(raw),
                "dmsSha256": hashlib.sha256(raw).hexdigest(),
                "law": LAW_TMPL.format(boot=boot or "(the table's boot site)",
                                       NAME=name,
                                       fileIdx=fileIdx if fileIdx is not None
                                       else "?"),
            }
            if name == "OPEN":
                d = opens
                node["driver"] = {
                    "rows": [{"fromQ12": a, "rateQ12": b, "capQ12": c}
                             for a, b, c in d["rows"]],
                    "anims": [{"atQ12": a, "status": s} for a, s in d["anims"]],
                    "mapAnm": {"name": d["mapAnm"], "baseKf": d["baseKf"]},
                    "law": OPEN_DRIVER_LAW,
                }
            else:
                d = drtab.get(name)
                if d is None:
                    # the three not-yet-extracted files (HIDDEN1/KITCHEN1/
                    # LAST12 per gen_cutscene_drivers' fallback law): the
                    # driver node carries the empty schedule — a fresh
                    # consumer rides the single-rate fallback, exactly the
                    # compiled-table contract.
                    node["driver"] = {
                        "rows": [], "anims": [],
                        "mapAnm": None, "baseKf": 0,
                        "law": DRIVER_LAW + (" This file has no extracted "
                                             "rows yet (the gen_cutscene_"
                                             "drivers fallback law)."),
                    }
                else:
                    node["driver"] = {
                        "rows": [{"fromQ12": a, "rateQ12": b, "capQ12": c}
                                 for a, b, c in d["rows"]],
                        "anims": [{"atQ12": a, "status": s}
                                  for a, s in d["anims"]],
                        "mapAnm": ({"name": d["mapAnm"],
                                    "baseKf": d["baseKf"]}
                                   if d["mapAnm"] else None),
                        "law": DRIVER_LAW,
                    }
            # W122-A3: the pinned driver-semantics extension — msgs[]/
            # charaStates[]/spawns[]/waits[] (+ sfxCalls[] and the
            # provenance) merge into the SAME driver node; rows[]/anims[]/
            # mapAnm stay exactly as-is above.
            semf = semantics_fields(name, sem)
            if semf is not None:
                node["driver"].update(semf)
            else:
                node["driver"]["semanticsGaps"] = [
                    "no tools/driver_semantics.json entry for %s (the "
                    "gen_driver_semantics sweep did not cover it)" % name]
            block[name] = node
    return block


def family_census(driver_node):
    """the W136-T4 per-file family census — the emitter's own loud
    report of every row family the driver node carries (the embed
    completeness check: a family the census does not name is a family
    the walk will not arm on the GLB path)."""
    FAMS = ["rows", "anims", "msgs", "charaStates", "spawns", "waits",
            "sfxCalls", "sfxPoses", "sfxFalloffLoops", "timerSteps", "fades", "stepInc", "stepReset",
            "crossfades", "jumps", "agates", "dmsReads", "charaClears",
            "awaitAnims", "timerC6s", "timerSets", "timerMaxes",
            "lightIntensities", "lensFlares", "worldEnvPairs",
            "worldEnvTransitions", "worldEnvTransitionRates",
            "humLoops",
            "lightSets", "lightOrbitParams", "lightOrbits",
            "charaTransparents", "charaMaterialSets",

            "fireStarts", "fireKills", "glassBreaks", "smokeStages",
            "weathers",

            "fireStarts", "fireKills",
            "ufoSpawns",

            "bloodSplashes", "bloodPools", "bloodClears",
            "spawns2", "cams",
            "boneCams",
            "camShifts", "heroRotYs", "dmsLoads", "machines", "dmsIndex",
            "skipGates"]
    parts = []
    for f in FAMS:
        v = driver_node.get(f)
        n = len(v) if isinstance(v, list) else (1 if v else 0)
        parts.append("%d %s" % (n, f))
    return "driver table: " + ", ".join(parts)


def embed_room(glb_path, names, write=True):
    """embed one room GLB; returns (old_size, new_size, changed, report[])."""
    js_b, bin_b = read_glb(glb_path)
    js = json.loads(js_b.rstrip(b" "))
    old_size = os.path.getsize(glb_path)
    bin_md5 = hashlib.md5(bin_b).hexdigest()
    sh = (js.get("scenes") or [{}])[0].get("extras", {})
    shx = sh.get("SH1X")
    if not isinstance(shx, dict):
        raise SystemExit(f"{glb_path}: no scenes[0].extras.SH1X to extend")
    shx["cutscenes"] = build_cutscenes_block({os.path.basename(glb_path)[:-4]:
                                              names})
    # W136-T4: the per-file family census — the emitter's loud report
    # (every family the driver node carries, the completeness check)
    report = [f"embedded {len(names)} cutscene(s): "
              f"{', '.join(sorted(names))}"]
    for name in sorted(shx["cutscenes"]):
        report.append(f"    {name}: " +
                      family_census(shx["cutscenes"][name]["driver"]))
    new_js_b = serialize_json(js)
    # the walk gate: ONLY /scenes[0]/extras/SH1X/cutscenes may differ
    d = walk_diff(json.loads(js_b.rstrip(b" ")), js)
    bad = [x for x in d if not x[0].startswith(
        "/scenes[0]/extras/SH1X/cutscenes")]
    if bad:
        for x in d:
            log.error("DIFF %s %s %s -> %s", x[0], x[1],
                      str(x[2])[:40], str(x[3])[:40])
        raise SystemExit(f"{glb_path}: UNEXPECTED differences - refusing to write")
    if not d:
        # the census still reports (the W136-T4 completeness check holds
        # on the idempotent re-run too)
        return old_size, old_size, False, ["already current"] + report[1:]
    if not write:
        return old_size, old_size, True, report[:1] + [
            "(dry-run) would embed %d cutscene(s)" % len(names)] + report[1:]
    total = 12 + 8 + len(new_js_b) + (8 + len(bin_b) if bin_b else 0)
    out = struct.pack("<III", GLTF_MAGIC, 2, total)
    out += struct.pack("<II", len(new_js_b), CHUNK_JSON) + new_js_b
    if bin_b:
        out += struct.pack("<II", len(bin_b), CHUNK_BIN) + bin_b
    tmp = glb_path + ".w114r2.tmp"
    with open(tmp, "wb") as f:
        f.write(out)
    os.replace(tmp, glb_path)
    # ---- validate AFTER the swap: re-parse, BIN md5, the payload round-trip
    js2_b, bin2 = read_glb(glb_path)
    js2 = json.loads(js2_b.rstrip(b" "))
    if hashlib.md5(bin2).hexdigest() != bin_md5:
        raise SystemExit(f"{glb_path}: BIN chunk changed - CORRUPT WRITE")
    cs2 = (((js2.get("scenes") or [{}])[0].get("extras", {})
            .get("SH1X") or {}).get("cutscenes") or {})
    if set(cs2.keys()) != set(names):
        raise SystemExit(f"{glb_path}: the embedded cutscene set is wrong")
    for name in names:
        node = cs2[name]
        raw2 = base64.b64decode(node["dmsBytes"])
        src = open(os.path.join(ANIM, name + ".DMS"), "rb").read()
        if raw2 != src:
            raise SystemExit(f"{glb_path}: {name}.dmsBytes round-trip differs "
                             "from the rip file")
        if node["dmsSize"] != len(src):
            raise SystemExit(f"{glb_path}: {name}.dmsSize is wrong")
    new_size = os.path.getsize(glb_path)
    return old_size, new_size, True, report


def main():
    args = sys.argv[1:]
    # log law (W155): default WARNING (quiet success); -v INFO; -vv DEBUG.
    # The -v/-vv tokens are stripped so the manual flag parsing is untouched.
    _lvl = logging.WARNING
    _kept = []
    for _a in args:
        if _a in ("-v", "--verbose"):
            _lvl = logging.INFO
            continue
        if _a in ("-vv", "--debug"):
            _lvl = logging.DEBUG
            continue
        _kept.append(_a)
    args = _kept
    logging.basicConfig(level=_lvl, format="%(levelname)s %(message)s")
    dry = "--dry-run" in args
    only = None
    if "--rooms" in args:
        only = set(args[args.index("--rooms") + 1].split(","))
    glb_dir = os.path.join(ROOT, "glbs_all")
    if "--glb-dir" in args:
        glb_dir = os.path.join(ROOT, args[args.index("--glb-dir") + 1])
    pairs, by_room = dms_room_map()
    rooms = sorted(by_room)
    if only:
        unknown = only - set(rooms)
        if unknown:
            raise SystemExit("--rooms unknown: %s (the corpus rooms are %s)"
                             % (",".join(sorted(unknown)), ",".join(rooms)))
        rooms = [r for r in rooms if r in only]
    if not rooms:
        raise SystemExit("no rooms with DMS cutscenes (the DMS corpus is "
                         "absent or the tables are missing)")
    log.info("W114-R2: %d DMS file(s) -> %d room(s), glb dir %s%s",
             len(pairs), len(rooms), glb_dir, " (DRY RUN)" if dry else "")
    grand_old = grand_new = 0
    for room in rooms:
        path = os.path.join(glb_dir, room + ".glb")
        if not os.path.isfile(path):
            log.warning("%s: GLB MISSING at %s - SKIPPED (the "
                        "RUN_CUTSCENES degradation contract)", room, path)
            continue
        old, new, changed, report = embed_room(path, by_room[room],
                                                write=not dry)
        grand_old += old
        grand_new += new
        delta = new - old
        log.info("%s: %s", room, "; ".join(report))
        if changed:
            if dry:
                log.debug("%s: dry-run: %d B, %d cutscene(s) would be "
                          "embedded", room, old, len(by_room[room]))
            else:
                log.debug("%s: %d B -> %d B (delta %+d B, BIN md5 verified, "
                          "payload round-trip verified)", room, old, new,
                          delta)
    log.info("TOTAL: %d B -> %d B across the touched GLBs (delta %+d B)",
             grand_old, grand_new, grand_new - grand_old)
    return 0


if __name__ == "__main__":
    sys.exit(main())
