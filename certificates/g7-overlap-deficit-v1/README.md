# A strict density deficit allowing overlapping triples

For each defended physical seven-window, preassign two or three of its sites as a fixed protection obligation. Merge identical obligations and require that each lattice site belong to at most three distinct obligations. Even allowing two-point intersections of distinct triples and an unrestricted global White reply, the upper plane density of these defended windows is at most `1,920,511 / 1,920,512`.

The [rooted estimate](overlap-rooted/README.md) controls the part linked to hard pairs. The [plane argument](overlap-plane/README.md) handles the remaining pure triple regions and combines the finite deficit with large-square counting. There is no predetermined partition, bound on component size, or periodicity assumption. The constant is not optimized and does not supersede the stronger numerical bound in the narrower linear case.

```sh
python3 -B certificates/g7-overlap-deficit-v1/verify_all.py
```

The checkers verify finite classifications for the accompanying proofs. This obstruction does not apply to dynamically changing obligations, four-or-more-site obligations, higher load, or unrestricted defense of seven-windows.
