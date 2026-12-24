#!/usr/bin/env bash
# package_release.sh — build the batteries-included one-click test zips.
#
# Layout (identical for both platforms, so testing instructions match):
#   sh1x-poc-<tag>-linux.zip / sh1x-poc-<tag>-win.zip
#     RUN_THR.sh / RUN_THR.bat      — one-click: the THR street demo
#     RUN_HP0003.sh / RUN_HP0003.bat — one-click: the hospital corridor demo
#     RUN_SU0203.sh / RUN_SU0203.bat — one-click: the nightmare-school FAN demo
#     RUN_CUTSCENE.sh / RUN_CUTSCENE.bat — one-click: the OPENING cutscene
#                                       (OPEN.DMS + the auto-actor Harry,
#                                       the letterbox frame, the driver
#                                       script; Z browses the 44-scene
#                                       corpus, Tab picks another)
#     RUN_CUTSCENES.sh / RUN_CUTSCENES.bat — one-click: the WHOLE 44-file
#                                       DMS corpus (W102 — the PLURAL of
#                                       RUN_CUTSCENE: the menu / the NAME
#                                       arg / 'all'; each cutscene on
#                                       its AUTHORED room, derived from
#                                       tools/room_cutscene_table.json
#                                       + the DMS camera-track cell —
#                                       the W93-D OPEN.DMS->THRFF03 rule)
#     fog_poc / fog_poc.exe         — the engine binary
#     input/THRF9FD.glb + camdat.json   (GLBs are REGENERATED from the
#     input/HP0003.glb + hp_camdat.json  repo's base IPD/TIM/PLM files by
#     input/SU0203.glb + fan_camdat.json CURRENT tools/ipd2gltf.py, so
#     input/THRFF03.glb                the release always matches the
#                                        converter in the repo; THRFF03
#                                        ships as the staged GLB — the
#                                        OPENING's authored room)
#     input/anim/ (44 .DMS + the base/map/chara ANMs) + glbs_chara/ (the
#     4 chara GLBs: HERO/AR/SRL/COC) — the cutscene corpus
#     input/<ROOM>.glb x27 (W102)   — the corpus's authored rooms (the
#                                       derived DMS->room map above; a
#                                       cutscene whose room GLB is absent
#                                       is listed + skipped at run time)
#     README.txt TESTING.md ACKNOWLEDGEMENTS.md (from the repo, if present)
#
# Base files required in input/ (the ONLY game data the repo tracks):
#   THRF9FD.IPD THR_GLB.PLM BG_ETC.TIM THR000{1..4}F.TIM THR7201F/H.TIM
#   HP0003.IPD  HP1F011.TIM HP1F012.TIM HP1F01H.TIM
#   SU0203.IPD  SU1FTE{1,2,H}.TIM  (the nightmare-school fan room)
#
# The Windows zip ships BOTH scripts (.bat calls the exe; .sh kept for
# Git-Bash/WSL users). In the Linux zip the .bat files are dropped.
#
# Usage: bash tools/package_release.sh <tag> <out-dir> <linux-bin> [<win-bin>]
#        (LINUX_BIN=NONE for a windows-only package.)
# (from the repo root; safe in CI — needs coreutils + zip + python3.)
set -euo pipefail

TAG="${1:?usage: package_release.sh TAG OUTDIR LINUX_BIN [WIN_BIN]}"
OUT="${2:?missing out dir}"
LINUX_BIN="${3:?missing linux binary}"
WIN_BIN="${4:-}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

# absolutize OUT up front: the zip steps run inside subshells that cd into
# the staging dir, so a relative out-dir would resolve INSIDE the staging
# tree (or fail to create the zip at all).
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"

TMP="$OUT/pkg"
rm -rf "$TMP"
mkdir -p "$TMP/input"

# ---- W114-R1/W115: GLB_FACTORY_OUT — the CI GLB factory's fresh payload --------
# THE USER LAW: "You need to make the github worker build the glbs into the
# zip with the latest tools from the original files rather than just
# inputting them in yourself!"  When the factory (poc.yml :: glb-factory)
# runs this script, GLB_FACTORY_OUT points at the factory's out/ tree —
# out/glbs_all (the 493 rooms, converted from the staged CDN rip by THIS
# commit's tools/ipd2gltf.py) + out/glbs_chara (the 38 charas, converted by
# THIS commit's tools/ilm2gltf.py — the W118 ILM-basename naming law: a
# chara GLB is named by its source .ILM file basename; the 5 shared-ILM
# alias rows fold into their hosts).  Every $ROOT/glbs_all + $ROOT/glbs_chara
# reference below resolves through GLB_ALL_SRC/GLB_CHARA_SRC so
# the one-click zip's room/chara payload is the FRESH conversion, never a
# prebuilt tracked file.
# W115: the tracked prebuilt glbs_all/ + glbs_chara/ are DELETED from the
# repo (the owner's cleanup order — the factory is the ONLY producer).
# The DEFAULT resolution now expects the release zip's payload unzipped at
# the repo root (sh1-glbs-full-<tag>.zip carries exactly glbs_all/ +
# glbs_chara/, restoring the paths the engine + every test default
# probes).  Neither source present = a LOUD die with the exact remedy.
GLB_ALL_SRC="$ROOT/glbs_all"
GLB_CHARA_SRC="$ROOT/glbs_chara"
if [ -n "${GLB_FACTORY_OUT:-}" ]; then
    [ -d "$GLB_FACTORY_OUT/glbs_all" ] || {
        echo "package_release.sh: GLB_FACTORY_OUT=$GLB_FACTORY_OUT has no glbs_all/ — the factory's room payload is missing" >&2; exit 1; }
    [ -d "$GLB_FACTORY_OUT/glbs_chara" ] || {
        echo "package_release.sh: GLB_FACTORY_OUT=$GLB_FACTORY_OUT has no glbs_chara/ — the factory's chara payload is missing" >&2; exit 1; }
    GLB_ALL_SRC="$GLB_FACTORY_OUT/glbs_all"
    GLB_CHARA_SRC="$GLB_FACTORY_OUT/glbs_chara"
    echo "package_release.sh: GLB factory payload ACTIVE — rooms from $GLB_ALL_SRC, charas from $GLB_CHARA_SRC (fresh conversions from the staged game rip)"
elif [ ! -d "$ROOT/glbs_all" ] || [ ! -d "$ROOT/glbs_chara" ]; then
    echo "package_release.sh: no GLB payload — the tracked prebuilt GLBs are gone (W115, the owner's" >&2
    echo "  cleanup law: the CI factory is the only producer).  REMEDY: download" >&2
    echo "  sh1-glbs-full-<tag>.zip from the newest sh-clock/PoC release and unzip" >&2
    echo "  it at the repo root (it restores glbs_all/ + glbs_chara/ exactly)," >&2
    echo "  or export GLB_FACTORY_OUT=<dir> with the factory's own out/ tree." >&2
    exit 1
fi

