# A real staggered chain requiring the exceptional nested switch

The two overlapping vertical sevens on every seam here cannot be
assigned to fixed local guards or ordinary private-point transfers.
One side can handle either of its two jobs separately, not both
simultaneously. The other side sometimes frees a reply, and whether
this happens before the opposite board is touched is decisive. This
is the exceptional **1+ / X+** interaction of the nine-type
`nested-bridge` theorem, on a bi-infinite chain of 25-cell stations.
There are no padding cells on the real board.

With 21 specified short duties per station this gives **85/100**
real seven-window orbits and permits **no single extra real window**
if all those duties and all those seams remain. If only the 21 duties
remain, the exact maximal whole-plane density is **86/100**. The
maximizer below *loses* both seam orbits, so it is not an improvement
by inclusion. In particular it has fewer complete windows within a
width-ten band. Neither construction is a superset claim about the
different unshifted straight grid or a solution to seven-in-a-row.

## Geometry and accounting

Black and White alternate claiming one point, Black first. White must
prevent Black from completing a prescribed set, not make a line of
its own. On the full integer plane station (a,b) is the translated
five-by-five square at (5a+b,5b), labeled in rows from bottom to top:

    k l m n o
    f g h i j
    a b c d e
    5 6 7 8 9
    0 1 2 3 4

A text string denotes a local set. Define G0 as

    26a abc 28e 49e hij dhl agm din 0123 1234 6789
    37bf 17dj 5bhn 05afk 48cgk 16bgl 27c klmn 06c

Define G by adjoining klm, 05af, 9dh. This keeps every old obligation:
the first two imply klmn and 05afk respectively. There are now 21
inclusion-minimal duties. The new windows over G0 have relative starts
(0,1,4), (1,1,2), (3,2,3), writing (direction,x,y), with directions
(1,0), (0,1), (1,1), (1,-1) numbered 0 through 3. At every station
use the following names for additional true sevens. Lowercase strings
are complete fragments, not quotient-board incidences.

    name   relative start     here        neighboring station and fragment
    E         (1,2,1)         7chm        (a,b+1) 16b
    F         (1,2,2)         chm         (a,b+1) 16bg
    L         (0,2,1)         789         (a+1,b) 5678
    V         (1,1,1)         6bgl        (a,b+1) 05a
    D         (3,1,2)         37b         (a+1,b-1) 8cgk

A station is one fundamental cell of (5,0),(1,5). Relative starts
0..4 in both coordinates represent every orbit exactly once. The
rectangle 0 <= x < 10, 0 <= y < 25 is also a period, containing ten
copies of each orbit. A seven is inside the width-ten strip when
it is vertical or x < 4. Each vertical orbit has ten such copies,
each other orbit four. **Inside** is a count of such windows on the
assembled plane, not a claim the strategies use no points beyond the
ten columns.

    guarantee       H   V  D+  D-   plane          inside 10 x 25
    G0             23  19  21  17   80/100 (80%)   434/550 (78.91%)
    G              24  20  21  18   83/100 (83%)   452/550 (82.18%)
    G plus E,F     24  22  21  18   85/100 (85%)   472/550 (85.82%)
    G plus L,V,D   25  21  21  19   86/100 (86%)   470/550 (85.45%)

The first two rows count direct containment of the specified duties.
The next two count those plus the stated windows. `windows.json` lists
the missing orbits and literal inside starts in the last two rows.
Nothing is inferred from a merely nonempty projection.

## Proof of the chain

Use the exact substitution theorem in `nested-bridge`. Here is the
part needed here. At Black's turn and with arbitrary local obligations,
H(T) means White can also prevent Black taking T. S(T) instead appends
a fresh private cell to T, playable by **either** side. A failed S is
denoted N. A single crossing window is defensible exactly when a
fragment is H or two different fragments are at least S, assuming
individually defensible boards. Indeed N lets Black charge the entire
fragment while pinning every White reply including the last, or win on
the original duties. In a failed S test Black may postpone taking
the private cell by exchanging it with a free point of T: all other
residual targets stay unchanged or shrink. An outside White reply is
then simulated by taking the private cell. Conversely two S ends
simulate one another, spending a recommended private move on a free
point of the other end if still needed.

For two reverse-nested targets (long here plus short there and vice
versa), the exceptional compatible pair has these coarse tests:

* 1: cannot H(long) or S(short), but can S(long).
* X: can H(long) and S(short) separately but not in a single game.

For these types a further plus sign is needed on **both** sides.
As long as the pair is unresolved, on each attack White can either
safely skip the local reply and take a free point of the opposite
short, killing both targets; or reply locally and arrive at an
already compatible pair or preserve the plus condition on fewer
cells. If neither is possible, departure loses locally and all local
replies lose. The full residual recursion and proof, including the
empty-short case, are given in the theorem. In particular, among
boards failing H(long) and S(short), a win against a canonical X+
identifies exactly 1+. Among boards failing simultaneous H(long)
and S(short), a win against a canonical 1+ identifies exactly X+.
These are exact replacements against any finite remainder when only
the two nested windows cross the cut.

