# One local visit can permanently secure two original omissions

**Pure blocking, empty start.** One fixed rule protects the same
232 of 240 Lee window classes against *all* histories. Its eight
originally missing classes admit a partition of the actual windows
into pairs. On an arbitrary history, if k of the corresponding
stations have received a first Black and s of those first Blacks
were on normalized S, at least **k+s distinct original omissions**
are now protected against every continuation.

These bounds are sharp at the high end. In the response language
below, after any n rounds, at most **2n individual omissions** can
even be safe from *direct* completion. For every n, some legal
prefix of this single rule secures **2n permanently**. This uses
cooperation: the bound is not forced against arbitrary Black.
The successful moves can be packed continuously: a box of L by L
start points costs **L²/15 + O(L) rounds** to secure all its sevens,
with the same sharp leading constant. This is neither an unconditional
density gain nor a lower bound on unrestricted play.

Run `python3 -B check.py` (standard library, assertions on).
White may pass. The positive rule uses no history, and observes and
responds within Chebyshev radius four of the last Black.

## The response language

A station z=(i,j) has center C=(2i−j,i+2j), four unit arms W,E,N,S, and
phase r=i−j mod 12. These crosses partition the plane (the offsets have
distinct residues x−2y mod 5). Type A has r=0,…,5, type B the rest.
**Normalize locally** by turning type B through 180°. Local duties
WCE, SCN and WN have total ES weight 1/2. Play in this priority order:

0. Only at phases **4,5,8,9**, on a first local Black S with N not
   White take N. Also, whenever S is Black and N is White, answer
   E or C with W if W is still vacant.
1. On the first local Black, if N was already White and SE is not hit,
   take S or, if Black took S, E. Otherwise if W was already White and
   NE is not hit, take N or, if Black took N, E.
2. If neither W nor N is White, take N after W or E, and W otherwise.
   If one is White, fill the unique last vacancy of an unhit axial duty
   when such a vacancy exists.
3. Only if none of the above pays: on S, E, or W with S already Black,
   send along its physical contact as below. Take the first vacant
   listed point, passing when there is none; also pass on all other moves.

A first gift of N before any local Black now **guarantees SE**, while W
guarantees NE. These are guarantees against all subsequent play, not just
an answer to a particular order. The local enumeration allows arbitrary
additional White arrivals, including multiple ones before activation.
It verifies that all protected and bonus duties are either hit or have
at least two vacancies after each response. Also, on any history making
normalized NE entirely Black, E must have sent. On a history making
normalized WS entirely Black, S or W must have sent. The proof-only bit
tracks whether such a send already occurred, including a send whose
entire list was occupied.

**Physical** contacts are P=WS and Q=NE; their terminals are S,E on A
and W,N on B, respectively. Write F=(1,−1), G=(2,−4) in station units.
For P at Y, list the Q terminal at X=Y−F; if X is A, append the Q
terminal at X+G−F. For Q at U, list the P terminal at V=U+F; if V is B,
append the P terminal at V−G+F. In both cases replace the **last**
terminal with its contact's nonterminal followed by that terminal.
In particular a newly reached fresh station can be activated in the
very act of paying an old obligation.

The ordinary targets are Q_X ∪ P_(X+F). For X of type A, also protect
E_X, P_(X+F), Q_(X+G−F), W_(X+G) as one six-point set. If one such
target went all Black, each of its two full contacts would have sent.
Consider the earlier of their first such sends. The later sender was
then vacant, and its entire payment prefix in the earlier list lies in
the target. Thus a real White stone had to land in the target, impossible.
The checker tests *all* possible sources, including the added W case.
The axial, corner, ordinary and six-point duties still imply exactly
60,60,58,54 classes for H,V,NE,SE by direct seven-cell inclusion. The
omissions start at N of phase 4 or 5 going NE, and E of phase 6 through
11 going SE.

## The delayed response

At a selected station where the first local Black is S, N becomes
White or was White already. From this point, Black W necessarily
sends: any previous attempt to take E or C while W was vacant would
have drawn W. Thus on Black W both axial duties have either a White
or enough vacancies to leave the response free. Additional White
arrivals cannot spoil the claim. The checker treats them as arbitrary.

