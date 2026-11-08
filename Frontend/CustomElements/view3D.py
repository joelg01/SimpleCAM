import math

import numpy as np
from OpenGL import GL
from PySide6.QtGui import QSurfaceFormat, QVector3D
import pyqtgraph.opengl as gl

from Frontend.CustomElements.gridScene import GridScene
from Frontend.colors import Colors


COLOR_TOP = np.array([0.80, 0.82, 0.85]) # surface of the stock
COLOR_DEEP = np.array([0.42, 0.48, 0.60]) # lowest floors, so that depths can be told apart
COLOR_ACTIVE = np.array([1.00, 0.55, 0.15]) # area of the selected cycle
LIGHT = np.array([0.35, -0.45, 0.82]) # direction to the light, baked into the vertex colors
AMBIENT = 0.40
# brightness of the outer faces of the block: -Y, +X, +Y, -X
SIDE_SHADES = (0.72, 0.60, 0.50, 0.55)
# grid of the planes, the same look as in the 2D views (GridScene), it grows and gets coarser with the distance of the camera
GRID_STEP = 10 # up close, 10 times coarser from every GRID_COARSER_DISTANCE times 10
GRID_COARSER_DISTANCE = 500
GRID_SIZE_STEP = 500 # the half size of the grid is a multiple of this, so it isn't rebuilt on every zoom step
GRID_SIZE_MAX = GridScene.SIZE // 2
GRID_COLOR = (200 / 255, 200 / 255, 200 / 255, 1)
GRID_WIDTH = 0.75
AXIS_COLOR = (0, 0, 0, 1)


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


def grid_lines(size, step):
    # line ends of the grids on the XY, XZ and YZ planes
    plane = plane_grid(size, step)
    zeros = np.zeros(len(plane))
    return np.vstack((np.column_stack((plane[:, 0], plane[:, 1], zeros)),
                      np.column_stack((plane[:, 0], zeros, plane[:, 1])),
                      np.column_stack((zeros, plane[:, 0], plane[:, 1]))))


def axis_lines(size):
    return np.array([(-size, 0, 0), (size, 0, 0), (0, -size, 0), (0, size, 0), (0, 0, -size), (0, 0, size)], dtype=float)


def smoothed(values, radius = 2):
    # average over the neighboring grid points
    padded = np.pad(values, radius, mode="edge")
    size = 2 * radius + 1
    return np.lib.stride_tricks.sliding_window_view(padded, (size, size)).mean(axis=(2, 3))


def surface_mesh(height_map, z_top, z_bottom):
    # vertices, faces and vertex colors of the top surface (height grid)
    x, y, z, highlight = height_map
    grid_x, grid_y = np.meshgrid(x, y, indexing="ij")
    vertices = np.column_stack((grid_x.ravel(), grid_y.ravel(), z.ravel()))

    index = np.arange(z.size).reshape(z.shape)
    a, b, c, d = index[:-1, :-1].ravel(), index[1:, :-1].ravel(), index[1:, 1:].ravel(), index[:-1, 1:].ravel()
    faces = np.vstack((np.column_stack((a, b, c)), np.column_stack((a, c, d))))
    # a cut through the whole stock leaves a real hole
    faces = faces[(vertices[faces, 2] > z_bottom + 1e-6).any(axis=1)]

    slope_x, slope_y = np.gradient(z, x, y)
    # smoothed, because the steps of the grid along a curved wall would shade as noise
    normals = np.dstack((-smoothed(slope_x), -smoothed(slope_y), np.ones(z.shape)))
    normals /= np.linalg.norm(normals, axis=2, keepdims=True)
    light = LIGHT / np.linalg.norm(LIGHT)
    shade = AMBIENT + (1 - AMBIENT) * np.clip(normals @ light, 0, 1)

    depth = (z_top - z) / (z_top - z_bottom)
    colors = COLOR_TOP + (COLOR_DEEP - COLOR_TOP) * depth[..., np.newaxis]
    colors[highlight] = COLOR_ACTIVE
    colors = colors * shade[..., np.newaxis]
    return vertices, faces, colors.reshape(-1, 3)


def side_meshes(height_map, z_bottom):
    # vertices, faces and vertex colors of the four outer faces of the block, each from the surface down to z_bottom
    x, y, z, _ = height_map
    edges = ((x, np.full(len(x), y[0]), z[:, 0]), (np.full(len(y), x[-1]), y, z[-1, :]),
             (x, np.full(len(x), y[-1]), z[:, -1]), (np.full(len(y), x[0]), y, z[0, :]))
    all_vertices, all_faces, all_colors = [], [], []
    offset = 0
    for (edge_x, edge_y, edge_z), side_shade in zip(edges, SIDE_SHADES):
        count = len(edge_x)
        upper = np.column_stack((edge_x, edge_y, edge_z))
        lower = np.column_stack((edge_x, edge_y, np.full(count, z_bottom)))
        first = np.arange(count - 1)
        faces = np.vstack((np.column_stack((first, first + 1, first + count)),
                           np.column_stack((first + 1, first + count + 1, first + count))))
        all_vertices.append(np.vstack((upper, lower)))
        all_faces.append(faces + offset)
        all_colors.append(np.tile(COLOR_TOP * side_shade, (2 * count, 1)))
        offset += 2 * count
    return np.vstack(all_vertices), np.vstack(all_faces), np.vstack(all_colors)


