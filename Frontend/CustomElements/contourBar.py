from functools import partial

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from Backend import contours as kinds
from Backend.i18n import tr
from Backend.profilePath import PathError
from Frontend.colors import Colors


# (what to make, its button, its tooltip) in the order of the buttons
ACTIONS = (
    (kinds.POCKET, tr("Pocket"), tr("Clears the inside of each contour, the closed contours in it stay standing as islands. To "
                                    "keep only some of them, choose those too (Ctrl + click). Contour Pocket, or Circular "
                                    "Pocket for a circle without islands")),
    (kinds.FACE, tr("Face"), tr("Mills the surface inside each contour flat. Face Surface, a rectangle that reaches past the edges. "
                                "For a STEP part with walls or other material beside the surface a Contour Pocket over its open "
                                "sides")),
    (kinds.UNDERCUT, tr("Undercut"), tr("Mills the edges of the surface that lie under other material, e.g. of a dovetail or "
                                        "T-slot groove, from its open end. For a slitting, T-slot or dovetail cutter, mill "
                                        "the free part with Face first")),
    (kinds.INSIDE, tr("Profile Inside"), tr("Mill Profile along the inside of each contour, one tool diameter wide")),
    (kinds.OUTSIDE, tr("Profile Outside"), tr("Mill Profile around each contour, one tool diameter wide")),
    (kinds.DRILL, tr("Drill"), tr("Drills a hole in the center of each circle, with the diameter of the tool. Several holes of the same depth "
                                  "become one Drill Points cycle")),
    (kinds.LEFT, tr("Profile Left"), tr("Mill Profile, the material on the left of each open contour along its arrows")),
    (kinds.RIGHT, tr("Profile Right"), tr("Mill Profile, the material on the right of each open contour along its arrows")),
)


class ContourBar(QWidget):
    """Above the views while a drawing is selected: which contours are chosen, and buttons for what to mill there."""
    createRequested = Signal(str) # what to make of the chosen contours, a kind of Backend/contours.py
    replaceRequested = Signal()
    equalRequested = Signal() # also choose the circles of the same size
    singleLinesChanged = Signal(bool)

    def __init__(self):
        super().__init__()
        self.setObjectName("contourBar")
        self.setStyleSheet(f"QPushButton {{ background-color: {Colors.background_button}; padding: 3px 10px; }}"
                           f"QPushButton:hover {{ background-color: {Colors.background_light}; }}"
                           f"QPushButton:disabled {{ color: {Colors.text_disabled}; }}"
                           f"QLabel {{ color: {Colors.text}; padding: 0px 4px; }}"
                           f"QCheckBox {{ color: {Colors.text}; padding: 0px 6px; }}")
        self.label = QLabel()
        self.label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred) # cut off instead of widening the page
        self.replace_button = QPushButton(tr("Replace File"))
        self.replace_button.setToolTip(tr("Loads a changed or another file into this drawing, which keeps its place. "
                                          "The cycles made from it don't change"))
        self.replace_button.clicked.connect(self.replaceRequested)
        top = QHBoxLayout()
        top.addWidget(self.label, 1)
        self.single_box = QCheckBox(tr("Single Lines"))
        self.single_box.setToolTip(tr("A click on a line or arc chooses only this one instead of its whole contour, Ctrl + click "
                                      "adds more or removes one. Connected ones become one path. Shift + click does the same "
                                      "without this box"))
        self.single_box.toggled.connect(self.singleLinesChanged)
        self.equal_button = QPushButton(tr("Equal Holes"))
        self.equal_button.setToolTip(tr("Also chooses all other circles with the size of the chosen ones. Ctrl + click removes one again"))
        self.equal_button.clicked.connect(self.equalRequested)
        top.addWidget(self.equal_button)
        top.addWidget(self.single_box)
        top.addWidget(self.replace_button)
        self.buttons = {}
        row = QHBoxLayout()
        for kind, text, tooltip in ACTIONS:
            button = QPushButton(text)
            button.clicked.connect(partial(self.createRequested.emit, kind))
            button.setToolTip(tooltip)
            self.buttons[kind] = button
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
            text = tr("Click a contour or a surface of a part in the view. Ctrl + click adds more, Shift + click takes a single line.")
        else:
            text = tr("Mill the chosen contours ({closed} closed, {open} open):").format(closed=closed, open=opened)
        if selection.frame is not None and contours and not error:
            angles = " ".join(f"{axis}{angle:g}" for axis, angle in zip("ABC", selection.angles) if angle)
            text = tr("From the side, Rotate Axes to {angles}:").format(angles=angles) + " " + text
        self.label.setText(text)
        self.label.setToolTip(text)
        self.label.setStyleSheet(f"color: {Colors.text_selected}; background-color: {Colors.error};" if error else
                                 f"color: {Colors.text}; background-color: transparent;")
        self.equal_button.setVisible(any(contour.possible(kinds.DRILL) for contour in contours))
        for kind, button in self.buttons.items():
            button.setVisible(any(contour.closed != (kind in (kinds.LEFT, kinds.RIGHT)) for contour in contours))
            button.setEnabled(any(contour.possible(kind) for contour in contours))
        self.buttons[kinds.UNDERCUT].setVisible(any(contour.covered() for contour in contours))
        if contours and not error:
            faces = bool(selection.faces())
            self.buttons[kinds.FACE].setVisible(faces or closed > 0)
            self.buttons[kinds.FACE].setEnabled(faces)
