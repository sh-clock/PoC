#!/usr/bin/env python3
"""glbs_extras_refresh.py — refresh STALE SH1X extras blocks in shipped GLBs
through the ripper's OWN emission functions (no manual value authoring).

W63 (f3): the shipped GLB sets (glbs_v33 / glbs_anim) were emitted at various
ripper vintages. Two extras blocks can go stale against the CURRENT decomp
data without any geometry change:

  * SH1X.env        — emitted from tools/room_env_table.json. The W59
                      "accurate room-original environments" fix (15eaefc)
                      corrected the table (36 rain+ -> none, 2 snow+ -> none
                      + particle.c:64-73 MAP_PARTICLE_HAS_* citations) but
                      shipped GLBs emitted BEFORE that commit still carry
                      the stale weather label + src citation.
  * SH1X.propAnims  — emitted from the _PROP_ANIMS catalog. The v27
                      posPerInst-first-cell attach rule under-attached the
                      carousel horse sineBob entries (the engine adds them
                      OVERLAY-WIDE: map6_s04_2.c:3546-3645 has NO
                      PLAYER_IN_MAP_CHUNK; the per-frame add is gated by the
                      event flags + the per-instance
                      Vw_AabbVisibleInScreenCheck only). The W63-f3 ripper
                      fix restores the tag-manifest attach.

W63 (v4a): two more stale-block classes ride the same mechanism:

  * SH1X.plm.version / .isLoaded — W63-v4a fixed the _sh1x_plm byte-swap
                      (s4 F-s4-1: version <- header_raw[1], isLoaded <-
                      header_raw[2], per s_LmHeader lm.h:36-39; the old code
                      read @2/@3, so every shipped GLB carries version:0
                      and isLoaded:<materialCount>). Both are pure
                      functions of the embedded plm.headerRaw — recomputed
                      with the exact fixed-emitter indices.
  * v48 write-only node extras — the v48 RIP wave dropped two write-only
                      node-extras fields that no consumer reads (fog_poc.c
                      parses but never reads either):
                        RIP-8 (D4-5) add_seq        (ipd2gltf.py:7090)
                        RIP-9 (D4-4) propAnimPosed (ipd2gltf.py:7270)
                      The shipped GLB sets predate v48 and still carry both.

W68-a6 (item iv, the W65-stress-4 corpus-uniformity finding):

  * SH1X.env.particleCompile — carried by only 18/60 of the shipped
                      wallpaper GLBs (the W59-era pre-PoC converter; the
                      18 elevator-scene re-rips: ER FD/FE/FF x3 + HP 9),
                      absent from the other 42. The current ipd2gltf.py
                      never emitted it (git log -S proves). No engine
                      reads it (PoC src/, wallpaper cpp/, wallpaper Java,
                      lively: zero hits); the ONE consumer (camtrack.html
                      sh1xEnvDefaults) re-derives the same value from the
                      verbatim decomp lists when the key is absent
                      (verified 493/493 vs the table, 18/18 GLB values
                      vs the table, and both lists verbatim vs
                      particle.c:64-73). Dropping it from the 18 restores
                      the wallpaper corpus to 0/60 with zero semantic
                      change (render A/B byte-identical).
                      W68-v5 CORRECTION of a6's claim: the SAME 18/60
                      carry the key in the PoC glbs_v33 corpus and 5/28 in
                      glbs_anim, and 18/60 in the lively corpus — for
                      repo-wide uniformity the SAME --w59 drop must be
                      applied to those corpora too (coordinator queue;
                      all checks above re-derived by v5 on the wallpaper
                      18 + the PoC corpus census).

This tool refreshes ONLY those blocks, in place, through the CURRENT
ripper's own _room_env() / _room_prop_anims() (imported from
tools/ipd2gltf.py — the same code path a re-emission runs), and REFUSES to
write unless every other JSON value is byte-identical. It is the faithful
equivalent of re-running the ripper on the affected inputs when the
original conversion corpus (the full room roster that also feeds the
mapLink neighbor derivation) is no longer available — the GLB itself is
the byte-identical IPD+TIM source (tools/tests/sh1x_roundtrip.py proof).

W77 (--env-fx): the shipped GLBs predate the W76 overlay-bound effect
texture emission (ipd2gltf._OVERLAY_ENV_FX / _room_env_fx — MAP0_S01
Glass, MAP1_S05 Fire|Ef, MAP3_S05/MAP4_S01 Fire, MAP4_S05 Blood), so the
rooms of those overlays carry NO SH1X.envEffects. The mode ADDS the block
through the ripper's own _room_env_fx(room) for ONLY those families
(ENV_FX_ALLOWED_FAMILIES); the DR/DRU/SU water blocks (WaterRefract /
Water, the DR_WAVE / WATER.TIM payload carriers) are never touched — the
mode has no resolver and refuses them by family name. The intended diff
for this mode is exactly /scenes[0]/extras/SH1X/envEffects.

Per file it prints the intended delta and exits non-zero on ANY unexpected
difference (the JSON chunk must round-trip byte-identically apart from the
declared fields).

W87 (--fire-tex): the Fire-family rooms' SH1X.fireTex block (the VERBATIM
FIRE.TIM effect sheet emitted by ipd2gltf._room_fire_tex — 128x136 4bpp +
2 CLUT rows, uploaded by the engine at VRAM (832,120) with CLUT rows
(224,8)/(224,9), env_effects.c:209-212). The shipped glbs_v33/glbs_anim
Fire rooms (ER0401/HU01FF/SU00FF) predate the W87 emission fix and two of
them are STALE-BIN vintages the ripper cannot re-emit byte-identically,
so this mode adds the block surgically (BIN chunk untouched). The resolver
comes from --tim-root (FIRE.TIM is an engine-common TIM, not in input/);
the emitted block is byte-faithful to src/fire_tim_data.h (the same
VERBATIM TIM — tools/tests/check_firetex_faithful.py), so the consumer's
load-time override (sh1_scene.c, the waterTex contract) is a no-op and
the render is unchanged. The intended diff for this mode is exactly
/scenes[0]/extras/SH1X/fireTex.

W87-V5 (--tv-paint): the tvNoise rooms' SH1X.tvPaint block (the
func_800D88C8 screen-paint tables emitted by ipd2gltf._tv_paint_extras —
the 10 corner pairs + the 16 style records + the flicker constants + the
palette strip: TV1/TV2/TV3.TIM CLUT rows 0..11 x 0..15 and the room's own
first three PLM TIMs' pixel rows). The W87-V5 catalog fix restores the
SPU0301 tvNoise attach (map4_s03.c:1777-1782 — the TV tick runs while the
player is in chunk (3,1) OR (4,1)), so SPU0301 needs BOTH its propAnims
entry (--anims) and the paint block this mode adds. The strip is rebuilt
through the ripper's own function from the GLB's OWN plm.materials tex
order + the --tim-root resolver (TV1-3.TIM are engine-common; the room
TIMs ride the same roots) — validated byte-identical against the shipped
SPU0401 block (the reconstruction input is emission-identical to a fresh
rip's room.plm.tex_names). The intended diff is exactly
/scenes[0]/extras/SH1X/tvPaint.

W78 (--map-data): the mode now also carries the overlay's MAP EVENTS
(s_EventData MAP_EVENTS[] + g_MapEventFuncs[], map_events.{c,h} + header.c)
and CHARA SPAWNS (s_SpawnInfo charaSpawnInfos[2][16] + charaGroupIds,
chara_spawns.{h,inc} + header.c) under the same SH1X.mapData block — the
intended diff stays exactly /scenes[0]/extras/SH1X/mapData. The map0_s00
overlay (the .inc-named tables W76 skipped) is now parsed, so its rooms
gain the whole block; it is inserted at the ripper's emission position
(after env, before mapLink).

W87-G (--fx-tex + --fx-tex-dir DIR): the effect-TEXTURE blocks
(SH1X.fireTex/glassTex/acidTex/smokeTex — the fireTex contract for the
four effect families). The shipped GLB sets predate the W87-G emitters
(glass/acid/smoke had no emitter at any vintage; the fire emitter's
width gate rejected the authentic 128x136 FIRE.TIM), so 0/288 shipped
GLBs carry any of them. The mode ADDs/refreshes the blocks through the
ripper's own emitters with the build_sh1x family gates (the room's
effectTexFlag + SH1X.env.overlay binding); the TIM payloads resolve from
the given dir (the game data CDN TIM/ mirror or the repo's input/).
The intended diff is exactly the four block paths; everything else
refuses the write.

W95-C2 (--audio + --snd-root DIR): the AMBIENT AUDIO block
(scenes[0].extras.SH1X.audio — the W95 stack). The corpus GLBs were
converted before the W95 audio emission existed (ipd2gltf --audio landed
at dc8a892 with the emission ON by default), and a full re-conversion
would needlessly touch the BIN chunks; this mode injects/replaces ONLY
the SH1X.audio sub-block through the ripper's own _room_audio(room,
resolver, report) — the exact code path a fresh rip runs (the VAB
parse, the SdVoKeyOn tone-selection law, the SPU ADPCM decode, the WAV
emit + the boot-play verdict) — with a resolver whose search roots
include the rip's SND dir (--snd-root; the 34 ambient .VAB banks the
audio_bed_table overlays reference). The block is emitted for EVERY
room in tools/audio_bed_table.json (a no-bed room legitimately carries
audio.bed == [] — the per-map VAB identity + the event data still
ride); rooms absent from the table keep no block (the documented
absence). The intended diff is exactly /scenes[0]/extras/SH1X/audio.
"""
import argparse
import base64
import importlib.util
import json
import logging
import os
import re
import struct
import sys

