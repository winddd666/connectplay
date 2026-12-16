# A low-load interface at 232/240 and a sparse obstruction

**Model.** Empty infinite square lattice. Black claims one free point first;
White blocks one per turn, anywhere (a pass is harmless). A target is lost
when all its points are Black. “Guaranteed” means safe on **all** histories
of a single strategy. Losing several guarantees need not happen in the
same play. Directions are H, V, NE, SE. A true seven is seven consecutive
points in one such direction. ES here is the sum of 2^(-size) over
inclusion-minimal local duties. It measures the chosen description, not an
intrinsic threshold for winning.

**Results.** This is a decomposition of the W10 construction of
`g7-bounds-and-constructions-v1/constructions/verify_phase1.py`, not a
higher record. Its two 12-point switches each admit a 6+6 buffering
interface. Every half has ES 1/2 internally and 7/8 **including** the two
ports. Each port sends at most one White move across that cut. Two
transfers in opposite directions are sometimes necessary on the *same*
history. The resulting guarantee is the same set of 232/240 actual sevens.

Even when just **24 of the 48** old duties survive, distributed over
connected components of ES at most 1/2 and covering only 125/240 directly,
232/240 is an exact density ceiling. The other obligations, allocation of
windows, partition used by White and communication are completely free.
Thus low ES alone does not eliminate the charging mechanism. No ceiling
for unconstrained seven-in-a-row follows.

Run `python3 -B check.py`. Only the standard library is used. It checks
explicit local response rules, literal translated windows and forced
scripts for all six axial and twelve diagonal obstructions.

## Plane coordinates

Each character denotes a point, with a,b for 10,11. Use translations
(6,-6),(5,5). In this order the origins of A through H are

    (4,2) (4,-3) (2,5) (1,0) (0,2) (0,6) (3,2) (3,-3).

A's offsets in point order are

    (0,0) (1,1) (1,0) (2,0) (0,1) (0,2) (-1,1) (1,-1)
    (3,0) (4,-1) (1,-2) (2,-1).

B transposes x and y **in these offsets** (so B is relabelled relative
to the source). C through F take the first eight offsets negating y.
G,H use (0,0),(1,-1). For a point (x,y) take
k=floor((x+y)/10), r=x+y-10k, t=(x-5k) mod 6. The 60 representatives
(t,r-t) are each used exactly once. For a window, group its points by
both tile name and the actual displacement from the matching offset;
different translates cannot pay even if their labels match.

## The two ports

Each A,B carries the following old obligations, partitioned at
L=012456 and R=3789ab:

    L internal: 01 045 146             R internal: 89 8ab 79b
    crossing: 15|3   02|38   12|7a

Use two separate virtual ports p,q on each side. Ordinary local games:

    L: 01 045 146   15p 02p 12q
    R: 89 8ab 79b   3p 7aq

38p is redundant because of 3p. This strengthens 0238 to 023 without
losing any old seven. A port is an ordinary point in its local game.
When a local policy answers White on a virtual port, record it there,
treat the corresponding unplayed port at the other half as the next
local Black move and deliver the reply there. Continue if it is another
virtual reply. Each step uses a fresh port on both sides; two ports
suffice to terminate. The real halves are disjoint, and all assignments
respect their own histories. If a crossing target became fully Black,
each corresponding contact would be full; at the last Black point of a
contact its local port must already be White or be taken immediately,
else the virtual game would be lost in one. Both ends of one port cannot
be White. Equivalently, immediately before the last physical Black move,
the completed opposite contact already has a White port; the Black port
on this side then forbids completion. Local games allow virtual passes;
one can also extend local pairings arbitrarily to fill unused points.

For L, on Black 0 take 1 and pair 45,2p,6q. Otherwise take 0 and use
46,5p,2q replacing Black's first point by 1 if it is in a pair. For R
pair 3p independently. On its six remaining points answer 8 with 9 and
pair ab,7q; otherwise answer 8 and use 9b,aq replacing Black's point by
7 if needed. These rules are nonanticipating. The four C–F rings have
duties 01 023 135 045 146 127 067 and use the same center trick as L
with complementary pair lists 23,45,67 or 35,46,27; G,H guard 01.

