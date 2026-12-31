#!/usr/bin/env python3
"""w208_glassfx_test.py — W208 (GLASSFX) gate: THE GLASS-CRASH SFX FAMILY.

The salvage of the dead W207-glassfx agent's work: the named-const
positional Sfx_WithFlagsPlay sites (CAFE2's cafe-window glass crash, the
DRIVR clock twins, the AQSH1/HP1F03 doors), the EXACT Q12 truncation
(fixed_point.h:30-31 — (s32) cast, never round), the DRIVR cooldown
countdown, and the embed's sfxPoses field (the W164 arm-2 bed-row
suppression's own input — a no-op on main).

GATE LAYERS (zero-trust — every law re-derived live from the pinned
decomp checkout, never hardcoded from this branch's own claims):
  A. THE SOURCE LAW — every cite re-read live: the const decls, the
     calls, the cooldown idiom's own statement order, the counter-gated
     NOT-cooldown class (HSPTL2), the Q12 macro law, the BIN-only
     constants (the bytes read straight off the staged rip).
  B. THE JSON ROWS — tools/driver_semantics.json's sfxPoses for CAFE2 /
     DRIVR / AQSH1 / HP1F03 == the live-derived values, EXACT Q12 ints,
     intervalQ12/phaseQ12 on the cooldown rows, posSource on the
     named-const rows.
  C. THE COMPILED TABLE — src/sh1_dms_dr_tab.h's k_semCSfxPos rows (the
     struct carries intervalQ12/phaseQ12; the 38 rows carry the four
     new families + the truncation-fixed once-rows).
  D. THE EMBED — glb_dms_embed.py's semantics_fields emits sfxPoses (the
     unit check on the live JSON), the family census names it, and the
     consumer (sh1_audio.c cs_walk_covered_ids) reads it. The REAL
     room-GLB re-embed E2E runs on a temp COPY of the staged HP0202
     fixture (BIN md5 + the W106 audio block untouched + idempotence);
     SKIPs loudly when the corpus fixture is absent.
  E. THE WIRING — sh1_dms.c: sem_sfxpos_row_fire/sem_sfxpos_tick, the
     entry-fire skip for intervalQ12 > 0, the per-tick call in the walk,
     the accumulator resets on BOTH load routes.
  F. REGEN IDEMPOTENCE — both generators regenerate byte-identically
     and == the committed artifacts.
  G. THE E2E (the standalone walks — no GLB needed): DRIVR's cooldown
     cadence measured at four durations (0 fires at 0.35 s — the 0.3 s
     phase, NEVER at the entry; 2 at 1.9 s; 3 at 3.8 s; the 1655 once) and
     HP1F03's BIN-read door rows at steps 0/32/34. G3: the DOUBLE-FIRE
     SUPPRESSION E2E on the re-embedded HP0202 room GLB (D6's copy): the
     three bed rows 1310/1309/1310 must read 'suppressed — the W122 walk
     fires the same site' (on pristine main the same re-embedded GLB
     shows ZERO suppressions — the W123 double-fire class, measured
     live both ways).

CONTROL (pristine main): B/C/D/E/G FAIL (the family is new on this
branch); A/F PASS (the laws/idempotence hold there too — A is the
decomp's own truth).
Usage: python3 -I tools/tests/w208_glassfx_test.py
"""
import importlib.util
import json
import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DECOMP = os.environ.get(
    "SH1_DECOMP",
    "/home/z/my-project/repos/silent-hill-decomp")
RIP = os.environ.get(
    "SH1_ASSETS", "/home/z/my-project/sh1_assets")
BIN = os.environ.get("FOG_POC_BIN", os.path.join(REPO, "fog_poc"))
FAILURES = []
# D6 -> G3 hand-off: the re-embedded HP0202 copy + its temp dir (the
# suppression E2E re-runs the walk on the SAME re-embedded GLB; the dir
# lives until the process exits — the fixture is a copy, never the
# shared corpus original)
G3_GLB = [None]
G3_TMPD = [None]


def ok(cond, label, detail=""):
    print("%s %s%s" % ("PASS" if cond else "FAIL", label,
                      (" — " + detail) if detail else ""))
    if not cond:
        FAILURES.append(label)
    return cond


def rd(*p):
    return open(os.path.join(DECOMP, *p), encoding="utf-8",
                errors="replace").read()


def q12(v):
    """the engine's Q12 macro: fixed_point.h:30-31 TO_FIXED = the f32
    literal * (1 << 12), then the s32 cast TRUNCATES toward zero."""
    f = struct.unpack("f", struct.pack("f", v))[0]
    return int(f * 4096.0)


