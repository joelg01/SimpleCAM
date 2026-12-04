"""
Schematic pictures of a cycle for the hint bar (Frontend/CustomElements/sketchView.py draws them).

A sketch is a list of the elements below in its own units, Y (or Z) up, fitted into the view. They show what a
parameter means, not the current values. keys: the parameters an element shows, it is highlighted while one of them
has focus.
"""
from collections import namedtuple

import numpy as np

# kind "stock": material that stays, "cut": material the cycle removes
Area = namedtuple("Area", ["points", "kind", "keys"], defaults=["cut", ()])
# kind "wall": finished wall (red like the views), "edge": outline, "path": dashed (tool center, path),
# "dim": angle or radius (faint like Dim), "axis": dash-dot reference line. arrow: arrowhead at the last point
Line = namedtuple("Line", ["points", "kind", "keys", "arrow"], defaults=["edge", (), False])
# linear dimension from a to b, drawn offset to the left of a → b (negative: to the right)
Dim = namedtuple("Dim", ["a", "b", "keys", "offset"], defaults=[(), 0])
Point = namedtuple("Point", ["p", "keys"], defaults=[()])
# always shown, centered on p, e.g. axis names
Text = namedtuple("Text", ["p", "text"])


def arc(cx, cy, r, start_deg, end_deg, n = 24):
    angles = np.deg2rad(np.linspace(start_deg, end_deg, n))
    return [(cx + r * np.cos(a), cy + r * np.sin(a)) for a in angles]


def circle(cx, cy, r):
    return arc(cx, cy, r, 0, 360, 48)


def rounded_rect(x0, y0, x1, y1, r, corners = (True, True, True, True)):
    # corners: rounded or not, counterclockwise from (x0, y0)
    points = []
    for (x, y, start), rounded in zip(((x0, y0, 180), (x1, y0, 270), (x1, y1, 0), (x0, y1, 90)), corners):
        if not rounded:
            points.append((x, y))
            continue
        cx = x + r if x == x0 else x - r
        cy = y + r if y == y0 else y - r
        points += arc(cx, cy, r, start, start + 90, 8)
    return points


def polygon(cx, cy, corners, incircle_diameter, rotation_deg):
    r = incircle_diameter / 2 / np.cos(np.pi / corners)
    return [(cx + r * np.cos(np.deg2rad(rotation_deg) + 2 * np.pi * i / corners),
             cy + r * np.sin(np.deg2rad(rotation_deg) + 2 * np.pi * i / corners)) for i in range(corners)]


def angle(cx, cy, r, start_deg, end_deg, keys):
    # angle dimension: an arc with an arrow at end_deg
    return Line(arc(cx, cy, r, start_deg, end_deg), "dim", keys, True)


def radius(cx, cy, r, direction_deg, keys):
    a = np.deg2rad(direction_deg)
    return Line([(cx, cy), (cx + r * np.cos(a), cy + r * np.sin(a))], "dim", keys, True)


def side_view(kind):
    """
    Section through the part (X right, Z up) for Z and Stock in Z. The cycle works in a region an earlier cut has
    already lowered, so Z (from the zero) and Stock in Z (from Z up to the material) differ.
    kind: "pocket" a closed pocket, "drill" a hole, "step" material removed up to the edge, "stem" a ring around a stem
    """
    top, floor, bottom = -8, -20, -30

    def box(x0, x1):
        return [(x0, top), (x0, floor), (x1, floor), (x1, top)]

    middle = 50 # x of the Stock in Z dimension, inside the cut
    if kind == "drill":
        cuts = [[(45, top), (45, floor), (50, floor - 4), (55, floor), (55, top)]]
        walls = [[(45, top), (45, floor)], [(55, floor), (55, top)]]
    elif kind == "step":
        cuts = [box(45, 80)]
        walls = [[(45, top), (45, floor), (80, floor)]]
    elif kind == "stem":
        cuts = [box(28, 42), box(54, 68)]
        walls = [[(28, floor), (42, floor), (42, top)], [(54, top), (54, floor), (68, floor)]]
        middle = 61
    else:
        cuts = [box(35, 65)]
        walls = [box(35, 65)]
    stock = [(0, bottom), (80, bottom), (80, top), (20, top), (20, 0), (0, 0)]
    elements = [Area(stock, "stock")] + [Area(cut, "cut", ("STOCK_Z",)) for cut in cuts]
    elements += [Line([(-4, 0), (92, 0)], "axis"), Text((5, 7), "Z0")]
    elements += [Line(wall, "wall", ("Z",)) for wall in walls]
    elements += [Dim((86, 0), (86, floor), ("Z",)),
                 Dim((middle, floor), (middle, top), ("STOCK_Z",))]
    return elements


def start_end(start, end):
    # the points Start and End and the direction between them
    return [Line([start, end], "path", ("X_START", "Y_START", "X_END", "Y_END"), True),
            Point(start, ("X_START", "Y_START")), Point(end, ("X_END", "Y_END"))]


def stock_rect(x0, y0, x1, y1):
    return Area([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], "stock")


def motif(x, y, keys = ()):
    # one copy of the repeated cycle in a pattern
    return Area(circle(x, y, 4), "cut", keys)
