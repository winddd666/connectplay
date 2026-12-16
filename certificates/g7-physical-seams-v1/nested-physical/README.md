# Nine physical states for a two-window seam, including the no-ticket case

A station with two nested arms has **nine** possible behaviors against
other real stations, plus a dead state if its internal duties already
lose. Four adaptive yes/no probes suffice to classify it. This gives
exact leaf elimination on trees of such seams, even when arms belonging
to different edges meet at a station.

The ticket protocol needs to distinguish **ten** live types. There is
exactly one unordered live type pair that is physically White yet cannot
be certified by any number of complementary monotone tickets. It occurs
on two consecutive literal seven-windows. A single useful real handoff
suffices there.

These are empty-board pure-blocking results with prescribed duties,
not an improved plane density, a restriction on arbitrary communication,
or a solution for spatial cycles.

## Physical score

Take finite disjoint boards, each with its own arbitrary fixed forbidden
Black subsets and two nonempty nested arms U contained in V. Black
starts, White blocks, passes are allowed. Join two boards by the crossings
U-left with V-right and V-left with U-right. Each crossing requires
blocking their union. On each board define the monotone score

    3 if an internal target is Black;
    2 otherwise if V is Black;
    1 otherwise if U is Black;
    0 otherwise.

The joint losing predicate for White is exactly **sum >= 3**. Replacing
either score by an equivalent one under the comparison in
[the four-ticket proof](../nested-four-tickets/README.md) preserves
the joint outcome: the other board's moves are external, and a
simulated threshold win can be finished on the actual score even if
the opponent moves first. This argument does not require the other score
to be physical.

Call a board live if the internal duties alone are White. For a live
physical board L<3 and R=0 in the notation of that proof. In fact,
White moving first can occupy one point of U, killing both arms, then
defend the internal duties; a free extra White never hurts. The pinned
closure checker leaves only 11 possible score classes with these
two inequalities. We next remove one and identify two others.

## Representatives and physical witnesses

Digits in the score column are ordered by increasing mask of Black
points in a small equivalent game. A physical witness uses n local
points from 0 onward. U is the first s points and V the first s+1.
Each word in the final column is one forbidden internal set.

| Type | Score | n | s | Internal sets |
|---|---|---:|---:|---|
| A | 0 | 3 | 2 | none |
| B | 01 | 3 | 2 | 02 |
| C | 02 | 3 | 1 | 12 |
| D | 0012 | 2 | 1 | none |
| E | 0013 | 4 | 1 | 012, 013 |
| F | 0023 | 4 | 1 | 02, 13 |
| G | 00001123 | 3 | 1 | 012 |
| H | 00001233 | 3 | 1 | 02 |
| I | 00021133 | 4 | 1 | 12, 023 |
| J | 0000000000132233 | 5 | 2 | 03, 123, 124 |
| K | 0000000001222333 | | | impossible |

The checker verifies equivalence of each witness to its row. **Any pair**
of witnesses fits the same two real horizontal sevens. For left s and
right t map the local indices i,j to x=s-i and x=7-t+j, at y=0. Pair
each unused cell between x=s and x=7-t with its private mate one row
above (cut between 3 and 4). Now the unions including these pads are
the sevens from x=0 and x=1. All internal duties are collinear within
sevens. The pads may be paired independently; conversely Black may first
take every on-window pad, forcing White onto the private mates. This
also proves the lower direction for ticket tests by restricting any
mixed predicates to that charged position. We require the stated short
duties as well as the selected sevens.

**Why D and G have identical physical behavior.** Write the small
board as arms a,ab. G adds the internal triple abc to D. If the game
with D is White, follow its strategy until the first move on this
side. A White move on a or b kills abc. If the first Black move here
comes when the opposite small arm U is already Black, the crossing
already forbids ab, so abc is redundant (c can be treated as a pass).
Otherwise White can kill both crossings by taking a free point of U,
or they are dead already if U contains White. This leaves at most a
pair to protect of abc, disjoint from the other board. That board's
internal duties are still White: before entry the old winning strategy
survives arbitrary further play confined to that board, and granting an
extra White is harmless. Conversely dropping abc cannot hurt. This
argument includes a first Black move on c.

