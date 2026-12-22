# Cutscene harnesses (W137)

Host programs that `#include` the port's own `src/fog_poc.c`, drive its real loader and step walk, and compare it with the engine. `ref/` holds the DMS getters from the decomp's `src/bodyprog/chara/dms.c`, verbatim.

```
make                      # PORT=/path/to/another/src/fog_poc.c to test another tree
```

Two boot routes behave differently, so test both:

- **Room GLB:** run from a directory that contains `glbs_all/` and `glbs_chara/`.
- **Loose file:** run from an *empty* directory with `DMS_DIR` set to `input/anim`. If a room GLB is reachable, its embed wins over the loose file.

`FEED_TRUTH` points at `feedtruth.txt`.

| Program | Arguments | What it answers |
|---|---|---|
| `camera_per_tick` | `glb\|loose TICKS [NAME]` | Does the port's camera equal `Dms_CameraTargetsGet` on every tick the engine feeds, on the DMS file the engine selects at that step, and is it left alone on every other tick? |
| `step_walk` | `glb\|loose NAME TICKS` | Every step change with its tick, timer and DMS file |
| `call_times` | `NAME TICKS` | The walk's own log lines, stamped with tick, timer and step |
| `waits` | - | Ticks spent in every stand-alone wait against `delay < n * 136` |
| `never_ends` | `0\|1 TICKS [NAME]` | Which cutscenes never finish, with the mixer off (0) or running (1) |
| `off_timer` | - | How far actors would jump when the timer goes negative |
| `projection` | - | Ticks where the zoom differs from what the engine wrote |
| `getters` | - | Every camera and actor sample of all 44 files, port against `ref/` |
| `stress` | `ROUNDS` | AddressSanitizer and UBSan over random cut-offs, re-arms and switches |
| `walk_ticks` | `NAME TICKS FILE` | The step walk, one line per tick, in the format of `truth/` |

Data tools:

- `feedtruth.py` derives `feedtruth.txt` from the decomp: which driver functions feed the camera.
- `embed_vs_table.py` compares the rows embedded in the room GLBs with `driver_semantics.json`.
- `overlay_stubs.py DIR` rebuilds stand-in `VIN/*.BIN` files from `driver_semantics.json`, so `gen_driver_semantics.py --rip-root DIR` can run without the disc. `json_diff.py` compares two outputs.

The scripts that read the decomp need `SH1_DECOMP`.

Two traps, both hit while writing these:

- Compare against the file the **engine** selects, not the one the port has loaded. The first version did the latter and passed six finale cutscenes that were reading the wrong file.
- Mix audio while walking. Otherwise voice lines never end and the steps that wait for them never release.

## `truth/`: the game's own driver functions

`truth/` compiles the decomp's cutscene drivers for the host and runs them tick by tick, with the game's real message, fade, border, BGM and sound-task code around them. It answers what the port is measured against: which step runs on which tick, what the timer reads, and which calls are made.

```
cd truth
export SH1_DECOMP=/path/to/silent-hill-decomp
bash setup.sh                           # builds bin/truth_<map>, about half a minute
bin/truth_map2_s01 CHRC 9000            # T_QUIET=1 prints only step changes and calls
python3 runall.py                       # every cutscene, into log/
../walk_ticks CHRC 9000 port/CHRC       # the same from the port
python3 cmp.py port; python3 dif.py port CHRC
```

A line holds: name, function group, tick, step before, step after (-9 is the end), timer in Q12, calls.

What is real and what is not:

- Real, compiled from the decomp unchanged: the drivers, `events_util.c`, `map_msg.c`, `text_draw.c`, `fade.c`, `cutscene_border.c`, `bgm_utils.c`, `song_control.c`, `sd_call.c`, and the shared `Event_CutsceneTimerAdvance`.
- The CD drive follows swanstation's seek times (`cdrom.cpp:709`), using the disc positions in the decomp's tables. `T_SDFAST=1` answers every voice request on the next tick instead, which is closer to how the port behaves.
- Animations are not simulated: a wait for one ends after `T_ANIM` ticks (30 by default). Do not compare the length of those steps.
- Drawing, collision and file loading are stubs. Reads through null pointers return zero, as they do on the console.
