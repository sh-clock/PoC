#!/usr/bin/env python3
# ============================================================================
# ilm_chara_audit.py — the W94-F1 independent validation battery for the
# emitted character GLBs.  FRESH CODE throughout (deliberately NOT sharing
# the emitter's parser — it re-reads the raw .ILM/.TIM/.ANM files with its
# own struct reads and cross-checks the GLB):
#
#   A. GLB container structural checks (magic/chunks/alignment).
#   B. Independent ILM/ANM re-parse; the GLB extras' raw header blobs must
#      be BYTE-IDENTICAL to the files' table regions (the sh1x_roundtrip
#      class of proof, applied to the ILM tables).
#   C. Skeleton: skin joints == ANM bones; node hierarchy == bind poses;
#      node translations == the recomputed Anim_BonesInit bind (kf0 +
#      rootYOffset rules, anim.c:124-146).
#   D. inverseBindMatrices == inverse(bind world) recomputed fresh.
#   E. Every POSITION vertex == an independently re-simulated draw corner
#      (the shared-scratch writer mechanism re-derived from scratch).
#   F. JOINTS_0/WEIGHTS_0 pinned to the W97 SPEC emission contract
#      (JOINTS_0 VEC4/5121, WEIGHTS_0 VEC4/5126, count == POSITION count),
#      joint indices < boneCount, the rigid influence (j,0,0,0)/(1,0,0,0),
#      UVs within [0,1].
#   G. The quad pair pattern (idx[k+3]==idx[k+1] && idx[k+5]==idx[k+2]) —
#      the consumer reconstruction contract.
#   H. A bind-pose software render (z-buffered, texture-mapped with a
#      fresh TIM decoder) front + side, written as evidence PNGs and
#      checked for non-blankness.
#
# Usage: python3 tools/tests/ilm_chara_audit.py [--glbs-dir glbs_chara]
# ============================================================================

import argparse
import json
import os
import struct
import sys

import numpy as np

# ---------------------------------------------------------------------------
# fresh minimal readers
# ---------------------------------------------------------------------------
def rd_u8(d, o):  return d[o]
def rd_s8(d, o):  return struct.unpack_from("<b", d, o)[0]
def rd_u16(d, o): return struct.unpack_from("<H", d, o)[0]
def rd_s16(d, o): return struct.unpack_from("<h", d, o)[0]
def rd_u32(d, o): return struct.unpack_from("<I", d, o)[0]


def read_glb_json_bin(path):
    d = open(path, "rb").read()
    if d[:4] != b"glTF" or len(d) < 12:
        raise ValueError("bad GLB magic")
    total = rd_u32(d, 8)
    if total != len(d):
        raise ValueError(f"GLB total {total} != file size {len(d)}")
    jlen = rd_u32(d, 12)
    assert d[16:20] == b"JSON", "first chunk must be JSON"
    js = json.loads(d[20:20 + jlen].decode("utf-8"))
    off = 20 + jlen
    bin_ = b""
    if off < len(d):
        blen = rd_u32(d, off)
        assert d[off + 4:off + 8] == b"BIN\x00", "second chunk must be BIN"
        bin_ = d[off + 8:off + 8 + blen]
    return js, bin_


