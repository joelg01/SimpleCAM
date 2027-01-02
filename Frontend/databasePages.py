import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QApplication, QInputDialog, QListWidget, QListWidgetItem, QMenu, \
    QMessageBox, QVBoxLayout, QWidget

from Backend.expression import evaluate
from Backend.i18n import tr
from Backend.tool import Tool
from Backend.toolLibrary import Cutter
from Frontend.CustomElements.cuttingDataTable import CuttingDataTable
from Frontend.CustomElements.bottomBar import ActionBar
from Frontend.CustomElements.hintBar import HintBar
from Frontend.CustomElements.panelRow import panel_row
from Frontend.CustomElements.pushButton import PushButton
from Frontend.CustomElements.userLabels import UserBigLabel
from Frontend.CustomElements.userWidgets import ParameterItemWidget, ParameterTextWidget, UserInteractWidget, \
    UserNoInteractWidget
from Frontend.colors import Colors, selected_item_style

LIST_STYLE = f"""
    QListWidget {{ outline: 0; }}
    QListWidget::item {{ padding: 4px; }}
    QListWidget::item:hover {{ background-color: {Colors.background_light}; }}
    QListWidget::item:selected {{ {selected_item_style()} }}
"""

# hints of the columns of the cutting data table that aren't values of a Tool
TABLE_HINTS = {
    "": tr("Click a value or its column for an explanation. **Double-click or type to change it**, it is saved right "
           "away. A right-click deletes the cutting data of a row."),
    "rpm": tr("RPM: calculated like the machine does: cutting speed × 1000 / (π × diameter), within the range of the spindle in the machine data (Settings)."),
    "feed": tr("Feed in mm/min: RPM × feed per tooth × tooth count."),
    "feed_finish": tr("Finish Feed in mm/min: RPM × finishing feed per tooth × tooth count."),
    "feed_plunge": tr("Plunge Feed in mm/min: RPM × plunge feed per tooth × tooth count."),
    "comment": tr("Comment: anything worth remembering about this cutter in this material, e.g. coolant, "
                  "chip clearing or how the surface came out."),
}


def bold_name(hint):
    # the name in front of the first ":" bold, like the parameter hints of the cycles
    return re.sub(r"^([^:.]{1,30}):", r"**\1:**", hint)


