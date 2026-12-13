#!/usr/bin/env python3
"""v32 (S18): the special-case GIF driver — deterministic shot replay ->
PNG frames -> ffmpeg palette GIF + pixel-diff motion evidence (NO VLM).

Per case: render N ticks (t=k/30) with a FIXED camera, sample every 3rd
frame (10 fps GIF), encode with palettegen/paletteuse, then numpy-diff
consecutive sampled frames + first/last as the MOTION PROOF for manual
analysis. Cameras from the GLB anim positions (engine -> glTF: x,-y,-z).
Note: --shot file=F.png writes under <cwd>/shots/F.png (the engine's
prefix rule) — frames are moved into the case dir after each render."""
import json, os, subprocess, sys, shutil

# W56 (audit/w56-voidcams): the session-18 absolute paths pointed at the
# recycled /home/z/my-project/repos sandbox and the (gone) glbs_out/v32
# export; derive the repo root from this file (tools/tests/ -> repo) and
# use the in-repo v33 GLB set (identical room geometry to glbs_anim —
# bounds verified; it carries the scene SH1X propAnims extras).
# W59: OUT = the fresh per-session photo set (the owner relies on agent
# photos while away from the test rig — fresh sets REPLACE old ones).
POC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GLB = POC + '/glbs_v33'
OUT = os.environ.get('FOGPOC_GIF_OUT', '/home/z/my-project/download/photos_2026-12-01/special_cases')
WORK = POC + '/shots/special_cases'