# W110: the .bat emission contract — CRLF line endings + ASCII-only text.
# cmd.exe's batch parser is specified for CRLF-terminated lines; the zip's
# .bat files were emitted LF-only (the cat > heredoc) with UTF-8 em dashes
# in the rem comments, and RUN_CUTSCENES.bat — the ONLY bat in the package
# with multi-line parenthesized blocks + call :subroutines + set /p — was
# never once executed on a real cmd.exe (the W102 remain "the .bat needs a
# REAL Windows box run", never cleared; the win-zip CI step only ran
# `unzip -l`). The owner's "RUN_CUTSCENES.bat fails instantly" report is
# that untested surface shipping. Every .bat write now goes through
# bat_text: the em/en dashes + ellipsis fold to ASCII, any other non-ASCII
# byte degrades to '-', and every line ends \r\n. The self-assert at the
# end of the script FAILS the packaging if any staged .bat regresses.
bat_text() {  # $1 = dst, $2 = mode (w|a); stdin = the LF heredoc text
    # the text is consumed FIRST (cat): the python step below feeds its own
    # heredoc on stdin, so the caller's stream must be drained up front —
    # both the `bat_text ... <<'EOF'` and the `bat_text ... < FILE` forms.
    local _bt_tmp
    _bt_tmp=$(mktemp) || return 1
    cat > "$_bt_tmp"
    python3 - "$1" "$2" "$_bt_tmp" <<'PY'
import sys
dst, mode, src = sys.argv[1], sys.argv[2], sys.argv[3]
raw = open(src, 'rb').read().decode('utf-8', 'replace')
for a, b in (('\u2014', '-'), ('\u2013', '-'),
              ('\u2026', '...'), ('\u00b7', '.')):
    raw = raw.replace(a, b)
raw = ''.join(c if ord(c) < 128 else '-' for c in raw)  # ASCII, hard
lines = raw.replace('\r\n', '\n').split('\n')
body = '\r\n'.join(lines)
with open(dst, 'a' if mode == 'a' else 'w', newline='') as f:
    f.write(body)
PY
    local _bt_rc=$?
    rm -f "$_bt_tmp"
    return $_bt_rc
}

# the self-assert: every staged .bat is CRLF-terminated + pure ASCII (the
# W99 discipline — a regression fails the packaging LOUDLY, not in the
# owner's cmd.exe window)
assert_bats_crlf_ascii() {
    python3 - "$1" <<'PY'
import glob, sys
bad = []
for p in sorted(glob.glob(sys.argv[1] + '/*.bat')):
    b = open(p, 'rb').read()
    if not b:
        bad.append((p, 'empty file')); continue
    if b.count(b'\n') != b.count(b'\r\n'):
        bad.append((p, 'a LF-only line (no CR)'))
    if not b.endswith(b'\r\n'):
        bad.append((p, 'the last line lacks the CRLF terminator'))
    try:
        b.decode('ascii')
    except UnicodeDecodeError as e:
        bad.append((p, 'non-ASCII byte at %d' % e.start))
if bad:
    for p, why in bad:
        print('package_release.sh: %s is not a well-formed cmd.exe batch: %s'
              % (p, why), file=sys.stderr)
    sys.exit(1)
PY
}

# W110: does a room GLB carry content the ENGINE boots? At least one
# node in the default scene's node graph must reference a mesh with
# primitives — OR (W149, the RSU boot law) the graph itself is non-empty:
# the v51 empty-cell stub (RSUFF05.glb — the RSU row's derived room, a
# zero-model IPD) carries ONE identity root node and BOOTS now that
# scene_load_glb_q accepts a nodeful-but-meshless GLB verbatim to the
# engine's law (WorldMap_ChunkInit map.c:659-702 loads the zero-model
# chunk with no gate; WorldMap_Draw map.c:1348 iterates modelOrder zero
# times — the room draws nothing, the cutscene runs over a black screen).
# The old form refused it with the loader's retired "GLB has no drawable
# meshes" gate and the menu row degraded; the THRFF03 name exemption was
# the same class's precedent. Exit 0 = bootable, 1 = not.
glb_has_drawable_meshes() {  # $1 = the .glb path
    python3 - "$1" <<'PY'
import json, struct, sys
try:
    d = open(sys.argv[1], 'rb').read()
    jlen = struct.unpack('<I', d[12:16])[0]
    js = json.loads(d[20:20 + jlen])
    nodes = js.get('nodes') or []
    roots = (js.get('scenes') or [{}])[js.get('scene', 0)].get('nodes') or []
    meshes = js.get('meshes') or []
    def walk(ni):
        if not isinstance(ni, int) or ni < 0 or ni >= len(nodes):
            return False
        n = nodes[ni] or {}
        if 'mesh' in n:
            m = meshes[n['mesh']] if n['mesh'] < len(meshes) else {}
            if m.get('primitives'):
                return True
        for c in (n.get('children') or []):
            if walk(c):
                return True
        return False
    if any(walk(r) for r in roots):
        sys.exit(0)
    # W149: nodeful-but-meshless = the v51 empty-cell stub — bootable
    # (scene_load_glb_q's accepted zero-model chunk). The root must
    # RESOLVE to a real node (a hostile rootful-but-nodeless graph is
    # the R9 class the loader itself rejects).
    sys.exit(0 if any(isinstance(r, int) and 0 <= r < len(nodes)
                      for r in roots) else 1)
except Exception:
    sys.exit(1)   # unreadable/invalid GLB: not drawable (the guarded skip)
PY
}

# --- regenerate the GLBs from the repo's BASE files with the CURRENT
# converter (deterministic emission; roundtrip-proven byte-identity to the
# source IPDs). Working copies go to a scratch dir, never into input/.
# W114-R1: with GLB_FACTORY_OUT the FIVE DEMO ROOMS come from the factory's
# fresh out/glbs_all (converted from the staged rip with the same CURRENT
# converter) — the worker builds them, nothing prebuilt is reused. ---
GLB_DIR="$OUT/glbs"
rm -rf "$GLB_DIR"
mkdir -p "$GLB_DIR"
if [ -n "${GLB_FACTORY_OUT:-}" ]; then
    for r in THRF9FD HP0003 SU0203 DRU0100 SPU0401; do
        [ -f "$GLB_ALL_SRC/$r.glb" ] || {
            echo "package_release.sh: factory payload missing $r.glb (GLB_ALL_SRC=$GLB_ALL_SRC)" >&2; exit 1; }
        install -m 644 "$GLB_ALL_SRC/$r.glb" "$GLB_DIR/"
    done
    echo "package_release.sh: the 5 demo rooms staged from the GLB factory payload"
else
    python3 "$ROOT/tools/ipd2gltf.py" --input "$ROOT/input" \
        --output "$GLB_DIR" --rooms THRF9FD,HP0003,SU0203,DRU0100,SPU0401 >/dev/null
    for r in THRF9FD HP0003 SU0203 DRU0100 SPU0401; do
        [ -f "$GLB_DIR/$r.glb" ] || {
            echo "package_release.sh: converter produced no $r.glb" >&2; exit 1; }
    done
fi

# --- batteries: the three sample scenes (THR street + HP0003 hospital
# + SU0203 nightmare-school fan room) ---
install -m 644 "$GLB_DIR/THRF9FD.glb" "$TMP/input/"
install -m 644 "$ROOT/input/camdat.json" "$TMP/input/"
install -m 644 "$GLB_DIR/HP0003.glb" "$TMP/input/"
install -m 644 "$ROOT/input/hp_camdat.json" "$TMP/input/"
install -m 644 "$GLB_DIR/SU0203.glb" "$TMP/input/"
install -m 644 "$ROOT/input/fan_camdat.json" "$TMP/input/"
# v40: the SEWER water room (DR_WAVE floor + waterZones + the flashlight —
# the environment that reacts to the user light: glints + caustic ring on
# the water) and the TOWN-CENTER TV room (tvNoise paint, all 10 screens).
install -m 644 "$GLB_DIR/DRU0100.glb" "$TMP/input/"
install -m 644 "$ROOT/input/sewer_camdat.json" "$TMP/input/"
install -m 644 "$GLB_DIR/SPU0401.glb" "$TMP/input/"
install -m 644 "$ROOT/input/tv_camdat.json" "$TMP/input/"

