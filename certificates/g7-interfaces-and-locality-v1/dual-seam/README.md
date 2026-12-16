# Two mirrored ports: a strict switch for disjoint real sevens

A station can send the same port for one crossing, but require a **pair**
of ports for another. The opposite station uses the **dual** gate: for
that second crossing either port is dangerous. This is not two ordinary
independent transfers. The example below needs exactly two mirrored points
in the monotone certificate model. It has two **disjoint** real sevens
and only collinear local obligations; in particular it is not a pair of
reverse-nested windows. It does not improve a plane density by itself.

## Gluing rule

In the pure blocking game Black starts and takes one vacant point per
turn; White takes one and tries never to let Black fill a target.
Partition real cells into disjoint finite stations, with local duties and
two-ended crossing targets. Several crossings may use the same seam.
At both ends of a seam put k extra, purely virtual, points with the same
names. A local game treats its copies like ordinary playable cells.
Names from distinct seams are distinct at a station.

Suppose A union X is a crossing, with A on the left and X on the right.
Select a monotone Boolean function f on the virtual Black points of that
seam. On the left forbid A being all Black together with f being true;
on the right forbid X being all Black together with
`f*(T) = not f(complement T)` being true. These are ordinary local
targets: for every minimal true input S adjoin A union S, and analogously
on the right. Choose functions **separately for different crossings,
reusing the same virtual points**. A constant amounts to a hard owner.
More generally it suffices to have monotone local losing predicates
which, whenever a given crossing is all Black, cannot both be false for
any complementary assignment of the seam. All local duties, gates and
incident seams at each station must pass **one simultaneous** Black-first
game, not separate tests.

**Finite networks, including cycles.** Keep local winning strategies.
Feed each real Black move to its home game. Use a recommended real White
move physically. If the recommendation is virtual, mark it White locally
and take the opposite copy as a new Black move; repeat there. Every
transfer uses up a previously untouched pair of copies, which are now
opposite colors. Thus even a return to an earlier station is safe and a
finite network always terminates. A pass or an already real-White
recommendation can be implemented with a spare White stone. Such
unrecorded gifts never hurt: virtual histories have every real Black
move and only a subset of real White stones.

Here is why a crossing cannot be lost **even before its final Black move
gets any reply**. In a hypothetical first violation one endpoint has
just received the last real Black move and is due a White reply; the
other is safe at a Black turn. If the seam is incomplete, complete its
remaining virtual points on scratch copies, alternating as follows:

* At the endpoint due to reply, follow its winning White move. If that
  move uses a free point of this seam, mirror it as Black at the other
  endpoint. Otherwise retain the recommended move on the local scratch
  copy **and also** give White any free point of the seam; mirror just
  that point as Black. There is no need to run any other seam on the
  scratch copies.
* Both local games retain their defenses: the extra White is a gift,
  which can be ignored in a simulated winning history. A later demand
  for an already White point needs no new move. A mirrored Black input
  was still free, and a winning local defense cannot allow that Black
  input to complete a local target immediately.

This is only a contradiction argument, not two real White moves. When the
seam is complete (or if it already was), its Black inputs are complements.
Both real arms were Black all along, so at least one local target is
already all Black, impossible. This also proves the more general rule.

**Countably many stations with finitely many ports per station.** Every
finite target subfamily fits a finite subnetwork; omit unused gates and
treat unused ports as dummies. Therefore a defense exists by compactness.
For completeness, index symbolic replies by finite sequences of distinct
Black points. For a sequence completing a target require that some
earlier reply was a later Black point of the sequence. This is a finite
disjunction of equalities and every finite set of these conditions can
be met on a finite subnetwork. Take a diagonal subsequence of solutions
to increasing finite prefixes, with each reply eventually constant or
escaping every finite set (a pass). Every finite disjunction survives;
replace passes and occupied recommendations by free spares. This gives
existence, **not** an algorithm for an arbitrary infinite cascade.

An online implementation is immediate if every cascade is known to
terminate. A further sufficient case is a doubly infinite nearest-neighbor
chain with periodic finite-state policies and initial states where
transfers in a cascade never reverse direction. Finite edits preserve
eventual periodicity of each tail. On entering an eventual period keep
the incoming port and the position modulo the period. Repetition proves
an infinite purely virtual tail; the outgoing updated local states and
edge colors are eventually periodic, so store the prefix and period,
use a real spare, and continue from the resulting Black-turn states.
Each station in that tail was visited once and replied. This extra
hypothesis is unnecessary for the finite and compactness statements.

## A physical separation

Use the two horizontal seven-windows from (0,0) and (0,1). Number each
station separately, zero-based. Digits in a string denote a set.

    left real core:  (0,0) (0,1) (0,2) (0,3)         duties 012, 123
    right real core: (6,0) (5,0) (6,1) (5,1) (7,0) (6,2)
                                                      duties 014, 025

Pair every (x,0) to (x,-1) and every (x,1) to (x,2) for x=1,...,4.
Keep x=1,2 padding on the left and x=3,4 on the right. These eight
hard pairs bring the board to **26** cells. All local obligations are
collinear. White can respond by pairing whenever Black touches padding.
Conversely Black can first occupy all eight on-window pads, forcing
their mates. Thus the two physical 3+4 cuts reduce to **singleton**
left arms A=0, B=1 and right arms X=01, Y=23 on the ten-cell core. The
two losses are AX and BY (juxtaposition denotes AND). No phantom
intersection or simultaneous identification of different real cells
is used.

With virtual p,q, add the following local targets:

    left   A p, B p q            right   X p, Y p, Y q

The gates are p and p AND q, dual to p and p OR q. Both local games
are White, so the disjoint sevens are defended simultaneously. A
transfer can return across the same seam on its other port.

**Why one port is impossible.** Allow even arbitrary monotone local
losing predicates on contacts and one mirrored point p. A hard A is
impossible (a singleton), so on the AX-only input where p is White on
the left, the right must forbid X p. At B alone with p Black the left
cannot forbid B p: the left game with 012,123 and 1p is Black. Thus
with p White on the right the right must forbid Y alone, hence hard Y.
But the right duties plus X p and Y are Black. This argument examines
minimal true inputs, so mixing contacts cannot avoid it. Padding can
be precharged locally. The same argument excludes giving each window
its own independent ordinary port, or choosing hard owners or sharing
one ordinary port: B cannot even take a soft duty; the right must take
hard Y and at least soft X. This is **not** a lower bound for arbitrary
one-bit interactive protocols.

Run `python3 -B check.py` (standard library only). It checks the physical
coordinates and ten-cell joint game, all monotone contact-and-port
predicates with 0, 1 and 2 ports, and all ordinary constant/shared/
independent one-port assignments. With two ports only two gate pairs
pass, the relabelings of the construction. The composed policy is
replayed on all 3,840 core Black histories, with 46 two-hop replies in
the unfolded prefix tree. The padding interleaving formula covers the
26-cell game without enumerating its 51,011,754,393,600 histories.