By raw minimax K is White against D and Black against G. Hence K cannot
be a live physical board. D and G may be interchanged for physical
outcomes, but **not** when asking about ticket certificates.

## Physical and ticket table

A dash means Black. A number is the least number of tickets under the
dedicated complementary monotone protocol; an asterisk is physically
White with no such certificate.

    ABCDEFGHIJ
  A 0000000000
  B 00100-0110
  C 0111--1--1
  D 00100-0-20
  E 00-00-0--0
  F 0---------
  G 00100-0-*0
  H 01--------
  I 01-2--*---
  J 00100-0--0

The physical test is direct minimax of the sum. For ticket testing
a score f in {0,1,2} on a separate ticket pool is added to the left
board, and its dual 2-f(complement X) to the right. Both local sums
must be below 3 under defense. The reduction to scores and the
[two-ticket theorem](../nested-two/README.md) make enumeration of
0,1,2 tickets complete, not just a search bound.

Of 55 unordered type pairs with repetition, 21 are Black; 25, 7 and
1 need respectively zero, one and two tickets; G-I alone is White
but uncertifiable. All ten rows are distinct even if we retain only
the three labels Black, White with a certificate, White without one.
For physical outcomes only, D and G coincide and the remaining nine
Boolean rows are distinct. Since all probes have physical witnesses,
no exact station summary against arbitrary such partners can identify
any further rows. This is a lower bound on interchangeable summaries,
not on every method of solving a specified instance.

## The exceptional pair still needs just one useful real transfer

Name G points a,b,t and I points v,w,d,c in order. After pad handling
the duties are abt, wd, vcd and crossings abv, avw. The following is
the first Black core move, reply, and independent residual pairing:

    a  v  bt wd
    b  a  wd vc
    t  a  wd vc
    v  w  cd ab
    w  d  av bt
    d  w  vc ab
    c  d  av bt

Each row spends at most one cross-reply. After charging pads Black a
forces a cross-reply: a local answer or pass permits Black w to fork
v and d. This counts useful replies with passes, not compulsory fillers.

## Exact leaf elimination, without tickets

For a single station use a probe by deciding one local Black-first
blocking game with the indicated score added, losing on sum >=3. Every
probe below has at most three points in its score column. To implement
that score as local targets, for each Black mask with score 1, 2 or 3
append respectively V, U or nothing to that mask. Keep all internal
duties. Write p(yes,no) for probe p, branching on White or Black.
X is dead. The checker confirms the following tree (four tests worst
case, information-theoretically minimal for binary tests):

    C( E( H(F(A,B),I(D,J)), C ),
       A( D(E(E,I),B(H,F)), X ) )

On a finite tree of disjoint stations carrying two such crossings per
edge, root it and process leaves first. Use the accumulated station as
one board, its parent-facing arms as U,V. An X loses already. Otherwise
replace it by the tiny **physical witness** of the returned type and
make the witness duties and two connecting crossings internal at the
parent. Everything outside the subtree is another physical board with
two arms, so replacement preserves the result; overlap among different
arms within a station causes no problem. At the root solve the remaining
ordinary blocking game. This uses at most four probe calls per non-root
station and one final solve. For maximum degree d and at most n original
points per station, each solve uses at most n+5d+3 points. No polynomial
claim is made for unbounded n or d.

On a countable tree, global safety is equivalent to safety of all finite
connected subtrees. For sufficiency take defenses for increasing finite
subtrees, passing outside. Index a reply by the finite sequence of Black
moves. Extract a diagonal subsequence whose entry at each sequence is
eventually constant or escapes every finite set; read escape as pass.
An unavailable White choice may count as pass. For a finite Black word,
membership of all its earlier White replies in its finite set of Black
cells eventually agrees with the limit. Hence any legal Black word that
fills a prescribed target in the limit would do so in some large finite
subtree, impossible. Necessity is restriction, treating outside replies
as passes. This gives existence, not an online bound for infinite trees.

Run `python3 -B check.py` with the adjacent, hash-checked
`nested-four-tickets/check.py`. No external library is needed.
