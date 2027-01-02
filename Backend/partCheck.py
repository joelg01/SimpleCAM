import math
from functools import lru_cache

import numpy as np
from manifold3d import CrossSection, Manifold, OpType

from Backend.i18n import tr
from Backend.profilePath import PathError
from Backend.undercut import section_solid


# Finds the cycles that mill into the finished part of a STEP import (the warning in the cycle list). It follows the moves
# of the job (the Timeline of Backend/simulation.py), so the ways of the tool beside and beyond the milled area count too.
# For every height of the moves the part above it is projected along the tool: the middle of the tool has to keep its
# radius away from that area. No Qt here, it runs in the thread of Frontend/cycleTimes.py.

TOUCH = 0.05 # mm the tool may get into the part, in addition to the deviation of its triangles
DEVIATION = 1 / 4000 # of the triangles from the part, as a part of its size (MESH_DEVIATION in stepDrawing.py)
HEIGHT_STEP = 0.05 # mm between the heights at which sloped moves are checked
MAX_PIECES = 400 # of one sloped move
LEVELS = 8 # heights along the rounded edge of a tool, or along a cutter that is wider than its neck
CHUNK = 128 # moves that are compared at once with the edges of the part near them
SAME_PLACE = 1e-3 # part of the smaller volume two imported parts may share and still lie beside each other


def key(cycle, frame):
    # what the place of an imported part depends on
    return (cycle.drawing.part.key, tuple((name, value[1]) for name, value in cycle.params.items()),
            tuple(frame.rotation.ravel().tolist()), tuple(frame.point.tolist()))


def is_part(cycle):
    return cycle.reference and cycle.enabled and cycle.drawing is not None and cycle.drawing.part is not None


class Parts:
    """The finished parts of the STEP imports of a program where they lie on the workpiece, in part coordinates."""
    solids = {} # key(): (Manifold, None if it isn't closed; allowed depth in mm), the last ones used

    def __init__(self, program):
        self.program = program
        self.cycles = program.program_array
        self.frames = program.frames()
        self.rows = [row for row, cycle in enumerate(self.cycles) if is_part(cycle)]

    def solid(self, row):
        # (Manifold, allowed depth), the Manifold is None if the part can't be read or isn't closed
        cycle, frame = self.cycles[row], self.frames[row]
        name = key(cycle, frame)
        found = Parts.solids.get(name)
        if found is None:
            triangles, solid, size = cycle.solid(), None, 0.0
            if triangles is not None:
                corners = triangles[0] @ frame.rotation.T + frame.point
                size = float(np.linalg.norm(np.ptp(corners.reshape(-1, 3), axis=0)))
                try:
                    solid = section_solid(corners)
                except PathError:
                    pass
            found = solid, TOUCH + size * DEVIATION
            while len(Parts.solids) >= 16:
                Parts.solids.pop(next(iter(Parts.solids)), None)
            Parts.solids[name] = found
        return found

    def points(self, row):
        # (n, 3) corners of the triangles of the parts that count for a cycle, None without any
        found = []
        for part in self.rows_for(row):
            triangles = self.cycles[part].solid()
            if triangles is not None:
                found.append(triangles[0].reshape(-1, 3) @ self.frames[part].rotation.T + self.frames[part].point)
        return np.vstack(found) if found else None

    def rows_for(self, row):
        """
        The rows of the imports that count for a cycle, those of its operation: the next one above it, then those further up and then those below
        it, each only if it doesn't lie where one of the others is. So a part that is imported again turned over replaces
        the first one for the cycles below it, and parts beside each other count all.
        """
        operation = self.program.operation(row)
        rows = [r for r in self.rows if r in operation]
        if len(rows) < 2:
            return rows
        ordered = [r for r in reversed(rows) if r <= row] + [r for r in rows if r > row]
        chosen = []
        for candidate in ordered:
            if not any(self.same_place(candidate, other) for other in chosen):
                chosen.append(candidate)
        return chosen

    def same_place(self, a, b):
        a, b = self.solid(a)[0], self.solid(b)[0]
        if a is None or b is None:
            return True
        return (a ^ b).volume() > SAME_PLACE * min(a.volume(), b.volume())


