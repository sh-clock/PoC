#!/usr/bin/env python3
"""W92-c #339 (audit-v45/selfview-pan) — python re-derivation of the y-down->y-up mirror.

Ground truth (read this session, not guessed):
  decomp vw_calc.c:851-859 vwAngleToVector:
      entou_r = Q12_MULT(r, cos(vx)); vec->vy = -r*sin(vx)   <- engine Y is DOWN
      vec->vx = entou_r*sin(vy);    vec->vz = entou_r*cos(vy)
  decomp vc_util.c:265-280 (vcSetRefPosAndCamPosAngByPad):
      Pad RIGHT held -> cam_ang.vy += g_VBlanks * V_BLANKS_MULT  (= 2*11 = +22 q3_12/tick)
  PoC src/sh1_playback_selfview.c:795-810 (r2view_pose):
      F = (cos(vx)sin(vy), sin(vx), cos(vx)cos(vy))  <- y-UP (positive pitch up)
      up0 = +Y, right = F x up0
"""
import math

def cross(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
def dot(a, b):
    return sum(x*y for x, y in zip(a, b))

fails = 0
print("== engine basis (y-DOWN, vwAngleToVector; screen-down d=(0,1,0); right = d x f) ==")
for deg in range(0, 360, 30):
    vy = math.radians(deg)
    f = (math.sin(vy), 0.0, math.cos(vy))          # pitch vx=0
    d = (0.0, 1.0, 0.0)                             # engine screen-down = +Y
    right = cross(d, f)
    dF = (math.cos(vy), 0.0, -math.sin(vy))         # dF/d(+vy)
    s = dot(dF, right)
    if s <= 1e-9: fails += 1
    print(f"  vy={deg:3d}  dot(dF/d+vy, right)={s:+.3f}")
print("   ==> engine +vy pans screen-RIGHT (dot=+1 always); engine RIGHT pad = +22/tick")

print("== PoC basis (y-UP, sh1_playback_selfview.c:795-810; up0=+Y; right = f x up0) ==")
for deg in range(0, 360, 30):
    vy = math.radians(deg)
    f = (math.sin(vy), 0.0, math.cos(vy))          # pitch vx=0
    up0 = (0.0, 1.0, 0.0)
    right = cross(f, up0)
    dF = (math.cos(vy), 0.0, -math.sin(vy))
    s = dot(dF, right)
    if s >= -1e-9: fails += 1
    print(f"  vy={deg:3d}  dot(dF/d+vy, right)={s:+.3f}")
print("   ==> PoC +vy pans screen-LEFT (dot=-1 always): the y-down->y-up mirror")

print()
print("VERDICT: engine RIGHT pad = +vy = screen-RIGHT; feeding +dy into the y-up PoC")
print("         basis pans screen-LEFT (inverted). The PR's swap (inR -> -dy) is the")
print("         correct compensation; pre-fix (inR -> +dy) is inverted.")
print("SELFVIEW PAN SIGN RE-DERIVATION:", "PASS" if fails == 0 else f"FAIL ({fails})")
raise SystemExit(1 if fails else 0)
