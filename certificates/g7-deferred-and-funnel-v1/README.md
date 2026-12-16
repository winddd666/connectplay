# Delayed opening pair and worst-case preparation rate

- [With one delayed pair](deferred-map/README.md), the exact two-round reserve radius on the whole plane decreases from five to four, even when the actual White reply is adjacent. On a width-12 infinite straight strip it decreases from four to three. Lower bounds permit two delayed pairs and show that increasing the allowance from one to two does not improve the worst-case two-round phase diagram.
- [An eight-move funnel](star-funnel/README.md) gives the sharp worst-case progress ceil(n/8) after n rounds for any White strategy retaining all 232 original Lee windows and the local axial and corner duties at Black-first stations. No preassigned service order, locality of White replies, or obligations on White-first stations are required. Counts are individual windows, not empty-board density, and are tested one at a time.

```sh
python3 -B certificates/g7-deferred-and-funnel-v1/verify_all.py
```
