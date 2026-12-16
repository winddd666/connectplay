# Exact two-round phase diagram on rectangles

Pure blocking with all real sevens in the four standard directions. Take
an axis-aligned rectangle of sites of sides 2 ≤ A ≤ B, allowing infinity.
After **each** of the first two White replies we may rematch empty sites
from scratch. Require that:

* Every seven with Black and no White contains a whole pair.
* Every all-empty seven with no whole pair has at least five globally
  unmatched cells, counting even pairs whose mate lies outside it.

Radius R bounds the Chebyshev distance of **each endpoint** to the
nearest current Black stone. It does not bound the distance between mates.
Take the worst first Black site and allow Black to choose the second
after seeing White. The minimum sufficient R is the **largest applicable
row** in this table:

| R | Rectangle contains at least one of these boxes, in either orientation |
|---:|---|
| 0 | no condition |
| 2 | 2 × 13 or 7 × 7 |
| 3 | 7 × 13, 9 × 12 or 11 × 11 |
| 4 | 12 × 13 |
| 5 | 17 × 19 |

Thus on a straight infinite strip, widths 2–6, 7–11, 12–16, and ≥17
require exactly R = 2, 3, 4, and 5 respectively. In particular W10 and W12
differ, and 20 × 20 requires R=5. In fact **the table is unchanged if
White must reply within distance two of the latest Black**. Every lower
bound grants unrestricted White moves. This is a finite opening reserve,
not a result on perpetual play or a Black win. See ADJACENT.md for the
one change when White is required to stay at distance **one**.

The two rounds need not use the same pairs or even the same pair counts.
The obstruction at 12 × 13 illustrates why the worst opening need not
be central: Black starts four columns from the left edge, then chooses
which neighboring column to occupy depending on White. The near edge
limits auxiliary pairs while the farther edge still retains long rays.

## Reduction to maximal positive and minimal negative boxes

Restrict a larger-board strategy to a subrectangle by simulating its White
moves. If a simulated White is off-board or already White, use a vacant
neighbor of the latest Black instead. There are at least three on-board
neighbors and at most two earlier stones other than that Black. Every
simulated on-board White is still White, so the next actual Black is legal
in the simulation. Drop all pairs touching an actual stone or leaving the
board. No surviving window loses a required internal pair and no cold
unpaired window loses free cells. Thus an upper bound passes to subboards;
a lower bound passes to larger boards. For the latter we allow either White
to be outside the small box entirely.

The following entries complete the diagram:

* R≤2 holds on 8 × 12 and 10 × 11 and on every strip of width ≤6.
* R≤3 holds on 12 × 12 and the straight width-11 infinite strip.
* R≤4 holds on 18 × 18 and the width-16 strip. R≤5 holds on the plane.
  These last results and the 17 × 19 obstruction are the separate
  **two-exact** theorem (same model). In its East and Northeast
  constructions every reply is adjacent except the two transposed
  CORNER cases, which have distance two. The worst plane case needs
  only one endpoint in the fifth shell.

Each size not containing a minimal negative box fits in a positive
board of the corresponding radius. For instance if no 12 × 13 fits,
either A≤11 or B≤12. If no obstruction ruling out R=2 fits, either A≤6, or B≤11
and A≤10, or B=12 and A≤8.

## Smallest radii by hand

For A≤6 the only possible sevens lie along the long direction. If B≤12,
a new Black cannot have six cells on both sides in its line. All through
sevens contain its neighbor toward a side with six cells, or toward either
side if neither has six. If that neighbor was already Black, these sevens
are already White-hit by induction; if already White, also nothing is due.
Otherwise take it. R=0 suffices, with a spare adjacent move if needed.

For a width-≤6 infinite strip answer a first Black at coordinate 0 with
White at 1 and pair (−2,−1) on the same line. Another line can be treated
independently. On the same line:

