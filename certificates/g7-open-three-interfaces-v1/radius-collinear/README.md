# A one-diagonal test with sharp short-charge horizons

On the integer plane take all centers `O(i,j)=(2i-j,i+2j)`. With W,N,E,S
their cardinal neighbors, the crosses partition the plane by `x-2y`
modulo five. At each center independently choose a letter

    A = WN,   B = SE,   C = NE,   D = WS.

From empty, Black starts, one stone per player per turn, White only
blocks. White promises to stop every WOE and SON, every chosen pair,
and every real seven in the four usual directions. Letters are fixed
across histories; one may equally pick witnesses after fixing a defense.
There is no periodicity or assumption of local independence. White may
coordinate everywhere and sees the whole history, with replies restricted
only by Chebyshev distance R from the preceding Black move. Extra passes
do not save a forced threat; a full local ball may be passed.

**No such policy lasts through the following Black move.** Black needs
just a couple of overlapping real seven-windows on the **same** diagonal,
with starts two or three apart (a span of at most ten cells). For R up to
three a single diagonal window with well-separated final holes also
counts as a test. The preparation uses local short promises and can place
stones off the selected diagonal. This need not give a true seven if
White lets a short promise go.

| R | Last Black move needed | Local elimination counts |
|---|---:|---|
| 1 or 2 | 10 | 43, 64 |
| 3 | 12 | 49, 64 |
| 4 or greater, including unlimited | 13 | 24, 29, 43, 52, 64 |

These horizons are sharp **for the following class of attacks**:
every Black move *before the final two* must compel a reply by a
short promise alone. The last two Black moves are unrestricted. We
do not claim optimal game lengths outside this class, or a Black win
without the short promises.

## Why a single diagonal works

A charge takes one of the two vacant points of a short promise that
contains no White stone. Unless White takes the other, Black completes
that promise on the next move. The seven possible local configurations
(including empty) for each station letter are generated directly. Hence
charges on disjoint crosses can be concatenated. They never require
a White reply of distance greater than one.

For a pair of windows X,Y containing p, choose q in X minus Y and r in
Y minus X. Charge X union Y black except for exactly the holes p,q,r.
Black at p creates two distinct last points. Alternatively charge one
window except for p,q at distance greater than R; take p and q is out
of reach. In either case add two Black moves to the preparation cost.
A refusal during preparation loses within that budget too.

For each target arrangement the program computes the minimum local
charge cost at each touched station for each possible letter, requiring
the prescribed holes to stay empty. A choice of per-station budgets
whose sum is small enough forbids a product of letter masks: all letters
with cost at most the local budget. Only realized costs are needed.
Every physical pivot is a translate of one of the five cross offsets.
Both slopes and all positions inside the seven are used. The tests with
starts two or three apart are the only affordable paired ones through
13. The raw products are compressed by joining those equal everywhere
except at one site; this identity needs no inference from a sample.

## Why every coloring fails

Once a product has been formed, a site accepting all four letters can
be omitted from its *color test*, not its physical charge. As the program
checks, the remaining letters have a single parity of i+j within that
test. Translate its first site to the origin and use coordinates
`u=(i+j)/2, v=(i-j)/2`. Every translate of the resulting forbidden pattern
is prohibited. Real cells are not identified by this change of coordinates.

Consider a two-by-two letter block starting with A at (0,0). There are
64 choices for its other three letters. In each layer, rule out a listed
set of choices by trying to extend each in the middle of a six-by-six
patch. Test all translates contained in that patch of:

1. the original compressed prohibitions;
2. the two-by-two choices ruled out in **earlier layers**, and their turns.

A clockwise physical quarter turn sends (u,v) to (-v,u) and A,B,C,D to
C,D,B,A. Such rotations preserve actual attacks. Each extension fails by
direct finite branching. A product prohibition is a clause saying at
least one site is outside the listed mask. A sole possible escape narrows
that site's domain; absent any unit clause, split a domain into the
allowed and excluded bits of a pending literal. Both branches must fail.
The order in PLAN is only a hint: every rejection is reproved and all
64 choices must be exhausted. A putative surviving coloring can be
rotated so that a selected site is A, which is now impossible.

This even gives a finite version. Restoring all the omitted sites in a
base test extends its (u,v) bounding box by at most one on each side,
including the other parity's half-integer sites (checked in code).
Each extension layer adds two on each side. With k layers, a chosen
corner of a two-by-two block needs at most `2k+2` in each coordinate.
Thus it is enough to have the short promises on stations with
`|i|+|j| <= 4k+4` around **one** station, while protecting the true windows.
Here k is 2, 2 and 5 respectively. This finite bound is only sufficient.

## Sharpness in the stated attack class

The local recursion checks that after any charges there is no imminent
short violation and no complete corner of **any** kind. After one further
Black pivot there can be at most one urgent short reply, always at
distance one. If this pivot completes any corner, it creates no urgent
short reply. Horizontal and vertical sevens each contain a promised
axis triple. Any threatened axis seven must therefore have its last
point in a threatened short triple.

Every diagonal seven contains at least two full corner contacts on
different stations. Before the pivot each has at least one vacancy if
the window has no White. Thus any diagonal urgency must arise from the
pivot completing a corner, so it cannot coincide with short urgency.
With exactly two such contacts, the greatest possible distance between
their points is four. The checker verifies these statements in all
residues, as well as the absence of affordable mixed-slope double forks
through move 13.

It follows that for the prescribed charge prefix, White can answer the
pivot unless a single distance test or a fork is present. Indeed, if
all urgencies request one reachable point, play it; if none, make any
permitted move. Two different last points force a pair of windows
through the pivot of the exact form checked above. A diagonal seven
cannot already be complete at the pivot. The script verifies that the
following periodic examples evade every such test one move earlier.
Rows are given in order of increasing j; columns increase with i.

| R | Rows |
|---|---|
| 1 | BAB / DAD / CCB |
| 2 | BAA / CBB / ACC |
| 3 | A |
| 4 and above | CDD / CBB / AAD |

These words **do not** certify a White strategy against arbitrary Black
moves. They establish only the lower half of the restricted threshold.

Run `python3 -B check.py` (standard library).

