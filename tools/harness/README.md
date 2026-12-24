# Harness tools of the W137 audit (cutscene engine)

- `cutscene/` — host programs that include the port's `src/fog_poc.c` and compare it with the engine (see its README.md).
- `emu/` — the original BODYPROG and map overlays in an R3000A interpreter (see sh-clock/harnesses `cutscene-emulator/README.md`).
- `tools/portall.sh BINDIR HARNESSDIR RUNDIR OUTDIR` — the port's step walk (`walk_ticks`) for every cutscene, one log each. It replaces `cutscene/truth/portall.sh`, whose relative path to `driver_semantics.json` no longer resolves inside a worktree.
