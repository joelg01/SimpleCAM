import copy
import json
from collections import namedtuple

# the cycles of a program after a change and their program file data to compare
State = namedtuple("State", ["signature", "cycles"])


class History:
    """
    Undo and redo of a program: a copy of its cycles after every change. The main page commits after each action,
    a commit without a change is ignored, so it doesn't need to know which actions change the program.
    Typing in one parameter is one step: commits with the same merge key replace the last state.
    It also knows whether the program differs from the saved file.
    """
    LIMIT = 200 # steps kept

    def __init__(self):
        self.reset()

    def reset(self):
        # a new or loaded program: the next commit is the saved state
        self.states = []
        self.position = -1
        self.merge_key = None
        self.saved_signature = None

    @staticmethod
    def signature(cycles):
        # per cycle what the program file holds of it: every parameter, the pattern it is in (its level), custom G-code
        # and whether it is turned off
        return [json.dumps([cycle.level, cycle.history_data()], sort_keys=True) for cycle in cycles]

    def commit(self, cycles, merge_key = None):
        signature = self.signature(cycles)
        if not self.states:
            self.states = [State(signature, copy.deepcopy(cycles))]
            self.position = 0
            self.saved_signature = signature
            return
        if signature == self.states[self.position].signature:
            if merge_key is None:
                self.merge_key = None # e.g. another cycle selected: the next typing is a new step
            return
        state = State(signature, copy.deepcopy(cycles))
        del self.states[self.position + 1:] # a change after an undo drops the redo steps
        if merge_key is not None and merge_key == self.merge_key and self.position > 0:
            self.states[self.position] = state
        else:
            self.states.append(state)
            if len(self.states) > self.LIMIT:
                self.states.pop(0)
            self.position = len(self.states) - 1
        self.merge_key = merge_key

    def can_undo(self):
        return self.position > 0

    def can_redo(self):
        return self.position < len(self.states) - 1

    def undo(self):
        # (cycles, index of the cycle to select) of the state before the last change, None if there is none
        return self.step(-1) if self.can_undo() else None

    def redo(self):
        return self.step(1) if self.can_redo() else None

    def step(self, direction):
        old = self.states[self.position].signature
        self.position += direction
        self.merge_key = None
        state = self.states[self.position]
        return copy.deepcopy(state.cycles), self.changed_index(old, state.signature)

    @staticmethod
    def changed_index(old, new):
        # the first cycle that differs, so the selection shows what the step changed (e.g. a restored cycle). The stock
        # only when nothing else changed, it follows the other cycles while its size comes from them
        changed = [i for i in range(max(len(old), len(new))) if i >= len(old) or i >= len(new) or old[i] != new[i]]
        changed = [i for i in changed if i > 0] or changed or [0]
        return min(changed[0], len(new) - 1)

    def mark_saved(self, cycles):
        self.saved_signature = self.signature(cycles)

    def modified(self, cycles):
        return self.saved_signature is not None and self.signature(cycles) != self.saved_signature
