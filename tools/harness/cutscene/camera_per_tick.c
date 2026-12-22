/* per-tick camera audit: the PORT's walk + compose  vs  the ENGINE's post-switch tail
 *     if (g_Cutscene_Timer >= Q12(0.0f)) { vcChangeProjectionValue(Dms_CameraTargetsGet(&pos,&look,NULL,timer,hdr));
 *                                          vcUserCamTarget(&pos,NULL,true); vcUserWatchTarget(&look,NULL,true); }
 * the getter is the decomp's own dms.c (ref/dms_ref.o) */
#define main fog_poc_main
#include PORT
#undef main
#include "paths.h"
void *ref_open(const unsigned char*,int); int ref_camera(void*,int*,int*,int); void ref_close(void*);

static const char*engine_dms(const Sh1DmsPlayer*p,const char*boot){
    const Sh1SemCDriver*cd=sem_cdrv(p); const char*nm=cd?cd->name:boot; int s=p->semStep;
    if(!strcmp(nm,"ENDAA")||!strcmp(nm,"ENDAB")) return s<17?"ENDAA":s<20?"ENDAB":s<23?"ENDAA":s<31?"ENDAB":"ENDAA"; /* :7283 :7396 :7438 :7483 :7538 */
    if(!strcmp(nm,"ENDBA")||!strcmp(nm,"ENDBB")) return s<4?"ENDBA":s<8?"ENDBB":"ENDBA";                                 /* :7692 :7721 :7760 */
    if(!strcmp(nm,"AMUSE2")||!strcmp(nm,"AMUSE2B")) return s<45?"AMUSE2":"AMUSE2B";
    return nm; }
/* a second-half file booted on its own: the engine has no such state outside the steps that file owns */
static int no_engine_state(const char*boot,const Sh1DmsPlayer*p){ int s=p->semStep;
    if(!strcmp(boot,"AMUSE2B"))return s<45; if(!strcmp(boot,"ENDAB"))return !((s>=17&&s<20)||(s>=23&&s<31)); if(!strcmp(boot,"ENDBB"))return !(s>=4&&s<8); return 0; }
static unsigned char*slurp(const char*n,int*sz){ char p[300]; snprintf(p,sizeof p,"%s",h_dms(n)); FILE*f=fopen(p,"rb"); if(!f)return 0; fseek(f,0,2); *sz=ftell(f); rewind(f); unsigned char*b=malloc(*sz); if(fread(b,1,*sz,f)!=(size_t)*sz)abort(); fclose(f); return b; }
int main(int argc,char**argv){
    int loose=argc>1&&!strcmp(argv[1],"loose"); int dt_ticks=argc>2?atoi(argv[2]):7000; const char*only=argc>3?argv[3]:0;
    char name[32],mask[16]; FILE*tf=h_truth(); char line[400];
    freopen("/dev/null","w",stdout);
    int bad=0,good=0; 
    while(fgets(line,sizeof line,tf)){ if(sscanf(line,"%31s %15s",name,mask)!=2)continue; if(only&&strcmp(only,name))continue;
        char p[256]; if(loose)snprintf(p,sizeof p,"%s",h_dms(name)); else snprintf(p,sizeof p,"%s",name);
        Sh1DmsPlayer*pl=&g_cutPlayer; memset(pl,0,sizeof *pl);
        if(!sh1_dms_load(&pl->dms,p)){fprintf(stderr,"%-9s LOAD FAIL\n",name);bad++;continue;}
        sh1_dms_player_init(pl,1.0); sh1_dms_driver_attach(pl);
        void*r=0; const uint8_t*cur=0; int feed=0,ok=0,held=0,wrong=0,extra=0,off=0,scr=0,none=0,wrongfile=0,noeng=0,prevstep=-1; char cureng[32]=""; int steps[64]={0}; int firstbad=-1;
        for(int k=0;k<dt_ticks&&!pl->ended;k++){
            sh1_dms_player_step(pl,1.0/30.0); { static short pcm[2048]; int n=g_audioRate/30; while(n>0){int m=n>1024?1024:n; mix_frame_at(pcm,m); n-=m;} }
            char act[64]; dms_base_name(pl->dms.path,act,sizeof act);
            if(no_engine_state(name,pl)){noeng++;prevstep=pl->semStep;continue;} const char*eng=engine_dms(pl,name); int stepchg=(pl->semStep!=prevstep); prevstep=pl->semStep;
            if(strcmp(eng,cureng)){ if(r)ref_close(r); int sz; unsigned char*b=slurp(eng,&sz); r=ref_open(b,sz); snprintf(cureng,sizeof cureng,"%s",eng); }
            if(strcmp(eng,act)&&!stepchg&&pl->timerQ12>=0) wrongfile++;
            int g=pl->semFnIdx; const char*mk=mask; 
            /* the chain: the active segment's own fn */
            int engFeeds = (g<(int)strlen(mk)?mk[g]=='1':1) && pl->timerQ12>=0;
            CamOverrideFixed o; memset(&o,0,sizeof o); o.eye.x=o.eye.y=o.eye.z=o.target.x=o.target.y=o.target.z=o.fovDeg=1e30f;
            sh1_dms_player_apply(pl,&o);
            int wrote=o.eye.x!=1e30f;
            if(!engFeeds){ off++; int32_t pp[3],ll[3],pr; int src=sh1_dms_camera_targets(pl,pp,ll,&pr);
                if(src==1)extra++; if(src==2)scr++; if(src==0)none++; continue; }
            feed++;
            int a[3],b[3]; int d=ref_camera(r,a,b,pl->timerQ12);
            if(!strcmp(act,"UFO3")){a[0]-=81920;b[0]-=81920;} /* map5_s01.c:1048-1049 */
            float ex[7]={a[0]/4096.0f,-a[1]/4096.0f,-a[2]/4096.0f,b[0]/4096.0f,-b[1]/4096.0f,-b[2]/4096.0f,
                         (float)(2.0*atan(112.0/(double)d)*180.0/3.14159265358979323846)};
            if(!wrote){held++; if(firstbad<0)firstbad=k;}
            else if(o.eye.x==ex[0]&&o.eye.y==ex[1]&&o.eye.z==ex[2]&&o.target.x==ex[3]&&o.target.y==ex[4]&&o.target.z==ex[5]&&fabsf(o.fovDeg-ex[6])<1e-3f) ok++;
            else {wrong++; if(firstbad<0)firstbad=k;}
        }
        if(r)ref_close(r); int pass=(feed>0?(ok==feed):(held==0)) && extra==0 && wrongfile==0;
        if(pass)good++;else bad++;
        fprintf(stderr,"%s %-9s engine-feed ticks=%5d  port exact=%5d  NOT WRITTEN=%5d  wrong=%5d  WRONG FILE LOADED=%5d (no-feed %d/overfed %d; no engine state %d; ended=%d)\n",pass?"ok  ":"FAIL",name,feed,ok,held,wrong,wrongfile,off,extra,noeng,pl->ended);
        sh1_dms_free(&pl->dms);
    }
    fprintf(stderr,"== %s route: %d/%d cutscenes have the engine's camera on every feed tick\n",loose?"loose-file":"room-GLB",good,good+bad);
    return bad!=0; }
