# One western endpoint: a composable repair at vertical spacing eight

Use physical seven-windows on the full plane, pure blocking. As in
vertical.md, Black stones may arrive in any order, with arbitrary
horizontal offsets. Now require only that their **vertical coordinates
differ pairwise by at least eight**.

White always plays the eastern neighbor of the latest Black stone.
After every finite prefix White can simultaneously certify all activated
windows by a matching of empty sites and keep at least five free sites
in every unpaired cold window. No pair crosses between packets. Thirteen
of a packet's fourteen endpoints are within Chebyshev radius three
of its center. The remaining endpoint is just **one** of

    (−4,−4)   (−4,0)   (−4,4).

The prior radius-three impossibility in eight.md holds even with
unlimited rematching. Thus for this spacing, within the same-packet
model, one extra endpoint per packet is sufficient and a uniform
allowance of zero is impossible. On the hard chain the interior
obstruction actually forces at least one extension in every five
consecutive packets. No optimal frequency is asserted.

## Building packets

After playing east, pair two of offsets 1,2,3 on each of the other
seven rays. On exactly one western ray replace the choice by a pair
of offset 4 and one of 1,2,3. Enumerate the 3 × 3⁷ = 6,561 recipes,
not game histories. Retain only packets where all windows through the
center have White or contain a pair, and every other unguarded window
contains at most two endpoints. This leaves **190** recipes (75
southwest, 40 west, 75 northwest).

## Why a one-dimensional transfer is exact for this menu

Sort the Black stones by decreasing y. With radius four, two
nonconsecutive centers differ vertically by at least 16, so their
supports are disjoint and no real seven can meet both: 16−4−4 > 6.
Only consecutive packets can interact.

For consecutive centers separated by d, form the relation R(d) of
compatible recipes. Exclude actual translated site overlaps. Also
exclude any translation superposing a load-two unguarded window
from one packet with a positive-load unguarded window from the
other, in either order. This is exact: if either packet guards a
window, there is no debt; otherwise the loads add, and three
endpoints is the first violation. Starts are compared at the same
direction and physical coordinates. There are only **57** displacements
with a non-complete relation (19, 17, 17 and 4 at heights 8, 9, 10,
11 respectively). Every other displacement is automatically complete.

## No strip length cutoff

For a nonempty set S of possible last recipes write R(d)[S] for all
possible next recipes. From the full menu take images under every
non-complete displacement, retaining inclusion-minimal sets and
iterating. Dropping supersets is safe because relational images are
monotone. This stabilizes at **36** sets, the smallest of size 52.
The checker separately tests the only invariant needed:

    for each retained S and every d, some retained T ⊆ R(d)[S].

All retained sets are nonempty. The initial menu contains one, so
after every finite displacement word the reachable set still contains
one. There is no assumption of periodicity or a bound on the number
of arrivals.

This is constructive: when a stone arrives, keep every actual White
move. Sort the current centers and propagate sets down the chain,
remembering a possible predecessor for each supported recipe. Pick
a final recipe and trace the pointers back. Only the certificates
of unplayed pairs may change. This proof **allows global rematching**;
it does not give the bounded-recourse guarantee of vertical.md. Past
White moves cannot collide with later Black choices under the spacing
condition. Restricting to straight open W10/W12 strips or the 20×20
square, substitute a legal adjacent White move if east is outside;
discard clipped pairs and pairs touched by actual White as before.

Run `python3 -B west.py` with no external inputs. This is a perpetual
reserve under separated arrivals, not full defense against arbitrary
Black play.
