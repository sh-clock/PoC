/* print every (tick, fn, step) transition of the real walk for one cutscene, both routes */
#define main fog_poc_main
#include PORT
#undef main
#include "paths.h"
int main(int argc,char**argv){ int loose=!strcmp(argv[1],"loose"); const char*name=argv[2]; int n=atoi(argv[3]); char p[256];
  if(loose)snprintf(p,sizeof p,"%s",h_dms(name)); else snprintf(p,sizeof p,"%s",name);
  Sh1DmsPlayer*pl=&g_cutPlayer; memset(pl,0,sizeof*pl); if(!sh1_dms_load(&pl->dms,p)){fprintf(stderr,"load fail\n");return 1;}
  sh1_dms_player_init(pl,1.0); sh1_dms_driver_attach(pl); int ls=-999,lf=-999; char lb[64]="";
  for(int k=0;k<n&&!pl->ended;k++){ sh1_dms_player_step(pl,1.0/30.0); { static short pcm[2048]; int n=g_audioRate/30; while(n>0){int m=n>1024?1024:n; mix_frame_at(pcm,m); n-=m;} } char act[64]; dms_base_name(pl->dms.path,act,sizeof act);
    if(pl->semStep!=ls||pl->semFnIdx!=lf||strcmp(act,lb)){ fprintf(stderr,"@@ tick %5d fn %d step %3d timer %8.3f dms %s\n",k,pl->semFnIdx,pl->semStep,pl->timerQ12/4096.0,act); ls=pl->semStep; lf=pl->semFnIdx; snprintf(lb,sizeof lb,"%s",act);} }
  fprintf(stderr,"@@ ended=%d at timer %.3f maxstep %d\n",pl->ended,pl->timerQ12/4096.0,pl->semMaxStep[0]); return 0; }
