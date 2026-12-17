# Two different crosses must be exposed in the same play

This version does **not** preselect any exemptions. Start empty. A
cross counts as **exposed** if its first stone was Black and after
some White reply at least one of its three normalized WCE, SCN, WN
sets has no White and at most one vacancy. Count distinct crosses
over the entire history, once each. Later repair does not remove a
past exposure from this statistic. White-first crosses never count.

For any one of the eight omitted physical windows of
[Lee 232](../two-for-one/README.md), from empty Black can force within
**24 Black moves** either

1. a completed old protected seven or the chosen window, or
2. at least **two different exposed crosses in that one history**.

Thus any defense of that real-window set must actually run two such
risks in some play. There is no assumption that the risk sites are
assigned before play, or that White reveals a decision. The risks need
not be simultaneous. This is **not** two completed short duties, a
universal seven-in-a-row result or a claim that two exposures suffice.

Run `python3 -B check.py`. The pinned
[single-release](../single-release/README.md) supplies shared geometry
and verified local gadgets. Its sharper 14-move result concerns a
different, fixed-exemption hypothesis.

## Main line until the first exposure

Use normalized compass letters at each station. Each entry in
`mainplan` is a cross and Black's moves there. Each such move
leaves exactly one distinct forced White point on local short duties.
If answered, continue. If White deviates, this cross is now counted;
go to the alternative below and use **none** of its short duties again.

* Falling omissions: eight Black charges leave the target and a
  parallel old seven shifted two steps with two empty cells each, one
  shared. Black takes the shared point and finishes one real seven.
* Rising omissions: fourteen Black charges prepare a crossing old
  falling seven. Taking S in the WE-charged cross leaves a sole blank
  on that old seven. White has to take it; otherwise Black wins that
  old seven. Then N at the far endpoint poses two demands. A reply at
  the local W leaves the target one move from completion. Every other
  reply exposes the endpoint and admits the alternative.

## Why the first exposure cannot buy enough time

At the point of deviation all previous moves are fixed. Mark this
exposed cross Z. Generate attacks solely from **actual physical goals**:

* Two real sevens, the chosen one and an old touching one, are
  charged to a fork. Previously charged points and the old White
  responses are included explicitly. A fresh or previously
  Black-entered cross other than Z can be used for forced charges.
* An old horizontal, vertical or rising seven goes through Z. Leave at
  most one hole there and take it last if needed. Remove already-Black
  points; on all other crosses involved require freshness. For a
  rising line the single-release two-sided SE gadget sends White into
  disjoint side regions.
* A full Black WS or NE pair at Z can send an old falling seven into
  a fork with a short duty in another cross, as in single-release.

Any subsequent refusal of an auxiliary forced reply exposes a second
cross, which already suffices. A fork ending in a short duty rather
than a real seven also suffices: after playing its hub, White must
block the real seven or lose it, exposing the other cross. If that
cross was untouched, the hub itself activates it for Black.

For each attack compute an overestimate of the White placements that
can spoil it: exact vacancies at Z, and **entire external crosses** in
its support. A White move other than the expected one outside the
intersection of these regions leaves at least one attack available.
For each remaining possibility Black has one more move in Z, chosen
to avoid the deviating reply. Discard every new attack touched by that
first payment. The intersection of all surviving regions is now empty,
so no second payment suffices. Passing cannot do better. No
single response chart is assumed for White.

The checker bounds each surviving Black prefix through the fork hub
or through its last charge, allowing one additional finishing move.
It checks the cumulative physical Black set to exclude an unrelated
omitted seven ending the branch prematurely. The reported depths are
upper bounds for this certificate, not optimal play lengths.
