/* every wait row that is alone at its step: ticks the real walk spends there vs the engine's `delay < n*136` */
#define main fog_poc_main
#include PORT
#undef main
#include "paths.h"
int main(void){ freopen("/dev/null","w",stdout); int n=0,ok=0,shorter=0; char ex[400]="";
 for(int k=0;k_semCDrivers[k].name;k++){ const Sh1SemCDriver*d=&k_semCDrivers[k]; for(int i=0;i<d->nWaits;i++){ const Sh1SemCWait*w=&d->waits[i]; int st=w->step,fg=w->fnGroup; if(st<0)continue;
   int other=0; for(int j=0;j<d->nMsgs;j++)other|=d->msgs[j].step==st&&d->msgs[j].fnGroup==fg; for(int j=0;j<d->nTimers;j++)other|=d->timers[j].step==st&&d->timers[j].fnGroup==fg; for(int j=0;j<d->nFades;j++)other|=d->fades[j].step==st&&d->fades[j].fnGroup==fg; for(int j=0;j<d->nAGates;j++)other|=d->agates[j].step==st; for(int j=0;j<d->nAwaits;j++)other|=d->awaits[j].step==st&&d->awaits[j].fnGroup==fg; for(int j=0;j<d->nStepInc;j++)other|=d->stepInc[j].step==st&&d->stepInc[j].fnGroup==fg; for(int j=0;j<d->nCross;j++)other|=d->cross[j].step==st; if(other)continue;
   Sh1DmsPlayer*p=&g_cutPlayer; memset(p,0,sizeof*p); char f[200]; snprintf(f,sizeof f,"%s",h_dms(d->name)); if(!sh1_dms_load(&p->dms,f))continue; sh1_dms_player_init(p,1.0); sh1_dms_driver_attach(p);
   if(p->semChain)continue; p->semFnIdx=fg; p->semStep=st; int t=0; while(p->semStep==st&&!p->ended&&t<5000){sh1_dms_player_step(p,1.0/30.0);t++;} int q=(int)(w->seconds*4096.0+1e-3); int e=q/136+1; n++; if(t==e)ok++; else {shorter+=t<e; if(strlen(ex)<300)snprintf(ex+strlen(ex),sizeof ex-strlen(ex)," %s@%d(%.2fs:%d/%d)",d->name,st,w->seconds,t,e);} } }
 fprintf(stderr,"%d waits measured, %d exact, %d too short;%s\n",n,ok,shorter,ex); return 0; }
