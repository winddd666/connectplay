# A switchline: three stations can share one real transfer

The missing SE pair can be turned without a pair of preoccupied 50s
at every step. Extend three local guards through real points of their
neighbors, then treat the last two NE windows as distinct contacts.
A station can shut its left **or** right seam, not both. By waiting for
the first request the middle of three stations can retire both seams
after one real transfer.

This is a conditional extension of the diagonal W10 232/240 blocking
strategy. It does **not** increase the unconditional density. Run
`python3 -B check.py` (standard library). The numbers below are point
labels from the checker, not identifications of different physical
points.

## What is exact

On an activated open line of n consecutive stations (n positive) require
the new internal duties F below and all old literal sevens. A station
is 32 points, with 30 empty at activation. A transfer means a physical
White reply in a different station from the Black move. Local replies
and passes cost nothing. No third party can insert free White stones;
histories may be shared. The lower bounds allow all legal White replies
in the indicated model, not just our ticket policies.

| quantity minimized | sharp value |
|---|---|
| undirected station links which have to be available in advance, arbitrary graph | floor((n−1)/2) |
| worst number of actual transfers in a play, even allowing arbitrary jumps | floor(n/3) |
| worst transfers when every response must be placed and the line played out, arbitrary graph | 2 floor(n/3) |

These are separate optimizations. The last row concerns play confined
to the finite line, including fillers. In particular neither a reserve
nor an arbitrary remote prepayment is a cost-free gift.

## Physical activation

Take E=(5,5). At each translate along E let a station be P, R5 and O.
Have only **36 Black, 49 White** in O and all of P,R5 fresh. Before the
first station require actual White 49 and 50 in the preceding O, with
its original duties retained. That starter is possible by 37→49,
43→50. Each 36→49 is a safe first reply even if we never switch.
The activation can be arranged for any finite n but is not forced on
Black. Keep all other stations' original duties. Do not mix withdrawals
from other optional constructions.

Remove the seven duties in the table from each station. Keep all other
duties; add the pair {21,22} and the following guards. Juxtaposition
denotes union:

    Z = {2,14,26}       T = {38,50}
    C = {9,21,33}       D = {22,28,33,39}
    J = {14,20,27,33,40}

| original duty | payment of every old seven through it |
|---|---|
| P: 9,21 | five by C; one by the previous C or the old pair |
| P: Z | three by ZT; two seam windows below |
| P: 2,8,15,21 | three by extending through 28; one by preceding White 49 |
| R5: 28,33,39 | four by D; one by extending through 44 and 50 |
| R5: 27,33,40 | three by J; two by R2's unchanged 46,53,59 |
| R5: 40,45,51 | four by extending through 56; one by R4's unchanged 12,23,29 |
| O: 38,44,57 | four by extending through 51, already inside the span |

The extended guards in the table, C,D,J,ZT, the new pair and retained
local duties define F after the seed. The checker reconstructs all 34
incidences in physical coordinates. For example C occupies offsets
0,1,2 on (4+t,−3+t), and the seven at start −5 contains the entire
previous triple. For the missed SE windows, White 49 hits starts (5,3)
and (−1,9), and {21,22} guards (5,−2). This gives 3n distinct specified
copies along one such line; the first two are the same class at
different locations. Do not add those counts across parallel lines
without deduplicating.

## The actual seam, and the links that must be available

Put p={14,26,38,50}, q={2,14,26,38}, r={26,38,50}. At a seam the
two outstanding sevens along y=x−4 in the right station's frame are

    start x=−2:  left p  ∪  right Z
    start x=−1:  left r  ∪  right q .

At the initial boundary both contain the starter's White 50. For an
internal seam either **close** it (left protects p and right protects q)
or **open** it with one ticket (left protects T with its private ticket
point y, right protects Z with x). Both windows contain left T and
right Z, so this last contact suffices.

A ticket point belongs to only its one arm. For a local strategy that
wants to reply on the ticket, play on any still empty real point of
that arm instead if possible: this deletes the same duty and cannot
hurt. Only when Black has filled the arm do we actually consume the
ticket, sending a virtual Black to the opposite end and using the real
reply there. No stable state can leave the real arm full behind an
unused ticket (it would leave a singleton loss). An incoming ticket
cannot fill another real arm. Hence no forwarding is needed, and the
other arm was not full when the transfer started. Retire a dead
contact on both sides; the remaining hard duties stay protected.

