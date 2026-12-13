# Exact finite-period recombination of declared safe policies

The current 293-entry policy library cannot cover more than `11/12` of the seven-in-a-row line classes in any of the 48 audited geometries with policy period `1x1`. All 48 negative certificates have passed both their immediate checker and a separate cold reconstruction of every original option and proof branch. No case in this matrix is unknown or unstarted. Earlier 283- and 286-policy scopes remain intact.

This is a finite-library, finite-period result. It does not rule out other safe local target families, undeclared additional capabilities of these strategies, other physical block shapes, or larger policy periods. A negative coverage certificate does not require trusting the safety of a policy: including an unsafe option would only enlarge the finite coverage search space. The listed policies nevertheless retain their previously completed, source-bound independent local-game replay records. This experiment does not replay those large local-game proofs again.

## Frozen scopes and completed matrices

The first 280 policies are exactly those in `certificates/defense-policy-capacity-v1/downloaded/policy-targets.json`, SHA-256 `77ec8deb1bb2712fee6536155ae7ab95494b0002258a0588f82d09df16b852cf`. The physical catalog is `certificates/defense-policy-capacity-v1/capacity-target-universes.json`, SHA-256 `177b0ed98e197d0fdc5352a91465cbeb0ef40f6c3235704d8ccf1da6042c4245`: 212 actual block representatives in 48 geometries.

The appended indices are fixed, zero based:

| Index | Released family | Local release directory under `certificates/` |
| --- | --- | --- |
| 280 | Universe 0, capacity 89 | `defense-local-capacity-v2/releases/universe-000-v1/` |
| 281 | Universe 2, capacity 89 | `defense-local-capacity-v2/releases/universe-002-v1/` |
| 282 | Universe 0, capacity 90 | `defense-local-capacity90-v2/releases/universe-000-capacity90-v1/` |
| 283 | Geometry 0 kind 0, old 58-line weight score 18, raw capacity 33 | `defense-weighted-capacity-v1/releases/kind-000-v1/` |
| 284 | Geometry 0 kind 1, old 58-line weight score 26, raw capacity 57 | `defense-weighted-capacity-v1/releases/kind-001-v1/` |
| 285 | Universe 0, capacity 91 | `defense-local-capacity91-v1/releases/universe-000-capacity91-v1/` |
| 286–287 | Transported universe 0 capacity 89, kind 0 and kind 1 | `defense-label-transport-v1/releases/release-00-u0-89-kind0.json`, then `release-01-u0-89-kind1.json` |
| 288–289 | Transported universe 0 capacity 90, kind 0 and kind 1 | `defense-label-transport-v1/releases/release-02-u0-90-kind0.json`, then `release-03-u0-90-kind1.json` |
| 290–291 | Transported universe 0 capacity 91, kind 0 and kind 1 | `defense-label-transport-v1/releases/release-04-u0-91-kind0.json`, then `release-05-u0-91-kind1.json` |
| 292 | Universe 0, capacity 92 | `defense-local-capacity92-v1/releases/universe-000-capacity92-v1/` |

Every batch contains exact release bytes, complete target lists in this order, source result/replay SHA bindings, the catalog, old target index and implementation sources. The 283-policy scope stops at index 282 and the 286-policy scope at index 285. The proposed 292-entry intermediate batch was not started: the newly released capacity-92 family was included before freezing the 293-entry batch. Entry counts retain original policy identities even when a finite projection later deduplicates identical abilities.

All result directories below are under `certificates/defense-finite-policy-cover-v1/`.

| Frozen batch | Matrix | Negative / unknown / unstarted | Proof nodes | Gzip proof bytes | Search, projection and immediate replay time |
| --- | --- | --- | --- | --- | --- |
| `283-policies-1x1` | All 48 geometries, `1x1` | 48 / 0 / 0 | 5,928 | 681,699 | 13.653 s |
| `283-policies-six-geometries-2x1-1x2` | Geometries 10, 21, 22, 23, 45, 47; both `2x1` and `1x2` | 12 / 0 / 0 | 46,906 | 1,963,196 | 44.725 s |
| `286-policies-1x1` | All 48 geometries, `1x1` | 48 / 0 / 0 | 9,103 | 793,561 | 14.497 s |
| `293-policies-1x1` | All 48 geometries, `1x1` | 48 / 0 / 0 | 51,580 | 1,866,215 | 26.342 s |

Each negative certificate excludes the integer threshold `floor(11*N/12)+1`, where `N=4*physical_period_area`. Thus the upper bounds are 176/192, 352/384 or 704/768 for the corresponding `1x1` geometries, and 1408/1536 for the twelve doubled-period cases. These are upper bounds; the greedy assignment retained with each proof need not attain them. The 283, 286 and 293 `1x1` runs also retain assignments attaining the upper bound in 22, 20 and 16 cases respectively, establishing the exact finite optimum in those cases only. A change in how many greedy assignments attain the upper bound is not a claim that adding policies lowers any optimum.

