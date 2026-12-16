# Three mirrored points are necessary even for two disjoint sevens

The two windows do not just ask for a ticket each. Their left ends
cannot use the same single ticket, but if they use two separate tickets
Black can collect both ends while forcing White off their common duty.
A third point permits one ticket to be usable only together with either
of two others. This is **not** a lower bound on arbitrary interactive
one-bit or two-bit protocols, and is not a density improvement.

## Geometry and rules

Pure blocking, empty board, Black starts. Use the two horizontal windows
from (0,0) and (0,1). Label the left cells A,B,C at (0,0),(0,1),(0,2);
on the right c,d,e,f are (6,0),(5,0),(5,1),(6,1). Give the left the
target ABC and the right cf. At each x=1,2,3,4 pair (x,0) with (x,-1)
and (x,1) with (x,2), as additional targets. Give x=1,2 to the left and
x=3,4 to the right. Thus there are 23 cells, all local duties collinear,
and two real seven-windows cut 3+4. These are selected duties, not the
game on *all* sevens in a containing rectangle.

Pairing the pads suffices for White; conversely Black may take all
on-window pads first, forcing their mates. This works locally as well,
since no response on a virtual point can pay a physical hard pair.
The core problem is therefore ABC, cf, and the crossings A·cd and B·ef.
Both left arms are singletons after stripping prechargeable pads.

Use the complementary monotone port protocol of the dual-seam note.
Each of k points has a local copy on each side. Each local game must
be White with the original internal duties and some monotone forbidden
Black configurations. For each crossing, its completion and any
complementary assignment of all k points must violate at least one side.

It suffices to test **one pair of monotone functions** g,h on the left.
Indeed, evaluate each original left predicate with only the A contact
black, then with only B, giving g,h. On the right, when only cd is
black the predicate must include g*(T) = NOT g(complement T), and
similarly ef requires h*. By monotonicity these tests give necessary
local obligations on all larger inputs; conversely the reduced obligations
already suffice. Thus conjunctions involving both contacts or additional
real inputs cannot evade the lower bound.

## Why two points cannot work

With two points p,q the monotone gates are 0, 1, p, q, p AND q, p OR q.
A constant forces a hard real arm. The left arms are singletons; a hard
cd or ef meets the hard cf at one point and gives Black an immediate
fork. OR on the left gives two pairs sharing a singleton. AND on the
left requires OR on the right, e.g. cdp, cdq: Black c forces f, then d
forks p,q. The ef case exchanges c with f and d with e.

Thus only ordinary p,q are possible. Sharing one creates a fork there;
separating them lets Black take A, B, C in order, with the first two
moves forcing White on the tickets. Fewer points cannot help.

## Three suffice

Add to the left and right, respectively:

    A p, B p q, B q r              cd p, ef q, ef p r.

These use p and q AND (p OR r), dual to p and q OR (p AND r).
Each simultaneous local game is White by the tiny minimax in check.py.
Feed a real Black move to its side and execute the local White reply.
A virtual reply becomes Black on the opposite copy; continue there.
Every transfer consumes one fresh point, hence there are at most three.
Passes and demands for cells already physically White can use free
spares, ignored in the simulated local policies.

No crossing can be filled even before the final reply: if so, finish
the remaining virtual points on paper. Start on the side owing a reply,
follow its local defense and, if it chose a real move or passed, give
it any free virtual White point as an extra gift. Mirror that virtual
point as Black on the other side, and continue. No local target can be
lost, yet every complementary completion of the points with both arms
Black loses on one side. This contradiction does not require any
extra physical moves.

Run `python3 -B check.py`. No dependencies. For k=0,1,2,3 the numbers
of ordered left gate choices are 4,9,36,400; compatible counts 0,0,0,18.
The concrete pair replays all 105 core Black histories, including 20
three-transfer replies counted in the unfolded prefix tree. A final
unpaired Black move is checked immediately, before any reply.
