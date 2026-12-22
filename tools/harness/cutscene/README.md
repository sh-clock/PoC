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

Data tools:

- `feedtruth.py` derives `feedtruth.txt` from the decomp: which driver functions feed the camera.
- `embed_vs_table.py` compares the rows embedded in the room GLBs with `driver_semantics.json`.
- `overlay_stubs.py DIR` rebuilds stand-in `VIN/*.BIN` files from `driver_semantics.json`, so `gen_driver_semantics.py --rip-root DIR` can run without the disc. `json_diff.py` compares two outputs.

The scripts that read the decomp need `SH1_DECOMP`.

Two traps, both hit while writing these:

- Compare against the file the **engine** selects, not the one the port has loaded. The first version did the latter and passed six finale cutscenes that were reading the wrong file.
- Mix audio while walking. Otherwise voice lines never end and the steps that wait for them never release.