# --- W99: the map-message FONT16 atlas (the cutscene subtitles render —
# the OPENING's terminal messages). Missing here = the CI one-click
# cutscene test renders without glyphs AND the package differs from the
# repo boot (input/FONT16.TIM is a tracked asset). ---
if [ -f "$ROOT/input/FONT16.TIM" ]; then
    install -m 644 "$ROOT/input/FONT16.TIM" "$TMP/input/"
else
    echo "package_release.sh: input/FONT16.TIM missing — the map messages render without glyphs (timing still exact)" >&2
fi

# --- W68-a4 fix: the anim testbed. v43 (507d27e) added RUN_ANIMS.sh /
# RUN_ANIMS.bat / ANIMS.md / glbs_anim to BOTH zip lists below but never
# staged them into the packaging dir — zip -q silently skips unmatched
# names (exit 0), so every release zip since v43 shipped WITHOUT the
# animation suite.  W99-a: f704ada deleted animtests/; W115: glbs_anim
# (the stale prebuilt anim-suite corpus) is DELETED with the rest of the
# tracked prebuilt GLBs — the anim suite now runs against the FACTORY
# payload in CI (poc.yml) and the sh1-glbs-full zip carries the corpus.
# The whole optional block (RUN_ANIMS launchers + glbs_anim) is RETIRED;
# zip-list names removed below so the zip never references a corpus it
# cannot carry. ---

# --- W98: the CUTSCENE suite — the OPENING one-click (the authored room
# THRFF03 + OPEN.DMS + the auto-actor Harry: the letterbox frame, the
# driver script's per-step rate schedule, the map ANM) + the full 44-file
# DMS corpus + the 4 chara GLBs so the Z browser / Tab rows can arm any
# staged scene (the same files the repo boots with). ---
if [ ! -f "$ROOT/input/anim/OPEN.DMS" ]; then
    echo "package_release.sh: input/anim/OPEN.DMS missing — cannot stage the cutscene suite" >&2
    exit 1
