import math

import numpy as np
from PySide6.QtGui import QBrush, QColor, QPainterPath, QPen, Qt

from Backend import cornerArcs
from Backend.closedProfile import closed_toolpath
from Backend.cycleMoves import ToolData, finish_allowance, finish_offsets
from Backend.cutShapes import Polygons, arc
from Backend import cycleIcon, sketch
from Backend.cycle import Cycle, CycleError
from Backend.profilePath import Path, PathError, Segment, beyond_ends, closed_polygons, cross, left_normal, number
from Backend.toolpath import TRAVEL_FEED
from Backend.i18n import tr


PATH_PREFIX = "; Path:" # comment lines with the entered path in the job, to read it on the machine (; is a comment for Klipper)
SAFE_DISTANCE_XY = 2 # the tool plunges this far beyond the material
CLEARANCE_Z = 1 # the plunge with the cutting feed starts this far above the depth already cut
RETURN_LIFT_Z = 0.1 # "Return along Path": the tool goes back this far above the floor of the pass
RETURN_OFFSET_XY = 0.5 # and this far away from the wall it just cut


class CycleMillProfile(Cycle):
    """
    Mills along a path of G1/G2/G3 lines, like Mill_Line along any chain of lines and arcs.
    profile_lines() writes the passes as G1/G2/G3 lines with Mill_Profile_Feed TYPE=... lines
    for the feeds, write_toolpath() turns them into the moves of the job.
    """
    name = tr("Mill Profile")
    code = "Mill_Profile"
    color = (39, 191, 36) # light green
    moves = True # the moves come from write_toolpath
    text_params = ["PATH"]
    drawing_params = ["PATH"]
    reversible = True
    bool_params = ["RIGHT", "RETURN_PATH", "FREE", "UNDERCUT"]
    _default_params = {
        "PATH": [tr("Path"), "G1 X0 Y0\nG1 X40 Y0\nG3 X50 Y10 I0 J10\nG1 X50 Y30"],
        "RIGHT": [tr("Material on the Right"), 0],
        "OFFSET": [tr("Offset"), 0],
        "Z": [tr("Z Position"), 5],
        "STOCK_Z": [tr("Stock in Z"), 5],
        "STOCK_XY": [tr("Stock in XY"), 5],
        "RETURN_PATH": [tr("Return along Path"), 0],
        "FREE": [tr("Free beyond Stock"), 0],
        "UNDERCUT": [tr("Undercut"), 0],
        "FINISH_ALLOWANCE": [tr("Finishing Allowance"), 0.1],
        "FINISH_PASSES": [tr("Finishing Passes"), 1],
    }
    description = (tr('Mills along a path of G1, G2 and G3 lines, the finished wall follows the path at the Offset. The material '
                   '(Stock in XY wide) lies **on the left of the path**, or on the right with "Material on the Right". '
                   'A closed path is entered on a ramp and cut in rings. **Where the tool does not fit (a notch or gap '
                   'narrower than the tool), it passes by and leaves that material.** **The CAM calculates the toolpath with '
                   'the tool of the last Tool Change before it.**'))
    _hints = {
        'PATH': tr('Path: one move per line. The first line is the start point (G1 X0 Y0), then G1 X Y for a line, '
                'G2 (clockwise) or G3 (counterclockwise) X Y I J for an arc with its center at I J relative to the start '
                'of the arc. A missing X or Y keeps the last value. Text after ; is ignored. **If the path ends at its start '
                'it is closed and milled all around.** **"From Geometry" copies a contour of a drawing**: press it, then click the contour in the view. '
                '**"Reverse" mills the same material in the other direction.**'),
        'RIGHT': tr('Material on the Right: the material to remove lies **on the right of the path**, seen in its direction. '
                 'Off: on the left. With a clockwise spindle **Off is climb milling, On conventional milling**. "Reverse" '
                 'beside Path switches it and turns the path around, so the same side is milled.'),
        'OFFSET': tr('Offset: distance from the path to the finished wall, **towards the material**. 0 mills the wall exactly '
                  'on the path, a positive value leaves material for a later pass, a negative value (down to minus the '
                  'tool radius) cuts beyond the path.'),
        'STOCK_XY': tr('Stock in XY: width of the material beside the path that gets removed, measured from the finished wall. '
                    'It is removed in equal side steps, the last one at the wall. **On a closed path at least the tool '
                    'diameter, unless "Free beyond Stock" is on.** On the inside a large value clears the whole pocket.'),
        'RETURN_PATH': tr('Return along Path: after each pass the tool lifts {lift} mm, moves {away} mm away from the '
                          'wall and goes back along the path to its start, over the material it has just cut. Shorter '
                          'than going around above the part. **A closed path needs no return, there it has no effect.** '
                          'Off: it goes up to the approach height after each pass and back from there.').format(
            lift=f"{RETURN_LIFT_Z:g}", away=f"{RETURN_OFFSET_XY:g}"),
        'FREE': tr('Free beyond Stock: **only for a closed path**. On: there is no material beyond Stock in XY (e.g. a pocket that '
                'is already roughed), so the tool takes the full depth steps. Off: the material is solid, the tool cuts with '
                'its full width and takes smaller depth steps, like Mill Slot.'),
        'UNDERCUT': tr('Undercut: mills under other material with a slitting, T-slot or dovetail cutter, **only along an open '
                       'path**. The whole Stock in Z is cut at once, and the cutter goes down and up beyond both ends of the '
                       'path: **there must be room beside the part**. **The way for its neck has to be milled before**, and '
                       'Stock in XY is the width under the material. The cutter needs a Shank Diameter (its neck) smaller '
                       'than its Diameter.'),
    }

    def sketch_xy(self):
        def offset(d):
            # the example path G1 X0 Y0, G1 X40 Y0, G3 X60 Y20 I0 J20, G1 X60 Y50 moved d to the left
            return [(0, d), (40, d)] + sketch.arc(40, 20, 20 - d, -90, 0)[1:-1] + [(60 - d, 20), (60 - d, 50)]
        wall = offset(4)
        return [sketch.Area(wall + [(72, 50), (72, -12), (0, -12)], "stock"),
                sketch.Area(wall + offset(14)[::-1], "cut", ("RIGHT", "STOCK_XY")),
                sketch.Line(wall, "wall"),
                sketch.Line(offset(0), "path", ("PATH",), True),
                sketch.Point((0, 0), ("PATH",)),
                sketch.Dim((12, 0), (12, 4), ("OFFSET",)),
                sketch.Dim((26, 4), (26, 14), ("STOCK_XY",))]

    def sketch_xz(self):
        return sketch.side_view("step")

    def sketches(self, key):
        # the path text gets its own pictures: the default path with its commands, and how an arc is entered.
        # The switches show Off and On side by side
        if key == "PATH":
            return [self.sketch_path_example(), self.sketch_path_arc()]
        switches = {"RIGHT": self.sketch_right, "RETURN_PATH": self.sketch_return, "FREE": self.sketch_free}
        if key in switches:
            return [switches[key](False), switches[key](True)]
        return super().sketches(key)

    def selected_sketch(self, key):
        # the switches show Off (0) and On (1)
        return int(bool(self.value(key))) if key in self.bool_params else None

    @staticmethod
    def sketch_right(on):
        # top view of a straight path: the material to remove on its left (Off) or right (On)
        side = -1 if on else 1
        return [sketch.Area([(0, 0), (50, 0), (50, -12 * side), (0, -12 * side)], "stock"),
                sketch.Area([(0, 0), (50, 0), (50, 12 * side), (0, 12 * side)], "cut", ("RIGHT",)),
                sketch.Line([(0, 0), (50, 0)], "wall"),
                sketch.Line([(0, 0), (50, 0)], "path", (), True),
                sketch.Point((0, 0)),
                sketch.Text((25, 18), tr("On: material right") if on else tr("Off: material left"))]

    @staticmethod
    def sketch_return(on):
        # section along the path: after a pass the tool goes back over the top (Off) or just above the floor (On)
        back = [(60, -8), (60, -4), (0, -4)] if on else [(60, -8), (60, 8), (0, 8)] # the small lift exaggerated
        return [sketch.Area([(0, -16), (60, -16), (60, -8), (0, -8)], "stock"),
                sketch.Area([(0, -8), (60, -8), (60, 0), (0, 0)], "cut"),
                sketch.Line([(0, -8), (60, -8)], "wall", (), True),
                sketch.Text((30, -12), tr("pass")),
                sketch.Line(back, "path", ("RETURN_PATH",), True),
                sketch.Line([(-4, 8), (64, 8)], "axis"),
                sketch.Text((30, 14), tr("On: back along the path") if on else tr("Off: back over the top"))]

    @staticmethod
    def sketch_free(on):
        # section across the wall of a closed path: solid material beyond Stock in XY takes smaller depth steps
        steps = [-8] if on else [-4, -8, -12]
        elements = [sketch.Area([(-20, -24), (34, -24), (34, -16), (-20, -16)], "stock"),
                    sketch.Area([(-20, -16), (0, -16), (0, 0), (-20, 0)], "stock"),
                    sketch.Area([(0, -16), (14, -16), (14, 0), (0, 0)], "cut", ("FREE",))]
        if not on:
            elements.append(sketch.Area([(14, -16), (34, -16), (34, 0), (14, 0)], "stock"))
        elements += [sketch.Line([(0, z), (14, z)], "path") for z in steps]
        elements += [sketch.Line([(0, 0), (0, -16), (14, -16)], "wall"),
                     sketch.Text((24, -8), tr("solid") if not on else tr("free")),
                     sketch.Text((7, 6), tr("On: full depth steps") if on else tr("Off: smaller steps"))]
        return elements

    @staticmethod
    def sketch_path_example():
        # the default path: G1 X0 Y0, G1 X40 Y0, G3 X50 Y10 I0 J10, G1 X50 Y30
        return [sketch.Line([(0, 0), (40, 0)], "edge", (), True),
                sketch.Line(sketch.arc(40, 10, 10, -90, 0), "edge", (), True),
                sketch.Line([(50, 10), (50, 30)], "edge", (), True),
                sketch.Point((0, 0), ("PATH",)), sketch.Text((0, -6), "X0 Y0"),
                sketch.Point((40, 0), ("PATH",)), sketch.Text((40, -6), "X40 Y0"),
                sketch.Point((50, 10), ("PATH",)), sketch.Text((62, 10), "X50 Y10"),
                sketch.Point((50, 30), ("PATH",)), sketch.Text((62, 30), "X50 Y30"),
                sketch.Text((20, 4), "G1"), sketch.Text((43, 7), "G3"), sketch.Text((46, 20), "G1"),
                sketch.Text((0, 6), tr("Start"))]

    @staticmethod
    def sketch_path_arc():
        # an arc from Start around the center at I J (relative to Start): G2 clockwise, G3 counterclockwise
        center_x, center_y = 20, 10
        r = math.hypot(center_x, center_y)
        start_deg = math.degrees(math.atan2(-center_y, -center_x))

        def at(angle_deg, distance):
            a = math.radians(angle_deg)
            return center_x + distance * math.cos(a), center_y + distance * math.sin(a)

        return [sketch.Line(sketch.arc(center_x, center_y, r, start_deg, start_deg + 100), "edge", (), True),
                sketch.Line(sketch.arc(center_x, center_y, r, start_deg, start_deg - 100), "edge", (), True),
                sketch.Text(at(start_deg + 50, r + 6), "G3"), sketch.Text(at(start_deg - 50, r + 6), "G2"),
                sketch.Dim((0, 0), (center_x, 0), ("PATH",)), sketch.Text((center_x / 2, 3), "I"),
                sketch.Dim((center_x, 0), (center_x, center_y), ("PATH",)), sketch.Text((center_x + 3, center_y / 2), "J"),
                sketch.Point((0, 0), ("PATH",)), sketch.Text((-6, -4), tr("Start")),
                sketch.Point((center_x, center_y)), sketch.Text((center_x, center_y + 5), tr("Center"))]

    def movable(self):
        return True

    def path(self):
        return Path.parse(str(self.params["PATH"][1]))

    def side(self):
        # +1: the material and the tool are on the left of the path, -1: on the right
        return -1 if self.value("RIGHT") else 1

    def reverse(self):
        # the tool runs the other way along the same wall: the path from its end to its start, and the material, which
        # stays where it is, on its other side. Raises PathError if the path can't be read
        self.params["PATH"][1] = self.path().reversed().text()
        self.params["RIGHT"][1] = 0 if self.value("RIGHT") else 1

    ############################### program file

    def create_gcode(self):
        # the cycle in the job (as comments) and on the clipboard as text: its parameters and the path
        header = " ".join([self.code] + [f"{key}={value[1]}" for key, value in self.params.items() if key != "PATH"])
        return "\n".join([header] + [f"{PATH_PREFIX} {line}" for line in str(self.params["PATH"][1]).splitlines()])

    def write_toolpath(self, path, tool):
        lines = self.profile_lines(tool)
        data = ToolData(tool)
        feeds = {"TRAVEL": TRAVEL_FEED, "ROUGH": data.feed, "CORNER": data.feed / 1.5,
                 "FINISH": data.feed_finish, "PLUNGE": data.feed_plunge}
        z_save = max(self.SAFE_DISTANCE_Z, self.value("Z") + self.value("STOCK_Z") + self.SAFE_DISTANCE_Z)
        path.start(tool, data.rpm, z_save)
        feed = TRAVEL_FEED
        for line in lines:
            command, *words = line.split()
            if command == "Mill_Profile_Feed":
                feed = feeds[words[0].split("=", 1)[1]]
                continue
            values = {word[0]: float(word[1:]) for word in words}
            if command == "G1":
                path.line(values.get("X"), values.get("Y"), values.get("Z"), f=feed)
            else:
                path.arc(command == "G3", values["X"], values["Y"], values["I"], values["J"], values.get("Z"), f=feed)
        path.stop_spindle()

    ############################### toolpath

    def profile_lines(self, tool):
        """
        The moves for the machine, the same passes as Mill_Line: for each depth from the top, side steps from the
        outside to the Finishing Allowance, then the finishing passes at the wall at Z. Each pass plunges beside the
        start of the path (beyond the part cut before) and follows the offset path. Then it leaves sideways and retracts to the
        approach height, or with Return along Path goes back along the path just above the floor it has cut.
        A closed path has its own passes, see Backend/closedProfile.py.
        """
        path = self.path()
        r_tool = tool.values["diameter"] / 2
        distance = r_tool + self.value("OFFSET") # from the path to the tool center
        z0 = self.value("Z")
        stock_z = self.value("STOCK_Z")
        stock_xy = self.value("STOCK_XY")
        values = {key: self.value(key) for key in ("FINISH_ALLOWANCE", "FINISH_PASSES", "STOCK_Z")}
        allowance = finish_allowance(values, tool.values["cutting_area"])
        finishing = finish_offsets(values) # side steps of the finishing passes
        if r_tool <= 0 or tool.values["step_z"] <= 0 or tool.values["cutting_area"] <= 0:
            raise PathError(tr("T{number} needs a diameter, Step Z and cutting cross-section above 0.").format(number=tool.number))

        z_save = max(self.SAFE_DISTANCE_Z, z0 + stock_z + self.SAFE_DISTANCE_Z)
        if path.closed():
            return closed_toolpath(path, self.side(), distance, z0, stock_z, stock_xy, bool(self.value("FREE")), tool,
                                   z_save, CLEARANCE_Z, allowance, len(finishing))

        undercut = bool(self.value("UNDERCUT"))
        if undercut:
            path = beyond_ends(path, r_tool + SAFE_DISTANCE_XY)
        passes_z, step_z, passes_xy, step_xy = self.steps(tool, allowance)

        side = self.side()
        offsets = {} # side step: path of the tool center
        lines = []

        def offset(step, purpose = None):
            # path of the tool center step further away from the wall. purpose: what it is for, if it isn't a pass
            if step not in offsets:
                try:
                    offsets[step] = path.offset(side * (distance + step))
                except PathError as error:
                    if purpose == "return":
                        raise PathError(tr("Return along Path: {error} Switch it off to return at the approach "
                                           "height.").format(error=error.text), error.line, "RETURN_PATH")
                    if purpose == "lead":
                        raise PathError(tr("There is no room for the tool to go down beside the material: the path "
                                           "{distance} away from it doesn't fit ({error}) Reduce Stock in XY.").format(
                            distance=f"{distance + step:g}", error=error.text), error.line, "STOCK_XY")
                    raise
            return offsets[step]

        # the inside corners between lines, per roughing pass from the outside: arcs instead of running straight into them
        corners = {} # side step: corners
        outer = allowance + (passes_xy - 1) * step_xy
        before = []
        for j in range(passes_xy):
            step = allowance + (passes_xy - 1 - j) * step_xy
            corners[step] = cornerArcs.find_corners(
                offset(step), path, side, distance + step,
                lambda half: outer - step + cornerArcs.first_radius(half, step_xy))
            cornerArcs.join_corners(corners[step], before, step_xy,
                                    (lambda half: cornerArcs.first_radius(half, step_xy)) if j == 0 else lambda half: 0.0)
            before = corners[step]
        for corner in before:
            corner.end = 0.0 # the last roughing pass clears the corners

        def way_back(step, feed):
            # the return path, around the material a roughing pass has left in the corners
            back = offset(step + RETURN_OFFSET_XY, "return")
            if feed != "ROUGH":
                return back
            turns = cornerArcs.find_corners(back, path, side, distance + step + RETURN_OFFSET_XY,
                                            lambda half: outer - step + cornerArcs.first_radius(half, step_xy))
            for turn in turns:
                same = [corner.end for corner in corners[step] if corner.matches(turn, RETURN_OFFSET_XY)]
                turn.radius = min(max(max(same, default=0.0) - RETURN_OFFSET_XY, 0.0), turn.limit)
            return cornerArcs.rounded(back, turns)

        def point(p):
            return f"G1 X{number(p[0])} Y{number(p[1])}"

        return_path = bool(self.value("RETURN_PATH")) and not undercut # it could touch the material above
        passes = [(allowance + (passes_xy - 1 - j) * step_xy, step_xy + SAFE_DISTANCE_XY,
                   z0 + (passes_z - 1 - i) * step_z, "ROUGH")
                  for i in range(passes_z) for j in range(passes_xy)] # (side step, lead, depth, feed)
        previous = allowance # the tool goes down beside the pass before
        for step in finishing:
            passes.append((step, previous - step + SAFE_DISTANCE_XY, z0, "FINISH"))
            previous = step
        lines.append("Mill_Profile_Feed TYPE=TRAVEL")
        previous_z = None # depth of the previous pass if the tool stayed down after it, None if it is at z_save
        for index, (step, lead, z, feed) in enumerate(passes):
            last = index == len(passes) - 1
            tool_path = offset(step)
            # the tool goes down and leaves beside the start and the end of the pass, beyond the part already cut at
            # this depth (or the material). On the offset path, so it is also clear of the walls at a corner
            lead_path = offset(step + lead, "lead")
            if previous_z != z:
                # after Return along Path at the same depth the tool is already beside the start, over the floor it
                # cut. For a new depth it has to go down beyond the material, not into it
                lines.append(point(lead_path.start))
            if previous_z is None:
                lines.append(f"G1 Z{number(min(z_save, z + step_z + CLEARANCE_Z))}")
            lines.extend([f"Mill_Profile_Feed TYPE={feed}",
                          f"G1 Z{number(z)}",
                          point(tool_path.start)])
            if feed == "ROUGH":
                lines.extend(cornerArcs.gcode(cornerArcs.moves(tool_path, corners[step], step_xy, r_tool)))
            else:
                lines.extend(segment.gcode() for segment in tool_path.segments)
            if return_path and not last:
                lines.extend(["Mill_Profile_Feed TYPE=TRAVEL", f"G1 Z{number(z + RETURN_LIFT_Z)}"])
                back = way_back(step, feed).reversed()
                lines.append(point(back.start))
                lines.extend(segment.gcode() for segment in back.segments)
                previous_z = z
            else:
                lines.extend([point(lead_path.end),
                              "Mill_Profile_Feed TYPE=TRAVEL",
                              f"G1 Z{number(z_save)}"])
                previous_z = None
        return lines

    def steps(self, tool, allowance):
        # (number of depth steps, their height, number of side steps, their width) of the roughing of an open path
        stock_z = self.value("STOCK_Z")
        # under other material all at once: higher up the cutter would cut into that
        passes_z = 1 if self.value("UNDERCUT") else math.ceil(stock_z / tool.values["step_z"])
        step_z = stock_z / passes_z
        step_xy = min(tool.values["cutting_area"] / min(step_z, stock_z), tool.values["diameter"] / 2 * 1.5)
        passes_xy = max(math.ceil((self.value("STOCK_XY") - allowance) / step_xy), 1)
        return passes_z, step_z, passes_xy, (self.value("STOCK_XY") - allowance) / passes_xy

    def center_lines(self, tool):
        # points of the way of the tool center along each side step of an Undercut, the finished wall first
        values = {key: self.value(key) for key in ("FINISH_ALLOWANCE", "FINISH_PASSES", "STOCK_Z")}
        allowance = finish_allowance(values, tool.values["cutting_area"])
        _, _, passes, step = self.steps(tool, allowance)
        r_tool = tool.values["diameter"] / 2
        path = beyond_ends(self.path(), r_tool + SAFE_DISTANCE_XY)
        distance = r_tool + self.value("OFFSET")
        return [path.offset(self.side() * (distance + side)).points()
                for side in (0.0, *(allowance + k * step for k in range(passes)))]

    def undercut_errors(self, tool):
        if not self.value("UNDERCUT"):
            return []
        if self.path().closed():
            return [CycleError(tr("Undercut needs an open path, the cutter goes down beyond its ends."), "UNDERCUT")]
        if tool is not None and not tool.undercuts():
            return [CycleError(tr("Undercut needs a cutter with a neck: T{number} has a Shank Diameter that isn't smaller "
                                  "than its Diameter.").format(number=tool.number), "UNDERCUT")]
        return []

    def errors(self, tool):
        errors = self.stock_z_errors(tool)
        if self.value("STOCK_XY") < 0.1:
            errors.append(CycleError(tr("Stock in XY ({value}) must be at least 0.1.").format(value=f"{self.value('STOCK_XY'):g}"), "STOCK_XY"))
        errors += self.finish_errors(tool)
        try:
            self.path()
        except PathError as error:
            errors.append(CycleError(error.text, "PATH"))
            return errors
        errors += self.undercut_errors(tool)
        if tool is None:
            return errors # all_errors() says that the tool is missing
        r_tool = tool.values["diameter"] / 2
        if r_tool + self.value("OFFSET") < 0:
            errors.append(CycleError(tr("Offset ({offset}) must be at least minus the tool radius (-{radius}).").format(
                offset=f"{self.value('OFFSET'):g}", radius=f"{r_tool:g}"), "OFFSET"))
        elif not errors:
            try:
                self.profile_lines(tool)
            except PathError as error:
                errors.append(CycleError(error.text, error.key or "OFFSET"))
        return errors

    ############################### shift and rotate

    def transform_path(self, function, vector_function):
        try:
            path = self.path()
        except PathError:
            return # unreadable path, leave it as it was typed
        self.params["PATH"][1] = path.transformed(function, vector_function).text()

    def transform(self, point, rotation, mirrored):
        # a copy of a pattern. A mirror turns left into right: the mirrored path runs backwards, so the material stays
        # on the same side of it
        path = self.path()
        self.params["PATH"][1] = placed_path(path, point, mirrored).text()

    def handle_points(self):
        # the corners of the path: its start and the end of each segment
        try:
            return [tuple(float(value) for value in point) for point in self.path().vertices()]
        except PathError:
            return [] # unreadable path, it is edited as text

    def drag_state(self):
        return {"PATH": self.params["PATH"][1]}

    def drag_handle(self, state, index, x, y, whole):
        # a corner moved: the segments on both sides follow, arcs keep their angle. Whole: the path moves
        path = Path.parse(str(state["PATH"]))
        if whole:
            offset = np.array([x, y]) - path.vertices()[index]
            path = path.transformed(lambda p: p + offset, lambda v: v)
        else:
            path = path.with_vertex(index, (x, y))
        self.params["PATH"][1] = path.text()

    def shift(self, shift_x, shift_y, shift_z):
        self.params["Z"][1] += shift_z
        self.transform_path(lambda p: p + np.array([shift_x, shift_y]), lambda v: v)

    def rotation_center(self):
        try:
            return self.path().start
        except PathError:
            return np.zeros(2) # an unreadable path isn't turned

    def rotate(self, angle_deg, center):
        r = self.helper.create_rot_matrix(angle_deg)
        self.transform_path(lambda p: center + r.dot(p - center), lambda v: r.dot(v))

    ############################### visualization

    def band(self, tool_radius):
        # polygons of the area that gets removed: from the wall (Offset from the path) Stock in XY wide.
        # Open paths also lose the material the tool reaches beyond the start and the end of the path
        path = self.path()
        side = self.side()
        wall_distance = self.value("OFFSET")
        far_distance = wall_distance + self.value("STOCK_XY")
        if path.closed():
            if not self.value("FREE"):
                far_distance = wall_distance + max(self.value("STOCK_XY"), 2 * tool_radius) # at least a slot
            return closed_polygons(path, side * wall_distance) + closed_polygons(path, side * far_distance)
        wall = path.offset(side * wall_distance)
        try:
            far = path.offset(side * far_distance)
        except PathError:
            far = None # the material side is narrower than Stock in XY
        if far is None:
            return []
        t_start = path.segments[0].tangent_start()
        t_end = path.segments[-1].tangent_end()
        m_start = side * left_normal(t_start)
        m_end = side * left_normal(t_end)
        center_end = path.end + m_end * (tool_radius + wall_distance) # tool center at the end of the finishing pass
        center_start = path.start + m_start * (tool_radius + wall_distance)
        return [np.vstack([wall.points(),
                           quarter(center_end, -m_end, t_end, tool_radius),
                           [far.end + t_end * tool_radius],
                           far.points()[::-1],
                           [far.start - t_start * tool_radius],
                           quarter(center_start, -t_start, -m_start, tool_radius)])]

    def cut_shape(self, tool_radius):
        try:
            polygons = self.band(tool_radius)
        except PathError:
            return None
        return Polygons(polygons) if polygons else None

    def undercut(self, tool):
        # for the 3D view: (center lines, ((height, radius) at the tip and at the top of the cutter)), None for a normal cut
        if not self.value("UNDERCUT") or tool is None or self.path().closed():
            return None
        r, length = tool.values["diameter"] / 2, tool.values["cutter_length"]
        return self.center_lines(tool), ((0.0, r), (length, max(r - length * tool.taper(), 0.01)))

    def paint_icon(self, painter):
        # a band along a path of lines and an arc
        path = QPainterPath()
        path.moveTo(3, 14)
        path.lineTo(3, 9)
        path.arcTo(3, 3, 12, 12, 180, -90)
        path.lineTo(14, 3)
        cycleIcon.stroke(painter, self.color, 4.5)
        painter.drawPath(path)
        painter.setPen(cycleIcon.pen(cycleIcon.WALL, 1))
        painter.drawPath(path)

    def paint_xy(self, scene, tool_radius, highlight = False):
        try:
            path = self.path()
        except PathError:
            return
        shape = self.cut_shape(tool_radius)
        if shape is not None:
            paint_polygons(scene, shape.outline(), QColor(*self.color, self.helper.set_transparency(highlight)))

        line = QPainterPath()
        points = path.points()
        line.moveTo(points[0][0], -points[0][1])
        for x, y in points[1:]:
            line.lineTo(x, -y)
        # arrow at the end, in the direction of the path
        direction = path.segments[-1].tangent_end()
        normal = left_normal(direction)
        for wing in (normal, -normal):
            tip = path.end - 2 * direction + wing
            line.moveTo(path.end[0], -path.end[1])
            line.lineTo(tip[0], -tip[1])
        pen = QPen(QColor(255, 0, 0)) # red line
        pen.setCosmetic(True)
        pen.setWidth(2)
        scene.addPath(line, pen)

    def paint_xz(self, scene, tool_radius, highlight = False):
        shape = None
        try:
            shape = self.cut_shape(tool_radius)
        except (PathError, ValueError):
            pass
        if shape is None:
            return
        x_min, _, x_max, _ = shape.bounds()
        pen = QPen(Qt.black)
        pen.setCosmetic(True)
        brush = QBrush(QColor(*self.color, self.helper.set_transparency(highlight)))
        scene.addRect(x_min, -self.value("Z") - self.value("STOCK_Z"), x_max - x_min, self.value("STOCK_Z"), pen, brush)


def placed_path(path, point, mirrored):
    # the path of a copy of a pattern, see Cycle.transform()
    origin = np.array(point(0.0, 0.0))
    path = path.transformed(lambda p: np.array(point(*p)), lambda v: np.array(point(*v)) - origin)
    if mirrored:
        path = Path([Segment(s.start, s.end, s.center, not s.ccw, s.line) for s in path.segments]).reversed()
    return path


def paint_polygons(scene, polygons, color):
    # an area in the XY view, a polygon inside another one is a hole
    area = QPainterPath()
    for polygon in polygons:
        area.moveTo(polygon[0][0], -polygon[0][1])
        for x, y in polygon[1:]:
            area.lineTo(x, -y)
        area.closeSubpath()
    area.setFillRule(Qt.OddEvenFill)
    border = QPen(Qt.black)
    border.setCosmetic(True)
    scene.addPath(area, border, QBrush(color))


def quarter(center, start_direction, end_direction, radius):
    # points of the quarter circle around center from start_direction to end_direction (both unit vectors)
    start = np.arctan2(start_direction[1], start_direction[0])
    if cross(start_direction, end_direction) >= 0:
        return arc(center, radius, start, start + np.pi / 2)
    return arc(center, radius, start - np.pi / 2, start)[::-1]
