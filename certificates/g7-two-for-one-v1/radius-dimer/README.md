# Five promises per paired cross already obstruct full defense

Pure Maker–Breaker, infinite integer plane, Black first, one stone per turn.
A window means seven consecutive points along an axis or either diagonal.
White may respond anywhere, with arbitrary coordination and memory.

Fix **any** White policy from empty, and a Black horizon. Call a physical
center active if on all plays through that horizon it prevents Black from
filling the horizontal and vertical centered triples and at least one
fixed pair of adjacent cardinal neighbors (one of the four corners of the
cross). The active sites are assessed after fixing the policy; they need
not come from any advance choice of grid, disjoint blocks or local replies.

1. At horizon four the active crosses are disjoint except for two that
   share a whole corner pair. As a result their density is at most 1/4.
   This bound on these promises alone is sharp, even indefinitely.
2. At horizon 27, if the policy protects both these local promises
   and **all true sevens** through Black move 27,
   the upper density of active centers is at most **53/213 < 1/4**.
   More locally, in every square of side 10 centered on the midpoint of
   a shared pair, some point is outside all paired crosses.

This is a necessary condition on a full defense, not a proof Black can
force seven without the local promises. The complementary statement
allows different Black plays to witness different absent promises.

## Why the pieces are forced

Choose a protected corner at each active center. Distinct protected corner
pairs are disjoint: taking a shared point would demand two immediate White
replies. Each protected axis triple contains just one vertex of the chosen
pair. It cannot meet another pair: the pair endpoints are diagonal, so
Black could take the two indicated points on the axis, forcing replies off
that axis, then take the remaining point. If a response deviates at any
stage, Black can instead finish the neglected pair immediately.

Thus the other three points of each cross are unpaired. They form two
residual edges, each joining the center to an unpaired arm. Selecting its
opposite, paired arm with Black forces the White mate and activates the
residual edge. Suppose crosses with different chosen pairs share an
unpaired point. If we can take one incident residual edge from each
with distinct other ends, activate both in two moves, take the intersection
and finish one of the two edges on move four. The activations cannot touch
any residual vertex. Such a choice always exists: at a center there are two
choices, and if the shared vertex is an arm of both crosses their other
ends are distinct centers.

The same diagonal pair can belong to only two centers. If both use it,
their crosses intersect in just that pair. We call this eight-point piece a
*dimer*. A single cross not in a dimer is a monomer. Up to a rigid motion,
the dimer is the familiar eight-point shared ring, but we need **only**
its center pair and the four axis triples. Both diagonal triples may be
discarded. No player has to stay in a dimer.

For sharpness of the first bound, take the dimer with shared pair
`(0,0),(1,1)` and centers `(1,0),(0,1)`. Its eight sites have distinct
`x-2y` residues mod 8. Translate over the kernel of that residue. In any
fresh dimer, answer Black's first move by one shared point not taken,
preferring (0,0). The two live triples then consist of the other shared
point together with disjoint pairs of outer sites. Keep those two pairs
if Black has taken the other shared point. Otherwise, if Black took a
paired site, replace it in its pair by that other shared point. Guard
each remaining target by answering at the mate. Surplus replies are
harmless (or keep a shadow game with extra White stones ignored; an
already paid mate frees the move). This proves only the five promises.

## Physical obstruction

The only orientations of the marked dimer, up to translation, are the
displayed dimer and its quarter turn. Normalize an anchor to the displayed
one. If every point of `[-4,5]^2` is in a dimer, the complete dimers
meeting the box must form one of 5,505 local fillings. We require no
overlap even outside this box, but need no global extension. The checker
branches on the least-supported uncovered point; each choice removes all
intersecting placements.

Inside a dimer we enumerate charges, starting empty. Whenever a live
promise has exactly two empty points, Black can take one and force White
onto the other. This gives 19 distinct local states, including the empty
one. If White ever refuses, one further Black move ends a promised
target. Thus any chosen local charges can be concatenated across disjoint
pieces. Points outside the enumerated pieces are treated as untouched;
each White turn of the preparation is fully forced.

The 11 tests in the checker are literal physical windows. Write P=(1,1),
M=(1,-1); `seven(p,d,k)` has point p at zero-based index k.

* For each of nine `PAIRS` tests take a P and an M window through the
  same point p. Leave p vacant and keep both windows free of White. Each
  of the two arms (the remaining six cells) may have **at most one** hole
  after charging. A small sum over disjoint pieces records the cheapest
  preparation for each pair of hole counts. Play p; this either wins or
  creates two distinct last points. These tests refute 5,424 fillings in
  at most 19 Black moves.
* On the last 81 fillings, two `TRIPLES` tests suffice. Leave holes p,r,h
  on one seven and holes p,q and r,a on two parallel crossing sevens.
  Each of the five points is different. Charge all remaining target
  points black without consuming those five. Play p, forcing q; then r,
  forcing a; then h completes the first true seven. This is a transfer
  between **actual** seven-windows, not a charge purchased by either
  discarded diagonal triple. It takes at most 27 Black moves.

These are upper bounds for the supplied witnesses, not optimal move
counts. They are compatible with any off-script replies: a missed payment
can always be collected by the next Black turn within the stated horizon.

## Counting without a lattice assumption

Mark every monomer center and every point outside both types of pieces.
Then each dimer and each monomer has area four per active center plus
one extra cell per monomer. In large boxes, if h is active-center density
and m marker density, `4h + m = 1 + O(1/side)`.

Every physical point p is within a translated 213-point neighborhood of a
marker. Indeed, if p is in a dimer, normalize that dimer as above. There
is a nondimer cell in the anchor box. This cell is a marker or is at
Manhattan distance one from a marker. For either orientation the possible
offsets are contained in

    (([-4,5]^2 - SHAPE) union quarter_turn([-4,5]^2 - SHAPE))
       + {0, 1, -1, i, -i},

where subtraction and addition are setwise. This set also covers the
case of p outside dimers. Its column lengths from left to right are
11,13, eleven copies of 15,13,11. Hence each marker can account for
at most 213 points. Summing over large boxes with bounded boundary
correction gives `4h <= 1-1/213`, proving the second bound.

Run `python3 -B check.py` (standard library).

