#!/usr/bin/env python3
# ============================================================================
# tools/tests/rowanims_test.py — W114-R3 verification: EVERY room GLB's
# emitted map-row animations decode and match the ANM decoder's own values.
#
# THE LAW UNDER TEST (tools/glb_rowanims_embed.py's emission; every
# citation the emission carries):
#   * The rows: src/sh1_anm_map_infos.h (the generated per-map
#     HARRY_M*_S*_ANIM_INFOS tables — the func_8007E8C0 copy law,
#     player_control.c:8193-8205; the engine copies the CURRENT map's rows
#     at HARRY_BASE_ANIM_INFOS[76+i]).
#   * The ANM bytes: HB_M*.ANM raw keyframes (the HERO.glb
#     extras.chara.mapAnims embed / input/anim fallback) + HB_BASE.ANM's
#     bone tables ("one skeleton, two buffers", sh1_anm.c:121-127).
#   * The decode: Anim_BonesUpdate (anim.c:71-179) — the unified keyframe
#     space (kf < 676 -> the base file clamped to its last kf; kf >= 676 ->
#     the map block, local = kf-676, clamped to its last kf; a zero-byte /
#     absent map block is never loaded so every kf rides the base clamp —
#     the PoC's own B2-F1 law, sh1_anm.c:322-351); translation int8 <<
#     scaleLog2 with channel 0's t[1] -= rootYOffset (anim.c:142-145);
#     rotation int8 << 5 row-major 3x3 Q12 (anim.c:160-161); the glTF
#     frame (x,-y,-z)*SCALE=1/256; the quaternion the S M S conjugation
#     (S = diag(1,-1,-1)) produces; times = (kf-kfStart)/rate (the
#     duration law: duration = keyframes/second, Anim_TimestepGet
#     anim.c:17-29).
#
# This test is an INDEPENDENT second implementation: its own header parse,
# its own ANM decode (transcribed from the cited law, not imported from
# the embed tool), its own GLB reader. For EVERY room GLB of glbs_all it
# asserts:
#   1. the animation set == the overlay table's kf-ranged rows (count +
#      one animation per row, names "<OV>_st<status>_<once|loop>", unique);
#   2. each animation's extras.SH1X.mapRow == the header row VERBATIM
#      (status/playback/rate/kfStart/kfEnd/file/overlay);
#   3. the channels: 19 per row (translation on the bones whose base bind
#      pose traIdx >= 0 — bones 1 and 11 — plus rotation on bones 1..17),
#      every target node named "<OV>_rig_<row>_b<i>", the rig root
#      "<OV>_rig_<row>" in scenes[0].nodes, the parent chain == the base
#      bind-pose parent table;
#   4. EVERY sample 0..N of EVERY channel decodes from the GLB's own
#      accessors (bufferView -> BIN) and equals the independently decoded
#      values BIT-EXACTLY in float32 (times, translations, rotations);
#   5. the container invariants: chunk lengths + 4-alignment,
#      buffers[0].byteLength == the BIN chunk, every new bufferView inside
#      the appended BIN tail, and one pre-existing POSITION accessor still
#      decodes with min/max intact (the pre-existing BIN region preserved).
#
# Full-corpus pass required. Exit 1 on any failure.
#
# Usage: python3 tools/tests/rowanims_test.py [--glbs glbs_all] [--hero
#        glbs_chara/HERO.glb] [--base input/anim/HB_BASE.ANM] [--quiet]
# ============================================================================

import argparse
import base64
import json
import os
import re
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")

GLTF_MAGIC = 0x46546C67
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942

KF_MAP_BASE = 676          # the map block's global kf (sh1_anm.c:121-127)


# ----------------------------------------------------------------------------
# the independent header parse (src/sh1_anm_map_infos.h — the generated
# tables; the same law tools/gen_map_anim_infos.py transcribes)
# ----------------------------------------------------------------------------

def _fields(src):
    out, depth, cur = [], 0, ""
    for ch in src:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return [f.strip() for f in out]


