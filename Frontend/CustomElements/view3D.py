import math

import numpy as np
from OpenGL import GL
from PySide6.QtCore import QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QMatrix4x4, QSurfaceFormat, QVector3D
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QPushButton, QWidget
import pyqtgraph as pg
import pyqtgraph.opengl as gl

from Backend.contours import lowest_element_at, surface_at
from Backend.partCheck import Parts, key
from Backend.profilePath import PathError
from Backend.solid import carve, in_air
from Frontend import appSettings
from Frontend.CustomElements.gridScene import GridScene
from Frontend.CustomElements.heightMapItem import COVER_BACK, HeightMapItem, pushed_back
from Frontend.CustomElements.toolpathItem import path_colors
from Backend.i18n import tr
from Frontend.colors import Colors, rgb


AIR_ALPHA = 0.55 # of the selected cycles where they would mill in the air, the part stays visible through them
LIGHT = np.array([0.35, -0.45, 0.82]) # direction to the light, baked into the vertex colors
AMBIENT = 0.40
# grid of the planes, the same look as in the 2D views (GridScene), it grows and gets coarser with the distance of the camera
GRID_STEP = 10 # up close, 10 times coarser from every GRID_COARSER_DISTANCE times 10
GRID_COARSER_DISTANCE = 500
GRID_SIZE_STEP = 500 # the half size of the grid is a multiple of this, so it isn't rebuilt on every zoom step
GRID_SIZE_MAX = GridScene.SIZE // 2
TOOL_ALPHA = 0.75 # the cut stays visible through the tool
GRID_WIDTH = 0.75
REMOVAL_TIME = 0.015 # s per picture for removing material, after a jump in time the rest follows in the next pictures
PATH_WIDTH = 1.5 # px of the moves of the simulation
PART_ALPHA = 0.35 # the finished part of a STEP import, what the cycles mill shows through
BESIDE_CLICK = [(x * d, y * d) for d in (3, 7) for x, y in ((-1, 0), (1, 0), (0, -1), (0, 1), (-.7, -.7), (.7, .7), (-.7, .7), (.7, -.7))]
# px around a click whose faces are tried for a line near the click, see mouseReleaseEvent
EDGE_PICK = 8 # px between the mouse and an edge that still choose it
EDGE_TRIES = 12 # edges near the mouse that are checked whether the part hides them
WALL_PICK = 0.1 # mm a click on a wall can be beside its edge, the walls are made of triangles
TOOL_LENGTH = 30 # mm of the tool drawn above its tip
# elevation and azimuth of the camera that looks straight at a plane, its first axis to the right, the second one up
PLANE_VIEWS = {"XY": (90, -90), "XZ": (0, -90), "YZ": (0, 0)}
ZOOM_PER_DEGREE = 0.999 # of the wheel (120 a notch), like pyqtgraph


def opaque(color):
    return (*rgb(color), 1.0)


def line_options(depth_range = (0, 1)):
    # depth range set on every item that shares it, GL state stays set for the items drawn after
    return {GL.GL_DEPTH_TEST: True, GL.GL_BLEND: False, GL.GL_CULL_FACE: False, "glDepthRange": depth_range}


def plane_grid(size, step):
    # line ends of a grid in a plane (a, b) around the origin, the lines through zero are left out, those are the axes
    count = size // step
    ends = []
    for value in (i * step for i in range(-count, count + 1) if i != 0):
        ends += [(value, -size), (value, size), (-size, value), (size, value)]
    return np.array(ends, dtype=float)


def grid_lines(size, step, only = None):
    # line ends of the grids on the XY, XZ and YZ planes, or of only one of PLANE_VIEWS
    plane = plane_grid(size, step)
    zeros = np.zeros(len(plane))
    planes = {"XY": np.column_stack((plane[:, 0], plane[:, 1], zeros)),
              "XZ": np.column_stack((plane[:, 0], zeros, plane[:, 1])),
              "YZ": np.column_stack((zeros, plane[:, 0], plane[:, 1]))}
    return np.vstack(list(planes.values())) if only is None else planes[only]


def axis_lines(size):
    return np.array([(-size, 0, 0), (size, 0, 0), (0, -size, 0), (0, size, 0), (0, 0, -size), (0, 0, size)], dtype=float)


def arrow(points):
    # line ends of an arrow head in the middle of a line (n, 2)
    steps = np.diff(points, axis=0)
    lengths = np.linalg.norm(steps, axis=1)
    i = min(int(np.searchsorted(np.cumsum(lengths), lengths.sum() / 2)), len(steps) - 1)
    along = steps[i] / max(lengths[i], 1e-12)
    tip, size = points[i] + steps[i] / 2, min(0.04 * lengths.sum(), 4)
    side = np.array([-along[1], along[0]]) / 2
    return np.array([tip, tip - size * (along + side), tip, tip - size * (along - side)])


def ray_hit(origin, direction, triangles):
    # distance along the ray to the nearest triangle in front of it, None if it hits none
    hit = ray_hit_index(origin, direction, triangles)
    return None if hit is None else hit[0]


def ray_hit_index(origin, direction, triangles):
    # (distance along the ray, index) of the nearest triangle in front of it (Moeller-Trumbore), None if it hits none
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    edge1, edge2 = b - a, c - a
    p = np.cross(direction, edge2)
    det = np.einsum("ij,ij->i", edge1, p)
    valid = np.abs(det) > 1e-12
    inverse = np.where(valid, 1 / np.where(valid, det, 1), 0)
    s = origin - a
    u = np.einsum("ij,ij->i", s, p) * inverse
    q = np.cross(s, edge1)
    v = (q @ direction) * inverse
    t = np.einsum("ij,ij->i", edge2, q) * inverse
    hit = valid & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0)
    if not hit.any():
        return None
    nearest = int(np.argmin(np.where(hit, t, np.inf)))
    return float(t[nearest]), nearest


def depth_along(points, axis, stock):
    # how far points lie below the surface of the block, seen along the tool axis, 1 is the whole block
    low = np.array([stock.x_min, stock.y_min, stock.z_bottom])
    high = low + np.array([stock.x_size, stock.y_size, stock.z_top - stock.z_bottom])
    distance = np.full(len(points), np.inf)
    for i in range(3):
        if abs(axis[i]) > 1e-9:
            distance = np.minimum(distance, ((high[i] if axis[i] > 0 else low[i]) - points[:, i]) / axis[i])
    return np.clip(distance / (np.abs(axis) @ (high - low)), 0, 1)


