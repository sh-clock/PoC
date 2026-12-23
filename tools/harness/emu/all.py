#!/usr/bin/env python3
"""all.py OUTDIR [NAME...] : every cutscene driver on the original code, one log each (NAME.GROUP.txt). Env: RIP, SH1_DECOMP, EMU, SEM = driver_semantics.json"""
import json,os,re,subprocess,sys,events
D=os.environ['SH1_DECOMP']; J=json.load(open(os.environ['SEM']))['drivers']; O=sys.argv[1]; os.makedirs(O,exist_ok=True); only=sys.argv[2:]
def timer(m,f,fn):
    t=open(f'{D}/src/maps/{m.lower()}/{f}').read(); k=re.search(r'^\w[\w ]*\b'+fn+r'\(void\)[^\n]*\n\{',t,re.M)
    if not k: return ''
    t=t[k.end():]; t=t[:t.index('\n}')]; c={}
    for x in re.findall(r'\bg_Cutscene_Timer\w*\b',t): c[x]=c.get(x,0)+1
    return max(c,key=c.get) if c else ''
# the finale: the master event functions and the savegame flags that choose the ending (map7_s03_3.c:5256-5665)
FIN={'LAST12':('func_800E3390',''),'LAST5':('func_800E3390','')}
if __name__=='__main__':
    for n,e in sorted(J.items()):
        if only and n not in only: continue
        for i,g in enumerate(e['fnGroups']):
            m=g['overlay']; f,fn=g['fn'].split(':')
            if g.get('dispatch')=='sequential': continue
            env=dict(os.environ); t=timer(m,f,fn)
            if t: env['E_TIMER']=t
            p=subprocess.run([os.environ['EMU']+'/emu',m,fn,'9000',f'{O}/{n}.{i}.txt'],env=env,capture_output=True,text=True)
            last=open(f'{O}/{n}.{i}.txt').read().strip().split('\n')[-1] if os.path.exists(f'{O}/{n}.{i}.txt') else ''
            print(n,i,m,fn,t,'|',last[:60] if last.startswith(('END','STOP')) else 'NO END LINE','|',' ; '.join(l for l in p.stderr.strip().split('\n') if not l.startswith(('event ','printf')))[-260:],flush=True)
