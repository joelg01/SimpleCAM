# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

SimpleCAM: a PySide6 desktop app for composing CNC milling programs, paired with Klipper macros (`Macros/`) that execute them on the machine. The app does **not** generate toolpaths. It writes `.gcode` files where each line is one call to a Klipper macro with named parameters. All toolpath math (passes, stepovers, tool offsets, arcs) runs inside the Jinja macros on the printer at runtime.

## Running

Python 3.12 with a local virtualenv at `.venv`. Dependencies are pinned in `requirements.txt` (`PySide6`, `numpy`). `README.md` has the user-facing overview.

```
.venv\Scripts\python.exe main.py
```

There are no tests, linter config, or build step. `temp.py` is a scratch file and not part of the app.

The `Macros/` folder is a copy of the Klipper config directory (`~/printer_data/config` on the machine). Changes there have to be copied to the printer by hand and need a Klipper restart. They can't be run locally.

## The Python ↔ Klipper contract

This is the central coupling. Changes on one side usually need a matching change on the other.

- Each `Cycle` subclass in `Backend/Cycles/` has a `code` equal to a `[gcode_macro <code>]` name in `Macros/CNC_Mill/`. Its `_default_params` keys must match the macro's `params.<KEY>` names exactly. Values are `[display_label, value]`.
- `Program.save()` writes `<code> KEY=value ...` per cycle, then `# End of Program` and `Resting_Position`. `Program.load()` stops at `# End of Program`, skips `#` lines, and maps each line back to a class through `Cycle.__subclasses__()`. Lines with no matching subclass become a `CycleCustomGcode` (free single-line G-code, also in the "Add Other" menu), written back unchanged but not visualized. Parameters a class doesn't know are kept the same way. Blank lines and `Resting_Position` are skipped on load.
- Discovery through `__subclasses__()` only finds classes that have been imported, and only direct subclasses of `Cycle`. `Backend/Cycles/__init__.py` imports every cycle (its order is the menu order), so a new cycle class only has to be added there.
- `Cycle` implements `shift`/`rotate` generically from the class attribute `_points` (list of `(x_key, y_key)`, the first point is the center for "rotate around start"). Cycles only define params, `_points`, `paint_xy`/`paint_xz`, and the hint texts `description` and `_hints` (per parameter key). A cycle without `_points` isn't `movable()`, its Shift/Rotate entries in the right-click menu are hidden. `other = True` lists a cycle in "Add Other" instead of "Add Cycle" (tool change, custom G-code).
- The top bar of the main page is a hint bar: it shows the selected cycle's `description`, or `Cycle.hint(key)` while a parameter input has focus. `Z`/`STOCK_Z` have shared hints in `Cycle` that include values calculated from the current parameters (cut range, approach height). Popups with an OK button use `ValueDialog` (Enter = OK, Escape = cancel).
- `Cycle.errors(tool)` mirrors the macro's `action_raise_error` checks (not the `warning:` hints), so a change to a macro's validation needs the same change there. `tool` is the active tool from `Program.library_tool()`; without a tool change before the cycle it is `None` and the tool-dependent checks are skipped, because the CAM doesn't know which tool the machine has loaded. `CycleToolChange` reports a tool missing from the library. Each error is a `CycleError(text, key)`; `key` is the parameter to change when there is one clear reason (else `None`). `CyclesListWidget.mark_errors()` gives such cycles a red background (tooltip = errors), the main page gives the `key` parameters a red input, and the hint bar shows the errors in red above the description (above a parameter hint only that parameter's errors).
- Coordinate convention: `Z` is the pocket floor and `STOCK_Z` is the material above it. The workpiece zero is usually the top of the stock, so real programs use negative `Z` (see `Gcodes/`).
- Every cycle macro has a Python class. `M6` is `CycleToolChange`, which writes the classic form `M6 T<n>` (Klipper parses `M6 T=1` as `T` = `"=1"`). `Tool`/`Edit_Tool`/`List_Tools` have no class: programs don't contain tool definitions or coordinate-system setup, so they rely on the tools loaded on the machine (export on the tools page) and its current zero.
- `Cycle.tool_params` lists parameters that hold a tool number. The main page shows them as a dropdown of the tool library (`ParameterToolWidget`), so only existing tools can be chosen; a number missing from the library is shown as "not in the tool library" instead of being changed. Adding such a cycle is refused while the library is empty.

## Python architecture

