#!/usr/bin/env python3
# ============================================================================
# ilm2gltf.py — Silent Hill 1 character (.ILM + .TIM + .ANM) -> skinned GLB
# W94-F1 (the ripper half; engine/ANM playback is F2's, NOT this tool's).
#
# GROUND TRUTH (silent-hill-decomp, every field verbatim-cited below):
#   * ILM = the LM model format used for skeletal characters
#     (docs/file_formats/ilm.ksy: "ILM is the 3D model format used for
#     skeletal characters in Silent Hill. The base format is LM.  Mesh
#     names store bone indices in the first two chars and bone names in
#     the remaining chars. Bone meshes are stored untransformed and the
#     ANM format is necessary to render the model correctly.")
#   * The LM container: include/bodyprog/formats/lm.h (s_LmHeader,
#     s_Material), include/bodyprog/formats/model.h (s_ModelHeader,
#     s_MeshHeader, s_Primitive), pointer fixups in
#     src/bodyprog/gfx/bodyprog_80055028.c:722-760 (Lm_HeaderPtrsInit /
#     ModelHeader_FixOffsets — all pointers are file-relative offsets).
#   * The character load chain:
#     src/bodyprog/world/draw.c:1157 WorldGfx_CharaModelLoad (queue the
#     .ILM + .TIM), :1229 WorldGfx_CharaModelProcessLoad
#       - Lm_HeaderPtrsInit (offset fixup)
#       - Lm_MaterialFileIdxApply (bind the material by the TIM file
#         name stem, materials.c:79-100 -> Lm_MaterialFsImageApply:110-128)
#       - Lm_MaterialFlagsApply (materials.c:229-267: rebases every prim's
#         clut (bits0) and UVs onto the live VRAM placement via
#         Model_MaterialFlagsApply, materials.c:269-311)
#       - Skeleton_Init + func_8004506C (bone.c:82-111: one skeleton bone
#         node per LM model, in MODEL ARRAY order) + func_80045258
#         (bone.c:154-174: the draw order = lmHdr->modelOrder) +
#         func_800452EC (bone.c:176-204: bone.modelIdx = the BONE INDEX
#         parsed from the first two ASCII digits of the model name) +
#         func_800453E8 (visibility flags).
#   * The draw: bone.c:264-415 func_80045534 — each bone node is drawn
#     under boneCoords[bone.modelIdx] (the ANM-driven GsCOORDINATE2
#     array; :361), via func_80057090 (bodyprog_80056D8C.c:129-165 ->
#     the field_B_0 path func_8005A21C:1569 for every chara model — all
#     four fetched charas carry field_B bit0).
#   * THE SHARED GTE VERTEX SCRATCH (the key ILM-only mechanic):
#     func_8005A900 (bodyprog_80056D8C.c:1788-1821) copies each drawn
#     model's vertex array into the SHARED scratch at
#     [s_ModelHeader.vertexOffset .. +vertexCount) and transforms ONLY
#     that slice by the model's bone matrix; func_8005AC50 (:1896-2042)
#     then emits each primitive's corners by ABSOLUTE scratch slot
#     (prim->faceIdxs, :1930-1931).  A face index may point OUTSIDE the
#     drawn model's own slice — the corner then reuses the VIEW-SPACE
#     vertex a previously drawn model left in that slot (modelOrder =
#     the draw order, func_80045258).  This is the cross-bone seam
#     welding: the corner rides the WRITER's bone.
#   * The ANM side (skeleton source only — playback is F2's):
#     include/bodyprog/formats/anm.h (s_AnmHeader, s_AnmBindPose) and
#     src/bodyprog/chara/anim.c:31-69 Anim_BonesInit
#     (curBoneCoord->super = &boneCoords[bindPoses[i].parentBone];
#     static bones get translationInitial << scaleLog2 and identity
#     rotation) — the bind skeleton of the GLB.
#   * The chara VRAM layout: draw.c:975-1025 Chara_FsImageCalc
#     (tPage/u/v/clutX/clutY per model slot) + fs_queue.c:643-677
#     Fs_QueuePostLoadTim (the TIM pixel block lands at VRAM
#     x = u + ((tPage[1]&0xF)<<6), y = v + ((tPage[1]<<4)&0x100), the
#     CLUT block at (clutX, clutY)) + materials.c:130-160
#     Material_FsImageApply (field_14 = (u*4, v) page-texel UV base for
#     4bpp, field_10 = (clutY<<6)|(clutX>>4)).
#
# EMISSION CONTRACT (glTF skinning that reproduces the engine verbatim):
#   * One glTF node per ANM bone, hierarchy from bindPoses[].parentBone.
#     Rest-pose local TRS = the Anim_BonesInit bind (identity rotation;
#     translation = translationInitial << scaleLog2, or keyframe-0 slot-0
#     data minus rootYOffset for the animated-translation bones —
#     anim.c:124-146; bone 0 is the game-driven actor root and stays
#     identity — anim.c:110-111 never writes bone 0).
#   * Mesh vertices are emitted in the ASSEMBLED BIND-POSE character
#     frame, with skin.inverseBindMatrices = inverse(bind world matrix)
#     per joint.  For any pose P the glTF skinning formula gives
#     v(P) = World_P(j) * inv(World_bind(j)) * (World_bind(j) * v_local)
#          = World_P(j) * v_local — EXACTLY the engine: every corner
#     rides the world matrix of the bone of the model that WROTE its
#     scratch slot when its primitive was drawn.
#   * Triangulation/winding: the PS1 GT4 draws (v0,v1,v2)+(v1,v3,v2)
#     (func_8005AC50:1933 f3==0xFF -> POLY_GT3, else POLY_GT4); the
#     export reverses to glTF CCW as (f0,f2,f1)+(f2,v3,f1) with
#     v3:=f2 for f3==0xFF — the SAME pair pattern as ipd2gltf's
#     EMISSION CONTRACT so a consumer can reconstruct quads
#     (idx[k+3]==idx[k+1] && idx[k+5]==idx[k+2]).
#   * Units/axes: engine Q8 units, y-down -> glTF meters via the
#     project-wide map (x,-y,-z) * (1/256) (ipd2gltf SCALE).
#
# Usage:
#   python3 tools/ilm2gltf.py --ilm input/chara/AR.ILM --tim input/chara/AR.TIM \
#       --anm input/anim/AR.ANM --out glbs_chara/AR.glb --chara Alessa
#   python3 tools/ilm2gltf.py --all-chara input --outdir glbs_chara
# ============================================================================

