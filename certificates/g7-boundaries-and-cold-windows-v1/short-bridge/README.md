# Seven moves with a frozen matching: an exact short-bridge test

Pure blocking on the integer plane or a finite subset. Black to move.
Horizontal, vertical and both diagonal seven-windows are real; every Black
move gets at most one White response. Fix a matching M on empty points.
The response class here is **mate first**: when Black takes an endpoint of
an intact pair, White must take its mate. Other White replies are arbitrary.
Taking an endpoint at discretion blocks that pair and frees its mate.

Call an unblocked window paired if it contains a whole pair. Assume every
unblocked window already containing Black is paired, and every initially
empty, unpaired window has at least three **free** points (not endpoints
of any pair, including pairs going outside that window). A cold unpaired
window with exactly three is *tight*. These are the hypotheses of the
three-free overlap test. Here we remove all harmless overlaps and prove
the converse under the mate-first restriction.

## Criterion

At each free point x consider the following forks:

* E and F are distinct collinear tight windows through x. Their intersection
  has exactly two free points, x and q.
* **No pair connects E minus F to F minus E at distance at most seven**
  along this line. In particular a pair at distance exactly seven, although
  not contained in a single seven-window, suffices to remove a fork.

The mark of an empty point v is v plus its mate if any. White has a
mate-first strategy surviving the next seven Black moves **if and only if**
for every x with forks there is a v other than x whose mark intersects
E union F for every fork at x. This is a finite-range window test with
lookups of the matching partners; the matching itself may have long links.
Each x with forks only needs marks from a single fork's union, or their
mates. If all its forks have one direction, the immediate forward neighbor
of x is in every union, so suffices.

The positive direction gives an actual White strategy. Failure rules out
only this **fixed M and mate-first class**, not adaptive White play,
another matching, or ordinary seven-in-a-row. This is a seven-move horizon
from a given position, not a perpetual invariant.

## Why the test suffices

A loss within the horizon would require all seven new Black moves in one
initially cold unpaired window. Keep only these candidates containing every
new Black and untouched by White. In empty branches play any legal reply
subject to the mate rule; board exhaustion without a seven is safe.

If Black starts at a matched site, the first free Black move occurs by
move five on any attempted win. At least two Black points have now fixed
the line. A gap in their span lets White block all candidates there.
Otherwise close one end of the contiguous Black run. At most one window
can survive, so block it on the second free Black move, by move six.
An occupied or off-board end already excludes all cold windows using it.

Otherwise Black starts free at x. Take a hitting point v as in the test,
or any legal point if no forks. Recount free sites, retaining the move at
x as free. Any surviving candidate with just three free sites was tight
originally and missed the **entire mark**: v would kill it and its mate
would increase its free count.

At the second free Black move (at latest move six), again block a gap if
present. Otherwise let S be the contiguous run of all new Black stones.
If all remaining three-free candidates have a common point outside S,
block immediately adjacent to S on such a side. If there are none, close
either end. At most one candidate remains, with at least four free cells
counting the two spent, so the third free move by move six lets White
finish blocking it.

The only case left has two extreme three-free candidates E and F (earliest
and latest start among them) whose intersection is exactly S. They missed
the mark, so S contained exactly two original free cells; by hypothesis a
short bridge exists. Every candidate lies within their union: any seven
containing S starts between those two extremes. The short bridge remains
intact, since no earlier new Black was in either wing, the forced mates of
points in S lie outside the union, and the first mark missed both windows.

## Short bridges rescue; all long bridges lose

Write n = 7 minus the length of S. Each wing has n points numbered
outward from S. Each has one free cell; let i denote its distance from S
in the left wing. Any pair wholly in the union and still intact must link
a left position a to a right position b. Its physical length is
(7−n)+a+b−1, so it is short precisely when a+b ≤ n+1.

**A short bridge.** If i is farther than a, take the left endpoint a.
Every survivor uses fewer than a left points, hence includes b. It misses
the left free cell, so must include the right free cell (each candidate
has at least three free points counting the two in S). Now b is free too.
If i is nearer than a, take b instead: every survivor includes a and i.
Equality i=a is impossible. Either way every survivor now contains two
common free points; simply answer one with the other.

**No short bridge.** From a filled core S, White to move, Black can
complete in n more moves against mate-first. Induct on n; only require
that both extreme windows are unpaired, each wing currently has one free
cell, and all intact bridges are long.

Unless this White mark meets both wings, an untouched wing can be filled
by taking its matched points first and its sole free point last. All
forced replies stay outside that window. This includes n=1. Otherwise
White takes one endpoint of a bridge; by reflection say the left one a,
releasing b on the right. Then a+b ≥ n+2. Put m=n+1−b, so 1 ≤ m < a
and m < n. Consider the middle window H using m left and b−1 right
points. It missed both endpoints of this mark. It cannot contain an
intact pair: any such pair would have length at most six.

If H has at most one free unplayed site, fill H as before. Otherwise H
has both original free wing points. Its intersection with the right
extreme F extends S by b−1 right points, including the original right
free point. Take the other points of this extension first; forced mates
miss both H and F since both are unpaired. Finish the extension with
that free point. Now the core is H intersect F and White must respond.
The new m-point wings have exactly one free site each: the original left
free point and the newly freed b. All intact bridges are still long in
physical coordinates. Apply induction, using (b−1)+m=n Black moves total.

## Why the test is necessary

Given a free x with no simultaneous hitting mark, start there. After
White's discretionary reply choose a fork missed by its entire mark.
Take the matched sites of the intersection first; all forced replies
miss both windows. Take q last in the intersection. This reaches the
no-short-bridge case with precisely n Black moves left. This argument
requires the mate-first policy; it does not force a general White player
to follow those mates.

## Other lengths

The same criterion holds for length k ≥ 4 with horizon k: replace the
bridge cutoff seven by k, the bounds five and six on discretionary
turns by k−2 and k−1, and use 1 ≤ n ≤ k−2. The physical bridge length
(k−n)+a+b−1 is at most k exactly when a+b ≤ n+1; both wing arguments
then apply unchanged. The enumeration below is only for k=7.

## Reproduction

Run `python3 -B check.py` with the standard library. The proof above is
by hand. As an independent check the program builds every two-wing state
for n=1…5, with one free site in each wing, arbitrary internal bridges
and the remaining points matched outside. It rejects states in which
an unpaired intermediate seven lacks even one free wing site. It solves
the remaining continuation by minimax, not by using the short-bridge
rule. It includes White choices outside the wings that free an endpoint.
Of 5,841 shapes, 4,943 are admissible; 460 lose to Black, exactly those
without a short bridge. In 425 of those 460 there is at least one bridge,
but all are long. Counts are abstract local shapes, not a frequency over
boards or a claim that every shape occurs globally.
