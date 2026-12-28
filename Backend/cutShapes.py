import numpy as np


# The area a cycle removes, in program coordinates (Y not flipped).
# bounds() is (x_min, y_min, x_max, y_max). outline() is a list of closed polygons (arrays of x, y), a polygon inside
# another one is a hole, an empty list means the shape has no area. pieces() are the shapes that are solid on their own.


TOLERANCE = 0.01 # largest distance between a curve and its polygon
MAX_CIRCLE_POINTS = 360


def arc(center, radius, start, end):
    # points of a counter-clockwise arc, from the start to the end angle in radians. A single point for radius 0
    if radius <= 0:
        return np.array([center], dtype=float)
    sweep = end - start
    step = max(2 * np.arccos(max(1 - TOLERANCE / radius, 0)), 2 * np.pi / MAX_CIRCLE_POINTS)
    angles = np.linspace(start, end, max(int(np.ceil(sweep / step)), 1) + 1)
    return np.asarray(center, dtype=float) + radius * np.column_stack((np.cos(angles), np.sin(angles)))


def circle(center, radius):
    return arc(center, radius, 0, 2 * np.pi)[:-1] # the last point would repeat the first


def floor_plane(p1, p2, floor):
    """
    (unit normal, offset) of a floor that runs straight from floor[0] at the point p1 to floor[1] at p2 and is level
    across that direction: the solid above it is n · p >= offset. None for a flat floor (that of the Cut)
    """
    direction = np.asarray(p2, dtype=float) - p1
    if floor is None or floor[0] == floor[1] or not np.any(direction):
        return None
    slope = (floor[1] - floor[0]) / (direction @ direction) * direction
    normal = np.array([-slope[0], -slope[1], 1.0])
    length = np.linalg.norm(normal)
    return normal / length, (floor[0] - slope @ np.asarray(p1, dtype=float)) / length


class Union:
    """Several shapes that are cut together, the copies of a pattern."""
    def __init__(self, shapes):
        self.shapes = shapes

    def bounds(self):
        bounds = np.array([shape.bounds() for shape in self.shapes])
        return bounds[:, 0].min(), bounds[:, 1].min(), bounds[:, 2].max(), bounds[:, 3].max()

    def pieces(self):
        return [piece for shape in self.shapes for piece in shape.pieces()]


class Disk:
    """Circle, or a ring if inner_radius is set (a stem stays standing inside it)."""
    def __init__(self, x, y, radius, inner_radius = 0):
        self.x = x
        self.y = y
        self.radius = radius
        self.inner_radius = inner_radius

    def bounds(self):
        return self.x - self.radius, self.y - self.radius, self.x + self.radius, self.y + self.radius

    def pieces(self):
        return [self]

    def outline(self):
        if self.radius <= 0 or self.inner_radius >= self.radius:
            return []
        polygons = [circle((self.x, self.y), self.radius)]
        if self.inner_radius > 0:
            polygons.append(circle((self.x, self.y), self.inner_radius))
        return polygons


class Capsule:
    """
    Everything within radius of the line from point 1 to point 2: the path of a tool along a slot. floor: (z1, z2) of a
    floor that runs straight from z1 at point 1 to z2 at point 2, None for the flat floor of the Cut
    """
    def __init__(self, x1, y1, x2, y2, radius, floor = None):
        self.p1 = np.array([x1, y1], dtype=float)
        self.p2 = np.array([x2, y2], dtype=float)
        self.radius = radius
        self.floor = floor

    def floor_plane(self):
        return floor_plane(self.p1, self.p2, self.floor)

    def bounds(self):
        low = np.minimum(self.p1, self.p2) - self.radius
        high = np.maximum(self.p1, self.p2) + self.radius
        return low[0], low[1], high[0], high[1]

    def pieces(self):
        return [self]

    def outline(self):
        if self.radius <= 0:
            return []
        dx, dy = self.p2 - self.p1
        if dx == 0 and dy == 0:
            return [circle(self.p1, self.radius)]
        angle = np.arctan2(dy, dx)
        return [np.vstack((arc(self.p2, self.radius, angle - np.pi / 2, angle + np.pi / 2),
                           arc(self.p1, self.radius, angle + np.pi / 2, angle + 3 * np.pi / 2)))]


