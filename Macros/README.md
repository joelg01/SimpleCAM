# Setting up the machine (Klipper)

This folder is a copy of the Klipper config directory of the mill (`~/printer_data/config`). This guide sets up a machine for the jobs of SimpleCAM, from a working Klipper to the first job.

- [What you need](#what-you-need)
- [Install](#install)
- [Adapt it to your machine](#adapt-it-to-your-machine)
- [Connect the app](#connect-the-app)
- [Check it step by step](#check-it-step-by-step)
- [Tools, length and zero](#tools-length-and-zero)
- [Tool change, pause and cancel](#tool-change-pause-and-cancel)
- [Emergency stop](#emergency-stop)
- [Rotary axes](#rotary-axes)
- [Handwheel](#handwheel)
- [Updating](#updating)
- [When something stops](#when-something-stops)

> **The macros move a real machine.** Read what a step does before you run it, keep a hand at the emergency stop, and run the first jobs in the air without a part.

## What you need

- A mill that already runs on Klipper: the motors turn the right way and X, Y and Z home.
- Moonraker and Mainsail. Mainsail's `mainsail.cfg` has to be there, the macros build on its pause, resume and cancel.
- Shell access (SSH) to the Klipper host, only for the extras (rotary axes, emergency stop).
- **Z homes upwards**, to an endstop at the top. `G28` homes Z first and then moves X and Y, and the macros take the highest Z as the safe height.

The files:

| File | What it is |
| --- | --- |
| `printer.cfg` | The config of the author's mill. **Use it as an example, not as it is**: pins, travel and the spindle are of that machine |
| `CNC_Mill.cfg` | Includes the macros below and sets up `[save_variables]` and `[gcode_arcs]` |
| `CNC_Mill/Job.cfg` | What the jobs use between the moves: `Check_Tool`, `Retract_Z`, `Cycle_Error` |
| `CNC_Mill/Tool.cfg` | Tool table and tool change: `Tool`, `Edit_Tool`, `M6`, `List_Tools` |
| `CNC_Mill/small_macros.cfg` | Homing, resting position, spindle, work zero and datums |
| `CNC_Mill/Rotary.cfg` | `Rotate_Axes` and `Reset_Rotation` |
| `CNC_Mill/Update_Feedrate.cfg` | Feed override from a potentiometer |
| `CNC_Mill/variables.cfg` | Saved values: on the machine the tool table, the active tool and the datums |
| `macros.cfg` | `PAUSE`, `RESUME` and `CANCEL_PRINT` for a mill, laser on and off |
| `rotary_frame.py`, `emergency_stop.py` | Extensions of Klipper ("extras") |
| `install_extras.sh` | Links the extras into Klipper |
| `TestBench/` | Config of a small test machine without rotary motors |

## Install

1. **Back up** the config directory of the printer.
2. Copy `CNC_Mill.cfg`, `macros.cfg` and the folder `CNC_Mill/` into `~/printer_data/config`, for example in Mainsail under *Machine*. Add `rotary_frame.py`, `emergency_stop.py` and `install_extras.sh` if you use them. Keep your own `printer.cfg`.
3. Put these lines at the top of your `printer.cfg`, **in this order**, because `macros.cfg` replaces macros of `mainsail.cfg`:

   ```
   [include mainsail.cfg]
   [include CNC_Mill.cfg]
   [include macros.cfg]
   ```

4. If you use the extras, link them into Klipper (once, as the normal user without `sudo`):

   ```
   bash ~/printer_data/config/install_extras.sh
   sudo systemctl restart klipper
   ```

   It links every extra of the config folder into `~/klipper/klippy/extras` and hides them from Klipper's git status. Another Klipper folder can be given as an argument. **Klipper doesn't start if the config has `[rotary_frame]` or `[emergency_stop]` and the extra isn't linked.**
5. Adapt the config (next chapter) **before you start a job**, then restart Klipper.

## Adapt it to your machine

Some values in these files fit only the author's mill.

### Sections of printer.cfg

| Section | Needed | What for |
| --- | --- | --- |
| `[stepper_x]`, `[stepper_y]`, `[stepper_z]` | yes | `position_max` is used as the highest position: the tool change, pause and turning the rotary axes go to the highest Z. **Set it to what the machine can really reach** |
| `[output_pin spindle]` with `pwm: true` | for a spindle Klipper controls | `Set_Spindle_RPM`. Without it the macros only write a message, turn the spindle on yourself |
| `[temperature_sensor feed_override]` | with `Update_Feedrate.cfg` | The potentiometer, see below |
| `[rotary_frame]`, `[manual_stepper axis_a]`, `axis_b`, `axis_c` | only with rotary axes | See [Rotary axes](#rotary-axes) |
| `[emergency_stop]` | recommended with a button | See [Emergency stop](#emergency-stop) |
| `[pwm_tool laser]`, `[output_pin laser_air]`, `[gcode_button laser_safety]` | only with a laser | `M3`, `M5`, `M8`, `M9`. Leave them out without one |
| `[skew_correction]` | no | If you use it, it has to be **above** `[rotary_frame]` |
| `[idle_timeout]` | recommended | The time after which Klipper turns the motors off also runs during a tool change. The example has 1800 s: **after it the machine has to be homed again and the job is lost** |

`[gcode_arcs]`, which the jobs need for `G2` and `G3`, and `[save_variables]` are in `CNC_Mill.cfg`. Klipper allows only one `[save_variables]`: if your config already has one, keep a single one and put `pi = 3.14159265` into its file.

### Resting position

**Every job ends with `Resting_Position`, which goes to fixed positions of the author's mill: Z152, Y235, X80.** On a smaller machine that is outside the travel and the job ends with an error. This version fits any machine. Put it into your `printer.cfg` **below the includes**, where it replaces the other one:

```
[gcode_macro Resting_Position]
description: "Move to Resting Position: highest Z, then highest Y, then the middle of X."
gcode:
    {% set low = printer.toolhead.axis_minimum %}
    {% set high = printer.toolhead.axis_maximum %}
    _Rotary_Reset
    SAVE_GCODE_STATE NAME=state
    G28
    G90
    Machine_Coordinates
    G1 Z{high.z} F6000
    G1 Y{high.y} F6000
    G1 X{(low.x + high.x) / 2} F6000
    RESTORE_GCODE_STATE NAME=state
```

`Tool_Changing_Position` has fixed positions too, but only for use by hand: the jobs don't call it. `TestBench/printer.cfg` has an example for both.

### Spindle

`Set_Spindle_RPM` in `CNC_Mill/small_macros.cfg` turns the RPM into the value of the PWM pin with a curve measured on the author's spindle:

```
value = a * rpm * rpm + b * rpm + c
```

For your spindle:

1. Take out the tool. Set a few values by hand, e.g. `SET_PIN PIN=spindle VALUE=0.3`, 0.5, 0.7 and 0.9 (with `scale: 1`), and measure the RPM of each one.
2. Fit the curve through them, e.g. a polynomial trend line of order 2 in a spreadsheet with the RPM as X and the value as Y. If the speed is proportional to the value, `a` and `c` are 0 and `b` is 1 divided by the highest RPM.
3. Enter `a`, `b` and `c`, then check with `Set_Spindle_RPM RPM=10000` and turn it off with `RPM=0`.

**The range is 3500 to 25000 RPM in three places**, change all of them: `Set_Spindle_RPM` (below the lowest it turns the spindle **off**), the macro `Tool` in `CNC_Mill/Tool.cfg`, and the machine data in the app (Settings > Edit Machine Model).

The jobs wait 1 s after turning the spindle on. If yours needs longer, change `DWELL_SPINDLE` in `Backend/toolpath.py` of the app (in ms) and the `G4 P1000` of `RESUME` in `macros.cfg`.

### Feed override

`Update_Feedrate.cfg` reads a potentiometer 5 times per second and sets the feed with `M220`. The potentiometer is wired as a temperature sensor whose "temperature" is the feed in percent (`[adc_temperature potentiometer]` in the example), 95 to 105 count as 100.

**Without a potentiometer remove the line `[include CNC_Mill/Update_Feedrate.cfg]` from `CNC_Mill.cfg`**, otherwise it reports an error all the time. You can still set the feed in Mainsail.

## Connect the app

The app talks to Moonraker (port 7125) without an API key. Moonraker has to accept the computer: its network has to be in `trusted_clients` of `moonraker.conf`, e.g.

```
[authorization]
trusted_clients:
    192.168.0.0/16
```

Everyone in these networks can move the machine, so don't open it to the internet. Then:

1. Open the **Machine** page, enter the IP address of the machine and press **Connect**. The bar at the top says *ready*.
2. Under **Settings > Edit Machine Model** enter the **machine data**: the spindle range, and the largest velocity and acceleration of each axis as in `[printer]`. Klipper has mm/s, the app wants the velocities in **mm/min** (times 60). Jobs then never ask for more than the machine can do.
3. Enter your cutters, materials and tools on the **Prepare** page.

## Check it step by step

Do this once after the setup, **without a tool and a part**. Enter the commands in the console of Mainsail or in the line below the messages of the Machine page.

| Command | What has to happen |
| --- | --- |
| `G28` | Z goes up first, then X and Y home |
| `_Machine_Move Z=<a little below the highest>` | Z goes there and nothing else moves |
| `Set_Spindle_RPM RPM=10000`, then `RPM=0` | The spindle runs and stops |
| `Tool TOOL_NUMBER=1 DIAMETER=6 CUTTER_LENGTH=20 CUTTING_SPEED=200 FEED_PER_TOOTH=0.03 TOOTH_COUNT=2 CUTTING_CROSSSECTION=2 STEP_Z=2 LENGTH=0` | The console shows the data of the tool with its RPM and feed |
| `M6 T1`, then `List_Tools` | T1 is marked as active |
| `Resting_Position` | Z goes up first, then Y, then X |
| `QUERY_EMERGENCY_STOP` (with the extra) | `RELEASED`, and `PRESSED` after pressing the button |

Then the first job, still in the air:

1. Write a small program in the app: a tool change and one cycle. Play the simulation.
2. Home, jog to the middle of the travel, high above the table, and set X, Y and Z to 0 there.
3. Send the program. Press **Pause** and **Resume** once while it runs.
4. Repeat it with two tools and watch the tool change.

## Tools, length and zero

**Programs bring their tools along**: in front of each tool change the job writes a `Tool` line with the data of the app. You only need the tool macros for work by hand.

| Macro | What it does |
| --- | --- |
| `Tool TOOL_NUMBER=n DIAMETER=... LENGTH=...` | Stores a tool, calculates its RPM and feeds. It doesn't select it. `FEED_PER_TOOTH_FINISH` (default 0.02) and `FEED_PER_TOOTH_PLUNGE` (default a quarter of `FEED_PER_TOOTH`) are optional |
| `Edit_Tool TOOL_NUMBER=n LENGTH=...` | Changes single values of a stored tool |
| `M6 T<n>` | Selects a tool and applies its length |
| `List_Tools` | Prints the table |
| `Set_Workpiece_Coordinates X=0 Y=0 Z=0` | The tip of the active tool is at these coordinates now. It always sets all three, an axis you don't give becomes 0. The app's jog panel sets one axis alone |
| `Save_Current_Coord_Sys DAT=n` | Saves the current zero as datum n |
| `Load_Saved_Coord_Sys DAT=n` | Brings it back. In the app a Stock can load one with **Work Zero** |

**Tool length.** `LENGTH` is how far the tool sticks out from a reference, e.g. the spindle nose, or how much longer it is than a reference tool with length 0. Use the same reference for all tools. A longer tool has the larger value. To measure the difference, touch the same surface with both tools and compare the machine Z: the longer tool touches at the higher one.

**Zero.** Touch off with the tool that is active (`M6`), so that its length is counted. After that the zero is right for every other tool whose length is right. Datums are saved without the tool length, so they stay valid with every tool. They are positions of the machine: after moving the vise or the part set them again. **A zero that isn't saved is lost** when Klipper restarts, so save it as a datum.

`G53` to `G59` are left out on purpose, so a program of another CAM can't move the zero unnoticed.

## Tool change, pause and cancel

**In a job, `M6` waits for you** if another tool is active: the machine goes to the highest Z, turns the spindle off and goes to the highest Y and the middle of X. The app and Mainsail both show which tool to put in.

- **Resume** (in either one) applies the length of the new tool and goes on. You can still correct it before: `Edit_Tool TOOL_NUMBER=n LENGTH=...`.
- **Cancel** ends the job. No tool is active then, because the machine can't know which one is in the spindle: the next job asks for its tool again. For work by hand select it with `M6 T<n>`.
- From the console, without a job, `M6` only switches the data.

**Pause** turns the laser off, goes up, turns the spindle off and parks. **Resume** goes back over the point, turns the spindle on again and moves down. **The machine doesn't stop at once**: Klipper plans about a second ahead and finishes those moves and a running macro first. In danger use the emergency stop.

**Cancel** turns the laser off, goes up to the highest Z, turns the spindle off and turns the rotary axes back to 0. The work zero stays. If the machine isn't homed any more (motors off after a long pause) it can't move: then the tool stays where it is and turned axes stay turned.

## Emergency stop

**The button has to cut the power of the motors and the spindle in hardware.** The extra `emergency_stop.py` shuts Klipper down in addition, without waiting for the running G-code like an `M112` in a `[gcode_button]` does. It is software: it needs a running host and board and doesn't replace the hardware.

1. Use a contact that **opens** when the button is pressed, so a broken wire stops the machine too.
2. Link the extra (see [Install](#install)) and set the pin. For a contact that feeds the pin with 3.3 V:

   ```
   [emergency_stop]
   pin: ~!PC15
   ```

3. Restart the Klipper service and check both states with `QUERY_EMERGENCY_STOP`.

After a stop release the button, then `FIRMWARE_RESTART`, and home again. While the button is pressed Klipper doesn't start. A shutdown also turns off the `enable_pin` of every stepper: **a heavy Z axis can sink** if nothing holds it.

## Rotary axes

Skip this chapter without rotary axes and leave `[rotary_frame]` out. The axes turn while nothing is milled, then the part is milled (indexed, no simultaneous movement). You can have any of them:

| Axis | What it does | A positive angle |
| --- | --- | --- |
| A | Tilts the table around X | The +Y side of the table goes **down** |
| B | Tilts the head around Y | The right hand rule around Y: at +90 the tool tip points to **-X** |
| C | Turns the table around Z, mounted on A | The table turns **clockwise** seen from above |

### Motors

Define a `[manual_stepper axis_a]`, `axis_b` or `axis_c` for each axis, with `rotation_distance: 360` for a motor that drives the axis directly (and `gear_ratio` for a gear), so that positions are degrees.

**The axes don't home.** Klipper takes the angle they have when it starts as 0. So turn them to 0 before every start or restart of Klipper, and never restart it with a turned axis.

Check the direction with a small angle and nothing in the way:

```
MANUAL_STEPPER STEPPER=axis_c ENABLE=1
MANUAL_STEPPER STEPPER=axis_c MOVE=10 SPEED=10
MANUAL_STEPPER STEPPER=axis_c MOVE=0 SPEED=10
```

If it turns against the table above, invert its `dir_pin` with `!`.

### Measure where the axes are

`[rotary_frame]` needs the position of each axis in **machine coordinates** (mm). An error there is an error on every turned side of the part, so measure carefully. An axis without its values refuses to turn.

To read the positions, run `Machine_Coordinates`: then Mainsail shows machine coordinates, **without the tool length**. It stays like this until you set or load a zero. Turn the axes with `MANUAL_STEPPER` like above, because `Rotate_Axes` needs the values you are about to measure. **Go up before each turn.**

**C axis.** Find the middle of a pin or hole on the table at C 0 and again at C 180 (A stays at 0). The axis is in the middle between them:

```
c_axis_x = (X at 0 + X at 180) / 2
c_axis_y = (Y at 0 + Y at 180) / 2
```

**A axis.** Find the center of a ball (e.g. a tooling ball fixed to the table) in Y and Z at A 0 and at A 90. `dY` and `dZ` are the values at 90 minus those at 0:

```
a_axis_y = Y at 0 + (dY + dZ) / 2
a_axis_z = Z at 0 - (dY - dZ) / 2 - tool length
```

**B axis.** Touch the same point with the tip of the same tool at B 0 and at B 90. `dX` and `dZ` are again the values at 90 minus those at 0, and the tool length is the one of the tool table:

```
head_tool_zero_x = (dX + dZ) / 2
head_tool_zero_z = head_tool_zero_x + tool length - dX
```

`head_tool_zero_z` is negative if the pivot is above the spindle nose. Touching with the round side of the tool needs its radius taken into account.

Then enter the values, with the section **below** `[skew_correction]`:

```
[rotary_frame]
head_tool_zero_x: 0
head_tool_zero_z: -100
a_axis_y: 120
a_axis_z: 40
c_axis_x: 118
c_axis_y: 120
```

### Check it

1. Set a zero on a point of a part. Jog a few mm above it and note the position.
2. `Rotate_Axes C=90 X=0 Y=0 Z=0` goes up to 5 mm below the highest Z, turns the axis and keeps the zero on the same point of the part.
3. Go to X0 Y0 a few mm above it. The tip has to be over the same point as before. Repeat it with A and B, **with small angles first**.
4. `Reset_Rotation` turns back to 0 and brings the original zero back.

`Rotate_Axes` only goes up, it doesn't know where the part, the vise or the head are. Use the simulation with a machine model in the app to look for collisions.

Good to know:

- The point given with X Y Z becomes the zero of the cycles after it.
- Only B turns the program axes, so that Z always points along the tool. A and C carry the zero along with the table, X and Y stay parallel to the machine.
- A zero set while an axis is turned is only valid until the next `Rotate_Axes`.
- `TestBench/CNC_Mill/Rotary.cfg` only simulates the turn. With it you can try turned programs on a machine without rotary motors.

## Handwheel

The folder `Handwheel/` of the repository has the firmware of a wireless handwheel for an M5Stack Basic Core. It is optional. It talks to Moonraker like the app, so its network has to be in `trusted_clients` too, or it needs an API key.

1. Install [PlatformIO](https://platformio.org/).
2. Copy `Handwheel/include/config.example.h` to `config.h` in the same folder and enter the WiFi, the address of the machine and the jog steps. The file explains every value, also the wiring of an optional encoder wheel.
3. Connect the M5Stack with USB and run `pio run -t upload` in the folder `Handwheel`.

It doesn't jog while a job runs or is paused, also not during a tool change: what you press then is dropped and the screen says why. The state is read twice per second, so **don't press it just when a job starts**.

## Updating

- Copy the changed files to the printer and restart Klipper (`RESTART`). After a change to a `.py` file restart the service instead: `sudo systemctl restart klipper`. Never while a job runs.
- **Never overwrite `CNC_Mill/variables.cfg` on the printer.** It holds the tool table and the datums there.
- **Keep your own values** when you copy a newer `small_macros.cfg` or `Tool.cfg`: the spindle curve and the RPM range. What you put into your `printer.cfg` below the includes, like `Resting_Position`, stays.
- `Tool.cfg` and `macros.cfg` belong together (the tool change uses both), always copy both.
- The app says so before a job if the macros on the machine are too old to wait at a tool change.
- After reinstalling Klipper run `install_extras.sh` again.

## When something stops

| Message or problem | What to do |
| --- | --- |
| `Section 'rotary_frame' is not a valid config section` (or `emergency_stop`) | The extra isn't linked: run `install_extras.sh` and restart the service. Or remove the section |
| `Must home axis first` | Home with `G28`. After a shutdown or when the motors were off too |
| `Move out of range` at the end of a job | `Resting_Position` has the positions of another machine, see [Resting position](#resting-position) |
| `Move out of range` within a job | The zero is too close to the end of the travel, or `LENGTH` of the tool is wrong |
| `No valid tool active` | No tool is selected, e.g. after a cancelled tool change: `M6 T<n>`. Or the cycle has no tool change before it |
| `The moves were calculated for tool radius ...` | Another tool is active than the app calculated with. Add a tool change to the program, or send it again after changing the tool |
| `M6: tool n is not defined` | The app has no cutting data of the tool for the material, or you used `M6` by hand before `Tool` |
| `M6: the job is paused` | Resume or cancel first, the tool change belongs to the job |
| `Rotate_Axes: ... is not calibrated` | Enter the values of this axis in `[rotary_frame]` |
| `No saved coordinate system for DAT=n` | Set the zero and save it with `Save_Current_Coord_Sys DAT=n` |
| A `Cycle_Error` message | The app couldn't calculate a cycle, the message says why. The Machine page doesn't send such a job |
| An error about `temperature_sensor feed_override` again and again | No potentiometer: remove `Update_Feedrate.cfg` from `CNC_Mill.cfg` |
| The app doesn't connect, but Mainsail works | The network of the computer isn't in `trusted_clients`, or the port isn't 7125 |
| The spindle doesn't turn at a low speed | Below the lowest RPM `Set_Spindle_RPM` turns it off |
