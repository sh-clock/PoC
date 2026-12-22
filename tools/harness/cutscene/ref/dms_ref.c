/* VERBATIM engine DMS getters (decomp src/bodyprog/chara/dms.c), host build. */
#include <string.h>
#include <stdlib.h>
#include "types.h"
#include "bodyprog/math/fixed_point.h"
#include "bodyprog/formats/dms.h"
#include "bodyprog/chara/dms.h"
static s32 Math_Cos(s32 a){(void)a;return 0;} static s32 Math_Sin(s32 a){(void)a;return 1;} /* only Dms_FovScaleGet (unused) */
#include "dms_body.inc"
/* ---- host loader: the file's 32-bit offsets -> host pointers (Dms_HeaderFixOffsets' job) ---- */
typedef struct { s_DmsHeader h; unsigned char *raw; } RefDms;
static u32 rd32(const unsigned char*p){return p[0]|p[1]<<8|p[2]<<16|(u32)p[3]<<24;}
static s16 rd16(const unsigned char*p){return (s16)(p[0]|p[1]<<8);}
static void ent(s_DmsEntry*e,const unsigned char*p,unsigned char*raw){
    e->keyframeCount=rd16(p); e->holdRangeCount=p[2]; e->__pad_3=p[3]; memcpy(e->name,p+4,4);
    e->holdRanges=(s_DmsHoldRange*)(raw+rd32(p+8)); e->keyframes.character=(s_DmsKeyframeCharacter*)(raw+rd32(p+12)); }
void *ref_open(const unsigned char*buf,int n){
    RefDms*r=calloc(1,sizeof*r); r->raw=malloc(n); memcpy(r->raw,buf,n); const unsigned char*b=r->raw;
    r->h.characterEntryCount=b[1]; r->h.segmentCount=b[2]; r->h.segments=(s_DmsSegment*)(r->raw+rd32(b+8));
    r->h.origin.vx=(s32)rd32(b+12); r->h.origin.vy=(s32)rd32(b+16); r->h.origin.vz=(s32)rd32(b+20);
    r->h.characterEntries=calloc(b[1]+1,sizeof(s_DmsEntry));
    for(int i=0;i<b[1];i++) ent(&r->h.characterEntries[i],b+rd32(b+24)+16*i,r->raw);
    ent(&r->h.cameraEntry,b+28,r->raw); return r; }
void ref_close(void*v){RefDms*r=v; free(r->raw); free(r->h.characterEntries); free(r);}
int ref_camera(void*v,int pos[3],int look[3],int t){ VECTOR3 p,l; int d=Dms_CameraTargetsGet(&p,&l,NULL,t,&((RefDms*)v)->h);
    pos[0]=p.vx;pos[1]=p.vy;pos[2]=p.vz;look[0]=l.vx;look[1]=l.vy;look[2]=l.vz;return d;}
void ref_chara(void*v,int idx,int pos[3],int rot[3],int t){ VECTOR3 p;SVECTOR3 r; Dms_CharacterTransformGetByIdx(&p,&r,idx,t,&((RefDms*)v)->h);
    pos[0]=p.vx;pos[1]=p.vy;pos[2]=p.vz;rot[0]=r.vx;rot[1]=r.vy;rot[2]=r.vz;}
int ref_idx(void*v,const char*n){return Dms_CharacterGetIdxByName((char*)n,&((RefDms*)v)->h);}
int ref_nchara(void*v){return ((RefDms*)v)->h.characterEntryCount;}