Let q=z−F on A and q=z+F on B. Now the normalized W of z and the
normalized NE of q form a **protected three-point contact**. The
W at z sends first to E at q, and E at q sends first to W at z.
If NE at q ever goes all Black, E must have sent. If that happened
*before* activation, W was still vacant or White, so a claimed future
all-Black triple is impossible just the same. This explains why the
guarantee works even in an arbitrary interleaving.

Each selected station z has the following two actual omissions.
Entries give the phase of the start station and its displacement from z
in station indices. Use physical N as the starting arm for a NE window
and physical E for a SE window, just as in the eight-class list above.

| r | Window containing normalized N | Window containing W and the opposite NE |
|---|---|---|
| 4,5 | NE r, (0,0) | SE r+6, (−2,4) |
| 8,9 | SE r−2, (−1,1) | SE r, (0,0) |

The eight start labels are distinct, and each displacement induces
a bijection on translates. Thus these are disjoint **pairs of windows**
(not disjoint board supports). Any first local Black leaves a White
on W or N, permanently blocking one member. If it is S, both are safe
by the three-point contact. The local tests include gifts that arrived
before the first local Black.

One Black S at each of any n distinct selected stations, in **any**
order, elicits only the local N and protects 2n distinct omissions.
All four actions per area 60 can coexist: each color's longest run
is one, even on the entire periodic envelope. The four indirectly
protected sevens have all seven cells empty. For a finite box select
the unique supplier of each desired omission. The support stays within
a bounded enlargement, giving the claimed cost. No infinite prefix
is meant. For comparison, *hitting* every omission with White costs
at least L²/10 − O(L): phases 4 through 9 have 42 distinct phase-and-arm
labels, so all their physical translates are disjoint.

## Why no prefix pays for more than two per round

For the **upper bound on the number secured**, we allow extra freedom
throughout the prefix and continuation. At any station one may turn
step 0 on or off on each move, choose either vacant endpoint in step 1,
choose either corner on a first C with neither corner White, and choose
any vacant listed point or pass whenever a send is possible. Choices
may use arbitrary history. No other gifts or fillers. These relaxations
need not preserve the earlier duties.

Fix an arbitrary legal prefix. For each actual omitted seven and each
station it meets, take the full intersection U. **Mark** this window at
that station if the following local test succeeds. A White hit suffices;
an all-Black U fails. Otherwise for every attack on a remaining site of U
there must be some allowed local response after which the test succeeds
recursively. An outward send is treated as doing nothing locally. As an
extra concession, on a **singleton** U count even the *option* of an
outward send as success, regardless of vacancies at its destinations.

If a window has no mark, Black can finish it by only playing within it.
First attack all remaining singleton groups. A possible send there
would itself have been a mark (the only possible sending singleton
is normalized W). Next clear each doubleton by the unmarked choices.
The physical incidence check shows that no potential outward destination
from a doubleton is in **any** doubleton station of this window. Thus no
unprocessed group is changed. Already completed groups remain Black.
This argument works with a history-dependent White and may choose the
direct order adaptively; in particular a fixed deterministic rule then
admits a concrete surviving order. The geometry contains no larger groups.

## Balancing actual payments

Each Black move brings its station 2 units. Each real outward payment
transfers the following price from source to receiver, indexed by the
**receiver's phase and normalized arm**. Dashes are unreachable.

| Receiver phase | E | S | W | N |
|---|---:|---:|---:|---:|
| 0,1,10,11 | 1 | 1 | 3 | – |
| 2,3,8,9 | 1 | 0 | 2 | – |
| 4,5,6,7 | 1 | 1 | 1 | 2 |

Each mark costs 1, counting every actual
translation separately even if the phase label repeats. For each station
the sum of its marks never exceeds the net balance. The local verifier
enumerates reachable states after **every** prefix, relaxing incoming
gifts to arbitrary legal arrivals and ignoring remote availability when
charging an outgoing gift. A state needs only the local colors and the
integer balance. It checks all 1,672 states across the twelve phases,
including the unfunded empty state.

Sum over all touched stations, even far outside the box. Gifts cancel
exactly. Every omission safe from direct completion needs at least one
mark, hence the bound 2n. The box has 8L²/60 + O(L) omissions, requiring
at least L²/15 − O(L) rounds. Neither a literal hit nor a preassigned
local owner was assumed in proving necessity.
