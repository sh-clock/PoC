# W225 SESSION STATE — read FIRST on resume

## THE 4 IN-FLIGHT FIX AGENTS (running at cutoff — branches NOT yet pushed)
1. w225-pageclamp-reshape (/tmp/w225-pagefix): THE #1190 REGRESSION FIX — restore
   the engine's ~J-only page-timer law (map_msg.c:159-163). The merged clamp added
   +126 ticks to HALLWAY case-3 (609 vs ~483 engine) and broke w208 D4.
2. w225-steps2-delegation (/tmp/w225-autofade): the LAST5 black-window fix — the
   steps[2] Auto-fade delegation twin (events_util.c:215-291). Design+baselines:
   download/autofade-findings.md. Black window on main 6e41291: t=170/185/200 max=0.
3. w225-chara-mean-cull (/tmp/w225-cull): the chara per-quad MEAN-of-4 STRICT cull
   (engine func_8005AC50) vs the port's MAX (sh1_water.c:5570). Audit:
   download/culling.md §3.
4. w225-bgm-persist-track29 (/tmp/w225-bgm): the BGM persist-song disarm (LAST5
   silent from t=204) + LAST3's Track29 payload. Audit: download/bgm-overlap.md.
IF NOT PUSHED ON RESUME: work LOST — re-run from the briefs. Do NOT trust stale worktrees.

## PRIMARY AUDIT FINDINGS (not written elsewhere)
- AQRM's fire (fn1 func_800D3420 case 0, sharedFunc_800CAAD0_1_s05, fire.c:26/75)
  never fires in the headless walk — CORRECT engine behavior: fn1 arms ONLY via
  map_events.c row[17] (TouchObbFacing+Button, mapPointIdx 4). The port's E-SPLIT
  arm (sh1_dms.c:11165 + sh1_worldobj.c:559) implements exactly this. NOT A BUG;
  the E2E event-fire chain is untested headless (no button input).
- HALLWAY pacing: step 3 = 609 ticks vs engine ~J law ~483 (+126 = the clamp).
- VFX rows all present+consumed: AQRM fire 1/2, CAFE2 glass 2, POOL1 pools 2,
  AMUSE1 smoke 6 + splash 1 (k_semC* tables, sem_fire_group consumers).

## THE STANDING QUEUE (post-agents)
- ELAST G1-G7 (download/elast.md: 4 unwired drivers, 5 emitter tables + 2 TIMs,
  stand-downs). - BGM #2/#5 (crossfade re-arm, CAFE2 tail/clip). - The NPC 15m
  visibility + 24/40m despawn port check (culling.md §5). - HSPTL2 D_800D26F8
  rows (needs MAP3_S06.BIN — not in the CDN sample). - The Nowhere glass-break
  stand-in clock (map7_s01_2.c:962). - VLM retail comparison (never done).
