/* ==================================================================== */
/* w189_bgm_arm_voice_harness.c — the W189-H BGM ARM-VOICE gate.         */
/*                                                                        */
/* Compiles the REAL audio/BGM TUs (the w161/b4 unity-harness pattern:   */
/* platform/json/inflate/math/scene/audio/bgm, one TU, the statics of    */
/* sh1_bgm.c directly addressable) and drives the pending-parse ARM      */
/* while a song HOLDS a note — the UFO5 class (map6_s02's room Track21   */
/* sounding; the cutscene GLB arms Track41 + Track5 at its boot,         */
/* map6_s02_2.c:620/:1797 — the fires land much later, bgm_utils.c:51-58 */
/* is where the engine loads the new KDT: the case-2 Sd_BgmSet, AFTER    */
/* the mute fade — NOTHING at load time touches the playing seq).        */
/*                                                                        */
/* THE LAWS ASSERTED:                                                    */
/*  T1  the armed song's voice is live (one noteOn fired, held — the     */
/*      noteOff sits at t=100, far past the test window);               */
/*  T2  THE ARM LAW (the fix): sh1_bgm_pending_parse(B) while A sounds   */
/*      does NOT kill A's live voice — the stash save/restore round      */
/*      trip's keepLive form (on pristine main the voice DIES here:     */
/*      bgm_stash_save's trailing bgm_all_off + bgm_stash_restore's      */
/*      second bgm_all_off, and g_bgmVoice[] is not in the stash);      */
/*  T3  the second back-to-back arm (UFO5's two-slot class) keeps it     */
/*      alive too; the already-staged dedupe is the no-op (return 1,    */
/*      no third slot) and a THIRD distinct payload is the loud reject; */
/*  T4  the round trip's own restored state (clock/cursor/playing)       */
/*      rides unchanged (the pre-W189 stash contract, pinned);          */
/*  T5  THE FIRE LAW (the engine's own kill, unchanged): the crossfade  */
/*      completion swap kills the old song's voice (the Sd_BgmSet       */
/*      moment, bgm_utils.c:51-58) and the fired song's own noteOn     */
/*      starts on the next tick;                                       */
/*  T6  THE NO-SONG ARM (the common case, behavior-identical): with     */
/*      nothing sounding the arm stages and the immediate fire swaps    */
/*      + starts the pending song exactly as before.                    */
/*                                                                        */
/* usage: w189_bgm_arm_voice_harness   (exit 0 = PASS)                    */
/* build: cc -O2 -std=c99 -I src -o X tools/tests/w189_bgm_arm_voice_harness.c -lm */
/* ==================================================================== */
#include "sh1_platform.c"
#include "sh1_perf.c"
#include "sh1_json.c"
#include "sh1_inflate.c"
#include "sh1_math.c"
#include "sh1_scene.c"
#include "sh1_audio.c"
#include "sh1_bgm.c"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <stdarg.h>

/* the sh1_main.c accessors the components reach for (not included here) */
const char *sh1_main_glb_dir(void) { return ""; }
int sh1_log_verbose(void) { return 0; }

static int fails = 0;

static void ok(const char *msg, ...) {
    va_list ap;
    va_start(ap, msg);
    printf("  PASS  ");
    vprintf(msg, ap);
    printf("\n");
    va_end(ap);
}
static void bad(const char *msg, ...) {
    va_list ap;
    va_start(ap, msg);
    printf("  FAIL  ");
    vprintf(msg, ap);
    printf("\n");
    va_end(ap);
    fails++;
}

/* the live-voice census — the mix's own gate (sh1_bgm_mix: a voice with
 * !inUse || !playing contributes NOTHING — the exact audibility law) */
static int live_voices(void) {
    int n = 0;
    for (int i = 0; i < BGM_MAX_VOICES; i++)
        if (g_bgmVoice[i].inUse && g_bgmVoice[i].playing) n++;
    return n;
}

