/* w179_fire_module_harness.c — the W179 (AQRM fire audit) MODULE-LAW unit
 * gate (the lightning_family_test.c pattern: #includes the port's real
 * component TUs so the actual fire machine runs — sh1_scene.c supplies the
 * sh_sin_q12/sh_cos_q12 statics the module shares with the unity build).
 *
 * PROVES the W178-V4 §2 minimal-fix spec's unit law, verbatim:
 *  [T1] HOLD — sh1_fire_cutscene_hold + fire_reset (the armed session's
 *       boot): every one of the 450 slots FREE, 0 live (the engine's
 *       all-zero buffer under a clear D_800C4414 bit 0 — the MAP4_S01
 *       room NEVER lights the family itself; map4_s01_2.c has exactly ONE
 *       sharedFunc_800CAAD0_1_s05 call, the driver's case 0 at :847).
 *  [T2] LIT — sh1_fire_cutscene_start(2, 3) + the sync's head consume:
 *       cfg.field_1 == 3 (the engine's OWN mode write, map4_s01_2.c:828),
 *       field_10 == 4096 (the emitter start's non-zero-mode law,
 *       fire.c:56-58), exactly 250 dormant slots (field_C = 0xFA spawns,
 *       fire.c:62-72), 0 live at the lit tick.
 *  [T3] BURN-DOWN — mode 3 ticks: field_10 ramps DOWN by
 *       ((dt*field_2)>>5) per tick to 0 (env_effects.c:460-463) and the
 *       Rng(0,4095) > field_10 respawn gate opens as it falls
 *       (env_effects.c:464-473): live flames appear and grow.
 *  [T4] KILL — sh1_fire_kill + one sync: every slot state 0, 0 live
 *       (map4_s01_2.c:936-939); further ticks stay 0 (free slots never
 *       respawn under any mode — the post-kill inert family).
 *  [T5] the cfg binding — a fireStart row for ANOTHER room's config
 *       (cfg 0 = MAP1_S05) on the overlay-2 family is the honest no-op
 *       (the engine's driver writes ITS OWN room's table).
 *  [T6] the stand-in kept — WITHOUT the hold, fire_reset boots the
 *       documented sustained stand-in (mode 0, a developed fire at frame
 *       0 — sh1_fire.c's boot note): live > 0 at t=0.
 *
 * Build: cc -O2 -std=c99 -Isrc -o /tmp/w179_fire_module \
 *          tools/tests/w179_fire_module_harness.c -lm
 * Run:   /tmp/w179_fire_module    (exit 0 = PASS)
 */
/* the component prefix FIRST (the w156 harness law: sh1_platform.c's
 * own _POSIX_C_SOURCE must lead before any glibc header is pulled in) */
#include "sh1_platform.c"
#include "sh1_perf.c"
#include "sh1_json.c"
#include "sh1_inflate.c"
#include "sh1_math.c"
#include "sh1_scene.c"
/* W233 harness seam: the fire module's live projection source lives in
 * sh1_vcam.c (sh1_vcam_cutscene_projection — the vcWork.geom_screen_dist
 * carrier the engine's gte_ReadGeomScreen reads, env_effects.c:410);
 * this harness does not include the vcam runtime, so the stub stands in
 * (return 0 = the never-booted camera runtime; fire_frame_begin falls
 * back to FIRE_GEOM_SCREEN 224, the engine's own vcStartCameraSystem
 * invariant, vc_main.c:99 — the same seam law as the stubs above). The
 * call counter is T7's probe: the read must happen every tick. */
int g_w233projCalls = 0;
int32_t sh1_vcam_cutscene_projection(void) { g_w233projCalls++; return 0; }
#include "sh1_fire.c"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <stdarg.h>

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

static int live_count(const Fire *F) {
    int n = 0;
    for (int i = 0; i < F->count; i++)
        if (F->p[i].state >= 8 && F->p[i].state <= 11) n++;
    return n;
}
static int dormant_count(const Fire *F) {
    int n = 0;
    for (int i = 0; i < F->count; i++)
        if (F->p[i].state == 12) n++;
    return n;
}
static int free_count(const Fire *F) {
    int n = 0;
    for (int i = 0; i < F->count; i++)
        if (F->p[i].state == 0) n++;
    return n;
}

