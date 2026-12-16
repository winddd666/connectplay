# Eight separate gap attacks for the 232/240 diagonal construction

Run `python3 -B check.py` (standard library). This is an empty-board
Maker–Breaker **contract obstruction**, not a Black win in G7.

The mechanism is to charge distant literal diagonal sevens by playing on
small obligations which force the White payment elsewhere. Those real
sevens then force payments of their own. A horizontal gap needs a joint
finish: two neighbouring obligations are kept live rather than prepaid
independently. One exceptional White reply breaks the first fork, but a
second Black pivot deals with it.

## What must change

Use the determinant-60 diagonal W10 construction (232 real window
classes) of the bounds-and-constructions package. Its 48 short target
classes are listed from zero in `ROWS`, in the order H, V, SE pairs, NE,
SE triples. The checker recomputes the baseline coverage geometrically;
it does not need the baseline White strategy to verify these attacks.
Require White to prevent Black taking **all points** of each translate of

* short classes 0 through 33 except 1, 5, 6, 16, 22, 23 (28 classes);
* the 16 old literal seven classes used as forcing targets below, including
  mirror images. Requiring all 232 old literal classes suffices.

Even one specified physical copy of **any one** of the eight missing
classes is then too much. The eight attacks are alternatives, not a
simultaneous play. White may share history and reply anywhere. A no-loss
improvement must therefore relax at least one of these 28 short promises;
nothing says relaxing it alone suffices. The bound does not follow from
the old real windows alone.

## Coordinate and replay conventions

Periods are (6,−6) and (5,5). The affine mirror (x,y) ↦ (y+7,x−2)
permutes the retained duties. Matching a class uses the two residues
(x+y mod 10, x−y mod 12) of the lexicographic minimum and **exact relative
offsets**. Moves are never folded. These four representatives and their
mirrors exhaust the missing classes:

| direction, first point | short / old real classes used before mirroring | Black moves at most |
|---|---:|---:|
| SE (5,3) | 13 / 7 | 53 |
| H (6,1) | 7 / 0 | 8 |
| H (1,1) | 20 / 7 | 56 |
| H (0,1) | 20 / 7 | 56 |

Each prefix entry in `data.json` is [class,x,y,offset], with zero-based
offset **in the ordered target**. Classes 0–47 are short translates;
48–51 are literal H,V,NE,SE sevens respectively, starting at (x,y).
After Black plays, one target point remains. Failing to pay it lets Black
finish that obligation next turn. In SE the gap itself is filled at the
last such Black move. In H(6,1) one point remains after seven payments.

For the last two gaps, 43 payments leave a common 26-point problem
specified by the `end` triples. Using the longer residual for H(1,1)
also works for H(0,1): (0,1) is already Black, and the latter does not
need (7,1). After three more forced pairs Black plays (6,1). Of 20
White choices including off-support, 19 admit a direct forced finish
within six further Black moves. After (5,1) the checker replays four
more forced pairs, then Black plays (5,−2); every one of nine reply
choices allows a forced finish within four. Thus the longer branch costs
43+3+1+4+1+4 = 56. Outside-support replies are passes: all later attacks
use only the remaining support.
