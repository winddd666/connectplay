# Two overlapping sevens: an exact nine-state interface

Black claims one free point per turn, starting from empty. White claims
one, trying to prevent Black from ever filling a target. This is the pure
blocking game. White can see the whole history and reply anywhere.

Cut a finite game into disjoint boards with arbitrary internal targets.
Suppose exactly two targets cross the cut, of the form

    L ∪ V,   U ∪ K,        U ⊆ L on the left,  V ⊆ K on the right.

Call U,V short and L,K long. Adjacent real sevens split 4+3 and 3+4 are
the main case. No disjointness is required between a contact and its own
board's internal targets. **Nine live types, plus local failure, are
necessary and sufficient for exact substitution against every partner
of this form.** No preassigned owner, payment convention or restriction
on the order of play is used in the necessity proof.

There is exactly one extra compatible pair of live types, up to reflection,
beyond fixed hard duties and ordinary two-ended transfers. It depends on
what a station can safely do while the other station is still untouched.
A 14-point example with two real seven-windows appears below. This is a
local composition theorem, not a new full-plane density or a solution to
seven-in-a-row.

## A one-target fact

At Black's turn write F for the residual local hard targets. Delete targets
already hit by White and remove Black points from the rest. A blocked
contact is omitted from any local test; an unblocked but already filled
contact is the empty set, not omitted. Write H(T) if F plus T is defensible
and S(T) if F plus T with **one fresh private point appended to T**
is defensible. Black may play that private point. H implies S.

For one crossing target, its two contacts can be joined exactly when
both boards are individually defensible and at least one H or both S
hold. Here is a short proof (also see the single-bridge note).

* For H, let that board handle the target. For two S, simulate the
  private games. A local recommendation to take the private point
  pays by putting White on the other contact, if not already blocked.
  By the reply to the first Black filling of either contact its private
  point must have been paid, or Black could win next. Thus there is
  always room when payment is needed. Play into a bar only in response
  to a Black move there, apart from incoming gifts, which need not be
  recorded. Already White recommendations can use an arbitrary spare.
* If neither H and one contact T fails S, Black can fill T while pinning
  every White reply, including the last, or win on F. In the private
  game Black can postpone taking the private point until it wins:
  when some x of T remains free, play x instead and exchange its label
  with the private point thereafter. The augmented target is unchanged
  and others are unchanged or smaller. If T is blocked the private
  point is irrelevant. Treat a first outside White reply as taking
  the private point: Black must then win on F. Otherwise on reaching
  the private winning move, stop; T is already full. The other board
  is fresh and fails H. A contact already full needs no charging moves.

An irrelevant White pass is harmless in all these arguments: it can
be simulated by an extra local White point in the direction of a
Black attack. Conversely a White spare move only helps White. All
local tests below begin at a Black turn.

## Coarse profiles

Classify one side (F,U,L), or symmetrically (F,V,K). If F itself fails
return B. Otherwise use the following table. A dash in the last column
means the simultaneous test is immaterial. The simultaneous test uses
the same game, not two separately winning tables.

    type   S(L)   H(L)   S(U)   H(U)   F plus L and U∪{p}
      0      no     no     no     no             -
      1     yes     no     no     no             -
      2     yes    yes     no     no             -
      3     yes     no    yes     no             -
      X     yes    yes    yes     no            no
      4     yes    yes    yes     no           yes
      5     yes    yes    yes    yes             -

Containment and H implying S make this exhaustive. These definitions
also cover residual positions: White hitting U blocks both contacts;
White only in L outside U blocks L alone. Types 1 and X necessarily
have both contacts unblocked. A type X short contact cannot be empty.

Except for **1 versus X**, the answer follows immediately:

* B always loses. A 5 suffices against every live partner. A 0 requires
  a 5 even for the window using its long side.
* A 1 requires the other side both to hard-guard its long contact and
  at least soft-guard its short contact, by the separate one-window
  tests. A 4 provides these simultaneously: use H on its long and a
  two-ended transfer between its short and the 1's long.
* Among 2,3,X,4 either both can hard-guard their longs or both can
  soft-guard their shorts. A single transfer on the two short contacts
  then protects both targets. The only exception here is 2 versus 3,
  which fails the window using the 2's short and the 3's long.

The two individual tests at X are not a simultaneous test. Nor is a
simultaneous hard/soft allocation necessary.

## Which side can move first?

Refine 1 and X into minus and plus. Call an empty unblocked short a
minus in these types. Otherwise apply the following local recursion
independently on each side. For **every** possible next relevant Black
move x on that side, require one of:

1. After x, with **no** White reply there, the internal game alone is
   still defensible at the next Black turn.
2. Some local White reply leaves the listed type at the next Black turn:
   * from 1: 2,3,X,4,5, or recursively 1+;
   * from X: 4,5, or recursively X+.

If all x pass, give the plus sign; otherwise minus. Only the recursive
entry of the same coarse type needs further refinement. Each recursion
consumes free cells. Moves irrelevant to the local game and both contacts
can be ignored. They would pass item 1.

**Claim.** The unresolved pair wins for White precisely at (1+,X+).

