/* while g_Cutscene_Timer < 0 the engine reads no actor TRS (every driver's post-switch block, map0_s00_2.c:226). What does the port's sampler
 * (sh1_chara_tick's own call: dms_character_transform_get_by_idx at timerQ12) return there, vs the last fed sample? */
#define main fog_poc_main
#include PORT
#undef main
#include "paths.h"
int main(void){ char name[32],mask[16],line[400]; FILE*tf=h_truth(); freopen("/dev/null","w",stdout); int nj=0,n=0;
 while(fgets(line,sizeof line,tf)){ if(sscanf(line,"%31s %15s",name,mask)!=2)continue; Sh1DmsPlayer*pl=&g_cutPlayer; memset(pl,0,sizeof*pl); if(!sh1_dms_load(&pl->dms,name))continue; sh1_dms_player_init(pl,1.0); sh1_dms_driver_attach(pl); n++;
   int32_t last[16][3]={{0}}; int have=0; int offmid=0; double maxj=0; char who[8]=""; double endj=0; char ew[8]="";
   for(int k=0;k<15000&&!pl->ended;k++){ sh1_dms_player_step(pl,1.0/30.0); static short pcm[2048]; int m=g_audioRate/30; while(m>0){int q=m>1024?1024:m; mix_frame_at(pcm,q); m-=q;}
     for(int a=0;a<pl->dms.charaCount&&a<16;a++){ if(!strncmp(pl->dms.charas[a].name,"LIGH",4)||!strncmp(pl->dms.charas[a].name,"L_IN",4))continue; int32_t p[3],r[3]; dms_character_transform_get_by_idx(p,r,a,pl->timerQ12,&pl->dms);
        if(pl->timerQ12>=0){memcpy(last[a],p,12); if(a==pl->dms.charaCount-1||1)have=1;} else if(have){ double d=hypot(p[0]-last[a][0],p[2]-last[a][2])/4096.0; if(!pl->ended){offmid++; if(d>maxj){maxj=d;snprintf(who,8,"%.4s",pl->dms.charas[a].name);}} else if(d>endj){endj=d;snprintf(ew,8,"%.4s",pl->dms.charas[a].name);} } } }
   if(endj>0.05||maxj>0.05){nj++; fprintf(stderr,"%-9s actor jump at the END: %6.2f m (%s)%s",name,endj,ew,offmid?"":"\n"); if(offmid)fprintf(stderr,"; mid-cutscene off-window: %.2f m (%s)\n",maxj,who);} }
 fprintf(stderr,"== %d of %d cutscenes: an actor jumps when the timer goes negative\n",nj,n); return 0; }
