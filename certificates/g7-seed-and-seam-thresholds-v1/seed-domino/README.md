# One direct family suffices for the 1/35 seed lower bound

**A conditional necessity result for pre-seeded blocking.** No pulse,
payment list, independence, response radius or assignment of all windows
is assumed. Keep only the three local duties of each ordinary cross, the
two pairs at a seeded cross, and a direct witness for **one** family of
NE sevens. Any strategy stopping every actual seven then needs at least
one pre-white point per 35 board sites, in lower square density. The
construction in `one-thirtyfive` attains it. This is not a lower bound
for arbitrary strategies on a seeded or an empty board.

Use **station** coordinates (i,j) everywhere below. The center of a cross
is (2i−j,i+2j) on the physical board; W,S,N,E are unit arms. Black plays
first, one stone each, White blocks. The labels are fixed before play,
need not be periodic, and impose guarantees across all histories:

    A   WCE, SCN, WN
    B   WCE, SCN, SE
    Z   C initially White, and WS, NE

Only Z centers are pre-white. A word means Black never takes all its
points. Write a,b,z for the three indicator functions on a row. Assume

    (J)     b_i + z_(i+1) + a_(i+2) ≥ 1.

Indeed the NE seven starting at N of (i−1,j−1) contains SE of (i,j),
the center of (i+1,j), and WN of (i+2,j), plus two single arms.
This is the only nonlocal witness requirement. In particular **no**
such requirement is imposed on the SE sevens. For the attaining pattern
take the type from `ZBABABA` indexed by (i+2j) mod 7; it satisfies (J).

## Three local implications from actual sevens

Put the origin at an arbitrary station, d=(1,0), v=(0,1).
A half-turn interchanges A and B, fixes Z and reverses both axes.

1. A B at the origin requires a Z at v or at d−tv for t=1,2,3.
2. Suppose the origin and d+v have types (Z,A) or (B,Z).
   Then −d or 2d+v must be Z.
3. For types (B,A), if neither −d nor 2d+v is Z, then **both** sets
   {v,2v} and {−v,−2v} must contain a Z.

These are not assumptions on which station protects a window.
Run `python3 -B check.py`. For each forbidden pattern it takes one or
two literal sevens, enumerates **all** remaining types on their
crosses and replays a forced script. A deviation loses a local duty on
Black's next move. Otherwise one unhit seven has just one vacancy, or
two have residual pairs with one common point. Black takes the common
point and finishes the fork. There are 144+12+12+432+432 tests, using at
most 19 Black moves.

For example, for (3) use the NE seven from W of the origin shifted back
two NE steps. Its exposed contact there is WN. Cross it by the SE seven
from E of (−1,3) or (−1,1), giving NE or WS at the origin. In the first
case Black E and W force White S and C, leaving N as the common point.
In the second Black S and N force E and C, leaving W.

## Rows and the accounts

It suffices to count in a translation-invariant distribution on fields
satisfying the local implications and (J). Otherwise take larger and
larger physical squares with too few seeds, choose a station uniformly
among their centers and translate it to the origin. Pass to a diagonal
subsequence of finite-pattern frequencies. Consistency gives a field
law, invariant since a fixed translation changes a vanishing fraction
of the box. The forbidden local patterns remain absent. No limit of
strategies is asserted.

Along a row h_i=a_i+a_(i+1)+z_i obeys
h_i−h_(i+1)=1−b_i−a_(i+2)−z_(i+1) ≤ 0. Under the invariant law the two
sides of a step have the same expectation, so almost surely all steps
are equalities. Thus each row is entirely B (h=0), entirely A (h=2),
or a concatenation of **BA dominoes** and single Z sites (h=1).
All assertions below apply simultaneously by countability.

Each Z gets two accounts of capacity 3, one paying down and one up.
For a BA domino beginning at x, let

    L_t = x+tv,        R_t = x+d−tv,        t=1,2,3.

