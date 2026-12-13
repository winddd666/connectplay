"""Connected row-profile tilings and period-free geometric obstructions."""

from itertools import product

from connectplay.block_search import BandTiling
from connectplay.game import DIRECTIONS


def connected_row_tilings(area=20):
    for width in range(1, area + 1):
        if area % width:
            continue
        height = area // width
        for steps in product(range(1 - width, width), repeat=height - 1):
            first = next((step for step in steps if step), 0)
            if first < 0:
                continue
            profile = [0]
            for step in steps:
                profile.append(profile[-1] + step)
            for phase in range(width):
                yield BandTiling(width, tuple(profile), phases=(0, phase))


def singleton_witness(tiling, k=7):
    px, py = tiling.period
    for x, y, direction in product(range(px), range(py), DIRECTIONS):
        dx, dy = direction
        blocks = set()
        for i in range(k):
            block = tiling.locate((x + i * dx, y + i * dy))[0]
            if block in blocks:
                break
            blocks.add(block)
        else:
            return {"start": [x, y], "direction": list(direction)}
    return None


def verify_witness(tiling, witness, k=7):
    x, y = witness["start"]
    dx, dy = witness["direction"]
    if (dx, dy) not in DIRECTIONS:
        raise ValueError("invalid line direction")
    cells = [tiling.locate((x + i * dx, y + i * dy)) for i in range(k)]
    if len({block for block, _, _ in cells}) != k:
        raise ValueError("line intersects a block more than once")
