import os; REPO=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','..'))
#!/usr/bin/env python3
"""derive, from the decomp source alone, which driver fns run the DMS camera feed after their switch"""
import json,re,sys,os
D=sys.argv[1]; J=json.load(open(sys.argv[2]))['drivers']
def body(text,fn):
    m=re.search(r'^[\w\* ]+\b%s\([^;{]*\)[^\n;]*\n\{'%re.escape(fn),text,re.M)
    if not m: return None
    i=m.end(); d=1
    while d: 
        c=text[i]; d+= (c=='{')-(c=='}'); i+=1
    return text[m.end():i]
out=[]
for n in sorted(J):
    mask=''; why=[]
    for g in J[n]['fnGroups']:
        f,fn=g['fn'].split(':'); ov=f.split('.')[0]; 
        base=re.match(r'(map\d_s\d\d)',f).group(1)
        t=open(os.path.join(D,'src/maps',base,f)).read()
        b=body(t,fn); assert b is not None,(n,fn)
        if 'Dms_CameraTargetsGet(' in b and 'vcUserCamTarget(' in b: mask+='1'; why.append('own')
        else:
            # a master fn that calls it, then runs the shared helper after its own switch
            ok=False
            for m in re.finditer(r'^void (\w+)\(void\)[^\n]*\n\{',t,re.M):
                mb=body(t,m.group(1))
                if re.search(r'\b%s\(\);'%fn,mb) and re.search(r'\n    Map_CutsceneObjectsUpdate\(\);',mb):
                    hb=body(t,'Map_CutsceneObjectsUpdate')
                    if 'Dms_CameraTargetsGet(' in hb and 'vcUserCamTarget(' in hb: ok=True; why.append('via %s->Map_CutsceneObjectsUpdate'%m.group(1)); break
            mask+= '1' if ok else '0'
            if not ok: why.append('NO FEED (%s)'%fn)
    out.append((n,mask,why))
for n,m,w in out: print(n,m,'|',', '.join(w))