class DatabasePage(QWidget):
    """
    A page of the tool database: a list of entries (cutters or materials), the values of the selected one and the
    cutting data of its combinations. Every change is saved right away. Subclasses fill in the entries.
    """
    title = ""
    entries_title = ""
    by_material = True # the table rows are the materials of the selected entry, else its cutters
    add_label = "New"

    def __init__(self, library):
        super().__init__()
        self.setStyleSheet(f"background-color: {Colors.background_page};")
        self.library = library
        self.active = None
        self.hint_key = None

        self.hint_label = HintBar()

        list_widget = UserInteractWidget()
        list_box = QVBoxLayout(list_widget)
        list_box.setContentsMargins(0, 0, 0, 0)
        list_box.addWidget(UserBigLabel(self.entries_title))
        self.entry_list = QListWidget()
        self.entry_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.entry_list.setStyleSheet(LIST_STYLE)
        list_box.addWidget(self.entry_list)

        param_widget = UserNoInteractWidget()
        param_box = QVBoxLayout(param_widget)
        param_box.setContentsMargins(0, 0, 0, 0)
        self.param_label = UserBigLabel(self.title)
        param_box.addWidget(self.param_label)
        self.param_list = QListWidget()
        param_box.addWidget(self.param_list)

        table_widget = UserNoInteractWidget()
        table_box = QVBoxLayout(table_widget)
        table_box.setContentsMargins(0, 0, 0, 0)
        table_box.addWidget(UserBigLabel(tr("Cutting Data")))
        self.table = CuttingDataTable(library)
        table_box.addWidget(self.table)

        # the boxes side by side, their widths can be dragged
        middle_widget, _ = panel_row([(list_widget, 200, 150), (param_widget, 250, 200), (table_widget, None, 300)])

        # actions in the bottom bar of the window
        self.new_button = PushButton(self.add_label)
        self.modify_button = PushButton(tr("Modify"))
        self.add_data_button = PushButton(tr("Add Cutting Data"))
        self.actions = ActionBar([self.new_button, self.modify_button, self.add_data_button])

        layout = QVBoxLayout(self)
        layout.addWidget(self.hint_label)
        layout.addWidget(middle_widget)

        self.entry_list.itemClicked.connect(lambda: self.entry_selected(self.entry_list.currentRow()))
        self.entry_list.customContextMenuRequested.connect(self.show_list_menu)
        self.new_button.clicked.connect(self.new_clicked)
        self.modify_button.clicked.connect(lambda: self.show_modify_menu(QCursor.pos()))
        self.add_data_button.clicked.connect(lambda: self.show_add_data_menu(QCursor.pos()))
        self.table.keyFocused.connect(self.show_table_hint)
        self.table.changed.connect(lambda: self.show_table_hint(self.table.column_key(self.table.currentColumn())))
        self.table.customContextMenuRequested.connect(self.show_table_menu)

        self.load_all()

    ############################### For the subclasses

    def entries(self):
        return []

    def entry_label(self, entry):
        return ""

    def params(self, entry):
        # (key, label, value, kind) per row: kind "text" (one line), "number", "integer" (a count, at least 1) or
        # "comment" (several lines)
        return []

    def hint(self, key):
        return ""

    def set_param(self, entry, key, value):
        pass

    def table_entries(self, entry):
        return []

    def summary(self, entry):
        return ""

    def add_options(self, entry):
        # (label, callable that adds the cutting data and returns it) for the Add Cutting Data menu
        return []

    def create(self):
        return None

    def duplicate(self, entry):
        return None

    def delete(self, entry):
        pass

    def delete_question(self, entry):
        return tr("Delete {name}?").format(name=self.entry_label(entry))

    ############################### Page

    def showEvent(self, event):
        # the other pages change the library (a new material, a renamed cutter), show it as it is now
        super().showEvent(event)
        self.load_all(self.active if self.active in self.entries() else None)

    def load_all(self, entry = None):
        entries = self.entries()
        self.entry_list.clear()
        for e in entries:
            self.entry_list.addItem(self.entry_label(e))
        if entry is None and entries:
            entry = entries[0]
        self.active = entry
        self.param_list.clear()
        self.param_widgets = {} # key: input row
        if entry is None:
            self.param_label.setText(self.title)
            self.table.show_entries([], self.by_material)
            self.show_hint(self.summary(None))
            return
        self.entry_list.setCurrentRow(entries.index(entry))
        self.param_label.setText(self.entry_label(entry))
        for key, label, value, kind in self.params(entry):
            self.add_param_row(key, label, value, kind)
        self.table.show_entries(self.table_entries(entry), self.by_material)
        self.show_hint(self.summary(entry))

    def entry_selected(self, row):
        entries = self.entries()
        if 0 <= row < len(entries):
            self.load_all(entries[row])

    def add_param_row(self, key, label, value, kind):
        item = QListWidgetItem(self.param_list)
        if kind == "comment":
            widget = ParameterTextWidget(label, value, code=False)
            widget.input.textChanged.connect(lambda k=key, w=widget: self.param_changed(k, w.input.toPlainText()))
        else:
            shown = int(value) if kind == "integer" else float(value) if kind == "number" else value
            widget = ParameterItemWidget(label, shown)
            widget.input.textChanged.connect(lambda text, k=key, w=widget: self.param_changed(k, text, w))
        item.setSizeHint(widget.sizeHint())
        self.param_list.setItemWidget(item, widget)
        self.param_widgets[key] = widget
        widget.input.focused.connect(lambda k=key: self.show_param_hint(k))
        widget.label.clicked.connect(lambda k=key: self.param_label_clicked(k))

    def show_value(self, key, value):
        # a value that changed with another one, without taking it as an input
        widget = self.param_widgets.get(key)
        if widget is not None:
            widget.input.blockSignals(True)
            widget.input.setText(f"{value:g}")
            widget.input.blockSignals(False)

    def param_label_clicked(self, key):
        focused = QApplication.focusWidget()
        if focused is not None and self.param_list.isAncestorOf(focused):
            focused.clearFocus()
        self.show_param_hint(key)

    def param_changed(self, key, text, widget = None):
        entry = self.active
        kinds = {k: kind for k, _, _, kind in self.params(entry)}
        if kinds[key] == "integer":
            value = evaluate(text)
            whole = value is not None and value >= 1 and abs(value - round(value)) < 1e-9
            widget.set_error(not whole) # red for 2.5 or 0, the last whole number stays
            if not whole:
                return
            self.set_param(entry, key, round(value))
        elif kinds[key] == "number":
            value = evaluate(text)
            if value is None or value < 0:
                return # incomplete input like "" or "6/", keep the last value
            self.set_param(entry, key, value)
        else:
            self.set_param(entry, key, text)
        self.library.save()
        self.entry_list.item(self.entries().index(entry)).setText(self.entry_label(entry))
        self.param_label.setText(self.entry_label(entry))
        for row in range(self.table.rowCount()):
            self.table.fill_row(row) # the RPM and feeds follow the diameter and tooth count
        if self.hint_key is not None:
            self.show_param_hint(self.hint_key)

    def show_hint(self, text):
        self.hint_key = None
        self.hint_label.setText(text)

    def show_param_hint(self, key):
        self.hint_label.setText(bold_name(self.hint(key)))
        self.hint_key = key

    def show_table_hint(self, key):
        hint = TABLE_HINTS.get(key) or Tool.hints.get(key, "")
        entry = self.table.current_entry()
        if entry is not None and key in TABLE_HINTS and key not in ("", "comment"):
            cutter = self.library.cutter(entry.cutter)
            if cutter is not None:
                hint += "\n" + tr("For {cutter} in {material}: ").format(cutter=cutter.label(), material=entry.material) \
                        + self.calculated_text(cutter, entry)
        self.hint_label.setText(bold_name(hint))
        self.hint_key = None

    def calculated_text(self, cutter, entry):
        rpm, feed, finish, plunge = self.library.calculated(cutter, entry)
        return tr("RPM {rpm}, feed {feed} mm/min, finishing feed {finish} mm/min, plunge feed {plunge} mm/min.").format(
            rpm=rpm, feed=feed, finish=finish, plunge=plunge)

    ############################### Menus

    def new_clicked(self):
        entry = self.create()
        self.library.save()
        self.load_all(entry)

    def show_list_menu(self, pos):
        row = self.entry_list.row(self.entry_list.itemAt(pos))
        if row < 0:
            return
        self.entry_selected(row)
        self.show_modify_menu(self.entry_list.mapToGlobal(pos))

    def show_modify_menu(self, pos):
        if self.active is None:
            return
        menu = QMenu()
        duplicate = menu.addAction(tr("Duplicate (with its cutting data)"))
        delete = menu.addAction(tr("Delete"))
        action = menu.exec(pos)
        if action == duplicate:
            entry = self.duplicate(self.active)
            self.library.save()
            self.load_all(entry)
        elif action == delete:
            if QMessageBox.question(self, tr("Delete"), self.delete_question(self.active)) != QMessageBox.Yes:
                return
            self.delete(self.active)
            self.library.save()
            self.load_all()

    def show_add_data_menu(self, pos):
        if self.active is None:
            self.show_hint(tr("Create one with \"{button}\" first.").format(button=self.add_label))
            return
        options = self.add_options(self.active)
        if not options:
            self.show_hint(tr("There is nothing to add: every combination already has cutting data."))
            return
        menu = QMenu()
        actions = {menu.addAction(label): add for label, add in options}
        action = menu.exec(pos)
        if action is None:
            return
        entry = actions[action]()
        if entry is None:
            return
        self.library.save()
        self.load_all(self.active)
        row = self.table.entries.index(entry)
        self.table.setCurrentCell(row, 1)
        self.table.setFocus()

    def show_table_menu(self, pos):
        entry = self.table.current_entry() if self.table.itemAt(pos) is not None else None
        if entry is None:
            return
        cutter = self.library.cutter(entry.cutter)
        name = tr("{cutter} in {material}").format(cutter=cutter.label() if cutter else tr("the cutter"),
                                                   material=entry.material)
        menu = QMenu()
        delete = menu.addAction(tr("Delete the cutting data of {name}").format(name=name))
        if menu.exec(self.table.viewport().mapToGlobal(pos)) == delete:
            if QMessageBox.question(self, tr("Delete"),
                                    tr("Delete the cutting data of {name}?").format(name=name)) != QMessageBox.Yes:
                return
            self.library.delete_cutting_data(entry)
            self.library.save()
            self.load_all(self.active)


