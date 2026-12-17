# Axis saturation forces the five-site geometry

Partition the plane in *any* way into stations of at most five sites.
There is no assumed lattice, shape, diameter bound, or periodicity.
Consider one strategy from empty for White in pure blocking, Black first.
A guarantee means Black cannot complete the specified set on any play.

1. All but a zero-density set of horizontal and vertical real sevens have
   a **direct witness**: their intersection with some station has size at
   least three and is guaranteed. No station is nominated in advance.
2. At a station consisting of two guaranteed consecutive triples, one
   horizontal and one vertical, assume one guaranteed pair joining a
   horizontal-only site to a vertical-only site. The pair can be different
   at every station and need not itself be collinear in a game direction.

Then upper square density of guaranteed real sevens, counting all four
directions equally, is **at most 271/280 < 31/32**. In particular, even
arbitrary global White transfers and shared history cannot give 100%.
This is a conditional obstruction on **guarantees**, not a general bound
on low ES, adaptive partitioning, or strategies that protect a positive
fraction of the axial windows without such local witnesses. The saturated
local duties have ES sum 1/2.

Run `python3 -B check.py` here. The Lee branch also uses the independently
verified [four-corners certificate](https://github.com/winddd666/connectplay/blob/800007fef3f4298e304df40f5f2c9e682b7b6690/certificates/g7-strips-and-obligations-v1/four-corners/README.md),
which can be replayed separately as described there.

## 1. No long-range station can hide a capacity deficit

In an N by N square intersect each station with the square. For an
intersection of size m count all axial sevens wholly in the square that
it directly witnesses. The count is at most 2m, with equality for
nonempty intersections only at m=5 with both guaranteed triples
consecutive and perpendicular.

Indeed three sites on one line occupy at least three steps counting
endpoints, so at most five starts contain them. For four collinear sites
the start of a seven containing three must lie between the third site
minus six and the second site, at most six starts. For five collinear
sites it must contain the middle one, at most seven starts. Two different
lines with three sites each would have to intersect in one site, use
all five sites, and have three sites each. They give at most 5+5,
with equality only as asserted.

The sum of the capacities is 2N². At least 2N(N−6)−o(N²) distinct
starts need witnesses. Thus the total capacity shortfall and the total
duplicate witnesses beyond one are each o(N²). Mark every cell of a
non-saturating intersection (at most five per unit of shortfall), and
every interior start with missing or multiple witnesses. There are
o(N²) marked sites. This argument does not charge a long station's
outside cells to the square.

Cut the square into boxes of fixed large side L; discard leftover edges
and boxes touching a mark, a negligible area as N grows at fixed L.
We work inside one unmarked box, always allowing a fixed-width boundary
margin. All stations there are saturated and every interior axial seven
has exactly one witness.

## 2. Two permutations, without assuming a periodic tiling

In one row, the horizontal triples of centers c account for consecutive
intervals [c−5,c−1] of starts. These intervals partition the interior
starts, hence the centers have a single residue a_y modulo five.
Likewise let b_x be the vertical center residue in column x. Site (x,y)
is in a horizontal triple iff x−a_y is 0 or ±1 modulo five, and in a
vertical triple iff y−b_x is 0 or ±1. For example, use the unique witness
for the seven centered at the site. At least one membership holds;
both hold precisely at the intersection of a station's two triples.

Take an inner square of side 5t = L−O(1). In any column there are
3t+O(1) horizontal memberships: in each interval of length five centered
at a vertical triple, the two outside sites are horizontal, as is exactly
one site in the triple. This count only needs the fixed outer margin.
If f(s) counts rows with a_y=s, then

    f(s−1) + f(s) + f(s+1) = 3t + O(1)      (all s modulo five).

Subtract neighboring equations. Since 3 is coprime to 5, f(s)=t+O(1)
for every s. The same argument applies to columns.

Make a 5 by 5 matrix A counting rows by (y mod 5, a_y), and B counting
columns by (x mod 5, b_x). Row sums are t, column sums t+O(1).
In each matrix shift O(1) individual occurrences within their rows,
from surplus to deficient columns, to make both margins t. Decompose
each into t permutation matrices, peeling one perfect matching at a time
(Hall's condition follows by counting the entries of any subset of rows
with multiplicity). Discard each permutation containing a shifted
occurrence. This loses only O(1) occurrences, so all but O(1) actual
rows and columns are represented by the retained permutations.

**Every** retained horizontal permutation a is compatible with **every**
retained vertical permutation b: for each pair of residues y,x there is
an actual row with letter a[y] and an actual column with letter b[x].
Their intersection cannot be a hole in both directions. Compatibility
therefore means just

    for every x,y mod 5,   x−a[y] or y−b[x] is 0 or ±1 mod 5.

The retained pairs form a nonempty complete bipartite subgraph, hence
belong to a single connected component. This is a statement about
possible letters in the box, not a periodicity assumption.

## 3. Three cases and the actual missing windows

Enumerate the 120 by 120 pairs by the condition above. For each edge the
checker reconstructs the five physical stations in a 5 by 5 period:
each horizontal triple has exactly one vertical contact (the vertical
permutation leaves two sites in each row outside vertical triples; both
must be horizontal), and conversely. It counts real diagonal sevens
by translating the intersection coordinates, not conflating equal
residues in different periods.

* **10 isolated Lee edges.** All five stations are centered crosses;
  their intersections satisfy x±2y = constant modulo five. Up to
  reflection and translation this is exactly `four-corners`. Apply its
  two-slope bound of 271/280.
* **50 isolated mixed edges.** One centered cross and four T's. In every
  5 by 5 period each diagonal has five starts whose seven sites belong
  to seven different stations: at least 10 of 100 starts lost.
* **20 L edges.** Within each connected component all L's have no two
  sites along one common diagonal slope. Even if the permutations vary,
  every station with intersection (x,y) on retained lines agrees with
  some such L: choose a retained permutation with the letter of row y
  and another with the letter of column x. These two letters alone
  determine both triples there. Thus one whole slope is lost, apart
  from boundary and exceptional lines, at least 25 of 100 starts.

A seven meeting seven distinct saturated stations cannot be guaranteed.
Name their local duties 012, 034, 13. To charge site 1 take it,
forcing 3; to charge 2 do that and then take 2, forcing 0; to charge
0 do that first move and then take 0, forcing 2. Exchange the axes for
3 and 4. The scripts concatenate on disjoint stations. Any deviation
concedes a mandatory duty on the next turn; otherwise Black fills the
seven. The checker replays all scripts.

For an isolated edge the retained lines have exactly its prescribed
letters. Thus away from O(1) exceptional rows and columns and the
boundary, every bounded patch matches its periodic geometry. On the
Lee branch fill in arbitrary station codes on exceptions: the local
fork and charge inequalities of `four-corners` are needed only away from
a fixed-width neighborhood of these lines. One may assign a mode by the
actual guaranteed exposed windows on intact neighborhoods, arbitrarily
elsewhere. The integer cancellation remains valid, with O(L) bounded
error in total cost. The same O(L) estimate applies to the lost starts
in the mixed and L cases.

Consequently every unmarked L box has guaranteed fraction at most
271/280 + O(1/L), uniformly over all geometries. Let N go to infinity
first, then L. The discarded area disappears and the claimed bound follows.
