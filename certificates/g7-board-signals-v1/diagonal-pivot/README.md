# Releasing NE pairs: a matching of conflicts and an SE switch

Run `python3 -B check.py`. This is a conditional extension of the
diagonal W10 232/240 ledger, not an increase in guaranteed density.
Point numbers are shorthand for the actual coordinates in the checker.
A station is fresh only if none of its points has been played.

## Turn the pair

Let E=(5,5), T=(6,−6). On one NE line write p(t)=(4+t,−3+t).
The original Pₙ=P+nE holds the hard pair {9,21} at t=5n,5n+1.
For a fresh Pₙ one can drop that duty and keep the other eight, adding
instead **either** {21,22} or {20,21}. The first guards the missing SE
seven from (5,−2)+nE; the second guards its neighbour one T earlier.
Both are actual sevens, not folded intersections. A uniform choice of
the first pair at different sites gives distinct copies.

The checker re-solves both local games. Either order of Black 9 and 21
can actually take the old pair; for the first new guard reply 22 then
2, and for the second reply 20 then 10. Alternatively on a first hit
9,10,15,16,20 or 22 one may use White 21 to hit **both** SE copies.
Those are the only first hits which admit both specified local guards
after one response. Neither switch is licensed before checking the
old NE sevens below.

## When may the old pairs be released?

Freeze the paid stones (actual White) for this decision, retaining every
other NE pair unless selected for release. A seven containing pair n
starts at offsets −5 through 0 from 5n. The middle four starts contain
no other entire NE pair. The outer two are shared respectively with the
preceding and following pair.

1. A candidate must be fresh, and its four private sevens must all have
   a White stone. For example, one White point at offset −1 suffices.
2. Draw an edge between consecutive candidates if their shared seven
   is dry (contains no White). Do not release both ends of an edge.

These tests are exact for payment by actual White stones or retained
NE pairs. Edges form a **matching**: if both shared sevens of one pair
were dry, their union would contain all four private sevens and leave
them dry too. For any k eligible sites inducing d dry edges this permits
exactly k−d simultaneous releases at maximum. The same choice works
locally on an infinite collection by keeping, say, the lower end of
each conflict. It is a choice of duties, not infinitely many moves.
For later batches treat any already released neighbour as unavailable:
the shared seven with it must already have White. Never retract a
promised guard. These rules preserve the old 232 for arbitrary play.

Example: O at Black 56 → White 57 seeds P+E at offset −1. If P+E
is fresh and P+2E keeps its old pair, P+E may turn immediately. Its
sixth window uses that next pair. If P+2E subsequently turns on the
same type of seed, the seed already pays that shared window. There is
no dependence on an infinite chain of future replies.

## Why a dry edge matters

Place White at offsets −1 and 7. The pairs at 0,1 and 5,6 both pass
the private test, but the shared 0…6 is dry. This is reachable from
empty: 56→57 in O−E and 39→40,28→33 in R+E (R denotes group 5).
All four stations meeting the middle window remain fresh. If both
pairs turn, no cross-station defence can retain all the new short
duties and this seven.

More generally take an NE seven on this line which is unpaid by White
or any retained NE pair, and assume **all stations it intersects are
fresh**, with exactly the specified original or turned contracts.
The line repeats the station fragments P:{9,21}, R:{33,45}, O:{57}.
The checker concatenates forced-reply attacks on these distinct real
stations. Each step targets a live two-point residual; refusing the
specified reply lets Black finish a duty next turn. Even a turned P
can be charged on both 9 and 21 in three or five such steps according
to its orientation. Thus in at most 14 Black moves an obligation fails
or the actual seven is full. No postulated local restriction on White
moves is needed. For stations with previous play this last necessity
claim does not follow; use the payment test as a sufficient rule.

This extension only uses the listed original P, R and O duties, not
unverified unions with other switched ledgers. Earlier commitments at
other stations must remain in force. In particular, applying the
switch to a fresh station rules out treating that same station as still
uncommitted in a different construction.