class CuttersPage(DatabasePage):
    """The cutter catalog: geometry of each cutter type and its cutting data in the materials."""
    title = tr("Cutter")
    entries_title = tr("Cutters")
    by_material = True
    add_label = tr("New Cutter")
    hints = {
        "name": tr("Name: e.g. \"4 mm 3-flute carbide, aluminium\". The tools on the tools page choose a cutter by it."),
        "comment": tr("Comment: anything about this cutter, e.g. coating, supplier, where it is stored."),
        **{key: Tool.hints[key] for key in Cutter.fields},
        "corner_radius": Tool.hints["corner_radius"],
        "shank_diameter": Tool.hints["shank_diameter"],
        "flank_angle": Tool.hints["flank_angle"],
    }

    def entries(self):
        return self.library.cutters

    def entry_label(self, cutter):
        return cutter.label()

    def params(self, cutter):
        return ([("name", tr("Name"), cutter.name, "text")]
                + [(key, label, cutter.value(key), "integer" if key == "tooth_count" else "number")
                   for key, label in Cutter.ROWS]
                + [("comment", tr("Comment"), cutter.comment, "comment")])

    def hint(self, key):
        return self.hints[key]

    def set_param(self, cutter, key, value):
        if key in dict(Cutter.ROWS):
            self.param_widgets[key].set_error(not cutter.set_geometry(key, value))
            if key == "diameter" and cutter.shank_diameter is None:
                self.show_value("shank_diameter", cutter.shank()) # it follows the diameter
            # red while larger than the radius (a ball end mill has half the diameter)
            self.param_widgets["corner_radius"].set_error(not cutter.corner_valid())
        else:
            setattr(cutter, key, value)

    def table_entries(self, cutter):
        return self.library.data_of_cutter(cutter.id)

    def summary(self, cutter):
        if cutter is None:
            return tr("No cutters yet. Create one with \"New Cutter\": its geometry, then its cutting data for each "
                      "material with \"Add Cutting Data\". The tools on the tools page use a cutter.")
        tools = ", ".join(f"T{tool.number}" for tool in self.library.tools_of_cutter(cutter.id)) or tr("no tool yet")
        materials = len(self.library.data_of_cutter(cutter.id))
        return (tr("**{cutter}**: used by {tools}, cutting data for {count} of {total} materials. Click a value or its "
                   "name for an explanation.").format(cutter=cutter.label(), tools=tools, count=materials,
                                                      total=len(self.library.materials))
                + (f"\n{cutter.comment}" if cutter.comment else ""))

    def add_options(self, cutter):
        have = {entry.material for entry in self.library.data_of_cutter(cutter.id)}
        options = [(material.name, lambda name=material.name: self.library.set_cutting_data(cutter.id, name))
                   for material in self.library.materials if material.name not in have]
        return options + [(tr("New Material..."), lambda: self.new_material(cutter))]

    def new_material(self, cutter):
        name, ok = QInputDialog.getText(self, tr("New Material"), tr("Name of the material:"))
        if not ok or not name.strip():
            return None
        material = self.library.add_material(name)
        return self.library.set_cutting_data(cutter.id, material.name)

    def create(self):
        return self.library.add_cutter()

    def duplicate(self, cutter):
        return self.library.duplicate_cutter(cutter)

    def delete(self, cutter):
        self.library.delete_cutter(cutter)

    def delete_question(self, cutter):
        tools = self.library.tools_of_cutter(cutter.id)
        text = tr("Delete {cutter} and its cutting data?").format(cutter=cutter.label())
        if tools:
            text += " " + tr("{tools} use it and won't have a cutter then.").format(
                tools=", ".join(f"T{tool.number}" for tool in tools))
        return text


