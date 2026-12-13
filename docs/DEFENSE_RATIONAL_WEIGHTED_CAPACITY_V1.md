# Exact rational-weight pricing

`src/connectplay/rational_weighted_capacity.py` adds a separate schema and API for pricing a local safe target family against rational periodic line weights. The original binary `weighted_capacity.py` and `local_capacity.py` are unchanged. The search and attack-only proof solver derive from the previously checked binary engine; the new problem construction and checker preserve exact integer units and the original rational source.

Fifteen controls pass, including a complete independent enumeration of all 64 target families on the four-cell `2x2`, `k=3` board; actual nonbinary positive and negative searches; unresolved/resume behavior; and rejection of changed scales, thresholds, source weights, source kinds and missing real lines. Seven real duals with scales 2, 3, 4, 6, 8, 11 and 24 also passed source and geometry checks on 40 physical blocks, with 600 independently calculated policy scores. No large local-game search or remote queue was started by this implementation task.

## Integer units and the strict pricing threshold

For every base-period line class, the source stores a reduced rational weight `w_l` in `[0,1]`. Define

```
L = lcm(denominator(w_l) for every base-period line class l)
integer_weight_l = L * w_l
old_integer_maximum_k = L * old_kind_maximum_k
threshold_k = old_integer_maximum_k + 1
```

`L` is the least common multiple of the weight denominators only. The checker rejects a source maximum that remains nonintegral under that `L`; it does not enlarge `L` to absorb a contradictory maximum or round the maximum. Reduced pairs are required, and floating-point input weights are rejected.

For any target family, its score is the sum over **distinct actual physical lines** protected by that family. Every actual line contributes its full integer weight once. Different actual lines may fold to the same periodic class and remain separate contributions. Multiple targets protecting the same actual line contribute only once. Therefore every scaled family score is an integer, and `integer_score >= L*old_maximum+1` is exactly equivalent to a rational score strictly greater than the source maximum.

There is no minimum raw coverage condition. A new target family may exchange unweighted coverage for a greater score under the selected weights. A local positive result does not itself establish an improved global defense.

## API and schemas

The model exports:

```python
make_rational_weighted_problem(
    cells, k, periodic_bound_bytes, kind_index,
    *, source=None, expected_bound_sha256=None,
)
verify_rational_weighted_problem(problem, *, expected_bound_sha256=None)
rational_weighted_report(problem, targets)
rational_weighted_model(problem)
search_rational_weighted_capacity(problem, **existing_binary_search_options)
verify_rational_weighted_result(result, *, max_solver_seconds=10)
```

The new problem schema is `connectplay-physical-rational-weighted-capacity-problem-v1`, and the result schema is `connectplay-local-rational-weighted-capacity-search-v1`. The binary factory still rejects weights outside `{0,1}`.

`periodic_bound_bytes` contains the original exact UTF-8 JSON bytes. Preparation should pass the externally frozen SHA as `expected_bound_sha256`. `weight_source.source_record_json` preserves those exact bytes as text; its byte SHA and canonical parsed-record SHA are both checked. The problem binds the selected kind, exact scale, original rational kind maximum, integer kind maximum and literal threshold rule. It stores the complete periodic rational and integer weight vectors, every actual physical line, its folded index, and its integer line weight.

The checker reconstructs the complete actual line/intersection list using the independent coordinate-box checker in `local_capacity.py`. It recomputes each periodic index from the concrete start and direction and compares every weight. For actual blocks of 24 or more cells, the original source must include an explicit tiling. The source tiling, geometry index, kind, tile, period, block size and seven-line convention are checked together. The small generic controls below explicitly lack a tiling and are not offered as global geometric bounds.

The supplied source may be an exact bound above the desired global threshold: that is still a well-defined rational pricing question. The maker of a real pricing matrix separately chooses a useful bound. The problem checker verifies the bound's exact rational arithmetic and byte identity, and relies on the separately completed source-bound audit for the original library's full policy-count maxima. It does not rerun that original library audit or assert the old bound for newly synthesized policies.