import argparse
import io
import json
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ipd2gltf import (SCALE, TimFile, GltfBuilder, u8, s8, u16, s16, u32)

# ---------------------------------------------------------------------------
# The verbatim CHARA_FILE_INFOS rows (src/bodyprog/sys/chara_file_infos.c
# CHARA_FILE_INFOS + include/bodyprog/sys/chara_file_infos.h s_CharaFileInfo
# field layout) for the charas this tool emits.  The full table is engine
# data; only the fetched set is embedded (a missing chara is an error, not
# a guess).
CHARA_FILE_INFOS = {
    "Harry":    {"animFile": "HB_BASE.ANM", "modelFile": "HERO.ILM", "textureFile": "HERO.TIM",
                 "field_6": "Q8(0.25)", "materialBlendMode": "BlendMode_Additive",
                 "field_8": None, "cameraAnchor": "CameraAnchor_Character",
                 "cameraOffsetY": "Q8(-0.7)",
                 "decompEnum": "Chara_Harry"},
    "Alessa":   {"animFile": "AR.ANM", "modelFile": "AR.ILM", "textureFile": "AR.TIM",
                 "field_6": "Q8(0.25)", "materialBlendMode": "BlendMode_Additive",
                 "field_8": None, "cameraAnchor": "CameraAnchor_Character",
                 "cameraOffsetY": "Q8(-0.5)",
                 "decompEnum": "Chara_Alessa"},
    "Cheryl":   {"animFile": "SRL.ANM", "modelFile": "SRL.ILM", "textureFile": "SRL.TIM",
                 "field_6": "Q8(0.25)", "materialBlendMode": "BlendMode_Subtractive",
                 "field_8": None, "cameraAnchor": "CameraAnchor_Character",
                 "cameraOffsetY": "Q8(-0.5)",
                 "decompEnum": "Chara_Cheryl"},
    "Creeper":  {"animFile": "COC.ANM", "modelFile": "COC.ILM", "textureFile": "COC.TIM",
                 "field_6": "Q8(0.25)", "materialBlendMode": "BlendMode_Subtractive",
                 "field_8": None, "cameraAnchor": "CameraAnchor_Character",
                 "cameraOffsetY": "Q8(-0.5)",
                 "decompEnum": "Chara_Creeper"},
}

# The decomp bone-index enum with names (verbatim).  Only Harry's is fully
# defined in the decomp (include/maps/common/characters/harry.h:79-101,
# e_HarryBone); the other charas have no complete enum, so their bones are
# named from the ILM model names (the ilm.ksy contract: "bone names in the
# remaining chars" of the 8-char model name).
HARRY_BONE_NAMES = [
    "Root", "Torso", "Head", "LeftShoulder", "LeftUpperArm", "LeftForearm",
    "LeftHand", "RightShoulder", "RightUpperArm", "RightForearm",
    "RightHand", "Hips", "LeftThigh", "LeftShin", "LeftFoot",
    "RightThigh", "RightShin", "RightFoot",
]

# The Harry mesh-swap tables, VERBATIM (draw.c:1352-1414
# WorldGfx_HarryMeshSwap statics; the indices are LM model ARRAY indices —
# func_80045468 walks them through Bone_ModelIdxIterator, bone.c:29-58;
# BoneHierarchy_MultiModel = -3, BoneHierarchy_End = -2, bone.h:10-14).
HARRY_MESH_SWAP = {
    "variantBase": {"name": "D_800A9ECC", "arrayIdxs": [19, -3, 22, -2]},
    "variants": {
        "HarryVariantMesh_RightHandEmpty": {"name": "D_800A9ED0", "arrayIdxs": [19, -2]},
        "HarryVariantMesh_HandMelee": {"name": "D_800A9ED4", "arrayIdxs": [20, -2]},
        "HarryVariantMesh_RightHandGun": {"name": "D_800A9ED8", "arrayIdxs": [21, -2]},
        "HarryVariantMesh_RightHandRifle": {"name": "D_800A9EDC", "arrayIdxs": [22, -2]},
        "HarryVariantMesh_5": {"name": "D_800A9EE0", "arrayIdxs": [-2]},
    },
    "swappableBase": {"name": "D_800A9EE4", "arrayIdxs": [17, 18, -2]},
    "swappables": {
        "HarrySwappableMesh_RightHand": {"name": "D_800A9EE8", "arrayIdxs": [17, -2]},
        "HarrySwappableMesh_LeftHand": {"name": "D_800A9EEC", "arrayIdxs": [18, -2]},
    },
    "enumValues": {"HarrySwappableMesh_None": 0, "HarrySwappableMesh_RightHand": 1,
                   "HarrySwappableMesh_LeftHand": 2,
                   "HarryVariantMesh_None": 0, "HarryVariantMesh_RightHandEmpty": 1,
                   "HarryVariantMesh_HandMelee": 2, "HarryVariantMesh_RightHandGun": 3,
                   "HarryVariantMesh_RightHandRifle": 4, "HarryVariantMesh_5": 5},
    "src": "draw.c:1352-1414 (func_80045468 toggles ModelFlag_31 per model array idx)",
}

# func_800571D0 (bodyprog_80056D8C.c:167-190) — field_B_1 -> OT section base.
OT_BASE_OF_FLAG_B1 = {0: 2, 1: 0, 2: 4, 3: 33, 4: 66, 5: 99}


# ---------------------------------------------------------------------------
# ILM (LM container) parse — struct-for-struct per formats/lm.h + model.h
# ---------------------------------------------------------------------------
class IlmMaterial:
    """s_Material (lm.h:11-31), 24 bytes, file form (texture is a relative
    offset in-file; the engine resolves it at Lm_HeaderPtrsInit)."""

    def __init__(self, data, off):
        self.name = data[off:off + 8].rstrip(b"\x00").decode("ascii", "replace")
        self.tex_off = u32(data, off + 8)
        self.field_C = u8(data, off + 12)
        self.field_E = u8(data, off + 14)
        self.field_F = u8(data, off + 15)
        self.field_10 = u16(data, off + 16)
        self.field_12 = u16(data, off + 18)
        self.field_14 = u16(data, off + 20)
        self.field_16 = u16(data, off + 22)
        self.raw = bytes(data[off:off + 24])