# ---------- A. the source law, live ----------
def layer_a():
    print("== A. the source law (every cite re-read live) ==")
    if not os.path.isdir(DECOMP):
        print("SKIP — no decomp at %s" % DECOMP)
        return
    # A1: CAFE2's glass pair — the consts + the calls
    t = rd("src/maps/map0_s01/map0_s01_events.c")
    lines = t.splitlines()
    ok(len(lines) > 575 and re.match(
        r"const VECTOR3 D_800CCA34 = \{ Q12\(0\.8f\), Q12\(-1\.8f\), "
        r"Q12\(267\.7f\) \};", lines[571].strip()) is not None,
       "A1a D_800CCA34 const decl at map0_s01_events.c:572",
       lines[571].strip() if len(lines) > 571 else "file short")
    ok(re.match(
        r"const VECTOR3 D_800CCA58 = \{ Q12\(0\.8f\), Q12\(-1\.8f\), "
        r"Q12\(264\.1f\) \};", lines[574].strip()) is not None,
       "A1b D_800CCA58 const decl at map0_s01_events.c:575")
    ok("Sfx_WithFlagsPlay(Sfx_Unk1373, &D_800CCA34, Q8(0.5f), "
       "SfxFlag_None);" in lines[688],
       "A1c the 1373 call at map0_s01_events.c:689")
    ok("Sfx_WithFlagsPlay(Sfx_Unk1374, &D_800CCA58, Q8(0.5f), "
       "SfxFlag_None);" in lines[701] and
       "Sfx_WithFlagsPlay(Sfx_Unk1375, &D_800CCA58, Q8(0.5f), "
       "SfxFlag_None);" in lines[702],
       "A1d the 1374/1375 calls at map0_s01_events.c:702/:703")
    # A2: the DRIVR clock twins — the decls, the seed, the countdown law
    t7 = rd("src/maps/map7_s01/map7_s01_2.c")
    l7 = t7.splitlines()
    ok("static const VECTOR3 SFX_POS_0 = { Q12(-63.2f), Q12(-1.45f), "
       "Q12(-139.05f) };" in l7[1662] and
       "static const VECTOR3 SFX_POS_1 = { Q12(-62.9f), Q12(0.0f), "
       "Q12(-139.1f) };" in l7[1663],
       "A2a the SFX_POS_0/1 decls at map7_s01_2.c:1663/:1664")
    ok("D_800E1690.field_2 = Q12(0.3f);" in l7[1681],
       "A2b the case-0 seed at map7_s01_2.c:1682")
    ok("var_s0 = &D_800E1690.field_2;" in l7[1690] and
       "if (*var_s0 == 0)" in l7[1691] and
       "Sfx_WithFlagsPlay(Sfx_Unk1656, &SFX_POS_0, Q8(0.5f), "
       "SfxFlag_None);" in l7[1693] and
       "*var_s0 = Q12(1.2f);" in l7[1694] and
       "*var_s0 -= g_DeltaTime;" in l7[1698] and
       "*var_s0 = 0;" in l7[1701],
       "A2c the countdown law verbatim at map7_s01_2.c:1691-1702 "
       "(fire-on-zero-read + the Q12(1.2f) re-arm + the decrement "
       "sequence + the < 0 clamp)")
    t72 = rd("src/maps/map7_s02/map7_s02_2.c")
    l72 = t72.splitlines()
    ok("static const VECTOR3 SFX_POS_0 = { Q12(-63.2f), Q12(-1.45f), "
       "Q12(-139.05f) };" in l72[2748] and
       "static const VECTOR3 SFX_POS_1 = { Q12(-62.9f), Q12(0.0f), "
       "Q12(-139.1f) };" in l72[2749],
       "A2d the map7_s02 twin decls at map7_s02_2.c:2749/:2750")
    ok("D_800EA494.field_2 = Q12(0.3f);" in l72[2767] and
       "var_s0 = &D_800EA494.field_2;" in l72[2776] and
       "if (*var_s0 == 0)" in l72[2777] and
       "*var_s0 = Q12(1.2f);" in l72[2780] and
       "*var_s0 -= g_DeltaTime;" in l72[2784],
       "A2e the map7_s02 twin seed+countdown at :2768/:2777-2785")
    # A3: AQSH1's soundPos macro
    t4 = rd("src/maps/map4_s01/map4_s01_2.c")
    l4 = t4.splitlines()
    ok("#define soundPos Q12_VECTOR3(182.0f, -1.2f, 58.9f)"
       in l4[350],
       "A3a the soundPos macro at map4_s01_2.c:351")
    ok("Sfx_WithFlagsPlay(Sfx_DoorOpen0, &soundPos, Q8(0.5f), "
       "SfxFlag_None);" in l4[407] and
       "Sfx_WithFlagsPlay(Sfx_DoorClose0, &soundPos, Q8(0.5f), "
       "SfxFlag_None);" in l4[416],
       "A3b the AQSH1 door calls at map4_s01_2.c:408/:417")
    # A4: HP1F03's BIN-only const
    h = rd("include/maps/map3/map3_s00.h")
    ok("extern VECTOR3 D_800D2530;" in h.splitlines()[37],
       "A4a the extern at include/maps/map3/map3_s00.h:38")
    t3 = rd("src/maps/map3_s00/map3_s00_2.c")
    l3 = t3.splitlines()
    ok("Sfx_WithFlagsPlay(Sfx_DoorOpen0, &D_800D2530, Q8(0.5f), "
       "SfxFlag_None);" in l3[411] and
       "Sfx_WithFlagsPlay(Sfx_DoorClose0, &D_800D2530, Q8(0.5f), "
       "SfxFlag_None);" in l3[419],
       "A4b the HP1F03 door calls at map3_s00_2.c:412/:420")
    # A5: the glass-event extern (the mechanism's second carrier)
    h7 = rd("include/maps/map7/map7_s01.h")
    ok("extern VECTOR3 D_800E1504;" in h7.splitlines()[54],
       "A5a the glass-event extern at include/maps/map7/map7_s01.h:55")
    ok("Sfx_WithFlagsPlay(Sfx_Unk1660, &D_800E1504, Q8(0.5f), "
       "SfxFlag_None);" in l7[906],
       "A5b the glass-event call at map7_s01_2.c:907 (func_800D8FF8 — "
       "NOT a corpus driver: the FILE_TIM_GLASS_TIM read, no DMS)")
    # A6: the Q12 truncation law
    fp = rd("include/bodyprog/math/fixed_point.h")
    ok(re.search(r"#define TO_FIXED\(x, shift\) \\\n"
                 r"    \(s32\)\(\(x\) \* \(1 << \(shift\)\)\)", fp)
       is not None,
       "A6a TO_FIXED = the (s32) cast (fixed_point.h:30-31)")
    ok(q12(0.8) == 3276 and q12(0.3) == 1228 and q12(1.2) == 4915
       and q12(-1.45) == -5939 and q12(-139.05) == -569548
       and q12(58.9) == 241254 and q12(101.706) == 416587,
       "A6b the C-cast truncation (Q12(0.8f)=3276, NOT round()=3277)")
    # A7: HSPTL2's counter-gated doors — the NOT-cooldown class
    t36 = rd("src/maps/map3_s06/map3_s06_2.c")
    l36 = t36.splitlines()
    ok("if (D_800D2738 == 0 && !(g_SysWork.sysStateStepData[0] <= "
       "Q12(0.3f)))" in t36 and
       "Sfx_WithFlagsPlay(Sfx_DoorOpen0, &D_800D26F8," in l36[202],
       "A7 the HSPTL2 counter gates at map3_s06_2.c:197-210 (the fires "
       "land 0.3/1.6/0.6 s INTO the case on the D_800D2738 counter — "
       "NOT the cooldown idiom; skipped, left to the W106 bed rows)")
    # A8: the BIN-only bytes, read live off the staged rip
    if os.path.isfile(os.path.join(RIP, "MAP3_S00.BIN")):
        b = open(os.path.join(RIP, "MAP3_S00.BIN"), "rb").read()
        got = struct.unpack_from("<iii", b, 0x800D2530 - 0x800C9578)
        ok(got == (q12(94.6), q12(-1.2), q12(101.5)),
           "A8a MAP3_S00.BIN:0x8FB8 (VA 0x800D2530 - the W120 base) == "
           "Q12-trunc (94.6, -1.2, 101.5) = %s" % (got,))
    else:
        print("SKIP A8a — no MAP3_S00.BIN under %s" % RIP)
    if os.path.isfile(os.path.join(RIP, "MAP7_S01.BIN")):
        b = open(os.path.join(RIP, "MAP7_S01.BIN"), "rb").read()
        got = struct.unpack_from("<iii", b, 0x800E1504 - 0x800C9578)
        ok(len(got) == 3 and all(v != 0 for v in got),
           "A8b MAP7_S01.BIN:0x17F8C (VA 0x800E1504) reads a live "
           "nonzero VECTOR3 = %s (the glass-event's own position)" % (got,))
    else:
        print("SKIP A8b — no MAP7_S01.BIN under %s" % RIP)


