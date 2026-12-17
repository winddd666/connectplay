# Two nested cuts: two complementary points always suffice, and are sharp

On one straight seam, sliding a seven one step shrinks the left arm while
growing the right arm. For **two** such windows, every finite certificate
using monotone local duties and complementary virtual points can be
replaced by one using at most two points. One point really can fail,
even though a single useful physical handoff suffices in the example.

This concerns certificates on a dedicated pool, not all online strategies,
not pools shared across unrelated seams, and not a density increase.
Three or more nested windows need a separate argument.

## Model and reduction to a score

Black moves first; White blocks, with passes permitted. Two boards have
fixed internal duties (arbitrary forbidden Black subsets). The crossings
are A union B' and A' union B, where A is contained in A' on the left
and B in B' on the right. On each side add some monotone forbidden
Black configurations on its real and virtual points. Both local games
must be White. For each crossing occupied by Black, **every** complementary
full coloring of the virtual copies must violate some local duty.
The finite pool is dedicated to these two crossings; other internal
duties do not use it.

Such a certificate gives an actual defense. Play the local reply; a
virtual reply counts as Black on the opposite copy, and continue there.
Each transfer consumes one point. If a real crossing were ever filled,
complete the tickets on scratch paper, starting on the side owing a
reply. Follow its policy; when it chooses a real point or passes, award
it any free virtual White point as well (extra White can only help).
Mirror that point and continue. This yields a complementary completion
avoiding both forbidden sets, a contradiction.

Evaluate the left forbidden predicate with just A black, then just A'
black, obtaining g <= h on Black ticket sets. Keep only the internal
duties and the implications

    A all black and g      forbidden
    A' all black and h     forbidden.

By monotonicity these are necessary. On the right the two gates for B
and B' must include h* and g*, respectively, where u*(X) = NOT u(X^c).
It is enough to keep precisely those dual gates: the two crossings are
still certified. This argument also covers mixed extra predicates.

Write the left ticket score as g+h in {0,1,2}; the right score on X
is 2 minus the left score on X^c. Score 1 prohibits the larger arm,
score 2 the smaller one (and therefore both). The claim is a compression
of this pair of dual scores.

## Winning as first or second on the isolated pool

Play to exhaustion on the available tickets alone. For a threshold
(g or h) use the following types:

* H: Black can attain it even if White starts;
* S: the first player wins (Black attains it, White prevents it);
* N: White can prevent it even if Black starts.

Monotonicity rules out a disadvantage for the starting player, by
strategy stealing or allowing passes on both sides. Types are ordered
N < S < H. Duality exchanges H with N and preserves S.

Here is the simulation convention used throughout. To prove that an
original White game stays White after replacement, suppose Black wins
the **replacement**, then simulate that attack in the original.
Real moves copy across. When a threshold has type H on the remaining
tickets, consider it secured: if White plays a ticket instead of a
real move, Black may immediately reply on the pool to restore H.
The two moves are then internal and abstract White is still to move.
Once true it needs no maintenance. As soon as the associated real arm
is full, Black can finish the threshold even if White starts. Wasted
White moves can be treated as passes. All internal exchanges terminate
since each consumes tickets. Thus an H threshold alone may be made
hard, and an S threshold alone may be replaced by a single ticket:
when abstract Black takes it, play the first winning move to secure H;
when White touches the pool first, assign White the abstract ticket
and forget that threshold.

For a pair of types write the smaller-arm type first. In HH or NN
use a hard smaller arm on one side, no gates on the other. In NH
on both sides make the larger arms hard. In SS on both sides use one
shared ticket on the smaller arms, by the single-threshold argument.
Only A0=SH versus B0=NS remains.

## The two possible normal forms in the mixed case

On a restricted A0 pool define P recursively: **for every White ticket
move leading to B0, there is a Black ticket reply leading to A0 with P.**
On B0 define Q: some Black ticket move leads to A0 with P. The recursion
decreases the free pool. By induction P(f) iff NOT Q(f*) for an A0
score f: the White moves to B0 correspond exactly to the dual Black
moves to A0 and the child predicates are complementary.

* If P holds on the A0 side, replace its gates by (x, true); use
  (false, x) on the B0 side, which only keeps the S large arm.
  Before x is taken, maintain A0 with P. Abstract Black x is simulated
  by securing the smaller threshold, hence both. If original White
  plays on the pool, the smaller threshold either remains S, in which
  case immediately secure both by a Black ticket move, or becomes N.
  In the latter case, if the larger threshold remains H, record abstract
  White x and maintain only H. Otherwise the restricted pair is B0;
  by P reply internally to restore A0 with P. The old H cannot drop
  below S in one White move. This exhausts the cases.

* Otherwise use (x, x OR y) on A0, and (x AND y, x) on B0.
  On A0, abstract Black x secures both. A White ticket first counts as
  White x; the larger threshold is still at least S, enough to simulate
  y. On B0, White touching the pool first counts as White x and removes
  both obligations. For abstract Black x, use Q to reach A0 with P.
  The remaining abstract obligations are exactly (y, true), already
  treated above. On either board abstract Black never needs to take
  y while x is free: exchanging x and y after that move can only help
  Black, by the displayed formulas.

These are dual replacements in every case. The proof has no bound on
the original finite ticket count. The checker additionally compares
every score with its normal form by a direct move simulation up to
four points (3, 6, 20, 168, 7581 monotone scores).

## Sharp example: two neighboring literal horizontal sevens

Use the row y=0 at x=0 through 7:

    b   a   2   3   4   5   v   w
                  |
           left   |   right

Cut between x=3 and x=4. Give each of the four numbered pads its own
mate immediately below as a hard pair. Add d=(7,1), c=(8,2) on the
right and require wd and vcd, both collinear. Select the two true
seven-windows starting at 0 and 1; we do not require every other
seven near this diagram.

The pads can be paired independently; conversely Black can take all
four, forcing their mates, so they cannot improve the local certificate.
This remains true for mixed monotone predicates: just restrict them to
this charged position. The residual arms are a inside ab and v inside
vw. Use ax and aby on the left; vxy and vwx on the right. The two
local games are White by direct minimax. With one ticket the right
cannot guard vw hard (Black w forks d,v), nor v even with the ticket
(Black d forces w, then v forks c and the ticket). Thus the left
must guard ab hard, and a at least with the ticket. Black a forks
b and the ticket. This excludes every one-ticket monotone predicate.

The actual worst-case number of useful real cross-replies is **one**.
After local pad play, first core Black, White reply and residual pairs:

    a  v   wd
    b  a   wd vc
    v  w   cd ab
    w  d   av
    d  w   vc ab
    c  d   av

Only one initial reply or residual pair ever crosses. Conversely
charge all pads then take a; a local White b or pass permits Black w
to fork d and v. If every physical cell must be filled, both boards
start even, so a second crossing is necessary by parity and sufficient
by pairing the unused points, with at most one mixed filler pair.

Run `python3 -B check.py` without external dependencies.
