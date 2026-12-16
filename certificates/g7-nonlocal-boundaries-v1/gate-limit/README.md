# Two real windows: no number of complementary monotone ports suffices

A physical right-first challenge needs a *real* left payment before the
right game has to declare which duty will be hard. On the 12-point core
below, **every** first move on the right has the same successful reply
on the left, followed by disjoint pairs. Reversing the left terminals
turns the game Black. But viewed through any number of complementary
monotone mirror points, those two left boards have identical behavior.

This is a limitation of that certificate format, **not** of all finite
interfaces, networking, interaction or strategies. The finite constructive
rule here is itself an interface escaping that format. No improvement
in full-plane seven-window density follows.

## Board and the positive construction

Black first, one empty point per turn, White only blocks. Label each
side independently, digits within a word denoting a set. Local goals and
the two crossings are

    left F:   023 024 134 234 235       right R:  135 045
    x = left 0, y = left 1              U = right 01, V = right 23
    crossings: x U, y V.

Embed x,y and the other left points at (0,i), i=0..5. The right points
0..5 are (6,0),(4,0),(6,1),(4,1),(3,3),(4,2). Keep the two horizontal
sevens from (0,0),(0,1). Pair (a,0) with (a,-1) and (a,1) with (a,2)
for a=1,2,3,5; the first two columns of pads belong to the left.
These 28 points give genuine 3+4 cuts and collinear internal triples
and pairs. We require these duties, not all the sevens near the board.
White can pair pads, while Black can precharge all on-line pads forcing
their mates. This also works in each local certificate game, as no
virtual move can answer a real hard pair.

Write H(U)+S(V) for the **single game** on R with U added and V extended
by one fresh point; H(V)+S(U) reverses roles. On a left-first move the
following rule works for *any* right board passing both tests.

    Black left     White left     residual F    payment      use on right
         0              2             134           34         H(U)+S(V) via y
         1              2              34           34         H(V)+S(U) via x
         2              3              04           04         H(U)+S(V) via y
         3              2              14           14         H(V)+S(U) via x
         4              2              13           13         H(V)+S(U) via x
         5              2             134           34         H(U)+S(V) via y

Use the payment pair independently. The indicated soft extension is the
actual free left point; protecting the opposite arm even if its left
point is not Black is a strengthening. Both simultaneous tests pass
for R.

If Black instead starts on the **right**, White plays x. Pair left 34
and 25. Lend y to the right as point 6, leaving only the duties in R
and 236 after that initial Black move. Pair the residual points as follows:

    right Black       0          1          2          3          4          5
    pairs         45 13 26   35 04 26   36 15 04   15 04 26   05 13 26   13 04 26

More generally this same preemption works whenever each right opening
leaves a White game on R plus V extended by the borrowed y (test
**after** the Black move with no intervening right White). Disjoint
copies of such services can be played concurrently; sharing the same
borrowed real point with independent services is not licensed.

After stripping pads, right 1 has **only** left 0 as a winning White
reply. Swap x and y in F only, retaining the physical contacts; now
right 1 is the unique winning Black opening. The latter is a direct
finite minimax test, not an extrapolation from a marker search.

## What exact certificate is impossible?

Take k shared virtual points with separate left and right copies. Add
monotone forbidden Black patterns to each local game. Require both games
to be White, and whenever both arms of a crossing are Black, require a
local loss on at least one side for **every** complementary coloring of
the virtual points. There is no separate state machine constraining the
colorings, no third referee game and no independent environment imposing
extra duties on the marker bank.

For a monotone predicate f on the k points, set f*(T)=NOT f(complement T).
Such a certificate can always be weakened to the following form, where
juxtaposition is AND and separate targets are alternatives:

    left:   F, x f, y g               right:   R, U f*, V g*.

Indeed evaluate the original left forbidden predicate when the only
real Black point is x, or only y. These give f and g. Evaluate the right
predicate on U alone or V alone. The universal complementary test requires
it to contain f* and g* respectively. Monotonicity then gives the stated
weaker games. This also absorbs mixed clauses, including marker-only
clauses *inside the original two predicates*. If there are pads, take
these restrictions in the background with all on-line pads Black and
their mates White, after the forced precharge.

