#!/bin/bash
# portall.sh BINDIR HARNESSDIR RUNDIR OUTDIR : the port's walk for every cutscene, one log each
BIN=$1; H=$2; RUN=$3; OUT=$4; mkdir -p $OUT
for n in $(python3 -c "import json;print(*sorted(json.load(open('$SEM'))['drivers']))"); do echo $n; done | xargs -P 2 -I{} sh -c "cd $RUN && SH1_VIN=$RIP/VIN CORPUS=$RUN ROOMS=$RUN/glbs_all timeout 120 $H/walk_ticks {} 20000 $OUT/{} >/dev/null 2>&1"
ls $OUT | wc -l
