#!/usr/bin/env python3
"""w160_bed_suppress_play_form_test.py — the cutscene bed-row suppression law.

THE DEFECT (W160)
-----------------
`cs_walk_covered_ids()` (src/sh1_audio.c) collects the sfxIds the W122 driver
semantics walk will replay, so `sh1_audio_cutscene_arm` can suppress the GLB
audio bed's own row for the SAME site (the W123 double-fire law).  Its own log
line states the law it believes it applies:

    "[audio] cutscene bed row sfxId %d (%s) suppressed — the W122 walk fires
     the same site (the W123 double-fire law's W134-A9 SFX extension)"

It collects **every** `sfxCalls[].sfxId` — including rows whose `form` is
`"stop"`.  But the walk's dispatch (src/sh1_dms.c `sem_sfx_dispatch`) is

    form 1 -> sh1_audio_sfx_stop(sfxId)       Sd_SfxStop, sd_call.c:658-660
    form 2 -> sh1_audio_sfx_play(sfxId, 0, 0) Sfx_WithFlagsPlay, sfx.c:151-202
    else   -> sh1_audio_sd_call(sfxId)        sd_call.c:105-149, which PLAYS
                                              only for tasks 1280..1791
                                              (:121-125, Sd_SfxPlay)

so a `form:"stop"` row never plays anything.  The bed row that WOULD have
played the sound is suppressed anyway, and the sound is SILENT.

THE ORIGINAL CODE'S OWN VERDICT (harnesses/cutscene-emulator — the decomp's
own objects linked with swanstation's GTE, run on the real US disc files):

    $EMU/emu MAP6_S04 func_800E3244 15000 AMUSE1.txt
    T 415 8 9 0 573440 sfx(1625,-9,191) sfx(1624,-9,191)

The original game PLAYS both at case 8 (map6_s04_2.c:2526-2527).

WHAT THIS TEST ASSERTS
  A. the C source's own law (src/sh1_audio.c + src/sh1_dms.c text);
  B. the corpus-wide classification, from the shipped tools/driver_semantics
     .json — which bed rows are suppressed although nothing plays them;
  C. (optional, when W160_PORT + W160_GLB are given) the PRODUCT path: boot
     AMUSE1 through the traced port and assert the two sfx fires appear.

Run:  python3 tools/tests/w160_bed_suppress_play_form_test.py
      W160_PORT=<traced port binary> W160_GLB=<glbs_all dir> [W160_SECS=60]
"""
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AUDIO_C = os.path.join(ROOT, "src", "sh1_audio.c")
DMS_C = os.path.join(ROOT, "src", "sh1_dms.c")
SEM = os.path.join(ROOT, "tools", "driver_semantics.json")

fails = []
checks = 0


def ck(cond, msg):
    global checks
    checks += 1
    if not cond:
        fails.append(msg)


# ---------------------------------------------------------------- A. the C law
audio = open(AUDIO_C).read()
dms = open(DMS_C).read()

m = re.search(r"static int cs_walk_covered_ids\(.*?\n\}\n", audio, re.S)
ck(m is not None, "A1: cs_walk_covered_ids not found in src/sh1_audio.c")
body = m.group(0) if m else ""
ck('"sfxId"' in body,
   "A2: cs_walk_covered_ids no longer reads the sfxCalls rows")

# the walk's dispatch must still be the three-form law this test models
ck("if (form == 1) sh1_audio_sfx_stop(sfxId);" in dms and
   "else if (form == 2) sh1_audio_sfx_play(sfxId, 0, 0);" in dms,
   "A3: sem_sfx_dispatch is no longer the W157 three-form dispatch")

# sh1_audio_sd_call must still play only the 1280..1791 family
sd = re.search(r"void sh1_audio_sd_call\(int task\) \{.*?\n\}\n", audio, re.S)
ck(sd is not None and "sh1_audio_sfx_play(task, 0, 0)" in sd.group(0),
   "A4: sh1_audio_sd_call no longer routes [1280,1791] to Sd_SfxPlay")
ck(sd is not None and "(task >> 8) & 0xFF" in sd.group(0),
   "A5: sh1_audio_sd_call no longer switches on the high byte (sd_call.c:108)")

# THE FIX: the covered set must be form-aware
form_aware = ('"form"' in body) or ('jstr(' in body and 'form' in body)
ck(form_aware,
   "A6: cs_walk_covered_ids still collects EVERY sfxCalls sfxId whatever its "
   "form — a form:\"stop\" row (Sd_SfxStop, sd_call.c:658-660) suppresses the "
   "bed row although the walk never plays it (AMUSE1: Sfx_Unk1625/"
   "Sfx_Unk1624, map6_s04_2.c:2526-2527 vs :2565/:2679-2680)")

