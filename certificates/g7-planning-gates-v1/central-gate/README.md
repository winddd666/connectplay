# The central two columns force a third-round break at width twelve

For the first two rounds a radius-three reserve with one dormant pair
is achievable on the infinite width-twelve strip. **By the third round
even two dormant pairs need not suffice.** The obstruction fits in
12×17, and Black's entire strategy uses just the horizontal and vertical
arms of a cross of radius two. White can reply anywhere. The key is
not to commit to the center pair blindly: if White prepares precisely
the response it needs, Black switches direction.

## Reserve being tested

All targets are actual horizontal, vertical or diagonal seven-windows.
After each White reply select a fresh matching M on empty cells.
Every activated window (contains Black but no White) must contain a
whole pair of M. A cold (all-empty) window containing no whole pair of
M must retain at least five **free** cells, meaning empty cells outside
all of M, or contain a whole dormant pair. Up to d disjoint dormant
pairs can be specified on free cells; they do not count as loads on
other windows. Every endpoint, active or dormant, must be within
Chebyshev distance three of **some** Black stone. This is not a limit
on White's move or on the distance between mates. Each checkpoint can
forget all previous matchings.

The obstruction only tests this reserve. It does **not** show a Black
win in seven-in-a-row or a failure of all local defenses.

## The two-column gate

Use complex notation x+iy. Work inside [−5,6] × [−8,8]. Suppose the
two Black cells are 0 and 1. With d ≤ 3 the only possible White sites
are the four corners

    i       1+i
    B       B
   −i       1−i

of this 2×3 rectangle. For two White sites among these four the minimum
d is exact:

| Relative positions | Representative | Minimum d |
|---|---|---:|
| Opposite corners | i, 1−i | 0 |
| Same column | i, −i | 1 |
| Same row | i, 1+i | 2 |

Thus three dormant marks buy no new site here. Four are sufficient to
leave the corners: the pair i, 2 is feasible. These are statements
about **the two-stone checkpoint**, not about the order of earlier
play or a guarantee of extra survival moves with three or four marks.

The same diagram holds on the infinite strip of width twelve.
Restricting a larger-board solution to the box drops crossing pairs:
a whole pair in a box window cannot be lost, and the free count cannot
decrease. Conversely each exhibited positive matching is supported in
rows −3 through 3. Activated windows fit in rows −6 through 6. A cold
window with three or more active endpoints fits in rows −7 through 7:
if not horizontal it has a different row for every endpoint, so its
lowest endpoint is in row ≤1 and its highest is in row ≥−1. Thus no further window needs to be checked.

## Black's strategy at d = 2

Start at 0. Normalize the first White w to have nonnegative imaginary
part by reflection. A reply outside the box is allowed.

* If w is neither a corner nor 1, take 1. The gate rules out every
  second White response, including another outside reply.
* If w = 1, take −1. The search rules out all second White replies.
* Otherwise use this table. Each second White v **not** in the listed
  set fails already at round two. Each listed case fails after the
  indicated third Black, for every third White reply.

| w | Black two | v | Black three |
|---|---|---|---|
| i | −i | 1−i | 2i |
| 1+i | −1 | −i | −2i |
| 1+i | −1 | 1−i | −2 |

The attack grants the first checkpoint for free. The smaller positive
two-round result is separate (deferred-map); it is not needed for this
negative proof. By restriction the same obstruction applies to every
rectangle containing the box, including 20×20, and to the plane.

## Replay

Run `python3 -B check.py` with Python 3.10+ and no packages. It first
checks four explicit matchings including the four-mark escape, tests
the smaller budgets for the two positive nonzero corner minima, and
then runs the gate and online attacks. Reflections across x=1/2 and
y=0 preserve the **unordered** Black pair; for the gate it suffices to
test 52 noncorner White sites with x≤0, y≥0 and an outside site. This
symmetry is not used to interchange Black moves in the online strategy.

All negative searches use exact domains. A pending White can initially
occupy any eligible cell or the outside sentinel. For the gate an
additional unknown White is allowed in the 52-site set. At an unpaid
window, first try settling it with an unknown White, restricting that
domain to the window. In the other branch remove the window from the
domain before proceeding to the next White, then to all available
pairs. Thus pair endpoints cannot later receive a White stone. The
relaxation that two unknown Whites may coincide only helps White.

Initially every unblocked activated window is due. When a third active
endpoint lands in a cold unpaired window, it too becomes due. For each
such window try both real and, if budget remains, dormant pairs. A
dormant pair settles only common **cold** windows, does not contribute
load, and removes its two sites from future availability. In particular
a common activated window loses both available sites but remains due.
Three bit planes track the available-site counts of unsettled windows.
If fewer than two sites remain, a pending White must settle the window.
A solution with surplus unused pairs would still be found: any unpaid
window must eventually be met by a White or a whole applicable pair,
and the search tries all of them. No depth or time cutoff is used.
