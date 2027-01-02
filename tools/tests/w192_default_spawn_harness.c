/* ==================================================================== */
/* w192_default_spawn_harness.c — the W192 default-clause Chara_Spawn  */
/*                        fire harness.                                 */
/*                                                                      */
/* Compiles the REAL src/sh1_dms.c walk (the w161 unity pattern) and    */
/* drives `sh1_dms_player_step` over a LOOSE .DMS — no room GLB, no     */
/* renderer — for BOTH walk forms:                                      */
/*   the semantics walk (PARK.DMS: p->semC, the compiled rows — the    */
/*     -1 MonsterCybil row was dead data);                              */
/*   the hand-written OPEN sub-machine (OPEN.DMS: p->driver, no semC — */
/*     OPEN's rows never loaded at all before W192).                    */
/*                                                                      */
/* THE PROOF SURFACE: the spawn-call recorder — the two spawn stubs     */
/* record every call (form/chara/position), and main prints them beside */
/* the walk's own END tick and the post-END slot bookkeeping: the gate  */
/* (tools/tests/w192_default_spawn_test.py) asserts:                    */
/*   PARK: the END fires `at MonsterCybil x=108544 z=444416 rotY=128`  */
/*         (map6_s04_2.c:1995) and semSlots[0] == "MonsterCybil";      */
/*   OPEN (natural): the END fires `at Cheryl x=-120832 z=527155      */
/*         rotY=-1280` (map0_s00_2.c:222) and semSlots[0] == "Cheryl"; */
/*   OPEN (FOGPOC_CUTSKIP=7): the SKIP variant's default clause fires  */
/*         the SAME spawn (the engine's call sits outside the          */
/*         if(skip)/else — map0_s00_2.c:221-222).                       */
/*                                                                      */
/* usage: w192_default_spawn_harness FILE.DMS [MAX_TICKS]               */
/* build: cc -O1 -std=c99 -I src -o X                                   */
/*          tools/tests/w192_default_spawn_harness.c -lm                */
/* ==================================================================== */
#include "sh1_platform.c"
#include "sh1_perf.c"
#include "sh1_json.c"
#include "sh1_inflate.c"
#include "sh1_math.c"
#include "sh1_scene.c"
#include "sh1_audio.c"
#include "sh1_bgm.c"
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
/* W231 harness repair: the walk's consumer surface grew on main (the
 * W227 boot-visibility law, b6389b2/#1234, added the first-tick
 * sh1_anm_chara_spawn_pending_boot call) and this harness stopped
 * linking — the stub restores it (return 0 = no instances to hold, the
 * inert pre-pass law; the harness does not model the anm instance
 * table, the same seam law as the stubs above). */
int sh1_anm_chara_spawn_pending_boot(const char *const *keep, int nKeep) {
    (void)keep; (void)nKeep; return 0;
}
/* W205: the 9444 controller-seed stub (the no-sh1_anm.c link law) —
 * W231 harness repair: this harness was missing it (the link broke
 * when the walk's spawn sites grew the call) */
void sh1_anm_chara_spawn_seed(const char *charaName,
                              const char *controllerName, int stateStep) {
    (void)charaName; (void)controllerName; (void)stateStep;
}
/* W231 forward-compat: the LAST4 epilogue arm (#1257) adds the walk's
 * sh1_lightning_epilogue_arm call (the k_semLnHooks dispatch) — this
 * stub is inert until that lands (an unused non-static definition) and
 * keeps the link whole after it does (the harnesses that DO include
 * sh1_lightning.c resolve the real export natively). */
void sh1_lightning_epilogue_arm(int on) { (void)on; }
/* W233 tier repair: sh1_dms.c's W219-A1 keyframe gate (landed with
 * #1239's 1e36d62) calls sh1_anm_player_keyframe (sh1_dms.c:7693); this
 * harness does not include sh1_anm.c, so the stub stands in (return 0 =
 * no playing anim — the gate never passes, the pre-gate walk behavior
 * the harness's own expectations were built on; the harnesses that DO
 * include sh1_anm.c resolve the real export natively — the #1258 law). */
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
#include "sh1_dms.c"

