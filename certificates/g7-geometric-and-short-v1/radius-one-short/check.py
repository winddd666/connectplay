"""Coordinate checks for the 12 x 12 deadline proof. No search required."""
from itertools import permutations, product

if not __debug__:
    raise SystemExit("Enable assertions")
BOARD = set(product(range(12), repeat=2))
READ = {(i,j) for i,j in BOARD if min(i,j) <= 1}


def marked(d, p):
    code = d[sum(p) % 2]
    return p[code // 3] % 3 == code % 3


def patterns():
    # Recover each parity rule directly from all six permutations.
    for e in range(2):
        patterns = set()
        samples = set()
        for perm in permutations(range(3)):
            pts = set()
            for i,j in product(range(11), repeat=2):
                if (i+j) % 2 == e:
                    u, v = (i+j-e)//2, (i-j-e)//2
                    if perm[u%3] == v%3:
                        pts.add((i,j))
            found = [k for k in range(6)
                     if all(((i,j) in pts) == marked((k,k), (i,j))
                            for i,j in product(range(11), repeat=2)
                            if (i+j) % 2 == e)]
            assert len(found) == 1
            patterns.add(found[0])
            sample = frozenset((i,j) for i,j in pts if min(i,j)==0 and max(i,j)<6)
            samples.add(sample)
        assert len(patterns) == len(samples) == 6


def count(d, t, region, read):
    """All marked squares in region must be payable by t. Check simultaneous deadlines."""
    assert t <= BOARD and not t & read and read <= BOARD
    paid = 0
    early = t | read
    late = set()
    for x,y in region:
        corners = set(product((x,x+1),(y,y+1)))
        assert corners <= BOARD
        if not marked(d, (x,y)):
            continue
        paid += 1
        if corners <= t:
            continue
        side = corners & t
        assert len(side) == 2
        (i,j),(u,v) = side
        assert abs(u-i)+abs(v-j) == 1
        late |= corners-side
        for i,j in side:
            for r in (1,2):
                early.add((i+r*(2*i-2*x-1), j+r*(2*j-2*y-1)))
    assert early <= BOARD and not early & late
    return paid


def two(d, i, j, read):
    t = {(i,j),(i,j+1)}
    assert count(d, t, {(i-1,j),(i,j)}, read)+1 > len(t)


def same_type(d):
    if d[0]==d[1]:
        i = 3+d[0]
        t = {(i,j) for j in range(2,9)}
        k = count(d, t, {(i,j) for j in range(2,8)}, READ)
        for v in range(3):
            assert k + sum(j%3==v for j in range(2,8)) > len(t)
    else:
        i, = (i for i in range(3,6) if {(i-1)%3,i%3}==set(d))
        for v in range(3):
            j, = (j for j in range(3,9) if j%3==v and marked(d,(i,j)))
            two(d,i,j,READ|{(i,2)})


def transpose(d):
    return tuple((x+3)%6 for x in d)


def rectangle(d,a,b,read):
    t = set(product(range(a,a+5), range(b+1,b+4)))
    k = count(d,t,set(product(range(a,a+4),range(b,b+4))),read)
    assert k==8
    for u,v in product((0,1), repeat=2):
        def bill(offsets, hits):
            return min(sum(sum(x%3==r for x in offsets) for r in rs)
                       for rs in product(range(3),repeat=len(hits))
                       if all((r==0)==h for r,h in zip(rs,hits)))
        h = bill(range(4), (0,u,0))
        w = bill(range(1,3), (0,0,v,0,0))
        assert k+h+w == 16+u-v
        assert max(k+h+w, 16+v-u) > len(t)


def mixed(d):
    a,b = 3+min(d),max(d)
    s = {3:9,4:1,5:2}
    assert s[a]%3==a%3 and s[b]%3==b%3
    read = (READ | set(product(range(a,a+5),(s[b],s[b]+1)))
            | set(product((s[a],s[a]+1),range(b,b+5))))
    assert not read & set(product(range(a-1,a+6),range(b-1,b+6)))
    for i in (a,a+1,a+3,a+4):
        j, = (j for j in (b,b+3) if marked(d,(i-1,j)) and marked(d,(i,j)))
        two(d,i,j,read)
    rectangle(d,a,b,read)
    # Transposed tests are verified when the transposed d is processed.
    assert transpose(transpose(d)) == d


patterns()
for d in product(range(6), repeat=2):
    if max(d)<3:
        same_type(d)
    elif min(d)>=3:
        same_type(transpose(d))
    else:
        mixed(d)

n = 3456
assert (n//12)**2 == 82944 > 24*n-18 == 82926
assert n*n+4 == 11943940
print("36 D types; simultaneous 12x12 deadlines; 82,944 > 82,926; horizon 11,943,940")
