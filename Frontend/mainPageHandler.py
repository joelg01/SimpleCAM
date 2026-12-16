import copy

from PySide6.QtWidgets import QMessageBox

from Backend.cycle import Cycle
from Backend.history import History
import Backend.Cycles # registers all cycle classes
from Backend.Cycles.cycleRotateAxes import CycleRotateAxes
from Backend.program import Program
from Frontend.CustomElements.userWidgets import ParameterItemWidget, ParameterCheckboxWidget
from Frontend.CustomElements.valueDialog import ValueDialog
from Backend.i18n import tr


class MainPageHandler:
    def __init__(self):
        super().__init__()
        self.active_program = Program()
        self.machine_model = None # the MachineModel the part is placed on, None without
        self.active_cycle = Cycle()
        self.active_cycle_index = -1
        self.history = History() # undo, redo and unsaved changes of active_program
        self.show_all_cycles = False # the views show all cycles, else those up to the selected one
        # rows selected in the cycle list, with active_cycle_index (the one whose parameters are shown)
        self.selected_indices = set()

    def last_shown_index(self):
        # the last cycle the views show
        if self.show_all_cycles:
            return len(self.active_program.program_array) - 1
        return min(max([self.active_cycle_index, *self.selected_indices]), len(self.active_program.program_array) - 1)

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

    def move_cycles_by(self, rows, step):
        # the cycles of the sorted rows one row up (step -1) or down (1), False if the first or last one is at the end
        cycle_array = self.active_program.program_array
        if not rows or rows[0] + step < 1 or rows[-1] + step >= len(cycle_array): # nothing goes above the stock
            return False
        for row in (rows if step < 0 else reversed(rows)):
            cycle_array.insert(row + step, cycle_array.pop(row))
        return True

    def move_cycles(self, rows, target):
        # the cycles of the sorted rows together to target, an insert position counted before they are removed
        cycle_array = self.active_program.program_array
        target = max(target, 1) # below the stock
        moved = [cycle_array[row] for row in rows]
        target -= sum(1 for row in rows if row < target)
        for row in reversed(rows):
            cycle_array.pop(row)
        cycle_array[target:target] = moved

    def insert_cycles(self, cycles):
        # pasted cycles below the selected one (below the stock if it is selected), returns the index of the last one
        index = max(self.active_cycle_index, 0) + 1
        self.active_program.program_array[index:index] = cycles
        return index + len(cycles) - 1

    def duplicate_cycles(self, rows):
        # copies of the cycles of the sorted rows, together below the last one, returns the copies
        cycle_array = self.active_program.program_array
        copies = [copy.deepcopy(cycle_array[row]) for row in rows]
        cycle_array[rows[-1] + 1:rows[-1] + 1] = copies
        return copies

    def delete_cycles(self, rows):
        for row in sorted(rows, reverse=True):
            self.active_program.program_array.pop(row)

    def show_shift_menu(self):
        widget_x = ParameterItemWidget(tr("Shift in X"), 0)
        widget_y = ParameterItemWidget(tr("Shift in Y"), 0)
        widget_z = ParameterItemWidget(tr("Shift in Z"), 0)
        dialog = ValueDialog([widget_x, widget_y, widget_z]) # keep a reference, the inputs are deleted with the dialog
        if dialog.exec_at_cursor():
            return [widget_x.input.value(), widget_y.input.value(), widget_z.input.value()]
        return [0, 0, 0]

    def shift_all_cycles(self, val):
        # cycles on a turned part are measured from the rotation point, they follow when it shifts
        program = self.active_program
        for cycle, frame in zip(program.program_array, program.frames()):
            if isinstance(cycle, CycleRotateAxes) or not frame.turned():
                cycle.shift(val[0], val[1], val[2])

    def show_rotate_menu(self):
        widget_aa = ParameterItemWidget(tr("Rotation Angle"), 0)
        widget_origin = ParameterCheckboxWidget(tr("Rotate around Start"))
        dialog = ValueDialog([widget_aa, widget_origin]) # keep a reference, the inputs are deleted with the dialog
        if dialog.exec_at_cursor():
            return [widget_aa.input.value(), widget_origin.input.isChecked()]
        return [0, False]

    def rotate_all_cycles(self, val):
        for cycle in self.active_program.program_array:
            cycle.rotate(val[0], val[1])


    def load_program(self, file_name):
        # True if the program was loaded
        try:
            self.active_program = Program(file_name)
            self.active_cycle_index = len(self.active_program.program_array) - 1
            self.history.reset()
            return True
        except Exception as e:
            QMessageBox.critical(None, tr("Error"), tr("Failed to open file:\n{error}").format(error=e))
            return False

    def new_program(self, file_name):
        self.active_program = Program(file_name, load=False)
        self.history.reset()

    def record_change(self, merge_key = None):
        # after every action: a new undo step if the program changed
        self.history.commit(self.active_program.program_array, merge_key)

    def undo(self):
        return self.restore(self.history.undo())

    def redo(self):
        return self.restore(self.history.redo())

    def restore(self, state):
        # the cycles of an undo or redo step, returns the index of the cycle to select (None if there was no step)
        if state is None:
            return None
        cycles, index = state
        self.active_program.program_array = cycles
        return index

    def modified(self):
        return self.history.modified(self.active_program.program_array)

    def mark_saved(self):
        self.history.mark_saved(self.active_program.program_array)