# ---------- B. the JSON rows ----------
def layer_b():
    print("== B. the JSON rows (tools/driver_semantics.json) ==")
    sem = json.load(open(os.path.join(REPO, "tools",
                                      "driver_semantics.json")))
    drv = sem["drivers"]

    def rows(name):
        return {(r["step"], r["sfxId"]): r
                for r in drv[name].get("sfxPoses", [])}

    # B1: CAFE2's glass pair — the EXACT Q12 ints off the const decls
    c2 = rows("CAFE2")
    ok(c2.get((15, 1373), {}).get("xQ12") == q12(0.8) and
       c2.get((15, 1373), {}).get("yQ12") == q12(-1.8) and
       c2.get((15, 1373), {}).get("zQ12") == q12(267.7) and
       c2.get((15, 1373), {}).get("volQ8") == 128,
       "B1a CAFE2 step 15: 1373 @ D_800CCA34 (%d, %d, %d)"
       % (q12(0.8), q12(-1.8), q12(267.7)),
       str(c2.get((15, 1373))))
    for st, sid in ((17, 1374), (17, 1375)):
        ok(c2.get((st, sid), {}).get("xQ12") == q12(0.8) and
           c2.get((st, sid), {}).get("yQ12") == q12(-1.8) and
           c2.get((st, sid), {}).get("zQ12") == q12(264.1),
           "B1b CAFE2 step 17: %d @ D_800CCA58" % sid)
    ok(all("map0_s01_events.c:57" in r.get("posSource", "")
           for r in c2.values()),
       "B1c the posSource cites the const initializer decls")
    # B2: the DRIVR clock twins — the cooldown fields
    dv = drv["DRIVR"].get("sfxPoses", [])
    cd = [r for r in dv if r["sfxId"] == 1656]
    ok(len(cd) == 4, "B2a the twins' four 1656 rows (2 x map7_s01+map7_s02)",
       str(len(cd)))
    ok(all(r.get("intervalQ12") == q12(1.2) and
           r.get("phaseQ12") == q12(0.3) and
           r.get("repeat") == "cooldown" for r in cd),
       "B2b every 1656 row: intervalQ12 %d + phaseQ12 %d (the Q12(1.2f) "
       "re-arm + the Q12(0.3f) seed)" % (q12(1.2), q12(0.3)))
    ok(all(r.get("xQ12") == q12(-63.2) and r.get("yQ12") == q12(-1.45)
           and r.get("zQ12") == q12(-139.05) for r in cd),
       "B2c the clock position @ SFX_POS_0")
    c55 = [r for r in dv if r["sfxId"] == 1655]
    ok(len(c55) == 2 and all(
        r.get("step") == 3 and r.get("xQ12") == q12(-62.9) and
        r.get("yQ12") == 0 and r.get("zQ12") == q12(-139.1) and
        not r.get("intervalQ12") for r in c55),
       "B2d the twins' 1655 rows @ SFX_POS_1 step 3 (the once form)")
    ok(any("map7_s01_2.c:1694" in r["cite"] for r in cd) and
       any("map7_s02_2.c:2780" in r["cite"] for r in cd),
       "B2e both twins swept (the cite pairs)")
    # B3: AQSH1's doors
    aq = rows("AQSH1")
    ok(aq.get((4, 1309), {}).get("xQ12") == q12(182.0) and
       aq.get((4, 1309), {}).get("yQ12") == q12(-1.2) and
       aq.get((4, 1309), {}).get("zQ12") == q12(58.9) and
       aq.get((6, 1310), {}).get("xQ12") == q12(182.0),
       "B3 AQSH1 steps 4/6: 1309/1310 @ the soundPos macro (182, -1.2, "
       "58.9)")
    # B4: HP1F03's BIN-read doors
    hp = rows("HP1F03")
    ok(hp.get((32, 1309), {}).get("xQ12") == q12(94.6) and
       hp.get((32, 1309), {}).get("yQ12") == q12(-1.2) and
       hp.get((32, 1309), {}).get("zQ12") == q12(101.5) and
       hp.get((34, 1310), {}).get("xQ12") == q12(94.6),
       "B4a HP1F03 steps 32/34: 1309/1310 @ the BIN-read D_800D2530")
    ok("MAP3_S00.BIN:0x8FB8" in hp.get((32, 1309), {}).get("posSource", ""),
       "B4b the posSource cites the overlay-BIN read (the W120 law)")
    # B5: the truncation fix on the pre-existing W155 rows
    cafe = rows("CAFE")
    ok(cafe.get((47, 1357), {}).get("xQ12") == 3276,
       "B5a CAFE 1357's xQ12 == 3276 (the truncation fix; round() was "
       "3277)", str(cafe.get((47, 1357))))
    ok(rows("GARAGE1").get((0, 1597), {}).get("xQ12") == 416587 and
       rows("GARAGE1").get((13, 1595), {}).get("zQ12") == 72089 and
       rows("KITCHEN1").get((0, 1667), {}).get("xQ12") == 86425 and
       rows("LOCKER").get((8, 1436), {}).get("xQ12") == -240844 and
       rows("SIP").get((15, 1604), {}).get("xQ12") == -87244,
       "B5b the once-rows all carry the EXACT trunc ints "
       "(416587/72089/86425/-240844/-87244)")


