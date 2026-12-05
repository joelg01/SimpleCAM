import numpy as np


COMMENT_PREFIX = "# Stock "
MATERIAL_PREFIX = "# Material: " # the material of the program, a line of its own (names can have spaces)
AUTO_MARGIN = 5 # stock around the cuts and below the deepest floor when the size comes from the cycles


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
        # cuts on a turned part don't count: they start at a side of the block, which is what this would have to find out
        cuts = [cut for cut in cuts if cut is not None and not cut.frame.turned()]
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
