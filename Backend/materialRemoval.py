"""
The material the tool has removed at a time of the simulation. Every direction the program mills from has a height map: a
grid of points across the tool axis with the height of the surface at each one, which every move of the Timeline lowers
where the tool passes. The part is what all of them leave standing: a point is gone as soon as one map has cut it. That
works because the rotary axes only turn between the cycles, a move never changes the direction.
"""
import math
import time
from bisect import bisect_right

import numpy as np

MAX_DIRECTIONS = 8 # the 3D view needs a texture per direction
POINTS_PER_RADIUS = 30 # grid points over the radius of the smallest tool, so that round walls look round
MAX_POINTS = 500_000 # of a grid, a large stock gets a coarser one
MAX_POINTS_TOTAL = 1_500_000 # of all grids together
MIN_POINTS = 150_000 # a small stock with a large tool still gets this fine
CORNER_STEPS = 12 # positions of a tool with a corner radius on a ramp that are tried per point
CHECKPOINTS = 40 # stored surfaces over the program, going back starts from the one before
SURFACE = 1e-3 # mm, a point this little above a surface still lies on it


def directions(timeline):
    # the rotations of the height maps (their Z is up the tool) and per run the index of its map. Runs that are only
    # turned around the tool share one
    rotations, indices = [], []
    for run in timeline.runs:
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

    def sweep(self, start, end, radius, corner):
        # lowers the surface to the tool tip along a straight move. At each point the tool covers on the way its lowest
        # height counts: on a ramp that is at the last moment it covers the point going down, the first going up
        cover = self.cover(start, end, radius, corner)
        if cover is None:
            return
        j0, j1, i0, i1, distance, height = cover
        area = self.heights[j0:j1, i0:i1]
        np.minimum(area, np.maximum(height, self.bottom).astype(np.float32) if np.ndim(height) else height, out=area,
                   where=distance <= radius * radius)
        self.stored = None
        self.changed = [min(self.changed[0], j0), max(self.changed[1], j1)] if self.changed else [j0, j1]

    def block_limits(self, low, high):
        # (enter, leave): the heights at which the line up the tool through each point enters and leaves the stock block
        # (low, high in part coordinates), leave <= enter where it misses it. The map starts full up to its top
        # everywhere, also beside the block of a turned direction; standing() is only asked inside the block
        x, y = self.xs[None, :].astype(float), self.ys[:, None].astype(float)
        enter = np.full(self.heights.shape, -np.inf)
        leave = np.full(self.heights.shape, np.inf)
        for axis in range(3):
            along = self.rotation[axis, 0] * x + self.rotation[axis, 1] * y # where the line is at height 0
            step = self.rotation[axis, 2]
            if abs(step) < 1e-12:
                leave = np.where((along < low[axis]) | (along > high[axis]), -np.inf, leave)
            else:
                a, b = (low[axis] - along) / step, (high[axis] - along) / step
                enter, leave = np.maximum(enter, np.minimum(a, b)), np.minimum(leave, np.maximum(a, b))
        return enter, leave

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
        return height + corner - np.sqrt(corner * corner - outer * outer)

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
    The stock block cut by the moves, maps: one HeightMap per direction. go_to() sets how far the moves have run, work()
    calculates towards it for a limited time.
    """
    def __init__(self, timeline, stock):
        self.timeline = timeline
        self.low = np.array([stock.x_min, stock.y_min, stock.z_bottom], dtype=float)
        self.high = np.array([stock.x_min + stock.x_size, stock.y_min + stock.y_size, stock.z_top], dtype=float)
        corners = np.array([[(self.low, self.high)[k >> axis & 1][axis] for axis in range(3)] for k in range(8)])
        rotations, self.run_maps = directions(timeline)
        most = min(MAX_POINTS, MAX_POINTS_TOTAL // len(rotations))
        self.maps = []
        for index, rotation in enumerate(rotations):
            radius = min(run.radius for run, used in zip(timeline.runs, self.run_maps) if used == index)
            self.maps.append(HeightMap(rotation, corners, radius, most))
        self.run_segments = [0, *np.searchsorted(timeline.times[:-1], [run.start for run in timeline.runs[1:]]).tolist()]
        # the segments in the coordinates of the map of their run
        self.starts, self.ends = timeline.starts.copy(), timeline.ends.copy()
        for first, last, index in zip(self.run_segments, [*self.run_segments[1:], len(self.starts)], self.run_maps):
            for points in (self.starts, self.ends):
                points[first:last] = points[first:last] @ rotations[index]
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

    def work(self, seconds):
        # cuts towards the target for about this time, True if it got there
        stop = time.perf_counter() + seconds
        while self.done < self.target:
            run = self.run_of(self.done)
            tool, height_map = self.timeline.runs[run], self.maps[self.run_maps[run]]
            height_map.sweep(self.starts[self.done].tolist(), self.ends[self.done].tolist(), tool.radius, tool.corner)
            self.done += 1
            if self.done % self.spacing == 0 and self.done not in self.checkpoints:
                self.checkpoints[self.done] = self.stored_maps()
            if time.perf_counter() > stop:
                return False
        if not self.tip_cut:
            if self.target < len(self.starts):
                run = self.run_of(self.target)
                tool, height_map = self.timeline.runs[run], self.maps[self.run_maps[run]]
                height_map.sweep(self.starts[self.target].tolist(), (self.tip @ height_map.rotation).tolist(), tool.radius,
                                 tool.corner)
            self.tip_cut = True
        return True

    def standing(self, points):
        # which points (n, 3) inside the block are still there
        return np.all([height_map.standing(points) for height_map in self.maps], axis=0)

    def ray_hit(self, origin, direction):
        # distance along a ray to the part, None if it passes it
        with np.errstate(divide="ignore", invalid="ignore"):
            a, b = (self.low - origin) / direction, (self.high - origin) / direction
        near = max(np.nanmax(np.minimum(a, b)), 0.0)
        far = np.nanmin(np.maximum(a, b))
        if near > far:
            return None
        distances = np.linspace(near, far, 2 * max(max(height_map.heights.shape) for height_map in self.maps))
        hit = self.standing(origin + distances[:, None] * direction)
        return float(distances[np.argmax(hit)]) if hit.any() else None
