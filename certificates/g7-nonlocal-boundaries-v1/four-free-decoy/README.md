# The extra decoy: five free cells survive eight Black moves, four do not

Pure blocking, on the plane or a finite subset. Black tries to occupy
a physical seven-window in the four standard directions. At a Black
turn fix a matching M of empty sites. A window is *paired* if it
contains both ends of an edge of M. An *activated* window has Black
and no White; a *cold* window is empty. Free cells are initially empty
and **not endpoints of any pair**, including a pair reaching outside
the window. Assume all activated windows are paired.

For one more Black move beyond the length of a winning window, Black
may spend a move **off** the eventual winning line. That single decoy
permits a triangle fork. The sharp free-cell threshold goes up by one:

* If every unpaired cold window has at least **five** free cells,
  White survives the next **eight** Black moves.
* Four suffice for seven moves but not eight, even with arbitrary
  White responses and rematching. A legal cooperative prefix below
  leaves an exact eight-move loss, on both the plane and a 20×20 board.

Neither result determines the outcome from the empty board.

## Positive proof (works for length k, horizon k+1, k ≥ 5)

Respond to hits on intact pairs at the mate. Any extra White move on
a pair also permanently blocks it. A win would require an initially
unpaired cold window containing **all but at most one** of the new
Black placements. Count Black moves on the originally free sites.
There must be at least five such moves inside the eventual window,
with at most one such move outside. For each line use the order on
its originally free sites. A physical window cuts out an interval
in this order, even if the free sites are unevenly spaced.

Here is a useful subroutine once the outlier has been spent and
a fixed line contains three free Black moves that every surviving
candidate must include. If there is a hole in their span, take it.
Otherwise close one end of the run in the free order. All survivors
must extend in the opposite direction for **at least two more**
free sites. After Black's next free move White can take one of these
two common sites. Already blocked sites count as blocked; a missing
required site leaves no candidate. All specific discretionary actions
are responses to initially free placements. At other times play any
legal reply consistent with the mate rule.

Now inspect the first **three** free Black moves.

1. If noncollinear, wait for the fourth. At least three of the four
   must lie on a line. Such a line, if any, is unique: two triples
   would have two points in common. The fourth belongs to it, and
   the outlier has been spent. Apply the subroutine right away.
2. If collinear, the line is fixed because at least two of the three
   must belong to the window. If there is a hole between two successive
   free Black points, block there. This forces the lone point on one
   side to be the outlier. At the fourth free move apply the subroutine
   with the other two and this fourth move.
3. Otherwise the first three form a run in free order. Close the left
   side at the adjacent free site. Every surviving interval includes
   at least two of the three, so starts at the first or second. The
   two free sites immediately following the run belong to all such
   intervals. At the fourth free move take one still untaken.

The actions are in time: with three free stones inside and one outlier
spent there must still be two free stones to come inside. Histories
with no candidate need no defensive action beyond the mate rule.

For comparison, when **no decoy** is allowed and there are four free
sites, use the subroutine on the second free placement, with two
stones determining the line and at least two yet to come. Thus the
following loss cannot occur before Black's eighth move.

## Two triangles, six edges

Run `python3 -B verify.py` (standard library). The 93 Black and 93 White
sites it reconstructs lie in [−10,9] × [−9,10]. Neither color contains a
seven, hence any alternating ordering reaching that position is legal.
Only the **final** matching test is needed for this claim. The 18 pairs
are simultaneously empty, protect every activated window, and leave at
least four sites outside the matching in *every* unpaired window even
before accounting for colors.

| board | Black-touched | activated | cold, unpaired, exactly four free |
|---|---:|---:|---:|
| plane | 1,159 | 48 | 24 |
| 20×20 | 739 | 48 | 24 |

Only starts through colored sites or pair endpoints need checking; other
windows have seven free sites. The triangle vertices are

    O = (0,0); (X,Y) = ((1,0),(0,1)) or ((−2,2),(−2,−2)).

Each side OX, OY or XY is an eight-site axis. Its inner six consist of
two vertices, three matched triggers, and a free pivot. Each trigger
has its own real seven containing five existing Black stones, the
trigger and its mate. The *vacant support* is the axis plus the three
mates; prefilled stones may be shared. Within each triangle the
vacant supports intersect exactly in their shared vertex. The two
triangles' vacant supports meet only at O.

Black plays O and chooses a triangle untouched by White's first reply.
Black plays X. If White does not touch the support of OX, attack OX.
Otherwise both remaining edges are untouched, so play Y. White cannot
touch both remaining supports, whose sole shared point Y is now taken.
Attack an untouched edge.

To finish any chosen edge, play its three triggers. Each forces the
corresponding mate off the axis or Black completes the relay window
immediately. Play the pivot, leaving six consecutive Black stones with
two open ends. One more move wins. Thus at most 3+3+1+1=8 Black moves
are needed. On the three-vertex branch the vertex outside the chosen
edge is the one decoy. The argument does **not** require mate-first
White: the relays force those payments in the actual game.

## Optional stronger prefix on the plane

For a separate plane example, the same matching can pass the test
after *every* completed round. Install all 93 central White stones
first, each preceded by a fresh remote Black at (100t,0), t=1,…,93.
For each remote center include in M the pair at distances one and two
on each of its eight compass rays. All its windows contain a pair,
and every unpaired window through any of its endpoints contains at
most three endpoints (the verifier checks this single star). Then
place the 93 central Black stones, answering with remote White stones
at (−100t,0), t=1,…,93. No window meets distinct regions. The central
screen was installed before central Black play, so the fixed matching
works throughout. This augmentation is not part of the 20×20 count.
