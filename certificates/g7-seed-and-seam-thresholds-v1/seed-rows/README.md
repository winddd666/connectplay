# Which reset rows work? A sharp density and a rigid equality case

This concerns **pre-seeded** pure blocking, not empty-board G7. In the
particular cross-and-pulse certificate language defined below, one
initial White stone per 35 points is optimal for full coverage. With
no period assumption the seed rows can follow **any bi-infinite
sequence of gaps 5 and 7**. With isolated, row-constant resets those
are exactly the possibilities. At periodic minimum cost even arbitrary
station-by-station choices reduce to the spacing-seven construction
(up to translation). This is **not** a necessity result for unrestricted
strategies, or even for all strategies protecting the same local duties.

## The certificate language

Use the crosses and physical responses of `one-thirtyfive`. Station
(i,j) has center (2i−j,i+2j) and unit arms W,S,N,E. The type of each
station is fixed before play. The possible local witnesses are:

    A:  WCE SCN WN           terminals P=S, Q=E
    B:  WCE SCN SE           terminals P=W, Q=N
    Z:  C (pre-white) WS NE  no terminal

Write P=WS and Q=NE. In **station** coordinates, set
Y=X+(1,−1), M=X+(1,−2), U=X+(1,−3), V=X+(2,−4).
Two more allowed witnesses are:

* Ordinary: Q of X together with P of Y.
* Pulse: E of X, P of Y, Q of U, W of V together, when X is A or Z
  and V is B or Z.

A seven is certified only by **containment of a whole witness**. This
is the definition used for the negative statements below.

For an arbitrary type field, use the same local rule as in
`one-thirtyfive`. Link each ordinary pair of terminals as first
choices unless X or Y is Z. Then for each eligible pulse link the
P terminal at Y and Q terminal at U as next choices unless Y or U
is Z. Skipped witnesses already contain a hard contact. In every
active pulse the earlier choices, if present, are E at X and W at V.
Thus the same first-vacant ordered-prefix proof works. Each contact
can be in at most one ordinary and one pulse list entry. Distances
between ordinary terminals are 1–3; between pulse terminals 2–4.
The observation bound refers to stones on the board: the type field
is a fixed part of the rule. Passes and extra White stones are allowed.

## Flexible row construction and exact isolated-row grammar

Make every station whose center has a given y the same type. Concatenate
`ZBABA` and `ZBABABA` arbitrarily in both directions. All sevens are
certified. Every axis seven contains a length-three axis duty or its
pre-white center, since centers occur every five sites. All diagonal
tests are local to seven consecutive center rows: any complete contact
contains W or E on the station's center row; the single ends of a
pulse also lie on their own center rows. For either diagonal direction
there are just five starts horizontally modulo 5.

Run `python3 -B check.py`. Every seven-row subword lies in a concatenation
of three of these blocks. The checker verifies all nine subwords directly
at the ten diagonal starts. For the converse, exclude adjacent Z rows and
enumerate the seven-letter words passing the same tests. Repeatedly drop
any word missing a possible predecessor or successor with a six-letter
overlap. No word on a bi-infinite legal sequence can disappear. Exactly
the same nine survive. Each contains Z, and the only two starting with
Z are `ZBABAZB` and `ZBABABA`, forcing the claimed cuts. Adjacent Z rows
are excluded only in this row-language converse.

## One seed in every seven-station neighborhood

Now allow a completely arbitrary assignment. The SE seven starting at
E of X consists in order of E at X, W and S at Y, C at M, N and E at U,
and W at V. Its only possibilities are the pulse above or a Z at one
of Y,M,U. In particular a Z at the opposite endpoint alone does not
fix a wrong type at this endpoint. The checker tests all 243 typings.

Use new station coordinates (i,k)=(i,j+2i). A station of type B as
X needs a seed in the next column at row offset −1,0,1. A station of
type A as V needs the mirrored seed in the previous column. Hence every
translate of

    K = {(0,0)} ∪ ({−1,1} × {−1,0,1})

contains at least one seed. Summing over large squares gives seed
density at least 1/7 among stations (the boundary is only linear),
or 1/35 among physical sites. The argument also works in tilted boxes
corresponding to physical squares.

## Unique perfect placement

Suppose every translate contains exactly one seed. This necessarily
holds for a periodic assignment attaining equality: the average count
is one and all counts are at least one. It need not follow from an
asymptotic density alone in a nonperiodic field.

Let f be the seed indicator and T the sum of the seven shifts in K.
Then Tf=1 and T^7 f=7^6. Modulo seven, the seventh power of the sum
of commuting shifts is the sum of their seventh powers. Thus
sum over u in K of f(x+7u) is divisible by seven for every x.
All seven bits agree, and K contains zero and generates the lattice.
So f is periodic under 7 times either coordinate vector.

Translate a seed to the origin. On the 7-by-7 residue group, place
its K and then repeatedly pick the least uncovered point and try every
disjoint K covering it. The program finds just k=2i and k=−2i modulo
seven. Because the seed in each neighborhood is unique, the types
of all nonseeds are forced by its side. The former placement fails
the actual NE seven from (−3,6). The latter has 2k−3i=0 mod 7,
exactly the center y=0 mod 7, with types `ZBABABA` by center y.
