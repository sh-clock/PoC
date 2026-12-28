#!/usr/bin/env python3
"""gen_incubus_sfx.py — W207: the Incubus (BOS) anim-SFX tables.

THE LAW (silent-hill-decomp @ ae9ba34f3, every claim cited; the values are
BIN-ONLY — the decomp carries only the externs):

  * THE DISPATCH — src/maps/common/characters/incubus.c:945-967
    (func_800DEE90), run from Incubus_Update EVERY tick, BOTH arms
    (:1048 the g_DeltaTime != 0 chain, :1056 the frozen-frame keep-alive):

        prevSfxIdx = func_800DDBA4(FP_FROM(anim.time, Q12_SHIFT));  :954
        if (status != ANIM_STATUS(IncubusAnim_Still, false))        :955
            playbackFunc(&model, anmHdr, boneCoords, &playbackFunc);:957
        sfxIdx = func_800DDBA4(FP_FROM(anim.time, Q12_SHIFT));      :960
        if (sfxIdx != 13 && sfxIdx != prevSfxIdx)                   :961
            func_800DDB68(incubus, sfxIdx);                         :963

    func_800DDBA4(idx) = `return D_800EC8FC[idx];` (incubus.c:134-137);
    FP_FROM(x, Q12_SHIFT) = x >> 12 (fixed_point.h:39-40) — the table is
    indexed by the INTEGER keyframe of the anim's own Q19.12 time, read
    BEFORE and AFTER the playback: the sound fires exactly at the tick
    whose advance crosses into a new non-13 run (a 13 -> X or X -> Y
    boundary; an X -> 13 crossing fires NOTHING — 13 is the sentinel,
    and it is exactly the STATUS table's length: an out-of-range index).

  * THE FIRE — func_800DDB68 (incubus.c:129-132), VERBATIM:

        Sfx_WithFlagsPlay(D_800EC8C8[soundIdx].id, &incubus->position,
                          D_800EC8C8[soundIdx].volume_2.val16,
                          SfxFlag_None);

    The volume rides the STATUS table's own volume_2.val16 (NOT the
    Npc_SfxPlay per-overlay switch of chara_util.c:474-550 — a different
    law; s_SfxVolume = { u16 id; union { u8 val8; u16 val16; } volume_2; }
    include/maps/common/shared.h:38-46, 4 bytes/row).

  * THE TABLES (incubus.h:42-44 — extern-only):
        extern s_SfxVolume D_800EC8C8[13];
        extern u8 D_800EC8FC[340];  // Related to Incubus keyframes.
    THE SIZES (the symbol gap law, re-derived from the decomp's own maps):
        13  = (0x800EC8FC - 0x800EC8C8) / 4  = 0x34/4  (the s_SfxVolume
              row is 4 bytes — shared.h:38-46; the USA sym map's
              INCUBUS_ANIM_INFOS = 0x800EC808 and the next named symbol
              MONSTER_INCUBATOR_ANIM_INFOS = 0x800ECE50 bracket the pair);
        340 = 0x800ECA50 - 0x800EC8FC = 0x154   (D_800ECA50 is the NEXT
              symbol — configs/JAP0/maps/sym.map7_s03.txt:504-507 lists
              the triplet D_800EC8C8/D_800EC8FC/D_800ECA50 consecutively).
    The keyframe domain: 340 = every integer keyframe the BOS anims walk
    (INCUBUS_ANIM_INFOS' own rows bound it — max endKeyframeIdx 338, the
    loop wrap at nextStart 339; the port's decoded table
    src/sh1_anm_npc_infos.h:199-212 carries the same rows).

  * THE VALUES — VIN/MAP7_S03.BIN at (VA - 0x800C9578), the W120-proven
    overlay-base law (the same extraction as tools/gen_chara_voice_
    table.py:339+/_verify_ending_playlists and sh1_lightning.c's
    D_800EC770):  D_800EC8C8 @ file 0x23350 (13 x 4 bytes),
    D_800EC8FC @ file 0x23384 (340 bytes).

  * THE REACHABILITY — the finale master's case 8 stages the boss
    (func_800E9260(Chara_Incubus, 1) map7_s03_3.c:5409,
    func_800E9444(Chara_Incubus, &NPC_CHARA(2)) :5415) and the DMS "BOS"
    track drives its TRS per tick (g_Cutscene_UpdateBos, :5223-5226) —
    the LAST3/LAST4 walks (the Kaufmann-vial finale).

Usage: python3 tools/gen_incubus_sfx.py [DECOMP_ROOT]
       (default $SH1_DECOMP or /home/z/my-project/repos/silent-hill-decomp;
        the BIN: $SH1_VIN_DIR (dir or file), $SH1_RIP/VIN/MAP7_S03.BIN,
        or /home/z/my-project/sh1_assets/VIN/MAP7_S03.BIN)
Exit 0 = emitted src/sh1_incubus_sfx.h + tools/incubus_sfx.json with every
law re-verified against the live decomp + BIN; 1 = any mismatch (fail-loud,
never a stale emission).
"""
import hashlib
import json
import os
import re
import struct
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

