# A two-site gate for the third round on W11

Pure blocking. After each White move allow a new matching of empty sites:
every seven with Black and no White must contain a whole pair, and every
all-empty seven without a pair must have at least five sites outside
**all** pairs. Here **R=3**: every endpoint must be within Chebyshev
distance three of some current Black. All physical sevens in the four
usual directions count. White's actual moves are unrestricted unless a
separate reach H is specified.

The short rectangle is x=−5…5, y=−6…7. Add **any subset** of the eleven
sites at y=−7. Black opens at O=(0,0). Consider this particular challenge:
after the first White, Black plays the horizontal neighbor of O on the
opposite side from White (either side if White has x=0). Black's third
move is unrestricted.

**Exact criterion.** White can preserve the reserve through all three
rounds of this challenge if and only if **at least one** of (±1,−7) is
absent. When both are present, Black's three moves can all be on y=0.
The negative half is therefore a legal Black obstruction even when
Black is unrestricted. The positive half does **not** address arbitrary
second Black choices.

In particular the R=3 reserve can always be maintained for two rounds
on the infinite width-11 strip (see rectangle-map), but not for three.
This is a limitation of this matching reserve, not of general White
defense, and certainly not a Black seven in three moves.

## Why a site seven steps away matters

Write E=(1,0), N=(0,1), S=(0,−1), Q=(−1,0). In the escape position
O,E,Q,N the activated sevens do not change at all when the bottom row is
added. Yet every successful matching on the short rectangle must mark
**all three** of (1,−1), (1,−2), (1,−3), without pairing any two together.
Add just the cold vertical seven

    C = {(1,y): y=−7,…,−1}.

No matching works. The three sites above are its only R=3 candidates, so
failure of this one extra constraint proves precisely the forced marks.
Conversely the entire 11 × 15 board **except the single obligation C**
admits a matching at this position. This comparison isolates the mechanism;
no positive claim on an actual board waives a window.

If (1,−7) is absent, choose E first. The second Black is Q; answer N.
On the board missing just that one site, all **160** possible third Black
moves admit White in the three-site menu {(−1,−1), S, (1,−1)}, with full
rematching. The three White moves never need the bottom row, so deleting
any other bottom sites preserves the strategy: drop pairs with a deleted
endpoint. No internal pair on a retained window is lost. Reflect x if
the missing site is (−1,−7).

## Why no other first White saves the reserve

Suppose both sites are present. Reflect x to put the first White at
nonnegative x and use Q as the second Black. First test only the short
rectangle, granting the first matching for free and allowing either
White outside the rectangle. Exactly **14 ordered pairs of White moves**
remain after round two. Two are (E,N) and (N,E), both excluded by C.
The others are the following rows and their y-reflections, deduplicated.
In each case the specified third Black (x,0) rules out the reserve for
every third White, even one outside the box.

| White 1 | White 2 | x of third Black |
|---|---|---:|
| N | (−1,−1) | −4 |
| N | (0,−2) | 1 |
| N | S | −2 |
| (0,2) | S | 1 |
| E | (−1,−1) | 3 |
| E | (−1,1) | 3 |
| (1,1) | (1,−1) | 1 |

The y-reflections are **tested** on the short rectangle, not inferred
by symmetry of that asymmetric board. For positive witnesses these seven
rows work even on the symmetric 11 × 15 rectangle, so their reflections
do also. Both escape orders can use the same second matching; both
possible first replies have initial witnesses. Restriction to a subbox
cannot create a reserve failure if a global matching existed.

## Exact reply menu after O,E,Q,N on 11 × 14

This section concerns the **short** rectangle without any extra bottom
sites. A menu is a fixed set of possible third White cells, from which
one legal response may be chosen after seeing the third Black T. H is
the distance allowed from T, not the endpoint radius R. All 150 legal
third Black moves count. For each row keep the same three core cells
(−1,−1), (0,−1), (1,−1).

| H | minimum size | cells to add to the core |
|---|---:|---|
| ≤3 | impossible | |
| 4 | 8 | (±1,−2), (±1,3), (4,3) |
| 5 | 5 | (±1,3) |
| 6 or 7 | 4 | (−1,1) |
| ≥8 | 3 | none |

The three core cells are uniquely forced by T=(−2,0), (−3,0), (2,0)
respectively. Also (−4,0) forces S, proving H≥4. For H≤7 the top row
cannot reach the core.

* H=5. With just one extra cell, it must handle the entire top three
  rows, so x=0 and y≥2. It must also have y≤4 or Black could take that
  very cell, out of reach of the core. The three candidates y=2,3,4
  fail respectively against T=(−1,5), (−3,5), (0,5).
* H=4. Each of the top and bottom rows needs at least two extra cells
  to reach its extremes. The two sets are disjoint. With only two on
  top, the right one must have x=1…5, y=3…7 and answer both (4,4) and
  (5,4), since the left one has x≤−1. In that region only (4,3)
  works against (4,4), and it fails against (5,4).

## Replay

Run `python3 -B check.py`, standard library only. The negative search
branches on a due window: screen it with the one remaining White (intersect
the domain) or place White outside and try every disjoint pair in it.
With fewer than two eligible endpoints, screening is forced. Choosing both
endpoints in a window pays it; otherwise a third mark creates a new
obligation. The masks u,v,w store the three binary digits of the remaining
number of eligible sites per window. The outside sentinel never screens
anything. No search limit is used for a rejection.

The witness file matches.txt stores tag, two coordinate pairs and hex.
Each byte is the site index in x-major then y order; consecutive bytes
give a matched pair. A/a store first White and padding, B/b the first two
Whites, T/M the third Black and White. T uses the short board indexing;
all other tags use the tall board indexing. Lowercase a,b and M omit
the site (1,−7) but retain its index. For b we also check the stronger
test of **all** tall-board obligations except C. M can be restricted to
the short board for moves there. No entry is accepted without rechecking
every relevant physical window.

