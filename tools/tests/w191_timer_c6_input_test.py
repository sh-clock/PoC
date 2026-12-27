#!/usr/bin/env python3
"""w191_timer_c6_input_test.py — W191: the timer_C6 INPUT-scaling gate.

THE LAW (the decomp, verbatim — WorldGfx_CharaDraw,
src/bodyprog/world/draw.c:1250-1292): the chara fade timer swaps the
SCALED tint in as the whole chara draw's lighting input while
timer != 0, and restores the world tint after the draw:

    timer = CLAMP(timer, Q12(0.0f), Q12(1.0f));                    :1257
    if (timer != Q12(0.0f)) {                                       :1269
        tintColor = g_WorldEnvRenderWork.worldTintColor;            :1270
        WorldEnvRender_WorldLightingParamSet(lightMode, wLI, maxB,
            Q12_MULT_PRECISE(Q12(1.0f) - timer, worldTintColor.r) << 5,
            ... g/b ..., screenBrightness);                         :1271-1277
    }
    func_80045534(...);          /* the chara draw — the GTE chains */:1280
    if (timer != Q12(0.0f)) {                                       :1281
        WorldEnvRender_WorldLightingParamSet(..., tintColor.r << 5, ...); :1282-1286
    }

Q12_MULT_PRECISE = ((s64)a*b)>>12 (include/bodyprog/math/fixed_point.h:196-197);
WorldEnvRender_WorldLightingParamSet stores worldTintColor.r = tintR >> 5
(gfx/bodyprog_80055028.c:178) so the <<5/>>5 roundtrip is value-neutral:
the chain input is sc = ((4096 - timer) * tint) >> 12. The 8-bit
saturation lives at the END of the GTE chains (dpcl/dpcs ->
TruncateRGB), so the engine HOLDS a saturated 255 until the scaled
input itself leaves the band; the enum-0 pre-pass re-runs on the
scaled tint (Gfx_MeshDraw field_8 = dpsc(sc, 4096-wLI) =
sat8(sc*wLI/4096), bodyprog_80056D8C.c:681-686).

THE DEFECT THIS GATE PINS (fixed in W191, src/sh1_render.c): the port
applied the (1 - timer) product to the chain OUTPUT —
    vcol = (sat8(chain(tint)) * f) >> 12
— which (a) dimmed saturated verts linearly from t=0 where the engine
holds them at 255, and (b) floors in the other order in the unsaturated
band (the LSB class). The numeric proof is the C harness
(tools/tests/w191_timer_c6_input_harness.c, the w130 verbatim-
transcription pattern — its chains are checked against the real
src/sh1_env.c at runtime).

Checks:
  A. the decomp law re-derived live from the checkout (SH1_DECOMP or
     the sibling ../decomp checkout): the CLAMP, the scaled-tint
     param form, the restore, the >>5 store, Q12_MULT_PRECISE.
  B. the PoC source: the four tint-input sites use the scaled inputs
     (tintS / tintEffS) computed by the item-level W191 block; the
     pre-W191 output-scale tail is GONE.
  C. the numeric gate: compile + run the C harness (ALL PASS required).
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DEC = os.environ.get(
    "SH1_DECOMP",
    "/home/z/my-project/audit/decomp"
    if os.path.isdir("/home/z/my-project/audit/decomp")
    else os.path.join(os.path.dirname(REPO), "decomp"),
)

failures = []


def ok(cond, msg):
    print("[%s] %s" % ("PASS" if cond else "FAIL", msg))
    if not cond:
        failures.append(msg)
    return cond


def read(p):
    with open(p, "r", errors="replace") as f:
        return f.read()


# ---------------- A. the decomp law, live ----------------
DRAW = os.path.join(DEC, "src", "bodyprog", "world", "draw.c")
P550 = os.path.join(DEC, "src", "bodyprog", "gfx", "bodyprog_80055028.c")
FP = os.path.join(DEC, "include", "bodyprog", "math", "fixed_point.h")

if os.path.isfile(DRAW) and os.path.isfile(P550) and os.path.isfile(FP):
    d = read(DRAW)
    ok("timer = CLAMP(timer, Q12(0.0f), Q12(1.0f));" in d,
       "A1. draw.c: the timer CLAMP(0, 1) before the swap (:1257)")
    ok("Q12_MULT_PRECISE(Q12(1.0f) - timer, "
       "g_WorldEnvRenderWork.worldTintColor.r) << 5" in d,
       "A2. draw.c: the scaled-tint INPUT param form — "
       "Q12_MULT_PRECISE(1-timer, tint.r) << 5 (:1271-1277)")
    ok(d.count("WorldEnvRender_WorldLightingParamSet("
               "g_WorldEnvRenderWork.lightMode") == 2,
       "A3. draw.c: exactly the swap (:1274) + the restore (:1286) — "
       "two WorldLightingParamSet sites in the timer law")
    ok("tintColor.r << 5" in d,
       "A4. draw.c: the restore passes the SAVED unscaled tint (:1282)")
    p = read(P550)
    ok("g_WorldEnvRenderWork.worldTintColor.r = tintR >> 5;" in p,
       "A5. bodyprog_80055028.c:178: the >>5 store (the <<5/>>5 "
       "roundtrip is value-neutral — sc IS the chain input)")
    f = read(FP)
    ok("#define FP_MULTIPLY_PRECISE(a, b, shift) \\" in f and
       "((s32)(((s64)(a) * (s64)(b)) >> (shift)))" in f,
       "A6. fixed_point.h:196-197: Q12_MULT_PRECISE = ((s64)a*b)>>12")
else:
    print("[SKIP] A. the decomp law (%s absent)" % DRAW)

# ---------------- B. the PoC source law ----------------
R = os.path.join(REPO, "src", "sh1_render.c")
src = read(R)
ok("o->vcol[0] = gte_dpcl_fc0(tintS[0], lightIR, fogIR0);" in src and
   "o->vcol[2] = gte_dpcl_fc0(tintS[2], lightIR, fogIR0);" in src,
   "B1. the enum-1/2 fog-on DPCL sites take the scaled tint INPUT "
   "(tintS, draw.c:1271-1279)")
ok("o->vcol[0] = gte_dpcs_fc0(tintS[0], 4096 - (light << 5));" in src,
   "B2. the enum-1/2 fog-off DPCS sites take the scaled tint INPUT")
ok("o->vcol[0] = (tintEffS[0] * Tq12) >> 12;" in src,
   "B3. the enum-0 fog-on site uses the pre-pass re-run on the scaled "
   "tint (tintEffS, bodyprog_80056D8C.c:681-686)")
ok("o->vcol[0] = tintEffS[0];" in src,
   "B4. the enum-0 fog-off flat site uses tintEffS")
ok("int tintS[3], tintEffS[3];" in src and
   "(int64_t)env->worldTintColor[c]) >> 12" in src,
   "B5. the item-level W191 block: sc = ((s64)f*tint)>>12 "
   "(the Q12_MULT_PRECISE form)")
ok("(int64_t)env->field_20) / 4096" in src and
   "v < 0 ? 0 : (v > 0xFF ? 0xFF : v)" in src,
   "B6. the enum-0 recompute: sat8(sc*wLI/4096)")
ok("o->vcol[0] = (o->vcol[0] * f) >> 12;" not in src,
   "B7. the pre-W191 OUTPUT-scale tail is GONE (the defect form)")
ok("The world tint restores after the draw (draw.c:1284-" in src,
   "B8. the law comment cites the engine's swap/restore (:1284-1291)")

# ---------------- C. the numeric gate ----------------
h = os.path.join(HERE, "w191_timer_c6_input_harness.c")
exe = "/tmp/w191_timer_c6_input_harness"
try:
    b = subprocess.run(
        ["cc", "-O2", "-std=c99", "-Wall", "-Wextra",
         "-Wno-unused-function", "-o", exe, h, "-lm"],
        capture_output=True, text=True, timeout=300)
    ok(b.returncode == 0, "C1. the harness compiles clean %s"
       % (b.stderr.strip()[:200] if b.returncode else ""))
    if b.returncode == 0:
        r = subprocess.run([exe], capture_output=True, text=True,
                           timeout=300, cwd=REPO)
        ok(r.returncode == 0 and "ALL PASS" in r.stdout,
           "C2. the numeric battery (1717 checks): the engine "
           "input-scaling form vs the pre-W191 output-scale form — "
           "%s" % (r.stdout.strip().splitlines()[-1]
                   if r.stdout.strip() else "(no output)"))
except Exception as e:  # noqa: BLE001
    ok(False, "C. the harness run: %s" % e)

print("w191_timer_c6_input_test: %s"
      % ("FAIL (%d)" % len(failures) if failures else "ALL PASS"))
sys.exit(1 if failures else 0)
