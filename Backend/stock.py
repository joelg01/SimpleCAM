import numpy as np


AUTO_MARGIN = 5 # stock around the cuts and below the deepest floor when the size comes from the cycles
SHAPES = ("BLOCK", "CYLINDER_X", "CYLINDER_Y", "CYLINDER_Z") # saved in the program files
CYLINDER_SIDES = 96 # of the surface for the 3D view and the collisions


def cross_axes(axis):
    # the two axes across a cylinder axis, in the order that keeps the coordinate system right handed
    return (axis + 1) % 3, (axis + 2) % 3


class Stock:
    """
    Raw material: a block, or a cylinder along X, Y or Z that fills the block across its axis (an ellipse if the two
    sizes across it differ, the stock cycle keeps them equal). x_min/y_min is the corner of the block, z_top and z_bottom
    its top and bottom.
    """
    fields = [("x_min", "X_MIN", "X Start"), ("y_min", "Y_MIN", "Y Start"), ("x_size", "X_SIZE", "X Size"),
              ("y_size", "Y_SIZE", "Y Size"), ("z_top", "Z_TOP", "Z Top"), ("z_bottom", "Z_BOTTOM", "Z Bottom")]

    def __init__(self, x_min = 0, y_min = 0, x_size = 100, y_size = 100, z_top = 0, z_bottom = -20, shape = "BLOCK"):
        self.x_min = x_min
        self.y_min = y_min
        self.x_size = x_size
        self.y_size = y_size
        self.z_top = z_top
        self.z_bottom = z_bottom
        self.shape = shape if shape in SHAPES else "BLOCK"

    def valid(self):
        return self.x_size > 0 and self.y_size > 0 and self.z_top > self.z_bottom

    def low(self):
        return np.array([self.x_min, self.y_min, self.z_bottom], dtype=float)

    def high(self):
        return np.array([self.x_min + self.x_size, self.y_min + self.y_size, self.z_top], dtype=float)

    def axis(self):
        # index of the axis of a cylinder, None for a block
        return "XYZ".index(self.shape[-1]) if self.shape != "BLOCK" else None

    def ellipse(self):
        # (axis, (a, b) the axes across it, center and radii along a and b) of a cylinder
        axis = self.axis()
        a, b = cross_axes(axis)
        low, high = self.low(), self.high()
        center = (low + high) / 2
        radii = (high - low) / 2
        return axis, (a, b), center[[a, b]], radii[[a, b]]

    def inside(self, points, margin = 1e-3):
        # which points (n, 3) lie in the stock, margin: also those this close outside
        points = np.asarray(points, dtype=float)
        result = np.all((points >= self.low() - margin) & (points <= self.high() + margin), axis=-1)
        if self.axis() is not None:
            _, (a, b), center, radii = self.ellipse()
            u = (points[..., a] - center[0]) / (radii[0] + margin)
            v = (points[..., b] - center[1]) / (radii[1] + margin)
            result &= u * u + v * v <= 1
        return result

    def line_limits(self, origins, direction):
        """
        (enter, leave): where the lines origins + h * direction (origins (..., 3)) enter and leave the stock, as h.
        leave <= enter where a line misses it
        """
        origins = np.asarray(origins, dtype=float)
        shape = origins.shape[:-1]
        enter = np.full(shape, -np.inf)
        leave = np.full(shape, np.inf)
        low, high = self.low(), self.high()
        for i in range(3):
            if abs(direction[i]) < 1e-12:
                leave = np.where((origins[..., i] < low[i]) | (origins[..., i] > high[i]), -np.inf, leave)
            else:
                p, q = (low[i] - origins[..., i]) / direction[i], (high[i] - origins[..., i]) / direction[i]
                enter, leave = np.maximum(enter, np.minimum(p, q)), np.minimum(leave, np.maximum(p, q))
        if self.axis() is not None:
            _, (a, b), center, radii = self.ellipse()
            u, v = (origins[..., a] - center[0]) / radii[0], (origins[..., b] - center[1]) / radii[1]
            du, dv = direction[a] / radii[0], direction[b] / radii[1]
            square = du * du + dv * dv
            c = u * u + v * v - 1
            if square < 1e-12: # along the axis: inside or not, everywhere along the line
                leave = np.where(c > 0, -np.inf, leave)
            else:
                half = u * du + v * dv
                discriminant = half * half - square * c
                root = np.sqrt(np.maximum(discriminant, 0))
                enter = np.maximum(enter, (-half - root) / square)
                leave = np.where(discriminant < 0, -np.inf, np.minimum(leave, (-half + root) / square))
        return enter, leave

    def surface(self):
        # (triangles (n, 3, 3), normals (n, 3, 3) at their corners) of the outside, counter-clockwise seen from outside
        low, high = self.low(), self.high()
        if self.axis() is None:
            corners = np.array([[(low, high)[k >> axis & 1][axis] for axis in range(3)] for k in range(8)], dtype=float)
            faces = [(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4),
                     (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5)]
            triangles = corners[np.array(faces)]
            normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
            normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
            outward = np.einsum("ij,ij->i", normals, triangles.mean(axis=1) - (low + high) / 2) >= 0
            triangles[~outward] = triangles[~outward][:, ::-1]
            normals[~outward] *= -1
            return triangles, np.repeat(normals[:, None], 3, axis=1)
        axis, (a, b), center, radii = self.ellipse()
        angles = np.linspace(0, 2 * np.pi, CYLINDER_SIDES + 1)
        ring = np.zeros((len(angles), 3))
        ring[:, a] = center[0] + radii[0] * np.cos(angles)
        ring[:, b] = center[1] + radii[1] * np.sin(angles)
        normal = np.zeros((len(angles), 3))
        normal[:, a] = np.cos(angles) / radii[0] # the gradient of the ellipse
        normal[:, b] = np.sin(angles) / radii[1]
        normal /= np.linalg.norm(normal, axis=1, keepdims=True)
        bottom, top = ring.copy(), ring.copy()
        bottom[:, axis], top[:, axis] = low[axis], high[axis]
        middle = np.zeros(3)
        middle[[a, b]] = center
        start, end = middle.copy(), middle.copy()
        start[axis], end[axis] = low[axis], high[axis]
        along = np.zeros(3)
        along[axis] = 1
        triangles, normals = [], []
        for k in range(CYLINDER_SIDES):
            triangles += [(bottom[k], bottom[k + 1], top[k]), (bottom[k + 1], top[k + 1], top[k]),
                          (start, bottom[k + 1], bottom[k]), (end, top[k], top[k + 1])]
            normals += [(normal[k], normal[k + 1], normal[k]), (normal[k + 1], normal[k + 1], normal[k]),
                        (-along, -along, -along), (along, along, along)]
        return np.array(triangles), np.array(normals)

    def snap_points(self):
        # the points of the stock to snap to: the corners of a block, the middle and 4 points on the rim of each end of a
        # cylinder
        low, high = self.low(), self.high()
        if self.axis() is None:
            return [np.array([(low, high)[k >> axis & 1][axis] for axis in range(3)]) for k in range(8)]
        axis, (a, b), center, radii = self.ellipse()
        points = []
        for end in (low[axis], high[axis]):
            for du, dv in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                point = np.zeros(3)
                point[axis], point[a], point[b] = end, center[0] + du * radii[0], center[1] + dv * radii[1]
                points.append(point)
        return points

    @classmethod
    def from_cuts(cls, cuts, shape = "BLOCK"):
        # smallest block around all cuts with a margin, None if no cycle removes material. A cylinder goes around that
        # block. Cuts on a turned part don't count: they start at a side of the block, which is what this would have to
        # find out
        cuts = [cut for cut in cuts if cut is not None and not cut.frame.turned()]
        if not cuts:
            return None
        bounds = np.array([cut.shape.bounds() for cut in cuts])
        z_top = max(cut.top for cut in cuts)
        low = np.array([bounds[:, 0].min() - AUTO_MARGIN, bounds[:, 1].min() - AUTO_MARGIN,
                        min(min(cut.z for cut in cuts) - AUTO_MARGIN, z_top - AUTO_MARGIN)])
        high = np.array([bounds[:, 2].max() + AUTO_MARGIN, bounds[:, 3].max() + AUTO_MARGIN, z_top])
        stock = cls(shape=shape)
        if stock.axis() is not None:
            a, b = cross_axes(stock.axis())
            center, half = (low + high) / 2, (high - low) / 2
            radius = float(np.hypot(half[a], half[b]))
            for i in (a, b):
                low[i], high[i] = center[i] - radius, center[i] + radius
        stock.x_min, stock.y_min, stock.z_bottom = low.tolist()
        stock.x_size, stock.y_size = (high - low)[:2].tolist()
        stock.z_top = float(high[2])
        return stock

    def same_block(self, other):
        return other is not None and self.shape == other.shape and all(
            getattr(self, name) == getattr(other, name) for name, _, _ in self.fields)