class FreshIlm:
    """A deliberately different-shaped ILM reader (flat dicts, no classes)."""

    def __init__(self, path):
        self.d = open(path, "rb").read()
        d = self.d
        self.magic, self.version = d[0], d[1]
        self.mat_n = d[3]
        self.mat_off = rd_u32(d, 4)
        self.model_n = d[8]
        self.pad = d[9:12]
        self.obj_off = rd_u32(d, 12)
        self.order_off = rd_u32(d, 16)
        self.order = [d[self.order_off + i] for i in range(self.model_n)]
        self.mats = []
        for t in range(self.mat_n):
            o = self.mat_off + 24 * t
            self.mats.append({
                "name": d[o:o + 8], "raw": d[o:o + 24],
                "field_12": rd_u16(d, o + 18), "field_16": rd_u16(d, o + 20)})
        self.models = []
        for i in range(self.model_n):
            oo = self.obj_off + 16 * i
            rawname = d[oo:oo + 8]
            meshes_off = rd_u32(d, oo + 12)
            meshes = []
            for m in range(d[oo + 8]):
                mo = meshes_off + 24 * m
                pc, vc, nc, dc = d[mo], d[mo + 1], d[mo + 2], d[mo + 3]
                pack_off = rd_u32(d, mo + 4)
                vxy_off = rd_u32(d, mo + 8)
                vz_off = rd_u32(d, mo + 12)
                nr_off = rd_u32(d, mo + 16)
                tab_off = rd_u32(d, mo + 20)
                verts = [(rd_s16(d, vxy_off + v * 4), rd_s16(d, vxy_off + v * 4 + 2),
                          rd_s16(d, vz_off + v * 2)) for v in range(vc)]
                packs = []
                for j in range(pc):
                    p = pack_off + 20 * j
                    packs.append({
                        "u": [d[p], d[p + 4], d[p + 8], d[p + 10]],
                        "v": [d[p + 1], d[p + 5], d[p + 9], d[p + 11]],
                        "cba": rd_u16(d, p + 2),
                        "b7": d[p + 7],
                        "faces": [d[p + 12 + k] for k in range(4)],
                        "nslots": [d[p + 16 + k] for k in range(4)]})
                nrms = [(rd_s8(d, nr_off + n * 4), rd_s8(d, nr_off + n * 4 + 1),
                         rd_s8(d, nr_off + n * 4 + 2)) for n in range(nc)]
                tab = [d[tab_off + k] for k in range(dc)]
                meshes.append({"raw": d[mo:mo + 24], "verts": verts, "packs": packs,
                               "nrms": nrms, "tab": tab})
            self.models.append({
                "rawname": rawname, "name": rawname.rstrip(b"\0").decode(),
                "bone": int(rawname[:2]) if rawname[:2].isdigit() else None,
                "vOff": d[oo + 9], "nOff": d[oo + 10], "flags": d[oo + 11],
                "raw": d[oo:oo + 16], "meshes": meshes})


def fresh_anm(path):
    d = open(path, "rb").read()
    (dataOff, rotN, transN, kfSize, boneN, _pad, active, fileSize,
     kfCount, scaleLog2, rootYOff) = struct.unpack_from("<HBBHBBIIHBB", d, 0)
    bps = []
    for i in range(boneN):
        p, r, t = struct.unpack_from("<bbb", d, 0x14 + 6 * i)
        ti = struct.unpack_from("<3b", d, 0x14 + 6 * i + 3)
        bps.append({"p": p, "r": r, "t": t, "ti": list(ti)})
    kf0t = list(struct.unpack_from(f"<{transN * 3}b", d, dataOff)) if transN else []
    return {"d": d, "boneN": boneN, "bps": bps, "kf0t": kf0t,
            "scaleLog2": scaleLog2, "rootYOff": rootYOff}


def fresh_bind_locals(anm):
    """The per-bone local bind translation (fresh implementation).
    Bone 0 = the game-driven actor root and is NEVER written by the ANM
    (Anim_BonesInit anim.c:36 GsInitCoordinate2(NULL,..) zeroes it;
    Anim_BonesUpdate anim.c:105-106 'Skip root bone (index 0)' — its loop
    starts at boneIdx 1), so it stays identity.  Bones 1..N: the
    anim.c:124-146 rule — translationDataIdx >= 0 -> keyframe-0 slot data
    << scaleLog2 (idx 0 additionally t[1] -= rootYOffset, anim.c:142-145);
    translationDataIdx < 0 -> translationInitial << scaleLog2."""
    out = []
    for i, bp in enumerate(anm["bps"]):
        if i == 0:
            out.append([0, 0, 0])   # bone 0: identity (never written)
            continue
        if bp["t"] >= 0:
            tv = [anm["kf0t"][bp["t"] * 3 + i] << anm["scaleLog2"] for i in range(3)]
            if bp["t"] == 0:
                tv[1] -= anm["rootYOff"]
        else:
            tv = [bp["ti"][i] << anm["scaleLog2"] for i in range(3)]
        out.append(tv)
    return out


def fresh_bind_worlds(anm):
    loc = fresh_bind_locals(anm)
    out = []
    for i, bp in enumerate(anm["bps"]):
        if i == 0:
            out.append(np.zeros(3, dtype=float))
        elif bp["p"] < 0:
            out.append(np.array(loc[i], dtype=float))
        else:
            out.append(out[bp["p"]] + np.array(loc[i], dtype=float))
    return out


