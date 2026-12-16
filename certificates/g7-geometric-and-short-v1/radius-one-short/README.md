# A 12 × 12 local obstruction to radius-one defense

**Result.** In the empty-plane, pure blocking seven-in-a-row game, Black
can complete a true seven by move **11,943,940** (counting Black moves),
if each White reply must be within Chebyshev distance one of the most
recent Black stone or be a pass. White can use arbitrary information.
Even a full neighborhood does not license a distant move. This is not
an optimal horizon, an unrestricted result, or a win in the strong game
where White can make a line.

The following proof needs **no search**. It uses the anchor payments
and diagonal deadlines of the companion radius-one-plane argument, but
replaces its 25 × 25 case search by two perpendicular rectangles and a
two-point test. Everything needed is repeated here. Optionally run
`python3 -B check.py` to check the small coordinate identities.

## 1. The block problem

In coarse coordinates call (i,j) an anchor, at physical point (2i,2j).
Between anchors write H(i,j), V(i,j), D(i,j) for physical points
(2i+1,2j), (2i,2j+1), (2i+1,2j+1) respectively. While Black plays
anchors only, no anchor can be preempted. A White H or V can only be
paid for by the reply to one of its two endpoint anchors; a White D
only by one of its four corner anchors.

Call a 12 × 12 anchor square **perfect** if, after all its anchors
are played, every internal segment of four consecutive anchors along
an axis or diagonal has **exactly one** White midpoint among its three
gaps. There is an adaptive order inside a fresh block that precludes
perfection or gives Black a four-move finish during the process.
Only internal segments and moves are needed. A missed segment, as
opposed to a duplicated payment, will be cashed in at the end.

A perfect continuation forces each row's H pattern to be a single
residue h_j of i mod 3 (subtract consecutive triple sums); each
column's V has a residue v_i of j mod 3. The 11 × 11 D array has
periods (3,3) and (3,−3) wherever both endpoints exist, by the same
argument. It thus has periods (6,0) and (0,6): choose an intermediate
point three steps toward the side with room. All diagonal triples
modulo six are realized inside the array. On each parity e of i+j,
write i=u+v+e, j=u−v. The resulting 3 × 3 table modulo 3 in u,v has
one mark per row and column. Each permutation of three residues is
affine of slope ±1. So, independently on each parity, a D is White
either at one residue of i (vertical type), or at one residue of j
(horizontal type).

**Readout.** In local anchor coordinates 0 through 11 play i≤1 or j≤1
first. This fixes D(i,0), D(0,j) for 0≤i,j<6: all possible payers have
moved. On each parity exactly one of these two samples of length three
has one mark, giving the type and residue; the other has zero or three.
If observations ever rule out perfection, play the remaining anchors
of the block in any order. Otherwise make predictions conditional on
perfection, checking the actual board before any finishing move.

## 2. Deadlines and the two-anchor test

For a predicted White D, take two adjacent corners of its square.
Play them and the two further anchors from each **directly away from D**
along its diagonal, before either of the opposite corners. Test now.
Each diagonal then has three Black anchors, its two previous gaps,
the gap D and a missing anchor. In a perfect continuation the four
previous gaps must all be empty now, as D is predicted White. If one
is White, perfection is already impossible. If D and all four are
empty, Black takes D, then whichever missing anchor survives the
White reply, then its two preceding gaps. The gaps are at least two
from D, at least three from that missing anchor, and two apart, so
this wins in four Black moves. Therefore in a perfect nonwinning
continuation D has already been paid by one of the first two corners.

For any set T of anchors count every predicted White H or V with both
endpoints in T and every predicted White D with all four corners in T.
Also count any **other** predicted White D with a deadline using two
early corners from T. Supporting anchors need not belong to T. If
the deadlines can be tested together then this total cannot exceed
|T|: every counted point needs a separate reply to a move of T.

