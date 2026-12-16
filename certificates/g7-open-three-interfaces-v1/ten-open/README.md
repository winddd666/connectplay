# Two deferred pairs on an unbounded ten-column strip

Start on the empty strip 0 ≤ x < 10, y an arbitrary integer. Targets are
**all real seven-windows entirely in this strip**, in the four usual
directions, with no periodic identification. White can keep the following
reserve for the first three rounds against **every Black opening**:

* White plays within Chebyshev distance 3 of the latest Black stone.
* After each White move choose a fresh matching of empty sites. Each
  endpoint lies within distance 3 of some current Black stone. Every window
  with Black and no White contains a whole pair.
* Each cold (all-empty) seven without a whole pair has at least five
  free cells, counting as free only sites outside the entire matching.
  Only at the third checkpoint, deficient cold sevens may instead contain
  one of at most two disjoint **dormant** pairs. These also consist of
  free sites within distance 3 of a current Black stone. Dormant pairs do
  not subtract from other windows' free counts.

Thus the two-deferred-pairs lemma gives **nine additional Black moves**
from any of these checkpoints, without a radius bound during the extra
moves. The contribution is an adaptive reserve that survives the strict
three-round obstruction, not a sharp survival time. This does not renew
the reserve forever or cover sevens crossing the sides of the strip.
The strict reserve without the dormant option already fails inside
a 10×15 box, even with White replies at arbitrary distances (ten-edge).

## Which cases have to be checked?

Use the height of the **Black stones only**. Two clusters separated by
at least 12 rows in height difference can combine their certificates.
All supports, including actual White moves, are within distance three
of a Black stone. A seven meeting both supports can do so only at its
two end rows: their vertical separation is at least six. A horizontal
seven cannot meet both supports; any other such seven has only one site
in each support. It is not activated and any unblocked cold one has at
least five free sites. No stones, pairs, or dormant marks collide.

The first White response is one step diagonally upward and inward:
toward increasing x if x < 5, decreasing otherwise. Translate the first
Black to height zero and reflect x so its column is 0 through 4.
If the second Black q is 12 or more rows away, reply by the **same**
one-stone prescription, not by a choice depending on the third move.
This identity matters when a distant second stone will later become
the first stone of a two-stone cluster.

Join Black sites whose heights differ by at most 11. A disconnected
three-stone configuration is now covered:

* If the first two were joined, append an isolated one-stone certificate.
* Otherwise all three stay separate, or the third Black joins exactly
  one of the first two. In that cluster reuse the corresponding two-move
  policy after translation and reflection. Its first White has already
  been played at the right site. Isolated components never require a
  dormant pair. No retrospective choice of earlier White moves is made.

For connected triples, reflect y if q is below the origin. This gives
an upward-or-downward sign s for the first White in normalized coordinates.
Height zero for q uses only the upward sign. Necessarily 0 ≤ q.y ≤ 22.
If q.y ≤ 11 the third Black may be anywhere between heights −11 and
q.y+11 inclusive. Otherwise it must be between q.y−11 and 11. Enumerate
all ten columns, excluding occupied sites. The actual White second move
is fixed once for each q, before enumerating the third Black. This also
checks the ordinary two-move cases for q.y ≤ 11; larger two-move gaps
are covered by separation.

The lowest or highest possible Black height in this enumeration is −11
or 22. With three rows of support on each side, and six additional rows
for any seven touching that support, the rectangle −20 ≤ y ≤ 31 is
sufficient. It has 1,036 actual windows. Any window outside this list
is trivially safe at this checkpoint: it meets no support.

## Reproducing the witnesses

Run `python3 -B check.py` with ordinary Python 3.10+ and no packages.
Expect about one to two minutes on one CPU. The one-time uncompressed
witness stream is 19,270,329 bytes, but only a small deterministic hint
per move is necessary. The verifier reads the White displacement and a
bounded search order, reconstructs an explicit matching, and **checks it
afresh** against the actual geometry. Failure to find a witness is an
error, never a proof of impossibility. No previous checkpoint's matching
is reused as a requirement.

There is one first record per column, followed by both signs (+ then −),
second Black moves in increasing 10(y+20)+x order and, immediately after
each corresponding White record, the legal connected third Black moves
in the same order. A byte below 245 is 49 times a search mode plus
7(Δy+3)+(Δx+3); a higher byte encodes 245 plus a mode with the offset
in the next byte. All legal target sets are regenerated independently
of the hints.

The literal witness digest is checked too. Each record is a little-endian
16-bit White cell index, one byte for the number of active pairs, then
two little-endian 16-bit indices per pair, in the decoder's output order.
SHA-256 of this unpacked stream:

    25298c2ae031b1e15c794cac545de746ed3c87258b7348b1a2c4753917a77f9a

Expected: 77,898 connected branches per normalized opening column,
389,490 total. For the recovered matchings, 123,776 / 122,760 / 142,954
use 0 / 1 / 2 dormant pairs. Third White distance 1 / 2 / 3 occurs
384,840 / 4,195 / 455 times. These count normalized branches, not a
distribution on infinite games or minimum budgets across all strategies.
