# Three-round radius-three reserve: width eleven works

Start on the empty unbounded strip x = 0…10, y any integer. All
horizontal, vertical and diagonal seven-windows **contained in the
strip** count. There is no folding or wraparound. Use an inward
diagonal White reply to start each isolated group. If a third Black
stone connects two groups, replace both local matchings with one
new joint matching, without changing either White already played.

This gives the exact width cutoff **11 / 12** for the three-round
checkpoint below. The positive part here uses two predesignated
dormant pairs per checkpoint. The separate [adaptive-cross proof](../adaptive-cross/README.md)
rules out even two fully adaptive cleanup replies in a 12×17 box.
The cutoff concerns this invariant only, **not** the winner of
seven-in-a-row.

## Checkpoint

After each of the first three White replies:

* Every actual White move so far is at Chebyshev distance at most
  three from the Black move it answered.
* Select any fresh matching M on vacant cells. Each endpoint must
  be within distance three of some current Black. A **free** site
  is a vacancy outside all of M.
* Each activated seven (Black and no White) contains both ends of
  a pair of M. A cold (all-empty) seven without a whole pair of M
  retains at least five free sites, with one exception:
* At the second and third checkpoints nominate up to two disjoint
  **dormant** pairs on free sites, each endpoint again at most
  three from a Black. A deficient cold seven may instead contain
  one of these whole pairs. Do not count dormant sites as loads
  on other windows.

These marks can be paid for using the first two replies to initially
free Black placements. If Black touches a dormant pair, take its mate;
otherwise preempt either remaining pair. The prior two-deferred
service lemma then gives nine more Black moves of survival from each
checkpoint, without a distance cap on later replies. Our positive
claim here is the renewable reserve **through round three**, not a
claim of indefinite renewal or coverage across strip boundaries.

The construction restricts to every narrower unbounded strip by
simulating width eleven. A simulated White outside the chosen strip,
or already White there, is replaced by a vacant site within distance
three of the current Black. There are at least six other sites even
in one column, with at most four occupied before this Black move.
All in-strip simulated Whites are actual Whites, so all actual Black
moves remain legal in the simulation. Discard pairs leaving the strip
or touching an extra White, for both types. No unblocked strip window
loses an internal pair of either type, and free counts cannot decrease
there. Conversely all widths at least twelve contain the negative box.

## From a finite witness to unbounded height

Connect Black sites whose heights differ by at most eleven. Distinct
components have height gaps of at least twelve. Supports of moves and
pairs are at most three rows from the corresponding components. A
seven meeting two supports must meet them at opposite ends, so it
is not activated and, if cold, has at least five free sites. Different
supports do not collide. Among three Black stones, at most one
component needs any dormant marks, since singletons need none.

Normalize the first Black to height zero. Reflect horizontally if
needed so its column l is 0…5. The first White is (l+1,1). If Black
two q is at least twelve rows away, also reply one row up and one
column inwards, increasing x when q.x ≤ 5 and decreasing otherwise
in the same horizontal frame. A centered singleton accepts either
horizontal choice by reflection. Keep that frame for a possibly
later connected cluster.

If all three stones are separate, combine singleton certificates.
If only two are connected, use their two-round policy and a singleton.
This is online: an isolated first or second stone already received
the prescribed singleton White, and if the first two were connected,
their second reply was fixed before the third Black move.

For connected triples, reflect y to put q at height y ≥ 0. The
normalized first White now has height s = +1 or −1. Only +1 is
needed at y = 0. We have y ≤ 22. If y ≤ 11 enumerate all third Black
heights −11…y+11; otherwise enumerate the bridge heights y−11…11.
In both cases use all eleven columns except occupied sites. For each
q the second White v is fixed before testing any third Black. At
y ≥ 12 it must be the stated singleton response, at height y+s.
Larger gaps can never be bridged in one move.

All enumerated Black heights are between −11 and 22, all support
lies within three further rows and any seven touching it fits in
six more. Thus the rectangle −20 ≤ y ≤ 31 suffices. It has 1,226
actual windows. A seven not on this list cannot meet a support.

## Replay

Run `python3 -B check.py` with ordinary Python 3.10+, standard
library only. Allow a few minutes on one CPU. The hints specify White
moves and reconstruct the 28,702,708-byte literal witness stream.
For every record the checker tests the actual matching against the
physical windows. Dormant pairs are not trusted input: the checker
tries each pair in a first deficient window and intersects the free
sites common to **all** remaining debts, excluding both sites used.
A decoder failure rejects the file; it is never a negative proof.

Read opening columns l = 0…5 in order. First comes one singleton
record. Then for signs + and − read legal q in increasing 11(y+20)+x
order, and immediately after each second White record read legal
connected third moves in the same order. An offset is
7(Δy+3)+(Δx+3) for the actual reply. A byte below 245 is 49 times
a decoder mode plus the offset; bytes 245…253 encode mode plus 245
followed by the offset. For 300 expensive records byte 254 precedes
the offset, a pair count and literal endpoints. Endpoints are
little-endian 16-bit indices. The decoded stream has one such White
index, a one-byte pair count, then two indices per pair. Its SHA-256:

    b4f5cceeac88f6dc4bbdca97df36bb701a2150be48dc984d4ac3e97dfd14100b

The six first records require no deferrals. For 2,958 normalized
second moves, 2,545 / 292 / 121 use 0 / 1 / 2 dormant pairs.
Each opening column has 94,410 connected triples. Of 566,460 in
total, 148,945 / 163,438 / 254,077 use 0 / 1 / 2 pairs. Third White
distances 1 / 2 / 3 occur 555,932 / 9,134 / 1,394 times. These counts
describe the supplied matchings, not optimal budgets or a probability
distribution over the strip.
