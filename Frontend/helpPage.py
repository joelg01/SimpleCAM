import html
import re

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QHBoxLayout, QWidget, QVBoxLayout, QListWidget, QListWidgetItem, QTextBrowser

from Backend.cycle import Cycle
from Backend.i18n import N_, tr
import Backend.Cycles # registers all cycle classes
from Frontend.CustomElements.cycleIcon import ICON_SIZE, cycle_icon
from Frontend.CustomElements.bottomBar import ActionBar
from Frontend.CustomElements.cyclesListWidget import CyclesListWidget
from Frontend.CustomElements.panelRow import panel_row
from Frontend.CustomElements.sketchView import SketchView
from Frontend.CustomElements.userLabels import UserBigLabel
from Frontend.CustomElements.userWidgets import UserInteractWidget, UserNoInteractWidget
from Frontend.colors import Colors, selected_item_style

SKETCH_SIZE = QSize(320, 200) # px of each picture of a cycle
TOPIC = Qt.UserRole # data of a topic row: the index in HelpPage.topics


def shortcuts_text():
    # the hotkeys of the main page, from where they are defined
    from Frontend import mainPage
    keys = CyclesListWidget.SHORTCUTS
    rows = [(tr("Add a cycle"), mainPage.ADD_CYCLE_KEY),
            (tr("Add a tool change, rotation or G-code line"), mainPage.ADD_OTHER_KEY),
            (tr("Save, load, create a program"), f"{mainPage.SAVE_KEY}, {mainPage.LOAD_KEY}, {mainPage.NEW_KEY}"),
            (tr("Export G-code"), mainPage.EXPORT_KEY),
            (tr("Undo, redo"), tr("{undo}, {redo} or Ctrl+Shift+Z").format(undo=mainPage.UNDO_KEY, redo=mainPage.REDO_KEY)),
            (tr("Copy, cut, paste cycles"), f"{keys['copy']}, {keys['cut']}, {keys['paste']}"),
            (tr("Move the selected cycles up, down"), f"{keys['up']}, {keys['down']}"),
            (tr("Duplicate the selected cycles"), keys["duplicate"]),
            (tr("Rename the selected cycle"), keys["rename"]),
            (tr("Shift, rotate the selected cycles"), f"{keys['shift']}, {keys['rotate']}"),
            (tr("Turn the selected cycles off or on"), keys["toggle"]),
            (tr("Move the selected cycles into the pattern above, out of their pattern"), f"{keys['into']}, {keys['out']}"),
            (tr("Delete the selected cycles"), keys["delete"]),
            (tr("Shift, rotate all cycles"), f"{mainPage.SHIFT_ALL_KEY}, {mainPage.ROTATE_ALL_KEY}")]
    return "\n".join(f"- {action}: **{key}**" for action, key in rows)