# ---------- C. the compiled table ----------
def layer_c():
    print("== C. the compiled table (src/sh1_dms_dr_tab.h) ==")
    drt = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"),
               encoding="utf-8", errors="ignore").read()
    ok("int16_t intervalQ12, phaseQ12; int8_t posSource, npcSlot; }"
       " Sh1SemCSfxPos;" in drt,
       "C1 the Sh1SemCSfxPos struct carries intervalQ12/phaseQ12 "
       "(+ the W218 posSource/npcSlot dynamic class)")
    seg = drt[drt.index("k_semCSfxPos[]"):drt.index("k_semCAnimFlags[]")]
    rows = [tuple(int(v) for v in
                  m.group(1).replace(" ", "").split(","))
            for m in re.finditer(r"\{([^{}]*)\}", seg)]
    ok(len(rows) == 43, "C2 43 sfxPos rows (main 28; W208 38; W218 +5 "
       "dynamic)", str(len(rows)))
    have = set(rows)
    ok((15, 0, 1373, q12(0.8), q12(-1.8), q12(267.7), 128, 0, 0, 0, 0, 0)
       in have and
       (17, 0, 1374, q12(0.8), q12(-1.8), q12(264.1), 128, 0, 0, 0, 0, 0)
       in have and
       (17, 0, 1375, q12(0.8), q12(-1.8), q12(264.1), 128, 0, 0, 0, 0, 0)
       in have, "C3 CAFE2's glass pair rows")
    ok((1, 0, 1656, q12(-63.2), q12(-1.45), q12(-139.05), 128, 0,
        q12(1.2), q12(0.3), 0, 0) in have and
       (2, 0, 1656, q12(-63.2), q12(-1.45), q12(-139.05), 128, 0,
        q12(1.2), q12(0.3), 0, 0) in have,
       "C4 the DRIVR cooldown rows (interval %d / phase %d)"
       % (q12(1.2), q12(0.3)))
    ok((3, 0, 1655, q12(-62.9), 0, q12(-139.1), 128, 0, 0, 0, 0, 0) in have,
       "C5 the DRIVR 1655 row (the twins dedupe — the identical "
       "map7_s02 rows collapse)")
    ok((4, 0, 1309, q12(182.0), q12(-1.2), q12(58.9), 128, 0, 0, 0, 0, 0)
       in have and
       (6, 0, 1310, q12(182.0), q12(-1.2), q12(58.9), 128, 0, 0, 0, 0, 0)
       in have, "C6 the AQSH1 soundPos rows")
    ok((32, 0, 1309, q12(94.6), q12(-1.2), q12(101.5), 128, 0, 0, 0, 0, 0)
       in have and
       (34, 0, 1310, q12(94.6), q12(-1.2), q12(101.5), 128, 0, 0, 0, 0, 0)
       in have, "C7 the HP1F03 BIN-read door rows (steps 32/34)")
    ok((47, 0, 1357, 3276, -4915, 1103872, 128, 0, 0, 0, 0, 0) in have,
       "C8 the truncation fix landed in the table (1357 x 3276)")