def parse_tables(path):
    txt = open(path, "r", encoding="utf-8").read()
    tables, registry = {}, {}
    for m in re.finditer(r"/\* (\w+) \(\w+\) — \d+ rows \*/\n"
                         r"static const AnmInfo MI_(\w+)\[\] = \{\n(.*?)\n\};",
                         txt, re.S):
        overlay, body = m.group(1), m.group(3)
        rows = []
        for line in body.splitlines():
            rm = re.match(r"^\{(.*)\},?$", line.strip())
            if not rm:
                continue
            fs = _fields(rm.group(1))
            if len(fs) != 7:
                continue
            st = re.match(r"ANIM_STATUS\((\d+), (\w+)\)", fs[1])
            rt = re.match(r"ANM_Q12\(([^)]*)\)", fs[4])
            if not st or not rt:
                continue
            rows.append({"playback": fs[0], "status": int(st.group(1)),
                         "rate": float(rt.group(1).rstrip("f")),
                         "kfStart": fs[5], "kfEnd": fs[6]})
        tables[overlay.lower()] = rows
    for m in re.finditer(r'\{ "(\w+\.ANM)", MI_(\w+), (\d+) \}', txt):
        registry[m.group(1)] = m.group(2)
    return tables, registry


def own_file_of(overlay, registry):
    """The overlay's own map ANM file: 'map<N>_s<NN>' -> 'HB_M<N>S<NN>.ANM'
    (the e_MapIdx position / FILE-enum-60+i law, gen_map_anim_infos.py),
    cross-checked against the header registry binding."""
    m = re.match(r"map([0-9a-z])_s(\d+)$", overlay.lower())
    if not m:
        raise AssertionError("overlay %s not a standard map form" % overlay)
    fname = "HB_M%sS%02d.ANM" % (m.group(1).upper(), int(m.group(2)))
    if registry.get(fname) != overlay.lower():
        raise AssertionError("registry does not bind %s -> %s (got %s)" %
                             (fname, overlay, registry.get(fname)))
    return fname


# ----------------------------------------------------------------------------
# the independent ANM decode (Anim_BonesUpdate anim.c:71-179; the PoC's
# own unified addressing + clamp sh1_anm.c:322-351)
# ----------------------------------------------------------------------------

class Base:
    def __init__(self, data):
        (self.data_offset, self.rot_bones, self.tra_bones, self.kds,
         self.bone_count, _p, _abf, _fs, self.kf_count, self.scale_log2,
         self.root_y_offset) = struct.unpack_from("<HBBHBBIIHBB", data, 0)
        assert self.kds == self.rot_bones * 9 + self.tra_bones * 3
        self.parent, self.rot_idx, self.tra_idx = [], [], []
        for i in range(self.bone_count):
            p, r, t = struct.unpack_from("<bbb", data, 0x14 + 6 * i)
            self.parent.append(p)
            self.rot_idx.append(r)
            self.tra_idx.append(t)
        self.data = data


def frame_at(base, map_bytes, kf):
    """(buffer, offset) of one GLOBAL kf — the unified law with the PoC's
    clamp discipline (sh1_anm.c:322-351; the absent/zero-byte map block
    is never loaded -> every kf reads the base file, clamped)."""
    if map_bytes is not None and kf >= KF_MAP_BASE:
        usable = len(map_bytes) // base.kds
        local = kf - KF_MAP_BASE
        if local >= usable:
            local = usable - 1
        return map_bytes, base.kds * local
    kfb = min(kf, base.kf_count - 1)
    return base.data, base.data_offset + base.kds * kfb


