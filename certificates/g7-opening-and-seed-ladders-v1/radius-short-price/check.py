"""Local seed price at radii one and two. No external dependencies."""
from itertools import product

if not __debug__:
    raise SystemExit("Assertions required")

ARM = {"W":-1, "N":1j, "E":1, "S":-1j, "C":0}
HARD = {"A":("WCE","SCN","WN"), "B":("WCE","SCN","SE"),
        "Z":("WS","NE")}
P = (0,0)
ALLOW = {"A":"A", "B":"B", "a":"AZ", "b":"BZ", ".":"AB"}
# Station fields, literal seven start, slope, possible residual coordinates.
TRAPS = [
    ({P:"a",(1,0):".",(2,0):"b"},-1-2j, 1,(1,5)),
    ({P:"b",(1,1):"a",(-1,0):".",(2,1):"."},-2-1j,1,(1,4)),
    ({P:"A",(0,1):".",(0,2):"."},-4+5j,-1,(1,2,5)),
    ({P:".",(0,1):".",(0,2):"B"},-4+5j,-1,(1,4,5)),
    ({P:"B",(1,-1):"A",(0,1):".",(1,-2):"."},-1+2j,-1,(1,4)),
]


def cross(z,letters):
    i,j = z
    c = (2+1j)*i+(-1+2j)*j
    return {c+ARM[h] for h in letters}


def owner(p):
    for a in ARM.values():
        x,y = int((p-a).real),int((p-a).imag)
        if (x-2*y)%5==0:
            z = (2*x+y)//5,(2*y-x)//5
            assert p in cross(z,ARM)
            return z
    raise AssertionError


def charge(z,color,win,keep):
    cells = cross(z,ARM)
    duties = [cross(z,g) for g in HARD[color]]
    def walk(b,w):
        assert not w&win
        rest = cells&win-b
        if len(rest)<=1 and rest<=keep:
            yield b
        for p in cells-b-w:
            b1 = b|{p}
            for duty in duties:
                q = duty-b1
                if not w&duty and len(q)==1 and not q&win:
                    yield from walk(b1,w|q)
    return min(walk(set(),cross(z,"C" if color=="Z" else "")),key=len)


def forces():
    for rule,a,s,indices in TRAPS:
        window = [a+k*(1+s*1j) for k in range(7)]
        keep = {window[i] for i in indices}
        keys = sorted({owner(p) for p in window})
        assert rule.keys()<=set(keys)
        choices = [ALLOW[rule[z]] if z in rule else "ABZ" for z in keys]
        play = {(z,t):charge(z,t,set(window),keep)
                for z,types in zip(keys,choices) for t in types}
        count = h = 0
        for v in product(*choices):
            b = set.union(*(play[z,t] for z,t in zip(keys,v)))
            q = [i for i,p in enumerate(window) if p not in b]
            assert len(q)<2 or len(q)==2 and q[1]-q[0]>2
            h = max(h,len(b)+max(1,len(q)))
            count += 1
        print("Forced:",count,"cases, Black <=",h)


# Sparse transfer fees for two-by-three station windows, bottom row first.
PAIRS = ("aa","bb","ZZ","ZB","BA","AZ","AB")
Y = {}
for value,words in [
    (-1,"AZaaZB AZaaZZ BAABAZ BAAZAB BAAZAZ BAaaAZ BAbbAZ ZBbbBA ZZBABA "
        "ZZbbAB ZZbbBA bbAZAB bbAZAZ bbaaAZ bbaaaa bbbbAZ bbbbaa"),
    (1,"AZZBZB ZBZBAZ ZBZBBA ZBZBZZ ZBZZAB ZBZZZB ZZABZB"),
    (2,"ZZZBAB ZZZBZB")]:
    for word in words.split():
        Y[word] = value


def dual(x,y):
    templates = []
    for r,_,_,_ in TRAPS:
        for i in range(-min(u for u,v in r),x-max(u for u,v in r)):
            for j in range(-min(v for u,v in r),y-max(v for u,v in r)):
                templates.append([(i+u,j+v,ALLOW[c]) for (u,v),c in r.items()])
    rows = ["".join(s) for s in product("ABZab",repeat=x)
            if all(a+b in PAIRS for a,b in zip(s,s[1:]))]
    edges = []
    for w in product(rows,repeat=y):
        if any(all(w[j][i].upper() in c for i,j,c in t) for t in templates):
            continue
        fee = Y.get("".join(a[:2] for a in w[:3]),0)
        if x==2:
            edges.append((w[:-1],w[1:],3*(w[0][0]=="Z")-1-fee))
        else:
            left,right = (tuple(a[s:s+3] for a in w) for s in (0,1))
            edges.append((left,right,fee))
    f = {u:0 for a,b,c in edges for u in [a,b]}
    for _ in range(50):
        for u,v,c in edges:
            f[u] = min(f[u],f[v]+c)
    assert len(edges)==(959 if x==2 else 1247)
    assert all(f[u]-f[v]<=c for u,v,c in edges)
    print("Integer budget:",x,y,len(edges),len(f),min(f.values()))


def strips():
    # Choice of AA, AB, BB can vary independently after every Z.
    count = 0
    for j,d,h in product(range(3),(1,1j,1+1j,1-1j),ARM):
        a, = cross((0,j),h)
        win = {a+d*k for k in range(7)}
        stations = {owner(q) for q in win}
        blocks = {k//3 for i,k in stations}
        for v in product(("ZAA","ZAB","ZBB"),repeat=len(blocks)):
            chosen = dict(zip(blocks,v))
            def hit(z):
                b,r = divmod(z[1],3)
                c = chosen[b][r]
                return (c=="Z" and cross(z,"C")<=win or
                        any(cross(z,t)<=win for t in HARD[c]))
            assert any(hit(z) for z in stations)
            count += 1
    print("Actual windows and arbitrary stripe choices:",count)


if __name__=="__main__":
    forces()
    dual(2,4)
    dual(4,3)
    strips()