# ---------- D. the embed ----------
def layer_d():
    print("== D. the embed (the writer + the census + the consumer) ==")
    emb = open(os.path.join(REPO, "tools", "glb_dms_embed.py"),
               encoding="utf-8", errors="ignore").read()
    ok('"sfxPoses": [dict(s) for s in entry.get("sfxPoses", [])],'
       in emb, "D1 the embed writer carries sfxPoses (semantics_fields)")
    ok('"sfxPoses"' in emb[emb.index("def family_census"):],
       "D2 the family census names sfxPoses (the completeness check)")
    aud = open(os.path.join(REPO, "src", "sh1_audio.c"),
               encoding="utf-8", errors="ignore").read()
    i = aud.index("cs_walk_covered_ids")
    ok('jarr(drv, "sfxPoses")' in aud[i:],
       "D3 the W164 arm-2 collector reads the embed's sfxPoses "
       "(cs_walk_covered_ids, sh1_audio.c)")
    # the unit check: the writer emits the family for a real entry
    spec = importlib.util.spec_from_file_location(
        "glb_dms_embed", os.path.join(REPO, "tools", "glb_dms_embed.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sem = json.load(open(os.path.join(REPO, "tools",
                                      "driver_semantics.json")))
    for name, want in (("CAFE2", 3), ("DRIVR", 6), ("AQSH1", 2),
                       ("HP1F03", 3)):
        fields = mod.semantics_fields(name, sem)
        got = fields.get("sfxPoses") if fields else None
        ok(isinstance(got, list) and len(got) == want,
           "D4 semantics_fields(%s) emits %d sfxPoses rows" % (name, want),
           str(len(got)) if isinstance(got, list) else "absent")
    drv = mod.semantics_fields("DRIVR", sem)
    ok(isinstance(drv.get("sfxPoses"), list) and all(
        "intervalQ12" in r and "phaseQ12" in r
        for r in drv["sfxPoses"] if r.get("sfxId") == 1656),
       "D5 the embed's cooldown rows keep the interval/phase fields (the "
       "suppression twin-fire data rides the same rows)")
    # D6: the REAL re-embed E2E — HP0202.glb (the HP1F03+HSPTL2 room) is
    # staged at the corpus root. The embed must (a) land the sfxPoses
    # rows in the driver block, (b) leave the BIN chunk + the W106 audio
    # block (SH1X.audio.cutscenes — a DIFFERENT subtree the embed never
    # touches) byte-intact, (c) be idempotent. A temp COPY: the shared
    # corpus fixture is never written (other agents read it).
    src_glb = None
    for c in ("/home/z/my-project/work/corpus/glbs_all/HP0202.glb",):
        if os.path.isfile(c):
            src_glb = c
            break
    if not src_glb:
        print("SKIP D6 — the real room-GLB re-embed (the HP0202 fixture "
              "is absent): the writer+consumer levels D1-D5 still gate. "
              "The E2E legs below (G3) need it too.")
        return

    def glb_json_bytes(path):
        data = open(path, "rb").read()
        jl = struct.unpack("<I", data[12:16])[0]
        jchunk = data[20:20 + jl]
        # BIN chunk: header 12 + 8 + jl + 8
        bl = struct.unpack("<I", data[20 + jl:24 + jl])[0]
        bchunk = data[28 + jl:28 + jl + bl]
        return jchunk, bchunk

    td = tempfile.mkdtemp(prefix="w208_hp0202_")
    dst = os.path.join(td, "HP0202.glb")
    shutil.copyfile(src_glb, dst)
    jb0, bb0 = glb_json_bytes(dst)
    r = subprocess.run(
        [sys.executable, "-I", os.path.join(REPO, "tools",
                                            "glb_dms_embed.py"),
         "--glb-dir", td, "--rooms", "HP0202"],
        capture_output=True, text=True, timeout=300)
    if not ok(r.returncode == 0, "D6a the re-embed run exits 0",
              r.stderr[-200:] if r.returncode else ""):
        return
    jb1, bb1 = glb_json_bytes(dst)
    ok(hashlib.md5(bb1).hexdigest() == hashlib.md5(bb0).hexdigest(),
       "D6b the BIN chunk is byte-identical (md5) across the embed")
    js = json.loads(jb1.rstrip(b" "))
    drv = (js["scenes"][0]["extras"]["SH1X"]["cutscenes"]
           ["HP1F03"]["driver"])
    sp = drv.get("sfxPoses")
    ok(isinstance(sp, list) and len(sp) == 3,
       "D6c HP1F03's embedded driver carries the 3 sfxPoses rows",
       str(len(sp)) if isinstance(sp, list) else "absent")
    if isinstance(sp, list):
        ok({(r_.get("step"), r_.get("sfxId")) for r_ in sp} ==
           {(0, 1310), (32, 1309), (34, 1310)},
           "D6d the embedded rows: step 0 1310 + the BIN-read door pair")
    aud = (js["scenes"][0]["extras"]["SH1X"]["audio"]["cutscenes"]
           ["HP1F03"])
    ok(len(aud.get("bed", [])) == 3,
       "D6e the W106 audio block survives the embed (the separate "
       "SH1X.audio subtree — 3 bed rows intact)")
    size1 = os.path.getsize(dst)
    r2 = subprocess.run(
        [sys.executable, "-I", os.path.join(REPO, "tools",
                                            "glb_dms_embed.py"),
         "--glb-dir", td, "--rooms", "HP0202"],
        capture_output=True, text=True, timeout=300)
    ok(r2.returncode == 0 and os.path.getsize(dst) == size1,
       "D6f the second embed is idempotent (no further write)")
    # stash the re-embedded GLB for G3's suppression run
    G3_GLB[0] = dst
    G3_TMPD[0] = td


