# Direct attacks on the same 232: sharp even with late corner loans

Black starts on the empty square lattice. White blocks one free cell
or passes. A **direct order** is a permutation of the seven sites of
one designated window, attempted as Black's first seven moves. It
survives if White never touches an as-yet unplayed site in it. Count
orders, not probabilities or game outcomes.

The same 232/240 Lee windows stay protected. On all six unprotected
SE classes, changing one priority list cuts surviving direct orders
from **1,260 to 560** out of 5,040 per class. The two NE classes still
admit all 5,040 orders. Jointly the eight go from 17,640/40,320 to
13,440/40,320, or 7/16 to **1/3**. These exact sets of survivors are
unavoidable with the commitments below, even allowing a station to
give up its corner completely when it has prior support. This is not
a bound on an arbitrary G7 defense or a density improvement.

Run `python3 -B check.py` (standard library). It checks coordinate
incidence, every order, forced alternatives on actual old sevens,
and the timing of possible exceptions. No simulated quotient board.

## Geometry and assumptions for the lower bound

The cross at station (i,j) consists of its center C=(2i−j,i+2j)
and W,E,N,S neighbors. This partitions the board by x−2y mod 5.
Station phase r=i−j mod 12 is A for 0..5, B otherwise. Normalized
letters on B are rotated 180 degrees. Phases and actual translates
are distinct: periods (1,1),(6,−6) enclose physical area 60.

Use the following requirements on one strategy, for all histories:

1. Protect every seven except possibly NE (1,1) from physical N in
   phases 4,5 and SE (1,−1) from physical E in phases 6..11. These
   are exactly the previously protected 232 translated classes.
2. If the first stone in a station is Black, protect its axes WCE,
   SCN and **normally** its normalized corner WN. No local duty is
   required on a White-first station.
3. If that first Black is either corner endpoint, the corner alone
   may be dropped if the following test already held **before** it.
   Number the corner line with k=0 at normalized W, k=1 at normalized
   N. Take either (donor center, guard) at indices (4,−2) or (−1,5).
   The guard must be White, and the donor cross must have at least
   two White cells. No need to be closed or uniquely assigned, and
   the donor center need not be free. No replacement duty is imposed.
   For the SE conclusion the test can even use **one** White in the
   donor cross, in addition to the guard.

No locality or memory condition is imposed on the strategy for this
bound. In fact for a particular missing window, four old real sevens
and local duties in 15 (SE) or 21 (NE) stations suffice. All threatened
alternative losses can be completed by Black move 16. The argument
does not assume actual fixed pairs are protected across all histories.

## Construction

Use two physical contacts P=WS and Q=NE. Terminals of P,Q are S,E on
A and W,N on B. In normalized labels these are always S,E. With
F=(1,−1), G=(2,−4) in station indices, use the following lists:

* At every X the terminals of Q_X and P_(X+F) list one another first.
* For A station X put Y=X+F, V=X+G (B), U=V−F. The terminals of P_Y
  and Q_U list each other second.
* **New priority:** only if a list has just one entry, put the *other*
  point in that same destination contact **ahead** of it. That is,
  aim at E before N on a B receiver, W before S on an A receiver.
  Never change an existing two-entry list.

The basic rule (`basic`) in normalized letters: if neither W nor N is
White, answer Black W or E with N, and other moves with W. Otherwise
fill a last vacancy of an unhit axis duty. If neither step paid and
the move was on a terminal, take the first vacant point on its list.
Otherwise pass. Observation and non-pass payment radius are at most
three in the Chebyshev metric.

Local play protects both axes and the corner, even with additional
White gifts. If a Black terminal leaves its contact unhit, it must
run its list: e.g. on S with W not White, N must be White so SCN is
safe. The checker verifies the local states. When a target contains
two complete contacts and each terminal's list up to and including
the opposite terminal, the earlier terminal would pay inside it if
the target ever went all Black. This protects:

* Q_X together with P_Y, and
* for A at X, the physical E_X, P_Y, Q_U, W_V together.

The inserted point lies within the first obligation, and both lists
used by the second were already double. Checking all 240 actual
windows against these and the local duties recovers 60,60,58,54.

### Same improvement without a permanently protected pair

`reply` also implements the late loans and idle-point insurance of
the no-hard-pairs construction. It uses the actual board and last
move only, with observation and non-pass payment radius four.

* Closed means both axes and the corner contain White. For (donor,
  guard) use (4,−2) on even A or odd B, (−1,5) otherwise. The donor
  map interchanges adjacent even/odd phase pairs by fixed shifts,
  so it is one-to-one. If the first stone of X is normalized N and
  the guard is White with closed donor and vacant donor center, take
  C_X instead of W. Pair W_X to the donor center. A Black donor
  center serves this still-live loan first. With either endpoint
  already White no further payment is needed.
