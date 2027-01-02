#!/usr/bin/env python3
"""w220_hsptl2_doors_test.py — W220 gate: HSPTL2's TIME-GATED DOOR SFX
(the last blocked class of the W213-A4-1 "missing enemy/door SFX" family;
map3_s06_2.c case 6 :193-212 + case 28 :323-333, func_800D0C14).

THE ENGINE LAW (decomp-verbatim): the case body accumulates
g_SysWork.sysStateStepData[0] += g_DeltaTime every tick it holds; the
door OPEN fires at D_800D2738==0 && !(stepData <= Q12(0.3f)), the CLOSE
at D_800D2738==1 && !(stepData <= Q12(1.6f)) within the SAME step-6
hold (sequential latches, one fire per tick — the if/else-if), the
counter++ per fire; case 28 is the CLOSE-only twin at > Q12(0.6f). The
counter re-seeds 0 in the PRECEDING case (:188/:317) and SysWork_
StateStepIncrement(0) ZEROES stepData (game.h:448-461) — the offsets
count FROM STEP ENTRY. Position &D_800D26F8 = the overlay-BIN-only
VECTOR3 = Q12(94.6, -1.2, 101.5) at MAP3_S06.BIN:0x9180 (VA 0x800D26F8
- the W120 base 0x800C9578; identical to the twin D_800D2530 (HP1F03)
and the engine's own literal at map3_s00_2.c:148).

THE AUTHORITY FLIP (W134-A9, sh1_audio.c:5708-5727 + the sfxPoses arm of
cs_walk_covered_ids :5567-5578): HEAD fired these doors from the W106
audio BED (tools/cutscene_audio_table.json HSPTL2 rows at=0.3/1.6/199.6).
The moment driver_semantics.json carries the ids, the bed twins
auto-suppress and the WALK becomes the sole authority — so a broken walk
would turn the doors SILENT (bed off, walk broken). Layer E asserts BOTH
sides at runtime: the walk fires the three doors at their time gates
(once each) AND the bed rows hand over (the [audio] ... suppressed
lines, exactly 1x 1309 + 2x 1310).

Layers: A the JSON rows, B the compiled table + struct, C the BIN
provenance re-read (env W220_HSPTL2_RIP; SKIPs loudly when unstaged),
D the C consumer law, E the E2E boot + the authority flip (env
W220_HSPTL2_GLB / glbs_all/HP0202.glb; SKIPs loudly when unstaged).

Usage: python3 tools/tests/w220_hsptl2_doors_test.py [BIN]
Exit 0 PASS / 1 FAIL.
"""
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
RIP = (os.environ.get("W220_HSPTL2_RIP")
       or "/home/z/my-project/sh1_assets/VIN/MAP3_S06.BIN")
GLB = (os.environ.get("W220_HSPTL2_GLB")
       or os.path.join(REPO, "glbs_all", "HP0202.glb"))

PASS = FAIL = SKIP = 0
FAILS = []