# key: (glb, demo, cam "x y z tx ty tz fov", ticks)
# W59 (the owner's default-environment demand): every hardcoded --envpair
# override is RETIRED — 16 of the 19 old pairs were WRONG vs the room's
# own SH1X.env (APU* '1,1' = the never-day-lit amusement park in broad
# daylight; SPU0100/DR-water cases '2,2' = the nightmare-town fan array
# and the sewers as DAY interiors; ER* '2,2' = the Nowhere as day). Each
# case now boots the GLB's OWN room-original pair (fog_poc.c boots
# SH1X.env presetIdx0/1 when no camdat/CLI pair is given; the
# dark-room+Spot signature auto-enables the flashlight — the in-game
# default). The deprecated --flashlight hardcodes are retired too (the
# signature covers them). The default previews are now exactly what
# the game shows entering each room; other environments stay a
# user/author choice (--envpair/--night/camdat env).
CASES = {
    # ---- engine-fresh LIVE (engine-true, no demo) ----
    'fan_school':        ('SU0203.glb',   0, '99.5 -0.9 -141.5 100 1.4 -144.5 55', 90),
    # W56 void-camera fixes (audit/w56-voidcams): --cam is in the GLB's raw
    # glTF y-up frame (verified via the W54 DR01FE camera). The v32-era
    # cameras below sat OUTSIDE the current rooms' bounds (the W11 lesson);
    # each fix is the minimal room-bounds placement that keeps the subject
    # framed (full math in the W56 a56e report + PR):
    #   fan_array_hospital: z mirrored (fan corridor is at z<0; camera x
    #     matches fan column x[53.2,53.7] exactly)
    #   ferris_wheel: eye z clamped into bounds 6.0 -> 12.0
    #   tv_room: +138 x (target z=-60.0 lands exactly on the M103 TV panel)
    #   waterfall: re-placed to the measured stream-level view — the
    #     engine's own OT far-shift (decomp water.c:439/:698, every water
    #     prim inserts at org[(z + 0x100) >> 3] = 32 OT buckets ~1.03 m
    #     behind true depth; the same gate in camtrack.html:12705-12712)
    #     legitimately occludes the paint behind any room mesh within that
    #     window, which covers the wall base at the old steep vantage
    #     (-15.5 1.8 48.6: 0px motion — engine-true). The stream-level
    #     camera (in SUFFFE bounds via the POSITION accessors) shows the
    #     live water: 750px A/B vs FOGPOC_NOWATER, 391px motion t=1.0->2.0
    #     (W56 y3a; w5x's original measurement 664/312 — same conclusion)
    'fan_array_hospital':('SPU0100.glb', 0, '53.2 -2.0 -34.5 53.2 2.3 -30.0 55', 60),
    'wheelchair_wheels': ('THRF906.glb',  0, '-266.0 1.5 -243.0 -268.4 0.4 -245.7 55', 60),
    'door_rattle_reception': ('SCFE00.glb', 0, '-58.8 0.8 -14.5 -58.8 1.3 -18.0 55', 90),
    'door_rattle_locker':('SUFE00.glb',   0, '-58.8 0.8 -14.5 -58.8 1.4 -18.0 55', 90),
    'boiler_spins':      ('SU00FF.glb',   0, '19.7 0.3 22.0 19.7 -1.58 19.1 55', 60),
    'ferris_wheel':      ('APU00FF.glb',  0, '8.7 6.0 12.0 8.7 9.0 28.0 60', 120),
    'balloons':          ('APUFFFE.glb',  0, '-8.0 4.0 64.0 -16.0 1.5 64.0 55', 90),
    'corpse_walk':       ('DRU0100.glb',  0, '75.0 0.8 -16.5 75.0 -0.5 -19.7 55', 90),
    # ---- demo-gated (cutscene/event-driven; --anims-demo stands in) ----
    'carousel':          ('APU0002.glb',  1, '30.0 2.0 -93.0 20.0 -1.0 -100.0 55', 120),
    # W59: the HOSPITAL elevators (the real Alchemilla hospital, {2,2}
    # interior-day + snow IS this room's own original — map3_s01/header.c
    # field_16=1/field_17=1). The camera re-placed INSIDE the bay (the
    # RUN_ANIMS dampedSwing... slideDoor frame; the old 59.1/-13.5 vantage
    # sat outside the bay walls showing void). The nightmare hospital/
    # Nowhere elevator variant is 'elevator_nowhere' (ERFDFE) below.
    'elevator_doors':    ('HP0100.glb',   1, '55.6 1.2 -18.6 59.1 0.0 -19.1 55', 120),
    'elevator_nowhere':  ('ERFDFE.glb',   1, '-104.4 1.2 61.4 -100.9 0.0 60.9 55', 120),
    'stone_levitate':    ('ERFCFC.glb',   1, '-136.0 2.5 136.0 -139.5 1.4 140.6 55', 150),
    'bin_spin':          ('ER03FD.glb',   1, '137.0 1.5 97.0 140.0 0.0 100.0 55', 60),
    'belt_scroll':       ('ER02FC.glb',   1, '100.0 6.0 127.0 100.0 0.0 140.0 60', 90),
    'door_swing_streets':('THRF9FD.glb',  1, '-263.0 1.2 99.5 -263.0 0.5 104.0 55', 120),
    'waterfall':         ('SUFFFE.glb',   1, '-18.3 0.25 51.2 -13.5 -0.1 51.2 55', 90),
    'fence_fall':        ('SPU03FD.glb',  1, '127.0 2.0 88.0 130.5 0.0 93.0 55', 90),
    # ---- water FX ----
    # W60 (the owner's DR01FE demand + the matched-angle discipline): the
    # water case is DR01FE.glb (the two big MIZ3/MIZ4 pools, x48..56
    # z48..62 — 'more relevant' than DRFD00's narrow channel), with the
    # AUTHORED HARRY LIGHT on the north strip walkway (DR0506_1, x48..50
    # z48..50, the engine Q12 y-up flashlight height ~1.3 m) aiming the
    # beam across the MIZ3 water toward the fixed camera — the classic
    # sewer geometry the engine's own angle gate encodes (the glint's
    # sin(clamp(angZ-40deg,<=90deg)) fires max when the beam crosses the
    # water toward the viewer). W67 CORRECTION (the W60 doc error): the
    # W60 record's 1168-warm/peak(247,255,198) numbers came from the
    # session's manual sweep at --res 1920x1080, NOT from this case's
    # default 320x224 frames — the case comment had wrongly copied them
    # as if case-level proofs. TRUE numbers (W67, W60-era binary 763b7a3
    # + W60 GLB + this exact case = the current main, byte-identical
    # GIF md5s across the whole W60->W67 history, commit-invariant):
    # 320x224 frames = 59 warm px, peak (247,255,231); at --res 1920x1080
    # (the resolution the W60 record actually used): 1606 warm px, peak
    # (247,255,231) vs the reference 16-09-32's 1086 warm, peak
    # (255,255,255) — the warm pool at/above reference strength (all
    # relaxed thresholds exceed the ref: 5771/3559, 14443/7819). The
    # ripple modulation animates (meanDiff 1331 px/frame).
    # W68: the cam is now THE GAME'S OWN camera (camera_roads.py, the
    # settled road-camera port of vc_main.c) for Harry at GLB (49.2,0,50)
    # facing the beam landing — the MAP5_S00 water zone [12] road line
    # (rd x[52,57.3] z=-53.2, hy -4.3): eye (53,4.3,53.2) watch (50.0,0.7,
    # 50.6) fov 53.1301 (SetGeomScreen(gsScreenHeight)=224 on the 320x224
    # raster, 2*atan(112/224) — the NTSC projection distance always equals
    # the raster height; draw.c:35,42-43 + data.h:43-50). At native
    # 320x224 the game cam's row-profile correlation vs the ref = 0.696
    # (the W60 hand-tuned cam: 0.682) — at least as accurate a match, by
    # construction. Derive any other spot: tools/camera_roads.py --area
    # DR --harry <x> <y> <z> --face <x> <z>.
    # W70 (re-derivation): the committed watch z was 1 mm off the tool's
    # own print (50.574 vs 50.573 @3dp — a W68-era transcription rounding:
    # camera_roads.py is UNCHANGED from the W68 case commit to the W70
    # base, and the tool prints byte-identical 50.573 at the W68 commit,
    # on main, AND on every W70 fix branch — so the delta predates the
    # vcGetXZSumDistFromLimArea + ROAD_DATA blend fixes and was never
    # caused by them). The case now carries the composed W70 tool's EXACT
    # camera at 6 dp (watch z 50.573462...; re-run: python3 -I
    # tools/camera_roads.py --decomp <decomp> --area DR --harry 49.2 0
    # 50.0 --face 53.2 52.8), which prints --cam 53.000,4.300,53.200,
    # 50.019,0.700,50.573,53.1301.
    'water_ripples':     ('DR01FE.glb',   0,
                          '53.000000 4.250000 53.187500 50.019232 0.687500 50.573462 53.1301', 90,
                          '--userlight', '49.2,1.3,50.0', '--userlightrot', '-15,125'),
    # ---- TV (state machine LIVE; screen paint data-blocked, documented) ----
    'tv_room':           ('SPU0301.glb',  0, '157.0 1.0 -57.0 157.5 1.2 -60.0 55', 60),
}