int main(void) {
    printf("W179 fire module law — the AQRM cutscene lit/kill "
           "(map4_s01_2.c:828-847 / :936-939 / :1062-1065)\n");

    /* ---- T0: the no-hold stand-in kept (the plain room render) --------
     * FIRST — the hold is a one-way latch for the armed session (the
     * port has no room switch: a plain boot never sets it, and the
     * disarm keeps the post-cutscene no-fire law), so the stand-in is
     * proven in the hold-free state before T1 arms it. */
    Fire G;
    fire_init(&G, 2);                 /* NO hold: the plain room render */
    if (live_count(&G) > 0)
        ok("T0 stand-in: the plain no-cutscene room still boots the "
           "sustained stand-in (%d live at frame 0)", live_count(&G));
    else
        bad("T0 stand-in: the plain room render lost its standing fire");

    /* ---- T1: the armed-session HOLD (no standing fire) ---------------- */
    Fire F;
    sh1_fire_cutscene_hold();
    fire_init(&F, 2);
    if (F.count == 450 && free_count(&F) == 450 && live_count(&F) == 0)
        ok("T1 hold: the armed MAP4_S01 session boots all-free, 0 live "
           "(the engine's clear D_800C4414 bit 0 + all-zero buffer)");
    else
        bad("T1 hold: the armed session booted a standing fire "
            "(the defect the fix removes)");

    /* ---- T2: the case-0 LIT (mode 3 + the emitter start) --------------- */
    sh1_fire_cutscene_start(2, 3);
    fire_sync_live(&F, 0.0);          /* the sync head consumes the row */
    if (F.cfg.field_1 == 3)
        ok("T2 lit: cfg.field_1 == 3 (the engine's own mode write, "
           "map4_s01_2.c:828)");
    else
        bad("T2 lit: cfg.field_1 != 3");
    if (F.cfg.field_10 == 4096)
        ok("T2 lit: field_10 == Q12(1.0) (the emitter start's non-zero-"
           "mode law, fire.c:56-58)");
    else
        bad("T2 lit: field_10 != 4096 at the lit");
    if (dormant_count(&F) == 250 && live_count(&F) == 0)
        ok("T2 lit: exactly 250 dormant (field_C = 0xFA spawns, "
           "fire.c:62-72), 0 live at the lit tick");
    else
        bad("T2 lit: the emitter start armed the wrong slot set");

    /* ---- T3: the mode-3 burn-down -------------------------------------- */
    int live1 = 0;
    fire_sync_live(&F, 1.0 / 30.0);   /* one 30 Hz tick */
    live1 = live_count(&F);
    for (int i = 2; i <= 600; i++)    /* 20 s of ticks: field_10 -> 0 */
        fire_sync_live(&F, i / 30.0);
    if (F.cfg.field_10 == 0)
        ok("T3 burn-down: field_10 ramped to 0 (((dt*field_2)>>5)/tick, "
           "env_effects.c:460-463)");
    else
        bad("T3 burn-down: field_10 never reached 0");
    if (live_count(&F) > live1 && live_count(&F) > 0)
        ok("T3 burn-down: the Rng(0,4095) > field_10 gate opened as the "
           "ramp fell (env_effects.c:464-473) — %d live at t=20 s vs %d "
           "at t=1 tick", live_count(&F), live1);
    else
        bad("T3 burn-down: no flames spawned under the mode-3 gate");

    /* ---- T4: the case-9 KILL (the all-slot clear) ---------------------- */
    sh1_fire_kill();
    fire_sync_live(&F, 601.0 / 30.0);  /* the next tick consumes + runs */
    if (free_count(&F) == 450 && live_count(&F) == 0 && dormant_count(&F) == 0)
        ok("T4 kill: all 450 slots free, 0 live in ONE tick "
           "(map4_s01_2.c:936-939)");
    else
        bad("T4 kill: the all-slot clear left live/dormant slots");
    for (int i = 602; i <= 660; i++)
        fire_sync_live(&F, i / 30.0);
    if (live_count(&F) == 0)
        ok("T4 kill: the post-kill family stays inert (free slots never "
           "respawn under any mode)");
    else
        bad("T4 kill: the killed fire respawned");

    /* ---- T5: the cfg binding (another room's row = the no-op) ---------- */
    int liveBefore = live_count(&F);
    sh1_fire_cutscene_start(0, 3);    /* MAP1_S05's row on the MAP4_S01 family */
    fire_sync_live(&F, 661.0 / 30.0);
    if (F.cfg.field_1 == 3 && live_count(&F) == liveBefore &&
        free_count(&F) == 450)
        ok("T5 binding: a foreign-cfg fireStart row is the honest no-op "
           "(the driver writes ITS OWN room's table)");
    else
        bad("T5 binding: a foreign-cfg row mutated the family");

    /* ---- T6: (moved to T0 above — the hold-free stand-in proof) ------ */

    /* ---- T7: the W233 live-projection seam --------------------------------
     * The size scratch must read the LIVE carrier per tick (env_effects.c:410
     * gte_ReadGeomScreen — never the 224 constant), with the FIRE_GEOM_SCREEN
     * fallback for the unbooted carrier (the engine's vcStartCameraSystem
     * invariant, vc_main.c:99). This harness's stub counts the calls: the
     * read must happen EVERY tick, and the fallback must land the exact
     * plain-room arithmetic (field_6 * 2 * 224, env_effects.c:426). */
    {
        Fire G;
        int calls0 = g_w233projCalls;
        fire_init(&G, 2);              /* MAP4_S01: field_6 = 0x14 = 20 */
        fire_tick(&G, FIRE_TS30);
        if (g_w233projCalls > calls0 && G.s2C == 224 &&
            G.sD8 == (int32_t)G.cfg.field_6 * (2 * 224))
            ok("T7 W233 projection seam: the carrier read EVERY tick "
               "(%d calls), the unbooted fallback s2C == 224, sD8 == "
               "field_6*2*224 == %d",
               g_w233projCalls - calls0, (int32_t)G.cfg.field_6 * (2 * 224));
        else
            bad("T7 W233 projection seam: calls %d->%d, s2C == %d (want 224), "
                "sD8 == %d (want %d)", calls0, g_w233projCalls, G.s2C,
                G.sD8, (int32_t)G.cfg.field_6 * (2 * 224));
    }

    printf("\n");
    if (fails) {
        printf("W179 FIRE MODULE GATE: %d FAILURE(S)\n", fails);
        return 1;
    }
    printf("W179 FIRE MODULE GATE: ALL PASS\n");
    return 0;
}