/* one synthetic w99-bgm-1 song: ONE held note (noteOn at t=0 carrying a
 * valid 16-byte zero VAG block — 28 silent PCM frames, a live voice by
 * the inUse/playing law; the noteOff at t=100 keeps it held through the
 * whole test window). The crossfade-row shape is the ripper's
 * crossfades[] row (the "bgm" child — what sh1_audio.c:5298 hands the
 * pending parse at the cutscene arm). */
static const char *SONG_TMPL =
    "{ \"at\": 5.0, \"bgm\": { \"schema\": \"w99-bgm-1\","
    " \"src\": { \"kdt\": \"XX.KDT\", \"vab\": \"XX.VAB\","
    " \"bgmCmd\": \"%s\", \"task\": 769, \"division\": 96, \"tracks\": 1 },"
    " \"events\": ["
    "  { \"type\": \"noteOn\", \"time\": 0.0, \"tick\": 0, \"track\": 0,"
    "   \"channel\": 0, \"note\": 60, \"vel\": 127,"
    "   \"voices\": [ { \"vag\": 0, \"tone\": 0, \"pitch\": 4096,"
    "    \"toneVol\": 127, \"adsr\": [0, 0], \"sampleRate\": 44100,"
    "    \"vagBytes\": \"AAAAAAAAAAAAAAAAAAAAAA==\" } ] },"
    "  { \"type\": \"noteOff\", \"time\": 100.0, \"tick\": 9600,"
    "   \"track\": 0, \"channel\": 0, \"note\": 60 } ] } }";

static char songbuf[4][1024];

static const char *song(int i, const char *cmd) {
    snprintf(songbuf[i], sizeof songbuf[i], SONG_TMPL, cmd);
    return songbuf[i];
}

/* parse a JSON text and hand back the crossfade ROW node (the "bgm"
 * parent — the sh1_bgm_parse/pending_parse `aud` contract) */
static const JValue *row_of(const char *text) {
    JValue *root = json_parse(text, strlen(text));
    if (!root) { bad("the JSON parse failed"); exit(1); }
    return root;
}

