# ConnectPlay G7: compact replayable certificate selection

Run from the repository root:

```sh
python3 -B certificates/g7-w12-original-trace-v1/verify_all.py
```

Requires Python 3.10+ and a system C++17 compiler for one check. No
downloads, Python packages, private trajectories, or external solvers.
The unified entry point runs ten checks across nine packages with assertions
enabled. The other eight packages are Python standard library only.

| Certificate | Scope |
|---|---|
| [diagonal-twelve](other-rooted-lines/diagonal-twelve/README.md) | 232/240 literal real windows in the empty-board pure-blocking model; not full coverage. |
| [diagonal-sevenths](other-rooted-lines/diagonal-sevenths/README.md) | 3/7 disjunction bound for the chosen ring duties and literal target windows; not a game outcome. |
| [linear-four](other-rooted-lines/linear-four/README.md) | Linear 4-uniform replacement preserving the finite game interface. |
| [one-signal](other-rooted-lines/one-signal/README.md) | A specified single-signal interface; does not cover arbitrary multi-signal strategies. |
| [nested-bridge](other-rooted-lines/nested-bridge/README.md) | Interface classification on the stated two nested crossings. |
| [relay10-nested](other-rooted-lines/relay10-nested/README.md) | Local nested relay checks and literal-window accounting. |
| [plane-two-load](other-rooted-lines/plane-two-load/README.md) | Grid-free upper bound under the stated two-load certificate architecture; not arbitrary White play. |
| [plane-five-flank](other-rooted-lines/plane-five-flank/README.md) | From an empty 13×13 box, forces a real seven-window with six Black stones and a five-stone run; not a Black win. |
| [ear-chain](other-rooted-lines/ear-chain/README.md) | Finite positions and static-conversion delays; not a forced opening sequence. |

This selection omits exploratory logs, redundant results, and the
original archived override table. The separate [PR #6](https://github.com/winddd666/connectplay/pull/6)
collects complementary constructions and stronger bounds for specified
geometries. The 232/240 W12 and PR #6 W10 constructions are the same
physical plane groups and duties under (x,y) → (x+2,9−y), up to translation of
individual representatives. Their strip coordinates differ; do not
count them as two independent plane constructions.