**Why the grouping matters.** Among partitions of these three requests
into common private-marker tests, the displayed partition is unique.
If requests 1 and 3 share p, Black 1 forces 0 on L, then p forks 5 and
2. If 1 and 2 have distinct p and q, Black 3 forces p on R, then 8 forks
9 and q. This does not classify arbitrary multi-bit protocols.

**Why two real transfers are sharp.** Keep the nine original A duties;
no local-response restriction. Black 1 forces White 0. On Black 2,
White must answer among 789ab: otherwise Black 8 forces 9, then a forks
b and 7 (7a is now needed because 1,2 are Black). In particular 3 is
still vacant. Black now plays 3, forcing White 5. The last two replies
cross L to R and R to L. An arbitrary number of fresh A copies can be
used successively. This lower bound is for the duties, not for the real
windows alone.

The six internal duties plus C–H give 206/240 direct windows. Adding
p gives 224/240 and adding q gives 232/240 (57,57,60,58). For example
the second step counts distinct windows, not just clauses. The missing
start representatives are H (0,7),(1,1),(0,1); V (3,-1),(2,5),(2,4);
SE (5,3),(5,-2).

## The sparse wall

For the upper bound require **only** these duties on every translate:

    A,B   01 146       89 8ab 79b
    C     01 045 127
    D,F   01 023 067
    E     01 023 146
    G,H   01

These are observation constraints, not response territories. Disconnected
A/B parts have ES 3/8 and 1/2. C–F have 1/2 and G,H have 1/4. Direct
counts are (28,19,30,48).

**Charging script.** A pair 01 lets Black occupy 0 for free in tempo:
the answer must be 1. If 023 is also guarded Black can then take 2 and
force 3, or conversely. Several disjoint residual pairs may be used this
way. In D or F Black can occupy both 3 and 7 by 0/1,3/2,7/6. A or B can
be charged on 9b by 9/8,b/7, or on 6 by 1/0,6/4. These are actual local
coordinates. A different White reply anywhere lets Black finish the
threat on the next move.

Each missing axial seven can be charged outright or down to one
remaining 7b in A/B. In the latter case Black 8 forces 9, then b forks
a (the duty 8ab) and 7 (the real seven). This excludes all six axial
gaps independently, with no appeal to an assignment of the seven.

Along a missing SE line the real sequence, up to reversal for B, is

    ... 5 1 3 [7 3 2] 5 1 3 [7 3 2] ...

Here 513 are A points, 73 belong to F, 2 to C; after reversal B uses
D,E instead. Each bracket is independently chargeable. The gap starts
at 1. Consider it and **any one** of its shifts −4,−3,−2,+2,+3,+4 on
that line. Charge the two 1's by their paired zeros and the needed
bracket points. The gap now requires the two neighboring points 3 and
5 on opposite sides of a bracket. The shifted seven requires either
the left 53 or the right 53 in a single tile. They intersect in exactly
one point. Black takes it, forking two distinct real seven completions.
The checker replays the relevant coordinates, including shifts that
cross the period cut. Every one of the 18 attacks takes at most 14
Black moves including completion, from the empty plane.

**Counting without periodic White play.** Each guaranteed SE gap forces
six different formerly credited sevens to be unguaranteed. Each old
seven is charged at most twice: (6,-6) is a period, so opposite shifts
−4/+2, −3/+3, −2/+4 pair up, and the two gap families are disjoint.
Thus if K added gaps and M missing old windows are counted by starts
in an N by N box, M ≥ 3K − O(N). The guaranteed count is therefore at
most (232/60)N² − 2K + O(N). Divide by 4N² and take the limsup.
Finite changes at zero density need not lower it. The construction
above attains the bound. To go higher one must break some of the thin
duties, not merely reassign the 115 windows they do not cover.
