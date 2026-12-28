#!/usr/bin/env python3
"""w207_incubus_sfx_test.py — W207 gate: the Incubus (BOS) anim-SFX
dispatch — func_800DEE90's runtime twin + the BIN-only tables
D_800EC8C8[13] + D_800EC8FC[340] (the #1054 enemy-AI audit's queue item
4; user bug #2 — "the largest single 'missing enemy sounds' body in the
finale").

THE LAW (re-derived for this gate, zero-trust; every cite read LIVE):
  func_800DEE90 — src/maps/common/characters/incubus.c:945-967:
    :954 prevSfxIdx = func_800DDBA4(FP_FROM(anim.time, Q12_SHIFT))
         (func_800DDBA4 = `return D_800EC8FC[idx];`, :134-137;
          FP_FROM = >> 12, fixed_point.h:39-40 — the INTEGER keyframe of
          the anim's own Q19.12 time, read BEFORE the playback)
    :955 the playback ONLY when status != ANIM_STATUS(IncubusAnim_Still,
         false) = 0
    :960 sfxIdx = the same read AFTER the playback
    :961 the fire iff sfxIdx != 13 && sfxIdx != prevSfxIdx (13 = the
         sentinel AND the status table's length — an out-of-range index)
    :963 func_800DDB68 -> Sfx_WithFlagsPlay(D_800EC8C8[sfxIdx].id,
         &incubus->position, D_800EC8C8[sfxIdx].volume_2.val16,
         SfxFlag_None) (:129-132) — the table's OWN volume, NOT the
         Npc_SfxPlay per-overlay switch (chara_util.c:474-550)
  The callers — Incubus_Update (:1036-1061) BOTH arms: :1048 the
    g_DeltaTime != 0 chain, :1056 the frozen-frame keep-alive.
  The sizes — incubus.h:42-44 externs, re-derived by the symbol gap law
    (13 = 0x34/4, 340 = 0x800ECA50 - 0x800EC8FC; the JAP0 sym map's own
    consecutive triplet; s_SfxVolume = 4 bytes, shared.h:38-46).
  The values — BIN-ONLY: VIN/MAP7_S03.BIN at (VA - 0x800C9578), the
    W120 overlay-base law (D_800EC8C8 @ 0x23350, D_800EC8FC @ 0x23384).
  The reachability — the finale master case 8 stages the boss
    (map7_s03_3.c:5409/:5415) and the DMS BOS track drives the TRS
    (:5223-5226); the LAST3/LAST4 walks are the boss's stage.

GATE LAYERS (exit 0 = all PASS):
  A. THE LIVE DECOMP — the dispatch law, the callers, the extern sizes,
     the sentinel law, the symbol gap law, the s_SfxVolume row, the
     staging cites, the g_Vab_InfoTable rows for the ids.
  B. THE BIN RECOVERY — a fresh read at the W120 offsets: the status
     table (13 rows) + the keyframe table (340 entries) printed; the
     length/domain laws; 4 hand-checked entries against the RAW BYTES.
  C. THE GENERATED TABLE — src/sh1_incubus_sfx.h == the fresh recovery
     (row by row) + the regen byte-identity (twice, no hand edits).
  D. THE E2E — the LAST3 walk @ ER03FD (MAP7_S03) with the engine's own
     controller statuses driven through the port's --anm-setstate debug
     twin (the W134-A3 facility): the awakening fire (1677) + the five
     anim-1 play-phase fires (1678 at kf 29/56/75/90/100) + the anim-3
     loop fire (1678 at kf 333, >= 2 passes) + the full-set negative;
     the OLD-code discriminator (the pristine-main binary fires ZERO);
     the no-drive negative (the dispatch correctly idles at status 0 —
     the controller drive is the #1054 item-3 block, NOT this PR).
  E. THE BATTERY — sfx_dispatch_test + driver_semantics_test +
     w187_npc_animsfx_test --skip-e2e (the data layers; no regressions).

Usage: python3 tools/tests/w207_incubus_sfx_test.py [--bin BIN]
       [--glb-dir DIR] [--old-bin BIN] [--skip-e2e] [--skip-battery]
Env:   SH1_DECOMP (default /home/z/my-project/repos/shdecomp), SH1_RIP
       (default /home/z/my-project/sh1_assets), W207_GLBS (the staged
       room+chara GLB dir; default /tmp/w207_glbs; built by this gate
       when absent — the w187 staging recipe), W207_OLD_BIN (the
       pristine-main fog_poc for the D2 discriminator).
Exit:  0 all PASS, 1 any FAIL (E2E SKIPs loudly when unstageable).
"""
import os
import re
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = os.path.join(REPO, "fog_poc")
DEC = os.environ.get("SH1_DECOMP", "/home/z/my-project/repos/shdecomp")
RIP = os.environ.get("SH1_RIP", "/home/z/my-project/sh1_assets")
OLD_BIN = os.environ.get(
    "W207_OLD_BIN", "/home/z/my-project/repos/PoC/fog_poc")

