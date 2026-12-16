# Five outside moves: six free cells survive twelve Black moves

Pure blocking on the plane or a finite subset. At a Black turn suppose a
matching of empty sites protects every activated k-window (contains Black
but no White), by including a pair in it. Every empty k-window without a
pair must have at least **six free sites**, i.e. sites outside all matching
endpoints, including those with mates outside the window. For k ≥ 6 White
can prevent a k through the next **k+5 Black moves**. This includes twelve
moves for seven-in-a-row. It is a finite horizon, not a renewal theorem.

The geometry used here is four parallel classes of ordered lines, two
distinct lines sharing at most one point. There is no radius bound.
Compared to the four-outsider proof in `six-free-eleven`, this proof
prepays selected lines before the first service clash and disambiguates
that clash using only points already played.

## Line discipline

Respond at the mate when Black hits an intact pair. Play as below at
each Black move on an initially free site, called a **tick**. All other
discretionary moves are arbitrary. A win would have to fill an initially
empty unpaired window. On its line it would include six consecutive
initially free sites, and at most five ticks could be outside that line.

On each line order only the initially free sites. Use designated White
walls on that line; ignore other White moves (if an intended site is
already White, count it as paid and play anywhere legal). Ignore segments
shorter than six between walls. Before any missed service keep every
remaining segment at ≤2 Black or three Black with **one at an end**.

* A payment on a new triple or quadruple splits it at an internal gap,
  placing the wall next to the larger side when the split is 1+3.
  If consecutive, close one end of a triple, or fully enclose a
  quadruple: it already touches one end by the invariant. No action
  is needed if the property already holds.
* A **prepayment** at one or two ticks on a line puts one Black at
  an end, or separates the two by a wall, so even a third tick will
  preserve the property without service. This remains true if other
  White walls are added. A vacuous payment counts.
* After the first miss every relevant segment has ≤3 Black, or four
  Black with one at an end. Immediately pair consecutive vacancies in
  each segment from that Black end if there are four Black, otherwise
  from either end (either parity on a doubly infinite order). Any six
  with ≥3 vacancies contains a pair. A six containing all four Black
  must be the first six from the chosen end and has the first two
  vacancies as a pair. On future services respond to hits on these
  pairs at their mates. These matchings are line-specific; only the
  selected line gets paid. A **second miss** is necessary for a loss
  on that line, after which its defense may be abandoned.

## Scheduling

Count ticks on each whole line, even in short segments. A line requests
service on its third tick unless prepaid, and on every tick after the
third regardless. At each tick serve one requesting line through it;
all other requests miss. Use status before charging any misses:

1. Lines with a past miss have priority, more ticks first among them.
2. Among those without a miss, prefer a line that intersects a previously
   missed line at an initially free point not yet taken by Black. The
   present tick is already Black. Ignore White occupancy in this test.
3. Use the tie rules below when applicable. All remaining ties may be
   broken arbitrarily.

When there is no request, prepay as follows. Fix one direction H.

* At global tick 1 prepay its H line.
* At a spare tick that is the second tick on an unpaid H line,
  prepay that line first.
* Otherwise, at global ticks 2, 3, 4, respectively, prepay line 12,
  line 13, then an unpaid line among 12,13,23, if one exists. Here
  indices denote the global ticks; only lines with two ticks qualify.
  Skip a nonexistent or already paid line. These early payments need
  not be on a line through the most recent tick.

**Tie rules.** When exactly two requests remain tied and each is at
its third tick, use the following tests, ignoring inapplicable or
ambiguous tests:

* Tick 5: choose the line through tick 1.
* Tick 6: if the two directions and H are distinct, consider the fourth
  direction. Find the unique earlier point outside the two lines. If
  its fourth-direction line passes through an earlier point on just
  one of the two tied lines, serve the other.
* Tick 7: if exactly one line had ≥3 ticks before this tick and one
  tied line is parallel to it, serve the other.

## Reduction to exactly eight ticks

Suppose a win within the budget. At the eventual winning line's second
miss, tick p, both it and the line selected instead have previous misses,
hence ≥4 ticks each. Call these two main lines L,M ordered by when they
first missed. They first missed separately because their only common
point p comes later. Denote their respective first misses by X and Y.

At most two ticks outside both main lines can have occurred through Y:
at p the other main line consumes at least three of the five outsiders.
At Y a third line D defeats M. D needs three ticks and can use at most
one from each main line. With only one outside tick it must be at its
third tick and have already met both main lines and every other line
with ≥3 ticks at Black points (all such other lines use that outside
tick). This violates priority 2, since M qualifies via L and p. With
no outside tick D cannot exist.

Therefore two outside ticks occurred. At p both main lines must have
exactly four ticks: the other line cannot afford more, and priority 1
makes its count at least the eventual winner's. So at Y each main line
already has three ticks, and Y is **global tick 8**. X and Y are their
respective third ticks, not prepaid. Let C have defeated L at X.

## Exhausting the side lines through Y

Call lines with ≥3 ticks by Y high. A high side line (not L,M) is either
a *single*, through one outside point and both main lines at Black
points, or the unique possible *double* G through both outside points.
Singles use one of the two directions other than L,M. No other line
could have received a requested service by Y. Main lines have lost their
only requests so far. A single has at most one request through Y.

