# Real board signals at constant coverage

Both packages refer to the original W10 periodic geometry in [PR #6](https://github.com/winddd666/connectplay/pull/6), not the five-point-cross alternative. Each is a separately verified rule in the Black-start, pure-blocking model. They have not been combined into one strategy.

- [Radius two](two-step/README.md): retain all of the same 232 out of 240 true seven-window classes; the occupancy of one physical point tells the switch when an earlier reply crossed its cut. The rule needs no history. Pass is allowed when the rule has no nearby vacancy.
- [Diagonal pair pivot](diagonal-pivot/README.md): use White stones and retained pairs to pay six old windows before releasing a pair. The dry shared windows give disjoint release conflicts. A release can add literal SE windows along specific histories, with no new uniform density guarantee.

```sh
python3 -B certificates/g7-board-signals-v1/verify_all.py
```

The standard-library checkers do not fetch external data or run optimization solvers. Neither package proves full coverage or forces the conditional improvements from empty play.
