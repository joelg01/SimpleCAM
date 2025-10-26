import sys
from PySide6.QtWidgets import QApplication, QGraphicsScene, QGraphicsView, QGraphicsRectItem
from PySide6.QtGui import QPainter, QPen, QColor
from PySide6.QtCore import Qt

# --- Visualization View ---
class VisualizationView(QGraphicsView):
    def __init__(self, scene_class, grid_step=20):
        super().__init__()

        # --- Scene setup ---
        self.scene = scene_class(grid_step=grid_step)
        self.setScene(self.scene)

        # --- View setup ---
        self._zoom = 1.0
        self.setRenderHint(QPainter.Antialiasing)

        # Enable panning
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.viewport().setCursor(Qt.OpenHandCursor)

    # --- Mouse-centered zoom ---
    def wheelEvent(self, event):
        factor = 1.25 if event.angleDelta().y() > 0 else 0.8
        new_zoom = self._zoom * factor

        if 0.1 <= new_zoom <= 10:
            self._zoom = new_zoom
            self.scale(factor, factor)

    # --- Change cursor on drag ---
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.viewport().setCursor(Qt.ClosedHandCursor)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self.viewport().setCursor(Qt.OpenHandCursor)
        super().mouseReleaseEvent(event)


# --- Example Scene with Grid ---
class GridScene(QGraphicsScene):
    def __init__(self, grid_step=20):
        super().__init__()
        self.grid_step = grid_step
        self.setSceneRect(-400, -300, 800, 600)
        self.draw_grid()
        self.add_example_items()

    def draw_grid(self):
        pen = QPen(QColor(200, 200, 200))
        for x in range(int(self.sceneRect().left()), int(self.sceneRect().right()), self.grid_step):
            self.addLine(x, self.sceneRect().top(), x, self.sceneRect().bottom(), pen)
        for y in range(int(self.sceneRect().top()), int(self.sceneRect().bottom()), self.grid_step):
            self.addLine(self.sceneRect().left(), y, self.sceneRect().right(), y, pen)

    def add_example_items(self):
        # Add some rectangles to see zoom & pan in action
        red = QPen(Qt.red)
        blue = QPen(Qt.blue)
        self.addRect(-50, -50, 100, 100, red)
        self.addRect(150, 100, 80, 120, blue)


# --- Run App ---
if __name__ == "__main__":
    app = QApplication(sys.argv)
    view = VisualizationView(GridScene, grid_step=25)
    view.setWindowTitle("Pan and Zoom Example")
    view.resize(800, 600)
    view.show()
    sys.exit(app.exec_())

left = int(rect.left()) - (int(rect.left()) % self.grid_step) - self.grid_step
right = int(rect.right()) + self.grid_step
top = int(rect.top()) - (int(rect.top()) % self.grid_step) - self.grid_step
bottom = int(rect.bottom()) + self.grid_step

# draw grid
painter.setPen(pen_light)
x = left
while x <= right:
    painter.drawLine(x, top, x, bottom)
    x += self.grid_step

y = top
while y <= bottom:
    painter.drawLine(left, y, right, y)
    y += self.grid_step

# draw axes (thicker)
painter.setPen(pen_axis)
painter.drawLine(left, 0, right, 0)  # X axis
painter.drawLine(0, top, 0, bottom)  # Y axis