VA_STATUS = 0x800EC8C8     # D_800EC8C8[13]  (the symbol name IS the USA VA)
VA_KEYFRM = 0x800EC8FC     # D_800EC8FC[340]
OVL_BASE = 0x800C9578      # the W120 overlay load base (g_OvlDynamic)
N_STATUS = 13              # (VA_KEYFRM - VA_STATUS) / sizeof(s_SfxVolume)
N_KEYFRM = 340             # 0x800ECA50 - VA_KEYFRM (the next symbol)
SFX_NONE = 13              # the sentinel == the status table length

EXPECT_STATUS_IDS = [1676, 1677, 1678, 1678, 1678, 1680, 1681, 1682, 1683,
                     1684, 1685, 1686, 1687]
EXPECT_STATUS_VOL = [255] * 13


def decomp_root(argv):
    if argv:
        return argv[0]
    return os.environ.get(
        "SH1_DECOMP", "/home/z/my-project/repos/silent-hill-decomp")


def bin_candidates():
    out = []
    for env in ("SH1_VIN_DIR", "SH1_RIP"):
        v = os.environ.get(env) or ""
        if v:
            out.append(v if v.endswith("MAP7_S03.BIN")
                       else os.path.join(v, "VIN", "MAP7_S03.BIN"))
    out.append("/home/z/my-project/sh1_assets/VIN/MAP7_S03.BIN")
    return out


def find_bin():
    for c in bin_candidates():
        if os.path.isfile(c):
            return c
    return None