# ------------------------------------------------- B. the corpus-wide truth
sem = json.load(open(SEM))["drivers"]


def walk_plays(sfx_id, form):
    """src/sh1_dms.c sem_sfx_dispatch + src/sh1_audio.c sh1_audio_sd_call."""
    if form == "stop":
        return False
    if form == "withFlagsMonoNoDist":
        return True
    if not isinstance(sfx_id, int):
        return False
    return ((sfx_id >> 8) & 0xFF) in (5, 6)      # sd_call.c:121-125


def sfx_rows(name):
    d = sem.get(name) or {}
    return [(r.get("sfxId"), r.get("form") or "sdCall")
            for r in (d.get("sfxCalls") or [])]


amuse1 = sfx_rows("AMUSE1")
ck((1625, "stop") in amuse1 and (1624, "stop") in amuse1,
   "B1: AMUSE1's extracted sfxCalls no longer carry the two stop rows — the "
   "premise of this audit changed; re-derive before trusting it")
for sid in (1625, 1624):
    ck(not any(walk_plays(s, f) for s, f in amuse1 if s == sid),
       "B2: the AMUSE1 walk DOES play sfxId %d — the defect would be gone" % sid)

last4 = sfx_rows("LAST4")
played = [s for s, f in last4 if walk_plays(s, f)]
ck(1689 in played and 1688 in played,
   "B3: LAST4's two withFlagsMonoNoDist rows (:6750 / :6811) must still count "
   "as walk-PLAYED so their bed rows stay suppressed (no double fire)")

for sid, form, want in [(1625, "stop", False), (1624, "stop", False),
                        (19, "sdCall", False), (4567, "sdCall", False),
                        (1625, "withFlagsMonoNoDist", True),
                        (1689, "withFlagsMonoNoDist", True),
                        (1337, "sdCall", True)]:
    ck(walk_plays(sid, form) == want,
       "B4: walk_plays(%r,%r) != %r" % (sid, form, want))

# --------------------------------------------------- C. the product path (E2E)
port = os.environ.get("W160_PORT")
glbdir = os.environ.get("W160_GLB")
if port and glbdir:
    secs = os.environ.get("W160_SECS", "60")
    glb = os.path.join(glbdir, "APU0002.glb")
    if not os.path.exists(glb):
        fails.append("C0: %s missing" % glb)
    else:
        st = tempfile.mktemp(suffix=".txt")
        env = dict(os.environ, E_STATE=st)
        r = subprocess.run([port, "--glb", glb, "--cutscene", "AMUSE1",
                            "--audio-dump", "/dev/null",
                            "--audio-seconds", secs],
                           cwd=ROOT, env=env, capture_output=True)
        err = (r.stderr or b"").decode("utf-8", "replace")
        out = (r.stdout or b"").decode("utf-8", "replace")
        trace = open(st).read() if os.path.exists(st) else ""
        # the audible fire of a bed row is cs_fire_row (sh1_audio.c:2908 —
        # v->playing = 1 + sh1_adsr_key_on on the row's own voices); the
        # traced port logs it as "row(<sfx name>)".
        ck("row(Sfx_Unk1625)" in trace,
           "C1: AMUSE1 never fires its Sfx_Unk1625 bed row — the original code "
           "plays it (sfx(1625,-9,191) at timer 140.0)")
        ck("row(Sfx_Unk1624)" in trace,
           "C2: AMUSE1 never fires its Sfx_Unk1624 bed row — the original code "
           "plays it (sfx(1624,-9,191) at timer 140.0)")
        ck("suppressed — the W122 walk fires the same site" not in err,
           "C3: the AMUSE1 bed rows are still suppressed as 'walk-covered' "
           "although the walk only stops them")
        mt = re.search(r"^T \d+ \d+ \d+ \d+ (\d+) \S* ?-? ?row\(Sfx_Unk1625\)",
                       trace, re.M)
        if mt:
            print("E2E: Sfx_Unk1625/Sfx_Unk1624 fire at timer %.2f "
                  "(the original code: 140.00)"
                  % (int(mt.group(1)) / 4096.0))
        print("E2E: rc=%s, %d trace lines" % (r.returncode,
                                             trace.count("\n")))
else:
    print("(E2E skipped — set W160_PORT and W160_GLB to run the product path)")

print("%d checks" % checks)
if fails:
    print("FAIL (%d)" % len(fails))
    for f in fails:
        print("  -", f)
    sys.exit(1)
print("ALL PASS")
