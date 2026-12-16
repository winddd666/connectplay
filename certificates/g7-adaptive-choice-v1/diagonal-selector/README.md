# Live selectors and an alternating two-signal rail

Run `python3 -B check.py` (standard library). Model: Black claims one
empty point and tries to fill a target; White blocks, one stone per
reply. Idle replies can be replaced by extra White stones, simulating
irrelevant future moves on already paid points if needed.

There are two different statements.

1. **Unseeded contextual equivalence.** One shared ring implements k live,
   independently selectable pairs. This is not a count of matching
   arms in isolation. The rest of the game can move first and interleave.
2. **A physical conditional gain.** A single White deposit on every
   other seam suffices for both services of the diagonal W10 rail,
   irrespective of which is needed first. If Black fills the specified
   five points per station in *any* order, n stations secure n+1 specified
   copies of a missing true seven, while preserving all 232 old classes.
   A deviation can freeze immediately, preserving all 232 and the
   extra copies already secured by doubles. No unconditional density
   increase follows.

## 1. Selector theorem

Take two centers u,v, and an even rim of length r≥6. The alternate
edge matchings M,N of the rim yield triples u+M and v+N (one triple
per edge). The center pair uv is optional. Mark k≥1 disjoint pairs
of **arms** Aᵢ,Bᵢ; all 2k arms are nonempty and mutually disjoint
sets of rim points. In each matching there is exactly one cross edge
between Aᵢ and Bᵢ for each i. Every other matching edge has at most
one marked point. The two cross edges for i, one per matching, use
four distinct points.

Replace the entire ring by k bare hard pairs aᵢ,bᵢ. In outside targets
replace each occurrence of a complete arm by its corresponding single
point. The rest of each target must be outside the ring; no contacts
on partial arms, centers or spare points. Several contacts in one
target are allowed. Then White can defend in one game iff White can
defend in the other. This preserves win/loss, not the number of moves
or mandated White replies. Under these hypotheses r≥6k: there are
at least 4k marked points and, beyond the k cross edges, at least
2k of them need spare mates. Repeating the rim pattern
`Aᵢ Bᵢ · Aᵢ Bᵢ ·` attains equality.

**Pairs to ring.** Simulate a winning pair strategy up to first touch.
If Black opens a center, take the other and keep the selected matching.
If Black opens on the rim, choose a matching whose k cross edges avoid
this point, and take the center of the *other* matching. Replace the
opening point in its matching edge by the remaining center. The cross
pairs are still untouched; the other pairs can be answered independently,
each remaining triple containing a complete pair. From now on the k
real cross pairs represent the k virtual pairs: filling an arm requires
its representative point.

A White move can instead be the first touch, sent from outside to aᵢ.
Put White on u. Retain the N cross pairs for all other selectors. In
selector i keep its cross pair and one ordinary edge meeting each arm
(the marked endpoint and its spare mate). Pair the rest normally.
On the seven remaining real points — v and the three selected edges —
require the v-triples, the two retained A endpoints as a hard goal, and
the two retained B endpoints together with a private ticket. These are
the eight-point `small` tests. They are White. The ticket mirrors the
remaining singleton bᵢ: a White move on one copy feeds Black on the
other, answered there, at most once. Before it is used the retained B
endpoints cannot both be Black at a stable turn, since Black could
take the ticket next. After use, both endpoints Black imply bᵢ is Black.
Thus every completed outside target would also complete a simulated
target. The other direction of first payment is symmetric.

**Ring to pairs.** Feed real moves to a winning ring strategy. When
Black first touches a virtual endpoint, play u in the simulation. Even
without uv this forces v. Indeed after any other White move there are
two intact M edges linked by an N edge. Take an endpoint of that N edge,
forcing its M mate, then its other endpoint, threatening its M mate
and v. With v White, Black can fill all marked non-cross points at
once in the simulated setup, one by one, each forcing its spare mate.
The k untouched M cross pairs are now literally the required pairs,
including their outside incidence. This also explains why the forced
setup consumes no replies outside the ring.

