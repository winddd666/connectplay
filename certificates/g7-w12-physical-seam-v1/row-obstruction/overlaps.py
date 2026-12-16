"""Physical geometry of overlapping W12_TRUE open slabs; no claims about stitching strategy."""
from finite import D,goals
from collections import defaultdict,Counter

def cover(L,step,phase):
    E=set(goals(L,phase))
    by=[]
    for dx,dy in D:
        counts=Counter()
        for r in range(12):
            for t in range(step):
                x=2*t-phase+(r+phase)%2
                y=(x-r)//2
                assert x-2*y==r and (x+phase)//2==t
                points=[(x+j*dx,y+j*dy) for j in range(7)]
                memberships=defaultdict(set)
                for X,Y in points:
                    q,s=divmod(X-2*Y,12)
                    h=(X-12*q+phase)//2
                    for k in range((h-L+1+step-1)//step,h//step+1):
                        memberships[q,k].add((h-step*k)*12+s)
                for q,k in memberships:
                    assert all(0<=v<12*L for v in memberships[q,k])
                got=[(q,k) for (q,k),g in memberships.items() if any(set(e)<=g for e in E)]
                counts[len(got)]+=1
        by.append(dict(sorted(counts.items())))
    return by
if __name__=='__main__':
    for L in range(3,9):
        for phase in (0,1):
            for step in range(max(1,L-3),L+1):
                c=cover(L,step,phase)
                misses=[a.get(0,0) for a in c]
                hit=48*step-sum(misses)
                assert (sum(misses)==0)==(step<=L-3)
                if L==3 and step==1: assert misses==[4,4,0,0]
                print(L,phase,step,'hit',hit,'/',48*step,'direction misses',misses)
