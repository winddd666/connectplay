# Paired 9/10-target follow-up: independent cold audit and refinement

Snapshot time: 2026-09-06 16:23 UTC. This is partial research, not a G7 solution.

Later full-library update: the corrected 13-model frontier has now been refined
using cold-replayed exact 24-cell raw attacks. Eight directly hitting cores
reduced it to ten cases; all 739 raw incidence classes in a complete 1410-type
union then reduced it to nine. Both batches passed independent cold replay.
At this intermediate stage the 61-case frontier was 9 structural SAT / 52
structural UNSAT, with 32 completed old267 exclusions and 20 new404-dependent
exclusions. The later full404 audit and independent final acceptance passed, so
those 20 are now accepted structural UNSAT; subsequent exact24 feedback closed
the remaining survivors at 0 structural SAT / 61 structural UNSAT, split into
33 cores without new404 and 28 with it.
The new raw types are legitimate paired 24-cell clauses before minimization;
36/48-cell transport and bounded minimality remain separate stronger contracts.
See [the full raw-library report](DEFENSE_PAIRED_FULL_RAW_LIBRARY_V1.md).

## Frozen input and scope

The active miner has 750 raw retry cores (338 with 9 targets, 412 with 10),
forming 739 exact uncolored incidence classes. The 16 survivor models come from
the independently checked fresh old-267/new-404 frontier. The source mining run
is `large-type-followup-v1/cold-snapshot-r1/run.json`, SHA
`71c6692d98e7db99f3673b7a967600178d15da5989dd662f69692938ad3ab616`.
The full 750-screen snapshot and currently completed minimizations were copied
read-only from amax77 run-r3; no remote miner was interrupted or modified.

Equal canonical incidence keys imply identical survivor hit sets: the key gives
an isomorphism of the full hypergraph, and composing an embedding with that
isomorphism preserves membership in each survivor's target pool. Independent
recomputation of all 750 canonical keys and all 16-model hit sets passed. There
are 10 repeated classes, no discrepancies. Six raw hit observations collapse to
five direct-hit classes, indices 0 through 4. The screen audit is
`certificates/defense-paired-safe-transport-v1/large-type-followup-v1/independent-cold-r1/screen-audit.json`,
SHA `b2a67ecf6ed213c489c0f5821207bd4ce9ccf5e0527efc1fe2cad358a28d7d03`.

## Independent replay contract

`tools/audit_paired_large_forcing_checkpointed.py` does not import the miner.
It binds the retry manifest, compressed catalog digest, source audit, each source
result, raw attack digest, survivor export, survivor proof and survivor audit.
It independently computes the canonical keys and exact higher-order incidence
embeddings. Source attack replay, initial bounded-game result, each ordered
single-target greedy deletion decision, terminal first forcing depth, every
terminal single-target deletion, three board-size tree checks (24/36/48), and
16-model hits are individually checkpointed. Resume requires matching source,
audit-tool, cold-game and cold-tree hashes. Completed items are individually
published, so one interrupted difficult item does not erase prior decisions.

The miner only stores a deletion count, not the chain. The cold audit reconstructs
the exact chain from the hash-bound source target order and independently
solves each bounded game. This both establishes the endpoint and reconstructs
the missing intermediate decisions without trusting the miner's search.

The independent canonical implementation originally used expanded neighbor lists;
that gave a different deterministic color ordering from the frozen miner's
histogram ordering. The initial screen-only attempt failed before writing any
audit. The implementation was corrected to compare the same mathematical
histograms. The full screen replay and two targeted tests passed afterwards.
Tests include target/cell relabelling and the triangle-versus-star case where
pairwise intersections agree but higher-order incidence differs.

## First certified type and first refinement result

Raw class index 1 cold-audited successfully: 9 targets, 14 union cells, 6 Maker
moves, 25,458 tree nodes on each checked board size, no greedy deletions, all nine
single-target deletions lose the bounded eight-move forcing property. It hits
only survivor 11 (original model 25, shape 1648, HNF (2,1,6), axis 0).
Item audit SHA:
`32015ff4f3ac03f709376870bb0f5f3fc763152d207ea7e3180b6bb0ff0394d0`.

`tools/prepare_paired_large_refinement.py` accepts only completed cold-audited
items, deduplicates against the old libraries, and creates a job that reconstructs
the original geometry for all 16 surviving cases. It reuses the existing paired
solver with old267 baseline clauses and the combined 404+large library.
The first job has one new large type, SHA
`3dddd0059ffda99a0aa58f1d12dc335ff9df8d01dc875465b37fb46ef07a3f37`.

Survivor 11 was run first and remains SAT after 15 separation rounds and 14
clauses: 13 from the 404 library and one from the new 9-target type. Thus the new
type rejects the old witness but a replacement witness exists. It does not
exclude the whole case. Fresh proof SHA
`75c4fe9cb0a2cd665475898dc2c4be1b3d38532ec65ee72e01066c1a93838622`;
independent fresh geometry/clause/model audit SHA
`5c5bb8caa5ce85442ff4cec644e14ed40acf0c954c24428c9214264fa9e772f3`.
The fresh auditor uses exact cold embedding checks rather than materializing
9! or 10! incidence orbits.

Raw class index 2 has 10 targets, 16 union cells, 7 moves and 826,428 tree nodes.
Its cold audit was started in an independent local session with one-hour timeout,
CPU 7, nice 19 and 8 GiB address-space limit. At this snapshot it had passed
source, all greedy decisions, tree/hits, final depth, and 9 of 10 final deletion
checks. Its final item file must be checked before calling it fully audited.
Deployment SHA `7100b92b52f332533f59c847bd79630c8818f3e3078c2cea923be63c08209581`;
acceptance SHA `a1a558ecff69072e863a6fd55404438f9b0deb08f4725a745626ba71dda810dd`.
These are under `large-type-followup-v1/autonomous-local-r1/`. Local workers are
adopted by subreaper PID 642, with separate SID; they do not depend on a tool
session. The refinement worker had already finished when acceptance was saved.