fi
mkdir -p "$TMP/input/anim" "$TMP/glbs_chara"
install -m 644 "$ROOT"/input/anim/*.DMS "$TMP/input/anim/"
for f in HB_BASE.ANM HB_M0S00.ANM AR.ANM COC.ANM SRL.ANM; do
    [ -f "$ROOT/input/anim/$f" ] && install -m 644 "$ROOT/input/anim/$f" "$TMP/input/anim/"
done
# V47 audit (W10-A INFO-2 hardening): the cutscene suite is REQUIRED (the
# OPEN.DMS check above hard-exits) — a missing chara corpus must fail
# LOUDLY with intent, not as a bare "install: cannot stat
# 'glbs_chara/*.glb'" under set -e (the same failure signature that hid
# the W99-a breakage for five releases).
# W114-R1: the chara corpus stages from GLB_CHARA_SRC — the GLB factory's
# fresh 38-chara conversion when GLB_FACTORY_OUT is set (the W118 naming
# law: one <ILM-stem>.glb per ILM; the shared-ILM rows fold in), the tracked
# glbs_chara/ by default.
ls "$GLB_CHARA_SRC"/*.glb >/dev/null 2>&1 || {
    echo "package_release.sh: glbs_chara/*.glb missing — the cutscene suite needs the 4 chara GLBs (the Z browser / Tab rows arm them)" >&2
    exit 1
}
install -m 644 "$GLB_CHARA_SRC"/*.glb "$TMP/glbs_chara/"
[ -f "$GLB_ALL_SRC/THRFF03.glb" ] || [ -f "$ROOT/glbs/THRFF03.glb" ] || {
    echo "package_release.sh: THRFF03.glb (the OPENING's authored room) not found" >&2
    exit 1
}
THRFF03_SRC="$GLB_ALL_SRC/THRFF03.glb"
[ -f "$THRFF03_SRC" ] || THRFF03_SRC="$ROOT/glbs/THRFF03.glb"
install -m 644 "$THRFF03_SRC" "$TMP/input/THRFF03.glb"

# --- W102: the CUTSCENE CORPUS launchers (RUN_CUTSCENES.sh/.bat — the
# PLURAL of RUN_CUTSCENE: the whole 44-file DMS corpus, each cutscene
# booted on its AUTHORED room). The DMS -> room mapping is DERIVED here,
# at package time, by the rule that proved OPEN.DMS -> THRFF03 (W93-D:
# the DMS camera-track POSITION extent -> the 40 m cell -> the room whose
# name encodes the cell; the area tag from the cutscene's overlay binding
# in tools/room_cutscene_table.json + tools/room_env_table.json). The
# derived rooms are STAGED into the zip's input/ so the corpus is actually
# testable from the package; a room whose GLB is missing degrades at BOTH
# ends (stage: not copied + a note; run: the launcher lists the cutscene
# as '(room GLB not in this package)' and skips it — NO error, NO crash). ---
CUTSCENE_MAP="$TMP/cutscene_map.txt"
if python3 - "$ROOT" "$GLB_ALL_SRC" > "$CUTSCENE_MAP" <<'PY'
import collections, json, math, os, struct, sys
root, glb_all_src = sys.argv[1], sys.argv[2]
anim = os.path.join(root, 'input', 'anim')
try:
    cut = json.load(open(os.path.join(root, 'tools', 'room_cutscene_table.json')))
    env = json.load(open(os.path.join(root, 'tools', 'room_env_table.json')))
except Exception:
    sys.exit(1)
if not os.path.isdir(anim):
    sys.exit(1)
# overlay -> the dominant area tag of its bound rooms (room_env_table)
ov_tags = collections.defaultdict(collections.Counter)
for room, row in env.items():
    if isinstance(row, dict) and 'overlay' in row and len(room) >= 6:
        ov_tags[row['overlay']][room[:-4]] += 1
# DMS -> overlay (tools/room_cutscene_table.json; first row wins — the boot site)
dms_ov = {}
for ov, rows in cut.get('overlays', {}).items():
    for row in rows:
        key = str(row.get('dms', '')).upper()
        if key.endswith('.DMS'):
            key = key[:-4]          # the map + launchers key on the bare name
        dms_ov.setdefault(key, ov)
# the rooms that actually exist (the env census + any staged GLB corpus;
# W114-R1: glbs_all resolves through the factory payload first)
real = set(env.keys())
for d in (glb_all_src, os.path.join(root, 'glbs')):
    if os.path.isdir(d):
        real |= {f[:-4] for f in os.listdir(d) if f.endswith('.glb')}
for f in sorted(os.listdir(anim)):
    name = f.upper()
    if not name.endswith('.DMS'):
        continue
    name = name[:-4]
    ov = dms_ov.get(name)
    tags = ov_tags.get(ov)
    if not ov or not tags:
        continue          # not a tabled cutscene — no authored room on record
    try:
        d = open(os.path.join(anim, f), 'rb').read()
        ox, oy, oz = struct.unpack_from('<iii', d, 12)      # s_DmsHeader.origin
        k, = struct.unpack_from('<h', d, 28)                # cameraEntry.kfCount
        ko, = struct.unpack_from('<I', d, 40)               # cameraEntry.kfOffset
        xs, zs = [], []
        for i in range(k):                                  # 8 x Q8 fields/row
            kf = struct.unpack_from('<8h', d, ko + 16 * i)
            xs.append((kf[0] + ox) / 256.0)                # pos x, Q8 -> m
            zs.append((kf[2] + oz) / 256.0)                # pos z, Q8 -> m
    except Exception:
        continue
    # the W93-D cell law: the midpoint of the camera POSITION extent,
# 40 m per cell (terrain.h CHUNK_SIZE; world_map.c ConvertHexToS8)
    cx = math.floor((min(xs) + max(xs)) / 2 / 40.0)
    cz = math.floor((min(zs) + max(zs)) / 2 / 40.0)
    tag = tags.most_common(1)[0][0]
    room = '%s%02X%02X' % (tag, cx & 0xFF, cz & 0xFF)
    if room not in real:
        continue          # not a room the game/census knows — degrade
    print(name, room)
PY
then
    :
else
    echo "package_release.sh: cutscene-map derivation failed — RUN_CUTSCENES degrades to 'authored room unknown'" >&2
    : > "$CUTSCENE_MAP"
fi
# stage the corpus's authored rooms (guarded, exactly the THRFF03 class:
# a missing GLB is SKIPPED with a note, the launcher degrades at run time).
# W110: the guard now ALSO covers the PRESENT-BUT-EMPTY room GLB — the
# derived room whose GLB parses but carries no drawable meshes (the
# RSU -> RSUFF05 case: a void cell with 0 meshes). The old form staged
# RSUFF05.glb, the launcher booted it, and the engine's scene_load_glb
# refused ("GLB has no drawable meshes" -> exit 1) — the menu row died
# INSTANTLY with the console window closing. A room GLB with no drawable
# content was treated exactly like a missing one: not staged + a note, the
# launcher lists the cutscene as '(room GLB not in this package)' and
# skips it — the W102 degradation contract. W149 (audit/w149-rsu-boot)
# closed the root cause itself: scene_load_glb_q now accepts a NODEFUL-
# but-meshless GLB verbatim to the engine's law (WorldMap_ChunkInit
# map.c:659-702 loads the zero-model chunk with no gate; WorldMap_Draw
# map.c:1348 iterates modelOrder zero times), so the RSUFF05 row BOOTS —
# and the helper stages every nodeful room GLB, retiring the W102
# degradation for the empty-cell class (the THRFF03 exemption's own law,
# generalized).
for room in $(sed -n 's/^\S* //p' "$CUTSCENE_MAP" | sort -u); do
    [ -n "$room" ] || continue
    [ -f "$TMP/input/$room.glb" ] && continue
    # W114-R1: GLB_ALL_SRC (the factory payload when GLB_FACTORY_OUT is
    # set) is searched FIRST; the tracked glbs_all/ + glbs/ stay the
    # fallback so the degradation contract never changes.
    if [ -f "$GLB_ALL_SRC/$room.glb" ]; then
        if [ "$room" = "THRFF03" ] || glb_has_drawable_meshes "$GLB_ALL_SRC/$room.glb"; then
            install -m 644 "$GLB_ALL_SRC/$room.glb" "$TMP/input/"
        else
            echo "package_release.sh: $room.glb (a cutscene corpus authored room) has no drawable meshes — not staged; RUN_CUTSCENES lists its cutscene(s) as '(room GLB not in this package: $room)'" >&2
        fi
    elif [ -f "$ROOT/glbs_all/$room.glb" ]; then
        if [ "$room" = "THRFF03" ] || glb_has_drawable_meshes "$ROOT/glbs_all/$room.glb"; then
            install -m 644 "$ROOT/glbs_all/$room.glb" "$TMP/input/"
        else
            echo "package_release.sh: $room.glb (a cutscene corpus authored room) has no drawable meshes — not staged; RUN_CUTSCENES lists its cutscene(s) as '(room GLB not in this package: $room)'" >&2
        fi
    elif [ -f "$ROOT/glbs/$room.glb" ]; then
        install -m 644 "$ROOT/glbs/$room.glb" "$TMP/input/"
    else
        echo "package_release.sh: $room.glb (a cutscene corpus authored room) not found — RUN_CUTSCENES lists its cutscene(s) as '(room GLB not in this package)'" >&2
    fi
done

# --- W105: the mapLink NEIGHBOR staging (the related-maps test) ----------
# The engine's mapLink merge (sh1x_load_neighbors, src/sh1_sh1x_ot.c) loads
# every <room>.glb sitting NEXT TO the active room's GLB — the 8 grid
# neighbors the SH1X.mapLink EXTRAs declare (the ripper's
# WorldMap_MakeGrid derivation, ipd2gltf.py:_room_maplink). The release
# used to stage ONLY the authored rooms, so every open-area cutscene
# showed the map EDGE as a sharp cliff — the owner's report. Stage one
# ring of neighbors for EVERY staged room so the camera looking toward
# the edge sees the continuation. A neighbor missing from glbs_all is a
# guarded skip (the engine's own graceful no-op contract holds — a
# missing neighbor file at run time renders nothing extra, no error).
python3 - "$ROOT" "$TMP" "$GLB_ALL_SRC" <<'PY'
import json, os, shutil, struct, sys
root, tmp, glb_all_src = sys.argv[1], sys.argv[2], sys.argv[3]
def neighbors_of(path):
    try:
        with open(path, 'rb') as f:
            data = f.read()
        jlen = struct.unpack('<I', data[12:16])[0]
        js = json.loads(data[20:20 + jlen])
        ml = (js.get('scenes') or [{}])[0].get('extras', {}).get('SH1X', {}).get('mapLink')
        if not isinstance(ml, dict):
            return []
        return [nb['file'] for nb in (ml.get('neighbors') or [])
                if isinstance(nb, dict) and nb.get('file')]
    except Exception:
        return []
staged = {f for f in os.listdir(os.path.join(tmp, 'input')) if f.endswith('.glb')}
seen, added = set(staged), 0
# ONE RING ONLY (the engine's 3x3 chunk set — WorldMap_MakeGrid's 8
# grid neighbors of the ACTIVE room; the merge never loads level 2, so
# staging it would only bloat the zip). The fog hides a neighbor's own
# far edge — the game's own streaming loads exactly this ring.
for cur in sorted(staged):
    for nb in neighbors_of(os.path.join(glb_all_src, cur)):
        if nb in seen or not nb.endswith('.glb'):
            continue
        seen.add(nb)
        src = os.path.join(glb_all_src, nb)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(tmp, 'input', nb))
            os.chmod(os.path.join(tmp, 'input', nb), 0o644)
            added += 1
        else:
            print('package_release.sh: neighbor %s not in glbs_all — '
                  'graceful no-op at run time' % nb, file=sys.stderr)
print('package_release.sh: staged %d mapLink neighbor rooms (+%d authored)'
      % (added, len(staged)))
# W106-b note (W115): the glbs_anim demo-corpus neighbor law is retired
# with the corpus itself — the isdir guard below now sees no glbs_anim/ in
# the packaging dir (the W115 deletion), so the loop is a no-op.  Kept as a
# guarded no-op for one release window in case a staged glbs_anim reappears
# (the map-edge-cliff law it implements is still the runtime's own).
anim_added = 0
if os.path.isdir(os.path.join(tmp, 'glbs_anim')):
    for cur in sorted(f for f in os.listdir(os.path.join(tmp, 'glbs_anim'))
                      if f.endswith('.glb')):
        for nb in neighbors_of(os.path.join(glb_all_src, cur)):
            if not nb.endswith('.glb'):
                continue
            dst = os.path.join(tmp, 'glbs_anim', nb)
            if os.path.isfile(dst):
                continue
            srcf = os.path.join(glb_all_src, nb)
            if os.path.isfile(srcf):
                shutil.copy2(srcf, dst)
                os.chmod(dst, 0o644)
                anim_added += 1
            else:
                print('package_release.sh: anim neighbor %s not in glbs_all '
                      '— graceful no-op at run time' % nb, file=sys.stderr)
print('package_release.sh: staged %d glbs_anim mapLink neighbor rooms'
      % anim_added)
PY

# --- the engine ---
if [ "$LINUX_BIN" = "NONE" ] || [ ! -f "$LINUX_BIN" ]; then
    :   # windows-only packaging: no linux binary/zip
else
    install -m 755 "$LINUX_BIN" "$TMP/fog_poc"
fi

# --- one-click runners (THR: shipped camdat; HP0003: hospital camdat) ---
write_run_thr_sh() {
cat > "$TMP/RUN_THR.sh" <<'EOF'
#!/bin/sh
# One-click: the outdoor street scene (fog/snow/night/flashlight demo).
# Deterministic self-test:  ./RUN_THR.sh --test  (writes shots/SELFTEST_THR.png)
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc --glb input/THRF9FD.glb --camdat input/camdat.json \
        --input input --shot t=10.5,file=SELFTEST_THR.png
fi
exec ./fog_poc --glb input/THRF9FD.glb --camdat input/camdat.json --input input
EOF
chmod 755 "$TMP/RUN_THR.sh"
}
write_run_hp_sh() {
cat > "$TMP/RUN_HP0003.sh" <<'EOF'
#!/bin/sh
# One-click: the hospital corridor (interior day env, light snow — the map's
# own field_17=1 boot recipe; MAP3_S00 is snow-compiled, particle.c:64-68).
# Deterministic self-test:  ./RUN_HP0003.sh --test  (writes shots/SELFTEST_HP0003.png)
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc --glb input/HP0003.glb --camdat input/hp_camdat.json \
        --input input --shot t=6,file=SELFTEST_HP0003.png
fi
exec ./fog_poc --glb input/HP0003.glb --camdat input/hp_camdat.json --input input
EOF
chmod 755 "$TMP/RUN_HP0003.sh"
}
write_run_fan_sh() {
cat > "$TMP/RUN_SU0203.sh" <<'EOF'
#!/bin/sh
# One-click: the nightmare-school FAN room (SU0203 — the FAN_HIDE spinRng
# propAnims, verbatim map1_s02.c; night pair {7,4} + Harry's flashlight).
# Deterministic self-test:  ./RUN_SU0203.sh --test  (writes shots/SELFTEST_SU0203.png)
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc --glb input/SU0203.glb --camdat input/fan_camdat.json \
        --input input --shot t=2.0,file=SELFTEST_SU0203.png
fi
exec ./fog_poc --glb input/SU0203.glb --camdat input/fan_camdat.json --input input
EOF
chmod 755 "$TMP/RUN_SU0203.sh"
}
write_run_dr_sh() {
cat > "$TMP/RUN_DRU0100.sh" <<'EOF'
#!/bin/sh
# One-click: the SEWER water pier (DRU0100 — DR_WAVE floor + waterZones;
# the flashlight follows the camera: the glints + the caustic ring react
# to the light as it moves — THE user-light water demo).
# Deterministic self-test:  ./RUN_DRU0100.sh --test (writes shots/SELFTEST_DRU0100.png)
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc --glb input/DRU0100.glb --camdat input/sewer_camdat.json \
        --input input --shot t=6,file=SELFTEST_DRU0100.png
fi
exec ./fog_poc --glb input/DRU0100.glb --camdat input/sewer_camdat.json --input input
EOF
chmod 755 "$TMP/RUN_DRU0100.sh"
}
write_run_tv_sh() {
cat > "$TMP/RUN_SPU0401.sh" <<'EOF'
#!/bin/sh
# One-click: the TOWN-CENTER TV wall (SPU0401 — the tvNoise paint, all
# 10 screens: the LCG static + the channel switching + the flicker).
# Deterministic self-test:  ./RUN_SPU0401.sh --test (writes shots/SELFTEST_SPU0401.png)
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc --glb input/SPU0401.glb --camdat input/tv_camdat.json \
        --input input --shot t=6,file=SELFTEST_SPU0401.png
fi
exec ./fog_poc --glb input/SPU0401.glb --camdat input/tv_camdat.json --input input
EOF
chmod 755 "$TMP/RUN_SPU0401.sh"
}
write_run_bats() {
bat_text "$TMP/RUN_THR.bat" w <<'EOF'
@echo off
rem One-click: the outdoor street scene (fog/snow/night/flashlight demo).
rem Deterministic self-test:  RUN_THR.bat --test  (writes shots\SELFTEST_THR.png)
cd /d "%~dp0"
if "%1"=="--test" goto test
fog_poc.exe --glb input\THRF9FD.glb --camdat input\camdat.json --input input
goto :eof
:test
fog_poc.exe --glb input\THRF9FD.glb --camdat input\camdat.json --input input --shot t=10.5,file=SELFTEST_THR.png
EOF
bat_text "$TMP/RUN_HP0003.bat" w <<'EOF'
@echo off
rem One-click: the hospital corridor (interior day env, light snow — the map's
rem own field_17=1 boot recipe; MAP3_S00 is snow-compiled, particle.c:64-68).
rem Deterministic self-test:  RUN_HP0003.bat --test  (writes shots\SELFTEST_HP0003.png)
cd /d "%~dp0"
if "%1"=="--test" goto test
fog_poc.exe --glb input\HP0003.glb --camdat input\hp_camdat.json --input input
goto :eof
:test
fog_poc.exe --glb input\HP0003.glb --camdat input\hp_camdat.json --input input --shot t=6,file=SELFTEST_HP0003.png
EOF
bat_text "$TMP/RUN_SU0203.bat" w <<'EOF'
@echo off
rem One-click: the nightmare-school FAN room (the FAN_HIDE spinRng propAnims).
rem Deterministic self-test:  RUN_SU0203.bat --test  (writes shots\SELFTEST_SU0203.png)
cd /d "%~dp0"
if "%1"=="--test" goto test
fog_poc.exe --glb input\SU0203.glb --camdat input\fan_camdat.json --input input
goto :eof
:test
fog_poc.exe --glb input\SU0203.glb --camdat input\fan_camdat.json --input input --shot t=2.0,file=SELFTEST_SU0203.png
EOF
bat_text "$TMP/RUN_DRU0100.bat" w <<'EOF'
@echo off
rem One-click: the SEWER water pier (DRU0100 — the flashlight water demo).
rem Deterministic self-test:  RUN_DRU0100.bat --test  (writes shots\SELFTEST_DRU0100.png)
cd /d "%~dp0"
if "%1"=="--test" goto test
fog_poc.exe --glb input\DRU0100.glb --camdat input\sewer_camdat.json --input input
goto :eof
:test
fog_poc.exe --glb input\DRU0100.glb --camdat input\sewer_camdat.json --input input --shot t=6,file=SELFTEST_DRU0100.png
EOF
bat_text "$TMP/RUN_SPU0401.bat" w <<'EOF'
@echo off
rem One-click: the TOWN-CENTER TV wall (SPU0401 — the tvNoise paint).
rem Deterministic self-test:  RUN_SPU0401.bat --test  (writes shots\SELFTEST_SPU0401.png)
cd /d "%~dp0"
if "%1"=="--test" goto test
fog_poc.exe --glb input\SPU0401.glb --camdat input\tv_camdat.json --input input
goto :eof
:test
fog_poc.exe --glb input\SPU0401.glb --camdat input\tv_camdat.json --input input --shot t=6,file=SELFTEST_SPU0401.png
EOF
}

write_run_cutscene_sh() {
cat > "$TMP/RUN_CUTSCENE.sh" <<'EOF'
#!/bin/sh
# One-click: the OPENING cutscene (OPEN.DMS on the authored room THRFF03 —
# the DMS camera track + the auto-actor Harry walking + the letterbox frame
# + the driver script's rate schedule + the fade-in; the map ANM plays at
# the 26->72 phase). Z disarms/re-arms, Tab opens the scene browser (the
# 44-file corpus is staged), Left/Right scrub, Up/Down rate.
# Deterministic self-test:  ./RUN_CUTSCENE.sh --test  (writes shots/SELFTEST_CUTSCENE.png)
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc --glb input/THRFF03.glb --cutscene-mode OPEN --input input \
        --shot t=4,file=SELFTEST_CUTSCENE.png
fi
exec ./fog_poc --glb input/THRFF03.glb --cutscene-mode OPEN --input input
EOF
chmod 755 "$TMP/RUN_CUTSCENE.sh"
}
write_run_cutscene_bat() {
bat_text "$TMP/RUN_CUTSCENE.bat" w <<'EOF'
@echo off
rem One-click: the OPENING cutscene (OPEN.DMS on the authored room THRFF03).
rem Z disarms/re-arms, Tab opens the scene browser (44 scenes staged),
rem Left/Right scrub, Up/Down rate.
rem Deterministic self-test:  RUN_CUTSCENE.bat --test  (writes shots\SELFTEST_CUTSCENE.png)
cd /d "%~dp0"
if "%1"=="--test" goto test
fog_poc.exe --glb input\THRFF03.glb --cutscene-mode OPEN --input input
if errorlevel 1 pause
goto :eof
:test
fog_poc.exe --glb input\THRFF03.glb --cutscene-mode OPEN --input input --shot t=4,file=SELFTEST_CUTSCENE.png
if errorlevel 1 pause
EOF
}

# W102: the CORPUS launchers (the PLURAL of RUN_CUTSCENE) — RUN_CUTSCENES.sh
# + RUN_CUTSCENES.bat. The DMS -> authored-room case/if tables are generated
# from $CUTSCENE_MAP (derived above); the RUNTIME room check degrades a
# cutscene whose room GLB is not in the package to a printed note + skip
# (NO error, NO crash — the 'all' run keeps going). Every engine reference is
# literally `./fog_poc ` (trailing space) so the win zip's Git-Bash sed
# rewrite s|\./fog_poc |./fog_poc.exe |g catches ALL of them.
write_run_cutscenes_sh() {
cat > "$TMP/RUN_CUTSCENES.sh" <<'EOF'
#!/bin/sh
# One-click: the WHOLE cutscene corpus — the 44 .DMS files, each booted on
# its AUTHORED room (the DMS camera-track position extent -> the 40 m cell
# -> the room whose name encodes the cell — the W93-D rule that proved
# OPEN.DMS -> THRFF03; derived from tools/room_cutscene_table.json at
# package time).
#   ./RUN_CUTSCENES.sh            interactive menu (pick by number or name)
#   ./RUN_CUTSCENES.sh OPEN       boot one cutscene directly by name
#   ./RUN_CUTSCENES.sh all        play every staged cutscene in order
#   ./RUN_CUTSCENES.sh --test     deterministic self-test (CI): OPEN on
#                                 THRFF03 -> shots/SELFTEST_CUTSCENES.png
# In-session keys: Z disarms/re-arms, Tab opens the scene browser,
# Left/Right scrub 1 s, Up/Down rate, SPACE pause, ESC quits a scene
# (the 'all' run advances to the next one).
cd "$(dirname "$0")"
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
    echo "usage: RUN_CUTSCENES.sh [NAME | all | --test]"
    echo "  (no argument: the interactive corpus menu — number or name)"
    exit 0
fi
if [ ! -x ./fog_poc ]; then
    echo "RUN_CUTSCENES: ./fog_poc not found (run from the extracted zip root)" >&2
    exit 0
fi
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc --glb input/THRFF03.glb --cutscene-mode OPEN --input input \
        --shot t=4,file=SELFTEST_CUTSCENES.png
fi

# the corpus: every staged input/anim/*.DMS (the release ships all 44)
CUTSCENES=""
for f in input/anim/*.DMS; do
    [ -f "$f" ] || continue
    n=${f##*/}
    CUTSCENES="$CUTSCENES ${n%.DMS}"
