/* the port's cutscene walk, one line per tick in the format of the truth harness: NAME grp tick stepIn stepOut timerQ12 */
#define main fog_poc_main
#include PORT
#undef main
#include "paths.h"
int main(int argc,char**argv){ const char*name=argv[1]; int n=argc>2?atoi(argv[2]):20000; static Sh1DmsPlayer*pl; FILE*o=fopen(argc>3?argv[3]:"/dev/stdout","w"); if(!getenv("LOG")) freopen("/dev/null","w",stdout);
  pl=&g_cutPlayer; memset(pl,0,sizeof*pl); if(!sh1_dms_load(&pl->dms,name)){fprintf(stderr,"load fail\n");return 1;}
  sh1_dms_player_init(pl,1.0); sh1_dms_driver_attach(pl); int cut=getenv("NOAUDIO")!=0;
  for(int k=0;k<n&&!pl->ended;k++){ int in=pl->semStep,g=pl->semFnIdx; sh1_dms_player_step(pl,1.0/30.0);
    if(!cut){ static short pcm[2048]; int m,r=g_audioRate/30; while(r>0){ m=r>1024?1024:r; mix_frame_at(pcm,m); r-=m; } }
    fprintf(o,"%s %d %5d %3d %3d %8d\n",name,g,k,in,pl->semStep,pl->timerQ12); }
  fprintf(o,"%s END %d timer %d\n",name,pl->ended,pl->timerQ12); fclose(o); return 0; }
