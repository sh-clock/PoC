#!/bin/bash
# private include tree: the decomp's own headers with two host fixes (32-bit struct size asserts off; the incomplete extern's type included first)
D=${SH1_DECOMP:?path of the decomp checkout}; rm -rf inc obj; cp -r $D/include inc; mkdir -p obj
python3 - <<'PY'
p='inc/decomp/common.h'; s=open(p).read()
a='''    typedef char static_assertion_sizeof_##type[(sizeof(type) == (size)) ? 1 : -1]'''
assert a in s; s=s.replace(a,'''    typedef char static_assertion_sizeof_##type[1]'''); open(p,'w').write(s)
p='inc/bodyprog/screen/data.h'; s=open(p).read()
a='struct _VC_ROAD_DATA;\n'; assert s.count(a)==1; s=s.replace(a,'#include "bodyprog/view/structs.h"\n'); open(p,'w').write(s)
PY