VA_STATUS = 0x800EC8C8
VA_KEYFRM = 0x800EC8FC
OVL_BASE = 0x800C9578
N_STATUS = 13
N_KEYFRM = 340
SFX_NONE = 13

EXPECT_IDS = [1676, 1677, 1678, 1678, 1678, 1680, 1681, 1682, 1683,
              1684, 1685, 1686, 1687]
EXPECT_RUNS = [(0, 28, 1), (29, 55, 2), (56, 74, 3), (75, 89, 4),
               (90, 99, 3), (100, 104, 4), (105, 256, 13), (257, 299, 0),
               (300, 332, 13), (333, 338, 3), (339, 339, 0)]

fails = []


def check(name, ok, note=""):
    print("  %s %s%s" % ("PASS " if ok else "FAIL ", name,
                         (" — %s" % (note,)) if note else ""))
    if not ok:
        fails.append(name)
    return 0 if ok else 1


def rd(path):
    try:
        return open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


# ---------------------------------------------------------------- A
def section_a():
    print("== A. THE LIVE DECOMP DERIVATION (func_800DEE90 + the law) ==")
    inc_h = rd(os.path.join(DEC, "include/maps/common/characters/incubus.h"))
    inc_c = rd(os.path.join(DEC, "src/maps/common/characters/incubus.c"))
    shared = rd(os.path.join(DEC, "include/maps/common/shared.h"))
    fp = rd(os.path.join(DEC, "include/bodyprog/math/fixed_point.h"))
    m73 = rd(os.path.join(DEC, "src/maps/map7_s03/map7_s03_3.c"))
    hdr = rd(os.path.join(DEC, "src/maps/map7_s03/header.c"))
    jap0 = rd(os.path.join(DEC, "configs/JAP0/maps/sym.map7_s03.txt"))
    sd = rd(os.path.join(DEC, "src/bodyprog/sound/sd_dat.c"))

    check("A1 the externs: s_SfxVolume D_800EC8C8[13] + u8 D_800EC8FC[340] "
          "(incubus.h:42-44)",
          "extern s_SfxVolume D_800EC8C8[13];" in inc_h and
          "extern u8 D_800EC8FC[340];" in inc_h)
    check("A2 the dispatch law verbatim (incubus.c:954/:955/:960/:961/:963)",
          "prevSfxIdx = func_800DDBA4(FP_FROM(incubus->model.anim.time, "
          "Q12_SHIFT));" in inc_c and
          "if (incubus->model.anim.status != "
          "ANIM_STATUS(IncubusAnim_Still, false))" in inc_c and
          "sfxIdx = func_800DDBA4(FP_FROM(incubus->model.anim.time, "
          "Q12_SHIFT));" in inc_c and
          "if (sfxIdx != 13 && sfxIdx != prevSfxIdx)" in inc_c and
          "func_800DDB68(incubus, sfxIdx);" in inc_c)
    check("A3 the index law: func_800DDBA4 = `return D_800EC8FC[idx];` "
          "(incubus.c:134-137) + FP_FROM = >> Q12_SHIFT "
          "(fixed_point.h:39-40)",
          "return D_800EC8FC[idx];" in inc_c and
          "#define FP_FROM(x, shift) \\\n    ((x) >> (shift))" in fp)
    check("A4 the fire law verbatim (func_800DDB68, incubus.c:129-132): "
          "Sfx_WithFlagsPlay(D_800EC8C8[soundIdx].id, &incubus->position, "
          "D_800EC8C8[soundIdx].volume_2.val16, SfxFlag_None)",
          "Sfx_WithFlagsPlay(D_800EC8C8[soundIdx].id, &incubus->position, "
          "D_800EC8C8[soundIdx].volume_2.val16, SfxFlag_None);" in inc_c)
    upd = re.search(r"void Incubus_Update\(.*?\n\{.*?\n\}", inc_c, re.S)
    check("A5 the callers: Incubus_Update calls func_800DEE90 from BOTH "
          "arms (incubus.c:1048 the dt!=0 chain, :1056 the frozen-frame "
          "keep-alive)",
          bool(upd) and upd.group(0).count(
              "func_800DEE90(incubus, anmHdr, boneCoords);") == 2)
    check("A6 the sentinel law: `sfxIdx != 13` where 13 == the status "
          "table's own length (the [13] extern — an out-of-range index)",
          "if (sfxIdx != 13 && sfxIdx != prevSfxIdx)" in inc_c and
          "D_800EC8C8[13]" in inc_h)
    check("A7 the volume row: s_SfxVolume = { u16 id; union { u8 val8; "
          "u16 val16; } volume_2; } (shared.h:38-46, 4 bytes/row)",
          "typedef struct _SfxVolume" in shared and
          "u16 val16;" in shared)
    tri = dict(re.findall(r"^(D_800EC8C8|D_800EC8FC|D_800ECA50)"
                          r"\s*=\s*(0x[0-9A-Fa-f]+);", jap0, re.M))
    ok7 = len(tri) == 3
    if ok7:
        g1 = int(tri["D_800EC8FC"], 16) - int(tri["D_800EC8C8"], 16)
        g2 = int(tri["D_800ECA50"], 16) - int(tri["D_800EC8FC"], 16)
        ok7 = (g1 == VA_KEYFRM - VA_STATUS == N_STATUS * 4 and
               g2 == 0x800ECA50 - VA_KEYFRM == N_KEYFRM)
    check("A8 the size law: the symbol gap law (the JAP0 sym map's "
          "D_800EC8C8/D_800EC8FC/D_800ECA50 triplet: 0x34 = 13*4 and "
          "0x154 = 340)", ok7, "triplet=%s" % (tri,))
    check("A9 the staging: func_800E9260(Chara_Incubus, 1) :5409 + "
          "func_800E9444(Chara_Incubus, &NPC_CHARA(2)) :5415 + the BOS "
          "track :5223-5226 (map7_s03_3.c)",
          "func_800E9260(Chara_Incubus, 1);" in m73 and
          "func_800E9444(Chara_Incubus, &NPC_CHARA(2));" in m73 and
          'Dms_CharacterTransformGet(&NPC_CHARA(2).position, '
          '&NPC_CHARA(2).rotation, "BOS"' in m73)
    check("A10 the dispatch table owner: charaUpdateFuncs[22] = "
          "Incubus_Update and nothing else routes there "
          "(map7_s03/header.c:147-153)",
          "Incubus_Update, MonsterIncubator_Update," in hdr)
    # the ids resolve in the engine's own 420-row bank table
    m = re.search(r"g_Vab_InfoTable\[420\] = \{(.*?)\n\};", sd, re.S)
    rows = re.findall(r"\{([^{}]*)\}", m.group(1)) if m else []
    ok10 = len(rows) == 420 and all(
        0 <= sid - 1280 < 420 and rows[sid - 1280].strip() != ""
        for sid in EXPECT_IDS)
    check("A11 the ids 1676..1687 resolve in g_Vab_InfoTable[420] "
          "(sd_dat.c:815+; rows 396..407 — the AudioType_Ambient family)",
          ok10, "rows=%d" % len(rows))