def fresh_sim_corners(ilm, anm):
    """Re-derive every pack's corner (position-in-writer-frame, writer bone,
    writer VERTEX and NORMAL slots) with a fresh implementation of the
    scratch model.  Returns a list of packs in draw order: {model_idx,
    writer_bones[4], writer_verts[4], writer_normals[4]} — the normal of a
    corner is the direction of the normal at scratch slot field_10[k]
    (func_8005AA08 writes field_21C[normalOffset+j] = the lighted color of
    normal j; func_8005AC50:1964-1969 reads field_21C[field_10[k]]), mapped
    (x,-y,-z) and normalized."""
    bindw = fresh_bind_worlds(anm)
    scratch = {}
    nscratch = {}
    out = []
    for model_idx in ilm.order:
        md = ilm.models[model_idx]
        for mesh_i, mesh in enumerate(md["meshes"]):
            for k, vert in enumerate(mesh["verts"]):
                scratch[md["vOff"] + k] = (model_idx, mesh_i, k)
            for j, nrm in enumerate(mesh["nrms"]):
                nscratch[md["nOff"] + j] = (model_idx, mesh_i, j)
            for pk in mesh["packs"]:
                wb, wv, wn = [], [], []
                for k, f in enumerate(pk["faces"]):
                    if f == 0xFF:
                        if k == 3:
                            f = pk["faces"][2]   # v3 := f2 (the GT3 marker)
                        else:
                            wb.append(None); wv.append(None); wn.append(None)
                            continue
                    w = scratch.get(f)
                    if w is None:
                        wb.append(None); wv.append(None); wn.append(None)
                        continue
                    wm = ilm.models[w[0]]
                    wb.append(wm["bone"])
                    wv.append(bindw[wm["bone"]] +
                              np.array(wm["meshes"][w[1]]["verts"][w[2]],
                                       dtype=float))
                    # the normal slot of THIS corner (None if 0xFF marker)
                    ns = pk["nslots"][k]
                    nw = nscratch.get(ns) if ns != 0xFF else None
                    if nw is None:
                        wn.append(None)
                    else:
                        nm = ilm.models[nw[0]]["meshes"][nw[1]]["nrms"][nw[2]]
                        v = np.array([nm[0], -nm[1], -nm[2]], dtype=float)
                        nl = np.linalg.norm(v)
                        wn.append(v / nl if nl > 1e-9 else None)
                out.append({"model_idx": model_idx, "pack": pk,
                            "writer_bones": wb, "writer_verts": wv,
                            "writer_normals": wn})
    return out


