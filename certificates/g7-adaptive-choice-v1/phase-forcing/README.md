# The old real windows force every corner orientation

On the infinite plane start empty, Black first, White blocks. Through
the first **20 Black moves**, suppose a strategy guarantees:

* the old 232/240 actual Lee classes;
* in each cross whose first stone is Black, both axial triples and
  **some one fixed corner** from WN, SE, NE, WS.

The choice of corner can vary arbitrarily by cross, not by play. It
need not be announced. Then the only possible witness is **WN at phases
0 to 5, SE at phases 6 to 11**. Neither periodicity nor a window owner,
response radius or table is assumed. Unlike an upper bound on the
number of protected windows, this uses their *exact physical set*.

Thus preserving that set and just switching corners cannot insure
even one additional omission. With those forced corners, the
single-release obstruction already applies. The claim does not
restrict rules that sometimes give up an axial triple or lack any
one guaranteed corner at some cross. In particular it does not assert
that the standard corner is empirically protected in every play by
all defenses of the 232.

Run `python3 -B check.py`. This is standalone. It rechecks the
two local conflicts from the four-corners method, then derives a
different, local consequence for this specific ledger.

## From physical windows to clauses

Cross (i,j) has center (2i-j,i+2j), and W,N,E,S are the four physical
unit arms. Phase is i-j mod 12. The missing rising windows start at
N of phases 4,5; the missing falling ones at E of phases 6..11.
A window is called *open* here if neither of its two complete two-arm
contacts is the selected corner. This term concerns the static
labels only.

For the rising direction, in **physical coordinates** put

    X=(0,0), Y=(1,3), U=(5,5), V=(6,8).

Start a seven from W of X shifted by -2, -1 or +1 steps along (1,1)
to get L, R, J. Translate by every cross center. L,R have contacts
WN at X and SE at Y. J has SE at Y and WN at U. Their starting arms
are E, C, N respectively, so L and R are always required. Rotate the
picture clockwise for falling windows; then L and R are also always
required, while J starts at E.

Two constraints suffice:

1. A cross cannot be a complete contact of two required open windows
   in different directions. Give it a mode, the slope in which it
   can be such a contact. A cross with no such window can take either
   mode. Both complete contacts of any required open window need that
   mode.
2. If J and L are both required and open, the chosen corner at X
   must be WS. If J and R translated from U are both required and open,
   the chosen corner at V must be NE. Rotate these conditions too.

For both facts the checker enumerates actual physical cross
intersections. The two conflicting windows can be charged by
Black-first moves, each forcing a unique local vacancy or winning the
short duty next. Each singleton is taken; each full contact keeps
one vacancy. The shared complete contact supplies a common vacancy.
Black plays it and one of two different completions. For a given pair
of lines and any allowed local labels the charges are independent
across disjoint crosses. The checker also rules out any earlier
unrelated seven using the Black sets through that common move.

## The finite inference

Code the eight (corner, mode) options as bits. For example the clause
for a rising L at X and the mode of Y is

    WN(X) or SE(Y) or rising(Y).

The J versus L condition, when J is required, gives

    SE(Y) or WN(U) or WN(X) or WS(X).

Use only clauses whose variables are in a 9 by 9 box of station
indices centered on the test site. This truncates the clauses, not
the physical board: background duties and old windows are still
assumed on the plane. Remove the claimed corner at the central site.
When all but one literal of a clause are impossible, intersect the
remaining variable's domain with its allowed mask. When necessary
split a domain into a mask and its complement; reject only if **both**
branches contradict a clause. Every phase contradicts the removal in
at most five splits along any branch. The twelve center phases are
translation representatives, not a periodicity assumption on the
unknown corner map.
