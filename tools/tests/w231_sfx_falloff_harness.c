/* ==================================================================== */
/* w231_sfx_falloff_harness.c — the W231 per-tick falloff-law walk         */
/* harness.                                                                */
/*                                                                        */
/* Compiles the REAL src/sh1_dms.c (the w156_counter_walk_harness include  */
/* set MINUS sh1_audio.c/sh1_bgm.c) and drives the REAL sh1_dms_player_    */
/* step walk on the loose AMUSE1.DMS — the parasite cutscene, steps 8-13.  */
/* The audio module is deliberately NOT included: sh1_audio_sfx_           */
/* attributes_update's real body carries the engine's no-op-when-not-      */
/* playing gate (sd_call.c:540-543 — a bankless harness never binds a      */
/* voice, so every falloff update would be an invisible no-op); the        */
/* harness's own audio stubs RECORD the calls instead, and the harness     */
/* re-samples the LIVE ICU/HERO DMS tracks at each fire's own timer so     */
/* the gate can verify the adjVol law against an INDEPENDENT              */
/* implementation:                                                        */
/*                                                                        */
/*   FIRE <tick> <step> <timerQ12> <sfxId> <bal> <vol> <pitch>            */
/*        <icuX> <icuY> <icuZ> <heroX> <heroY> <heroZ>   (all Q12 ints)   */
/*   KEYON <tick> <sfxId>            the case-8 sfxPoses key-on pair      */
/*   STOP <tick> <step> <timerQ12> <sfxId>   the 202 stop + the END stop   */
/*   STEP <tick> <from> -> <to> / END <tick> / STALL                       */
/*                                                                        */
/* The gate (tools/tests/w231_sfx_falloff_test.py) asserts: every walk    */
/* tick at steps 9/11/13 fires exactly one 1624 update whose adjVol       */
/* matches the gate's own ladder (the u8 wrap) recomputed from the        */
/* printed samples; NO update fires outside 9/11/13 or before the case-8  */
/* key-on; the key-on fires ONCE; the timer-guarded 202 stop fires ONCE   */
/* (the W159-F2 row, unchanged).                                          */
/*                                                                        */
/* usage: w231_sfx_falloff_harness AMUSE1.DMS [MAX_TICKS]                 */
/* ==================================================================== */
/* the audio surface prototypes (the harness owns the audio stubs —
 * sh1_audio.c is NOT included; sh1_audio_sfx.h declares most of the
 * surface, the few it does not carry are declared here so every
 * component's call site sees one, the unity build's own extern law;
 * AFTER sh1_json.c — JValue's typedef exists only inside it) */
#include "sh1_platform.c"
#include "sh1_perf.c"
#include "sh1_json.c"
#include "sh1_audio_sfx.h"
int  sh1_audio_dialogue_xa_active(void);
void sh1_audio_dialogue_xa_clock(double dt);
void sh1_audio_cutscene_song_change(const char *track);
int  sh1_audio_cutscene_arm(const JValue *aud, const JValue *rootJson,
                            const char *csName);
void sh1_audio_tick(void);
int  sh1_audio_parse(const JValue *json);

#include "sh1_inflate.c"
#include "sh1_math.c"
#include "sh1_scene.c"
#include "sh1_sh1x_ot.c"
#include "sh1_camdat.c"
#include "sh1_camera.c"
#include "sh1_fog.c"
#include "sh1_env.c"
#include "sh1_gte.c"
#include "sh1_billboard.c"
#include "sh1_snow.c"
#include "sh1_rain.c"
#include "sh1_glyph.c"
#include "sh1_mapmsg.c"
#include "sh1_ufo.c"
#include "sh1_dms.c"

/* ---- the W231 audio seam: the RECORDING stub definitions (below        */
/* sh1_dms.c — g_cutPlayer's typedef exists only inside it) -------------- */
extern Sh1DmsPlayer g_cutPlayer;