## Mathematical limitations

The greedy procedure follows one deterministic deletion order for each raw
isomorphism class. It finds one inclusion-minimal family for the property
"Maker forces a target within at most eight Maker moves." By monotonicity,
failure of every one-target deletion rules out every proper subfamily for that
bounded property. It does not claim minimality for unrestricted game duration,
or enumerate all incomparable minimal subfamilies of the source family.
An isomorphic raw family with a different label order may lead to a different
minimal endpoint. All 739 classes must therefore be minimized, including classes
with no raw-model hit, because deleting targets can create a hit.

Incidence types discard explicit block colors; applicability is limited to the
already established uncolored target-family transport contract. A complete
forcing-tree audit proves the forbidden local structure, not that a surviving
SAT template is safe. A fresh SAT model is still only a search candidate.
The old404 full catalog cold audit remains a separate dependency.

## Safe horizontal shards

`tools/mine_paired_large_forcing_shard.py` is ready for separate deployment. It
reads the frozen 750 screens without modifying them, checks equal-key hit-set
agreement, reconstructs the exact 739-task order and representative choice, and
processes `[--start, --stop)` into a fresh shard output. It binds the base miner
SHA, source run SHA, ordered screen hashes, all tasks, and interval. Only a
partial interval summary is emitted. Resume checks the same identities.

Verified shard tool SHA:
`41291cfba864d780d62fba7ca46b53266fa81a7bbc2730e784f1c39743c19d6b`.
Verified full task-vector SHA:
`f2246d053c3ef8206fa1ff34bc76a6c2c14b189a7cb658c21d027eb2872a736f`.
Ordered 750 screen-hash-list SHA:
`acbd7939c7dd188a62701d0bc893c33ac4183edcc8dfa0e3e004c5272ad69650`.
A local `[6,100)` plan-only run passed, run SHA
`8feb0ad7e1d515b349a172fad2e048973493e90713cebecc068e43ebcaaf73f2`.
No remote shard was launched by this audit agent. Deployment still requires an
independent resource/cutoff controller, fresh remote paths, idle physical cores,
nice19, memory >=128 GiB and free disk >=100 GiB. The original run-r3 keeps its
own output; redundant index overlap with that original run is safe but must be
explicitly deduplicated when assembling the catalog. A merged catalog must bind
each selected index, candidate SHA and raw-key SHA and enforce complete coverage
before reusing the original final catalog logic.

## Scope correction discovered at 16:25 UTC

The old combined refinement only re-separated the 404 new types in each fresh
model. The 267 prior types contributed previously learned clauses, but were not
re-separated after the new model changed. This is weaker than complete closure
under the union of the two libraries. The same inherited issue affected the
initial large follow-up jobs r1 and r2.

A separate exact embedding recheck found old267 structures in five original
survivor witnesses: indices 1, 3, 5, 6 and 10. The old survivor11 and its first
large-refined replacement have no old267 hit. The check record SHA is
`139d51d64b890e7de9ee10ca98b50ea4d3d62e9c6f37b945d11a525270ca20ef`.
The earlier SAT records establish satisfaction of the finite recorded clauses
and avoidance of the new library. They do not establish complete combined
library avoidance. Previous UNSAT results remain UNSAT under adding omitted
valid constraints; the separate full forcing-library audit dependency remains.

The generator and fresh auditor now require all 267+404+large types at every
fresh separation and final model check. The first corrected 16-case job contains
673 types, SHA
`7e9106c282fbd1b1561dd33532bca6175af0fcaee7cf2290827d0e0a6f044002`.
Its autonomous batch starts with survivor11 and persists each case proof and
independent final clause/model audit before proceeding. Deployment directory:
`large-type-followup-v1/autonomous-local-r3-all-libraries`; independent timeout
SID 1036872, CPU5, nice19, 8GiB AS, one hour. Deployment SHA
`046fec71b3a598457c8038a7be0f5c5fa20421fa768952df6856e4032a100efa`.
All r1/r2 records remain preserved; the original r1 fresh auditor source was
frozen alongside its output and still matches its original SHA.

Index2 full cold audit finished successfully, SHA
`fd09c7a96d72c61af7abc767001c27d142657a65e0964684e22fef937405ff0a`.
Both large types are therefore eligible for the corrected union-library run.

At 16:30 UTC the corrected batch had completed cases 11, 0 and 1 with independent
fresh audits. Cases 11 and 0 remain SAT. Case 1, shape175 / HNF(2,0,6) / axis0,
is now UNSAT after 10 separation rounds. Its ten clauses comprise five old267
and five new404 clauses; no new large-type clause was needed. Thus this exclusion
comes from repairing complete old267+404 closure, not from the two large types.
Proof SHA `232d7aeeef5bb38cb90a52d77fbfded8ecf7f45026b3e63d9ef926bfad176525`;
audit SHA `8a00ddf7cee1efe417f11a7b9fb9e053047f992bd8d2063aec6427db15fb9dd2`.
The later full404 source/tree cold audit and independent final acceptance passed,
so this new404-dependent structural exclusion is now accepted. The autonomous batch
continued through the remaining cases, with acceptance SHA
`a7472ae719f0c431c16686ee33d99cfa44b6cfa2a755ac06bf7b13704987a528`.
