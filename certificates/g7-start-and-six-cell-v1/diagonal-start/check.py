"""Classify all first-station starts; use the neighboring switchline solver."""
from pathlib import Path
from hashlib import sha256
from functools import lru_cache
from runpy import run_path

src = Path(__file__).resolve().parents[1]/"diagonal-switchline"/"check.py"
assert sha256(src.read_bytes()).hexdigest() == "fecf8de28c6a0bcc701de8b254fb03defd5697cd8bb587bfad6e97fa1237d94f"
s = run_path(str(src))
ma, test, take, asm = (s[k] for k in ("ma","test","take","assemble"))
p,q,r,V,F,T,Y = (s[k] for k in ("p","q","r","V","F","T0","Y"))
P,O,R = (asm(s[k]) for k in ("FP","FO","FR5"))


@lru_cache(None)
def force(g,a):
    if not a:
        return ()
    for e in g:
        if e.bit_count()!=2:
            continue
        for u in s["onebits"](e):
            if (e^u)&a:
                continue
            b,w = u.bit_length()-1,(e^u).bit_length()-1
            rest = force(take(g,b,w),a&~u)
            if rest is not None:
                return ((b,w),)+rest
    return None


def check(g,a,seq=None):
    if seq is None:
        seq = force(g,a)
    assert seq is not None
    for b,w in seq:
        assert ma(b,w) in g and not ma(w)&a
        g,a = take(g,b,w),a&~ma(b)
    assert not a
    return len(seq)


def main():
    # In the frame of station 1, station 0 is offset -E.
    H = s["line"](-1,-2,1,0)
    assert H == s["points"](ma(42,49),s["N"]) | s["pts"](3,[55]) | s["points"](V)
    check(O,ma(42,49,38,50),[(49,37),(42,36),(50,48),(56,57),(32,44),(38,43)])
    check(asm(s["FR3"]),ma(55),[(6,7),(55,1)])
    check(P,ma(14,26),[(26,25),(14,2)])
    assert test(F|{V,p}) and not test(F|{V,q}) and not test(F|{s["Z0"]})
    check(F|{V},r,[(26,25),(21,22),(10,16),(39,40),(45,52),(51,27),
                  (57,56),(38,44),(9,33),(15,20),(2,8),(50,14)])
    wins = set()
    for g,number in ((O,25),(P,25),(R,14)):
        cells = sorted(set().union(*[set(s["onebits"](e)) for e in g]))
        count = 0
        for u in cells:
            b = u.bit_length()-1
            assert not test(s["child"](g,u,0))
            for v in cells:
                w = v.bit_length()-1
                h = take(g,b,w)
                if b==w or not test(h):
                    continue
                count += 1
                if g==O:
                    if test(take(g|{T|Y},b,w)):
                        assert w==49 and not test(take(s["old"]|{p},b,w))
                        wins.add((b,w))
                    else:
                        assert not v&T and check(h,T&~u)<=5
                if g==P:
                    if w==26:
                        wins.add((b,w))
                    else:
                        assert check(h,ma(26)&~u)<=5
        assert count==number
    assert wins == {(b,49) for b in (36,37,42,43,48)} | {(b,26) for b in (2,8,14,15,25)}
    print("64 old-safe starts: 5 ticket, 5 hard, 54 ruled out; forced payments PASS")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("run without -O")
    main()