done

# the authored room of a cutscene (empty = not on record; a room whose GLB
# is absent from the package is reported and skipped at run time)
room_of() {
    case "$1" in
EOF
    while read -r dms room; do
        [ -n "$dms" ] || continue
        printf '    %s) echo %s ;;\n' "$dms" "$room" >> "$TMP/RUN_CUTSCENES.sh"
    done < "$CUTSCENE_MAP"
cat >> "$TMP/RUN_CUTSCENES.sh" <<'EOF'
    esac
}

run_one() {
    room=$(room_of "$1")
    if [ -z "$room" ]; then
        echo "RUN_CUTSCENES: $1 — authored room not on record (skipped; Tab can still arm it on any booted room)"
        return 0
    fi
    if [ ! -f "input/$room.glb" ]; then
        echo "RUN_CUTSCENES: $1 — room GLB not in this package ($room) — skipped"
        return 0
    fi
    echo "=== $1 on its authored room $room ==="
    ./fog_poc --glb "input/$room.glb" --cutscene-mode "$1" --input input
}

sel="${1:-}"
if [ -z "$sel" ]; then
    n_total=0
    for n in $CUTSCENES; do n_total=$((n_total+1)); done
    echo "Silent Hill 1 PoC — the cutscene corpus ($n_total file(s), each on its authored room)"
    i=0
    for n in $CUTSCENES; do
        i=$((i+1))
        room=$(room_of "$n")
        if [ -z "$room" ]; then
            printf '  %2d) %-12s (authored room unknown)\n' "$i" "$n"
        elif [ -f "input/$room.glb" ]; then
            printf '  %2d) %-12s (room %s)\n' "$i" "$n" "$room"
        else
            printf '  %2d) %-12s (room GLB not in this package: %s)\n' "$i" "$n" "$room"
        fi
    done
    echo "   a) ALL — play every staged cutscene in order"
    echo "   q) quit"
    printf 'Pick a cutscene (number or name): '
    read sel || { echo; exit 0; }
