# Empty-plane attack against replies at distance at most one

**Theorem.** In the pure blocking game on the empty integer plane, Black can
complete a real seven by Black move **225,000,004** against any White whose
reply lies at Chebyshev distance at most one from the latest Black move.
White may even pass at any time. A full neighborhood never licenses a distant
reply. There is no locality restriction on White's *information*, and no
prescribed short target, tiling, opening or strategy for White. This is not a
result for radius two or larger, or for a strong game where White may win by
making a line. No optimality of the horizon is claimed.

Run `python3 -B check.py` (standard library, assertions on). It verifies the
finite choices in an adaptive proof, not a sampled play or a giant game tree.

## 1. Force nearly exact midpoint payments

Black intends to play the anchors `(2i,2j)` for `0 <= i,j < n = 15000`,
in an order chosen below, unless switching to an immediate winning finish.
White cannot preempt a different anchor. Write H(i,j), V(i,j), D(i,j) for
the physical points `(2i+1,2j)`, `(2i,2j+1)`, `(2i+1,2j+1)`. Only the two
incident anchors can pay an H or V (i.e. elicit a White stone there), and
only the four corners of the corresponding coarse unit square can pay a D.

Four consecutive anchors on any axis or diagonal give a genuine seven
with three intervening midpoints. If at the end of anchor play some such
seven has no White midpoint, Black fills its three gaps in any order, as
the gaps have pairwise distance at least two. So suppose all are hit.
Count axial segments with weight one, diagonal segments with weight one
half. There are `2n(n-3)+(n-3)^2 = 3n²-12n+9` units to hit. Each White
point pays at most three units: H or V on one line, D on two diagonals.
There are at most n² White points. Thus at most `24n-18 = 359982`
segments can have two or more White midpoints.

Split the anchor square into **360000 disjoint 25 by 25 blocks**. At least
one must be *perfect*: exactly one White midpoint on every four-anchor
segment internal to that block. We will choose the anchor order adaptively
in each block to preclude perfection there or win immediately.

## 2. Predict any perfect continuation

Use local coarse coordinates 0 through 24. In every row j, H(i,j) must be
White exactly at one residue of i modulo three: subtract consecutive
three-term equations. Similarly each column i has its own V residue.

On the 24 by 24 D array, every triple in either diagonal direction has sum
one. Subtracting shifted equations gives periods (3,3) and (3,-3) whenever
both endpoints are in the array. Hence (6,0) and (0,6) also work: choose
the intermediate point displaced three to a side where there is room. We
can regard D as a 6 by 6 repeating array; all required wraparound triples
occur in the interior of the original array.

For each parity e of i+j, write `i=u+v+e, j=u-v`. The two diagonal periods
make D a 3 by 3 array in u,v, with exactly one 1 per row and per column.
Every permutation of three residues is affine with slope +1 or -1, so this
means exactly one residue of **i or j** modulo three. There are 6 choices
per parity. Use a code d=(even,odd), where values 0,1,2 mean i has that
residue and 3,4,5 mean j has residue 0,1,2.

**Online readout:** In a fresh block play all anchors with i <= 6 or j <= 6
first. This fixes H(0..2,j) in every row, V(i,0..2) in every column, and
D(0..5,0..5): every possible paying anchor for these samples has moved.
If inconsistent with a perfect continuation, finish the block in any
order. Otherwise all predictions are known now, before any anchor in
[7,24]² has moved. By translation with both offsets in 11..16 and optional
interchange of axes, normalize d to (0,0), (0,1), or (0,3); the verifier
checks all 36 cases. In these coordinates every point in [-4,8]² lies in
the untouched square. The six H row residues and six V column residues
numbered 0..5 here may be arbitrary, even after normalization.

## 3. An online deadline for diagonal payments

For a predicted White D, choose two adjacent corners a,b of its coarse
square. Play a,b and the two further anchors from each directly away from
D along its diagonal **before** the other two corners. Test after these
six early anchors, before either late corner. Each of the two diagonals has
three Black anchors, the gap D, two preceding gaps, and one missing anchor.
In a perfect continuation both preceding gaps on each diagonal must be
empty now: D alone is predicted White in that triple, and Black has played
only anchors.

If D and the four preceding gaps are actually empty, Black takes D
immediately. The two missing anchors are distinct and all preceding
gaps are at least two from D. White cannot take both missing anchors.
Black takes a surviving one and fills the two previous gaps on that line:
both are at least three from that anchor and two apart. This wins in four
Black moves from the test, using only a real seven. If any preceding gap
was already White, perfection has failed. Thus in a perfect nonwinning
continuation D must already have been paid, and the payer must be a or b.
The test checks actual occupancy; no oracle for White's future is used.

## 4. Force a local deficit in each block

After readout Black chooses **one** witness T of 2..6 anchors. Count:

* predicted White H and V with both endpoints in T (using only the six
  rows and six columns above);
* predicted White D with all four corners in T;
* further distinct predicted White D with a selected deadline whose two
  early corners lie in T. Supporting anchors need not belong to T.

For the third item impose arcs from all six early anchors to both late
anchors of each selected test. Use only joint choices with acyclic graph:
play a topological order, checking each test as soon as its prerequisites
are met, then complete all remaining anchors. Every counted payment needs
a distinct White reply to an anchor in T. Hence a count above |T| rules
out perfection or gives the immediate win. No summing across incompatible
orders or plays is involved.

The verifier derives the largest usable number of diagonal payments for
each listed T by direct enumeration and topological sorting. It then checks
that every one of the 3^12 row/column words overloads some T, stopping a
prefix once already overloaded. The first two D types need three witnesses
each (five consecutive vertical anchors, or just two); the mixed type uses
30, listed in `MIX`. All supporting and late anchors are inside [-4,8]².

Process the blocks one by one. Unless a deadline gives the four-move finish,
none of the blocks can be perfect. The counting argument now forces a
missed segment and the three-move finish. In either case n²+4 suffices.
