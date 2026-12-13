#!/usr/bin/env python3
"""Analyze the exact combinatorial structure of H, D+, V families at cost=0,1,2."""

from collections import Counter, defaultdict
from explore_pareto import DIRECTIONS, DIR_NAMES, dir_states, fam_str, pat_str, reflect_fam

for name, d in zip(DIR_NAMES, DIRECTIONS):
    st = dir_states(d, 2)
    print(f"\n================ {name} {d} ================")
    for c in (0, 1, 2):
        fams = sorted([f for f, cost in st.items() if cost == c], key=fam_str)
        # Group by the set of short patterns (len <= 3)
        by_short = defaultdict(list)
        for f in fams:
            short = tuple(sorted(pat_str(p) for p in f if len(p) <= 3))
            by_short[short].append(f)
        print(f"  cost={c}: {len(fams)} families, grouped by len<=3 patterns ({len(by_short)} groups):")
        for short, flist in sorted(by_short.items(), key=lambda kv: (len(kv[0]), kv[0])):
            sample = fam_str(flist[0])
            print(f"    short={list(short)} -> {len(flist):2d} fams  (e.g. {sample})")