For clarity, any successful pair of such games composes. A real Black
move goes to its home game. A recommended virtual White consumes the
opposite copy as Black; iterate until a real reply, or use a spare if
the simulation passes. There are at most k transfers. If a physical
crossing ever fills, complete all unused copies on scratch boards starting
on the side due a White reply: follow that defense and, if its reply
is not virtual, gift it one extra free virtual White, then feed the
opposite copy as Black. Both local histories stay safe (ignore extra
White gifts in a shadow policy). At complementary completion a forbidden
local pattern must already have occurred. This contradiction also covers
the moment just after the last physical Black move.

## A collapse for every k

Treat f and g as target families on the points themselves, using their
minimal true subsets. The left game above is White **if and only if**

    D:    H(f)+S(g) is White, and H(g)+S(f) is White.

Each test here uses only the marker points and one extra point; there
are no other duties in these tests.

Necessity: left Black 2 forces 3 even without the crossings. Otherwise
the remaining pairs 03,04,34,35 have a fork. Now only 04 remains,
so Black 0 forces 4. The untouched game left over is precisely
H(f)+S(g), with y the extra point. Likewise 3 forces 2 (the residual
pairs before the reply are 02,14,24,25), then 1 forces 4, requiring
H(g)+S(f).

Sufficiency: a left-real opening is covered by the table. For a first
Black marker z, White plays x and uses pairs 34 and 25 as before.
Because H(g) is White, it has a White reply w to z on the markers.
Pair y with w instead of physically playing w; use the winning residual
H(g) defense on the rest. Every remaining g-term either used w and
now needs the pair y,w, or is covered by that residual defense.
If z leaves no marker to reply on, no g-term can be live after z.
This is the crucial difference between markers and actual right cells:
there is **no internal right duty on this test board** which needs the
immediate play w.

D is symmetric. A successful certificate for F therefore gives the very
same certificate after swapping x,y in F, since only f,g have to exchange
places in the local test. Composing it with the **unchanged** right
predicate would defend the Black example, a contradiction. This is
incompleteness for unbounded k, not just failure of a finite search.
It is consistent with other two-window examples having exact certificates
on two or three ports.

## Original depth-one comparison

The earlier two-ports-unbounded family also illustrates this obstruction.
For reproducibility, here is the depth-one instance without any library
dependency. Keep x=0,y=1,U=01,V=23. Label c=2,d=3,z=4,w=5,e=6 on the
left. A21 has duties

    zyc, zxcd, wxc, wyce, zwx, zwc, zwe.

A12 exchanges x,y. On the right R(1) keeps 024 and adds point 10 to
each of 1256,1357,457,3567,18,028,389. The direct 18-point replay gives
A12 White and A21 Black. These are arbitrary internal duties; the
crossings may be padded to physical sevens as above with hidden cells
off the windows.

Both left types again impose exactly D on the marker bank. Black z
forces w and Black w forces z, leaving the two base games xc,ycd and
yc,xcd up to renaming a hidden point. In the former Black x forces c,
and in the latter y forces c, requiring D. Conversely, for xc,ycd:
answer Black x or y by c, c by x (pair yd and protect g), d by c.
For a marker opening play x and use cd plus the borrowed-y rule above.
The opposite base game is symmetric. In A21, handle z,w by these
forced base games, c by z (a base game with w in place of c), d or e
by z (pair wc and use H(f)+S(g), strengthening the x arm), and x
or y by c (pair zw and use D with the occupied terminal's arm hard).
For a marker opening play
x; pairs zc and we cover the internal duties while y is borrowed.
Swap labels for A12. Thus the physical right game distinguishes precisely
the two orders which no monotone marker bank can distinguish.

## Reproduction

Run `python3 -B check.py`, standard library only. The finite checker
validates geometry, the payment tables, the forced left reductions,
all first moves and replies on the small core, and both depth-one
outcomes. It uses residual minimax: discard White-hit goals and subtract
Black points from the rest. An unhit target of size 0 or 1 loses at
a Black turn. Isolated points cannot help either player: a pass can
be replaced by an extra stone, ignoring it later if necessary. The
argument covering arbitrary k is the reduction above, not a finite sweep.
