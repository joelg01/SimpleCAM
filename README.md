# SimpleCAM

A desktop app for putting together CNC milling programs from simple parametric cycles (pockets, slots, holes, ...), plus the Klipper config that runs them on the machine.

Programs are saved as JSON files with the cycles and their parameters. For the machine the app calculates every move of the cycles (passes, stepovers, tool radius, helix and ramp entries, patterns) with the tool of the program's tool change and writes them as plain G-code, for example:

```
; test5.gcode
; T1: Alu Fräser D5 HM DLC in EN-AW 6082
Tool TOOL_NUMBER=1 DIAMETER=5 LENGTH=80 CUTTER_LENGTH=15 TOOTH_COUNT=4 ...
M6 T1
; Mill_Open_Rect_Pocket X_START=-30.0 Y_START=7.5 X_END=-7.5 Y_END=7.5 Z=-9.0 CORNER_RADIUS=8.0 STOCK_XY=20.0 STOCK_Z=9.0
Check_Tool RADIUS=2.5
G90
Set_Spindle_RPM RPM=15915
G4 P1000
Retract_Z Z=5 F=15000
G1 X-27.5 Y37.5
G1 Z5
G1 X-26.5 Y37.5
G1 Z0.25 F1909
...
```

Each move is split into pieces that take at most 0.2 s at 100 % feed, so the feed override of the potentiometer acts quickly. Between cycles with the same tool the spindle keeps running, it only stops at a tool change, a rotation, custom G-code and the end of the program. A cycle needs a tool change before it, with cutting data for the program's material, because the moves depend on that tool; a cycle the app can't calculate is written as `Cycle_Error`, which stops the program there (the Machine page refuses such a job). The machine only needs a few small macros: tool data and tool change, spindle, rotary axes, work zero, and `Check_Tool`, `Retract_Z` and `Cycle_Error` of `Macros/CNC_Mill/Job.cfg`.

## Setup