The six doubled-period geometries were selected because the root agent's separate 283-policy audit had not obtained an arbitrary-period bound for those six. The new policies invalidate using that selection as a current exclusion map. No obsolete 283-policy `2x2` server batch was launched. The root's separate 286-policy HiGHS proposal/exact rational audit subsequently excluded all 48 geometries for arbitrary periods; that result is also limited to its 286-policy scope. Further periods await the current 293-entry library's newly checked arbitrary-period bounds.

## Explicit transport provenance in the 293-entry scope

The six new transported abilities have verification kind `full-source-replay+exact-label-bijection+physical-line-audit-v1`. Their releases explicitly set `ordinary_same_label_checker_format=false`. They are not relabeled ordinary proof DAGs and are never passed to an ordinary same-label checker under their transported target labels.

The shared reader `src/connectplay/declared_policy_release.py` checks the complete release, plus the exact original bytes of three small attachments: `verification.json`, `transport.json`, and `source-release.json`. Each attachment is frozen under `inputs/linked/release-NN/` in the finite batch. Their SHA values, embedded JSON equality, original full-certificate semantic identity, original pool SHA and the fresh replay's input-file bindings all have to agree. The reader recomputes the image of every original target under an exact bijection of all 24 labels and compares it with every declared transported target list. The source proof's replay count must agree with the original released certificate and the fresh transport verification. The finite runner additionally checks the source occurrence's actual labeled coordinates against its frozen physical catalog.

This reuses the six previously completed full source-proof replays, whose counts are 201,308 for each transported 89, 197,788 for each transported 90, and 181,609 for each transported 91. It does not repeat those large games in the finite search. The exact verification implementations named by those reports are retained in `certificates/defense-label-transport-v1/source-tested-v1/`; current formatted working-tree copies are not substituted for those recorded hashes.

All six release bytes and hashes are listed in `certificates/defense-label-transport-v1/releases/manifest-06.json`, SHA-256 `00ba772c5b7db84caddbec9c76cb7970925ba72ea7cb3ddafab3ce7681915967`. The appended ordinary capacity-92 release SHA-256 is `a3f91c55a6156b292f4f2614298dcaa02c2e318262cc287705e72b7b38a05d6a`. Its complete source-game replay remains bound by that release.

Fourteen new provenance controls check all six real transports and reject missing/changed attachments, changing the proof kind to an ordinary format, wrong target images even after recomputing hashes, non-bijections, false replay flags, wrong source certificate/pool identities, wrong replay counts and changed source coordinates. Together with the ten unchanged finite controls, all 24 tests pass; report `certificates/defense-finite-policy-cover-v1/transport-reader-controls-v1.xml`. The finite search and negative DAG mathematics were unchanged.

## What a finite certificate proves

For every actual physical block position in the requested period, every declared policy is projected to an integer bitset of protected seven-line classes. A class consists of its concrete start coordinate modulo that physical period and one of four directions. Different targets protecting the same line, and distinct actual lines that fold to the same finite-period line class, set the same bit once. This is the finite coverage union. It deliberately differs from the arbitrary-period capacity upper bound, which retains multiplicity of distinct physical lines.

The fast construction groups the catalog's full physical intersections and tests `target subset intersection`. An independent construction starts with the policy's actual target coordinates, checks collinearity and possible seven-line start intervals, and then forms a set of projected line classes. The runner compares all original policy bitsets between these two constructions. The periodic representatives must also partition every physical cell residue exactly once.

Within a position, equal coverage bitsets are merged. A bitset may be removed only when a retained option contains it. The problem saves every equal-policy origin and a map from every original policy index to an actual retained superset option. The checker reconstructs and verifies all those witnesses. This pruning applies only to the requested physical position and finite period; it is not used as a general target-family or all-geometry dominance claim.

The exact branch-and-bound state is `(remaining physical positions, already covered classes)`. An upper bound is the smaller of:

1. the union of the current coverage and all options at all remaining positions;
2. current coverage count plus the sum of each remaining position's maximum marginal gain.

If the bound is below the threshold, a numeric leaf closes the state. Otherwise a position is selected and every distinct successor coverage arising from every retained option is included. Equal successor coverage sets share one branch. Memoized states form a DAG; each edge removes exactly that selected position. Every leaf and every complete fanout is replayed independently from the saved problem. No solver verdict or proof hash substitutes for this replay. Time/node budget exhaustion produces `unknown` with no closed root and no exclusion claim.

