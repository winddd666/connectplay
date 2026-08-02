# Next deployment

This document records the current execution queue. It is not a permanent
worktree topology: a prepared worktree may remain idle until its dependency
gate is reached.

## Frozen baselines

| Tag | Commit | Scope |
| --- | --- | --- |
| `formal-roadmap-v1` | `26e92fe` | Shared formal roadmap plus the current G5/G6 evidence |
| `cuda-a800-runtime-v2` | `f491a54` | Audited k-agnostic CUDA inference/search runtime |
| `multi-k-neural-expanded-v2` | `3bf1856` | Multi-k data, training, persistent arena, and calibration |
| `integration-v3-base` | `a4514ab` | Merge of the audited CUDA and multi-k Neural baselines |

No local GPU is permitted. GPU experiments run on `amax77` or `amax78`;
`nju-beast` is fallback-only and does not replace the A800 performance gate.

## Immediate active work

### G5 formalization

- Branch/worktree: `g5-lean-search` at
  `/home/xzq/projects/connectplay/artifacts/worktrees/g5`.
- G5 is not complete: the target remains `FirstWin 5` on the infinite board.
- First review the uncommitted `docs/G5_G6_RECOMMENDATIONS.md`; preserve it until
  its claims and ownership are accepted.
- Next independent milestone: parameterize the fixed cross tactic over a real
  state with white stones and explicit safety/free-point assumptions.
- A finite window, an unreachable tactical state, or a checked midgame does not
  satisfy the G5 completion gate.

### CUDA search runtime

- Branch/worktree: `cuda-search-runtime-v3` at
  `/tmp/connectplay-cuda-integration-worktree`.
- The branch starts from `integration-v3-base`, so benchmarks exercise the real
  persistent multi-k agent rather than a duplicate short-game harness.
- CUDA remains independent of k. Measure full games separately for k=3,4,5,6,
  then optimize cross-game scheduling, batch fill, and worker overlap.
- In parallel, measure whether the runtime can batch proof-search frontier
  guidance requests. This is a search deliverable, not a training shortcut.
- Do not specialize CUDA for G6 or change training/value semantics.

### Multi-k Neural

- Branch/worktree: `multi-k-neural-v1` at
  `/tmp/connectplay-cuda-neural-integration-v2`.
- Training remains shared across k=3,4,5,6; deployment and champion decisions
  may be per-k when evidence supports them.
- Complete value-weight 4 seed 1/2 controls, build repeated-rollout value
  evaluation, and accumulate auditable multi-k game records.
- G6 records may be collected, but no empty-board full proof search starts from
  this branch.

## Prepared but not automatically active

- `formal-core`: shared finite-to-infinite semantics (`Reachable`, finite/infinite
  win-line correspondence, halo/outside state, and bounded winning strategies).
- `g6-research`: scoped G6 evidence, templates, and replayable bounded searches.
  It remains an open-problem research line and does not inherit G5 conclusions.
- `cuda-neural-integration-v3`: immutable common merge base for the next CUDA
  and Neural convergence.

These prepared branches do not require dedicated Codex processes merely because
their worktrees exist.

## Proof-search and CUDA bridge

The checked PNS/threat search and the CUDA/Neural runtime currently live on
separate descendants of `6b99451`; neither side contains the other side's
implementation. A proof-search integration worktree is therefore deferred until
the following contract is frozen and CPU-tested.

### P0: guidance contract

- Input carries k, finite-board geometry, attacker/defender stones, side to move,
  ply, optional last move, and the exact candidate moves supplied by proof
  search.
- Output gives a stable score/order for exactly those candidates plus evaluator,
  model, and checkpoint identity.
- Missing history is represented explicitly. The adapter must not fabricate a
  legal `game.Position` merely to satisfy the gameplay encoder.
- Candidate scores may only reorder work. Every required defender move remains
  in the search and every generated certificate is independently replayed.

### P1: proof-search consumer

- Add an optional CPU fake-guidance implementation to PNS/DFPN.
- Verify no-guidance and guidance modes preserve status semantics and produce
  independently valid certificates.
- Report proof nodes, unknown rate, persistent AND branching, side-branch
  closure cost, and guidance top-k recall; do not use a fixed global effective
  growth threshold as a correctness gate.

### P2: CUDA producer

- Batch independent frontier requests across roots and shards through the
  persistent runtime.
- Benchmark queue, encode, device, and decode time separately from node reduction.
- Initially reuse policy scores only as an ordering experiment. A dedicated
  proof-status/distance head belongs to a later Neural checkpoint contract.

After P0 and P1 pass, the coordinator may create a temporary Search+CUDA
integration worktree for P2. It is not a permanent branch and it does not start
an empty-board G6 proof campaign. The same bridge must remain usable by G5 and
other k values.

## Next convergence

1. CUDA reports full-game multi-k v3 measurements with no correctness,
   cancellation, fallback, or resource-lifecycle regression.
2. Neural reports the remaining controlled seeds and the revised value
   evaluation without weakening the existing raw metrics.
3. Proof search freezes P0/P1 before CUDA implements a proof-guidance adapter.
4. The coordinator merges explicit accepted SHAs into a new integration base;
   neither workstream merges the other one autonomously.
5. Formal work merges independently by theorem/checker dependency. Proof
   guidance is introduced only after a frozen interface exists, and it may order
   work but may never remove required defender branches.

Historical branch names remain intact during this cycle. Tags above provide the
reproducible rollback points; branch deletion or renaming is deferred until the
new work has passed its gates.
