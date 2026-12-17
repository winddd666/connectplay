# An eleven-move radius-one win and two planning gates

- [Eleven moves even with White's own wins](radius-one-eleven/README.md): Black forces a true seven first on the empty plane with White restricted to adjacent replies or passes. The adaptive final sequence accounts for actual White seven-races. This is not a result for unrestricted White. In pure blocking the same finite gadget yields positive distant-reply frequencies on a single play, conditional on no Black win.
- [Two exposures in one history](double-exposure/README.md): if the policy keeps literal Lee 232 plus a designated additional missing window, two distinct Black-first stations can be forced to expose a local short duty by Black move 24, even without preregistered duties or exemption sites. The exposures may occur at different times; they are not required to complete the short duty.
- [Central gate at width twelve](central-gate/README.md): a 12×17 physical board suffices to break the third-round R3 endpoint reserve despite two allowed delayed pairs and unrestricted actual White reach. The second-round centered pair also classifies the first four candidate replies by the number of dormant pairs they require. This is not a true Black seven.

```sh
python3 -B certificates/g7-planning-gates-v1/verify_all.py
```
