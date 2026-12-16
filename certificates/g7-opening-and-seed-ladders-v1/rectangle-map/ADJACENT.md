# Requiring an adjacent White reply: just one extra obstruction

Same two-round, five-free, worst-opening setting as README.md. Require
both White stones to be **eight-neighbors of the latest Black**. The
minimum endpoint radius table is unchanged **except** that 11 × 19
joins 12 × 13 among the minimal boxes ruling out R=3. In other words,
precisely the width-11 rectangles of length ≥19 (including the infinite
strip) move from R=3 to R=4.

There is a sharp explanation for this discrepancy. On the width-11
infinite strip, let O be any point of its central column and play
first White (1,1). At endpoint radius three, **every second Black except
(−1,0) can be answered adjacently**. Against (−1,0) the only valid White
on the entire strip, even allowing arbitrary distance and rematching,
is **(1,−1)**. Thus at most one second move requires an exception under
this policy. Since Black sees White, this is not a probabilistic defense.

Run `python3 -B adjacent.py`. It uses the other local programs and no
external package.

## Why no adjacent policy suffices in 11 × 19

Take centered O. Reflect both axes independently. Every adjacent first
White is one of the three cases below. Even granting the first matching
for free, these second Black moves prohibit the reserve with every legal
adjacent second White:

| first White | second Black |
|---|---|
| (1,1) | (−1,0) |
| (1,0) | (−3,0) |
| (0,1) | (1,3) |

The neighborhood of each second Black lies strictly inside the board.
The proof uses the same complete domain search as lower.py, now with
the second White domain restricted to vacant neighbors. For the sharper
claim about first White (1,1), even the centered 11 × 13 subrectangle
suffices: remove only (1,−1) from the otherwise unrestricted domain,
including the outside sentinel. The search still rejects. A positive
matching for that answer is checked on the infinite strip.

## Why nothing else changes

* Radii zero and two on narrow strips already use adjacent replies.
* The first 80 opening cases in upper.py use the same first White.
  Replace all 241 nonadjacent second replies there by adjacent ones.
  This includes all 8 × 12, 10 × 11 and 12 × 12 opening cases, and the
  width-11 strip openings except its central column. Width ≤10 fits in
  width 11 with O off the central column: if one embedding centers it,
  shift the embedding by one column.
* For 11 × 18 in the central column there is an end at distance ≤8.
  Orient that end downward. Work on the half-strip x=−5…5, y≥−8
  with first White **(0,−1)**, toward that end. For nearby second
  Black the checker uses y≤21 as before. For farther moves (distance
  ≥13) combine two independent radius-three opening matchings, e.g.
  use the three-step star from two-exact with a pair removed at White.
  Restrict to the desired rectangle by the usual neighbor substitution.
* For R=4 in two-exact, the only nonadjacent answer was CORNER and
  its transpose. Use instead the twelve pairs in corner() after
  O, (1,1), (−3,0), (−2,−1). Its sole bad seven in the entire plane
  reaches (−9,6), exactly as before, hence is omitted on the intended
  board. For R=5 on the plane the East rule was already adjacent.

The first 81 templates replay 10,072 nearby continuations. A separate
centered infinite width-11 template checks the 272 adjacent answers
and the one exceptional answer. The file adjacent.txt follows the same
format as hints.txt: indices 0–79 patch base templates, 80 uses the
half-strip, and 81 patches the old centered infinite strip (base 80).
All final solutions are checked from the actual occupied sites and pairs.