# the topics besides the cycles: title and text. **bold**, a line "## " is a heading, lines "- " a list
GUIDES = [
    (N_("Getting Started"), tr("""
SimpleCAM puts a milling program together from cycles: a pocket, a slot, a hole, ... The program is saved as a file with the cycles and their parameters. For the machine **the app calculates every move** of the cycles (the passes, the tool radius, the patterns) with the tool chosen in the program, and writes them into a G-code job. A cycle needs a **Tool Change before it**, with cutting data for the material of the program, else it can't be sent.

## The usual way
- **Prepare > Cutters** and **Materials**: enter your cutters and their cutting data per material once, **Prepare > Tools** puts the cutters into numbered tools.
- **New** or **Load** in the bottom bar of the Program page, choose the **Material** on the Stock entry.
- **Add Other > Tool Change** selects the tool for the cycles after it.
- **Add Cycle** adds the machining, its parameters are in the middle column.
- Check the views and the red marks of errors, then **Save**.
- Run it from the **Machine** page with **Send Program**.

## Coordinates
Z is the floor of a cut and **Stock in Z** the material above it that gets removed. With the workpiece zero on top of the stock, **Z is usually negative**: Z = -5 and Stock in Z = 5 cut 5 mm deep.

The program doesn't set the workpiece zero, the machine keeps its current one. Set it on the machine before starting.
""")),
    (N_("Program and Cycle List"), tr("""
The buttons on the right of the bottom bar switch between the pages **Program**, **Machine**, **Prepare**, **Settings** and **Help**, the one shown is marked; left of them are the actions of the page. The boxes of a page can be made wider or narrower by dragging the gap between them.

The left column lists the cycles in the order the machine runs them. The **Stock** at the top is the raw material, it doesn't move the machine. Its **Shape** is a block or a round bar along X, Y or Z. With an imported STEP part, **Size from Part** sets its size to the part plus the margins you choose. Press it again after a change of the part.

**Add Other > Stock (new Operation)** begins another operation, e.g. for the back of the part. The cycles below it, up to the next Stock, mill this stock:

- Each operation has its own stock, material, zero and datum, and **begins with a Tool Change of its own**. The rotary axes are at 0 there.
- The views, the simulation and the collision check show **the operation of the selected cycle**. Its stock is the full raw material, **what the operation before has milled isn't taken off**: give it the size the part has then.
- **Each operation is a job of its own.** On the Machine page **Send Operation** sends the one of the selected cycle, Export asks which one. Clamp the part and set its zero in between. **Send All Operations** runs all of them in one job, see the guide of the Machine page.
- **Work Zero** of each Stock chooses its zero: **Datum 1, 2, ...** is one saved on the machine, which the job loads at its start. To define it, move the tool to the zero of the part on the Machine page, set X, Y and Z to 0 there and press **Save** beside that Datum number. With two datums two parts can be clamped beside each other. **Current one** keeps the zero the machine has.
- Shifting or rotating all cycles works on the selected operation.

- **Add Cycle** and **Add Other** insert a new cycle below the selected one.
- Drag a cycle in the list to move it, or right-click it to move, duplicate, shift, rotate, copy, cut, turn off or delete it.
- **Name**, the first parameter (or **F2**), gives a cycle a name of your own. The small line below it in the list shows **its first point and the floor Z, and on the right how long it runs**, a pattern with all its copies. The time is that of the simulation at 100 % feed, without tool changes.
- **Ctrl + click** selects several cycles, **Shift + click** a range of them. Moving, dragging, duplicating, shifting, rotating, copying, turning off and deleting then work on all of them, the parameters show the one clicked last.
- The **checkbox** of a cycle turns it off without deleting it: **the machine skips it** (it is left out of the job), the views leave it out unless it is selected, and a turned off tool change or Rotate Axes doesn't change the following cycles. Tick it to turn it on again.
- **Copy and paste** works between programs: the cycles go to the clipboard and are pasted below the selected cycle. In a text editor the copied cycles paste as their G-code lines.
- **Modify Program** shifts or rotates all cycles at once and has Undo and Redo.
- A cycle with a **red background** would stop the program on the machine, its tooltip and the top bar say why.
- A cycle with an **orange background** cuts into the finished part of a STEP import, see Geometry Import.
- **Load** offers the programs opened last, "Browse..." opens any file. Programs to try are in the folder **Examples/Programs** of the app.
- The program name shows a * while there are unsaved changes. Loading another program or closing the window asks to save them.

## Patterns
A **Grid**, **Circle** or **Mirror Pattern** repeats all cycles in it. They are indented below it in the list and keep their own parameters, which describe the first copy.

- To repeat cycles you already have, select them (they have to follow each other), right-click them and choose **Repeat with Pattern**. **Add Cycle** also makes a pattern with a new cycle in it.
- **Patterns can be in patterns**: repeat a pattern like any other cycle, e.g. a circle of holes in a grid.
- **Select a cycle in the pattern** to add or paste another one below it. With the pattern selected it goes below the whole pattern.
- **Into Pattern above** and **Out of Pattern** in the right-click menu move a cycle in or out. When you drag a cycle below the last one of a pattern, move the mouse to the right to put it in, to the left to take it out.
- In these patterns **each cycle mills all its copies before the next one starts.** So a tool change in a pattern runs only once: drill all holes, change the tool, mill all pockets. Custom G-code in a pattern runs once too. Rotate Axes can't be in a pattern.
- The **Rotary Pattern** is different: it turns the axis A or C for each copy and **runs all its cycles there before it turns on**, tool changes too, e.g. to mill the same holes on 4 sides of a part. Put a Rotate Axes before it if the first side isn't the top. Its cycles describe the first copy, its center is a point on the line it turns around, in the original coordinates of the part. At the end the axis turns back. It can hold other patterns, but can't be in one itself.
- Moving, copying, turning off and deleting a pattern also does it with the cycles in it.
""")),
    (N_("Parameters"), tr("""
The middle column holds the parameters of the selected cycle.

- **Click the name of a parameter** to see its explanation and picture in the top bar without changing it. Clicking into the input shows them too.
- The pictures show what a parameter means, the orange part is the selected parameter.
- **Number inputs calculate**: 40/2, 3*2.5+1, (10+4)/2, pi*10. A comma works as a decimal point. The result is shown when you press Enter or leave the input.
- An input with a **red frame** is the reason of an error, the top bar shows the error in red.
- Tool numbers are chosen from the tool library, so only existing tools can be selected.
""")),
    (N_("Views"), tr("""
## 2D views
The top view (XY) and the side view (XZ) show the cycles over the gray stock, the selected one stronger.

- **Mouse wheel**: zoom on the cursor. **Drag**: move the view.
- **Click** a cycle to select it. The cycle under the mouse is outlined in orange in the views and in the list.
- **Show all cycles** ticked: the whole program. Not ticked: the cycles up to the selected one, to step through the program.

## Handles
The selected cycle has handles in the 2D views.
- **Square handles** are positions: drag one to move that point. **Shift** moves the whole cycle.
- **Round handles** are sizes: a diameter, a width or the stock beside a wall. They move only along their direction.
- In the side view the handles are the floor (Z) and the top of the material. **Shift** moves both.
- A cycle after **Rotate Axes** has handles too, where they lie on the part. A view only shows a handle that moves in its plane: tilted with B, the XY view moves the program Y of a point and the XZ view its program X, the floor and the top move along the tool.
- The handles snap to the points of other cycles, the stock corners, the zero and the grid. **Alt** turns snapping off, **Esc** cancels the drag. Each drag is one undo step.

## 3D view
The **3D** tab shows the part after the selected cycle (or all cycles), with the finished shapes, not the tool paths. Where the selected cycle would mill **in the air** (beside or above the stock, or where a cycle before it already milled) it is shown translucent.
- **Left mouse** rotates, **middle mouse** or **Ctrl + left mouse** moves, the **wheel** zooms on the cursor.
- **Grid** shows or hides the grid and the axes.
- **XY**, **XZ** and **YZ** in the corner of the view look straight at that plane. **Perspective** not ticked shows everything in the same scale, also what is further away, for exact views.

## Simulation
**Simulate** shows the moves of the whole program in the 2D and 3D views and plays them with the tool. They are the same moves the machine gets.
- The player below the views has play, play backwards and pause, the cycle before and after, the time and the speed (1x is as fast as the machine). Click or drag the time to go there. The markers in the color of the cycles show **when each cycle starts**: the tooltip of the mark below names the cycle, a click on it goes there.
- The colors show **cutting**, **plunging** and **travel** moves. Only the moves that have run are shown, not the ones ahead. The running cycle is green in the list, and **the 3D view cuts the stock as the tool moves**: what is left in corners or cut beside the shape of a cycle shows up there.
- **Path** shows or hides the lines of the moves, without them the cut surface is easier to see.
- It also cuts the cycles after **Rotate Axes**, from up to 8 directions. The part stays still and the tool tilts. A **Rotary Pattern with more than 4 copies** in different tool directions (e.g. tilted with B) isn't cut along its moves: **each copy shows its finished shape** when it starts, and its moves aren't checked for collisions with the material.
- With a **machine model** (Settings > Edit Machine Model) the 3D view shows the machine too: it stands still, and the workpiece moves with its table. The row below shows the positions of its axes, **red past their travel**, and "Doesn't fit on the machine" counts the cycles that go past it. **Datum X, Y and Z of the Stock** place the part on the machine: where the workpiece zero is, measured from the workpiece point of the model on the table. With the zero on top of the stock, Datum Z is the thickness of the stock. With **Center on Table** the stock stands with its middle on the workpiece point. **The datum is only for the simulation, the real machine uses its own zero**. **Machine** shows or hides it, a part that hides the view can be turned off in the editor (Visible).
- **Collisions** are checked in the background after every change: travel moves into the material, the shank of the tool where a cut is deeper than the cutter length (with a shank thicker than the cutter), and with a machine model its parts against each other, against the tool and against the stock block, also while the rotary axes turn between the cycles. Parts attached to each other and parts that can't move against each other aren't checked against each other. "Collisions" counts them per cycle, its tooltip lists them and a click goes to the next one. **Red marks on the time** show when, the text after the running cycle says what collides, and the 3D view draws the tool and the parts red.
- **A cycle needs a tool with cutting data** for the material of the Stock, else its moves can't be calculated. "Not simulated" counts those cycles, its tooltip says why.
- The time comes from the feeds at 100 % and the velocities and accelerations of the axes in the machine data. Tool changes and turning the rotary axes aren't in it, **the machine takes longer by them**. Custom G-code isn't simulated.
""")),
    (N_("Keyboard Shortcuts"), "SHORTCUTS"),
    (N_("Tools"), tr("""
The tool database is stored apart from the programs, so every program uses the same tools. Changes are saved right away. It has three pages under **Prepare**:

- **Cutters**: the catalog of cutter types with their geometry (diameter, cutter length, flutes, the corner radius at the tip, the shank diameter above the cutter length, by default the diameter) and a comment. The table on the right holds **the cutting data of the cutter in each material**: cutting speed, feed per tooth, finishing and plunge feed per tooth, cutting cross-section, Step Z and a comment. RPM and feeds are calculated like the machine does.
- **Materials**: the materials with a comment, and the same cutting data seen from the material: one row per cutter.
- **Tools**: the numbered tools of the machine. Each one is **a cutter of the catalog and its length** in the holder. The same cutter can be in several tools. A tool is named after its cutter and shows the cutter's geometry, which can also be changed there (that changes the cutter, so every tool with it). **A double-click on a tool opens its cutter**, for its cutting data.

**Add Cutting Data** adds a row for a material (or cutter) that has none yet, **double-click or type** into a cell to change it, a **right-click** on a row deletes it. **Modify** (or a right-click in the list) duplicates or deletes an entry, a duplicate keeps its cutting data.

## In a program
- Choose the **Material** on the Stock entry.
- **Tool Change** (M6 T<n>) selects a tool for the cycles after it. **The job for the machine writes the tool with its cutting data in that material before M6**, so the machine doesn't need the tool stored. A tool change is red if the database can't give the data: no material, no cutter or no cutting data for the combination.
- If the machine has another tool, it goes up, turns the spindle off and **waits until you have changed the tool and press Resume**, in the prompt of the app or in Mainsail. The views use the radius of the tool's cutter, before the first tool change a radius of 2.5 mm.

## Machine
- **Export to Machine** (Tools page) writes a .gcode file with one Tool line per tool in a material you choose. Run it on the machine to use the tools by hand.
- **Import from Machine** reads the machine's CNC_Mill/variables.cfg or an exported tools file. Each tool gets a cutter with the same geometry (a new one if there is none) and its cutting data for the material you name.
""")),
    (N_("Geometry Import"), tr("""
**Add Other > Import Geometry** puts a DXF drawing or the contours of a STEP part into the program, below the selected cycle like a tool change. It mills nothing: it shows where the contours lie, and makes cycles from them.

- **Place it** with X, Y, Z, Rotation Angle and Scale or drag one of its lines while it is selected. Its Reference Point (the white square) snaps to the stock and to other cycles, hold Alt to move it freely. The points of other cycles snap to the corners and centers of the drawing. **Z is the surface to mill**: new cycles begin there.
- **Click a contour** in the view, **Ctrl + click** adds more. The red arrows show its direction, a closed contour starts where you clicked it.
- **Single lines**: tick **Single Lines** above the view (or hold Shift), then a click takes only that line or arc, and Ctrl + click adds more. **Profile Left** or **Profile Right** mills along them with an open Mill Profile, the material on that side of the arrows. Connected lines become one path, others one cycle each. Along a STEP part the path ends before the next wall, and a side where the tool would cut into the part is refused. **The tool goes down beside the line**: in a pocket mill the inside first.
- **Choose above the view what to mill**: Pocket, Face, Profile Inside or Outside, Drill for circles, Profile Left or Right for open contours. The new cycles use the last tool below the drawing, set their depth next.
- **Many holes**: choose one circle and press **Equal Holes** above the view, then all circles of its size are chosen, in a STEP part only real holes. **Drill** makes one **Drill Points** cycle of all holes with the same depth. It lists their centers and the tool takes a short way between them.
- **Pocket** leaves the closed contours inside the chosen one standing as **islands**. To mill over some of them, choose the outer contour and with Ctrl + click only the ones that stay. To mill over all of them, empty Islands of the new cycle.
- **An existing Mill Profile, Contour Pocket or Drill Points** takes contours too: press **From Geometry** beside its Path, Islands or Holes, then click the contour. For Islands and Holes every click adds one or removes it.
- **The other direction**: press **Reverse** beside the Path of a Mill Profile. The same side is milled, the tool runs the other way, e.g. for conventional instead of climb milling.
- **The cycles hold a copy of the contour**: change them like any other cycle. Moving, replacing or deleting the drawing doesn't change them.
- **After Rotate Axes the drawing lies in the tilted plane.** Plane View (above the views) then shows that plane straight from above, untick it to see the part along its own axes.
- The drawing is saved in the program, the file isn't needed any more. **Replace File** loads a changed one in its place.
- Drawings to try are in the folder **Examples/DXF** of the app.

## A finished part (STEP)
Import Geometry also reads the **finished part** from a STEP file. Its contours are those seen **from above**. **Rotation around X, Y and Z** turn it (in this order, in degrees), then its contours are found again for the side that is up: 180 around X turns it upside down.

- **The 3D view shows the finished part** translucent while the import is selected, also inside the stock. Tick **Part** above the view to keep it visible for all cycles and in the simulation. Its edges only show while the import is selected, otherwise milled surfaces cover the part behind them, so you see how deep they really are.
- **A cycle that cuts into the finished part** gets an orange background in the list, its tooltip and the top bar say where. The app checks the moves of the tool, also beside and beyond the milled area, a moment after each change. Less than about 0.1 mm isn't reported (a little more for large parts). A cycle is checked against the next import above it, and against others that don't lie in the same place. It is only a warning, the program can still run. Turning the import off turns the check off.
- **To turn the part over by hand**, add a **Stock (new Operation)** with Add Other, copy the import below it and turn it with Rotation around X or Y. **Size from Part** on that Stock fits it. Cycles you already made don't turn with the part.
- **Z is the top of the part.** Its contours lie at their heights below it, each height is a layer that can be turned off.
- Shown are the edges around flat floors and along the foot of vertical walls. What the tool can't reach from above is left out.
- **New cycles get Z and Stock in Z from the part**: from the top of the part down to the floor of the contour. Where another cycle has already removed the material above, make Stock in Z smaller to save time.
- Where several edges lie on each other a click takes the **lowest** one. Turn off its layer to take the one above.
- **Pocket** keeps what stands on its floor as islands and mills over holes in it.
- **In the 3D view** click an edge, a surface or a wall: the wall of a pocket or a hole stands for its contour.
- **The sides of the part**: with the import selected, turn the 3D view and click a hole, a pocket or a face on a side, then choose what to mill. The program gets a **Rotate Axes** to that side, the cycle and a **Reset Rotation** after it. More cycles for the same side go below the same Rotate Axes. The app uses the rotary axes of the **machine model** and their travel and increments (Settings > Edit Machine Model), e.g. A and C or B and C, and says when they can't turn a side to the tool. Without a model it assumes A, B and C. With no A and no B axis an outer wall stands for the contour at its foot. **Run the simulation before milling**, it also checks collisions if the machine has a model.
- **A surface that runs on under other material**, e.g. the floor of a dovetail or T-slot groove, is chosen with its real edges. **Pocket** and **Face** mill the part of it a normal cutter reaches from above. Then add a Tool Change to a slitting, T-slot or dovetail cutter below, choose the surface again and press **Undercut**: it mills the covered edges from the open end of the groove, as close as the cutter and its neck get without touching the part. On the Cutters page enter its neck as the **Shank Diameter**, the height of its edges as the **Cutter Length** and the **Flank Angle** (90, or e.g. 60 for a dovetail cutter). **The cutter goes down beside the part, so there must be room at both ends.** In a groove higher than the cutter it mills only the lowest level: duplicate the cycle with a higher Z for the next one.
- **Click inside a surface** to choose it, and **Face** above the view to mill it flat down to its height. If nothing is in the way it is a Face Surface, else a Contour Pocket that goes over the open sides and stops at the walls. It is made for the last tool below the import: make it again for a bigger tool.
- **To face the top**, set Z lower than the top of the stock, by what should come off. With the size of the stock defined, Face starts at its top.
- **A floor with an open side**: Pocket stops at that edge and leaves material in its corners, **Face** goes past it.
- **Not read**: chamfers, slopes and curved surfaces. At a rounded floor edge the wall ends where the rounding begins, so check the depth.

## The path of a Mill Profile
A Mill Profile made from a drawing holds its path as text, which you can change or copy.

- **The start** of a closed contour is the element you clicked. To move it, press **From Geometry** beside Path and click where it should start.
- **The direction**: press **Reverse** beside Path, see above.
- **Files**: STEP parts and ASCII DXF with lines, arcs, circles, polylines, ellipses, splines and blocks, converted to mm.
""")),
    (N_("Rotary Axes"), tr("""
**Add Other > Rotate Axes** turns the rotary axes and mills the cycles after it on the turned part. A turns the table around X, C is mounted on A and turns around Z, B tilts the head around Y.

- The point X Y Z becomes **the zero of the cycles after it**, so a point on the face to mill makes Z0 that surface.
- **Reset Rotation** turns all axes back to 0 and the original zero.
- The views show cycles on the turned part in purple, where they land on the part.
- The views assume all axes are at 0 when the program starts.
""")),
    (N_("Machine"), tr("""
The **Machine** page runs the program of the Program page on the machine, through Moonraker (the server Mainsail uses too). Mainsail keeps working next to it.

- Enter the **IP address** of the machine on the right and press Connect. Port 7125 is used unless the address ends in :port. The app reconnects by itself and remembers the address.
- **Open Mainsail** opens the web interface of the machine in the browser, for what the app doesn't do (console history, config files, webcam, updates).
- The bar at the top shows the connection, the job with its progress and the feed override of the potentiometer.
- **Send Program** writes the job of the program as it is (saved or not), uploads it into the folder SimpleCAM on the machine and starts it. With several operations the button names the one it sends, that of the selected cycle.
- **Send All Operations** runs all operations in one job, **with as few tool changes as possible**: with a tool in the spindle every part is milled that needs it next. The cycles of one operation keep their order. All parts are clamped at the same time, each Stock has its own saved **Datum** as Work Zero. The question before the start shows the order. Between the parts the tool goes up to the highest Z. **The simulation shows one operation at a time**, so leave room for the tool and the spindle between the parts.
- **Send Selected** runs only the selected cycles, **Start from Selected** the program from the first selected cycle to the end. Both first set **the tool and the rotary position the program has there**, so they run like inside the program.
- Every start asks first. Cycles with errors are refused, correct them on the Program page.
- The views show **the tool of the machine in green** where it is now, on the turned part too, and the right column its position in program and machine coordinates.
- With a **machine model** (Settings > Edit Machine Model) the 3D view shows the machine as it stands now, **Machine** shows or hides it. The part lies at **the work zero that is active on the machine**, not at the datum of the Stock. The zero and the travel of the model have to match the real machine for that.
- While a job of this program runs, its **current cycle is marked green** in the list and named in the top bar. The machine reads the job a little ahead, so the mark can switch a moment before the tool gets there.
- **For a tool change** the machine goes up to the highest Z, turns the spindle off, parks like with Pause and waits. A prompt names the tool, on every page of the app and in Mainsail. Put the tool in and press **Resume** in either one, the other prompt closes. Cancel Job ends the job: **no tool is active then**, so the next job asks for its tool again. If the tool is in the spindle already, the job doesn't stop.
- **Pause**, **Resume** and **Cancel** control the running job. Pause turns the laser off, goes up to the highest Z, turns the spindle off and parks at the highest Y in the middle of X. Resume goes back over the paused point, turns the spindle on again, moves down and turns the laser on again if it was on (only with the laser safety closed). Cancel turns the laser off, goes up to the highest Z, turns the spindle off and the rotary axes back to 0, **the work zero stays**. The feed override stays on the potentiometer.
- The machine uses **the work zero it has now**, set it before starting, or the saved **Datum** chosen as the Work Zero of the Stock. The question before the start says which one.
- **Jog** moves X, Y and Z by the chosen step (A, B and C by an angle, only the axes the machine has, with Rotate_Axes around the current rotation point). An axis with an **Increment** in the machine model turns by whole increments, at least one. Off while a job runs.
- **Spindle**: Set starts the spindle with the speed beside it (or changes it while it runs), Stop stops it, e.g. to touch the part at a low speed. The range comes from the machine data, the speed it starts with from the settings. **It keeps running until it is stopped**, also when the app is closed. Off while a job runs.
- **Work Zero**: X = 0, Y = 0, Z = 0 make the tool tip that coordinate (G92), **Datum** saves and loads work zeros by number. A zero set while the axes are turned is only valid until the next Rotate_Axes.
- **Move To**: Home homes the axes that aren't homed, Rest and Tool Change move to those positions.
- The tab **Single Cycle** programs one cycle without changing the program: choose its kind, the tool (it starts on the tool of the machine) and its parameters, the views show it in orange over the program. Above the buttons is its **estimated time**, without the tool change. **Run Cycle** runs it with the work zero and the rotary position the machine has now, changing the tool first if the machine has another one. **Add to Program** puts a copy below the selected cycle. **History** below lists the cycles sent this way, with the values that differ from the one of the same kind before. **A click loads one with its tool**, replacing the inputs, to change it and run it again. A right-click deletes it. The cutting data come from the tool database as it is now.
- **Messages** shows what the machine answers (errors in red) and what the app sent. The line below sends a single command, Up and Down bring back earlier ones.
""")),
    (N_("Export G-Code"), tr("""
**Export** in the bottom bar of the Program page writes the program as a G-code file for other machines. The moves are the ones of the simulation. The Machine page works only with Klipper.

- **Format**: Klipper (the job of the Machine page as a file, it needs the macros of SimpleCAM), GRBL, LinuxCNC, Mach3, Fanuc / Haas or Marlin. The dialog says what each one needs.
- **Clearance Height**: a Z above the stock and all clamps. The tool goes there at the start, before and after a tool change and at the end. **Set the work zero before the start**, the file uses the one the machine has.
- **Max. Spindle Speed**: a cycle that needs more runs at this speed, with its feeds reduced by the same factor. It starts at the maximum of the machine data. The minimum spindle speed comes from there too, so set it for the machine you export for.
- **One File per Tool**: for machines without a tool change. Run the files in the order of their numbers, change the tool and set Z zero between them.
- LinuxCNC, Mach3 and Fanuc / Haas take **the tool lengths from the table of the controller**, not from the tools of the app. The T numbers have to match.
- **Rotary axes** (Rotate Axes, Rotary Pattern) only work in the Klipper format. Custom G-code is written unchanged.
- Cycles with errors are refused. The options are remembered for each format.
- **Check the file before running it on a machine for the first time**, in the preview of its controller and with the tool above the part.
""")),
    (N_("Settings"), tr("""
The **Settings** page chooses the language of the app, its color theme, how the views start and the default spindle speed.

- **Language**: English or German. Texts without a translation are shown in English.
- **Color Theme**: Blue, Light or Dark. The cycles keep their colors in every theme.
- **Colors of the Views**: the colors of the stock, the imported part, the selected cycle, the tool, the moves of the simulation and more. Click a color to choose another one, **Default** brings back the one of the app. They apply right away and stay the same in every theme. In 2D every cycle keeps its own color, the selected one is drawn stronger.
- Language and color theme are saved right away and **apply after a restart**. **Restart Now** in the bottom bar restarts the app, it asks to save the program first if it has unsaved changes.
- **Visualization at the start**: whether the views of the Program and Machine pages start in **2D** or **3D**, and whether the 3D view starts with its grid. They apply the next time the app starts, the tabs and the Grid checkbox of a view still switch while working.
- **Spindle Speed**: the speed the spindle input of the **Machine** page starts with, e.g. a low one for touching the part. It applies right away. The range comes from the machine data, without a choice it is the slowest speed.
- Programs and the tool database are saved the same way in every language, a program can be opened in either.
""")),
    (N_("Machine Model"), tr("""
**Settings > Edit Machine Model** holds the data of the machine and puts a 3D model of it together from STL files. The simulation shows it, see below.

## Machine Data
The first entry of the list. The programs use it also without a 3D model.
- **Min. and Max. Spindle Speed**: the RPM of a tool come from its cutting speed and stay in this range, its feeds follow the RPM. The Klipper macros Set_Spindle_RPM and Tool have limits of their own (3500 and 25000), **change them too**: below its minimum Set_Spindle_RPM turns the spindle off.
- **Max. Velocity X, Y and Z** in mm/min: moves in the job for Klipper and in the simulation are slowed down so that no axis has to be faster. Travel moves run at 15000 mm/min at most. Klipper has these values in mm/s in printer.cfg (max_velocity, max_z_velocity), times 60.
- **Acceleration X, Y and Z** in mm/s² (max_accel and max_z_accel of Klipper): only for the time of the simulation, the controller of the machine accelerates by itself. Corners are calculated like Klipper does, with its default corner speed of 5 mm/s.

## 3D Model

- Export **one STL file per part that moves as one piece** (frame, carriages, head, table), in mm, Z up, all from the same zero and with every axis at 0. Then they fit together without placing them.
- **Add STL** copies the files into the folder Machine of the app. **Modify** (or a right-click on a part) replaces the file of a part or deletes the part.
- **Attached to** is the part that carries it: the part goes along with every movement of that one.
- **Moved by** is the axis that moves it against that part, **Direction** where it goes when the axis value gets larger. **A table moves the opposite way of its axis**, choose the minus direction there.
- A, B and C turn the part around a line through the **Pivot**. For an axis that only stops at fixed angles, e.g. every 5 degrees, enter them as its **Increment**: Rotate Axes, the Rotary Pattern and the sides of STEP parts then only accept those angles. 0 is any angle.
- **Position** and **Rotation** place a file that was exported from another zero. Position, Pivot and the points of Carries are measured from the zero of the part it is attached to, so moving a part takes the parts attached to it along.
- **Carries** says which part holds the **tool** and which one the **workpiece** is on, each with a point: the spindle nose (where the length of a tool is 0) and the point on the table under the middle of the stock. **The simulation needs both.**
- **Configuration** saves the whole model with its STL files in one .zip file, as a backup or for another computer, and imports such a file. **The import replaces the current model**, it asks to save it first.
- **The sliders** below the view move the axes to check the model. Click a part in the view to select it, its arrow shows the movement. The buttons in the corner look straight at a plane and turn the perspective off, like in the other 3D views.
""")),
    (N_("Machine Setup (Klipper)"), tr("""
The jobs are plain G1/G2/G3 moves, split into pieces of at most 0.2 s so the feed override acts quickly, plus a few small macros (tool, spindle, rotary axes). They are in the folder **Macros** of the app, a copy of the Klipper config directory (~/printer_data/config).

- Copy changed files to the printer and **restart Klipper**.
- **Don't overwrite CNC_Mill/variables.cfg** on the printer: there it holds the tool table and the saved workpiece zeros.
- Programs define their tools themselves. To use tools by hand, load them with the file of **Export to Machine** or define one with the macro Tool.
- **Set the workpiece zero** before starting a program, e.g. with Set_Workpiece_Coordinates X=0 Y=0 Z=0. Save_Current_Coord_Sys DAT=n and Load_Saved_Coord_Sys DAT=n keep zeros.
- Before each cycle the job checks that the active tool has **the radius the moves were calculated for** (Check_Tool) and stops the program if not.
- Between cycles with the same tool **the spindle keeps running**, it stops at a tool change, a rotation, your own G-code and the end of the program.
- After a restart of Klipper the workpiece zero is gone: load or set it again.
- **The setup guide is Macros/README.md** in the folder of the app: installing, what to adapt to your machine, calibrating the spindle and the rotary axes, and what to do when something stops.
""")),
]


