"""run every driver function of every cutscene in the truth harness; keep the logs in log/<NAME>.<grp>"""
import json,subprocess,os
J=json.load(open(os.environ.get('SEM','../../../driver_semantics.json')))['drivers']; OUT=os.environ.get('LOGDIR','log'); os.makedirs(OUT,exist_ok=True)
for n,e in sorted(J.items()):
    for i,g in enumerate(e['fnGroups']):
        ov=g['overlay'].lower()
        try: r=subprocess.run([f'bin/truth_{ov}',n,'20000',str(i)],capture_output=True,text=True,timeout=60,errors='replace')
        except subprocess.TimeoutExpired: print(n,i,'TIMEOUT'); continue
        L=[l for l in r.stdout.splitlines() if l.startswith(n+' ')]; open(f'{OUT}/{n}.{i}','w').write('\n'.join(L)+'\n')
        print(f'{n:9s} {i} rc={r.returncode:4d} {L[-1][:110] if L else "-"}  {r.stderr[:150]!r}')
