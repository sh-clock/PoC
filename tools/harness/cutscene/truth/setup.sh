#!/bin/bash
# setup.sh : build every truth program from the decomp checkout in $SH1_DECOMP (about two minutes)
set -e; cd "$(dirname "$0")"; : ${SH1_DECOMP:?path of the decomp checkout}
bash prep.sh; ln -sfn "$SH1_DECOMP/src" src
sed 's/-O1/-O0/' cc1.sh > cc0.sh
for f in $(cat files.txt); do echo "bash cc0.sh src/maps/$f obj/$(basename $f .c).o $(dirname $f | tr a-z A-Z)"; done | xargs -P 4 -I{} sh -c "{}" 2>/dev/null
B=src/bodyprog
for f in $B/events/events_util $B/text/map_msg $B/text/text_draw $B/screen/fade $B/events/bgm_utils $B/sound/song_control $B/sound/sd_dat src/main/file_info; do bash cc1.sh $f.c obj/$(basename $f).o; done 2>/dev/null
bash cc1.sh $B/screen/cutscene_border.c obj/cutscene_border.o "" "" autofn
bash cc1.sh $B/sound/sd_call.c obj/sd_call.o "" "" nostatic
bash cc1.sh truth.c obj/truth.o MAP7_S02; bash cc1.sh adv.c obj/adv.o MAP7_S02; ar rcs obj/libadv.a obj/adv.o
gcc -c -g -w host.c -o obj/host.o
python3 build.py "$@"
