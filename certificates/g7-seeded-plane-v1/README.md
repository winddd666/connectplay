# One White seed per 35 points: all sevens, radius four

**Not from empty.** Before Black starts, pre-place White at every point
with y divisible by 7 and x−2y divisible by 5. This costs density **1/35**.
From this seeded board White can prevent Black from occupying any
actual seven horizontally, vertically or on either diagonal. The rule
has no memory. Both **observation and non-pass response** stay within
Chebyshev distance four of the last Black move. White only blocks and
may pass; extra White stones do not hurt. If fillers are compulsory,
the distance bound does not apply to them. No seed optimality, unseeded
coverage improvement or ordinary seven-in-a-row solution is claimed.

The seed removes both axis duties of its cross. Its four arms can now
seal **both** transverse contacts by pairs. On either side, an ordinary
payment that would have gone into the seed cross can be skipped, so a
second-order transfer can be the **first** choice instead. The deliberate
odd period matters: away from this reset the other six phases alternate.

## Coordinates and physical rule

Cross z=(i,j) has center C=(2i−j,i+2j), and unit neighbors W,S,N,E.
The five sites have distinct x−2y residues modulo 5, so the crosses
partition the plane. Phase is the center's y coordinate modulo 7.
Use these types and duties; words mean Black cannot take the whole set:

    phase       type        local duties       P terminal   Q terminal
    0           seed        C, WS, NE                -            -
    1,3,5       B           WCE, SCN, SE             W            N
    2,4,6       A           WCE, SCN, WN             S            E

P denotes WS, Q denotes NE. On a seed cross take the mate in WS or NE
if vacant; otherwise pass. For B rotate the following **local** rule by
180 degrees. On an A cross, just after Black moves:

1. If neither W nor N is White, answer W or E with N, any other move
   with W.
2. Otherwise if an unhit WCE or SCN has one vacancy, fill it.
3. Otherwise, if Black moved on a terminal, take the first vacant
   point on its ordered list. Pass if none, or on a nonterminal.

Here is the entire list construction. These are **physical** labels,
not rotated ones. F=(1,−1), G=(2,−4) in station indices. Put Y=X+F,
V=X+G, U=V−F. Phase advances by −1 under F and by +1 under G.

* For X in phases 2,4,6 put the Q terminal at X and P terminal at Y
  on one another's lists.
* Then for X in phases 0,2,4,6 append the P terminal at Y and Q
  terminal at U to one another's lists.

Each list has at most two points. These are fixed coordinates, not
messages. To play it suffices to read the cross and up to two listed
sites. The eight first choices have distances one or three, the six
second choices three or four, counting directed choices per period.

## Proof and reproduction

The local duties are safe. On A, after one of W,N is White at most one
axis is unhit. If a terminal goes Black and its contact stays unhit, it
must run its list: as a first move S or E would have been answered by
W or N respectively, hitting that contact. Later, if S is played and
W is not White then N is White, so SCN is hit. E is symmetric.

Two full contacts suffice when each terminal's list up to and including
the other terminal lies inside the intended target. If the target ever
became all Black, at the earlier terminal move the other terminal was
still vacant, so White took a point in the target. This proves:

* Ordinary: Q at X together with P at Y, phases 2,4,6.
* Pulse: E at X, P at Y, Q at U, W at V together, phases 0,2,4,6.
  Earlier list choices, if any, are precisely the outside endpoints E
  and W of this six-point obligation. At X phase 0 the first of these
  choices is absent; at phase 6 the second is absent.

Run `python3 -B check.py` (standard library). It verifies 119 local
colorings of a normal cross, including arbitrary White gifts; checks
all payment lists; and expands 35 starts in each direction, retaining
actual physical translates. Board periods (5,0),(4,7) have area 35.
Every one of the 140 sevens contains a local, ordinary or pulse duty.

**Sharp with the stated local duties.** Choose X=(2,0) in station
indices, Z=X+(1,−2). The SE seven from E at X consists in order of E
at X, W and S at Y, C at Z, N and E at U, W at V. The checker replays
these Black/forced-White pairs:

    X: W/N, E/C      Y: S/E      Z: W/N, C/E      U: N/W      V: E/S, W/C

Each deviation loses a local duty on the next Black move. Now only W
at Y and E at U are free on the seven. Taking the first forces a reply
at distance four. This is a response-radius lower bound **under those
local obligations**, not a universal lower bound for the seeded board.