log = logging.getLogger("glbs_extras_refresh")

HERE = os.path.dirname(os.path.abspath(__file__))      # .../tools

_spec = importlib.util.spec_from_file_location("ipd2gltf",
                                               os.path.join(HERE, "ipd2gltf.py"))
ipd2gltf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ipd2gltf)

GLTF_MAGIC = 0x46546C67
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942

ENV_ALLOWED_FIELDS = ("weather", "src", "particleCompile")   # W63-f3 + W76
PLM_ALLOWED_FIELDS = ("version", "isLoaded")  # W63-v4a: the ONLY editable plm fields
# W77: the --env-fx mode. The shipped GLBs predate the W76 ripper change
# that emits the OVERLAY-bound effect textures (ipd2gltf._OVERLAY_ENV_FX /
# _room_env_fx: MAP0_S01 Glass, MAP1_S05 Fire|Ef, MAP3_S05/MAP4_S01 Fire,
# MAP4_S05 Blood) — they carry NO SH1X.envEffects for those rooms. The
# mode ADDS/refreshes the block through the ripper's own _room_env_fx(room)
# for ONLY those families. The DR/DRU/SU water blocks (effectTexFlag
# WaterRefract / Water — the DR_WAVE / WATER.TIM payload carriers) are
# NEVER touched: their emission needs the resolver payload the refresh has
# no source for, and the family gate below refuses them by name.
ENV_FX_ALLOWED_FAMILIES = ("Fire", "Fire|Ef", "Glass", "Blood")
ENV_FX_PATH = "/scenes[0]/extras/SH1X/envEffects"
# W87: the --fire-tex mode. The shipped Fire-family rooms (glbs_v33/glbs_anim
# — ER0401/HU01FF/SU00FF) carry the W77 --env-fx envEffects block but their
# GLBs predate the fireTex emission fix, and two of them (ER0401/HU01FF)
# are STALE-BIN vintages the current ripper cannot re-emit byte-identically
# (the corpus recipe's documented drift class — e.g. ER0401's shipped BIN
# lacks the THRCF3.TIM meshes), so the surgical refresh is the only path
# that keeps their BIN chunks byte-identical. The mode ADDS/refreshes
# SH1X.fireTex through the ripper's own _room_fire_tex(room, resolver) —
# the resolver comes from --tim-root (FIRE.TIM is engine-common, not in
# input/); the intended diff is exactly /scenes[0]/extras/SH1X/fireTex.
# The block is BYTE-FAITHFUL to src/fire_tim_data.h (the VERBATIM disc
# FIRE.TIM since W87) — tools/tests/check_firetex_faithful.py — so the
# consumer's load-time override (sh1_scene.c, the waterTex contract) is a
# no-op and the render is unchanged.
FIRE_TEX_PATH = "/scenes[0]/extras/SH1X/fireTex"
# W87-V5: the --tv-paint mode. The tvNoise rooms carry the paint block
# from the v36 emission (SPU0401) — or lost it with the vintage tag-manifest
# spread (SPU0301: its GLB was refreshed by df11aa7 AFTER the v36 pos-cell
# attach change, so it carries neither the propAnims entry nor the paint).
# The strip needs the resolver (TV1/TV2/TV3.TIM + the room's own TIMs —
# --tim-root); the intended diff is exactly /scenes[0]/extras/SH1X/tvPaint.
TV_PAINT_PATH = "/scenes[0]/extras/SH1X/tvPaint"
# W95-C2: the --audio mode (SH1X.audio — the ambient audio block). The
# corpus predates the W95 emission (ipd2gltf --audio bed, landed dc8a892);
# the block is injected/replaced through the ripper's OWN _room_audio
# with a resolver over the rip's SND dir (--snd-root). build_sh1x emits
# the block immediately before userLight, so the insert anchors there;
# the intended diff is exactly /scenes[0]/extras/SH1X/audio.
AUDIO_PATH = "/scenes[0]/extras/SH1X/audio"


class _TvPaintRoom:
    """The ipd2gltf._tv_paint_extras room standin. The ripper function
    reads only room.name (the resolver's room arg) and room.plm.tex_names
    [:3] (the s_LmHeader texture-table order). On the refresh path the
    same order comes from the GLB's OWN SH1X.plm.materials[].name — the
    identical table the ripper parsed at emission (validated: rebuilding
    SPU0401's block from its GLB plm.materials + the input/ TIM root
    reproduces the shipped tvPaint byte-identically)."""
    class _Plm:
        tex_names = ()

    def __init__(self, name, tex_names):
        self.name = name
        p = _TvPaintRoom._Plm()
        p.tex_names = list(tex_names)
        self.plm = p


def _insert_after(sh1x, after_keys, key, value):
    """Insert (key, value) after the LAST present key of after_keys (the
    ripper's build_sh1x emission position — e.g. propAnims follows
    cameras, tvPaint follows propAnims); append at the end when none is
    present (the pre-existing plain-assign behavior)."""
    pos = None
    keys = list(sh1x.keys())
    for i, k in enumerate(keys):
        if k in after_keys:
            pos = i
    if pos is None:
        sh1x[key] = value
        return
    rebuilt = {}
    for i, (k, v) in enumerate(list(sh1x.items())):
        rebuilt[k] = v
        if i == pos:
            rebuilt[key] = value
    sh1x.clear()
    sh1x.update(rebuilt)


# W68-a6: the ONLY removable W59-vintage env key (REMOVED kind) — the
# 18/60 corpus-uniformity fix; no emitter produces it, no engine reads it
_W59_PARTICLE_COMPILE = re.compile(
    r"^/scenes\[0\]/extras/SH1X/env/particleCompile$")
# W63-v4a: the ONLY removable v48 write-only node extras (REMOVED kind)
_V48_ADD_SEQ = re.compile(r"^/nodes\[\d+\]/extras/SH1X/add_seq$")
_V48_POSED = re.compile(r"^/nodes\[\d+\]/extras/propAnimPosed$")


def read_glb(path):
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
    return js_b, bin_b