class RoundedRect:
    """
    Rectangle with the side wall from point 1 to point 2, extending width to the left of that direction.
    wall_radius rounds the two corners on the wall, far_radius the two on the opposite side (0: open side, square).
    extend lengthens the wall on both ends. floor: (z1, z2) of a floor that slopes from point 1 to point 2, None: flat
    """
    def __init__(self, x1, y1, x2, y2, width, wall_radius, far_radius = 0, extend = 0, floor = None):
        p1 = np.array([x1, y1], dtype=float)
        p2 = np.array([x2, y2], dtype=float)
        self.ends = p1, p2
        self.floor = floor
        length = np.linalg.norm(p2 - p1)
        self.u = (p2 - p1) / length if length > 0 else np.array([1.0, 0.0])
        self.n = np.array([-self.u[1], self.u[0]]) # left normal, into the material like v10e in cycleMoves
        self.origin = p1 - self.u * extend
        self.length = length + 2 * extend
        self.width = max(width, 0)
        limit = min(self.length / 2, self.width / 2 if far_radius > 0 else self.width)
        self.wall_radius = np.clip(wall_radius, 0, limit)
        self.far_radius = np.clip(far_radius, 0, limit)

    def floor_plane(self):
        return floor_plane(*self.ends, self.floor)

    def bounds(self):
        corners = np.array([self.origin + a * self.length * self.u + b * self.width * self.n
                            for a, b in ((0, 0), (1, 0), (0, 1), (1, 1))])
        low = corners.min(axis=0)
        high = corners.max(axis=0)
        return low[0], low[1], high[0], high[1]

    def pieces(self):
        return [self]

    def outline(self):
        if self.length <= 0 or self.width <= 0:
            return []
        # local coordinates: along the wall and away from it, the corners counter-clockwise
        length, width, wall, far = self.length, self.width, self.wall_radius, self.far_radius
        local = np.vstack((arc((length - wall, wall), wall, -np.pi / 2, 0),
                           arc((length - far, width - far), far, 0, np.pi / 2),
                           arc((far, width - far), far, np.pi / 2, np.pi),
                           arc((wall, wall), wall, np.pi, 3 * np.pi / 2)))
        return [self.origin + local[:, 0, np.newaxis] * self.u + local[:, 1, np.newaxis] * self.n]


class RegularPolygon:
    """Regular polygon with its first corner rotation degrees from X+, width is the incircle diameter, corners rounded with radius (at least the tool radius)."""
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

    def pieces(self):
        return [self]

    def outline(self):
        if self.path_flat <= 0:
            return [circle((self.x, self.y), self.radius)] if self.radius > 0 else []
        # around every corner of the tool center's polygon the tool leaves an arc, from flat to flat
        reach = self.path_flat / np.cos(np.pi / self.corners)
        sector = 2 * np.pi / self.corners
        arcs = []
        for index in range(int(self.corners)):
            angle = self.rotation + index * sector
            corner = (self.x + reach * np.cos(angle), self.y + reach * np.sin(angle))
            arcs.append(arc(corner, self.radius, angle - sector / 2, angle + sector / 2))
        return [np.vstack(arcs)]


class Polygons:
    """Any area given by its closed polygons (a polygon inside another one is a hole), e.g. the band of a profile."""
    def __init__(self, polygons):
        self.polygons = [np.asarray(polygon, dtype=float) for polygon in polygons]

    def bounds(self):
        points = np.vstack(self.polygons)
        low = points.min(axis=0)
        high = points.max(axis=0)
        return low[0], low[1], high[0], high[1]

    def pieces(self):
        return [self]

    def outline(self):
        return self.polygons
