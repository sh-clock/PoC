#!/usr/bin/env python3
"""w149_camtrack_xa_bgm_duck_gate.py — W149 camtrack player gate.

Verifies the decomp's XA voice-line BGM duck law in tools/camtrack.html
(volumeBgm / volumeBgmToSet on the 0..40 scale, sd_call.c:861-866 /
:1128-1133 / :1688 / :1764-1781 / :726-727), and runs the ACTUAL JS
sh1xBgmXaDuck + sh1xBgmMixGain functions in Node to prove the 15-update
40 -> 24 ramp, the restore, the fade guard, and value-neutrality at 40/40.

usage: python3 -I w149_camtrack_xa_bgm_duck_gate.py [POOROOT] [DECOMP_ROOT]
exit 0 = all PASS, 1 = any FAIL
"""
import os, re, subprocess, sys, tempfile

ROOT = sys.argv[1] if len(sys.argv) > 1 else "/home/user/PoC"
DEC = sys.argv[2] if len(sys.argv) > 2 else "/home/user/decomp"
CAM = os.path.join(ROOT, "tools", "camtrack.html")
sd = open(os.path.join(DEC, "src", "bodyprog", "sound", "sd_call.c")).read()
cam = open(CAM).read()
fails = []

def check(label, cond, detail=""):
    print("[%s] %s%s" % ("PASS" if cond else "FAIL", label,
                         (" — " + detail) if detail else ""))
    if not cond:
        fails.append(label)

check("decomp sd_call.c:861-866 target 24", "gSDVolConfig.volumeBgm = 24;" in sd)
check("decomp sd_call.c:1128-1133 restore 40", "gSDVolConfig.volumeBgm = 40;" in sd)
check("decomp sd_call.c:1688 VOL_EPSILON", "VOL_EPSILON Q7(1.0f / 64.0f)" in sd)

# extract the exact JS functions from camtrack.html
def js_fn(name):
    m = re.search(r"^function %s\([^\n]*\n(?:.*?\n)*?^}" % re.escape(name),
                  cam, re.M)
    return m.group(0) if m else None

duck = js_fn("sh1xBgmXaDuck")
mix = js_fn("sh1xBgmMixGain")
layers = js_fn("sh1xBgmLayersTick")
check("JS sh1xBgmXaDuck present", bool(duck))
check("JS sh1xBgmMixGain present", bool(mix))
check("JS sh1xBgmLayersTick present", bool(layers))
check("JS constants 40/24/2", all(re.search(p, cam) for p in
      [r"SH1X_BGM_VOL_FULL = 40", r"SH1X_BGM_VOL_XA\s*=\s*24",
       r"SH1X_BGM_VOL_EPS\s*=\s*2"]))
check("JS 30 Hz smoothing", "b.volAccum += dt * 30.0" in cam)
check("JS fade guard", "b.sdFadeSpeed !== 0" in cam)
check("JS voices fire arms duck", "sh1xBgmXaDuck(1);" in cam)
check("JS voices stop/end restores", cam.count("sh1xBgmXaDuck(0);") >= 3)
check("JS new song resets both", "b.volTarget = SH1X_BGM_VOL_FULL;" in cam and
      "b.volSet = SH1X_BGM_VOL_FULL;" in cam)

if duck and mix and layers:
    consts = "\n".join(re.findall(r"^const SH1X_BGM_VOL_(?:FULL|XA|EPS)\s*=.*?;", cam, re.M))
    harness = consts + """
const sh1xBgm = { volTarget: 40, volSet: 40, volT: null, volAccum: 0,
                  sdFadeSpeed: 0, layerVol: null, fadeT: 0, live: [], data: null };
%s
%s
%s
/* 1. value-neutral at full scale (legacy + layer-law forms) */
const legacy = { hasLayerLaw: false };
const law = { hasLayerLaw: true, layerCh: [0,1,2,3,4,5,6,7] };
sh1xBgm.layerVol = [1, 1, 1, 1, 1, 1, 1, 1];
if (sh1xBgmMixGain(legacy, 0, 0.25) !== 0.25) throw new Error('legacy not neutral');
if (Math.abs(sh1xBgmMixGain(law, 1, 0.25) - 0.25) > 1e-12) throw new Error('law not neutral');
/* 2. duck fire: 40 -> 24 in 15 updates of 1/30 s (prime the frame clock
 *    first — in playback the BGM walk is already running) */
let t = 0;
sh1xBgmLayersTick(t);
sh1xBgmXaDuck(1);
if (sh1xBgm.volTarget !== 24) throw new Error('duck target');
let n = 0;
while (sh1xBgm.volSet !== 24 && n < 64) { n++; t += 1.0/30.0; sh1xBgmLayersTick(t); }
if (n !== 15) throw new Error('duck ramp updates ' + n);
if (Math.abs(sh1xBgmMixGain(legacy, 0, 0.25) - 0.25 * 24/40) > 1e-12)
  throw new Error('ducked gain wrong');
/* 3. fade guard: while sdFadeSpeed != 0 the duck arm stands down */
sh1xBgm.sdFadeSpeed = 2;
sh1xBgmXaDuck(0);
if (sh1xBgm.volTarget !== 24) throw new Error('fade guard failed');
sh1xBgm.sdFadeSpeed = 0;
/* 4. restore: 24 -> 40 in 15 updates */
sh1xBgmXaDuck(0);
n = 0;
while (sh1xBgm.volSet !== 40 && n < 64) { n++; t += 1.0/30.0; sh1xBgmLayersTick(t); }
if (n !== 15) throw new Error('restore ramp updates ' + n);
console.log('JS_LAW_OK 15/15');
""" % (duck, mix, layers)
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(harness)
        path = f.name
    p = subprocess.run(["node", path], capture_output=True, text=True)
    check("JS law differential (15-update duck/restore, guard, neutrality)",
          p.returncode == 0 and "JS_LAW_OK 15/15" in p.stdout,
          (p.stdout + p.stderr).strip()[:300])
    os.unlink(path)

print("w149_camtrack_xa_bgm_duck_gate:", "ALL PASS" if not fails else "%d FAIL" % len(fails))
sys.exit(1 if fails else 0)
