/* ASan stress: load -> init -> attach -> run a random number of ticks -> re-arm (same container, as the --shot loop does) -> run
 * -> switch to another cutscene (free + load, as the browser does) ... for all 44, several rounds */
#define main fog_poc_main
#include PORT
#undef main
#include "paths.h"
int main(int argc,char**argv){ int rounds=atoi(argv[1]); unsigned seed=12345; freopen("/dev/null","w",stdout);
  static const char*N[]={"ENDAA","ENDBA","LAST12","LAST5","LAST3","LAST4","AMUSE2","ENDAB","ENDBB","ENDC","OPEN","PARK","HIDDEN1","NURSE1","NURSE2","CAFE","CAFE2","UFO3","CHRC","AQRM","AMUSE2B","SIP","HP1F03","KITCHEN1"};
  int n=sizeof N/sizeof*N; Sh1DmsPlayer*pl=&g_cutPlayer; long ticks=0,arms=0,swaps=0; char last[64]="";
  for(int r=0;r<rounds;r++) for(int i=0;i<n;i++){ char p[256]; snprintf(p,sizeof p,"%s",h_dms(N[(i*7+r)%n]));
      Sh1Dms t; memset(&t,0,sizeof t); if(!sh1_dms_load(&t,p)){fprintf(stderr,"load fail %s\n",p);return 1;}
      if(pl->dms.buf)sh1_dms_free(&pl->dms); pl->dms=t;
      for(int a=0;a<3;a++){ sh1_dms_player_init(pl,1.0); sh1_dms_driver_attach(pl); arms++;
          seed=seed*1103515245u+12345u; int k=(seed>>16)%2600;
          while(k--&&!pl->ended){ sh1_dms_player_step(pl,1.0/30.0); ticks++; CamOverrideFixed o; memset(&o,0,sizeof o); sh1_dms_player_apply(pl,&o);
              for(int c=0;c<pl->dms.charaCount;c++){int32_t q[3],w[3]; dms_character_transform_get(q,w,pl->dms.charas[c].name,pl->timerQ12<0?0:pl->timerQ12,&pl->dms);}
              char act[64]; dms_base_name(pl->dms.path,act,sizeof act); if(strcmp(act,last)){swaps++;snprintf(last,sizeof last,"%s",act);} } } }
  fprintf(stderr,"done: %ld arms, %ld ticks, %ld container changes\n",arms,ticks,swaps); return 0; }
