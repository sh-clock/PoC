/* ==================================================================== */
/* w221_update_gates_harness.c — the g_Cutscene_Update* feed-gate        */
/* consumer-law harness (the real src/sh1_dms.c, unity-included).        */
/*                                                                       */
/*   `w221_update_gates_harness FILE.DMS [NTICKS]`                       */
/*                                                                       */
/* Proves the C consumer law on a LOADED player:                         */
/*   BOOT   — sh1_dms_driver_attach fires the chain's case-0 boot batch  */
/*            (map7_s03_3.c:5277-5287): semUpdateArmed=1 and the flags  */
/*            = the engine's post-batch word (all gated stems closed,   */
/*            NU open; HERO untouched by the batch = open; the 4 high   */
/*            unused bits stay set — harmless).                          */
/*   FEED   — sh1_dms_actor_feed_enabled answers per DMS entry: every   */
/*            gated stem (HERO/SIBY/.../NU) follows its bit; any other  */
/*            entry name is ungated -> 1.                                */
/*   UNARMED— armed=0 -> every entry feeds (the non-endings law).        */
/*   WALK   — (optional NTICKS) the walk runs NTICKS ticks without      */
/*            disturbing the boot word (no per-driver row fires before  */
/*            the segment fns' own steps).                               */
/*                                                                       */
/* W222: the include list is the w231_last4_epilogue_harness.c one       */
/* (the w181 list this was drafted from predates the lightning/lens_     */
/* flare/raster/ufo modules sh1_dms.c now consumes) + the w231_sfx_      */
/* falloff keyframe stub.                                                */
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
#include "sh1_ufo.c"
/* the lightning module's own unity chain (the w231 law) — raster
 * BEFORE lens_flare BEFORE lightning, all BEFORE sh1_dms.c. */
#include "sh1_raster.c"
#include "sh1_lens_flare.c"
#include "sh1_lightning.c"
#include "sh1_dms.c"

/* W205: the 9444 controller-seed stub (the no-sh1_anm.c link law) */
void sh1_anm_chara_spawn_seed(const char *charaName,
                              const char *controllerName, int stateStep) {
    (void)charaName; (void)controllerName; (void)stateStep;
}

/* ---- the sh1_main.c accessors (sh1_main.c is NOT included here) ------- */
const char *sh1_main_glb_dir(void) { return ""; }
int sh1_log_verbose(void) { return 0; }

/* ---- the sh1_anm.c animation surface (the DMS component's consumers) -- */
void sh1_anm_npc_set_status(const char *charaName, int packedStatus) {
    (void)charaName; (void)packedStatus;
}
const char *sh1_anm_dms_chara_name(const char *dmsName) { return dmsName; }
/* the lightning module's host-data seams (sh1_lightning.c's tick_sim
 * consumes them — the w228 harness stubs; no staged charas headless) */
int sh1_chara_inst_list(int maxOut, int32_t posQ12[][3], int *charaIds) {
    (void)maxOut; (void)posQ12; (void)charaIds; return 0;
}
int sh1_anm_player_bone_world(int boneIdx, int32_t outR[9], int32_t outT[3]) {
    (void)boneIdx; (void)outR; (void)outT; return 0;
}
/* W227: the boot-visibility pass's seam (sh1_anm.c:6060 — inert here) */
int sh1_anm_chara_spawn_pending_boot(const char *const *keep, int nKeep) {
    (void)keep; (void)nKeep; return 0;
}
void sh1_anm_player_set_visible(int set) { (void)set; }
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
int sh1_anm_chara_anim_file_swap(const char *a, const char *b) {
    (void)a; (void)b; return 0;
}
void sh1_anm_npc_status_decrement(const char *charaName) {
    (void)charaName;
}
/* W222 (the w231_sfx_falloff_harness.c law): the W190 animlock rows call
 * sh1_anm_player_keyframe() (the keyframeIdx gate) — stubbed headless. */
int sh1_anm_player_keyframe(void) { return 0; }

/* ---- the walk's later-component seams (sh1_vcam.c /
 * ---- sh1_playback_selfview.c — NOT in this TU) ------------------------ */
void vcam_cutscene_end(void) {}
void sh1_vcam_change_projection_value(int32_t v) { (void)v; }
void sh1_cutscene_light_restore(void) {}
void sh1_cutscene_light_fixed_pose(const int32_t posQ12[3],
                                   const int32_t rotQ12[3], int hasRot) {
    (void)posQ12; (void)rotQ12; (void)hasRot;
}