It remains to handle a first White payment into a fresh simulated
ring, following a real Black move outside.

* If White took an outer point, choose a matching where the point
  is not on a cross edge. Play that matching's center, forcing the
  other. For r≥10 this works even without uv: deleting the two M edges
  spoiled by the gift and a possible second White rim move leaves two
  adjacent intact edges in the cycle of r/2≥5 M edges. The earlier
  forcing argument applies. The one disturbed ordinary pair can meet
  at most one arm; put the real White move on that arm's proxy,
  or pass if no arm. Force all undisturbed ordinary marked points
  as above. In the affected pair of arms the opposite cross point
  still represents the undecided singleton; its now unnecessary mate
  can be left unplayed. All other cross pairs remain intact.
* If White took a center, play the other center in the simulation.
  If the next White move is outside, use it as the actual reply;
  the full matching is available. If it is on an ordinary pair,
  handle it as just described. If on a cross pair, take the corresponding
  real endpoint with White; the other endpoint remains the singleton.
  In every case force all untouched ordinary marked points before
  handing control back. Forced answers cannot disturb a different pair.
* For r=6 or 8 without uv and a first White rim payment, k=1.
  The checker exhausts every labelled arm placement and gift
  (72 and 768 tests). At least one untouched arm can still be forced
  in addition to the internal game: adding that arm as a target
  gives a Black win. Answer on the *other* proxy. If Black later
  uses the remaining proxy, force this arm in the simulation.
  Until the arm fills, White may not reply outside: at any necessary
  response before completion, White could instead have hit a remaining
  arm point, retaining internal defense if an outside reply had been
  safe. This contradicts the forcing strategy. Thus on completion at
  most one outside response is available, usable as the actual reply.
  An internal loss would already contradict the simulated defense.

This is a finite gadget substitution and works under arbitrary
interleaving. Finite simultaneous substitutions iterate. For countably
many disjoint gadgets and finite targets, equivalence of existence also
follows by applying the finite result to each finite target family
(including all internal goals of the finitely many gadgets involved),
then compactness: take a diagonal subsequence of strategies on finite
families, with an escaping reply interpreted as a pass. No specific
computable policy for arbitrary infinite input is asserted.

## 2. The real rail in the 232 construction

The checker includes the eight original coordinate tables and recomputes
the 232/240 count, checking White locally. The periods are E=(5,5),
T=(6,−6). Choose stations 1,…,n along T, gates 0,…,n, and translate
labels by iT for index i. Station i has P and O blocks (tables 1,0).
Gate j is its own R5 (table 5) at jT; table 4 is R4 and table 2 is
R2. Gate R5 is precisely the theorem's six-rim instance, with centers
39,40 and rim cycle 27–51–45–52–28–33. Its arms are A={27,28},
B={51,52}. The theorem applies to the indicated arm contacts only,
not other arbitrary contacts through this gate.

The old short targets to be released are P={25,26} and
O={48,49,50}. The six literal SE sevens containing P start at
(x,4−x) for x=−2,…,3 before translation. The first two contain
A at the left gate, the other four contain A at the right gate.
The five through O start at (x,8−x), x=0,…,4, split two and three
between their B arms. We insure a P release with A on both sides and an O
release with B on both sides. This is a sufficient working ledger;
the lower bounds below use the literal endpoint windows, not a
requirement to guard the arms in advance.

**Initial credits and scope.** Choose alternate gates L, starting
at gate 1, and put just White 39 in each. The remaining gates R are
empty. Each station has one L and one R, in either order. All other
relevant blocks are fresh. The s=ceil(n/2) deposits need not be
imaginary prefilled stones: on separate unused P blocks outside the
line, B9→W21, B10→W39 in the designated gate is legal, leaving
each donor safe. Use e.g. donor displacements E+iT. If the prefix
breaks, play the old strategies; no donor or gate is compromised.
This is a possible start, **not one forced on Black**.

