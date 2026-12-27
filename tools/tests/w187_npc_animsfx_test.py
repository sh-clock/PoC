#!/usr/bin/env python3
"""w187_npc_animsfx_test.py — W187 gate: the Npc_SfxPlay RUNTIME HOOK (step 2
of #802/#896) — the per-keyframe NPC animation SFX law wired to the
generated table (src/sh1_npc_anim_sfx.h), staged by the driver SetState rows
(sem_setstate_apply -> sh1_anm_npc_set_control_state) and consumed by
anm_npc_sfx_gate inside sh1_chara_tick (sh1_anm.c).

THE ENGINE LAW (re-derived for this gate, zero-trust):
  Npc_SfxPlay — src/maps/common/chara_util.c:466-563:
    :468 status match -> :470 keyframeIdx >= mark -> :472 the
    PlayerFlag_SfxActive (1<<13, player.h:47) latch -> :474-550 the
    per-OVERLAY volume switch (default Q8(0.5f)/SfxFlag_None :548) ->
    :552 Sfx_WithFlagsPlay(sfxId, &chara->position, vol, flags) + latch;
    :558 kf < mark CLEARS the latch.  The call sites are the NPC
    controllers' per-frame second switch over properties.npc.controlState
    (dahlia.c:354-426, cybil.c:380-514, alessa.c:220, kaufmann.c:334-361,
    lisa.c:286-289, monster_cybil.c:652-685) — 23 sites, 6 controllers —
    dispatched by charaUpdateFuncs (npc_main.c:356) AFTER the driver's
    updateWorldObjects SetState write (game_sys_states.c:139 -> :183),
    with ControlUpdate BEFORE AnimUpdate (dahlia.c:42-46) so the gate
    reads the PREVIOUS tick's keyframeIdx.

GATE LAYERS:
  A. DATA — the generated table vs the live decomp (independent parse,
     NOT the generator's own output): the 23 base sites, the twin
     expansion (charaUpdateFuncs' Ending* pairs, e.g. map7_s03/header.c:
     151-152), the 23 volume arms + the default, the latch bit; plus the
     byte-identity regen (no hand-edited rows).
  B. E2E — three cutscene walks (the port's --cutscene --shot t=N walk
     form, FOGPOC_STEPTRACE=1) asserting the [anm-sfx] fire lines at the
     EXACT engine keyframes, each site EXACTLY ONCE (the latch law):
       B1 LAST3 @ ER03FD (MAP7_S03): Dahlia control 19 (dahlia.c:419/:423)
          — Sfx_Unk1674 at kf 170 + Sfx_Unk1675 at kf 177, vol Q8 32
          (the MAP7_S03 arm chara_util.c:539, Q8(1.0/8.0)).
       B2 AMUSE1 @ APU0002 (MAP6_S04): MonsterCybil control 5 (the boss,
          monster_cybil.c:678/:682) — Sfx_Unk1632 at kf 289 + Sfx_Unk1631
          at kf 313, vol Q8 64 (the MAP6_S04 arm :492, Q8(0.25)).
       B3 CAFE @ THR0006 (MAP0_S01): Cybil controls 8 then 6 (cybil.c:399/
          :404 — the unbranched branchKind-0 sites) — Sfx_Unk1368 at
          kf 128 + Sfx_Unk1369 at kf 92, vol Q8 64 each (the MAP0_S01
          arm :513, Q8(0.25) — the THIRD overlay class: the per-OVERLAY
          volume switch this hook's anm_npc_sfx_vol exists for).  The
          dead agent's B3 was ENDC/EndingCybil (cybil.c:485, the twin
          row + the DEFAULT arm): the walk's SetState write targets the
          slot's spawned 'EndingCybil' row, but the SIBYL factory GLB
          carries EndingCybil only as the finale's runtimeOverride
          landing (charaIds runtimeOverride:true — the func_800E94C0
          rewrite class, map7_s03_3.c:8111) which the port never stages
          as a row, so the write finds no target — the fire is
          unprovable with the current staging (the W127 attribution
          layer, NOT this hook); the DEFAULT arm 128/None stays
          A-layer-proven (A2 vs chara_util.c:548-550).
       B4 the FULL-SET negative: the walks' complete [anm-sfx] set is
          EXACTLY the six expected lines — no spurious fire, no
          double-fire (the latch), no wrong-site fire.
  NOTE (the honest census note): the 23-site law has NO nurse site —
  puppet_nurse.c carries ZERO Npc_SfxPlay calls (the decomp's own text);
  the closest E2E-reachable humanoid-NPC family site is the Cybil pair
  (B3), used here in the nurse family's place.

Usage: python3 tools/tests/w187_npc_animsfx_test.py [--bin BIN]
       [--glb-dir DIR] [--skip-e2e] [--skip-build]
Env:   SH1_DECOMP (default /home/z/my-project/repos/shdecomp), SH1_RIP
       (default /home/z/my-project/sh1_assets), W187_GLBS (the staged
       room+chara GLB dir; default /tmp/w187_sfx_glbs; built by this
       gate from the rip when absent — the W183 corpus recipe form).
Exit:  0 all PASS, 1 any FAIL (E2E SKIPs loudly when unstageable).
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = os.path.join(REPO, "fog_poc")
DEC = os.environ.get("SH1_DECOMP", "/home/z/my-project/repos/shdecomp")
RIP = os.environ.get("SH1_RIP", "/home/z/my-project/sh1_assets")

fails = []


def check(name, ok, note=""):
    print("  %s %s%s" % ("PASS " if ok else "FAIL ", name,
                         (" — %s" % (note,)) if note else ""))
    if not ok:
        fails.append(name)
    return 0 if ok else 1


# ---------------------------------------------------------------- parse
ROW_RE = re.compile(
    r'\{\s*"([A-Za-z]+)",\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),\s*'
    r'(-?\d+),\s*(-?\d+),\s*(-?\d+),\s*(NULL|"[^"]*"),\s*(NULL|"[^"]*"),\s*'
    r'"([^"]+)"\s*\}')
VOL_RE = re.compile(
    r'\{\s*(-?\d+),\s*"(MAP[0-9]_S[0-9]+(?:\|MAP[0-9]_S[0-9]+)*)",\s*'
    r'(\d+),\s*(\d+)\s*\}')


def load_header():
    txt = open(os.path.join(REPO, "src", "sh1_npc_anim_sfx.h"),
               encoding="utf-8").read()
    rows = ROW_RE.findall(txt)
    vols = VOL_RE.findall(txt)
    return txt, rows, vols


# ---------------------------------------------------------------- A
def section_a():
    print("== A. THE GENERATED TABLE vs THE LIVE DECOMP (independent) ==")
    txt, rows, vols = load_header()
    ok = len(rows) > 0
    # A1: the census — 23 base sites + the 16 Ending* twin rows = 39;
    #     23 volume arms; the default arm 128/0 (chara_util.c:548-550).
    twins = [r for r in rows if r[0].startswith("Ending")]
    check("A1 the site census: 39 rows = 23 base + 16 Ending* twins "
          "(charaUpdateFuncs' pairs), 23 volume arms",
          len(rows) == 39 and len(twins) == 16 and len(vols) == 23,
          "rows=%d twins=%d vols=%d" % (len(rows), len(twins), len(vols)))
    check("A2 the default arm Q8(0.5f)/SfxFlag_None (chara_util.c:548-550)",
          "#define K_NPC_SFX_VOL_DEFAULT_Q8 128" in txt and
          "#define K_NPC_SFX_VOL_DEFAULT_FLAGS 0" in txt)
    check("A3 the latch PlayerFlag_SfxActive = 1u << 13 (player.h:47)",
          "ANM_NPC_SFX_LATCH (1u << 13)" in
          open(os.path.join(REPO, "src", "sh1_anm.c"),
               encoding="utf-8").read())

    if not os.path.isdir(DEC):
        print("  SKIP A4-A6 (no decomp at %s)" % DEC)
        return

    # A4: the 23 base sites re-derived from the decomp controller text.
    #     (file, control, kf, sfxId) per call site, the case label that
    #     owns it; the twin law adds the Ending* names per header.c.
    chars = os.path.join(DEC, "src", "maps", "common", "characters")
    got = set()
    for fn in os.listdir(chars):
        if not fn.endswith(".c"):
            continue
        src = open(os.path.join(chars, fn),
                   encoding="utf-8", errors="replace").read()
        for m in re.finditer(
                r"case\s+\w+?Control_(\d+)\s*:(.*?)(?=case\s+\w+?Control_"
                r"\d+\s*:|\n    \}|\n\})", src, re.S):
            ctrl, body = int(m.group(1)), m.group(2)
            for c in re.finditer(r"Npc_SfxPlay\s*\(\s*((?:[^,()]|\([^)]*\))"
                                 r"+),\s*\w+,\s*(\d+),\s*Sfx_Unk(\d+)\s*\)", body):
                got.add((fn, ctrl, int(c.group(2)), int(c.group(3))))
    base = {(r[0], int(r[1]), int(r[3]), int(r[4]))
            for r in rows if not r[0].startswith("Ending")}
    fam = {"dahlia.c": "Dahlia", "cybil.c": "Cybil",
           "alessa.c": "Alessa", "kaufmann.c": "Kaufmann",
           "lisa.c": "Lisa", "monster_cybil.c": "MonsterCybil"}
    base_named = {(fam[f], c, k, s) for (f, c, k, s) in got}
    check("A4 the 23 decomp call sites == the 23 base rows (chara/"
          "control/keyframe/sfxId, verbatim)", base_named == base and
          len(base) == 23,
          "decomp-only=%s table-only=%s n=%d" %
          (sorted(base_named - base)[:3], sorted(base - base_named)[:3],
           len(base)))

    # A5: the volume arms re-derived from chara_util.c's #if switch.
    cu = open(os.path.join(DEC, "src", "maps", "common", "chara_util.c"),
              encoding="utf-8").read()
    arm = {}                      # sfxId -> {frozenset(maps): (vol, flags)}
    cond = None
    q8 = {"0.25f": 64, "0.5f": 128, "0.75f": 192, "1.0f / 8.0f": 32,
          "0.785f": 200}
    for ln in cu.splitlines():
        m = re.search(r"#(?:el)?if\s+(.*)$", ln)
        if m and "defined(MAP" in m.group(1):
            cond = frozenset(re.findall(r"MAP\d_S\d+", m.group(1)))
            continue
        if re.match(r"\s*#endif", ln):
            cond = None
            continue
        if cond is None:
            continue
        cm = re.match(r"\s*case Sfx_Unk(\d+):", ln)
        if cm:
            sid = int(cm.group(1))
            pm = re.search(r"Sfx_WithFlagsPlay\([^,]+,[^,]+,\s*Q8(?:_CLAMPED)?"
                           r"\(([^)]+)\),\s*(SfxFlag_\w+)\)", cu[
                               cu.index(ln):cu.index(ln) + 400])
            if pm:
                vol = q8.get(pm.group(1).strip())
                flg = 2 if pm.group(2) == "SfxFlag_NoDistAtten" else 0
                if pm.group(1).strip() == "1.0f":
                    vol = 255          # Q8_CLAMPED(1.0f)
                arm.setdefault(sid, {})[cond] = (vol, flg)
    tbl = {}
    for sid, maps, vol, flg in vols:
        tbl.setdefault(int(sid), {})[frozenset(maps.split("|"))] = \
            (int(vol), int(flg))
    check("A5 the 23 volume arms == the decomp switch (per-overlay "
          "#if lists, Q8 constants, NoDistAtten bit)", arm == tbl and
          sum(len(v) for v in tbl.values()) == 23,
          "decomp-only=%s table-only=%s" %
          ({k: v for k, v in arm.items() if tbl.get(k) != v},
           {k: v for k, v in tbl.items() if arm.get(k) != v}))

    # A6: the regen byte-identity (never hand-edit the generated files).
    r = subprocess.run([sys.executable,
                        os.path.join(REPO, "tools", "gen_npc_anim_sfx.py"),
                        DEC], cwd=REPO, capture_output=True, text=True,
                       timeout=300)
    hdr = open(os.path.join(REPO, "src", "sh1_npc_anim_sfx.h"), "rb").read()
    jsn = open(os.path.join(REPO, "tools", "npc_anim_sfx.json"), "rb").read()
    r2 = subprocess.run([sys.executable,
                         os.path.join(REPO, "tools", "gen_npc_anim_sfx.py"),
                         DEC], cwd=REPO, capture_output=True, text=True,
                        timeout=300)
    stable = (open(os.path.join(REPO, "src", "sh1_npc_anim_sfx.h"),
                   "rb").read() == hdr and
              open(os.path.join(REPO, "tools", "npc_anim_sfx.json"),
                   "rb").read() == jsn)
    check("A6 the regen is byte-identical (generator == checked-in table; "
          "no hand-edited rows)", r.returncode == 0 and r2.returncode == 0
          and stable, (r.stderr or r.stdout or "")[-160:])


# ---------------------------------------------------------------- B
ROOMS = {"ER03FD": None, "APU0002": None, "THR0006": None}
# the staged GLB STEM is the DMS roster's own actor name (the auto-actor
# probe's first candidate, sh1_main.c:5806-5822: <glbdir>/<STEM>.glb) —
# AMUSE1's boss roster entry is "MSB", NOT "BOS" (a BOS.glb stages fine
# and the walk then SILENTLY never binds the chara — probed: the boss's
# SetState 5 row printed 'no staged instance' until MSB.glb existed).
# THE ANM PER CHARA is the engine's own CHARA_FILE_INFOS file (the rip
# carries it under ANIM_FULL/ — ANIM/ is the DMS-only partial in this
# rip; ANIM/SIBYL.ANM never existed, and there is no SIBYL ANM in the
# engine at all — SIBYL is the ILM/TIM stem only):
#   DARIA -> DA2.ANM   (Chara_EndingDahlia, chara_file_infos.c:39 —
#                       the engine's LAST3 actor is Chara_EndingDahlia,
#                       map7_s03_3.c:5727; the port's attribution names
#                       the slot "Dahlia" and the twin law fires it either
#                       way)
#   MSB   -> MSB.ANM   (Chara_MonsterCybil's OWN file triple, MSB.ILM/
#                       MSB.TIM/MSB.ANM, chara_file_infos.c:32 — NOT
#                       BOS.ILM: that is the INCUBUS model, and pairing
#                       it with MSB.ANM fails ilm2gltf's own bone-count
#                       law (model '18LLEG2' bone 18 >= ANM boneCount 18,
#                       probed) — the engine never loads the two together)
#   SIBYL -> SBL2.ANM (Chara_EndingCybil, chara_file_infos.c:35 — the
#                       ENDC walk's own chara; the anim-info table is
#                       CYBIL_ANIM_INFOS for BOTH Cybil and EndingCybil,
#                       chara_util.c:575-578 CHARA_CASE pair)
CHARAS = {"DARIA": ("CHARA/DARIA.ILM", "CHARA/DARIA.TIM",
                    "ANIM_FULL/DA2.ANM", "Dahlia"),
          "MSB": ("CHARA/MSB.ILM", "CHARA/MSB.TIM",
                  "ANIM_FULL/MSB.ANM", "MonsterCybil"),
          "SIBYL": ("CHARA/SIBYL.ILM", "CHARA/SIBYL.TIM",
                    "ANIM_FULL/SBL2.ANM", "Cybil")}
EXPECT = {
    "LAST3": [
        ("Dahlia", 1674, 170, 32),
        ("Dahlia", 1675, 177, 32),
    ],
    "AMUSE1": [
        ("MonsterCybil", 1632, 289, 64),
        ("MonsterCybil", 1631, 313, 64),
    ],
    # B3 (W188-D3): CAFE @ THR0006 (MAP0_S01) — the OVERLAY-KEYED arm
    # class this PR's anm_npc_sfx_vol exists for: a THIRD overlay
    # (MAP0_S01, the 1368/1369/1370 Q8(0.25)=64 arm, chara_util.c:509-
    # 514) on a THIRD controller form (the unbranched branchKind-0
    # sites cybil.c:399/:404, two sites on the ONE chara — the once-each
    # latch law).  The walk's SIBY DMS actor pairs the staged 'Cybil'
    # row (ANM_DMS_NAMES :1724), the CAFE driver's SetState rows
    # (map0_s01_events.c MapEvent_CafeCutscene) target the slot the
    # roster fallback attributes to 'Cybil' — the write lands, the
    # anim advance crosses both kf marks.  (The dead agent's B3 was
    # ENDC/EndingCybil — the walk's SetState write targets the slot's
    # spawned 'EndingCybil' row, but the SIBYL factory GLB carries
    # EndingCybil only as the finale's runtimeOverride landing row
    # (charaIds runtimeOverride:true, the func_800E94C0 rewrite class,
    # map7_s03_3.c:8111) which the port never stages as a row — the
    # write finds no target and the fire is unprovable with the current
    # staging; that attribution layer is W127's block, not this hook.)
    #   B3's two fires are the engine's own CAFE timeline — the state-10
    # site (cybil.c:450, kf 167, Sfx_Unk1370) does NOT fire: the anim's
    # window (control 10 steps 13->22) never reaches kf 167 — the same
    # timeline the engine itself runs (the port's anim advance is the
    # ported Anim_* law, the A-layer of cutscene_animstatus_gate).
    "CAFE": [
        ("Cybil", 1368, 128, 64),
        ("Cybil", 1369, 92, 64),
    ],
}
WALK = {"LAST3": ("ER03FD", 320), "AMUSE1": ("APU0002", 400),
        "CAFE": ("THR0006", 300)}
SFX_RE = re.compile(r"\[anm-sfx\] t(\d+) (\w+) Npc_SfxPlay: Sfx_Unk(\d+) "
                    r"at kf (\d+) \(control (\d+), status (-?\d+), "
                    r"vol Q8 (\d+), flags (\d+)\)")


def stage(glbs):
    """the W183 corpus recipe: the two rooms + the DMS embed + the three
    chara GLBs, all inside the ONE GLB dir (the runtime's g_cutGlbDir
    probe form).  Idempotent."""
    if all(os.path.isfile(os.path.join(glbs, r + ".glb"))
           for r in ROOMS) and all(
            os.path.isfile(os.path.join(glbs, c + ".glb"))
            for c in CHARAS):
        return True
    if not os.path.isdir(os.path.join(RIP, "BG")):
        return False
    env = dict(os.environ)
    env["SH1_DECOMP"] = DEC
    subprocess.run([sys.executable, os.path.join(REPO, "tools",
                                                 "ipd2gltf.py"),
                    "--input", os.path.join(RIP, "BG"), "--output", glbs,
                    "--rooms", ",".join(ROOMS), "--search-roots",
                    os.path.join(RIP, "TIM"), "--snd-root",
                    os.path.join(RIP, "SND")],
                   cwd=REPO, env=env, capture_output=True, text=True,
                   timeout=900)
    subprocess.run([sys.executable, os.path.join(REPO, "tools",
                                                 "glb_dms_embed.py"),
                    "--glb-dir", glbs], cwd=REPO, env=env,
                   capture_output=True, text=True, timeout=900)
    for name, (ilm, tim, anm, chara) in CHARAS.items():
        # --decomp is REQUIRED: without it ilm2gltf falls back to the
        # 4-chara legacy roster (['Alessa','Cheryl','Creeper','Harry'])
        # and refuses --chara Dahlia (probed: ValueError unknown chara).
        subprocess.run([sys.executable, os.path.join(REPO, "tools",
                                                     "ilm2gltf.py"),
                        "--ilm", os.path.join(RIP, ilm),
                        "--tim", os.path.join(RIP, tim),
                        "--anm", os.path.join(RIP, anm),
                        "--out", os.path.join(glbs, name + ".glb"),
                        "--chara", chara, "--decomp", DEC],
                       cwd=REPO, env=env, capture_output=True, text=True,
                       timeout=600)
    return (all(os.path.isfile(os.path.join(glbs, r + ".glb"))
                for r in ROOMS) and
            all(os.path.isfile(os.path.join(glbs, c + ".glb"))
                for c in CHARAS))


def run_walk(glbs, room, dms, secs):
    env = dict(os.environ)
    env["FOGPOC_STEPTRACE"] = "1"
    env.pop("FOGPOC_CUTTRACE", None)
    try:
        r = subprocess.run([os.path.join(REPO, "fog_poc"),
                            "--glb", os.path.join(glbs, room + ".glb"),
                            "--cutscene", dms, "--shot", "t=%d" % secs],
                           cwd=REPO, env=env, capture_output=True, text=True,
                           errors="replace", timeout=secs * 2 + 300)
        return (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return ""


def section_b(glbs, skip_build):
    print("== B. THE E2E WALKS (the runtime hook's fire proof) ==")
    if not os.path.isfile(BIN):
        print("  SKIP (fog_poc not built)")
        return
    if not (all(os.path.isfile(os.path.join(glbs, r + ".glb"))
                for r in ROOMS) and
            all(os.path.isfile(os.path.join(glbs, c + ".glb"))
                for c in CHARAS)):
        if skip_build or not stage(glbs):
            print("  SKIP (no staged room/chara GLBs under %s and the "
                  "staging refused — the A layer still gates)" % glbs)
            return
    allfires = []
    for dms, (room, secs) in sorted(WALK.items()):
        log = run_walk(glbs, room, dms, secs)
        fires = SFX_RE.findall(log)
        allfires += [(dms,) + f for f in fires]
        for chara, sfx, kf, vol in EXPECT[dms]:
            hits = [f for f in fires if f[1] == chara and
                    int(f[2]) == sfx]
            ok = len(hits) == 1 and int(hits[0][3]) == kf and \
                int(hits[0][6]) == vol
            cite = {"LAST3": "dahlia.c:419/:423", "AMUSE1":
                    "monster_cybil.c:678/:682", "CAFE":
                    "cybil.c:399/:404"}[dms]
            check("B %s: %s Sfx_Unk%d at kf %d vol Q8 %d — EXACTLY once "
                  "(%s)" % (dms, chara, sfx, kf, vol, cite), ok,
                  "hits=%s" % (hits,))
    # B4: the full-set negative — exactly the six expected fire lines
    #     across the three walks, nothing else (no spurious site, no
    #     double-fire of a latched one).
    want = {(d, c, str(s), str(k)) for d, rows in EXPECT.items()
            for (c, s, k, v) in rows}
    gotset = {(f[0], f[2], f[3], f[4]) for f in allfires}
    check("B4 the full fire set is EXACTLY the six census lines (the "
          "latch law: no double-fire; no off-site fire)", want == gotset,
          "got=%s" % (sorted(gotset),))


def main():
    import argparse
    global BIN
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=BIN)
    ap.add_argument("--glb-dir",
                    default=os.environ.get("W187_GLBS", "/tmp/w187_sfx_glbs"))
    ap.add_argument("--skip-e2e", action="store_true")
    ap.add_argument("--skip-build", action="store_true")
    a = ap.parse_args()
    BIN = a.bin
    section_a()
    if not a.skip_e2e:
        section_b(a.glb_dir, a.skip_build)
    print("=" * 64)
    if fails:
        print("w187_npc_animsfx_test: %d FAIL — %s" % (len(fails), fails))
        return 1
    print("w187_npc_animsfx_test: ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
