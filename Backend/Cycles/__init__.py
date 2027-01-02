# Importing this package registers every cycle class for Cycle.__subclasses__()
# (the "Add Cycle" and "Add Other" menus and Program.load()). The import order is the menu order.
# A new cycle only has to be added here.
from Backend.Cycles.cycleToolChange import CycleToolChange
from Backend.Cycles.cycleRotateAxes import CycleRotateAxes
from Backend.Cycles.cycleResetRotation import CycleResetRotation
from Backend.Cycles.cycleMillFace import CycleMillFace
from Backend.Cycles.cycleMillLine import CycleMillLine
from Backend.Cycles.cycleMillArc import CycleMillArc
from Backend.Cycles.cycleMillOpenRectPocket import CycleMillOpenRectPocket
from Backend.Cycles.cycleMillRectPocket import CycleMillRectPocket
from Backend.Cycles.cycleMillCircularPocket import CycleMillCircularPocket
from Backend.Cycles.cycleMillSlot import CycleMillSlot
from Backend.Cycles.cycleDrillHole import CycleDrillHole
from Backend.Cycles.cycleDrillPoints import CycleDrillPoints
from Backend.Cycles.cycleMillCircularStem import CycleMillCircularStem
from Backend.Cycles.cycleMillPolygonPocket import CycleMillPolygonPocket
from Backend.Cycles.cycleMillContourPocket import CycleMillContourPocket
from Backend.Cycles.cycleMillProfile import CycleMillProfile
from Backend.Cycles.cycleDxfDrawing import CycleDxfDrawing
from Backend.Cycles.cycleCustomGcode import CycleCustomGcode
from Backend.Cycles.cyclePattern import CyclePatternGrid, CyclePatternCircle, CyclePatternMirror, \
    CyclePatternRotary
from Backend.Cycles.cycleStock import CycleStock
