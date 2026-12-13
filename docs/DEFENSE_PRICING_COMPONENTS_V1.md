# Small reusable defenses extracted from proved pricing strategies

Four original 24-cell defenses were independently re-solved as smaller even
components. Every original target is reproduced exactly in the original label
space, and the components partition all 24 labels. The original complete pools
and release identities remain unchanged; the new component pools are separate
proofs of the same target families.

| Source | Even component sizes | Original proof states | New proof states | Separate cold replay | New gzip pool |
| --- | --- | ---: | ---: | ---: | ---: |
| v5 g0 kind 0 | 12 + six 2-cell components | 10,565 | 388 | 0.022 s | 2,851 B |
| v5 g1 kind 1 | 14 + five 2-cell components | 13,475 | 465 | 0.027 s | 3,506 B |
| source 93 | 12 + 12 | 123,630 | 1,110 | 0.057 s | 7,100 B |
| source 96 | 12 + 12 | 187,272 | 1,304 | 0.037 s | 8,183 B |

All four extraction processes used one local CPU each, at most two concurrent
processes, and a 60-second external limit. Actual total extraction times were
0.10, 0.12, 0.49 and 0.65 seconds. The old native residual solver produced each
small certificate; the set-based residual checker independently replayed it.
The unchanged ordinary component checker then verified the complete 24-cell
proof. A separate fresh process replayed each final pool and all stored fixed
matching obstruction DAGs and target-deletion witnesses.

The original g0 kind-0 family has a 12-label connected support, five independent
pair targets and two genuinely unused labels. The unused labels form a separate
even two-cell component with no targets. The g1 kind-1 family has a 13-label
connected support and five pair components. Its real unused label 12 is
allocated to the large component as its fourteenth cell. No fictitious board
cells are introduced, and the extra neutral cell has no target incidence.

The artifact root is `certificates/defense-pricing-components-v1/`. Each case
directory contains `policy.json.gz`, `verification.json`, a separate cold
verification report, and per-component native inputs, outputs and certificates.
The four new pool SHA256 values are:

- g0k0: `6b4b60ea24deeb07fb43e039b24855092aa613ca943b989685d9d0e3bc3367a0`.
- g1k1: `0e919fd3ad5eb889442d31fe3290e30093ae7b56d24d50f174ac0e4ed49b4b44`.
- source-93: `279d12a60bba488f9724b85f770b14b6b5a0c992c442bc6e5d5639663ecf3933`.
- source-96: `17df9b88af8f7bc365e39771d1ddfa07cf2055cb3abb44b3f5dcda2718402b17`.

## What rules out a single fixed matching

These are obstructions only to one disjoint matching covering every declared
target. They do not claim that Maker wins the adaptive game. In fact the small
full game proofs establish Breaker defenses for these same cores.

In the g0 12-cell core, use dense local labels 0 through 11 in the component's
saved `cells` order. Five targets suffice:

```
{0,2}, {1,5}, {1,3,7}, {2,4,8}, {3,4,5,6}
```

The two pair targets force 0–2 and 1–5. The first triple must therefore use
3–7, and the second must use 4–8. In the final target, labels 3, 4 and 5 already
have mates outside that target; only label 6 remains. No internal pair exists.
Each one-target deletion has an explicit valid matching, so this five-target
obstruction is inclusion minimal. It is not claimed to have minimum cardinality
among all possible related target universes.

In the g1 14-cell core, dense label 13 is the allocated neutral cell. Its seven
targets are:

```
{2,5}, {3,6}, {4,7}, {9,10}, {0,10,11}, {1,4,12}, {0,1,2,3,8,9}
```

The first four targets force their pairs. The next two force 0–11 and 1–12.
Only label 8 in the last target lacks an already external mate, giving the same
contradiction. Every one-target deletion again has a saved matching witness.
The neutral label does not occur in these targets and cannot supply an internal
covering pair.

`fixed_matching_obstruction.py` stores a complete finite branching DAG: choose
an uncovered target and branch over every still-available pair inside it. The
independent checker uses sets, verifies the entire branch set, requires a strict
decrease in uncovered targets, and rejects inconsistent or unreachable nodes.
Small controls compare all 32,768 four-cell target families against separately
enumerated perfect matchings, plus 64 random six/eight-cell families, malformed
proofs, missing branches and component tampering. All five test groups passed
in 2.06 seconds. The initial hand-written negative fixture accidentally used
the four three-element subsets of a four-cell board, which are matchable;
the exhaustive control correctly classified them. The fixture was corrected,
and the initial failed XML remains alongside the successful `control-v2.xml`.

An additional bounded exact check looked for the narrower response form
“choose the first reply, then commit to one fixed matching.” It did not supply
that form for any of the large cores. The complete adaptive defense proofs
remain authoritative; failure of this sufficient form is not an attack.

## The common 12-cell core of source 96

Both halves of source 96 have exactly the same ten targets and the same
652-state certificate. Source 93 uses that same first half, followed by a
different 458-state second half. The common target masks are:

```
320, 273, 292, 546, 584, 1092, 2184, 15, 240, 3840
```

On the physical cells

```
(0,0) (1,0) (2,0) (3,0)
      (1,1) (2,1) (3,1) (4,1)
            (2,2) (3,2) (4,2) (5,2)
```

this core protects exactly 48 actual seven-lines, with direction counts
`[12,10,20,6]`. Collinearity intervals and a separate complete bbox enumeration
agree on the entire 48-line set. The second half is a translation by (4,0).
The pure child certificate is
`source-96/component-00/certificate.json.gz`, SHA256
`e23d60d814a521e5d5e63dfd5f1eae74fd2794c8121f2bbc185ca0ae7eb9ce37`;
its semantic SHA256 is
`afa461c8cbf4220ebc1e051b9ce8a2029993df3d1c58e814ec7b3f4dcd4b4274`.

Later label transport can map each existing component's cell list through the
24-label permutation while leaving its small child unchanged. This produces
an ordinary flat component certificate; it avoids incorrectly nesting an
already compositional 24-cell proof as a child lacking a `defense` field.

The quick support check found source 95 and u2-90 each connected on all 24
labels. This only means the present connected-component construction did not
split them; it is not a theorem that their strategies are indecomposable.