class IlmPrimitive:
    """s_Primitive (model.h:22-45), 20 bytes.
    bits1 byte @7: materialIdx:7 | isTransparent:1 (model.h:33-35)."""

    def __init__(self, data, off):
        self.u0, self.v0 = u8(data, off), u8(data, off + 1)
        self.bits0 = u16(data, off + 2)        # clut id (cba)
        self.u1, self.v1 = u8(data, off + 4), u8(data, off + 5)
        self.field_6 = u8(data, off + 6)
        self.b7 = u8(data, off + 7)
        self.material_idx = self.b7 & 0x7F
        self.is_transparent = (self.b7 >> 7) & 1
        self.u2, self.v2 = u8(data, off + 8), u8(data, off + 9)
        self.u3, self.v3 = u8(data, off + 10), u8(data, off + 11)
        self.faces = [u8(data, off + 12 + k) for k in range(4)]
        self.normal_slots = [u8(data, off + 16 + k) for k in range(4)]
        self.raw = bytes(data[off:off + 20])


class IlmMesh:
    """s_MeshHeader (model.h:48-59), 24 bytes.  unkPtr_14 = the normal slot
    table (unkCount_3 entries of slot->A-group index, the IPD-proven
    layout: a corner references slot j = prim->field_10[k]; its vertex is
    B[j] and its normal the A-group whose cumulative slot range contains j
    — ipd2gltf.py 'PLM_DATA_HEADER' contract, measured on 1936/1936 IPD
    meshes)."""

    def __init__(self, data, off, base):
        self.primitive_count = u8(data, off)
        self.vertex_count = u8(data, off + 1)
        self.normal_count = u8(data, off + 2)
        self.unk_count_3 = u8(data, off + 3)
        self.primitives = u32(data, off + 4)
        self.vertices_xy = u32(data, off + 8)
        self.vertices_z = u32(data, off + 12)
        self.normals = u32(data, off + 16)
        self.unk_ptr_14 = u32(data, off + 20)
        self.raw = bytes(data[off:off + 24])
        # resolved arrays (offsets are lmHdr-relative — ModelHeader_FixOffsets,
        # bodyprog_80055028.c:746-760)
        self.verts = [(s16(data, base + self.vertices_xy + v * 4),
                       s16(data, base + self.vertices_xy + v * 4 + 2),
                       s16(data, base + self.vertices_z + v * 2))
                      for v in range(self.vertex_count)]
        self.prim_list = [IlmPrimitive(data, base + self.primitives + 20 * j)
                          for j in range(self.primitive_count)]
        self.normals_a = [(s8(data, base + self.normals + n * 4),
                           s8(data, base + self.normals + n * 4 + 1),
                           s8(data, base + self.normals + n * 4 + 2),
                           u8(data, base + self.normals + n * 4 + 3))
                          for n in range(self.normal_count)]
        self.slot_table = [u8(data, base + self.unk_ptr_14 + k)
                           for k in range(self.unk_count_3)]


class IlmModel:
    """s_ModelHeader (model.h:62-73), 16 bytes.  name[0:2] = the ASCII bone
    index (bone.c:189-199 func_800452EC: tens = name[0]-'0',
    ones = name[1]-'0'); name[2:] = the bone/mesh name (ilm.ksy)."""

    def __init__(self, data, off, base):
        raw_name = bytes(data[off:off + 8])
        self.name = raw_name.rstrip(b"\x00").decode("ascii", "replace")
        self.raw_name = raw_name
        digits = raw_name[:2]
        self.bone = (int(digits) if digits.isdigit() else None)
        self.mesh_count = u8(data, off + 8)
        self.vertex_offset = u8(data, off + 9)   # scratch base (func_8005A900)
        self.normal_offset = u8(data, off + 10)  # normal slot table base
        self.field_B = u8(data, off + 11)
        self.meshes_off = u32(data, off + 12)
        self.raw = bytes(data[off:off + 16])
        self.meshes = [IlmMesh(data, base + self.meshes_off + 24 * m, base)
                       for m in range(self.mesh_count)]

    @property
    def flag_b0(self):    # bit 0: the chara draw path func_8005A21C
        return self.field_B & 1

    @property
    def flag_b1(self):    # bits 1-3: OT section base selector
        return (self.field_B >> 1) & 7

    @property
    def flag_b4(self):    # bits 4-5: alternate draw path func_80059D50
        return (self.field_B >> 4) & 3

    @property
    def unk_b6(self):
        return (self.field_B >> 6) & 3

    @property
    def ot_base(self):    # func_800571D0, verbatim
        return OT_BASE_OF_FLAG_B1.get(self.flag_b1, 2)


class IlmFile:
    """s_LmHeader (lm.h:34-45), 20 bytes + the tables.  All offsets are
    relative to the header (PTR_OFFSET_RESOLVE, bodyprog_80055028.c:722-744)."""

    def __init__(self, data):
        self.data = data
        self.magic = u8(data, 0)              # LM_HEADER_MAGIC '0' (lm.h:7)
        self.version = u8(data, 1)            # LM_VERSION 6 (lm.h:8)
        self.is_loaded = u8(data, 2)          # runtime bool, 0 in files
        self.material_count = u8(data, 3)
        self.materials_off = u32(data, 4)
        self.model_count = u8(data, 8)
        self.pad_9 = bytes(data[9:12])
        self.model_hdrs_off = u32(data, 12)
        self.model_order_off = u32(data, 16)
        if self.magic != 0x30:
            raise ValueError(f"bad LM magic 0x{self.magic:02X} (want '0')")
        if self.version != 6:
            raise ValueError(f"bad LM version {self.version} (want 6)")
        if any(self.pad_9):
            raise ValueError("s_LmHeader modelCount padding bytes nonzero")
        self.materials = [IlmMaterial(data, self.materials_off + 24 * t)
                          for t in range(self.material_count)]
        self.models = [IlmModel(data, self.model_hdrs_off + 16 * i, 0)
                       for i in range(self.model_count)]
        self.model_order = [u8(data, self.model_order_off + i)
                            for i in range(self.model_count)]
        self.header_raw = bytes(data[0:20])