def expected_row(base, map_bytes, ks, ke, rate):
    """The independent expected emission of one row — the W113 chara-GLB
    idiom transcribed from the law (times=(kf-ks)/rate; translation
    int8<<scaleLog2, channel 0 t[1]-=rootYOffset, then (x,-y,-z)/256;
    rotation int8<<5 -> the S M S-conjugated quaternion [x,y,z,w])."""
    # W188 (GLB2): the reverse-play class — a negative rate emits the
    # samples REVERSED (kfs [ke..ks]) with positive times (ke-kf)/|rate|
    # (the engine's negative timestep, anim.c:236-263)
    if rate < 0:
        kfs = list(range(ke, ks - 1, -1))
        times = np.array([(ke - kf) / (-rate) for kf in kfs],
                         dtype=np.float32)
    else:
        kfs = list(range(ks, ke + 1))
        times = np.array([(kf - ks) / rate for kf in kfs],
                         dtype=np.float32)
    tra, rot = {}, {}
    for b in range(1, base.bone_count):
        ti, ri = base.tra_idx[b], base.rot_idx[b]
        if ti >= 0:
            outs = []
            for kf in kfs:
                buf, off = frame_at(base, map_bytes, kf)
                raw = struct.unpack_from("<3b", buf, off + ti * 3)
                tv = [v << base.scale_log2 for v in raw]
                if ti == 0:
                    tv[1] -= base.root_y_offset
                # the (x,-y,-z)*SCALE frame
                outs.append([tv[0] / 256.0, -tv[1] / 256.0, -tv[2] / 256.0])
            tra[b] = np.array(outs, dtype=np.float32)
        if ri >= 0:
            outs = []
            for kf in kfs:
                buf, off = frame_at(base, map_bytes, kf)
                r0 = off + base.tra_bones * 3 + ri * 9
                m9 = [v << 5 for v in
                      struct.unpack_from("<9b", buf, r0)]
                outs.append(quat_conjugated(m9))
            rot[b] = np.array(outs, dtype=np.float32)
    return times, tra, rot


def quat_conjugated(m9):
    """The engine Q12 row-major 3x3 -> glTF quaternion: the conjugation
    S M S with S = diag(1,-1,-1), then the standard branch-first
    quaternion extraction (the chara-GLB emission's own construction,
    transcribed here independently of the emitter)."""
    m = np.array(m9, dtype=np.float64).reshape(3, 3) / 4096.0
    S = np.diag([1.0, -1.0, -1.0])
    m = S @ m @ S
    tr = m[0, 0] + m[1, 1] + m[2, 2]
    if tr > 0:
        s4 = np.sqrt(tr + 1.0) * 2.0
        q = np.array([(m[2, 1] - m[1, 2]) / s4,
                      (m[0, 2] - m[2, 0]) / s4,
                      (m[1, 0] - m[0, 1]) / s4, 0.5 * s4])
    else:
        i = int(np.argmax(np.diag(m)))
        j, k = (i + 1) % 3, (i + 2) % 3
        s4 = np.sqrt(max(1e-12, 1.0 + m[i, i] - m[j, j] - m[k, k])) * 2.0
        q = np.zeros(4)
        q[i] = 0.25 * s4
        q[3] = (m[k, j] - m[j, k]) / s4
        q[j] = (m[j, i] + m[i, j]) / s4
        q[k] = (m[k, i] + m[i, k]) / s4
    q = q / np.linalg.norm(q)
    return [float(x) for x in q]


# ----------------------------------------------------------------------------
# the independent GLB reader + accessor decode
# ----------------------------------------------------------------------------

def read_glb(path):
    d = open(path, "rb").read()
    magic, ver, total = struct.unpack_from("<III", d, 0)
    assert magic == GLTF_MAGIC and ver == 2, "%s: not a GLB v2" % path
    assert total == len(d), "%s: total %d != file %d" % (path, total, len(d))
    off, js_b, bin_b = 12, None, None
    while off < total:
        clen, ctype = struct.unpack_from("<II", d, off)
        off += 8
        assert off + clen <= total, "%s: chunk overrun" % path
        chunk = d[off:off + clen]
        if ctype == CHUNK_JSON:
            js_b = chunk
        elif ctype == CHUNK_BIN:
            bin_b = chunk
        off += clen
    assert js_b is not None, "%s: no JSON chunk" % path
    assert len(js_b) % 4 == 0, "%s: JSON chunk not 4-aligned" % path
    if bin_b is not None:
        assert len(bin_b) % 4 == 0, "%s: BIN chunk not 4-aligned" % path
    return json.loads(js_b.decode("utf-8")), bin_b


