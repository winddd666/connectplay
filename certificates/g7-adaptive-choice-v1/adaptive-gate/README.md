# Two adaptive replies can outperform any number of dormant pairs

Two spare replies need not correspond to two disjoint pairs chosen
in advance. There is an exact alternative: designate two centers.
When Black first plays on a free site, answer at the first center
unless Black took it, in which case use the second. The remaining
deficient windows share two available sites. The backup sites on the
two branches may overlap: only one branch will actually be needed.

We prove the classification for **real line intervals** and give a
legal 18×17 position where this switch protects the whole remaining
board, while **no** disjoint dormant matching works even with unlimited
size or radius. This is a position result, not a strategy for forcing
that position from empty play.

## 1. Exact two-reply test

Fix a board position and a matching M of empty cells. Empty cells
outside M are called initially free. A family of cold (all-empty)
windows still needs to be hit by White. Use a common set U of allowed
initially free payment sites, with at least four sites. For example,
U can be restricted to a neighborhood of Black. Project each target
to U; only actual intersections count. A dormant pair means two
sites of U, with different pairs disjoint. It covers a target when
both its sites lie in that target.

The cleanup test is a separate, short game. Two successive free Black
placements each permit one White reply from U. Black can take any
available site of U or play outside. White must hit every target by
the second reply. Once they are hit, the test is over. It is **not**
a necessary test for general survival. Interleaved hits on the original
matching may be answered at their mates and do not consume U. Ignore
any extra White help.

Make a simple graph G on U. Join x and y if the two-element set
{x,y} hits all targets (at least one site in each).

**Theorem.** The test passes if and only if G contains at least one of:

1. A cycle of length four, not necessarily induced. This is exactly the
   usual option of two disjoint dormant pairs: the opposite vertices
   give the pairs. A set hitting each of the four cycle edges must
   contain an opposite pair, and conversely. A single dormant pair
   can be padded with any disjoint pair.
2. An edge AB with both endpoints of degree at least three. Every
   target contains A or B. Those missing A contain B and two further
   common sites, since every neighbor of A belongs to every such
   target. Likewise with A and B reversed. Take A unless Black took
   it, in which case take B. All targets not hit still share at least
   two available sites, and the next Black cannot take both.

For arbitrary graphs the test is equivalent to **every one-vertex
deletion leaving a two-edge star** (a center with two different
neighbors). After the first Black move the chosen White needs two
possible partners for the second reply. If it alone hits all targets
this holds automatically. A Black placement outside U is no harder.
Both alternatives above pass this test.

### Why there are no further physical cases

Suppose every deletion leaves a star and G has no four-cycle.

First suppose there are vertex-disjoint stars with centers u,v and
respective leaves x,y and z,w. If uv is an edge we have case 2.
Otherwise a target missing u,v must contain x,y,z,w. Since u cannot
be adjacent to both z,w, a target missing u and one of z,w contains
x,y,v. This forces v on the same physical line as the four leaves.
Similarly for u. Every target meets each star, so it includes at least
two of these six sites and is on this very line. Restricted to the six
sites, the targets are intervals.

No site among the six is common to all targets: it would be adjacent
to all five others and would form a four-cycle with a star avoiding it.
Thus the smallest right endpoint r is strictly left of the largest
left endpoint l. Every hitting pair among the six uses a point at or
left of r and a point at or right of l. Replacing the left point by
r or the right by l preserves a hit on every interval. So only r on
the left can have two neighbors within the six, or those neighbors
would form a four-cycle with r and another left point. Likewise only
l on the right. Necessarily u,v are r,l in some order and form an
edge, a contradiction.

Now suppose no two stars are vertex-disjoint. Choose a vertex u of
maximum degree and take a star in G−u with center v. Outside this
star u has at most one neighbor. It cannot be adjacent to both leaves,
by the four-cycle exclusion. Hence its degree is at most three.
If it is three then u is adjacent to v, one leaf and a further
vertex; both u and v have degree at least three.

