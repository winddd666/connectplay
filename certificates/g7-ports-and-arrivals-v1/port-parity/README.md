# Completing virtual ports: sharp real-reply costs, including fillers

A signal can run through several stations before a real White stone
is placed. Conversely a station that runs out of space can require a
real transfer even when no signal is needed. **Add dummy port edges
to pair the odd stations.** This resolves both issues at once and gives
simultaneous sharp bounds on every cut of a tree.

## Finite model and compatibility condition

A finite loopless multigraph G has one finite station per vertex. There
is an even total number of vacant real cells. Each edge carries one
initially unused virtual point at each end. The local blocking game at
each station is safe with Black to move, allowing Black to play **any**
free local real or virtual point. Local forbidden sets may contain
multiple ports. Pretreat any fixed old colours by deleting White-hit
sets and subtracting Black points.

For every required global target X impose this condition: for **every**
assignment of opposite colours to the two ends of every edge there is
a local forbidden set whose real part is contained in X and whose
virtual points are all assigned Black. For example a pair of local
arms with complementary markers protects their union. The condition
does not follow from local safety alone.

One physical reply must follow every physical Black move, including
when no active obligation needs it. A transfer counts if the two real
stones are in different stations. Let O be the initially odd real
vacancy stations, ∂G the odd-degree vertices, and D=O△∂G. Then

* the total transfer count can be kept at most |E(G)|+|D|/2;
* for any station metric the total distance can be kept at most the
  sum of edge lengths plus a minimum perfect matching length on D;
* given a tree on the stations, simultaneously for **every** tree-edge
  cut S, the number of real replies crossing it can be kept at most
  the number of G-edges crossing it plus (|S∩D| mod 2).

These are worst-case sharp over compatible ledgers on the specified
graph and initial parities, not lower bounds for every ledger.

## Proof

D is even. For a perfect matching on D add one new edge per matched
pair. Its virtual points are unused by all targets. Extra irrelevant
moves preserve local safety: ignore a Black move off the active
support and give White any free point. Extra White stones only help.

Every station now has an even number of free real plus virtual points.
At a real Black move the receiving station is left with an odd number,
so it can always answer. If White chooses a virtual point, play virtual
Black at the other end. The sending station returns to even; the next
one is odd and replies in turn. This also works around cycles and on
revisits. Each edge can only be used once, so a real White reply ends
the process. The edge trails used by the different turns are disjoint.

To see why the real targets are safe, take any settled state, even with
real cells still vacant. For a scratch calculation keep only local
targets whose real parts are already entirely Black. After accounting
for used markers these are safe games on unused virtual points alone:
we removed obligations and can ignore any response off the remaining
support. Complete the unused edges as follows. Give one end free White,
play Black at its mate and continue with the local responses as above,
stopping a chain if no reply is needed. Repeat on an unused edge until
none remain. There is no all-Black local target on this scratch
completion. This contradicts compatibility if any real X had already
filled. A completed Black target would persist through White's reply,
so the argument also excludes a loss at the preceding Black move.

Each real transfer uses a nonempty trail. The endpoints' distance is at
most its length, and endpoints on opposite sides of a cut require a
crossing edge. For count use any matching; for distance use a shortest
one. For the tree, pair unmatched D vertices bottom-up within each
subtree, leaving just one unmatched to send upward if the subtree has
odd D parity. The root has none left. This single matching crosses
every tree cut the stipulated zero or one times. These are aggregate
bounds, not a bound on the radius of one reply.

## Sharpness with literal sevens

For any G and any even O, take a sparse board. For edge uv place a
separate horizontal seven: its first two cells are in u and v, and the
remaining five in u. Give each of those five its own vertical mate
in u and require that short pair as well. Add one further isolated
short pair per station and one isolated, otherwise idle real cell per
vertex of D. Widely separated rows avoid any other seven. Real
parities are O. In the local proof pair each endpoint with its own
incident marker and use the prescribed short pairs. Opposite marker
colours imply the compatibility condition for each seven.

Black first charges one end of every short pair, taking all five
on-window pads of each seven. White must take each mate. Black then
takes the first endpoint of each seven, forcing its second endpoint.
These are exactly the G transfers. Only the one idle point per vertex
of D remains. Requiring actual placements forces a perfect matching
on these points, with at least the stated cost for count or distance
and at least the parity cost on every tree cut. This uses real sevens
**and** short duties, not bare G7. It is sharp for the stated placement
convention, not for a variant allowing pass or termination as soon as
all targets have been blocked.

Run `python3 -B check.py` for finite sanity checks: four-vertex
multigraph parity propagation with all response choices, tree-cut
matchings, and 24 physical sharpness samples. The proof, not those
samples, handles arbitrary finite size. It does not justify unbounded
propagation on an infinite connected graph.
