# Component proof leaves with exact neutral-cell accounting

The new checker `src/connectplay/component_residual.py` accepts a sufficient
defense leaf consisting of independent smaller Maker-first games. The new
`tools/local_game_component_dfpn.cpp` and `tools/residual_components.hpp`
implement a bounded discovery mechanism. Previous potential, pairing and
DFPN sources remain frozen and unchanged.

## The composition argument

At a residual state, let n be the exact number of empty cells. Partition the
active support into nonempty disjoint sets, with every live target contained
in exactly one set and every set equal to the support of its assigned targets.
The checker verifies these conditions using sets. Maximal connectivity is not
required: grouping several independent components into one part is sound too.

A part with s active cells receives s + (s mod 2) cells. Each odd support
therefore receives one distinct empty cell outside all current targets. The
condition sum(s + (s mod 2)) <= n proves that these cells really exist. A
constructive allocation takes the neutral cells in increasing order and
assigns one to each odd part. Remaining neutral cells form an extra block.

Every component game starts with Maker and has even size. After Maker moves
in a component, Breaker immediately follows that component's certified reply.
Even size ensures that a legal local reply remains. Once its targets have all
been blocked, arbitrary local replies complete the strategy. Moves in the
extra neutral block can be paired. If the residual root is Breaker's turn,
n is odd while the allocated component total is even, so at least one
unallocated neutral remains. Breaker takes one first, making the extra block
even, and then uses the same response strategy.

Failure of the allocation test does not prove a loss. Nor does failure,
unsafety or exhaustion of any proposed Maker-first child establish a negative
verdict for the parent. This mechanism only certifies the all-safe case.

The proof format `residual-hypergraph-components64-v1` retains the existing
choices and pairing leaves, adding rows `[empty_count, targets, support_masks]`
in `component_leaves`. Child games are reconstructed and independently
replayed through the same proof DAG. Every component child must have strictly
smaller empty_count, as must every ordinary move. Thus shared nodes cannot
justify themselves through a cycle. Equal child games may reuse one strategy
DAG after separate physical component mappings. Duplicate, conflicting and
unreachable rows are rejected.

## Native discovery and scope

The independent small solver uses labelled Maker/Breaker bitboards, ordinary
exact minimax and full legal moves. It uses no potential leaves, matching,
residual reduction, twin pruning or proof numbers. Only components with at
most eight active vertices are attempted. An odd support of at most seven
vertices receives one neutral, so every small local board still has at most
eight cells. Larger components are skipped.

`CONNECTPLAY_COMPONENT_STATES` is an explicit per-proposal state budget,
shared across uncached child solves. Zero disables component discovery before
partition work. The default native setting is zero; experiment wrappers pass
an explicit value. Complete positive and negative child verdicts are cached
with full `(local_size, target_vector)` equality, up to 100,000 entries.
Unknown is not cached as a loss. A negative child only rejects the proposed
sufficient leaf; the original DFPN search then continues. Cache hits do not
require extra solver states.

Discovery does not itself supply the final certificate. The ordinary complete
collector independently reconstructs every winning child strategy with the
original game state budget, includes every opponent move, and records shared
component nodes. Exhaustion while collecting children yields unknown before
any solved result is printed. The unchanged DFPN recurrence and saturation
rules still determine all other decisions. Search and certificate component
costs are reported separately.

The first audit of the root-provided checker found no unsound leaf. Ownership
changes materialized a one-shot component iterable before repeated traversal,
made the certificate size type strict, and corrected error labels. The original
file and SHA remain in `component_residual.initial.py` and `initial-source.json`.
The small C++ solver additionally owns its short target vector and validates
its local board and mask bounds.

## Verification

The final static and fresh UBSan builds passed 17 tests in 26.68 seconds, under
two local CPUs and a 119-second outer limit, with a new explicit pytest base
directory. Evidence is in `certificates/defense-component-residual-v1/`.

- Component budgets 0 and 8,192, both builds, and every one of the 32,768
  four-cell target families: 131,072 complete proofs checked against the old
  labelled `LocalGame` and independently replayed by the new set checker.
  The separate labelled small solver also matched all 32,768 exact truths.