The checker finds F safe with each of p+Zx, q+Ty, Zx+Ty. Thus **any
matching of closed seams** works. Conversely, if two consecutive
seams are closed and jumps are forbidden, attack their three stations.
F together with r is Black, as is F together with Z. Attack the left
station until r fills, then the right until Z fills; each attack works
against any local replies or passes, or a duty has already failed.
Now the middle must guard q and p together, impossible by the F+p+q
test. This argument used only actual windows at the seams.

More generally, each consecutive triple must contain a permitted link
with both ends inside it: otherwise the same attack works, since any
reply outside the triple is a pass there. A link covers at most two
triples, so at least ceil((n−2)/2) are necessary. Opening the even
seams (numbered starting at 1) attains the bound.

## Why a triple needs only one actual transfer

Partition into triples, putting an extra singleton at one end for
remainder 1, one at **each** end for remainder 2. Close the seams
between parts. In a triple, give the left wing q+Ty and the right
wing p+Zx in addition to F. A singleton holds p on the left end or q
on the right. The middle station reserves its one possible transfer
for either direction, with arms a=Z and b=T.

The checker proves this sufficient recursion on residual duties:

* If both arms can be held hard, retire. If one is hit or already
  protected by a surviving hard duty, only the other needs its usual
  single ticket.
* Otherwise no live arm may be full. One incoming White move must
  suffice to hold **both** arms hard with F. This is what the middle
  does if either wing sends first. That wing has spent its ticket;
  the other wing no longer owes the contact.
* For each local Black move either answer locally preserving the
  recursion, or be able to hold F and one arm without a local reply.
  In the latter case spend the reply on the **other** wing, which
  hardens its own arm by responding to the virtual Black. This also
  ends the coupling. If already paid on that wing no transfer is needed.

Independent components with no arm may play separately. No arm is
ever demanded of a wing that has previously spent a ticket: the first
transmission retires the whole triple. The offline check need not know
which of the three stations is visited first.

For the matching lower bound, attack disjoint consecutive triples one
at a time. If a triple already received a real transfer, credit it to
that triple. Otherwise it is untouched and the preceding three-station
attack forces an internal transfer (moves out of the triple are passes).
Charge each transfer to its destination only. This gives floor(n/3),
even with unrestricted jumps.

For mandatory placement, even on an arbitrary graph, we can count
**distinct stations touched** by transfers. Here is a general lemma.
In a winning Black attack on F plus one extra arm A, always keep playing
on that station. A White move outside before A fills must leave F
itself lost. Otherwise White could instead take a still empty point
of A, deleting A and only improving the safe remainder of F. Thus
only the **last**, arm-filling move can release a reply elsewhere.

Process the same m=floor(n/3) disjoint triples, skipping those already
prepaid from outside. On a fresh triple, force r on the left. If the
last response enters either of the other two stations, stop on this
triple: two stations have been touched. Otherwise force Z on the right.
The last response must now go into the middle, since r and Z are full
and the middle otherwise faces F+p+q untouched. Thus the right and
middle have been touched. If this fresh triple made an advance payment
to a later triple, it could only have been from the left; in that
case **all three** stations here were touched. A skipped triple already
has one touched station and is charged to its distinct earlier donor
triple, which has one extra. In total at least 2m stations were touched.
On play-out each touched station has even transfer degree, since its
30 vacancies have all been filled and local turns use two. Summing
degrees gives at least 2m transfers.

Conversely the one useful transfer in a triple leaves two odd stations.
After retirement use local harmless fillers, except that when the first
odd station runs out on a Black move, put its filler in the other odd
one, along the same link. Before retirement any irrelevant extra local
White can be treated as a move in advance. This proves the third row.

## Continuing the line

For batches of three, retain p at the right end. A later adjacent
batch of three with qualifying seeds can be appended: the previous p
and new q close their common seam; the previous 49 and C are still
protected. No future Black play is presumed. This is online for every
finite history, not an infinite preparation at time zero. The same
local rules on a formally pre-seeded line of triples also need no
infinite chain of replies.

The ordinary local solver uses exact minimax, removes supersets, splits
disjoint components and plays forced pairs. Two points private to one
target can be paired off. For a two-point target with one private end,
Black can take the other first to force that private response; conversely
reserving the pair and treating the shared end as already Black is safe
when the residual is safe. Only the ordinary solver's negative results
are used. A failed search for a reserve would not be an impossibility proof.
