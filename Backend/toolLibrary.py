import ast
import configparser
import json
import os
import re
import shutil

from Backend.i18n import tr
from Backend.machineLimits import DEFAULT_LIMITS
from Backend.safeFile import move_aside, write_text
from Backend.tool import Tool, speed_and_feed

DEFAULT_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "../Tools/tools.json"))
VERSION = 2
MIGRATED_MATERIAL = "Standard" # the material of the cutting data the tools had before the material database


class Cutter:
    """A cutter type of the catalog: its geometry. Several tools (holders) can use the same cutter."""
    fields = {key: Tool.fields[key] for key in Tool.GEOMETRY}

    def __init__(self, id, name = ""):
        self.id = id
        self.name = name
        self.comment = ""
        self.values = {key: field[3] for key, field in self.fields.items()}
        self.shank_diameter = None # None: the same as the diameter (and it follows it)
        self.corner_radius = 0.0 # at the tip, CAM only
        self.flank_angle = 90.0 # less for a dovetail cutter, CAM only

    def label(self):
        if self.name:
            return self.name
        return tr("D{diameter} {count}-flute").format(diameter=f"{self.values['diameter']:g}",
                                                      count=self.values['tooth_count'])

    def shank(self):
        return self.values["diameter"] if self.shank_diameter is None else self.shank_diameter

    # the geometry as the pages show it: key, label (the machine's values, then the ones only the CAM uses)
    ROWS = [(key, field[1]) for key, field in fields.items()] + [("corner_radius", tr("Corner Radius")),
                                                                  ("shank_diameter", tr("Shank Diameter")),
                                                                  ("flank_angle", tr("Flank Angle"))]

    def value(self, key):
        # a value of ROWS
        if key == "corner_radius":
            return self.corner_radius
        if key == "shank_diameter":
            return self.shank()
        if key == "flank_angle":
            return self.flank_angle
        return self.values[key]

    def set_geometry(self, key, value):
        # a value of ROWS from an input; False if it is invalid: not taken (a tooth count that isn't a whole number
        # of at least 1, a diameter of 0, ...), or taken but not usable as it is (a corner radius above the radius)
        if key == "tooth_count":
            if value < 1 or abs(value - round(value)) > 1e-9:
                return False
            self.values[key] = round(value)
        elif value < 0 or (value == 0 and key in ("diameter", "shank_diameter")):
            return False
        elif key == "flank_angle":
            if not 10 <= value <= 90:
                return False
            self.flank_angle = float(value)
        elif key == "corner_radius":
            self.corner_radius = float(value)
        elif key == "shank_diameter":
            self.set_shank(value)
        else:
            self.values[key] = self.fields[key][2](value)
        return self.corner_valid() or key != "corner_radius"

    def corner_valid(self):
        return self.corner_radius <= self.values["diameter"] / 2 + 1e-9

    def corner(self):
        # the corner radius as it can be: at most the radius
        return min(max(self.corner_radius, 0.0), self.values["diameter"] / 2)

    def set_shank(self, value):
        # the diameter's value means "the same as the diameter", so it keeps following it
        self.shank_diameter = None if abs(value - self.values["diameter"]) < 1e-9 else float(value)

    def to_dict(self):
        data = {"id": self.id, "name": self.name, "comment": self.comment, **self.values}
        if self.shank_diameter is not None:
            data["shank_diameter"] = self.shank_diameter
        if self.corner_radius:
            data["corner_radius"] = self.corner_radius
        if self.flank_angle != 90:
            data["flank_angle"] = self.flank_angle
        return data

    @classmethod
    def from_dict(cls, data):
        cutter = cls(int(data["id"]), data.get("name", ""))
        cutter.comment = data.get("comment", "")
        for key, field in cls.fields.items():
            if key in data:
                cutter.values[key] = field[2](data[key])
        if data.get("shank_diameter") is not None:
            cutter.shank_diameter = float(data["shank_diameter"])
        cutter.corner_radius = float(data.get("corner_radius", 0.0))
        cutter.flank_angle = float(data.get("flank_angle", 90.0))
        return cutter


class Material:
    """A material to cut. Programs refer to it by its name, so names are unique."""
    def __init__(self, name, comment = ""):
        self.name = name
        self.comment = comment

    def to_dict(self):
        return {"name": self.name, "comment": self.comment}


class CuttingData:
    """The feeds and speeds of one cutter in one material, with a comment."""
    fields = {key: Tool.fields[key] for key in Tool.CUTTING}

    def __init__(self, cutter_id, material):
        self.cutter = cutter_id
        self.material = material # name
        self.comment = ""
        self.values = {key: field[3] for key, field in self.fields.items()}

    def to_dict(self):
        return {"cutter": self.cutter, "material": self.material, "comment": self.comment, **self.values}

    @classmethod
    def from_dict(cls, data):
        entry = cls(int(data["cutter"]), data["material"])
        entry.comment = data.get("comment", "")
        for key, field in cls.fields.items():
            if key in data:
                entry.values[key] = field[2](data[key])
        return entry


