/* sh1_npc_anim_sfx.h — W161: THE NPC / PLAYER PER-KEYFRAME ANIMATION SFX LAW
 * =====================================================================
 * WHY THIS FILE EXISTS.  The original game plays SFX from INSIDE a
 * character's own animation, at a specific animation keyframe.  The port
 * had no model of it whatsoever (grep over src and the tools tests for
 * Npc_SfxPlay / animSfx / 80071620 -> no hits), so every one of these
 * sounds was silent in every cutscene.  Measured against the original game's own machine code
 * on the real US disc files, LAST3:
 *
 *   engine  T ... sfx(1670,-30,0) ... sfx(1674,7,212) sfx(1675,7,212)
 *   port    row(Sfx_Unk1670)                     <- one sound instead of three
 *
 * `Sfx_Unk1674` / `Sfx_Unk1675` appear NOWHERE in map7_s03's driver source
 * (grep) — they are fired by Dahlia's OWN per-frame update, which is why a
 * driver-row model could never produce them.
 *
 * THE LAW, VERBATIM — src/maps/common/chara_util.c:466-562
 * ---------------------------------------------------------
 *   bool Npc_SfxPlay(s32 animStatus, s_SubCharacter* chara,
 *                    s32 keyframeIdx, s32 sfxId)
 *   {
 *       if (chara->model.anim.status == animStatus)                  // :468
 *       {
 *           if (chara->model.anim.keyframeIdx >= keyframeIdx)        // :470
 *           {
 *               if (!(chara->properties.npc.flags & PlayerFlag_SfxActive)) // :472
 *               {
 *                   switch (sfxId) { <the map-conditional volume> }  // :474-550
 *                   chara->properties.npc.flags |= PlayerFlag_SfxActive;  // :553
 *                   return true;                                      // :554
 *               }
 *           }
 *           else
 *           {
 *               chara->properties.npc.flags &= ~PlayerFlag_SfxActive;   // :557
 *           }
 *       }
 *       return false;                                                // :561
 *   }
 *
 * `PlayerFlag_SfxActive = 1 << 13` (include/bodyprog/player/player.h:47).
 * NOTE the decomp SPELLS the twin latch numerically as `1 << 5` inside
 * Npc_FootstepSoundPlay (chara_util.c:449-457) — a DIFFERENT bit and a
 * different sound (the footstep pair); do not conflate them.
 *
 * THE VOLUME LAW, VERBATIM — chara_util.c:474-550.  The switch is compiled
 * per map overlay; every branch is Sfx_WithFlagsPlay(sfxId, &chara->
 * position, <vol>, <flags>) and the DEFAULT (the switch's `default:` at
 * :548-550) is Q8(0.5f) / SfxFlag_None:
 *   MAP6_S04                       1620,1621 -> Q8(0.25f);  1622,1638 -> Q8(0.75f);
 *                                 1631,1632 -> Q8(0.25f)   (SfxFlag_None)
 *   MAP3_S00/MAP5_S02/MAP5_S03     1492 -> Q8_CLAMPED(1.0f), SfxFlag_NoDistAtten
 *                                 1594 -> Q8(0.5f)        (SfxFlag_None)
 *   MAP3_S04/MAP4_S04/MAP7_S00     1639 -> Q8(0.25f)       (SfxFlag_None)
 *   MAP0_S01/MAP4_S01              1368,1369,1370 -> Q8(0.25f)
 *   MAP2_S01/MAP3_S06              1488,1496 -> Q8(0.25f)
 *   MAP6_S01                       1488,1496 -> Q8(0.25f); 1368,1369,1370 -> Q8(0.25f)
 *   MAP7_S03                       1539,1674,1675 -> Q8(1.0f/8.0f); 1622 -> Q8(0.75f)
 *
 * THE CALL SITES, VERBATIM — the NPC half (23 sites in 6 controllers).  Each
 * sits inside the controller's `switch (xProps.controlState)`, so the row
 * carries that control state too (the port resolves it through
 * k_npcStateMap, sh1_dms.c:4473-4476).
 *
 * HAND-AUDITED against the decomp with a per-row file:line cite — the same
 * law src/sh1_npc_enemy_state_map.h documents, and the same drift gate
 * (tools/tests/w161_npc_anim_sfx_law_test.py re-reads every cite and FAILS
 * if a row no longer matches the decomp text).
 */
