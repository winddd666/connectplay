"""W10: paired buffers and the low-load obstruction. Standard library only."""
from collections import Counter, defaultdict
from itertools import product

if not __debug__:
    raise SystemExit("Please run without -O")
D = ((1,0),(0,1),(1,1),(1,-1))
O = ((4,2),(4,-3),(2,5),(1,0),(0,2),(0,6),(3,2),(3,-3))
T = ((0,0),(1,1),(1,0),(2,0),(0,1),(0,2),(-1,1),(1,-1))
A = T + ((3,0),(4,-1),(1,-2),(2,-1))
P = (A,tuple((y,x) for x,y in A)) + (tuple((x,-y) for x,y in T),)*4 + (((0,0),(1,-1)),)*2
SIX = '01 045 146 89 8ab 79b'
RING = '01 023 135 045 146 127 067'
OLD = (SIX+' 135 0238 127a',)*2 + (RING,)*4 + ('01',)*2
THIN = ('01 146 89 8ab 79b',)*2 + ('01 045 127','01 023 067',
                                   '01 023 146','01 023 067','01','01')
GAPS = {(0,0,7),(0,1,1),(0,0,1),(1,3,-1),(1,2,5),(1,2,4),(3,5,3),(3,5,-2)}


def es(s):
    return sum(2**-len(t) for t in s.split())


def rep(x,y):
    k,r = divmod(x+y,10)
    u = (x-5*k) % 6
    return u,r-u


index = {}
for i,((x,y),ps) in enumerate(zip(O,P)):
    for j,(a,b) in enumerate(ps):
        p = x+a,y+b
        assert rep(*p) not in index
        index[rep(*p)] = i,format(j,'x'),p
assert len(index) == 60
orbits = {(d,x,y) for d in range(4) for x,y in index}


def line(d,x,y):
    u,v = D[d]
    return {(x+k*u,y+k*v) for k in range(7)}


def split(points):
    # Keys include the actual displacement, not just the group type.
    z = defaultdict(set)
    for x,y in points:
        i,j,(a,b) = index[rep(x,y)]
        t = x-a,y-b
        assert rep(*t) == (0,0)
        z[i,*t].add(j)
    return z


def covers(ledger):
    return {k for k in orbits if any(set(e) <= s for (i,x,y),s in split(line(*k)).items()
                                    for e in ledger[i].split())}


def vec(c):
    return tuple(sum(j[0]==d for j in c) for d in range(4))


def local_test(board, targets, left, right=None):
    # At each first Black move, the prescribed answer then forced pairs must
    # include a whole unplayed pair in EVERY remaining target.
    for z in board:
        if not right:  # support on 789abq
            if z == '8':
                w,pairs = '9',['ab','7q']
            else:
                w,pairs = '8',['9b','aq']
                if z != '7':
                    pairs = [p.replace(z,'7') for p in pairs]
        else:
            w,links = right if z == left[0] else left
            pairs = [p.replace(z,links[0]) for p in links[1:]]
        assert w in board and w != z
        assert len(set(''.join(pairs)+z+w)) == 2*len(pairs)+2
        assert set(''.join(pairs)) <= set(board)
        for e in targets.split():
            assert set(e) <= set(board)
            assert w in e or any(set(p)<=set(e) for p in pairs), (z,w,e,pairs)


def force(seq,targets):
    # The last move either completes a target or leaves two different singletons.
    # Earlier moves have an explicitly checked compulsory reply. A deviation
    # or a reply anywhere else instead lets Black finish on the next turn.
    B,W = set(),set()
    for j,(b,w) in enumerate(seq):
        assert b not in B|W
        B.add(b)
        live = [t-B for t in targets if not t&W]
        ones = set().union(*(t for t in live if len(t)==1))
        if w is None:
            assert j+1==len(seq) and (set() in live or len(ones)>=2)
            return
        assert w in ones and w not in B|W
        W.add(w)
    assert False


def letters(seq,targets):
    force([(b,w if w!='-' else None) for b,w in seq.split()],
          [set(t) for t in targets.split()])


