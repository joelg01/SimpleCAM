import math

import numpy as np
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPolygonF, QTransform
from PySide6.QtCore import Qt, Signal, QPoint, QPointF
from PySide6.QtWidgets import QGraphicsEllipseItem, QGraphicsItem, QGraphicsPathItem, QGraphicsPolygonItem, \
    QGraphicsRectItem, QGraphicsView

from Backend.contours import surface_at
from Backend.i18n import tr
from Frontend.colors import Colors
from Frontend.CustomElements.toolpathItem import ToolpathItem
from Backend.profilePath import PathError
from Backend.rotaryFrame import IDENTITY
from Backend.solid import silhouette, stock_silhouette


TURNED_COLOR = (190, 120, 255) # cycles milled with the rotary axes turned, seen in the coordinates of the part
HANDLE_SIZE = 8 # px, a handle on each point of the selected cycle, the same size at every zoom
HANDLE_PICK = 10 # px from the center of a handle that still grab it, more than the handle itself to hit it easily
DRAG_START = 3 # px the mouse has to move before a handle moves, a click must not move the point
SNAP_DISTANCE = 8 # px to another point that snaps to it
GRID_SNAPS = (0.1, 0.5, 1, 5, 10, 50, 100) # mm, the finest one that is at least GRID_SNAP_PIXELS on screen
GRID_SNAP_PIXELS = 6
HOVER_COLOR = (255, 110, 0) # outline of the cycle under the mouse here or in the cycle list, orange like the sketches
# the axes of the part a view shows (right, up) and the one it looks along
VIEW_AXES = {"xy": (np.array([1.0, 0, 0]), np.array([0, 1.0, 0])), "xz": (np.array([1.0, 0, 0]), np.array([0, 0, 1.0]))}
VIEW_NORMAL = {"xy": np.array([0, 0, 1.0]), "xz": np.array([0, 1.0, 0])}
PROGRAM_AXES = np.eye(3)
IN_PLANE = 1e-6 # largest part of a direction along the line of sight that still counts as lying in the view
AXIS_NAMES = "XYZ"
TOOL_COLOR = (20, 150, 60) # the tool of the machine at its live position (machine page) or of the simulation
TOOL_LENGTH = 30 # mm of the tool drawn above its tip
DRAWING_COLOR = (40, 40, 40) # the elements of a DXF drawing
CONTOUR_COLOR = QColor(255, 0, 0) # its chosen contours, with their direction
CONTOUR_PICK = 8 # px between the mouse and an element of a drawing that still pick it
EDGE_ON = 0.05 # a drawing seen flatter than this part of its size can't be picked, its elements lie over each other


def in_view(frame, direction, view):
    # whether a direction of the program lies in the plane of a view, so a drag there moves it without guessing
    return abs((frame.rotation @ direction) @ VIEW_NORMAL[view]) < IN_PLANE


def point_directions(frame, view):
    # the program axes a point handle moves along in a view: X and Y where the view shows both. A turned cycle whose
    # X and Y no view shows both (tilted with B) moves each one in the view that shows it, nothing else is clear
    shown = [axis for axis in (0, 1) if in_view(frame, PROGRAM_AXES[axis], view)]
    if len(shown) == 2:
        return shown
    if any(all(in_view(frame, PROGRAM_AXES[axis], other) for axis in (0, 1)) for other in VIEW_AXES):
        return [] # the other view shows the whole plane of the cycle
    return shown


def to_view(part, view):
    return float(part[0]), float(part[1] if view == "xy" else part[2])


def to_part(frame, program):
    return frame.point + frame.rotation @ np.asarray(program, dtype=float)


def drawing_map(cycle, frame, view):
    # 2 x 4 matrix from the points (x, y, 1, height) of a drawing (CycleDxfDrawing) to (right, up) in a view
    matrix, offset = cycle.placement()
    rows = [0, 1 if view == "xy" else 2]
    start = to_part(frame, (*offset, cycle.value("Z")))
    return np.column_stack((frame.rotation[rows, :2] @ matrix, start[rows],
                            frame.rotation[rows, 2] * cycle.value("SCALE")))


class DrawingItem(QGraphicsPathItem):
    """The lines of a drawing. The mouse doesn't find it as an item (its shape would be the areas inside the contours),
    VisualizationView.drawing_element_at measures the distance to its elements."""
    def __init__(self, path):
        super().__init__(path)
        # Qt would take it from the empty shape, then the lines aren't painted again after something over them changed.
        # The pen is a few px wide, a px is at most 1 mm (scaleView)
        self._bounds = path.controlPointRect().adjusted(-4, -4, 4, 4)

    def boundingRect(self):
        return self._bounds

    def shape(self):
        return QPainterPath()


