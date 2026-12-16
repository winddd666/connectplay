# The second Black move already requires a pair in a cold off-axis seven

**Game and scope.** Pure blocking on the plane, or any board containing the
centered 15×15 square below (including a central opening on 20×20). After
White's reply one may rebuild an arbitrary matching of empty sites. Every
seven with Black and no White must contain a whole pair; every all-empty
seven with no whole pair must have at least **five** free sites. Free means
not an endpoint, even of a pair reaching outside that seven. R limits the
Chebyshev distance from each marked endpoint to the *nearest* Black stone,
not White's reply distance or the distance between mates.

Start Black at O=(0,0). By a rotation and/or reflection put White's arbitrary
first reply at (x,y) with x≥y≥0. Black now plays Q=(-1,0). The following are
for this adaptive second move, not a win in the underlying game:

* At R=3 the reserve is impossible even with unlimited auxiliary pairs.
* At R=4 a **cold horizontal seven on a Black-free row** needs a pair.
  At least twelve pairs in total are necessary, and twelve are enough.
  With the normalization above there are exactly four twelve-pair answers.
  They are valid on every board between the 15×15 square and the plane.

## Five rays need ten endpoints, but four rows can take only nine

Work on the side of y=0 not containing the second White stone. If necessary
reverse the y-axis temporarily; the first White still has x≥|y|. Take the
upper six-step rays from Q going northwest, north and northeast, and from O
going northwest and north. In each of their sevens (ray plus center) the
ray sites have x<y and y>0, so neither White can cover them. Select a full
marked pair in each ray; the rays have at most one common site per pair of
rays. These are ten **distinct** endpoints.

| row y | possible x among the ten | test horizontal seven |
|---|---|---|
| 1 | −2,−1,0 | [−6,0] |
| 2 | −3,−2,−1,0,1 | [−5,1] |
| 3 | −4,−3,−1,0,2 | [−4,2] |
| 4 | −5,−4,−1,0,3 | [−5,1] |

Each test seven is cold and cannot contain a selected pair. If none contains
an auxiliary pair, each can hold at most two selected endpoints. Only x=3
in row four evades the test, giving 2+2+2+3=9, a contradiction. The paid seven itself has no stones. The whole horizontal line
has no Black; White may lie farther right, outside the seven.

## Why auxiliary payments cannot save radius three

At R=3 name the five rays as follows, with their x coordinates in row j:
A=−1−j, B=−j, C=−1, D=0, E=j−1. Only j=1,2,3 are available.

* B,C meet in row one, as do D,E. Thus A,B,C must put at least four of
  their six selected endpoints in rows two and three. In each of those
  rows the shorter left test [−7,−1] has just four radius-eligible sites,
  x=−4,…,−1. Three selected endpoints could not leave room for a full
  auxiliary pair. Hence each row has exactly two left selections, and
  A must select its row-one point (−2,1).
* At least one of D,E must select **both** rows two and three. Consequently
  the longer tests in the table require a horizontal pair in **each**
  of those rows. In row two, the two right sites 0,1 have at most one
  vacancy. The horizontal pair cannot take only one site from the left:
  the short test would have at least three endpoints but no internal pair.
  Thus both unselected left sites are taken. All four left sites are marked.
* The upward vertical and rising-diagonal sevens from (−2,1) have only
  three eligible sites apiece. Their first two sites are marked and not
  paired together: the first belongs to A, and the second is either on
  B or C as a selection or is in the row-two auxiliary pair. Thus
  (−2,3) and (0,3) cannot be endpoints. Both sevens are cold.
* In row three the left test now has at most one usable unselected site;
  again using just one in a pair crossing out of the test is impossible.
  On the right, 0 is forbidden and 2 must be selected since D or E
  selects there and D's site is forbidden. Only 1 remains. There is no
  place for the compulsory horizontal pair.

All these tests fit in [−7,7]² and make no assumption on the previous
matching. In particular the argument counts pairs added solely for cold
windows, not just pairs supporting the activated rays.

## Sharp size and rigid form at radius four

Use fourteen one-sided sevens: six nonhorizontal rays at each center,
plus the outward west ray at Q and east ray at O. Their available portions
intersect pairwise in at most one site. The first White can screen at
most one, since its x is positive and at least |y|. The second can screen
at most two, one from each center. Therefore at least eleven distinct
pairs are required in those sevens, plus the auxiliary horizontal pair.

For equality, the first White must be (i,0) or (i,i) with 1≤i≤6 in the
original coordinates. The second must be at (−1,±1) or (0,±1), the only
off-center intersections of two rays from different centers. These give
48 cases. Exactly one pair in each of the eleven unscreened rays and one
auxiliary pair on the side opposite the second White exhaust the budget.

Run `python3 -B check.py`. For each case the checker chooses the two
endpoints in each prescribed domain, rejecting collisions. It tracks
which sevens contain a whole pair and the thresholds of one, two and three
endpoints on every unguarded seven. A newly added pair touching a seven
in both endpoints guards it immediately, so the threshold test for three
needs only the old two-endpoint mask. An unpaid obligation can be pruned
if no remaining group can cover it. The enumeration tests just [−7,7]²;
since all endpoints and both White stones are inside it, this is a necessary
test on every larger board.

| first White | second White | matchings | forced auxiliary pair |
|---|---|---:|---|
| (1,1) | (−1,−1) | 3 | (−5,1) to (−3,1) |
| (2,2) | (−1,−1) | 1 | (−5,2) to (−4,2) |

For completeness the checker separately replays all four on the plane by
enumerating **every** seven through a Black stone or endpoint. Both first
White choices also admit the reserve immediately after the first round:
take pairs at distances (1,3) in both senses of both coordinate directions,
(1,2) on the rising diagonal, (2,3) on the falling diagonal, and drop the
one containing White. This proves sharpness against the stated challenge.
It does not say R=4 suffices against every other second move.