/* W205: the cross-module stubs — sh1_dms.c's later-component extern
 * families (the no-sh1_ufo.c / no-sh1_anm.c / no-selfview link law):
 * (a) the W199 UFO cutscene block (sh1_dms.c:867-874, defined in
 *     sh1_ufo.c — commit 2506fc0 added the walk's calls without these
 *     stubs; the harness link broke at ld);
 * (b) the W206 seed variants (sh1_anm_npc_set_status_seed / set_unlock,
 *     sh1_dms.c:838-840, defined in sh1_anm.c);
 * (c) the W206 lightcon carrier (sh1_cutscene_light_fixed_pose,
 *     sh1_dms.c:7438, defined in sh1_playback_selfview.c).
 * The signatures mirror the externs VERBATIM; the inert bodies keep this
 * harness's own proof surface untouched. */
void sh1_ufo_cutscene_hold(void) {}
void sh1_ufo_cutscene_arm(int overlayIdx) { (void)overlayIdx; }
void sh1_ufo_cutscene_spawn(int sizeQ12, int jitterQ12, int flagsMode,
                            uint32_t mask) {
    (void)sizeQ12; (void)jitterQ12; (void)flagsMode; (void)mask;
}
void sh1_ufo_cutscene_emitter_get(int idx, int32_t *x, int32_t *y,
                                  int32_t *z) {
    (void)idx; if (x) *x = 0; if (y) *y = 0; if (z) *z = 0;
}
void sh1_ufo_cutscene_emitter_set(int idx, int32_t x, int32_t y, int32_t z) {
    (void)idx; (void)x; (void)y; (void)z;
}
int  sh1_ufo_cutscene_skip(int idx) { (void)idx; return 0; }
int  sh1_ufo_cutscene_count(void) { return 0; }
int32_t sh1_ufo_cutscene_ring_vy(int idx) { (void)idx; return 0; }
void sh1_anm_npc_set_status_seed(const char *charaName, int packedStatus,
                                 int seedFrom) {
    (void)charaName; (void)packedStatus; (void)seedFrom;
}
void sh1_anm_npc_set_unlock(const char *charaName, int set) {
    (void)charaName; (void)set;
}
void sh1_cutscene_light_fixed_pose(const int32_t posQ12[3],
                                   const int32_t rotQ12[3], int hasRot) {
    (void)posQ12; (void)rotQ12; (void)hasRot;
}

/* ---- the sh1_main.c accessors (sh1_main.c is NOT included here) ------- */
const char *sh1_main_glb_dir(void) { return ""; }
int sh1_log_verbose(void) { return 0; }

/* ---- THE SPAWN-CALL RECORDER (the W192 proof surface) ---------------- */
static char s_spawnLog[4096];
static void note_spawn(const char *form, const char *chara,
                       int32_t x, int32_t z, int32_t rotY) {
    char line[256];
    snprintf(line, sizeof(line), "SPAWN %s %s x=%d z=%d rotY=%d\n",
             form, chara, (int)x, (int)z, (int)rotY);
    size_t len = strlen(s_spawnLog);
    if (len + strlen(line) + 1 < sizeof(s_spawnLog))
        memcpy(s_spawnLog + len, line, strlen(line) + 1);
}
int sh1_anm_chara_slot_spawn(const char *chara) {
    note_spawn("plain", chara, 0, 0, 0);
    return 1;   /* the staged-host OK (the recorder always accepts) */
}
int sh1_anm_chara_slot_spawn_at(const char *chara, int32_t xQ12,
                                int32_t zQ12, int32_t rotYQ312) {
    note_spawn("at", chara, xQ12, zQ12, rotYQ312);
    return 1;
}

/* W196 stubs: the #964 payload seam + the #966 AnimLock seam (the
 * harness does not include sh1_anm.c — the spawn recorder above owns
 * the real proof; these are inert) */
void sh1_anm_chara_spawn_pending(const char *charaName) { (void)charaName; }
void sh1_anm_chara_spawn_place(const char *charaName, int hasPos,
                               int32_t xQ12, int32_t zQ12,
                               int32_t rotYQ312, int stateStep) {
    (void)charaName; (void)hasPos; (void)xQ12; (void)zQ12;
    (void)rotYQ312; (void)stateStep;
}
void sh1_anm_player_set_unlocked(int set) { (void)set; }

