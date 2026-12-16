# Exact window counts and two delayed decisions

- [The window spectrum](window-spectrum/README.md) extends the [two-for-one rule](https://github.com/winddd666/connectplay/blob/63ce58bad1eadbc6b2effd64ff023bb0231846e6/certificates/g7-two-for-one-v1/two-for-one/README.md). After any n rounds it has at least ceil(n/8) actual White-hit omissions and at most 2n omissions safe against all direct completions. Every integer in that interval is achievable simultaneously for the permanent and direct safety counts on some legal prefix. This is not an unconditional density increase. The pinned base checker is included for offline use.
- [Two deferred replies](two-deferred/README.md) bypass the [width-ten obstruction](https://github.com/winddd666/connectplay/blob/63ce58bad1eadbc6b2effd64ff023bb0231846e6/certificates/g7-two-for-one-v1/ten-edge/README.md) for a specific first Black site on an actual 10×15 rectangle. Keep all active windows paired, but allow up to two disjoint free candidate pairs for deficient cold windows. Both actual replies and matching or deferred endpoints meet radius three through the third White move. After that, the reserve supports nine more Black moves with no reply-distance restriction. The compressed table contains only coordinate certificates.

```sh
python3 -B certificates/g7-window-spectrum-v1/verify_all.py
```
