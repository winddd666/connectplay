# Two rounds from empty: one turn north, otherwise east

Pure blocking, with physical seven-windows. After **each** of the first
two rounds, against every Black choice, White can have a matching of
empty sites satisfying both:

* Every activated window (Black, no White) contains a pair.
* Every cold (all-empty) window with no internal pair has **at least five**
  free sites. Here a free site is not an endpoint of a pair, even when
  its mate is outside that window.

The matching may be **rebuilt** after seeing Black's second move. No
activated true window is dropped. Each endpoint is within Chebyshev
distance five of at least one Black stone; each actual White response
is adjacent to the latest Black stone. This is an opening invariant,
not an induction for arbitrarily many rounds.

## The online moves

Translate the first Black stone to O=(0,0). White goes east to (1,0).
After Black plays q, go east of q too, **except** when q is on the
same row as O at distance at most three. Then turn north of q. This
avoids allocating both replies to the same row for those nearby
attacks. The exceptions are exactly x=−3,−2,−1,2,3 on y=0.
No optimality or necessity of these particular moves is claimed.

Use the following star at O, expressed in signed distances along each
axis, discarding the pair hit by White:

    horizontal, vertical     (−3,−1), (1,3)
    rising diagonal          (−2,−1), (1,2)
    falling diagonal         (−3,−2), (2,3)

A star may also swap the two diagonal patterns. It protects every
window through its center. Along each axis an unpaired window meets
at most two endpoints. A transverse triple off the axes is impossible:
an off-center row or column meeting endpoints of both diagonals would
need the even offset 2, whereas the horizontal and vertical endpoints
have odd offsets. An off-axis diagonal meeting its opposite diagonal
has even intercept and misses the axial endpoints.

## Joint rematching

For distance ≥13 between the two Black stones the two radius-three
stars cannot meet a common seven-window. Use both, dropping pairs
blocked by White. For closer attacks, the verifier examines **all
623 legal q**, not only convenient orientations. On 344 it uses a
union of two stars (possibly exchanging diagonal patterns and dropping
pairs intersecting occupied cells), accepting only after checking the
full joint position. On the other 279 it installs new pairs using
80 short table rows. The table is a witness, not a solver dependency.

For example q=(0,1) has White replies (1,0),(1,1). Rather than forcing
either star's original obligations, the row combines both centers'
axes and checks all surviving windows together. To read `patches.txt`,
the first two fields give q. The last field has eight slash-separated
groups: horizontal, vertical, rising and falling lines at O, then the
same four at q. Each character denotes a pair of signed offsets: sort
the pairs −6 ≤ a < b ≤ 6 with neither offset zero and
max(0,a,b)−min(0,a,b) ≤ 6 lexicographically, then index from zero
using `0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHI`. Empty groups
are intentional. In the two-east case one may exchange the two Black
centers by translation and reflect y; the north cases retain their
signs. The checker undoes these transformations and verifies the
literal points.

Run `python3 -B verify.py`. For each branch the verifier checks legality,
distinct endpoints and the radius, enumerates every window through
Black, then counts endpoints in every unpaired window missing White.
Other windows cannot violate the criterion. The table was found by
finite constraint search, but validation uses only the standard library.

## Restriction and interleaving

The plane strategy restricts to the open W10/W12 strips and the 20×20
square. Simulate the plane moves. If a prescribed White cell is outside
or already White on the board, take any legal adjacent substitute.
Such a cell exists on these boards in the first two rounds. Actual
White includes all simulated in-board White sites, so actual Black
play remains legal in the simulation. Drop pairs extending out of the
board or hit by actual White. No live in-board window loses an internal
pair, and no unpaired cold window loses free sites.

More generally start groups of one or two Black stones in any time
order, with every cross-group Black distance ≥17. Use the same rule
independently at each group, even when its second Black move comes
much later. Every endpoint and payment is within five of its group's
Black sites. Thus sites from different groups are at distance ≥7,
too far to lie in a common seven-window. Rebuilding one group preserves
the global reserve. This supplies an online continuation while arrivals
admit such grouping, not a promise that Black will always allow it.
At any completed certified prefix White can instead use the separate
five-free, nine-move guarantee, starting from that prefix only.
