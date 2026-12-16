# Finite-horizon defense, rematching and shared seams

Three independently checked pure-blocking results; their strategies and hypotheses are separate.

- [Radius-three through Black 16](radius-sixteen/README.md): a physical reply within Chebyshev distance three can defend every seven through move 16 from empty `Z²`; White can read the full history. This does not prove a win at move 17 or infinite defense.
- [Append-only reserves](spacing-nine/README.md): radius-three packets maintain active pairs and a five-free reserve indefinitely when Black centers are at least 10 apart. Spacing nine fails within four Black moves against any deterministic append-only policy. Changing at most three old pairs in one disk repairs the enumerated insertion family, not arbitrary play.
- [Diagonal fork](diagonal-fork/README.md): after a cooperative finite trigger, a single continuation forces two obligation-paying real crossings. Including compulsory filler moves the worst case is exactly three. The construction retains the old periodic guarantees and adds one conditional true window, not a density gain.

```sh
python3 -B certificates/g7-adaptive-reserves-v1/verify_all.py
```