/* ---- the sh1_anm.c animation surface (the DMS component's consumers) -- */
void sh1_anm_npc_set_status(const char *charaName, int packedStatus) {
    (void)charaName; (void)packedStatus;
}
void sh1_anm_npc_set_control_state(const char *charaName, int controlState) {
    (void)charaName; (void)controlState;
}

/* W207 (the spawnmap/twin salvage): the controller twin setter
 * (sh1_anm.c — the twin bit's anm-side seam). Inert here: the
 * harness's walk surface never reads the anm twin (the dms-side
 * bit carries the traces this harness proves). */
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
int sh1_anm_chara_slot_despawn(const char *charaName) {
    (void)charaName; return 0;
}
int sh1_anm_chara_is_despawned(const char *charaName) {
    (void)charaName; return 0;
}
int sh1_anm_npc_playback_end(const char *charaName) { (void)charaName; return 0; }
void sh1_anm_npc_status_increment(const char *charaName) { (void)charaName; }
void sh1_anm_npc_status_decrement(const char *charaName) { (void)charaName; }
int sh1_anm_npc_rebind(const char *from, const char *to) {
    (void)from; (void)to; return 0;
}
void sh1_chara_bind_dms(const Sh1Dms *dms) { (void)dms; }
void sh1_anm_chara_anim_file_restore(void) {}
int sh1_anm_chara_anim_file_swap(const char *a, const char *b) {
    (void)a; (void)b; return 0;
}
void sh1_anm_player_set_visible(int set) { (void)set; }
void sh1_anm_npc_set_visible(const char *charaName, int set) {
    (void)charaName; (void)set;
}
void sh1_anm_chara_transparent_set(const char *charaName, int state) {
    (void)charaName; (void)state;
}
void sh1_anm_chara_blend_mode_set(const char *charaName, int abr) {
    (void)charaName; (void)abr;
}
void sh1_anm_transparent_clear(void) {}
void sh1_fire_cutscene_start(int cfg, int mode) { (void)cfg; (void)mode; }
void sh1_fire_kill(void) {}
void sh1_blood_cutscene_splash(int32_t px, int32_t py, int32_t pz,
                               int size, int type, int charaId,
                               int charaNpcIdx, int32_t cx, int32_t cy,
                               int32_t cz) {
    (void)px; (void)py; (void)pz; (void)size; (void)type;
    (void)charaId; (void)charaNpcIdx; (void)cx; (void)cy; (void)cz;
}
void sh1_blood_cutscene_pool(int32_t px, int32_t py, int32_t pz,
                             int radius, int colorArg, int growthArg) {
    (void)px; (void)py; (void)pz; (void)radius; (void)colorArg;
    (void)growthArg;
}
void sh1_blood_cutscene_clear(int filtered) { (void)filtered; }
void sh1_blood_emitter_follow(int npcIdx, int32_t x, int32_t y,
                              int32_t z) {
    (void)npcIdx; (void)x; (void)y; (void)z;
}

/* ---- the walk's own later-component seams ------------------------------ */
int sh1_screen_is_fade_finished(void) { return 1; }
int sh1_screen_is_fade_none(void) { return 1; }
int sh1_cutscene_border_state(void) { return 21; /* Shown */ }
void sh1_cutscene_event_fade_cmd(int cmdStart, int fadeOut, int fadeType,
                                 int32_t fadeTimestep) {
    (void)cmdStart; (void)fadeOut; (void)fadeType; (void)fadeTimestep;
}
void vcam_cutscene_end(void) {}
void sh1_cutscene_light_restore(void) {}
void sh1_lens_flare_enable(void) {}
void sh1_lens_flare_disable(void) {}
void sh1_lightning_reset(void) {}
void sh1_lightning_set_dt(double dt) { (void)dt; }
void sh1_lightning_state_set(int s) { (void)s; }
void sh1_lightning_epilogue(int on, int step) { (void)on; (void)step; }
void sh1_lightning_static_on(int on) { (void)on; }
void sh1_lightning_ground_static(int on) { (void)on; }

