from PySide6.QtGui import QPen, Qt, QColor
from PySide6.QtWidgets import QGraphicsScene



class XZVisualizationScene(QGraphicsScene):
    Axes = "xz"

    def __init__(self, grid_step=20):
        super().__init__()
        self.grid_step = grid_step
        self.setSceneRect(-200 , -100, 400, 200)

    def draw_background(self):
        pen = QPen(QColor(200, 200, 200))
        pen.setCosmetic(True) # same width at every zoom
        pen.setWidthF(0.75) # thinner than 1 px, so the dense grid stays light when zoomed out

        for x in range(int(self.sceneRect().left()), int(self.sceneRect().right()), self.grid_step):
            self.addLine(x, self.sceneRect().top(), x, self.sceneRect().bottom(), pen)
        for y in range(int(self.sceneRect().top()), int(self.sceneRect().bottom()), self.grid_step):
            self.addLine(self.sceneRect().left(), y, self.sceneRect().right(), y, pen)
        # X-axis (horizontal)
        axis_pen = QPen(Qt.black)
        axis_pen.setWidth(0.5)
        self.addLine(self.sceneRect().left(), 0, self.sceneRect().right(), 0, axis_pen)

        # Y-axis (vertical)
        self.addLine(0, self.sceneRect().top(), 0, self.sceneRect().bottom(), axis_pen)