# All eight gaps in one conditional panel, with two-sided renewal

Run `python3 -B check.py`. Standard library; requires the pinned
`../diagonal-selector/check.py`. The selector rail releases enough real
White moves to pay six of the eight gaps directly. Its double gates also
carry a **third** service perpendicular to the rail, freeing a new pair
without losing a single old window. Once launched, both ends can renew
without further outside donations.

This is a conditional Maker–Breaker continuation from a legal prefix.
The old 232/240 are guaranteed unconditionally by falling back on a
deviation. Black need not supply the launch or the later hits. A finite
panel has **no increase in asymptotic plane density**. The result is
not an empty-board 240/240 strategy.

## The protected set

Use the coordinate tables and original hard duties of diagonal-selector.
From now on a block at (u,i) is translated by uE+iT, E=(5,5), T=(6,−6).
Take m≥3 parallel rails u=1,…,m. Station i touches gates i−1,i on
its own rail. Begin with 1,…,n on every rail, n≥3. Suppose a whole
station interval [a,b] is completed on **every** rail. At first a=1,b=n;
renewal can move either end outwards. The extra guarantees together
with the old ones include **every literal seven** in every direction
with start (x,y) satisfying

    2 ≤ floor((x+y)/10) ≤ m−1,   a ≤ floor((x−y)/12) ≤ b−1.

These are 240(m−2)(b−a) true windows including 8(m−2)(b−a) previously
missing ones. The two translations are actual displacements, not a
toroidal identification. By choosing the sizes and offset this can
contain arbitrarily large finite squares. All 232 old classes still
hold *everywhere*, including across the boundary. Only the rectangular
subset of the extra receipts is counted here.

## What Black supplies, and what White does

Launch each rail independently. Put a single White 39 on each odd
gate of its initial run; there are s=ceil(n/2) per rail. No outside
block is needed. At each such gate j use its own P block (u,j):

* Black takes 10 and **one of 9,15,16,20,22**, in either order.
* White takes 21 on the first visit, and 39 in that gate on the second.

The checker exhausts all ordered pairs that avoid the later 25,26
and 14,21. These are exactly the ten satisfying the stated certificates.
The P donor retains its old defense after either launch round. On later
P hits it has the same free first reply and 14 on the second as an
ordinary P. Its 21 is already White, directly paying both Y and J
defined below. Gate 39 also permits the old defense. Thus any failed
launch can freeze. Interleave the different donors arbitrarily, but
begin a rail's first batch only once its own s gates have been funded.
A donor hit means an actual Black move, not permission for White to
insert a setup move. As an alternative for finite m, the same two-hit
launch can use separate P blocks (m+u,j) outside the active rails.

During a batch, Black is permitted to fill, per station,

* P's 25,26, in either order;
* O's 48,49,50, in any order.

The hits need not be consecutive or start at any designated point.
Interleave them arbitrarily across blocks, stations and running batches.
A request from a new batch on a rail end is admitted only **after**
its predecessor has completed there. A launch can also start on a still untouched rail. Black playing anything else is a
deviation: freeze the current certificates and defend them, including
against that actual move. The privilege of further releases ends.
If Black stops advancing a frontier, no further growth there is promised.

Recall the rule. P first spends one reply elsewhere and P second takes
14. O first takes 37, then spends two replies elsewhere. Spend the
three credits from a station in arrival order R,L,R, with one adjacent
gate of each type (initially L=odd and R=even). At a gate play 39,
then 40. A credit addressed to an already double gate is **overflow**.
Unlike the previous use of this rail, do not waste it locally:

1. Fill the batch's list of O 44s in station order, even ahead of
   the first hit in that O.
2. Spend the rest putting 39 on the specified L gates of future batches.

Both lists contain fresh points disjoint from all Black hits, local
replies and ordinary gate payments. Ahead-of-time Whites only help
the old certificates and do not obstruct later play. A future batch
not yet started has no releases and can freeze into old defense.

For an initial rail, gate cost is 2(n+1)−s, so after all n payments
of 44 the refund is 3n−[2(n+1)−s]−n = **s−2≥0**. Thus no move has
to be borrowed to make the list complete.

### Why any prefix is safe

The local freeze test is repeated by the checker. P with any hits needs
A={27,28} on both sides; the first hit by itself is affordable and 14
suffices after the second. O with fewer than two hits keeps its old
strategy. With two or three hits, the 37 payment suffices internally
even treating all three hits as Black. Request B={51,52} from both
sides. With two hits only, a single side may instead protect B plus
the last O point as one joint target. That physical point is then
used only at the receiving gate. These payments cover the six plus
five literal sevens checked in diagonal-selector.

