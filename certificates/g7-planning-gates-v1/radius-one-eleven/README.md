# Eleven Black moves against radius one, including White's own sevens

On the empty integer plane, Black moves first and freely. White must reply
at Chebyshev distance one from the last Black stone, or may pass. No limit
on either player's knowledge or memory. A full neighborhood does not
license a distant response. Black can force a real seven by **Black move
11**, even if White wins by completing a seven first. The horizon is an
upper bound, not a minimality claim. The restriction on White is essential:
this does **not** establish a win in ordinary unrestricted seven-in-a-row,
nor against radius two or three.

Run `python3 -B check.py` (standard library; assertions on). No external
data, search engine or prior certificate is required.

## The attack and the race

The first at most seven Black points are at even-even coordinates, so
they cannot be preempted. The basic threat is not a six. It is a pattern
such as `.B.B.B.` on an actual seven. Its four holes are two steps apart.
Once White misses this window, Black can take the remaining holes without
ever giving White a legal move into another hole. Thus one anchor can
force a directional answer; a sequence of such answers can leave two
different directions needing payment at the same intersection.

The force is checked by actual windows, not by treating a pattern as an
extra winning condition. The certificate gives an adaptive policy until
one such legal finish. If White could race on a parallel line, the order
in which to fill holes may depend on the White replies. The checker solves
this final race explicitly. Blindly filling in an arbitrary order would
only suffice for pure blocking.

## Encoding and independent replay recipe

`moves.txt` has one recipe per line, numbered from one. Start at the last
line. The first two integers give the next Black point relative to the
origin; the other nine give the next recipe after White's

    pass, E, N, NE, NW, W, S, SW, SE

relative to that Black point. Positive references point to earlier lines;
zero means either an illegal White placement, or a finish to be proved
on the spot. The **only symmetry reduction** is on move one: a quarter-turn
normalizes any orthogonal White to east and any diagonal White to northeast.
A pass is a separate case. Use that same rotation through the whole play.
After normalization Black's second point is (−2,2). Shared recipe numbers
reuse instructions, not board states: every history is replayed separately.

At each legal zero the checker finds a true seven through the latest Black
point with no White and at most four unoccupied points, pairwise separated
by at least two. White can never enter those holes in the suffix. If G
holes remain, White has at most G−1 further turns. Only White lines with
at least four White stones already on them and fewer than G missing can
possibly win. Generate **all** such windows on the plane, not just those
inside the region used for Black. For each possible next hole, branch on
every adjacent White point in a live window and on passing. A move outside
every live window cannot help any of them and is equivalent to passing:
a line with too many holes can never catch up. Discard windows intersecting
a Black point or a reserved hole. An already complete White seven fails
the branch, including one made on the seventh White reply. This is an
existential choice for Black followed by a universal check for White.

## Consequence on one history, without any radius restriction

For the **pure blocking** game with White free to play anywhere, either
Black gets a seven or Black can force repeated replies at distance at least
two, on a *single* play. In every surviving play their time liminf is at
least **1/10** and their destinations have lower square density uniformly
over translations at least **1/256**. For White restricted to radius two
or three the time bound improves to **1/9**.

Indeed the verifier confines Black, including the suffix, to [−7,7]²
after any rotation. Place copies every 16 physical coordinates in both
directions, leaving a one-cell moat. Visit all copies in a fixed spiral.
Skip a copy already entered by a distant White stone. Otherwise it is
fresh: Black has not touched it and no near reply in another copy can
enter. Play the attack inside it, treating any outside reply as a pass,
and stop this copy on the first distant White arrival *inside* it.
Before Black's eleventh move such an arrival is mandatory or the game
ends. Hence each started copy on a surviving play takes at most ten
moves and receives one distant reply. Every copy eventually contains one,
giving the stated spatial bound in all large translated squares.

For radius two or three, if the setup has not already elicited such a
reply, choose the finish order for pure blocking: if there are four
holes, take the two interior ones first; if three, take the middle one
first. Holes are on one seven, so the two outside holes in these cases
are at least four apart. If White has not paid by then, Black takes
one and the other cannot be reached. With only two holes, the first
move already demands payment. Thus seven setup moves and at most two
more suffice to force the distant reply or the winning continuation.
This order is used **only** in the pure blocking variant.
