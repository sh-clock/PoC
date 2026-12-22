"""cmp.py PORTLOGS [NAME...] : per step, ticks and timer at exit, truth vs port"""
import sys,os,glob
LD=os.environ.get('LOGDIR','log')
def runs(rows):
    out=[]
    for g,t,a,b,tm in rows:
        if not out or out[-1][0]!=g or out[-1][1]!=a: out.append([g,a,1,tm,tm])
        else: out[-1][2]+=1; out[-1][4]=tm
    return out
def truth(n):
    r=[]
    for f in sorted(glob.glob(f'{LD}/{n}.*')):
        for l in open(f):
            p=l.split()
            if len(p)>=6 and p[2]!='END': r.append((int(p[1]),int(p[2]),int(p[3]),int(p[4]),int(p[5])))
    return r
def port(d,n):
    r=[]
    for l in open(f'{d}/{n}'):
        p=l.split()
        if p[1:2]!=["END"] and len(p)==6: r.append((int(p[1]),int(p[2]),int(p[3]),int(p[4]),int(p[5])))
    return r
d=sys.argv[1]; names=sys.argv[2:] or sorted(os.listdir(d)); full=bool(sys.argv[2:])
for n in names:
    T=truth(n); P=port(d,n); a={}; b={}
    for x,D in((runs(T),a),(runs(P),b)):
        for g,s,c,t0,t1 in x: e=D.setdefault((g,s),[0,t0,t1]); e[0]+=c; e[2]=t1
    bad=[]
    for k in sorted(set(a)|set(b)):
        x=a.get(k); y=b.get(k); m=''
        if x and y and abs(x[2]-y[2])>8192: m='TIMER'
        if full: print(f"{n} grp {k[0]} step {k[1]:3d}  truth {x[0] if x else '-':>5} ticks, timer {x[1]/4096 if x else 0:8.2f} -> {x[2]/4096 if x else 0:8.2f} | port {y[0] if y else '-':>5}, {y[1]/4096 if y else 0:8.2f} -> {y[2]/4096 if y else 0:8.2f}  {m}")
        if m: bad.append(k)
    print(f"{n:9s} truth {len(T):6d} ticks, port {len(P):6d} ticks, steps with another exit timer: {len(bad)} {[f'{g}:{s}' for g,s in bad][:14]}")