It remains to exclude maximum degree at most two. Only one connected
component can contain a star. It is a path or a cycle on at most five
vertices, since six consecutive vertices already contain two disjoint
stars. A path or a triangle admits a deletion destroying all stars,
so only a five-cycle remains. No chord is possible. For each of the
five nonedges of that cycle, a target missing its two endpoints must
contain the other three vertices. These five triples overlap in a chain
of two-site intersections, forcing all five sites onto a single line.
But on five ordered sites only three different consecutive triples
exist. This proves the theorem. The line argument uses real interval
geometry, not a cyclic quotient.

In the five-free reserve, use this test on the unpaired cold windows
with fewer than five free sites. It spends only the same first two
free responses as the two-deferred-pair rule; any follow-on strategy
must continue counting from the original free moves, not restart.
The example below needs no further service theorem.

## 2. An actual position separating the rules

The literal grid in `check.py` has x = −6…11 and y = −6…10, displayed
from top to bottom. X is Black, o is White, and dots are empty. There
are 66 stones of each color, neither has a real seven, and Black is
to play. Any alternating order reaching these colors is legal by
monotonicity. Work in pure blocking.

Among all 666 real seven-windows, only 34 have no White. Fourteen
five-Black windows with just two vacancies force **13 distinct,
disjoint pairs** M (one pair is required twice). They are mandatory
for any matching guarding every activated window. These pairs cover
all but three of the 34 windows. Each pair touches the triangle below
at one end, with the other end outside.

Put A=(0,0), B=(6,0), C=(0,6), D=(0,2), E=(1,5).
The three remaining real sevens are the sides AB, AC, BC.
They are cold, with these free sites:

| side | free sites |
|---|---|
| AB | A,B |
| AC | A,C,D |
| BC | B,C,E |

All 26 forced endpoints and all five free sites above are within
Chebyshev distance **one** of a current Black stone. This is an endpoint
bound, not a limit on actual White replies.

**Static obstruction.** No two of these sides share more than one
site, so no pair covers two. Each would need a full additional pair
among these five sites, requiring six. Adding other active pairs
can only lower free counts. Hence even an arbitrary new matching M
and arbitrarily many disjoint dormant pairs cannot guard activated
windows and leave every cold window either paired or five-free.

**Dynamic defense.** Among the five named sites G has edges AB, AC,
AE, BC, BD, a triangle with two pendant edges. Take mates on the
forced pairs. On the first initially free Black move take B if Black
played A, else A. In the first case the remaining side AC can use CD;
in the second, at least two of B,C,E remain on BC. The other side
and the base are blocked. Pick a remaining pair there and use it
with the surviving old pairs. This is now a static matching guarding
**all** live windows indefinitely. Prior mate exchanges do not alter
the five named free sites. The proof does not presume that two
incompatible choices of C can be used together.

### The worst time to a full static guard is exactly 14 Black moves

Black can hit the 13 triangle endpoints of M in any order. Each
time White must take the external mate or Black wins on the very
next move. Every untouched pair is still forced. No triangle side
received a White; its available sites after subtracting occupied
Black and the still-forced pairs are unchanged. The same five-versus-six
obstruction therefore persists through the thirteenth White response.

Black then takes A. The only defense is B, an actual reply at
Chebyshev distance six, and CD is a full static guard for the remainder.
In the other direction at most 13 Black hits can precede a move on
an initially free site, by the mate strategy. Thus the upper and lower
bounds are for one and the same board. Even on the forced prefix,
no immediate White seven can substitute for a required reply: each
line avoiding initial Black contains at most five sites among the
initial White stones and **all** the external mates.

## Reproduce

Run `python3 -B check.py` (Python 3.10+, standard library). It derives
the forced pairs from the grid, checks the true windows, replays all
148 possible first-free Black choices and verifies a 14-move delaying
line. The universal graph classification above is a hand proof, not
an inference from this example.