static int g_tick = 0;            /* the harness tick (per player_step) */
#define W231_RECS 65536
static int g_attrN = 0;
static int a_tick[W231_RECS], a_step[W231_RECS], a_timer[W231_RECS];
static int a_id[W231_RECS], a_bal[W231_RECS], a_vol[W231_RECS];
static int a_pitch[W231_RECS];
static int g_keyN = 0;
static int k_tick[W231_RECS], k_id[W231_RECS];
static int g_stopN = 0;
static int s_tick[W231_RECS], s_step[W231_RECS], s_timer[W231_RECS];
static int s_id[W231_RECS];

int sh1_audio_sfx_attributes_update(int sfxId, int balance, int vol,
                                    int pitch) {
    if (g_attrN < W231_RECS) {
        a_tick[g_attrN] = g_tick;
        /* semAtStep = the step whose case body ran last — the ROW's own
         * step even on a transition tick (semStep has already moved on
         * when (b) advanced mid-iteration; the engine fires the case's
         * own trailing calls before its break) */
        a_step[g_attrN] = g_cutPlayer.semAtStep;
        a_timer[g_attrN] = (int)g_cutPlayer.timerQ12;
        a_id[g_attrN] = sfxId;
        a_bal[g_attrN] = balance;
        a_vol[g_attrN] = vol;
        a_pitch[g_attrN] = pitch;
    }
    g_attrN++;
    return 1;                     /* the engine's voice-found path */
}
int sh1_audio_sfx_play_at_world(int sfxId, int volQ8,
                                double sx, double sy, double sz,
                                double px, double py, double pz,
                                double cx, double cy, double cz,
                                int flags) {
    (void)sx; (void)sy; (void)sz; (void)px; (void)py; (void)pz;
    (void)cx; (void)cy; (void)cz; (void)flags;
    if (g_keyN < W231_RECS) {
        k_tick[g_keyN] = g_tick;
        k_id[g_keyN] = sfxId;
    }
    g_keyN++;
    return 1;
}
void sh1_audio_sfx_stop(int sfxId) {
    if (g_stopN < W231_RECS) {
        s_tick[g_stopN] = g_tick;
        s_step[g_stopN] = g_cutPlayer.semAtStep;
        s_timer[g_stopN] = (int)g_cutPlayer.timerQ12;
        s_id[g_stopN] = sfxId;
    }
    g_stopN++;
}
/* the remaining audio surface: inert (this gate holds the W231 falloff
 * stream only — the key-on/stop/ATTR records above are its evidence) */
int sh1_audio_sfx_play(int sfxId, int sdVol, int balance) {
    (void)sfxId; (void)sdVol; (void)balance; return 1;
}
void sh1_audio_sd_call(int task) { (void)task; }
void sh1_audio_bgm_track_switch(const char *track, int law) {
    (void)track; (void)law;
}
void sh1_audio_dialogue_xa_stop(void) {}
int sh1_audio_dialogue_xa_check(void) { return 0; }  /* SH1_XA_CHK_NONE */
int sh1_audio_dialogue_xa_active(void) { return 0; }
void sh1_audio_dialogue_xa_clock(double dt) { (void)dt; }
void sh1_audio_cutscene_song_change(const char *track) { (void)track; }
void sh1_audio_tick(void) {}
int sh1_audio_cutscene_arm(const JValue *aud, const JValue *rootJson,
                           const char *csName) {
    (void)aud; (void)rootJson; (void)csName; return 0;
}

/* ---- the sh1_main.c accessors (sh1_main.c is NOT included here) ------- */
const char *sh1_main_glb_dir(void) { return ""; }
int sh1_log_verbose(void) { return 0; }

/* ---- the sh1_anm.c animation surface (the DMS component's consumers) -- */
void sh1_anm_npc_set_status(const char *charaName, int packedStatus) {
    (void)charaName; (void)packedStatus;
}
void sh1_anm_player_set_visible(int set) { (void)set; }
/* the #1239 forward-compat stub (the W231 harness tier keeps pace with
 * the merged W219 PARK rows): sh1_dms.c's keyframe-gated player lock
 * rows call sh1_anm_player_keyframe() (the keyframeIdx > 1282 gate,
 * map6_s04_2.c:2350/:2360) — the harness models no animation playback,
 * so the read stays 0 (the gate never crosses; the locks never fire —
 * this harness tests the audio family only) */
