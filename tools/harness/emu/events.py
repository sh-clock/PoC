#!/usr/bin/env python3
"""events.py MAP [FUNCTION] : the map's event rows that call event functions (from the overlay itself). RIP and SH1_DECOMP as for emu"""
import os,re,struct,sys
B=0x800C9578
def sym(m):
    d={}
    for l in open(f"{os.environ['SH1_DECOMP']}/configs/USA/maps/sym.{m.lower()}.txt"):
        r=re.match(r'\s*(\w+)\s*=\s*0x([0-9A-Fa-f]+)',l)
        if r: d.setdefault(int(r.group(2),16),r.group(1))
    return d
def rows(m):
    b=open(f"{os.environ['RIP']}/VIN/{m}.BIN",'rb').read(); w=lambda a:struct.unpack_from('<I',b,a-B)[0]; h=B+4; ef=w(h+32); ev=w(h+36); s=sym(m); out=[]
    for i in range(200):
        e=ev+12*i
        if e-B+12>len(b): break
        q,c,t,p,it,v=struct.unpack_from('<hhBBhI',b,e-B)
        if t==0xFF: break
        ss=v&31; par=v>>5&255
        if ss!=10: continue
        f=w(ef+4*par); out.append((i,q,c,t,p,it,par,s.get(f,f'func_{f:08X}'),f))
    return out
if __name__=='__main__':
    for r in rows(sys.argv[1]):
        if len(sys.argv)<3 or r[7]==sys.argv[2] or f'func_{r[8]:08X}'==sys.argv[2]: print('row %d required %d complete %d trigger 0x%02X point %d item %d param %d %s 0x%08X'%r)