def serialize_json(js):
    """The ripper's own GLB JSON serialization (write_glb, verbatim)."""
    jb = json.dumps(js, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    padj = (4 - len(jb) % 4) % 4
    return jb + b" " * padj


def room_render_bounds(js):
    """W86 (audit c): the shipped GLB's OWN room render rect — the union
    world AABB of every scene[0] root (accessor min/max boxes pushed
    through the composed node matrices — the same walk the ripper's
    map_room_aabb runs at emission), (x, -z)-flipped to the decomp frame
    the camera derivations live in.  None when no POSITION accessors
    (a zero-model cell: the ripper emits render_bounds=None too — the
    LOOK gate stays off for both, so the refresh matches a fresh rip)."""
    nodes = js.get("nodes", [])
    meshes = js.get("meshes", [])
    accessors = js["accessors"]

    def local(n):
        if "matrix" in n:
            f = n["matrix"]
            return [[f[0], f[4], f[8], f[12]], [f[1], f[5], f[9], f[13]],
                    [f[2], f[6], f[10], f[14]], [f[3], f[7], f[11], f[15]]]
        m = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
        if "translation" in n:
            t = n["translation"]
            m[0][3], m[1][3], m[2][3] = t[0], t[1], t[2]
        if "scale" in n:
            s = n["scale"]
            for i in range(3):
                m[i][i] *= s[i]
        if "rotation" in n:
            # r (3x3) @ m[:3,:3], keeping m's translation column — the
            # ripper never emits rotation on room geometry nodes (the
            # driver owns rotation), so this branch is defensive parity
            # with the ripper's _gltf_node_local_matrix only.
            x, y, z, w = n["rotation"]
            r = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                 [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                 [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
            rows = [[sum(r[i][k] * m[k][j] for k in range(3))
                     for j in range(3)] + [m[i][3]] for i in range(3)]
            m = rows + [[0, 0, 0, 1]]
        return m

    def mul(a, b):
        return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)]
                for i in range(4)]

    lo = hi = None

    def walk(i, pm):
        nonlocal lo, hi
        n = nodes[i]
        m = mul(pm, local(n))
        if "mesh" in n:
            for prim in meshes[n["mesh"]].get("primitives", []):
                pos = prim.get("attributes", {}).get("POSITION")
                if pos is None:
                    continue
                acc = accessors[pos]
                if "min" not in acc or "max" not in acc:
                    continue
                mn, mx = acc["min"], acc["max"]
                for cx in (mn[0], mx[0]):
                    for cy in (mn[1], mx[1]):
                        for cz in (mn[2], mx[2]):
                            w0 = (m[0][0] * cx + m[0][1] * cy +
                                  m[0][2] * cz + m[0][3])
                            w1 = (m[1][0] * cx + m[1][1] * cy +
                                  m[1][2] * cz + m[1][3])
                            w2 = (m[2][0] * cx + m[2][1] * cy +
                                  m[2][2] * cz + m[2][3])
                            if lo is None:
                                lo = [w0, w1, w2]
                                hi = [w0, w1, w2]
                            else:
                                lo[0] = min(lo[0], w0); lo[1] = min(lo[1], w1)
                                lo[2] = min(lo[2], w2)
                                hi[0] = max(hi[0], w0); hi[1] = max(hi[1], w1)
                                hi[2] = max(hi[2], w2)
        for c in n.get("children", ()):
            walk(c, m)

    for r in js.get("scenes", [{}])[0].get("nodes", []):
        walk(r, [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]])
    if lo is None:
        return None
    return (lo[0], hi[0], -hi[2], -lo[2])


def walk_diff(a, b, path="", out=None):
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
            out.append((path, "LEN", len(a), len(b)))
        for i, (x, y) in enumerate(zip(a, b)):
            walk_diff(x, y, f"{path}[{i}]", out)
    else:
        if a != b:
            out.append((path, "VAL", a, b))
    return out


FX_TEX_BLOCKS = ("fireTex", "glassTex", "acidTex", "smokeTex")
# W87-G: the effect-texture refresh mode (--fx-tex DIR). The shipped GLB
# sets predate the W87-G emitters (glass/acid/smoke had NO emitter at any
# vintage — the consumer's W82/W83 parse blocks were dead code against
# every shipped GLB; the fire emitter's width gate rejected the authentic
# 128x136 FIRE.TIM, so 0/288 GLBs carry it either). The mode ADDs/refreshes
# the blocks through the ripper's OWN emitters (the same code path a fresh
# rip runs), with the SAME family gates as build_sh1x (the room's
# effectTexFlag + SH1X.env.overlay binding). The TIM payloads resolve
# from a real rip corpus dir (the game data CDN TIM/ mirror + the repo's
# input/: FIRE.TIM GLASS.TIM BLOOD.TIM BLD.TIM); a TIM the dir cannot
# resolve keeps the block absent (the consumer's documented fallback
# sheet — the graceful no-op contract).
_FX_TEX_RESOLVER_CACHE = {}

# W95-C2: the ambient-audio resolver cache. ONE TextureResolver per SND
# root set for the whole run — _vab_for caches the parsed _VabBank by
# content sha1 on the resolver (34 distinct banks -> 34 parses for 493
# rooms), so a per-GLB resolver would re-parse the same VABs hundreds of
# times. audio_mode mirrors the conversion default (--audio bed: the
# looping ambient sources WITH their lossless PCM16 WAV payloads + the
# config data; the event one-shots ride as data only).
_AUDIO_RESOLVER_CACHE = {}


def _fx_tex_resolver(tim_dir):
    """A cached TextureResolver over the effect-TIM source dir."""
    d = os.path.abspath(tim_dir)
    r = _FX_TEX_RESOLVER_CACHE.get(d)
    if r is None:
        r = ipd2gltf.TextureResolver([d])
        _FX_TEX_RESOLVER_CACHE[d] = r
    return r


def _audio_resolver(snd_dirs, log=None):
    """W95-C2: a cached TextureResolver over the ambient-VAB source
    roots, configured the way ipd2gltf's main() configures the conversion
    resolver (audio_mode bed + the SND root + the walk excludes) so
    _room_audio runs the EXACT conversion code path."""
    key = tuple(sorted(os.path.abspath(d) for d in snd_dirs))
    r = _AUDIO_RESOLVER_CACHE.get(key)
    if r is None:
        import logging
        r = ipd2gltf.TextureResolver(list(key),
                                    log=log or logging.getLogger("refresh"))
        r.audio_mode = "bed"          # the conversion default (--audio bed)
        r.audio_snd_root = key[0] if key else ""
        r._audio_excludes = ()
        _AUDIO_RESOLVER_CACHE[key] = r
    return r


def _sh1x_insert_before(sh1x, anchor, key, value):
    """Insert (key, value) before anchor in sh1x's key order (the ripper's
    own emission position); a missing anchor appends at the end."""
    rebuilt = {}
    for k, v in sh1x.items():
        if k == anchor:
            rebuilt[key] = value
        rebuilt[k] = v
    if key not in rebuilt:
        rebuilt[key] = value
    sh1x.clear()
    sh1x.update(rebuilt)


