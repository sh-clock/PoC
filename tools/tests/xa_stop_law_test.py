#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""xa_stop_law_test.py — W153-A: THE XA STOP STATE MACHINE GATE.

THE LAW (silent-hill-decomp, read LIVE below — never hardcoded):
  Sd_XaAudioStopTaskAdd      sd_call.c:1081-1085  SD_Call(19) arms pool task 2
  Sd_XaAudioStop             sd_call.c:1088-1142  the FOUR-STATE per-tick walk:
    XaStopState_FadeOut   :1094-1103  Sd_XaVolumeSet(volumeXa, volumeXa);
                                          volumeXa -= 24; volumeXaToSet =
                                          volumeXa; if (volumeXa < 2) -> Mute
    XaStopState_Mute      :1105-1113  volumeXa = volumeXaToSet = Q7(0);
                                          Sd_XaVolumeSet(0,0);
                                          SdSetSerialAttr(0,0,0) -> PauseDisc
    XaStopState_PauseDisc :1115-1123  the CdlPause attempt — success advances
                                          to Cleanup (the CD latency law)
    XaStopState_Cleanup   :1125-1137  isXaStopping = false; xaAudioIdx = 0;
                                          xaStopState = FadeOut;
                                          if (bgmFadeSpeed == 0) volumeBgm = 40;
                                          Sd_TaskPoolUpdate(); cdErrorCount = 0
  The cadence                sd_call.c:1686-1714  ONE state per
                             Sd_TaskPoolExecute — one per MainLoop iteration
                             (the 30 Hz game tick).
  The play's Initialize      sd_call.c:900-901  EVERY play writes volumeXa =
                             volumeXaToSet (the line's value — the re-key
                             never inherits a faded volume).

THE PORT (src/sh1_audio.c, W153-A): sh1_audio_dialogue_xa_stop() ARMS the
machine (the task add) and sh1_audio_dialogue_xa_clock() walks ONE STATE
PER GAME TICK, fading the live dialogue voice's serial gain -24/tick (the
serial domain: the bind's volSerial — the engine's raw-domain steps
project through Q7_MULT(x,127) to the SAME chain within 1 LSB); the Mute
ends the voice; the Cleanup restores the BGM master through
sh1_bgm_xa_duck(0) (the W149 #706 law — the bgmFadeSpeed guard is inside
it) and ends the stream (xaAudioIdx = 0 — the generation guard keeps a
newer fire's clock alive). The fire's own pre-stop (xa_stop_supersede)
IS the engine's own stop task (the TaskPoolAdd(2) at the fire,
sd_call.c:838 — W222): it ARMS the same machine on the old playing line,
so the old line FADES -24/tick through the fire's S-tick stop walk and
its tail persists into the new line's load window (the engine's law);
the machine-external sweep (dlg_playing_end(g_xaStopVoice)) and the
staged-key-on clear keep the exclusivity law (the DAC-saturation family
stays dead: the Mute ends the old line S-2 ticks before the new key-on).

GATES:
  A. THE ENGINE MACHINE, transcribed live from the decomp (the -24 step,
     the < 2 -> Mute threshold, the Mute zeroing + the serial-attr cut,
     the Cleanup's restore gated on bgmFadeSpeed, the task-add arm).
  B. THE PORT'S SHIPPED FORM — the same constants and the same state
     order in src/sh1_audio.c (the enum, the FadeOut apply + step, the
     Mute, the PauseDisc collapse, the Cleanup restore route).
  C. THE DIFFERENTIAL — the engine's raw-domain machine (84 -> 60 ->
     36 -> 12, projected through Q7_MULT(x, 127)) vs the port's serial-
     domain machine (83 -> 59 -> 35 -> 11): the SAME audible chain, the
     same tick count, the same end.
  D. THE BEHAVIORAL E2E — a C harness (the b4_voice_corpus_test pattern:
     the unity includes) registers a synthetic wav44 line, fires it,
     stops it and ticks the 30 Hz clock: the gain chain, the voice's
     end at the Mute, the duck 24 -> 40 restore at the Cleanup tick,
     the stream's end, the fire's supersede (the old line ends before
     the new key-on) and the re-key's Initialize reset.

