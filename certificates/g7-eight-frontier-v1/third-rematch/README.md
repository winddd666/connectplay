# The third-move gate costs six active pair deletions

Use the same three-round challenge as **third-gate**. The full 11 × 14
rectangle has −5≤x≤5 and −6≤y≤7. Add any subset of sites on y=−7,
leaving at least one of (±1,−7) absent. Reflect x so (1,−7) is absent.
The game is pure blocking with true sevens in four directions. White
may rematch empty sites after each move. Each endpoint must lie within
Chebyshev distance three of a current Black. Every seven with Black
and no White must contain a whole pair. Each all-empty seven without a
whole pair must still have at least five cells outside all pairs.

After Black opens at O=(0,0), White answers at E=(1,0), Black plays
Q=(−1,0), White answers at N=(0,1). The third Black T is arbitrary.
For the transition from the second matching to the third, count a
**deletion** when an old unordered pair is absent from the new matching.
It is **active** when neither endpoint of that old pair was occupied
by T or by the third White. Adding pairs is not charged.

**Exact budgets.** Six active deletions and seven total deletions are
necessary in the worst case, and one policy attains both bounds. It
uses only the three White replies (−1,−1), (0,−1), (1,−1). The lower
bounds allow *every* legal White reply. This is a change-of-matching
result for the stated reserve, not a general lower bound on White play.

The result also applies to optimizing White's full policy in the
specified challenge (second Black is the horizontal neighbor opposite
first White, either direction on a tie). Indeed the third-gate proof
leaves only the two orders E,N and N,E after normalizing the x-axis,
or their reflections. They give the same second position. The positive
policy uses E first toward the missing site. Its initial matching
in third-gate uses only five pairs, so the first transition costs
at most five even if all of them are discarded. No positive claim
here covers arbitrary second Black moves.

## Why it is not a mate-first adjustment

The second position has **exactly one** valid matching, even allowing
extra redundant pairs. It is:

| first | mate | first | mate |
|---|---|---|---|
| (−1,1) | (1,−1) | (−1,2) | (−1,3) |
| (1,−3) | (3,−3) | (1,−2) | (2,−3) |
| (−1,−3) | (−1,−2) | (0,−3) | (0,−1) |
| (−4,−3) | (−2,−3) | (−4,3) | (−2,1) |
| (−3,−3) | (1,1) | (2,2) | (3,3) |

The two horizontal pairs on y=−3 protect only cold windows. In
particular (1,−3) lies on **no line of play through either Black**.
Yet its pairing is mandatory. The three marked sites (1,−1), (1,−2),
(1,−3) explain why adding the cold vertical seven in column 1 through
y=−7 kills the reserve.

* T=(−2,0) forces White at (−1,−1). Neither new stone hits *any*
  pair. Nonetheless at most **four** of the ten pairs can be kept.
  The optimal retained subset is unique: the first two rows of the table.
* T=(−3,0) forces White at (0,−1), touching one pair. Of the nine
  still intact, at most **three** can be kept. These are exactly the
  first row and the pair (−1,−3)—(−1,−2). The other six must be
  actively retired.

In particular, even with the same number of active deletions, the
best survivors differ. These are restrictions on optimal retention,
not claims that the entire third matching is unique.

## Replay

Run `python3 -B check.py`, no external packages. Each line of
payments.txt gives T, third White, then the matching encoded as pairs
of bytes. OLD gives the second matching. Index (x,y) by 15(x+5)+y+7.
The checker verifies disjointness, colors, radius, all true sevens and
both costs for every one of the 160 third moves on the largest board
with the gap. Removing further bottom-row sites only discards pairs
extending outside. No old pair reaches this row, so clipping never
increases either cost.

For a lower bound use just the short rectangle. The second matching's
endpoints are all in that rectangle, as are those after the two forcing
moves on y=0. A possible extra White outside is included as a sentinel.
With colors fixed, a due window contains Black or at least three marked
endpoints but no White or full pair. Branch on every pair inside a due
window. Any solution extending the seed must contain a branch at every
step, so every solution contains a returned witness when no obligations
remain. Exhaustion gives a single second-round witness after 7,459
nodes. To rule out strict supersets, preplace each of the 496 possible
additional pairs among the 32 remaining sites and exhaust all ways to
repair any resulting debts; none succeeds.

For each forcing T, first exclude every other third White by the same
complete search. Then exhaust the 252 ways to seed five of ten old
pairs and the 126 ways to seed four of nine intact pairs, respectively.
No seed extends. Testing seeds one size smaller gives exactly the two
optimal subsets stated above, one per move.

