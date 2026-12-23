#!/usr/bin/env python3
"""offs.py OUTDIR : struct offsets, taken from the decomp's headers by a 32-bit compile (offs.h)"""
import os, subprocess, sys
D = os.environ['SH1_DECOMP']; O = sys.argv[1]
W = """s_SysWork sysState;sysStateSteps;npcs;playerWork;playerBoneCoords;npcBoneCoordBuffer;cutsceneBorderState;charaGroupFlags;npcFlags;npcIdxs;processFlags;bgmStatusFlags;sysFlags;lightBoneCoord;lightPosition;lensFlareBoneCoord;lightRotation;lightIntensity;mapMsgTimer;isMsgStringSet;worldEnv;bgmLayerVolumes;gameStateCounter;gameStateStepCounter;sysStateCounter;sysStateStepData;playerCombat;loadingScreenIdx;cameraAngleY
s_GameWork gameState;gameStateSteps;savegame;autosave;rawController;controllers;background2dColor;bgmIdx
s_Savegame mapIdx;eventFlags;mapEnemyStates;playerPositionX;playerPositionZ;playerRotationY;
s_PlayerWork player;extra
s_PlayerExtra model;state;upperBodyState;lowerBodyState
s_SubCharacter model;position;rotation;headingAngle;moveSpeed;flags;health;damage;collision;properties;timer_C6;fallSpeed
s_Model charaId;paletteIdx;controlState;stateStep;anim
s_ModelAnim status;mapAnimStatusStart;flags;time;keyframeIdx;alpha;baseAnimInfos;mapAnimInfos
s_MapOverlayHdr mapInfo;mapPoints;mapEventFuncs;mapEvents;mapMessages;harryMapAnimInfos;charaGroupIds;npcSpawnEvent
s_EventData requiredFlag;completeFlag;mapPointIdx;requiredItemId
GsCOORDINATE2 flg;coord;workm;param;super
VC_WORK cam_pos_18;view_cam_active_p_C
s_CharaModel charaId;isLoaded;model;texture"""
rows = []
for l in W.split('\n'):
    t, f = l.split(' ', 1); rows += [(t, x) for x in f.split(';')]
src = '#include "common.h"\n#include <psyq/libgte.h>\n#include <psyq/libgpu.h>\n#include <psyq/libgs.h>\n#include "bodyprog/view/structs.h"\n#include "bodyprog/bodyprog.h"\n#include "bodyprog/view/vw_system.h"\n#include "bodyprog/view/vc_main.h"\n'
def comp(rs, ts):
    c = src + ''.join(f'int O_{t}_{f} = (int)&((({t}*)0)->{f});\n' for t, f in rs) + ''.join(f'int Z_{t} = sizeof({t});\n' for t in ts)
    open(f'{O}/offs.c', 'w').write(c)
    return subprocess.run(['gcc', '-m32', '-S', '-w', '-std=gnu89', '-undef', '-D_LANGUAGE_C', '-DSKIP_ASM', '-DVER_USA', '-DNON_MATCHING', '-nostdinc', f'-I{D}/include', f'-I{D}/include/psyq', f'-I{D}/include/decomp', '-o', f'{O}/offs.s', f'{O}/offs.c'], capture_output=True, text=True)
import re
ts = sorted({t for t, f in rows})
for _ in range(60):
    p = comp(rows, ts)
    if not p.returncode: break
    bad = {int(x) for x in re.findall(r"offs\.c:(\d+):\d+: error", p.stderr)}; n0 = src.count('\n') + 1; gone = [r for k, r in enumerate(rows) if k + n0 in bad]
    if not gone: sys.exit(p.stderr[:3000])
    print('not there:', gone); rows = [r for r in rows if r not in gone]
s = open(f'{O}/offs.s').read(); out = []
for n in [f'O_{t}_{f}' for t, f in rows] + [f'Z_{t}' for t in ts]:
    m = re.search(rf'\n{n}:\n\s*\.(long|zero)\s+(\d+)', s); out.append(f'#define {n} {int(m.group(2)) if m.group(1) == "long" else 0}\n')
open(f'{O}/offs.h', 'w').write(''.join(out)); print(len(out), 'offsets')
