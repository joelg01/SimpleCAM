"""
Collisions in the simulation, calculated once for the whole program (the player shows them while it plays):
- the tool against the material: travel moves into the material, and the shank where a cycle cuts deeper than the cutting
  edges reach. The stock is cut along the moves like in the 3D view (MaterialRemoval), so material that is gone doesn't count.
- the parts of the machine model against each other, against the tool and against the stock block, along the moves and
  while the rotary axes turn between the cycles. Parts that are attached to each other touch on purpose and are not
  checked against each other, neither are parts that can't move against each other (nothing has an axis between them).
Both work without Qt; the app runs them in a process of their own (Backend/collisionWorker.py) with moves() of the
Timeline.
"""
import itertools
import os
from collections import namedtuple

import numpy as np

from Backend.i18n import tr
from Backend import materialRemoval
from Backend.materialRemoval import MaterialRemoval
from Backend.simulation import TRAVEL
from Backend.stlFile import StlError, read_stl

try:
    import fcl # python-fcl, for the meshes of the machine model
except ImportError: # without it only the tool is checked against the material
    fcl = None

EDGE = 0.01 # mm the tool may graze a wall it has cut itself (the grid and float rounding)
TOLERANCE = 0.02 # mm of material above the tool that don't count
STEP = 1.0 # mm the machine moves between two poses that are checked
TURN_STEP = 2.0 # degrees a rotary axis turns between two poses that are checked
RETRACT_BELOW_MAX = 5.0 # mm, Rotate_Axes turns the axes at Z max minus this (retract_below_max of Rotary.cfg)
TOOL_SIDES = 24 # of the cylinder that stands for the tool
CHUNK = 20_000 # moves the compiled check does in one call
CONFIRM_COLUMNS = 60 # points of the grid that are looked at along the tool, to see if another direction has cut them
CONFIRM_STEPS = 40 # heights per point
TOOL_ID, STOCK_ID = "tool", "stock" # the ids of the tool and the stock among the parts

# a collision: from start to end in s (the same for one moment), the row of the cycle, the text, and the ids of the parts
# (part ids of the model, TOOL_ID or STOCK_ID), to draw them red
Collision = namedtuple("Collision", ["start", "end", "row", "text", "parts"])

# what the checks need of a Timeline, small enough to send to another process
Moves = namedtuple("Moves", ["runs", "times", "kinds", "starts", "ends", "shapes"])

_triangles = {} # (path, time of the file): the triangles of an STL, read once


def moves(timeline):
    return Moves(timeline.runs, timeline.times, timeline.kinds, timeline.starts, timeline.ends, timeline.shapes)


def merged(events, gap = 1e-6):
    # (start, end, row, text, parts) sorted, one Collision for each run of events with the same text that follow on each other
    result = []
    for start, end, row, text, parts in sorted(events, key=lambda event: (event[3], event[0])):
        last = result[-1] if result else None
        if last is not None and last.text == text and last.row == row and start <= last.end + gap:
            result[-1] = last._replace(end=max(last.end, end))
        else:
            result.append(Collision(start, end, row, text, parts))
    return sorted(result, key=lambda collision: collision.start)


############################### the tool against the material

