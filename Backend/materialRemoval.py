"""
The material the tool has removed at a time of the simulation. Every direction the program mills from has a height map: a
grid of points across the tool axis with the height of the surface at each one, which every move of the Timeline lowers
where the tool passes. The part is what all of them leave standing: a point is gone as soon as one map has cut it. That
works because the rotary axes only turn between the cycles, a move never changes the direction.
The runs of a large rotary pattern in many directions (Timeline.shapes) have no map: each one takes its finished shape out of
the stock solid when it starts, which the 3D view draws instead of the plain stock.
"""
import math
import sys
import time
from bisect import bisect_left, bisect_right

import numpy as np
from manifold3d import Manifold, OpType

from Backend.solid import finished_solid, inside_cut, stock_solid

MAX_DIRECTIONS = 8 # the 3D view needs a texture per direction
POINTS_PER_RADIUS = 30 # grid points over the radius of the smallest tool, so that round walls look round
MAX_POINTS = 500_000 # of a grid, a large stock gets a coarser one
MAX_POINTS_TOTAL = 1_500_000 # of all grids together
MIN_POINTS = 150_000 # a small stock with a large tool still gets this fine
UNDER_TOLERANCE = 1e-3 # mm, material this much over the cutting edges is still cut
CORNER_STEPS = 12 # positions of a tool with a corner radius on a ramp that are tried per point, also in stockKernels.py
CHECKPOINTS = 40 # stored surfaces over the program, going back starts from the one before
WORK_POINTS = 1_000_000 # grid points the compiled code looks at before work() looks at the time, about a millisecond
SURFACE = 1e-3 # mm, a point this little above a surface still lies on it


kernels = None # Backend/stockKernels.py, the inner loops as machine code (much faster), None: numpy does them


def load_kernels():
    # takes a moment (the first time ever some seconds, to compile them), so the app does it in a thread. Without Numba,
    # or where it doesn't work, numpy goes on with the same results
    global kernels
    try:
        from Backend import stockKernels
        kernels = stockKernels
    except Exception as error: # besides the import anything can go wrong in the compiler
        print(f"Numba isn't used, the simulation cuts slower: {error}", file=sys.stderr)


def shapes_of(timeline):
    # Timeline.shapes, also of the smaller copy of a Timeline the collision check gets
    return getattr(timeline, "shapes", None) or {}


def directions(timeline):
    # the rotations of the height maps (their Z is up the tool) and per run the index of its map, None for a run that
    # shows its finished shape. Runs that are only turned around the tool share one
    rotations, indices = [], []
    shapes = shapes_of(timeline)
    for number, run in enumerate(timeline.runs):
        if number in shapes:
            indices.append(None)
            continue
        for index, rotation in enumerate(rotations):
            if rotation[:, 2] @ run.axis > 1 - 1e-9:
                break
        else:
            index = len(rotations)
            rotations.append(np.eye(3) if run.axis[2] > 1 - 1e-9 else run.rotation)
        indices.append(index)
    return rotations, indices


def supported(timeline):
    # whether the removal can be simulated
    return bool(timeline.runs) and len(directions(timeline)[0]) <= MAX_DIRECTIONS


