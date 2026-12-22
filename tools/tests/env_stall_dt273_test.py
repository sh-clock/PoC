#!/usr/bin/env python3
"""env_stall_dt273_test.py — W136: the env stall-frame dt 273 law.

THE ENGINE LAW (read LIVE from the decomp by this gate, never hardcoded):
  * WorldEnv_Update() runs ONCE per MainLoop iteration
    (src/bodyprog/events/game_sys_states.c, inside the not-paused block).
  * A frame spanning >= 2 tick-times is ONE stall iteration:
    g_VBlanks = MIN(g_VBlanks, V_BLANKS_MAX) and
    vCount    = MIN(GsGetVcount(), H_BLANKS_PER_FRAME_MIN)
    -> g_DeltaTime = Q12_MULT(vCount, H_BLANKS_Q12_TO_SEC_SCALE) = 273
    (src/bodyprog/sys/game_main.c MainLoop, the #define chain :125-136
    evaluated at :284-292).
  * The flashlight easing is ONE multiply per update:
    flashlightIntensity += Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 4.0f)
    (src/bodyprog/world/effects.c WorldEnv_Update) ->
    (273 * Q12(4.0)) >> 12 = 1092 per STALL frame; 544 per normal tick.

THE BUG THIS GATES (W136, pre-fix): the live window's stall frame fell
through to sh_env_sync_live, whose absolute-time grid fired TWO
sh_env_tick(136) calls — easing 2x544 = 1088, the preset blend and the
flashEffect one-shot evaluated twice (a coincident lightning flash was
consumed by the first tick and erased by the second's re-blend).
sh_env_sync_live_stall (sh1_billboard.c) is the fix: ONE sh_env_tick with
dt 273, grid +2.

THE GATE: drives the X11 window at --fps 15 under Xvfb — every presented
frame spans 2 tick-times, so the stall branch fires every frame (the
V_BLANKS_MAX mirror caps pending at 2 ticks) — and asserts from
--env-dump:
  1. the decomp constants are parsed and derived LIVE (1052/1063 -> 273,
     -> fi step 1092; the easing line asserted present in effects.c);
  2. every dump line advances the tick grid by exactly 2 (ONE env tick
     per 2-tick stall frame; the pre-fix form emitted TWO +1 lines);
  3. during the boot flashlight ramp, fi advances by exactly 1092 per
     line (never the pre-fix 2x544 pair).

Usage: python3 tools/tests/env_stall_dt273_test.py <binary> [outdir]
Exit code 0 = ALL PASS.
"""
import os, re, subprocess, sys, time, shutil

BIN = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else None
OUT = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else "/tmp/env_stall_dt273"
XVFB_DISPLAY = ":97"
if not BIN or not os.path.exists(BIN):
    print("usage: env_stall_dt273_test.py <binary> [outdir]")
    sys.exit(2)

# ---------------------------------------------------------------- decomp root
def find_decomp():
    cands = [os.environ.get("SH1_DECOMP", ""),
             "/home/z/my-project/silent-hill-decomp",
             os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
                 os.path.abspath(__file__)))), "silent-hill-decomp"),
             "/home/z/my-project/repos/silent-hill-decomp"]
    for c in cands:
        if c and os.path.isfile(os.path.join(c, "src/bodyprog/sys/game_main.c")):
            return c
    print("FAIL: silent-hill-decomp not found (set SH1_DECOMP)")
    sys.exit(2)

DEC = find_decomp()

def read(p):
    return open(os.path.join(DEC, p), encoding="utf-8", errors="replace").read()

# --------------------------------------------- 1. the law, LIVE from decomp
gm = read("src/bodyprog/sys/game_main.c")
sd = read("include/bodyprog/screen/data.h")

def define_expr(name, *texts):
    for text in texts:
        m = re.search(r"#define\s+" + re.escape(name) + r"\s+(.+)", text)
        if m:
            v = re.sub(r"/\*.*?\*/", "", m.group(1))   # /* block comments */
            v = re.sub(r"//.*$", "", v)                 # // line comments
            v = v.strip()
            if v:
                return v
    raise AssertionError("decomp: #define %s not found" % name)

