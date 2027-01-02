#!/usr/bin/env python3
"""w231_sfx_falloff_test.py — W231: the per-tick Sfx_WithFalloffAndPitchPlay
falloff-law stream (the sfxFalloffLoops row class + AMUSE1's 1624 voice).

THE ENGINE LAW (decomp-verified, every cite live):
  sfx.c:240-248  AttenuationCalc(vol, pos, falloff) = (vol * dist) / falloff,
                 dist = |PLAYER_CHARA().position - pos| Q12
                 (Math_Vector3MagCalcSafe, math.h:215-216:
                 Q6_TO_Q12(SquareRoot0(SQUARE(Q12_TO_Q6(x)) + ...))).
  sfx.c:250-296  Sfx_WithFalloffAndPitchPlay: NEVER plays — the adjVol
                 ladder (:268-293: vol clamped to Q8_CLAMPED(1.0)=255
                 (CLAMP(Q8(x),0,Q8(1.0f)-1), fixed_point.h:295-305 — the
                 W222-A3 correction of the W231 text's 256 misread);
                 unkVol = vol-255; the (atten0-unkVol)>=255 || >=0 gate;
                 atten2 = atten0-unkVol; adjVol = 255 if atten2>=255 else
                 atten1 = (u8)(atten0-(vol+1)) — THE u8 WRAP IS THE LAW;
                 255 = the FULL ATTENUATION (sd_call.c:551-552), 256
                 would re-cast (u8)0 = FULL — the flipped far field)
                 then ONLY Sd_SfxAttributesUpdate(sfxId, balance, adjVol,
                 pitch) (:295).
  sd_call.c:502-592  Sd_SfxAttributesUpdate: the no-op-when-not-playing
                 return (:540-543), convertedVol = volumeLeft -
                 (volumeLeft*vol)/255 (:551-552), attr.pitch (mask 0x1F).
  map6_s04_2.c   AMUSE1 (func_800E3244): case 8 keys 1625+1624 ON
                 (:2526-2527, the sfxPoses rows — already on main) and
                 falls into case 9 THE SAME TICK (:2529, no break); the
                 per-tick falloff calls at cases 9/11/13 (:2533/:2548/
                 :2561, &NPC_CHARA(1).position = the "ICU" DMS feed
                 :2704, vol 32, falloff Q12(16.0f), pitch 0); the case-13
                 window `if (g_Cutscene_Timer < Q12(202.0f))` (:2559)
                 with the else-side Sd_SfxStop (:2565, the W159-F2 row).
  evidence/w182s1/eng_out/AMUSE1.0.txt.gz  T 312 "8 9 ... sfx(1625,-9,191)
                 sfx(1624,-9,191)" — both voices keyed ONCE at the 8->9
                 transition; NO 1624 re-key-on before the 202 stop: the
                 per-tick calls are attribute updates only.

THE BUG (BASE): the extractor had NO pattern for the family (the
sfxCalls[] "SD_Call only" note, gen_driver_semantics.py:744's own
comment) — the port held the case-8 key-on volume (the trace's 191)
until the 202 stop while the engine sustains the falloff law's adjVol
~223-226 (the parasite 0.4-1.6 m from the listener): the 1624 bed ~2x /
+6 dB too loud for ~6.4 s, the drop-approach ramp lost.

Layers: A the JSON rows (cite-checked against the decomp), B the
compiled table + the loader wiring, C the C consumer law (verbatim
ladder checks), D the pure-law pins (dist 1.62 m -> 226, 0.40 m -> 223,
the key-on 191 contrast), E the WALK E2E (the self-stubbed
w231_sfx_falloff_harness.c drives AMUSE1.DMS through steps 8-13: every
tick at 9/11/13 fires exactly one 1624 update whose adjVol matches this
gate's OWN ladder recomputed from the harness's live ICU/HERO samples;
no update outside 9/11/13 or before the case-8 key-on; the key-on fires
once; the timer-guarded 202 stop fires once — the W159-F2 row,
unchanged).

Usage: python3 tools/tests/w231_sfx_falloff_test.py [AMUSE1.DMS]
Env:   CC, SH1_DECOMP (the decomp root for the cite checks; skip-clean
       when absent).  Exit 0 PASS / 1 FAIL.  CONTROL on pristine main:
       A/B/C/E all FAIL (no rows, no table, no consumer, no fires).
"""
import json
import math
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
CC = os.environ.get("CC", "cc")
DECOMP = os.environ.get(
    "SH1_DECOMP", "/home/z/my-project/repos/silent-hill-decomp")
