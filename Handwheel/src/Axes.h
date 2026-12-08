// The axes the handwheel jogs and its step sizes.
#pragma once

static const char AXES[] = {'X', 'Y', 'Z', 'A', 'B', 'C'};
static const int AXIS_COUNT = sizeof(AXES);
static const int FIRST_ROTARY = 3;  // A B C turn in degrees, through Rotate_Axes

static const float STEPS[] = {0.01f, 0.1f, 1.0f, 10.0f};  // mm or degrees
static const int STEP_COUNT = sizeof(STEPS) / sizeof(STEPS[0]);

inline bool isRotary(int axis) { return axis >= FIRST_ROTARY; }
