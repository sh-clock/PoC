#!/usr/bin/env python3
"""bgm_express_test.py — the W219 CC11 EXPRESSION LAW regression gate.

THE LAW (smf_io.c:310 + :1568-1572 + :1783-1793 + :705): the engine's
channel volume product multiplies express_5 into EVERY key-on:
    l_vol = (mvol_18 * midi_master_vol_538 * express_5 * mvol_3) >> 14
and control_change case 0xB (CC11) latches express_5 per channel + sets
vol_flag, which re-runs volume_calc + smf_vol_set on EVERY sounding
voice of that channel (the live re-volume). The seed is 127 (the
smf_midi init, smf_io.c:705).

THE CORPUS CENSUS (the W219 glbc sweep): Map_RoomBg alone carries 652
CC11 rows, 636 of them AFTER the first noteOn (values 0..122, only 23
at the seed 127) — the expression dynamics are mid-song swells/fades
the unmodeled player played at full volume.

THE GATE (a C harness including the unity pieces, the w183_xatails
pattern — the statics are visible so the assertions read the live
voice bank directly):
  A. the key-on product: a noteOn after a CC11(45) fires at
     gain = evv->gain * cc7_factor * (45/127).
  B. the mid-song re-volume: a noteOn FIRST (seed 127), then a
     CC11(45) re-volumes the HELD voice to 45/127 live (the engine's
     vol_flag walk: stat_16 != 0 — smf_io.c:1783-1793; key_off clears
     stat_16 :1245, a release-tail voice keeps its pre-CC11 volume).
  C. the seed: a fresh parse resets every channel's express to 127.
  D. the channel isolation: the re-volume touches only the CC11's own
     channel (ch1 stays at the 127 seed).
  E. the raw latch: the engine does NOT mask express_5 (case 0xB takes
     c2 raw, smf_io.c:1568-1569) — a value of 200 passes through
     unmasked (factor 200/127).
  F. the re-volume NEVER compounds: two CC11s (45 then 90) land the
     held voice at 90/127 of gainBase, NOT 45/127 * 90/127 (the
     recompute is from the stored gainBase — the engine's own
     volume_calc re-run on the key-on-constant pvol/tvol/vel).
  G. the release tail keeps its pre-CC11 volume (the held-flag law):
     a noteOff'd voice is NOT re-volumed by a later CC11.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# a 16-byte all-zero SPU ADPCM block (shift 0, filter 0, 28 silent
# frames) — the voice ALLOCATES and carries a gain; audibility is not
# under test (the law is the gain arithmetic)
VAG_B64 = "AAAAAAAAAAAAAAAAAAAAAA=="

HARNESS = r"""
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

/* one synthetic song: a noteOn (ch0, vel 127, toneVol 127 -> evv->gain
 * 1/32) + CC11 rows; the events fire through sh1_bgm_tick            */
static const char *AUDIO_FMT =
"{\"bgm\":{\"schema\":\"w99-bgm-1\","
"\"src\":{\"kdt\":\"T.KDT\",\"vab\":\"T.VAB\",\"task\":2,"
"\"division\":24,\"tracks\":1},"
"\"events\":["
"{\"type\":\"controlChange\",\"time\":0.05,\"tick\":10,"
"\"channel\":%d,\"ctrl\":11,\"value\":%d},"
"{\"type\":\"noteOn\",\"time\":%s,\"tick\":30,\"channel\":0,"
"\"note\":60,\"vel\":127,"
"\"voices\":[{\"vag\":1,\"tone\":0,\"pitch\":4096,"
"\"toneVol\":127,\"sampleRate\":44100,"
"\"vagBytes\":\"%B64%\"}]}"
"]}}";

static char *mk_audio(int ch, int val, const char *note_time) {
    static char buf[2048];
    snprintf(buf, sizeof buf, AUDIO_FMT, ch, val, note_time);
    return buf;
}

static int run(const char *audio, const char *tag) {
    sh1_bgm_free();
    size_t alen = strlen(audio);
    const JValue *aud = json_parse(audio, alen);
    if (!aud) { printf("%s: PARSE-FAIL\n", tag); return 1; }
    int r = sh1_bgm_parse(aud);
    printf("%s: parse=%d\n", tag, r);
    sh1_bgm_start();
    /* fire every event (t=0.0 .. 1.0) */
    for (int i = 0; i < 40; i++) sh1_bgm_tick(1.0 / 30.0);
    for (int i = 0; i < BGM_MAX_VOICES; i++) {
        if (g_bgmVoice[i].inUse)
            printf("%s: voice[%d] ch=%d gain=%.9f base=%.9f held=%d\n", tag, i,
                   g_bgmVoice[i].channel, g_bgmVoice[i].gain,
                   g_bgmVoice[i].gainBase, g_bgmVoice[i].held);
    }
    printf("%s: express[0]=%d express[1]=%d\n", tag, g_bgmExpress[0],
           g_bgmExpress[1]);
    return 0;
}