# ---------------------------------------------------------------- B
def find_bin():
    for env in ("SH1_VIN_DIR", "SH1_RIP"):
        v = os.environ.get(env) or ""
        if v:
            c = v if v.endswith("MAP7_S03.BIN") else \
                os.path.join(v, "VIN", "MAP7_S03.BIN")
            if os.path.isfile(c):
                return c
    c = os.path.join(RIP, "VIN", "MAP7_S03.BIN")
    return c if os.path.isfile(c) else None


def section_b():
    print("== B. THE BIN RECOVERY (the W120 law: VA - 0x800C9578) ==")
    binPath = find_bin()
    if not binPath:
        print("  SKIP B (no MAP7_S03.BIN under %s/VIN — the tables ride "
              "the generated header's cited evidence)" % RIP)
        return None, None
    blob = open(binPath, "rb").read()
    offS, offK = VA_STATUS - OVL_BASE, VA_KEYFRM - OVL_BASE
    check("B1 the offsets: D_800EC8C8 @ 0x%X, D_800EC8FC @ 0x%X "
          "(VA - 0x800C9578)" % (offS, offK),
          offS == 0x23350 and offK == 0x23384)
    raw = struct.unpack_from("<26H", blob, offS)
    status = [(raw[2 * i], raw[2 * i + 1]) for i in range(N_STATUS)]
    kf = list(struct.unpack_from("<%dB" % N_KEYFRM, blob, offK))
    print("     D_800EC8C8[13] (id, volume_2.val16):")
    for i, (sid, vol) in enumerate(status):
        print("       [%2d] id=%4d vol=%3d" % (i, sid, vol))
    check("B2 the status table: ids %s, every volume 255 (Q8(1.0f))"
          % (EXPECT_IDS,),
          [s[0] for s in status] == EXPECT_IDS and
          all(s[1] == 255 for s in status))
    runs, cur, start = [], kf[0], 0
    for i in range(1, N_KEYFRM):
        if kf[i] != cur:
            runs.append((start, i - 1, cur))
            cur, start = kf[i], i
    runs.append((start, N_KEYFRM - 1, cur))
    print("     D_800EC8FC[340] runs (fromKf..toKf -> sfxIdx):")
    for r in runs:
        print("       kf %3d..%3d -> %d" % r)
    check("B3 the keyframe table: 340 entries, domain [0..13] (the "
          "sentinel bound), the run map verbatim",
          len(kf) == N_KEYFRM and min(kf) >= 0 and max(kf) <= SFX_NONE
          and runs == EXPECT_RUNS,
          "runs=%s" % (runs,))
    # the keyframe-domain bound: the engine's own INCUBUS_ANIM_INFOS rows
    # keep the index <= 338 (the port's decoded table carries the same
    # rows — the max endKeyframeIdx 338; the loop's nextStart 339 is the
    # exclusive wrap bound, never an index)
    infos = rd(os.path.join(REPO, "src", "sh1_anm_npc_infos.h"))
    mblk = re.search(r"NPC_INCUBUS_ANIM_INFOS\[\] = \{(.*?)\n\};",
                     infos, re.S)
    ends = [int(x) for x in re.findall(r", (\d+) \},", mblk.group(1))] \
        if mblk else []
    check("B4 the domain bound: the incubus anim-info rows' max "
          "endKeyframeIdx = 338 (< the 340-entry table; the port's "
          "decoded NPC_INCUBUS_ANIM_INFOS)",
          bool(ends) and max(ends) == 338, "ends=%s" % (ends,))
    # the hand-checked entries — RAW BYTES at the exact offsets
    b0 = blob[offS:offS + 4]
    b5 = blob[offS + 5 * 4:offS + 5 * 4 + 4]
    k29 = blob[offK + 29]
    k333 = blob[offK + 333]
    check("B5 hand-check 1: D_800EC8C8[0] @ 0x23350 = %s -> id %d vol %d"
          % (b0.hex(), 1676, 255),
          b0 == bytes((0x8C, 0x06, 0xFF, 0x00)))
    check("B6 hand-check 2: D_800EC8C8[5] @ 0x23364 = %s -> id %d vol %d"
          % (b5.hex(), 1680, 255),
          b5 == bytes((0x90, 0x06, 0xFF, 0x00)))
    check("B7 hand-check 3: D_800EC8FC[29] @ 0x233A1 = 0x%02X -> sfxIdx 2"
          % k29, k29 == 2)
    check("B8 hand-check 4: D_800EC8FC[333] @ 0x234D5 = 0x%02X -> sfxIdx 3"
          % k333, k333 == 3)
    return status, kf


