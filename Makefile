# Silent Hill fog+snow PoC — GLTF-native edition
# Linux/POSIX build. No dependencies beyond libc/libm.
# zlib (PNG output compression) and SDL2/X11 (window) are loaded at runtime
# via dlopen when present — never build-time requirements.

CC      ?= cc
CFLAGS  ?= -O2 -std=c99 -Wall -Wextra -Wno-unused-parameter
LDFLAGS ?= -lm

SRC = src/fog_poc.c
# The unity-build components the stub #includes (SET-COMPLETE; the list
# order is NOT the stub's include order — fog_poc.c owns that — and
# src/sh1_worldobj.c is TU-nested inside sh1_mapdata.c, not stub-included;
# W186-J: the old 'in stub include order' claim was false).
# (W81-a8: the count in this comment went stale twice — stated 26 while the
# list carried 27 after the 8fbbdfb3e0 DMS commit, then 28 after MapDataRun;
# the count is dropped for good; see Makefile.mingw for the same fix.)
# (W68-a1: since the W66/W67 core separation these are the engine's real
# sources — the stub itself never changes, so without them as prerequisites
# NO component edit ever triggered a rebuild: make silently served a stale
# binary. Same bug class as V41 E-7 below, reintroduced by the split.)
COMPONENTS = src/sh1_platform.c src/sh1_perf.c src/sh1_json.c src/sh1_inflate.c \
    src/sh1_math.c src/sh1_scene.c src/sh1_sh1x_ot.c src/sh1_camdat.c \
    src/sh1_camera.c src/sh1_fog.c src/sh1_env.c src/sh1_gte.c src/sh1_billboard.c \
    src/sh1_snow.c src/sh1_rain.c src/sh1_dms.c src/sh1_fire.c src/sh1_glass.c src/sh1_acid.c src/sh1_smoke.c src/sh1_drool.c src/sh1_ufo.c src/sh1_blood.c src/sh1_weaponfx.c src/sh1_lightning.c src/sh1_raster.c src/sh1_lens_flare.c \
    src/sh1_render.c src/sh1_anm.c src/sh1_tvnoise.c src/sh1_fx_pass.c src/sh1_audio.c src/sh1_water.c \
    src/sh1_tim_viewer.c src/sh1_playback_selfview.c src/sh1_preview.c \
    src/sh1_hud.c src/sh1_mapdata.c src/sh1_vcam.c src/sh1_main.c \
    src/sh1_bgm.c src/sh1_glyph.c src/sh1_mapmsg.c \
    src/sh1_worldobj.c
BIN = fog_poc

all: $(BIN)

# all 8 local headers fog_poc.c includes (V41 E-7: was 2-of-8, so editing
# e.g. rain_tim_data.h never triggered a rebuild) + the sh1_*.c components
# the stub unity-includes (W68-a1: same class as E-7 — without them, editing
# any component left the stale binary in place; see COMPONENTS) + the
# component-owned local header sh1_gte.h (same E-7 class: it is included by
# src/sh1_gte.c, not the stub, so without it editing the seam header would
# not rebuild)
# W102 A1-F4: the header prerequisite list missed the W83/W87 additions
# (acid/smoke/bld_ripple) — the same E-7 stale-binary class the list exists
# to prevent (editing those headers never triggered a rebuild); + the drool
# header (this wave).
# W128-D: the same E-7 class for the generated/component-owned headers that
# are included by sh1_anm.c and sh1_dms.c, not by the stub: editing
# sh1_anm_npc_infos.h / sh1_anm_map_infos.h / sh1_npc_state_map.h /
# sh1_dms_dr_tab.h left `make` serving the stale binary (verified: the
# W128-C header regeneration made `make` report "Nothing to be done" while
# the binary predated the header). They are prerequisites now.
# W134-A9: the same class for sh1_audio.c's own header (sh1_audio_sfx.h,
# the SFX dispatch API surface) — included by the component, not the stub.
# W181: the same class for sh1_dms.c's cadence table (sh1_dms_cad_tab.h,
# the generated per-step walk grid — included by the component, not the
# stub).
# W186-C: the same class for the two headers every earlier sweep missed:
# sh1_anm.h (the ANM API header — included by sh1_anm.c, sh1_dms.c and
# sh1_main.c, all components; W128-D added its GENERATED siblings
# anm_map_infos/anm_npc_infos but not the API header itself) and
# sh1_player_state_map.h (sh1_dms.c's generated player state table —
# the npc_state/enemy_state siblings were added, the player one was
# not). Editing/regenerating either left the stale binary.
# W236: src/sh1_reverb.h (sh1_audio.c's convolver transcription header —
# included by the component AND the law-gate harness; the same E-7
# stale-binary class: editing it must rebuild the binary).
$(BIN): $(SRC) $(COMPONENTS) src/snow_tim_data.h src/rain_tim_data.h \
    src/flare_tim_data.h src/dr_wave_data.h src/water_tim_data.h \
    src/tv_tim_data.h src/fire_tim_data.h src/glass_tim_data.h src/sh_sine_table.h src/sh_font8.h \
    src/acid_tim_data.h src/smoke_tim_data.h src/bld_ripple_data.h src/drool_tim_data.h \
    src/ufo_tim_data.h src/blood_bld_data.h \
    src/elast_tim_data.h src/sh1_lightning.h \
    src/sh1_gte.h src/sh1_vcam.h src/sh1_glyph.h src/sh1_perf.h \
    src/sh1_anm_map_infos.h src/sh1_anm_npc_infos.h \
    src/sh1_npc_state_map.h src/sh1_npc_enemy_state_map.h src/sh1_dms_dr_tab.h \
    src/sh1_audio_sfx.h src/sh1_cutscene_border_tab.h src/sh1_dms_cad_tab.h \
    src/sh1_anm.h src/sh1_player_state_map.h \
    src/sh1_npc_anim_sfx.h src/sh1_log.h \
    src/sh1_reverb.h
	$(CC) $(CFLAGS) -o $(BIN) $(SRC) $(LDFLAGS)

clean:
	rm -f $(BIN)

# W236: the SPU reverb CONVOLVER LAW GATE — the verbatim C transcription
# (src/sh1_reverb.h, swanstation src/core/spu.c:806-951) against the
# INDEPENDENT Python transcription (tools/rev_law_gate.py): the game's
# ROOM preset + impulse + 95 fuzz cases x 2048 frames; per-frame
# post-volume outputs AND the FNV-1a of the final 512K RAM must all
# match (96/96). -Wno-unused-function: the harness drives
# arm/set_volumes/process directly, the mix-attach helpers
# (tick_mono/set_depth) are unused in it — the repo's harness precedent
# is tools/tests/lightning_family_test.c. The vectors land in /tmp (the
# gate writes vectors.bin/out.bin in its CWD), never in the tree.
rev_law_gate: tools/rev_law_gate.c tools/rev_law_gate.py src/sh1_reverb.h
	cc -O2 -std=c99 -Wall -Wextra -Wno-unused-function -Isrc \
	   -o /tmp/rev_law_gate tools/rev_law_gate.c
	cd /tmp && python3 -I $(CURDIR)/tools/rev_law_gate.py all \
	    /tmp/rev_law_gate

.PHONY: all clean rev_law_gate