class HeightMap:
    """
    The surface seen along one tool direction. rotation: from the coordinates of the map to the part, its Z is up the tool.
    heights: (ny, nx) over the points xs, ys, from the highest corner of the stock block (nothing cut) down to its lowest
    """
    def __init__(self, rotation, corners, radius, max_points):
        self.rotation = rotation
        corners = corners @ rotation
        (x0, y0, self.bottom), (x1, y1, self.top) = corners.min(axis=0).tolist(), corners.max(axis=0).tolist()
        area = (x1 - x0) * (y1 - y0)
        cell = min(max(radius / POINTS_PER_RADIUS, math.sqrt(area / max_points)), math.sqrt(area / MIN_POINTS))
        self.xs = np.linspace(x0, x1, max(round((x1 - x0) / cell), 1) + 1, dtype=np.float32)
        self.ys = np.linspace(y0, y1, max(round((y1 - y0) / cell), 1) + 1, dtype=np.float32)
        self.heights = np.full((len(self.ys), len(self.xs)), self.top, dtype=np.float32)
        self.changed = [0, len(self.ys)] # rows changed since take_changed(), None without any
        self.uncut = self.stored = self.heights.copy() # stored: the last copy, None if the heights changed since

    def untouched(self):
        # nothing cut yet since the start, or after going back to it
        return self.stored is not None and self.stored is self.uncut

    def stored_heights(self):
        # a copy of the surface, the same one as long as nothing is cut
        if self.stored is None:
            self.stored = self.heights.copy()
        return self.stored

    def restore(self, heights):
        if self.stored is not heights:
            self.heights[:] = heights
            self.stored = heights
            self.changed = [0, len(self.ys)]

    def sweep(self, start, end, radius, corner, neck, cutter, taper):
        # lowers the surface to the tool tip along a straight move. At each point the tool covers on the way its lowest
        # height counts: on a ramp that is at the last moment it covers the point going down, the first going up
        cover = self.cover(start, end, radius, corner)
        if cover is None:
            return
        j0, j1, i0, i1, distance, height = cover
        area = self.heights[j0:j1, i0:i1]
        where = distance <= radius * radius
        if neck < radius:
            # a slitting, T-slot or dovetail cutter: beside its neck only what the cutting edges reach, the material above
            # them stays (what is cut under it isn't seen from above). taper: how much the radius shrinks per mm of height
            edge = cutter if taper <= 0 else np.minimum(cutter, (radius - np.sqrt(distance)) / taper)
            where &= (distance <= neck * neck) | (area <= max(start[2], end[2]) + edge + UNDER_TOLERANCE)
        np.minimum(area, np.maximum(height, self.bottom).astype(np.float32) if np.ndim(height) else height, out=area,
                   where=where)
        self.stored = None
        self.changed = [min(self.changed[0], j0), max(self.changed[1], j1)] if self.changed else [j0, j1]

    def sweep_moves(self, starts, ends, first, last, tool):
        # sweep() with the tool of a Run for the moves first to last - 1 of the arrays or only some of them, returns the next
        # move
        cutter = tool.radius, tool.corner, tool.shank, tool.cutter, tool.taper
        if kernels is None:
            self.sweep(starts[first].tolist(), ends[first].tolist(), *cutter)
            return first + 1
        following, j0, j1 = kernels.sweep_moves(self.heights, self.xs, self.ys, self.bottom, self.top, starts, ends, first,
                                                last, *cutter, WORK_POINTS)
        if j1:
            self.stored = None
            self.changed = [min(self.changed[0], j0), max(self.changed[1], j1)] if self.changed else [j0, j1]
        return following

    def take_out(self, cut, frame, bounds):
        """
        Lowers the surface where the finished shape of a cut in a frame (from its floor out along its tool) reaches it:
        each column down to where its line leaves the shape. What the shape removes under the surface (seen along this
        map it is an undercut) stays, the drawn stock solid and standing() have it. bounds: (low, high) of the shape in
        the part, to find the columns
        """
        corners = np.array([[(bounds[0], bounds[1])[k >> axis & 1][axis] for axis in range(3)] for k in range(8)]) @ self.rotation
        i0, i1 = np.searchsorted(self.xs, (corners[:, 0].min(), corners[:, 0].max())).tolist()
        j0, j1 = np.searchsorted(self.ys, (corners[:, 1].min(), corners[:, 1].max())).tolist()
        i0, j0, i1, j1 = max(i0 - 1, 0), max(j0 - 1, 0), min(i1 + 1, len(self.xs)), min(j1 + 1, len(self.ys))
        if i0 >= i1 or j0 >= j1:
            return
        # each column is the line origin + t * direction in the coordinates of the cut, t the height in this map
        to_cut = frame.rotation.T @ self.rotation
        x, y = np.meshgrid(self.xs[i0:i1].astype(float), self.ys[j0:j1].astype(float))
        origins = np.column_stack((x.ravel(), y.ravel(), np.zeros(x.size))) @ to_cut.T - frame.rotation.T @ frame.point
        direction = to_cut[:, 2]
        area = self.heights[j0:j1, i0:i1]
        heights = area.ravel().astype(float)
        new = heights.copy()
        for piece in cut.shape.pieces():
            polygons = [np.asarray(polygon, dtype=float) for polygon in piece.outline()]
            if not polygons:
                continue
            # where the line is above the floor: one range of t
            low, high = np.full(len(origins), -np.inf), np.full(len(origins), np.inf)
            plane = piece.floor_plane() if hasattr(piece, "floor_plane") else None
            limits = [(np.array([0.0, 0.0, 1.0]), cut.z)] + ([] if plane is None else [(plane[0], plane[1])])
            for normal, offset in limits: # normal . p >= offset
                rate, start = normal @ direction, origins @ normal
                if abs(rate) < 1e-12:
                    low[start < offset - 1e-9] = np.inf # never above it
                elif rate > 0:
                    low = np.maximum(low, (offset - start) / rate)
                else:
                    high = np.minimum(high, (offset - start) / rate)
            # where it is inside the outline: between pairs of crossings with its edges (even-odd)
            flat = math.hypot(direction[0], direction[1])
            if flat < 1e-9: # along the tool of the cut: inside everywhere or nowhere
                inside = np.zeros(len(origins), dtype=bool)
                for polygon in polygons:
                    x1, y1 = polygon[:, 0], polygon[:, 1]
                    x2, y2 = np.roll(x1, -1), np.roll(y1, -1)
                    px, py = origins[:, 0, None], origins[:, 1, None]
                    spans = (y1 > py) != (y2 > py)
                    with np.errstate(divide="ignore", invalid="ignore"):
                        meet = x1 + (py - y1) * (x2 - x1) / (y2 - y1)
                    inside ^= (np.count_nonzero(spans & (px < meet), axis=1) % 2).astype(bool)
                pairs = [(np.where(inside, -np.inf, np.inf), np.where(inside, np.inf, -np.inf))]
            else:
                crossings = []
                for polygon in polygons:
                    a, e = polygon, np.roll(polygon, -1, axis=0) - polygon
                    denominator = direction[0] * e[:, 1] - direction[1] * e[:, 0]
                    rx, ry = a[None, :, 0] - origins[:, 0, None], a[None, :, 1] - origins[:, 1, None]
                    with np.errstate(divide="ignore", invalid="ignore"):
                        t = (rx * e[:, 1] - ry * e[:, 0]) / denominator
                        along = (rx * direction[1] - ry * direction[0]) / denominator
                    crossings.append(np.where((np.abs(denominator) > 1e-12) & (along >= 0) & (along < 1), t, np.inf))
                crossings = np.sort(np.hstack(crossings), axis=1)
                count = int(np.isfinite(crossings).sum(axis=1).max(initial=0))
                pairs = [(crossings[:, k], crossings[:, k + 1]) for k in range(0, count - 1, 2)]
            for first, last in pairs:
                first, last = np.maximum(first, low), np.minimum(last, high)
                # the range reaches the surface from below: the column is cut down to where it starts
                reaches = (first < heights - SURFACE) & (last >= heights - SURFACE) & (first <= last)
                new = np.where(reaches, np.minimum(new, np.maximum(first, self.bottom)), new)
        if (new < heights).any():
            area[:] = new.reshape(area.shape).astype(np.float32)
            self.stored = None
            self.changed = [min(self.changed[0], j0), max(self.changed[1], j1)] if self.changed else [j0, j1]

    def block_limits(self, stock):
        # (enter, leave): the heights at which the line up the tool through each point enters and leaves the Stock,
        # leave <= enter where it misses it. The map starts full up to its top everywhere, also beside the stock;
        # standing() is only asked inside it
        x, y = self.xs[None, :].astype(float), self.ys[:, None].astype(float)
        origins = self.rotation[:, 0] * x[..., None] + self.rotation[:, 1] * y[..., None] # where the line is at height 0
        return tuple(np.ascontiguousarray(limit) for limit in stock.line_limits(origins, self.rotation[:, 2]))

    def material_over(self, start, end, radius, corner, lift, first = False, limits = None):
        # the points within the radius of a straight move where material reaches above the tool tip + lift, as
        # (xs, ys, bottoms, tops) in map coordinates: from where the material above that height begins up to its top.
        # None if there is none. The height of the tip over a point is its lowest while the tool covers it, first: the
        # one when the tool reaches it (for the shank: the cutting edges below it have cut the point only from then on).
        # limits: block_limits(), only the material inside the block counts
        cover = self.cover(start, end, radius, corner, first, lift)
        if cover is None:
            return None
        j0, j1, i0, i1, distance, height = cover
        tops = self.heights[j0:j1, i0:i1]
        bottoms = np.broadcast_to(np.asarray(height, dtype=float) + lift, tops.shape)
        if limits is not None:
            enter, leave = (limit[j0:j1, i0:i1] for limit in limits)
            tops = np.minimum(tops, leave)
            bottoms = np.maximum(bottoms, enter)
        rows, columns = np.nonzero((distance <= radius * radius) & (tops > bottoms))
        if not len(rows):
            return None
        return (self.xs[i0 + columns], self.ys[j0 + rows], bottoms[rows, columns], tops[rows, columns])

    def cover(self, start, end, radius, corner, first = False, lift = 0.0):
        # (j0, j1, i0, i1, distance, height): the area of the grid around a move, the squared distance of each point from
        # the path of the tool center and the height of the tip over it. None if nothing is left there above the tip + lift
        (x0, y0, z0), (x1, y1, z1) = start, end
        if min(z0, z1) + lift >= self.top:
            return None
        xs, ys = self.xs, self.ys
        i0, i1 = np.searchsorted(xs, (min(x0, x1) - radius, max(x0, x1) + radius)).tolist()
        j0, j1 = np.searchsorted(ys, (min(y0, y1) - radius, max(y0, y1) + radius)).tolist()
        if i0 >= i1 or j0 >= j1:
            return None # beside the stock
        low = max(min(z0, z1), self.bottom)
        if self.heights[j0:j1, i0:i1].max() <= low + lift:
            return None # nothing left there
        x = xs[i0:i1] - x0
        y = (ys[j0:j1] - y0)[:, None]
        dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
        square = dx * dx + dy * dy
        if square < 1e-12: # straight up or down
            distance = x * x + y * y
            height = z0 if first else low
        else:
            along = (x * dx + y * dy) / square
            nearest = np.clip(along, 0, 1)
            distance = (x - nearest * dx) ** 2 + (y - nearest * dy) ** 2 # squared, to the path of the tool center
            if abs(dz) < 1e-9:
                height = low
            else:
                # the part of the move during which the tool covers the point
                across = (x * dy - y * dx) ** 2 / square
                reach = np.sqrt(np.maximum(radius * radius - across, 0) / square)
                first_t, last_t = np.maximum(along - reach, 0), np.minimum(along + reach, 1)
                if first:
                    height = z0 + dz * first_t
                elif corner > 0:
                    # the rounded edge is lowest somewhere in between
                    height = np.min([self.rounded(z0 + dz * t, (x - t * dx) ** 2 + (y - t * dy) ** 2, radius, corner)
                                     for t in (first_t + (last_t - first_t) * k / CORNER_STEPS
                                               for k in range(CORNER_STEPS + 1))], axis=0)
                else:
                    height = z0 + dz * (last_t if dz < 0 else first_t)
        if corner > 0 and not first and (square < 1e-12 or abs(dz) < 1e-9):
            height = self.rounded(height, distance, radius, corner)
        return j0, j1, i0, i1, distance, height

    @staticmethod
    def rounded(height, distance, radius, corner):
        # height of the tool over a point at a (squared) distance from its center, with the rounded edge
        outer = np.clip(np.sqrt(distance) - (radius - corner), 0, corner)
        return height + corner - np.sqrt(np.maximum(corner * corner - outer * outer, 0)) # rounding can make it negative

    def take_changed(self):
        # the rows (first, after the last) changed since the last call, None if there are none
        changed, self.changed = self.changed, None
        return changed

    def standing(self, points):
        # which points (n, 3) of the part this map hasn't cut
        points = points @ self.rotation
        columns, rows = (np.clip(np.rint((points[:, axis] - line[0]) / (line[-1] - line[0]) * (len(line) - 1)), 0, len(line) - 1)
                         .astype(int) for axis, line in enumerate((self.xs, self.ys)))
        heights = self.heights[rows, columns]
        return (points[:, 2] <= heights + SURFACE) & (heights > self.bottom)


