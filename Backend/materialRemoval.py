"""
The material the tool has removed at a time of the simulation, as a height map: a grid of points over the stock with the
height of the surface at each one, which every move of the Timeline lowers where the tool passes. A height map only knows
one direction, so it works for programs that mill from above (supported()), not with the table or the head tilted.
"""
import math
import time
from bisect import bisect_right

import numpy as np

POINTS_PER_RADIUS = 30 # grid points over the radius of the smallest tool, so that round walls look round
MAX_POINTS = 500_000 # of the grid, a large stock gets a coarser one
MIN_POINTS = 150_000 # a small stock with a large tool still gets this fine
CORNER_STEPS = 12 # positions of a tool with a corner radius on a ramp that are tried per point
CHECKPOINTS = 40 # stored surfaces over the program, going back starts from the one before


def supported(timeline):
    # whether all cycles mill from above, turned around Z (C axis) or not
    return bool(timeline.runs) and all(run.axis[2] > 1 - 1e-9 for run in timeline.runs)


class MaterialRemoval:
    """
    heights: (ny, nx) surface over the points xs, ys of the stock block, at least its bottom (cut through).
    go_to() sets how far the moves have run, work() calculates towards it for a limited time.
    """
    def __init__(self, timeline, stock):
        self.timeline = timeline
        self.stock = stock
        self.top, self.bottom = float(stock.z_top), float(stock.z_bottom)
        area = stock.x_size * stock.y_size
        cell = min(run.radius for run in timeline.runs) / POINTS_PER_RADIUS
        cell = min(max(cell, math.sqrt(area / MAX_POINTS)), math.sqrt(area / MIN_POINTS))
        self.xs = np.linspace(stock.x_min, stock.x_min + stock.x_size, max(round(stock.x_size / cell), 1) + 1, dtype=np.float32)
        self.ys = np.linspace(stock.y_min, stock.y_min + stock.y_size, max(round(stock.y_size / cell), 1) + 1, dtype=np.float32)
        self.heights = np.full((len(self.ys), len(self.xs)), self.top, dtype=np.float32)
        # per segment the tool that runs it
        counts = np.searchsorted(timeline.times[:-1], [run.start for run in timeline.runs[1:]], side="left")
        self.run_segments = [0, *counts.tolist()] # first segment of each run
        self.done = 0 # segments that are cut completely
        self.target = 0 # the running segment, all before it have to be cut
        self.tip = None # where the tool is on it
        self.tip_cut = False # the part of the running segment up to the tip is cut
        self.spacing = max(math.ceil(len(timeline.kinds) / CHECKPOINTS), 1)
        self.checkpoints = {0: self.heights.copy()}
        self.changed = [0, len(self.ys)] # rows of the grid changed since take_changed()

    def go_to(self, state):
        # the moves as far as a State of the timeline
        back = state.segment < self.done or (state.segment == self.done and self.tip_behind(state.part))
        if back or (self.tip_cut and state.segment < self.target):
            first = max(index for index in self.checkpoints if index <= state.segment)
            self.heights[:] = self.checkpoints[first]
            self.done = first
            self.changed = [0, len(self.ys)]
        self.target, self.tip, self.tip_cut = state.segment, np.array(state.part), False

    def tip_behind(self, part):
        # whether the tool went back on the running segment after it was cut further
        if not self.tip_cut or self.target != self.done:
            return False
        start = self.timeline.starts[self.done]
        return math.dist(start, part) < math.dist(start, self.tip) - 1e-9

    def finished(self):
        return self.done >= self.target and self.tip_cut

    def work(self, seconds):
        # cuts towards the target for about this time, True if it got there
        starts, ends = self.timeline.starts, self.timeline.ends
        stop = time.perf_counter() + seconds
        run = bisect_right(self.run_segments, self.done) - 1
        while self.done < self.target:
            while run + 1 < len(self.run_segments) and self.run_segments[run + 1] <= self.done:
                run += 1
            tool = self.timeline.runs[run]
            self.sweep(starts[self.done].tolist(), ends[self.done].tolist(), tool.radius, tool.corner)
            self.done += 1
            if self.done % self.spacing == 0 and self.done not in self.checkpoints:
                self.checkpoints[self.done] = self.heights.copy()
            if time.perf_counter() > stop:
                return False
        if not self.tip_cut:
            if self.target < len(starts):
                tool = self.timeline.runs[bisect_right(self.run_segments, self.target) - 1]
                self.sweep(starts[self.target].tolist(), self.tip.tolist(), tool.radius, tool.corner)
            self.tip_cut = True
        return True

    def sweep(self, start, end, radius, corner):
        # lowers the surface to the tool tip along a straight move. At each point the tool covers on the way its lowest
        # height counts: on a ramp that is at the last moment it covers the point going down, the first going up
        (x0, y0, z0), (x1, y1, z1) = start, end
        if min(z0, z1) >= self.top:
            return
        xs, ys = self.xs, self.ys
        i0, i1 = np.searchsorted(xs, (min(x0, x1) - radius, max(x0, x1) + radius)).tolist()
        j0, j1 = np.searchsorted(ys, (min(y0, y1) - radius, max(y0, y1) + radius)).tolist()
        if i0 >= i1 or j0 >= j1:
            return # beside the stock
        area = self.heights[j0:j1, i0:i1]
        low = max(min(z0, z1), self.bottom)
        if area.max() <= low:
            return # nothing left there
        x = xs[i0:i1] - x0
        y = (ys[j0:j1] - y0)[:, None]
        dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
        square = dx * dx + dy * dy
        if square < 1e-12: # straight up or down
            distance = x * x + y * y
            height = low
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
                first, last = np.maximum(along - reach, 0), np.minimum(along + reach, 1)
                if corner > 0:
                    # the rounded edge is lowest somewhere in between
                    height = np.min([self.rounded(z0 + dz * t, (x - t * dx) ** 2 + (y - t * dy) ** 2, radius, corner)
                                     for t in (first + (last - first) * k / CORNER_STEPS for k in range(CORNER_STEPS + 1))],
                                    axis=0)
                else:
                    height = z0 + dz * (last if dz < 0 else first)
        if corner > 0 and (square < 1e-12 or abs(dz) < 1e-9):
            height = self.rounded(height, distance, radius, corner)
        np.minimum(area, np.maximum(height, self.bottom).astype(np.float32) if np.ndim(height) else height, out=area,
                   where=distance <= radius * radius)
        self.changed = [min(self.changed[0], j0), max(self.changed[1], j1)] if self.changed else [j0, j1]

    @staticmethod
    def rounded(height, distance, radius, corner):
        # height of the tool over a point at a (squared) distance from its center, with the rounded edge
        outer = np.clip(np.sqrt(distance) - (radius - corner), 0, corner)
        return height + corner - np.sqrt(corner * corner - outer * outer)

    def take_changed(self):
        # the rows (first, after the last) changed since the last call, None if there are none
        changed, self.changed = self.changed, None
        return changed

    def ray_hit(self, origin, direction):
        # distance along a ray to the surface, None if it passes the stock
        stock = self.stock
        low = np.array([stock.x_min, stock.y_min, self.bottom])
        high = np.array([stock.x_min + stock.x_size, stock.y_min + stock.y_size, self.top])
        with np.errstate(divide="ignore", invalid="ignore"):
            a, b = (low - origin) / direction, (high - origin) / direction
        near = max(np.nanmax(np.minimum(a, b)), 0.0)
        far = np.nanmin(np.maximum(a, b))
        if near > far:
            return None
        distances = np.linspace(near, far, 2 * max(self.heights.shape))
        points = origin + distances[:, None] * direction
        columns = np.clip(np.rint((points[:, 0] - low[0]) / stock.x_size * (len(self.xs) - 1)).astype(int), 0, len(self.xs) - 1)
        rows = np.clip(np.rint((points[:, 1] - low[1]) / stock.y_size * (len(self.ys) - 1)).astype(int), 0, len(self.ys) - 1)
        heights = self.heights[rows, columns]
        hit = (points[:, 2] <= heights + 1e-6) & (heights > self.bottom)
        return float(distances[np.argmax(hit)]) if hit.any() else None
