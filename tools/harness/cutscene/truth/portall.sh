#!/bin/bash
# portall.sh BUILD CWD OUT : one log per cutscene from the port's walk
mkdir -p $3; R=$PWD; cd $2
for n in $(python3 -c "import json;print(*sorted(json.load(open("'$R/../../../driver_semantics.json'"))['drivers']))"); do echo $n; done | xargs -P 4 -I{} sh -c "timeout 100 $1/walk_ticks {} 20000 $3/{} >/dev/null 2>&1"