def tool_collisions(timeline, stock, stopped = lambda: False):
    # the Collisions of the tool with the material, None if stopped
    removal = MaterialRemoval(timeline, stock)
    limits = [height_map.block_limits(stock) for height_map in removal.maps]
    events = []
    travel = np.asarray(timeline.kinds) == TRAVEL
    found = np.zeros(len(travel), dtype=np.int8) # per move what the compiled check found
    texts = {1: tr("Travel move into the material"),
             2: tr("The shank of the tool touches the material, the cut is deeper than the cutter length")}

    def add(segment, row, kind):
        events.append((float(timeline.times[segment]), float(timeline.times[segment + 1]), row, texts[kind], (TOOL_ID,)))

    for number, (run, first) in enumerate(zip(timeline.runs, removal.run_segments)):
        last = removal.run_segments[number + 1] if number + 1 < len(timeline.runs) else len(timeline.kinds)
        index = removal.run_maps[number]
        if index is None:
            continue # shows its finished shape, its moves aren't checked
        height_map, limit = removal.maps[index], limits[index]
        shank = run.cutter < run.length and run.shank > EDGE # the tool has a shank above the cutting edges

        alone = len(removal.maps) == 1 and not removal.shaped # nothing else cuts the stock

        def there(found):
            # whether material over the tool is really there: inside the stock (limits), and not cut by another direction
            if found is None:
                return False
            if alone:
                return True
            xs, ys, bottoms, tops = found
            pick = np.argsort(bottoms - tops)[:CONFIRM_COLUMNS] # the highest material first
            heights = bottoms[pick, None] + (tops - bottoms)[pick, None] * np.linspace(0.0, 1.0, CONFIRM_STEPS)
            points = np.stack(np.broadcast_arrays(xs[pick, None], ys[pick, None], heights), axis=-1).reshape(-1, 3)
            return bool(removal.standing(points @ height_map.rotation.T, segment).any())

        segment = first
        while segment < last:
            if stopped():
                return None
            if materialRemoval.kernels is not None:
                # with other directions it stops at each move where something was found, there() looks at those
                begin, stop = segment, min(segment + CHUNK, last)
                segment = materialRemoval.kernels.check_moves(
                    height_map.heights, height_map.xs, height_map.ys, height_map.bottom, height_map.top, removal.starts,
                    removal.ends, travel, begin, stop, run.radius, run.corner, shank, run.shank, run.cutter,
                    run.taper, EDGE, TOLERANCE,
                    *limit, not alone, found)
                if alone:
                    for index in np.nonzero(found[begin:segment])[0]:
                        add(begin + int(index), run.row, int(found[begin + index]))
                if segment == stop:
                    continue
            start, end = removal.starts[segment].tolist(), removal.ends[segment].tolist()
            if travel[segment] and there(height_map.material_over(
                    start, end, run.radius - EDGE, run.corner, TOLERANCE, limits=limit)):
                add(segment, run.row, 1)
            elif shank and there(height_map.material_over(start, end, run.shank - EDGE, 0.0, run.cutter + TOLERANCE,
                                                          first=True, limits=limit)):
                add(segment, run.row, 2)
            height_map.sweep(start, end, run.radius, run.corner, run.shank, run.cutter, run.taper)
            segment += 1
    return merged(events)


############################### the machine against itself

def available():
    return fcl is not None


def stl_triangles(path):
    key = (path, os.stat(path).st_mtime_ns)
    if key not in _triangles:
        _triangles[key] = read_stl(path)
    return _triangles[key]


def cylinder_triangles(bottom, top, radius):
    # a closed cylinder along Z of the machine
    angles = np.linspace(0, 2 * np.pi, TOOL_SIDES + 1)
    ring = np.column_stack((np.cos(angles), np.sin(angles), np.zeros_like(angles))) * radius
    low, high = ring + bottom, ring + top
    triangles = []
    for k in range(TOOL_SIDES):
        triangles += [(low[k], low[k + 1], high[k]), (low[k + 1], high[k + 1], high[k]),
                      (bottom, low[k + 1], low[k]), (top, high[k], high[k + 1])]
    return np.array(triangles, dtype=float)


class Body:
    """A thing that can collide: its triangles in machine coordinates with all axes at 0, carried by a part of the model"""
    def __init__(self, id, name, triangles, carrier):
        self.id, self.name, self.carrier = id, name, carrier
        points = triangles.reshape(-1, 3)
        self.center = (points.min(axis=0) + points.max(axis=0)) / 2
        self.half = (points.max(axis=0) - points.min(axis=0)) / 2
        model = fcl.BVHModel()
        model.beginModel(len(points), len(triangles))
        model.addSubModel(points, np.arange(len(points)).reshape(-1, 3))
        model.endModel()
        self.object = fcl.CollisionObject(model, fcl.Transform())

    def place(self, matrix):
        self.object.setTransform(fcl.Transform(matrix[:3, :3], matrix[:3, 3]))