class Obstacle:
    """A part seen along the tool: the areas its middle has to keep away from."""
    def __init__(self, solid, rotation):
        self.solid = solid.transform(np.column_stack((rotation.T, np.zeros(3)))) # Z along the tool
        self.top = self.solid.bounding_box()[5]
        self.edges = lru_cache(maxsize=None)(self.edges)

    def edges(self, low, high):
        # the edges (starts, ends) around the part between two heights, seen along the tool. high None: up to its top
        if low >= self.top:
            return None
        part = self.solid.trim_by_plane((0, 0, 1), low)
        if high is not None:
            part = part.trim_by_plane((0, 0, -1), -high)
        if part.is_empty():
            return None
        polygons = [np.asarray(polygon, dtype=float) for polygon in part.project().to_polygons()]
        if not polygons:
            return None
        return np.vstack(polygons), np.vstack([np.roll(polygon, -1, axis=0) for polygon in polygons])


def sections(run):
    """
    The tool as [(low, high, radius)]: between these heights above its tip it is at least that wide. high None: up to the
    spindle. A cutter wider than its neck can lie under material, any other tool needs everything above it free
    """
    if run.shank < run.radius - 1e-6 or run.taper > 0:
        heights = np.linspace(0, run.cutter, LEVELS + 1).tolist()
        return [(low, high, run.radius - high * run.taper) for low, high in zip(heights, heights[1:])] + [(run.cutter, None, run.shank)]
    if run.corner <= 0:
        return [(0.0, None, run.radius)]
    flat = run.radius - run.corner
    return [(run.corner * (1 - math.cos(angle)), None, flat + run.corner * math.sin(angle)) # closer together near the tip
            for angle in np.linspace(0, math.pi / 2, LEVELS + 1).tolist()]


def split(starts, ends):
    """
    The moves as level pieces: (starts, ends) in XY, their heights and the index of their move. A sloped one is cut into
    short pieces, each at its upper end, and its lower end is a point. Straight up or down only that point counts. The
    heights of sloped moves are rounded up to HEIGHT_STEP: few heights to check, and nothing is found that isn't there
    """
    dz = np.abs(ends[:, 2] - starts[:, 2])
    level = dz < 1e-6
    index = np.arange(len(starts))
    found = [(starts[level, :2], ends[level, :2], np.round(starts[level, 2], 4), index[level])]
    lower = np.where((starts[:, 2] < ends[:, 2])[:, None], starts, ends)[~level]
    sloped = ~level & (np.linalg.norm(ends[:, :2] - starts[:, :2], axis=1) > 1e-6)
    found.append((lower[:, :2], lower[:, :2], np.where(sloped[~level], rounded_up(lower[:, 2]), np.round(lower[:, 2], 4)),
                  index[~level]))
    if sloped.any():
        counts = np.clip(np.ceil(dz[sloped] / HEIGHT_STEP), 1, MAX_PIECES).astype(int)
        which = np.repeat(index[sloped], counts)
        step = np.arange(len(which)) - np.repeat(np.cumsum(counts) - counts, counts)
        count = np.repeat(counts, counts)
        way = ends[which] - starts[which]
        a, b = starts[which] + way * (step / count)[:, None], starts[which] + way * ((step + 1) / count)[:, None]
        found.append((a[:, :2], b[:, :2], rounded_up(np.maximum(a[:, 2], b[:, 2])), which))
    return tuple(np.concatenate(parts) for parts in zip(*found))


def rounded_up(heights):
    return np.round(np.ceil(heights / HEIGHT_STEP - 1e-3) * HEIGHT_STEP, 4)


def point_distances(points, starts, ends):
    # squared distances (points, lines) of points to straight lines
    way = ends - starts
    length = np.maximum(np.einsum("ij,ij->i", way, way), 1e-18)
    offset = points[:, None] - starts[None]
    share = np.clip(np.einsum("ijk,jk->ij", offset, way) / length, 0, 1)
    offset -= share[..., None] * way
    return np.einsum("ijk,ijk->ij", offset, offset)


def side(a, b, p):
    return (b[..., 0] - a[..., 0]) * (p[..., 1] - a[..., 1]) - (b[..., 1] - a[..., 1]) * (p[..., 0] - a[..., 0])


