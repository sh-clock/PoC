"""host fixes on preprocessed text: drop inline GTE asm (particle helpers only); with 'nostatic', file-scope `static` data becomes global (sd_call.c declares it both ways for BSS order); with 'autofn', nested static functions lose `static`"""
import re,sys
s=sys.stdin.read(); out=[]; i=0; n=0
for m in re.finditer(r'\b(?:__asm__|asm)\b\s*(?:volatile|__volatile__)?\s*\(',s):
    if m.start()<i: continue
    out.append(s[i:m.start()]); d=0; j=m.end()-1; q=None
    while True:
        c=s[j]
        if q:
            if c=='\\': j+=1
            elif c==q: q=None
        elif c=='"': q=c
        elif c=='(': d+=1
        elif c==')':
            d-=1
            if d==0: break
        j+=1
    i=j+1; n+=1
out.append(s[i:]); s=''.join(out); mode=sys.argv[1] if len(sys.argv)>1 else ''
if mode=='nostatic':
    s=re.sub(r'(?m)^( *)static (?=[^()\n]*;)',lambda m:m.group(1) if not m.group(1) or '__pad' in s[m.start():m.start()+80] else m.group(0),s)
    protos=re.findall(r'(?m)^static (\w[\w \*]*\([^)\n]*\))[ \t]*\n\{',s)
    s=re.sub(r'(?m)^static (?=\w[\w \*]*\([^)\n]*\)[ \t]*\n\{)','',s)
    k=s.index('void SD_Call(u32 task)\n'); s=s[:k]+''.join(p+';\n' for p in protos)+s[k:]
if mode=='autofn': s=re.sub(r'(?m)^( +)static (void \w+\()',r'\1\2',s)
sys.stdout.write(s)
