# Opening geometry and two coverage obstructions

Three independent models; none settles unrestricted seven-in-a-row.

- [Two-round endpoint radius](two-exact/README.md): in a solid rectangle, a matching with five free sites per unmatched cold seven can stay within radius four of Black sites for two rounds exactly when the first Black site is not the center of an available 17×19 rectangle or its transpose. On the plane, only one matching endpoint ever needs radius five. This is a matching reserve, not a bound on an actual White reply.
- [Radius-three whole lines without uniform layers](radius-rays/README.md): fixed five-site crosses with both axial triples and any of the four hard corners can protect all H, V, NE windows and at most half of SE *entire lines*. The restriction on complete lines is not an upper bound on isolated-window density.
- [Seven-site backgrounds](t8-seven/README.md): the fixed-duty class mixing T8 with arbitrary components of at most seven cells and low-value eight-site components has real-window upper density 147,599/147,600. This still leaves high-value non-T8 eight-site pieces outside this exclusion.

```sh
python3 -B certificates/g7-locality-and-weights-v1/verify_all.py
```