A feasible output would include a complete original-policy assignment and its explicit union. Before releasing it as a global safe construction, all selected local-game proofs would need a fresh source-bound complete replay. No feasible output above the requested threshold occurred in the completed matrices.

## Independent checks and exact artifacts

`tests/test_finite_policy_cover.py` has ten passing tests, including 160 deterministically generated small Cartesian-product instances compared with exhaustive enumeration. Controls reject a missing branch, a false capacity leaf, altered remaining positions, extra proof nodes, invalid positive assignments and false pruning provenance. Other controls cover budget-zero unknown, proper target-subset direction, finite self-overlap deduplication, period enlargement and distinct directions. The saved test report is `certificates/defense-capacity89-recombine-v1/finite-controls-v1.xml`.

The cold checker reads each saved gzip certificate, verifies all frozen input/source bytes, reconstructs every original physical option by the independent collinearity method, verifies all pruning witnesses and negative DAGs, and checks that summary counts close the declared matrix.

| Batch | Summary SHA-256 | Cold replay report SHA-256 |
| --- | --- | --- |
| 283, all `1x1` | `b95334ae979e74d393e1f01a58df0287640d151f6fbad2db095155c3f6cd4ab8` | `95fe741c24df1576f4419008853a6fad2ba3d46358c70b502868aecf63bf2344` |
| 283, six geometries with both doubled periods | `b7217dc2c5f647f491ce8c99cce0a97350ba40256ab4a479b9f14e5a0d8b789a` | `06ab173c1a39744e93d5b5f7b93eb5772358f17cb8cec23ffc4125dab19245c8` |
| 286, all `1x1` | `08df99b48f2d943b9c746d96f6944f4e9aa68b9f387e975263ca6017ee5520c3` | `73717a71cf9bf85a829ecbb5b5da6bbbb4a045f8973749134cc0861ade08b173` |
| 293, all `1x1` | `be0ceb537133aeb6b1c865a8c7c73b45c17bc3ea3378d6ac4a6dbf5e17a8e6e6` | `1a00c9844b0cc964bd44ed7e41d4394d966728973c3db18db127851ab0cc3720` |

Cold reports are named `<batch>-cold-replay.json` beside the batch directories. Their times were 8.96 s, 26.354 s, 9.550 s and 16.478 s. Exact checker copies are retained beside the 283-first, 286 and 293 cold reports as `*-cold-replay.source.py`. The first checker's subsequent changes before the 286 run were formatting only; the 293 version adds explicit transport-provenance handling.

The 286 input manifest SHA-256 is `22385a6686513866661ae95864ec9901342f9393ad1d04964bd320a2bde2f4e4`; the 293 input SHA-256 is `afbda3c68bd74c5e312dec93f6f4e32538c54aeebf06a9779cef652f32ecf2d3`. Each result's exact gzip hash and bytes are listed in its summary. Source hashes through the 286 scope were:

| Source | SHA-256 |
| --- | --- |
| `src/connectplay/finite_policy_cover.py` | `9d71e12d4dae8a78ef388443b03ac76248eb1d9c5dd90544b796c6a3009fb79f` |
| `tools/run_finite_policy_cover.py` | `a720a661c2575776b4d2883e5c7b7d8cc3b1640233b13721992ed29999f548cd` |
| `tools/verify_finite_policy_cover.py` | `ff5851010f8f51bdd1d0fb88fa0f0555aedecfa555366559b0126753f9e9e500` |
| `tests/test_finite_policy_cover.py` | `676ef7b8c0f5f87ae96b3afc98f843d1cc157711f45cad2e7373f114c0633206` |

The 293 scope retains the unchanged mathematical module and finite tests. Its explicit release reader and updated input/cold-read tools are:

| Source | SHA-256 |
| --- | --- |
| `src/connectplay/declared_policy_release.py` | `54273c8cd4bbf410de84c5a6f8db22e1f641e06b3b85fbee80dd13275e548b24` |
| `tools/run_finite_policy_cover.py` | `55d8ec736bdada5fc7929fcbabf1c5b149c6efcae601b7fe5a5226ad2c4a78c4` |
| `tools/verify_finite_policy_cover.py` | `a6517c5e340b8a7a870e5203a67eb2076630d96e9d134b2300f1a3caf119f6db` |
| `tests/test_declared_policy_release.py` | `55ea7271cab31ff34252f07ad4313d253f345b0cb2970f7bd1741b6407909e95` |

Recheck a saved scope with a new output path:

```sh
nice -n 19 .venv/bin/python -m tools.verify_finite_policy_cover \
  certificates/defense-finite-policy-cover-v1/293-policies-1x1 \
  certificates/defense-finite-policy-cover-v1/293-policies-1x1-another-cold-replay.json
```

These were small bounded local CPU computations. No GPU or remote queue was started for them, and all earlier evidence remains intact.