def text_to_html(text):
    # the guide format: **bold**, "## " headings, "- " lists, blank lines between paragraphs
    def bold(line):
        return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(line))
    parts, items = [], []
    for line in text.strip().splitlines() + [""]:
        line = line.strip()
        if line.startswith("- "):
            items.append(f"<li>{bold(line[2:])}</li>")
            continue
        if items:
            parts.append("<ul>" + "".join(items) + "</ul>")
            items = []
        if line.startswith("## "):
            parts.append(f"<h3>{bold(line[3:])}</h3>")
        elif line:
            parts.append(f"<p>{bold(line)}</p>")
    return "".join(parts)


def example_cycle(cycle_class):
    # an instance to read the texts and pictures from
    return cycle_class()


class HelpPage(QWidget):
    """
    Help: guides to the app and a topic per cycle with its description, pictures and the hint of every parameter,
    the texts the cycle classes show in the hint bar of the main page
    """
    def __init__(self):
        super().__init__()
        self.setStyleSheet(f"background-color: {Colors.background_page};")
        self.cycle = None # the cycle of the topic shown, None for a guide
        self.key = None # its parameter shown in the pictures

        # Topics Box
        topics_widget = UserInteractWidget()
        topics_box = QVBoxLayout(topics_widget)
        topics_box.setContentsMargins(0, 0, 0, 0)
        topics_box.addWidget(UserBigLabel(tr("Help")))
        self.topics_list = QListWidget()
        self.topics_list.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
        self.topics_list.setStyleSheet(f"""
            QListWidget {{ outline: 0; }}
            QListWidget::item {{ padding: 3px; }}
            QListWidget::item:hover {{ background-color: {Colors.background_light}; }}
            QListWidget::item:selected {{ {selected_item_style()} }}
        """)
        topics_box.addWidget(self.topics_list)

        # Content Box: pictures of a cycle above the text
        content_widget = UserNoInteractWidget()
        content_box = QVBoxLayout(content_widget)
        content_box.setContentsMargins(0, 0, 0, 0)
        self.title_label = UserBigLabel("")
        content_box.addWidget(self.title_label)
        self.sketches_row = QWidget()
        sketches_layout = QHBoxLayout(self.sketches_row)
        sketches_layout.setContentsMargins(8, 8, 8, 0)
        self.sketch_views = []
        for _ in range(2):
            view = SketchView()
            view.setFixedSize(SKETCH_SIZE)
            sketches_layout.addWidget(view)
            self.sketch_views.append(view)
        sketches_layout.addStretch()
        content_box.addWidget(self.sketches_row)
        self.text = QTextBrowser()
        self.text.setOpenLinks(False) # a parameter link shows it in the pictures
        self.text.setStyleSheet(f"QTextBrowser {{ background-color: {Colors.background_light}; border: 0px; "
                                f"padding: 8px; font-weight: normal; color: {Colors.text}; }}")
        self.text.document().setDefaultStyleSheet(
            f"a {{ color: {Colors.text}; text-decoration: none; }} h3 {{ color: {Colors.accent}; }}")
        font = QFont(self.text.font())
        font.setPointSize(10)
        self.text.setFont(font)
        content_box.addWidget(self.text)

        # the boxes side by side, their widths can be dragged
        middle_widget, _ = panel_row([(topics_widget, 240, 180), (content_widget, None, 400)])
        self.actions = ActionBar() # nothing to do in the bottom bar besides the page buttons

        main_layout = QVBoxLayout(self)
        main_layout.addWidget(middle_widget)

        self.topics = [] # per topic: (title, text) of a guide or a cycle class
        self.fill_topics()
        self.topics_list.currentItemChanged.connect(self.topic_selected)
        self.text.anchorClicked.connect(lambda url: self.show_parameter(url.toString().split(":", 1)[1]))
        self.show_topic(0)

    def fill_topics(self):
        # the guides, then the cycles in the order of the menus, each group under a heading
        cycles = [cls for cls in Cycle.__subclasses__()]
        groups = [(tr("Guides"), GUIDES),
                  (tr("Cycles"), [cls for cls in cycles if cls.starts_operation] # the stock first, like in a program
                   + [cls for cls in cycles if not (cls.other or cls.pattern)]),
                  (tr("Patterns"), [cls for cls in cycles if cls.pattern]),
                  (tr("Other"), [cls for cls in cycles if cls.other and not cls.starts_operation])]
        for heading, topics in groups:
            item = QListWidgetItem(heading)
            item.setFlags(Qt.NoItemFlags) # a heading, not a topic
            font = item.font()
            font.setBold(True)
            item.setFont(font)
            item.setForeground(QColor(Colors.text))
            self.topics_list.addItem(item)
            for topic in topics:
                if isinstance(topic, tuple):
                    item = QListWidgetItem(tr(topic[0]))
                else:
                    item = QListWidgetItem(topic.name)
                    item.setIcon(cycle_icon(example_cycle(topic), pixel_ratio=self.devicePixelRatioF()))
                item.setData(TOPIC, len(self.topics))
                self.topics_list.addItem(item)
                self.topics.append(topic)

    def show_topic(self, index):
        # selects topic index of self.topics, the list shows it
        for row in range(self.topics_list.count()):
            if self.topics_list.item(row).data(TOPIC) == index:
                self.topics_list.setCurrentRow(row)
                return

    def show_cycle_topic(self, cycle_class):
        # the topic of a cycle class, e.g. the one selected on the main page
        if cycle_class in self.topics:
            self.show_topic(self.topics.index(cycle_class))

    def show_guide(self, title):
        for index, topic in enumerate(self.topics):
            if isinstance(topic, tuple) and topic[0] == title:
                self.show_topic(index)

    def topic_selected(self, item, previous = None):
        if item is None or item.data(TOPIC) is None:
            return
        topic = self.topics[item.data(TOPIC)]
        self.key = None
        if isinstance(topic, tuple):
            title, text = topic
            self.cycle = None
            self.title_label.setText(tr(title))
            self.sketches_row.hide()
            self.text.setHtml(text_to_html(shortcuts_text() if text == "SHORTCUTS" else text))
            return
        self.cycle = example_cycle(topic)
        self.title_label.setText(topic.name)
        self.show_cycle()

    def show_parameter(self, key):
        self.key = None if key == self.key else key # a second click shows the whole cycle again
        self.show_cycle()

    def parameter_hint(self, key):
        # the hint without the name in front and without values calculated from the example
        label = self.cycle.params[key][0]
        text = self.cycle.hint(key).removeprefix(label + ":").strip()
        text = "\n".join(line for line in text.splitlines() if not line.startswith(tr("Current values:")))
        return re.sub(r"^(\**)(\w)", lambda m: m.group(1) + m.group(2).upper(), text) # it continued after the name

    def show_cycle(self):
        cycle = self.cycle
        sketches = cycle.sketches(self.key)
        selected = cycle.selected_sketch(self.key) if self.key is not None else None
        for index, view in enumerate(self.sketch_views):
            elements = sketches[index] if index < len(sketches) else []
            view.set_sketch(elements, self.key, None if selected is None else index == selected)
            view.setVisible(bool(elements))
        self.sketches_row.setVisible(bool(sketches))

        def bold(text):
            return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(text)).replace("\n", "<br>")
        parts = [f"<p>{bold(cycle.description)}</p>"]
        if not (cycle.starts_operation or cycle.pattern or cycle.reference or cycle.makes_toolpath() or cycle.code == "Custom_Gcode"):
            parts.append(f"<p>{tr('Klipper macro:')} <b>{html.escape(cycle.code)}</b></p>")
        keys = list(type(cycle)._default_params)
        if keys:
            heading = f"<h3>{tr('Parameters')}</h3>"
            parts.append(heading + f"<p>{tr('Click a parameter to see it in the pictures.')}</p>" if sketches else heading)
            rows = []
            for key in keys:
                background = f' style="background-color: {Colors.background_button};"' if key == self.key else ""
                rows.append(f'<tr{background}><td width="170"><a href="param:{key}"><b>{html.escape(cycle.params[key][0])}'
                            f'</b></a></td><td>{bold(self.parameter_hint(key))}</td></tr>')
            parts.append('<table cellspacing="0" cellpadding="5">' + "".join(rows) + "</table>")
        if cycle.pattern:
            parts.append(f"<p>{tr('How to fill a pattern and put one into another: see the guide Program and Cycle List.')}</p>")
        scroll = self.text.verticalScrollBar().value()
        self.text.setHtml("".join(parts))
        self.text.verticalScrollBar().setValue(scroll if self.key is not None else 0)