class LibraryTool:
    """
    A tool of the machine: its number, a cutter of the catalog and the length in its holder. It is named after its
    cutter.
    """
    def __init__(self, number, cutter_id = None):
        self.number = number
        self.cutter = cutter_id # None: no cutter chosen yet
        self.length = Tool.fields["length"][3]

    def to_dict(self):
        return {"number": self.number, "cutter": self.cutter, "length": self.length}

    @classmethod
    def from_dict(cls, data):
        tool = cls(int(data["number"]), data.get("cutter"))
        tool.length = float(data.get("length", tool.length))
        return tool


class ToolLibrary:
    """
    The tool database of the CAM, stored in one JSON file separate from the programs: a catalog of cutters, the
    materials, the cutting data of cutter and material combinations, and the tools (numbers) of the machine with their
    cutter and length. A program chooses its material (on the Stock entry), its tool changes write the data of the
    tool in that material (resolve()). Tool numbers, cutter ids and material names are unique.
    """
    def __init__(self, file_path = DEFAULT_PATH, machine_model = None):
        self.file_path = file_path
        self.machine_model = machine_model # its spindle and axes limit the RPM and feeds, None: the defaults
        self.cutters = []
        self.materials = []
        self.cutting_data = []
        self.tools = [] # sorted by number
        self.broken_file = None # where a damaged file was moved, the library is empty then
        self.load()

    ############################### File

    def load(self):
        if not os.path.exists(self.file_path):
            return # empty library, the file is created on save
        try:
            self.read()
        except (ValueError, KeyError, TypeError, AttributeError):
            # kept beside it, the next save would overwrite it. Nothing half read stays
            self.cutters, self.materials, self.cutting_data, self.tools = [], [], [], []
            self.broken_file = move_aside(self.file_path)

    def read(self):
        # fills the library from the file, an error of Python if its content isn't one
        with open(self.file_path, encoding="utf-8") as f:
            data = json.load(f)
        if data.get("version", 1) < VERSION:
            self.migrate(data)
            return
        self.cutters = [Cutter.from_dict(entry) for entry in data.get("cutters", [])]
        self.materials = [Material(entry["name"], entry.get("comment", "")) for entry in data.get("materials", [])]
        self.cutting_data = [CuttingData.from_dict(entry) for entry in data.get("cutting_data", [])]
        self.tools = [LibraryTool.from_dict(entry) for entry in data.get("tools", [])]
        self.sort()

    def migrate(self, data):
        # the file before the material database: every tool had its own geometry and cutting data. Each one gets
        # a cutter, its cutting data go to the material MIGRATED_MATERIAL. The old file is kept beside it
        backup = self.file_path.removesuffix(".json") + ".v1.json"
        if not os.path.exists(backup):
            shutil.copyfile(self.file_path, backup)
        old_tools = [Tool.from_dict(entry) for entry in data.get("tools", [])]
        if old_tools:
            self.materials.append(Material(MIGRATED_MATERIAL, tr("Cutting data of the tools before the material "
                                                                 "database, rename it to the material they were for.")))
        for old in old_tools:
            cutter = self.add_cutter(old.name)
            for key in Cutter.fields:
                cutter.values[key] = old.values[key]
            entry = self.set_cutting_data(cutter.id, MIGRATED_MATERIAL)
            for key in CuttingData.fields:
                entry.values[key] = old.values[key]
            tool = LibraryTool(old.number, cutter.id)
            tool.length = old.values["length"]
            self.tools.append(tool)
        self.sort()

    def save(self):
        os.makedirs(os.path.dirname(self.file_path), exist_ok=True)
        data = {"version": VERSION,
                "cutters": [cutter.to_dict() for cutter in self.cutters],
                "materials": [material.to_dict() for material in self.materials],
                "cutting_data": [entry.to_dict() for entry in self.cutting_data],
                "tools": [tool.to_dict() for tool in self.tools]}
        write_text(self.file_path, json.dumps(data, indent=2, ensure_ascii=False))

    ############################### Tools (numbers)

    def sort(self):
        self.tools.sort(key=lambda tool: tool.number)

    def get(self, number):
        for tool in self.tools:
            if tool.number == number:
                return tool
        return None

    def label(self, tool):
        # "T1: <cutter>", only "T1" without a cutter
        cutter = self.cutter(tool.cutter)
        return f"T{tool.number}: {cutter.label()}" if cutter is not None else f"T{tool.number}"

    def next_free_number(self):
        number = 1
        while self.get(number) is not None:
            number += 1
        return number

    def add_tool(self, cutter_id = None):
        tool = LibraryTool(self.next_free_number(), cutter_id)
        self.tools.append(tool)
        self.sort()
        return tool

    def duplicate_tool(self, tool):
        new_tool = LibraryTool.from_dict(tool.to_dict())
        new_tool.number = self.next_free_number()
        self.tools.append(new_tool)
        self.sort()
        return new_tool

    def delete_tool(self, tool):
        self.tools.remove(tool)

    def change_number(self, tool, number):
        # a tool that already has the number gets the old number of this tool (swap)
        other = self.get(number)
        if other is not None and other is not tool:
            other.number = tool.number
        tool.number = number
        self.sort()

    ############################### Cutters

    def cutter(self, cutter_id):
        for cutter in self.cutters:
            if cutter.id == cutter_id:
                return cutter
        return None

    def add_cutter(self, name = ""):
        cutter = Cutter(max((cutter.id for cutter in self.cutters), default=0) + 1, name)
        self.cutters.append(cutter)
        return cutter

    def duplicate_cutter(self, cutter):
        # with its cutting data
        new_cutter = self.add_cutter(cutter.name + tr(" (copy)") if cutter.name else "")
        new_cutter.comment = cutter.comment
        new_cutter.values = dict(cutter.values)
        new_cutter.shank_diameter = cutter.shank_diameter
        new_cutter.corner_radius = cutter.corner_radius
        new_cutter.flank_angle = cutter.flank_angle
        for entry in self.data_of_cutter(cutter.id):
            copy = self.set_cutting_data(new_cutter.id, entry.material)
            copy.values, copy.comment = dict(entry.values), entry.comment
        return new_cutter

    def delete_cutter(self, cutter):
        # with its cutting data, the tools that used it have no cutter then
        self.cutters.remove(cutter)
        self.cutting_data = [entry for entry in self.cutting_data if entry.cutter != cutter.id]
        for tool in self.tools:
            if tool.cutter == cutter.id:
                tool.cutter = None

    def tools_of_cutter(self, cutter_id):
        return [tool for tool in self.tools if tool.cutter == cutter_id]

    ############################### Materials

    def material(self, name):
        for material in self.materials:
            if material.name == name:
                return material
        return None

    def add_material(self, name):
        material = Material(self.unique_name(name))
        self.materials.append(material)
        return material

    def unique_name(self, name, own = None):
        # name, or with a number after it if another material has it
        name = " ".join(name.split()) or tr("Material")
        candidate, index = name, 2
        while any(m.name == candidate and m is not own for m in self.materials):
            candidate, index = f"{name} {index}", index + 1
        return candidate

    def rename_material(self, material, name):
        # the cutting data move with it. Programs that use the old name have to choose it again
        new_name = self.unique_name(name, material)
        for entry in self.cutting_data:
            if entry.material == material.name:
                entry.material = new_name
        material.name = new_name

    def duplicate_material(self, material):
        new_material = self.add_material(material.name + tr(" (copy)"))
        new_material.comment = material.comment
        for entry in self.data_of_material(material.name):
            copy = self.set_cutting_data(entry.cutter, new_material.name)
            copy.values, copy.comment = dict(entry.values), entry.comment
        return new_material

    def delete_material(self, material):
        self.materials.remove(material)
        self.cutting_data = [entry for entry in self.cutting_data if entry.material != material.name]

    ############################### Cutting data

    def cutting(self, cutter_id, material):
        for entry in self.cutting_data:
            if entry.cutter == cutter_id and entry.material == material:
                return entry
        return None

    def set_cutting_data(self, cutter_id, material):
        # the entry of the combination, a new one with the default values if there is none
        entry = self.cutting(cutter_id, material)
        if entry is None:
            entry = CuttingData(cutter_id, material)
            self.cutting_data.append(entry)
        return entry

    def delete_cutting_data(self, entry):
        self.cutting_data.remove(entry)

    def data_of_cutter(self, cutter_id):
        # in the order of the materials
        order = {material.name: index for index, material in enumerate(self.materials)}
        return sorted((entry for entry in self.cutting_data if entry.cutter == cutter_id),
                      key=lambda entry: order.get(entry.material, len(order)))

    def data_of_material(self, name):
        # in the order of the cutters
        order = {cutter.id: index for index, cutter in enumerate(self.cutters)}
        return sorted((entry for entry in self.cutting_data if entry.material == name),
                      key=lambda entry: order.get(entry.cutter, len(order)))

    def limits(self):
        return DEFAULT_LIMITS if self.machine_model is None else self.machine_model.machine_limits()

    def calculated(self, cutter, entry):
        # (rpm, feed, finishing feed, plunge feed) of a cutter with cutting data, like the Tool macro
        return speed_and_feed({**cutter.values, **entry.values}, self.limits())

    ############################### Tools as the machine gets them

    def geometry(self, number):
        # Tool with the cutter and length of tool "number" and default cutting data, None without both.
        # Enough for what doesn't depend on the material: the radius in the views, the drawing of the tools page
        tool = self.get(number)
        cutter = self.cutter(tool.cutter) if tool is not None else None
        if cutter is None:
            return None
        result = Tool(tool.number, cutter.label())
        result.values.update(cutter.values)
        result.values["length"] = tool.length
        result.shank_diameter = cutter.shank()
        result.corner_radius = cutter.corner()
        result.flank_angle = cutter.flank_angle
        result.limits = self.limits()
        return result

    def resolve(self, number, material):
        # the complete Tool of tool "number" for a material, None if anything is missing (problem() says what)
        result = self.geometry(number)
        if result is None or not material:
            return None
        entry = self.cutting(self.get(number).cutter, material)
        if entry is None:
            return None
        result.values.update(entry.values)
        result.material = material
        return result

    def problem(self, number, material):
        # why resolve() has no Tool, None if it has one
        tool = self.get(number)
        if tool is None:
            return tr("T{number} is not in the tool library, M6 stops if the machine doesn't have it.").format(
                number=number)
        cutter = self.cutter(tool.cutter)
        if cutter is None:
            return tr("T{number} has no cutter, choose one on the tools page (Prepare).").format(number=number)
        if not material:
            return tr("The program has no material, choose it on the Stock entry. The cutting data of the tools depend "
                      "on it, without it the moves can't be calculated.")
        if self.material(material) is None:
            return tr("The material \"{material}\" of the program is not in the tool database.").format(material=material)
        if self.cutting(cutter.id, material) is None:
            return tr("{cutter} (T{number}) has no cutting data for {material}. Add them on the Cutters or Materials "
                      "page (Prepare).").format(cutter=cutter.label(), number=number, material=material)
        return None

    ############################### Exchange with the machine

    def export_gcode(self, file_path, material):
        # file to run on the machine, the Tool macro stores every tool in the tool table there.
        # Returns the tools that couldn't be written (no cutter or no cutting data for the material)
        lines = [f"; Tool library export from SimpleCAM for {material}, run it on the machine to load the tools",
                 "; Tools on the machine that are not in this file stay unchanged"]
        skipped = []
        for library_tool in self.tools:
            tool = self.resolve(library_tool.number, material)
            if tool is None:
                skipped.append(library_tool)
                continue
            lines.append(f"; T{tool.number}: {tool.name}")
            lines.append(tool.create_gcode())
        lines.append("List_Tools")
        with open(file_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        return skipped

    @staticmethod
    def read_tools_file(file_path):
        # tools from the save_variables file of the machine (variables.cfg) or from an exported tools .gcode
        with open(file_path, encoding="utf-8") as f:
            text = f.read()
        if "[Variables]" in text:
            parser = configparser.ConfigParser(interpolation=None)
            parser.read_string(text)
            if not parser.has_option("Variables", "tool_table"):
                raise ValueError(tr("the file has no tool_table, define a tool on the machine first"))
            # Klipper writes the values as Python literals
            table = ast.literal_eval(parser.get("Variables", "tool_table"))
            return [Tool.from_machine(number, data) for number, data in table.items()]
        tools = []
        names = {} # from the "; T<n>: name" comments of the export (older exports used #)
        for line in text.splitlines():
            line = line.strip()
            match = re.match(r"[;#]\s*T(\d+):\s*(.*)", line)
            if match:
                names[int(match.group(1))] = match.group(2).strip()
            elif line.split(" ", 1)[0] == "Tool":
                tool = Tool.from_gcode(line)
                tool.name = names.get(tool.number, "")
                tools.append(tool)
        if not tools:
            raise ValueError(tr("the file has no tool definitions (Tool TOOL_NUMBER=... lines)"))
        return tools

    def import_tool(self, tool, material):
        # a tool from the machine: its number gets a cutter with the same geometry (a new one if there is none), its
        # length and, for the material, its cutting data. A new cutter gets the name of the export comment
        cutter = next((c for c in self.cutters if all(abs(c.values[key] - tool.values[key]) < 1e-9
                                                      for key in Cutter.fields)), None)
        if cutter is None:
            cutter = self.add_cutter(tool.name)
            for key in Cutter.fields:
                cutter.values[key] = tool.values[key]
        if self.material(material) is None:
            self.materials.append(Material(material))
        entry = self.set_cutting_data(cutter.id, material)
        for key in CuttingData.fields:
            entry.values[key] = tool.values[key]
        library_tool = self.get(tool.number)
        if library_tool is None:
            library_tool = LibraryTool(tool.number, cutter.id)
            self.tools.append(library_tool)
        library_tool.cutter = cutter.id
        library_tool.length = tool.values["length"]
        self.sort()
        return library_tool
