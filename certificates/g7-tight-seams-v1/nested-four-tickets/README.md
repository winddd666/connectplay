# Three nested cuts have sharp worst-case ticket number four

For a dedicated seam of three nested crossings, a finite complementary
monotone certificate, if it exists, always compresses to **four** tickets.
The proof closes a finite list of 31 score games under the possible
successor relations; it is not an extrapolation from small ticket counts.
Three consecutive literal horizontal sevens can require all four.

This counts virtual points in the protocol below. It is not a lower
bound on physical handoffs, a statement about all online defense, or a
new empty-board coverage percentage.

## From crossings to a ticket score

Pure blocking, Black first. Two stations have fixed local duties:
subsets that may not be filled by Black. The crossings are the unions
of A_i on the left and B_(4-i) on the right, i=1,2,3; each side's
three real arms increase by inclusion. Add a finite pool of virtual
points (tickets), one copy per side, and any extra local forbidden
Black subsets. Both local games must be White. Whenever one crossing
is filled, every complementary full coloring of the ticket copies must
violate a local duty. Other duties unrelated to this seam may be
arbitrary but must not depend on this pool.

This suffices for actual play. Mirror a ticket reply as Black on the
other copy and continue until a real reply or pass. Each hop consumes
one ticket. Even before a reply a full Black crossing is impossible:
finish the tickets on scratch paper, starting on the side owing a reply.
Follow the local policy. If it plays real or passes, also grant any
unused ticket as extra White, and mirror that ticket. This produces
a complementary completion with no violation, a contradiction.

Evaluate the left predicate with exactly A_i black among the real points
and X the set of black tickets. It is nondecreasing in both i and X.
Its three values sum to a score f(X) in {0,1,2,3}. A score of 1 forbids
the largest arm, 2 the two largest and 3 all three. Keeping just these
conditional duties and the original internal ones weakens the left
game by monotonicity. On the right we need only the dual score

    f*(X) = 3 - f(complement X).

Indeed the right predicate must already prohibit each matching arm
when the left fails to do so. These dual scores suffice. This also
handles arbitrary mixed predicates, not just prescribed arm gates.

## A comparison that is safe under play

A ticket tree has Black children b(G) and White children w(G), the
restrictions obtained by respectively taking any free ticket Black
or White. At exhaustion it is an atom labelled by its score. For the
finite check we also admit artificial trees with both child sets
nonempty at each non-atom. Define L,R as the scores optimal Black
can get with Black, respectively White, moving first on the tickets
alone. On an atom both equal the label; otherwise L=max R(black child),
R=min L(white child).

Say G >= H if L and R of G are no smaller than those of H and:

1. Every White child a of G satisfies one of:
   a >= H; a >= some White child of H; some Black child of a >= H.
2. Every Black child c of H satisfies one of:
   G >= c; some Black child of G >= c; G >= some White child of c.

This recursion decreases total height. Dualizing scores and swapping
moves reverses the relation, directly by induction.

A Black attack with score H can be played with G instead. Match all
external moves. A White ticket move in G can be counted as a pass,
matched by a White ticket move in H, or immediately answered inside G
while simulated White still owes a move (rule 1). For a simulated Black
ticket move in H use rule 2 in the opposite order of boards: pass on G,
play the matching move, or let simulated White spend a ticket in H
while actual Black still owes a move. Internal exchanges strictly consume
tickets. At a simulated win from a filled real arm the required score
is at most the current R(H), by monotonicity. Black can finish the pool
on G even with White to move, since R(G) >= R(H) and L(G) >= R(G).
Only genuine monotone trees are used for play. Allowing passes is
harmless: on a required move take an extra free point of one's color,
ignore it in the simulation, and replace a later request for it by
another spare. Extra points cannot hurt their owner.

Thus mutually comparable (equivalent) trees are interchangeable. More
generally a certificate with G stays valid after reducing to H if
G >= H and G* >= H*; otherwise the attack simulation contradicts its
local safety.

### Why reduction by classes is valid

