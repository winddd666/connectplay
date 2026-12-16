# At vertical separation seven, two seams are no longer independent

**From empty.** In the blocking game with the four lattice directions, suppose
any two Black moves so far differ in y by at least seven. There is no restriction
on x or arrival order. Answer every Black at its northeast neighbor. After
**each** reply we can mark a disjoint matching of empty cells such that

* every seven with Black but no White contains a whole marked pair;
* every seven still completely empty and containing no whole marked pair
  has **at least five free cells** (not even one end of an external marked pair).

Each Black center owns seven pairs. Endpoints are at Chebyshev distance at
most four except that the single site five steps west is allowed. The only
things we may rebuild are the marks, not the actual stones. No bound on
rebuilding cost is claimed. This is a prefix invariant with a spacing
hypothesis, not a complete defense against unrestricted Black. One may switch
from such a certified prefix to the separate five-free survival strategy.

It also works on a 20 by 20 board or an open vertical strip W=10,12 for sevens
entirely on that board. Simulate the plane and, if NE is out, use an empty
in-board neighbor (earlier stones are too far away). Discard pairs cut by the
boundary or hit by a replacement White. A still-live in-board seven cannot
lose an internal pair this way, and dropping external endpoints only helps.

## Why the third packet matters

A packet at the origin has Black O, White (1,1), and one pair on each ray
W,E,S,N,SW,NW,SE, at two distinct integral distances in the allowed range.
It must by itself satisfy both bullets. These self-sufficient radial packets
are the menu throughout. A guarded seven contains White or a full pair.
We call its load zero; on all other sevens the load is the number of endpoints.
A packet's load never exceeds two.

As an example take centers (0,0),(0,-7),(0,-14). Each row lists the seven
distance pairs in the order above:

    12 12 14 12 34 23 13
    34 23 12 12 23 12 34
    34 23 12 12 13 14 23

Every two packets pass alone. But the vertical seven on x=-4 from y=-4
to -10 contains one unmatched endpoint from each, at y=-4,-7,-10.
It has only four free cells. Even optimizing all choices jointly, if we
take away the western fifth site, the 17 successive anchors with x-increments

    3 -1 -2 3 3 -1 3 -2 3 -1 3 -2 3 -3 -3 3

(all y-increments -7) admit **no** solution in that radius-four menu. Ignoring
triples would report 3,241 possible last packets! The first 16 do work
with triples (137 endings). This excludes only the stated restricted menu,
not other White choices, other pair patterns, or joint rather than individual
packet obligations.

**Reassignment is real.** Even with the western fifth site, the possible
second centers (-1,-7),(-2,7),(-4,-7),(3,-7),(8,7),(1,7) leave just one
first packet compatible with every one separately. For this sole survivor,
placing the next two centers at (1,-7) and (9,-14) in order reduces its
possible second packets from 54 to zero. Thus no irrevocable first packet
works in this menu, even though the White stones themselves need never change.

## Exact transfer

Run `python3 -B check.py` (standard library). Packets are indexed by bits.
The checker generates all 16,713 restricted or 20,835 extended packets.
Each ray pair hits some center sevens not already covered by White. On other
sevens count an endpoint if exactly one end lies there. This count is exact:
a seven containing a whole radial pair and an endpoint of a *different* ray
must also contain the center. Hence no such guard can invalidate a count away
from the center.

Sort centers downwards. Two neighboring packets must have disjoint supports
(including stones) and never both expose the same unguarded seven with loads
1+2 or higher. The code groups forbidden rectangles of packet indices by
differences of physical positions or of physical seven starts in the **same**
direction. Splitting the first domain by its full forbidden mask gives the
relation R. Other than displacements tested by the code, the pair relation is
complete. Horizontal shifts beyond 16 cannot even share a window.

No seven meets four packets. Nonconsecutive centers can touch the same seven
only at height difference 14. Both gaps are seven and each outer packet can
contribute at most one endpoint, necessarily at a tip of the seven. In
particular it cannot guard that seven; an adjacent-pair failure cannot be
rescued by a third. It remains to test the 1+1+1 case.

For centers (0,0), (a,-7), (a+b,-14), the upper packet's downward extremes
are (u,-4), u in {-4,0,4}; the lower packet's upward extremes relative to it
are (r,4), r in {-4,0}. For each lower exposure pattern V, split the middle
packets into classes by the subset X of u forbidden on the upper packet:
there is an r in V and s in {-1,0,1} with u+6s=a+b+r and the middle packet
has positive unguarded load on the seven from (u-a,3) to (u-a+6s,-3)
in its local coordinates. This is the entire three-packet test.

A state (a,Q) records the last horizontal shift if the last gap was seven.
Q[X] is the set of possible last packets **with some prefix realization**
in which the penultimate packet avoids downward tips X. Store the empty
query plus exactly the masks ever used by the test above. No remembered gap
(null context) means only the empty query matters. Initially all packets are
available. To append a packet with upper pattern V:

1. For each class X intersect that class of current packets with Q[X],
   then union. Without a triple just use Q[empty].
2. For each new query Y, keep current packets avoiding Y, take the image under
   the adjacent relation R and intersect with next packets of pattern V.
   Union over V. This yields the new Q'[Y].

Both implications are exact by induction: only the new adjacent relation
and the one possible triple were missing. Actual assignments can be recovered
by backtracking through the nonempty sets with the corresponding query at
each step. Different queries may have different witnesses.

## Propagation over *all* finite words

`generators.txt` is 433 short words encoding states by replay, not a trusted
exhaustiveness claim. The checker directly verifies that the initial state
and **every** successor under all 113 retained displacements of every listed
state contain a listed state. Containment means componentwise inclusion in
the same context. A null-context state may also be used when its sole set
is a subset of **every** query set: whatever tip restriction the next step
requires, the prefix can realize it. These comparisons are preserved by
extension since images and intersections are monotone. Unlisted displacements
are complete, with no possible triple, so restore the initial state from any
nonempty prefix. The smallest unrestricted set among the generators has
1,652 packets. Hence every finite word has at least that many possible
terminal packets. Re-sort and reconstruct after each actual arrival;
there is no prescribed order on the Black moves.
