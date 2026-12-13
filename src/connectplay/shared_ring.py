"""An eight-cell block with two central cells and six shared outer cells.

Coordinates are physical. The infinite tiling uses translations (8,0),(2,1).
See docs/G7_SHARED_RING.md for the strategy and scope of the coverage claims.
"""

POINTS = ((0, 0), (1, 1), (1, 0), (2, 0), (0, 1), (0, 2), (-1, 1), (1, -1))
MATCHINGS = (((2, 3), (4, 5), (6, 7)), ((4, 6), (2, 7), (3, 5)))
TARGETS = ((0, 1), *((hub, x, y) for hub, pairs in enumerate(MATCHINGS) for x, y in pairs))
INDEX = {(x - 2 * y) % 8: i for i, (x, y) in enumerate(POINTS)}


def locate(x, y):
    """Return the actual translation and cell label, keeping period copies distinct."""
    i = INDEX[(x - 2 * y) % 8]
    a, b = POINTS[i]
    return (x - a, y - b), i


def first_response(black):
    """White's first move in a fresh block, followed by three disjoint pairs."""
    if black not in range(8):
        raise ValueError("expected a label from 0 to 7")
    white = 1 if black == 0 else 0
    hub = 1 - white
    pairs = tuple(tuple(hub if cell == black else cell for cell in pair) for pair in MATCHINGS[hub])
    return white, pairs
