# Dynamic release of fixed pairs and seams

Three independently checked pure-blocking results under separate assumptions.

- [No predetermined hard pair](no-hard-pairs/README.md): from empty, retain the same 232/240 seven-window classes, but any two specified sites can both be Black in some history of this strategy. Borrowing two idle real endpoints conditionally saves a previously uncovered seven without requiring any White stone in it. All eight still have attacks from empty, so none is counted in the uniform density.
- [Switchline](diagonal-switchline/README.md): one 32-cell middle station can serve whichever side requests first. For a conditionally activated chain with the given duties, there are separate sharp counts for statically enabled seams, useful real crossings, and all real crossings when required to fill the finite chain.
- [Missing seed](radius-vacant-seed/README.md): with one possible reset row every seven and fixed axial plus chosen corner duties elsewhere, genuinely protecting all sevens forces the original alternating ordinary rows and every reset center to be pre-White. This holds without periodic ordinary choices or local response restrictions, but is not an unrestricted seed lower bound.

```sh
python3 -B certificates/g7-dynamic-release-v1/verify_all.py
```
