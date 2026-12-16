"""Physical, memoryless R=2 checker for the W10 232-window construction."""
from collections import defaultdict

if not __debug__:
    raise SystemExit('Assertions required')

D = ((1,0),(0,1),(1,1),(1,-1))
O = ((4,2),(4,-3),(2,5),(1,0),(0,2),(0,6),(3,2),(3,-3))
BASE = ((0,0),(1,1),(1,0),(2,0),(0,1),(0,2),(-1,1),(1,-1))
A = BASE + ((3,0),(4,-1),(1,-2),(2,-1))
T = tuple((x,-y) for x,y in BASE)
G = ((0,0),(1,-1))
SHAPES = (A,tuple((y,x) for x,y in A),T,T,T,T,G,G)
RING = '01 023 135 045 146 127 067'
OLD = '01 045 146 89 8ab 79b 135 0238 127a'
LEFT = '01 045 146 135 023'
NEW = LEFT+' 89 8ab 79b 127a'
GAPS = {(0,0,7),(0,1,1),(0,0,1),(1,3,-1),(1,2,5),(1,2,4),(3,5,3),(3,5,-2)}
BIT = {s: 1<<i for i,s in enumerate('0123456789ab')}


def mask(s):
    return sum(BIT[t] for t in s)


def targets(spec):
    return tuple(map(mask,spec.split()))


def distance(p,q):
    return max(abs(x-y) for x,y in zip(p,q))


def make_rule(points):
    """Returns a bit for a physical answer, 0 for a pass."""
    n = len(points)
    names = '0123456789ab'[:n]
    read = {x:mask(''.join(y for y in names
                          if distance(points[i],points[int(y,16)])<=2))
            for i,x in enumerate(names)}
    if n==2:
        def domino(x,b,w):
            return 3 & ~(b|w)
        return domino,read
    arms = targets(LEFT if n==12 else RING)
    incident = {x:tuple(h for h in arms if h&BIT[x]) for x in names}

    def reply(x,b,w):
        # Black has just played x. Expose only the radius-two view.
        b,w = b&read[x],w&read[x]

        def first(order):
            for t in order:
                assert BIT[t]&read[x]
                if not BIT[t]&(b|w):
                    return BIT[t]
            return 0

        if n==8 or x in '0123456':
            if not w&3:
                preferred = '1' if n==12 else '0'
                return 3 ^ BIT[x] if x in '01' else BIT[preferred]
            for goal in incident[x]:
                assert goal&~read[x]==0
                left = goal&~b
                if not w&goal and left.bit_count()==1:
                    return left
            if n==12 and x=='2' and not w&BIT['1']:
                return first('7a')
            return first('01')

        assert BIT['8']&read[x]
        if not w&BIT['8']:
            if x in '8b':
                return first('9a')
            if x=='9':
                return first('8')
            if not b&(BIT['8']|BIT['b']):
                return first('8')
            return first('2' if x=='7' else '8b')
        if x=='7':
            return first('2b' if b&BIT['a'] else 'b')
        return first({'a':'2','b':'97','9':'b'}[x])

    return reply,read


def replay(points,spec):
    answer,read = make_rule(points)
    edge = targets(spec)
    n = len(points)
    names = '0123456789ab'[:n]
    all_cells = (1<<n)-1
    states = {(0,0)}
    todo = [(0,0)]
    branches = 0
    while todo:
        b,w = todo.pop()
        assert not b&w
        assert all(w&h or (h&~b).bit_count()>=2 for h in edge)
        free = all_cells&~(b|w)
        for x in names:
            bit = BIT[x]
            if not bit&free:
                continue
            # One move, and independently a possible unsolicited White gift.
            y = answer(x,b|bit,w)
            assert y==0 or (y.bit_count()==1 and y&free&read[x] and y!=bit)
            branches += 1
            for child in ((b|bit,w|y),(b,w|bit)):
                if child not in states:
                    states.add(child)
                    todo.append(child)
    print('PASS',n,'sites:',len(states),'colorings,',branches,'Black branches')
    return len(states)


def rep(x,y):
    k,r = divmod(x+y,10)
    t = (x-5*k)%6
    return t,r-t


def geometry():
    own = {}
    for i,((x,y),shape) in enumerate(zip(O,SHAPES)):
        for j,(u,v) in enumerate(shape):
            a,b = x+u,y+v
            assert rep(a,b) not in own
            own[rep(a,b)] = i,1<<j,a,b
    assert len(own)==60
    old,new = set(),set()
    specs = [(targets(g),targets(h)) for g,h in
             [(OLD,NEW)]*2+[(RING,RING)]*4+[('01','01')]*2]
    for x,y in own:
        for d,(u,v) in enumerate(D):
            parts = defaultdict(int)
            for k in range(7):
                a,b = x+k*u,y+k*v
                i,bit,p,q = own[rep(a,b)]
                assert rep(a-p,b-q)==(0,0)
                parts[i,a-p,b-q] |= bit
            for col,matches in enumerate((old,new)):
                if any(h&s==h for (i,dx,dy),s in parts.items() for h in specs[i][col]):
                    matches.add((d,x,y))
    total = {(d,x,y) for x,y in own for d in range(4)}
    assert old==new==total-GAPS
    assert tuple(sum(d==j for d,x,y in new) for j in range(4))==(57,57,60,58)
    print('PASS exactly the old 232/240, H,V,NE,SE = 57,57,60,58')


def feedback():
    play,read = make_rule(A)
    def walk(script):
        b=w=0
        for x,y in script:
            assert not BIT[x]&(b|w)
            b |= BIT[x]
            assert play(x,b,w)==BIT[y]
            w |= BIT[y]
        return b,w
    u = walk(['98','a2'])
    v = walk(['a8'])
    assert not read['7']&BIT['9'] and read['7']&BIT['2']
    assert ((u[0]^v[0]) | (u[1]^v[1]))&read['7']==BIT['2']
    walk(['98','a2','7b'])
    walk(['a8','72'])
    # Radius one cannot guard these two original T duties.
    assert {'01','067'}<=set(RING.split()) and distance(T[6],T[7])==2
    print('PASS feedback at site 2; local-duty lower bound R >= 2')


if __name__=='__main__':
    assert replay(A,NEW)==60128
    replay(SHAPES[1],NEW)
    replay(T,RING)
    replay(G,'01')
    geometry()
    feedback()
