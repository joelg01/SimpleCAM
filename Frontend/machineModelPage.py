import os
from functools import partial

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QCursor
from PySide6.QtWidgets import QApplication, QColorDialog, QFileDialog, QGridLayout, QHBoxLayout, QLabel, \
    QListWidget, QListWidgetItem, QMenu, QMessageBox, QPushButton, QSlider, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

from Backend.expression import evaluate
from Backend.i18n import tr
from Backend.machineLimits import LINEAR
from Backend.machineModel import AXES, ConfigurationError, DEFAULT_DIRECTION, DIRECTIONS, ROTARY, TOOL, WORKPIECE
from Frontend.colors import Colors, selected_item_style
from Frontend.CustomElements.bottomBar import ActionBar
from Frontend.CustomElements.hintBar import HintBar
from Frontend.CustomElements.machineModelView import MachineModelView
from Frontend.CustomElements.panelRow import panel_row
from Frontend.CustomElements.pushButton import PushButton
from Frontend.CustomElements.userLabels import UserBigLabel, UserSmallLabel
from Frontend.CustomElements.userWidgets import ParameterCheckboxWidget, ParameterChoiceWidget, ParameterItemWidget, \
    UserInteractWidget, UserNoInteractWidget

SLIDER_STEPS = 10 # per mm or degree
PART = Qt.UserRole # id of the part of a tree item
TREE_STYLE = f"""
    QTreeWidget {{ outline: 0; }}
    QTreeWidget::item {{ padding: 4px; }}
    QTreeWidget::item:hover {{ background-color: {Colors.background_light}; }}
    QTreeWidget::item:selected {{ {selected_item_style()} }}
"""

OVERVIEW = tr("The 3D model of the machine: one **STL file per part that moves as one piece**. Attach each part to the "
              "part that carries it and choose the axis that moves it. The sliders below the view move the axes to check "
              "it.\nExport all STL files **in mm, Z up, from the same zero with every axis at 0**, then they fit together "
              "without placing them. Changes are saved right away.")
MACHINE_OVERVIEW = tr("**Machine Data**: what the spindle and the axes can do. The programs use it for the RPM, the feeds and the "
                      "time of the simulation, **also without a 3D model**. Changes are saved right away.")
HINTS = {
    "spindle": tr("**Spindle Speed**: the slowest and fastest RPM of the spindle. A tool whose cutting speed needs another one "
                  "runs at the limit, its feeds follow the RPM. **The Klipper macros Set_Spindle_RPM and Tool have limits of "
                  "their own (3500 and 25000), change them too**: below its minimum Set_Spindle_RPM turns the spindle off."),
    "velocities": tr("**Max. Velocity** of the axis in mm/min (Klipper has mm/s: times 60, max_velocity and max_z_velocity in "
                     "printer.cfg). Moves in the job and the simulation are slowed down so that no axis has to be faster. "
                     "**Travel moves run at 15000 mm/min at most.** With B turned the limits stay with the axes of the "
                     "machine."),
    "accelerations": tr("**Acceleration** of the axis in mm/s² (Klipper: max_accel and max_z_accel in printer.cfg). **Only for the "
                        "time of the simulation**, the job doesn't change: the controller of the machine accelerates by "
                        "itself."),
    "name": tr("**Name** of the part in the list."),
    "parent": tr("**Attached to**: the part that carries this one and takes it along when it moves, e.g. the spindle head "
                 "on the Z carriage. The frame isn't attached to anything."),
    "axis": tr("**Moved by**: the axis that moves this part against the part it is attached to. A part that only goes "
               "along with another one is **Fixed**, e.g. a motor on a carriage."),
    "direction": tr("**Direction**: where the part moves when the axis value gets larger, or the axis it turns around by the "
                    "right hand rule. The arrow in the view shows it. **A table moves the opposite way of its axis**: if Y "
                    "moves the table, choose -Y, for a table turned by A choose -X, by C -Z."),
    "pivot": tr("**Pivot**: a point on the axis the part turns around, measured from the zero of the part it is attached "
                "to, with every axis at 0. The position along the axis doesn't matter. The line in the view shows the "
                "axis."),
    "limits": tr("**Travel**: the smallest and largest value of this axis, the range of its slider. It belongs to the axis, so "
                 "it is the same for every part the axis moves."),
    "increment": tr("**Increment**: for a modulo axis, which only stops at fixed angles (e.g. a head that locks in teeth): "
                    "the degrees between them, counted from 0. 5 allows 0, 5, 10 and so on. **0: it stops at any angle.** "
                    "Rotate Axes and the Rotary Pattern show an error for other angles, and a side of a STEP part is only "
                    "turned to angles the axis can stop at. It belongs to the axis, like the travel."),
    "carries": tr("**Carries**: for the simulation, choose the part that holds the **tool** (the spindle) and the one the "
                  "**workpiece** is on (the table). Each is on one part only. The crosses in the view show where."),
    "mount": tr("**Tool / Workpiece**: the point measured from the zero of the part it is attached to, with every axis at "
                "0. For the tool the **spindle nose**, where the length of a tool is 0. For the workpiece the point on the table **under the middle of "
                "the stock**."),
    "position": tr("**Position**: where the zero of the STL file is, measured from the zero of the part it is attached to "
                   "(from the machine zero if it isn't attached), with every axis at 0. The parts attached to this one "
                   "are measured from here and move along. 0 for files exported from the same zero. Another part to "
                   "attach it to keeps it in place and changes the numbers."),
    "rotation": tr("**Rotation**: turns the STL file around its own zero by degrees around X, then Y, then Z, e.g. X = 90 for "
                   "a file with Y up."),
    "color": tr("**Color** of the part in the view. The selected part is orange."),
    "visible": tr("**Visible**: not ticked hides the part, to see what is behind it. The parts attached to it stay."),
}