Ask that Black may now take all the indicated P and O points at all
stations in any interleaving and in any internal order. White must
avoid these points along that schedule. At every stable prefix a
change of target by Black must admit a continuation protecting the old
232 and retained hard duties; after deviation the permission to fill
the remaining released points is no longer required. The retained
duties are the original ones except the n P and n O short targets.
A guarantee for a completed gate concerns its future defense, not
that a particular physical White point has already been placed inside
every line.

**Online rule.** On the first P hit spend a credit; on the second
play 14. On the first O hit play 37, then spend a credit on each of
its other two hits. The three credits at any station go in *arrival*
order to **R, L, R**, irrespective of their source. Each credit plays
a real White in that gate: first 39 then 40, counting any initial 39.
If the assigned gate is already double, stay in the originating block,
using a spare point outside the five, avoiding 14 and 37. It is always
available and only helps. These rules spend one reply per turn.

To freeze at any prefix, a P hit requires A at both incident gates:
the residual P game can already be defended without its pair after
one hit, and 14 suffices after both. With no P hit keep its old game.
Zero or one O hit keeps the old O game. With at least two O hits,
37 suffices internally even pretending all three O points are Black.
Then require B on both sides, except that with two hits the untouched
last O point t may be lent to **one** side: require B∪{t} there.
Every old window it pays contains t. This presumed-Black treatment
leaves the actual t available solely to the receiving gate.

A double gate can hold A and B together. A single gate can hold either
one alone, or **A and B∪{t} together**. The tests check exactly these
positions. Why never spend t twice?

* After one credit the station has just a P request or a pending O.
  Its R is single only if the neighbor has no request; conflict can
  only need its t on L.
* After two credits L is double. R can still be single only against
  a neighbor with no request. The station has either finished O alone
  or has P and pending O, which can lend t to R.
* After three credits both sides are double. On a single L both
  neighbors have at most one credit, so a mixed request there has
  exactly one pending O.

The checker also tests both orientations of all 3,456 three-station
profiles including the inactive boundary. This is a disjoint
continuation on physical cells and requires no infinite cascade.

**Permanent receipts.** A double gate holds B, inside the missed SE
seven starting at (5,3)+jT. Its labels are 49,50,51,52,53 in period j
and 48,49 in period j+1. A finished station has both gates doubled;
these receipts persist through any future freeze. Thus all 2n old
short targets can be fully Black in the same play, with n+1 additional
specified physical copies guaranteed. This is conditional, not 233/240.

**Sharp budgets.** Take n≥1. Initial credits here count isolated
gate W39s, no other prepayments. Real transfers count White moves
outside the block of the latest Black move during the five-hit-per-
station phase, not after a deviation. The optimal initial count is
s=ceil(n/2), and at that count exactly 2(n+1)−s transfers are necessary
and sufficient on a full schedule.

For the initial lower bound, if a station has two fresh gates,
play both P points immediately. At least one reply must stay in its
P block: without it the rest of that block is lost. The two extreme
real P windows each need another payment on their own side. Indeed
on a fresh side, R5's A and R4's 24,29 can be charged by forced pairs,
then the one remaining point in the neighboring P can simply be
taken, unless already White. The two sides have disjoint supports.
Three replies are unavailable. Hence the initial gates must meet
every station, each meeting at most two.

For the final lower bound, each gate must service two real endpoint
windows, one per family. Besides the Black P or O points they contain,
respectively, A plus R4's 24,29, or B plus R2's 53. End gates also use
one outside point per family: P's 26 or 25, O's 50 or 48. The checker
gives forced-pair charging lists for all these external portions under
the retained duties. With only one White payment in the gate's entire
support (including those other blocks), if it is not in R5 the other
family can be charged for free. If in R5, charge all external portions
of both families first. No single White point there can defend
R5+A+B. Different gate supports are disjoint, and every new payment
into them is a transfer. The online rule attains this bound, spending
no transfer to a gate once it is double.

