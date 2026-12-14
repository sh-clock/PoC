#!/usr/bin/env bash
# package_release.sh — build the batteries-included one-click test zips.
#
# Layout (identical for both platforms, so testing instructions match):
#   sh1x-poc-<tag>-linux.zip / sh1x-poc-<tag>-win.zip
#     RUN_THR.sh / RUN_THR.bat      — one-click: the THR street demo
#     RUN_HP0003.sh / RUN_HP0003.bat — one-click: the hospital corridor demo
#     RUN_SU0203.sh / RUN_SU0203.bat — one-click: the nightmare-school FAN demo
#     RUN_CUTSCENE.sh / RUN_CUTSCENE.bat — one-click: the OPENING cutscene
#                                       (OPEN.DMS + the auto-actor Harry,
#                                       the letterbox frame, the driver
#                                       script; Z browses the 44-scene
#                                       corpus, Tab picks another)
#     fog_poc / fog_poc.exe         — the engine binary
#     input/THRF9FD.glb + camdat.json   (GLBs are REGENERATED from the
#     input/HP0003.glb + hp_camdat.json  repo's base IPD/TIM/PLM files by
#     input/SU0203.glb + fan_camdat.json CURRENT tools/ipd2gltf.py, so
#     input/THRFF03.glb                the release always matches the
#                                        converter in the repo; THRFF03
#                                        ships as the staged GLB — the
#                                        OPENING's authored room)
#     input/anim/ (44 .DMS + the base/map/chara ANMs) + glbs_chara/ (the
#     4 chara GLBs: HERO/AR/SRL/COC) — the cutscene corpus
#     README.txt TESTING.md ACKNOWLEDGEMENTS.md (from the repo, if present)
#
# Base files required in input/ (the ONLY game data the repo tracks):
#   THRF9FD.IPD THR_GLB.PLM BG_ETC.TIM THR000{1..4}F.TIM THR7201F/H.TIM
#   HP0003.IPD  HP1F011.TIM HP1F012.TIM HP1F01H.TIM
#   SU0203.IPD  SU1FTE{1,2,H}.TIM  (the nightmare-school fan room)
#
# The Windows zip ships BOTH scripts (.bat calls the exe; .sh kept for
# Git-Bash/WSL users). In the Linux zip the .bat files are dropped.
#
# Usage: bash tools/package_release.sh <tag> <out-dir> <linux-bin> [<win-bin>]
#        (LINUX_BIN=NONE for a windows-only package.)
# (from the repo root; safe in CI — needs coreutils + zip + python3.)
set -euo pipefail

TAG="${1:?usage: package_release.sh TAG OUTDIR LINUX_BIN [WIN_BIN]}"
OUT="${2:?missing out dir}"
LINUX_BIN="${3:?missing linux binary}"
WIN_BIN="${4:-}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

# absolutize OUT up front: the zip steps run inside subshells that cd into
# the staging dir, so a relative out-dir would resolve INSIDE the staging
# tree (or fail to create the zip at all).
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"

TMP="$OUT/pkg"
rm -rf "$TMP"
mkdir -p "$TMP/input"

# --- regenerate the GLBs from the repo's BASE files with the CURRENT
# converter (deterministic emission; roundtrip-proven byte-identity to the
# source IPDs). Working copies go to a scratch dir, never into input/. ---
GLB_DIR="$OUT/glbs"
rm -rf "$GLB_DIR"
mkdir -p "$GLB_DIR"
python3 "$ROOT/tools/ipd2gltf.py" --input "$ROOT/input" \
    --output "$GLB_DIR" --rooms THRF9FD,HP0003,SU0203,DRU0100,SPU0401 >/dev/null
for r in THRF9FD HP0003 SU0203 DRU0100 SPU0401; do
    [ -f "$GLB_DIR/$r.glb" ] || {
        echo "package_release.sh: converter produced no $r.glb" >&2; exit 1; }
done

