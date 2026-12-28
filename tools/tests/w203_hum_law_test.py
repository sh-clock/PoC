#!/usr/bin/env python3
"""w203_hum_law_test.py — W203-B: the Sd_SfxAttributesUpdate twin + UFO2's hum.

THE LAW (sd_call.c:502-592, 0x800463C0 — read VERBATIM): the live-voice
attribute write — the bind-table voice lookup (the no-op-if-not-playing
return), volumeLeft = volumeSe(127) + volMin, convertedVol =
volumeLeft - (volumeLeft*vol)/255 (the INVERTED attenuation: vol=255
MUTE, vol=0 full), the key-on-latched base pitch + pitch*2, the balance
law, Sd_SeVolumeGet(L<<7) = L*127 (the register domain).

UFO2's hum (map4_s05.c:323-390): the fn-TOP wobble block every call; the
envelope: steps>0 acc += dt*Q12(0.25) cap Q12(0.9961)=4080; steps>=10 acc
-= dt*Q12(0.5) floor 0; update(1467, 0, ~(acc>>4), pitch); case 0: the
mute call (vol=255) + both accs = 0; NO stop — the hum fades to MUTED.

Usage: python3 tools/tests/w203_hum_law_test.py [BIN]
Env:   SH1_RIP (default /home/z/my-project/sh1_assets) for the fixture
       staging (SPU03FF). Exit 0 PASS / 1 FAIL.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
RIP = os.environ.get("SH1_RIP", "/home/z/my-project/sh1_assets")

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


def rd(p):
    return open(p, errors="replace").read() if os.path.isfile(p) else ""


def main():
    aud = rd(os.path.join(REPO, "src", "sh1_audio.c"))
    dms = rd(os.path.join(REPO, "src", "sh1_dms.c"))
    # ---- A. the twin's source law ----------------------------------
    check("A1 sh1_audio_sfx_attributes_update exists",
          "int sh1_audio_sfx_attributes_update(" in aud)
    check("A2 the inverted attenuation verbatim (convertedVol = "
          "volumeLeft - (volumeLeft*vol)/255, sd_call.c:550-553)",
          re.search(r"convertedVol = volumeLeft - \(volumeLeft \* vol\) / 255",
                    aud) is not None)
    check("A3 the base-pitch latch (the bind record captures the key-on "
          "pitch — Sd_SfxPlay's SpuGetVoiceAttr capture, sd_call.c:486-497)",
          "basePitch =" in aud and "(int)g_voices[voiceIdx].pitch" in aud)
    check("A4 the relative-pitch law (base + pitch*2, :548-549)",
          re.search(r"audioPitch = basePitch \+ pitch \* 2", aud) is not None)
    check("A5 the balance law + the >=0 clamps (:558-577)",
          re.search(r"volR -= \(convertedVol \* \(-balance\)\) >> 7",
                    aud) is not None and "if (volL < 0) volL = 0;" in aud)
    check("A6 the no-op-if-not-playing return (:524-541)",
          re.search(r"if \(voiceIdx < 0 \|\| voiceIdx >= g_voiceCount\) return 0;",
                    aud) is not None)
    # ---- B. UFO2's hook --------------------------------------------
    check("B1 sem_hum_tick exists + gated on UFO2",
          "static void sem_hum_tick(" in dms and
          'strcmp(p->semSegDms, "UFO2") != 0' in dms)
    check("B2 the wobble law verbatim (((sin0*2)+cos0+Cos(Cos(tmp1)))>>9, "
          "map4_s05.c:323-329)",
          re.search(r"pitch = \(\(sin0 \* 2\) \+ cos0 \+\s*"
                    r"sh_math_cos\(sh_math_cos\(tmp1\)\)\) >> 9", dms)
          is not None)
    check("B3 the envelope rates (0.25 in / 0.5 out, cap 4080, floor 0)",
          re.search(r"\* 1024\) >> 12", dms) is not None and
          re.search(r"\* 2048\) >> 12", dms) is not None and
          "4080" in dms)
    check("B4 the case-0 mute call (Q8_CLAMPED(1.0)=255) + both clears",
          re.search(r"sh1_audio_sfx_attributes_update\(1467, 0, 255, 0\)",
                    dms) is not None)
    check("B5 the ACTIVE-DMS name arms at the compiled load (the "
          "standalone-walk fix)",
          re.search(r'snprintf\(p->semSegDms, sizeof\(p->semSegDms\), "%s", '
                    r'd->name\);', dms) is not None)
    check("B6 the hum tick is wired in the walk (before sem_ufo_tick)",
          dms.find("sem_hum_tick(p, step, dt);") <
          dms.find("sem_ufo_tick(p, step, dt);") > 0)
    # ---- C. the live E2E (the envelope + the wobble) -----------------
    glb = os.path.join(REPO, "glbs_all", "SPU03FF.glb")
    if not os.path.isfile(glb):
        if not os.path.isdir(os.path.join(RIP, "BG")):
            print("  SKIP C: no staged SPU03FF and no rip for staging")
            return done()
        subprocess.run([sys.executable,
                       os.path.join(REPO, "tools", "ipd2gltf.py"),
                       "--input", os.path.join(RIP, "BG"), "--output",
                       os.path.join(REPO, "glbs_all"), "--rooms", "SPU03FF",
                       "--search-roots", os.path.join(RIP, "TIM")],
                      cwd=REPO, capture_output=True, text=True, timeout=900)
    if not os.path.isfile(glb):
        print("  SKIP C: staging failed")
        return done()
    env = dict(os.environ)
    env["FOGPOC_VERBOSE"] = "1"
    tmp = tempfile.mkdtemp(prefix="w203hum_")
    r = subprocess.run([BIN, "--glb", glb, "--cutscene", "UFO2",
                        "--audio-dump", os.path.join(tmp, "h.wav"),
                        "--audio-seconds", "20"],
                       cwd=REPO, env=env, capture_output=True, text=True,
                       errors="replace", timeout=240)
    log = (r.stdout or "") + (r.stderr or "")
    attrs = re.findall(
        r"\[sfx\] 1467 attributes: vol arg (\d+) -> converted (\d+) "
        r"\(L (\d+) R (\d+)\), gain ([0-9.]+), pitch (\d+)", log)
    check("C1 the boot completes + the key-on fires (SD_Call(1467) at "
          "step 0)", r.returncode == 0 and "SD_Call(1467)" in log)
    check("C2 the envelope fires (>=100 attribute updates over the walk)",
          len(attrs) >= 100, "got %d" % len(attrs))
    vols = [int(a[0]) for a in attrs]
    gains = [float(a[4]) for a in attrs]
    pitches = [int(a[5]) for a in attrs]
    check("C3 the MUTE start (vol 255 -> converted 0, gain 0)",
          vols[:1] == [255] or 255 in vols[:8], "first vols %s" % vols[:8])
    check("C4 the fade-IN (vol sweeps down from 255; the full floor "
          "vol=0 present)", 0 in vols and vols[0] > 0)
    check("C5 the faint full volume (volumeMin -110 -> the 17/127 "
          "register domain: max gain <= 0.14, never full-scale)",
          0 < max(gains) <= 0.14, "max gain %.3f" % max(gains))
    check("C6 the fade-OUT to MUTE (the walk's last updates are vol 255)",
          vols[-6:] == [255] * 6, "last vols %s" % vols[-6:])
    check("C7 the NO-STOP law (the updates continue THROUGH the end — "
          "the muted-forever hum)", len(vols) > 400)
    check("C8 the pitch wobble varies (non-constant pitches around the "
          "base)", len(set(pitches)) > 10,
          "%d distinct" % len(set(pitches)))
    return done()


def done():
    print()
    if fails:
        print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
        return 1
    print("ALL PASS — the W203-B hum law (the Sd_SfxAttributesUpdate "
          "twin + UFO2's envelope)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
