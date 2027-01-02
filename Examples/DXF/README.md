# Example drawings

Load one with **Add Other** > **Import Geometry**. The drawings are in mm, 2D, in the DXF format R12, the part is a STEP file. The layers can be turned off in the parameters of the drawing.

| File | What it shows | Try |
| --- | --- | --- |
| `plate_with_pocket.dxf` | Plate 120 × 80 with a pocket, two islands, four corner holes and one in the round island | Click the pocket, then *Pocket*: the islands stay standing. Click the holes (Ctrl + click), then *Drill*. Click the outline, then *Profile Outside*. Tool up to 10 mm |
| `islands.dxf` | Slot shaped pocket with five islands, some close to each other or to the wall | *Pocket* with a 3 mm tool gets around the small block at the lower wall, a 5 mm tool leaves the material beside it |
| `letters.dxf` | The letters CAM in a frame, 30 mm high | Click the three letters (Ctrl + click), then *Pocket*: engraved letters, the inside of the A stays. Click the frame, then *Pocket*: raised letters. Tool up to 5 mm |
| `flange.dxf` | Flange Ø90 with a ring shaped pocket, a bore and six bolt holes | Click the Ø54 circle, then *Pocket*: the ring around the Ø30 hub. *Drill* for the bolt holes |
| `plate.step` | Finished part 100 × 60 × 10: a pocket with a stud and a through hole, a Ø8 hole and a step that is open on three sides | Click the pocket, then *Pocket*: it gets Z -5, the stud stays standing, the hole is milled over. Click the holes, then *Drill*: they go through to Z -10. Click inside the stud or the step, then *Face*. Tool up to 6 mm |
| `open_profiles.dxf` | Open contours: a shoulder, a wave shaped groove, and a closed slot | *Profile Left* or *Profile Right* on the shoulder, *Pocket* on the slot |
