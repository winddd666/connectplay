"""An eight-step bottleneck without a response table. Python standard library."""
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from runpy import run_path

if not __debug__:
    raise SystemExit("Assertions required")

BASE = Path(__file__).resolve().parents[1] / "two-for-one" / "check.py"
assert sha256(BASE.read_bytes()).hexdigest()==(
    "e1bcb53459fbe562eb0fefca36aca68aa21af2271afec53bd0192acadb6df265")
api = run_path(str(BASE))
# Only the geometry and local goal labels are imported.
for key in ("add","arm","center","lab","owner","phase","pt","sites","gap","D",
            "F","ARM","H","A"):
    globals()[key] = api[key]

STAR = [((16,7),(17,8)),((16,8),(16,9)),((20,3),(21,4)),((21,3),(22,3)),
        ((20,7),(19,6)),((19,7),(18,7)),((24,3),(23,2)),((24,2),(24,1))]
TARGET = frozenset(gap(8)[1:-1])


def station(p):
    return owner(p)[0]


def stations(v):
    return set(map(station,v))


@lru_cache(None)
def board(z):
    return sites(z,ARM)


@lru_cache(None)
def local(z):
    return tuple(sites(z,lab(z,h)) for h in H)


def shift(x,d,k):
    return add(x,D[d],k)


def old(line):
    a = min(line)
    assert line=={shift(a,3,k) for k in range(7)}
    z,c = owner(a)
    assert c!='E' or phase(z)<6


def no_seven(b):
    return not any(all(shift(p,d,k) in b for k in range(1,7))
                   for p in b for d in range(4))


def must(b,w,x,y):
    # Black enters first or the duty was already activated.
    assert x not in b|w and y not in b|w and x!=y
    z = station(x)
    assert board(z).isdisjoint(w) or b&board(z)
    assert any(not e&w and e-(b|{x})=={y} for e in local(z))


def fork(b,w,a,d):
    m,n = a-b,d-b
    assert not (a|d)&w and len(m)==len(n)==2 and len(m&n)==1
    hub, = m&n
    assert no_seven(b|{hub})
    return hub


@lru_cache(None)
def forced(z,b,w):
    # All local extensions alternating a Black and a forced mate.
    out = {(b,w):()}
    for x in board(z)-b-w:
        nb = b|{x}
        for duty in local(z):
            if duty&w or len(duty-nb)!=1:
                continue
            y, = duty-nb
            for state,tail in forced(z,nb,w|{y}).items():
                out.setdefault(state,((x,y),)+tail)
    return out


def script(b,w,a,d=None):
    # d=None means complete a except for its one reserved terminal.
    reserved = d is None
    if reserved:
        d = frozenset()
    if (a|d)&w:
        return None
    states = {(0,0,0):()}
    for z in sorted(stations(a|d)):
        u,v = a&board(z),d&board(z)
        nxt = {}
        for (nb,nw),moves in forced(z,board(z)&b,board(z)&w).items():
            if (u|v)&nw:
                continue
            for (i,j,k),seq in states.items():
                key = i+len(u-nb),j+len(v-nb),k+len((u&v)-nb)
                if key[0]>2 or key[1]>2 or key[2]>1:
                    continue
                if key not in nxt or len(nxt[key])>len(seq)+len(moves):
                    nxt[key] = seq+moves
        states = nxt
    return states.get((0,0,0) if reserved else (2,2,1))


def replay(b,w,moves,support):
    for x,y in moves:
        assert {station(x),station(y)}<=support
        must(b,w,x,y)
        b,w = b|{x},w|{y}
    assert no_seven(b)
    return b,w


def templates(z):
    # (first arm of old line, start offset, hub offset, local duty)
    for axis,j,h,k in [('E',-2,2,2),('E',-3,2,2),('S',-4,1,0)]:
        origin = pt(z,axis)
        sign = 1 if A(z) else -1
        a = frozenset(shift(origin,3,v*sign) for v in range(j,j+7))
        hub = shift(origin,3,h*sign)
        d = local(station(hub))[k]
        old(a)
        assert a&d=={hub}
        yield a,d


def parts(L,d):
    groups = [{station(L[3])}]
    assert L[3]==center(station(L[3]))
    for sign in (1,-1):
        a,x,y = L[::sign][:3]
        z = station(x)
        assert station(y)==z!=station(a)
        if d==2:
            assert {x,y}=={pt(z,'S'),pt(z,'E')}
            groups.append({station(a)})
            groups.append(set().union(*(stations(e) for e,h in templates(z))))
        else:
            groups.append(stations(shift(a,3,sign*j) for j in range(-3,3)))
    assert sum(map(len,groups))==len(set().union(*groups))==(23 if d==2 else 9)
    return groups


