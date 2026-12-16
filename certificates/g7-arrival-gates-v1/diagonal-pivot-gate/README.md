# NE-to-SE gate: two complementary tickets, one live handoff

A three-cell NE guard can replace the old pair without a White stone
on that diagonal. This requires a joint horizontal duty: one station
has a point common to both of its arms, so a real response can wait
for that point. The result separates **two** complementary monotone
tickets, **one** strategy-driven transfer and **two** total transfers
if every spare placement counts. None of these is a new unconditional
coverage percentage.

Run `python3 -B check.py`, standard library. This is a separate optional
rule for the diagonal W10 232/240 ledger. Point labels name the physical
coordinates in the checker. Use E=(5,5), T=(6,−6).

## Actual receipts and concurrency

Take a translate by nE+mT. P and R5 must still be fresh. In O require
White 44 and the guard U={32,38,43} secured. In R4 require White 5;
keep R4's other old duties. Also keep the R2 triple {46,53,59}.
These are usable, for example, after O: 57→56, 38→44 and R4:
17→12, 29→5, with the other stations untouched. U then reduces to
{32,43}. The checker tests these local continuations, not just the
final pattern. Off trigger keep the old game.

Replace these four short promises, retaining all others:

| station | old target | payment of every old seven using it |
|---|---|---|
| P | 10,16,21 | four by White 5; one by U |
| R5 | 28,33,39 | four by White 44; one by R4's 0,11,17 |
| R5 | 27,33,40 | three by H below; two by R2's 46,53,59 |
| P | 9,21 | five by C below; one by the previous station |

Install the hard pair {20,21} in P. This guards the missing SE seven
starting at (−1,4). In addition to the remaining local obligations
require the two crossing targets

    C = A ∪ X     A={9,21}    X={33}
    H = B ∪ Y     B={14,20}   Y={27,33,40}

where A,B are in P and X,Y are in R5. On the NE line p(t)=(4+t,−3+t),
C occupies 0,1,2. Of the six old starts −5 through 0 only −5 fails to
contain C. It contains the **whole** triple at −5,−4,−3, so it is
insured whether the preceding station at −E retains its old pair or
switches to C. There is no debt chain. This works for any collection
of eligible E,T translates within this scheme: the other three receipts
do not withdraw one another's guarantees. If an older commitment needs
the old pairs themselves, do not switch.

A triggered site therefore adds a specific SE copy, while White 44
already hits the horizontal gaps starting at (0,1), (1,1) and (6,1).
These are four distinct missing copies per activated site, including
the three from the seed. Such activations can be arranged at any
**finite** set of sites in the displayed interleavable example, but
not forced on Black.

## Why two monotone tickets, not one

Write juxtaposition for union of points. For complementary ticket ends
x and y, add Ax and Bxy in P, Xx and Yy in R5. If C fills, one end of x
would be Black and lose locally. If H fills then X also fills, so both
x and y must be White in R5; their opposite ends would lose Bxy. Both
local games are safe with all their tickets present together.

Restrict the comparison to monotone local forbidden patterns on real
points and complementary tickets, with an all-colourings implication
for C,H and no extra referee. One ticket fails, even allowing arbitrary
local monotone predicates. In P, 20→21, 25→26 and 14→8 are forced by
ordinary duties. B is then Black, and Black can also take the ticket.
Thus at the minimal real input B neither ticket colour can lose in P.
To protect H, R5 must therefore hold Y hard. In P, A cannot be hard:
Black 21 forces 20 and then 9 completes A. So the input A alone with a
White ticket is allowed in P. This requires X with a Black ticket to
lose in R5. But there Black 33 forces the ticket, then 40 forks 39
and 27. This also excludes zero tickets. It does not exclude another
interactive protocol.

## One actual handoff is sufficient

Let F be the remaining P duties including the new pair, and G the
remaining R5 duties. R5 can hold G plus Y, and 33 occurs nowhere in G.
Until retirement let R5 follow this strengthened policy. In P use the
following recursion, verified by `reserve` on the residual family:

* If F and A together are safe, retire: R5 guards Y and there is no
  further coupling. A White-hit arm needs no more attention.
* Otherwise neither A nor B may be full. Require a single incoming White
  gift to suffice for F,A,B together. After every local Black move,
  either answer locally preserving this recursion or be able to hold
  F without that local response. In the latter case give White to 33 in
  R5, hitting both crossings, then retire.

If R5 takes 33 as White itself, retire to F and G. If Black takes 33
while both stations are live, spend the answer at P's reserved point.
R5 still holds G without responding there; P now holds F,A,B. The
common point was empty before the move, and neither P arm was already
full. This handles arbitrary interleaving. The first handoff retires
both stations, so at most one obligation-driven transfer is used.

## Tight physical test on an isolated activation

Use the four-round example and no other switches. Charge 21→9 in P−E;
39→40, 33→28, 45→52 in R5−E; 57→56 in O−E; 7→6 in R3; and 46→47 in R2.
These are forced by retained ordinary short duties. The NE seven from
p(−4) and the horizontal seven from (2,−1) are now reduced **on the
same play** to C,H. Black 21 in P forces 20, then Black 9 forces White
33 in R5. Conversely, starting with Black 33 in R5 forces an immediate
reply into P, or the same 21→20,9 sequence finishes the NE seven.
The two directions are alternatives.

Starting with these even-sized stations and only this switch, a transfer
makes both vacancy counts odd. Black can exhaust one, forcing a second
off-station reply if actual placements are mandatory. One balancing
filler into the other odd station suffices after retirement. This last
count includes irrelevant fillers and uses finite stations; it is not
the one-handoff cost nor a lower bound shared across multiple overlapping
activations.
