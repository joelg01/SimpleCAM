import os

import numpy as np
from PySide6.QtGui import QColor
import pyqtgraph as pg
import pyqtgraph.opengl as gl

from Backend.stlFile import StlError, read_stl
from Frontend.colors import Colors, rgb
from Frontend.CustomElements.view3D import AMBIENT, LIGHT, View3D, ray_hit


class PartMesh:
    """The triangles of an STL file and how they are drawn"""
    def __init__(self, triangles):
        self.corners = triangles
        normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        self.normals = normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
        points = triangles.reshape(-1, 3)
        self.low, self.high = points.min(axis=0), points.max(axis=0)
        self.matrix = np.identity(4) # from the file to the coordinates of the view's items
        self.turned = np.identity(3) # its rotation as it is seen, for the light
        self.look = None # color and rotation the vertex colors were made for
        self.item = gl.GLMeshItem(vertexes=points.astype(np.float32), vertexColors=self.shades(np.ones(3)),
                                  faces=np.arange(len(points), dtype=np.uint32).reshape(-1, 3),
                                  smooth=True, computeNormals=False, glOptions=View3D.solid_options())

    def shades(self, color):
        # the light stays where it is while the part turns
        light = self.turned.T @ (LIGHT / np.linalg.norm(LIGHT))
        shade = AMBIENT + (1 - AMBIENT) * (0.5 + 0.5 * self.normals @ light)
        return View3D.rgba(np.repeat(shade, 3)[:, np.newaxis] * color)

    def show(self, matrix, color, visible, turned = None):
        self.matrix = matrix
        self.turned = matrix[:3, :3] if turned is None else turned
        self.item.setTransform(pg.Transform3D(*matrix.flatten()))
        look = np.concatenate((color, self.turned.flatten()))
        if self.look is None or not np.allclose(look, self.look, atol=1e-6):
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


class MachineParts:
    """The meshes of the parts of a MachineModel in a View3D, for the editor and the simulation"""
    def __init__(self, view, model):
        self.view = view
        self.model = model
        self.meshes = {} # part id: PartMesh
        self.files = {} # part id: the file its mesh was read from, with its time (it can be replaced)
        self.errors = {} # part id: why its file can't be shown
        view.machine = self

    def file_key(self, part):
        path = self.model.stl_path(part)
        return part.file, os.stat(path).st_mtime_ns if os.path.exists(path) else None

    def load(self):
        # reads the new and changed files and removes the meshes of deleted parts
        files = {part.id: self.file_key(part) for part in self.model.parts}
        for id in [id for id, file in self.files.items() if files.get(id) != file]:
            del self.files[id]
            self.errors.pop(id, None)
            if id in self.meshes:
                self.view.removeItem(self.meshes.pop(id).item)
        for part in self.model.parts:
            if part.id in self.files:
                continue
            self.files[part.id] = files[part.id]
            try:
                self.meshes[part.id] = PartMesh(read_stl(self.model.stl_path(part)))
            except StlError as error:
                self.errors[part.id] = str(error)
                continue
            self.view.addItem(self.meshes[part.id].item)

    def show(self, transforms, machine = None, placement = None, selected = None, crashed = ()):
        # transforms: of MachineModel.transforms. machine and placement: of a Pose, where the items of the view are
        # in the coordinates of the part; None: they are in those of the machine. crashed: ids of parts drawn red
        to_items = np.identity(4) if machine is None else np.linalg.inv(placement) @ machine
        for part in self.model.parts:
            mesh = self.meshes.get(part.id)
            if mesh is not None and part.id in transforms:
                matrix = transforms[part.id] @ self.model.placement(part)
                color = (rgb(Colors.crash) if part.id in crashed else rgb(Colors.active) if part is selected
                         else np.array(QColor(part.color).getRgbF()[:3]))
                mesh.show(to_items @ matrix, color, part.visible, matrix[:3, :3])

    def hide(self):
        for mesh in self.meshes.values():
            mesh.item.hide()

    def corners(self):
        # of the boxes around the shown parts, None without any
        boxes = [mesh.box() for mesh in self.meshes.values() if mesh.item.visible()]
        return np.vstack(boxes) if boxes else None

    def hit(self, origin, direction):
        # (distance, part id) of the nearest shown part on a ray, None for none
        hits = []
        for id, mesh in self.meshes.items():
            distance = mesh.ray_hit(origin, direction) if mesh.item.visible() else None
            if distance is not None:
                hits.append((distance, id))
        return min(hits, default=None)