int main(void) {
    setvbuf(stdout, NULL, _IONBF, 0);

    /* ---- T1: the armed song A sounds, one HELD voice ---------------- */
    const JValue *rowA = row_of(song(0, "BgmCmd_Track21"));
    if (sh1_bgm_parse(rowA) <= 0) { bad("T1 the room song parse"); return 1; }
    sh1_bgm_start();
    sh1_bgm_tick(0.05);              /* t=0 events fire on tick #1 */
    if (live_voices() == 1 && sh1_bgm_playing())
        ok("T1 the armed song's held voice is live before the arm "
           "(map6_s02's room Track21 sounding)");
    else { bad("T1 the armed song's held voice is live before the arm "
               "(%d live)", live_voices()); return 1; }

    /* ---- T2: THE ARM — pending-parse B while A sounds ---------------- */
    double clockBefore = g_bgmClock;
    int cursorBefore = g_bgmCursor;
    const JValue *rowB = row_of(song(1, "BgmCmd_Track41"));
    if (sh1_bgm_pending_parse(rowB) != 1) {
        bad("T2 the arm stages the payload (the return)"); return 1;
    }
    if (live_voices() == 1)
        ok("T2 THE ARM LAW: the armed song's sounding voice SURVIVES the "
           "pending-parse arm (the W189-H keepLive round trip)");
    else
        bad("T2 THE ARM LAW: the arm KILLED the armed song's voice "
            "(%d live — the stash pair's bgm_all_off, g_bgmVoice[] not "
            "stashed)", live_voices());
    if (sh1_bgm_playing() && strcmp(sh1_bgm_track(), "BgmCmd_Track21") == 0)
        ok("T2 the armed song is still the current track after the arm");
    else
        bad("T2 the armed song is still the current track after the arm "
            "(%s, playing=%d)", sh1_bgm_track(), sh1_bgm_playing());

    /* ---- T3: the second back-to-back arm + the queue laws ------------ */
    const JValue *rowC = row_of(song(2, "BgmCmd_Track5"));
    if (sh1_bgm_pending_parse(rowC) != 1) {
        bad("T3 the second arm stages (the two-slot queue)"); return 1;
    }
    if (live_voices() == 1)
        ok("T3 the second back-to-back arm (UFO5's Track41+Track5 class) "
           "keeps the voice alive too");
    else
        bad("T3 the second back-to-back arm killed the voice (%d live)",
            live_voices());
    if (sh1_bgm_pending_parse(rowB) == 1 && !sh1_bgm_pending_parse(row_of(song(3, "BgmCmd_Track99"))))
        ok("T3 the dedupe (the already-staged target = the no-op arm) + "
           "the two-slot loud reject both hold");
    else
        bad("T3 the dedupe/the two-slot reject");
    if (sh1_bgm_pending_is("BgmCmd_Track41") &&
        sh1_bgm_pending_is("BgmCmd_Track5") &&
        !sh1_bgm_pending_is("BgmCmd_Track99"))
        ok("T3 the queue holds exactly the two staged targets");
    else
        bad("T3 the queue contents");

    /* ---- T4: the round trip's restored playback state (pinned) ------- */
    if (g_bgmClock == clockBefore && g_bgmCursor == cursorBefore &&
        sh1_bgm_playing())
        ok("T4 the round trip's own restored state rides (clock/cursor/"
           "playing unchanged — the pre-W189 stash contract)");
    else
        bad("T4 the round trip's restored state (clock %f/%f cursor "
            "%d/%d playing %d)", g_bgmClock, clockBefore, g_bgmCursor,
            cursorBefore, sh1_bgm_playing());

    /* ---- T5: THE FIRE — the engine's kill stays at the swap ----------- */
    sh1_bgm_crossfade_begin();       /* the fade engages (A still sounds) */
    sh1_bgm_tick(2.0);               /* 1.5/s from master 1.0: completes */
    if (live_voices() == 0 && sh1_bgm_playing() &&
        strcmp(sh1_bgm_track(), "BgmCmd_Track41") == 0)
        ok("T5 THE FIRE LAW: the swap kills the old song's voice (the "
           "engine's case-2 Sd_BgmSet moment, bgm_utils.c:51-58) and the "
           "fired target is current");
    else
        bad("T5 the fire (%d live, track %s, playing %d)", live_voices(),
            sh1_bgm_track(), sh1_bgm_playing());
    sh1_bgm_tick(0.05);              /* the fired song's t=0 noteOn */
    if (live_voices() == 1)
        ok("T5 the fired song's own voice starts on the next tick");
    else
        bad("T5 the fired song's own voice starts (%d live)", live_voices());

    /* ---- T6: the no-song arm (the common case) is unchanged ---------- */
    sh1_bgm_free();                  /* the full teardown: nothing sounds */
    const JValue *rowD = row_of(song(0, "BgmCmd_Track29"));
    if (sh1_bgm_parse(rowD) <= 0) { bad("T6 the fresh arm parse"); return 1; }
    /* (not started — nothing sounding, the empty-slot form) */
    if (sh1_bgm_pending_parse(row_of(song(1, "BgmCmd_Track40"))) != 1) {
        bad("T6 the arm with nothing sounding stages"); return 1;
    }
    if (live_voices() == 0)
        ok("T6 the arm with NOTHING sounding keeps the (empty) voice "
           "bank empty — behavior-identical, no voices to kill");
    else
        bad("T6 the no-song arm left voices lit (%d)", live_voices());
    sh1_bgm_crossfade_begin();       /* the !playing branch: swap + start */
    if (sh1_bgm_playing() && live_voices() == 0 &&
        strcmp(sh1_bgm_track(), "BgmCmd_Track40") == 0)
        ok("T6 the immediate fire (nothing sounding) swaps + starts the "
           "pending song exactly as before");
    else
        bad("T6 the immediate fire (track %s, playing %d)",
            sh1_bgm_track(), sh1_bgm_playing());

    if (fails) printf("W189 ARM-VOICE GATE: %d FAIL\n", fails);
    else       printf("ALL PASS\n");
    return fails ? 1 : 0;
}
