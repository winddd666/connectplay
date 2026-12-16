# Two deferred replies restore the three-round reserve in ten columns

**Board and scope.** This constructive test starts on the real empty
10×15 rectangle x = −1…8, y = −7…7, **with Black opening at (0,0)**,
the same cell as in the ten-edge obstruction. White starts at (1,1).
For **every** legal Black second move there is a single White second
reply, chosen before Black three. For **every** subsequent Black move
there is a White third reply. At each of these three rounds:

* every actual White reply is within Chebyshev distance 3 of the latest
  Black stone;
* after White, choose a fresh matching M of empty sites, all endpoints
  within Chebyshev distance 3 of some Black stone;
* every activated seven (Black but no White) contains a pair of M;
* cold (all-empty) sevens without a whole pair of M have at least five
  **free** sites, except for the limited deferral below. Free means an
  empty cell used by no pair in M, including pairs leaving the window.

There is no exception in the first two rounds. At the third, allow up
to **two disjoint pairs of free sites**, also within distance 3 of some
Black stone endpoint by endpoint. Every deficient unpaired cold window
(fewer than five free sites) must contain one of these pairs. Do **not**
add them to M: their cells still count as free for other windows.

The geometric argument below implies that after *any* such checkpoint,
White can prevent a Black seven for **nine more Black moves**. In
particular this opening has a continuation through Black move 12.
The nine-move continuation itself has no distance restriction. The
point is the new transferable reserve criterion: the strict version
without deferrals fails for this very opening by round three even if
White can answer anywhere (see ten-edge). No claim that two deferrals
are necessary, that twelve is optimal, that the reserve renews forever,
or that the same opening table handles another first Black site.

## Why both initial replies can be used

General lemma for real length k windows in the four standard directions,
k ≥ 5, pure blocking. Suppose a position with Black to play meets the
matching and two-deferral conditions above (the radii are irrelevant).
Then White survives the next k+2 Black moves. No restriction on how
many windows use either deferred pair.

**Spend the two replies.** When Black hits a still-intact pair of M,
take the mate. Thus a future win could only be in an initially cold
window without a whole pair of M. Count separately Black placements
on sites **initially** free; these allow discretionary replies. At the
first free placement, if Black hit a deferred pair, take its mate;
otherwise take a site of either deferred pair. At the second, do the
same for the remaining pair. A pair already blocked needs no further
reply. Arbitrary extra White placements never hurt; exhaustion of the
board without a Black win ends safely. If fewer than two free Black
placements occur, no deferred pair can be filled either. The deficient
windows are therefore handled. Do not restart the free-move counter.

**Service on the free order.** On each physical line keep only its
initially free sites in their order. Split at new White stones and
ignore segments shorter than five. An unblocked initially cold window
with at least five free sites has those sites consecutive in a surviving
segment. Distinct physical lines share at most one site. To serve the
only two or three Black sites of a segment, take a gap if there is one;
otherwise close one end of the run at its immediate free neighbor.
This can be vacuous if already split or touching an end (use a gap first
if nonconsecutive). A serviced pair that stays together without further
additions lies consecutively at a segment end. Splitting a segment at
another place does not remove this protection.

At free moves 3 and 4 serve a new triple first. If a triple grows to
four, it had been consecutive at an end: close after the four if
consecutive, or immediately after the old three if separated. The
short piece drops out. Two distinct triples cannot coexist on four
points. After four replies any surviving three are consecutive at an
end. If the first four include any collinear triple on a permitted line,
a double new triple at move 5 is impossible: such a fork would partition
the first four into two pairs on two distinct lines meeting at point 5,
with exactly two old points per line.

**The geometric saving when no triple has occurred.** Number the free
Black moves 1…4. A double new triple at move 5 must use a perfect
matching of those four points whose two physical lines are permitted,
different, and meet at a new point. We need one pair of each such
matching already served by move 4, without knowing point 5.

1. At move 3, if at most two of the pairs among the first three lie
   on permitted lines, serve one of them if possible; at move 4 serve
   the other. Every perfect matching uses a pair of the first three.
2. If all three pairs are permitted and not collinear, the first
   three form a right isosceles triangle. Indeed their three directions
   among four include one perpendicular pair, and the third bisects
   their angle as unoriented lines. Up to a similarity preserving
   permitted directions put A=(0,0), B=(1,0), C=(0,1). Serve BC at
   move 3. Let D be point 4. If AB/CD is a threat, CD must lie on
   the positive-slope diagonal through C: horizontal is parallel,
   vertical intersects AB at the old A, and the other diagonal at
   the old B. Likewise AC/BD requires D on the positive-slope diagonal
   through B. These are parallel and distinct. Thus at move 4 serve
   AB or AC for the only possibly remaining threat. A nonintegral
   intersection only discards a threat.

This schedule is online. If an attempted service finds the relevant
points already separated, that pair cannot support a surviving triple.
If a geometric triple appears at move 4 instead, revert to the triple
rule, not the pair schedule.

**Finish at moves 5 and 6.** At move 5 repair a four as before, or
serve the only new triple. A four and a three cannot coexist on five
points since 4+3−1=6. If two new triples occur, use the geometric
saving: one contains a previously serviced pair and so already has a
Black point at a segment end. Serve the other triple. After White five,
each surviving segment has at most three Black, and if three then
one is at an end. On move 6 at most one segment can reach four
(4+4−1=7). From its Black-occupied end take the first vacant site;
the run of at most four drops out and the other piece has at most
three. There could not have been five Black in a surviving segment
before any of these responses. Now any win by Black move k+2 would
require at least four of the first six free Black moves in its
window, since only two Black moves can be spent outside it. This
contradicts the bound of three. With fewer than six free moves the
earlier bound already suffices.

## Reproduce

Run `python3 -B check.py` (standard library only). The data are
literal witnesses, not trusted states or a solver executable. Cell
number x+1+10(y+7) fits in a byte. Each record contains the White
index, number of active pairs, then the two endpoints of each. Read
the first White record once. In ascending order of legal Black second
moves read the Black index, one White record, then one White record for
each legal Black third move in ascending order. The verifier reconstructs
all 222 windows. For the deficient ones, try every possible first
deferred pair in the first deficient window; either it covers all, or
the intersection of the remaining windows must have two unused free
sites within the radius. This tests disjointness, rather than accepting
two separately good marks.

Expected: 148 second moves and 21,608 third moves. The supplied final
matchings use 0 / 1 / 2 deferred pairs in 8,672 / 6,082 / 6,854 cases;
at most nine cold windows are deficient. White three has distance
1 / 2 / 3 in 21,463 / 123 / 22 cases. These are counts for the supplied
matchings, not lower bounds across all strategies.
