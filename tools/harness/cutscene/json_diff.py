import json,sys
a=json.load(open(sys.argv[1])); b=json.load(open(sys.argv[2])); lim=int(sys.argv[3]) if len(sys.argv)>3 else 40
out={}
def walk(p,x,y):
    if type(x)!=type(y): out.setdefault(p,[]).append((x,y)); return
    if isinstance(x,dict):
        for k in sorted(set(x)|set(y)):
            if k not in x: out.setdefault(p+'.'+k,[]).append(('<absent>',y[k]))
            elif k not in y: out.setdefault(p+'.'+k,[]).append((x[k],'<absent>'))
            else: walk(p+'.'+k,x[k],y[k])
    elif isinstance(x,list):
        if len(x)!=len(y): out.setdefault(p+'[]len',[]).append((len(x),len(y)))
        for i,(u,v) in enumerate(zip(x,y)): walk(p+'[]',u,v)
    elif x!=y: out.setdefault(p,[]).append((x,y))
walk('',a,b)
import re
g={}
for k,v in out.items():
    kk=re.sub(r'^\.drivers\.[A-Z0-9]+','.drivers.*',k); g.setdefault(kk,[0,None]); g[kk][0]+=len(v); g[kk][1]=(k,str(v[0])[:160])
for k in sorted(g)[:lim]: print(g[k][0],k,g[k][1])
print('differing path classes:',len(g))
