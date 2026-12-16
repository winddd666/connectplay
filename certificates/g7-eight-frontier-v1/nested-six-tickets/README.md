# A four-window seam requiring exactly six tickets

Four nested horizontal sevens can require **six** complementary tickets.
The key lower-bound step is not to search all five-ticket gates.
One opening forces a ticket reply on the right, but the same opening
forces a physical reply on the left. Playing the same ticket next on
the left couples the resulting two smaller tests.

This is a separate instance from the five-ticket example. It is neither
a general upper bound for four windows nor a lower bound on the number
of physical transfers. It does not improve a plane coverage guarantee.

## Geometry

Left points 0 through 6 are at x = 3−i; right points 0 through 6 are at
x = 6+i. All are at y=0. In each station require that Black never fill
any of the following sets (digits denote local points):

    Left:   34   1235  245  016  036  1356
    Right:  14   235   245

In addition the two pads at x=4 and x=5 each have a private mate
one row above. Assign the first pair to the left and the second pair
to the right; require White to block each pair. The four horizontal
windows start at x=0,1,2,3. After removing pads, they are

    A_i ∪ B_(5−i),   1 ≤ i ≤ 4,

where A_i and B_i are the prefixes of length i on their respective
boards. The checker uses bit i for local point i, so e.g. 34 has mask
24. Every short goal fits in some real seven, but we impose the short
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

The six-ticket witness lists f by increasing Black mask starting at 0:

    0000001200020012000300240003004400142344001423440014234400142344

## Eliminating a ticket

Assume a certificate using five tickets (pad smaller pools by ignored
tickets). Consider the normalized form above.

1. Left internal duties alone are safe, but appending the physical
   duty A_4 = 0123 makes them Black-winning. Follow that winning
   attack in the left game. Until A_4 has been filled, White cannot
   answer by a ticket or pass: if the remaining internal duties alone
   were then safe, White could instead have blocked A_4 with a real
   point while retaining safety, contradicting the attack. If they
   are unsafe, Black just plays the internal game. Thus against a
   defending White the attack must fill A_4 with all tickets untouched;
   an earlier win on an internal duty is already impossible.
2. At that point White moves next. Playing only the ticket domain,
   White must be able to force f = 0, since any positive value loses
   with the full A_4. Real moves can be treated as passes here.
   Reversing colors on this same pool shows that Black moving first
   can force f* = 4. The argument concerns a finite board whose
   remaining cells can be filled: an extra stone never hurts its owner.
3. On the right, after Black opens at physical 0, White must therefore
   take some ticket t. Otherwise Black starts the untouched ticket game
   and forces f* = 4, enough to win with B_1 = {0}.
   On the left, Black opening at physical 0 forces an immediate real
   reply 3 or 6 by the internal duties alone, as checked directly.
   Black then takes ticket t on the left.
4. Write h for f* restricted to t White. The restriction of f to t
   Black is precisely the four-ticket dual h*. Necessarily a single h
   passes both tests:
   * right after B0, with h, Black to move;
   * left after B0 W3 or B0 W6, with h*, White to move.

These are separate local tests of the same certificate; there is no
assumption that the two physical openings occur together. In particular
the left reply can be tried both ways, and the left's final White move
may use another ticket.

## Small exhaustive check

Run `python3 -B check.py` (standard library). The game solver keeps
only remaining sets that are minimal under inclusion. A Black move
removes that point from the sets; a White move removes incident sets.
An empty or singleton goal loses at the start of a Black turn. Otherwise
test all active Black points and all active White replies. Inactive
points and passes can be omitted: taking a spare active point is at
least as good for its owner, and no move is needed when no duty remains.

Search four-ticket score tables in intervals lo ≤ h ≤ hi. Initially
all entries range from 0 to 4. Setting a mask's score to v imposes a
lower bound v on its supersets and an upper bound v on its subsets.
If even the right with lo or the left with dual(hi) loses, every table
in the interval fails. Under ticket permutations retain the option
of a lexicographically least table in the checker's stated mask order:
prune only when a permutation provably decreases every completion at
the first differing entry. No game-value or symmetry theorem is needed.

| Left reply | Intervals | Right failures | Left failures | Joint successes |
|---|---:|---:|---:|---:|
| 3 | 7,267 | 3,490 | 1,176 | 0 |
| 6 | 7,861 | 3,783 | 1,281 | 0 |

The remaining intervals branch. As an independent cross-check, all
2,068,224 raw monotone four-ticket tables without renaming gave 98,779
right passes and 1,937,553 or 1,969,445 left passes, with zero overlaps
in both cases. The bundled checker only needs the interval test.
