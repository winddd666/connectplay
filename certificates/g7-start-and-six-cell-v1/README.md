# Starting a relay and excluding smaller backgrounds

Two separately scoped pure-blocking results:

- [Switchline startup](diagonal-start/README.md): no external White seed is needed at the first station. Exactly ten of 64 first-station rounds satisfying its old duties allow the specified continuation. Later stations must still be activated as in the hypothesis. A pinned copy of the [previous checker](https://github.com/winddd666/connectplay/blob/45896b8453e3d8db8950f6f086b773d99caea8c0/certificates/g7-dynamic-release-v1/diagonal-switchline/check.py) is included so the replay is offline.
- [Six-site backgrounds](t8-six/README.md): in the fixed-duty architecture, high-value six-site pieces have mutually consistent views of surrounding rings. Nonnegative rational charges certify a true-window upper density of 25,829/25,830 for tight T8 mixed with arbitrary pieces at most six sites. It does not exclude larger high-value background pieces or unconstrained dynamic strategies.

```sh
python3 -B certificates/g7-start-and-six-cell-v1/verify_all.py
```
