# Quota-independent amax77 metadata recovery companion

This companion extends the recovery procedure without changing the SHA-bound
`autonomous-continuity-deployment-20260906-v5.json` record or its recovery
document. It records the additional local process that preserves small terminal
metadata when the Codex weekly quota reaches zero.

## Detached recovery process

The watcher runs locally as PID 1050652, PPID 642, SID/PGID 1050652, start tick
25488637, nice 19. Its cwd is `/home/xzq/projects/connectplay`; the launching
tool session has already exited. It polls amax77 every 180 seconds and exits no
later than 2026-09-06 22:20 UTC. Its normal finalization guard stops polling at
or before 22:18:30 UTC, leaving 90 seconds to write the final local manifest.

The exact paths are:

- watcher: `tools/watch_amax77_authorized_metadata.py`;
- acceptance: `certificates/defense-goal-runtime-v1/amax77-readonly-recovery-v1/acceptance-v1.json`;
- deployment: `certificates/defense-goal-runtime-v1/amax77-readonly-recovery-v1/deployment-v1.json`;
- live root: `certificates/defense-goal-runtime-v1/amax77-readonly-recovery-v1/live-run-v1`;
- process log: `certificates/defense-goal-runtime-v1/amax77-readonly-recovery-v1/watcher-live-v1.log`.

The watcher SHA-256 is
`882581d43ccf4f1af96fa3ea6f28d5af7cde7b7317e940ee5438522b7a44f914`.
The acceptance SHA-256 is
`00a32475558021055800391bfbf1471609455f167e5e93d389690b56aa3f173d`;
the deployment SHA-256 is
`36a44b8153163b70b9fd53e5a460c5edc1569831d63dcecfc818f6bde392edaf`.

## Behavior after quota exhaustion

Quota loss does not stop this operating-system process. Each successful poll
uses read-only SSH to the fixed host `amax77`, accepts paths only below
`/home/amax/xzq`, and applies a frozen exact-directory, directory-prefix, and
top-level-file whitelist. It copies summaries, acceptances, audits, results,
events, progress/state records, and bounded log tails. It prunes source trees,
native outputs, proof/result collections, virtual environments, and vendor
trees. Structured files are limited to 8 MiB, text/event tails to 512 KiB, and
one poll to 48 MiB.

Fetched bytes are stored under `live-run-v1/blobs/` by SHA-256. Every snapshot
is created at a new exclusive path under `live-run-v1/snapshots/`; existing
blobs are verified and reused, never overwritten. Unchanged files are not
transferred again during the same watcher process. An SSH/read failure becomes
a recorded poll error and the next scheduled poll retries; prior snapshots stay
usable. A process interruption can therefore lose only the current poll.

The first live snapshot contains 162/162 selected metadata files from 38
whitelisted roots, with zero pending files, read errors, or size/budget skips.
Its manifest is
`live-run-v1/snapshots/snapshot-0001-20260906T165720.310171Z.json`, SHA-256
`56d2f8c35d937abbdb068670108dd0ef9adf642599f3ae75952c6d08e80e429f`.

At normal exit the watcher writes `live-run-v1/final-manifest.json`. After quota
reset, begin recovery from that local manifest, verify each referenced snapshot
and blob digest, then use the latest per-path entry to locate terminal summaries
and acceptance records. The deliberately excluded large native outputs remain
outside this recovery layer; their identities can still be recovered from the
copied small manifests and logs.