Requires Python 3.12.

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py
```

## Using the app

**Help** opens a help page with guides to the app and a topic for every cycle (its description, pictures and the meaning of each parameter). It opens on the topic of what you are working on.

1. **Add Cycle** adds a machining cycle after the selected one, **Add Other** a tool change, a rotation of the rotary axes or a line of custom G-code. Its parameters appear in the middle column, and the top bar explains the selected cycle, or the parameter you clicked into or whose name you clicked, with pictures of what it means. Number inputs accept simple calculations like `40/2` or `pi*10`. Cycles the app can't calculate are red in the list, the top bar says why.
2. The **XY** and **XZ** views show the cycles on top of the stock in gray, the selected one stronger. The wheel zooms on the cursor, dragging moves the view, a click selects a cycle, and the cycle under the mouse is outlined in orange in the views and the list. **Show all cycles** shows the whole program instead of the cycles up to the selected one.
   The selected cycle has handles: square ones move its points (Shift: the whole cycle), round ones change a size like a diameter or a width, in the XZ view they move the floor and the top of the material. A cycle after Rotate Axes has handles where they lie on the part, each view only offers the directions that lie in its plane (tilted with B: program Y in XY, program X in XZ). They snap to other points and the grid, Alt turns snapping off, Esc cancels.
   The **3D** tab shows a solid view of the part (left mouse rotates, Ctrl + left or middle mouse moves, the wheel zooms on the cursor, **Grid** shows the grid and axes). It shows the finished shapes, and the selected cycle translucent where it would mill in the air. The views use the radius of the active tool from the tool library, 2.5 mm before the first tool change. The raw material is the **Stock** entry at the top of the cycle list: by default its size comes from the cycles with a 5 mm margin, typing a value defines its real size, and **Save** keeps it in the program file.
   **Simulate** shows the moves of the whole program in the 2D and 3D views and plays them with the tool: the same moves the job for the machine has. The player below the views has play, play backwards and pause, the previous and next cycle, a time slider with a marker in the cycle's color and the time where each cycle starts (a click goes there) and the speed (0.2x to 100x the machine). Only the moves that have run are shown, cutting, plunging and travel in their own colors, the running cycle is green in the list, and the 3D view cuts the stock as the tool moves (**Path** hides the lines to see the surface, cycles with the rotary axes turned are cut from their direction too, up to 8 of them). Cycles without a tool with cutting data for the material can't be simulated, the player says why. The time comes from the feeds, without acceleration, tool changes and turning the axes. In the background it checks for collisions: travel moves into the material, the shank of the tool where a cut is deeper than the cutter length, and with a machine model its parts against each other, the tool and the stock (also while the rotary axes turn; parts attached to each other or that can't move against each other aren't checked against each other). The player counts them, marks them red on the time slider and a click goes to the next one; the 3D view draws the tool and the parts red while they collide.
3. Each cycle can have a **Name** of its own (the first parameter, or F2). The small line below it in the list shows its first point, its floor Z and its calculated run time at 100 % feed. Drag a cycle in the list or right-click it to move, duplicate, shift, rotate, copy, cut, paste or delete it (tool changes and custom G-code have no position, so they can't be shifted or rotated). Copied cycles can be pasted into another program, a text editor gets their G-code lines. **Modify Program** shifts or rotates all cycles at once and has Undo and Redo. Hotkeys act on the selected cycle: Ctrl+Up / Ctrl+Down move, Ctrl+D duplicates, Ctrl+T shifts, Ctrl+R rotates, Ctrl+C / Ctrl+X / Ctrl+V copy, cut and paste, Del deletes. Ctrl+Z and Ctrl+Y undo and redo, Ctrl+Shift+T and Ctrl+Shift+R shift or rotate all cycles, Ctrl+Shift+A adds a cycle, Ctrl+Shift+O opens "Add Other", and Ctrl+S, Ctrl+O and Ctrl+N save, load and create a program.
4. **Save** writes the program as a `.json` file (programs live in `Gcodes/`), the top bar turns green for a moment to confirm it. Run it from the **Machine** page, which writes the G-code job and uploads it. A `*` after the program name marks unsaved changes, loading another program or closing the window asks to save them. **Load** offers the programs used last.
   **Export** (Ctrl+E) writes the program as G-code for another controller: GRBL, LinuxCNC, Mach3, Fanuc / Haas or Marlin, or the Klipper job as a file. The moves are the same, without the macros of `Macros/`. The options are the clearance height, the highest spindle speed (feeds are reduced along with it) and one file per tool. Rotary axes only work in the Klipper format. The formats follow the documented dialects and were checked by reading the files back, not on every machine: check a file before its first run.
5. **Prepare** opens the preparation pages, the buttons at the top choose one. The tool database is stored in `Tools/tools.json`, separate from the programs, so every program uses the same tools. Changes are saved right away. Clicking a value or its name explains it.
   - **Cutters** are the cutter types you own: diameter, cutter length, tooth count, corner radius (0 for a flat end mill, half the diameter for a ball end mill), shank diameter (above the cutter length, by default the diameter), flank angle (90, less for a dovetail cutter) and a comment. Each cutter has a row of **cutting data** per material: cutting speed, feed per tooth, finishing feed per tooth, plunge feed per tooth (helix, ramp, drilling), cutting cross-section, step Z and a comment. The table shows the RPM and feeds calculated from them. Values are edited in their cell, a right-click on a row deletes it.
   - **Materials** lists the same cutting data per material, one row per cutter.
   - **Tools** are the T numbers of the machine: a cutter and the length of the tool in its holder. A tool is named after its cutter and shows its geometry, editable there too (it changes the cutter and so every tool with it); a double-click on it opens the cutter. **Modify Tool** (or a right-click) changes the number (swaps with an existing tool), duplicates or deletes a tool. **Export to Machine** writes a `.gcode` file with one `Tool ...` line per tool with the cutting data of a chosen material, **Import from Machine** reads the machine's `~/printer_data/config/CNC_Mill/variables.cfg` (download it in Mainsail's config editor) or an exported tools `.gcode` into a chosen material.
   - The **Stock** entry of a program chooses its material and its shape: a block or a round bar along X, Y or Z. *Size from Part* fits it around an imported STEP part with the margins you choose. Another Stock (**Add Other** > **Stock (new Operation)**) begins a new operation, e.g. for the part turned over: the cycles below it mill that stock, with their own material, zero and tool change, and run as a job of their own. What the operation before has milled isn't taken off the new stock. *Work Zero* of each Stock chooses its zero: the current one of the machine, or a datum saved on the Machine page (or with `Save_Current_Coord_Sys DAT=n`), which the job loads at its start. In the job for the machine, every tool change writes the tool with its cutting data for that material (a `Tool` line before `M6 T<n>`), so the job doesn't rely on the tool table of the machine. A tool without cutting data for the material is marked red: the moves of the cycles after it can't be calculated, and the job can't be sent.
6. **Add Other** > **Import Geometry** puts a DXF drawing or the contours of a finished STEP part into the program, below the selected cycle like a tool change. It mills nothing. Place it with its parameters or drag one of its lines, click contours in the 2D or 3D view (Ctrl + click adds more, *Single Lines* or Shift + click takes one line instead of its contour, to mill along it with an open Mill Profile) and choose above the view what to mill there: *Pocket*, *Face*, *Profile Inside*, *Profile Outside* and *Drill* (circles) for closed contours, *Profile Left* and *Profile Right* for open ones. *Pocket* leaves the closed contours inside the chosen one standing as islands; choose some of them too (Ctrl + click) to keep only those. An existing Mill Profile or Contour Pocket takes contours with *From Geometry* beside its Path or Islands. The new cycles hold a copy of the contour and can be changed like any other cycle. After Rotate Axes the drawing lies in the tilted plane, *Plane View* shows that plane straight from above. The drawing is saved in the program file. The contours of a STEP part are those seen from above, its rotations around X, Y and Z turn another side up, and the 3D view shows the whole part translucent while it is selected (with *Part* ticked above the view for all cycles and in the simulation). A cycle that cuts into the part gets an orange background and a warning. The part is placed by its top: its contours lie at their heights below *Z Position* (the top of the part), and the new cycles get their depth from them. Chamfers, slopes and curved surfaces aren't read, and *Pocket* stops at an open side. A click inside a surface of the part chooses it, *Face* mills it flat: a Face Surface if nothing is in the way, else a Contour Pocket over its open sides up to the walls. A surface that runs on under other material (a dovetail or T-slot groove) is chosen with its real edges: *Face* clears what is free from above, *Undercut* mills the covered edges with a slitting, T-slot or dovetail cutter. On a machine with an A or B axis a click on a hole, pocket or face on a side of the part in the 3D view chooses it too: the program gets a Rotate Axes to that side, the cycle and a Reset Rotation, with the rotary axes and the travel of the machine model. Drawings to try are in [`Examples/DXF`](Examples/DXF/README.md).
7. **Prepare** > **Geometry Import** turns a drawing into a path for Mill Profile. **Load File** reads a STEP part or an ASCII DXF (lines, arcs, circles, polylines, ellipses, splines and blocks, converted to mm; ellipses and splines become arcs within 0.005 mm). Click an element to select its whole contour, Ctrl + click adds or removes a single element. **Set Zero** (or the inputs) chooses the point that becomes X0 Y0, *Pick Corner or Center* in its menu marks the corners and center points to click one, **Reverse Path** changes the direction and so the material side, **Next Start Point** moves the start of a closed path. **Copy G-Code** copies the path, paste it into *Path* of a Mill Profile cycle.
8. **Machine** runs the program on the machine through Moonraker (the server Mainsail uses, which keeps working next to it). Enter the machine's IP address on the right (port 7125 unless given). **Open Mainsail** opens its web interface in the browser. **Send Program** uploads the program as it is (saved or not, with several operations the one of the selected cycle) into the folder `SimpleCAM` on the machine and starts it, **Send All Operations** runs all of them in one job, with all parts clamped at their own saved datums and as few tool changes as possible (the cycles of one operation keep their order), **Send Selected** runs only the selected cycles and **Start from Selected** the program from the first selected cycle on, both with the tool and rotary position the program has there. Every start asks first, cycles with errors are refused. Pause, Resume and Cancel control the job. At a tool change the machine goes up and waits: the app (on every page) and Mainsail both show a prompt with the tool, Resume or Cancel in either one answers both. The views show the tool at its live position and the list marks the running cycle. The right column jogs the axes like the handwheel, runs the spindle at a chosen speed (e.g. slowly to touch the part) and stops it, sets the work zero, saves and loads datums and homes; the messages below the views show the machine's console with a line for single commands. The **Single Cycle** tab programs one cycle on its own and runs it with the chosen tool, or adds it to the program; its history lists the cycles sent this way, a click loads one to change it and run it again. The feed override stays on the potentiometer, the page only shows it.
9. **Settings** chooses the language (English or German) and the color theme (Blue, Light or Dark). The choice is saved right away and applies after a restart, **Restart Now** restarts the app (asking to save unsaved changes first). It also sets whether the views start in 2D or 3D and whether the 3D view starts with its grid, and the spindle speed the Machine page starts with. Programs and the tool database are saved the same in every language.

   **Edit Machine Model** on the Settings page also has the **Machine Data**: the range of the spindle speed and the largest velocity and the acceleration of X, Y and Z. The speeds limit the RPM and feeds of the programs, and all of them give the time of the simulation, also without a 3D model. The spindle limits in the Klipper macros `Set_Spindle_RPM` and `Tool` are separate and have to match. A rotary axis that only stops at fixed angles (e.g. every 5°) gets them as its *Increment*, at a part it moves: Rotate Axes and the Rotary Pattern show an error for other angles, and a side of a STEP part is only turned to those.

   The page is an editor for a 3D model of the machine: add one STL file per part that moves as one piece (in mm, Z up, all from the same zero with every axis at 0), choose what each part is attached to and which axis moves it in which direction, and check it with a slider per axis. It is stored in `Machine/`; **Configuration** saves it with its STL files in one `.zip` and imports such a file (which replaces the current model). With **Carries** set on the part that holds the tool and on the one the workpiece is on, the simulation shows the machine in 3D with its axis positions and which cycles go past their travel. The **Datum** of the Stock (the workpiece zero, measured from the workpiece point of the model on the table) places the part on the machine there, it isn't sent to the machine. The Machine page shows the machine as it stands, with the part at the work zero active on the machine.

| Cycle | Code | What it mills |
|---|---|---|
| Face Surface | `Mill_Face` | Faces a rectangular surface flat in a clockwise spiral from the edges to the middle (always climb milling, no lifting within a layer), as few layers as the tool allows |
| Mill Line | `Mill_Line` | Faces material along a line, with the stock on the left side of the start → end direction, its floor can slope from Z to an end Z, overtravels lengthen it beyond start and end |
| Mill Arc | `Mill_Arc` | Faces material along an arc, e.g. a corner radius on the outside of a rectangle: the arc turns clockwise from start to end with the stock on its left, with an optional straight overtravel along the tangent before start and after end, the tool comes in and leaves along the tangents |
| Open Rect Pocket | `Mill_Open_Rect_Pocket` | A pocket open on one side, with corner radius |
| Rect Pocket | `Mill_Rect_Pocket` | A closed rectangular pocket with corner radius and a helix entry |
| Circular Pocket | `Mill_Circular_Pocket` | A round pocket with a helix entry |
| Mill Slot | `Mill_Slot` | A slot as wide as the tool, from start to end, its floor can slope from Z to an end Z, overtravels lengthen it beyond start and end |
| Drill Hole | `Drill_Hole` | A pecked hole at one position |
| Drill Points | `Drill_Points` | Pecked holes of the same depth at a list of points, taken from the circles of a drawing with *Equal Holes* and *Drill* or typed, in the order with a short way |
| Circular Stem | `Mill_Circular_Stem` | Mills around a round stem so it remains standing |
| Polygon Pocket | `Mill_Polygon_Pocket` | A regular polygon pocket (6 corners by default, size is the incircle diameter) with an optional corner radius, the first corner at the rotation angle from X+ |
| Grid Pattern | `Pattern_Grid` | Repeats the cycles in it in a rectangular grid |
| Circle Pattern | `Pattern_Circle` | Repeats the cycles in it around a center, over the full circle or a segment |
| Mirror Pattern | `Pattern_Mirror` | Repeats the cycles in it mirrored across a line |
| Rotary Pattern | `Pattern_Rotary` | Repeats the cycles in it on several sides of the part, turning the rotary axis A or C between the copies |
| Contour Pocket | `Mill_Contour_Pocket` | Clears the inside of a closed path of `G1`/`G2`/`G3` lines, except the islands in it (closed paths too). Cut in rings from the middle to the walls with a ramp entry, then all walls are finished. Gaps narrower than the tool stay. With Adaptive Clearing the roughing keeps the load of the tool the same at the full Step Z instead (needs Numba) |
| Mill Profile | `Mill_Profile` | Mills along a path of `G1`/`G2`/`G3` lines, offset by the tool radius. A closed path is entered on a ramp and can be milled inside (up to the whole pocket) or outside. *Reverse* beside the path mills the same side in the other direction |
| Tool Change | `M6` | Selects a tool of the tools page (`M6 T<n>`, written into the job after a `Tool` line with its cutting data for the program's material), the following cycles use its data. If the machine has another tool, it goes up, turns the spindle off and waits until you have changed it and press Resume, in the app or in Mainsail |
| Rotate Axes | `Rotate_Axes` | Turns the rotary axes, the cycles after it are milled on the turned part (see Rotary axes below) |
| Reset Rotation | `Reset_Rotation` | Turns all rotary axes back to 0 and restores the original zero |
| Custom Gcode | (any) | One line of free G-code, e.g. `G4 P1000` |

A pattern can hold several cycles, tool changes and other patterns (e.g. a circle of holes in a grid). They are indented below it in the cycle list: select cycles, right-click and choose **Repeat with Pattern**. Each cycle mills all its copies before the next one starts, so a tool change in a pattern runs only once. The Rotary Pattern is the exception: it turns the axis and runs all its cycles for one copy (tool changes too) before it turns on, and turns back at the end. It can hold other patterns, but can't be in one.

Coordinates: `Z` is the floor of the cut and `STOCK_Z` is the material above it. With the workpiece zero on top of the stock, `Z` is usually negative.

## Machine side (Klipper)

`Macros/` is a copy of the Klipper config directory (`~/printer_data/config`). After changing a file there, copy it to the printer and restart Klipper. `printer.cfg` is the config of the mill. `TestBench/` is for a small test bench without rotary motors: copy `Macros/` to the bench and then the contents of `TestBench/` over it, which replaces `printer.cfg` and `CNC_Mill/Rotary.cfg`. `CNC_Mill.cfg` includes the macros and sets up `[save_variables]` in `CNC_Mill/variables.cfg`.

Don't overwrite `CNC_Mill/variables.cfg` on the printer with the repo version: on the machine it also holds the tool table and the saved coordinate systems.

Programs define their tools (see above), but not the workpiece zero. By hand, a tool and a zero are set like this:

```
Tool TOOL_NUMBER=1 DIAMETER=6 CUTTER_LENGTH=21 CUTTING_SPEED=450 FEED_PER_TOOTH=0.05 TOOTH_COUNT=3 CUTTING_CROSSSECTION=3 STEP_Z=5.5 LENGTH=0
M6 T1
Set_Workpiece_Coordinates X=0 Y=0 Z=0
```

`Tool` stores a tool in the tool table (it doesn't select it). Its optional `FEED_PER_TOOTH_FINISH` (default 0.02) and `FEED_PER_TOOTH_PLUNGE` (default a quarter of `FEED_PER_TOOTH`) give the finishing feed and the feed for plunging: the helix of the pockets, the ramp of Mill Profile, drilling and the plunge of Mill Slot. Tools stored before these values existed plunge as before. `Edit_Tool TOOL_NUMBER=n LENGTH=...` changes single values of an existing tool and keeps the rest, `M6 T<n>` selects it and applies its length offset (in a job the machine first goes up and waits for `RESUME` or `CANCEL_PRINT`, unless the tool is already active), and `List_Tools` prints the table. `Save_Current_Coord_Sys DAT=n` and `Load_Saved_Coord_Sys DAT=n` save and restore a workpiece zero.

### Klipper extras

`Macros/rotary_frame.py` and `Macros/emergency_stop.py` are extensions of Klipper and have to be linked into it. Copy `Macros/` to the config folder of the printer and run this once on the Klipper host, then restart the Klipper service (not while a job runs):

```
bash ~/printer_data/config/install_extras.sh
sudo systemctl restart klipper
```

It links every extra of the config folder into `~/klipper/klippy/extras` (another Klipper folder can be given as an argument) and adds it to `~/klipper/.git/info/exclude`. A later change to an extra only needs its file copied and a restart of the service.

### Emergency stop

The button has to stop the machine in hardware. `Macros/emergency_stop.py` also shuts Klipper down at once, without waiting for the running G-code like `M112` in a `[gcode_button]` does. Setup: install the extra (see above), set the pin in `[emergency_stop]` in `printer.cfg` and restart the Klipper service. Use a contact that opens when the button is pressed: `~!PC15` for one that feeds the pin with 3.3 V. `QUERY_EMERGENCY_STOP` prints the state. After a stop release the button, then `FIRMWARE_RESTART`. A shutdown also turns off the `enable_pin` of every stepper.

### Rotary axes

In the app, "Rotate Axes" and "Reset Rotation" are in "Add Other". The cycles after a Rotate Axes are shown where they land on the part: on the block in the 3D view, and in purple over the stock in the 2D views. `Rotate_Axes A=.. B=.. C=.. X=.. Y=.. Z=..` retracts, turns the axes and switches to the rotated work coordinate system, turning around the point X Y Z of the work coordinates at all axes 0. That point becomes X0 Y0 Z0 of the cycles after it, so a point on the face to mill makes Z0 that surface. The cycles after it are programmed in that system, and `Rotate_Axes A=0 B=0 C=0` brings back the original zero. A turns the table around X, C is mounted on A and turns around Z, B tilts the head around Y. Directions follow ISO: positive is the right hand rule for the tool relative to the part, so a positive A or C turns the table the opposite way (+C is clockwise seen from above, +A moves the +Y side of the table down). Set each `dir_pin` to match. Only B turns the program axes, so program Z stays along the tool. A and C only move the rotation point with the table, so the rest of the program stays parallel to the machine axes and has to be written in those directions. Setup: install the extra `Macros/rotary_frame.py` (see above), define `[manual_stepper axis_b]` (and `axis_a`, `axis_c`), set the positions in `[rotary_frame]` in `printer.cfg` and restart the Klipper service. Axes without their values refuse to turn.

If a cycle has invalid parameters (for example a pocket deeper than the cutter length), the app marks it red and the Machine page refuses to send the job. The G-code has a `Cycle_Error` line in place of its moves, which stops the program there.

## Project layout

```
main.py              window and page switching
Backend/
  cycle.py           base class: parameters, program file data, G-code, shift/rotate
  Cycles/            one class per cycle (registered in __init__.py)
  cycleMoves.py      the moves of the parametric cycles
  toolpath.py        moves as G-code, split into 0.2 s pieces
  postProcessor.py   the program as G-code for other controllers (GRBL, LinuxCNC, Mach3, Fanuc, Marlin)
  program.py         load/save of .json programs, the G-code job
  cutShapes.py       areas the cycles remove, for the 3D view
  simulation.py      the moves of a program on a time axis, for the simulation
  materialRemoval.py the stock cut by the moves, a height map per direction, for the simulation in 3D
  stockKernels.py    its inner loops compiled with Numba (optional, without it the simulation cuts slower)
  adaptiveClearing.py  adaptive roughing of Contour Pocket: constant tool load at the full depth
  adaptiveKernels.py its steering compiled with Numba (needed for it)
  stock.py           raw material
  solid.py           carves the stock with the cuts (Manifold) for the 3D view, outlines of turned cycles for the 2D views
  rotaryFrame.py     where a cycle lies on the part with the rotary axes turned
  tool.py            one resolved tool: data of the Tool macro, RPM and feeds, G-code
  profilePath.py     path of lines and arcs, its offset
  closedProfile.py   toolpath of Mill Profile along a closed path
  contourPocket.py   toolpath of Contour Pocket: rings around the walls and islands
  cornerArcs.py      arcs that clear the inside corners of Mill Profile
  dxfDrawing.py      reads DXF files, joins elements to a path
  stepDrawing.py     reads the contours of a STEP part
  contours.py        makes cycles from the contours chosen in a drawing
  partCheck.py       finds the cycles that cut into the finished part of a STEP import
  undercut.py        makes the cycles for edges under other material, checks the cutter against the part
  openProfile.py     fits an open Mill Profile to a STEP part: ends before the next wall, refuses the wrong side
  sideSelection.py   contours on a side of a STEP part, the rotary position that turns it to the tool
  arcFit.py          splines and ellipses as arcs
  toolLibrary.py     tool database (Tools/tools.json): cutters, materials, cutting data, tools; export/import
  machineModel.py    3D model of the machine (Machine/machine.json): STL parts, what carries and moves them
  machineLimits.py   spindle range, largest velocities and accelerations of the machine, limit RPM and feeds
  motionPlan.py      time of the moves with acceleration and corners, for the simulation
  machineKinematics.py axis positions of the machine model for the simulation
  collisions.py      collisions of the tool with the material and of the machine model (collisionWorker.py runs them)
  stlFile.py         reads STL files
  i18n.py            tr(): the texts in the chosen language
  translations/      one dictionary per language (de.py), check.py lists missing translations