class VisualizationView(QGraphicsView):
    scaleChanged = Signal(float)  # emit current zoom factor
    hScrollChanged = Signal(int)
    cycleClicked = Signal(int) # index of the cycle clicked in the view (a click, not a pan)
    cycleHovered = Signal(int) # index of the cycle under the mouse, -1 for none
    # an element of a drawing clicked: index of its cycle, the element (-1: beside all of them, the choice is cleared),
    # True to add it to the chosen contours (Ctrl), True for only this element instead of its contour
    elementClicked = Signal(int, int, bool, bool)
    # dragging a handle of the selected cycle: True for the floor or the top, the index of the handle (Cycle.drag_handle
    # or drag_z), its new program X and Y (or Z as the second value) and True if the whole cycle moves with it (Shift)
    pointDragStarted = Signal(bool)
    pointDragged = Signal(bool, int, float, float, bool)
    pointDragFinished = Signal()
    pointDragCancelled = Signal()

    def __init__(self, scene_class, grid_step=10):
        super().__init__()

        # --- Scene setup ---
        self.scene = scene_class(grid_step=grid_step)
        self.setScene(self.scene)

        # --- View setup ---
        self._zoom = 2.0
        self._press_pos = QPoint()
        self._syncing = False
        self.setRenderHint(QPainter.Antialiasing)
        self.setStyleSheet(f"background-color: {Colors.canvas};")

        # Enable panning
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        # moving is done by dragging, the scene is too large for scroll bars to be of use
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self._centered = False
        self.viewport().setCursor(Qt.OpenHandCursor)
        # moves without a pressed button too: the cursor over a handle and the cycle under the mouse
        self.viewport().setMouseTracking(True)
        self.editable = True # False: no handles, the views only show the program (machine page)
        self._tool = None # (tip on the part, axis up the tool, radius) of the machine's tool, None: not drawn
        self._tool_items = []
        self.tool_hint = tr("Tool of the machine") # tooltip of the tool
        self._timeline = None # moves of the simulation (Backend/simulation.py), None: not drawn
        self._state = None # how far they have run
        self._path_item = None
        self._path_visible = True
        self._preview = None # (cycle, tool radius) drawn over the program, not part of it (single cycle, machine page)
        self._preview_items = []
        self._drag = None # the handle being dragged: point index, its start in program coordinates, press position
        self._snap_points = [] # (x, y, cycle index, point index) of the shown cycles, for snapping
        self._handles = [] # the handles of the selected cycle: kind, index, program point, directions, frame
        self._handle_points = [] # (x, y) of the handles in the view, in the order of _handles
        self._active_index = -1
        self._hovered = -1 # the cycle under the mouse in this view, as last emitted
        self._highlighted = frozenset() # rows of the cycles outlined, hovered here or in the cycle list
        self._highlight_item = None
        self._highlight_lines = None # the lines of a highlighted drawing
        self._drawings = {} # index of a shown drawing: (its Drawing, drawing_map)
        self._active_drawing = False # whether the selected cycle is one of them
        self._handler = None # the MainPageHandler of the last update_visu
        self._pick_rows = None # while a contour for a path is chosen: the drawings it can be from, clicks do nothing else
        self.horizontalScrollBar().valueChanged.connect(self._emit_hscroll)

    def resizeEvent(self, event):
        self._syncing = True # each view keeps its own center, syncing here would move the other one before it is resized
        super().resizeEvent(event)
        self._syncing = False

    def showEvent(self, event):
        super().showEvent(event)
        if not self._centered: # the origin starts in the middle, once the view has its size
            self._centered = True
            self.centerOn(0, 0)

    # --- Zoom on the cursor ---
    def wheelEvent(self, event):
        steps = event.angleDelta().y() / 120 # a notch of the wheel, touchpads send fractions
        if steps == 0:
            return
        # the point under the cursor stays there. The other view zooms by the same factor and then takes the
        # horizontal position of this one, so X stays aligned in both
        cursor = event.position().toPoint()
        anchor = self.mapToScene(cursor)
        factor = self.scaleView(1.25 ** steps)
        if factor == 1:
            return
        moved = self.mapFromScene(anchor) - cursor
        self._syncing = True
        self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() + moved.x())
        self.verticalScrollBar().setValue(self.verticalScrollBar().value() + moved.y())
        self._syncing = False
        self.scaleChanged.emit(factor)
        self.hScrollChanged.emit(self.horizontalScrollBar().value())

    def scaleView(self, factor):
        # zoom limited to 1..50, returns the factor applied. Around the middle of the view and without syncing the
        # scroll position, wheelEvent places it
        new_zoom = min(max(self._zoom * factor, 1), 50)
        factor = new_zoom / self._zoom
        if factor != 1:
            self._zoom = new_zoom
            self._syncing = True
            self.scale(factor, factor)
            self._syncing = False
        return factor

    def _emit_hscroll(self, value):
        if not self._syncing:
            self.hScrollChanged.emit(value)

    def setHScroll(self, value):
        if self._syncing:
            return
        self._syncing = True
        self.horizontalScrollBar().setValue(value)
        self._syncing = False

    def handle_at(self, pos):
        # the index of the nearest handle within HANDLE_PICK px of a viewport position, None if there is none
        best, best_distance = None, HANDLE_PICK
        for index, point in enumerate(self._handle_points):
            if point is None:
                continue
            center = self.mapFromScene(QPointF(point[0], -point[1]))
            distance = math.hypot(center.x() - pos.x(), center.y() - pos.y())
            if distance < best_distance or (best is None and distance == best_distance): # the first of equal ones
                best, best_distance = index, distance
        return best

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press_pos = event.position().toPoint()
            point = self.handle_at(self._press_pos)
            if point is not None:
                # a handle: drag the point instead of panning
                handle = self._handles[point]
                self._drag = {"handle": handle, "press": self.mapToScene(self._press_pos), "moved": False}
                self.pointDragStarted.emit(handle["kind"] == "z")
                return
            handle = self.drawing_handle_at(self._press_pos)
            if handle is not None:
                # a line of the selected drawing: moves the drawing, without moving the mouse it chooses the contour
                self._drag = {"handle": handle, "press": self.mapToScene(self._press_pos), "moved": False}
                self.pointDragStarted.emit(False)
                return
            self.viewport().setCursor(Qt.ClosedHandCursor)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        if self._drag is not None:
            if not self._drag["moved"] and (pos - self._press_pos).manhattanLength() < DRAG_START:
                return
            if not self._drag["moved"]:
                self._drag["moved"] = True
                self.viewport().setCursor(Qt.ClosedHandCursor)
            whole = bool(event.modifiers() & Qt.ShiftModifier)
            snap = not event.modifiers() & Qt.AltModifier
            handle = self._drag["handle"]
            moved = self.mapToScene(pos) - self._drag["press"]
            right, up = VIEW_AXES[self.scene.Axes]
            shift = moved.x() * right - moved.y() * up # on the part, the scene is flipped
            # the program point follows the mouse only along the directions the handle moves in this view
            rotation = handle["frame"].rotation
            program = handle["program"] + sum((shift @ (rotation @ d)) * d for d in handle["directions"])
            if handle["kind"] == "size":
                # a size: only the distance along its ray counts
                size = handle["size"]
                value = self.snapped_size(handle, program) if snap else size.value_at(program[0], program[1])
                x, y = size.point(value)
                self.pointDragged.emit(False, handle["index"], round(x, 3), round(y, 3), whole)
                return
            if snap:
                program = self.snapped(handle, program, whole)
            if handle["kind"] == "z":
                self.pointDragged.emit(True, handle["index"], 0.0, round(float(program[2]), 3), whole)
            else:
                self.pointDragged.emit(False, handle["index"], round(float(program[0]), 3), round(float(program[1]), 3),
                                       whole)
            return
        if not event.buttons():
            # the cursor tells whether a press would move a point or pan the view
            if self.handle_at(pos) is not None:
                cursor = Qt.CrossCursor
            elif self.drawing_element_at(pos, self.pickable_rows()) is not None:
                cursor = Qt.PointingHandCursor # a click chooses the contour
            else:
                cursor = Qt.OpenHandCursor
            self.viewport().setCursor(cursor)
            self.emit_hovered(self.cycle_at(pos))
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self.emit_hovered(-1)
        super().leaveEvent(event)

    def cycle_at(self, pos):
        # the topmost cycle painted under a viewport position, -1 for none (the stock can't be picked)
        for item in self.items(pos):
            if item.data(0) is not None:
                return item.data(0)
        found = self.drawing_element_at(pos, self._drawings)
        return -1 if found is None else found[0]

    def pickable_rows(self):
        # the drawings whose contours a click chooses
        if self._pick_rows is not None:
            return self._pick_rows
        return [self._active_index] if self._active_drawing and self.editable else []

    def drawing_handle_at(self, pos):
        # the handle of the selected drawing if one of its lines is at a viewport position, else None
        if not self._active_drawing or not self.editable or self.drawing_element_at(pos, [self._active_index]) is None:
            return None
        return next((handle for handle in self._handles if handle["kind"] == "point"), None)

    def drawing_element_at(self, pos, rows):
        # (index of the cycle, element) of the drawings of rows nearest to a viewport position, None beside all of them
        point = self.mapToScene(pos)
        point = np.array([point.x(), -point.y()])
        best, best_distance = None, CONTOUR_PICK / self.transform().m11()
        for row in rows:
            if row not in self._drawings:
                continue
            drawing, matrix = self._drawings[row]
            size = np.linalg.norm(matrix[:, 0]) * np.linalg.norm(matrix[:, 1])
            if abs(np.linalg.det(matrix[:, :2])) <= EDGE_ON * size:
                continue
            starts, ends, owners = drawing.pieces()
            if not len(owners):
                continue
            heights = drawing.piece_heights()
            steps = (ends - starts) @ matrix[:, :2].T
            starts = starts @ matrix[:, :2].T + matrix[:, 2] + heights[:, None] * matrix[:, 3]
            along = np.sum((point - starts) * steps, axis=1) / np.maximum(np.sum(steps ** 2, axis=1), 1e-12)
            distances = np.linalg.norm(starts + np.clip(along, 0, 1)[:, None] * steps - point, axis=1)
            # the upper and lower edge of a wall of a part lie on each other: the lower one is its floor
            near = np.flatnonzero(distances <= distances.min() + 1e-4)
            nearest = int(near[np.argmin(heights[near])])
            if distances[nearest] < best_distance:
                best, best_distance = (row, int(owners[nearest])), distances[nearest]
        return best

    def surface_under(self, pos):
        # an element around the surface of the selected part at a viewport position, -1 without one or seen from the side
        if not self._active_drawing or self._active_index not in self._drawings:
            return -1
        drawing, matrix = self._drawings[self._active_index]
        size = np.linalg.norm(matrix[:, 0]) * np.linalg.norm(matrix[:, 1])
        if np.linalg.norm(matrix[:, 3]) > 1e-6 or abs(np.linalg.det(matrix[:, :2])) <= EDGE_ON * size:
            return -1
        point = self.mapToScene(pos)
        return surface_at(drawing, np.linalg.solve(matrix[:, :2], np.array([point.x(), -point.y()]) - matrix[:, 2]))

    def emit_hovered(self, index):
        if index != self._hovered:
            self._hovered = index
            self.cycleHovered.emit(index)

    def set_highlighted(self, rows):
        # outline cycles, empty for none
        if rows != self._highlighted:
            self._highlighted = rows
            self.paint_highlight()

    @staticmethod
    def has_area(item):
        # the parts of a cycle the outline goes around: filled areas and wide strokes (a slot as wide as the tool),
        # not the thin lines of its walls and arrows, they would add a second outline
        brush = getattr(item, "brush", None)
        brush = brush() if callable(brush) else brush
        if brush is not None and brush.style() != Qt.NoBrush:
            return True
        pen = getattr(item, "pen", None)
        return callable(pen) and not pen().isCosmetic()

    @staticmethod
    def area_path(item):
        # the area of an item without its thin outline: shape() adds a cosmetic pen as a stroke one unit (1 mm) wide,
        # which would put extra lines around and inside the area. A wide stroke is the area itself
        pen = getattr(item, "pen", None)
        if callable(pen) and not pen().isCosmetic():
            return item.shape()
        path = QPainterPath()
        if isinstance(item, QGraphicsPathItem):
            return item.path()
        if isinstance(item, QGraphicsPolygonItem):
            path.addPolygon(item.polygon())
            path.closeSubpath()
        elif isinstance(item, QGraphicsEllipseItem):
            path.addEllipse(item.rect())
        elif isinstance(item, QGraphicsRectItem):
            path.addRect(item.rect())
        else:
            return item.shape()
        return path

    def paint_highlight(self):
        # the outline over the shapes of the highlighted cycle, again after every repaint of the scene
        if self._highlight_item is not None:
            self.scene.removeItem(self._highlight_item)
            self._highlight_item = None
        if self._highlight_lines is not None:
            self.scene.removeItem(self._highlight_lines)
            self._highlight_lines = None
        if not self._highlighted:
            return
        lines = QPainterPath()
        for item in self.scene.items():
            if item.data(0) in self._highlighted and isinstance(item, DrawingItem):
                lines.addPath(item.path())
        if not lines.isEmpty():
            self._highlight_lines = self.add_lines(lines, QColor(*HOVER_COLOR), 2.5, 900, DrawingItem)
        outline = QPainterPath()
        for item in self.scene.items():
            if item.data(0) in self._highlighted and self.has_area(item):
                # a union keeps the fill rule of each shape (a turned cut is filled even-odd), one outline around all
                outline = outline.united(item.mapToScene(self.area_path(item)))
        if outline.isEmpty():
            return # not shown, e.g. after the selected cycle
        outline = outline.simplified() # drops seams without area, e.g. along the middle of a slot
        pen = QPen(QColor(*HOVER_COLOR))
        pen.setCosmetic(True)
        pen.setWidthF(2.5)
        self._highlight_item = QGraphicsPathItem(outline)
        self._highlight_item.setPen(pen)
        self._highlight_item.setBrush(QColor(*HOVER_COLOR, 50))
        self._highlight_item.setZValue(900) # above the cycles, below the handles
        self._highlight_item.setAcceptedMouseButtons(Qt.NoButton)
        self.scene.addItem(self._highlight_item)

    def keyPressEvent(self, event):
        if self._drag is not None and event.key() == Qt.Key_Escape:
            self._drag = None # back to where it started
            self.pointDragCancelled.emit()
            return
        super().keyPressEvent(event)

    def grid_step(self):
        scale = self.transform().m11() # px per mm
        return next((step for step in GRID_SNAPS if step * scale >= GRID_SNAP_PIXELS), GRID_SNAPS[-1])

    def snapped(self, handle, program, whole):
        # a point of another cycle (or the stock corners, the zero) within SNAP_DISTANCE px, else the grid. Distances
        # count only along the directions the handle moves: the side view of an unturned cycle snaps heights only
        frame, directions = handle["frame"], handle["directions"]
        family = "z" if handle["kind"] == "z" else "point"
        seen = [frame.rotation @ d for d in directions] # the directions on the part, in the plane of the view
        part = to_part(frame, program)
        best, best_distance = None, SNAP_DISTANCE / self.transform().m11()
        for point, cycle, kind, index in self._snap_points:
            if kind not in (family, None):
                continue
            if cycle == self._active_index and (whole or index == handle["index"]):
                continue # the moving points themselves
            along = [(point - part) @ w for w in seen]
            distance = math.hypot(*along)
            if distance <= best_distance:
                best, best_distance = along, distance
        if best is not None:
            return program + sum(a * d for a, d in zip(best, directions))
        step = self.grid_step()
        for d in directions: # program axes, each one at a round value
            program = program + (round((program @ d) / step) * step - program @ d) * d
        return program

    def snapped_size(self, handle, program):
        # the value of a size handle: that of a point of another cycle within SNAP_DISTANCE px (the zero, the stock
        # corners), else a round value at the step of the grid
        size, frame, view = handle["size"], handle["frame"], self.scene.Axes
        x, y = to_view(to_part(frame, program), view)
        best, best_distance = None, SNAP_DISTANCE / self.transform().m11()
        for point, cycle, kind, index in self._snap_points:
            if kind not in ("point", None) or cycle == self._active_index:
                continue # its own points lie on the ray, the center would make it 0
            px, py = to_view(point, view)
            distance = math.hypot(px - x, py - y)
            if distance <= best_distance:
                best, best_distance = point, distance
        if best is not None:
            return size.value_at(*frame.to_program(best)[:2])
        step = self.grid_step()
        return round(size.value_at(program[0], program[1]) / step) * step

    def mouseReleaseEvent(self, event):
        if self._drag is not None and event.button() == Qt.LeftButton:
            moved, self._drag = self._drag["moved"], None
            self.pointDragFinished.emit()
            if moved or self.handle_at(self._press_pos) is not None:
                self.viewport().setCursor(Qt.OpenHandCursor)
                return
        self.viewport().setCursor(Qt.OpenHandCursor)
        super().mouseReleaseEvent(event)
        # a click without panning selects the topmost cycle under the mouse
        pos = event.position().toPoint()
        if event.button() != Qt.LeftButton or (pos - self._press_pos).manhattanLength() > 4:
            return
        # the elements of the selected drawing first, they lie over the cycles made from them
        add = bool(event.modifiers() & Qt.ControlModifier)
        single = self._handler is not None and self._handler.chooses_line(event)
        found = self.drawing_element_at(pos, self.pickable_rows())
        if found is not None:
            self.elementClicked.emit(*found, add, single)
            return
        if self._pick_rows is not None:
            return
        for item in self.items(pos):
            if item.data(0) is not None:
                self.cycleClicked.emit(item.data(0))
                return
        surface = self.surface_under(pos)
        if surface >= 0:
            self.elementClicked.emit(self._active_index, surface, add, False)
            return
        found = self.drawing_element_at(pos, self._drawings)
        if found is not None:
            self.elementClicked.emit(*found, False, False) # selects the drawing with this contour
        elif self._active_drawing and not add:
            self.elementClicked.emit(self._active_index, -1, False, False)

    def set_tool(self, tool):
        # the tool of the machine: (tip in part coordinates, unit vector up the tool, radius), None hides it. Only its
        # items change, the program isn't drawn again
        self._tool = tool
        self.paint_tool()

    def paint_tool(self):
        for item in self._tool_items:
            self.scene.removeItem(item)
        self._tool_items = []
        if self._tool is None:
            return
        tip, axis, radius = self._tool
        view = self.scene.Axes
        x, y = to_view(tip, view)
        dx, dy = to_view(axis, view)
        pen = QPen(QColor(*TOOL_COLOR), 2)
        pen.setCosmetic(True) # the same width at every zoom
        brush = QBrush(QColor(*TOOL_COLOR, 70))
        if math.hypot(dx, dy) < 1e-6:
            # looking along the tool: its circle
            item = QGraphicsEllipseItem(x - radius, -y - radius, 2 * radius, 2 * radius)
        else:
            # from the side: the outline from the tip up the tool
            length = math.hypot(dx, dy)
            ux, uy = dx / length, dy / length
            nx, ny = -uy * radius, ux * radius
            top_x, top_y = x + dx * TOOL_LENGTH, y + dy * TOOL_LENGTH
            item = QGraphicsPolygonItem(QPolygonF([QPointF(x + nx, -(y + ny)), QPointF(top_x + nx, -(top_y + ny)),
                                                   QPointF(top_x - nx, -(top_y - ny)), QPointF(x - nx, -(y - ny))]))
        item.setPen(pen)
        item.setBrush(brush)
        item.setZValue(1000) # above the program
        item.setToolTip(self.tool_hint)
        self.scene.addItem(item)
        cross = QGraphicsPathItem()
        path = QPainterPath()
        size = max(radius * 0.6, 0.5)
        path.moveTo(x - size, -y)
        path.lineTo(x + size, -y)
        path.moveTo(x, -y - size)
        path.lineTo(x, -y + size)
        cross.setPath(path)
        cross.setPen(pen)
        cross.setZValue(1001)
        self.scene.addItem(cross)
        self._tool_items = [item, cross]

    def set_timeline(self, timeline):
        # the moves of the simulation, None hides them
        self._timeline = timeline
        self._state = None
        self.paint_path()

    def set_simulation_state(self, state):
        # how far the moves have run, the tool itself is set with set_tool
        self._state = state
        if self._path_item is not None and state is not None:
            self._path_item.set_state(state)

    def set_path_visible(self, visible):
        self._path_visible = visible
        if self._path_item is not None:
            self._path_item.setVisible(visible)

    def paint_path(self):
        if self._path_item is not None:
            self.scene.removeItem(self._path_item)
            self._path_item = None
        if self._timeline is None or not self._timeline.runs:
            return
        self._path_item = ToolpathItem(self._timeline, self.scene.Axes)
        if self._state is not None:
            self._path_item.set_state(self._state)
        self._path_item.setVisible(self._path_visible)
        self.scene.addItem(self._path_item)

    def set_preview(self, preview):
        # a cycle that isn't in the program, drawn over it: (cycle, tool radius) or None. Only its items change
        self._preview = preview
        self.paint_preview()

    def paint_preview(self):
        for item in self._preview_items:
            self.scene.removeItem(item)
        self._preview_items = []
        if self._preview is None:
            return
        cycle, tool_radius = self._preview
        before = set(self.scene.items())
        try:
            if self.scene.Axes == "xy":
                cycle.paint_xy(self.scene, tool_radius, True)
            else:
                cycle.paint_xz(self.scene, tool_radius, True)
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            pass # parameters that can't be drawn yet (e.g. while typing)
        self._preview_items = list(set(self.scene.items()) - before)
        for item in self._preview_items:
            item.setZValue(item.zValue() + 500) # above the program, below the tool

    def update_visu(self, handler, library, view_frame = IDENTITY):
        # view_frame: the views show the part in the program coordinates of this Frame, so XY looks along the tool
        self.scene.clear()
        self._drawings = {}
        self._active_drawing = False
        self._highlight_lines = None
        self._tool_items = [] # deleted with the scene, drawn again at the end
        self._preview_items = []
        self._highlight_item = None # deleted with the scene
        self._path_item = None
        program = handler.get_active_program()
        cycles = program.program_array
        if len(cycles) == 0:
            return

        frames = program.frames()
        operation = handler.operation()
        cuts = program.cuts(library, operation)
        if view_frame.turned():
            cuts = [cut and cut._replace(frame=cut.frame.seen_from(view_frame),
                                         copies=tuple(frame.seen_from(view_frame) for frame in cut.copies)) for cut in cuts]
        selected = handler.shown_rows()
        self._pick_rows = handler.pick_rows if self.editable else None
        self._handler = handler
        # a contour can also be taken from a drawing below the selected cycle
        for i in sorted({*range(operation.start, handler.last_shown_index() + 1), *(self._pick_rows or ())}):
            if not cycles[i].enabled and i not in selected:
                continue # turned off, shown only while it is selected to edit it
            tool_radius = program.tool_radius(i, library)
            highlight = i in selected
            painted = set(self.scene.items())
            frame = frames[i].seen_from(view_frame)
            if cycles[i].starts_operation and view_frame.turned():
                self.paint_turned_stock(cycles[i], view_frame, highlight)
            elif cycles[i].reference:
                self.paint_drawing(i, cycles[i], frame, handler, view_frame)
            elif frame.turned():
                if cuts[i] is not None: # a tool change or similar has nothing to show
                    self.paint_turned(cuts[i], frame, cycles[i].helper.set_transparency(highlight))
            else:
                for copy in cycles[i].copies(program.parents(i)): # in every place its patterns put it
                    match self.scene.Axes:
                        case "xy":
                            copy.paint_xy(self.scene, tool_radius, highlight)
                        case "xz":
                            copy.paint_xz(self.scene, tool_radius, highlight)
            for copied in cuts[i].copies if cuts[i] is not None else (): # the copies of a rotary pattern
                self.paint_turned(cuts[i], copied, cycles[i].helper.set_transparency(highlight))
            if cycles[i].starts_operation:
                continue # selecting the stock by a click would hide all cycles, it is drawn below them
            for item in set(self.scene.items()) - painted:
                if not cycles[i].reference or isinstance(item, DrawingItem): # not the arrows on its contours
                    item.setData(0, i) # the cycle index, for selecting it with a click
        self.add_handles(program, frames, handler.active_cycle_index, operation.start, handler.last_shown_index(), view_frame)
        self.paint_highlight()
        self.paint_preview()
        self.paint_path()
        self.paint_tool()
        self.viewport().update()

    def add_handles(self, program, frames, active_index, first_index, last_index, view_frame):
        # handles of the selected cycle: its points and sizes, the floor and the top, each in the views that show the
        # direction it moves in (an unturned cycle: points and sizes in XY, floor and top in XZ). And the points to
        # snap to, on the part: those of the shown cycles, a defined stock and the zero
        cycles = program.program_array
        view = self.scene.Axes
        self._active_index = active_index
        self._snap_points = [(np.zeros(3), -1, None, -1)] # point on the part, cycle, "point"/"z" (None: both), index
        stock = cycles[first_index]
        block = stock.block
        # not a stock sized from the cycles: it grows with the dragged point, snapping would push it further each move
        if block is not None and not stock.value("AUTO"):
            self._snap_points += [(view_frame.to_program(point), -1, None, -1) for point in block.snap_points()]
        for i in range(first_index, min(last_index + 1, len(cycles))):
            frame = cycles[i].handle_frame(frames[i]).seen_from(view_frame)
            if i != active_index: # its own points move with it
                self._snap_points += [(to_part(frame, point), i, None, -1) for point in cycles[i].snap_points()]
            height = cycles[i].handle_height()
            self._snap_points += [(to_part(frame, (*point, height)), i, "point", p)
                                  for p, point in enumerate(cycles[i].handle_points()) if point is not None]
            self._snap_points += [(to_part(frame, point), i, "z", p) for p, point in enumerate(cycles[i].z_handle_points())]
        self._handles = []
        self._handle_points = []
        if not self.editable or self._pick_rows is not None or not 0 <= active_index < len(cycles):
            return
        cycle = cycles[active_index]
        frame = cycle.handle_frame(frames[active_index]).seen_from(view_frame)
        height = cycle.handle_height()
        points = point_directions(frame, view)
        partial = "" if len(points) == 2 else tr(" (only {axes} here)").format(axes=tr(" and ").join(AXIS_NAMES[a] for a in points))
        handles = []
        if points:
            directions = [PROGRAM_AXES[a] for a in points]
            for p, point in enumerate(cycle.handle_points()):
                if point is not None:
                    handles.append({"kind": "point", "index": p, "program": np.array([*point, height]),
                                    "directions": directions,
                                    "tooltip": tr("Drag: move this point") + partial + tr("    Shift: move the whole cycle")})
            try:
                sizes = cycle.size_handles()
                first = len(cycle.handle_points())
                for k, size in enumerate(sizes):
                    direction = np.array([*size.direction, 0.0])
                    if in_view(frame, direction, view):
                        handles.append({"kind": "size", "index": first + k, "size": size, "directions": [direction],
                                        "program": np.array([*size.point(cycle.value(size.key)), height]),
                                        "tooltip": tr("Drag: change {parameter}").format(parameter=cycle.params[size.key][0])})
            except (KeyError, TypeError, ValueError, ZeroDivisionError):
                pass # no sizes without readable values
        if in_view(frame, PROGRAM_AXES[2], view):
            for p, point in enumerate(cycle.z_handle_points()):
                handles.append({"kind": "z", "index": p, "program": np.array(point), "directions": [PROGRAM_AXES[2]],
                                "tooltip": tr("Drag: move the floor (Z) or the top of the material    "
                                              "Shift: move the whole cut up or down")})
        pen = QPen(QColor(30, 45, 60))
        pen.setCosmetic(True)
        for handle in handles:
            handle["frame"] = frame
            x, y = to_view(to_part(frame, handle["program"]), view)
            self._handles.append(handle)
            self._handle_points.append((x, y))
            round_shape = handle["kind"] == "size"
            size = HANDLE_SIZE + 1 if round_shape else HANDLE_SIZE # a circle looks smaller than a square
            item = (QGraphicsEllipseItem if round_shape else QGraphicsRectItem)(-size / 2, -size / 2, size, size)
            item.setFlag(QGraphicsItem.ItemIgnoresTransformations) # the same size at every zoom
            item.setPos(x, -y)
            item.setPen(pen)
            item.setBrush(QColor(255, 255, 255))
            item.setZValue(1000) # above the cycles
            item.setToolTip(handle["tooltip"] + tr("    Alt: no snapping    Esc: cancel"))
            self.scene.addItem(item)

    def paint_turned(self, cut, frame, transparency):
        # the cut as it lies on the part, the cycles only know how to paint themselves in their own program coordinates
        self.paint_polygons(silhouette(cut, self.scene.Axes, frame), QColor(*TURNED_COLOR, transparency))

    def paint_turned_stock(self, cycle, view_frame, highlight):
        # the block seen from a turned plane
        if cycle.block is not None and cycle.block.valid():
            self.paint_polygons(stock_silhouette(cycle.block, self.scene.Axes, view_frame),
                                QColor(*cycle.color, cycle.helper.set_transparency(highlight)))

    def paint_drawing(self, row, cycle, frame, handler, view_frame):
        # the elements of a DXF drawing where they lie on the part, and the contours chosen in the selected one
        drawing = cycle.shown()
        if drawing is None or cycle.value("SCALE") <= 0:
            return
        matrix = drawing_map(cycle, frame, self.scene.Axes)
        self._drawings[row] = (drawing, matrix)
        lines = QPainterPath()
        for height, path in cycle.painter_paths():
            (a, b, x), (c, d, y) = np.column_stack((matrix[:, :2], matrix[:, 2] + height * matrix[:, 3])).tolist()
            lines.addPath(QTransform(a, -c, b, -d, x, -y).map(path)) # the scene is flipped
        active = row == handler.active_cycle_index
        strong = active or row in (self._pick_rows or ())
        self.add_lines(lines, QColor(*DRAWING_COLOR, 255 if strong else 150), 1.2, 800, DrawingItem)
        if not active or not self.editable:
            return
        self._active_drawing = True
        try:
            selection = handler.contour_selection()
            if selection.frame is not None: # on a side of the part
                cycle, frame = selection.cycle, selection.frame.seen_from(view_frame)
                drawing, matrix = cycle.shown(), drawing_map(cycle, frame, self.scene.Axes)
            contours = selection.contours()
        except PathError: # elements that branch, the bar above the views says it
            contours = []
            path = QPainterPath()
            for index in handler.contour_selection().elements:
                self.add_points(path, drawing.segments[index].points() @ matrix[:, :2].T + matrix[:, 2]
                                + (drawing.height(index) or 0.0) * matrix[:, 3])
            self.add_lines(path, CONTOUR_COLOR, 3, 801, DrawingItem)
        rows = [0, 1 if self.scene.Axes == "xy" else 2]
        for contour in contours:
            points = contour.path.points()
            points = np.column_stack((points, np.full(len(points), cycle.value("Z") + (contour.height or 0.0)))) @ frame.rotation.T + frame.point
            path = QPainterPath()
            self.add_points(path, points[:, rows])
            self.add_lines(path, CONTOUR_COLOR, 3, 801, DrawingItem)
            self.add_direction(points[:, rows], 802)

    @staticmethod
    def add_points(path, points):
        # a line through points (n, 2) of the view
        path.moveTo(points[0][0], -points[0][1])
        for x, y in points[1:].tolist():
            path.lineTo(x, -y)

    def add_lines(self, path, color, width, z, item_class = QGraphicsPathItem):
        item = item_class(path)
        pen = QPen(color)
        pen.setCosmetic(True)
        pen.setWidthF(width)
        item.setPen(pen)
        item.setZValue(z)
        item.setAcceptedMouseButtons(Qt.NoButton)
        self.scene.addItem(item)
        return item

    def add_direction(self, path, z = 0):
        # two arrows along a path of points (n, 2) and a dot at its start, the same size at every zoom
        steps = np.diff(path, axis=0)
        lengths = np.linalg.norm(steps, axis=1)
        steps, lengths, ends = steps[lengths > 0], lengths[lengths > 0], path[1:][lengths > 0]
        if not len(lengths):
            return # seen from its end
        reached = np.cumsum(lengths)
        marks = []
        for part in (0.25, 0.75):
            index = min(int(np.searchsorted(reached, part * reached[-1])), len(steps) - 1)
            position = ends[index] - steps[index] * (reached[index] - part * reached[-1]) / lengths[index]
            arrow = self.scene.addPolygon(QPolygonF([QPointF(9, 0), QPointF(-7, 7), QPointF(-7, -7)]),
                                          QPen(Qt.NoPen), QBrush(CONTOUR_COLOR))
            arrow.setRotation(np.rad2deg(np.arctan2(-steps[index][1], steps[index][0])))
            marks.append((arrow, position))
        marks.append((self.scene.addEllipse(-6, -6, 12, 12, QPen(Qt.white), QBrush(CONTOUR_COLOR)), path[0]))
        for item, position in marks:
            item.setFlag(QGraphicsItem.ItemIgnoresTransformations)
            item.setPos(position[0], -position[1])
            item.setZValue(z)

    def paint_polygons(self, polygons, color):
        path = QPainterPath()
        path.setFillRule(Qt.OddEvenFill)
        for polygon in polygons:
            path.addPolygon(QPolygonF([QPointF(a, -b) for a, b in polygon.tolist()])) # the scene is flipped
            path.closeSubpath()
        pen = QPen(Qt.black)
        pen.setCosmetic(True)
        self.scene.addPath(path, pen, QBrush(color))