- Another 256 random six/eight-cell families plus explicit disconnected
  examples covered budgets 0, 1, 128 and 8,192. With budget zero, 130 cases
  reproduced every previous pairing-DFPN statistic and choice exactly.
- The composition condition was checked on 17,472 disconnected target
  families with every tested legal parity and neutral allocation, against
  the original labelled game oracle.
- Positive controls include a six-cell safe family lacking a covering
  pairing, repeated identical child DAGs, seven-active-cell parts with real
  padding, and a 64-active-cell root whose high component mask includes bit 63.
- An explicit 25-empty-cell Breaker component leaf succeeds with its spare
  neutral. The corresponding underfunded allocation is rejected. Crossing
  targets, overlapping parts, fictitious neutrals, changed side/targets/size,
  missing child choices, omitted opponent neutral moves, self-reference and
  unreachable proof rows are rejected.
- Four additional static/UBSan budget controls distinguish a one-state safe
  decision from the required full certificate. With the same one-state main
  budget, requesting the complete child DAG returns `certificate_state_limit`
  unknown and emits no partial certificate. These took 0.030 seconds.

The independent wrappers `solve_strip_components.py` and
`run_strip_components_batch.py` record the actual C++ source, both headers,
checker, geometry and executable hashes. They preserve native output as gzip
before replay. Finite strip timing controls and a proposed guarded ablation
are recorded after their actual results become available.


The short controls are fully checked unsafe. With pairing budget 32 fixed,
width 8 used 677,044 main DFPN states and 2.780 native seconds when components
were disabled. Budget 8,192 used 644,675 main states plus 1,302,010 auxiliary
small-game states and 3.029 seconds; the complete proof grew from 1,801 to
1,983 states. Main-state count fell 4.8%, but wall time was about 9% worse.
This is not evidence of an overall speedup. Search, auxiliary work, proof
collection and replay must continue to be reported separately.

The reviewed finite matrix is widths 9 and 10, component budgets 0, 128 and
8,192, pairing budget 32 fixed. Each case has 50 million main-state and
600-second native limits. A registered guard limits the complete batch to
1,800 seconds and four idle CPUs from 32–39, nice 19, 64 GiB address space per
process, and available-memory/disk floors of 64 GiB/8 GiB. Deployment must
finish before 08:30 Beijing on September 6; its actual computed deadline will
be recorded. The new directory is
`/home/amax/xzq/connectplay-strip-components-dfpn-v1-20260906`.

Final acceptance SHA-256:
`7c87eaffd407b99f2a860c6eebd577dbaed033d1a17699cfd8f139874d30693b`.
Static executable SHA-256:
`08f33f2b70904734b5fa8dbcda79cc5a7675202a5ffa353c526eda00fadb769d`.
Native source SHA-256:
`a821137a2a40c2abcc0bbf6caf34a77d6c818380dc90137167599d0012452e31`.
Component header SHA-256:
`7a3a83cb6514a6c6df9cba0f841d70cb1dfbf5af45529285164de095ddeb091d`.
Checker SHA-256:
`225b2db62aaedff0020036670ddc598dfec2fc9539dc3d8b0a49ce8ac9689c50`.

## Guarded six-case deployment

Started on amax77 at 2026-09-06 04:53:28 Beijing. Launcher PID 135534;
registered worker session/PID 135535, start ticks 133924488. The guard selected
idle CPUs 32–35 and read 988.7 GiB available memory and 283.2 GiB available
disk. Every observed child and the launcher has nice 19, the same four-CPU
affinity, a 64 GiB address-space limit, and the new xzq directory as its cwd.
There is no GPU allocation. The earlier pairing-DFPN batch had exited
successfully with zero remaining members; its session was absent in `/proc`.

The new guard starts shutdown at 05:23:18 and has a 05:23:28 Beijing hard
deadline, well before the task-specific 08:30 deadline. The installer checks
this absolute deadline both before creating the directory and immediately
before launch. Startup independently re-read every frozen payload hash and
the actual `/proc` identities and limits. The known width-7 control completed
and independently replayed its 1,048-state attack certificate before the
matrix workers started.

