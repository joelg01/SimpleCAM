import ast
import configparser
import copy
import json
import os
import re

from Backend.tool import Tool

DEFAULT_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "../Tools/tools.json"))


class ToolLibrary:
    """
    All tools of the CAM, stored in one JSON file separate from the programs,
    so every program uses the same tools. Tool numbers are unique.
    """
    def __init__(self, file_path = DEFAULT_PATH):
        self.file_path = file_path
        self.tools = [] # sorted by number
        self.load()

    def load(self):
        if not os.path.exists(self.file_path):
            return # empty library, file is created on save
        with open(self.file_path, encoding="utf-8") as f:
            data = json.load(f)
        self.tools = [Tool.from_dict(entry) for entry in data.get("tools", [])]
        self.sort()

    def save(self):
        os.makedirs(os.path.dirname(self.file_path), exist_ok=True)
        data = {"tools": [tool.to_dict() for tool in self.tools]}
        with open(self.file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def sort(self):
        self.tools.sort(key=lambda tool: tool.number)

    def get(self, number):
        for tool in self.tools:
            if tool.number == number:
                return tool
        return None

    def next_free_number(self):
        number = 1
        while self.get(number) is not None:
            number += 1
        return number

    def add_tool(self):
        tool = Tool(self.next_free_number())
        self.tools.append(tool)
        self.sort()
        return tool

    def duplicate_tool(self, tool):
        new_tool = copy.deepcopy(tool)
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

    def export_gcode(self, file_path):
        # file to run on the machine, the Tool macro stores every tool in the tool table there
        lines = ["# Tool library export from SimpleCAM, run it on the machine to load the tools",
                 "# Tools on the machine that are not in this file stay unchanged"]
        for tool in self.tools:
            lines.append(f"# T{tool.number}: {tool.name}")
            lines.append(tool.create_gcode())
        lines.append("List_Tools")
        with open(file_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    @staticmethod
    def read_tools_file(file_path):
        # tools from the save_variables file of the machine (variables.cfg) or from an exported tools .gcode
        with open(file_path, encoding="utf-8") as f:
            text = f.read()
        if "[Variables]" in text:
            parser = configparser.ConfigParser(interpolation=None)
            parser.read_string(text)
            if not parser.has_option("Variables", "tool_table"):
                raise ValueError("the file has no tool_table, define a tool on the machine first")
            # Klipper writes the values as Python literals
            table = ast.literal_eval(parser.get("Variables", "tool_table"))
            return [Tool.from_machine(number, data) for number, data in table.items()]
        tools = []
        names = {} # from the "# T<n>: name" comments of the export
        for line in text.splitlines():
            line = line.strip()
            match = re.match(r"#\s*T(\d+):\s*(.*)", line)
            if match:
                names[int(match.group(1))] = match.group(2).strip()
            elif line.split(" ", 1)[0] == "Tool":
                tool = Tool.from_gcode(line)
                tool.name = names.get(tool.number, "")
                tools.append(tool)
        if not tools:
            raise ValueError("the file has no tool definitions (Tool TOOL_NUMBER=... lines)")
        return tools

    def set_tool(self, new_tool):
        # adds the tool or replaces the tool with the same number, used by imports
        old = self.get(new_tool.number)
        if old is not None:
            if not new_tool.name:
                new_tool.name = old.name # the machine doesn't store names, keep the one from the CAM
            self.tools.remove(old)
        self.tools.append(new_tool)
        self.sort()
