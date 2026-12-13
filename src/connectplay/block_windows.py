"""Necessary coverage constraints on a finite union of complete, independent blocks."""

from connectplay.game import DIRECTIONS


def window_intersections(tiling, k, window):
    if k < 1:
        raise ValueError("k must be positive")
    columns, bands = window
    if columns < 1 or bands < 1:
        raise ValueError("window dimensions must be positive")
    cells = {}
    for band in range(bands):
        for column in range(columns):
            kind = band * columns + column
            for cell in range(tiling.size):
                point = tiling.unlocate((column, band), cell)
                if point in cells:
                    raise ValueError("window blocks overlap")
                cells[point] = kind, cell
    lines = []
    for x, y in sorted(cells):
        for dx, dy in DIRECTIONS:
            points = [(x + i * dx, y + i * dy) for i in range(k)]
            if any(p not in cells for p in points):
                continue
            parts = {}
            for point in points:
                kind, cell = cells[point]
                parts[kind] = parts.get(kind, 0) | (1 << cell)
            lines.append(tuple(sorted((kind, mask) for kind, mask in parts.items()
                                      if mask.bit_count() >= 2)))
    return lines
