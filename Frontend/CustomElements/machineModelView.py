import numpy as np
from OpenGL import GL
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
import pyqtgraph.opengl as gl

from Backend.machineModel import DIRECTIONS, ROTARY, TOOL, WORKPIECE, rotation_about
from Frontend.colors import AXIS_COLORS, Colors, rgb
from Frontend.CustomElements.machineParts import MachineParts
from Frontend.CustomElements.view3D import View3D

CLICK_DISTANCE = 4 # px the mouse may move between press and release of a click
ARC_ANGLE = 270 # degrees of the arrow around a rotary axis
WORKPIECE_COLOR = (0.65, 0.1, 0.75, 1.0) # of the cross where the workpiece is mounted
MOUNT_SIZE = 0.04 # of the whole machine, half the size of such a cross


class MachineModelView(View3D):
    """The parts of a MachineModel at axis values, the selected one orange with an arrow along or around its axis."""
    partClicked = Signal(int) # id of the part

    def __init__(self, model):
        super().__init__()
        self.set_grid_visible(False) # its planes would run through the machine, the marker at the zero stays
        self.model = model
        self.values = {} # axis: value shown
        self.selected = None
        self.parts = MachineParts(self, model)
        self.file_errors = self.parts.errors # part id: why its file can't be shown
        self.press = None
        self.fitted = False # the page fits the camera to the first parts and after an import
        self.arrow = gl.GLLinePlotItem(width=3, mode="lines", glOptions={GL.GL_DEPTH_TEST: False, GL.GL_BLEND: False})
        self.arrow.setDepthValue(9) # drawn over the parts
        self.arrow.hide()
        self.addItem(self.arrow)
        self.mounts = gl.GLLinePlotItem(width=3, mode="lines", glOptions={GL.GL_DEPTH_TEST: False, GL.GL_BLEND: False})
        self.mounts.setDepthValue(9)
        self.mounts.hide()
        self.addItem(self.mounts)

    def load_parts(self):
        self.parts.load()
        self.refresh()

    def recolor(self):
        super().recolor()
        self.refresh()

    def refresh(self):
        transforms = self.model.transforms(self.values)
        self.parts.show(transforms, selected=self.selected)
        self.show_arrow(transforms)
        self.show_mounts(transforms)
        self.update()

    def fit(self):
        corners = self.parts.corners()
        if corners is not None:
            self.show_axes(self.fit_points(corners))
            self.fitted = True

    def show_mounts(self, transforms):
        # a cross where the tool and the workpiece are mounted
        corners = self.parts.corners()
        size = MOUNT_SIZE * float(np.linalg.norm(np.ptp(corners, axis=0))) if corners is not None else 10.0
        points, colors = [], []
        for kind, color in ((TOOL, (*rgb(Colors.tool), 1.0)), (WORKPIECE, WORKPIECE_COLOR)):
            part = self.model.carrier(kind)
            if part is not None:
                cross = np.kron(np.identity(3), [[size], [-size]]) + self.model.mount(part)
                points.append(cross @ transforms[part.id][:3, :3].T + transforms[part.id][:3, 3])
                colors += [color] * len(cross)
        if points:
            self.mounts.setData(pos=np.vstack(points), color=np.array(colors, dtype=np.float32))
        self.mounts.setVisible(bool(points))

    def default_mount(self, part, kind):
        # a likely place for the tool (the middle below the part) or the workpiece (the middle on top of it), measured
        # from the zero of the part it is attached to like MachinePart.mount
        mesh = self.parts.meshes.get(part.id)
        if mesh is None:
            return [0.0, 0.0, 0.0]
        placement = self.model.placement(part)
        points = mesh.corners.reshape(-1, 3) @ placement[:3, :3].T + placement[:3, 3]
        low, high = points.min(axis=0), points.max(axis=0)
        point = np.array((*((low + high) / 2)[:2], low[2] if kind == TOOL else high[2])) - self.model.origin(part)
        return [round(float(value), 3) for value in point]

    def show_arrow(self, transforms):
        # along the movement of a linear axis from the middle of the part, around the axis of a rotary one
        part = self.selected
        mesh = self.parts.meshes.get(part.id) if part is not None else None
        if part is None or not part.axis:
            self.arrow.hide()
            return
        size = float(np.linalg.norm(mesh.high - mesh.low)) if mesh is not None else 100.0
        direction = np.array(DIRECTIONS[part.direction], dtype=float)
        side = np.roll(np.abs(direction), 1)
        parent = transforms.get(part.parent, np.identity(4)) # it carries the axis, the arrow is in its coordinates
        if part.axis in ROTARY:
            start = self.model.pivot(part)
            radius = 0.25 * size
            ring = np.array([rotation_about(direction, angle) @ side * radius for angle in range(0, ARC_ANGLE + 1, 10)])
            tangent = np.cross(direction, ring[-1] / radius)
            lines = [np.column_stack((ring[:-1], ring[1:])).reshape(-1, 3), (-0.7 * size * direction, 0.7 * size * direction)]
            lines += self.head(ring[-1], tangent, ring[-1] / radius, 0.06 * size)
        else:
            middle = mesh.box().mean(axis=0) if mesh is not None else transforms[part.id][:3, 3]
            start = parent[:3, :3].T @ (middle - parent[:3, 3])
            end = 0.7 * size * direction
            lines = [(np.zeros(3), end)] + self.head(end, direction, side, 0.06 * size)
        points = np.vstack(lines) + start
        self.arrow.setData(pos=points @ parent[:3, :3].T + parent[:3, 3], color=QColor(AXIS_COLORS[part.axis]).getRgbF())
        self.arrow.show()

    @staticmethod
    def head(tip, direction, side, length):
        # the two lines of an arrow head
        return [(tip, tip - length * direction + 0.5 * length * side), (tip, tip - length * direction - 0.5 * length * side)]

    ############################### Mouse

    def hit(self, position):
        # (distance, part id) of the nearest part under a point of the widget, None for none
        return self.parts.hit(*self.cursor_ray(position))

    def mousePressEvent(self, event):
        self.press = event.position() if event.button() == Qt.LeftButton else None
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        press, self.press = self.press, None
        if press is None or (event.position() - press).manhattanLength() > CLICK_DISTANCE:
            return # turned the view
        hit = self.hit(event.position())
        if hit is not None:
            self.partClicked.emit(hit[1])