In particular suppose V(i,j) and **both** D(i−1,j), D(i,j) are
predicted White. Take T={(i,j),(i,j+1)}. The two D deadlines work
together: late corners are at x=i±1 on these two rows, backing anchors
at x=i±1 or i±2 strictly above or below them. Play all supporting
anchors and T before the four late corners. This demands three
payments from two moves. The transposed test works for H.

## 3. Both parity types vertical (transpose if both horizontal)

If the same residue is selected, choose i in {3,4,5} of that residue
and T the seven anchors on that column from row 2 through 8. Each of
the six D(i,j) for 2≤j≤7 has a deadline with its left side early.
All backing anchors are to the left, all late corners to the right;
play the backing anchors and T before the latter. Two internal V
payments are required, so the bill is eight.

If the residues differ, choose i in {3,4,5} with i−1 and i representing
the two residues. For exactly one parity of j both D(i−1,j), D(i,j)
are marked. Play (i,2) to read V(i,0) and V(i,1), hence v_i.
There is a j from 3 through 8 with that parity and j ≡ v_i mod 3.
Use the two-anchor test. All backing anchors fit: the vertical range
is j−2 through j+3, the horizontal i−2 through i+2. All late corners
are fresh.

## 4. Mixed parity types

Write a,b in {3,4,5} for the vertical and horizontal residues.
In the five columns i=a,…,a+4 read just whether v_i ≡ b, and in the
five rows j=b,…,b+4 just whether h_j ≡ a. This can be done **before**
touching the square [a−1,a+5] × [b−1,b+5]: sample V(i,s(b)) and
H(s(a),j) by playing all their endpoints, where
s(3)=9, s(4)=1, s(5)=2. Congruences below are modulo three.

* If v_i ≡ b for i−a in {0,1,3,4}, exactly one of i−1,i is ≡ a.
  Choose j=b or b+3 so that D on that column uses the vertical rule.
  The other adjacent D uses the horizontal rule and is also marked.
  Use the two-anchor test. Transpose for h_j ≡ a and
  j−b in {0,1,3,4}.
* Otherwise let u=[h_(b+2) ≡ a] and v=[v_(a+2) ≡ b].
  Consider T = [a,a+4] × [b+1,b+3], fifteen anchors. In the 4 × 4
  array of D indices [a,a+3] × [b,b+3] exactly **eight** are marked:
  two in each of the two vertical-rule columns a,a+3, and two in
  each of the two horizontal-rule rows b,b+3, with no double counting
  since the parity classes differ. The inner two D rows have all
  corners in T. For the outer two D rows use deadlines with the side
  in T early: all backing anchors lie in the three rows of T, all
  late corners in the two exterior rows. These tests are simultaneous.
  The internal H bill is 3+u (four consecutive gaps per row);
  the internal V bill is 5−v (two consecutive gaps per column).
  Total: **16+u−v**.
* Transposing the rectangle about its center gives
  [a+1,a+3] × [b,b+4] with total **16+v−u** by the same reasoning.
  Choose **one** rectangle with bill at least 16, using only the
  samples already read. No payments from different plays are added.

In every mixed test the early corners in T and the late corners are
inside the untouched square. Backing anchors fit in
[a−2,a+6] × [b−2,b+6], within the block. Backing anchors played during
readout need not be played again. This proves the block assertion.

## 5. Global count

Play an n × n anchor square, n=3456, in 288² disjoint blocks of side
12, each as above. If a four-anchor segment has no White midpoint
afterwards, Black takes its three midpoint gaps in any order, since
they are pairwise at distance at least two. So assume all segments
are hit. Give axial segments weight one and diagonal segments weight
one half. Their total weight is

    2n(n−3)+(n−3)² = 3n²−12n+9.

Every White point contributes at most three units (H or V on one
line, D on two diagonals), so at most 24n−18 = 82,926 segments can
have multiple hits. But the 82,944 disjoint blocks must each contain
such a segment if no deadline finish occurred. Thus Black wins by
move n²+4.