By (1) and its rotation either L_1 or R_1 is Z, or there is a Z on
each of the two sides at distance 2 or 3. In the first case pay 2
from an available short position (break ties in either fixed order).
Otherwise pay 1 from the nearest available long position on **each**
side. An L pays down; an R pays up.

### Uniform rows

A run of all-A rows has length at most 4 by applying (1) rotated to
its second row. If it has four rows then the row just above it is
all Z, also by that test. If the row just below the run is all Z,
charge each of its upward accounts one unit per row of the first
three present. In the four-row case the fourth row is paid for by
the all-Z row above, one per downward account.

If the row just below is not all Z, the run is a singleton with an
all-Z row above; charge that row downward instead. Here is why. A Z
below an all-A row would force its immediate left neighbor to be Z
by (2). Under horizontal stationarity a one-way change has probability
zero (apply equality of expectations to the indicator of a Z just
below an all-A row). Thus below there are no Z. The row is all B or
alternating BA. For each such B, implication (3) requires a Z two
rows above it. A row with Z at every other position must be entirely Z:
the remaining isolated positions cannot be BA dominoes. This proves
the claim. Use the half-turn for uniform B runs.

## Repairing all overloads

In each account distances 1,2,3 use at most 2,1,1 units. At any one
distance a uniform row and a domino row are mutually exclusive.
An account above 3 must be paying **three real dominoes**: the short
slot must be a domino, and a long payment to a uniform run would
require the adjacent row to be in that run too.

Translate a downward overload to a seed at (0,0). Dominoes start in
column 0 at rows −1,−2,−3. The last two have no short payment, so
(1,−4) is not Z. The domino at −2 must use R_3=(1,−5) and that at −3
uses the same seed as R_2, by nearest choice.

* **Three rows.** If there is no such domino at −4, the upward account
  at (1,−5) paid the two long units but no short domino. Donate its
  spare unit. If it paid one to a uniform row, the row at −5 must be
  entirely Z. Use instead the upward account at (0,−5): its long slots
  could only go to dominoes in column −1 at −3 and −2, impossible next
  to the actual dominoes in column 0.
* **Four rows.** If there is a fourth domino, it uses the short R_1 at
  (1,−5), since (0,−3) is B. Thus **two opposite debts** of one unit
  each belong to this run. Five consecutive such dominoes are impossible:
  the second from the bottom would have no seed in (1).

Translate a four-run to rows 0,1,2,3 in column 0. For each j=0,1,2
implication (3) gives a Z at

    D_j=(−1,j)    or    E_j=(2,j+1).

Indeed the pair in (3) is B at (0,j), A at (1,j+1), and at least one
of the two vertical doublets is all B. If D_2 is Z, its downward
account has both first slots unused: starts in column −1 at rows 1
and 0 conflict with the four-run. It can donate 2. Likewise E_0 can
donate 2 upward. If neither is Z, D_0 and E_2 are Z. Take a middle
witness D_1 or E_1. For D_1 the short slot is again unused; its
distance-two slot cannot be used because D_0 already offers a short
payment. The rotated argument works at E_1 with E_2. These witnesses
are not on all-Z rows and pay nothing to uniform runs.

### Why funds cannot be spent twice

Use the half-turn for an upward overload, counting each four-run only
once. A three-run's ordinary donor paid **both** long slots; its
overloaded opposite is fixed at displacement (−1,5) or its negative.
A four-run donor has at most one occupied long slot. Its side and site
fix a unique vertical pair of neighboring dominoes just to the right
(down account) or left (up account), hence a unique four-run. A
three-run's substitute donor lies on an all-Z row and has no occupied
long slot, so is neither kind; the translation back to its debtor is
unique. Choose the first available witness in a fixed order if several
are possible. All borrowing is over bounded offsets.

Every nonseed now costs exactly one unit, paid within the six-unit
budget per seed. Taking expectations (or cancelling transfers except
at a box boundary) gives 1−Pr(Z) ≤ 6 Pr(Z). The five-point crosses
partition the plane, giving the claimed 1/35 bound.