def force_corner(b,w,x):
    y, = local(station(x))[2]-{x}
    if x in b:
        assert y in w
    else:
        must(b,w,x,y)
    return b|{x},w|{y}

def check(L,d,b,w):
    groups = iter(parts(L,d))
    stats = Counter()
    origin = set(b)
    z, = next(groups)
    assert not w&set(L)
    center_move = L[3]
    if center_move not in b:
        if board(z)&b:
            y = pt(z,'E' if pt(z,'W') in b else 'S')
            must(b,w,center_move,y)
        else:
            assert not board(z)&w
            fork(b|{center_move},w,local(z)[0],local(z)[2])
        b = b|{center_move}
    # Every arbitrary White allowed inside a group lands in a station
    # never used by the subsequent groups. Track only old fixed Whites.
    for sign in (1,-1):
        q = L[::sign]
        x,u,v = q[:3]
        z = station(u)
        if d==3:
            region = next(groups)
            y, = {u,v}&local(z)[2]
            t, = {u,v}-{y}
            b,here = force_corner(b,w,x)
            b,here = force_corner(b,here,y)
            assert t not in b|here
            b = b|{t}
            if set(L)<=b:
                continue
            # A reply outside region leaves the original [-3,3] payable.
            a = frozenset(shift(x,3,sign*k) for k in range(-3,4))
            old(a)
            terminal = shift(x,3,-sign)
            assert station(terminal) in region and not a&here
            assert a-board(station(center_move))<=set().union(*map(board,region))
            seq = script(b,here,a-{terminal})
            assert seq is not None
            nb,nw = replay(b,here,seq,region)
            assert a-nb=={terminal} and a.isdisjoint(nw)
            stats['SE'] += 1
            stats['depth'] = max(stats['depth'],len(nb-origin)+1)
            continue
        assert next(groups)=={station(x)}
        b,_ = force_corner(b,w,x)
        region = next(groups)
        assert z in region and board(z).isdisjoint(b|w)
        s,e = pt(z,'S'),pt(z,'E')
        # Anything outside W,N,C on S concedes the N fork.
        fork(b|{s},w,local(z)[1],local(z)[2])
        assert board(z)&set(L)=={s,e}
        b = b|{s,e}
        if set(L)<=b:
            continue
        for reply in 'WNC':
            here = w|{pt(z,reply)}
            for nth,(a,h) in enumerate(templates(z)):
                if (nth<2)!=(reply=='W'):
                    continue
                seq = script(b,here,a,h)
                if seq is None:
                    continue
                nb,nw = replay(b,here,seq,region)
                assert stations(a|h)<=region
                fork(nb,nw,a,h)
                stats['NE'+str(nth)] += 1
                stats['depth'] = max(stats['depth'],len(nb-origin)+2)
                break
            else:
                raise AssertionError('Missing NE certificate')
    assert next(groups,None) is None
    assert b==origin|set(L)
    return stats


def main():
    roots = 0
    for t in range(9):
        b,w = set(),set()
        for x,y in STAR[:t]:
            must(b,w,x,y)
            b.add(x)
            w.add(y)
        assert no_seven(b) and no_seven(w)
        stats = Counter()
        for r in range(4,12):
            d = 2 if r<6 else 3
            L = gap(r)[1:-1]
            support = set().union(*parts(L,d))
            box = set().union(*map(board,support))
            extent = max(max(abs(a-q),abs(c-h))for a,c in box for q,h in L)
            assert extent<=25
            shifts = set()
            for p in stations(b):
                for z in support:
                    i,j = add(p,z,-1)
                    # Any center within 8 physical steps.
                    for a in range(i-5,i+6):
                        for c in range(j-5,j+6):
                            if phase((a,c))==0 and max(map(abs,center((a-i,c-j))))<=8:
                                shifts.add((a,c))
            for s in shifts|{None}:
                if s is None:
                    q,b0,w0 = L,set(),set()
                else:
                    q,b0,w0 = [add(x,center(s)) for x in L],b,w
                if w0.intersection(q):
                    assert set(q)==TARGET
                    stats['skip'] += 1
                    continue
                full = b0|set(q)
                for a in full:
                    for direction in range(4):
                        if all(shift(a,direction,j)in full for j in range(1,7)):
                            assert direction==d and a==q[0]
                result = check(q,d,b0,w0)
                stats['depth'] = max(stats['depth'],result.pop('depth',0))
                stats.update(result)
                stats['roots'] += 1
        assert stats['depth']<=13
        assert stats['skip']==int(t>0)
        roots += stats['roots']
        print('prefix',t,dict(stats))
    assert roots==986
    print('PASS',roots,'direct completions with protected alternatives')


if __name__=='__main__':
    main()