fi
sel=$(printf '%s' "$sel" | tr '[:lower:]' '[:upper:]')
[ -n "$sel" ] || exit 0
[ "$sel" = "Q" ] && exit 0
if [ "$sel" = "A" ] || [ "$sel" = "ALL" ]; then
    for n in $CUTSCENES; do
        run_one "$n"
    done
    exit 0
fi
picked=""
case "$sel" in
*[!0-9]*)
    for n in $CUTSCENES; do
        u=$(printf '%s' "$n" | tr '[:lower:]' '[:upper:]')
        [ "$u" = "$sel" ] && { picked="$n"; break; }
    done
    ;;
*)
    i=0
    for n in $CUTSCENES; do
        i=$((i+1))
        [ "$i" = "$sel" ] && { picked="$n"; break; }
    done
    ;;
esac
if [ -z "$picked" ]; then
    echo "RUN_CUTSCENES: '$sel' is not a cutscene in this package (see the menu: ./RUN_CUTSCENES.sh)" >&2
    exit 0
fi
run_one "$picked"
EOF
chmod 755 "$TMP/RUN_CUTSCENES.sh"
}
write_run_cutscenes_bat() {
bat_text "$TMP/RUN_CUTSCENES.bat" w <<'EOF'
@echo off
rem One-click: the WHOLE cutscene corpus - the 44 .DMS files, each booted
rem on its AUTHORED room (the camera-track cell -> the room name; the rule
rem that proved OPEN.DMS -> THRFF03).
rem   RUN_CUTSCENES.bat            interactive menu (number or name)
rem   RUN_CUTSCENES.bat OPEN       boot one cutscene directly by name
rem   RUN_CUTSCENES.bat all        play every staged cutscene in order
rem   RUN_CUTSCENES.bat --test     deterministic self-test (OPEN on THRFF03)
rem In-session keys: Z disarm/re-arm, Tab scene browser, Left/Right scrub,
rem Up/Down rate, SPACE pause, ESC quits a scene ('all' advances).
cd /d "%~dp0"
setlocal enabledelayedexpansion
if /i "%~1"=="--test" goto test
if /i "%~1"=="--help" goto help
if /i "%~1"=="-h" goto help
if not exist fog_poc.exe (
    echo RUN_CUTSCENES: fog_poc.exe not found ^(run from the extracted zip root^)
    exit /b 0
)
if not exist "input\anim\*.DMS" (
    echo RUN_CUTSCENES: no .DMS files in input\anim ^(nothing to play^)
    exit /b 0
)
set "SEL=%~1"
if not "%~1"=="" goto resolve

:menu
set "IDX=0"
echo Silent Hill 1 PoC - the cutscene corpus (each .DMS on its authored room)
for %%F in ("input\anim\*.DMS") do (
    set /a IDX+=1
    call :roomof %%~nF
    if exist "input\!ROOM!.glb" (
        echo   !IDX!^) %%~nF  ^(room !ROOM!^)
    ) else if not "!ROOM!"=="" (
        echo   !IDX!^) %%~nF  ^(room GLB not in this package: !ROOM!^)
    ) else (
        echo   !IDX!^) %%~nF  ^(authored room unknown^)
    )
)
echo   a^) ALL - play every staged cutscene in order
echo   q^) quit
set "SEL="
set /p SEL=Pick a cutscene ^(number or name^): 
if not defined SEL exit /b 0