class MaterialsPage(DatabasePage):
    """The materials and the cutting data of the cutters in each one."""
    title = tr("Material")
    entries_title = tr("Materials")
    by_material = False
    add_label = tr("New Material")
    hints = {
        "name": tr("Name: e.g. \"Aluminium 6082\". **Programs refer to the material by its name** (Stock entry), "
                   "a program of the old name has to choose it again after renaming."),
        "comment": tr("Comment: anything about this material, e.g. coolant, clamping, how it behaves."),
    }

    def entries(self):
        return self.library.materials

    def entry_label(self, material):
        return material.name

    def params(self, material):
        return [("name", tr("Name"), material.name, "text"), ("comment", tr("Comment"), material.comment, "comment")]

    def hint(self, key):
        return self.hints[key]

    def set_param(self, material, key, value):
        if key == "name":
            if value.strip():
                self.library.rename_material(material, value)
        else:
            material.comment = value

    def table_entries(self, material):
        return self.library.data_of_material(material.name)

    def summary(self, material):
        if material is None:
            return tr("No materials yet. Create one with \"New Material\", then the cutting data of each cutter in "
                      "it with \"Add Cutting Data\". A program chooses its material on the Stock entry.")
        count = len(self.library.data_of_material(material.name))
        return (tr("**{material}**: cutting data for {count} of {total} cutters. Click a value or its name for an "
                   "explanation.").format(material=material.name, count=count, total=len(self.library.cutters))
                + (f"\n{material.comment}" if material.comment else ""))

    def add_options(self, material):
        have = {entry.cutter for entry in self.library.data_of_material(material.name)}
        return [(cutter.label(), lambda cutter_id=cutter.id: self.library.set_cutting_data(cutter_id, material.name))
                for cutter in self.library.cutters if cutter.id not in have]

    def create(self):
        return self.library.add_material(tr("New Material"))

    def duplicate(self, material):
        return self.library.duplicate_material(material)

    def delete(self, material):
        self.library.delete_material(material)

    def delete_question(self, material):
        return tr("Delete {material} and its cutting data? Programs of this material have to choose another "
                  "one.").format(material=material.name)
