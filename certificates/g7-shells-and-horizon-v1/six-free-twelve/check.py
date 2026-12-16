"""Stress check of the eight-tick scheduling reduction. No external packages."""
from collections import Counter
from itertools import combinations, product

# Points 0..2 (L), 3..5 (M), 6..7 (outside) are ordered within each
# group. Point 5 is Y, global tick 8. Directions 0,1 are L,M.
MAIN = ((0, (0,1,2)), (1, (3,4,5)))


def side_choices():
    for size in (3,4):
        for pts in combinations(range(8),size):
            for direction in range(4):
                if all(len(set(pts) & set(q)) <= int(direction!=d) for d,q in MAIN):
                    yield direction,pts


def arrangements(options, selected=MAIN):
    # A requested side service must be possible at each of X,Y.
    if all(any(x in pts for _,pts in selected[2:]) for x in (2,5)):
        yield selected
    for i,(d,pts) in enumerate(options):
        more = [(f,q) for f,q in options[i+1:]
                if len(set(pts) & set(q)) <= int(d!=f)]
        yield from arrangements(more,selected+((d,pts),))


def timetables():
    # Interleave the three internally ordered groups.
    for lt in combinations(range(7),3):
        for mt in combinations(sorted(set(range(7))-set(lt)),2):
            yield lt+mt+(7,)+tuple(sorted(set(range(7))-set(lt)-set(mt)))


def can_steal(at, times, dirs, h, x):
    """Overapproximate requests; retain only the priority necessary at Y.

    Allow non-H third requests even if prepaid. If the real scheduler
    serves a line, follow its choice. Otherwise, if extra requests exist,
    let any of them be served: that can only deny more H prepayments.
    Extra misses do not hurt the check because only evidence in favor
    of Y's selected line is required, and earlier ties are unrestricted.
    """
    def visit(t,paid,miss,chosen):
        if t==8:
            yield chosen
            return
        active = [j for j in at[t] if j not in paid or times[j][2]!=t]
        if not active:
            if t!=x and t!=7:
                prepaid = {j for j,v in enumerate(times) if dirs[j]==h
                           and (v[1]==t or (t==0 and v[0]==0))}
                yield from visit(t+1,paid|prepaid,miss,chosen+(-1,))
            return
        if t==x and 0 not in active or t==7 and 1 not in active:
            return
        for j in active:
            if j in (0,1):  # the two mains lose their only contests
                continue
            if t==7 and j not in miss and not any(
                    dirs[k]!=dirs[j] and not set(times[k]) & set(times[j])
                    for k in miss):
                continue
            yield from visit(t+1,paid,miss|(set(active)-{j}),chosen+(j,))
    yield from visit(0,set(),set(),())


def first_four(lpoints,cpoints,h,cd,anchor):
    """All extra pair directions with no collinear triple on ticks 1..4."""
    edges = tuple(combinations(range(4),2))
    spare = [e for e in edges if e not in (lpoints,cpoints)]
    for colors in product(range(-1,4),repeat=4):
        g = {lpoints:0,cpoints:cd,**dict(zip(spare,colors))}
        if any(anchor in e and z==h for e,z in g.items()):
            continue
        if any(len({x for e,z in g.items() if z==d for x in e})
               != 2*sum(z==d for z in g.values()) for d in range(4)):
            continue
        paid = {e for e,z in g.items() if 0 in e and z==h}
        for tick,preferences in enumerate((((0,1),),((0,2),),
                                           ((0,1),(0,2),(1,2))),1):
            urgency = [e for e,z in g.items() if e[1]==tick and z==h]
            for e in urgency+list(preferences):
                if e not in paid and g[e]>=0:
                    paid.add(e)
                    break
        if not {lpoints,cpoints} & paid:
            assert 0 in lpoints
            return True
    return False


def identify(lines,when,h,chosen):
    # Reconstruct the reduced pattern; use only the observed prefix at X.
    x = when[2]
    c,d = chosen[x],chosen[7]
    assert len(lines)==5 and c!=d
    f, = set(range(2,5))-{c,d}
    dirs = [j for j,t in lines]
    assert len({0,1,dirs[c],dirs[d]})==4 and dirs[c]==dirs[f]
    l,m,C,D,F = (set(lines[j][1]) for j in (0,1,c,d,f))
    a, = l&F
    u, = m&C
    n, = m&F
    z, = C&D
    v, = D&F
    assert l=={0,1,2} and C=={u,z,2} and m=={u,n,5}
    assert D=={z,v,5} and F=={a,n,v} and len({z,v,6,7})==2
    assert h!=dirs[c]
    if x==6:
        assert chosen.count(f)==1 and chosen.index(f)<x
    elif x==5:
        # Only outlier r before X. Direction h uses the other point later.
        r, = {i for i in (v,n) if when[i]<x}
        fourth = 1 if r==n else dirs[d]
        assert len({0,dirs[c],h,fourth})==4
        side = m if r==n else D
        assert len(side&C)==1 and not side&l
    else:
        assert x==4
        anchor = u if h==1 else z
        return first_four(tuple(sorted(when[t] for t in l-{2})),
                          tuple(sorted(when[t] for t in C-{2})),
                          h,dirs[c],when[anchor])
    return True


def main():
    options = list(side_choices())
    plans = list(timetables())
    forms = list(arrangements(options))
    assert (len(options),len(plans),len(forms))==(72,210,1486)
    raw,possible = Counter(),Counter()
    for lines in forms:
        dirs = [d for d,_ in lines]
        for when in plans:
            times = [tuple(sorted(when[p] for p in pts)) for _,pts in lines]
            x = when[2]
            if not all(any(t in v[2:] for v in times[2:]) for t in (x,7)):
                continue
            at = [[j for j,v in enumerate(times) if t in v[2:]] for t in range(8)]
            for h in range(4):
                if h in (0,1) and (times[h][0]==0 or not at[times[h][1]]):
                    continue
                for chosen in can_steal(at,times,dirs,h,x):
                    raw[x+1]+=1
                    if identify(lines,when,h,chosen):
                        possible[x+1]+=1
    assert raw=={5:72,6:384,7:840} and possible=={5:16,6:384,7:840}
    print("72 possible sides, 1486 high-line families, 210 timetables")
    print("Relabeled schedules by tick X before tie-breaking:",sorted(raw.items()))
    print("After necessary tick-4 prepayments:",sorted(possible.items()))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("please leave assertions enabled")
    main()
