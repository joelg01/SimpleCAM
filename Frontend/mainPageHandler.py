import copy

from PySide6.QtWidgets import QMessageBox

from Backend.cycle import Cycle
import Backend.Cycles # registers all cycle classes
from Backend.program import Program
from Backend.stock import Stock
from Frontend.CustomElements.userWidgets import ParameterItemWidget, ParameterCheckboxWidget
from Frontend.CustomElements.valueDialog import ValueDialog


class MainPageHandler:
    def __init__(self):
        super().__init__()
        self.active_program = Program()
        self.active_cycle = Cycle()
        self.active_cycle_index = -1

    def add_cycle(self, cycle_class):
        index = min(self.active_cycle_index + 1, len(self.active_program.program_array))
        self.active_program.program_array.insert(self.active_cycle_index + 1, cycle_class())
        self.set_active_cycle(index)

    def get_active_program(self):
        return self.active_program

    def set_active_cycle (self, index):
        self.active_cycle = self.active_program.program_array[index]
        self.active_cycle_index = index

    def update_active_cycle_index(self):
        self.active_cycle_index = self.active_program.program_array.index(self.active_cycle)

    def update_parameter(self, key, value):
        self.active_cycle.update_parameter(key, value)

    def move_cycle_up(self, index):
        if index > 0:
            cycle = self.active_program.program_array.pop(index)
            self.active_program.program_array.insert(index - 1, cycle)
        return

    def move_cycle_down(self, index):
        cycle_array = self.active_program.program_array
        if index < len(cycle_array):
            cycle = cycle_array.pop(index)
            cycle_array.insert(index + 1, cycle)

    def move_cycle(self, index, target):
        # target: insert position counted before the cycle is removed, returns the new index of the cycle
        cycle_array = self.active_program.program_array
        if target > index:
            target -= 1
        cycle_array.insert(target, cycle_array.pop(index))
        return target

    def duplicate_cycle(self, index):
        self.active_program.program_array.insert(index + 1, copy.deepcopy(self.active_program.program_array[index]))

    def delete_cycle(self, index):
        self.active_program.program_array.pop(index)

    def show_shift_menu(self):
        widget_x = ParameterItemWidget("Shift in X", 0)
        widget_y = ParameterItemWidget("Shift in Y", 0)
        widget_z = ParameterItemWidget("Shift in Z", 0)
        dialog = ValueDialog([widget_x, widget_y, widget_z]) # keep a reference, the inputs are deleted with the dialog
        if dialog.exec_at_cursor():
            return [widget_x.input.value(), widget_y.input.value(), widget_z.input.value()]
        return [0, 0, 0]

    def shift_cycle(self, index, val):
        cycle = self.active_program.program_array[index]
        cycle.shift(val[0], val[1], val[2])

    def shift_all_cycles(self, val):
        for cycle in self.active_program.program_array:
            cycle.shift(val[0], val[1], val[2])

    def show_rotate_menu(self):
        widget_aa = ParameterItemWidget("Rotation Angle", 0)
        widget_origin = ParameterCheckboxWidget("Rotate around Start")
        dialog = ValueDialog([widget_aa, widget_origin]) # keep a reference, the inputs are deleted with the dialog
        if dialog.exec_at_cursor():
            return [widget_aa.input.value(), widget_origin.input.isChecked()]
        return [0, False]

    def rotate_cycle(self, index, val):
        cycle = self.active_program.program_array[index]
        cycle.rotate(val[0], val[1])

    def rotate_all_cycles(self, val):
        for cycle in self.active_program.program_array:
            cycle.rotate(val[0], val[1])


    def show_stock_menu(self, library):
        # lets the user set the raw material of the program, True if it changed
        program = self.active_program
        stock = program.stock_block(program.cuts(library)) or Stock()
        widget_auto = ParameterCheckboxWidget("Size from Cycles")
        widget_auto.input.setChecked(program.stock is None)
        rows = {name: ParameterItemWidget(label, round(float(getattr(stock, name)), 3)) for name, _, label in Stock.fields}
        for row in rows.values():
            row.input.textEdited.connect(lambda: widget_auto.input.setChecked(False)) # typing a size means a set size
        dialog = ValueDialog([*rows.values(), widget_auto]) # keep a reference, the inputs are deleted with the dialog
        if not dialog.exec_at_cursor():
            return False
        if widget_auto.input.isChecked():
            program.stock = None
            return True
        new_stock = Stock(**{name: row.input.value() for name, row in rows.items()})
        if not new_stock.valid():
            QMessageBox.information(None, "Stock", "The sizes must be larger than 0 and Z Top above Z Bottom.")
            return False
        program.stock = new_stock
        return True

    def load_program(self, file_name):
        try:
            self.active_program = Program(file_name)
            self.active_cycle_index = len(self.active_program.program_array) - 1
        except Exception as e:
                QMessageBox.critical(None, "Error", f"Failed to open file:\n{e}")