class MaterialRemoval:
    """
    The stock cut by the moves, maps: one HeightMap per direction. go_to() sets how far the moves have run, work()
    calculates towards it for a limited time.
    """
    def __init__(self, timeline, stock):
        self.timeline = timeline
        self.stock = stock
        self.low, self.high = stock.low(), stock.high()
        corners = np.array([[(self.low, self.high)[k >> axis & 1][axis] for axis in range(3)] for k in range(8)])
        rotations, self.run_maps = directions(timeline)
        most = min(MAX_POINTS, MAX_POINTS_TOTAL // max(len(rotations), 1))
        self.maps = []
        for index, rotation in enumerate(rotations):
            radius = min(run.radius for run, used in zip(timeline.runs, self.run_maps) if used == index)
            self.maps.append(HeightMap(rotation, corners, radius, most))
        self.run_segments = [0, *np.searchsorted(timeline.times[:-1], [run.start for run in timeline.runs[1:]]).tolist()]
        # the segments in the coordinates of the map of their run
        self.starts, self.ends = timeline.starts.copy(), timeline.ends.copy()
        for first, last, index in zip(self.run_segments, [*self.run_segments[1:], len(self.starts)], self.run_maps):
            if index is None:
                continue
            for points in (self.starts, self.ends):
                points[first:last] = points[first:last] @ rotations[index]
        # the runs that show their finished shape, in the order they start, and the stock without the first k of them
        self.shapes = shapes_of(timeline)
        self.shaped = sorted(self.shapes)
        self.shaped_starts = [self.run_segments[number] for number in self.shaped]
        self.solids = [None] # built when they are first needed (surface)
        self.applied = 0 # finished shapes taken out of the maps, of the runs starting before the segment done
        self.bounds = {} # index in shaped: (low, high) of its solid
        self.surfaces = {} # number of shapes taken out: (triangles, normals)
        self.done = 0 # segments that are cut completely
        self.target = 0 # the running segment, all before it have to be cut
        self.tip = None # where the tool is on it
        self.tip_cut = False # the part of the running segment up to the tip is cut
        self.spacing = max(math.ceil(len(timeline.kinds) / CHECKPOINTS), 1)
        self.checkpoints = {0: self.stored_maps()}

    def stored_maps(self):
        # only the maps cut since the last checkpoint are copied, so more directions hardly need more memory
        return [height_map.stored_heights() for height_map in self.maps]

    def go_to(self, state):
        # the moves as far as a State of the timeline
        back = state.segment < self.done or (state.segment == self.done and self.tip_behind(state.part))
        if back or (self.tip_cut and state.segment < self.target):
            self.done = max(index for index in self.checkpoints if index <= state.segment)
            for height_map, heights in zip(self.maps, self.checkpoints[self.done]):
                height_map.restore(heights)
            self.applied = bisect_left(self.shaped_starts, self.done)
        self.target, self.tip, self.tip_cut = state.segment, np.array(state.part), False

    def tip_behind(self, part):
        # whether the tool went back on the running segment after it was cut further
        if not self.tip_cut or self.target != self.done or self.done >= len(self.timeline.starts):
            return False
        start = self.timeline.starts[self.done]
        return math.dist(start, part) < math.dist(start, self.tip) - 1e-9

    def finished(self):
        return self.done >= self.target and self.tip_cut

    def run_of(self, segment):
        return bisect_right(self.run_segments, segment) - 1

    def shapes_started(self, segment = None):
        # how many of the finished shapes are taken out at a segment (the running one by default): those of the runs
        # that have started
        return bisect_right(self.shaped_starts, self.target if segment is None else segment)

    def surface(self):
        # (triangles (n, 3, 3), normals (n, 3, 3)) of the outside of the stock without the finished shapes started so
        # far, and the number of them, which says when it changes
        count = self.shapes_started()
        if count not in self.surfaces:
            if count == 0:
                self.surfaces[0] = self.stock.surface()
            else:
                self.surfaces = {key: value for key, value in self.surfaces.items() if key == 0} # only a few are kept
                self.surfaces[count] = self.solid_surface(count)
        return (*self.surfaces[count], count)

    def apply_shapes(self, segment):
        # takes the finished shapes of the runs that start at or before a segment out of the maps, so that their
        # surface doesn't show inside them
        while self.applied < len(self.shaped) and self.shaped_starts[self.applied] <= segment:
            shape = self.shapes[self.shaped[self.applied]]
            if shape is not None:
                if self.applied not in self.bounds:
                    solid = finished_solid(*shape, self.stock)
                    box = solid.bounding_box() if solid is not None else None
                    self.bounds[self.applied] = None if box is None else (np.array(box[:3]), np.array(box[3:]))
                if self.bounds[self.applied] is not None:
                    for height_map in self.maps:
                        height_map.take_out(*shape, self.bounds[self.applied])
            self.applied += 1

    def solid(self, count):
        # the Manifold of the stock without the first count finished shapes, each one made from the one before
        if self.solids[0] is None:
            self.solids[0] = stock_solid(self.stock).as_original()
        while len(self.solids) <= count:
            shape = self.shapes[self.shaped[len(self.solids) - 1]]
            cut = None if shape is None else finished_solid(*shape, self.stock)
            self.solids.append(self.solids[-1] if cut is None else
                               Manifold.batch_boolean([self.solids[-1], cut], OpType.Subtract))
        return self.solids[count]

    def solid_surface(self, count):
        # the triangles of solid(count) with their normals: flat, except the round side of a cylinder stock
        mesh = self.solid(count).to_mesh()
        triangles = np.asarray(mesh.vert_properties)[:, :3][np.asarray(mesh.tri_verts)]
        normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
        corners = np.repeat(normals[:, None], 3, axis=1)
        if self.stock.axis() is not None:
            axis, (a, b), center, radii = self.stock.ellipse()
            stock_id = self.solids[0].original_id()
            from_stock = np.zeros(len(triangles), dtype=bool)
            for first, last, original in zip(mesh.run_index[:-1], mesh.run_index[1:], mesh.run_original_id):
                from_stock[first // 3:last // 3] = original == stock_id
            side = from_stock & (np.abs(normals[:, axis]) < 0.5)
            round_normals = np.zeros((side.sum(), 3, 3))
            points = triangles[side]
            round_normals[..., a] = (points[..., a] - center[0]) / radii[0] ** 2 # the gradient of the ellipse
            round_normals[..., b] = (points[..., b] - center[1]) / radii[1] ** 2
            corners[side] = round_normals / np.maximum(np.linalg.norm(round_normals, axis=2, keepdims=True), 1e-12)
        return triangles, corners

    def work(self, seconds):
        # cuts towards the target for about this time, True if it got there
        stop = time.perf_counter() + seconds
        while self.done < self.target:
            self.apply_shapes(self.done)
            run = self.run_of(self.done)
            if self.run_maps[run] is None: # a finished shape, its moves don't cut
                self.done = min(self.run_segments[run + 1] if run + 1 < len(self.run_segments) else len(self.starts),
                                self.target)
                continue
            tool, height_map = self.timeline.runs[run], self.maps[self.run_maps[run]]
            last = min(self.run_segments[run + 1] if run + 1 < len(self.run_segments) else len(self.starts), self.target,
                       (self.done // self.spacing + 1) * self.spacing)
            self.done = height_map.sweep_moves(self.starts, self.ends, self.done, last, tool)
            if self.done % self.spacing == 0 and self.done not in self.checkpoints:
                self.checkpoints[self.done] = self.stored_maps()
            if time.perf_counter() > stop:
                return False
        if not self.tip_cut:
            self.apply_shapes(self.target)
            if self.target < len(self.starts) and self.run_maps[self.run_of(self.target)] is not None:
                run = self.run_of(self.target)
                tool, height_map = self.timeline.runs[run], self.maps[self.run_maps[run]]
                height_map.sweep_moves(self.starts[self.target:self.target + 1], (self.tip @ height_map.rotation)[None], 0, 1,
                                       tool)
            self.tip_cut = True
        return True

    def standing(self, points, segment = None):
        # which points (n, 3) are still there, with the finished shapes started at a segment (the running one by default)
        points = np.asarray(points, dtype=float)
        standing = self.stock.inside(points)
        for height_map in self.maps:
            standing &= height_map.standing(points)
        for number in self.shaped[:self.shapes_started(segment)]:
            if self.shapes[number] is not None:
                standing &= ~inside_cut(points, *self.shapes[number])
        return standing

    def ray_hit(self, origin, direction):
        # distance along a ray to the part, None if it passes it
        with np.errstate(divide="ignore", invalid="ignore"):
            a, b = (self.low - origin) / direction, (self.high - origin) / direction
        near = max(np.nanmax(np.minimum(a, b)), 0.0)
        far = np.nanmin(np.maximum(a, b))
        if near > far:
            return None
        steps = max((max(height_map.heights.shape) for height_map in self.maps), default=500)
        distances = np.linspace(near, far, 2 * steps)
        hit = self.standing(origin + distances[:, None] * direction)
        return float(distances[np.argmax(hit)]) if hit.any() else None