def ok(desc, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("PASS %s" % desc)
    else:
        FAIL += 1
        FAILS.append(desc)
        print("FAIL %s %s" % (desc, extra))


def skip(desc):
    global SKIP
    SKIP += 1
    print("SKIP %s" % desc)


# the three rows, the exact engine law (steps/ids/offsets/latches)
EXP = [(6, 1309, 1228, 0), (6, 1310, 6553, 1), (28, 1310, 2457, 0)]
EXP_ENUM = {1309: "Sfx_DoorOpen0", 1310: "Sfx_DoorClose0"}


def layer_a():
    sem = json.load(open(os.path.join(REPO, "tools",
                                      "driver_semantics.json")))
    rows = sem["drivers"]["HSPTL2"].get("sfxPoses") or []
    off = [r for r in rows if r.get("repeat") == "stepOffset"]
    ok("A1 HSPTL2 carries exactly 3 stepOffset rows", len(off) == 3,
       str(len(off)))
    got = [(r["step"], r["sfxId"], r["offsetQ12"], r["latchOrder"])
           for r in off]
    ok("A2 the rows are the exact engine law (steps/ids/offsets/latches)",
       got == [(s, i, o, l) for s, i, o, l in EXP], str(got))
    ok("A3 the offsets are the Q12 truncations of 0.3/1.6/0.6 s",
       [r["offsetQ12"] for r in off] == [1228, 6553, 2457])
    ok("A4 counterVar = the D_800D2738 latch",
       all(r.get("counterVar") == "D_800D2738" for r in off))
    ok("A5 vol = Q8(0.5f) = 128 on all rows",
       all(r.get("volQ8") == 128 for r in off))
    ok("A6 position = the recovered D_800D26F8 Q12(94.6,-1.2,101.5)",
       all((r["xQ12"], r["yQ12"], r["zQ12"]) == (387481, -4915, 415744)
           for r in off))
    ok("A7 posSource cites the BIN provenance",
       all("MAP3_S06.BIN:0x9180" in str(r.get("posSource"))
           and "0x800D26F8" in str(r.get("posSource")) for r in off))
    ok("A8 cites land on the decomp sites (:203/:208/:331)",
       [":203" in off[0]["cite"], ":208" in off[1]["cite"],
        ":331" in off[2]["cite"]] == [True, True, True],
       str([r["cite"] for r in off]))


def layer_b():
    drt = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"),
               encoding="utf-8", errors="ignore").read()
    ok("B1 struct carries offsetQ12 + latchOrder",
       "int16_t offsetQ12, latchOrder;" in drt)
    for step, sid, oq, lo in EXP:
        row = ("    { %d, 0, %d, 387481, -4915, 415744, 128, 0, 0, 0, "
               "0, 0, %d, %d }," % (step, sid, oq, lo))
        ok("B2 compiled row %s" % row.strip(), row in drt)
    seg = drt[drt.index("k_semCSfxPos[]"):drt.index("k_semCAnimFlags[]")]
    rows = [tuple(int(v) for v in
                  m.group(1).replace(" ", "").split(","))
            for m in re.finditer(r"\{([^{}]*)\}", seg)]
    both = [r for r in rows if r[8] > 0 and r[12] > 0]
    ok("B3 NO row holds BOTH the cooldown interval and the W220 offset "
       "(mutually exclusive repeat laws)", not both, str(both))


def layer_c():
    if not os.path.isfile(RIP):
        skip("C (the BIN provenance re-read): rip not staged at %s "
             "— set W220_HSPTL2_RIP (never a false pass)" % RIP)
        return
    data = open(RIP, "rb").read()
    vx, vy, vz = struct.unpack_from("<iii", data, 0x9180)
    ok("C1 the rip re-reads the same vector (MAP3_S06.BIN:0x9180)",
       (vx, vy, vz) == (387481, -4915, 415744), str((vx, vy, vz)))
    ok("C2 the VA math: 0x800D26F8 - the W120 base 0x800C9578 = the "
       "file offset 0x9180", 0x800D26F8 - 0x800C9578 == 0x9180)


def layer_d():
    c = open(os.path.join(REPO, "src", "sh1_dms.c"),
             encoding="utf-8", errors="ignore").read()
    ok("D1 sem_sfxpos_fire skips the offset rows at step entry",
       "if (r->offsetQ12 > 0) continue;" in c)
    ok("D2 the offset tick exists + is called in the walk",
       "sem_sfxpos_offset_tick(p, step, dt);" in c
       and c.count("sem_sfxpos_offset_tick") >= 2)
    ok("D3 the step-entry reset law (the increment zeroes stepData)",
       "p->semSfxPosOffAccQ12 = 0;" in c)
    ok("D4 the once-per-entry latch + one-fire-per-tick law",
       "p->semSfxPosOffFired |= 1 << ord;" in c
       and "the if/else-if: ONE fire/tick" in c)
    ok("D5 the !(stepData <= T) engine comparison form",
       "!(acc <= hit->offsetQ12)" in c)
    ok("D6 the latch state re-arms on BOTH load routes (the "
       "accumulate-on-reload class)",
       c.count("semSfxPosOffStep = -1;") == 2)


OFF_RE = re.compile(r"\[cutscene\] step (\d+): W220 offset fire "
                    r"Sfx_WithFlagsPlay\((\d+)\) order (\d+) — acc (\d+) > "
                    r"Q12\((\d+)\), ([\d.]+) s into the step")
ROW_RE = re.compile(r"\[cutscene\] step (\d+): Sfx_WithFlagsPlay\((\d+), "
                    r"Q12_VECTOR3\(94\.600, -1\.200, 101\.500\)")
SUP_RE = re.compile(r"\[audio\] cutscene bed row sfxId (\d+) \((\w+)\) "
                    r"suppressed")


