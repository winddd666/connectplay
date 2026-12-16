# A central cross defeats even adaptive two-reply cleanup at width twelve

Black needs only the two arms of an axis-aligned cross of radius two.
The first threat is to occupy the two central columns side by side.
This alone forces the two White stones into four corners. If White
prepares a corner or occupies the threatened site instead, Black can
turn or reverse the attack. Three Black moves suffice.

The negative statement is about a **checkpoint condition**, not about
winning seven-in-a-row. It strengthens the two-dormant-pair obstruction:
there is no bound here on where the two cleanup replies may land and
they can be chosen adaptively, rather than as disjoint preassigned pairs.

## Test

After each White reply, independently choose any matching M of empty
sites. Every endpoint must lie at Chebyshev distance at most three
from **some** current Black stone. There is no restriction on actual
White moves, the distance between partners, or changes to M.

* An activated seven-window (some Black, no White) must include
  a whole pair of M.
* Sites outside M which are still empty are free. Call an all-empty
  seven-window with no whole pair of M and fewer than five free
  sites a debt. The debts must all be hit by White in the following
  separate test: Black can take a free site, White takes a free site,
  and they repeat once. Black may also pass. Neither side has to be
  near the existing stones. The test stops early if the debts are hit.

Only this hypothetical test uses passes. There are ample free sites:
in the 12×17 box, three Black balls cover at most 147 sites. There
are four physical line directions and no wrapping.

### Exact test for any debt family

Project debts to the free sites U. Join two distinct free sites if,
together, they meet every debt. White succeeds exactly when **deleting
any one vertex leaves a star of two edges**. Indeed, the first White
choice then has two possible partners for the second White; Black
can delete only one. Conversely if it has fewer, Black can deny the
only remaining option. A single choice already hitting all debts has
all other free sites as partners.

Equivalently the intersection of the vertex sets of all two-edge
stars is empty. For center x its partners are exactly the intersection
of the debts missing x, or all other sites if none miss x. A center
of degree two contributes itself and both partners to the intersection;
one of degree at least three contributes only itself. Lower degrees
do not contribute stars. It suffices to inspect the union of the
debts: a center outside it can only have two partners if there are
two sites common to all debts, in which case those common sites
already certify success. For one debt we need two sites. For two,
we need either two common sites or at least two in each and at least
four in their union. These shortcuts are implemented by `envelope`.

## Strategy

Use complex coordinates x+iy in [−5,6] × [−8,8]. Play 0. By reflecting
y assume the first White w has nonnegative imaginary part. Grant
the first checkpoint without testing it. If w is none of i, 1+i, 1,
play 1: then **every** second White fails. To see this, for the
unordered Black set {0,1}, the only possible White sites are the
corners i, 1+i, −i, 1−i. The checker rejects any noncorner White
together with any other White. For this checkpoint only, the two
reflections x ↦ 1−x and y ↦ −y reduce the noncorners to 52 choices
plus an outside sentinel. No exchange of first and second Black
moves is used in the online strategy.

In the remaining cases the checker rejects every unlisted second
White v. Against each listed v, the indicated third Black defeats
all third replies. No assertion of feasibility is needed for a
listed v.

| w | Black two | v | Black three |
|---|---|---|---|
| i | −i | 1−i | 2i |
| 1+i | −1 | −i | −2i |
| 1+i | −1 | 1−i or 1 | −2 |
| 1 | −1 | ±i | ±2i (same sign) |
| 1 | −1 | −1±i | 2 |
| 1 | −1 | 1±i | −2 |

White outside the box is permitted at every reply. The obstruction
therefore applies to every containing board, including the open
width-twelve strip, 20×20 and the plane. Restricting M drops pairs
that cross the box boundary. This cannot remove a pair contained in
a box window or lower its free count. The surviving projected debts
only gain free sites and lose obligations. Outside cleanup sites
cannot help hit any of them, by the star test above.

## Reproduction and completeness

Run `python3 -B check.py` (Python 3.10+, standard library). There
is no time or node cutoff. The program rejects the claim if it ever
finds a surviving reserve.

An unknown actual White starts with a domain of every permitted site
and, when unrestricted, the outside sentinel. The central test has
two unknown Whites, the earlier one in the selected 52-site set;
allowing coincident unknown White sites only helps the defense.
Every unsettled activated window is due. A cold window also becomes
due upon receiving its third M endpoint without a whole pair.
Three bit planes record the number of remaining nearby candidates
in each unsettled window; only activated windows with fewer than two
nearby candidates force an immediate White.

At a due window first branch on meeting it with either pending White,
narrowing that domain. In the branches where both miss it, remove its
sites from both domains. Thus no selected pair can later overlap a
White, and no recorded debt can later be paid by an actual White.
Try every available pair in the window. A cold window may instead be
recorded as a debt, projected to **all** remaining free sites including
remote ones. Recheck the star test whenever a chosen pair shrinks a
recorded debt. This pruning is complete: follow any fixed successful
final matching, selecting one of its whole pairs whenever possible.
Only declare debt if that final matching has none in the window.
Those debts remain debts; deleting options and adding obligations
cannot turn a failed test into a pass. Surplus pairs are unnecessary.

The conclusion does not forbid a new invariant that keeps some
activated windows unpaired, uses more than two cleanup replies or
employs a larger active radius.
