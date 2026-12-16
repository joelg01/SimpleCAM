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
# moves with the table (the identity with all axes at 0), machine: from the machine to the view
Pose = namedtuple("Pose", ["values", "transforms", "placement", "machine"])


class MachineKinematics:
    """
    problem: why the model can't be used, None if it can. stock: the block of the program, its underside lies with the
    middle on the workpiece point of the model
    """
    def __init__(self, model, stock):
        self.model = model = copy.deepcopy(model) # as it is now, the editor can change it in between
        self.problem = None
        self.solutions = {} # (angles, tool length): the equations, they are the same for a whole cycle
        self.tool, self.work = model.carrier(TOOL), model.carrier(WORKPIECE)
        if self.tool is None or self.work is None:
            self.problem = tr("Choose in the machine model which part carries the tool and which one the workpiece")
            return
        # the workpiece zero on the machine with all axes at 0
        self.zero = np.array(self.work.mount)
        if stock is not None:
            self.zero = self.zero - (stock.x_min + stock.x_size / 2, stock.y_min + stock.y_size / 2, stock.z_bottom)
        if self.equations((0, 0, 0), 0) is None:
            self.problem = tr("X, Y and Z of the machine model have to move the tool against the workpiece, each in "
                              "another direction")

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
                tip = np.array(self.tool.mount) - (0, 0, length)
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
        transforms = self.transforms(run.angles, positions[0])
        values = {**dict(zip(LINEAR, positions[0].tolist())), **dict(zip(("A", "B", "C"), run.angles))}
        to_zero = transform(translation=-self.zero)
        placement = to_zero @ transforms[self.work.id] @ transform(translation=self.zero)
        return Pose({axis: values[axis] for axis in AXES if axis in self.model.used_axes()}, transforms, placement, to_zero)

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
