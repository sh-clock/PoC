#!/usr/bin/env python3
"""W92-c #340 (audit-v45/mapdata-clip-float) — python numeric repro.

Faithful transcription of src/sh1_mapdata.c sh1x_md_line (the --map-data-debug
overlay line drawer) in BOTH variants (origin/main int t0/t1 vs the PR's float
t0/t1), plus the walk bounded by a step counter — which is how the PR's
introduced defect shows up in python (the C loop has no bound).
"""
W, H = 320, 224
STEP_CAP = 10_000_000

def md_line(x0, y0, x1, y1, float_ts, recompute_after_endclip=False, W=W, H=H):
    xmin, xmax, ymin, ymax = -2, W + 2, -2, H + 2
    x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = (0.0, 1.0) if float_ts else (0, 1)
    p = [-dx, dx, -dy, dy]
    q = [x0 - xmin, xmax - x0, y0 - ymin, ymax - y0]
    for k in range(4):
        if p[k] == 0:
            if q[k] < 0: return set()          # parallel + outside
        else:
            tk = q[k] / p[k]
            if p[k] < 0:
                if tk > t1: return set()
                if tk > t0: t0 = int(tk) if not float_ts else tk
            else:
                if tk < t0: return set()
                if tk < t1: t1 = int(tk) if not float_ts else tk
    if t1 < 1:
        x1 = x0 + int(dx * t1); y1 = y0 + int(dy * t1)
        if recompute_after_endclip: dx, dy = x1 - x0, y1 - y0
    if t0 > 0:
        x0 += int(dx * t0); y0 += int(dy * t0)
        dx, dy = x1 - x0, y1 - y0
    adx, ady = abs(dx), abs(dy)
    sx = 1 if dx > 0 else -1; sy = 1 if dy > 0 else -1
    err = adx - ady
    lit = set(); steps = 0
    while True:
        if 0 <= x0 < W and 0 <= y0 < H: lit.add((x0, y0))
        if x0 == x1 and y0 == y1: return lit, steps, True
        e2 = err << 1
        if e2 > -ady: err -= ady; x0 += sx
        if e2 < adx:  err += adx; y0 += sy
        steps += 1
        if steps > STEP_CAP: return lit, steps, False   # would loop forever in C

fails = 0
def check(name, ok, detail=""):
    global fails
    if not ok: fails += 1
    print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail else ""))

# --- the PR's own repro: (100,100)->(5000,100) END clip --------------------
old = md_line(100, 100, 5000, 100, float_ts=False)
new = md_line(100, 100, 5000, 100, float_ts=True)
print(f"probe 1 (100,100)->(5000,100) END clip: old(int t) = {len(old[0]) if isinstance(old[0],set) else old} px")
print(f"                                        new(float t) = {len(new[0])} px, terminated={new[2]} after {new[1]} steps")
check("old int t0/t1 collapses the clipped line to 1 px", len(old[0]) == 1)
check("new float t0/t1 spans the full visible span (~223 px)", 220 <= len(new[0]) <= 226)

# --- START trim: (-5000,100)->(100,100) ------------------------------------
old2 = md_line(-5000, 100, 100, 100, float_ts=False)
new2 = md_line(-5000, 100, 100, 100, float_ts=True)
print(f"probe 2 (-5000,100)->(100,100) START trim: old = {len(old2[0])} px lit (t0 truncated to 0, walks the whole "
      f"off-screen span: {old2[1]} steps), new = {len(new2[0])} px, {new2[1]} steps")
check("new trims the walk to the visible span (101 px)", len(new2[0]) == 101)
check("new walks far fewer steps than old (trim works)", new2[1] < old2[1])

# --- pixel-neutral fully-inside --------------------------------------------
old3 = md_line(10, 10, 300, 200, float_ts=False)
new3 = md_line(10, 10, 300, 200, float_ts=True)
check("fully-inside line is pixel-neutral (old == new)", old3[0] == new3[0])

# --- the DIAGONAL END clip: the PR's introduced defect ---------------------
old4 = md_line(50, 50, 4000, 2500, float_ts=False)
new4 = md_line(50, 50, 4000, 2500, float_ts=True)
print(f"probe 4 (50,50)->(4000,2500) diag END clip: old = {len(old4[0])} px (truncated t1=0 -> collapse), "
      f"terminated={old4[2]}")
print(f"                                            new = {len(new4[0])} px when killed at {new4[1]:,} steps, "
      f"terminated={new4[2]}  <-- INFINITE LOOP in C (dx,dy not recomputed after the t1 clip)")
check("old terminates (truncation collapses to 1 px)", old4[2] and len(old4[0]) == 1)
check("NEW (the PR as-authored) NEVER TERMINATES on a diagonal END clip — the introduced hang",
      not new4[2])

# --- the remediation: recompute dx,dy after the END clip ------------------
fix4 = md_line(50, 50, 4000, 2500, float_ts=True, recompute_after_endclip=True)
print(f"probe 4 with dx,dy recomputed after the END clip: {len(fix4[0])} px, terminated={fix4[2]} after {fix4[1]} steps")
check("recomputation after the END clip terminates and draws the diagonal span "
      "(true clip point (324,219): ~275 steps, ~270 lit inside the 320-wide fb)",
      fix4[2] and 265 <= len(fix4[0]) <= 280)

# --- confirm the C fix's float types in the patched source -----------------
import sys
src = open(sys.argv[1] if len(sys.argv) > 1 else "src/sh1_mapdata.c").read()
check("src declares 'float t0 = 0.0f, t1 = 1.0f;'", "float t0 = 0.0f, t1 = 1.0f;" in src)
check("no int-cast on the t0/t1 assignments", "t0 = (int)tk" not in src and "t1 = (int)tk" not in src)
check("float comparisons used ('if (t1 < 1.0f)')", "if (t1 < 1.0f)" in src)
check("DEFECT PRESENT: dx,dy recomputed ONLY inside 'if (t0 > 0.0f)'",
      "dx = x1 - x0; dy = y1 - y0;" in src.split("if (t0 > 0.0f)")[1].split("int adx")[0]
      and "dx = x1 - x0" not in src.split("if (t1 < 1.0f)")[1].split("if (t0 > 0.0f)")[0])

print()
print("MAPDATA CLIP FLOAT REPRO:", "PASS" if fails == 0 else f"FAIL ({fails})")
raise SystemExit(1 if fails else 0)
