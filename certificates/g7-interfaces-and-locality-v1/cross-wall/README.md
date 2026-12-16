# A sharp upper bound even if every cross chooses its own phase

Use the same five-point crosses as in `cross-pulse`. On the integer
plane each station x=(i,j) has center c(x)=(2i-j,i+2j) and four neighbors
W,S,N,E. Black moves first, White blocks. Assume a single strategy
from empty guarantees WCE and SCN at each station and **either** WN
(type A) **or** SE (type B) there. Type may vary arbitrarily with the
station, even nonperiodically; pick either witness if both work.
Type is a guarantee across all histories, not an after-the-fact choice
in individual plays.

Then that strategy guarantees at most **29/30** of all real seven-window
starts counted across four directions, in upper square density.
The construction in `cross-pulse` attains the bound. This is conditional
on just three duties of ES 1/2 per station. No window allocation, port
protocol, local-response, or memory assumptions are imposed. This is
not a G7 upper bound without those duties.

## Short obstructions

On station indices define

    F=(1,1), G=(2,0), D=G-F=(1,-1), K=(1,-3),
    Z=K+D=3G-4F=(2,-4).

Use the following labels for **literal** seven-point windows. A + window
at x starts at W of x shifted by k(1,1) and runs along (1,1). A −
window starts at N of x shifted by k(1,-1) and runs along (1,-1).
For L,R,J take k = −2,−1,1 respectively. These six window types have
distinct (direction, starting-site label) pairs. The start point and
type recover the actual station x uniquely.

Each row applies at **all** translates of the listed indices; 0 means
the current station. If the specified types hold, both named sevens
cannot be guaranteed together:

    types                                      seven 1    seven 2
    B(0)                                       -J(0)      -L(0)
    A(0) A(Z)                                  -J(0)      -R(K)
    A(0) B(G)                                  +J(-F)     -L(0)
    B(0) A(F)                                  +L(0)      -R(-D)
    B(0) A(F) B(G) A(F+G)                     +R(0)      -L(F)
    B(0) A(F) B(G) B(F+G)                     +R(0)      -R(F)

Mechanism: on an A cross Black can take W forcing N, then C forcing E
or E forcing C. Alternatively take N forcing W, then C forcing S or S
forcing C. Rotate by 180° in B. Using prefixes independently on the
different physical crosses, leave each seven with exactly two empty
points and no White point. Their remaining pairs have one point in
common; taking that point forks two different completions. Any earlier
deviation from a forced move loses a short duty immediately on Black's
next turn.

Run `python3 -B check.py`. It enumerates all 64,32,128,128,32,32 local
type assignments for the six rows without constraining unmentioned
stations. For each it finds a script, then replays every compulsory
reply against the actual coordinates and checks both residual sevens.
At most 20 Black moves including the fork's finish suffice. These are
separate from-empty tests of the same strategy; no simultaneous
realization of the attacks is assumed.

**No double counting.** If different rows used the same window their
relative translation would be forced by the window type and index. In
each such alignment some station has incompatible type requirements;
the checker enumerates the possibilities. Translates of the same row
cannot share a window either. Thus every applicable instance costs a
distinct missing real window.

## Counting

Normalize counts in a large square by the number of stations; write
frequencies up to terms vanishing with inverse side length. Let

    g = fraction A(x) B(x+Z)
    u = fraction A(x) B(x+G)
    v = fraction B(x) A(x+F)
    e = fraction B(x) A(x+F) A(x+G).

The first two rows apply with total frequency 1−g. The other four
give u, v and v−e. Hence the number M of missing sevens per station
satisfies

    M ≥ 1−g + u + 2v − e.

Starts of the g transitions are A and their ends B, so g ≤ 1/2.
Now walk from x+F to x+F+Z by the seven steps

    -F, G, -F, G, -F, G, -F.

An A-to-B endpoint change requires at least one A-to-B step. If the
first three types are A,B,A, the first rise can be ignored; it is
immediately cancelled. Summing the step counts, each G gives u and
each −F gives v. The cancellable first turn has frequency e. Thus

    g ≤ 3u + 4v − e ≤ 3(u + 2v − e),

where the last inequality uses e ≤ v. Consequently
M ≥ 1 − 2g/3 ≥ 2/3. There are five physical starts per station in
each of four directions. The guaranteed fraction is at most
1 − (2/3)/20 = 29/30. All shifts have bounded length, so moving the
box or clipping witnesses changes the counts by only O(side length);
the argument works without assuming existence of limiting frequencies.