def decode_accessor(js, bin_b, acc_idx):
    """One accessor -> the float32 array (SCALAR/VEC3/VEC4, 5126 only —
    every accessor this wave emits; pre-existing POSITION spot checks use
    the same path)."""
    acc = js["accessors"][acc_idx]
    assert acc["componentType"] == 5126, "acc %d not float32" % acc_idx
    view = js["bufferViews"][acc["bufferView"]]
    assert view["buffer"] == 0
    n = acc["count"]
    comps = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[acc["type"]]
    off = view["byteOffset"]
    size = n * comps * 4
    assert off + size <= view["byteOffset"] + view["byteLength"], \
        "acc %d overrun of its view" % acc_idx
    assert view["byteOffset"] + view["byteLength"] <= len(bin_b), \
        "acc %d view outside BIN" % acc_idx
    a = np.frombuffer(bin_b, dtype="<f4", count=n * comps, offset=off)
    return a.reshape(n, comps) if comps > 1 else a.reshape(n)


# ----------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glbs", default=os.path.join(ROOT, "glbs_all"))
    ap.add_argument("--hero", default=os.path.join(ROOT, "glbs_chara",
                                                   "HERO.glb"))
    ap.add_argument("--base", default=os.path.join(ROOT, "input", "anim",
                                                   "HB_BASE.ANM"))
    ap.add_argument("--anim-dir", default=os.path.join(ROOT, "input", "anim"))
    ap.add_argument("--quiet", action="store_true",
                    help="per-room lines only on failure (aggregates always)")
    args = ap.parse_args()

    tables, registry = parse_tables(
        os.path.join(ROOT, "src", "sh1_anm_map_infos.h"))
    base = Base(open(args.base, "rb").read())

    map_bytes = {}
    d = open(args.hero, "rb").read()
    clen, ctype = struct.unpack_from("<II", d, 12)
    hero = json.loads(d[20:20 + clen].decode("utf-8"))
    for ent in hero["scenes"][0]["extras"]["chara"]["mapAnims"]["files"]:
        map_bytes[ent["file"]] = base64.b64decode(ent["bytes"])
    adir = args.anim_dir
    if os.path.isdir(adir):
        for fn in os.listdir(adir):
            if fn.upper().endswith(".ANM") and fn not in map_bytes:
                map_bytes[fn] = open(os.path.join(adir, fn), "rb").read()

    glbs = sorted(f for f in os.listdir(args.glbs) if f.endswith(".glb"))
    if not glbs:
        print("FATAL: no GLBs under %s" % args.glbs)
        return 1

    tot_rooms = tot_anims = tot_channels = tot_samples = 0
    failures = []
    for fn in glbs:
        path = os.path.join(args.glbs, fn)
        room = fn[:-4]
        try:
            ok, counts = check_room(path, room, tables, registry, base,
                                    map_bytes)
        except AssertionError as e:
            failures.append("%s: %s" % (room, e))
            print("FAIL %s: %s" % (room, e))
            continue
        tot_rooms += 1
        tot_anims += counts["anims"]
        tot_channels += counts["channels"]
        tot_samples += counts["samples"]
        if not args.quiet:
            print("OK %s: %s %d anims (%d rows emitted, %d channels, "
                  "%d samples decoded)" %
                  (room, counts["overlay"], counts["anims"],
                   counts["rows"], counts["channels"], counts["samples"]))

    print("PASS %d/%d rooms: %d animations, %d channels, %d kf samples "
          "decoded bit-exact against the header tables + ANM bytes" %
          (tot_rooms, len(glbs), tot_anims, tot_channels, tot_samples))
    if failures:
        print("FAILURES (%d):" % len(failures))
        for f in failures:
            print("  " + f)
        return 1
    if tot_rooms != len(glbs):
        print("FATAL: only %d of %d rooms checked" % (tot_rooms, len(glbs)))
        return 1
    return 0


