# README of sh-clock/harnesses at 8bd5627 (before the move of 24 Dec 2026)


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