- `main.py` holds a `QStackedWidget` of pages. `switch_page(index)` maps 0 → main, 1 → tools, 2 → stock material, 10 → help. The stock material and help pages are placeholders.
- `Frontend/mainPage.py` builds the UI. `Frontend/mainPageHandler.py` owns the state (`active_program`, `active_cycle`, `active_cycle_index`) and the list operations (add/move/duplicate/delete/shift/rotate). `CyclesListWidget` calls the handler directly and emits signals that make `MainPage.load_all()` rebuild everything.
- Visualization: `VisualizationView` wraps an XY or XZ scene. `update_visu()` clears the scene and calls `paint_xy`/`paint_xz` on cycles `0..active_cycle_index`, with the active one highlighted. The XY and XZ views share zoom and horizontal scroll through signals.
- Scene Y is flipped: cycles paint with `y = -Y` (and `-Z` in XZ). In `calc_start_end`, `perp` is the left normal in machine coordinates, which matches the macros' `v10e` side where the stock lies.
- Tool radius in the visualization: `update_visu` passes `Program.tool_radius(index, library)` to `paint_xy`/`paint_xz(scene, tool_radius, highlight)`. `Program.active_tool(index)` walks the cycles up to `index` through `Cycle.tool_after()`, which keeps the tool number except in `CycleToolChange`. Before the first tool change, or for a tool missing from the library, the default `TOOL_RADIUS` (2.5) in `Backend/cyclehelper.py` is used.
- Tool library: `Backend/tool.py` (`Tool.fields` maps each value to its `Tool` macro parameter, in input order; `speed_and_feed()` mirrors the macro's RPM/feed math) and `Backend/toolLibrary.py` (`Tools/tools.json`, unique numbers, every page action saves). `export_gcode` writes `Tool ...` lines plus `# T<n>: name` comments; `read_tools_file` reads that format back, or the machine's `save_variables` file (`tool_table` with `radius` instead of diameter, values are Python literals). `Frontend/toolsPage.py` is the UI. `MainWindow` creates one `ToolLibrary` and passes it to the main and tools pages; `switch_page(0)` rebuilds the main page so tool dropdowns show changes from the tools page. A change to the `Tool` macro parameters needs a matching change in `Tool.fields`.

## Klipper macro architecture (`Macros/`)

- Entry configs: `printer_CNC.cfg` (cartesian mill, the main machine) and `printer_corexy.cfg` (small test bench). Both need `[gcode_arcs]` because the cycles use `G2`/`G3`. Both include `CNC_Mill.cfg` (which includes every `CNC_Mill/*.cfg` and sets up `[save_variables]`) and `macros.cfg` (laser M3/M5, mainsail PAUSE/RESUME/CANCEL overrides).
- The cycle macros share one template layout: static vars → tool params from `tool_table[active_tool]` in `printer.save_variables.variables` (a missing/undefined tool aborts the program via `action_raise_error`) → input params → validation (`action_raise_error`, which aborts the whole program before the cycle moves; `RESPOND PREFIX="warning:"` for non-fatal hints) → geometry → pass calculation → movement guarded by `{% if debug == 0 %}`.
- Tool data lives in one save_variables entry, `tool_table = {n: {'radius', 'cutter_length', 'cutting_speed', 'feed_per_tooth', 'tooth_count', 'cutting_area', 'step_z', 'length', 'speed', 'feed', 'feed_finish'}}`. `Tool TOOL_NUMBER=n DIAMETER=... ...` computes RPM and feed and adds/overwrites entry `n` (it does not select it). `Edit_Tool TOOL_NUMBER=n LENGTH=...` takes the stored values of tool `n` as defaults, overrides the given ones and calls `Tool` with the full set. `M6 T<n>` selects a defined tool by saving `active_tool` and applies its `length` as `SET_GCODE_OFFSET Z=` (a startup `delayed_gcode` re-applies it after a restart). `List_Tools` prints the table. Klipper allows only one `[save_variables]` file, so the tool table can't live in a separate file.
- `G11` (in `Update_Feedrate.cfg`) is the linear move used by the cycles. It splits a move into ~0.4 s segments and calls `Update_feedrate` (potentiometer read through `temperature_sensor feed_override` → `M220`) between them. This is needed because a whole cycle macro holds Klipper's gcode lock, so the `auto_feedrate_loop` delayed gcode, `PAUSE`, and `gcode_button` actions can't run until the cycle finishes. Arcs use plain `G2`/`G3`.
- Coordinate-system macros in `small_macros.cfg` all work through `G92`: `Machine_Coordinates` (switch to machine coords, modal), `Set_Zero_At_Machine_Coords X Y Z`, and `Save_Current_Coord_Sys DAT=n` / `Load_Saved_Coord_Sys DAT=n` (datums in `save_variables`; `PAUSE` uses datum 999). Datums are tool-independent: `Set_Zero_At_Machine_Coords` and `Save_Current_Coord_Sys` subtract/add `gcode_move.homing_origin.z` (the tool length) because `G92` overwrites the whole offset; `Set_Workpiece_Coordinates` touches off with the active tool tip; `Machine_Coordinates` is pure machine coords without tool length. G53–G59 are deliberately left undefined so external CAM gcode can't silently move the zero. Don't reintroduce them with non-standard meanings.
- The emergency stop button cuts power to the motors and spindle in hardware. The `gcode_button` `M112` only informs Klipper afterwards, so its delay (waiting for the gcode lock) isn't a safety issue.
- Jinja templates render once when called, so `printer.*` values inside a macro are snapshots taken at that moment. Each nested macro call (e.g. each `G11` line) renders at its own execution time.
- `Macros/CNC_Mill/variables.cfg` holds only the constants the macros read (`pi`, `travel_feed`). On the machine, `save_variables` adds runtime state to it (`tool_table`, `active_tool`, `coord_offset_*<n>` datums).

## Long-term goals

Design decisions should move toward these goals. The UI should stay as simple as possible while it gains information and features.

1. **Tool management.** Define tools and their offsets (diameter, length, cutting data) in the CAM app and have Klipper interpret them correctly. Saved programs should be self-contained: they emit the tool definitions/selection instead of relying on whatever `save_variables` holds on the machine. A tool length offset belongs in `SET_GCODE_OFFSET Z=`, kept separate from the G92-based datum macros. The visualization should use the real tool radius.
2. **Better UI, possibly a full 3D view.** More information and features (validation feedback, tool/stock display), without adding clutter.
3. **Documentation.** User-facing docs for each cycle and its parameters, plus setup docs for the Klipper side. `HelpPage` is currently an empty placeholder.
4. **Import external geometry such as DXF.** Arbitrary contours need tool-radius offsetting and pocketing, which isn't practical in Jinja macros. This implies generating toolpaths in Python (emitting plain moves) for imported geometry, while the parametric macro cycles can stay for simple features.

Goals 2 and 4 share a key architectural question: today the toolpaths exist only inside the Klipper macros, so the app can't show what will actually be cut. Accurate previews or 3D/material-removal views need the toolpath geometry on the Python side, either by mirroring the macro math or by moving toolpath generation into Python.