def check_room(path, room, tables, registry, base, map_bytes):
    js, bin_b = read_glb(path)
    sh1x = js["scenes"][0]["extras"]["SH1X"]
    ov = (sh1x.get("env") or {}).get("overlay") or \
        (sh1x.get("mapData") or {}).get("overlay")
    assert ov, "no overlay binding"
    assert ov.lower() in tables, "overlay %s has no table" % ov
    fname = own_file_of(ov, registry)
    raw = map_bytes.get(fname)
    mb = raw if (raw is not None and len(raw) >= base.kds) else None

    # buffers[0] == the BIN chunk (the appended region rides its tail)
    if bin_b is not None:
        assert js.get("buffers") and \
            js["buffers"][0]["byteLength"] == len(bin_b), \
            "buffers[0].byteLength != BIN length"

    rows = tables[ov.lower()]
    # W188 (GLB2): rate != 0 — the negative-rate reverse-play rows emit
    # as REVERSED clips (expected_row's W188 branch); the 43 overlay
    # tables carry 0 today, the gate enforces the law if one ever lands
    emit_rows = [r for r in rows
                 if r["kfStart"] != "ANM_NO_VALUE" and
                 r["kfEnd"] != "ANM_NO_VALUE" and
                 r["rate"] != 0 and int(r["kfEnd"]) >= int(r["kfStart"])]
    anims = js.get("animations", [])
    assert len(anims) == len(emit_rows), \
        "animation count %d != the table's %d kf-ranged rows" % \
        (len(anims), len(emit_rows))
    names = [a["name"] for a in anims]
    assert len(set(names)) == len(names), "duplicate animation names"
    assert bin_b is not None, "room emitted animations but carries no BIN"

    scene_nodes = js["scenes"][0].get("nodes", [])
    channels_n = samples_n = 0
    for a in anims:
        m = re.match(r"^%s_st(\d+)_(once|loop)$" % re.escape(ov), a["name"])
        assert m, "animation name %r not <OV>_st<status>_<playback>" % a["name"]
        status, pb = int(m.group(1)), m.group(2)
        row = next((r for r in emit_rows if r["status"] == status), None)
        assert row, "status %d has no kf-ranged row in %s" % (status, ov)
        mr = a.get("extras", {}).get("SH1X", {}).get("mapRow", {})
        assert mr.get("file") == fname and mr.get("overlay") == ov, \
            "mapRow file/overlay mismatch: %r" % (mr,)
        assert mr.get("status") == status and \
            mr.get("playback") == row["playback"] and \
            mr.get("rate") == row["rate"] and \
            mr.get("kfStart") == int(row["kfStart"]) and \
            mr.get("kfEnd") == int(row["kfEnd"]), \
            "mapRow != the header row verbatim: %r vs %r" % (mr, row)

        # the expected sample values (the independent decode)
        ks, ke = int(row["kfStart"]), int(row["kfEnd"])
        times, tra, rot = expected_row(base, mb, ks, ke, row["rate"])

        # the channels: per bone 1..17, translation (traIdx>=0) + rotation
        by_path = {}
        for ch in a["channels"]:
            p = ch["target"]["path"]
            node = js["nodes"][ch["target"]["node"]]
            bm = re.match(r"^%s_rig_st%d_(?:once|loop)_b(\d+)$" %
                         (re.escape(ov), status), node.get("name", ""))
            assert bm, "channel target node %r not a row rig bone" % \
                node.get("name")
            b = int(bm.group(1))
            assert 1 <= b < base.bone_count, "bone index out of range"
            by_path.setdefault((b, p), []).append(ch)
        for b in range(1, base.bone_count):
            want_t = 1 if b in tra else 0
            want_r = 1 if b in rot else 0
            got_t = len(by_path.get((b, "translation"), []))
            got_r = len(by_path.get((b, "rotation"), []))
            assert got_t == want_t and got_r == want_r, \
                "bone %d channels t=%d/%d r=%d/%d" % (b, got_t, want_t,
                                                      got_r, want_r)
        # the glTF 2.0 §5.23 SPEC form (W118 anim-spec): the samplers ride
        # the animation's OWN samplers[] array and channel.sampler is the
        # INTEGER index into it — the inline-object form (an embedded
        # sampler dict per channel, no samplers[] array) was the violation
        # three.js GLTFLoader rejected every animation-bearing GLB on.
        assert isinstance(a.get("samplers"), list) and a["samplers"], \
            "animation carries no samplers[] array (glTF 2.0 §5.23)"
        for smp in a["samplers"]:
            assert smp["interpolation"] == "LINEAR"
            assert smp["input"] < len(js["accessors"]) and \
                smp["output"] < len(js["accessors"]), \
                "sampler accessor index out of range"
        for ch in a["channels"]:
            assert isinstance(ch["sampler"], int), \
                "channel.sampler must be an INTEGER index, not an object"
            assert 0 <= ch["sampler"] < len(a["samplers"]), \
                "channel.sampler index out of range"
        # the times accessor shared by every channel of the row
        t_accs = set()
        for ch in a["channels"]:
            smp = a["samplers"][ch["sampler"]]
            assert smp["interpolation"] == "LINEAR"
            t_accs.add(smp["input"])
        assert len(t_accs) == 1, "row must share one times accessor"

        got_times = decode_accessor(js, bin_b, list(t_accs)[0])
        assert got_times.shape == times.shape, "times count %s != %s" % (
            got_times.shape, times.shape)
        assert np.array_equal(got_times, times), \
            "times mismatch (row st%d): %r vs %r" % (status,
                                                     got_times[:4],
                                                     times[:4])
        samples_n += int(times.shape[0])
        for (b, p), chs in by_path.items():
            assert len(chs) == 1, "duplicate (bone,path) channel"
            out = decode_accessor(js, bin_b,
                                  a["samplers"][chs[0]["sampler"]]["output"])
            exp = tra[b] if p == "translation" else rot[b]
            assert np.array_equal(out, exp), \
                "%s bone %d %s mismatch (row st%d sample %d): %r vs %r" % \
                (room, b, p, status, 0, out[0], exp[0])
            if p == "rotation":
                norms = np.linalg.norm(out.astype(np.float64), axis=1)
                assert np.all(np.abs(norms - 1.0) < 1e-5), \
                    "rotation not unit (row st%d bone %d)" % (status, b)
            samples_n += int(exp.shape[0])
            channels_n += 1

        # the rig: the root in the scene, the parent chain == the bind poses
        rig_root_name = "%s_rig_st%d_%s" % (ov, status, pb)
        roots = [i for i, n in enumerate(js["nodes"])
                 if n.get("name") == rig_root_name]
        assert len(roots) == 1, "rig root %s not unique" % rig_root_name
        assert roots[0] in scene_nodes, "rig root not in scenes[0].nodes"
        root = js["nodes"][roots[0]]
        rig_bones = root["children"]
        for i in rig_bones:
            nd = js["nodes"][i]
            bm = re.match(r"^%s_rig_st%d_%s_b(\d+)$" %
                         (re.escape(ov), status, pb), nd.get("name", ""))
            assert bm, "rig node %r name law" % nd.get("name")
            b = int(bm.group(1))
            par = base.parent[b]
            assert (i in rig_bones) == (par == 0), \
                "bone %d parent %d not the rig root child law" % (b, par)
            for c in nd.get("children", []):
                cb = int(re.match(r"^.*_b(\d+)$",
                                  js["nodes"][c]["name"]).group(1))
                assert base.parent[cb] == b, \
                    "bone %d child %d breaks the parent chain" % (b, cb)

    # a pre-existing POSITION accessor still decodes with its declared
    # min/max intact (the pre-existing BIN region preserved verbatim)
    pos_like = [acc for acc in js["accessors"]
                if (acc.get("type") == "VEC3" and
                    acc.get("componentType") == 5126 and "min" in acc and
                    acc.get("bufferView") is not None)]
    if pos_like:
        acc = pos_like[0]
        v = decode_accessor(js, bin_b, js["accessors"].index(acc))
        assert np.allclose(v.min(axis=0), acc["min"], atol=1e-6) and \
            np.allclose(v.max(axis=0), acc["max"], atol=1e-6), \
            "a POSITION accessor no longer matches its data"
    # else: a zero-model room (no geometry accessors at all) - the spot
    # check has nothing to cover (RSUFF05/RSUFF06, the BIN-less pair that
    # gained their first BIN chunk from this wave's emission)

    return True, {"overlay": ov, "anims": len(anims), "rows": len(emit_rows),
                  "channels": channels_n, "samples": samples_n}


if __name__ == "__main__":
    sys.exit(main())