# ---------- E. the wiring ----------
def layer_e():
    print("== E. the runtime wiring (src/sh1_dms.c) ==")
    dms = open(os.path.join(REPO, "src", "sh1_dms.c"),
               encoding="utf-8", errors="ignore").read()
    ok("static void sem_sfxpos_row_fire(Sh1DmsPlayer *p, const "
       "Sh1SemCSfxPos *r," in dms,
       "E1 the shared row fire (sem_sfxpos_row_fire)")
    ok("static void sem_sfxpos_tick(Sh1DmsPlayer *p, int step, "
       "double dt) {" in dms,
       "E2 the cooldown tick (sem_sfxpos_tick)")
    ok("if (r->intervalQ12 > 0) continue;\n        "
       "sem_sfxpos_row_fire(p, r, step);" in dms,
       "E3 the entry fire skips the cooldown rows (never at the entry)")
    ok("sem_sfxpos_tick(p, step, dt);" in dms and
       dms.index("sem_sfxpos_tick(p, step, dt);") >
       dms.index("sem_blood_tick(p, step, dt);"),
       "E4 the tick is wired in the walk's per-tick slot (after the "
       "blood tick — the engine's own after-the-timer-advance order)")
    i_tick = dms.find("static void sem_sfxpos_tick")
    ok(i_tick >= 0 and "acc == 0" in dms[i_tick:i_tick + 2000]
       and "acc = row->intervalQ12;" in dms,
       "E5 the engine's own tick order (fire-on-zero-read, THEN re-arm)")
    ok(dms.count("p->semSfxPosAccArmed = 0;") == 2,
       "E6 the accumulator re-arms on BOTH load routes (the GLB embed "
       "loader + sh1_dms_sem_reset — the compiled/attach route; the "
       "WIP missed the second)")


