# W92-b run 2 (resume): independent numeric proof of PR #338 snow-barycentric.
# Reproduces snow_gnd_tri_at's exact formulas (src/sh1_snow.c:170-181 on main)
# and compares the OLD pairing (l1*ay+l2*by+l3*cy) vs the PR pairing
# (l3*ay+l1*by+l2*cy) against the decomp ground truth: the IPD polygon
# surface plane (Ipd_FloorHeightGet, collision.c:2024-2034 =
#   h = slopedFloorHeight + gradX*(x-x0) + gradZ*(z-z0),
# the unique plane through the triangle's vertices).
def gnd_tri_at(A, B, C, P, new):
    ax,ay,az = A; bx,by,bz = B; cx,cy,cz = C; px,pz = P
    den = (bx-ax)*(cz-az) - (cx-ax)*(bz-az)
    l1 = ((px-ax)*(cz-az) - (cx-ax)*(pz-az)) / den
    l2 = ((bx-ax)*(pz-az) - (bz-az)*(px-ax)) / den
    l3 = 1.0 - l1 - l2
    if l1 < -0.001 or l2 < -0.001 or l3 < -0.001: return None, (l1,l2,l3)
    h = (l3*ay + l1*by + l2*cy) if new else (l1*ay + l2*by + l3*cy)
    return h, (l1,l2,l3)

def plane_height(A, B, C, P):
    u = [B[i]-A[i] for i in range(3)]
    v = [C[i]-A[i] for i in range(3)]
    n = [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]]
    px,pz = P
    return A[1] - (n[0]*(px-A[0]) + n[2]*(pz-A[2]))/n[1]

A=(0,0,0); B=(4,2,0); C=(0,4,3); P=(1.2,0.8)
old,w = gnd_tri_at(A,B,C,P,new=False); new,w2 = gnd_tri_at(A,B,C,P,new=True); plane = plane_height(A,B,C,P)
print("weights l1(B),l2(C),l3(A) =", tuple(round(x,6) for x in w))
print("reconstruction XZ of A+l1*(B-A)+l2*(C-A):", (0+w[0]*4+w[1]*0, 0+w[0]*0+w[1]*3), "== (1.2, 0.8)")
print("OLD (main) l1*ay+l2*by+l3*cy =", old)
print("NEW (PR)   l3*ay+l1*by+l2*cy =", new)
print("decomp plane h(P)            =", plane)
assert abs(new-plane) < 1e-12, "PR != plane"
assert abs(old-plane) > 0.5, "old should be wrong"
for name, Pt in [("A",(0,0)),("B",(4,0)),("C",(0,3))]:
    o,_ = gnd_tri_at(A,B,C,Pt,new=False); n_,_ = gnd_tri_at(A,B,C,Pt,new=True)
    print(f"at P={name}: old={o:.6f} new={n_:.6f}  true height of {name}")
import random
random.seed(42)
mx = 0; cnt = 0
for _ in range(20000):
    tri = [(random.uniform(-5,5), random.uniform(-2,2), random.uniform(-5,5)) for _ in range(3)]
    if abs(tri[0][1]-tri[1][1]) + abs(tri[1][1]-tri[2][1]) + abs(tri[0][1]-tri[2][1]) < 1e-6: continue
    u=(tri[1][0]-tri[0][0], tri[1][2]-tri[0][2]); v=(tri[2][0]-tri[0][0], tri[2][2]-tri[0][2])
    s,t = random.uniform(0.05,0.45), random.uniform(0.05,0.45)
    if s+t > 0.95: continue
    Pt = (tri[0][0]+s*u[0]+t*v[0], tri[0][2]+s*u[1]+t*v[1])
    o,_w = gnd_tri_at(*tri, Pt, new=False); n_,_ = gnd_tri_at(*tri, Pt, new=True); pl = plane_height(*tri, Pt)
    assert n_ is not None and abs(n_-pl) < 1e-9, (tri, Pt, n_, pl)
    mx = max(mx, abs(o-pl)); cnt += 1
print(f"fuzz: {cnt} random triangles, PR form == plane eval exactly (1e-9); max |old - plane| =", round(mx,4))