:resolve
if /i "!SEL!"=="a" goto all
if /i "!SEL!"=="all" goto all
if /i "!SEL!"=="q" exit /b 0
set "PICK="
set "IDX=0"
for %%F in ("input\anim\*.DMS") do (
    set /a IDX+=1
    if /i "!SEL!"=="%%~nF" set "PICK=%%~nF"
    if "!SEL!"=="!IDX!" set "PICK=%%~nF"
)
if not defined PICK (
    echo RUN_CUTSCENES: '!SEL!' is not a cutscene in this package
    exit /b 0
)
call :run !PICK!
exit /b 0

:all
for %%F in ("input\anim\*.DMS") do call :run %%~nF
exit /b 0

:run
call :roomof %~1
if "!ROOM!"=="" (
    echo RUN_CUTSCENES: %~1 - authored room not on record ^(skipped^)
    goto :eof
)
if not exist "input\!ROOM!.glb" (
    echo RUN_CUTSCENES: %~1 - room GLB not in this package ^(!ROOM!^) - skipped
    goto :eof
)
echo === %~1 on its authored room !ROOM! ===
fog_poc.exe --glb "input\!ROOM!.glb" --cutscene-mode %~1 --input input
if errorlevel 1 pause
goto :eof

:roomof
set "ROOM="
EOF
    while read -r dms room; do
        [ -n "$dms" ] || continue
        printf 'if /i "%%~1"=="%s" set "ROOM=%s"\r\n' "$dms" "$room" >> "$TMP/RUN_CUTSCENES.bat"
    done < "$CUTSCENE_MAP"
    bat_text "$TMP/RUN_CUTSCENES.bat" a <<'EOF'
goto :eof

:test
if not exist "input\THRFF03.glb" (
    echo RUN_CUTSCENES: input\THRFF03.glb ^(the --test authored room^) not found
    exit /b 0
)
fog_poc.exe --glb input\THRFF03.glb --cutscene-mode OPEN --input input --shot t=4,file=SELFTEST_CUTSCENES.png
if errorlevel 1 pause
exit /b 0

:help
echo usage: RUN_CUTSCENES.bat [NAME ^| all ^| --test]
echo   (no argument: the interactive corpus menu - number or name)
exit /b 0
EOF
}

cat > "$TMP/README.txt" <<'EOF'
Silent Hill 1 PoC — one-click test build (see TESTING.md).
  Linux/macOS :  ./RUN_THR.sh        (street demo)   ./RUN_HP0003.sh
                 ./RUN_SU0203.sh    (nightmare-school FAN demo)
                 ./RUN_DRU0100.sh   (SEWER water + the flashlight demo)
                 ./RUN_SPU0401.sh   (town-center TV wall demo)
                 ./RUN_CUTSCENE.sh  (the OPENING cutscene — Harry walks,
                 the letterbox frame, the camera track; Z disarms, Tab
                 browses the 44 staged scenes, Left/Right scrub)
                 ./RUN_CUTSCENES.sh (the WHOLE 44-file cutscene corpus,
                 each .DMS booted on its authored room — the interactive
                 menu, a direct NAME, or 'all' for the sequential run)
  Windows     :  RUN_THR.bat                          RUN_HP0003.bat
                 RUN_SU0203.bat    RUN_DRU0100.bat    RUN_SPU0401.bat
                 RUN_CUTSCENE.bat  RUN_CUTSCENES.bat
Deterministic self-test (renders a PNG, no window):
  ./RUN_THR.sh --test ; ./RUN_HP0003.sh --test ; ./RUN_SU0203.sh --test
  ./RUN_DRU0100.sh --test ; ./RUN_SPU0401.sh --test
  ./RUN_CUTSCENE.sh --test ; ./RUN_CUTSCENES.sh --test
This project is 100% AI Slop / Vibe Coded and is non-commercial.
CODE is GPL; included assets are NOT — they are copyrighted by Konami,
non-commercial use only. See ACKNOWLEDGEMENTS.md.
EOF

for f in TESTING.md ACKNOWLEDGEMENTS.md TOOLS.md; do
    [ -f "$ROOT/$f" ] && install -m 644 "$ROOT/$f" "$TMP/"
done

write_run_thr_sh
write_run_hp_sh
write_run_fan_sh
write_run_dr_sh
write_run_tv_sh
write_run_cutscene_sh
write_run_cutscenes_sh
write_run_bats
write_run_cutscene_bat
write_run_cutscenes_bat

