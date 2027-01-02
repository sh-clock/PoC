/* w233_envfx_residue_harness.c — the W233 ENVFX families 1-3 MODULE-LAW
 * unit gate (the w179_fire_module_harness.c pattern: #includes the port's
 * real component TUs so the actual blood machine runs).
 *
 * Proves the env_effects.c residue families, verbatim:
 *  [T1] the DEATH-SPRAY count law (func_800622B8, env_effects.c:1820):
 *       the per-animStatus particle count is the D_800AE5CC delta —
 *       animStatus 0 -> 1, 1 -> 3, 3 -> 6, 7 -> 2 — and the flat-floor
 *       stand-in keeps every spawned slot alive.
 *  [T2] the fixed-seed RNG stream: the spawn's exact draw order (2 raw
 *       Rand16 scatter draws, then on survivors only — one Rand16 radius
 *       jitter, Rng(4,7) the sheet row + shrink bit, Rng(0,8191) the
 *       age) printed per slot for the python gate's independent stream
 *       replication (tools/tests/w233_envfx_residue_test.py check F).
 *  [T3] the free-slot break: Particle_FreeSlotGet NO_VALUE breaks the
 *       loop cleanly at the 300-slot corpus cap (env_effects.c:1823-1827).
 *  [T4] the ROOM RESET (func_8005E650 :283-309, the game_boot.c:297
 *       per-boot caller): EVERY slot freed (the UNFILTERED clear — a
 *       live type-4 pool dies too, unlike the type-filtered
 *       func_8005E70C), every splat NO_VALUE, activeCount 0.
 *  [T5] the type-3 NPC free (func_80062708 :1898-1910): the registry
 *       stand-in frees the death-spray pools when their owner reads
 *       Chara_None; the type-4 pools survive.
 *  [T6] the shrink-timer law (func_80062708 :1912-1922): the spawn's
 *       field_B = Rng(4,7) carries bit 2 — every fresh death pool
 *       spends 0.5-2.5 s invisible (draw 0) while the age ramps to
 *       Q12(2.5), then field_B -= 4 lands it on the drawn rows 0..3
 *       (the decomp's own flow: the sheet rows 4..7 are ADDRESSED by
 *       the spawn but never DRAWN).
 *
 * Build: cc -O2 -std=c99 -Isrc -o /tmp/w233_envfx_residue \
 *          tools/tests/w233_envfx_residue_harness.c -lm
 * Run:   /tmp/w233_envfx_residue    (exit 0 = PASS)
 */
/* the component prefix FIRST (the w156 harness law: sh1_platform.c's
 * own _POSIX_C_SOURCE must lead before any glibc header is pulled in) */