#ifndef SH1_NPC_ANIM_SFX_H
#define SH1_NPC_ANIM_SFX_H

typedef struct {
    const char *chara;     /* the port's chara name (the controller's owner) */
    int         control;   /* the controller's controlState case             */
    int         status;    /* the packed anim status the row tests (-1 = the
                            * chara's OWN current status — the sites spelled
                            * `x->model.anim.status`, where gate 1 is
                            * trivially true and the controlState is the real
                            * gate)                                          */
    int         keyframe;  /* keyframeIdx — fires at >= this                 */
    int         sfxId;     /* e_SfxId                                        */
    int         arm;       /* the if/else site-pair arm (SH1_SfxSiteArm)     */
    int         armKf;     /* the `keyframeIdx < armKf` branch threshold     */
    const char *armMap;    /* the `mapIdx == MapIdx_<armMap>` overlay name   */
    const char *cite;      /* the verbatim decomp site                       */
} Sh1NpcAnimSfxRow;

/* THE if/else SITE-PAIR LAW (W161-RC3).  The engine's controller runs
 * exactly ONE Npc_SfxPlay call per frame per chara: the `switch
 * (controlState)` case's own if/else PICKS the site — e.g. dahlia.c:369-
 * 375 `if (dahlia->model.anim.keyframeIdx < 47) Npc_SfxPlay(..., 46,
 * Sfx_Unk1674); else Npc_SfxPlay(..., 47, Sfx_Unk1675);`.  Only the
 * ACTIVE arm's call runs that frame, so only the active arm's row may
 * set/clear the shared PlayerFlag_SfxActive latch — the inactive arm's
 * below-mark else-clear (:557) never runs, and a flat row loop that
 * evaluates BOTH rows would let row B's clear re-arm row A every frame
 * (1674 would re-fire on 1675's watch — the double-evaluation defect).
 * The pair arms known in the decomp (dahlia 7/17/19 on keyframeIdx,
 * dahlia 10 on the savegame's mapIdx, monster_cybil 5 on keyframeIdx)
 * carry their branch condition; a standalone site carries ALONE.
 * MAP_IF also models the COMPILE-TIME `#if defined(MAP7_S00)` class
 * (lisa.c:287): off-overlay the site does not exist at all.  The engine
 * spells the map arm `g_SavegamePtr->mapIdx == MapIdx_MAP2_S01`
 * (dahlia.c:394) — the MapIdx enum is the overlay's own name 1:1
 * (MapIdx_MAP2_S01 = 11, include/bodyprog/map/map.h:37), so the port
 * resolves it through the booted room's overlay name. */
enum {
    SH1_SfxSiteAlone = 0,  /* a standalone site — evaluated every frame  */
    SH1_SfxSiteKfIf,      /* the `keyframeIdx < armKf` arm               */
    SH1_SfxSiteKfElse,    /* the `else` arm of the same pair             */
    SH1_SfxSiteMapIf,     /* the `mapIdx == MapIdx_<armMap>` arm (else the `#if` build arm) */
    SH1_SfxSiteMapElse    /* the `else` arm of the same map pair         */
};

/* packed status = ANIM_STATUS(animIdx, active) = animIdx*2 + active
 * (include/bodyprog/chara/anim.h:50-51); the anim enums are in
 * include/maps/common/characters/<chara>.h and the names carry their own
 * value (dahlia.h:27 `DahliaAnim_17 = 17`). */
