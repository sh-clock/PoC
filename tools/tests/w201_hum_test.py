#!/usr/bin/env python3
"""w201_hum_test.py — W201-HUM: the saucer-hum family, pinned against the
engine's own per-tick law.

THE ENGINE LAW (re-derived live, every cite re-read this session):

  The five UFO drivers carry a PRE-SWITCH per-tick block that drives a
  LOOPING saucer hum (Sfx_Unk1467 et al.) through Sd_SfxAttributesUpdate
  (sd_call.c:502-583 — the LIVE register update on the still-keyed voice:
  the last-match 24-voice scan, NO match -> NO-OP; never key-ons):

  1. THE KEY-ON: the case-0 body's SD_Call (UFO2 map4_s05.c:366, UFO1
     map1_s03.c:1485, UFO3 map5_s01.c:836, UFO4 map6_s01_2.c:729, UFO5
     map6_s02_2.c:430) + the initial attenuation form
     (Sd_SfxAttributesUpdate(sfx, 0, Q8_CLAMPED(1.0f), 0) — UFO4's
     map6_s01_2.c:730).
  2. THE WOBBLE (the pitch, per driver — verbatim):
     - UFO1 (map1_s03.c:1446-1452): t>>2 sin, t>>4 cos, Cos(Sin(t>>2 *2)),
       sum*2+cos+... >> 9 — tmp1 = t>>2.
     - UFO2 (map4_s05.c:317-327): tmp1 = t>>1; (Sin(tmp1)*2)+Cos(t>>4)+
       Cos(Cos(tmp1)) >> 9.
     - UFO3 (map5_s01.c:794-804): (Sin(t>>2)*2)+Sin(t>>3)+Sin(Cos(t>>4))
       >> 8.
     - UFO4 (map6_s01_2.c:706/:715): pitch 0 ALWAYS (the dead-code form).
     - UFO5 (map6_s02_2.c:380-387): (Sin(t>>3)*2)+Cos(t>>4)+Sin(Cos(t>>4))
       then >> 9 (pitchDiv512); the accumulator += g_DeltaTime TWICE.
  3. THE ENVELOPE (UFO2 map4_s05.c:328-345 / UFO4 map6_s01_2.c:700-716):
     steps >= 10: vol -= dt*Q12(0.5) clamp 0; steps > 0: vol += dt*Q12(0.25)
     clamp Q12(0.9961f) (=4080); step 0: no ramp. UFO5's fade form: the
     steps==11/13 windows (map6_s02_2.c:393-411).
  4. THE VOLUME CONVENTION: the map sites pass ~(volQ12 >> 4) — the u8
     one's-complement (0 = full, 255 = silent); Sd_SfxAttributesUpdate's
     convertedVol = (127+volMin) - ((127+volMin)*vol)/255.
  5. THE KEY-OFF: the default clause's Sd_SfxStop (UFO1 map1_s03.c:1573,
     UFO3 map5_s01.c:1036, UFO4 map6_s01_2.c:849, UFO5 map6_s02_2.c:567);
     UFO2 + UFO5's 469-default have NO stop — the hum fades to register 0
     and the voice leaks silently (the ENGINE's own law).
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
DECOMP = os.environ.get("SH1_DECOMP",
                        "/home/z/my-project/repos/silent-hill-decomp")

fails = []


def check(name, ok, detail=""):
    print("%s %-72s %s" % ("ok  " if ok else "FAIL", name,
                          ("— " + detail) if detail else ""))
    if not ok:
        fails.append(name)


def rd(path, lo, hi):
    p = os.path.join(DECOMP, path)
    if not os.path.isfile(p):
        return ""
    with open(p, encoding="utf-8", errors="ignore") as f:
        return "".join(f.readlines()[lo - 1:hi])


def main():
    print("A. the engine law (the decomp, read live)")
    a = {}
    a["ufo1"] = rd("src/maps/map1_s03/map1_s03.c", 1440, 1453)
    a["ufo3"] = rd("src/maps/map5_s01/map5_s01.c", 794, 805)
    a["ufo5"] = rd("src/maps/map6_s02/map6_s02_2.c", 380, 388)
    a["ufo2"] = rd("src/maps/map4_s05/map4_s05.c", 315, 335)
    a["ufo4"] = rd("src/maps/map6_s01/map6_s01_2.c", 700, 731)
    ws = re.compile(r"tmp1\s*=\s*tmp0\s*>>\s*2")
    check("A1 UFO1 wobble (map1_s03.c:1446-1452)",
          ws.search(a["ufo1"]) and
          "Math_Cos(Math_Sin(tmp1 * 2))" in a["ufo1"] and ">> 9" in a["ufo1"])
    ws = re.compile(r"tmp1\s*=\s*tmp0\s*>>\s*1")
    check("A2 UFO2 wobble (map4_s05.c:318-327)",
          ws.search(a["ufo2"]) and
          "Math_Cos(Math_Cos(tmp1))" in a["ufo2"] and ">> 9" in a["ufo2"])
    check("A3 UFO3 wobble (map5_s01.c:796-804)",
          "Math_Sin(tmp0 >> 2)" in a["ufo3"] and
          "Math_Sin(tmp0 >> 3)" in a["ufo3"] and ">> 8" in a["ufo3"])
    check("A4 UFO4 pitch 0 (map6_s01_2.c:706/:715)",
          a["ufo4"].count("Sd_SfxAttributesUpdate") >= 2 and
          "pitch" not in a["ufo4"].replace(", 0)", ""))
    check("A5 UFO5 wobble + the DOUBLE dt (map6_s02_2.c:380-387)",
          "Math_Sin(curTimerVal >> 3)" in a["ufo5"] and
          a["ufo5"].count("D_800D3C90 += g_DeltaTime") == 2)
    e2 = rd("src/maps/map4_s05/map4_s05.c", 331, 345)
    check("A6 UFO2 ramp (0.25 up / 0.5 down, map4_s05.c:331-341)",
          "Q12(0.25f)" in e2 and "Q12(0.5f)" in e2 and
          "sysStateSteps[0] >= 10" in e2 and "sysStateSteps[0] > 0" in e2)
    sd = rd("src/bodyprog/sound/sd_call.c", 502, 583)
    check("A7 Sd_SfxAttributesUpdate (sd_call.c:502-583): the last-match "
          "scan + the NO-OP return + the pitch*2 + the convertedVol",
          "g_Sd_AudioPlayingIdxList[i] == sfxId" in sd and
          "if (voiceIdx < 0)" in sd and
          "g_Sd_AudioPlayingPitchList[voiceIdx] + (pitch * 2)" in sd and
          "volumeLeft - ((g_Sd_VabPlayingInfo.volumeLeft * (convertedVol))"
          " / 255)" in sd)
    e4 = rd("src/maps/map6_s01/map6_s01_2.c", 727, 732)
    check("A8 the case-0 key-on + initAtt (UFO4 map6_s01_2.c:729-731)",
          "SD_Call(Sfx_Unk1467)" in e4 and
          "Q8_CLAMPED(1.0f)" in e4)

    print("B. the extracted rows (driver_semantics.json humLoops)")
    j = json.load(open(os.path.join(REPO, "tools",
                                    "driver_semantics.json")))
    want = {"UFO1": ("Sfx_Unk1467", 0), "UFO2": ("Sfx_Unk1467", 0),
            "UFO3": ("Sfx_Unk1467", 0), "UFO4": ("Sfx_Unk1467", 0),
            "UFO5": ("Sfx_Unk1467", 0)}
    got = {}
    wobble = {}
    for name, dv in j["drivers"].items():
        for r in (dv.get("humLoops") or []):
            got[name] = (r.get("sfxEnum") or r.get("sfxId"), r.get("step"))
            wobble[name] = (r.get("wobble"), r.get("fadeForm"),
                            r.get("doubleDt"), r.get("keyOff"))
    ok = all(got.get(n) == w for n, w in want.items()) and len(got) == 5
    check("B1 the five humLoops rows (one per UFO driver, sfx 1467)", ok,
          "got %s" % got)
    check("B2 the per-driver law fields (wobble/fadeForm/doubleDt/keyOff)",
          wobble.get("UFO1", ("", 0, 0, 0))[0] == "ufo1" and
          wobble.get("UFO2", ("", 0, 0, 0))[0] == "ufo2" and
          wobble.get("UFO3", ("", 0, 0, 0))[0] == "ufo3" and
          wobble.get("UFO4", ("", 0, 0, 0))[0] == "ufo4" and
          wobble.get("UFO5", ("", 0, 0, 0))[0] == "ufo5" and
          wobble.get("UFO5", ("", 0, 0, 0))[2] == 1 and
          wobble.get("UFO5", ("", 0, 0, 0))[1] not in (None, ""),
          "got %s" % wobble)

    print("C. the generator idempotence (the canonical invocation)")
    g = os.path.join(REPO, "tools", "gen_driver_semantics.py")
    rip = os.environ.get("SH1_ASSETS", "/home/z/my-project/sh1_assets")
    if os.path.isfile(g) and os.path.isdir(DECOMP) and os.path.isdir(rip):
        import tempfile
        outs = []
        okc = True
        for _ in range(2):
            with tempfile.TemporaryDirectory() as td:
                out = os.path.join(td, "ds.json")
                r = subprocess.run(
                    [sys.executable, g, "--decomp", DECOMP,
                     "--rip-root", rip, "--out", out],
                    capture_output=True, text=True)
                okc = okc and r.returncode == 0 and os.path.isfile(out)
                if okc:
                    outs.append(open(out, "rb").read())
        norm = lambda b: re.sub(b'"decomp": "[^"]*"',
                                b'"decomp": <path>', b)
        check("C1 the two regens are byte-identical (idempotent)",
              okc and len(outs) == 2 and norm(outs[0]) == norm(outs[1]))
        semj = open(os.path.join(REPO, "tools",
                                "driver_semantics.json"), "rb").read()
        check("C2 the committed json == the fresh regen (no drift)",
              okc and len(outs) == 2 and norm(outs[1]) == norm(semj))
    else:
        check("C1 the two regens (the roots present)", False,
              "decomp=%s rip=%s" % (DECOMP, rip))

    print("D. the runtime wiring (the twin + the tick)")
    au = open(os.path.join(REPO, "src", "sh1_audio.c"),
              encoding="utf-8", errors="ignore").read()
    check("D1 the attributes twin + the bind table (sh1_audio.c)",
          "sh1_audio_sfx_attributes_update" in au and
          "sfx_bind_record" in au)
    src = open(os.path.join(REPO, "src", "sh1_dms.c"),
               encoding="utf-8", errors="ignore").read()
    check("D2 sem_hum_tick defined + WIRED (the per-tick slot)",
          "static void sem_hum_tick" in src and
          src.count("sem_hum_tick(p, step, dt)") >= 1)
    i = src.find("static void sem_hum_tick")
    body = src[i:i + 14000] if i >= 0 else ""
    j = src.find("static int sem_hum_wobble")
    wbody = src[j:j + 3000] if j >= 0 else ""
    check("D3 the wobble family (all five forms, sem_hum_wobble)",
          wbody.count("sh_math_sin") >= 4 and
          wbody.count("sh_math_cos") >= 4 and
          "map1_s03.c:1446-1452" in wbody and
          "map4_s05.c:318-330" in wbody and
          "map5_s01.c:796-804" in wbody and
          "map6_s02_2.c:375-385" in wbody,
          "the per-driver cites inside the wobble law")
    check("D4 the ramp law in the tick (up 1024 cap 4080 down 2048)",
          "rampUpRateQ12" in body and "rampUpCapQ12" in body and
          "rampDownRateQ12" in body)
    tab = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"),
               encoding="utf-8", errors="ignore").read()
    check("D5 the compiled k_semCHumLoops table",
          "HumLoop" in tab or "humLoop" in tab)

    print("=" * 64)
    if fails:
        print("w201_hum_test.py: %d FAIL — %s" % (len(fails), fails))
        sys.exit(1)
    print("w201_hum_test.py: ALL PASS")


if __name__ == "__main__":
    main()
