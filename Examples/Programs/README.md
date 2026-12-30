# Example programs

Open one with **Load** > **Browse...** on the Program page. Save it under another name in `Gcodes/` before changing it, that folder isn't part of the repository.

| File | What it shows |
| --- | --- |
| `wheel_adapter.json` | Adapter for the wheel of a model car: a cross with rounded inside corners, made with four Open Rect Pockets, Mill Lines for the ends and two Circular Pockets for the stepped bore |
| `contour_pocket.json` | A DXF drawing in the program (`../DXF/plate_with_pocket.dxf`) and a Contour Pocket made from it, two islands stay standing |
| `hirth_coupling.json` | Hirth coupling Ø120 with 72 teeth on a round stock: the head tilted by 45° (B), a sloped Mill Line repeated around C with a Rotary Pattern |
| `five_sides.json` | A block milled from the top and four sides with Rotate Axes, then a chamfer with the head at 45° |

All of them use the tool **T1** (a 5 mm end mill) in the material **EN-AW 6082**. The tool library isn't part of the repository: define T1 and the material with that name on the Prepare page, with cutting data for it, or choose your own on the Stock and Tool Change entries. Until then the cycles are marked red.

`hirth_coupling.json` and `five_sides.json` need the rotary axes B and C. Check a program in the simulation and set the work zero before running it on a machine.
