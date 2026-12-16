# Seed density, rematching, and seam thresholds

Six separately audited pure-blocking results; their premises are not interchangeable.

- [Seed rows](seed-rows/README.md) and [sparse seed lower bound](seed-domino/README.md) extend the [1/35 seeded construction](https://github.com/winddd666/connectplay/blob/5402b0a9f047e7b7d77ebe34859c3276f73c8ac2/certificates/g7-seeded-plane-v1/README.md). In the full certificate grammar, seed-row gaps 5 and 7 can mix aperiodically and periodic equality is rigid. The second proof requires fewer fixed duties and only one NE family paid directly, but still gets the sharp 1/35 bound. Neither bound applies to arbitrary strategies.
- [Spacing seven](spacing-seven/README.md): a three-packet rule maintains five-free reserves for arbitrary vertically separated arrivals, allowing a fifth matching endpoint only toward the west. White actually plays one step northeast. This is a reserve invariant, not proof for unseparated arrivals.
- [Diagonal return](diagonal-return/README.md): two useful transfers in opposite directions can be forced in one conditional continuation, without relying on fillers. A run of eligible seeds allows additional true windows without giving up old ones.
- [Sharp radius three](radius-three-sharp/README.md): a specified six-station short-duty game can be defended at reply radius three but not two, even with global observation and early crossing.
- [T8 spacing](t8-spacing/README.md): a genuine geometric exclusion forces a strict density deficit if tight eight-site rings are mixed only with low-value background, even without a fixed grid or load bound. Does not rule out all eight-site mixtures.

```sh
python3 -B certificates/g7-seed-and-seam-thresholds-v1/verify_all.py
```