# ---------------------------------------------------------------- C
def section_c(status, kf):
    print("== C. THE GENERATED TABLE == the recovery ==")
    if status is None:
        print("  SKIP C (no BIN — rides B)")
        return
    hdr = rd(os.path.join(REPO, "src", "sh1_incubus_sfx.h"))
    rows = re.findall(r"\{\s*(\d+),\s*(\d+)\s*\},\s*/\* \[\s*(\d+)\] \*/",
                      hdr)
    got_status = [(int(a), int(b)) for a, b, _ in rows]
    mkf = re.search(r"k_incubusSfxKeyframes\[340\] = \{(.*?)\};",
                    hdr, re.S)
    got_kf = []
    if mkf:
        body = re.sub(r"/\*.*?\*/", "", mkf.group(1), flags=re.S)
        got_kf = [int(x) for x in re.findall(r"\d+", body)]
    check("C1 src/sh1_incubus_sfx.h's status rows == the fresh BIN read "
          "(13 rows, id + volQ8)",
          got_status == status and len(got_status) == N_STATUS,
          "got=%s" % (got_status[:4],))
    check("C2 src/sh1_incubus_sfx.h's keyframe table == the fresh BIN "
          "read (340 entries)",
          got_kf == kf and len(got_kf) == N_KEYFRM,
          "n=%d" % len(got_kf))
    check("C3 the sentinel + counts (K_INCUBUS_SFX_NONE 13, STATUS_N 13, "
          "KEYFRAME_N 340)",
          "#define K_INCUBUS_SFX_NONE 13" in hdr and
          "#define K_INCUBUS_SFX_STATUS_N 13" in hdr and
          "#define K_INCUBUS_SFX_KEYFRAME_N 340" in hdr)
    # the regen byte-identity (twice; fail-loud generator)
    import shutil
    env = dict(os.environ)
    env["SH1_DECOMP"] = DEC
    r1 = subprocess.run([sys.executable,
                         os.path.join(REPO, "tools", "gen_incubus_sfx.py")],
                        cwd=REPO, env=env, capture_output=True, text=True,
                        timeout=300)
    h1 = open(os.path.join(REPO, "src", "sh1_incubus_sfx.h"), "rb").read()
    j1 = open(os.path.join(REPO, "tools", "incubus_sfx.json"), "rb").read()
    r2 = subprocess.run([sys.executable,
                         os.path.join(REPO, "tools", "gen_incubus_sfx.py")],
                        cwd=REPO, env=env, capture_output=True, text=True,
                        timeout=300)
    stable = (open(os.path.join(REPO, "src", "sh1_incubus_sfx.h"),
                   "rb").read() == h1 and
              open(os.path.join(REPO, "tools", "incubus_sfx.json"),
                   "rb").read() == j1)
    check("C4 the regen is byte-identical (generator == checked-in table; "
          "no hand-edited rows)", r1.returncode == 0 and r2.returncode == 0
          and stable, (r1.stderr or r1.stdout or "")[-160:])


