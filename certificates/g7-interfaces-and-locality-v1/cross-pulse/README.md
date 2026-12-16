# Five real cells, three ports: second-order buffering reaches 29/30

On the empty square lattice Black moves first, White blocks. One stone
each; a window means seven consecutive real points. This is a separate
construction at **232/240** (96.67%), not a higher record or a full
defence. Against the all-A construction on these same crosses, six SE
windows are gained and two NE windows lost. It is **not** an extension
by inclusion of that or any previous 232.

The main device is to let a second port read a **previous port's color**.
Two ordinary seam promises ensure adjacent 2+2 segments. The extra
protection straddles *two* seams, on a 1+2+1+2+1 window whose middle
point does not even have to be used.

## Rule from scratch

For every pair of integers (i,j) put a five-cell cross at
C=(2i-j,i+2j), with its four cardinal neighbors W,S,N,E. These crosses
partition the plane: their five offsets are distinct modulo x-2y mod 5,
and the center lattice has determinant 5. Use A when
floor((i-j)/2) mod 6 is 0,1,2 and B otherwise. The period generators
(1,1),(6,-6) in station indices are (1,3),(18,-6) on the board; area 60.

Add virtual ports p,q,s at each station. Type A has these six local
obligations, never to be filled completely by Black:

    WCE    SCN    WN          WSp    NEq          Eqs

Type B is the half-turn exchanging W/E, N/S **and p/q**, keeping C,s.
Thus the real pair is SE and the last obligation Wps. The three purely
physical duties have ES sum 1/2; all six including ports have 7/8.

Local responses (first Black move may itself be virtual):

* If N, take W and pair CS,Eq. Leave p,s unused: a move on either
  receives a pass, **not** a p–s relay.
* If q or s, take N and pair WC,Sp, and E with the other of q,s.
* Otherwise take N and use CE,Sp,qs, replacing the opening point in its
  pair by W if it occurs.

Each unhit duty has a complete available pair. Apply the stated
involution for B. All-A below uses the same rule with s isolated:
a reply on that dummy point can be recorded as a pass.

Connect q at X=(i,j) to p at X+(1,-1). In the two-phase construction
connect s at every A station to s at X+(2,-4); this bijects A onto B.
A White port reply induces an immediate Black input at its mate, then
follow the local reply there. Stop at a real move or pass. Every used
edge has one White end and one Black end. Both ends were vacant before
their first use, since a physical input cannot be on a port.

Only q–s for A and p–s for B can forward a virtual input to another
port. The checker follows the longest possible chain in both directions
from every port of the twelve station residues: at most **five edges**.
This is a direct online policy, not a compactness argument. Replace
passes by extra harmless physical White stones if necessary. Ignore
such stones in the local simulations; if a suggested real reply is
already White, pass again.

## Why a second-order promise works

After a local reply, if a duty's real points are Black, some port in
the duty must be White or there must still be at least two free ports
there, since Black could otherwise finish immediately. The checker
tests contradictions **only** by unit propagation: a single unassigned
port with all other points actually Black is forced White; its mate
is actually Black. Do not infer that a clause with two untouched ports
already has a White endpoint. To check a supposed last black move,
just continue the virtual chain before testing the physical window:
White cannot have removed any Black point.

For a SE line beginning at N of station X, the eight consecutive points
are

    N_X E_X   W_Y S_Y   C_Z   N_U E_U   W_V
    Y=X+(1,-1),  Z=X+(1,-2),  U=X+(1,-3),  V=X+(2,-4).

On a fully Black first 2+2, q_X and p_Y must both be White, impossible.
Likewise for the next 2+2 starting at N_U. The difficult seven starts
at E_X. If X is A (hence V is B), fully Black WS at Y and NE at U
force p_Y and q_U White. Their mates q_X and p_V are Black. E_X and
W_V now force **both** s ends White, the contradiction. This argument
does not use the center Z. No cross can be substituted by another
copy having the same residue.

## Independent recount

Run `python3 -B check.py`; no nonstandard modules. It checks the eight
first moves and all residual pairs, exact lifted coordinates, port
involutions, maximum path length, and the following nested sets of
guarantees **within the new phase choice**, by propagation on every
real window with a representative start:

    real duties only      60 60 58  0   178/240
    + ordinary p,q        60 60 58 48   226/240
    + second-order s      60 60 58 54   232/240

Columns are H,V,NE,SE. The eight uncredited starts are N of stations
with (i-j) mod 12 in {4,5} for NE, and E at 6 through 11 for SE.
The separate all-A baseline with ordinary ports gives 60,60,60,48.
These are coverage guarantees, not probabilities of winning.
