"""Exact V7 prefix automaton and a five-blank counterexample."""

from collections import deque

if __package__:
    from .audit_g7_column import black_wins, minimal
else:
    from audit_g7_column import black_wins, minimal

# Last complete pair's start age, last unmatched empty's age (7 = none).
# Initially use a virtual start one row before the segment.
START = frozenset({(0, 7)})


def step(state, symbol):
    if symbol == "W":
        return START if state else frozenset()
    assert symbol in ".X"
    out = set()
    for a, u in state:
        if a < 6:
            out.add((a + 1, 0 if symbol == "." else min(u + 1, 7)))
        if symbol == "." and u < 6:
            out.add((u + 1, 7))
    return frozenset(out)


def scan(state, word):
    for c in word:
        state = step(state, c)
    return state


def automaton():
    states = {START: 0}
    queue = deque(states)
    while queue:
        s = queue.popleft()
        for c in ".XW":
            t = step(s, c)
            if t not in states:
                states[t] = len(states)
                queue.append(t)
    labels = {s: int(bool(s)) for s in states}
    while True:
        groups = {}
        new = {}
        for s in states:
            key = (labels[s], *(labels[step(s, c)] for c in ".XW"))
            new[s] = groups.setdefault(key, len(groups))
        if len(set(labels.values())) == len(groups):
            return new
        labels = new


def game(word):
    return minimal(
        sum(1 << i for i in range(j, j + 7) if word[i] == ".")
        for j in range(len(word) - 6)
        if "W" not in word[j : j + 7]
    )


def check():
    classes = automaton()
    widths = []
    for n in range(7):
        images = {classes[scan(s, "." * n)] for s in classes if scan(s, "." * 6)}
        widths.append(len(images))
    assert widths[-1] == 1 and widths[-2] > 1
    print(
        "reachable, minimal, surviving classes after 0..6 blanks:",
        len(classes),
        len(set(classes.values())),
        widths,
    )
    left = "X.XXXX"
    right = left[::-1]
    for prefix, suffix in [(left, ""), ("", right), (left, right)]:
        word = prefix + "." * 5 + suffix
        lost = black_wins(game(word))
        assert lost == bool(prefix and suffix)
        assert lost == (not scan(START, word))
    for n in range(7, 16):
        for mask in range(1 << n):
            word = "".join("." if mask >> i & 1 else "X" for i in range(n))
            assert bool(scan(START, word)) != black_wins(game(word))
    print("five-blank fork and 65,408 comparisons passed")


if __name__ == "__main__":
    check()
