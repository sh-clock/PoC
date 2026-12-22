/* vcWork.geom_screen_dist: the engine writes Dms_CameraTargetsGet's return only on the driver's feed ticks and resets it to 224 at the END
 * (vcReturnPreAutoCamWork, vc_main.c:259-270); the port's playback writes dms_camera_targets_get(timer) on EVERY tick (sh1_playback_selfview.c).
 * (the no-flag border zoom is outside this comparison) */
#define main fog_poc_main
#include PORT
#undef main
#include "paths.h"
int main(void){ char name[32],mask[16],line[400]; FILE*tf=h_truth(); freopen("/dev/null","w",stdout); int nb=0,n=0;
 while(fgets(line,sizeof line,tf)){ if(sscanf(line,"%31s %15s",name,mask)!=2)continue; Sh1DmsPlayer*p=&g_cutPlayer; memset(p,0,sizeof*p); if(!sh1_dms_load(&p->dms,name))continue; sh1_dms_player_init(p,1.0); sh1_dms_driver_attach(p); n++;
  int eng=224,badmid=0,maxd=0,last=0; int32_t a[3],b[3],pr; int k; for(k=0;k<15000&&!p->ended;k++){ sh1_dms_player_step(p,1.0/30.0); static short pcm[2048]; int m=g_audioRate/30; while(m>0){int q=m>1024?1024:m; mix_frame_at(pcm,q); m-=q;}
     if(p->ended)break; int src=sh1_dms_camera_targets(p,a,b,&pr); if(src==1){eng=pr;last=pr;} int port=dms_camera_targets_get(a,b,p->timerQ12,&p->dms); if(port!=eng){badmid++; int d=abs(port-eng); if(d>maxd)maxd=d;} }
  int after=dms_camera_targets_get(a,b,p->timerQ12,&p->dms); int badend=p->ended&&after!=224; if(badmid||badend){nb++; fprintf(stderr,"%-9s during: %4d of %4d ticks wrong (by up to %d); after the END: port %d, engine 224 (last shot %d)\n",name,badmid,k,maxd,after,last);} }
 fprintf(stderr,"== %d of %d cutscenes get a wrong projection at some point\n",nb,n); return 0; }
