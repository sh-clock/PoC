/* ==================================================================== */
/* w156_counter_walk_harness.c — the W156-D semantics-walk harness.       */
/*                                                                        */
/* Compiles the REAL src/sh1_dms.c (the same component prefix as          */
/* dms_dump_harness.c) and drives the REAL sh1_dms_player_step walk on a  */
/* loose .DMS — no authored-room GLB corpus needed (the live --cutscene   */
/* boot requires a room; the walk itself does not).  The harness prints   */
/* one line per step TRANSITION:                                          */
/*                                                                        */
/*   STEP <tick> <from> -> <to>                                           */
/*   END <tick>                                                           */
/*                                                                        */
/* The gate (tools/tests/w156_counter_walk_test.py) asserts the counter   */
/* laws: HSPTL2 8 -> 9 fires exactly the guard's Q12(2.0f) after step 8   */
/* is entered (map3_s06_2.c:224-231), UFO5 10 -> 11 fires exactly         */
/* Q12(8.0f) after step 10 (map6_s02_2.c:514-521, the flags-FALSE else    */
/* branch), and the flag-TRUE branch (10 -> 12) NEVER fires (the headless */
/* flags-FALSE default).                                                  */
/*                                                                        */
/* usage: w156_counter_walk_harness FILE.DMS [MAX_TICKS]                  */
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
/* W204: the W199 UFO family (2506fc0) gave sh1_dms.c's sem_ufo_tick real
 * calls into the UFO module — sh1_ufo_cutscene_arm/spawn/emitter_get/
 * emitter_set/skip (the extern surface at sh1_dms.c:866-876, the call
 * sites :5619 + :7674-7831). The harness linked before W199 only because
 * nothing in the walk referenced the module; since, BOTH gates that build
 * this harness (w156_counter_walk_test.py + cutscene_fire_rows_test.py's
 * E section) die at ld: undefined reference to `sh1_ufo_cutscene_*'.
 * The harness's law is "compile the REAL src/ files" — the UFO module is
 * now part of the real walk (UFO5's own counter law, the header's second
 * pinned case), so it joins the include list, not the stub list. */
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

/* W208 (w156-dedup): this block is DELETED — the stub family
 * double-landed on main (the #1083 W205 merge + the #1116 W212 merge
 * each added its own set further down: the recording pair at the
 * sem_setstate seam + the lightcon seam stub), and the three
 * redefinitions broke this harness's compile outright. The surviving
 * set lives further down this file: the W212 recording form
 * (set_unlock prints NPCANIMLOCK/NPCANIMUNLOCK — the AnimLock-row
 * E2E asserts on it) + the inert lightcon stub. */

/* ---- the sh1_main.c accessors (sh1_main.c is NOT included here) ------- */
const char *sh1_main_glb_dir(void) { return ""; }
int sh1_log_verbose(void) { return 0; }

/* ---- the sh1_anm.c animation surface (the DMS component's consumers) -- */
void sh1_anm_npc_set_status(const char *charaName, int packedStatus) {
    (void)charaName; (void)packedStatus;
}
/* W155 (the animFlags draw gate) — the harness does not include sh1_anm.c;
 * the walk fires the visibility rows through these two stubs. */
void sh1_anm_player_set_visible(int set) { (void)set; }
void sh1_anm_npc_set_visible(const char *charaName, int set) {
    (void)charaName; (void)set;
}
/* W159/W160-F6 (#782's despawn + #805's statusInc — same law: the harness
 * does not include sh1_anm.c). */
int sh1_anm_chara_slot_despawn(const char *charaName) {
    (void)charaName; return 0;
}
/* W181 (the #867/#869 union): the whole-model semi-transparency surface —
 * sh1_dms.c's charatransp rows + the MAP7_S02 boot init call these; the
 * harness does not include sh1_anm.c, so the three stubs keep the link
 * (the fire-row walk does not assert their effects). */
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
/* W187 (the #896 table's runtime hook, step 2 of #802): sh1_dms.c's
 * sem_setstate_apply stages the NPC controlState word (Chara_AnimStateSet's
 * own first half, chara_util.c:63) through this call; the harness does not
 * include sh1_anm.c, so the stub keeps the link (the fire-row walk does
 * not assert the anm-sfx gate's fires — w187_npc_animsfx_test.py owns
 * those proofs on the real build). */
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
void sh1_anm_player_set_unlocked(int set) { (void)set; }
int sh1_anm_npc_playback_end(const char *charaName) { (void)charaName; return 0; }
int sh1_anm_npc_rebind(const char *from, const char *to) {
    (void)from; (void)to; return 0;
}
void sh1_chara_bind_dms(const Sh1Dms *dms) { (void)dms; }
int sh1_anm_chara_slot_spawn(const char *chara) { (void)chara; return 0; }
/* W206 (seedadv): the fc48-seed variant + the NPC AnimLock/Unlock seam
 * — sh1_dms.c's sem_setstate_apply/sem_charaarm_fire call the seed form
 * (:838-839) and sem_npcanimlock_fire calls the unlock toggle (:840);
 * the harness does not include sh1_anm.c, so the stubs keep the link.
 * The unlock stub RECORDS (the same law as the W179 fire pair below):
 * NPCANIMLOCK/NPCANIMUNLOCK <chara> — the W212 rows' E2E proof. */