* For second Black q≥2 answer q+1, retaining the first pair. The segment
  from 2 through q can contain a seven only for q≥8; then also pair
  (q−2,q−1).
* For q≤−1 answer q−1. Any live through seven lies between the two
  Whites, hence requires q≤−6. In that case use (−2,−1) and (q+1,q+2);
  otherwise take no pairs.

Each unpaired window sees at most one endpoint per pair, hence at most
two in total. This gives R≤2. In a 2 × 13 box, a first Black in the
middle of one long line has two opposite rays of length six. White can
hit only one, and radius one supplies at most a single possible endpoint
on the other. Similarly a corner Black on 7 × 7 has three rays. These are
R=1 obstructions already after one round.

## Upper witnesses: 81 openings, 10,116 nearby continuations

Run `python3 -B upper.py`. Orient each axis toward its farther boundary;
on squares use transposition too. Relative to Black at O, White first
plays (1,1), except on 8 × 12 when O has 2 or 3 columns to its left and
5 rows below, where (0,1) is used. Replay the first matching and all legal
second Black sites within distance 12. Second White distances on these
particular witnesses are:

| board | first cases | distance 1 | distance 2 |
|---|---:|---:|---:|
| 8 × 12 | 24 | 2247 | 9 |
| 10 × 11 | 30 | 3229 | 11 |
| 12 × 12 | 21 | 2869 | 113 |
| 11 × infinite | 6 | 1503 | 135 |

For the width-11 strip, take heights −21 through 21. At distance ≤12
every endpoint has height at most 15 in absolute value, and all sevens
through it are tested. At distance ≥13 use two independent first-round
witnesses with the prescribed orientation for each site. The supports
have radius three, so no seven can meet both.

A shallow deterministic search supplies most witnesses. Its node caps
are only for **finding** solutions; failure never certifies a negative.
The remaining 678 explicit guides in `hints.txt` have fields: zero-based
board index in boards(), second Black x,y, White displacement dx,dy,
and a hexadecimal digit per pair choice in the DFS, with trailing zeros
omitted and a dash for all zeros. The guides only select candidates; for
every returned matching the code checks legality, distance, disjointness
and all real windows again, ignoring the search state.

## Negative witnesses

Run `python3 -B lower.py`. Put O at (0,0), with (l,r,b,t) giving the
distances to the left, right, bottom and top edges. Reflect each axis
with equal side distances to put the corresponding first White
coordinate nonnegative. Include a sentinel for a White outside the box.

| radius **ruled out** | box | (l,r,b,t) | first White cases | tested at round two |
|---|---|---|---:|---:|
| 2 | 7 × 13 | (2,4,6,6) | 49 | 49 |
| 2 | 9 × 12 | (2,6,5,6) | 108 | 9 |
| 2 | 11 × 11 | (5,5,5,5) | 36 | 1 |
| 3 | 12 × 13 | (4,7,6,6) | 84 | 84 |

On 9 × 12 and 11 × 11 first discard the replies that cannot even produce
the first matching. On the others grant the first reserve for free.
For R=2 play second Black (−1,0), or (−2,0) if occupied. For R=3 play
(1,0), except after first White (1,0) or (2,1), when Black plays (−1,0).
No second matching is possible with any second White in the box or outside.

The exact search has no depth, node or auxiliary-pair limit. A window
becomes due when it contains Black or three endpoints; White or a whole
internal pair pays it. Branch on White inside a due window (intersect the
single White domain with it), or outside (exclude the whole window from
that domain and try every unused eligible pair in the window). A window
with fewer than two eligible sites forces White. All newly chosen endpoints
are outside the surviving White domain. If both new endpoints hit the same
window it is paid immediately; otherwise a new third hit requires exactly
the previous two-hit mask and a new endpoint. Unneeded pairs may always
be deferred because each current obligation must eventually be met. The
three digit masks u,v,w store the binary number of remaining endpoint
options per window, updated by decrementing once for each used endpoint.