# W110: the ship gate — no .bat leaves this script unless it is a
# well-formed cmd.exe batch file (CRLF-terminated lines, ASCII-only).
assert_bats_crlf_ascii "$TMP"

# --- the Linux zip (sh runners + binary + docs; .bat dropped) ---
if [ "$LINUX_BIN" != "NONE" ] && [ -f "$LINUX_BIN" ]; then
    rm -f "$OUT/sh1x-poc-$TAG-linux.zip"
    ( cd "$TMP" && zip -q -r "$OUT/sh1x-poc-$TAG-linux.zip" \
        README.txt TESTING.md ACKNOWLEDGEMENTS.md TOOLS.md \
        RUN_THR.sh RUN_HP0003.sh RUN_SU0203.sh RUN_DRU0100.sh RUN_SPU0401.sh \
        RUN_CUTSCENE.sh RUN_CUTSCENES.sh \
        glbs_chara \
        fog_poc input )
fi
# RUN_CUTSCENES.sh is deliberately NOT removed here — the win zip step
# below rewrites ITSELF (the .exe sed) instead of re-catting it, so the
# linux-zip copy must survive until then.
rm -f "$TMP/RUN_THR.sh" "$TMP/RUN_HP0003.sh" "$TMP/RUN_SU0203.sh" \
      "$TMP/RUN_DRU0100.sh" "$TMP/RUN_SPU0401.sh" "$TMP/RUN_CUTSCENE.sh"

if [ -n "$WIN_BIN" ] && [ -f "$WIN_BIN" ]; then
    install -m 755 "$WIN_BIN" "$TMP/fog_poc.exe"
    # Windows zip keeps the .bat runners and .sh companions for
    # Git-Bash/WSL users (they invoke fog_poc.exe); rebuild the .sh
    # (the linux zip step consumed them) pointing at the exe:
    cat > "$TMP/RUN_THR.sh" <<'EOF'
#!/bin/sh
# Git-Bash/WSL runner for the Windows build.
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc.exe --glb input/THRF9FD.glb --camdat input/camdat.json --input input --shot t=10.5,file=SELFTEST_THR.png
fi
exec ./fog_poc.exe --glb input/THRF9FD.glb --camdat input/camdat.json --input input
EOF
    chmod 755 "$TMP/RUN_THR.sh"
    cat > "$TMP/RUN_HP0003.sh" <<'EOF'
#!/bin/sh
# Git-Bash/WSL runner for the Windows build.
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc.exe --glb input/HP0003.glb --camdat input/hp_camdat.json --input input --shot t=6,file=SELFTEST_HP0003.png
fi
exec ./fog_poc.exe --glb input/HP0003.glb --camdat input/hp_camdat.json --input input
EOF
    chmod 755 "$TMP/RUN_HP0003.sh"
    cat > "$TMP/RUN_SU0203.sh" <<'EOF'
#!/bin/sh
# Git-Bash/WSL runner for the Windows build (nightmare-school FAN room).
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc.exe --glb input/SU0203.glb --camdat input/fan_camdat.json --input input --shot t=2.0,file=SELFTEST_SU0203.png
fi
exec ./fog_poc.exe --glb input/SU0203.glb --camdat input/fan_camdat.json --input input
EOF
    chmod 755 "$TMP/RUN_SU0203.sh"
    cat > "$TMP/RUN_DRU0100.sh" <<'EOF'
#!/bin/sh
# Git-Bash/WSL runner for the Windows build (SEWER water pier).
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc.exe --glb input/DRU0100.glb --camdat input/sewer_camdat.json --input input --shot t=6,file=SELFTEST_DRU0100.png
fi
exec ./fog_poc.exe --glb input/DRU0100.glb --camdat input/sewer_camdat.json --input input
EOF
    chmod 755 "$TMP/RUN_DRU0100.sh"
    cat > "$TMP/RUN_SPU0401.sh" <<'EOF'
#!/bin/sh
# Git-Bash/WSL runner for the Windows build (town-center TV wall).
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc.exe --glb input/SPU0401.glb --camdat input/tv_camdat.json --input input --shot t=6,file=SELFTEST_SPU0401.png
fi
exec ./fog_poc.exe --glb input/SPU0401.glb --camdat input/tv_camdat.json --input input
EOF
    chmod 755 "$TMP/RUN_SPU0401.sh"
    # W115: the win zip's RUN_ANIMS.sh sed block is retired with the anim
    # corpus (animtests/ deleted at f704ada; glbs_anim deleted W115) — the
    # runner never staged, the name is out of the zip list below.
    # W98: the win zip's RUN_CUTSCENE.sh (Git-Bash/WSL) — the exe form
    cat > "$TMP/RUN_CUTSCENE.sh" <<'EOF'
#!/bin/sh
# Git-Bash/WSL runner for the Windows build (the OPENING cutscene).
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc.exe --glb input/THRFF03.glb --cutscene-mode OPEN --input input --shot t=4,file=SELFTEST_CUTSCENE.png
fi
exec ./fog_poc.exe --glb input/THRFF03.glb --cutscene-mode OPEN --input input
EOF
    chmod 755 "$TMP/RUN_CUTSCENE.sh"
    # W102: the win zip's RUN_CUTSCENES.sh (Git-Bash/WSL) — the .exe sed
    # rewrite, the RUN_ANIMS treatment (every engine reference in the
    # generated launcher is literally `./fog_poc ` with a trailing space,
    # so the one sed catches them all; guarded so a missing staged copy
    # degrades to 'not shipped' instead of an empty runner — the W99
    # lesson — though write_run_cutscenes_sh() always creates it).
    if [ -f "$TMP/RUN_CUTSCENES.sh" ]; then
        sed 's|\./fog_poc |./fog_poc.exe |g' "$TMP/RUN_CUTSCENES.sh" \
            > "$TMP/RUN_CUTSCENES.exe.sh"
        mv "$TMP/RUN_CUTSCENES.exe.sh" "$TMP/RUN_CUTSCENES.sh"
        chmod 755 "$TMP/RUN_CUTSCENES.sh"
    fi
    ( cd "$TMP" && zip -q -r "$OUT/sh1x-poc-$TAG-win.zip" \
        README.txt TESTING.md ACKNOWLEDGEMENTS.md TOOLS.md \
        RUN_THR.bat RUN_HP0003.bat RUN_SU0203.bat RUN_DRU0100.bat RUN_SPU0401.bat \
        RUN_CUTSCENE.bat RUN_CUTSCENES.bat \
        RUN_THR.sh RUN_HP0003.sh RUN_SU0203.sh RUN_DRU0100.sh RUN_SPU0401.sh \
        RUN_CUTSCENE.sh RUN_CUTSCENES.sh \
        glbs_chara \
        fog_poc.exe input )
fi

echo "=== zips ==="
ls -la "$OUT"/sh1x-poc-$TAG-*.zip 2>/dev/null || echo "(no zips produced: no linux binary, no windows binary)"
if [ -f "$OUT/sh1x-poc-$TAG-linux.zip" ]; then
    echo "=== contents (linux) ==="
    unzip -l "$OUT/sh1x-poc-$TAG-linux.zip"
fi
if [ -f "$OUT/sh1x-poc-$TAG-win.zip" ]; then
    echo "=== contents (win) ==="
    unzip -l "$OUT/sh1x-poc-$TAG-win.zip"
fi
