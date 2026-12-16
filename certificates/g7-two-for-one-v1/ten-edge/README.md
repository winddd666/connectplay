# A horizontal attack on three-round five-free reserve in ten columns

The board is the real rectangle x = −1…8, y = −7…7. At the end of each
round (one Black, one White) allow a **fresh**, otherwise arbitrary
matching of empty sites. Every endpoint must be at Chebyshev distance
at most 3 from some Black stone. All actual seven-windows in the four
directions are tested:

* Each activated window (Black but no White) must contain a whole pair.
* Each cold window (all empty) without a whole pair must contain at least
  five free cells, i.e. cells not used by **any** pair, including pairs
  with the other endpoint beyond the window.

Black can force this invariant to fail by round three. We grant the
first matching for free, even where it would not exist. Neither the
actual White moves nor the range of a pair are limited. No initial tile
assignment, persistence of old pairs, or adversarial tie breaking is
assumed. This is **not** an ordinary Black win or an obstruction to
other reserves. In particular a failure at round two does not imply that
a matching is still impossible after round three. The older two-round
rectangle map independently gives the matching upper strategy for the
first two rounds on this board and the open width-ten strip. Thus three
is the first failure round there, in the worst case over the opening.

## Black plays only on one row

Open at (0,0). Reflect vertically if necessary to have the first White
w at y ≥ 0. Play Black two at x = +1 when w belongs to

    {(-1,0), (0,1), (1,1), (1,2), (2,3), (3,3)},

and at x = −1 otherwise. For the second White v, it is enough to
consider replies that leave a valid reserve. The default third move
makes three consecutive horizontal Black stones. Two exceptional
branches instead require testing separated Black stones.

| Black two x | Condition | Black three x | Cases |
|---:|---|---:|---:|
| +1 | w=(1,1), v=(2,−1) or (2,−2) | −1 | 2 |
| +1 | otherwise | 2 | 19 |
| −1 | w=(2,2), v=(1,−2) | 3 | 1 |
| −1 | w=(2,2), v=(2,−2) | 5 | 1 |
| −1 | otherwise | 1 | 73 |

All these third moves are legal; none admits a White reply with the
required reserve. The rule chooses a working Black move, not necessarily
the only one. The 96 counts are ordered, after vertical reflection.
There are 80 first White choices including a virtual outside move. Of
these 17 have a feasible second reply. Outside moves are allowed at all
three stages; they cannot satisfy an internal obligation. This also
applies to a board containing the box: discard all pairs with any
external endpoint. No internal window loses a whole pair and its free
count cannot decrease.

## Reproduce

Run `python3 -B check.py` without third-party packages. This enumerates
all 222 real windows, with one bit per site and per window. At a node
there is one pending White with a domain of possible cells, and a
partial matching. Start by requiring every activated, unblocked window.
A cold unblocked window is also required as soon as its third matched
endpoint is added. The masks `one` and `two` record at least one and
two distinct chosen pairs touching a window; if a pair touches twice
that window is already settled. No pending obligation can disappear
except by White or an internal pair.

Choose an obligation with the fewest available endpoints, computed
exactly in binary by masks u,v,w. Either the final White belongs to that
window, or it does not and a pair must be chosen within it. Try **all**
such pairs. Exclude chosen endpoints from the White domain. Any window
with fewer than two remaining endpoints must contain the same White.
At a leaf with no demands left, every remaining White choice works;
extra pairs are never needed. This is complete by following any feasible
matching through the demanded pairs. Already certified White choices
need not be found again. At round two collect every feasible choice;
at round three test even for one. No timeouts or node caps are used.

Expected second/third-round search counts: 494,140 / 5,461,229 nodes.