* A White center with neither corner endpoint White identifies the
  loan: all other center payments require a White corner. N is Black
  then, both axes are safe, and terminal moves use their lists. A gift
  at W ends the need for a loan, not the protection. Every seven
  containing the corner contains the guard or donor center.
* Idle insurance: let peer(T) be T's donor on phases 4,7, T+(0,1) on
  phases 1..3, T−(0,1) on phases 8..10, undefined otherwise. This map
  too is injective. A Black N_T when both T and peer are closed takes
  the peer center if free. Conversely a Black closed peer center, after
  loan priority, takes N_T if free without having to read T's far side.
  These are idle nonterminal moves; a gift to a corner can only help.
  When both are closed, both points still empty and the center's
  prospective borrower has a White corner, their mutual payment
  becomes irrevocable.
* The checker replays all 12 corner exceptions, with the last payment
  necessary on an actual old seven. Any two distinct cells can both
  turn Black within 11 Black moves in some play. It also replays the
  eight common prefixes of 6 or 7 rounds where the whole missing
  seven is still empty yet already insured, and the reference rule's
  loss from that identical board. Different prefixes are not combined.
  Do not treat arbitrary filler Whites as real inputs to this
  board-only loan marker; one can shadow them if passes are forbidden,
  without the same radius or memory claim.

## Why the surviving orders cannot be removed

Divide the designated line into groups with disjoint station supports.
If a White reply leaves the allowed group, Black can switch to a
short forced loss of one of the commitments. Under a strategy that
keeps those commitments every such reply is therefore excluded.
A fork means two unhit goals each have two vacancies, sharing just
one; Black takes the common point, then finishes one goal. A forced
reply is checked by exhibiting an unhit local duty with one vacancy.

**SE.** Divide the line as 3+1+3. In each triple, read from the
outer edge towards the center. The outer cell belongs to a local
corner; the two inner cells are one contact. Whenever the terminal
is **last of its triple**, the other two Black moves in either order
force their respective corner mates off the line. The terminal must
then elicit a payment in that group's support. To see why, number
the triple 0,1,2 in that orientation. The previously protected true
windows [−4,2] and [−8,−2] can be charged to a fork. In each auxiliary
station take a singleton, or the corner member of a two-point contact,
by locally forced replies. For example W/N then C/E charges C. The
checker verifies each move, the fork site and the complete real
windows. The opposite triple uses the reflected argument with disjoint
stations. A reply on either support cannot touch the other triple
or the middle. The middle C always requires a local reply, since
otherwise WCE and WN give a fork. Thus the two independent last-of-three
constraints give exactly 7!/(3·3)=560 orders. The new priority defends
when the terminal arrives after its partner but before the outer cell;
if it arrives first in its contact the basic rule directly blocks it.

**NE.** Divide the line as 1+2+1+2+1. The outer singletons are corner
moves with forced mates; the middle is C again. Each doubleton is
normalized S,E. Either first move forces the reply into W,N,C by a
local axis/corner fork. If the second elicits no payment in this
group, Black can fill the entire P or Q contact of that station:
take W if N was White, otherwise take N. The forced mate is checked
in all cases. On that contact's physical SE line put Q at positions
0,1 and its neighboring P at 2,3. With Q filled use the old window
[−1,5], with P filled use [−2,4]. Charge the two centers and the
remaining exterior singleton. The other contact and its own station's
corner are now a fork. The two groups use disjoint supports, so this
works for all 7! orders.

**Loan audit.** Each SE flank's support is all stations of its two old
windows. Each NE doubleton uses those of its two possible old windows
plus the station displaced by (−2,−1) on A, (2,1) on B, to allow a
guard payment as a possible response (23 total stations including
the two extra ones). The singletons use their own station. The
checker verifies disjointness and works by first deviation. For each
corner move, overestimate all Whites already present by granting
every other group all of its responses, including unrestricted choice
anywhere in its support on the final flank or doubleton payment. Include
the current group's earlier forced payments. In a punishment branch,
even grant the deviating White **anywhere outside** the support. For
each candidate guard, spend one eligible earlier move on it. Even
counting every other eligible White move as reaching the donor,
there are too few for the waiver. This includes the last corner fork
and both orders of the two forced flank openers. A first C or first
noncorner arm cannot trigger a waiver. Therefore no assumed local
force used in the contradiction can be canceled by a late loan.