static const Sh1NpcAnimSfxRow k_npcAnimSfx[] = {
  /* ---- Dahlia (dahlia.c) — 8 sites (4 if/else pairs).  KEYED "Dahlia"
   * — the CONTROLLER'S OWNER (the law the struct comment documents and
   * the Kaufmann/Cybil/... families already follow): the engine's
   * charaUpdateFuncs serves BOTH Chara_Dahlia and Chara_EndingDahlia
   * from the SAME Dahlia_Update (map7_s03/header.c:147-153), so the
   * sites fire for either identity — the port resolves an
   * EndingDahlia-identity instance to these rows through the host-name
   * fallback (sh1_npc_anim_sfx_tick), and the LAST3 walk itself
   * attributes the DMS slot to the BASE "Dahlia" (the rip's readRows
   * name the slot's model, whose base chara is Dahlia). ---- */
  { "Dahlia", 7, -1, 46, 1674, SH1_SfxSiteKfIf, 47, NULL,
    "src/maps/common/characters/dahlia.c:371 (DahliaControl_7, `dahlia->model.anim.status`, kf 46, Sfx_Unk1674) — the `keyframeIdx < 47` arm :369" },
  { "Dahlia", 7, -1, 47, 1675, SH1_SfxSiteKfElse, 47, NULL,
    "src/maps/common/characters/dahlia.c:375 (DahliaControl_7, `dahlia->model.anim.status`, kf 47, Sfx_Unk1675) — the else arm :373" },
  { "Dahlia", 17, 35, 120, 1674, SH1_SfxSiteKfIf, 127, NULL,
    "src/maps/common/characters/dahlia.c:385 (DahliaControl_17, ANIM_STATUS(DahliaAnim_17,true)=17*2+1=35, kf 120, Sfx_Unk1674) — the `keyframeIdx < 127` arm :383" },
  { "Dahlia", 17, 35, 127, 1675, SH1_SfxSiteKfElse, 127, NULL,
    "src/maps/common/characters/dahlia.c:389 (DahliaControl_17, ANIM_STATUS(DahliaAnim_17,true)=35, kf 127, Sfx_Unk1675) — the else arm :387" },
  { "Dahlia", 10, -1, 193, 1488, SH1_SfxSiteMapIf, -1, "MAP2_S01",
    "src/maps/common/characters/dahlia.c:396 (DahliaControl_10, the `mapIdx == MapIdx_MAP2_S01` arm :394, kf 193, Sfx_Unk1488)" },
  { "Dahlia", 10, -1, 193, 1496, SH1_SfxSiteMapElse, -1, "MAP2_S01",
    "src/maps/common/characters/dahlia.c:400 (DahliaControl_10, the else arm :398, kf 193, Sfx_Unk1496)" },
  { "Dahlia", 19, 39, 170, 1674, SH1_SfxSiteKfIf, 175, NULL,
    "src/maps/common/characters/dahlia.c:419 (DahliaControl_19, ANIM_STATUS(DahliaAnim_19,true)=19*2+1=39, kf 170, Sfx_Unk1674) — the `keyframeIdx < 175` arm :416" },
  { "Dahlia", 19, 39, 177, 1675, SH1_SfxSiteKfElse, 175, NULL,
    "src/maps/common/characters/dahlia.c:423 (DahliaControl_19, ANIM_STATUS(DahliaAnim_19,true)=39, kf 177, Sfx_Unk1675) — the else arm :421" },

  /* ---- Kaufmann (kaufmann.c) — 2 sites (both standalone) ---- */
  { "Kaufmann", 7, -1, 95, 1492, SH1_SfxSiteAlone, -1, NULL,
    "src/maps/common/characters/kaufmann.c:344 (KaufmannControl_7, `kaufmann->model.anim.status`, kf 95, Sfx_Unk1492)" },
  { "Kaufmann", 13, 21, 307, 1594, SH1_SfxSiteAlone, -1, NULL,
    "src/maps/common/characters/kaufmann.c:360 (KaufmannControl_13, ANIM_STATUS(KaufmannAnim_10,true)=10*2+1=21, kf 307, Sfx_Unk1594)" },

  /* ---- Cybil (cybil.c) — 6 sites (all standalone) ---- */
  { "Cybil", 8, -1, 128, 1368, SH1_SfxSiteAlone, -1, NULL,
    "src/maps/common/characters/cybil.c:399 (CybilControl_8, `cybil->model.anim.status`, kf 128, Sfx_Unk1368)" },
  { "Cybil", 6, 15, 92, 1369, SH1_SfxSiteAlone, -1, NULL,
    "src/maps/common/characters/cybil.c:404 (CybilControl_6, ANIM_STATUS(CybilAnim_7,true)=7*2+1=15, kf 92, Sfx_Unk1369)" },
  { "Cybil", 10, -1, 167, 1370, SH1_SfxSiteAlone, -1, NULL,
    "src/maps/common/characters/cybil.c:450 (CybilControl_10, `cybil->model.anim.status`, kf 167, Sfx_Unk1370)" },
  { "Cybil", 28, -1, 228, 1699, SH1_SfxSiteAlone, -1, NULL,
    "src/maps/common/characters/cybil.c:485 (CybilControl_28, `cybil->model.anim.status`, kf 228, Sfx_Unk1699 — the `if (Npc_SfxPlay(...))` form)" },
  { "Cybil", 24, 59, 327, 1672, SH1_SfxSiteAlone, -1, NULL,
    "src/maps/common/characters/cybil.c:510 (CybilControl_24, ANIM_STATUS(CybilAnim_29,true)=29*2+1=59, kf 327, Sfx_Unk1672)" },
  { "Cybil", 21, 53, 282, 1539, SH1_SfxSiteAlone, -1, NULL,
    "src/maps/common/characters/cybil.c:514 (CybilControl_21, ANIM_STATUS(CybilAnim_26,true)=26*2+1=53, kf 282, Sfx_Unk1539)" },

  /* ---- MonsterCybil (monster_cybil.c) — 5 sites (the BARE-INT status
   * form: the packed int is written directly, already computed; the
   * control-5 pair is an if/else pair) ---- */
  { "MonsterCybil", 10, 37, 29, 1620, SH1_SfxSiteAlone, -1, NULL,
    "src/maps/common/characters/monster_cybil.c:659 (MonsterCybilControl_10, the bare status 37, kf 29, Sfx_Unk1620)" },
  { "MonsterCybil", 11, 39, 38, 1622, SH1_SfxSiteAlone, -1, NULL,
    "src/maps/common/characters/monster_cybil.c:668 (the bare status 39, kf 38, Sfx_Unk1622)" },
  { "MonsterCybil", 4, 9, 69, 1621, SH1_SfxSiteAlone, -1, NULL,
    "src/maps/common/characters/monster_cybil.c:672 (MonsterCybilControl_4, the bare status 9, kf 69, Sfx_Unk1621)" },
  { "MonsterCybil", 5, 29, 289, 1632, SH1_SfxSiteKfIf, 312, NULL,
    "src/maps/common/characters/monster_cybil.c:678 (MonsterCybilControl_5, the bare status 29, kf 289, Sfx_Unk1632) — the `keyframeIdx < 312` arm :676" },
  { "MonsterCybil", 5, 29, 313, 1631, SH1_SfxSiteKfElse, 312, NULL,
    "src/maps/common/characters/monster_cybil.c:682 (MonsterCybilControl_5, the bare status 29, kf 313, Sfx_Unk1631) — the else arm :680" },

  /* ---- Lisa (lisa.c) — 1 site, the `#if defined(MAP7_S00)` build arm
   * (off-overlay the site does not exist — the MAP_IF arm models it) ---- */
  { "Lisa", 15, 25, 408, 1639, SH1_SfxSiteMapIf, -1, "MAP7_S00",
    "src/maps/common/characters/lisa.c:288 (LisaControl_15, ANIM_STATUS(LisaAnim_12,true)=12*2+1=25, kf 408, Sfx_Unk1639) — inside `#if defined(MAP7_S00)` :287" },

  /* ---- Alessa (alessa.c) — 1 site ---- */
  { "Alessa", 5, -1, 210, 1638, SH1_SfxSiteAlone, -1, NULL,
    "src/maps/common/characters/alessa.c:220 (AlessaControl_5, `alessa->model.anim.status`, kf 210, Sfx_Unk1638)" }
};
static const int k_npcAnimSfxCount =
    (int)(sizeof k_npcAnimSfx / sizeof k_npcAnimSfx[0]);

