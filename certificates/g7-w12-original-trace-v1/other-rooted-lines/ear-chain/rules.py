"""Independent finite checks of the structural proof. No table or SAT library."""
from itertools import combinations

def abstract(n,ears):
    X=list(range(n+1))
    U=[None,*range(n+1,2*n+1)]
    return (X,U,{e:2*n+1+i for i,e in enumerate(ears)})

def underlying(data):
    X,U,E=data
    return (frozenset((X[0],X[-1])),
            [None]+[frozenset((X[i-1],U[i],X[i]))for i in range(1,len(X))],
            {p:frozenset((U[p[0]],U[p[1]],z))for p,z in E.items()})

def goals(data):
    P,T,F=underlying(data)
    return frozenset([P,*T[1:],*F.values()])

def reflected(data):
    X,U,E=data
    return X[::-1],[None,*U[:0:-1]],{(len(X)-j,len(X)-i):z for (i,j),z in E.items()}

def move(G,b,w):
    assert b!=w
    return frozenset(e-{b}for e in G if w not in e)

def hard_path(G):
    # Two distinct pairs in the same component are a forced Black win.
    remaining=set(G)
    while remaining:
        e=remaining.pop();todo=[e];count=0
        for e in todo:
            if len(e)==2:count+=1
            if count>1:return True
            adj={f for f in remaining if f&e}
            todo.extend(adj);remaining-=adj
    return False

def lost_after(G,x):
    return {w for w in (set().union(*G)|{None})-{x} if not hard_path(move(G,x,w))}

def verify_pairs(G,P):
    assert all(len(q)==2 for q in P)
    assert len(set().union(*P))==2*len(P)
    assert all(any(q<=e for q in P) for e in G)

def tree(G,root):
    # Root the incidence forest at the Black site, if present.
    H=set(G);out=[]
    assert all(len(e)==3 for e in H)
    while H:
        queue=[root]if any(root in e for e in H) else [next(iter(next(iter(H))))]
        seen=set(queue)
        for v in queue:
            for e in list(H):
                if v not in e:continue
                child=e-{v}
                assert seen.isdisjoint(child)
                H.remove(e);out.append(child);queue.extend(child);seen.update(child)
    return out

def base(G):
    p,=[e for e in G if len(e)==2]
    for b in set().union(*G)|{None}:
        w=next(iter(p-{b}))
        Y=tree((e for e in G if w not in e),b)
        verify_pairs(move(G,b,w),Y)

def choice(data,b):
    X,U,F=data;n=len(X)-1
    # Return the reply, fixed pairs, and zero or one untouched hard ring.
    if not F:
        w=X[-1]if b==X[0]else X[0]
        return w,tree((e for e in goals(data)if w not in e),b),[]
    if len(F)==1:
        i,j=next(iter(F))
        if i!=1:return choice(reflected(data),b)
    else:
        r=next(j for i,j in F if i==1);s=next(i for i,j in F if j==n)
        assert r<s
        left=set(X[:s]+U[1:s]+[F[1,r]])
        if b not in left:return choice(reflected(data),b)
        j=r
    P,T,C=underlying(data)
    if b==X[0]:
        w=X[n];pairs=[];sub=[]
        if j==n:
            pairs=[{U[k],X[k]}for k in range(1,n)]+[{U[n],F[1,n]}]
        else:
            sub=[T[1]-{b},*T[2:j+1],C[1,j]]
            pairs=[{U[k],X[k]}for k in range(j+1,n)]
            if len(F)==2:pairs.append({U[n],F[s,n]})
    else:
        w=X[0];sub=[]
        if len(F)==1:
            pairs=tree([*T[2:],C[1,j]],b)
        else:
            pairs=tree([*T[2:s],C[1,r]],b)
            sub=[T[s]-{X[s-1]},*T[s+1:],C[s,n]]
    return w,pairs,sub

def defend(data):
    G=goals(data);U=set().union(*G)
    for b in U:
        w,pairs,sub=choice(data,b)
        assert w in U and w!=b
        assert all(len(p)==2 for p in pairs)
        S=set().union(*sub);A=set().union(*pairs)
        assert len(A)==2*len(pairs)and not(S&A)and not({b,w}&(A|S))
        assert all(any(t<=e for t in pairs+sub)for e in move(G,b,w))
        if sub:base(sub)

def bad(data):
    X,U,F=data;n=len(X)-1
    for i,j in F:
        if 1<i<j<n:return X[i]
    for (i,j),(k,l)in combinations(F,2):
        common={i,j}&{k,l}
        if common:return U[next(iter(common))]
        a,b=(j,k)if i==1 else (l,i)
        if b<a:return X[b]
    return None

def deadline(data,k):
    X,U,F=data;n=len(X)-1
    G=goals(data)
    assert set(F)=={(1,2),(n-1,n)} and 2<=k<=n-2
    # Each of these routes is a chain of triples between two hard pairs.
    R,T,_=underlying(data)
    left=set().union(R,*T[1:k+1])-{X[k]}
    right=set().union(R,*T[k+1:])-{X[k]}
    assert left&right==R
    for w in (X[0],X[n]):
        H=move(G,X[k],w)
        path=[(X[j-1],U[j])for j in range(k,2,-1)]
        path.extend((X[j],U[j])for j in range(k+1,n-1))
        if w==X[0]:path.extend(((U[2],X[1]),(U[1],F[1,2])))
        else:path.extend(((U[n-1],X[n-1]),(U[n],F[n-1,n])))
        assert len(path)==n-2
        for x,y in path:
            assert {tuple(e-{x})[0]for e in H if x in e and len(e)==2}=={y}
            H=move(H,x,y)
            assert all(len(e)>=2 for e in H)
        assert sorted(map(len,H))==[2,3,3]and len(set().union(*H))==5
        assert all(len(e&f)==1 for e,f in combinations(H,2))
        base(H)

def exhaustive():
    for n in range(2,9):
        A=list(combinations(range(1,n+1),2))
        # Any inadmissible set already has a forbidden singleton or pair.
        good=0
        for size in range(3):
            for C in combinations(A,size):
                data=abstract(n,C)
                x=bad(data)
                if x is None:
                    good+=1;defend(data)
                else:
                    assert not lost_after(goals(data),x)
        assert good==1+(2*n-3)+(n-2)*(n-3)//2
        if n>=4:
            data=abstract(n,((1,2),(n-1,n)))
            for k in range(2,n-1):
                deadline(data,k)
                assert lost_after(goals(data),k)=={0,n}
    print('PASS: every single and every pair of ears through n=8, including off-board replies')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    exhaustive()
