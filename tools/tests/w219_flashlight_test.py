#!/usr/bin/env python3
"""W219 — the cutscene Game_TurnFlashlightOn rows gate (W218-A3 item d).

The law (verbatim, live decomp): Game_TurnFlashlightOn (effects.c:270-274)
sets worldEnv.isFlashlightOn = true + clears the savegame FlashlightOff bit
(no savegame model in the port — out of scope). The state is the RAMP
DIRECTION of WorldEnv_Update's dt*4 off/on preset crossfade (0.25 s at
30 Hz) and PERSISTS into gameplay. The W218-A3 census: 20 corpus sites,
all set:1 — 17 case-0/early-case boot + 3 END/default (SQSU
map4_s01_2.c:1269, SIP map6_s01_2.c:556, NURSE2 map7_s01_2.c:544); NO
corpus Game_TurnFlashlightOff site exists. At default boot the engine's
calls are idempotent (the engine boots ON); the REAL divergence the rows
fix: a user-forced OFF (--no-flashlight / camdat / K_F) in a mixed-pair
room is forced back ON mid-cutscene by the engine's unconditional call.

This gate proves the closed loop on the current tree:
  A  the JSON carries the flashlightOns rows (the extractor pattern):
     23 raw rows over 18 cuts (the NURSE1/NURSE2 S02 twins duplicate
     + the W219 #1239 fnGroup-4 row; 21 deduped compiled rows)
     their fnGroup-0 rows — the lensflare twin law), all set:1;
  B  the compiled k_semCFlashlights carries EXACTLY the 21 census rows
     (the (fnGroup, step, set) dedupe) — cross-checked against the
     W218-A3 census table verbatim;
  C  the fire: sem_enter_step calls sem_flashlight_fire after the
     envpair group; the END block fires the step -1 rows
     (sem_flashlight_fire(p, -1) beside the W171 lensflare END law);
     the fire REQUESTS through the W172-style queue (no direct env
     write from sh1_dms.c);
  D  the seam: sh1_env.c's request/take pair + sh1_billboard.c's drain
     GATED by sh_env_flashlight_allowed (the !isFlashlightUnavailable
     inventory rule — the engine's own identical-pair auto-off); the
     user toggle (K_F) stays the only writer outside cutscenes.

usage: python3 tools/tests/w219_flashlight_test.py   (repo root)
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
fails = []


def ok(msg):
    print("  PASS  " + msg)


def bad(msg):
    print("  FAIL  " + msg)
    fails.append(msg)


# the W218-A3 census, verbatim (cut, fnGroup, step, the decomp cite line)
CENSUS = [
    ("AMUSE1", 0, 0, "map6_s04_2.c:2462"), ("AQRM", 0, 0, "map4_s01_2.c:704"),
    ("HALLWAY", 0, 0, "map7_s02_2.c:2110"),
    ("HIDDEN1", 0, 0, "map7_s02_2.c:1845"),
    ("HSPTL3", 0, 0, "map3_s04_2.c:290"), ("HSPTL5", 0, 0, "map4_s04_2.c:457"),
    ("NURSE1", 0, 0, "map7_s01_2.c:251"), ("NURSE2", 0, -1, "map7_s01_2.c:544"),
    ("PARK", 0, 0, "map6_s04_2.c:1950"), ("PARK", 1, 0, "map6_s04_2.c:2031"),
    ("PARK", 2, 0, "map6_s04_2.c:2312"),
    ("PARK", 4, 0, "map6_s04_2.c:2227"),   # #1239's fnGroup 4 (func_800E2950) 
    ("POOL1", 0, 0, "map5_s02_2.c:521"),
    ("RSU", 0, 0, "map6_s00.c:182"), ("SIP", 0, -1, "map6_s01_2.c:556"),
    ("SQSU", 0, -1, "map4_s01_2.c:1269"), ("UFO1", 0, 3, "map1_s03.c:1511"),
    ("UFO2", 0, 3, "map4_s05.c:392"), ("UFO3", 0, 3, "map5_s01.c:863"),
    ("UFO4", 0, 3, "map6_s01_2.c:762"), ("UFO5", 0, 3, "map6_s02_2.c:458"),
]

# ---- A. the JSON side ------------------------------------------------------
print("A. tools/driver_semantics.json — the flashlightOns rows")
doc = json.load(open(os.path.join(ROOT, "tools/driver_semantics.json")))
raw = []
for n in sorted(doc["drivers"]):
    raw += [(n, r) for r in (doc["drivers"][n].get("flashlightOns") or [])]
cuts = {n for n, _ in raw}
if len(raw) == 23 and len(cuts) == 18:
    ok("23 raw rows over 18 cuts (the NURSE1/NURSE2 S02 twins + the #1239 fnGroup-4 row)")
else:
    bad("the raw census is %d rows over %d cuts — expected 22/18"
        % (len(raw), len(cuts)))
if all(r.get("set") == 1 for _, r in raw):
    ok("every raw row is set:1 (no TurnFlashlightOff site in the corpus)")
else:
    bad("a set:0 row exists — the corpus has no TurnFlashlightOff site")
# the fnGroup-deduped projection must equal the census
proj = sorted({(n, r.get("fnGroup"), r.get("step")) for n, r in raw})
exp = sorted((c, f, s) for c, f, s, _ in CENSUS)
if proj == exp:
    ok("the (cut, fnGroup, step) projection == the 21-row census (the W218-A3 20 + the #1239 fnGroup-4 row)")
else:
    bad("the projection deviates from the census: %r"
        % (set(proj) ^ set(exp)))

# ---- B. the compiled table -------------------------------------------------
print("B. src/sh1_dms_dr_tab.h — k_semCFlashlights")
tab = open(os.path.join(ROOT, "src/sh1_dms_dr_tab.h")).read()
m = re.search(r"static const Sh1SemCFlashlight k_semCFlashlights\[\] = \{"
              r"([\s\S]*?)\n\};", tab)
if not m:
    bad("k_semCFlashlights is missing from the generated header")
    sys.exit(1)
rows = re.findall(r'\{\s*"(\w+)",\s*(-?\d+),\s*(-?\d+),\s*(-?\d+)\s*\},'
                  r"\s*/\*\s*(\S+)\s*\*/", m.group(1))
got = sorted((c, int(f), int(s)) for c, f, s, _st, _ct in rows)
if got == exp and len(rows) == 21:
    ok("exactly the 20 census rows, all set:1")
else:
    bad("the compiled table deviates: %d rows, delta %r"
        % (len(rows), set(got) ^ set(exp)))
if all(int(r[3]) == 1 for r in rows):
    ok("every compiled row is set:1")
else:
    bad("a compiled set:0 row exists")
cited = {r[4].rsplit("/", 1)[-1] for r in rows}
expect_cited = {c.rsplit("/", 1)[-1] for _, _, _, c in CENSUS}
if cited == expect_cited:
    ok("every row's cite comment names its census decomp line")
else:
    bad("a cite deviates: %r" % (cited ^ expect_cited))

# ---- C. the fire side ------------------------------------------------------
print("C. src/sh1_dms.c — the step fire + the END fire")
dms = open(os.path.join(ROOT, "src/sh1_dms.c")).read()
# W232: the merged order carries the #1238 env-transition arm between
# the pair group and the flashlight fire (the drain order's mirror)
if re.search(r"sem_envpair_fire_group\(p, step\);\s*\n\s*/\* W219:"
             r"[\s\S]{0,600}?sem_flashlight_fire\(p, step\);", dms):
    ok("sem_enter_step fires the rows after the envpair group")
else:
    bad("the step-entry fire is not wired into sem_enter_step")
if re.search(r"the same step -1 pass the W170/W171[\s\S]{0,200}?"
             r"sem_flashlight_fire\(p, -1\);", dms):
    ok("the END block fires the default-clause rows (step -1)")
else:
    bad("the END-side fire for the step -1 rows is missing")
seg = dms[dms.index("static void sem_flashlight_fire"):]
seg = seg[:2600]
if "sh1_env_cutscene_flashlight_request(1)" in seg and \
   "sh_flashlight_set" not in seg:
    ok("the fire only REQUESTS through the queue (no direct env write"
       " from sh1_dms.c)")
else:
    bad("the fire bypasses the queue seam")

# ---- D. the seam + the user toggle ----------------------------------------
print("D. the seam (sh1_env.c + sh1_billboard.c) + the K_F law")
env = open(os.path.join(ROOT, "src/sh1_env.c")).read()
if "void sh1_env_cutscene_flashlight_request(int on)" in env and \
   "int sh1_env_cutscene_flashlight_take(int *on)" in env:
    ok("sh1_env.c carries the request/take queue pair (the W172 law)")
else:
    bad("the request/take pair is missing from sh1_env.c")
bb = open(os.path.join(ROOT, "src/sh1_billboard.c")).read()
if re.search(r"sh1_env_cutscene_flashlight_take\(&fl\)[\s\S]{0,400}?"
             r"sh_env_flashlight_allowed\(env\)[\s\S]{0,200}?"
             r"sh_flashlight_set\(env, fl\)", bb):
    ok("the drain applies the request GATED by sh_env_flashlight_allowed")
else:
    bad("the gated drain is missing from sh_env_sync_live")
main = open(os.path.join(ROOT, "src/sh1_main.c")).read()
if re.search(r"K_F[\s\S]{0,600}?sh_env_flashlight_allowed\(&A->env\)"
             r"[\s\S]{0,200}?sh_flashlight_toggle", main):
    ok("the K_F user toggle is untouched (still the only writer outside"
       " cutscenes)")
else:
    bad("the K_F user-toggle law was disturbed")

print("")
if fails:
    print("W219 FLASHLIGHT GATE: %d FAILURE(S)" % len(fails))
    sys.exit(1)
print("W219 FLASHLIGHT GATE: ALL PASS")