# ---------- F. regen idempotence ----------
def layer_f():
    print("== F. regen idempotence ==")
    gen = os.path.join(REPO, "tools", "gen_driver_semantics.py")
    if not (os.path.isdir(DECOMP) and os.path.isdir(RIP)):
        print("SKIP — needs the decomp + the rip root")
        return
    with tempfile.TemporaryDirectory() as td:
        outs = []
        for k in range(2):
            o = os.path.join(td, "ds%d.json" % k)
            r = subprocess.run(
                [sys.executable, "-I", gen, "--decomp", DECOMP,
                 "--rip-root", RIP, "--out", o],
                capture_output=True, text=True, timeout=1800)
            if not ok(r.returncode == 0, "F%d the regen run" % (k + 1),
                      r.stderr[-200:] if r.returncode else ""):
                return
            outs.append(open(o, "rb").read())
    norm = lambda b: re.sub(b'"(decomp|ripRoot)": "[^"]*"',
                           b'"\\1": <path>', b)
    ok(norm(outs[0]) == norm(outs[1]),
       "F3 the regen is idempotent (byte-equal, path-normalized)")
    committed = open(os.path.join(REPO, "tools",
                                   "driver_semantics.json"), "rb").read()
    ok(norm(outs[0]) == norm(committed),
       "F4 the committed JSON == the fresh regen (no drift)")
    gen2 = os.path.join(REPO, "tools", "gen_cutscene_drivers.py")
    with tempfile.TemporaryDirectory() as td:
        # the compiled-header generator writes straight to DST; the
        # round-trip: copy the committed header, run twice, compare
        hdr = os.path.join(REPO, "src", "sh1_dms_dr_tab.h")
        before = open(hdr, "rb").read()
        for k in range(2):
            r = subprocess.run([sys.executable, "-I", gen2],
                               capture_output=True, text=True,
                               cwd=REPO, timeout=600)
            if not ok(r.returncode == 0, "F5 the dr_tab regen run",
                      r.stderr[-200:] if r.returncode else ""):
                return
            after = open(hdr, "rb").read()
            if not ok(after == before,
                      "F%d the dr_tab regen %d == the committed bytes"
                      % (6 + k, k + 1)):
                return


# ---------- G. the E2E (the standalone walks) ----------
def _walk(name, dur, cs="DRIVR"):
    if not os.path.isfile(BIN):
        return None
    env = dict(os.environ, FOGPOC_CUTTRACE="1")
    r = subprocess.run(
        [BIN, "--cutscene", cs, "--input", os.path.join(REPO, "input"),
         "--duration", str(dur), "--shot",
         "t=%s,file=/dev/null" % dur],
        cwd=REPO, env=env, capture_output=True, text=True, timeout=300)
    return (r.stdout or "") + (r.stderr or "")


