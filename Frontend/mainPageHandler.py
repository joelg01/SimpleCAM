import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox

from Backend.cycle import Cycle
from Backend.contours import DRILL, FACE, LEFT, POCKET, RIGHT, UNDERCUT, ContourSelection, drill_cycles
from Backend.Cycles.cycleResetRotation import CycleResetRotation
from Backend.Cycles.cycleStock import DATUMS, CycleStock
from Backend.sideSelection import SideSelection, find_rotation, rotate_cycle, turned_to
from Backend.history import History
import Backend.Cycles # registers all cycle classes
from Backend.Cycles.cycleRotateAxes import CycleRotateAxes
from Backend.profilePath import PathError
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
        self.contours = None # the ContourSelection of the drawing it was made for, see contour_selection()

        # rows of the drawings while the path of the selected cycle is taken from one of them, else None
        self.pick_rows = None
        self.single_lines = False # a click chooses one line of a drawing instead of its contour, see chooses_line

    def operation(self):
        # the rows of the operation of the selected cycle (Program.operation), the views show only these
        return self.active_program.operation(self.active_cycle_index)

    def drawings_in_plane(self):
        # rows of the drawings in the same rotary position as the selected cycle, so that it can take their contours
        program = self.active_program
        frames = program.frames()
        view = frames[self.active_cycle_index]
        rows = [(row, program.program_array[row]) for row in self.operation()]
        return [row for row, cycle in rows if cycle.reference and cycle.enabled and cycle.drawing is not None
                and cycle.value("SCALE") > 0 and not frames[row].seen_from(view).turned()]

    def contour_selection(self):
        # the contours chosen in the selected drawing, none after another one was selected
        if (self.contours is None or not self.contours.fits(self.active_cycle)
                or isinstance(self.contours, SideSelection) and self.contours.context != self.side_context()):
            self.contours = ContourSelection(self.active_cycle)
        return self.contours

    def side_context(self):
        # what the contours of a side depend on: the place of the part and the rotary positions of the program
        cycle = self.active_cycle
        return (cycle.drawing.part.key, {key: value[1] for key, value in cycle.params.items()},
                [(frame.a, frame.b, frame.c, *frame.point) for frame in self.active_program.frames()])

    def rotary_axes(self):
        # the rotary axes of the machine model, all of them without one
        model = self.machine_model
        return model.used_axes() if model is not None and model.parts else "ABC"

    def can_tilt(self):
        # whether the machine can turn any side of a part to the tool, C alone can't
        return any(axis in self.rotary_axes() for axis in "AB")

    def side(self, normal):
        """
        A SideSelection without elements, for the side of the selected import with this direction out of the part (part
        coordinates). Raises PathError if the axes of the machine model can't turn it to the tool.
        """
        program, row = self.active_program, self.active_cycle_index
        if self.active_cycle.level > 0:
            raise PathError(tr("The rotary axes can't be turned in a pattern, move this cycle out of it."))
        model = self.machine_model
        limits, increments = (model.limits, model.increments) if model is not None and model.parts else (None, None)
        angles = turned_to(normal, self.rotary_axes(), limits, increments)
        frames = program.frames()
        index = find_rotation(program, frames, row, angles)
        side = SideSelection(self.active_cycle, frames[row], angles,
                             None if index is None else program.program_array[index], None if index is None else frames[index])
        side.context = self.side_context()
        return side

    def add_from_side(self, kind, library):
        # like add_from_contours for contours on a side: below the Rotate Axes to that side, or with a new one and
        # the turn back after them
        program, side = self.active_program, self.contours
        cycles, frames = program.program_array, program.frames()
        around = [[], []] # new cycles before and after them
        if side.rotation is not None:
            end = self.section_end(next(i for i, cycle in enumerate(cycles) if cycle is side.rotation))
        else:
            end = self.active_cycle_index + 1
            while end < len(cycles) and not cycles[end].reference and not cycles[end].starts_operation:
                end += 1
            around[0] = [side.rotate_cycle()]
            if cycles[end - 1].enabled and isinstance(cycles[end - 1], CycleResetRotation):
                end -= 1 # before the turn back of the sides made before
            elif end < self.operation().stop:
                around[1] = [rotate_cycle(frames[end - 1])]
            else:
                around[1] = [CycleResetRotation()] # the next start of the operation needs the axes at 0
        radius = program.tool_radius(end - 1, library)
        stock = program.stock_at(self.active_cycle_index).stock()
        block, stock_top = side.stock(stock if stock is not None and stock.valid() else None)
        top, lost, chosen = side.cycle.value("Z"), 0, []
        if kind == FACE:
            made = side.face_cycles(radius, block, stock_top)
        elif kind == UNDERCUT:
            made = side.undercut_cycles(self.section_tool(end, library))
        else:
            if kind == POCKET:
                chosen, lost = side.pockets()
            else:
                chosen = [(contour, ()) for contour in side.contours() if contour.possible(kind)]
            above = 0.0 if stock_top is None else max(stock_top - top, 0.0)
            if kind == DRILL:
                made = drill_cycles([contour for contour, _ in chosen], top, radius, above)
            else:
                made = [contour.cycle(kind, top, radius, islands, above, self.solid_for(kind, side.cycle))
                        for contour, islands in chosen]
        if made:
            self.insert_made(around[0] + made + around[1], self.active_cycle, end)
        return made, lost, kind == POCKET and any(contour.open_side for contour, _ in chosen)

    def section_end(self, row):
        # the row below the cycles that follow a drawing in the same rotary position, up to the next drawing: there the
        # cycles made from it use the last tool
        program = self.active_program
        cycles, frames = program.program_array, program.frames()
        end = program.block_end(row)
        while (end < len(cycles) and cycles[end].level == cycles[row].level and not cycles[end].reference
               and not cycles[end].starts_operation and frames[end] is frames[row]):
            end = program.block_end(end)
        return end

    def add_from_contours(self, kind, library):
        # makes a cycle of each chosen contour that can become this kind (one for all holes of a depth). Returns them, for pockets the number of lines in
        # them that aren't islands because they are open, and whether one has a side without a wall (STEP part)
        if isinstance(self.contour_selection(), SideSelection):
            return self.add_from_side(kind, library)
        program = self.active_program
        drawing = self.active_cycle
        end = self.section_end(self.active_cycle_index)
        radius = program.tool_radius(end - 1, library)
        if kind == FACE:
            # raises PathError. The stock only counts where the program lies along it
            turned = program.frames()[self.active_cycle_index].turned()
            stock = None if turned else program.stock_at(self.active_cycle_index).stock()
            cycles = self.contour_selection().face_cycles(radius, stock if stock is not None and stock.valid() else None)
            self.insert_made(cycles, drawing, end)
            return cycles, 0, False
        if kind == UNDERCUT:
            cycles = self.contour_selection().undercut_cycles(self.section_tool(end, library))
            self.insert_made(cycles, drawing, end)
            return cycles, 0, False
        if kind == POCKET:
            chosen, lost = self.contour_selection().pockets()
        else:
            chosen, lost = [(contour, ()) for contour in self.contour_selection().contours() if contour.possible(kind)], 0
        if kind == DRILL:
            cycles = drill_cycles([contour for contour, _ in chosen], drawing.value("Z"), radius)
        else:
            cycles = [contour.cycle(kind, drawing.value("Z"), radius, islands, solid=self.solid_for(kind, drawing))
                      for contour, islands in chosen]
        self.insert_made(cycles, drawing, end)
        return cycles, lost, kind == POCKET and any(contour.open_side for contour, _ in chosen)

    @staticmethod
    def solid_for(kind, drawing):
        # the triangles of an imported part that an open profile is fitted to, else None
        solid = drawing.solid() if kind in (LEFT, RIGHT) else None
        return None if solid is None else solid[0]

    def chooses_line(self, event):
        # whether a click in a view takes only one line instead of its contour: with Shift, or Single Lines above the views.
        # While a path is taken from a drawing only with Ctrl + Shift
        shift = bool(event.modifiers() & Qt.ShiftModifier)
        if self.pick_rows is not None:
            return shift and bool(event.modifiers() & Qt.ControlModifier)
        return shift or self.single_lines

    def section_tool(self, end, library):
        # the Tool a cycle inserted at end uses, with default cutting data if it has none for the material, or None
        program = self.active_program
        number = program.active_tool(end - 1)
        return program.library_tool(end - 1, library) or (library.geometry(number) if number is not None else None)

    def insert_made(self, cycles, drawing, end):
        self.change_level(cycles, drawing.level)
        self.active_program.program_array[end:end] = cycles
        self.active_program.fix_structure()

    def shown_rows(self):
        # the selected cycles as the views highlight them, a pattern with the cycles in it
        operation = self.operation()
        return set(self.active_program.block_rows(
            row for row in self.selected_indices | {self.active_cycle_index} if row in operation))

    def last_shown_index(self):
        # the last cycle the views show
        if self.show_all_cycles:
            return self.operation().stop - 1
        return max(self.shown_rows(), default=-1)

    def outside_patterns(self, row):
        # the first insert position from row on that isn't in a pattern, where a stock can be
        cycles = self.active_program.program_array
        while row < len(cycles) and cycles[row].level > 0:
            row += 1
        return row

    def new_stock(self):
        # the stock of a further operation, of the same material. If this one uses a saved zero, with the next unused one
        stock = CycleStock()
        if self.active_program.stock_at(self.active_cycle_index).saved_datum() is not None:
            used = {cycle.saved_datum() for cycle in self.active_program.program_array if cycle.starts_operation}
            stock.update_parameter("WORK_ZERO", str(next(n for n in range(1, DATUMS + 1) if n not in used or n == DATUMS)))
        stock.update_parameter("MATERIAL", self.active_program.material(self.active_cycle_index))
        return stock

    def insert_position(self, cycles):
        # (index, level) of new cycles: below the selected one and in the same pattern, below a selected pattern with
        # everything in it, into an empty one. With a stock among them below the pattern
        program = self.active_program
        row = min(max(self.active_cycle_index, 0), len(program.program_array) - 1)
        if any(cycle.starts_operation for cycle in cycles):
            return self.outside_patterns(row + 1), 0
        cycle, end = program.program_array[row], program.block_end(row)
        return end, cycle.level + (cycle.pattern and end == row + 1)

    def add_cycle(self, create_cycle):
        # create_cycle gives a new cycle, or a list: a pattern and the cycle in it. The first one gets selected
        cycles = create_cycle()
        cycles = cycles if isinstance(cycles, list) else [cycles]
        self.set_active_cycle(self.insert_cycles(cycles) - len(cycles) + 1)

    def get_active_program(self):
        return self.active_program

    def set_active_cycle (self, index):
        self.active_cycle = self.active_program.program_array[index]
        self.active_cycle_index = index

    def update_parameter(self, key, value):
        self.active_cycle.update_parameter(key, value)

    def move_cycles_by(self, rows, step):
        # the cycles of the rows (a pattern with those in it) up (step -1) or down (1) past the next one. The first or
        # last one of a pattern leaves it. False if one of them is already at the end of the program
        program = self.active_program
        cycle_array = program.program_array
        heads = program.heads(rows)
        if not heads:
            return False
        if step < 0 and heads[0] <= 1: # nothing goes above the stock
            return False
        if step > 0 and program.block_end(heads[-1]) == len(cycle_array) and cycle_array[heads[-1]].level == 0:
            return False
        chosen = [cycle_array[row] for row in heads]
        for cycle in (chosen if step < 0 else reversed(chosen)):
            row = cycle_array.index(cycle)
            end = program.block_end(row)
            block = cycle_array[row:end]
            if step < 0:
                target = row - 1
                while cycle_array[target].level > cycle.level:
                    target -= 1 # to the start of the pattern above
                leaves = cycle_array[target].level < cycle.level # that is the pattern it is in
            else:
                leaves = end == len(cycle_array) or cycle_array[end].level < cycle.level
                target = row if leaves else program.block_end(end) - len(block)
            del cycle_array[row:end]
            cycle_array[target:target] = block
            if leaves:
                self.change_level(block, -1)
        program.fix_structure()
        return True

    @staticmethod
    def change_level(block, change):
        for cycle in block:
            cycle.level += change

    def move_cycles(self, rows, target, level):
        # the cycles of the rows together to target, an insert position counted before they are removed. level: how many
        # patterns they should be in, as far as the place allows it. False if they would land in themselves
        program = self.active_program
        cycle_array = program.program_array
        target = max(target, 1) # below the stock
        heads = program.heads(rows)
        if any(cycle_array[head].starts_operation for head in heads):
            target, level = self.outside_patterns(target), 0
        if not heads or any(head < target < program.block_end(head) for head in heads):
            return False
        moved = []
        for head in heads:
            block = cycle_array[head:program.block_end(head)]
            moved.append((block, block[0].level))
        rows = program.block_rows(rows)
        target -= sum(1 for row in rows if row < target)
        for row in reversed(rows):
            cycle_array.pop(row)
        above = cycle_array[target - 1]
        lowest = cycle_array[target].level if target < len(cycle_array) else 0
        level = max(min(level, above.level + above.pattern), lowest)
        for block, old in moved:
            self.change_level(block, level - old)
        cycle_array[target:target] = [cycle for block, _ in moved for cycle in block]
        program.fix_structure()
        return True

    def move_into_pattern(self, rows):
        # the cycles into the pattern right above them, at its end. False if there is none
        program = self.active_program
        cycle_array = program.program_array
        changed = False
        for head in program.heads(rows):
            level = cycle_array[head].level
            if cycle_array[head].starts_operation:
                continue
            above = head - 1
            while above > 0 and cycle_array[above].level > level:
                above -= 1
            if above > 0 and cycle_array[above].level == level and cycle_array[above].pattern:
                self.change_level(cycle_array[head:program.block_end(head)], 1)
                changed = True
        program.fix_structure()
        return changed

    def move_out_of_pattern(self, rows):
        # the cycles out of the innermost pattern they are in, below it. False if none is in one
        program = self.active_program
        cycle_array = program.program_array
        chosen = [cycle_array[head] for head in program.heads(rows) if cycle_array[head].level > 0]
        for cycle in reversed(chosen): # so that they keep their order
            row = cycle_array.index(cycle)
            block = cycle_array[row:program.block_end(row)]
            end = program.block_end(cycle_array.index(program.parents(row)[0])) - len(block)
            del cycle_array[row:row + len(block)]
            cycle_array[end:end] = block
            self.change_level(block, -1)
        program.fix_structure()
        return bool(chosen)

    def can_repeat(self, rows):
        # a new pattern can hold cycles that follow each other in the same pattern (or in none), so none changes its
        # place, e.g. past a tool change
        program = self.active_program
        heads = program.heads(rows)
        return bool(heads) and not any(program.program_array[head].starts_operation for head in heads) and all(
            program.block_end(a) == b and program.program_array[a].level == program.program_array[b].level
            for a, b in zip(heads, heads[1:]))

    def repeat_cycles(self, rows, pattern_class):
        # puts the cycles into a new pattern in their place, returns it
        program = self.active_program
        first = program.heads(rows)[0]
        pattern = pattern_class()
        pattern.level = program.program_array[first].level
        self.change_level([program.program_array[row] for row in program.block_rows(rows)], 1)
        program.program_array.insert(first, pattern)
        program.fix_structure()
        return pattern

    def insert_cycles(self, cycles):
        # new or pasted cycles below the selected one (below the stock if it is selected), returns the index of the
        # last one
        index, level = self.insert_position(cycles)
        self.change_level(cycles, level)
        self.active_program.program_array[index:index] = cycles
        self.active_program.fix_structure()
        return index + len(cycles) - 1

    def duplicate_cycles(self, rows):
        # copies of the cycles, a pattern with those in it, together below the last one, returns the copies
        program = self.active_program
        last = program.heads(rows)[-1]
        copies = program.extract(rows)
        end, level = program.block_end(last), program.program_array[last].level
        if any(cycle.starts_operation for cycle in copies):
            end, level = self.outside_patterns(end), 0
        self.change_level(copies, level)
        program.program_array[end:end] = copies
        return copies

    def delete_cycles(self, rows):
        # a pattern with the cycles in it
        for row in reversed(self.active_program.block_rows(rows)):
            self.active_program.program_array.pop(row)

    def movable(self, head):
        # a pattern moves the cycles in it with it
        program = self.active_program
        return any(cycle.movable() for cycle in program.program_array[head:program.block_end(head)])

    def rotatable(self, head):
        program = self.active_program
        return self.movable(head) and all(cycle.rotatable() for cycle in program.program_array[head:program.block_end(head)])

    def shift_cycles(self, rows, shift):
        program = self.active_program
        frames = program.frames()
        for row in program.block_rows(rows):
            if program.program_array[row].turns and frames[row].turned():
                continue # the cycles in it move on the turned part, the line they turn around stays
            program.program_array[row].shift(*shift)

    def rotate_cycles(self, rows, angle, around_start):
        # around the zero, or each one around its own start, a pattern as a whole around its reference point
        program = self.active_program
        for head in program.heads(rows):
            if self.rotatable(head):
                block = program.program_array[head:program.block_end(head)]
                center = block[0].rotation_center() if around_start else np.zeros(2)
                for cycle in block:
                    cycle.rotate(angle, center)

    def show_shift_menu(self):
        widget_x = ParameterItemWidget(tr("Shift in X"), 0)
        widget_y = ParameterItemWidget(tr("Shift in Y"), 0)
        widget_z = ParameterItemWidget(tr("Shift in Z"), 0)
        dialog = ValueDialog([widget_x, widget_y, widget_z]) # keep a reference, the inputs are deleted with the dialog
        if dialog.exec_at_cursor():
            return [widget_x.input.value(), widget_y.input.value(), widget_z.input.value()]
        return [0, 0, 0]

    def shift_all_cycles(self, val):
        # those of the selected operation, each has its own zero. Cycles on a turned part are measured from the rotation
        # point, they follow when it shifts
        program = self.active_program
        frames = program.frames()
        for cycle, frame in ((program.program_array[row], frames[row]) for row in self.operation()):
            if isinstance(cycle, CycleRotateAxes) or cycle.turns or not frame.turned():
                cycle.shift(val[0], val[1], val[2])

    def show_rotate_menu(self):
        widget_aa = ParameterItemWidget(tr("Rotation Angle"), 0)
        widget_origin = ParameterCheckboxWidget(tr("Rotate around Start"))
        dialog = ValueDialog([widget_aa, widget_origin]) # keep a reference, the inputs are deleted with the dialog
        if dialog.exec_at_cursor():
            return [widget_aa.input.value(), widget_origin.input.isChecked()]
        return [0, False]

    def rotate_all_cycles(self, val):
        self.rotate_cycles(self.operation(), *val)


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
