/* sh1_anm.h — THE ANM RUNTIME'S PUBLIC API (the sh1_dms.c driver face).
 *
 * W134-A3 (runtime half): the header exists so the driver (sh1_dms.c) and
 * the boot (sh1_main.c) wire the alias-ANM + finale-swap surface through
 * ONE declared face instead of the scattered local `extern` declarations
 * (sh1_dms.c:780-782/:2208-2213 — replace those with #include "sh1_anm.h"
 * at the primary's wiring pass; sh1_anm.c itself includes this header so
 * every definition is signature-checked against it at build time).
 *
 * THE LAWS (the A3 ground truth, PoC/docs/cutscene_map/A3_anm_chara.md):
 *   RC-2 — the host chara GLBs fold the per-chara variant ANM rows
 *          (EndingCybil=SBL2/EndingDahlia=DA2/EndingKaufmann=KAU2 —
 *          chara_file_infos.c:35/:39/:47) as extras.chara.aliasAnms[]
 *          payloads + the charaIds row metadata; the runtime decodes EVERY
 *          entry into its own ANM parse and stages the rows as their own
 *          AnmChara-registry identity (the name-keyed lookup binds their
 *          own anim-info tables — EndingCybil 63 / EndingDahlia 45 /
 *          EndingKaufmann 34 rows in src/sh1_anm_npc_infos.h).
 *   RC-1 — the finale's runtime rewrite of CHARA_FILE_INFOS[...].animFileIdx
 *          to the four *_LAST.ANM files (func_800E94C0,
 *          map7_s03_3.c:8106-8117: EndingCybil->SBL_LAST,
 *          BloodyIncubator->BAR_LAST, EndingKaufmann->KAU_LAST,
 *          Incubator->MAR_LAST; the restore is func_800E94F4 :8122-8140)
 *          is sh1_anm_chara_anim_file_swap()/..._restore() below: the
 *          per-instance "current ANM set" pointer is the indirection the
 *          engine's CHARA_FILE_INFOS[.animFileIdx] read models.
 *   RC-5 — the NPC SetState write seeds anim.time = Q12(row kfStart)
 *          (Model_AnimStatusKeyframeSet, model.h:129-136 — the fc48 law,
 *          player_control.c:8852-8886) on every table-resolved set path,
 *          primary or alias/LAST.
 */
#ifndef SH1_ANM_H
#define SH1_ANM_H

#include <stdint.h>

/* ---- the name-keyed SetState/playback surface (the driver's face) ---- */
void sh1_anm_npc_set_status(const char *charaName, int packedStatus);
int  sh1_anm_npc_playback_end(const char *charaName);
int  sh1_anm_npc_rebind(const char *from, const char *to);
void sh1_anm_player_set_status(int packedStatus);
int  sh1_anm_player_playback_end(void);
int  sh1_anm_player_map_load_glb(const char *name, int baseKf);
void sh1_anm_player_map_clip_served(const char *mapAnmFile, int status);
const char *sh1_anm_dms_chara_name(const char *dmsName);
const char *sh1_anm_dms_glb_stem(const char *dmsName);
const char *sh1_anm_chara_glb_stem(const char *charaName);
int  sh1_chara_inst_list(int maxOut, int32_t posQ12[][3], int *charaIds);
int  sh1_anm_player_bone_world(int boneIdx, int32_t outR[9], int32_t outT[3]);
int  sh1_anm_player_anim_status(int *outLower);
void sh1_anm_vert_dump_open(const char *path);

/* ---- W134-A3 RC-2: the alias-ANM staging queries ---------------------- */

/* 1 = the (charaName, anmStem) alias set is staged on a live chara — the
 * alias decode proof (the extras.chara.aliasAnms payload parsed into its
 * own Sh1Anm). anmStem names the FILE ("SBL2" or "SBL2.ANM" — the .ANM
 * suffix is optional, case-insensitive). 0 = no such set (never staged,
 * or staged under another chara name — the reject, not a crash). */
int  sh1_anm_chara_alias_staged(const char *charaName, const char *anmStem);

/* the chara row's CURRENTLY-resolved ANM file ("SBL2.ANM" / "SBL_LAST.ANM"
 * / the row's static file) — the CHARA_FILE_INFOS[charaId].animFileIdx read
 * the engine's load chain walks (fs_queue.c:102-112). NULL = no staged
 * chara/row of that name. The string is owned by the registry (valid until
 * the next swap/restore or shutdown). */
const char *sh1_anm_chara_anim_file_current(const char *charaName);

/* ---- W134-A3 RC-1: the finale's runtime animFileIdx swap -------------- */

/* func_800E94C0 (map7_s03_3.c:8106-8117): rewrites the resolved anim set
 * for charaName's row to the named alias set (the engine's four rows:
 * EndingCybil->SBL_LAST, BloodyIncubator->BAR_LAST, EndingKaufmann->
 * KAU_LAST, Incubator->MAR_LAST). Every live instance of that row is
 * re-pointed (its "current ANM set") so its SUBSEQUENT SetState decodes
 * from the named file's keyframes, and the row's resolution stays swapped
 * until sh1_anm_chara_anim_file_restore(). Returns 1 = swapped, 0 = the
 * loud reject (no staged row of that name / no staged set of that stem —
 * the aliasAnms payload carries none). */
int  sh1_anm_chara_anim_file_swap(const char *charaName, const char *anmStem);

/* func_800E94F4 (map7_s03_3.c:8122-8140): restores every swapped row to
 * its static animFileIdx file (SBL2/BAR/KAU2/MAR...) — the engine restores
 * the four rows in one call; live instances re-point back with it (the
 * port's synchronous form — the engine's own FS queue loads inside the
 * 94C0..94F4 window; a driver wanting the baked-LAST slot past a restore
 * wires the swap AFTER the Chara_Load-step rebind instead). */
void sh1_anm_chara_anim_file_restore(void);

/* ---- W135-A5: the slot spawn's row-keyed instance staging -------------- */

/* func_800E9444 (map7_s03_3.c:8078-8085) — the god-birth's SLOT SPAWN
 * (bzero + model.charaId = the row + AnimFlag_Visible): the engine's
 * renderer walks the NPC array and draws the slot's charaId through the
 * REGISTERED model (npc_main.c:364 WorldGfx_CharaDraw); the port's
 * renderer walks the instance list, so the spawn stages the chara's
 * IDENTITY ROW on a live instance of the row's HOST (the incubator.c
 * controller form: the spawn -> the model bind -> the SetState -> the
 * swap rebind).  A charaName that IS its host's primary is already
 * staged (the same-ILM class); an alias-row name (Incubator/Ending*)
 * takes the row-keyed rebind (sh1_anm_npc_rebind's same-host branch:
 * the identity row + the current ANM set re-pointed, the zeroed spawn
 * state).  Returns 1 = the row's instance is live, 0 = the loud
 * refusal (no staged chara row / no live host instance). */
int  sh1_anm_chara_slot_spawn(const char *charaName);

#endif /* SH1_ANM_H */
