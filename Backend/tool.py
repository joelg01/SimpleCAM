class Tool:
    """
    One tool of the tool library. The fields match the parameters of the Klipper macro Tool
    (Macros/CNC_Mill/Tool.cfg), RPM and feed are calculated by the macro on the machine.
    """
    # key: (parameter of the Tool macro, display label, type, default)
    # the order is the input order on the tools page and in the macro
    fields = {
        "diameter": ("DIAMETER", "Diameter", float, 6.0),
        "length": ("LENGTH", "Length", float, 70.0),
        "cutter_length": ("CUTTER_LENGTH", "Cutter Length", float, 15.0),
        "tooth_count": ("TOOTH_COUNT", "Tooth Count", int, 2),
        "feed_per_tooth": ("FEED_PER_TOOTH", "Feed per Tooth", float, 0.03),
        "cutting_speed": ("CUTTING_SPEED", "Cutting Speed", int, 150),
        "cutting_area": ("CUTTING_CROSSSECTION", "Cutting Cross-Section", float, 1.0),
        "step_z": ("STEP_Z", "Step Z", float, 1.0),
    }

    # shown in the hint bar of the tools page while an input has the focus
    hints = {
        "name": "Name: only for you in the CAM, e.g. \"6 mm 3 flute end mill\". The machine doesn't store it.",
        "diameter": "Diameter of the cutter in mm. The cycles offset the toolpath by the radius.",
        "length": "Length: tool length relative to the reference (length 0), e.g. the stick-out from the "
                  "spindle nose. A longer tool has a larger value. M6 applies it as SET_GCODE_OFFSET Z.",
        "cutter_length": "Cutter Length: usable length of the cutting edges. A cycle that cuts deeper aborts with an error.",
        "tooth_count": "Tooth Count: number of flutes, used for the feed (RPM * feed per tooth * tooth count).",
        "feed_per_tooth": "Feed per Tooth in mm, from the cutting data of the tool and material.",
        "cutting_speed": "Cutting Speed in m/min, gives the RPM. The spindle is limited to 3500 - 25000 RPM.",
        "cutting_area": "Cutting Cross-Section in mm²: maximum engaged area (depth * width), "
                        "the cycles use it to limit the stepover (area / depth) and the depth of full-width cuts like slots.",
        "step_z": "Step Z: maximum depth per pass in mm.",
    }

    def __init__(self, number = 1, name = ""):
        self.number = number
        self.name = name # only in the CAM, the machine doesn't store it
        self.values = {key: field[3] for key, field in self.fields.items()}

    def set_value(self, key, value):
        self.values[key] = self.fields[key][2](value)

    def label(self):
        if self.name:
            return f"T{self.number}: {self.name}"
        return f"T{self.number}"

    def speed_and_feed(self):
        # same calculation as the Tool macro: (rpm, feed, finishing feed)
        d = self.values["diameter"]
        if d <= 0:
            return 0, 0, 0
        rpm = int(self.values["cutting_speed"] * 1000 / 3.14159265 / d)
        rpm = min(25000, max(rpm, 3500))
        z = self.values["tooth_count"]
        return rpm, int(rpm * self.values["feed_per_tooth"] * z), int(rpm * 0.02 * z)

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
        return tool

    @classmethod
    def from_machine(cls, number, data):
        # entry of tool_table in the save_variables file of the machine, it stores the radius
        tool = cls(int(number))
        if "radius" in data:
            tool.set_value("diameter", float(data["radius"]) * 2)
        for key in cls.fields:
            if key in data:
                tool.set_value(key, data[key])
        return tool

    ############################### Tool library file (JSON)

    def to_dict(self):
        return {"number": self.number, "name": self.name, **self.values}

    @classmethod
    def from_dict(cls, data):
        tool = cls(int(data["number"]), data.get("name", ""))
        for key in cls.fields:
            if key in data:
                tool.set_value(key, data[key])
        return tool
