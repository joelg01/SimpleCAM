from PySide6.QtGui import QBrush, QColor, QPen, QPainter
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGraphicsView

class VisualizationView(QGraphicsView):
    scaleChanged = Signal(float)  # emit current zoom factor
    hScrollChanged = Signal(int)

    def __init__(self, scene_class, grid_step=10):
        super().__init__()

        # --- Scene setup ---
        self.scene = scene_class(grid_step=grid_step)
        self.setScene(self.scene)

        # --- View setup ---
        self._zoom = 2.0
        self.scale_factor = 1.0
        self._syncing = False
        self.setRenderHint(QPainter.Antialiasing)

        # Enable panning
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.viewport().setCursor(Qt.OpenHandCursor)
        self.horizontalScrollBar().valueChanged.connect(self._emit_hscroll)

    # --- Mouse-centered zoom ---
    def wheelEvent(self, event):
        self.scale_factor = 1.25 if event.angleDelta().y() > 0 else 0.8
        self.scaleView(self.scale_factor)
        self.scaleChanged.emit(self.scale_factor)

    def scaleView(self, factor):
        new_zoom = self._zoom * factor
        if 1 <= new_zoom <= 50:
            self._zoom = new_zoom
            self.scale(factor, factor)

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
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self.viewport().setCursor(Qt.OpenHandCursor)
        super().mouseReleaseEvent(event)

    def update_visu(self, handler):
        self.scene.clear()
        self.scene.draw_background()
        cycles = handler.get_active_program().program_array
        if len(cycles) == 0:
            return

        match  self.scene.Axes:
            case "xy":
                for i in range(handler.active_cycle_index + 1):
                    if i == handler.active_cycle_index:
                        cycles[i].paint_xy(self.scene, True)
                    else:
                        cycles[i].paint_xy(self.scene)
            case "xz":
                for i in range(handler.active_cycle_index + 1):
                    if i == handler.active_cycle_index:
                        cycles[i].paint_xz(self.scene, True)
                    else:
                        cycles[i].paint_xz(self.scene)
        self.viewport().update()




