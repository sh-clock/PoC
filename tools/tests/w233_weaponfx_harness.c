/* w233_weaponfx_harness.c — the W233 ENVFX families 4-6 MODULE-LAW unit
 * gate (the w179_fire_module_harness.c pattern: #includes the port's
 * real component TUs so the actual machines run — the weapon families
 * ride the BLOOD module's buffer, the engine's ONE shared
 * g_MapOverlayHdr.particleBuffer).
 *
 * Proves the env_effects.c weapon families, verbatim:
 *  [T1] the WEAPON-ATTACK spawn law (func_8006342C :2121-2290): the
 *       per-weapon slot claims (the flash FIRST, then the smoke slots),
 *       the flash init (the Kaufmann fixed Q12_ANGLE(-90)/Q12_ANGLE(90)
 *       pose, field_B = Rng(0,1), the age seed Rng(0,1023), the zero
 *       field_10.s_0.field_2), the smoke loop (the muzzle + Rng(-128,
 *       127) scatter per axis, field_B = i for i < 3 else Rng(0,2), the
 *       heading Rng(0,4095), the zero rise and age).
 *  [T2] the fixed-seed RNG stream record (the flash's 2 draws + the
 *       per-smoke 3 scatter draws + the heading, the 4th draw ONLY for
 *       the Shotgun's slots 3..4) — printed for the python gate's
 *       independent replication.
 *  [T3] the melee pair (Chainsaw/RockDrill): NO flash slot, THREE smoke
 *       puffs (func_8006342C :2216-2223/:2240).
 *  [T4] the Kaufmann fixed pose: c[0..1] = Q12_ANGLE(-90) = -1024,
 *       field_C.s_0.field_2 = Q12_ANGLE(90) = 1024 (:2248-2252).
 *  [T5] the slot-claim order on a part-filled buffer: the cursor runs
 *       flash-then-smoke across the free slots, and a FULL buffer's
 *       NO_VALUE flash RETURNS before the smoke loop (:2240-2263).
 *  [T6] the flash lifetime (func_80063A50 :2354-2364): the FIRST frame
 *       arms the func_8003EDA8 env-flash hook, the death at the age
 *       1DC = 0xCC (Q12 0.05 s — a 2-frame flash at dt 136).
 *  [T7] the smoke advance (func_80064334 :2482-2510): the per-frame
 *       RNG draw, the rise accumulation, the death at (u16)rise >
 *       Q12(0.4) (types 20/21) — the puffs are all gone inside 25
 *       ticks and drew while alive.
 *  [T8] the ring spawn (func_80064F04 :2629-2642): the Q12_TO_Q8
 *       position stores, the s8 arg1, the angle — and the ONE-FRAME
 *       draw record (the collect frees it at its draw head).
 *  [T9] the SHARED buffer: a fire then a death spray interleave — the
 *       free-slot cursor crosses the families (the ONE
 *       g_Particle_ActiveCount law).
 *
 * Build: cc -O2 -std=c99 -Isrc -o /tmp/w233_weaponfx \
 *          tools/tests/w233_weaponfx_harness.c -lm
 * Run:   /tmp/w233_weaponfx    (exit 0 = PASS)
 */
#include "sh1_platform.c"
#include "sh1_blood.c"
#include "sh1_weaponfx.c"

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

