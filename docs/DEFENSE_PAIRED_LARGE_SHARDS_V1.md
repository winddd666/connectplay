# Paired large forcing additive shards — prepared, not launched

At 2026-09-06 16:43 UTC, external MaskDLLM training occupied most spare
physical cores. The parent agent therefore suspended shard deployment and
worker starts. This document records a ready local package, not a running job.

The existing `connectplay-paired-large-forcing-survivors-v1-20260906-run-r3`
remains read only to this work. Its processes were neither signalled nor modified.

## Frozen input and scope

`tools/mine_paired_large_forcing_shard.py` has SHA256
`41291cfba864d780d62fba7ca46b53266fa81a7bbc2730e784f1c39743c19d6b`.
Independent reconstruction of all 750 frozen screen records reproduced:

- 739 canonical tasks: `f2246d053c3ef8206fa1ff34bc76a6c2c14b189a7cb658c21d027eb2872a736f`.
- Screen hash list: `acbd7939c7dd188a62701d0bc893c33ac4183edcc8dfa0e3e004c5272ad69650`.
- Underlying miner: `d2b830415c88eafc4301a91ea39df525eb64350775708f4076506724102de890`.

Six disjoint half-open intervals are `[5,128)`, `[128,250)`, `[250,373)`,
`[373,495)`, `[495,617)`, `[617,739)`. At most four shards may be active,
with one worker each. The original run continues independently and may later
overlap these intervals; aggregation must bind canonical index,
`candidate_sha256`, and `raw_key_sha256`. Each shard produces only an interval
summary. A complete catalog must not be inferred from a partial interval.

Each completed item is published immutably and checked on resume. Partial
files are preserved. Only one deterministic greedy deletion order is searched
per raw type. Separate cold source, attack, tree, minimality, and model-hit
audits are required before promoting new types or exclusions.

## Prepared controller and package

`tools/control_paired_large_shards_v1.py` SHA256:
`2c995021d9aef38aa85be543bb2659033769450d11528edfc5182d54662830cc`.

Local package:
`certificates/defense-paired-safe-transport-v1/large-type-followup-v1/shards-frozen-local-r2`.
Deterministic refreeze produced identical bytes:

- Archive: `69ced8e0f47a420768881f95c76ec6cf01ae6a24ec4fa94bbe4cd341c190fc5f`.
- Manifest: `995ad240036a529a3ff71a5b8d5c2a1d28af460d38f8e134ba8bf1fc6fbbc507`.

The current manifest excludes the upper portfolio's confirmed physical core
21 and sibling 53. The earlier local `shards-frozen-local-r1`, which reserved
22/54, is preserved but must not be deployed. No remote package or process
has been created by this shard work yet.

At 16:43 UTC a fresh five-second sample found no remaining candidate below
10% on both SMT threads: core 22 was 21.2%, core 26 was 16.7%, and most others
were about 47–61%. Deployment was deferred. Evidence is recorded in
`shards-resource-deferral-v1.json` in the same certificate directory.

The controller uses `nice 19`, a single physical core for each shard and its
worker, and 24 GiB address-space limits per process. It starts at most one
new shard per 10-second sampling interval. Both the selected physical core
and its SMT sibling must be under 10% load. During execution, more than 15%
external load on either thread causes the controller to stop only its own
process group and preserve checkpoints. It waits before retrying.

MemAvailable has a 128 GiB floor, with an additional 16 GiB early-stop margin;
new starts reserve room for both parent and worker. Disk has a 100 GiB floor
plus a 2 GiB margin. Even plan-only input parsing obtains a spare core and
uses live resource guards. Soft stop is 22:03 UTC and hard stop is 22:08 UTC
on 2026-09-06. No deletion operations are present.

Before detaching the controller, run its `--preflight-only` mode on amax77.
This must pass all six shard identities, source-file hashes, authorization,
host boot identity, path restrictions, and resource checks. The detached
controller must then be observed with PPID 1; worker affinity, nice, process
IDs, and event hashes must be recorded in a new deployment artifact.

## Validation already performed

The four frozen `connectplay` dependency files match the original remote
snapshot byte for byte. Independent local plan-only reconstruction passed.
UTC deadline constants and owned-process CPU accounting/reaping were
executed in a small isolated process test. Ruff checks passed.

Review record:
`certificates/defense-paired-safe-transport-v1/large-type-followup-v1/shards-predeployment-review-v1.json`,
SHA256 `77092ba55dc68c9d6651927fa418c61f32c2c10972bd41e173301b89c1abf626`.