# ---- the decomp-side law (fail-loud on drift) ---------------------------
def check_decomp(dec):
    """Re-derive the sizes + the dispatch law from the live decomp.
    Returns a dict of cites (fail-loud via SystemExit on any drift)."""
    hdr = os.path.join(dec, "include", "maps", "common", "characters",
                       "incubus.h")
    src = os.path.join(dec, "src", "maps", "common", "characters",
                       "incubus.c")
    shared = os.path.join(dec, "include", "maps", "common", "shared.h")
    jap0 = os.path.join(dec, "configs", "JAP0", "maps", "sym.map7_s03.txt")
    usa = os.path.join(dec, "configs", "USA", "maps", "sym.map7_s03.txt")
    inc = open(hdr, encoding="utf-8", errors="replace").read()
    body = open(src, encoding="utf-8", errors="replace").read()
    sh = open(shared, encoding="utf-8", errors="replace").read()
    ok = True

    # (1) the extern sizes (incubus.h:42-44)
    m = re.search(r"extern s_SfxVolume D_800EC8C8\[(\d+)\];", inc)
    m2 = re.search(r"extern u8 D_800EC8FC\[(\d+)\];", inc)
    if not m or not m2 or int(m.group(1)) != 13 or int(m2.group(1)) != 340:
        print("gen_incubus_sfx: DRIFT — incubus.h's extern sizes are not "
              "[13]/[340]", file=sys.stderr)
        ok = False

    # (2) the s_SfxVolume row = 4 bytes (shared.h:38-46): u16 id + the
    #     u16-wide union -> 13 rows = 0x34 = the VA gap
    if "typedef struct _SfxVolume" not in sh:
        print("gen_incubus_sfx: DRIFT — s_SfxVolume moved from shared.h",
              file=sys.stderr)
        ok = False

    # (3) the symbol gap law (the JAP0 map's consecutive triplet)
    j0 = open(jap0, encoding="utf-8", errors="replace").read()
    tri = dict(re.findall(r"^(D_800EC8C8|D_800EC8FC|D_800ECA50)"
                          r"\s*=\s*(0x[0-9A-Fa-f]+);", j0, re.M))
    if len(tri) != 3:
        print("gen_incubus_sfx: DRIFT — the JAP0 sym map no longer carries "
              "the D_800EC8C8/D_800EC8FC/D_800ECA50 triplet", file=sys.stderr)
        ok = False
    else:
        gap1 = VA_KEYFRM - VA_STATUS
        gap2 = 0x800ECA50 - VA_KEYFRM
        # the JAP0 VAs differ from the USA names, but the GAPS are the law
        jg1 = int(tri["D_800EC8FC"], 16) - int(tri["D_800EC8C8"], 16)
        jg2 = int(tri["D_800ECA50"], 16) - int(tri["D_800EC8FC"], 16)
        if jg1 != gap1 or gap1 != N_STATUS * 4 or jg2 != gap2 \
                or gap2 != N_KEYFRM:
            print("gen_incubus_sfx: DRIFT — the symbol gap law: "
                  "JAP0 gaps (%d, %d) vs the USA gaps (%d, %d)"
                  % (jg1, jg2, gap1, gap2), file=sys.stderr)
            ok = False

    # (4) the USA map brackets the pair (INCUBUS_ANIM_INFOS .. the next
    #     named symbol) — the tables sit inside the gap
    us = open(usa, encoding="utf-8", errors="replace").read()
    mu = re.search(r"INCUBUS_ANIM_INFOS\s*=\s*(0x[0-9A-Fa-f]+)", us)
    mm = re.search(r"MONSTER_INCUBATOR_ANIM_INFOS\s*=\s*(0x[0-9A-Fa-f]+)",
                   us)
    if not mu or not mm:
        print("gen_incubus_sfx: DRIFT — the USA sym map lost the "
              "INCUBUS_ANIM_INFOS bracket", file=sys.stderr)
        ok = False
    elif not (int(mu.group(1), 16) <= VA_STATUS
              and 0x800ECA50 + N_KEYFRM <= int(mm.group(1), 16)):
        print("gen_incubus_sfx: DRIFT — the tables no longer sit inside "
              "the USA INCUBUS_ANIM_INFOS..MONSTER_INCUBATOR_ANIM_INFOS gap",
              file=sys.stderr)
        ok = False

    # (5) the dispatch law verbatim (incubus.c:945-967 + :129-137)
    for needle, cite in [
        ("void func_800DEE90(s_SubCharacter* incubus, s_AnmHeader* anmHdr, "
         "GsCOORDINATE2* boneCoords)", "incubus.c:945"),
        ("prevSfxIdx = func_800DDBA4(FP_FROM(incubus->model.anim.time, "
         "Q12_SHIFT));", "incubus.c:954"),
        ("if (incubus->model.anim.status != "
         "ANIM_STATUS(IncubusAnim_Still, false))", "incubus.c:955"),
        ("sfxIdx = func_800DDBA4(FP_FROM(incubus->model.anim.time, "
         "Q12_SHIFT));", "incubus.c:960"),
        ("if (sfxIdx != 13 && sfxIdx != prevSfxIdx)", "incubus.c:961"),
        ("func_800DDB68(incubus, sfxIdx);", "incubus.c:963"),
        ("return D_800EC8FC[idx];", "incubus.c:136"),
        ("Sfx_WithFlagsPlay(D_800EC8C8[soundIdx].id, &incubus->position, "
         "D_800EC8C8[soundIdx].volume_2.val16, SfxFlag_None);",
         "incubus.c:131"),
    ]:
        if needle not in body:
            print("gen_incubus_sfx: DRIFT — the dispatch law line %r (%s) "
                  "moved" % (needle[:48], cite), file=sys.stderr)
            ok = False
    # (5b) the CALLERS — func_800DEE90 runs from Incubus_Update's BOTH
    #      arms (:1048 the dt!=0 chain, :1056 the frozen-frame keep-alive)
    upd = re.search(r"void Incubus_Update\(.*?\n\{.*?\n\}",
                    body, re.S)
    if not upd or upd.group(0).count(
            "func_800DEE90(incubus, anmHdr, boneCoords);") != 2:
        print("gen_incubus_sfx: DRIFT — Incubus_Update no longer calls "
              "func_800DEE90 from BOTH arms (:1048/:1056)",
              file=sys.stderr)
        ok = False
    # (5c) the staging (the reachability law — map7_s03_3.c)
    m73 = os.path.join(dec, "src", "maps", "map7_s03", "map7_s03_3.c")
    b73 = open(m73, encoding="utf-8", errors="replace").read()
    for needle, cite in [
        ("func_800E9260(Chara_Incubus, 1);", "map7_s03_3.c:5409"),
        ("func_800E9444(Chara_Incubus, &NPC_CHARA(2));",
         "map7_s03_3.c:5415"),
    ]:
        if needle not in b73:
            print("gen_incubus_sfx: DRIFT — the staging line %r (%s) moved"
                  % (needle, cite), file=sys.stderr)
            ok = False
    if not ok:
        raise SystemExit("gen_incubus_sfx: the live decomp no longer "
                         "matches the cited law — re-audit before "
                         "regenerating")
    return dict(
        header="include/maps/common/characters/incubus.h:42-44",
        sfxVolume="include/maps/common/shared.h:38-46",
        dispatch="src/maps/common/characters/incubus.c:945-967",
        fire="src/maps/common/characters/incubus.c:129-132",
        kfIndex="src/maps/common/characters/incubus.c:134-137",
        callers="src/maps/common/characters/incubus.c:1036-1061 "
                "(Incubus_Update; :1048 the dt!=0 chain, :1056 the "
                "frozen-frame keep-alive)",
        staging="src/maps/map7_s03/map7_s03_3.c:5409/:5415 "
                "(func_800E3390 case 8; the DMS BOS track :5223-5226)",
        gapLaw="configs/JAP0/maps/sym.map7_s03.txt:504-507 (the "
               "D_800EC8C8/D_800EC8FC/D_800ECA50 triplet; the gaps "
               "0x34=13*4 and 0x154=340)",
    )