void sh1_anm_npc_set_status_seed(const char *charaName, int packedStatus,
                                 int seedFrom) {
    (void)charaName; (void)packedStatus; (void)seedFrom;
}
void sh1_anm_npc_set_unlock(const char *charaName, int set) {
    printf("NPCANIM%s %s\n", set ? "UNLOCK" : "LOCK", charaName);
}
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

/* ---- the walk's own later-component seams (the live consumer lives in  */
/* sh1_raster.c / sh1_vcam.c / sh1_playback_selfview.c / sh1_lens_flare.c */
/* — this harness holds the walk only, the seams are the inert stubs) ---- */
int sh1_screen_is_fade_finished(void) { return 1; }
int sh1_screen_is_fade_none(void) { return 1; }
int sh1_cutscene_border_state(void) { return 21; /* Shown */ }
void sh1_cutscene_event_fade_cmd(int cmdStart, int fadeOut, int fadeType,
                                 int32_t fadeTimestep) {
    (void)cmdStart; (void)fadeOut; (void)fadeType; (void)fadeTimestep;
}
void vcam_cutscene_end(void) {}
void sh1_cutscene_light_restore(void) {}
/* W206 (lightcon): the fixed-pose light fire's seam — the carrier is
 * sh1_playback_selfview.c's userLight takeover (sh1_dms.c:7665 declares
 * it, the walk's sem_lightset_fire_group + sem_lightorbit_tick call it);
 * this harness holds the walk only, so the stub keeps the link inert
 * (the lightcon gate owns the pose proofs on the real build). */
void sh1_cutscene_light_fixed_pose(const int32_t posQ12[3],
                                   const int32_t rotQ12[3], int hasRot) {
    (void)posQ12; (void)rotQ12; (void)hasRot;
}
void sh1_lens_flare_enable(void) {}
/* W171: the disable half of the same seam (lens_flare.c:36-39) */
void sh1_lens_flare_disable(void) {}
/* W179 (AQRM fire audit): the cutscene fire lit/kill seams (sh1_fire.c —
 * this harness holds the walk only; the stubs RECORD the walk's row
 * firings: FIRESTART cfg=<overlay> mode=<field_1> / FIREKILL, the gate's
 * row-consumer proof — the AQRM part-2 walk lights at case 0 with the
 * engine's OWN mode 3 + cfg 2 and kills at case 9 + the default) */
int g_w179FireStartCfg = -1, g_w179FireStartMode = -1, g_w179FireKills = 0;
void sh1_fire_cutscene_start(int cfgOverlay, int mode) {
    if (g_w179FireStartCfg < 0) {
        g_w179FireStartCfg = cfgOverlay;
        g_w179FireStartMode = mode;
    }
    printf("FIRESTART cfg=%d mode=%d\n", cfgOverlay, mode);
}
void sh1_fire_kill(void) {
    g_w179FireKills++;
    printf("FIREKILL\n");
}
/* W197 (vfxwire): the cutscene smoke seams (sh1_smoke.c — the stubs
 * RECORD the walk's row firings: SMOKESTAGE stage=<n> at=<x,y,z> Q12 /
 * SMOKEHOLD, the same recording law as the fire pair above — the
 * AMUSE1 walk fires stage 0 at case 6, the per-tick stage-2 re-anchors
 * at cases 7/9, stage 1 at case 8, the stage-3 kills at case 10 + the
 * default) */