Frozen package: `certificates/defense-component-residual-v1/deployment-source.tar.gz`,
1,083,229 bytes, 68 archive members including its manifest. Package SHA-256:
`d323cb3cc74058fa34fe4bbfca63ea7cc987f52ff87ca3b6e4f549cc46b4c390`.
Matrix SHA-256:
`55ef43a808e801b49db427e8f84151cb350f03b9349ee43aa0e673bd67fda8af`.
The package includes root's independent mathematical/source review, the
accepted tests, positive/negative proofs and the forged-safe rejection.
Deployment and startup records are `deployment.json` and
`postlaunch-audit.json` in the same local certificate directory. Remote
worker log: `logs/worker.stdout`; guardian log: `guard-events.jsonl`.

## Final ablation and cold audit

The batch exited normally with code 0 after 239.624 seconds. Its registered
session had zero remaining members and was absent in a fresh `/proc` scan.
All 67 payload files still matched the frozen source manifest. CPU 32–35 are
released. The collection downloaded only 73 small metadata/log/compressed
proof files, totaling 679,982 bytes. The four decided proofs, including the
control, were independently replayed again locally; all three unknown native
outputs were parsed and bound to their reports without treating them as
attacks or exclusions.

Pairing budget is 32 throughout. Native time includes native proof generation;
whole time additionally includes preservation and independent replay.

| Width | Component budget | Result | Main states | Auxiliary small-game states | Certificate auxiliary states | Proof states | Native seconds | Whole seconds |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| 9 | 0 | unsafe, replayed | 1,002,314 | 0 | 0 | 2,799 | 2.310 | 2.709 |
| 9 | 128 | unsafe, replayed | 999,352 | 3,449,765 | 1,139 | 2,799 | 2.687 | 3.086 |
| 9 | 8,192 | unsafe, replayed | 988,155 | 1,237,113 | 1,695 | 2,761 | 2.574 | 2.971 |
| 10 | 0 | unknown, state limit | 50,000,001 | 0 | 0 | — | 217.057 | 217.058 |
| 10 | 128 | unknown, state limit | 50,000,001 | 18,837,564 | 0 | — | 235.945 | 235.945 |
| 10 | 8,192 | unknown, state limit | 50,000,001 | 8,293,059 | 0 | — | 234.338 | 234.339 |

The 50,000,001 counter is the native limit-triggering increment beyond the
50-million budget. It is not a completed game proof. Width 9's main counts
decreased by 0.30% and 1.41%, while measured whole time increased by 13.9%
and 9.7%. Width 10 remained unknown and cost 8.7% and 8.0% more time. These
are observations from this single bounded batch, not universal timing claims.
There is no newly solved width and no full seven-in-a-row defense.

The zero-component runs also exactly matched every original native counter
and proof choice from the earlier frozen pairing-DFPN runs on the same width
9 and 10 target families. Only the new format/algorithm identifiers and zero
component statistics differ. This comparison reads already completed outputs
and performs no repeated search. `comparison.json` binds both final audits,
their source/output hashes, exact regression assertions and same-batch ratios.

The small budget retried many unresolved child games: 26,277 at width 9 and
144,359 at width 10. Budget 8,192 had no unresolved child games and could cache
their completed exact truths, explaining why it used less auxiliary work
despite its larger per-attempt allowance. A future heuristic cache could
remember a full child key and the budget it exhausted, then skip this
sufficient test on equal/smaller budgets. Such a skip must never be recorded
as unsafe, must prefer any subsequently completed truth, and must permit a
larger budget to retry. That cache is only a proposed optimization; it is not
implemented or needed for correctness. The 8,192 runs already avoided these
unresolved retries and were still slower, so another strip batch for this
optimization is not a priority.

Retain the independently verified component proof mechanism and its useful
disconnected positive controls, but use component budget 0 for the present
strip search. Frozen implementations and all source proofs remain unchanged.

Final evidence: `certificates/defense-component-residual-v1/final-audit.json`,
`comparison.json`, and `completed-20260905T205844Z/`. Collection manifest SHA-256:
`3f4a0e6ede57b78ee20d03a2a8c0a3f19697c5784d63f9c412bf7a102a4f2944`.
Comparison SHA-256:
`d8fc6562c6afca16ccd3d79d0781dcd064301a4f63ffcad6e219197b479a21db`.
