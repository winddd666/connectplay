# Defense goal emergency companion V9-r2

Recorded UTC: `2026-09-06T19:23:16.241846Z`

This append-only V9-r2 companion supersedes the initial V9 for recovery. V8 and the initial V9 remain unchanged. The initial V9 was valid at its creation instant, but an authorized ECP sampler documentation append landed immediately after transfer and made its live-document hashes stale. The machine-readable V9-r2 prefix is `certificates/defense-goal-runtime-v1/continuity-prefix-manifest-20260906T1922Z-v9-r2.json` with SHA-256 `8414eab47054f0764cd2ac16db2566abfc19353eb0d0c00462540c6c4a30fe78`.

## Proven and audited state

- Paired final1447: the complete 61-task paired frontier is 0 SAT / 61 accepted structural UNSAT. Of these, 33 do not use a new404 clause and 28 do. The latter are now accepted because the separate full404 final acceptance completed; the promotion collection SHA-256 is `f79d39a2e450ef6ca5dbb9cbe497f4130299eb3ca760525af636d2e17efbec17`. This is still scoped structural UNSAT rather than a global G7 result. The sealed 513-file collection manifest has SHA-256 `84107e195a17b1c9c0c2b97edfd0fd6e5ac3f61e98b5ef98b64e322761a195f2`. Its one documentation source was append-only updated after sealing; V9 records both hashes and independently hashes all 513 current paths, while the other 512 still match exactly.
- Paired exact feedback: 37/37 fresh models were exact24 unsafe, yielding 37 distinct new incidence types, 4,078 attack DAG states, 337 single-deletion defender certificates, and 148 tamper rejections. The final library SHA-256 is `e0c2246c33c33642bf04e28d3fba298c4ce3e1517cea51d29998a6933b0a9ba7`.
- Full404: the terminal cold audit SHA-256 is `e388a33f0f3af65315bdebbcbfb24e5647abd32bb3448d3b4ac0b17f819391e6`; it binds 405 minimization and 404 retained checkpoints. Final acceptance SHA-256 is `a18e81822cdd951b21c51192e9cd3ed7c89cf8a90917059dafd6702133197341` and independently accounts for all 809 checkpoints.
- Full785: the latest committed contiguous prefix at this snapshot is 0..98 (99 triplets). A triplet is included only when result, verified audit, and lifecycle mutually bind. The next task and all `.partial-*` files are outside this snapshot.

## ECP r6 / root-r2 live search

- Remote deployment `/home/amax/xzq/connectplay-ecp11-pairing128-r2` has manifest SHA-256 `7c8db8efb8fcbaadb5a80e2458cfcdcc87d0a546c45d558d5ec51ddf22e3ee79`; output root is `/home/amax/xzq/connectplay-ecp11-pairing128-run-r2`.
- Controller, guardian, and four lanes were identity-checked live at `2026-09-06T19:23:17.209891+00:00`. Lanes are on logical CPUs 2, 3, 4, and 15, all nice 19, each with a 192 GiB address-space limit. Control processes are on CPUs 6 and 0. Guardian termination begins at 22:07:55Z and exact registered processes receive the final kill by 22:08:00Z.
- At observation, MemAvailable was 929318821888 bytes and disk available under `/home/amax/xzq` was 282251153408 bytes, above the 128 GiB and 100 GiB floors.
- Read-only watcher v3 is active locally and snapshots only the two exact r2 roots. Latest frozen snapshot: `certificates/defense-strip-edge-coupled-v1/amax77-readonly-watcher-v3/live-v3/snapshots/snapshot-0016-20260906T192234.312459Z.json`, SHA-256 `be7646aeb36a4147b115006c070ac5995f6d682537433f17517778a805ca9b50`.
- The independent read-only proc sampler binds exact lane PID/start_ticks and records `/proc` progress every 120 seconds. Acceptance/deployment SHA-256 values are `f2f58a345e86a0fb326f04bb252686eaec9d244f96e11ab4c6bd932655a65d86` and `82c59ee1eb9280959ebc095d27e069753c55780f1b064f40af8dd55bd0213614`; the first milestone SHA-256 is `8032ae2f44e6d066c44676e37bada3abef45df687e49dd33fd15147657beb702`. These are resource/progress observations, not mathematical results.
- The first root-r1 launch failed closed with zero lanes because `/usr/bin/python3` was Python 3.8 and could not import `datetime.UTC`. Its run root remains empty. Root-r2 binds Python 3.12.13 at the exact path and SHA recorded in the machine-readable manifest.

## Recovery

Verify the V9 prefix and all referenced files with:

```sh
cd /home/xzq/projects/connectplay
python3 tools/build_defense_continuity_v9_r2.py --verify
```

The global G7 objective remains open. Exact24 unsafe is an attack certificate for a local model; structural SAT survival and ECP search progress are not defense proofs. Unknown remains unknown.
