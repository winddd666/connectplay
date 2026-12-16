# Every activated window paired, yet exact loss in seven

Run `python3 -B verify.py`. Pure blocking, ordinary integer coordinates,
one Black then one White, Black wins by occupying a real seven-window.
This is a **reachable-state counterexample** to a proposed terminal
condition for delayed matching, not a forced opening, not a Black win
from the empty board, and not a result about the strong game.

## What fails

Call a still-unblocked seven-window *activated* if Black has already
played in it. Even a single unchanged, simultaneously valid matching
for **all activated windows after every round of play so far** need
not be extendible. Two crossing events are responsible: the first
new stone opens a double threat; four later stones each force a
different reply off the line. Meanwhile those five Black stones
charge a pair of windows that had been completely empty.

The same cooperative 26-round prefix is legal on the full plane and
the following restrictions, all with no seven for either color.
Coordinates in the code become standard zero-based board coordinates
after translating by (+1,+9); W10 and W12 are infinite in y.
Counts are at the end of the prefix.

| board | windows touching Black | still live | retained pairs |
|---|---:|---:|---:|
| plane | 334 | 135 | 47 |
| W10 | 173 | 64 | 38 |
| W12 | 215 | 81 | 41 |
| 20×20 | 209 | 78 | 37 |
| 10×20 | 144 | 49 | 34 |

There is no folding or seam convention. The two remote initial Black
moves buy time for the White screens; each is surrounded by eight
pairs along the four directions. The remaining 31 pairs are explicit.
The verifier generates every possible start through each actual
Black move. It checks the same matching after every White move, not
just the final position. On restricted boards pairs with an endpoint
outside are discarded; all prefix stones and every winning window
of the attack fit even the 10×20 rectangle.

## Exact depth from this position, with Black to move

**Lower bound (six more Black moves are safe).** Every unblocked
activated window contains both ends of an empty pair. When Black plays
an end of a pair not yet hit by White, take its other end. Otherwise
White may play any vacancy. The pairs are vertex-disjoint, so no such
window can ever be completed. Every other unblocked window starts
completely empty and needs at least seven new Black stones.
This proof uses all physical windows, not just those of the attack.

**Upper bound (Black wins by move seven against arbitrary replies).**
All coordinates below are untranslated. The verifier checks the exact
sets of vacancies and absence of White on the required windows.

1. Play (6,0). The two vertical seven-windows starting at (6,−1)
   and (6,0) now miss, respectively, {(6,−1),(6,4)} and
   {(6,4),(6,6)}. Outside these three White replies, Black takes
   (6,4) and then the surviving end.
2. For any of the three replies play (x,0) for x=2,3,4,5 in order.
   Each such vertical window starting at (x,0) has only (x,4) left.
   A White deviation permits immediate completion; none of these
   required replies touches y=0.
3. Black's sixth move (1,0) completes the horizontal six at x=1…6.
   Both ends (0,0) and (7,0) are empty; one necessarily survives.
   The two corresponding seven-windows contained **no stones at all**
   before the attack.

The lower bound and this attack apply to exactly the same history.
Thus the worst-case number of additional Black moves is exactly seven.
A matching that protects all *currently activated* windows is a valid
six-move certificate but is not by itself an invariant for indefinite
defense. A different policy may avoid this history altogether.
