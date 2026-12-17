# Force a long reply by round nine, repeatedly

Empty integer plane, Black first, White purely blocking. Black claims one
unoccupied point per turn and seeks seven consecutive stones on any
horizontal, vertical, or unit diagonal line. White may play **anywhere**
or pass. Count a payment when White places a stone at Chebyshev distance
at least two from the Black move it answers. A pass is not a payment.

There is one Black policy such that, on **every** infinite surviving play,

* the liminf of payments divided by the number of rounds is at least
  **1/9**, and
* in every translated L by L square the eventual number of distinct
  payment destinations is at least **L²/211 − O(L)**, uniformly in
  the translation.

These two statements hold on the same history. The spatial claim concerns
the whole infinite play, not every square by a common finite time.
This is not a win against unrestricted White and it does not treat a
White seven as a win. The time bound is not a bound on the longest gap
between consecutive payments.

## Turning four holes into a fork

Use the even-even anchor policy of `radius-one-eleven`. The board is
never folded. The recipe has at most seven Black anchors; while White
answers nearby, every anchor stays available. At a leaf there is an
unblocked real seven with at most four holes, pairwise at distance at
least two. A near reply to filling one hole cannot occupy any other
hole.

With at most three holes, after filling all but the last, White must
already have paid or Black wins. This costs at most 7+2 rounds.
The issue is a seven with **four** holes, necessarily

    . B . B . B .

The points just beyond its ends are both even-even. Neither could have
been occupied by an earlier near White answer to an anchor. We need
only one such extension. Take the two inner holes first. Near replies
cannot touch the outer holes or that extension. Now the board includes

    . B B B B B . ?

where ? is not White (reflect if needed). Black takes the hole next
to ?. This either wins already or leaves **two** different one-move
wins, so even an arbitrary White response is too late. Thus some
payment had to occur by round nine on a surviving play. In particular
this argument does not assume any upper bound on the response radius.

## Packing without a square moat

A copy uses a 191-site footprint T shown in `check.py`. Center copies on

    Λ = {(x,y): x − 28y = 0 mod 211}.

All sites of T have distinct residues, so the translated footprints are
pairwise disjoint. Mark a site of T as interior if none of its eight
neighbors is in a different footprint. A neighbor **outside all
footprints** is fine. The checker computes the 153 interior sites by
comparing each neighbor with its unique representative if one exists.

All setup moves are interior. Every possible finish above has a witness
seven wholly inside T. In the four-hole case one extension is also in T
and both inner holes are interior. In the shorter cases at most one hole
is noninterior: leave it for last. Thus, on any surviving play, no Black
move in this copy can induce a near White placement in another copy.
The noninterior finishing moves are needed only in branches where Black
can force a win. We use **interior in this packing sense**, not in the
sense of deleting an ordinary boundary layer.

Enumerate all centers once, for example by increasing distance from the
origin. Skip every copy already entered by a payment. Any other unvisited
copy is empty. Play the local policy and stop the copy at the first payment
into it. Until then regard an outside response as a pass, including a
distant response into some other copy. It does not affect the current
game. On a surviving history each started copy takes at most nine rounds
and receives a payment of its own. This proves the time bound, up to one
unfinished copy. Every copy is eventually visited or already paid; at
any finite time only finitely many have been paid. Count the translates
wholly inside any square: each sufficiently long horizontal row has
one center per 211 cells up to rounding, and trimming the fixed footprint
margin costs only O(L). This proves the uniform spatial bound.

## Independent replay

Run `python3 -B check.py` (standard library). The only input is the
[468-row anchor recipe from PR 39](https://github.com/winddd666/connectplay/blob/5b9b382ad7e6ea779907da847727a9a2c6aabae7/certificates/g7-planning-gates-v1/radius-one-eleven/moves.txt).
The checker reads it from the original sibling certificate tree or
an adjacent `moves.txt`, and pins its SHA-256. For a separate checkout,
run `python3 -B check.py /path/to/moves.txt`. No earlier verifier or
conclusion is trusted. We need only 377 of its rows because we do
not use the original first-pass branch.

Rows are numbered from one; start on the last. Each gives Black x,y
and the next row after White pass, E, N, NE, NW, W, S, SW, SE. Zero means
an illegal response, a skipped first-turn symmetry or a finish that must
be proved locally. All 91,917 legal normalized setup leaves are checked.

Quarter-turn the first near White response to E or NE, using the same
rotation throughout that play. For a first pass grant a virtual White E;
if a later White placement occupies that already simulated site, treat
it as a pass. Recorded near White moves may also simply be ignored
outside T. The simulator never understates actual White occupancy in T.
The footprint stays fixed in physical coordinates: setup, inner holes,
terminal seven and extension checks are made for **all four rotations**
rather than rotating the footprint to fit.
