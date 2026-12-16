# Linear four-uniformization while keeping the old interface

An arbitrary finite Maker–Breaker target can be replaced, **in any
surrounding game**, by a linear number of targets of sizes three and four.
Each new target contains at most one original point. Independent pressure
boards then raise the threes to fours. Even targets that used to share many
points now meet in at most one point.

Two consequences:

* The Maker-first **pure blocking** decision problem on linear
  4-uniform hypergraphs is PSPACE-complete, by reduction from the known
  unrestricted-intersection problem; see the precise input theorem below.
* The [two-window comparison](https://github.com/winddd666/connectplay/blob/9b023d138c1487302ee33f168910a2380e3af3f3/certificates/g7-w12-original-trace-v1/other-rooted-lines/two-ports-unbounded/README.md) still
  admits unboundedly many exact interface types if **all internal duties
  are linear and 4-uniform**. The two actual seven-windows can be kept
  unchanged. The new local fours need not be collinear. This says
  nothing about the unrestricted winner of seven-in-a-row.

The mechanism is a binary tree of compulsory responses. If a tree is
entered too early, White uses the resulting spare move on a real point
and shifts the pairings along a path to the root. A second tree covers
the root that might already be touched. A second *bank* of two trees
protects Black against the one reply just after completing the original
target.

## Game and exact statement

Black (Maker) plays first and wins by taking every point of any target.
White (Breaker) has no winning targets and aims only to prevent this.
One vacant point is taken per turn. All boards start empty. Moves may
be anywhere, use all history and change boards arbitrarily. Extra White
stones never hurt defense: one may play a virtual policy ignoring them,
skipping a prescribed reply already White. If a pass is needed in a
simulation it can be implemented by an extra spare stone. Black cannot
improve by passing either.

Let F be any finite family of nonempty subsets of an old vertex set X.
There is a family L(F) on X and fresh vertices with these properties:

1. Every target in L(F) has size four and uses at most one vertex of X.
   Distinct targets meet in at most one vertex (**linear**).
2. For **any** additional targets H avoiding the fresh vertices, with
   any overlap among themselves or with X, the winner of F + H equals
   that of L(F) + H. The plus sign means impose all targets at once.
3. The number of added vertices and targets is linear in the number of
   incidences of F. An old vertex has degree four times its degree in F
   before H is added. Every fresh vertex has degree at most five.

This is outcome equivalence; it does not identify move numbers, require
particular threats to be reached or preserve the number of turns.

## Part I: one target becomes two banks

Use separate fresh vertices for every target, bank and tree. For each
original target E, even if it has just one point, choose a full binary tree
with **one distinct leaf per point of E**. The two children of each
non-leaf are ordered arbitrarily. A one-leaf tree has no internal nodes.

Node a receives a private pair v(a), w(a). Call v(a) its selector.
A tree contributes precisely these duties:

    leaf at point e:       {e, v(a), w(a)}
    children b,c of a:     {v(b), v(c), v(a), w(a)}.

In one bank take two copies of the tree and a fresh spare p. If r,s
are their roots add one terminal duty

    {v(r), v(s), p}.

Take two disjoint banks for E. Only the original points are shared.
Call the resulting collection M(F). These sizes are still mixed.

### From a Black strategy on F + H

Play on the old board according to that strategy until some target is
filled. Every actual White move on an old point not already accounted
for is recorded as played. If White moves into a bank of E, record a
virtual White move on any free point of E, if one exists. Otherwise
the old E already has a virtual White stone, as no old target has yet
been filled. Such redundant replies, and White moves on already virtual
White points, can be filled out by arbitrary virtual White moves. Every
actual White stone on the old board remains White in the simulation.
Thus the simulated Black choices are legal in reality. If no virtual
move is left before a win, the original Black policy could not have
been winning in the first place.

Completion of H wins directly. When Black first completes an old E,
**neither bank of E has so far been touched**: any earlier White move
there would have protected E virtually. Black has played only old
points. White now gets a reply which can affect at most one bank.
In a clean bank take all selectors in child-before-parent order.
Each time the corresponding node duty has just one vacancy w(a).
Unless White takes w(a), Black takes it and wins next. If White always
does, take p to finish the terminal. These forced moves do not charge
White twice or count a hypothetical win after an additional free reply.

### From a White strategy on F + H

Run that strategy on the old moves, ignoring the new turns. Gifts on
old vertices during new turns count only as extra White stones, not
additional turns in the original play. Consequently no original E is
ever full, even just after a Black move.

Process each bank independently. A node is **active** when all old
points labelling leaves in its subtree are Black. Activity only increases.
A root is never active. Until the bank is switched:

* If Black enters an active node, take the mate of the played point.
* If Black enters an inactive node z, choose an old point e under z
  which is not Black. Protect e now, or pass if already White. Switch
  this bank permanently to the pairing described below.
* If Black takes the spare p, choose any non-Black e in E, protect it
  in the same way, and switch this bank permanently.

There is no early loss: node pairs were either untouched or already
answered, and the root pairs and p were untouched. If e is already White, the switch needs no new
stone on e; the pass does not create a second move.

Here is the switch. In either tree call the path from e's leaf up to
its root the spine. **No previous reply pair meets either spine**:
every spine subtree contains e, which has never been Black. Off the
spines keep all original node pairs; previously answered pairs are
already safe in either orientation.

* In an undisturbed tree the leaf duty is hit by e. At each higher
  spine node a with spine child b pair v(b) with w(a). This protects
  every higher duty and leaves the root selector free.
* In the tree just touched at z do the same up to but not including z.
  If z is not the leaf, pair the selector of its spine child with the
  **untouched member** of z's pair. If z is the leaf its duty is
  already hit by e. Strictly above z keep the original node pairs.
  This tree need not supply a free root selector.
* For a node trigger pair the other tree's free root selector with p.
  For a p trigger pair the two free root selectors.

All the new pairs are disjoint, avoid Black's triggering point, and
contain no previously used point, apart from old paid pairs kept
unchanged. Each still live duty contains a pair. Following these
pairings now suffices, regardless of subsequent moves elsewhere.
This argument also covers the singleton tree and the case in which
the very first trigger is at the root. Since all banks are disjoint
off the old board, gifts and history sharing cause no conflict.

## Part II: raise each triple to a four

Use a new private board P for **each** triple. Its 16 points are
0,...,15. A mask uses bit i for point i. Its 18 duties are

    15 240 3840 4369 4680 5250 6180 8580 8738
    9240 10305 16680 17025 17476 18450 33090 33300 33825

They have size four, two distinct ones share at most one point, and
their maximum degree is five. Point d = 15 (the highest bit) has
degree three. The only game facts needed are

    P is White; P with d already Black and Black to move is Black.

The supplied checker proves both by ordinary exact minimax from the
listed edges. A residual discards White-hit edges and subtracts Black
points from the rest. An empty or singleton edge at a Black turn
loses for White; no edges wins for White. Otherwise for each choice
of Black point some other point must be a safe White reply. Only
inclusion-minimal residual edges need be kept. The test is small and
does not assume the new reduction.

Replace a triple by its union with its own d, and add that copy of P.
Keep all fours unchanged. This proves the second equivalence:

* White can play the mixed-size game on its own points and each P
  separately. A move on d is a local P move. The original triple is
  protected even without d.
* Black can begin by taking d in each fresh board, one after another.
  A reply outside the just entered P loses: it leaves precisely the
  second test above and Black can finish on that board, ignoring the
  rest. Thus each response stays inside its own P. No mixed-game
  vertex or not-yet-entered P has been contaminated. Once all d's
  are Black, play the original mixed-size winning policy. Later White
  visits to any P are at best passes on that board of play.

There is no assumption that White actually cooperates with the
precharging sequence. Departing it gives a different winning
continuation for Black.

## Size and intersection checks

Node edges within a tree only meet along a parent-child selector.
The terminal meets each tree at its root selector only. Different
banks and targets share only old points, at most one per output edge.
Every P meets only its padded triple, and only at d. In particular,
the construction does not make several parallel copies of a leaf
containing two of the same old points. There is just **one** old
point at a leaf. Repeated input edges can be treated separately.

For |E| = k there are 2k−1 nodes per tree. Two banks have 16k−6
fresh points and 8k−2 mixed duties, of which 4k+2 are triples.
After padding, a target of size k costs

    fresh vertices:  (16k−6) + 16(4k+2) = 80k+26,
    output edges:     (8k−2) + 18(4k+2) = 80k+34.

For k = 4 these are 346 and 354 respectively. Each old incidence
occurs at four leaves. Tree vertices have degree at most two; d has
degree four after padding; every other P point has degree at most five.
Thus the maximum output degree is at most max(4Δ,5) for maximum input
degree Δ. If an immediate empty winning target must be admitted in an
input format, map that exceptional instance to the construction on
one singleton instead.

## Complexity and interface consequences

Florian Galliot, [4-uniform Maker-Breaker and Maker-Maker games are
PSPACE-complete](https://arxiv.org/abs/2509.13819), Theorem 3.1, gives
PSPACE-hardness of ordinary Maker-first 4-uniform Maker–Breaker. Applying
the explicit transformation with H empty thus gives PSPACE-hardness
even for **linear 4-uniform** Maker–Breaker. Polynomial-space membership
follows by depth-first minimax in the number of vertices. Moreover the
rank-at-most-four degree-five variant of the input hardness in Remark
3.9 suffices for the bound Δ ≤ 20 here; that variant need not itself
be uniform. These are deductions for the pure blocking game only.
They do not assert priority, planarity, or a Maker–Maker result.

Alternatively let H consist of the two fixed real crossing sevens in
the comparison construction and replace only the internal duties on
each side, including the old hard pad pairs. Place the auxiliary points
on their own side of the cut. The crossings still meet each output
duty at most once. Every comparison outcome, including the reversed
orientation, survives in the same two-window geometry. Thus the infinite
index is not explained solely by long or repeatedly overlapping internal
duties. The new vertices can be placed without collisions, **not**
necessarily with each internal duty on a geometric line.

## Reproduction

Run `python3 -B check.py` with assertions enabled. The standard-library
function `reduce_four(n, source)` returns the new vertex count and edge
list, keeping old labels 0 through n−1. In addition to P the checks
verify every protected leaf and possible triggering node, in both
orientations and both trees, for lengths 1 through 16. They verify
that all previously payable pairs are kept, the clean-bank winning
sequence, and full output incidence and degree in overlapping and
repeated examples. The general equivalence is the path argument
above, not extrapolation from these finite checks.