DMS = (sys.argv[1] if len(sys.argv) > 1
       else os.path.join(REPO, "input", "anim", "AMUSE1.DMS"))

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


# ---- the gate's OWN law implementation (independent of the C) -----------
def mag3_safe(x, y, z):
    """Math_Vector3MagCalcSafe VERBATIM (math.h:215-216): the Q6 squares,
    the GTE floor sqrt (SquareRoot0), the <<6 back-scale.  Python's >> on
    negative ints is the arithmetic (floor) shift — the C law."""
    a, b, c = x >> 6, y >> 6, z >> 6
    s = a * a + b * b + c * c
    return math.isqrt(s) << 6


def adjvol_law(vol, falloff, dist_q12):
    """the sfx.c:268-293 ladder, VERBATIM — returns the q0_8 value the
    Sd_SfxAttributesUpdate param carries (the u16 adjVol 256 truncates
    to 0 at the call, the engine's own q0_8 param law)."""
    if vol > 255:
        vol = 255                      # Q8_CLAMPED(1.0f) = 255 (W222-A3)
    if vol < 0:
        return None                    # :273-276 — NO update at all
    atten0 = (vol * dist_q12) // falloff   # the s32 truncating division
    unk_vol = vol - 255
    if (atten0 - unk_vol) >= 255 or (atten0 - unk_vol) >= 0:
        atten2 = atten0 - unk_vol
        adj = 255 if atten2 >= 255 else ((atten0 - (vol + 1)) & 0xFF)
    else:
        adj = 0                        # Q8(0.0f)
    return adj & 0xFF                  # the q0_8 param truncation


