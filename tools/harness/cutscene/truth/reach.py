"""which undefined symbols can the driver functions reach? (section-level reachability over the host objects)"""
import subprocess,re,json,sys,functools
@functools.lru_cache(None)
def graph(o):
    secs={}; sym={}
    t=subprocess.run(['readelf','-SW',o],capture_output=True,text=True).stdout
    for m in re.finditer(r'\[\s*(\d+)\]\s+(\S+)\s',t): secs[int(m.group(1))]=m.group(2)
    for l in subprocess.run(['readelf','-sW',o],capture_output=True,text=True).stdout.splitlines():
        p=l.split()
        if len(p)>=8 and p[0].rstrip(':').isdigit():
            sym[p[7]]=(p[3],p[6])          # type, section index
    rel={}; cur=None
    for l in subprocess.run(['readelf','-rW',o],capture_output=True,text=True).stdout.splitlines():
        m=re.match(r"Relocation section '\.rela?(\S+)'",l)
        if m: cur=m.group(1); continue
        p=l.split()
        if len(p)>=5 and re.match(r'^[0-9a-f]{8,}$',p[0]): rel.setdefault(cur,set()).add(p[4])
    return secs,sym,rel
def reach(o,fn):
    secs,sym,rel=graph(o); und=set(); seen=set(); st=['.text.'+fn]
    while st:
        s=st.pop()
        if s in seen: continue
        seen.add(s)
        for x in rel.get(s,()):
            if x.startswith('.'): st.append(x.split('+')[0]); continue
            t=sym.get(x)
            if not t: continue
            if t[1]=='UND': und.add(x)
            elif t[1].isdigit(): st.append(secs[int(t[1])])
    return und,seen
if __name__=='__main__':
    d=json.load(open('/var/tmp/work/PoC/tools/driver_semantics.json')); by={}
    for n,e in d['drivers'].items():
        for g in e['fnGroups']:
            f,fn=g['fn'].split(':'); by.setdefault(f[:-2],set()).add(fn)
    by['map7_s03_3'].add('func_800E3390'); allu={}
    for b,fns in sorted(by.items()):
        for fn in sorted(fns):
            u,seen=reach(f'obj/{b}.o',fn)
            for x in u: allu.setdefault(x,set()).add(b+':'+fn)
    json.dump({k:sorted(v) for k,v in allu.items()},open('obj/undef.json','w'),indent=0)
    print(len(allu)); print(' '.join(sorted(allu)))