# ---------------------------------------------------------------------------
# ANM parse — skeleton source ONLY (the header + bind poses; the keyframe
# array is read at keyframe 0 for the animated root translation slot).
# s_AnmHeader / s_AnmBindPose verbatim (include/bodyprog/formats/anm.h:5-28).
# ---------------------------------------------------------------------------
class AnmFile:
    def __init__(self, data):
        self.data = data
        (self.data_offset, self.rotation_bone_count, self.translation_bone_count,
         self.keyframe_data_size, self.bone_count, self.__pad, self.active_bone_flags,
         self.file_size, self.keyframe_count, self.scale_log2,
         self.root_y_offset) = struct.unpack_from("<HBBHBBIIHBB", data, 0)
        self.bind_poses = []
        for i in range(self.bone_count):
            p, r, t = struct.unpack_from("<bbb", data, 0x14 + 6 * i)
            ti = struct.unpack_from("<3b", data, 0x14 + 6 * i + 3)
            self.bind_poses.append({"parent": p, "rotationDataIdx": r,
                                    "translationDataIdx": t, "translationInitial": list(ti)})
        k0 = self.data_offset
        self.kf0_translation = list(struct.unpack_from(
            f"<{self.translation_bone_count * 3}b", data, k0)) \
            if self.translation_bone_count else []
        # header self-checks (anm.h:19 + the W80-validated fileSize law)
        want = self.rotation_bone_count * 9 + self.translation_bone_count * 3
        if self.keyframe_data_size != want:
            raise ValueError(f"keyframeDataSize {self.keyframe_data_size} != {want}")
        if self.file_size != self.data_offset + self.keyframe_data_size * self.keyframe_count:
            raise ValueError("fileSize != dataOffset + keyframeDataSize*keyframeCount")

    def bind_local_translation(self, bone_idx):
        """The bind translation of one bone, in RAW engine Q8 units
        (anim.c:124-146 verbatim):
          translationDataIdx >= 0 -> keyframe-0 slot data << scaleLog2
            (idx 0 additionally: t[1] -= rootYOffset, anim.c:142-145)
          translationDataIdx < 0  -> translationInitial << scaleLog2"""
        bp = self.bind_poses[bone_idx]
        if bp["translationDataIdx"] >= 0:
            k = bp["translationDataIdx"] * 3
            tv = [self.kf0_translation[k + i] << self.scale_log2 for i in range(3)]
            if bp["translationDataIdx"] == 0:
                tv[1] -= self.root_y_offset
            return tv
        return [bp["translationInitial"][i] << self.scale_log2 for i in range(3)]


# ---------------------------------------------------------------------------
# The chara VRAM placement (draw.c:975-1025 Chara_FsImageCalc, verbatim)
# ---------------------------------------------------------------------------
def chara_fs_image(model_idx):
    """(tPage, u, v, clutX, clutY) for a map chara-model slot.  draw.c:975-
    1025: slots 0/1 -> tPage 28, v = modelIdx<<7; slots 2/3 -> tPage 29,
    v = (modelIdx-2)<<7; clut (704 + modelIdx*16, 464)."""
    if model_idx in (0, 1):
        return 28, 0, model_idx << 7, 704 + model_idx * 16, 464
    if model_idx in (2, 3):
        return 29, 0, (model_idx - 2) << 7, 704 + model_idx * 16, 464
    raise ValueError(f"modelIdx {model_idx} out of range (0..3)")


# ---------------------------------------------------------------------------
# The draw simulation: resolve every primitive corner's WRITER (the shared
# GTE scratch model — func_8005A900 for vertices, func_8005AA08 for the
# normal/color scratch, both read back by func_8005AC50 by absolute slot).
# ---------------------------------------------------------------------------
def simulate_draw(ilm):
    """Yield (order_pos, model_idx, mesh_i, mesh, prim, writers, nwriters)
    per primitive, in the engine's draw order (modelOrder via func_80045258).

    writers[k] = (writer_model_idx, writer_mesh_idx, writer_local_vert_idx)
    for the VERTEX scratch slot prim.faces[k] resolves to (with the POLY_GT3
    0xFF marker's corner 3 resolving to slot f2 — v3:=f2, the ipd2gltf
    degenerate-pair emission contract), as of this draw.

    nwriters[k] = (writer_model_idx, writer_mesh_idx, writer_local_normal_idx)
    for the NORMAL/COLOR scratch slot prim.field_10[k] resolves to.
    func_8005AA08 (bodyprog_80056D8C.c:1825-1894) writes the gte_nct color
    of normal j of the drawn mesh to field_21C[normalOffset + j] (the
    strgb3_vec triple-store at points=&field_21C[arg1], points++ per 3 —
    s_GteScratchData2, bodyprog_80056D8C.h:54); func_8005AC50:1964-1969
    reads field_21C[prim->field_10[k]].  unkPtr_14/unkCount_3 (the PLM
    A/B-group slot table, ALL 89 fetched chara meshes carry unkCount_3==0)
    is NOT involved in this path.

    Both scratches persist across models within the draw — func_8005A900 /
    func_8005AA08 only ever write [vertexOffset..+vertexCount) /
    [normalOffset..+normalCount) of the mesh being drawn; func_8005AC50 reads
    ANY slot by absolute index.  The writes and the prim emissions interleave
    PER MESH (func_8005A21C:1618-1631: verts, then normals if a light mode is
    active, then prims), so a slot holds the LAST mesh drawn covering it."""
    vert_writer = {}
    nrm_writer = {}
    for order_pos, model_idx in enumerate(ilm.model_order):
        model = ilm.models[model_idx]
        vo, no = model.vertex_offset, model.normal_offset
        for mesh_i, mesh in enumerate(model.meshes):
            for k in range(mesh.vertex_count):
                vert_writer[vo + k] = (model_idx, mesh_i, k)
            for j in range(mesh.normal_count):
                nrm_writer[no + j] = (model_idx, mesh_i, j)
            for prim in mesh.prim_list:
                writers = []
                for k in range(4):
                    slot = prim.faces[k]
                    if slot == 0xFF:
                        if k == 3:
                            slot = prim.faces[2]   # v3 := f2 (the GT3 marker)
                        else:
                            writers.append(None)
                            continue
                    writers.append(vert_writer.get(slot))
                nwriters = []
                for k in range(4):
                    nslot = prim.normal_slots[k]
                    if nslot == 0xFF:
                        nwriters.append(None)
                        continue
                    nwriters.append(nrm_writer.get(nslot))
                yield (order_pos, model_idx, mesh_i, mesh, prim,
                       writers, nwriters)