int main(void) {
    /* A: CC11(45) BEFORE the note -> the key-on product carries 45/127 */
    run(mk_audio(0, 45, "0.10"), "A-keyon");
    /* B: the note FIRST (seed 127) then CC11(45) at t=0.05 -> wait,
     * the CC11 is at 0.05 and the note at 0.10: SWAP the pair so the
     * note fires first (the note at 0.05 is impossible with this fmt
     * -- use a second fmt run with the note before the CC): handled
     * below by a dedicated json */
    static const char *B_JSON =
        "{\"bgm\":{\"schema\":\"w99-bgm-1\","
        "\"src\":{\"kdt\":\"T.KDT\",\"vab\":\"T.VAB\",\"task\":2,"
        "\"division\":24,\"tracks\":1},"
        "\"events\":["
        "{\"type\":\"noteOn\",\"time\":0.05,\"tick\":10,"
        "\"channel\":0,\"note\":60,\"vel\":127,"
        "\"voices\":[{\"vag\":1,\"tone\":0,\"pitch\":4096,"
        "\"toneVol\":127,\"sampleRate\":44100,"
        "\"vagBytes\":\"%B64%\"}]},"
        "{\"type\":\"controlChange\",\"time\":0.5,\"tick\":100,"
        "\"channel\":0,\"ctrl\":11,\"value\":45},"
        "{\"type\":\"noteOn\",\"time\":0.8,\"tick\":160,"
        "\"channel\":1,\"note\":62,\"vel\":127,"
        "\"voices\":[{\"vag\":2,\"tone\":0,\"pitch\":4096,"
        "\"toneVol\":127,\"sampleRate\":44100,"
        "\"vagBytes\":\"%B64%\"}]}"
        "]}}";
    run(B_JSON, "B-revolume");
    /* E: the raw latch — 200 passes unmasked (factor 200/127) */
    run(mk_audio(0, 200, "0.10"), "E-raw200");
    /* F: two CC11s (45 @0.05, 90 @0.6) -> the held voice lands at
     * 90/127 of gainBase, NOT compounded */
    static const char *F_JSON =
        "{\"bgm\":{\"schema\":\"w99-bgm-1\","
        "\"src\":{\"kdt\":\"T.KDT\",\"vab\":\"T.VAB\",\"task\":2,"
        "\"division\":24,\"tracks\":1},"
        "\"events\":["
        "{\"type\":\"noteOn\",\"time\":0.02,\"tick\":5,"
        "\"channel\":0,\"note\":60,\"vel\":127,"
        "\"voices\":[{\"vag\":1,\"tone\":0,\"pitch\":4096,"
        "\"toneVol\":127,\"sampleRate\":44100,"
        "\"vagBytes\":\"%B64%\"}]},"
        "{\"type\":\"controlChange\",\"time\":0.05,\"tick\":10,"
        "\"channel\":0,\"ctrl\":11,\"value\":45},"
        "{\"type\":\"controlChange\",\"time\":0.6,\"tick\":100,"
        "\"channel\":0,\"ctrl\":11,\"value\":90}"
        "]}}";
    run(F_JSON, "F-twocc");
    /* G: the release tail keeps its pre-CC11 volume — a noteOff'd
     * voice is NOT re-volumed by the later CC11 (the held law) */
    static const char *G_JSON =
        "{\"bgm\":{\"schema\":\"w99-bgm-1\","
        "\"src\":{\"kdt\":\"T.KDT\",\"vab\":\"T.VAB\",\"task\":2,"
        "\"division\":24,\"tracks\":1},"
        "\"events\":["
        "{\"type\":\"noteOn\",\"time\":0.02,\"tick\":5,"
        "\"channel\":0,\"note\":60,\"vel\":127,"
        "\"voices\":[{\"vag\":1,\"tone\":0,\"pitch\":4096,"
        "\"toneVol\":127,\"sampleRate\":44100,"
        "\"vagBytes\":\"%B64%\"}]},"
        "{\"type\":\"noteOff\",\"time\":0.4,\"tick\":80,"
        "\"channel\":0,\"note\":60},"
        "{\"type\":\"controlChange\",\"time\":0.5,\"tick\":100,"
        "\"channel\":0,\"ctrl\":11,\"value\":45}"
        "]}}";
    run(G_JSON, "G-tail");
    /* C: the fresh-parse seed (a parse with NO CC11 rows -> 127) */
    static const char *C_JSON =
        "{\"bgm\":{\"schema\":\"w99-bgm-1\","
        "\"src\":{\"kdt\":\"T.KDT\",\"vab\":\"T.VAB\"},"
        "\"events\":[]}}";
    run(C_JSON, "C-seed");
    return 0;
}
""".replace("%REPO%", ROOT).replace("%B64%", VAG_B64)


def main():
    fails = []
    with tempfile.TemporaryDirectory(prefix="w219_bgm_") as tmp:
        hp = os.path.join(tmp, "harness.c")
        open(hp, "w").write(HARNESS)
        exe = os.path.join(tmp, "harness")
        comp = subprocess.run(
            ["cc", "-O1", "-std=c99", "-o", exe, hp, "-lm"],
            capture_output=True, text=True)
        if comp.returncode:
            print("COMPILE FAIL:\n" + comp.stderr[-2000:])
            sys.exit(1)
        out = subprocess.run([exe], capture_output=True, text=True,
                             timeout=60).stdout
        print(out, end="")
        lines = out.splitlines()

        def find(pfx):
            for l in lines:
                if l.startswith(pfx):
                    return l
            return None

        # A: the key-on product — gain = (1/32) * 45/127
        va = find("A-keyon: voice[")
        if not va:
            fails.append("A: no live voice (payload/parse?)")
        else:
            gain = float(va.split("gain=")[1].split()[0])
            want = (1.0 / 32.0) * (45.0 / 127.0)
            if abs(gain - want) > 1e-8:
                fails.append(f"A: key-on gain {gain} != {want} "
                             f"(evv->gain * 45/127)")
        if not find("A-keyon: express[0]=45"):
            fails.append("A: the tracker did not latch 45 "
                         "(express[0] != 45)")

        # B: the re-volume — the ch0 voice (fired at seed 127) drops to
        # 45/127 live; the ch1 voice (fired AFTER, at the new 45) also
        # 45/127; express[1] stays 127 (the isolation)
        vb0 = find("B-revolume: voice[")
        vbs = [l for l in lines if l.startswith("B-revolume: voice[")]
        if not vbs:
            fails.append("B: no live voices")
        else:
            # ch0: the re-volume (fired at the seed, CC11(45) re-volumes
            # it live) -> 45/127; ch1: fired AFTER the CC11 but on a
            # channel whose express is the 127 seed -> full (the
            # isolation — D)
            for l in vbs:
                ch = int(l.split("ch=")[1].split()[0])
                gain = float(l.split("gain=")[1].split()[0])
                base = float(l.split("base=")[1].split()[0])
                held = int(l.split("held=")[1].split()[0])
                if abs(base - (1.0 / 32.0)) > 1e-8:
                    fails.append(f"B: ch{ch} gainBase {base} != 1/32")
                if held != 1:
                    fails.append(f"B: ch{ch} held={held} != 1")
                want = (1.0 / 32.0) * ((45.0 if ch == 0 else 127.0)
                                       / 127.0)
                if abs(gain - want) > 1e-8:
                    fails.append(f"B: ch{ch} gain {gain} != {want} "
                                 f"(the re-volume/isolation law)")
        bl = find("B-revolume: express[")
        if not bl or " express[1]=127" not in bl:
            fails.append("B: express[1] != 127 (the channel isolation)")

        # E: the raw latch — 200/127, unmasked
        ve = find("E-raw200: voice[")
        if not ve:
            fails.append("E: no live voice")
        else:
            gain = float(ve.split("gain=")[1].split()[0])
            want = (1.0 / 32.0) * (200.0 / 127.0)
            if abs(gain - want) > 1e-8:
                fails.append(f"E: raw 200 gain {gain} != {want} "
                             f"(the unmasked pass-through)")
        # F: two CC11s -> 90/127 of base, NOT compounded
        vf = find("F-twocc: voice[")
        if not vf:
            fails.append("F: no live voice")
        else:
            gain = float(vf.split("gain=")[1].split()[0])
            base = float(vf.split("base=")[1].split()[0])
            want = base * (90.0 / 127.0)
            compounded = base * (45.0 / 127.0) * (90.0 / 127.0)
            if abs(gain - want) > 1e-8:
                fails.append(f"F: two-CC11 gain {gain} != {want} "
                             f"(compounded would be {compounded})")
        # G: the release tail keeps its pre-CC11 volume (held=0)
        vg = find("G-tail: voice[")
        if not vg:
            fails.append("G: no live voice")
        else:
            held = int(vg.split("held=")[1].split()[0])
            base = float(vg.split("base=")[1].split()[0])
            gain = float(vg.split("gain=")[1].split()[0])
            if held != 0:
                fails.append(f"G: held={held} != 0 (the noteOff must "
                             f"clear it)")
            if abs(gain - base) > 1e-8:
                fails.append(f"G: the tail gain {gain} != base {base} "
                             f"(the pre-CC11 volume must survive)")
        # C: the seed
        if not find("C-seed: express[0]=127"):
            fails.append("C: the fresh-parse seed != 127")

    if fails:
        print("FAIL: " + "; ".join(fails))
        sys.exit(1)
    print("== bgm express gate: ALL PASS ==")


if __name__ == "__main__":
    main()
