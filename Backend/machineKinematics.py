"""
Where the axes of the machine model (Backend/machineModel.py) have to be for a position of the tool on the part, for the
simulation. It works for every arrangement of the axes: with the angles of the rotary axes given, the way from the tool tip
to the workpiece changes linearly with X, Y and Z, so three equations give them.
"""
import copy
from collections import namedtuple

import numpy as np

from Backend.i18n import tr
from Backend.machineModel import AXES, TOOL, WORKPIECE, transform

LINEAR = ("X", "Y", "Z")
TOLERANCE = 1e-3 # mm or degrees an axis may be past its travel

# the machine at one moment. values: axis -> position, transforms: part id -> matrix like MachineModel.transforms,
# placement: from the part coordinates of the program to the view, where the machine stands still and the workpiece
# moves with the table, machine: from the machine to the view (its zero is the workpiece point of the model)
Pose = namedtuple("Pose", ["values", "transforms", "placement", "machine"])


class MachineKinematics:
    """
    problem: why the model can't be used, None if it can. datum: the workpiece zero, measured from the workpiece point of
    the model with all axes at 0
    """
    def __init__(self, model, datum):
        self.model = model = copy.deepcopy(model) # as it is now, the editor can change it in between
        self.problem = None
        self.solutions = {} # (angles, tool length): the equations, they are the same for a whole cycle
        self.tool, self.work = model.carrier(TOOL), model.carrier(WORKPIECE)
        if self.tool is None or self.work is None:
            self.problem = tr("Choose in the machine model which part carries the tool and which one the workpiece")
            return
        # the spindle nose and the workpiece point in machine coordinates with all axes at 0
        self.nose, self.mount = model.mount(self.tool), model.mount(self.work)
        # the workpiece zero on the machine with all axes at 0
        self.zero = self.mount + datum
        if self.equations((0, 0, 0), 0) is None:
            self.problem = tr("X, Y and Z of the machine model have to move the tool against the workpiece, each in "
                              "another direction")

    def set_machine_zero(self, position):
        # the workpiece zero where the spindle nose is at these axis positions: the work offset of the real machine
        transforms = self.transforms((0, 0, 0), position)
        nose, work = transforms[self.tool.id], transforms[self.work.id]
        self.zero = work[:3, :3].T @ (nose[:3, :3] @ self.nose + nose[:3, 3] - work[:3, 3])
        self.solutions.clear() # they are for the zero before

    def transforms(self, angles, position):
        return self.model.transforms({**dict(zip(("A", "B", "C"), angles)), **dict(zip(LINEAR, position))})

    def equations(self, angles, length):
        # (inverse matrix, offset, rotation of the workpiece, direction up the tool on the part), None without a solution
        key = (*angles, length)
        if key not in self.solutions:
            def way(position):
                # from the workpiece zero to the tool tip
                transforms = self.transforms(angles, position)
                tool, work = transforms[self.tool.id], transforms[self.work.id]
                tip = self.nose - (0, 0, length)
                return tool[:3, :3] @ tip + tool[:3, 3] - work[:3, :3] @ self.zero - work[:3, 3]
            offset = way((0, 0, 0))
            matrix = np.column_stack([way(unit) - offset for unit in np.identity(3)])
            if abs(np.linalg.det(matrix)) < 1e-6:
                self.solutions[key] = None
            else:
                transforms = self.transforms(angles, (0, 0, 0))
                rotation = transforms[self.work.id][:3, :3]
                axis = rotation.T @ transforms[self.tool.id][:3, 2]
                self.solutions[key] = np.linalg.inv(matrix), offset, rotation, axis
        return self.solutions[key]

    def machine_zero(self):
        # the axis positions with the spindle nose (tool length 0) on the workpiece zero, like the datums of the machine
        inverse, offset, _, _ = self.equations((0, 0, 0), 0)
        return -inverse @ offset

    def positions(self, points, run):
        # X, Y, Z of the machine for points (n, 3) on the part in a Run of the Timeline, None if it can't get there
        solution = self.equations(run.angles, run.length)
        if solution is None:
            return None
        inverse, offset, rotation, _ = solution
        return (np.asarray(points) @ rotation.T - offset) @ inverse.T

    def can_turn(self, run):
        # whether the rotary axes of the model hold the tool at the part like the program wants it
        solution = self.equations(run.angles, run.length)
        return solution is not None and np.allclose(solution[3], run.axis, atol=1e-6)

    def pose(self, point, run):
        # the Pose with the tool tip at a point of the part, None if the model can't get there
        positions = self.positions([point], run)
        if positions is None:
            return None
        return self.pose_at(run.angles, positions[0])

    def pose_at(self, angles, position):
        transforms = self.transforms(angles, position)
        values = {**dict(zip(LINEAR, map(float, position))), **dict(zip(("A", "B", "C"), angles))}
        to_view = transform(translation=-self.mount) # not from the zero, a new datum moves only the part
        placement = to_view @ transforms[self.work.id] @ transform(translation=self.zero)
        return Pose({axis: values[axis] for axis in AXES if axis in self.model.used_axes()}, transforms, placement, to_view)

    def rest(self):
        # the Pose without a move: above the workpiece zero, Z at the end of its travel
        x, y, _ = self.machine_zero()
        return self.pose_at((0, 0, 0), (x, y, self.model.limits["Z"][1]))

    def past_travel(self, values):
        # the axes whose position (a number or an array of them) is outside of their travel
        used = self.model.used_axes()
        return [axis for axis in AXES if axis in values and axis in used
                and (np.min(values[axis]) < self.model.limits[axis][0] - TOLERANCE
                     or np.max(values[axis]) > self.model.limits[axis][1] + TOLERANCE)]

    def check(self, timeline):
        # (row, reason) of the cycles of a Timeline the machine can't run
        result = []
        for run in timeline.runs:
            first, last = np.searchsorted(timeline.times[:-1], (run.start - 1e-6, run.end - 1e-6))
            points = np.vstack((timeline.starts[first:last], timeline.ends[first:last]))
            if not self.can_turn(run):
                result.append((run.row, tr("the rotary axes of the machine model can't turn like this")))
            elif len(points):
                values = dict(zip(LINEAR, self.positions(points, run).T))
                axes = self.past_travel({**values, **dict(zip(("A", "B", "C"), run.angles))})
                if axes:
                    result.append((run.row, tr("past the travel of {axes}").format(axes=", ".join(axes))))
        return result
