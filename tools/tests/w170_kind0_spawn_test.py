#!/usr/bin/env python3
"""W170: the regular Chara_Spawn rows (the walk's semSpawns kind 0) stage
the LIVE instance, like the spawns2/chain slot-spawn rows already did.

THE BUG (pre-W170 main): sem_enter_step's kind-0 block (the engine's
Chara_Spawn, spawn.c:35 — first-free-slot `model.charaId = charaId`
spawn.c:95 + `anim.flags |= AnimFlag_Visible` spawn.c:117-121) wrote
ONLY the pool-side slot NAME (`snprintf(p->semSlots[slot], ...)`) and
never called sh1_anm_chara_slot_spawn — the call the spawns2 case-1
row (W135-A5) and the master-chain case-5 row both carry, whose own
comment states the law: "Without it the slot is a NAME only: the
SetState writes and the *_LAST swap rebind 0 instances". POOL1's
Mumbler arrives exactly this way (Chara_Spawn(Chara_Mumbler, ..., 17),
map5_s02_2.c:580, after the case-0 Chara_Load preload at :536) — the
owner's "Mumbler does not spawn in POOL1".

The second half of the same law: sh1_anm_chara_slot_spawn's PRIMARY
path returned 1 without clearing a prior despawn — but the engine's
spawn writes charaId+Visible unconditionally (spawn.c:95/:117-121),
so a freed-then-respawned primary (AMUSE2: slot-1 clear
map6_s04_2.c:2934 (case 29), Dahlia spawn :3036) never came back. The alias
path already carried the W159 clear; the primary path takes it now
(primary instances only, idRow < 0).

Gate sections:
  A: the decomp law, read LIVE — Chara_Spawn's slot/charaId/Visible
     writes, POOL1's Mumbler spawn row, AMUSE2's clear->spawn.
  B: sh1_dms.c — sem_enter_step's kind-0 block calls
     sh1_anm_chara_slot_spawn(chara); all three spawn paths carry it.
  C: sh1_anm.c — slot_spawn's primary branch clears `despawned` on
     the host's primary instances before its return.
  D: the pre-fix control — with the kind-0 call removed in-memory,
     section B's assertion fails (the test can see the bug).

Env roots: SH1_DECOMP (default /home/user/decomp), W170_REPO
(default the repo root, two dirs above this file).
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("W170_REPO") or os.path.normpath(
    os.path.join(HERE, "..", ".."))
DECOMP = os.environ.get("SH1_DECOMP") or "/home/user/decomp"

fails = []


def check(name, ok, detail=""):
    print("%s %s %s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        fails.append(name)


def read(path):
    with open(path, errors="ignore") as f:
        return f.read()


# ---------------------------------------------------------------- A
spawn_c = read(os.path.join(DECOMP, "src/bodyprog/chara/spawn.c"))
check("A1 Chara_Spawn exists (spawn.c:35)",
      "s32 Chara_Spawn(e_CharaId charaId" in spawn_c)
check("A2 first-free-slot law (charaId == Chara_None scan)",
      "NPC_CHARA(i).model.charaId != Chara_None" in spawn_c)
check("A3 the charaId write (spawn.c:95)",
      "NPC_CHARA(i).model.charaId   = charaId;" in spawn_c)
check("A4 the Visible write (spawn.c:117-121)",
      "chara->model.anim.flags |= AnimFlag_Visible;" in spawn_c)

pool1 = read(os.path.join(DECOMP, "src/maps/map5_s02/map5_s02_2.c"))
check("A5 POOL1 spawns Mumbler (map5_s02_2.c:580)",
      "Chara_Spawn(Chara_Mumbler, 0, Q12(140.5f), Q12(23.0f), Q12_ANGLE(0.0f), 17)"
      in pool1)
check("A6 POOL1 preloads Mumbler (map5_s02_2.c:536)",
      "Chara_Load(1, Chara_Mumbler," in pool1)

amuse2 = read(os.path.join(DECOMP, "src/maps/map6_s04/map6_s04_2.c"))
check("A7 AMUSE2 clears slot 1 (map6_s04_2.c:2934)",
      "Chara_ModelCharaIdClear(&NPC_CHARA(1), 0, 0);" in amuse2)
check("A8 AMUSE2 then spawns Dahlia (map6_s04_2.c:3036)",
      "Chara_Spawn(Chara_Dahlia, 0, Q12(-40.0f), Q12(-40.0f), Q12_ANGLE(0.0f), 3);"
      in amuse2)

# ---------------------------------------------------------------- B
dms = read(os.path.join(REPO, "src/sh1_dms.c"))
m = re.search(r"if \(s->kind == 0\) \{(.*?)        \} else \{", dms, re.S)
check("B0 sem_enter_step kind-0 block found", m is not None)
kind0 = m.group(1) if m else ""
check("B1 kind-0 writes the slot name", "semSlots[slot]" in kind0)
check("B2 kind-0 stages the live instance",
      "sh1_anm_chara_slot_spawn(chara);" in kind0)
check("B3 all three spawn paths call slot_spawn (kind0 + spawns2 + chain)",
      dms.count("sh1_anm_chara_slot_spawn(") >= 3,
      "(count=%d)" % dms.count("sh1_anm_chara_slot_spawn("))

# ---------------------------------------------------------------- C
anm = read(os.path.join(REPO, "src/sh1_anm.c"))
m2 = re.search(r"int sh1_anm_chara_slot_spawn\(.*?\n    if \(row < 0\) \{(.*?)"
               r"        return 1;", anm, re.S)
check("C0 slot_spawn primary branch found", m2 is not None)
prim = m2.group(1) if m2 else ""
check("C1 primary branch clears the despawn",
      "inst->despawned = 0;" in prim)
check("C2 the clear is scoped to primary instances (idRow >= 0 skip)",
      "inst->idRow >= 0" in prim)

# ---------------------------------------------------------------- D
stripped = kind0.replace("sh1_anm_chara_slot_spawn(chara);", "")
check("D1 control: without the call, B2's assertion trips",
      "sh1_anm_chara_slot_spawn(chara);" not in stripped)
stripped_prim = prim.replace("inst->despawned = 0;", "")
check("D2 control: without the clear, C1's assertion trips",
      "inst->despawned = 0;" not in stripped_prim)

print("")
if fails:
    print("W170 FAIL (%d): %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("W170 ALL PASS")
