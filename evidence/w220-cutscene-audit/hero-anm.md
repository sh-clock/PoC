# W220 — HERO/NPC animations inside cutscenes (audit block)

Agent: W220 HERO-ANM auditor (report reconstructed from the agent's completed
investigation — its final file-write did not land; every cite below was verified
by the agent at the decomp lines).

## 1. decomp ground truth (verbatim, cited)

- OPEN: map0_s00_2.c:108 Player_ControlFreeze; :138 SetState 53 (→WalkForward→
  status 4); :150 SetState 74 (→fb94→status 104, map0_s00 rows kf 926-972 @4kf/s);
  timer laws :142/:154/:162; END default :196-223; DMS HERO feed :229.
- CAFE2: map0_s01_events.c:177 Chara_Cybil load; PLAYER SetState 77/78/110/93/53/71/51
  (:189/:221/:256/:287/:295/:315/:324), Cybil 10/11/7 (:255/:264/:304).
- HALLWAY: map7_s02_2.c:2124-2128 GhostChildAlessa+Dahlia loads/spawns; case 1
  :2141-2145 SetState NPC0=6, NPC1=25, PLAYER=51 + Model_AnimFlagsClear(Visible);
  case 4 :2161-62 NPC0=8/NPC1=27; case 7 :2176-77 NPC0=10/NPC1=12 + timer=60 jump.
- KITCHEN1: map7_s02_2.c:1479-1480 Bloodsucker load + PLAYER SetState 144;
  :1627/:1643 144→51.
- POOL1: map5_s02_2.c:535-36 Kaufmann+Mumbler loads; PLAYER SetStates 153/70/186/164/
  166/51 (:545/:565/:591/:603/:619/:648); NPC0 (Kaufmann) 12/11/14/13/5/10/5/9/1
  (:583-:662).
- NURSE1: map7_s01_2.c:235 HBM7_SLS read into FS_BUFFER_4; :243 Lisa load; PLAYER
  51/72/51/155 (:254/:280/:294/:325); NPC0 Lisa 5/17/18 (:293/:309/:334).
- LAST12/LAST5 finale: map7_s03_3.c:5725-31 func_800E9260(EndingCybil,Alessa,
  EndingDahlia)+9444 slots; SetState NPC0=21, NPC1=5, NPC2=10 (:5746-48); LAST12
  prelude AnimLock/Unlock :5753/:5761; SetStates 22/23/24 (:5782/:5801/:5811);
  func_800E94C0/94F4 verbatim at :8102-8140; restore :5317; Incubator 1/2
  (:6055/:6071).

## 2. Port-side chain (verified at file:line)

- Row fire: sh1_dms.c sem_setstate_apply :7670-7776 (PLAYER→sem_player_state :7329→
  sh1_anm_player_set_status); NPC→k_npcStateMap/k_npcEnemyStateMap consult with
  LOUD print-only on no-row.
- Status decode + kf law: sh1_anm.c anm_frame_data :373-412 (map block @676, weapon
  568-675), anm_playback_exec :1045-1058, anm_player_two_pass :1072-1104, per-tick
  sh1_chara_tick :3480-3846.
- Map ANM loads: sh1_playback_selfview.c:124-209 (GLB-first + the W203-A status-write
  fix); boot-time map ANM sh1_main.c:6215-6230; freeze-idle fire sh1_dms.c:7340-7394
  (W181-S7); boot default now Idle 52 not WalkForward (sh1_anm.c:4094-4128).
- RC-1 swap: sh1_anm.c:1670-1740 (swap/restore) fired from sh1_dms.c:6121/6178/6355.
- RC-5 guard: alias row w/o table never falls to synthetic default (sh1_anm.c:3810-
  3825); synthetic PlayLoop only for table-less non-alias (:3817-3824).

## 3. KEY FINDINGS (zero-trust verdict)

1. **CRITICAL — the chara GLB corpus is ABSENT**: PoC/glbs_chara_full is a DANGLING
   SYMLINK → /tmp/w183_f34/glbs_chara (does not exist). No HERO.glb, no SIBYL/KAU/MAR/
   BAR GLBs anywhere. The runtime resolves map ANMs GLB-FIRST (sh1_anm_player_map_
   load_glb) and falls to raw disk files under input/anim (91 ANMs incl. HBM7_SLS,
   HB_M5S02, all weapon files — present). **input/anim is MISSING the four finale
   *_LAST.ANM files (SBL_LAST/BAR_LAST/KAU_LAST/MAR_LAST)** — the RC-1 "LANDED" claim
   cannot resolve those bytes in this environment; sh1_anm_chara_anim_file_swap prints
   "no staged alias set — refused" (reject-not-crash, sh1_anm.c:1690). They exist in
   the CDN ANIM dir (now staged at sh1_assets/sh1/ANIM) but not in the port's input
   corpus. STRONGEST candidate for the owner's live symptom: old-vintage chara GLBs
   (missing extras.chara.aliasAnms/mapAnims payloads) or a boot without them → HERO
   falls to the base-file row, every alias/LAST set refused.
2. RC-1/RC-2 code paths themselves are genuinely implemented end-to-end (swap+restore+
   alias staging+name-keyed tables verified, firing sites in the walk); correctness in
   THIS sandbox unverifiable without the GLBs.
3. RC-5 residual live risk: NPC SetState rows are print-only when the state maps lack
   a row. Coverage checked: Lisa/Cybil/Dahlia/Kaufmann/Cheryl/GhostChildAlessa/
   Ending* rows exist (215 rows). **Mumbler and Bloodsucker have ZERO rows** →
   KITCHEN1's Bloodsucker SetStates and any POOL1 Mumbler SetStates fall to the
   synthetic default.
4. Ruled OUT as bug sources: the 676 clamp law, partial-overwrite W119 composite,
   map-table arm-all-43-overlays, W161 force-reload, weapon region (statuses 57-75
   zero rows = engine-faithful for weaponless Harry), HALLWAY status 103 (fc48 kf 913
   resolves through the armed HB_M7S02 table).

## 4. Not finished
- The cross-check "which of the 161 generated npcSetState rows resolve vs print-only"
  (esp. KITCHEN1 Bloodsucker, POOL1 Mumbler, LAST5 NPC1=17/NPC4=3).
- The GLB animations[] content check (GLBs absent).
- The report file (this reconstruction closes that gap).

## 5. How to continue
(a) Run tools/tests/anm_alias_last_swap_test.py + npc_state_map_test.py +
cutscene_animstatus_gate_test.py (need the GLB corpus — restore the glbs_chara_full
symlink target or rebuild via tools/ilm2gltf.py); (b) cross-tabulate tools/
cutscene_anim_status.json npcSetStates against sh1_npc_state_map.h /
sh1_npc_enemy_state_map.h for the print-only set; (c) copy the four *_LAST.ANM files
into input/anim; (d) E2E render verification once the GLBs are staged.
