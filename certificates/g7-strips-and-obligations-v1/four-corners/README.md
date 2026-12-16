# Either diagonal, either end: four arbitrary choices still cannot beat 31/32

Place crosses centered at all lattice points (x,y) with x−2y divisible
by 5. Each consists of its center C and the neighbors W,S,N,E. The five
offsets have distinct residues, so the crosses partition the plane.

Black starts, one stone each, White only blocks. Assume a strategy from
empty guarantees WCE, SCN and **one** of WN, SE, NE, WS on each cross.
The choice can be different at every station, with no period. It must
be a guarantee on all histories, not an adaptive choice after the play.
Take any witness if more than one works. There is no assumption on
where White moves or which cross takes responsibility for a real seven.

**At most 271/280 ≈ 96.786%** of all real seven starts, counted over four
directions, can be guaranteed in upper square density. This is strictly
below 31/32. The previously constructed 29/30 is still a lower bound;
this argument does not assert sharpness or address strategies without
these three guarantees. All stations have prescribed local ES sum 1/2.

## Six critical windows per station

Work in **physical coordinates**. Translate everything below by every
center. Let

    X=(0,0), Y=(1,3), U=(5,5), V=(6,8).

L, R and J are NE sevens from W of X shifted by −2, −1 and +1 steps
along (1,1), respectively. They start on E,C,N of some cross, so these
three start sets are disjoint. L and R have two full two-point contacts
WN of X and SE of Y. J has SE of Y and WN of U, plus N of X, S of V
and one center. Clockwise rotation gives the three SE windows.
A window is **exposed** if neither of its two full contacts equals
the corresponding station's chosen pair. Singletons are not full contacts.

**Local forcing.** For an exposed window, Black can occupy all singletons
and all but one point of each full contact without giving White a free
turn. For example, when WN is the chosen pair, playing W forces N; E
then forces C. Play prefixes and rotate as appropriate. A failure to
answer any threat loses a prescribed short duty on the next turn.

A station cannot meet *guaranteed exposed* windows at a full contact in
both directions. Indeed, whichever of the six incident windows in one
direction and six in the other are selected, Black charges the contacts
simultaneously. The two residual pairs share exactly one vacancy; Black
takes it and forks two different completions. Thus give every station a
**mode**, the one possible direction of its protected exposed full
contacts, choosing arbitrarily if there are none.

Two further conflicts involve just one slope. When J and L are both
exposed, they cannot both be guaranteed if X's chosen pair is not WS.
Similarly J and the R at U cannot coexist if exposed and V's chosen
pair is not NE. In the first case, for instance, the partial N of X
can be charged while its W remains free. The shared SE of Y supplies
the common vacancy.

`python3 -B check.py` verifies all 36 mixed and two same-slope patterns
by splitting the literal sevens into actual physical crosses. At each
station it checks every permitted local choice independently and finds
a forced prefix leaving one vacancy in each full contact, none on the
required singleton pieces, and the same vacancy on the one shared full
station. Such prefixes concatenate since all their physical boards are
disjoint. No two unrelated attacks have to occur in one game.

## Counting without charging a window twice

In the ordered four-station shape (X,Y,U,V) count this cost:

* Add two if L,R are exposed and X,Y are not both in NE mode. Neither
  can be guaranteed.
* Add one if J is exposed and Y,U are not both in NE mode. Otherwise,
  if J is exposed, add one **once** if there is a same-slope conflict
  above with L at X or R at U, and the corresponding L,R pair is exposed
  and both its stations are in NE mode.

The last unit is paid by a missing J or its conflicting missing neighbor.
An L can pay only the J of its own translate; an R at U can pay only
the J translated from U−(5,5). Neither was charged in the first step.
So the cost summed over all station translates is at most the number
of missing NE sevens, up to square boundary terms. The same proof works
in each rotated frame. Any fixed physical slope is counted twice among
four frames, including its reverse (reverse the seven and shift its start).

## Integer certificate

A station code 0,1,2,3 means WN,SE,NE,WS respectively, with mode on the
*other* slope from the chosen pair. Add 4 if mode matches the pair's
slope. Modes and pairs are rotated together. Let shape 0 be (X,Y,U,V)
and shape 1 be the square ((0,0),(1,3),(4,2),(3,−1)).
For each assignment let Q be the sum of its table entries in
`dual.txt`. A row `shape i` with eight integers charges site i according to
its code; `shape i j` with 64 integers charges ordered sites i,j by the
two codes, row major. The checker verifies the two pointwise inequalities

    Q(shape 0) ≤ 2352 × cost − 756
    Q(shape 1) ≤ 0

for all 2 × 8⁴ assignments. It also verifies cancellation: group site
entries by rotation, and pair entries by actual displacement and codes,
up to joint clockwise rotation and exchanging both endpoints. In each
class the coefficients sum to zero. Thus summed over every translate
and averaged over four frames, the two Q tables cancel. Each member of a
class has the same averaged occurrence count; arbitrary colorings need
not themselves have any symmetry.

Hence cost averaged over rotations is at least 756/2352 = 9/28 per
station. Accounting for both slopes gives ≥9/14 missing sevens per
station out of 5 × 4 = 20 starts, yielding 1 − (9/14)/20 = 271/280.
All windows and charges have bounded range. For a square of side N the
unmatched boundary terms are O(N); division by area and taking limsup
requires no periodicity or limiting frequencies. The search that found
the tables is not needed to check them.
