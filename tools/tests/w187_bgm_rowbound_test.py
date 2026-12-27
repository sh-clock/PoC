#!/usr/bin/env python3
"""w187_bgm_rowbound_test.py — W187-BGM: the BGM row families bound the
walk + the GARAGE1 map-track survey correction.

THE LAWS (the decomp):
  * func_800D32D0 (the UFO ending aftermath, map6_s02_2.c:1785-1808):
    case 0 freezes/locks (step++), case 1 = Bgm_CrossfadeToTrack(
    BgmCmd_Track5) (:1797 — the per-tick gate that holds the step until
    the 1.5/s fade completes), case 2 = the savegame writes +
    SysWork_StateSetNext(SysState_StatusMenu). The fn is the THIRD fn
    group of the UFO5 event-chain walk (fnGroup 2) and its case 1 row
    is the ONLY step evidence past the stepInc@0 — the walk must ENTER
    step 1 for the row to fire (the row fires at the step ENTRY,
    src/sh1_dms.c sem_enter_step).
  * func_800D1AF8 (GARAGE1, map5_s03_2.c:315-470): cases 1-9 are the
    vial-examine map messages (MAP_MSG 54/24/26 — :347/:364/:370) that
    run over the MAP's own track (the overlay header BgmCmd_Track7,
    map5_s03/header.c); case 10 = Bgm_CrossfadeToTrack(BgmCmd_Track34)
    (:399 — the audio GATE); case 11 starts the DMS playback. The
    cutscene's ARMED song is therefore the MAP's Track7, and the
    Track34 switch rides the case-10 row — never a t=0 front-load.

THE DEFECTS THIS GATE GUARDS (both fixed in W187-BGM):
  1. THE WALK STEP BOUND — the maxStep computation (BOTH loaders: the
     GLB embed's and the compiled tables') iterated every step-carrying
     family EXCEPT the W135-A6/W181 audio rows (crossfades/newSongs/
     songChanges) and the rumble/vibPlay windows. UFO5's fn group 2
     carries ONLY stepInc@0 + the crossfade@1 in the GLB embed (the
     falls markers that bound the compiled loader are not embedded),
     so the embed-loaded walk ended at step 0's advance and the
     aftermath music (Track5, the NextFear menu theme) NEVER fired.
  2. THE GARAGE1 SURVEY ROW — the armed track was front-loaded to the
     crossfade's own target (Track34), losing the engine's map-track
     window under the vial-examine messages (cases 1-9) and making the
     case-10 row the already-active no-op.

Usage: python3 tools/tests/w187_bgm_rowbound_test.py [BIN]
Env:   ROOMS (the dir holding RSU01FF.glb + ER0200.glb; default the
       repo's glbs_all). E2E skips when the rooms are absent.
Exit 0 PASS / 1 FAIL.
"""
# CHECK MAP (what each check proves — none is a tautology):
#   1. the SOURCE: the four audio families' mx-assignments exist in BOTH
#      loader regions (fails if a loop is dropped from either loader);
#   2a. the DATA, the defect: the PRE-fix embed bound leaves EXACTLY the
#      one measured unreachable row (UFO5 crossfades@1) — fails if the
#      census drifts or the row is removed;
#   2b. the DATA, the fix's blast radius: the falls-inclusive
#      (compiled-path) bound covers every audio row — a row beyond it
#      would be unreachable in BOTH paths even post-fix (a different
#      defect class this gate must not paper over);
#   3. the TABLE: GARAGE1 arms the map's Track7 and the Track34 switch
#      rides the case-10 row;
#   4. the E2E: the actual binary fires the rows (UFO5's two rows + the
#      aftermath crossfade law; GARAGE1's case-10 crossfade law).
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
ROOMS = os.environ.get("ROOMS", os.path.join(REPO, "glbs_all"))

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                          (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


# ---- 1. THE SOURCE: both bound blocks carry the audio row families ------
src = open(os.path.join(REPO, "src", "sh1_dms.c"), "r",
           encoding="utf-8", errors="replace").read()
# the two loader regions: the embed loader (sh1_dms_glb_tab_load, its bound
# block ~:3430-3575) and the compiled-tables loader (sh1_dms_sem_load_compiled
# :4033, its bound block ~:4329-4418) — split at the first declaration so
# each family's mx-ASSIGNMENT must appear exactly once per region (the
# comparison + the assignment share the mx[..fnGroup] reference; the
# assignment form `mx[p->FAM[i].fnGroup] =\s*p->FAM[i].FIELD` is the
# unambiguous one-per-loop marker)
SPLIT = src.find("static void sh1_dms_sem_load_compiled")
assert SPLIT > 0, "sh1_dms_sem_load_compiled not found in src/sh1_dms.c"
for fam, rhs in (("semCross", "step"), ("semSongChange", "step"),
                 ("semRumble", "lo"), ("semVibPlays", "step")):
    pat = (r"mx\[p->%s\[i\]\.fnGroup\]\s*=\s*p->%s\[i\]\.%s"
           % (fam, fam, rhs))
    n_emb = len(re.findall(pat, src[:SPLIT]))
    n_cmp = len(re.findall(pat, src[SPLIT:]))
    check("the step bound: %s bounds the walk in BOTH loaders "
          "(the embed + the compiled tables)" % fam,
          n_emb == 1 and n_cmp == 1,
          "the embed loader %d, the compiled loader %d" % (n_emb, n_cmp))

# ---- 2. THE DATA: the defect's exact blast radius ------------------------
d = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json")))
# the GLB embed's own family set (the W136-T4 emission list — falls is
# NOT embedded; the four audio families ARE, but PRE-W187-BGM they never
# fed the bound) = the PRE-fix embed walk's bounding families
EMBED_FAMS = ("msgs", "charaStates", "spawns", "waits", "sfxCalls",
              "timerSteps", "fades", "stepInc", "stepSet", "jumps",
              "audioGates", "awaitAnims", "timerSets", "lightIntensities",
              "fireStarts", "fireKills", "stepReset", "skipGates",
              "spawns2", "dmsLoads", "machineSets", "flagWrites",
              "camSets", "camShifts", "boneCams", "heroRotYs", "texts",
              "fxFlags", "bloodSplashes", "bloodPools", "bloodClears")


def bound(r, fg, fams):
    """the walk's maxStep for fn group fg over the given family set —
    the same law the C loaders compute (sh1_dms.c's two bound blocks:
    every row's step, the jumps'/stepSets'/skipGates' targets, the
    rumbles' lo window) over fams (EMBED_FAMS = the GLB embed's own
    family set; + falls = the compiled tables' set; + the four audio
    families = the post-W187-BGM form)."""
    m = 0
    for f in fams:
        for x in (r.get(f) or []):
            if not isinstance(x, dict) or x.get("fnGroup", 0) != fg:
                continue
            s = x.get("step", 0)
            if isinstance(s, int) and s > m:
                m = s
            t = x.get("target")
            if isinstance(t, int) and t > m:
                m = t
            lo = x.get("lo")
            if f == "rumbles" and isinstance(lo, int) and lo > m:
                m = lo
    return m


# (a) THE DEFECT, in the data: the PRE-fix embed bound (EMBED_FAMS only —
# the families the GLB embed carries; falls is NOT embedded) — exactly the
# measured case (UFO5's aftermath crossfade@1 over a 0 bound) must be the
# ONE unreachable row, or the census this gate guards has drifted
pre = []
for name, r in sorted(d["drivers"].items()):
    for fam in ("crossfades", "newSongs", "songChanges", "rumbles",
                "vibPlays"):
        for c in (r.get(fam) or []):
            key = "lo" if fam == "rumbles" else "step"
            v = c.get(key, 0)
            if isinstance(v, int) and v > 0 and \
                    v > bound(r, c.get("fnGroup", 0), EMBED_FAMS):
                pre.append("%s %s@%d" % (name, fam, v))
check("the census: the PRE-fix embed walk had EXACTLY the one measured "
      "unreachable row (UFO5 crossfades@1, fn group 2 — the NextFear "
      "aftermath, map6_s02_2.c:1797)",
      pre == ["UFO5 crossfades@1"], "got %s" % pre)
# (b) THE FIX's blast radius, in the data: post-fix the four audio families
# extend the bound themselves, so the honest census invariant is the OTHER
# path's — the falls-inclusive (compiled-tables) bound must already cover
# EVERY audio row (0 unreachable), else a row would be unreachable in BOTH
# paths even after this fix (a jump/gate defect, not a bound defect)
unreach = []
for name, r in sorted(d["drivers"].items()):
    for fam in ("crossfades", "newSongs", "songChanges", "rumbles",
                "vibPlays"):
        for c in (r.get(fam) or []):
            key = "lo" if fam == "rumbles" else "step"
            v = c.get(key, 0)
            if isinstance(v, int) and v > 0 and \
                    v > bound(r, c.get("fnGroup", 0),
                              EMBED_FAMS + ("falls",)):
                unreach.append("%s %s@%d" % (name, fam, v))
check("the census: every audio row's step is inside its fn group's "
      "falls-inclusive (compiled-path) bound (0 unreachable — the fix's "
      "one row was embed-only)", not unreach,
      "unreachable: %s" % unreach)

# ---- 3. THE GARAGE1 SURVEY ROW: the map track arms, the row rides -------
t = json.load(open(os.path.join(REPO, "tools", "cutscene_audio_table.json")))
g = t["cutscenes"]["GARAGE1"]
check("GARAGE1's armed track is the MAP's BgmCmd_Track7 (the overlay "
      "header; the vial-examine head plays over it)",
      (g.get("bgm") or {}).get("track") == "BgmCmd_Track7",
      "got %s" % (g.get("bgm") or {}).get("track"))
xf = [(r.get("step"), r.get("track")) for r in (g.get("crossfades") or [])]
check("GARAGE1's case-10 row: Bgm_CrossfadeToTrack(BgmCmd_Track34) rides "
      "the walk (map5_s03_2.c:399)",
      xf == [(10, "BgmCmd_Track34")], "got %s" % xf)

# ---- 4. THE E2E -----------------------------------------------------------
def boot(room, dms, secs):
    p = os.path.join(ROOMS, room + ".glb")
    if not os.path.isfile(p):
        return None, ""
    env = dict(os.environ, FOGPOC_CUTTRACE="1", FOGPOC_VERBOSE="1")
    b = subprocess.run([BIN, "--glb", p, "--cutscene", dms,
                        "--audio-dump", os.devnull, "--audio-seconds",
                        str(secs)], cwd=REPO, env=env, capture_output=True,
                       text=True, timeout=560)
    return b.returncode, (b.stdout or "") + (b.stderr or "")


if not os.path.isfile(BIN):
    print("SKIP E2E: fog_poc not built")
else:
    rc, out = boot("RSU01FF", "UFO5", 420)
    if rc is None:
        print("SKIP E2E UFO5: RSU01FF.glb absent under %s" % ROOMS)
    else:
        check("UFO5 E2E: the ending row fires (Track41, fn group 1 "
              "step 0 — map6_s02_2.c:620)",
              rc == 0 and re.search(r"step 0: the BGM row fires "
                                    r"\(track BgmCmd_Track41", out)
              is not None)
        check("UFO5 E2E: THE AFTERMATH ROW FIRES (Track5, fn group 2 "
              "step 1 — map6_s02_2.c:1797; the pre-W187 walk ended at "
              "step 0's advance and never entered case 1)",
              rc == 0 and re.search(r"step 1: the BGM row fires "
                                    r"\(track BgmCmd_Track5", out)
              is not None)
        check("UFO5 E2E: the aftermath crossfade runs the engine law "
              "(the fade engages Track41 -> Track5, then the Sd_BgmSet "
              "moment)",
              rc == 0 and
              "the crossfade fade engages: BgmCmd_Track41 -> "
              "BgmCmd_Track5" in out and
              "the crossfade completes: the pending song starts "
              "(BgmCmd_Track41 -> BgmCmd_Track5" in out)
    rc, out = boot("ER0200", "GARAGE1", 200)
    if rc is None:
        print("SKIP E2E GARAGE1: ER0200.glb absent under %s" % ROOMS)
    else:
        check("GARAGE1 E2E: the case-10 row fires the REAL crossfade "
              "(the fade engages Track7 -> Track34 — the engine's audio "
              "gate, map5_s03_2.c:399)",
              rc == 0 and
              "the crossfade fade engages: BgmCmd_Track7 -> "
              "BgmCmd_Track34" in out and
              "the crossfade completes: the pending song starts "
              "(BgmCmd_Track7 -> BgmCmd_Track34" in out)

print()
if fails:
    print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL PASS — the W187-BGM row-bound + the GARAGE1 map-track law")