def shading(corners):
    # lighting of triangles (n, 3, 3), a factor for the color of each
    normals = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
    # also differs between the faces turned away from the light, the part can be seen from every side
    return AMBIENT + (1 - AMBIENT) * (0.5 + 0.5 * normals @ (LIGHT / np.linalg.norm(LIGHT)))


def mesh_arrays(solid, cuts, selected, stock):
    # vertices, faces and vertex colors of a SolidMesh, every triangle with its own corners so that edges stay sharp,
    # and per vertex the index of the cut that made it (-1 for the block) and its lighting, to color it again
    corners = solid.vertices[solid.triangles]
    points = corners.reshape(-1, 3)
    source, copies = np.repeat(solid.cut, 3), np.repeat(solid.copy, 3)
    depth = np.zeros(len(points))
    for index in np.unique(solid.cut[solid.cut >= 0]):
        for number, frame in enumerate(cuts[index].frames()):
            where = (source == index) & (copies == number)
            depth[where] = depth_along(points[where], frame.tool_axis(), stock)
    top = rgb(Colors.stock)
    colors = top + (rgb(Colors.floor) - top) * depth[..., np.newaxis]
    colors[np.isin(source, list(selected))] = rgb(Colors.active)
    light = np.repeat(shading(corners), 3)[..., np.newaxis]
    return points, np.arange(len(points)).reshape(-1, 3), colors * light, source, light


class PartItem(gl.GLMeshItem):
    """
    A solid seen through everything drawn before it, but not through itself, nor through the items of covers(): these
    have a paint_cover() that only writes the depth
    """
    def __init__(self, covers, **options):
        self.covers = covers
        super().__init__(**options)

    def paint(self):
        GL.glDepthMask(GL.GL_TRUE)
        GL.glClear(GL.GL_DEPTH_BUFFER_BIT)
        GL.glColorMask(False, False, False, False) # first only the depth, then the color of the nearest faces
        for item in self.covers():
            item.paint_cover()
        super().paint()
        GL.glColorMask(True, True, True, True)
        GL.glDepthFunc(GL.GL_LEQUAL)
        super().paint()
        GL.glDepthFunc(GL.GL_LESS)


class MilledCover(gl.GLMeshItem):
    """The milled surfaces of the carved stock, not drawn itself: they cover the finished part behind them (PartItem)."""
    def paint(self):
        pass

    def paint_cover(self):
        super().paint()

    def mvpMatrix(self):
        return pushed_back(self, COVER_BACK)


class CameraBar(QWidget):
    """The buttons in the corner of a 3D view: look straight at a plane, perspective on or off"""
    MARGIN = 6 # px to the edges of the view

    def __init__(self, view):
        super().__init__(view)
        self.setAttribute(Qt.WA_StyledBackground)
        self.setStyleSheet(f"background-color: {Colors.background_medium};")
        self.setCursor(Qt.ArrowCursor)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)
        self.buttons = {}
        for plane in PLANE_VIEWS:
            button = QPushButton(plane)
            button.setFixedSize(34, 24)
            button.setStyleSheet(f"background-color: {Colors.background_button};")
            button.setToolTip(tr("Look straight at the {plane} plane").format(plane=plane))
            button.clicked.connect(lambda checked, p=plane: view.look_at(p))
            layout.addWidget(button)
            self.buttons[plane] = button
        self.perspective_box = QCheckBox(tr("Perspective"))
        self.perspective_box.setStyleSheet(f"QCheckBox {{ color: {Colors.text}; font-weight: bold; }}")
        self.perspective_box.setToolTip(tr("Ticked: what is further away is smaller. Not ticked: everything has the same "
                                           "scale, parallel edges stay parallel"))
        self.perspective_box.setChecked(view.perspective)
        self.perspective_box.toggled.connect(view.set_perspective)
        self.perspective_box.toggled.connect(appSettings.save_perspective) # the next start has it like this
        layout.addWidget(self.perspective_box)
        self.adjustSize()

    def place(self):
        self.move(self.parentWidget().width() - self.width() - self.MARGIN, self.MARGIN)


