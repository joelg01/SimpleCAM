import os

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor, QFontDatabase, QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QFileDialog, QHBoxLayout, QListWidget, QListWidgetItem, QMenu, \
    QMessageBox, QPlainTextEdit, QVBoxLayout, QWidget

from Backend.dxfDrawing import DxfDrawing, DxfError
from Backend.profilePath import PathError
from Frontend.CustomElements.dxfView import DxfView
from Frontend.CustomElements.gridScene import GridScene
from Frontend.CustomElements.hintBar import HintBar
from Frontend.CustomElements.pushButton import PushButton
from Frontend.CustomElements.userLabels import UserBigLabel
from Frontend.CustomElements.userWidgets import ParameterItemWidget, UserInteractWidget, UserNoInteractWidget
from Frontend.colors import Colors


SELECT_HINT = ("Click an element to select its whole contour (a closed path starts there), "
               "Ctrl + click adds or removes a single element.")


class DxfPage(QWidget):
    """Loads a DXF, joins selected elements to a path and shows it as the G-code that Mill Profile takes as Path."""
    def __init__(self, switch_page):
        super().__init__()
        self.setStyleSheet(f"background-color: {Colors.background_page};")
        self.drawing = None
        self.folder = os.path.expanduser("~")
        self.selected = set() # indices of the selected elements
        self.first = None # the element that gives the path its direction
        self.reverse = False
        self.turn = 0 # moves the start of a closed path
        self.path = None # selected path in mm of the drawing, None if the selection isn't one
        self.zero = np.zeros(2) # point of the drawing that becomes X0 Y0
        self.scale = 1.0
        self.picking = False # a click chooses the corner or center point for the zero

        ################################################################################################################
        ############################### Top Bar
        ################################################################################################################
        self.hint_label = HintBar()

        ################################################################################################################
        ############################### Middle (main part)
        ################################################################################################################
        # Layers and Position Box
        layers_widget = UserInteractWidget()
        layers_widget.setFixedWidth(180)
        layers_box = QVBoxLayout(layers_widget)
        layers_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        layers_box.addWidget(UserBigLabel("Layers"))
        self.layers_list = QListWidget()
        layers_box.addWidget(self.layers_list)
        layers_box.addWidget(UserBigLabel("Position"))
        self.zero_x = ParameterItemWidget("Zero X", 0.0)
        self.zero_y = ParameterItemWidget("Zero Y", 0.0)
        self.scale_input = ParameterItemWidget("Scale", 1.0)
        for widget in (self.zero_x, self.zero_y, self.scale_input):
            layers_box.addWidget(widget)
            widget.input.textChanged.connect(self.position_changed)
        for widget in (self.zero_x, self.zero_y):
            widget.input.focused.connect(lambda: self.hint_label.setText(
                "Zero X / Y: the point of the drawing (in mm, before Scale) that becomes X0 Y0 of the path. "
                "\"Set Zero\" offers some points."))
        self.scale_input.input.focused.connect(lambda: self.hint_label.setText(
            "Scale: multiplies the size of the drawing, 1 keeps it. The unit of the file is already converted to mm."))

        # Drawing Box
        view_widget = UserNoInteractWidget()
        view_box = QVBoxLayout(view_widget)
        view_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        self.view_label = UserBigLabel("Drawing")
        view_box.addWidget(self.view_label)
        self.view = DxfView()
        view_box.addWidget(self.view)

        # G-code Box
        gcode_widget = UserNoInteractWidget()
        gcode_widget.setFixedWidth(280)
        gcode_box = QVBoxLayout(gcode_widget)
        gcode_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        gcode_box.addWidget(UserBigLabel("Profile G-Code"))
        self.gcode = QPlainTextEdit()
        self.gcode.setReadOnly(True)
        self.gcode.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.gcode.setLineWrapMode(QPlainTextEdit.NoWrap)
        gcode_box.addWidget(self.gcode)

        # Main middle Box
        middle_widget = QWidget()
        middle_widget.setStyleSheet(f"background-color: {Colors.background_medium};")
        middle = QHBoxLayout(middle_widget)
        middle.addWidget(layers_widget)
        middle.addWidget(view_widget)
        middle.addWidget(gcode_widget)

        ################################################################################################################
        ############################### Bottom bar
        ################################################################################################################
        bottom_bar_widget = QWidget()
        bottom_bar_widget.setStyleSheet(f"background-color: {Colors.background_medium};")
        bottom_bar_widget.setFixedHeight(110)
        bottom_bar = QHBoxLayout(bottom_bar_widget)
        self.load_button = PushButton("Load DXF")
        self.zero_button = PushButton("Set Zero")
        self.reverse_button = PushButton("Reverse Path")
        self.start_button = PushButton("Next Start Point")
        self.copy_button = PushButton("Copy G-Code")
        return_button = PushButton("Return")
        help_button = PushButton("Help")
        for button, action in ((self.load_button, self.load_clicked), (self.zero_button, self.zero_clicked),
                               (self.reverse_button, self.reverse_clicked), (self.start_button, self.start_clicked),
                               (self.copy_button, self.copy_clicked), (return_button, lambda: switch_page(0)),
                               (help_button, lambda: switch_page(10))):
            button.clicked.connect(action)
            bottom_bar.addWidget(button)

        ################################################################################################################
        ############################### Combine into a main vertical layout
        ################################################################################################################
        main_layout = QVBoxLayout(self)
        main_layout.addWidget(self.hint_label)
        main_layout.addWidget(middle_widget)
        main_layout.addWidget(bottom_bar_widget)

        self.layers_list.itemChanged.connect(self.layers_changed)
        self.view.elementClicked.connect(self.element_clicked)
        self.view.markClicked.connect(self.zero_picked)
        QShortcut(QKeySequence("Esc"), self).activated.connect(lambda: self.set_picking(False))
        self.update_path()

    ################################################################################################################
    ############################### Actions
    ################################################################################################################

    def load_clicked(self):
        file_name, _ = QFileDialog.getOpenFileName(self, "Open DXF File", self.folder,
                                                   "DXF Files (*.dxf);;All Files (*)")
        if file_name:
            self.load(file_name)

    def load(self, file_path):
        file_name = os.path.basename(file_path)
        try:
            drawing = DxfDrawing(file_path)
        except (DxfError, OSError) as error:
            QMessageBox.critical(self, "Load DXF", f"Failed to read {file_name}:\n{error}")
            return
        self.folder = os.path.dirname(file_path)
        self.drawing = drawing
        self.view_label.setText(file_name)
        self.clear_selection()
        self.picking = False
        self.layers_list.blockSignals(True)
        self.layers_list.clear()
        for name, shown in drawing.layers.items():
            item = QListWidgetItem(name, self.layers_list)
            item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if shown else Qt.Unchecked)
        self.layers_list.blockSignals(False)
        low, high = drawing.bounds()
        # the view doesn't reach further from the zero
        far = max(np.abs(low).max(), np.abs(high).max()) > GridScene.SIZE * 0.4
        self.set_position(low if far else np.zeros(2), 1.0)
        self.update_path()
        self.fit_view()
        text = f"Loaded {file_name} ({drawing.unit}). {SELECT_HINT}"
        if far:
            text += " The drawing is far from its zero, so the zero was set to its lower left corner."
        if drawing.ignored:
            text += "\nNot read: " + ", ".join(f"{count} x {kind}" for kind, count in drawing.ignored.items())
        self.hint_label.setText(text)

    def fit_view(self):
        low, high = self.drawing.bounds()
        self.view.fit(self.placed(low), self.placed(high))

    def placed(self, points):
        # from mm of the drawing to program coordinates
        return (points - self.zero) * self.scale

    def clear_selection(self):
        self.selected = set()
        self.first = None
        self.reverse = False
        self.turn = 0

    def layers_changed(self):
        items = [self.layers_list.item(row) for row in range(self.layers_list.count())]
        self.drawing.show_layers([item.text() for item in items if item.checkState() == Qt.Checked])
        if not self.selected <= set(self.drawing.shown):
            self.clear_selection()
        self.update_path()

    def element_clicked(self, index, single):
        if self.drawing is None or (index < 0 and single):
            return
        if single:
            self.selected ^= {index}
            self.turn = 0
            if self.first not in self.selected:
                self.first = min(self.selected, default=None)
        else:
            self.clear_selection()
            if index >= 0:
                self.selected = self.drawing.contour(index)
                self.first = index
        self.update_path()

    def reverse_clicked(self):
        self.reverse = not self.reverse
        self.update_path()

    def start_clicked(self):
        self.turn += -1 if self.reverse else 1 # on along the path
        self.update_path()

    def zero_clicked(self):
        if self.drawing is None:
            return
        low, high = self.drawing.bounds()
        points = {"Zero of the Drawing": np.zeros(2), "Lower Left of the Drawing": low,
                  "Center of the Drawing": (low + high) / 2}
        if self.path is not None:
            outline = self.path.points()
            low, high = outline.min(axis=0), outline.max(axis=0)
            points.update({"Start of the Path": self.path.start, "Lower Left of the Path": low,
                           "Center of the Path": (low + high) / 2})
        menu = QMenu()
        action_pick = menu.addAction("Pick Corner or Center")
        actions = {menu.addAction(name): point for name, point in points.items()}
        action = menu.exec(QCursor.pos())
        if action == action_pick:
            self.set_picking(True)
        elif action:
            self.picking = False
            self.set_position(actions[action], self.scale)
            self.update_path()
            self.fit_view()

    def set_picking(self, picking):
        if picking != self.picking:
            self.picking = picking
            self.update_path()

    def zero_picked(self, index):
        point, _ = self.drawing.marks[index]
        view_center = self.view.mapToScene(self.view.viewport().rect().center())
        move = (point - self.zero) * self.scale # the drawing stays where it is on the screen, the zero moves
        self.picking = False
        self.set_position(point, self.scale)
        self.update_path()
        self.view.centerOn(view_center.x() - move[0], view_center.y() + move[1])

    def set_position(self, zero, scale):
        self.zero = np.array(zero)
        self.scale = scale
        for widget, value in ((self.zero_x, zero[0]), (self.zero_y, zero[1]), (self.scale_input, scale)):
            widget.input.blockSignals(True)
            widget.input.setText(str(round(float(value), 3)))
            widget.input.blockSignals(False)

    def position_changed(self):
        # only the typed value, the others are shown rounded
        source = self.sender()
        if source is self.scale_input.input:
            scale = source.value(self.scale)
            self.scale = scale if scale > 0 else self.scale
        else:
            axis = 0 if source is self.zero_x.input else 1
            self.zero[axis] = source.value(self.zero[axis])
        self.update_path()

    def copy_clicked(self):
        QApplication.clipboard().setText(self.gcode.toPlainText())
        self.hint_label.show_success("✓  Copied. Paste it into the Path of a Mill Profile cycle.")

    def update_path(self):
        # the path of the selection, its G-code and the view
        self.path = None
        text, error, gcode, lines = SELECT_HINT, "", "", {}
        if self.drawing is None:
            text = "Load a DXF file, select a path in it and copy its G-code into the Path of a Mill Profile cycle."
        else:
            lines = {index: self.placed(self.drawing.segments[index].points()) for index in self.drawing.shown}
        if self.selected:
            try:
                self.path = self.drawing.path(self.selected, self.first, self.reverse, self.turn)
            except PathError as problem:
                error = problem.text
        if self.path is not None:
            placed = self.path.transformed(self.placed, lambda vector: vector * self.scale)
            gcode = placed.text()
            text = self.describe(placed)
        if self.picking:
            text = ("Click the corner (square) or center point (circle with a cross) that becomes X0 Y0. "
                    "Escape cancels.")
        self.gcode.setPlainText(gcode)
        self.copy_button.setEnabled(bool(gcode))
        self.reverse_button.setEnabled(bool(gcode))
        self.start_button.setEnabled(self.path is not None and self.path.closed())
        self.zero_button.setEnabled(self.drawing is not None)
        self.hint_label.setText(text, error)
        marks = [(self.placed(point), center) for point, center in self.drawing.marks] if self.picking else None
        self.view.show_drawing(lines, self.selected, None if self.path is None else self.placed(self.path.points()), marks)

    def describe(self, path):
        length = sum(segment.length() for segment in path.segments)
        if path.closed():
            kind = "Closed path"
            left = f"the {'inside' if path.signed_area() > 0 else 'outside'} of the path"
        else:
            kind = "Open path"
            left = "the left side along the arrows"
        return (f"{kind}, {len(path.segments)} moves, {length:.1f} mm, starts at the dot. Mill Profile removes the "
                f"material on {left}, with \"Material on the Right\" on the other side.\n{SELECT_HINT}")