Frontend/            pages and widgets (PySide6)
Macros/              Klipper config and macros
Examples/DXF/        drawings to try
Examples/Programs/   programs to try
Gcodes/              saved programs (.json), not in the repository
Tools/               tool database
Machine/             machine model and its STL files
```

### Adding a cycle

1. Write a function in `Backend/cycleMoves.py` that adds the moves to a `Toolpath` (`Backend/toolpath.py`) from the parameters and the `ToolData` of the active tool, raising `ToolpathError` where it can't.
2. Add a `Cycle` subclass in `Backend/Cycles/` with a unique `code` (saved in the program files) and `moves = staticmethod(cycleMoves.<function>)`, and mirror the function's checks in `errors(tool)`. Set `_points` to the X/Y parameter pairs that shift and rotate should move, implement `paint_xy`/`paint_xz` and `cut_shape` (the area it removes, for the 3D view), and write the hint texts `description` and `_hints` shown in the top bar, plus a schematic `sketch_xy` (and `sketch_xz` if the shared pocket section doesn't fit) from `Backend/sketch.py` whose elements name the parameters they show. Wrap every text shown to the user in `tr()` and add its German to `Backend/translations/de.py` (`python -m Backend.translations.check` lists the missing ones).
3. Import it in `Backend/Cycles/__init__.py`.

## License

Copyright (C) 2025-2026 joelg01

SimpleCAM is free software under the GNU General Public License, version 3 (see [LICENSE](LICENSE)). You may use, change and share it. If you pass it on, changed or not, the source code has to stay available under the same license.

It comes **without any warranty**. It moves a real machine: check every program in the simulation and be ready to stop the machine.
