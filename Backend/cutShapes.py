import numpy as np


# The area a cycle removes, in machine coordinates (Y not flipped).
# bounds() is (x_min, y_min, x_max, y_max), mask(x, y) tells for arrays of points which ones are inside.


class Union:
    """Several shapes that are cut together, the copies of a pattern."""
    def __init__(self, shapes):
        self.shapes = shapes

    def bounds(self):
        bounds = np.array([shape.bounds() for shape in self.shapes])
        return bounds[:, 0].min(), bounds[:, 1].min(), bounds[:, 2].max(), bounds[:, 3].max()

    def mask(self, x, y):
        result = np.zeros(np.shape(x), dtype=bool)
        for shape in self.shapes:
            result |= shape.mask(x, y)
        return result


class Disk:
    """Circle, or a ring if inner_radius is set (a stem stays standing inside it)."""
    def __init__(self, x, y, radius, inner_radius = 0):
        self.x = x
        self.y = y
        self.radius = radius
        self.inner_radius = inner_radius

    def bounds(self):
        return self.x - self.radius, self.y - self.radius, self.x + self.radius, self.y + self.radius

    def mask(self, x, y):
        distance = np.hypot(x - self.x, y - self.y)
        return (distance >= self.inner_radius) & (distance <= self.radius)


class Capsule:
    """Everything within radius of the line from point 1 to point 2: the path of a tool along a slot."""
    def __init__(self, x1, y1, x2, y2, radius):
        self.p1 = np.array([x1, y1], dtype=float)
        self.p2 = np.array([x2, y2], dtype=float)
        self.radius = radius

    def bounds(self):
        low = np.minimum(self.p1, self.p2) - self.radius
        high = np.maximum(self.p1, self.p2) + self.radius
        return low[0], low[1], high[0], high[1]

    def mask(self, x, y):
        dx, dy = self.p2 - self.p1
        length_squared = dx * dx + dy * dy
        t = 0.0
        if length_squared > 0:
            t = np.clip(((x - self.p1[0]) * dx + (y - self.p1[1]) * dy) / length_squared, 0, 1)
        return np.hypot(x - self.p1[0] - t * dx, y - self.p1[1] - t * dy) <= self.radius


class RoundedRect:
    """
    Rectangle with the side wall from point 1 to point 2, extending width to the left of that direction.
    wall_radius rounds the two corners on the wall, far_radius the two on the opposite side (0: open side, square).
    extend lengthens the wall on both ends.
    """
    def __init__(self, x1, y1, x2, y2, width, wall_radius, far_radius = 0, extend = 0):
        p1 = np.array([x1, y1], dtype=float)
        p2 = np.array([x2, y2], dtype=float)
        length = np.linalg.norm(p2 - p1)
        self.u = (p2 - p1) / length if length > 0 else np.array([1.0, 0.0])
        self.n = np.array([-self.u[1], self.u[0]]) # left normal, into the material like v10e in the macros
        self.origin = p1 - self.u * extend
        self.length = length + 2 * extend
        self.width = max(width, 0)
        limit = min(self.length / 2, self.width / 2 if far_radius > 0 else self.width)
        self.wall_radius = np.clip(wall_radius, 0, limit)
        self.far_radius = np.clip(far_radius, 0, limit)

    def bounds(self):
        corners = np.array([self.origin + a * self.length * self.u + b * self.width * self.n
                            for a, b in ((0, 0), (1, 0), (0, 1), (1, 1))])
        low = corners.min(axis=0)
        high = corners.max(axis=0)
        return low[0], low[1], high[0], high[1]

    def mask(self, x, y):
        # local coordinates: along the wall and away from it
        px = x - self.origin[0]
        py = y - self.origin[1]
        along = px * self.u[0] + py * self.u[1]
        away = px * self.n[0] + py * self.n[1]
        inside = (along >= 0) & (along <= self.length) & (away >= 0) & (away <= self.width)
        to_end = np.minimum(along, self.length - along)
        for radius, to_side in ((self.wall_radius, away), (self.far_radius, self.width - away)):
            if radius > 0:
                corner = (to_end < radius) & (to_side < radius)
                inside &= ~(corner & (np.hypot(radius - to_end, radius - to_side) > radius))
        return inside


class RegularPolygon:
    """Regular polygon with its first corner rotation degrees from X+, width is the incircle diameter, corners rounded with radius (the tool radius)."""
    def __init__(self, x, y, corners, width, radius, rotation = 0):
        self.x = x
        self.y = y
        self.corners = corners
        self.radius = radius
        self.rotation = np.deg2rad(rotation)
        self.path_flat = max(0, width / 2 - radius) # the tool center follows a polygon one radius inside the flats

    def bounds(self):
        reach = self.path_flat / np.cos(np.pi / self.corners)
        angles = self.rotation + 2 * np.pi * np.arange(self.corners) / self.corners
        xs = reach * np.cos(angles)
        ys = reach * np.sin(angles)
        return (self.x + xs.min() - self.radius, self.y + ys.min() - self.radius,
                self.x + xs.max() + self.radius, self.y + ys.max() + self.radius)

    def mask(self, x, y):
        # distance to the polygon of the tool center: turn the point into the sector of one flat, then measure
        px = x - self.x
        py = y - self.y
        sector = 2 * np.pi / self.corners
        angle = np.mod(np.arctan2(py, px) - self.rotation, sector) - sector / 2
        distance = np.hypot(px, py)
        along = distance * np.sin(angle)
        normal = distance * np.cos(angle) - self.path_flat
        half_flat = self.path_flat * np.tan(np.pi / self.corners)
        along = along - np.clip(along, -half_flat, half_flat)
        return np.hypot(along, normal) * np.sign(normal) <= self.radius
