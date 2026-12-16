# Two real destinations instead of a signal network

Keep **exactly the same 232/240 certificates** as `cross-pulse`. No
window trade. No virtual traffic, history, or mutable station state is
needed. Given the last Black move, White looks at at most the five sites
of its cross and two other points on one diagonal. **Both observation
and real response have Chebyshev radius at most three**. Under the three
local duties below, even unrestricted observation and memory cannot
reduce the response radius to two.

Black starts on the empty square lattice. White only blocks and may
pass. Any pass can instead be an arbitrary extra White stone without
changing the rule. If compulsory filler moves are required even when
there is no vacant point within radius three, the distance claim does
not apply to such fillers. Coverage is a lower bound on guaranteed
seven-windows, not a solution to unrestricted seven-in-a-row.

## Geometry and rule

Station (i,j) has center C=(2i−j,i+2j) and the four neighbors W,S,E,N.
Offsets have distinct residues modulo x−2y mod 5, giving a partition.
Type A means i−j mod 12 in 0..5; the rest have type B. Station-index
periods (1,1),(6,−6) enclose physical area 60. The phase is fixed by
the coordinates, not by the play.

Each station has two physical contacts P=WS and Q=NE. Designate a
**terminal** in each:

    type     P terminal     Q terminal
      A           S              E
      B           W              N

On B rotate the following **local** instructions by 180 degrees.
After the Black move, in A labels:

1. If neither W nor N is White, answer W or E with N, and any other
   move with W.
2. Otherwise if an unhit WCE or SCN has one vacancy, fill it.
3. Otherwise, on a terminal move, take the **first vacant point** on
   its list below. With no such point, or on a nonterminal, pass.

Here are the lists, always using physical labels, not rotated ones.
Write F=(1,−1), G=(2,−4) in station coordinates.

* For every X, pair the terminals of Q_X and P_(X+F) as one another's
  **first choices**.
* For every type A station X let Y=X+F, V=X+G, U=V−F. Pair the
  terminals of P_Y and Q_U as one another's **second choices**.
  Each terminal has at most one such partner, since these shifts are
  injective and P,Q are different contacts.

`reply` in `check.py` implements precisely this physical rule.

## Why it works

The local ES sum is 1/2 for WCE, SCN and WN (SE for B). Local responses
protect all three. Once W or N is White at most one axis duty can be
unhit. At the opening, the other axis has at least two vacancies, or is
already hit. Extra White stones anywhere only help. The checker
explores all 119 reachable local colorings, including arbitrary White
gifts before, between or after Black moves.

**Release property.** If a terminal is taken by Black and its contact
does not get hit by White, this move goes to the list, not a local
payment. In A labels a first-step S or E gets W or N respectively,
hitting its contact. Later, for S with W not White, N is White, so
SCN is already hit; WCE does not involve S. Similarly for E.

**Ordered-prefix test.** A target contains two full contacts. Suppose
the list of each terminal, up to and including the other terminal, lies
in the target. If the target ever became all Black, consider the first
of the two terminal moves. It was released. The other terminal was
still vacant, so a point inside the target had to be taken by White.
This also works with arbitrary interleaving between stations.

This test proves two types of obligation:

* The ordinary four sites Q_X and P_(X+F), together.
* The pulse E_X, P_Y, Q_U, W_V together. These are the first three
  and last three points of the real SE seven starting at E_X. Since
  X is A and V is B, the first choices at the two full contacts are
  exactly E_X and W_V. No other window has to be guaranteed to make
  this payment valid.

Run `python3 -B check.py` (standard library only). It checks both
ordered prefixes and the distances, then expands all four directions
at 60 distinct physical starts. Containment of one of these obligations
or a local duty gives H,V,NE,SE = 60,60,58,54. As before, NE starts at
N for residues 4,5 and SE starts at E for residues 6..11 are uncredited.
The physical coordinates matter: a matching residue is not enough.

## Sharp response radius under the three local duties

At X=(0,0) write the seven as

    E_X   W_Y   S_Y   C_Z   N_U   E_U   W_V ,   Z=(1,−2).

X,Y,Z,U are A and V is B. Use these Black/forced-White pairs:

    X: W/N, E/C      Y: W/N       Z: W/N, C/E
    U: N/W           V: E/S, W/C .

Each deviation costs a local duty on Black's next turn. After these
eight replies the only vacancies on the seven are S_Y=(3,−2) and
E_U=(6,−5). Black takes the former, forcing White three steps away,
or completing the seven on move ten. The implemented rule pays the
latter by its second choice. This lower bound uses only the local
duties and the one real seven, but does **not** drop the local duties.
