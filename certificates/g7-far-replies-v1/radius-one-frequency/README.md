# A positive density of distant replies on one history

In the **empty-plane pure blocking** game, give White unrestricted replies,
including passes. A **far** reply is a White stone at Chebyshev distance
at least two from the immediately preceding Black stone. There is one
Black strategy with this alternative:

* Black completes a real seven, **or**
* on that same infinite play, the fraction of far replies among the first
  t turns has liminf at least **1/3602**, and their physical destinations
  have lower square density at least **1/14400**, uniformly over translations
  (lower Banach density).

The second conclusion is not an assertion that a full defense exists.
In particular it does not rule out radius two or three. The only prior
lemma used is the 12 × 12 block obstruction in **radius-one-short**, §§1–4.
Run `python3 -B check.py` for local distances, costs and coefficients.
The asymptotic argument below is a proof, not a statistical estimate.

## 1. Keep playing after a violation

Use the anchors (2i,2j), physical midpoints and disjoint L × L blocks of
anchors of that lemma, L=12. A four-anchor segment includes the three
intervening gaps, hence is a physical seven. A White anchor or midpoint
is a hit. The lemma says that in a fresh block with only adjacent replies
or passes, an adaptive anchor order either prevents exact one-hit coverage
of all internal segments, or sets up a diagonal finish. A full radius-one
ball is not needed: White may always pass.

Process nested centered squares of blocks, with m = 1,3,5,... blocks
per side, retaining the board forever. Within each new block play the
lemma's order. If there has been any far arrival into its physical hull
before or during this work, one may skip the lemma and just fill the
remaining empty anchors, **finishing any tactical episode already begun**.
Replies outside the block look like passes. As soon as its anchors are
occupied, clean up the block's internal missed segments as below. After
all new blocks are done, clean up any missed segments across seams inside
the current square. All previous hits persist.

Here are the two tactical episodes. Only count an episode as successfully
defended if the indicated last saving reply occurs; otherwise finish the
seven. Other incidental Black wins also end play.

* **D (diagonal deadline).** Start only with a real clean test: two
  diagonals through the chosen D, each with the three early Black anchors,
  two empty preceding gaps and one empty late anchor. Take D. Even an
  unrestricted White can affect at most one arm: the remaining triples
  of empty points are disjoint. Take the untouched arm's late anchor.
  The preceding gaps are at distances 3 and 5. If neither is paid now,
  take one, forcing the other at distance 2. Thus the terminal White is
  a far midpoint on that diagonal. At most two non-anchor Black moves
  were spent: D and possibly one gap. The first White (on D) might have
  preempted one anchor by a **near** reply. The Black move on the late
  anchor is counted as normal anchor work.
* **C (cleanup).** For any missed segment after its anchors are occupied,
  they are all Black. Some gaps may already be Black from earlier play.
  With three empty, take the middle one. White must pay a gap at distance
  2, or after Black takes one of the survivors, pay the last at distance
  4. With just two empty, take one, forcing the other at distance 2 or 4.
  With fewer, win outright. A defended cleanup costs at most two extra
  Black moves and ends in one far midpoint. No near response can preempt
  an anchor during cleanup: the relevant hull is already full of anchors,
  and an anchor of any block beyond that hull is at least two away.

In particular a radius-2 defense must end **both** kinds with an aligned
distance-2 payment. At radius 3, D also permits a distance-3 payment;
C still requires distance 2. These statements apply **if the episodes
occur**, not to every way of avoiding them.

## 2. A ledger on the completed square

At the end of a stage put n=Lm. Count F far arrivals **inside** its
physical hull, splitting them into disjoint categories P (far anchor
preemptions), D and C (the terminal replies above), M (all others).
Write A for all White anchors, Q=D+C. Then

    F = P+D+C+M,   A ≤ P+D,   t ≤ n²−A+2Q,

where t counts Black moves. A Black anchor cannot induce a near anchor
preemption. Only the first D move in each episode can do that: the only
other non-anchor move in D, if made, forces a far midpoint.

Every block with no far arrival into its hull has at least one multiply
hit internal segment. Indeed, before its own internal cleanup it saw only
the close-reply lemma, with passes allowed. No neighboring block can pay
into it by a close reply: disjoint block hulls are separated by distance
at least two, and earlier stages' seam moves stay in those stages' hulls.
A successful D or internal cleanup would require a far arrival there.
Thus the block cannot be perfect or missed. Subsequent seam moves cannot
erase a multiple hit. Consequently at least m²−F different segments have
multiple hits.

Count axial segments with weight **two** and diagonals with weight **one**.
The total is 6n²−24n+18. H or V midpoints each contribute at most 6,
D midpoints at most 6, White anchors at most 24. Every segment is now hit;
each multiple hit costs at least one extra unit. Thus

    m²−F ≤ 6t+18A−(6n²−24n+18) ≤ 24n−18+12(A+Q),
    m² ≤ 24n−18+13P+25D+13C+M ≤ 24n−18+25F.

For instance m=301 forces at least 158 far arrivals, or Black wins by
move 13,046,864. More generally for any positive
q=ceil((m²−24n+18)/25), force q far replies or win by n²+2q+4 moves:
until q is reached, at most two extra Black moves per completed episode
and at most four moves of an unfinished finish suffice.

For any prefix t on a surviving play with last completed side n, let f(t)
count all far replies so far. Then f(t) ≥ (m²−24n+18)/25 and
t ≤ (n+2L)²+2f(t)+2 (one unfinished episode). Each stage is finite as
every successful cleanup hits another segment. Taking the liminf gives
1/(25L²+2) = **1/3602**. No reset or independent histories are used.

## 3. Uniformity over every translated square

Take any m × m patch of complete blocks, n=Lm, with physical hull of
side s=2n−1 cells. Evaluate after a stage containing the patch. Now F
counts far arrivals in this hull, D,C count only episodes wholly in it
(including the chosen segment, not incidental off-patch White moves).
Every D belongs to one block. Classify other far arrivals as P or M as
before, putting terminal gap replies of boundary-crossing cleanups in M.
Every untouched block still has a multiple hit and A ≤ P+D.

There are at most n²−A+2Q+48n Black points inside: any in-patch gap
moves of crossing cleanups lie in its inner strip of width 6, with at
most s²−(s−12)² ≤ 48n points. The number of near inbound White payments
from outside is at most the number of Black points in the one-point
outer ring, (s+2)²−s² = 8n. At least Q of the local Black points elicited
far replies rather than near ones. Hence the total number of White points
inside is at most

    n²−A+2Q+48n−Q+8n+F = n²−A+Q+F+56n.

Repeating the weighted count gives

    m² ≤ 360n−18+19P+25D+13C+7M ≤ 360n−18+25F.

The constants are uniform in the patch location. Every translated
axis-aligned square of side S contains such a hull with
m=S/(2L)+O(1), and arrivals persist. Divide by S² and take the lower
limit: 1/(100L²) = **1/14400**. This is a density of actual far White
stones, not a count of windows that could fail on different plays.
