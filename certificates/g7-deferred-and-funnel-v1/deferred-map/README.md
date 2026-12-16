# One delayed pair changes the entire two-round radius diagram

**Mechanism.** A pair need not always be active in advance. In the
plane's worst east-opening case, thirteen active pairs leave exactly
four short cold windows in a single row. Two of the still-free sites
belong to all four. Waiting to spend just one reply there is useful:
declaring that pair active immediately would instead leave **ten**
short windows in several directions.

## Model and result

Use all real length-seven windows (horizontal, vertical and both
diagonals) inside an axis-aligned rectangle with side lengths
2 ≤ A ≤ B, allowing infinite sides. Pure blocking, Black first. At the
end of **each** of the first two rounds, White may select from scratch:

* A matching M of empty cells, with each endpoint within Chebyshev
  distance R of **some** current Black stone. An empty cell outside
  **every** pair of M is free.
* At most d disjoint dormant pairs of free cells, each endpoint obeying
  the same R bound. Their cells still count as free.
* Every activated window (Black but no White) must contain a whole pair
  of M. A cold (all-empty) window without a whole pair of M must contain
  at least five free cells **or** a whole dormant pair.

Only the actual White reply, not the endpoints, must be within
Chebyshev distance H of the latest Black stone. H is a positive integer
or infinite. Neither bound restricts the distance between mates.
There is no commitment to a previous matching or dormant pair. The
question is the worst first Black site and the subsequent adaptive
choice of Black two against White's online replies.

**The minimum R is the largest applicable row below, identically
for d=1 and d=2.** Fits in either orientation count.

| R | Rectangle contains at least one indicated box |
|---:|---|
| 0 | no condition |
| 2 | 2×13 or 7×7 |
| 3 | 7×13 or 11×11; also 9×12 if H=1, or 10×12 if H=2 |
| 4 | 13×13 |

In particular an infinite straight strip of width 2–6, 7–12 or ≥13
requires respectively R=2, 3 or 4. The full plane and 20×20 require 4.
At H≥3 the two extra short-box tests in the R=3 row disappear.
All upper constructions need only one dormant pair; all lower bounds
allow two. Equality of the two budgets here is only for this worst-case
two-round metric, not a claim about every position.

