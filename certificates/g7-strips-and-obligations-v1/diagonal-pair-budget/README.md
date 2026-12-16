# How much of the diagonal can be delegated to hard pairs?

The two 232/240 constructions in the W12 and W10 coordinates are the
**same full-plane tiling with duties**, viewed through different strip
cuts. At fixed axial triples the opposite diagonal limits how many
actual sevens can have a two-cell witness. Even changing the partner
distances, using nonperiodic pairs, sharing all history and replying
anywhere cannot make all 58 previously defended SE windows into
hard-pair windows. This is a design constraint, not an upper bound
on what multi-signal or unrestricted defenses can cover.

## Model and result

Black plays first on the empty integer plane, one point per move.
White only blocks. A guaranteed set is one Black never fills, on
**any** history against the same White strategy. A hard pair is
simply a guaranteed set of two points. It need not be enforced by an
immediate matching reply. We count SE seven-windows containing such a
pair. Coverage means density of actual starts, not win probability.

Use the W10 coordinates in `geometry.py`, with periods (6,-6),(5,5).
Every hypothesis below includes **all translates** by these periods.
Take the 22 horizontal and vertical triples of that table, including
its nonconsecutive triples. The other old duties need not be kept
except as explicitly stated. Write NE(a,b) for the true seven from
(a,b) in direction (1,1); SE means (1,-1).

1. Add just the four NE windows from (0,-2), (0,-7), (3,-7), (1,-10).
   Any collection of guaranteed SE pairs, with arbitrary placement
   and distance, witnesses at most **55/60** of all SE windows.
2. Add to (1) the NE windows from (2,0) and (2,-5), and the old four-cell
   duties (4,2)…(7,2) horizontally and (4,-3)…(4,0) vertically. The
   bound becomes **54/60**. Thus retaining 58/60 SE windows leaves
   at least 4/60 without such a pair witness. For 59/60 it is at least
   5/60. This does not require the missing witnesses to be on any
   one play.
3. Instead take the 22 triples and just NE(0,-11), NE(3,1), NE(3,-4).
   If the **selected pairs** repeat under the two given translations,
   at most **48/60** SE windows have such a selected witness. This
   bound is sharp: the original strategy has one adjacent hard pair
   on each of eight out of ten SE tracks. Neither the strategy nor
   its replies have to be periodic. Do not apply this rounding bound
   to a nonperiodic choice of pairs.

The first two statements use upper area density (also valid along
translated growing squares). The selected pair family is fixed across
histories, not necessarily chosen before finding the strategy. In
particular one may take *all* pairs it guarantees in (1) and (2).
This says nothing about pairs that are safe only after a particular
opening, or pairs selected anew on each play.

## The coordinate identification

Map the W12 construction of `diagonal-twelve` by
`(x,y) -> (5-y,1+x)`. Its periods (5,-5),(1,11) map to (5,5),
(-11,1), the latter equal to -(6,-6)-(5,5). The checker compares
the physical shapes **with their duties**, up to these translations,
to `constructions/verify_phase1.py`'s W10 table. It compares all eight
gaps too. The rotated counts H/V/NE/SE are 57/57/60/58. A different
strip cut need not have the same within-strip coverage.

## Local pressure

The 22 triples decompose into 20 connected components per period,
including isolated points. No two distinct guaranteed SE pairs can
touch the same actual component. First, pairs cannot share a point:
Black plays the common point, then an unblocked mate. Otherwise take
a shortest chain of axial triples joining endpoints of two different
pairs in the component. Consecutive triples intersect in one point,
and nonconsecutive triples are disjoint. There are no other marked
endpoints in the chain: one would shorten it, or belong to the
same SE pair as an endpoint in the same axial triple, impossible.
Black takes the initial endpoint, forcing its mate. Taking the
successive intersections forces the remaining point of each preceding
triple. Taking the final endpoint then leaves a fork between its mate
and the final triple. This also covers a one-triple chain.

Thus adding all selected pairs merges only disjoint sets of one or
two old components. It does not impose a local strategy restriction.
Of the 360 pair types (60 starts, lengths 1 through 6), 212 survive
the test of defending their own merged component in isolation.
Longer pairs cannot witness a seven.

For a test target W take each actual component it meets, with its
triples and any selected pair as internal duties F. Score its fragment
A of W as follows:

* 0: Black can fill A, or win on F, while forcing every White reply
  including the last one to stay in that component.
* 1: not 0, but Black wins on F plus A.
* 2: otherwise.

The zero test is direct, not an inference from isolated endpoint
scores. After each chosen Black move insist that a White move outside
loses on F. Every inside reply must lose on F or leave A unblocked and
the test recursively true. Empty A costs zero. At a Black turn erase
White-hit duties and remove already played Black points from the rest.
Inactive moves may be ignored: an extra White is helpful, and a Black
move outside the live targets cannot be better than a move within them.

The total score must be at least 2. Otherwise charge the zero fragments
one after another, and use the one remaining losing game if needed.
No outside intervention helps: the first such intervention already
loses on internal duties. This argument works against arbitrary White
replies and arbitrary shared histories.

## Integer certificates

For W let b be the triple-only score sum minus 2. For a candidate pair
e compute how much adding just e reduces the total score; the checker
asserts nonnegativity on all used tests. Reductions **add** for any
simultaneously guaranteed pairs, since the affected components are
disjoint. Their sum is at most b. The checker enumerates both endpoints
of each relevant pair from every cell in a component touching W and
deduplicates by physical location, not by orbit.

Put a nonnegative tariff on each actual SE start, bounded by scale s.
In `check.py` rows are indexed by r=(x+y) mod 10, columns by
h=(x-5 floor((x+y)/10)) mod 6. For every possible selected pair, the
weighted sum of its reductions over the translated test targets must
pay the tariffs of **all** SE sevens containing that pair. A pair of
length k appears in the 7-k starts at h,h-1,…,h-(6-k) on that track.
These are per-pair inequalities, so they hold without any periodicity of
the pair selection. Summing in a large square incurs only a boundary
term of order its side length: all components, pairs and tests have
bounded diameter. Multiple witnesses for a window only overpay.

The covered starts at full price s cost at most the weighted budgets
plus the total tariff shortfall from s over *all* starts. Per 60 sites:

* (1) Budgets 4,4,4,4 with weights 5,5,1,1 pay 48, shortfall 62;
  (48+62)/2 = 55.
* (2) Budgets 4,4,4,4,4,4,2,2 with weights 2,2,1,1,1,1,1,1 pay
  36, shortfall 18; 36+18 = 54.
* (3) A periodic pair cannot link a component to a different translate
  of itself, or two pairs would touch it. This leaves 156 types.
  In each of the last two NE tests, group the reductions by pair
  type, divide by two and round **each resulting coefficient down**.
  Their selected sum is integral and at most floor(5/2)=2, since all
  copies of each type are selected together. The first test has
  budget 3. Weights 3,6,6 pay 33, shortfall 15; 33+15 = 48.

Run `python3 -B check.py` with no external dependencies. It constructs
all inequalities and checks the integer prices directly, without a
solver or an external certificate file. For the coordinate comparison
alone run `python3 -B geometry.py`.
