#!/usr/bin/env python3
"""W218 gate: THE DYNAMIC-POSITION CUTSCENE SFX ROWS — the
&NPC_CHARA(n).position + &g_WorldObject_Door.position class of the
"missing enemy/door SFX in cutscenes" bug (W213-A4-1's dynamic half;
the static half was W208's literal/macro/const/VA forms).

The engine sites (decomp-verified):
  AMUSE1 case 8  map6_s04_2.c:2526-2527 — Sfx_Unk1625/Sfx_Unk1624 at
    &NPC_CHARA(1).position, RAW q23_8 vol 32 (NOT Q8() — the bare-int
    law); the slot's entry "ICU" (the fn's feed block :2705).
  NURSE2 fn1+fn2 cases 6/8 — Sfx_DoorOpenM7S01/Sfx_DoorCloseM7S01 at
    &g_WorldObject_Door.position, Q8(0.5f) (map7_s01_2.c:465/:475,
    map7_s02_2.c:600/:610); fed by the DMS "ADOOR" entry (:559/:694),
    Init literal (182.5247, 0.0, -106.064) at map7_s01_2.c:2155.
  LAST3 case 0   map7_s03_3.c:6132 — Sfx_Unk1670 at
    &NPC_CHARA(1).position, Q8_CLAMPED(0.785f) = 201; the slot's entry
    "DARIA" (Map_CutsceneObjectsUpdate :5201, gated g_Cutscene_Update-
    Daria which case 0 itself arms at :6140).

Layers: A the JSON rows, B the compiled table + the dedupe law,
C the volume laws, D the adoor fallback literal, E the C consumer
resolver law, F the slot->entry law (dmsReads + the real rip files —
the entry names the consumer queries exist in input/anim/*.DMS)."""
import json
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "tools", "tests"))

PASS = FAIL = 0
FAILS = []


