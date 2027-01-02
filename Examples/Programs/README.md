# Example programs

Open one with **Load** > **Browse...** on the Program page. Save it under another name in `Gcodes/` before changing it, that folder isn't part of the repository.

| File | What it shows |
| --- | --- |
| `wheel_adapter.json` | Adapter for the wheel of a model car: a cross with rounded inside corners, made with four Open Rect Pockets, Mill Lines for the ends and two Circular Pockets for the stepped bore |
| `contour_pocket.json` | A DXF drawing in the program (`../DXF/plate_with_pocket.dxf`) and a Contour Pocket made from it, two islands stay standing |
| `hirth_coupling.json` | Hirth coupling Ø120 with 72 teeth on a round stock: the head tilted by 45° (B), a sloped Mill Line repeated around C with a Rotary Pattern |
| `five_sides.json` | A block milled from the top and four sides with Rotate Axes, then a chamfer with the head at 45° |
| `two_sides.json` | A STEP part (`../DXF/plate.step`) milled from both sides in two operations, each with its own Stock (*Size from Part*), zero and job |

In `two_sides.json` the first operation mills the top, the holes and the outline and leaves 4 mm of material below the part to clamp it. For the second one the part is turned over around X: it holds on its finished sides, the 4 mm come off and the pocket in the underside is milled. Select a cycle of an operation to see and simulate it, tick **Part** to compare it with the finished part. The second Stock is shown as a full block, without what the first operation has milled. The zero of both is the front left corner on the finished upper surface: the first operation uses **Datum 1**, the second one **Datum 2** (*Work Zero* of the Stock), save them on the Machine page or choose *Current one*.

All of them use the tool **T1** (a 5 mm end mill) in the material **EN-AW 6082**. The tool library isn't part of the repository: define T1 and the material with that name on the Prepare page, with cutting data for it, or choose your own on the Stock and Tool Change entries. Until then the cycles are marked red.

`hirth_coupling.json` and `five_sides.json` need the rotary axes B and C. Check a program in the simulation and set the work zero before running it on a machine.
