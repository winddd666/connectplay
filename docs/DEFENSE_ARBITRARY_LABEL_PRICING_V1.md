# Arbitrary label-bijection pricing

A bounded arbitrary-swap search found a transported 93-source strategy scoring
**98,117** against the frozen g1 kind-1 integer bound **97,613**, whose strict
threshold is 97,614 and weight scale is 5,998. The source's complete safe proof
is unchanged; an explicit old-to-new bijection transports every target and
reply. The resulting local weighted ability is new to the frozen 11,017-column
family. It is not a new global defense construction.

The weighted winner protects **88** distinct real lines. The same short search
also encountered a separate raw-capacity champion protecting **93** lines.
These are different permutations; the weighted winner sacrifices five raw
lines to improve the current weighted objective. No raw-capacity record above
96 was found in these short controls.

## Proposer and independent verification

`tools/price_label_swaps.cpp` scores the union of all actually protected real
lines with exact bounded integer weights. Each real line contributes at most
once, even if several transported targets lie inside it. Distinct real lines
with an equal intersection mask remain separate terms. A 64 MiB direct mask
index accelerates lookup on the 24-label board; four 64-bit words store up to
256 distinct real-line indicators. Inputs reject labels outside the board,
non-bijections, oversized line masks, and unsafe integer weight ranges.

The native search ranks the 1,152 known explanatory permutations, enumerates
all 276 single swaps around visited states, and restarts with one to five random
swaps. A bounded state cache avoids repeating the same local descent. It stops
at the first threshold proposal or its wall/evaluation limit. It also retains
the maximum raw capacity seen at any evaluated permutation, even when that
permutation has a worse weighted score. Search exhaustion is not an exclusion
of other permutations. No GPU or local-game solver is used.

`src/connectplay/swap_transport.py` is a separate Python verifier. It checks:

- Exact release, complete original pool and original full replay report bytes;
  full certificate semantic identity, targets, state count and result linkage.
- The complete physical tiling and label round trip; both point-anchored and
  bounding-box catalog enumeration; exact periodic integer weights.
- Every candidate's complete bijection and its inverse target image, followed
  by independent bbox and collinearity-interval real-line unions and scores.

The verifier does not infer safety from a geometric score and does not claim a
fresh game replay when it only checks the already verified original identity.
All four sources (93, 95, 96, u2-90) are bound to their original full proofs.
The source identity audit supplied by the independent agent is retained in
`prepared-g1-v1/inputs/independent-source-audit.json`.

## Controls and executable identity

The static and UBSan executables each passed four meaningful test groups,
respectively in 11.23 and 15.09 seconds under two total local CPU cores:

- All 2,047 nonempty four-cell target families with targets of size at least
  two, each through all 24 label bijections: 49,128 score comparisons.
- 48 random six-, eight- and 24-cell instances, each with 32 permutations or
  single swaps, including the highest 24-bit label.
- A positive single-swap threshold control and an unattained finite budget
  control that remains unknown.
- Real complete-source identity and bbox checks, plus corrupt pool/report
  bytes, wrong source targets, repeated labels, wrong scores and thresholds.

An additional control keeps a raw-3/weight-0 candidate although the weighted
winner has raw 1 and weight 100. Its complete native output is retained.

The exercised source and acceptance records are frozen under
`certificates/defense-arbitrary-label-v1/control-v2/`:

- Static ELF SHA256 `bc3032e5de5361dccb5f4d13333e49d06ad7b95cd7c06ecf1e7dc79a511b9ef4`.
- Native source SHA256 `d09aa645031a5214911d0c4314a65f912bbc66035aee83783673bee2219ef691`.
- Acceptance SHA256 `8b6d76f57b08901892c42e7a1eb75229e64211dc930e75a5490102a25194f03f`.

## Short real results and ordinary component proof

The original 93-source g1 kind-0 control scored 97,811 after 1,000,000 evaluations
in 0.431 seconds, equal to the old local bound. This finite unsuccessful search
is not a proof about all label bijections.

The kind-1 control found the weighted 98,117 candidate after 259,744 evaluations
in 0.129 seconds. All emitted proposals, including the separate raw champion,
were independently checked. Exact permutations, transformed targets, source
identities and complete real-line sets are under `short-real-v1/`.

The useful winner was then exported through the existing component certificate
format: one component contains all 24 cells in the explicit permutation order,
and its child contains the unchanged original `targets/defense/checked_states`.
No checker was changed. A fresh process called the existing `verify_defense`:
**123,630 states in 11.68 seconds**, with cache statistics changing from empty to
one miss and zero hits. This is a full proof replay, not a new game solve.

`first-component-release-v1/policy.json.gz` has SHA256
`b729f5b7d2041efb7153f6034cc239427a80c64db789969d02ebd229b457008d`;
its complete verification record has SHA256
`396e16ae72eb81828842c01924b57026b40c368465b39b0cfa34c68dc4164eb5`.
The pool can be read by the ordinary existing `verify_defense` interface.