def positive():
    local_test('012456pq','01 045 146 15p 02p 12q',
               ('0',('1','46','5p','2q')),('1',('0','45','2p','6q')))
    local_test('789abq','89 8ab 79b 7aq',None)
    local_test('01234567', RING,('0',('1','35','46','27')),('1',('0','23','45','67')))
    assert es('01 045 146 15p 02p 12q') == es('89 8ab 79b 3p 7aq') == 7/8
    # p marks both 15|3 and 02|38; the 38p clause follows from 3p.
    # Any other partition of the three requests among shared ports fails.
    letters('10 p-', '01 15p 12p')       # first and third port coincide
    letters('3p 8-', '89 3p 38q')        # first and second port differ
    # After 1/0,2, any white outside 789ab leaves this attack.
    letters('89 a-', '89 8ab 7a')
    # If White is inside 789ab then 3 forces 5 by 135.
    base = covers((SIX,)*2+OLD[2:])
    p = covers((SIX+' 135 023',)*2+OLD[2:])
    both = covers((SIX+' 135 023 127a',)*2+OLD[2:])
    assert base < p < both and both == covers(OLD) == orbits-GAPS
    assert (len(base),len(p),len(both)) == (206,224,232)
    assert vec(both) == (57,57,60,58)
    print('PASS two ports: 206 + 18 + 8 = 232/240',vec(both))


def point(block,j):
    i,dx,dy = block
    x,y = O[i]
    u,v = P[i][int(j,16)]
    return x+dx+u,y+dy+v


def attack(*wanted):
    blocks = split(set().union(*wanted))
    targets = list(wanted)
    seq,finish = [],[]
    for k,s in sorted(blocks.items()):
        i = k[0]
        targets += [{point(k,j) for j in t} for t in THIN[i].split()]
        # Local scripts cover each pad needed by the one or two real sevens.
        # For a SE fork the A/B centers (1) are charged, leaving 3,5 alive.
        if i < 2:
            if s==set('7b'):
                scripts = ''
                finish = [(point(k,'8'),point(k,'9')),(point(k,'b'),None)]
            elif '1' in s:
                scripts = '10'
            else:
                scripts = {'9b':'98 b7','6':'10 64','9':'98'}[''.join(sorted(s))]
        elif i in (3,5):
            assert s<=set('37')
            scripts = '01 32 76'
        elif i in (2,4):
            scripts = {'0':'01','1':'10','04':'01 45','14':'10 46','12':'10 27',
                       '02':'01 23','2':'10 27' if i==2 else '01 23'}[''.join(sorted(s))]
        else:
            assert len(s)==1
            scripts = '01' if '0' in s else '10'
        seq += [(point(k,b),point(k,w)) for b,w in scripts.split()]
    if not finish:
        if len(wanted)==1:
            seq[-1] = (seq[-1][0],None)
        else:
            common = set.intersection(*wanted)-{b for b,w in seq}
            assert len(common)==1
            finish = [(common.pop(),None)]
    force(seq+finish,targets)
    return len(seq)+len(finish)  # includes fork but not its completion


def barrier():
    for a,b in zip(THIN,OLD):
        assert set(a.split())<=set(b.split())
    assert sum(len(z.split()) for z in THIN) == 24
    assert sum(len(z.split()) for z in OLD) == 48
    assert es('01 146')==3/8 and es('89 8ab 79b')==1/2
    assert all(es(s)<=1/2 for s in THIN[2:])
    assert vec(covers(THIN)) == (28,19,30,48)
    incidents = Counter()
    lengths = []
    for d,x,y in sorted(GAPS):
        a = line(d,x,y)
        if d<2:
            lengths.append(attack(a))
        else:
            assert d == 3
            for shift in (-4,-3,-2,2,3,4):
                b = line(d,x+shift,y-shift)
                lengths.append(attack(a,b))
                k = d,*rep(x+shift,y-shift)
                assert k not in GAPS
                incidents[k] += 1
    assert len(incidents)==6 and set(incidents.values())=={2}
    print('PASS thin obstruction: 24/48 duties, 125/240 direct;',
          len(lengths),'attacks; <=',max(lengths)+1,'Black moves incl. fork finish')


if __name__ == '__main__':
    positive()
    barrier()