# ---------------------------------------------------------------------------
# The bind pose (identity-rotation skeleton assembly, Anim_BonesInit)
# ---------------------------------------------------------------------------
def bind_world_translations(anm):
    """World offset (raw Q8, engine axes y-down) of every bone at the
    identity-rotation bind: the parent-chain sum of the bind local
    translations (the GsCOORDINATE2 super-chain, anim.c:46; all local
    rotations identity at bind so no rotation composition is involved).
    Bone 0 is the game-driven actor root and stays IDENTITY — Anim_BonesInit
    (anim.c:36, GsInitCoordinate2(NULL, boneCoords)) zeroes it and
    Anim_BonesUpdate (anim.c:105-106 'Skip root bone (index 0)') NEVER writes
    it: the slot-0 root-motion channel is applied to the ROOT CHILDREN
    (bones with translationDataIdx==0 — Torso/Hips for AR/HERO/SRL, Head+/
    Chest for COC), not to bone 0 itself."""
    out = [None] * anm.bone_count
    for i in range(anm.bone_count):
        if i == 0:
            out[i] = np.zeros(3, dtype=np.float64)   # bone 0: identity
            continue
        t = np.array(anm.bind_local_translation(i), dtype=np.float64)
        p = anm.bind_poses[i]["parent"]
        if p < 0:
            out[i] = t
        else:
            out[i] = out[p] + t
    return out


def engine_to_gltf(v):
    """Engine Q8 y-down -> glTF meters (the project-wide (x,-y,-z)*SCALE)."""
    return np.array([v[0], -v[1], -v[2]], dtype=np.float64) * SCALE