# ---- the BIN extraction (the W120 law) ----------------------------------
def extract(binPath):
    blob = open(binPath, "rb").read()
    offS = VA_STATUS - OVL_BASE
    offK = VA_KEYFRM - OVL_BASE
    if offK + N_KEYFRM > len(blob):
        raise SystemExit("gen_incubus_sfx: %s is too short for the "
                         "extraction (0x%X bytes; need 0x%X)"
                         % (binPath, len(blob), offK + N_KEYFRM))
    raw = struct.unpack_from("<%dH" % (N_STATUS * 2), blob, offS)
    status = [{"idx": i, "id": raw[2 * i], "volQ8": raw[2 * i + 1] & 0xFFFF}
              for i in range(N_STATUS)]
    kf = list(struct.unpack_from("<%dB" % N_KEYFRM, blob, offK))
    return status, kf, blob[offS:offS + N_STATUS * 4], \
        blob[offK:offK + N_KEYFRM], len(blob)


def check_values(status, kf):
    ok = True
    ids = [r["id"] for r in status]
    if ids != EXPECT_STATUS_IDS:
        print("gen_incubus_sfx: DRIFT — the status ids %s != the audited "
              "%s" % (ids, EXPECT_STATUS_IDS), file=sys.stderr)
        ok = False
    vols = [r["volQ8"] for r in status]
    if vols != EXPECT_STATUS_VOL:
        print("gen_incubus_sfx: DRIFT — the status volumes %s != the "
              "audited %s" % (vols, EXPECT_STATUS_VOL), file=sys.stderr)
        ok = False
    if min(kf) < 0 or max(kf) > SFX_NONE:
        print("gen_incubus_sfx: DRIFT — the keyframe table domain [%d,%d] "
              "exceeds the status bound %d" % (min(kf), max(kf), SFX_NONE),
              file=sys.stderr)
        ok = False
    if not ok:
        raise SystemExit("gen_incubus_sfx: the BIN extraction disagrees "
                         "with the audited values — re-audit before "
                         "regenerating")


def kf_runs(kf):
    runs, cur, start = [], kf[0], 0
    for i in range(1, N_KEYFRM):
        if kf[i] != cur:
            runs.append({"fromKf": start, "toKf": i - 1, "sfxIdx": cur})
            cur, start = kf[i], i
    runs.append({"fromKf": start, "toKf": N_KEYFRM - 1, "sfxIdx": cur})
    return runs