int g_w197SmokeStages[8] = { -1, -1, -1, -1, -1, -1, -1, -1 };
int g_w197SmokeStageCount = 0;
int g_w197SmokeHold = 0;
void sh1_smoke_cutscene_hold(void) {
    g_w197SmokeHold = 1;
    printf("SMOKEHOLD\n");
}
void sh1_smoke_cutscene_stage(int overlay, int stage,
                              int32_t x, int32_t y, int32_t z) {
    (void)overlay;
    if (g_w197SmokeStageCount < 8)
        g_w197SmokeStages[g_w197SmokeStageCount] = stage;
    g_w197SmokeStageCount++;
    printf("SMOKESTAGE stage=%d at=%d,%d,%d\n", stage, x, y, z);
}
/* W181 (blood audit): the cutscene blood seams (sh1_blood.c — this
 * harness holds the walk only; the stubs RECORD the walk's row
 * firings: BLOODSPLASH size=<n> type=<n> / BLOODPOOL r=<n> c=<n>
 * g=<n> / BLOODCLEAR filtered=<n> / the emitter-follow feed, the same
 * recording law as the fire pair above — the corpus's blood drivers
 * are AMUSE1/LAST3/HP1F03/POOL1, none of them AQRM, so the fire
 * proof's walk stays clean) */
int g_w181BloodSplashes = 0, g_w181BloodPools = 0;
int g_w181BloodClears = 0, g_w181BloodFullClears = 0;
void sh1_blood_cutscene_splash(int32_t px, int32_t py, int32_t pz,
                               int size, int type, int charaId,
                               int charaNpcIdx, int32_t cx, int32_t cy,
                               int32_t cz) {
    (void)px; (void)py; (void)pz; (void)charaId; (void)charaNpcIdx;
    (void)cx; (void)cy; (void)cz;
    g_w181BloodSplashes++;
    printf("BLOODSPLASH size=%d type=%d\n", size, type);
}
void sh1_blood_cutscene_pool(int32_t px, int32_t py, int32_t pz,
                             int32_t radius, int32_t colorArg,
                             int32_t growthArg) {
    (void)px; (void)py; (void)pz;
    g_w181BloodPools++;
    printf("BLOODPOOL r=%d c=%d g=%d\n", radius, colorArg, growthArg);
}
void sh1_blood_cutscene_clear(int filtered) {
    g_w181BloodClears++;
    if (filtered) printf("BLOODCLEAR filtered=1\n");
    else { g_w181BloodFullClears++; printf("BLOODCLEAR filtered=0\n"); }
}
void sh1_blood_emitter_follow(int npcIdx, int32_t x, int32_t y,
                              int32_t z) {
    (void)npcIdx; (void)x; (void)y; (void)z;
}
/* W160-F6's statusDec seam (sh1_anm.h:42 — the harness does not include
 * sh1_anm.c; the base's harness stub list predated the walk's own call,
 * so the link failed on main — the inert stub, same law as the despawn
 * pair above) */
void sh1_anm_npc_status_decrement(const char *charaName) {
    (void)charaName;
}

/* ---- the walk's fx seams (sh1_fx.c / sh1_anm.c later-component defs) -- */
int sh1_anm_chara_anim_file_swap(const char *a, const char *b) {
    (void)a; (void)b; return 0;
}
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
        fprintf(stderr, "usage: w156_counter_walk_harness FILE.DMS [MAX_TICKS] "
                        "[FN_GROUP]\n");
        return 2;
    }
    int maxTicks = argc > 2 ? atoi(argv[2]) : 4000;
    /* W179: the boot fn group (default 0 — the auto-boot driver). The
     * corpus' event-dispatched continuations (AQRM's func_800D3420, the
     * aquarium-door trigger at map_events.c:156) are SEPARATE map events
     * the engine re-enters — the walk never auto-follows into them
     * (sh1_dms.c's disp==1 END law), so the gate walks them from their
     * own group index. */
    int fnGroup = argc > 3 ? atoi(argv[3]) : 0;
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
    /* the walk's compiled-tables route: the attach loaded the compiled
     * rows (sh1_dms_semc_find).  g_cutPlayer is the live consumer's own
     * player — the same struct the tick loop steps. */
    if (fnGroup > 0) {
        if (fnGroup >= p->semFnGroups) {
            fprintf(stderr, "harness: fn group %d out of range (%d groups)\n",
                    fnGroup, p->semFnGroups);
            return 2;
        }
        p->semFnIdx = fnGroup;
        p->semStep = 0;
    }
    int prev = p->semStep;
    printf("STEP 0 0 -> 0\n");
    for (int tick = 1; tick <= maxTicks; tick++) {
        sh1_dms_player_step(p, 1.0 / 30.0);
        if (p->ended) {
            printf("END %d\n", tick);
            break;
        }
        if (p->semStep != prev) {
            printf("STEP %d %d -> %d\n", tick, prev, p->semStep);
            prev = p->semStep;
        }
    }
    if (!p->ended) {
        printf("STALL %d (still at step %d)\n", maxTicks, p->semStep);
        return 1;
    }
    return 0;
}