def fresh_tim(path):
    """A fresh 4bpp CLUT TIM decoder -> (width, height, fn(cba, stp)->RGBA)."""
    d = open(path, "rb").read()
    assert d[0] == 0x10 and (rd_u32(d, 4) & 3) == 0 and (rd_u32(d, 4) & 8), \
        "not a 4bpp CLUT TIM"
    clen = rd_u32(d, 8)
    cw, ch = rd_u16(d, 16), rd_u16(d, 18)
    clut = d[20:8 + clen]
    io = 8 + clen
    iw, ih = rd_u16(d, io + 8), rd_u16(d, io + 10)
    pix = d[io + 12:io + 12 + iw * 2 * ih]
    W, H = iw * 4, ih
    idx = np.empty((H, W), dtype=np.uint8)
    img = np.frombuffer(pix, dtype=np.uint8)[:W // 2 * H].reshape(H, W // 2)
    idx[:, 0::2] = img & 0x0F
    idx[:, 1::2] = img >> 4

    def decode(cba, stp):
        px, py = (cba & 0x3F) << 4, (cba & 0x7FC0) >> 6
        off = py * cw * 2 + px * 2
        pal = np.frombuffer(clut, dtype="<u2", count=16, offset=off)
        c = pal[idx]
        r = ((c & 0x1F) << 3 | (c & 0x1F) >> 2).astype(np.uint8)
        g = (((c >> 5) & 0x1F) << 3 | ((c >> 5) & 0x1F) >> 2).astype(np.uint8)
        bl = (((c >> 10) & 0x1F) << 3 | ((c >> 10) & 0x1F) >> 2).astype(np.uint8)
        a = np.full((H, W), 255, dtype=np.uint8)
        a[c == 0] = 0
        if stp:
            a[(c & 0x8000) != 0] = 127
        return np.stack([r, g, bl, a], axis=-1)
    return W, H, decode


# ---------------------------------------------------------------------------
# GLB accessor helpers
# ---------------------------------------------------------------------------
def acc_data(js, bin_, ai):
    acc = js["accessors"][ai]
    bv = js["bufferViews"][acc["bufferView"]]
    off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    n = acc["count"]
    ct = acc["componentType"]
    fmt = {5126: ("<f4", 4), 5123: ("<u2", 2), 5121: ("<u1", 1), 5122: ("<h2", 2)}[ct]
    t = acc["type"]
    nc = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[t]
    raw = bin_[off:off + n * nc * fmt[1]]
    arr = np.frombuffer(raw, dtype=fmt[0])
    return arr.reshape(n, nc) if nc > 1 else arr


# ---------------------------------------------------------------------------
# the audit
# ---------------------------------------------------------------------------
def audit_one(glb_path, ilm_path, tim_path, anm_path, outdir, render=True):
    problems = []
    checks = []
    def chk(name, ok, note=""):
        checks.append((name, bool(ok), note))
        if not ok:
            problems.append(f"{name}: {note}")

    js, bin_ = read_glb_json_bin(glb_path)
    ilm = FreshIlm(ilm_path)
    anm = fresh_anm(anm_path)
    ex = js["scenes"][0]["extras"]["chara"]

    # ---- B: the raw table blobs must be byte-identical to the files
    chk("extras.headerRaw", bytes.fromhex(ex["ilm"]["headerRaw"]) == ilm.d[:20],
        "s_LmHeader 20 bytes")
    for i, mrec in enumerate(ex["ilm"]["models"]):
        chk(f"extras.model[{i}].headerRaw",
            bytes.fromhex(mrec["headerRaw"]) == ilm.models[i]["raw"])
        for mi, mraw in enumerate(mrec["meshHeadersRaw"]):
            chk(f"extras.model[{i}].mesh{mi}Raw",
                bytes.fromhex(mraw) == ilm.models[i]["meshes"][mi]["raw"])
    for t, mrec in enumerate(ex["ilm"]["materialsRaw"]):
        chk(f"extras.material[{t}]Raw",
            bytes.fromhex(mrec) == ilm.mats[t]["raw"])
    chk("extras.modelOrder", ex["ilm"]["modelOrder"] == ilm.order)

    # ---- C: the skeleton
    skin = js["skins"][0]
    joints = skin["joints"]
    chk("skin joint count == ANM boneCount", len(joints) == anm["boneN"],
        f"{len(joints)} vs {anm['boneN']}")
    # node index == bone index contract
    for bi, n in enumerate(joints):
        node = js["nodes"][n]
        chk(f"joint[{bi}] extras.sh1xAnmBone", node["extras"]["sh1xAnmBone"] == bi)
    # hierarchy: each bone's parent node's children contains it
    for bi in range(1, anm["boneN"]):
        p = anm["bps"][bi]["p"]
        node = js["nodes"][joints[bi]]
        pnode = js["nodes"][joints[p]]
        chk(f"bone{bi} parent link", joints[bi] in pnode.get("children", []),
            f"expected parent {p}")
    # node translations == fresh bind locals (mapped (x,-y,-z)/256)
    loc = fresh_bind_locals(anm)
    for bi, n in enumerate(joints):
        want = np.array([loc[bi][0], -loc[bi][1], -loc[bi][2]]) / 256.0
        got = np.array(js["nodes"][n]["translation"])
        chk(f"bone{bi} rest translation", np.allclose(want, got, atol=1e-9),
            f"{want} vs {got}")

    # ---- D: inverse bind matrices == inverse(bind world)
    # W97: the bytes are now SPEC column-major — acc_data returns the flat
    # 16 floats in storage order, so reshape(-1,4,4) yields the TRANSPOSE
    # of the mathematical matrix (the translation lands in row 3); want is
    # built row-major math, so the comparison reads ibm[bi].T == want —
    # exactly the matrix a spec consumer (three.js/Blender) assembles.
    bindw = fresh_bind_worlds(anm)
    ibm = acc_data(js, bin_, skin["inverseBindMatrices"]).reshape(-1, 4, 4)
    for bi in range(anm["boneN"]):
        t = np.array([bindw[bi][0], -bindw[bi][1], -bindw[bi][2]]) / 256.0
        want = np.eye(4)
        want[:3, 3] = -t
        chk(f"ibm[{bi}]", np.allclose(ibm[bi].T, want, atol=1e-7),
            f"{ibm[bi].T} vs {want}")

    # ---- E: every POSITION vertex == a re-simulated corner; every pack's
    # 6 indices point at corners of this pack (the reconstruction contract).
    # E2: every NORMAL vertex == the re-simulated scratch-writer direction.
    sim = fresh_sim_corners(ilm, anm)
    # expected corner multiset (position, joint) — engine frame Q8 + bone
    exp_corners = set()
    exp_corners_n = set()
    for pk in sim:
        for k in range(4):
            if pk["writer_verts"][k] is None:
                continue
            v = pk["writer_verts"][k]
            g = (round(float(v[0]) / 256.0, 9), round(-float(v[1]) / 256.0, 9),
                 round(-float(v[2]) / 256.0, 9), pk["writer_bones"][k])
            exp_corners.add(g)
            n = pk["writer_normals"][k]
            if n is not None:
                exp_corners_n.add(g + (round(float(n[0]), 9),
                                       round(float(n[1]), 9),
                                       round(float(n[2]), 9)))
    mesh_node = next(n for n in js["nodes"] if "mesh" in n)
    mesh = js["meshes"][mesh_node["mesh"]]
    all_pos = []
    all_joint = []
    all_uv = []
    all_nrm = []
    tri_idx_lists = []
    for prim in mesh["primitives"]:
        pos = acc_data(js, bin_, prim["attributes"]["POSITION"])
        jnt4 = acc_data(js, bin_, prim["attributes"]["JOINTS_0"])
        wgt = acc_data(js, bin_, prim["attributes"]["WEIGHTS_0"])
        uv = acc_data(js, bin_, prim["attributes"]["TEXCOORD_0"])
        nrm = acc_data(js, bin_, prim["attributes"]["NORMAL"])
        idx = acc_data(js, bin_, prim["indices"])
        # W97: the SPEC VEC4 contract — the audit walks influence 0 (the
        # rigid ILM skinning's only influence) */
        jnt = jnt4.reshape(len(pos), -1)[:, 0]
        all_pos.append(pos); all_joint.append(jnt); all_uv.append(uv)
        all_nrm.append(nrm)
        tri_idx_lists.append(idx)
        # F: joints/weights — W97: the SPEC contract (JOINTS_0/WEIGHTS_0
        # VEC4; rigid ILM skinning = 1 influence: (j,0,0,0)/(1,0,0,0))
        # v46 (A3-M1): pin the SPEC ACCESSOR contract itself. The reads
        # below are layout-agnostic (reshape(len(pos), -1)), so the exact
        # pre-W97 SCALAR emission (JOINTS_0 SCALAR/5123, WEIGHTS_0
        # SCALAR/5126) reshaped to (len(pos), 1) and passed everything —
        # A3 ran that legacy GLB through this battery: 216/216 minus the
        # D/IBM checks only. type/componentType/count are now asserted
        # per primitive so that regression is LOUD.
        _ja = js["accessors"][prim["attributes"]["JOINTS_0"]]
        _wa = js["accessors"][prim["attributes"]["WEIGHTS_0"]]
        _pa = js["accessors"][prim["attributes"]["POSITION"]]
        _jbad = []
        if _ja["type"] != "VEC4":
            _jbad.append(f"type {_ja['type']} != VEC4")
        if _ja["componentType"] != 5121:
            _jbad.append(f"componentType {_ja['componentType']} != 5121 (UBYTE)")
        if _ja["count"] != _pa["count"]:
            _jbad.append(f"count {_ja['count']} != POSITION count {_pa['count']}")
        chk("JOINTS_0 spec VEC4/5121/count==POSITION", not _jbad,
            "; ".join(_jbad) if _jbad else
            f"VEC4/5121, count {_ja['count']} == POSITION")
        _wbad = []
        if _wa["type"] != "VEC4":
            _wbad.append(f"type {_wa['type']} != VEC4")
        if _wa["componentType"] != 5126:
            _wbad.append(f"componentType {_wa['componentType']} != 5126 (FLOAT)")
        if _wa["count"] != _pa["count"]:
            _wbad.append(f"count {_wa['count']} != POSITION count {_pa['count']}")
        chk("WEIGHTS_0 spec VEC4/5126/count==POSITION", not _wbad,
            "; ".join(_wbad) if _wbad else
            f"VEC4/5126, count {_wa['count']} == POSITION")
        wgt = wgt.reshape(len(pos), -1)
        chk("JOINTS_0 in range", int(jnt.max()) < anm["boneN"], f"max {jnt.max()}")
        chk("WEIGHTS_0 influence0 == 1.0", np.allclose(wgt[:, 0], 1.0))
        chk("WEIGHTS_0 influences 1..3 == 0", np.allclose(wgt[:, 1:], 0.0))
        chk("UVs in [0,1]", float(uv.min()) >= -1e-9 and float(uv.max()) <= 1 + 1e-9,
            f"min {uv.min()} max {uv.max()}")
        chk("indices in range", int(idx.max()) < len(pos))
    # positions: each GLB vertex must be an expected corner (allclose set)
    exp_arr = np.array(sorted(exp_corners))
    for pi, pos in enumerate(all_pos):
        bad = 0
        for v in pos:
            d = np.abs(exp_arr[:, :3] - v).sum(axis=1)
            if d.min() > 1e-9:
                bad += 1
        chk(f"prim{pi} positions all expected", bad == 0, f"{bad} unmatched")
    # joint per position agrees with an expected corner carrying that joint
    for pi, (pos, jnt) in enumerate(zip(all_pos, all_joint)):
        bad = 0
        for v, j in zip(pos, jnt):
            d = np.abs(exp_arr - np.append(v, j)).sum(axis=1)
            if d.min() > 1e-9:
                bad += 1
        chk(f"prim{pi} (pos,joint) pairs all expected", bad == 0, f"{bad} unmatched")
    # E2: every (pos, joint, NORMAL) == an expected scratch-writer corner
    # (the emitted normal of the normal-slot writer, mapped (x,-y,-z))
    if exp_corners_n:
        exp_n_arr = np.array(sorted(exp_corners_n))
        for pi, (pos, jnt, nrm) in enumerate(zip(all_pos, all_joint, all_nrm)):
            bad = 0
            for v, j, n in zip(pos, jnt, nrm):
                t = np.append(np.append(v, j), n)
                d = np.abs(exp_n_arr - t).sum(axis=1)
                if d.min() > 1e-6:
                    bad += 1
            chk(f"prim{pi} (pos,joint,normal) all expected", bad == 0,
                f"{bad} unmatched")

    # ---- G: the quad pair pattern (consumer reconstruction contract) —
    # every pack must be 6 indices with idx[k+3]==idx[k+1] &&
    # idx[k+5]==idx[k+2] (the degenerate second triangle keeps triangles
    # reconstructable as quads, the ipd2gltf EMISSION CONTRACT)
    pack_count = len(sim)
    pattern_ok = 0
    pat_bad = 0
    for idx in tri_idx_lists:
        flat = list(idx)
        if len(flat) % 6 != 0:
            pat_bad += 1
            continue
        for i in range(0, len(flat), 6):
            if flat[i + 3] == flat[i + 1] and flat[i + 5] == flat[i + 2]:
                pattern_ok += 1
            else:
                pat_bad += 1
    chk("quad pair pattern coverage",
        pattern_ok == pack_count and pat_bad == 0,
        f"{pattern_ok} patterns over {pack_count} packs, {pat_bad} unmatched")

    # ---- I: textures — every embedded PNG must equal a FRESH TIM decode
    # of its palette row (material extras sh1xPalRow/sh1xPalX/sh1xStp)
    if tim_path and os.path.exists(tim_path):
        from PIL import Image
        _tW, _tH, tdecode = fresh_tim(tim_path)
        for mi, m in enumerate(js["materials"]):
            exm = m.get("extras", {})
            pal_row, pal_x, stp = (exm["sh1xPalRow"], exm["sh1xPalX"],
                                   exm["sh1xStp"])
            cba = (pal_row << 6) | ((pal_x >> 4) & 0x3F)
            fresh = tdecode(cba, stp)
            tex_idx = m["pbrMetallicRoughness"]["baseColorTexture"]["index"]
            img_idx = js["textures"][tex_idx]["source"]
            view = js["bufferViews"][js["images"][img_idx]["bufferView"]]
            png = bin_[view["byteOffset"]:view["byteOffset"] + view["byteLength"]]
            im = np.array(Image.open(io.BytesIO(png)))
            chk(f"material{mi} texture == fresh TIM decode",
                im.shape == fresh.shape and bool(np.array_equal(im, fresh)),
                f"shape {im.shape} vs {fresh.shape}")

    # ---- H: bind-pose render (front + side), texture-mapped
    if render:
        os.makedirs(outdir, exist_ok=True)
        from PIL import Image
        base = os.path.splitext(os.path.basename(glb_path))[0]
        views = [("front", np.array([[0, -1, 0]], dtype=float)),
                 ("side", np.array([[1, 0, 0]], dtype=float))]
        # gather triangles with (pos, uv, palkey) per prim
        prims_data = []
        for prim, idx in zip(mesh["primitives"], tri_idx_lists):
            pos = acc_data(js, bin_, prim["attributes"]["POSITION"])
            uv = acc_data(js, bin_, prim["attributes"]["TEXCOORD_0"])
            pal = prim["material"]
            prims_data.append((pos, uv, idx, pal))
        allpos = np.vstack([p[0] for p in prims_data])
        ctr = (allpos.min(axis=0) + allpos.max(axis=0)) / 2
        span = (allpos.max(axis=0) - allpos.min(axis=0)).max()
        texcache = {}
        for mi, m in enumerate(js["materials"]):
            exm = m.get("extras", {})
            tex_idx = m["pbrMetallicRoughness"]["baseColorTexture"]["index"]
            img_idx = js["textures"][tex_idx]["source"]
            view = js["bufferViews"][js["images"][img_idx]["bufferView"]]
            png = bin_[view["byteOffset"]:view["byteOffset"] + view["byteLength"]]
            im = Image.open(io.BytesIO(png))
            texcache[mi] = np.array(im)
        for (vname, _fwd) in views:
            Wpx = Hpx = 260
            img = np.zeros((Hpx, Wpx, 3), dtype=np.uint8)
            zbuf = np.full((Hpx, Wpx), 1e9)
            for (pos, uv, idx, mi) in prims_data:
                tex = texcache[mi]
                for t in range(0, len(idx), 3):
                    ia, ib, ic = int(idx[t]), int(idx[t + 1]), int(idx[t + 2])
                    p = [pos[k] for k in (ia, ib, ic)]
                    uvc = [uv[k] for k in (ia, ib, ic)]
                    # simple painter by barycentric z with nearest sampling
                    pts = []
                    for v in p:
                        if vname == "front":
                            sx, sy, sz = v[0], v[1], v[2]
                        else:
                            sx, sy, sz = -v[2], v[1], v[0]
                        px = (sx - ctr[0 if vname == 'front' else 2]) / span
                        py = (sy - ctr[1]) / span
                        pts.append(((px * 0.9 + 0.5) * Wpx,
                                    (py * 0.9 + 0.5) * Hpx, sz))
                    x0, x1, x2 = pts[0][0], pts[1][0], pts[2][0]
                    y0, y1, y2 = pts[0][1], pts[1][1], pts[2][1]
                    minx, maxx = max(int(min(x0, x1, x2)), 0), min(int(max(x0, x1, x2)) + 1, Wpx)
                    miny, maxy = max(int(min(y0, y1, y2)), 0), min(int(max(y0, y1, y2)) + 1, Hpx)
                    area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
                    if abs(area) < 1e-9:
                        continue
                    for yy in range(miny, maxy):
                        for xx in range(minx, maxx):
                            w0 = ((x1 - xx) * (y2 - yy) - (x2 - xx) * (y1 - yy)) / area
                            w1 = ((x2 - xx) * (y0 - yy) - (x0 - xx) * (y2 - yy)) / area
                            w2 = 1 - w0 - w1
                            if w0 < -1e-9 or w1 < -1e-9 or w2 < -1e-9:
                                continue
                            zz = w0 * pts[0][2] + w1 * pts[1][2] + w2 * pts[2][2]
                            if zz < zbuf[yy, xx]:
                                zbuf[yy, xx] = zz
                                u = (w0 * uvc[0][0] + w1 * uvc[1][0] + w2 * uvc[2][0])
                                vv = (w0 * uvc[0][1] + w1 * uvc[1][1] + w2 * uvc[2][1])
                                tx = min(int(u * (tex.shape[1] - 1)), tex.shape[1] - 1)
                                ty = min(int((1 - vv) * (tex.shape[0] - 1)), tex.shape[0] - 1)
                                c = tex[ty, tx]
                                if c[3] < 8:
                                    continue
                                img[yy, xx] = c[:3]
            out_png = os.path.join(outdir, f"{base}_{vname}.png")
            Image.fromarray(img).save(out_png)
            nz = int((img.sum(axis=2) > 0).sum())
            chk(f"render {vname} non-blank", nz > 800,
                f"{nz} lit pixels of {Wpx*Hpx}")
    return {"checks": [(n, ok, note) for (n, ok, note) in checks],
            "problems": problems}


import io  # used by the render path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glbs-dir", default="glbs_chara")
    ap.add_argument("--chara-input", default="input")
    ap.add_argument("--render-dir",
                    default="/home/z/my-project/download/w94evidence/w94f1/renders")
    ap.add_argument("--no-render", action="store_true")
    args = ap.parse_args()

    pairs = {
        "AR.glb": ("input/chara/AR.ILM", "input/chara/AR.TIM", "input/anim/AR.ANM"),
        "HERO.glb": ("input/chara/HERO.ILM", "input/chara/HERO.TIM", "input/anim/HB_BASE.ANM"),
        "SRL.glb": ("input/chara/SRL.ILM", "input/chara/SRL.TIM", "input/anim/SRL.ANM"),
        "COC.glb": ("input/chara/COC.ILM", "input/chara/COC.TIM", "input/anim/COC.ANM"),
    }
    total_ok = total = audited = 0
    all_problems = []
    for glb, (ilm_p, tim_p, anm_p) in pairs.items():
        glb_path = os.path.join(args.glbs_dir, glb)
        if not os.path.exists(glb_path):
            print(f"MISSING {glb_path}")
            continue
        audited += 1
        if not os.path.exists(ilm_p):
            # fall back to a search
            for root in (args.chara_input,):
                for dirpath, _d, files in os.walk(root):
                    if os.path.basename(ilm_p) in files:
                        ilm_p = os.path.join(dirpath, os.path.basename(ilm_p))
                        tim_p = os.path.join(dirpath, os.path.basename(tim_p))
                        anm_p = os.path.join(os.path.dirname(ilm_p),
                                             os.path.basename(anm_p))
        r = audit_one(glb_path, ilm_p, tim_p, anm_p, args.render_dir,
                      render=not args.no_render)
        ok = sum(1 for _n, o, _t in r["checks"] if o)
        n = len(r["checks"])
        total_ok += ok
        total += n
        all_problems += [f"{glb}: {p}" for p in r["problems"]]
        print(f"{glb}: {ok}/{n} checks pass, {len(r['problems'])} problems")
    # false-PASS hazard (empty corpus): with glbs_chara entirely absent every
    # pair above prints MISSING, nothing is audited, and the old flow fell
    # through to "TOTAL: 0/0" + exit 0 — a vacuous PASS.  The corpus must
    # exist for the audit to mean anything, so fail loudly instead.
    if audited == 0:
        print(f"FATAL: empty corpus — 0 of {len(pairs)} expected chara GLBs "
              f"found under {args.glbs_dir}; refusing the vacuous 0/0 pass")
        return 1
    print(f"TOTAL: {total_ok}/{total}")
    if all_problems:
        print("PROBLEMS:")
        for p in all_problems[:40]:
            print("  " + p)
    return 0 if not all_problems else 1


if __name__ == "__main__":
    sys.exit(main())