class MachineCheck:
    """
    The collisions of the machine model in the moves of a Timeline. kinematics: a MachineKinematics without problem, for
    the stock of the simulation (its own one: the check runs in its own process)
    """
    def __init__(self, kinematics, stock):
        self.kinematics = kinematics
        model = kinematics.model
        self.model = model
        self.bodies = {}
        self.errors = [] # names of the parts whose files can't be read, they aren't checked
        for part in model.parts:
            try:
                triangles = stl_triangles(model.stl_path(part))
            except (OSError, StlError):
                self.errors.append(part.name)
                continue
            placement = model.placement(part)
            self.bodies[part.id] = Body(part.id, part.name, triangles @ placement[:3, :3].T + placement[:3, 3], part.id)
        if stock is not None:
            self.bodies[STOCK_ID] = Body(STOCK_ID, tr("the stock"), stock.surface()[0] + kinematics.zero, kinematics.work.id)
        self.tools = {} # (length, radius): the Body of such a tool
        self.pairs = self.checked_pairs()

    def carrier(self, id):
        # the part that carries the tool or the stock, the part itself for a part
        return {TOOL_ID: self.kinematics.tool.id, STOCK_ID: self.kinematics.work.id}.get(id, id)

    def chain(self, id):
        # the part ids from a body up to the machine frame, the body itself first
        part = self.model.get(self.carrier(id))
        return [id] * (id in (TOOL_ID, STOCK_ID)) + [part.id] + [other.id for other in self.model.ancestors(part)]

    def moves_against(self, a, b):
        # whether an axis lies between them: the parts below their common part up to them have one
        chain_a, chain_b = self.chain(a), self.chain(b)
        common = next((id for id in chain_a if id in chain_b), None)
        between = chain_a[:chain_a.index(common)] + chain_b[:chain_b.index(common)] if common is not None else chain_a + chain_b
        return any(self.model.get(id).axis for id in between if id not in (TOOL_ID, STOCK_ID))

    def attached(self, a, b):
        # one carries the other directly
        def parent(id):
            return self.carrier(id) if id in (TOOL_ID, STOCK_ID) else self.model.get(id).parent
        return parent(a) == b or parent(b) == a

    def checked_pairs(self):
        ids = list(self.bodies) + [TOOL_ID]
        return [(a, b) for a, b in itertools.combinations(ids, 2)
                if {a, b} != {TOOL_ID, STOCK_ID} # the tool cuts the stock, tool_collisions checks it
                and not self.attached(a, b) and self.moves_against(a, b)]

    def tool(self, run):
        # the tool as a cylinder from its tip to the spindle nose, carried by the part with the tool
        key = (run.length, max(run.radius, run.shank))
        if key not in self.tools:
            nose = self.kinematics.nose
            radius = key[1]
            # its tip a little shorter: where it touches the stock the cut begins, the material check sees that
            triangles = cylinder_triangles(nose - (0, 0, max(run.length - EDGE, 0)), nose, radius)
            self.tools[key] = Body(TOOL_ID, tr("the tool"), triangles, self.kinematics.tool.id)
        return self.tools[key]

    def name(self, id):
        return tr("the tool") if id == TOOL_ID else self.bodies[id].name

    def text(self, a, b, turning = False):
        if b == TOOL_ID or a == STOCK_ID: # the tool first, the stock last
            a, b = b, a
        text = (tr("{first} collides with {second} while the rotary axes turn") if turning else
                tr("{first} collides with {second}")).format(first=self.name(a), second=self.name(b))
        return text[:1].upper() + text[1:] # "the tool ..." begins the sentence

    def collisions(self, timeline, stopped = lambda: False):
        # the Collisions in the moves of a Timeline, None if stopped
        events = []
        kinematics = self.kinematics
        angles, position = (0.0, 0.0, 0.0), None # at the end of the run before: the program starts with all axes at 0
        for number, run in enumerate(timeline.runs):
            if stopped():
                return None
            first, last = np.searchsorted(timeline.times[:-1], (run.start - 1e-6, run.end - 1e-6))
            if last <= first or not kinematics.can_turn(run):
                angles, position = run.angles, None
                continue # nothing to move, or another error says it already
            # the moves as a line through the ends of their segments, in machine coordinates
            points = np.empty((2 * (last - first), 3))
            points[0::2], points[1::2] = timeline.starts[first:last], timeline.ends[first:last]
            times = np.empty(2 * (last - first))
            times[0::2], times[1::2] = timeline.times[first:last], timeline.times[first + 1:last + 1]
            positions = kinematics.positions(points, run)
            if positions is None:
                angles, position = run.angles, None
                continue
            turn = self.turn(angles, position if position is not None else positions[0], run.angles)
            if turn:
                events += self.check_poses(run, turn, [run.start] * len(turn))
            length = np.concatenate(([0.0], np.cumsum(np.linalg.norm(np.diff(positions, axis=0), axis=1))))
            at = np.unique(np.concatenate((np.arange(0.0, length[-1], STEP), [length[-1]])))
            samples = np.column_stack([np.interp(at, length, positions[:, axis]) for axis in range(3)])
            sample_times = np.interp(at, length, times)
            events += self.check_moves(run, samples, sample_times, stopped)
            if stopped():
                return None
            angles, position = run.angles, positions[-1]
        return merged(events)

    def turn(self, old_angles, position, angles):
        # the poses (angles, position) while Rotate_Axes turns the axes before a run: up to Z max, then A, B and C one
        # after the other where X and Y are (where the run before ended, else above the start of the run)
        if np.allclose(old_angles, angles):
            return []
        position = np.array([position[0], position[1], self.model.limits["Z"][1] - RETRACT_BELOW_MAX])
        poses, current = [], list(old_angles)
        for axis in range(3):
            if abs(angles[axis] - current[axis]) < 1e-9:
                continue
            steps = max(int(np.ceil(abs(angles[axis] - current[axis]) / TURN_STEP)), 1)
            begin = current[axis]
            for k in range(1, steps + 1):
                current[axis] = begin + (angles[axis] - begin) * k / steps
                poses.append((tuple(current), position))
        return poses

    def check_poses(self, run, poses, times):
        # single poses (angles, machine position), e.g. while the axes turn
        events = []
        tool = self.tool(run)
        for (angles, position), time in zip(poses, times):
            transforms = self.kinematics.transforms(angles, position)
            for body in [*self.bodies.values(), tool]:
                body.place(transforms[body.carrier])
            for a, b in self.pairs:
                body_a, body_b = (tool if a == TOOL_ID else self.bodies[a]), (tool if b == TOOL_ID else self.bodies[b])
                if fcl.collide(body_a.object, body_b.object, fcl.CollisionRequest(), fcl.CollisionResult()):
                    events.append((time, time, run.row, self.text(a, b, turning=True), (a, b)))
        return events

    def check_moves(self, run, samples, times, stopped):
        # poses along the moves of one run: the angles stay, so the rotation of every part stays and its position changes
        # linearly with X, Y and Z. That gives the boxes of all poses at once, only those that overlap are checked exactly
        kinematics = self.kinematics
        base = kinematics.transforms(run.angles, (0.0, 0.0, 0.0))
        units = [kinematics.transforms(run.angles, unit) for unit in np.identity(3)]
        tool = self.tool(run)
        bodies = {**self.bodies, TOOL_ID: tool}
        rotations, translations, centers, halves = {}, {}, {}, {}
        for id, body in bodies.items():
            carrier = body.carrier
            rotation = base[carrier][:3, :3]
            jacobian = np.column_stack([unit[carrier][:3, 3] - base[carrier][:3, 3] for unit in units])
            rotations[id] = rotation
            translations[id] = base[carrier][:3, 3] + samples @ jacobian.T
            centers[id] = rotation @ body.center + translations[id]
            halves[id] = np.abs(rotation) @ body.half
        events = []
        for a, b in self.pairs:
            if stopped():
                return events
            close = np.flatnonzero(np.all(np.abs(centers[a] - centers[b]) <= halves[a] + halves[b], axis=1))
            hits = []
            for index in close.tolist():
                for id in (a, b):
                    bodies[id].object.setTransform(fcl.Transform(rotations[id], translations[id][index]))
                if fcl.collide(bodies[a].object, bodies[b].object, fcl.CollisionRequest(), fcl.CollisionResult()):
                    hits.append(index)
            text = self.text(a, b)
            for group in np.split(np.array(hits), np.flatnonzero(np.diff(hits) > 1) + 1) if hits else []:
                events.append((float(times[group[0]]), float(times[group[-1]]), run.row, text, (a, b)))
        return events


def machine_collisions(kinematics, stock, timeline, stopped = lambda: False):
    # the Collisions of the machine model, None if stopped
    return MachineCheck(kinematics, stock).collisions(timeline, stopped)
