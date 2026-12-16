# Radius two: an empty-plane defense through Black move 12

White sees the full history and replies within Chebyshev distance two of
the latest Black stone. On the empty integer plane White can **prevent all
true sevens through Black move 12**, simultaneously against all move orders.
This is an explicit finite-horizon defense, not a claim that Black wins on
move 13, or that White can defend indefinitely. Together with the separate
radius-one-eleven attack, it separates the two radii on the same empty game.

Run `python3 -B check.py` to check the two tiny geometric exclusions in §4.
No search results, dependency or other file are required for the defense.

## 1. Keep one miss in reserve on each line

A line is a whole horizontal, vertical or unit-slope diagonal. From its
third Black stone on, each new Black stone on it requests service. After
each Black move select one requesting line if any; count one **miss** on
each other requesting line. Maintain these counts even when no actual
move is needed. Only the chosen line can insist on a White payment. It
may remember its designated White stones as walls and ignore other White
stones for planning. An intended payment already White is fulfilled;
a move requiring no actual payment can play any nearby empty cell.
Through move 12 a 5 by 5 neighborhood cannot be full.

Before its first miss, a line maintains this invariant in each segment of
at least seven cells between its walls (including unbounded segments):
there are at most two Black stones, or exactly three consecutive Black
stones touching a wall. Shorter segments are harmless.

* When a third stone arrives in such a segment, if all three are contiguous,
  wall off a nearer end. Otherwise go from the new stone toward a gap
  between runs, taking the first non-Black point. This costs at most two
  steps, and leaves at most two Black stones on either side.
* If the segment had a wall followed by three consecutive Black stones,
  cap an extension to four with the next point. If the new stone is
  separated, take its neighbor toward the triple. Reflect as necessary.
  No other arrivals need an actual payment.

At the first miss, every long segment has at most three Black stones or
has four including a wall-adjacent triple. Each seven contains at least
three non-Black cells. In the ordered list of non-Black cells call a gap
of distance greater than two long; each costs at least two Black stones
between the cells. There is at most one such gap, since a wall-adjacent
run cannot separate two interior cells. Pair consecutive cells outward
from this gap on both sides, or from a finite end if there is no gap
(use either parity on a doubly infinite list). Any three consecutive
cells of the list contain a pair, and each pair has distance at most two.
On subsequent services simply answer a touched pair at its mate. If a
mate is already White, or no pair is touched, no payment is needed.

**One extra chance.** A second miss when the entire line has exactly four
Black stones is harmless except possibly for a translate of
`{0,1,3,4}`. Indeed one can recompute a pairing from these four stones.
The argument above handles at most one long gap. Two long gaps require
two adjacent Black pairs, separated by k non-Black cells. For k=1 this
is precisely the exceptional shape. For k≥2 pair the two outer lists from
their gaps outward, and the middle list from the left. When k is even,
every three consecutive list entries contain a pair. When k is odd, the
middle list ends with an unmatched cell and every **four** consecutive
entries contain a pair. A seven with only three non-Black entries must
contain all four Black stones and therefore the whole middle list: this
requires k=3 in the odd case and includes a pair. Walls and previous White
stones only help. Keep the newly chosen pairs thereafter.

Thus a winning line must have suffered a **harmful** miss: a miss after a
previous miss, with either four Black stones in that exceptional shape or
at least five Black stones. The invariant or intact pairs guarantee that
a seven cannot be completed *on* the first such miss either. Beyond that
miss no further local promise is needed, but still participate in scheduling.

## 2. Choose a line without looking ahead

A three-stone set that can become the exceptional shape has just one
possible completing point, called its **critical point**: deleting each
of the four entries and normalizing by translation gives four different
triples. Use counts after the current Black stone, before scheduling.

1. If any request has previous misses, select among these requests by
   largest total Black count on the line, breaking a tie at four in favor
   of the exceptional shape.
2. Otherwise first prefer a request with exactly three Black stones whose
   critical point is empty and is also the critical point of a different
   previously missed three-stone line. Failing that, prefer a request
   having an empty integer intersection with any previously missed line.
3. Break any remaining ties by a fixed direction order.

## 3. A loss leaves only two outside stones

Suppose a seven was completed by Black move 12. Take the first harmful
miss on its line, at p, and the line served there. Both already had misses,
and the served line had at least as many Black stones as the losing line
at p, in particular at least four. Call these two main lines L and M,
naming them by the order X then Y of their **first** misses before p.
Their intersection p was then empty. There are at most
12−(7+4−1)=2 Black stones outside the main lines, even at the final win.

Any side line takes at most one Black stone from each main line. With
at most one outsider, a competing side must contain that outsider and
one Black stone on each main line. There can be at most two such lines,
one per remaining direction. Each can request just once. The services at
X and Y therefore use both different sides; neither had an earlier miss.
At Y the only previously missed line is L. M has the empty intersection
p with L but its competing side already meets L in a Black stone. The
scheduler could not have skipped M.

With two outsiders the served line at p has exactly four Black stones,
so the losing line must also have exactly four. By the tie rule both are
exceptional. Immediately before p each main line has a critical triple
with critical point p. Hence X and Y are their respective third stones,
and neither main line received any service before p.

At Y let D be the competing side served instead of M.

* **D had no prior miss.** Since M has the unused critical point p shared
  with L, D must itself qualify with some previously missed three-stone
  line C at a critical point q. C cannot be L: L's only critical point p
  is already on M, which D meets at Y. Nor can C be M. These two side
  triples meet only at the unused q. Each therefore uses a different
  outsider and one point from each main line. They are transverse sides
  in different directions with disjoint endpoints, both critical at q.
* **D had a prior miss.** It now contains exactly four stones: both
  outsiders, a point on L and Y. Its third stone was missed. The line
  served then and the line served at X were neither main line nor D.
  Each such side has at most three stones: D is the unique line through
  both outsiders. The two services are at different points and so use
  different sides. Each contains an outsider and one main point from
  each line. Both intersect D and must have the fourth direction, so
  they are parallel and use different outsiders. Thus three transverse
  sides with disjoint endpoints join the two main triples, and use two
  different directions.

## 4. Neither geometry occurs

Translate p to zero, choose any ordered pair of directions, and any
of the four critical triples on each. This is 12×4×4=192 possibilities.
Join all pairs of points on opposite triples that give a permitted line.
For three disjoint joins, all 64 cases use only one direction. For two
disjoint joins of different directions, the 64 cases intersect at integer
q. In units of each line's primitive vector, up to reversal and swapping
the two joins, their endpoint offsets from q are exactly:

    (-4,-2) & (-4, 2)       (-4,-1) & (-2,-1)
    (-2,-1) & (-2, 1)       (-2, 1) & (-1, 1)

In every row entry at least one of the two pairs cannot belong to any
critical triple at q. The checker enumerates these physical configurations
directly. Both cases at Y are impossible, proving the defense.