CONTROL: run on pristine main (git -C REPO checkout main first, or point
  XA_STOP_LAW_REPO at a pristine checkout) -> A/B/C/D FAIL (the old
  immediate-stop form has no machine; the C harness does not even
  compile — the machine's statics do not exist on main).

Usage: python3 tools/tests/xa_stop_law_test.py
  The decomp root: $SH1_DECOMP or /home/z/my-project/repos/silent-hill-decomp.
Exit 0 PASS / 1 FAIL.
"""
import base64
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("XA_STOP_LAW_REPO",
                     os.path.abspath(os.path.join(HERE, "..", "..")))
DECOMP = os.environ.get("SH1_DECOMP",
                        "/home/z/my-project/repos/silent-hill-decomp")

GATES = []


def gate(name, ok, detail=""):
    GATES.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" +
          (f" — {detail}" if detail else ""))
    return 0 if ok else 1


def text_of(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


# ---------------------------------------------------------------- the law
def engine_stop_block(sd):
    """Sd_XaAudioStop's body (sd_call.c:1088-1142), live-sliced."""
    m = re.search(r"static void Sd_XaAudioStop\(void\).*?\n\{(.*?)\n\}",
                  sd, re.S)
    return m.group(1) if m else ""


def engine_task_add(sd):
    m = re.search(r"static void Sd_XaAudioStopTaskAdd\(void\).*?\n\{(.*?)\n\}",
                  sd, re.S)
    return m.group(1) if m else ""


def main():
    sd_path = os.path.join(DECOMP, "src/bodyprog/sound/sd_call.c")
    if not os.path.isfile(sd_path):
        print(f"SKIP: no decomp at {DECOMP} (set $SH1_DECOMP)")
        return 0
    sd = text_of(sd_path)
    aud = text_of(os.path.join(REPO, "src/sh1_audio.c"))
    bgm = text_of(os.path.join(REPO, "src/sh1_bgm.c"))

    print("=" * 72)
    print("W153-A XA STOP LAW TEST (the four-state machine, live)")
    print("=" * 72)
    fails = 0

    # ---- A. THE ENGINE MACHINE (transcribed live) --------------------
    print("== A. THE ENGINE MACHINE (sd_call.c, live) ==")
    body = engine_stop_block(sd)
    fails += gate("A1 Sd_XaAudioStop exists (sd_call.c:1088-1142)",
                  bool(body))
    if not body:
        print(f"{'ALL-FAIL'} — the decomp's Sd_XaAudioStop not found")
        return 1
    m = re.search(r"gSDVolConfig\.volumeXa\s*-=\s*(\d+);", body)
    fails += gate("A2 the FadeOut step is -24 per tick (sd_call.c:1096)",
                  bool(m) and m.group(1) == "24",
                  f"-{m.group(1)}" if m else "no step")
    step = int(m.group(1)) if m else 0
    m = re.search(r"if\s*\(gSDVolConfig\.volumeXa\s*<\s*(\d+)\)",
                  body)
    fails += gate("A3 the < 2 threshold -> XaStopState_Mute (:1099-1102)",
                  bool(m) and m.group(1) == "2",
                  f"< {m.group(1)}" if m else "no threshold")
    thr = int(m.group(1)) if m else -1
    m = re.search(r"XaStopState_Mute:(.*?)XaStopState_PauseDisc", body, re.S)
    mute = m.group(1) if m else ""
    fails += gate("A4 the Mute zeroes BOTH volumes (:1106-1107)",
                  "volumeXa      = Q7(0.0f)" in mute
                  and "volumeXaToSet = Q7(0.0f)" in mute)
    fails += gate("A5 the Mute's serial cut (Sd_XaVolumeSet(0,0) + "
                  "SdSetSerialAttr(0,0,0), :1109-1110)",
                  "Sd_XaVolumeSet(Q7(0.0f), Q7(0.0f))" in mute
                  and "SdSetSerialAttr(0, 0, 0)" in mute)
    m = re.search(r"XaStopState_Cleanup:(.*?)Sd_TaskPoolUpdate", body, re.S)
    clean = m.group(1) if m else ""
    fails += gate("A6 the Cleanup: isXaStopping=false, xaAudioIdx=0, "
                  "xaStopState=FadeOut (:1126-1128)",
                  "isXaStopping           = false" in clean
                  and "xaAudioIdx             = 0" in clean
                  and "xaStopState = XaStopState_FadeOut" in clean)
    m = re.search(r"if\s*\(g_Sd_AudioWork\.bgmFadeSpeed == 0\)\s*\{"
                  r"\s*gSDVolConfig\.volumeBgm = (\d+);", clean)
    fails += gate("A7 the Cleanup's restore is volumeBgm = 40 gated on "
                  "bgmFadeSpeed == 0 (:1130-1133)",
                  bool(m) and m.group(1) == "40",
                  f"{m.group(1)}" if m else "no restore")
    restore = int(m.group(1)) if m else 0
    tadd = engine_task_add(sd)
    fails += gate("A8 the task add arms the pool task 2 (:1081-1085)",
                  "Sd_TaskPoolAdd(2)" in tadd
                  and "isXaNotPlaying = true" in tadd)
    # the cadence: one state per Sd_TaskPoolExecute (case 2, :1700-1702)
    fails += gate("A9 the cadence: ONE state per task execute "
                  "(case 2 -> Sd_XaAudioStop, :1700-1702)",
                  "case 2:\n            Sd_XaAudioStop();" in sd or
                  "case 2:" in sd and "Sd_XaAudioStop();" in sd)
    # the play's Initialize write (sd_call.c:900)
    m = re.search(r"gSDVolConfig\.volumeXa\s*=\s*gSDVolConfig\.volumeXaToSet;",
                  sd)
    fails += gate("A10 the play's Initialize writes volumeXa = volumeXaToSet "
                  "(EVERY play, :900)",
                  bool(m))

    # ---- B. THE PORT'S SHIPPED FORM -----------------------------------
    print("== B. THE PORT'S SHIPPED FORM (src/sh1_audio.c) ==")
    m = re.search(r"enum \{\s*XaStopState_FadeOut = 0,(.*?)\};", aud, re.S)
    order = re.findall(r"XaStopState_(\w+) = (\d)", m.group(0)) if m else []
    fails += gate("B1 the four states in the engine's order (e_XaStopState, "
                  "sd_call.h:144-151)",
                  order == [("FadeOut", "0"), ("Mute", "1"),
                            ("PauseDisc", "2"), ("Cleanup", "3")],
                  f"{order}")
    m = re.search(r"void sh1_audio_dialogue_xa_clock\(double dt\)\s*"
                  r"\{(.*?)\n\}", aud, re.S)
    walk = m.group(1) if m else ""
    fails += gate("B2 the walk lives in the clock (the 30 Hz game tick)",
                  bool(walk) and "XaStopState_FadeOut" in walk
                  and "XaStopState_Cleanup" in walk)
    m = re.search(r"case XaStopState_FadeOut:(.*?)break;", walk, re.S)
    fo = m.group(1) if m else ""
    fails += gate("B3 the FadeOut applies the volume THEN steps -24 "
                  "(Sd_XaVolumeSet(volumeXa, volumeXa) first, :1095-1097) "
                  "— W222: the fade rides the machine's own snapshot "
                  "(g_xaStopVol; the shared g_xaVol is the newest fire's "
                  "Initialize pair — the engine's write lands mid-load-"
                  "walk, AFTER the stop walk, sd_call.c:900-901)",
                  bool(fo) and "g_xaStopVol / 128.0f" in fo
                  and f"g_xaStopVol -= {step};" in fo
                  and "g_xaVolToSet = g_xaStopVol;" in fo
                  and "g_xaVol = g_xaStopVol;" in fo)
    m = re.search(r"case XaStopState_Mute:(.*?)break;", walk, re.S)
    mu = m.group(1) if m else ""
    fails += gate("B4 the Mute zeroes both + ends the voice (the serial-attr "
                  "cut's audible law)",
                  bool(mu) and "g_xaVol = 0;" in mu and "g_xaVolToSet = 0;"
                  in mu and "v->gain = 0.0f;" in mu and "v->playing = 0;" in mu)
    m = re.search(r"case XaStopState_FadeOut:.*?if \(g_xaStopVol < (\d+)\)",
                  walk, re.S)
    fails += gate("B5 the same < threshold -> Mute (:1099-1102 — W222: on "
                  "the walk's own fade volume)",
                  bool(m) and m.group(1) == str(thr))
    m = re.search(r"case XaStopState_PauseDisc:(.*?)break;", walk, re.S)
    pd = m.group(1) if m else ""
    fails += gate("B6 the PauseDisc is the documented synchronous collapse "
                  "(the CdlPause success, :1115-1123)",
                  bool(pd) and "XaStopState_Cleanup;" in pd
                  and "collapse" in pd)
    m = re.search(r"static void xa_stop_machine_complete\(void\)\s*"
                  r"\{(.*?)\n\}", aud, re.S)
    comp = m.group(1) if m else ""
    fails += gate("B7 the Cleanup restores the BGM master through "
                  "sh1_bgm_xa_duck(0) (the W149 #706 route — the guard "
                  "inside it checks bgmFadeSpeed)",
                  bool(comp) and "sh1_bgm_xa_duck(0);" in comp
                  and "g_xaStopState = XaStopState_FadeOut;" in comp
                  and "g_dlgStreamLeft = -1.0;" in comp)
    fails += gate("B8 the duck's own guard checks the fade speed "
                  "(sh1_bgm_xa_duck, sd_call.c:1130's guard)",
                  "g_bgmSdFadeSpeed != 0) return;" in bgm)
    m = re.search(r"void sh1_audio_dialogue_xa_stop\(void\)\s*\{(.*?)\n\}",
                   aud, re.S)
    stop = m.group(1) if m else ""
    fails += gate("B9 the stop call ARMS the machine (the task-add twin) — "
                  "a re-issue while walking continues (the pool's duplicate "
                  "compaction)",
                  bool(stop) and "g_xaStopping = 1;" in stop
                  and "if (!g_xaStopping)" in stop
                  and "dlg_playing_end(g_xaStopVoice);" in stop)
    m = re.search(r"static void xa_stop_supersede\(void\)\s*\{(.*?)\n\}",
                   aud, re.S)
    sup = m.group(1) if m else ""
    fails += gate("B10 W222: the fire's pre-stop ARMS the stop machine on "
                  "the old line (the engine's own TaskPoolAdd(2) at the "
                  "fire, sd_call.c:838 — the fade, not the cut: the old "
                  "line's tail persists, fading, through the S+8-tick "
                  "window; the sweep + the stage-clear keep the "
                  "exclusivity law)",
                  bool(sup) and "xa_stop_machine_complete();" in sup
                  and "g_xaStopVol = g_xaVol;" in sup
                  and "dlg_playing_end(g_xaStopVoice);" in sup
                  and "g_xaKeyonVoice = -1;" in sup)
    m = re.search(r"int sh1_audio_dialogue_xa_fire\(int sfxId\)\s*\{"
                  r"(.*?)\n\}\n", aud, re.S)
    firebody = m.group(1) if m else ""
    fails += gate("B11 the fire's Initialize reset (volumeXa = the line's "
                  "value on EVERY play, :900)",
                  bool(firebody) and "g_xaVol = serialVol;" in firebody
                  and "g_xaVolToSet = serialVol;" in firebody
                  and "v->gain = (float)serialVol / 128.0f;" in firebody)
    m = re.search(r"xa_stop_supersede\(\);", aud)
    fails += gate("B12 the fire calls the supersede (not the machine)",
                  bool(m))

    # ---- C. THE DIFFERENTIAL ------------------------------------------
    print("== C. THE DIFFERENTIAL (the raw-domain engine vs the serial "
          "port) ==")

    def q7_mult(a, b):
        return (a * b) >> 7

    def engine_machine(start_raw=84, vol_epsilon=0):
        """The engine's own walk: the raw volumeXa domain, the serial
        projection Sd_XaVolumeSet -> Q7_MULT(vol, globalVolumeXa=127)."""
        vol = start_raw
        chain = []
        while True:
            chain.append(q7_mult(max(vol, 0), 127))   # the applied serial
            vol -= 24
            if vol < 2:
                chain.append(0)                         # the Mute's 0
                return chain

    def port_machine(start_serial=83):
        """The port's shipped walk: the serial domain, -24 per tick."""
        vol = start_serial
        chain = []
        while True:
            chain.append(max(vol, 0))
            vol -= 24
            if vol < 2:
                chain.append(0)
                return chain

    def prefix_ok(e, p):
        """The port's chain == the engine's chain, or the engine's minus
        ONE trailing sub-2 SERIAL tick: the raw-domain threshold (the
        engine mutes at raw < 2) can buy the engine exactly one extra
        FadeOut tick whose APPLIED serial value is itself < 2 (e.g. the
        50-line: the engine applies 1/128; the port's serial 1 crosses
        the port's own < 2 one tick earlier) — a bounded, inaudible
        (< 2/128 amplitude) tail divergence."""
        if e == p:
            return True, "exact"
        if len(e) == len(p) + 1 and e[:-2] == p[:-1] and e[-2] < 2:
            return True, "one sub-2 tail tick"
        return False, ""

    for start_raw, start_serial in ((84, 83), (50, 49), (40, 39), (83, 82)):
        e = engine_machine(start_raw)
        p = port_machine(start_serial)
        ok, kind = prefix_ok(e, p)
        fails += gate(f"C the {start_raw}-line: the raw-domain engine chain "
                      f"{e} == the port's serial chain {p} within the "
                      f"sub-2 tail rule (the Q7_MULT equivalence)",
                      ok, f"{kind}: engine {e} vs port {p}")

    # ---- D. THE BEHAVIORAL E2E (the C harness) -----------------------
    print("== D. THE BEHAVIORAL E2E (the unity-include C harness) ==")
    fails += behavioral(aud)

    print("=" * 72)
    n = len(GATES)
    bad = sum(1 for _, ok, _ in GATES if not ok)
    print(f"{'ALL PASS' if bad == 0 else f'{bad} FAIL'} — {n - bad}/{n} gates")
    return 0 if bad == 0 else 1


# ---------------------------------------------------------------- part D
def make_wav44(frames=22050, rate=44100):
    """A 44100 wav44 payload (0.5 s square wave) — the CD-ROM
    output-stage stream form."""
    data = bytearray()
    for i in range(frames):
        s = 8000 if (i // 220) % 2 == 0 else -8000
        data += struct.pack("<hh", s, s)
    hdr = b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVE"
    fmt = b"fmt " + struct.pack("<IHHIIHH", 16, 1, 2, rate, rate * 4, 4, 16)
    dt = b"data" + struct.pack("<I", len(data))
    return base64.b64encode(bytes(hdr + fmt + dt + bytes(data))).decode()


HARNESS = r"""
/* the fog_poc.c include order VERBATIM (src/fog_poc.c:17-24): the
 * platform TU's _POSIX_C_SOURCE (:99) must precede every glibc header
 * (sh1_perf.c's clock_gettime) — no host includes before it (stdio/
 * stdlib/string arrive through the module TUs themselves)          */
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
/* sh1_log_verbose lives in sh1_main.c (the unity build's later TU) — the
 * harness stubs it (the W143 verbose tier: 0 = the terse tier) */
int sh1_log_verbose(void) { return 0; }
int main(int argc, char **argv) {
    /* the payload: the wav44 b64 from argv[1] (a file path) */
    static char b64[1 << 22];
    FILE *f = fopen(argv[1], "r");
    if (!f) { printf("REG fail\n"); return 1; }
    if (!fgets(b64, sizeof(b64), f)) { printf("REG fail\n"); return 1; }
    b64[strcspn(b64, "\r\n")] = 0;
    fclose(f);
    /* the default-branch line: sfxId 4150 -> xaIdx 54 -> volXa 84 ->
     * volSerial (84*127)>>7 = 83 (xa_line_serial_vol) */
    if (!sh1_audio_xa_register(4150, b64)) { printf("REG fail\n"); return 1; }
    int vi = sh1_audio_dialogue_xa_fire(4150);
    printf("FIRE vi=%d gain=%.6f vol=%d duck=%d stream=%.1f\n",
           vi, (double)g_voices[vi].gain, g_xaVol,
           sh1_bgm_vol_target(), g_dlgStreamLeft);
    /* W207-XAANCHOR: the key-on is STAGED at the fire and lands at the
     * EnableAudio edge — the implicit-stop walk (S ticks from the
     * standing 84) + the 8-state load walk, ONE STATE PER GAME TICK
     * (the engine's Sd_TaskPoolExecute, game_main.c:214). The in-flight
     * fade test (D3-D6) needs the line LIVE first: advance the ladder
     * (S(84)=7 + 8 = 15 calls) BEFORE the stop call — the engine-faithful
     * order (a stop BEFORE the edge is the CANCEL case, gated separately
     * in w207_xaanchor_test B10/C11 — the play task is removed, the line
     * never sounds). */
    for (int t = 0; t < 15; t++)
        sh1_audio_dialogue_xa_clock(1.0 / 30.0);
    printf("KEYED vi=%d playing=%d vol=%d\n",
           vi, g_voices[vi].playing, g_xaVol);
    /* the standalone stop: the machine arms ON THE LIVE VOICE */
    sh1_audio_dialogue_xa_stop();
    printf("ARM stopping=%d state=%d voice=%d vol=%d\n",
           g_xaStopping, g_xaStopState, g_xaStopVoice, g_xaVol);
    /* ONE STATE PER 30 Hz GAME TICK — 12 ticks walk the whole machine */
    for (int t = 1; t <= 12; t++) {
        sh1_audio_dialogue_xa_clock(1.0 / 30.0);
        printf("TICK %d state=%d vol=%d gain=%.6f playing=%d duck=%d"
               " stream=%.1f stopping=%d\n",
               t, g_xaStopState, g_xaVol,
               (g_xaStopVoice >= 0 && g_xaStopVoice < g_voiceCount)
                   ? (double)g_voices[g_xaStopVoice].gain : -1.0,
               (g_xaStopVoice >= 0 && g_xaStopVoice < g_voiceCount)
                   ? g_voices[g_xaStopVoice].playing : -1,
               sh1_bgm_vol_target(), g_dlgStreamLeft, g_xaStopping);
    }
    /* the re-key's Initialize reset: the same line fires again at FULL
     * volume (the faded/stale gain never bleeds in) */
    int vi2 = sh1_audio_dialogue_xa_fire(4150);
    printf("REKEY vi=%d gain=%.6f vol=%d playing=%d\n",
           vi2, (double)g_voices[vi2].gain, g_xaVol, g_voices[vi2].playing);
    /* W222 A/B: run the re-keyed line LIVE (the post-Mute standing 0 ->
     * S=4, the key-on at call 4+8=12) so the SUPERSEDE that follows is
     * the REAL chained-page form — the old line PLAYING at the fire   */
    for (int t = 1; t <= 13; t++)
        sh1_audio_dialogue_xa_clock(1.0 / 30.0);
    printf("LIVE oldPlaying=%d\n", g_voices[vi2].playing);
    /* the fire's supersede: a DIFFERENT line fires — W222: the old line
     * FADES (the engine's own stop task AT the fire, sd_call.c:838 +
     * :1094-1103), it does NOT end at the fire tick                */
    if (!sh1_audio_xa_register(4151, b64)) { printf("REG2 fail\n"); return 1; }
    int vi3 = sh1_audio_dialogue_xa_fire(4151);
    printf("SUPERSEDE oldPlaying=%d newVi=%d newGain=%.6f newPlaying=%d"
           " stop=%d load=%d duck=%d\n",
           g_voices[vi2].playing, vi3,
           (double)g_voices[vi3].gain, g_voices[vi3].playing,
           g_xaStopTicks, g_xaLoadTicks, sh1_bgm_vol_target());
    /* the walk: the old line's -24/tick fade chain, its END at the Mute,
     * the new line's key-on at ITS OWN EnableAudio edge               */
    for (int t = 1; t <= 16; t++) {
        sh1_audio_dialogue_xa_clock(1.0 / 30.0);
        printf("SUPTICK %d oldGain=%.6f oldPlaying=%d newPlaying=%d vol=%d"
               " duck=%d stream=%.1f\n",
               t, (double)g_voices[vi2].gain, g_voices[vi2].playing,
               g_voices[vi3].playing, g_xaVol, sh1_bgm_vol_target(),
               g_dlgStreamLeft);
    }
    return 0;
}
""".replace("%REPO%", REPO)


def behavioral(aud):
    """The D gates: build + run the harness, assert the machine's walk."""
    # the machine must exist in source first (the control's early exit)
    # W222: the fade steps the machine's own fade volume g_xaStopVol
    if ("g_xaStopVol -= 24;" not in aud or "XaStopState_Mute" not in aud):
        return gate("D0 the machine exists in the shipped source "
                    "(the control's old immediate-stop form fails here)",
                    False, "no machine: the pristine immediate-stop form")
    tmp = tempfile.mkdtemp(prefix="w153_xa_")
    hpath = os.path.join(tmp, "harness.c")
    with open(hpath, "w") as f:
        f.write(HARNESS)
    b64f = os.path.join(tmp, "payload.b64")
    with open(b64f, "w") as f:
        f.write(make_wav44() + "\n")
    cc = subprocess.run(["cc", "-O1", "-std=c99", "-I",
                         os.path.join(REPO, "src"), "-o",
                         os.path.join(tmp, "xa_stop_harness"), hpath, "-lm"],
                        capture_output=True, text=True)
    if cc.returncode:
        return gate("D1 the harness builds (the unity includes)",
                    False, cc.stderr[-200:])
    rr = subprocess.run([os.path.join(tmp, "xa_stop_harness"), b64f],
                        capture_output=True, text=True, timeout=120)
    out = rr.stdout
    lines = dict()
    for ln in out.splitlines():
        if ln.startswith("FIRE "):
            lines["fire"] = ln
        elif ln.startswith("KEYED "):
            lines["keyed"] = ln
        elif ln.startswith("ARM "):
            lines["arm"] = ln
        elif ln.startswith("TICK "):
            lines.setdefault("ticks", []).append(ln)
        elif ln.startswith("REKEY "):
            lines["rekey"] = ln
        elif ln.startswith("LIVE "):
            lines["live"] = ln
        elif ln.startswith("SUPERSEDE "):
            lines["supersede"] = ln
        elif ln.startswith("SUPTICK "):
            lines.setdefault("suptick", []).append(ln)
    fails = 0
    fails += gate("D1 the harness builds + runs", rr.returncode == 0
                  and "fire" in lines, out.splitlines()[:1] if out else "no")

    m = re.search(r"FIRE vi=(-?\d+) gain=([\d.]+) vol=(\d+) duck=(\d+)"
                  r" stream=([\d.-]+)", lines.get("fire", ""))
    fails += gate("D2 the fire: gain 83/128, volumeXa 83, the duck 24, "
                  "the stream len+32 (0.5 s -> 30+32)",
                  bool(m) and m.group(2) == "0.648438"
                  and m.group(3) == "83" and m.group(4) == "24"
                  and m.group(5) == "62.0",
                  lines.get("fire", "missing"))
    mk = re.search(r"KEYED vi=(-?\d+) playing=(\d) vol=(\d+)",
                   lines.get("keyed", ""))
    fails += gate("D2b the staged key-on lands at the EnableAudio edge "
                  "(15 ladder calls: S(84)=7 + 8 — the line is LIVE)",
                  bool(mk) and mk.group(2) == "1" and mk.group(3) == "83",
                  lines.get("keyed", "missing"))
    m = re.search(r"ARM stopping=(\d) state=(\d) voice=(-?\d+) vol=(\d+)",
                  lines.get("arm", ""))
    fails += gate("D3 the stop call ARMS the machine on the live voice "
                  "(isXaStopping, FadeOut, the fired line)",
                  bool(m) and m.group(1) == "1" and m.group(2) == "0"
                  and m.group(3) != "-1" and m.group(4) == "83",
                  lines.get("arm", "missing"))

    # the walk: 4 FadeOut ticks (83, 59, 35, 11 applied), the Mute (0 +
    # playing 0), the PauseDisc collapse, the Cleanup at tick 7
    ticks = lines.get("ticks", [])
    want = [
        ("1", "0", "59", "0.648438"),    # apply 83 (unchanged), step -> 59
        ("2", "0", "35", "0.460938"),    # apply 59
        ("3", "0", "11", "0.273438"),    # apply 35
        ("4", "1", "-13", "0.085938"),   # apply 11; < 2 -> the Mute next
        ("5", "2", "0", "0.000000"),     # the Mute ran: gain 0, playing 0
        ("6", "3", "0", "0.000000"),     # the PauseDisc collapse ran
        ("7", "0", "0", "-1.000000"),    # the Cleanup ran: the voice is
                                         # released (xaAudioIdx = 0) — the
                                         # tracked index is gone, the gain
                                         # print's -1 = no tracked voice
    ]
    okw = len(ticks) >= 7
    for (tk, st, vol, gain), ln in zip(want, ticks[:7]):
        m = re.search(r"TICK (\d+) state=(-?\d+) vol=(-?\d+) gain=([\d.-]+)"
                      r" playing=(-?\d+) duck=(\d+) stream=([\d.-]+)"
                      r" stopping=(\d)", ln)
        if not m or (m.group(1), m.group(2), m.group(3), m.group(4)) != \
                (tk, st, vol, gain):
            okw = False
    m7 = re.search(r"TICK 7 .*?duck=(\d+) stream=([\d.-]+) stopping=(\d)",
                   "\n".join(ticks)) if ticks else None
    ok7 = bool(m7) and m7.group(1) == "40" and m7.group(2) == "-1.0" \
        and m7.group(3) == "0"
    fails += gate("D4 the walk: the -24/tick chain 83 -> 59 -> 35 -> 11 "
                  "-> the Mute's 0 (4 FadeOut ticks, the Mute, the "
                  "PauseDisc collapse, the Cleanup at tick 7)",
                  okw, " / ".join(ticks[:7]))
    fails += gate("D5 the Cleanup restores the duck 24 -> 40, ends the "
                  "stream, disarms (the W149 #706 route)",
                  ok7, ticks[6] if len(ticks) > 6 else "missing")
    m = re.search(r"TICK 5 .*?playing=(\d)", "\n".join(ticks)) if ticks else None
    fails += gate("D6 the Mute ENDS the voice's playback (the serial-attr "
                  "cut's audible law)",
                  bool(m) and m.group(1) == "0")
    m = re.search(r"REKEY vi=(-?\d+) gain=([\d.]+) vol=(\d+) playing=(\d+)",
                  lines.get("rekey", ""))
    # W207-XAANCHOR: the re-key is STAGED (playing = 0 at the fire — the
    # key-on lands at the line's OWN EnableAudio edge, gated in
    # w207_xaanchor_test C7/C8); the Initialize write still restores the
    # FULL gain/volume at the fire instant (sd_call.c:900-901).
    fails += gate("D7 the re-key's Initialize reset: the faded gain "
                  "restores to FULL (83/128, :900) — staged (playing 0 "
                  "at the fire, the EnableAudio law)",
                  bool(m) and m.group(2) == "0.648438" and m.group(3) == "83"
                  and m.group(4) == "0", lines.get("rekey", "missing"))
    m = re.search(r"SUPERSEDE oldPlaying=(\d+) newVi=(-?\d+)"
                  r" newGain=([\d.]+) newPlaying=(\d+) stop=(\d+)"
                  r" load=(\d+) duck=(\d+)",
                  lines.get("supersede", ""))
    # W222: the supersede IS the engine's own stop task (sd_call.c:838 +
    # :1094-1103): the old line (keyed LIVE by the 13-call ladder above)
    # is STILL PLAYING at the fire — it fades through the walk, it does
    # NOT end at the fire tick. S = stop_walk_ticks(83) = 7 (the standing
    # at the fire — the REKEY's Initialize value; the superseded fade
    # never zeroes the shared pair), the load walk 8, the duck 24 (the
    # new line's window — the Cleanup's restore is generation-guarded).
    fails += gate("D8 W222: the fire's supersede ARMS the fade on the old "
                  "line (oldPlaying=1 at the fire — the old tail persists; "
                  "the timeline re-armed stop=7 load=8, the duck 24)",
                  bool(m) and m.group(1) == "1" and m.group(3) == "0.648438"
                  and m.group(4) == "0" and m.group(5) == "7"
                  and m.group(6) == "8" and m.group(7) == "24",
                  lines.get("supersede", "missing"))
    # D8b: the fade chain on the OLD line — 83 -> 59 -> 35 -> 11 applied
    # (the -24/tick law), the Mute's gain 0 + playing 0 at tick 5, the
    # duck STAYS 24 through the walk (the gen-guarded Cleanup — no
    # restore over the new line's window), the new key-on at call 15
    # (S+8), the old line never comes back.
    st = lines.get("suptick", [])
    wantg = ["0.648438", "0.460938", "0.273438", "0.085938"]
    gotg, gotp = [], []
    newkey = None
    late_old = False
    duck24 = True
    for ln in st:
        mm = re.search(r"SUPTICK (\d+) oldGain=([\d.]+) oldPlaying=(\d+)"
                       r" newPlaying=(\d+) vol=(\d+) duck=(\d+)", ln)
        if not mm:
            continue
        t = int(mm.group(1))
        if t <= 5:
            gotg.append(mm.group(2))
            gotp.append(mm.group(3))
        if mm.group(4) == "1" and newkey is None:
            newkey = t
        if t > 5 and mm.group(3) == "1":
            late_old = True
        if mm.group(6) != "24":
            duck24 = False
    fails += gate("D8b W222: the old line FADES -24/tick (83->59->35->11"
                  "->the Mute's 0) and ENDS at the Mute (tick 5) — the "
                  "old tail persists through the walk and never returns; "
                  "the new line keys at ITS OWN edge (call 15 = S(7)+8); "
                  "the duck stays 24 (the gen-guarded Cleanup)",
                  gotg == wantg + ["0.000000"]
                  and gotp == ["1", "1", "1", "1", "0"]
                  and newkey == 15 and not late_old and duck24,
                  " / ".join(st[:6]) if st else "missing")
    return fails


if __name__ == "__main__":
    sys.exit(main())
