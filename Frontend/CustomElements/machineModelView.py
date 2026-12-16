import math

import numpy as np
from OpenGL import GL
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QVector3D
import pyqtgraph as pg
import pyqtgraph.opengl as gl

from Backend.machineModel import DIRECTIONS, ROTARY, rotation_about
from Backend.stlFile import StlError, read_stl
from Frontend.colors import AXIS_COLORS
from Frontend.CustomElements.view3D import AMBIENT, COLOR_ACTIVE, LIGHT, View3D, ray_hit

CLICK_DISTANCE = 4 # px the mouse may move between press and release of a click
ARC_ANGLE = 270 # degrees of the arrow around a rotary axis


class PartMesh:
    """The triangles of an STL file and how they are drawn"""
    def __init__(self, triangles):
        self.corners = triangles
        normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        self.normals = normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
        points = triangles.reshape(-1, 3)
        self.low, self.high = points.min(axis=0), points.max(axis=0)
        self.matrix = np.identity(4) # from the file to the machine as shown
        self.look = None # color and rotation the vertex colors were made for
        self.item = gl.GLMeshItem(vertexes=points.astype(np.float32), vertexColors=self.shades(np.ones(3)),
                                  faces=np.arange(len(points), dtype=np.uint32).reshape(-1, 3),
                                  smooth=True, computeNormals=False, glOptions=View3D.solid_options())

    def shades(self, color):
        # the light stays where it is while the part turns
        light = self.matrix[:3, :3].T @ (LIGHT / np.linalg.norm(LIGHT))
        shade = AMBIENT + (1 - AMBIENT) * (0.5 + 0.5 * self.normals @ light)
        return View3D.rgba(np.repeat(shade, 3)[:, np.newaxis] * color)

    def show(self, matrix, color, visible):
        self.matrix = matrix
        self.item.setTransform(pg.Transform3D(*matrix.flatten()))
        look = np.concatenate((color, matrix[:3, :3].flatten()))
        if self.look is None or not np.allclose(look, self.look):
            self.look = look
            self.item.opts["meshdata"].setVertexColors(self.shades(color))
            self.item.meshDataChanged()
        self.item.setVisible(visible)

    def box(self):
        # the corners of its bounding box on the machine
        corners = np.array([(x, y, z) for x in (self.low[0], self.high[0]) for y in (self.low[1], self.high[1])
                            for z in (self.low[2], self.high[2])])
        return corners @ self.matrix[:3, :3].T + self.matrix[:3, 3]

    def ray_hit(self, origin, direction):
        # the rotation keeps lengths, so the distance is the same in the coordinates of the file
        rotation = self.matrix[:3, :3]
        return ray_hit(rotation.T @ (origin - self.matrix[:3, 3]), rotation.T @ direction, self.corners)


class MachineModelView(View3D):
    """The parts of a MachineModel at axis values, the selected one orange with an arrow along or around its axis."""
    partClicked = Signal(int) # id of the part

    def __init__(self, model):
        super().__init__()
        self.set_grid_visible(False) # its planes would run through the machine, the marker at the zero stays
        self.model = model
        self.values = {} # axis: value shown
        self.selected = None
        self.meshes = {} # part id: PartMesh
        self.files = {} # part id: the file its mesh was read from
        self.file_errors = {} # part id: why its file can't be shown
        self.press = None
        self.fitted = False
        self.arrow = gl.GLLinePlotItem(width=3, mode="lines", glOptions={GL.GL_DEPTH_TEST: False, GL.GL_BLEND: False})
        self.arrow.setDepthValue(9) # drawn over the parts
        self.arrow.hide()
        self.addItem(self.arrow)

    def load_parts(self):
        # reads the files of new parts and removes the meshes of deleted ones
        files = {part.id: part.file for part in self.model.parts}
        for id in [id for id, file in self.files.items() if files.get(id) != file]:
            del self.files[id]
            self.file_errors.pop(id, None)
            if id in self.meshes:
                self.removeItem(self.meshes.pop(id).item)
        for part in self.model.parts:
            if part.id in self.files:
                continue
            self.files[part.id] = part.file
            try:
                self.meshes[part.id] = PartMesh(read_stl(self.model.stl_path(part)))
            except StlError as error:
                self.file_errors[part.id] = str(error)
                continue
            self.addItem(self.meshes[part.id].item)
        self.refresh()
        if self.meshes and not self.fitted:
            self.fit()

    def refresh(self):
        transforms = self.model.transforms(self.values)
        for part in self.model.parts:
            mesh = self.meshes.get(part.id)
            if mesh is not None:
                color = COLOR_ACTIVE if part is self.selected else np.array(QColor(part.color).getRgbF()[:3])
                mesh.show(transforms[part.id] @ part.placement(), color, part.visible)
        self.show_arrow(transforms)
        self.update()

    def fit(self):
        boxes = [self.meshes[part.id].box() for part in self.model.parts if part.visible and part.id in self.meshes]
        if not boxes:
            return
        points = np.vstack(boxes)
        low, high = points.min(axis=0), points.max(axis=0)
        size = max(float(np.linalg.norm(high - low)), 1.0)
        # the field of view is the one across the width, the sphere around the parts has to fit the height as well
        half_angle = math.atan(math.tan(math.radians(self.opts["fov"] / 2)) * min(self.height() / max(self.width(), 1), 1))
        self.setCameraPosition(pos=QVector3D(*((low + high) / 2)), distance=0.5 * size / math.sin(half_angle))
        self.show_axes(size)
        self.fitted = True

    def show_arrow(self, transforms):
        # along the movement of a linear axis from the middle of the part, around the axis of a rotary one
        part = self.selected
        mesh = self.meshes.get(part.id) if part is not None else None
        if part is None or not part.axis:
            self.arrow.hide()
            return
        size = float(np.linalg.norm(mesh.high - mesh.low)) if mesh is not None else 100.0
        direction = np.array(DIRECTIONS[part.direction], dtype=float)
        side = np.roll(np.abs(direction), 1)
        parent = transforms.get(part.parent, np.identity(4)) # it carries the axis, the arrow is in its coordinates
        if part.axis in ROTARY:
            start = np.array(part.pivot)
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
        origin, direction = self.cursor_ray(position)
        hits = []
        for id, mesh in self.meshes.items():
            distance = mesh.ray_hit(origin, direction) if mesh.item.visible() else None
            if distance is not None:
                hits.append((distance, id))
        return min(hits, default=None)

    def point_under(self, position):
        # zooming goes to the part under the cursor
        hit = self.hit(position)
        if hit is None:
            return super().point_under(position)
        origin, direction = self.cursor_ray(position)
        return origin + hit[0] * direction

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