`weighted_total`, `weighted_by_direction`, `threshold` and `weighted_capacity_upper_bound` use scaled integer units. Capacity reports also contain `weight_scale`, `rational_weighted_total` and `rational_weighted_by_direction`, as reduced numerator/denominator pairs. Results bind the scale, source file SHA and priced kind and include `rational_weighted_capacity_upper_bound`. The independent result checker requires those values to agree exactly. It rejects an unweighted `capacity_upper_bound` claim.

The search options, statistics and callbacks follow the old engine. Candidate normalization and minimization use the scaled score. Only attacks with fully replayed witnesses enter the proof solver. Unresolved local searches may be skipped by the exploration solver if requested, but do not enter that proof solver; exhausting those heuristic choices cannot establish `threshold_infeasible`. A negative result requires fresh replay of every attack and independent UNSAT of the complete scaled threshold model. A safe result requires complete defense replay and a recomputed threshold-reaching score.

The anchored-coverage agent owns the separate thin CLIs `tools/search_rational_weighted_capacity.py` and `tools/verify_rational_weighted_capacity.py` and subsequent preparation/runner integration. Their deployment and native controls are recorded separately by that agent.

## Saved controls

The passing test report is `certificates/defense-rational-weighted-capacity-v1/controls-v2.xml` (15 passed). The initial constructor mistakenly included the old base problem's hash inside the new identity hash; the first control suite rejected all generated problems before search. That development failure and its exact model/test copies remain preserved. The constructor now excludes `problem_sha256`, matching the verifier. No mathematical conclusion came from that failed run.

`certificates/defense-rational-weighted-capacity-v1/small-controls-v1/` contains four complete gzip result files and their independent replay report, SHA-256 `5353f9141f650d761dd481b3e641e3333ca22c0c47da97e1a52495ace0d05678`.

| Control | Scale / integer threshold | Outcome | Independent replay |
| --- | --- | --- | --- |
| Nonbinary positive | 2 / 2 | Safe, scaled score 2 = rational score 1 | 5 defense states |
| Nonbinary negative | 2 / 3 | All safe target families have scaled score at most 2 = rational score at most 1 | 4 attack states and 9 initial-defense states |
| Forced local limits with heuristic skips | 2 / 3 | `exploration_exhausted`, no upper bound and no attacks admitted | 9 initial-defense states |
| Resume the unresolved question with a real solver | 2 / 3 | `threshold_infeasible`, scaled upper bound 2 | 4 attack states and 9 initial-defense states |

The controls use a nonbinary source vector with nonzero weights `1/2` and `1`; its integer vector has `1` and `2`. Independent enumeration of all 64 physical target families finds a maximum safe integer score of 2. The initial safe family has raw coverage 4 and weighted score 0; the positive search may reduce raw coverage. The unresolved result has no invented unsafe evidence.

The real-input audit is `certificates/defense-rational-weighted-capacity-v1/real-inputs-v1/audit.json`, SHA-256 `f071121d371770d80f8ffe30b4f65fb8ac0da318e4afbd31f70e19c323bada40`. It retains 40 complete problem files, every original bound path/SHA, and all 600 comparisons. The independent score calculation uses target collinearity/start intervals to enumerate the true physical lines and then sums original `Fraction` weights, without using the scaled problem's line weights. All original source games are reused only as fixed target lists in this geometric check; no new safety claim is made by the audit. The exact audit script is retained beside its output.

The model's reviewed SHA-256 is `354d8a5efe93eaf8dee3d203399e0b1f2464312a6ad6480201a3ac2ff50beae5`. The unchanged binary engine is `0b879be468a15e865a0c9125b9c53b4ec4cecf2af737754ee5a1103755a5bbc5`. The new production module and tests pass Ruff.
