"""Plane spot checks; the accompanying proof, not enumeration, covers all k."""
D = ((1,0), (0,1), (1,1), (1,-1))


def arm(k):
    black = {(i+j,-j) for i in range(2,k-1) for j in range(2,k)}
    white = ({(j,-j) for j in range(3,k+1)}
             | {(1+j,-j) for j in range(2,k+1)}
             | {(k-1+j,-j) for j in range(1,k)}
             | {(x,1) for x in range(4,k+2)}
             | {(x,-k) for x in range(k+2,2*k-1)}
             | {(k+j,-j) for j in range(1,k-1)})
    pairs = [((i,0), (i+1,-1)) for i in range(2,k-1)]
    return black, white, pairs


def check(k, black, white, pairs):
    mate = {u:v for a,b in pairs for u,v in ((a,b),(b,a))}
    assert len(mate) == 2*len(pairs) and not black & white
    assert not (black | white) & mate.keys()
    for dx,dy in D:
        starts = {(x-i*dx,y-i*dy) for x,y in black | white | mate.keys()
                  for i in range(k)}
        for x,y in starts:
            e = {(x+i*dx,y+i*dy) for i in range(k)}
            assert not (e <= black or e <= white)
            if any(mate.get(u) in e for u in e):
                continue
            assert len(e - mate.keys()) >= 3
            assert not (e & black) or (e & white)


def verify(k):
    b,w,p = arm(k)
    swap = lambda z: z[::-1]
    B,W = b | set(map(swap,b)), w | set(map(swap,w))
    P = p + [(swap(a),swap(c)) for a,c in p]
    assert len(B) == 2*(k-2)*(k-3) and len(W) == 12*k-22
    check(k,B,W,P)
    star = [((s*a,s*c),(2*s*a,2*s*c)) for a,c in D for s in (-1,1)]
    check(k,{(0,0)},set(),star)
    assert max(max(map(abs,z)) for z in B | W | {u for e in P for u in e}) < 2*k
    assert 10*k - 2*k - 2 >= k
    areas = []
    for tr in (lambda z:z,swap):
        axis = [tr((x,0)) for x in range(-1,k)]
        assert not set(axis) & (B | W)
        area = set(axis)
        attack, reply = B | {(0,0)}, W.copy()
        for i in range(2,k-1):
            cell, mate = tr((i,0)), tr((i+1,-1))
            e = {tr((i+j,-j)) for j in range(k)}
            assert not e & reply and e - attack == {cell,mate}
            assert (cell,mate) in P
            area |= e
            attack.add(cell)
            reply.add(mate)
        attack.add(tr((1,0)))
        assert len(attack - B) == k-1
        for sub in (axis[:k],axis[1:]):
            assert not set(sub) & reply and len(set(sub)-attack) == 1
        assert set(axis)-attack == {axis[0],axis[-1]}
        areas.append(area)
    assert areas[0] & areas[1] == {(0,0)}
    print(f"k={k}: {len(B)} central Black, {len(W)} central White, "
          f"{len(P)} central pairs, {len(B)+len(W)} rounds")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Please leave assertions enabled")
    for size in (6,7,8,10,13,20):
        verify(size)
