"""Re-export editable project geometry with fresh tangent frames and bounds."""
from design import *
from collections import defaultdict
import numpy as np, gzip
def construct(k,v,level):
    parts=defaultdict(list)
    path=Path(__file__).with_name('bodies')/(v['source'][level]+'.obj.gz')
    xyz=[];uv=[];norm=[];groups={}
    with gzip.open(path,'rt') as inp:
        for line in inp:
            field,*w=line.split()
            if field=='o':ids=groups.setdefault(w[0],[])
            if field=='v':xyz.append(w)
            if field=='vt':uv.append(w)
            if field=='vn':norm.append(w)
            if field=='f':
                assert len(w)==3
                ids.append([[int(a)-1 for a in t.split('/')] for t in w])
    xyz,uv,norm=[np.array(q,float) for q in (xyz,uv,norm)]
    uv[:,1]=1-uv[:,1]
    for name,ids in groups.items():
        a,b,c=np.array(ids).transpose(2,0,1)
        parts[name].append((xyz[a],uv[b],norm[c]))
    return parts
def fittings_ini(k,v):return []
