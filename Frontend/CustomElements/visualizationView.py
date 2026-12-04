from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtCore import Qt, Signal, QPoint, QPointF
from PySide6.QtWidgets import QGraphicsView

from Backend.solid import silhouette


TURNED_COLOR = (190, 120, 255) # cycles milled with the rotary axes turned, seen in the coordinates of the part


class VisualizationView(QGraphicsView):
    scaleChanged = Signal(float)  # emit current zoom factor
    hScrollChanged = Signal(int)
    cycleClicked = Signal(int) # index of the cycle clicked in the view (a click, not a pan)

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

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.viewport().setCursor(Qt.ClosedHandCursor)
            self._press_pos = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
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
        program = handler.get_active_program()
        cycles = program.program_array
        if len(cycles) == 0:
            return

        frames = program.frames()
        cuts = program.cuts(library)
        for i in range(handler.active_cycle_index + 1):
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
        self.viewport().update()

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