First, if the 1's short is empty, the X's long is already compulsory.
After adding it as a hard target to the X-side game, the other remaining
crossing is the 1's long joined to the X's short. The former fails H
and the latter now fails S by the defining X test. The one-target fact
gives a loss. This explains the empty-short convention even if the
long contact has several extra cells.

Otherwise both short contacts are live and nonempty. An attack on one
board cannot complete either crossing immediately. In item 1, White
can simply take **any free point of the other short**, cancelling both
targets. Both internal games are safe. In item 2 the other side has not
been touched. Either the pair now has a settled winning coarse profile,
or it is again the unresolved pair with two plus signs on fewer cells.
Induction proves sufficiency.

Conversely, Black attacks a minus side using a move failing both items.
Since item 1 failed, any White reply outside this board loses on its
internal targets alone. Every local reply goes to a settled losing
pair or leaves that same side minus in the unresolved pair. Induction
proves necessity. This is why conditioning on whether a local reply
is forced is enough; no fixed owner is being assumed.

## Full table, sharp size and elimination

A plus in the body means a joint White defense. The row and column
labels refer to the two independently computed local types.

          0 1- 1+  2  3 X- X+  4  5
     0    -  -  -  -  -  -  -  -  +
     1-   -  -  -  -  -  -  -  +  +
     1+   -  -  -  -  -  -  +  +  +
     2    -  -  -  +  -  +  +  +  +
     3    -  -  -  -  +  +  +  +  +
     X-   -  -  -  +  +  +  +  +  +
     X+   -  -  +  +  +  +  +  +  +
     4    -  +  +  +  +  +  +  +  +
     5    +  +  +  +  +  +  +  +  +

All nine occur on at most five points. The checker lists representatives
and independently solves their 81 ordered joins by ordinary minimax.
All rows differ, so a single exact type sent to an arbitrary partner
cannot merge any two. B would have an all-negative row. If desired,
refinement of a 1 can instead be tested by a direct join to the two-cell
X+ representative; refinement of X by a join to the four-cell 1+
representative. This follows from the proved table.

All representatives have a long contact one cell longer than the short,
with short size one or two. Enlarge each short to three by adding fresh
padding points to both contacts, each with its own new hard pair to a
private mate. This preserves the type against all partners: White can
pair off padding, while Black can first charge every padding point,
forcing White to take each mate. The contacts can now be put on adjacent
real horizontal 4+3 and 3+4 sevens. The internal obligations of the
general representatives are arbitrary local subsets.

Since the other board may be the *entire remainder* of a calculation,
a branch attached by such a cut can be replaced by the corresponding
representative before processing the next cut. On a finite tree of
stations connected by single targets or reverse-nested pairs this gives
exact leaf elimination, using the one-target fact for single edges.
Other contacts at one station may overlap each other arbitrarily. No
claim of exactness is made for reducing one edge of a cycle while
ignoring another crossing of the same cut.

On a countable tree with finite stations the criterion is that every
finite subtree passes (including isolated stations). Here is a compactness
argument not requiring a common choice of finite winning strategies.
Use one symbolic White reply per finite sequence of distinct Black
points. For every such sequence ending with Black having filled a
target, require that some **earlier** reply was a later Black point of
the sequence, making the play impossible. This is a finite disjunction
of equalities. Any finite list of constraints is feasible by defending
the finitely many involved targets in a finite subtree, ignoring
external Black plays or using spare replies. For the first n constraints
take such assignments, then pass to a diagonal subsequence on which
each reply is eventually constant or escapes every finite set (in
which case use a pass). Each finite disjunction is preserved. Realize
a pass or an occupied recommendation by any free spare, which cannot
invalidate any previously impossible Black sequence. This proves
existence of a defense, not a uniform running-time guarantee.

## A real 14-point switch

Use horizontal seven-windows starting at (-3,0) and (-2,0).
The eight collinear points in order are

    a    u    P1    P2    P3    P4    v    b .

Let c=(-2,1), d=(-2,2). Each Pi has a hard pair with the point one
unit above it. Also require the pair ac and triple ucd, both collinear.
The left board has a,u,P1,P2 and their auxiliary points; the right
has P3,P4,v,b and its mates. The left is 1+, the right X+.

Answer a padding point or its mate by pairing. On the first move among
the other six points apply this rule, then pair as shown; free points
can be ignored or used as spare moves.

    Black     White     remaining pairs
      a         c              uv
      c         a              ud, vb
      d         c              uv
      u         a              cd, vb
      v         u              ac
      b         u              ac

There is no global fixed pairing: the padding pairs and ac are forced,
then ucd requires ud, leaving the first seven without a pair. There
is also no fixed assignment of these two windows to hard owners or
two-ended private-cell transfers. The left short fails S, so the right
would have to hard-guard its long. The left long fails H, so the other
window simultaneously needs at least a soft right short, impossible
at X. This example uses genuine seven-windows **plus local obligations**;
it is not a claim about unconstrained empty-board G7.

## Reproduction

Run `python3 -B check.py` with the standard library. It checks the
physical example, all representatives, 263,175 unordered direct joins
of labeled small contexts on up to four points per side, and 243,810
direct joins of five-cell contexts against representatives. The latter
enumerations use all defensible antichains with nested initial-segment
contacts, including empty or equal contacts. The proof does not depend
on these finite regressions.