# ---------------------------------------------------------------------------
# The emitter
# ---------------------------------------------------------------------------
def emit_chara(ilm_path, tim_path, anm_path, out_path, chara_name,
               model_idx=0):
    if chara_name not in CHARA_FILE_INFOS:
        raise ValueError(f"unknown chara {chara_name!r} "
                         f"(fetched set: {sorted(CHARA_FILE_INFOS)})")
    ilm = IlmFile(open(ilm_path, "rb").read())
    anm = AnmFile(open(anm_path, "rb").read())
    tim = TimFile(os.path.basename(tim_path), open(tim_path, "rb").read())
    report = {"chara": chara_name, "ilm": os.path.basename(ilm_path),
              "tim": os.path.basename(tim_path), "anm": os.path.basename(anm_path)}

    # ---- the material binding (draw.c:1238 Lm_MaterialFileIdxApply with
    # CHARA_FILE_INFOS[charaId].textureFileIdx -> Fs_GetFileName stem, e.g.
    # "AR" from AR.TIM; materials.c:110-128 COMPARE_FILENAMES 8-char match)
    stem = os.path.basename(tim_path).rsplit(".", 1)[0]
    mat = next((m for m in ilm.materials if m.name[:8] == stem[:8]), None)
    if mat is None and len(ilm.materials) == 1:
        mat = ilm.materials[0]
        report["materialFallback"] = (
            f"ILM material name {mat.name!r} != TIM stem {stem!r} — the "
            f"engine's Lm_MaterialFsImageApply name match would FAIL "
            f"(prims untextured); bound by single-material fallback")
    if mat is None:
        raise ValueError(f"no material matches TIM stem {stem!r}")

    # ---- the VRAM placement (Chara_FsImageCalc + Material_FsImageApply)
    t_page, img_u, img_v, clut_x, clut_y = chara_fs_image(model_idx)
    page_x = img_u + ((t_page & 0xF) << 6)          # fs_queue.c:657
    page_y = img_v + ((t_page << 4) & 0x100)        # fs_queue.c:660
    coeff = {0: 4, 1: 2, 2: 1}[tim.bpp]             # Material_FsImageApply:135-148
    live_field_14 = (img_u * coeff, img_v)          # materials.c:150-151
    live_field_14_u16 = (live_field_14[1] << 8) | live_field_14[0]
    live_field_10 = (clut_y << 6) | ((clut_x >> 4) & 0x3F)  # materials.c:158-159
    tex_w, tex_h = tim.width, tim.height

    def remap_uv(uv_u16):
        """Model_MaterialFlagsApply:299-306, VERBATIM — the rebase is a single
        u16 add on the packed (u | v<<8) pair, NOT per-component u8 math
        (a low-byte under/overflow carries into v in the engine's form;
        identical for this corpus where field_16==0 and live u==0, but kept
        exact): *(u16*)&prim->uK = field_14 + (uv - field_16)."""
        return (live_field_14_u16 + (uv_u16 - mat.field_16)) & 0xFFFF

    def cba_block(bits0):
        """The BLOCK-RELATIVE clut id: bits0' = field_10 + (bits0 - field_12)
        (materials.c:297) — the field_10 delta is the block origin
        (clutX, clutY), so the in-block id is bits0 - field_12."""
        return (bits0 - mat.field_12) & 0xFFFF

    # ---- the bind skeleton + sanity
    bind_w = bind_world_translations(anm)
    for m in ilm.models:
        if m.bone is None:
            raise ValueError(f"model {m.name!r} name[0:2] not digits "
                             f"(bone.c:189-199 expects ASCII digits)")
        if m.bone >= anm.bone_count:
            raise ValueError(f"model {m.name!r} bone {m.bone} >= ANM "
                             f"boneCount {anm.bone_count}")

    # ---- corner resolution (the scratch writer mechanism)
    resolved = []      # per pack: (order_pos, model_idx, mesh_i, mesh, prim,
                      #              writers, nwriters)
    unresolved = 0
    packs = 0
    for (order_pos, model_idx, mesh_i, mesh, prim, writers,
         nwriters) in simulate_draw(ilm):
        packs += 1
        for w in writers:
            if w is None:
                unresolved += 1
        resolved.append((order_pos, model_idx, mesh_i, mesh, prim, writers,
                         nwriters))
    report["packs"] = packs
    report["unresolvedCorners"] = unresolved   # includes the 0xFF markers;
    # the real check is below (a non-0xFF face with no writer)

    # ---- texture variants (palette row per pack, the ipd2gltf convention)
    from PIL import Image
    variants = {}
    def texture_for(prim):
        cb = cba_block(prim.bits0)
        key = ((cb & 0x7FC0) >> 6, (cb & 0x3F) << 4, prim.is_transparent)
        if key not in variants:
            pal, _row = tim.palette(cb)
            variants[key] = tim.decode(pal, prim.is_transparent)
        return key
    # ---- build the skinned primitives, grouped by texture variant
    prim_groups = {}
    fallback_normals = 0
    used_corners = 0
    for (order_pos, model_idx, mesh_i, mesh, prim, writers,
         nwriters) in resolved:
        if prim.material_idx >= len(ilm.materials):
            raise ValueError(f"prim materialIdx {prim.material_idx} invalid")
        mat_i = prim.material_idx if prim.material_idx != 0x7F else 0
        # NO_VALUE (0x7F) = materialless -> engine sets bits1.field_6=32
        # (Model_MaterialFlagsApply:283-286); our corpus is single-material.
        varkey = texture_for(prim)
        uvs = []
        for (uu, vv) in ((prim.u0, prim.v0), (prim.u1, prim.v1),
                         (prim.u2, prim.v2), (prim.u3, prim.v3)):
            pu, pv = remap_uv(uu | (vv << 8)) & 0xFF, remap_uv(uu | (vv << 8)) >> 8
            uvs.append(((pu - img_u * coeff) / tex_w,
                        (pv - img_v) / tex_h))
        gk = (mat_i, varkey)
        grp = prim_groups.setdefault(gk, {"pos": [], "nrm": [], "uv": [],
                                          "joint": [], "idx": [], "cache": {}})
        f0, f1, f2, f3 = prim.faces
        # the pack's four corners: (position, joint) — the writer's vertex in
        # the WRITER's bone-local frame, bound to the WRITER's bone.  Corner
        # k's vertex = scratch slot prim.faces[k]; the 0xFF marker (a POLY_GT3
        # on hardware, func_8005AC50:1933) resolves its vertex to slot f2
        # (v3:=f2) for the degenerate pair emission (the ipd2gltf EMISSION
        # CONTRACT: the zero-area second triangle keeps the pack a
        # reconstructable quad).
        corners = []
        ok = True
        for k in range(4):
            w = writers[k]           # the resolved writer (0xFF -> v3:=f2)
            if w is None:
                ok = False
                corners.append(None)
                continue
            w_model, w_mesh, w_local = w
            wm = ilm.models[w_model]
            if w_local >= len(wm.meshes[w_mesh].verts):
                ok = False
                break
            v_raw = np.array(wm.meshes[w_mesh].verts[w_local],
                             dtype=np.float64)
            pos = engine_to_gltf(bind_w[wm.bone] + v_raw)
            corners.append((pos, wm.bone))
        if not ok:
            # a real unresolved face (no writer covered its slot — stale
            # VRAM on hardware): refuse rather than guess
            raise ValueError(
                f"model {ilm.models[model_idx].name!r} prim faces "
                f"{prim.faces}: a slot has no writer at draw time "
                f"(order pos {order_pos})")
        # the two GT4 triangles reversed to glTF CCW (the PS1 quad split is
        # (v0,v1,v2)+(v2,v1,v3), swanstation gpu_sw_backend.cpp:36-38 —
        # cyclically (v1,v3,v2), the same triangle); the 0xFF marker case
        # degenerates exactly like the hardware's second GT4 triangle
        for tri_k in (0, 1):
            tri = [(f0, 0, 0), (f2, 2, 2), (f1, 1, 1)] if tri_k == 0 else \
                  [(f2, 2, 2), (f3, 3, 3), (f1, 1, 1)]
            ids = []
            tri_ok = True
            for (slot, ui, ci) in tri:
                c = corners[ci]
                if c is None:
                    tri_ok = False
                    break
                pos, bone = c
                joint = bone      # node index == bone index (see below)
                # the normal: the shared normal/color scratch writer of slot
                # field_10[ci] (func_8005AA08 writes, func_8005AC50:1964-69
                # reads) — the WRITER mesh's engine-local direction, under
                # the WRITER's bone frame, mapped (x,-y,-z) and normalized
                nrm = None
                nw = nwriters[ci]
                if nw is not None:
                    wmn, wmesh, gidx = nw
                    a = ilm.models[wmn].meshes[wmesh].normals_a[gidx]
                    nrm = np.array([a[0], -a[1], -a[2]], dtype=np.float64)
                    nl = np.linalg.norm(nrm)
                    if nl < 1e-9:
                        nrm = None
                    else:
                        nrm /= nl
                if nrm is None:
                    nrm = "FLAT"    # resolved after the tri's positions
                ids.append((pos, uvs[ui], joint, nrm))
            if not tri_ok:
                continue
            # flat-normal fallback (the ipd2gltf documented convention):
            # FLAT is the string sentinel; real normals are np arrays
            is_flat = lambda d: isinstance(d, str) and d == "FLAT"
            if any(is_flat(e[3]) for e in ids):
                p = [e[0] for e in ids]
                fn = np.cross(p[1] - p[0], p[2] - p[0])
                nl = np.linalg.norm(fn)
                if nl < 1e-9:
                    continue
                fn = fn / nl
                ids = [(a, b, c, fn if is_flat(d) else d)
                       for (a, b, c, d) in ids]
                fallback_normals += 1
            for (pos, uv, joint, nrm) in ids:
                ck = (tuple(pos), tuple(nrm), uv, joint)
                if ck in grp["cache"]:
                    grp["idx"].append(grp["cache"][ck])
                else:
                    grp["pos"].append(pos)
                    grp["nrm"].append(nrm)
                    grp["uv"].append(uv)
                    grp["joint"].append(joint)
                    grp["cache"][ck] = len(grp["pos"]) - 1
                    grp["idx"].append(grp["cache"][ck])
                used_corners += 1
    report["fallbackNormals"] = fallback_normals

    # ---- the GLB
    b = GltfBuilder()
    b.json["asset"]["generator"] = ("ilm2gltf v1 (Silent Hill 1 ILM character "
                                    "converter, decomp-verified emission contract)")
    b.json["scenes"][0]["name"] = "chara"
    b.json["skins"] = []

    # joint nodes: node index == bone index (bone 0 = the game-driven actor
    # root, identity at rest — the ANM never writes bone 0, anim.c:110-111)
    bone_models = {}
    for i, model in enumerate(ilm.models):
        bone_models.setdefault(model.bone, []).append(i)
    node_of_bone = {}
    for bi in range(anm.bone_count):
        if chara_name == "Harry" and bi < len(HARRY_BONE_NAMES):
            nm = HARRY_BONE_NAMES[bi]
        else:
            mods = bone_models.get(bi, [])
            nm = (f"BONE{bi:02d}" if not mods
                  else ilm.models[mods[0]].name[2:].rstrip("_"))
        node = {"name": nm,
                "translation": ([0.0, 0.0, 0.0] if bi == 0 else
                                [float(x) for x in engine_to_gltf(
                                    np.array(anm.bind_local_translation(bi),
                                             dtype=np.float64))]),
                "extras": {"sh1xAnmBone": bi}}
        b.json["nodes"].append(node)
        node_of_bone[bi] = len(b.json["nodes"]) - 1
    for bi in range(anm.bone_count):
        p = anm.bind_poses[bi]["parent"]
        if bi > 0 and 0 <= p < anm.bone_count:
            b.json["nodes"][node_of_bone[p]].setdefault("children", []).append(
                node_of_bone[bi])
        else:
            b.json["scenes"][0]["nodes"].append(node_of_bone[bi])

    # primitives + materials
    from ipd2gltf import GltfBuilder as _G   # (already imported; keep style)
    prims = []
    for (gk, grp) in prim_groups.items():
        mat_i, varkey = gk
        pal_row, pal_x, stp = varkey
        img = variants[varkey]
        im = Image.fromarray(img)
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        img_idx = b.add_image(buf.getvalue(),
                              f"{stem}_pal{pal_row}_x{pal_x}_stp{stp}")
        tex_idx = b.add_texture(img_idx, nearest=True)  # the engine samples
                                                         # texel-1:1
        m = ilm.materials[mat_i]
        mat_idx = b.add_material(
            (mat_i, varkey), f"{stem}_{m.name}_pal{pal_row}_x{pal_x}",
            tex_idx=tex_idx, alpha_mode="BLEND",
            extras={"sh1xPalRow": pal_row, "sh1xPalX": pal_x, "sh1xStp": stp,
                    "sh1xMaterialIdx": mat_i,
                    "sh1xBlendMode": CHARA_FILE_INFOS[chara_name]["materialBlendMode"]})
        pos_acc = b.add_positions(grp["pos"])
        nrm_acc = b.add_normals(grp["nrm"])
        uv_acc = b.add_uvs(grp["uv"])
        # W97: glTF 2.0 spec compliance — JOINTS_0/WEIGHTS_0 MUST be VEC4
        # (spec 5.24.3: "JOINTS_0 ... vec4"; the old SCALAR emission forced
        # every spec-compliant consumer (three.js/Blender/glTF validators)
        # onto a garbage attribute path — the "noodle arms" class). Rigid
        # ILM skinning = 1 influence: (j,0,0,0)/(1,0,0,0), UBYTE joints
        # (max joint index 25 << 255 — COC's 26 bones hold the corpus
        # max; the old '17' was Harry's 18-bone maximum only).
        joint_arr = np.zeros((len(grp["pos"]), 4), dtype="<u1")
        joint_arr[:, 0] = np.asarray(grp["joint"], dtype="<u1")
        joint_acc = b._accessor(joint_arr, 5121, "VEC4", joint_arr.shape[0])
        weight_arr = np.zeros((len(grp["pos"]), 4), dtype="<f4")
        weight_arr[:, 0] = 1.0
        weight_acc = b._accessor(weight_arr, 5126, "VEC4", len(grp["pos"]))
        prims.append({
            "attributes": {"POSITION": pos_acc, "NORMAL": nrm_acc,
                           "TEXCOORD_0": uv_acc, "JOINTS_0": joint_acc,
                           "WEIGHTS_0": weight_acc},
            "indices": b.add_indices(grp["idx"]),
            "material": mat_idx, "mode": 4})
    if not prims:
        raise ValueError("no primitives emitted")
    mesh_idx = b.add_mesh(f"{stem}_skinned", prims)

    # inverse bind matrices = inverse(bind world) per joint.  At the bind all
    # local rotations are identity (Anim_BonesInit), so the bind world
    # matrix is a pure translation and the inverse is exact in float.
    # W97: the BYTES are COLUMN-MAJOR per the glTF 2.0 spec (accessor
    # matrices are column-major — spec 5.24.3 "data... in column-major
    # order"; numpy's C-order .tobytes() of a transposed matrix emits
    # m00 m10 m20 m30 | m01 ..., the translation at flat[12..14]). The
    # old row-major bytes put the translation at flat[3,7,11] — a
    # spec-compliant consumer read zeros there and produced the exact
    # "exploded mesh / noodle arms" symptom (the W97-A2 oracle measured
    # maxDev 2.482 m reading the old files per spec).
    ibm = []
    for bi in range(anm.bone_count):
        t = engine_to_gltf(bind_w[bi])
        m = np.eye(4)
        m[:3, 3] = -t
        ibm.append(m)
    # each 4x4 transposed, then C-order .tobytes() == the spec's
    # column-major element order (translation in the 4th column)
    ibm_arr = np.asarray(ibm, dtype="<f4").transpose(0, 2, 1).copy()
    ibm_acc = b._accessor(ibm_arr, 5126, "MAT4", ibm_arr.shape[0])
    joints = [node_of_bone[bi] for bi in range(anm.bone_count)]
    b.json["skins"].append({
        "name": f"{stem}_skin", "joints": joints,
        "inverseBindMatrices": ibm_acc, "skeleton": node_of_bone[0]})
    mesh_node = {"name": f"{stem}_mesh", "mesh": mesh_idx, "skin": 0}
    b.json["nodes"].append(mesh_node)
    # the mesh hangs under the actor root joint (bone 0): a skinning viewer
    # ignores its node transform (the joints drive it); a static viewer
    # renders the assembled bind pose in place.
    b.json["nodes"][node_of_bone[0]].setdefault("children", []).append(
        len(b.json["nodes"]) - 1)

    # ---- SH1X extras (the universal container)
    extras = {
        "SH1X": {
            "format": "ILM-chara",
            "chara": {
                "name": chara_name,
                "charaFileInfo": CHARA_FILE_INFOS[chara_name],
                "modelIdx": model_idx,
                "vram": {"tPage": t_page, "u": img_u, "v": img_v,
                         "pageX": page_x, "pageY": page_y,
                         "clutX": clut_x, "clutY": clut_y},
                "material": {
                    "name": mat.name, "field_C": mat.field_C,
                    "field_E": mat.field_E, "field_F": mat.field_F,
                    "field_10": mat.field_10, "field_12": mat.field_12,
                    "field_14": mat.field_14, "field_16": mat.field_16,
                    "live_field_10": live_field_10,
                    "live_field_14": list(live_field_14)},
                "texture": {"file": os.path.basename(tim_path),
                            "bpp": tim.bpp, "width": tex_w, "height": tex_h,
                            "clutW": tim.clut_w, "clutH": tim.clut_h},
                "ilm": {
                    "file": os.path.basename(ilm_path),
                    "headerRaw": ilm.header_raw.hex(),
                    "modelCount": ilm.model_count,
                    "materialCount": ilm.material_count,
                    "modelOrder": ilm.model_order,
                    "models": [{
                        "arrayIdx": i, "name": m.name, "bone": m.bone,
                        "vertexOffset": m.vertex_offset,
                        "normalOffset": m.normal_offset,
                        "field_B": m.field_B, "flagB0": m.flag_b0,
                        "flagB1": m.flag_b1, "flagB4": m.flag_b4,
                        "flagB6": m.unk_b6, "otBase": m.ot_base,
                        "meshCount": m.mesh_count,
                        "primCount": sum(mm.primitive_count for mm in m.meshes),
                        "vertexCount": sum(mm.vertex_count for mm in m.meshes),
                        "normalCount": sum(mm.normal_count for mm in m.meshes),
                        "slotTableCount": sum(mm.unk_count_3 for mm in m.meshes),
                        "headerRaw": m.raw.hex(),
                        "meshHeadersRaw": [mm.raw.hex() for mm in m.meshes],
                    } for i, m in enumerate(ilm.models)],
                    "materialsRaw": [m.raw.hex() for m in ilm.materials],
                },
                "anm": {
                    "file": os.path.basename(anm_path),
                    "dataOffset": anm.data_offset,
                    "rotationBoneCount": anm.rotation_bone_count,
                    "translationBoneCount": anm.translation_bone_count,
                    "keyframeDataSize": anm.keyframe_data_size,
                    "boneCount": anm.bone_count,
                    "activeBoneFlags": f"0x{anm.active_bone_flags:08X}",
                    "fileSize": anm.file_size,
                    "keyframeCount": anm.keyframe_count,
                    "scaleLog2": anm.scale_log2,
                    "rootYOffset": anm.root_y_offset,
                    "bindPoses": anm.bind_poses,
                    "kf0Translation": anm.kf0_translation,
                    "bindWorldTranslationQ8": [[float(x) for x in t]
                                               for t in bind_w],
                },
                "skin": {
                    "contract": ("JOINTS_0 = the bone of the LM model that "
                                 "wrote the corner's scratch slot at draw "
                                 "time (func_8005A900 + func_8005AC50, the "
                                 "modelOrder draw order); vertices are the "
                                 "assembled identity-rotation bind pose; "
                                 "inverseBindMatrices = inverse(bind world); "
                                 "WEIGHTS_0 = 1.0 (one bone per corner, the "
                                 "ILM rigid-piece skinning)"),
                    "boneToNode": {str(bi): node_of_bone[bi]
                                   for bi in range(anm.bone_count)},
                    "boneToModels": {str(bi): bone_models.get(bi, [])
                                     for bi in range(anm.bone_count)},
                },
                "emission": {
                    "packs": packs,
                    "fallbackNormals": fallback_normals,
                    "axisMap": "(x,-y,-z)*SCALE (engine y-down Q8 -> glTF m)",
                    "winding": ("PS1 GT4 (v0,v1,v2)+(v1,v3,v2) reversed to "
                                "glTF CCW (f0,f2,f1)+(f2,v3,f1); f3==0xFF "
                                "marks a triangle; the quad pair pattern "
                                "idx[k+3]==idx[k+1] && idx[k+5]==idx[k+2] "
                                "stays reconstructable"),
                },
            },
        }
    }
    if chara_name == "Harry":
        extras["SH1X"]["chara"]["meshSwap"] = HARRY_MESH_SWAP
    b.json["scenes"][0]["extras"] = extras["SH1X"]
    total = b.write_glb(out_path)

    n_pos = sum(len(g["pos"]) for g in prim_groups.values())
    n_idx = sum(len(g["idx"]) for g in prim_groups.values())
    report.update({"out": out_path, "bytes": total,
                   "models": ilm.model_count, "bones": anm.bone_count,
                   "primitives": len(prims), "vertices": n_pos,
                   "indices": n_idx, "variants": sorted(variants.keys())})
    return report