# ---------------------------------------------------------------- D
SFX_RE = re.compile(r"\[anm-sfx\] t(\d+) Incubus func_800DEE90: "
                    r"Sfx_Unk(\d+) at kf (\d+) \(prev (\d+) -> (\d+), "
                    r"vol Q8 (\d+), flags 0\)")


def stage(glbs):
    """the w187 staging recipe: ER03FD + the DMS embed + the BOS chara
    (BOS.ILM/BOS.TIM + ANIM/BOS.ANM -> the 'Incubus' row).  Idempotent."""
    if (os.path.isfile(os.path.join(glbs, "ER03FD.glb")) and
            os.path.isfile(os.path.join(glbs, "BOS.glb"))):
        return True
    if not os.path.isdir(os.path.join(RIP, "BG")):
        return False
    env = dict(os.environ)
    env["SH1_DECOMP"] = DEC
    subprocess.run([sys.executable, os.path.join(REPO, "tools",
                                                 "ipd2gltf.py"),
                    "--input", os.path.join(RIP, "BG"), "--output", glbs,
                    "--rooms", "ER03FD", "--search-roots",
                    os.path.join(RIP, "TIM"), "--snd-root",
                    os.path.join(RIP, "SND")],
                   cwd=REPO, env=env, capture_output=True, text=True,
                   timeout=900)
    subprocess.run([sys.executable, os.path.join(REPO, "tools",
                                                 "glb_dms_embed.py"),
                    "--glb-dir", glbs], cwd=REPO, env=env,
                   capture_output=True, text=True, timeout=900)
    subprocess.run([sys.executable, os.path.join(REPO, "tools",
                                                 "ilm2gltf.py"),
                    "--ilm", os.path.join(RIP, "CHARA/BOS.ILM"),
                    "--tim", os.path.join(RIP, "CHARA/BOS.TIM"),
                    "--anm", os.path.join(RIP, "ANIM/BOS.ANM"),
                    "--out", os.path.join(glbs, "BOS.glb"),
                    "--chara", "Incubus", "--decomp", DEC],
                   cwd=REPO, env=env, capture_output=True, text=True,
                   timeout=600)
    return (os.path.isfile(os.path.join(glbs, "ER03FD.glb")) and
            os.path.isfile(os.path.join(glbs, "BOS.glb")))