int sh1_anm_player_keyframe(void) { return 0; }

/* W234 tier repair: #1274's KITCHEN1 synth clock (sh1_dms.c:13270's
 * sh1_anm_player_clock_synth_q12 call — the instanced clock's no-player
 * stand-in) re-broke this tier the same way #1239's keyframe gate did:
 * this harness does not include sh1_anm.c, so the stub stands in
 * (return 0 = no armed map row for the seeded status — the walk's own
 * documented never-stall hold, the pre-#1274 behavior this harness's
 * expectations were built on; the harnesses that DO include sh1_anm.c
 * resolve the real export natively — the #1258 seam law). */
int sh1_anm_player_clock_synth_q12(int status, double dt,
                                    int32_t *outClockQ12,
                                    int *outActiveBit) {
    (void)status; (void)dt; (void)outClockQ12; (void)outActiveBit;
    return 0;
}
void sh1_anm_npc_set_visible(const char *charaName, int set) {
    (void)charaName; (void)set;
}
int sh1_anm_chara_slot_despawn(const char *charaName) {
    (void)charaName; return 0;
}
void sh1_anm_chara_transparent_set(const char *charaName, int set) {
    (void)charaName; (void)set;
}
void sh1_anm_chara_blend_mode_set(const char *charaName, int abr) {
    (void)charaName; (void)abr;
}
void sh1_anm_transparent_clear(void) { }
int sh1_anm_chara_is_despawned(const char *charaName) {
    (void)charaName; return 0;
}
void sh1_anm_npc_status_increment(const char *charaName) {
    (void)charaName;
}
void sh1_anm_npc_set_control_state(const char *charaName, int controlState) {
    (void)charaName; (void)controlState;
}
void sh1_anm_incubator_twin_set(int monsterTwin) { (void)monsterTwin; }
const char *sh1_anm_dms_chara_name(const char *dmsName) { return dmsName; }
void sh1_anm_player_set_status(int packedStatus) { (void)packedStatus; }
void sh1_anm_npc_timer_c6(const char *charaName, int32_t c6Q12) {
    (void)charaName; (void)c6Q12;
}
void sh1_anm_timer_c6_clear(void) {}
int sh1_anm_player_anim_clock_q12(int32_t *outClockQ12,
                                  int *outStatusActiveBit) {
    (void)outClockQ12; (void)outStatusActiveBit; return 0;
}
int sh1_anm_player_playback_end(void) { return 0; }
void sh1_anm_player_set_unlocked(int set) { (void)set; }
int sh1_anm_npc_playback_end(const char *charaName) { (void)charaName; return 0; }
int sh1_anm_npc_rebind(const char *from, const char *to) {
    (void)from; (void)to; return 0;
}
void sh1_chara_bind_dms(const Sh1Dms *dms) { (void)dms; }
int sh1_anm_chara_slot_spawn(const char *chara) { (void)chara; return 0; }
void sh1_anm_npc_set_status_seed(const char *charaName, int packedStatus,
                                 int seedFrom) {
    (void)charaName; (void)packedStatus; (void)seedFrom;
}
void sh1_anm_npc_set_unlock(const char *charaName, int set) {
    (void)charaName; (void)set;
}
int sh1_anm_chara_slot_spawn_at(const char *n, int32_t x, int32_t z, int32_t r) { (void)n;(void)x;(void)z;(void)r; return 0; }
void sh1_anm_chara_spawn_pending(const char *charaName) { (void)charaName; }
void sh1_anm_chara_spawn_place(const char *charaName, int hasPos,
                               int32_t xQ12, int32_t zQ12,
                               int32_t rotYQ312, int stateStep) {
    (void)charaName; (void)hasPos; (void)xQ12; (void)zQ12;
    (void)rotYQ312; (void)stateStep;
}
void sh1_anm_chara_anim_file_restore(void) {}
void sh1_anm_chara_spawn_seed(const char *charaName,
                              const char *controllerName, int stateStep) {
    (void)charaName; (void)controllerName; (void)stateStep;
}
void sh1_anm_npc_status_decrement(const char *charaName) {
    (void)charaName;
}
/* W227: the boot-visibility pass's seam (sh1_anm.c — the harness does
 * not include it; the #1258 shared-harness repair carries the same
 * stub: this harness owns its own per the #1255/#1256/#1257 pattern) */