In our grid long and short pointing up are 7chm and chm; pointing
down they are 16bg and 16b. Even G0 has the following **losses**
for White, certified by `no_hard_long`, `no_soft_short`,
`no_simultaneous`:

    H(7chm) fails; S(chm) fails; H(16bg) and S(16b) together fail.

Now take G and attach **both** replacements at once. In capitals
the fresh virtual points U,A,C,J,R,B are 25 through 30. Below, the
canonical 1+ has U, UA as its short/long, internal AC and UCJ. Above,
the canonical X+ has R, RB and no internal obligations. Test the 27
targets on 31 cells:

    G plus 16bgU, 16bUA, AC, UCJ, 7chmR, chmRB.

The exact solver returns WHITE. Removing either attachment can only
help. The losses above persist under strengthening. Hence the actual
upward type is 1+ and the downward type X+, even when the opposite
surrogate is attached. Eliminate along any finite column from bottom
to top: the processed portion sends precisely 1+ at every step, and
the final station wins. Different columns are disjoint for these
duties. This is a proof for arbitrary interleavings, not just play in
the elimination order. Existence on the infinite columns follows
by the finite-prefix compactness argument of `nested-bridge`: for each
finite distinct Black sequence filling a target, at least one earlier
reply must coincide with a later Black point. Any finite set of these
constraints is feasible on finite columns. Diagonal subselection makes
each reply stable or an escaping pass, preserving all these finite
disjunctions; a pass or an occupied recommendation can use any free
spare. No bounded-time online implementation is asserted.

Why not simply use ordinary transfers? The lower short chm is N, so
F needs the upper 16bg hard. The lower long 7chm fails H, so E needs
at least a soft 16b on that same upper station. These two requirements
together fail. The obstruction already applies to one isolated seam.

## Conditional bounds without predetermined owners

Assume only G in every station. White may share all history, move
between any stations, and choose no predetermined responsibility for
a window. A window is guaranteed if the same strategy prevents it
over **all** Black histories.

1. G directly gives 83 orbits. Of the 17 remaining, 12 are impossible
   even as single real copies under G. The checker splits each into
   complete fragments. Every fragment fails S except at most one
   which fails H. The single-window criterion applies to the disjoint
   stations. This leaves exactly E,F,L,V,D as candidates.
2. V at (a,b) and F at (a,b-1) conflict. The upper 05a fails S so
   the central 6bgl becomes compulsory. The lower chm fails S so
   the central 16bg is compulsory. `V_below_F` refutes the joint test.
   Here and below a leaf is eliminated against the *whole remainder*
   of the finite subproblem; no response is assumed local.
3. D at (a,b) and E at (a,b-1) conflict. Its southeast 8cgk fails S,
   forcing 37b. The lower station's 7chm is S but not H, thus a
   private extension of 16b remains. `D_below_E` refutes the result.
   The helper stations are distinct. The same D also excludes F
   below and E here, by `D_below_F` and `D_here_E` respectively.
4. Thus V and F can contribute at most one per station after shifting
   by one level, as can D and E. L contributes at most one. Hence
   **86/100** is an upper density, even for aperiodic assignments:
   on a large square the shift and bounded station footprints contribute
   only a boundary term. It is attained by independently defending
   G plus 789, 6bgl, 37b in each station. The 21 minimal targets of
   this different game pass the second positive test.
5. If E,F are retained everywhere, V,D are already excluded. For L,
   keep just E,F here and E in the eastern column together with E or
   F immediately below that eastern E. At the left end collapse the
   upper neighbor to X+. Then `L_left` proves 789 fails H. At the
   right end collapse its upper E to S(7chm) and the lower E or F
   to S(16b) or H(16bg). Tests `L_right_E` and `L_right_F` prove
   5678 fails S in those respective games. All private points are
   distinct. The left and right clusters are in distinct columns.
   Their only remaining crossing L is lost by the single-window rule.
   This excludes every one of the 15 missing orbits individually,
   not just the simultaneous addition of a whole orbit family.

Each negative argument uses a subset of the claimed duties and true
windows. Ignoring other duties helps White, so a loss remains a valid
obstruction; no additional window has been silently imposed. These are
not upper bounds once the short duties are changed.

## Reproduction

Run `python3 -B check.py` with Python 3.10+ and a C++17 compiler. The
checker recomputes the real starts, reads 39 small negative games
(1,903 nodes), and solves the two positive games. An attack row is
[Black point, target index or -1, child indices...]. At an internal
node the intersection of all child future supports is empty, so some
child avoids any given White reply for good. Previously played Black
points cannot recur; leaves complete their stated target on every
parent path. Local games with proxies are exact cut tests, not literal
plays of a virtual point on the plane.

The C++ solver uses exact live-target and Black masks in its cache;
collisions only evict results. If a goal has one free cell at Black's
turn, Black wins; after a Black move White must hit every such goal.
Otherwise every relevant White move is available. A post-Black
potential strictly below one, summing 2^(-number of free cells) over
live goals, suffices for White: its move of greatest incident weight
removes at least what the next Black move can gain. All weights are
scaled to integers and equality is not pruned.
