#!/usr/bin/env python3
"""w187_kitchen1_animtimer_test.py — W187: KITCHEN1's ANIM-DRIVEN CLOCK GATE.

THE LAW (the decomp, verbatim — func_800DD2D4, src/maps/map7_s02/
map7_s02_2.c): KITCHEN1's cutscene clock is the HERO'S OWN ANIMATION:

    case 4:  if (PLAYER_CHARA().model.anim.status & 1)          // :1487
             { g_Cutscene_Timer = PLAYER_CHARA().model.anim.time
                 - Q12(Player_AnimGetSomething());               // :1489
               if (g_Cutscene_Timer > Q12(29.0f))
               { g_Cutscene_Timer = Q12(29.0f);                  // :1490-92
                 SysWork_StateStepIncrement(0); } }              // :1493
    case 6:  g_Cutscene_Timer = ...anim.time - ...;             // :1512
             ... > Q12(39.0f) -> clamp + Increment               // :1543-46
    case 7:  g_Cutscene_Timer = ...anim.time - ...;             // :1551
             ... > Q12(96.0f) -> SD_Call(Sfx_XaAudio635)         // :1553-55
                                                   + Increment
    case 8:  g_Cutscene_Timer = ...anim.time - ...;             // :1561
             (no cap — the fade Auto owns the advance)

Player_AnimGetSomething = HARRY_BASE_ANIM_INFOS[status].startKeyframeIdx
(player_control.c:8561-8564) — the clock's zero is the CURRENT status
row's own start keyframe. The DMS samples ride it (the per-tick feed's
`g_Cutscene_Timer >= Q12(0.0f)` gate, :1581-1587). These are the ONLY
corpus sites of the form (a full-tree scan).

THE DEFECT THIS GATES (fixed in W187): the walk had NO model of the
anim-time write — the timer NEVER advanced past case 3's 0 (the DMS
camera/actor samples frozen at frame 0), and the guarded stepInc rows
at steps 4/6/7 fired at their ENTRY tick (the whole case 4..8 chain
collapsed into ~5 ticks; the XA voice 4731 fired ~3 s early). The
generator's own _attach_sfx_timer documented the gap ("a plain `if` on
the timer (KITCHEN1 case 7 ...) follows a write of g_Cutscene_Timer
from the player's anim time, which the walk does not model").

Checks:
  A. driver_semantics.json: the 4 animTimers rows, exact values + cites;
     the folded stepInc (NO rows at steps 4/6/7) + the folded sfx
     (NO 4731 row; 1668@5 preserved).
  B. src/sh1_dms_dr_tab.h: the compiled k_semCAnimTimers rows equal the
     JSON; the KITCHEN1 span (k_semCAnimTimers + 0, 4).
  C. the decomp law re-derived from the source (SH1_DECOMP): the four
     write sites, the status&1 gate on case 4 only, the caps 29/39/96
     (+ clamp on 4/6, the SD_Call on 7).
  D. E2E (skips without the room GLB + HERO chara + the binary): the
     anim clock drives the timer (a write > 5 recorded), step 5 is
     reached at timer ~= 29, and the XA 4731 fires at the cap crossing.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DEC = os.environ.get("SH1_DECOMP", "/home/z/my-project/repos/decomp")
SRC = os.path.join(DEC, "src", "maps", "map7_s02", "map7_s02_2.c")

failures = []


def ok(cond, msg):
    print("[%s] %s" % ("PASS" if cond else "FAIL", msg))
    if not cond:
        failures.append(msg)
    return cond


# ---------------- A. the JSON rows ----------------
doc = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json")))
k1 = doc["drivers"]["KITCHEN1"]
rows = k1.get("animTimers") or []
ok(len(rows) == 4, "A1. KITCHEN1 carries 4 animTimers rows (got %d)" % len(rows))
WANT = [
    (4, 1, 29 * 4096, 1, -1, "map7_s02_2.c:1489"),
    (6, 0, 39 * 4096, 1, -1, "map7_s02_2.c:1512"),
    (7, 0, 96 * 4096, 0, 4731, "map7_s02_2.c:1551"),
    (8, 0, -1, 0, -1, "map7_s02_2.c:1561"),
]
for i, (step, gate, cap, clamp, sfx, cite) in enumerate(WANT):
    r = rows[i] if i < len(rows) else {}
    ok(r.get("step") == step and r.get("activeGate") == gate and
       r.get("capQ12") == cap and bool(r.get("clampToEnd")) == bool(clamp) and
       r.get("sfxId") == sfx and cite in r.get("cite", ""),
       "A2. row %d == {step %d, gate %d, cap %d, clamp %d, sfx %d, %s}"
       % (i, step, gate, cap, clamp, sfx, cite))
ok(not [r for r in k1["stepInc"] if r["step"] in (4, 6, 7)],
   "A3. the folded stepInc rows are GONE from steps 4/6/7 (the cap-if "
   "owns the advance)")
ok([r["sfxId"] for r in k1["sfxCalls"]] == [1668],
   "A4. the 4731 row folded into the animTimer; 1668@5 preserved")
# the corpus census: the anim-time write exists ONLY in this driver
others = [n for n, d in doc["drivers"].items() if d.get("animTimers")]
ok(others == ["KITCHEN1"],
   "A5. the anim-time clock's corpus census: KITCHEN1 only (got %s)" % others)

# ---------------- B. the compiled table ----------------
hdr = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h")).read()
m = re.search(r"static const Sh1SemCAnimTimer k_semCAnimTimers\[\] = \{(.*?)\n\};",
              hdr, re.S)
ok(m is not None, "B1. k_semCAnimTimers exists in the compiled tables")
if m:
    got = [tuple(int(x) for x in t) for t in re.findall(
        r"\{\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),\s*(-?\d+)\s*\}",
        m.group(1))]
    want = [(s, 0, g, c, p, x) for (s, g, p, c, x, _) in WANT]
    ok(got == want, "B2. the compiled rows equal the JSON law %s" % (want,))
km = re.search(r'\{ "KITCHEN1",[^}]*k_semCAnimTimers \+ (\d+), (\d+),', hdr)
ok(km is not None and km.group(1) == "0" and km.group(2) == "4",
   "B3. the KITCHEN1 span points at the 4 rows")

# ---------------- C. the decomp law re-derived ----------------
if os.path.isfile(SRC):
    text = open(SRC).read()
    writes = [ln for ln, l in enumerate(text.splitlines(), 1)
              if "g_Cutscene_Timer = PLAYER_CHARA().model.anim.time - "
              "Q12(Player_AnimGetSomething())" in l]
    ok(writes == [1489, 1512, 1551, 1561],
       "C1. the four anim-time writes at :1489/:1512/:1551/:1561 (got %s)"
       % writes)
    body = text[text.index("void func_800DD2D4"):]
    case4 = body[body.index("case 4:"):body.index("case 5:")]
    ok("model.anim.status & 1" in case4,
       "C2. case 4's write sits inside the status&1 ACTIVE gate (:1487)")
    ok("g_Cutscene_Timer = Q12(29.0f)" in case4,
       "C3. case 4's cap-if re-writes the clamp Q12(29.0f) (:1490-1492)")
    case6 = body[body.index("case 6:"):body.index("case 7:")]
    ok("g_Cutscene_Timer > Q12(39.0f)" in case6 and
       "g_Cutscene_Timer = Q12(39.0f)" in case6,
       "C4. case 6's cap 39 + clamp (:1543-1546)")
    case7 = body[body.index("case 7:"):body.index("case 8:")]
    ok("g_Cutscene_Timer > Q12(96.0f)" in case7 and
       "SD_Call(Sfx_XaAudio635)" in case7 and
       "g_Cutscene_Timer = Q12(96.0f)" not in case7,
       "C5. case 7's cap 96: SD_Call INSIDE, NO clamp (:1552-1555)")
    case8 = body[body.index("case 8:"):body.index("case 9:")]
    ok("anim.time" in case8 and "Q12(9" not in case8,
       "C6. case 8 writes the clock with no cap (:1561)")
else:
    print("[SKIP] C. the decomp law (%s absent)" % SRC)

# ---------------- D. E2E (the room GLB + HERO chara + binary) ----------------
BIN = os.path.join(REPO, "fog_poc")
GLB = os.path.join(REPO, "glbs_tmp", "ER00FE.glb")
HERO = os.path.join(REPO, "glbs_chara", "HERO.glb")
if os.path.isfile(BIN) and os.path.isfile(GLB) and os.path.isfile(HERO):
    env = dict(os.environ)
    env["FOGPOC_CUTTRACE"] = "1"
    try:
        p = subprocess.run(
            [BIN, "--glb", GLB, "--chara", HERO, "--cutscene", "KITCHEN1",
             "--audio-dump", "/tmp/w187_k1.wav", "--audio-seconds", "40"],
            cwd=REPO, capture_output=True, text=True, env=env, timeout=600)
        log = (p.stdout or "") + (p.stderr or "")
        writes = re.findall(r"the anim clock writes ([\d.]+)", log)
        vals = [float(v) for v in writes]
        ok(len(vals) > 100 and max(vals) > 5.0,
           "D1. the anim clock drives the timer (%d writes, max %.2f)"
           % (len(vals), max(vals) if vals else -1))
        ok(vals and 0.0 < vals[0] < 1.0,
           "D2a. the FIRST case-4 write is the resolved row's own clock "
           "(%.3f — not the pre-cutscene status's garbage; the W187-T2 "
           "pending-seed hold)" % (vals[0] if vals else -1))
        ok("the anim clock clamps to 29.000" in log,
           "D2. the case-4 cap crossing re-writes the clamp Q12(29.0f) "
           "(:1490-1492 — the DMS feed samples the CLAMPED value)")
        ok("SD_Call(4731) — the anim-clock cap crossing" in log,
           "D3. the XA 4731 fires at the case-7 cap crossing")
        ok("step 5: SD_Call(1668)" in log,
           "D4. the unguarded 1668@5 still fires at its step entry")
    except subprocess.TimeoutExpired:
        ok(False, "D. the E2E run timed out")
else:
    print("[SKIP] D. the E2E (build the room GLB glbs_tmp/ER00FE.glb + "
          "stage glbs_chara/HERO.glb first)")

print("w187_kitchen1_animtimer_test: %s"
      % ("FAIL (%d)" % len(failures) if failures else "ALL PASS"))
sys.exit(1 if failures else 0)
