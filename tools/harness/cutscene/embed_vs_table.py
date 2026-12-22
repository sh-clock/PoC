import os; REPO=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','..'))
import json,struct,glob,os
J=json.load(open(os.path.join(REPO,'tools','driver_semantics.json')))['drivers']
ok=bad=0; miss=set(J)
# also: which embedded row lists differ from the compiled source (kind -> cutscenes)
FIELDS=['msgs','charaStates','spawns','waits','sfxCalls','timerSteps','stepInc','fades','crossfades','stepReset','stepSet','audioGates','dmsReads','charaClears','awaitAnims','timerSets']
diff={}
def norm(r): return json.dumps({k:v for k,v in r.items() if k not in('cite','overlay','fn')},sort_keys=True)
for g in sorted(glob.glob(os.path.join(os.environ.get('CORPUS',REPO),'glbs_all','*.glb'))):
    with open(g,'rb') as f:
        h=f.read(20); n=struct.unpack_from('<I',h,12)[0]; raw=f.read(n)
    if b'fnGroups' not in raw: continue
    d=json.loads(raw)
    for name,c in d['scenes'][0]['extras']['SH1X']['cutscenes'].items():
        dr=c.get('driver') or {}
        if 'fnGroups' not in dr: print('no groups',name); continue
        miss.discard(name)
        a=[x['fn'] for x in dr['fnGroups']]; b=[x['fn'] for x in J[name]['fnGroups']]
        if a==b: ok+=1
        else: bad+=1; print('DIFF',name,a,b)
        for k in FIELDS:
            A=[norm(r) for r in dr.get(k,[])]; B=[norm(r) for r in J[name].get(k,[])]
            if len(A)!=len(B): diff.setdefault(k,[]).append((name,len(A),len(B)))
print('fnGroup order identical:',ok,'different:',bad,'not embedded:',sorted(miss))
for k,v in diff.items(): print('rows differ',k,v)
