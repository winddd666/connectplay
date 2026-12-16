# Delayed matching and adaptive ES: a geometric obstruction

Run `python3 -B verify.py` here (standard library, Python 3.10+). All
coordinates are physical; the game is pure blocking, one White per Black,
four directions. A switch means that *after* any observed history, when
Black is to move, White can certify every surviving window by assigning
to it a still-empty duty it contains. No partition, owner, or prescribed
move is fixed before that history. The lemmas obstruct specific certificates,
not arbitrary strategies, and never imply a Black win.

## 1. Even freshly chosen elementary ES blocks have the 3 per cell barrier

Partition any subset of the empty sites however desired into disjoint
blocks. Give each block arbitrary distinct local duties with local
Erdős–Selfridge sum `sum(2^(-|D|)) < 1/2`. This is the classical sufficient
budget *before* Black, not a claim about all positions where the greedy
rule works. A pair by itself qualifies. One duty may certify many genuine
seven-windows, including windows crossing arbitrary boundaries. Even if
one chooses these duties afresh at the switch, a block of n cells certifies
at most **3n** different windows, sharp for one adjacent pair.

Proof. Discard unneeded duties; assign each covered window exactly once.
Every useful duty lies on exactly one line and has rank k between 2 and 7.
Measured in units of 1/128, its cost is 2^(7-k), and it pays at most 8-k
windows (no more than its cost). Thus total cost <=63 settles n>=21.
For n<=20, group duties by their complete infinite lines. If a line
contains r sites of the block and a seven-window on that line contains
s of them, then over **all** starts on the line

    sum s^2 <= U(r) = 7r + 2 sum_{d=1..min(6,r-1)} (7-d)(r-d).

Indeed each cell is counted seven times, and two cells d ranks apart
on the ordered support share at most 7-d starts when d<=6, none otherwise.
A duty paying w windows consumes at least w*k^2 of this second moment,
even when different duties share sites, because paid windows are unique.
A line uses binom(r,2) unordered pairs, and different lines never share a
pair. The two unbounded integer knapsacks in the verifier first bound
possible (cost,credit) on each line with moment <=U(r), then minimize
the number of unordered pairs needed to credit >3n windows at cost <=63.
This minimum is above binom(n,2) except at n=6,9,10,11, where it equals
binom(n,2). In equality, every pair of block sites lies on an active line.
If every active line has <=3 sites there are at most three duties (each
costs >=16), paying <=18, insufficient. If a line has >=4 sites, any
external site could be aligned with at most three of them; thus all n
are collinear. But one line yields <=7n cell incidences; at most one
rank-2 duty costs 32, so w windows use >=3w-6 incidences, again insufficient.

**Local debt.** In an arbitrary N×N square Q, N>=7, the number of
complete seven-windows is 4N²−36N+72. Write B,W for the counts of stones
there. At most 28W windows already contain White. Restrict each block to
the duties actually paying complete windows in Q, and trim the support to
those duties; their costs cannot rise. Therefore at least

    N² − 36N + 72 + 3B − 25W

windows must remain outside such certificates. This holds simultaneously
for all squares of an arbitrary board, without periodicity or a diameter
assumption. For an empty infinite board their upper asymptotic coverage is
75%. If Black keeps playing inside Q, even unrestricted White moves cannot
permit an all-ES switch before t >= (N²−36N+72)/22 rounds (or Black has
already won). This last bound is asymptotic and vacuous at N=20.

**Independent exceptional core.** Suppose remaining windows instead have
to be guarded by an arbitrary independently defensible core of m empty
sites in Q, disjoint from the ES supports. Each such window must contain
>=2 core sites; the pairs from windows with exactly two must form a
matching, else Black takes the shared endpoint first. Thus at most 3m
windows use exactly two sites (<=6 per distinct pair). If the core pays
u windows then 3u−3m <= 28m, or u<=31m/3. Replacing m ES sites by this
core saves <=22m/3 units of debt. Hence

    22m >= 3 (N² − 36N + 72 + 3B − 25W).

In particular the empty full plane requires asymptotic core density >=3/22
in this model. This does not cover delegation between the core and ES
blocks, dynamically shared sites, or stronger ES tests after a Black move.

## 2. A pair-only switch takes linearly many rounds even in open strips

For surviving windows require disjoint pairs of empty cells. This test
is allowed to choose a completely new matching after every history.
Give each true window a nonnegative price p and each cell a nonnegative
capacity q. Check that every pair lies in windows of total price at most
the sum of its two capacities. Let P,Q be the initial totals, and
G=max_v(sum_{windows containing v} p − q_v). At any pair switch,

    P−Q + sum_{Black} q_v <= sum_{White}(incidence(v)−q_v) <= tG.

Count each White-hit window once or more and all others using pairs of
empty cells. If Black always takes a highest-capacity vacancy, on Black
turn j he secures at least the (2j−1)st largest capacity. This gives a
single adaptive Black policy for all prefixes, not unrelated obstructions.

* **20×20:** 952 windows. The integer D4 weights in dual20.py are indexed
  by lexicographically sorted orbit representatives of point sets in
  [0,19]², recomputed by verify.py. They were found numerically but all
  checks are integer-only: P−Q=78,952, G=9,991. Through t=9 the margin
  remains strictly positive (2,724 at t=9). Thus a universal switch
  requires **at least 10 rounds**. No sufficiency at round 10 is claimed.
* **W×L**, W=10 or 12, L>=7, vertical open length L. The script gives prices
  by start column separately for vertical and the three transverse views
  (H, positive diagonal, negative diagonal). It checks all translated pair
  incidences on the infinite strip exactly, an upper bound for the finite
  open board. With vertical prices v and transverse prices a,
  P=(L−6)sum(v)+(3L−12)sum(a), Q=L sum(q). A maximum-q column alone provides
  L vacancies, sufficient through the claimed bounds, which are below L/2.
  Hence **19t >= 6L−108** for W=10 and **175t >= 58L−1356** for W=12.

The strip and 20×20 bounds concern static pairing after adaptation; the
first section permits the larger class of elementary ES blocks but has
a different asymptotic scope. The certificates are not combined.
