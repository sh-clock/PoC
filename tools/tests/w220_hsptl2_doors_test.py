#!/usr/bin/env python3
"""W220 gate: HSPTL2's TIME-GATED DOOR SFX — the last blocked class of
the W213-A4-1 "missing enemy/door SFX" family (map3_s06_2.c case 6
:194-212 + case 28 :325-333, func_800D0C14).

The engine law (decomp-verbatim): the case body accumulates
g_SysWork.sysStateStepData[0] += g_DeltaTime every tick it holds; the
door OPEN fires at D_800D2738==0 && !(stepData <= Q12(0.3f)), the CLOSE
at D_800D2738==1 && !(stepData <= Q12(1.6f)) within the SAME step-6
hold (independent sequential latches, one fire per tick), the counter++
per fire; case 28 is the CLOSE-only twin at > Q12(0.6f). The counter
re-seeds 0 in the PRECEDING case (:185/:321) and SysWork_StateStep-
Increment(0) ZEROES stepData (game.h:448-461) — the offsets count from
STEP ENTRY. Position &D_800D26F8 = the overlay-BIN-only VECTOR3
recovered as Q12(94.6, -1.2, 101.5) at MAP3_S06.BIN:0x9180 (VA
0x800D26F8 - the W120 base 0x800C9578; the same vector as HP1F03's
D_800D2530 + the engine's own literal at map3_s00_2.c:148).

Layers: A the JSON rows, B the compiled table + struct, C the BIN
provenance (re-reads the rip), D the C consumer law."""
import json, os, re, struct, sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RIP = "/home/z/my-project/sh1_assets/VIN/MAP3_S06.BIN"
PASS = FAIL = 0
FAILS = []
def ok(desc, cond, extra=""):
    global PASS, FAIL
    if cond: PASS += 1; print("PASS %s" % desc)
    else: FAIL += 1; FAILS.append(desc); print("FAIL %s %s" % (desc, extra))

def main():
    sem = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json")))
    rows = sem["drivers"]["HSPTL2"].get("sfxPoses") or []
    off = [r for r in rows if r.get("repeat") == "stepOffset"]
    ok("A1 HSPTL2 carries exactly 3 stepOffset rows", len(off) == 3, str(len(off)))
    exp = [(6, "Sfx_DoorOpen0", 1228, 0), (6, "Sfx_DoorClose0", 6553, 1),
           (28, "Sfx_DoorClose0", 2457, 0)]
    got = [(r["step"], r["sfxEnum"], r["offsetQ12"], r["latchOrder"]) for r in off]
    ok("A2 the rows are the exact engine law (steps/offsets/latches)", got == exp,
       str(got))
    ok("A3 the offsets are the Q12 truncations of 0.3/1.6/0.6",
       [r["offsetQ12"] for r in off] == [1228, 6553, 2457])
    ok("A4 counterVar = the D_800D2738 latch",
       all(r.get("counterVar") == "D_800D2738" for r in off))
    ok("A5 vol = Q8(0.5f) = 128 on all rows",
       all(r.get("volQ8") == 128 for r in off))
    ok("A6 position = the recovered D_800D26F8 Q12(94.6,-1.2,101.5)",
       all((r["xQ12"], r["yQ12"], r["zQ12"]) == (387481, -4915, 415744)
           for r in off))
    ok("A7 posSource cites the BIN provenance",
       all("MAP3_S06.BIN:0x9180" in str(r.get("posSource")) and
           "0x800D26F8" in str(r.get("posSource")) for r in off))
    ok("A8 cites land on the decomp sites",
       ["map3_s06_2.c:203" in r["cite"] or ":203" in r["cite"] for r in off] ==
       [True, False, False] and ":208" in off[1]["cite"] and
       ":331" in off[2]["cite"])

    drt = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"),
               encoding="utf-8", errors="ignore").read()
    ok("B1 struct carries offsetQ12 + latchOrder",
       "int16_t offsetQ12, latchOrder;" in drt)
    for step, sid, oq, lo in [(6, 1309, 1228, 0), (6, 1310, 6553, 1),
                              (28, 1310, 2457, 0)]:
        row = "    { %d, 0, %d, 387481, -4915, 415744, 128, 0, 0, 0, 0, 0, %d, %d }," % (
            step, sid, oq, lo)
        ok("B2 compiled row %s" % row.strip(), row in drt)

    if os.path.isfile(RIP):
        data = open(RIP, "rb").read()
        vx, vy, vz = struct.unpack_from("<iii", data, 0x9180)
        ok("C1 the rip re-reads the same vector (MAP3_S06.BIN:0x9180)",
           (vx, vy, vz) == (387481, -4915, 415744),
           str((vx, vy, vz)))
    else:
        print("SKIP C1 (rip not staged)")

    c = open(os.path.join(REPO, "src", "sh1_dms.c"),
             encoding="utf-8", errors="ignore").read()
    ok("D1 sem_sfxpos_fire skips the offset rows at step entry",
       "if (r->offsetQ12 > 0) continue;" in c)
    ok("D2 the offset tick exists + is called in the walk",
       "sem_sfxpos_offset_tick(p, step, dt);" in c and
       c.count("sem_sfxpos_offset_tick") >= 2)
    ok("D3 the step-entry reset law (the increment zeroes stepData)",
       "p->semSfxPosOffAccQ12 = 0;" in c)
    ok("D4 the once-per-entry latch + one-fire-per-tick law",
       "p->semSfxPosOffFired |= 1 << ord;" in c and
       "the if/else-if: ONE fire/tick" in c)
    ok("D5 the !(stepData <= T) engine comparison form",
       "!(acc <= hit->offsetQ12)" in c)

    print("\n%d pass, %d fail" % (PASS, FAIL))
    if FAILS: print("FAILED:", FAILS); return 1
    return 0

sys.exit(main())