## Prepared finite server batch and change of direction

An eight-case, four-worker batch was fully frozen with 120 seconds and
100,000,000 evaluations per case; the common guardian configuration permits at
most 600 seconds, 16 GiB per process and idle CPUs from 32–39. Its source archive
is 8,699,851 bytes, SHA256
`bd8050bbf35d4d056c766130cdab3cd21252eb540849313170c500cc4c2b40b0`.

**That batch was prepared but never launched.** The first cheap successful
transport makes the fixed old weight objective outdated. The root instead
uses the accepted native executable in a bounded alternating LP and short
label-pricing loop. The prepared archive and configuration remain unchanged
under `deployment-v1/`, with an explicit not-launched status record. This agent
has no active remote process from this line.

## Independent loop audit and locked 11,020-column round

The separate short column loop added two transported families, reaching 11,019
columns. Its third LP had numerical objective 176, but exact rational recovery
only certified approximately `176.00000000017127`. Its mixed weight denominators
then exceeded the native parser's integer range: all eight pricing attempts
failed with `stoull`. They are recorded as failed attempts and establish no
absence of a better permutation. The independent source, inverse-bijection,
actual-line and cumulative-family audit is
`defense-arbitrary-label-loop-independent-v1/completed-v1/audit.json`, SHA256
`6a18c1885956e1b91344a2a69eed079410e132761908ad3ae71c907c0f76b5af`.
The three rounds had 8, 8 and 0 successful native cases respectively.

Minimizing `sum(q)` on the proposed `U <= 176` face recovered an exact 176
certificate with weight denominator 270. A short probe found a third new
family at `4357/270 > 242/15`, with raw capacity 68. Both geometries then received
the same three additional families, and another bounded secondary LP produced:

| Locked geometry | Exact bound | q denominator | Two strict thresholds |
| --- | --- | ---: | --- |
| g0 | 176 / 192 = 11/12 | 180 | 2905, 2905 |
| g1 | 176 / 192 = 11/12 | 270 | 4357, 4357 |

For all four kind/geometry combinations, the finite declared maximum and the
within-block static matching relaxation bound equal `242/15`. The immutable
wrappers are under `final11020-v1/geometry-{000,001}/periodic-bound.json`, with
SHA256 `5f297b441bc57a16a5b2adb54f3cf176786a5624fd69098e976f5d68e0381e45`
and `ef5f6261ffece5b7dd32be75828bf2c7393095b0f0d666916957da4382718bbd`.
These are finite capability bounds, not bounds on all 24-label permutations.

All three new families have portable ordinary component pools under
`component-releases-v1/column-{11017,11018,11019}/`. The first pool and its full
replay record are exact copies of the earlier accepted release; this copy did
not replay it again. The other two each passed a fresh complete 123,630-state
replay in 11.80 and 11.79 seconds, with zero cache hits. A separate cold reader
rechecked both complete 11,020-family bbox projections, source and component
identities, all Fraction inequalities and wrapper bindings. Its report is
`terminal-cold-v1/audit.json`, SHA256
`367cd125e483648cda2f1fcebe472bd7db17ff6028d6611ddefd0bd9f2efe9aa`.

## Final fixed-weight probes and complete actual-intersection positives

One final bounded probe ran 16 cases on at most two local CPUs in 3.47 seconds.
All native calls completed and every emitted proposal was independently checked.
Two new transported source-93 families exceeded the locked weights:

| Candidate | g0 kind 0 / 1, scale 180 | g1 kind 0 / 1, scale 270 |
| --- | --- | --- |
| A | **2913** / 2172 | 4309 / 3297 |
| B | 2206 / 2899 | 3229 / **4377** |

Thus A proves the g0 kind-0 pricing question has a safe answer; B proves the
g1 kind-1 question has a safe answer. Each winning embedding protects 75 real
lines. The other two questions remain unanswered by these short probes, and
the highest raw capacity observed across this batch is still 96.
The complete cross-pricing report is
`new-positive-releases-v1/cross-pricing.json`, SHA256
`cc3909539144201a58aebf99ef1548e088103544d74177bad0760a4e2787f2ca`.
Neither family is included in the locked 11,020 columns, and those inputs were
not modified. No further label-pricing or LP loop ran on those old weights.

Both new literal transport pools passed separate full 123,630-state ordinary
component replays. Their winning physical embeddings were also projected onto
the complete block intersections of every protected actual seven-line. Each
projection has 30 distinct actual intersection masks, with 17 inclusion-minimal
masks, and preserves the exact 75-line union and weighted score. Every requested
top target contains an explicitly recorded transported child target; the
unchanged complete original child proof therefore supplies its defense. Both
projected pools passed a further fresh 123,630-state replay in about 11.8 seconds.
These `actual-a/` and `actual-b/` pools give positive witnesses inside the
rational oracle's actual-intersection candidate domain; they are not counted
as additional literal families beyond A and B in subsequent library expansion.

