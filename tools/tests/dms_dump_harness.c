/* ==================================================================== */
/* dms_dump_harness.c — the per-DMS-FILE dump harness (W155 audit).       */
/*                                                                        */
/* Compiles the REAL src/sh1_dms.c (unity-included in the same component  */
/* order as src/fog_poc.c, through sh1_dms.c) and drives its own static   */
/* sampling pipeline — sh1_dms_parse_buf + sh1_dms_dump_csv — directly,   */
/* so any .DMS can be dumped WITHOUT the authored-room GLB corpus (which  */
/* fog_poc's --cutscene path needs to boot a room first).                 */
/*                                                                        */
/* Only the seams sh1_dms.c externs that live in the LATER components     */
/* (sh1_main.c's accessors, sh1_anm.c's animation surface) are stubbed;   */
/* the DMS parse + the whole dms.c:54-323 sampling pipeline are the       */
/* shipped code, unmodified.                                              */
/*                                                                        */
/* The compile emits a handful of "'X' used but never defined" warnings   */
/* for static forward declarations in the EARLY components (sh1_scene.c,  */
/* sh1_sh1x_ot.c, sh1_env.c, sh1_billboard.c, sh1_rain.c) whose bodies     */
/* live in the LATER components the unity TU (src/fog_poc.c) includes but  */
/* this harness does not.  Those statics are never called on this path;    */
/* the warnings are the component-boundary artifact of compiling a prefix  */
/* of the unity include list, not a defect in either.                      */
/*                                                                        */
/* The cutscene CONSUMER does not sample at integer frames — it feeds     */
/* p->timerQ12, which advances per TICK (Event_CutsceneTimerAdvance,      */
/* ~60 Hz), i.e. SUB-FRAME times.  Set FOGPOC_DMS_SUBFRAME=1 to emit the  */
/* half-frame rows (t = frame*4096 + 2048) instead of the integer ones;   */
/* tools/tests/dms_corpus_crosscheck.py validates either set against the  */
/* independent Python re-implementation of dms.c:54-323.                 */
/*                                                                        */
/* usage: dms_dump_harness OUTDIR FILE.DMS...                             */
/*        writes OUTDIR/<BASE>.csv in the exact --cutscene-dump format    */
/*        that tools/tests/dms_crosscheck.py reads.                       */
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
/* W233 tier repair: sh1_dms.c's W171 lens-flare inhibit fire
 * (sem_lensflare_apply, sh1_dms.c:8461-8463) calls the lens_flare.c
 * twins; this harness does not include sh1_lens_flare.c, so the inert
 * stubs stand in (the dump never renders — no flare state to inhibit;
 * the #1258 seam law). */
void sh1_lens_flare_disable(void) {}
void sh1_lens_flare_enable(void) {}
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
void sh1_anm_player_set_unlocked(int set) { (void)set; }
int sh1_anm_npc_playback_end(const char *charaName) { (void)charaName; return 0; }
int sh1_anm_npc_rebind(const char *from, const char *to) {
    (void)from; (void)to; return 0;
}
void sh1_chara_bind_dms(const Sh1Dms *dms) { (void)dms; }
int sh1_anm_chara_slot_spawn(const char *chara) { (void)chara; return 0; }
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
/* W159 (c16d4dc8) grew sh1_dms.c:8083's despawn question onto the
 * draw path — the harness predates it; inert here exactly like the
 * stubs above (no room is ever booted, nothing despawns). */
int sh1_anm_chara_is_despawned(const char *charaName) {
    (void)charaName; return 0;
}
/* W181 (the #867/#869 union on main): the chara-transparency + fire
 * module API grew onto sh1_dms.c (the registered-model state + the
 * fireStart/fireKill rows; the init path's sh1_dms_chara_init_transparents
 * is the link break the union missed — the harness predates the merges).
 * The same stub form as the W179 harnesses (w161_animflag_fire_harness.c);
 * inert here exactly like the despawn stub above (no room is booted, the
 * sem rows never run — the harness only parses and dumps). */
void sh1_anm_chara_transparent_set(const char *charaName, int state) {
    (void)charaName; (void)state;
}
void sh1_anm_chara_blend_mode_set(const char *charaName, int abr) {
    (void)charaName; (void)abr;
}
void sh1_anm_transparent_clear(void) {}
void sh1_fire_cutscene_start(int cfgOverlay, int mode) {
    (void)cfgOverlay; (void)mode;
}
void sh1_fire_kill(void) {}

/* W183 rebase (the blood family seam): sh1_dms.c's sem_blood_* walk
 * hands call the sh1_blood.c pending-request API (the unity include
 * order: sh1_dms.c precedes sh1_blood.c, and the harness includes
 * neither sh1_blood.c nor sh1_main.c's boot). Inert here exactly like
 * the stubs above: no room is booted, the sem rows never run (the
 * harness only parses and dumps). */
void sh1_blood_cutscene_splash(int32_t px, int32_t py, int32_t pz,
                               int size, int type,
                               int charaId, int charaNpcIdx,
                               int32_t cx, int32_t cy, int32_t cz) {
    (void)px; (void)py; (void)pz; (void)size; (void)type;
    (void)charaId; (void)charaNpcIdx; (void)cx; (void)cy; (void)cz;
}
void sh1_blood_cutscene_pool(int32_t px, int32_t py, int32_t pz,
                             int32_t radius, int32_t colorArg,
                             int32_t growthArg) {
    (void)px; (void)py; (void)pz; (void)radius;
    (void)colorArg; (void)growthArg;
}
void sh1_blood_cutscene_clear(int filtered) { (void)filtered; }
void sh1_blood_emitter_follow(int npcIdx, int32_t x, int32_t y, int32_t z) {
    (void)npcIdx; (void)x; (void)y; (void)z;
}

