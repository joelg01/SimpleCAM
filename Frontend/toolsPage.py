import os
import re

from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QHBoxLayout, QWidget, QVBoxLayout, QListWidget, QListWidgetItem, QMenu, \
    QMessageBox, QFileDialog, QApplication, QInputDialog

from Backend.expression import evaluate
from Backend.tool import Tool
from Backend.toolLibrary import Cutter, ToolLibrary
from Frontend.CustomElements.hintBar import HintBar
from Frontend.CustomElements.pushButton import PushButton
from Frontend.CustomElements.toolView import ToolView
from Frontend.CustomElements.userLabels import UserBigLabel
from Frontend.CustomElements.userWidgets import UserInteractWidget, UserNoInteractWidget, ParameterItemWidget, \
    UserComboBox
from Frontend.CustomElements.userLabels import UserSmallLabel
from Frontend.CustomElements.valueDialog import ValueDialog
from Frontend.colors import Colors


class ToolsPage(QWidget):
    def __init__(self, switch_page, library):
        super().__init__()
        self.setStyleSheet(f"background-color: {Colors.background_page};")
        self.library = library # shared with the main page
        self.active_tool = None
        self.hint_key = None # parameter whose hint is shown, None for the tool summary
        self.open_cutter = None # set by the prepare page: shows a cutter on the cutters page

        ################################################################################################################
        ############################### Top Bar
        ################################################################################################################
        # hint bar: explains the selected tool or parameter
        top_bar_widget = HintBar()
        self.hint_label = top_bar_widget

        ################################################################################################################
        ############################### Middle (main part)
        ################################################################################################################
        # Tools Box
        tools_widget = UserInteractWidget()
        tools_widget.setFixedWidth(200)
        tools_box = QVBoxLayout(tools_widget)
        tools_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        tools_box.addWidget(UserBigLabel("Tools"))
        self.tools_list = QListWidget()
        self.tools_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tools_list.setStyleSheet(f"""
            QListWidget {{ outline: 0; }}
            QListWidget::item {{ padding: 4px; }}
            QListWidget::item:hover {{ background-color: {Colors.background_light}; }}
            QListWidget::item:selected {{ background-color: {Colors.background_label}; color: white; }}
        """)
        tools_box.addWidget(self.tools_list)

        # Parameters Box
        param_widget = UserNoInteractWidget()
        param_widget.setFixedWidth(250)
        param_box = QVBoxLayout(param_widget)
        param_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        self.param_label = UserBigLabel("Tool Data")
        param_box.addWidget(self.param_label)
        self.param_list = QListWidget()
        param_box.addWidget(self.param_list)

        # Tool geometry Box
        view_widget = UserNoInteractWidget()
        view_box = QVBoxLayout(view_widget)
        view_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        view_box.addWidget(UserBigLabel("Tool Geometry"))
        self.tool_view = ToolView()
        view_box.addWidget(self.tool_view)

        # Main middle Box
        middle_widget = QWidget()
        middle_widget.setStyleSheet(f"background-color: {Colors.background_medium};")
        middle = QHBoxLayout(middle_widget)
        middle.addWidget(tools_widget)
        middle.addWidget(param_widget)
        middle.addWidget(view_widget)

        ################################################################################################################
        ############################### Bottom bar
        ################################################################################################################
        bottom_bar_widget = QWidget()
        bottom_bar_widget.setStyleSheet(f"background-color: {Colors.background_medium};")
        bottom_bar_widget.setFixedHeight(110)
        bottom_bar = QHBoxLayout(bottom_bar_widget)

        self.new_tool_button = PushButton("New Tool")
        bottom_bar.addWidget(self.new_tool_button)
        self.modify_tool_button = PushButton("Modify Tool")
        bottom_bar.addWidget(self.modify_tool_button)
        self.export_button = PushButton("Export to Machine")
        bottom_bar.addWidget(self.export_button)
        self.import_button = PushButton("Import from Machine")
        bottom_bar.addWidget(self.import_button)
        return_button = PushButton("Return")
        return_button.clicked.connect(lambda: switch_page(0))
        bottom_bar.addWidget(return_button)
        help_button = PushButton("Help")
        help_button.clicked.connect(lambda: switch_page(10))
        bottom_bar.addWidget(help_button)

        ################################################################################################################
        ############################### Combine into a main vertical layout
        ################################################################################################################
        main_layout = QVBoxLayout()
        main_layout.addWidget(top_bar_widget)
        main_layout.addWidget(middle_widget)
        main_layout.addWidget(bottom_bar_widget)
        self.setLayout(main_layout)

        # Connect Buttons
        self.tools_list.itemClicked.connect(lambda: self.tool_selected(self.tools_list.currentRow()))
        self.tools_list.itemDoubleClicked.connect(lambda: self.open_tool_cutter())
        self.tools_list.customContextMenuRequested.connect(self.show_context_menu)
        self.new_tool_button.clicked.connect(self.new_tool_clicked)
        self.modify_tool_button.clicked.connect(lambda: self.show_modify_menu(QCursor.pos()))
        self.export_button.clicked.connect(self.export_clicked)
        self.import_button.clicked.connect(self.import_clicked)

        # Load Page
        self.load_all()

    ################################################################################################################
    ############################### Actions
    ################################################################################################################

    HINTS = {
        "cutter": "Cutter: the cutter type of the catalog (Prepare > Cutters) clamped in this holder. Its geometry "
                  "and its cutting data in the material of a program are written with every tool change.",
        "length": Tool.hints["length"],
        **{key: Tool.hints[key] for key, _ in Cutter.ROWS}, # the geometry of the cutter, see show_parameter_hint
    }

    def load_all(self, tool = None):
        # rebuilds the list, selects tool (or the first one)
        self.tools_list.clear()
        for t in self.library.tools:
            self.tools_list.addItem(self.library.label(t))
        if tool is None and self.library.tools:
            tool = self.library.tools[0]
        self.active_tool = tool
        self.tool_view.set_tool(self.library.geometry(tool.number) if tool is not None else None)
        if tool is None:
            self.param_list.clear()
            self.param_label.setText("Tool Data")
            self.show_hint("No tools yet. Create one with \"New Tool\" and choose its cutter. The tools are stored "
                           "separately from the programs, so every program uses the same tools.")
            return
        self.tools_list.setCurrentRow(self.library.tools.index(tool))
        self.update_params_list()

    def showEvent(self, event):
        # the cutters page can have changed the catalog
        super().showEvent(event)
        self.load_all(self.active_tool if self.active_tool in self.library.tools else None)

    def tool_selected(self, row):
        # shows the tool without rebuilding the list: new items under the mouse would swallow a double-click
        if 0 <= row < len(self.library.tools):
            self.active_tool = self.library.tools[row]
            self.tool_view.set_tool(self.library.geometry(self.active_tool.number))
            self.update_params_list()

    def update_params_list(self):
        tool = self.active_tool
        self.param_list.clear()
        self.param_widgets = {} # key: input row
        self.param_label.setText(f"Tool {tool.number}")
        self.add_cutter_row(tool)
        cutter = self.library.cutter(tool.cutter)
        if cutter is not None:
            # the geometry of its cutter, changed here it changes the cutter (and so every tool with it)
            for key, label in Cutter.ROWS:
                self.add_param_row(key, label, cutter.value(key))
            self.param_widgets["corner_radius"].set_error(not cutter.corner_valid())
        self.add_param_row("length", Tool.fields["length"][1], tool.length)
        self.show_tool_summary()

    def add_param_row(self, key, label, value):
        item = QListWidgetItem(self.param_list)
        widget = ParameterItemWidget(label, value if key == "tooth_count" else float(value))
        item.setSizeHint(widget.sizeHint())  # make sure the row fits
        self.param_list.setItemWidget(item, widget)
        self.param_widgets[key] = widget
        widget.input.textChanged.connect(lambda value, k=key: self.parameter_changed(k, value))
        widget.input.focused.connect(lambda k=key: self.show_parameter_hint(k))
        widget.label.clicked.connect(lambda k=key: self.parameter_label_clicked(k))

    def add_cutter_row(self, tool):
        # a dropdown of the cutter catalog
        item = QListWidgetItem(self.param_list)
        widget = QWidget()
        widget.label = UserSmallLabel("Cutter")
        widget.input = UserComboBox()
        widget.input.setFixedHeight(20)
        if tool.cutter is None or self.library.cutter(tool.cutter) is None:
            widget.input.addItem("(choose a cutter)", None)
        for cutter in self.library.cutters:
            widget.input.addItem(cutter.label(), cutter.id)
        widget.input.setCurrentIndex(max(widget.input.findData(tool.cutter), 0))
        layout = QHBoxLayout(widget)
        layout.addWidget(widget.label)
        layout.addWidget(widget.input)
        layout.setContentsMargins(0, 0, 0, 0)
        item.setSizeHint(widget.sizeHint())
        self.param_list.setItemWidget(item, widget)
        widget.input.currentIndexChanged.connect(
            lambda index, w=widget: self.parameter_changed("cutter", w.input.itemData(index)))
        widget.input.focused.connect(lambda: self.show_parameter_hint("cutter"))
        widget.label.clicked.connect(lambda: self.parameter_label_clicked("cutter"))

    def show_value(self, key, value):
        # a value that changed with another one, without taking it as an input
        widget = self.param_widgets.get(key)
        if widget is not None:
            widget.input.blockSignals(True)
            widget.input.setText(f"{value:g}")
            widget.input.blockSignals(False)

    def parameter_label_clicked(self, key):
        # the hint without editing the value, like on the main page. An input of the list loses the focus,
        # so a click into it shows its own hint again
        focused = QApplication.focusWidget()
        if focused is not None and self.param_list.isAncestorOf(focused):
            focused.clearFocus()
        self.show_parameter_hint(key)

    def parameter_changed(self, key, value):
        tool = self.active_tool
        if key == "cutter":
            if value is None:
                return
            tool.cutter = value
            self.update_params_list() # the geometry of the new cutter
        else:
            value = evaluate(value) # also a calculation like 6/2
            if value is None:
                return # incomplete input like "" or "-" or "6/", keep the last value
            if key == "length":
                tool.length = float(value)
            else:
                cutter = self.library.cutter(tool.cutter)
                self.param_widgets[key].set_error(not cutter.set_geometry(key, value))
                self.param_widgets["corner_radius"].set_error(not cutter.corner_valid())
                if key == "diameter" and cutter.shank_diameter is None:
                    self.show_value("shank_diameter", cutter.shank()) # it follows the diameter
        self.tool_view.set_tool(self.library.geometry(tool.number))
        self.library.save()
        for row, other in enumerate(self.library.tools): # a cutter without a name is labeled by its diameter
            self.tools_list.item(row).setText(self.library.label(other))
        if self.hint_key is not None:
            self.show_parameter_hint(self.hint_key)
        else:
            self.show_tool_summary()

    def show_hint(self, text):
        self.hint_key = None
        self.hint_label.setText(text)
        self.tool_view.set_key(None)

    def show_parameter_hint(self, key):
        # the name in front of the first ":" bold, like the parameter hints of the cycles
        hint = re.sub(r"^([^:.]{1,30}):", r"**\1:**", self.HINTS[key])
        cutter = self.library.cutter(self.active_tool.cutter) if self.active_tool is not None else None
        if key in dict(Cutter.ROWS) and cutter is not None:
            users = [f"T{t.number}" for t in self.library.tools_of_cutter(cutter.id)]
            hint += (f"\nA value of the cutter **{cutter.label()}**: a change here changes the cutter, "
                     f"so every tool with it ({', '.join(users)}).")
        self.hint_label.setText(hint)
        self.hint_key = key
        self.tool_view.set_key(key) # the value orange in the drawing

    def show_tool_summary(self):
        tool = self.active_tool
        cutter = self.library.cutter(tool.cutter)
        if cutter is None:
            self.show_hint(f"Tool {tool.number} has no cutter yet, choose one. New cutters are made on the "
                           "Cutters page.")
            return
        data = self.library.data_of_cutter(cutter.id)
        if data:
            materials = "; ".join(f"{entry.material}: RPM {rpm}, feed {feed} mm/min" for entry in data
                                  for rpm, feed, _, _ in [self.library.calculated(cutter, entry)])
        else:
            materials = "no material yet, add its cutting data on the Cutters page"
        self.show_hint(f"Tool {tool.number}: **{cutter.label()}**, D{cutter.values['diameter']:g}, "
                       f"{cutter.values['tooth_count']} flutes. Double-click the tool to change the geometry or cutting data "
                       f"of its cutter, click a value or its name for an explanation.\n"
                       f"Cutting data: {materials}.")

    def new_tool_clicked(self):
        tool = self.library.add_tool()
        self.library.save()
        self.load_all(tool)

    def show_context_menu(self, pos: QPoint):
        row = self.tools_list.row(self.tools_list.itemAt(pos))
        if row < 0:
            return
        self.tool_selected(row)
        self.show_modify_menu(self.tools_list.mapToGlobal(pos))

    def show_modify_menu(self, pos):
        if self.active_tool is None:
            return
        menu = QMenu()
        action_cutter = menu.addAction("Open Cutter")
        action_cutter.setEnabled(self.library.cutter(self.active_tool.cutter) is not None)
        action_number = menu.addAction("Change Number")
        action_duplicate = menu.addAction("Duplicate")
        action_delete = menu.addAction("Delete")
        action = menu.exec(pos)
        if action == action_cutter:
            self.open_tool_cutter()
        if action == action_number:
            self.change_number()
        if action == action_duplicate:
            tool = self.library.duplicate_tool(self.active_tool)
            self.library.save()
            self.load_all(tool)
        if action == action_delete:
            self.delete_tool()

    def open_tool_cutter(self):
        # jump to the cutter of the selected tool, its geometry and cutting data are edited there
        tool = self.active_tool
        cutter = self.library.cutter(tool.cutter) if tool is not None else None
        if cutter is None:
            if tool is not None:
                self.show_hint(f"Tool {tool.number} has no cutter yet, choose one first.")
            return
        if self.open_cutter is not None:
            self.open_cutter(cutter)

    def change_number(self):
        tool = self.active_tool
        widget = ParameterItemWidget("New Tool Number", float(tool.number))
        dialog = ValueDialog([widget]) # keep a reference, the input is deleted with the dialog
        if not dialog.exec_at_cursor():
            return
        number = int(widget.input.value(tool.number))
        if number < 1 or number == tool.number:
            return
        other = self.library.get(number)
        if other is not None:
            answer = QMessageBox.question(self, "Change Number",
                                          f"Tool {number} already exists. Swap the numbers of the two tools?")
            if answer != QMessageBox.Yes:
                return
        self.library.change_number(tool, number)
        self.library.save()
        self.load_all(tool)

    def delete_tool(self):
        tool = self.active_tool
        answer = QMessageBox.question(self, "Delete Tool", f"Delete {self.library.label(tool)}?")
        if answer != QMessageBox.Yes:
            return
        self.library.delete_tool(tool)
        self.library.save()
        self.load_all()

    def choose_material(self, title, text, editable):
        # a material of the database, with editable also a new name. None if cancelled
        names = [material.name for material in self.library.materials]
        if not names and not editable:
            QMessageBox.information(self, title, "There are no materials yet, create one on the Materials page.")
            return None
        name, ok = QInputDialog.getItem(self, title, text, names, 0, editable)
        name = " ".join(name.split())
        return name if ok and name else None

    def export_clicked(self):
        if not self.library.tools:
            QMessageBox.information(self, "Export to Machine", "There are no tools to export.")
            return
        material = self.choose_material("Export to Machine", "Cutting data of which material?", False)
        if material is None:
            return
        gcodes_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../Gcodes"))
        file_name, _ = QFileDialog.getSaveFileName(
            self,
            "Export Tools as G-Code",
            os.path.join(gcodes_dir, "tools.gcode"),
            "G-Code Files (*.gcode);;All Files (*)"
        )
        if not file_name:
            return # dialog cancelled
        skipped = self.library.export_gcode(file_name, material)
        text = (f"Exported {len(self.library.tools) - len(skipped)} tools in {material} to "
                f"{os.path.basename(file_name)}. Upload it to the machine and run it like a program, it stores the "
                "tools in the tool table. M6 T<n> selects one. Programs bring their tool data themselves, this is "
                "for using the tools by hand.")
        if skipped:
            text += ("\n**Not exported** (no cutter or no cutting data in " + material + "): "
                     + ", ".join(f"T{tool.number}" for tool in skipped))
        self.show_hint(text)

    def import_clicked(self):
        file_name, _ = QFileDialog.getOpenFileName(
            self,
            "Import Tools (variables.cfg of the machine or a tools .gcode)",
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..")),
            "Tool Files (*.cfg *.gcode);;All Files (*)"
        )
        if not file_name:
            return # dialog cancelled
        try:
            tools = ToolLibrary.read_tools_file(file_name)
        except Exception as e:
            QMessageBox.critical(self, "Import Tools", f"Failed to read the tools:\n{e}")
            return
        material = self.choose_material("Import Tools", "The cutting data of the machine are for which material?\n"
                                        "(type a name for a new one)", True)
        if material is None:
            return
        numbers = ", ".join(f"T{tool.number}" for tool in tools)
        replaced = [tool for tool in tools if self.library.get(tool.number) is not None]
        text = (f"Import {len(tools)} tools ({numbers})? Each one gets a cutter of the catalog with the same "
                f"geometry (a new one if there is none) and its cutting data for {material}.")
        if replaced:
            text += ("\n\nThese tools already exist and get the cutter and length from the file (their names are "
                     "kept): " + ", ".join(f"T{tool.number}" for tool in replaced))
        text += "\nAll other tools of the CAM stay unchanged."
        if QMessageBox.question(self, "Import Tools", text) != QMessageBox.Yes:
            return
        for tool in tools:
            self.library.import_tool(tool, material)
        self.library.save()
        self.load_all(self.library.get(tools[0].number))
        self.show_hint(f"Imported {len(tools)} tools from {os.path.basename(file_name)} with cutting data for "
                       f"{material}.")
