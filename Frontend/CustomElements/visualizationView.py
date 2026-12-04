import math

from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtCore import Qt, Signal, QPoint, QPointF
from PySide6.QtWidgets import QGraphicsEllipseItem, QGraphicsItem, QGraphicsPathItem, QGraphicsRectItem, QGraphicsView

from Backend.solid import silhouette


TURNED_COLOR = (190, 120, 255) # cycles milled with the rotary axes turned, seen in the coordinates of the part
HANDLE_SIZE = 8 # px, a handle on each point of the selected cycle, the same size at every zoom
HANDLE_PICK = 10 # px from the center of a handle that still grab it, more than the handle itself to hit it easily
DRAG_START = 3 # px the mouse has to move before a handle moves, a click must not move the point
SNAP_DISTANCE = 8 # px to another point that snaps to it
GRID_SNAPS = (0.1, 0.5, 1, 5, 10, 50, 100) # mm, the finest one that is at least GRID_SNAP_PIXELS on screen
GRID_SNAP_PIXELS = 6
HOVER_COLOR = (255, 110, 0) # outline of the cycle under the mouse here or in the cycle list, orange like the sketches


class VisualizationView(QGraphicsView):
    scaleChanged = Signal(float)  # emit current zoom factor
    hScrollChanged = Signal(int)
    cycleClicked = Signal(int) # index of the cycle clicked in the view (a click, not a pan)
    cycleHovered = Signal(int) # index of the cycle under the mouse, -1 for none
    # dragging a handle of the selected cycle: the index of the handle, its new X and Y (XY view) or X and Z
    # (XZ view, only Z changes), and True if the whole cycle moves with it (Shift)
    pointDragStarted = Signal()
    pointDragged = Signal(int, float, float, bool)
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
        self._drag = None # the handle being dragged: point index, its start in program coordinates, press position
        self._snap_points = [] # (x, y, cycle index, point index) of the shown cycles, for snapping
        self._handle_points = [] # (x, y) of the handles of the selected cycle, by point index, the sizes last
        self._size_handles = [] # SizeHandles of the selected cycle, for the last handles
        self._active_index = -1
        self._hovered = -1 # the cycle under the mouse in this view, as last emitted
        self._highlighted = -1 # the cycle outlined, hovered here or in the cycle list
        self._highlight_item = None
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
            if distance <= best_distance:
                best, best_distance = index, distance
        return best

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press_pos = event.position().toPoint()
            point = self.handle_at(self._press_pos)
            if point is not None:
                # a handle: drag the point instead of panning
                x, y = self._handle_points[point]
                size_index = point - (len(self._handle_points) - len(self._size_handles))
                size = self._size_handles[size_index] if size_index >= 0 else None
                self._drag = {"point": point, "start": (x, y), "press": self.mapToScene(self._press_pos), "moved": False,
                              "size": size}
                self.pointDragStarted.emit()
                return
            self.viewport().setCursor(Qt.ClosedHandCursor)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        if self._drag is not None:
            if not self._drag["moved"] and (pos - self._press_pos).manhattanLength() < DRAG_START:
                return
            self._drag["moved"] = True
            whole = bool(event.modifiers() & Qt.ShiftModifier)
            snap = not event.modifiers() & Qt.AltModifier
            moved = self.mapToScene(pos) - self._drag["press"]
            start_x, start_y = self._drag["start"]
            x, y = start_x + moved.x(), start_y - moved.y() # the scene is flipped
            if self.scene.Axes == "xz":
                x = start_x # the side view only changes heights
            if self._drag["size"] is not None:
                # a size: only the distance along its ray counts
                size = self._drag["size"]
                value = self.snapped_size(size, x, y) if snap else size.value_at(x, y)
                x, y = size.point(value)
            elif snap:
                x, y = self.snapped(x, y, whole)
            self.pointDragged.emit(self._drag["point"], round(x, 3), round(y, 3), whole)
            return
        if not event.buttons():
            # the cursor tells whether a press would move a point or pan the view
            self.viewport().setCursor(Qt.CrossCursor if self.handle_at(pos) is not None else Qt.OpenHandCursor)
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
        return -1

    def emit_hovered(self, index):
        if index != self._hovered:
            self._hovered = index
            self.cycleHovered.emit(index)

    def set_highlighted(self, index):
        # outline a cycle, -1 for none
        if index != self._highlighted:
            self._highlighted = index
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

    def paint_highlight(self):
        # the outline over the shapes of the highlighted cycle, again after every repaint of the scene
        if self._highlight_item is not None:
            self.scene.removeItem(self._highlight_item)
            self._highlight_item = None
        if self._highlighted < 0:
            return
        outline = QPainterPath()
        outline.setFillRule(Qt.WindingFill)
        for item in self.scene.items():
            if item.data(0) == self._highlighted and self.has_area(item):
                outline.addPath(item.mapToScene(item.shape()))
        if outline.isEmpty():
            return # not shown, e.g. after the selected cycle
        outline = outline.simplified() # one outline around all its shapes instead of one per shape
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

    def snapped(self, x, y, whole):
        # a point of another cycle (or the stock corners, the zero) within SNAP_DISTANCE px, else the grid.
        # In the side view only the height counts: the floors and tops of the other cycles
        scale = self.transform().m11() # px per mm
        heights = self.scene.Axes == "xz"
        own = self._drag["point"]
        best, best_distance = None, SNAP_DISTANCE / scale
        for px, py, cycle, point in self._snap_points:
            if cycle == self._active_index and (whole or point == own):
                continue # the moving points themselves
            distance = abs(py - y) if heights else math.hypot(px - x, py - y)
            if distance <= best_distance:
                best, best_distance = (x if heights else px, py), distance
        if best is not None:
            return best
        step = next((step for step in GRID_SNAPS if step * scale >= GRID_SNAP_PIXELS), GRID_SNAPS[-1])
        return (x if heights else round(x / step) * step), round(y / step) * step

    def snapped_size(self, size, x, y):
        # the value of a size handle at x, y: that of a point of another cycle within SNAP_DISTANCE px (the zero, the
        # stock corners), else a round value at the step of the grid
        scale = self.transform().m11() # px per mm
        best, best_distance = None, SNAP_DISTANCE / scale
        for px, py, cycle, point in self._snap_points:
            if cycle == self._active_index:
                continue # its own points lie on the ray, the center would make it 0
            distance = math.hypot(px - x, py - y)
            if distance <= best_distance:
                best, best_distance = (px, py), distance
        if best is not None:
            return size.value_at(*best)
        step = next((step for step in GRID_SNAPS if step * scale >= GRID_SNAP_PIXELS), GRID_SNAPS[-1])
        return round(size.value_at(x, y) / step) * step

    def mouseReleaseEvent(self, event):
        if self._drag is not None and event.button() == Qt.LeftButton:
            self._drag = None
            self.pointDragFinished.emit()
            return
        self.viewport().setCursor(Qt.OpenHandCursor)
        super().mouseReleaseEvent(event)
        # a click without panning selects the topmost cycle under the mouse
        pos = event.position().toPoint()
        if event.button() != Qt.LeftButton or (pos - self._press_pos).manhattanLength() > 4:
            return
        for item in self.items(pos):
            if item.data(0) is not None:
                self.cycleClicked.emit(item.data(0))
                return

    def update_visu(self, handler, library):
        self.scene.clear()
        self._highlight_item = None # deleted with the scene
        program = handler.get_active_program()
        cycles = program.program_array
        if len(cycles) == 0:
            return

        frames = program.frames()
        cuts = program.cuts(library)
        for i in range(handler.last_shown_index() + 1):
            tool_radius = program.tool_radius(i, library)
            highlight = i == handler.active_cycle_index
            painted = set(self.scene.items())
            if frames[i].turned():
                if cuts[i] is not None: # a tool change or similar has nothing to show
                    self.paint_turned(cuts[i], cycles[i].helper.set_transparency(highlight))
            else:
                match self.scene.Axes:
                    case "xy":
                        cycles[i].paint_xy(self.scene, tool_radius, highlight)
                    case "xz":
                        cycles[i].paint_xz(self.scene, tool_radius, highlight)
            if cycles[i].pinned:
                continue # selecting the stock by a click would hide all cycles, it is drawn below them
            for item in set(self.scene.items()) - painted:
                item.setData(0, i) # the cycle index, for selecting it with a click
        self.add_handles(program, frames, handler.active_cycle_index, handler.last_shown_index())
        self.paint_highlight()
        self.viewport().update()

    def add_handles(self, program, frames, active_index, last_index):
        # handles on the points of the selected cycle (XY) or its floor and top (XZ), and the points to snap to:
        # those of the shown cycles that lie in program coordinates (not turned), a defined stock and the zero
        cycles = program.program_array
        side = self.scene.Axes == "xz"
        points_of = (lambda cycle: cycle.z_handle_points()) if side else (lambda cycle: cycle.handle_points())
        self._active_index = active_index
        self._snap_points = [(0.0, 0.0, -1, -1)]
        stock = cycles[0] if cycles and cycles[0].pinned else None
        block = stock.block if stock is not None else None
        # not a stock sized from the cycles: it grows with the dragged point, snapping would push it further each move
        if block is not None and not stock.value("AUTO"):
            if side:
                self._snap_points += [(0.0, block.z_top, -1, -1), (0.0, block.z_bottom, -1, -1)]
            else:
                for x in (block.x_min, block.x_min + block.x_size):
                    for y in (block.y_min, block.y_min + block.y_size):
                        self._snap_points.append((x, y, -1, -1))
        for i in range(min(last_index + 1, len(cycles))):
            if not frames[i].turned():
                self._snap_points += [(*point, i, p) for p, point in enumerate(points_of(cycles[i]))
                                      if point is not None]
        self._handle_points = []
        self._size_handles = []
        if not 0 <= active_index < len(cycles) or frames[active_index].turned():
            return # the views show a turned cycle on the part, its points are in other coordinates
        cycle = cycles[active_index]
        self._handle_points = points_of(cycle)
        tooltips = [("Drag: move the floor (Z) or the top of the material    Shift: move the whole cut up or down"
                     if side else "Drag: move this point    Shift: move the whole cycle")] * len(self._handle_points)
        if not side:
            # round handles after the points: the sizes, dragged along their ray
            sizes = cycle.size_handle_points()
            self._size_handles = cycle.size_handles() if sizes else []
            self._handle_points += sizes
            tooltips += [f"Drag: change {cycle.params[handle.key][0]}" for handle in self._size_handles]
        pen = QPen(QColor(30, 45, 60))
        pen.setCosmetic(True)
        first_size = len(self._handle_points) - len(self._size_handles)
        for p, point in enumerate(self._handle_points):
            if point is None:
                continue
            size = HANDLE_SIZE + 1 if p >= first_size else HANDLE_SIZE # a circle looks smaller than a square
            shape = QGraphicsEllipseItem if p >= first_size else QGraphicsRectItem
            handle = shape(-size / 2, -size / 2, size, size)
            tooltip = tooltips[p] + "    Alt: no snapping    Esc: cancel"
            handle.setFlag(QGraphicsItem.ItemIgnoresTransformations) # the same size at every zoom
            handle.setPos(point[0], -point[1])
            handle.setPen(pen)
            handle.setBrush(QColor(255, 255, 255))
            handle.setZValue(1000) # above the cycles
            handle.setToolTip(tooltip)
            self.scene.addItem(handle)

    def paint_turned(self, cut, transparency):
        # the cut as it lies on the part, the cycles only know how to paint themselves in their own program coordinates
        path = QPainterPath()
        path.setFillRule(Qt.OddEvenFill)
        for polygon in silhouette(cut, self.scene.Axes):
            path.addPolygon(QPolygonF([QPointF(a, -b) for a, b in polygon.tolist()])) # the scene is flipped
            path.closeSubpath()
        pen = QPen(Qt.black)
        pen.setCosmetic(True)
        self.scene.addPath(path, pen, QBrush(QColor(*TURNED_COLOR, transparency)))