int main(void) {
    printf("W233 weaponfx module law — the spawn (func_8006342C) + the "
           "flash lifetime (func_80063A50) + the smoke (func_80064334) "
           "+ the ring (func_80064F04)\n");

    /* ---- T1: the per-weapon slot claims + the field laws ------------- */
    {
        struct { int atk; int flash; int nFlash; int smoke; int nSmoke; }
        rows[] = {
            { WEAPONFX_ATTACK_HANDGUN,         15, 1, 20, 3 },
            { WEAPONFX_ATTACK_SHOTGUN,         16, 1, 21, 5 },
            { WEAPONFX_ATTACK_HUNTINGRIFLE,    17, 1, 22, 3 },
            { WEAPONFX_ATTACK_KAUFMANNHANDGUN, 18, 1, 20, 3 },
            { WEAPONFX_ATTACK_CYBILHANDGUN,    19, 1, 20, 3 },
            { WEAPONFX_ATTACK_CHAINSAW,        -1, 0, 20, 3 },
            { WEAPONFX_ATTACK_ROCKDRILL,       -1, 0, 20, 3 },
        };
        int allOk = 1;
        for (int w = 0; w < 7; w++) {
            Blood B;
            blood_init(&B);
            sh1_weaponfx_fire(&B, rows[w].atk, 1024, 512,
                              256, 512, -256);   /* the muzzle Q8 */
            int nf = rows[w].flash > 0 ?
                     type_count(&B, rows[w].flash) : 0;
            int ns = type_count(&B, rows[w].smoke);
            if (nf != rows[w].nFlash || ns != rows[w].nSmoke) {
                bad("T1 %d: flash x%d (want %d), smoke x%d (want %d)",
                    rows[w].atk, nf, rows[w].nFlash, ns, rows[w].nSmoke);
                allOk = 0;
            }
            /* the flash field law: flags in 0..1, the age seed <= 1023,
             * the field_2 zero, the rotY/rotX stores */
            for (int i = 0; i < BLOOD_COUNT_MAX && rows[w].flash > 0;
                 i++) {
                const BloodPart *p = &B.p[i];
                if (p->type != rows[w].flash) continue;
                int wantYaw = rows[w].atk ==
                              WEAPONFX_ATTACK_KAUFMANNHANDGUN ? -1024
                                                              : 1024;
                int wantPit = rows[w].atk ==
                              WEAPONFX_ATTACK_KAUFMANNHANDGUN ? 1024
                                                              : 512;
                if (p->flags > 1 ||
                    (int)blood_f10_s16_0(p) > 1023 ||
                    (int)blood_f10_s16_0(p) < 0 ||
                    blood_f10_s16_2(p) != 0 ||
                    (int32_t)blood_fC_s16_0(p) != wantYaw ||
                    (int32_t)(int16_t)blood_fC_u16_2(p) != wantPit) {
                    bad("T1 %d: the flash slot %d fields wrong "
                        "(flags=%d age=%d f2=%d yaw=%d pitch=%d)",
                        rows[w].atk, i, (int)p->flags,
                        (int)blood_f10_s16_0(p),
                        (int)blood_f10_s16_2(p),
                        (int)blood_fC_s16_0(p),
                        (int)(int16_t)blood_fC_u16_2(p));
                    allOk = 0;
                }
            }
            /* the smoke field law: flags = i (< 3), the positions
             * within +-128 of the muzzle, the heading in 0..4095, the
             * rise + age zero */
            int seen = 0;
            for (int i = 0; i < BLOOD_COUNT_MAX; i++) {
                const BloodPart *p = &B.p[i];
                if (p->type != rows[w].smoke) continue;
                if ((seen < 3 && p->flags != (uint8_t)seen) ||
                    (seen >= 3 && p->flags > 2) ||
                    p->x < 256 - 128 || p->x > 256 + 127 ||
                    p->y < 512 - 128 || p->y > 512 + 127 ||
                    p->z < -256 - 128 || p->z > -256 + 127 ||
                    (int32_t)blood_fC_s16_0(p) < 0 ||
                    (int32_t)blood_fC_s16_0(p) > 4095 ||
                    blood_fC_u16_2(p) != 0 ||
                    blood_f10_s16_0(p) != 0) {
                    bad("T1 %d: the smoke slot %d fields wrong",
                        rows[w].atk, i);
                    allOk = 0;
                }
                seen++;
            }
        }
        if (allOk)
            ok("T1 the spawn law: the 7 weapons' flash/smoke claims + "
               "the field laws (the Rng(0,1)/Rng(0,1023) flash init, "
               "the scatter, the heading, the zero rise/age)");
    }

    /* ---- T2: the fixed-seed stream record (for the python gate) ------ */
    {
        Blood B;
        blood_init(&B);                       /* seed 1 */
        sh1_weaponfx_fire(&B, WEAPONFX_ATTACK_SHOTGUN, 1024, 512,
                          256, 512, -256);
        for (int i = 0; i < BLOOD_COUNT_MAX; i++) {
            const BloodPart *p = &B.p[i];
            if (p->type == 16)
                printf("FLASH %d %d %d %d %d\n", i, (int)p->flags,
                       (int)blood_f10_s16_0(p), (int)blood_fC_s16_0(p),
                       (int)(int16_t)blood_fC_u16_2(p));
            if (p->type == 21)
                printf("SMOKE %d %d %d %d %d %d\n", i, (int)p->flags,
                       p->x, (int)p->y, p->z,
                       (int)blood_fC_s16_0(p));
        }
        ok("T2 the stream record printed (the Shotgun's 5 smoke slots "
           "carry the Rng(0,2) 4th draw on slots 3..4)");
    }

    /* ---- T3: the melee pair ------------------------------------------- */
    {
        Blood B;
        blood_init(&B);
        sh1_weaponfx_fire(&B, WEAPONFX_ATTACK_CHAINSAW, 0, 0, 0, 0, 0);
        int anyFlash = 0;
        for (int i = 10; i < BLOOD_COUNT_MAX; i++)
            if (B.p[i].type >= 15 && B.p[i].type <= 19) anyFlash = 1;
        if (!anyFlash && type_count(&B, 20) == 3)
            ok("T3 the melee pair: no flash slot, 3 type-20 puffs "
               "(func_8006342C :2216-2223/:2240)");
        else
            bad("T3 the melee pair wrong (flash=%d smoke=%d)",
                anyFlash, type_count(&B, 20));
    }

    /* ---- T4: the Kaufmann fixed pose ----------------------------------- */
    {
        Blood B;
        blood_init(&B);
        sh1_weaponfx_fire(&B, WEAPONFX_ATTACK_KAUFMANNHANDGUN,
                          999, 999, 0, 0, 0);   /* the args IGNORED */
        int good = 0;
        for (int i = 0; i < BLOOD_COUNT_MAX; i++) {
            const BloodPart *p = &B.p[i];
            if (p->type != 18) continue;
            if ((int32_t)blood_fC_s16_0(p) == -1024 &&
                (int32_t)(int16_t)blood_fC_u16_2(p) == 1024)
                good = 1;
        }
        if (good)
            ok("T4 the Kaufmann pose: Q12_ANGLE(-90) = -1024 / "
               "Q12_ANGLE(90) = 1024 FIXED, the rot args ignored "
               "(:2248-2252)");
        else
            bad("T4 the Kaufmann pose wrong");
    }

    /* ---- T5: the slot-claim order + the full-buffer return ------------- */
    {
        Blood B;
        blood_init(&B);
        for (int i = 0; i < 296; i++) B.p[i].type = 1;  /* pre-fill */
        B.activeCount = 296;
        sh1_weaponfx_fire(&B, WEAPONFX_ATTACK_HANDGUN, 0, 0, 0, 0, 0);
        if (B.p[296].type == 15 && B.p[297].type == 20 &&
            B.p[298].type == 20 && B.p[299].type == 20)
            ok("T5a the claim order: flash 296 FIRST, then the smoke "
               "297/298/299 (the cursor law, :2177-2238)");
        else
            bad("T5a the claim order wrong (296=%d 297=%d 298=%d "
                "299=%d)", B.p[296].type, B.p[297].type,
                B.p[298].type, B.p[299].type);
        /* the buffer is now FULL: the flash claim NO_VALUEs and the
         * function RETURNS — the smoke loop never runs */
        sh1_weaponfx_fire(&B, WEAPONFX_ATTACK_HANDGUN, 0, 0, 0, 0, 0);
        int live = 0;
        for (int i = 0; i < BLOOD_COUNT_MAX; i++)
            if (B.p[i].type != 0) live++;
        if (live == BLOOD_COUNT_MAX)
            ok("T5b the full buffer: the NO_VALUE flash RETURNS before "
               "the smoke loop (:2240-2263)");
        else
            bad("T5b the full-buffer fire mutated slots (live=%d)",
                live);
    }

    /* ---- T6: the flash lifetime + the env-flash hook ------------------- */
    {
        Blood B;
        blood_init(&B);
        sh1_weaponfx_fire(&B, WEAPONFX_ATTACK_HANDGUN, 1024, 0,
                          0, 0, 0);
        blood_sync_live(&B, 1.0 / 30.0);       /* tick 1 */
        int hook1 = sh1_weaponfx_env_flash_take();
        int hook2 = sh1_weaponfx_env_flash_take();
        int live1 = type_count(&B, 15);
        blood_sync_live(&B, 2.0 / 30.0);       /* tick 2 */
        int live2 = type_count(&B, 15);
        blood_sync_live(&B, 3.0 / 30.0);       /* tick 3: 204 < 272 */
        int live3 = type_count(&B, 15);
        if (hook1 == 1 && hook2 == 0)
            ok("T6a the env-flash hook: armed on the flash's FIRST "
               "frame only (func_8003EDA8, :2354-2357)");
        else
            bad("T6a the env-flash hook wrong (%d then %d)", hook1,
                hook2);
        if (live1 == 1 && live2 == 1 && live3 == 0)
            ok("T6b the lifetime: alive 2 frames (the age 136 then "
               "272 vs the death 0xCC = 204), freed on tick 3 "
               "(:2358-2364)");
        else
            bad("T6b the lifetime wrong (t1=%d t2=%d t3=%d)", live1,
                live2, live3);
    }

    /* ---- T7: the smoke advance (the rise + the death) ------------------ */
    {
        Blood B;
        blood_init(&B);
        sh1_weaponfx_fire(&B, WEAPONFX_ATTACK_HANDGUN, 0, 0, 0, 0, 0);
        int drew = 0, goneBy = -1;
        for (int t = 1; t <= 25; t++) {
            blood_sync_live(&B, t / 30.0);
            int n = type_count(&B, 20);
            for (int i = 0; i < BLOOD_COUNT_MAX; i++)
                if (B.p[i].type == 20 && B.p[i].draw) drew = 1;
            if (n == 0 && goneBy < 0) goneBy = t;
        }
        if (goneBy > 3 && goneBy <= 25 && drew)
            ok("T7 the smoke: the per-frame RNG draw + the rise law "
               "killed all 3 puffs by tick %d (the death Q12(0.4) = "
               "1638 vs the ~108..163/tick rise), drew while alive",
               goneBy);
        else
            bad("T7 the smoke wrong (goneBy=%d drew=%d)", goneBy, drew);
    }

    /* ---- T8: the ring spawn -------------------------------------------- */
    {
        Blood B;
        blood_init(&B);
        /* the map1_s00.c:893 caller row: Q12_VECTOR3(20.58,-1.14,-17.41),
         * 0, Q12_ANGLE(79.2) = 901 */
        sh1_weaponfx_ring_spawn(&B, 84295, -4669, -71311, 0, 901);
        int found = 0;
        for (int i = 0; i < BLOOD_COUNT_MAX; i++) {
            const BloodPart *p = &B.p[i];
            if (p->type != 31) continue;
            found = 1;
            if (p->x != 84295 >> 4 || p->y != (int16_t)(-4669 >> 4) ||
                p->z != -71311 >> 4 || p->c[0] != 0 ||
                (int32_t)(int16_t)blood_fC_u16_2(p) != 901)
                bad("T8 the ring fields wrong (slot %d)", i);
        }
        blood_sync_live(&B, 1.0 / 30.0);
        int drew = 0;
        for (int i = 0; i < BLOOD_COUNT_MAX; i++)
            if (B.p[i].type == 31 && B.p[i].draw) drew = 1;
        if (found && drew)
            ok("T8 the ring: the Q12_TO_Q8 stores + the angle 901 "
               "(Q12_ANGLE(79.2), fixed_point.h:450), draws its ONE "
               "frame (the collect frees it at the draw head)");
        else
            bad("T8 the ring wrong (found=%d drew=%d)", found, drew);
    }

    /* ---- T9: the SHARED buffer (the cursor crosses families) ----------- */
    {
        Blood B;
        blood_init(&B);
        sh1_weaponfx_fire(&B, WEAPONFX_ATTACK_HANDGUN, 0, 0, 0, 0, 0);
        sh1_blood_cutscene_deathspray(0, 0, 0, 0, 1, 1, 4);
        blood_sync_live(&B, 0.0);
        if (B.p[0].type == 15 && B.p[1].type == 20 && B.p[2].type == 20 &&
            B.p[3].type == 20 && B.p[4].type == 3 && B.p[5].type == 3 &&
            B.p[6].type == 3)
            ok("T9 the shared buffer: the fire claimed 0-3, the death "
               "spray continued at 4-6 (ONE g_Particle_ActiveCount "
               "across the families, env_effects.c:346-380)");
        else
            bad("T9 the shared cursor wrong (0=%d 1=%d 2=%d 3=%d 4=%d "
                "5=%d 6=%d)", B.p[0].type, B.p[1].type, B.p[2].type,
                B.p[3].type, B.p[4].type, B.p[5].type, B.p[6].type);
    }

    printf("\n");
    if (fails) {
        printf("W233 WEAPONFX GATE: %d FAILURE(S)\n", fails);
        return 1;
    }
    printf("W233 WEAPONFX GATE: ALL PASS\n");
    return 0;
}