def emit_header(status, kf, binPath):
    out = []
    out.append("/* sh1_incubus_sfx.h — GENERATED by tools/gen_incubus_sfx.py")
    out.append(" * (the Incubus anim-SFX tables; NEVER hand-edit —")
    out.append(" * regenerate).")
    out.append(" *")
    out.append(" * THE LAW — the dispatch func_800DEE90 (src/maps/common/")
    out.append(" * characters/incubus.c:945-967), run from Incubus_Update")
    out.append(" * EVERY tick, BOTH arms (:1048 the g_DeltaTime != 0 chain,")
    out.append(" * :1056 the frozen-frame keep-alive):")
    out.append(" *")
    out.append(" *   prevSfxIdx = D_800EC8FC[anim.time >> 12];   // :954")
    out.append(" *   if (status != ANIM_STATUS(IncubusAnim_Still, false))")
    out.append(" *       playbackFunc(...);                      // :955-957")
    out.append(" *   sfxIdx = D_800EC8FC[anim.time >> 12];       // :960")
    out.append(" *   if (sfxIdx != 13 && sfxIdx != prevSfxIdx)   // :961")
    out.append(" *       Sfx_WithFlagsPlay(D_800EC8C8[sfxIdx].id,")
    out.append(" *                         &incubus->position,")
    out.append(" *                         D_800EC8C8[sfxIdx].volume_2.val16,")
    out.append(" *                         SfxFlag_None);        // :963 +")
    out.append(" *                                             // :129-132")
    out.append(" *")
    out.append(" * The index is the INTEGER keyframe of the anim's own")
    out.append(" * Q19.12 time (FP_FROM = >> 12, fixed_point.h:39-40), read")
    out.append(" * BEFORE and AFTER the playback: a sound fires exactly at")
    out.append(" * the tick whose advance crosses into a new non-13 run.")
    out.append(" * 13 is BOTH the sentinel and the status table's length")
    out.append(" * (an out-of-range index — the engine's own bound).")
    out.append(" *")
    out.append(" * THE VALUES — VIN/MAP7_S03.BIN at (VA - 0x800C9578), the")
    out.append(" * W120 overlay-base law: D_800EC8C8[13] @ 0x23350,")
    out.append(" * D_800EC8FC[340] @ 0x23384.  The sizes are the symbol gap")
    out.append(" * law (the JAP0 sym map's D_800EC8C8/D_800EC8FC/D_800ECA50")
    out.append(" * triplet: 0x34 = 13 x sizeof(s_SfxVolume) and 0x154 = 340;")
    out.append(" * s_SfxVolume = { u16 id; union {u8, u16} volume_2; },")
    out.append(" * shared.h:38-46).")
    out.append(" *")
    out.append(" * THE SOUNDS — sfxIds 1676..1687, all AudioType_Ambient")
    out.append(" * rows of g_Vab_InfoTable[420] (sd_dat.c:815+; 1676-1280 =")
    out.append(" * rows 396..407): the boss's groan/flap family.  The decomp's")
    out.append(" * own sfx_ids.h names only 1674/1675 of this range — the")
    out.append(" * ids ride the table RAW (the W135-B4 unnamed-enum class).")
    out.append(" */")
    out.append("#ifndef SH1_INCUBUS_SFX_H")
    out.append("#define SH1_INCUBUS_SFX_H")
    out.append("")
    out.append("/* D_800EC8C8[13] — the status table (s_SfxVolume rows:")
    out.append(" * id + volume_2.val16, the fire's OWN volume — NOT the")
    out.append(" * Npc_SfxPlay per-overlay switch). */")
    out.append("typedef struct { int id; int volQ8; } Sh1IncubusSfxRow;")
    out.append("static const Sh1IncubusSfxRow k_incubusSfxStatus[%d] = {"
               % N_STATUS)
    for r in status:
        out.append("    { %4d, %3d },  /* [%2d] */"
                   % (r["id"], r["volQ8"], r["idx"]))
    out.append("};")
    out.append("")
    out.append("/* D_800EC8FC[340] — the keyframe table (the integer")
    out.append(" * keyframe -> the status-table index; %d = the sentinel). */"
               % SFX_NONE)
    out.append("static const unsigned char k_incubusSfxKeyframes[%d] = {"
               % N_KEYFRM)
    for base in range(0, N_KEYFRM, 20):
        chunk = kf[base:base + 20]
        out.append("    " + " ".join("%2d," % v for v in chunk)
                   + (" /* kf %d..%d */" % (base, base + len(chunk) - 1)))
    out.append("};")
    out.append("")
    out.append("#define K_INCUBUS_SFX_STATUS_N %d" % N_STATUS)
    out.append("#define K_INCUBUS_SFX_KEYFRAME_N %d" % N_KEYFRM)
    out.append("/* the sentinel: func_800DEE90's `sfxIdx != 13` (the status")
    out.append(" * table's own length — an out-of-range index) */")
    out.append("#define K_INCUBUS_SFX_NONE %d" % SFX_NONE)
    out.append("")
    out.append("#endif /* SH1_INCUBUS_SFX_H */")
    return "\n".join(out) + "\n"