/* W215 (glassvis): the cutscene glass seams (sh1_glass.c) — the same
 * inert stub form as the smoke family (sh1_dms.c's walk hands for the
 * glassBreak rows; CAFE2 — the glass driver — is not this harness's
 * schedule, and no room is booted so the module's own pane could never
 * bind anyway). The signatures mirror the externs VERBATIM. */
void sh1_glass_cutscene_hold(int overlay) { (void)overlay; }
void sh1_glass_cutscene_break(int overlay, int breakIdx) {
    (void)overlay; (void)breakIdx;
}
void sh1_glass_cutscene_reset(void) {}
void sh1_glass_cutscene_dump_tick(int stall) { (void)stall; }

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: w192_default_spawn_harness FILE.DMS "
                        "[MAX_TICKS]\n");
        return 2;
    }
    int maxTicks = argc > 2 ? atoi(argv[2]) : 8000;
    Sh1DmsPlayer *p = &g_cutPlayer;
    memset(p, 0, sizeof(*p));
    s_spawnLog[0] = 0;
    if (!sh1_dms_load(&p->dms, argv[1])) {
        fprintf(stderr, "harness: DMS load failed: %s\n", argv[1]);
        return 2;
    }
    /* the app's own arm order (cutscene_arm_loaded, sh1_main.c): the
     * player init (rateScaleQ12 = Q12(1.0) — the driver form's rate
     * ladder scales by it; a memset-zero player never advances the
     * timer) THEN the attach */
    sh1_dms_player_init(p, 1.0);
    sh1_dms_driver_attach(p);
    /* the walk form marker (the gate discriminates the two forms) */
    printf("WALK %s semC=%d driver=%s\n", argv[1], p->semC ? 1 : 0,
           p->driver ? p->driver->dmsName : "-");
    int prev = p->semStep;
    int endedOnce = 0;
    for (int tick = 1; tick <= maxTicks; tick++) {
        sh1_dms_player_step(p, 1.0 / 30.0);
        if (p->semStep != prev) {
            printf("STEP %d %d -> %d\n", tick, prev, p->semStep);
            prev = p->semStep;
        }
        if (p->ended && !endedOnce) {
            printf("END %d\n", tick);
            endedOnce = 1;
            /* the PAST-END PROBE (the V2 fleet's law): keep ticking —
             * the engine's SysWork_StateSetNext(Gameplay) ends the
             * event FOR GOOD, so NOTHING may fire again after the END
             * tick (the est-4/6 skip double-spawn class the gate pins).
             * The recorder + the SPAWNCOUNT below see every fire. */
        }
    }
    if (!endedOnce) {
        printf("STALL %d (semStep %d, drvPhase %d)\n", maxTicks,
               p->semStep, p->drvPhase);
        return 1;
    }
    /* the post-END bookkeeping: the slot the default clause's spawn
     * took (the engine's first-free-slot law, spawn.c:79-101) */
    printf("SLOT0 %s\n", p->semSlots[0][0] ? p->semSlots[0] : "(empty)");
    /* the SLOT CENSUS (the no-duplicate probe): every non-empty slot —
     * a double fire would land the SAME actor in a SECOND slot */
    for (int n = 0; n < SH1_DMS_SEM_SLOTS; n++)
        if (p->semSlots[n][0])
            printf("SLOTLIVE %d %s\n", n, p->semSlots[n]);
    printf("SPAWNLOG\n%s", s_spawnLog);
    {
        int n = 0;
        const char *c = s_spawnLog;
        while ((c = strstr(c, "SPAWN "))) { n++; c += 6; }
        printf("SPAWNCOUNT %d\n", n);
    }
    return 0;
}

/* W197 (vfxwire): the cutscene smoke seams (sh1_smoke.c) — the inert
 * stub form (the smoke rows' own driver — AMUSE1 — is not this
 * harness's schedule). */
void sh1_smoke_cutscene_hold(void) {}
void sh1_smoke_cutscene_stage(int overlay, int stage,
                              int32_t x, int32_t y, int32_t z) {
    (void)overlay; (void)stage; (void)x; (void)y; (void)z;
}