The first `final-probe-v1` launcher stopped before starting any native process
because it attempted to encode an already-byte input. Its original source,
prepared questions and explicit failure record were retained. The corrected
`final-probe-v2` is the completed 16-case run described above.

The stable pre-existing `.venv/bin/python` and read-only cached SciPy/NumPy
site-packages were used for all these later LP calls. An earlier `uv run`
internally cleaned its temporary execution environment; this actual deviation
from the user's no-cleanup constraint is recorded in
`defense-static-pairing-lp-v1/uv-runtime-cleanup-deviation.json`. No research
proof or frozen result loss was observed. Further `uv run` use was stopped.

## Six proved additions and the 11,026-column check

The four independently completed native rational-oracle results were admitted
alongside A and B in the fixed order `[A, B, g0k0, g0k1, g1k0, g1k1]`. The
native sources have 10,565, 142,279, 120,508 and 13,475 defense proof states
respectively. Their complete original pools, certificate semantic identities,
target lists, state counts, result hashes and the actual bytes of the prior
full replay reports were checked. These games were not replayed a second time
by the capability-manifest writer.

The shared manifest is `round11026-v2/extra6.json.gz`, SHA256
`5a0d23e04cb394f411ed10c058ff982fe0825d5e478106dd46c5f432d72ebea9`.
It is the same ordered input supplied to the root's finite global screen, the
independent 212-block capacity audit, and both extended LPs. A preliminary
manifest writer used an incorrect native-release field name and stopped
before emitting a manifest or starting an LP; its failure note is retained
in `round11026-v1/`.

Both larger extended LPs again certify exactly 176, so these six new local
strategies do not yet establish an improved global construction in either
examined geometry. Bounded secondary proposals took 14.13 and 13.28 seconds;
separate cold processes verified all actual geometry and Fraction constraints
in 0.67 and 0.69 seconds. Each geometry contains the full 11,026-family list,
2,738 distinct physical footprints per kind, 198 actual lines per kind, all
276 pair inequalities and all 24 cell variables. The finite local maximum and
the within-block all-static bound remain `242/15` in every case.

| Geometry | Exact U | q denominator | Strict thresholds | Wrapper SHA256 |
| --- | --- | ---: | --- | --- |
| g0 | 176 | 135 | 2179, 2179 | `62c7193f38372d3f2a1d2fffdb6da0f2ffe0fc980baa389b01ff48dec61938b0` |
| g1 | 176 | 90 | 1453, 1453 | `feab03563e8e90598505d5a08cfc015fe6b94404d82c7f6f51713871dd307c38` |

Wrappers and separate cold reports are in `round11026-v2/geometry-{000,001}/`.
The source-manifest SHA256 for each is
`d0e6913127f571af4af04edda6cd1bbe9932a0ae42451ac5d1624bcb6cfe41d3`.
This remains a statement about the supplied capability universe and all static
pairings contained in each actual block; it does not exclude other adaptive
strategies, other label permutations, or pairings crossing blocks.

## The next four independently completed oracle columns

The following native round produced four more complete safe proofs against
the 11,026-column weights. Their ordinary proof files and original full replay
bytes are bound by
`defense-rational-weighted-pricing-v6-release-index.json`, SHA256
`93dfb0d4845ef929d76af39f9883e8a1f688f7e987e4ddebbebdc229291571d3`.
The ordered extra input is `round11030-v1/extra4.json.gz`, SHA256
`cf48804766bcfb1bc2f4017cf32e3a6960c33df7a9763ce5d94d765ba907eaeb`,
in the order g0k0, g0k1, g1k0, g1k1. Admission checks the original complete
proof semantic identities, targets, state counts, actual replay bytes and
source result bindings; no incumbent was treated as proved before that release.

Both enlarged 11,030-family extended LPs again recover an exact upper bound
176. Separate cold processes independently verify 22,060 actual family sets
per geometry and all exact dual constraints in about 0.67 seconds each. Every
kind has 2,742 distinct actual footprints. The local finite maximum and the
within-block static matching bound still equal `242/15`.

| Geometry | q denominator | Strict thresholds | Wrapper SHA256 |
| --- | ---: | --- | --- |
| g0 | 45 | 727, 727 | `2e7d576e6959b204e1d2dff65f3c78e1ce6606bb5864ead5dc8fe894b6065248` |
| g1 | 180 | 2905, 2905 | `9d83fa543296c074cdb4759ab594c921f944aa5ecfc4ceed2d1f0e77e521a826` |

The source snapshots and exact/cold reports are in
`round11030-v1/geometry-{000,001}/`. No broader dynamic or geometric exclusion
is inferred. A separate useful result is the large reduction in proof size
after independently re-solving small even components; see
`DEFENSE_PRICING_COMPONENTS_V1.md` for the 12/14-cell cores and the common
652-state, 48-line core appearing twice in source 96.
