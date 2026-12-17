# Same 232/240 real windows, no fixed protected pair anywhere

In the empty-plane pure blocking game, **one deterministic rule** keeps
exactly the same 232 classes as the Lee-cross short-pulse construction,
yet for **every two distinct physical cells** there is some play making
both Black in at most 11 Black moves. The externally borrowed center
can be a genuinely forced payment, not a redundant cosmetic reply.

It can also insure a fresh missing seven in **each** of the eight other
classes, conditionally: after the same 6 or 7 rounds under both rules,
all seven cells are still empty, the old rule loses it to seven further
Black moves and the new rule protects it against *all* continuations.
These are different possible prefixes. Direct seven-move attacks from
empty still work on the eight classes. This is a change of mechanism,
**not** an unconditional density increase or a solution of G7.

Black starts; White takes one vacant cell or passes. The actual board
and last Black move suffice, with Chebyshev radius at most four for
both observations and actual replies. Do not insert arbitrary free
White stones into this board-only rule: they can be mistaken for a
lease. To replace passes by compulsory fillers, keep a shadow board
ignoring them; a prescribed reply already physically White can then
be a filler. That variant no longer claims the same memory or radius.

Run `python3 -B check.py` with no dependencies. All coordinates below
are physical except station indices. Scripts are constructed in the
checker; no saved strategies, search logs or folded intersections.

## Reference geometry

The station at index z=(i,j) is its center C=(2i−j,i+2j) and the four
neighbors W,E,S,N. The five offsets have distinct x−2y residues mod 5,
so this partitions the plane. Phases r=i−j mod 12 use A on 0..5 and
B on 6..11. Unless stated otherwise **local letters are normalized**:
on B rotate by 180 degrees. Station periods (1,1),(6,−6) enclose
physical area 60.

Original local duties are WCE, SCN, WN (ES sum 1/2). The reference
local rule after a Black move:

* If W,N have no White, answer W or E with N and all other moves with W.
* Otherwise fill a last vacancy of an unhit axis duty if there is one.
* If neither step pays locally and the move is S or E, take the first
  vacant point on its list below. In all other cases pass.

Here only, use **physical** letters: contacts P=WS and Q=NE, with
terminal S,E respectively on A and W,N on B. These are exactly the two
normalized S,E. Put F=(1,−1), G=(2,−4) in station indices.

* Q_X and P_(X+F) have one another's terminals as first choices.
* For A station X put Y=X+F, V=X+G (B), U=V−F. P_Y and Q_U have one
  another's terminals as second choices.

A terminal made Black with its contact still unhit after the response
must have reached the list. For example S with W not White has N White
after local activation, so SCN needs no payment and WCE does not use S;
on a first S the rule pays W. The checker explores all 119 reference
local colorings even allowing gifts. If a target contains both contacts
and each list through the other terminal, both cannot turn Black: when
the earlier terminal was taken, White had to pay inside the target.
This protects Q_X∪P_Y and, for X of type A, also the six cells
E_X, P_Y, Q_U, W_V of the SE seven starting at E_X.

Together with the local duties this gives H,V,NE,SE = 60,60,58,54.
The checker expands all 240 physical windows, not just their phases.
In physical letters the misses are NE from N in phases 4,5 and SE
from E in phases 6..11. Below we replace WN by protection of **every
actual seven containing it**, not by a claim that WN itself survives.

## Mandatory center loan

Call a station closed if each of the three original duties already
contains actual White. Along the normalized diagonal of a station X
let k=0 at W and k=1 at N. The center of M and guard g are at:

    X                              center of M    g
    A even phase or B odd phase         4         −2
    all others                         −1          5

M is a station: these offsets give station increments (2,1) and
(−1,0) on A, negated on B. The map adds 1 to even phases and subtracts
1 from odd phases, with fixed shifts in each phase, so every M has a
unique prospective borrower X. The seven-start offsets −5..0 all
include the guard or the lender center.

On N as the first stone of an otherwise empty X, if g is White, M is
closed and its center is empty, **answer C_X**. Both axes are now hit;
instead of forbidding WN, bind W_X to C_M. Whichever Black takes first,
White takes the other if vacant. With C_M already White no payment is
needed. In this special local state S,E always go to their lists.
Thus every seven depending on WN is safe: if WN turn Black, the guard
was already White and C_M becomes or already was White.

The board marker for the loan is C_X White and neither W nor N White.
Only the trigger can introduce this marker: a regular local center
payment has a White corner already, and all other payments at a center
require that station to be closed. The marker implies N Black. If the
marker disappears through W becoming White then the corner is safe.
A closed lender has no competing local obligation and no other borrower.
A Black C_M must first serve a marked borrower, whose W is then vacant:
an earlier Black W there would already have forced C_M White. The
reverse implication handles a later Black W. Neither loan endpoint is
a terminal. Hence the reference release proof, with both axes hit in
the exceptional state, survives even under arbitrary interleaving.

## Spending two idle cells

Use this partial one-to-one map T→M (independent of the loan map):

    phase of T    M
       4,7        lender of T
       1..3       T+(0,1)
       8..10      T−(0,1)

* A Black C_M, if M is closed and no mandatory loan response applies,
  pays the corresponding N_T if it exists and is vacant, otherwise
  passes. No observation of the far side of T is needed.
* A Black N_T with T and M both closed pays C_M if vacant, otherwise
  passes. Other cases use the mandatory loan and reference rules.

These extra payments use only moves with no local or list obligation.
An early gift of N_T helps the receiver; it cannot hit a loan marker
because such N is already Black. A gift at a closed center can only
help a mandatory loan. In particular, if T,M are closed, N_T,C_M
vacant and M's unique potential borrower has a White corner, that
borrower can never trigger. The two vacant points are then a
**permanent pair** until one of them is filled. This is a condition on
the board *after* preparation, not a pair guaranteed at the opening.
The inverse maps and all exceptional probe radii are checked on each
of the 12 phases.

## Distinguishing plays

Two points in different stations can both be Black immediately since
the first reply is local. In a station every pair except WN can be
taken in one of its two orders. For WN, `unlock` prepares the guard
and lender, then loads a real diagonal, triggers N/C and takes W.
The check repeats this for all phases (six need 10 Black moves, six
need 11). In each play the center paid at the end is the sole remaining
cell of an old seven with six Black; the loan can require distance four.

For a missing NE from X of phase 4 use T=X. For a missing SE from X of
phase 6,7,8 use T=X+F. The other four cases follow by half-turn about
the midpoint of C_(0,0) and C_(11,0). In normalized letters, play C_T,
use two Black moves at a neighbor to send a White gift to S_T via its
first-choice list, then play N_M and similarly cause a gift at S_M.
When the borrower differs from T, play its W too. The checker compares
every White reply of this prefix to the reference rule, checks that
neither outside neighbor is Black, both internal points remain empty
and irrevocably paired, and replays the actual old loss and the new
direct-from-empty loss. No Black seven is allowed early in any script.

Any finite number of sufficiently separated copies of such prefixes
can also be interleaved: take disjoint radius-four neighborhoods of
all involved moves, with the nine-site target intervals separated
from the other scripts. Protection thereafter uses only monotone
closed and corner conditions and survives arbitrary intervening play.
