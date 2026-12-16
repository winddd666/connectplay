# Four nested sevens can require exactly five tickets

On one horizontal line, four consecutive real seven-windows and nine
short internal duties have a complementary monotone certificate on five
tickets but none on four. Deleting **any one** of the nine internal
duties makes four tickets sufficient. This is an example, not a universal
upper bound for four crossings. It neither counts actual handoffs nor
improves an unconditional plane density.

## Geometry

Left points 0 through 6 are at x = 3−i; right points 0 through 6 are at
x = 6+i. All are at y=0. In each station require that Black never fill
any of the following sets (digits denote local points):

    Left:   034   235   36   146   0156
    Right:  24    1235  0345 0356

In addition the two pads at x=4 and x=5 each have a private mate
one row above. Assign the first pair to the left and the second pair
to the right; require White to block each pair. The four horizontal
windows start at x=0,1,2,3. After removing pads, they are

    A_i ∪ B_(5−i),   1 ≤ i ≤ 4,

where A_i and B_i are the prefixes of length i on their respective
boards. The checker uses bit i for local point i, so e.g. 034 has mask
25. Every short goal fits in some real seven, but we impose the short
goals themselves; requiring only the four long windows is different.

## What the certificate means

Pure blocking with Black moving first, one stone per turn and passing
allowed. Each ticket is a pair of private copies, one per station.
Add arbitrary local forbidden Black subsets involving real and/or
ticket points. Both station games must be White. Whenever a crossing
is filled, every complementary full coloring of ticket copies must
violate some local duty. No other station has access to this pool.

To play, mirror a ticket response as Black in the opposite station until
a real response or pass; only finitely many hops are possible. If a
crossing was already Black, complete the unused tickets hypothetically
starting with the station owing a response. Whenever the response is
not a ticket, give this station an extra White ticket if any remain.
A gift to White does not impair future safety. Mirror each ticket as
before. This yields a complementary completion respecting the local
duties, a contradiction.

Pads do not affect the minimum number: White can treat the two pairs
independently. Conversely Black can charge each pad, forcing White onto
its private mate. This applies in either local game before any tickets
are used. The resulting duties are still monotone, and the completion
condition still holds for the four pad-free crossings.

## One score describes every candidate

For a set S of tickets colored Black on the left, evaluate the local loss
predicate at each of the four real prefixes A_i (no other real point
Black). Let f(S) be the number of these tests that lose. It increases
weakly with S, takes values from 0 to 4, and the failing prefixes are
exactly the last f(S). If f(S)>0 add the forbidden set

    S ∪ A_(5−f(S))

to the left, retaining all internal duties. These requirements only
weaken the original loss predicate. For the right use the dual score

    f*(T) = 4 − f(all tickets outside T).

For the 4−f(S) prefixes not forbidden on the left, their opposite
prefixes must be forbidden with complementary tickets on the right,
so this too only weakens the original. Conversely these two scores
provide the required complementary test on every crossing. Thus no
mixed local duties are overlooked by testing scores alone.

The five-ticket witness lists f by increasing Black mask, starting at 0:

    00000000000000000000033312444444

## Exhaustion without a game-value theorem

Run `python3 -B check.py` (standard library). The game solver keeps
only remaining sets that are minimal under inclusion. A Black move
removes that point from the sets; a White move removes incident sets.
An empty or singleton goal loses at the start of a Black turn. Otherwise
test all active Black points and all active White replies. Inactive
points and passes can be omitted: taking a spare active point is at
least as good for its owner, and no move is needed when no duty remains.

Fewer than four tickets can be padded to four by ignoring new bits.
Search four-ticket score tables in intervals lo ≤ f ≤ hi. Initially
all entries range from 0 to 4. Setting a mask's score to v imposes a
lower bound v on its supersets and an upper bound v on its subsets.
If even the left with lo or the right with dual(hi) loses, every table
in the interval fails. Under ticket permutations retain the option
of a lexicographically least table in the checker's stated mask order:
prune only when a permutation provably decreases every completion at
the first differing entry. No condition on the other game's shape or
geometric symmetry is used.

The checker examines 6,507 intervals after renaming, rejecting 3,089
by left play and 1,106 by right play; the rest branch, and no jointly
safe leaf survives. As a sensitivity check it reruns the search with
each single core duty deleted and validates both sides of every returned
four-ticket witness, including score monotonicity.
