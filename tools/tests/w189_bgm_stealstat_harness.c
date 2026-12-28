/* ==================================================================== */
/* w189_bgm_stealstat_harness.c — the W189-I steal-stat proof harness.    */
/*                                                                        */
/* Compiles the REAL src/sh1_bgm.c (the same component prefix tools/      */
/* tests/dms_dump_harness.c unity-includes, through sh1_bgm.c) and        */
/* drives the REAL bgm_fire slot-reuse accounting on a SYNTHETIC w99-bgm-1*/
/* song — no authored-room GLB corpus needed:                              */
/*                                                                        */
/*   phase 1a  one noteOn on an all-free bank     -> free slot, NEITHER   */
/*              counter moves (starts only)                               */
/*   phase 1b  the SAME (channel,note) noteOn     -> the identity pass's  */
/*              held-note retrigger: rekeys+1, steals+0                    */
/*   phase 2   30 DISTINCT notes with only the phase-1 voice live: the     */
/*              first 23 fill the free bank, the last 7 have no free slot */
/*              and take the OLDEST — a LIVE victim every time. The fixed */
/*              stats: rekeys stays 1, steals == 7 (23 free fills + 1     */
/*              live slot = 24). On pristine main the evSeq!=keyOnSeq     */
/*              test cannot reach its else (the identity pass excludes    */
/*              evSeq==keyOnSeq, the free pass hands back !inUse, the     */
/*              oldest pass takes the min startSeq which no current-key-  */
/*              on slot holds) — all 7 land in rekeys (rekeys 8,          */
/*              steals 0): the dump's "steals" was dead at 0.             */
/*                                                                        */
/* The mix walk is deliberately NOT driven (tick only): a fired voice     */
/* stays inUse/playing until the mixer's natural-end walk clears it, so   */
/* every phase-2 fire faces the exact bank state the pass law claims.     */
/*                                                                        */
/* Prints one STATS line per phase + the live bank at the end:             */
/*                                                                        */
/*   STATS phase=free  starts=N rekeys=N steals=N                          */
/*   LIVE live=N                                                          */
/*                                                                        */
/* The gate (tools/tests/w189_bgm_stealstat_test.py) asserts the exact     */
/* triples. usage: w189_bgm_stealstat_harness (no arguments)               */
/* ==================================================================== */
#include "sh1_platform.c"
#include "sh1_perf.c"
#include "sh1_json.c"
#include "sh1_inflate.c"
#include "sh1_math.c"
#include "sh1_scene.c"
#include "sh1_audio.c"
#include "sh1_bgm.c"

/* ---- the sh1_main.c accessors (sh1_main.c is NOT included here) ------- */
const char *sh1_main_glb_dir(void) { return ""; }
int sh1_log_verbose(void) { return 0; }

/* ---- the synthetic song ------------------------------------------------
 * A w99-bgm-1 audio node: one 16-byte (one-block, 28-sample) zero VAG as
 * the shared payload (vag 1), phase 1a at t=0.0 (note 60), phase 1b the
 * SAME key at t=1.0 (the identity retrigger), then 30 distinct notes
 * 61..90 at t=2.0..2.29 — every voice resolves through the vags table
 * (bgm_pcm_cache dedupes (vag,pitch) to ONE decode). Pitch 0x1000, rate
 * 44100, toneVol 127, vel 100 — the plain auditable middle of every
 * range gate. The head leaves "events" OPEN — the 30 phase-2 events are
 * appended at runtime and the array/object pair closed after them.  */
static const char *SONG =
    "{\"bgm\":{\"schema\":\"w99-bgm-1\","
    "\"vags\":[{\"vag\":1,\"bytes\":\"AAAAAAAAAAAAAAAAAAAAAA==\"}],"
    "\"events\":["
    /* phase 1a: a free-bank noteOn */
    "{\"time\":0.0,\"track\":0,\"tick\":0,\"type\":\"noteOn\","
    "\"channel\":0,\"note\":60,\"vel\":100,"
    "\"voices\":[{\"vag\":1,\"tone\":0,\"pitch\":4096,"
    "\"sampleRate\":44100,\"toneVol\":127}]},"
    /* phase 1b: the same key — the identity-pass retrigger */
    "{\"time\":1.0,\"track\":0,\"tick\":100,\"type\":\"noteOn\","
    "\"channel\":0,\"note\":60,\"vel\":100,"
    "\"voices\":[{\"vag\":1,\"tone\":0,\"pitch\":4096,"
    "\"sampleRate\":44100,\"toneVol\":127}]}"
    /* phase 2: 30 distinct keys, t=2.0+k*0.01 (appended at runtime) */;

/* the phase-2 events (30 distinct notes) appended at runtime — each note
 * is distinct so pass 1 can never match and the 24-slot bank law is the
 * only thing under test                                              */
static void append_phase2(char *buf, size_t cap) {
    for (int k = 0; k < 30; k++)
        snprintf(buf + strlen(buf), cap - strlen(buf),
                 ",{\"time\":%.2f,\"track\":0,\"tick\":%d,"
                 "\"type\":\"noteOn\",\"channel\":0,\"note\":%d,"
                 "\"vel\":100,\"voices\":[{\"vag\":1,\"tone\":0,"
                 "\"pitch\":4096,\"sampleRate\":44100,"
                 "\"toneVol\":127}]}",
                 2.0 + 0.01 * k, 200 + k, 61 + k);
    snprintf(buf + strlen(buf), cap - strlen(buf), "]}}");
}

int main(void) {
    /* the full song: the static head + the 30 phase-2 noteOns + the
     * closing events-array/object pair                          */
    static char json[16384];
    snprintf(json, sizeof json, "%s", SONG);
    append_phase2(json, sizeof json);
    JValue *aud = json_parse(json, strlen(json));
    if (!aud) { fprintf(stderr, "harness: JSON parse failed\n"); return 2; }
    if (!sh1_bgm_parse(aud)) {
        fprintf(stderr, "harness: sh1_bgm_parse rejected the song\n");
        return 2;
    }
    /* the tick-only cadence: 60 Hz, phases separated by the event times
     * (1.083 s < 2.0 keeps phase 1b's window from phase 2's first note;
     * 2.833 s covers the last phase-2 event at 2.29 with margin)       */
    sh1_bgm_start();
    for (int i = 0; i < 5; i++) sh1_bgm_tick(1.0 / 60.0);
    printf("STATS phase=free  starts=%d rekeys=%d steals=%d\n",
           g_bgmStatStarts, g_bgmStatRekeys, g_bgmStatSteals);
    for (int i = 0; i < 60; i++) sh1_bgm_tick(1.0 / 60.0);
    printf("STATS phase=rekey starts=%d rekeys=%d steals=%d\n",
           g_bgmStatStarts, g_bgmStatRekeys, g_bgmStatSteals);
    for (int i = 0; i < 105; i++) sh1_bgm_tick(1.0 / 60.0);
    printf("STATS phase=steal starts=%d rekeys=%d steals=%d\n",
           g_bgmStatStarts, g_bgmStatRekeys, g_bgmStatSteals);
    int live = 0;
    for (int i = 0; i < BGM_MAX_VOICES; i++)
        if (g_bgmVoice[i].inUse && g_bgmVoice[i].playing) live++;
    printf("LIVE live=%d\n", live);
    return 0;
}