def run_walk(binPath, glbs, drive, secs=200):
    env = dict(os.environ)
    env["FOGPOC_STEPTRACE"] = "1"
    cmd = [binPath, "--glb", os.path.join(glbs, "ER03FD.glb"),
           "--cutscene", "LAST3", "--shot", "t=%d" % secs]
    if drive:
        cmd += ["--anm-setstate", "Incubus:7",
                "--anm-setstate", "Incubus:2"]
    try:
        r = subprocess.run(cmd, cwd=REPO, env=env, capture_output=True,
                           text=True, errors="replace",
                           timeout=secs * 2 + 300)
        return (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return ""


def section_d(glbs, skip_build):
    print("== D. THE E2E WALKS (the runtime dispatch's fire proof) ==")
    if not os.path.isfile(BIN):
        print("  SKIP (fog_poc not built)")
        return
    if not (os.path.isfile(os.path.join(glbs, "ER03FD.glb")) and
            os.path.isfile(os.path.join(glbs, "BOS.glb"))):
        if skip_build or not stage(glbs):
            print("  SKIP (no staged ER03FD/BOS GLBs under %s and the "
                  "staging refused — the A/B/C layers still gate)" % glbs)
            return

    # D1: the drive walk — the engine's own controller statuses (the
    # awakening blend's :7 time seed 314 + the case-2 one-shot's :2
    # status write — func_800DDDB0 incubus.c:210-217) through the port's
    # W134-A3 --anm-setstate debug twin.  The expected fires = the
    # engine's own table boundaries: the awakening (idx 1, id 1677), the
    # anim-1 play phase (idx 2/3/4/3/4, id 1678, at kf 29/56/75/90/100),
    # the anim-3 loop (idx 3, id 1678, at kf 333 per pass).
    log = run_walk(BIN, glbs, drive=True)
    fires = SFX_RE.findall(log)
    expect = [(1677, 0, 13, 1), (1678, 29, 1, 2), (1678, 56, 2, 3),
              (1678, 75, 3, 4), (1678, 90, 4, 3), (1678, 100, 3, 4)]
    for sid, kf, prev, new in expect:
        hits = [f for f in fires if int(f[1]) == sid and int(f[2]) == kf]
        check("D1 %s Sfx_Unk%d at kf %d (prev %d -> %d) — EXACTLY once"
              % ("the awakening fire" if sid == 1677 else
                 "the anim-1 play phase", sid, kf, prev, new),
              len(hits) == 1 and int(hits[0][3]) == prev and
              int(hits[0][4]) == new and int(hits[0][5]) == 255,
              "hits=%s" % (hits,))
    loop_hits = [f for f in fires if int(f[1]) == 1678 and
                 int(f[2]) == 333]
    check("D1 the anim-3 loop fire: Sfx_Unk1678 at kf 333 (prev 13 -> 3), "
          ">= 2 passes in the 200 s window (the per-pass re-fire — the "
          "index-change law IS the latch)", len(loop_hits) >= 2 and
          all(int(f[3]) == 13 and int(f[4]) == 3 for f in loop_hits),
          "n=%d" % len(loop_hits))
    others = [f for f in fires if (int(f[1]), int(f[2])) not in
              [(s, k) for s, k, _, _ in expect] and int(f[2]) != 333]
    check("D1 the full-set negative: no OTHER fire line (no spurious "
          "keyframe, no double-fire)", len(others) == 0,
          "others=%s" % (others[:4],))

    # D2: the OLD-code discriminator — the pristine-main binary fires
    # ZERO incubus lines on the SAME drive walk (the dispatch did not
    # exist there).
    if os.path.isfile(OLD_BIN):
        oldlog = run_walk(OLD_BIN, glbs, drive=True)
        oldfires = SFX_RE.findall(oldlog)
        check("D2 the OLD-code discriminator: the pristine-main binary "
              "(%s) fires ZERO incubus SFX on the same drive walk"
              % OLD_BIN, len(oldfires) == 0, "n=%d" % len(oldfires))
    else:
        print("  SKIP D2 (no pristine-main binary at %s — set W207_OLD_"
              "BIN)" % OLD_BIN)

    # D3: the no-drive negative — without a status write the instance
    # stands at ANIM_STATUS(Still, false) = 0 and the :955 playback skip
    # makes NO fire possible (the controller drive — the DD9B0 staging
    # arm + Incubus_Init + the case-2 one-shot — is the #1054 item-3
    # block, NOT this PR; the dispatch correctly idles until it lands).
    log0 = run_walk(BIN, glbs, drive=False, secs=60)
    fires0 = SFX_RE.findall(log0)
    check("D3 the no-drive negative: the walk WITHOUT a status write "
          "fires ZERO (the Still skip, :955 — no false positives)",
          len(fires0) == 0, "n=%d" % len(fires0))


# ---------------------------------------------------------------- E
def section_e(skip):
    print("== E. THE BATTERY (the data layers; no regressions) ==")
    if skip:
        print("  SKIP (--skip-battery)")
        return
    env = dict(os.environ)
    env["SH1_DECOMP"] = DEC
    for gate, args in (
            ("sfx_dispatch_test", []),
            ("driver_semantics_test", []),
            ("w187_npc_animsfx_test", ["--skip-e2e"])):
        try:
            r = subprocess.run([sys.executable,
                                os.path.join(REPO, "tools", "tests",
                                             gate + ".py")] + args,
                               cwd=REPO, env=env, capture_output=True,
                               text=True, errors="replace", timeout=1200)
            tail = (r.stdout or "").strip().splitlines()[-1:] or [""]
            check("E %s (%s)" % (gate, " ".join(args) or "full"),
                  r.returncode == 0, tail[0][:100])
        except subprocess.TimeoutExpired:
            check("E %s" % gate, False, "TIMEOUT")


def main():
    import argparse
    global BIN
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=BIN)
    ap.add_argument("--glb-dir",
                    default=os.environ.get("W207_GLBS", "/tmp/w207_glbs"))
    ap.add_argument("--old-bin", default=OLD_BIN)
    ap.add_argument("--skip-e2e", action="store_true")
    ap.add_argument("--skip-build", action="store_true")
    ap.add_argument("--skip-battery", action="store_true")
    a = ap.parse_args()
    BIN = a.bin
    section_a()
    status, kf = section_b()
    section_c(status, kf)
    if not a.skip_e2e:
        section_d(a.glb_dir, a.skip_build)
    section_e(a.skip_battery)
    print("=" * 64)
    if fails:
        print("w207_incubus_sfx_test: %d FAIL — %s" % (len(fails), fails))
        return 1
    print("w207_incubus_sfx_test: ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