/* THE VOLUME LAW — chara_util.c:474-550, transcribed verbatim.  `map` is the
 * overlay name the game compiled the branch under ("MAP7_S03"...); the
 * default arm (:548-550) is Q8(0.5f) / SfxFlag_None.  Returns the Q8 volume
 * (256 == Q8(1.0f)) and writes the SfxFlag set. */
typedef struct { int sfxId; const char *maps; int volQ8; int flags; } Sh1NpcSfxVolRow;
/* maps: '|'-separated overlay list, "" = the default arm (every map). */
static const Sh1NpcSfxVolRow k_npcSfxVol[] = {
  { 1620, "MAP6_S04", 64, 0 },   /* Q8(0.25f), SfxFlag_None — :476-478 */
  { 1621, "MAP6_S04", 64, 0 },   /* Q8(0.25f)              — :480-482 */
  { 1622, "MAP6_S04", 192, 0 },  /* Q8(0.75f)              — :484-486 */
  { 1638, "MAP6_S04", 192, 0 },  /* Q8(0.75f)              — :484-486 */
  { 1631, "MAP6_S04", 64, 0 },   /* Q8(0.25f)              — :488-491 */
  { 1632, "MAP6_S04", 64, 0 },   /* Q8(0.25f)              — :488-491 */
  { 1492, "MAP3_S00|MAP5_S02|MAP5_S03", 256, 2 },
                                 /* Q8_CLAMPED(1.0f), SfxFlag_NoDistAtten(=2)
                                  * — :497-499 */
  { 1594, "MAP3_S00|MAP5_S02|MAP5_S03", 128, 0 },
                                 /* Q8(0.5f)               — :501-503 */
  { 1639, "MAP3_S04|MAP4_S04|MAP7_S00", 64, 0 },
                                 /* Q8(0.25f)              — :506-508 */
  { 1368, "MAP0_S01|MAP4_S01|MAP6_S01", 64, 0 },
                                 /* Q8(0.25f)              — :511-518, :533-537 */
  { 1369, "MAP0_S01|MAP4_S01|MAP6_S01", 64, 0 },
  { 1370, "MAP0_S01|MAP4_S01|MAP6_S01", 64, 0 },
  { 1488, "MAP2_S01|MAP3_S06|MAP6_S01", 64, 0 },
                                 /* Q8(0.25f)              — :521-525, :531-532 */
  { 1496, "MAP2_S01|MAP3_S06|MAP6_S01", 64, 0 },
  { 1539, "MAP7_S03", 32, 0 },   /* Q8(1.0f/8.0f)          — :539-542 */
  { 1674, "MAP7_S03", 32, 0 },   /* Q8(1.0f/8.0f)          — :539-542 */
  { 1675, "MAP7_S03", 32, 0 },   /* Q8(1.0f/8.0f)          — :539-542 */
  { 1622, "MAP7_S03", 192, 0 },  /* Q8(0.75f)              — :544-546 */
  {    0, "",          128, 0 }  /* default: Q8(0.5f), SfxFlag_None — :548-550 */
};
static const int k_npcSfxVolCount =
    (int)(sizeof k_npcSfxVol / sizeof k_npcSfxVol[0]);

#endif /* SH1_NPC_ANIM_SFX_H */