#include "sh1_platform.c"
#include "sh1_blood.c"
#include "sh1_weaponfx.c"   /* W233 (PR-B): the blood tick dispatches
                             * the weapon advances (the ONE shared
                             * buffer's slot loop) — the link needs the
                             * definitions. */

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

static int type_count(const Blood *B, int type) {
    int n = 0;
    for (int i = 0; i < BLOOD_COUNT_MAX; i++)
        if (B->p[i].type == type) n++;
    return n;
}
static int free_count(const Blood *B) {
    return type_count(B, 0);
}

int main(void) {
    printf("W233 envfx residue module law — the death spray "
           "(func_800622B8) + the room reset (func_8005E650) + "
           "the type-3 pool deltas\n");

    /* ---- T1: the animStatus count law (the D_800AE5CC deltas) ------- */
    {
        struct { int anim; int want; } rows[] = {
            { 0, 1 }, { 1, 3 }, { 3, 2 }, { 7, 2 }
        };
        int allOk = 1;
        for (int k = 0; k < 4; k++) {
            Blood B;
            blood_init(&B);
            sh1_blood_cutscene_deathspray(0, 0, 0, 0, rows[k].anim, 1, 4);
            blood_sync_live(&B, 0.0);       /* the sync head consumes */
            int got = type_count(&B, 3);
            if (got != rows[k].want) {
                bad("T1 animStatus %d: expected %d type-3 slots, got %d",
                    rows[k].anim, rows[k].want, got);
                allOk = 0;
            }
        }
        if (allOk)
            ok("T1 the count law: the D_800AE5CC deltas (1/3/2/2 at "
               "animStatus 0/1/3/7) and the flat-floor stand-in keeps "
               "every slot (env_effects.c:1820/:1842-1847)");
    }

    /* ---- T2: the fixed-seed stream record (for the python gate) ----- */
    {
        Blood B;
        blood_init(&B);                     /* seed 1 (BLOOD_SEED_DEFAULT) */
        sh1_blood_cutscene_deathspray(4096 * 10, 0, 4096 * -3,
                                      1024 + 512, 5, 1, 4);
        blood_sync_live(&B, 0.0);
        for (int i = 0; i < BLOOD_COUNT_MAX; i++) {
            const BloodPart *p = &B.p[i];
            if (p->type != 3) continue;
            printf("DEATH %d %d %d %d %u %d %d %d %d\n", i,
                   p->x, (int)p->y, p->z,
                   (unsigned)blood_fC_u16_2(p), (int)p->c[1],
                   (int)p->flags, blood_f10_s32(p), (int)p->c[0]);
        }
        ok("T2 the stream record printed (the python gate replicates "
           "the draw order: 2 Rand16 scatter, then the survivor's "
           "Rand16 radius + Rng(4,7) + Rng(0,8191))");
    }

    /* ---- T3: the free-slot break at the buffer cap ------------------- */
    {
        Blood B;
        blood_init(&B);
        /* 40 batches x 8 queued requests x 2 particles = 640 attempted
         * (the queue is 8-deep, the module's own request-cap law — the
         * splash/pool twins); the buffer itself caps at 300 and the
         * spawn's Particle_FreeSlotGet NO_VALUE must break cleanly. */
        for (int b = 0; b < 40; b++) {
            for (int q = 0; q < 8; q++)
                sh1_blood_cutscene_deathspray(0, 0, 0, 0, 7, 1, 4);
            blood_sync_live(&B, (b + 1) / 30.0);
        }
        if (type_count(&B, 3) == BLOOD_COUNT_MAX && free_count(&B) == 0)
            ok("T3 the break: the spawn stops cleanly at the %d-slot "
               "cap (Particle_FreeSlotGet NO_VALUE breaks, "
               "env_effects.c:1823-1827)", BLOOD_COUNT_MAX);
        else
            bad("T3 the break: %d type-3 + %d free after the overflow "
                "spawn", type_count(&B, 3), free_count(&B));
    }

    /* ---- T4: the room reset — the UNFILTERED clear -------------------- */
    {
        Blood B;
        blood_init(&B);
        sh1_blood_cutscene_deathspray(0, 0, 0, 0, 1, 1, 4);   /* type 3 */
        sh1_blood_cutscene_pool(0, 0, 0, 120, 3, 1);          /* type 4 */
        sh1_blood_cutscene_splash(0, 0, 0, 8, 15, 0, 6,
                                  0, 0, 0);                   /* type 1 */
        blood_sync_live(&B, 0.0);
        if (type_count(&B, 3) == 0 || type_count(&B, 4) == 0 ||
            type_count(&B, 1) == 0)
            bad("T4 setup: the spawns did not take (3=%d 4=%d 1=%d)",
                type_count(&B, 3), type_count(&B, 4), type_count(&B, 1));
        /* the FILTERED clear (func_8005E70C, the walk's bloodClear rows)
         * frees types {1,2,3,15,16,17,20,21,22} but NOT 4 */
        sh1_blood_cutscene_clear(0);
        blood_sync_live(&B, 1.0 / 30.0);
        if (type_count(&B, 3) == 0 && type_count(&B, 1) == 0 &&
            type_count(&B, 4) == 1)
            ok("T4a the filtered clear keeps the type-4 pool alive "
               "(func_8005E70C :311-344 — the type set "
               "{1,2,3,15,16,17,20,21,22})");
        else
            bad("T4a the filtered clear wrong (3=%d 1=%d 4=%d)",
                type_count(&B, 3), type_count(&B, 1), type_count(&B, 4));
        /* the ROOM reset frees EVERY slot regardless of type */
        sh1_blood_boot_reset(&B);
        if (free_count(&B) == BLOOD_COUNT_MAX &&
            type_count(&B, 4) == 0 && B.activeCount == 0)
            ok("T4b the room reset: EVERY slot free (the type-4 pool "
               "included), activeCount 0 (func_8005E650 :283-309 — the "
               "UNFILTERED clear, the game_boot.c:297 boot twin)");
        else
            bad("T4b the room reset left slots (free=%d 4=%d ac=%d)",
                free_count(&B), type_count(&B, 4), B.activeCount);
        for (int i = 0; i < B.splatCount; i++) {
            if (B.splats[i] != BLOOD_NO_VALUE) {
                bad("T4b the room reset left splat %d claimed", i);
                break;
            }
        }
    }

    /* ---- T5: the type-3 NPC free (the advance head) ------------------- */
    {
        Blood B;
        blood_init(&B);
        sh1_blood_cutscene_deathspray(0, 0, 0, 0, 1, 1, 9);
        sh1_blood_cutscene_pool(0, 0, 0, 120, 3, 1);
        blood_sync_live(&B, 0.0);
        sh1_blood_type3_npc_gone_set(9, 1);   /* model.charaId == Chara_None */
        blood_sync_live(&B, 1.0 / 30.0);      /* one tick: the head free */
        if (type_count(&B, 3) == 0 && type_count(&B, 4) == 1)
            ok("T5 the NPC free: the owner-gone death pools freed at "
               "the advance head, the type-4 pool untouched "
               "(func_80062708 :1898-1910)");
        else
            bad("T5 the NPC free wrong (3=%d 4=%d)",
                type_count(&B, 3), type_count(&B, 4));
        sh1_blood_type3_npc_gone_set(9, 0);
    }

    /* ---- T6: the shrink-timer law (bit 2 of the Rng(4,7) row) -------- */
    {
        Blood B;
        blood_init(&B);
        sh1_blood_cutscene_deathspray(0, 0, 0, 0, 3, 1, 4);
        blood_sync_live(&B, 0.0);
        int freshOk = 1, drawnRowsOk = 1;
        for (int i = 0; i < BLOOD_COUNT_MAX; i++) {
            if (B.p[i].type == 3 && (B.p[i].flags & 4) == 0)
                freshOk = 0;      /* every fresh death pool carries bit 2 */
        }
        if (freshOk)
            ok("T6a the shrink bit: every fresh death pool's field_B "
               "is 4..7 (Rng(4,7) — bit 2 = the shrink timer, "
               "func_800622B8 :1852)");
        else
            bad("T6a a fresh death pool drew a field_B without bit 2");
        /* the age starts at Rng(0,8191) < Q12(2.5) = 10240: the pool is
         * invisible (draw 0) until the shrink lands it on rows 0..3 */
        for (int k = 1; k <= 80; k++)         /* 80 ticks > 10240/136 */
            blood_sync_live(&B, k / 30.0);
        for (int i = 0; i < BLOOD_COUNT_MAX; i++) {
            const BloodPart *p = &B.p[i];
            if (p->type != 3) continue;
            if (p->flags & 4) drawnRowsOk = 0;   /* still shrinking? */
            if (!p->draw) drawnRowsOk = 0;       /* must draw post-shrink */
        }
        if (drawnRowsOk)
            ok("T6b the shrink completes: past Q12(2.5) of age the "
               "field_B -= 4 lands the pool on the DRAWN rows 0..3 and "
               "it draws (func_80062708 :1912-1922 — the rows 4..7 the "
               "spawn addresses are never drawn)");
        else
            bad("T6b a death pool never finished its shrink");
    }

    printf("\n");
    if (fails) {
        printf("W233 ENVFX RESIDUE GATE: %d FAILURE(S)\n", fails);
        return 1;
    }
    printf("W233 ENVFX RESIDUE GATE: ALL PASS\n");
    return 0;
}
