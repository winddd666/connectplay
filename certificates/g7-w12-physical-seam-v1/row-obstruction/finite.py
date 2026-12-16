"""Generate W12_TRUE on an actual open t interval. No modulo row identification."""
from collections import defaultdict
from itertools import product
import sys
D=((1,0),(-1,-1),(0,-1),(1,-1))
def goals(L,phase):
    ans={}
    raw=[]
    for d,(dx,dy) in enumerate(D):
        motifs=set()
        for r in range(12):
            parts=defaultdict(list)
            for off in range(7):
                q,s=divmod(r+off*(dx-2*dy),12)
                parts[q].append(s)
            big=[tuple(x) for x in parts.values() if len(x)>=4]
            assert len(big)==1
            motifs.add(big[0]);raw.append((d,r,big[0]))
        for p in motifs:
            if any(set(q)<set(p) for q in motifs): continue
            heights=[j*dy+(s+phase)//2 for j,s in enumerate(p)]
            for t in range(-min(heights),L-max(heights)):
                e=tuple(sorted(12*(t+h)+s for h,s in zip(heights,p)))
                ans[e]=(d,p,t)
    return ans
if __name__=='__main__':
    L,phase=map(int,sys.argv[1:])
    E=goals(L,phase)
    print(L*12,len(E))
    for e in sorted(E):print(sum(1<<v for v in e))