/* NOTE: the sh1_audio_* seams the DMS driver fires are already defined by
 * sh1_audio.c (included above) — no stub needed.  They are inert here
 * because the harness never boots a room, so no cutscene driver runs. */

/* ---- the SUB-FRAME dump (the consumer's actual sample times) ---------
 * sh1_dms_dump_csv samples at integer frames only.  The live consumer
 * feeds p->timerQ12 (a per-TICK time, ~60 Hz), so the half-frame rows are
 * what the render path actually consumes.  These samplers are static in
 * sh1_dms.c, but this TU #includes it, so they are in scope here.  The
 * row format is byte-identical to sh1_dms_dump_csv's so one cross-check
 * validates both sets. */
static int subframe_dump_csv(const Sh1Dms *d, const char *path) {
    FILE *fp = fopen(path, "w");
    if (!fp) return 0;
    fprintf(fp, "# DMS %s — %d segments, %d playback frames (%.2f s @30), "
            "origin (%.2f,%.2f,%.2f) m engine Y-down (SUBFRAME)\n",
            d->path, d->segCount, d->totalFrames, d->totalFrames / 30.0,
            d->origin[0] / 256.0, d->origin[1] / 256.0, d->origin[2] / 256.0);
    fprintf(fp, "frame,time_s,cam_px,cam_py,cam_pz,cam_lx,cam_ly,cam_lz,"
                "projDist,fovDeg,actor,ax,ay,az,arx_deg,ary_deg,arz_deg\n");
    for (int32_t frame = 0; frame < d->totalFrames; frame++) {
        int32_t t = DMS_Q12(frame) + 2048;   /* the half-frame time */
        int32_t pos[3], look[3];
        int32_t proj = dms_camera_targets_get(pos, look, t, d);
        for (int a = 0; a < d->charaCount; a++) {
            int32_t cp[3], cr[3];
            dms_character_transform_get_by_idx(cp, cr, a, t, d);
            fprintf(fp, "%d,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%d,%.4f,%s,"
                        "%.6f,%.6f,%.6f,%.4f,%.4f,%.4f\n",
                    frame, (frame + 0.5) / 30.0,
                    pos[0] / 4096.0, pos[1] / 4096.0, pos[2] / 4096.0,
                    look[0] / 4096.0, look[1] / 4096.0, look[2] / 4096.0,
                    proj,
                    proj > 0 ? 2.0 * atan(112.0 / (double)proj) * 180.0 / M_PI
                             : 53.1301,
                    d->charas[a].name,
                    cp[0] / 4096.0, cp[1] / 4096.0, cp[2] / 4096.0,
                    cr[0] * 360.0 / 4096.0, cr[1] * 360.0 / 4096.0,
                    cr[2] * 360.0 / 4096.0);
        }
    }
    fclose(fp);
    return 1;
}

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
    if (argc < 3) {
        fprintf(stderr, "usage: %s OUTDIR FILE.DMS...\n", argv[0]);
        return 2;
    }
    const char *outdir = argv[1];
    int ok = 0, bad = 0;
    for (int a = 2; a < argc; a++) {
        const char *path = argv[a];
        FILE *f = fopen(path, "rb");
        if (!f) { fprintf(stderr, "cannot open %s\n", path); bad++; continue; }
        fseek(f, 0, SEEK_END);
        long sz = ftell(f);
        fseek(f, 0, SEEK_SET);
        uint8_t *buf = (uint8_t *)malloc(sz > 0 ? (size_t)sz : 1);
        if (!buf || fread(buf, 1, (size_t)sz, f) != (size_t)sz) {
            fprintf(stderr, "short read %s\n", path);
            fclose(f); free(buf); bad++; continue;
        }
        fclose(f);
        Sh1Dms d;
        if (!sh1_dms_parse_buf(&d, buf, (size_t)sz, path)) { bad++; continue; }
        char out[700];
        const char *base = strrchr(path, '/');
        base = base ? base + 1 : path;
        snprintf(out, sizeof(out), "%s/%s", outdir, base);
        char *dot = strrchr(out, '.');
        if (dot) *dot = 0;
        size_t n = strlen(out);
        snprintf(out + n, sizeof(out) - n, ".csv");
        int wrote = getenv("FOGPOC_DMS_SUBFRAME")
                  ? subframe_dump_csv(&d, out)
                  : sh1_dms_dump_csv(&d, out);
        if (wrote) ok++; else bad++;
        sh1_dms_free(&d);
    }
    fprintf(stderr, "dms_dump_harness: %d dumped, %d failed\n", ok, bad);
    return bad ? 1 : 0;
}

/* W197 (vfxwire): the cutscene smoke seams (sh1_smoke.c) — the inert
 * stub form (the smoke rows' own driver — AMUSE1 — is not this
 * harness's schedule). */
void sh1_smoke_cutscene_hold(void) {}
void sh1_smoke_cutscene_stage(int overlay, int stage,
                              int32_t x, int32_t y, int32_t z) {
    (void)overlay; (void)stage; (void)x; (void)y; (void)z;
}