A single 39 supports A or B, or A and B with the last point lent to B.
Every request has a deposit. On a single L, the neighboring stations
have at most one credit each, so a mixed request has exactly one
pending O. On a single R, only one neighbor has sent anything. It
can need both services only after two credits, in which case its other
gate L is already double. This prevents lending any point twice.
Inherited double boundaries only remove needs. At a freeze these and
all old independent defenses run on disjoint physical supports.
If extra Whites are present, use the simulated strategy and idle or
make an innocuous extra White move if a proposed reply is already White.

## Paying the eight gaps together

In a completed batch all stations have White 14 and 44 and all their
gates are double. The gate centers 39,40 are White, so the six remaining
points can hold **all three** pairs A, B and C={33,45}. These points are
still fresh. On adjacent rails u−1,u the two C pairs at index i pay
every old NE seven through Y={9,21} of P at (u,i). For offsets −5…0
along NE from (4,−3), the first three windows contain C on u−1, the
last four contain C on u (one overlap). Therefore for u≥2, when both
batches at i are complete, remove Y from that P's remaining duties
and instead guard J={21,22}. The checker verifies this **same** P
with both 25,26 Black and White 14. Otherwise P still guards Y.
All gate obligations are simultaneous: no matching or receipt is
borrowed from an incompatible state.

The checker derives the eight missing classes from the original
ledger. In the following table the offsets are relative to (u,i).

| Direction and base start | Receipt | Offset |
|---|---|---|
| H (1,1), H (6,1) | White 44 | same |
| H (6,−5) | White 44 | i+1 |
| V (3,−1) | White 14 | same |
| V (8,−2), V (8,−1) | White 14 | u+1 |
| SE (5,−2) | J in P | same |
| SE (5,3) | B in R5 | same |

The displayed panel is exactly a range where all those neighbors
are available. From completion until a deviation no prescribed hit
uses J, B or C. If Black deviates, their defenses are already available
before processing that move. Before any deviation each missing window
has at least two points never touched by a prescribed Black hit (also
checked by coordinates), so the schedule itself cannot have filled a gap.
The earlier panel is therefore retained,
not discarded when the frontier moves.

## Renewal without returning to donors

After the first batch, gates 0 and n are double. On each rail split
its s−2 refund into nonnegative amounts l₋,l₊ for the decreasing and
increasing ends. This split can be fixed in advance. At either end use
outward local numbering, with inherited gate 0 double and of type L.
Take batch length q=2l+1, where l is that end's amount. Prepay the
even new gates 2,4,…,2l with the preceding refund; odd gates R start
empty. These prepaid points lie strictly beyond the old batch.
In the decreasing direction the first new station meets the inherited
gate on its right; nothing else in the spending rule changes.

The q new gates cost 2q−l. Each new R receives two credit attempts
from even a single completed neighboring station and each new L at
least one. All become double. The q new 44s then leave

    3q−(2q−l)−q = l,

exactly enough to prepay the next batch at that same end. With l=0
this is just one more station at a time, with no future prepayment.
For one-sided renewal of unchanged length n take l=floor(n/2);
an extra 2−(n mod 2) donor payments for the first renewal batch make
up the initial shortfall. Thereafter the same l recurs. To use extra
donors choose additional unused P blocks outside the rails.

Different ends and rails may advance asynchronously. For the displayed
guarantee intersect their completed station intervals. If every
frontier advances indefinitely, each finite target in the resulting
strip appears after finitely many steps. The policy does not assume
this fairness to keep past receipts safe.

**Countably many self-launching rails.** With the same-rail launch
and split refunds there is no exterior donor line to reserve. Take
all integer u, each beginning when first visited. The decision rule
is local to its rail; at a freeze use J only when the corresponding
C gates on both u−1 and u are double (or 21 is already White).
Apply the finite panel statement to any consecutive finite interval
of rails, after translating its u range. If the prescribed Black
moves fairly start every rail and advance both ends of each without
bound, every fixed physical window eventually belongs permanently to
a protected panel. This exchanges no quantifiers: for any finite
prefix only the earned panels and the old 232 are certified against
arbitrary future moves, **not all windows at once**. One can always
decline the prescribed moves.

**Optional one-way start.** To grow only toward increasing i one
station at a time, gate 0 alone may start with B33→W39 and B45→W40,
either Black order. This leaves A,B as ordinary fresh pairs. It loses
C there, but C at index zero is not used while i≥1. Start directly
with q=1, inherited gate 0 and no prepayments. This alternate launch
needs no outside donor, but still depends on those Black moves;
it must not be combined with a claim using C at gate 0.

