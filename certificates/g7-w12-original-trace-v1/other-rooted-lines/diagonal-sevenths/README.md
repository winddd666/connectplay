# Three sevenths: converging forced replies in a full-defense obstruction

Two threats need not be driven by the same most recent Black move. Black can establish **two separate forced sequences**, then combine them on a third real window. Testing only a single chain misses this obstruction.

The 18 physical tests below raise the necessary defective-ring density from 5/12 to **3/7**, with no ownership or locality assumption on White. The resulting density bound is sharp for these 18 exclusions as a combinatorial test, not known sharp for play. This is neither a proof that Black wins nor a construction for White. Run `python3 -B check.py` with the standard library.

## Statement and units

The board is the integer plane. Black starts, each side plays one free point per turn, and White's objective is pure blocking. For a fixed White strategy from empty, a set is **guaranteed** if Black never fills it under any play. Different failures of this universal guarantee can have different witnessing plays. There is no claim that a positive fraction of rings must fail on one simultaneous play.

The ring at indices (i,j) has physical origin O(i,j)=(2i,i+4j), and labels 0 through 7 at offsets

    (0,0) (1,1) (1,0) (2,0) (0,1) (0,2) (−1,1) (1,−1).

The origin lattice is x−2y=0 mod 8; the offsets use each residue once, so the rings partition the plane. A ring is good if its six triples 023,045,067,146,127,135 are all guaranteed. Otherwise it is defective. The two-point set 01 is not required.

Consider any n≥1 consecutive columns and h≥6 consecutive rows **in ring indices**. Let D count defective rings in that sample. Take all translates of the 18 packets by O(a,b) whose listed rings lie in the sample. Let M count the non-guaranteed true seven-windows in the union of these translated packets, **once per direction and actual starting point**, including windows whose starts or other points are outside the sample. Then

    14 (D + M) ≥ (h−5)(6n−6).

The statement applies to a finite sample of an infinite game, not to a board with its boundary clipped. It also holds if M counts a superset. In particular, guaranteeing all real seven-windows forces D/(nh) ≥ 3/7 − O(1/n + 1/h). The same asymptotic result holds in physical squares: intersect each six-row strip with the square, keep complete common columns, and lose only O(side length) in boundary terms. Translating, rotating or reflecting the entire test is allowed.

Only 18 out of the 32 classes of real windows modulo O are needed. For r=(x−2y) mod 8 computed at the true start, these are:

| d | step | r |
|---:|:---|:---|
|0|(1,0)|0,1,3,6|
|1|(0,1)|5,6|
|2|(1,1)|0,1,2,3,4,5,6,7|
|3|(1,−1)|0,5,6,7|

This is a condition on the structure of a defense, not a percentage of windows protected, and not a game win rate.

## The physical obstruction

Each `PACKETS` entry in the verifier gives ring indices ij (both single digits), a list of windows (d,x,y) in true physical coordinates, and the Black moves in the residual position. There are 83 uses of windows in the 18 entries. No points are identified across periods.

Suppose one such packet had all its listed rings good and all its windows guaranteed. On each listed ring take the **union** T of its contacts with every window in this packet. The verifier solves each of the 34 resulting local tests exactly. Black can either violate a triple or take all of T with every reply by White local to that ring, including the reply after taking the last required point. Any first off-ring reply must leave an ordinary Black win on the six triples alone. The ordinary test includes all relevant White points and an off-support pass. Thus the local attacks concatenate, without assuming that White cannot leave or share history. All as-yet-uncharged rings remain fresh in the branch without a violation.

Remove the Black points of the contacts. Each residual Black move before the last leaves an immediate one-point threat; failing to answer it loses that true window. The final Black move creates two different one-point threats, impossible to answer together. In particular, packet 16 (zero-based) uses six actual windows, eleven listed rings, and the following residual attack:

| Black | forced White | role |
|---|---|---|
|(1,10)|(2,11)|start the left sequence|
|(3,8)|(2,9)|get the first point on the horizontal link|
|(5,8)|(6,9)|start from an independent forced pair|
|(7,8)|(6,8)|combine both on the horizontal link|
|(8,9)|(6,7) and (13,14)|two different final threats|

The horizontal remainder is {(3,8),(5,8),(6,8),(7,8)}. The pair {(5,8),(6,9)} was already present after the charges: it did not arise from the last move at (3,8). Both sequences and the final fork live on the same board with the same earlier charges. The other packets are checked in exactly the same way. Consequently no packet occurrence can simultaneously have good rings and guaranteed windows.

## Why missing windows are not double-counted

Mark every good ring in the whole sample. For each of the M missing windows q, if any packet occurrences through q are still fully marked, unmark **one common ring** of those occurrences. The key is the order; choosing the same preassigned ring for every use of a given window does not always work.

1. First process all classes other than d=2, r∈{6,7}. For each class, translate every possible use to a shared true start (r,0). The verifier finds a nonempty common intersection of all its ring supports.
2. For the remaining two classes process missing windows in decreasing order of **2x−y**, breaking ties arbitrarily. If the currently fully marked occurrences through q have no common ring, they contain an inclusion-minimal subfamily with empty intersection. Translating all starts to the same representative, the verifier finds 61 triples and 186 quadruples for r=6, and 55 triples and 122 quadruples for r=7, totaling 424.
3. In every such case the union of these supports contains a translated copy of packet 0 or 1. Its one window from the last two classes has strictly larger 2x−y than q. The other belongs to the first batch. Translation adds the same constant to both ranks. This copy fits wholly in the sample because its ring support is contained in the union. If either of its windows was missing it was processed earlier and so the copy is no longer fully marked. If both were guaranteed the physical obstruction already excludes a fully marked copy. Either case is a contradiction.

The recursive enumeration discards a candidate addition if it leaves the current intersection unchanged: it could never be essential to a minimal empty intersection. Therefore at most D+M rings are now unmarked. The remaining marks contain none of the 18 forbidden supports. This removal is performed **once**, before summing over overlapping strips. It is not a tactic imposed on White.

## Six-row counting and sharpness for these exclusions

Read six rows left to right. Every unfinished support is recorded by its still-required bits, with position 6i+j denoting column i, row j. At a column, discard any pending support missing one of its required marks, reject a completed support, and shift the rest to the next column. Add all fresh supports at all vertical offsets that fit. A requirement containing another can be discarded, since finishing the larger would finish the smaller too. The code uses a bitset of these suffixes, in order of size, and allows unfinished patterns at the right boundary.

Weight the six rows from bottom to top by (1,2,4,4,2,1). There are 44,348 reachable states and 973,754 labeled transitions. For each pair of states it suffices to keep the highest column weight of all transitions between them. Integer relaxation computes and then checks a potential 0≤φ≤6 such that each column has marked weight at most 8 + φ(before) − φ(after). Thus at least 6n−6 weight is missing in every six-row strip. Summing over h−5 strips, each unmarked ring contributes at most 14, proving the finite bound above.

Two abstract layouts obey every exclusion and attain density 4/7 of marks: mark i+j mod 7 in {0,1,3,5}, or mark i+3j mod 7 in {0,1,2,3}. The verifier checks all seven shifts of each. These are not known to be realizable by defensive strategies. To strengthen this bound further, the two layouts need tests beyond these 18 supports.
