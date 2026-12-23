#!/usr/bin/env python3
"""cmpanim.py ENGINE PORT [-v] : animation statuses per step and actor, original code against the port"""
import sys,re
def load(f,port):
    out=[]; cur=None
    for l in open(f):
        p=l.split()
        if not p: continue
        if p[0]=='T': cur={'in':int(p[2]),'out':int(p[3]),'tm':int(p[5]),'c':{}}; out.append(cur)
        elif p[0]=='P' and cur is not None:
            i=2 if port else 1; cid=int(p[2]); k=cid if (cid not in cur['c']) else cid+100
            x=re.search(r' x st(\d+) k(-?\d+) a(-?\d+)',l); st=re.search(r' st(\d+) k(-?\d+) a(-?\d+) t(-?\d+) pos (\S+) (\S+) (\S+) rot (\S+) (\S+) (\S+)',l); g=[int(v) for v in st.groups()]
            cur['c'][k]=(g[0],int(x.group(1)) if x else None,g[1],g[2],tuple(g[4:7]),tuple(v&4095 for v in g[7:10]))
    return out
def segs(t):
    r=[]; 
    for x in t:
        if not r or r[-1][0]!=x['in']: r.append((x['in'],[]))
        r[-1][1].append(x)
    return r
def comp(rows,k,i):
    r=[]
    for x in rows:
        v=x['c'].get(k); v=v[i] if v else None
        if not r or r[-1][0]!=v: r.append([v,0])
        r[-1][1]+=1
    return r
NM={1:'Harry',24:'MonsterCybil',26:'Cybil',27:'EndingCybil',28:'Cheryl',29:'Cat',30:'Dahlia',31:'EndingDahlia',32:'Lisa',33:'BloodyLisa',34:'Alessa',35:'GhostAlessa',36:'Incubator',37:'BloodyIncubator',38:'Kaufmann',39:'EndingKaufmann',40:'Flauros',41:'LittleIncubus',42:'GhostDoctor',43:'Parasite',2:'AirScreamer',23:'MonsterIncubator',22:'Incubus'}
if __name__=='__main__':
    E=load(sys.argv[1],0); P=load(sys.argv[2],1); v='-v' in sys.argv; e=segs(E); p=segs(P); ps={}
    for s,r in p: ps.setdefault(s,[]).append(r)
    seen={}; bad=tot=0
    for s,r in e:
        n=seen.get(s,0); seen[s]=n+1; q=ps.get(s,[]); q=q[n] if n<len(q) else None
        if q is None: print(f'step {s}: the port does not reach it (engine {len(r)} ticks)'); continue
        ks=sorted({k for x in r for k in x['c']}|{k for x in q for k in x['c']})
        for k in ks:
            for i,nm in ((0,''),(1,' upper')):
                a=comp(r,k,i); b=comp(q,k,i)
                if i==1 and k!=1: continue
                tot+=1; sa=[x[0] for x in a]; sb=[x[0] for x in b]
                if sa!=sb: bad+=1
                if sa!=sb or v: print(f'step {s:2d} {NM.get(k,k)}{nm}: engine '+' '.join(f'{x[0]}x{x[1]}' for x in a)+'   port '+' '.join(f'{x[0]}x{x[1]}' for x in b)+('' if sa!=sb else '   ok'))
    print(f'{bad} of {tot} status sequences differ')
