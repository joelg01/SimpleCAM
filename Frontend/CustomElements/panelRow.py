from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QSplitter, QWidget

from Frontend.colors import Colors


def panel_row(panels):
    """
    The boxes of a page side by side in a splitter, so their widths can be dragged. panels: (widget, width, minimum
    width) per box, width None for the box that takes the space left (the view). Returns the row widget and its splitter
    """
    row = QWidget()
    row.setStyleSheet(f"background-color: {Colors.background_medium};")
    layout = QHBoxLayout(row)
    splitter = QSplitter(Qt.Horizontal)
    splitter.setChildrenCollapsible(False)
    splitter.setHandleWidth(8)
    splitter.setStyleSheet("QSplitter::handle { background-color: transparent; }")
    sizes = []
    for index, (widget, width, minimum) in enumerate(panels):
        widget.setMinimumWidth(minimum)
        splitter.addWidget(widget)
        splitter.setStretchFactor(index, 1 if width is None else 0)
        sizes.append(4000 if width is None else width)
    splitter.setSizes(sizes)
    layout.addWidget(splitter)
    return row, splitter