For comparison, the strict plane model with d=0 needs R=5 even when
White can play anywhere, by the earlier
[two-exact certificate](https://github.com/winddd666/connectplay/blob/c8b89d0d11af6560f35a149f0065647b78766fdd/certificates/g7-locality-and-weights-v1/two-exact/README.md).
Thus one dormant pair is both necessary and sufficient to reach R=4
on the plane. This comparison uses the earlier strict lower bound,
not a second derivation here.

The reason to keep dormant pairs out of M is that on the first Black
move on an initially free site, White can block a designated dormant
pair. If Black just took one end take the other; otherwise take either.
No previous initial-free placement can have taken an endpoint. The
five-free service argument needs no action on this first free move;
the two-deferred-pairs refinement frees the second reply too. The
radius theorem here is a statement about the checkpoints themselves,
independent of any later survival proof. It is not a perpetual strategy
or a Black win.

## Positive boards suffice by restriction

Simulate a larger board. If the prescribed White is outside the smaller
rectangle or already White, take a vacant neighbor of the latest Black
instead. Every site has at least three neighbors; at most two other
stones preceded this Black. Simulated Whites on the rectangle remain
actual Whites, so the next actual Black is a legal simulated Black.
Drop active and dormant pairs leaving the rectangle or touching an
extra White. No surviving internal window loses a whole pair of either
kind, and the free count cannot decrease there. The same observation
allows small-box lower bounds with exterior Whites.

For width at most six only the long direction can carry sevens. If
the length is at most twelve, all sevens through a Black site share a
neighbor toward the longer side; if not already blocked, take it. If
this neighbor is Black, all such windows already met a White at the
preceding round. Use spare adjacent replies when needed.

For longer narrow strips translate the first Black on its line to 0,
answer at 1, and pair (−2,−1). Another line is independent. On the same
line answer a second Black q≥2 at q+1, retaining the old pair. Add
(q−2,q−1) only if q≥8, when a seven through q can fit between Whites.
For q≤−1 answer q−1 and use no pairs unless q≤−6, when the pairs
(−2,−1) and (q+1,q+2) suffice. An unpaired window meets at most
one endpoint per pair. Conversely radius one cannot handle the opposite
rays from the middle of a long side of 2×13, or the three rays from a
corner of 7×7. White can block only one and a remaining ray has at most
one eligible endpoint. Dormant pairs never settle activated windows.

For R=2, beyond narrow strips, the largest boards needed are 10×11
and one of 8×12, 9×12, 10×12 for H=1, H=2, H≥3 respectively. Reflect
both axes so the first Black lies in the lower-left half of each
coordinate range. The witness table checks all 114 such origins across
the four boards, then all 12,216 legal second Black moves. In particular
the White first move is committed before any second Black choice.

For R=3 use the infinite width-twelve strip. Normalize the first Black
to (0,0), with strip −l ≤ x ≤ 11−l for l=0,…,5 after reflection. White
plays (1,1). Each of 274 nearby legal Black second moves per l is tested,
using all vertical offsets −11,…,11. The 1,644 outcomes have 0,1,2,3,4
short cold windows in 643,468,187,320,26 cases. In every nonempty family
two eligible free sites are common to the entire family.

For R=4 use the plane. White plays (1,0). For nearby Black two in
[−11,11]² reflect y to be nonnegative. The 273 ordinary representatives
are the strict east-policy witnesses from two-exact, re-encoded directly
as endpoint coordinates. The only exceptional Black is (2,0); reply
(1,1). The thirteen pairs in `EXCEPTION` settle every activated window.
The only short cold windows start at (x,−3), x=−4,…,−1 and run east.
Their common free sites are exactly (−1,−3),(1,−3). Use these as a
dormant pair. Adding this very pair to M instead creates ten different
deficits. All actual White moves in the plane and width-twelve
constructions are adjacent.

Both large constructions use the same one-stone star: on each ray
in directions horizontal, vertical, rising or falling take the pair
of distances (1,3), (1,3), (1,2), (2,3), respectively. Omit pairs
leaving the board or touching White. For a second Black at distance
at least twelve combine two such certified stars with their respective
replies. Reflect as needed to stay inside the strip. Each support has
radius three. A window meeting both supports could only have one site
in each, at opposite ends along a coordinate achieving separation.
It cannot be activated, and an unblocked one retains at least five
free sites. Thus all distant choices are covered.

## Lower boards

For R=2 first consider 7×13 with Black at the origin in
[−1,5]×[−6,6]. Reflect so the first White w has nonnegative y, allowing
an outside reply. Black two is (−1,0) unless w is that site, in which
case Black takes (1,0). For 11×11 centered at the origin, normalize by
square symmetry so w.x ≥ w.y ≥ 0 or w is outside; take (−1,0).
The analogous centered attack on 13×13 rules out R=3. These three
attacks grant the first checkpoint for free.

For the H=1 and H=2 obstructions take [−2,6]×[−5,6] and
[−2,7]×[−5,6] respectively, opening again at the origin. Of the first
Whites within reach H, all except positive multiples through H of
(1,0),(0,1),(1,1) fail at the first checkpoint. For those three or
six candidate replies, Black plays (−1,0), except after (0,1),
when Black plays (−1,1) for H=1 and (1,−3) for H=2. Enumerate all
in-box White second choices within reach and even allow a virtual
outside second reply. This proves the two extra R=3 thresholds.

The lower verifier tracks a single domain for the pending White stone.
Initial obligations are unblocked activated windows. Add debts when a
cold window receives a third active endpoint without an internal pair.
For each obligation either White belongs to that window or some still
available pair in it must be selected. Try **every** real pair and,
on cold windows only, every available dormant pair if fewer than two
were used. Dormant endpoints are removed from future availability
without adding load. They settle common cold windows but **not** common
hot windows. Three bit planes track the exact number of available
endpoints in every unsettled window. A window with fewer than two
remaining candidates forces the same pending White inside. The search
rejects any reachable leaf with a nonempty domain and no obligations.
Unused pairs never need to be added speculatively.

## Reproduce

Run `python3 -B check.py` with Python 3.10+ (standard library).
`obstruction.py` performs the complete negative searches without
timeouts or imported certificates. The five counts in order are
803, 2,280, 64, 213, and 591,999 calls.

The positive data are literal unsigned bytes. In `small.xz` the boxes
are ordered 8×12, 9×12, 10×12, 10×11. For each normalized origin
ordered by x then y, read its first White record then the second White
records in increasing index x+width·y, skipping occupied sites. A
record is White index, pair count, then two endpoint indices per pair.
In `witness.xz` read ordinary plane records first then width-twelve
records by l, each in increasing x then y of Black two. A record is
4+Δx+3Δy for the actual White step, pair count, then four coordinates
per pair, each offset by 15. Dormant marks are **not** trusted inputs:
the checker intersects all short cold windows and checks the required
common free sites. It regenerates every real window through a Black
stone or chosen endpoint, the only windows that can violate the test.
