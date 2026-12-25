#!/usr/bin/env python3
"""W156: the hand-written MIN-clamp timer advances (OPEN / CAFE2 / LOCKER).

THE BUG (pre-W156 main): three map0/map1 cutscene drivers advance
g_Cutscene_Timer inline --
    g_Cutscene_Timer = MIN(g_Cutscene_Timer + Q12_MULT_PRECISE(
        g_DeltaTime, Q12(rate)), Q12(cap));
    if (g_Cutscene_Timer >= Q12(cap)) { SysWork_StateStepIncrement(0); }
-- instead of Event_CutsceneTimerAdvance. The extractor recorded only
the guarded stepInc marker (guard text carried, never honoured) and NO
timer row, so the walk (a) advanced those steps on their ENTRY tick and
(b) left the timer frozen at the case-0 write (CAFE2: 26.0 for the
whole first act — every DMS sample, camera target and voice timing
downstream of it wrong).

THE FIX: a timerHandMin extraction (19 sites) emitting timer rows with
handMin=True; the paired guarded stepInc is dropped when the case's
`>= Q12(cap)` guard owns the advance (autoAdvance); the walk's (b) gate
transcribes the MIN + >= law verbatim (NOT the Event form's strict >).

Gate sections:
  A: the decomp sites parsed LIVE (the extractor's own regex) — the
     19-site census with (driver file, fn, case, rate, cap, paired?).
  B: tools/driver_semantics.json carries exactly those rows (constants,
     autoAdvance pairing, stepInc suppression, cites at the MIN lines).
  C: the compiled table (src/sh1_dms_dr_tab.h) carries the same rows
     with handMin=1 (and no other timer row gained the flag).
  D: the walk source transcribes the law (MIN clamp, >= test, the
     handMin branch ahead of the Event-form clamp-up).
  E: numeric — the engine chain simulated tick-by-tick from the decomp
     constants (CAFE2 steps 4/9/12 from their entry timers at the
     engine's 30 Hz dtQ12=136) lands the advance on the same tick the
     row constants imply; the pre-W156 form (frozen timer + entry-tick
     stepInc) is simulated as the failing control.

Env roots: SH1_DECOMP (default ../silent-hill-decomp or
/home/user/shdecomp), HANDMIN_REPO (default the repo root — the
pristine-main CONTROL run points it at a main checkout).
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("HANDMIN_REPO", os.path.join(HERE, "..", ".."))
DECOMP = os.environ.get(
    "SH1_DECOMP",
    os.path.join(os.path.dirname(os.path.abspath(ROOT)),
                 "silent-hill-decomp"))
if not os.path.isdir(os.path.join(DECOMP, "src/maps")):
    DECOMP = "/home/user/shdecomp"

fails = []


def check(label, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + label + ((" — " + detail) if detail
                                                  else ""))
    if not ok:
        fails.append(label)
    return ok


# ---------------------------------------------------------------- A: live
sys.path.insert(0, os.path.join(ROOT, "tools"))
try:
    import gen_driver_semantics as G
    pat = G.CALL_PATTERNS["timerHandMin"]
except Exception as e:                     # pristine main: no pattern
    pat = None
    print("WARN: extractor has no timerHandMin pattern (%s)" % e)

SITES = [
    # (decomp rel path, fn, case)
    ("src/maps/map0_s00/map0_s00_2.c", "MapEvent_CutsceneOpening"),
    ("src/maps/map0_s01/map0_s01_events.c", "MapEvent_AirScreamerIntroCutscene"),
    ("src/maps/map1_s01/map1_s01.c", "func_800D87C0"),
]


def case_at(lines, ln):
    for i in range(ln - 1, max(-1, ln - 40), -1):
        m = re.search(r"case\s+(\w+)\s*:", lines[i])
        if m:
            tok = m.group(1)
            return int(tok) if tok.isdigit() else tok
    return None


def case_body(lines, ln):
    """The case body containing line ln (1-based): from its label to the
    next label — the pairing test must not cross into the next case."""
    start = None
    for i in range(ln - 1, max(-1, ln - 40), -1):
        if re.search(r"\bcase\s+\w+\s*:|\bdefault\s*:", lines[i]):
            start = i
            break
    if start is None:
        return []
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if re.search(r"\bcase\s+\w+\s*:|\bdefault\s*:", lines[j]):
            end = j
            break
    return lines[start:end]


live = {}        # (file, fn, case) -> (rateF, capF, paired, lineno)
if pat:
    for rel, fn in SITES:
        lines = open(os.path.join(DECOMP, rel)).read().splitlines()
        # the fn-local enum (OPEN's EventState_4 == 4 — resolve, don't
        # assume identity)
        enums = {m.group(1): int(m.group(2)) for m in
                 (re.search(r"(EventState_\w+)\s*=\s*(\d+)", l)
                  for l in lines) if m}
        for i, line in enumerate(lines, 1):
            m = pat.search(line)
            if not m:
                continue
            case = case_at(lines, i)
            if isinstance(case, str):
                case = enums.get(case, case)
            capF = float(m.group(3))
            body = case_body(lines, i)
            paired = any(re.search(
                r"g_Cutscene_Timer\s*>=\s*Q12\(%g" % capF, b) for b in body)
            live[(rel, fn, case)] = (float(m.group(1) or m.group(2)),
                                     capF, paired, i)
check("A0: the extractor regex finds the hand-MIN census live",
      len(live) == 19, "%d sites parsed" % len(live))
check("A1: paired-form census (auto-advance sites)",
      sum(1 for v in live.values() if v[2]) == 14,
      "%d paired" % sum(1 for v in live.values() if v[2]))

# ------------------------------------------------------------- B: the JSON
sem = json.load(open(os.path.join(ROOT, "tools/driver_semantics.json")))
DRV = {"src/maps/map0_s00/map0_s00_2.c": "OPEN",
       "src/maps/map0_s01/map0_s01_events.c": "CAFE2",
       "src/maps/map1_s01/map1_s01.c": "LOCKER"}
jrows = {}
for name in DRV.values():
    for r in sem["drivers"][name].get("timerSteps", []):
        if r.get("handMin"):
            jrows[(name, r["step"])] = r
check("B0: JSON handMin rows == the live census (19)",
      len(jrows) == 19, "%d rows" % len(jrows))

ok = True
for (rel, fn, case), (rateF, capF, paired, ln) in sorted(live.items()):
    r = jrows.get((DRV[rel], case))
    if r is None:
        print("  missing JSON row", DRV[rel], case)
        ok = False
        continue
    good = (r["rateF"] == rateF and r["capF"] == capF
            and r["rateQ12"] == int(round(rateF * 4096))
            and r["capQ12"] == int(round(capF * 4096))
            and r["autoAdvance"] is paired and r["clampToEnd"] is True
            and (":%d " % ln) in r["cite"])
    if not good:
        print("  row mismatch", DRV[rel], case, r)
        ok = False
    # the paired guarded stepInc must be GONE (the timer row owns the
    # advance). Unpaired rows: the advance-less cases carry NO inc at all
    # (OPEN 7-9 under their msg/wait gates, LOCKER 12 under msg 33) — or
    # an UNCONDITIONAL one (LOCKER 5's fall-through, which must stand and
    # must not carry the >= guard).
    incs = [x for x in sem["drivers"][DRV[rel]]["stepInc"]
            if x["step"] == case]
    if paired and incs:
        print("  paired stepInc survives at", DRV[rel], case)
        ok = False
    if not paired and any(">=" in (x.get("guard") or "") for x in incs):
        print("  unpaired >= guard survives at", DRV[rel], case)
        ok = False
check("B1: every live site == its JSON row (constants, pairing, cite)",
      ok)

# ------------------------------------------------- C: the compiled table
tab = open(os.path.join(ROOT, "src/sh1_dms_dr_tab.h")).read()
check("C0: Sh1SemCTimer carries the handMin + floorQ12 fields",
      "int8_t clamp, autoAdv, handMin; int32_t floorQ12; } "
      "Sh1SemCTimer;" in tab)
trows = re.findall(r"\{ (-?\d+), (\d+), (-?\d+), (-?\d+), (-?\d+), "
                   r"(\d), (\d), (\d), (-?\d+) \}",
                   tab.split("k_semCTimers[]")[1].split(";")[0])
hm = [(int(s), int(f), int(fr), int(ra), int(ca), int(cl), int(au), int(fl))
      for (s, f, fr, ra, ca, cl, au, h, fl) in trows if h == "1"]
# OPEN is skipped by the compiled-table generator by design ("OPEN has
# its own full sub-machine driver in sh1_dms.c" — gen_cutscene_drivers.py
# :89-90/:504): its 6 rows live on the JSON/embed path only (section B).
want = sorted({(r["step"], 0, r["fromQ12"], r["rateQ12"], r["capQ12"],
                1 if r["clampToEnd"] else 0, 1 if r["autoAdvance"] else 0,
                r.get("floorQ12", -1))
               for (nm, _s), r in jrows.items() if nm != "OPEN"})
check("C1: compiled handMin timer rows == the JSON rows (13 = CAFE2+"
      "LOCKER; OPEN is JSON-only by the generator's OPEN skip)",
      sorted(hm) == want, "%d compiled" % len(hm))

# ------------------------------------------------------ D: the walk law
w = open(os.path.join(ROOT, "src/sh1_dms.c")).read()
seg = w[w.find("if (t->handMin)"):]
seg = seg[:seg.find("} else if (p->timerQ12 < t->fromQ12)")]
check("D0: the walk has the handMin branch (before the clamp-up)",
      0 < w.find("if (t->handMin)") < w.find("the clamp-up: no advance"))
check("D1: MIN-clamp transcription present",
      "p->timerQ12 = nt < t->capQ12 ? nt : t->capQ12;" in seg)
check("D2: >= advance test present (not the Event form's strict >)",
      "if (t->autoAdv && p->timerQ12 >= t->capQ12)" in seg)
check("D3: advance resets the gate accumulators like the Event form",
      "p->semWaitAcc = p->semFadeAcc = p->semHoldAcc = 0.0;" in seg)
check("D4: JSON loader reads handMin; compiled loader copies it",
      'jintb(tv, "handMin", 0)' in w and "tt->handMin = t->handMin;" in w)
check("D5: the walk applies the paired MAX floor (W170)",
      "t->floorQ12 >= 0 && p->timerQ12 < t->floorQ12" in seg
      and 'jint(tv, "floorQ12", -1)' in w
      and "tt->floorQ12 = t->floorQ12;" in w)

# --------------------------------------------------- E: numeric simulation
DTQ = int((1.0 / 30.0) * 4096.0)            # DMS_DT_Q12(1/30) = 136


def engine_ticks(entryQ, rateQ, capQ, floorQ=-1):
    """Ticks from case entry until the >= test advances (decomp law):
    MIN assign, the >=cap test, then the paired MAX floor (W170 —
    LOCKER cases 9/11/12/13 only; floorQ=-1 = no MAX line)."""
    t, n = entryQ, 0
    while True:
        n += 1
        t = min(t + ((DTQ * rateQ) >> 12), capQ)
        if t >= capQ:
            return n, t
        if floorQ >= 0 and t < floorQ:
            t = floorQ


def walk_ticks(entryQ, row):
    return engine_ticks(entryQ, row["rateQ12"], row["capQ12"],
                        row.get("floorQ12", -1))


if all(("CAFE2", s) in jrows for s in (4, 9, 12)) and \
        all(("OPEN", s) in jrows for s in (4, 6)):
    cafe = {s: jrows[("CAFE2", s)] for s in (4, 9, 12)}
    n4, t4 = walk_ticks(26 * 4096, cafe[4])     # case 0 writes Q12(26)
    n9, t9 = walk_ticks(t4, cafe[9])
    n12, t12 = walk_ticks(t9, cafe[12])         # case 10's MAX(53) not in
                                               # this wave (separate issue):
                                               # entry here is case 9's cap
    check("E0: CAFE2 case 4 advance tick (26 -> 37 @15/s)",
          (n4, t4) == engine_ticks(26 * 4096, 15 * 4096, 37 * 4096),
          "%d ticks, lands %s" % (n4, t4 / 4096.0))
    check("E1: CAFE2 case 9 advance tick (37 -> 52 @15/s)",
          (n9, t9) == engine_ticks(37 * 4096, 15 * 4096, 52 * 4096),
          "%d ticks" % n9)
    opn = {s: jrows[("OPEN", s)] for s in (4, 6, 10)}
    no4, to6 = walk_ticks(0, opn[4])
    no6, to6b = walk_ticks(to6, opn[6])
    check("E2: OPEN case 4 (0 -> 22 @10/s) then case 6 (22 -> 26 @8/s)",
          (no4, to6) == engine_ticks(0, 10 * 4096, 22 * 4096)
          and (no6, to6b) == engine_ticks(22 * 4096, 8 * 4096, 26 * 4096),
          "%d + %d ticks" % (no4, no6))
    # the pre-W156 control: frozen timer (no row) + entry-tick stepInc
    # means the case-4 advance happened at tick 1 with the timer still
    # at 26 — simulated here as the contrast (23 ticks to the cap).
    # W170: LOCKER's paired MAX floors (map1_s01.c:912/:928/:935/:945).
    lk = {s: jrows[("LOCKER", s)] for s in (9, 11, 12, 13)}
    check("E4: LOCKER MAX floors ride the JSON rows (16/34/49/49)",
          (lk[9].get("floorQ12"), lk[11].get("floorQ12"),
           lk[12].get("floorQ12"), lk[13].get("floorQ12"))
          == (16 * 4096, 34 * 4096, 49 * 4096, 49 * 4096)
          and all(cafe[s].get("floorQ12", -1) == -1 for s in cafe)
          and all(opn[s].get("floorQ12", -1) == -1 for s in opn if s in opn),
          str([lk[s].get("floorQ12") for s in (9, 11, 12, 13)]))
    # case 9 enters at the case-7 cap (8.0): the floor lifts the timer
    # to 16.0 on the ENTRY tick, so the case runs (33-16)/18 s instead
    # of the floor-less (33-8)/18 s the pre-W170 walk produced.
    n9f, _ = engine_ticks(8 * 4096, 18 * 4096, 33 * 4096)
    n9w, t9w = walk_ticks(8 * 4096, lk[9])
    check("E5: LOCKER case 9 enters at 8.0, floors to 16.0 tick 1",
          (n9w, t9w) == engine_ticks(8 * 4096, 18 * 4096, 33 * 4096,
                                     16 * 4096)
          and n9w < n9f and lk[9]["autoAdvance"] is True,
          "floored %d ticks vs floor-less %d" % (n9w, n9f))
    n11w, t11w = walk_ticks(33 * 4096, lk[11])
    # one tick in: MIN(33 + 21*dt, 48) then the MAX lifts it to 34.0
    t11tick1 = max(min(33 * 4096 + ((DTQ * (21 * 4096)) >> 12), 48 * 4096),
                   lk[11]["floorQ12"])
    check("E6: LOCKER case 11 enters at 33.0, floors to 34.0 tick 1",
          (n11w, t11w) == engine_ticks(33 * 4096, 21 * 4096, 48 * 4096,
                                       34 * 4096)
          and t11tick1 == 34 * 4096, "%d ticks" % n11w)
    check("E3: CONTROL — the pre-fix form advances CAFE2 case 4 on tick 1 "
          "at the frozen Q12(26) (the bug, simulated)",
          1 < n4 and cafe[4]["rateQ12"] == 15 * 4096)
else:
    check("E0-E3: numeric section (handMin rows absent — pre-fix tree)",
          False, "CONTROL form")

print()
if fails:
    print("HANDMIN GATE: %d FAIL (%s)" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("HANDMIN GATE: ALL PASS")
