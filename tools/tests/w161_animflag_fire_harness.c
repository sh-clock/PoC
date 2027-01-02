/* ==================================================================== */
/* w161_animflag_fire_harness.c — the W161 AnimFlag_Visible FIRE harness. */
/*                                                                        */
/* Compiles the REAL src/sh1_dms.c walk (the w156_counter_walk_harness    */
/* unity pattern) and drives `sh1_dms_player_step` over a LOOSE .DMS —    */
/* no room GLB, no renderer — printing the walk's own CUTTRACE lines      */
/* (FOGPOC_CUTTRACE=1 -> sh1_dms_step_trace).                             */
/*                                                                        */
/* The gate (tools/tests/w161_animflag_numeric_test.py) asserts the W161  */
/* law AT FIRE TIME: LAST3's `Model_AnimFlagsSet(&NPC_CHARA(1).model, 2)` */
/* (map7_s03_3.c:6136, step 0) prints the DRAW-GATE line naming the       */
/* resolved chara — i.e. the NUMERIC form reached the consumer that the   */
/* symbolic-only W155 pattern could never arm.                            */
/*                                                                        */
/* usage: w161_animflag_fire_harness FILE.DMS [MAX_TICKS]                 */
/* build: cc -O1 -std=c99 -I src -o X tools/tests/w161_animflag_fire_harness.c -lm */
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
/* W208 (hallway): the W199 UFO family gave sh1_dms.c's sem_ufo_tick real
 * calls into the UFO module — the same fix w156_counter_walk_harness.c
 * got in W204 (sh1_dms.c's extern surface :866-876, the call sites
 * :5619 + :7674-7831): this harness had died at ld ever since, taking
 * w161_animflag_numeric_test.py's R6 + w179_chara_transparency_test.py's
 * R4 with it. The harness's law is "compile the REAL src/ files" — the
 * UFO module is part of the real walk, so it joins the include list. */
#include "sh1_ufo.c"
/* W231 harness repair: the walk's consumer surface grew on main (the
 * W227 boot-visibility law, b6389b2/#1234, added the first-tick
 * sh1_anm_chara_spawn_pending_boot call) and this harness stopped
 * linking — the stub restores it (return 0 = no instances to hold, the
 * inert pre-pass law; the harness does not model the anm instance
 * table, the same seam law as the stubs above). */
