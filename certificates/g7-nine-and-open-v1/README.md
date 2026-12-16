# A third-round width cutoff and stronger distant-reply densities

- [Width eleven](eleven-open/README.md) permits the three-round radius-three reserve with up to two dormant pairs, for arbitrary Black play on the empty straight strip. Independently, [width twelve](adaptive-cross/README.md) obstructs even two adaptive cleanup replies to remaining cold windows in a real 12×17 rectangle. The cutoff is for the stated reserve and not for perpetual defense or ordinary seven-in-a-row.
- [One far reply per nine turns in aggregate](radius-nine/README.md): in empty-plane pure blocking with unrestricted White, Black can either complete a real seven or force a far-reply temporal lower frequency of 1/9 and spatially uniform lower density of destinations 1/211 on the same surviving history. The compact [earlier canonical move table](https://github.com/winddd666/connectplay/blob/5b9b382ad7e6ea779907da847727a9a2c6aabae7/certificates/g7-planning-gates-v1/radius-one-eleven/moves.txt) is copied verbatim for offline checking. This is not an upper bound on the longest individual gap, a White survival guarantee, or a Black win against unrestricted White.

```sh
python3 -B certificates/g7-nine-and-open-v1/verify_all.py
```

The replay includes the exhaustive width-eleven compressed data and can take a few minutes.
