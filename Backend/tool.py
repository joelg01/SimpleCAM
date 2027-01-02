import math

from Backend.i18n import tr
from Backend.machineLimits import DEFAULT_LIMITS


class Tool:
    """
    The complete data of a tool as the machine gets it: the cutter, its length in the holder and the cutting data for
    one material (Backend/toolLibrary.py puts it together). The fields match the parameters of the Klipper macro Tool
    (Macros/CNC_Mill/Tool.cfg). speed_and_feed() calculates RPM and feeds for the moves, the same way as the macro
    but with the spindle range of the machine data (limits).
    """
    # key: (parameter of the Tool macro, display label, type, default)
    # the order is the input order on the tools page and in the macro
    fields = {
        "diameter": ("DIAMETER", tr("Diameter"), float, 6.0),
        "length": ("LENGTH", tr("Length"), float, 70.0),
        "cutter_length": ("CUTTER_LENGTH", tr("Cutter Length"), float, 15.0),
        "tooth_count": ("TOOTH_COUNT", tr("Tooth Count"), int, 2),
        "feed_per_tooth": ("FEED_PER_TOOTH", tr("Feed per Tooth"), float, 0.03),
        "cutting_speed": ("CUTTING_SPEED", tr("Cutting Speed"), int, 150),
        "cutting_area": ("CUTTING_CROSSSECTION", tr("Cutting Cross-Section"), float, 1.0),
        "step_z": ("STEP_Z", tr("Step Z"), float, 1.0),
        # added later, at the end so the older parameters keep their order in the Mainsail macro dialog
        "feed_per_tooth_finish": ("FEED_PER_TOOTH_FINISH", tr("Finishing Feed per Tooth"), float, 0.02),
        "feed_per_tooth_plunge": ("FEED_PER_TOOTH_PLUNGE", tr("Plunge Feed per Tooth"), float, 0.0075),
    }
    # the macro's values when a line or the machine doesn't have the parameter (before it existed)
    FINISH_DEFAULT = 0.02 # per tooth
    PLUNGE_FACTOR = 0.25 # of the feed per tooth
    GEOMETRY = ("diameter", "cutter_length", "tooth_count") # from the cutter
    CUTTING = ("cutting_speed", "feed_per_tooth", "feed_per_tooth_finish", "feed_per_tooth_plunge", "cutting_area",
               "step_z") # from the cutting data of the cutter in a material

    # shown in the hint bar of the tools page while an input has the focus
    hints = {
        "diameter": tr("Diameter of the cutter in mm. The cycles offset the toolpath by the radius."),
        "length": tr("Length: tool length relative to the reference (length 0), e.g. the stick-out from the "
                  "spindle nose. A longer tool has a larger value. M6 applies it as SET_GCODE_OFFSET Z."),
        "cutter_length": tr("Cutter Length: usable length of the cutting edges. A cycle that cuts deeper aborts with an error."),
        "tooth_count": tr("Tooth Count: number of flutes, used for the feed (RPM * feed per tooth * tooth count)."),
        "feed_per_tooth": tr("Feed per Tooth in mm, from the cutting data of the tool and material."),
        "cutting_speed": tr("Cutting Speed in m/min, gives the RPM, within the range of the spindle in the machine data (Settings)."),
        "cutting_area": tr("Cutting Cross-Section in mm²: maximum engaged area (depth * width), "
                        "the cycles use it to limit the stepover (area / depth) and the depth of full-width cuts like slots."),
        "step_z": tr("Step Z: maximum depth per pass in mm."),
        "corner_radius": tr("Corner Radius in mm: rounding of the cutting edge at the tip. **0 for a flat end mill, "
                         "half the diameter for a ball end mill.** It leaves a fillet of that radius between wall "
                         "and floor. Only in the CAM, the machine doesn't use it."),
        "shank_diameter": tr("Shank Diameter in mm: the part of the cutter above the cutter length, clamped in the "
                          "collet. The same as the diameter unless you change it (smaller for a necked cutter, "
                          "larger for a small cutter on a 3 or 6 mm shank). For the drawing and the collision check "
                          "of the simulation, the machine doesn't use it."),
        "flank_angle": tr("Flank Angle in degrees, between the face at the tip and the side of the cutter: **90 for a normal "
                       "cutter, e.g. 60 for a dovetail cutter**, which is widest at the tip (its diameter). A cutter for "
                       "undercuts (dovetail, T-slot, slitting cutter) also needs its thinner neck as the Shank Diameter and "
                       "the height of its cutting edges as the Cutter Length. Only in the CAM, the machine doesn't use it."),
        "feed_per_tooth_finish": tr("Finishing Feed per Tooth in mm, for the finishing passes (the last pass along a "
                                 "finished wall or floor). Usually smaller than the feed per tooth."),
        "feed_per_tooth_plunge": tr("Plunge Feed per Tooth in mm, for moves down into the material: helix entries of the "
                                 "pockets, the ramp of a closed profile, drilling and the plunge of a slot."),
    }

    def __init__(self, number = 1, name = ""):
        self.number = number
        self.name = name # only in the CAM, the machine doesn't store it
        self.material = "" # the material of the cutting data, for the comment in a program
        self.shank_diameter = None # of the cutter above the cutting part, only for the drawing (None: the diameter)
        self.flank_angle = 90.0 # between the tip face and the side of the cutter, less than 90: a dovetail cutter; CAM only
        self.corner_radius = 0.0 # of the cutting edge at the tip, at most the radius (ball end mill); CAM only
        self.limits = DEFAULT_LIMITS # MachineLimits, the library sets those of the machine model
        self.values = {key: field[3] for key, field in self.fields.items()}

    def set_value(self, key, value):
        self.values[key] = self.fields[key][2](value)

    def neck(self):
        # radius of the shank above the cutting part
        return (self.shank_diameter or self.values["diameter"]) / 2

    def taper(self):
        # how much smaller the radius of the cutting part gets per mm of height, 0 for a cylinder
        return flank_taper(self.flank_angle)

    def undercuts(self):
        # whether it can mill under other material: a slitting, T-slot or dovetail cutter
        return self.neck() < self.values["diameter"] / 2 - 1e-6

    def label(self):
        if self.name:
            return f"T{self.number}: {self.name}"
        return f"T{self.number}"

    def speed_and_feed(self):
        return speed_and_feed(self.values, self.limits)

    ############################### G-code for the machine

    def create_gcode(self):
        gcode = f"Tool TOOL_NUMBER={self.number}"
        for key, field in self.fields.items():
            text = str(round(self.values[key], 6)) # :g would round to 6 significant digits
            gcode += f" {field[0]}={text.removesuffix('.0')}"
        return gcode

    @classmethod
    def from_gcode(cls, line, name = ""):
        # line like "Tool TOOL_NUMBER=1 DIAMETER=6 ...", parameters that are missing keep the default
        params = {}
        for part in line.split()[1:]:
            if "=" in part:
                key, value = part.split("=", 1)
                params[key.upper()] = value
        tool = cls(int(float(params.get("TOOL_NUMBER", 1))), name)
        for key, field in cls.fields.items():
            if field[0] in params:
                tool.set_value(key, float(params[field[0]]))
        tool.default_feeds({field[0] for field in cls.fields.values()} & set(params), "FEED_PER_TOOTH_FINISH",
                           "FEED_PER_TOOTH_PLUNGE")
        return tool

    def default_feeds(self, given, finish, plunge):
        # data from before the finishing and plunge feed existed: the values the macro used then
        if finish not in given:
            self.values["feed_per_tooth_finish"] = self.FINISH_DEFAULT
        if plunge not in given:
            self.values["feed_per_tooth_plunge"] = round(self.values["feed_per_tooth"] * self.PLUNGE_FACTOR, 6)

    @classmethod
    def from_machine(cls, number, data):
        # entry of tool_table in the save_variables file of the machine, it stores the radius
        tool = cls(int(number))
        if "radius" in data:
            tool.set_value("diameter", float(data["radius"]) * 2)
        for key in cls.fields:
            if key in data:
                tool.set_value(key, data[key])
        tool.default_feeds(set(data), "feed_per_tooth_finish", "feed_per_tooth_plunge")
        return tool

    ############################### Tool library file before the material database (version 1)

    @classmethod
    def from_dict(cls, data):
        # a tool of the old tools.json, it had the cutting data itself
        tool = cls(int(data["number"]), data.get("name", ""))
        for key in cls.fields:
            if key in data:
                tool.set_value(key, data[key])
        tool.default_feeds(set(data), "feed_per_tooth_finish", "feed_per_tooth_plunge")
        return tool


def flank_taper(angle):
    return 0.0 if angle >= 90 else 1 / math.tan(math.radians(angle))


def speed_and_feed(values, limits = DEFAULT_LIMITS):
    # same calculation as the Tool macro, within the spindle range of the MachineLimits: (rpm, feed, finishing feed, plunge feed) from the values of Tool.fields
    d = values["diameter"]
    if d <= 0:
        return 0, 0, 0, 0
    rpm = int(values["cutting_speed"] * 1000 / 3.14159265 / d)
    rpm = limits.rpm(rpm)
    z = values["tooth_count"]
    return (rpm, int(rpm * values["feed_per_tooth"] * z), int(rpm * values["feed_per_tooth_finish"] * z),
            int(rpm * values["feed_per_tooth_plunge"] * z))