def layer_e():
    if not os.path.isfile(BIN):
        skip("E (the E2E boot): no built binary at %s (run `make`)" % BIN)
        return
    if not os.path.isfile(GLB):
        skip("E (the E2E boot): no staged HP0202 room GLB at %s "
             "(rip one: ipd2gltf --rooms HP0202 + glb_dms_embed "
             "--rooms HP0202; or set W220_HSPTL2_GLB)" % GLB)
        return
    tmp = tempfile.mkdtemp(prefix="w220e2e_")
    wav = os.path.join(tmp, "hsptl2.wav")
    env = dict(os.environ)
    # the [audio] suppressed lines are LOG_DBG (the verbose tier); the
    # [cutscene] fire prints ride sh1_dms_step_trace() (verbose ||
    # FOGPOC_CUTTRACE); [steptrace] rides FOGPOC_STEPTRACE.
    env["FOGPOC_VERBOSE"] = "1"
    env["FOGPOC_CUTTRACE"] = "1"
    env["FOGPOC_STEPTRACE"] = "1"
    env.setdefault("SH1_DECOMP",
                   "/home/z/my-project/repos/silent-hill-decomp")
    cmd = [BIN, "--glb", GLB, "--cutscene", "HSPTL2",
           "--audio-dump", wav, "--audio-seconds", "150"]
    print("      booting: %s" % " ".join(cmd[1:5]))
    p = subprocess.run(cmd, cwd=REPO, env=env, capture_output=True,
                       text=True, errors="replace", timeout=900)
    out = (p.stdout or "") + "\n" + (p.stderr or "")
    open(os.path.join(tmp, "hsptl2.log"), "w").write(out)
    print("      log: %s (%d bytes)" % (os.path.join(tmp, "hsptl2.log"),
                                        len(out)))

    ok("E1 the boot completes (rc=0)", p.returncode == 0,
       "rc=%s" % p.returncode)

    fires = [(int(m.group(1)), int(m.group(2)), int(m.group(3)),
              int(m.group(4)), int(m.group(5)), float(m.group(6)))
             for m in OFF_RE.finditer(out)]
    ok("E2 the three offset fires EXECUTE (sem_sfxpos_offset_tick ran)",
       len(fires) == 3, str(fires))
    if len(fires) == 3:
        ok("E3 the fires are on the right steps/ids in latch order "
           "(6:Open->6:Close, 28:Close)",
           [(f[0], f[1], f[2]) for f in fires]
           == [(6, 1309, 0), (6, 1310, 1), (28, 1310, 0)],
           str([(f[0], f[1], f[2]) for f in fires]))
        # at the gate: acc > offsetQ12 and within ~2 ticks past it
        # (the port's cadence grid, DMS_DT_Q12(1/30)=136 the worst rung)
        at_gate = all(f[3] > f[4] and f[3] - f[4] <= 2 * 136
                      for f in fires)
        ok("E4 each fire lands AT its time gate (acc > offsetQ12, within "
           "2 cadence ticks — Open@>0.3s, Close@>1.6s, Close@>0.6s)",
           at_gate,
           str([(f[1], f[4], f[3], "%.3fs" % f[5]) for f in fires]))
        secs = {1309: fires[0][5], 1310: fires[1][5]}
        ok("E5 the step-6 DUAL-FIRE hold: both doors fire inside the "
           "SAME step-6 hold, OPEN at ~0.3 s then CLOSE at ~1.6 s "
           "(got %.3f s / %.3f s)",
           0.30 <= secs[1309] <= 0.45 and 1.60 <= secs[1310] <= 1.75,
           str(secs))
    rows = [(int(m.group(1)), int(m.group(2))) for m in ROW_RE.finditer(out)]
    ok("E6 the row fires carry the recovered D_800D26F8 position "
       "Q12(94.600,-1.200,101.500) and fire exactly once each "
       "(1x 1309 + 2x 1310 — no double-fire, no silence)",
       sorted(rows) == [(6, 1309), (6, 1310), (28, 1310)], str(rows))

    sup = [(int(m.group(1)), m.group(2)) for m in SUP_RE.finditer(out)]
    ok("E7 THE AUTHORITY FLIP: the three bed rows hand over (1x 1309 + "
       "2x 1310 suppressed — the W134-A9 law)",
       sorted(sup) == [(1309, "Sfx_DoorOpen0"),
                       (1310, "Sfx_DoorClose0"),
                       (1310, "Sfx_DoorClose0")], str(sup))
    ok("E8 the walk reaches the END (the census's END@33)",
       "step=33" in out)


def main():
    layer_a()
    layer_b()
    layer_c()
    layer_d()
    layer_e()
    print("\n%d pass, %d fail, %d skip" % (PASS, FAIL, SKIP))
    if FAILS:
        print("FAILED:", FAILS)
        return 1
    return 0


sys.exit(main())