**D cannot be a single.** Otherwise D is at its third tick and already
meets both main lines at Black sites. To tie priority 2 it needs a
previously missed side line K at a still-untaken intersection. K must
be a single through the other outside point, of the other transverse
direction. At most two more singles are possible, one at each outside
point, in the opposite direction from the single already there.

* If G exists it cannot be parallel to D or K, since it shares an outside
  point with each. It therefore meets just one main line at a Black
  point. On that main line the three sites used by D,K,G are distinct:
  D and K have not met yet, and G already meets each outside. No fourth
  single can use that main line: it would share an outside point with
  G and one of D,K, and be parallel to the other. This leaves G alone
  to serve both K's earlier miss and L's miss X. Those are distinct
  points (G meets K only outside), but G has just three ticks.
* Without G, K's missed request must have been paid instead to the other
  single through K's outside point: D and K have not met at a Black
  point, and the other possible single is parallel to K. Thus C must
  be the remaining single through D's outside point, parallel to K.
  These are all the high lines. The only request payments were at X,
  Y and K's outside point. None can coincide with the second tick of
  L,M,C or D: in particular C and D already share their outside point
  and cannot also meet at X or Y. These four lines exhaust the directions.
  Whichever has direction H was prepaid. Contradiction.

**Thus D=G.** If G has four ticks it must have lost its third to another
side line: otherwise it cannot have a past miss and has no priority-2
witness since it meets both main lines and every side line at Black sites.
It could not be C as well: its third and fourth ticks are already used.
The single paying instead at G's third tick differs from C, so the
two singles use different outside points and are parallel. Again
L,M,C,D exhaust the directions, and none of their second ticks can be
X, Y or G's third tick (the latter is outside, on the single other
than C). The H prepayment again contradicts a required third request.

The only remaining D is a double with **three** ticks. It needs priority 2
through L, since every side line shares an outside point with it. Thus it
is transverse to both main lines. All singles are parallel. In particular
C is a single and L,M,C,D use all four directions. For their H member's
second tick not to have been prepaid, a request must have been served
then. It cannot be X or Y, since the two requesting lines at each of
those points use their third ticks and C,D have met outside. Thus a
second single F exists, parallel to C, and its third tick did this.

## The last five-line configuration

Name the points so that the triples, as unordered sets, are

    L = A B X       C = U Z X
    M = U N Y       D = Z V Y       F = A N V       (F parallel C).

Indeed Z,V are the outside ticks. The two singles use distinct points
on each main line. F's third tick interrupts the second tick of the H
member of L,M,C,D, so H is not C's direction. At X, both L and C would
be requesting, with no preceding miss; F if already served had no
competitor then. All of A,B,U,Z precede X. The tie rules force payment
to **L**, contradicting its missed service:

* X is tick 7: only F was high beforehand, so the rule excludes C.
* X is tick 6: exactly one of N,V precedes X. F must take its third
  payment later, at the other one. Thus H belongs to M or D, the one
  using the later point. The earlier point joins Z or U in the fourth
  direction (neither L,C nor H). It cannot also join A or B in that
  direction: that would be another high line. This identifies C.
* X is tick 5: F's later third payment again interrupts M or D.
  Its H member contains a point U or Z which cannot be tick 1
  (prepaid). The first four ticks have no collinear triple. By the spare
  schedule, if a pair among the first three is unpaid after tick 4,
  it must be 23 and tick 4 must have paid an H pair including tick 4.
  Indeed 12 was paid if present. A tick-3 H payment other than on the
  already protected first H line can only serve 23; then no unpaid H
  pair can arise at tick 4, and 13 can be served then. Otherwise 13 was
  served if present at tick 3. Here one of AB,UZ lies in the first
  three and is unpaid. Since tick 4 was on a paid H pair, it cannot
  be the U or Z on the unpaid H line. That point must be tick 2 or 3,
  forcing UZ=23 and AB=14. Tick 1 identifies L.

Thus no loss on the stated horizon is possible. No assumption about
future Black play enters the scheduling rule.

## Finite stress check

Run `python3 -B check.py` (standard library). Independently of the hand
case split it builds the 72 possible typed side lines on the ordered
labels (three points on each main line and two outsiders). It permits
even non-realizable incidence systems, requiring only distinct
same-direction lines disjoint and other lines meeting at most once.
There are 1,486 families with a side incident to both contests (one
side per contest, possibly different) and 210 interleavings with Y
last. The checker enumerates possible service choices **more generously**
than the actual scheduler: it omits earlier priority checks, permits
extra non-H requests and only requires evidence for the chosen line
at Y. A real choice can still be followed; extra requests can deny an
H prepayment or add potential witnesses, not prevent the real choice.
The labels are normalized and are not counts of physical positions.

The surviving 72, 384, 840 schedules for X at tick 5, 6, 7 respectively
all have the final five-line pattern. Testing possible incidences among
the first four points further reduces the tick-5 schedules to 16.
In every one of the remaining schedules the tie test at X serves L,
contradicting the hypothesized miss. The program checks this incidence
reduction only; the arbitrary-length line invariant is proved above.