def c_eval(expr, known):
    """Evaluate a decomp #define expression with C semantics: divisions are
    INTEGER unless the expression carries a float marker ((float)/Q12(1.0f)),
    (float)/(s32) casts dropped for evaluation, Q12(1.0f) -> 4096."""
    is_float = ("(float)" in expr) or ("Q12(1.0f)" in expr)
    e = re.sub(r"\(float\)|\(s32\)", "", expr)
    e = re.sub(r"Q12\(\s*1\.0f?\s*\)", "4096", e)
    e = re.sub(r"(\d)\.0f?\b", r"\1", e)          # 4.0f -> 4
    if not is_float:
        e = e.replace("/", "//")                  # C integer division
    while e.startswith("(") and e.endswith(")"):
        inner = e[1:-1]                            # strip ONE outer wrapper
        depth = 0; ok = True
        for ch in inner:
            depth += (ch == "(") - (ch == ")")
            if depth < 0:
                ok = False; break
        if not ok or depth != 0:
            break
        e = inner.strip()
    return eval(e, {"__builtins__": {}}, dict(known))

known = {}
# TICKS_PER_SECOND lives in screen/data.h; the rest in game_main.c MainLoop
for nm in ("TICKS_PER_SECOND", "H_BLANKS_PER_SECOND", "TICKS_PER_SECOND_MIN",
           "H_BLANKS_PER_TICK", "H_BLANKS_PER_FRAME_MIN"):
    known[nm] = c_eval(define_expr(nm, sd, gm), known)
# H_BLANKS_Q12_TO_SEC_SCALE = (s32)(conv * Q12(1.0f)) — the (s32) TRUNCATION
conv = c_eval(define_expr("H_BLANKS_TO_SEC_CONVERSION_FACTOR", gm), known)
scale = int(conv * (1 << 12))                        # 1063 (C float->s32 trunc)
V_BLANKS_MAX = c_eval(define_expr("V_BLANKS_MAX", gm), known)

Q12_1 = 1 << 12
hb_frame_min = known["H_BLANKS_PER_FRAME_MIN"]               # 1052
stall_dt   = (hb_frame_min * scale) >> 12                    # 273
fi_stall   = (stall_dt * (Q12_1 * 4)) >> 12                  # 1092 (dt * Q12(4.0))
# the NORMAL tick: g_IntervalVBlanks = 2 (game_sys_states.c) ->
# vCount = 2 * H_BLANKS_PER_TICK = 526 -> dt 136 -> fi 544
gss_raw = read("src/bodyprog/events/game_sys_states.c")
ivm = re.search(r"g_IntervalVBlanks\s*=\s*(\d+)", gss_raw)
assert ivm, "decomp game_sys_states.c: g_IntervalVBlanks init not found"
interval_vblanks = int(ivm.group(1))                         # 2
normal_dt  = (interval_vblanks * known["H_BLANKS_PER_TICK"] * scale) >> 12   # 136
fi_normal  = (normal_dt * (Q12_1 * 4)) >> 12                 # 544

eff = read("src/bodyprog/world/effects.c")
assert re.search(r"flashlightIntensity\s*\+=\s*Q12_MULT_FLOAT_PRECISE"
                 r"\(\s*g_DeltaTime\s*,\s*4\.0f\s*\)", eff), \
    "decomp effects.c: the easing line (Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 4.0f)) not found"
gss = read("src/bodyprog/events/game_sys_states.c")
assert re.search(r"\bWorldEnv_Update\s*\(\s*\)", gss), \
    "decomp game_sys_states.c: WorldEnv_Update() call not found"

assert (hb_frame_min, scale, V_BLANKS_MAX, stall_dt, fi_stall, fi_normal) \
       == (1052, 1063, 4, 273, 1092, 544), \
    "decomp constant derivation changed: %r" % ((hb_frame_min, scale,
        V_BLANKS_MAX, stall_dt, fi_stall, fi_normal),)
print("decomp law LIVE: H_BLANKS_PER_FRAME_MIN=%d SCALE=%d V_BLANKS_MAX=%d"
      " -> stall dt=%d -> fi step %d (normal tick dt=%d -> %d)"
      % (hb_frame_min, scale, V_BLANKS_MAX, stall_dt, fi_stall, normal_dt, fi_normal))

