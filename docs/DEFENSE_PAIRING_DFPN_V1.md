# DFPN with independently checked pairing leaves, version 1

The new `tools/local_game_pairing_dfpn.cpp` adds the existing bounded matching
detector to the audited 64-cell DFPN. The old DFPN, basic solvers, matching
header and both Python checkers remain unchanged. This is a search ordering
experiment on identical finite strip games, not a new global defense claim.

The only additional solved leaf is a concrete collection of disjoint free-cell
pairs such that every live target contains a complete pair. Maker cannot claim
both cells of a pair when Breaker answers its first cell with its mate. At a
Breaker turn the exact number of empty cells is odd, so at least one cell lies
outside the even-sized union of pairs; Breaker can take it before following
the pairing strategy. Neutral moves and dense relabelling preserve this
argument because neither discards an actual empty cell.

The detector has the same at-most-24-live-edge gate as the existing basic
pairing solver. Its default node budget is 128; the environment variable
`CONNECTPLAY_PAIRING_NODES` permits explicit ablations including 0, 32 and 128.
A failed or exhausted matching search supplies no negative conclusion. Only
a witnessed matching gives proof number zero. All prior terminal checks,
exact dyadic potential checks, AND/OR recurrences, saturating arithmetic,
state counting, cache identity, and unknown-on-budget behavior are retained.
No new positive proof-number initialization heuristic was added.

The output format is `residual-hypergraph-pairing64-v1`. Defense collectors
stop at a pairing leaf and record its exact state and labelled pairs. Attack
collectors reject a pairing-safe state. All opponent moves, including twins
and legal neutral moves, are still enumerated during proof collection. The
unchanged Python set/integer checker validates every reachable choice and
matching without trusting native pruning or proof-number calculations.

## Acceptance evidence

`certificates/defense-pairing-dfpn-v1/acceptance.json` binds the source, header,
checkers, wrappers, static executable and all test artifacts. Twenty tests
passed in 26.04 seconds under CPU affinity 0–1 and a 119-second outer limit.
The pytest base directory was new and explicit, retaining all artifacts.

- A static build and a fresh UBSan build each tested all 32,768 four-cell
  target families at pairing budgets 0, 32 and 128: 196,608 complete proofs.
  Every answer matched the original labelled `LocalGame`, and every proof
  independently replayed with its exact reported state count.
- Another 256 randomized six/eight-cell families covered redundant targets,
  unused cells and budgets 0, 1, 32 and 128. On 195 separate families, budget 0
  reproduced every old DFPN statistic and choice exactly, apart from the
  explicitly different algorithm/format names and new zero pairing counters.
- Controls covered strict potential equality, safe families with no covering
  matching, both residual turn parities, bit 63 and full 64-bit masks,
  state-budget exhaustion, malformed masks and malformed matching budgets.
  Changed side/targets, missing choices, omitted neutral replies, incomplete
  pairs, overlapping pairs and out-of-range pairs were rejected.
- The actual batch and solve wrappers propagated the explicit new source
  hash correctly. Complete upper-strip controls were unsafe: width 7 used
  16,571 search states / 1,048 proof states; width 8 used 677,044 / 1,801.
  These used pairing budget 32. Width 8 is worse in search-state count than
  the original DFPN's 527,136, despite its smaller final proof. A stronger
  safe leaf can alter DFPN exploration unfavorably; improvement is empirical.

The C++ source SHA-256 is
`4cc4390615d19dee9419127c830b97718a6928212704d05074f5c62b3d3bab5c`.
The static executable SHA-256 is
`cb28f865559d5c306f361b402c6ace9a5f589ab7853df612f891d7e349ca2ec0`.
The unchanged matching header SHA-256 is
`745b68c8af9ebcf4334f879646e07f3736df033566ef9d0123398352f72cf14e`.

## Bounded remote comparison

The planned matrix contains width 9 and width 10 upper-strip families, each
with matching budgets 0, 32 and 128, plus the width 7 complete proof control.
Each case has 50 million new-state and 600-second native limits. A registered
session guard limits the whole batch to 1,800 seconds, four idle CPUs selected
from 32–39, nice 19, 64 GiB address space per process, 64 GiB available-RAM and
8 GiB disk floors. All work and temporary files stay in the new xzq directory.
Exhaustion remains unknown. Actual launch identity and final results will be
recorded after source/input hash verification and idle-resource preflight.

The frozen batch started at 19:58:44 UTC on September 5 (03:58:44 Beijing on
September 6), in `/home/amax/xzq/connectplay-strip-pairing-dfpn-v1-20260906`.
Launcher PID 56964 registered session/PID 56965, start ticks 133596146, on idle
CPUs 32, 33, 34 and 35. Shutdown begins at 20:28:34.991 UTC, with the absolute
hard deadline 20:28:44.991 UTC. All 72 payload files and all child working
folders, affinities, nice values and address-space limits passed postlaunch
checks. `deployment-summary.json` binds the package, matrix and identities.

The first width-9 comparison is complete and independently verified unsafe:

| Matching budget | Search states | Native seconds | Proof states |
| --- | ---: | ---: | ---: |
| 0 | 5,556,619 | 12.199 | 5,889 |
| 32 | 1,002,314 | 3.621 | 2,799 |
| 128 | 1,001,608 | 3.572 | 2,799 |

Budget 32 therefore cuts width-9 search states by about 82%, but width-8 had
regressed. Width-10 results and independent cold replay remain pending here.


The entire remote batch then completed normally in 320.085 seconds:
`exit_code=0`, `successful=true`, `remaining_members=0`. An independent /proc
scan found no member of session 56965; all 72 source payload hashes still
matched. The collection at `completed-20260905T200722Z/` contains 46 verified
small metadata/compressed-output files. All four complete proofs were again
independently replayed locally; all three unknown native outputs were parsed
and bound to their reports without inventing a proof.

Width 10 remains unknown at 50 million new states for every matching budget.
Native elapsed times were about 262, 272 and 315 seconds for budgets 0, 32 and
128. Thus the present comparison gives a substantial width-9 optimization,
but no additional solved strip width and no global seven-in-a-row defense.
The state limit was exhausted, not disproved by a certificate. Increasing
matching search from 32 to 128 is not supported by the observed cost/benefit.

A supplemental static/UBSan control also forced the explicit serialized pair
`[62,63]` while all 64 dense labels remained active (21 triples plus that high
pair, 22 total live edges). Budgets 22, 32 and 128 all returned a one-state
safe certificate, independently replayed. Six proofs took 0.061 seconds and
are bound in `supplemental-high-pair-acceptance.json`; running source stayed
unchanged. This exercises high-bit pair serialization directly rather than
only a sparse input subsequently relabelled to small indices.
