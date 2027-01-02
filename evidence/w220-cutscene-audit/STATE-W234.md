# W234 SESSION STATE (2027-01-02) — read on resume

START: main b534632 (v33.421), 0 open PRs (all merged by the primary through the
W227-W233 waves). MY thread's PRs all MERGED: #1180/#1188/#1189/#1190/#1196/#1213
(the revert). THE /tmp WORKTREES WERE WIPED — the W226 black-window + chara-cull
implementations were LOST, but later waves landed partial fixes.

RE-MEASURED on v33.421:
- LAST5 black window SHRUNK to t=160-185 (t=190/195/200/220 render; was 164-210).
- w208_hallway: D4 now PASSES (the #1213 revert landed); E was red (the w161
  harness missing the sh1_anm_player_keyframe stub the W231 tier added to the sfx
  harness only) -> MY PR #1270 [OPEN] fixes it (verified 24 PASS/0 FAIL).

THE 4 RUNNING FIX AGENTS (w234-*):
1. w234-blackwindow (the remaining t=160-185 black): re-debug on the current main
   (the W226 fix was lost; check where sem_chain_default_fades lives now, what
   the remaining black is; the engine's own timeline for the window).
2. w234-chara-mean-cull: re-implement the lost fix (the recipe: MEAN-of-4 STRICT
   no-32-clamp for charas, GT3 (z0+z1+2·z2)>>2; rooms keep MAX — culling.md §3).
3. w234-bgm-persist-track29: implement the two verified bugs (the disarm's
   zero-master restart — LAST5 silent t=204; ipd2gltf.py's xtr==track skip).
4. w234-amuse1-smoke: the NEW VFX gap (6 smoke rows fire, live=0 puffs draw; the
   "MSB" anchor suspect).

ELAST STATUS: G1 (LAST4) LANDED (W224 #1204 + W231 lifecycle); G2-G4 (the
ENDAA/ENDBA/ENDC drivers' ln hooks — the table ends at the LAST4/LAST5 rows in
sh1_dms.c:10220-10302) remain UNWIRED; G5-G6 (the 4 emitter tables + ELAST3/EF1
TIMs) unmapped; G7 (the stand-downs) partially landed.

THE STANDING QUEUE: ELAST G2-G7; BGM #2/#5 (crossfade re-arm, CAFE2 tail/clip);
the NPC 15m visibility + 24/40m despawn gates; HSPTL2's D_800D26F8 rows (needs
MAP3_S06.BIN — not in the CDN sample); the Nowhere glass-break stand-in clock;
VLM retail comparison (image reading NOT available in this model config —
quantitative only).
