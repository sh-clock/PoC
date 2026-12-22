#define main fog_poc_main
#include PORT
#undef main
#include "paths.h"
void *ref_open(const unsigned char*,int); int ref_camera(void*,int*,int*,int); void ref_chara(void*,int,int*,int*,int); int ref_idx(void*,const char*); int ref_nchara(void*); void ref_close(void*);
#include <dirent.h>
int main(void){
    DIR*d=opendir("../../PoC/input/anim"); struct dirent*e; long long nc=0,na=0,bad=0; int files=0;
    freopen("/dev/null","w",stdout);
    while((e=readdir(d))){ size_t L=strlen(e->d_name); if(L<4||strcmp(e->d_name+L-4,".DMS"))continue;
        char p[400]; snprintf(p,sizeof p,"../../PoC/input/anim/%s",e->d_name);
        FILE*f=fopen(p,"rb"); static unsigned char buf[1<<20]; int n=fread(buf,1,sizeof buf,f); fclose(f);
        Sh1Dms s; memset(&s,0,sizeof s); unsigned char*own=malloc(n); memcpy(own,buf,n);
        if(!sh1_dms_parse_buf(&s,own,n,p)){fprintf(stderr,"parse %s\n",p);bad++;continue;}
        void*r=ref_open(buf,n); files++;
        int maxT=(s.totalFrames+2)*4096;
        for(int t=-4096;t<maxT;t+=1){ int a[3],b[3],c[3],g[3];
            int x=ref_camera(r,a,b,t); int y=dms_camera_targets_get((int32_t*)c,(int32_t*)g,t,&s); nc++;
            if(x!=y||memcmp(a,c,12)||memcmp(b,g,12)){ if(bad++<5)fprintf(stderr,"CAM DIFF %s t=%d\n",e->d_name,t);} }
        for(int i=0;i<s.charaCount;i++) for(int t=-4096;t<maxT;t+=7){ int a[3],b[3],c[3],g[3];
            ref_chara(r,i,a,b,t); dms_character_transform_get_by_idx((int32_t*)c,(int32_t*)g,i,t,&s); na++;
            if(memcmp(a,c,12)||memcmp(b,g,12)){ if(bad++<5)fprintf(stderr,"CHR DIFF %s %d t=%d\n",e->d_name,i,t);} }
        if(ref_nchara(r)!=s.charaCount) bad++;
        ref_close(r); }
    fprintf(stderr,"files=%d camera samples=%lld actor samples=%lld mismatches=%lld\n",files,nc,na,bad);
    return bad!=0; }
