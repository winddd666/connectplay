# A real infinite rail with exactly matching-sized transfer cost

Each live station reserves the option to harden both ends after receiving
one White move. If it needs to send White away it can already harden
the *other* end without that reply. The two stations then retire from
coordination. Thus actual transfers form a matching; no cascade, periodic
tail convention or compactness argument is needed.

On n consecutive stations with only internal seams the optimal worst-case
number of actual cross-station White replies is **floor(n/2)**. On the
infinite rail, no partition into finite blocks permits always answering
within Black's block, even with shared history and no preset ownership.

This is an empty-board pure-blocking result with **both real sevens and
specified shorter co-linear duties**. It is not an impossibility for
bare G7, nor an improvement of the full-plane coverage percentage.

## Physical coordinates

One stone per turn, Black first; White only blocks. Station i consists
of the entire row band 7i through 7i+6; translate these coordinates by
(0,7i). The 12 real core points in hexadecimal order 0..b are

    0..5   (0,5) (0,0) (0,2) (0,3) (0,1) (0,4)
    6..b   (6,5) (4,5) (6,0) (4,0) (3,2) (4,3).

Digits together mean a target set. Require the seven short duties
023, 024, 134, 234, 235, 79b, 6ab, and the real horizontal seven
from (0,5) and from (0,0). At x = 1,2,3,5 add the pairs between rows
0 and 1, and between rows 5 and 4. Also pair (0,6) with (1,6).
This uses 30 real points per period.

Require **all** vertical seven-windows on x=0. Of the seven start
residues, six contain an internal triple. The start at y=3 is precisely

    A_i  +  (0,6) in station i  +  B_(i+1),    A=035, B=124,

where + means union. In the finite n-station statement keep internal
duties and just the vertical windows lying within those n bands.

White may play the pads as disjoint pairs. Conversely Black can take
the on-window member of each pad pair first; failure to reply at the mate
loses immediately on Black's next turn. Thus for upper strategies and
for the charged lower tests the two horizontal goals become 067 and
189. Write C for the seven triples plus those two. The inter-station
obligation reduces to the union of the two displayed arms.

## The online matching rule

Store residual targets by deleting White-hit duties and subtracting
Black points. A station retiring with an arm hard means it independently
prevents Black from filling that arm forever. While a station is live,
neither of its arms may be all Black; White-hit arms are already safe.
The following sufficient recursion is checked on C, A, B by reserve():

* If both arms together with C are independently defensible, retire.
* Otherwise a single incoming White gift must make both arms with C
  defensible. Reserve such a move; do not spend it in advance.
* For every local Black move either answer there preserving these rules,
  or already have a defense of C **and the other arm** without any
  further local White move. In the latter case, on the released side,
  spend the one White reply at the live neighbor's reserved point.
  Retire both stations. The released seam is paid by the neighbor.
  If that neighbor is already retired, it necessarily guards the arm
  towards this live station: it could only have released that arm by
  retiring this station too. In this case, or at a free boundary, use
  a local spare instead and retire only the sender.

An arm may first fill during the Black move causing retirement. The
opposite arm was safe before the move, so this does not lose a seam
before White can answer. The policy handles arbitrary attacks interleaved
between stations. Unused local moves can be paid on irrelevant cells
of the same band. Each actual transfer joins two previously live adjacent
stations and permanently retires both. This proves the upper bound.

As a separate check, play() gives a simpler port policy: protect A with
virtual d and B with c, mirroring d as Black c at the upper neighbor
and conversely. A virtual Black input may not generate a virtual White
output; dead inputs can be ignored. A used port gives one side Black,
so its arm is guarded. On an unused seam a completed arm at a quiet
Black turn would leave a virtual singleton, impossible. This second
policy checks 307 reachable residual states but is **not** used for the
matching bound.

## Matching lower bound

Take floor(n/2) disjoint adjacent station pairs in turn. If White has
already played into the pair, skip it: the first such move came from
an earlier pair and was already a distinct cross-station reply.

For a fresh pair, first charge its 16 horizontal pads and one seam pad.
Now Black can force either a C loss or A in the lower core in at most
five moves, even allowing off-core White passes. Continue in the upper
core, forcing C or B in at most three. Unless a reply moved directly
between these stations, the upper core was untouched when entered, and
the lower A stays Black. Thus a defense must make an internal transfer
in this pair; stop its attack at that transfer. An outside reply cannot
prevent the attack and is charged at most once to any skipped pair.
The direct transfers and the first entries into skipped pairs are
distinct. This forces the stated total within 25 floor(n/2) Black moves.
It does **not** force every particular seam to transfer in one play.

## Even arbitrary finite partitions fail

Suppose White must always respond in the block of the latest Black move.
Allow arbitrary blocks, no periodicity, all history and any adaptive
choices. A forced pad pair cannot be split. Precharge the horizontal pads
of a station. If its core is split, separate one nonempty block-piece
from the rest; enlarging the response regions to these two sides can
only help. Every C triple has a majority side with two or three points.
Each side must defend all its majority fragments simultaneously:
Black can play only there, leaving the other side untouched. Filling
a two-point fragment leaves a single free outside point for an immediate
win next move, and a full three-point fragment wins directly.

Of all 2,047 unordered nontrivial cuts, 1,087 fail on both sides and
960 on one side. Hence every core is contained in one block. If any
adjacent cores lie in different blocks, the fresh-pair attack above
works again: precharge the pads, attack A then B. Replies within the
first block cannot touch the second core, even if the blocks extend
elsewhere. This forces all cores on the entire rail into one block.

## Reproduction

Run `python3 -B check.py`; no external imports beyond Python's standard
library. The finite games use residual minimax. Isolated moves never
improve the mover's options over placing a helpful extra stone, and
force() includes off-core passes explicitly. The two infinite conclusions
follow by the online invariant and the consecutive-core argument, not
by extrapolation from a finite sample.