int sh1_anm_chara_spawn_pending_boot(const char *const *keep, int nKeep) {
    (void)keep; (void)nKeep; return 0;
}

/* ---- the walk's own later-component seams (inert stubs, the w156 law) - */
int sh1_screen_is_fade_finished(void) { return 1; }
int sh1_screen_is_fade_none(void) { return 1; }
int sh1_cutscene_border_state(void) { return 21; /* Shown */ }
void sh1_cutscene_event_fade_cmd(int cmdStart, int fadeOut, int fadeType,
                                 int32_t fadeTimestep) {
    (void)cmdStart; (void)fadeOut; (void)fadeType; (void)fadeTimestep;
}
void vcam_cutscene_end(void) {}
void sh1_cutscene_light_restore(void) {}
void sh1_cutscene_light_fixed_pose(const int32_t posQ12[3],
                                   const int32_t rotQ12[3], int hasRot) {
    (void)posQ12; (void)rotQ12; (void)hasRot;
}
void sh1_lens_flare_enable(void) {}
void sh1_lens_flare_disable(void) {}
void sh1_fire_cutscene_start(int cfgOverlay, int mode) {
    (void)cfgOverlay; (void)mode;
}
void sh1_fire_kill(void) { }
void sh1_smoke_cutscene_hold(void) { }
void sh1_smoke_cutscene_stage(int overlay, int stage,
                              int32_t x, int32_t y, int32_t z) {
    (void)overlay; (void)stage; (void)x; (void)y; (void)z;
}
void sh1_blood_cutscene_splash(int32_t px, int32_t py, int32_t pz,
                               int size, int type, int charaId,
                               int charaNpcIdx, int32_t cx, int32_t cy,
                               int32_t cz) {
    (void)px; (void)py; (void)pz; (void)size; (void)type; (void)charaId;
    (void)charaNpcIdx; (void)cx; (void)cy; (void)cz;
}
void sh1_blood_cutscene_pool(int32_t px, int32_t py, int32_t pz,
                             int radius, int colorArg, int growthArg) {
    (void)px; (void)py; (void)pz; (void)radius; (void)colorArg;
    (void)growthArg;
}
void sh1_blood_cutscene_clear(int filtered) { (void)filtered; }
void sh1_blood_emitter_follow(int npcIdx, int32_t x, int32_t y, int32_t z) {
    (void)npcIdx; (void)x; (void)y; (void)z;
}
int sh1_anm_chara_anim_file_swap(const char *a, const char *b) {
    (void)a; (void)b; return 0;
}
void sh1_lightning_reset(void) {}
void sh1_lightning_set_dt(double dt) { (void)dt; }
void sh1_lightning_state_set(int s) { (void)s; }
void sh1_lightning_epilogue(int on, int step) { (void)on; (void)step; }
void sh1_lightning_static_on(int on) { (void)on; }
void sh1_lightning_ground_static(int on) { (void)on; }
/* the #1258 forward-compat stub (the W231 harness tier keeps pace with
 * the merged #1257: sh1_dms.c's k_semLnHooks dispatch case 4 calls
 * sh1_lightning_epilogue_arm — the harness does not model the lightning
 * family's pools, the arm is a no-op here) */
