# How much of a full defense must escape the A/B cross duties?

In the pure blocking game on the integer plane, Black moves first. A true
window consists of seven consecutive points in any of the four standard
directions. At radius `R` every White reply stays within Chebyshev distance
`R` of the latest Black stone. Extra harmless local moves are allowed; a
full reply ball may be passed. The lower bounds even allow arbitrary passes,
global observation, shared history, and any cross-to-cross coordination.

Partition the plane into five-point crosses at
`C(i,j)=(2i-j,i+2j)`, including the four cardinal neighbors W, N, E, S.
The five offsets have distinct `x-2y` residues mod 5. An ordinary cross is
initially empty and has one of these promises: Black never fills any of

* A: WCE, SCN, WN;
* B: WCE, SCN, SE.

An exempt cross F has **no** local promises. It may even have arbitrary
preplaced White stones, up to the whole cross. In every case all true
windows must be protected. No periodicity, row order, preassigned
responders, particular strategy on F, or particular method of protecting
a diagonal is imposed.

| White reach | Black horizon sufficient for necessity | Lower density of F among crosses |
|---|---:|---:|
| unrestricted | 19 | at least 38/455 (8.35%) |
| at most 3 | 13 | at least 1/9 (11.11%) |

The latter is attained at radius three for unlimited play **with preplaced
White stones**. This is the sharp cost in *exempt crosses*, not the cost in
preplaced stones. Our witness uses three White stones per exempt cross,
i.e. 3/45 of physical points. It is not an empty-board solution.

### Reading the bounds from empty

Classify crosses *after* fixing any strategy that defends all true windows
through the stated horizon. Call a cross ordinary if it guarantees the two
axis triples and at least one fixed corner pair across **all** Black plays.
Pick any applicable label there. The rest are F. Thus at least the stated
fraction of crosses must allow either an axis triple or each of WN and SE
to be taken by Black, possibly in **different plays**. One can repeat the
argument independently on each of the five translates of the center
lattice: the same lower bound holds among **all physical centers**. This
last reading uses no predetermined partition in the strategy. It does not
say Black can take all these targets on one play, or force a true seven.

### Local obstructions

Use station coordinates `u=i,v=j+2i`. The physical center is then
`(4u-v,2v-3u)`. The list PAIRS gives two real seven-windows per test using
literal (x,y,slope) starts, with x increasing. At each touched station
independently, try all ways to take points while forcing each White reply
to the sole missing point of a still live ordinary promise. The reply must
lie outside both windows. Not paying it concedes that promise on the next
Black move; allowing payment even out of range only helps White.

Every window in these examples meets three crosses singly and two in
pairs. The local search fills each singleton and exactly one point of every
pair, leaving **at most one** distinct hole per cross. The two windows
share one of their two pair-crosses, and not the other. Thus Black takes
the shared hole, creating two distinct last points; only one can be
blocked. Since all preparations cost forced, disjoint replies, they can
run in sequence. The worst Black counts, including the last two moves,
are 13, 11, 19, 19, 19, 19. Each test forbids a pattern only when **all**
touched stations are ordinary and each label admits the computed charge.
Also use the half-turn, interchanging A with B.

For R3 there is a further single window starting at (-4,5) with slope -1.
With A at (u,v)=(0,0), B at (0,2) and ordinary stations at (-1,1),
(0,1), (1,1), the same preparation leaves just indices 1 and 5 vacant.
They are four apart. Taking one prevents a local reply at the other:
at most 10 Black moves suffice.

### R3 density

Shear the stations again to `(u,w)=(u,u+v)`. The first two pair tests,
their turns and the one-window test each fit a 3 by 3 square. Of all
3^9 words over A,B,F, 18,155 avoid the five patterns there. For each such
word the checker verifies this integer inequality (68 nonzero entries):

    U(bottom two rows) - U(top two rows)
      + W(left two columns) - W(right two columns) <= #F - 1.

Summing over translated squares cancels the potentials except at the
boundary. Each F is counted nine times, so the lower density is at least
1/9. The argument for this and the following count works in large squares
with boundary error O(side), uniformly in the translate; bounded shears
also preserve this estimate.

### Even with unrestricted White reach

The first pair test alone, centered on its B, says some station in

    T = {(0,1),(0,2),(1,-1),(1,0),(1,1),(2,0)}

must be F. The turn gives -T for an A. Consequently every 13-point
diamond `|u|+|v|<=2`, including its center, has at least one F.
In fact among the 35 translated diamonds with centers TESTS, at least
three have two or more F.

The checker omits any two of the diamonds (595 choices), asking that the
other 33 be covered exactly once. This even allows the omitted two to
remain uncovered. On the union of 98 sites there are 309 distinct
translated prohibitions from the six pair tests and their turns. Recurse
on the fewest available choices for the unique F of an unsolved diamond,
satisfying every diamond containing that F and excluding every other site
in the satisfied diamonds. At any node we may temporarily treat **all**
still available sites as F when checking the prohibitions, because more
F can only deactivate them. If this relaxed problem on the other sites
contradicts ordinary A/B labels by unit propagation, prune. No leaf survives.
This is a sufficient refutation, not a claim that propagation is complete.

Summing the 35 inequalities together with the three necessary extra
incidences over all translates gives `35*13*f >= 35+3`, as claimed.

### An attaining R3 footprint

Use original station coordinates and phase `k=i-j mod 9`. In phase order
0 through 8, take **FBABABABA**. At F preplace C,W,E only. Ordinary A
protects WN first: while neither W nor N is White, answer a Black W or E
by N, otherwise by W. Once WN is paid, answer a newly urgent axis triple
at its last point, if any. B rotates this rule by 180 degrees.
At A the WS contact has terminal S (P) and NE has terminal E (Q);
at B they have terminals W (P) and N (Q). Local recursion checks all
histories, including arbitrary extra White gifts. In particular when
Black takes a terminal and no White stone is left in its contact after
local processing, no local payment has been needed.

After a Black terminal with no local reply, take the first still vacant
destination on its list, built from these **mutual** links in priority order.
Here k always refers to the station on the left of the link:

1. Q(i,j) to P(i+1,j-1) for k=2,3,4,5,8;
2. P(i,j) to Q(i,j-2) for k=1,3,4,6;
3. Q(i,j) to P(i+1,j-1) for k=1,6.

The two late short links wait behind long ones. Each endpoint honors the
same order. Unused replies, including at F, can be arbitrary local gifts
or a pass when full. The 22 directed link instances have physical lengths
1,2,3 with multiplicities 2,12,8.

The checker enumerates 45 literal starting points in each direction; all
axis and rising windows, plus 21 falling windows, contain a preplaced
point or a whole ordinary promise. The other 24 falling windows admit
20 short and 4 long witnesses (trying short first). Each witness contains
both complete contacts, and at each end the payment list through the
other terminal lies inside the window. If a whole window became Black,
the earlier terminal would have found the other vacant and would have
paid inside the window, a contradiction. This checks arbitrary interleaving
without identifying distinct points modulo the period.

Run `python3 -B check.py` (Python 3.10+, standard library).