# ------------------------------------------------------------- 2. the run
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT)
xvfb = subprocess.Popen(["Xvfb", XVFB_DISPLAY, "-screen", "0", "1280x720x24"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)
if not os.path.islink(OUT + "/input"):
    os.symlink(os.path.dirname(BIN) + "/input", OUT + "/input")
env = dict(os.environ, DISPLAY=XVFB_DISPLAY, FOGPOC_X11="1")
t0 = time.time()
app = subprocess.Popen(
    ["stdbuf", "-oL", BIN, "--res", "320x240", "--fps", "15", "--duration", "6",
     "--env-dump", OUT + "/env_dump.txt"],
    cwd=OUT, env=env,
    stdout=open(OUT + "/window.log", "w"), stderr=subprocess.STDOUT)
rc = app.wait(timeout=40)
xvfb.terminate(); xvfb.wait()
wall = time.time() - t0
print("window run: rc=%s wall=%.1fs" % (rc, wall))

dump_path = OUT + "/env_dump.txt"
if not os.path.exists(dump_path):
    print("FAIL: no env_dump.txt written (see window.log below)")
    print(open(OUT + "/window.log").read()[-2000:])
    sys.exit(1)

lines = [l for l in open(dump_path).read().splitlines() if l.startswith("env ")]
ticks = [int(re.search(r"tick=(\d+)", l).group(1)) for l in lines]
fis   = [int(re.search(r"fi=(\d+)", l).group(1)) for l in lines]
ons   = [int(re.search(r"on=(\d+)", l).group(1)) for l in lines]
print("env dump: %d lines, tick %d..%d" % (len(lines), ticks[0], ticks[-1]))
fails = []

# 3a. structural: every line = ONE stall frame = grid +2 (the pre-fix
#     double-tick emitted TWO +1 lines per frame). The FIRST line is the
#     by-design boot dt=0 prime (W102 A3-F2: "--shot + --env-dump wrote
#     only the boot dt=0 prime line") — tick 0, fi 0, no easing — drop it
#     when it is followed by another tick=0 line.
if len(ticks) > 1 and ticks[0] == ticks[1] == 0:
    lines, ticks, fis, ons = lines[1:], ticks[1:], fis[1:], ons[1:]
    print("boot dt=0 prime line dropped (tick 0, fi 0)")
deltas = [b - a for a, b in zip(ticks, ticks[1:])]
bad = [(i, d) for i, d in enumerate(deltas) if d != 2]
if bad:
    fails.append("tick grid: %d/%d line pairs did not advance +2 (first: %s)"
                 % (len(bad), len(deltas), bad[:4]))
ratio = (ticks[-1] - ticks[0]) / max(1, len(lines) - 1)
if ratio < 1.8:
    fails.append("ticks/lines ratio %.2f — the pre-fix double-tick "
                 "signature (expected ~2.0: one env tick per 2-tick frame)" % ratio)

# 3b. numeric: during the boot ramp (on==1, unclamped), fi step == 1092
#     (the final step clamps at 4096 — the engine's CLAMP law)
ramp = [(i, fis[i], fis[i + 1]) for i in range(len(fis) - 1)
        if ons[i] == 1 and fis[i] < 4096 and deltas[i] == 2]
bad_fi = [(i, a, b) for i, a, b in ramp
          if (b - a) != min(fi_stall, 4096 - a)]
if not ramp:
    fails.append("no unclamped flashlight-ramp line pairs found "
                 "(boot state unexpected: on=%s fi=%s)" % (ons[:4], fis[:4]))
elif bad_fi:
    fails.append("fi step during the stall ramp: %d/%d pairs != %d (first: %s)"
                 % (len(bad_fi), len(ramp), fi_stall, bad_fi[:4]))
else:
    print("fi ramp: %d stall line pairs, every step == %d" % (len(ramp), fi_stall))

print("ticks/lines ratio: %.2f | stall lines (+2): %d/%d"
      % (ratio, len(deltas) - len(bad), len(deltas)))
if fails:
    print("\nFAIL:")
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nALL PASS: the stall frame runs ONE env tick with dt %d "
      "(fi step %d), grid +2 per line — the engine's law" % (stall_dt, fi_stall))
