"""
The order in which one job runs several operations of a program (Program.operations, each part clamped at its own saved
zero) with as few tool changes as possible. The cycles of an operation always keep their order.
"""
import heapq
from collections import namedtuple

from Backend.Cycles.cycleCustomGcode import CycleCustomGcode
from Backend.Cycles.cycleToolChange import CycleToolChange
from Backend.i18n import tr

MAX_STATES = 50000 # above it the order isn't searched: it stays with a tool as long as an operation goes on with it

# the cycles (rows) an operation (its index) runs with one tool. change: the row of the tool change, which isn't in rows
Chunk = namedtuple("Chunk", ["operation", "tool", "change", "rows"])


def problem(program):
    # why the operations can't run in one job, "" if they can
    datums = {}
    for operation in used_operations(program):
        label, datum = program.label(operation.start), program.stock_at(operation.start).saved_datum()
        if datum is None:
            return tr("{stock} uses the current zero. Choose a Datum as the Work Zero of every Stock, each part needs its own.").format(stock=label)
        if datum in datums:
            return tr("{first} and {second} use the same Datum {number}. Each part needs its own.").format(
                first=datums[datum], second=label, number=datum)
        datums[datum] = label
        for row in program.operation_cycles(operation.start):
            if isinstance(program.program_array[row], CycleToolChange) and program.rotary_pattern(row) is not None:
                return tr("{cycle}: a tool change in a Rotary Pattern can't be combined with other operations. Send the "
                          "operations one by one.").format(cycle=program.label(row))
    return ""


def used_operations(program):
    # the operations with a cycle that mills
    return [operation for operation in program.operations()
            if any(program.program_array[row].makes_toolpath() for row in program.operation_cycles(operation.start))]


def chunks(program, index, operation):
    # the Chunks of an operation in its order
    cycles = program.program_array
    result = [Chunk(index, None, None, [])]
    for row in program.operation_cycles(operation.start):
        cycle = cycles[row]
        if not isinstance(cycle, CycleToolChange):
            result[-1].rows.append(row)
            continue
        last = result[-1]
        if cycle.tool_number() == last.tool:
            continue # already in the spindle
        # what only prepares the next cycles goes with them, e.g. a Rotate Axes before the tool change
        # and everything before the first one
        start = len(last.rows) if last.tool is not None else 0
        while start > 0 and not (cycles[last.rows[start - 1]].makes_toolpath() or isinstance(cycles[last.rows[start - 1]], CycleCustomGcode)):
            start -= 1
        result.append(Chunk(index, cycle.tool_number(), row, last.rows[start:]))
        del last.rows[start:]
    return [chunk for chunk in result if chunk.rows]


def order(lists):
    """
    The Chunks of several operations (a list of each) in one order: the fewest tool changes, then the fewest changes of the
    operation, then the first operation first
    """
    states = 1
    for chunk_list in lists:
        states *= len(chunk_list) + 1
    if states > MAX_STATES:
        return simple_order(lists)
    queue = [((0, 0), (), (0,) * len(lists), None, None)] # cost, the operations so far, the next Chunk of each, tool, operation
    done = set()
    while queue:
        cost, way, places, tool, current = heapq.heappop(queue)
        if (places, current) in done: # the last operation also tells the tool
            continue
        done.add((places, current))
        if all(place == len(chunk_list) for place, chunk_list in zip(places, lists)):
            return follow(lists, way)
        for i, (place, chunk_list) in enumerate(zip(places, lists)):
            if place < len(chunk_list):
                new = chunk_list[place].tool
                heapq.heappush(queue, ((cost[0] + (new != tool), cost[1] + (i != current)), way + (i,),
                                       places[:i] + (place + 1,) + places[i + 1:], new, i))
    return []


def simple_order(lists):
    way, places, tool = [], [0] * len(lists), None
    while True:
        open_lists = [i for i, chunk_list in enumerate(lists) if places[i] < len(chunk_list)]
        if not open_lists:
            return follow(lists, way)
        i = next((i for i in open_lists if lists[i][places[i]].tool == tool), open_lists[0])
        tool = lists[i][places[i]].tool
        way.append(i)
        places[i] += 1


def follow(lists, way):
    places = [iter(chunk_list) for chunk_list in lists]
    return [next(places[i]) for i in way]


def plan(program):
    # the Chunks of all operations in the order of the job
    numbered = {operation.start: index for index, operation in enumerate(program.operations())}
    return order([chunks(program, numbered[operation.start], operation) for operation in used_operations(program)])


def tool_changes(chunk_list):
    # how often the tool is changed, the one it starts with counts too
    return sum(a is None or a.tool != b.tool for a, b in zip([None, *chunk_list], chunk_list))


def warnings(program, chunk_list, zeros):
    # what to check before the job runs. zeros: {index of the operation: machine coordinates of its saved zero}
    result = []
    operations, frames = program.operations(), program.frames()
    used = list(dict.fromkeys(chunk.operation for chunk in chunk_list))
    boxes = []
    for index in sorted(used):
        label = program.label(operations[index].start)
        rows = program.operation_cycles(operations[index].start)
        if any(frame.turned() for row in rows for frame in program.copy_frames(row, frames[row])):
            result.append(tr("{stock} turns the rotary axes: with A or C the other parts turn too. Check that nothing collides.").format(stock=label))
        if any(isinstance(program.program_array[row], CycleCustomGcode) for row in rows):
            result.append(tr("{stock} has free G-code, e.g. a PAUSE. It runs after the same cycle as in its operation, even "
                             "where the tool isn't changed there any more.").format(stock=label))
        block = program.stock_at(operations[index].start).block
        if block is not None:
            low, high = block.low()[:2] + zeros[index][:2], block.high()[:2] + zeros[index][:2]
            for other, other_low, other_high in boxes:
                if (low < other_high).all() and (other_low < high).all():
                    result.append(tr("{first} and {second} overlap at their saved zeros, they can't be clamped like this at the "
                                     "same time.").format(first=other, second=label))
            boxes.append((label, low, high))
    return result
