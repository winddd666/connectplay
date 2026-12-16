# A buffer budget with no stations or fixed local responses

Pure blocking; one Black stone then one White stone. Take any position
with Black to play, and a finite set of **live** real sevens guaranteed
by a single continuation strategy. Live means no White site yet. All
counts below concern distinct physical windows, not distinct residual
sets. Let B be the number of vacant sites in the region under study,
which must contain the selected windows. Let D_d count these sevens
in direction d. No assumptions on the rest of the board or on the
locations of future White replies are needed.

A selected seven with exactly two vacancies demands a **pair**: Black
cannot occupy both. Distinct such pairs form a matching P since two
sharing a site give Black an immediate fork. Let A_d count their
**endpoints** in direction d, A their total. Then

    3 D_d ≤ 7 B + 4 A_d − 2 A.

For r directions combined, 3 D ≤ 7r B − 2(r−2) A, taking P from
these directions. In particular any two directions give **3 D ≤ 14 B**.

## Application to low-load cores with free global support

From empty, suppose the strategy protects some pairs on opposite
checkerboard colors. They need not be adjacent or periodic, and their
existence may be deduced from the guarantees rather than from any rule
White explicitly follows. Call all other points buffers.

Fix a square Q and one checkerboard color. On that color Black can
precharge every paired site in Q, forcing its mate of the other color
(possibly outside Q). Otherwise a pair can be completed next. The
same-color diagonals are untouched by White. Apply the two-direction
bound to them, with just the same-color buffers in Q as B. The other
color uses a separate history. Adding gives

    3 × (guaranteed diagonal sevens wholly in Q)
       ≤ 14 × (unpaired buffer sites in Q).

Full defense therefore needs lower buffer density at least **3/7**.
As a special case, suppose almost all horizontal and vertical sevens
contain an adjacent guaranteed domino of that orientation. A domino
appears in only six starts. Thus in an N by N square we need at least
N²/3 − o(N²) such pairs, necessarily disjoint, leaving at most
N²/3 + o(N²) buffers. Counting at most 2N² axial starts and at most
14N²/9 + o(N²) diagonal ones gives **at most 8/9** full-plane coverage.
Any boundary starts crossing the square cost only O(N). Neither bound
assumes independent tiles or a fixed allocation of the diagonal work.
There is no general upper bound here against strategies with no pairs.

## Why a second layer works

Fix a physical line in direction d. Ignore Black stones and holes not
in the region. Label its vacancies:

* A,a for an aligned P in increasing order; X for an endpoint of a P
  of another direction. The two ends of an aligned P are consecutive
  among vacancies since they are the only vacancies of a real seven.
* All other vacancies are free. Among selected windows not containing
  an entire P there must be at least two free sites: Black can precharge
  every matched endpoint in the window with its mate forced outside.

Those windows with exactly two free sites give a **second matching on
this line**. If two distinct residual pairs share a free site z, all
needed precharges for both windows are compatible. A conflict would
require the opposite ends of a P in the two windows, neither containing
both ends. This P must lie on the line, with z strictly between its two
ends, impossible by consecutiveness. Thus Black could charge everything
needed and fork at z. No assumption that pairs on different lines can
all be activated at once is used.

Label the second matching R,r in increasing order and other free sites
f. These ends are consecutive among free sites, again at distance ≤6.
All other positions on the line get dots. A selected window must contain

1. a whole A,a pair; or
2. at least three free sites; or
3. exactly two free sites R,r and at least three vacancies (otherwise
   the two free sites themselves would have been a P).

The finite word inequality is

    3 × number of eligible sevens ≤ 9 × number of A,a
                                  + 5 × number of X
                                  + 7 × number of R,r,f.

Sum it over parallel lines. This proves the displayed directional bound.

## Independent finite check

`python3 -B check.py` needs only the standard library. Scan each line
from a suffix of six dots and append six dots after it. Pair markers
must close within six steps and be consecutive in their respective
filtered strings. The checker constructs a potential on all reachable
six-symbol suffixes and verifies every transition

    potential(old) + 3 × eligibility − price(new symbol) ≤ potential(new).

Summing telescopes, since the initial and terminal suffixes are equal.
Allowing extra eligible starts on the padded ends can only strengthen
the check. No word-length cutoff, solver, or floating point is used.

## Alternative hand proof of the word inequality

Each window receives one unit for each free site it contains. This
costs at most seven per free site. Each aligned P of separation h≤6
gives three more units to every window containing both ends, costing
3(7−h). Each eligible window needs three. The only deficits have two
free sites R,r, no complete P and at least one matched endpoint.
Assign each such unit to one aligned endpoint if present, otherwise
to one X.

For a given aligned P there are h starts on each side containing just
that endpoint. Apart from the nearest one on each side, this costs
at most 2(h−1), within the remaining 3(h−1) of the pair's budget of
18. Pay a nearest deficit by borrowing one unit from its neighbor
shifted one step to include the complete P. This neighboring window
keeps at least one free site. The two neighbors are distinct for h<6;
for h=6 neither loan is needed, since a seven spanning the pair has
no free site.

An X can be assigned at most five units unless it needs exactly six
with one interior gap among its seven starts. Indeed, one fixed R,r
and X lie in at most five starts. To change pairs between assigned
starts requires skipping a start: two different pairs are disjoint,
and sliding by one step cannot replace two free sites. Thus six
assignments give two runs with exactly one gap. The gap contains one
free site from each adjacent pair and no aligned endpoint at all: the
neighboring assigned windows have none and cover the gap. Thus it is
ineligible. Borrow one of its two unused units. Distinct X cannot use
the same gap: they would be interior to it, distance ≤4, and their
two sets of six assigned starts could not be disjoint.

Gap loans therefore never compete with loans to aligned endpoints.
With j≥2 complete P's a window can lend 3(j−1)≥j units, enough for
one per complete P. With j=1 a loan requires at least one free site,
whose unit is available. This proves the same bound directly.