def ok(desc, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("PASS %s" % desc)
    else:
        FAIL += 1
        FAILS.append(desc)
        print("FAIL %s %s" % (desc, extra))


def main():
    sem = json.load(open(os.path.join(REPO, "tools",
                                      "driver_semantics.json")))
    drt = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"),
               encoding="utf-8", errors="ignore").read()

    # ---------- A. the JSON rows ----------
    def dyn_rows(name):
        return [r for r in sem["drivers"][name].get("sfxPoses", [])
                if r.get("posSource") in ("npcSlot", "adoor")]

    am = dyn_rows("AMUSE1")
    ok("A1a AMUSE1 carries the 2 parasite rows (1625+1624 @ step 8)",
       len(am) == 2, str(len(am)))
    for r in am:
        ok("A1b AMUSE1 %d: npcSlot class, slot 1, RAW vol 32, xyz 0"
           % r["sfxId"],
           r["step"] == 8 and r["posSource"] == "npcSlot"
           and r["npcSlot"] == 1 and r["volQ8"] == 32
           and r["xQ12"] == 0 and r["yQ12"] == 0 and r["zQ12"] == 0
           and r["sfxId"] in (1624, 1625), str(r))
    ok("A1c the pair is exactly {1624, 1625}",
       {r["sfxId"] for r in am} == {1624, 1625})

    nu = dyn_rows("NURSE2")
    ok("A2a NURSE2 carries the 4 door rows (both fns' 6/8 pairs)",
       len(nu) == 4, str(len(nu)))
    for r in nu:
        ok("A2b NURSE2 %d @ step %d: adoor class, Q8(0.5)=128, the "
           "Init-literal fallback" % (r["sfxId"], r["step"]),
           r["step"] in (6, 8) and r["posSource"] == "adoor"
           and r["volQ8"] == 128 and r["sfxId"] in (1336, 1337)
           and r["xQ12"] == 747621 and r["yQ12"] == 0
           and r["zQ12"] == -434438, str(r))
    ok("A2c the pair is exactly {1336 open, 1337 close}",
       {r["sfxId"] for r in nu} == {1336, 1337})

    la = dyn_rows("LAST3")
    ok("A3a LAST3 carries the 1 Kaufmann-walk row (1670 @ step 0)",
       len(la) == 1, str(len(la)))
    ok("A3b LAST3 1670: npcSlot class, slot 1, Q8_CLAMPED(0.785)=201",
       la and la[0]["step"] == 0 and la[0]["posSource"] == "npcSlot"
       and la[0]["npcSlot"] == 1 and la[0]["volQ8"] == 201
       and la[0]["xQ12"] == 0, str(la))

    # the corpus delta: exactly these 3 drivers carry dynamic rows
    carriers = sorted(n for n, d in sem["drivers"].items()
                      if any(r.get("posSource") in ("npcSlot", "adoor")
                             for r in d.get("sfxPoses", [])))
    ok("A4 the dynamic-class carriers are exactly AMUSE1/LAST3/NURSE2 "
       "(the corpus's full dynamic sweep)",
       carriers == ["AMUSE1", "LAST3", "NURSE2"], str(carriers))

    # ---------- B. the compiled table ----------
    seg = drt[drt.index("k_semCSfxPos[]"):drt.index("k_semCAnimFlags[]")]
    rows = [tuple(int(v) for v in
                  m.group(1).replace(" ", "").split(","))[:12]
            for m in re.finditer(r"\{([^{}]*)\}", seg)]
    have = set(rows)
    ok("B1 the table carries 46 sfxPos rows (W208's 38 + 5 dynamic + "
       "W220's 3 HSPTL2 door rows; NURSE2's fn twins dedupe)",
       len(rows) == 46, str(len(rows)))
    want_dyn = {
        (8, 0, 1625, 0, 0, 0, 32, 0, 0, 0, 1, 1),
        (8, 0, 1624, 0, 0, 0, 32, 0, 0, 0, 1, 1),
        (0, 0, 1670, 0, 0, 0, 201, 0, 0, 0, 1, 1),
        (6, 0, 1336, 747621, 0, -434438, 128, 0, 0, 0, 2, 0),
        (8, 0, 1337, 747621, 0, -434438, 128, 0, 0, 0, 2, 0)}
    ok("B2 the 5 compiled dynamic rows carry the exact "
       "sfxId/posSource/npcSlot/vol/xyz", want_dyn <= have,
       str(sorted(want_dyn - have)))
    ok("B3 posSource enum: 0 literal / 1 npcSlot / 2 adoor (the struct)",
       "int8_t posSource, npcSlot; int16_t offsetQ12," in drt)

    # ---------- C. the volume laws (verbatim guards) ----------
    ok("C1 AMUSE1's vol is the RAW q23_8 integer 32 — NOT Q8(32)=8192 "
       "(the engine's own bare-int convention, map6_s04_2.c:2526)",
       all(r["volQ8"] == 32 for r in am))
    ok("C2 LAST3's vol is Q8_CLAMPED(0.785f) = 201 (the clamp law, "
       "sfx.c:172-179 folded)", la and la[0]["volQ8"] == 201)
    ok("C3 NURSE2's vol is Q8(0.5f) = 128",
       all(r["volQ8"] == 128 for r in nu))

    # ---------- D. the adoor fallback literal ----------
    # WorldObject_Init(&g_WorldObject_Door, "DOOR_HID", 182.5247f, 0.0f,
    # -106.064f, ...) -> Q12() each (shared.h:458-461), the C s32-cast
    # truncation: int(f32(x) * 4096) — 747621 / 0 / -434438.
    import struct as _s

    def q12(x):
        return int(_s.unpack("<f", _s.pack("<f", x))[0] * 4096.0)

    ok("D1 the fallback ints are the EXACT truncation "
       "(182.5247->%d, -106.064->%d)" % (q12(182.5247), q12(-106.064)),
       q12(182.5247) == 747621 and q12(-106.064) == -434438
       and (6, 0, 1336, 747621, 0, -434438, 128, 0, 0, 0, 2, 0) in have)

    # ---------- E. the C consumer resolver law ----------
    dms = open(os.path.join(REPO, "src", "sh1_dms.c"),
               encoding="utf-8", errors="ignore").read()
    i = dms.index("static void sem_sfxpos_row_fire")
    fn = dms[i:dms.index("static void sem_sfxpos_fire")]
    ok("E1 the consumer dispatches on posSource (the 3-class law)",
       "r->posSource == 1" in fn and "r->posSource == 2" in fn)
    ok("E2 npcSlot resolves the LIVE DMS sample "
       "(dms_character_transform_get at the walk's timer)",
       "dms_character_transform_get(sp, srot, entry" in fn
       and "p->timerQ12" in fn)
    ok("E3 the slot's entry name comes from the armed dmsReads rows "
       "(the compiled twin of the engine's feed block)",
       "p->semDmsReads" in fn and "dr->npc != r->npcSlot" in fn)
    ok("E4 a failed npcSlot sample fires at the origin (the "
       "HERO-listener zero law, sh1_dms_sfx_listeners)",
       re.search(r"sx = sy = sz = 0\.0", fn) is not None)
    ok("E5 adoor samples the \"ADOOR\" entry with the Init-literal "
       "fallback (the engine reads g_WorldObject_Door.position which "
       "the FEED overwrote if a feed ran that tick)",
       '"ADOOR"' in fn and "r->xQ12 / 4096.0" in fn)
    ok("E6 the HERO listener + camera pair survive (the W155 law "
       "untouched)", '"HERO"' in fn and "sh1_dms_camera_targets" in fn)

    # ---------- F. the slot->entry law (dmsReads + the real rips) ----
    def dms_reads(name):
        return sem["drivers"][name].get("dmsReads", [])

    ok("F1 AMUSE1's dmsReads map npc 1 -> ICU (the feed block "
       "map6_s04_2.c:2705)",
       any(r["npc"] == 1 and r["name"] == "ICU" for r in
           dms_reads("AMUSE1")))
    ok("F2 LAST3's dmsReads map npc 1 -> DARIA "
       "(map7_s03_3.c:5201)",
       any(r["npc"] == 1 and r["name"] == "DARIA" for r in
           dms_reads("LAST3")))

    # the rip files: the entry names the consumer queries EXIST (the
    # DMS name field is 4 chars — dms_character_get_idx_by_name's
    # strncmp(name, ..., 4) law: "DARIA" matches "DARI", "ADOOR"
    # matches "ADOO")
    def dms_entry_names(path):
        b = open(path, "rb").read()
        chr_n = b[1]
        ce_off = int.from_bytes(b[24:28], "little")
        out = {}
        for k in range(chr_n):
            e = ce_off + 16 * k
            name = (b[e + 4:e + 8].decode("ascii", "ignore")
                    .strip("\x00 "))
            kfc = int.from_bytes(b[e:e + 2], "little", signed=True)
            out[name] = kfc
        return out

    for stem, entry in (("AMUSE1", "ICU"), ("NURSE2", "ADOO"),
                        ("LAST3", "DARI")):
        p = os.path.join(REPO, "input", "anim", stem + ".DMS")
        if not os.path.isfile(p):
            print("SKIP F3 %s: %s absent" % (stem, p))
            continue
        names = dms_entry_names(p)
        ok("F3 %s.DMS carries the %r entry with keyframes (the "
           "consumer's live sample resolves)" % (stem, entry.strip()),
           names.get(entry, -1) > 0, str(sorted(names.items())))

    print("-" * 70)
    if FAIL:
        print("GATE FAILED (%d failures)" % FAIL)
        for d in FAILS:
            print("  %s" % d)
        return 1
    print("ALL PASS — %d checks" % PASS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
