import copy
from collections import namedtuple

import numpy as np

from Backend import cycleMoves, sketch
from Backend.cutShapes import Union
from Backend.cyclehelper import CycleHelper
from Backend.i18n import tr
from Backend.rotaryFrame import IDENTITY
from Backend.toolpath import Toolpath


class ToolpathError(Exception):
    """The moves of a cycle can't be calculated, text says why."""
    def __init__(self, text):
        super().__init__(text)
        self.text = text


# an error of Cycle.errors(): its text, and the parameter key to change if there is one clear reason, else None
CycleError = namedtuple("CycleError", ["text", "key"], defaults=[None])
# material a cycle removes: its area (Backend/cutShapes.py), the floor Z, the top of the material Z + STOCK_Z,
# and the Frame that places these program coordinates on the part
# copies: the frames a rotary pattern repeats it in besides that
# undercut: what a cutter does under other material, [(center lines, the ends of its profile)] of Cycle.undercut()
class Cut(namedtuple("Cut", ["shape", "z", "top", "frame", "copies", "undercut"], defaults=[IDENTITY, (), ()])):
    def frames(self):
        return self.frame, *self.copies


MAX_PREVIEW_COPIES = 400 # a typed count like 9999 must not freeze the views, the machine still gets the full count


class SizeHandle(namedtuple("SizeHandle", ["key", "anchor", "direction", "scale", "offset"], defaults=[1, 0])):
    """
    A handle in the XY view that sets a size parameter (key): it lies on the ray from anchor along the unit vector
    direction, at the distance value / scale + offset. A diameter has scale 2, a stock around a stem the stem radius as
    offset
    """
    def point(self, value):
        distance = value / self.scale + self.offset
        return self.anchor[0] + distance * self.direction[0], self.anchor[1] + distance * self.direction[1]

    def value_at(self, x, y):
        # the value of a point anywhere, measured along the ray, not less than 0
        along = (x - self.anchor[0]) * self.direction[0] + (y - self.anchor[1]) * self.direction[1]
        return max(0.0, (along - self.offset) * self.scale)


class EndZMixin:
    """
    A cycle whose floor can slope from Z at Start to Z_END at End, each pass parallel to it. Z_END follows Z while both are
    equal, so it only differs once it was given a value of its own. OVERTRAVEL_START/END lengthen the cut along the line
    beyond Start and End, the floor continued at its slope (ends()). Only a mixin: Cycle.__subclasses__() finds only
    direct subclasses of Cycle
    """
    def hint(self, key):
        if key == "Z_END":
            return tr("Z End Position: height of the floor at End, it runs straight from Z Position at Start to it, each "
                      "pass parallel to it with Stock in Z above it everywhere. **It follows Z Position until you give it "
                      "another value**, then the floor is flat again only if both are equal.")
        if key == "OVERTRAVEL_START":
            return tr("Overtravel at Start: the cut begins this far **before Start**, on the line through Start and End, "
                      "with the floor continued at its slope. 0: it begins at Start.")
        if key == "OVERTRAVEL_END":
            return tr("Overtravel at End: the cut goes on this far **past End**, on the line through Start and End, "
                      "with the floor continued at its slope. 0: it ends at End.")
        return super().hint(key)

    def ends(self):
        # (x1, y1, z1, x2, y2, z2) of the cut: Start and End lengthened by the overtravels, the floor continued
        return cycleMoves.overtravel_line(self.move_values())

    def set_values(self, values):
        super().set_values(values)
        if "Z_END" not in values:
            self.params["Z_END"][1] = self.params["Z"][1] # a file from before the end Z: flat

    def follows(self):
        # whether Z_END is still the same as Z, then it is changed with it
        try:
            return float(self.params["Z_END"][1]) == float(self.params["Z"][1])
        except (TypeError, ValueError):
            return False

    def floor(self):
        # (floor at the start of the cut, floor at its end), with the overtravels
        ends = self.ends()
        return ends[2], ends[5]

    def update_parameter(self, key, value):
        if key == "Z" and self.follows():
            self.params["Z_END"][1] = value
        super().update_parameter(key, value)

    def derived_params(self):
        return ["Z_END"] if self.follows() else []

    def shift(self, shift_x, shift_y, shift_z):
        self.params["Z_END"][1] += shift_z
        super().shift(shift_x, shift_y, shift_z)

    def z_drag_state(self):
        return {**super().z_drag_state(), "Z_END": self.params["Z_END"][1]}

    def drag_z(self, state, index, z, whole):
        # Shift moves the whole cut, also an end Z of its own
        followed = float(state["Z_END"]) == float(state["Z"])
        self.params["Z_END"][1] = state["Z_END"] # from the start of the drag, like the others
        super().drag_z(state, index, z, whole)
        if whole and not followed:
            self.params["Z_END"][1] = round(float(state["Z_END"]) + self.value("Z") - float(state["Z"]), 3)

    def cut(self, tool_radius, parents = ()):
        cut = super().cut(tool_radius, parents)
        low, high = sorted(self.floor())
        return None if cut is None else cut._replace(z=low, top=high + self.value("STOCK_Z"))

    def xz_outline(self, tool_radius):
        # (x, z) of the side view of the cut: its area between the sloped floor and Stock in Z above it
        shape = self.cut_shape(tool_radius)
        polygons = shape.outline()
        if not polygons:
            return []
        points = np.vstack(polygons)
        plane = shape.floor_plane()
        if plane is None:
            floors = np.full(len(points), self.value("Z"))
        else:
            normal, offset = plane
            floors = (offset - points @ normal[:2]) / normal[2]
        top = floors + self.value("STOCK_Z")
        return convex_hull(np.vstack((np.column_stack((points[:, 0], floors)), np.column_stack((points[:, 0], top)))))