# --- batteries: the three sample scenes (THR street + HP0003 hospital
# + SU0203 nightmare-school fan room) ---
install -m 644 "$GLB_DIR/THRF9FD.glb" "$TMP/input/"
install -m 644 "$ROOT/input/camdat.json" "$TMP/input/"
install -m 644 "$GLB_DIR/HP0003.glb" "$TMP/input/"
install -m 644 "$ROOT/input/hp_camdat.json" "$TMP/input/"
install -m 644 "$GLB_DIR/SU0203.glb" "$TMP/input/"
install -m 644 "$ROOT/input/fan_camdat.json" "$TMP/input/"
# v40: the SEWER water room (DR_WAVE floor + waterZones + the flashlight —
# the environment that reacts to the user light: glints + caustic ring on
# the water) and the TOWN-CENTER TV room (tvNoise paint, all 10 screens).
install -m 644 "$GLB_DIR/DRU0100.glb" "$TMP/input/"
install -m 644 "$ROOT/input/sewer_camdat.json" "$TMP/input/"
install -m 644 "$GLB_DIR/SPU0401.glb" "$TMP/input/"
install -m 644 "$ROOT/input/tv_camdat.json" "$TMP/input/"

# --- W99: the map-message FONT16 atlas (the cutscene subtitles render —
# the OPENING's terminal messages). Missing here = the CI one-click
# cutscene test renders without glyphs AND the package differs from the
# repo boot (input/FONT16.TIM is a tracked asset). ---
if [ -f "$ROOT/input/FONT16.TIM" ]; then
    install -m 644 "$ROOT/input/FONT16.TIM" "$TMP/input/"
else
    echo "package_release.sh: input/FONT16.TIM missing — the map messages render without glyphs (timing still exact)" >&2
fi

# --- W68-a4 fix: the anim testbed. v43 (507d27e) added RUN_ANIMS.sh /
# RUN_ANIMS.bat / ANIMS.md / glbs_anim to BOTH zip lists below but never
# staged them into the packaging dir — zip -q silently skips unmatched
# names (exit 0), so every release zip since v43 shipped WITHOUT the
# animation suite, despite the v43 commit message claiming "The
# package_release.sh copies glbs_anim/ + RUN_ANIMS.{sh,bat} + ANIMS.md
# into both zips". Stage them for real: the .sh targets ./fog_poc (the
# linux zip's binary); the win zip rewrites it for the exe below.
# W99 fix: f704ada deleted animtests/ from the repo (the user's own
# deletion) — the UNCONDITIONAL installs here are what killed EVERY CI
# release after v33.187 ("install: cannot stat 'animtests/RUN_ANIMS.sh'"
# -> exit 1 -> the W98-b cutscene suite NEVER shipped). Stage the
# launchers ONLY when the directory exists; zip -q skips the unstaged
# names silently (proven exit 0), so the zip lists degrade gracefully
# and animtests can return without touching this script again. ---
if [ -f "$ROOT/animtests/RUN_ANIMS.sh" ]; then
    install -m 755 "$ROOT/animtests/RUN_ANIMS.sh" "$TMP/RUN_ANIMS.sh"
    install -m 644 "$ROOT/animtests/RUN_ANIMS.bat" "$TMP/RUN_ANIMS.bat"
    install -m 644 "$ROOT/animtests/ANIMS.md" "$TMP/ANIMS.md"
fi
# V47 audit (W10-A INFO-2 hardening): glbs_anim is the anim-suite corpus —
# the same optional class as animtests above (the two dir deletions that
# actually happened both hit this class). Guard the copy so a future
# deletion degrades gracefully through the zip lists (zip -q skips the
# unstaged name, exit 0 — the W99-a-proven behavior) instead of killing
# CI with a bare "cp: cannot stat" under set -e.
if [ -d "$ROOT/glbs_anim" ]; then
    cp -R "$ROOT/glbs_anim" "$TMP/glbs_anim"
fi