* Reflexivity follows by induction. For transitivity let G >= H >= K.
  The score inequalities compose. Consider a White child a of G.
  Its direct or internal answer against H works against K by induction
  on total height. Otherwise a >= d for a White child d of H. If d >= K
  or d >= a White child of K, compose by the same induction. Otherwise
  some Black child e of d satisfies e >= K. Apply a >= d to that e:
  a >= e or a Black child of a >= e suffices by induction. The remaining
  case is a >= d' for a White child d' of e. Repeat with (e,d') in
  place of (H,d); the middle tree strictly descends. This proves the
  White condition; duality gives the Black one.
* Replacing a child by an equivalent one preserves equivalence of roots:
  match that move directly in both directions, with equal scores.
  Likewise discard a Black child dominated by another Black child or a
  White child dominating another White child. The remaining nonempty
  sets are antichains of classes. This argument works on artificial
  trees and does not assert that the pruned options form a Boolean cube.
* For a genuine monotone ticket tree each Black child dominates its
  root and the root dominates each White child. Fixing a ticket Black
  only helps: match moves on other tickets by the same ticket and
  induct on free tickets; the already fixed move can be skipped.
  The score inequalities follow by the same copying strategy (replace
  a pass by a free extra move). Duality gives the other direction.
  Similarly L >= R, by Black taking an extra first move.

## Exhaustive finite closure

Run `python3 -B check.py` (standard library). Digits list scores in order
of increasing mask of Black tickets, least significant bit first in the
mask. Start with every monotone score on three tickets, together with

    0000000000132233   0000000001222333

and their duals on four tickets. The program checks monotonicity and
retains 31 inequivalent representatives, including all atoms up to
equivalence. Each is an actual score using at most four tickets.

Induct on the original number of free tickets. Replace its child trees
by representatives and prune as above. There are 61 nonempty antichains
(31 singletons, 29 pairs, one triple). Among ordered pairs of antichains,
1,282 have every Black child dominating every White child. Form each
candidate root; 448 satisfy L >= R and all child-to-root inequalities.
These necessary tests never discard a genuine reduced root. Each of the
448 is equivalent to a representative by direct recursion. This closes
the induction for any finite pool; use duality on the opposite side.

## A four-ticket lower witness on one physical line

All indicated coordinates are x at y=0. Left local numbers 0..5 have
coordinates 2,1,0,-1,-2,-3; right numbers 0..3 have coordinates
6,7,8,9. Require the following internal subsets (digits are local IDs):

    left   23  025  145  0134
    right  123

Each is collinear within a seven. Pair each of x=3,4,5 with its private
point one row above, assigned to the left. Select the true seven-windows
starting at x=2,1,0. After removing pads the two increasing arm lists
are both 0, 01, 012. White can always pair the pads, and conversely
Black can charge all pads first, forcing every private mate even in
the local games. Restricting arbitrary predicates to that charged
position justifies the same score reduction. We require these short
internal duties, not merely the three physical sevens alone.

The first four-ticket score above and its dual work. For the lower
bound the checker uses direct occupied-point minimax with White pass
and **no tree comparison**. All labelled score possibilities are tested.

| tickets | scores | left White | right White on dual | joint |
|---:|---:|---:|---:|---:|
| 0 | 4 | 1 | 3 | 0 |
| 1 | 10 | 2 | 8 | 0 |
| 2 | 50 | 8 | 42 | 0 |
| 3 | 887 | 112 | 775 | 0 |

The separate marginal counts do not certify any joint success.

## Relation to ordered-outcome games

The number 31 is known, not a claim of novelty. See Peter Selinger,
[On the combinatorial value of Hex positions](https://arxiv.org/abs/2101.06694),
Fig. 9, for passable games over a four-element chain. See also
[Demer, Selinger and Wang](https://arxiv.org/abs/2111.10351) on
realizing passable games by monotone set coloring, and
[Demer and Selinger](https://arxiv.org/abs/2203.13971) on infinitely
many values for five ordered outcomes. The check here is self-contained:
it gives the four-ticket bound and a matching example with actual
seven-windows under the stated local duties. The five-outcome result
alone does not imply unbounded ticket requirements for four real cuts.
