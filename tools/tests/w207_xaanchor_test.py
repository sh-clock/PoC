#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""w207_xaanchor_test.py — W207-XAANCHOR: THE AUDIBLE XA KEY-ON'S ENABLEAUDIO
ANCHOR.

THE LAW (silent-hill-decomp, read LIVE below — never hardcoded):
  The engine's audible dialogue-XA start is NOT the fire tick. The fire
  (Sd_XaAudioPlayTaskAdd, sd_call.c:828-844) only queues the task pool
  (the implicit stop walk, task 2, THEN the load walk, task 1) and sets
  xaAudioIdx synchronously (:840) — the serial CD-mix is OFF at that
  instant (the standing Mute's SdSetSerialAttr(0,0,0), sd_call.c:1110)
  and stays off through BOTH walks. The AUDIBLE key-on is the load walk's
  LAST state:
      XaLoadState_EnableAudio (sd_call.c:967-978):
        xaAudioIdx = xaAudioIdxCheck            (:968)
        SdSetSerialAttr(0, 0, 1)                (:970)  <- THE AUDIBLE START
        vSyncTimeSinceBoot = VSync(Count); currentTime = 0   (:971-972)
  SdSetSerialAttr(0,0,1) is SS_SERIAL_A/SS_MIX mode 1 = SPU_COMMON_CDMIX
  ON (smf_snd.c:440-466) — the CD input opens onto the SPU. The 8-state
  load walk (Initialize :862-904 -> SetMode :906-912 -> PrepareFilter
  :917-921 -> SetFilter :923-929 -> CalculateLba :931-948 -> Seek :950-
  956 -> StartRead :958-965 -> EnableAudio :967-978) advances ONE state
  per Sd_TaskPoolExecute (case 1, sd_call.c:1696-1698), one per MainLoop
  iteration — AFTER the implicit stop walk (S ticks, the task-2 ordering
  :838-842). So the engine's audible start = fire + S + 7 ticks.

THE MEASUREMENT (the cutscene emulator — the ORIGINAL machine code, the
  serial taps added at scene.inc: the W207 harness copy under
  audit_cutscene/emu_README.md): for every SD_Call in the XA-play task
  range [4096,5887] (sd_call.c:139-148), the next serialattr(0,0,1):
    NURSE2.0 (MAP7_S01 func_800D7A60, E_PRE=func_800D725C, E_YES=1):
      4662: fire+19 (E_VB=2, real CD) / fire+11 (E_CD=0 first-try,
      standing 0 -> S=4: 4 stop + 8 load - 1 = 11 EXACT) / fire+27
      (E_VB=0, the original rate)
    AMUSE2.0 (MAP6_S04 func_800E3EF4, E_PRE=func_800E558C, 34 lines):
      fire+13..24 (E_VB=2 real CD), fire+11..18 (first-try; 11 = the
      fresh-stop class, 18 = the double-stop class — the page-advance
      SD_Call(19) + the fire's own task-2 both walk), fire+12..23 (E_VB=0)
  The port keyed the voice AT THE FIRE (the W122 collapse) — every line
  started 11-24 ticks (~0.37-0.80 s at the 30 Hz tick) EARLY.

THE PORT LAW (src/sh1_audio.c, W207): the fire STAGES the key-on
  (g_xaKeyonVoice) and the clock's EnableAudio edge — the SAME
  g_xaLoadTicks == 0 transition that re-arms g_xaIdxEngine (the W166
  ladder's :968 twin) and originates the #925 stream clock — applies the
  SPU key-on form (counter reset, playing, the ADSR Attack from 0,
  spu.cpp:975/:986). The stage dies on: the stop compaction (the engine's
  TaskPoolAdd(2) removes the standing play task, sd_call.c:1203-1220 —
  the line NEVER becomes audible), the re-fire's supersede, and the pool
  resets. The #925 hold law, the #1020 boot form (g_xaVol = 84), the
  W153-A stop machine and the W149 duck are untouched.

GATES:
  A. THE ENGINE LAW, transcribed live from the decomp (the EnableAudio
     state's SdSetSerialAttr(0,0,1) + the xaAudioIdx/tracking writes; the
     8-state load-walk switch; the fire's pool order; the executor
     cadence; the Mute's (0,0,0) cut; SdSetSerialAttr's CDMIX semantics).
  B. THE PORT'S SHIPPED FORM (the staged key-on; the edge in the clock;
     the three death paths; the untouched #925/#1020/#153-A/#149 laws).
  C. THE BEHAVIORAL E2E (the unity-include C harness): the silent fire
     (playing 0, the timeline armed), the key-on EXACTLY at the S+8th
     clock call, the #925 countdown starting the tick AFTER the edge, the
     check ladder, the stop machine on the keyed voice, the compaction
     cancel, the supersede.
  D. THE LIVE WALK (NURSE2 on ER04FD, the staged BLISA payload — the
     #925 gate's corpus form): the 4662 fire -> the key-on trace span ==
     S + 7 steptrace ticks (the twin's EnableAudio edge), NOT 0 (the
     fire-synchronous defect form).

Usage: python3 tools/tests/w207_xaanchor_test.py
Env:   SH1_DECOMP (the decomp root), CORPUS (the dir holding
       glbs_all/ER04FD.glb + glbs_chara/BLISA.glb)
Exit:  0 all PASS (D SKIPs out, exit 0, without the corpus), 1 any FAIL
"""
import base64
import json
import math
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("XAANCHOR_REPO",
                      os.path.abspath(os.path.join(HERE, "..", "..")))
DECOMP = os.environ.get("SH1_DECOMP", "")
if not DECOMP:
    for p in ("/home/z/my-project/repos/decomp",
              "/home/z/my-project/repos/silent-hill-decomp",
              os.path.join(os.path.dirname(REPO), "silent-hill-decomp")):
        if os.path.isdir(os.path.join(p, "src", "maps")):
            DECOMP = p
            break
BIN = os.path.join(REPO, "fog_poc")
CORPUS = os.environ.get("CORPUS", REPO)

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)
    return ok


def text_of(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def stop_walk_ticks(vol):
    """The port's own law (xa_stop_walk_ticks — the engine's FadeOut
    -24/tick ladder + Mute + PauseDisc + Cleanup, sd_call.c:1094-1142,
    PR #933's 1-tick floor)."""
    t = 1 if vol < 2 else 0
    while vol >= 2:
        vol -= 24
        t += 1
    return t + 3


# ---------------------------------------------------------------- A + B --
def source_laws():
    print("=" * 72)
    print("W207-XAANCHOR: THE AUDIBLE XA KEY-ON'S ENABLEAUDIO ANCHOR")
    print("=" * 72)
    aud = text_of(os.path.join(REPO, "src", "sh1_audio.c"))

    print("== A. THE ENGINE LAW (sd_call.c + smf_snd.c, live) ==")
    if not (DECOMP and os.path.isfile(os.path.join(
            DECOMP, "src", "bodyprog", "sound", "sd_call.c"))):
        print("[SKIP] A: no decomp at SH1_DECOMP — the engine cites are "
              "not checked")
        return aud
    sd = text_of(os.path.join(DECOMP, "src", "bodyprog", "sound",
                              "sd_call.c"))
    smf = text_of(os.path.join(DECOMP, "src", "bodyprog", "libsd",
                               "smf_snd.c"))

    m = re.search(r"case XaLoadState_EnableAudio:(.*?)\n\s*break;", sd, re.S)
    ea = m.group(1) if m else ""
    check("A1 the EnableAudio state exists (sd_call.c:967-978)", bool(ea))
    check("A2 THE AUDIBLE KEY-ON: SdSetSerialAttr(0, 0, 1) at "
          "EnableAudio (sd_call.c:970 — the serial CD-mix opens)",
          "SdSetSerialAttr(0, 0, 1)" in ea)
    check("A3 the same tick re-sets xaAudioIdx (:968)",
          re.search(r"xaAudioIdx = xaAudioIdxCheck;", ea) is not None or
          re.search(r"xaAudioIdx\s*=\s*xaAudioIdx", ea) is not None)
    check("A4 the same tick re-anchors the stream clock (:971-972 — the "
          "#925 law's origin)",
          re.search(r"xaAudioPlayCurrentTime\s*=\s*0", ea) is not None)

    # the 8-state load walk, in the engine's own order
    states = re.findall(r"case XaLoadState_(\w+):", sd)
    want = ["Initialize", "SetMode", "PrepareFilter", "SetFilter",
            "CalculateLba", "Seek", "StartRead", "EnableAudio"]
    first8 = states[:8] if len(states) >= 8 else states
    check("A5 the load walk is the 8-state ladder, EnableAudio LAST "
          "(sd_call.c:860-979 — the key-on is the 8th state: the audible "
          "start = fire + S + 7)",
          first8 == want, "%s" % (first8,))

    m = re.search(r"void Sd_XaAudioPlayTaskAdd\(.*?\n\{(.*?)\n\}", sd, re.S)
    pbody = m.group(1) if m else ""
    i2 = pbody.find("Sd_TaskPoolAdd(2);")
    i1 = pbody.find("Sd_TaskPoolAdd(1);")
    check("A6 the fire queues the stop task FIRST (pool 2) then the play "
          "task (pool 1) — the walk, not the fire, carries the line "
          "(sd_call.c:838-842)",
          0 <= i2 < i1)
    check("A7 the fire itself writes NO serial attr (the audible surface "
          "is absent from Sd_XaAudioPlayTaskAdd — silent fire)",
          "SdSetSerialAttr" not in pbody)

    check("A8 the executor runs ONE load-walk state per tick (case 1 -> "
          "Sd_XaAudioPlay, sd_call.c:1696-1698)",
          re.search(r"case 1:\s*\n\s*Sd_XaAudioPlay\(\);", sd) is not None)

    m = re.search(r"XaStopState_Mute:(.*?)XaStopState_PauseDisc", sd, re.S)
    check("A9 the stop Mute's cut (SdSetSerialAttr(0,0,0), sd_call.c:1110 "
          "— the mix is OFF until the next EnableAudio)",
          bool(m) and "SdSetSerialAttr(0, 0, 0)" in m.group(1))

    m = re.search(r"void SdSetSerialAttr\(.*?\n\{(.*?)\n\}", smf, re.S)
    sbody = m.group(1) if m else ""
    check("A10 SdSetSerialAttr(0,0,1) = SS_SERIAL_A/SS_MIX mode 1 = "
          "SPU_COMMON_CDMIX on (smf_snd.c:440-466 — the CD input opens "
          "onto the SPU: the AUDIBLE start)",
          "SPU_COMMON_CDMIX" in sbody and "cd.mix = mode" in sbody)

    print("== B. THE PORT'S SHIPPED FORM (src/sh1_audio.c) ==")
    check("B1 the staged key-on state exists (g_xaKeyonVoice)",
          re.search(r"static int g_xaKeyonVoice = -1;", aud) is not None)

    m = re.search(r"int sh1_audio_dialogue_xa_fire\(int sfxId\)\s*\{"
                  r"(.*?)\n\}\n", aud, re.S)
    fire = m.group(1) if m else ""
    check("B2 the fire STAGES the key-on (g_xaKeyonVoice = vi — the "
          "engine's fire is silent; the mix opens at EnableAudio)",
          bool(fire) and "g_xaKeyonVoice = vi;" in fire)
    check("B3 the fire does NOT key the voice (no playing=1/adsr key-on "
          "at the fire — the old W122 collapse is gone)",
          bool(fire) and
          "sh1_adsr_key_on(&v->adsr);" not in fire and
          "v->playing = 1;" not in fire)
    check("B4 the fire's Initialize volume write stands (the load walk's "
          ":900-901 law, ported to the arm — inaudible until the mix "
          "opens)",
          "g_xaVol = serialVol;" in fire and
          "v->gain = (float)serialVol / 128.0f;" in fire)
    check("B5 the #149 duck still arms at the fire (sd_call.c:861-866)",
          "sh1_bgm_xa_duck(1);" in fire)
    check("B6 the #166 timeline arm stands (stop walk from the standing "
          "volume + the 8-state load walk)",
          "g_xaStopTicks = xa_stop_walk_ticks(g_xaVol);" in fire and
          "g_xaLoadTicks = 8;" in fire)

    m = re.search(r"void sh1_audio_dialogue_xa_clock\(double dt\)\s*\{"
                  r"(.*?)\n\}\n", aud, re.S)
    clock = m.group(1) if m else ""
    i_ea = clock.find("g_xaIdxEngine = g_xaIdxQueued;")
    i_next = clock.find("W166: THE LINE-END AUTO-STOP", i_ea)
    edge = clock[i_ea:i_next] if 0 <= i_ea < i_next else ""
    check("B7 the clock's EnableAudio edge applies the key-on (the same "
          "tick as the :968 xaAudioIdx re-arm — counter reset + playing "
          "+ the ADSR Attack from 0)",
          bool(edge) and "kv->counter = 0;" in edge and
          "kv->playing = 1;" in edge and
          "sh1_adsr_key_on(&kv->adsr);" in edge)
    check("B8 the edge does NOT re-write the gain (the engine's "
          "EnableAudio state touches only the mix, sd_call.c:967-978 — "
          "the volume rode the load walk's Initialize write, :900-901)",
          bool(edge) and "kv->gain" not in edge.replace(
              "The gain is NOT re-written here", ""))
    check("B9 the edge consumes the stage (a -1 stage keys nothing — the "
          "cancelled/superseded/data-only silent classes)",
          bool(edge) and "g_xaKeyonVoice = -1;" in edge and
          "g_xaKeyonVoice >= 0" in edge)

    m = re.search(r"void sh1_audio_dialogue_xa_stop\(void\)\s*\{"
                  r"(.*?)\n\}", aud, re.S)
    stop = m.group(1) if m else ""
    m = re.search(r"if \(g_xaLoadTicks > 0\) \{(.*?)\}", stop, re.S)
    comp = m.group(1) if m else ""
    check("B10 the stop's compaction cancels the staged key-on (the "
          "engine's TaskPoolAdd(2) removes the standing play task, "
          "sd_call.c:1203-1220 — the line never becomes audible)",
          bool(comp) and "g_xaKeyonVoice = -1;" in comp)

    m = re.search(r"static void xa_stop_supersede\(void\)\s*\{"
                  r"(.*?)\n\}", aud, re.S)
    sup = m.group(1) if m else ""
    check("B11 the re-fire's supersede clears the stage (the superseded "
          "line never reaches EnableAudio)",
          bool(sup) and "g_xaKeyonVoice = -1;" in sup)

    m = re.search(r"void sh1_audio_dialogue_xa_boot_form\(void\)\s*\{"
                  r"(.*?)\n\}", aud, re.S)
    boot = m.group(1) if m else ""
    check("B12 the #1020 boot form clears the stage (no line keyed at "
          "the SD_Init form — xaAudioIdx = 0, sd_call.c:356)",
          bool(boot) and "g_xaKeyonVoice = -1;" in boot and
          "g_xaVol = 84;" in boot)
    n_reset = aud.count("g_xaKeyonVoice = -1;")
    check("B13 the pool teardowns clear the stage too (sh1_audio_free + "
          "cs_pool_reset + the boot form + the supersede + the "
          "compaction + the consume = 6 sites)",
          n_reset >= 6, "%d clear sites" % n_reset)

    # the #925 law untouched: the countdown still gated on the walk
    check("B14 the #925 hold law stands (the length countdown frozen "
          "while the walk runs — the EnableAudio origin)",
          "g_xaStopTicks > 0 || g_xaLoadTicks > 0" in clock and
          re.search(r"if \(g_xaStopTicks > 0 \|\| g_xaLoadTicks > 0\) "
                    r"\{\s*\n\s*/\* the task-pool walk runs", clock)
          is not None)
    return aud


# ---------------------------------------------------------------- C ------
def make_wav44(frames=22050, rate=44100):
    """A 44100 wav44 payload (0.5 s square wave) — the CD-ROM
    output-stage stream form (the xa_stop_law_test pattern)."""
    data = bytearray()
    for i in range(frames):
        s = 8000 if (i // 220) % 2 == 0 else -8000
        data += struct.pack("<hh", s, s)
    hdr = b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVE"
    fmt = b"fmt " + struct.pack("<IHHIIHH", 16, 1, 2, rate, rate * 4, 4, 16)
    dt = b"data" + struct.pack("<I", len(data))
    return base64.b64encode(bytes(hdr + fmt + dt + bytes(data))).decode()


HARNESS = r"""
/* the fog_poc.c include order VERBATIM (the xa_stop_law_test D form) */
#define main sh1_main_unused
#include "%REPO%/src/sh1_platform.c"
#include "%REPO%/src/sh1_perf.c"
#include "%REPO%/src/sh1_json.c"
#include "%REPO%/src/sh1_inflate.c"
#include "%REPO%/src/sh1_math.c"
#include "%REPO%/src/sh1_scene.c"
#undef main
#include "%REPO%/src/sh1_audio.c"
#include "%REPO%/src/sh1_bgm.c"
const char *sh1_main_glb_dir(void) { return 0; }
int sh1_log_verbose(void) { return 0; }
int main(int argc, char **argv) {
    static char b64[1 << 22];
    FILE *f = fopen(argv[1], "r");
    if (!f || !fgets(b64, sizeof b64, f)) { printf("REG fail\n"); return 1; }
    b64[strcspn(b64, "\r\n")] = 0;
    fclose(f);
    /* the default-branch lines: 4150/4151 -> volXa 84 -> serial 83 */
    if (!sh1_audio_xa_register(4150, b64)) { printf("REG fail\n"); return 1; }
    if (!sh1_audio_xa_register(4151, b64)) { printf("REG fail\n"); return 1; }

    /* ---- C1: the fresh fire is SILENT — the key-on is staged ------- */
    int vi = sh1_audio_dialogue_xa_fire(4150);
    printf("FIRE vi=%d gain=%.6f vol=%d playing=%d stop=%d load=%d"
           " duck=%d stream=%.1f chk=%d\n",
           vi, (double)g_voices[vi].gain, g_xaVol,
           g_voices[vi].playing, g_xaStopTicks, g_xaLoadTicks,
           sh1_bgm_vol_target(), g_dlgStreamLeft,
           sh1_audio_dialogue_xa_check());
    /* ---- C2: the walk — the key-on at the EnableAudio edge --------- */
    for (int t = 1; t <= 17; t++) {
        sh1_audio_dialogue_xa_clock(1.0 / 30.0);
        printf("TICK %d playing=%d load=%d stop=%d idx=%d pending=%d"
               " stream=%.1f chk=%d\n",
               t, g_voices[vi].playing, g_xaLoadTicks, g_xaStopTicks,
               g_xaIdxEngine, g_xaTaskPending, g_dlgStreamLeft,
               sh1_audio_dialogue_xa_check());
    }
    /* ---- C3: the stop machine on the KEYED voice (the W153-A law) -- */
    sh1_audio_dialogue_xa_stop();
    printf("ARM voice=%d vol=%d\n", g_xaStopVoice, g_xaVol);
    for (int t = 18; t <= 25; t++) {
        sh1_audio_dialogue_xa_clock(1.0 / 30.0);
        printf("MUT t=%d state=%d vol=%d gain=%.6f playing=%d duck=%d"
               " stream=%.1f stopping=%d\n",
               t, g_xaStopState, g_xaVol,
               (g_xaStopVoice >= 0 && g_xaStopVoice < g_voiceCount)
                   ? (double)g_voices[g_xaStopVoice].gain : -1.0,
               (g_xaStopVoice >= 0 && g_xaStopVoice < g_voiceCount)
                   ? g_voices[g_xaStopVoice].playing : -1,
               sh1_bgm_vol_target(), g_dlgStreamLeft, g_xaStopping);
    }
    /* ---- C4: the re-key (standing 0 after the Mute -> S=4) --------- */
    int vi2 = sh1_audio_dialogue_xa_fire(4150);
    printf("REKEY vi=%d gain=%.6f vol=%d playing=%d stop=%d load=%d\n",
           vi2, (double)g_voices[vi2].gain, g_xaVol,
           g_voices[vi2].playing, g_xaStopTicks, g_xaLoadTicks);
    for (int t = 1; t <= 13; t++) {
        sh1_audio_dialogue_xa_clock(1.0 / 30.0);
        printf("REKEYTICK %d playing=%d load=%d stop=%d stream=%.1f\n",
               t, g_voices[vi2].playing, g_xaLoadTicks, g_xaStopTicks,
               g_dlgStreamLeft);
    }
    /* ---- C5: the supersede — W222: the old line FADES from the fire
     * (the engine's own stop task at the fire, sd_call.c:838+1094-1103),
     * the new key-on lands at ITS OWN edge (the exclusivity law) --- */
    int vi3 = sh1_audio_dialogue_xa_fire(4151);
    printf("SUPERSEDE oldPlaying=%d newVi=%d newGain=%.6f newPlaying=%d"
           " stop=%d load=%d\n",
           g_voices[vi2].playing, vi3, (double)g_voices[vi3].gain,
           g_voices[vi3].playing, g_xaStopTicks, g_xaLoadTicks);
    for (int t = 1; t <= 16; t++) {
        sh1_audio_dialogue_xa_clock(1.0 / 30.0);
        printf("SUPTICK %d oldGain=%.6f oldPlaying=%d newPlaying=%d load=%d"
               " duck=%d\n",
               t, (double)g_voices[vi2].gain, g_voices[vi2].playing,
               g_voices[vi3].playing, g_xaLoadTicks, sh1_bgm_vol_target());
    }
    /* ---- C6: the compaction cancel — a stop during the pending walk
     * kills the staged key-on: the line NEVER becomes audible -------- */
    int vi4 = sh1_audio_dialogue_xa_fire(4150);
    (void)vi4;
    for (int t = 0; t < 3; t++)
        sh1_audio_dialogue_xa_clock(1.0 / 30.0);   /* mid-walk */
    sh1_audio_dialogue_xa_stop();                   /* the compaction */
    int everPlayed = 0;
    for (int t = 0; t < 12; t++) {
        sh1_audio_dialogue_xa_clock(1.0 / 30.0);
        if (g_voices[vi4].playing) everPlayed = 1;
    }
    printf("CANCEL everPlayed=%d load=%d stream=%.1f\n",
           everPlayed, g_xaLoadTicks, g_dlgStreamLeft);
    return 0;
}
""".replace("%REPO%", REPO)


def behavioral():
    print("== C. THE BEHAVIORAL E2E (the unity-include C harness) ==")
    tmp = tempfile.mkdtemp(prefix="w207_xa_")
    hpath = os.path.join(tmp, "harness.c")
    with open(hpath, "w") as f:
        f.write(HARNESS)
    b64f = os.path.join(tmp, "payload.b64")
    with open(b64f, "w") as f:
        f.write(make_wav44() + "\n")
    cc = subprocess.run(["cc", "-O1", "-std=c99", "-I",
                         os.path.join(REPO, "src"), "-o",
                         os.path.join(tmp, "xa_anchor_harness"), hpath,
                         "-lm"], capture_output=True, text=True)
    if cc.returncode:
        return check("C0 the harness builds (the unity includes)", False,
                     cc.stderr[-300:])
    check("C0 the harness builds (the unity includes)", True)
    rr = subprocess.run([os.path.join(tmp, "xa_anchor_harness"), b64f],
                        capture_output=True, text=True, timeout=120)
    out = rr.stdout
    lines = {}
    for ln in out.splitlines():
        for k in ("FIRE ", "ARM ", "REKEY ", "SUPERSEDE ", "CANCEL "):
            if ln.startswith(k):
                lines[k.strip()] = ln
        for k in ("TICK ", "MUT t=", "REKEYTICK ", "SUPTICK "):
            if ln.startswith(k):
                lines.setdefault(k.strip(), []).append(ln)

    S84 = stop_walk_ticks(84)   # the fresh-session standing (#1020's 84)
    S0 = stop_walk_ticks(0)     # the post-Mute standing

    m = re.search(r"FIRE vi=(-?\d+) gain=([\d.]+) vol=(\d+) playing=(\d+)"
                  r" stop=(\d+) load=(\d+) duck=(\d+) stream=([\d.-]+)"
                  r" chk=(\d+)", lines.get("FIRE", ""))
    check("C1 the fire is SILENT: the Initialize volume + the duck + the "
          "timeline arm land (gain 83/128, vol 83, duck 24, stream 62) "
          "but playing = 0 and the pool walks queue (stop %d, load 8)"
          % S84,
          bool(m) and m.group(2) == "0.648438" and m.group(3) == "83"
          and m.group(4) == "0" and m.group(5) == str(S84)
          and m.group(6) == "8" and m.group(7) == "24"
          and m.group(8) == "62.0",
          lines.get("FIRE", "missing"))

    ticks = lines.get("TICK", [])
    keyon_tick = None
    played_early = False
    for ln in ticks:
        mm = re.search(r"TICK (\d+) playing=(\d+)", ln)
        if not mm:
            continue
        t, playing = int(mm.group(1)), int(mm.group(2))
        if playing and keyon_tick is None:
            keyon_tick = t
        if playing and t < S84 + 8:
            played_early = True
    check("C2 THE KEY-ON LANDS AT THE ENABLEAUDIO EDGE: playing stays 0 "
          "through the whole walk and flips to 1 EXACTLY at clock call "
          "#%d (S(%d from the 84 standing) + 8 load states — the engine's "
          "fire+S+7 in-tick form on the port's clock-at-head twin)"
          % (S84 + 8, S84),
          keyon_tick == S84 + 8 and not played_early,
          "key-on at call #%s" % keyon_tick)

    # the #925 law: the countdown starts the tick AFTER the edge
    m = re.search(r"TICK %d .*?stream=([\d.-]+)" % (S84 + 8),
                  "\n".join(ticks))
    m2 = re.search(r"TICK %d .*?stream=([\d.-]+)" % (S84 + 9),
                   "\n".join(ticks))
    check("C3 the #925 stream clock still anchors at the edge (the "
          "countdown frozen at 62.0 through the key-on tick, first "
          "decrement at the NEXT tick: 60.0)",
          bool(m) and bool(m2) and m.group(1) == "62.0"
          and m2.group(1) == "60.0",
          "%s / %s" % (m.group(1) if m else "?",
                       m2.group(1) if m2 else "?"))
    # the check ladder through the walk (sh1_audio_sfx.h:194-197):
    # PLAYING(1) through the fire's stop walk (the sync :840 write) ->
    # LOAD_PENDING(2) through the load walk (the Cleanup's idx clear +
    # the pending flag) -> the ONE TASK_PENDING(3) tick (StartRead
    # cleared the pending flag, loadTicks==1) -> PLAYING(1) again at
    # the EnableAudio edge (the :968 re-arm) — the mapmsg proceed tick
    # is that TASK_PENDING rung (map_msg.c:131-134)
    ladders = [int(re.search(r"chk=(\d+)", ln).group(1)) for ln in ticks
               if "chk=" in ln]
    ok_ladder = (len(ladders) >= S84 + 8 and
                 all(v == 1 for v in ladders[:S84 - 1]) and
                 all(v == 2 for v in ladders[S84 - 1:S84 + 6]) and
                 ladders[S84 + 6] == 3 and
                 ladders[S84 + 7] == 1)
    check("C4 the W166 check ladder stands (PLAYING through the fire's "
          "stop walk -> LOAD_PENDING through the load walk -> the ONE "
          "TASK_PENDING rung (the mapmsg proceed tick) -> PLAYING at "
          "the EnableAudio edge)",
          ok_ladder, "ladder %s" % (ladders[:S84 + 9],))

    m = re.search(r"ARM voice=(-?\d+) vol=(\d+)", lines.get("ARM", ""))
    check("C5 the stop ARMS on the KEYED live voice (the W153-A law on "
          "the engine's own post-EnableAudio sequencing)",
          bool(m) and m.group(1) != "-1" and m.group(2) == "83",
          lines.get("ARM", "missing"))
    muts = lines.get("MUT t=", [])
    mm = re.search(r"MUT t=25 .*?stream=([\d.-]+) stopping=(\d)",
                   "\n".join(muts))
    check("C6 the stop machine completes on the keyed voice (the duck "
          "restore + the stream end + the disarm — the W153-A law "
          "intact)",
          bool(mm) and mm.group(1) == "-1.0" and mm.group(2) == "0",
          muts[-1] if muts else "missing")

    m = re.search(r"REKEY vi=(-?\d+) gain=([\d.]+) vol=(\d+) playing=(\d+)"
                  r" stop=(\d+) load=(\d+)", lines.get("REKEY", ""))
    check("C7 the re-key's Initialize reset at the fire (full 83/128 "
          "gain, playing 0 — staged again; the post-Mute standing 0 -> "
          "S=%d)" % S0,
          bool(m) and m.group(2) == "0.648438" and m.group(4) == "0"
          and m.group(5) == str(S0) and m.group(6) == "8",
          lines.get("REKEY", "missing"))
    rt = lines.get("REKEYTICK", [])
    rkey = next((int(re.search(r"REKEYTICK (\d+) playing=1", ln).group(1))
                 for ln in rt if "playing=1" in ln), None)
    check("C8 the re-keyed line keys at ITS OWN edge (call #%d = S(%d) + "
          "8)" % (S0 + 8, S0),
          rkey == S0 + 8, "key-on at call #%s" % rkey)

    m = re.search(r"SUPERSEDE oldPlaying=(\d+) newVi=(-?\d+)"
                  r" newGain=([\d.]+) newPlaying=(\d+) stop=(\d+)"
                  r" load=(\d+)", lines.get("SUPERSEDE", ""))
    check("C9 W222: the supersede ARMS the fade on the old line "
          "(oldPlaying=1 at the fire — the engine's own stop task AT "
          "the fire, sd_call.c:838+1094-1103: the old tail persists, "
          "fading) and the new line is STAGED (newPlaying 0, the "
          "timeline re-armed)",
          bool(m) and m.group(1) == "1" and m.group(4) == "0"
          and m.group(3) == "0.648438",
          lines.get("SUPERSEDE", "missing"))
    st = lines.get("SUPTICK", [])
    skey = next((int(re.search(r"SUPTICK (\d+) .*?newPlaying=1", ln).group(1))
                 for ln in st if "newPlaying=1" in ln), None)
    # W222: the old line FADES through the walk (oldPlaying=1 for the
    # FadeOut ticks) and ENDS at the Mute (tick 5 of the S(83)=7 walk);
    # it must never come back after the Mute, and it must NOT be playing
    # when the new line keys on (the exclusivity law at the key-on edge)
    old_last = None
    late_old = False
    gains = []
    for ln in st:
        mm = re.search(r"SUPTICK (\d+) oldGain=([\d.]+) oldPlaying=(\d+)",
                       ln)
        if not mm:
            continue
        t, gv, op = int(mm.group(1)), mm.group(2), mm.group(3)
        if t <= 5:
            gains.append(gv)
        if op == "1":
            old_last = t
        if t >= 5 and op == "1":
            late_old = True
    # the supersede fire's standing: the PLAYING line's Initialize value
    # (83 — the machine never walked) -> S = stop_walk_ticks(83) = 7
    S83 = stop_walk_ticks(83)
    check("C10 the superseding line keys at its edge (call #%d = S(%d "
          "from the playing line's 83 standing) + 8); W222: the old line "
          "FADES -24/tick and ends at the Mute (last playing tick %d; the "
          "Mute at tick 5 = S-2), never coming back"
          % (S83 + 8, S83, S83 - 3),
          skey == S83 + 8 and old_last == S83 - 3 and not late_old,
          "new key-on at #%s, old last-played tick %s" % (skey, old_last))
    check("C10b W222: the old line's fade chain 83 -> 59 -> 35 -> 11 -> "
          "the Mute's 0 (-24/tick at the fire's supersede, sd_call.c:"
          "1094-1103 — the old tail persists into the new line's load "
          "window)",
          gains == ["0.648438", "0.460938", "0.273438", "0.085938",
                    "0.000000"],
          "gains %s" % (gains,))

    m = re.search(r"CANCEL everPlayed=(\d+) load=(\d+) stream=([\d.-]+)",
                  lines.get("CANCEL", ""))
    check("C11 the stop compaction CANCELS the staged key-on (the "
          "engine's TaskPoolAdd(2) removes the play task — the line "
          "NEVER becomes audible)",
          bool(m) and m.group(1) == "0" and m.group(2) == "0",
          lines.get("CANCEL", "missing"))


# ---------------------------------------------------------------- D ------
def live_walk():
    print("== D. THE LIVE WALK (NURSE2 on ER04FD — the #925 corpus) ==")
    if not os.path.isfile(BIN):
        print("[SKIP] D: no fog_poc binary at %s — run make" % BIN)
        return
    corp = None
    for root in (CORPUS, os.path.join(CORPUS, "glbs_all")):
        glb = os.path.join(root, "glbs_all", "ER04FD.glb") \
            if root == CORPUS else os.path.join(root, "ER04FD.glb")
        for blisa in (os.path.join(CORPUS, "glbs_chara", "BLISA.glb"),
                      os.path.join(CORPUS, "glbs_all", "glbs_chara",
                                   "BLISA.glb")):
            if os.path.isfile(glb) and os.path.isfile(blisa):
                corp = (os.path.dirname(os.path.dirname(blisa)), glb)
                break
        if corp:
            break
    if corp is None:
        print("[SKIP] D: no ER04FD.glb + BLISA.glb corpus under %s — the "
              "live walk is not run" % CORPUS)
        return
    cwd, glb = corp
    cmd = [BIN, "--glb", glb, "--cutscene", "NURSE2", "--no-hud"]
    camdat = os.path.join(REPO, "input", "camdat.json")
    if os.path.isfile(camdat):
        cmd += ["--camdat", camdat]
    with tempfile.TemporaryDirectory(prefix="w207xa_") as tmp:
        cmd += ["--audio-dump", os.path.join(tmp, "w.wav"),
                "--audio-seconds", "25"]
        # W207 coordinator fix: the ORIGINAL form concatenated stdout and
        # stderr AFTER the fact (capture_output + `stdout + stderr`) — the
        # steptrace lines (stderr) ALL landed after the audio lines
        # (stdout), so "steptrace ticks between the fire and the key-on"
        # was ALWAYS 0 (a measurement artifact, not a defect: the child's
        # stdout is block-buffered under capture, stderr unbuffered). The
        # corrected form: both streams UNBUFFERED (stdbuf -o0 -e0) merged
        # into ONE pipe (stderr=STDOUT) — the lines interleave in true
        # wall order, and the tick count is real.
        p = subprocess.run(["stdbuf", "-o0", "-e0"] + cmd, cwd=cwd,
                           stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True,
                           timeout=280,
                           env=dict(os.environ, FOGPOC_STEPTRACE="1",
                                    FOGPOC_VERBOSE="1"))
    log = (p.stdout or "")
    # the fire line -> the key-on line: the steptrace ticks between them
    fire_i = keyon_i = None
    step_positions = []
    for i, ln in enumerate(log.splitlines()):
        if ln.startswith("[steptrace] step="):
            step_positions.append(i)
        elif "dialogue XA fires: sfxId 4662" in ln:
            fire_i = i
        elif "dialogue XA key-on at EnableAudio" in ln and fire_i is not \
                None and keyon_i is None:
            keyon_i = i
    if fire_i is None or keyon_i is None:
        check("D1 the NURSE2 walk fires 4662 and keys it on (the trace "
              "pair)", False,
              "fire %s / key-on %s" % (fire_i, keyon_i))
        return
    between = sum(1 for i in step_positions if fire_i < i < keyon_i)
    # THE LADDER EDGE (the coordinator's corrected law, W207 salvage):
    # the key-on rides the SAME g_xaLoadTicks ladder the W166/#925/#1020
    # laws anchor to — S stop-walk states + 8 load-walk states, ONE PER
    # sh1_audio_dialogue_xa_clock CALL (= one per walk tick; one
    # steptrace line per call on the dump path). S = the standing stop
    # walk at the fire: the #1020 boot ladder leaves the standing
    # g_xaVol = 84 (SD_Init's serial 84, sd_call.c:374) — NURSE2 has NO
    # prior line (4662 is its first), so S = stop_walk_ticks(84) = 7 and
    # the ladder = 15 clock calls total. The boundary prints (the fire
    # after its tick's steptrace; the key-on at its tick's clock top,
    # BEFORE its own steptrace but AFTER the previous tick's) leave a
    # +-1 ambiguity in the line count (measured 15 on this sandbox) —
    # the DISCRIMINATOR is the ladder form itself: the OLD W122 defect
    # keyed AT the fire (between == 0); the engine law NEVER does (the
    # engine's Sd_TaskPoolExecute runs one state per MainLoop vblank,
    # game_main.c:214 — the key-on is never fire-synchronous).
    S = stop_walk_ticks(84)
    check("D1 the 4662 audible key-on lands at the twin's EnableAudio "
          "ladder edge: fire + ~%d walk ticks (S(84)=%d + 8 clock "
          "calls) — NOT at the fire (the W122 defect form was 0)"
          % (S + 8, S),
          S + 7 <= between <= S + 9,
          "measured %d walk ticks between the fire and the key-on "
          "(expected %d-%d; 0 = the old fire-synchronous defect)"
          % (between, S + 7, S + 9))
    check("D2 the fire trace still reports the staged form (the "
          "fire+0 key-on is gone from the fire line)",
          "key-on staged at EnableAudio" in log)


def main():
    source_laws()
    behavioral()
    live_walk()
    print()
    print("w207_xaanchor_test: %s" % ("ALL PASS" if not fails
                                      else "%d FAIL" % len(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