# --- W98: the CUTSCENE suite — the OPENING one-click (the authored room
# THRFF03 + OPEN.DMS + the auto-actor Harry: the letterbox frame, the
# driver script's per-step rate schedule, the map ANM) + the full 44-file
# DMS corpus + the 4 chara GLBs so the Z browser / Tab rows can arm any
# staged scene (the same files the repo boots with). ---
if [ ! -f "$ROOT/input/anim/OPEN.DMS" ]; then
    echo "package_release.sh: input/anim/OPEN.DMS missing — cannot stage the cutscene suite" >&2
    exit 1
fi
mkdir -p "$TMP/input/anim" "$TMP/glbs_chara"
install -m 644 "$ROOT"/input/anim/*.DMS "$TMP/input/anim/"
for f in HB_BASE.ANM HB_M0S00.ANM AR.ANM COC.ANM SRL.ANM; do
    [ -f "$ROOT/input/anim/$f" ] && install -m 644 "$ROOT/input/anim/$f" "$TMP/input/anim/"
done
# V47 audit (W10-A INFO-2 hardening): the cutscene suite is REQUIRED (the
# OPEN.DMS check above hard-exits) — a missing chara corpus must fail
# LOUDLY with intent, not as a bare "install: cannot stat
# 'glbs_chara/*.glb'" under set -e (the same failure signature that hid
# the W99-a breakage for five releases).
ls "$ROOT"/glbs_chara/*.glb >/dev/null 2>&1 || {
    echo "package_release.sh: glbs_chara/*.glb missing — the cutscene suite needs the 4 chara GLBs (the Z browser / Tab rows arm them)" >&2
    exit 1
}
install -m 644 "$ROOT"/glbs_chara/*.glb "$TMP/glbs_chara/"
[ -f "$ROOT/glbs_all/THRFF03.glb" ] || [ -f "$ROOT/glbs/THRFF03.glb" ] || {
    echo "package_release.sh: THRFF03.glb (the OPENING's authored room) not found" >&2
    exit 1
}
THRFF03_SRC="$ROOT/glbs_all/THRFF03.glb"
[ -f "$THRFF03_SRC" ] || THRFF03_SRC="$ROOT/glbs/THRFF03.glb"
install -m 644 "$THRFF03_SRC" "$TMP/input/THRFF03.glb"

# --- the engine ---
if [ "$LINUX_BIN" = "NONE" ] || [ ! -f "$LINUX_BIN" ]; then
    :   # windows-only packaging: no linux binary/zip
else
    install -m 755 "$LINUX_BIN" "$TMP/fog_poc"
fi

# --- one-click runners (THR: shipped camdat; HP0003: hospital camdat) ---
write_run_thr_sh() {
cat > "$TMP/RUN_THR.sh" <<'EOF'
#!/bin/sh
# One-click: the outdoor street scene (fog/snow/night/flashlight demo).
# Deterministic self-test:  ./RUN_THR.sh --test  (writes shots/SELFTEST_THR.png)
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc --glb input/THRF9FD.glb --camdat input/camdat.json \
        --input input --shot t=10.5,file=SELFTEST_THR.png
fi
exec ./fog_poc --glb input/THRF9FD.glb --camdat input/camdat.json --input input
EOF
chmod 755 "$TMP/RUN_THR.sh"
}
write_run_hp_sh() {
cat > "$TMP/RUN_HP0003.sh" <<'EOF'
#!/bin/sh
# One-click: the hospital corridor (interior day env, light snow — the map's
# own field_17=1 boot recipe; MAP3_S00 is snow-compiled, particle.c:64-68).
# Deterministic self-test:  ./RUN_HP0003.sh --test  (writes shots/SELFTEST_HP0003.png)
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc --glb input/HP0003.glb --camdat input/hp_camdat.json \
        --input input --shot t=6,file=SELFTEST_HP0003.png
fi
exec ./fog_poc --glb input/HP0003.glb --camdat input/hp_camdat.json --input input
EOF
chmod 755 "$TMP/RUN_HP0003.sh"
}
write_run_fan_sh() {
cat > "$TMP/RUN_SU0203.sh" <<'EOF'
#!/bin/sh
# One-click: the nightmare-school FAN room (SU0203 — the FAN_HIDE spinRng
# propAnims, verbatim map1_s02.c; night pair {7,4} + Harry's flashlight).
# Deterministic self-test:  ./RUN_SU0203.sh --test  (writes shots/SELFTEST_SU0203.png)
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc --glb input/SU0203.glb --camdat input/fan_camdat.json \
        --input input --shot t=2.0,file=SELFTEST_SU0203.png
fi
exec ./fog_poc --glb input/SU0203.glb --camdat input/fan_camdat.json --input input
EOF
chmod 755 "$TMP/RUN_SU0203.sh"
}
write_run_dr_sh() {
cat > "$TMP/RUN_DRU0100.sh" <<'EOF'
#!/bin/sh
# One-click: the SEWER water pier (DRU0100 — DR_WAVE floor + waterZones;
# the flashlight follows the camera: the glints + the caustic ring react
# to the light as it moves — THE user-light water demo).
# Deterministic self-test:  ./RUN_DRU0100.sh --test (writes shots/SELFTEST_DRU0100.png)
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc --glb input/DRU0100.glb --camdat input/sewer_camdat.json \
        --input input --shot t=6,file=SELFTEST_DRU0100.png
fi
exec ./fog_poc --glb input/DRU0100.glb --camdat input/sewer_camdat.json --input input
EOF
chmod 755 "$TMP/RUN_DRU0100.sh"
}
write_run_tv_sh() {
cat > "$TMP/RUN_SPU0401.sh" <<'EOF'
#!/bin/sh
# One-click: the TOWN-CENTER TV wall (SPU0401 — the tvNoise paint, all
# 10 screens: the LCG static + the channel switching + the flicker).
# Deterministic self-test:  ./RUN_SPU0401.sh --test (writes shots/SELFTEST_SPU0401.png)
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc --glb input/SPU0401.glb --camdat input/tv_camdat.json \
        --input input --shot t=6,file=SELFTEST_SPU0401.png
fi
exec ./fog_poc --glb input/SPU0401.glb --camdat input/tv_camdat.json --input input
EOF
chmod 755 "$TMP/RUN_SPU0401.sh"
}
write_run_bats() {
cat > "$TMP/RUN_THR.bat" <<'EOF'
@echo off
rem One-click: the outdoor street scene (fog/snow/night/flashlight demo).
rem Deterministic self-test:  RUN_THR.bat --test  (writes shots\SELFTEST_THR.png)
cd /d "%~dp0"
if "%1"=="--test" goto test
fog_poc.exe --glb input\THRF9FD.glb --camdat input\camdat.json --input input
goto :eof
:test
fog_poc.exe --glb input\THRF9FD.glb --camdat input\camdat.json --input input --shot t=10.5,file=SELFTEST_THR.png
EOF
cat > "$TMP/RUN_HP0003.bat" <<'EOF'
@echo off
rem One-click: the hospital corridor (interior day env, light snow — the map's
rem own field_17=1 boot recipe; MAP3_S00 is snow-compiled, particle.c:64-68).
rem Deterministic self-test:  RUN_HP0003.bat --test  (writes shots\SELFTEST_HP0003.png)
cd /d "%~dp0"
if "%1"=="--test" goto test
fog_poc.exe --glb input\HP0003.glb --camdat input\hp_camdat.json --input input
goto :eof
:test
fog_poc.exe --glb input\HP0003.glb --camdat input\hp_camdat.json --input input --shot t=6,file=SELFTEST_HP0003.png
EOF
cat > "$TMP/RUN_SU0203.bat" <<'EOF'
@echo off
rem One-click: the nightmare-school FAN room (the FAN_HIDE spinRng propAnims).
rem Deterministic self-test:  RUN_SU0203.bat --test  (writes shots\SELFTEST_SU0203.png)
cd /d "%~dp0"
if "%1"=="--test" goto test
fog_poc.exe --glb input\SU0203.glb --camdat input\fan_camdat.json --input input
goto :eof
:test
fog_poc.exe --glb input\SU0203.glb --camdat input\fan_camdat.json --input input --shot t=2.0,file=SELFTEST_SU0203.png
EOF
cat > "$TMP/RUN_DRU0100.bat" <<'EOF'
@echo off
rem One-click: the SEWER water pier (DRU0100 — the flashlight water demo).
rem Deterministic self-test:  RUN_DRU0100.bat --test  (writes shots\SELFTEST_DRU0100.png)
cd /d "%~dp0"
if "%1"=="--test" goto test
fog_poc.exe --glb input\DRU0100.glb --camdat input\sewer_camdat.json --input input
goto :eof
:test
fog_poc.exe --glb input\DRU0100.glb --camdat input\sewer_camdat.json --input input --shot t=6,file=SELFTEST_DRU0100.png
EOF
cat > "$TMP/RUN_SPU0401.bat" <<'EOF'
@echo off
rem One-click: the TOWN-CENTER TV wall (SPU0401 — the tvNoise paint).
rem Deterministic self-test:  RUN_SPU0401.bat --test  (writes shots\SELFTEST_SPU0401.png)
cd /d "%~dp0"
if "%1"=="--test" goto test
fog_poc.exe --glb input\SPU0401.glb --camdat input\tv_camdat.json --input input
goto :eof
:test
fog_poc.exe --glb input\SPU0401.glb --camdat input\tv_camdat.json --input input --shot t=6,file=SELFTEST_SPU0401.png
EOF
}

write_run_cutscene_sh() {
cat > "$TMP/RUN_CUTSCENE.sh" <<'EOF'
#!/bin/sh
# One-click: the OPENING cutscene (OPEN.DMS on the authored room THRFF03 —
# the DMS camera track + the auto-actor Harry walking + the letterbox frame
# + the driver script's rate schedule + the fade-in; the map ANM plays at
# the 26->72 phase). Z disarms/re-arms, Tab opens the scene browser (the
# 44-file corpus is staged), Left/Right scrub, Up/Down rate.
# Deterministic self-test:  ./RUN_CUTSCENE.sh --test  (writes shots/SELFTEST_CUTSCENE.png)
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc --glb input/THRFF03.glb --cutscene-mode OPEN --input input \
        --shot t=4,file=SELFTEST_CUTSCENE.png
fi
exec ./fog_poc --glb input/THRFF03.glb --cutscene-mode OPEN --input input
EOF
chmod 755 "$TMP/RUN_CUTSCENE.sh"
}
write_run_cutscene_bat() {
cat > "$TMP/RUN_CUTSCENE.bat" <<'EOF'
@echo off
rem One-click: the OPENING cutscene (OPEN.DMS on the authored room THRFF03).
rem Z disarms/re-arms, Tab opens the scene browser (44 scenes staged),
rem Left/Right scrub, Up/Down rate.
rem Deterministic self-test:  RUN_CUTSCENE.bat --test  (writes shots\SELFTEST_CUTSCENE.png)
cd /d "%~dp0"
if "%1"=="--test" goto test
fog_poc.exe --glb input\THRFF03.glb --cutscene-mode OPEN --input input
goto :eof
:test
fog_poc.exe --glb input\THRFF03.glb --cutscene-mode OPEN --input input --shot t=4,file=SELFTEST_CUTSCENE.png
EOF
}

cat > "$TMP/README.txt" <<'EOF'
Silent Hill 1 PoC — one-click test build (see TESTING.md).
  Linux/macOS :  ./RUN_THR.sh        (street demo)   ./RUN_HP0003.sh
                 ./RUN_SU0203.sh    (nightmare-school FAN demo)
                 ./RUN_DRU0100.sh   (SEWER water + the flashlight demo)
                 ./RUN_SPU0401.sh   (town-center TV wall demo)
                 ./RUN_CUTSCENE.sh  (the OPENING cutscene — Harry walks,
                 the letterbox frame, the camera track; Z disarms, Tab
                 browses the 44 staged scenes, Left/Right scrub)
  Windows     :  RUN_THR.bat                          RUN_HP0003.bat
                 RUN_SU0203.bat    RUN_DRU0100.bat    RUN_SPU0401.bat
                 RUN_CUTSCENE.bat
Deterministic self-test (renders a PNG, no window):
  ./RUN_THR.sh --test ; ./RUN_HP0003.sh --test ; ./RUN_SU0203.sh --test
  ./RUN_DRU0100.sh --test ; ./RUN_SPU0401.sh --test
  ./RUN_CUTSCENE.sh --test
This project is 100% AI Slop / Vibe Coded and is non-commercial.
CODE is GPL; included assets are NOT — they are copyrighted by Konami,
non-commercial use only. See ACKNOWLEDGEMENTS.md.
EOF

for f in TESTING.md ACKNOWLEDGEMENTS.md TOOLS.md; do
    [ -f "$ROOT/$f" ] && install -m 644 "$ROOT/$f" "$TMP/"
done

write_run_thr_sh
write_run_hp_sh
write_run_fan_sh
write_run_dr_sh
write_run_tv_sh
write_run_cutscene_sh
write_run_bats
write_run_cutscene_bat

# --- the Linux zip (sh runners + binary + docs; .bat dropped) ---
if [ "$LINUX_BIN" != "NONE" ] && [ -f "$LINUX_BIN" ]; then
    rm -f "$OUT/sh1x-poc-$TAG-linux.zip"
    ( cd "$TMP" && zip -q -r "$OUT/sh1x-poc-$TAG-linux.zip" \
        README.txt TESTING.md ACKNOWLEDGEMENTS.md TOOLS.md \
        RUN_THR.sh RUN_HP0003.sh RUN_SU0203.sh RUN_DRU0100.sh RUN_SPU0401.sh \
        RUN_CUTSCENE.sh \
        RUN_ANIMS.sh ANIMS.md glbs_anim glbs_chara \
        fog_poc input )
fi
rm -f "$TMP/RUN_THR.sh" "$TMP/RUN_HP0003.sh" "$TMP/RUN_SU0203.sh" \
      "$TMP/RUN_DRU0100.sh" "$TMP/RUN_SPU0401.sh" "$TMP/RUN_CUTSCENE.sh"

if [ -n "$WIN_BIN" ] && [ -f "$WIN_BIN" ]; then
    install -m 755 "$WIN_BIN" "$TMP/fog_poc.exe"
    # Windows zip keeps the .bat runners and .sh companions for
    # Git-Bash/WSL users (they invoke fog_poc.exe); rebuild the .sh
    # (the linux zip step consumed them) pointing at the exe:
    cat > "$TMP/RUN_THR.sh" <<'EOF'
#!/bin/sh
# Git-Bash/WSL runner for the Windows build.
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc.exe --glb input/THRF9FD.glb --camdat input/camdat.json --input input --shot t=10.5,file=SELFTEST_THR.png
fi
exec ./fog_poc.exe --glb input/THRF9FD.glb --camdat input/camdat.json --input input
EOF
    chmod 755 "$TMP/RUN_THR.sh"
    cat > "$TMP/RUN_HP0003.sh" <<'EOF'
#!/bin/sh
# Git-Bash/WSL runner for the Windows build.
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc.exe --glb input/HP0003.glb --camdat input/hp_camdat.json --input input --shot t=6,file=SELFTEST_HP0003.png
fi
exec ./fog_poc.exe --glb input/HP0003.glb --camdat input/hp_camdat.json --input input
EOF
    chmod 755 "$TMP/RUN_HP0003.sh"
    cat > "$TMP/RUN_SU0203.sh" <<'EOF'
#!/bin/sh
# Git-Bash/WSL runner for the Windows build (nightmare-school FAN room).
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc.exe --glb input/SU0203.glb --camdat input/fan_camdat.json --input input --shot t=2.0,file=SELFTEST_SU0203.png
fi
exec ./fog_poc.exe --glb input/SU0203.glb --camdat input/fan_camdat.json --input input
EOF
    chmod 755 "$TMP/RUN_SU0203.sh"
    cat > "$TMP/RUN_DRU0100.sh" <<'EOF'
#!/bin/sh
# Git-Bash/WSL runner for the Windows build (SEWER water pier).
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc.exe --glb input/DRU0100.glb --camdat input/sewer_camdat.json --input input --shot t=6,file=SELFTEST_DRU0100.png
fi
exec ./fog_poc.exe --glb input/DRU0100.glb --camdat input/sewer_camdat.json --input input
EOF
    chmod 755 "$TMP/RUN_DRU0100.sh"
    cat > "$TMP/RUN_SPU0401.sh" <<'EOF'
#!/bin/sh
# Git-Bash/WSL runner for the Windows build (town-center TV wall).
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc.exe --glb input/SPU0401.glb --camdat input/tv_camdat.json --input input --shot t=6,file=SELFTEST_SPU0401.png
fi
exec ./fog_poc.exe --glb input/SPU0401.glb --camdat input/tv_camdat.json --input input
EOF
    chmod 755 "$TMP/RUN_SPU0401.sh"
    # W68-a4: the win zip's RUN_ANIMS.sh for Git-Bash/WSL users — point the
    # staged linux runner at the exe (same treatment as RUN_THR.sh above)
    # W99 fix: guarded the same way as the staging block — an unguarded sed
    # on the deleted animtests/ source would emit an EMPTY (broken) runner.
    if [ -f "$ROOT/animtests/RUN_ANIMS.sh" ]; then
        sed 's|\./fog_poc |./fog_poc.exe |g' "$ROOT/animtests/RUN_ANIMS.sh" \
            > "$TMP/RUN_ANIMS.sh"
        chmod 755 "$TMP/RUN_ANIMS.sh"
    fi
    # W98: the win zip's RUN_CUTSCENE.sh (Git-Bash/WSL) — the exe form
    cat > "$TMP/RUN_CUTSCENE.sh" <<'EOF'
#!/bin/sh
# Git-Bash/WSL runner for the Windows build (the OPENING cutscene).
cd "$(dirname "$0")"
if [ "${1:-}" = "--test" ]; then
    exec ./fog_poc.exe --glb input/THRFF03.glb --cutscene-mode OPEN --input input --shot t=4,file=SELFTEST_CUTSCENE.png
fi
exec ./fog_poc.exe --glb input/THRFF03.glb --cutscene-mode OPEN --input input
EOF
    chmod 755 "$TMP/RUN_CUTSCENE.sh"
    ( cd "$TMP" && zip -q -r "$OUT/sh1x-poc-$TAG-win.zip" \
        README.txt TESTING.md ACKNOWLEDGEMENTS.md TOOLS.md \
        RUN_THR.bat RUN_HP0003.bat RUN_SU0203.bat RUN_DRU0100.bat RUN_SPU0401.bat \
        RUN_CUTSCENE.bat \
        RUN_THR.sh RUN_HP0003.sh RUN_SU0203.sh RUN_DRU0100.sh RUN_SPU0401.sh \
        RUN_CUTSCENE.sh \
        RUN_ANIMS.bat RUN_ANIMS.sh ANIMS.md glbs_anim glbs_chara \
        fog_poc.exe input )
fi

echo "=== zips ==="
ls -la "$OUT"/sh1x-poc-$TAG-*.zip 2>/dev/null || echo "(no zips produced: no linux binary, no windows binary)"
if [ -f "$OUT/sh1x-poc-$TAG-linux.zip" ]; then
    echo "=== contents (linux) ==="
    unzip -l "$OUT/sh1x-poc-$TAG-linux.zip"
fi
if [ -f "$OUT/sh1x-poc-$TAG-win.zip" ]; then
    echo "=== contents (win) ==="
    unzip -l "$OUT/sh1x-poc-$TAG-win.zip"
fi