def touched(starts, ends, edges, radius):
    # index of the first move (starts, ends in XY) that comes closer than radius to the area inside the edges, else None
    first, last = edges
    low, high = np.minimum(first, last) - radius, np.maximum(first, last) + radius
    for k in range(0, len(starts), CHUNK):
        a, b = starts[k:k + CHUNK], ends[k:k + CHUNK]
        box_low, box_high = np.minimum(a, b).min(axis=0), np.maximum(a, b).max(axis=0)
        near = np.all((low <= box_high) & (high >= box_low), axis=1)
        hit = np.zeros(len(a), dtype=bool)
        if near.any():
            p, q = first[near], last[near]
            distance = np.minimum(point_distances(a, p, q).min(axis=1), point_distances(b, p, q).min(axis=1))
            distance = np.minimum(distance, point_distances(p, a, b).min(axis=0))
            hit = distance < radius * radius
            a1, b1, p1, q1 = a[:, None], b[:, None], p[None], q[None]
            crossing = (side(a1, b1, p1) * side(a1, b1, q1) < 0) & (side(p1, q1, a1) * side(p1, q1, b1) < 0)
            hit |= crossing.any(axis=1)
        # completely inside: the edges on the right of the start of a move, even-odd like the holes of the area
        x, y = a[:, 0, None], a[:, 1, None]
        spans = (first[None, :, 1] > y) != (last[None, :, 1] > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            meet = first[:, 0] + (y - first[:, 1]) * (last[:, 0] - first[:, 0]) / (last[:, 1] - first[:, 1])
        hit |= np.count_nonzero(spans & (x < meet), axis=1) % 2 == 1
        if hit.any():
            return k + int(np.argmax(hit))
    return None


def first_contact(run, obstacle, allowed, pieces):
    # index of the first move of a run that gets deeper into the part than allowed, None without one
    starts, ends, heights, index = pieces
    found = None
    levels, group = np.unique(heights, return_inverse=True)
    order = np.argsort(group, kind="stable")
    bounds = np.searchsorted(group[order], np.arange(len(levels) + 1))
    for number, height in enumerate(levels.tolist()):
        members = np.sort(order[bounds[number]:bounds[number + 1]])
        if found is not None:
            members = members[index[members] < found] # only what comes before it
        if not len(members):
            continue
        for low, high, radius in sections(run):
            # the ends of the cutter may touch a surface, between its sections there is no gap
            bottom = round(height + low + (allowed if low == 0 or high is None or run.corner > 0 else 0), 4)
            top = None if high is None else round(height + high - (allowed if high >= run.cutter else 0), 4)
            if top is not None and top <= bottom:
                continue
            edges = obstacle.edges(bottom, top)
            if edges is None:
                continue
            hit = touched(starts[members], ends[members], edges, max(radius - allowed, 1e-3)) # at least its middle
            if hit is not None:
                move = int(index[members[hit]])
                found = move if found is None else min(found, move)
    return found


def warnings(program, timeline):
    """
    {row: text} of the cycles that mill into an imported part. timeline: the Timeline of one operation of the program
    """
    parts = Parts(program)
    result = {}
    if not parts.rows:
        return result
    chosen, obstacles = {}, {}
    borders = [*np.searchsorted(timeline.times[:-1], [run.start - 1e-9 for run in timeline.runs]).tolist(), len(timeline.starts)]
    for run, first, last in zip(timeline.runs, borders, borders[1:]):
        if run.row in result:
            continue # another copy of a rotary pattern
        if run.row not in chosen:
            chosen[run.row] = parts.rows_for(run.row)
        starts, ends = timeline.starts[first:last], timeline.ends[first:last]
        pieces = None
        for row in chosen[run.row]:
            solid, allowed = parts.solid(row)
            if solid is None:
                continue
            if pieces is None:
                pieces = split(starts @ run.rotation, ends @ run.rotation)
            place = row, tuple(np.round(run.rotation, 9).ravel().tolist())
            if place not in obstacles:
                obstacles[place] = Obstacle(solid, run.rotation)
            move = first_contact(run, obstacles[place], allowed, pieces)
            if move is not None:
                result[run.row] = text(program, parts, run.row, row, starts[move], ends[move])
                break
    for row in {part for rows in chosen.values() for part in rows}:
        if parts.cycles[row].solid() is not None and parts.solid(row)[0] is None:
            result[row] = tr("The solid of this part isn't closed, so the cycles can't be checked against it.")
    return result


def text(program, parts, row, part_row, start, end):
    name = parts.cycles[part_row].title or parts.cycles[part_row].file_name
    message = tr("The tool cuts into the imported part {part}.").format(part=name)
    if program.rotary_pattern(row) is None: # its copies lie elsewhere
        x, y, z = (round(float(value), 2) + 0.0 for value in parts.frames[row].to_program((start + end) / 2))
        message += " " + tr("The first place is near X{x} Y{y} Z{z}.").format(x=f"{x:g}", y=f"{y:g}", z=f"{z:g}")
    return message
