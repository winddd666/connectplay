# A single fully released cross cannot rescue even one omission

Fix **one** of the omitted physical seven-windows of [Lee 232](../two-for-one/README.md).
Allow the defender to choose **one exceptional cross anywhere**, knowing
the window. The exceptional cross has no short duties at all. At every
other cross whose first stone is Black require only WCE, SCN and WN;
White-first crosses have no local requirements. Also require the old
232/240 actual windows. From empty, Black can force a failure of these
requirements or complete the chosen window in **at most 14 Black moves**.

This is a necessary condition on a *fixed* set of exceptions, not a
lower bound on how many local failures occur in a single play. There is no
local response restriction, no payment table and no assigned owner for
any real seven. White may respond anywhere, use full history, or pass.
This does not prove an attack against unconstrained G7.

Run `python3 -B check.py`. Only the geometry and short-goal labels from
the pinned sibling checker are used. The six cases per phase are the
five intersecting crosses and **all** choices off the line.

## Geometry and local tools

Cross (i,j) has center (2i-j,i+2j). Use ordinary compass arms at phases
i-j mod 12 below 6, and rotate the letters by 180 degrees at the other
phases. The two omissions of rising slope start at physical N at phases
4 and 5; the six falling ones start at physical E at phases 6 through
11. Translation preserving phase is exact on the plane. Only normalized
letters are used below.

A *charge* is a sequence in a fresh cross in which every Black move
leaves just one vacancy on an unhit short duty. White must take it or
that duty is lost next move. A *fork* leaves two goals with two vacancies
each and precisely one shared vacancy. Black plays the shared point and
finishes whichever goal is not blocked. The checker builds forks using
charges at fresh crosses only. When one goal is a short duty, the hub
belongs to its cross, so it is Black-first even if previously untouched.

**Two-sided charging of an SE pair on a rising line.** Choose either

* W/N, E/C, S (Black/White, then an unanswered Black), or
* N/W, S/C, E.

Either way SE is Black; but respectively WS or NE is also Black. A
falling *old physical seven* meeting that cross in exactly this second
pair can now fork with a short duty at a different cross. To avoid that
fork White must pay somewhere in its external support. This forces the
third reply away from the target, without requiring any particular local
table. The checker chooses the side and the old seven jointly, keeping
the external supports disjoint from all crosses on the rising line and
from each other. Charge these pairs first, then all singleton segments;
if needed take the remaining point at the exceptional cross last.

**Falling omission.** Use a fork of the omission and one old parallel
seven on the same line, shifted 1, 2 or 3 steps in either direction.
All auxiliaries are charged at fresh crosses. The old line must not
use any extra point at the exceptional cross.

## Why giving away all three duties still fails

If the exceptional cross is off the line, intersect all available
attack supports. Exactly the five on-line crosses remain; some attack
therefore avoids the exception altogether. If the exception is a
singleton on a rising line, take its point last. The remaining cases
need at most two opening Black moves in the exception.

* **Falling, noncentral:** play the W or N on the line. The falling
  fork and a rising *old* seven through WN each need help. The latter
  uses the two-sided charging above, leaving the other WN point for
  last. There is no White reply that touches every support.
* **Falling, midpoint:** play C. Avoiding every falling fork requires
  a reply at one of the other four on-line crosses. Now play W. There
  are two obligations, an old rising seven through WN and an old
  horizontal seven through WCE. The only local vacancies needed are N
  and E respectively. For every first reply, the surviving obligations
  cannot all be met by the second reply.
* **Rising, double contact:** play E. White must take S or enter one of
  the other four on-line crosses. Play N. Either finish an old rising
  seven through WN or use the now-Black NE pair for a falling old-seven
  fork. Again no second reply hits all surviving supports.

For these opening tests an outside move disables **every** attack using
its cross regardless of the point actually taken. At the exceptional
cross only the listed physical vacancies can help. All tests are
intersections over a finite family of specific sufficient attacks;
there is no claim of enumerating all possible attacks. The checker
rejects any attack whose Black set could complete an unrelated omission
before the final move. A refusal of a forced reply just shortens the
branch. Bounds shown are witness lengths, not optimal depths.