def main():
    # ================= A. the JSON rows =================
    sem = json.load(open(os.path.join(REPO, "tools",
                                      "driver_semantics.json")))
    rows = sem["drivers"]["AMUSE1"].get("sfxFalloffLoops", [])
    ok("A1 AMUSE1 carries exactly 3 sfxFalloffLoop rows (steps 9/11/13)",
       len(rows) == 3, str(len(rows)))
    want = [
        (9, 0), (11, 0), (13, 0),
    ]
    got = sorted((r.get("step"), r.get("fnGroup")) for r in rows)
    ok("A2 the (step, fnGroup) set is exactly 9/11/13 @ fnGroup 0",
       got == want, str(got))
    for r in rows:
        ok("A3 step %d: the verbatim fields (sfxId 1624, volQ8 32, "
           "falloffQ12 65536 = Q12(16.0f), pitch 0, posSource npcSlot, "
           "npcSlot 1)" % r.get("step"),
           r.get("sfxId") == 1624 and r.get("sfxEnum") == "Sfx_Unk1624"
           and r.get("volQ8") == 32 and r.get("falloffQ12") == 65536
           and r.get("pitch") == 0 and r.get("posSource") == "npcSlot"
           and r.get("npcSlot") == 1 and r.get("kind") == "sfxFalloff",
           str(r))
    ok("A4 the raw call text is the verbatim engine form",
       len(rows) == 3 and all(r.get("raw") ==
           "Sfx_WithFalloffAndPitchPlay(Sfx_Unk1624, &NPC_CHARA(1)"
           ".position, 32, Q12(16.0f), 0);" for r in rows),
       str([r.get("raw") for r in rows]))
    ok("A5 the case-13 window attaches (timer < Q12(202.0f): op 2, "
       "Q12 827392)",
       any(r.get("step") == 13 and r.get("timerGuardOp") == 2
           and r.get("timerGuardQ12") == 827392 for r in rows))
    ok("A6 steps 9/11 carry NO timer window (the plain per-tick bodies)",
       len(rows) == 3 and all(r.get("step") in (9, 11)
           or (r.get("timerGuardOp") == 2)
           for r in rows)
       and all("timerGuardQ12" not in r for r in rows
               if r.get("step") in (9, 11)))
    # the cite checks against the decomp
    map_c = os.path.join(DECOMP, "src/maps/map6_s04/map6_s04_2.c")
    if os.path.isfile(map_c):
        lines = open(map_c, encoding="utf-8", errors="replace") \
            .read().splitlines()
        for r in rows:
            m = re.search(r":(\d+) ", r.get("cite", ""))
            ok("A7 %s cites a line whose text IS the verbatim call"
               % r.get("cite"),
               m and "Sfx_WithFalloffAndPitchPlay(Sfx_Unk1624, "
               "&NPC_CHARA(1).position, 32, Q12(16.0f), 0);"
               in lines[int(m.group(1)) - 1],
               lines[int(m.group(1)) - 1].strip()
               if m else "no line in cite")
        ok("A8 the case-8 key-on pair + the no-break fall into case 9 "
           "(the same-tick law, :2524-2531)",
           "Sfx_WithFlagsPlay(Sfx_Unk1624, &NPC_CHARA(1).position, 32, "
           "SfxFlag_None);" in "\n".join(lines[2523:2531]))
        ok("A9 the case-13 else side is the 202 Sd_SfxStop (the W159-F2 "
           "twin, :2563-2566)",
           "Q12(202.0f)" in "\n".join(lines[2558:2568])
           and "Sd_SfxStop(Sfx_Unk1624);" in "\n".join(lines[2558:2568]))
    else:
        print("SKIP A7-A9: no decomp at %s" % DECOMP)

    # W222-A3: the POST-SWITCH TAIL SIBLINGS (HSPTL6 drip + AQRM fold)
    hrows = sem["drivers"]["HSPTL6"].get("sfxFalloffLoops", [])
    arows = sem["drivers"]["AQRM"].get("sfxFalloffLoops", [])
    ok("A10 HSPTL6 carries exactly 1 drip-tail row (the 16-field form: "
       "step 0, stepHi 28, sfxId 1640, volForm 1, pitchForm 1, falloff "
       "Q12(32.0f) = 131072, posSource literal)",
       len(hrows) == 1 and hrows[0].get("step") == 0
       and hrows[0].get("stepHi") == 28 and hrows[0].get("sfxId") == 1640
       and hrows[0].get("volForm") == 1 and hrows[0].get("pitchForm") == 1
       and hrows[0].get("falloffQ12") == 131072
       and hrows[0].get("posSource") == "literal", str(hrows))
    ok("A11 the HSPTL6 literal position is the truncating TO_FIXED law "
       "(Q12(17.8f)=72908, Q12(2.0f)=8192, Q12(-139.1f)=-569753 — "
       "fixed_point.h:30-31, toward zero)",
       bool(hrows) and (hrows[0].get("xQ12"), hrows[0].get("yQ12"),
                        hrows[0].get("zQ12")) == (72908, 8192, -569753),
       str(hrows[:1]))
    ok("A12 AQRM carries exactly 1 fold-tail row (step 0, stepHi 8, "
       "sfxId 1540, vol 0 — the FIRE-BED fold, NOT the W221 spec's 128: "
       "field_1 = 3 + the emitter -> field_10 = Q12(1.0f) -> 128-128 = 0)",
       len(arows) == 1 and arows[0].get("step") == 0
       and arows[0].get("stepHi") == 8 and arows[0].get("sfxId") == 1540
       and arows[0].get("volQ8") == 0 and arows[0].get("volForm") == 0
       and arows[0].get("pitchForm") == 0
       and arows[0].get("falloffQ12") == 65536
       and arows[0].get("posSource") == "literal", str(arows))
    ok("A13 the fold evidence cites the emitter chain (field_1 = 3 + "
       "sharedFunc_800CAAD0_1_s05 -> fire.c's Q12(1.0f) branch — the "
       "whole-decomp scan that CORRECTED the W221 zero-fold census)",
       bool(arows) and "fire.c" in arows[0].get("foldEvidence", "")
       and "field_1 = 3" in arows[0].get("foldEvidence", "")
       and arows[0].get("foldVar") ==
           "sharedData_800D8568_1_s05.field_10",
       str(arows[:1]))
    for path, ln, frag in (
            (os.path.join(DECOMP, "src/maps/map7_s00/map7_s00_2.c"), 361,
             "Sfx_WithFalloffAndPitchPlay(Sfx_Unk1640, &Q12_VECTOR3("
             "17.8f, 2.0f, -139.1f), D_800D4362 >> 5, Q12(32.0f), "
             "Rng_GenerateUInt(-8, 7));"),
            (os.path.join(DECOMP, "src/maps/map4_s01/map4_s01_2.c"),
             1082,
             "Sfx_WithFalloffAndPitchPlay(Sfx_Unk1540, &Q12_VECTOR3("
             "176.3f, -1.5f, 19.18f), Q8(0.5f) - Q12_MULT_PRECISE("
             "sharedData_800D8568_1_s05.field_10, 128), Q12(16.0f), "
             "0);")):
        if os.path.isfile(path):
            l2 = open(path, encoding="utf-8",
                      errors="replace").read().splitlines()
            ok("A14 %s:%d carries the verbatim tail call"
               % (os.path.basename(path), ln),
               frag in l2[ln - 1], l2[ln - 1].strip())
    fc = os.path.join(DECOMP, "src/maps/common/particles/fire.c")
    if os.path.isfile(fc):
        ft = open(fc, encoding="utf-8", errors="replace").read()
        ok("A15 the fire.c emitter law is the field_1 conditional "
           "(fire.c:43-47 — the fold's engine leg)",
           "if (sharedData_800D8568_1_s05.field_1)" in ft
           and "field_10 = Q12(1.0f);" in ft)

    # ================= B. the compiled table + the loader wiring ========
    drt = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"),
               encoding="utf-8", errors="ignore").read()
    ok("B1 the Sh1SemCSfxFalloff struct carries the 16 family fields "
       "(the 10 + volForm, pitchForm, stepHi, xQ12, yQ12, zQ12)",
       "Sh1SemCSfxFalloff" in drt
       and re.search(r"typedef struct \{ int16_t step, fnGroup; int32_t"
                     r" sfxId; int32_t volQ8, falloffQ12; int16_t pitch;"
                     r" int8_t posSource, npcSlot; int32_t"
                     r" timerGuardQ12; int8_t timerGuardOp; int8_t"
                     r" volForm, pitchForm; int16_t stepHi; int32_t"
                     r" xQ12, yQ12, zQ12; \}"
                     r" Sh1SemCSfxFalloff;", drt) is not None)
    if "k_semCSfxFalloffs[]" not in drt:
        ok("B2 the compiled table carries the k_semCSfxFalloffs array",
           False, "the array is absent (the family not generated)")
        crows = []
    else:
        seg = drt[drt.index("k_semCSfxFalloffs[]"):
                  drt.index("k_semCAwaits[]")]
        crows = [tuple(int(v) for v in
                       m.group(1).replace(" ", "").split(","))
                 for m in re.finditer(r"\{([^{}]*)\}", seg)]
    want_c = {
        (9, 0, 1624, 32, 65536, 0, 1, 1, 0, 0, 0, 0, 9, 0, 0, 0),
        (11, 0, 1624, 32, 65536, 0, 1, 1, 0, 0, 0, 0, 11, 0, 0, 0),
        (13, 0, 1624, 32, 65536, 0, 1, 1, 827392, 2, 0, 0, 13, 0, 0, 0),
        (0, 1, 1540, 0, 65536, 0, 2, 0, 0, 0, 0, 0, 8,
         722124, -6144, 78561),
        (0, 0, 1640, 0, 131072, 0, 2, 0, 0, 0, 1, 1, 28,
         72908, 8192, -569753),
    }
    ok("B2 the compiled table carries EXACTLY the 5 rows with the "
       "verbatim constants (3 AMUSE1 + the AQRM fold @ fnGroup 1 + the "
       "HSPTL6 drip; posSource 2 = literal)",
       len(crows) == 5 and set(crows) == want_c,
       str(crows))
    ok("B3 the driver struct carries the family pair + the per-driver "
       "counts (AMUSE1 3, AQRM 1, HSPTL6 1)",
       "const Sh1SemCSfxFalloff *sfxFalloffs; int nSfxFalloffs;" in drt
       and re.search(r'\{ "AMUSE1".*k_semCSfxFalloffs \+ \d+, 3,',
                     drt) is not None
       and re.search(r'\{ "AQRM".*k_semCSfxFalloffs \+ 3, 1,',
                     drt) is not None
       and re.search(r'\{ "HSPTL6".*k_semCSfxFalloffs \+ 4, 1,',
                     drt) is not None)
    dms = open(os.path.join(REPO, "src", "sh1_dms.c"),
               encoding="utf-8", errors="ignore").read()
    ok("B4 the embed loader reads sfxFalloffLoops (the embed-first law)",
       'jarr(drv, "sfxFalloffLoops")' in dms)
    ok("B5 the compiled twin loader arms d->sfxFalloffs (the no-embed "
       "fallback)",
       "d->nSfxFalloffs" in dms and "d->sfxFalloffs[i].falloffQ12" in dms)
    ok("B6 the JSON regen diff discipline: the family key exists in "
       "every driver entry (the extractor's own census)",
       all("sfxFalloffLoops" in d2 for d2 in sem["drivers"].values()))

    # ================= C. the C consumer law =================
    if "static void sem_falloff_row_fire" not in dms:
        fn = ""      # BASE: the consumer is absent — every C check RED
        ok("C0 the sem_falloff_row_fire consumer exists", False,
           "absent on BASE (the per-tick stream unmodelled)")
    else:
        i = dms.index("static void sem_falloff_row_fire")
        fn = dms[i:dms.index("static void sem_falloff_tick")]
        ok("C0 the sem_falloff_row_fire consumer exists", True)
    ok("C1 the u8 WRAP is spelled (uint8_t)(atten0 - (vol + 1)) — the "
       "PS1 law, accuracy over modernity",
       "(uint8_t)(atten0 - (vol + 1))" in fn)
    ok("C2 the s32 truncating division (vol * dist / falloff)",
       re.search(r"atten0 = vol \* dist / r->falloffQ12", fn) is not None)
    ok("C3 the clamp + the no-play return (vol > 255 -> 255; vol < 0 -> "
       "return, sfx.c:268-276; Q8_CLAMPED(1.0f) = 255 — the W222-A3 "
       "correction of the W231 text's 256)",
       "if (vol > 255) vol = 255;" in fn and "if (vol < 0) return;" in fn)
    ok("C4 the unkVol + the (>= 255 || >= 0) gate verbatim (:279-280)",
       "unkVol = vol - 255" in fn
       and "(atten0 - unkVol) >= 255 || (atten0 - unkVol) >= 0" in fn)
    ok("C5 the adjVol = 255 branch (atten2 >= 255) + the q0_8 param "
       "truncation at the call ((uint8_t)adjVol)",
       "adjVol = 255;" in fn and "(int)(uint8_t)adjVol" in fn)
    ok("C6 balance 0 — the port's MONO mixer (the hum family's own law; "
       "Vc_StereoBalanceGet is the engine's stereo-config path)",
       "sh1_audio_sfx_attributes_update(r->sfxId, 0," in fn)
    mag = ""
    if "static int32_t sem_falloff_mag3_safe" in dms:
        j = dms.index("static int32_t sem_falloff_mag3_safe")
        mag = dms[j:dms.index("}", j)]
    ok("C7 the Math_Vector3MagCalcSafe twin (the Q6 squares + the floor "
       "sqrt + the <<6 back-scale, math.h:215-216)",
       "sem_falloff_mag3_safe" in fn
       and "(uint32_t)(x >> 6)" in mag
       and "a * a + b * b + c * c" in mag
       and "return (int32_t)(r << 6);" in mag)
    ok("C8 the case-13 window gate (op 1/2/3/4, the timerGuard pair)",
       "r->timerGuardOp == 1 && !(p->timerQ12 >= r->timerGuardQ12)"
       in fn and "r->timerGuardOp == 2 && !(p->timerQ12 <  "
       "r->timerGuardQ12)" in fn)
    ok("C9 the npcSlot source resolves through the armed dmsReads rows "
       "(sem_sfxpos_row_fire's own law) + the HERO listener sample",
       "dr->npc != r->npcSlot" in fn and '"HERO"' in fn
       and "dms_character_transform_get(sp, srot, entry" in fn)
    ok("C10 the per-tick dispatch is wired in the walk (after the timer "
        "advance, before the smoke tick — the engine's case-body order)",
        dms.find("sem_sfxpos_tick(p, step, dt);") <
        dms.find("sem_falloff_tick(p, step, dt);") <
        dms.find("sem_smoke_tick(p, step);"))
    ok("C11 the W222-A3 literal-position class (posSource 2: the tail "
       "rows' fixed &Q12_VECTOR3 twin)",
       "sp[0] = r->xQ12; sp[1] = r->yQ12; sp[2] = r->zQ12;" in fn)
    ok("C12 the drip accumulator law (the seed + the steps-1-2 ramp cap "
       "Q12(0.25f) + the steps->=10 rng ramp cap Q12(1.0f), "
       "map7_s00_2.c:164/:345-358)",
       "semFalloffAccQ12 = 0;" in fn
       and "p->semFalloffAccQ12 += dtQ12 >> 1;" in fn
       and "> 1024)" in fn and "% 2048u) + 2048" in fn
       and "> 4096)" in fn and "vol = p->semFalloffAccQ12 >> 5;" in fn)
    ok("C13 the rng pitch law (the LCG stand-in *1664525+1013904223, "
       "Rand16 >> 17, GenerateUInt(-8, 7) = % 16 - 8 — rng.c:8-19)",
       "1664525u + 1013904223u" in fn and "% 16u) - 8" in fn)
    ok("C14 the tail window match (stepHi > 0 fires step..stepHi every "
       "tick; 0 = the single-step form)",
       "r->stepHi > 0 ? r->stepHi : r->step" in dms
       and "s->stepHi > 0 ? s->stepHi : s->step" in dms)

    # ================= D. the pure-law pins =================
    # the task's own quantified pins: at dist 1.62 m adjVol = 226, at
    # 0.40 m adjVol = 223 (atten0 = 2*dist_m for vol 32 / falloff 16 m);
    # the trace's key-on 191 (the Sfx_WithFlagsPlay ladder's own Sd
    # volume) is the CONTRAST the falloff law overwrites on the first
    # tick — the port held it forever on BASE (~2x / +6 dB too loud for
    # ~6.4 s, the 202 stop at timer Q12(202.6)+ per the trace T 508-524).
    d162 = int(1.62 * 4096)
    d040 = int(0.40 * 4096)
    ok("D1 the law at dist 1.62 m: atten0 3 -> adjVol (u8)(3-33) = 226",
       adjvol_law(32, 65536, d162) == 226,
       str(adjvol_law(32, 65536, d162)))
    ok("D2 the law at dist 0.40 m: atten0 0 -> adjVol (u8)(0-33) = 223",
       adjvol_law(32, 65536, d040) == 223,
       str(adjvol_law(32, 65536, d040)))
    ok("D3 the dist >= 16 m leg (atten0 >= 32 for vol 32/falloff 16): "
       "atten2 >= 255 -> adjVol 255 = the FULL ATTENUATION (silent — "
       "sd_call.c:551-552 convertedVol = volumeLeft - (volumeLeft*255)/"
       "255 = 0; the W231 text's 256 -> (u8)0 = FULL was the misread)",
       adjvol_law(32, 65536, 16 * 4096) == 255)
    # W222-A3: the drip ramp pins (dt 1/30 = 136 Q12 = TWO engine ticks
    # of g_DeltaTime 68 — the DMS_DT_Q12 ladder, sh1_dms.c:60-70)
    acc = [min(68 * (i + 1), 1024) for i in range(17)]
    ok("D5 the drip ramp at steps 1-2: += 68 per port tick (136>>1), "
       "cap 1024 (Q12(0.25f)): 15 ticks -> acc 1020, vol 31; 16 -> "
       "capped 1024, vol 32",
       acc[14] == 1020 and (acc[14] >> 5) == 31
       and acc[15] == 1024 and (acc[15] >> 5) == 32, str(acc[13:]))
    ok("D6 the drip rng ramp at steps >= 10 draws Rng(Q12(0.5f), "
       "Q12_CLAMPED(1.0f)) = rand16 % 2048 + 2048 (Q12_CLAMPED(1.0f) = "
       "4095): the per-tick add ((rate*136)>>12)>>3 is 8..16, the cap "
       "4096 (Q12(1.0f)) gives vol <= 128",
       all(8 <= (((r * 136) >> 12) >> 3) <= 16 for r in (2048, 4095))
       and (4096 >> 5) == 128)
    s_lcg, draws = 1, []
    for _ in range(100):
        s_lcg = (s_lcg * 1664525 + 1013904223) & 0xFFFFFFFF
        draws.append((s_lcg >> 17) % 16 - 8)
    ok("D7 the rng pitch law (seed 1, *1664525+1013904223, Rand16 = "
       ">>17, GenerateUInt(-8, 7) = % 16 - 8): every draw in [-8, 7] "
       "and the spread is live",
       all(-8 <= d <= 7 for d in draws) and len(set(draws)) > 8,
       str(sorted(set(draws))[:6]))
    ok("D4 the drop ramp is 223..226 over the parasite's 0.4-1.6 m "
       "(the small approach ramp the BASE port lost)",
       [adjvol_law(32, 65536, int(d * 4096))
        for d in (0.4, 0.8, 1.2, 1.6)] == [223, 224, 225, 226])

    # ================= E. the WALK E2E (the harness) =================
    if not os.path.isfile(DMS):
        print("SKIP E: no", DMS)
        return done()
    with tempfile.TemporaryDirectory() as td:
        exe = os.path.join(td, "w231_harness")
        r = subprocess.run(
            [CC, "-O1", "-std=c99", "-I", os.path.join(REPO, "src"),
             "-o", exe,
             os.path.join(HERE, "w231_sfx_falloff_harness.c"), "-lm"],
            capture_output=True, text=True)
        if r.returncode != 0:
            print("  FAIL E0 harness compile:", r.stderr[-900:])
            global FAIL
            FAIL += 1
            FAILS.append("E0 harness compile")
            return done()
        r = subprocess.run([exe, DMS, "20000"], capture_output=True,
                           text=True, timeout=600)
        out = r.stdout
    fires = []
    for m in re.finditer(
            r"^FIRE (\d+) (-?\d+) (-?\d+) (\d+) (\d+) (\d+) (\d+) "
            r"(-?\d+) (-?\d+) (-?\d+) (-?\d+) (-?\d+) (-?\d+)$",
            out, re.M):
        fires.append({
            "tick": int(m.group(1)), "step": int(m.group(2)),
            "timer": int(m.group(3)), "id": int(m.group(4)),
            "bal": int(m.group(5)), "vol": int(m.group(6)),
            "pitch": int(m.group(7)),
            "icu": (int(m.group(8)), int(m.group(9)), int(m.group(10))),
            "hero": (int(m.group(11)), int(m.group(12)),
                     int(m.group(13))),
        })
    keyons = [(int(m.group(1)), int(m.group(2))) for m in re.finditer(
        r"^KEYON (\d+) (\d+)$", out, re.M)]
    stops = [tuple(int(g) for g in m.groups()) for m in re.finditer(
        r"^STOP (\d+) (-?\d+) (-?\d+) (\d+)$", out, re.M)]
    steps = [(int(m.group(1)), int(m.group(2)), int(m.group(3)))
             for m in re.finditer(
                 r"^STEP (\d+) (-?\d+) -> (-?\d+)$", out, re.M)]

    ok("E1 the walk fires the falloff stream (195 updates over steps "
       "9/11/13)", len(fires) == 195, str(len(fires)))
    ok("E2 every fire is the 1624 voice, balance 0 (mono), pitch 0 — "
       "the row's verbatim law",
       all(f["id"] == 1624 and f["bal"] == 0 and f["pitch"] == 0
           for f in fires))
    ok("E3 NO fire outside steps 9/11/13 (the rows' own windows)",
       all(f["step"] in (9, 11, 13) for f in fires),
       str(sorted({f["step"] for f in fires})))

    def step_tick(a, b):
        for t, f, tt in steps:
            if f == a and tt == b:
                return t
        return None

    t89, t910 = step_tick(8, 9), step_tick(9, 10)
    t1011, t1112, t1213 = step_tick(10, 11), step_tick(11, 12), \
        step_tick(12, 13)
    ok("E4 the walk chains 8->9->10->11->12->13 (the merged-case law)",
       None not in (t89, t910, t1011, t1112, t1213),
       str((t89, t910, t1011, t1112, t1213)))
    if t89 is not None:
        s9 = [f for f in fires if f["step"] == 9]
        s11 = [f for f in fires if f["step"] == 11]
        s13 = [f for f in fires if f["step"] == 13]
        ok("E5 step 9 fires EVERY tick from the 8->9 transition "
           "(the same-tick key-on + overwrite law, trace T 312) through "
           "the 9->10 transition tick (case 9's trailing falloff runs "
           "before its break)",
           [f["tick"] for f in s9] == list(range(t89, t910 + 1)),
           "%s..%s" % (s9[0]["tick"] if s9 else None,
                       s9[-1]["tick"] if s9 else None))
        ok("E6 step 11 fires EVERY tick from the 10->11 fall-through "
           "tick through the 11->12 transition tick",
           [f["tick"] for f in s11] == list(range(t1011, t1112 + 1)),
           str([f["tick"] for f in s11][:3]))
        ok("E7 step 13 fires on CONTIGUOUS ticks from the 12->13 "
           "fall-through until the 202 window closes",
           bool(s13)
           and [f["tick"] for f in s13] == list(
               range(t1213, t1213 + len(s13))) and len(s13) >= 15,
           "n=%d" % len(s13))
        ok("E8 the case-13 window: every fire's timer < Q12(202.0f) = "
           "827392 and the step-13 timers run 195..202 (Q12)",
           bool(s13) and all(f["timer"] < 827392 for f in s13)
           and s13[0]["timer"] >= 798720,
           "first=%s last=%s" % (s13[0]["timer"] if s13 else None,
                                 s13[-1]["timer"] if s13 else None))

    ok("E9 the case-8 key-on pair fires ONCE each, at the 8->9 "
       "transition tick (the trace's T 312 law: sfx(1625,-9,191) "
       "sfx(1624,-9,191) — keyed ONCE, no re-key-on)",
       sorted(keyons) == [(t89, 1624), (t89, 1625)] if t89 else False,
       str(keyons))
    ok("E10 no fire before the key-on tick (the overwrite never precedes "
        "the key-on)",
        all(f["tick"] >= (keyons[0][0] if keyons else 1 << 30)
            for f in fires))

    # the per-fire law: recompute from the LIVE samples the harness
    # printed (an INDEPENDENT implementation — see adjvol_law above)
    bad = []
    for f in fires:
        d = mag3_safe(f["hero"][0] - f["icu"][0],
                      f["hero"][1] - f["icu"][1],
                      f["hero"][2] - f["icu"][2])
        want_v = adjvol_law(32, 65536, d)
        if want_v != f["vol"]:
            bad.append((f["tick"], f["step"], d, want_v, f["vol"]))
    ok("E11 EVERY fire's adjVol matches the gate's own ladder recomputed "
       "from the live ICU/HERO samples (the u8-wrap law, 195/195)",
       not bad, str(bad[:4]))
    vols = sorted({f["vol"] for f in fires})
    ok("E12 the sustained values are the engine's 223-226 band (the "
       "parasite 0.4-1.6 m drop; the BASE port held the key-on 191 "
       "forever — ~2x / +6 dB too loud)",
       vols == [223, 224, 225, 226], str(vols))
    ok("E13 the drop-approach ramp is live (the first fire's adjVol > "
       "the last fire's — the parasite closes on the listener)",
       bool(fires) and fires[0]["vol"] > fires[-1]["vol"],
       "%s -> %s" % (fires[0]["vol"] if fires else -1,
                     fires[-1]["vol"] if fires else -1))

    st202 = [s for s in stops if s[3] == 1624 and s[2] >= 827392]
    ok("E14 the timer-guarded 202 stop fires EXACTLY ONCE, at step 13, "
       "with the timer past Q12(202.0f) (the W159-F2 row, unchanged)",
       len(st202) == 1 and st202[0][1] == 13 and st202[0][2] >= 827392,
       str(st202))
    last13 = max((f["tick"] for f in fires if f["step"] == 13),
                 default=None)
    ok("E15 the stop lands within 2 ticks of the last falloff fire "
       "(the window's own close; the engine's pre-advance read fires one "
       "update more — the documented sub-tick phase note)",
       st202 and last13 is not None
       and 1 <= st202[0][0] - last13 <= 2,
       str(st202[0][0] - last13 if st202 and last13 else None))
    end = re.search(r"^END (\d+)$", out, re.M)
    ok("E16 the walk reaches its natural END (the surrounding AMUSE1 "
       "walk is unharmed)", end is not None)

    return done()


def done():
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
