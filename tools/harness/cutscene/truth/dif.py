"""dif.py PORTLOGS NAME... : steps whose length differs by more than TOL ticks (neighbouring fall-through steps are merged into the next one)"""
import sys,os
sys.argv,A=[sys.argv[0],sys.argv[1]],sys.argv[2:]
src=open('cmp.py').read().split("d=sys.argv[1]")[0]; exec(src)
d=sys.argv[1]; TOL=int(os.environ.get('TOL','2'))
for n in A or sorted(os.listdir(d)):
    T=runs(truth(n)); P=runs(port(d,n)); a={}; b={}
    for x,D in((T,a),(P,b)):
        for g,s,c,t0,t1 in x: e=D.setdefault((g,s),[0,t0,t1]); e[0]+=c; e[2]=t1
    print(f"== {n}: truth {sum(r[2] for r in T)}, port {sum(r[2] for r in P)}")
    for k in sorted(set(a)|set(b)):
        x=a.get(k,[0,0,0]); y=b.get(k,[0,0,0])
        if abs(x[0]-y[0])>TOL: print(f"   {k[0]}:{k[1]:<3d} truth {x[0]:5d} ticks ({x[1]/4096:7.2f} -> {x[2]/4096:7.2f})   port {y[0]:5d} ({y[1]/4096:7.2f} -> {y[2]/4096:7.2f})")
