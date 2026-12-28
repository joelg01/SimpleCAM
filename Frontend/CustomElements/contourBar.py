from functools import partial

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from Backend import contours as kinds
from Backend.i18n import tr
from Backend.profilePath import PathError
from Frontend.colors import Colors


# (what to make, its button, its tooltip) in the order of the buttons
ACTIONS = (
    (kinds.POCKET, tr("Pocket"), tr("Clears everything inside each contour: Mill Circular Pocket for a circle, else Mill "
                                    "Profile with a Stock in XY that reaches to the middle")),
    (kinds.INSIDE, tr("Profile Inside"), tr("Mill Profile along the inside of each contour, one tool diameter wide")),
    (kinds.OUTSIDE, tr("Profile Outside"), tr("Mill Profile around each contour, one tool diameter wide")),
    (kinds.DRILL, tr("Drill"), tr("Drill Hole in the center of each circle, with the diameter of the tool")),
    (kinds.LEFT, tr("Profile Left"), tr("Mill Profile, the material on the left of each open contour along its arrows")),
    (kinds.RIGHT, tr("Profile Right"), tr("Mill Profile, the material on the right of each open contour along its arrows")),
)
ISLANDS = tr("A chosen contour lies inside another one, which would be milled away. A pocket with islands isn't possible "
             "yet, choose only the outer or the inner one")


class ContourBar(QWidget):
    """Above the views while a drawing is selected: which contours are chosen, and buttons for what to mill there."""
    createRequested = Signal(str) # what to make of the chosen contours, a kind of Backend/contours.py
    replaceRequested = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("contourBar")
        self.setStyleSheet(f"QPushButton {{ background-color: {Colors.background_button}; padding: 3px 10px; }}"
                           f"QPushButton:hover {{ background-color: {Colors.background_light}; }}"
                           f"QPushButton:disabled {{ color: {Colors.text_disabled}; }}"
                           f"QLabel {{ color: {Colors.text}; padding: 0px 4px; }}")
        self.label = QLabel()
        self.label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred) # cut off instead of widening the page
        self.replace_button = QPushButton(tr("Replace File"))
        self.replace_button.setToolTip(tr("Loads a changed or another DXF file into this drawing, which keeps its place. "
                                          "The cycles made from it don't change"))
        self.replace_button.clicked.connect(self.replaceRequested)
        top = QHBoxLayout()
        top.addWidget(self.label, 1)
        top.addWidget(self.replace_button)
        self.buttons = {}
        self.tooltips = {}
        row = QHBoxLayout()
        for kind, text, tooltip in ACTIONS:
            button = QPushButton(text)
            button.clicked.connect(partial(self.createRequested.emit, kind))
            self.buttons[kind], self.tooltips[kind] = button, tooltip
            row.addWidget(button)
        row.addStretch(1)
        box = QVBoxLayout(self)
        box.setContentsMargins(4, 2, 4, 2)
        box.setSpacing(2)
        box.addLayout(top)
        box.addLayout(row)

    def show_selection(self, selection):
        # the ContourSelection of the drawing
        error, contours = "", []
        try:
            contours = selection.contours()
        except PathError as problem:
            error = problem.text
        closed = sum(contour.closed for contour in contours)
        opened = len(contours) - closed
        if error:
            text = error
        elif not contours:
            text = tr("Click a contour in the 2D view. Ctrl + click adds more, Ctrl + Shift + click a single element.")
        else:
            text = tr("Mill the chosen contours ({closed} closed, {open} open):").format(closed=closed, open=opened)
        self.label.setText(text)
        self.label.setToolTip(text)
        self.label.setStyleSheet(f"color: {Colors.text_selected}; background-color: {Colors.error};" if error else
                                 f"color: {Colors.text}; background-color: transparent;")
        islands = kinds.nested(contours)
        for kind, button in self.buttons.items():
            button.setVisible(any(contour.closed != (kind in (kinds.LEFT, kinds.RIGHT)) for contour in contours))
            blocked = islands and kind == kinds.POCKET
            button.setEnabled(not blocked and any(contour.possible(kind) for contour in contours))
            button.setToolTip(ISLANDS if blocked else self.tooltips[kind])
