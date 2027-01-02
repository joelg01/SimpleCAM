import copy
import json
import sys
import threading
import traceback

from PySide6.QtCore import QObject, QTimer, Signal

from Backend import partCheck
from Backend.history import History
from Backend.simulation import Timeline

DELAY = 300 # ms after the last change


class CycleTimes(QObject):
    """
    Calculates the run time of every cycle (Cycle.run_time) after a change of the program, the same times the simulation
    shows, and whether its moves go into an imported part (Cycle.part_warning). In a thread with a copy of the program, because the moves of a large one take seconds. Until the new times are
    there the cycles keep their old ones
    """
    changed = Signal() # the cycles have new times
    calculated = Signal(object) # from the thread: the time per row, None if it failed
    warningsChanged = Signal() # other cycles than before mill into an imported part
    checked = Signal(object) # from the thread after calculated: {row: warning}

    def __init__(self, library):
        super().__init__()
        self.library = library
        self.program = None
        self.cycles = [] # those the last times are for, with what their moves depend on
        self.key = None
        self.running = False
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(DELAY)
        self.timer.timeout.connect(self.start)
        self.calculated.connect(self.set_times)
        self.checked.connect(self.set_warnings)

    def update(self, program):
        # after every action, start() finds out whether anything changed
        self.program = program
        self.timer.start()

    def library_key(self):
        # the tools, their cutting data and the limits of the machine
        library = self.library
        entries = [entry.to_dict() for entry in library.cutters + library.cutting_data + library.tools]
        return json.dumps(entries, sort_keys=True) + repr(sorted(vars(library.limits()).items()))

    def start(self):
        if self.running:
            return # set_warnings starts it again
        cycles = self.program.program_array
        key = History.signature(cycles), self.library_key()
        if key == self.key and len(cycles) == len(self.cycles) and all(a is b for a, b in zip(cycles, self.cycles)):
            return # e.g. only another cycle selected
        self.key, self.cycles = key, list(cycles)
        program = copy.copy(self.program)
        program.program_array = copy.deepcopy(cycles)
        self.running = True
        threading.Thread(target=self.calculate, args=(program,), daemon=True).start()

    def calculate(self, program):
        # in the thread
        timelines, warnings = [], {}
        try:
            times = [None] * len(program.program_array)
            for operation in program.operations():
                timelines.append(Timeline(program, self.library, operation.start))
                for run in timelines[-1].runs: # a rotary pattern runs a cycle several times
                    times[run.row] = (times[run.row] or 0.0) + run.end - run.start
        except Exception: # the list then shows no times, the errors of the cycles are shown elsewhere
            traceback.print_exc(file=sys.stderr)
            times = None
        try:
            self.calculated.emit(times) # the check can take longer, the first one reads the part
            try:
                for timeline in timelines:
                    warnings.update(partCheck.warnings(program, timeline))
            except Exception:
                traceback.print_exc(file=sys.stderr)
            self.checked.emit(warnings)
        except RuntimeError:
            pass # the app was closed

    def set_times(self, times):
        for row, cycle in enumerate(self.cycles):
            cycle.run_time = None if times is None else times[row]
        self.changed.emit()

    def set_warnings(self, warnings):
        self.running = False
        texts = [warnings.get(row, "") for row in range(len(self.cycles))]
        if texts != [cycle.part_warning for cycle in self.cycles]:
            for cycle, text in zip(self.cycles, texts):
                cycle.part_warning = text
            self.warningsChanged.emit()
        self.timer.start() # for a change in the meantime
