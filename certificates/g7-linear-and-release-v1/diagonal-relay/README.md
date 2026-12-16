# Seeded relay: release a hard pair and keep its six literal sevens

Run `python3 -B check.py` (standard library). An old SE pair can be
replaced by two **actual White stones in different stations**. A Black
first touch pays for the second stone instead of a reply in its own
station. The donor can then take two horizontal duties, and an untouched
recipient can take three. This works against arbitrary continuations after
the trigger; Black need not allow it to trigger.

This is a modification of the diagonal W10 232/240 empty-board blocking
construction. It never drops an old seven. **It is not** a new guaranteed
density, a win for White, or a claim that the resulting local bank can be
assumed on an untouched board.

## Exact physical interface

Use the translates of the eight stations in `GROUPS`, by (5,5) and
T=(6,−6). Point names below abbreviate the representatives, not all
their translates. The name is 6((x+y) mod 10)+⌊((x−y) mod 12)/2⌋.
Station O is group 0. Its old pair P is 56=(7,2), 57=(8,1). Put
p(t)=(7+t,2−t); a suffix n adds nT to a coordinate or a station.

All six sevens using P start at p(t) for −5 ≤ t ≤ 0. A White stone
at p(a), −5 ≤ a ≤ −1, and one at p(r), 2 ≤ r ≤ 6, pay them all if
r−a ≤ 7: any such seven avoiding the first starts to its right and
extends through the second. The sites must be actual physical copies.
We only use a=−4 or −5 and r=2 below.

H0, H1 and H6 are the literal horizontal sevens starting at (0,1),
(1,1) and (6,1). These are three distinct old missing classes.
Q={38=(5,1),44=(6,1)} lies in H0 and H1. Point 57 lies in H6,
and 44 lies in all three.

## Optional online rule

Play the verified old independent station strategies unless switching
below. A fresh station has **no** stones of either colour. Use the
following tests just before a Black first hit in a fresh O at 57:

* There must already be White at 58=p(2). Either give White to the
  vacant p(−4)=58₋₁ (propagate), or to p(−5)=57₋₁ in a fresh O₋₁
  (close). If neither is available, keep the old strategy.
* After either gift, O discards P but keeps every other duty and adds
  Q. With Black 57 and **no local White reply** this is still safe.
  The two physical anchors replace P forever. Closing gives the
  recipient all its old duties plus Q; its new White 57 already
  blocks H6. The recipient's initial move was a gift, not another turn.
* If the donor's next local Black move is 56 with no intervening local
  change, White may play 44. Both ends of the old hard pair really are
  Black; all three horizontal sevens are now hit. This is still a safe
  residual. Other continuations use the verified new local game.

A variant on Black 56 instead of 57 may also pay outward and discard
P, but must not assume Q in the donor. The recipient of a closing
gift still gains all three. The validity of each switch uses the exact
local games in the checker; these are not consequences of labelled
orbit counts.

At each White turn there is **one** real placement. An extra White
stone in a station can only delete local targets: the new Black-to-play
residual is safe by monotonicity (simulate ignoring the gift and use a
spare move if its point is requested). If an ordinary station has no
remaining duties or its local response is immaterial, spend the move
at any free site; recheck freshness on subsequent triggers. Thus every
history still protects the old 232 real classes. No remote prediction,
periodic move policy or simultaneous infinite chain is required.

## Reachability and size of the gain

Start in group 2 with Black 46, White 47, Black 34, White 58. Both
responses leave safe old residuals. For any k ≥ 1 take the next k
Black turns at 57ₙ for n=0,−1,…,1−k. Propagate on all but the last;
close on the last. The new White stone gives the next seed, never
occupying that next donor. The final recipient O₋ₖ is fresh.

From this point, **against any further play**, the k donors secure
2k gap copies and the recipient secures three more. The copies are
distinct: the three starts differ and the translated rows differ.
If the next local Black move in each donor is 56 and White takes 44,
there are 3k+3 paid copies and k broken short pairs. These are
conditional copies, not complete classes. The affine reflection
(x,y) ↦ (y+7,x−2) gives the analogous 25/26 and vertical construction;
the checker verifies the duty symmetry. No addition of unrelated
conditional counts is intended.

## Scope of the reserve test

The checker also tests each of the 48 old duties e: at a fresh station,
discard just e, allow a Black first hit in e, spend White's turn
elsewhere and ask whether all other old station duties remain safe.
Only six have any such first hit (in parentheses):

* 56/57, 25/26, 3/4 and 30/31 (either end);
* 36/42/49 (36), 10/16/21 (10).

These six are among the 28 retained short classes in the eight-gap
obstruction. The other 22 of those 28 fail this particular reserve
test. A reserve alone does **not** pay for a displaced seven. The relay
above supplies the actual witnesses for the 56/57 pair, with the
mirror for 25/26. This does not rule out prior gifts, multi-duty
reallocation, or more general coupled strategies elsewhere.
