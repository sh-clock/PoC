/* which cutscenes never reach their END when nothing drains the mixer (Android, or a desktop session with no audio device)? */
#define main fog_poc_main
#include PORT
#undef main
#include "paths.h"
int main(int argc,char**argv){ int mix=atoi(argv[1]); int cap=atoi(argv[2]); const char*only=argc>3?argv[3]:0; char name[32],mask[16],line[400]; FILE*tf=h_truth(); freopen("/dev/null","w",stdout); int hang=0,n=0;
  while(fgets(line,sizeof line,tf)){ if(sscanf(line,"%31s %15s",name,mask)!=2)continue; if(only&&strcmp(only,name))continue; Sh1DmsPlayer*pl=&g_cutPlayer; memset(pl,0,sizeof*pl);
    for(int i=0;i<g_voiceCount;i++)g_voices[i].playing=0;
    if(!sh1_dms_load(&pl->dms,name)){fprintf(stderr,"load fail %s\n",name);continue;} sh1_dms_player_init(pl,1.0); sh1_dms_driver_attach(pl); int k; n++;
    int ls=-9,since=0; for(k=0;k<cap&&!pl->ended;k++){ sh1_dms_player_step(pl,1.0/30.0); if(pl->semStep!=ls){ls=pl->semStep;since=k;} if(mix){ static short pcm[2048]; int m=g_audioRate/30; while(m>0){int q=m>1024?1024:m; mix_frame_at(pcm,q); m-=q;} } }
    if(!pl->ended){hang++; fprintf(stderr,"HANG %-9s fn %d step %d since tick %d (%.1f s); xa_active=%d; audio gates %d\n",name,pl->semFnIdx,pl->semStep,since,since/30.0,sh1_audio_dialogue_xa_active(),pl->semAGatesN);} }
  fprintf(stderr,"== mixer %s: %d of %d cutscenes never end within %d ticks\n",mix?"running":"NOT running",hang,n,cap); return 0; }
