"""rebuild just enough of each VIN/MAPx_Sxx.BIN (audio arrays + message table + strings) from the values
the checked-in driver_semantics.json records, so the REAL generator can run without the disc image"""
import os; REPO=os.environ.get('REPO') or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','..'))
import json,struct,sys,os
sys.path.insert(0,os.path.join(REPO,'tools'))
import gen_driver_semantics as G
J=json.load(open(os.path.join(REPO,'tools','driver_semantics.json')))
root=sys.argv[1]; os.makedirs(root+'/VIN',exist_ok=True)
B=G.OVERLAY_BASE; img={}; heap={}
def im(o):
    if o not in img: img[o]=bytearray(b'\xff'*0x80000); heap[o]=0x60000
    return img[o]
for n,r in J['drivers'].items():
    for a,v in r['arrays'].items():
        m=im(v['overlay'])
        if v['va'] is None: continue
        off=v['va']-B; vals=list(v['values'])+list(v['adjacent'])
        struct.pack_into('<%dH'%len(vals),m,off,*vals)
ptr={}
for n,r in J['drivers'].items():
    for k,v in r['texts'].items():
        o,i=k.split('|')
        if i=='MAP_MESSAGES': im(o); ptr.setdefault(o,{})['va']=v['va']; ptr[o]['count']=v['count']
        else: ptr.setdefault(o,{}).setdefault('s',{})[int(i)]=v
    for m in r['msgs']:
        if m.get('msgIdx') is None: continue
        for q,s in enumerate(m['pages']): ptr.setdefault(m['overlay'],{}).setdefault('s',{})[m['msgIdx']+q]=s
for o,p in ptr.items():
    m=im(o)
    for i in range(p['count']):
        s=p.get('s',{}).get(i,'~E').encode('latin-1')+b'\0'
        h=heap[o]; m[h:h+len(s)]=s; heap[o]=h+len(s)
        struct.pack_into('<I',m,p['va']-B+4*i,B+h)
for o,m in img.items(): open('%s/VIN/%s.BIN'%(root,o),'wb').write(m)
print(len(img),'overlay images')