int sh1_anm_chara_spawn_pending_boot(const char *const *keep, int nKeep) {
    (void)keep; (void)nKeep; return 0;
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

/* W205: the 9444 controller-seed stub (the no-sh1_anm.c link law) */
void sh1_anm_chara_spawn_seed(const char *charaName,
                              const char *controllerName, int stateStep) {
    (void)charaName; (void)controllerName; (void)stateStep;
}

/* W205: the cross-module stubs — sh1_dms.c's later-component extern
 * families (the no-sh1_anm.c / no-selfview link law):
 * (b) the W206 seed variants (sh1_anm_npc_set_status_seed / set_unlock,
 *     sh1_dms.c:838-840, defined in sh1_anm.c);
 * (c) the W206 lightcon carrier (sh1_cutscene_light_fixed_pose,
 *     sh1_dms.c:7438, defined in sh1_playback_selfview.c).
 * The signatures mirror the externs VERBATIM; the inert bodies keep this
 * harness's own proof surface untouched.
 * W208 (hallway): the (a) UFO stub family is DELETED — sh1_ufo.c now joins
 * the REAL-src include list above (the harness's own law: compile the
 * REAL src/ files; the module's definitions replace the inert stubs, so
 * keeping both would double-define every symbol). */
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

/* ---- the sh1_anm.c animation surface (the DMS component's consumers) -- */
void sh1_anm_npc_set_status(const char *charaName, int packedStatus) {
    (void)charaName; (void)packedStatus;
}
/* W187 (the #896 table's runtime hook, step 2 of #802): sh1_dms.c's
 * sem_setstate_apply stages the NPC controlState word through this call;
 * this harness does not include sh1_anm.c, so the stub keeps the link
 * (w187_npc_animsfx_test.py owns the real-build proofs). */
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
/* W187: the hero's own anim clock (the harness does not include
 * sh1_anm.c; 0 = no staged player instance — the walk's documented
 * no-chara hold path, never the anim-clock advance) */
int sh1_anm_player_anim_clock_q12(int32_t *outClockQ12,
                                  int *outStatusActiveBit) {
    (void)outClockQ12; (void)outStatusActiveBit; return 0;
}
int sh1_anm_player_playback_end(void) { return 0; }
/* W190: the lock-family recorder — the AnimLock/Unlock fires count
 * (the last value proves the end-state; the sequence the family law). */
int g_w190LockCalls = 0;
int g_w190LockLast = -1;
void sh1_anm_player_set_unlocked(int set) {
    g_w190LockCalls++;
    g_w190LockLast = set;
}
/* W159 (#782's despawn surface — the harness does not include sh1_anm.c) */
int sh1_anm_chara_slot_despawn(const char *charaName) {
    (void)charaName; return 0;
}
int sh1_anm_chara_is_despawned(const char *charaName) {
    (void)charaName; return 0;
}
int sh1_anm_npc_playback_end(const char *charaName) { (void)charaName; return 0; }
/* W160-F6/W174: the status inc/dec rows' consumers (missing since #785 —
 * the harness never linked again; restored with the W179 stubs) */
void sh1_anm_npc_status_increment(const char *charaName) { (void)charaName; }
void sh1_anm_npc_status_decrement(const char *charaName) { (void)charaName; }
int sh1_anm_npc_rebind(const char *from, const char *to) {
    (void)from; (void)to; return 0;
}
void sh1_chara_bind_dms(const Sh1Dms *dms) { (void)dms; }
int sh1_anm_chara_slot_spawn(const char *chara) { (void)chara; return 0; }
/* W196 stub: the #950 position-law seam (PRV-D fixup) */
int sh1_anm_chara_slot_spawn_at(const char *n, int32_t x, int32_t z, int32_t r) { (void)n;(void)x;(void)z;(void)r; return 0; }
/* W187 (the Chara_Spawn payload law — the walk's kind-0 fire + the
 * spawn-pending pass; the harness does not include sh1_anm.c) */
void sh1_anm_chara_spawn_pending(const char *charaName) { (void)charaName; }
void sh1_anm_chara_spawn_place(const char *charaName, int hasPos,
                               int32_t xQ12, int32_t zQ12,
                               int32_t rotYQ312, int stateStep) {
    (void)charaName; (void)hasPos; (void)xQ12; (void)zQ12;
    (void)rotYQ312; (void)stateStep;
}
void sh1_anm_chara_anim_file_restore(void) {}
int sh1_anm_chara_anim_file_swap(const char *a, const char *b) {
    (void)a; (void)b; return 0;
}
/* W208 (hallway): the W206 lightcon/arrows symbols keep their W205 inert
 * stubs above (the (b)/(c) block, sh1_anm.c / sh1_playback_selfview.c stay
 * outside this unity list; the real-build proofs live in
 * w206_lightcon_test.py / w207_arrows_test.py) — this branch only swaps
 * the (a) UFO family from stubs to the REAL sh1_ufo.c include above. */
void sh1_anm_player_set_visible(int set) { (void)set; }
void sh1_anm_npc_set_visible(const char *charaName, int set) {
    (void)charaName; (void)set;
}
/* W179 (chara-transparency — the registered-model state; the harness
 * does not include sh1_anm.c) */
void sh1_anm_chara_transparent_set(const char *charaName, int state) {
    (void)charaName; (void)state;
}
void sh1_anm_chara_blend_mode_set(const char *charaName, int abr) {
    (void)charaName; (void)abr;
}
void sh1_anm_transparent_clear(void) {}
/* W181 (the #867/#869 union): the fire rows' module API — sh1_dms.c's
 * fireStart/fireKill consumers; the harness does not include sh1_fire.c. */
void sh1_fire_cutscene_start(int cfg, int mode) {
    (void)cfg; (void)mode;
}
void sh1_fire_kill(void) {}
/* W181 (the blood audit): the blood rows' module API — sh1_dms.c's
 * bloodSplash/bloodPool/bloodClear consumers; the harness does not
 * include sh1_blood.c (the LAST4 walk carries no blood rows — inert
 * stubs, the same law as the fire pair above). */
void sh1_blood_cutscene_splash(int32_t px, int32_t py, int32_t pz,
                               int size, int type, int charaId,
                               int charaNpcIdx, int32_t cx, int32_t cy,
                               int32_t cz) {
    (void)px; (void)py; (void)pz; (void)size; (void)type;
    (void)charaId; (void)charaNpcIdx; (void)cx; (void)cy; (void)cz;
}
void sh1_blood_cutscene_pool(int32_t px, int32_t py, int32_t pz,
                             int32_t radius, int32_t colorArg,
                             int32_t growthArg) {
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
/* W171: the disable half of the same seam (lens_flare.c:36-39) */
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
        fprintf(stderr, "usage: w161_animflag_fire_harness FILE.DMS [MAX_TICKS]\n");
        return 2;
    }
    int maxTicks = argc > 2 ? atoi(argv[2]) : 4000;
    /* the fire trace prints one [sfxpos] line per fire (FOGPOC_SFXTRACE);
     * the STEP lines carry the transitions for the gate's correlation */
    Sh1DmsPlayer *p = &g_cutPlayer;
    memset(p, 0, sizeof(*p));
    if (!sh1_dms_load(&p->dms, argv[1])) {
        fprintf(stderr, "harness: DMS load failed: %s\n", argv[1]);
        return 2;
    }
    sh1_dms_driver_attach(p);
    if (!p->semC) {
        fprintf(stderr, "harness: no compiled SEMANTICS for %s\n", p->dms.path);
        return 2;
    }
    int prev = p->semStep;
    for (int tick = 1; tick <= maxTicks; tick++) {
        sh1_dms_player_step(p, 1.0 / 30.0);
        if (p->semStep != prev) {
            printf("STEP %d %d -> %d\n", tick, prev, p->semStep);
            prev = p->semStep;
        }
        if (p->ended) {
            printf("END %d\n", tick);
            break;
        }
    }
    if (!p->ended) {
        printf("STALL %d (still at step %d)\n", maxTicks, p->semStep);
        return 1;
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