class MachineModelPage(QWidget):
    """
    Editor of the machine model (Backend/machineModel.py), opened from the settings page: the tree of the parts, the
    parameters of the selected one and the machine in 3D with a slider per axis. Every change is saved right away.
    """
    def __init__(self, model):
        super().__init__()
        self.setStyleSheet(f"background-color: {Colors.background_page};")
        self.model = model # shared with the simulation
        self.active = None
        self.loaded = False # the STL files are read when the page is shown the first time
        self.param_widgets = {} # (key, index): input row

        self.hint_label = HintBar()

        tree_widget = UserInteractWidget()
        tree_box = QVBoxLayout(tree_widget)
        tree_box.setContentsMargins(0, 0, 0, 0)
        tree_box.addWidget(UserBigLabel(tr("Parts")))
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(14)
        self.tree.setStyleSheet(TREE_STYLE)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        tree_box.addWidget(self.tree)

        param_widget = UserNoInteractWidget()
        param_box = QVBoxLayout(param_widget)
        param_box.setContentsMargins(0, 0, 0, 0)
        self.param_label = UserBigLabel("")
        param_box.addWidget(self.param_label)
        self.param_list = QListWidget()
        param_box.addWidget(self.param_list)

        view_widget = UserNoInteractWidget()
        view_box = QVBoxLayout(view_widget)
        view_box.setContentsMargins(0, 0, 0, 0)
        view_box.addWidget(UserBigLabel(tr("Machine Model")))
        self.view = MachineModelView(self.model)
        view_box.addWidget(self.view, 1)
        self.sliders_widget = QWidget()
        self.sliders_grid = QGridLayout(self.sliders_widget)
        self.sliders_grid.setContentsMargins(8, 4, 8, 4)
        view_box.addWidget(self.sliders_widget)
        self.sliders = {} # axis: (slider, value label)
        self.zero_button = PushButton(tr("All Axes to 0"))
        self.fit_button = PushButton(tr("Fit View"))
        view_buttons = QHBoxLayout()
        view_buttons.setContentsMargins(8, 0, 8, 4)
        for button in (self.zero_button, self.fit_button):
            button.setFixedHeight(26)
            view_buttons.addWidget(button)
        view_box.addLayout(view_buttons)

        row, _ = panel_row([(tree_widget, 220, 150), (param_widget, 270, 220), (view_widget, None, 300)])
        layout = QVBoxLayout(self)
        layout.addWidget(self.hint_label)
        layout.addWidget(row)

        # actions in the bottom bar of the window, the window connects the back button
        self.back_button = PushButton(tr("Back"))
        self.add_button = PushButton(tr("Add STL"))
        self.modify_button = PushButton(tr("Modify"))
        self.configuration_button = PushButton(tr("Configuration"))
        self.actions = ActionBar([self.back_button, self.add_button, self.modify_button,
                                  self.configuration_button])

        self.tree.currentItemChanged.connect(self.item_selected)
        self.tree.customContextMenuRequested.connect(self.show_tree_menu)
        self.view.partClicked.connect(lambda id: self.select(self.model.get(id)))
        self.add_button.clicked.connect(self.add_clicked)
        self.modify_button.clicked.connect(lambda: self.show_modify_menu(QCursor.pos()))
        self.configuration_button.clicked.connect(lambda: self.show_configuration_menu(QCursor.pos()))
        self.zero_button.clicked.connect(self.axes_to_zero)
        self.fit_button.clicked.connect(self.view.fit)

    def showEvent(self, event):
        super().showEvent(event)
        if not self.loaded:
            self.loaded = True
            QTimer.singleShot(0, self.load_model) # the page is drawn first, large files take a moment

    def load_model(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.view.load_parts()
        finally:
            QApplication.restoreOverrideCursor()
        self.load_all(self.model.parts[0] if self.model.parts else None)
        if self.model.broken_file is not None:
            self.hint_label.setText(OVERVIEW, tr("The saved model couldn't be read, it was kept as {name}").format(
                name=os.path.basename(self.model.broken_file)))

    def load_all(self, part = None):
        # everything from the model, with this part selected
        self.load_tree(part)
        self.load_sliders()
        self.select(part)
        if self.model.parts and not self.view.fitted:
            QTimer.singleShot(0, self.view.fit) # once the sliders have taken their space

    ############################### Parts

    def load_tree(self, selected):
        self.tree.blockSignals(True)
        self.tree.clear()

        def add(parent, item):
            for part in self.model.children(parent):
                child = QTreeWidgetItem(item, [self.part_label(part)])
                child.setData(0, PART, part.id)
                error = self.view.file_errors.get(part.id)
                if error:
                    child.setBackground(0, QColor(Colors.error))
                    child.setToolTip(0, error)
                add(part, child)
                if part is selected:
                    self.tree.setCurrentItem(child)
        machine = QTreeWidgetItem(self.tree.invisibleRootItem(), [tr("Machine Data")]) # no part, always the first one
        if selected is None:
            self.tree.setCurrentItem(machine)
        add(None, self.tree.invisibleRootItem())
        self.tree.expandAll()
        self.tree.blockSignals(False)

    @staticmethod
    def part_label(part):
        name = part.name or tr("(no name)")
        return f"{name}  [{part.axis}]" if part.axis else name

    def tree_item(self, part, item = None):
        if part is None:
            return self.tree.topLevelItem(0) # the machine data
        item = item or self.tree.invisibleRootItem()
        for index in range(item.childCount()):
            child = item.child(index)
            found = child if child.data(0, PART) == part.id else self.tree_item(part, child)
            if found is not None:
                return found
        return None

    def item_selected(self, item, previous = None):
        if item is not None:
            self.select(self.model.get(item.data(0, PART)))

    def select(self, part):
        self.active = self.view.selected = part
        self.tree.blockSignals(True)
        self.tree.setCurrentItem(self.tree_item(part))
        self.tree.blockSignals(False)
        self.view.refresh()
        self.load_params()
        if part is None and self.model.parts:
            self.hint_label.setText(MACHINE_OVERVIEW)
        elif part is None:
            self.hint_label.setText(MACHINE_OVERVIEW + "\n" + OVERVIEW)
        else:
            self.hint_label.setText(OVERVIEW, self.view.file_errors.get(part.id, ""))

    def add_clicked(self):
        files, _ = QFileDialog.getOpenFileNames(self, tr("Add STL Files"), "", tr("STL Files (*.stl);;All Files (*)"))
        self.add_files(files)

    def add_files(self, files):
        part, errors = None, []
        for file in files:
            try:
                part = self.model.add(file)
            except OSError as error:
                errors.append(str(error))
        if part is not None:
            self.model.save()
            self.load_files(part)
        if errors:
            self.hint_label.setText(OVERVIEW, "\n".join(errors))

    def load_files(self, part):
        # shows new or replaced files
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.view.load_parts()
        finally:
            QApplication.restoreOverrideCursor()
        self.load_all(part)

    def show_tree_menu(self, pos):
        item = self.tree.itemAt(pos)
        if item is not None:
            self.tree.setCurrentItem(item)
            self.show_modify_menu(self.tree.viewport().mapToGlobal(pos))

    def show_modify_menu(self, pos):
        if self.active is None:
            return
        menu = QMenu()
        replace = menu.addAction(tr("Replace STL File"))
        delete = menu.addAction(tr("Delete"))
        action = menu.exec(pos)
        if action == replace:
            file, _ = QFileDialog.getOpenFileName(self, tr("Replace STL File"), "", tr("STL Files (*.stl);;All Files (*)"))
            if file:
                self.replace_file(file)
        elif action == delete:
            question = tr("Delete {name}? The parts attached to it stay.").format(name=self.part_label(self.active))
            if QMessageBox.question(self, tr("Delete"), question) == QMessageBox.Yes:
                self.delete_active()

    def replace_file(self, file):
        try:
            old = self.model.replace_file(self.active, file)
        except OSError as error:
            self.hint_label.setText(OVERVIEW, str(error))
            return
        self.model.save()
        self.model.remove_file(old)
        self.load_files(self.active)

    def delete_active(self):
        part = self.active
        self.model.delete(part)
        self.model.save()
        self.model.remove_file(part.file)
        self.active = self.view.selected = None
        self.view.load_parts()
        self.load_all(self.model.get(part.parent) or (self.model.parts[0] if self.model.parts else None))

    ############################### Configurations

    def show_configuration_menu(self, pos):
        menu = QMenu()
        save = menu.addAction(tr("Save Configuration"))
        load = menu.addAction(tr("Import Configuration"))
        action = menu.exec(pos)
        if action == save:
            self.save_clicked()
        elif action == load:
            self.import_clicked()

    def save_clicked(self):
        # True if it was saved
        path, _ = QFileDialog.getSaveFileName(self, tr("Save Configuration"), "machine.zip",
                                              tr("Machine Configurations (*.zip)"))
        return bool(path) and self.save_configuration(path)

    def save_configuration(self, path):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.model.export_configuration(path)
        except ConfigurationError as error:
            self.hint_label.setText(OVERVIEW, str(error))
            return False
        finally:
            QApplication.restoreOverrideCursor()
        self.hint_label.show_success(tr("Saved {name}").format(name=os.path.basename(path)))
        return True

    def import_clicked(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Import Configuration"), "", tr("Machine Configurations (*.zip)"))
        if path and self.confirm_replace():
            self.import_configuration(path)

    def confirm_replace(self):
        # the import replaces the model and there is no undo: save it first, replace it or cancel
        if not self.model.parts and not self.model.has_machine_data():
            return True
        box = QMessageBox(QMessageBox.Question, tr("Import Configuration"),
                          tr("The import replaces the current machine model. Save it as a configuration first?"),
                          QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, self)
        box.setDefaultButton(QMessageBox.Save)
        answer = box.exec()
        return answer == QMessageBox.Discard or (answer == QMessageBox.Save and self.save_clicked())

    def import_configuration(self, path):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.model.import_configuration(path)
        except ConfigurationError as error:
            self.hint_label.setText(OVERVIEW, str(error))
            return
        finally:
            QApplication.restoreOverrideCursor()
        self.view.values = {}
        self.view.fitted = False # another machine, the camera goes to it
        self.active = self.view.selected = None
        self.load_files(self.model.parts[0] if self.model.parts else None)
        if not self.view.file_errors:
            self.hint_label.show_success(tr("Imported {name}").format(name=os.path.basename(path)))

    ############################### Parameters

    def load_params(self):
        self.param_list.clear()
        self.param_widgets = {}
        part = self.active
        if part is None:
            self.param_label.setText(tr("Machine Data"))
            self.add_numbers("spindle", [tr("Min. Spindle Speed"), tr("Max. Spindle Speed")], self.model.spindle)
            self.add_numbers("velocities", [tr("Max. Velocity {axis}").format(axis=axis) for axis in LINEAR],
                             [self.model.velocities[axis] for axis in LINEAR])
            self.add_numbers("accelerations", [tr("Acceleration {axis}").format(axis=axis) for axis in LINEAR],
                             [self.model.accelerations[axis] for axis in LINEAR])
            return
        self.param_label.setText(self.part_label(part))
        row = ParameterItemWidget(tr("Name"), part.name)
        row.input.textChanged.connect(self.name_changed)
        self.add_row("name", row)
        parents = [(tr("(nothing)"), None)] + [(p.name or tr("(no name)"), p.id) for p in self.model.possible_parents(part)]
        self.add_choice("parent", tr("Attached to"), parents)
        self.add_choice("axis", tr("Moved by"), [(tr("Fixed"), "")] + [(axis, axis) for axis in AXES])
        if part.axis:
            self.add_choice("direction", tr("Direction"), [(direction, direction) for direction in DIRECTIONS])
            if part.axis in ROTARY:
                self.add_numbers("pivot", [tr("Pivot {axis}").format(axis=axis) for axis in "XYZ"], part.pivot)
            self.add_numbers("limits", [tr("{axis} Minimum").format(axis=part.axis), tr("{axis} Maximum").format(axis=part.axis)],
                             self.model.limits[part.axis])
            if part.axis in ROTARY:
                self.add_numbers("increment", [tr("{axis} Increment").format(axis=part.axis)], [self.model.increments[part.axis]])
        self.add_choice("carries", tr("Carries"), [(tr("(nothing)"), ""), (tr("Tool"), TOOL), (tr("Workpiece"), WORKPIECE)])
        if part.carries:
            name = tr("Spindle Nose {axis}") if part.carries == TOOL else tr("Workpiece {axis}")
            self.add_numbers("mount", [name.format(axis=axis) for axis in "XYZ"], part.mount)
        self.add_numbers("position", [tr("Position {axis}").format(axis=axis) for axis in "XYZ"], part.position)
        self.add_numbers("rotation", [tr("Rotation {axis}").format(axis=axis) for axis in "XYZ"], part.rotation)

        visible = ParameterCheckboxWidget(tr("Visible"))
        visible.input.setChecked(part.visible)
        visible.input.toggled.connect(lambda checked: self.set_value("visible", checked))
        self.add_row("visible", visible)
        self.color_button = QPushButton(tr("Color"))
        self.color_button.setStyleSheet(f"background-color: {part.color}; color: #000000;")
        self.color_button.clicked.connect(self.choose_color)
        item = QListWidgetItem(self.param_list)
        item.setSizeHint(self.color_button.sizeHint())
        self.param_list.setItemWidget(item, self.color_button)

    def add_row(self, key, widget, index = 0):
        item = QListWidgetItem(self.param_list)
        item.setSizeHint(widget.sizeHint())
        self.param_list.setItemWidget(item, widget)
        self.param_widgets[key, index] = widget
        widget.input.focused.connect(partial(self.show_hint, key))
        widget.label.clicked.connect(partial(self.show_hint, key))

    def add_choice(self, key, label, choices):
        row = ParameterChoiceWidget(label, choices, getattr(self.active, key))
        row.input.currentIndexChanged.connect(lambda index: self.choice_changed(key, row.input.itemData(index)))
        self.add_row(key, row)

    def add_numbers(self, key, labels, values):
        for index, (label, value) in enumerate(zip(labels, values)):
            whole = key in ("spindle", "velocities", "accelerations") and value == int(value) # shown without decimals
            row = ParameterItemWidget(label, int(value) if whole else value)
            row.input.textChanged.connect(partial(self.number_changed, key, index, values))
            self.add_row(key, row, index)

    def show_hint(self, key):
        self.hint_label.setText(HINTS[key])

    def set_value(self, key, value):
        setattr(self.active, key, value)
        self.model.save()
        self.view.refresh()

    def name_changed(self, text):
        self.set_value("name", text)
        self.param_label.setText(self.part_label(self.active))
        self.tree_item(self.active).setText(0, self.part_label(self.active))

    def choice_changed(self, key, value):
        part = self.active
        if key == "axis" and value:
            part.direction = DEFAULT_DIRECTION[value]
        if key == "carries":
            self.model.set_carrier(part, value, self.view.default_mount(part, value) if value else part.mount)
        if key == "parent":
            self.model.set_parent(part, value) # stays where it is, its points get measured from the new zero
        self.set_value(key, value)
        if key != "direction":
            # other rows and another tree; later, the dropdown that sent this would be deleted
            QTimer.singleShot(0, lambda: self.choice_applied(part, key))

    def choice_applied(self, part, key):
        if part is not self.active:
            return
        self.load_all(part)
        self.show_hint(key)

    def number_changed(self, key, index, values, text):
        value = evaluate(text)
        if value is None:
            return # incomplete input like "" or "-", keep the last value
        if key in ("velocities", "accelerations"):
            valid = value > 0
            self.param_widgets[key, index].set_error(not valid)
            if valid: # else the last valid one stays
                getattr(self.model, key)[LINEAR[index]] = float(value)
                self.model.save()
            return
        if key == "increment":
            valid = value >= 0
            self.param_widgets[key, index].set_error(not valid)
            if valid:
                self.model.increments[self.active.axis] = float(value)
                self.load_sliders()
                self.model.save()
                self.view.refresh()
            return
        if key in ("limits", "spindle"):
            limits = [value if i == index else evaluate(self.param_widgets[key, i].input.text()) for i in range(2)]
            valid = None not in limits and (limits[0] < limits[1] if key == "limits" else self.model.valid_spindle(*limits))
            for i in range(2):
                self.param_widgets[key, i].set_error(not valid)
            if not valid:
                return # the last valid values stay
            values[:] = [float(limit) for limit in limits]
            if key == "limits":
                self.load_sliders()
        else:
            values[index] = value
        self.model.save()
        self.view.refresh()

    def choose_color(self):
        color = QColorDialog.getColor(QColor(self.active.color), self, tr("Color"))
        if color.isValid():
            self.set_value("color", color.name())
            self.color_button.setStyleSheet(f"background-color: {color.name()}; color: #000000;")
        self.show_hint("color")

    ############################### Axes

    def load_sliders(self):
        # a slider per axis that moves a part, over its travel and 0, the position the model is defined at
        while self.sliders_grid.count():
            widget = self.sliders_grid.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        self.sliders = {}
        values = {}
        for row, axis in enumerate(self.model.used_axes()):
            low, high = self.model.limits[axis]
            low, high = min(low, 0.0), max(high, 0.0)
            values[axis] = min(max(self.view.values.get(axis, 0.0), low), high)
            slider = QSlider(Qt.Horizontal)
            slider.setRange(round(low * SLIDER_STEPS), round(high * SLIDER_STEPS))
            increment = self.model.increments.get(axis, 0.0)
            values[axis] = self.stop_at(axis, values[axis])
            slider.setValue(round(values[axis] * SLIDER_STEPS))
            slider.setSingleStep(max(round(increment * SLIDER_STEPS), 1))
            slider.setPageStep(max(round(increment * SLIDER_STEPS), 10 * SLIDER_STEPS))
            name, value_label = UserSmallLabel(axis), QLabel()
            name.setFixedWidth(30)
            value_label.setFixedWidth(80)
            value_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            for column, widget in enumerate((name, slider, value_label)):
                self.sliders_grid.addWidget(widget, row, column)
            self.sliders[axis] = (slider, value_label)
            self.show_axis_value(axis, values[axis])
            slider.valueChanged.connect(partial(self.axis_moved, axis))
        self.sliders_widget.setVisible(bool(self.sliders))
        self.view.values = values

    def stop_at(self, axis, value):
        # the nearest position in the travel where the axis can stop
        increment = self.model.increments.get(axis, 0.0)
        if increment <= 0:
            return value
        low, high = self.model.limits[axis]
        nearest = round(value / increment) * increment
        return nearest if min(low, 0.0) <= nearest <= max(high, 0.0) else int(value / increment) * increment # towards 0

    def show_axis_value(self, axis, value):
        self.sliders[axis][1].setText(f"{value:.1f}" + ("°" if axis in ROTARY else " mm"))

    def axis_moved(self, axis, steps):
        value = self.stop_at(axis, steps / SLIDER_STEPS)
        slider = self.sliders[axis][0]
        slider.blockSignals(True)
        slider.setValue(round(value * SLIDER_STEPS))
        slider.blockSignals(False)
        self.view.values[axis] = value
        self.show_axis_value(axis, value)
        self.view.refresh()

    def axes_to_zero(self):
        for slider, _ in self.sliders.values():
            slider.setValue(0)
