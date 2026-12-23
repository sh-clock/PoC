#!/bin/bash
# port_state.sh TREE OUTBIN : the port's own program with one line per actor and tick after dump_cs_tick's character update (E_STATE=file)
set -e; T=$1; O=$2; B=$(mktemp -d /var/tmp/ps.XXXX); cp -r $T/src $B/src; cp $(dirname $0)/port_state.inc $B/src/
python3 - $B/src/sh1_main.c <<'PY'
import sys
p=sys.argv[1]; s=open(p).read(); a='        sh1_chara_tick(1.0 / 30.0, &g_cutPlayer);\n'; assert s.count(a)==1; s=s.replace(a,'        h_anim();\n'+a+'        h_state();\n')
# the player's animation script of the live loop (playback_step), copied verbatim
q=open(sys.argv[1].replace('sh1_main.c','sh1_playback_selfview.c')).read(); m1='sh1_perf_enter(SH1_PERF_ANIM_SCRIPT);'; m2='sh1_perf_exit();   /* W128-F: ANIM_SCRIPT */'
blk=q[q.index(m1)+len(m1):q.index(m2)] if m1 in q else ''
open(sys.argv[1].replace('sh1_main.c','port_anim.inc'),'w').write('static void h_anim(void) { struct { Sh1DmsPlayer *cut; } o = { &g_cutPlayer }, *ovr = &o; (void)ovr;\n'+blk+'\n}\n')
b='        sh1_dms_player_step(&g_cutPlayer, 1.0 / 30.0);\n'; assert s.count(b)==1; s=s.replace(b,'        h_in = g_cutPlayer.semStep; h_fn = g_cutPlayer.semFnIdx;\n'+b)
i=s.index('static void dump_cs_tick('); s=s[:i]+'#include "port_state.inc"\n#include "port_anim.inc"\n'+s[i:]; open(p,'w').write(s)
PY
cc -O2 -std=c99 -w -o $O $B/src/fog_poc.c -lm; rm -rf $B