void sh1_lightning_epilogue_arm(int on) { (void)on; }
/* the W233 forward-compat stubs (the god-birth storm family — the
 * E62CC arm + the k_semLnHooks case-3 ground rows now reach these
 * from sh1_dms.c; the harness does not model the storm grid, the
 * calls are no-ops here — the #1258 tier law keeps pace with the
 * merged W233 storm) */
void sh1_lightning_storm(int on, int step, int32_t timerQ12) {
    (void)on; (void)step; (void)timerQ12;
}
void sh1_lightning_storm_grid_init(const int32_t *posQ12) { (void)posQ12; }
void sh1_lightning_storm_grid_clear(void) {}
void sh1_lightning_rng_seed(uint32_t seed) { (void)seed; }
/* sh1_dms.c:11343's own E62CC census (the storm's incubus grid) — the
 * harness owns no chara instances, the census returns none */
int sh1_chara_inst_list(int maxOut, int32_t posQ12[][3], int *charaIds) {
    (void)maxOut; (void)posQ12; (void)charaIds; return 0;
}
void sh1_glass_cutscene_hold(int overlay) { (void)overlay; }
void sh1_glass_cutscene_break(int overlay, int breakIdx) {
    (void)overlay; (void)breakIdx;
}
void sh1_glass_cutscene_reset(void) {}
void sh1_glass_cutscene_dump_tick(int stall) { (void)stall; }

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: w231_sfx_falloff_harness AMUSE1.DMS "
                        "[MAX_TICKS]\n");
        return 2;
    }
    int maxTicks = argc > 2 ? atoi(argv[2]) : 20000;
    Sh1DmsPlayer *p = &g_cutPlayer;
    memset(p, 0, sizeof(*p));
    if (!sh1_dms_load(&p->dms, argv[1])) {
        fprintf(stderr, "harness: DMS load failed: %s\n", argv[1]);
        return 2;
    }
    sh1_dms_driver_attach(p);
    if (!p->semC) {
        fprintf(stderr, "harness: no compiled SEMANTICS for %s\n",
                p->dms.path);
        return 2;
    }
    printf("STEP 0 0 -> 0\n");
    int prev = p->semStep;
    int ended = 0;
    for (int tick = 1; tick <= maxTicks; tick++) {
        g_tick = tick;
        sh1_dms_player_step(p, 1.0 / 30.0);
        if (p->semStep != prev) {
            printf("STEP %d %d -> %d\n", tick, prev, p->semStep);
            prev = p->semStep;
        }
        if (p->ended) {
            printf("END %d\n", tick);
            ended = 1;
            break;
        }
    }
    if (!ended)
        printf("STALL (still at step %d, attr %d)\n", p->semStep, g_attrN);
    /* the fire records: re-sample the LIVE tracks at each fire's own
     * timer (dms_character_transform_get is pure — the same sample the
     * consumer saw) so the gate can recompute the law independently */
    for (int i = 0; i < g_attrN && i < W231_RECS; i++) {
        int32_t icu[3], irot[3], hero[3], hrot[3];
        if (!dms_character_transform_get(icu, irot, "ICU", a_timer[i],
                                         &p->dms))
            icu[0] = icu[1] = icu[2] = 0;
        if (!dms_character_transform_get(hero, hrot, "HERO", a_timer[i],
                                         &p->dms))
            hero[0] = hero[1] = hero[2] = 0;
        printf("FIRE %d %d %d %d %d %d %d %d %d %d %d %d %d\n",
               a_tick[i], a_step[i], a_timer[i], a_id[i], a_bal[i],
               a_vol[i], a_pitch[i],
               icu[0], icu[1], icu[2], hero[0], hero[1], hero[2]);
    }
    for (int i = 0; i < g_keyN && i < W231_RECS; i++)
        printf("KEYON %d %d\n", k_tick[i], k_id[i]);
    for (int i = 0; i < g_stopN && i < W231_RECS; i++)
        printf("STOP %d %d %d %d\n", s_tick[i], s_step[i], s_timer[i],
               s_id[i]);
    return 0;
}