def refresh(path, do_env, do_anims, do_plm, do_v48, do_w59, do_cams, write, do_mapdata=False,
            do_env_fx=False, do_fx_tex=False, fx_tim_dir=None,
            do_fire_tex=False, fire_resolver=None,
            do_tv_paint=False, tv_resolver=None, do_w93e_env=False,
            do_audio=False, audio_resolver=None, do_cs_audio=False):
    js_b, bin_b = read_glb(path)
    js = json.loads(js_b.rstrip(b" "))
    # sanity: reserializing the UNTOUCHED document must be byte-identical
    # (proves float/key-order stability under the ripper's serializer).
    if serialize_json(js) != js_b:
        raise SystemExit(f"{path}: JSON chunk does not round-trip byte-identically "
                         "- refusing to touch it")
    sh1x = (js.get("scenes", [{}])[0].get("extras") or {}).get("SH1X")
    if not isinstance(sh1x, dict):
        # W95-C2: the glbs_chara models carry the ILM-chara extras only
        # (no SH1X — no room context); the room refresh modes do not apply.
        raise SystemExit(f"{path}: no scenes[0].extras.SH1X — not a room GLB "
                         "(the chara conversions emit format/chara extras "
                         "only); skipping the room extras refresh")
    room = sh1x["room"]
    intended = []

    # ---- W77: SH1X.envEffects ADD/refresh (the overlay-bound fire/glass/
    # blood families only — see ENV_FX_ALLOWED_FAMILIES) ----
    if do_env_fx:
        # no resolver: the overlay families carry no payload (unlike the
        # DR_WAVE waterRefract block, which this mode must never produce)
        fresh, _zones = ipd2gltf._room_env_fx(room)
        fam = (fresh or {}).get("effectTexFlag")
        overlay = (sh1x.get("env") or {}).get("overlay")
        old = sh1x.get("envEffects")
        if old is not None and not isinstance(old, dict):
            raise SystemExit(f"{path}: SH1X.envEffects is not an object - refusing")
        old_fam = old.get("effectTexFlag") if isinstance(old, dict) else None
        if fam in ENV_FX_ALLOWED_FAMILIES:
            if old_fam is not None and old_fam not in ENV_FX_ALLOWED_FAMILIES:
                raise SystemExit(f"{path}: SH1X.envEffects is a {old_fam!r} block "
                                 f"but the table now emits {fam!r} - --env-fx never "
                                 "touches a water block; re-emit the room")
            if old is None:
                intended.append(f"envEffects + {fam} (tim {fresh['tim']}, "
                                f"eventFlag {fresh['eventFlag']}, overlay {overlay})")
                # the ripper's own emission order (build_sh1x: envEffects
                # follows plm, precedes waterZones/env/...) so a re-rip of
                # the room serializes the SAME key order.
                rebuilt = {}
                for k, v in sh1x.items():
                    rebuilt[k] = v
                    if k == "plm":
                        rebuilt["envEffects"] = fresh
                if "envEffects" not in rebuilt:
                    rebuilt["envEffects"] = fresh
                sh1x.clear()
                sh1x.update(rebuilt)
            elif json.dumps(old, sort_keys=True) != json.dumps(fresh, sort_keys=True):
                intended.append(f"envEffects refresh (vintage drift -> {fam}, "
                                f"tim {fresh['tim']}, eventFlag {fresh['eventFlag']})")
                sh1x["envEffects"] = fresh
        elif old_fam in ENV_FX_ALLOWED_FAMILIES:
            raise SystemExit(f"{path}: has a {old_fam!r} envEffects block but the "
                             f"current table emits {fam!r} for overlay {overlay} "
                             "- vintage drift; re-emit the room")
        # else: not an overlay-family room (no block, or a DR/DRU/SU water
        # block the mode must leave byte-identical) -> nothing to do

    # ---- W87-G: the effect-TEXTURE blocks ADD/refresh (fireTex/glassTex/
    # acidTex/smokeTex — the ripper's own emitters, the build_sh1x gates;
    # the TIM payloads resolve from --fx-tex DIR) ----
    if do_fx_tex:
        if not fx_tim_dir:
            raise SystemExit(f"{path}: --fx-tex needs a TIM source dir")
        fxres = _fx_tex_resolver(fx_tim_dir)
        # the SAME family gates as build_sh1x: the envEffects flag (the
        # fire family) + the room's overlay binding (glass MAP0_S01 env
        # row / MAP7_S01 cutscene reload; acid MAP4_S03/MAP4_S05; smoke
        # MAP1_S01/MAP6_S04 boot BLD sheet). No resolver for _room_env_fx:
        # the waterRefract payload the refresh has no source for is never
        # produced (and never read here).
        fresh_fx, _zones = ipd2gltf._room_env_fx(room)
        overlay = (sh1x.get("env") or {}).get("overlay")
        wanted = []
        if "Fire" in ((fresh_fx or {}).get("effectTexFlag") or ""):
            wanted.append(("fireTex", ipd2gltf._room_fire_tex))
        if (fresh_fx or {}).get("effectTexFlag") == "Glass" or overlay == "MAP7_S01":
            wanted.append(("glassTex", ipd2gltf._room_glass_tex))
        if overlay in ("MAP4_S03", "MAP4_S05"):
            wanted.append(("acidTex", ipd2gltf._room_acid_tex))
        if overlay in ("MAP1_S01", "MAP6_S04"):
            wanted.append(("smokeTex", ipd2gltf._room_smoke_tex))
        for block, emitter in wanted:
            fresh = emitter(room, fxres, None)
            old = sh1x.get(block)
            if fresh is None:
                if old is not None:
                    raise SystemExit(
                        f"{path}: has SH1X.{block} but the TIM source dir "
                        f"no longer resolves it - re-emit the room")
                continue          # the consumer's fallback sheet stands
            if old is None:
                intended.append(f"{block} + {fresh['tim']} "
                                f"({fresh['width']}x{fresh['height']}, overlay "
                                f"{overlay})")
                # the ripper's own emission position (build_sh1x: after
                # waterTex/fireTex, before userLight) so a re-rip serializes
                # the SAME key order; the block order below is the ripper's
                # own (fire, glass, acid, smoke).
                _sh1x_insert_before(sh1x, "userLight", block, fresh)
            elif json.dumps(old, sort_keys=True) != json.dumps(fresh, sort_keys=True):
                intended.append(f"{block} refresh (vintage drift -> "
                                f"{fresh['tim']})")
                sh1x[block] = fresh

    # ---- W93-E: the corrected-BINDING env refresh (--w93e-env) ----
    # The W81-a4 class (the overlay-level serving labels): the shipped THR
    # rows re-bound in room_env_table.json (THRF905/THRF906 -> MAP0_S00 —
    # the game-boot overlay, title.c:309, the alley map_points 32/33; the
    # other five shipped THR rooms -> MAP2_S00 — the town state loaded by
    # map0_s01 evt[6], map0_s01/map_events.c:74-79). The mode refreshes
    # env.overlay/particleCompile/weather/src through _room_env (the
    # corrected table) and REMOVES a fire/glass/blood envEffects block the
    # OLD binding emitted when the corrected overlay has no such row
    # (the W77 --env-fx block rode the pre-W93E binding; water blocks are
    # refused exactly like --env-fx). Every other env field must already
    # match the fresh emission (the values are overlay-invariant across
    # the corrected set by construction — field16/17/pairs verified).
    if do_w93e_env:
        fresh = ipd2gltf._room_env(room)
        if fresh is None:
            raise SystemExit(f"{path}: {room} not in room_env_table.json")
        old = sh1x.get("env")
        if old is None:
            raise SystemExit(f"{path}: no SH1X.env block to refresh")
        for k in ("presetIdx0", "presetIdx1", "field16", "field17", "mapType",
                  "mapFlags", "preset0", "preset1"):
            if old.get(k) != fresh.get(k):
                raise SystemExit(f"{path}: env.{k} differs from the table "
                                 f"({old.get(k)!r} vs {fresh.get(k)!r}) - this is "
                                 "NOT a binding-label refresh; re-emit the room")
        for k in ("overlay", "particleCompile", "weather", "src"):
            if old.get(k) != fresh.get(k):
                intended.append(f"env.{k}: {old.get(k)!r} -> {fresh.get(k)!r}")
                old[k] = fresh[k]
        old_fx = sh1x.get("envEffects")
        if isinstance(old_fx, dict) and old_fx.get("effectTexFlag") in \
                ENV_FX_ALLOWED_FAMILIES:
            fresh_fx, _z = ipd2gltf._room_env_fx(room)
            new_fam = (fresh_fx or {}).get("effectTexFlag")
            if new_fam != old_fx.get("effectTexFlag"):
                if new_fam is not None:
                    raise SystemExit(f"{path}: has a {old_fx.get('effectTexFlag')!r} "
                                     f"envEffects block but the corrected overlay "
                                     f"emits {new_fam!r} - family swap; use --env-fx")
                del sh1x["envEffects"]
                intended.append(f"envEffects {old_fx.get('effectTexFlag')} removed "
                                f"(the corrected overlay {fresh['overlay']} has no "
                                "effect-texture row, env_effects.c:120-169)")

    # ---- SH1X.env refresh (the W59 table fix rides through _room_env) ----
    if do_env:
        fresh = ipd2gltf._room_env(room)
        if fresh is None:
            raise SystemExit(f"{path}: {room} not in room_env_table.json")
        old = sh1x.get("env")
        if old is None:
            raise SystemExit(f"{path}: no SH1X.env block to refresh")
        for k in ("presetIdx0", "presetIdx1", "field16", "field17", "mapType",
                  "mapFlags", "overlay", "preset0", "preset1"):
            if old.get(k) != fresh.get(k):
                raise SystemExit(f"{path}: env.{k} differs from the table "
                                 f"({old.get(k)!r} vs {fresh.get(k)!r}) - this is "
                                 "NOT a label-only refresh; re-emit the room")
        for k in ENV_ALLOWED_FIELDS:
            if old.get(k) != fresh.get(k):
                intended.append(f"env.{k}: {old.get(k)!r} -> {fresh.get(k)!r}")
                old[k] = fresh[k]

    # ---- SH1X.plm decoded-header refresh (the W63-v4a byte-swap fix; both
    # fields are pure functions of the embedded headerRaw — recomputed with
    # the exact fixed-emitter indices, ipd2gltf.py _sh1x_plm) ----
    if do_plm:
        plm = sh1x.get("plm")
        if not isinstance(plm, dict) or "headerRaw" not in plm:
            raise SystemExit(f"{path}: no SH1X.plm/headerRaw block to refresh")
        raw = base64.b64decode(plm["headerRaw"])
        if len(raw) < 3:
            raise SystemExit(f"{path}: plm.headerRaw is {len(raw)}B - too short")
        for k, idx in (("version", 1), ("isLoaded", 2)):
            if plm.get(k) != raw[idx]:
                intended.append(f"plm.{k}: {plm.get(k)} -> {raw[idx]} "
                                 f"(headerRaw[{idx}])")
                plm[k] = raw[idx]

    # ---- v48 write-only node extras dropped (RIP-8 add_seq + RIP-9
    # propAnimPosed; write-only, no consumer reads either) ----
    if do_v48:
        n_add = n_posed = 0
        for nd in js["nodes"]:
            ex = nd.get("extras")
            if not isinstance(ex, dict):
                continue
            sh = ex.get("SH1X")
            if isinstance(sh, dict) and "add_seq" in sh:
                del sh["add_seq"]
                n_add += 1
            if ex.get("propAnimPosed") is True:
                del ex["propAnimPosed"]
                n_posed += 1
        if n_add:
            intended.append(f"v48 RIP-8: add_seq dropped from {n_add} node extras")
        if n_posed:
            intended.append(f"v48 RIP-9: propAnimPosed dropped from {n_posed} "
                            "node extras")

    # ---- W68-a6 (SUPERSEDED by W76): the W59-vintage particleCompile key
    # was dropped because no engine read it. W76 re-introduces the key with
    # the verbatim particle.c:64-73 compile semantics AND a real engine
    # reader (the boot-recipe gate), so the drop is retired; --w59 now only
    # reports that the vintage key would have been dropped. W87-G fix: the
    # report is printed IMMEDIATELY, never appended to `intended` — the
    # retired mode changes NOTHING, and the old append made every
    # particleCompile-carrying room REFUSE with the misleading "UNEXPECTED
    # differences" (intended non-empty, the diff walk empty) under an
    # all-modes run. ----
    if do_w59:
        env = sh1x.get("env")
        if isinstance(env, dict) and "particleCompile" in env:
            log.debug("%s: env.particleCompile is the W76 verbatim "
                      "compile gate (kept — the W59 drop is retired)", room)

    # ---- SH1X.propAnims completion (the W63-f3 attach fix rides through
    # _room_prop_anims; PRE-EXISTING entries must be emission-identical) ----
    if do_anims:
        cur = ipd2gltf._room_prop_anims(room)
        old = sh1x.get("propAnims", [])
        # W76: the alignment key is the FULL entry (sorted JSON). The
        # catalog legitimately carries the same object/driver at several
        # positions or chunk gates (the MAP5_S02 DRUG_HID pair, the
        # ERFDFE elevator doors in two cells) — a coarser key false-
        # duplicates them.
        def _akey(e):
            return json.dumps(e, sort_keys=True)
        cur_keys = [_akey(e) for e in cur]
        old_keys = [_akey(e) for e in old]
        if len(set(cur_keys)) != len(cur_keys) or len(set(old_keys)) != len(old_keys):
            raise SystemExit(f"{path}: duplicate propAnims catalog keys - "
                             "cannot align; re-emit the room")
        # W76-a4 (the vintage-drift re-emit, actually implemented): with the
        # full-entry alignment key a DIFFERING shipped entry can never
        # member-match (the committed != branch below cur_keys.index(
        # old_keys[i]) was unreachable dead code -- the comparison compared
        # the entry's own sorted JSON to itself). The W76 record's documented
        # behavior: a differing pre-existing entry is the catalog
        # vintage-drift case (the same class as the W71 cameras refresh) --
        # the catalog is the source of truth (e.g. the VIN-decoded data
        # fields), so RE-EMIT the entry. Alignment: the coarse (object,
        # driver) key among the catalog entries that are neither
        # shipped-identical nor already consumed; exactly ONE candidate
        # re-emits, zero (removed from the catalog) or several (ambiguous)
        # refuses -- re-emit the room.
        consumed = set()
        for i, e in enumerate(old):
            if old_keys[i] in cur_keys:
                continue          # emission-identical member: nothing to do
            cand = [j for j in range(len(cur))
                    if j not in consumed
                    and cur_keys[j] not in old_keys
                    and cur[j].get("object") == e.get("object")
                    and cur[j].get("driver") == e.get("driver")]
            if len(cand) == 1:
                intended.append(f"propAnims ~ {e.get('object')} "
                                f"({e.get('driver')}) re-emitted (catalog "
                                "vintage drift)")
                consumed.add(cand[0])
                sh1x["propAnims"][i] = cur[cand[0]]
            else:
                raise SystemExit(f"{path}: shipped propAnims[{i}] "
                                  f"({e.get('object')}) is not in the current "
                                  f"catalog - vintage drift ({len(cand)} "
                                  "coarse candidates); re-emit the room")
        missing = [cur[j] for j in range(len(cur))
                   if cur_keys[j] not in old_keys and j not in consumed]
        for m in missing:
            intended.append(f"propAnims + {m.get('object')} ({m.get('driver')})")
        if missing:
            # canonical emission order (the current catalog order); the
            # pre-existing entries are byte-identical members of it.
            if "propAnims" in sh1x:
                sh1x["propAnims"] = cur
            else:
                # W87-V5: a room GAINING its first propAnims entry (SPU0301
                # — the tvNoise attach restore) inserts the block at the
                # ripper's own emission position (build_sh1x: propAnims
                # follows cameras/mapLink, precedes tvPaint/userLight) so
                # the refreshed JSON matches a fresh rip's key order.
                _insert_after(sh1x, ("cameras", "mapLink"), "propAnims", cur)

    # ---- W70: SH1X.cameras ADDED/refreshed (the game's own fixed cameras
    # from the decomp g_MapOverlayHdr.cameraPaths tables — 43 files, 2312
    # zones, 591 FIX_ANG (the VER_USA build census; the pre-audit 2358/593
    # parse kept both branches of the tables' #if release conditionals) —
    # emitted through ipd2gltf._room_cameras; the
    # verbatim zone records + the derived GLB-space fixedAngles. The whole
    # block is new data; an existing block must be emission-identical
    # (a differing block = vintage drift -> re-emit) ----
    if do_cams:
        # the room's own chunk grid cell (the IPD header s8 @2/@3 — the
        # same values the ripper's build_sh1x passes for a fresh rip; they
        # are already IN every shipped GLB's SH1X.header)
        hdr = sh1x.get("header") or {}
        cx, cz = hdr.get("chunkX"), hdr.get("chunkZ")
        if not isinstance(cx, int) or not isinstance(cz, int):
            raise SystemExit(f"{path}: SH1X.header.chunkX/chunkZ missing — "
                             "cannot derive the room-local cameras")
        # W77 (audit D1): the room's collision extent — the camera spots
        # must lie inside the room's own walkable geometry.
        _col = sh1x.get("collision")
        _geo = None
        if isinstance(_col, dict) and _col.get("splitVertices"):
            _px, _pz = _col.get("positionX", 0), _col.get("positionZ", 0)
            _xs = [(_px + v["x"]) / 256.0 for v in _col["splitVertices"]]
            _zs = [(_pz + v["z"]) / 256.0 for v in _col["splitVertices"]]
            if _xs and _zs:
                _geo = (min(_xs), max(_xs), min(_zs), max(_zs))
        # W86 (audit c): the room's own RENDERED-geometry rect from the
        # GLB's own nodes (the same world-AABB walk the ripper runs at
        # emission) — drives the LOOK gate exactly like a fresh rip.
        _rb = room_render_bounds(js)
        fresh = ipd2gltf._room_cameras(room, cx, cz, geo_bounds=_geo,
                                       render_bounds=_rb)
        old = sh1x.get("cameras")
        if fresh is None and old is not None:
            raise SystemExit(f"{path}: has SH1X.cameras but the current "
                             "table emits none — vintage drift; re-emit")
        if fresh is not None:
            if old is None:
                intended.append(f"cameras + {fresh['zoneCount']} zones / "
                                f"{fresh['fixAngCount']} fixedAngles "
                                f"(overlay {ipd2gltf._room_env_table()[room]
                                 .get('overlay')})")
                sh1x["cameras"] = fresh
            elif json.dumps(old, sort_keys=True) != \
                    json.dumps(fresh, sort_keys=True):
                # W71 (post-PR #298): the camera-port audit changed the
                # derivation (the settled-camera math fixes + the VER_USA
                # census) — a DIFFERING pre-existing block is now the
                # EXPECTED refresh case, not an anomaly. The surgical
                # re-emission is sound: the cameras block is a pure EXTRAs
                # section (no BIN/material coupling), and the intended-diff
                # verification below still refuses ANY delta beyond the
                # declared fields. The W70 gate refused here because a
                # differing block was then unexpected vintage noise; the
                # PR-#298 corpus follow-up needs the replacement.
                intended.append(f"cameras refresh (vintage drift -> "
                                f"{fresh['zoneCount']} zones / "
                                f"{fresh['fixAngCount']} fixedAngles)")
                sh1x["cameras"] = fresh

    # ---- W76: SH1X.mapData refresh (the verbatim map points / collision
    # triggers / speed zones; W78 adds the map events + the chara spawns;
    # tools/gen_map_data.py + ipd2gltf._room_mapdata) ----
    if do_mapdata:
        fresh = ipd2gltf._room_mapdata(room)
        if fresh is not None:
            old = sh1x.get("mapData")
            if old is None:
                # W78: a room whose overlay table was absent at the GLB's
                # vintage (map0_s00's .inc tables) gains the whole block —
                # inserted at the ripper's own emission position (after env,
                # before mapLink) so a re-rip serializes the same key order.
                intended.append("mapData added (overlay "
                                f"{fresh['overlay']}: {len(fresh['mapPoints'])} points / "
                                f"{len(fresh['collisionTriggers'])} triggers / "
                                f"{len(fresh['speedZones'])} speed zones / "
                                f"{len(fresh['mapEvents'])} events / "
                                f"{len(fresh['charaSpawns'])} spawns)")
                rebuilt = {}
                for k, v in sh1x.items():
                    rebuilt[k] = v
                    if k == "env":
                        rebuilt["mapData"] = fresh
                if "mapData" not in rebuilt:
                    rebuilt["mapData"] = fresh
                sh1x.clear()
                sh1x.update(rebuilt)
            elif json.dumps(old, sort_keys=True) != json.dumps(fresh, sort_keys=True):
                intended.append("mapData refresh (vintage drift -> "
                                f"{len(fresh['mapPoints'])} points / "
                                f"{len(fresh['collisionTriggers'])} triggers / "
                                f"{len(fresh['speedZones'])} speed zones / "
                                f"{len(fresh['mapEvents'])} events / "
                                f"{sum(1 for e in fresh['mapEvents'] if 'eventFunc' in e)} callbacks / "
                                f"{len(fresh['charaSpawns'])} spawns)")
                sh1x["mapData"] = fresh

    # ---- W87: SH1X.fireTex ADD/refresh (the Fire-family rooms only — the
    # same effectTexFlag gate as the ripper's build_sh1x; the block is
    # emitted through ipd2gltf._room_fire_tex with the --tim-root resolver) ----
    if do_fire_tex:
        fam = (sh1x.get("envEffects") or {}).get("effectTexFlag")
        if isinstance(fam, str) and "Fire" in fam:
            if fire_resolver is None:
                raise SystemExit(f"{path}: --fire-tex needs --tim-root with "
                                 "the engine-common TIMs (FIRE.TIM is not in "
                                 "input/)")
            report = {}
            fresh = ipd2gltf._room_fire_tex(room, fire_resolver, report)
            for p in report.get("problems", []):
                log.warning("%s: fireTex PROBLEM %s", room, p)
            old = sh1x.get("fireTex")
            if fresh is None:
                raise SystemExit(f"{path}: Fire-family room but the resolver "
                                 "produced no fireTex block (see problems) - "
                                 "refusing to write")
            if old is None:
                intended.append(f"fireTex + {fam} (FIRE.TIM {fresh['width']}x"
                                f"{fresh['height']} 4bpp, byte-faithful to "
                                "fire_tim_data.h)")
                # the ripper's own emission order (build_sh1x: fireTex
                # follows waterTex, precedes userLight) so a re-rip of the
                # room serializes the SAME key order.
                rebuilt = {}
                for k, v in sh1x.items():
                    if k == "userLight":
                        rebuilt["fireTex"] = fresh
                    rebuilt[k] = v
                if "fireTex" not in rebuilt:
                    rebuilt["fireTex"] = fresh
                sh1x.clear()
                sh1x.update(rebuilt)
            elif json.dumps(old, sort_keys=True) != \
                    json.dumps(fresh, sort_keys=True):
                intended.append("fireTex refresh (vintage drift -> "
                                f"FIRE.TIM {fresh['width']}x"
                                f"{fresh['height']} 4bpp)")
                sh1x["fireTex"] = fresh
        elif sh1x.get("fireTex") is not None:
            raise SystemExit(f"{path}: has a fireTex block but the room is "
                             f"not a Fire family ({fam!r}) - vintage drift; "
                             "re-emit the room")
        # else: not a fire-family room -> nothing to do (no block)

    # ---- W87-V5: SH1X.tvPaint ADD/refresh (the tvNoise rooms — the
    # ripper emits the block for every room whose _room_prop_anims carries
    # a tvNoise entry: SPU0401 + the restored SPU0301 attach; rebuilt
    # through ipd2gltf._tv_paint_extras from the GLB's own plm.materials
    # tex order + the --tim-root resolver) ----
    if do_tv_paint:
        cur_pa = ipd2gltf._room_prop_anims(room)
        has_tv = any(e.get("driver") == "tvNoise" for e in cur_pa)
        old = sh1x.get("tvPaint")
        if has_tv:
            if tv_resolver is None:
                raise SystemExit(f"{path}: --tv-paint needs --tim-root with "
                                 "the engine-common TIMs (TV1/TV2/TV3.TIM) "
                                 "AND the room's own TIMs (the palette "
                                 "strip's streamed-slot rows)")
            _plm = sh1x.get("plm")
            _mats = _plm.get("materials") if isinstance(_plm, dict) else None
            tex_names = [m.get("name") for m in _mats
                         if isinstance(m, dict) and m.get("name")]
            if not tex_names:
                raise SystemExit(f"{path}: no SH1X.plm.materials names — "
                                 "cannot rebuild the tvPaint palette strip")
            tv_report = {}
            fresh = ipd2gltf._tv_paint_extras(
                _TvPaintRoom(room, tex_names), tv_resolver, tv_report)
            for p in tv_report.get("problems", []):
                log.warning("%s: tvPaint PROBLEM %s", room, p)
            if fresh is None:
                raise SystemExit(f"{path}: tvNoise room but the resolver "
                                 "produced no tvPaint block (see problems) - "
                                 "refusing to write")
            if old is None:
                intended.append("tvPaint + 10 screens / 16 styles (the "
                                "func_800D88C8 paint tables + palette strip)")
                # the ripper's own emission order (build_sh1x: tvPaint
                # follows propAnims, precedes userLight) so a re-rip of
                # the room serializes the SAME key order.
                _insert_after(sh1x, ("propAnims", "cameras", "mapLink"),
                             "tvPaint", fresh)
            elif json.dumps(old, sort_keys=True) != \
                    json.dumps(fresh, sort_keys=True):
                intended.append("tvPaint refresh (vintage drift -> the "
                                "current palette strip)")
                sh1x["tvPaint"] = fresh
        elif old is not None:
            raise SystemExit(f"{path}: has a tvPaint block but the current "
                             "catalog emits no tvNoise entry for this room "
                             "- vintage drift; re-emit the room")
        # else: not a tvNoise room (no block, none expected) -> nothing

    # ---- W95-C2: SH1X.audio ADD/refresh (the ambient audio block — the
    # ripper's own _room_audio with the SND-root resolver; the block is
    # emitted for EVERY room in audio_bed_table.json, a no-bed room
    # legitimately carries bed == []) ----
    if do_audio:
        if audio_resolver is None:
            raise SystemExit(f"{path}: --audio needs --snd-root DIR (the rip's "
                             "SND dir with the .VAB banks)")
        a_report = {}
        fresh = ipd2gltf._room_audio(room, audio_resolver, a_report)
        for p in a_report.get("problems", []):
            log.warning("%s: audio PROBLEM %s", room, p)
        old = sh1x.get("audio")
        if fresh is None:
            if old is not None:
                raise SystemExit(f"{path}: has SH1X.audio but the current "
                                 f"audio_bed_table emits none for {room} — "
                                 "vintage drift; re-emit the room")
            # else: the room is absent from the table -> no block, none
            # expected (the documented absence) -> nothing to do
        else:
            beds = fresh.get("bed") or []
            voices = sum(len(b.get("voices") or []) for b in beds)
            if old is None:
                intended.append(
                    f"audio + {fresh['src']['vab']} (overlay "
                    f"{fresh['src']['overlay']}, bed {len(beds)} rows / "
                    f"{voices} voices, boot-playable "
                    f"{sum(1 for b in beds if b.get('bootPlay'))} rows)")
                # the ripper's own emission order (build_sh1x: audio
                # follows the fx-texture family, immediately precedes
                # userLight) so a re-rip of the room serializes the SAME
                # key order.
                _sh1x_insert_before(sh1x, "userLight", "audio", fresh)
            elif json.dumps(old, sort_keys=True) != \
                    json.dumps(fresh, sort_keys=True):
                intended.append(f"audio refresh (vintage drift -> "
                                f"{fresh['src']['vab']}, bed {len(beds)} "
                                f"rows / {voices} voices)")
                sh1x["audio"] = fresh

    # ---- W106: SH1X.audio.cutscenes ADD/refresh (the cutscene-audio
    # blocks — the ripper's own _cutscene_audio with the same SND-root
    # resolver; rides INSIDE the existing audio dict; every block rides
    # for the DMS corpus's AUTHORED rooms) ----
    if do_cs_audio:
        if audio_resolver is None:
            raise SystemExit(f"{path}: --cutscene-audio needs --snd-root DIR "
                             "(the rip's SND dir with the .VAB banks)")
        cs_report = {}
        fresh = ipd2gltf._cutscene_audio(room, audio_resolver, cs_report)
        for p in cs_report.get("problems", []):
            log.warning("%s: cutscene audio PROBLEM %s", room, p)
        old = (sh1x.get("audio") or {}).get("cutscenes")
        if fresh is None:
            if old is not None:
                raise SystemExit(f"{path}: has SH1X.audio.cutscenes but the "
                                 f"current cutscene_audio_table emits none "
                                 f"for {room} — vintage drift; re-emit")
        else:
            nb = len(fresh)
            nv = sum(len(b.get("voices") or [])
                     for c in fresh.values() for b in c.get("bed") or [])
            ns = sum(1 for c in fresh.values() if c.get("bgm"))
            changed = old is None or json.dumps(old, sort_keys=True) != \
                json.dumps(fresh, sort_keys=True)
            if old is None:
                intended.append(
                    f"audio.cutscenes + {nb} block(s) ({nv} bed voices, "
                    f"{ns} with the overlay song)")
            elif changed:
                intended.append(f"audio.cutscenes refresh (vintage drift -> "
                                f"{nb} blocks / {nv} voices)")
            if changed:
                if "audio" not in sh1x:
                    raise SystemExit(
                        f"{path}: no SH1X.audio block to carry cutscenes — "
                        "run --audio first (the W95 emission)")
                sh1x["audio"]["cutscenes"] = fresh

    if not intended:
        log.debug("%s: nothing stale - no change", room)
        return False
    new_js_b = serialize_json(js)
    # verify: diffing the new document against the ORIGINAL must yield
    # EXACTLY the intended field set - anything under SH1X.env besides
    # weather/src, or ANYTHING outside the SH1X extras, refuses the write.
    d = walk_diff(json.loads(js_b.rstrip(b" ")), json.loads(new_js_b.rstrip(b" ")))
    allowed = []
    if do_env:
        allowed += [x for x in d
                    if x[0].startswith("/scenes[0]/extras/SH1X/env")
                    and any(x[0] == "/scenes[0]/extras/SH1X/env/" + f
                            for f in ENV_ALLOWED_FIELDS)]
    if do_anims:
        allowed += [x for x in d
                    if x[0].startswith("/scenes[0]/extras/SH1X/propAnims")]
    if do_mapdata:
        allowed += [x for x in d
                    if x[0].startswith("/scenes[0]/extras/SH1X/mapData")]
    if do_plm:
        allowed += [x for x in d
                    if any(x[0] == "/scenes[0]/extras/SH1X/plm/" + f
                           for f in PLM_ALLOWED_FIELDS) and x[1] == "VAL"]
    if do_v48:
        for x in d:
            if x[1] != "REMOVED":
                continue
            if _V48_ADD_SEQ.match(x[0]):
                allowed.append(x)
            elif _V48_POSED.match(x[0]) and x[2] is True:
                allowed.append(x)
    if do_w59:
        for x in d:
            if x[1] == "REMOVED" and _W59_PARTICLE_COMPILE.match(x[0]):
                allowed.append(x)
    if do_w93e_env:
        # W93-E: the ONLY permitted deltas are the four corrected-binding
        # env fields (overlay/particleCompile/weather/src) and the removal
        # of the stale-family envEffects block the old binding emitted.
        allowed += [x for x in d
                    if x[0] in ("/scenes[0]/extras/SH1X/env/overlay",
                                "/scenes[0]/extras/SH1X/env/particleCompile",
                                "/scenes[0]/extras/SH1X/env/weather",
                                "/scenes[0]/extras/SH1X/env/src")
                    and x[1] == "VAL"]
        allowed += [x for x in d
                    if x[0] == ENV_FX_PATH and x[1] == "REMOVED"]
    if do_cams:
        allowed += [x for x in d
                    if x[0].startswith("/scenes[0]/extras/SH1X/cameras")
                    and x[1] in ("ADDED", "LEN", "VAL", "TYPE")]
    if do_env_fx:
        # W77: the ONLY permitted delta is the SH1X.envEffects block itself
        # (the ADD) or something inside it (a refresh); any other change —
        # in particular under env / waterZones / waterTex or the DR/DRU/SU
        # envEffects water blocks — refuses the write below.
        allowed += [x for x in d if x[0] == ENV_FX_PATH or
                    x[0].startswith(ENV_FX_PATH + "/")]
    if do_fx_tex:
        # W87-G: the ONLY permitted delta is the four effect-texture blocks
        # themselves (ADDs) or something inside them (a refresh).
        allowed += [x for x in d
                    if any(x[0] == f"/scenes[0]/extras/SH1X/{b}" or
                           x[0].startswith(f"/scenes[0]/extras/SH1X/{b}/")
                           for b in FX_TEX_BLOCKS)]
    if do_fire_tex:
        # W87: the ONLY permitted delta is the SH1X.fireTex block itself
        # (the ADD) or something inside it (a refresh); anything else —
        # in particular the envEffects family block or the BIN-coupled
        # texture lists — refuses the write below.
        allowed += [x for x in d if x[0] == FIRE_TEX_PATH or
                    x[0].startswith(FIRE_TEX_PATH + "/")]
    if do_tv_paint:
        # W87-V5: the ONLY permitted delta is the SH1X.tvPaint block itself
        # (the ADD) or something inside it (a refresh); anything else — in
        # particular the propAnims entries (unless --anims rides along) or
        # the BIN-coupled texture lists — refuses the write below.
        allowed += [x for x in d if x[0] == TV_PAINT_PATH or
                    x[0].startswith(TV_PAINT_PATH + "/")]
    if do_audio or do_cs_audio:
        # W95-C2: the ONLY permitted delta is the SH1X.audio block itself
        # (the ADD) or something inside it (a refresh); anything else — in
        # particular any BIN-coupled field or another extras block —
        # refuses the write below. W106: --cutscene-audio rides the SAME
        # allowance (its blocks live at audio.cutscenes[...]).
        allowed += [x for x in d if x[0] == AUDIO_PATH or
                    x[0].startswith(AUDIO_PATH + "/")]
    bad = [x for x in d if x not in allowed]
    if bad:
        for x in d:
            log.error("DIFF %s %s %s -> %s", x[0], x[1], str(x[2])[:40],
                      str(x[3])[:40])
        raise SystemExit(f"{path}: UNEXPECTED differences - refusing to write")
    if not d and not intended:
        log.debug("%s: nothing stale - no change", room)
        return False
    if not d:
        # W109: an intended refresh that serializes IDENTICALLY (the block
        # was already refreshed by an earlier pass in this same wave —
        # e.g. the THRFF03/THR0006 two-step) — a clean no-op skip, not a
        # refusal: the refusing form killed the batch mid-corpus.
        log.debug("%s: already current (the intended refresh serializes "
                  "identically - no change)", room)
        return False
    for line in intended:
        log.debug("%s: %s", room, line)
    if write:
        total = 12 + 8 + len(new_js_b) + (8 + len(bin_b) if bin_b else 0)
        out = struct.pack("<III", GLTF_MAGIC, 2, total)
        out += struct.pack("<II", len(new_js_b), CHUNK_JSON) + new_js_b
        if bin_b:
            out += struct.pack("<II", len(bin_b), CHUNK_BIN) + bin_b
        with open(path, "wb") as f:
            f.write(out)
        log.info("%s: wrote %d B (BIN chunk byte-identical)", path, total)
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("glb", nargs="+")
    ap.add_argument("-v", "--verbose", action="count", default=0,
                    help="log law (W155): -v = INFO milestones, -vv = "
                         "DEBUG detail; default WARNING (quiet success)")
    ap.add_argument("--env", action="store_true",
                    help="refresh SH1X.env weather/src from the current table")
    ap.add_argument("--anims", action="store_true",
                    help="complete SH1X.propAnims from the current catalog")
    ap.add_argument("--plm", action="store_true",
                    help="recompute SH1X.plm.version/isLoaded from the embedded "
                         "headerRaw (W63-v4a byte-swap fix indices)")
    ap.add_argument("--v48", action="store_true",
                    help="drop the v48 write-only node extras (RIP-8 add_seq + "
                         "RIP-9 propAnimPosed)")
    ap.add_argument("--w59", action="store_true",
                    help="drop the W59-vintage SH1X.env.particleCompile key "
                         "(the 18/60 wallpaper corpus-uniformity fix; no "
                         "engine reader, consumer-fallback-identical)")
    ap.add_argument("--map-data", action="store_true",
                    help="add/refresh SH1X.mapData (the verbatim map points, "
                         "collision triggers, speed zones, map events "
                         "(MAP_EVENTS + g_MapEventFuncs) and chara spawns)")
    ap.add_argument("--w70-cams", action="store_true",
                    help="ADD the SH1X.cameras block (the game's own fixed "
                         "cameras from the decomp g_MapOverlayHdr.cameraPaths "
                         "tables — verbatim zones + derived fixedAngles; "
                         "tools/gen_camera_table.py)")
    ap.add_argument("--env-fx", action="store_true",
                    help="W77: ADD/refresh SH1X.envEffects from the ripper's "
                         "_room_env_fx for the overlay-bound fire/glass/blood "
                         "families ONLY (MAP0_S01 Glass, MAP1_S05 Fire|Ef, "
                         "MAP3_S05/MAP4_S01 Fire, MAP4_S05 Blood); the DR/DRU/SU "
                         "water blocks are never touched")
    ap.add_argument("--fx-tex", action="store_true",
                    help="W87-G: ADD/refresh the SH1X.fireTex/glassTex/acidTex/"
                         "smokeTex effect-texture blocks through the ripper's "
                         "own emitters (the fireTex contract for the four "
                         "families; the build_sh1x family gates); requires "
                         "--fx-tex-dir. W87-V3: fireTex itself is ALSO "
                         "covered by main's narrower surgical mode --fire-tex "
                         "(Fire-family rooms only, --tim-root resolver); both "
                         "modes call the SAME emitter (_room_fire_tex, the "
                         ">=128x136 verbatim sheet) so they never disagree "
                         "on the block bytes")
    ap.add_argument("--fx-tex-dir", default=None, metavar="DIR",
                    help="the TIM source dir for --fx-tex (a real rip corpus "
                         "carrying FIRE.TIM / GLASS.TIM / BLOOD.TIM / "
                         "BLD.TIM — the game data CDN TIM/ mirror or the "
                         "repo's input/)")
    ap.add_argument("--fire-tex", action="store_true",
                    help="W87: ADD/refresh SH1X.fireTex (the VERBATIM FIRE.TIM "
                         "effect sheet) through the ripper's _room_fire_tex for "
                         "the Fire-family rooms only (the envEffects "
                         "effectTexFlag gate); requires --tim-root resolving "
                         "FIRE.TIM (the engine-common TIM root)")
    ap.add_argument("--tv-paint", action="store_true",
                    help="W87-V5: ADD/refresh SH1X.tvPaint (the func_800D88C8 "
                         "screen-paint tables + palette strip) through the "
                         "ripper's _tv_paint_extras for the tvNoise rooms "
                         "only (the catalog's driver==tvNoise attach — "
                         "SPU0401 + the restored SPU0301); requires "
                         "--tim-root resolving TV1/TV2/TV3.TIM and the "
                         "room's own TIMs")
    ap.add_argument("--tim-root", action="append", default=[],
                    metavar="DIR",
                    help="--fire-tex/--tv-paint: a directory root scanned for "
                         "the engine-common TIMs (repeatable; e.g. the disc "
                         "TIM/ root that carries FIRE.TIM, or the rip's "
                         "input/ for the room TIMs)")
    ap.add_argument("--w93e-env", action="store_true",
                    help="W93-E: refresh env.overlay/particleCompile/weather/src "
                         "through the corrected room_env_table binding and drop a "
                         "fire/glass/blood envEffects block the old binding emitted "
                         "(water blocks refused; every other env field must match)")
    ap.add_argument("--audio", action="store_true",
                    help="W95-C2: ADD/refresh SH1X.audio (the W95 ambient "
                         "audio block — the overlay chain provenance, the "
                         "per-map VAB identity, the W95-R5 per-room bed with "
                         "lossless PCM16 WAV payloads + the boot-play verdict) "
                         "through the ripper's own _room_audio; requires "
                         "--snd-root with the ambient .VAB banks (the rip's "
                         "SND dir)")
    ap.add_argument("--snd-root", action="append", default=[], metavar="DIR",
                    help="--audio: a directory root holding the ripped .VAB "
                         "sound banks (repeatable; e.g. the game rip's SND/ "
                         "dir — the 34 ambient banks audio_bed_table's "
                         "overlays reference)")
    ap.add_argument("--cutscene-audio", action="store_true",
                    help="W106: ADD/refresh SH1X.audio.cutscenes (the "
                         "cutscene-audio blocks — every DMS whose authored "
                         "room is this GLB: the ACTIVE overlay's song + the "
                         "driver SFX timeline, through the ripper's own "
                         "_cutscene_audio; the bed voices from the cutscene "
                         "overlay's VAB + BASE.VAB); requires --snd-root")
    ap.add_argument("--write", action="store_true",
                    help="write the refreshed GLB (default: dry-run)")
    args = ap.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose >= 2 else
        (logging.INFO if args.verbose >= 1 else logging.WARNING),
        format="%(levelname)s %(message)s")
    if not (args.env or args.anims or args.plm or args.v48 or args.w59 or
            args.w70_cams or args.map_data or args.env_fx or args.fx_tex or
            args.fire_tex or args.tv_paint or args.w93e_env or args.audio or
            args.cutscene_audio):
        ap.error("need --env and/or --anims and/or --plm and/or --v48 "
                 "and/or --w59 and/or --w70-cams and/or --map-data "
                 "and/or --env-fx and/or --fx-tex and/or --fire-tex "
                 "and/or --tv-paint and/or --w93e-env and/or --audio")
    fire_resolver = None
    tv_resolver = None
    if args.fire_tex or args.tv_paint:
        if not args.tim_root:
            ap.error("--fire-tex/--tv-paint need --tim-root DIR (the TIM root: "
                     "FIRE.TIM / TV1-3.TIM / the room TIMs)")
        # W181 (the W155-2 conversion's own regression): the local
        # `import logging` here SHADOWED the module-level import for the
        # WHOLE of main() — Python binds the name function-locally at
        # compile time, so the `logging.basicConfig` ~15 lines up (which
        # runs FIRST) raised UnboundLocalError on EVERY invocation and
        # the tool has been un-runnable since that wave. The module-level
        # import at the top serves this call.
        fire_resolver = ipd2gltf.TextureResolver(
            [os.path.abspath(r) for r in args.tim_root], log=logging.getLogger("refresh"))
        tv_resolver = fire_resolver
    audio_resolver = None
    if args.audio or args.cutscene_audio:
        if not args.snd_root:
            ap.error("--audio/--cutscene-audio need --snd-root DIR (the SND "
                     "root with the ambient .VAB banks)")
        audio_resolver = _audio_resolver(args.snd_root)
    changed = 0
    for p in args.glb:
        if refresh(p, args.env, args.anims, args.plm, args.v48, args.w59,
                   args.w70_cams, args.write, do_mapdata=args.map_data,
                   do_env_fx=args.env_fx, do_fx_tex=args.fx_tex,
                   fx_tim_dir=args.fx_tex_dir,
                   do_fire_tex=args.fire_tex,
                   fire_resolver=fire_resolver, do_tv_paint=args.tv_paint,
                   tv_resolver=tv_resolver, do_w93e_env=args.w93e_env,
                   do_audio=args.audio, audio_resolver=audio_resolver,
                   do_cs_audio=args.cutscene_audio):
            changed += 1
    log.info("%d/%d GLBs %s", changed, len(args.glb),
             "refreshed" if args.write else "stale (dry-run)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