def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True)

def render_case(key):
    case = CASES[key]
    glb, demo, cam, ticks = case[0], case[1], case[2], case[3]
    extra = list(case[4:])          # W60: per-case extra CLI args (the
                                    # water case's authored Harry light)
    d = f'{WORK}/{key}'
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d, exist_ok=True)
    # W59: NO --envpair — the GLB's own room-original SH1X.env pair boots
    # (the accurate default; see the CASES note above).
    cmd = [POC + '/fog_poc', '--glb', f'{GLB}/{glb}']
    if demo:
        cmd += ['--anims-demo']
    if cam:
        cmd += ['--cam'] + cam.split()
    cmd += extra
    for k in range(1, ticks + 1):
        t = k / 30.0
        c = cmd + ['--shot', f't={t:.4f},file={key}_f{k:03d}.png']
        r = subprocess.run(c, capture_output=True, text=True, cwd=POC)
        src = f'{POC}/shots/{key}_f{k:03d}.png'
        if not os.path.exists(src):
            print(f'[{key}] RENDER FAIL t={t}: {r.stderr[-300:]}')
            return None
        os.replace(src, f'{d}/f_{k:03d}.png')
    # sample every 3rd frame at 10fps + palette GIF
    sh(f'cd {d} && rm -f g_*.png palette.png; i=0; for k in $(seq 3 3 {ticks}); do '
       f'i=$((i+1)); cp f_$(printf %03d $k).png g_$(printf %03d $i).png; done')
    gif = f'{OUT}/{key}.gif'
    r = sh(f'cd {d} && ffmpeg -y -loglevel error -framerate 10 -i g_%03d.png '
           f'-vf "palettegen=stats_mode=diff" palette.png && '
           f'ffmpeg -y -loglevel error -framerate 10 -i g_%03d.png '
           f'-i palette.png -lavfi "paletteuse=dither=bayer:bayer_scale=2" '
           f'-loop 0 {gif}')
    if r.returncode != 0 or not os.path.exists(gif):
        print(f'[{key}] GIF encode FAILED: {r.stderr[-300:]}')
        return None
    return d, gif

def pixel_evidence(key, d, ticks):
    import numpy as np
    from PIL import Image
    frames = [f'{d}/f_{k:03d}.png' for k in range(3, ticks + 1, 3)]
    arrs = [np.asarray(Image.open(f).convert('RGB'), dtype=np.int16) for f in frames]
    diffs = []
    for i in range(1, len(arrs)):
        diffs.append(int((np.abs(arrs[i] - arrs[i - 1]) > 12).sum()))
    total = int((np.abs(arrs[-1] - arrs[0]) > 12).sum())
    px = int(arrs[0].shape[0]) * int(arrs[0].shape[1])
    mean = sum(diffs) / max(1, len(diffs))
    return {'case': key, 'frames': len(frames), 'pixels': px,
            'consecutive_diffs_gt12': diffs,
            'mean_consecutive': round(mean, 1),
            'first_last_diff': total,
            'moving': mean > 50 or total > 500}

if __name__ == '__main__':
    keys = sys.argv[1:] or list(CASES)
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(WORK, exist_ok=True)
    all_ev = []
    for key in keys:
        print(f'=== {key} ===', flush=True)
        res = render_case(key)
        if not res:
            all_ev.append({'case': key, 'error': 'render/encode failed'})
            continue
        d, gif = res
        ev = pixel_evidence(key, d, CASES[key][3])
        ev['gif'] = os.path.basename(gif)
        ev['gif_bytes'] = os.path.getsize(gif)
        all_ev.append(ev)
        print(f"  gif={ev['gif_bytes']}B frames={ev['frames']} "
              f"meanDiff={ev['mean_consecutive']}px "
              f"firstLast={ev['first_last_diff']}px moving={ev['moving']}", flush=True)
    with open(f'{OUT}/pixel_evidence.json', 'w') as f:
        json.dump(all_ev, f, indent=1)
    bad = [e for e in all_ev if e.get('error') or not e.get('moving')]
    print(f'\nDONE {len(all_ev)} cases; {len(bad)} NOT MOVING/FAILED:')
    for e in bad:
        print('  ', e['case'], e.get('error') or 'no significant pixel motion')