def layer_g():
    print("== G. the E2E (the standalone walks — no GLB needed) ==")
    if not os.path.isfile(BIN):
        print("SKIP — build ./fog_poc first")
        return
    # G1: the DRIVR cooldown cadence — the phase law (no fire at the
    # entry), the 1.2 s interval, the 1655 once-fire at step 3
    out035 = _walk("DRIVR", 0.35)
    if out035 is None:
        print("SKIP — the walk failed to run")
        return
    n035 = out035.count("Sfx_WithFlagsPlay(1656")
    ok(n035 == 0,
       "G1a no 1656 at t=0.35 s (the Q12(0.3f) phase — the fire-at-entry "
       "form would have fired)", str(n035))
    out19 = _walk("DRIVR", 1.9)
    n19 = out19.count("Sfx_WithFlagsPlay(1656")
    ok(n19 == 2, "G1b two 1656 fires at t=1.9 s (0.3 s phase + the "
       "1.2 s re-arm: ~0.37, ~1.6)", str(n19))
    out38 = _walk("DRIVR", 3.8)
    n38 = out38.count("Sfx_WithFlagsPlay(1656")
    n55 = out38.count("Sfx_WithFlagsPlay(1655")
    ok(n38 == 3 and n55 == 1,
       "G1c three 1656 + one 1655 at t=3.8 s (the clock's full window "
       "0.37/1.6/2.8 + the step-3 chime)", "1656x%d 1655x%d" % (n38, n55))
    m = re.search(r"step 1: Sfx_WithFlagsPlay\(1656, "
                  r"Q12_VECTOR3\(([-0-9.]+), ([-0-9.]+), ([-0-9.]+)\)",
                  out38)
    ok(m is not None and abs(float(m.group(1)) + 63.2) < 0.01 and
       abs(float(m.group(2)) + 1.45) < 0.01 and
       abs(float(m.group(3)) + 139.05) < 0.01,
       "G1d the fire position == SFX_POS_0 (-63.2, -1.45, -139.05)")
    # G2: HP1F03's BIN-read doors — the walk reaches steps 32/34
    out = _walk("HP1F03", 300.0, cs="HP1F03")
    if out is None:
        print("SKIP G2 — the walk failed to run")
        return
    m32 = re.search(r"step 32: Sfx_WithFlagsPlay\(1309, "
                    r"Q12_VECTOR3\(([-0-9.]+), ([-0-9.]+), ([-0-9.]+)\)",
                    out)
    m34 = re.search(r"step 34: Sfx_WithFlagsPlay\(1310, "
                   r"Q12_VECTOR3\(([-0-9.]+), ([-0-9.]+), ([-0-9.]+)\)",
                   out)
    ok(m32 is not None and m34 is not None,
       "G2a the BIN-read door rows fire at steps 32/34")
    if m32:
        ok(abs(float(m32.group(1)) - 94.6) < 0.01 and
           abs(float(m32.group(2)) + 1.2) < 0.01 and
           abs(float(m32.group(3)) - 101.5) < 0.01,
           "G2b the D_800D2530 position (94.6, -1.2, 101.5) — the "
           "MAP3_S00.BIN bytes the decomp sources never carry")

    # G3: THE DOUBLE-FIRE SUPPRESSION E2E — the re-embedded HP0202 copy
    # from D6 (the room's W106 audio bed carries 1310@0.0 / 1309@243.2 /
    # 1310@244.4 — the SAME driver sites the walk now owns). On THIS
    # branch the embed carries sfxPoses, cs_walk_covered_ids collects
    # {1310, 1309}, and every bed twin prints the W134-A9 suppression;
    # on pristine main the same GLB shows ZERO suppressions (the embed
    # field is absent — the collector finds nothing, the bed fires
    # BESIDE the walk: the W123 double-fire class, the measured delta).
    if not G3_GLB[0]:
        print("SKIP G3 — the double-fire suppression E2E (needs the "
              "HP0202 fixture — D6 skipped)")
        return
    env3 = dict(os.environ, FOGPOC_VERBOSE="1", FOGPOC_CUTTRACE="1")
    r3 = subprocess.run(
        [BIN, "--glb", G3_GLB[0], "--cutscene", "HP1F03",
         "--duration", "300", "--shot", "t=300,file=/dev/null"],
        cwd=REPO, env=env3, capture_output=True, text=True, timeout=300)
    out3 = (r3.stdout or "") + (r3.stderr or "")
    sup1310 = out3.count("cutscene bed row sfxId 1310 (Sfx_DoorClose0) "
                         "suppressed")
    sup1309 = out3.count("cutscene bed row sfxId 1309 (Sfx_DoorOpen0) "
                         "suppressed")
    ok(r3.returncode == 0 and sup1310 == 2 and sup1309 == 1,
       "G3a all three bed twins suppressed (2x1310 + 1x1309 — the walk "
       "is the sole firer)",
       "rc=%d 1310x%d 1309x%d" % (r3.returncode, sup1310, sup1309))
    walk1310 = out3.count("step 0: Sfx_WithFlagsPlay(1310")
    walk1309 = out3.count("step 32: Sfx_WithFlagsPlay(1309")
    ok(walk1310 == 1 and walk1309 == 1,
       "G3b the walk fires each site ONCE (step 0 1310 + step 32 1309)",
       "step0=%d step32=%d" % (walk1310, walk1309))


def main():
    print("W208 GLASSFX gate — decomp=%s rip=%s" % (DECOMP, RIP))
    layer_a()
    layer_b()
    layer_c()
    layer_d()
    layer_e()
    layer_f()
    layer_g()
    print("\n%s (%d failures)" % ("GATE PASSED" if not FAILURES else
                                  "GATE FAILED", len(FAILURES)))
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