/* W179/W197/W181/W215: the fire/smoke/blood/glass seams (sh1_fire.c,
 * sh1_smoke.c, sh1_blood.c, sh1_glass.c — the w156 inert stubs). */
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
void sh1_glass_cutscene_hold(int overlay) { (void)overlay; }
void sh1_glass_cutscene_break(int overlay, int breakIdx) {
    (void)overlay; (void)breakIdx;
}
void sh1_glass_cutscene_reset(void) {}
void sh1_glass_cutscene_dump_tick(int stall) { (void)stall; }

static const char *const kStems[12] = {
    "HERO", "SIBY", "DARI", "ARSI", "KAU", "MAR",
    "BAR",  "LITL", "BOS",  "BIN",  "BABY", "NU",
};

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: %s FILE.DMS [NTICKS]\n", argv[0]);
        return 2;
    }
    Sh1DmsPlayer p;
    memset(&p, 0, sizeof(p));
    if (!sh1_dms_load(&p.dms, argv[1])) {
        fprintf(stderr, "load failed: %s\n", argv[1]);
        return 2;
    }
    sh1_dms_player_init(&p, 1.0);
    sh1_dms_driver_attach(&p);
    /* BOOT: the chain's case-0 batch fired at the attach. Expected word:
     * 0xFFFF (the attach clear) with bits 1..10 cleared (SIBY..BABY =
     * false), bit 11 set (NU = true); HERO (bit 0) untouched = open;
     * bits 12..15 unused = set. => 0xF801. */
    printf("BOOT armed=%d flags=0x%04X\n", p.semUpdateArmed, p.semUpdateFlags);
    if (!p.semUpdateArmed) { printf("FAIL boot: not armed\n"); return 1; }
    if (p.semUpdateFlags != 0xF801u) {
        printf("FAIL boot: flags 0x%04X != 0xF801\n", p.semUpdateFlags);
        return 1;
    }
    /* FEED: every gated stem follows its bit (all closed except NU and
     * the untouched HERO); ungated names feed unconditionally. */
    for (int i = 0; i < p.dms.charaCount; i++) {
        char nm[5] = { 0 };
        strncat(nm, p.dms.charas[i].name, 4);
        int gated = 0, expect = 1;
        for (int s = 0; s < 12; s++)
            if (!strcmp(nm, kStems[s])) { gated = 1; break; }
        if (gated) {
            int bit = 0;
            for (int s = 0; s < 12; s++)
                if (!strcmp(nm, kStems[s])) bit = s;
            expect = (p.semUpdateFlags >> bit) & 1;
        }
        int got = sh1_dms_actor_feed_enabled(&p, i);
        printf("FEED %s %d (expect %d)\n", nm, got, expect);
        if (got != expect) {
            printf("FAIL feed: %s got %d expect %d\n", nm, got, expect);
            return 1;
        }
    }
    /* the per-bit flip law: close/open HERO and re-read */
    p.semUpdateFlags &= ~(uint16_t)(1u << 0);
    {
        int heroIdx = -1;
        for (int i = 0; i < p.dms.charaCount; i++) {
            char nm[5] = { 0 };
            strncat(nm, p.dms.charas[i].name, 4);
            if (!strcmp(nm, "HERO")) heroIdx = i;
        }
        if (heroIdx >= 0) {
            if (sh1_dms_actor_feed_enabled(&p, heroIdx)) {
                printf("FAIL flip: HERO still feeding after the clear\n");
                return 1;
            }
            printf("FLIP HERO closed OK\n");
        }
        p.semUpdateFlags |= (uint16_t)(1u << 0);
    }
    /* UNARMED: armed=0 -> every entry feeds (the non-endings law) */
    p.semUpdateArmed = 0;
    p.semUpdateFlags = 0;
    for (int i = 0; i < p.dms.charaCount; i++)
        if (!sh1_dms_actor_feed_enabled(&p, i)) {
            printf("FAIL unarmed: entry %d frozen while unarmed\n", i);
            return 1;
        }
    printf("UNARMED all feed OK\n");
    /* WALK (optional): NTICKS ticks leave the boot word intact */
    if (argc >= 3) {
        int n = atoi(argv[2]);
        p.semUpdateArmed = 1;
        p.semUpdateFlags = 0xF801u;
        for (int t = 0; t < n; t++)
            sh1_dms_player_step(&p, 1.0 / 60.24);
        printf("WALK ticks=%d step=%d flags=0x%04X armed=%d\n",
               n, p.semStep, p.semUpdateFlags, p.semUpdateArmed);
    }
    printf("OK\n");
    return 0;
}
