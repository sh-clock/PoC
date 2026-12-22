/* when (tick, timer) does the port's walk fire what? prints the walk's own log lines stamped with the tick (audio drained) */
#define main fog_poc_main
#include PORT
#undef main
#include "paths.h"
#include <unistd.h>
int main(int argc,char**argv){ const char*name=argv[1]; int n=atoi(argv[2]); Sh1DmsPlayer*pl=&g_cutPlayer; memset(pl,0,sizeof*pl);
  if(!sh1_dms_load(&pl->dms,name)){fprintf(stderr,"load fail\n");return 1;} sh1_dms_player_init(pl,1.0); sh1_dms_driver_attach(pl); setvbuf(stdout,0,_IONBF,0);
  for(int k=0;k<n&&!pl->ended;k++){ printf("@T %d %.3f step %d xa %d\n",k,pl->timerQ12/4096.0,pl->semStep,sh1_audio_dialogue_xa_active()); sh1_dms_player_step(pl,1.0/30.0); static short pcm[2048]; int m=g_audioRate/30; while(m>0){int q=m>1024?1024:m; mix_frame_at(pcm,q); m-=q;} }
  return 0; }