def convex_hull(points):
    # the corners of the convex hull of (n, 2) points, counter-clockwise
    points = sorted(set(map(tuple, np.round(points, 6).tolist())))
    if len(points) < 3:
        return points

    def half(sequence):
        hull = []
        for p in sequence:
            while len(hull) >= 2 and ((hull[-1][0] - hull[-2][0]) * (p[1] - hull[-2][1])
                                      - (hull[-1][1] - hull[-2][1]) * (p[0] - hull[-2][0])) <= 0:
                hull.pop()
            hull.append(p)
        return hull[:-1]
    return half(points) + half(reversed(points))


class Cycle:
    name = "Default Cycle"
    code = "Default_Cycle"
    _default_params = {}
    # (x key, y key) of every point that moves with shift/rotate. The first point is the center for "rotate around start"
    _points = []
    # shown in the hint bar: description when the cycle is selected, _hints[key] when a parameter input is selected
    description = ""
    _hints = {}
    # parameters that hold a tool number, the main page offers only tools of the tool library for them
    tool_params = []
    # parameters that hold the name of a material, the main page offers the materials of the tool database
    material_params = []
    # True: listed in "Add Other" instead of "Add Cycle", for cycles that don't machine anything (tool change, G-code)
    other = False
    # True: the stock. It begins an operation of the program (Program.operation), the first one always stays at the top
    starts_operation = False
    # True: repeats the cycles in it (Backend/Cycles/cyclePattern.py), its menu entry asks for the first one
    pattern = False
    # True: only shown in the views, e.g. a drawing. Its line in the job is a comment
    reference = False
    # filter of the file dialog for a cycle made from a file (from_file()), None: added without one
    file_types = None
    # True: a pattern that turns the rotary axes between its copies, so all cycles in it run once per copy (Program.steps)
    turns = False
    # how many patterns the cycle is in. The cycles of a pattern follow it in the program with a higher level, until one
    # with the level of the pattern or less (Program.block_end)
    level = 0
    # True: a mirrored copy keeps Start and End instead of swapping them
    mirror_keeps_direction = False
    # (start key, end key) of parameters that belong to Start and End, a mirrored copy swaps them with the points
    mirror_swapped_params = []
    # parameters shown as a dropdown: key: [(shown text, value)]
    choice_params = {}
    # parameters shown as a checkbox, their value is 1 or 0
    bool_params = []
    # text parameters with several lines (e.g. a path), shown as a text box
    text_params = []
    # text parameters with a path, which can also be taken from a drawing of the program
    drawing_params = []
    # True: only closed contours fit into its drawing_params, take_contour(key, path) puts one in
    takes_closed_contours = False
    # those of the drawing_params that hold several contours: every click adds one with take_contour() or removes it
    collected_params = []
    # True: reverse() turns the direction of its path around, the same material is removed
    reversible = False
    # the function of Backend/cycleMoves.py that writes the moves of the cycle (path, parameter values, ToolData),
    # None for a cycle without moves (tool change, rotation, custom G-code). A cycle with moves needs a known tool
    moves = None
    # RGB of the area the cycle paints in the 2D views, also the color of its icon in the cycle list
    color = (120, 130, 140)
    # False: turned off in the cycle list, left out of the job for the machine, skipped by the views, the tool and
    # rotary position of the following cycles and the error checks
    enabled = True
    # the user's own name for it, shown in the cycle list instead of name. "": none
    title = ""
    # run time in s of all its copies as calculated last (Frontend/cycleTimes.py), None: unknown. Not saved
    run_time = None
    # why it mills into an imported part, calculated with the run time (Backend/partCheck.py). "": it doesn't. Not saved
    part_warning = ""

    SAFE_DISTANCE_Z = 5 # the approach height above the material

    def hint(self, key):
        if key in self._hints:
            return self._hints[key]
        if key == "Z":
            return tr("Z Position: height of the finished floor, the bottom of the last pass. "
                      "**With the zero on top of the stock it is negative**, e.g. -5 for a 5 mm deep cut.") \
                + "\n" + self.z_summary()
        if key == "STOCK_Z":
            return tr("Stock in Z: **material above Z that gets removed**. The cut starts at Z + Stock in Z (the top of "
                      "the material) and goes down to Z in equal passes, each at most the Step Z of the tool. The tool "
                      "approaches at Z + Stock in Z + {safe} mm, but not lower than Z = {safe}.").format(
                safe=self.SAFE_DISTANCE_Z) + "\n" + self.z_summary()
        if key == "FINISH_ALLOWANCE":
            return tr("Finishing Allowance: material the roughing **leaves on the walls**, the first finishing pass "
                      "removes it at the full height of the wall with the finishing feed. **The CAM leaves less if the "
                      "tool's cutting cross-section is smaller than Finishing Allowance × Stock in Z.** 0: the roughing "
                      "goes to the wall.")
        if key == "FINISH_PASSES":
            return tr("Finishing Passes: how many times the tool goes along the finished wall with the finishing "
                      "feed, **all at the final size**: the first removes the Finishing Allowance, the others are spring "
                      "passes that take off what the tool bent away from. At least 1.")
        return ""

    def sketches(self, key):
        # schematic pictures for the hint bar (Backend/sketch.py), key: the parameter with focus or None
        return [sketch for sketch in (self.sketch_xy(), self.sketch_xz()) if sketch]

    def selected_sketch(self, key):
        # index of the picture of sketches(key) that shows the current value (e.g. Off and On of a checkbox), else None
        return None

    def sketch_xy(self):
        return [] # top view

    def sketch_xz(self):
        # side view, the shared picture of Z and Stock in Z for a pocket
        return sketch.side_view("pocket") if "Z" in self._default_params and "STOCK_Z" in self._default_params else []

    def z_summary(self):
        try:
            z = float(self.params["Z"][1])
            top = z + float(self.params["STOCK_Z"][1])
        except (KeyError, ValueError):
            return ""
        approach = max(self.SAFE_DISTANCE_Z, top + self.SAFE_DISTANCE_Z)
        return tr("Current values:") + " " + tr("cuts from Z = {top} down to Z = {z}, approach height Z = {approach}.").format(
            top=f"{top:g}", z=f"{z:g}", approach=f"{approach:g}")

    def __init__(self, gcode = ""):
        super().__init__()
        self.params = copy.deepcopy(self._default_params)
        if gcode != "":
            self.read_gcode(gcode)
        self.helper = CycleHelper()

    def create_gcode(self):
        gcode = self.code
        for key in self.params.keys():
            gcode += " " + key + "=" + str(self.params[key][1])
        return gcode

    ############################### the job for the machine

    def makes_toolpath(self):
        return self.moves is not None

    def all_errors(self, tool):
        # errors(), and for a cycle with moves that the tool isn't known: the moves are calculated for it
        errors = self.errors(tool)
        if self.makes_toolpath() and tool is None:
            errors.append(CycleError(tr("Needs a Tool Change before it, with cutting data for the material of the "
                                        "program: the CAM calculates the moves for that tool.")))
        return errors

    def copies(self, parents = (), job = False):
        """
        The cycle at every position the patterns it is in (parents, the innermost first) put it, only itself without
        any. For the views at most MAX_PREVIEW_COPIES, for the job all of them in the order the machine runs them
        (job_order of the patterns, the outermost one changes last), positions rounded to 4 decimals. A rotary pattern
        has no positions in the program, its copies are the frames of the Cut and the steps of the job.
        """
        parents = [pattern for pattern in parents if not pattern.turns]
        result = [self]
        for pattern in parents:
            if job:
                indices = pattern.job_order()
            else:
                indices = range(min(pattern.copy_count(), max(MAX_PREVIEW_COPIES // len(result), 1)))
            result = [pattern.place(cycle, index) for index in indices for cycle in result]
        if job and parents:
            for cycle in result:
                cycle.round_position()
        return result

    def transform(self, point, rotation, mirrored):
        # moves a copy of a pattern: point(x, y) gives the new position of a point, rotation(angle) that of an
        # orientation in degrees
        for key_x, key_y in self._points:
            self.params[key_x][1], self.params[key_y][1] = point(self.value(key_x), self.value(key_y))
        if "ROTATION" in self.params:
            self.params["ROTATION"][1] = rotation(self.value("ROTATION"))
        if mirrored and ("X_END", "Y_END") in self._points and not self.mirror_keeps_direction:
            # a mirror turns left into right: swapped ends keep the material on the left of Start to End
            for start, end in [("X_START", "X_END"), ("Y_START", "Y_END")] + list(self.mirror_swapped_params):
                self.params[start][1], self.params[end][1] = self.params[end][1], self.params[start][1]

    def shifted(self, offset):
        # a copy of the cycle at another place
        moved = copy.deepcopy(self)
        moved.shift(*offset)
        moved.round_position()
        for key in ("Z", "Z_END"):
            if key in moved.params:
                moved.params[key][1] = round(moved.value(key), 4)
        return moved

    def round_position(self):
        for key in [key for pair in self._points for key in pair] + ["ROTATION"] * ("ROTATION" in self.params):
            self.params[key][1] = round(self.value(key), 4)

    def program_gcode(self, tool, parents = ()):
        # the lines of the job, tool: the active Tool of the library (None if unknown). A cycle with moves that can't
        # be calculated writes a line that stops the program (the machine page refuses such a job anyway)
        if not self.makes_toolpath():
            return self.create_gcode()
        try:
            return self.toolpath(tool, parents=parents).text()
        except ToolpathError as error:
            return self.error_line(error)

    def error_line(self, error):
        # the line that stops the program where the moves of the cycle can't be calculated
        text = error.text.replace('"', "'")
        return f'Cycle_Error MSG="{self.name}: {text}"'

    def toolpath(self, tool, spindle_rpm = None, parents = (), offset = (0, 0, 0)):
        # the Toolpath of the job, raises ToolpathError if it can't be calculated. spindle_rpm: the spindle already
        # runs at this speed (Program.gcode_text, the previous cycle had the same tool). parents: the patterns it is in,
        # the innermost first, the path then has the moves of every copy. offset: shift of all moves (Frame.offset)
        problems = self.all_errors(tool) + [error for pattern in parents for error in pattern.errors(tool)]
        if problems:
            raise ToolpathError(" ".join(error.text for error in problems))
        path = Toolpath(spindle_rpm, limits=tool.limits)
        for line in self.create_gcode().splitlines():
            path.comment(line.lstrip("; "))
        try:
            copies = self.copies(parents, job=True)
            if any(offset):
                copies = [moved.shifted(offset) for moved in copies]
            for number, moved in enumerate(copies, 1):
                if not all(pattern.turns for pattern in parents):
                    path.comment(f"Copy {number} of {len(copies)}")
                moved.write_toolpath(path, tool)
        except (ValueError, ZeroDivisionError, KeyError, TypeError) as error:
            raise ToolpathError(getattr(error, "text", None) or str(error) or tr("The moves can't be calculated."))
        return path

    def write_toolpath(self, path, tool):
        from Backend.cycleMoves import ToolData
        type(self).moves(path, self.move_values(), ToolData(tool))

    def move_values(self):
        # the parameters as numbers for the moves
        return {key: self.value(key) for key in self._default_params}

    def save_warning(self, tool, parents = ()):
        # why the lines in the job can't run on the machine, or a hint about the cycle, None if there is none
        if not self.makes_toolpath():
            return None
        try:
            self.toolpath(tool, parents=parents)
        except ToolpathError as error:
            return tr("the machine stops the program here: ") + error.text
        if "Z" in self.params and "STOCK_Z" in self.params and self.value("Z") + self.value("STOCK_Z") < 0:
            return tr("milling begins below Z0.")
        return None

    def read_gcode(self, gcode):
        parts = gcode.split()
        parts.pop(0)
        for para in parts:
            if "=" not in para:
                continue
            key, value = para.split("=", 1)
            try:
                value = float(value)
            except ValueError:
                pass # keep non-numeric values as text
            if key in self.params:
                self.params[key][1] = value
            else:
                # parameter unknown to the class (e.g. written by hand), keep it so saving writes it back
                self.params[key] = [key, value]

    ############################### program file

    def to_data(self):
        # the cycle in a program file (JSON): its code, the parameter values and whether it is turned off
        data = {"cycle": self.code, "params": {key: value[1] for key, value in self.params.items()}}
        if not self.enabled:
            data["enabled"] = False
        if self.title:
            data["name"] = self.title
        return data

    def history_data(self):
        # what an undo step compares, like to_data() but without large data that never changes
        return self.to_data()

    @staticmethod
    def from_data(data):
        # the cycle of to_data(), a CycleCustomGcode with its line if no class has its code (or it can't be read)
        classes = {subclass.code: subclass for subclass in Cycle.__subclasses__()}
        cls = classes.get(data.get("cycle"))
        params = data.get("params", {})
        try:
            cycle = cls.new_from_data(data)
            cycle.set_values(params)
        except (AttributeError, KeyError, TypeError, ValueError):
            from Backend.Cycles.cycleCustomGcode import CycleCustomGcode
            line = " ".join([str(data.get("cycle", ""))] + [f"{key}={value}" for key, value in params.items()])
            cycle = CycleCustomGcode(line.strip())
        cycle.enabled = bool(data.get("enabled", True))
        cycle.title = str(data.get("name", ""))
        return cycle

    @classmethod
    def new_from_data(cls, data):
        # an empty cycle of the class for from_data
        return cls()

    def set_values(self, values):
        # the parameter values of a program file, a parameter unknown to the class (e.g. of a newer version) is kept
        for key, value in values.items():
            if key in self.params:
                self.params[key][1] = value
            else:
                self.params[key] = [key, value]

    def update_parameter(self, key, value):
        self.params[key][1] = value

    def derived_params(self):
        # the parameters that are calculated at the moment, their inputs follow a change of the others
        return []

    def value(self, key):
        return float(self.params[key][1])

    def errors(self, tool):
        # why the CAM can't calculate the moves of the cycle (the job would stop there with Cycle_Error), as CycleErrors
        # tool: the active tool of the tool library, None if unknown (then the checks that need it are skipped)
        return []

    def stock_z_errors(self, tool):
        # STOCK_Z checks the cycles share: deeper than the cutter length, and at least 0.1 (a negative one would cut below
        # the floor)
        errors = []
        stock_z = self.value("STOCK_Z")
        if tool is not None and stock_z > tool.values["cutter_length"]:
            errors.append(CycleError(tr("Stock in Z ({stock}) is deeper than the cutter length of T{number} "
                                        "({length}).").format(stock=f"{stock_z:g}", number=tool.number,
                                                              length=f"{tool.values['cutter_length']:g}"), "STOCK_Z"))
        if stock_z < 0.1:
            errors.append(CycleError(tr("Stock in Z ({stock}) must be at least 0.1.").format(stock=f"{stock_z:g}"),
                                     "STOCK_Z"))
        return errors

    def finish_allowance(self, tool):
        # the allowance the moves leave for the finishing passes (cycleMoves.finish_allowance), the entered value
        # without a tool
        from Backend.cycleMoves import finish_allowance
        values = {key: self.value(key) for key in ("FINISH_ALLOWANCE", "STOCK_Z")}
        return finish_allowance(values, tool.values["cutting_area"]) if tool is not None else values["FINISH_ALLOWANCE"]

    def finish_errors(self, tool):
        # checks of FINISH_ALLOWANCE and FINISH_PASSES, and that the allowance is smaller than STOCK_XY if there is one
        errors = []
        allowance, passes = self.value("FINISH_ALLOWANCE"), self.value("FINISH_PASSES")
        if allowance < 0:
            errors.append(CycleError(tr("Finishing Allowance ({value}) must not be negative.").format(
                value=f"{allowance:g}"), "FINISH_ALLOWANCE"))
        elif "STOCK_XY" in self.params and self.finish_allowance(tool) >= self.value("STOCK_XY"):
            errors.append(CycleError(tr("Finishing Allowance ({value}) must be smaller than Stock in XY ({stock}).")
                                     .format(value=f"{self.finish_allowance(tool):g}", stock=f"{self.value('STOCK_XY'):g}"),
                                     "FINISH_ALLOWANCE"))
        if passes < 1 or passes != int(passes):
            errors.append(CycleError(tr("Finishing Passes ({value}) must be a whole number, at least 1.").format(
                value=f"{passes:g}"), "FINISH_PASSES"))
        return errors

    def helix_errors(self, tool):
        # checks of HELIX_RATIO of the pockets: a helix wider than the tool leaves a post in the middle, where the tool
        # later travels, and one with radius 0 gives arcs without a radius
        from Backend.cycleMoves import helix_radius
        ratio = self.value("HELIX_RATIO")
        if not 0 < ratio <= 1:
            return [CycleError(tr("Helix Ratio ({ratio}) must be above 0 and at most 1.").format(ratio=f"{ratio:g}"),
                               "HELIX_RATIO")]
        if tool is not None and helix_radius(tool.values["diameter"] / 2, ratio) <= 0:
            return [CycleError(tr("Helix Ratio ({ratio}) is too small for this tool, the radius of the helix would be "
                                  "0.").format(ratio=f"{ratio:g}"), "HELIX_RATIO")]
        return []

    def tool_after(self, tool_number):
        # active tool for this and the following cycles, only a tool change changes it
        return tool_number

    def frame_after(self, frame):
        # rotary position (Backend/rotaryFrame.py) for this and the following cycles, only the rotary cycles change it
        return frame

    def paint_xy(self, scene, tool_radius, highlight = False):
        return

    def paint_xz(self, scene, tool_radius, highlight = False):
        return

    def paint_icon(self, painter):
        # symbol of the cycle in the cycle list, in a box of cycleIcon.ICON_BOX (Backend/cycleIcon.py has helpers)
        return

    def cut_shape(self, tool_radius):
        # area the cycle removes for the 3D view, the same outline as paint_xy. None: removes nothing
        return None

    def undercut(self, tool):
        # see CycleMillProfile, None: everything above the floor is removed
        return None

    def cut(self, tool_radius, parents = ()):
        # what it removes with all its copies in the patterns it is in
        shapes = [moved.cut_shape(tool_radius) for moved in self.copies(parents)]
        shapes = [shape for shape in shapes if shape is not None]
        if not shapes:
            return None
        shape = shapes[0] if len(shapes) == 1 else Union(shapes)
        z = self.value("Z")
        return Cut(shape, z, z + self.value("STOCK_Z"))

    def summary(self):
        # where it is, for the second line in the cycle list: its first point and its floor, "" without a position
        try:
            point = next(iter(self.handle_points()), None)
            values = [] if point is None else list(zip("XY", point))
            if "Z" in self.params:
                values.append(("Z", self.value("Z")))
        except (KeyError, TypeError, ValueError):
            return "" # an unreadable value, its error shows
        return " ".join(f"{axis}{round(float(value), 2) + 0.0:g}" for axis, value in values) # no -0

    def handle_points(self):
        # (x, y) of the points that can be dragged in the XY view, by default those of _points.
        # None for a point without a number
        points = []
        for key_x, key_y in self._points:
            try:
                points.append((self.value(key_x), self.value(key_y)))
            except (KeyError, TypeError, ValueError):
                points.append(None)
        return points

    def size_handles(self):
        # SizeHandles of the sizes that can be dragged in the XY view (diameter, width, ...), from the current values
        return []

    def left_size_handle(self, key):
        # a size measured to the left of the line Start → End (the side of the material and of the pocket), from its middle
        x1, y1, x2, y2 = (self.value(k) for k in ("X_START", "Y_START", "X_END", "Y_END"))
        length = np.hypot(x2 - x1, y2 - y1)
        ux, uy = ((x2 - x1) / length, (y2 - y1) / length) if length > 0 else (1.0, 0.0)
        return SizeHandle(key, ((x1 + x2) / 2, (y1 + y2) / 2), (-uy, ux))

    def snap_points(self):
        # (x, y, z) in program coordinates of further points the handles of other cycles snap to
        return []

    def drag_state(self):
        # the parameters a drag changes, as they are when it starts
        keys = [key for pair in self._points for key in pair]
        try:
            keys += [handle.key for handle in self.size_handles()]
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            pass
        return {key: self.params[key][1] for key in keys}

    def drag_handle(self, state, index, x, y, whole):
        # the points of drag_state() with point index at x, y, or with whole all of them moved by the same distance.
        # An index after the points is a size handle: its size from x, y (whole doesn't matter)
        if index >= len(self._points):
            handle = self.size_handles()[index - len(self._points)]
            self.update_parameter(handle.key, round(handle.value_at(x, y), 3))
            return
        values = {key: float(state[key]) for pair in self._points for key in pair}
        key_x, key_y = self._points[index]
        dx, dy = x - values[key_x], y - values[key_y]
        for point_x, point_y in (self._points if whole else [(key_x, key_y)]):
            values[point_x] = round(values[point_x] + dx, 3)
            values[point_y] = round(values[point_y] + dy, 3)
        for key, value in values.items():
            self.update_parameter(key, value)

    def handle_frame(self, frame):
        # the rotary position the handle coordinates are in: that of the cycle (Program.frames()), the rotation point
        # of Rotate_Axes lies in the original coordinates of the part
        return frame

    def handle_height(self):
        # program Z of the point and size handles. The views of an unturned cycle don't show it, in a turned one the
        # middle of the cut keeps them apart from the handles of the floor and the top
        try:
            z = self.value("Z")
        except (KeyError, TypeError, ValueError):
            return 0.0
        try:
            return z + self.value("STOCK_Z") / 2
        except (KeyError, TypeError, ValueError):
            return z

    def z_handle_points(self):
        # (x, y, z) of the handles of the floor (Z) and the top of the material (Z + Stock in Z), in the middle of the
        # cycle's points. Empty for a cycle without both parameters (e.g. a tool change)
        try:
            floor = self.value("Z")
            top = floor + self.value("STOCK_Z")
        except (KeyError, TypeError, ValueError):
            return [] # no handles
        points = [point for point in self.handle_points() if point is not None]
        x = (min(p[0] for p in points) + max(p[0] for p in points)) / 2 if points else 0.0
        y = (min(p[1] for p in points) + max(p[1] for p in points)) / 2 if points else 0.0
        return [(x, y, floor), (x, y, top)]

    def z_drag_state(self):
        return {"Z": self.params["Z"][1], "STOCK_Z": self.params["STOCK_Z"][1]}

    def drag_z(self, state, index, z, whole):
        # handle index 0 (the floor) or 1 (the top) at height z. The other one stays, so dragging the floor changes the
        # depth of the cut and the top stays where the material is; they can't pass each other.
        # Whole: both move, the cut keeps its Stock in Z
        floor = float(state["Z"])
        top = floor + float(state["STOCK_Z"])
        if whole:
            shift = z - (floor if index == 0 else top)
            floor, top = floor + shift, top + shift
        elif index == 0:
            floor = min(z, top)
        else:
            top = max(z, floor)
        self.update_parameter("Z", round(floor, 3))
        self.update_parameter("STOCK_Z", round(top - floor, 3))

    def restore_drag_state(self, state):
        # a cancelled drag
        for key, value in state.items():
            self.update_parameter(key, value)

    def movable(self):
        # shift and rotate only change the _points, a cycle without points has nothing to move
        return bool(self._points)

    def rotatable(self):
        return True

    def shift(self, shift_x, shift_y, shift_z):
        for key_x, key_y in self._points:
            self.params[key_x][1] += shift_x
            self.params[key_y][1] += shift_y
        if self._points and "Z" in self.params:
            self.params["Z"][1] += shift_z

    def rotation_center(self):
        # the point "Rotate around Start" turns the cycle around, for a pattern with its cycles its reference point
        return np.array([self.value(key) for key in self._points[0]]) if self._points else np.zeros(2)

    def rotate(self, angle_deg, center):
        # turns the cycle around the point center (x, y)
        if not self._points:
            return
        decimals = 4
        r = self.helper.create_rot_matrix(angle_deg)
        for key_x, key_y in self._points:
            v = np.array([self.params[key_x][1], self.params[key_y][1]])
            if np.array_equal(v, center):
                continue # the center itself doesn't move
            v = center + r.dot(v - center)
            self.params[key_x][1] = np.round(v[0], decimals)
            self.params[key_y][1] = np.round(v[1], decimals)
        self.turn(angle_deg)

    def turn(self, angle_deg):
        # for cycles with an orientation parameter besides their points
        return
