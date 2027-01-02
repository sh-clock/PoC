#!/usr/bin/env python3
"""w227_boot_visibility_test.py — W227: THE BOOT-VISIBILITY GATE.

THE DEFECT CLASS (the owner's LAST5 report, generalized): "characters
that are supposed to be visible only at a specific time are visible at
the wrong times (i.e they never disappear)".

THE ENGINE'S LAW (silent-hill-decomp, src/maps/map7_s03/map7_s03_3.c):
  * At a cutscene's boot EVERY NPC slot is empty — g_SysWork.npcs zeroes
    whole, Game_NpcUpdate skips a slot while model.charaId == Chara_None
    (npc_main.c:256-260) and WorldGfx_CharaDraw is never called for it
    (npc_main.c:362-364). NOTHING draws until a slot write.
  * A chara enters the world ONLY via Chara_Spawn (spawn.c:95-121: the
    first-free-slot + charaId + `anim.flags |= AnimFlag_Visible`) or the
    ending family's func_800E9444 (bzero + charaId + Visible,
    map7_s03_3.c:8078-8085). Chara_Load / func_800E9260 (:8033-8070) is a
    REGISTRATION ONLY — the engine never draws from a load alone.
  * Hides: the one-shot case-body `Model_AnimFlagsClear(&X.model, 2)`
    rows (AnimFlag_Visible = 1<<1, anim.h:12-15) and the slot despawns
    (func_800E9490 = `charaId = Chara_None`, map7_s03_3.c:8087-8090;
    Chara_ModelCharaIdClear, spawn.c:139).
  * THE LAST5 PROOF (the no-vial chain, the headless flags-FALSE walk):
    the farewell func_800E7380 case 5 LOADS EndingCybil (:7134
    func_800E9260(Chara_EndingCybil, 5)) but NEVER writes her into a
    slot — the engine never draws her once in the whole chain. The port
    staged her GLB (the W97 roster + W130 load-row law) as a LIVE,
    VISIBLE instance from frame 0 — the owner's complaint verbatim. Same
    class: the god (Incubator on the MAR host) rendered from frame 0
    though its func_800E9444 spawn is the god-birth's step 21
    (map7_s03_3.c:6007) and its Show is step 25 (:6059).

THE FIX THIS GATE PINS (sh1_dms.c sem_spawn_pending_boot_pass +
sh1_anm.c sh1_anm_chara_spawn_pending_boot): at the walk's first tick,
ONCE per player init, every staged non-player instance starts despawned;
the keep set (this walk's firing-capable spawn rows — the kind-0
Chara_Spawn rows, the func_800E9444 slotSpawn rows, every chain segment
driver's rows, the master's own chain kind-5 rows; guards included) is
"spawn-pending" (the W170 slot_spawn fire un-despawns at the row's exact
step), everything else is held off END-TO-END. The player instance is
exempt (PLAYER_CHARA is always live).

THE WALKS: LAST5 (the chain boot — the owner's scene) + two independent
corpus picks with the richest hide/restore ladders: NURSE1 (Lisa's
Chara_Spawn at step 3; BloodyLisa is load-only in NURSE1's own fn — the
engine registers her for a LATER map event and never draws her here) and
SIP (map6_s01_2.c:405/:426/:490/:525/:575 — NPC1 hide@26/restore@30,
PLAYER hide@42/restore@50 + the default-exit restore).

Usage: python3 tools/tests/w227_boot_visibility_test.py [BIN]
       BIN defaults to the repo's ./fog_poc.
Exit 0 PASS / 1 FAIL. The dump goes to a temp dir (never the repo).

W234 EXTENSION (the VIS report's two remainders, both engine-verbatim):
  * THE D_800F481B ONE-SHOT LATCH (map7_s03_3.c:6017-6039): the step-22
    Alessa Clear + the func_800E1788(2)/(3) storm re-arms fire ONCE
    (the LAST5 leg counts them exactly-once, in ladder order).
  * sh1_anm_chara_slot_spawn re-SETs AnimFlag_Visible on un-despawn
    (the engine's 9444 :8084 unconditional `flags |= Visible`).  No
    corpus walk currently hits hide->9444-without-Set (the VIS report's
    own census: the LAST12/ENDAB/ENDC ladders all carry their own Set
    row), so this law is pinned by the code cite; the walk legs here
    re-verify the spawn/hide/show/despawn sequences unchanged.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))   # tools/tests
REPO = os.path.dirname(os.path.dirname(HERE))      # the repo root

BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")

BOOT_PENDING_RE = re.compile(
    r"\[anm-chara\] (\w+): spawn-pending until its slot row fires")
HELD_OFF_RE = re.compile(
    r"\[anm-chara\] (\w+): NO spawn row in this walk — held off end-to-end")
SPAWN9444_RE = re.compile(
    r"\[cutscene\] step (-?\d+): func_800E9444\((\w+), &NPC_CHARA\((\d+)\)\)")
SPAWN_ROW_RE = re.compile(
    r"\[cutscene\] step (-?\d+): Chara_Spawn (\w+)")
DESPAWN9490_RE = re.compile(
    r"\[cutscene\] step (-?\d+): func_800E9490\(&NPC_CHARA\((\d+)\)\)")
FLAG_RE = re.compile(
    r"\[cutscene\] step (-?\d+): (NPC\d+|PLAYER) "
    r"Model_AnimFlags(Set|Clear)\((\w+)")
END_RE = re.compile(r"the DEFAULT clause — the cutscene END")
MSG_RE = re.compile(r"msg (\d+) starts at step")

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


def walk(cutscene, seconds):
    tmp = tempfile.mkdtemp(prefix="w227vis_")
    env = dict(os.environ)
    env["FOGPOC_VERBOSE"] = "1"        # the [anm-chara] boot-pass lines
    env["FOGPOC_CUTTRACE"] = "1"       # the [cutscene] row fires
    env["FOGPOC_STEPTRACE"] = "1"
    cmd = [BIN, "--cutscene", cutscene, "--input", "input",
           "--shot", "t=%d,file=/dev/null" % seconds]
    p = subprocess.run(cmd, cwd=REPO, env=env, capture_output=True,
                       text=True, errors="replace", timeout=1800)
    out = (p.stdout or "") + (p.stderr or "")
    with open(os.path.join(tmp, "%s.log" % cutscene), "w") as f:
        f.write(out)
    print("  (%s walk rc=%s, log %s)" % (cutscene, p.returncode,
                                         os.path.join(tmp, cutscene + ".log")))
    return p.returncode, out


def idx(haystack, m):
    """first match position of regex m in haystack, -1 if absent"""
    g = m.search(haystack)
    return g.start() if g else -1


def main():
    if not os.path.isfile(BIN):
        print("FATAL: no built binary at %s (run `make`)" % BIN)
        return 1

    # ---------------------------------------------------------- LAST5 ----
    rc, out = walk("LAST5", 420)
    check("LAST5: the chain walk boots clean (rc=0)", rc == 0, "rc=%s" % rc)
    check("LAST5: the walk reaches its END (the DEFAULT clause)",
          END_RE.search(out) is not None)

    pending = BOOT_PENDING_RE.findall(out)
    check("LAST5: the boot pass holds off exactly the 4 ending actors, "
          "ONCE (Cybil/Alessa/Dahlia/MonsterIncubator — the engine's "
          "empty-slots-at-boot law)",
          sorted(pending) == ["Alessa", "Cybil", "Dahlia", "MonsterIncubator"],
          "got %s" % sorted(pending))

    check("LAST5: EndingCybil NEVER goes live — the farewell LOADS her "
          "model (func_800E9260 :7134) but no row ever writes her into a "
          "slot; the engine never draws her in the no-vial chain",
          not re.search(r"slot spawn (Ending)?Cybil", out))

    s9444 = [(int(a), b) for a, b, _ in SPAWN9444_RE.findall(out)]
    check("LAST5: the god-birth slot spawns fire (EndingDahlia + Alessa "
          "@ step 0, Incubator @ step 21, map7_s03_3.c:6005/:6007)",
          (0, "Chara_EndingDahlia") in s9444 and
          (0, "Chara_Alessa") in s9444 and
          (21, "Chara_Incubator") in s9444,
          "got %s" % s9444)

    flags = [(int(m.group(1)), m.group(2), m.group(3), m.group(4))
             for m in FLAG_RE.finditer(out)]
    set_incubator = [f for f in flags if f[3] == "Incubator" and f[2] == "Set"]
    clear_dahlia = [f for f in flags if f[1] == "NPC1" and f[2] == "Clear"]
    set_dahlia = [f for f in flags if f[1] == "NPC1" and f[2] == "Set"]
    check("LAST5: the god is born hidden and SHOWN at step 25 "
          "(Model_AnimFlagsSet(NPC4) :6059) AFTER its step-21 spawn",
          set_incubator and set_incubator[0][0] == 25)
    check("LAST5: Dahlia hidden at the god-birth step 21 (:6005), "
          "re-shown at fn0 case 0 (:7024)",
          clear_dahlia and set_dahlia and
          clear_dahlia[0][0] == 21 and set_dahlia[0][0] == 0)

    d9490 = [(int(a), int(b)) for a, b in DESPAWN9490_RE.findall(out)]
    check("LAST5: the slot despawns fire — Alessa's NPC2 @ 23, Dahlia's "
          "NPC1 @ the fn0 default (-1, :7066), the god's NPC4 @ the "
          "farewell case 7 (:7157)",
          (23, 2) in d9490 and (-1, 1) in d9490 and (7, 4) in d9490,
          "got %s" % d9490)

    i_hide = out.find("[cutscene] step -1: func_800E9490(&NPC_CHARA(1))")
    i_ep = out.find("msg 82 starts at step")
    check("LAST5: the Dahlia HIDE precedes the farewell's first line "
          "(the W203 law, unchanged by the boot pass)",
          0 <= i_hide < i_ep if (i_hide >= 0 and i_ep >= 0) else False)

    # W234: THE STEP-22 D_800F481B ONE-SHOT LATCH (map7_s03_3.c:6017-6039).
    # The engine's case-22 sub-branches are latched: the t>230 crossing
    # fires the Alessa Clear (:6020) + func_800E1788(2) (:6022) ONCE, the
    # pure bump at t>260 (:6027-6030), func_800E1788(3) at t>285
    # (:6036). Pre-W234 the port re-fired the Clear row + state 2 every
    # tick of the ~5.5 s step-22 dwell (~165 re-fires, the W227 VIS
    # report's remainder) and the E15 hook row kept re-arming state 2
    # past t>285 — clobbering the storm's state-3 window.
    latch_clear = re.findall(
        r"step 22: NPC2 Model_AnimFlagsClear\((\w+)[^)]*\)[^\n]*"
        r"D_800F481B one-shot", out)
    row_clear = re.findall(
        r"step 22: NPC2 Model_AnimFlagsClear\(\w+[^)]*\)[^\n]*DRAW gate",
        out)
    check("LAST5: the step-22 Alessa Clear fires EXACTLY ONCE via the "
          "D_800F481B latch (:6020 — the ~165-tick per-tick re-fire is "
          "gone; the W227 VIS report's remainder)",
          len(latch_clear) == 1 and latch_clear[0] == "Alessa" and
          len(row_clear) == 0,
          "latch=%s row_clears=%d" % (latch_clear, len(row_clear)))
    st2 = [m.start() for m in re.finditer(
        r"\[cuttrace\] step 22 lightning state 2 ", out)]
    st3 = [m.start() for m in re.finditer(
        r"\[cuttrace\] step 22 lightning state 3 ", out)]
    check("LAST5: the latch's func_800E1788 re-arms fire ONCE each, in "
          "ladder order (state 2 @ t>230 then state 3 @ t>285, "
          "map7_s03_3.c:6022/:6036 — the E15 per-tick re-arm is gone)",
          len(st2) == 1 and len(st3) == 1 and st2[0] < st3[0],
          "state2=%d state3=%d" % (len(st2), len(st3)))

    # --------------------------------------------------------- NURSE1 ----
    rc, out = walk("NURSE1", 200)
    check("NURSE1: the walk boots clean (rc=0)", rc == 0, "rc=%s" % rc)
    check("NURSE1: the walk reaches its END", END_RE.search(out) is not None)
    pending = BOOT_PENDING_RE.findall(out)
    held = HELD_OFF_RE.findall(out)
    check("NURSE1: Lisa spawn-pending (her Chara_Spawn fires at step 3), "
          "BloodyLisa held off END-TO-END (NURSE1's own fn only "
          "Chara_Loads her — spawn.c:13-19 registration, no slot write; "
          "the engine never draws her in this cutscene)",
          pending == ["Lisa"] and held == ["BloodyLisa"],
          "pending=%s held=%s" % (pending, held))
    spawns = [(int(a), b) for a, b in SPAWN_ROW_RE.findall(out)]
    check("NURSE1: Lisa's Chara_Spawn fires at step 3 and NO row ever "
          "spawns BloodyLisa",
          (3, "Chara_Lisa") in spawns and
          not any("BloodyLisa" in s[1] for s in spawns),
          "got %s" % spawns)

    # ------------------------------------------------------------ SIP ----
    rc, out = walk("SIP", 400)
    check("SIP: the walk boots clean (rc=0)", rc == 0, "rc=%s" % rc)
    check("SIP: the walk reaches its END", END_RE.search(out) is not None)
    pending = BOOT_PENDING_RE.findall(out)
    check("SIP: Cybil + Dahlia spawn-pending at the boot (empty slots "
          "until their rows)",
          sorted(pending) == ["Cybil", "Dahlia"], "got %s" % pending)
    spawns = [(int(a), b) for a, b in SPAWN_ROW_RE.findall(out)]
    check("SIP: Cybil's Chara_Spawn @ 0 and Dahlia's @ 19",
          (0, "Chara_Cybil") in spawns and (19, "Chara_Dahlia") in spawns,
          "got %s" % spawns)
    # the hide/restore ladder order (map6_s01_2.c:405/:426/:490/:525/:575)
    lad = [(int(m.group(1)), m.group(2), m.group(3))
           for m in FLAG_RE.finditer(out)]
    def pos(step, tgt, op):
        for i, (s, t, o) in enumerate(lad):
            if s == step and t == tgt and o == op:
                return i
        return -1
    p26 = pos(26, "NPC1", "Clear");  p30 = pos(30, "NPC1", "Set")
    p42 = pos(42, "PLAYER", "Clear"); p50 = pos(50, "PLAYER", "Set")
    check("SIP: the hide/restore ladder in order — NPC1 hide@26 < "
          "restore@30, PLAYER hide@42 < restore@50 (the one-shot rows "
          "re-print per tick; the FIRST occurrence is the fire)",
          0 <= p26 < p30 and 0 <= p42 < p50,
          "p26=%d p30=%d p42=%d p50=%d" % (p26, p30, p42, p50))
    check("SIP: the default-exit PLAYER restore fires (step -1, :575)",
          pos(-1, "PLAYER", "Set") >= 0)

    print()
    if fails:
        print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
        return 1
    print("ALL PASS — the boot-visibility law (absent until slotted, the "
          "hide/restore ladders, the load-only class held off)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