class View3D(gl.GLViewWidget):
    """
    Solid view of the part: the stock with the cuts of all cycles up to the selected one removed. Where the selected
    ones would mill in the air they are drawn translucent. A click on an edge, a surface or a wall of the selected import
    chooses the contour there
    """
    elementClicked = Signal(int, int, bool, bool) # like that of VisualizationView: row, element, add, single
    sideClicked = Signal(object, int, bool, bool) # an element on a side of the selected import: SideSelection, element, add, single
    sideProblem = Signal(str, bool) # why a clicked side can't be milled, whether the click adds to the chosen contours

    def __init__(self):
        super().__init__()
        surface_format = QSurfaceFormat()
        surface_format.setSamples(4) # smooth edges
        self.setFormat(surface_format)
        self.setBackgroundColor(Colors.canvas)
        self.opts["fov"] = 35
        self.setToolTip(tr("Left mouse: rotate    Ctrl + left or middle mouse: move    Wheel: zoom    Click: choose an edge or a surface of "
                           "the selected import"))
        self.mesh = None
        self.triangles = None # corners of the shown mesh, for the point under the cursor when zooming
        self.highlighted = frozenset() # rows of the cycles shown in the color hover
        self.colors = self.source = self.light = None # of the shown mesh, to color the highlighted cut
        self.air = None # mesh of the selected cycles where they mill in the air
        self.air_source = self.air_light = None # per vertex its cycle and lighting
        self.fitted_stock = None # stock the camera was last fitted to
        self.axes = []
        self.setCameraPosition(distance=800, elevation=40, azimuth=-65) # the grid, until there is a part to fit to
        self.perspective = appSettings.saved_perspective()
        self.placement = np.identity(4) # from the part, the coordinates of all items, to where it is seen (Pose.placement)
        self.grid_size, self.grid_step, self.grid_plane = self.needed_grid()
        self.grid = gl.GLLinePlotItem(pos=grid_lines(self.grid_size, self.grid_step, self.grid_plane), color=opaque(Colors.grid), width=GRID_WIDTH,
                                      mode="lines", glOptions=line_options())
        self.addItem(self.grid)
        # a tiny depth bias, so the axes stay black where grid lines cross them, as in the 2D views
        self.axis_lines = gl.GLLinePlotItem(pos=axis_lines(self.grid_size), color=opaque(Colors.axis), width=1, mode="lines",
                                            glOptions=line_options(depth_range=(0, 0.999999)))
        self.addItem(self.axis_lines)
        self.tool = None # cylinder of the machine's tool, made when it is first shown
        self.drawings = None # lines of the DXF drawings
        self.part = self.part_edges = None # PartItem and lines of the finished parts of STEP imports
        self.part_keys = None # which parts they hold, where, and with which edges
        self.part_covered = False # the milled surfaces cover it: while its import isn't selected
        self.cover = None # MilledCover of the finished shapes
        self.part_always = False # also while another cycle is selected, and in the simulation
        self.contours = None # lines of the chosen contours
        self.handler = None # of the program shown
        self.editable = True # a click can choose contours
        self.press_position = None
        self.side_problem = "" # of the last click
        self.on_surface = False # the last click was inside a surface, not on a line or wall
        self.on_edge = False # it was near a line
        self.fitted_part = None # key of the one the camera was set to without a stock
        # the moves of the simulation, and the part of the running one behind the tool
        self.path = self.path_tip = None
        self.timeline = None
        self.path_ends = self.path_colors = None # of all of them, two points each
        self.path_done = 0 # how many of them have run, only those are shown
        self.path_visible = True
        # the stock of the simulation, cut by the moves that have run, instead of the mesh of the finished shapes
        self.removal = None
        self.height_map = None
        self.machine = None # MachineParts, when the view can show the machine model
        self.machine_shown = False # by the simulation, the workpiece moves with its table
        self.crashed = set() # ids of the parts of the machine drawn red, they collide (Backend/collisions.py)
        self.tool_crashed = False
        self.tool_length = TOOL_LENGTH
        self.removal_timer = QTimer(self)
        self.removal_timer.setSingleShot(True)
        self.removal_timer.timeout.connect(self.remove_material)
        self.camera_bar = CameraBar(self)

    def set_grid_visible(self, visible):
        # the grid with its axes, the small colored marker at the workpiece zero stays
        for item in (self.grid, self.axis_lines):
            item.show() if visible else item.hide()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.camera_bar.place()

    def look_at(self, plane):
        # straight at one of PLANE_VIEWS, the point in the middle and the zoom stay
        elevation, azimuth = PLANE_VIEWS[plane]
        self.setCameraPosition(elevation=elevation, azimuth=azimuth)

    def set_perspective(self, perspective):
        self.perspective = perspective
        self.update()

    def viewMatrix(self):
        # the camera stands beside the machine, the part can move with the table
        return super().viewMatrix() * QMatrix4x4(*self.placement.flatten().tolist())

    def set_machine(self, pose):
        # the machine model at a Pose (Backend/machineKinematics.py), None hides it: the part stays still again
        self.placement = np.identity(4) if pose is None else pose.placement
        if pose is not None:
            self.machine.show(pose.transforms, pose.machine, pose.placement, crashed=self.crashed)
        elif self.machine is not None:
            self.machine.hide()
        shown, self.machine_shown = self.machine_shown, pose is not None
        if self.machine_shown != shown:
            # the whole machine, or the part again
            corners = self.machine.corners() if self.machine_shown else None
            if corners is not None:
                self.fit_points(corners @ self.placement[:3, :3].T + self.placement[:3, 3])
            elif self.fitted_stock is not None:
                self.fit_camera(self.fitted_stock)
        self.update()

    def fit_points(self, points):
        # the camera at a distance that shows all these points (as they are seen), from where it looks now. Returns
        # the size of their box
        low, high = points.min(axis=0), points.max(axis=0)
        size = max(float(np.linalg.norm(high - low)), 1.0)
        # the field of view is the one across the width, the sphere around the points has to fit the height as well
        half_angle = math.atan(math.tan(math.radians(self.opts["fov"] / 2)) * min(self.height() / max(self.width(), 1), 1))
        self.setCameraPosition(pos=QVector3D(*((low + high) / 2)), distance=0.5 * size / math.sin(half_angle))
        return size

    def projectionMatrix(self, region, viewport):
        if self.perspective:
            return super().projectionMatrix(region, viewport)
        # parallel: everything in the scale the perspective has at the center of the orbit, so switching keeps the size
        # there and zooming and moving work the same. The depth reaches behind the camera, nothing is cut off near it
        x, y, width, height = viewport
        half_width = self.opts["distance"] * math.tan(math.radians(self.opts["fov"] / 2))
        half_height = half_width * height / max(width, 1)
        depth = 10 * self.opts["distance"] + 2 * GRID_SIZE_MAX + self.opts["center"].length()
        matrix = QMatrix4x4()
        matrix.ortho(half_width * (2 * (region[0] - x) / width - 1), half_width * (2 * (region[0] + region[2] - x) / width - 1),
                     half_height * (2 * (region[1] - y) / height - 1),
                     half_height * (2 * (region[1] + region[3] - y) / height - 1), -depth, depth)
        return matrix

    def facing_plane(self):
        # the plane a parallel view looks straight at: the grids of the others are lines there and would cover the axes
        if not self.perspective and np.allclose(self.placement[:3, :3], np.identity(3)): # a turned part turns its grid
            for plane, angles in PLANE_VIEWS.items():
                if angles == (self.opts["elevation"], self.opts["azimuth"]):
                    return plane
        return None

    def needed_grid(self):
        # half size of the grid that reaches past the edges of the view from the current camera, its line distance and
        # the only plane it is drawn on (None: all)
        center = self.opts["center"]
        distance = self.opts["distance"]
        reach = max(abs(center.x()), abs(center.y()), abs(center.z())) + 1.5 * distance
        size = min(max(math.ceil(reach / GRID_SIZE_STEP), 1) * GRID_SIZE_STEP, GRID_SIZE_MAX)
        coarser = max(0, math.floor(math.log10(max(distance, 1) / GRID_COARSER_DISTANCE)) + 1)
        return size, min(GRID_STEP * 10 ** coarser, size), self.facing_plane() # not wider than the grid, it would have no lines

    def wheelEvent(self, event):
        # zoom on the point under the cursor: the part where the cursor points at it, else the depth of the orbit
        # center. The camera and the center move toward that point, so it stays under the cursor.
        # Ctrl + wheel changes the field of view like pyqtgraph
        delta = event.angleDelta().y() or event.angleDelta().x()
        if delta == 0 or event.modifiers() & Qt.ControlModifier:
            super().wheelEvent(event)
            return
        factor = ZOOM_PER_DEGREE ** delta
        anchor = self.placement[:3, :3] @ self.point_under(event.position()) + self.placement[:3, 3]
        center = np.array(self.opts["center"].toTuple())
        self.opts["center"] = QVector3D(*(anchor + (center - anchor) * factor))
        self.opts["distance"] *= factor
        self.update()

    def cursor_ray(self, position):
        # camera position and direction of the line of sight through a point of the widget, in the coordinates of the part
        viewport = self.getViewport()
        matrix, _ = (self.projectionMatrix(viewport, viewport) * self.viewMatrix()).inverted()
        x = 2 * position.x() / max(self.width(), 1) - 1
        y = 1 - 2 * position.y() / max(self.height(), 1)
        near = np.array(matrix.map(QVector3D(x, y, -1)).toTuple())
        further = np.array(matrix.map(QVector3D(x, y, 0)).toTuple())
        direction = further - near
        return near, direction / np.linalg.norm(direction)

    def point_under(self, position):
        origin, direction = self.cursor_ray(position)
        distances = []
        if self.removal is not None:
            distances.append(self.removal.ray_hit(origin, direction))
        elif self.triangles is not None and self.mesh is not None and self.mesh.visible():
            distances.append(ray_hit(origin, direction, self.triangles))
        if self.machine is not None:
            hit = self.machine.hit(origin, direction)
            distances.append(None if hit is None else hit[0])
        distance = min((distance for distance in distances if distance is not None), default=None)
        if distance is not None:
            return origin + distance * direction
        # the plane through the orbit center, facing the camera
        center = np.array(self.opts["center"].toTuple())
        view = center - np.array(self.cameraPosition().toTuple())
        view = self.placement[:3, :3].T @ view / np.linalg.norm(view)
        center = self.placement[:3, :3].T @ (center - self.placement[:3, 3])
        return origin + direction * ((center - origin) @ view) / (direction @ view)

    def paintGL(self):
        grid = self.needed_grid()
        if grid != (self.grid_size, self.grid_step, self.grid_plane):
            self.grid_size, self.grid_step, self.grid_plane = grid
            self.grid.setData(pos=grid_lines(*grid))
            self.axis_lines.setData(pos=axis_lines(self.grid_size))
        super().paintGL()

    def update_visu(self, handler, library, last = None):
        # last: the last cycle that is carved, None: as chosen on the page (the selected one or all)
        self.handler = handler
        program = handler.get_active_program()
        self.show_drawings(program, handler.shown_rows() | set(handler.pick_rows or ()), handler.last_shown_index() if last is None else last)
        operation = handler.operation()
        cuts = program.cuts(library, operation)
        stock = program.stock_block(operation.start, cuts)
        still = self.removal is None and last is None
        chosen = handler.shown_rows() | set(handler.pick_rows or ())
        parts = set(chosen) if still else set()
        if self.part_always:
            parts |= set(Parts(program).rows_for(handler.active_cycle_index if last is None else last))
        self.show_parts(program, parts, chosen if still else set(), stock)
        self.show_contours(handler if still else None)
        if stock is None or self.removal is not None or last is not None: # not in the simulation
            self.hide_air()
        else:
            self.show_air(*in_air(stock, cuts, handler.shown_rows()))
        if stock is None:
            self.fitted_stock = None
            if self.mesh is not None:
                self.mesh.hide()
            return
        if self.removal is not None:
            # the material follows the simulation, the finished shapes aren't needed
            if self.mesh is not None:
                self.mesh.hide()
            if not stock.same_block(self.fitted_stock):
                self.fit_camera(stock)
            self.remove_material()
            return
        solid = carve(stock, cuts, handler.last_shown_index() if last is None else last)
        vertices, faces, self.colors, self.source, self.light = mesh_arrays(solid, cuts, handler.shown_rows(), stock)
        self.show_mesh(vertices, faces, self.highlight_colors())
        self.update_cover(vertices[self.source >= 0])
        if not stock.same_block(self.fitted_stock):
            self.fit_camera(stock)

    def show_drawings(self, program, selected, last):
        # the imported drawings up to a cycle where they lie on the part, the edges of a STEP part only while it is selected
        lines = []
        for row, (cycle, frame) in enumerate(zip(program.program_array[:last + 1], program.frames())):
            if row < self.handler.operation().start:
                continue # of another operation
            if not cycle.reference or not (cycle.enabled or row in selected) or cycle.shown() is None:
                continue
            if cycle.drawing.part is not None and row not in selected:
                continue
            starts, ends, _ = cycle.shown().pieces()
            matrix, offset = cycle.placement()
            points = np.stack((starts, ends), axis=1).reshape(-1, 2) @ matrix.T + offset
            points = np.column_stack((points, np.repeat(cycle.element_z(cycle.shown().piece_heights()), 2)))
            lines.append(points @ frame.rotation.T + frame.point)
        lines = np.vstack(lines) if lines else np.zeros((0, 3))
        if self.drawings is None:
            if not len(lines):
                return
            self.drawings = gl.GLLinePlotItem(color=opaque(Colors.drawing), width=1.5, mode="lines", glOptions=line_options())
            self.drawings.setDepthValue(1) # after the part
            self.addItem(self.drawings)
        self.drawings.setVisible(len(lines) > 0)
        if len(lines):
            self.drawings.setData(pos=lines.astype(np.float32))

    def update_cover(self, points):
        # points: the corners of the triangles the cuts have made
        if not len(points):
            if self.cover is not None:
                self.cover.hide()
            return
        data = dict(vertexes=points.astype(np.float32), faces=np.arange(len(points), dtype=np.uint32).reshape(-1, 3))
        if self.cover is None:
            # only the sides towards the camera: the back of a wall doesn't cover what is behind it
            self.cover = MilledCover(smooth=False, computeNormals=False, shader=None, glOptions={
                GL.GL_DEPTH_TEST: True, GL.GL_BLEND: False, GL.GL_CULL_FACE: True, "glDepthRange": (0, 1)}, **data)
            self.addItem(self.cover)
        else:
            self.cover.setMeshData(**data)
            self.cover.show()

    def part_covers(self):
        # what the finished part doesn't show through, asked while it is painted
        if not self.part_covered:
            return []
        item = self.cover if self.removal is None else self.height_map
        return [item] if item is not None and item.visible() else []

    def show_parts(self, program, selected, chosen, stock):
        # the finished parts of these STEP imports, over the stock because they lie in it. chosen: the selected rows, a part
        # has its edges while it is one of them. If none is, the milled surfaces cover the parts, so that a floor looks as
        # deep as it is milled
        self.part_covered = not any(program.program_array[row].reference for row in chosen)
        solids, edges, keys = [], [], []
        frames = program.frames()
        places = [(key(program.program_array[row], frames[row]), row in chosen) for row in sorted(selected)
                  if program.program_array[row].reference and program.program_array[row].drawing is not None
                  and program.program_array[row].drawing.part is not None]
        if places and places == self.part_keys: # the same as before, e.g. while another cycle is dragged
            self.part.show()
            self.part_edges.setVisible(any(has_edges for _, has_edges in places))
            return
        for row in sorted(selected):
            cycle = program.program_array[row]
            solid = cycle.solid() if cycle.reference else None
            if solid is not None:
                solid = [mesh @ frames[row].rotation.T + frames[row].point for mesh in solid]
                solids.append(solid[0])
                if row in chosen:
                    edges.append(solid[1])
                keys.append(cycle.drawing.part.key)
        if not solids:
            if self.part is not None:
                self.part.hide()
                self.part_edges.hide()
            return
        corners = np.vstack(solids)
        if self.part is None:
            self.part = PartItem(self.part_covers, smooth=False, computeNormals=False, shader=None, glOptions={
                GL.GL_DEPTH_TEST: True, GL.GL_BLEND: True, GL.GL_CULL_FACE: False, "glDepthRange": (0, 1),
                "glBlendFuncSeparate": (GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA, GL.GL_ZERO, GL.GL_ONE)}) # the picture stays opaque
            self.part.setDepthValue(100) # after everything else, it clears the depth
            self.addItem(self.part)
            self.part_edges = gl.GLLinePlotItem(color=opaque(Colors.drawing), width=1.2, mode="lines",
                                                glOptions=line_options(depth_range=(0, 0.99999)))
            self.part_edges.setDepthValue(101)
            self.addItem(self.part_edges)
        colors = np.repeat(np.outer(shading(corners), rgb(Colors.part)), 3, axis=0)
        colors = np.column_stack((np.clip(colors, 0, 1), np.full(len(colors), PART_ALPHA)))
        points = corners.reshape(-1, 3)
        self.part.setMeshData(vertexes=points.astype(np.float32), faces=np.arange(len(points)).reshape(-1, 3),
                              vertexColors=colors.astype(np.float32))
        if edges:
            self.part_edges.setData(pos=np.vstack(edges).reshape(-1, 3).astype(np.float32))
        self.part.show()
        self.part_edges.setVisible(bool(edges))
        self.part_keys = places if len(places) == len(keys) else None
        if stock is None and self.fitted_part != keys:
            self.fit_points(points)
            self.fitted_part = keys

    def show_contours(self, handler):
        # the chosen contours of the selected import with their direction, over everything. None: hides them
        cycle = None if handler is None or not self.editable else handler.active_cycle
        lines = []
        if cycle is not None and cycle.reference and cycle.shown() is not None and cycle.value("SCALE") > 0:
            selection = handler.contour_selection()
            frame = selection.frame or handler.active_program.frames()[handler.active_cycle_index]
            cycle = selection.cycle # on a side the part as it lies there
            try:
                found = [(contour.path.points(), contour.height or 0.0) for contour in selection.contours()]
                arrows = True
            except PathError: # elements that branch, the bar above the views says it
                drawing, (matrix, offset) = cycle.shown(), cycle.placement()
                found = [(drawing.segments[index].points() @ matrix.T + offset, (drawing.height(index) or 0.0) * cycle.value("SCALE"))
                         for index in selection.elements]
                arrows = False
            for points, height in found:
                pieces = np.stack((points[:-1], points[1:]), axis=1).reshape(-1, 2)
                if arrows:
                    pieces = np.vstack((pieces, arrow(points)))
                pieces = np.column_stack((pieces, np.full(len(pieces), cycle.value("Z") + height)))
                lines.append(pieces @ frame.rotation.T + frame.point)
        if not lines:
            if self.contours is not None:
                self.contours.hide()
            return
        if self.contours is None:
            self.contours = gl.GLLinePlotItem(color=opaque(Colors.contour), width=3, mode="lines", glOptions={
                **line_options(), GL.GL_DEPTH_TEST: False})
            self.contours.setDepthValue(102) # after the part
            self.addItem(self.contours)
        self.contours.setData(pos=np.vstack(lines).astype(np.float32))
        self.contours.show()

    ############################### choosing contours

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        self.press_position = event.position() if event.button() == Qt.LeftButton else None

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        pressed, self.press_position = self.press_position, None
        if event.button() != Qt.LeftButton or pressed is None or (event.position() - pressed).manhattanLength() > 4:
            return # turned or moved the view
        handler = self.handler
        if not self.editable or handler is None or self.removal is not None or self.timeline is not None:
            return
        add = bool(event.modifiers() & Qt.ControlModifier)
        single = handler.chooses_line(event)
        picking = handler.pick_rows is not None
        active = handler.active_cycle_index if handler.active_cycle.reference else None
        rows = handler.pick_rows if picking else [] if active is None else [active]
        self.side_problem = ""
        sides = not picking and handler.can_tilt()
        found = self.element_under(event.position(), rows, sides)
        if sides and (found is None or not self.on_edge and not self.on_surface):
            # a wall that stands for its foot, or nothing: a line near the click comes first. It can belong to the face
            # on its other side, e.g. between the floor of a groove and a wall the tool doesn't reach
            problem = self.side_problem
            for x, y in BESIDE_CLICK:
                beside = self.element_under(event.position() + QPointF(x, y), rows, sides, event.position())
                if beside is not None and self.on_edge:
                    found = beside
                    break
            self.side_problem, self.on_surface = problem, False
        single = single and not self.on_surface
        if self.side_problem and found is None:
            self.sideProblem.emit(self.side_problem, add)
        elif found is not None and len(found) == 3:
            self.sideClicked.emit(found[2], found[1], add, single)
        elif found is not None:
            self.elementClicked.emit(*found, add, single)
        elif not picking and active is not None and not add:
            self.elementClicked.emit(active, -1, False, False)

    def element_under(self, position, rows, sides = False, mouse = None):
        # (row, element) of the imports of rows at a position of the view, with the SideSelection as third value (if sides)
        # on another side of the part, None beside them: an edge near it that isn't hidden, else what the surface or wall
        # of the part there belongs to. mouse: where the edges have to be near, if it isn't the position
        mouse = position if mouse is None else mouse
        self.on_surface = self.on_edge = False
        program = self.handler.active_program
        frames = program.frames()
        origin, direction = self.cursor_ray(position)
        best = None # (distance along the line of sight, row, element) of a surface or wall
        edges = [] # (px to the mouse, row, drawing, point of the drawing, point on the part, what hides it)
        for row in rows:
            cycle, frame = program.program_array[row], frames[row]
            drawing = cycle.shown()
            if drawing is None or cycle.value("SCALE") <= 0:
                continue
            matrix, offset = cycle.placement()
            inverse = np.linalg.inv(matrix)
            solid = cycle.solid()
            if solid is not None:
                triangles = solid[0] @ frame.rotation.T + frame.point
            else:
                triangles = self.triangles if self.mesh is not None and self.mesh.visible() else None
            edges += [(px, row, drawing, flat, point, triangles)
                      for px, flat, point in self.edges_near(mouse, cycle, frame, drawing, matrix, offset)]
            if solid is None:
                continue
            hit = ray_hit_index(origin, direction, triangles)
            if hit is None or best is not None and hit[0] >= best[0]:
                continue
            is_flat, normal = cycle.solid_direction(hit[1]) # program coordinates
            up = None if normal is None else normal[2] if is_flat else 0.0 if abs(normal[2]) > 0.9999 else None
            spot = origin + hit[0] * direction
            point = frame.rotation.T @ (spot - frame.point)
            flat = inverse @ (point[:2] - offset)
            element = -1
            side = None
            if up is not None and up > 0.9999:
                element = self.surface_under(cycle, drawing, flat, point[2])
            else:
                if sides and normal is not None and (is_flat or up is None):
                    side = self.side_under(mouse, spot, frame.rotation @ normal, is_flat, direction, triangles)
                if side is None and not self.side_problem and up is not None and abs(up) < 0.01:
                    element = lowest_element_at(drawing, flat, WALL_PICK / cycle.value("SCALE"))
            best = (hit[0], row, element) if side is None else (hit[0], row, *side)
            if side is None:
                self.on_surface = up is not None and up > 0.9999
        for _, row, drawing, flat, point, triangles in sorted(edges, key=lambda edge: edge[0])[:EDGE_TRIES]:
            if triangles is None or not self.hidden(point, triangles):
                self.on_surface, self.on_edge = False, True
                return row, lowest_element_at(drawing, flat, 1e-3)
        return best[1:] if best is not None and best[2] >= 0 else None

    def side_under(self, mouse, spot, normal, is_flat, line_of_sight, triangles):
        # (element, SideSelection) at a point of a face seen from its own side, None if the tool doesn't get there
        # from that side. normal: out of a flat face, or the axis of a round one (the side that faces the camera first)
        directions = [normal] if is_flat else sorted((normal, -normal), key=lambda n: n @ line_of_sight)
        for outwards in directions:
            # with something in the way the face can still have edges and a surface there, if a part of it is free
            blocked = is_flat and ray_hit(spot + 1e-3 * outwards, outwards, triangles) is not None
            try:
                side = self.handler.side(outwards)
            except PathError as error:
                if not blocked:
                    self.side_problem = error.text
                continue
            cycle, frame = side.cycle, side.frame
            drawing = cycle.shown()
            matrix, offset = cycle.placement()
            if is_flat:
                for _, flat, point in self.edges_near(mouse, cycle, frame, drawing, matrix, offset):
                    if not self.hidden(point, triangles):
                        self.on_surface, self.on_edge = False, True
                        return lowest_element_at(drawing, flat, 1e-3), side
            point = frame.to_program(spot)
            flat = np.linalg.solve(matrix, point[:2] - offset)
            if is_flat:
                element = self.surface_under(cycle, drawing, flat, point[2])
            else:
                element = lowest_element_at(drawing, flat, WALL_PICK / cycle.value("SCALE"))
            if element >= 0:
                self.on_surface = is_flat
                return element, side
        return None

    def surface_under(self, cycle, drawing, flat, z):
        # the surface at a point of a flat face, also where something lies over it; -1 if it isn't one
        element = surface_at(drawing, flat)
        if element < 0 or abs(cycle.element_z(drawing.height(element)) - z) > WALL_PICK:
            scale = cycle.value("SCALE")
            element = surface_at(drawing, flat, (z - cycle.element_z(0.0)) / scale, WALL_PICK / scale)
        return element

    def edges_near(self, position, cycle, frame, drawing, matrix, offset):
        # [(px to the mouse, point of the drawing, point on the part)] of the pieces of the contours near a position
        starts, ends, _ = drawing.pieces()
        if not len(starts):
            return []
        z = cycle.element_z(drawing.piece_heights())
        placed = [np.column_stack((points @ matrix.T + offset, z)) @ frame.rotation.T + frame.point for points in (starts, ends)]
        (a, depth_a), (b, depth_b) = (self.to_screen(points) for points in placed)
        mouse = np.array([position.x(), position.y()])
        steps = b - a
        along = np.clip(np.sum((mouse - a) * steps, axis=1) / np.maximum(np.sum(steps ** 2, axis=1), 1e-12), 0, 1)
        distances = np.linalg.norm(a + along[:, None] * steps - mouse, axis=1)
        near = np.flatnonzero((distances < EDGE_PICK) & (depth_a > 0) & (depth_b > 0))
        near = near[np.argsort(distances[near])][:EDGE_TRIES]
        # the same place on the piece itself, with the perspective
        real = along * depth_a / np.maximum(along * depth_a + (1 - along) * depth_b, 1e-12)
        return [(float(distances[i]), starts[i] + real[i] * (ends[i] - starts[i]),
                 placed[0][i] + real[i] * (placed[1][i] - placed[0][i])) for i in near]

    def to_screen(self, points):
        # (positions in the widget (n, 2), w of the projection: above 0 in front of the camera) of points on the part
        viewport = self.getViewport()
        matrix = np.array((self.projectionMatrix(viewport, viewport) * self.viewMatrix()).data()).reshape(4, 4).T
        projected = np.column_stack((points, np.ones(len(points)))) @ matrix.T
        w = projected[:, 3]
        flat = projected[:, :2] / np.where(np.abs(w) > 1e-12, w, 1e-12)[:, None]
        return np.column_stack(((flat[:, 0] + 1) / 2 * self.width(), (1 - flat[:, 1]) / 2 * self.height())), w

    def hidden(self, point, triangles):
        # whether something lies in front of a point on the part
        (x, y), = self.to_screen(point[None])[0]
        origin, direction = self.cursor_ray(QPointF(x, y))
        distance = (point - origin) @ direction
        hit = ray_hit(origin, direction, triangles)
        return hit is not None and hit < distance - max(0.05, 1e-3 * self.opts["distance"])

    def set_tool(self, tool):
        # the tool of the machine: (tip in part coordinates, unit vector up the tool, radius), None hides it
        if tool is None:
            if self.tool is not None:
                self.tool.hide()
            return
        tip, axis, radius = (np.asarray(tool[0], dtype=float), np.asarray(tool[1], dtype=float), float(tool[2]))
        if self.tool is None:
            # a unit cylinder from z 0 to 1, placed and sized by its transform; translucent so the cut stays visible
            data = gl.MeshData.cylinder(rows=1, cols=24, radius=[1.0, 1.0], length=1.0)
            self.tool = gl.GLMeshItem(meshdata=data, color=self.tool_color(), smooth=True, shader="shaded",
                                      glOptions="translucent")
            self.tool.setDepthValue(5) # after the part
            self.addItem(self.tool)
        # columns: two directions across the tool (radius), the axis (length), the tip
        side = np.cross(axis, (1.0, 0, 0) if abs(axis[0]) < 0.9 else (0, 1.0, 0))
        side /= np.linalg.norm(side)
        other = np.cross(axis, side)
        matrix = np.identity(4)
        matrix[:3, 0], matrix[:3, 1], matrix[:3, 2], matrix[:3, 3] = side * radius, other * radius, axis * self.tool_length, tip
        self.tool.setTransform(pg.Transform3D(*matrix.flatten()))
        self.tool.show()

    def tool_color(self):
        return (*rgb(Colors.crash if self.tool_crashed else Colors.tool), TOOL_ALPHA)

    def recolor(self):
        # the chosen colors (Colors) on everything that isn't drawn again by update_visu()
        self.setBackgroundColor(Colors.canvas)
        self.grid.setData(color=opaque(Colors.grid))
        self.axis_lines.setData(color=opaque(Colors.axis))
        for item, color in ((self.drawings, Colors.drawing), (self.part_edges, Colors.drawing), (self.contours, Colors.contour)):
            if item is not None:
                item.setData(color=opaque(color))
        self.part_keys = None # makes the part again
        if self.tool is not None:
            self.tool.setColor(self.tool_color())
        if self.height_map is not None:
            self.height_map.set_colors(rgb(Colors.stock), rgb(Colors.floor))
        if self.timeline is not None:
            self.path_colors = self.rgba(np.repeat(path_colors()[self.timeline.kinds], 2, axis=0))
            self.show_path()
            if self.path_done < len(self.timeline.kinds):
                self.path_tip.setData(color=(*path_colors()[self.timeline.kinds[self.path_done]], 1.0))
        self.update()

    def set_tool_crashed(self, crashed):
        # the tool red while it collides
        if crashed != self.tool_crashed:
            self.tool_crashed = crashed
            if self.tool is not None:
                self.tool.setColor(self.tool_color())
                self.update()

    def set_timeline(self, timeline):
        # the moves of the simulation (Backend/simulation.py), None hides them
        self.timeline = timeline if timeline is not None and timeline.runs else None
        if self.timeline is None:
            if self.path is not None:
                self.path.hide()
                self.path_tip.hide()
            return
        if self.path is None:
            self.path = gl.GLLinePlotItem(width=PATH_WIDTH, mode="lines", glOptions=line_options())
            self.path_tip = gl.GLLinePlotItem(width=PATH_WIDTH, mode="lines", glOptions=line_options())
            for item in (self.path, self.path_tip):
                item.setDepthValue(1) # after the part, before the tool
                self.addItem(item)
        self.path_ends = np.stack((timeline.starts, timeline.ends), axis=1).reshape(-1, 3).astype(np.float32)
        self.path_colors = self.rgba(np.repeat(path_colors()[timeline.kinds], 2, axis=0))
        self.path_done = 0
        self.show_path()
        self.path_tip.hide()

    def set_path_visible(self, visible):
        self.path_visible = visible
        if self.timeline is not None:
            self.show_path()
            self.path_tip.setVisible(visible and self.path_done < len(self.timeline.kinds))

    def set_removal(self, removal):
        # the stock the simulation cuts (Backend/materialRemoval.py), None: the finished shapes, with update_visu
        self.removal = removal
        self.removal_timer.stop()
        if removal is None:
            if self.height_map is not None:
                self.height_map.set_removal(None)
                self.height_map.hide()
            return
        if self.height_map is None:
            self.height_map = HeightMapItem(LIGHT, AMBIENT, rgb(Colors.stock), rgb(Colors.floor), self.solid_options())
            self.addItem(self.height_map)
        self.height_map.set_removal(removal)
        self.height_map.show()

    def remove_material(self):
        # cuts up to the time of the simulation, after a long jump in several pictures, so that the app doesn't wait
        if self.removal is None or not self.isVisible() or self.removal.tip is None:
            return
        if not self.removal.finished():
            if not self.removal.work(REMOVAL_TIME):
                self.removal_timer.start(1)
            self.update()

    @staticmethod
    def solid_options():
        # pushed back a little in depth: with the zero on top of the stock the XY grid lies exactly on its surface
        return {**line_options(), GL.GL_POLYGON_OFFSET_FILL: True, "glPolygonOffset": (1, 2)}

    def show_path(self):
        # the lines of the moves that have run, not the ones ahead
        count = 2 * self.path_done
        if count:
            self.path.setData(pos=self.path_ends[:count], color=self.path_colors[:count])
        self.path.setVisible(self.path_visible and count > 0)

    def set_simulation_state(self, state):
        # how far the moves have run, the tool itself is set with set_tool
        if self.timeline is None or state is None:
            return
        if self.removal is not None:
            self.removal.go_to(state)
            self.remove_material()
        if state.segment != self.path_done:
            self.path_done = state.segment
            self.show_path()
        if state.segment < len(self.timeline.kinds):
            color = path_colors()[self.timeline.kinds[state.segment]]
            self.path_tip.setData(pos=np.array([self.timeline.starts[state.segment], state.part]), color=(*color, 1.0))
            self.path_tip.setVisible(self.path_visible)
        else:
            self.path_tip.hide()

    def hide_air(self):
        self.air_source = None
        if self.air is not None:
            self.air.hide()

    def show_air(self, triangles, source):
        if len(triangles) == 0:
            self.hide_air()
            return
        self.air_source, self.air_light = np.repeat(source, 3), np.repeat(shading(triangles), 3)[..., np.newaxis]
        data = dict(vertexes=triangles.reshape(-1, 3).astype(np.float32),
                    faces=np.arange(3 * len(triangles), dtype=np.uint32).reshape(-1, 3), vertexColors=self.air_colors())
        if self.air is None:
            # only the faces towards the camera, so that the color is even
            options = {**line_options(), GL.GL_BLEND: True, GL.GL_CULL_FACE: True,
                       "glBlendFuncSeparate": (GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA, GL.GL_ZERO, GL.GL_ONE)} # the picture stays opaque
            self.air = gl.GLMeshItem(smooth=True, computeNormals=False, glOptions=options, **data)
            self.air.setDepthValue(6) # after the part and the tool, they are seen through it
            self.addItem(self.air)
        else:
            self.air.setMeshData(**data)
            self.air.show()

    def air_colors(self):
        colors = np.where(np.isin(self.air_source, list(self.highlighted))[:, np.newaxis], rgb(Colors.hover), rgb(Colors.active))
        return self.rgba(colors * self.air_light, AIR_ALPHA)

    def set_highlighted(self, rows):
        # cycles in the color hover (empty for none), only the colors change
        if rows == self.highlighted:
            return
        self.highlighted = rows
        if self.mesh is not None and self.colors is not None and len(self.colors):
            self.mesh.opts["meshdata"].setVertexColors(self.rgba(self.highlight_colors()))
            self.mesh.meshDataChanged()
            self.mesh.update()
        if self.air_source is not None:
            self.air.opts["meshdata"].setVertexColors(self.air_colors())
            self.air.meshDataChanged()
            self.air.update()

    def highlight_colors(self):
        if not self.highlighted or self.colors is None:
            return self.colors
        colors = self.colors.copy()
        where = np.isin(self.source, list(self.highlighted))
        colors[where] = rgb(Colors.hover) * self.light[where]
        return colors

    @staticmethod
    def rgba(colors, alpha = 1.0):
        return np.column_stack((colors, np.full(len(colors), alpha))).astype(np.float32)

    def show_mesh(self, vertices, faces, colors):
        if len(faces) == 0: # the cuts removed the whole block
            self.triangles = None
            if self.mesh is not None:
                self.mesh.hide()
            return
        self.triangles = np.asarray(vertices, dtype=float)[faces]
        data = dict(vertexes=vertices.astype(np.float32), faces=faces.astype(np.uint32),
                    vertexColors=self.rgba(colors))
        if self.mesh is None:
            self.mesh = gl.GLMeshItem(smooth=True, computeNormals=False, glOptions=self.solid_options(), **data)
            self.addItem(self.mesh)
        else:
            self.mesh.setMeshData(**data)
            self.mesh.show()

    def fit_camera(self, stock):
        self.fitted_stock = stock
        center = QVector3D(stock.x_min + stock.x_size / 2, stock.y_min + stock.y_size / 2,
                           (stock.z_top + stock.z_bottom) / 2)
        size = float(np.linalg.norm((stock.x_size, stock.y_size, stock.z_top - stock.z_bottom)))
        if self.machine_shown:
            self.show_axes(size) # the camera keeps showing the machine
            return
        self.setCameraPosition(pos=center, distance=2.3 * size, elevation=40, azimuth=-65)
        self.show_axes(size)

    def show_axes(self, size):
        # X red, Y green, Z blue at the workpiece zero, drawn over the part
        for item in self.axes:
            self.removeItem(item)
        options = {GL.GL_DEPTH_TEST: False, GL.GL_BLEND: False}
        length = 0.12 * size
        self.axes = []
        for direction, color in (((1, 0, 0), (0.85, 0.1, 0.1, 1)), ((0, 1, 0), (0.1, 0.6, 0.1, 1)), ((0, 0, 1), (0.1, 0.1, 0.9, 1))):
            line = gl.GLLinePlotItem(pos=np.array([(0, 0, 0), direction], dtype=float) * length, color=color, width=2,
                                     antialias=False, glOptions=options)
            line.setDepthValue(10) # after the mesh
            self.addItem(line)
            self.axes.append(line)
