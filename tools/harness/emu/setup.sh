#!/bin/bash
# setup.sh OUTDIR : builds the original-code emulator. SH1_DECOMP = decomp checkout, SWAN = swanstation checkout
set -e; H=$(cd $(dirname $0) && pwd); O=${1:?output folder}; mkdir -p $O/gte; python3 $H/link_main.py $O; python3 $H/offs.py $O; cp $O/offs.h $O/gte/
cp ${SWAN:?swanstation checkout}/src/core/gte.cpp $SWAN/src/core/gte.h $SWAN/src/core/gte_types.h $H/gte_shim/*.h $O/gte/
g++ -std=c++17 -O2 -w -fpermissive -ffunction-sections -I$O/gte -I$SWAN/src -c -o $O/gte.o $O/gte/gte.cpp
g++ -std=c++17 -O2 -g -w -I$O/gte -I$SWAN/src -ffunction-sections -Wl,--gc-sections -o $O/emu $H/emu.cpp $O/gte.o; echo "built $O/emu"
