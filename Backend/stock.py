import math
from collections import namedtuple

import numpy as np


COMMENT_PREFIX = "# Stock "
AUTO_MARGIN = 5 # stock around the cuts and below the deepest floor when the size comes from the cycles
MAX_CELLS = 600 # grid points along the longer side of the stock
MIN_CELL = 0.05

# height grid after carving: axes x and y, z[ix, iy], highlight[ix, iy] marks the area of the active cycle
HeightMap = namedtuple("HeightMap", ["x", "y", "z", "highlight"])


class Stock:
    """Block of raw material. x_min/y_min is its corner, z_top and z_bottom its top and bottom."""
    fields = [("x_min", "X_MIN", "X Start"), ("y_min", "Y_MIN", "Y Start"), ("x_size", "X_SIZE", "X Size"),
              ("y_size", "Y_SIZE", "Y Size"), ("z_top", "Z_TOP", "Z Top"), ("z_bottom", "Z_BOTTOM", "Z Bottom")]

    def __init__(self, x_min = 0, y_min = 0, x_size = 100, y_size = 100, z_top = 0, z_bottom = -20):
        self.x_min = x_min
        self.y_min = y_min
        self.x_size = x_size
        self.y_size = y_size
        self.z_top = z_top
        self.z_bottom = z_bottom

    def valid(self):
        return self.x_size > 0 and self.y_size > 0 and self.z_top > self.z_bottom

    def comment(self):
        # line of the program file, a comment for the machine
        return COMMENT_PREFIX + " ".join(f"{key}={getattr(self, name):g}" for name, key, _ in self.fields)

    @classmethod
    def from_comment(cls, line):
        # Stock of a line written by comment(), None if it can't be read
        values = dict(part.split("=", 1) for part in line.removeprefix(COMMENT_PREFIX).split() if "=" in part)
        try:
            stock = cls(*(float(values[key]) for _, key, _ in cls.fields))
        except (KeyError, ValueError):
            return None
        return stock if stock.valid() else None

    @classmethod
    def from_cuts(cls, cuts):
        # smallest block around all cuts with a margin, None if no cycle removes material
        cuts = [cut for cut in cuts if cut is not None]
        if not cuts:
            return None
        bounds = np.array([cut.shape.bounds() for cut in cuts])
        x_min = bounds[:, 0].min() - AUTO_MARGIN
        y_min = bounds[:, 1].min() - AUTO_MARGIN
        x_max = bounds[:, 2].max() + AUTO_MARGIN
        y_max = bounds[:, 3].max() + AUTO_MARGIN
        z_top = max(cut.top for cut in cuts)
        z_bottom = min(cut.z for cut in cuts) - AUTO_MARGIN
        return cls(x_min, y_min, x_max - x_min, y_max - y_min, z_top, min(z_bottom, z_top - AUTO_MARGIN))

    def same_block(self, other):
        return other is not None and all(getattr(self, name) == getattr(other, name) for name, _, _ in self.fields)

    def carve(self, cuts, active_index):
        # HeightMap of the block after the cuts up to active_index (cuts: one Cut or None per cycle)
        cell = max(max(self.x_size, self.y_size) / MAX_CELLS, MIN_CELL)
        x = np.linspace(self.x_min, self.x_min + self.x_size, max(math.ceil(self.x_size / cell), 1) + 1)
        y = np.linspace(self.y_min, self.y_min + self.y_size, max(math.ceil(self.y_size / cell), 1) + 1)
        z = np.full((len(x), len(y)), self.z_top, dtype=float)
        highlight = np.zeros(z.shape, dtype=bool)

        for index, cut in enumerate(cuts[:active_index + 1]):
            if cut is None:
                continue
            # only the grid points inside the bounds of the shape need the calculation
            x_low, y_low, x_high, y_high = cut.shape.bounds()
            window = (slice(np.searchsorted(x, x_low), np.searchsorted(x, x_high, side="right")),
                      slice(np.searchsorted(y, y_low), np.searchsorted(y, y_high, side="right")))
            grid_x, grid_y = np.meshgrid(x[window[0]], y[window[1]], indexing="ij")
            mask = cut.shape.mask(grid_x, grid_y)
            floor = max(cut.z, self.z_bottom)
            z[window] = np.where(mask, np.minimum(z[window], floor), z[window])
            if index == active_index:
                highlight[window] = mask
        return HeightMap(x, y, z, highlight)