def main():
    dec = decomp_root([a for a in sys.argv[1:] if not a.startswith("-")])
    if not os.path.isdir(dec):
        raise SystemExit("gen_incubus_sfx: no decomp at %s (set SH1_DECOMP)"
                         % dec)
    cites = check_decomp(dec)
    binPath = find_bin()
    if not binPath:
        raise SystemExit("gen_incubus_sfx: MAP7_S03.BIN not staged "
                         "(tried: %s) — the tables are BIN-only; the "
                         "generator never emits from memory"
                         % ", ".join(bin_candidates()))
    status, kf, rawS, rawK, binSize = extract(binPath)
    check_values(status, kf)

    hdr = emit_header(status, kf, binPath)
    with open(os.path.join(REPO, "src", "sh1_incubus_sfx.h"), "w") as f:
        f.write(hdr)
    ev = {
        "schema": "SH1X-INCUBUSSFX",
        "version": 1,
        "decomp": os.path.abspath(dec),
        "bin": {"path": os.path.abspath(binPath), "size": binSize,
                "sha256": hashlib.sha256(open(binPath, "rb").read())
                .hexdigest()},
        "law": {
            "dispatch": "func_800DEE90 (incubus.c:945-967): the prev/new "
                        "keyframe-index reads around the playback; fire "
                        "iff sfxIdx != 13 && sfxIdx != prevSfxIdx",
            "fire": "func_800DDB68 (incubus.c:129-132): "
                    "Sfx_WithFlagsPlay(D_800EC8C8[idx].id, &pos, "
                    "D_800EC8C8[idx].volume_2.val16, SfxFlag_None)",
            "index": "func_800DDBA4 (incubus.c:134-137): "
                     "D_800EC8FC[FP_FROM(anim.time, Q12_SHIFT)] — the "
                     "integer keyframe of the anim's own Q19.12 time",
            "callers": "Incubus_Update (incubus.c:1036-1061): BOTH arms "
                       "— :1048 the g_DeltaTime != 0 chain, :1056 the "
                       "frozen-frame keep-alive",
            "staging": "the finale master case 8 (map7_s03_3.c:5409/:5415) "
                       "stages Chara_Incubus into NPC_CHARA(2); the DMS "
                       "BOS track drives the TRS (:5223-5226)",
            "sizes": "the symbol gap law (JAP0 sym.map7_s03.txt:504-507): "
                     "13 = 0x34/4 (s_SfxVolume = 4 bytes, shared.h:38-46); "
                     "340 = 0x800ECA50 - 0x800EC8FC",
            "extraction": "VIN/MAP7_S03.BIN at VA - 0x800C9578 (the W120 "
                          "overlay-base law): D_800EC8C8 @ 0x23350, "
                          "D_800EC8FC @ 0x23384",
            "cites": cites,
        },
        "statusTable": status,
        "keyframeTable": kf,
        "runs": kf_runs(kf),
        "rawBytes": {"D_800EC8C8": rawS.hex(),
                     "D_800EC8FC": rawK.hex()},
        "counts": {"status": N_STATUS, "keyframes": N_KEYFRM,
                   "sentinel": SFX_NONE,
                   "liveKeyframes": sum(1 for v in kf if v != SFX_NONE)},
    }
    with open(os.path.join(REPO, "tools", "incubus_sfx.json"), "w") as f:
        json.dump(ev, f, indent=1, sort_keys=True)
    print("gen_incubus_sfx: emitted src/sh1_incubus_sfx.h + "
          "tools/incubus_sfx.json (%d status rows, %d keyframe entries, "
          "%d live) from %s"
          % (N_STATUS, N_KEYFRM, counts_live(kf), binPath))
    return 0


def counts_live(kf):
    return sum(1 for v in kf if v != SFX_NONE)


if __name__ == "__main__":
    sys.exit(main())
