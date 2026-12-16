# The three-window comparator with collinear internal duties

Keep the exact three horizontal sevens x=0..6, 1..7, 2..8 and their
cut between 3 and 4. Every other duty can now be **three or four
distinct lattice points on one seven**, in the same four directions
as the game. Every point of the left station is at x≤3; every point
of the right station is at x≥4. Nothing wraps or identifies translates.

Use the [nested comparator](../nested-infinite/README.md) and its
empty-board, Black-first pure blocking rules. The two physical stations
are safe together exactly when **n<m**, so the infinitely many distinct
rows survive. For 1≤n<m they still admit no dedicated complementary
monotone ticket certificate, no matter how large the pool. For n=0<m
zero tickets suffice.

These are prescribed short duties **in addition** to the three true
sevens. A short duty is not interchangeable with its full seven,
and other occupied points may lie between its points. We neither
impose all the other sevens nor prove a new plane density or a
counterexample to arbitrary defense.

The construction has two parts: limit the number of connections
per input point, then route three independent copies of a forcing
tree through real lattice points. Its three-root termination rule
also works as a standalone outcome-preserving replacement.

## Fitting the input sockets

Use the symbols, locks and strict-comparison proof of the sibling
paper. At a gate with incoming lock K (empty at the root), keep
the ordinary duties K+gxy, K+gxp, K+gyq and, only at a j gate, K+xy.
Here + is union. Introduce three intermediate tokens U and their
mates. Charge them by the three guards K+g+u+mate(u). Route the left
child using the prefix U+x and the right using U+y, instead of
K+gx and K+gy.

A selected branch can be activated by the surviving gate pair,
then all U pairs, then all child lock pairs. Conversely White can
protect these disjoint pairs and play the child as if its lock were
already Black. At a premature entry White g kills the local U guards.
At a discarded node its paired K does the same. Two untouched U points
can then be paired to kill the outgoing guards, just as with any other
unreachable lock. At most one point was hit prematurely.

Use the same binary relays as before to share equal leaves. Additionally
send all leaf activations to one common pad lock and B,D,F activations
to one common bX lock. The local part at the five leaf labels is

    A: ab       B: none       D: bcY       E: ac       F: acY .

Use bX when activated, and the common pad pairs when activated. X and Y
are fresh private points independent of the visible a,b,c and pads.
This is exactly the earlier list after renaming: the selected D has
bX and bcY, the selected F has bX and acY. There is only one active
leaf. Its two outgoing relay paths may be charged in either order,
each with private lock pairs. Never close a relay still reachable
from a surviving branch. If the root is itself a leaf, no incoming
lock is required.

A gate lock point occurs in at most 1+4+3=8 duties, and an intermediate
token in at most 1+6=7. A merged leaf has one input, at most one local
duty and at most six outgoing guards. Binary relay locks have at most
two inputs and three outgoing guards. Thus the maximum internal degree
is eight and the largest duty has six points. At x=0 through 8 the
internal degree bounds are

    2 3 2 1 | 1 1 2 2 3 .

## Three trees, one seven-point terminal