class View3D(gl.GLViewWidget):
    """Solid view of the part: the stock with the cuts of all cycles up to the selected one removed."""

    def __init__(self):
        super().__init__()
        surface_format = QSurfaceFormat()
        surface_format.setSamples(4) # smooth edges
        self.setFormat(surface_format)
        self.setBackgroundColor(Colors.background_panel)
        self.opts["fov"] = 35
        self.setToolTip("Left mouse: rotate    Ctrl + left or middle mouse: move    Wheel: zoom")
        self.mesh = None
        self.fitted_stock = None # stock the camera was last fitted to
        self.axes = []
        self.setCameraPosition(distance=800, elevation=40, azimuth=-65) # the grid, until there is a part to fit to
        self.grid_size, self.grid_step = self.needed_grid()
        self.grid = gl.GLLinePlotItem(pos=grid_lines(self.grid_size, self.grid_step), color=GRID_COLOR, width=GRID_WIDTH,
                                      mode="lines", glOptions=line_options())
        self.addItem(self.grid)
        # a tiny depth bias, so the axes stay black where grid lines cross them, as in the 2D views
        self.axis_lines = gl.GLLinePlotItem(pos=axis_lines(self.grid_size), color=AXIS_COLOR, width=1, mode="lines",
                                            glOptions=line_options(depth_range=(0, 0.999999)))
        self.addItem(self.axis_lines)

    def set_grid_visible(self, visible):
        # the grid with its axes, the small colored marker at the workpiece zero stays
        for item in (self.grid, self.axis_lines):
            item.show() if visible else item.hide()

    def needed_grid(self):
        # half size of the grid that reaches past the edges of the view from the current camera, and its line distance
        center = self.opts["center"]
        distance = self.opts["distance"]
        reach = max(abs(center.x()), abs(center.y()), abs(center.z())) + 1.5 * distance
        size = min(max(math.ceil(reach / GRID_SIZE_STEP), 1) * GRID_SIZE_STEP, GRID_SIZE_MAX)
        coarser = max(0, math.floor(math.log10(max(distance, 1) / GRID_COARSER_DISTANCE)) + 1)
        return size, min(GRID_STEP * 10 ** coarser, size) # not wider than the grid, it would have no lines

    def paintGL(self):
        grid = self.needed_grid()
        if grid != (self.grid_size, self.grid_step):
            self.grid_size, self.grid_step = grid
            self.grid.setData(pos=grid_lines(*grid))
            self.axis_lines.setData(pos=axis_lines(self.grid_size))
        super().paintGL()

    def orbit(self, azim, elev):
        # the block has no underside, keep the camera above the horizon
        elev = np.clip(self.opts["elevation"] + elev, 0, 90) - self.opts["elevation"]
        super().orbit(azim, elev)

    def update_visu(self, handler, library):
        program = handler.get_active_program()
        cuts = program.cuts(library)
        stock = program.stock_block(cuts)
        if stock is None:
            self.fitted_stock = None
            if self.mesh is not None:
                self.mesh.hide()
            return
        height_map = stock.carve(cuts, handler.active_cycle_index)
        self.show_mesh(height_map, stock)
        if not stock.same_block(self.fitted_stock):
            self.fit_camera(stock)

    def show_mesh(self, height_map, stock):
        vertices, faces, colors = surface_mesh(height_map, stock.z_top, stock.z_bottom)
        side_vertices, side_faces, side_colors = side_meshes(height_map, stock.z_bottom)
        data = dict(vertexes=np.vstack((vertices, side_vertices)).astype(np.float32),
                    faces=np.vstack((faces, side_faces + len(vertices))).astype(np.uint32),
                    vertexColors=np.column_stack((np.vstack((colors, side_colors)),
                                                  np.ones(len(vertices) + len(side_vertices)))).astype(np.float32))
        if self.mesh is None:
            # pushed back a little in depth: with the zero on top of the stock the XY grid lies exactly on its surface
            options = {**line_options(), GL.GL_POLYGON_OFFSET_FILL: True, "glPolygonOffset": (1, 2)}
            self.mesh = gl.GLMeshItem(smooth=True, computeNormals=False, glOptions=options, **data)
            self.addItem(self.mesh)
        else:
            self.mesh.setMeshData(**data)
            self.mesh.show()

    def fit_camera(self, stock):
        self.fitted_stock = stock
        center = QVector3D(stock.x_min + stock.x_size / 2, stock.y_min + stock.y_size / 2,
                           (stock.z_top + stock.z_bottom) / 2)
        size = float(np.linalg.norm((stock.x_size, stock.y_size, stock.z_top - stock.z_bottom)))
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
