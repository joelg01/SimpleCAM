// The axes the handwheel jogs and its step sizes.
#pragma once

#include "config.h"

static const char AXES[] = {'X', 'Y', 'Z', 'A', 'B', 'C'};
static const int AXIS_COUNT = sizeof(AXES);
static const int FIRST_ROTARY = 3;  // A B C turn in degrees, through Rotate_Axes

inline bool isRotary(int axis) { return axis >= FIRST_ROTARY; }

// The three step sizes, top to bottom on the step screen. config.h can set its own.
#ifndef JOG_STEPS_MM
#define JOG_STEPS_MM {1.0f, 0.1f, 0.01f}
#endif
#ifndef JOG_STEPS_DEG
#define JOG_STEPS_DEG {10.0f, 1.0f, 0.1f}
#endif

static const int STEP_COUNT = 3;
static const float STEPS_MM[STEP_COUNT] = JOG_STEPS_MM;    // X Y Z
static const float STEPS_DEG[STEP_COUNT] = JOG_STEPS_DEG;  // A B C

inline float stepSize(int axis, int stepIndex) { return (isRotary(axis) ? STEPS_DEG : STEPS_MM)[stepIndex]; }
