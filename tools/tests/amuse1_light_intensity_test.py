#!/usr/bin/env python3
"""amuse1_light_intensity_test.py — W161-F4 gate: AMUSE1's three
g_SysWork.lightIntensity writes (map6_s04_2.c) are compiled, carried,
and fired.

Decomp law (src/maps/map6_s04/map6_s04_2.c):
  :2473  case 0   g_SysWork.lightIntensity = Q12(0.5f)     -> 2048
  :2621  case 21  g_SysWork.lightIntensity = Q12(0.3594f)  -> 1472
  :2671  default  g_SysWork.lightIntensity = Q12(1.0f)     -> 4096
Q12(x) = TO_FIXED(x, 12) = (s32)((x) * (1 << 12))  (fixed_point.h:30,311),
a C cast that TRUNCATES toward zero.

Checks:
 1. driver_semantics.json AMUSE1.lightInts == the three rows above
    (step, q12, cite line).
 2. q12 == int(float32(literal) * 4096)  — the truncation law.
 3. src/sh1_dms_dr_tab.h emits k_semCLightInts with the three AMUSE1 rows.
 4. src/sh1_scene.c defines sh1_scene_light_intensity_set(q12) storing
    q12/4096 (the reader sh1_billboard.c multiplies by (int)(x*4096)).
 5. Runtime: the AMUSE1 cutscene run reaches the three writes (case 0,
    case 21, END), logged as "lightIntensity = Q12".
"""
import json, os, re, struct, subprocess, sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EXPECT = [  # (step, q12, raw literal, decomp line)
    (0, 2048, "Q12(0.5f)", 2473),
    (21, 1472, "Q12(0.3594f)", 2621),
    (-1, 4096, "Q12(1.0f)", 2671),
]


def f32(x):
    return struct.unpack("f", struct.pack("f", x))[0]


def main():
    fails = []

    d = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json"),
                       encoding="utf-8"))
    rows = d["drivers"]["AMUSE1"]["lightInts"]
    got = [(r["step"], r["q12"], r["raw"], int(re.search(r":(\d+) ", r["cite"]).group(1)))
           for r in rows]
    if got != EXPECT:
        fails.append("1 data rows %r != %r" % (got, EXPECT))

    for step, q12, raw, _ in EXPECT:
        lit = float(raw[4:-2])  # Q12(0.3594f) -> 0.3594
        trunc = int(f32(lit) * 4096.0)
        if trunc != q12:
            fails.append("2 truncation law %s: int(f32*4096)=%d != %d" % (raw, trunc, q12))

    hdr = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"), encoding="utf-8").read()
    m = re.search(r"k_semCLightInts\[\] = \{(.*?)\};", hdr, re.S)
    if not m:
        fails.append("3 k_semCLightInts missing from sh1_dms_dr_tab.h")
    else:
        for step, q12, _, _ in EXPECT:
            if not re.search(r'\{ "AMUSE1", %d, 0, %d \}' % (step, q12), m.group(1)):
                fails.append("3 header row AMUSE1 step %d q12 %d missing" % (step, q12))

    sc = open(os.path.join(REPO, "src", "sh1_scene.c"), encoding="utf-8").read()
    if not re.search(r"void sh1_scene_light_intensity_set\(int q12\)\s*\{\s*"
                     r"g_sh1xLightFlicker = \(float\)q12 / 4096\.0f;", sc):
        fails.append("4 sh1_scene_light_intensity_set missing or wrong")

    fog = os.path.join(REPO, "fog_poc")
    if not os.path.exists(fog):
        fails.append("5 fog_poc not built")
    else:
        out = subprocess.run(
            [fog, "--input", os.path.join(REPO, "input"),
             "--glb", "/home/user/glbs/APU0002.glb",
             "--cutscene", os.path.join(REPO, "input", "anim", "AMUSE1.DMS"),
             "--benchmark", "60000", "--fps", "60", "--verbose"],
            capture_output=True, text=True, errors="replace", timeout=600)
        log = out.stdout + out.stderr
        hits = re.findall(r"lightIntensity = Q12 (-?\d+)", log)
        if not hits:
            fails.append("5 runtime: no lightIntensity write logged")
        elif "2048" not in hits or "1472" not in hits or "4096" not in hits:
            fails.append("5 runtime: writes seen %r, need 2048, 1472 and 4096" % hits)

    for f in fails:
        print("FAIL", f)
    print("PASS" if not fails else "FAILED (%d)" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