The following argument adapts the [earlier bank construction](https://github.com/winddd666/connectplay/blob/5301762efc45dc22c496213260166a9c6c654b57/certificates/g7-w12-original-trace-v1/other-rooted-lines/linear-four/README.md).
The new terminal saves one tree per target; **linearity of the
hypergraph is not required or claimed** here.

For each internal duty E independently make three trees with one
leaf per point of E. Unary nodes are allowed in addition to binary
nodes. Each node has a fresh selector v and mate w. Its duty consists
of v,w and:

* at a leaf, its input point e;
* at an internal node, its one or two child selectors.

At the three root selectors 1,2,3 and four fresh auxiliary points
a,b,c,d (local notation for this terminal only), impose four duties

    12a   13b   23ac   23cd .

The checker tests the following small facts directly by minimax.
With **any one** of these seven points Black and Black next, the
terminal is White. With all roots Black except one White it is Black:
either a or b is forced immediately, or c forks a,d. With all roots
Black and one auxiliary White it is also Black.

### Why arbitrary other duties on the input points are preserved

For a Black attack in the original game, continue playing on the old
points. For each White intrusion into a tree or terminal of E, book a
virtual White on an unoccupied point of E if possible. Other redundant
White moves can be passes; keep every actual old White in the simulation.
No tree or terminal of the first filled original E will have been
touched before that turn. Otherwise E was already protected virtually.
White now has one move. If it affects one tree, charge the other two;
regard the damaged root as White. If it strikes an auxiliary, charge
all three. Else charge all three as well. In a clean tree, taking
selectors from leaves upwards forces every mate: refusing lets Black
finish that node's duty. The terminal wins by the preceding tests.
If an unchanged external duty fills, Black wins directly.

Conversely follow a White strategy on the original game. An extra
White move at an input during new turns need not consume any old turn.
Before a switch, call a node active when all its descendant inputs
are Black. Answer a move in an active node by its mate. If Black
touches an inactive node z, secure a non-Black input e below z (pass
if already White). On a first auxiliary move secure any non-Black
e of E. Such an input exists since the old defense forbids E. Root
nodes were never active, and any node above e was untouched.

In each undisturbed tree the leaf at e is now safe. Ascend its path,
pairing the path child's selector with the current node's mate.
Keep all other node pairs. This frees that root selector. In a tree
triggered at z, do the same strictly below z. At z, if not a leaf,
pair the path child's selector with the untouched member of z's pair.
Above z keep the ordinary pairs. These pairings cover all live node
duties, including at unary nodes. Treat the damaged tree's root as
already Black in the terminal game; the other two selectors are free.
On an auxiliary trigger all three selectors are free. The one-Black
terminal test finishes in either case, without requiring a second
reply. If the damaged root is still used by a tree pair, its real
moves are handled only by that pair, not twice. Thus any surrounding
game not using the new vertices is preserved.

### Why this also preserves ticket feasibility

From any passing pair of local monotone certificates, retain as extra
duties only the forbidden sets wholly within the seam points and
ticket pool of that side. Keep the original local internal duties.
Indeed, in the universal complementary test, when a crossing is
Black one may color **all other private points White**; a retained
set must already witness failure. The local games only got easier.
These extra duties touch no new vertices, so the replacement result
applies in either direction, with the same ticket pool. This transfers
the sibling's ticket lower bound as well as its physical result.

## Layout and verification

Run `python3 -B check.py` with the adjacent pinned sibling checker;
both use only the standard library. The generator
`board(n,m,i=0,j=0)` yields actual coordinate tuples, internal duties
first and the three sevens last. The default bits i=j=0 give the
strict comparison. The sides depend only on their own index and bit.

A wire is a succession of unary nodes: from a selector point to a
fresh selector and mate on the same axis or diagonal, all within a
span of six steps. Thus geometric segments may cross **between**
vertices. Only the listed points are used. A binary node places two
child selectors and its own pair on one such line.

1. At an isolated old point, eight rays each carry three leaf pairs,
   giving 24 independent ports. At the adjacent nine points of the
   seam a fixed joint layout gives 6,9,6,3 | 3,3,6,6,9 ports. The
   checker enumerates both socket tiles, including every skipped
   crossing and every exit, testing disjointness, directions, spans
   and bounds (1,355 and 3,623 vertices respectively). Every exit
   has its own column and ends at y=150.
2. Measure outward u=−x on the left and u=x−8 on the right. The packed
   sockets stay within u≤93. Each isolated tile has horizontal radius
   18 and is translated to u=140+50j. These tiles are disjoint.
3. Give each input connection its own horizontal routing row
   y=156+6k. All vertical wires skip every intermediate multiple of
   six. They occupy distinct columns: the target lanes begin beyond
   all source columns. Thus there is no shared point even when many
   connections cross. Horizontal runs advance at most six, reserving
   the last two points of each step; a remaining distance seven uses
   steps five and two.
4. Each target has a width-60 band, with its three tree centers 12
   apart. Its at most six inputs per tree use offsets 1,−1,−2,−3,2,3.
   On successive multiple-of-six rows above all routing, combine the
   first two and then each next input with the running selector. It
   alternates between offsets 0 and 1; choose any spare mate within
   −3..3. Later inputs skip these rows. Finally the three roots turn
   on separate rows into three new columns and rise to the terminal
   row. The four auxiliary cells complete a run of seven. All these
   steps stay within their own band.

The checker also reconstructs input sets bottom-up, checks one-time
selector use and full vertex disjointness on the smallest stations
and representative routing instances of every rank. The argument
above covers arbitrary lengths, not just these samples. With t=n+m+1,
the input size is O(t); the explicit sparse layout fits an O(t) by
O(t) box and uses O(t²) vertices and duties.

## Fixed-width corollary (proof, not the default layout)

Even the width of the strip can be bounded by a constant, reducing
the number of geometric points to O(n+m+1). Here are explicit, quite
loose dimensions.

Use one layer per recursion step starting at the root. There are three
gates per left step and two per right step. Only the continuing branch
goes to the next layer; the other leaves are at distinct labels in the
current layer. Put the final single leaf in a last layer. For each
possible label (A,B,D,E on the left and D,E,F on the right) route its
activation back towards layer zero through a chain of relay locks:
one per layer, fed by the local branch for that label if present and
the next layer's relay if present. Omit empty suffixes. A last leaf
receives its selecting clause from the preceding layer. At layer zero
use a separate single-input leaf lock after each return chain, then
the same common outputs as before. These are just binary or unary
relays, and do not change activation, retirement or the degree bound.

Each layer has at most 150 old points. Count at most three gates
with 17 points each (five local and two sets of three pairs), four
return locks, four leaf locks, four locks to collect the pad signals,
two to collect bX, five visible cells, two private helpers and two
pad mates. Every input duty touches one layer or two consecutive
layers. Assign it to its highest index. Per layer there are at most
8·150=1,200 assigned duties and at most 24·150=3,600 outgoing wires.

Place the same source sockets in each layer i at height 24000i, the
packed sockets only in layer zero. Relative to that height use routing
rows 156+6k in **source** order (0≤k<3600). The assembly band for
target j in its **assigned** layer i begins at outward coordinate
8000 + 72000(i mod 2) + 60j, with 0≤j<1200. Use relative first merge
height 22002 and terminal height 22062. A point in layer h can feed only
targets in layer h or h+1, even on a logically returning relay: every
wire rises in +y. Its target-column segment skips intermediate routing
rows as before. For a target in i that segment starts no earlier than
24000(i−1)+156 and finishes by 24000i+22062. It bypasses the preceding
assembly in the other parity band. Thus identical bands at i and i+2
have disjoint lifetimes. All source tiles end
before u=8000. Both stations together now fit fewer than 305,000
columns, independent of the compared integers.