def _find(root, name):
    name_up = name.upper()
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            if f.upper() == name_up:
                return os.path.join(dirpath, f)
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ilm", help="input .ILM model file")
    ap.add_argument("--tim", help="input .TIM texture file")
    ap.add_argument("--anm", help="input .ANM animation file (skeleton source)")
    ap.add_argument("--out", help="output .glb path")
    ap.add_argument("--chara", help="decomp Chara enum name (Harry, Alessa, "
                                    "Cheryl, Creeper)")
    ap.add_argument("--model-idx", type=int, default=0,
                    help="chara model VRAM slot 0..3 (Chara_FsImageCalc)")
    ap.add_argument("--all-chara", metavar="INPUT_DIR",
                    help="emit every fetched ILM+TIM+ANM trio under INPUT_DIR")
    ap.add_argument("--outdir", default="glbs_chara")
    ap.add_argument("--json-out", help="write the emission report JSON here")
    args = ap.parse_args()

    made = []
    if args.all_chara:
        root = args.all_chara
        for name, info in sorted(CHARA_FILE_INFOS.items()):
            ilm_p = _find(root, info["modelFile"])
            tim_p = _find(root, info["textureFile"])
            anm_p = _find(root, info["animFile"])
            if not (ilm_p and tim_p and anm_p):
                print(f"SKIP {name}: missing files (ilm={ilm_p} tim={tim_p} "
                      f"anm={anm_p})")
                continue
            out = os.path.join(args.outdir,
                               os.path.basename(ilm_p)[:-4] + ".glb")
            r = emit_chara(ilm_p, tim_p, anm_p, out, name, args.model_idx)
            made.append(r)
            print(f"{name:8s} {os.path.basename(out)}: {r['models']} models "
                  f"{r['bones']} bones {r['packs']} packs {r['vertices']} "
                  f"verts {r['indices']} idx variants={r['variants']}")
    else:
        if not (args.ilm and args.tim and args.anm and args.out and args.chara):
            ap.error("--ilm --tim --anm --out --chara required (or --all-chara)")
        made.append(emit_chara(args.ilm, args.tim, args.anm, args.out,
                              args.chara, args.model_idx))
    if args.json_out:
        with open(args.json_out, "w") as f:
            json.dump(made, f, indent=1)
    print(json.dumps(made, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
